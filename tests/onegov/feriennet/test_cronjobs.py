import logging
import os
import re
import pytest
import transaction

from datetime import datetime, timedelta, timezone
from freezegun import freeze_time
from sedate import utcnow

from decimal import Decimal

from onegov.activity import (
    Activity, Attendee, Booking, BookingPeriodInvoice, Occasion,
    PublicationRequest)
# ensure the fsi CourseAttendee backref on User (and its table) exist before
# the test schema is created, so hard-deleting a user works in isolation
import onegov.fsi.models  # noqa: F401
from itsdangerous import URLSafeTimedSerializer

from onegov.core.custom import json as custom_json
from onegov.feriennet.const import INACTIVITY_REMINDER_KEY, MAGIC_LINK_SALT
from onegov.pay import ManualPayment, Payment
from onegov.user import UserCollection

from tests.onegov.org.common import get_cronjob_by_name, get_cronjob_url


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .conftest import Client, Scenario


def run_cronjob(client: 'Client') -> None:
    job = get_cronjob_by_name(client.app, 'remind_and_delete_inactive_users')
    assert job is not None
    job.app = client.app
    client.get(get_cronjob_url(job))


def long_ago() -> 'object':
    return utcnow() - timedelta(days=3 * 365)


def magic_link(client: 'Client') -> str:
    mail = client.get_email(0)
    assert mail is not None
    match = re.search(r'href="(http[^"]*magic-login[^"]*)"', mail['HtmlBody'])
    assert match is not None
    return match.group(1)


# role, kind of account to build for that role
ACCOUNT_KINDS = [
    ('member', 'parent'),     # regular user with attendees and bookings
    ('editor', 'organizer'),  # organizer of an activity
    ('admin', 'plain'),       # admin
]


def build_inactive_account(scenario: 'Scenario', role: str, kind: str) -> None:
    """ Builds an account inactive for three years, with role-appropriate
    data to exercise the deletion cascade. """

    period = scenario.add_period(active=True)

    if kind == 'parent':
        # an occasion owned by someone else for the parent to book on
        scenario.add_user(
            username='host@example.org', role='admin', last_login=utcnow())
        scenario.add_activity(
            title='Camp', username='host@example.org', state='accepted')
        scenario.add_occasion()

    user = scenario.add_user(
        username='inactive@example.org', role=role, last_login=long_ago())

    if kind == 'organizer':
        activity = scenario.add_activity(
            title='Sailing', username='inactive@example.org',
            state='accepted')
        scenario.add_occasion()
        # the activity has a publication request (as created when proposed)
        scenario.add(
            PublicationRequest, activity=activity, period=period)
        # the organizer is also a parent with their own attendee and booking
        scenario.add_attendee(username='inactive@example.org')
        scenario.add_booking(username='inactive@example.org')
    elif kind == 'parent':
        attendee = scenario.add_attendee(username='inactive@example.org')
        scenario.add_booking(username='inactive@example.org')

        # the user also has an invoice with an item and a linked payment
        scenario.session.flush()
        invoice = scenario.add(
            BookingPeriodInvoice, user_id=user.id, period_id=period.id)
        scenario.session.flush()
        item = invoice.add(
            group='2025', text='Camp', unit=Decimal('100'),
            quantity=Decimal('1'), attendee_id=attendee.id)
        payment = scenario.add(
            ManualPayment, amount=Decimal('100'), currency='CHF',
            state='paid')
        scenario.session.flush()
        item.payments.append(payment)

    scenario.commit()


@pytest.mark.parametrize('role,kind', ACCOUNT_KINDS)
def test_inactive_account_reminded_then_deleted(
    client: 'Client', scenario: 'Scenario', role: str, kind: str
) -> None:
    """ Full flow for every role: inactive for two years, reminded, no login
    within the grace period, deleted (including associated data). """

    with freeze_time('2025-01-01'):
        build_inactive_account(scenario, role, kind)
        run_cronjob(client)  # sends the reminder

    # the reminder was sent and the account is still there
    reminder = client.get_email(0)
    assert reminder is not None
    assert 'Eine Erinnerung zu Ihrem Konto bei Govikon' in reminder['Subject']
    body = reminder['TextBody']
    assert 'Diese Nachricht betrifft Ihr Konto bei Govikon' in body
    assert 'Sie haben sich seit über 2 Jahren nicht mehr angemeldet' in body
    assert 'Anmelden und Konto behalten' in body
    assert 'magic-login?' in body
    session = client.app.session()
    reminded = UserCollection(session).by_username('inactive@example.org')
    assert reminded is not None
    assert reminded.data.get(INACTIVITY_REMINDER_KEY)

    # no login within the grace period -> the account is deleted
    with freeze_time('2025-02-15'):
        run_cronjob(client)

    session = client.app.session()
    assert UserCollection(session).by_username(
        'inactive@example.org') is None

    if kind == 'organizer':
        # activity, occasion, publication request and own bookings gone
        assert session.query(Activity).count() == 0
        assert session.query(Occasion).count() == 0
        assert session.query(PublicationRequest).count() == 0
        assert session.query(Attendee).filter_by(
            username='inactive@example.org').count() == 0
        assert session.query(Booking).filter_by(
            username='inactive@example.org').count() == 0
    elif kind == 'parent':
        # attendee, booking and invoice gone; host account stays
        assert session.query(Attendee).filter_by(
            username='inactive@example.org').count() == 0
        assert session.query(Booking).filter_by(
            username='inactive@example.org').count() == 0
        assert session.query(BookingPeriodInvoice).count() == 0
        # payment unlinked from the deleted item but kept
        assert session.query(Payment).count() == 1
        assert UserCollection(session).by_username(
            'host@example.org') is not None


@pytest.mark.parametrize('role,kind', ACCOUNT_KINDS)
@pytest.mark.parametrize('method', ['regular', 'magic'])
def test_login_cancels_deletion(
    client: 'Client', scenario: 'Scenario', role: str, kind: str, method: str
) -> None:
    """ A login within the grace period - either a regular login or following
    the magic link - cancels the pending deletion for every role. """

    with freeze_time('2025-01-01'):
        build_inactive_account(scenario, role, kind)
        run_cronjob(client)  # sends the reminder

    # the user logs in within the grace period
    if method == 'regular':
        with freeze_time('2025-01-10'):
            transaction.begin()
            session = client.app.session()
            user = UserCollection(session).by_username(
                'inactive@example.org')
            assert user is not None
            user.last_login = utcnow()
            transaction.commit()
    else:
        link = magic_link(client)
        with freeze_time('2025-01-10'):
            page = client.get(link).follow()
        assert 'Ihr Konto bleibt bestehen' in page

    with freeze_time('2025-02-15'):  # past the grace period
        run_cronjob(client)

    session = client.app.session()
    user = UserCollection(session).by_username('inactive@example.org')
    assert user is not None                            # not deleted
    assert not user.data.get(INACTIVITY_REMINDER_KEY)  # reminder cleared
    # login recorded within the grace period
    assert user.last_login is not None
    assert user.last_login > datetime(2025, 1, 1, tzinfo=timezone.utc)
    assert user.last_login < datetime(2025, 1, 31, tzinfo=timezone.utc)


def test_reminder_and_deletion_never_happen_in_one_cycle(
    client: 'Client', scenario: 'Scenario'
) -> None:
    """ A freshly inactive account is reminded but not deleted in the same
    run: phase 2 sees ``now - sent == 0 < grace`` and skips it. """

    with freeze_time('2025-01-01'):
        scenario.add_period(active=True)
        scenario.add_user(
            username='sleeper@example.org',
            role='member',
            last_login=long_ago()
        )
        scenario.commit()

        run_cronjob(client)  # a single cycle: reminder + deletion phase

    session = client.app.session()
    user = UserCollection(session).by_username('sleeper@example.org')
    assert user is not None                        # reminded, not deleted
    assert user.data.get(INACTIVITY_REMINDER_KEY)


def test_reminder_mail_contents(
    client: 'Client', scenario: 'Scenario'
) -> None:

    with freeze_time('2025-01-01'):
        scenario.add_period(active=True)
        scenario.add_user(
            username='sleeper@example.org',
            role='member',
            last_login=long_ago()
        )
        scenario.commit()

        assert len(os.listdir(client.app.maildir)) == 0
        run_cronjob(client)

    assert len(os.listdir(client.app.maildir)) == 1
    mail = client.get_email(0)
    assert mail is not None
    assert '/auth/magic-login' in mail['HtmlBody']
    assert 'token=' in mail['HtmlBody']
    assert '2 Jahren' in mail['HtmlBody']

    session = client.app.session()
    user = UserCollection(session).by_username('sleeper@example.org')
    assert user is not None
    assert user.data.get(INACTIVITY_REMINDER_KEY)


@pytest.mark.parametrize('role,kind', ACCOUNT_KINDS)
def test_logs_reminder_and_deletion(
    client: 'Client', scenario: 'Scenario', role: str, kind: str,
    caplog: pytest.LogCaptureFixture
) -> None:

    with caplog.at_level(logging.INFO, logger='onegov.feriennet.cronjobs'):
        with freeze_time('2025-01-01'):
            build_inactive_account(scenario, role, kind)
            run_cronjob(client)  # reminder

        assert (
            'Sent inactivity reminder to inactive@example.org' in caplog.text)

        with freeze_time('2025-02-15'):
            run_cronjob(client)  # deletion

    assert 'Deleted inactive account inactive@example.org' in caplog.text


@pytest.mark.parametrize('role', ['member', 'editor', 'admin'])
def test_active_user_not_reminded(
    client: 'Client', scenario: 'Scenario', role: str
) -> None:

    with freeze_time('2025-01-01'):
        scenario.add_period(active=True)
        scenario.add_user(
            username='fresh@example.org',
            role=role,
            last_login=utcnow()
        )
        scenario.commit()

        run_cronjob(client)

    assert len(os.listdir(client.app.maildir)) == 0
    session = client.app.session()
    user = UserCollection(session).by_username('fresh@example.org')
    assert user is not None
    assert not user.data.get(INACTIVITY_REMINDER_KEY)


@pytest.mark.parametrize('case', [
    'garbage_token',   # token cannot be decoded
    'missing_token',   # no token at all
    'no_username',     # validly signed token, but no username in the payload
    'unknown_user',    # validly signed token for a user that does not exist
    'inactive_user',   # validly signed token for a deactivated user
])
def test_magic_login_is_rejected(
    client: 'Client', scenario: 'Scenario', case: str
) -> None:
    """ Every invalid magic link redirects to the login page with an alert
    and logs nobody in. """

    def signed(payload: dict[str, str]) -> str:
        return URLSafeTimedSerializer(
            client.app.identity_secret, serializer=custom_json
        ).dumps(payload, salt=MAGIC_LINK_SALT)

    username = 'target@example.org'

    if case == 'garbage_token':
        url = '/auth/magic-login?token=not-a-valid-token'
    elif case == 'missing_token':
        url = '/auth/magic-login'
    elif case == 'no_username':
        url = f'/auth/magic-login?token={signed({"foo": "bar"})}'
    elif case == 'unknown_user':
        url = f'/auth/magic-login?token={signed({"username": username})}'
    else:  # inactive_user
        with freeze_time('2025-01-01'):
            scenario.add_user(
                username=username, role='member', last_login=long_ago())
            scenario.commit()

        transaction.begin()
        session = client.app.session()
        user = UserCollection(session).by_username(username)
        assert user is not None
        user.active = False
        transaction.commit()

        url = f'/auth/magic-login?token={signed({"username": username})}'

    page = client.get(url).follow()
    assert '/auth/login' in page.request.url
    assert 'ungültig oder abgelaufen' in page


def test_cascade_deletes_third_party_bookings(
    client: 'Client', scenario: 'Scenario'
) -> None:
    """ Deleting an inactive organizer also removes bookings that other,
    still active users made on the organizer's occasions. """

    with freeze_time('2025-01-01'):
        scenario.add_period(active=True)
        organizer = scenario.add_user(
            username='organizer@example.org',
            role='admin',
            last_login=long_ago()
        )
        scenario.add_activity(
            title='Sailing', username=organizer.username, state='accepted')
        scenario.add_occasion()

        # another, active user books on the organizer's occasion
        scenario.add_user(
            username='parent@example.org',
            role='member',
            last_login=utcnow()
        )
        scenario.add_attendee(username='parent@example.org')
        scenario.add_booking(username='parent@example.org')
        scenario.commit()

        run_cronjob(client)  # reminder for the organizer

    with freeze_time('2025-02-15'):
        run_cronjob(client)

    session = client.app.session()
    assert UserCollection(session).by_username(
        'organizer@example.org') is None
    # active parent kept; their booking, the activity and occasion gone
    assert UserCollection(session).by_username(
        'parent@example.org') is not None
    assert session.query(Activity).count() == 0
    assert session.query(Occasion).count() == 0
    assert session.query(Booking).count() == 0

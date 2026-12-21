from __future__ import annotations

import json
import os
import transaction

from datetime import date, timedelta
from decimal import Decimal
from freezegun import freeze_time
from io import BytesIO
from onegov.activity import Activity, Attendee, Booking, BookingPeriod
from onegov.activity import Occasion
from onegov.activity.models.invoice import BookingPeriodInvoice
from onegov.chat.models import TextModule
from onegov.feriennet import data_retention
from onegov.feriennet.data_retention import NOTICE_DAYS
from onegov.org.models import Organisation
from onegov.user import User
from sedate import utcnow
from tests.onegov.org.common import get_cronjob_by_name, get_cronjob_url
from zipfile import ZipFile


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    import pytest
    from sqlalchemy.orm import Session
    from .conftest import Client, Scenario


def enable(session: Session, **settings: int) -> None:
    org = session.query(Organisation).one()
    org.meta = {**org.meta, **settings}
    transaction.commit()


def run_data_retention(client: Client) -> None:
    job = get_cronjob_by_name(client.app, 'data_retention')
    assert job is not None
    job.app = client.app
    client.get(get_cronjob_url(job))


def sent_emails(client: Client) -> list[dict[str, Any]]:
    emails = []
    for name in sorted(os.listdir(client.app.maildir)):
        with open(os.path.join(client.app.maildir, name)) as f:
            emails.extend(json.load(f))
    return emails


def add_past_period(
    scenario: Scenario,
    title: str,
    years: int,
    **columns: Any
) -> BookingPeriod:
    end = date.today() - timedelta(days=365 * years + 10)

    return scenario.add_period(
        title=title,
        active=False,
        prebooking_start=end - timedelta(days=50),
        prebooking_end=end - timedelta(days=40),
        booking_start=end - timedelta(days=40),
        booking_end=end - timedelta(days=30),
        execution_start=end - timedelta(days=10),
        execution_end=end,
        **columns
    )


def add_invoice(
    session: Session,
    user: User,
    period: BookingPeriod,
    paid: bool = True
) -> None:
    invoice = BookingPeriodInvoice(user_id=user.id, period_id=period.id)
    session.add(invoice)
    session.flush()
    invoice.add(
        group='Child',
        text='Camp',
        unit=Decimal('100'),
        quantity=Decimal('1'),
        paid=paid
    )


def test_periods_are_archived_and_deleted(
    client: Client,
    scenario: Scenario
) -> None:

    session = scenario.session
    parent = scenario.add_user(username='parent@example.org', role='member')
    scenario.add_attendee(name='Child', username=parent.username)

    old = add_past_period(scenario, 'Old', 6, archived=True)
    scenario.add_activity(title='Old activity', state='archived')
    scenario.add_occasion()
    scenario.add_booking(username=parent.username, state='accepted')
    add_invoice(session, parent, old, paid=False)
    scenario.add_activity(title='Reactivated activity', state='preview')
    scenario.add_occasion()

    unfinalized = add_past_period(scenario, 'Unfinalized', 2)
    scenario.add_activity(title='Recurring activity', state='accepted')
    scenario.add_occasion()
    scenario.add_booking(username=parent.username, state='accepted')

    scenario.add_period(title='Current')
    scenario.add_occasion()
    session.flush()

    old_id, unfinalized_id = old.id, unfinalized.id
    scenario.commit()

    def periods() -> dict[str, BookingPeriod]:
        session.expire_all()
        return {p.title: p for p in session.query(BookingPeriod)}

    enable(
        session,
        period_archive_years=0,
        period_delete_years=0,
        inactive_account_years=0
    )
    run_data_retention(client)
    assert not periods()['Unfinalized'].archived
    assert len(periods()) == 3
    assert not os.listdir(client.app.maildir)

    enable(session, period_archive_years=2, period_delete_years=1)
    run_data_retention(client)

    assert periods()['Unfinalized'].archived
    assert not periods()['Current'].archived
    assert len(periods()) == 3

    mail = client.get_email(0)
    assert mail['To'] == 'admin@example.org'
    assert 'Old' in mail['HtmlBody']
    assert 'Unfinalized' not in mail['HtmlBody']
    assert f'/period/{old_id.hex}/export' in mail['HtmlBody']
    client.flush_email_queue()

    deletion = date.today() + timedelta(days=NOTICE_DAYS)

    admin = client.spawn()
    admin.login_admin()
    page = admin.get('/periods')
    assert f'Wird am {deletion:%d.%m.%Y} gelöscht' in page

    response = admin.get(f'/period/{old_id.hex}/export')
    assert response.content_type == 'application/zip'
    with ZipFile(BytesIO(response.body)) as archive:
        assert any('buchungen' in name for name in archive.namelist())
        assert all(name.endswith('.xlsx') for name in archive.namelist())

    client.get(f'/period/{old_id.hex}/export', status=403)

    run_data_retention(client)
    assert len(periods()) == 3
    assert not os.listdir(client.app.maildir)

    with freeze_time(utcnow() + timedelta(days=NOTICE_DAYS + 1)):
        run_data_retention(client)

    assert set(periods()) == {'Unfinalized', 'Current'}
    assert session.query(Booking).filter_by(period_id=old_id).count() == 0
    assert session.query(Occasion).filter_by(period_id=old_id).count() == 0
    assert session.query(BookingPeriodInvoice).count() == 0
    assert session.query(Booking).filter_by(
        period_id=unfinalized_id).count() == 1
    assert {a.title for a in session.query(Activity)} == {
        'Recurring activity', 'Reactivated activity'
    }
    assert session.query(User).filter_by(
        username='parent@example.org').one()
    assert session.query(Attendee).count() == 1


def test_inactive_accounts_are_deleted(
    client: Client,
    scenario: Scenario,
    monkeypatch: pytest.MonkeyPatch
) -> None:

    session = scenario.session
    long_ago = utcnow() - timedelta(days=365 * 3)
    monkeypatch.setattr(
        data_retention, 'LOGINS_RECORDED_SINCE', utcnow() - timedelta(days=30)
    )

    period = add_past_period(scenario, 'Old', 6, archived=True)
    old_activity = scenario.add_activity(
        title='Old activity', state='archived'
    )
    scenario.add_occasion()

    names = (
        'stale', 'billed', 'rebooking', 'returning', 'fresh', 'legacy',
        'blocked', 'invoiced'
    )
    for name in names:
        account = scenario.add_user(
            username=f'{name}@example.org', role='member'
        )
        account.created = long_ago
        if name != 'legacy':
            account.last_login = long_ago
        scenario.add_attendee(
            name=f'{name} child', username=account.username
        )

    scenario.add_booking(username='stale@example.org', state='accepted')
    current = scenario.add_period(title='Current')

    organiser = scenario.add_user(
        username='organiser@example.org', role='editor'
    )
    organiser.created = long_ago

    for name in ('idle', 'former', 'offering'):
        account = scenario.add_user(
            username=f'{name}@example.org', role='editor'
        )
        account.created = long_ago
        account.last_login = long_ago

    session.flush()
    old_activity.username = 'former@example.org'
    scenario.add_activity(
        title='Offered', state='accepted', username='offering@example.org'
    )
    scenario.add_occasion()
    scenario.add_activity(
        title='Draft', state='preview', username='former@example.org'
    )
    session.flush()

    def find(name: str) -> User | None:
        session.flush()
        session.expire_all()
        return session.query(User).filter_by(
            username=f'{name}@example.org'
        ).first()

    def user(name: str) -> User:
        found = find(name)
        assert found is not None
        return found

    add_invoice(session, user('billed'), period)
    session.add(TextModule(
        name='Private', text='Text', user_id=user('stale').id
    ))
    add_invoice(session, user('rebooking'), period)
    add_invoice(session, user('invoiced'), current, paid=False)
    user('fresh').last_login = utcnow()
    user('blocked').active = False
    scenario.commit()

    enable(
        session,
        period_archive_years=0,
        period_delete_years=0,
        inactive_account_years=0
    )
    run_data_retention(client)
    assert not os.listdir(client.app.maildir)

    enable(session, inactive_account_years=2)
    run_data_retention(client)

    emails = sent_emails(client)
    assert {email['To'] for email in emails} == {
        'stale@example.org', 'returning@example.org',
        'blocked@example.org', 'idle@example.org'
    }
    assert len(emails) == 4
    blocked = next(e for e in emails if e['To'] == 'blocked@example.org')
    assert 'Ihr Konto ist deaktiviert' in blocked['HtmlBody']
    assert '/auth/login' not in blocked['HtmlBody']
    emails = [e for e in emails if e is not blocked]
    assert f'seit dem {long_ago:%d.%m.%Y}' in emails[0]['HtmlBody']
    assert '/auth/login' in emails[0]['HtmlBody']
    client.flush_email_queue()

    user('returning').last_login = utcnow()
    transaction.commit()

    with freeze_time(utcnow() + timedelta(days=NOTICE_DAYS - 1)):
        run_data_retention(client)
    assert find('stale') is not None

    with freeze_time(utcnow() + timedelta(days=NOTICE_DAYS + 1)):
        run_data_retention(client)

    assert find('stale') is None
    assert session.query(TextModule).count() == 0
    assert user('returning').active
    assert user('fresh').active
    assert find('organiser') is not None
    assert find('legacy') is not None
    assert find('blocked') is None
    assert find('idle') is None
    assert find('offering') is not None
    assert find('former') is not None
    assert {a.title for a in session.query(Activity)} == {
        'Old activity', 'Offered', 'Draft'
    }
    assert 'emergency' in user('invoiced').data
    assert 'emergency' in user('billed').data
    assert not sent_emails(client)
    assert session.query(BookingPeriodInvoice).count() == 3

    assert {a.name for a in session.query(Attendee)} == {
        'returning child', 'fresh child', 'legacy child', 'invoiced child',
        'billed child', 'rebooking child'
    }
    assert session.query(Booking).count() == 0

    enable(session, period_delete_years=1)
    with freeze_time(utcnow() + timedelta(days=NOTICE_DAYS + 2)):
        run_data_retention(client)
        user('rebooking').last_login = utcnow()
        transaction.commit()

    with freeze_time(utcnow() + timedelta(days=NOTICE_DAYS * 2 + 3)):
        run_data_retention(client)

    assert 'deletion_notice' in user('billed').data
    assert 'deletion_notice' in user('former').data
    assert 'deletion_notice' not in user('rebooking').data

    with freeze_time(utcnow() + timedelta(days=NOTICE_DAYS * 3 + 4)):
        run_data_retention(client)

    assert session.query(BookingPeriod).count() == 1
    assert session.query(BookingPeriodInvoice).count() == 1
    assert find('billed') is None
    assert find('rebooking') is not None
    assert find('former') is None
    assert {a.title for a in session.query(Activity)} == {'Offered'}


def test_data_retention_settings(client: Client) -> None:
    client.login_admin()

    page = client.get('/data-retention-settings')
    assert 'Zeiträume automatisch archivieren' in page
    assert page.form['period_archive_years'].value == '2'
    assert page.form['period_delete_years'].value == '1'
    assert page.form['inactive_account_years'].value == '2'
    assert page.form['auto_archive_timespan'].value == '712'
    assert page.form['auto_delete_timespan'].value == '365'

    page.form['period_archive_years'] = '3'
    page.form['period_delete_years'] = '0'
    page.form['inactive_account_years'] = '0'
    page.form['auto_delete_timespan'] = '0'
    page.form.submit().follow()

    page = client.get('/data-retention-settings')
    assert page.form['period_archive_years'].value == '3'
    assert page.form['period_delete_years'].value == '0'
    assert page.form['inactive_account_years'].value == '0'
    assert page.form['auto_archive_timespan'].value == '712'
    assert page.form['auto_delete_timespan'].value == '0'


def test_account_notices_are_spread_over_several_runs(
    client: Client,
    scenario: Scenario,
    monkeypatch: pytest.MonkeyPatch
) -> None:

    session = scenario.session
    long_ago = utcnow() - timedelta(days=365 * 3)
    monkeypatch.setattr(data_retention, 'ACCOUNT_NOTICES_PER_RUN', 2)

    for number in range(5):
        account = scenario.add_user(
            username=f'parent-{number}@example.org', role='member'
        )
        account.created = long_ago
        account.last_login = long_ago + timedelta(days=number)

    scenario.commit()

    def receivers() -> list[str]:
        emails = [email['To'] for email in sent_emails(client)]
        client.flush_email_queue()
        return emails

    run_data_retention(client)
    assert receivers() == ['parent-0@example.org', 'parent-1@example.org']

    run_data_retention(client)
    assert receivers() == ['parent-2@example.org', 'parent-3@example.org']

    run_data_retention(client)
    assert receivers() == ['parent-4@example.org']

    run_data_retention(client)
    assert receivers() == []
    assert session.query(User).filter_by(role='member').count() == 5


def test_inactive_admins_are_deactivated(
    client: Client,
    scenario: Scenario,
    monkeypatch: pytest.MonkeyPatch
) -> None:

    session = scenario.session
    long_ago = utcnow() - timedelta(days=365 * 3)
    monkeypatch.setattr(
        data_retention, 'LOGINS_RECORDED_SINCE', utcnow() - timedelta(days=30)
    )

    for name in ('idle', 'legacy', 'recent'):
        admin = scenario.add_user(
            username=f'{name}@example.org', role='admin'
        )
        admin.created = long_ago
        if name == 'idle':
            admin.last_login = long_ago
        if name == 'recent':
            admin.last_login = utcnow() - timedelta(days=10)

    scenario.commit()

    run_data_retention(client)
    session.expire_all()

    assert {
        user.username: user.active
        for user in session.query(User).filter_by(role='admin')
    } == {
        'admin@example.org': True,
        'idle@example.org': False,
        'legacy@example.org': True,
        'recent@example.org': True,
    }
    assert sent_emails(client) == []

    enable(session, inactive_account_years=0)
    user = session.query(User).filter_by(username='idle@example.org').one()
    user.active = True
    transaction.commit()

    run_data_retention(client)
    session.expire_all()

    user = session.query(User).filter_by(username='idle@example.org').one()
    assert user.active

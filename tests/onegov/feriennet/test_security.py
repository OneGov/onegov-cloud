import re
import transaction

from decimal import Decimal
from morepath import Identity
from onegov.activity import ActivityCollection
from onegov.core.security import Personal, Public, Private
from onegov.core.utils import Bunch
from onegov.feriennet.policy import ActivityQueryPolicy
from onegov.feriennet.security import has_public_permission_logged_in
from onegov.feriennet.security import has_public_permission_not_logged_in
from onegov.feriennet.security import has_private_permission_activities
from onegov.feriennet.security import has_private_permission_occasions
from onegov.feriennet.security import is_owner
from onegov.org.models import DirectorySubmissionAction, ExportCollection
from onegov.org.models import TicketNote
from onegov.pay import ManualPayment, Payment, PaymentCollection
from onegov.pay.models.payment_providers.stripe import StripePayment
from onegov.ticket import Ticket, TicketCollection
from onegov.ticket import TicketInvoice, TicketInvoiceCollection
from onegov.ticket.collection import ArchivedTicketCollection
from urllib.parse import unquote
from uuid import uuid4


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    import pytest
    from onegov.core.security.permissions import Intent
    from sqlalchemy.orm import Session
    from tests.shared.client import ExtendedResponse
    from uuid import UUID
    from .conftest import Client, Scenario, TestApp


def test_is_owner() -> None:
    assert not is_owner(username=None, activity=Bunch(username=None))  # type: ignore[arg-type]
    assert is_owner(username='xy', activity=Bunch(username='xy'))  # type: ignore[arg-type]


def test_activity_query_policy(session: Session, scenario: Scenario) -> None:
    scenario.add_period()
    scenario.add_user(username='steven', password='hunter2', role='editor')
    scenario.add_user(username='leland', password='hunter2', role='editor')
    scenario.add_activity(title="Visit the Pet Cemetary", username='steven')
    scenario.add_activity(title="Shop at Needful Things", username='leland')
    scenario.commit()

    collection = ActivityCollection(session)

    # admins see all
    policy = ActivityQueryPolicy("steven", 'admin')
    assert policy.granted_subset(collection.query()).count() == 2

    policy = ActivityQueryPolicy("leland", 'admin')
    assert policy.granted_subset(collection.query()).count() == 2

    # owners see their own
    policy = ActivityQueryPolicy("steven", 'editor')
    assert policy.granted_subset(collection.query()).count() == 1

    policy = ActivityQueryPolicy("leland", 'editor')
    assert policy.granted_subset(collection.query()).count() == 1

    # members only see accepted, even if they are the owner
    policy = ActivityQueryPolicy("steven", 'member')
    assert policy.granted_subset(collection.query()).count() == 0

    policy = ActivityQueryPolicy("leland", 'member')
    assert policy.granted_subset(collection.query()).count() == 0

    # proposed activites stay visible to owners but keep hidden from others
    scenario.refresh()
    scenario.activities[0].propose()
    scenario.commit()

    policy = ActivityQueryPolicy("steven", 'editor')
    assert policy.granted_subset(collection.query()).count() == 1

    policy = ActivityQueryPolicy("leland", 'editor')
    assert policy.granted_subset(collection.query()).count() == 1

    # once an activity is accepted, it becomes public
    scenario.refresh()
    scenario.activities[0].accept()
    scenario.commit()

    policy = ActivityQueryPolicy("steven", 'admin')
    assert policy.granted_subset(collection.query()).count() == 2

    policy = ActivityQueryPolicy("steven", 'editor')
    assert policy.granted_subset(collection.query()).count() == 1

    policy = ActivityQueryPolicy("steven", 'member')
    assert policy.granted_subset(collection.query()).count() == 0

    policy = ActivityQueryPolicy(None, None)
    assert policy.granted_subset(collection.query()).count() == 0

    # but members only see it if there's at least one occasion
    scenario.refresh()
    scenario.add_occasion(activity=scenario.activities[0])
    scenario.commit()

    policy = ActivityQueryPolicy("steven", 'member')
    assert policy.granted_subset(collection.query()).count() == 1

    policy = ActivityQueryPolicy(None, None)
    assert policy.granted_subset(collection.query()).count() == 1

    # if an activity is archived, it remains visible to owners/editors
    # unless the owner is not an editor or admin
    scenario.refresh()
    scenario.activities[0].archive()
    scenario.commit()

    policy = ActivityQueryPolicy("steven", 'admin')
    assert policy.granted_subset(collection.query()).count() == 2

    policy = ActivityQueryPolicy("steven", 'editor')
    assert policy.granted_subset(collection.query()).count() == 1

    policy = ActivityQueryPolicy("steven", 'member')
    assert policy.granted_subset(collection.query()).count() == 0

    policy = ActivityQueryPolicy(None, None)
    assert policy.granted_subset(collection.query()).count() == 0


def test_activity_permission_anonymous() -> None:

    def has_permission(state: str) -> bool:
        return has_public_permission_not_logged_in(
            app=None,  # type: ignore[arg-type]
            identity=None,
            model=Bunch(state=state),  # type: ignore[arg-type]
            permission=Public
        )

    assert not has_permission('preview')
    assert not has_permission('proposed')
    assert has_permission('accepted')
    assert not has_permission('denied')
    assert not has_permission('archived')


def test_activity_permission() -> None:

    def has_permission(owner: str, user: str, role: str, state: str) -> bool:
        return has_public_permission_logged_in(
            app=None,  # type: ignore[arg-type]
            identity=Bunch(userid=user, role=role),  # type: ignore[arg-type]
            model=Bunch(state=state, username=owner),  # type: ignore[arg-type]
            permission=Public
        )

    # the owner has permission to the preview, if not member
    assert has_permission('owner', 'owner', 'admin', 'preview')
    assert has_permission('owner', 'owner', 'editor', 'preview')
    assert not has_permission('owner', 'owner', 'member', 'preview')

    # the admin sees all states
    assert has_permission('owner', 'user', 'admin', 'preview')
    assert has_permission('owner', 'user', 'admin', 'proposed')
    assert has_permission('owner', 'user', 'admin', 'accepted')
    assert has_permission('owner', 'user', 'admin', 'archived')

    # the owner has permission to all owned objects
    assert has_permission('owner', 'owner', 'admin', 'preview')
    assert has_permission('owner', 'owner', 'admin', 'proposed')
    assert has_permission('owner', 'owner', 'admin', 'accepted')
    assert has_permission('owner', 'owner', 'admin', 'archived')

    assert has_permission('owner', 'owner', 'editor', 'preview')
    assert has_permission('owner', 'owner', 'editor', 'proposed')
    assert has_permission('owner', 'owner', 'editor', 'accepted')
    assert has_permission('owner', 'owner', 'editor', 'archived')

    # ..unless the role is the one of a member (treated like anonymous)
    assert not has_permission('owner', 'owner', 'member', 'preview')
    assert not has_permission('owner', 'owner', 'member', 'proposed')
    assert has_permission('owner', 'owner', 'member', 'accepted')
    assert not has_permission('owner', 'owner', 'member', 'archived')


def test_editor_permissions() -> None:

    def has_activity_permission(
        owner: str,
        user: str,
        role: str,
        state: str
    ) -> bool:
        return has_private_permission_activities(
            app=None,  # type: ignore[arg-type]
            identity=Bunch(userid=user, role=role),  # type: ignore[arg-type]
            model=Bunch(state=state, username=owner),  # type: ignore[arg-type]
            permission=Private
        )

    def has_occasion_permission(
        owner: str,
        user: str,
        role: str,
        state: str
    ) -> bool:
        return has_private_permission_occasions(
            app=None,  # type: ignore[arg-type]
            identity=Bunch(userid=user, role=role),  # type: ignore[arg-type]
            model=Bunch(activity=Bunch(  # type: ignore[arg-type]
                state=state,
                username=owner
            )),
            permission=Private
        )

    # editors only got rights if they are owners and the activity
    # is in the preview/proposed state
    assert has_activity_permission('owner', 'owner', 'editor', 'preview')
    assert has_activity_permission('owner', 'owner', 'editor', 'proposed')
    assert not has_activity_permission('owner', 'owner', 'editor', 'accepted')
    assert not has_activity_permission('owner', 'owner', 'editor', 'archived')

    assert has_occasion_permission('owner', 'owner', 'editor', 'preview')
    assert has_occasion_permission('owner', 'owner', 'editor', 'proposed')
    assert not has_occasion_permission('owner', 'owner', 'editor', 'accepted')
    assert not has_occasion_permission('owner', 'owner', 'editor', 'archived')


def csrf_token(page: ExtendedResponse) -> str:
    match = re.search(r'csrf-token=([^"&]+)', page.text)
    assert match is not None
    return unquote(match.group(1))


def test_inherited_rules_respect_organiser_restrictions(
    feriennet_app: TestApp, monkeypatch: pytest.MonkeyPatch
) -> None:

    app = feriennet_app
    session = app.session()

    def permits(role: str, model: object, permission: type[Intent]) -> bool:
        identity = Identity(
            uid=role,
            userid=f'{role}@example.org',
            groupids=frozenset(),
            role=role,
            application_id=app.application_id,
        )
        return app._permits(identity, model, permission)

    payments_export = ExportCollection(app).by_id('payments')
    assert payments_export is not None

    ticket = Ticket(
        number='FER-1000-0000',
        title='Activity',
        group='Activity',
        handler_code='FER',
        handler_id=uuid4().hex,
        state='open',
    )
    session.add(ticket)
    session.flush()
    note = TicketNote(
        channel_id=ticket.number,
        owner='admin@example.org',
        meta={'id': ticket.id.hex, 'handler_code': 'FER'},
    )
    session.add(note)
    session.flush()

    models = (
        ticket,
        note,
        ManualPayment(),
        TicketInvoice(),
        PaymentCollection(session),
        TicketCollection(session),
        ArchivedTicketCollection(session),
        TicketInvoiceCollection(session),
        DirectorySubmissionAction(
            session,
            directory_id=uuid4(),
            action='adopt',
            submission_id=uuid4(),
        ),
        payments_export,
    )
    for model in models:
        assert permits('admin', model, Private)
        assert not permits('editor', model, Private)
        assert not permits('member', model, Private)

    # ticket details are reserved for admins, the status page is public
    for model in (ticket, note):
        assert permits('admin', model, Personal)
        assert not permits('editor', model, Personal)
        assert not permits('member', model, Personal)
    assert permits('editor', ticket, Public)

    # ticket groups do not grant organisers access either
    monkeypatch.setattr(
        type(app), 'ticket_permissions', {'FER': {None: ['other-group']}}
    )
    assert permits('admin', ticket, Personal)
    assert not permits('editor', ticket, Personal)
    assert not permits('editor', ticket, Private)


def test_organiser_ticket_access(client: Client, scenario: Scenario) -> None:
    scenario.add_period()
    scenario.add_activity(title='Foreign', username='admin@example.org')
    scenario.add_occasion()
    scenario.add_activity(title='Own', username='editor@example.org')
    scenario.add_occasion()
    scenario.commit()

    admin = client.spawn()
    admin.login_admin()
    editor = client.spawn()
    editor.login_editor()

    page = admin.get('/activity/foreign').click('Publikation beantragen')
    foreign_status = page.headers['X-IC-Redirect']
    page = editor.get('/activity/own').click('Publikation beantragen')
    own_status = page.headers['X-IC-Redirect']

    # organisers follow their own tickets through the status page
    assert 'Own' in editor.get(own_status)

    editor.get('/tickets/ALL/open', status=403)
    editor.get('/tickets-archive/ALL', status=403)
    for status_url in (foreign_status, own_status):
        url = status_url.removesuffix('/status')
        editor.get(url, status=403)
        editor.get(f'{url}/pdf', status=403)
        editor.get(f'{url}/note', status=403)
        editor.get(f'{url}/accept', status=403)

    session = client.app.session()
    assert {t.state for t in session.query(Ticket)} == {'open'}
    transaction.abort()

    page = admin.get('/tickets/ALL/open')
    assert 'Foreign' in page
    assert 'Own' in page
    assert 'Foreign' in admin.get(foreign_status.removesuffix('/status'))


def test_organiser_payment_access(
    client: Client, monkeypatch: pytest.MonkeyPatch
) -> None:

    session = client.app.session()
    open_payment = ManualPayment(
        amount=Decimal('10'), currency='CHF', state='open'
    )
    paid_payment = ManualPayment(
        amount=Decimal('20'), currency='CHF', state='paid'
    )
    stripe_payment = StripePayment(
        amount=Decimal('30'), currency='CHF', state='paid', remote_id='ch_1'
    )
    session.add_all((open_payment, paid_payment, stripe_payment))
    session.flush()
    open_url = f'/payment/{open_payment.id}'
    paid_url = f'/payment/{paid_payment.id}'
    stripe_url = f'/payment/{stripe_payment.id}'
    transaction.commit()

    refunded: list[UUID] = []

    def refund(self: StripePayment) -> None:
        refunded.append(self.id)

    monkeypatch.setattr(StripePayment, 'refund', refund)

    editor = client.spawn()
    editor.login_editor()
    token = {'csrf-token': csrf_token(editor.get('/images'))}

    editor.get('/payments', status=403)
    editor.get('/payments/export', status=403)
    editor.get('/exports', status=403)
    editor.get('/export/payments', status=403)
    editor.post(f'{open_url}/mark-as-paid', token, status=403)
    editor.post(f'{paid_url}/mark-as-unpaid', token, status=403)
    editor.post(f'{stripe_url}/refund', token, status=403)
    assert not refunded

    session = client.app.session()
    assert session.query(Payment).filter_by(state='paid').count() == 2
    transaction.abort()

    admin = client.spawn()
    admin.login_admin()
    token = {'csrf-token': csrf_token(admin.get('/images'))}

    assert '10.00' in admin.get('/payments')
    admin.get('/export/payments')
    admin.post(f'{open_url}/mark-as-paid', token)
    admin.post(f'{stripe_url}/refund', token)
    assert len(refunded) == 1

    session = client.app.session()
    assert session.query(Payment).filter_by(state='paid').count() == 3

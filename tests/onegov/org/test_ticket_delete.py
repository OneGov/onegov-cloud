import os
import pytz
import textwrap
import transaction

from datetime import datetime
from decimal import Decimal
from onegov.core.utils import normalize_for_url
from onegov.core.utils import Bunch
from onegov.file import FileCollection
from onegov.form import FormCollection, FormSubmissionCollection
from onegov.form.parser import ParsedForm
from onegov.org.models.ticket import FormSubmissionHandler
from onegov.pay import InvoiceCollection, Payment, PaymentCollection
from onegov.reservation import ResourceCollection
from onegov.reservation.models.custom_reservation import CustomReservation
from onegov.ticket import TicketCollection, Ticket, TicketInvoice
from onegov.user import UserCollection
from sedate import ensure_timezone
from tests.onegov.org.common import register_echo_handler
from uuid import uuid4
from webtest import Upload


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Iterable
    from libres.context.core import Context
    from onegov.ticket.handler import HandlerRegistry
    from sedate.types import TzInfo
    from sqlalchemy.orm import Session
    from .conftest import _ReserveFunc, Client, TestOrgApp


def archive_all_tickets(
    session: Session,
    tickets: Iterable[Ticket],
    tz: TzInfo
) -> None:
    request: Any = Bunch(client_addr='127.0.0.1')
    UserCollection(session).register('b', 'p@ssw0rd12', request, role='admin')
    users = UserCollection(session).query().all()
    user = users[0]
    for t in tickets:
        t.created = datetime(2016, 1, 2, 10, tzinfo=tz)
        t.accept_ticket(user)
        t.close_ticket()
        t.archive_ticket()
        t.modified = datetime(2016, 1, 2, 10, tzinfo=tz)


def test_delete_ticket_without_submission(
    client: Client[TestOrgApp],
    handlers: HandlerRegistry
) -> None:

    register_echo_handler(handlers)

    tz = ensure_timezone('Europe/Zurich')

    transaction.begin()

    session = client.app.session()
    collection = TicketCollection(session)

    tickets = [
        collection.open_ticket(
            handler_id='1',
            handler_code='EHO',
            title="Title",
            group="Group",
            email="citizen@example.org",
            created=datetime(2016, 1, 2, 10, tzinfo=tz),
        ),
        collection.open_ticket(
            handler_id='2',
            handler_code='EHO',
            title="Title",
            group="Group",
            email="citizen@example.org",
            created=datetime(2016, 1, 2, 10, tzinfo=tz),
        ),
    ]

    archive_all_tickets(session, tickets, tz)
    transaction.commit()

    client.login_admin()
    client.get('/tickets-archive/ALL')

    assert session.query(Ticket).filter_by(state='archived').count() == 2
    client.delete('/tickets-archive/ALL/delete')
    assert session.query(Ticket).filter_by(state='archived').count() == 0


def test_delete_archived_ticket_with_invoice(
    client: Client[TestOrgApp]
) -> None:
    # invoice items reference the submission, so they have to be deleted
    # along with the ticket, otherwise we run into a foreign key violation

    session = client.app.session()
    FormCollection(session).definitions.add(
        'Profile',
        parsed=ParsedForm.from_formcode('E-Mail * = @@@'),
        type='custom',
    )
    transaction.commit()

    client.login_admin()
    page = client.get('/forms').click('Profile')
    page.form['e_mail'] = 'citizen@example.org'
    page.form.submit().follow().form.submit()

    ticket_page = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket_url = ticket_page.request.path
    ticket_page.click('Ticket abschliessen').follow()
    client.get(ticket_url).click('Ticket archivieren').follow()

    transaction.begin()
    session = client.app.session()
    ticket = session.query(Ticket).one()
    assert isinstance(ticket.handler, FormSubmissionHandler)
    submission = ticket.handler.submission
    assert submission is not None
    assert ticket.payment is None

    invoice = TicketInvoice(id=uuid4())
    session.add(invoice)
    ticket.invoice = invoice
    invoice.add(
        group='manual',
        text='Fee',
        unit=Decimal(10),
        submission_id=submission.id,
    )
    transaction.commit()

    session = client.app.session()
    assert InvoiceCollection(session).query_items().count() == 1
    stored_invoice = InvoiceCollection(session).query().one()
    assert stored_invoice.outstanding_amount == Decimal(10)
    assert stored_invoice.paid_amount == Decimal(0)
    assert stored_invoice.paid == False

    client.delete('/tickets-archive/ALL/delete')

    session = client.app.session()
    assert session.query(Ticket).count() == 0
    assert InvoiceCollection(session).query_items().count() == 0
    assert InvoiceCollection(session).query().count() == 0


def test_delete_archived_ticket_with_reservation_payment(
    client: Client[TestOrgApp]
) -> None:
    # a reservation with a payment must NOT be deleted, as the payment might
    # still be needed for exports; the ticket is redacted and kept instead

    client.login_admin()

    transaction.begin()
    resource = client.app.libres_resources.by_name('tageskarte')
    assert resource is not None
    allocation = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 28), datetime(2016, 4, 28)),
        whole_day=True,
    )[0]
    reserve = client.bound_reserve(allocation)
    transaction.commit()

    assert reserve().json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'citizen@example.org'
    formular.form.submit().follow().form.submit()

    # accept the reservation and close, then archive the ticket
    ticket_page = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket_url = ticket_page.request.path
    ticket_page.click('Alle Reservationen annehmen').follow()
    client.get(ticket_url).click('Ticket abschliessen').follow()
    client.get(ticket_url).click('Ticket archivieren').follow()

    # attach a payment to the reservation and populate the snapshot the way
    # the reservation close flow does (resource.py create_snapshot)
    transaction.begin()
    session = client.app.session()
    reservation = session.query(CustomReservation).one()
    reservation.payment = Payment(
        source='manual',
        amount=Decimal(10),
        currency='CHF',
        state='paid',
    )
    ticket = session.query(Ticket).one()
    ticket.snapshot = {
        'summary': 'Reservation summary',
        'email': 'citizen@example.org',
    }
    transaction.commit()

    session = client.app.session()
    assert session.query(Ticket).filter_by(state='archived').count() == 1
    assert PaymentCollection(session).query().count() == 1

    client.delete('/tickets-archive/ALL/delete')

    # payment makes the ticket non-deletable: it is retained (redacted)
    session = client.app.session()
    assert session.query(Ticket).count() == 1
    assert session.query(CustomReservation).count() == 1
    assert PaymentCollection(session).query().count() == 1
    ticket = session.query(Ticket).one()
    assert ticket.handler.ticket_deletable == False  # as of payment
    assert ticket.ticket_email == ''
    assert ticket.snapshot['summary'] == '[redacted]'
    assert ticket.snapshot['email'] == ''


def test_files_from_ticket_form_submission_are_deleted(
    client: Client[TestOrgApp]
) -> None:

    form_submission_collection = FormCollection(client.app.session())
    form_submission_collection.definitions.add(
        'Statistics',
        parsed=ParsedForm.from_formcode(textwrap.dedent(
            """
            E-Mail * = @@@
            Name * = ___
            Datei * = *.txt
            Datei2 * = *.txt """
        )),
        type='custom',
    )
    transaction.commit()

    client.login_admin()
    page = client.get('/forms').click('Statistics')

    page.form['name'] = 'foobar'
    page.form['e_mail'] = 'foo@bar.ch'
    page.form['datei'] = Upload('README1.txt', b'first')
    page.form['datei2'] = Upload('README2.txt', b'second')

    form_page = page.form.submit().follow()

    assert 'README1.txt' in form_page.text
    assert 'README2.txt' in form_page.text
    assert 'Abschliessen' in form_page.text

    form_page.form.submit()

    ticket_page = client.get('/tickets/ALL/open').click("Annehmen").follow()

    ticket_url = ticket_page.request.path
    ticket_page.click('Ticket abschliessen').follow()

    page = client.get('/')

    assert page.pyquery('.open-tickets').attr('data-count') == '0'
    assert page.pyquery('.pending-tickets').attr('data-count') == '0'
    assert page.pyquery('.closed-tickets').attr('data-count') == '1'

    ticket = client.get(ticket_url)
    ticket.click('Ticket archivieren').follow()

    session = client.app.session()
    files = FileCollection(session).query().all()
    assert len(files) == 2

    # save the handler id for later
    first_ticket = session.query(Ticket).one()
    handler_id = first_ticket.handler.id

    # delete archived, we expect this to also delete the associated files
    client.delete('/tickets-archive/ALL/delete')
    files = FileCollection(session).query().all()
    assert len(files) == 0

    form_submission = FormSubmissionCollection(session).by_id(handler_id)  # type: ignore[arg-type]
    assert form_submission is None


def test_ticket_deleted_submission_is_resilient(
    client: Client[TestOrgApp]
) -> None:
    # it so happened that the ticket.handler.submission was None
    # Viewing a ticket should not break this if that is the case.

    client.login_editor()

    page = client.get('/forms/new')
    page.form['title'] = "Newsletter"
    page.form['definition'] = "E-Mail *= @@@"
    page.form.submit()

    page = client.get('/form/newsletter')
    page.form['e_mail'] = 'info@seantis.ch'

    page.form.submit().follow().form.submit().follow()
    assert len(os.listdir(client.app.maildir)) == 1
    assert len(client.get('/timeline/feed').json['messages']) == 1

    page = client.get('/tickets/ALL/open')
    page.click('Annehmen')
    page.click('Annehmen')
    ticket_page = page.click('Annehmen').follow()

    ticket_url = ticket_page.request.path

    _, _, found_attrs = ticket_page._find_element(  # type: ignore[attr-defined]
        tag='a',
        href_attr='href',
        href_extract=None,
        content='Ticket abschliessen',
        id=None,
        href_pattern=None,
        index=None,
        verbose=False,
    )

    ticket_close_url = str(found_attrs['uri'])

    # intentionally call this twice, as this happened actually
    client.get(ticket_close_url).follow()
    client.get(ticket_close_url).follow()

    # reopen
    client.login_admin()
    ticket_page = client.get(ticket_url)
    ticket_page.click('Ticket wieder öffnen').follow()

    session = client.app.session()

    ticket = session.query(Ticket).first()
    assert ticket is not None
    assert hasattr(ticket.handler, 'submission')
    session.delete(ticket.handler.submission)

    transaction.commit()
    ticket = session.query(Ticket).first()
    assert ticket is not None

    # monkey patch the property
    ticket.handler.__dict__['deleted'] = True

    session.add(ticket)
    transaction.commit()

    ticket = session.query(Ticket).first()
    assert ticket is not None
    assert isinstance(ticket.handler, FormSubmissionHandler)
    assert ticket.handler.submission is None
    assert ticket.handler.deleted

    # now navigate to ticket submission is None
    ticket_url = ticket_close_url[:-6]
    page = client.get(ticket_url)
    assert page.status_code == 200

    # the group falls back to the stored ticket.group snapshot when the
    # handler record is gone, both in the subtitle and the sidebar field
    assert 'Newsletter' in page.pyquery('.ticket-group-subtitle').text()
    assert 'Newsletter' in page.pyquery(
        '.field-display-data.ticket-group').text()


def test_has_future_reservations(client: Client[TestOrgApp]) -> None:
    def setup_resource(
        name: str,
        title: str,
        definition: str,
        dates: tuple[datetime, datetime],
        whole_day: bool,
        ctx: Context,
        client: Client[TestOrgApp]
    ) -> _ReserveFunc:
        res = ResourceCollection(ctx).by_name(name)
        assert res is not None
        res.definition, res.title = definition, title
        alloc = res.get_scheduler(ctx).allocate(
            dates=dates, whole_day=whole_day
        )
        return client.bound_reserve(alloc[0])

    def fill_and_submit_form(
        client: Client[TestOrgApp],
        resource_name: str,
        form_data: dict[str, Any]
    ) -> None:
        formular = client.get(f'/resource/{resource_name}/form')
        for key, value in form_data.items():
            formular.form[key] = value
        formular.form.submit().follow().form.submit()

    def accept_all_reservations(client: Client[TestOrgApp]) -> None:
        ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
        ticket.click('Alle Reservationen annehmen')

    ctx = client.app.libres_context
    client.login_admin()

    transaction.begin()
    reserve_daypass = setup_resource(
        'tageskarte',
        'Tageskarte',
        "Vorname *= ___\nNachname *= ___",
        (datetime(2100, 8, 28, 12, 0),
         datetime(2100, 8, 28, 13, 0)),
        False,
        ctx,
        client,
    )

    ResourceCollection(ctx).add(
        "Conference room",
        'Europe/Zurich',
        type='room',
        name='conference-room',
    )

    reserve_room = setup_resource(
        'conference-room',
        normalize_for_url(
            "Gemeindeverwaltung Sitzungszimmer gross (2. OG)"
        ),
        "Name *= ___",
        (datetime(2100, 8, 28),
         datetime(2100, 8, 28)),
        True,
        ctx,
        client,
    )

    transaction.commit()

    assert reserve_daypass().json == {'success': True}
    assert reserve_room().json == {'success': True}

    fill_and_submit_form(
        client,
        'tageskarte',
        {
            'email': 'info@example.org',
            'vorname': 'Charlie',
            'nachname': 'Carson',
        },
    )
    accept_all_reservations(client)

    fill_and_submit_form(client, 'conference-room', {'name': 'Name'})
    accept_all_reservations(client)

    session = client.app.session()
    handlers = [h.handler for h in session.query(Ticket)]
    assert all(h.has_future_reservation for h in handlers)  # type: ignore[attr-defined]

    # now setup a reservation which is in the past
    transaction.begin()

    ResourceCollection(ctx).add(
        "Conference room",
        'Europe/Zurich',
        type='room',
        name='conference-room2',
    )
    reserve_room2 = setup_resource(
        'conference-room2',
        'Conference Room',
        "Vorname *= ___\nNachname *= ___",
        (datetime(2009, 8, 28, 12, 0),
         datetime(2009, 8, 28, 13, 0)),
        False,
        ctx,
        client,
    )
    transaction.commit()

    assert reserve_room2().json == {'success': True}

    fill_and_submit_form(
        client,
        'conference-room2',
        {
            'email': 'info2@example.org',
            'vorname': 'Charlie2',
            'nachname': 'Carson2',
        },
    )

    accept_all_reservations(client)

    session = client.app.session()
    handler = [
        t.handler
        for t in session.query(Ticket).filter(
            Ticket.title == '28.08.2009 12:00 - 13:00'
        )
    ][0]
    assert not handler.has_future_reservation  # type: ignore[attr-defined]


def test_most_future_reservation(client: Client[TestOrgApp]) -> None:
    client.login_admin()

    transaction.begin()

    resource = client.app.libres_resources.by_name('tageskarte')
    assert resource is not None
    thursday = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 28), datetime(2016, 4, 28)),
        whole_day=True
    )[0]
    friday = resource.scheduler.allocate(
        dates=(datetime(2024, 4, 29), datetime(2024, 4, 29)),
        whole_day=True
    )[0]

    reserve_thursday = client.bound_reserve(thursday)
    reserve_friday = client.bound_reserve(friday)
    transaction.commit()

    reserve_thursday()
    reserve_friday()
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = "info@example.org"
    confirmation = formular.form.submit().follow()
    confirmation.form.submit().follow()
    ticket_page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    # accept it
    ticket_page.click('Alle Reservationen annehmen')

    query = client.app.session().query(Ticket)
    assert query.count() == 1
    # 1 ticket with multiple allocations
    ticket = query.one()
    assert ticket.handler.most_future_reservation.start == datetime(  # type: ignore[attr-defined]
        2024, 4, 28, 22, 0, tzinfo=pytz.utc
    )

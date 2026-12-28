import transaction

from datetime import datetime
from decimal import Decimal
from freezegun import freeze_time
from sqlalchemy.orm.attributes import flag_modified
from onegov.core.utils import Bunch
from onegov.directory import DirectoryCollection, DirectoryConfiguration
from onegov.org.models import ExtendedDirectory
from onegov.org.models.political_business import PoliticalBusiness
from onegov.org.upgrade import enable_directory_search
from onegov.org.upgrade import refresh_zeroed_reservation_invoices
from onegov.org.upgrade import rename_political_business_chronology
from onegov.reservation import ResourceCollection
from onegov.ticket import TicketCollection

from typing import cast, TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.upgrade import UpgradeContext
    from onegov.org.models.ticket import ReservationHandler
    from tests.onegov.org.conftest import Client


@freeze_time('2026-08-20', tick=True)
def test_refresh_zeroed_reservation_invoices(client: Client) -> None:
    """ A reservation invoice whose line was zeroed (before the price data was
    corrected) is recomputed by the upgrade, restoring the price and the
    payment.
    """
    resources = ResourceCollection(client.app.libres_context)

    transaction.begin()
    resource = resources.add(
        'Parktower Panorama 24', 'Europe/Zurich', type='room')
    resource.pricing_method = 'per_item'
    resource.price_per_item = 200.00
    resource.payment_method = 'manual'
    resource.currency = 'CHF'
    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2026, 8, 20), datetime(2026, 8, 20)),
        whole_day=True,
        quota=4,
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    reserve(quota=1, whole_day=True)
    page = client.get('/resource/parktower-panorama-24/form')
    page.form['email'] = 'info@example.org'
    ticket_page = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket_page.text

    client.login_editor()
    invoice = (
        client.get('/tickets/ALL/open')
        .click('Annehmen').follow()
        .click('Rechnung anzeigen')
    )
    assert '200.00' in invoice

    # already-zeroed state: line at 0, payment dropped, price data still 200
    transaction.begin()
    session = client.app.session()
    ticket = TicketCollection(session).query().filter_by(
        handler_code='RSV').one()
    handler = cast('ReservationHandler', ticket.handler)
    payment = handler.payment
    assert ticket.invoice is not None
    for item in ticket.invoice.items:
        if item.group == 'reservation':
            item.unit = Decimal('0')
        item.payments = []
    if payment is not None:
        for reservation in handler.reservations:
            reservation.payment = None
        ticket.payment = None
        ticket.payment_id = None
        session.delete(payment)
    session.flush()
    ticket_id = ticket.id
    transaction.commit()

    # sanity: the invoice is collapsed and has no payment
    session = client.app.session()
    ticket = TicketCollection(session).query().filter_by(id=ticket_id).one()
    assert ticket.invoice is not None
    assert ticket.invoice.total_amount == Decimal('0')
    assert ticket.handler.payment is None

    # run the upgrade task
    context = Bunch(
        has_table=lambda table: True,
        session=session,
        app=Bunch(org=Bunch(price_rounding=None)),
        request=Bunch(session=session, translate=lambda text: text),
    )
    refresh_zeroed_reservation_invoices(cast('UpgradeContext', context))
    transaction.commit()

    # the reservation line and the payment are restored
    session = client.app.session()
    ticket = TicketCollection(session).query().filter_by(id=ticket_id).one()
    assert ticket.invoice is not None
    reservation_items = [
        item for item in ticket.invoice.items if item.group == 'reservation'
    ]
    assert reservation_items
    assert all(item.unit == Decimal('200') for item in reservation_items)
    assert ticket.invoice.total_amount == Decimal('200')
    assert ticket.handler.payment is not None
    assert ticket.handler.payment.amount == Decimal('200')


@freeze_time('2026-08-20', tick=True)
def test_refresh_zeroed_reservation_invoices_allocation_priced(
    client: Client,
) -> None:
    """ Same recovery, but the price comes from a per_item allocation override
    on an otherwise free resource. Exercises the allocation branch of the
    refresh scoping (not the per_item resource branch) (OGC-3406).
    """
    resources = ResourceCollection(client.app.libres_context)

    transaction.begin()
    resource = resources.add(
        'Free Room', 'Europe/Zurich', type='room')
    resource.pricing_method = 'free'  # resource branch must not match
    resource.payment_method = 'manual'
    resource.currency = 'CHF'
    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2026, 8, 20), datetime(2026, 8, 20)),
        whole_day=True,
        quota=4,
    )
    allocations[0].data = {
        'pricing_method': 'per_item', 'price_per_item': 200.0,
        'price_per_hour': 0.0, 'currency': 'CHF',
    }
    flag_modified(allocations[0], 'data')
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    reserve(quota=1, whole_day=True)
    page = client.get('/resource/free-room/form')
    page.form['email'] = 'info@example.org'
    ticket_page = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket_page.text

    client.login_editor()
    invoice = (
        client.get('/tickets/ALL/open')
        .click('Annehmen').follow()
        .click('Rechnung anzeigen')
    )
    assert '200.00' in invoice

    # already-zeroed state: line at 0, payment dropped
    transaction.begin()
    session = client.app.session()
    ticket = TicketCollection(session).query().filter_by(
        handler_code='RSV').one()
    handler = cast('ReservationHandler', ticket.handler)
    payment = handler.payment
    assert ticket.invoice is not None
    for item in ticket.invoice.items:
        if item.group == 'reservation':
            item.unit = Decimal('0')
        item.payments = []
    if payment is not None:
        for reservation in handler.reservations:
            reservation.payment = None
        ticket.payment = None
        ticket.payment_id = None
        session.delete(payment)
    session.flush()
    ticket_id = ticket.id
    transaction.commit()

    session = client.app.session()
    context = Bunch(
        has_table=lambda table: True,
        session=session,
        app=Bunch(org=Bunch(price_rounding=None)),
        request=Bunch(session=session, translate=lambda text: text),
    )
    refresh_zeroed_reservation_invoices(cast('UpgradeContext', context))
    transaction.commit()

    # restored via the allocation branch
    session = client.app.session()
    ticket = TicketCollection(session).query().filter_by(id=ticket_id).one()
    assert ticket.invoice is not None
    reservation_items = [
        item for item in ticket.invoice.items if item.group == 'reservation'
    ]
    assert reservation_items
    assert all(item.unit == Decimal('200') for item in reservation_items)
    assert ticket.invoice.total_amount == Decimal('200')
    assert ticket.handler.payment is not None
    assert ticket.handler.payment.amount == Decimal('200')


def test_enable_directory_search(client: Client) -> None:
    transaction.begin()
    session = client.app.session()
    directories: DirectoryCollection[ExtendedDirectory]
    directories = DirectoryCollection(session, type='extended')
    for title, enable_search in (
        ('Unset', None), ('Disabled', False), ('Enabled', True)
    ):
        directory = directories.add(
            title=title,
            structure='Name *= ___',
            configuration=DirectoryConfiguration(title='[Name]')
        )
        assert isinstance(directory, ExtendedDirectory)
        if enable_search is not None:
            directory.enable_search = enable_search
    transaction.commit()

    session = client.app.session()
    enable_directory_search(
        cast('UpgradeContext', Bunch(session=session)))
    transaction.commit()

    # only unset directories are enabled, explicit choices are kept
    session = client.app.session()
    result = {
        d.title: d.enable_search
        for d in session.query(ExtendedDirectory)
    }
    assert result == {'Unset': True, 'Disabled': False, 'Enabled': True}


def test_rename_political_business_chronology(client: Client) -> None:
    transaction.begin()
    session = client.app.session()

    with_value = PoliticalBusiness(
        title='With', political_business_type='motion',
        content={'chronology': '<p>beantwortet</p>', 'keep': 'me'},
    )
    without_value = PoliticalBusiness(
        title='Without', political_business_type='motion',
        content={'other': 'value'},
    )
    session.add(with_value)
    session.add(without_value)
    transaction.commit()

    session = client.app.session()
    rename_political_business_chronology(cast('UpgradeContext', Bunch(
        session=session,
        has_table=lambda table: True,
    )))
    transaction.commit()

    session = client.app.session()
    migrated = session.query(PoliticalBusiness).filter_by(title='With').one()
    untouched = (
        session.query(PoliticalBusiness).filter_by(title='Without').one()
    )

    # value moved to the new key, old key gone, siblings preserved
    assert migrated.brief_minutes == '<p>beantwortet</p>'
    assert 'chronology' not in migrated.content
    assert migrated.content['keep'] == 'me'

    # rows without the old key are left as they are
    assert untouched.brief_minutes is None
    assert 'chronology' not in untouched.content
    assert untouched.content == {'other': 'value'}

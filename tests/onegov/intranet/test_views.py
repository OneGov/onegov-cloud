import onegov.intranet

from onegov.intranet import IntranetApp
from tests.shared import utils


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .conftest import Client, TestIntranetApp


def test_view_permissions() -> None:
    utils.assert_explicit_permissions(onegov.org, IntranetApp)


def test_no_data_retention_note(client: 'Client[TestIntranetApp]') -> None:
    # the data-retention admin note is limited to the base org and town apps;
    # a derived app must not show it, even under the triggering conditions
    from onegov.ticket import TicketCollection, handlers
    from tests.onegov.org.common import register_echo_handler
    import transaction

    if 'EHO' not in handlers.registry:
        register_echo_handler(handlers)

    transaction.begin()
    ticket = TicketCollection(client.app.session()).open_ticket(
        handler_id='1', handler_code='EHO', title='Title',
        group='Group', email='test@example.org',
    )
    ticket.state = 'closed'
    transaction.commit()

    client.login_admin()
    page = client.get('/data-retention-settings')
    assert not page.pyquery('.callout-admin-notice')

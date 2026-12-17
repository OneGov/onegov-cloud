import json
import transaction

from onegov.org.agents import parse_decision
from onegov.org.models import Agent
from onegov.org.models import AgentRun
from onegov.ticket import Ticket
from onegov.ticket import TicketCollection
from tests.onegov.org.common import get_cronjob_by_name
from tests.onegov.org.common import get_cronjob_url
from tests.onegov.org.common import register_echo_handler
from unittest.mock import Mock
from unittest.mock import patch


from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from onegov.ticket.handler import HandlerRegistry
    from tests.onegov.org.conftest import Client
    from tests.onegov.org.conftest import TestOrgApp


def llm_response(payload: dict[str, Any]) -> Mock:
    response = Mock()
    response.json.return_value = {
        'choices': [{'message': {'content': json.dumps(payload)}}]
    }
    return response


def classify(*args: Any, **kwargs: Any) -> Mock:
    ticket = json.loads(kwargs['json']['messages'][1]['content'])
    if 'xnxx' in ticket['content']:
        return llm_response({'action': 'archive', 'reason': 'Spam'})
    return llm_response({'action': 'none', 'reason': 'Legitimate'})


def test_parse_decision() -> None:
    allowed = ['close', 'archive']
    assert parse_decision(
        '<think>{"action": "close"}</think>\n'
        '```json\n{"action": "archive", "reason": "Spam"}\n```',
        allowed,
    ) == ('archive', 'Spam')
    assert parse_decision('{"action": "delete", "reason": "x"}', allowed) == (
        'none',
        'x',
    )
    assert parse_decision('{"action": 1, "reason": 2}', allowed) == (
        'none',
        '',
    )
    assert parse_decision('[1, 2]', allowed) == ('none', '')
    assert parse_decision('{broken', allowed) == ('none', '')
    assert parse_decision('', allowed) == ('none', '')


def test_agent_settings(client: Client[TestOrgApp]) -> None:
    client.login_admin()

    page = client.get('/agents')
    codes = [
        box.attrib['value']
        for box in page.pyquery('input[name="handler_codes"]')
    ]
    # handler codes of other apps are not offered
    assert 'FRM' in codes
    assert 'AGN' not in codes

    page.form['name'] = 'Spam filter'
    page.form['prompt'] = 'Archive spam.'
    page.form['handler_codes'] = ['FRM']
    page.form['actions'] = ['archive']
    page = page.form.submit().follow()
    assert 'Spam filter' in page

    agent = client.app.session().query(Agent).one()
    assert agent.handler_codes == ['FRM']
    assert agent.actions == ['archive']
    assert agent.active

    page = client.get(f'/agent/{agent.id.hex}/edit')
    assert page.form['prompt'].value == 'Archive spam.'
    page.form['active'] = False
    page.form.submit().follow()
    transaction.begin()
    assert not client.app.session().query(Agent).one().active

    page = client.get('/agents')
    delete_link = page.pyquery('a.confirm').attr('ic-delete-from')
    client.delete(delete_link)
    assert client.app.session().query(Agent).count() == 0


def test_run_agents(
    client: Client[TestOrgApp], handlers: HandlerRegistry
) -> None:

    register_echo_handler(handlers)
    session = client.app.session()
    client.app.infomaniak_api_token = 'token'
    client.app.infomaniak_product_id = '1'

    transaction.begin()
    tickets = TicketCollection(session)
    spam = tickets.open_ticket(
        handler_id='1',
        handler_code='EHO',
        title='Person',
        group='Mutation',
        email='spam@example.org',
        summary='Please visit my web site. xnxx, write me: john@spam.example',
    )
    legit = tickets.open_ticket(
        handler_id='2',
        handler_code='EHO',
        title='Person',
        group='Mutation',
        email='citizen@example.org',
        summary='The phone number changed to 041 123 45 67.',
    )
    spam_number, legit_number = spam.number, legit.number
    session.add(
        Agent(
            name='Spam filter',
            prompt='Archive spam.',
            handler_codes=['EHO'],
            actions=['archive'],
        )
    )
    transaction.commit()

    job = get_cronjob_by_name(client.app, 'run_ticket_agents')
    assert job is not None
    job.app = client.app

    with patch('onegov.org.agents.niquests.post') as post:
        post.side_effect = classify
        client.get(get_cronjob_url(job))
        assert post.call_count == 2

        system = post.call_args.kwargs['json']['messages'][0]['content']
        assert 'Archive spam.' in system
        assert '"archive"' in system
        assert '"close"' not in system

        # personal data not needed by the agent is not sent
        payloads = [
            json.loads(call.kwargs['json']['messages'][1]['content'])
            for call in post.call_args_list
        ]
        assert all(set(p) == {'type', 'group', 'content'} for p in payloads)
        assert 'write me: [e-mail]' in str(payloads)
        assert 'john' not in str(payloads)
        assert 'spam.example' not in str(payloads)
        assert 'spam@example.org' not in str(payloads)

        # each ticket is processed only once per agent
        client.get(get_cronjob_url(job))
        assert post.call_count == 2

    archived = tickets.by_handler_id('1')
    assert archived is not None
    assert archived.state == 'archived'
    assert archived.user is None
    untouched = tickets.by_handler_id('2')
    assert untouched is not None
    assert untouched.state == 'open'
    assert {run.action for run in session.query(AgentRun)} == {
        'archive',
        'none',
    }

    # all changes are attributed to the agent
    client.login_editor()
    feed = client.get(f'/timeline/feed?channel_id={spam_number}').json
    owners = {m['owner'] for m in feed['messages']}
    assert owners == {'Spam filter'}
    assert 'Spam' in str(feed)

    feed = client.get(f'/timeline/feed?channel_id={legit_number}').json
    assert not feed['messages']

    # admins see the decisions, including the ones without action
    client.login_admin()
    page = client.get('/agents')
    rows = [
        [cell.text_content().strip() for cell in row.findall('td')]
        for row in page.pyquery('table.agent-runs tbody tr')
    ]
    decisions = {row[2]: (row[1], row[3], row[4]) for row in rows}
    assert decisions == {
        spam_number: (
            'Spam filter',
            'Ticket abschliessen und archivieren',
            'Spam',
        ),
        legit_number: ('Spam filter', 'Keine Aktion', 'Legitimate'),
    }


def test_run_agents_failure(
    client: Client[TestOrgApp], handlers: HandlerRegistry
) -> None:

    register_echo_handler(handlers)
    session = client.app.session()
    client.app.infomaniak_api_token = 'token'
    client.app.infomaniak_product_id = '1'

    transaction.begin()
    TicketCollection(session).open_ticket(
        handler_id='1',
        handler_code='EHO',
        title='Person',
        group='Mutation',
        summary='xnxx',
    )
    session.add(
        Agent(
            name='Spam filter',
            prompt='Archive spam.',
            handler_codes=['EHO'],
            actions=['archive'],
        )
    )
    transaction.commit()

    job = get_cronjob_by_name(client.app, 'run_ticket_agents')
    assert job is not None
    job.app = client.app

    with patch('onegov.org.agents.niquests.post') as post:
        post.return_value.json.return_value = {'error': 'unavailable'}
        client.get(get_cronjob_url(job))

        # failed requests are retried, the ticket stays untouched
        assert session.query(Ticket).one().state == 'open'
        assert session.query(AgentRun).count() == 0

        post.side_effect = classify
        client.get(get_cronjob_url(job))

    assert session.query(Ticket).one().state == 'archived'

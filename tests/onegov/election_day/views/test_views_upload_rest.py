import logging
import psycopg.errors
import pytest
import transaction

from io import BytesIO
from onegov.election_day.collections import UploadTokenCollection
from onegov.election_day.formats.imports.common import expats_hint_errors
from onegov.election_day.models import Canton
from onegov.election_day.models import Election
from onegov.election_day.models import ElectionCompound
from onegov.election_day.models import Vote
from psycopg.pq import TransactionStatus
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError
from sqlalchemy.orm import Session
from tests.onegov.election_day.common import login
from unittest.mock import patch
from webtest import TestApp as Client
from webtest import Upload


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..conftest import TestApp


def create_vote(app: TestApp) -> None:
    client = Client(app)
    login(client)
    new = client.get('/manage/votes/new-vote')
    new.form['external_id'] = '100'
    new.form['title_de'] = 'Vote'
    new.form['date'] = '2015-01-01'
    new.form['domain'] = 'federation'
    new.form.submit()


def create_election(
    app: TestApp,
    type: str,
    create_compound: bool = False
) -> None:

    client = Client(app)
    login(client)
    new = client.get('/manage/elections/new-election')
    new.form['external_id'] = '200'
    new.form['title_de'] = 'Election'
    new.form['date'] = '2015-01-01'
    new.form['mandates'] = 1
    new.form['type'] = type
    new.form['domain'] = 'municipality'
    new.form.submit()

    if create_compound:
        new = client.get('/manage/election-compounds/new-election-compound')
        new.form['external_id'] = '300'
        new.form['title_de'] = 'Elections'
        new.form['date'] = '2015-01-01'
        new.form['municipality_elections'] = ['election']
        new.form['domain'] = 'canton'
        new.form['domain_elections'] = 'municipality'
        new.form.submit()


def test_view_rest_authenticate(election_day_app_zg: TestApp) -> None:
    client = Client(election_day_app_zg)

    client.post('/upload', status=401)

    client.authorization = ('Basic', ('', 'password'))
    client.post('/upload', status=401)

    collection = UploadTokenCollection(election_day_app_zg.session())
    token_str = str(collection.create().token)
    transaction.commit()
    client.post('/upload', status=401)

    client.authorization = ('Basic', ('', token_str))
    client.post('/upload', status=400)

    for token in collection.query():
        collection.delete(token)
    transaction.commit()
    client.post('/upload', status=401)


def test_view_rest_validation(election_day_app_zg: TestApp) -> None:
    token = UploadTokenCollection(election_day_app_zg.session()).create()
    token_str = str(token.token)
    transaction.commit()

    client = Client(election_day_app_zg)
    client.authorization = ('Basic', ('', token_str))

    # No parameters
    result = client.post('/upload', status=400).json
    assert result['status'] == 'error'
    assert result['errors'] == {
        'id': [{'message': 'This field is required.'}],
        'results': [{'message': 'This field is required.'}],
        'type': [{'message': 'This field is required.'}],
    }

    # Invalid type #1
    result = client.post('/upload', status=400, params=(('type', 'xyz'),)).json
    assert result['errors']['type'] == [{'message': 'Not a valid choice.'}]

    # Invalid type #2 (file instead of string as type)
    params = (
        ('type', Upload('delivery.xml', 'a'.encode('utf-8'))),
        ('results', Upload('delivery.xml', 'a'.encode('utf-8'))),
    )
    result = client.post('/upload', params=params, status=400).json
    assert result['status'] == 'error'
    assert 'type' in result['errors']
    assert result['errors']['type'] == [
        {'message': 'Not a valid choice.'},
        {'message': 'A file was submitted instead of a string. '
                    'Use --form "type=xml" instead of --form "type=@file"'}
    ]

    # No vote
    params = (  # type:ignore[assignment]
        ('id', 'vote-id'),
        ('type', 'vote'),
        ('results', Upload('results.csv', 'a'.encode('utf-8'))),
    )
    result = client.post('/upload', status=400, params=params).json
    assert result['errors']['id'] == [{'message': 'Invalid id'}]

    # No election or compound
    params = (  # type:ignore[assignment]
        ('id', 'election-id'),
        ('type', 'election'),
        ('results', Upload('results.csv', 'a'.encode('utf-8'))),
    )
    result = client.post('/upload', status=400, params=params).json
    assert result['errors']['id'] == [{'message': 'Invalid id'}]

    # Wrong election type
    create_election(election_day_app_zg, 'majorz')
    params = (  # type:ignore[assignment]
        ('id', 'election'),
        ('type', 'parties'),
        ('results', Upload('results.csv', 'a'.encode('utf-8'))),
    )
    result = client.post('/upload', status=400, params=params).json
    assert result['errors']['id'] == [{
        'message': 'Use an election based on proportional representation'
    }]


def test_view_rest_translations(election_day_app_zg: TestApp) -> None:
    token = UploadTokenCollection(election_day_app_zg.session()).create()
    token_str = str(token.token)
    transaction.commit()

    client = Client(election_day_app_zg)
    client.authorization = ('Basic', ('', token_str))

    params = (
        ('id', 'vote-id'),
        ('type', 'vote'),
        ('results', Upload('results.csv', 'a'.encode('utf-8'))),
    )

    # Default
    result = client.post('/upload', status=400).json
    assert result['errors']['id'][0]['message'] == 'This field is required.'

    result = client.post('/upload', status=400, params=params).json
    assert result['errors']['id'][0]['message'] == 'Invalid id'

    # Invalid header
    headers = {'Accept-Language': 'xxx'}
    result = client.post('/upload', status=400, headers=headers).json
    assert result['errors']['id'][0]['message'] == 'This field is required.'

    result = client.post('/upload', status=400, headers=headers, params=params)
    result = result.json
    assert result['errors']['id'][0]['message'] == 'Invalid id'

    # German
    headers = {'Accept-Language': 'de_CH'}
    result = client.post('/upload', status=400, headers=headers).json
    assert result['errors']['id'][0]['message'] == 'Dieses Feld wird benötigt.'

    result = client.post('/upload', status=400, headers=headers, params=params)
    result = result.json
    assert result['errors']['id'][0]['message'] == 'Ungültige ID'


def test_view_rest_vote(election_day_app_zg: TestApp) -> None:
    token = UploadTokenCollection(election_day_app_zg.session()).create()
    token_str = str(token.token)
    transaction.commit()

    client = Client(election_day_app_zg)
    client.authorization = ('Basic', ('', token_str))

    create_vote(election_day_app_zg)

    for id_ in ('vote', '100'):
        params = (
            ('id', id_),
            ('type', 'vote'),
            ('results', Upload('results.csv', 'a'.encode('utf-8'))),
        )
        with patch(
            'onegov.election_day.views.upload.rest.import_vote_internal',
            return_value=[]
        ) as import_:
            result = client.post('/upload', params=params)
            assert result.json['status'] == 'success'

            assert import_.called
            assert isinstance(import_.call_args[0][0], Vote)
            assert isinstance(import_.call_args[0][1], Canton)
            assert isinstance(import_.call_args[0][2], BytesIO)
            assert import_.call_args[0][3] == 'application/octet-stream'


def test_view_rest_majorz(election_day_app_zg: TestApp) -> None:
    token = UploadTokenCollection(election_day_app_zg.session()).create()
    token_str = str(token.token)
    transaction.commit()

    client = Client(election_day_app_zg)
    client.authorization = ('Basic', ('', token_str))

    create_election(election_day_app_zg, 'majorz')

    for id_ in ('election', '200'):
        params = (
            ('id', id_),
            ('type', 'election'),
            ('results', Upload('results.csv', 'a'.encode('utf-8'))),
        )
        with patch(
            (
                'onegov.election_day.views.upload.rest.'
                'import_election_internal_majorz'
            ),
            return_value=[]
        ) as import_:
            result = client.post('/upload', params=params)
            assert result.json['status'] == 'success'

            assert import_.called
            assert isinstance(import_.call_args[0][0], Election)
            assert isinstance(import_.call_args[0][1], Canton)
            assert isinstance(import_.call_args[0][2], BytesIO)
            assert import_.call_args[0][3] == 'application/octet-stream'


def test_view_rest_proporz(election_day_app_zg: TestApp) -> None:
    token = UploadTokenCollection(election_day_app_zg.session()).create()
    token_str = str(token.token)
    transaction.commit()

    client = Client(election_day_app_zg)
    client.authorization = ('Basic', ('', token_str))

    create_election(election_day_app_zg, 'proporz', True)

    # election
    for id_ in ('election', '200'):
        with patch(
            (
                'onegov.election_day.views.upload.rest.'
                'import_election_internal_proporz'
            ),
            return_value=[]
        ) as import_:
            params = (
                ('id', id_),
                ('type', 'election'),
                ('results', Upload('results.csv', 'a'.encode('utf-8'))),
            )
            result = client.post('/upload', params=params)
            assert result.json['status'] == 'success'

            assert import_.called
            assert isinstance(import_.call_args[0][0], Election)
            assert isinstance(import_.call_args[0][1], Canton)
            assert isinstance(import_.call_args[0][2], BytesIO)
            assert import_.call_args[0][3] == 'application/octet-stream'

    # compound
    for id_ in ('elections', '300'):
        with patch(
            (
                'onegov.election_day.views.upload.rest.'
                'import_election_compound_internal'
            ),
            return_value=[]
        ) as import_:
            params = (
                ('id', id_),
                ('type', 'election'),
                ('results', Upload('results.csv', 'a'.encode('utf-8'))),
            )
            result = client.post('/upload', params=params)
            assert result.json['status'] == 'success'

            assert import_.called
            assert isinstance(import_.call_args[0][0], ElectionCompound)
            assert isinstance(import_.call_args[0][1], Canton)
            assert isinstance(import_.call_args[0][2], BytesIO)
            assert import_.call_args[0][3] == 'application/octet-stream'


def test_view_rest_parties(election_day_app_zg: TestApp) -> None:
    token = UploadTokenCollection(election_day_app_zg.session()).create()
    token_str = str(token.token)
    transaction.commit()

    client = Client(election_day_app_zg)
    client.authorization = ('Basic', ('', token_str))

    create_election(election_day_app_zg, 'proporz', True)

    # election
    for id_ in ('election', '200'):
        with patch(
            'onegov.election_day.views.upload.rest.'
            'import_party_results_internal',
            return_value=[]
        ) as import_:
            params = (
                ('id', id_),
                ('type', 'parties'),
                ('results', Upload('results.csv', 'a'.encode('utf-8'))),
            )
            result = client.post('/upload', params=params)
            assert result.json['status'] == 'success'

            assert import_.called
            assert isinstance(import_.call_args[0][0], Election)
            assert isinstance(import_.call_args[0][1], Canton)
            assert isinstance(import_.call_args[0][2], BytesIO)
            assert import_.call_args[0][3] == 'application/octet-stream'

    # compound
    for id_ in ('elections', '300'):
        with patch(
            'onegov.election_day.views.upload.rest.'
            'import_party_results_internal',
            return_value=[]
        ) as import_:
            params = (
                ('id', id_),
                ('type', 'parties'),
                ('results', Upload('results.csv', 'a'.encode('utf-8'))),
            )
            result = client.post('/upload', params=params)
            assert result.json['status'] == 'success'

            assert import_.called
            assert isinstance(import_.call_args[0][0], ElectionCompound)
            assert isinstance(import_.call_args[0][1], Canton)
            assert isinstance(import_.call_args[0][2], BytesIO)
            assert import_.call_args[0][3] == 'application/octet-stream'


def test_view_rest_xml(
    election_day_app_zg: TestApp,
    caplog: pytest.LogCaptureFixture
) -> None:
    token = UploadTokenCollection(election_day_app_zg.session()).create()
    token_str = str(token.token)
    transaction.commit()

    client = Client(election_day_app_zg)
    client.authorization = ('Basic', ('', token_str))

    params = (
        ('type', 'xml'),
        ('results', Upload('delivery.xml', 'a'.encode('utf-8'))),
    )
    with patch(
        'onegov.election_day.views.upload.rest.import_ech',
        return_value=([], set(), set())
    ) as import_:
        result = client.post('/upload', params=params)
        assert result.json['status'] == 'success'

        assert import_.called
        assert isinstance(import_.call_args[0][0], Canton)
        assert isinstance(import_.call_args[0][1], BytesIO)
        assert isinstance(import_.call_args[0][2], Session)

    # warning doesn't abort; logged, not echoed. side effect mirrors the real
    # import, which builds and logs hints via expats_hint_errors
    def fake_import_ech(*args: object, **kwargs: object) -> object:
        return expats_hint_errors({9170}), set(), set()

    with patch(
        'onegov.election_day.views.upload.rest.import_ech',
        side_effect=fake_import_ech
    ), caplog.at_level(logging.WARNING, logger='onegov.election_day'):
        result = client.post('/upload', params=params)
        assert result.json['status'] == 'success'
        assert result.json['errors'] == {}
        assert 'warnings' not in result.json

        # hint reaches us via the log, not the response
        assert any('9170' in r.message for r in caplog.records)


def test_savepoint_rollback_blocked_by_activate_schema(
    election_day_app_zg: TestApp,
) -> None:
    """OGC-3223: ROLLBACK TO SAVEPOINT must reach PostgreSQL even on INERROR
    connections so that begin_nested() recovery works.

    activate_schema and limit_session_lifetime both fire on every cursor
    execution via before_cursor_execute. They now return early for ROLLBACK TO
    SAVEPOINT statements, letting the ROLLBACK reach PostgreSQL and return the
    connection to INTRANS.
    """

    app = election_day_app_zg
    schema = app.session_manager.session().info['schema']
    engine = app.session_manager.engine

    with engine.connect().execution_options(schema=schema) as conn:
        conn.execute(text('SELECT 1'))
        raw = conn.connection.driver_connection
        assert raw is not None

        nested = conn.begin_nested()

        with pytest.raises(DatabaseError):
            conn.execute(text('SELECT 1/0'))

        assert raw.info.transaction_status == TransactionStatus.INERROR

        nested.rollback()

        # INTRANS: ROLLBACK TO SAVEPOINT reached PostgreSQL and recovered.
        assert raw.info.transaction_status == TransactionStatus.INTRANS

        result = conn.execute(text('SELECT 1'))
        assert result.scalar() == 1


@pytest.mark.xfail(reason='This test fails when measuring test durations')
@pytest.mark.parametrize('trigger_sql', [
    pytest.param('SELECT 1/0', id='division_by_zero'),
    pytest.param(
        "SET statement_timeout='1ms'; SELECT pg_sleep(1)",
        id='statement_timeout',
    ),
])
def test_infailedsqltransaction_after_corrupt_pool_connection(
    election_day_app_zg: TestApp,
    trigger_sql: str,
) -> None:
    """OGC-3223: a connection returned to the pool with an aborted PostgreSQL
    transaction causes InFailedSqlTransaction on the next request's SET
    search_path. The error surfaces visibly; psycopg2.InternalError is in
    DB_CONNECTION_ERRORS so the server returns 503 in production.

    Two triggers: division_by_zero (any PostgreSQL error leaves INERROR) and
    statement_timeout (QueryCanceled leaves the connection in INERROR).
    """
    from sqlalchemy.pool.base import ResetStyle

    app = election_day_app_zg
    pool = app.session_manager.engine.pool

    app.session_manager.session_factory.remove()
    pool.dispose()

    # Return a connection with an aborted transaction to the pool
    # without ROLLBACK.
    raw = app.session_manager.engine.raw_connection()
    assert raw.driver_connection is not None
    cursor = raw.driver_connection.cursor()
    for statement in trigger_sql.split(';'):
        try:
            cursor.execute(statement.strip())
        except Exception:
            break
    original = pool._reset_on_return
    pool._reset_on_return = ResetStyle.reset_none
    try:
        raw.close()
    finally:
        pool._reset_on_return = original

    # The first request must fail visibly with InFailedSqlTransaction raised
    # from activate_schema's SET search_path. The handlers only return early
    # for ROLLBACK TO SAVEPOINT statements; all other statements on INERROR
    # connections fail naturally and surface in Sentry.
    with pytest.raises(psycopg.errors.InFailedSqlTransaction):
        # FIXME: When running the entire test suite synchronously for
        #        measuring the test durations this will emit a 503 instead
        #        of raising the application. This is what should happen
        #        in production, because of `Framework.handle_exception`
        #        but in testing we use `webtest.Client` to run the requests
        #        which does not capture exceptions in the way our `Server`
        #        class does, so we should be seeing the exception...
        Client(app).get('/')

    # The failure is self-healing: transaction_tween catches the exception,
    # calls manager.abort() → session.rollback() → ROLLBACK on the DBAPI
    # connection, which clears INERROR and returns the connection to IDLE.
    # A follow-up request must succeed.
    assert Client(app).get('/').status_int == 200

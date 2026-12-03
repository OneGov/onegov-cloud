import pytest
import transaction

from onegov.core.utils import module_path
from onegov.intranet import IntranetApp
from onegov.town6.initial_content import builtin_form_definitions
from onegov.town6.initial_content import create_new_organisation
from onegov.user import User
from sqlalchemy.orm.session import close_all_sessions
from tests.shared import Client as BaseClient
from tests.shared.utils import create_app


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Iterator


class TestIntranetApp(IntranetApp):
    __test__ = False
    maildir: str


class Client[AppT: IntranetApp = TestIntranetApp](BaseClient[AppT]):
    skip_n_forms = 1
    use_intercooler = True


@pytest.fixture(scope='session')
def forms() -> 'Iterator[list[tuple[str, str, str]]]':
    yield list(builtin_form_definitions(
        module_path('onegov.town6', 'forms/builtin/de')))


@pytest.fixture(scope='function')
def intranet_app(request: pytest.FixtureRequest) -> TestIntranetApp:
    app = create_app(
        TestIntranetApp,
        request,
        enable_search=False,
        websockets={
            'client_url': 'ws://localhost:8766',
            'manage_url': 'ws://localhost:8766',
            'manage_token': 'super-super-secret-token'
        }
    )
    session = app.session()

    forms = request.getfixturevalue('forms')
    create_new_organisation(
        app, 'Govikon', 'mails@govikon.ch', forms, create_files=False)

    test_password = request.getfixturevalue('test_password')
    session.add(User(
        username='admin@example.org',
        password_hash=test_password,
        role='admin'
    ))

    transaction.commit()
    close_all_sessions()

    return app


@pytest.fixture(scope='function')
def client(intranet_app: TestIntranetApp) -> Client[TestIntranetApp]:
    return Client(intranet_app)

from onegov.fsi.cli import fetch_users
from onegov.user import UserCollection
from unittest.mock import patch


class FakeLDAPConnection:
    entries: list[object] = []

    def search(self, *args: object, **kwargs: object) -> bool:
        return True


class FakeLDAPClient:
    """ Stands in for an LDAP server that returns no users, so fetch-users
    deactivates all previously synced users. """

    def __init__(self, *args: object, **kwargs: object) -> None:
        self.connection = FakeLDAPConnection()

    def try_configuration(self) -> None:
        pass


class FakeRequest:
    def __init__(self, app: object, session: object) -> None:
        self.app = app
        self.session = session


def test_fetch_users_deactivation_clears_source(fsi_app: object) -> None:
    # a user deactivated by the LDAP import must have its source cleared,
    # otherwise it can no longer be reactivated through the UI (OGC-2682)
    session = fsi_app.session()  # type: ignore[attr-defined]
    users = UserCollection(session)
    user = users.add('ldap@example.org', 'pw', role='editor', active=True)
    user.source = 'ldap'
    user.source_id = 'x'

    with patch('onegov.fsi.cli.LDAPClient', FakeLDAPClient):
        fetch_users(
            FakeRequest(fsi_app, session),  # type: ignore[arg-type]
            'ldap-server', 'user', 'password',
            'admin-group', 'editor-group',
        )

    disabled = users.by_username('ldap@example.org')
    assert disabled is not None
    assert disabled.active is False
    assert disabled.source is None
    assert disabled.source_id is None

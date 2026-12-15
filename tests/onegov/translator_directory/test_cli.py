from click.testing import CliRunner
from onegov.translator_directory.cli import cli, fetch_users, LANGUAGES
from onegov.translator_directory.models.language import Language
from onegov.user import UserCollection
from transaction import commit
from unittest.mock import patch


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.orm import SessionManager
    from sqlalchemy.orm import Query, Session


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


def test_fetch_users_deactivation_clears_source(
    translator_app: object
) -> None:
    # a user deactivated by the LDAP import must have its source cleared,
    # otherwise it can no longer be reactivated through the UI (OGC-2682)
    session = translator_app.session()  # type: ignore[attr-defined]
    users = UserCollection(session)
    user = users.add('ldap@example.org', 'pw', role='editor', active=True)
    user.source = 'ldap'
    user.source_id = 'x'

    with patch(
        'onegov.translator_directory.cli.LDAPClient', FakeLDAPClient
    ):
        fetch_users(
            FakeRequest(translator_app, session),  # type: ignore[arg-type]
            'ldap-server', 'user', 'password',
            'admin-group', 'editor-group',
        )

    disabled = users.by_username('ldap@example.org')
    assert disabled is not None
    assert disabled.active is False
    assert disabled.source is None
    assert disabled.source_id is None


def test_create_languages(
    cfg_path: str,
    session_manager: SessionManager
) -> None:

    runner = CliRunner()
    session_manager.ensure_schema_exists('translator_directory')
    session_manager.set_current_schema('translator_directory-deadbeef')

    def languages() -> Query[Language]:
        return get_session().query(Language)

    def by_name(name: str) -> Language:
        return languages().filter(Language.name == name).one()

    def get_session() -> Session:
        return session_manager.session()

    # recreate from scratch
    result = runner.invoke(cli, [
        '--config', cfg_path,
        '--select', '/translator_directory/deadbeef',
        'create-languages'
    ], catch_exceptions=False)
    assert result.exit_code == 0
    assert f'Inserted {len(LANGUAGES)} languages' in result.output
    assert languages().count() == len(LANGUAGES)

    # add lorem language manually
    get_session().add(Language(name='Lorem'))
    commit()
    assert languages().count() == len(LANGUAGES) + 1

    # manually add language
    result = runner.invoke(cli, [
        '--config', cfg_path,
        '--select', '/translator_directory/deadbeef',
        'create-languages'
    ], catch_exceptions=False)
    assert result.exit_code == 0
    assert 'Inserted 0 languages' in result.output
    assert 'Language \'Lorem\' is unknown' in result.output
    assert languages().count() == len(LANGUAGES) + 1

    # manually rename language
    languages().first().name += ' RENAMED'  # type: ignore[union-attr]
    commit()
    result = runner.invoke(cli, [
        '--config', cfg_path,
        '--select', '/translator_directory/deadbeef',
        'create-languages'
    ], catch_exceptions=False)
    assert result.exit_code == 0
    assert 'Inserted 1 languages' in result.output
    assert 'Language \'Afrikaans RENAMED\' is unknown' in result.output
    assert 'Language \'Lorem\' is unknown' in result.output
    assert languages().count() == len(LANGUAGES) + 2

    # manually delete languages, then recreate
    get_session().delete(by_name('Afrikaans RENAMED'))
    get_session().delete(by_name('Lorem'))
    get_session().delete(languages().first())
    get_session().delete(languages().first())
    commit()
    result = runner.invoke(cli, [
        '--config', cfg_path,
        '--select', '/translator_directory/deadbeef',
        'create-languages'
    ], catch_exceptions=False)
    assert result.exit_code == 0
    assert 'Inserted 2 languages' in result.output
    assert 'unknown' not in result.output
    assert languages().count() == len(LANGUAGES)

    # execute dry run
    result = runner.invoke(cli, [
        '--config', cfg_path,
        '--select', '/translator_directory/deadbeef',
        'create-languages',
        '--dry-run'
    ], catch_exceptions=False)
    assert result.exit_code == 0
    assert 'Inserted 0 languages' in result.output
    assert 'unknown' not in result.output
    assert 'Aborting transaction' in result.output
    assert languages().count() == len(LANGUAGES)


def test_delete_languages(
    cfg_path: str,
    session_manager: SessionManager
) -> None:

    runner = CliRunner()
    session_manager.ensure_schema_exists('translator_directory')
    session_manager.set_current_schema('translator_directory-deadbeef')

    def languages() -> Query[Language]:
        return get_session().query(Language)

    def by_name(name: str) -> Language:
        return languages().filter(Language.name == name).one()

    def get_session() -> Session:
        return session_manager.session()

    # add some languages
    for name in ('Lorem', 'Ipsum', 'Dolor'):
        get_session().add(Language(name=name))
    commit()
    assert languages().count() == 3

    # dry run
    result = runner.invoke(cli, [
        '--config', cfg_path,
        '--select', '/translator_directory/deadbeef',
        'force-delete-languages',
        '--dry-run',
    ], input='y', catch_exceptions=False)
    assert result.exit_code == 0
    assert 'Aborting transaction' in result.output
    assert languages().count() == 3

    # delete all languages, missing confirmation
    result = runner.invoke(cli, [
        '--config', cfg_path,
        '--select', '/translator_directory/deadbeef',
        'force-delete-languages',
    ], input='panic!', catch_exceptions=False)
    assert result.exit_code == 0
    assert 'Aborting transaction' in result.output
    assert languages().count() == 3

    # finally delete all languages
    result = runner.invoke(cli, [
        '--config', cfg_path,
        '--select', '/translator_directory/deadbeef',
        'force-delete-languages',
    ], input='y', catch_exceptions=False)
    assert result.exit_code == 0
    assert languages().count() == 0

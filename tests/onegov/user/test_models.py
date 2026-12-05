from freezegun import freeze_time
from onegov.user import RoleMapping
from onegov.user import User
from onegov.user import UserGroup
from unittest.mock import call
from unittest.mock import patch


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.orm import Session


class DummyBrowserSession:
    def __init__(self, token: str) -> None:
        self._token = token

    def flush(self) -> None:
        pass


class DummyRequest:
    def __init__(self, token: str) -> None:
        self.client_addr = '127.0.0.1'
        self.user_agent = 'Mozilla/5.0'
        self.browser_session = DummyBrowserSession(token)
        self.app = None


def test_user_initials() -> None:
    user = User(username='admin')
    assert user.initials == 'A'

    user = User(username='nathan.drake@example.org')
    assert user.initials == 'ND'

    user = User(username='a.b.c.d.e.f')
    assert user.initials == 'AB'

    user = User(username='.a..b...c..')
    assert user.initials == 'AB'

    user = User(username='.@example.org')
    assert user.initials == '?'

    user = User(username='victor', realname='Victor Sullivan')
    assert user.initials == 'VS'

    user = User(username='burns', realname='Charles Montgomery Burns')
    assert user.initials == 'CB'


def test_user_deactivate() -> None:
    # deactivating must clear the source, otherwise a user with a source
    # (e.g. LDAP) can no longer be reactivated through the UI (OGC-2682)
    user = User(
        username='nathan', password='pwd', role='editor',
        active=True, source='ldap', source_id='nathan'
    )
    user.deactivate()
    assert user.active is False
    assert user.source is None
    assert user.source_id is None


def test_user_title(session: Session) -> None:
    user = User(username='admin')
    assert user.title == 'admin'

    user = User(username='nathan', realname="Nathan Drake")
    assert user.title == "Nathan Drake"


def test_user_group(session: Session) -> None:
    session.add(User(username='nathan', password='pwd', role='editor'))
    session.add(UserGroup(name='group'))
    session.flush()
    user = session.query(User).one()
    group = session.query(UserGroup).one()

    assert user.groups == []
    assert group.users.all() == []

    user.groups = [group]
    assert user.groups == [group]
    assert group.users.one() == user


def test_polymorphism_user(session: Session) -> None:

    class MyUser(User):
        __mapper_args__ = {'polymorphic_identity': 'my'}

    class MyOtherUser(User):
        __mapper_args__ = {'polymorphic_identity': 'other'}

    session.add(User(username='default', password='pwd', role='editor'))
    session.add(MyUser(username='my', password='pwd', role='editor'))
    session.add(MyOtherUser(username='other', password='pwd', role='editor'))
    session.flush()

    assert session.query(User).count() == 3
    assert session.query(MyUser).one().username == 'my'
    assert session.query(MyOtherUser).one().username == 'other'


def test_polymorphism_group(session: Session) -> None:

    class MyGroup(UserGroup):
        __mapper_args__ = {'polymorphic_identity': 'my'}

    class MyOtherGroup(UserGroup):
        __mapper_args__ = {'polymorphic_identity': 'other'}

    session.add(UserGroup(name='original'))
    session.add(MyGroup(name='my'))
    session.add(MyOtherGroup(name='other'))
    session.flush()

    assert session.query(UserGroup).count() == 3
    assert session.query(MyGroup).one().name == 'my'
    assert session.query(MyOtherGroup).one().name == 'other'


def test_user_save_session() -> None:
    user = User()
    assert not user.sessions

    with patch('onegov.user.models.user.remembered') as remembered:
        remembered.return_value = True

        with freeze_time('2016-09-01 12:00'):
            user.save_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]

        with freeze_time('2016-10-01 12:00'):
            user.save_current_session(DummyRequest('yyy'))  # type: ignore[arg-type]

        assert user.sessions == {
            'xxx': {
                'address': '127.0.0.1',
                'timestamp': '2016-09-01T12:00:00',
                'agent': 'Mozilla/5.0'
            },
            'yyy': {
                'address': '127.0.0.1',
                'timestamp': '2016-10-01T12:00:00',
                'agent': 'Mozilla/5.0'
            }
        }


def test_user_remove_session() -> None:
    user = User()
    assert not user.sessions

    with patch('onegov.user.models.user.remembered') as remembered:
        remembered.return_value = True

        user.save_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]
        user.save_current_session(DummyRequest('yyy'))  # type: ignore[arg-type]
        assert user.sessions is not None
        assert 'xxx' in user.sessions
        assert 'yyy' in user.sessions

        user.remove_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]
        assert 'xxx' not in user.sessions
        assert 'yyy' in user.sessions


def test_user_logout_all_sessions() -> None:
    user = User()
    assert not user.sessions

    with patch('onegov.user.models.user.remembered') as remembered:
        with patch('onegov.user.models.user.forget') as forget:
            remembered.return_value = True

            user.save_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]
            user.save_current_session(DummyRequest('yyy'))  # type: ignore[arg-type]
            assert user.sessions is not None
            assert 'xxx' in user.sessions
            assert 'yyy' in user.sessions

            count = user.logout_all_sessions(DummyRequest('zzz').app)  # type: ignore[arg-type]
            assert count == 2
            assert call(None, 'xxx') in forget.mock_calls
            assert call(None, 'yyy') in forget.mock_calls


def test_user_change_username() -> None:
    user = User(username='old@example.org')

    with (
        patch('onegov.user.models.user.remembered') as remembered,
        patch('onegov.user.models.user.forget') as forget
    ):
        remembered.return_value = True

        user.save_current_session(DummyRequest('sess1'))  # type: ignore[arg-type]
        assert user.sessions is not None
        assert 'sess1' in user.sessions

        user.change_username('new@example.org', DummyRequest('zzz').app)  # type: ignore[arg-type]

        assert call(None, 'sess1') in forget.mock_calls
        assert user.username == 'new@example.org'


def test_user_cleanup_sessions() -> None:
    user = User()
    assert not user.sessions

    with (
        patch('onegov.user.models.user.remembered') as remembered,
        patch('onegov.user.models.user.forget')
    ):
        # ... implicit
        remembered.return_value = True
        user.save_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]
        assert user.sessions is not None
        assert 'xxx' in user.sessions

        remembered.return_value = False
        user.cleanup_sessions(DummyRequest('zzz').app)  # type: ignore[arg-type]
        assert 'xxx' not in user.sessions

        # ... while adding
        remembered.return_value = True
        user.save_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]
        assert 'xxx' in user.sessions

        remembered.return_value = False
        user.save_current_session(DummyRequest('yyy'))  # type: ignore[arg-type]
        assert 'xxx' not in user.sessions
        assert 'yyy' in user.sessions

        # ... while removing
        remembered.return_value = True
        user.save_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]
        user.save_current_session(DummyRequest('yyy'))  # type: ignore[arg-type]
        assert 'xxx' in user.sessions
        assert 'yyy' in user.sessions

        remembered.return_value = False
        user.remove_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]
        assert 'xxx' not in user.sessions
        assert 'yyy' not in user.sessions

        # ... while logging out
        remembered.return_value = True
        user.save_current_session(DummyRequest('xxx'))  # type: ignore[arg-type]
        user.save_current_session(DummyRequest('yyy'))  # type: ignore[arg-type]
        assert 'xxx' in user.sessions
        assert 'yyy' in user.sessions

        remembered.return_value = False
        user.logout_all_sessions(DummyRequest('zzz').app)  # type: ignore[arg-type]
        assert 'xxx' not in user.sessions
        assert 'yyy' not in user.sessions


def test_role_mapping(session: Session) -> None:
    user = User(username='nathan', password='pwd', role='editor')
    group = UserGroup(name='group')
    session.add(user)
    session.add(group)
    session.flush()

    session.add(
        RoleMapping(
            username=user.username,
            content_type='my_type',
            content_id='1',
            role='admin'
        )
    )
    session.add(
        RoleMapping(
            group_id=group.id,
            content_type='my_type',
            content_id='2',
            role='editor'
        )
    )
    session.add(
        RoleMapping(
            username=user.username,
            group_id=group.id,
            content_type='my_type',
            content_id='2',
            role='member'
        )
    )

    assert user.role_mappings.count() == 2
    assert group.role_mappings.count() == 2
    assert {item.role for item in user.role_mappings} == {'admin', 'member'}
    assert {item.role for item in group.role_mappings} == {'editor', 'member'}

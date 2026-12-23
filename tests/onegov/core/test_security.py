import morepath
import onegov.core.security

from onegov.core.framework import Framework
from onegov.core.security import Public, Personal, Private, Secret
from onegov.core.security import forget, remembered
from webtest import TestApp as Client


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.request import CoreRequest
    from onegov.core.security.permissions import Intent
    from onegov.core.types import JSON_ro
    from webob import Response


def spawn_basic_permissions_app(redis_url: str) -> Framework:

    class App(Framework):
        pass

    class Root:
        pass

    @App.path(path='', model=Root)
    def get_root() -> Root:
        return Root()

    @App.setting(section='roles', name='supporter')
    def get_supporter_role() -> set[type[Intent]]:
        # a custom role without access to private models
        return {Public, Personal}

    @App.path(path='/hidden')
    class HiddenFromPublic:
        access = 'private'

    @App.view(model=Root, name='public', permission=Public)
    def public_view(self: Root, request: CoreRequest) -> str:
        return 'public'

    @App.json(model=Root, name='accesses', permission=Public)
    def accesses_view(self: Root, request: CoreRequest) -> JSON_ro:
        return request.available_accesses

    @App.view(model=Root, name='private', permission=Private)
    def private_view(self: Root, request: CoreRequest) -> str:
        return 'private'

    @App.view(model=Root, name='personal', permission=Personal)
    def personal_view(self: Root, request: CoreRequest) -> str:
        return 'personal'

    @App.view(model=Root, name='secret', permission=Secret)
    def secret_view(self: Root, request: CoreRequest) -> str:
        return 'secret'

    @App.path(path='/members')
    class MembersOnly:
        access = 'member'

    @App.path(path='/published')
    class Published:
        published = True

    @App.path(path='/unpublished')
    class Unpublished:
        published = False

    @App.path(path='/unpublished-members')
    class UnpublishedMembersOnly:
        access = 'member'
        published = False

    @App.view(model=HiddenFromPublic, permission=Public)
    def hidden_from_public_view(self: Root, request: CoreRequest) -> str:
        return 'hidden'

    @App.view(model=MembersOnly, permission=Public)
    def members_only_view(self: MembersOnly, request: CoreRequest) -> str:
        return 'members'

    @App.view(model=Published, permission=Public)
    def published_view(self: Published, request: CoreRequest) -> str:
        return 'published'

    @App.view(model=Unpublished, permission=Public)
    def unpublished_view(self: Unpublished, request: CoreRequest) -> str:
        return 'unpublished'

    @App.view(model=UnpublishedMembersOnly, permission=Public)
    def unpublished_members_only_view(
        self: UnpublishedMembersOnly,
        request: CoreRequest
    ) -> str:
        return 'unpublished-members'

    @App.view(
        model=Root,
        name='login',
        permission=Public,
        request_method='POST'
    )
    def login(self: Root, request: CoreRequest) -> None:
        userid = request.params.get('userid')
        uid = request.params.get('userid')
        groupid = request.params.get('groupid')
        role = request.params.get('role')
        identity = request.app.application_bound_identity(
            userid, uid, groupid, role  # type: ignore[arg-type]
        )

        @request.after
        def remember(response: Response) -> None:
            request.app.remember_identity(response, request, identity)

    @App.view(model=Root, name='logout', permission=Private)
    def logout(self: Root, request: CoreRequest) -> None:

        @request.after
        def forget(response: Response) -> None:
            request.app.forget_identity(response, request)

    # the scan is required (happens automatically if using onegov.server)
    morepath.scan(onegov.core.security)

    app = App()
    app.namespace = 'test'
    app.configure_application(identity_secure=False, redis_url=redis_url)
    app.set_application_id('test/app')

    return app


def test_anonymous_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))

    assert client.get('/public').text == 'public'
    assert client.get('/personal', expect_errors=True).status_code == 403
    assert client.get('/private', expect_errors=True).status_code == 403
    assert client.get('/secret', expect_errors=True).status_code == 403
    assert client.get('/logout', expect_errors=True).status_code == 403
    assert client.get('/hidden', expect_errors=True).status_code == 403


def test_personal_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))
    # use the userid 'admin' to be sure that we don't let it matter
    client.post(
        '/login',
        {'userid': 'admin', 'uid': '1', 'groupid': 'admins', 'role': 'member'}
    )

    assert client.get('/public').text == 'public'
    assert client.get('/personal').text == 'personal'
    assert client.get('/private', expect_errors=True).status_code == 403
    assert client.get('/secret', expect_errors=True).status_code == 403
    assert client.get('/logout', expect_errors=True).status_code == 403
    assert client.get('/hidden', expect_errors=True).status_code == 403


def test_private_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))
    # use the userid 'admin' to be sure that we don't let it matter
    client.post(
        '/login',
        {'userid': 'admin', 'uid': '1', 'groupid': 'admins', 'role': 'editor'}
    )

    assert client.get('/public').text == 'public'
    assert client.get('/personal').text == 'personal'
    assert client.get('/private').text == 'private'
    assert client.get('/hidden').text == 'hidden'
    assert client.get('/secret', expect_errors=True).status_code == 403

    client.get('/logout')

    assert client.get('/public').text == 'public'
    assert client.get('/personal', expect_errors=True).status_code == 403
    assert client.get('/private', expect_errors=True).status_code == 403
    assert client.get('/secret', expect_errors=True).status_code == 403
    assert client.get('/logout', expect_errors=True).status_code == 403
    assert client.get('/hidden', expect_errors=True).status_code == 403


def test_secret_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))
    # use the userid 'editor' to be sure that we don't let it matter
    client.post(
        '/login',
        {'userid': 'editor', 'uid': '1', 'groupid': 'editors', 'role': 'admin'}
    )

    assert client.get('/public').text == 'public'
    assert client.get('/personal').text == 'personal'
    assert client.get('/private').text == 'private'
    assert client.get('/secret').text == 'secret'
    assert client.get('/hidden').text == 'hidden'

    client.get('/logout')

    assert client.get('/public').text == 'public'
    assert client.get('/personal', expect_errors=True).status_code == 403
    assert client.get('/private', expect_errors=True).status_code == 403
    assert client.get('/secret', expect_errors=True).status_code == 403
    assert client.get('/logout', expect_errors=True).status_code == 403
    assert client.get('/hidden', expect_errors=True).status_code == 403


def test_anonymous_published_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))

    assert client.get('/published').text == 'published'
    assert client.get('/members', expect_errors=True).status_code == 403
    assert client.get('/unpublished', expect_errors=True).status_code == 403
    assert client.get(
        '/unpublished-members', expect_errors=True).status_code == 403


def test_member_published_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))
    client.post(
        '/login',
        {'userid': 'admin', 'uid': '1', 'groupid': 'admins', 'role': 'member'}
    )

    assert client.get('/published').text == 'published'
    assert client.get('/members').text == 'members'
    assert client.get('/unpublished', expect_errors=True).status_code == 403
    assert client.get(
        '/unpublished-members', expect_errors=True).status_code == 403


def test_custom_role_published_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))
    client.post('/login', {
        'userid': 'supporter',
        'uid': '1',
        'groupid': 'supporters',
        'role': 'supporter'
    })

    assert client.get('/published').text == 'published'
    assert client.get('/members').text == 'members'
    assert client.get('/hidden', expect_errors=True).status_code == 403
    assert client.get('/unpublished', expect_errors=True).status_code == 403
    assert client.get(
        '/unpublished-members', expect_errors=True).status_code == 403


def test_available_accesses(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))
    assert client.get('/accesses').json == ['mtan', 'public']

    client.post(
        '/login',
        {'userid': 'member', 'uid': '1', 'groupid': 'group', 'role': 'member'}
    )
    assert client.get('/accesses').json == ['member', 'mtan', 'public']

    client.post('/login', {
        'userid': 'supporter',
        'uid': '1',
        'groupid': 'group',
        'role': 'supporter'
    })
    assert client.get('/accesses').json == ['member', 'mtan', 'public']

    client.post(
        '/login',
        {'userid': 'editor', 'uid': '1', 'groupid': 'group', 'role': 'editor'}
    )
    assert client.get('/accesses').json == []

    client.post(
        '/login',
        {'userid': 'admin', 'uid': '1', 'groupid': 'group', 'role': 'admin'}
    )
    assert client.get('/accesses').json == []


def test_editor_published_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))
    client.post(
        '/login',
        {'userid': 'admin', 'uid': '1', 'groupid': 'admins', 'role': 'editor'}
    )

    assert client.get('/published').text == 'published'
    assert client.get('/members').text == 'members'
    assert client.get('/unpublished').text == 'unpublished'
    assert client.get('/unpublished-members').text == 'unpublished-members'

    client.get('/logout')

    assert client.get('/published').text == 'published'
    assert client.get('/members', expect_errors=True).status_code == 403
    assert client.get('/unpublished', expect_errors=True).status_code == 403
    assert client.get(
        '/unpublished-members', expect_errors=True).status_code == 403


def test_admin_published_access(redis_url: str) -> None:
    client = Client(spawn_basic_permissions_app(redis_url))
    client.post(
        '/login',
        {'userid': 'editor', 'uid': '1', 'groupid': 'editors', 'role': 'admin'}
    )

    assert client.get('/published').text == 'published'
    assert client.get('/members').text == 'members'
    assert client.get('/unpublished').text == 'unpublished'
    assert client.get('/unpublished-members').text == 'unpublished-members'

    client.get('/logout')

    assert client.get('/published').text == 'published'
    assert client.get('/members', expect_errors=True).status_code == 403
    assert client.get('/unpublished', expect_errors=True).status_code == 403
    assert client.get(
        '/unpublished-members', expect_errors=True).status_code == 403


def test_secure_cookie(redis_url: str) -> None:
    app = spawn_basic_permissions_app(redis_url)
    app.identity_secure = True

    client = Client(app)
    client.post(
        '/login',
        {
            'userid': 'editor',
            'uid': '1',
            'groupid': 'editors',
            'role': 'admin'
        },
        extra_environ={'wsgi.url_scheme': 'http'}
    )

    cookie = client.cookiejar._cookies['localhost.local']['/']['session_id']  # type: ignore[attr-defined]
    assert cookie.secure


def test_forget(redis_url: str) -> None:
    app = spawn_basic_permissions_app(redis_url)
    client = Client(app)
    response = client.post(
        '/login',
        {'userid': 'user', 'uid': '1', 'groupid': 'users', 'role': 'admin'}
    )

    session_id = app.unsign(response.request.cookies['session_id'])
    assert session_id is not None
    assert remembered(app, session_id)

    assert client.get('/public').text == 'public'
    assert client.get('/personal').text == 'personal'
    assert client.get('/private').text == 'private'
    assert client.get('/secret').text == 'secret'
    assert client.get('/hidden').text == 'hidden'

    forget(app, session_id)
    assert not remembered(app, session_id)

    assert client.get('/public').text == 'public'
    assert client.get('/personal', expect_errors=True).status_code == 403
    assert client.get('/private', expect_errors=True).status_code == 403
    assert client.get('/secret', expect_errors=True).status_code == 403
    assert client.get('/logout', expect_errors=True).status_code == 403
    assert client.get('/hidden', expect_errors=True).status_code == 403

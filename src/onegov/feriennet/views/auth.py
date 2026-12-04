from __future__ import annotations

import morepath

from onegov.core.security import Public
from onegov.feriennet import FeriennetApp, _
from onegov.feriennet.const import (
    MAGIC_LINK_SALT, MAGIC_LINK_MAX_AGE_S)
from onegov.town6.views.auth import town_handle_registration
from onegov.user import Auth, UserCollection
from onegov.user.forms import RegistrationForm


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.feriennet.request import FeriennetRequest
    from webob import Response


@FeriennetApp.form(
    model=Auth, name='register', template='form.pt',
    permission=Public, form=RegistrationForm
)
def custom_handle_registration(
    self: Auth,
    request: FeriennetRequest,
    form: RegistrationForm
) -> RenderData | Response:

    if request.app.org.meta.get('require_full_age_for_registration', False):
        form.callout = _(  # type:ignore[attr-defined]
            'The user account must be opened by a parent or guardian of '
            'full age.'
        )
    return town_handle_registration(self, request, form)


@FeriennetApp.view(model=Auth, name='magic-login', permission=Public)
def handle_magic_login(
    self: Auth,
    request: FeriennetRequest
) -> Response:
    """ Logs a user in via the signed, time-limited token from the inactivity
    reminder, updating ``last_login`` and thus cancelling the deletion.

    """

    token = request.params.get('token')
    data = request.load_url_safe_token(
        token if isinstance(token, str) else None,
        salt=MAGIC_LINK_SALT,
        max_age=MAGIC_LINK_MAX_AGE_S
    )

    invalid = _('The login link is invalid or has expired.')

    if not data or 'username' not in data:
        request.alert(invalid)
        return morepath.redirect(request.link(self, name='login'))

    username = data.get('username')
    user = UserCollection(request.session).by_username(username)
    if user is None or not user.active:
        request.alert(invalid)
        return morepath.redirect(request.link(self, name='login'))

    # set the message after complete_login, which rotates the session
    response = self.complete_login(user, request)
    request.success(_(
        'You have been logged in. Your account will be kept.'))
    return response

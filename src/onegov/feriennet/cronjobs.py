from __future__ import annotations

import logging

from datetime import datetime, timedelta
from sedate import replace_timezone, utcnow
from sqlalchemy import func

from onegov.feriennet import FeriennetApp, _
from onegov.feriennet.const import (
    INACTIVITY_DAYS,
    INACTIVITY_REMINDER_GRACE_DAYS,
    INACTIVITY_REMINDER_KEY,
    MAGIC_LINK_SALT,
    INACTIVITY_YEARS,
)
from onegov.feriennet.utils import delete_user_and_data
from onegov.org.mail import send_transactional_html_mail
from onegov.user import Auth, User, UserCollection


log = logging.getLogger('onegov.feriennet.cronjobs')


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.feriennet.request import FeriennetRequest


def reminder_sent_at(user: User) -> datetime | None:
    value = (user.data or {}).get(INACTIVITY_REMINDER_KEY)
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = replace_timezone(parsed, 'UTC')
    return parsed


def set_reminder_sent(user: User, when: datetime) -> None:
    user.data = user.data or {}
    user.data[INACTIVITY_REMINDER_KEY] = when.isoformat()


def clear_reminder_sent(user: User) -> None:
    if user.data:
        user.data.pop(INACTIVITY_REMINDER_KEY, None)


def magic_login_link(request: FeriennetRequest, user: User) -> str:
    token = request.new_url_safe_token(
        {'username': user.username}, salt=MAGIC_LINK_SALT)
    auth = Auth(request.app)
    return request.link(
        auth, name='magic-login', query_params={'token': token})


@FeriennetApp.cronjob(hour=6, minute=30, timezone='Europe/Zurich')
def remind_and_delete_inactive_users(request: FeriennetRequest) -> None:
    """ Reminds accounts inactive for two years, then deletes those that
    don't log in within the grace period. Applies to all roles; any login
    (magic link or regular) updates ``last_login`` and cancels the deletion.

    """

    session = request.session
    now = utcnow()
    inactive_before = now - timedelta(days=INACTIVITY_DAYS)
    grace = timedelta(days=INACTIVITY_REMINDER_GRACE_DAYS)

    users = UserCollection(session)
    reminder_key = User.data[INACTIVITY_REMINDER_KEY].astext
    last_activity = func.coalesce(User.last_login, User.created)

    # Phase 1: remind newly inactive accounts
    inactive = users.query().filter(
        last_activity < inactive_before,
        reminder_key.is_(None)
    )
    for user in inactive:
        send_inactivity_reminder(request, user, now + grace, INACTIVITY_YEARS)
        set_reminder_sent(user, now)
        log.info('Sent inactivity reminder to %s', user.username)

    session.flush()

    # Phase 2: delete reminded accounts past grace, or clear if logged in
    # since the reminder
    reminded = users.query().filter(reminder_key.isnot(None)).all()
    for user in reminded:
        sent = reminder_sent_at(user)
        assert sent is not None

        if user.last_login is not None and user.last_login > sent:
            clear_reminder_sent(user)
            continue

        if now - sent < grace:
            continue

        username = user.username
        delete_user_and_data(
            session, user, request.app, cascade_activities=True)
        log.info(
            'Deleted inactive account %s (no login within grace period)',
            username
        )


def send_inactivity_reminder(
    request: FeriennetRequest,
    user: User,
    delete_date: datetime,
    inactive_years: int
) -> None:

    send_transactional_html_mail(
        request=request,
        template='mail_inactivity_reminder.pt',
        subject=request.translate(_(
            'A reminder about your ${organisation} account',
            mapping={'organisation': request.app.org.title}
        )),
        receivers=(user.username, ),
        content={
            'model': user,
            'magic_link': magic_login_link(request, user),
            'delete_date': delete_date,
            'inactive_years': inactive_years,
        }
    )

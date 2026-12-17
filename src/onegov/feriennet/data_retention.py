""" Automatic archival and deletion of old periods and inactive accounts.

Nothing is deleted without prior notice: A period or account is only removed
once a notice has been sent and the notice period has passed.

"""

from contextlib import contextmanager
from datetime import date, datetime, timedelta, UTC
from dateutil.relativedelta import relativedelta
from onegov.activity import Activity, Attendee, Booking, BookingPeriod
from onegov.activity import BookingPeriodCollection, Occasion
from onegov.activity import PublicationRequest
from onegov.activity.models import ActivityInvoiceItem
from onegov.activity.models.invoice import BookingPeriodInvoice
from onegov.chat.models import TextModule
from onegov.core.orm.types import UTCDateTime
from onegov.core.templates import render_template
from onegov.feriennet import _, log
from onegov.org.layout import DefaultMailLayout
from onegov.pay.models import InvoiceItem
from onegov.user import Auth, User
from sedate import utcnow
from sqlalchemy import func, literal, or_
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import selectinload, undefer


from typing import cast, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Generator
    from onegov.feriennet.app import FeriennetApp
    from onegov.feriennet.request import FeriennetRequest
    from onegov.org.models import Organisation
    from sqlalchemy import Table
    from sqlalchemy.orm import Query, Session
    from sqlalchemy.sql import ColumnElement


#: days between the notice and the deletion
NOTICE_DAYS = 30

#: a notice is void if the deletion did not happen in time, e.g. because
#: the setting was disabled in between; a new notice is sent in this case
NOTICE_GRACE_DAYS = 14

#: used to calculate the deletion date if automatic archival is disabled
DEFAULT_ARCHIVE_YEARS = 2

#: limits the notices sent to inactive accounts per run
ACCOUNT_NOTICES_PER_RUN = 200

#: logins are only recorded since this date, accounts without a recorded
#: login count as used on this date at the earliest
LOGINS_RECORDED_SINCE = datetime(2026, 1, 8, tzinfo=UTC)

#: accounts of administrators are never removed
ACCOUNT_ROLES = ('member', 'editor')

#: what is kept of a removed account that still has invoices or activities
INVOICE_PROFILE_KEYS = (
    'salutation',
    'first_name',
    'last_name',
    'organisation',
    'address',
    'zip_code',
    'place',
)

NOTICE_KEY = 'deletion_notice'
DELETION_DATE_KEY = 'deletion_date'
RETAINED_KEY = 'retained_for_invoices'


#: applies as long as the organisation has not chosen something else,
#: a value of zero disables the respective rule
DEFAULT_SETTINGS = {
    'period_archive_years': 2,
    'period_delete_years': 1,
    'inactive_account_years': 2,
}


def setting(org: Organisation, name: str) -> int:
    return org.meta.get(name, DEFAULT_SETTINGS[name]) or 0


def period_archive_years(org: Organisation) -> int:
    return setting(org, 'period_archive_years')


def period_delete_years(org: Organisation) -> int:
    return setting(org, 'period_delete_years')


def inactive_account_years(org: Organisation) -> int:
    return setting(org, 'inactive_account_years')


def notice_date(data: dict[str, object] | None, today: date) -> date | None:
    """ Returns the date of a still valid notice. """

    value = (data or {}).get(NOTICE_KEY)
    if not isinstance(value, str):
        return None

    sent = date.fromisoformat(value)
    if sent + timedelta(days=NOTICE_DAYS + NOTICE_GRACE_DAYS) < today:
        return None

    return sent


@contextmanager
def isolated(session: Session, description: str) -> Generator[None]:
    """ Keeps a failure from blocking everything else forever. """

    savepoint = session.begin_nested()
    try:
        yield
    except OperationalError:
        raise
    except Exception:
        savepoint.rollback()
        log.exception(f'Data retention failed for {description}')
    else:
        savepoint.commit()


def regular_period_deletion_date(
    period: BookingPeriod,
    org: Organisation
) -> date | None:

    delete_years = period_delete_years(org)
    if not delete_years or not period.archived:
        return None

    archive_years = period_archive_years(org) or DEFAULT_ARCHIVE_YEARS
    return period.execution_end + relativedelta(
        years=archive_years + delete_years
    )


def period_deletion_date(
    period: BookingPeriod,
    org: Organisation,
    today: date | None = None
) -> date | None:
    """ The date on which the given period is deleted, if any. """

    today = today or date.today()
    regular = regular_period_deletion_date(period, org)
    if regular is None:
        return None

    if notice_date(period.data, today):
        return max(
            regular, date.fromisoformat(period.data[DELETION_DATE_KEY])
        )

    return max(regular, today + timedelta(days=NOTICE_DAYS))


def archive_old_periods(
    session: Session,
    org: Organisation,
    today: date
) -> list[BookingPeriod]:

    years = period_archive_years(org)
    if not years:
        return []

    periods = session.query(BookingPeriod).filter(
        BookingPeriod.archived.is_(False),
        BookingPeriod.active.is_(False),
        BookingPeriod.execution_end <= today - relativedelta(years=years)
    ).all()

    for period in periods:
        period.archive(force=True)

    return periods


def delete_period(session: Session, period: BookingPeriod) -> None:
    """ Deletes the period including everything that belongs to it. """

    activity_ids = {
        activity_id for activity_id, in session.query(Occasion.activity_id)
        .filter(Occasion.period_id == period.id)
    }

    # the aggregates of the bookings live on the occasions deleted below
    bookings = cast('Table', Booking.__table__)
    session.execute(
        bookings.delete().where(bookings.c.period_id == period.id)
    )

    invoices = session.query(BookingPeriodInvoice).filter(
        BookingPeriodInvoice.period_id == period.id
    ).options(
        selectinload(BookingPeriodInvoice.items).selectinload(
            InvoiceItem.payments
        )
    )
    payments = set()
    for invoice in invoices:
        for item in invoice.items:
            payments.update(item.payments)
            item.payments = []
            session.delete(item)
        session.delete(invoice)

    session.flush()

    for payment in payments:
        if payment.links.first() is None:
            session.delete(payment)

    for request in session.query(PublicationRequest).filter(
        PublicationRequest.period_id == period.id
    ):
        session.delete(request)

    for occasion in session.query(Occasion).filter(
        Occasion.period_id == period.id
    ):
        session.delete(occasion)

    session.flush()

    if activity_ids:
        for activity in session.query(Activity).filter(
            Activity.id.in_(activity_ids),
            Activity.state == 'archived',
            Activity.id.not_in(session.query(Occasion.activity_id)),
            Activity.id.not_in(session.query(PublicationRequest.activity_id))
        ):
            session.delete(activity)

    session.delete(period)
    session.flush()


def unpaid_invoices_count(session: Session, period: BookingPeriod) -> int:
    return session.query(BookingPeriodInvoice).filter(
        BookingPeriodInvoice.period_id == period.id,
        BookingPeriodInvoice.paid.is_(False)
    ).count()


def admin_emails(session: Session) -> tuple[str, ...]:
    return tuple(
        username for username, in session.query(User.username).filter(
            User.role == 'admin',
            User.active.is_(True)
        )
    )


def process_periods(request: FeriennetRequest, today: date) -> None:
    session = request.session
    org = request.app.org

    archive_old_periods(session, org, today)

    if not period_delete_years(org):
        return

    receivers = admin_emails(session)
    upcoming = []

    for period in session.query(BookingPeriod).filter(
        BookingPeriod.archived.is_(True)
    ).order_by(BookingPeriod.execution_end):

        regular = regular_period_deletion_date(period, org)
        assert regular is not None

        if regular > today + timedelta(days=NOTICE_DAYS):
            continue

        if not notice_date(period.data, today):
            if not receivers:
                continue

            period.data = {
                **period.data,
                NOTICE_KEY: today.isoformat(),
                DELETION_DATE_KEY: max(
                    regular, today + timedelta(days=NOTICE_DAYS)
                ).isoformat()
            }
            upcoming.append(period)
        elif max(
            regular, date.fromisoformat(period.data[DELETION_DATE_KEY])
        ) <= today:
            with isolated(session, f'period {period.id}'):
                delete_period(session, period)

    if not upcoming:
        return

    title = request.translate(_('Periods are about to be deleted'))
    content = render_template('mail_period_deletion_notice.pt', request, {
        'layout': DefaultMailLayout(org, request),
        'title': title,
        'periods': [
            {
                'title': period.title,
                'date': date.fromisoformat(period.data[DELETION_DATE_KEY]),
                'export_url': request.link(period, name='export'),
                'unpaid': unpaid_invoices_count(session, period),
            } for period in upcoming
        ],
        'periods_url': request.class_link(BookingPeriodCollection),
    })

    for receiver in receivers:
        request.app.send_transactional_email(
            subject=title,
            receivers=(receiver, ),
            content=content
        )


def last_used() -> ColumnElement[datetime]:
    return func.coalesce(
        User.last_login,
        func.greatest(
            User.created, literal(LOGINS_RECORDED_SINCE, UTCDateTime)
        )
    )


def deactivate_inactive_admins(request: FeriennetRequest) -> None:
    """ Administrators are not deleted but deactivated, without notice. """

    years = inactive_account_years(request.app.org)
    if not years:
        return

    for user in request.session.query(User).filter(
        User.role == 'admin',
        User.active.is_(True),
        last_used() < utcnow() - relativedelta(years=years)
    ):
        user.active = False
        user.logout_all_sessions(request.app)


def inactive_accounts(session: Session, cutoff: datetime) -> Query[User]:
    """ Accounts of parents and organisers which have not been used since
    the cutoff.

    An account counts as used if somebody logged in, or if it has a booking,
    an invoice or an occasion in the active period or in a period that ended
    after the cutoff.

    """

    recent = or_(
        BookingPeriod.active.is_(True),
        BookingPeriod.execution_end >= cutoff.date()
    )
    recently_booked = session.query(Booking.username).join(
        BookingPeriod, Booking.period_id == BookingPeriod.id
    ).filter(recent)

    recently_invoiced = session.query(BookingPeriodInvoice.user_id).join(
        BookingPeriod, BookingPeriodInvoice.period_id == BookingPeriod.id
    ).filter(recent)

    recently_offering = session.query(Activity.username).join(
        Occasion, Occasion.activity_id == Activity.id
    ).join(
        BookingPeriod, Occasion.period_id == BookingPeriod.id
    ).filter(recent)

    return session.query(User).filter(
        User.role.in_(ACCOUNT_ROLES),
        last_used() < cutoff,
        User.username.not_in(recently_booked),
        User.id.not_in(recently_invoiced),
        User.username.not_in(recently_offering)
    ).options(undefer(User.data)).order_by(last_used())


def has_invoices(session: Session, user: User) -> bool:
    return session.query(
        session.query(BookingPeriodInvoice)
        .filter(BookingPeriodInvoice.user_id == user.id)
        .exists()
    ).scalar()


def has_activities(session: Session, user: User) -> bool:
    return session.query(
        session.query(Activity)
        .filter(Activity.username == user.username)
        .exists()
    ).scalar()


def delete_unused_activities(session: Session, user: User) -> None:
    """ Deletes the activities of the user which were never offered. """

    for activity in session.query(Activity).filter(
        Activity.username == user.username,
        Activity.id.not_in(session.query(Occasion.activity_id)),
        Activity.id.not_in(session.query(PublicationRequest.activity_id))
    ):
        session.delete(activity)

    session.flush()


def delete_account(session: Session, user: User) -> None:
    for text_module in session.query(TextModule).filter(
        TextModule.user_id == user.id
    ):
        session.delete(text_module)

    session.delete(user)


def remove_account(app: FeriennetApp, session: Session, user: User) -> None:
    """ Deletes the account with its attendees and bookings.

    If the account has invoices or activities, only the data needed for
    those is kept. The rest of the account is deleted once the invoices and
    activities are gone, which happens when their period is deleted.

    """

    attendees = session.query(Attendee).filter(
        Attendee.username == user.username
    ).all()
    attendee_ids = [attendee.id for attendee in attendees]

    for booking in session.query(Booking).filter(or_(
        Booking.username == user.username,
        Booking.attendee_id.in_(attendee_ids)
    )):
        session.delete(booking)

    if attendee_ids:
        items = cast('Table', ActivityInvoiceItem.__table__)
        session.execute(
            items.update()
            .where(items.c.attendee_id.in_(attendee_ids))
            .values(attendee_id=None)
        )

    session.flush()

    for attendee in attendees:
        session.delete(attendee)

    user.logout_all_sessions(app)
    delete_unused_activities(session, user)

    if has_invoices(session, user) or has_activities(session, user):
        data = user.data or {}
        user.data = {
            RETAINED_KEY: utcnow().isoformat(),
            **{k: data[k] for k in INVOICE_PROFILE_KEYS if k in data}
        }
    else:
        delete_account(session, user)

    session.flush()


def is_retained(user: User) -> bool:
    """ True if only the data needed for invoices and activities is left. """

    retained = (user.data or {}).get(RETAINED_KEY)
    if not isinstance(retained, str):
        return False

    if user.last_login is None:
        return True

    return user.last_login <= datetime.fromisoformat(retained)


def delete_retained_accounts_no_longer_needed(session: Session) -> None:
    query = session.query(User).filter(
        User.role.in_(ACCOUNT_ROLES),
        User.data[RETAINED_KEY].isnot(None),
        User.id.not_in(session.query(BookingPeriodInvoice.user_id)),
        User.username.not_in(session.query(Attendee.username)),
        User.username.not_in(session.query(Activity.username))
    ).options(undefer(User.data))

    for user in query:
        if is_retained(user):
            with isolated(session, f'account {user.id}'):
                delete_account(session, user)
                session.flush()


def send_account_notice(
    request: FeriennetRequest,
    user: User,
    years: int,
    deletion_date: date
) -> None:

    title = request.translate(_(
        'Your account at ${organisation} is about to be deleted',
        mapping={'organisation': request.app.org.title}
    ))

    content = render_template('mail_account_deletion_notice.pt', request, {
        'layout': DefaultMailLayout(request.app.org, request),
        'title': title,
        'organisation': request.app.org.title,
        'years': years,
        'last_login': user.last_login,
        'active': user.active,
        'deletion_date': deletion_date,
        'login_url': request.link(
            Auth.from_request(request), name='login'
        ),
    })

    request.app.send_transactional_email(
        subject=title,
        receivers=(user.username, ),
        content=content
    )


def process_accounts(request: FeriennetRequest, today: date) -> None:
    session = request.session
    years = inactive_account_years(request.app.org)

    delete_retained_accounts_no_longer_needed(session)

    if not years:
        return

    sent = 0
    cutoff = utcnow() - relativedelta(years=years)
    with_attendees = {
        username for username, in session.query(Attendee.username).distinct()
    }

    for user in inactive_accounts(session, cutoff).all():
        data = user.data or {}

        if is_retained(user) and user.username not in with_attendees:
            continue

        noticed = notice_date(data, today)
        if noticed:
            if noticed + timedelta(days=NOTICE_DAYS) <= today:
                with isolated(session, f'account {user.id}'):
                    remove_account(request.app, session, user)
            continue

        if sent >= ACCOUNT_NOTICES_PER_RUN:
            continue

        user.data = {**data, NOTICE_KEY: today.isoformat()}
        sent += 1

        send_account_notice(
            request, user, years, today + timedelta(days=NOTICE_DAYS)
        )


def apply_data_retention(request: FeriennetRequest) -> None:
    today = date.today()

    deactivate_inactive_admins(request)
    process_periods(request, today)
    process_accounts(request, today)

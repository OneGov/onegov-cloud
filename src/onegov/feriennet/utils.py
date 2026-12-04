from contextlib import suppress

from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from onegov.activity import Activity
    from onegov.activity import Occasion
    from onegov.activity.types import BoundedIntegerRange
    from onegov.feriennet.app import FeriennetApp
    from onegov.feriennet.request import FeriennetRequest
    from onegov.user import User
    from collections.abc import Iterable, Iterator
    from decimal import Decimal
    from sqlalchemy.orm import Session

NAME_SEPARATOR = '\u00A0'  # non-breaking space


def delete_user_and_data(
    session: Session,
    user: User,
    app: FeriennetApp,
    *,
    cascade_activities: bool = False
) -> None:
    """ Hard-deletes a user and all associated feriennet data.

    With ``cascade_activities`` the user's own activities are deleted too,
    including their occasions and *all* bookings on them (even other users').
    Without it the caller must ensure the user organizes no activities, or a
    foreign key violation is raised.

    """
    from onegov.activity import Activity, Attendee, Booking, Occasion
    from onegov.activity.models.invoice import BookingPeriodInvoice
    from onegov.activity.models.publication_request import PublicationRequest
    from onegov.pay.models import InvoiceItem
    from sqlalchemy.orm import joinedload, selectinload

    if cascade_activities:
        activities = session.query(Activity).filter_by(
            username=user.username).all()
        for activity in activities:
            occasions = session.query(Occasion).filter_by(
                activity_id=activity.id).all()
            for occasion in occasions:
                for booking in session.query(Booking).filter_by(
                        occasion_id=occasion.id):
                    session.delete(booking)
                session.flush()
                session.delete(occasion)  # dates/needs/volunteers cascade
            for pr in session.query(PublicationRequest).filter_by(
                    activity_id=activity.id):
                session.delete(pr)
            session.flush()
            session.delete(activity)
        session.flush()

    attendees = session.query(Attendee).options(
        joinedload(Attendee.bookings)
    ).filter(Attendee.username == user.username).all()

    for attendee in attendees:
        for booking in attendee.bookings:
            session.delete(booking)
        session.flush()

    invoices = session.query(BookingPeriodInvoice).filter(
        BookingPeriodInvoice.user_id == user.id
    ).options(
        selectinload(BookingPeriodInvoice.items).selectinload(
            InvoiceItem.payments
        )
    )
    for invoice in invoices:
        for item in invoice.items:
            if item.payments:
                item.payments = []
                session.flush()
            session.delete(item)
        session.delete(invoice)

    for attendee in attendees:
        session.delete(attendee)

    user.logout_all_sessions(app)
    session.delete(user)
    session.flush()


def encode_name(first_name: str, last_name: str) -> str:
    names = (first_name, last_name)
    return NAME_SEPARATOR.join(n.replace(NAME_SEPARATOR, ' ') for n in names)


def tos_accepted_periods(user_data: dict[str, Any] | None) -> list[str]:
    """ Returns the ids (hex) of the periods for which the user accepted
    the TOS. Anything that isn't a list (e.g. legacy ``True`` values) is
    treated as not accepted.

    """
    accepted = (user_data or {}).get('tos_accepted')
    if not isinstance(accepted, list):
        return []
    return [p for p in accepted if isinstance(p, str)]


def decode_name(fullname: str | None) -> tuple[str | None, str | None]:
    if fullname:
        names = fullname.split(NAME_SEPARATOR)
    else:
        names = None

    if not names:
        return None, None
    if len(names) <= 1:
        return names[0], None
    else:
        return names[0], names[1]


def parse_donation_amounts(text: str) -> tuple[float, ...]:
    lines = (stripped for l in text.splitlines() if (stripped := l.strip()))

    def amounts() -> Iterator[float]:
        for line in lines:
            with suppress(ValueError):
                amount = float(line)
                amount = round(.05 * round(amount / .05), 2)

                yield amount

    return tuple(amounts())


def format_donation_amounts(amounts: Iterable[Decimal | float]) -> str:
    def lines() -> Iterator[str]:
        for amount in amounts:
            if float(amount).is_integer():
                yield f'{int(amount):d}'
            else:
                yield f'{amount:.2f}'

    return '\n'.join(lines())


def period_bound_occasions(
    activity: Activity,
    request: FeriennetRequest
) -> list[Occasion]:

    if not hasattr(request.app, 'active_period'):
        return []
    active_period = request.app.active_period

    if not active_period:
        return []

    return [o for o in activity.occasions if o.period_id == active_period.id]


def activity_ages(
    activity: Activity,
    request: FeriennetRequest
) -> tuple[BoundedIntegerRange, ...]:
    return tuple(o.age for o in period_bound_occasions(activity, request))


def activity_spots(
    activity: Activity,
    request: FeriennetRequest
) -> int:

    if not request.app.active_period:
        return 0

    if not request.app.active_period.confirmed:
        return sum(o.max_spots for o in period_bound_occasions(
            activity, request))

    return sum(o.available_spots for o in period_bound_occasions(
        activity, request))


def activity_min_cost(
    activity: Activity,
    request: FeriennetRequest
) -> Decimal | None:

    occasions = period_bound_occasions(activity, request)

    if not occasions:
        return None

    return min(o.total_cost for o in occasions)


def activity_max_cost(
    activity: Activity,
    request: FeriennetRequest
) -> Decimal | None:

    occasions = period_bound_occasions(activity, request)

    if not occasions:
        return None

    return max(o.total_cost for o in occasions)

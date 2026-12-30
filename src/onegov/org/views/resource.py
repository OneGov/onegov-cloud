import collections
import hashlib
import icalendar
import math
import morepath
import secrets
import sedate

from collections import OrderedDict
from datetime import date as date_t, datetime, time, timedelta
from isodate import parse_date, ISO8601Error
from itertools import islice
from libres.db.models import ReservationBlocker
from libres.modules import rasterizer
from libres.modules.errors import LibresError
from math import isclose
from morepath.request import Response
from onegov.core.security import Public, Private, Personal
from onegov.core.utils import module_path, Bunch
from onegov.core.orm import as_selectable_from_path
from onegov.form import as_internal_id, FormSubmission
from onegov.org.cli import close_ticket
from onegov.org.forms.resource import AllResourcesExportForm
from onegov.org import _, OrgApp, utils
from onegov.org.elements import Link
from onegov.org.forms import (
    FindYourSpotForm, ResourceForm, ResourceChangeUrlForm,
    ResourceCleanupForm, ResourceExportForm)
from onegov.org.layout import (
    DefaultLayout, FindYourSpotLayout, ResourcesLayout, ResourceLayout)
from onegov.org.management import ResourceNameChange
from onegov.org.models.dashboard import CitizenDashboard
from onegov.org.models.external_link import (
    ExternalLinkCollection, ExternalLink)
from onegov.org.models.resource import (
    DaypassResource, FindYourSpotCollection, RoomResource, ItemResource)
from onegov.org.models.ticket import ReservationTicket
from onegov.org.pdf.my_reservations import MyReservationsPdf
from onegov.org.utils import group_by_column, keywords_first
from onegov.org.views.utils import assert_citizen_logged_in
from onegov.user import Auth
from onegov.reservation import Allocation, Reservation
from onegov.reservation import Resource, ResourceCollection
from onegov.ticket import Ticket, TicketInvoice
from operator import attrgetter, itemgetter
from purl import URL
from sedate import utcnow, standardize_date
from sqlalchemy import and_, cast as sa_cast, delete, func, or_, select
from sqlalchemy import Boolean, UUID as UUIDType
from sqlalchemy.orm import undefer, joinedload, Session
from webob import exc


from typing import cast, Any, NamedTuple, Self, TYPE_CHECKING
if TYPE_CHECKING:
    from uuid import UUID
    from _typeshed import SupportsRichComparison
    from collections.abc import (
        Callable, Container, Iterable, Iterator, Mapping)
    from libres.db.models import Reservation as BaseReservation
    from libres.db.scheduler import Scheduler
    from onegov.core.types import JSON_ro, RenderData
    from onegov.org.request import OrgRequest
    from sedate.types import DateLike
    from sqlalchemy.orm import Query
    from typing import TypedDict
    from webob import Response as BaseResponse

    type RoomSlots = dict[UUID, list[utils.FindYourSpotEventInfo]]
    type ReservationTicketRow = tuple[
        datetime,               # Reservation.start
        datetime,               # Reservation.end
        int,                    # Reservation.quota
        dict[str, Any] | None,  # Reservation.data
        str | None,             # Ticket.subtitle
        UUID                    # Ticket.id
    ]
    type ReservationExportRow = tuple[
        datetime,       # Reservation.start
        datetime,       # Reservation.end
        int,            # Reservation.quota
        str,            # Reservation.email
        str,            # Ticket.number
        str | None,     # Ticket.subtitle
        dict[str, Any]  # FormSubmission.data
    ]

    ResourceDict = TypedDict('ResourceDict', {
        'success': str,
        'title': str,
        'class': type[DaypassResource | RoomResource | ItemResource]
    })


class OccupancyEntry(NamedTuple):
    start: datetime
    end: datetime
    title: str | None
    quota: int
    pending: bool
    url: str


RESOURCE_TYPES: dict[str, ResourceDict] = {
    'daypass': {
        'success': _('Added a new daypass'),
        'title': _('New daypass'),
        'class': DaypassResource
    },
    'room': {
        'success': _('Added a new room'),
        'title': _('New room'),
        'class': RoomResource
    },
    'daily-item': {
        'success': _('Added a new item'),
        'title': _('New Item'),
        'class': ItemResource
    }
}


# NOTE: This function is inherently not type safe since we modify the original
#       items that have been passed in, but this way is more memory efficient
def combine_grouped[KT, T](
    items: dict[KT, list[T]],
    external_links: dict[KT, list[ExternalLink]],
    sort: Callable[[T | ExternalLink], SupportsRichComparison] | None = None
) -> dict[KT, list[T | ExternalLink]]:

    combined = cast('dict[KT, list[T | ExternalLink]]', items)
    values: list[T | ExternalLink]
    for key, values in external_links.items():  # type:ignore
        if key not in combined:
            combined[key] = values
        else:
            if sort:
                combined[key] = sorted(combined[key] + values, key=sort)
            else:
                combined[key] += values
    return collections.OrderedDict(sorted(combined.items()))


def get_daypass_form(
    self: ResourceCollection,
    request: OrgRequest
) -> type[ResourceForm]:
    return get_resource_form(self, request, 'daypass')


def get_room_form(
    self: ResourceCollection,
    request: OrgRequest
) -> type[ResourceForm]:
    return get_resource_form(self, request, 'room')


def get_item_form(
    self: ResourceCollection,
    request: OrgRequest
) -> type[ResourceForm]:
    return get_resource_form(self, request, 'daily-item')


def get_resource_form(
    self: ResourceCollection | DaypassResource | RoomResource | ItemResource,
    request: OrgRequest,
    type: str | None = None
) -> type[ResourceForm]:

    if isinstance(self, ResourceCollection):
        assert type is not None
        model = RESOURCE_TYPES[type]['class']()
    else:
        model = self

    form_class = ResourceForm

    for pricing_scheme in request.app.resource_pricing_schemes:
        form_class = pricing_scheme.extend_form(form_class, request)

    return model.with_content_extensions(form_class, request)


class ResourceGroup(NamedTuple):
    title: str
    entries: list[Resource | ExternalLink | ResourceSubgroup]
    find_your_spot: FindYourSpotCollection | None

    @classmethod
    def from_grouped(
        cls,
        request: OrgRequest,
        grouped: dict[str, list[Resource | ExternalLink]],
        default_group: str,
    ) -> list[Self]:

        result: list[Self] = []
        for group, items in grouped.items():
            entries: dict[str, Any] = {}
            group_has_find_your_spot = False
            rooms: dict[tuple[UUID, str], Resource] = {}
            for item in items:
                if is_room := (
                    isinstance(item, Resource) and item.type == 'room'
                ):
                    rooms[item.id, item.subgroup or ''] = item
                    group_has_find_your_spot = True

                if subgroup_name := getattr(item, 'subgroup', None):
                    (
                        subgroup_has_find_your_spot,
                        subentries
                    ) = entries.setdefault(subgroup_name, (is_room, []))
                    if is_room and not subgroup_has_find_your_spot:
                        entries[subgroup_name] = (True, subentries)

                    subentries.append(item)
                else:
                    # avoid collisions
                    title = item.title
                    while title in entries:
                        title = f'{title} '
                    entries[title] = item

            # sorts parents before their children in the same subgroup
            def subgroup_sort_key(item: Any) -> tuple[str, ...]:
                key = [item.title]
                if isinstance(item, Resource):
                    for ancestor_id in request.app.get_ancestor_resource_ids(
                        item.id
                    ):
                        ancestor = rooms.get(  # ruff:ignore[function-uses-loop-variable]
                            (ancestor_id, item.subgroup or '')
                        )
                        if ancestor is None:
                            continue

                        key.append(ancestor.title)
                return tuple(reversed(key))

            def group_sort_key(item: tuple[str, Any]) -> tuple[str, ...]:
                if isinstance(item[1], Resource):
                    return subgroup_sort_key(item[1])
                return (item[0],)

            result.append(cls(
                title=group,
                entries=[
                    ResourceSubgroup(
                        title=subgroup,
                        entries=sorted(entry[1], key=subgroup_sort_key),
                        find_your_spot=FindYourSpotCollection(
                            request.app.libres_context,
                            group=None if group == default_group else group,
                            subgroup=subgroup
                        ) if entry[0] else None,
                    ) if isinstance(entry, tuple) else entry
                    for subgroup, entry in sorted(
                        entries.items(),
                        key=group_sort_key
                    )
                ],
                find_your_spot=FindYourSpotCollection(
                    request.app.libres_context,
                    group=None if group == default_group else group
                ) if group_has_find_your_spot else None,
            ))
        return result


class ResourceSubgroup(NamedTuple):
    title: str
    # NOTE: External links don't yet support subgroups, but we
    #       may add support for it, if there is a demand
    entries: list[Resource | ExternalLink]
    find_your_spot: FindYourSpotCollection | None


@OrgApp.html(
    model=ResourceCollection,
    template='resources.pt',
    permission=Public
)
def view_resources(
    self: ResourceCollection,
    request: OrgRequest,
    layout: ResourcesLayout | None = None
) -> RenderData:

    if layout is None:
        layout = ResourcesLayout(self, request)

    default_group = request.translate(_('General'))
    resources = group_by_column(
        request=request,
        query=self.query(),
        default_group=default_group,
        group_column=Resource.group,
        sort_column=Resource.title
    )

    ext_resources = group_by_column(
        request,
        query=ExternalLinkCollection.for_model(
            request.session, ResourceCollection
        ).query(),
        default_group=default_group,
        group_column=ExternalLink.group,
        sort_column=ExternalLink.order
    )

    grouped = combine_grouped(
        resources, ext_resources, sort=attrgetter('title')
    )

    def link_func(
        model: Resource | FindYourSpotCollection | ExternalLink
    ) -> str:

        if isinstance(model, ExternalLink):
            return model.url
        return request.link(model)

    def edit_link(model: Resource | ExternalLink) -> str | None:
        if isinstance(model, ExternalLink) and request.is_manager:
            title = request.translate(_('Edit resource'))
            to = request.class_link(ResourceCollection)
            return request.link(
                model,
                query_params={'title': title, 'to': to},
                name='edit'
            )
        return None

    def lead_func(model: Resource | ExternalLink) -> str:
        lead = model.meta.get('lead')
        if not lead:
            lead = ''
        lead = layout.linkify(lead)
        return lead

    return {
        'title': _('Reservations'),
        'resources': ResourceGroup.from_grouped(
            request,
            grouped,
            default_group
        ),
        'layout': layout,
        'link_func': link_func,
        'edit_link': edit_link,
        'lead_func': lead_func,
        'header_html': request.app.org.resource_header_html,
        'footer_html': request.app.org.resource_footer_html,
    }


@OrgApp.form(
    model=FindYourSpotCollection,
    template='find_your_spot.pt',
    permission=Public,
    form=FindYourSpotForm
)
def view_find_your_spot(
    self: FindYourSpotCollection,
    request: OrgRequest,
    form: FindYourSpotForm,
    layout: FindYourSpotLayout | None = None
) -> RenderData:

    # HACK: Focus results
    form.action += '#results'
    room_slots: dict[date_t, RoomSlots] | None = None
    missing_dates: dict[date_t, list[Resource] | None] | None = None
    rooms = request.exclude_invisible(self.query())
    if not rooms:
        # we'll treat categories without rooms as non-existant
        raise exc.HTTPNotFound()

    # NOTE: We make sure to sort parent rooms before their children
    #       so they get picked first when auto-reserving
    rooms_dict = {room.id: room for room in rooms}

    def sort_key(item: Resource) -> tuple[str, ...]:
        key = [item.title]
        for ancestor_id in request.app.get_ancestor_resource_ids(item.id):
            ancestor = rooms_dict.get(ancestor_id)
            if ancestor is None:
                continue
            key.append(ancestor.title)
        return tuple(reversed(key))

    rooms.sort(key=sort_key)

    form.apply_rooms(rooms)
    if form.submitted(request):
        assert form.start.data is not None
        assert form.end.data is not None
        start_time = form.start_time.data
        end_time = form.end_time.data
        assert start_time is not None
        assert end_time is not None
        start = datetime.combine(form.start.data, start_time)
        end = datetime.combine(form.end.data, end_time)
        assert form.duration.data is not None
        duration = form.duration.data
        step = (
            timedelta(minutes=10)
            if duration.total_seconds() < 600
            else duration
        )
        internal = form.internal.data == 'yes' if form.internal else False

        if form.rooms:
            assert form.rooms.data is not None
            # filter rooms according to the form selection
            rooms = [room for room in rooms if room.id in form.rooms.data]

        # NOTE: This helper assumes the allocation is either partly available
        #       or the reservation range is adjustable, since we add a single
        #       slot and break out of the loop if that isn't the case. It's
        #       not safe to use this helper with an allocation with a fixed
        #       range, since it doesn't check for that to do the right thing
        def free_slots(
            allocation: Allocation,
            start: datetime | None,
            end: datetime | None,
            reserved: Container[datetime],
            blocked: Container[datetime],
            quota_left: int,
        ) -> list[tuple[datetime, datetime]]:

            if not allocation.partly_available:
                # NOTE: For non-partly available allocations with an
                #       adjustable reservation range `all_slots` always
                #       yields the entire allocation and `reserved` only
                #       tells us the fraction of the quota that has been
                #       used up, so we rely on `quota_left` instead
                if quota_left < 1:
                    return []

                start = allocation.start if start is None else max(
                    start,
                    allocation.start
                )
                end = allocation.end if end is None else min(
                    end - time.resolution,
                    allocation.end
                )
                return [(start, end)] if start < end else []

            return [
                slot
                for slot in allocation.all_slots(start, end)
                if not any(
                    s in reserved or s in blocked
                    for s, __ in rasterizer.iterate_span(
                        *slot,
                        rasterizer.MIN_RASTER
                    )
                )
            ]

        def spot_infos_for_free_slots(
            resource: Resource,
            allocation: Allocation,
            free: list[tuple[datetime, datetime]],
            target_range: timedelta,
            *,
            adjustable: bool = False,
            availability_threshold: float = 5.0,
            quota: int = 1
        ) -> Iterator[utils.FindYourSpotEventInfo]:

            # FIXME: The availability calculation should probably be
            #        normalized when a daylight savings shift occurs
            assert allocation.timezone is not None
            slot_start, slot_end = free[0]
            slot_end += time.resolution
            for next_slot_start, next_slot_end in islice(free, 1, None):

                if slot_end != next_slot_start:
                    availability = (slot_end - slot_start) / target_range
                    availability *= 100.0
                    yield utils.FindYourSpotEventInfo(
                        resource,
                        allocation,
                        (sedate.to_timezone(
                            slot_start, allocation.timezone),
                            sedate.to_timezone(
                                slot_end, allocation.timezone)),
                        availability,
                        quota if availability >= availability_threshold else 0,
                        request,
                        adjustable=adjustable
                    )
                    slot_start = next_slot_start

                # expand slot end
                slot_end = next_slot_end + time.resolution

            # add final slot
            availability = (slot_end - slot_start) / target_range
            availability *= 100.0
            yield utils.FindYourSpotEventInfo(
                resource,
                allocation,
                (sedate.to_timezone(slot_start, allocation.timezone),
                 sedate.to_timezone(slot_end, allocation.timezone)),
                availability,
                quota if availability >= availability_threshold else 0,
                request,
                adjustable=adjustable
            )

        # initialize the room slots with all the included dates and rooms
        room_slots = {
            d: {room.id: [] for room in rooms}
            for d in form.included_dates
        }
        temporary_allocation_ids: set[int] = set()
        for room in rooms:
            room.bind_to_libres_context(request.app.libres_context)
            if internal:
                scheduler = room.virtual_scheduler
                allocations = scheduler.search_allocations(
                    start, end, days=form.weekdays.data, strict=True
                )
                existing_dates = {
                    allocation.display_start().date()
                    for allocation in allocations
                }
                # any virtual allocations for included dates that don't
                # exist need to be created at least temporarily
                allocation_dates = [
                    sedate.align_range_to_day(
                        dt := sedate.replace_timezone(
                            sedate.as_datetime(date),
                            room.timezone
                        ),
                        dt,
                        room.timezone
                    )
                    for date in form.included_dates
                    if date not in existing_dates
                ]
                if allocation_dates:
                    new_allocations = scheduler.allocate(
                        allocation_dates,
                        partly_available=True,
                        whole_day=True,
                        quota=1,
                        quota_limit=1,
                    )
                    temporary_allocation_ids.update(
                        allocation.id
                        for allocation in new_allocations
                    )
                    allocations.extend(new_allocations)
                    allocations.sort(key=attrgetter('_start'))
            else:
                scheduler = room.scheduler
                allocations = request.exclude_invisible(
                    scheduler.search_allocations(
                        start, end, days=form.weekdays.data, strict=True
                    )
                )

            if not allocations:
                continue

            reserved, blocked = scheduler.reserved_slots_by_range(
                min(a._start for a in allocations),
                max(a._end for a in allocations),
            )
            for allocation in allocations:
                # FIXME: libres isn't super careful about polymorphism yet
                #        whenever we clean that up we can make Scheduler
                #        generic and bind our subclass, so we don't have to
                #        cast here, right now this is only safe because we
                #        don't insert any allocations with the base class'
                #        polymorphic identity
                allocation = cast('Allocation', allocation)
                assert allocation.timezone is not None

                date = allocation.display_start().date()
                if date not in room_slots:
                    continue

                slots = room_slots[date][room.id]
                target_start, target_end = sedate.get_date_range(
                    allocation.display_start(),
                    start_time,
                    end_time
                )

                if not allocation.partly_available:
                    quota_used = max(
                        (
                            allocation.quota
                            if slot in blocked
                            else math.ceil(
                                allocation.quota
                                * reserved.get(slot, 0)
                            )
                            for slot, __ in rasterizer.iterate_span(
                                allocation._start,
                                allocation._end,
                                rasterizer.MIN_RASTER
                            )
                        ),
                        default=0
                    )
                    quota_left = max(0, allocation.quota - quota_used)
                    availability = (
                        allocation.display_end() - allocation.display_start()
                    ) / duration * 100.0
                    if adjustable := allocation.quota > 1:
                        if availability >= 100.0:
                            availability = 100.0

                    if target_start >= target_end or not (
                        allocation.data or {}
                    ).get('adjustable_reservation_range'):
                        slots.append(utils.FindYourSpotEventInfo(
                            room,
                            allocation,
                            None,
                            availability if quota_left else 0.0,
                            quota_left,
                            request,
                            adjustable=adjustable
                        ))
                        continue
                elif target_start >= target_end:
                    # this can happen for non-existent times, we
                    # just treat it as not available in this case
                    continue
                else:
                    quota_left = 1

                # add single click slots for the correct duration
                added_slots = 0
                for target_slot_start in sedate.dtrange(
                    target_start,
                    target_end - step,
                    step,
                    skip_missing=True
                ):
                    if added_slots >= 5:
                        break

                    target_slot_end = target_slot_start + duration

                    free = free_slots(
                        allocation,
                        target_slot_start,
                        target_slot_end,
                        reserved,
                        blocked,
                        quota_left
                    )
                    if not free:
                        if (
                            allocation.display_start() <= target_slot_start
                            and allocation.display_end() >= target_slot_end
                        ):
                            # render an unavailable slot
                            added_slots += 1
                            slots.append(utils.FindYourSpotEventInfo(
                                room,
                                allocation,
                                (
                                    max(
                                        sedate.to_timezone(
                                            target_slot_start,
                                            allocation.timezone
                                        ),
                                        allocation.display_start(),
                                    ),
                                    min(
                                        sedate.to_timezone(
                                            target_slot_end,
                                            allocation.timezone
                                        ),
                                        allocation.display_end()
                                    )
                                ),
                                0,
                                0,
                                request,
                            ))
                        continue

                    spot_infos = list(spot_infos_for_free_slots(
                        room,
                        allocation,
                        free,
                        target_slot_end - target_slot_start,
                        quota=quota_left
                    ))
                    if (
                        len(spot_infos) != 1
                        or spot_infos[0].quota_left < 1
                    ):
                        total_availability = sum(
                            info.availability
                            for info in spot_infos
                        )
                        # render a partially available slot
                        slots.append(utils.FindYourSpotEventInfo(
                            room,
                            allocation,
                            (
                                max(
                                    sedate.to_timezone(
                                        target_slot_start,
                                        allocation.timezone
                                    ),
                                    allocation.display_start(),
                                ),
                                min(
                                    sedate.to_timezone(
                                        target_slot_end,
                                        allocation.timezone
                                    ),
                                    allocation.display_end()
                                )
                            ),
                            total_availability,
                            0,
                            request,
                        ))
                        added_slots += 1
                        continue

                    slots.append(spot_infos[0])
                    added_slots += 1

                if not free_slots(
                    allocation,
                    target_start,
                    target_end,
                    reserved,
                    blocked,
                    quota_left
                ):
                    continue

                # add the actual available slots for custom adjustments
                slots.extend(
                    slot
                    for slot in spot_infos_for_free_slots(
                        room,
                        allocation,
                        # we want to render the entire available time
                        # span, as long as it overlaps with our target
                        # so people can reserve a slot that's slightly
                        # outside their selected range if they want
                        free_slots(
                            allocation,
                            None,
                            None,
                            reserved,
                            blocked,
                            quota_left
                        ),
                        duration,
                        adjustable=True,
                        quota=quota_left
                    )
                    # but let's exclude slots that are way smaller than
                    # our selected duration
                    if slot.availability >= 25.0 and sedate.overlaps(
                        target_start,
                        target_end,
                        # these slots should always have a slot_time
                        slot.slot_time[0],  # type: ignore[index]
                        slot.slot_time[1]  # type: ignore[index]
                    )
                )

        auto_reserve = form.auto_reserve_available_slots.data
        if auto_reserve != 'no':
            rooms_dict = {room.id: room for room in rooms}
            reservations: dict[UUID, list[Reservation]] = {
                room.id: room.bound_reservations(  # type: ignore[attr-defined]
                    request,
                    with_virtual=request.is_manager
                ).all()
                for room in rooms
            }
            skipped_due_to_existing_reservation = {
                date: {
                    room_id
                    for room_id, slots in date_room_slots.items()
                    if any(
                        reservation.display_start() == dates[0]
                        and reservation.display_end() == dates[1]
                        for slot in slots
                        if slot.availability >= 5.0
                        if (dates := slot.slot_time or (
                            slot.allocation.display_start(),
                            slot.allocation.display_end()
                        ))
                        for reservation in reservations[room_id]
                    )
                }
                for date, date_room_slots in room_slots.items()
            }

            reserved_dates: dict[date_t, set[UUID]] = {}
            for date, date_room_slots in (
                # skip iteration if we have existing reservations
                # that match our criteria and we're only supposed
                # to reserve one of them
                () if auto_reserve == 'for_first_day' and any(
                    skipped_due_to_existing_reservation.values()
                ) else room_slots.items()
            ):
                skipped = skipped_due_to_existing_reservation[date]
                reserved_dates[date] = skipped.copy()
                blocked_rooms = skipped.copy()
                if skipped and (
                    auto_reserve != 'for_every_room'
                    or len(skipped) == len(date_room_slots)
                ):
                    # date already fully reserved
                    continue

                for room_id, slots in date_room_slots.items():
                    if (
                        auto_reserve == 'for_every_room'
                        and room_id in skipped
                    ):
                        # already fully reserved
                        continue

                    if not blocked_rooms.isdisjoint(
                        request.app.get_blocking_resource_ids(room_id)
                    ):
                        # we already reserved another room that blocks us
                        # since parent rooms are usually sorted before
                        # child rooms, this ensures we first try to
                        # reserve the entire thing and then fall back
                        # to individual subrooms.
                        # if we didn't skip due to existing reservations
                        # we add ourselves to the list of reserved rooms
                        # since we implicitly are reserved through the other
                        # room, but we don't add to the set of blocked
                        # rooms, since we otherwise might block rooms
                        # we're not supposed to block
                        reserved_dates[date].add(room_id)
                        continue

                    for slot in slots:
                        if isclose(slot.availability, 100.0, abs_tol=.005):
                            try:
                                room = rooms_dict[room_id]
                                assert hasattr(room, 'bound_session_id')
                                if internal:
                                    scheduler = room.virtual_scheduler
                                else:
                                    scheduler = room.scheduler
                                scheduler.reserve(
                                    email='0xdeadbeef@example.org',
                                    dates=slot.slot_time or (
                                        slot.allocation.display_start(),
                                        slot.allocation.display_end()
                                    ),
                                    quota=1,
                                    session_id=room.bound_session_id(request),
                                    single_token_per_session=True
                                )
                            except LibresError:
                                # could happen for overlapping existing
                                # reservations or other violations, we treat
                                # this as a missing reserved slot
                                continue
                            else:
                                # we managed to reserve a slot
                                # so the allocation can no longer be temporary
                                temporary_allocation_ids.discard(slot.allocation.id)
                                break
                    else:
                        # no slot reserved, move on to the next room
                        continue

                    blocked_rooms.add(room_id)
                    reserved_dates[date].add(room_id)

                    # since we managed to reserve a slot and we're not
                    # making a reservation for every room, we need to
                    # skip the other rooms for this date
                    if auto_reserve != 'for_every_room':
                        break
                else:
                    # either we didn't reserve a slot or we're reserving
                    # a slot in every room, so move on to the next date
                    continue

                # since we broke out of the room loop we must have managed
                # to reserve a slot, so we need to stop the iteration of
                # dates here
                if auto_reserve == 'for_first_day':
                    break

            wanted = len(rooms) if auto_reserve == 'for_every_room' else 1
            missing_dates = {
                date: [
                    room
                    for room in rooms
                    if room.id not in room_ids
                ] if wanted > 1 else None
                for date in room_slots.keys()
                if len(room_ids := reserved_dates.get(date, set())) < wanted
            } if auto_reserve != 'for_first_day' else {}

        if temporary_allocation_ids:
            # emit a bulk delete for all temporary allocations
            request.session.execute(delete(Allocation).where(
                Allocation.id.in_(temporary_allocation_ids)
            ))

    holidays: dict[date_t, list[str]] = {}
    if room_slots:
        request.include('reservationlist')

        # include holiday information if either setting is enabled
        if (
            form.during_school_holidays
            and form.during_school_holidays.data == 'yes'
        ) or form.on_holidays and form.on_holidays.data == 'yes':
            for hstart, hend in request.app.org.school_holidays:
                if not sedate.overlaps(hstart, hend, start.date(), end.date()):
                    continue

                for date in sedate.dtrange(hstart, hend):
                    if date in room_slots:
                        holidays.setdefault(date, []).append(
                            _('School holidays')
                        )

            for date, descriptions in request.app.org.holidays.between(
                start.date(),
                end.date()
            ):
                if date in room_slots:
                    holidays.setdefault(date, []).extend(descriptions)

    return {
        'title': _('Find Your Spot'),
        'form': form,
        'rooms': rooms,
        'holidays': holidays,
        'room_slots': room_slots,
        'missing_dates': missing_dates,
        'layout': layout or FindYourSpotLayout(self, request)
    }


@OrgApp.json(
    model=FindYourSpotCollection,
    name='reservations',
    permission=Public,
    open_data=False,
)
def get_find_your_spot_reservations(
    self: FindYourSpotCollection,
    request: OrgRequest
) -> JSON_ro:

    reservations = sorted(
        (utils.ReservationInfo(resource, reservation, None, request).as_dict()
            for resource in request.exclude_invisible(self.query())
            # FIXME: Maybe we should move bound_reservations to the base
            #        Resource class?
            if hasattr(resource, 'bound_reservations')
            for reservation in resource.bound_reservations(
                request,
                with_virtual=request.is_manager
            )),
        key=itemgetter('date', 'title')
    )

    return {
        'reservations': reservations,
        'delete_link': request.csrf_protected_url(
            request.link(self, name='reservations')
        ),
        # no predictions in the list
        'prediction': None
    }


@OrgApp.json(
    model=FindYourSpotCollection,
    name='reservations',
    request_method='DELETE',
    permission=Public,
    open_data=False,
)
def delete_all_find_your_spot_reservations(
    self: FindYourSpotCollection,
    request: OrgRequest
) -> JSON_ro:

    # anonymous users do not get a csrf token (it's bound to the identity)
    # therefore we can't check for it -> this is not a problem since
    # anonymous users do not really have much to lose here
    # FIXME: We always generate a csrf token now, so we could reconsider
    #        this, although it would mean, that people, that have blocked
    #        cookies, will not be able to delete reservations at all.
    if request.is_logged_in:
        request.assert_valid_csrf_token()

    with_virtual = request.is_manager

    # TODO: We might be able to make this a lot more efficient by taking
    #       advantage of the fact that we use a single shared token for
    #       all reservations in the same session (although that might
    #       include submitted reservations too? which would be bad)
    for resource in request.exclude_invisible(self.query()):
        resource.bind_to_libres_context(request.app.libres_context)
        # FIXME: Maybe we should move bound_reservations to the base
        #        Resource class?
        assert hasattr(resource, 'bound_reservations')
        cleanup_virtual_allocations: bool = False
        min_date = max_date = None
        for reservation in resource.bound_reservations(
            request,
            with_virtual=with_virtual
        ):
            if reservation.is_virtual:
                assert with_virtual is True
                scheduler = resource.virtual_scheduler
                cleanup_virtual_allocations = True
                if min_date is None or reservation.start < min_date:
                    min_date = reservation.start
                if max_date is None or reservation.end > max_date:
                    max_date = reservation.end
            else:
                scheduler = resource.scheduler
            # these shouldn't have a ticket yet, so we don't need
            # to worry about it
            scheduler.remove_reservation(
                reservation.token,
                reservation.id
            )

        if cleanup_virtual_allocations:
            assert with_virtual and min_date and max_date
            request.session.flush()
            # NOTE: Since allocations always cover the whole day
            #       we need to align the start and end of the range
            #       to the day
            min_date, max_date = sedate.align_range_to_day(
                min_date,
                max_date,
                resource.timezone
            )
            resource.virtual_scheduler.remove_unused_allocations(
                min_date,
                max_date
            )

    return {
        'reservations': [],
        'delete_link': request.csrf_protected_url(
            request.link(self, name='reservations')
        ),
        # no predictions in the list
        'prediction': None
    }


@OrgApp.json(
    model=ResourceCollection,
    permission=Public,
    name='json',
    open_data=False
)
def view_resources_json(
    self: ResourceCollection,
    request: OrgRequest
) -> JSON_ro:

    view = request.GET.get('view', '')
    is_occupancy = view == 'occupancy'
    if is_occupancy and not request.is_logged_in:
        # NOTE: Only logged in users can see occupancy
        return {}

    filter_occupancy = is_occupancy and not request.is_manager

    def transform(resource: Resource) -> JSON_ro | None:
        # NOTE: Exclude resources where members are not allowed to see
        #       the occupancy. This includes supporters, since they only
        #       need the occupancy of the resource in their ticket.
        if (
            filter_occupancy
            and not getattr(resource, 'occupancy_is_visible_to_members', False)
        ):
            return None

        return {
            'name': resource.name,
            'title': resource.title,
            'url': request.link(resource, name=view),
        }

    @request.after
    def cache(response: BaseResponse) -> None:
        # only update once every minute
        response.cache_control.max_age = 60

    return group_by_column(
        request=request,
        query=self.query(),
        group_column=Resource.group,
        sort_column=Resource.title,
        transform=transform,
        default_group=request.translate(_('Reservations'))
    )


@OrgApp.form(
    model=ResourceCollection,
    name='new-room',
    template='form.pt',
    permission=Private,
    form=get_room_form
)
def handle_new_room(
    self: ResourceCollection,
    request: OrgRequest,
    form: ResourceForm,
    layout: ResourcesLayout | None = None
) -> RenderData | BaseResponse:
    return handle_new_resource(self, request, form, 'room', layout)


@OrgApp.form(
    model=ResourceCollection,
    name='new-daypass',
    template='form.pt',
    permission=Private,
    form=get_daypass_form
)
def handle_new_daypass(
    self: ResourceCollection,
    request: OrgRequest,
    form: ResourceForm,
    layout: ResourcesLayout | None = None
) -> RenderData | BaseResponse:
    return handle_new_resource(self, request, form, 'daypass', layout)


@OrgApp.form(
    model=ResourceCollection,
    name='new-daily-item',
    template='form.pt',
    permission=Private,
    form=get_item_form
)
def handle_new_resource_item(
    self: ResourceCollection,
    request: OrgRequest,
    form: ResourceForm,
    layout: ResourcesLayout | None = None
) -> RenderData | BaseResponse:
    return handle_new_resource(self, request, form, 'daily-item', layout)


def handle_new_resource(
    self: ResourceCollection,
    request: OrgRequest,
    form: ResourceForm,
    type: str,
    layout: ResourcesLayout | None = None
) -> RenderData | BaseResponse:

    if form.submitted(request):
        assert form.title.data is not None
        resource = self.add(
            title=form.title.data,
            type=type,
            timezone='Europe/Zurich'
        )
        form.populate_obj(resource)

        request.success(RESOURCE_TYPES[type]['success'])
        return morepath.redirect(request.link(resource))

    layout = layout or ResourcesLayout(self, request)
    layout.include_editor()
    layout.include_code_editor()
    layout.breadcrumbs.append(Link(RESOURCE_TYPES[type]['title'], '#'))
    layout.edit_mode = True

    return {
        'layout': layout,
        'title': _(RESOURCE_TYPES[type]['title']),
        'form': form,
        'form_width': 'large'
    }


@OrgApp.form(
    model=Resource,
    name='edit',
    template='form.pt',
    permission=Private,
    form=get_resource_form
)
def handle_edit_resource(
    self: Resource,
    request: OrgRequest,
    form: ResourceForm,
    layout: ResourceLayout | None = None
) -> RenderData | BaseResponse:

    if form.submitted(request):
        form.populate_obj(self)

        request.success(_('Your changes were saved'))
        return morepath.redirect(request.link(self))

    elif not request.POST:
        form.process(obj=self)

    layout = layout or ResourceLayout(self, request)
    layout.include_editor()
    layout.include_code_editor()
    layout.breadcrumbs.append(Link(_('Edit'), '#'))
    layout.edit_mode = True

    return {
        'layout': layout,
        'title': self.title,
        'form': form,
        'form_width': 'large'
    }


@OrgApp.form(
    model=Resource,
    name='change-url',
    template='form.pt',
    permission=Private,
    form=ResourceChangeUrlForm
)
def handle_change_resource_url(
    self: Resource,
    request: OrgRequest,
    form: ResourceChangeUrlForm,
    layout: ResourceLayout | None = None
) -> RenderData | BaseResponse:

    messages = [
        _('Stable URLs are important. Here you can change the '
          'path to your site independently from the title.'),
    ]

    if form.submitted(request):
        migration = ResourceNameChange.from_form(self, form)
        link_count = migration.execute(test=form['test'].data)
        if not form['test'].data:
            request.success(_('Your changes were saved'))

            @request.after
            def must_revalidate(response: Response) -> None:
                response.headers.add('cache-control', 'must-revalidate')
                response.headers.add('cache-control', 'max-age=0, public')
                response.headers['expires'] = '0'

            return morepath.redirect(request.link(self))

        messages.append(
            _('${count} links will be replaced by this action.',
              mapping={'count': link_count}))

    elif not request.POST:
        form.process(obj=self)

    return {
        'title': _('Change URL'),
        'layout': layout or ResourceLayout(self, request),
        'form': form,
        'callout': ' '.join(request.translate(m) for m in messages)
    }


@OrgApp.html(model=Resource, template='resource.pt', permission=Public)
def view_resource(
    self: Resource,
    request: OrgRequest,
    layout: ResourceLayout | None = None
) -> RenderData:

    if hasattr(self, 'photo_album_id') and self.photo_album_id:
        request.include('photoswipe')

    return {
        'title': self.title,
        'files': getattr(self, 'files', None),
        'resource': self,
        'layout': layout or ResourceLayout(self, request),
        'feed': request.link(self, name='slots'),
        'resources_url': request.class_link(ResourceCollection, name='json')
    }


@OrgApp.view(model=Resource, request_method='DELETE', permission=Private)
def handle_delete_resource(self: Resource, request: OrgRequest) -> None:

    request.assert_valid_csrf_token()

    def handle_reservation_tickets(
        scheduler: Scheduler,
        session: Session
    ) -> None:

        assert request.current_user is not None

        stmt = (
            session.query(ReservationTicket)
            .options(
                joinedload(ReservationTicket.payment),
                joinedload(ReservationTicket.invoice).selectinload(
                    TicketInvoice.items
                ),
            )
            .filter(
                sa_cast(ReservationTicket.handler_id, UUIDType).in_(
                    scheduler.managed_reservations().with_entities(
                        Reservation.token
                    )
                )
            )
        )

        for ticket in stmt:
            if not ticket:
                continue

            close_ticket(ticket, request.current_user, request)
            ticket.create_snapshot(request)

            # unlink payment from invoice items, delete invoice
            # items and finally delete invoice and unlink from ticket
            if ticket.invoice:
                for invoice_item in ticket.invoice.items:
                    invoice_item.payments = []
                    session.delete(invoice_item)

                session.delete(ticket.invoice)

                # unlink invoice from ticket
                ticket.invoice = None
                ticket.invoice_id = None

            if ticket.payment:
                # unlink payment from reservation
                for reservation in ticket.handler.reservations:
                    reservation.payment = None

                # delete payment from ticket
                session.delete(ticket.payment)
                ticket.payment = None
                ticket.payment_id = None

    collection = ResourceCollection(request.app.libres_context)
    collection.delete(
        self,
        including_reservations=True,
        handle_linked_objects=handle_reservation_tickets,
    )


@OrgApp.form(model=Resource, permission=Private, name='cleanup',
             form=ResourceCleanupForm, template='resource_cleanup.pt')
def handle_cleanup_allocations(
    self: Resource,
    request: OrgRequest,
    form: ResourceCleanupForm,
    layout: ResourceLayout | None = None
) -> RenderData | BaseResponse:
    """ Removes all unused allocations between the given dates. """

    if form.submitted(request):
        start, end, days = form.start.data, form.end.data, form.weekdays.data
        assert start is not None and end is not None
        count = self.scheduler.remove_unused_allocations(start, end, days=days)

        # we also sneakily clean up the virtual allocations in the same
        # time range, ignoring the week day restrictions, we don't need
        # to report these cleanups since they're supposed to be invisible
        self.virtual_scheduler.remove_unused_allocations(start, end)

        request.success(
            _('Successfully removed ${count} unused allocations', mapping={
                'count': count
            })
        )

        return morepath.redirect(request.link(self))

    if request.method == 'GET':
        form.start.data, form.end.data = get_date_range(self, request.params)

    layout = layout or ResourceLayout(self, request)
    layout.breadcrumbs.append(Link(_('Clean up'), '#'))
    layout.editbar_links = None

    return {
        'layout': layout,
        'title': _('Clean up'),
        'form': form
    }


def predict_next_reservation(
    resource: Resource,
    request: OrgRequest,
    reservations: Iterable[BaseReservation]
) -> RenderData | None:

    prediction = utils.predict_next_daterange(
        tuple((r.display_start(), r.display_end()) for r in reservations)
    )

    if not prediction:
        return None

    allocation = resource.scheduler.allocations_in_range(*prediction).first()

    if not allocation:
        return None

    whole_day = sedate.is_whole_day(*prediction, timezone=resource.timezone)
    quota = utils.predict_next_value(tuple(r.quota for r in reservations)) or 1

    if whole_day:
        time = request.translate(_('Whole day'))
    else:
        time = utils.render_time_range(*prediction)

    return {
        'url': request.link(allocation, name='reserve'),
        'start': prediction[0].isoformat(),
        'end': prediction[1].isoformat(),
        'quota': quota,
        'wholeDay': whole_day,
        'time': time
    }


@OrgApp.json(
    model=Resource,
    name='reservations',
    permission=Public,
    open_data=False
)
def get_reservations(self: Resource, request: OrgRequest) -> RenderData:

    # FIXME: Maybe we should move bound_reservations to the base
    #        Resource class?
    assert hasattr(self, 'bound_reservations')
    reservations = tuple(self.bound_reservations(
        request,
        with_virtual=request.is_manager
    ))
    prediction = predict_next_reservation(self, request, reservations)

    return {
        'reservations': [
            utils.ReservationInfo(self, reservation, None, request).as_dict()
            for reservation in reservations
        ],
        'prediction': prediction
    }


def get_date(text: object, default: datetime) -> datetime:
    try:
        date = parse_date(text)
        return datetime(date.year, date.month, date.day, tzinfo=default.tzinfo)
    except (ISO8601Error, TypeError):
        return default


def get_date_range(
    resource: Resource,
    params: Mapping[str, Any]
) -> tuple[datetime, datetime]:

    # FIXME: should we move this to the base class?
    assert hasattr(resource, 'calendar_date_range')
    default_start, default_end = resource.calendar_date_range

    start = get_date(params.get('start'), default_start)
    end = get_date(params.get('end'), default_end)

    start = sedate.replace_timezone(
        datetime(start.year, start.month, start.day), resource.timezone)

    end = sedate.replace_timezone(
        datetime(end.year, end.month, end.day), resource.timezone)

    if end < start:
        start = end

    return sedate.align_range_to_day(start, end, resource.timezone)


def assert_visible_by_members(self: Resource, request: OrgRequest) -> None:
    # managers and supporters can always see this, for everyone else we
    # check if they're actually allowed to see this
    if (
        not (request.is_manager or request.is_supporter)
        and not getattr(self, 'occupancy_is_visible_to_members', False)
    ):
        raise exc.HTTPForbidden()


@OrgApp.json(
    model=Resource,
    name='occupancy-json',
    permission=Personal,
    open_data=False
)
def view_occupancy_json(self: Resource, request: OrgRequest) -> JSON_ro:
    """ Returns the reservations in a fullcalendar compatible events feed.

    See `<https://fullcalendar.io/docs/event_data/events_json_feed/>`_ for
    more information.

    """
    assert_visible_by_members(self, request)

    start, end = utils.parse_fullcalendar_request(request, self.timezone)

    if not (start and end):
        return ()

    # NOTE: Since we include all visible reservations/blockers we don't need
    #       to worry about virtual vs. regular scheduler, either one will
    #       include everything we want to display.
    scheduler = self.scheduler

    blocking_resources = self.blocking_resources()
    all_occupancy_field_ids = sorted({
        as_internal_id(occupancy_field)
        for resource in blocking_resources.values()
        for occupancy_field in resource.occupancy_fields
    })

    # get all reservations and tickets
    query: Query[tuple[Reservation, Ticket, *tuple[str, ...]]]
    query = self.reservations_with_tickets_query(  # type:ignore[attr-defined]
        start, end,
        exclude_pending=False,
        only_managed=False
    ).with_entities(Reservation, Ticket)
    query = query.options(undefer(Reservation.data))
    if all_occupancy_field_ids:
        query = query.outerjoin(
            FormSubmission,
            FormSubmission.id == Reservation.token
        ).add_columns(*(
            FormSubmission.data[field_id].astext.label(field_id)
            for field_id in all_occupancy_field_ids
        ))
        extra_mapping = {
            resource_id: [
                all_occupancy_field_ids.index(as_internal_id(field))
                for field in resource.occupancy_fields
            ]
            for resource_id, resource in blocking_resources.items()
            if resource.occupancy_fields
        }
        if self.occupancy_fields:
            extra_mapping[self.id] = [
                all_occupancy_field_ids.index(as_internal_id(field))
                for field in self.occupancy_fields
            ]
    else:
        extra_mapping = {}

    # get all blockers
    blockers = scheduler.visible_blockers()
    blockers = blockers.filter(start <= ReservationBlocker.start)
    blockers = blockers.filter(ReservationBlocker.end <= end)

    return *(
        holiday.as_dict()
        for holiday in utils.HolidayEventInfo.from_request(
            request, start.date(), end.date()
        )
    ), *(
        res.as_dict()
        for res in utils.ReservationEventInfo.from_reservations(
            request,
            self,
            query,
            blocking_resources,
            extra_mapping
        )
    ), *(
        blk.as_dict()
        for blk in utils.BlockerEventInfo.from_blockers(
            request,
            self,
            blockers,
            blocking_resources
        )
    ), *(
        av.as_dict()
        for av in utils.AvailabilityEventInfo.from_allocations(
            request,
            # get all all master allocations
            scheduler.allocations_in_range(start, end)  # type: ignore[arg-type]
        )
    )


@OrgApp.json(
    model=Resource,
    name='occupancy-stats',
    permission=Personal,
    open_data=False
)
def view_occupancy_stats(self: Resource, request: OrgRequest) -> JSON_ro:
    """ Returns stats for the selected date range.

    """
    assert_visible_by_members(self, request)

    start, end = utils.parse_fullcalendar_request(request, 'Europe/Zurich')

    if not (start and end):
        raise exc.HTTPBadRequest()

    scheduler = self.scheduler
    accepted = func.coalesce(Reservation.data['accepted'] == True, False)
    stats = dict(
        scheduler.visible_reservations()
        .filter(Reservation.status == 'approved')
        .filter(or_(
            and_(
                Reservation.start <= start,
                start <= Reservation.end
            ),
            and_(
                start <= Reservation.start,
                Reservation.start <= end
            )
        ))
        .group_by(accepted)
        .with_entities(accepted, func.count(Reservation.id))
    )

    layout = DefaultLayout(self, request)

    return {
        'range': layout.format_date_range(start.date(), end.date()),
        'count': stats.get(True, 0) + stats.get(False, 0),
        'pending': stats.get(False, 0),
        'utilization': 100.0 - scheduler.availability(start, end),
    }


@OrgApp.html(
    model=Resource,
    permission=Personal,
    name='occupancy',
    template='resource_occupancy.pt'
)
def view_occupancy(
    self: Resource,
    request: OrgRequest,
    layout: ResourceLayout | None = None
) -> RenderData:

    assert_visible_by_members(self, request)

    request.include('occupancycalendar')

    return {
        'title': _('Occupancy'),
        'resource': self,
        'layout': layout or ResourceLayout(self, request),
        'feed': request.link(self, name='occupancy-json'),
        'block_url': request.csrf_protected_url(
            request.link(self, 'add-blocker')
        ) if request.is_manager else None,
        'stats_url': request.link(self, name='occupancy-stats'),
        'resources_url': request.class_link(
            ResourceCollection,
            name='json',
            query_params={'view': 'occupancy'}
        )
    }


def resolve_reservations_access(
    request: OrgRequest
) -> tuple[str | None, bool, UUID | None]:
    """Returns (email, limited, reservation_token). A logged-in citizen sees
    the full view (limited=False); a magic-link token grants only the limited
    view (limited=True): reservations linked to token, no key codes, no ticket
    links. When the magic link carries a reservation_token, the limited view is
    restricted to that single ticket/token."""
    if request.authenticated_email:
        return request.authenticated_email, False, None
    payload = request.load_url_safe_token(
        request.GET.get('token'), request.GET.get('salt'), None
    )
    if not isinstance(payload, dict):
        return None, False, None
    return payload['email'], True, payload.get('token')


@OrgApp.json(
    model=ResourceCollection,
    name='my-reservations-json',
    permission=Public,
    open_data=False,
)
def view_my_reservations_json(
    self: ResourceCollection,
    request: OrgRequest
) -> JSON_ro:
    """ Returns the reservations in a fullcalendar compatible events feed.

    See `<https://fullcalendar.io/docs/event_data/events_json_feed/>`_ for
    more information.

    """
    if not request.app.org.citizen_login_enabled:
        raise exc.HTTPNotFound()

    email, limited, reservation_token = resolve_reservations_access(request)
    if email is None:
        raise exc.HTTPForbidden()

    start, end = utils.parse_fullcalendar_request(request, 'Europe/Zurich')

    if not (start and end):
        return ()

    path = module_path('onegov.org', 'queries/my-reservations.sql')
    stmt = as_selectable_from_path(path)

    conditions = [
        func.lower(stmt.c.email) == email.lower(),
        start <= stmt.c.start,
        stmt.c.start <= end,
    ]

    if reservation_token:
        conditions.append(stmt.c.token == reservation_token)

    records = request.session.execute(select(*stmt.c).where(and_(*conditions)))

    return [
        utils.MyReservationEventInfo(
            id=r.id,
            token=r.token,
            start=r.start,
            end=r.end,
            accepted=r.accepted,
            timezone=r.timezone,
            resource=r.resource,
            resource_id=r.resource_id,
            ticket_id=r.ticket_id,
            handler_code=r.handler_code,
            ticket_number=r.ticket_number,
            key_code=r.key_code,
            request=request,
            limited=limited
        ).as_dict() for r in records
    ]


@OrgApp.html(
    model=ResourceCollection,
    name='my-reservations-pdf',
    permission=Public
)
def view_my_reservations_pdf(
    self: ResourceCollection,
    request: OrgRequest
) -> Response:
    """ Returns the reservations as PDF. """
    if not request.app.org.citizen_login_enabled:
        raise exc.HTTPNotFound()

    email, limited, reservation_token = resolve_reservations_access(request)
    if email is None:
        raise exc.HTTPForbidden()

    start, end = utils.parse_fullcalendar_request(request, 'Europe/Zurich')

    if not (start and end):
        raise exc.HTTPBadRequest()

    path = module_path('onegov.org', 'queries/my-reservations.sql')
    stmt = as_selectable_from_path(path)

    conditions = [
        func.lower(stmt.c.email) == email.lower(),
        start <= stmt.c.start,
        stmt.c.start <= end,
    ]

    if reservation_token:
        conditions.append(stmt.c.token == reservation_token)

    if limited or request.GET.get('accepted') == '1':
        conditions.append(stmt.c.accepted.is_(True))

    records = request.session.execute(select(*stmt.c).where(and_(*conditions)))

    content = MyReservationsPdf.from_reservations(request, [
        utils.MyReservationEventInfo(
            id=r.id,
            token=r.token,
            start=r.start,
            end=r.end,
            accepted=r.accepted,
            timezone=r.timezone,
            resource=r.resource,
            resource_id=r.resource_id,
            ticket_id=r.ticket_id,
            handler_code=r.handler_code,
            ticket_number=r.ticket_number,
            key_code=r.key_code,
            request=request,
            limited=limited
        ) for r in records
    ], start, end)

    return Response(
        content.read(),
        content_type='application/pdf',
        # limited: no email in the filename
        content_disposition='attachment; filename={}-{}-{}.pdf'.format(
            'my-reservations' if limited else f'my-reservations-{email}',
            start.strftime('%Y%m%d'),
            end.strftime('%Y%m%d')
        )
    )


@OrgApp.html(
    model=ResourceCollection,
    permission=Public,
    name='my-reservations',
    template='resource_occupancy.pt'
)
def view_my_reservations(
    self: ResourceCollection,
    request: OrgRequest,
    layout: DefaultLayout | None = None
) -> RenderData:

    if not request.app.org.citizen_login_enabled:
        raise exc.HTTPNotFound()

    email, limited, _reservation_token = resolve_reservations_access(request)
    if email is None:
        # no session, no valid token: redirect to login
        assert_citizen_logged_in(request)

    # NOTE: For some reason we need to manually include common
    #       and fullcalendar in addition to occupancycalendar
    #       here. Maybe because we use DefaultLayout?
    request.include('common')
    request.include('fullcalendar')
    request.include('occupancycalendar')

    # limited visitors carry their token into the feeds
    feed_params = {
        'token': request.GET.get('token') or '',
        'salt': request.GET.get('salt') or '',
    } if limited else {}

    layout = layout or DefaultLayout(self, request)
    layout.breadcrumbs = [
        Link(_('Homepage'), layout.homepage_url),
        Link(_('Overview'), request.class_link(CitizenDashboard)),
        Link(_('My Reservations'), '#')
    ]

    layout.editbar_links = [] if limited else [
        Link(
            _('Subscribe'),
            request.link(self, 'my-reservations-subscribe'),
            classes={'subscribe-link'},
            icon='rss'
        )
    ]

    try:
        date = date_t.fromisoformat(request.GET.get('date', ''))
    except Exception:
        date = None

    return {
        'title': _('My Reservations'),
        'resource': Bunch(
            type='room',
            name='',
            date=date,
            view=request.GET.get('view'),
            highlights_min=request.GET.get('highlights_min'),
            highlights_max=request.GET.get('highlights_max'),
            default_view='timeGridWeek'
        ),
        'layout': layout,
        'feed': request.link(
            self, name='my-reservations-json', query_params=feed_params
        ),
        'pdf_url': request.link(
            self, name='my-reservations-pdf', query_params=feed_params
        ),
        'limited': limited,
        'login_url': request.link(
            Auth.from_request_path(request), name='citizen-login'
        ),
    }


@OrgApp.html(
    model=ResourceCollection,
    template='resource-subscribe.pt',
    permission=Public,
    name='my-reservations-subscribe'
)
def view_my_reservations_subscribe(
    self: ResourceCollection,
    request: OrgRequest,
    layout: DefaultLayout | None = None
) -> RenderData:

    assert_citizen_logged_in(request)

    salt = secrets.token_urlsafe(16)
    url_obj = URL(request.link(self, 'my-reservations-ical'))
    url_obj = url_obj.scheme('webcal')
    token = request.new_url_safe_token(request.authenticated_email, salt)
    url_obj = url_obj.query_param('token', token)
    url_obj = url_obj.query_param('salt', salt)
    url = url_obj.as_string()

    layout = layout or DefaultLayout(self, request)
    layout.breadcrumbs = [
        Link(_('Homepage'), layout.homepage_url),
        Link(_('Overview'), request.class_link(CitizenDashboard)),
        Link(_('My Reservations'), request.url.replace('-subscribe', '')),
        Link(_('Subscribe'), '#')
    ]

    # generate a second url which includes key codes
    if request.app.org.kaba_configurations:
        salt = secrets.token_urlsafe(16)
        url_obj = URL(request.link(self, 'my-reservations-ical'))
        url_obj = url_obj.scheme('webcal')
        token = request.new_url_safe_token(
            [request.authenticated_email, True],
            salt
        )
        url_obj = url_obj.query_param('token', token)
        url_obj = url_obj.query_param('salt', salt)
        key_code_url = url_obj.as_string()
    else:
        key_code_url = None

    return {
        'title': _('Subscribe'),
        'resource': self,
        'layout': layout,
        'url': url,
        'key_code_url': key_code_url,
    }


@OrgApp.view(
    model=ResourceCollection,
    permission=Public,
    name='my-reservations-ical'
)
def view_my_reservations_ical(
    self: ResourceCollection,
    request: OrgRequest
) -> Response:

    salt = request.GET.get('salt')
    token = request.GET.get('token')
    payload = request.load_url_safe_token(token, salt, None)
    include_key_code = False
    reservation_token: UUID | None = None
    if isinstance(payload, list):  # existing handed-out key-code links
        email, include_key_code = payload
    elif isinstance(payload, dict):  # per-ticket magic links
        email = payload.get('email')
        reservation_token = payload.get('token')
    else:  # plain-string tokens / durable feed links
        email = payload
    if not isinstance(email, str):
        raise exc.HTTPForbidden()

    s = utcnow() - timedelta(days=30)
    e = utcnow() + timedelta(days=365)

    cal = icalendar.Calendar()
    cal.add('prodid', '-//OneGov//onegov.org//')
    cal.add('version', '2.0')
    cal.add('method', 'PUBLISH')

    prefix = request.translate(_('My Reservations'))
    cal.add('x-wr-calname', f'{prefix} {request.app.org.title}')
    # generate a unique id for this calendar
    sha1 = hashlib.new('sha1', usedforsecurity=False)
    sha1.update(email.encode('utf-8'))
    sha1.update(request.app.application_id.encode('utf-8'))
    cal.add('x-wr-relcalid', sha1.hexdigest())

    # refresh every 120 minutes by default (Outlook and maybe others)
    cal.add('x-published-ttl', 'PT120M')

    # add allocations/reservations
    date = utcnow()
    path = module_path('onegov.org', 'queries/my-reservations.sql')
    stmt = as_selectable_from_path(path)

    conditions = [
        func.lower(stmt.c.email) == email.lower(),
        s <= stmt.c.start, stmt.c.start <= e,
        # only include accepted reservations in ICS file
        stmt.c.accepted.is_(True)
    ]
    if reservation_token:
        conditions.append(stmt.c.token == reservation_token)
    records = request.session.execute(select(*stmt.c).where(and_(*conditions)))

    ticket_label = request.translate(_('Check request status'))
    key_code_label = request.translate(_('Key Code'))

    for r in records:
        start = r.start
        end = r.end + timedelta(microseconds=1)

        url = request.class_link(Ticket, {
            'handler_code': r.handler_code,
            'id': r.ticket_id
        }, name='status')
        description = f'{r.ticket_number}\n{ticket_label}: {url}'
        if include_key_code and r.key_code:
            description = f'{description}\n{key_code_label}: {r.key_code}'

        evt = icalendar.Event()
        evt.add('uid', f'{r.token}-{r.id}')
        evt.add('summary', r.resource)
        evt.add('location', r.resource)
        evt.add('description', description)
        evt.add('dtstart', standardize_date(start, 'UTC'))
        evt.add('dtend', standardize_date(end, 'UTC'))
        evt.add('dtstamp', date)
        evt.add('url', url)

        cal.add_component(evt)

    # durable magic-link feed: no email in the filename
    suffix = '-with-key-codes' if include_key_code else ''
    filename = f'inline; filename=my-reservations{suffix}.ics'
    return Response(
        cal.to_ical(),
        content_type='text/calendar',
        content_disposition=filename,
    )


@OrgApp.html(
    model=Resource,
    template='resource-subscribe.pt',
    permission=Private,
    name='subscribe'
)
def view_resource_subscribe(
    self: Resource,
    request: OrgRequest,
    layout: ResourceLayout | None = None
) -> RenderData:

    url_obj = URL(request.link(self, 'ical'))
    url_obj = url_obj.scheme('webcal')

    if url_obj.has_query_param('view'):
        url_obj = url_obj.remove_query_param('view')

    if self.access_token is not None:
        url_obj = url_obj.query_param('access-token', self.access_token)
    url = url_obj.as_string()

    # generate a second url which includes blocking resources
    if self.blocking_resource_ids():
        url_obj = url_obj.query_param('blocking-resources', '1')
        blocking_url = url_obj.as_string()
    else:
        blocking_url = None

    layout = layout or ResourceLayout(self, request)
    layout.breadcrumbs.append(Link(_('Subscribe'), '#'))

    return {
        'title': self.title,
        'resource': self,
        'layout': layout,
        'url': url,
        'blocking_url': blocking_url
    }


@OrgApp.view(model=Resource, permission=Public, name='ical')
def view_ical(self: Resource, request: OrgRequest) -> Response:
    assert self.access_token is not None

    if request.params.get('access-token') != self.access_token:
        raise exc.HTTPForbidden()

    blocking_resources = request.params.get('blocking-resources') == '1'

    range_start = utcnow() - timedelta(days=30)
    range_end = utcnow() + timedelta(days=730)

    cal = icalendar.Calendar()
    cal.add('prodid', '-//OneGov//onegov.org//')
    cal.add('version', '2.0')
    cal.add('method', 'PUBLISH')

    cal.add('x-wr-calname', self.title)
    cal.add('x-wr-relcalid', self.id.hex)

    # refresh every 30 minutes by default (Outlook and maybe others)
    # this is a higher frequency than my-reservations, since it can
    # have quite a bit of activity on busy days
    cal.add('x-published-ttl', 'PT30M')

    if blocking_resources:
        resources = self.blocking_resources()
    else:
        # even if we exclude blocking resources we want to include our
        # virtual resource, since those reservations still apply to the
        # same physical resource
        resources = {self.virtual_id: self}
    resources[self.id] = self

    all_ical_fields = {
        ical_field
        for resource in resources.values()
        for ical_field in resource.ical_fields
    }

    # add reservations
    date = utcnow()
    query = (
        request.session.query(Reservation)
        .join(
            Ticket,
            sa_cast(Ticket.handler_id, UUIDType) == Reservation.token
        )
        .with_entities(
            Reservation.id.label('id'),
            Reservation.resource.label('resource_id'),
            Reservation.token.label('token'),
            Ticket.subtitle.label('title'),
            Ticket.number.label('description'),
            Reservation.start.label('start'),
            Reservation.end.label('end'),
            Ticket.id.label('ticket_id'),
            Ticket.handler_code.label('handler_code'),
            *(
                FormSubmission.data[as_internal_id(field)].astext.label(field)
                for field in all_ical_fields
            )
        )
        .filter(Reservation.status == 'approved')
        .filter(sa_cast(Reservation.data['accepted'], Boolean).is_(True))
        .filter(Reservation.start >= range_start)
        .filter(Reservation.start <= range_end)
        .filter(Reservation.resource.in_(resources.keys()))
    )
    if all_ical_fields:
        query = query.outerjoin(
            FormSubmission,
            FormSubmission.id == Reservation.token
        )

    ticket_label = request.translate(_('Ticket'))
    for r in query:
        start = r.start
        end = r.end + timedelta(microseconds=1)

        resource = resources.get(r.resource_id, self)
        url = request.class_link(Ticket, {
            'handler_code': r.handler_code,
            'id': r.ticket_id
        })
        description = '\n'.join((
            r.description,
            *(
                f'{field}: {value}'
                for field in resource.ical_fields
                if (value := getattr(r, field))
            ),
            f'{ticket_label}: {url}'
        ))
        evt = icalendar.Event()
        evt.add('uid', f'{r.token}-{r.id}')
        evt.add('summary', r.title)
        evt.add('location', resource.title)
        evt.add('description', description)
        evt.add('dtstart', standardize_date(start, 'UTC'))
        evt.add('dtend', standardize_date(end, 'UTC'))
        evt.add('dtstamp', date)
        evt.add('url', url)

        cal.add_component(evt)

    # add blockers
    blocker_label = request.translate(_('Blocker'))
    for blocker_id, resource_id, title, start, end in (
        request.session.query(
            ReservationBlocker.id.label('id'),
            ReservationBlocker.resource.label('resource_id'),
            ReservationBlocker.reason.label('title'),
            ReservationBlocker.start.label('start'),
            ReservationBlocker.end.label('end'),
        )
        .filter(ReservationBlocker.start >= range_start)
        .filter(ReservationBlocker.start <= range_end)
        .filter(ReservationBlocker.resource.in_(resources.keys()))
    ):
        assert start and end
        end += timedelta(microseconds=1)
        if not title:
            title = blocker_label

        resource = resources.get(resource_id, self)
        evt = icalendar.Event()
        evt.add('uid', f'blocker-{blocker_id}')
        evt.add('summary', title)
        evt.add('location', resource.title)
        evt.add('description', title)
        evt.add('dtstart', standardize_date(start, 'UTC'))
        evt.add('dtend', standardize_date(end, 'UTC'))
        evt.add('dtstamp', date)

        cal.add_component(evt)

    return Response(
        cal.to_ical(),
        content_type='text/calendar',
        content_disposition=f'inline; filename={self.name}.ics'
    )


@OrgApp.form(
    model=Resource,
    permission=Private,
    name='export',
    template='export.pt',
    form=ResourceExportForm
)
def view_export(
    self: Resource,
    request: OrgRequest,
    form: ResourceExportForm,
    layout: ResourceLayout | None = None
) -> RenderData | BaseResponse:

    layout = layout or ResourceLayout(self, request)
    layout.breadcrumbs.append(Link(_('Occupancy'), '#'))
    layout.editbar_links = None

    # XXX this could be turned into a redirect to a GET view, which would
    # make it easier for scripts to get this data, but since we don't have
    # a good API story anyway we don't have spend to much energy on it here
    # - instead we should do this in a comprehensive fashion
    if form.submitted(request):
        field_order, results = run_export(
            resource=self,
            start=form.data['start'],
            end=form.data['end'],
            nested=form.format == 'json',
            formatter=layout.export_formatter(form.format)
        )

        return form.as_export_response(results, self.title, key=field_order)

    if request.method == 'GET':
        form.start.data, form.end.data = get_date_range(self, request.params)

    return {
        'layout': layout,
        'title': _('Export'),
        'form': form,
        'explanation': _('Exports the reservations of the given date range.')
    }


@OrgApp.form(
    model=ResourceCollection,
    permission=Private,
    name='export-all',
    template='export.pt',
    form=AllResourcesExportForm
)
def view_export_all(
    self: ResourceCollection,
    request: OrgRequest,
    form: AllResourcesExportForm,
    layout: ResourcesLayout | None = None
) -> RenderData | BaseResponse:

    self.title = _('Export All')  # type:ignore
    layout = layout or ResourcesLayout(self, request)
    layout.edit_mode = True
    layout.editmode_links[0].text = _('Export')  # type:ignore
    layout.editmode_links[0].attrs['class'].discard('save-link')  # type:ignore
    layout.editmode_links[0].attrs['class'].add('export-link')  # type:ignore

    if form.submitted(request):

        default_group = request.translate(_('General'))
        resources = group_by_column(request=request, query=self.query(),
                                    default_group=default_group,
                                    group_column=Resource.group,
                                    sort_column=Resource.title)

        ext_resources = group_by_column(request,
                                        query=ExternalLinkCollection.for_model(
                                            request.session,
                                            ResourceCollection).query(),
                                        group_column=ExternalLink.group,
                                        sort_column=ExternalLink.order)

        grouped = combine_grouped(resources, ext_resources,
                                  sort=lambda x: x.title)

        all_results = []
        all_titles = []
        all_field_order = []

        for entries in grouped.values():
            for resource in entries:
                if isinstance(resource, ExternalLink):
                    continue

                resource.bind_to_libres_context(request.app.libres_context)

                field_order, results = run_export(
                    resource=resource,
                    start=form.data['start'],
                    end=form.data['end'],
                    nested=form.format == 'json',
                    formatter=layout.
                    export_formatter(form.format)
                )

                if results:
                    all_results.append(results)
                    all_titles.append(resource.title)
                    all_field_order.append(field_order)

        if not all_results:
            request.alert(_('No reservations found for the given date range.'))
            return request.redirect(request.url)

        return Response(
            form.as_multiple_export_response(
                results=all_results, titles=all_titles, keys=all_field_order
            ),
            content_type=(
                'application/vnd.openxmlformats'
                '-officedocument.spreadsheetml.sheet'
            ),
            content_disposition='inline; filename={}.xlsx'.format(
                'All-Reservations-Export'
            )
        )

    if request.method == 'GET':

        # FIXME: This has a weird singularity on saturday where the interval
        #        goes backwards one day, the original code had the same issue
        #        Technically nobody should be exportings things on a Saturday
        #        but it probably still makes sense to handle this better
        start = date_t.today()
        day_idx = (start.weekday() + 1) % 7  # turn sunday into 0, monday
        friday = start + timedelta(days=5 - day_idx)

        form.start.data, form.end.data = start, friday

    return {
        'layout': layout,
        'title': _('Export'),
        'form': form,
        'explanation': _(
            'Exports the reservations of all resources in'
            ' a given date range.'
        )
    }


def run_export(
    resource: Resource,
    start: DateLike,
    end: DateLike,
    nested: bool,
    formatter: Callable[[Any], object]
) -> tuple[Callable[[str], tuple[int, str]], list[dict[str, Any]]]:

    start = sedate.replace_timezone(
        datetime(start.year, start.month, start.day),
        resource.timezone
    )
    end = sedate.replace_timezone(
        datetime(end.year, end.month, end.day),
        resource.timezone
    )

    start, end = sedate.align_range_to_day(start, end, resource.timezone)

    query: Query[ReservationExportRow]
    query = resource.reservations_with_tickets_query(  # type: ignore[attr-defined]
        start, end,
        include_virtual=True
    )
    # FormSubmission is optional
    query = query.outerjoin(
        FormSubmission, Reservation.token == FormSubmission.id
    )
    query = query.with_entities(
        Reservation.start,
        Reservation.end,
        Reservation.quota,
        Reservation.email,
        Ticket.number,
        Ticket.subtitle,
        FormSubmission.data,
    )

    results = []
    keywords = ('start', 'end', 'quota', 'email', 'ticket', 'title')

    for record in query:
        result: dict[str, Any] = OrderedDict()

        start = sedate.to_timezone(record[0], resource.timezone)
        end = sedate.to_timezone(record[1], resource.timezone)
        end += timedelta(microseconds=1)

        result['start'] = formatter(start)
        result['end'] = formatter(end)
        result['quota'] = formatter(record[2])
        result['email'] = formatter(record[3])
        result['ticket'] = formatter(record[4])
        result['title'] = formatter(record[5])

        if nested:
            result['form'] = {
                k: formatter(v)
                for k, v in record[6].items()
            }
        else:
            for key, value in record[6].items():
                result['form_' + key] = formatter(value)

        results.append(result)

    return keywords_first(keywords), results

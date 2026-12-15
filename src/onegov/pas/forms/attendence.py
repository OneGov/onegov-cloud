import datetime

from decimal import Decimal, ROUND_HALF_UP
from datetime import date

from wtforms import HiddenField

from onegov.form import Form
from onegov.form.fields import ChosenSelectField
from onegov.form.fields import MultiCheckboxField
from onegov.form.utils import coerce_uuid
from onegov.pas import _
from onegov.pas.collections import PASCommissionCollection
from onegov.pas.collections import PASParliamentarianCollection
from onegov.pas.utils import get_attendance_parliamentarians
from onegov.pas.utils import get_attendance_settlement_run
from onegov.pas.utils import last_name_sort_key
from onegov.pas.utils import settlement_run_on
from onegov.pas.utils import periods_overlap
from onegov.pas.custom import AttendenceCollection
from onegov.pas.models import Attendence
from onegov.pas.models import PASCommission, PASCommissionMembership
from onegov.pas.models import SettlementRun
from onegov.pas.models.attendence import TYPES
from wtforms.fields import BooleanField
from wtforms.fields import DateField
from wtforms.fields import DecimalField
from wtforms.fields import RadioField
from wtforms.fields import SelectChoice
from wtforms.validators import InputRequired, NumberRange, ValidationError
from onegov.user import User

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Collection
    from onegov.core.request import CoreRequest
    from onegov.pas.models import PASParliamentarian
    from onegov.pas.request import PasRequest
    from typing import Any
    from uuid import UUID


class SettlementRunBoundMixin:

    if TYPE_CHECKING:
        # forward declaration of required attributes
        date: DateField
        request: CoreRequest

    def ensure_date(self) -> bool:
        if self.date.data:
            query = self.request.session.query(SettlementRun)
            query = query.filter(
                SettlementRun.active.is_(True),
                SettlementRun.start <= self.date.data,
            )
            if not query.first():
                assert isinstance(self.date.errors, list)
                self.date.errors.append(
                    _('No within an active settlement run.')
                )
                return False

        return True

    def set_default_value_to_settlement_run_start(self) -> None:
        if self.request.method == 'POST':
            return

        settlement_run = get_attendance_settlement_run(self.request)
        if settlement_run is not None:
            self.date.data = settlement_run.start


def booking_window(
    request: CoreRequest,
    run: SettlementRun | None = None,
) -> tuple[date, date]:
    """Members of this period can be booked, the membership on the meeting
    date itself is checked on submit.

    """
    run = run or get_attendance_settlement_run(request)
    if run is None:
        today = date.today()
        return today, today
    return run.start, run.end


def led_commission_members(
    request: CoreRequest,
    president: PASParliamentarian,
    run: SettlementRun | None = None,
) -> dict[UUID, list[PASCommissionMembership]]:
    """Memberships within the booking window in the commissions the
    president currently leads, grouped by member.

    """
    led_commission_ids = {
        presidency.commission_id
        for presidency in president.commission_memberships_on(
            on_date=date.today(),
            role='president',
        )
    }
    if not led_commission_ids:
        return {}

    start, end = booking_window(request, run)
    query = request.session.query(PASCommissionMembership).filter(
        PASCommissionMembership.commission_id.in_(led_commission_ids),
        PASCommissionMembership.parliamentarian_id != president.id,
    )
    members: dict[UUID, list[PASCommissionMembership]] = {}
    for membership in query:
        if periods_overlap(membership.start, membership.end, start, end):
            members.setdefault(membership.parliamentarian_id, []).append(
                membership
            )
    return members


def member_title(
    request: CoreRequest,
    memberships: list[PASCommissionMembership],
) -> str:
    """Former members can still be booked for meetings before their exit,
    the exit date in the title makes them stand out.

    """
    title = memberships[0].parliamentarian.title
    today = date.today()
    if any(membership.is_active_on(today) for membership in memberships):
        return title
    ends = [m.end for m in memberships if m.end is not None]
    if not ends:
        return title
    left = request.translate(
        _(
            'left on ${date}',
            mapping={'date': max(ends).strftime('%d.%m.%Y')},
        )
    )
    return f'{title} ({left})'


def hours_to_minutes(hours: Decimal | None) -> Decimal:
    """A duration is entered in hours and stored in minutes. Both are
    exact, 2.01 h is stored as 120.60 and not as 120.

    """
    return (hours or Decimal('0')) * 60


def minutes_to_hours(minutes: Decimal) -> Decimal:
    """The inverse of :func:`hours_to_minutes`. Rows written before the
    duration became fractional are not exact, they get cut down to the two
    places the field accepts.

    """
    return (minutes / 60).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


class AttendenceForm(Form, SettlementRunBoundMixin):

    request: PasRequest

    date = DateField(
        label=_('Date'),
        validators=[InputRequired()],
        default=datetime.date.today
    )

    duration = DecimalField(
        places=2,
        label=_('Duration in hours'),
        validators=[InputRequired(), NumberRange(min=0)],
    )

    type = RadioField(
        label=_('Type'),
        choices=[SelectChoice(value, label) for value, label in TYPES.items()],
        validators=[InputRequired()],
        default='plenary'
    )

    parliamentarian_id = ChosenSelectField(
        label=_('Parliamentarian'),
        validators=[InputRequired()],
        coerce=coerce_uuid,
    )

    commission_id = ChosenSelectField(
        label=_('Commission'),
        validators=[InputRequired()],
        coerce=coerce_uuid,
        depends_on=('type', '!plenary'),
    )

    abschluss = BooleanField(
        label=_('Abschluss'),
        description=_('Mark as completed/closed'),
    )

    def _can_edit_parliamentarian(
        self, parliamentarian_id: UUID
    ) -> tuple[bool, str | None]:
        """Check if current user can edit attendance for given parl ID.

        Returns: (can_edit, error_message)
        """
        if not hasattr(self.request.identity, 'role'):
            return (False, _('No role found for user.'))

        role = self.request.identity.role
        if role in ('admin', 'editor'):
            return (True, None)

        if role not in ('parliamentarian', 'commission_president'):
            return (False, _('Insufficient permissions.'))

        user = (
            self.request.session.query(User)
            .filter_by(username=self.request.identity.userid)
            .first()
        )
        if not user or not user.parliamentarian:  # type: ignore[attr-defined]
            return (False, _('User has no parliamentarian record.'))

        user_parl_id = user.parliamentarian.id  # type: ignore[attr-defined]

        if parliamentarian_id == user_parl_id:
            return (True, None)

        if role == 'parliamentarian':
            return (False, _('You can only edit your own attendance.'))

        target_parl = PASParliamentarianCollection(self.request.app).by_id(
            parliamentarian_id
        )
        if not target_parl:
            return (False, _('Target parliamentarian not found.'))

        today = date.today()
        presidencies = user.parliamentarian.commission_memberships_on(  # type: ignore[attr-defined]
            on_date=today,
            role='president',
        )
        target_memberships = target_parl.commission_memberships_on(
            on_date=self.date.data or today,
        )
        for presidency in presidencies:
            if any(
                membership.commission_id == presidency.commission_id
                for membership in target_memberships
            ):
                return (True, None)

        return (
            False,
            _(
                'You can only edit your own or your commission '
                "members' attendance."
            ),
        )

    def validate_parliamentarian_id(self, field: ChosenSelectField) -> None:
        """Prevent parliamentarians from editing other people's attendance."""
        can_edit, error_msg = self._can_edit_parliamentarian(field.data)
        if not can_edit and error_msg is not None:
            raise ValidationError(error_msg)

    def ensure_commission(self) -> bool:
        if (
            self.type.data
            and self.type.data != 'plenary'
            and self.commission_id.data
            and self.parliamentarian_id.data
        ):
            collection = PASParliamentarianCollection(self.request.app)
            parliamentarian = collection.by_id(self.parliamentarian_id.data)
            if parliamentarian:
                memberships = [
                    membership
                    for membership in parliamentarian.commission_memberships
                    if membership.commission_id == self.commission_id.data
                ]
                if not memberships:
                    assert isinstance(self.commission_id.errors, list)
                    self.commission_id.errors.append(
                        _('Parliamentarian is not in this commission.')
                    )
                    return False
                if self.date.data and not any(
                    membership.is_active_on(self.date.data)
                    for membership in memberships
                ):
                    assert isinstance(self.commission_id.errors, list)
                    self.commission_id.errors.append(
                        _(
                            'Parliamentarian was not a member of this '
                            'commission on this date.'
                        )
                    )
                    return False

        return True

    def process_obj(self, obj: Attendence) -> None:  # type:ignore
        super().process_obj(obj)
        self.duration.data = minutes_to_hours(obj.duration)

    def populate_obj(  # type: ignore[override]
        self,
        obj: Attendence,  # type: ignore[override]
        exclude: Collection[str] | None = None,
        include: Collection[str] | None = None
    ) -> None:
        super().populate_obj(obj, exclude, include)
        obj.commission_id = obj.commission_id or None
        obj.duration = hours_to_minutes(obj.duration)
        if obj.type == 'plenary':
            obj.commission_id = None

    def get_useful_data(self) -> dict[str, Any]:  # type:ignore[override]
        result = super().get_useful_data()
        result['commission_id'] = result.get('commission_id') or None
        if result.get('type', '') == 'plenary':
            result['commission_id'] = None
        result['duration'] = hours_to_minutes(result.get('duration'))
        return result

    def on_request(self) -> None:
        self.set_default_value_to_settlement_run_start()

        # an edited attendance offers the people of its own run, not
        # of the run picked in the attendance list
        run = None
        if isinstance(self.model, Attendence):
            run = settlement_run_on(self.request.session, self.model.date)

        if not self.request.is_admin:
            self.type.choices = [
                choice
                for choice in self.type.choices
                if choice.value != 'plenary'
            ]

        if (
            hasattr(self.request.identity, 'role')
            and self.request.identity.role == 'parliamentarian'
        ):
            user = (
                self.request.session.query(User)
                .filter_by(username=self.request.identity.userid)
                .first()
            )
            if user and (parliamentarian := user.parliamentarian):  # type: ignore[attr-defined]
                self.parliamentarian_id.choices = [SelectChoice(
                    parliamentarian.id.hex,
                    parliamentarian.title
                )]
            else:
                self.parliamentarian_id.choices = []
                self.request.warn_no_parliamentarian()
        elif (
            hasattr(self.request.identity, 'role')
            and self.request.identity.role == 'commission_president'
        ):
            user = (
                self.request.session.query(User)
                .filter_by(username=self.request.identity.userid)
                .first()
            )
            if user and (parliamentarian := user.parliamentarian):  # type: ignore[attr-defined]
                choices = [SelectChoice(
                    parliamentarian.id.hex,
                    parliamentarian.title,
                )]

                for members in led_commission_members(
                    self.request, parliamentarian, run
                ).values():
                    member = members[0].parliamentarian
                    choices.append(
                        SelectChoice(
                            member.id.hex,
                            member_title(self.request, members),
                        )
                    )

                self.parliamentarian_id.choices = choices
            else:
                self.parliamentarian_id.choices = []
                self.request.warn_no_parliamentarian()
        else:
            parliamentarians = get_attendance_parliamentarians(
                self.request, run
            )
            if (
                isinstance(self.model, Attendence)
                and self.model.parliamentarian not in parliamentarians
            ):
                parliamentarians.append(self.model.parliamentarian)
                parliamentarians.sort(key=last_name_sort_key)
            self.parliamentarian_id.choices = [
                SelectChoice(p.id.hex, p.title) for p in parliamentarians
            ]

        # Filter commission choices based on user role
        if hasattr(
            self.request.identity, 'role'
        ) and self.request.identity.role in (
            'parliamentarian',
            'commission_president',
        ):
            user = (
                self.request.session.query(User)
                .filter_by(username=self.request.identity.userid)
                .first()
            )
            if user and user.parliamentarian:  # type: ignore[attr-defined]
                parliamentarian = user.parliamentarian  # type: ignore[attr-defined]
                memberships = parliamentarian.commission_memberships_on(
                    on_date=date.today(),
                )
                commission_ids = [
                    membership.commission_id
                    for membership in memberships
                ]
                self.commission_id.choices = [
                    SelectChoice(commission.id.hex, commission.title)
                    for commission in PASCommissionCollection(
                        self.request.session
                    ).query()
                    if commission.id in commission_ids
                ]
            else:
                self.commission_id.choices = []
        else:
            self.commission_id.choices = [
                SelectChoice(commission.id.hex, commission.title)
                for commission in PASCommissionCollection(
                    self.request.session
                ).query()
            ]
        self.commission_id.choices.insert(0, SelectChoice('', '-'))


class AttendenceAddForm(AttendenceForm):

    def on_request(self) -> None:
        super().on_request()

        # Limit choices based on user role
        if (hasattr(self.request.identity, 'role')
            and self.request.identity.role == 'parliamentarian'):
            # Regular parliamentarians can only select themselves
            user = self.request.session.query(User).filter_by(
                username=self.request.identity.userid).first()
            if user and (parliamentarian := user.parliamentarian):  # type: ignore[attr-defined]
                self.parliamentarian_id.choices = [
                    SelectChoice(parliamentarian.id.hex, parliamentarian.title)
                ]
            else:
                self.parliamentarian_id.choices = []
        elif (hasattr(self.request.identity, 'role')
              and self.request.identity.role == 'commission_president'):
            # Commission presidents can select themselves + commission members
            user = self.request.session.query(User).filter_by(
                username=self.request.identity.userid).first()
            if user and (parliamentarian := user.parliamentarian):  # type: ignore[attr-defined]
                choices = [SelectChoice(
                    parliamentarian.id.hex,
                    parliamentarian.title
                )]

                for members in led_commission_members(
                    self.request, parliamentarian
                ).values():
                    member = members[0].parliamentarian
                    choices.append(
                        SelectChoice(
                            member.id.hex,
                            member_title(self.request, members),
                        )
                    )

                self.parliamentarian_id.choices = choices
            else:
                self.parliamentarian_id.choices = []
        else:
            self.parliamentarian_id.choices = [
                SelectChoice(p.id.hex, p.title)
                for p in get_attendance_parliamentarians(self.request)
            ]


class AttendenceAddPlenaryForm(Form, SettlementRunBoundMixin):

    date = DateField(
        label=_('Date'),
        validators=[InputRequired()],
        default=datetime.date.today
    )

    duration = DecimalField(
        places=2,
        label=_('Duration in hours'),
        validators=[InputRequired(), NumberRange(min=0)],
    )

    parliamentarian_id = MultiCheckboxField(
        label=_('Parliamentarian'),
        validators=[InputRequired()],
        coerce=coerce_uuid,
    )

    def get_useful_data(self) -> dict[str, Any]:  # type:ignore[override]
        result = super().get_useful_data()
        result['duration'] = hours_to_minutes(result.get('duration'))
        return result

    def on_request(self) -> None:
        self.set_default_value_to_settlement_run_start()
        self.parliamentarian_id.choices = [
            SelectChoice(p.id.hex, p.title)
            for p in get_attendance_parliamentarians(self.request)
        ]
        if self.request.method != 'POST':
            self.parliamentarian_id.data = [
                value
                for choice in self.parliamentarian_id.choices
                if (value := coerce_uuid(choice.value)) is not None
            ]


#: The president of a normal commission is only substituted for the file
#: study, the one of an intercantonal commission only for the meeting.
PRESIDENTIAL_SUBSTITUTE_TYPES: dict[str, str] = {
    'plenary': _('Plenary session'),
    'study': _('File study (commission)'),
    'commission': _('Commission meeting (intercantonal commission)'),
}

PRESIDENTIAL_SUBSTITUTE_COMMISSION_TYPES: dict[str, str] = {
    'study': 'normal',
    'commission': 'intercantonal',
}


class AttendencePresidentialSubstituteForm(Form, SettlementRunBoundMixin):
    """ Single booking for someone substituting the presidency, paid with
    the president rate.

    """

    request: PasRequest

    parliamentarian_id = ChosenSelectField(
        label=_('Parliamentarian'),
        validators=[InputRequired()],
        coerce=coerce_uuid,
    )

    type = RadioField(
        label=_('Type'),
        choices=[
            SelectChoice(value, label)
            for value, label in PRESIDENTIAL_SUBSTITUTE_TYPES.items()
        ],
        validators=[InputRequired()],
        default='plenary',
    )

    commission_id = ChosenSelectField(
        label=_('Commission'),
        validators=[InputRequired()],
        coerce=coerce_uuid,
        depends_on=('type', '!plenary'),
    )

    date = DateField(
        label=_('Date'),
        validators=[InputRequired()],
        default=datetime.date.today
    )

    duration = DecimalField(
        places=2,
        label=_('Duration in hours'),
        validators=[InputRequired(), NumberRange(min=0)],
    )

    def ensure_commission_type(self) -> bool:
        commission_type = PRESIDENTIAL_SUBSTITUTE_COMMISSION_TYPES.get(
            self.type.data or ''
        )
        if commission_type is None or not self.commission_id.data:
            return True

        commission = PASCommissionCollection(self.request.session).by_id(
            self.commission_id.data
        )
        if commission is None or commission.type != commission_type:
            assert isinstance(self.commission_id.errors, list)
            self.commission_id.errors.append(
                _('This booking type is not possible for this commission.')
            )
            return False
        return True

    def ensure_commission_membership(self) -> bool:
        if (
            self.type.data == 'plenary'
            or not self.commission_id.data
            or not self.parliamentarian_id.data
            or not self.date.data
        ):
            return True

        parliamentarian = PASParliamentarianCollection(
            self.request.app
        ).by_id(self.parliamentarian_id.data)
        if parliamentarian is None or self.commission_id.data not in (
            membership.commission_id
            for membership in parliamentarian.commission_memberships_on(
                self.date.data
            )
        ):
            assert isinstance(self.commission_id.errors, list)
            self.commission_id.errors.append(
                _('Parliamentarian is not in this commission.')
            )
            return False
        return True

    def ensure_no_regular_booking(self) -> bool:
        """ The substitute is paid with the president rate instead of the
        member rate, never on top of it.

        """
        if (
            not self.type.data
            or not self.parliamentarian_id.data
            or not self.date.data
        ):
            return True

        commission_id = (
            None if self.type.data == 'plenary' else self.commission_id.data
        )
        exists = self.request.session.query(
            self.request.session.query(Attendence).filter(
                Attendence.parliamentarian_id == self.parliamentarian_id.data,
                Attendence.date == self.date.data,
                Attendence.type == self.type.data,
                Attendence.commission_id == commission_id,
                Attendence.presidential_substitute.is_(False),
            ).exists()
        ).scalar()
        if exists:
            assert isinstance(self.parliamentarian_id.errors, list)
            self.parliamentarian_id.errors.append(_(
                'There is already a regular booking of this type on '
                '${date}. Please remove it first, the substitute replaces it.',
                mapping={'date': self.date.data.strftime('%d.%m.%Y')}
            ))
            return False
        return True

    def get_useful_data(self) -> dict[str, Any]:  # type:ignore[override]
        result = super().get_useful_data()
        if result.get('type') == 'plenary':
            result['commission_id'] = None
        result['duration'] = hours_to_minutes(result.get('duration'))
        result['presidential_substitute'] = True
        return result

    def process_obj(self, obj: Attendence) -> None:  # type:ignore
        super().process_obj(obj)
        self.duration.data = minutes_to_hours(obj.duration)

    def populate_obj(  # type: ignore[override]
        self,
        obj: Attendence,  # type: ignore[override]
        exclude: Collection[str] | None = None,
        include: Collection[str] | None = None
    ) -> None:
        super().populate_obj(obj, exclude, include)
        obj.duration = hours_to_minutes(obj.duration)
        obj.commission_id = obj.commission_id or None
        if obj.type == 'plenary':
            obj.commission_id = None
        obj.presidential_substitute = True

    def on_request(self) -> None:
        self.set_default_value_to_settlement_run_start()
        self.parliamentarian_id.choices = [
            SelectChoice(p.id.hex, p.title)
            for p in get_attendance_parliamentarians(self.request)
        ]
        self.commission_id.choices = [
            SelectChoice(commission.id.hex, commission.title)
            for commission in PASCommissionCollection(
                self.request.session
            ).query()
        ]
        self.commission_id.choices.insert(0, SelectChoice('', '-'))


BULK_MEETING_TYPES: dict[str, str] = {
    'commission': _('Commission meeting'),
    'shortest': _('Shortest meeting'),
}


class AttendenceAddCommissionBulkForm(Form, SettlementRunBoundMixin):
    """Bulk form for commission-based meetings (commission or shortest)."""

    date = DateField(
        label=_('Date'),
        validators=[InputRequired()],
        default=datetime.date.today
    )

    type = RadioField(
        label=_('Type'),
        choices=[
            SelectChoice(value, label)
            for value, label in BULK_MEETING_TYPES.items()
        ],
        validators=[InputRequired()],
        default='commission',
    )

    duration = DecimalField(
        places=2,
        label=_('Duration in hours'),
        validators=[InputRequired(), NumberRange(min=0)],
    )

    commission_id = ChosenSelectField(
        label=_('Commission'),
        validators=[InputRequired()],
        coerce=coerce_uuid
    )

    abschluss = BooleanField(
        label=_('Abschluss'),
        description=_('Close entire commission for settlement period'),
    )

    parliamentarian_id = MultiCheckboxField(
        label=_('Parliamentarian'),
        validators=[InputRequired()],
        coerce=coerce_uuid
    )

    def get_useful_data(self) -> dict[str, Any]:  # type:ignore[override]
        result = super().get_useful_data()
        result['duration'] = hours_to_minutes(result.get('duration'))
        return result

    def on_request(self) -> None:
        self.set_default_value_to_settlement_run_start()
        commissions = PASCommissionCollection(self.request.session).query()
        parliamentarians = get_attendance_parliamentarians(self.request)
        titles = {p.id: p.title for p in parliamentarians}

        if (
            hasattr(self.request.identity, 'role')
            and self.request.identity.role == 'commission_president'
        ):
            user = (
                self.request.session.query(User)
                .filter_by(username=self.request.identity.userid)
                .first()
            )
            if user and user.parliamentarian:  # type: ignore[attr-defined]
                today = date.today()
                led_commission_ids = {
                    membership.commission_id
                    for membership in (
                        user.parliamentarian.commission_memberships_on(  # type: ignore[attr-defined]
                            on_date=today,
                            role='president',
                        )
                    )
                }
                commissions = commissions.filter(
                    PASCommission.id.in_(led_commission_ids)
                )
                members = led_commission_members(
                    self.request, user.parliamentarian  # type: ignore[attr-defined]
                )
                parliamentarians = [
                    parliamentarian
                    for parliamentarian in parliamentarians
                    if parliamentarian.id in members
                    or parliamentarian.id == user.parliamentarian.id  # type: ignore[attr-defined]
                ]
                for member_id, memberships in members.items():
                    if member_id in titles:
                        titles[member_id] = member_title(
                            self.request, memberships
                        )
            else:
                commissions = commissions.filter(PASCommission.id.in_([]))
                parliamentarians = []

        self.commission_id.choices = [
            SelectChoice(commission.id.hex, commission.title)
            for commission in commissions
        ]
        self.parliamentarian_id.choices = [
            SelectChoice(p.id.hex, titles[p.id]) for p in parliamentarians
        ]

        self.request.warn_no_parliamentarian()  # type: ignore[attr-defined]


class AttendenceAddFileStudyBulkForm(AttendenceAddCommissionBulkForm):
    """ Bulk form for file studies. """

    def get_useful_data(self) -> dict[str, Any]:  # type:ignore[override]
        result = super().get_useful_data()
        result['type'] = 'study'
        return result

    def on_request(self) -> None:
        super().on_request()
        self.delete_field('type')


class AttendenceEditBulkForm(Form, SettlementRunBoundMixin):
    """ Edit form for bulk attendance changes. """

    date = DateField(
        label=_('Date'),
        validators=[InputRequired()],
        default=datetime.date.today
    )

    duration = DecimalField(
        places=2,
        label=_('Duration in hours'),
        validators=[InputRequired(), NumberRange(min=0)],
    )

    commission_id = ChosenSelectField(
        label=_('Commission'),
        validators=[InputRequired()],
        coerce=coerce_uuid,
        # FIXME: This only applies client-side in order to protect this
        #        from being changed, you need to exclude the field in
        #        populate_obj
        render_kw={'readonly': True}
    )

    parliamentarian_id = MultiCheckboxField(
        label=_('Parliamentarian'),
        validators=[InputRequired()],
        coerce=coerce_uuid
    )

    bulk_edit_id = HiddenField(
        label=_('Bulk edit group'),
        validators=[InputRequired()],
    )

    abschluss = BooleanField(
        label=_('Abschluss'),
        description=_('Close entire commission for settlement period'),
    )

    def get_useful_data(self) -> dict[str, Any]:  # type:ignore[override]
        result = super().get_useful_data()
        result['duration'] = hours_to_minutes(result.get('duration'))
        return result

    def on_request(self) -> None:
        self.set_default_value_to_settlement_run_start()
        self.commission_id.choices = [
            SelectChoice(commission.id.hex, commission.title)
            for commission
            in PASCommissionCollection(self.request.session).query()
        ]
        self.parliamentarian_id.choices = [
            SelectChoice(p.id.hex, p.title)
            for p in get_attendance_parliamentarians(self.request)
        ]


class AttendenceCommissionBulkEditForm(AttendenceEditBulkForm):
    """ Edit form for commission bulk attendance changes. """

    def process_obj(self, obj: Attendence) -> None:   # type: ignore[override]
        super().process_obj(obj)

        memberships = self.request.session.query(
            PASCommissionMembership).filter(
                PASCommissionMembership.commission_id == obj.commission_id
            ).all()

        eligible = {
            p.id for p in get_attendance_parliamentarians(self.request)
        }
        self.parliamentarian_id.choices = [
            SelectChoice(value, label)
            for value, label in {
                m.parliamentarian_id.hex: m.parliamentarian.title
                for m in memberships
                if m.parliamentarian_id in eligible
            }.items()
        ]

        self.duration.data = minutes_to_hours(obj.duration)
        self.abschluss.data = obj.abschluss

        attendences = AttendenceCollection(
                self.request.session).query().filter_by(
                    bulk_edit_id=obj.bulk_edit_id
                )

        assert obj.commission is not None
        self.commission_id.choices = [
            SelectChoice(obj.commission.id.hex, obj.commission.title)
        ]

        self.commission_id.data = obj.commission_id

        self.parliamentarian_id.data = [
            attendence.parliamentarian_id for attendence in attendences
        ]

    def populate_obj(self, obj: Attendence) -> None:  # type: ignore[override]
        obj.duration = hours_to_minutes(self.duration.data)
        obj.date = self.date.data  # type: ignore[assignment]
        obj.commission_id = self.commission_id.data
        obj.abschluss = self.abschluss.data


class AttendencePlenaryBulkEditForm(AttendenceEditBulkForm):
    """ Edit form for plenary bulk attendance changes. """

    def get_useful_data(self) -> dict[str, Any]:  # type:ignore[override]
        result = super().get_useful_data()
        result['type'] = 'plenary'
        return result

    def process_obj(self, obj: Attendence) -> None:   # type: ignore[override]
        super().process_obj(obj)
        self.duration.data = minutes_to_hours(obj.duration)

        attendences = AttendenceCollection(
                self.request.session).query().filter_by(
                    bulk_edit_id=obj.bulk_edit_id
                )

        self.parliamentarian_id.choices = [
            SelectChoice(p.id.hex, p.title)
            for p in get_attendance_parliamentarians(self.request)
        ]

        self.parliamentarian_id.data = [
            attendence.parliamentarian.id
            for attendence in attendences
        ]

    def on_request(self) -> None:
        super().on_request()
        self.delete_field('commission_id')
        self.delete_field('abschluss')

    def populate_obj(self, obj: Attendence) -> None:  # type: ignore[override]
        obj.duration = hours_to_minutes(self.duration.data)
        obj.date = self.date.data  # type: ignore[assignment]


class AttendenceAddCommissionForm(Form, SettlementRunBoundMixin):

    date = DateField(
        label=_('Date'),
        validators=[InputRequired()],
        default=datetime.date.today
    )

    duration = DecimalField(
        places=2,
        label=_('Duration in hours'),
        validators=[InputRequired(), NumberRange(min=0)],
    )

    type = RadioField(
        label=_('Type'),
        choices=[
            SelectChoice(key, value)
            for key, value in TYPES.items()
            if key != 'plenary'
        ],
        validators=[InputRequired()],
        default='commission'
    )

    parliamentarian_id = MultiCheckboxField(
        label=_('Parliamentarian'),
        validators=[InputRequired()],
        coerce=coerce_uuid
    )

    abschluss = BooleanField(
        label=_('Abschluss'),
        description=_('Close entire commission for settlement period'),
    )

    def get_useful_data(self) -> dict[str, Any]:  # type:ignore[override]
        result = super().get_useful_data()
        result['commission_id'] = self.model.id
        result['duration'] = hours_to_minutes(result.get('duration'))
        return result

    def on_request(self) -> None:
        self.set_default_value_to_settlement_run_start()
        self.parliamentarian_id.choices = [
            SelectChoice(
                membership.parliamentarian.id.hex,
                membership.parliamentarian.title
            )
            for membership in self.model.memberships
        ]
        if self.request.method != 'POST':
            self.parliamentarian_id.data = [
                value
                for choice in self.parliamentarian_id.choices
                if (value := coerce_uuid(choice.value)) is not None
            ]

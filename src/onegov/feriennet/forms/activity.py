from functools import cached_property
from onegov.activity.models import ACTIVITY_STATES, DAYS
from onegov.activity.utils import date_range_encode
from onegov.activity.utils import num_range_encode
from onegov.core.utils import normalize_for_url
from onegov.feriennet import _
from onegov.form import Form
from onegov.form import move_fields
from onegov.form.fields import MultiCheckboxField
from onegov.form.fields import OrderedMultiCheckboxField
from onegov.org.forms.fields import HtmlField
from onegov.user import User, UserCollection
from wtforms import SelectChoice
from wtforms.fields import TextAreaField, SelectField, StringField
from wtforms.validators import InputRequired


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.feriennet.collections import VacationActivityCollection
    from onegov.feriennet.request import FeriennetRequest


TAGS = tuple(SelectChoice(tag) for tag in (
    _('Accessible'),
    _('Adventure'),
    _('Animals'),
    _('Baking'),
    _('Cinema'),
    _('Computer'),
    _('Cooking'),
    _('Dance'),
    _('Design'),
    _('Excursion'),
    _('Farm'),
    _('Game'),
    _('Handicraft'),
    _('Health'),
    _('Media'),
    _('Museums'),
    _('Music'),
    _('Nature'),
    _('Professions'),
    _('Science'),
    _('Security'),
    _('Sightseeing'),
    _('Sport'),
    _('Styling'),
    _('Theater'),
    _('Trade'),
    _('Camp'),
    _('Camp in House'),
    _('Tent Camp'),
    _('Family Camp'),
    _('Trecking Camp'),
    _('Water'),
    _('Continuing Education'),
    _('Healthy Snacks'),
    _('Just for Boys'),
    _('Just for Girls'),
))
# When adding new tags for WWF, adapt exports/base.py::141


class VacationActivityForm(Form):

    request: FeriennetRequest

    title = StringField(
        label=_('Title'),
        description=_('The title of the activity'),
        validators=[InputRequired()])

    lead = TextAreaField(
        label=_('Lead'),
        description=_('Describes briefly what this activity is about'),
        validators=[InputRequired()],
        render_kw={'rows': 4})

    text = HtmlField(
        label=_('Text'))

    tags = OrderedMultiCheckboxField(
        label=_('Tags'),
        choices=TAGS)

    username = SelectField(
        label=_('Organiser'),
        validators=[InputRequired()],
        fieldset=_('Administration'),
        default='0xdeadbeef')

    location = TextAreaField(
        label=_('Location'),
        fieldset=_('Map'),
        render_kw={'rows': 4}
    )

    @property
    def username_choices(self) -> list[SelectChoice]:
        assert self.request.is_admin  # safety net

        users = (
            UserCollection(self.request.session)
            .by_roles('admin', 'editor')
            .with_entities(User.username, User.title)
        )

        def by_title(choice: SelectChoice) -> str:
            return normalize_for_url(choice.label)

        return sorted((
            SelectChoice(username, title) for username, title in users
        ), key=by_title)

    def set_username_default(self, value: str) -> None:
        # we can't set self.username.default here, as that has already been
        # done by wtforms - but we can see if the default has been used
        if self.username.data == '0xdeadbeef':
            self.username.data = value

    def for_admins(self) -> None:
        assert self.request.current_username is not None
        self.set_username_default(self.request.current_username)
        self.username.choices = self.username_choices

    def for_non_admins(self) -> None:
        self.delete_field('username')

    def on_request(self) -> None:
        if self.request.is_admin:
            self.for_admins()
        else:
            self.for_non_admins()


ACTIVITY_STATE_TRANSLATIONS = {
    'preview': _('Preview'),
    'proposed': _('Proposed'),
    'accepted': _('Published'),  # users like the term 'Published' better
    'archived': _('Archived')
}

WEEKDAYS = (
    _('Mo'),
    _('Tu'),
    _('We'),
    _('Th'),
    _('Fr'),
    _('Sa'),
    _('Su')
)

PRICE_RANGES = (
    (_('Free of Charge'), (0, 0)),
    (_('Up to 25 CHF'), (0, 25)),
    (_('Up to 50 CHF'), (1, 50)),
    (_('Up to 100 CHF'), (1, 100)),
    (_('More than 100 CHF'), (101, 100000)),
)


def timeline_filter_choices(
    form: ActivityFilterFormMixin,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    choices = [
        SelectChoice('past', _('Elapsed')),
        SelectChoice('now', _('Now')),
        SelectChoice('future', _('Scheduled')),
    ]
    if form.request.is_organiser:
        choices.insert(0, SelectChoice('undated', _('Without')))
    return choices


def tag_filter_choices(
    form: ActivityFilterFormMixin,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    return sorted((
        SelectChoice(tag, form.request.translate(_(tag)))
        for tag in form.model.used_tags
    ), key=lambda choice: choice.label)


def age_filter_choices(
    form: ActivityFilterFormMixin,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    ages = form.model.available_ages()
    if not ages:
        return []

    choices = []
    for age in range(*ages):
        if age < 16:
            choices.append(SelectChoice(
                num_range_encode((age, age)),
                str(age)
            ))
        else:
            choices.append(SelectChoice(
                num_range_encode((16, 99)),
                '16+'
            ))
            break
    return choices


def week_filter_choices(
    form: ActivityFilterFormMixin,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    active_period = form.request.app.active_period
    if not active_period:
        return []

    return [
        SelectChoice(
            date_range_encode(daterange),
            '{} - {}'.format(
                daterange[0].strftime('%d.%m.%Y'),
                daterange[1].strftime('%d.%m.%Y')
            )
        )
        for daterange in form.model.available_weeks(active_period)
    ]


def municipality_filter_choices(
    form: ActivityFilterFormMixin,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    return [
        SelectChoice(municipality)
        for municipality in sorted(
            form.model.used_municipalities,
            key=normalize_for_url
        )
    ]


def period_filter_choices(
    form: ActivityFilterFormMixin,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    return sorted((
        SelectChoice(period.id.hex, period.title)
        for period in form.request.app.periods
        if period
    ), key=lambda choice: choice.label)


def owner_filter_choices(
    form: ActivityFilterFormMixin,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    username = form.request.current_username
    if username is None:
        return []
    return [SelectChoice(username, _('Own'))]


class ActivityFilterFormMixin(Form):
    """ The filters and behavior shared by all GET-based activity filter
    forms.

    The field names match the keys of
    :class:`onegov.activity.collections.ActivityFilter`, which are accepted
    as plain GET parameters by the path of the activity collection.

    """

    model: VacationActivityCollection
    request: FeriennetRequest

    tags = MultiCheckboxField(
        label=_('Tags'),
        choices=tag_filter_choices
    )

    durations = MultiCheckboxField(
        label=_('Duration'),
        choices=(
            SelectChoice(str(int(DAYS.half)), _('Half day')),
            SelectChoice(str(int(DAYS.full)), _('Full day')),
            SelectChoice(str(int(DAYS.many)), _('Multiple days')),
        ),
        coerce=int
    )

    dateranges = MultiCheckboxField(
        label=_('Weeks'),
        choices=week_filter_choices
    )

    weekdays = MultiCheckboxField(
        label=_('Weekdays'),
        choices=[
            SelectChoice(str(weekday), label)
            for weekday, label in enumerate(WEEKDAYS)
        ],
        coerce=int
    )

    municipalities = MultiCheckboxField(
        label=_('Municipalities'),
        choices=municipality_filter_choices
    )

    @cached_property
    def filtered(self) -> bool:
        return any(field.data for field in self)

    @cached_property
    def requires_multi_expand(self) -> bool:
        return sum(1 for field in self if field.data) > 1

    def on_request(self) -> None:
        for field in tuple(self):
            if not field.choices:  # type: ignore[attr-defined]
                self.delete_field(field.name)


class VacationActivityFilterForm(ActivityFilterFormMixin):
    """ The filter form shown on the activity collection. """

    timelines = MultiCheckboxField(
        label=_('Occasion'),
        choices=timeline_filter_choices
    )

    age_ranges = MultiCheckboxField(
        label=_('Age'),
        choices=age_filter_choices
    )

    price_ranges = MultiCheckboxField(
        label=_('Price'),
        choices=[
            SelectChoice(num_range_encode(price_range), label)
            for label, price_range in PRICE_RANGES
        ]
    )

    available = MultiCheckboxField(
        label=_('Free Spots'),
        choices=(
            SelectChoice('none', _('None')),
            SelectChoice('few', _('Few')),
            SelectChoice('many', _('Many')),
        )
    )

    period_ids = MultiCheckboxField(
        label=_('Periods'),
        choices=period_filter_choices
    )

    owners = MultiCheckboxField(
        label=_('Advanced'),
        choices=owner_filter_choices
    )

    states = MultiCheckboxField(
        label=_('State'),
        choices=[
            SelectChoice(state, ACTIVITY_STATE_TRANSLATIONS[state])
            for state in ACTIVITY_STATES
        ]
    )

    def on_request(self) -> None:
        if not self.request.is_organiser:
            self.delete_field('period_ids')
            self.delete_field('owners')
            self.delete_field('states')

        super().on_request()


if not TYPE_CHECKING:
    # move the additional fields into their intended place
    VacationActivityFilterForm = move_fields(
        VacationActivityFilterForm,
        ('timelines',),
        before='tags'
    )
    VacationActivityFilterForm = move_fields(
        VacationActivityFilterForm,
        ('age_ranges', 'price_ranges'),
        after='durations'
    )
    VacationActivityFilterForm = move_fields(
        VacationActivityFilterForm,
        ('available',),
        after='weekdays'
    )


class VolunteerActivityFilterForm(ActivityFilterFormMixin):
    """ The filter form shown to prospective volunteers. """

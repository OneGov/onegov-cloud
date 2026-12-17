from datetime import date
from functools import cached_property
from itertools import zip_longest
from markupsafe import Markup
from onegov.core.templates import render_macro
from onegov.form import Form
from onegov.form.fields import ChosenSelectMultipleField
from onegov.form.fields import HtmlField
from onegov.form.fields import MultiCheckboxField
from onegov.form.fields import TranslatedSelectField
from onegov.form.utils import coerce_uuid
from onegov.org import _
from onegov.org.models import PoliticalBusiness
from onegov.org.models import PoliticalBusinessCollection
from onegov.org.models import PoliticalBusinessParticipation
from onegov.org.models import PoliticalBusinessParticipationCollection
from onegov.org.models import RISParliamentarian
from onegov.org.models import RISParliamentaryGroup
from onegov.org.models.political_business import (
    POLITICAL_BUSINESS_TYPE,
    POLITICAL_BUSINESS_STATUS
)
from sqlalchemy import func
from wtforms.fields import DateField
from wtforms.fields import FormField
from wtforms.fields import FieldList
from wtforms.fields import SelectChoice
from wtforms.fields import StringField
from wtforms.fields import SelectField
from wtforms.utils import unset_value
from wtforms.validators import InputRequired
from wtforms.validators import Optional


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Collection
    from collections.abc import Sequence
    from wtforms.fields.core import _Filter
    from onegov.org.request import OrgRequest
    from wtforms.meta import _MultiDictLikeWithGetlist


class ParticipantForm(Form):
    parliamentarian_id = SelectField(
        label='',
        choices=(),
        coerce=coerce_uuid,
        render_kw={
            'class_': 'participant-select',
            'data-placeholder': _('Select additional participant'),
            'data-no_results_text': _('No results match'),
        }
    )
    participant_type = SelectField(
        label=_('Role'),
        depends_on=('parliamentarian_id', '!'),
        render_kw={'class_': 'indent-form-field'},
        choices=[
            SelectChoice(''),
            SelectChoice('First signatory', _('First signatory')),
            SelectChoice('Co-signatory', _('Co-signatory')),
        ]
    )


if TYPE_CHECKING:
    FieldBase = FieldList[FormField[ParticipantForm]]
else:
    FieldBase = FieldList


def participant_widget(field: FieldBase, **kwargs: Any) -> Markup:
    field.meta.request.include('participant-select')
    return Markup('<br>').join(
        Markup('<div id="{}">{}</div>').format(f.id, f())
        for f in field
    )


class BusinessParticipationField(FieldBase):

    def process(
        self,
        formdata: _MultiDictLikeWithGetlist | None,
        data: Any = unset_value,
        extra_filters: Sequence[_Filter] | None = None
    ) -> None:

        # FIXME: I'm not quite sure why we need to do this
        #        but it looks like the last_index gets updated
        #        to 0 by something, so we start counting at 1
        #        instead of 0, which breaks the field
        self.last_index = -1
        super().process(formdata, data, extra_filters)

        # always have an empty extra entry
        if (
            formdata is None
            and self[-1].form.parliamentarian_id.data is not None
        ):
            self.append_entry()

    def populate_obj(self, obj: PoliticalBusiness, name: str) -> None:  # type: ignore[override]
        assert name == 'participants'
        collection = PoliticalBusinessParticipationCollection(
            self.meta.request.session
        )
        participants = obj.participants
        output: list[PoliticalBusinessParticipation] = []
        for field, participant in zip_longest(self.entries, participants):
            if field is None:
                # this generally shouldn't happen, but we should
                # guard against it anyways, since it can happen
                # if people manually call pop_entry()
                break

            participant_id = field.form.parliamentarian_id.data
            participant_type = field.form.participant_type.data
            if not participant_id:
                if participant is not None:
                    collection.delete(participant)
                continue
            elif participant is None:
                participant = collection.add(
                    political_business_id=obj.id,
                    parliamentarian_id=participant_id,
                    participant_type=participant_type
                )
            elif str(participant.id) != participant_id:
                collection.delete(participant)
                participant = collection.add(
                    political_business_id=obj.id,
                    parliamentarian_id=participant_id,
                    participant_type=participant_type
                )
            else:
                participant.participant_type = participant_type

            output.append(participant)

        setattr(obj, name, output)


class PoliticalBusinessForm(Form):
    title = StringField(
        label=_('Title'),
        validators=[InputRequired()],
    )

    number = StringField(
        label=_('Number'),
        validators=[Optional()],
    )

    political_business_type = TranslatedSelectField(
        label=_('Type'),
        choices=[SelectChoice('', '-'), *(
            SelectChoice(value, label)
            for value, label in POLITICAL_BUSINESS_TYPE.items()
        )],
        validators=[InputRequired()],
        choices_sorted=True,
    )

    status = TranslatedSelectField(
        label=_('Business Status'),
        choices=[SelectChoice('', '-'), *(
            SelectChoice(value, label)
            for value, label in POLITICAL_BUSINESS_STATUS.items()
        )],
        validators=[InputRequired()],
        choices_sorted=True,
        default='-',
    )

    entry_date = DateField(
        label=_('Submission/publication date'),
        validators=[InputRequired()],
        default=date.today,
    )

    brief_minutes = HtmlField(
        label=_('Brief minutes'),
        validators=[Optional()],
        description='Schriftlich beantwortet am ...',
    )

    parliamentary_groups = ChosenSelectMultipleField(
        label=_('Parliamentary Group(s)'),
        validators=[Optional()],
        choices=lambda form, field: [
            SelectChoice(group.id.hex, group.name)
            for group in form.request.session.query(RISParliamentaryGroup)
            .filter(RISParliamentaryGroup.end == None)
            .order_by(RISParliamentaryGroup.name)
        ] or [SelectChoice('', _('No active parliamentary groups'))],
        coerce=coerce_uuid
    )

    participants = BusinessParticipationField(
        FormField(
            ParticipantForm,
            widget=lambda field, **kw: Markup('').join(
                Markup('<div><label>{}</label></div>').format(render_macro(
                    field.meta.request.template_loader.macros['field'],
                    field.meta.request,
                    {
                        'field': f,
                        # FIXME: only used for rendering descriptions
                        #        we should probably move this logic
                        #        into a template macro or a method on
                        #        CoreRequest, this doesn't really need
                        #        to be part of Form, we could also move
                        #        it to the form meta and access it
                        #        through the field instead
                        'form': field.meta.request.get_form(
                            Form, csrf_support=False
                        )
                    }
                )) for f in field
            )
        ),
        label=_('Participations'),
        fieldset=_('Participations'),
        # we always have at least one empty entry
        min_entries=1,
        widget=participant_widget,
    )

    def on_request(self) -> None:
        selectable_participants = (
            self.request.session.query(RISParliamentarian)
            .filter(RISParliamentarian.active)
            .order_by(
                RISParliamentarian.last_name,
                RISParliamentarian.first_name
            )
        )
        if selectable_participants:
            selected = {
                participant.parliamentarian_id: participant.participant_type
                for participant in self.model.participants
            } if isinstance(self.model, PoliticalBusiness) else {}
            choices = [
                SelectChoice(
                    participant.id.hex,
                    participant.title,
                    {'data-role': selected.get(participant.id) or ''}
                )
                for participant in selectable_participants
            ]
            choices.insert(0, SelectChoice(''))

            # NOTE: Ensures translations work in FormField
            for field in self.participants:
                field.form.meta = self.meta

                field.form.parliamentarian_id.meta = self.meta
                field.form.parliamentarian_id.choices = choices
                render_kw = field.form.parliamentarian_id.render_kw
                assert isinstance(render_kw, dict)
                render_kw['data-placeholder'] = self.request.translate(
                    render_kw['data-placeholder'])
                render_kw['data-no_results_text'] = self.request.translate(
                    render_kw['data-no_results_text'])

                field.form.participant_type.meta = self.meta
                for choice in field.form.participant_type.choices:
                    if choice.label:
                        choice.label = self.request.translate(choice.label)
        else:
            self.delete_field('participants')

    def process_obj(self, obj: PoliticalBusiness) -> None:  # type:ignore[override]
        super().process_obj(obj)

        # only populate from model when the form did not receive formdata
        if self.parliamentary_groups.raw_data is None:
            self.parliamentary_groups.data = [
                group.id for group in obj.parliamentary_groups
            ]

    def populate_obj(  # type: ignore[override]
        self,
        obj: PoliticalBusiness,  # type: ignore[override]
        exclude: Collection[str] | None = None,
        include: Collection[str] | None = None
    ) -> None:
        super().populate_obj(
            obj,
            exclude={
                'parliamentary_groups',
                *(exclude or ())
            },
            include=include
        )

        # convert multi-select ids into model instances
        data = self.parliamentary_groups.data or []
        if data and data != [None]:
            obj.parliamentary_groups = (
                self.request.session.query(RISParliamentaryGroup)
                .filter(RISParliamentaryGroup.id.in_(data))
                .all()
            )
        else:
            obj.parliamentary_groups = []


def count_political_businesses_by_type(
    request: OrgRequest
) -> dict[str, int]:
    query = PoliticalBusinessCollection(request).query().order_by(None)
    counts = query.with_entities(
        PoliticalBusiness.political_business_type,
        func.count(PoliticalBusiness.id).label('count'),
    ).group_by(PoliticalBusiness.political_business_type)

    return dict(counts)


def count_political_businesses_by_status(
    request: OrgRequest
) -> dict[str | None, int]:
    query = PoliticalBusinessCollection(request).query().order_by(None)
    counts = query.with_entities(
        PoliticalBusiness.status,
        func.count(PoliticalBusiness.id).label('count'),
    ).group_by(PoliticalBusiness.status)

    return dict(counts)


def count_political_businesses_by_year(
    request: OrgRequest
) -> dict[str, int]:
    query = PoliticalBusinessCollection(request).query().order_by(None)
    result = (
        query.with_entities(
            func.extract('year', PoliticalBusiness.entry_date).label('year'),
            func.count(PoliticalBusiness.id).label('count'),
        )
        .group_by(func.extract('year', PoliticalBusiness.entry_date))
        .all()
    )

    # convert decimal to string
    return {
        str(int(year)): count for year, count in result
    }


def types_filter_choices(
    form: PoliticalBusinessFilterForm,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    request = form.request
    counts = count_political_businesses_by_type(request)
    return sorted((
        SelectChoice(type_, f'{request.translate(text)} ({count})')
        for type_, text in POLITICAL_BUSINESS_TYPE.items()
        if (count := counts.get(type_, 0))
    ), key=lambda choice: choice.label.lower())


def status_filter_choices(
    form: PoliticalBusinessFilterForm,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    request = form.request
    counts = count_political_businesses_by_status(request)
    return sorted((
        SelectChoice(status, f'{request.translate(text)} ({count})')
        for status, text in POLITICAL_BUSINESS_STATUS.items()
        if (count := counts.get(status, 0))
    ), key=lambda choice: choice.label.lower())


def years_filter_choices(
    form: PoliticalBusinessFilterForm,
    field: MultiCheckboxField
) -> list[SelectChoice]:
    counts = count_political_businesses_by_year(form.request)
    return [
        SelectChoice(str(year), f'{year} ({count})')
        for year in form.model.years_for_entries()
        if (count := counts.get(str(year), 0))
    ]


class PoliticalBusinessFilterForm(Form):

    model: PoliticalBusinessCollection
    request: OrgRequest

    types = MultiCheckboxField(
        label=_('Business Type'),
        choices=types_filter_choices
    )

    status = MultiCheckboxField(
        label=_('Status'),
        choices=status_filter_choices
    )

    years = MultiCheckboxField(
        label=_('Year'),
        choices=years_filter_choices,
        coerce=int
    )

    @cached_property
    def requires_multi_expand(self) -> bool:
        return sum(1 for field in self if field.data) > 1

    def on_request(self) -> None:
        if not self.types.choices:
            self.delete_field('types')

        if not self.status.choices:
            self.delete_field('status')

        if not self.years.choices:
            self.delete_field('years')

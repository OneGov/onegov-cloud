from datetime import date
from onegov.election_day import _
from onegov.form import Form
from onegov.form.fields import MultiCheckboxField
from wtforms.fields import DateField
from wtforms.fields import SelectChoice
from wtforms.fields import StringField


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Sequence
    from onegov.election_day.collections import (
        SearchableArchivedResultCollection)
    from onegov.election_day.request import ElectionDayRequest


class ArchiveSearchForm(Form):

    request: ElectionDayRequest

    term = StringField(
        label=_('Term'),
        description=_(
            'Searches short and full titles. '
            'Add an asterisk at the end of a word to find more results, '
            'e.g. Nationalrat*.'
        ),
    )

    from_date = DateField(label=_('From date'))
    to_date = DateField(label=_('To date'))
    domains = MultiCheckboxField(label=_('Domain'), choices=[])

    def on_request(self) -> None:
        # Removes csrf token from query params, it's public page
        if hasattr(self, 'csrf_token'):
            self.delete_field('csrf_token')

    def select_all(self, name: str) -> None:
        field = self[name]
        assert hasattr(field, 'choices')
        if not field.data:
            choices: Sequence[SelectChoice] = field.choices
            field.data = [choice.value for choice in choices]

    @property
    def active_filter_count(self) -> int:
        """Count restrictions hidden by the mobile filter toggle."""
        date_range = self.from_date.data is not None or (
            self.to_date.data is not None and self.to_date.data != date.today()
        )
        return int(date_range) + sum(
            0 < len(field.data or ()) < len(field.choices)
            for field in self if isinstance(field, MultiCheckboxField)
        )

    def apply_model(self, model: SearchableArchivedResultCollection) -> None:
        self.term.data = model.term
        self.from_date.data = model.from_date
        self.to_date.data = model.to_date
        self.domains.data = model.domains

        self.select_all('domains')


class ArchiveSearchFormVote(ArchiveSearchForm):

    answers = MultiCheckboxField(
        label=_('Voting result'),
        choices=(
            SelectChoice('accepted', _('Accepted')),
            SelectChoice('rejected', _('Rejected')),
            SelectChoice('counter_proposal', _('Counter Proposal'))
        )
    )

    def on_request(self) -> None:
        super().on_request()
        principal = self.request.app.principal
        self.domains.choices = [
            SelectChoice(value, label)
            for value, label in principal.domains_vote.items()
        ]

    def apply_model(self, model: SearchableArchivedResultCollection) -> None:
        super().apply_model(model)
        self.answers.data = model.answers
        self.select_all('answers')


class ArchiveSearchFormElection(ArchiveSearchForm):

    def on_request(self) -> None:
        super().on_request()
        domains = self.request.app.principal.domains_election

        choices = [
            SelectChoice('federation', _('Federal')),
            SelectChoice('canton', _('Cantonal')),
        ]
        if 'region' in domains or 'region' in domains or 'none' in domains:
            choices.append(SelectChoice('region', _('Regional')))
        if 'municipality' in domains:
            choices.append(SelectChoice('municipality', _('Communal')))
        self.domains.choices = choices

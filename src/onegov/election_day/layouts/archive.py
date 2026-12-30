from datetime import date
from functools import cached_property
from markupsafe import Markup
from onegov.election_day import _
from onegov.election_day.collections import SearchableArchivedResultCollection
from onegov.election_day.layouts import DefaultLayout


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Collection
    from onegov.election_day.models import ArchivedResult
    from onegov.election_day.request import ElectionDayRequest
    from uuid import UUID


class ArchiveLayout(DefaultLayout):

    model: SearchableArchivedResultCollection

    def __init__(
        self,
        model: SearchableArchivedResultCollection,
        request: ElectionDayRequest
    ) -> None:
        super().__init__(model, request)

    @cached_property
    def menu(self) -> list[tuple[str, str, bool]]:
        current = self.model.item_type
        return [
            (_('Votes'), self._tab_link('vote'), current == 'vote'),
            (_('Elections'), self._tab_link('election'), current == 'election')
        ]

    @cached_property
    def tab_menu_title(self) -> str:
        return _('Votes') if self.model.item_type == 'vote' else _('Elections')

    @staticmethod
    def mark_matches(parts: list[str]) -> Markup:
        return Markup('').join(
            Markup('<mark>{}</mark>').format(part) if index % 2 else part
            for index, part in enumerate(parts)
        )

    def search_titles(
        self, results: Collection[ArchivedResult]
    ) -> tuple[dict[UUID, str], dict[UUID, Markup]]:
        """Only show a second line when the long title explains the hit."""
        if not self.model.term or self.model.term == '*':
            return self.model.missing_titles(results, self.request), {}

        full_titles = {item.id: item.title or '' for item in results}
        titles = self.model.missing_titles(
            results, self.request, full_titles=full_titles
        )
        display = {
            item.id: titles.get(item.id) or (
                item.short_title if self.use_short_title(item) else item.title
            ) or ''
            for item in results
        }
        matches = self.model.highlight_titles(
            [*display.values(), *full_titles.values()]
        )
        additional = {}
        for key, title in display.items():
            if title in matches:
                titles[key] = self.mark_matches(matches[title])
            elif full_titles[key] in matches:
                additional[key] = self.mark_matches(matches[full_titles[key]])
        return titles, additional

    def _tab_link(self, item_type: str) -> str:
        filters: dict[str, object] = {}
        if self.model.term:
            filters['term'] = self.model.term
        if self.model.from_date:
            filters['from_date'] = self.model.from_date
        if self.model.to_date != date.today():
            filters['to_date'] = self.model.to_date

        domains = self.model.domains
        if domains and item_type != self.model.item_type:
            # Votes have no regional option. All checked means unrestricted,
            # including regional elections when switching from votes.
            common = self.principal.domains_vote.keys()
            domains = [domain for domain in domains if domain in common]
            if set(domains) == common:
                domains = []
        if domains:
            filters['domains'] = domains

        return self.link_for(item_type, **filters)

    def link_for(self, item_type: str, **filters: object) -> str:
        return self.request.class_link(
            SearchableArchivedResultCollection,
            variables={'item_type': item_type, **filters}
        )

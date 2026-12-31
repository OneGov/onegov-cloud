from __future__ import annotations

from markupsafe import escape, Markup
from onegov.core.security import Public
from onegov.core.utils import normalize_for_url
from onegov.event import OccurrenceCollection
from onegov.org.views.occurrence import view_occurrences
from onegov.town6 import _
from onegov.town6.layout import OccurrencesLayout
from onegov.town_bs import TownBsApp
from onegov.town_bs.filters import (
    filter_results_label, FilterGroup, FilterOption)


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.event.collections.occurrences import DateRange
    from onegov.town6.request import TownRequest


def uses_keyword_filters(request: TownRequest) -> bool:
    org = request.app.org
    return (
        org.event_filter_type in ('filters', 'tags_and_filters')
        and bool(org.event_filter_configuration.get('keywords', None))
    )


def prepare_keyword_filters(
    self: OccurrenceCollection,
    request: TownRequest
) -> None:
    """ The keyword filters only apply once the configuration is set. """
    if uses_keyword_filters(request):
        self.set_event_filter_configuration(
            request.app.org.event_filter_configuration)
        self.set_event_filter_fields(request.app.org.event_filter_fields)


def occurrence_filter_groups(
    self: OccurrenceCollection,
    request: TownRequest
) -> list[FilterGroup]:

    org = request.app.org
    groups = []

    if uses_keyword_filters(request):
        keyword_counts = self.keyword_counts()
        radio_fields = {
            f.id for f in org.event_filter_fields if f.type == 'radio'}

        for keyword, title, values in self.available_filters():
            selected = self.filter_keywords.getall(keyword)
            counts = keyword_counts.get(keyword, {})
            options = [
                FilterOption(
                    label=value,
                    value=f'{keyword}:{value}',
                    active=value in selected,
                    count=counts.get(value, 0)
                )
                for value in values
                if counts.get(value, 0) or value in selected
            ]
            if options:
                groups.append(FilterGroup(
                    title=title,
                    name=keyword,
                    options=options,
                    multiple=keyword not in radio_fields,
                    keyword_param='filter_keywords'
                ))

    if org.event_filter_type in ('tags', 'tags_and_filters'):
        custom_tags = bool(request.app.custom_event_tags)
        options = [
            FilterOption(
                label=tag if custom_tags else request.translate(_(tag)),
                value=tag,
                active=tag in self.tags,
                count=self.tag_counts[tag]
            )
            for tag in self.used_tags
            if self.tag_counts[tag] or tag in self.tags
        ]
        if options:
            groups.append(FilterGroup(
                title=_('Tag'),
                name='tags',
                options=sorted(options, key=lambda o: str(o.label))
            ))

    locations = sorted(org.event_locations, key=normalize_for_url)
    if locations:
        groups.append(FilterGroup(
            title=_('Location'),
            name='locations',
            options=[
                FilterOption(
                    label=location,
                    value=location,
                    active=location in self.locations
                ) for location in locations
            ]
        ))

    return groups


def occurrence_date_filter_group(self: OccurrenceCollection) -> FilterGroup:
    range_labels: tuple[tuple[DateRange, str], ...] = (
        ('today', _('Today')),
        ('tomorrow', _('Tomorrow')),
        ('weekend', _('This weekend')),
        ('week', _('This week')),
        ('month', _('This month')),
        ('past', _('Past events')),
    )
    return FilterGroup(
        title=_('Date'),
        name='range',
        multiple=False,
        # the date inputs are part of this group
        expanded=bool(not self.range and (self.start or self.end)),
        options=[
            FilterOption(label=label, value=range, active=range == self.range)
            for range, label in range_labels
        ]
    )


@TownBsApp.html(
    model=OccurrenceCollection,
    template='occurrences.pt',
    permission=Public
)
def town_bs_view_occurrences(
    self: OccurrenceCollection,
    request: TownRequest
) -> RenderData:

    data = view_occurrences(self, request, OccurrencesLayout(self, request))

    # the keyword filter configuration is already set by `view_occurrences`
    data['filter_groups'] = occurrence_filter_groups(self, request)
    data['date_filter_group'] = occurrence_date_filter_group(self)
    data['result_label'] = filter_results_label(request, self.subset_count)
    data['count_url'] = request.link(self, name='filter-count').split('?')[0]
    data['search_enabled'] = getattr(request.app, 'fts_search_enabled', False)

    # the date inputs are only relevant if no predefined range is selected
    if self.range:
        data['start'] = data['end'] = ''

    return data


@TownBsApp.html(
    model=OccurrenceCollection,
    name='filter-count',
    permission=Public
)
def town_bs_view_occurrences_filter_count(
    self: OccurrenceCollection,
    request: TownRequest
) -> Markup:
    """ Returns the label of the filter submit button with the number of
    results for the given filters. Requested by htmx while the filters
    are being changed. """

    prepare_keyword_filters(self, request)
    return escape(filter_results_label(request, self.subset_count))

from __future__ import annotations

from onegov.core.security import Public
from onegov.org.models import NewsCollection
from onegov.org.views.page import view_news_collection
from onegov.town6 import _
from onegov.town6.layout import NewsLayout
from onegov.town_bs import TownBsApp
from onegov.town_bs.filters import FilterGroup, FilterOption


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.town6.request import TownRequest
    from webob import Response


def news_filter_groups(self: NewsCollection) -> list[FilterGroup]:
    groups = []

    if self.all_tags:
        groups.append(FilterGroup(
            title=_('Hashtags'),
            name='filter_tags',
            options=[
                FilterOption(
                    label=f'#{tag}',
                    value=tag,
                    active=tag in self.filter_tags
                )
                for tag in self.all_tags
            ]
        ))

    # only show years if there is more than one year
    if len(self.all_years) > 1:
        groups.append(FilterGroup(
            title=_('Years'),
            name='filter_years',
            options=[
                FilterOption(
                    label=str(year),
                    value=str(year),
                    active=year in self.filter_years
                )
                for year in self.all_years
            ]
        ))

    return groups


@TownBsApp.html(model=NewsCollection, template='news.pt', permission=Public)
def town_bs_view_news_collection(
    self: NewsCollection,
    request: TownRequest
) -> RenderData | Response:

    data = view_news_collection(
        self, request, NewsLayout(self.root, request))

    # RSS feed
    if not isinstance(data, dict):
        return data

    data['filter_groups'] = news_filter_groups(self)
    # the news are on an absorbing path, so there is no htmx count view
    # to update a "Show n results" label while the filters are changed
    data['result_label'] = request.translate(_('Apply Filters'))
    return data

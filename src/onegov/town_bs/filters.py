""" Data structures for the checkbox filters in the filter offcanvas.

The filters are rendered as a plain GET form (see the ``filter_form`` and
``filter_group`` macros), so no link is generated for each option. This
avoids crawl traps and allows selecting multiple options at once.

"""
from __future__ import annotations

from dataclasses import dataclass, field
from onegov.town6 import _


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from markupsafe import Markup
    from onegov.core.i18n.translation_string import TranslationString
    from onegov.town6.request import TownRequest


def filter_results_label(request: TownRequest, count: int) -> str:
    """ The label of the filter submit button. Rendered initially and by the
    htmx count views while the filters are being changed. """
    if count == 1:
        label = _('Show ${count} result', mapping={'count': count})
    else:
        label = _('Show ${count} results', mapping={'count': count})
    return request.translate(label)


@dataclass
class FilterOption:
    label: str | TranslationString | Markup
    value: str
    active: bool = False
    count: int | None = None


@dataclass
class FilterGroup:
    """ A collapsible group of filter options.

    :param name:
        The query parameter the checked options are submitted as.

    :param multiple:
        If False, at most one option can be checked at a time (unchecking
        all options is allowed).

    :param expanded:
        Show the options initially. Groups with a checked option are always
        expanded.

    :param keyword_param:
        Set this for keyword filters (e.g. ``filter_keywords`` for events or
        ``keywords`` for directories). Those are submitted as a single
        parameter encoded with :func:`onegov.org.converters.keywords_encode`.
        The option values then need to be in the form ``keyword:value``.
        The encoding is done by ``filter_form.js``.

    """

    title: str | TranslationString
    name: str
    options: list[FilterOption] = field(default_factory=list)
    multiple: bool = True
    expanded: bool = False
    keyword_param: str | None = None

    @property
    def id(self) -> str:
        return f'filter-group-{self.keyword_param or "param"}-{self.name}'

    @property
    def active(self) -> bool:
        return any(option.active for option in self.options)

    def input_name(self) -> str | None:
        # keyword options are collected by javascript into a hidden input
        return None if self.keyword_param else self.name

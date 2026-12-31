from babel import Locale
from datetime import date
from functools import cached_property
from itertools import groupby
from onegov.core.i18n import SiteLocale
from onegov.core.layout import ChameleonLayout
from onegov.core.static import StaticFile
from onegov.election_day import _
from onegov.election_day.collections import (
    AllMunicipalArchivedResultCollection,
    ArchivedResultCollection,
    MunicipalArchivedResultCollection,
    MunicipalityArchivedResultCollection
)
from onegov.election_day.collections import SearchableArchivedResultCollection
from onegov.election_day.collections import VoteCollection
from onegov.election_day.models import Principal
from onegov.user import Auth
from sedate import utcnow


from typing import Any
from typing import NamedTuple
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Iterator
    from datetime import datetime
    from onegov.election_day.app import ElectionDayApp
    from onegov.election_day.models import ArchivedResult
    from onegov.election_day.models import Canton
    from onegov.election_day.models import Election
    from onegov.election_day.models import ElectionCompound
    from onegov.election_day.models import ElectionCompoundPart
    from onegov.election_day.models import Municipality
    from onegov.election_day.models import Vote
    from onegov.election_day.request import ElectionDayRequest
    from typing import Protocol

    class HasName(Protocol):
        @property
        def name(self) -> str: ...


class VoteGroupSummary(NamedTuple):
    intermediate: bool
    progress: tuple[int, int] | None
    updated: datetime | None


class DefaultLayout(ChameleonLayout):

    day_long_format = 'skeleton:MMMMd'
    date_long_format = 'long'
    datetime_long_format = 'medium'

    docs_base_url = ('https://github.com/OneGov/onegov-cloud/blob/master/src'
                     '/onegov/election_day/static/docs/api')

    app: ElectionDayApp
    request: ElectionDayRequest

    def __init__(self, model: Any, request: ElectionDayRequest) -> None:
        super().__init__(model, request)

        self.request.include('bootstrap')
        self.request.include('common')
        self.request.include('chosen')
        self.request.include('custom')

        if 'headerless' in request.params:
            request.browser_session['headerless'] = True
        if 'headerful' in request.params:
            if request.browser_session.has('headerless'):
                del request.browser_session['headerless']

    def title(self) -> str:
        return ''

    def use_short_title(
        self,
        item: (
            Election | ElectionCompound | ElectionCompoundPart
            | Vote | ArchivedResult
        )
    ) -> bool:
        """Prefer a title in the reader's language before falling back."""
        locale = self.request.locale or ''
        return bool(
            (item.short_title or '').strip()
            and (
                (item.short_title_translations or {}).get(locale)
                or not item.title_translations.get(locale)
            )
        )

    @property
    def is_root(self) -> bool:
        return isinstance(self.model, Principal)

    @staticmethod
    def vote_group_summary(votes: list[ArchivedResult]) -> VoteGroupSummary:
        """Find shared vote metadata at the precision shown on the cards."""
        if not votes or not all(vote.has_results for vote in votes):
            return VoteGroupSummary(False, None, None)

        progress = {
            vote.progress if vote.total_entities else None for vote in votes
        }
        updated = {
            vote.last_result_change.replace(second=0, microsecond=0)
            if vote.last_result_change else None
            for vote in votes
        }
        return VoteGroupSummary(
            all(not vote.completed for vote in votes),
            progress.pop() if len(progress) == 1 else None,
            updated.pop() if len(updated) == 1 else None,
        )

    def archive_election_groups(
        self, elections: list[ArchivedResult]
    ) -> list[tuple[bool, list[ArchivedResult]]]:
        """Group consecutive elections that share a card or table layout."""
        if isinstance(self.model, (
            MunicipalArchivedResultCollection,
            MunicipalityArchivedResultCollection,
        )) or (
            isinstance(self.model, ArchivedResultCollection)
            and self.model.archive_day is not None
        ):
            return [(True, elections)]

        def use_cards(election: ArchivedResult) -> bool:
            if self.is_root and election.domain in (
                'canton', 'region', 'district', 'none'
            ):
                return True
            return (
                election.type == 'election'
                and election.election_type == 'majorz'
            )

        return [
            (cards, list(group))
            for cards, group in groupby(elections, key=use_cards)
        ]

    @cached_property
    def principal(self) -> Canton | Municipality:
        return self.request.app.principal

    def label(self, value: str) -> str:
        return self.principal.label(value)

    @cached_property
    def has_districts(self) -> bool:
        if (
            self.principal.domain == 'canton'
            and getattr(self.model, 'domain', None) == 'municipality'
        ):
            return False
        return self.principal.has_districts

    @cached_property
    def has_regions(self) -> bool:
        return self.principal.has_regions

    @cached_property
    def has_superregions(self) -> bool:
        return False

    @cached_property
    def homepage_link(self) -> str:
        return self.request.link(self.principal)

    def get_opendata_link(self, lang: str) -> str:
        return f'{self.docs_base_url}/open_data_{lang}.md'

    @cached_property
    def opendata_link(self) -> str:
        lang = (self.request.locale or 'en')[:2]
        return self.get_opendata_link(lang)

    @cached_property
    def terms_icon(self) -> str:
        static_file = StaticFile.from_application(
            self.app, 'images/terms_by.svg'
        )

        return self.request.link(static_file)

    @cached_property
    def terms_link(self) -> str:
        lang = (self.request.locale or 'en')[:2]
        return f'https://opendata.swiss/{lang}/terms-of-use'

    @cached_property
    def format_description_link(self) -> str:
        lang = (self.request.locale or 'en')[:2]
        return f'{self.docs_base_url}/format__{lang}.md'

    @cached_property
    def sentry_init_path(self) -> str:
        static_file = StaticFile.from_application(
            self.app, 'sentry/js/sentry-init.js'
        )
        return self.request.link(static_file)

    def get_topojson_link(self, id: str, year: int) -> str:
        return self.request.link(
            StaticFile(f'mapdata/{year}/{id}.json')
        )

    @cached_property
    def copyright_year(self) -> int:
        return utcnow().year

    @cached_property
    def manage_link(self) -> str:
        return self.request.link(VoteCollection(self.app.session()))

    @cached_property
    def login_link(self) -> str | None:
        if not self.request.is_logged_in:
            return self.request.link(
                Auth.from_request(self.request, to=self.manage_link),
                name='login'
            )
        return None

    @cached_property
    def logout_link(self) -> str | None:
        if self.request.is_logged_in:
            return self.request.link(
                Auth.from_request(self.request), name='logout')
        return None

    @cached_property
    def archive(self) -> ArchivedResultCollection:
        return ArchivedResultCollection(self.request.session)

    @cached_property
    def archive_years(self) -> list[int]:
        return self.archive.get_years()

    @cached_property
    def archive_link(self) -> str | None:
        from onegov.election_day.security import MaybePublic

        if not self.request.has_permission(self.principal, MaybePublic):
            return None
        years = self.archive_years
        year = years[0] if years else date.today().year
        return self.request.link(self.archive.for_date(str(year)))

    @cached_property
    def archive_section(self) -> str | None:
        if isinstance(self.model, SearchableArchivedResultCollection):
            return 'search'
        if isinstance(self.model, ArchivedResultCollection):
            return 'archive'
        return None

    @cached_property
    def all_municipal_archive(self) -> AllMunicipalArchivedResultCollection:
        return AllMunicipalArchivedResultCollection(self.request.session)

    @cached_property
    def municipal_archive(self) -> MunicipalArchivedResultCollection:
        return MunicipalArchivedResultCollection(self.request.session)

    @cached_property
    def municipality_archive(self) -> MunicipalityArchivedResultCollection:
        return MunicipalityArchivedResultCollection(self.request.session)

    @cached_property
    def has_municipal_results(self) -> bool:
        latest_years = (
            self.municipality_archive.get_latest_year_by_municipality()
        )
        return any(
            slug in latest_years
            for slug in self.principal.municipality_display_name_by_slug
        )

    @cached_property
    def archive_search_link(self) -> str:
        return self.request.class_link(
            SearchableArchivedResultCollection,
            variables={'item_type': 'vote'}
        )

    @cached_property
    def locales(self) -> list[tuple[str, str, str]]:
        to = self.request.url

        def get_name(locale: str) -> str:
            name = Locale.parse(locale).get_language_name()
            if name is None:
                name = locale
            return name.capitalize()

        def get_link(locale: str) -> str:
            return SiteLocale(locale).link(self.request, to)

        return [
            (locale.replace('_', '-'), get_name(locale), get_link(locale))
            for locale in sorted(self.app.locales)
        ]

    def format_name(self, item: HasName) -> str:
        if hasattr(item, 'entity_id'):
            return item.name if item.entity_id else _('Expats')
        return item.name or _('Expats')

    @cached_property
    def logo_alt_text(self) -> str:
        alt_text = (
            f'Logo: '
            f'{self.principal.name} '
            f'{self.request.translate(_("Link to homepage"))}'
        )
        return alt_text

    @cached_property
    def archive_download(self) -> str:
        return self.request.link(self.principal, name='archive-download')

    @property
    def og_title(self) -> str | None:
        principal = self.principal
        if not hasattr(principal, 'name'):
            return None
        return principal.name

    @property
    def og_site_name(self) -> str | None:
        return self.og_title

    @property
    def og_type(self) -> str:
        return 'website'

    @property
    def og_description(self) -> str | None:
        principal = self.principal
        if not hasattr(principal, 'og_description'):
            return None
        return principal.og_description

    @property
    def og_url(self) -> str:
        return self.request.url

    @cached_property
    def og_image_url(self) -> str | None:
        if not hasattr(self.principal, 'logo'):
            return None
        logo = self.app.logo
        if logo is None:
            return None
        return self.request.link(logo)

    @cached_property
    def og_locale(self) -> str | None:
        return self.request.locale

    @property
    def og_locale_alternate(self) -> Iterator[str]:
        return (
            locale
            for locale in self.request.app.settings.i18n.locales
            if locale != self.og_locale
        )

    @property
    def last_archive_modification(self) -> datetime | None:
        filestorage = self.request.app.filestorage
        assert filestorage is not None
        if not filestorage.isfile('archive/zip/archive.zip'):
            return None
        return filestorage.getmodified('archive/zip/archive.zip')

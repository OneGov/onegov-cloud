from collections import OrderedDict
from datetime import date
from itertools import groupby
from onegov.core.collection import Pagination
from onegov.election_day.collections.elections import ElectionCollection
from onegov.election_day.collections.election_compounds import (
    ElectionCompoundCollection)
from onegov.election_day.collections.votes import VoteCollection
from onegov.election_day.models import ArchivedResult
from onegov.election_day.models import ComplexVote
from onegov.election_day.models import Election
from onegov.election_day.models import ElectionCompound
from onegov.election_day.models import Vote
from onegov.election_day.utils import replace_url
from sedate import as_datetime
from sqlalchemy import and_
from sqlalchemy import cast
from sqlalchemy import extract
from sqlalchemy import func
from sqlalchemy import or_
from sqlalchemy import select
from sqlalchemy import Enum as SAEnum
from sqlalchemy import Integer
from sqlalchemy import Text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.sql.expression import case

from typing import overload
from typing import Any
from typing import Literal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from _typeshed import SupportsRichComparison
    from collections.abc import Callable
    from collections.abc import Collection
    from collections.abc import Iterable
    from collections.abc import Iterator
    from datetime import datetime
    from onegov.election_day.app import ElectionDayApp
    from onegov.election_day.request import ElectionDayRequest
    from sqlalchemy.orm import Query
    from sqlalchemy.orm import Session
    from sqlalchemy.sql import ColumnElement
    from sqlalchemy.sql.elements import SQLCoreOperations
    from typing import Self
    from uuid import UUID


@overload
def groupbydict[T, TSupportsRichComparison: SupportsRichComparison](
    items: Iterable[T],
    keyfunc: Callable[[T], TSupportsRichComparison],
    sortfunc: None = None,
    groupfunc: Callable[[Iterable[T]], list[T]] = list,
) -> dict[TSupportsRichComparison, list[T]]: ...


@overload
def groupbydict[T1, T2](
    items: Iterable[T1],
    keyfunc: Callable[[T1], T2],
    sortfunc: Callable[[T1], SupportsRichComparison],
    groupfunc: Callable[[Iterable[T1]], list[T1]] = list,
) -> dict[T2, list[T1]]: ...


@overload
def groupbydict[T1, T2, TSupportsRichComparison: SupportsRichComparison](
    items: Iterable[T1],
    keyfunc: Callable[[T1], TSupportsRichComparison],
    sortfunc: None = None,
    *,
    groupfunc: Callable[[Iterable[T1]], T2],
) -> dict[TSupportsRichComparison, T2]: ...


@overload
def groupbydict[T1, T2, TSupportsRichComparison: SupportsRichComparison](
    items: Iterable[T1],
    keyfunc: Callable[[T1], TSupportsRichComparison],
    sortfunc: None,
    groupfunc: Callable[[Iterable[T1]], T2],
) -> dict[TSupportsRichComparison, T2]: ...


@overload
def groupbydict[T1, T2, T3](
    items: Iterable[T1],
    keyfunc: Callable[[T1], T2],
    sortfunc: Callable[[T1], SupportsRichComparison],
    groupfunc: Callable[[Iterable[T1]], T3],
) -> dict[T2, T3]: ...


def groupbydict[T1](
    items: Iterable[T1],
    keyfunc: Callable[[T1], Any],
    sortfunc: Callable[[T1], Any] | None = None,
    groupfunc: Callable[[Iterable[T1]], Any] = list
) -> dict[Any, Any]:
    return OrderedDict(
        (key, groupfunc(group))
        for key, group in groupby(
            sorted(items, key=sortfunc or keyfunc),
            keyfunc
        )
    )


class ArchivedResultCollection:

    def __init__(self, session: Session, date_: str | None = None):
        self.session = session
        self.date = date_

    def for_date(self, date_: str) -> Self:
        return self.__class__(self.session, date_)

    @property
    def archive_day(self) -> date | None:
        if not self.date:
            return None
        try:
            return date.strptime(self.date, '%Y-%m-%d')
        except (TypeError, ValueError):
            return None

    def query(self) -> Query[ArchivedResult]:
        return self.session.query(ArchivedResult)

    def get_years(self) -> list[int]:
        """ Returns a list of available years. """

        year = cast(extract('year', ArchivedResult.date), Integer)
        query = self.session.query(year)
        query = query.order_by(year.desc())

        return [year for year, in query.distinct()]

    def get_voting_days(
        self,
        year: int,
        request: ElectionDayRequest
    ) -> dict[date, list[ArchivedResult]]:
        """List elections and votes in the order shown on each day's page."""
        results, _ = self.by_year(year)
        days = self.group_items(results, request) or {}
        return {
            day: [
                item
                for groups in domains.values()
                for items in groups.values()
                for item in items
            ]
            for day, domains in days.items()
        }

    def missing_titles(
        self,
        results: Iterable[ArchivedResult],
        request: ElectionDayRequest,
        *,
        full_titles: dict[UUID, str] | None = None
    ) -> dict[UUID, str]:
        """Recover missing overview titles in batches by source type."""
        locale = request.locale or request.default_locale
        if not locale:
            return {}

        missing: dict[
            type[Vote | Election | ElectionCompound], dict[str, ArchivedResult]
        ] = {}
        for item in results:
            if item.is_fetched(request) or not item.external_id:
                continue
            archived = (item.short_title_translations or {}).get(locale)
            if archived and archived.strip():
                continue
            model = Vote if item.is_complex_vote else item.type_class
            missing.setdefault(model, {})[item.external_id] = item

        titles = {}
        for model, entries in missing.items():
            query = self.session.query(
                model.id, model.date, model.short_title_translations[locale],
                model.title_translations[locale]
            ).filter(model.id.in_(entries.keys()))
            for key, day, short_title, full_title in query:
                entry = entries[key]
                if entry.date != day:
                    continue
                if full_titles is not None and full_title:
                    full_titles[entry.id] = full_title
                # Elections may have been archived with only the short
                # titles, omitting languages that have just a full title.
                title = (short_title or '').strip()
                if not title and not entry.title_translations.get(locale):
                    title = (full_title or '').strip()
                if title:
                    titles[entry.id] = title
        return titles

    def group_items(
        self,
        items: Collection[ArchivedResult],
        request: ElectionDayRequest
    ) -> dict[date, dict[str | None, dict[str, list[ArchivedResult]]]] | None:
        """ Groups a list of archived results.

        Groups election compounds and elections to the same group. Removes
        elections already covered by an election compound. Merges region,
        district and none domains.
        """

        if not items:
            return None

        compounded = {
            url for item in items for url in getattr(item, 'elections', [])
        }

        order = {
            'federation': 1,
            'canton': 2,
            'region': 3,
            'district': 3,
            'none': 3,
            'municipality': 4,
        }
        mapping = {
            'federation': 'federation',
            'canton': 'canton',
            'region': 'region',
            'district': 'region',
            'none': 'region',
            'municipality': 'municipality',
        }
        if request.app.principal.domain == 'municipality':
            order['municipality'] = 0

        return groupbydict(
            items,
            lambda i: i.date,
            lambda i: -(as_datetime(i.date).timestamp() or 0),
            lambda i: groupbydict(
                i,
                lambda j: mapping.get(j.domain),
                lambda j: order.get(j.domain, 99),
                lambda j: groupbydict(
                    (item for item in j if item.url not in compounded),
                    lambda k: 'vote'
                    if k.type in ('vote', 'complex_vote') else 'election',
                    lambda k: (
                        1 if k.type in ('vote', 'complex_vote') else 0,
                        (k.meta or {}).get('domain_segment') or '',
                    ),
                )
            )
        )

    def current(self) -> tuple[list[ArchivedResult], datetime | None]:
        """ Returns the current results.

        The current results are the results from either the next election day
        relative to today or the last results relative to today, if no next.

        """

        next_date = self.query().with_entities(func.min(ArchivedResult.date))
        next_date = next_date.filter(ArchivedResult.date >= date.today())
        current_date = next_date.scalar()

        if current_date is None:
            last_date = self.query().with_entities(
                func.max(ArchivedResult.date)
            )
            last_date = last_date.filter(ArchivedResult.date <= date.today())
            current_date = last_date.scalar()

        return self.by_date(current_date) if current_date else ([], None)

    def by_year(
        self,
        year: int
    ) -> tuple[list[ArchivedResult], datetime | None]:
        """ Returns the results for the given year. """

        query = self.query()
        query = query.filter(extract('year', ArchivedResult.date) == year)
        query = query.order_by(
            ArchivedResult.date,
            ArchivedResult.domain,
            ArchivedResult.name,
            ArchivedResult.shortcode,
            ArchivedResult.title
        )
        result = query.all()

        last_modifieds = [r.last_modified for r in result if r.last_modified]
        last_modified = max(last_modifieds) if last_modifieds else None

        return result, last_modified

    def by_date(
        self,
        date_: date | None = None
    ) -> tuple[list[ArchivedResult], datetime | None]:
        """ Returns the results of a given/current date. """

        if date_ is None:
            if self.date is None:
                return self.current()

            date_ = self.archive_day
            if date_ is None:
                try:
                    return self.by_year(int(self.date))
                except ValueError:
                    return self.current()

        query = self.query()
        query = query.filter(ArchivedResult.date == date_)
        query = query.order_by(
            ArchivedResult.domain,
            ArchivedResult.name,
            ArchivedResult.shortcode,
            ArchivedResult.title
        )

        result = query.all()

        last_modifieds = [r.last_modified for r in result if r.last_modified]
        last_modified = max(last_modifieds) if last_modifieds else None

        return result, last_modified

    def update(
        self,
        item: Election | ElectionCompound | Vote,
        request: ElectionDayRequest,
        old: str | None = None
    ) -> ArchivedResult:
        """ Updates a result. """

        url = request.link(item)
        url = replace_url(url, request.app.principal.official_host)
        if old:
            old = replace_url(old, request.app.principal.official_host)
        else:
            old = url
        result = self.query().filter_by(url=old).first()

        add_result = False
        if not result:
            result = ArchivedResult()
            add_result = True

        result.url = url
        result.schema = self.session.info['schema']
        result.domain = item.domain
        result.name = request.app.principal.name
        result.date = item.date
        result.shortcode = item.shortcode

        # prioritize short title for elections, long title for votes
        if isinstance(item, Election):
            short_titles = {
                k: v
                for k, v in (item.short_title_translations or {}).items()
                if v
            }
            result.title_translations = dict(
                short_titles or item.title_translations or {}
            )
        else:
            result.title_translations = dict(
                item.title_translations
                or item.short_title_translations
                or {}
            )
        result.last_modified = item.last_modified
        result.last_result_change = item.last_result_change
        result.external_id = item.id
        result.counted = item.counted
        result.completed = item.completed
        result.counted_entities, result.total_entities = item.progress
        result.has_results = item.has_results
        if item.domain == 'municipality':
            segment = (item.meta or {}).get('domain_segment') or (
                item.results[0].name if isinstance(item, Election)
                and item.results else None
            )
            if segment:
                segment = (
                    MunicipalityArchivedResultCollection.sanitize_municipality(
                        segment
                    )
                )
                result.meta['domain_segment'] = segment

        if isinstance(item, Election):
            result.type = 'election'
            result.election_type = item.type
            result.turnout = item.turnout
            result.elected_candidates = item.elected_candidates
            if item.election_compound:
                self.update(item.election_compound, request)

        if isinstance(item, ElectionCompound):
            result.type = 'election_compound'
            result.elections = [
                request.link(election) for election in item.elections
            ]

        if isinstance(item, Vote):
            result.type = 'vote'
            result.short_title_translations = (
                dict(item.short_title_translations or {}) or None
            )
            result.turnout = item.turnout
            result.answer = item.answer or ''
            result.nays_percentage = item.nays_percentage
            result.yeas_percentage = item.yeas_percentage
            result.direct = item.direct
            if item.tie_breaker_vocabulary:
                result.tie_breaker_vocabulary = True
            elif 'tie_breaker_vocabulary' in result.meta:
                del result.tie_breaker_vocabulary

            if isinstance(item, ComplexVote):
                result.type = 'complex_vote'
                result.title_proposal_translations = (
                    item.title_translations or {}
                )
                ballot = item.proposal
                result.nays_percentage_proposal = ballot.nays_percentage
                result.yeas_percentage_proposal = ballot.yeas_percentage

                ballot = item.counter_proposal
                result.title_counter_proposal_translations = (
                    ballot.title_translations or {}
                )
                result.nays_percentage_counter_proposal = (
                    ballot.nays_percentage
                )
                result.yeas_percentage_counter_proposal = (
                    ballot.yeas_percentage
                )

                ballot = item.tie_breaker
                result.title_tie_breaker_translations = (
                    ballot.title_translations or {}
                )
                result.nays_percentage_tie_breaker = (
                    ballot.nays_percentage
                )
                result.yeas_percentage_tie_breaker = (
                    ballot.yeas_percentage
                )

        if add_result:
            self.session.add(result)

        return result

    def update_all(self, request: ElectionDayRequest) -> None:
        """ Updates all (local) results. """

        schema = self.session.info['schema']

        for item in self.query().filter_by(schema=schema):
            self.session.delete(item)

        for election in ElectionCollection(self.session).query():
            self.update(election, request)

        for compound in ElectionCompoundCollection(self.session).query():
            self.update(compound, request)

        for vote in VoteCollection(self.session).query():
            self.update(vote, request)

    def add(
        self,
        item: Election | ElectionCompound | Vote,
        request: ElectionDayRequest
    ) -> None:
        """ Add a new election or vote and create a result entry.  """

        assert isinstance(item, (Election, ElectionCompound, Vote))

        self.session.add(item)
        self.session.flush()

        self.update(item, request)
        self.session.flush()

    def clear_results(
        self,
        item: Election | ElectionCompound | Vote,
        request: ElectionDayRequest,
        clear_all: bool = False
    ) -> None:
        """ Clears the result of an election or vote.  """

        assert isinstance(item, (Election, ElectionCompound, Vote))

        item.clear_results(clear_all)
        self.update(item, request)
        for election in getattr(item, 'elections', []):
            self.update(election, request)

        self.session.flush()

    def delete(
        self,
        item: Election | ElectionCompound | Vote,
        request: ElectionDayRequest
    ) -> None:
        """ Deletes an election or vote and the associated result entry.  """

        assert isinstance(item, (Election, ElectionCompound, Vote))

        # also drop the archived results of a compound's cascade-deleted
        # member elections (no foreign key links them)
        host = request.app.principal.official_host
        urls = {
            replace_url(request.link(member), host)
            for member in (item, *getattr(item, 'elections', ()))
        }
        for result in self.query().filter(ArchivedResult.url.in_(urls)):
            self.session.delete(result)

        self.session.delete(item)
        self.session.flush()


class MunicipalArchivedResultCollection(ArchivedResultCollection):

    """
    Provides all municipal (`kommunal`) archived results for a given date.
    """

    def by_date(
        self,
        date_: date | None = None
    ) -> tuple[list[ArchivedResult], datetime | None]:
        items, last_modified = super().by_date(date_)
        results = [i for i in items if i.domain == 'municipality']
        return results, last_modified

    def group_items(
        self,
        items: Collection[ArchivedResult],
        request: ElectionDayRequest
    ) -> dict[date, dict[str | None, dict[str, list[ArchivedResult]]]] | None:
        if not items:
            return None

        return groupbydict(
            items,
            lambda i: i.date,
            lambda i: -(as_datetime(i.date).timestamp() or 0),
            lambda i: groupbydict(
                i,
                lambda j: (j.meta or {}).get('domain_segment') or '',
                lambda j: (j.meta or {}).get('domain_segment') or '',
                lambda j: groupbydict(
                    j,
                    lambda k: 'vote'
                    if k.type in ('vote', 'complex_vote') else 'election',
                )
            )
        )


class AllMunicipalArchivedResultCollection(MunicipalArchivedResultCollection):
    """All municipal archived results across all dates."""

    def by_all(self) -> tuple[list[ArchivedResult], datetime | None]:
        query = self.query()
        query = query.filter(ArchivedResult.domain == 'municipality')
        query = query.order_by(
            ArchivedResult.name,
            ArchivedResult.shortcode,
            ArchivedResult.title,
            ArchivedResult.date,
        )
        result = query.all()
        last_modifieds = [r.last_modified for r in result if r.last_modified]
        last_modified = max(last_modifieds) if last_modifieds else None
        return result, last_modified

    def group_items(  # type: ignore[override]
        self,
        items: Collection[ArchivedResult],
        request: ElectionDayRequest
    ) -> dict[str, dict[str, list[ArchivedResult]]] | None:

        if not items:
            return None

        def by_type(
            group: Iterable[ArchivedResult],
        ) -> dict[str, list[ArchivedResult]]:
            return groupbydict(
                group,
                lambda k: (
                    'vote'
                    if k.type in ('vote', 'complex_vote')
                    else 'election'
                ),
                lambda k: (
                    'vote'
                    if k.type in ('vote', 'complex_vote')
                    else 'election',
                    k.date and -k.date.toordinal(),
                ),
            )

        return groupbydict(
            items,
            lambda i: (i.meta or {}).get('domain_segment') or '',
            lambda i: (i.meta or {}).get('domain_segment') or '',
            by_type,
        )


class MunicipalityArchivedResultCollection(ArchivedResultCollection):

    def __init__(self, session: Session, municipality: str = ''):
        super().__init__(session)
        self.municipality = municipality

    @staticmethod
    def sanitize_municipality(municipality: str) -> str:
        """
        Removes ` (SG)`, removes spaces, `.` and umlauts from municipality.
        """
        if '(' in municipality:
            municipality = municipality.split(' (')[0]
        municipality = municipality.lower()
        for umlaut, replacement in (
            ('ä', 'ae'), ('ö', 'oe'), ('ü', 'ue')
        ):
            municipality = municipality.replace(umlaut, replacement)
        return municipality.replace(' ', '').replace('.', '')

    def for_municipality(self, municipality: str) -> Self:
        municipality = self.sanitize_municipality(municipality)
        return self.__class__(self.session, municipality)

    def for_year(self, year: int) -> MunicipalityYearArchivedResultCollection:
        return MunicipalityYearArchivedResultCollection(
            self.session, self.municipality, year
        )

    def get_latest_year_by_municipality(self) -> dict[str, int]:
        """Returns the latest result year for each municipality name."""
        year_col = cast(extract('year', ArchivedResult.date), Integer)
        rows = (
            self.session.query(
                ArchivedResult.domain_segment,
                func.max(year_col),
            )
            .filter(ArchivedResult.domain == 'municipality')
            .group_by(ArchivedResult.domain_segment)
            .all()
        )
        return {name: year for name, year in rows if name}

    def get_years(self) -> list[int]:
        year_col = cast(extract('year', ArchivedResult.date), Integer)
        query = self.session.query(year_col)
        query = query.filter(ArchivedResult.domain == 'municipality')
        if self.municipality:
            query = query.filter(
                ArchivedResult.domain_segment == self.municipality
            )
        query = query.order_by(year_col.desc())
        return [y for y, in query.distinct()]

    def _municipality_query(
        self,
        municipality: str | None = None
    ) -> Query[ArchivedResult]:
        municipality = municipality or self.municipality
        query = self.query()
        query = query.filter(ArchivedResult.domain == 'municipality')
        query = query.filter(
            ArchivedResult.type.in_(['election', 'vote', 'complex_vote'])
        )
        query = query.filter(
            ArchivedResult.domain_segment == municipality
        )
        return query.order_by(
            ArchivedResult.date,
            ArchivedResult.domain,
            ArchivedResult.name,
            ArchivedResult.shortcode,
            ArchivedResult.title
        )

    def by_municipality(
        self,
        municipality: str | None = None
    ) -> tuple[list[ArchivedResult], datetime | None]:
        """ Returns the results for a given municipality. """

        result = self._municipality_query(municipality).all()
        last_modifieds = [r.last_modified for r in result if r.last_modified]
        return result, max(last_modifieds) if last_modifieds else None


class MunicipalityYearArchivedResultCollection(
    MunicipalityArchivedResultCollection
):
    """Municipality results filtered to a single year."""

    def __init__(self, session: Session, municipality: str = '',
                 year: int | None = None):
        super().__init__(session, municipality)
        self.year = year

    def without_year(self) -> MunicipalityArchivedResultCollection:
        return MunicipalityArchivedResultCollection(
            self.session, self.municipality
        )

    def by_municipality(
        self,
        municipality: str | None = None
    ) -> tuple[list[ArchivedResult], datetime | None]:
        query = self._municipality_query(municipality)
        if self.year:
            year_col = cast(extract('year', ArchivedResult.date), Integer)
            query = query.filter(year_col == self.year)
        result = query.all()
        last_modifieds = [r.last_modified for r in result if r.last_modified]
        return result, max(last_modifieds) if last_modifieds else None


class SearchableArchivedResultCollection(
    ArchivedResultCollection,
    Pagination[ArchivedResult]
):
    page: int

    def __init__(
            self,
            app: ElectionDayApp,
            date_: str | None = None,
            from_date: date | None = None,
            to_date: date | None = None,
            item_type: str | None = None,
            domains: list[str] | None = None,
            term: str | None = None,
            answers: list[str] | None = None,
            locale: str = 'de_CH',
            page: int = 0
    ):
        super().__init__(app.session(), date_=date_)
        self.app = app
        self.from_date = from_date
        self.to_date = to_date or date.today()
        self.item_type = item_type
        self.domains = domains
        self.term = term
        self.answers = answers
        self.locale = locale
        self.page = page

    def __eq__(self, other: object) -> bool:
        return isinstance(other, self.__class__) and self.page == other.page

    def subset(self) -> Query[ArchivedResult]:
        return self.query()

    @property
    def page_index(self) -> int:
        return self.page

    def page_by_index(self, index: int) -> Self:
        return self.__class__(
            app=self.app,
            date_=self.date,
            from_date=self.from_date,
            to_date=self.to_date,
            item_type=self.item_type,
            domains=self.domains,
            term=self.term,
            answers=self.answers,
            locale=self.locale,
            page=index
        )

    @staticmethod
    def term_to_tsquery_string(term: str | None) -> str:
        """ Returns the current search term transformed to use within
        Postgres ``to_tsquery`` function.
        Removes all unwanted characters, replaces prefix matching, joins
        word together using FOLLOWED BY.
        """

        def cleanup(word: str, whitelist_chars: str = ',.-_') -> str:
            result = ''.join(
                c for c in word if c.isalnum() or c in whitelist_chars
            )
            return f'{result}:*' if result and word.endswith('*') else result

        parts = (cleanup(part) for part in (term or '').split())
        return ' <-> '.join(part for part in parts if part)

    @staticmethod
    def match_term(
        column: SQLCoreOperations[str | None],
        language: str,
        term: str
    ) -> ColumnElement[bool]:
        """ Generate a clause element for a given search term.

        Usage::

            model.filter(match_term(model.col, 'german', 'my search term'))
        """
        document_tsvector = func.to_tsvector(language, column)
        ts_query_object = func.to_tsquery(language, term)
        return document_tsvector.bool_op('@@')(ts_query_object)

    @classmethod
    def filter_text_by_locale(
        cls,
        column: SQLCoreOperations[str | None],
        term: str,
        locale: str = 'en'
    ) -> ColumnElement[bool]:
        """ Returns an SQLAlchemy filter statement based on the search term.
        If no locale is provided, it will use english as language.

        ``to_tsquery`` creates a tsquery value from term, which must consist of
         single tokens separated by these Boolean operators:

            * ``&`` (AND)
            * ``|`` (OR)
            * ``!`` (NOT)

        ``to_tsvector`` parses a textual document into tokens, reduces the
        tokens to lexemes, and returns a tsvector which lists the lexemes
        together with their positions in the document.

        The document is processed according to the specified or default text
        search configuration.

        """

        return cls.match_term(column, cls.search_language(locale), term)

    @staticmethod
    def search_language(locale: str) -> str:
        return {
            'de_CH': 'german', 'fr_CH': 'french', 'it_CH': 'italian'
        }.get(locale, 'english')

    @property
    def term_filter(self) -> Iterator[ColumnElement[bool]]:
        term = self.term_to_tsquery_string(self.term)

        def matches(
            column: SQLCoreOperations[str | None]
        ) -> ColumnElement[bool]:
            return self.filter_text_by_locale(column, term, self.locale)

        yield matches(ArchivedResult.shortcode)
        yield matches(ArchivedResult.title)
        yield matches(ArchivedResult.short_title)
        yield matches(ArchivedResult.domain_segment)

        # Some archive entries contain only one of the two titles. Look up
        # the same local source as missing_titles, before counting/paging.
        sources: dict[
            type[Vote | Election | ElectionCompound], tuple[str, ...]
        ] = {}
        if self.item_type != 'election':
            sources[Vote] = ('vote', 'complex_vote')
        if self.item_type != 'vote':
            sources[Election] = ('election',)
            sources[ElectionCompound] = ('election_compound',)

        short = ArchivedResult.short_title_translations[self.locale]
        for model, types in sources.items():
            yield and_(
                ArchivedResult.schema == self.session.info['schema'],
                func.nullif(func.trim(short), '').is_(None),
                ArchivedResult.type.in_(types),
                select(1).where(
                    model.id == ArchivedResult.meta['id'].astext,
                    model.date == ArchivedResult.date,
                    or_(
                        matches(model.title_translations[self.locale]),
                        matches(model.short_title_translations[self.locale])
                    )
                ).exists()
            )

    def highlight_titles(self, titles: Iterable[str]) -> dict[str, list[str]]:
        """Split matching titles into alternating plain and matching text.

        Use the same stemming, phrases and prefixes as the search. Keep all
        text untrusted and let the layout create the mark elements.
        """
        term = self.term_to_tsquery_string(self.term)
        if not term:
            return {}

        separator = '\ue000'
        texts = {text for text in titles if text and separator not in text}
        if not texts:
            return {}

        title = func.unnest(cast(list(texts), ARRAY(Text))).column_valued(
            'title'
        )
        language = self.search_language(self.locale)
        headline = func.ts_headline(
            language, title, func.to_tsquery(language, term),
            f'HighlightAll=true, StartSel={separator}, StopSel={separator}'
        )
        rows = self.session.execute(
            select(title, headline).where(
                self.match_term(title, language, term)
            )
        )
        return {text: marked.split(separator) for text, marked in rows}

    def query(self) -> Query[ArchivedResult]:
        query = self.session.query(ArchivedResult)

        if self.item_type:
            if self.item_type == 'election':
                query = query.filter(ArchivedResult.type.in_(
                    ('election', 'election_compound')
                ))

                # exclude elections already covered by election compounds
                exclude = [
                    item.split('/')[-1]
                    for items, in self.session.query(
                        ArchivedResult.meta['elections']
                    )
                    for item in items or ()
                ]
                if exclude:
                    query = query.filter(
                        ArchivedResult.meta['id'].notin_(exclude)
                    )
            elif self.item_type == 'vote':
                query = query.filter(ArchivedResult.type.in_(
                    ('vote', 'complex_vote')
                ))
            else:
                query = query.filter(ArchivedResult.type == self.item_type)

        if self.domains:
            domain_col = ArchivedResult.__table__.c['domain']
            assert isinstance(domain_col.type, SAEnum)
            valid = set(domain_col.type.enums)
            domains = set(self.domains) & valid
            if 'region' in domains:
                domains.add('district')
                domains.add('none')
            if domains:
                query = query.filter(ArchivedResult.domain.in_(domains))

        if self.to_date:
            if self.to_date > date.today():
                self.to_date = date.today()
            if self.to_date != date.today():
                query = query.filter(ArchivedResult.date <= self.to_date)

        if self.from_date:
            if self.to_date and self.from_date > self.to_date:
                self.from_date = self.to_date
            query = query.filter(ArchivedResult.date >= self.from_date)

        if self.answers and self.item_type == 'vote':
            # All boxes are checked by default, including for pending votes.
            answers = set(self.answers)
            if not {'accepted', 'rejected', 'counter_proposal'} <= answers:
                if 'accepted' in answers:
                    answers.add('proposal')
                if 'counter_proposal' in answers:
                    answers.add('counter-proposal')
                query = query.filter(
                    ArchivedResult.meta['answer'].astext.in_(answers)
                )

        if self.term and self.term != '*':
            query = query.filter(or_(*self.term_filter))

        # order by date and type
        order = (
            'federation', 'canton', 'region', 'district', 'municipality',
            'none'
        )
        if self.app.principal.domain == 'municipality':
            order = (
                'municipality', 'federation', 'canton', 'region', 'district',
                'none'
            )
        query = query.order_by(
            ArchivedResult.date.desc(),
            case(
                *(
                    (ArchivedResult.domain == domain, index)
                    for index, domain in enumerate(order, 1)
                )
            )
        )
        return query

    def reset_query_params(self) -> None:
        self.from_date = None
        self.to_date = date.today()
        self.item_type = None
        self.domains = None
        self.term = None
        self.answers = None
        self.locale = 'de_CH'

    @overload
    @classmethod
    def for_item_type(
        cls,
        app: ElectionDayApp,
        item_type: Literal['vote', 'election'],
        *,
        date_: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        domains: list[str] | None = None,
        term: str | None = None,
        answers: list[str] | None = None,
        locale: str = 'de_CH',
        page: int = 0
    ) -> Self: ...

    @overload
    @classmethod
    def for_item_type(
        cls,
        app: ElectionDayApp,
        item_type: str | None,
        *,
        date_: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        domains: list[str] | None = None,
        term: str | None = None,
        answers: list[str] | None = None,
        locale: str = 'de_CH',
        page: int = 0
    ) -> Self | None: ...

    @classmethod
    def for_item_type(
        cls,
        app: ElectionDayApp,
        item_type: str | None,
        *,
        date_: str | None = None,
        from_date: date | None = None,
        to_date: date | None = None,
        domains: list[str] | None = None,
        term: str | None = None,
        answers: list[str] | None = None,
        locale: str = 'de_CH',
        page: int = 0
    ) -> Self | None:
        if item_type in ('vote', 'election'):
            return cls(
                app,
                item_type=item_type,
                date_=date_,
                from_date=from_date,
                to_date=to_date,
                domains=domains,
                term=term,
                answers=answers,
                locale=locale,
                page=page,

            )
        return None

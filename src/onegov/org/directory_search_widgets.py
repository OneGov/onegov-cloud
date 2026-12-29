from __future__ import annotations

from functools import cached_property
from itertools import islice
from onegov.core.templates import render_macro
from onegov.directory import DirectoryEntry
from onegov.form import as_internal_id
from onegov.org.app import OrgApp
from onegov.org.models.directory import ExtendedDirectoryEntryCollection
from onegov.org.models.search import Search
from onegov.search.search_index import SearchIndex
from sqlalchemy import func
from sqlalchemy.exc import InternalError, OperationalError
from sqlalchemy.dialects.postgresql import array


from typing import ClassVar, Literal, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Iterator
    from markupsafe import Markup
    from onegov.org.layout import DefaultLayout
    from onegov.org.models import ExtendedDirectory
    from onegov.org.request import OrgRequest
    from sqlalchemy.orm import Query
    from uuid import UUID


def lines(value: str | tuple[str, ...] | list[str]) -> Iterator[str]:
    if isinstance(value, (tuple, list)):
        yield from value

    yield from str(value).split('\n')


@OrgApp.directory_search_widget('inline')
class InlineDirectorySearch:

    name: ClassVar[Literal['inline']]

    def __init__(
        self,
        request: OrgRequest,
        directory: ExtendedDirectory,
        search_query: dict[str, str] | None
    ) -> None:
        self.app = request.app
        self.request = request
        self.directory = directory
        self.search_query = search_query

    @cached_property
    def term(self) -> str | None:
        return (self.search_query or {}).get('term', None)

    @cached_property
    def searchable(self) -> tuple[str, ...]:
        return tuple(self.directory.configuration.searchable or ())

    @cached_property
    def entry_ids(self) -> tuple[UUID, ...]:
        if not self.term:
            return ()

        search = Search(
            self.request,
            query=self.term,
            page=0
        )
        query = search.generic_search().join(
            DirectoryEntry,
            (SearchIndex.owner_id_uuid == DirectoryEntry.id)
            & (DirectoryEntry.directory_id == self.directory.id)
        ).limit(100)  # TODO: We may be able to get rid of this limit
        entry_ids: tuple[UUID, ...] = ()
        try:
            entry_ids = tuple(
                entry_id
                for entry_id, in query.with_entities(
                    SearchIndex.owner_id_uuid
                )
            )
        except (InternalError, OperationalError):
            # over-complex tsquery; roll back the doomed transaction, show none
            self.request.session.rollback()
        return entry_ids

    def html(self, layout: DefaultLayout) -> Markup:
        return render_macro(layout.macros['directory_search'],
                            self.request, {
            'term': self.term,
            'directory': self.directory,
            'title': self.directory.title,
            'action': self.request.class_link(
                ExtendedDirectoryEntryCollection,
                variables={
                    'directory_name': self.directory.name,
                    'search': self.name
                }
            )
        })

    def fragments(
        self,
        entry: DirectoryEntry
    ) -> Iterator[tuple[str, tuple[str, ...]]]:

        assert self.term is not None

        for name in self.searchable:
            key = as_internal_id(name)

            fragment_iter = (
                f'{name}: {line.lstrip(" -")}'
                for line in lines(entry.values[key])
                if self.term in line
            )

            fragments = tuple(islice(fragment_iter, 3))

            if fragments:
                yield name, fragments

    # FIXME: I think these fragments can contain Markup, so for now
    #        we are being potentially unsafe here. The documentation
    #        is unclear about what we get back here, but we used to
    #        render this with the structure keyword
    def lead(
        self,
        layout: DefaultLayout,
        entry: DirectoryEntry
    ) -> str | None:

        if not self.term:
            return None

        # FIXME: Implement result highlighting using Postgres
        return None

    def adapt[T](self, query: Query[T]) -> Query[T]:
        if not self.term:
            return query

        ids = self.entry_ids
        query = query.filter(DirectoryEntry.id.in_(ids))

        if ids:
            query = query.order_by(False)
            query = query.order_by(
                func.array_position(
                    array(ids),
                    DirectoryEntry.id
                )
            )

        return query

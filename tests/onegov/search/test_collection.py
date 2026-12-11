import pytest
import transaction

from onegov.core.orm import ModelBase, SessionManager
from onegov.search.collection import SearchableModelPagination
from sqlalchemy import func
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column, registry, Query, Session
)
from collections.abc import Iterator
from typing import Self


class Base(DeclarativeBase, ModelBase):
    registry = registry()


class Thing(Base):
    __tablename__ = 'things'

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class ThingCollection(SearchableModelPagination[Thing]):

    batch_size = 2

    def __init__(
        self,
        session: Session,
        term: str | None = None,
        page: int = 0
    ) -> None:
        super().__init__(page)
        self.session = session
        self.term = term

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ThingCollection) and self.page == other.page

    @property
    def page_index(self) -> int:
        return self.page

    def page_by_index(self, index: int) -> Self:
        return self.__class__(self.session, self.term, index)

    def subset(self) -> Query[Thing]:
        query = self.session.query(Thing).order_by(Thing.id)
        if self.term:
            query = query.filter(
                func.to_tsvector('english', Thing.name).op('@@')(
                    func.websearch_to_tsquery('english', self.term)
                )
            )
        return query


# a term with a long run of dashes expands into a deeply-nested (phrase)
# tsquery that Postgres rejects as over-complex
OVERCOMPLEX_TERM = '-' * 40 + 'Paul'


@pytest.fixture(scope='function')
def things_session(postgres_dsn: str) -> Iterator[Session]:
    mgr = SessionManager(postgres_dsn, Base)
    mgr.set_current_schema('test_searchable_pagination')
    session = mgr.session()

    for name in ('Paul', 'Paula', 'Peter', 'Mary', 'Anna'):
        session.add(Thing(name=name))
    transaction.commit()

    yield session

    mgr.dispose()


def test_pagination_without_search(things_session: Session) -> None:
    collection = ThingCollection(things_session)

    assert collection.subset_count == 5
    assert len(collection.batch) == 2  # batch_size
    assert collection.search_aborted is False


def test_pagination_with_search(things_session: Session) -> None:
    collection = ThingCollection(things_session, term='Paul')

    # 'Paul' is an exact lexeme, so 'Paula' does not match
    assert collection.subset_count == 1
    assert {thing.name for thing in collection.batch} == {'Paul'}
    assert collection.search_aborted is False


def test_overcomplex_tsquery_degrades_to_empty(
    things_session: Session
) -> None:
    collection = ThingCollection(things_session, term=OVERCOMPLEX_TERM)

    # instead of raising, the search degrades to an empty result ...
    assert collection.subset_count == 0
    assert collection.batch == ()
    # ... and flags that it was aborted
    assert collection.search_aborted is True


def test_overcomplex_tsquery_rolls_back_session(
    things_session: Session
) -> None:
    collection = ThingCollection(things_session, term=OVERCOMPLEX_TERM)

    # trigger the aborted search
    assert collection.batch == ()
    assert collection.search_aborted is True

    # the doomed transaction was rolled back, so the session works again
    assert things_session.query(Thing).count() == 5

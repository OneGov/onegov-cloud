from functools import cached_property
from onegov.core.collection import Pagination
from onegov.search.utils import suppress_overcomplex_tsquery_error


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.orm import DeclarativeBase, Session


class SearchableModelPagination[M: DeclarativeBase](Pagination[M]):
    """ A :class:`~onegov.core.collection.Pagination` whose ``subset`` runs a
    Postgres full-text (tsquery) search.

    Over-complex tsquery input - a likely attempt to burn CPU cycles - makes
    Postgres abort the query and doom the surrounding transaction. This base
    rolls the transaction back and degrades both ``subset_count`` and
    ``batch`` to an empty result, so an offending search term returns nothing
    instead of erroring out the view. Subclasses only have to implement
    ``subset`` (and expose a ``session``) as with any pagination.

    """

    if TYPE_CHECKING:
        # Provided by subclasses, usually as a plain instance attribute.
        session: Session

    @cached_property
    @suppress_overcomplex_tsquery_error(fallback=0)
    def subset_count(self) -> int:
        return self.cached_subset.order_by(None).count()

    @cached_property
    @suppress_overcomplex_tsquery_error(fallback=())
    def batch(self) -> tuple[M, ...]:
        if not self.subset_count:
            return ()
        query = self.cached_subset.slice(
            self.offset, self.offset + self.batch_size
        )
        return tuple(self.transform_batch_query(query))

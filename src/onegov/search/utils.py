import re
import turbohtml

from functools import wraps
from lingua import IsoCode639_1, LanguageDetectorBuilder
from onegov.core.orm import find_models
from sqlalchemy import inspect
from sqlalchemy.exc import InternalError, OperationalError


from typing import Any, cast, Protocol, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from lingua import ConfidenceValue
    from onegov.search.mixins import Searchable
    from sqlalchemy.orm import DeclarativeBase, Query, Session
    from typing import Concatenate


# XXX this is doubly defined in onegov.org.utils, maybe move to a common
# regex module in in onegov.core
HASHTAG = re.compile(r'(?<![\w/])#\w{3,}')
LANGUAGE_MAP = {
    'de_CH': 'german',
    'de': 'german',
    'en_UK': 'english',
    'en_US': 'english',
    'en': 'english',
    'fr_CH': 'french',
    'fr': 'french',
    'it_CH': 'italian',
    'it': 'italian',
    'rm_CH': 'english',
    'rm': 'english',
}


def language_from_locale(locale: str | None) -> str:
    if locale is None:
        return 'simple'
    return LANGUAGE_MAP.get(locale, 'simple')


def searchable_sqlalchemy_models[T](
    base: type[T]
) -> Iterator[type[Searchable]]:
    """ Searches through the given SQLAlchemy base and returns the classes
    of all SQLAlchemy models found which inherit from the
    :class:`onegov.search.mixins.Searchable` interface.

    """

    # XXX circular imports
    from onegov.search import Searchable

    yield from find_models(  # type:ignore[misc]
        base, lambda cls: issubclass(cls, Searchable)
    )


def get_polymorphic_base(
    model: type[DeclarativeBase | Searchable]
) -> type[DeclarativeBase | Searchable]:
    """
    Filter out models that are polymorphic subclasses of other
    models in order to save on queries.

    """
    mapper = inspect(model)
    assert mapper is not None
    if mapper.polymorphic_on is None:
        return model
    return mapper.base_mapper.class_


def apply_searchable_polymorphic_filter[T](
    query: Query[T],
    model: Any,
    order_by_polymorphic_identity: bool = False
) -> Query[T]:
    """
    Given a query and the corresponding model add a filter
    that excludes any polymorphic variants, that are not
    searchable.
    """

    # XXX circular imports
    from onegov.search import Searchable

    mapper = inspect(model)
    if mapper.polymorphic_on is not None:
        # only include the polymorphic identities that
        # are actually searchable
        query = query.filter(mapper.polymorphic_on.in_({
            m.polymorphic_identity
            for m in mapper.self_and_descendants
            if issubclass(m.class_, Searchable)
        }))
        if order_by_polymorphic_identity:
            query = query.order_by(mapper.polymorphic_on)
    return query


def extract_hashtags(text: str) -> list[str]:
    return HASHTAG.findall(turbohtml.unescape(text))


class HasSession(Protocol):
    @property
    def session(self) -> Session: ...


def suppress_overcomplex_tsquery_error[S: HasSession, **P, T](
    *,
    fallback: object
) -> Callable[
    [Callable[Concatenate[S, P], T]],
    Callable[Concatenate[S, P], T]
]:
    """ Decorates a method of an object exposing a ``session`` so that the
    error Postgres raises for a search term producing an over-complex tsquery
    (a likely attempt to burn CPU cycles) is suppressed: the now doomed
    transaction is rolled back so subsequent queries can run again, and the
    given ``fallback`` is returned in place of the method's result.

    The exception class differs by Postgres version and is not stable, since
    upstream keeps reworking how over-complex/deeply-nested tsquery input is
    reported (hard -> soft error): PG 16 raises ``program_limit_exceeded``
    (``OperationalError``), while PG 18 raises an internal ``XX000``
    (``InternalError``), hence we catch both.

    Usage::

        @cached_property
        @suppress_overcomplex_tsquery_error(fallback=())
        def batch(self) -> tuple[Any, ...]:
            return run_tsquery()

    """
    def decorate(
        f: Callable[Concatenate[S, P], T]
    ) -> Callable[Concatenate[S, P], T]:
        @wraps(f)
        def suppressed_call(self: S, *args: P.args, **kwargs: P.kwargs) -> T:
            try:
                return f(self, *args, **kwargs)
            except (InternalError, OperationalError):
                self.session.rollback()
                return cast('T', fallback)
        return cast('Callable[Concatenate[S, P], T]', suppressed_call)
    return decorate


class classproperty[T_co]:  # ruff:ignore[non-camel-case-class-name]
    def __init__(self, f: Callable[[type[Any]], T_co]) -> None:
        if isinstance(f, classmethod):
            # unwrap classmethod decorator which is used for typing
            f = f.__func__  # type:ignore[unreachable]
        self.f = f

    def __get__(self, obj: object | None, owner: type[object]) -> T_co:
        return self.f(owner)


class LanguageDetector:
    """ Detects languages with the help of lingua-language-detector.

    """

    def __init__(self, supported_languages: Sequence[str]) -> None:
        self.supported_languages = supported_languages
        self.detector = LanguageDetectorBuilder.from_iso_codes_639_1(*(
            IsoCode639_1.from_str(language)
            for language in supported_languages
        )).build()

    def detect(self, text: str) -> str:
        language = self.detector.detect_language_of(text)
        if language is None:
            # fallback to the first supported language
            return self.supported_languages[0]
        return language.iso_code_639_1.name.lower()

    def probabilities(self, text: str) -> list[ConfidenceValue]:
        return self.detector.compute_language_confidence_values(text)

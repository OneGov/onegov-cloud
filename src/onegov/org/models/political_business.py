from datetime import date, datetime
from sqlalchemy import and_, case, func, or_
from sqlalchemy import Column, Enum, ForeignKey, UUID as UUIDType
from sqlalchemy import Table
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import mapped_column, relationship, Mapped
from uuid import uuid4, UUID

from onegov.core.collection import GenericCollection
from onegov.core.orm import Base
from onegov.core.orm.mixins import (
    ContentMixin,
    UTCPublicationMixin,
    content_property,
    dict_property,
)
from onegov.core.utils import toggle
from onegov.file import MultiAssociatedFiles
from onegov.org import _
from onegov.org.models.extensions import AccessExtension
from onegov.org.models.extensions import GeneralFileLinkExtension
from onegov.org.models.extensions import PublicationExtension
from onegov.search import ORMSearchable, SearchableModelPagination, SearchIndex
from onegov.search.utils import language_from_locale
from sedate import as_datetime, replace_timezone

from typing import Literal, Self, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Collection
    from sqlalchemy.orm import Query, Session
    from sqlalchemy.sql import ColumnElement

    from onegov.org.models import MeetingItem
    from onegov.org.models import RISParliamentarian
    from onegov.org.models import RISParliamentaryGroup
    from onegov.org.request import OrgRequest

type PoliticalBusinessType = Literal[
    'inquiry',  # Anfrage
    'report and proposal',  # Bericht und Antrag
    'urgent interpellation',  # Dringliche Interpellation
    'invitation',  # Einladung
    'interpellation',  # Interpellation
    'commission report',  # Kommissionsbericht
    'motion',  # Motion
    'postulate',  # Postulat
    'resolution',  # Resolution
    'election',  # Wahl
    'parliamentary statement',  # Parlamentarische Erklärung
    'decision',
    'urgent motion',
    'urgent postulate',
    'petition',
    'protocol',
    'draft',
    'miscellaneous',  # Verschiedenes
]

type PoliticalBusinessStatus = Literal[
    'abgeschrieben',
    'beantwortet',
    'eingereicht',
    'erheblich_erklaert',
    'erledigt',
    'nicht_erheblich_erklaert',
    'nicht_zustandegekommen',
    'pendent_exekutive',
    'pendent_legislative',
    'rueckzug',
    'umgewandelt',
    'zurueckgewiesen',
    'ueberwiesen',
    'abgelehnt',
    'angenommen',
    'beschlossen',
    'in_bearbeitung',
    'nicht_ueberwiesen',
    'teilweise_ueberwiesen',
    'zur_kenntnis_genommen',
]

POLITICAL_BUSINESS_TYPE: dict[PoliticalBusinessType, str] = {
    'inquiry': _('Inquiry'),
    'report and proposal': _('Report and Proposal'),
    'urgent interpellation': _('Urgent Interpellation'),
    'invitation': _('Invitation'),
    'interpellation': _('Interpellation'),
    'commission report': _('Commission Report'),
    'motion': _('Motion'),
    'postulate': _('Postulate'),
    'resolution': _('Resolution'),
    'election': _('Election'),
    'parliamentary statement': _('Parliamentary Statement'),
    'decision': _('Decision'),
    'urgent motion': _('Urgent Motion'),
    'urgent postulate': _('Urgent Postulate'),
    'petition': _('Petition'),
    'protocol': _('Protocol'),
    'draft': _('Draft'),
    'miscellaneous': _('Miscellaneous'),
}

# FIXME: i18n
POLITICAL_BUSINESS_STATUS: dict[PoliticalBusinessStatus, str] = {
    'abgeschrieben': 'Abgeschrieben',
    'beantwortet': 'Beantwortet',
    'eingereicht': 'Eingereicht',
    'erheblich_erklaert': 'Erheblich erklärt',
    'erledigt': 'Erledigt',
    'nicht_erheblich_erklaert': 'Nicht erheblich erklärt',
    'nicht_zustandegekommen': 'Nicht zustandegekommen',
    'pendent_exekutive': 'Pendent Exekutive',
    'pendent_legislative': 'Pendent Legislative',
    'rueckzug': 'Rückzug',
    'umgewandelt': 'Umgewandelt',
    'zurueckgewiesen': 'Zurückgewiesen',
    'ueberwiesen': 'Überwiesen',
    'abgelehnt': 'Abgelehnt',
    'angenommen': 'Angenommen',
    'beschlossen': 'Beschlossen',
    'in_bearbeitung': 'In Bearbeitung',
    'nicht_ueberwiesen': 'Nicht überwiesen',
    'teilweise_ueberwiesen': 'Teilweise überwiesen',
    'zur_kenntnis_genommen': 'Zur Kenntnis genommen',
}


# join table between political businesses and parliamentary groups
par_political_business_parliamentary_groups = Table(
    'par_political_business_parliamentary_groups',
    Base.metadata,
    Column(
        'political_business_id',
        UUIDType(as_uuid=True),
        ForeignKey('par_political_businesses.id', ondelete='CASCADE'),
        primary_key=True,
    ),
    Column(
        'parliamentary_group_id',
        UUIDType(as_uuid=True),
        ForeignKey('par_parliamentary_groups.id', ondelete='CASCADE'),
        primary_key=True,
    ),
)


class PoliticalBusiness(
    AccessExtension,
    MultiAssociatedFiles,
    Base,
    ContentMixin,
    ORMSearchable,
    PublicationExtension,
    GeneralFileLinkExtension,
    UTCPublicationMixin,
):
    GERMAN_STATUS_NAME_TO_VALUE_MAP: dict[str, str] = {
        'Abgeschrieben': 'written_off',
        'Beantwortet': 'answered',
        'Eingereicht': 'submitted',
        'Erheblich erklärt': 'declared_significant',
        'Erledigt': 'completed',
        'Nicht erheblich erklärt': 'declared_insignificant',
        'Nicht zustandegekommen': 'not_realized',
        'Pendent Exekutive': 'pending_executive',
        'Pendent Legislative': 'pending_legislative',
        'Rückzug': 'withdrawn',
        'Umgewandelt': 'converted',
        'Zurückgewiesen': 'rejected',
        'Überwiesen': 'referred',
    }

    # Politisches Geschäft

    __tablename__ = 'par_political_businesses'

    fts_type_title = _('Political Businesses')
    fts_public = True
    fts_title_property = 'title'
    fts_properties = {
        'title': {'type': 'text', 'weight': 'A'},
        'number': {'type': 'text', 'weight': 'A'}
    }

    brief_minutes: dict_property[str | None] = content_property()

    @property
    def fts_suggestion(self) -> list[str]:
        if self.number is None:
            return [self.title]
        return [
            f'{self.title} {self.number}',
            f'{self.number} {self.title}'
        ]

    @property
    def fts_last_change(self) -> datetime | None:
        if self.entry_date is None:
            return None
        return replace_timezone(as_datetime(self.entry_date), 'UTC')

    #: Internal ID
    id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4,
    )

    #: The title of the agenda item
    title: Mapped[str]

    #: number of the agenda item
    number: Mapped[str | None]

    #: business type of the agenda item
    political_business_type: Mapped[PoliticalBusinessType] = mapped_column(
        Enum(
            *POLITICAL_BUSINESS_TYPE.keys(),
            name='par_political_business_type',
        ),
    )

    #: status of the political business
    status: Mapped[PoliticalBusinessStatus | None] = mapped_column(
        Enum(
            *POLITICAL_BUSINESS_STATUS.keys(),
            name='par_political_business_status',
        ),
    )

    #: entry date of political business
    entry_date: Mapped[date | None]

    #: may have participants (Verfasser/Beteiligte) depending on the type
    participants: Mapped[list[PoliticalBusinessParticipation]] = (
        relationship(
            back_populates='political_business',
            order_by='desc(PoliticalBusinessParticipation.participant_type)',
        )
    )

    #: parliamentary groups (Fraktionen)
    parliamentary_groups: Mapped[list[RISParliamentaryGroup]] = (
        relationship(
            secondary=par_political_business_parliamentary_groups,
            back_populates='political_businesses',
            passive_deletes=True
        )
    )

    meeting_items: Mapped[list[MeetingItem]] = relationship(
        back_populates='political_business',
    )

    agenda_items: Mapped[list[MeetingItem]] = relationship(
        secondary='par_meeting_item_political_businesses',
        back_populates='political_businesses',
    )

    @hybrid_property
    def display_name(self) -> str:
        return f'{self.number} {self.title}' if self.number else self.title

    @display_name.inplace.expression
    @classmethod
    def _display_name_expression(cls) -> ColumnElement[str]:
        return func.concat(
            func.coalesce(cls.number, ''),
            case(
                (and_(cls.number.isnot(None), cls.number != ''), ' '),
                else_=''
            ),
            cls.title
        )

    def __repr__(self) -> str:
        return (f'<Political Business {self.number}, '
                f'{self.title}, {self.political_business_type}>')


class PoliticalBusinessParticipation(Base, ContentMixin):
    """ A participant of a political business, e.g. a parliamentarian. """

    __tablename__ = 'par_political_business_participants'

    #: Internal ID
    id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4,
    )

    #: The id of the political business
    political_business_id: Mapped[UUID] = mapped_column(
        ForeignKey('par_political_businesses.id'),
    )

    #: The id of the parliamentarian
    parliamentarian_id: Mapped[UUID] = mapped_column(
        ForeignKey('par_parliamentarians.id'),
    )

    #: the role of the parliamentarian in the political business
    participant_type: Mapped[str | None]

    #: the related political business
    political_business: Mapped[PoliticalBusiness] = relationship(
        back_populates='participants',
    )

    #: the related parliamentarian
    parliamentarian: Mapped[RISParliamentarian] = relationship(
        back_populates='political_businesses',
    )

    def __repr__(self) -> str:
        return (f'<Political Business Participation '
                f'{self.parliamentarian.title}, '
                f'{self.political_business.title}, '
                f'{self.participant_type}>')


class PoliticalBusinessCollection(
    GenericCollection[PoliticalBusiness, UUID],
    SearchableModelPagination[PoliticalBusiness]
):

    def __init__(
        self,
        request: OrgRequest,
        page: int = 0,
        term: str | None = None,
        status: Collection[PoliticalBusinessStatus] | None = None,
        types: Collection[PoliticalBusinessType] | None = None,
        years: Collection[int] | None = None,
    ) -> None:
        super().__init__(request.session)
        self.request = request
        self.page = page
        self.term = term
        self.status = {s for s in status if s is not None} if status else set()
        self.types = {t for t in types if t is not None} if types else set()
        self.years = {y for y in years if 1 <= y <= 9998} if years else set()
        self.batch_size = 20

    @property
    def q(self) -> str | None:
        return self.term

    @property
    def model_class(self) -> type[PoliticalBusiness]:
        return PoliticalBusiness

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, self.__class__)
            and self.page == other.page
        )

    @property
    def available_accesses(self) -> tuple[str, ...]:
        if self.request.is_manager:
            return ()
        if self.request.is_member:
            return ('member', 'mtan', 'public')
        return ('mtan', 'public')

    def is_listed(self, business: PoliticalBusiness) -> bool:
        accesses = self.available_accesses
        return not accesses or (
            business.access in accesses and business.published
        )

    def query(
        self,
        include_unlisted: bool = False,
    ) -> Query[PoliticalBusiness]:
        query = super().query()
        available_accesses = self.available_accesses

        if include_unlisted and available_accesses:
            available_accesses += ('secret', 'secret_mtan')

        if available_accesses:
            query = query.filter(or_(
                *(
                    PoliticalBusiness.meta['access'].astext == access
                    for access in available_accesses
                ),
                PoliticalBusiness.meta['access'].is_(None)
            ))

        if not self.request.is_manager:
            query = query.filter(PoliticalBusiness.published.is_(True))

        if self.term:
            language = self.request.locale
            if language_from_locale(language) == 'simple':
                language = 'simple'
            query = query.join(
                SearchIndex,
                SearchIndex.owner_id_uuid == PoliticalBusiness.id
            )
            query = query.filter(SearchIndex.data_vector.op('@@')(
                func.websearch_to_tsquery(language, self.term)
            ))

        if self.types:
            query = query.filter(
                PoliticalBusiness.political_business_type.in_(self.types)
            )

        if self.status:
            query = query.filter(
                PoliticalBusiness.status.in_(self.status)
            )

        if self.years:
            query = query.filter(
                or_(*[
                    and_(
                        PoliticalBusiness.entry_date.isnot(None),
                        PoliticalBusiness.entry_date >= date(year, 1, 1),
                        PoliticalBusiness.entry_date < date(year + 1, 1, 1),
                    )
                    for year in self.years
                ])
            )

        return query.order_by(self.model_class.entry_date.desc(),
                              self.model_class.title)

    def subset(self) -> Query[PoliticalBusiness]:
        return self.query()

    def page_by_index(self, index: int) -> Self:
        return self.__class__(
            self.request,
            term=self.term,
            page=index,
            status=self.status,
            types=self.types,
            years=self.years,
        )

    @property
    def page_index(self) -> int:
        return self.page

    def for_filter(
        self,
        status: PoliticalBusinessStatus | None = None,
        type: PoliticalBusinessType | None = None,
        year: int | None = None,
    ) -> Self:
        status_ = toggle(self.status, status)
        types = toggle(self.types, type)
        years = toggle(self.years, year)

        return self.__class__(
            self.request,
            page=0,
            term=self.term,
            status=status_,
            types=types,
            years=years,
        )

    def by_id(self, id: UUID) -> PoliticalBusiness | None:
        return self.query(include_unlisted=True).filter_by(id=id).first()

    def years_for_entries(self) -> list[int]:
        """ Returns a list of years for which there are entries in the db """

        year = func.extract('year', PoliticalBusiness.entry_date).label('year')
        years = (
            self.__class__(self.request)
            .query()
            .order_by(None)
            .with_entities(year)
            .filter(PoliticalBusiness.entry_date.isnot(None))
            .distinct()
            .order_by(year.desc())
        )

        # convert to a list of integers, remove duplicates, and sort
        return sorted({int(year[0]) for year in years}, reverse=True)

    def by_display_name(self, display_name: str) -> PoliticalBusiness | None:
        """ Returns the given political business by display name or None. """
        return (
            self.query()
            .filter(
                func.trim(PoliticalBusiness.display_name)
                == display_name.strip()
            )
            .first()
        )

    def by_parliamentarian(
        self,
        parliamentarian_id: UUID
    ) -> Query[PoliticalBusiness]:
        """ Returns political businesses by given parliamentarian id """
        return (
            self.query()
            .filter(PoliticalBusiness.participants.any(
                PoliticalBusinessParticipation.parliamentarian_id ==
                parliamentarian_id
            ))
            .order_by(
                PoliticalBusiness.entry_date.desc(),
                PoliticalBusiness.title
            )
        )


class PoliticalBusinessParticipationCollection(
    GenericCollection[PoliticalBusinessParticipation, UUID]
):

    def __init__(self, session: Session, active: bool | None = None):
        super().__init__(session)
        self.active = active

    @property
    def model_class(self) -> type[PoliticalBusinessParticipation]:
        return PoliticalBusinessParticipation

    def by_parliamentarian_id(
        self,
        parliamentarian_id: UUID
    ) -> Query[PoliticalBusinessParticipation]:
        return self.query().filter_by(parliamentarian_id=parliamentarian_id)

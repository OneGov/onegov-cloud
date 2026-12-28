from datetime import date
from sqlalchemy import or_
from sqlalchemy.orm import aliased
from sqlalchemy.orm import joinedload

from onegov.core.collection import GenericCollection
from onegov.pas.models import (
    Attendence,
    PASCommission,
    PASParliamentarian,
    PASParliamentarianRole,
    SettlementRun,
)


from typing import Any, Literal, TYPE_CHECKING, Self
if TYPE_CHECKING:
    from sqlalchemy.orm import Query, Session
    from onegov.pas.request import PasRequest
    from uuid import UUID


type SortKey = Literal['date', 'duration', 'parliamentarian', 'type']
type SortOrder = Literal['asc', 'desc']

SORT_KEYS: tuple[SortKey, ...] = (
    'date', 'duration', 'parliamentarian', 'type'
)
SORT_ORDERS: tuple[SortOrder, ...] = ('asc', 'desc')


class AttendenceCollection(GenericCollection[Attendence, 'UUID']):
    def __init__(
        self,
        session: Session,
        settlement_run_id: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        type: str | None = None,
        parliamentarian_id: str | None = None,
        commission_id: str | None = None,
        party_id: str | None = None,
        plenary_date: date | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
    ):
        super().__init__(session)
        self.settlement_run_id = settlement_run_id
        self.date_from = date_from
        self.date_to = date_to
        self.type = type
        self.parliamentarian_id = parliamentarian_id
        self.commission_id = commission_id
        self.party_id = party_id
        self.plenary_date = plenary_date
        self.sort_by: SortKey | None = None
        self.sort_order: SortOrder | None = None
        if sort_by in SORT_KEYS:
            self.sort_by = sort_by
            self.sort_order = (
                sort_order
                if sort_order in SORT_ORDERS else 'asc'
            )

    @property
    def model_class(self) -> type[Attendence]:
        return Attendence

    def query(self) -> Query[Attendence]:
        query = super().query()

        # Eagerly load related data to prevent N+1 queries
        query = query.options(
            joinedload(Attendence.parliamentarian),
            joinedload(Attendence.commission)
        )

        if self.settlement_run_id and self.settlement_run_id != 'all':
            settlement_run = self.session.get(
                SettlementRun,
                self.settlement_run_id
            )
            if settlement_run:
                query = query.filter(
                    Attendence.date >= settlement_run.start,
                    Attendence.date <= settlement_run.end,
                    )

        if self.date_from:
            query = query.filter(Attendence.date >= self.date_from)
        if self.date_to:
            query = query.filter(Attendence.date <= self.date_to)
        if self.type:
            query = query.filter(Attendence.type == self.type)
        if self.parliamentarian_id:
            query = query.filter(
                Attendence.parliamentarian_id == self.parliamentarian_id
            )
        if self.commission_id:
            query = query.filter(
                Attendence.commission_id == self.commission_id
            )
        if self.plenary_date:
            query = query.filter(
                Attendence.type == 'plenary',
                Attendence.date == self.plenary_date,
            )

        # Check for any overlap in party membership period
        if self.party_id:
            query = (
                query.join(Attendence.parliamentarian)
                .join(PASParliamentarian.roles)
                .filter(
                    PASParliamentarianRole.party_id == self.party_id,
                    or_(
                        PASParliamentarianRole.start.is_(None),
                        PASParliamentarianRole.start <= Attendence.date
                    ),
                    or_(
                        PASParliamentarianRole.end.is_(None),
                        PASParliamentarianRole.end >= Attendence.date
                    )
                )
            )

        return self.apply_sorting(query)

    def apply_sorting(self, query: Query[Attendence]) -> Query[Attendence]:
        if self.sort_by is None:
            return query.order_by(Attendence.date.desc())

        desc = self.sort_order == 'desc'

        def direction(column: Any) -> Any:
            return column.desc() if desc else column.asc()

        if self.sort_by == 'date':
            columns = [direction(Attendence.date)]
        elif self.sort_by == 'duration':
            columns = [direction(Attendence.duration)]
        elif self.sort_by == 'parliamentarian':
            parliamentarian = aliased(PASParliamentarian)
            query = query.outerjoin(
                parliamentarian,
                Attendence.parliamentarian_id == parliamentarian.id
            )
            columns = [
                direction(parliamentarian.last_name),
                direction(parliamentarian.first_name),
            ]
        else:
            commission = aliased(PASCommission)
            query = query.outerjoin(
                commission, Attendence.commission_id == commission.id
            )
            columns = [
                direction(Attendence.type),
                direction(commission.name).nulls_first(),
            ]

        return query.order_by(
            *columns, Attendence.date.desc(), Attendence.id
        )

    def for_sort(self, sort_by: SortKey) -> Self:
        """ Returns a copy sorted by the given key, toggling the order if
        the collection is already sorted by it.

        """
        sort_order: SortOrder = 'asc'
        if self.sort_by == sort_by and self.sort_order == 'asc':
            sort_order = 'desc'

        collection = self.for_filter(
            settlement_run_id=self.settlement_run_id or 'all',
            date_from=self.date_from,
            date_to=self.date_to,
            type=self.type,
            parliamentarian_id=self.parliamentarian_id,
            commission_id=self.commission_id,
            party_id=self.party_id,
            plenary_date=self.plenary_date,
        )
        collection.sort_by = sort_by
        collection.sort_order = sort_order
        return collection

    def for_filter(
        self,
        settlement_run_id: str | None = None,
        date_from: date | None = None,
        date_to: date | None = None,
        type: str | None = None,
        parliamentarian_id: str | None = None,
        commission_id: str | None = None,
        party_id: str | None = None,
        plenary_date: date | None = None,
    ) -> Self:
        return self.__class__(
            self.session,
            settlement_run_id=settlement_run_id,
            date_from=date_from,
            date_to=date_to,
            type=type,
            parliamentarian_id=parliamentarian_id,
            commission_id=commission_id,
            party_id=party_id,
            plenary_date=plenary_date,
            sort_by=self.sort_by,
            sort_order=self.sort_order,
        )

    def by_party(
        self,
        party_id: str,
        start_date: date,
        end_date: date
    ) -> Self:
        return self.for_filter(
            settlement_run_id=self.settlement_run_id,
            date_from=start_date,
            date_to=end_date,
            type=self.type,
            parliamentarian_id=self.parliamentarian_id,
            commission_id=self.commission_id,
            party_id=party_id,
            plenary_date=self.plenary_date,
        )

    def for_parliamentarian(
        self, parliamentarian_id: str
    ) -> Self:
        return self.for_filter(
            settlement_run_id=self.settlement_run_id,
            date_from=self.date_from,
            date_to=self.date_to,
            type=self.type,
            parliamentarian_id=parliamentarian_id,
            commission_id=self.commission_id,
            party_id=self.party_id,
            plenary_date=self.plenary_date,
        )

    def for_commission_president(
        self,
        parliamentarian_id: str,
        active_commission_ids: list[str]
    ) -> Query[Attendence]:
        """
        Returns attendances for a commission president:
        - Their own attendances
        - Attendances of members in commissions they preside over
        """
        query = self.query()
        return query.filter(
            (Attendence.parliamentarian_id == parliamentarian_id) |
            (Attendence.commission_id.in_(active_commission_ids))
        )

    def for_presided_commissions(
        self,
        commission_ids: list[UUID]
    ) -> Query[Attendence]:
        """Returns attendances booked on the given commissions only."""
        return self.query().filter(
            Attendence.commission_id.in_(commission_ids)
        )

    def query_for_current_user(
        self, request: PasRequest
    ) -> list[Attendence]:
        """Returns attendances filtered by the current user's role."""
        user = request.current_user

        if not request.is_parliamentarian:
            # Admins see all attendances
            return self.query().all()

        if not (user and hasattr(user, 'parliamentarian') and
                user.parliamentarian):
            return []

        parliamentarian = user.parliamentarian

        if user.role == 'commission_president':
            # Commission presidents see own + commission members' attendances
            # We have to check all but usually president of just one
            active_presidencies = [
                cm.commission_id
                for cm in parliamentarian.commission_memberships_on(
                    on_date=date.today(),
                    role='president',
                )
            ]

            if active_presidencies:
                return self.for_commission_president(
                    str(parliamentarian.id),
                    active_presidencies
                ).all()
            else:
                # Fallback to own attendances only
                return self.for_parliamentarian(
                    str(parliamentarian.id)
                ).query().all()
        else:
            # Regular parliamentarians see only their own attendances
            return self.for_parliamentarian(
                str(parliamentarian.id)
            ).query().all()

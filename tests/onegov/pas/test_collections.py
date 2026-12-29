from datetime import date
from freezegun import freeze_time
from onegov.pas.collections import AttendenceCollection
from onegov.pas.collections import ChangeCollection
from onegov.pas.collections import PASCommissionCollection
from onegov.pas.collections import LegislativePeriodCollection
from onegov.pas.collections import PASParliamentarianCollection
from onegov.pas.collections import PASParliamentarianRoleCollection
from onegov.pas.collections import PASParliamentaryGroupCollection
from onegov.pas.collections import PartyCollection
from onegov.pas.collections import RateSetCollection
from onegov.pas.collections import SettlementRunCollection
from onegov.user import UserCollection
from tests.onegov.pas.conftest import DummyApp


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.orm import Session



@freeze_time('2024-01-01')
def test_attendence_collection(session: Session) -> None:
    app: Any = DummyApp(session=session)
    parliamentarians = PASParliamentarianCollection(app)
    parliamentarian1 = parliamentarians.add(
        first_name='John', last_name='Doe'
    )
    parliamentarian2 = parliamentarians.add(
        first_name='Jane', last_name='Smith'
    )

    commissions = PASCommissionCollection(session)
    commission1 = commissions.add(name='Commission A')
    commission2 = commissions.add(name='Commission B')

    settlement_runs = SettlementRunCollection(session)
    settlement_run1 = settlement_runs.add(
        name='Run 2024-Q1',
        start=date(2024, 1, 1),
        end=date(2024, 3, 31),
        active=True,
    )
    settlement_run2 = settlement_runs.add(
        name='Run 2024-Q2',
        start=date(2024, 4, 1),
        end=date(2024, 6, 30),
        active=True,
    )

    attendences = AttendenceCollection(session)
    attendences.add(
        date=date(2024, 1, 1),
        duration=60,
        type='plenary',
        parliamentarian_id=parliamentarian1.id,
    )
    attendences.add(
        date=date(2024, 2, 15),
        duration=120,
        type='commission',
        parliamentarian_id=parliamentarian2.id,
        commission_id=commission1.id,
    )
    attendences.add(
        date=date(2024, 4, 10),
        duration=90,
        type='study',
        parliamentarian_id=parliamentarian1.id,
        commission_id=commission2.id,
    )

    # Test basic ordering
    assert [a.date for a in attendences.query()] == [
        date(2024, 4, 10),
        date(2024, 2, 15),
        date(2024, 1, 1),
    ]

    # Test settlement run filtering
    filtered = attendences.for_filter(
        settlement_run_id=str(settlement_run1.id)
    )
    assert [a.date for a in filtered.query()] == [
        date(2024, 2, 15),
        date(2024, 1, 1),
    ]

    # Test date filtering
    filtered = attendences.for_filter(date_from=date(2024, 2, 1))
    assert [a.date for a in filtered.query()] == [
        date(2024, 4, 10),
        date(2024, 2, 15),
    ]

    # Test type filtering
    filtered = attendences.for_filter(type='commission')
    assert [a.type for a in filtered.query()] == ['commission']

    # Test parliamentarian filtering
    filtered = attendences.for_filter(
        parliamentarian_id=str(parliamentarian1.id)
    )
    assert [a.parliamentarian.last_name for a in filtered.query()] == [
        'Doe',
        'Doe',
    ]

    # Test commission filtering
    filtered = attendences.for_filter(commission_id=str(commission1.id))
    assert [a.commission.name for a in filtered.query()] == [  # type: ignore[union-attr]
        'Commission A'
    ]

    # Test combined filtering
    filtered = attendences.for_filter(
        date_from=date(2024, 2, 1),
        date_to=date(2024, 3, 31),
        type='commission',
        parliamentarian_id=str(parliamentarian2.id),
        commission_id=str(commission1.id),
    )
    assert len(filtered.query().all()) == 1
    assert filtered.query().first().type == 'commission'  # type: ignore[union-attr]


def test_attendence_collection_sorting(session: Session) -> None:
    app: Any = DummyApp(session=session)
    parliamentarians = PASParliamentarianCollection(app)
    zora = parliamentarians.add(first_name='Zora', last_name='Abt')
    anna = parliamentarians.add(first_name='Anna', last_name='Zeller')
    beat = parliamentarians.add(first_name='Beat', last_name='Abt')

    commissions = PASCommissionCollection(session)
    finance = commissions.add(name='Finanzkommission')
    budget = commissions.add(name='Budgetkommission')

    attendences = AttendenceCollection(session)
    attendences.add(
        date=date(2024, 1, 1), duration=60, type='plenary',
        parliamentarian_id=anna.id,
    )
    attendences.add(
        date=date(2024, 3, 1), duration=240, type='commission',
        parliamentarian_id=zora.id, commission_id=finance.id,
    )
    attendences.add(
        date=date(2024, 2, 1), duration=30, type='commission',
        parliamentarian_id=beat.id, commission_id=budget.id,
    )

    def dates(collection: AttendenceCollection) -> list[int]:
        return [a.date.month for a in collection.query()]

    assert dates(attendences) == [3, 2, 1]

    by_date = attendences.for_sort('date')
    assert (by_date.sort_by, by_date.sort_order) == ('date', 'asc')
    assert dates(by_date) == [1, 2, 3]

    by_date_desc = by_date.for_sort('date')
    assert by_date_desc.sort_order == 'desc'
    assert dates(by_date_desc) == [3, 2, 1]
    assert by_date_desc.for_sort('date').sort_order == 'asc'
    assert by_date_desc.for_sort('duration').sort_order == 'asc'

    by_duration = attendences.for_sort('duration')
    assert [a.duration for a in by_duration.query()] == [30, 60, 240]
    by_duration = by_duration.for_sort('duration')
    assert [a.duration for a in by_duration.query()] == [240, 60, 30]

    by_name = attendences.for_sort('parliamentarian')
    assert [a.parliamentarian.title for a in by_name.query()] == [
        'Abt Beat', 'Abt Zora', 'Zeller Anna'
    ]
    by_name = by_name.for_sort('parliamentarian')
    assert [a.parliamentarian.title for a in by_name.query()] == [
        'Zeller Anna', 'Abt Zora', 'Abt Beat'
    ]

    by_type = attendences.for_sort('type')
    assert [
        (a.type, a.commission and a.commission.name)
        for a in by_type.query()
    ] == [
        ('plenary', None),
        ('commission', 'Budgetkommission'),
        ('commission', 'Finanzkommission'),
    ]

    # sorting is kept when filtering and combines with party joins
    filtered = by_name.for_filter(type='commission')
    assert filtered.sort_by == 'parliamentarian'
    assert [a.parliamentarian.title for a in filtered.query()] == [
        'Abt Zora', 'Abt Beat'
    ]

    # invalid values are ignored
    invalid = AttendenceCollection(
        session, sort_by='drop table', sort_order='sideways'
    )
    assert (invalid.sort_by, invalid.sort_order) == (None, None)
    assert dates(invalid) == [3, 2, 1]
    invalid = AttendenceCollection(
        session, sort_by='date', sort_order='sideways'
    )
    assert invalid.sort_order == 'asc'

def test_change_collection(session: Session) -> None:
    changes = ChangeCollection(session)
    changes.add(action='add', model='attendence')
    changes.add(action='edit', model='attendence')

    # ordering
    assert [c.action for c in changes.query()] == ['edit', 'add']


@freeze_time('2024-01-01')
def test_commission_collection(session: Session) -> None:
    commissions = PASCommissionCollection(session)
    commissions.add(name='c')
    commissions.add(name='b', end=date(2025, 1, 1))
    commissions.add(name='a', end=date(2023, 1, 1))

    # ordering
    assert [c.name for c in commissions.query()] == ['a', 'b', 'c']

    # filtering
    assert commissions.for_filter(active=True).query().count() == 2
    assert commissions.for_filter(active=False).query().count() == 1


@freeze_time('2024-01-01')
def test_legiaslative_period_collection(session: Session) -> None:
    periods = LegislativePeriodCollection(session)
    periods.add(name='b', start=date(2023, 1, 1), end=date(2025, 1, 1))
    periods.add(name='a', start=date(2021, 1, 1), end=date(2023, 1, 1))

    # ordering
    assert [c.name for c in periods.query()] == ['a', 'b']

    # filtering
    assert periods.for_filter(active=True).query().one().name == 'b'
    assert periods.for_filter(active=False).query().one().name == 'a'


@freeze_time('2024-01-01')
def test_parliamentarian_collection(session: Session) -> None:
    app: Any = DummyApp(session=session)
    parliamentarians = PASParliamentarianCollection(app)
    a = parliamentarians.add(
        first_name='a',
        last_name='b'
    )
    b = parliamentarians.add(
        first_name='b',
        last_name='b'
    )
    parliamentarians.add(
        first_name='c',
        last_name='c'
    )

    roles = PASParliamentarianRoleCollection(session)
    roles.add(parliamentarian_id=a.id)
    roles.add(parliamentarian_id=b.id, end=date(2023, 1, 1))

    # ordering
    assert [c.first_name for c in parliamentarians.query()] == ['a', 'b', 'c']

    # filtering
    assert parliamentarians.for_filter(active=True).query().count() == 2
    assert parliamentarians.for_filter(active=False).query().count() == 1


def test_parliamentarian_update_user_clears_source(session: Session) -> None:
    # disabling a parliamentarian's user must clear its source, otherwise a
    # user with a source (e.g. LDAP) can't be reactivated via the UI
    app: Any = DummyApp(session=session)
    parliamentarians = PASParliamentarianCollection(app)
    users = UserCollection(session)

    parl = parliamentarians.add(first_name='a', last_name='b')
    # an active user with a source, as an LDAP login would leave it
    user = users.add('a@a.a', 'pw', role='editor', active=True)
    user.source = 'ldap'
    user.source_id = 'a'
    parl.zg_username = 'a@a.a'
    session.flush()

    # removing the username disables the user
    parliamentarians.update_user(parl, None)

    disabled = users.by_username('a@a.a')
    assert disabled is not None
    assert disabled.active is False
    assert disabled.source is None
    assert disabled.source_id is None


@freeze_time('2024-01-01')
def test_parliamentarian_group_collection(session: Session) -> None:
    groups = PASParliamentaryGroupCollection(session)
    groups.add(name='c')
    groups.add(name='b', end=date(2025, 1, 1))
    groups.add(name='a', end=date(2023, 1, 1))

    # ordering
    assert [c.name for c in groups.query()] == ['a', 'b', 'c']

    # filtering
    assert groups.for_filter(active=True).query().count() == 2
    assert groups.for_filter(active=False).query().count() == 1


@freeze_time('2024-01-01')
def test_party_collection(session: Session) -> None:
    parties = PartyCollection(session)
    parties.add(name='c')
    parties.add(name='b', end=date(2025, 1, 1))
    parties.add(name='a', end=date(2023, 1, 1))

    # ordering
    assert [c.name for c in parties.query()] == ['a', 'b', 'c']

    # filtering
    assert parties.for_filter(active=True).query().count() == 2
    assert parties.for_filter(active=False).query().count() == 1


@freeze_time('2024-01-01')
def test_rate_set_collection(session: Session) -> None:
    rates = RateSetCollection(session)
    rates.add(year=2022)
    rates.add(year=2023)
    rates.add(year=2024)

    # ordering
    assert [r.year for r in rates.query()] == [2024, 2023, 2022]

    # filtering
    assert rates.for_filter(active=True).query().count() == 1
    assert rates.for_filter(active=False).query().count() == 2


def test_settlement_run_collection(session: Session) -> None:
    runs = SettlementRunCollection(session)
    runs.add(
        name='c',
        start=date(2022, 1, 1),
        end=date(2022, 2, 2),
        active=False
    )
    runs.add(
        name='b',
        start=date(2023, 1, 1),
        end=date(2023, 2, 2),
        active=False
    )
    runs.add(
        name='a',
        start=date(2024, 1, 1),
        end=date(2024, 2, 2),
        active=True
    )

    # ordering
    assert [r.name for r in runs.query()] == ['a', 'b', 'c']

    # filtering
    assert runs.for_filter(active=True).query().count() == 1
    assert runs.for_filter(active=False).query().count() == 2

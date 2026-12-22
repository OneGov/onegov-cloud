from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from onegov.core.utils import Bunch
from onegov.org.pricing_schemes.horw import HorwAulaZentrum
from onegov.org.pricing_schemes.horw import HorwAussensportanlagen
from onegov.org.pricing_schemes.horw import HorwHorwerhalle
from onegov.org.pricing_schemes.horw import HorwSaalEgli
from onegov.org.pricing_schemes.horw import HorwVillaKraemerstein
from uuid import uuid4


from typing import Any

# rows indexed by (0/2 non-profit/profit) + (0/1 without/with wirtschaft):
# each row is (two_hours, half_day, full_day)
TABLE = [
    [Decimal(10), Decimal(20), Decimal(30)],  # non-profit, no wirtschaft
    [Decimal(11), Decimal(21), Decimal(31)],  # non-profit, wirtschaft
    [Decimal(12), Decimal(22), Decimal(32)],  # profit, no wirtschaft
    [Decimal(13), Decimal(23), Decimal(33)],  # profit, wirtschaft
]


def _reservation(start: datetime, end: datetime, data: Any = None) -> Any:
    payload = {'horw_horwerhalle_price_table': TABLE}
    if data:
        payload.update(data)
    return Bunch(data=payload, start=start, end=end, id=uuid4())


def _resource(content: Any = None) -> Any:
    return Bunch(content=content or {})


def _price(reservation: Any, submission: Any, resource: Any = None) -> Any:
    return HorwHorwerhalle.reservation_unit_price(
        reservation, resource or _resource(), submission)


def test_no_submission_data() -> None:
    start = datetime(2021, 1, 4, 10)
    assert _price(
        _reservation(start, start + timedelta(hours=1)), None) is None


def test_profit_two_hours() -> None:
    start = datetime(2021, 1, 4, 10)  # Monday
    end = start + timedelta(hours=1)
    assert _price(_reservation(start, end), {}) == Decimal(12)


def test_profit_with_wirtschaft() -> None:
    start = datetime(2021, 1, 4, 10)
    end = start + timedelta(hours=1)
    submission = {'mit_wirtschaft': 'Ja'}
    assert _price(_reservation(start, end), submission) == Decimal(13)


def test_nonprofit_weekday_is_free() -> None:
    start = datetime(2021, 1, 4, 10)  # Monday (weekday < 5)
    end = start + timedelta(hours=1)
    submission = {'horwer_non_profit_organisation': 'Ja'}
    assert _price(_reservation(start, end), submission) is None


def test_full_day_on_weekend() -> None:
    start = datetime(2021, 1, 9, 10)  # Saturday
    end = start + timedelta(hours=6)
    assert _price(_reservation(start, end), {}) == Decimal(32)


def test_half_day_table_from_resource() -> None:
    start = datetime(2021, 1, 9, 10)  # Saturday
    end = start + timedelta(hours=3)
    reservation = Bunch(data={}, start=start, end=end, id=uuid4())
    resource = _resource({'horw_horwerhalle_price_table': TABLE})
    assert _price(reservation, {}, resource) == Decimal(22)


def test_horwerhalle_duration_boundaries() -> None:
    start = datetime(2021, 1, 9, 10)  # Saturday

    def price(hours: float) -> Any:
        end = start + timedelta(hours=hours, microseconds=-1)
        return _price(_reservation(start, end), {})

    assert price(2) == Decimal(12)
    assert price(2.25) == Decimal(22)
    assert price(5) == Decimal(22)
    assert price(5.25) == Decimal(32)


def test_villa_kraemerstein_duration_boundaries() -> None:
    table = [
        [Decimal(i * 10 + j) for j in range(6)]
        for i in range(1, 5)
    ]
    resource = _resource({'horw_villa_kraemerstein_price_table': table})
    submission = {
        'horwer_organisation_oder_in_horw_wohnhafte_privatperson': 'Ja'
    }

    def price(start: datetime, hours: float) -> Any:
        reservation = Bunch(
            data={},
            start=start,
            end=start + timedelta(hours=hours, microseconds=-1),
            id=uuid4()
        )
        return HorwVillaKraemerstein.reservation_unit_price(
            reservation,  # type: ignore[arg-type]
            resource,
            submission
        )

    friday = datetime(2021, 1, 8, 10)
    assert price(friday, 2) == Decimal(10)
    assert price(friday, 3) == Decimal(10)
    assert price(friday, 3.25) == Decimal(11)
    assert price(friday, 5) == Decimal(11)
    assert price(friday, 5.25) == Decimal(12)

    saturday = datetime(2021, 1, 9, 10)
    assert price(saturday, 3) == Decimal(13)
    assert price(saturday, 3.25) == Decimal(14)
    assert price(saturday, 5) == Decimal(14)
    assert price(saturday, 5.25) == Decimal(15)


def test_aussensportanlagen_duration_boundaries() -> None:
    table = [
        [Decimal(100), Decimal(200), Decimal(300)],  # non-profit
        [Decimal(110), Decimal(210), Decimal(310)],  # non-profit, wirtschaft
        [Decimal(120), Decimal(220), Decimal(320)],  # profit
        [Decimal(130), Decimal(230), Decimal(330)],  # profit, wirtschaft
    ]
    resource = _resource({'horw_aussensportanlagen_price_table': table})

    def price(start: datetime, hours: float) -> Any:
        reservation = Bunch(
            data={},
            start=start,
            end=start + timedelta(hours=hours, microseconds=-1),
            id=uuid4()
        )
        return HorwAussensportanlagen.reservation_unit_price(
            reservation,  # type: ignore[arg-type]
            resource,
            {}
        )

    # on a weekday the profit price is reduced by a fixed discount
    # that depends on the duration (40 / 80 / 160)
    friday = datetime(2021, 1, 8, 10)
    assert price(friday, 2) == Decimal(80)
    assert price(friday, 2.25) == Decimal(140)
    assert price(friday, 5) == Decimal(140)
    assert price(friday, 5.25) == Decimal(160)

    saturday = datetime(2021, 1, 9, 10)
    assert price(saturday, 2) == Decimal(120)
    assert price(saturday, 2.25) == Decimal(220)
    assert price(saturday, 5) == Decimal(220)
    assert price(saturday, 5.25) == Decimal(320)


def test_aula_zentrum_duration_boundaries() -> None:
    start = datetime(2021, 1, 8, 10)  # Friday
    submission = {
        'horwer_non_profit_organisation': 'Ja',
        'dauerbelegung': 'Nein',
        'inkl_foyer': 'Ja',
    }

    def price(hours: float) -> Any:
        reservation = Bunch(
            data={},
            start=start,
            end=start + timedelta(hours=hours, microseconds=-1),
            id=uuid4()
        )
        return HorwAulaZentrum.reservation_unit_price(
            reservation,  # type: ignore[arg-type]
            _resource(),
            submission
        )

    assert price(2) == Decimal(220)
    assert price(2.25) == Decimal(260)
    assert price(5) == Decimal(260)
    assert price(5.25) == Decimal(320)


def test_saal_egli_duration_boundaries() -> None:
    start = datetime(2021, 1, 8, 10)  # Friday
    submission = {
        'kategorie': (
            'Horwer Non-Profit-Organisation oder Horwer Non-Profit-Verein'
        ),
        'raumlichkeiten_und_anlagen': 'Saal Egli mit Foyer',
    }

    def price(hours: float) -> Any:
        reservation = Bunch(
            data={},
            start=start,
            end=start + timedelta(hours=hours, microseconds=-1),
            id=uuid4()
        )
        return HorwSaalEgli.reservation_unit_price(
            reservation,  # type: ignore[arg-type]
            _resource(),
            submission
        )

    assert price(2) == Decimal(30)
    assert price(2.25) == Decimal(50)
    assert price(5) == Decimal(50)
    assert price(5.25) == Decimal(80)


def test_saal_egli_outdated_category_has_no_price() -> None:
    start = datetime(2021, 1, 8, 10)  # Friday
    reservation = Bunch(
        data={},
        start=start,
        end=start + timedelta(hours=2, microseconds=-1),
        id=uuid4()
    )
    submission = {
        'kategorie': 'Horwer Non-Profit-Organisationen (Vereine)',
        'raumlichkeiten_und_anlagen': 'Saal Egli mit Foyer',
    }
    assert HorwSaalEgli.reservation_unit_price(
        reservation,  # type: ignore[arg-type]
        _resource(),
        submission
    ) is None

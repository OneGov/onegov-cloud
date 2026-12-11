import pytest

from io import BytesIO
from onegov.core.utils import module_path
from onegov.election_day.formats.imports.common import load_csv
from onegov.election_day.formats.imports.common import convert_ech_domain
from onegov.election_day.formats.imports.common import is_expats
from onegov.election_day.formats.imports.common import expats_hint_errors
from onegov.election_day.models import Canton, Municipality
from xsdata_ech.e_ch_0155_5_0 import DomainOfInfluenceType
from xsdata_ech.e_ch_0155_5_0 import DomainOfInfluenceTypeType


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from tests.onegov.election_day.conftest import TestApp


def test_load_csv() -> None:
    result = load_csv(BytesIO(), 'text/plain', [])
    assert result[1] is not None
    assert result[1].error == 'The csv/xls/xlsx file is empty.'

    result = load_csv(BytesIO(''.encode('utf-8')), 'text/plain', [])
    assert result[1] is not None
    assert result[1].error == 'The csv/xls/xlsx file is empty.'

    result = load_csv(BytesIO('a,b,d'.encode('utf-8')), 'text/plain', ['c'])
    assert result[1] is not None
    assert 'Missing columns' in result[1].error

    result = load_csv(BytesIO('a,a,b'.encode('utf-8')), 'text/plain', ['a'])
    assert result[1] is not None
    assert result[1].error == 'Some column names appear twice.'

    result = load_csv(BytesIO('<html />'.encode('utf-8')), 'text/plain', ['a'])
    assert result[1] is not None
    assert result[1].error == 'Not a valid csv/xls/xlsx file.'

    result = load_csv(BytesIO('a,b\n1,2'.encode('utf-8')), 'text/plain', ['a'])
    assert result[1] is None


@pytest.mark.parametrize("excel_file", [
    module_path('tests.onegov.election_day', 'fixtures/wb_v1.xls'),
    module_path('tests.onegov.election_day', 'fixtures/wb_v2.xls'),
    module_path('tests.onegov.election_day', 'fixtures/wb_v3.xls'),
    module_path('tests.onegov.election_day', 'fixtures/wb_v1.xlsx'),
    module_path('tests.onegov.election_day', 'fixtures/wb_v2.xlsx'),
    module_path('tests.onegov.election_day', 'fixtures/wb_v3.xlsx'),
])
def test_load_csv_excel(
    election_day_app_zg: TestApp,
    excel_file: str
) -> None:

    with open(excel_file, 'rb') as f:
        csv, error = load_csv(f, 'application/excel', ['A'])
    assert not error
    assert csv is not None
    assert [(line.a, line.b) for line in csv.lines] == [('1', '2')]


@pytest.mark.parametrize("excel_file", [
    module_path('tests.onegov.election_day', 'fixtures/wb_error_v1.xls'),
    module_path('tests.onegov.election_day', 'fixtures/wb_error_v1.xlsx'),
    module_path('tests.onegov.election_day', 'fixtures/wb_error_v2.xls'),
    module_path('tests.onegov.election_day', 'fixtures/wb_error_v2.xlsx'),
])
def test_load_csv_excel_invalid(
    election_day_app_zg: TestApp,
    excel_file: str
) -> None:
    with open(excel_file, 'rb') as f:
        csv, error = load_csv(f, 'application/excel', ['A'])
    assert error is not None
    assert error.error == 'The xls/xlsx file contains unsupported cells.'


def test_load_csv_errors(election_day_app_zg: TestApp) -> None:
    csv, error = load_csv(
        BytesIO('A,B\n1,2\n'.encode('utf-8')), 'text/plain', ['A']
    )
    assert error is None

    csv, error = load_csv(
        BytesIO('abcd'.encode('utf-8')), 'text/plain', ['A']
    )
    assert error is not None
    assert error.error == 'Not a valid csv/xls/xlsx file.'

    csv, error = load_csv(
        BytesIO('A,B\n1,2\n'.encode('utf-8')), 'text/plain', ['D']
    )
    assert error is not None
    assert 'Missing columns' in error.error

    csv, error = load_csv(
        BytesIO('A,A\n1,2\n'.encode('utf-8')), 'text/plain', ['A']
    )
    assert error is not None
    assert error.error == 'Some column names appear twice.'

    csv, error = load_csv(
        BytesIO('A,B\n\n\n1,2\n'.encode('utf-8')), 'text/plain', ['A']
    )
    assert error is not None
    assert error.error == 'The file contains an empty line.'

    csv, error = load_csv(
        BytesIO(''.encode('utf-8')), 'text/plain', ['A']
    )
    assert error is not None
    assert error.error == 'The csv/xls/xlsx file is empty.'

    csv, error = load_csv(
        BytesIO('a_a,aa_\n1,2\n'.encode('utf-8')), 'text/plain', ['aaa']
    )
    assert error is not None
    assert 'Could not find the expected columns' in error.error

    csv, error = load_csv(
        BytesIO('A,B\n1,2\n'.encode('utf-8')), 'application/excel', ['A']
    )
    assert error is not None
    assert error.error == 'Not a valid xls/xlsx file.'


def _doi(
    type_value: str,
    identification: str | None = None
) -> DomainOfInfluenceType:
    doi = DomainOfInfluenceType()
    doi.domain_of_influence_type = DomainOfInfluenceTypeType[type_value]
    doi.domain_of_influence_identification = identification
    return doi


def test_convert_ech_domain() -> None:
    canton = Canton(name='Kanton Zug', canton='zg')
    municipality = Municipality(
        name='Baar', canton='zg', canton_name='Kanton Zug', municipality='1701'
    )
    entities = {
        3231: {'name': 'Au (SG)', 'district': 'Rheintal'},
        3232: {'name': 'Berneck', 'district': 'Rheintal'},
        3427: {'name': 'Wil (SG)', 'district': 'Wil'},
    }

    assert convert_ech_domain(_doi('CH'), canton, entities) == (
        True,
        'federation',
        '',
    )
    assert convert_ech_domain(_doi('CT'), canton, entities) == (
        True,
        'canton',
        '',
    )

    # BZ: segment resolved from member municipalities (counting circles)
    assert convert_ech_domain(
        _doi('BZ'), canton, entities, [3231, 3232]) == (
            True, 'district', 'Rheintal'
    )
    # spanning districts -> none
    assert convert_ech_domain(
        _doi('BZ'), canton, entities, [3231, 3427]) == (
            True, 'none', ''
    )
    # unknown or no members -> none
    assert convert_ech_domain(
        _doi('BZ'), canton, entities, [9999]) == (
            True, 'none', ''
    )
    assert convert_ech_domain(_doi('BZ'), canton, entities) == (
        True,
        'none',
        '',
    )

    # canton principal: segment comes from entities dict
    assert convert_ech_domain(
        _doi('MU', '3231'), canton, entities) == (
            True, 'municipality', 'Au (SG)'
    )
    assert convert_ech_domain(
        _doi('MU', '9999'), canton, entities) == (
            True, 'municipality', ''
    )
    # municipality principal: segment is always empty
    assert convert_ech_domain(
        _doi('MU', '3231'), municipality, entities) == (
            True,
            'municipality',
            '',
    )

    assert convert_ech_domain(_doi('AN'), canton, entities) == (
        True,
        'none',
        '',
    )
    assert convert_ech_domain(_doi('SK'), canton, entities) == (
        True,
        'none',
        '',
    )

    for unknown in ('OG', 'KI', 'KO', 'SC'):
        supported, domain, segment = convert_ech_domain(
            _doi(unknown), canton, entities
        )
        assert supported is False
        assert domain == 'none'
        assert segment == ''


def test_is_expats(caplog: pytest.LogCaptureFixture) -> None:
    # real BFS municipality ids (highest in our static data is 6831)
    assert not is_expats(1)
    assert not is_expats(2701)  # Basel-Stadt
    assert not is_expats(6831)

    # known expats / Auslandschweizer counting circle ids
    assert is_expats(9170)  # sg
    assert is_expats(8999)  # bs
    assert is_expats(9999)  # bs
    assert is_expats(9200)  # tg
    assert is_expats(19010)
    assert is_expats(19260)

    # a listed id must not emit a hint
    caplog.clear()
    assert is_expats(8999)
    assert not caplog.records

    # a real municipality id must not emit a hint
    caplog.clear()
    assert not is_expats(6831)
    assert not caplog.records

    # unlisted id logs a dev hint when no collector
    caplog.clear()
    assert not is_expats(12345)
    assert any('12345' in r.message for r in caplog.records)


def test_is_expats_collects_hints() -> None:
    hints: set[int] = set()

    # listed and real ids are never collected
    assert is_expats(9170, hints) is True
    assert is_expats(6831, hints) is False
    assert hints == set()

    # unlisted ids collected (deduped), not logged
    assert is_expats(12345, hints) is False
    assert is_expats(12345, hints) is False
    assert is_expats(23456, hints) is False
    assert hints == {12345, 23456}


def test_expats_hint_errors() -> None:
    errors = expats_hint_errors({23456, 12345}, filename='results.csv')

    # sorted errors that name the id and the file
    assert all(e.filename == 'results.csv' for e in errors)
    assert '12345' in errors[0].error.interpolate()  # type: ignore[attr-defined]
    assert '23456' in errors[1].error.interpolate()  # type: ignore[attr-defined]

    assert expats_hint_errors(set()) == []


# real bfs ids: district members + one from another district
@pytest.mark.parametrize('canton_id,district,ids,other_id', [
    ('sg', 'Rheintal', [3231, 3232], 3201),
    ('bl', 'Arlesheim', [2761, 2762], 2781),
    ('gr', 'Albula', [3506, 3513], 3551),
    ('sz', 'Einsiedeln', [1301], 1311),
    ('tg', 'Arbon', [4401, 4406], 4471),
])
def test_convert_ech_domain_bz_districts(
    canton_id: str,
    district: str,
    ids: list[int],
    other_id: int,
) -> None:
    canton = Canton(name=canton_id.upper(), canton=canton_id)
    entities = canton.entities[max(canton.entities)]

    # single district -> that district
    assert convert_ech_domain(_doi('BZ'), canton, entities, ids) == (
        True, 'district', district
    )
    # spanning districts -> none
    assert convert_ech_domain(
        _doi('BZ'), canton, entities, [*ids, other_id]) == (True, 'none', '')
    # unknown or no members -> none
    assert convert_ech_domain(_doi('BZ'), canton, entities, [99999]) == (
        True, 'none', ''
    )
    assert convert_ech_domain(_doi('BZ'), canton, entities) == (
        True, 'none', ''
    )


# flat cantons (no districts) -> none
@pytest.mark.parametrize('canton_id,ids', [
    ('zg', [1701, 1702]),
    ('bs', [2701, 2702]),
])
def test_convert_ech_domain_bz_without_districts(
    canton_id: str,
    ids: list[int],
) -> None:
    canton = Canton(name=canton_id.upper(), canton=canton_id)
    entities = canton.entities[max(canton.entities)]
    assert convert_ech_domain(_doi('BZ'), canton, entities, ids) == (
        True, 'none', ''
    )

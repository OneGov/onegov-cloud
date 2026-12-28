import csv
import transaction

from datetime import date
from decimal import Decimal
from io import BytesIO
from io import StringIO
from onegov.pas.collections import PASParliamentarianCollection
from onegov.pas.collections.commission import PASCommissionCollection
from onegov.pas.models import (
    Attendence,
    PASCommissionMembership,
    PASParliamentarian,
    PASParliamentarianRole,
    Party,
    RateSet
)
from onegov.pas.models.commission import PASCommission
from onegov.pas.models.settlement_run import SettlementRun
from onegov.user import UserCollection
from openpyxl import load_workbook


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from tests.shared import Client
    from .conftest import TestPasApp


def test_export_xlsx(client: Client[TestPasApp]) -> None:

    client.login_admin()
    session = client.app.session()

    transaction.begin()
    # Setup test data
    rate_set = RateSet(
        year=2024,
        cost_of_living_adjustment=Decimal('2.0'),  # 2%
        plenary_none_member_halfday=Decimal('100.03'),
        commission_normal_member_initial=Decimal('50'),
        study_normal_member_halfhour=Decimal('20'),
        shortest_all_member_halfhour=Decimal('15')
    )
    session.add(rate_set)

    parliamentarian1 = PASParliamentarian(
        first_name='Peter',
        last_name='Muster',
        gender='male',
        personnel_number='PN123'
    )
    parliamentarian2 = PASParliamentarian(
        first_name='Petra',
        last_name='Musterfrau',
        gender='female',
        personnel_number='PN456'
    )
    session.add_all([parliamentarian1, parliamentarian2])

    party = Party(name='Test Party')
    session.add(party)

    role1 = PASParliamentarianRole(
        parliamentarian=parliamentarian1,
        role='member',
        party=party,
        start=date(2024, 1, 1)
    )
    role2 = PASParliamentarianRole(
        parliamentarian=parliamentarian2,
        role='member',
        party=party,
        start=date(2024, 1, 1)
    )
    session.add_all([role1, role2])

    commission = PASCommission(name='Finance Commission', type='normal')
    session.add(commission)

    attendances = [
        Attendence(
            parliamentarian=parliamentarian1,
            date=date(2024, 1, 10),
            duration=205,
            type='plenary',
        ),
        Attendence(
            parliamentarian=parliamentarian1,
            date=date(2024, 1, 11),
            duration=205,
            type='plenary',
        ),
        Attendence(
            parliamentarian=parliamentarian1, date=date(2024, 1, 15),
            duration=120, type='commission', commission=commission
        ),
        Attendence(
            parliamentarian=parliamentarian2, date=date(2024, 2, 5),
            duration=60, type='study', commission=commission
        ),
        Attendence(
            parliamentarian=parliamentarian2,
            date=date(2024, 2, 10),
            duration=30,
            type='shortest',
            commission=commission,
        ),
    ]
    session.add_all(attendances)

    settlement_run = SettlementRun(
        name='Q1 2024',
        start=date(2024, 1, 1),
        end=date(2024, 3, 31),
        active=True
    )
    session.add(settlement_run)
    transaction.commit()

    settl_id = session.query(SettlementRun).with_entities(
        SettlementRun.id).scalar()
    # Navigate to the settlement run page and click the export link
    page = client.get('/settlement-runs')
    page = client.get(f'/settlement-run/{settl_id}')
    assert page.status_code == 200

    export_link = page.pyquery(
        'a:contains("Abschlussliste (XLSX)")').attr('href')
    response = client.get(export_link)

    assert response.status_code == 200
    workbook = load_workbook(BytesIO(response.body), data_only=True)
    overview = workbook['Übersicht']
    details = workbook['Details']
    assert Decimal(str(overview.cell(row=2, column=6).value)) == Decimal(
        '200.10'
    )
    plenary_rows = [
        row
        for row in details.iter_rows(min_row=2, values_only=True)
        if row[0] in ('10.01.2024', '11.01.2024')
    ]
    assert [Decimal(str(row[8])) for row in plenary_rows] == [
        Decimal('100.05'),
        Decimal('100.05'),
    ]
    overview_rows = {
        row[0]: row for row in overview.iter_rows(min_row=2, values_only=True)
    }
    assert overview_rows['Musterfrau'][6] == 90
    assert Decimal(str(overview_rows['Musterfrau'][7])) == Decimal('55')

    details_rows = list(details.iter_rows(min_row=2, values_only=True))
    details_base_total = sum(
        (Decimal(str(row[8])) for row in details_rows),
        Decimal('0'),
    )
    overview_base_total = sum(
        (
            Decimal(str(row[5] or 0))
            + Decimal(str(row[7] or 0))
            + Decimal(str(row[8] or 0))
            for row in overview_rows.values()
        ),
        Decimal('0'),
    )
    assert overview_base_total == details_base_total

    export_link = page.pyquery(
        'a:contains("Buchungen Abrechnungslauf (Kontrollliste)")'
    ).attr('href')
    response = client.get(export_link)

    assert response.status_code == 200
    workbook = load_workbook(BytesIO(response.body), data_only=True)
    worksheet = workbook['Buchungen Abrechnungslauf']
    assert [worksheet.cell(row=row, column=7).value for row in (2, 3)] == [
        3.42,
        3.42,
    ]
    assert [worksheet.cell(row=row, column=8).value for row in (2, 3)] == [
        100.05,
        100.05,
    ]
    assert [worksheet.cell(row=row, column=9).value for row in (2, 3)] == [
        102.05,
        102.05,
    ]
    control_rows = list(worksheet.iter_rows(min_row=2, values_only=True))
    assert list(worksheet.values)[0] == (
        'Datum',
        'Person',
        'Partei',
        'Wahlkreis',
        'Art der Buchung',
        'Kommissionsname',
        'Wert',
        'CHF',
        'CHF + TZ',
    )
    assert [row[4:6] for row in control_rows] == [
        ('Plenarsitzung', None),
        ('Plenarsitzung', None),
        ('Kommissionssitzung', 'Finance Commission'),
        ('Aktenstudium', 'Finance Commission'),
        ('Kürzestsitzung', 'Finance Commission'),
    ]
    assert len(control_rows) == len(details_rows)
    assert (
        sum(
            (Decimal(str(row[7])) for row in control_rows),
            Decimal('0'),
        )
        == details_base_total
    )

    export_link = page.pyquery('a:contains("KR-Entschädigungen (CSV)")').attr(
        'href'
    )
    response = client.get(export_link)

    assert response.status_code == 200
    fibu_rows = list(
        csv.reader(
            StringIO(response.body.decode('utf-8-sig')),
            delimiter=';',
        )
    )
    assert len(fibu_rows) == len(control_rows)
    assert sum(row[2] == '2421' for row in fibu_rows) == 1
    assert sum(
        (Decimal(row[12]) for row in fibu_rows),
        Decimal('0'),
    ) == sum(
        (Decimal(str(row[8])) for row in control_rows),
        Decimal('0'),
    )


def test_settlement_run_warns_about_missing_payroll_numbers(
    client: Client[TestPasApp],
) -> None:

    client.login_admin()
    session = client.app.session()

    transaction.begin()
    complete = PASParliamentarian(
        first_name='Peter',
        last_name='Komplett',
        gender='male',
        personnel_number='PN123',
        contract_number='C123',
    )
    incomplete = PASParliamentarian(
        first_name='Petra',
        last_name='Unvollständig',
        gender='female',
        personnel_number='PN456',
    )
    unpaid = PASParliamentarian(
        first_name='Paul',
        last_name='Ohnesitzung',
        gender='male',
    )
    session.add_all([complete, incomplete, unpaid])
    session.add_all(
        [
            PASParliamentarianRole(
                parliamentarian=p, role='member', start=date(2024, 1, 1)
            )
            for p in (complete, incomplete, unpaid)
        ]
    )
    session.add_all(
        [
            Attendence(
                parliamentarian=p,
                date=date(2024, 1, 10),
                duration=205,
                type='plenary',
            )
            for p in (complete, incomplete)
        ]
    )
    session.add(
        SettlementRun(
            name='Q1 2024',
            start=date(2024, 1, 1),
            end=date(2024, 3, 31),
            active=True,
        )
    )
    transaction.commit()

    settl_id = (
        session.query(SettlementRun).with_entities(SettlementRun.id).scalar()
    )
    page = client.get(f'/settlement-run/{settl_id}')

    warning = page.pyquery('#panel-excel-exports .missing-payroll-numbers')
    assert 'Personalnummer oder Vertragsnummer' in warning.text()
    assert [a.text for a in warning.find('a')] == ['Unvollständig Petra']
    assert not page.pyquery('#panel-pdf-exports .missing-payroll-numbers')


def test_attendences_xlsx_export_commission_president(
    client: Client[TestPasApp],
) -> None:
    session = client.app.session()
    session.add_all([
        SettlementRun(
            name='2024',
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
            active=True,
            closed=False,
        ),
        SettlementRun(
            name='2023',
            start=date(2023, 1, 1),
            end=date(2023, 12, 31),
            active=False,
            closed=True,
        ),
    ])
    people = PASParliamentarianCollection(client.app)
    president = people.add(
        first_name='Alice',
        last_name='President',
        email_primary='alice@example.org',
        zg_username='zgalice',
    )
    member = people.add(
        first_name='Bob',
        last_name='Member',
        email_primary='bob@example.org',
        zg_username='zgbob',
    )
    commissions = PASCommissionCollection(session)
    own = commissions.add(name='Finanzkommission')
    other = commissions.add(name='Bildungskommission')
    for person in (president, member):
        for commission in (own, other):
            session.add(
                PASCommissionMembership(
                    parliamentarian_id=person.id,
                    commission_id=commission.id,
                    role=(
                        'president'
                        if person == president and commission == own
                        else 'member'
                    ),
                )
            )

    def attend(
        person: PASParliamentarian,
        commission: PASCommission | None,
        day: date,
        duration: str = '120',
    ) -> None:
        session.add(
            Attendence(
                parliamentarian=person,
                commission=commission,
                date=day,
                duration=Decimal(duration),
                type='commission' if commission else 'plenary',
            )
        )

    attend(member, own, date(2024, 6, 1), '90')
    attend(president, own, date(2024, 6, 1), '90')
    attend(member, other, date(2024, 6, 2))
    attend(president, other, date(2024, 6, 2))
    attend(president, None, date(2024, 6, 3))
    attend(member, own, date(2023, 6, 1))

    for username, role in (
        ('zgalice', 'commission_president'),
        ('zgbob', 'parliamentarian'),
    ):
        user = UserCollection(session).by_username(username)
        assert user is not None
        user.role = role
        user.password = 'test'
        user.active = True
    own_id = own.id.hex
    other_id = other.id.hex
    transaction.commit()

    def rows(url: str) -> list[tuple[Any, ...]]:
        response = client.get(url)
        assert response.content_type == (
            'application/vnd.openxmlformats-officedocument'
            '.spreadsheetml.sheet'
        )
        sheet = load_workbook(BytesIO(response.body)).active
        assert sheet is not None
        return list(sheet.iter_rows(values_only=True))

    client.login('zgalice', 'test')
    page = client.get('/attendences')
    response = page.click(r'Excel Export \(mit Filter\)')
    sheet = load_workbook(BytesIO(response.body)).active
    assert sheet is not None
    data = list(sheet.iter_rows(values_only=True))
    assert data[0] == (
        'Datum', 'Person', 'Partei', 'Wahlkreis', 'Art der Buchung',
        'Kommissionsname', 'Dauer (h)', 'Wert', 'Abschluss',
    )
    assert data[1:] == [
        ('01.06.2024', 'Member Bob', None, None, 'Kommissionssitzung',
         'Finanzkommission', 1.5, 1.5, 'Nein'),
        ('01.06.2024', 'President Alice', None, None,
         'Kommissionssitzung', 'Finanzkommission', 1.5, 1.5, 'Nein'),
    ]

    # all runs include older bookings, but never other commissions
    names = {row[5] for row in rows(
        '/attendences/xlsx?settlement_run_id=all'
    )[1:]}
    assert names == {'Finanzkommission'}
    assert len(rows('/attendences/xlsx?settlement_run_id=all')) == 4
    assert rows(
        f'/attendences/xlsx?settlement_run_id=all&commission_id={other_id}'
    ) == [data[0]]
    assert len(rows(
        f'/attendences/xlsx?settlement_run_id=all&commission_id={own_id}'
    )) == 4
    assert rows('/attendences/xlsx?type=plenary') == [data[0]]

    client.logout()
    client.login('zgbob', 'test')
    page = client.get('/attendences')
    assert 'Excel-Export' not in page
    client.get('/attendences/xlsx', status=403)

    client.logout()
    client.login_admin()
    page = client.get('/attendences')
    response = page.click(r'Excel Export \(mit Filter\)')
    sheet = load_workbook(BytesIO(response.body)).active
    assert sheet is not None
    assert len(list(sheet.iter_rows(values_only=True))) == 6
    assert len(rows('/attendences/xlsx?settlement_run_id=all')) == 7


def test_export_xlsx_presidential_substitute(
    client: Client[TestPasApp],
) -> None:
    client.login_admin()
    session = client.app.session()

    transaction.begin()
    session.add(RateSet(
        year=2024,
        cost_of_living_adjustment=Decimal('0'),
        plenary_none_member_halfday=Decimal('100'),
        plenary_none_president_halfday=Decimal('300'),
        study_normal_member_halfhour=Decimal('20'),
        study_normal_president_halfhour=Decimal('40'),
    ))
    parliamentarian = PASParliamentarian(
        first_name='Vera',
        last_name='Vertretung',
        gender='female',
    )
    session.add(parliamentarian)
    session.add(PASParliamentarianRole(
        parliamentarian=parliamentarian,
        role='member',
        start=date(2024, 1, 1),
    ))
    commission = PASCommission(name='Baukommission', type='normal')
    session.add(commission)
    session.add_all([
        Attendence(
            parliamentarian=parliamentarian,
            date=date(2024, 1, 10),
            duration=180,
            type='plenary',
        ),
        Attendence(
            parliamentarian=parliamentarian,
            date=date(2024, 1, 11),
            duration=180,
            type='plenary',
            presidential_substitute=True,
        ),
        Attendence(
            parliamentarian=parliamentarian,
            date=date(2024, 1, 12),
            duration=60,
            type='study',
            commission=commission,
            presidential_substitute=True,
        ),
    ])
    session.add(SettlementRun(
        name='Q1 2024',
        start=date(2024, 1, 1),
        end=date(2024, 3, 31),
        active=True
    ))
    transaction.commit()

    settl_id = session.query(SettlementRun).with_entities(
        SettlementRun.id).scalar()
    page = client.get(f'/settlement-run/{settl_id}')

    export_link = page.pyquery(
        'a:contains("Buchungen Abrechnungslauf (Kontrollliste)")'
    ).attr('href')
    workbook = load_workbook(
        BytesIO(client.get(export_link).body), data_only=True
    )
    rows = list(
        workbook['Buchungen Abrechnungslauf'].iter_rows(
            min_row=2, values_only=True
        )
    )
    assert [(row[4], row[5], row[7]) for row in rows] == [
        ('Plenarsitzung', None, 100),
        ('Plenarsitzung (Präsidiale Stellvertretung)', None, 300),
        (
            'Aktenstudium (Präsidiale Stellvertretung)',
            'Baukommission',
            80,
        ),
    ]

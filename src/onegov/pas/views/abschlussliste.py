from collections import defaultdict
from decimal import Decimal
from io import BytesIO

import xlsxwriter

from onegov.pas.models.attendence import TYPES
from onegov.pas.settlement_data import SettlementAttendanceEntry
from onegov.pas.settlement_data import get_party_lookup
from onegov.pas.settlement_data import SettlementData
from onegov.pas.settlement_data import SettlementEntry
from onegov.pas.settlement_data import get_settlement_data


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.pas.models.attendence import Attendence
    from onegov.pas.models.settlement_run import SettlementRun
    from onegov.town6.request import TownRequest


def aggregate_abschlussliste_data(
    settlement_data: SettlementData,
) -> list[dict[str, Any]]:
    parl_data: defaultdict[str, dict[str, Any]] = defaultdict(
        lambda: {
            'plenum_duration': Decimal('0'),
            'plenum_compensation': Decimal('0'),
            'commission_duration': Decimal('0'),
            'commission_compensation': Decimal('0'),
            'study_duration': Decimal('0'),
            'study_compensation': Decimal('0'),
            'shortest_duration': Decimal('0'),
            'shortest_compensation': Decimal('0'),
            'presidential_allowance': Decimal('0'),
            'expenses': Decimal('0'),
        }
    )

    parliamentarians = {}
    for entry in settlement_data.attendances:
        parliamentarian = entry.parliamentarian
        parliamentarians[parliamentarian.id] = parliamentarian
        data = parl_data[str(parliamentarian.id)]
        duration_key = f'{entry.attendance_type}_duration'
        compensation_key = f'{entry.attendance_type}_compensation'
        if entry.attendance_type == 'plenary':
            duration_key = 'plenum_duration'
            compensation_key = 'plenum_compensation'
        data[duration_key] += entry.duration_minutes
        data[compensation_key] += entry.compensation.base

    for allowance_entry in settlement_data.allowances:
        parliamentarian = allowance_entry.parliamentarian
        parliamentarians[parliamentarian.id] = parliamentarian
        parl_data[str(parliamentarian.id)][
            'presidential_allowance'
        ] += allowance_entry.compensation.base

    result: list[dict[str, Any]] = []
    for parliamentarian in parliamentarians.values():
        party = settlement_data.party_lookup.get(parliamentarian.id)
        data = parl_data[str(parliamentarian.id)]
        data['parliamentarian'] = parliamentarian
        data['party'] = party.name if party else ''
        data['faction'] = party.name if party else ''
        result.append(data)

    return sorted(
        result,
        key=lambda x: (
            x['parliamentarian'].last_name,
            x['parliamentarian'].first_name
        )
    )


def get_abschlussliste_data(
    settlement_run: SettlementRun,
    request: TownRequest,
) -> list[dict[str, Any]]:
    return aggregate_abschlussliste_data(
        get_settlement_data(settlement_run, request)
    )


def generate_abschlussliste_xlsx(
    settlement_run: SettlementRun,
    request: TownRequest
) -> BytesIO:
    output = BytesIO()
    workbook = xlsxwriter.Workbook(output)

    # Define formats
    header_format = workbook.add_format({
        'font_name': 'Arial',
        'font_size': 11,
        'bold': True
    })
    cell_format = workbook.add_format({
        'font_name': 'Arial',
        'font_size': 11
    })

    # Übersicht tab
    overview_ws = workbook.add_worksheet('Übersicht')
    overview_headers = [
        'Name', 'Vorname', 'Partei', 'Fraktion',
        'Plenum Zeit', 'Plenum Entschädigung',
        'Kommissionen Zeit', 'Kommissionen Entschädigung',
        'Präsidialzulage',
        'Spesen',
    ]
    for col, header in enumerate(overview_headers):
        overview_ws.write(0, col, header, header_format)

    # Details tab - individual attendance records
    details_ws = workbook.add_worksheet('Details')
    details_headers = [
        'Datum', 'Name', 'Vorname', 'Partei', 'Fraktion',
        'Typ', 'Kommission', 'Zeit', 'Entschädigung'
    ]
    for col, header in enumerate(details_headers):
        details_ws.write(0, col, header, header_format)

    settlement_data = get_settlement_data(settlement_run, request)
    data = aggregate_abschlussliste_data(settlement_data)

    for details_row_num, entry in enumerate(
        settlement_data.attendances,
        start=1,
    ):
        parliamentarian = entry.parliamentarian
        party = settlement_data.party_lookup.get(parliamentarian.id)

        details_row = [
            entry.date.strftime('%d.%m.%Y'),
            parliamentarian.last_name,
            parliamentarian.first_name,
            party.name if party else '',
            party.name if party else '',
            entry.type_label,
            entry.commission.name if entry.commission else '',
            entry.value,
            entry.compensation.base,
        ]
        for col, value in enumerate(details_row):
            details_ws.write(details_row_num, col, value, cell_format)

    for row_num, row_data in enumerate(data, 1):
        p = row_data['parliamentarian']

        overview_row = [
            p.last_name, p.first_name, row_data['party'], row_data['faction'],
            row_data['plenum_duration'], row_data['plenum_compensation'],
            row_data['commission_duration']
            + row_data['study_duration']
            + row_data['shortest_duration'],
            row_data['commission_compensation']
            + row_data['study_compensation']
            + row_data['shortest_compensation'],
            row_data['presidential_allowance'],
            row_data['expenses'],
        ]
        for col, value in enumerate(overview_row):
            overview_ws.write(row_num, col, value, cell_format)

    workbook.close()
    output.seek(0)
    return output


def generate_buchungen_abrechnungslauf_xlsx(
    settlement_run: SettlementRun,
    request: TownRequest
) -> BytesIO:
    """Generate XLSX export for 'Buchungen Abrechnungslauf' with individual
    booking entries.

    Creates an Excel file with columns:
    - Datum: Date of attendance
    - Person: Full name of parliamentarian
    - Partei: Party name
    - Wahlkreis: Electoral district (TODO: determine data source)
    - Art der Buchung: Type of attendance/booking
    - Kommissionsname: Commission name for commission-related bookings
    - Wert: Duration/value in hours
    - CHF: Base rate in CHF
    - CHF + TZ: Rate with cost-of-living adjustment in CHF

    Data is sorted by date then person name.
    """
    settlement_data = get_settlement_data(settlement_run, request)

    # Create Excel file
    output = BytesIO()
    workbook = xlsxwriter.Workbook(output)
    worksheet = workbook.add_worksheet('Buchungen Abrechnungslauf')

    # Define formats
    header_format = workbook.add_format({
        'font_name': 'Times New Roman',
        'font_size': 10
    })
    cell_format = workbook.add_format({
        'font_name': 'Times New Roman',
        'font_size': 10
    })

    # Write headers
    headers = [
        'Datum',
        'Person',
        'Partei',
        'Wahlkreis',
        'Art der Buchung',
        'Kommissionsname',
        'Wert',
        'CHF',
        'CHF + TZ',
    ]
    for col, header in enumerate(headers):
        worksheet.write(0, col, header, header_format)

    attendance_entries = sorted(
        settlement_data.attendances,
        key=lambda entry: (
            entry.date,
            entry.parliamentarian.first_name,
            entry.parliamentarian.last_name,
        ),
    )
    entries: list[SettlementEntry] = [
        *attendance_entries,
        *settlement_data.allowances,
    ]
    for row_num, entry in enumerate(entries, 1):
        parliamentarian = entry.parliamentarian
        party = settlement_data.party_lookup.get(parliamentarian.id)
        worksheet.write(
            row_num,
            0,
            entry.date.strftime('%d.%m.%Y'),
            cell_format,
        )
        worksheet.write(
            row_num,
            1,
            parliamentarian.title,
            cell_format,
        )
        worksheet.write(
            row_num,
            2,
            party.name if party else '',
            cell_format,
        )
        worksheet.write(
            row_num,
            3,
            parliamentarian.district or '',
            cell_format,
        )
        booking_type: str = 'präsidiale Zulage'
        commission_name: str = ''
        if isinstance(entry, SettlementAttendanceEntry):
            booking_type = entry.type_label
            if entry.attendance_type != 'plenary' and entry.commission:
                commission_name = entry.commission.name
        worksheet.write(
            row_num,
            4,
            booking_type,
            cell_format,
        )
        worksheet.write(
            row_num,
            5,
            commission_name,
            cell_format,
        )
        worksheet.write(
            row_num,
            6,
            float(entry.value),
            cell_format,
        )
        worksheet.write(
            row_num,
            7,
            float(entry.compensation.base),
            cell_format,
        )
        worksheet.write(
            row_num,
            8,
            float(entry.compensation.adjusted),
            cell_format,
        )

    # Auto-adjust column widths
    worksheet.set_column('A:A', 12)  # Date
    worksheet.set_column('B:B', 25)  # Person
    worksheet.set_column('C:C', 15)  # Party
    worksheet.set_column('D:D', 15)  # Wahlkreis
    worksheet.set_column('E:E', 25)  # Art der Buchung
    worksheet.set_column('F:F', 30)  # Kommissionsname
    worksheet.set_column('G:G', 8)  # Wert
    worksheet.set_column('H:H', 10)  # CHF
    worksheet.set_column('I:I', 12)  # CHF + TZ

    workbook.close()
    output.seek(0)
    return output


def generate_attendences_xlsx(
    attendences: list[Attendence],
    request: TownRequest
) -> BytesIO:
    """Generate the XLSX control list of booked attendances, as shown in
    the (filtered) attendance overview."""
    attendences = sorted(
        attendences,
        key=lambda a: (
            a.date,
            a.parliamentarian.last_name,
            a.parliamentarian.first_name,
        ),
    )
    party_lookup = get_party_lookup(
        request.session,
        {a.parliamentarian_id for a in attendences},
        attendences[0].date,
        attendences[-1].date,
    ) if attendences else {}

    output = BytesIO()
    workbook = xlsxwriter.Workbook(output)
    worksheet = workbook.add_worksheet('Anwesenheiten')
    header_format = workbook.add_format({
        'font_name': 'Arial',
        'font_size': 11,
        'bold': True
    })
    cell_format = workbook.add_format({
        'font_name': 'Arial',
        'font_size': 11
    })

    headers = [
        'Datum',
        'Person',
        'Partei',
        'Wahlkreis',
        'Art der Buchung',
        'Kommissionsname',
        'Dauer (h)',
        'Wert',
        'Abschluss',
    ]
    for col, header in enumerate(headers):
        worksheet.write(0, col, header, header_format)

    for row_num, attendence in enumerate(attendences, 1):
        parliamentarian = attendence.parliamentarian
        party = party_lookup.get(parliamentarian.id)
        row = [
            attendence.date.strftime('%d.%m.%Y'),
            parliamentarian.title,
            party.name if party else '',
            parliamentarian.district or '',
            request.translate(TYPES[attendence.type]),
            attendence.commission.name if attendence.commission else '',
            round(float(attendence.duration) / 60, 2),
            float(attendence.calculate_value()),
            'Ja' if attendence.abschluss else 'Nein',
        ]
        for col, value in enumerate(row):
            worksheet.write(row_num, col, value, cell_format)

    worksheet.set_column('A:A', 12)
    worksheet.set_column('B:B', 25)
    worksheet.set_column('C:D', 15)
    worksheet.set_column('E:E', 25)
    worksheet.set_column('F:F', 30)
    worksheet.set_column('G:I', 10)

    workbook.close()
    output.seek(0)
    return output

import json
import os
import pytest
import re
import tempfile
import textwrap
import transaction
import warnings

from base64 import b64decode
from datetime import datetime, date, timedelta
from decimal import Decimal
from freezegun import freeze_time
from functools import partial
from html import unescape
from io import BytesIO
from libres.db.models import Reservation
from onegov.core.utils import module_path, normalize_for_url
from onegov.file import FileCollection
from onegov.form import FormSubmission
from onegov.org.models import ResourceRecipientCollection
from onegov.org.models.ticket import ReservationHandler
from onegov.pay import Payment, PaymentCollection, InvoiceCollection
from onegov.pdf.utils import extract_pdf_info
from onegov.reservation import Allocation as ResourceAllocation
from onegov.reservation import Resource, ResourceCollection
from onegov.reservation.models.custom_reservation import CustomReservation
from onegov.ticket import Ticket, TicketCollection, TicketInvoice
from onegov.user import UserCollection, User
from openpyxl import load_workbook
from pathlib import Path
from sedate import standardize_date
from sqlalchemy import exc
from sqlalchemy.orm.session import close_all_sessions
from tests.onegov.org.common import ticket_message_owners
from tests.shared.utils import add_reservation
from unittest.mock import patch
from urllib.parse import quote
from uuid import UUID, uuid4
from webtest import Upload


from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from unittest.mock import MagicMock
    from .conftest import Client


@freeze_time('2015-08-05', tick=True)
def test_resource_slots(client: Client) -> None:
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.add('Foo', 'Europe/Zurich')

    scheduler = resource.get_scheduler(client.app.libres_context)
    scheduler.allocate(
        dates=[
            (datetime(2015, 8, 4), datetime(2015, 8, 4)),
            (datetime(2015, 8, 5), datetime(2015, 8, 5)),
        ],
        whole_day=True,
    )
    scheduler.allocate(
        dates=[
            (datetime(2015, 8, 6, 12, 0), datetime(2015, 8, 6, 16, 0)),
        ],
        whole_day=False,
    )
    scheduler.approve_reservations(
        scheduler.reserve(
            'info@example.org',
            (datetime(2015, 8, 6, 12, 0), datetime(2015, 8, 6, 16, 0)),
        )
    )

    transaction.commit()

    url = '/resource/foo/slots'
    response = client.get(url)
    assert 'Access-Control-Allow-Origin' not in response.headers
    assert response.json == []

    url = '/resource/foo/slots?start=2015-08-04&end=2015-08-05'
    result = client.get(url).json

    assert len(result) == 2

    assert result[0]['start'] == '2015-08-04T00:00:00+02:00'
    assert result[0]['end'] == '2015-08-05T00:00:00+02:00'
    assert result[0]['classNames'] == ['event-in-past', 'event-available']
    assert result[0]['title'] == 'Ganztägig'

    assert result[1]['start'] == '2015-08-05T00:00:00+02:00'
    assert result[1]['end'] == '2015-08-06T00:00:00+02:00'
    assert result[1]['classNames'] == ['event-available']
    assert result[1]['title'] == 'Ganztägig \nVerfügbar'

    url = '/resource/foo/slots?start=2015-08-06&end=2015-08-06'
    result = client.get(url).json

    assert len(result) == 1
    assert result[0]['classNames'] == ['event-unavailable']
    assert result[0]['title'] == '12:00 - 16:00 \nBesetzt'


def test_resources(client: Client) -> None:
    client.login_admin()

    resources = client.get('/resources')

    new_item = resources.click('Gegenstand')
    new_item.form['title'] = 'Beamer'
    resource = new_item.form.submit().follow()
    assert 'Beamer' in resource
    edit = resource.click('Bearbeiten')
    edit.form['title'] = 'Beamers'
    edit.form.submit()

    new = resources.click('Raum')
    new.form['title'] = 'Meeting Room 1'
    new.form['group'] = 'Office'
    new.form['subgroup'] = 'Big Meeting Room'
    resource = new.form.submit().follow()

    assert 'calendar' in resource
    assert 'Meeting Room 1' in resource

    edit = resource.click('Bearbeiten')
    edit.form['title'] = 'Besprechungsraum 1'
    edit.form.submit()

    new = resources.click('Raum')
    new.form['title'] = 'Meeting Room 2'
    new.form['group'] = 'Office'
    new.form['subgroup'] = 'Big Meeting Room'
    resource = new.form.submit()

    new = resources.click('Raum')
    new.form['title'] = 'Meeting Room 3'
    new.form['group'] = 'Office'
    new.form['subgroup'] = 'Big Meeting Room'
    resource = new.form.submit()

    # name collisions between titles and subgroups are fine
    new = resources.click('Raum')
    new.form['title'] = 'Big Meeting Room'
    new.form['group'] = 'Office'
    resource = new.form.submit()

    new = resources.click('Raum')
    new.form['title'] = 'Concert Hall'
    resource = new.form.submit()

    resources = client.get('/resources')
    assert 'Besprechungsraum 1' in resources
    assert 'Meeting Room 2' in resources
    assert 'Meeting Room 3' in resources
    assert 'Big Meeting Room' in resources
    assert 'Office' in resources
    assert 'Allgemein' in resources
    assert 'Beamers' in resources

    # Check warning duplicate
    duplicate = resources.click('Raum')
    duplicate.form['title'] = 'Meeting Room 1'
    page = new.form.submit()
    assert 'Eine Resource mit diesem Namen existiert bereits' in page

    # Test changing the url
    resource = client.get('/resource/meeting-room-1')
    rename = resource.click('URL ändern')
    rename = rename.form.submit()
    assert 'Bitte geben sie einen neuen Namen an' in rename

    rename.form['name'] = 'ME'
    rename = rename.form.submit()
    assert 'Ungültiger Name. Ein gültiger Vorschlag ist' in rename

    rename.form['name'] = 'meeting-room-2'
    rename = rename.form.submit()
    assert 'Ein Eintrag mit diesem Namen existiert bereits' in rename

    rename.form['name'] = 'meeting-1'
    rename = rename.form.submit()
    assert '0 Links' in rename

    rename.form['test'] = False
    page = rename.form.submit().follow()
    assert page.request.path_url.endswith('/resource/meeting-1')

    resource = client.get('/resource/meeting-1')
    delete_link = resource.pyquery('a.delete-link').attr('ic-delete-from')

    assert client.delete(delete_link, status=200)


def test_resources_person_link_extension(client: Client) -> None:
    client.login_admin()

    # add person
    people_page = client.get('/people')
    new_person_page = people_page.click('Person', index=1)
    assert 'Neue Person' in new_person_page

    new_person_page.form['first_name'] = 'Franz'
    new_person_page.form['last_name'] = 'Müller'
    new_person_page.form['function'] = 'Gemeindeschreiber'

    page = new_person_page.form.submit()
    assert page.location is not None
    person_uuid = page.location.split('/')[-1]
    page = page.follow()
    assert 'Müller Franz' in page

    # add resource
    resources = client.get('/resources')
    new_item = resources.click('Gegenstand')
    new_item.form['title'] = 'Dorf Bike'
    new_item.form['western_name_order'] = False
    new_item.form['people-0-person'] = person_uuid
    resource = new_item.form.submit().follow()
    assert 'Dorf Bike' in resource
    assert 'Müller Franz' in resource

    edit_resource = resource.click('Bearbeiten')
    edit_resource.form['western_name_order'] = True
    resource = edit_resource.form.submit().follow()
    assert 'Franz Müller' in resource


def test_resources_explicitly_link_referenced_files(client: Client) -> None:
    admin = client.spawn()
    admin.login_admin()

    path = module_path('tests.onegov.org', 'fixtures/sample.pdf')
    with open(path, 'rb') as f:
        page = admin.get('/files')
        page.form['file'] = [Upload('Sample.pdf', f.read(), 'application/pdf')]
        page.form.submit()

    session = client.app.session()
    pdf = FileCollection(session).query().one()
    pdf_url = (
        admin.get('/files')
        .pyquery(f'[ic-trigger-from="#button-{pdf.id}"]')
        .attr('ic-get-from')
        .removesuffix('/details')
    )
    pdf_link = f'<a href="{pdf_url}">Sample.pdf</a>'

    editor = client.spawn()
    editor.login_editor()

    # add resource
    resources = editor.get('/resources')
    new_item = resources.click('Gegenstand')
    new_item.form['title'] = 'Dorf Bike'
    new_item.form['text'] = pdf_link
    resource_page = new_item.form.submit().follow()
    assert 'Dorf Bike' in resource_page

    pdf = FileCollection(session).query().one()
    resource = (
        ResourceCollection(client.app.libres_context)
        .query()
        .filter(Resource.title == 'Dorf Bike')
        .one()
    )
    assert resource.files == [pdf]
    assert pdf.access == 'public'

    resource.access = 'mtan'  # type: ignore[attr-defined]
    session.flush()
    assert pdf.access == 'mtan'

    # link removed
    resource.files = []
    session.flush()
    assert pdf.access == 'secret'


@freeze_time('2020-01-01', tick=True)
def test_find_your_spot(client: Client) -> None:
    client.login_admin()

    resources = client.get('/resources')
    new = resources.click('Raum')
    new.form['title'] = 'Grand Meeting Room'
    new.form['group'] = 'Meeting Rooms'
    new.form.submit().follow()

    # with only one room in the group there should be no room filter
    find_your_spot = client.get('/find-your-spot?group=Meeting+Rooms')
    assert 'Access-Control-Allow-Origin' not in find_your_spot.headers
    assert 'Räume' not in find_your_spot
    assert 'An Feiertagen' not in find_your_spot
    assert 'Während Schulferien' not in find_your_spot

    resources = client.get('/resources')
    new = resources.click('Raum')
    new.form['title'] = 'Meeting 1'
    new.form['group'] = 'Meeting Rooms'
    new.form.select_multiple('parent_ids', texts=['Grand Meeting Room'])
    new.form.submit().follow()

    new.form['title'] = 'Meeting 2'
    new.form['group'] = 'Meeting Rooms'
    new.form.select_multiple('parent_ids', texts=['Grand Meeting Room'])
    new.form.submit().follow()

    find_your_spot = client.get('/find-your-spot?group=Meeting+Rooms')
    assert 'Räume' in find_your_spot
    assert 'An Feiertagen' not in find_your_spot
    assert 'Während Schulferien' not in find_your_spot

    # enable holidays
    page = client.get('/holiday-settings')
    page.select_checkbox('cantonal_holidays', 'Zürich')
    page.form.submit()

    find_your_spot = client.get('/find-your-spot?group=Meeting+Rooms')
    assert 'Räume' in find_your_spot
    assert 'An Feiertagen' in find_your_spot
    assert 'Während Schulferien' not in find_your_spot

    # enable school holidays
    page = client.get('/holiday-settings')
    page.form['school_holidays'] = '02.01.2020 - 03.01.2020'
    page.form.submit()

    find_your_spot = client.get('/find-your-spot?group=Meeting+Rooms')
    assert 'Räume' in find_your_spot
    assert 'An Feiertagen' in find_your_spot
    assert 'Während Schulferien' in find_your_spot
    find_your_spot.form['start'] = '2020-01-01'
    find_your_spot.form['end'] = '2020-01-06'
    result = find_your_spot.form.submit()

    # the result should skip holidays, i.e. new years day
    # and the user defined holidays from 2nd to 3th of January
    # but then also the weekend of the 4th and 5th of January
    assert '01.01.2020' not in result
    assert '02.01.2020' not in result
    assert '03.01.2020' not in result
    assert '04.01.2020' not in result
    assert '05.01.2020' not in result
    assert '06.01.2020' in result

    find_your_spot.select_checkbox('weekdays', 'Sa')
    find_your_spot.select_checkbox('weekdays', 'So')
    result = find_your_spot.form.submit()
    assert '01.01.2020' not in result
    assert '02.01.2020' not in result
    assert '03.01.2020' not in result
    assert '04.01.2020' in result
    assert '05.01.2020' in result
    assert '06.01.2020' in result

    find_your_spot.form['on_holidays'] = 'yes'
    result = find_your_spot.form.submit()
    assert '01.01.2020' in result
    assert '02.01.2020' not in result
    assert '03.01.2020' not in result
    assert '04.01.2020' in result
    assert '05.01.2020' in result
    assert '06.01.2020' in result

    find_your_spot.form['during_school_holidays'] = 'yes'
    result = find_your_spot.form.submit()
    assert '01.01.2020' in result
    assert '02.01.2020' in result
    assert '03.01.2020' in result
    assert '04.01.2020' in result
    assert '05.01.2020' in result
    assert '06.01.2020' in result

    # create a blocked and an unblocked allocation
    transaction.begin()

    scheduler_parent = (
        ResourceCollection(client.app.libres_context)  # type: ignore[union-attr]
        .by_name('grand-meeting-room')
        .get_scheduler(client.app.libres_context)
    )
    scheduler_parent.allocate(
        dates=(
            (datetime(2020, 1, 1), datetime(2020, 1, 1)),
            (datetime(2020, 1, 2), datetime(2020, 1, 2)),
        ),
        whole_day=True,
        partly_available=True,
    )

    scheduler_1 = (
        ResourceCollection(client.app.libres_context)  # type: ignore[union-attr]
        .by_name('meeting-1')
        .get_scheduler(client.app.libres_context)
    )
    scheduler_1.allocate(
        dates=(
            (datetime(2020, 1, 1), datetime(2020, 1, 1)),
            (datetime(2020, 1, 2), datetime(2020, 1, 2)),
            (datetime(2020, 1, 3), datetime(2020, 1, 3)),
            (datetime(2020, 1, 4), datetime(2020, 1, 4)),
        ),
        whole_day=True,
        partly_available=True,
    )

    scheduler_2 = (
        ResourceCollection(client.app.libres_context)  # type: ignore[union-attr]
        .by_name('meeting-2')
        .get_scheduler(client.app.libres_context)
    )
    scheduler_2.allocate(
        dates=(
            (datetime(2020, 1, 1), datetime(2020, 1, 1)),
            (datetime(2020, 1, 2), datetime(2020, 1, 2)),
            (datetime(2020, 1, 3), datetime(2020, 1, 3)),
            (datetime(2020, 1, 5), datetime(2020, 1, 5)),
        ),
        whole_day=True,
        partly_available=True,
    )

    transaction.commit()

    # force client to open a fresh session that includes our
    # newly added allocations
    close_all_sessions()

    find_your_spot.form['auto_reserve_available_slots'] = 'for_first_day'
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 1
    reservation = result['reservations'][0]
    assert reservation['resource'] == 'grand-meeting-room'
    assert reservation['date'].startswith('2020-01-01')
    assert reservation['time'] == '07:00 - 08:00'

    # resubmitting doesn't add a reservation or change the existing one
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 1
    reservation = result['reservations'][0]
    assert reservation['resource'] == 'grand-meeting-room'
    assert reservation['date'].startswith('2020-01-01')
    assert reservation['time'] == '07:00 - 08:00'

    find_your_spot.form['auto_reserve_available_slots'] = 'for_every_day'
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 5
    # the first two go to the grand meeting room
    for idx, reservation in enumerate(result['reservations'][:2]):
        assert reservation['resource'] == 'grand-meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 1}')
        assert reservation['time'] == '07:00 - 08:00'
    # the next two go to the first partition
    for idx, reservation in enumerate(result['reservations'][2:4]):
        assert reservation['resource'] == 'meeting-1'
        assert reservation['date'].startswith(f'2020-01-0{idx + 3}')
        assert reservation['time'] == '07:00 - 08:00'
    # the final reservation only works for the the second partition
    reservation = result['reservations'][-1]
    assert reservation['resource'] == 'meeting-2'
    assert reservation['date'].startswith('2020-01-05')
    assert reservation['time'] == '07:00 - 08:00'

    # resubmitting doesn't change anything
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 5
    # the first two go to the grand meeting room
    for idx, reservation in enumerate(result['reservations'][:2]):
        assert reservation['resource'] == 'grand-meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 1}')
        assert reservation['time'] == '07:00 - 08:00'
    # the next two go to the first partition
    for idx, reservation in enumerate(result['reservations'][2:4]):
        assert reservation['resource'] == 'meeting-1'
        assert reservation['date'].startswith(f'2020-01-0{idx + 3}')
        assert reservation['time'] == '07:00 - 08:00'
    # the final reservation only works for the the second partition
    reservation = result['reservations'][-1]
    assert reservation['resource'] == 'meeting-2'
    assert reservation['date'].startswith('2020-01-05')
    assert reservation['time'] == '07:00 - 08:00'

    find_your_spot.form['auto_reserve_available_slots'] = 'for_every_room'
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 6
    # the first two days go into the grand meeting room
    for idx, reservation in enumerate(result['reservations'][:2]):
        assert reservation['resource'] == 'grand-meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 1}')
        assert reservation['time'] == '07:00 - 08:00'

    # the third and fourth day go the first partition
    for idx, reservation in enumerate(result['reservations'][2::2]):
        assert reservation['resource'] == 'meeting-1'
        assert reservation['date'].startswith(f'2020-01-0{idx + 3}')
        assert reservation['time'] == '07:00 - 08:00'

    # the third and fifth day go the second partition
    reservation = result['reservations'][-3]
    assert reservation['resource'] == 'meeting-2'
    assert reservation['date'].startswith('2020-01-03')
    assert reservation['time'] == '07:00 - 08:00'
    reservation = result['reservations'][-1]
    assert reservation['resource'] == 'meeting-2'
    assert reservation['date'].startswith('2020-01-05')
    assert reservation['time'] == '07:00 - 08:00'

    # resubmitting also doesn't change anything here
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 6
    # the first two days go into the grand meeting room
    for idx, reservation in enumerate(result['reservations'][:2]):
        assert reservation['resource'] == 'grand-meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 1}')
        assert reservation['time'] == '07:00 - 08:00'

    # the third and fourth day go into the first partition
    for idx, reservation in enumerate(result['reservations'][2::2]):
        assert reservation['resource'] == 'meeting-1'
        assert reservation['date'].startswith(f'2020-01-0{idx + 3}')
        assert reservation['time'] == '07:00 - 08:00'

    # the third and fifth day go into the second partition
    reservation = result['reservations'][-3]
    assert reservation['resource'] == 'meeting-2'
    assert reservation['date'].startswith('2020-01-03')
    assert reservation['time'] == '07:00 - 08:00'
    reservation = result['reservations'][-1]
    assert reservation['resource'] == 'meeting-2'
    assert reservation['date'].startswith('2020-01-05')
    assert reservation['time'] == '07:00 - 08:00'

    # delete all of the reservations
    result = client.delete(result['delete_link']).json
    assert result['reservations'] == []

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert result['reservations'] == []


@freeze_time('2020-01-01', tick=True)
def test_find_your_spot_adjustable_range(client: Client) -> None:
    client.login_admin()

    resources = client.get('/resources')
    new = resources.click('Raum')
    new.form['title'] = 'Meeting Room'
    new.form['group'] = 'Meeting Rooms'
    new.form.submit().follow()

    transaction.begin()
    scheduler = (
        ResourceCollection(client.app.libres_context)  # type: ignore[union-attr]
        .by_name('meeting-room')
        .get_scheduler(client.app.libres_context)
    )
    scheduler.allocate(
        dates=(
            (datetime(2020, 1, 6, 8), datetime(2020, 1, 6, 12)),
            (datetime(2020, 1, 7, 8), datetime(2020, 1, 7, 12)),
        ),
        partly_available=False,
        quota=2,
        quota_limit=2,
        data={'adjustable_reservation_range': True},
    )
    # use up one quota on the first day
    token = scheduler.reserve(
        'info@example.org',
        (datetime(2020, 1, 6, 9), datetime(2020, 1, 6, 10)),
        quota=1,
    )
    scheduler.approve_reservations(token)
    transaction.commit()
    close_all_sessions()

    find_your_spot = client.get('/find-your-spot?group=Meeting+Rooms')
    find_your_spot.form['start'] = '2020-01-06'
    find_your_spot.form['end'] = '2020-01-07'
    find_your_spot.form['start_time'] = '09:00'
    find_your_spot.form['end_time'] = '11:00'
    result = find_your_spot.form.submit()

    # we get the suggested slots for the target time range as well as
    # the entire allocation as an adjustable slot, the quota that's left
    # is shared across all of them, since a reservation blocks the
    # entire allocation
    slots = result.pyquery('#row-2020-01-06 .event[data-start]')
    assert len(slots) == 3
    assert slots.eq(0).attr('data-start') == '2020-01-06T09:00:00+01:00'
    assert slots.eq(0).attr('data-end') == '2020-01-06T10:00:00+01:00'
    assert slots.eq(0).attr('data-adjustable-range') == 'true'
    assert slots.eq(0).attr('data-quota-left') == '1'
    assert not slots.eq(0).has_class('event-adjustable')
    assert slots.eq(1).attr('data-start') == '2020-01-06T10:00:00+01:00'
    assert slots.eq(1).attr('data-end') == '2020-01-06T11:00:00+01:00'
    assert slots.eq(1).attr('data-adjustable-range') == 'true'
    assert slots.eq(1).attr('data-quota-left') == '1'
    assert not slots.eq(1).has_class('event-adjustable')
    assert slots.eq(2).attr('data-start') == '2020-01-06T08:00:00+01:00'
    assert slots.eq(2).attr('data-end') == '2020-01-06T12:00:00+01:00'
    assert slots.eq(2).attr('data-adjustable-range') == 'true'
    assert slots.eq(2).attr('data-quota-left') == '1'
    assert slots.eq(2).has_class('event-adjustable')

    slots = result.pyquery('#row-2020-01-07 .event[data-start]')
    assert len(slots) == 3
    assert slots.eq(0).attr('data-start') == '2020-01-07T09:00:00+01:00'
    assert slots.eq(0).attr('data-end') == '2020-01-07T10:00:00+01:00'
    assert slots.eq(0).attr('data-adjustable-range') == 'true'
    assert slots.eq(0).attr('data-quota-left') == '2'
    assert not slots.eq(0).has_class('event-adjustable')
    assert slots.eq(1).attr('data-start') == '2020-01-07T10:00:00+01:00'
    assert slots.eq(1).attr('data-end') == '2020-01-07T11:00:00+01:00'
    assert slots.eq(1).attr('data-adjustable-range') == 'true'
    assert slots.eq(1).attr('data-quota-left') == '2'
    assert not slots.eq(1).has_class('event-adjustable')
    assert slots.eq(2).attr('data-start') == '2020-01-07T08:00:00+01:00'
    assert slots.eq(2).attr('data-end') == '2020-01-07T12:00:00+01:00'
    assert slots.eq(2).attr('data-adjustable-range') == 'true'
    assert slots.eq(2).attr('data-quota-left') == '2'
    assert slots.eq(2).has_class('event-adjustable')

    # auto reserve picks the first suggested slot
    find_your_spot.form['auto_reserve_available_slots'] = 'for_every_day'
    find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 2
    for idx, reservation in enumerate(result['reservations']):
        assert reservation['resource'] == 'meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 6}')
        assert reservation['time'] == '09:00 - 10:00'

    # once the allocation is fully reserved nothing can be reserved
    transaction.begin()
    token = scheduler.reserve(
        'info@example.org',
        (datetime(2020, 1, 6, 11), datetime(2020, 1, 6, 12)),
        quota=1,
    )
    scheduler.approve_reservations(token)
    transaction.commit()
    close_all_sessions()

    result = find_your_spot.form.submit()
    slots = result.pyquery('#row-2020-01-06 .event[data-start]')
    assert len(slots) == 2
    assert slots.eq(0).attr('data-quota-left') == '0'
    assert not slots.eq(0).has_class('event-adjustable')
    assert slots.eq(1).attr('data-quota-left') == '0'
    assert not slots.eq(1).has_class('event-adjustable')
    assert 'event-available' not in result.pyquery(
        '#row-2020-01-06').html()


@freeze_time('2020-01-01', tick=True)
def test_find_your_spot_internal(client: Client) -> None:
    session = client.app.session()
    client.login_admin()

    resources = client.get('/resources')
    new = resources.click('Raum')
    new.form['title'] = 'Grand Meeting Room'
    new.form['group'] = 'Meeting Rooms'
    new.form.submit().follow()

    resources = client.get('/resources')
    new = resources.click('Raum')
    new.form['title'] = 'Meeting 1'
    new.form['group'] = 'Meeting Rooms'
    new.form.select_multiple('parent_ids', texts=['Grand Meeting Room'])
    new.form.submit().follow()

    new.form['title'] = 'Meeting 2'
    new.form['group'] = 'Meeting Rooms'
    new.form.select_multiple('parent_ids', texts=['Grand Meeting Room'])
    new.form.submit().follow()

    # enable holidays
    page = client.get('/holiday-settings')
    page.select_checkbox('cantonal_holidays', 'Zürich')
    page.form.submit()

    # enable school holidays
    page = client.get('/holiday-settings')
    page.form['school_holidays'] = '02.01.2020 - 03.01.2020'
    page.form.submit()

    find_your_spot = client.get('/find-your-spot?group=Meeting+Rooms')
    assert 'Räume' in find_your_spot
    assert 'An Feiertagen' in find_your_spot
    assert 'Während Schulferien' in find_your_spot
    find_your_spot.form['start'] = '2020-01-01'
    find_your_spot.form['end'] = '2020-01-06'
    find_your_spot.form['internal'] = 'yes'
    result = find_your_spot.form.submit()

    # the result should skip holidays, i.e. new years day
    # and the user defined holidays from 2nd to 3th of January
    # but then also the weekend of the 4th and 5th of January
    assert '01.01.2020' not in result
    assert '02.01.2020' not in result
    assert '03.01.2020' not in result
    assert '04.01.2020' not in result
    assert '05.01.2020' not in result
    assert '06.01.2020' in result

    find_your_spot.select_checkbox('weekdays', 'Sa')
    find_your_spot.select_checkbox('weekdays', 'So')
    result = find_your_spot.form.submit()
    assert '01.01.2020' not in result
    assert '02.01.2020' not in result
    assert '03.01.2020' not in result
    assert '04.01.2020' in result
    assert '05.01.2020' in result
    assert '06.01.2020' in result

    find_your_spot.form['on_holidays'] = 'yes'
    result = find_your_spot.form.submit()
    assert '01.01.2020' in result
    assert '02.01.2020' not in result
    assert '03.01.2020' not in result
    assert '04.01.2020' in result
    assert '05.01.2020' in result
    assert '06.01.2020' in result

    find_your_spot.form['during_school_holidays'] = 'yes'
    result = find_your_spot.form.submit()
    assert '01.01.2020' in result
    assert '02.01.2020' in result
    assert '03.01.2020' in result
    assert '04.01.2020' in result
    assert '05.01.2020' in result
    assert '06.01.2020' in result

    # even though we create virtual allocations for internal reservations
    # they should not stick around, so by this point we should have no
    # allocations still
    assert session.query(ResourceAllocation).count() == 0

    # even without any allocations, the internal reservations should work

    find_your_spot.form['auto_reserve_available_slots'] = 'for_first_day'
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 1
    reservation = result['reservations'][0]
    assert reservation['resource'] == 'grand-meeting-room'
    assert reservation['date'].startswith('2020-01-01')
    assert reservation['time'] == '07:00 - 08:00'
    # only the one allocation we reserved should stick around
    assert session.query(ResourceAllocation).count() == 1

    # resubmitting doesn't add a reservation or change the existing one
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 1
    reservation = result['reservations'][0]
    assert reservation['resource'] == 'grand-meeting-room'
    assert reservation['date'].startswith('2020-01-01')
    assert reservation['time'] == '07:00 - 08:00'
    # only the one allocation we reserved should stick around
    assert session.query(ResourceAllocation).count() == 1

    find_your_spot.form['auto_reserve_available_slots'] = 'for_every_day'
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 6
    # they all get put into the first resource
    for idx, reservation in enumerate(result['reservations']):
        assert reservation['resource'] == 'grand-meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 1}')
        assert reservation['time'] == '07:00 - 08:00'
    # only the six allocations we reserved should stick around
    assert session.query(ResourceAllocation).count() == 6

    # resubmitting doesn't change anything
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 6
    # they all get put into the first resource
    for idx, reservation in enumerate(result['reservations']):
        assert reservation['resource'] == 'grand-meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 1}')
        assert reservation['time'] == '07:00 - 08:00'
    # only the six allocations we reserved should stick around
    assert session.query(ResourceAllocation).count() == 6

    find_your_spot.form['auto_reserve_available_slots'] = 'for_every_room'
    result = find_your_spot.form.submit()

    # because the first resource blocks the other two, we still get the
    # same reservations in this mode
    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 6
    # they all get put into the first resource
    for idx, reservation in enumerate(result['reservations']):
        assert reservation['resource'] == 'grand-meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 1}')
        assert reservation['time'] == '07:00 - 08:00'
    # only the six allocations we reserved should stick around
    assert session.query(ResourceAllocation).count() == 6

    # resubmitting also doesn't change anything here
    result = find_your_spot.form.submit()

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert len(result['reservations']) == 6
    # they all get put into the first resource
    for idx, reservation in enumerate(result['reservations']):
        assert reservation['resource'] == 'grand-meeting-room'
        assert reservation['date'].startswith(f'2020-01-0{idx + 1}')
        assert reservation['time'] == '07:00 - 08:00'
    # only the six allocations we reserved should stick around
    assert session.query(ResourceAllocation).count() == 6

    # delete all of the reservations
    result = client.delete(result['delete_link']).json
    assert result['reservations'] == []
    # deleting the reservations should clean up the allocations
    assert session.query(ResourceAllocation).count() == 0

    result = client.get(
        '/find-your-spot/reservations?group=Meeting+Rooms'
    ).json
    assert result['reservations'] == []


@pytest.mark.parametrize('internal', [False, True])
def test_resource_room_deletion(client: Client, internal: bool) -> None:
    # TicketMessage.create(ticket, request, 'opened')
    resources = ResourceCollection(client.app.libres_context)
    foyer = resources.add('Foyer', 'Europe/Zurich', type='room')

    # Adds allocations and reservations in the past
    add_reservation(
        foyer,
        client.app.session(),
        datetime(2017, 1, 6, 12),
        datetime(2017, 1, 6, 16),
        internal=internal
    )
    assert foyer.deletable  # type: ignore[attr-defined]
    transaction.commit()

    client.login_admin()
    page = client.get('/resources').click('Foyer')
    delete_link = page.pyquery('a.delete-link').attr('ic-delete-from')
    assert delete_link
    assert client.delete(delete_link, status=200)

    # check if the tickets have been closed
    tickets = TicketCollection(client.app.session())
    ticket = tickets.query().one()
    assert ticket.state == 'closed'


@pytest.mark.parametrize('internal', [False, True])
def test_resource_room_deletion_with_future_reservation_file_and_payment(
    client: Client,
    internal: bool,
) -> None:
    session = client.app.session()
    resources = ResourceCollection(client.app.libres_context)
    tickets = TicketCollection(session)
    users = UserCollection(session)
    admin = users.query().filter(User.role == 'admin').first()
    assert admin
    files = FileCollection(session)

    daypass = resources.add('Daypass', 'Europe/Zurich', type='daypass')
    add_reservation(
        daypass,
        session,
        datetime(2037, 11, 6, 12),
        datetime(2037, 11, 6, 16),
        internal=internal
    )
    readme_file = files.add('readme', b'content.', published=True)
    daypass.files = [readme_file]

    hall = resources.add('Town Hall', 'Europe/Zurich', type='room')
    hall.pricing_method = 'per_item'
    hall.price_per_hour = 999.00
    hall.payment_method = 'manual'
    add_reservation(
        hall,
        session,
        datetime(2038, 11, 6, 12),
        datetime(2038, 11, 6, 16),
        internal=internal
    )

    lopper = resources.add('Lopper', 'Europe/Zurich', type='daily-item')
    add_reservation(
        lopper,
        session,
        datetime(2039, 11, 6, 12),
        datetime(2039, 11, 6, 16),
        internal=internal
    )

    transaction.commit()

    assert resources.query().count() == 5  # as two are by default
    resource_titles = [r.title for r in resources.query().all()]
    assert 'Daypass' in resource_titles
    assert 'Town Hall' in resource_titles
    assert 'Lopper' in resource_titles
    resource = resources.query().filter_by(title='Daypass').first()
    assert resource and resource.files[0].name == 'readme'

    for ticket in tickets.query().all():
        assert ticket.state == 'open'
        ticket.accept_ticket(admin)

        if 'Town Hall' in ticket.group:
            # ticket.payment = ManualPayment(
            ticket.payment = Payment(
                source='manual',
                amount=Decimal(999),
                currency='CHF',
                state='paid',
            )
            invoice = TicketInvoice(id=uuid4())
            session.add(invoice)
            ticket.invoice = invoice
            invoice_item = ticket.invoice.add(
                text='Town Hall Cleaning',
                group='manual',
                kind='surcharge',
                cost_object='Town Hall',
                unit=Decimal(100),
            )
            invoice_item.payment_date = date.today()
            invoice_item.payments.append(ticket.payment)
            invoice_item.paid = ticket.payment.state == 'paid'

        if 'Daypass' in ticket.group:
            ticket.payment = Payment(
                source='stripe_connect',
                amount=Decimal(10),
                currency='CHF',
                state='open',
            )
            invoice = TicketInvoice(id=uuid4())
            session.add(invoice)
            ticket.invoice = invoice
            invoice_item = ticket.invoice.add(
                text='Daypass Discount',
                group='manual',
                kind='discount',
                cost_object='Daypass',
                unit=Decimal(1),
            )
            invoice_item.payment_date = date.today()
            invoice_item.payments.append(ticket.payment)
            invoice_item.paid = ticket.payment.state == 'paid'

    transaction.commit()

    assert PaymentCollection(session).query().count() == 2
    assert InvoiceCollection(session).query().count() == 2
    assert InvoiceCollection(session).query_items().count() == 2

    tickets = TicketCollection(session)
    for index, ticket in enumerate(tickets.query().all()):
        assert ticket.state == 'pending'
        assert not ticket.snapshot

        if 'Daypass' in ticket.group:
            assert ticket.payment and ticket.payment.paid is False
        if 'Town Hall' in ticket.group:
            assert ticket.payment and ticket.payment.paid is True
        if 'Lopper' in ticket.group:
            assert ticket.payment is None

    # delete resource
    client.login_admin()
    for resource_title in ['Daypass', 'Town Hall', 'Lopper']:
        page = client.get('/resources').click(resource_title)
        delete_link = page.pyquery('a.delete-link').attr('ic-delete-from')
        assert delete_link
        assert client.delete(delete_link, status=200)
        page = client.get('/resources')
        assert resource_title not in page.pyquery('a.list-title').text()

    assert resources.query().count() == 2  # as two are by default

    # check if the tickets have been closed
    tickets = TicketCollection(client.app.session())
    for index, ticket in enumerate(tickets.query().all()):
        assert ticket.state == 'closed'
        assert ticket.snapshot is not None

        if 'Daypass' in ticket.group:
            assert ticket.payment is None
        if 'Town Hall' in ticket.group:
            assert ticket.payment is None
        if 'Lopper' in ticket.group:
            assert ticket.payment is None

    assert PaymentCollection(session).query().count() == 0
    assert InvoiceCollection(session).query().count() == 0
    assert InvoiceCollection(session).query_items().count() == 0


def test_reserved_resources_fields(client: Client) -> None:
    client.login_admin()

    room = client.get('/resources').click('Raum')
    room.form['title'] = 'Meeting Room'
    room.form['definition'] = 'Email *= @@@'
    room = room.form.submit()

    assert "'Email' ist ein reservierter Name" in room

    # fieldsets act as a namespace for field names
    room.form['definition'] = '# Title\nEmail *= @@@'
    room = room.form.submit().follow()

    assert 'calendar' in room
    assert 'Meeting Room' in room


@freeze_time('2015-08-04', tick=True)
def test_allocations(client: Client) -> None:
    client.login_admin()
    items = client.get('/resources').click('Gegenstand')
    items.form['title'] = 'Beamer'
    items.form.submit().follow()

    # create new beamer allocation
    new = client.get(('/resource/beamer/new-rule'))
    new.form['title'] = 'Period 1'
    new.form['start'] = '2015-08-04'
    new.form['end'] = '2015-08-05'
    new.form['items'] = 1
    new.form['item_limit'] = 1
    new.form.submit()

    # view the beamers
    slots = client.get(
        ('/resource/beamer/slots?start=2015-08-04&end=2015-08-05')
    )

    assert len(slots.json) == 2
    assert slots.json[0]['title'] == 'Ganztägig \nVerfügbar'

    # change the beamers
    edit = client.get(client.extract_href(slots.json[0]['actions'][0]))
    edit.form['items'] = 2
    edit.form.submit()

    slots = client.get(
        ('/resource/beamer/slots?start=2015-08-04&end=2015-08-04')
    )

    assert len(slots.json) == 1
    assert slots.json[0]['title'] == 'Ganztägig \n2 Verfügbar'

    # create a new daypass allocation
    new = client.get(('/resource/tageskarte/new-rule'))
    new.form['title'] = 'Period 2'
    new.form['start'] = '2015-08-04'
    new.form['end'] = '2015-08-05'
    new.form['daypasses'] = 1
    new.form['daypasses_limit'] = 1
    new.form.submit()

    # view the daypasses
    slots = client.get(
        ('/resource/tageskarte/slots?start=2015-08-04&end=2015-08-05')
    )

    assert len(slots.json) == 2
    assert slots.json[0]['title'] == 'Ganztägig \nVerfügbar'

    # change the daypasses
    edit = client.get(client.extract_href(slots.json[0]['actions'][0]))
    edit.form['daypasses'] = 2
    edit.form.submit()

    slots = client.get(
        ('/resource/tageskarte/slots?start=2015-08-04&end=2015-08-04')
    )

    assert len(slots.json) == 1
    assert slots.json[0]['title'] == 'Ganztägig \n2 Verfügbar'

    # move the existing allocations
    slots = client.get(
        ('/resource/tageskarte/slots?start=2015-08-04&end=2015-08-05')
    )

    edit = client.get(client.extract_href(slots.json[0]['actions'][0]))
    edit.form['date'] = '2015-08-06'
    edit.form.submit()

    edit = client.get(client.extract_href(slots.json[1]['actions'][0]))
    edit.form['date'] = '2015-08-07'
    edit.form.submit()

    # get the new slots
    slots = client.get(
        ('/resource/tageskarte/slots?start=2015-08-06&end=2015-08-07')
    )

    assert len(slots.json) == 2

    # delete an allocation
    client.delete(client.extract_href(slots.json[0]['actions'][2]))

    # get the new slots
    slots = client.get(
        ('/resource/tageskarte/slots?start=2015-08-06&end=2015-08-07')
    )

    assert len(slots.json) == 1

    # delete an allocation
    client.delete(client.extract_href(slots.json[0]['actions'][2]))

    # get the new slots
    slots = client.get(
        ('/resource/tageskarte/slots?start=2015-08-06&end=2015-08-07')
    )

    assert len(slots.json) == 0


def test_allocation_times(client: Client) -> None:
    client.login_admin()

    new = client.get('/resources').click('Raum')
    new.form['title'] = 'Meeting Room'
    new.form.submit()

    # 12:00 - 00:00
    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Period 1'
    new.form['start'] = '2015-08-20'
    new.form['end'] = '2015-08-20'
    new.form['start_time'] = '12:00'
    new.form['end_time'] = '00:00'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-20&end=2015-08-20'
    )

    assert len(slots.json) == 1
    assert slots.json[0]['start'] == '2015-08-20T12:00:00+02:00'
    assert slots.json[0]['end'] == '2015-08-21T00:00:00+02:00'

    # 00:00 - 02:00
    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Period 2'
    new.form['start'] = '2015-08-22'
    new.form['end'] = '2015-08-22'
    new.form['start_time'] = '00:00'
    new.form['end_time'] = '02:00'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-22&end=2015-08-22'
    )

    assert len(slots.json) == 1
    assert slots.json[0]['start'] == '2015-08-22T00:00:00+02:00'
    assert slots.json[0]['end'] == '2015-08-22T02:00:00+02:00'

    # 12:00 - 00:00 over two days
    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Period 3'
    new.form['start'] = '2015-08-24'
    new.form['end'] = '2015-08-25'
    new.form['start_time'] = '12:00'
    new.form['end_time'] = '00:00'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-24&end=2015-08-25'
    )

    assert len(slots.json) == 2
    assert slots.json[0]['start'] == '2015-08-24T12:00:00+02:00'
    assert slots.json[0]['end'] == '2015-08-25T00:00:00+02:00'
    assert slots.json[1]['start'] == '2015-08-25T12:00:00+02:00'
    assert slots.json[1]['end'] == '2015-08-26T00:00:00+02:00'


def test_allocation_adjustable_reservation_range(client: Client) -> None:
    client.login_admin()

    new = client.get('/resources').click('Raum')
    new.form['title'] = 'Meeting Room'
    new.form.submit()

    # defaults to not adjustable
    new = client.get('/resource/meeting-room/new-rule')
    assert new.form['reservation_range_is_adjustable'].value == 'no'
    new.form['title'] = 'Not adjustable'
    new.form['start'] = '2015-08-20'
    new.form['end'] = '2015-08-20'
    new.form['start_time'] = '10:00'
    new.form['end_time'] = '14:00'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-20&end=2015-08-20'
    )
    assert len(slots.json) == 1
    assert slots.json[0]['partlyAvailable'] is False
    assert slots.json[0]['adjustableRange'] is False

    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Adjustable'
    new.form['start'] = '2015-08-21'
    new.form['end'] = '2015-08-21'
    new.form['start_time'] = '10:00'
    new.form['end_time'] = '14:00'
    new.form['is_partly_available'] = 'no'
    new.form['reservation_range_is_adjustable'] = 'yes'
    new.form['per_time_slot'] = '3'
    new.form.submit()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-21&end=2015-08-21'
    )
    assert len(slots.json) == 1
    assert slots.json[0]['partlyAvailable'] is False
    assert slots.json[0]['adjustableRange'] is True
    assert slots.json[0]['quota'] == 3

    # the rule remembers the setting
    rules = client.get('/resource/meeting-room/rules')
    edit = rules.click('Bearbeiten', index=1)
    assert edit.form['reservation_range_is_adjustable'].value == 'yes'

    # the setting is ignored for partly available allocations
    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Partly available'
    new.form['start'] = '2015-08-22'
    new.form['end'] = '2015-08-22'
    new.form['start_time'] = '10:00'
    new.form['end_time'] = '14:00'
    new.form['is_partly_available'] = 'yes'
    new.form['reservation_range_is_adjustable'] = 'yes'
    new.form.submit()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-22&end=2015-08-22'
    )
    assert len(slots.json) == 1
    assert slots.json[0]['partlyAvailable'] is True
    assert slots.json[0]['adjustableRange'] is False

    # as well as for whole day allocations
    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Whole day'
    new.form['start'] = '2015-08-23'
    new.form['end'] = '2015-08-23'
    new.form['as_whole_day'] = 'yes'
    new.form['is_partly_available'] = 'no'
    new.form['reservation_range_is_adjustable'] = 'yes'
    new.form.submit()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-23&end=2015-08-23'
    )
    assert len(slots.json) == 1
    assert slots.json[0]['wholeDay'] is True
    assert slots.json[0]['adjustableRange'] is False


def test_allocation_visibility(client: Client) -> None:
    client.login_admin()

    new = client.get('/resources').click('Raum')
    new.form['title'] = 'Meeting Room'
    new.form.submit()

    # 12:00 - 14:00 private
    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Period 1'
    new.form['start'] = '2015-08-20'
    new.form['end'] = '2015-08-20'
    new.form['start_time'] = '12:00'
    new.form['end_time'] = '14:00'
    new.form['is_partly_available'] = 'no'
    new.form['access'] = 'private'
    new.form.submit()

    # 14:00 - 16:00 member
    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Period 2'
    new.form['start'] = '2015-08-20'
    new.form['end'] = '2015-08-20'
    new.form['start_time'] = '14:00'
    new.form['end_time'] = '16:00'
    new.form['is_partly_available'] = 'no'
    new.form['access'] = 'member'
    new.form.submit()

    # 16:00 - 18:00 public
    new = client.get('/resource/meeting-room/new-rule')
    new.form['title'] = 'Period 3'
    new.form['start'] = '2015-08-20'
    new.form['end'] = '2015-08-20'
    new.form['start_time'] = '16:00'
    new.form['end_time'] = '18:00'
    new.form['is_partly_available'] = 'no'
    new.form['access'] = 'public'
    new.form.submit()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-20&end=2015-08-20'
    )

    assert len(slots.json) == 3
    assert slots.json[0]['start'] == '2015-08-20T12:00:00+02:00'
    assert slots.json[0]['end'] == '2015-08-20T14:00:00+02:00'
    assert slots.json[1]['start'] == '2015-08-20T14:00:00+02:00'
    assert slots.json[1]['end'] == '2015-08-20T16:00:00+02:00'
    assert slots.json[2]['start'] == '2015-08-20T16:00:00+02:00'
    assert slots.json[2]['end'] == '2015-08-20T18:00:00+02:00'

    client.logout()
    client.login_member()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-20&end=2015-08-20'
    )

    assert len(slots.json) == 2
    assert slots.json[0]['start'] == '2015-08-20T14:00:00+02:00'
    assert slots.json[0]['end'] == '2015-08-20T16:00:00+02:00'
    assert slots.json[1]['start'] == '2015-08-20T16:00:00+02:00'
    assert slots.json[1]['end'] == '2015-08-20T18:00:00+02:00'

    client.logout()

    slots = client.get(
        '/resource/meeting-room/slots?start=2015-08-20&end=2015-08-20'
    )

    assert len(slots.json) == 1
    assert slots.json[0]['start'] == '2015-08-20T16:00:00+02:00'
    assert slots.json[0]['end'] == '2015-08-20T18:00:00+02:00'


def test_allocation_holidays(client: Client) -> None:
    client.login_admin()

    page = client.get('/holiday-settings')
    page.select_checkbox('cantonal_holidays', 'Zürich')
    page.form.submit()

    # allocations that are made during holidays
    page = client.get('/resources').click('Raum')
    page.form['title'] = 'Foo'
    page.form.submit()

    new = client.get('/resource/foo/new-rule')
    new.form['title'] = 'Period 1'
    new.form['start'] = '2019-07-30'
    new.form['end'] = '2019-08-02'
    new.form['start_time'] = '07:00'
    new.form['end_time'] = '12:00'
    new.form['on_holidays'] = 'yes'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get('/resource/foo/slots?start=2019-07-29&end=2019-08-03')

    assert len(slots.json) == 5
    # the first slot is the national holiday
    assert slots.json[0]['title'] == 'Nationalfeiertag'
    assert slots.json[0]['start'] == '2019-08-01'
    assert slots.json[1]['start'].startswith('2019-07-30')
    assert slots.json[2]['start'].startswith('2019-07-31')
    assert slots.json[3]['start'].startswith('2019-08-01')
    assert slots.json[4]['start'].startswith('2019-08-02')

    # allocations that are not made during holidays
    page = client.get('/resources').click('Raum')
    page.form['title'] = 'Bar'
    page.form.submit()

    new = client.get('/resource/bar/new-rule')
    new.form['title'] = 'Period 2'
    new.form['start'] = '2019-07-30'
    new.form['end'] = '2019-08-02'
    new.form['start_time'] = '07:00'
    new.form['end_time'] = '12:00'
    new.form['on_holidays'] = 'no'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get('/resource/bar/slots?start=2019-07-29&end=2019-08-03')

    assert len(slots.json) == 4
    assert slots.json[0]['title'] == 'Nationalfeiertag'
    assert slots.json[0]['start'] == '2019-08-01'
    assert slots.json[1]['start'].startswith('2019-07-30')
    assert slots.json[2]['start'].startswith('2019-07-31')
    assert slots.json[3]['start'].startswith('2019-08-02')


def test_allocation_other_holidays_with_year(client: Client) -> None:
    client.login_admin()

    # a year-specific other holiday only counts for that year
    page = client.get('/holiday-settings')
    page.form['other_holidays'] = '30.07.2019 - One time only'
    page.form.submit()

    # the value round-trips through the form keeping the year
    page = client.get('/holiday-settings')
    assert '30.07.2019 - One time only' in page.form['other_holidays'].value

    page = client.get('/resources').click('Raum')
    page.form['title'] = 'Foo'
    page.form.submit()

    new = client.get('/resource/foo/new-rule')
    new.form['title'] = 'Period 1'
    new.form['start'] = '2019-07-30'
    new.form['end'] = '2019-07-31'
    new.form['start_time'] = '07:00'
    new.form['end_time'] = '12:00'
    new.form['on_holidays'] = 'no'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    # the 30th of July 2019 is skipped as a holiday, so only the 31st has
    # an allocation slot (the 30th only shows up as a holiday marker)
    slots = client.get('/resource/foo/slots?start=2019-07-29&end=2019-08-01')
    assert len(slots.json) == 2
    assert slots.json[0]['title'] == 'One time only'
    assert slots.json[0]['start'] == '2019-07-30'
    assert slots.json[1]['start'].startswith('2019-07-31')

    # but the same day in another year is a regular day
    new = client.get('/resource/foo/new-rule')
    new.form['title'] = 'Period 2'
    new.form['start'] = '2020-07-30'
    new.form['end'] = '2020-07-31'
    new.form['start_time'] = '07:00'
    new.form['end_time'] = '12:00'
    new.form['on_holidays'] = 'no'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get('/resource/foo/slots?start=2020-07-29&end=2020-08-01')
    assert len(slots.json) == 2
    assert slots.json[0]['start'].startswith('2020-07-30')
    assert slots.json[1]['start'].startswith('2020-07-31')


def test_allocation_school_holidays(client: Client) -> None:
    client.login_admin()

    page = client.get('/holiday-settings')
    page.form['school_holidays'] = '31.07.2019 - 01.08.2019'
    page.form.submit()

    # allocations that are made during holidays
    page = client.get('/resources').click('Raum')
    page.form['title'] = 'Foo'
    page.form.submit()

    new = client.get('/resource/foo/new-rule')
    new.form['title'] = 'Period 1'
    new.form['start'] = '2019-07-30'
    new.form['end'] = '2019-08-02'
    new.form['start_time'] = '07:00'
    new.form['end_time'] = '12:00'
    new.form['during_school_holidays'] = 'yes'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get('/resource/foo/slots?start=2019-07-29&end=2019-08-03')

    assert len(slots.json) == 5
    # the first slot is the holiday itself
    assert slots.json[0]['title'] == 'Schulferien'
    assert slots.json[0]['start'] == '2019-07-31'
    assert slots.json[0]['end'] == '2019-08-02'
    assert slots.json[1]['start'].startswith('2019-07-30')
    assert slots.json[2]['start'].startswith('2019-07-31')
    assert slots.json[3]['start'].startswith('2019-08-01')
    assert slots.json[4]['start'].startswith('2019-08-02')

    # allocations that are not made during holidays
    page = client.get('/resources').click('Raum')
    page.form['title'] = 'Bar'
    page.form.submit()

    new = client.get('/resource/bar/new-rule')
    new.form['title'] = 'Period 2'
    new.form['start'] = '2019-07-30'
    new.form['end'] = '2019-08-02'
    new.form['start_time'] = '07:00'
    new.form['end_time'] = '12:00'
    new.form['during_school_holidays'] = 'no'
    new.form['is_partly_available'] = 'no'
    new.form.submit()

    slots = client.get('/resource/bar/slots?start=2019-07-29&end=2019-08-03')

    assert len(slots.json) == 3
    assert slots.json[0]['title'] == 'Schulferien'
    assert slots.json[0]['start'] == '2019-07-31'
    assert slots.json[0]['end'] == '2019-08-02'
    assert slots.json[1]['start'].startswith('2019-07-30')
    assert slots.json[2]['start'].startswith('2019-08-02')


@pytest.mark.parametrize('logged_in,expected_owner', [
    # anonymous requester -> messages attributed to the auto-accept user
    (False, 'autoaccept@example.org'),
    # logged-in requester -> messages attributed to that logged-in user
    (True, 'admin@example.org'),
])
@freeze_time('2015-08-28', tick=True)
def test_auto_accept_reservations(
    client: Client,
    logged_in: bool,
    expected_owner: str,
) -> None:
    # prepare the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Note = ___'
    resource.pick_up = 'You can pick it up at the counter'
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)),
        whole_day=True,
        quota=4,
        quota_limit=4,
    )

    reserve = client.bound_reserve(allocations[0])

    # add a distinct admin as the configured auto-accept user, so we can
    # tell it apart from a logged-in requester (OGC-3256)
    UserCollection(client.app.session()).add(
        username='autoaccept@example.org', password='hunter2', role='admin'
    )
    transaction.commit()

    # configure auto-accept via a separate admin client, so the requester
    # below can stay anonymous
    admin_client = client.spawn()
    admin_client.login_admin()
    settings = admin_client.get('/ticket-settings')
    settings.form['ticket_auto_accepts'] = ['RSV']
    settings.form['auto_closing_user'] = 'autoaccept@example.org'
    settings.form.submit()

    # the requester is either anonymous or the logged-in admin
    if logged_in:
        client.login_admin()

    # create a reservation
    result = reserve(quota=4, whole_day=True)
    assert result.json == {'success': True}

    # and fill out the form
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['note'] = 'Foobar'

    page = formular.form.submit().follow().form.submit().follow()

    assert 'Ihr Anliegen wurde abgeschlossen' in page
    assert 'Die Reservationen wurden angenommen' in page
    assert len(os.listdir(client.app.maildir)) == 1
    message = client.get_email(0)
    assert message is not None
    assert 'Tageskarte - 28.08.2015 - Angenommen' in message['Subject']
    assert 'Foobar' in message['TextBody']
    assert message['Attachments']
    _, pdf_content = extract_pdf_info(
        BytesIO(b64decode(message['Attachments'][0]['Content']))
    )
    assert 'Tageskarte' in pdf_content
    assert '28.08.2015' in pdf_content
    assert 'Ganztägig' in pdf_content

    # close the ticket and check not email is sent
    tickets = admin_client.get('/tickets/ALL/closed')
    assert 'RSV-' in tickets

    # Test display of status page of ticket
    # Generic message, shown when ticket is open or closed
    assert 'Ihre Anfrage wurde erfolgreich abgeschlossen' not in page
    assert 'You can pick it up at the counter' in page

    # the auto-accept activity messages are attributed to the acting user
    session = client.app.session()
    ticket_obj = TicketCollection(session).query().filter_by(
        handler_code='RSV').one()
    messages = ticket_message_owners(session, ticket_obj)
    assert messages['accepted'] == expected_owner
    assert messages['closed'] == expected_owner


@freeze_time('2015-08-28', tick=True)
def test_blocker_views(client: Client) -> None:
    # prepare the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Note = ___'
    resource.pick_up = 'You can pick it up at the counter'
    transaction.commit()

    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context, virtual=True)

    add_blocker = client.bound_add_blocker(resource)

    client.login_admin()

    # create a blocker
    result = add_blocker('2015-08-29', whole_day=True, reason='Cleaning')
    assert result.json == {'success': True}

    blocker = scheduler.managed_blockers().one()
    assert blocker.reason == 'Cleaning'

    # change the reason
    client.post(
        f'/reservation-blocker/{blocker.resource}/{blocker.id}/set-reason'
        f'?blocker-id={blocker.id}&reason=No+reason'
        f'&csrf-token={client.csrf_token}'
    )

    blocker = scheduler.managed_blockers().one()
    assert blocker.reason == 'No reason'

    # adjust the time
    new_start = blocker.display_start() + timedelta(hours=1)
    new_end = blocker.display_end() - timedelta(hours=1)
    result = client.post(
        f'/reservation-blocker/{blocker.resource}/{blocker.id}/adjust'
        f'?blocker-id={blocker.id}&start={quote(new_start.isoformat())}'
        f'&end={quote(new_end.isoformat())}&csrf-token={client.csrf_token}'
    )
    assert result.json == {'success': True}

    blocker = scheduler.managed_blockers().one()
    assert blocker.display_start() == new_start
    assert blocker.display_end() == new_end

    # delete the blocker
    client.delete(
        f'/reservation-blocker/{blocker.resource}/{blocker.id}'
        f'?csrf-token={client.csrf_token}'
    )
    assert scheduler.managed_blockers().one_or_none() is None


    # test legacy blockers
    # (blockers that were not created on the virtual resource)
    transaction.begin()
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)
    scheduler.allocate(
        dates=(datetime(2015, 8, 30), datetime(2015, 8, 30)),
        whole_day=True,
        partly_available=True,
    )
    scheduler.add_blocker(
        dates=(datetime(2015, 8, 30), datetime(2015, 8, 30, 23, 59)),
        reason='Cleaning'
    )
    transaction.commit()

    blocker = scheduler.managed_blockers().one()
    assert blocker.reason == 'Cleaning'

    # change the reason
    client.post(
        f'/reservation-blocker/{blocker.resource}/{blocker.id}/set-reason'
        f'?blocker-id={blocker.id}&reason=No+reason'
        f'&csrf-token={client.csrf_token}'
    )

    blocker = scheduler.managed_blockers().one()
    assert blocker.reason == 'No reason'

    # adjust the time
    new_start = blocker.display_start() + timedelta(hours=1)
    new_end = blocker.display_end() - timedelta(hours=1)
    result = client.post(
        f'/reservation-blocker/{blocker.resource}/{blocker.id}/adjust'
        f'?blocker-id={blocker.id}&start={quote(new_start.isoformat())}'
        f'&end={quote(new_end.isoformat())}&csrf-token={client.csrf_token}'
    )
    assert result.json == {'success': True}

    blocker = scheduler.managed_blockers().one()
    assert blocker.display_start() == new_start
    assert blocker.display_end() == new_end

    # delete the blocker
    client.delete(
        f'/reservation-blocker/{blocker.resource}/{blocker.id}'
        f'?csrf-token={client.csrf_token}'
    )
    assert scheduler.managed_blockers().one_or_none() is None

    # legacy blockers on non partly available allocations can only
    # be adjusted when the reservation range is adjustable
    transaction.begin()
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)
    allocation, = scheduler.allocate(
        dates=(datetime(2015, 8, 31, 10), datetime(2015, 8, 31, 14)),
        partly_available=False,
    )
    scheduler.add_blocker(
        dates=(datetime(2015, 8, 31, 11), datetime(2015, 8, 31, 12)),
        reason='Cleaning'
    )
    transaction.commit()

    blocker = scheduler.managed_blockers().one()
    new_start = blocker.display_start() + timedelta(hours=1)
    new_end = blocker.display_end() + timedelta(hours=1)
    assert client.post(
        f'/reservation-blocker/{blocker.resource}/{blocker.id}/adjust'
        f'?blocker-id={blocker.id}&start={quote(new_start.isoformat())}'
        f'&end={quote(new_end.isoformat())}'
        f'&csrf-token={client.csrf_token}'
    ).json == {
        'success': False,
        'message': 'Diese Sperrzeit kann nicht angepasst werden'
    }

    transaction.begin()
    allocation = scheduler.allocations_in_range(
        datetime(2015, 8, 31, 10), datetime(2015, 8, 31, 14)).one()
    allocation.data = {'adjustable_reservation_range': True}
    transaction.commit()

    assert client.post(
        f'/reservation-blocker/{blocker.resource}/{blocker.id}/adjust'
        f'?blocker-id={blocker.id}&start={quote(new_start.isoformat())}'
        f'&end={quote(new_end.isoformat())}'
        f'&csrf-token={client.csrf_token}'
    ).json == {'success': True}
    blocker = scheduler.managed_blockers().one()
    assert blocker.display_start().hour == 12
    assert blocker.display_end().hour == 13


@pytest.mark.parametrize(
    'reject_type', ['reject-all', 'reject-all-with-message']
)
@freeze_time('2015-08-28', tick=True)
@patch('onegov.websockets.integration.connect')
@patch('onegov.websockets.integration.authenticate')
@patch('onegov.websockets.integration.broadcast')
def test_reserve_allocation(
    broadcast: MagicMock,
    authenticate: MagicMock,
    connect: MagicMock,
    client: Client,
    reject_type: str,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Note = ___'
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)),
        whole_day=True,
        quota=4,
        quota_limit=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    result = reserve(quota=4, whole_day=True)
    assert result.json == {'success': True}
    assert result.headers['X-IC-Trigger'] == 'rc-reservations-changed'

    # and fill out the form
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['note'] = 'Foobar'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # make sure the resulting reservation has no session_id set
    ids = [r.session_id for r in scheduler.managed_reservations()]
    assert not any(ids)

    # try to create another reservation the same time
    result = reserve(quota=4, whole_day=True)
    assert result.json == {
        'success': False,
        'message': 'Der gewünschte Zeitraum ist nicht mehr verfügbar.',
    }

    assert result.headers['X-IC-Trigger'] == 'rc-reservation-error'
    assert json.loads(result.headers['X-IC-Trigger-Data']) == result.json

    # try deleting the allocation with the existing reservation
    client.login_admin()

    slots = client.get(
        ('/resource/tageskarte/slots?start=2015-08-28&end=2015-08-28')
    )

    assert len(slots.json) == 1

    response = client.delete(client.extract_href(slots.json[0]['actions'][3]))
    result = json.loads(response.headers['X-IC-Trigger-Data'])
    assert result == {
        'success': False,
        'message': (
            'Eine bestehende Reservation wäre von der gewünschten Änderung '
            'betroffen.'
        ),
    }

    # open the created ticket
    client.login_supporter()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert 'Foobar' in ticket
    assert '28. August 2015' in ticket
    assert '4' in ticket

    # the resource title is shown prominently as a ticket subtitle
    assert 'Tageskarte' in ticket.pyquery('.ticket-group-subtitle').text()

    # accept it
    assert 'Alle Reservationen annehmen' in ticket
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    assert 'Alle Reservationen annehmen' not in ticket
    assert len(os.listdir(client.app.maildir)) == 2

    message = client.get_email(1)['TextBody']
    assert 'Tageskarte' in message
    assert '28. August 2015' in message
    assert '4' in message

    assert connect.call_count == 1
    assert authenticate.call_count == 1
    assert broadcast.call_count == 1
    assert broadcast.call_args[0][3]['event'] == 'browser-notification'
    assert broadcast.call_args[0][3]['title'] == 'Neues Ticket'
    assert broadcast.call_args[0][3]['created']

    # edit its details
    details = ticket.click('Details bearbeiten')
    details.form['note'] = '0xdeadbeef'
    ticket = details.form.submit().follow()

    assert '0xdeadbeef' in ticket

    # reject it
    assert client.app.session().query(Reservation).count() == 1
    assert client.app.session().query(FormSubmission).count() == 1

    if reject_type == 'reject-all':
        link = ticket.pyquery('a.delete-link')[0].attrib['ic-get-from']
        ticket = client.get(link).follow()
    elif reject_type == 'reject-all-with-message':
        link = ticket.pyquery('a.delete-link')[1].attrib['href']
        comment = client.get(link)
        comment.form['text'] = 'Sorry!'
        ticket = comment.form.submit().follow()
    else:
        raise AssertionError('Unknown reject type')

    assert client.app.session().query(Reservation).count() == 0
    assert client.app.session().query(FormSubmission).count() == 0

    assert 'Der hinterlegte Datensatz wurde entfernt' in ticket
    assert '28. August 2015' in ticket
    assert '4' in ticket
    assert '0xdeadbeef' in ticket

    assert len(os.listdir(client.app.maildir)) == 3

    message = client.get_email(2)['TextBody']
    assert 'Tageskarte' in message
    assert '28. August 2015' in message
    assert '4' in message

    # close the ticket
    ticket.click('Ticket abschliessen')

    assert len(os.listdir(client.app.maildir)) == 4


@freeze_time('2015-08-28', tick=True)
@patch('onegov.websockets.integration.connect')
@patch('onegov.websockets.integration.authenticate')
@patch('onegov.websockets.integration.broadcast')
def test_internal_reserve(
    broadcast: MagicMock,
    authenticate: MagicMock,
    connect: MagicMock,
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    resource.definition = 'Note = ___'
    transaction.commit()

    resource = resources.by_name('konferenzraum')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context, virtual=True)
    reserve = client.bound_internal_reserve(resource)

    # create a reservation
    client.login_admin()
    result = reserve('2015-08-28', whole_day=True)
    assert result.json == {'success': True}
    assert result.headers['X-IC-Trigger'] == 'rc-reservations-changed'

    # and fill out the form
    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'
    formular.form['note'] = 'Foobar'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # make sure the resulting reservation has no session_id set
    ids = [r.session_id for r in scheduler.managed_reservations()]
    assert not any(ids)

    # try to create another reservation the same time
    result = reserve('2015-08-28', whole_day=True)
    assert result.json == {
        'success': False,
        'message': 'Der gewünschte Zeitraum ist nicht mehr verfügbar.',
    }

    assert result.headers['X-IC-Trigger'] == 'rc-reservation-error'
    assert json.loads(result.headers['X-IC-Trigger-Data']) == result.json

    # open the created ticket
    client.login_supporter()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert 'Foobar' in ticket
    assert '28. August 2015' in ticket
    assert '4' in ticket

    # the resource title is shown prominently as a ticket subtitle
    assert 'Konferenzraum' in ticket.pyquery('.ticket-group-subtitle').text()

    # accept it
    assert 'Alle Reservationen annehmen' in ticket
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    assert 'Alle Reservationen annehmen' not in ticket
    assert len(os.listdir(client.app.maildir)) == 2

    message = client.get_email(1)['TextBody']
    assert 'Konferenzraum' in message
    assert '28. August 2015' in message
    assert '4' in message

    assert connect.call_count == 1
    assert authenticate.call_count == 1
    assert broadcast.call_count == 1
    assert broadcast.call_args[0][3]['event'] == 'browser-notification'
    assert broadcast.call_args[0][3]['title'] == 'Neues Ticket'
    assert broadcast.call_args[0][3]['created']

    # edit its details
    details = ticket.click('Details bearbeiten')
    details.form['note'] = '0xdeadbeef'
    ticket = details.form.submit().follow()

    assert '0xdeadbeef' in ticket

    # reject it
    assert client.app.session().query(Reservation).count() == 1
    assert client.app.session().query(FormSubmission).count() == 1

    link = ticket.pyquery('a.delete-link')[0].attrib['ic-get-from']
    ticket = client.get(link).follow()

    assert client.app.session().query(Reservation).count() == 0
    assert client.app.session().query(FormSubmission).count() == 0

    assert 'Der hinterlegte Datensatz wurde entfernt' in ticket
    assert '28. August 2015' in ticket
    assert '4' in ticket
    assert '0xdeadbeef' in ticket

    assert len(os.listdir(client.app.maildir)) == 3

    message = client.get_email(2)['TextBody']
    assert 'Konferenzraum' in message
    assert '28. August 2015' in message
    assert '4' in message

    # close the ticket
    ticket.click('Ticket abschliessen')

    assert len(os.listdir(client.app.maildir)) == 4


@freeze_time('2015-08-28', tick=True)
def test_accept_reservation_with_pdf(client: Client) -> None:
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocation = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)),
        whole_day=True,
        quota=1,
        quota_limit=1,
    )[0]
    reserve = client.bound_reserve(allocation)
    transaction.commit()

    assert reserve(quota=1, whole_day=True).json == {'success': True}
    form = client.get('/resource/tageskarte/form').form
    form['email'] = 'info@example.org'
    ticket_status = form.submit().follow().form.submit().follow()
    status_url = ticket_status.request.url

    client.login_admin()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    accept = ticket.click('Alle annehmen mit Kommentar')
    assert 'files' in accept.form.fields

    pdf_path = module_path('tests.onegov.org', 'fixtures/sample.pdf')
    with open(pdf_path, 'rb') as pdf:
        pdf_content = pdf.read()
    accept.form['text'] = 'Ihre Bewilligung ist im Anhang.'
    accept.form.set(
        'files',
        [Upload('bewilligung.pdf', pdf_content, 'application/pdf')],
        -1
    )
    ticket = accept.form.submit().follow()

    email = client.get_email(1)
    attachments = {
        attachment['Name']: b64decode(attachment['Content'])
        for attachment in email['Attachments']
    }
    assert len(attachments) == 2
    assert any(
        name.endswith('-reservations-summary.pdf') for name in attachments
    )
    assert 'bewilligung.pdf' in attachments
    assert attachments['bewilligung.pdf'] == pdf_content

    messages = json.loads(
        ticket.pyquery('div.timeline').attr('data-feed-data')
    )['messages']
    message_html = next(
        message['html']
        for message in messages
        if 'bewilligung.pdf' in message['html']
    )
    file_url = re.search(r'href="([^"]+)">bewilligung.pdf', message_html)
    assert file_url is not None

    anonymous = client.spawn()
    status = anonymous.get(status_url)
    assert 'bewilligung.pdf' in status
    response = anonymous.get(file_url.group(1))
    assert response.body == pdf_content


@freeze_time('2015-08-28', tick=True)
@patch('onegov.websockets.integration.connect')
@patch('onegov.websockets.integration.authenticate')
@patch('onegov.websockets.integration.broadcast')
def test_reserve_with_tag(
    broadcast: MagicMock,
    authenticate: MagicMock,
    connect: MagicMock,
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Note = ___'
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)),
        whole_day=True,
        quota=4,
        quota_limit=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    client.login_admin()

    settings = client.get('/ticket-settings')
    settings.form['ticket_tags'] = (
        '- Test 1:\n'
        '    Note: Default Note\n'
        '    Foo: Bar\n'
        '- Test 2:\n'
        '    Foo: Baz\n'
    )
    settings.form.submit().follow()

    # create a reservation
    result = reserve(quota=4, whole_day=True)
    assert result.json == {'success': True}
    assert result.headers['X-IC-Trigger'] == 'rc-reservations-changed'

    # and fill out the form
    formular = client.get('/resource/tageskarte/form')
    formular.form['ticket_tag'] = 'Test 1'
    formular.form['email'] = 'info@example.org'
    formular.form['note'] = 'Foobar'
    formular.form.submit().follow().form.submit().follow()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    assert 'RSV-' in ticket.text
    assert '<dt>Foo</dt><dd>Bar</dd>' in ticket.text
    assert '<dt>Foo</dt><dd>Baz</dd>' not in ticket.text
    assert 'Test 1' in ticket.text
    assert 'Test 2' not in ticket.text
    assert 'Foobar' in ticket.text
    assert 'Default Note' not in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # make sure the resulting reservation has no session_id set
    ids = [r.session_id for r in scheduler.managed_reservations()]
    assert not any(ids)

    # change the selected tag
    change_tag = ticket.click(href='change-tag')
    change_tag.form['tag'] = 'Test 2'
    ticket = change_tag.form.submit().follow()
    assert '<dt>Foo</dt><dd>Bar</dd>' not in ticket.text
    assert '<dt>Foo</dt><dd>Baz</dd>' in ticket.text
    assert 'Test 1' not in ticket.text
    assert 'Test 2' in ticket.text
    assert 'Foobar' in ticket.text
    assert 'Default Note' not in ticket.text


@freeze_time('2015-08-28', tick=True)
def test_reserve_allocation_partially(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve('10:00', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_admin()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert 'info@example.org' in ticket
    assert '10:00' in ticket
    assert '12:00' in ticket

    # accept it
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    message = client.get_email(1)['TextBody']
    assert 'Tageskarte' in message
    assert '28. August 2015' in message
    assert '10:00' in message
    assert '12:00' in message

    # see if the slots are partitioned correctly
    url = '/resource/tageskarte/slots?start=2015-08-01&end=2015-08-30'
    slots = client.get(url).json
    assert slots[0]['partitions'] == [[50.0, True], [50.0, False]]


@freeze_time('2015-08-28', tick=True)
def test_reserve_allocation_change_email(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve('10:00', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_admin()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    assert ticket.pyquery('.ticket-submitter-email a').text() == (
        'info@example.org'
    )

    # change the email
    client.post(
        ticket.pyquery('.ticket-submitter-email').attr('data-edit'),
        {'email': 'new@example.org'},
    )
    ticket = client.get(ticket.request.url)
    assert 'E-Mail Adresse des Antragstellers geändert' in ticket
    assert ticket.pyquery('.ticket-submitter-email a').text() == (
        'new@example.org'
    )


@pytest.mark.parametrize('internal', [False, True])
# NOTE: We're at UTC+2 in summertime in Europe/Zurich
@freeze_time('2015-08-28 07:15:00', tick=True)
def test_reserve_adjustment_pre_acceptance(
    client: Client,
    internal: bool,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 9), datetime(2015, 8, 28, 13)),
        whole_day=False,
        partly_available=True,
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()
    if internal:
        resource = resources.by_name('konferenzraum')
        assert resource is not None
        reserve = partial(
            client.bound_internal_reserve(resource),
            '2015-08-28'
        )
        client.login_editor()

    # create a reservation
    assert reserve('10:00', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_admin()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert 'info@example.org' in ticket
    assert '10:00' in ticket
    assert '12:00' in ticket
    assert 'Anpassen' in ticket

    # try an invalid adjustment
    adjust = ticket.click('Anpassen', index=0)
    if not internal:
        adjust.form['end_time'] = '13:05'
        adjust = adjust.form.submit()
        assert 'Zeitraum liegt ausserhalb' in adjust

    # try another invalid adjustment
    adjust.form['start_time'] = '09:00'
    adjust.form['end_time'] = '12:00'
    adjust = adjust.form.submit()
    assert 'kann nicht in die Vergangenheit verschoben werden' in adjust

    # adjust it (valid this time)
    adjust.form['start_time'] = '10:00'
    adjust.form['end_time'] = '11:00'
    ticket = adjust.form.submit().follow()
    assert '10:00' in ticket
    assert '11:00' in ticket

    # accept it
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    message = client.get_email(1)['TextBody']
    assert 'Konferenzraum' in message
    assert '28. August 2015' in message
    assert '10:00' in message
    assert '11:00' in message

    # see if the slots are partitioned correctly
    url = '/resource/konferenzraum/slots?start=2015-08-01&end=2015-08-30'
    slots = client.get(url).json
    assert slots[0]['partitions'] == [
        [25.0, False],
        [25.0, True],
        [50.0, False],
    ]


@pytest.mark.parametrize('internal', [False, True])
@freeze_time('2015-08-28', tick=True)
def test_reserve_adjustment_post_acceptance(
    client: Client,
    internal: bool,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()
    if internal:
        resource = resources.by_name('konferenzraum')
        assert resource is not None
        reserve = partial(
            client.bound_internal_reserve(resource),
            '2015-08-28'
        )
        client.login_editor()

    # create a reservation
    assert reserve('10:00', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_admin()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert 'info@example.org' in ticket
    assert '10:00' in ticket
    assert '12:00' in ticket
    assert 'Anpassen' in ticket

    # accept it
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    # it can still be adjusted
    assert 'Anpassen' in ticket
    adjust = ticket.click('Anpassen', index=0)
    # but there is a warning
    assert 'Diese Reservation wurde bereits angenommen' in adjust
    adjust.form['start_time'] = '10:00'
    adjust.form['end_time'] = '11:00'
    ticket = adjust.form.submit().follow()
    assert '10:00' in ticket
    assert '11:00' in ticket

    # see if the slots are partitioned correctly
    url = '/resource/konferenzraum/slots?start=2015-08-01&end=2015-08-30'
    slots = client.get(url).json
    assert slots[0]['partitions'] == [[25.0, True], [75.0, False]]


@freeze_time('2015-08-28', tick=True)
def test_reserve_allocation_adjustable_range(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=False,
        quota=2,
        quota_limit=2,
        data={'adjustable_reservation_range': True},
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    url = '/resource/konferenzraum/slots?start=2015-08-28&end=2015-08-28'
    slots = client.get(url).json
    assert len(slots) == 1
    assert slots[0]['partlyAvailable'] is False
    assert slots[0]['adjustableRange'] is True
    assert slots[0]['quotaLeft'] == 2

    # we can't reserve outside the allocation or more than the quota
    assert reserve('09:00', '12:00').json['success'] is False
    assert reserve('10:00', '12:00', quota=3).json['success'] is False

    # but we can reserve a shorter time range
    assert reserve('11:00', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    session = client.app.session()
    reservation = session.query(CustomReservation).one()
    assert reservation.display_start() == standardize_date(
        datetime(2015, 8, 28, 11), 'Europe/Zurich')
    assert reservation.display_end() == standardize_date(
        datetime(2015, 8, 28, 12), 'Europe/Zurich')
    assert reservation.is_adjustable

    # open the created ticket
    client.login_admin()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    assert '11:00' in ticket
    assert '12:00' in ticket
    assert 'Anpassen' in ticket

    # try an invalid adjustment
    adjust = ticket.click('Anpassen', index=0)
    adjust.form['end_time'] = '14:05'
    adjust = adjust.form.submit()
    assert 'Zeitraum liegt ausserhalb' in adjust

    # adjust it (valid this time)
    adjust.form['start_time'] = '10:30'
    adjust.form['end_time'] = '13:30'
    ticket = adjust.form.submit().follow()
    assert '10:30' in ticket
    assert '13:30' in ticket

    # accept it
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    # the reservation blocks the entire allocation, but only one quota
    slots = client.get(url).json
    assert slots[0]['quotaLeft'] == 1
    assert slots[0]['partitions'] == [[100.0, False]]

    # adding a reservation keeps the selected time range
    add = ticket.click('Reservation hinzufügen', index=0)
    add.form['date'] = '2015-08-28'
    add.form['whole_day'] = 'no'
    add.form['start_time'] = '12:00'
    add.form['end_time'] = '13:00'
    ticket = add.form.submit().follow()
    assert '12:00' in ticket
    assert '13:00' in ticket

    session.expire_all()
    reservations = session.query(CustomReservation).order_by(
        CustomReservation.start).all()
    assert len(reservations) == 2
    assert reservations[1].display_start() == standardize_date(
        datetime(2015, 8, 28, 12), 'Europe/Zurich')
    assert reservations[1].display_end() == standardize_date(
        datetime(2015, 8, 28, 13), 'Europe/Zurich')

    # now the allocation is fully reserved
    slots = client.get(url).json
    assert slots[0]['quotaLeft'] == 0
    assert slots[0]['partitions'] == [[100.0, True]]

    # so no other time range can be reserved either
    client.logout()
    assert reserve('13:00', '14:00').json['success'] is False


@freeze_time('2015-08-28', tick=True)
def test_reserve_allocation_non_adjustable_range(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=False,
        quota=2,
        quota_limit=2,
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    url = '/resource/konferenzraum/slots?start=2015-08-28&end=2015-08-28'
    slots = client.get(url).json
    assert slots[0]['adjustableRange'] is False

    # the selected time range gets ignored
    assert reserve('11:00', '12:00').json == {'success': True}

    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'
    formular.form.submit().follow().form.submit().follow()

    reservation = client.app.session().query(CustomReservation).one()
    assert reservation.display_start() == standardize_date(
        datetime(2015, 8, 28, 10), 'Europe/Zurich')
    assert reservation.display_end() == standardize_date(
        datetime(2015, 8, 28, 14), 'Europe/Zurich')
    assert not reservation.is_adjustable


@freeze_time('2015-08-28', tick=True)
def test_reserve_allocation_adjustment_invoice_change(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_hour'
    resource.price_per_hour = 10.00
    resource.payment_method = 'manual'
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve('10:00', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_admin()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert 'info@example.org' in ticket
    assert '10:00' in ticket
    assert '12:00' in ticket
    assert 'Anpassen' in ticket
    assert '20.00' in ticket

    # adjust it
    adjust = ticket.click('Anpassen', index=0)
    adjust.form['start_time'] = '10:00'
    adjust.form['end_time'] = '11:00'
    ticket = adjust.form.submit().follow()
    assert '10:00' in ticket
    assert '11:00' in ticket
    assert '10.00' in ticket

    # mark as paid
    assert ticket.pyquery('.payment-state').text() == 'Offen'
    client.post(ticket.pyquery('.mark-as-paid').attr('ic-post-to'))
    ticket = client.get(ticket.request.url)

    # try to adjust it again (invalid since it changes the price)
    adjust = ticket.click('Anpassen', index=0)
    adjust.form['start_time'] = '10:00'
    adjust.form['end_time'] = '12:00'
    adjust = adjust.form.submit()
    assert 'die Zahlung ist nicht mehr offen' in adjust

    # try a valid adjustment that doesn't change the price
    adjust.form['start_time'] = '11:00'
    adjust.form['end_time'] = '12:00'
    ticket = adjust.form.submit().follow()
    assert '11:00' in ticket
    assert '12:00' in ticket
    assert '10.00' in ticket


@freeze_time('2015-08-28', tick=True)
def test_reserve_allocation_adjustment_keeps_form_invoice_items(
    client: Client
) -> None:
    # Regression test: Refreshing the invoice from an unrelated form
    # submission (like the adjustment form) used to pick up request.POST
    # as formdata for the reservation form, which cleared multi-checkbox
    # fields and dropped their invoice items.
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_hour'
    resource.price_per_hour = 10.00
    resource.extras_pricing_method = 'one_off'
    resource.payment_method = 'manual'
    resource.definition = textwrap.dedent("""
        Extras =
            [ ] Beamer (5 CHF)
            [ ] Coffee (7 CHF)
        Catering =
            (x) Lunch (20 CHF)
            ( ) None
    """)
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    assert reserve('10:00', '12:00').json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['extras'] = ['Beamer', 'Coffee']
    formular.form['catering'] = 'Lunch'
    ticket = formular.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    def invoice_items() -> dict[str | None, Decimal]:
        session = client.app.session()
        session.expire_all()
        invoice = session.query(TicketInvoice).one()
        return {item.family: item.amount for item in invoice.items}

    assert invoice_items() == {
        None: Decimal('20.00'),
        'price-extras': Decimal('12.00'),
        'price-catering': Decimal('20.00'),
    }

    client.login_admin()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    adjust = ticket.click('Anpassen', index=0)
    adjust.form['start_time'] = '10:00'
    adjust.form['end_time'] = '11:00'
    ticket = adjust.form.submit().follow()
    assert '42.00' in ticket

    assert invoice_items() == {
        None: Decimal('10.00'),
        'price-extras': Decimal('12.00'),
        'price-catering': Decimal('20.00'),
    }


@freeze_time('2015-08-28', tick=True)
def test_reject_one_reservation_does_not_break_sibling_adjust(
    client: Client,
) -> None:
    # Regression test for Sentry issue: two reservations on the same
    # partly_available allocation share the same token. Rejecting one used to
    # delete the sibling's ReservedSlot (because reserved_slots_by_reservation
    # filtered only by allocation_id, not by time range). The sibling's
    # subsequent adjust then raised NoResultFound -> unhandled 500.
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    # One partly_available allocation covering the whole day.
    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 8), datetime(2015, 8, 28, 16)),
        whole_day=False,
        partly_available=True,
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # Two bookings on the same allocation, same session -> same token.
    assert reserve('08:00', '12:00').json == {'success': True}
    assert reserve('13:00', '16:00').json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'user@example.org'
    ticket = formular.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    client.login_admin()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    # Reject the first reservation (08:00-12:00).
    ticket = ticket.click('Absagen', index=0).follow()

    # The second reservation (13:00-16:00) must still be adjustable.
    # Before the fix this raised NoResultFound -> 500 because rejecting
    # the first reservation also deleted the second's ReservedSlot.
    adjust = ticket.click('Anpassen', index=0)
    adjust.form['start_time'] = '13:00'
    adjust.form['end_time'] = '15:00'
    ticket = adjust.form.submit().follow()
    assert '13:00' in ticket
    assert '15:00' in ticket


@freeze_time('2015-08-28', tick=True)
def test_reserve_allocation_add_reservation_invoice_change(
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    resource.pricing_method = 'per_hour'
    resource.price_per_hour = 10.00
    resource.payment_method = 'manual'
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=[
            (datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 12)),
            (datetime(2015, 8, 28, 12), datetime(2015, 8, 28, 14)),
            (datetime(2015, 8, 28, 14), datetime(2015, 8, 28, 16)),
        ],
        whole_day=False,
        partly_available=False,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve('10:00', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_admin()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    assert 'info@example.org' in ticket
    assert '10:00' in ticket
    assert '12:00' in ticket
    assert '20.00' in ticket

    # accept it
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    # try to add a second reservation (invalid time range)
    add = ticket.click('Reservation hinzufügen', index=0)
    add.form['date'] = '2015-08-28'
    add.form['whole_day'] = 'yes'
    assert 'kann nicht teilweise reserviert werden' in add.form.submit()

    # actually add a second reservation
    add = ticket.click('Reservation hinzufügen', index=0)
    add.form['date'] = '2015-08-28'
    add.form['whole_day'] = 'no'
    add.form['start_time'] = '12:00'
    add.form['end_time'] = '14:00'
    ticket = add.form.submit().follow()
    assert '10:00' in ticket
    assert '12:00' in ticket
    assert '14:00' in ticket
    assert '40.00' in ticket
    # the new reservation should already have been accepted
    assert 'Alle Reservationen annehmen' not in ticket

    # mark as paid
    assert ticket.pyquery('.payment-state').text() == 'Offen'
    client.post(ticket.pyquery('.mark-as-paid').attr('ic-post-to'))
    ticket = client.get(ticket.request.url)

    # try to add a third reservation
    add = ticket.click('Reservation hinzufügen', index=0)
    add.form['date'] = '2015-08-28'
    add.form['whole_day'] = 'no'
    add.form['start_time'] = '14:00'
    add.form['end_time'] = '16:00'
    assert 'die Zahlung ist nicht mehr offen' in add.form.submit()


@freeze_time('2015-08-28', tick=True)
def test_reserve_allocation_add_internal_reservation(
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    resource.pricing_method = 'per_hour'
    resource.price_per_hour = 10.00
    resource.payment_method = 'manual'
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=[
            (datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 12)),
            (datetime(2015, 8, 28, 12), datetime(2015, 8, 28, 14)),
            (datetime(2015, 8, 28, 14), datetime(2015, 8, 28, 16)),
        ],
        whole_day=False,
        partly_available=False,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve('10:00', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_admin()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    assert 'info@example.org' in ticket
    assert '10:00' in ticket
    assert '12:00' in ticket
    assert '20.00' in ticket

    # accept it
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    # try to add a second reservation (overlaps existing reservation)
    add = ticket.click('Reservation hinzufügen', index=0)
    add.form['date'] = '2015-08-28'
    add.form['whole_day'] = 'yes'
    add.form['internal'] = 'yes'
    assert 'Zeitraum ist nicht mehr verfügbar' in add.form.submit()

    # actually add a second reservation, it can overlap allocations freely
    add = ticket.click('Reservation hinzufügen', index=0)
    add.form['date'] = '2015-08-28'
    add.form['whole_day'] = 'no'
    add.form['start_time'] = '13:00'
    add.form['end_time'] = '15:00'
    add.form['internal'] = 'yes'
    ticket = add.form.submit().follow()
    assert '10:00' in ticket
    assert '12:00' in ticket
    assert '13:00' in ticket
    assert '15:00' in ticket
    assert '40.00' in ticket
    # the new reservation should already have been accepted
    assert 'Alle Reservationen annehmen' not in ticket

    # mark as paid
    assert ticket.pyquery('.payment-state').text() == 'Offen'
    client.post(ticket.pyquery('.mark-as-paid').attr('ic-post-to'))
    ticket = client.get(ticket.request.url)

    # try to add a third reservation
    add = ticket.click('Reservation hinzufügen', index=0)
    add.form['date'] = '2015-08-28'
    add.form['whole_day'] = 'no'
    add.form['internal'] = 'yes'
    add.form['start_time'] = '15:00'
    add.form['end_time'] = '17:00'
    assert 'die Zahlung ist nicht mehr offen' in add.form.submit()


@freeze_time('2015-08-28', tick=True)
@patch('onegov.pay.models.payment.Payment.sync')
def test_reject_reservation_price_change(
    sync: MagicMock, client: Client
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_item'
    resource.price_per_item = 10.00
    resource.payment_method = 'manual'
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create three reservations
    assert reserve('10:00', '10:30').json == {'success': True}
    assert reserve('11:00', '11:30').json == {'success': True}
    assert reserve('12:00', '12:30').json == {'success': True}

    # and fill out the form
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_supporter()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    assert '28. August 2015' in ticket
    assert '10:00' in ticket
    assert '10:30' in ticket
    assert '11:00' in ticket
    assert '11:30' in ticket
    assert '12:00' in ticket
    assert '12:30' in ticket
    assert '30.00' in ticket

    # reject the final reservation
    assert client.app.session().query(Reservation).count() == 3
    link = ticket.pyquery('a.delete-link')[-1].attrib['ic-get-from']
    ticket = client.get(link).follow()

    assert client.app.session().query(Reservation).count() == 2
    assert '10:00' in ticket
    assert '10:30' in ticket
    assert '11:00' in ticket
    assert '11:30' in ticket
    assert '20.00' in ticket

    # mark as paid
    assert ticket.pyquery('.payment-state').text() == 'Offen'
    client.post(ticket.pyquery('.mark-as-paid').attr('ic-post-to'))
    ticket = client.get(ticket.request.url)

    # try to delete again (payment needs to be open or refunded)
    link = ticket.pyquery('a.delete-link')[-1].attrib['ic-get-from']
    ticket = client.get(link).follow()
    assert 'Zahlung muss rückgängig gemacht werden' in ticket

    # but if it changes the price even an open payment should
    # result it in an error, if it's not a manual payment
    payment = client.app.session().query(Payment).one()
    # HACK: change type of payment to generic so it isn't treated
    #       like a manual payment, even though it's also not an
    #       online payment, we monkeypatch `Payment.sync` so it
    #       doesn't raise. We would still need to monkeypatch
    #       the `sync` of `StripePayment` & co. so this seems safer
    payment.source = 'generic'
    payment.state = 'open'
    with warnings.catch_warnings():
        warnings.filterwarnings(
            action='ignore', message=r'Flushing object', category=exc.SAWarning
        )
        transaction.commit()
    close_all_sessions()
    link = ticket.pyquery('a.delete-link')[-1].attrib['ic-get-from']
    ticket = client.get(link).follow()
    assert 'die Zahlung ist nicht mehr offen' in ticket


@freeze_time('2015-08-28', tick=True)
def test_send_reservation_summary(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(
            (datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
            (datetime(2015, 8, 29, 10), datetime(2015, 8, 29, 14)),
        ),
        whole_day=False,
        partly_available=True,
    )

    reserve1 = client.bound_reserve(allocations[0])
    reserve2 = client.bound_reserve(allocations[1])
    transaction.commit()

    # create a reservation
    assert reserve1('10:00', '12:00').json == {'success': True}
    assert reserve2('10:30', '12:00').json == {'success': True}

    # fill out the form
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    # open the created ticket
    client.login_admin()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert 'info@example.org' in ticket
    assert '28. August 2015' in ticket
    assert '29. August 2015' in ticket
    assert '10:00' in ticket
    assert '12:00' in ticket
    assert 'Anpassen' in ticket

    # adjust the first reservation
    adjust = ticket.click('Anpassen', index=0)
    adjust.form['start_time'] = '10:00'
    adjust.form['end_time'] = '11:00'
    ticket = adjust.form.submit().follow()
    assert '10:00' in ticket
    assert '11:00' in ticket

    # then adjust it back to the original state
    adjust = ticket.click('Anpassen', index=0)
    adjust.form['start_time'] = '10:00'
    adjust.form['end_time'] = '12:00'
    ticket = adjust.form.submit().follow()

    # reject the second reservation
    ticket = ticket.click('Absagen', index=1).follow()
    assert len(os.listdir(client.app.maildir)) == 2

    # send a summary
    ticket = client.get(
        ticket.pyquery('a.envelope')[0].attrib['ic-get-from']
    ).follow()
    assert 'Erfolgreich 1 E-Mails gesendet' in ticket
    assert len(os.listdir(client.app.maildir)) == 3

    message = client.get_email(2)['TextBody']
    assert 'Tageskarte' in message
    assert '10:00 - 12:00  →' not in message
    assert '10:30 - 12:00  → Abgelehnt' in message


@freeze_time('2015-08-28', tick=True)
def test_reserve_no_definition_pick_up_hint(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)),
        whole_day=True,
        quota=4,
        quota_limit=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    result = reserve(quota=4)
    assert result.json == {'success': True}

    # fill out the reservation form
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'

    ticket = formular.form.submit().follow().form.submit().follow()

    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1


@freeze_time('2022-10-30', tick=True)
def test_reserve_allocation_dst_to_st_transition(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2022, 10, 30, 0), datetime(2022, 10, 30, 10)),
        whole_day=False,
        partly_available=True,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve('02:00', '03:00').json == {'success': True}

    # see if the reservation was created correctly
    url = '/resource/tageskarte/reservations?start=2022-10-30&end=2022-10-30'
    reservations = client.get(url).json

    assert len(reservations['reservations']) == 1
    reservation = reservations['reservations'][0]
    assert reservation['time'] == '02:00 - 03:00'
    # for this ambiguous time we should get ST and not DST
    assert reservation['date'] == '2022-10-30T02:00:00+01:00'


@freeze_time('2022-03-27', tick=True)
def test_reserve_allocation_st_to_dst_transition(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2022, 3, 27, 0), datetime(2022, 3, 27, 10)),
        whole_day=False,
        partly_available=True,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve('02:00', '03:00').json == {
        'message': 'Die ausgewählte Zeit existiert nicht an diesem Datum '
        'aufgrund der Sommerzeitumstellung.',
        'success': False,
    }


def test_reserve_in_past(client: Client) -> None:
    admin = client.spawn()
    admin.login_admin()

    editor = client.spawn()
    editor.login_editor()

    transaction.begin()

    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2019, 4, 3), datetime(2019, 4, 3)),
        whole_day=True,
        quota=4,
        quota_limit=4,
    )

    reserve_as_anonymous = client.bound_reserve(allocations[0])
    reserve_as_admin = admin.bound_reserve(allocations[0])
    reserve_as_editor = editor.bound_reserve(allocations[0])

    transaction.commit()

    # create a reservation
    assert reserve_as_anonymous().json == {
        'message': 'Dieses Datum liegt in der Vergangenheit',
        'success': False,
    }

    assert reserve_as_admin().json == {'success': True}
    assert reserve_as_editor().json == {'success': True}


@freeze_time('2015-08-28', tick=True)
def test_reserve_confirmation_no_definition(client: Client) -> None:
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)),
        whole_day=True,
        quota=4,
        quota_limit=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve(quota=4).json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'

    confirmation = formular.form.submit().follow()

    assert 'Bestätigen Sie Ihre Reservation' in confirmation
    assert 'Ganztägig' in confirmation
    assert '4' in confirmation
    assert 'info@example.org' in confirmation

    formular = confirmation.click('Bearbeiten')
    assert 'info@example.org' in formular
    assert '4' in formular

    formular.form['email'] = 'changed@example.org'
    confirmation = formular.form.submit().follow()

    assert 'Bestätigen Sie Ihre Reservation' in confirmation
    assert 'Ganztägig' in confirmation
    assert 'changed@example.org' in confirmation


@freeze_time('2015-08-28', tick=True)
def test_reserve_confirmation_with_definition(client: Client) -> None:
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Vorname *= ___\nNachname *= ___'

    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 12)),
        whole_day=False,
        partly_available=True,
    )
    reserve = client.bound_reserve(allocations[0])

    transaction.commit()

    # create a reservation
    assert reserve('10:30', '12:00').json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['vorname'] = 'Thomas'
    formular.form['nachname'] = 'Anderson'

    confirmation = formular.form.submit().follow()
    assert '10:30' in confirmation
    assert '12:00' in confirmation
    assert 'Thomas' in confirmation
    assert 'Anderson' in confirmation

    # edit the reservation
    formular = confirmation.click('Bearbeiten')
    formular.form['vorname'] = 'Elliot'
    formular.form['nachname'] = 'Alderson'

    confirmation = formular.form.submit().follow()
    assert '10:30' in confirmation
    assert '12:00' in confirmation
    assert 'Elliot' in confirmation
    assert 'Alderson' in confirmation

    # introducing errors causes the confirmation/finish views to
    # redirect back to the form view when manually navigated to
    formular = confirmation.click('Bearbeiten')
    formular.form['nachname'] = ''
    assert 'Dieses Feld wird benötigt' in formular.form.submit()
    assert 'Dieses Feld wird benötigt' in client.get(
        '/resource/tageskarte/confirmation').follow()
    assert 'Dieses Feld wird benötigt' in client.get(
        '/resource/tageskarte/finish').follow()


@freeze_time('2015-08-28', tick=True)
def test_reserve_confirmation_definition_removed(client: Client) -> None:
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Vorname *= ___\nNachname *= ___'

    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 12)),
        whole_day=False,
        partly_available=True,
    )
    reserve = client.bound_reserve(allocations[0])

    transaction.commit()

    # create a reservation
    assert reserve('10:30', '12:00').json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['vorname'] = 'Thomas'
    formular.form['nachname'] = 'Anderson'

    confirmation = formular.form.submit().follow()
    assert '10:30' in confirmation
    assert '12:00' in confirmation
    assert 'Thomas' in confirmation
    assert 'Anderson' in confirmation
    assert client.app.session().query(FormSubmission).count() == 1

    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.parsed = None
    transaction.commit()

    # edit the reservation after the definition has been removed
    formular = confirmation.click('Bearbeiten')
    assert 'vorname' not in formular.form.fields
    assert 'nachname' not in formular.form.fields

    confirmation = formular.form.submit().follow()
    assert '10:30' in confirmation
    assert '12:00' in confirmation
    assert 'Elliot' not in confirmation
    assert 'Alderson' not in confirmation

    # the submission that is no longer needed has been removed
    assert client.app.session().query(FormSubmission).count() == 0


@freeze_time('2015-08-28', tick=True)
def test_reserve_session_bound(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)),
        whole_day=True,
        quota=4,
        quota_limit=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve(quota=4).json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'

    confirm = formular.form.submit().follow()
    complete_url = confirm.pyquery('form:last').attr('action')

    # make sure the finalize step can only be called by the original client
    c2 = client.spawn()

    assert c2.post(complete_url, expect_errors=True).status_code == 403
    assert client.post(complete_url).follow().status_code == 200


@freeze_time('2015-08-28', tick=True)
def test_delete_reservation_anonymous(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)),
        whole_day=True,
        quota=4,
        quota_limit=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve(quota=4).json == {'success': True}

    # get the delete url
    reservations_url = '/resource/tageskarte/reservations'

    reservations = client.get(reservations_url).json['reservations']
    url = reservations[0]['delete']

    # other clients still can't use the link
    assert client.spawn().delete(url, status=403)
    assert len(client.get(reservations_url).json['reservations']) == 1

    # only the original client can
    client.delete(url)
    assert len(client.get(reservations_url).json['reservations']) == 0


@freeze_time('2015-08-28', tick=True)
def test_reserve_in_parallel(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)), whole_day=True
    )

    c1 = client.spawn()
    c2 = client.spawn()

    c1_reserve = c1.bound_reserve(allocations[0])
    c2_reserve = c2.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert c1_reserve().json == {'success': True}
    formular = c1.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    f1 = formular.form.submit().follow()

    # create a parallel reservation
    assert c2_reserve().json == {'success': True}
    formular = c2.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    f2 = formular.form.submit().follow()

    # one will win, one will lose
    assert f1.form.submit().status_code == 302
    assert (
        'Der gewünschte Zeitraum ist nicht mehr verfügbar.'
    ) in f2.form.submit().follow()


@freeze_time('2015-08-28', tick=True)
def test_occupancy_view(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)), whole_day=True
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    client.login_admin()

    # create a reservation
    assert reserve().json == {'success': True}
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form.submit().follow().form.submit()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    occupancy = client.get('/resource/tageskarte/occupancy?date=20150828')
    assert occupancy.status_code == 200
    occupancy = client.get(
        '/resource/tageskarte/occupancy-json?start=2015-08-28&end=2015-08-29'
    )
    assert occupancy.status_code == 200
    occupancy = client.get(
        '/resource/tageskarte/occupancy-stats?start=2015-08-28&end=2015-08-29'
    )
    assert occupancy.status_code == 200
    data = occupancy.json
    assert data['count'] == 1
    assert data['pending'] == 1
    assert data['utilization'] == 100.0


def test_occupancy_view_member_access(client: Client) -> None:
    # setup a resource that's visible to members
    client.login_admin()

    resources = client.get('/resources')
    new = resources.click('Raum')
    new.form['title'] = 'test'
    new.form['access'] = 'member'
    new.form.submit().follow()

    # by default members aren't allowed to view occupancy
    client.login_member()
    occupancy = client.get('/resource/test/occupancy', expect_errors=True)
    assert occupancy.status_code == 403
    assert 'occupancy-link' not in client.get('/resource/test')
    assert client.get('/resources/json?view=occupancy').json == {}

    # but if we explicitly enable it on the resource
    client.login_admin()
    edit = client.get('/resource/test/edit')
    edit.form['occupancy_is_visible_to_members'] = True
    edit.form.submit().maybe_follow()

    # now members should be able to access it
    client.login_member()
    occupancy = client.get('/resource/test/occupancy')
    assert occupancy.status_code == 200
    assert 'occupancy-link' in client.get('/resource/test')

    # and only this resource is listed in the resource switcher
    resources = client.get('/resources/json?view=occupancy').json
    assert [
        resource['name'] for group in resources.values() for resource in group
    ] == ['test']

    # the same is true for supporters
    client.login_supporter()
    assert 'occupancy-link' in client.get('/resource/test')
    assert client.get('/resources/json?view=occupancy').json == resources
    client.login_member()

    occupancy = client.get('/resource/test/occupancy-json')
    assert occupancy.status_code == 200
    occupancy = client.get(
        '/resource/test/occupancy-stats?start=2015-08-28&end=2015-08-29'
    )
    assert occupancy.status_code == 200

    # if the resource is private they lose access again
    client.login_admin()
    edit = client.get('/resource/test/edit')
    edit.form['access'] = 'private'
    edit.form.submit().maybe_follow()

    client.login_member()
    client.get('/resource/test/occupancy', status=403)

    # supporters need the occupancy to process reservation tickets, so they
    # can access it either way, but not the private resource itself
    client.login_supporter()
    client.get('/resource/test', status=403)
    client.get('/resource/test/occupancy', status=200)
    client.get('/resource/test/occupancy-json', status=200)
    client.get(
        '/resource/test/occupancy-stats?start=2015-08-28&end=2015-08-29',
        status=200
    )


@freeze_time('2015-08-28', tick=True)
def test_reservation_export_view(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Vorname *= ___\nNachname *= ___'

    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)), whole_day=True
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    client.login_admin()

    # create a reservation
    assert reserve().json == {'success': True}
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['vorname'] = 'Charlie'
    formular.form['nachname'] = 'Carson'
    formular.form.submit().follow().form.submit()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    # at this point, the reservation won't show up in the export
    export = client.get('/resource/tageskarte/export')
    export.form['start'] = date(2015, 8, 28)
    export.form['end'] = date(2015, 8, 28)
    export.form['file_format'] = 'json'
    assert not export.form.submit().json

    # until we confirm the reservation
    ticket.click('Alle Reservationen annehmen')
    charlie = export.form.submit().json[0]

    assert charlie['email'] == 'info@example.org'
    assert charlie['title'] == 'info@example.org, Charlie, Carson'
    assert charlie['start'] == '2015-08-28T00:00:00+02:00'
    assert charlie['end'] == '2015-08-29T00:00:00+02:00'
    assert charlie['ticket'].startswith('RSV-')
    assert charlie['quota'] == 1
    assert charlie['form'] == {'vorname': 'Charlie', 'nachname': 'Carson'}


@freeze_time('2022-09-07', tick=True)
def test_export_all_default_date_range(client: Client) -> None:
    """Date range in the export form is the current week. (from
    monday to friday)
    """
    client.login_admin()

    export = client.get('/resources/export-all')

    start = export.form['start']
    end = export.form['end']

    actual_start_date = datetime.strptime(start.value__get(), '%Y-%m-%d')
    assert actual_start_date == datetime(2022, 9, 7, 0, 0)
    actual_end_date = datetime.strptime(end.value__get(), '%Y-%m-%d')
    assert actual_end_date == datetime(2022, 9, 9, 0, 0)


@freeze_time('2022-09-05', tick=True)
def test_export_all_default_date_range_from_start_of_week(
    client: Client,
) -> None:
    client.login_admin()
    export = client.get('/resources/export-all')
    start = export.form['start']
    end = export.form['end']

    actual_start_date = datetime.strptime(start.value__get(), '%Y-%m-%d')
    assert actual_start_date == datetime(2022, 9, 5, 0, 0)
    actual_end_date = datetime.strptime(end.value__get(), '%Y-%m-%d')
    assert actual_end_date == datetime(2022, 9, 9, 0, 0)


@freeze_time('2022-09-09', tick=True)
def test_export_all_default_date_range_from_end_of_week(
    client: Client,
) -> None:
    client.login_admin()
    export = client.get('/resources/export-all')
    start = export.form['start']
    end = export.form['end']

    actual_start_date = datetime.strptime(start.value__get(), '%Y-%m-%d')
    assert actual_start_date == datetime(2022, 9, 9, 0, 0)
    actual_end_date = datetime.strptime(end.value__get(), '%Y-%m-%d')
    assert actual_end_date == datetime(2022, 9, 9, 0, 0)


@freeze_time('2023-08-28', tick=True)
def test_reservation_export_all_view(client: Client) -> None:
    """Create reservations with two different resources.
    Then export everything to Excel.
    It should create one Worksheet per resource.
    """
    resources = ResourceCollection(client.app.libres_context)
    daypass_resource = resources.by_name('tageskarte')
    assert daypass_resource is not None
    daypass_resource.definition = 'Vorname *= ___\nNachname *= ___'

    scheduler = daypass_resource.get_scheduler(client.app.libres_context)
    daypass_allocations = scheduler.allocate(
        dates=(datetime(2023, 8, 28, 12, 0), datetime(2023, 8, 28, 13, 0)),
        whole_day=False,
    )

    reserve_daypass = client.bound_reserve(daypass_allocations[0])

    resources.add(
        'Conference room', 'Europe/Zurich', type='room', name='conference-room'
    )

    room_resource = resources.by_name('conference-room')
    assert room_resource is not None
    room_resource.definition = 'title *= ___'

    room_allocations = room_resource.scheduler.allocate(
        dates=(datetime(2023, 8, 28), datetime(2023, 8, 28)), whole_day=True
    )

    reserve_room = client.bound_reserve(room_allocations[0])
    transaction.commit()
    client.login_admin()

    # create all reservations
    assert reserve_daypass().json == {'success': True}
    assert reserve_room().json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['vorname'] = 'Charlie'
    formular.form['nachname'] = 'Carson'
    formular.form.submit().follow().form.submit()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket.click('Alle Reservationen annehmen')

    formular = client.get('/resource/conference-room/form')
    formular.form['title'] = 'Room'
    formular.form.submit().follow().form.submit()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket.click('Alle Reservationen annehmen')

    export = client.get('/resources/export-all')
    export.form['start'] = date(2023, 8, 28)
    export.form['end'] = date(2023, 8, 28)

    response = export.form.submit()

    with tempfile.NamedTemporaryFile(suffix='.xlsx') as tmp:
        tmp.write(response.body)
        # NOTE: Python 3.14 has optimizations for re-using open file-handles
        #       so if we don't seek back to the start of the file, openpyxl
        #       will fail to read it properly.
        tmp.seek(0)

        wb = load_workbook(tmp.name)

        daypass_sheet_name = wb.sheetnames[1]
        daypass_sheet = wb[daypass_sheet_name]

        tab_2 = tuple(daypass_sheet.rows)
        assert tab_2, 'Sheet should not be empty'

        assert tab_2[0][0].value == 'start'
        assert tab_2[0][1].value == 'end'
        assert tab_2[0][2].value == 'quota'
        assert tab_2[0][3].value == 'email'
        assert tab_2[0][4].value == 'ticket'
        assert tab_2[0][5].value == 'title'
        assert tab_2[0][6].value == 'form_nachname'
        assert tab_2[0][7].value == 'form_vorname'

        assert tab_2[1][0].value == '28.08.2023 12:00'
        assert tab_2[1][1].value == '28.08.2023 13:00'
        assert tab_2[1][2].value == int('1')
        assert tab_2[1][3].value == 'info@example.org'

        room_sheet_name = wb.sheetnames[0]
        room_sheet = wb[room_sheet_name]

        tab_1 = tuple(room_sheet.rows)
        assert tab_1, 'Sheet should not be empty'

        assert tab_1[0][0].value == 'start'
        assert tab_1[0][1].value == 'end'
        assert tab_1[0][2].value == 'quota'
        assert tab_1[0][3].value == 'email'
        assert tab_1[0][4].value == 'ticket'
        assert tab_1[0][5].value == 'title'
        assert tab_1[1][0].value == '28.08.2023 00:00'
        assert tab_1[1][1].value == '29.08.2023 00:00'
        assert tab_1[1][2].value == int('1')
        assert 'RSV-' in tab_1[1][4].value  # type: ignore[operator]
        assert 'Room' in tab_1[1][5].value  # type: ignore[operator]


@freeze_time('2023-08-28', tick=True)
def test_reservation_export_all_view_normalizes_sheet_names(
    client: Client,
) -> None:
    """Names of Excel worksheets have to be valid.
    Limited to 31 characters, no special characters.
    Duplicate titles will be incremented numerically.
    """

    duplicate_title = normalize_for_url(
        'Gemeindeverwaltung Sitzungszimmer gross (2. OG)'
    )

    resources = ResourceCollection(client.app.libres_context)
    daypass_resource = resources.by_name('tageskarte')
    assert daypass_resource is not None
    daypass_resource.definition = 'Vorname *= ___\nNachname *= ___'
    daypass_resource.title = duplicate_title

    scheduler = daypass_resource.get_scheduler(client.app.libres_context)
    daypass_allocations = scheduler.allocate(
        dates=(datetime(2023, 8, 28, 12, 0), datetime(2023, 8, 28, 13, 0)),
        whole_day=False,
    )

    reserve_daypass = client.bound_reserve(daypass_allocations[0])

    resources.add(
        'Conference room', 'Europe/Zurich', type='room', name='conference-room'
    )

    room_resource = resources.by_name('conference-room')
    assert room_resource is not None
    room_resource.definition = 'Name *= ___'
    room_resource.title = duplicate_title

    room_allocations = room_resource.scheduler.allocate(
        dates=(datetime(2023, 8, 28), datetime(2023, 8, 28)), whole_day=True
    )

    reserve_room = client.bound_reserve(room_allocations[0])
    transaction.commit()
    client.login_admin()

    # create all reservations
    assert reserve_daypass().json == {'success': True}
    assert reserve_room().json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['vorname'] = 'Charlie'
    formular.form['nachname'] = 'Carson'

    formular.form.submit().follow().form.submit()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket.click('Alle Reservationen annehmen')

    formular = client.get('/resource/conference-room/form')
    formular.form['name'] = 'Name'
    formular.form.submit().follow().form.submit()

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket.click('Alle Reservationen annehmen')

    export = client.get('/resources/export-all')
    export.form['start'] = date(2023, 8, 28)
    export.form['end'] = date(2023, 8, 28)

    response = export.form.submit()

    with tempfile.NamedTemporaryFile(suffix='.xlsx') as tmp:
        tmp.write(response.body)
        # NOTE: Python 3.14 has optimizations for re-using open file-handles
        #       so if we don't seek back to the start of the file, openpyxl
        #       will fail to read it properly.
        tmp.seek(0)
        wb = load_workbook(Path(tmp.name))
        actual_sheet_name_room = wb.sheetnames[0]
        actual_sheet_name_daypass = wb.sheetnames[1]
        assert 'sitzungszimmer-gross-2-og' == actual_sheet_name_room
        assert 'sitzungszimmer-gross-2-og_1' == actual_sheet_name_daypass


@freeze_time('2022-09-07', tick=True)
def test_reservation_export_all_with_no_resources(client: Client) -> None:
    client.login_admin()

    export = client.get('/resources/export-all')
    export.form['start'] = date(2022, 9, 7)
    export.form['end'] = date(2022, 9, 7)

    # should not export anything, if there's nothing to export
    response = export.form.submit().follow()
    assert (
        'Keine Reservierungen für den angegebenen Zeitraum gefunden'
        in response
    )


@freeze_time('2016-04-28', tick=True)
def test_reserve_session_separation(client: Client) -> None:
    c1 = client.spawn()
    c1.login_admin()

    c2 = client.spawn()
    c2.login_admin()

    reserve = []

    # check both for separation by resource and by client
    for room in ('meeting-room', 'gym'):
        new = c1.get('/resources').click('Raum')
        new.form['title'] = room
        new.form.submit()

        resource = client.app.libres_resources.by_name(room)
        assert resource is not None
        allocations = resource.scheduler.allocate(
            dates=(datetime(2016, 4, 28, 12, 0), datetime(2016, 4, 28, 13, 0)),
            whole_day=False,
        )

        reserve.append(c1.bound_reserve(allocations[0]))
        reserve.append(c2.bound_reserve(allocations[0]))
        transaction.commit()

    c1_reserve_room, c2_reserve_room, c1_reserve_gym, c2_reserve_gym = reserve

    assert c1_reserve_room().json == {'success': True}
    assert c1_reserve_gym().json == {'success': True}
    assert c2_reserve_room().json == {'success': True}
    assert c2_reserve_gym().json == {'success': True}

    for room in ('meeting-room', 'gym'):
        result = c1.get('/resource/{}/reservations'.format(room)).json
        assert len(result['reservations']) == 1

        result = c2.get('/resource/{}/reservations'.format(room)).json
        assert len(result['reservations']) == 1

    # check combined reservations for rooms without a group
    result = c1.get('/find-your-spot/reservations').json
    assert len(result['reservations']) == 2
    assert result['reservations'][0]['resource'] == 'gym'
    assert result['reservations'][1]['resource'] == 'meeting-room'

    result = c2.get('/find-your-spot/reservations').json
    assert len(result['reservations']) == 2
    assert result['reservations'][0]['resource'] == 'gym'
    assert result['reservations'][1]['resource'] == 'meeting-room'

    formular = c1.get('/resource/meeting-room/form')
    formular.form['email'] = 'info@example.org'
    formular.form.submit()

    # we should get the same form by following the group link
    group_formular = c1.get('/find-your-spot/form').follow()
    assert 'meeting-room' in group_formular

    # make sure if we confirm one reservation, only one will be written
    next_form = formular.form.submit().follow().form.submit().follow()

    resource = client.app.libres_resources.by_name('meeting-room')
    assert resource is not None
    assert resource.scheduler.managed_reserved_slots().count() == 1

    result = c1.get('/resource/meeting-room/reservations').json
    assert len(result['reservations']) == 0

    result = c1.get('/resource/gym/reservations').json
    assert len(result['reservations']) == 1

    result = c2.get('/resource/meeting-room/reservations').json
    assert len(result['reservations']) == 1

    result = c2.get('/resource/gym/reservations').json
    assert len(result['reservations']) == 1

    # next_form should now be gym, since we had another pending
    # reservation in the same group (no group i.e. general)
    assert 'Bitte fahren Sie fort mit Ihrer Reservation für gym' in next_form
    # but e-mail shoud be pre-filled so we can just submit twice to reserve
    tickets = next_form.form.submit().follow().form.submit().follow()

    result = c1.get('/resource/meeting-room/reservations').json
    assert len(result['reservations']) == 0

    result = c1.get('/resource/gym/reservations').json
    assert len(result['reservations']) == 0

    result = c2.get('/resource/meeting-room/reservations').json
    assert len(result['reservations']) == 1

    result = c2.get('/resource/gym/reservations').json
    assert len(result['reservations']) == 1

    # we should have a ticket for each room we reserved
    assert 'Eingereichte Anfragen' in tickets
    assert 'meeting-room' in tickets
    assert 'gym' in tickets


@freeze_time('2016-04-28', tick=True)
def test_reserve_related_tickets_email_threading(client: Client) -> None:
    client.login_admin()

    reserve = []

    # check both for separation by resource and by client
    for room in ('meeting-room', 'gym'):
        new = client.get('/resources').click('Raum')
        new.form['title'] = room
        new.form.submit()

        resource = client.app.libres_resources.by_name(room)
        assert resource is not None
        allocations = resource.scheduler.allocate(
            dates=(datetime(2016, 4, 28, 12, 0), datetime(2016, 4, 28, 13, 0)),
            whole_day=False,
        )

        reserve.append(client.bound_reserve(allocations[0]))
        transaction.commit()

    reserve_room, reserve_gym = reserve

    assert reserve_room().json == {'success': True}
    assert reserve_gym().json == {'success': True}

    formular = client.get('/resource/meeting-room/form')
    formular.form['email'] = 'info@example.org'
    formular.form.submit()

    # we should get the same form by following the group link
    group_formular = client.get('/find-your-spot/form').follow()
    assert 'meeting-room' in group_formular

    # confirm the first reservation
    next_form = formular.form.submit().follow().form.submit().follow()
    assert len(os.listdir(client.app.maildir)) == 1
    message = client.get_email(0)
    assert message is not None
    assert 'Headers' in message
    headers = {h['Name']: h['Value'] for h in message['Headers']}
    assert 'Message-ID' in headers
    message_id1 = headers['Message-ID']

    # confirm the second reservation
    assert 'Bitte fahren Sie fort mit Ihrer Reservation für gym' in next_form
    # but e-mail shoud be pre-filled so we can just submit twice to reserve
    tickets = next_form.form.submit().follow().form.submit().follow()

    assert len(os.listdir(client.app.maildir)) == 2
    message = client.get_email(1)
    assert message is not None
    assert 'Headers' in message
    headers = {h['Name']: h['Value'] for h in message['Headers']}
    assert 'Message-ID' in headers
    message_id2 = headers['Message-ID']
    assert message_id2 > message_id1
    assert headers['In-Reply-To'] == message_id1
    assert headers['References'] == message_id1

    # we should have a ticket for each room we reserved
    assert 'Eingereichte Anfragen' in tickets
    assert 'meeting-room' in tickets
    assert 'gym' in tickets

    # the two tickets should be linked
    open_tickets = client.get('/tickets/ALL/open')
    ticket = open_tickets.click('Annehmen', index=0).follow()
    assert 'Verknüpfte Tickets' in ticket
    # we can create a multi-ticket pdf
    pdf = ticket.click('Mit verknüpften Tickets')
    # we can mute all the related tickets
    ticket = ticket.click(href='/mute-related').follow()
    # and then unmute all the related tickets
    ticket = ticket.click(href='/unmute-related').follow()

    # trigger a third email in the thread
    ticket = ticket.click('Alle Reservationen annehmen').follow()
    assert len(os.listdir(client.app.maildir)) == 3
    message = client.get_email(2)
    assert 'Headers' in message
    headers = {h['Name']: h['Value'] for h in message['Headers']}
    assert 'Message-ID' in headers
    message_id3 = headers['Message-ID']
    assert message_id3 > message_id2
    assert headers['In-Reply-To'] == message_id2
    assert headers['References'] == f'{message_id1} {message_id2}'


def test_reserve_reservation_prediction(client: Client) -> None:
    client.login_admin()

    new = client.get('/resources').click('Raum')
    new.form['title'] = 'Gym'
    new.form.submit()

    transaction.begin()

    resource = client.app.libres_resources.by_name('gym')
    assert resource is not None

    a1 = resource.scheduler.allocate(
        dates=(datetime(2017, 1, 1, 12, 0), datetime(2017, 1, 1, 13, 0)),
        whole_day=False,
    )[0]
    a2 = resource.scheduler.allocate(
        dates=(datetime(2017, 1, 2, 12, 0), datetime(2017, 1, 2, 13, 0)),
        whole_day=False,
    )[0]

    reserve_a1 = client.bound_reserve(a1)
    reserve_a2 = client.bound_reserve(a2)

    transaction.commit()

    reserve_a1()
    reserve_a2()

    reservations_url = '/resource/gym/reservations'
    assert not client.get(reservations_url).json['prediction']

    transaction.begin()

    resource = client.app.libres_resources.by_name('gym')
    assert resource is not None
    a3 = resource.scheduler.allocate(
        dates=(datetime(2017, 1, 3, 12, 0), datetime(2017, 1, 3, 13, 0)),
        whole_day=False,
    )[0]
    resource.scheduler.allocate(
        dates=(datetime(2017, 1, 4, 12, 0), datetime(2017, 1, 4, 13, 0)),
        whole_day=False,
    )

    reserve_a3 = client.bound_reserve(a3)
    transaction.commit()

    reserve_a3()

    prediction = client.get(reservations_url).json['prediction']

    assert prediction['start'] == '2017-01-04T12:00:00+01:00'
    assert prediction['end'] == '2017-01-04T13:00:00+01:00'
    assert prediction['quota'] == 1
    assert prediction['time'] == '12:00 - 13:00'
    assert prediction['url'].endswith('/reserve')
    assert prediction['wholeDay'] is False


def test_reserve_multiple_allocations(client: Client) -> None:
    client.login_admin()

    transaction.begin()

    resource = client.app.libres_resources.by_name('tageskarte')
    assert resource is not None
    thursday = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 28), datetime(2016, 4, 28)), whole_day=True
    )[0]
    friday = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 29), datetime(2016, 4, 29)), whole_day=True
    )[0]

    reserve_thursday = client.bound_reserve(thursday)
    reserve_friday = client.bound_reserve(friday)

    transaction.commit()

    assert reserve_thursday().json == {'success': True}
    assert reserve_friday().json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    assert '28. April 2016' in formular
    assert '29. April 2016' in formular
    formular.form['email'] = 'info@example.org'

    confirmation = formular.form.submit().follow()
    assert '28. April 2016' in confirmation
    assert '29. April 2016' in confirmation

    ticket = confirmation.form.submit().follow()
    assert 'RSV-' in ticket.text
    assert len(os.listdir(client.app.maildir)) == 1

    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    assert 'info@example.org' in ticket
    assert '28. April 2016' in ticket
    assert '29. April 2016' in ticket

    # accept it
    ticket.click('Alle Reservationen annehmen')

    message = client.get_email(1)['TextBody']
    assert 'Tageskarte' in message
    assert '28. April 2016' in message
    assert '29. April 2016' in message

    # make sure the reservations are no longer pending
    resource = client.app.libres_resources.by_name('tageskarte')
    assert resource is not None

    reservations = resource.scheduler.managed_reservations()
    assert reservations.filter(Reservation.status == 'approved').count() == 2
    assert reservations.filter(Reservation.status == 'pending').count() == 0
    assert resource.scheduler.managed_reserved_slots().count() == 2

    # now deny them
    client.get(ticket.pyquery('a.delete-link')[0].attrib['ic-get-from'])

    message = client.get_email(2)['TextBody']
    assert 'Tageskarte' in message
    assert '28. April 2016' in message
    assert '29. April 2016' in message

    # make sure the reservations are now gone, together with the reserved slots
    reservations = resource.scheduler.managed_reservations()
    assert reservations.filter(Reservation.status == 'approved').count() == 0
    assert reservations.filter(Reservation.status == 'pending').count() == 0
    assert resource.scheduler.managed_reserved_slots().count() == 0


def test_reserve_and_deny_multiple_dates(client: Client) -> None:
    client.login_admin()

    transaction.begin()

    resource = client.app.libres_resources.by_name('tageskarte')
    assert resource is not None
    wednesday = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 27), datetime(2016, 4, 27)), whole_day=True
    )[0]
    thursday = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 28), datetime(2016, 4, 28)), whole_day=True
    )[0]
    friday = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 29), datetime(2016, 4, 29)), whole_day=True
    )[0]

    reserve_wednesday = client.bound_reserve(wednesday)
    reserve_thursday = client.bound_reserve(thursday)
    reserve_friday = client.bound_reserve(friday)

    transaction.commit()

    assert reserve_wednesday().json == {'success': True}
    assert reserve_thursday().json == {'success': True}
    assert reserve_friday().json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'

    confirmation = formular.form.submit().follow()
    ticket = confirmation.form.submit().follow()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    # the resource needs to be refetched after the commit
    resource = client.app.libres_resources.by_name('tageskarte')
    assert resource is not None
    assert resource.scheduler.managed_reserved_slots().count() == 3

    # deny the last reservation
    client.get(ticket.pyquery('a.delete-link')[-1].attrib['ic-get-from'])
    assert resource.scheduler.managed_reserved_slots().count() == 2

    message = client.get_email(1)['TextBody']
    assert 'abgesagt' in message
    assert '29. April 2016' in message

    # accept the others
    ticket = ticket.click('Alle Reservationen annehmen').follow()
    assert resource.scheduler.managed_reserved_slots().count() == 2

    message = client.get_email(2)['TextBody']
    assert 'bestätigt' in message
    assert '27. April 2016' in message
    assert '28. April 2016' in message

    # deny the reservations that were accepted one by one
    client.get(ticket.pyquery('a.delete-link')[-1].attrib['ic-get-from'])
    assert resource.scheduler.managed_reserved_slots().count() == 1

    message = client.get_email(3)['TextBody']
    assert 'abgesagt' in message
    assert '27. April 2016' not in message
    assert '28. April 2016' in message

    ticket = client.get(ticket.request.url)
    client.get(ticket.pyquery('a.delete-link')[-1].attrib['ic-get-from'])
    assert resource.scheduler.managed_reserved_slots().count() == 0

    message = client.get_email(4)['TextBody']
    assert 'abgesagt' in message
    assert '27. April 2016' in message
    assert '28. April 2016' not in message

    ticket = client.get(ticket.request.url)
    assert 'Der hinterlegte Datensatz wurde entfernt' in ticket
    assert '27. April 2016' in message
    assert '28. April 2016' not in message
    assert '29. April 2016' not in message


def test_reserve_failing_multiple(client: Client) -> None:
    c1 = client.spawn()
    c1.login_admin()

    c2 = client.spawn()
    c2.login_admin()

    transaction.begin()

    resource = client.app.libres_resources.by_name('tageskarte')
    assert resource is not None
    thursday = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 28), datetime(2016, 4, 28)), whole_day=True
    )[0]
    friday = resource.scheduler.allocate(
        dates=(datetime(2016, 4, 29), datetime(2016, 4, 29)), whole_day=True
    )[0]

    c1_reserve_thursday = c1.bound_reserve(thursday)
    c1_reserve_friday = c1.bound_reserve(friday)
    c2_reserve_thursday = c2.bound_reserve(thursday)
    c2_reserve_friday = c2.bound_reserve(friday)

    transaction.commit()

    assert c1_reserve_thursday().json == {'success': True}
    assert c1_reserve_friday().json == {'success': True}
    assert c2_reserve_thursday().json == {'success': True}
    assert c2_reserve_friday().json == {'success': True}

    # accept the first reservation session
    formular = c1.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form.submit().follow().form.submit().follow()

    ticket = c1.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket.click('Alle Reservationen annehmen')

    # then try to accept the second one
    formular = c2.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    confirmation = formular.form.submit().follow()
    confirmation = confirmation.form.submit().follow()

    assert 'failed_reservations' in confirmation.request.url
    assert 'class="reservation failed"' in confirmation


def test_cleanup_allocations(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(
            (datetime(2015, 8, 28), datetime(2015, 8, 28)),
            (datetime(2015, 8, 29), datetime(2015, 8, 29)),
            (datetime(2015, 8, 30), datetime(2015, 8, 30)),
        ),
        whole_day=True,
    )
    scheduler.reserve(
        'info@example.org', (allocations[0]._start, allocations[0]._end)
    )

    transaction.commit()

    # clean up the data
    client.login_admin()

    cleanup = client.get('/resource/tageskarte').click('Aufräumen')
    cleanup.form['start'] = date(2015, 8, 31)
    cleanup.form['end'] = date(2015, 8, 1)
    cleanup = cleanup.form.submit()

    assert 'Das End-Datum muss nach dem Start-Datum liegen' in cleanup

    cleanup.form['start'] = date(2015, 8, 1)
    cleanup.form['end'] = date(2015, 8, 31)
    # only remove fridays and sundays, which excludes the middle allocation
    cleanup.form['weekdays'] = [4, 6]
    resource_page = cleanup.form.submit().follow()

    assert '1 Verfügbarkeiten wurden erfolgreich entfernt' in resource_page

    allocations = scheduler.managed_allocations().order_by('id').all()
    assert len(allocations) == 2
    # not removed due to existing reservation
    assert allocations[0].display_start().date() == date(2015, 8, 28)
    # not removed due to not being on a friday or sunday
    assert allocations[1].display_start().date() == date(2015, 8, 29)


@freeze_time('2017-07-09', tick=True)
def test_manual_reservation_payment_with_one_off_extra(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_item'
    resource.price_per_item = 15.00
    resource.extras_pricing_method = 'one_off'
    resource.payment_method = 'manual'
    resource.definition = textwrap.dedent("""
        Donation =
            (x) Yes (10 CHF)
            ( ) No
    """)

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2017, 7, 9), datetime(2017, 7, 9)),
        whole_day=True,
        quota=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    reserve(quota=2, whole_day=True)

    page = client.get('/resource/tageskarte/form')
    page.form['email'] = 'info@example.org'

    page.form['donation'] = 'No'
    assert '30.00' in page.form.submit().follow()

    page.form['donation'] = 'Yes'
    assert '40.00' in page.form.submit().follow()

    ticket = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    # mark it as paid
    client.login_editor()
    page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert page.pyquery('.payment-state').text() == 'Offen'

    client.post(page.pyquery('.mark-as-paid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Bezahlt'

    client.post(page.pyquery('.mark-as-unpaid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Offen'

    invoice = page.click('Rechnung anzeigen')
    assert '30.00' in invoice
    assert '10.00' in invoice
    assert '40.00' in invoice
    assert invoice.pyquery('.payment-state').text() == 'Offen'

    payments = client.get('/payments')
    assert 'RSV-' in payments
    assert 'Manuell' in payments
    assert 'info@example.org' in payments
    assert '40.00' in payments
    assert 'Offen' in payments

    invoices = client.get('/invoices')
    assert 'RSV-' in invoices
    assert 'info@example.org' in invoices
    assert '40.00' in invoices
    assert 'Unbezahlt' in invoices
    assert 'Unfakturiert' in invoices

    # add a manual discount
    item = invoice.click('Abzug / Zuschlag')
    item.form['booking_text'] = 'Gratis'
    item.form['discount'] = '40.00'
    invoice = item.form.submit().follow()
    assert '30.00' in invoice
    assert '10.00' in invoice
    assert '40.00' in invoice
    assert '-40.00' in invoice
    assert not invoice.pyquery('.payment-state').text()

    # delete the manual discount
    client.delete(
        invoice.pyquery('.remove-invoice-item').attr('ic-delete-from')
    )
    invoice = client.get(invoice.request.url)
    assert '30.00' in invoice
    assert '10.00' in invoice
    assert '40.00' in invoice
    assert 'Zahlungsmethode' in invoice
    assert invoice.pyquery('.payment-state').text() == 'Offen'

    # reject the final reservation (invoice should get deleted)
    delete_url = page.pyquery('a.delete-link')[-1].attrib['ic-get-from']
    page = client.get(delete_url).follow()
    assert 'Rechnung anzeigen' not in page


@freeze_time('2017-07-09', tick=True)
def test_manual_reservation_payment_with_per_item_extra(
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_item'
    resource.price_per_item = 15.00
    resource.extras_pricing_method = 'per_item'
    resource.payment_method = 'manual'
    resource.definition = textwrap.dedent("""
        Donation =
            (x) Yes (10 CHF)
            ( ) No
    """)

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2017, 7, 9), datetime(2017, 7, 9)),
        whole_day=True,
        quota=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    reserve(quota=2, whole_day=True)

    page = client.get('/resource/tageskarte/form')
    page.form['email'] = 'info@example.org'

    page.form['donation'] = 'No'
    assert '30.00' in page.form.submit().follow()

    page.form['donation'] = 'Yes'
    assert '50.00' in page.form.submit().follow()

    ticket = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    client.login_editor()
    page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert page.pyquery('.payment-state').text() == 'Offen'

    # change the submission (works until it is marked as paid)
    edit_page = page.click('Details bearbeiten')
    edit_page.form['donation'] = 'No'
    page = edit_page.form.submit().follow()
    assert '30.00' in page

    # the invoice should change accordingly
    invoice = page.click('Rechnung anzeigen')
    assert '15.00' in invoice
    assert '2.00' in invoice
    assert '30.00' in invoice

    # let's add a manual invoice item
    item = invoice.click('Abzug / Zuschlag')
    item.form['booking_text'] = 'Preisreduktion'
    item.form['discount'] = '10.00'
    invoice = item.form.submit().follow()
    assert '15.00' in invoice
    assert '2.00' in invoice
    assert '-10.00' in invoice
    assert '20.00' in invoice

    # mark it as paid
    client.post(invoice.pyquery('.mark-as-paid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Bezahlt'

    # try to change it again (it should not work)
    edit_page = page.click('Details bearbeiten')
    edit_page.form['donation'] = 'Yes'
    assert 'die Zahlung ist nicht mehr offen' in edit_page.form.submit()

    # try to add a new reservation (it should not work)
    add_page = page.click('Reservation hinzufügen')
    add_page.form['date'] = '2017-07-09'
    add_page.form['quota_other'] = '2'
    assert 'die Zahlung ist nicht mehr offen' in add_page.form.submit()

    # mark it as unpaid again
    client.post(page.pyquery('.mark-as-unpaid').attr('ic-post-to'))
    page = client.get(page.request.url)

    # and change it back
    edit_page = page.click('Details bearbeiten')
    edit_page.form['donation'] = 'Yes'
    page = edit_page.form.submit().follow()
    assert '40.00' in page
    assert page.pyquery('.payment-state').text() == 'Offen'

    # add a new reservation
    add_page = page.click('Reservation hinzufügen')
    add_page.form['date'] = '2017-07-09'
    add_page.form['quota_other'] = '2'
    page = add_page.form.submit().follow()
    assert '90.00' in page

    invoice = page.click('Rechnung anzeigen')
    assert '15.00' in invoice
    assert '10.00' in invoice
    assert '-10.00' in invoice
    assert '2.00' in invoice
    assert '90.00' in invoice

    # delete the manual invoice item
    client.delete(
        invoice.pyquery('.remove-invoice-item').attr('ic-delete-from')
    )
    invoice = client.get(invoice.request.url)
    assert '15.00' in invoice
    assert '10.00' in invoice
    assert '2.00' in invoice
    assert '100.00' in invoice

    page = client.get(page.request.url)
    assert '100.00' in page

    payments = client.get('/payments')
    assert 'RSV-' in payments
    assert 'Manuell' in payments
    assert 'info@example.org' in payments
    assert '100.00' in payments
    assert 'Offen' in payments

    invoices = client.get('/invoices')
    assert 'RSV-' in invoices
    assert 'info@example.org' in invoices
    assert '100.00' in invoices
    assert 'Unbezahlt' in invoices
    assert 'Unfakturiert' in invoices

    # adding another new reservation should fail
    # since we used up all of the quota
    add_page = page.click('Reservation hinzufügen')
    add_page.form['date'] = '2017-07-09'
    add_page.form['quota_other'] = '1'
    assert (
        'Der gewünschte Zeitraum ist nicht mehr verfügbar'
    ) in add_page.form.submit()


@freeze_time('2017-07-09', tick=True)
def test_manual_reservation_payment_with_per_hour_extra(
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_item'
    resource.price_per_item = 15.00
    resource.extras_pricing_method = 'per_hour'
    resource.payment_method = 'manual'
    resource.definition = textwrap.dedent("""
        Donation =
            (x) Yes (1 CHF)
            ( ) No
    """)

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2017, 7, 9), datetime(2017, 7, 9)),
        whole_day=True,
        quota=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    reserve(quota=1, whole_day=True)

    page = client.get('/resource/tageskarte/form')
    page.form['email'] = 'info@example.org'

    page.form['donation'] = 'No'
    assert '15.00' in page.form.submit().follow()

    page.form['donation'] = 'Yes'
    assert '39.00' in page.form.submit().follow()

    ticket = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    # mark it as paid
    client.login_editor()
    page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert page.pyquery('.payment-state').text() == 'Offen'

    client.post(page.pyquery('.mark-as-paid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Bezahlt'

    client.post(page.pyquery('.mark-as-unpaid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Offen'

    payments = client.get('/payments')
    assert 'RSV-' in payments
    assert 'Manuell' in payments
    assert 'info@example.org' in payments
    assert '39.00' in payments
    assert 'Offen' in payments

    invoices = client.get('/invoices')
    assert 'RSV-' in invoices
    assert 'info@example.org' in invoices
    assert '39.00' in invoices
    assert 'Unbezahlt' in invoices
    assert 'Unfakturiert' in invoices


@freeze_time('2017-07-09', tick=True)
def test_manual_reservation_payment_without_extra(client: Client) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_hour'
    resource.price_per_hour = 10.00
    resource.payment_method = 'manual'

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2017, 7, 9, 10), datetime(2017, 7, 9, 12))
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    reserve()

    page = client.get('/resource/tageskarte/form')
    page.form['email'] = 'info@example.org'
    assert '20.00' in page.form.submit().follow()

    ticket = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    # mark it as paid
    client.login_editor()
    page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert page.pyquery('.payment-state').text() == 'Offen'

    client.post(page.pyquery('.mark-as-paid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Bezahlt'

    client.post(page.pyquery('.mark-as-unpaid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Offen'

    payments = client.get('/payments')
    assert 'RSV-' in payments
    assert 'Manuell' in payments
    assert 'info@example.org' in payments
    assert '20.00' in payments
    assert 'Offen' in payments

    invoices = client.get('/invoices')
    assert 'RSV-' in invoices
    assert 'info@example.org' in invoices
    assert '20.00' in invoices
    assert 'Unbezahlt' in invoices
    assert 'Unfakturiert' in invoices


@freeze_time('2017-07-09', tick=True)
def test_manual_reservation_payment_allocation_override(
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_hour'
    resource.price_per_hour = 10.00
    resource.payment_method = 'manual'

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations_inherit = scheduler.allocate(
        dates=(datetime(2017, 7, 9, 10), datetime(2017, 7, 9, 12))
    )
    allocations_free = scheduler.allocate(
        dates=(datetime(2017, 7, 9, 12), datetime(2017, 7, 9, 14)),
        data={'pricing_method': 'free'},
    )
    allocations_per_item = scheduler.allocate(
        dates=(datetime(2017, 7, 9, 14), datetime(2017, 7, 9, 16)),
        data={
            'pricing_method': 'per_item',
            'price_per_item': 23.00,
            'currency': 'CHF',
        },
    )
    allocations_per_hour = scheduler.allocate(
        dates=(datetime(2017, 7, 9, 16), datetime(2017, 7, 9, 18)),
        data={
            'pricing_method': 'per_hour',
            'price_per_hour': 12.00,
            'currency': 'CHF',
        },
    )

    reserve_inherit = client.bound_reserve(allocations_inherit[0])
    reserve_free = client.bound_reserve(allocations_free[0])
    reserve_per_item = client.bound_reserve(allocations_per_item[0])
    reserve_per_hour = client.bound_reserve(allocations_per_hour[0])
    transaction.commit()
    close_all_sessions()

    # create a reservation of each type
    reserve_inherit()
    reserve_free()
    reserve_per_item()
    reserve_per_hour()

    page = client.get('/resource/tageskarte/form')
    page.form['email'] = 'info@example.org'
    confirmation_page = page.form.submit().follow()
    assert '20.00' in confirmation_page
    assert '24.00' in confirmation_page
    assert '23.00' in confirmation_page
    assert '67.00' in confirmation_page

    ticket = confirmation_page.form.submit().follow()
    assert 'RSV-' in ticket.text

    # mark it as paid
    client.login_editor()
    page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert page.pyquery('.payment-state').text() == 'Offen'

    client.post(page.pyquery('.mark-as-paid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Bezahlt'

    client.post(page.pyquery('.mark-as-unpaid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Offen'

    payments = client.get('/payments')
    assert 'RSV-' in payments
    assert 'Manuell' in payments
    assert 'info@example.org' in payments
    assert '67.00' in payments
    assert 'Offen' in payments

    invoices = client.get('/invoices')
    assert 'RSV-' in invoices
    assert 'info@example.org' in invoices
    assert '67.00' in invoices
    assert 'Unbezahlt' in invoices
    assert 'Unfakturiert' in invoices


@freeze_time('2017-07-09', tick=True)
def test_manual_reservation_payment_with_resource_discount(
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_item'
    resource.price_per_item = 10.00
    resource.payment_method = 'manual'
    resource.extras_pricing_method = 'one_off'
    resource.discount_method = 'resource'
    resource.definition = textwrap.dedent("""
        Shipping =
            (x) Yes (6 CHF)
            ( ) No (0 CHF)
        Discount =
            (x) Yes (50%)
            ( ) No
    """)

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2017, 7, 9), datetime(2017, 7, 9)),
        whole_day=True,
        quota=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    reserve(quota=2, whole_day=True)

    page = client.get('/resource/tageskarte/form')
    page.form['email'] = 'info@example.org'

    page.form['shipping'] = 'Yes'
    page.form['discount'] = 'No'
    result = page.form.submit().follow()
    assert '20.00' in result
    assert '6.00' in result
    assert '26.00' in result
    assert '-10.00' not in result

    page.form['shipping'] = 'Yes'
    page.form['discount'] = 'Yes'
    result = page.form.submit().follow()
    assert '20.00' in result
    assert '6.00' in result
    assert '16.00' in result
    assert '-10.00' in result

    ticket = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    # mark it as paid
    client.login_editor()
    page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert page.pyquery('.payment-state').text() == 'Offen'

    client.post(page.pyquery('.mark-as-paid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Bezahlt'

    client.post(page.pyquery('.mark-as-unpaid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Offen'

    payments = client.get('/payments')
    assert 'RSV-' in payments
    assert 'Manuell' in payments
    assert 'info@example.org' in payments
    assert '16.00' in payments
    assert 'Offen' in payments

    invoices = client.get('/invoices')
    assert 'RSV-' in invoices
    assert 'info@example.org' in invoices
    assert '16.00' in invoices
    assert 'Unbezahlt' in invoices
    assert 'Unfakturiert' in invoices


@freeze_time('2017-07-09', tick=True)
def test_manual_reservation_payment_with_extras_discount(
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_item'
    resource.price_per_item = 10.00
    resource.payment_method = 'manual'
    resource.extras_pricing_method = 'one_off'
    resource.discount_method = 'extras'
    resource.definition = textwrap.dedent("""
        Shipping =
            (x) Yes (6 CHF)
            ( ) No (0 CHF)
        Discount =
            (x) Yes (50%)
            ( ) No
    """)

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2017, 7, 9), datetime(2017, 7, 9)),
        whole_day=True,
        quota=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    reserve(quota=2, whole_day=True)

    page = client.get('/resource/tageskarte/form')
    page.form['email'] = 'info@example.org'

    page.form['shipping'] = 'Yes'
    page.form['discount'] = 'No'
    result = page.form.submit().follow()
    assert '20.00' in result
    assert '6.00' in result
    assert '26.00' in result
    assert '-3.00' not in result

    page.form['shipping'] = 'Yes'
    page.form['discount'] = 'Yes'
    result = page.form.submit().follow()
    assert '20.00' in result
    assert '6.00' in result
    assert '23.00' in result
    assert '-3.00' in result

    ticket = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    # mark it as paid
    client.login_editor()
    page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert page.pyquery('.payment-state').text() == 'Offen'

    client.post(page.pyquery('.mark-as-paid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Bezahlt'

    client.post(page.pyquery('.mark-as-unpaid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Offen'

    payments = client.get('/payments')
    assert 'RSV-' in payments
    assert 'Manuell' in payments
    assert 'info@example.org' in payments
    assert '23.00' in payments
    assert 'Offen' in payments

    invoices = client.get('/invoices')
    assert 'RSV-' in invoices
    assert 'info@example.org' in invoices
    assert '23.00' in invoices
    assert 'Unbezahlt' in invoices
    assert 'Unfakturiert' in invoices


@freeze_time('2017-07-09', tick=True)
def test_manual_reservation_payment_with_everything_discount(
    client: Client,
) -> None:
    # prepate the required data
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.pricing_method = 'per_item'
    resource.price_per_item = 10.00
    resource.payment_method = 'manual'
    resource.extras_pricing_method = 'one_off'
    resource.discount_method = 'everything'
    resource.definition = textwrap.dedent("""
        Shipping =
            (x) Yes (6 CHF)
            ( ) No (0 CHF)
        Discount =
            (x) Yes (50%)
            ( ) No
    """)

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2017, 7, 9), datetime(2017, 7, 9)),
        whole_day=True,
        quota=4,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    reserve(quota=2, whole_day=True)

    page = client.get('/resource/tageskarte/form')
    page.form['email'] = 'info@example.org'

    page.form['shipping'] = 'Yes'
    page.form['discount'] = 'No'
    result = page.form.submit().follow()
    assert '20.00' in result
    assert '6.00' in result
    assert '26.00' in result
    assert '-13.00' not in result

    page.form['shipping'] = 'Yes'
    page.form['discount'] = 'Yes'
    result = page.form.submit().follow()
    assert '20.00' in result
    assert '6.00' in result
    assert '13.00' in result
    assert '-13.00' in result

    ticket = page.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    # mark it as paid
    client.login_editor()
    page = client.get('/tickets/ALL/open').click('Annehmen').follow()

    assert page.pyquery('.payment-state').text() == 'Offen'

    client.post(page.pyquery('.mark-as-paid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Bezahlt'

    client.post(page.pyquery('.mark-as-unpaid').attr('ic-post-to'))
    page = client.get(page.request.url)

    assert page.pyquery('.payment-state').text() == 'Offen'

    payments = client.get('/payments')
    assert 'RSV-' in payments
    assert 'Manuell' in payments
    assert 'info@example.org' in payments
    assert '13.00' in payments
    assert 'Offen' in payments

    invoices = client.get('/invoices')
    assert 'RSV-' in invoices
    assert 'info@example.org' in invoices
    assert '13.00' in invoices
    assert 'Unbezahlt' in invoices
    assert 'Unfakturiert' in invoices


def test_allocation_rules_on_rooms(client: Client) -> None:
    client.login_admin()

    resources_page = client.get('/resources')

    page = resources_page.click('Raum')
    page.form['title'] = 'Room'
    page.form.submit()

    def count_allocations() -> int:
        s = '2000-01-01'
        e = '2050-01-31'

        return len(client.get(f'/resource/room/slots?start={s}&end={e}').json)

    def run_cronjob() -> None:
        client.get('/resource/room/process-rules')

    page = (
        client.get('/resource/room')
        .click('Verfügbarkeitszeiträume')
        .click('Verfügbarkeitszeitraum')
    )
    page.form['title'] = 'Täglich'
    page.form['extend'] = 'daily'
    page.form['start'] = '2019-01-02'
    page.form['end'] = '2019-01-01'
    page.form['as_whole_day'] = 'yes'

    page.select_checkbox('except_for', 'Sa')
    page.select_checkbox('except_for', 'So')

    page = page.form.submit()
    assert 'Start Datum vor Ende' in page

    page.form['start'] = '2019-01-01'
    page.form['end'] = '2025-01-02'
    page = page.form.submit()
    assert 'maximal fünf Jahre lang' in page

    page.form['end'] = '2019-01-02'
    page = page.form.submit().follow()

    assert 'Verfügbarkeitszeitraum aktiv, 2 Verfügbarkeiten erstellt' in page
    assert count_allocations() == 2

    # running the cronjob once will add a new allocation
    with freeze_time('2019-01-02 22:00:00'):
        run_cronjob()

    assert count_allocations() == 3

    # running it a second time will not as there needs to be enough time
    # between the two calls for the second one to succeed
    with freeze_time('2019-01-02 22:00:00'):
        run_cronjob()

    assert count_allocations() == 3

    with freeze_time('2019-01-03 22:00:00'):
        run_cronjob()

    assert count_allocations() == 4

    # the next two times won't change anything as those are Saturday, Sunday
    with freeze_time('2019-01-04 22:00:00'):
        run_cronjob()

    assert count_allocations() == 4

    with freeze_time('2019-01-05 22:00:00'):
        run_cronjob()

    assert count_allocations() == 4

    # then the cronjob should pick up again
    with freeze_time('2019-01-06 22:00:00'):
        run_cronjob()

    assert count_allocations() == 5

    with freeze_time('2019-01-07 22:00:00'):
        run_cronjob()

    assert count_allocations() == 6

    # deleting the rule will delete all associated slots (but not others)
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('room')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    scheduler.allocate(
        dates=(datetime(2018, 1, 1), datetime(2018, 1, 1)),
        whole_day=True,
    )

    transaction.commit()

    assert count_allocations() == 7


@pytest.mark.parametrize('start_time,end_time,whole_day,expected', [
    # regular range on the same day
    ('08:00', '12:00', False, [
        (datetime(2019, 1, 1, 8), datetime(2019, 1, 1, 12)),
        (datetime(2019, 1, 2, 8), datetime(2019, 1, 2, 12)),
        (datetime(2019, 1, 3, 8), datetime(2019, 1, 3, 12)),
    ]),
    # overnight range
    ('22:00', '02:00', False, [
        (datetime(2019, 1, 1, 22), datetime(2019, 1, 2, 2)),
        (datetime(2019, 1, 2, 22), datetime(2019, 1, 3, 2)),
        (datetime(2019, 1, 3, 22), datetime(2019, 1, 4, 2)),
    ]),
    # identical start and end, the end needs to move to the next day,
    # otherwise we try to create allocations with a duration of zero
    ('08:00', '08:00', False, [
        (datetime(2019, 1, 1, 8), datetime(2019, 1, 2, 8)),
        (datetime(2019, 1, 2, 8), datetime(2019, 1, 3, 8)),
        (datetime(2019, 1, 3, 8), datetime(2019, 1, 4, 8)),
    ]),
    # libres considers allocations from midnight to midnight whole day
    ('00:00', '00:00', True, [
        (datetime(2019, 1, 1), datetime(2019, 1, 2)),
        (datetime(2019, 1, 2), datetime(2019, 1, 3)),
        (datetime(2019, 1, 3), datetime(2019, 1, 4)),
    ]),
])
@freeze_time('2018-12-31')
def test_allocation_rules_times_on_rooms(
    client: Client,
    start_time: str,
    end_time: str,
    whole_day: bool,
    expected: list[tuple[datetime, datetime]]
) -> None:

    client.login_admin()

    page = client.get('/resources').click('Raum')
    page.form['title'] = 'Room'
    page.form.submit()

    page = (
        client.get('/resource/room')
        .click('Verfügbarkeitszeiträume')
        .click('Verfügbarkeitszeitraum')
    )
    page.form['title'] = 'Täglich'
    page.form['extend'] = 'daily'
    page.form['start'] = '2019-01-01'
    page.form['end'] = '2019-01-02'
    page.form['as_whole_day'] = 'no'
    page.form['start_time'] = start_time
    page.form['end_time'] = end_time
    page.form['is_partly_available'] = 'no'
    page = page.form.submit().follow()
    assert 'Verfügbarkeitszeitraum aktiv, 2 Verfügbarkeiten erstellt' in page

    # the extension needs to generate the same kind of allocation
    with freeze_time('2019-01-02 22:00:00'):
        client.get('/resource/room/process-rules')

    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('room')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = (
        scheduler.managed_allocations()
        .order_by(ResourceAllocation._start)
        .all()
    )
    assert [
        (
            allocation.display_start().replace(tzinfo=None),
            allocation.display_end().replace(tzinfo=None)
        )
        for allocation in allocations
    ] == expected
    assert all(
        allocation.whole_day is whole_day for allocation in allocations
    )


@freeze_time('2018-12-31')
def test_allocation_rules_edit(client: Client) -> None:
    client.login_admin()

    resources_page = client.get('/resources')

    page = resources_page.click('Raum')
    page.form['title'] = 'Room'
    page.form.submit()

    def count_allocations() -> int:
        s = '2000-01-01'
        e = '2050-01-31'

        return len(client.get(f'/resource/room/slots?start={s}&end={e}').json)

    def run_cronjob() -> None:
        client.get('/resource/room/process-rules')

    page = (
        client.get('/resource/room')
        .click('Verfügbarkeitszeiträume')
        .click('Verfügbarkeitszeitraum')
    )
    page.form['title'] = 'Täglich'
    page.form['extend'] = 'daily'
    page.form['start'] = '2019-01-01'
    page.form['end'] = '2019-01-02'
    page.form['as_whole_day'] = 'no'
    page.form['start_time'] = '08:00'
    page.form['end_time'] = '12:00'
    page.form['is_partly_available'] = 'no'
    page.form['per_time_slot'] = 2

    page.select_checkbox('except_for', 'Sa')
    page.select_checkbox('except_for', 'So')

    page = page.form.submit().follow()

    assert 'Verfügbarkeitszeitraum aktiv, 2 Verfügbarkeiten erstellt' in page
    assert count_allocations() == 2

    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('room')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = (
        scheduler.managed_allocations()
        .order_by(ResourceAllocation._start)
        .all()
    )
    allocation = allocations[0]
    allocation.quota_limit = 2
    token = scheduler.reserve(
        'info@example.org',
        dates=(allocation.display_start(), allocation.display_end()),
        quota=2,
    )
    scheduler.approve_reservations(token)
    transaction.commit()

    # Modifying the rule applies changes where possible, but
    # existing reserved slots remain unaffected.
    edit_page = client.get('/resource/room')
    edit_page = edit_page.click('Verfügbarkeitszeiträume').click('Bearbeiten')
    form = edit_page.form
    form['title'] = 'Renamed room'

    edit_page = form.submit().follow()

    assert 'Renamed room' in edit_page
    assert not edit_page.pyquery('.alert-box.warning')

    scheduler.allocate(
        dates=(
            datetime(2019, 1, 3, 8),
            datetime(2019, 1, 3, 12),
        ),
    )
    transaction.commit()

    edit_page = client.get('/resource/room')
    edit_page = edit_page.click('Verfügbarkeitszeiträume').click('Bearbeiten')
    form = edit_page.form
    form['start'] = '2019-01-01'
    form['end'] = '2019-01-03'
    edit_page = form.submit().follow()

    warning = edit_page.pyquery('.alert-box.warning').text()
    assert '1 Verfügbarkeiten wurden nicht erstellt' in warning


def test_allocation_rules_overlap_warning(client: Client) -> None:
    client.login_admin()

    page = client.get('/resources').click('Raum')
    page.form['title'] = 'Room'
    page.form.submit()

    def new_rule() -> Any:
        return (
            client.get('/resource/room')
            .click('Verfügbarkeitszeiträume')
            .click('Verfügbarkeitszeitraum')
        )

    page = new_rule()
    page.form['title'] = 'Intern'
    page.form['start'] = '2019-01-07'
    page.form['end'] = '2019-01-11'
    page.form['as_whole_day'] = 'no'
    page.form['start_time'] = '08:00'
    page.form['end_time'] = '12:00'

    for weekday in ('Sa', 'So'):
        page.select_checkbox('except_for', weekday)

    page = page.form.submit().follow()
    assert 'Verfügbarkeitszeitraum aktiv, 5 Verfügbarkeiten erstellt' in page
    assert not page.pyquery('.alert-box.warning')

    # the weekend does not overlap with the weekdays
    page = new_rule()
    page.form['title'] = 'Wochenende'
    page.form['start'] = '2019-01-07'
    page.form['end'] = '2019-01-13'
    page.form['as_whole_day'] = 'yes'

    for weekday in ('Mo', 'Di', 'Mi', 'Do', 'Fr'):
        page.select_checkbox('except_for', weekday)

    page = page.form.submit().follow()
    assert not page.pyquery('.alert-box.warning')

    # this one shares three weekdays and the time of day with 'Intern'
    page = new_rule()
    page.form['title'] = 'Öffentlich'
    page.form['start'] = '2019-01-09'
    page.form['end'] = '2019-01-18'
    page.form['as_whole_day'] = 'no'
    page.form['start_time'] = '10:00'
    page.form['end_time'] = '14:00'

    for weekday in ('Sa', 'So'):
        page.select_checkbox('except_for', weekday)

    page = page.form.submit().follow()
    warning = page.pyquery('.alert-box.warning').text()
    assert '3 Verfügbarkeiten wurden nicht erstellt' in warning


def test_allocation_rules_delete(client: Client) -> None:
    client.login_admin()

    resources_page = client.get('/resources')

    page = resources_page.click('Raum')
    page.form['title'] = 'Room'
    page.form.submit()

    def count_allocations() -> int:
        s = '2000-01-01'
        e = '2050-01-31'

        return len(client.get(f'/resource/room/slots?start={s}&end={e}').json)

    def run_cronjob() -> None:
        client.get('/resource/room/process-rules')

    page = client.get('/resource/room').click(
        "Verfügbarkeitszeiträume").click("Verfügbarkeitszeitraum")
    page.form['title'] = 'Täglich'
    page.form['extend'] = 'daily'
    page.form['start'] = '2019-01-01'
    page.form['end'] = '2019-01-02'
    page.form['as_whole_day'] = 'yes'

    page.select_checkbox('except_for', "Sa")
    page.select_checkbox('except_for', "So")

    page = page.form.submit().follow()

    assert 'Verfügbarkeitszeitraum aktiv, 2 Verfügbarkeiten erstellt' in page
    assert count_allocations() == 2

    # delete the rule
    edit_page = client.get('/resource/room').click("Verfügbarkeitszeiträume")
    delete_links = edit_page.html.find_all('a', string='Löschen')
    client.post(str(delete_links[0].attrs['ic-post-to']))
    page = client.get(edit_page.request.path)
    assert 'wurde gelöscht, zusammen mit 2 Verfügbarkeiten' in page


def test_allocation_rules_copy_paste(client: Client) -> None:
    client.login_admin()

    resources_page = client.get('/resources')

    page = resources_page.click('Raum')
    page.form['title'] = 'Room 1'
    page.form.submit()

    page = resources_page.click('Raum')
    page.form['title'] = 'Room 2'
    page.form.submit()

    def count_allocations(room: int) -> int:
        return len(
            client.get(
                f'/resource/room-{room}/slots?start=2000-01-01&end=2050-01-31'
            ).json
        )

    def run_cronjob() -> None:
        client.get('/resource/room/process-rules')

    page = (
        client.get('/resource/room-1')
        .click('Verfügbarkeitszeiträume')
        .click('Verfügbarkeitszeitraum')
    )
    page.form['title'] = 'Täglich'
    page.form['extend'] = 'daily'
    page.form['start'] = '2019-01-01'
    page.form['end'] = '2019-01-02'
    page.form['as_whole_day'] = 'yes'

    page.select_checkbox('except_for', 'Sa')
    page.select_checkbox('except_for', 'So')

    page = page.form.submit().follow()

    assert 'Verfügbarkeitszeitraum aktiv, 2 Verfügbarkeiten erstellt' in page
    assert count_allocations(1) == 2
    assert count_allocations(2) == 0

    # Copy the rule
    edit_page = client.get('/resource/room-1').click('Verfügbarkeitszeiträume')
    copy_links = edit_page.html.find_all('a', string='Kopieren')
    client.post(str(copy_links[0].attrs['ic-post-to']))
    edit_page = client.get(edit_page.request.path)
    assert 'in die Zwischenablage kopiert' in edit_page

    # Paste the rule in the other room
    edit_page = client.get('/resource/room-2').click('Verfügbarkeitszeiträume')
    paste_links = edit_page.html.find_all('a', string='Einfügen')
    client.post(str(paste_links[0].attrs['ic-post-to']))
    edit_page = client.get(edit_page.request.path)
    assert 'wurde eingefügt' in edit_page
    assert count_allocations(1) == 2
    assert count_allocations(2) == 2


def test_allocation_rules_batch_copy(client: Client) -> None:
    client.login_admin()

    resources_page = client.get('/resources')
    for title in ('Source', 'Target 1', 'Target 2'):
        page = resources_page.click('Raum')
        page.form['title'] = title
        page.form.submit()

    for title, start, end in (
        ('Week one', '2019-01-01', '2019-01-02'),
        ('Week two', '2019-01-08', '2019-01-09'),
    ):
        page = client.get('/resource/source/new-rule')
        page.form['title'] = title
        page.form['start'] = start
        page.form['end'] = end
        page.form['as_whole_day'] = 'yes'
        page.form.submit()

    page = client.get('/resource/source/copy-rules')
    assert page.form.get('rules', index=0).checked
    assert page.form.get('rules', index=1).checked
    page.select_checkbox('resources', 'Allgemein - Target 1')
    page.select_checkbox('resources', 'Allgemein - Target 2')
    page = page.form.submit().follow()

    assert '2 Verfügbarkeitszeiträume auf 2 Ressourcen kopiert' in page
    for target in ('target-1', 'target-2'):
        rules_page = client.get(f'/resource/{target}/rules')
        assert 'Week one' in rules_page
        assert 'Week two' in rules_page
        slots = client.get(
            f'/resource/{target}/slots' '?start=2019-01-01&end=2019-01-10'
        ).json
        assert len(slots) == 4


def test_allocation_rules_on_daypasses(client: Client) -> None:
    client.login_admin()

    resources_page = client.get('/resources')

    page = resources_page.click('Tageskarte', index=0)
    page.form['title'] = 'Daypass'
    page.form.submit()

    page = resources_page.click('Tageskarte', index=0)
    page.form['title'] = 'Daypass'
    page = page.form.submit()
    assert 'Eine Resource mit diesem Namen existiert bereits' in page

    def count_allocations() -> int:
        s = '2000-01-01'
        e = '2050-01-31'

        return len(
            client.get(f'/resource/daypass/slots?start={s}&end={e}').json
        )

    def run_cronjob() -> None:
        client.get('/resource/daypass/process-rules')

    page = (
        client.get('/resource/daypass')
        .click('Verfügbarkeitszeiträume')
        .click('Verfügbarkeitszeitraum')
    )
    page.form['title'] = 'Monatlich'
    page.form['extend'] = 'monthly'
    page.form['start'] = '2019-01-01'
    page.form['end'] = '2019-01-31'
    page.form['daypasses'] = '1'
    page.form['daypasses_limit'] = '1'
    page = page.form.submit().follow()

    assert 'Verfügbarkeitszeitraum aktiv, 31 Verfügbarkeiten erstellt' in page
    assert count_allocations() == 31

    # running the cronjob on an ordinary day will not change anything
    with freeze_time('2019-01-30 22:00:00'):
        run_cronjob()

    assert count_allocations() == 31

    # only run at the end of the month does it work
    with freeze_time('2019-01-31 22:00:00'):
        run_cronjob()

    assert count_allocations() == 59

    # running it a second time on the same day has no effect
    with freeze_time('2019-01-31 22:00:00'):
        run_cronjob()

    assert count_allocations() == 59

    # add another month
    with freeze_time('2019-02-28 22:00:00'):
        run_cronjob()

    assert count_allocations() == 90

    # let's stop the rule, which should leave existing allocations
    page = client.get('/resource/daypass').click('Verfügbarkeitszeiträume')
    page.click('Stop')

    page = client.get('/resource/daypass').click('Verfügbarkeitszeiträume')
    assert 'Keine Verfügbarkeitszeiträume' in page
    assert count_allocations() == 90


def test_allocation_rules_with_holidays(client: Client) -> None:
    client.login_admin()

    page = client.get('/holiday-settings')
    page.select_checkbox('cantonal_holidays', 'Zug')
    page.form.submit()

    resources_page = client.get('/resources')
    page = resources_page.click('Tageskarte', index=0)
    page.form['title'] = 'Daypass'
    page.form.submit()

    def count_allocations() -> int:
        s = '2000-01-01'
        e = '2050-01-31'

        return sum(
            1
            for slot in client.get(
                f'/resource/daypass/slots?start={s}&end={e}'
            ).json
            if slot['kind'] == 'allocation'
        )

    def run_cronjob() -> None:
        client.get('/resource/daypass/process-rules')

    page = (
        client.get('/resource/daypass')
        .click('Verfügbarkeitszeiträume')
        .click('Verfügbarkeitszeitraum')
    )
    page.form['title'] = 'Jährlich'
    page.form['extend'] = 'yearly'
    page.form['start'] = '2019-01-01'
    page.form['end'] = '2019-12-31'
    page.form['daypasses'] = '1'
    page.form['daypasses_limit'] = '1'
    page.form['on_holidays'] = 'no'
    page = page.form.submit().follow()

    assert 'Verfügbarkeitszeitraum aktiv, 350 Verfügbarkeiten erstellt' in page
    assert count_allocations() == 350

    # running the cronjob on an ordinary day will not change anything
    with freeze_time('2019-01-31 22:00:00'):
        run_cronjob()

    assert count_allocations() == 350

    # only run at the end of the year does it work
    with freeze_time('2019-12-31 22:00:00'):
        run_cronjob()

    assert count_allocations() == 701


def test_allocation_rules_with_school_holidays(client: Client) -> None:
    client.login_admin()

    page = client.get('/holiday-settings')
    page.form['school_holidays'] = (
        '01.03.2019 - 15.03.2019\n06.03.2020 - 20.03.2020'
    )
    page.form.submit()

    resources = client.get('/resources')
    page = resources.click('Tageskarte', index=0)
    page.form['title'] = 'Daypass'
    page.form.submit()

    def count_allocations() -> int:
        s = '2000-01-01'
        e = '2050-01-31'

        return sum(
            1
            for slot in client.get(
                f'/resource/daypass/slots?start={s}&end={e}'
            ).json
            if slot['kind'] == 'allocation'
        )

    def run_cronjob() -> None:
        client.get('/resource/daypass/process-rules')

    page = (
        client.get('/resource/daypass')
        .click('Verfügbarkeitszeiträume')
        .click('Verfügbarkeitszeitraum')
    )
    page.form['title'] = 'Jährlich'
    page.form['extend'] = 'yearly'
    page.form['start'] = '2019-01-01'
    page.form['end'] = '2019-12-31'
    page.form['daypasses'] = '1'
    page.form['daypasses_limit'] = '1'
    page.form['during_school_holidays'] = 'no'
    page = page.form.submit().follow()

    assert 'Verfügbarkeitszeitraum aktiv, 350 Verfügbarkeiten erstellt' in page
    assert count_allocations() == 350

    # running the cronjob on an ordinary day will not change anything
    with freeze_time('2019-01-31 22:00:00'):
        run_cronjob()

    assert count_allocations() == 350

    # only run at the end of the year does it work
    with freeze_time('2019-12-31 22:00:00'):
        run_cronjob()

    assert count_allocations() == 701


def test_allocation_rules_extend_on(client: Client) -> None:
    client.login_admin()

    page = client.get('/holiday-settings')
    page.form['school_holidays'] = (
        '01.03.2019 - 15.03.2019\n06.03.2020 - 20.03.2020'
    )
    page.form.submit()

    resources = client.get('/resources')
    page = resources.click('Tageskarte', index=0)
    page.form['title'] = 'Daypass'
    page.form.submit()

    def count_allocations() -> int:
        s = '2000-01-01'
        e = '2050-01-31'

        return sum(
            1
            for slot in client.get(
                f'/resource/daypass/slots?start={s}&end={e}'
            ).json
            if slot['kind'] == 'allocation'
        )

    def run_cronjob() -> None:
        client.get('/resource/daypass/process-rules')

    page = (
        client.get('/resource/daypass')
        .click('Verfügbarkeitszeiträume')
        .click('Verfügbarkeitszeitraum')
    )
    page.form['title'] = 'Jährlich'
    page.form['extend'] = 'yearly_scheduled'
    page.form['extend_on'] = '2019-10-31'
    page.form['start'] = '2019-01-01'
    page.form['end'] = '2019-12-31'
    page.form['daypasses'] = '1'
    page.form['daypasses_limit'] = '1'
    page.form['during_school_holidays'] = 'no'
    with freeze_time('2019-01-31 22:00:00'):
        page = page.form.submit().follow()

    assert 'Verfügbarkeitszeitraum aktiv, 350 Verfügbarkeiten erstellt' in page
    assert count_allocations() == 350

    # running the cronjob on an ordinary day will not change anything
    with freeze_time('2019-01-31 22:00:00'):
        run_cronjob()

    assert count_allocations() == 350

    # only run just before the scheduled date does work
    with freeze_time('2019-10-30 22:00:00'):
        run_cronjob()

    assert count_allocations() == 701


@freeze_time('2019-08-01', tick=True)
def test_zipcode_block(client: Client) -> None:
    client.login_admin()

    # enable zip-code blocking
    page = client.get('/resource/tageskarte/edit')
    page.form['definition'] = '\n'.join(('PLZ *= ___',))
    page.select_radio('payment_method', 'Keine Kreditkarten-Zahlungen')
    page.select_radio('pricing_method', 'Kostenlos')
    page.select_radio('extras_pricing_method', 'Pro Eintrag')
    page.select_radio('discount_method', 'Nur den Preis pro Eintrag/Stunde')
    page.form['zipcode_block_use'] = True
    page.form['zipcode_days'] = 1
    page.form['zipcode_field'] = 'PLZ'
    page.form['zipcode_list'] = '\n'.join(
        (
            '1234',
            '5678',
        )
    )
    page.form.submit().follow()

    # create a blocked and an unblocked allocation
    transaction.begin()

    scheduler = (
        ResourceCollection(client.app.libres_context)  # type: ignore[union-attr]
        .by_name('tageskarte')
        .get_scheduler(client.app.libres_context)
    )

    allocations = [
        *scheduler.allocate(
            dates=(datetime(2019, 8, 2), datetime(2019, 8, 2)),
            whole_day=True,
            quota=2,
            quota_limit=2,
        ),
        *scheduler.allocate(
            dates=(datetime(2019, 8, 3), datetime(2019, 8, 3)),
            whole_day=True,
            quota=2,
            quota_limit=2,
        ),
    ]

    transaction.commit()

    allocations[0] = client.app.session().merge(allocations[0])
    allocations[1] = client.app.session().merge(allocations[1])

    # reserve both allocations
    client = client.spawn()
    client.bound_reserve(allocations[0])(quota=1)
    client.bound_reserve(allocations[1])(quota=1)

    # one of them should now show a warning
    page = client.get('/resource/tageskarte/form')
    assert str(page).count('Postleitzahlen') == 1

    # the confirmation should fail
    page.form['email'] = 'info@example.org'
    page.form['plz'] = '0000'
    page = page.form.submit()

    # unless we have the right PLZ
    page.form['plz'] = '1234'
    page.form.submit().follow()

    # or unless we are admin
    client = client.spawn()
    client.login_admin()

    allocations[0] = client.app.session().merge(allocations[0])
    allocations[1] = client.app.session().merge(allocations[1])

    client.bound_reserve(allocations[0])(quota=1)
    client.bound_reserve(allocations[1])(quota=1)

    # we won't get a warning
    page = client.get('/resource/tageskarte/form')
    assert str(page).count('Postleitzahlen') == 0

    # and we can confirm
    page.form['email'] = 'info@example.org'
    page.form['plz'] = '0000'
    page.form.submit().follow()


def test_find_your_spot_link(client: Client) -> None:
    client.login_admin()

    resources = client.get('/resources')
    # This will be a group without a room so no find-your-spot link
    new = resources.click('Gegenstand')
    new.form['title'] = 'Item'
    new.form['group'] = 'Items'
    new.form.submit().follow()

    # A group with two rooms and a find-your-spot link
    new = resources.click('Raum')
    new.form['title'] = 'Meeting 1'
    new.form['group'] = 'Rooms'
    new.form.submit().follow()

    new = resources.click('Raum')
    new.form['title'] = 'Meeting 2'
    new.form['group'] = 'Rooms'
    new.form.submit().follow()

    # And a group with one room and therefore also a find-your-spot link
    new = resources.click('Gegenstand')
    new.form['title'] = 'Item 2'
    new.form['group'] = 'Something'
    new.form.submit().follow()

    new = resources.click('Raum')
    new.form['title'] = 'Room'
    new.form['group'] = 'Something'
    new.form.submit().follow()

    page = client.get('/resources')

    assert page.pyquery('#Allgemein .find-your-spot-link')
    assert not page.pyquery('#Items .find-your-spot-link')
    assert page.pyquery('#Rooms .find-your-spot-link')
    assert page.pyquery('#Something .find-your-spot-link')


def test_resource_recipient_overview(client: Client) -> None:
    resources = ResourceCollection(client.app.libres_context)
    gymnasium = resources.add('Gymnasium', 'Europe/Zurich', type='room')
    dailypass = resources.add('Dailypass', 'Europe/Zurich', type='daypass')
    meeting = resources.add('Meeting', 'Europe/Zurich', type='room')

    recipients = ResourceRecipientCollection(client.app.session())
    recipients.add(
        name='John',
        medium='email',
        address='john@example.org',
        new_reservations=True,
        daily_reservations=True,
        send_on=['FR', 'SU'],
        resources=[gymnasium.id.hex, dailypass.id.hex, meeting.id.hex],
    )

    # John will still have the meeting room id as his resource, but this should
    # not make any problems
    resources.delete(meeting)

    transaction.commit()
    client.login_admin()

    page = client.get('/resource-recipients')
    assert 'John' in page
    assert 'john@example.org' in page
    assert 'Erhält Benachrichtigungen für neue Reservationen.' in page
    assert 'für Reservationen des Tages an folgenden Tagen:' in page
    assert 'Fr , So' in page
    assert 'Gymnasium' in page
    assert 'Dailypass' in page
    assert 'Meeting' not in page


@freeze_time('2024-04-08', tick=True)
def test_reserve_fractions_of_hours_total_correct_in_price(
    client: Client,
) -> None:
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource
    resource.pricing_method = 'per_hour'
    resource.price_per_hour = 10.00
    resource.payment_method = 'manual'

    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(
            datetime(2024, 4, 9, 10, 0),
            datetime(2024, 4, 9, 14, 0),  # 4-hour slot
        ),
        partly_available=True,
        whole_day=False,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # Reserve 1.5 hours (10:00 to 11:30)
    result = reserve(start='10:00', end='11:30')
    assert result.json == {'success': True}

    # Check price on confirmation page
    form_page = client.get('/resource/tageskarte/form')
    form_page.form['email'] = 'tester@example.org'

    confirmation_page = form_page.form.submit().follow()

    # Expected price: 1.5 hours * 10.00 CHF/hour = 15.00 CHF
    total_amount_dt = confirmation_page.pyquery('dt:contains("Totalbetrag")')
    assert total_amount_dt, 'Total amount dt not found'
    total_amount_dd = total_amount_dt.next('dd')
    assert total_amount_dd, 'Total amount dd not found'
    assert total_amount_dd.text().strip() == '15.00'
    assert '10:00 - 11:30' in confirmation_page

    # Check price in reservations JSON
    reservations_url = '/resource/tageskarte/reservations'
    reservations_data = client.get(reservations_url).json['reservations']
    assert len(reservations_data) == 1
    assert reservations_data[0]['price']['amount'] == 15.00


@freeze_time('2015-08-28', tick=True)
def test_my_reservations_view(client: Client) -> None:
    # prepare the required data
    EMAIL = 'info@example.org'
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28), datetime(2015, 8, 28)), whole_day=True
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create a reservation
    assert reserve().json == {'success': True}
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = EMAIL
    formular.form.submit().follow().form.submit()

    client2 = client.spawn()

    # by default this view is disabled
    client.get('/resources/my-reservations', status=404)
    client.get('/resources/my-reservations-json', status=404)
    client.get('/resources/my-reservations-pdf', status=404)
    client.get('/resources/my-reservations-subscribe', status=404)
    client.get('/resources/my-reservations-ical', status=403)

    # let's enable it
    admin = client.spawn()
    admin.login_admin()
    settings = admin.get('/').click('Module aktivieren/deaktivieren')
    settings.form['citizen_login_enabled'].checked = True
    settings.form.submit().follow()

    # now we don't have access yet
    client.get('/resources/my-reservations-json', status=403)
    client.get('/resources/my-reservations-pdf', status=403)
    login = client.get('/resources/my-reservations?date=20150828').follow()
    login.form['email'] = EMAIL
    confirm = login.form.submit().follow()
    assert len(os.listdir(client.app.maildir)) == 2
    message = client.get_email(1)['TextBody']
    token = re.search(r'&token=([^)]+)', message).group(1)  # type: ignore[union-attr]
    confirm.form['token'] = token
    reservations = confirm.form.submit().follow()
    assert reservations.request.path_qs == (
        '/resources/my-reservations?date=20150828'
    )
    reservations = client.get(
        '/resources/my-reservations-json?start=2015-08-28&end=2015-08-29'
    )
    assert reservations.status_code == 200
    assert 'Access-Control-Allow-Origin' not in reservations.headers

    # accessing the PDF without a date filter is not allowed
    client.get('/resources/my-reservations-pdf', status=400)
    pdf = client.get(
        '/resources/my-reservations-pdf?start=2015-08-28&end=2015-08-29'
    )
    _, pdf_content = extract_pdf_info(BytesIO(pdf.body))
    assert '28. August 2015 - 29. August 2015' in pdf_content
    assert 'Ganztägig' in pdf_content
    assert 'Noch nicht akzeptiert' in pdf_content
    # the authenticated citizen's own download filename may carry their email
    assert EMAIL in pdf.headers['Content-Disposition']

    # if we only include accepted reservations the PDF is empty
    pdf = client.get(
        '/resources/my-reservations-pdf'
        '?start=2015-08-28&end=2015-08-29&accepted=1'
    )
    _, pdf_content = extract_pdf_info(BytesIO(pdf.body))
    assert '28. August 2015 - 29. August 2015' in pdf_content
    assert 'Keine Daten verfügbar' in pdf_content

    # let's also check out the ticket specific pdf
    tickets = client.get('/tickets/ALL/all/my-tickets')
    pdf = tickets.click(href='reservations-pdf')
    _, pdf_content = extract_pdf_info(BytesIO(pdf.body))
    assert 'Ganztägig' in pdf_content

    subscribe = client.get('/resources/my-reservations-subscribe')
    assert 'webcal://' in subscribe
    ical_url = re.search(  # type: ignore[union-attr]
        r'webcal://localhost(/[^"]+)', subscribe.text
    ).group(1)

    # accept the reservation so the ical file contains an event
    ticket = admin.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket.click('Alle Reservationen annehmen')

    # a Kaba code on the accepted reservation must never leak in a limited view
    KABA = 'KABA-SECRET-9999'
    session = client.app.session()
    reservation = session.query(Reservation).one()
    reservation.data = {**(reservation.data or {}), 'kaba': {'code': KABA}}
    org = client.app.org
    org.meta = {**org.meta, 'kaba_configurations': [{
        'site_id': 'site',
        'client_id': 'client',
        'client_secret': 'secret',
    }]}
    transaction.commit()

    # iCal folds long DESCRIPTION lines with '\r\n '; unfold before searching
    def ics_body(response: Any) -> str:
        return response.text.replace('\r\n ', '')

    assert client.get(ical_url).status_code == 200
    # the emailed ICS magic link (unauthenticated bare token) omits the code
    assert KABA not in ics_body(client.get(ical_url))

    # the acceptance email contains a durable magic link to subscribe to
    # the reservations calendar without login / mail verification
    accepted_mail = client.get_email(-1)['HtmlBody']
    assert 'Reservationskalender abonnieren' in accepted_mail
    mail_ical_url = unescape(re.search(  # type: ignore[union-attr]
        r'https?://localhost(/resources/my-reservations-ical[^"]+)',
        accepted_mail
    ).group(1))
    # anyone with the link can reach the feed, no authentication needed
    assert client2.get(mail_ical_url).status_code == 200
    # ...and exposes neither the code nor the email (body or filename)
    ics_response = client2.get(mail_ical_url)
    assert KABA not in ics_body(ics_response)
    assert EMAIL not in ics_response.text
    assert EMAIL not in ics_response.headers['Content-Disposition']

    # the acceptance email also contains a durable magic link to a limited
    # web summary (no login), with the option to log in for full details
    web_url = unescape(re.search(  # type: ignore[union-attr]
        r'https?://localhost(/resources/my-reservations\?token=[^"]+)',
        accepted_mail
    ).group(1))
    client3 = client.spawn()
    summary = client3.get(web_url)
    assert 'Für alle Details anmelden' in summary
    # the limited web summary never renders the Kaba door code or email address
    assert KABA not in summary.text
    assert EMAIL not in summary.text
    # the feed carries the token so the calendar loads without a session
    feed_url = unescape(re.search(  # type: ignore[union-attr]
        r'data-feed="([^"]+)"', summary.text
    ).group(1))
    assert 'token=' in feed_url
    feed = client3.get(f'{feed_url}&start=2015-08-28&end=2015-08-29')
    events = feed.json
    assert len(events) == 1
    # key codes are hidden and ticket deep-links removed in limited mode
    # empty url keeps the calendar entry but renders no link
    assert events[0]['url'] == ''
    # the limited JSON feed never exposes the Kaba door code or email address
    assert KABA not in feed.text
    assert EMAIL not in feed.text

    # add a second reservation request for the same email that never gets
    # accepted; the limited (accepted-only) view must not list it
    client4 = client.spawn()
    tageskarte = resources.by_name('tageskarte')
    assert tageskarte is not None
    scheduler = tageskarte.get_scheduler(client.app.libres_context)
    pending = scheduler.allocate(
        dates=(datetime(2015, 9, 4), datetime(2015, 9, 4)), whole_day=True
    )
    reserve = client4.bound_reserve(pending[0])
    transaction.commit()
    assert reserve().json == {'success': True}
    formular = client4.get('/resource/tageskarte/form')
    formular.form['email'] = EMAIL
    formular.form.submit().follow().form.submit()

    # both reservations now exist: one accepted, the new one still pending
    assert sorted(
        bool((r.data or {}).get('accepted'))
        for r in client.app.session().query(Reservation)
    ) == [False, True]

    # the limited JSON feed lists only the accepted 08-28 reservation; the
    # pending 09-04 request is excluded even though the window spans it
    wide = 'start=2015-08-28&end=2015-09-30'
    limited = client3.get(f'{feed_url}&{wide}').json
    assert len(limited) == 1
    assert '2015-08-28' in limited[0]['start']
    # the authenticated citizen sees both (accepted + pending)
    full = client.get(f'/resources/my-reservations-json?{wide}').json
    assert len(full) == 2

    # the pdf is reachable via the same token and shows the confirmed
    # reservation without a session
    pdf_feed_url = unescape(re.search(  # type: ignore[union-attr]
        r'data-pdf-url="([^"]+)"', summary.text
    ).group(1))
    assert 'token=' in pdf_feed_url
    pdf = client3.get(f'{pdf_feed_url}&{wide}')
    _, pdf_content = extract_pdf_info(BytesIO(pdf.body))
    assert '28. August 2015' in pdf_content
    # limited PDF: accepted only, no pending 09-04 entry ("4. September",
    # distinct from the header range's "30. September")
    assert 'Noch nicht akzeptiert' not in pdf_content
    assert '4. September 2015' not in pdf_content
    # the limited PDF exposes neither the code nor the email (body or filename)
    assert KABA not in pdf_content
    assert EMAIL not in pdf_content
    assert EMAIL not in pdf.headers['Content-Disposition']

    # POSITIVE CONTROL: the code is real and *does* surface for a logged-in
    # citizen via the explicit "with key codes" subscribe link
    subscribe = client.get('/resources/my-reservations-subscribe')
    ical_paths = re.findall(
        r'href="webcal://localhost(/resources/my-reservations-ical[^"]+)"',
        subscribe.text
    )
    assert len(ical_paths) == 2  # plain feed + with-key-codes feed
    plain_path, key_code_path = (unescape(p) for p in ical_paths)
    assert KABA not in ics_body(client.get(plain_path))
    assert KABA in ics_body(client.get(key_code_path))

    # without a token or session the pdf is forbidden
    client.spawn().get(
        '/resources/my-reservations-pdf?start=2015-08-28&end=2015-08-29',
        status=403
    )

    # a tampered token does not leak anything: html falls back to login,
    # the feeds return 403
    assert client.spawn().get(
        web_url[:-1] + ('x' if web_url[-1] != 'x' else 'y')
    ).follow().request.path == '/auth/citizen-login'
    client.spawn().get(
        feed_url[:-1] + ('x' if feed_url[-1] != 'x' else 'y')
        + '&start=2015-08-28&end=2015-08-29',
        status=403
    )

    # logging in "for details" with a *different* email must not escalate:
    # the visitor becomes that other email and sees its (empty) reservations,
    # never the magic-link email's data
    login = summary.click('Für alle Details anmelden')
    login.form['email'] = 'someone.else@example.org'
    confirm = login.form.submit().follow()
    tan = re.search(  # type: ignore[union-attr]
        r'&token=([^)\s]+)', client3.get_email(-1)['TextBody']
    ).group(1)
    confirm.form['token'] = tan
    confirm.form.submit().follow()

    # now authenticated as the other email: no reservations, no key code
    other_events = client3.get(
        '/resources/my-reservations-json?start=2015-08-28&end=2015-08-29'
    ).json
    assert other_events == []

    # someone else can open the same ical link without authentication
    assert client2.get(ical_url).status_code == 200
    # but not the other views
    client2.get('/resources/my-reservations-json', status=403)
    client2.get('/resources/my-reservations-pdf', status=403)
    login_page = client2.get('/resources/my-reservations')
    assert login_page.status_code == 302
    assert 'citizen-login' in (login_page.location or '')

    # with two accepted tickets, each email's ical link is scoped to its
    # ticket while the durable subscribe feed lists both
    ticket = admin.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket.click('Alle Reservationen annehmen')
    second_mail = client4.get_email(-1)['HtmlBody']
    second_ical_url = unescape(re.search(  # type: ignore[union-attr]
        r'https?://localhost(/resources/my-reservations-ical[^"]+)',
        second_mail
    ).group(1))

    def event_uids(response: Any) -> set[str]:
        return set(re.findall(r'UID:(\S+)', response.text))

    # each ticket's magic link is scoped to its own single reservation
    first_uids = event_uids(client.spawn().get(mail_ical_url))
    second_uids = event_uids(client.spawn().get(second_ical_url))
    assert len(first_uids) == 1
    assert len(second_uids) == 1
    assert first_uids.isdisjoint(second_uids)

    # the durable subscribe feed (no ticket token) lists both accepted events
    both_uids = event_uids(client.spawn().get(ical_url))
    assert both_uids == first_uids | second_uids


@pytest.mark.parametrize(
    'frozen_at,expected_status',
    [
        ('2026-05-29 11:59:59', 200),  # just before 2-hour expiry: proceeds
        ('2026-05-29 12:00:01', 403),  # just after 2-hour expiry → session
        # cleaned up
    ],
)
def test_reserve_form_session_expiry(
    client: Client,
    frozen_at: str,
    expected_status: int,
) -> None:
    # Regression: expired-session cleanup must run before bound_reservations.
    # Old placement (after bound_reservations) detached the reservation; the
    # template then crashed accessing info.price on the detached object.
    with freeze_time('2026-05-29 10:00:00'):
        resources = ResourceCollection(client.app.libres_context)
        resource = resources.by_name('tageskarte')
        assert resource is not None
        scheduler = resource.get_scheduler(client.app.libres_context)

        allocations = scheduler.allocate(
            dates=(datetime(2026, 5, 29), datetime(2026, 5, 29)),
            whole_day=True,
        )

        reserve = client.bound_reserve(allocations[0])
        transaction.commit()

        assert reserve(whole_day=True).json == {'success': True}

        formular = client.get('/resource/tageskarte/form')
        formular.form['email'] = 'info@example.org'

    with freeze_time(frozen_at):
        formular.form.submit(status=expected_status)


@freeze_time('2015-08-28', tick=True)
def test_migration_recreates_missing_reserved_slot(client: Client) -> None:
    # Migration test mirroring the real bug: two reservations on the same
    # partly-available allocation share one token (same session). The morning
    # slot's ReservedSlots are deleted (simulating the libres bug), while the
    # afternoon slot remains intact. The migration must recreate only the
    # missing morning slots, leave the afternoon slots untouched, and the
    # morning reservation must be adjustable afterwards.
    from libres.db.models import ReservedSlot
    from onegov.org.upgrade import fix_missing_reserved_slots

    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource_id = resource.id
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 8), datetime(2015, 8, 28, 16)),
        whole_day=False,
        partly_available=True,
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # Two bookings in the same session → same token.
    assert reserve('08:00', '12:00').json == {'success': True}
    assert reserve('13:00', '16:00').json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'user@example.org'
    ticket = formular.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    client.login_admin()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket = ticket.click('Alle Reservationen annehmen').follow()

    # Simulate the libres bug: delete only the morning reservation's slots.
    session = client.app.session()
    reservations = (
        session.query(Reservation)
        .filter_by(resource=resource_id)
        .order_by(Reservation.start)
        .all()
    )
    assert len(reservations) == 2
    morning_res, afternoon_res = reservations
    shared_token = morning_res.token
    afternoon_start = (
        afternoon_res.start
    )  # capture before commit expires state
    morning_end = morning_res.end

    afternoon_slot_count = (
        session.query(ReservedSlot)
        .filter(
            ReservedSlot.reservation_token == shared_token,
            ReservedSlot.start >= afternoon_start,
        )
        .count()
    )

    session.query(ReservedSlot).filter(
        ReservedSlot.reservation_token == shared_token,
        ReservedSlot.end <= morning_end,
    ).delete()
    transaction.commit()

    # Migration recreates the missing morning slots only.
    session = client.app.session()
    recreated_starts, deleted_starts = fix_missing_reserved_slots(session)
    transaction.commit()

    assert len(recreated_starts) == 1
    assert deleted_starts == []

    # Afternoon slots must be untouched.
    session = client.app.session()
    assert (
        session.query(ReservedSlot)
        .filter(
            ReservedSlot.reservation_token == shared_token,
            ReservedSlot.start >= afternoon_start,
        )
        .count()
    ) == afternoon_slot_count

    # Morning reservation must now be adjustable.
    adjust = ticket.click('Anpassen', index=0)
    adjust.form['start_time'] = '08:00'
    adjust.form['end_time'] = '10:00'
    ticket = adjust.form.submit().follow()
    assert '08:00' in ticket
    assert '10:00' in ticket


@freeze_time('2015-08-28', tick=True)
def test_migration_removes_reservation_when_slot_is_taken(
    client: Client,
) -> None:
    # Migration test: when the slot originally belonging to a reservation is
    # now owned by a different reservation, the migration deletes the orphaned
    # reservation and adds a note to its ticket.
    from libres.db.models import ReservedSlot
    from onegov.chat import MessageCollection
    from onegov.org.upgrade import fix_missing_reserved_slots
    from onegov.ticket import TicketCollection

    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource_id = resource.id
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    assert reserve('10:00', '12:00').json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'user@example.org'
    ticket = formular.form.submit().follow().form.submit().follow()
    assert 'RSV-' in ticket.text

    client.login_admin()
    ticket_page = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket_page.click('Alle Reservationen annehmen').follow()

    # Simulate a conflict: reassign the reservation's slots to a foreign token
    # so the time range is now "taken" by another owner.
    other_token = uuid4()
    session = client.app.session()
    reservation = (
        session.query(Reservation).filter_by(resource=resource_id).one()
    )
    reservation_id = reservation.id
    reservation_token = reservation.token

    session.query(ReservedSlot).filter_by(
        reservation_token=reservation_token
    ).update({'reservation_token': other_token})
    transaction.commit()

    # Migration must detect the conflict, delete the reservation, and note it.
    session = client.app.session()
    recreated_starts, deleted_starts = fix_missing_reserved_slots(session)
    transaction.commit()

    assert recreated_starts == []
    assert len(deleted_starts) == 1
    _start, noted = deleted_starts[0]
    assert noted is True  # reservation is in the future → ticket note added

    # The orphaned reservation must be gone.
    session = client.app.session()
    assert (
        session.query(Reservation).filter_by(id=reservation_id).first() is None
    )

    # A note must have been added to the ticket.
    t = TicketCollection(session).by_handler_id(reservation_token.hex)
    assert t is not None
    notes: list[Any] = (
        MessageCollection(session, type='ticket_note', channel_id=t.number)
        .query()
        .all()
    )
    assert any('irrtümlich storniert' in (n.text or '') for n in notes)


@freeze_time('2026-08-01', tick=True)
def test_delete_reservation_ticket_removes_reserved_slots(
    client: Client,
) -> None:
    # Deleting a reservation ticket must also remove its reserved slots.
    # Previously prepare_delete_ticket deleted the reservations directly
    # (bypassing the scheduler), leaving orphaned slots behind (OGC-3388).
    from libres.db.models import ReservedSlot
    from onegov.ticket import Ticket

    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2026, 8, 29, 10), datetime(2026, 8, 29, 18)),
        partly_available=True,
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    assert reserve('10:00', '18:00').json == {'success': True}
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'user@example.org'
    formular.form.submit().follow().form.submit().follow()

    client.login_admin()
    client.get('/tickets/ALL/open').click('Annehmen').follow()

    session = client.app.session()
    ticket = session.query(Ticket).one()
    token = session.query(Reservation).one().token
    assert session.query(ReservedSlot).filter_by(
        reservation_token=token).count() > 0

    ticket.handler.prepare_delete_ticket()
    transaction.commit()

    session = client.app.session()
    assert session.query(Reservation).filter_by(token=token).count() == 0
    assert session.query(ReservedSlot).filter_by(
        reservation_token=token).count() == 0

    # calling it again, now that the reservations are gone, is a no-op
    session.query(Ticket).one().handler.prepare_delete_ticket()


def _reserve_tageskarte_for_cancellation(client: Client) -> str:
    """Reserve a whole-day slot on 'tageskarte' with cancellation requests
    enabled and return the ticket status URL (ticket still open, unaccepted).

    The slot is in the future (relative to the frozen 2026-07-01) so the
    'reservations in the past' guard does not short-circuit the flow.

    """
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Note = ___'
    resource.allow_cancellation_requests = True
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2026, 7, 15), datetime(2026, 7, 15)),
        whole_day=True,
        quota=1,
        quota_limit=1,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    result = reserve(quota=1, whole_day=True)
    assert result.json == {'success': True}
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['note'] = 'Test'
    ticket_page = formular.form.submit().follow().form.submit().follow()
    ticket_url = ticket_page.request.url
    assert '/status' in ticket_url
    return ticket_url


@freeze_time('2026-07-01', tick=True)
def test_reservation_cancellation_request(client: Client) -> None:
    from onegov.chat import MessageCollection

    # form validation: enabling without a reply_to address must fail
    client.login_admin()
    edit = client.get('/resource/tageskarte/edit')
    edit.form['reply_to'] = ''
    edit.form['allow_cancellation_requests'] = True
    page = edit.form.submit()
    assert page.status_int == 200
    client.logout()

    # setup: resource with cancellation disabled (default) and a recipient
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    resource.definition = 'Note = ___'
    resource.reply_to = 'reply@example.org'
    scheduler = resource.get_scheduler(client.app.libres_context)

    recipients = ResourceRecipientCollection(client.app.session())
    recipients.add(
        name='Admin',
        medium='email',
        address='admin@example.org',
        rejected_reservations=True,
        resources=[resource.id.hex],
    )
    # a recipient registered for cancellation requests must be notified when
    # a cancellation request is submitted
    recipients.add(
        name='Cancellation Watcher',
        medium='email',
        address='cancelwatch@example.org',
        cancellation_requests=True,
        resources=[resource.id.hex],
    )

    allocations = scheduler.allocate(
        dates=(datetime(2026, 7, 15), datetime(2026, 7, 15)),
        whole_day=True,
        quota=1,
        quota_limit=1,
    )

    reserve = client.bound_reserve(allocations[0])
    transaction.commit()

    # create reservation and submit form
    result = reserve(quota=1, whole_day=True)
    assert result.json == {'success': True}
    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'info@example.org'
    formular.form['note'] = 'Test'
    ticket_page = formular.form.submit().follow().form.submit().follow()
    ticket_url = ticket_page.request.url

    # accept the reservation as supporter
    client.login_supporter()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket = ticket.click('Alle Reservationen annehmen').follow()
    ticket.click('Ticket abschliessen')
    client.logout()

    assert '/status' in ticket_url
    cancel_url = ticket_url.replace('/status', '/request-cancellation')

    # guard: disabled feature redirects to status (tested before
    # flow deletes reservations)
    resource = client.app.session().query(Resource).filter_by(
        name='tageskarte'
    ).one()
    assert not resource.allow_cancellation_requests
    response = client.get(cancel_url).follow()
    assert response.request.url.endswith('/status')

    # enable cancellation requests; the acceptance email sent earlier has no
    # cancel link since it was sent while disabled (feature was off)
    resource = client.app.session().query(Resource).filter_by(
        name='tageskarte'
    ).one()
    resource.allow_cancellation_requests = True
    transaction.commit()

    assert len(os.listdir(client.app.maildir)) == 3  # open + accepted + closed
    assert 'request-cancellation' not in client.get_email(1)['HtmlBody']

    # auto-accept reservation tickets: request.auto_accept() now returns True,
    # which would suppress a ticket mail sent through send_ticket_mail. The
    # cancellation notification is sent as a direct transactional batch that
    # bypasses those heuristics, so it must still be delivered.
    client.app.org.ticket_auto_accepts = ['RSV']
    transaction.commit()

    cancel_page = client.get(cancel_url)
    assert 'Stornierungsanfrage' in cancel_page
    status = cancel_page.form.submit().follow()
    assert 'Stornierungsanfrage wurde eingereicht' in status

    # verify cancellation request emails sent
    maildir = client.app.maildir
    latest_batch = sorted(
        (os.path.join(maildir, p) for p in os.listdir(maildir)),
        key=os.path.getmtime,
    )[-1]
    with open(latest_batch) as fp:
        notification_batch = json.load(fp)
    assert {mail['To'] for mail in notification_batch} == {
        'supporter@example.org',
        'cancelwatch@example.org',
    }
    assert all(
        'Stornierungsanfrage' in mail['TextBody']
        for mail in notification_batch
    )

    # a second request while one is already pending shows the
    # already-submitted alert (the ticket is now reopened, not closed)
    already = client.get(cancel_url).follow()
    assert 'Stornierungsanfrage wurde bereits eingereicht' in already

    # reset auto-accept so the downstream (non-forced) accept mails are sent
    client.app.org.ticket_auto_accepts = []
    transaction.commit()

    session = client.app.session()
    tickets = TicketCollection(session)
    ticket_obj = tickets.query().filter_by(handler_code='RSV').one()
    assert ticket_obj.state == 'open'
    assert ticket_obj.handler_data.get('cancellation_requested') is True

    messages = (
        MessageCollection(session, channel_id=ticket_obj.number).query().all()
    )
    changes = [m.meta.get('change') for m in messages if hasattr(m, 'meta')]
    assert 'cancellation_requested' in changes

    # manager sees the callout and accept-cancellation button
    client.login_supporter()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    assert 'Stornierung beantragt' in ticket
    assert 'Stornierung akzeptieren' in ticket

    # manager accepts the cancellation
    accept_link = ticket.pyquery('a.delete-link')[0].attrib['ic-get-from']
    ticket = client.get(accept_link).follow()
    assert 'Stornierung akzeptiert' in ticket

    # reservation is deleted
    session = client.app.session()
    assert session.query(Reservation).count() == 0

    # two emails: cancellation-accepted to customer and
    # notification to admin recipient
    assert len(os.listdir(client.app.maildir)) == 6
    emails_4_5 = [client.get_email(4), client.get_email(5)]
    customer_emails = [e for e in emails_4_5 if 'info@example.org' in e['To']]
    admin_emails = [e for e in emails_4_5 if 'admin@example.org' in e['To']]
    assert len(customer_emails) == 1, 'Expected one customer email'
    assert len(admin_emails) == 1, 'Expected one admin notification'
    assert 'Stornierung akzeptiert' in customer_emails[0]['Subject']
    assert (
        'Stornierungsanfrage wurde akzeptiert'
        in customer_emails[0]['TextBody']
    )
    assert 'Reservationen wurden storniert' in admin_emails[0]['TextBody']
    assert 'Stornierung akzeptiert' in admin_emails[0]['Subject']

    # activity feed shows cancellation_accepted, flag is cleared
    # from handler_data
    ticket_obj = tickets.query().filter_by(handler_code='RSV').one()
    assert not ticket_obj.handler_data.get('cancellation_requested')

    messages = (
        MessageCollection(session, channel_id=ticket_obj.number).query().all()
    )
    changes = [m.meta.get('change') for m in messages if hasattr(m, 'meta')]
    assert 'cancellation_accepted' in changes

    # guard: after all reservations are canceled, cancel link redirects to
    # status view with message
    response = client.get(cancel_url).follow()
    assert response.request.url.endswith('/status')
    assert (
        'Alle Reservationen für dieses Ticket wurden bereits storniert.'
        in response
    )


@freeze_time('2026-07-01', tick=True)
def test_reservation_cancellation_request_payment_guard(
    client: Client,
) -> None:
    from decimal import Decimal
    from onegov.pay import Payment

    ticket_url = _reserve_tageskarte_for_cancellation(client)

    # accept + close as supporter
    client.login_supporter()
    client.get('/tickets/ALL/open').click('Annehmen').follow().click(
        'Alle Reservationen annehmen'
    ).follow().click('Ticket abschliessen')
    client.logout()

    cancel_url = ticket_url.replace('/status', '/request-cancellation')

    # attach an invoiced payment to the reservation
    session = client.app.session()
    reservation = session.query(CustomReservation).one()
    reservation.payment = Payment(
        source='manual',
        amount=Decimal('10'),
        currency='CHF',
        state='invoiced',
    )
    transaction.commit()

    # direct access must redirect with an alert when payment is invoiced
    response = client.get(cancel_url).follow()
    assert 'Zahlung bereits in Rechnung gestellt' in response


@freeze_time('2026-07-01', tick=True)
def test_reservation_cancellation_request_state_guard(client: Client) -> None:
    ticket_url = _reserve_tageskarte_for_cancellation(client)
    cancel_url = ticket_url.replace('/status', '/request-cancellation')

    # a non-archived ticket (here still open/unaccepted) can access the
    # cancellation form; only the archived state blocks the request
    cancel_page = client.get(cancel_url)
    assert 'Stornierungsanfrage' in cancel_page

    # accept the reservations and close the ticket as supporter, then archive
    client.login_supporter()
    client.get('/tickets/ALL/open').click('Annehmen').follow().click(
        'Alle Reservationen annehmen'
    ).follow().click('Ticket abschliessen')
    client.logout()

    session = client.app.session()
    tickets = TicketCollection(session)
    ticket_obj = tickets.query().filter_by(handler_code='RSV').one()
    ticket_obj.archive_ticket()
    transaction.commit()

    session = client.app.session()
    tickets = TicketCollection(session)
    ticket_obj = tickets.query().filter_by(handler_code='RSV').one()
    assert ticket_obj.state == 'archived'

    # an archived ticket can no longer request cancellation and is redirected
    # to the status view with the archived alert
    response = client.get(cancel_url).follow()
    assert response.request.url.endswith('/status')
    assert 'Eine Stornierungsanfrage kann nicht mehr eingereicht' in response


@freeze_time('2026-07-01', tick=True)
def test_reservation_cancellation_request_select_single(
    client: Client,
) -> None:
    """Cancel only one of two reservations on the same ticket."""

    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    resource.allow_cancellation_requests = True
    scheduler = resource.get_scheduler(client.app.libres_context)

    # two 2.5-hour allocations on consecutive days (local Europe/Zurich time)
    allocs = scheduler.allocate(
        dates=[
            (datetime(2026, 7, 1, 10, 0), datetime(2026, 7, 1, 12, 30)),
            (datetime(2026, 7, 2, 10, 0), datetime(2026, 7, 2, 12, 30)),
        ],
        whole_day=False,
    )

    reserve1 = client.bound_reserve(allocs[0])
    reserve2 = client.bound_reserve(allocs[1])
    transaction.commit()

    assert reserve1(quota=1, whole_day=False).json == {'success': True}
    assert reserve2(quota=1, whole_day=False).json == {'success': True}

    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'
    ticket_page = formular.form.submit().follow().form.submit().follow()
    ticket_url = ticket_page.request.url

    # accept + close as supporter
    client.login_supporter()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    ticket.click('Alle Reservationen annehmen').follow().click(
        'Ticket abschliessen'
    )
    client.logout()

    # cancellation page shows checkboxes for each reservation with their dates
    assert '/status' in ticket_url
    cancel_url = ticket_url.replace('/status', '/request-cancellation')
    cancel_page = client.get(cancel_url)
    # two checkboxes, one per reservation
    assert cancel_page.form.fields.get('reservation_ids') is not None
    assert len(cancel_page.form.fields['reservation_ids']) == 2
    # labels show local time (not raw UTC)
    assert '01.07.2026 10:00 - 12:30' in cancel_page.text
    assert '02.07.2026 10:00 - 12:30' in cancel_page.text

    # get reservation IDs from the DB to know which to select
    session = client.app.session()
    reservation_ids = sorted(r.id for r in session.query(Reservation).all())
    assert len(reservation_ids) == 2
    first_id = reservation_ids[0]
    second_id = reservation_ids[1]

    # select only the first reservation
    cancel_page.form['reservation_ids'] = [str(first_id)]
    status = cancel_page.form.submit().follow()
    assert 'Stornierungsanfrage wurde eingereicht' in status

    # admin view: cancellation warning shows the targeted reservation,
    # summary below shows all reservations for full context
    client.login_supporter()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()

    # cancellation section uses same ticket-summary CSS as #summary
    cancellation = ticket.pyquery(
        '.hide-for-print .ticket-cancellation-request'
    )
    assert len(cancellation) == 1
    # only the targeted reservation is shown
    assert len(cancellation.find('li')) == 1
    # local time 10:00 - 12:30 (not raw UTC 08:00 - 10:30)
    assert '10:00 - 12:30' in cancellation.text()

    # summary section (#summary) shows all reservations for full context
    assert len(ticket.pyquery('#summary .reservations li')) == 2

    # reject-reservation with a non-numeric id raises HTTPBadRequest
    reject_base = ticket.pyquery('#summary a.delete-link').eq(0).attr(
        'ic-get-from').split('?')[0]
    assert client.get(
        reject_base + '?reservation-id=abc', expect_errors=True
    ).status_int == 400

    # reject-reservation with a valid-looking but non-existent id shows warning
    resp = client.get(reject_base + '?reservation-id=0').follow()
    assert (
        'Die Reservation existiert nicht oder wurde bereits abgelehnt'
        in resp
    )

    accept_link = ticket.pyquery('a.delete-link')[0].attrib['ic-get-from']
    client.get(accept_link).follow()

    session = client.app.session()
    remaining = session.query(Reservation).all()
    assert len(remaining) == 1
    assert remaining[0].id == second_id

    # activity: exactly one 'accepted' ReservationMessage (from initial
    # acceptance), no spurious second one from the cancellation flow
    from onegov.chat import MessageCollection
    from onegov.org.models import ReservationMessage
    from onegov.ticket import TicketCollection
    ticket_obj = TicketCollection(session).query().filter_by(
        handler_code='RSV'
    ).one()
    messages = MessageCollection(
        session, channel_id=ticket_obj.number
    ).query().all()
    rsv_changes = [
        m.meta.get('change')
        for m in messages
        if isinstance(m, ReservationMessage)
    ]
    assert rsv_changes.count('accepted') == 1
    assert 'cancellation_requested' in rsv_changes
    assert 'cancellation_accepted' in rsv_changes
    # no 'accepted' after the cancellation was requested
    cancel_idx = rsv_changes.index('cancellation_requested')
    assert 'accepted' not in rsv_changes[cancel_idx:]


@freeze_time('2026-07-01', tick=True)
def test_reservation_accept_cancellation_stale(client: Client) -> None:
    """accept-cancellation warns gracefully when the targeted reservation
    was already deleted before the admin clicks accept."""

    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    resource.allow_cancellation_requests = True
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocs = scheduler.allocate(
        dates=[
            (datetime(2026, 7, 1, 10, 0), datetime(2026, 7, 1, 12, 30)),
            (datetime(2026, 7, 2, 10, 0), datetime(2026, 7, 2, 12, 30)),
        ],
        whole_day=False,
    )

    reserve1 = client.bound_reserve(allocs[0])
    reserve2 = client.bound_reserve(allocs[1])
    transaction.commit()

    assert reserve1(quota=1, whole_day=False).json == {'success': True}
    assert reserve2(quota=1, whole_day=False).json == {'success': True}

    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'
    ticket_page = formular.form.submit().follow().form.submit().follow()
    ticket_url = ticket_page.request.url

    client.login_supporter()
    client.get('/tickets/ALL/open').click('Annehmen').follow().click(
        'Alle Reservationen annehmen'
    ).follow().click('Ticket abschliessen')
    client.logout()

    # user requests cancellation for the first reservation only
    assert '/status' in ticket_url
    cancel_url = ticket_url.replace('/status', '/request-cancellation')
    cancel_page = client.get(cancel_url)
    session = client.app.session()
    reservation_ids = sorted(r.id for r in session.query(Reservation).all())
    first_id, second_id = reservation_ids[0], reservation_ids[1]
    cancel_page.form['reservation_ids'] = [str(first_id)]
    cancel_page.form.submit().follow()

    # delete the targeted reservation from the DB before the admin acts
    session = client.app.session()
    target = session.query(Reservation).filter_by(id=first_id).one()
    session.delete(target)
    transaction.commit()

    # admin accepts and then tries accept-cancellation on the now-stale id
    client.login_supporter()
    ticket = client.get('/tickets/ALL/open').click('Annehmen').follow()
    accept_link = ticket.pyquery('a.delete-link')[0].attrib['ic-get-from']
    resp = client.get(accept_link).follow()

    assert (
        'Die Reservation existiert nicht oder wurde bereits abgelehnt'
        in resp
    )

    # the surviving reservation is untouched
    session = client.app.session()
    remaining = session.query(Reservation).all()
    assert len(remaining) == 1
    assert remaining[0].id == second_id


def _grouped_cancellation_ticket(
    client: Client, slots: list[tuple[datetime, datetime]]
) -> str:
    """Reserve the given (future) slots on 'konferenzraum' as a single grouped
    ticket via the web form; return its request-cancellation URL."""
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('konferenzraum')
    assert resource is not None
    resource.allow_cancellation_requests = True
    scheduler = resource.get_scheduler(client.app.libres_context)
    allocs = scheduler.allocate(dates=slots, whole_day=False)
    reserves = [client.bound_reserve(alloc) for alloc in allocs]
    transaction.commit()
    for reserve in reserves:
        assert reserve(quota=1, whole_day=False).json == {'success': True}
    formular = client.get('/resource/konferenzraum/form')
    formular.form['email'] = 'info@example.org'
    ticket_url = (
        formular.form.submit().follow().form.submit().follow().request.url
    )
    assert '/status' in ticket_url
    return ticket_url.replace('/status', '/request-cancellation')


def _push_reservations_into_past(
    client: Client, cancel_url: str, count: int
) -> tuple[list[int], list[int]]:
    """Move the `count` earliest reservations of the ticket behind `cancel_url`
    into the past; return (past_ids, future_ids)."""
    session = client.app.session()
    ticket_id = UUID(cancel_url.split('/ticket/RSV/')[1].split('/')[0])
    ticket = session.query(Ticket).filter(Ticket.id == ticket_id).one()
    handler = ticket.handler
    assert isinstance(handler, ReservationHandler)
    reservations = sorted(
        handler.reservations, key=lambda r: r.start or datetime.min
    )
    past_ids = []
    for r in reservations[:count]:
        assert r.start is not None and r.end is not None
        r.start = r.start - timedelta(days=40)
        r.end = r.end - timedelta(days=40)
        past_ids.append(r.id)
    future_ids = [r.id for r in reservations[count:]]
    transaction.commit()
    return past_ids, future_ids


@freeze_time('2026-07-10', tick=True)
def test_reservation_request_cancellation_past_reservations(
    client: Client,
) -> None:
    """Past reservations are excluded from the cancellation flow: an all-past
    ticket is blocked outright, and on a partially-past ticket only the future
    reservations are selectable (dropping to a plain confirmation when a single
    future reservation remains)."""

    def slots(*days: int) -> list[tuple[datetime, datetime]]:
        return [
            (datetime(2026, 7, d, 10, 0), datetime(2026, 7, d, 12, 30))
            for d in days
        ]

    # all reservations in the past -> the request is blocked before the form
    cancel_url = _grouped_cancellation_ticket(client, slots(11, 12))
    _push_reservations_into_past(client, cancel_url, 2)
    response = client.get(cancel_url).follow()
    assert response.request.url.endswith('/status')
    assert 'Für vergangene Reservationen kann keine Stornierungsan' in response

    # two future + one past -> only the two future ones are selectable
    cancel_url = _grouped_cancellation_ticket(client, slots(13, 14, 15))
    past_ids, future_ids = _push_reservations_into_past(client, cancel_url, 1)
    cancel_page = client.get(cancel_url)
    values = {
        el.get('value')
        for el in cancel_page.pyquery('input[name=reservation_ids]')
    }
    assert values == {str(rid) for rid in future_ids}
    assert str(past_ids[0]) not in values

    # one future + one past -> the checkbox field is dropped (plain
    # confirmation, no per-reservation selection)
    cancel_url = _grouped_cancellation_ticket(client, slots(16, 17))
    _push_reservations_into_past(client, cancel_url, 1)
    cancel_page = client.get(cancel_url)
    assert cancel_page.form.fields.get('reservation_ids') is None
    assert len(cancel_page.pyquery('input[name=reservation_ids]')) == 0


@freeze_time('2026-07-01', tick=True)
def test_reservation_accept_cancellation_without_request(
    client: Client,
) -> None:
    """accept-cancellation redirects with an alert when no cancellation has
    been requested."""
    ticket_url = _reserve_tageskarte_for_cancellation(client)

    # accept + close the ticket, but never request a cancellation
    client.login_supporter()
    client.get('/tickets/ALL/open').click('Annehmen').follow().click(
        'Alle Reservationen annehmen'
    ).follow().click('Ticket abschliessen')

    accept_url = ticket_url.replace('/status', '/accept-cancellation')
    response = client.get(accept_url).follow()
    assert (
        'Für dieses Ticket wurde keine Stornierung beantragt'
        in response
    )


def test_resource_settings_return_to(client: Client) -> None:
    client.login_admin()

    # opening the settings from the resources overview remembers the origin,
    # so both the cancel link and a successful save return to the overview
    resources = client.get('/resources')
    settings = resources.click('Einstellungen', href='resource-settings')

    cancel_href = settings.pyquery('a.cancel-link').attr('href')
    assert cancel_href is not None and cancel_href.endswith('/resources')
    location = settings.form.submit().location
    assert location is not None and location.endswith('/resources')

    # opening it directly (no origin) falls back to the settings index
    settings = client.get('/resource-settings')
    cancel_href = settings.pyquery('a.cancel-link').attr('href')
    assert cancel_href is not None and cancel_href.endswith('/settings')
    location = settings.form.submit().location
    assert location is not None and location.endswith('/settings')

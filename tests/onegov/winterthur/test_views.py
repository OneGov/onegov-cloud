import pytest
import transaction

from datetime import timedelta
from freezegun import freeze_time
from functools import partial
from io import BytesIO
from onegov.event import EventCollection
from onegov.pdf import Pdf
from onegov.winterthur.collections import AddressCollection
from sedate import utcnow
from unittest.mock import patch, Mock
from webtest import Upload


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.csv import CSVFile
    from tests.shared.client import Client
    from .conftest import TestApp


def test_view_addresses(
    client: Client[TestApp],
    streets_csv: CSVFile,
    addresses_csv: CSVFile
) -> None:

    page = client.get('/streets')
    assert "Keine Strassen gefunden" in page

    transaction.begin()

    addresses = AddressCollection(client.app.session())
    addresses.import_from_csv(streets_csv, addresses_csv)

    transaction.commit()

    page = client.get('/streets')
    assert "Zürcherstrasse" in page
    page = page.click("Zürcherstrasse")

    assert "Zürcherstrasse 100" in page
    assert "Schlosstal" in page
    assert "Töss" in page


@pytest.mark.xfail(reason="the remote host providing the csv might be down")
def test_view_addresses_update_info(
    client: Client[TestApp],
    streets_csv: CSVFile,
    addresses_csv: CSVFile
) -> None:

    transaction.begin()
    addresses = AddressCollection(client.app.session())
    addresses.import_from_csv(streets_csv, addresses_csv)
    transaction.commit()

    page = client.get('/streets')
    assert "Zuletzt aktualisiert:" in page
    assert "failed" in page

    transaction.begin()
    AddressCollection(client.app.session()).update()
    transaction.commit()

    page = client.get('/streets')
    assert "failed" not in page

    with freeze_time(utcnow() + timedelta(days=2)):
        page = client.get('/streets')
        assert "failed" in page


def test_view_shift_schedule(client: Client[TestApp]) -> None:

    def run(content: bytes, *args: Any) -> Mock:
        filename = [
            arg.split('=')[-1] for arg in args[0] if 'sOutputFile' in arg
        ][0]
        with open(filename, 'wb') as file:
            file.write(content)
        return Mock()

    def pdf(content: str) -> bytes:
        result = BytesIO()
        pdf = Pdf(result)
        pdf.init_report()
        pdf.p(content)
        pdf.generate()
        result.seek(0)
        return result.read()

    assert client.app.filestorage is not None
    client.login_admin()

    # No file yet
    assert not client.get('/shift-schedule').pyquery(
        'img.shift-schedule'
    )
    assert not client.app.filestorage.listdir('')

    # Private file
    with freeze_time('2021-01-01'):
        page = client.get('/files')
        page.form['file'] = [Upload('test-1.pdf', pdf('Some content.'))]
        page = page.form.submit()
        url = page.pyquery('div[ic-get-from]')[0].attrib['ic-get-from']
        assert '01.01.2021 01:00' in client.get('/files')

    page = client.get(url)
    assert 'Öffentlich' in page
    assert 'Privat' not in page
    client.post(page.pyquery('a.is-published')[0].attrib['ic-post-to'])
    page = client.get(url)
    assert 'Öffentlich' not in page
    assert 'Privat' in page

    assert not client.get('/shift-schedule').pyquery(
        'img.shift-schedule'
    )
    assert not client.app.filestorage.listdir('')

    # Published file
    client.post(page.pyquery('a.is-not-published')[0].attrib['ic-post-to'])
    page = client.get(url)
    assert 'Öffentlich' in page
    assert 'Privat' not in page

    with freeze_time('2020-01-01'):
        with patch('onegov.winterthur.app.subprocess') as subprocess:
            subprocess.run = partial(run, b'ABC')
            image = client.get('/shift-schedule').pyquery(
                'img.shift-schedule'
            )[0]
            assert 'QUJD' in image.attrib['src']
            assert client.app.filestorage.listdir('') == [
                'shift-schedule-1609459200.0.png'
            ]

    # Upload a newer file
    with freeze_time('2022-01-01'):
        page = client.get('/files')
        page.form['file'] = [Upload('test-2.pdf', pdf('Some other content.'))]
        page.form.submit()
        assert '01.01.2022 01:00' in client.get('/files')

    with patch('onegov.winterthur.app.subprocess') as subprocess:
        subprocess.run = partial(run, b'XYZ')
        image = client.get('/shift-schedule').pyquery(
            'img.shift-schedule'
        )[0]
        assert 'WFla' in image.attrib['src']
        assert sorted(client.app.filestorage.listdir('')) == [
            'shift-schedule-1609459200.0.png',
            'shift-schedule-1640995200.0.png'
        ]

    # Upload a new file (but not a PDF)
    with freeze_time('2023-01-01'):
        page = client.get('/files')
        page.form['file'] = [Upload('test-1.text', b'Some Text.')]
        page = page.form.submit()
        assert '01.01.2023 01:00' in client.get('/files')

        image = client.get('/shift-schedule').pyquery(
            'img.shift-schedule'
        )[0]
        assert 'WFla' in image.attrib['src']
        assert sorted(client.app.filestorage.listdir('')) == [
            'shift-schedule-1609459200.0.png',
            'shift-schedule-1640995200.0.png'
        ]


def test_directory_entry_iframe_back_button(client: 'Client[TestApp]') -> None:
    client.login_admin()

    page = client.get('/directories').click('^Verzeichnis$')
    page.form['title'] = 'Clubs'
    page.form['structure'] = 'Name *= ___'
    page.form['content_fields'] = 'Name'
    page.form['title_format'] = '[Name]'
    clubs = page.form.submit().follow()

    page = clubs.click('Eintrag', index=0)
    page.form['name'] = 'Pilatus'
    clubs = page.form.submit().follow()

    entry = clubs.click('Pilatus')
    assert 'Zurück' in entry  # although no visible as not framed

    back_url = entry.pyquery('.framed-only a').attr('href')
    back = client.get(back_url).follow()
    assert 'Pilatus' in back
    assert back.request.path == '/directories/clubs'


def test_directory_entry_deep_link(client: Client[TestApp]) -> None:
    client.login_admin()

    page = client.get('/directories').click('^Verzeichnis$')
    page.form['title'] = 'Clubs'
    page.form['structure'] = 'Name *= ___'
    page.form['content_fields'] = 'Name'
    page.form['title_format'] = '[Name]'
    clubs = page.form.submit().follow()

    page = clubs.click('Eintrag', index=0)
    page.form['name'] = 'Pilatus'
    page.form.submit().follow()

    page = clubs.click('Eintrag', index=0)
    page.form['name'] = 'Rigi'
    page.form['access'] = 'private'
    page.form.submit().follow()

    client.logout()

    entry = client.get('/directories/clubs?redirect=pilatus').follow()
    assert entry.request.path == '/directories/clubs/pilatus'
    assert 'Pilatus' in entry
    back = client.get(entry.pyquery('.framed-only a').attr('href')).follow()
    assert back.request.path == '/directories/clubs'

    # unknown and invisible entries fall back to the directory
    for name in ('matterhorn', 'rigi', ''):
        page = client.get(f'/directories/clubs?redirect={name}')
        assert page.status_code == 200
        assert page.request.path == '/directories/clubs'
        assert 'Pilatus' in page


def test_occurrence_iframe_back_button(client: 'Client[TestApp]') -> None:
    transaction.begin()

    session = client.app.session()
    events = EventCollection(session)
    event = events.add(
        title='Test Event',
        start=utcnow(),
        end=utcnow() + timedelta(hours=1),
        timezone='Europe/Zurich',
        tags=[],
        content={'description': 'Test description'},
        meta={'submitter_email': 'test@example.org'}
    )
    event.submit()
    event.publish()

    transaction.commit()

    occurrence = client.get('/events').click('Test Event')
    assert 'Zurück' in occurrence  # although no visible as not framed

    back_url = occurrence.pyquery('.framed-only a').attr('href')
    back = client.get(back_url)
    assert 'Test Event' in back
    assert back.request.path == '/events'


def test_anthrazit_xml_export_respects_access(
    client: 'Client[TestApp]'
) -> None:
    transaction.begin()

    events = EventCollection(client.app.session())
    event = events.add(
        title='Internes Meeting',
        start=utcnow() + timedelta(days=1),
        end=utcnow() + timedelta(days=1, hours=1),
        timezone='Europe/Zurich',
        tags=[],
        content={'description': 'Geheim'},
        meta={'submitter_email': 'test@example.org'}
    )
    event.submit()
    event.publish()
    event.access = 'private'

    transaction.commit()

    # anonymous users must not get the restricted event
    assert 'Internes Meeting' not in client.get('/events/xml')

    # members must not get the restricted event either
    client.login_member()
    assert 'Internes Meeting' not in client.get('/events/xml')

    # managers still get it
    client.login_editor()
    assert 'Internes Meeting' in client.get('/events/xml')
    client.login_admin()
    assert 'Internes Meeting' in client.get('/events/xml')


def test_no_data_retention_note(client: Client[TestApp]) -> None:
    # the data-retention admin note is limited to the base org and town apps;
    # a derived app must not show it, even under the triggering conditions
    from onegov.ticket import TicketCollection, handlers
    from tests.onegov.org.common import register_echo_handler

    if 'EHO' not in handlers.registry:
        register_echo_handler(handlers)

    transaction.begin()
    ticket = TicketCollection(client.app.session()).open_ticket(
        handler_id='1', handler_code='EHO', title='Title',
        group='Group', email='test@example.org',
    )
    ticket.state = 'closed'
    transaction.commit()

    client.login_admin()
    page = client.get('/data-retention-settings')
    assert not page.pyquery('.callout-admin-notice')

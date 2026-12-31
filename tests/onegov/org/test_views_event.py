import babel.dates
import json
import os
import pytest
import transaction
import yaml
import xml.etree.ElementTree as ET

from datetime import datetime, date, timedelta

from freezegun import freeze_time

from onegov.core.orm.audit import AuditEntry
from onegov.event import EventCollection
from onegov.event.models import Event
from onegov.event.restore import EventRestore
from tempfile import TemporaryDirectory
from tests.shared.utils import create_image, create_pdf
from tests.shared.utils import get_meta
from unittest.mock import patch
from webtest.forms import Upload


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from tests.shared.client import ExtendedResponse
    from unittest.mock import MagicMock
    from .conftest import Client


def etree_to_dict(
    root: ET.Element,
    node_name: str = ''
) -> list[dict[str, str | None]]:
    return [
        {
            item.tag: item.text
            for item in node
        }
        for node in root.iter(node_name)
    ]


def events_as_json(client: Client, query: str = '') -> Any:
    return client.get(f'/events/json?{query}').json

def events_as_xml(client: Client) -> list[dict[str, str | None]]:
    response = client.get('/events/xml')
    xml_string = response.body.decode('utf-8')
    root = ET.fromstring(xml_string)
    return etree_to_dict(root, 'event')


def test_view_occurrences(client: Client) -> None:
    client.login_admin()
    settings = client.get('/event-settings')
    settings.form['event_locations'] = [
        "Gemeindesaal", "Sportanlage", "Turnhalle"
    ]
    settings.form.submit()
    client.logout()

    def events(query: str = '') -> list[str]:
        page = client.get(f'/events/?{query}')
        return [event.text for event in page.pyquery('h3 a')]

    def dates(query: str = '') -> list[date]:
        page = client.get(f'/events/?{query}')
        return [
            datetime.strptime(div.text, '%d.%m.%Y').date()
            for div in page.pyquery('.occurrence-date')
        ]

    def tags(query: str = '') -> set[str]:
        page = client.get(f'/events/?{query}')
        return {s.text.strip() for s in page.pyquery('.occurrence-tags span')}

    assert len(events()) == 10
    assert len(events('page=1')) == 2
    assert dates() == sorted(dates())

    # Test OpenGraph tags
    page = client.get('/events')
    assert get_meta(page, 'og:description') == 'Veranstaltungen'
    assert not get_meta(page, 'og:image')

    # Test tags
    query = 'tags=Party'
    assert tags(query) == {"Party"}
    assert events(query) == ["150 Jahre Govikon"]

    query = 'tags=Politics'
    assert tags(query) == {"Politik"}
    assert events(query) == ["Generalversammlung"]

    query = 'tags=Sports'
    assert tags(query) == {"Sport"}
    assert len(events(query)) == 10
    assert set(events(query)) == {"Gemeinsames Turnen", "Fussballturnier"}

    query = 'tags=Politics&tags=Party'
    assert tags(query) == {"Party", "Politik"}
    assert len(events(query)) == 2
    assert set(events(query)) == {"150 Jahre Govikon", "Generalversammlung"}

    # Test locations
    query = 'locations=Sportanlage'
    assert sorted(events(query)) == ["150 Jahre Govikon", "Fussballturnier"]

    query = 'locations=Gemeindesaal&locations=Turnhalle'
    assert set(events(query)) == {"Gemeinsames Turnen", "Generalversammlung"}

    query = 'locations=halle'
    assert events(query) == []

    # Test dates
    unique_dates = sorted(set(dates()))

    query = 'start={}'.format(unique_dates[1].isoformat())
    assert unique_dates[0] not in dates(query)

    query = 'end={}'.format(unique_dates[-2].isoformat())
    assert unique_dates[-1] not in dates(query)

    query = 'start={}&end={}'.format(unique_dates[1].isoformat(),
                                     unique_dates[-2].isoformat())
    assert unique_dates[0] not in dates(query)

    query = 'start={}&end={}'.format(unique_dates[1].isoformat(),
                                     unique_dates[-2].isoformat())
    assert unique_dates[-1] not in dates(query)

    query = 'start={}&end={}&tags=Sports'.format(
        unique_dates[1].isoformat(),
        unique_dates[-2].isoformat()
    )
    assert tags(query) == {"Sport"}
    assert min(dates(query)) == unique_dates[1]
    assert max(dates(query)) == unique_dates[-2]

    query = 'range=weekend'
    assert tags(query) == {"Party"}
    assert min(dates(query)) == unique_dates[0]
    assert max(dates(query)) == unique_dates[0]
    assert len(events(query)) == 1

    query = 'range=weekend&start={}'.format(unique_dates[-2].isoformat())
    assert len(events(query)) == 1

    # Test JSON
    assert len(events_as_json(client)) == 12
    assert len(events_as_json(client, 'max=3')) == 3
    assert len(events_as_json(client, 'cat1=Party')) == 1
    assert len(events_as_json(client, 'cat1=Party&cat2=Sportanlage')) == 1
    assert len(events_as_json(client, 'cat1=Politics')) == 1
    assert len(events_as_json(client, 'cat2=Gemeindesaal')) == 1
    assert len(events_as_json(client, 'cat2=saal')) == 0
    assert len(events_as_json(client, 'cat1=Sports')) == 10
    assert len(events_as_json(client, 'cat2=Turnhalle&cat2=Sportanlage')) == 11
    assert len(events_as_json(client, 'cat1=Politics&cat1=Party')) == 2
    assert len(events_as_json(client, 'max=1&cat1=Politics&cat1=Party')) == 1

    # Test xml
    assert len(events_as_xml(client)) == 12
    assert list(events_as_xml(client)[0].keys()) == [
        'id', 'title', 'tags', 'description', 'start', 'end', 'location',
        'price', 'organizer', 'event_url', 'organizer_email',
        'organizer_phone', 'modified'
    ]

    # Test iCal
    assert client.get('/events/').click(
        'Diese Termine exportieren').text.startswith('BEGIN:VCALENDAR')


# permission tiers: public (anonymous), personal (member), private (admin)
@pytest.mark.parametrize('access,permission,expected', [
    ('public', 'public', 12),
    ('public', 'personal', 12),
    ('public', 'private', 12),
    ('member', 'public', 0),
    ('member', 'personal', 12),
    ('member', 'private', 12),
    ('private', 'public', 0),
    ('private', 'personal', 0),
    ('private', 'private', 12),
    ('mtan', 'public', 12),
    ('mtan', 'personal', 12),
    ('mtan', 'private', 12),
])
def test_view_occurrences_access_levels(
    client: Client, access: str, permission: str, expected: int
) -> None:
    session = client.app.session()

    for event in EventCollection(session).query():
        event.access = access
    transaction.commit()

    if permission == 'personal':
        client.login_member()
    elif permission == 'private':
        client.login_admin()

    assert len(events_as_json(client)) == expected
    assert len(events_as_xml(client)) == expected


def test_view_occurrences_filters_not_crawlable(client: Client) -> None:
    """ Filters are a GET form instead of links, so crawlers can't follow
    the url explosion of all the possible filter combinations. """

    # enable keyword filters in addition to tags and ranges, and assign
    # one to an event so it renders
    client.login_admin()
    settings = client.get('/event-settings')
    settings.form['event_filter_type'] = 'tags_and_filters'
    settings.form['event_filter_definition'] = """
        Kategorie =
            [ ] Sport
    """
    settings.form['keyword_fields'].value = 'Kategorie'
    settings.form.submit()
    event = client.get('/events').click('Fussballturnier').click('Bearbeiten')
    event.form['kategorie'] = ['Sport']
    event.form.submit()
    client.logout()

    page = client.get('/events')

    # there are no filter links that could be followed
    assert not page.pyquery(
        '.filter-panel a[href*="?"], .filter-panel a[ic-get-from]')

    # the old intercooler sub-view is gone
    client.get('/events/filters', status=404)

    filter_form = page.form_within('.filter-panel')
    assert filter_form.method == 'GET'
    assert 'kategorie' in filter_form.fields  # keyword filters rendered
    filter_form['kategorie'] = ['Sport']
    filtered_page = filter_form.submit()
    assert 'kategorie=Sport' in filtered_page.request.url
    assert filtered_page.pyquery(
        '.filter-panel input[name="kategorie"][value="Sport"]:checked')

    filtered = {e.text for e in filtered_page.pyquery('h3 a')}
    unfiltered = {e.text for e in page.pyquery('h3 a')}
    assert filtered == {'Fussballturnier'}
    assert filtered < unfiltered


def test_view_occurrences_event_filter(client: Client) -> None:
    """
    This test switches the application settings event filter type between
    'tags', 'filters' and 'tags_and_filters'
    """

    def events(query: str = '') -> list[str]:
        page = client.get(f'/events/?{query}')
        return [event.text for event in page.pyquery('h3 a')]

    def dates(query: str = '') -> list[date]:
        page = client.get(f'/events/?{query}')
        return [
            datetime.strptime(div.text, '%d.%m.%Y').date()
            for div in page.pyquery('.occurrence-date')
        ]

    def set_setting_event_filter_type(
        client: Client,
        event_filter_type: str
    ) -> None:
        client.login_admin()
        settings = client.get('/event-settings')
        settings.form['event_filter_type'] = event_filter_type
        settings.form.submit()
        assert client.app.org.event_filter_type == event_filter_type
        client.logout()

    def setup_event_filter(client: Client) -> None:
        assert client.login_admin()
        assert client.app.org.event_filter_type in ['filters',
                                                    'tags_and_filters']
        page = client.get('/event-settings')
        page.form['event_filter_definition'] = """
            My Special Filter *=
                [ ] A Filter
                [ ] B Filter
        """
        page.form['keyword_fields'].value = 'My Special Filter'
        assert page.form.submit()
        client.logout()

    def set_filter_on_event(client: Client) -> None:
        # set single filter on one event
        client.login_admin()
        page = (client.get('/events').click('Fussballturnier').
                click('Bearbeiten'))
        page.form['my_special_filter'] = ['B Filter']
        page.form.submit()
        client.logout()

    assert len(events()) == 10
    assert len(events('page=1')) == 2
    assert dates() == sorted(dates())

    # default: event filter type = 'tags'
    client.app.org.event_filter_type = 'tags'
    page = client.get('/events')
    assert page.pyquery('.filter-panel input[name="tags"]')
    assert 'My Special Filter' not in page
    assert 'A Filter' not in page
    assert 'B Filter' not in page

    # default: event filter type = 'filters'
    set_setting_event_filter_type(client, 'filters')
    setup_event_filter(client)
    set_filter_on_event(client)

    page = client.get('/events')
    assert not page.pyquery('.filter-panel input[name="tags"]')
    assert 'My Special Filter' in page
    assert 'A Filter' not in page
    assert 'B Filter' in page

    # default: event filter type = 'tags_and_filters'
    set_setting_event_filter_type(client, 'tags_and_filters')
    client.app.org.event_filter_type = 'tags_and_filters'
    page = client.get('/events')
    assert page.pyquery('.filter-panel input[name="tags"]')
    assert 'My Special Filter' in page
    assert 'A Filter' not in page
    assert 'B Filter' in page


def test_view_occurrences_event_documents(client: Client) -> None:
    page = client.get('/events')
    assert "Dokumente" not in page

    with (TemporaryDirectory() as td):
        client.login_admin()
        settings = client.get('/event-settings')
        filename_1 = os.path.join(td, 'zoo-programm-saison-2024.pdf')
        create_pdf(filename_1)
        settings.form.set('event_files', [Upload(filename_1)], -1)
        settings = settings.form.submit().follow()
        assert settings.status_code == 200

        settings = client.get('/event-settings')
        assert "Verknüpfte Datei" in settings
        assert "zoo-programm-saison-2024.pdf" in settings
        client.logout()

        page = client.get('/events')
        assert "Dokumente" in page
        assert "zoo-programm-saison-2024.pdf" in page


def test_many_filters(client: Client) -> None:
    assert client.login_admin()
    page = client.get('/event-settings')
    page.form['event_filter_type'] = 'filters'
    page.form['event_filter_definition'] = """
        Weitere Filter =
            [ ] Gemeinde
            [ ] Schule
            [ ] Akrobatik
            [ ] American Football
            [ ] Angeln
            [ ] Aquacura
            [ ] Armbrustschiessen
            [ ] Badminton
            [ ] Ballett
            [ ] Baseball
            [ ] Basketball
            [ ] Bouldering
            [ ] Karate
            [ ] Ski
            [ ] Yoga
    """
    page.form['keyword_fields'].value = 'weitere_filter'
    page.form.submit()

    events = client.get('/events')
    # choices without any events are not shown
    assert not events.pyquery('.filter-panel input[name="weitere_filter"]')

    event = events.click("Generalversammlung")
    form = event.click("Bearbeiten")
    for i in range(0, 15):
        form.form.set('weitere_filter', True, index=i)
    form.form.submit()

    events = client.get('/events')
    assert len(
        events.pyquery('.filter-panel input[name="weitere_filter"]')
    ) == 15


def test_empty_event_filter_value(client: Client) -> None:
    client.login_admin()
    page = client.get('/event-settings')
    page.form['event_filter_type'] = 'tags_and_filters'
    definition = """
        Size =
            ( ) Small
            ( ) Large
    """
    page.form['event_filter_definition'] = definition
    page.form['keyword_fields'].value = 'size'
    page.form.submit()

    page = (
        client.get('/events').click('Generalversammlung').click('Bearbeiten')
    )
    assert page.form['size'].value is None
    page.form.submit()

    event = (
        client.app.session()
        .query(Event)
        .filter_by(title='Generalversammlung')
        .one()
    )
    assert event.filter_keywords_ordered() == {}


def test_view_occurrence(client: Client) -> None:
    events = client.get('/events')

    event = events.click("Generalversammlung")
    assert event.pyquery('h1.main-title').text() == "Generalversammlung"
    assert "Gemeindesaal" in event
    assert "Politik" in event
    assert "Alle Jahre wieder" in event
    assert len(
        event.pyquery('.monthly-view').attr['data-dates'].split(';')
    ) == 1
    assert len(event.pyquery('.calendar-export-list li')) == 1
    assert event.click('Diesen Termin exportieren').text.startswith(
        'BEGIN:VCALENDAR'
    )

    # Test meta tags
    assert get_meta(event, 'og:title') == 'Generalversammlung'
    assert get_meta(event, 'og:description') == 'Alle Jahre wieder.'
    assert not get_meta(event, 'og:image')

    event = events.click("Gemeinsames Turnen", index=0)
    assert event.pyquery('h1.main-title').text() == "Gemeinsames Turnen"
    assert "Turnhalle" in event
    assert "Sport" in event
    assert "fit werden" in event
    assert len(event.pyquery('.monthly-view').attr['data-dates'].split(';')) \
        == 9
    assert len(event.pyquery('.calendar-export-list li')) == 2

    assert event.click(
        'Diesen Termin exportieren'
    ).text.startswith('BEGIN:VCALENDAR')
    assert event.click(
        'Alle Termine exportieren'
    ).text.startswith('BEGIN:VCALENDAR')


def fill_event_form(
    form_page: ExtendedResponse,
    start_date: date,
    end_date: date,
    add_image: bool = False
) -> ExtendedResponse:

    form_page.form['email'] = "test@example.org"
    form_page.form['title'] = "My Ewent"
    form_page.form['description'] = "My event is an event."
    form_page.form['location'] = "Location"
    form_page.form['organizer'] = "The Organizer"
    form_page.form['organizer_email'] = "event@myevents.ch"
    form_page.form['organizer_phone'] = "076 987 65 43"
    form_page.form.set('tags', True, index=0)
    form_page.form.set('tags', True, index=1)
    form_page.form['start_date'] = start_date.isoformat()
    form_page.form['start_time'] = "18:00"
    form_page.form['end_time'] = "22:00"
    form_page.form['end_date'] = end_date.isoformat()
    if add_image:
        form_page.form['image'] = Upload('event.jpg', create_image().read())
    return form_page


@patch('onegov.websockets.integration.connect')
@patch('onegov.websockets.integration.authenticate')
@patch('onegov.websockets.integration.broadcast')
@pytest.mark.parametrize('skip', [True, False])
def test_submit_event(
    broadcast: MagicMock,
    authenticate: MagicMock,
    connect: MagicMock,
    client: Client,
    skip: bool
) -> None:

    if skip:
        admin = client.spawn()
        admin.login_admin()
        settings = admin.get('/ticket-settings')
        settings.form['tickets_skip_opening_email'] = ['EVN']
        settings.form.submit()

    form_page = client.get('/events').click("Veranstaltung erfassen")

    assert "Das Formular enthält Fehler" in form_page.form.submit()

    start_date = date.today() + timedelta(days=1)
    end_date = start_date + timedelta(days=4)

    # Fill out event
    form_page = fill_event_form(form_page, start_date, end_date)
    form_page.form['repeat'] = 'weekly'
    form_page.form.set('weekly', True, index=0)
    form_page.form.set('weekly', True, index=1)
    form_page.form.set('weekly', True, index=2)
    form_page.form.set('weekly', True, index=3)
    form_page.form.set('weekly', True, index=4)
    form_page.form.set('weekly', True, index=5)
    form_page.form.set('weekly', True, index=6)

    preview_page = form_page.form.submit().follow()
    assert "My Ewent" in preview_page
    assert "My event is an event." in preview_page
    assert "Location" in preview_page
    assert "Ausstellung" in preview_page
    assert "Bibliothek" in preview_page
    assert "The Organizer" in preview_page
    assert "event@myevents.ch" in preview_page
    assert "+41 76 987 65 43" in preview_page
    assert "{} 18:00 - 22:00".format(
        babel.dates.format_date(
            start_date, format='d. MMMM yyyy', locale='de'
        )
    ) in preview_page

    assert "Jeden Mo, Di, Mi, Do, Fr, Sa, So bis zum {}".format(
        end_date.strftime('%d.%m.%Y')
    ) in preview_page
    for days in range(5):
        assert (start_date + timedelta(days=days)).strftime('%d.%m.%Y') in \
            preview_page

    # Edit event
    form_page = preview_page.click("Bearbeiten", index=0)
    form_page.form['title'] = "My Event"

    assert form_page.form['repeat'].value == 'weekly'
    for i in range(7):
        checkbox = form_page.form.fields['weekly'][i]
        assert checkbox.checked  # type: ignore[attr-defined]

    preview_page = form_page.form.submit().follow()

    assert "My Ewent" not in preview_page
    assert "My Event" in preview_page

    # Submit event
    confirmation_page = preview_page.form.submit().follow()
    if skip:
        assert len(os.listdir(client.app.maildir)) == 0
        return

    assert "Vielen Dank für Ihre Eingabe!" in confirmation_page
    ticket_nr = confirmation_page.pyquery('.ticket-number').text()
    assert "EVN-" in ticket_nr

    assert "My Event" not in client.get('/events')

    assert len(os.listdir(client.app.maildir)) == 1
    message = client.get_email(0)
    assert message is not None
    assert message['To'] == "test@example.org"
    assert ticket_nr in message['TextBody']

    assert connect.call_count == 1
    assert authenticate.call_count == 1
    assert broadcast.call_count == 1
    assert broadcast.call_args[0][3]['event'] == 'browser-notification'
    assert broadcast.call_args[0][3]['title'] == 'Neues Ticket'
    assert broadcast.call_args[0][3]['created']

    # Make corrections, switch from weekly to dates
    form_page = confirmation_page.click("Bearbeiten Sie diese Veranstaltung.")
    form_page.form['description'] = "My event is exceptional."
    form_page.form['repeat'] = 'dates'
    next_dates = [date.today() + timedelta(days=3),
                  date.today() + timedelta(days=6)]
    form_page.form['dates'] = json.dumps(
        {
            'values': [
                {'date': d.isoformat()} for d in next_dates
            ]
        }
    )
    preview_page = form_page.form.submit().follow()
    assert "My event is exceptional." in preview_page
    assert "Alle Termine" in preview_page
    assert start_date.strftime('%d.%m.%Y') in preview_page
    for d in next_dates:
        assert d.strftime('%d.%m.%Y') in preview_page

    session = client.app.session()
    event = session.query(Event).filter_by(title="My Event").one()
    event.meta['session_ids'] = []
    session.flush()
    transaction.commit()

    form_page = confirmation_page.click("Bearbeiten Sie diese Veranstaltung.")
    form_page.form['location'] = "A special place"
    preview_page = form_page.form.submit().follow()
    assert "A special place" in preview_page

    # Accept ticket
    client.login_supporter()

    page = client.get('/')
    assert page.pyquery('.open-tickets').attr('data-count') == '1'
    assert page.pyquery('.pending-tickets').attr('data-count') == '0'
    assert page.pyquery('.closed-tickets').attr('data-count') == '0'

    ticket_page = client.get('/tickets/ALL/open').click("Annehmen").follow()
    assert ticket_nr in ticket_page
    # the (translated) handler group is shown prominently as a subtitle
    subtitle = ticket_page.pyquery('.ticket-group-subtitle').text()
    assert 'Veranstaltung' in subtitle
    assert 'Event' not in subtitle
    assert "test@example.org" in ticket_page
    assert "My Event" in ticket_page
    assert "My event is exceptional." in ticket_page
    assert "A special place" in ticket_page
    assert "The Organizer" in ticket_page
    assert "event@myevents.ch" in preview_page
    assert "+41 76 987 65 43" in preview_page
    assert "Ausstellung" in ticket_page
    assert "Bibliothek" in ticket_page
    assert "Veranstaltung bearbeitet" in ticket_page

    assert "{} 18:00 - 22:00".format(
        babel.dates.format_date(
            start_date, format='d. MMMM yyyy', locale='de'
        )
    ) in ticket_page
    for d in next_dates + [start_date]:
        assert d.strftime('%d.%m.%Y') in ticket_page

    client.logout()

    # Make some more corrections
    form_page = confirmation_page.click("Bearbeiten Sie diese Veranstaltung.")
    form_page.form['organizer'] = "A carful organizer"
    form_page.form['organizer_email'] = "info@myevents.ch"
    for d in next_dates + [start_date]:
        assert d.isoformat() in form_page
    preview_page = form_page.form.submit().follow()
    assert "My event is exceptional." in preview_page

    session = client.app.session()
    event = session.query(Event).filter_by(title="My Event").one()
    event.meta['session_ids'] = []
    session.flush()
    transaction.commit()

    form_page = confirmation_page.click("Bearbeiten Sie diese Veranstaltung.")
    form_page.form['title'] = "My special event"
    form_page.form['organizer_phone'] = "076 111 22 33"
    preview_page = form_page.form.submit().follow()
    assert "A special place" in preview_page

    # Publish event
    client.login_supporter()
    ticket_page = ticket_page.click("Veranstaltung annehmen").follow()

    assert "My special event" in client.get('/events')

    assert len(os.listdir(client.app.maildir)) == 2
    message = client.get_email(1)
    assert message['To'] == "test@example.org"
    message_body = message['TextBody']
    assert "My special event" in message_body
    assert "My event is exceptional." in message_body
    assert "A special place" in message_body
    assert "Ausstellung" in message_body
    assert "Bibliothek" in message_body
    assert "A carful organizer" in message_body
    assert "info@myevents.ch" in preview_page
    assert "+41 76 111 22 33" in preview_page
    assert "{} 18:00 - 22:00".format(
        babel.dates.format_date(
            start_date, format='d. MMMM yyyy', locale='de'
        )
    ) in ticket_page
    for d in next_dates + [start_date]:
        assert d.strftime('%d.%m.%Y') in ticket_page
    assert "Ihre Veranstaltung wurde angenommen" in message_body

    # Close ticket
    ticket_page.click("Ticket abschliessen").follow()

    assert len(os.listdir(client.app.maildir)) == 3
    message = client.get_email(2)
    assert message['To'] == "test@example.org"
    assert "Ihre Anfrage wurde abgeschlossen" in message['TextBody']

    client.logout()

    # Make sure, no more corrections can be done
    confirmation_page = client.get(confirmation_page.request.url)
    assert "Ihr Anliegen wurde abgeschlossen" in confirmation_page
    assert "Bearbeiten Sie diese Veranstaltung." not in confirmation_page
    assert client.get(
        form_page.request.url,
        expect_errors=True
    ).status_code == 403


def test_edit_event(client: Client) -> None:

    # Submit and publish an event
    form_page = client.get('/events').click("Veranstaltung erfassen")
    event_date = date.today() + timedelta(days=1)
    form_page.form['email'] = "test@example.org"
    form_page.form['title'] = "My Ewent"
    form_page.form['location'] = "Lokation"
    form_page.form['organizer'] = "Organixator"
    form_page.form['start_date'] = event_date.isoformat()
    form_page.form['start_time'] = "18:00"
    form_page.form['end_time'] = "22:00"
    form_page.form['repeat'] = 'without'
    form_page.form.submit().follow().form.submit().follow()

    client.login_editor()

    ticket_page = client.get('/tickets/ALL/open').click("Annehmen").follow()
    ticket_page = ticket_page.click("Veranstaltung annehmen").follow()

    assert "My Ewent" in client.get('/events')
    assert "Lokation" in client.get('/events')

    # Edit a submitted event
    event_page = client.get('/events').click("My Ewent")
    event_page = event_page.click("Bearbeiten")
    event_page.form['title'] = "My Event"
    event_page.form.submit().follow()

    assert "My Ewent" not in client.get('/events')
    assert "My Event" in client.get('/events')

    # Edit a submitted event via the ticket
    event_page = ticket_page.click("Veranstaltung bearbeiten")
    event_page.form['location'] = "Location"
    event_page.form.submit().follow()

    assert "Lokation" not in client.get('/events')
    assert "Location" in client.get('/events')

    # Edit a non-submitted event
    event_page = client.get('/events').click("150 Jahre Govikon")
    event_page = event_page.click("Bearbeiten")
    event_page.form['title'] = "Stadtfest"
    event_page.form.submit().follow()

    assert "150 Jahre Govikon" not in client.get('/events')
    assert "Stadtfest" in client.get('/events')


def test_edit_imported_event(client: Client) -> None:
    session = client.app.session()
    event = session.query(Event).filter_by(title="150 Jahre Govikon").one()
    event.source = 'import-1'
    transaction.commit()

    client.login_editor()

    edit_page = client.get('/events').click("150 Jahre Govikon")
    edit_page = edit_page.click("Bearbeiten")
    assert "Diese Veranstaltung wurde importiert" in edit_page
    edit_page.form['title'] = "Stadtfest"
    edit_page.form.submit().follow()
    assert "Stadtfest" in client.get('/events')

    event = session.query(Event).filter_by(title="Stadtfest").one()
    assert event.locally_modified
    url = f'/event-management/{event.name}'
    transaction.commit()

    # the event page of imported events offers editing as well
    event_page = client.get(url)
    edit_page = event_page.click("Bearbeiten")
    assert "Diese Veranstaltung wurde importiert" in edit_page


def test_delete_event(client: Client) -> None:

    # Submit and publish an event
    form_page = client.get('/events').click("Veranstaltung erfassen")
    event_date = date.today() + timedelta(days=1)
    form_page.form['email'] = "test@example.org"
    form_page.form['title'] = "My Event"
    form_page.form['organizer'] = "Organizer"
    form_page.form['location'] = "Location"
    form_page.form['start_date'] = event_date.isoformat()
    form_page.form['start_time'] = "18:00"
    form_page.form['end_time'] = "22:00"
    form_page.form['repeat'] = 'without'
    form_page.form['image'] = Upload('test.jpg', create_image().read())
    form_page.form.submit().follow().form.submit().follow()

    client.login_supporter()
    editor = client.spawn()
    editor.login_editor()

    ticket_page = client.get('/tickets/ALL/open').click("Annehmen").follow()
    ticket_page = ticket_page.click("Veranstaltung annehmen").follow()
    ticket_nr = ticket_page.pyquery('.ticket-number').text()

    assert "My Event" in editor.get('/events')

    # Try to delete a submitted event directly
    event_page = editor.get('/events').click("My Event")

    assert ("Diese Veranstaltung kann nicht gelöscht werden."
        ) in event_page.pyquery('a.delete-link')[0].values()

    # Test OpenGraph Tags
    assert get_meta(event_page, 'og:image:alt') == 'test.jpg'
    assert not get_meta(event_page, 'og:description')

    # Delete the event via the ticket
    delete_link = ticket_page.pyquery('a.delete-link').attr('ic-delete-from')
    client.delete(delete_link)

    assert len(os.listdir(client.app.maildir)) == 3
    message = client.get_email(2)
    assert message is not None
    assert message['To'] == "test@example.org"
    message_body = message['TextBody']
    assert "My Event" in message_body
    assert "Ihre Veranstaltung musste leider abgelehnt werden" in message_body
    assert ticket_nr in message_body

    assert "My Event" not in client.get('/events')

    # Delete a non-submitted event
    event_page = editor.get('/events').click("Generalversammlung")
    assert ("Möchten Sie die Veranstaltung wirklich löschen?"
        ) in event_page.pyquery('a.delete-link')[0].values()

    delete_link = event_page.pyquery('a.delete-link').attr('ic-delete-from')
    editor.delete(delete_link)

    assert "Generalversammlung" not in editor.get('/events')


def test_restore_rejected_event(client: Client) -> None:
    form_page = client.get('/events').click("Veranstaltung erfassen")
    event_date = date.today() + timedelta(days=1)
    form_page.form['email'] = "test@example.org"
    form_page.form['title'] = "My Event"
    form_page.form['organizer'] = "Organizer"
    form_page.form['location'] = "Location"
    form_page.form['start_date'] = event_date.isoformat()
    form_page.form['start_time'] = "18:00"
    form_page.form['end_time'] = "22:00"
    form_page.form['repeat'] = 'without'
    form_page.form.submit().follow().form.submit().follow()

    client.login_supporter()
    ticket_page = client.get('/tickets/ALL/open').click("Annehmen").follow()
    ticket_url = ticket_page.request.url
    assert "Veranstaltung annehmen" in ticket_page

    delete_link = ticket_page.pyquery('a.delete-link').attr('ic-delete-from')
    client.delete(delete_link)
    assert "Veranstaltung annehmen" not in client.get(ticket_url)

    session = client.app.session()
    entry = (
        session.query(AuditEntry)
        .filter_by(target_table='events', operation='delete')
        .one()
    )
    assert entry.username == 'supporter@example.org'
    assert entry.snapshot['state'] == 'submitted'
    EventRestore.prepare(session, entry.snapshot).apply(session)
    transaction.commit()

    ticket_page = client.get(ticket_url)
    ticket_page.click("Veranstaltung annehmen").follow()
    assert "My Event" in client.get('/events')


def clear_submit_accept_single_event(
    client: Client,
    custom_tags: list[str] | None = None,
) -> Any:
    session = client.app.session()
    for event in session.query(Event):
        session.delete(event)
    transaction.commit()

    # Submit and publish an event
    client.login_admin()
    page = client.get('/events').click('Veranstaltung erfassen')
    event_date = date.today() + timedelta(days=1)
    page.form['email'] = 'sinfonieorchester@govikon.org'
    page.form['title'] = 'Weihnachtssingen'
    page.form['description'] = 'Das Govikoner Sinfonieorchester lädt ein.'
    page.form['location'] = 'Konzertsaal'
    page.form['price'] = 'CHF 75.-'
    page.form['organizer'] = 'Sinfonieorchester'
    page.form['organizer_email'] = 'sinfonieorchester@govikon.org'
    page.form['organizer_phone'] = '+41 41 123 45 67'
    page.form['tags'] = custom_tags if custom_tags else ['Music', 'Tradition']
    page.form['syndicate'] = False  # requires admin
    page.form['highlight'] = True  # requires admin
    page.form['start_date'] = event_date.isoformat()
    page.form['start_time'] = '18:00'
    page.form['end_time'] = '22:00'
    page.form['repeat'] = 'without'
    page.form.submit().follow().form.submit().follow()
    client.logout()

    client.login_editor()

    page = client.get('/tickets/ALL/open').click('Annehmen').follow()
    page.click('Veranstaltung annehmen').follow()

    client.logout()


def test_import_export_events(client: Client) -> None:
    session = client.app.session()

    clear_submit_accept_single_event(client)

    assert 'Weihnachtssingen' in client.get('/events')
    assert 'Music' in client.get('/events')
    assert 'Tradition' in client.get('/events')

    client.login_editor()

    # settings are admin-only, the rest of the edit bar is not
    events_page = client.get('/events')
    assert not events_page.pyquery('.edit-bar a.edit-link')
    assert events_page.pyquery('.edit-bar a.export-link')
    assert client.get(
        '/event-settings', expect_errors=True).status_code == 403

    # Export
    page = client.get('/events').click('Export')
    page.form['file_format'] = 'xlsx'
    page = page.form.submit()

    file = Upload(
        'file',
        page.body,
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

    # Import (Dry run)
    page = client.get('/events').click('Import')
    page.form['dry_run'] = True
    page.form['file'] = file
    page = page.form.submit()
    assert "1 Veranstaltungen werden importiert" in page
    assert session.query(Event).count() == 1

    # Import
    page = client.get('/events').click('Import')
    page.form['file'] = file
    page = page.form.submit().follow()
    assert "1 Veranstaltungen importiert" in page
    assert session.query(Event).count() == 2

    # Re-Import with clear
    page = client.get('/events').click("Import")
    page.form['file'] = file
    page.form['clear'] = True
    page = page.form.submit().follow()
    assert "1 Veranstaltungen importiert" in page
    assert session.query(Event).count() == 2

    events = session.query(Event).all()
    assert events[0].title == events[1].title
    assert events[0].description == events[1].description
    assert events[0].location == events[1].location
    assert events[0].price == events[1].price
    assert events[0].organizer == events[1].organizer
    assert events[0].organizer_email == events[1].organizer_email
    assert events[0].organizer_phone == events[1].organizer_phone
    assert events[0].tags == events[1].tags
    assert events[0].start == events[1].start
    assert events[0].end == events[1].end
    assert events[0].timezone == events[1].timezone
    assert {event.meta['submitter_email'] for event in events} == {
        'sinfonieorchester@govikon.org', 'editor@example.org'
    }


def test_import_export_events_with_custom_tags(client: Client) -> None:
    session = client.app.session()

    fs = client.app.filestorage
    custom_tags = ['Singing', 'Christmas']
    assert fs is not None
    with fs.open('eventsettings.yml', 'w') as f:
        yaml.dump({'event_tags': custom_tags}, f)

    clear_submit_accept_single_event(client, custom_tags)

    client.login_editor()

    assert "Weihnachtssingen" in client.get('/events')
    assert "Singing" in client.get('/events')
    assert "Christmas" in client.get('/events')

    # Export
    page = client.get('/events').click("Export")
    page.form['file_format'] = 'xlsx'
    page = page.form.submit()

    file = Upload(
        'file',
        page.body,
        'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

    # Import (Dry run)
    page = client.get('/events').click("Import")
    page.form['dry_run'] = True
    page.form['file'] = file
    page = page.form.submit()
    assert "1 Veranstaltungen werden importiert" in page
    assert session.query(Event).count() == 1

    # Import
    page = client.get('/events').click("Import")
    page.form['file'] = file
    page = page.form.submit().follow()
    assert "1 Veranstaltungen importiert" in page
    assert session.query(Event).count() == 2

    # Re-Import with clear
    page = client.get('/events').click("Import")
    page.form['file'] = file
    page.form['clear'] = True
    page = page.form.submit().follow()
    assert "1 Veranstaltungen importiert" in page
    assert session.query(Event).count() == 2

    events = session.query(Event).all()
    assert events[0].title == events[1].title
    assert events[0].description == events[1].description
    assert events[0].location == events[1].location
    assert events[0].price == events[1].price
    assert events[0].organizer == events[1].organizer
    assert events[0].organizer_email == events[1].organizer_email
    assert events[0].organizer_phone == events[1].organizer_phone
    assert events[0].tags == events[1].tags
    assert events[0].start == events[1].start
    assert events[0].end == events[1].end
    assert events[0].timezone == events[1].timezone
    assert {event.meta['submitter_email'] for event in events} == {
        'sinfonieorchester@govikon.org', 'editor@example.org'
    }


def test_export_events_json_xml_csv(client: Client) -> None:

    def verify_event_fields(event_fields: dict[str, str | None]) -> None:
        assert event_fields['Titel'] == 'Weihnachtssingen'
        assert (event_fields['Beschreibung'] ==
                'Das Govikoner Sinfonieorchester lädt ein.')
        assert event_fields['Veranstaltungsort'] == 'Konzertsaal'
        assert event_fields['Preis'] == 'CHF 75.-'
        assert event_fields['Organisator'] == 'Sinfonieorchester'

        if 'Organisator_E-Mail_Adresse' in event_fields:
            assert (event_fields['Organisator_E-Mail_Adresse'] ==
                    'sinfonieorchester@govikon.org')
        else:
            assert (event_fields['Organisator E-Mail Adresse'] ==
                    'sinfonieorchester@govikon.org')

        if 'Organisator_Telefonnummer' in event_fields:
            assert (event_fields['Organisator_Telefonnummer'] ==
                    '+41 41 123 45 67')
        else:
            assert (event_fields['Organisator Telefonnummer'] ==
                    '+41 41 123 45 67')

        assert event_fields['Schlagworte'] == 'Musik, Brauchtum'

        if 'Extern_publizieren' in event_fields:
            assert event_fields['Extern_publizieren'] in (
                False,
                'False',
                'false',
            )
        else:
            assert event_fields['Extern publizieren'] in (
                False,
                'False',
                'false',
            )

        assert event_fields['Highlight'] in (True, 'True', 'true')
        assert event_fields['Erstellt'] == '2026-03-23 09:00'
        assert event_fields['Von'] == '24.03.2026 18:00'
        assert event_fields['Bis'] == '24.03.2026 22:00'

    with freeze_time('2026-03-23T08:00:00', tick=True):
        clear_submit_accept_single_event(client)

        client.login_editor()
        page = client.get('/events/export')
        page.form['file_format'] = 'json'
        page = page.form.submit()
        assert page.status_code == 200

        data = json.loads(page.body)
        assert len(data) == 1
        event = data[0]
        verify_event_fields(event)

        page = client.get('/events/export')
        page.form['file_format'] = 'xml'
        page = page.form.submit()
        assert page.status_code == 200

        root = ET.fromstring(page.body)
        items = root.findall('item')
        assert len(items) == 1
        item = items[0]
        event_fields = {child.tag: child.text for child in item}
        verify_event_fields(event_fields)

        page = client.get('/events/export')
        page.form['file_format'] = 'csv'
        page = page.form.submit()
        assert page.status_code == 200

        import csv
        from io import StringIO
        rows = list(csv.DictReader(StringIO(page.text)))
        assert len(rows) == 1
        verify_event_fields(rows[0])


def events_export_count(client: Client, file_format: str) -> int:
    from io import BytesIO, StringIO
    page = client.get('/events/export')
    page.form['file_format'] = file_format
    page = page.form.submit()
    assert page.status_code == 200

    if file_format == 'json':
        return len(json.loads(page.body))
    if file_format == 'xml':
        return len(ET.fromstring(page.body).findall('item'))
    if file_format == 'csv':
        import csv
        return len(list(csv.DictReader(StringIO(page.text))))
    if file_format == 'xlsx':
        from openpyxl import load_workbook
        sheet = load_workbook(BytesIO(page.body)).active
        assert sheet is not None
        return max(sheet.max_row - 1, 0)  # minus the header row
    raise AssertionError(file_format)


# permission tiers: public (anonymous), personal (member), private (admin)
@pytest.mark.parametrize('access,permission,expected', [
    ('public', 'public', 12),
    ('public', 'personal', 12),
    ('public', 'private', 12),
    ('member', 'public', 0),
    ('member', 'personal', 12),
    ('member', 'private', 12),
    ('private', 'public', 0),
    ('private', 'personal', 0),
    ('private', 'private', 12),
])
def test_export_events_access_levels(
    client: Client, access: str, permission: str, expected: int
) -> None:
    session = client.app.session()

    for event in EventCollection(session).query():
        event.access = access
    transaction.commit()

    if permission == 'personal':
        client.login_member()
    elif permission == 'private':
        client.login_admin()

    for file_format in ('json', 'xml', 'xlsx', 'csv'):
        count = events_export_count(client, file_format)
        assert count == expected, file_format


# permission tiers: public (anonymous), personal (member), private (admin)
# ical emits only future occurrences, so the baseline is 4 (not 12)
@pytest.mark.parametrize('access,permission,expected', [
    ('public', 'public', 4),
    ('public', 'personal', 4),
    ('public', 'private', 4),
    ('member', 'public', 0),
    ('member', 'personal', 4),
    ('member', 'private', 4),
    ('private', 'public', 0),
    ('private', 'personal', 0),
    ('private', 'private', 4),
])
def test_view_occurrences_ical_access_levels(
    client: Client, access: str, permission: str, expected: int
) -> None:
    session = client.app.session()

    for event in EventCollection(session).query():
        event.access = access
    transaction.commit()

    if permission == 'personal':
        client.login_member()
    elif permission == 'private':
        client.login_admin()

    body = client.get('/events/ical').body.decode()
    assert body.count('BEGIN:VEVENT') == expected


def get_event_filter_definition(client: Client) -> str:
    if parsed := client.app.org.event_filter_parsed_definition:
        return parsed.formcode
    return ''


def test_event_filter_settings_stale_data(client: Client) -> None:
    client.login_admin()

    # the edit bar link returns here after saving
    events = client.get('/events')
    settings_link = events.pyquery('.edit-bar a.settings-link').attr('href')
    assert settings_link is not None
    assert 'return-to=' in settings_link

    settings = client.get(settings_link)
    settings.form['event_filter_type'] = 'filters'
    saved = settings.form.submit()
    assert saved.headers['Location'].endswith('/events')

    # Set up a filter with two choices
    page = client.get('/event-settings')
    assert 'force_remove' not in page.form.fields  # not shown on initial load
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice A
            [ ] Choice B
    """
    page.form['keyword_fields'].value = 'my_filter'
    page.form.submit()

    # Apply Choice A to an event
    page = (
        client.get('/events').click('Generalversammlung').click('Bearbeiten')
    )
    page.form['my_filter'] = ['Choice A']
    page.form.submit()

    # Removing Choice A (in use) is blocked — force_remove checkbox appears
    page = client.get('/event-settings')
    assert 'force_remove' not in page.form.fields
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice B
    """
    page.form['keyword_fields'].value = 'my_filter'
    response = page.form.submit()
    assert (
        'Die Filterauswahl "Choice A" ist noch bei 1 Veranstaltung(en) gesetzt'
        in response
    )
    assert 'force_remove' in response.form.fields
    assert client.app.org.event_filter_parsed_definition is not None
    assert 'Choice A' in get_event_filter_definition(client)

    # Checking force_remove cleans up the filter from events and saves
    response.form['force_remove'] = True
    response.form.submit().follow()
    assert 'Choice A' not in get_event_filter_definition(client)
    page = (
        client.get('/events').click('Generalversammlung').click('Bearbeiten')
    )
    assert not page.form['my_filter'].value

    # Re-setup: re-add Choice A, re-apply to event
    page = client.get('/event-settings')
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice A
            [ ] Choice B
    """
    page.form['keyword_fields'].value = 'my_filter'
    page.form.submit()

    page = (
        client.get('/events').click('Generalversammlung').click('Bearbeiten')
    )
    assert 'force_remove' not in page.form.fields
    page.form['my_filter'] = ['Choice A']
    page.form.submit()

    # Block again — manually clearing the event also allows removing the choice
    page = client.get('/event-settings')
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice B
    """
    page.form['keyword_fields'].value = 'my_filter'
    response = page.form.submit()
    assert 'force_remove' in response.form.fields

    page = (
        client.get('/events').click('Generalversammlung').click('Bearbeiten')
    )
    page.form['my_filter'] = []
    page.form.submit()

    page = client.get('/event-settings')
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice B
    """
    page.form['keyword_fields'].value = 'my_filter'
    page.form.submit().follow()
    assert 'Choice A' not in get_event_filter_definition(client)

    # Removing an unused choice (Choice B) is allowed without blocking
    page = client.get('/event-settings')
    assert 'force_remove' not in page.form.fields
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice A
    """
    page.form['keyword_fields'].value = 'my_filter'
    page.form.submit().follow()
    assert 'Choice B' not in get_event_filter_definition(client)

    # Re-apply a filter to test keyword-level blocking
    page = (
        client.get('/events').click('Generalversammlung').click('Bearbeiten')
    )
    page.form['my_filter'] = ['Choice A']
    page.form.submit()

    # Deselecting the whole keyword while events use it is blocked,
    # checkbox appears
    page = client.get('/event-settings')
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice A
    """
    page.form['keyword_fields'].value = ''
    response = page.form.submit()
    assert (
        'Der Filter "my_filter" ist noch bei 1 Veranstaltung(en) gesetzt'
        in response
    )
    assert 'force_remove' in response.form.fields
    assert client.app.org.event_filter_configuration.get('keywords')

    # force_remove also cleans up keyword-level filters from events
    response.form['force_remove'] = True
    response.form.submit().follow()
    assert not client.app.org.event_filter_configuration.get('keywords')

    # Re-setup: re-enable keyword and re-apply filter to event
    page = client.get('/event-settings')
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice A
    """
    page.form['keyword_fields'].value = 'my_filter'
    page.form.submit()

    page = (
        client.get('/events').click('Generalversammlung').click('Bearbeiten')
    )
    page.form['my_filter'] = ['Choice A']
    page.form.submit()

    page = client.get('/event-settings')
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice A
    """
    page.form['keyword_fields'].value = ''
    response = page.form.submit()
    assert 'force_remove' in response.form.fields

    # Manually clearing the filter from the event also allows deselecting
    page = (
        client.get('/events').click('Generalversammlung').click('Bearbeiten')
    )
    page.form['my_filter'] = []
    page.form.submit()

    page = client.get('/event-settings')
    page.form['event_filter_definition'] = """
        My Filter =
            [ ] Choice A
    """
    page.form['keyword_fields'].value = ''
    page.form.submit().follow()
    assert not client.app.org.event_filter_configuration.get('keywords')


def test_event_form_with_custom_lead(client: Client) -> None:
    fs = client.app.filestorage
    assert fs is not None
    data = {
        'event_form_lead': 'A completely different lead text'
    }
    with fs.open('eventsettings.yml', 'w') as f:
        yaml.dump(data, f)

    page = client.get('/events').click("Veranstaltung erfassen")
    assert 'A completely different lead text' in page


def test_event_settings_return_to(client: Client) -> None:
    client.login_admin()

    # opening the event settings from the events overview remembers the origin,
    # so both the cancel link and a successful save return to the overview
    events = client.get('/events')
    settings = events.click('Einstellungen', href='event-settings')

    cancel_href = settings.pyquery('a.cancel-link').attr('href')
    assert cancel_href is not None and cancel_href.endswith('/events')
    location = settings.form.submit().location
    assert location is not None and location.endswith('/events')

    # opening it directly (no origin) falls back to the settings index
    settings = client.get('/event-settings')
    cancel_href = settings.pyquery('a.cancel-link').attr('href')
    assert cancel_href is not None and cancel_href.endswith('/settings')
    location = settings.form.submit().location
    assert location is not None and location.endswith('/settings')


def test_event_edit_cancel_returns_to_origin(client: Client) -> None:
    client.login_admin()

    # the occurrence page links to the edit view with a return-to parameter,
    # so cancelling the edit returns to that occurrence
    occurrence = client.get('/events').click('Generalversammlung')
    origin = occurrence.request.url

    edit = occurrence.click('Bearbeiten')
    cancel_href = edit.pyquery('a.cancel-link').attr('href')
    assert cancel_href == origin


def test_view_occurrences_filters_no_links(client: Client) -> None:
    page = client.get('/events')
    assert page.pyquery('.filter-panel form[method="GET"]')
    # the only links are the accordion toggles
    links = page.pyquery('.filter-panel a')
    assert links
    assert all(link.attrib['href'].startswith('#') for link in links)

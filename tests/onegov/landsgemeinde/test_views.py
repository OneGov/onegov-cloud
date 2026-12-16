from dateutil import parser
from freezegun import freeze_time
from lxml import etree
from onegov.landsgemeinde.models import Assembly
from transaction import begin
from transaction import commit


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .conftest import TestApp
    from tests.onegov.town6.conftest import Client


def test_views(client_with_fts: Client[TestApp]) -> None:
    last_modified = []

    def assert_last_modified() -> None:
        response = client_with_fts.head('/assembly/2023-05-07/ticker')
        last_modified.append(parser.parse(response.headers['Last-Modified']))
        assert sorted(last_modified) == last_modified
        assert len(set(last_modified)) == len(last_modified)

    client_with_fts.login_admin()

    page = client_with_fts.get('/').click('Archiv')
    assert 'Noch keine Landsgemeinden erfasst.' in page
    assert 'Zum Liveticker' not in page

    # add assembly
    with freeze_time('2023-05-07 9:30'):
        page = page.click('Landsgemeinde', index=1)
        page.form['date'] = '2023-05-07'
        page.form['state'] = 'ongoing'
        page.form['overview'] = '<p>Lorem ipsum</p>'
        page.form['video_url'] = 'https://www.youtube.com/embed/1234'
        page.form['start_time'] = '09:30:12 AM'
        page = page.form.submit().follow()
    assert 'Landsgemeinde vom 07. Mai 2023' in page
    assert 'Zum Liveticker' in page
    assert 'https://www.youtube.com/embed/1234' in page
    assert_last_modified()

    page = client_with_fts.get('/').follow()
    assert 'Landsgemeinde vom 07. Mai 2023' in page
    assert 'Zum Liveticker' not in page

    page = client_with_fts.get('/assemblies')
    assert 'Landsgemeinde vom 07. Mai 2023' in page
    page = page.click('Landsgemeinde vom 07. Mai 2023')

    # edit assembly
    with freeze_time('2023-05-07 9:31'):
        page = page.click('Bearbeiten')
        page.form['overview'] = '<p>Lorem ipsum dolor sit amet</p>'
        page = page.form.submit().follow()
    assert '<p>Lorem ipsum dolor sit amet</p>' in page
    assert_last_modified()

    # add agenda item
    with freeze_time('2023-05-07 9:32'):
        page = page.click('Traktandum')
        page.form['number'] = 5
        page.form['state'] = 'completed'
        page.form['title'] = 'A. consectetur adipiscing\nB. tempor incididunt'
        page.form['overview'] = '<p>Dolore magnolia aliqua.</p>'
        page.form['text'] = '<p>Ad minim veniam.</p>'
        page.form['resolution'] = '<p>Nostrud exercitation.</p>'
        page = page.form.submit().follow()
    assert 'Traktandum 5<br>' in page
    assert (
        '<span class="agenda-item-title">A. consectetur adipiscing<br>'
        'B. tempor incididunt</span>'
    ) in page
    assert 'A. consectetur adipiscing\nB. tempor incididunt' in page
    assert '<p>Dolore magnolia aliqua.</p>' in page
    assert '<p>Ad minim veniam.</p>' in page
    assert '<p>Nostrud exercitation.</p>' in page
    assert_last_modified()

    # edit agenda item
    with freeze_time('2023-05-07 9:33'):
        page = page.click('Bearbeiten')
        page.form['number'] = 6
        page.form['start_time'] = '10:42:13 AM'
        page = page.form.submit().follow()
    assert 'A. consectetur adipiscing\nB. tempor incididunt' in page
    assert 'https://www.youtube.com/embed/1234?start=4321' in page
    assert_last_modified()

    # edit start time of assembly
    page = page.click('Landsgemeinde vom 07. Mai 2023')
    page = page.click('Bearbeiten')
    page.form['start_time'] = '09:30:14 AM'
    page = page.form.submit().follow()
    page = page.click('A. consectetur adipiscing')
    assert 'https://www.youtube.com/embed/1234?start=4319' in page

    # add custom timestamp
    page = page.click('Bearbeiten')
    page.form['number'] = 6
    page.form['video_timestamp'] = '1h2m3s'
    page = page.form.submit().follow()
    assert 'A. consectetur adipiscing\nB. tempor incididunt' in page
    assert 'https://www.youtube.com/embed/1234?start=3723' in page

    # add votum
    with freeze_time('2023-05-07 9:34'):
        page = page.click('Wortmeldung')
        page.form['number'] = 7
        page.form['state'] = 'completed'
        page.form['person_name'] = 'Quimby'
        page.form['person_function'] = 'Mayor'
        page.form['text'] = '<p>Ullamco laboris.</p>'
        page.form['motion'] = '<p>Nisi ut aliquip.</p>'
        page.form['statement_of_reasons'] = '<p>Ex ea commodo consequat.</p>'
        page.form['video_timestamp'] = '2m3s'
        page = page.form.submit().follow()
    assert 'Quimby' in page
    assert 'Mayor' in page
    assert '<p>Ullamco laboris.</p>' in page
    assert '<p>Nisi ut aliquip.</p>' in page
    assert '<p>Ex ea commodo consequat.</p>' in page
    assert '2m3s' in page
    assert 'data-timestamp="123"' in page
    assert_last_modified()

    # edit votum
    with freeze_time('2023-05-07 9:35'):
        page = page.click('Bearbeiten', href='votum')
        page.form['person_name'] = 'Joe Quimby'
        page.form['video_timestamp'] = '1h2m5s'
        page = page.form.submit().follow()
    assert 'Joe Quimby' in page
    assert '1h2m5s' in page
    assert 'data-timestamp="3725"' in page
    assert_last_modified()

    # open data
    assert client_with_fts.get('/assembly/2023-05-07/json').json
    assert client_with_fts.get('/catalog.rdf', status=501)
    setting = client_with_fts.get('/open-data-settings')
    setting.form['ogd_publisher_mail'] = 'staatskanzlei@govikon.ch'
    setting.form['ogd_publisher_id'] = 'staatskanzlei-govikon'
    setting.form['ogd_publisher_name'] = 'Staatskanzlei Govikon'
    setting.form.submit()
    assert len(etree.XML(client_with_fts.get('/catalog.rdf').body)) == 1

    # search
    client = client_with_fts.spawn()
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=ipsum')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=adipiscing')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=dolore')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=magnoli')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=veniam')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=nostrud')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=quimby')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=mayor')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=ullamco')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=aliquip')
    assert 'Landsgemeinde vom 07. Mai' in client.get('/search?q=consequat')
    assert 'Landsgemeinde vom 07. Mai' in client.get(
        '/search?q=ipsum&start=2023-05-07&end=2023-05-07')
    assert 'Landsgemeinde vom 07. Mai' not in client.get(
        '/search?q=ipsum&start=2023-05-08&end=2023-05-08')

    # states view
    page = client_with_fts.get('/assembly/2023-05-07/states')
    assert 'abgeschlossen' in page
    assert 'geplant' not in page

    # cycle votum: completed → draft (no cascade to parent states)
    state_url = page.pyquery('.votum a[ic-post-to]').attr['ic-post-to']
    client_with_fts.post(state_url)
    page = client_with_fts.get('/assembly/2023-05-07/states')
    assert 'Entwurf' in page
    assert 'abgeschlossen' in page  # agenda item + assembly stay completed

    # cycle agenda item: completed → draft (no cascade to assembly)
    ai_url = page.pyquery('.agenda-item a[ic-post-to]').attr['ic-post-to']
    client_with_fts.post(ai_url)
    page = client_with_fts.get('/assembly/2023-05-07/states')
    assert 'Entwurf' in page  # agenda item and votum are draft
    assert 'abgeschlossen' in page  # assembly stays completed

    # cycle agenda item: draft → scheduled
    ai_url = page.pyquery('.agenda-item a[ic-post-to]').attr['ic-post-to']
    client_with_fts.post(ai_url)
    page = client_with_fts.get('/assembly/2023-05-07/states')
    assert 'geplant' in page  # agenda item is scheduled
    assert 'Entwurf' in page  # votum still draft
    assert 'abgeschlossen' in page  # assembly still completed

    # cycle assembly: completed → draft
    assembly_url = page.pyquery('.assembly a[ic-post-to]').attr['ic-post-to']
    client_with_fts.post(assembly_url)
    page = client_with_fts.get('/assembly/2023-05-07/states')
    assert 'Entwurf' in page  # assembly cascades draft to children
    assert 'abgeschlossen' not in page
    assert 'laufend' not in page

    # delete votum
    with freeze_time('2023-05-07 9:36'):
        page = client_with_fts.get('/traktandum/2023-05-07/6')
        page.click('Löschen', href='votum')
        page = page.click('A. consectetur adipiscing', index=0)
    assert '<p>Dolore magnolia aliqua.</p>' in page
    assert 'Joe Quimby' not in page
    assert_last_modified()

    # delete agenda item
    with freeze_time('2023-05-07 9:37'):
        page.click('Löschen')
        page = page.click('Landsgemeinde', index=2)
    assert '<p>Lorem ipsum dolor sit amet</p>' in page
    assert 'A. consectetur adipiscing' not in page
    assert_last_modified()

    # delete landsgemeinde
    with freeze_time('2023-05-07 9:38'):
        page.click('Löschen')
        page = page.click('Archiv', index=0)
    assert 'Noch keine Landsgemeinden erfasst.' in page


def test_view_add_draft_votum_no_state_cascade(
    client: Client[TestApp]
) -> None:
    # Regression test for OGC-3061: adding a votum with the default state
    # 'draft' must not cascade the draft state to the agenda item or assembly.
    client.login_admin()

    page = client.get('/').click('Archiv')
    page = page.click('Landsgemeinde', index=1)
    page.form['date'] = '2023-05-07'
    page.form['state'] = 'scheduled'
    page.form['overview'] = '<p>Overview</p>'
    page = page.form.submit().follow()

    page = page.click('Traktandum')
    page.form['number'] = 1
    page.form['state'] = 'scheduled'
    page.form['title'] = 'Traktandum 1'
    page = page.form.submit().follow()

    page = page.click('Wortmeldung')
    assert page.form['state'].value == 'draft'
    page.form['person_name'] = 'Test Person'
    page = page.form.submit().follow()

    states = client.get('/assembly/2023-05-07/states')
    assert 'Entwurf' in states.pyquery('.votum').text()
    assert 'geplant' in states.pyquery('.assembly').text()
    assert 'Entwurf' not in states.pyquery('.assembly').text()
    assert 'geplant' in states.pyquery('.agenda-item').text()
    assert 'Entwurf' not in states.pyquery('.agenda-item').text()


def test_view_pages_cache(client: Client[TestApp]) -> None:
    # make sure codes != 200 are not cached
    anonymous = client.spawn()
    anonymous.get('/assembly/2023-05-07/ticker', status=404)
    assert len(client.app.pages_cache.keys()) == 0

    # add assembly
    client.login_admin()
    page = client.get('/').click('Archiv')
    page = page.click('Landsgemeinde', index=1)
    page.form['date'] = '2023-05-07'
    page.form['state'] = 'completed'
    page.form['overview'] = 'Lorem'
    page = page.form.submit()

    # make sure set-cookies are not cached
    anonymous = anonymous.spawn()
    response = anonymous.get('/assembly/2023-05-07/ticker')
    assert 'Set-Cookie' in response.headers  # session_id
    assert len(client.app.pages_cache.keys()) == 0

    # make sure HEAD request are cached without qs
    anonymous.head('/assembly/2023-05-07/ticker')
    assert len(client.app.pages_cache.keys()) == 1

    anonymous.head('/assembly/2023-05-07/ticker?now')
    assert len(client.app.pages_cache.keys()) == 1

    # Create cache entries
    assert 'Lorem' in anonymous.get('/assembly/2023-05-07/ticker')
    assert len(client.app.pages_cache.keys()) == 2

    anonymous.get('/assembly/2023-05-07/ticker?now')
    assert len(client.app.pages_cache.keys()) == 3

    # Modify without invalidating the cache
    begin()
    client.app.session().query(Assembly).one().overview = 'Ipsum'
    commit()

    assert 'Ipsum' not in anonymous.get('/assembly/2023-05-07/ticker')
    assert 'Ipsum' in client.get('/assembly/2023-05-07/ticker')

    # Modify with invalidating the cache
    edit = client.get('/assembly/2023-05-07/edit')
    edit.form['overview'] = 'Adipiscing'
    edit.form.submit()

    assert 'Adipiscing' in anonymous.get('/assembly/2023-05-07/ticker')
    assert 'Adipiscing' in client.get('/assembly/2023-05-07/ticker')


def test_view_suggestions(client: Client[TestApp]) -> None:

    client.login_admin()

    page = client.get('/').click('Personen')
    page = page.click('Person', index=1)
    page.form['first_name'] = 'Hans'
    page.form['last_name'] = 'Müller'
    page.form['function'] = 'Landrat'
    page.form['profession'] = 'Landwirt'
    page.form['location_code_city'] = 'Oberurnen'
    page.form['parliamentary_group'] = 'SVP'
    page.form['political_party'] = 'jSVP'
    page = page.form.submit().follow()
    assert 'Eine neue Person wurde hinzugefügt' in page

    assert client.get('/suggestion/person/name').json == []
    assert client.get('/suggestion/person/name?term').json == []
    assert client.get('/suggestion/person/name?term=h').json == ['Hans Müller']

    assert client.get('/suggestion/person/function').json == []
    assert client.get('/suggestion/person/function?term').json == []
    assert client.get('/suggestion/person/function?term=l').json == [
        'Landrat', 'Landwirt'
    ]

    assert client.get('/suggestion/person/place').json == []
    assert client.get('/suggestion/person/place?term').json == []
    assert client.get('/suggestion/person/place?term=r').json == ['Oberurnen']

    assert client.get('/suggestion/person/political-affiliation').json == []
    assert client.get(
        '/suggestion/person/political-affiliation?term'
    ).json == []
    assert client.get(
        '/suggestion/person/political-affiliation?term=s'
    ).json == ['SVP', 'jSVP']


def test_views_assembly_ticker_sorted_vota(client: Client[TestApp]) -> None:
    client.login_admin()

    # add assembly
    page = client.get('/').click('Archiv')
    page = page.click('Landsgemeinde', index=1)
    page.form['date'] = '2026-05-03'
    page.form['state'] = 'ongoing'
    page.form['overview'] = '<p>Overview</p>'
    page = page.form.submit().follow()

    # add agenda item 1 with two vota
    page = page.click('Traktandum')
    page.form['number'] = 1
    page.form['state'] = 'completed'
    page.form['title'] = 'Item 1'
    page = page.form.submit().follow()

    page = page.click('Wortmeldung')
    page.form['number'] = 1
    page.form['state'] = 'completed'
    page.form['person_name'] = 'Alice'
    page = page.form.submit().follow()

    page = page.click('Wortmeldung')
    page.form['number'] = 2
    page.form['state'] = 'completed'
    page.form['person_name'] = 'Bob'
    page.form.submit()

    # add agenda item 2 with two vota
    page = client.get('/assembly/2026-05-03').click('Traktandum')
    page.form['number'] = 2
    page.form['state'] = 'completed'
    page.form['title'] = 'Item 2'
    page = page.form.submit().follow()

    page = page.click('Wortmeldung')
    page.form['number'] = 2
    page.form['state'] = 'completed'
    page.form['person_name'] = 'Dave'
    page = page.form.submit().follow()

    page = page.click('Wortmeldung')
    page.form['number'] = 1
    page.form['state'] = 'completed'
    page.form['person_name'] = 'Charlie'
    page.form.submit()

    # ticker renders vota in reverse number order
    ticker = client.get('/assembly/2026-05-03/ticker')
    text = ticker.text

    # within item 1: Bob (votum 2) before Alice (votum 1)
    assert text.index('Bob') < text.index('Alice')
    # within item 2: Dave (votum 2) before Charlie (votum 1)
    assert text.index('Dave') < text.index('Charlie')


def test_votum_edit_cancel_returns_to_origin(
    client: Client[TestApp], assembly: Assembly
) -> None:
    session = client.app.session()
    session.add(assembly)
    commit()

    client.login_admin()

    # the states page links to the votum edit with a return-to back to itself,
    # so cancelling the edit returns to the states page (not history.back)
    states = client.get('/assembly/2023-05-07/states')
    origin = states.request.url

    votum_edit = states.pyquery('li.votum a[href]')[0].attrib['href']
    edit = client.get(votum_edit)
    assert edit.pyquery('a.cancel-link').attr('href') == origin


def test_agenda_item_edit_cancel_returns_to_origin(
    client: Client[TestApp], assembly: Assembly
) -> None:
    session = client.app.session()
    session.add(assembly)
    commit()

    client.login_admin()

    states = client.get('/assembly/2023-05-07/states')
    origin = states.request.url

    agenda_edit = states.pyquery('li.agenda-item a[href]')[0].attrib['href']
    edit = client.get(agenda_edit)
    assert edit.pyquery('a.cancel-link').attr('href') == origin


def test_no_data_retention_note(client: Client[TestApp]) -> None:
    # the data-retention admin note is limited to the base org and town apps;
    # a derived app must not show it, even under the triggering conditions
    from onegov.ticket import TicketCollection, handlers
    from tests.onegov.org.common import register_echo_handler
    import transaction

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

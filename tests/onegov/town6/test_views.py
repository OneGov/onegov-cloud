import onegov.org

from tests.shared import utils

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .conftest import Client
    from tests.shared.client import ExtendedResponse


def test_view_permissions() -> None:
    utils.assert_explicit_permissions(onegov.org, onegov.org.OrgApp)


def test_notfound(client: Client) -> None:
    notfound_page = client.get('/foobar', expect_errors=True)
    assert "Seite nicht gefunden" in notfound_page
    assert notfound_page.status_code == 404


def test_links(client: Client) -> None:
    root_url = client.get('/').pyquery('.side-navigation a').attr('href')
    client.login_admin()
    root_page = client.get(root_url)

    new_link = root_page.click("Verknüpfung")
    assert "Neue Verknüpfung" in new_link

    new_link.form['title'] = 'Google'
    new_link.form['url'] = 'https://www.google.ch'
    link = new_link.form.submit().follow()

    assert "Sie wurden nicht automatisch weitergeleitet" in link
    assert 'https://www.google.ch' in link

    edit_page = link.click('Bearbeiten')
    assert edit_page.pyquery('.delete-link').text() == 'Löschen'

    client.get('/auth/logout')

    root_page = client.get(root_url)
    assert "Google" in root_page
    google = root_page.click("Google", index=0)

    assert google.status_code == 302
    assert google.location == 'https://www.google.ch'


def test_clipboard(client: Client) -> None:
    client.login_admin()

    page = client.get('/topics/organisation')
    assert 'paste-link' not in page

    page = page.click(
        'Kopieren',
        extra_environ={'HTTP_REFERER': page.request.url}
    ).follow()

    assert 'paste-link' in page

    page = page.click('Einf').form.submit().follow()
    assert '/organisation/organisation' in page.request.url


def test_clipboard_separation(client: Client) -> None:
    client.login_admin()

    page = client.get('/topics/organisation')
    page = page.click('Kopieren')

    assert 'paste-link' in client.get('/topics/organisation')

    # new client (browser) -> new clipboard
    client = client.spawn()
    client.login_admin()

    assert 'paste-link' not in client.get('/topics/organisation')


def test_gobal_tools(client: Client) -> None:
    links = client.get('/').pyquery('.globals a')
    assert links == []

    client.login_admin()
    links = client.get('/').pyquery('.globals a')
    assert links != []


def test_top_navigation(client: Client) -> None:
    links = client.get('/').pyquery('.side-navigation a span')
    assert links.text() == 'Organisation Themen Kontakt Aktuelles'

    client.login_admin()

    # Set all pages to private
    page = client.get('/editor/edit/page/1')
    page.form['access'] = 'private'
    page = page.form.submit().follow()
    page = client.get('/editor/edit/page/2')
    page.form['access'] = 'private'
    page = page.form.submit().follow()
    page = client.get('/editor/edit/page/3')
    page.form['access'] = 'private'
    page = page.form.submit().follow()
    page = client.get('/editor/edit/news/4')
    page.form['access'] = 'private'
    page = page.form.submit().follow()

    # Make sure the admin still sees the navigation icon
    page = client.get('/')
    assert 'fas fa-bars' in page
    # And the visitor doesn't
    visitor = client.spawn()
    page = visitor.get('/')
    assert 'fas fa-bars' not in page


def test_announcement(client: Client) -> None:
    client.login_admin()

    color = '#006fbb'
    bg_color = '#008263'
    text = 'This is an announcement which appears on top of the page'
    settings = client.get('/header-settings')

    # test default not giving the color
    assert settings.form['announcement_bg_color'].value == (
        '#FBBC05'
    )
    assert settings.form['announcement_font_color'].value == (
        '#000000'
    )

    settings.form['announcement'] = text
    settings.form['announcement_url'] = 'https://other-town.ch'
    settings.form['announcement_bg_color'] = bg_color
    settings.form['announcement_font_color'] = color
    page = settings.form.submit().follow()

    assert text in page
    assert (
               f'<div id="header_announcement" '
               f'style="background-color: {bg_color};">'
           ) in page
    assert (
               f'<a style="color: {color}" href="https://other-town.ch"'
           ) in page


# locale-independent marker: the deep-link to the retention settings
def _has_retention_note(page: 'ExtendedResponse') -> bool:
    return bool(page.pyquery(
        '.callout.warning a[href$="/data-retention-settings"]'
    ))


def _create_closed_ticket(client: Client) -> None:
    from onegov.ticket import TicketCollection, handlers
    from tests.onegov.org.common import register_echo_handler
    import transaction

    if 'EHO' not in handlers.registry:
        register_echo_handler(handlers)

    transaction.begin()
    ticket = TicketCollection(client.app.session()).open_ticket(
        handler_id='1', handler_code='EHO', title='Title', group='Group',
        email='test@example.org',
    )
    ticket.state = 'closed'
    transaction.commit()


def test_data_retention_note(client: Client) -> None:
    # no tickets yet -> no note
    client.login_admin()
    assert not _has_retention_note(client.get('/'))
    assert not _has_retention_note(client.get('/events'))

    # a closed ticket exists and retention is disabled (default) -> note
    _create_closed_ticket(client)
    assert _has_retention_note(client.get('/'))
    assert _has_retention_note(client.get('/events'))

    # only admins see it
    client.logout()
    client.login_editor()
    assert not _has_retention_note(client.get('/'))
    assert not _has_retention_note(client.get('/events'))

    # enabling the retention policy hides the note again
    client.logout()
    client.login_admin()
    settings = client.get('/data-retention-settings')
    settings.form['auto_archive_timespan'] = '365'
    settings.form['auto_delete_timespan'] = '365'
    settings.form['audit_trail_delete_timespan'] = '365'
    settings.form.submit().maybe_follow()
    assert not _has_retention_note(client.get('/'))
    assert not _has_retention_note(client.get('/events'))


def test_data_retention_note_dismiss(client: Client) -> None:
    def dismiss_url(page: 'ExtendedResponse') -> str:
        return page.pyquery('.callout.warning .close-button').attr(
            'ic-post-to'
        )

    _create_closed_ticket(client)

    # admin logs in -> note appears
    client.login_admin()
    page = client.get('/')
    assert _has_retention_note(page)

    # navigating to another backend view -> still appears
    assert _has_retention_note(client.get('/usermanagement'))

    # dismissing it hides the note for the rest of the session
    client.post(dismiss_url(page))
    assert not _has_retention_note(client.get('/'))

    # logging out and back in shows it again (dismissal is per-session)
    client.logout()
    client.login_admin()
    assert _has_retention_note(client.get('/'))


def test_search_in_header(client_with_fts: Client) -> None:
    page = client_with_fts.get("/")
    assert "Suchbegriff" in page
    page.form['q'] = 'aktuell'
    page = page.form.submit()
    assert "search-result-pages" in page


def test_create_external_link(client: Client) -> None:
    client.login_admin()
    resources = client.get('/resources')
    forms = client.get('/forms')

    # Create new external resource
    resource = resources.click('Externer Reservationslink')
    resource.form['title'] = 'Room 12b'
    resource.form['lead'] = 'It is a very beautiful room.'
    resource.form['url'] = 'https://seantis.ch'
    resources = resource.form.submit().follow()

    # Create new external form
    form = forms.click('Externes Formular')
    form.form['title'] = 'Birth certificate request'
    form.form['lead'] = 'This is an important form.'
    form.form['url'] = 'https://seantis.ch'
    forms = form.form.submit().follow()

    # Check if the new external links are where they belong
    assert 'Room 12b' in resources
    assert 'Room 12b' not in forms

    assert 'Birth certificate request' in forms
    assert 'Birth certificate request' not in resources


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


def test_header_links(client: Client) -> None:
    client.login_admin()

    page = client.get('/')
    assert 'id="header_links"' not in page

    settings = client.get('/header-settings')
    settings.form['header_links'] = '''
        {"labels":
            {"text": "Text",
             "link": "URL",
             "add": "Hinzuf\\u00fcgen",
             "remove": "Entfernen"},
         "values": []
        }
    '''
    page = settings.form.submit().follow()

    assert 'id="header_links"' not in page

    settings = client.get('/header-settings')
    settings.form['header_links'] = '''
        {"labels":
            {"text": "Text",
             "link": "URL",
             "add": "Hinzuf\\u00fcgen",
             "remove": "Entfernen"},
         "values": [
            {"text": "Govikon School",
             "link": "https://www.govikon-school.ch", "error": ""},
            {"text": "Castle Govikon",
             "link": "https://www.govikon-castle.ch", "error": ""}
         ]
        }
    '''
    page = settings.form.submit().follow()

    assert '<a href="https://www.govikon-castle.ch">Castle Govikon</a>' in page
    assert '<a href="https://www.govikon-school.ch">Govikon School</a>' in page


def test_view_iframe_button_on_page(client: Client) -> None:
    client.login_admin().follow()

    page = client.get('/news')
    assert ('&lt;iframe src="http://localhost/news" width="100%" height="800" '
            'frameborder="0"&gt;&lt;/iframe&gt;') in page


def test_footer_settings_custom_links(client: Client) -> None:
    client.login_admin()

    # footer settings custom links
    settings = client.get('/footer-settings')
    impressum_url = 'https://my.impressum.io'
    custom_url = 'https://custom.com/1'
    custom_name = 'Custom1'

    settings.form['impressum_url'] = impressum_url
    settings.form['custom_link_1_name'] = custom_name
    settings.form['custom_link_1_url'] = custom_url
    settings.form['custom_link_2_name'] = 'Custom2'
    settings.form['custom_link_2_url'] = None

    page = settings.form.submit().follow()
    assert (f'<a class="footer-link" '
            f'href="{impressum_url}">Impressum</a>') in page
    assert (f'<a class="footer-link" '
            f'href="{custom_url}">{custom_name}</a>') in page
    assert 'Custom2' not in page


def test_footer_settings_contact_url_label(client: Client) -> None:
    client.login_admin()

    url = 'https://www.happy.coding.ch'

    # initial, no contact url set, no link
    page = client.get('/')
    assert 'mehr' not in page
    assert url not in page

    # footer settings custom contact link label
    settings = client.get('/footer-settings')
    settings.form['contact_url_label'] = 'Contact Form'
    settings.form['contact_url'] = url
    page = settings.form.submit().follow()
    assert 'Contact Form' in page
    assert url in page

    # footer settings default contact link label
    settings = client.get('/footer-settings')
    settings.form['contact_url_label'] = ''
    settings.form['contact_url'] = url
    page = settings.form.submit().follow()
    assert 'mehr' in page
    assert url in page


def test_footer_settings_opening_hours_url_label(client: Client) -> None:
    client.login_admin()

    url = 'https://www.abc.ch'

    # initial, no opening hours url set, no link
    page = client.get('/')
    assert 'mehr' not in page
    assert url not in page

    # footer settings custom opening our link label
    settings = client.get('/footer-settings')
    settings.form['opening_hours_url_label'] = 'Special abc'
    settings.form['opening_hours_url'] = url
    page = settings.form.submit().follow()
    assert 'Special abc' in page
    assert url in page

    # footer settings default opening hour link label
    settings = client.get('/footer-settings')
    settings.form['opening_hours_url_label'] = ''
    settings.form['opening_hours_url'] = url
    page = settings.form.submit().follow()
    assert 'mehr' in page
    assert url in page

import base64
import json
import os
import pytest
import re
import transaction

from datetime import date, timedelta, datetime
from freezegun import freeze_time
from onegov.chat import MessageCollection, MessageFile
from onegov.chat.upgrade import adopt_message_file_association_as_files
from sqlalchemy import text
from onegov.core.utils import Bunch, module_path
from onegov.form import FormCollection
from onegov.form.parser import ParsedForm
from onegov.org.models import TicketChatMessage
from onegov.reservation import ResourceCollection
from onegov.ticket import TicketCollection, TicketPermission
from onegov.user import UserGroup
from tests.shared.utils import create_image
from textwrap import dedent
from webtest import Upload


from typing import Any, cast, TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.upgrade import UpgradeContext
    from tests.shared.client import ExtendedResponse
    from .conftest import Client


def get_data_feed_messages(page: ExtendedResponse) -> Any:
    return json.loads(
        page.pyquery('div.timeline').attr('data-feed-data'))['messages']


def test_tickets(client: Client) -> None:

    assert client.get(
        '/tickets/ALL/open', expect_errors=True).status_code == 403

    assert len(client.get('/').pyquery(
        '.open-tickets, .pending-tickets, .closed-tickets'
    )) == 0

    client.login_editor()

    page = client.get('/')
    assert len(page.pyquery(
        '.open-tickets, .pending-tickets, .closed-tickets'
    )) == 3

    assert page.pyquery('.open-tickets').attr('data-count') == '0'
    assert page.pyquery('.pending-tickets').attr('data-count') == '0'
    assert page.pyquery('.closed-tickets').attr('data-count') == '0'

    form_page = client.get('/forms/new')
    form_page.form['title'] = "Newsletter"
    form_page.form['definition'] = "E-Mail *= @@@"
    form_page = form_page.form.submit()

    client.logout()

    form_page = client.get('/form/newsletter')
    form_page.form['e_mail'] = 'info@seantis.ch'

    assert len(os.listdir(client.app.maildir)) == 0

    status_page = form_page.form.submit().follow().form.submit().follow()

    assert len(os.listdir(client.app.maildir)) == 1

    message = client.get_email(0)['TextBody']

    assert 'FRM-' in message
    assert '/status' in message

    assert 'FRM-' in status_page
    assert 'Offen' in status_page

    client.login_editor()

    page = client.get('/')
    assert page.pyquery('.open-tickets').attr('data-count') == '1'
    assert page.pyquery('.pending-tickets').attr('data-count') == '0'
    assert page.pyquery('.closed-tickets').attr('data-count') == '0'

    tickets_page = client.get('/tickets/ALL/open')
    assert len(tickets_page.pyquery('tr.ticket')) == 1

    ticket_page = tickets_page.click('Annehmen').follow()
    assert len(tickets_page.pyquery('tr.ticket')) == 1

    tickets_page = client.get('/tickets/ALL/pending')
    assert len(tickets_page.pyquery('tr.ticket')) == 1

    page = client.get('/')
    assert page.pyquery('.open-tickets').attr('data-count') == '0'
    assert page.pyquery('.pending-tickets').attr('data-count') == '1'
    assert page.pyquery('.closed-tickets').attr('data-count') == '0'

    assert 'editor@example.org' in ticket_page
    assert 'Newsletter' in ticket_page
    # the form title is shown prominently as a ticket subtitle
    assert 'Newsletter' in ticket_page.pyquery('.ticket-group-subtitle').text()
    assert 'info@seantis.ch' in ticket_page
    assert 'In Bearbeitung' in ticket_page
    assert 'FRM-' in ticket_page
    # ticket timeline
    timeline_messages = get_data_feed_messages(ticket_page)
    assert len(timeline_messages) == 2
    assert 'Ticket eröffnet' in timeline_messages[0]['html']
    assert 'Ticket angenommen' in timeline_messages[1]['html']

    # default is always enable email notifications
    send_msg = ticket_page.request.url + '/message-to-submitter'
    send_msg_page = client.get(send_msg)
    assert send_msg_page.pyquery('#notify') == []
    assert 'files' not in send_msg_page.form.fields
    assert 'email_attachment' in send_msg_page.form.fields
    hint = send_msg_page.pyquery('.field-notify_hint')
    assert "Die Einstellung" in hint.text()

    # Test mail notification on new message
    assert len(os.listdir(client.app.maildir)) == 1
    anon = client.spawn()
    ticket_status = ticket_page.request.url + '/status'
    status = anon.get(ticket_status)

    status.form['text'] = 'Invalid attachment'
    status.form.set(
        'files', [Upload('not-a-pdf.txt', b'Invalid', 'text/plain')], -1
    )
    invalid = status.form.submit()
    assert "Dateien dieses Typs werden nicht unterstützt." in invalid
    assert len(os.listdir(client.app.maildir)) == 1

    status = anon.get(ticket_status)
    status.form['text'] = 'Testmessage'
    pdf_path = module_path('tests.onegov.org', 'fixtures/sample.pdf')
    with open(pdf_path, 'rb') as pdf:
        pdf_content = pdf.read()
    status.form.set(
        'files', [Upload('customer.pdf', pdf_content, 'application/pdf')], -1
    )
    status = status.form.submit().follow()

    timeline_messages = get_data_feed_messages(status)
    message_html = timeline_messages[-1]['html']
    assert 'customer.pdf' in message_html
    file_url_match = re.search(r'href="([^"]+)">customer.pdf', message_html)
    assert file_url_match is not None
    file_response = anon.get(file_url_match.group(1))
    assert file_response.status_code == 200
    assert file_response.body == pdf_content

    message = client.get_email(1)
    attachment = message['Attachments'][0]
    assert attachment['Name'] == 'customer.pdf'
    assert base64.b64decode(attachment['Content']) == pdf_content

    # multiple PDFs on a single chat message
    status.form['text'] = 'Two documents'
    status.form.set('files', [
        Upload('first.pdf', pdf_content, 'application/pdf'),
        Upload('second.pdf', pdf_content, 'application/pdf'),
    ], -1)
    status = status.form.submit().follow()

    message_html = get_data_feed_messages(status)[-1]['html']
    assert 'first.pdf' in message_html
    assert 'second.pdf' in message_html

    ticket_url = ticket_page.request.path
    ticket_page = client.get(ticket_url)
    assert 'customer.pdf' in get_data_feed_messages(ticket_page)[2]['html']
    ticket_page = ticket_page.click('Ticket abschliessen').follow()

    page = client.get('/')
    assert page.pyquery('.open-tickets').attr('data-count') == '0'
    assert page.pyquery('.pending-tickets').attr('data-count') == '0'
    assert page.pyquery('.closed-tickets').attr('data-count') == '1'

    assert len(os.listdir(client.app.maildir)) == 4

    message = client.get_email(3)['TextBody']

    assert "Ihre Anfrage wurde abgeschlossen" in message
    assert '/status' in message

    assert 'FRM-' in status_page
    assert 'Offen' in status_page

    assert 'Abgeschlossen' in ticket_page
    tickets_page = client.get('/tickets/ALL/closed')

    # the toggle for the deletion of the current subset
    ticket_rows = tickets_page.pyquery('tr.ticket')
    assert len(ticket_rows) == 1
    assert ticket_rows.attr('data-url')

    ticket_page = client.get(ticket_url)
    ticket_page = ticket_page.click('Ticket wieder öffnen').follow()
    # ticket timeline
    timeline_messages = get_data_feed_messages(ticket_page)
    assert len(timeline_messages) == 6
    assert 'Ticket eröffnet.' in timeline_messages[0]['html']
    assert 'Ticket angenommen.' in timeline_messages[1]['html']
    assert 'Testmessage' in timeline_messages[2]['html']
    assert 'Two documents' in timeline_messages[3]['html']
    assert 'Ticket geschlossen.' in timeline_messages[4]['html']
    assert 'Ticket wieder geöffnet.' in timeline_messages[5]['html']

    tickets_page = client.get('/tickets/ALL/pending')
    assert len(tickets_page.pyquery('tr.ticket')) == 1

    page = client.get('/')
    assert page.pyquery('.open-tickets').attr('data-count') == '0'
    assert page.pyquery('.pending-tickets').attr('data-count') == '1'
    assert page.pyquery('.closed-tickets').attr('data-count') == '0'

    message = client.get_email(4)['TextBody']

    assert "Ihre Anfrage wurde wieder " in message
    assert '/status' in message

    # archive the ticket
    client.get(ticket_url).click('Ticket abschliessen').follow()
    ticket = client.get(ticket_url)
    assert 'Löschen' not in ticket
    ticket.click('Ticket archivieren').follow()

    archived_ticket = client.get(ticket_url)
    assert 'Ticket wieder öffnen' not in archived_ticket
    # ticket timeline
    timeline_messages = get_data_feed_messages(archived_ticket)
    assert len(timeline_messages) == 8
    assert 'Ticket archiviert.' in timeline_messages[7]['html']
    archived_ticket = archived_ticket.click('Aus dem Archiv holen').follow()
    assert 'aus dem Archiv geholt' in archived_ticket
    # ticket timeline
    timeline_messages = get_data_feed_messages(archived_ticket)
    assert len(timeline_messages) == 9
    assert 'Ticket aus dem Archiv geholt.' in timeline_messages[8]['html']
    archived_ticket.click('Ticket archivieren').follow()

    # test security
    anon = client.spawn()
    anon.get(ticket_url + '/archive', status=403)


def test_tickets_search(client_with_fts: Client) -> None:
    client = client_with_fts
    client.login_editor()

    form_page = client.get('/forms/new')
    form_page.form['title'] = "Newsletter"
    form_page.form['definition'] = """
        E-Mail *= @@@
        Name *= ___
    """
    form_page = form_page.form.submit()

    client.logout()

    form_page = client.get('/form/newsletter')
    form_page.form['e_mail'] = 'paul@example.org'
    form_page.form['name'] = 'Paul Atishon'
    status_page = form_page.form.submit().follow().form.submit().follow()

    form_page = client.get('/form/newsletter')
    form_page.form['e_mail'] = 'datz@notarebel.org'
    form_page.form['name'] = 'Datz Arebal'
    status_page = form_page.form.submit().follow().form.submit().follow()

    client.login_editor()

    page = client.get('/')
    assert page.pyquery('.open-tickets').attr('data-count') == '2'
    assert page.pyquery('.pending-tickets').attr('data-count') == '0'
    assert page.pyquery('.closed-tickets').attr('data-count') == '0'

    tickets_page = client.get('/tickets/ALL/open')
    assert len(tickets_page.pyquery('tr.ticket')) == 2

    tickets_page = client.get('/tickets/ALL/open?q=Paul')
    assert len(tickets_page.pyquery('tr.ticket')) == 1

    tickets_page = client.get('/tickets/ALL/open?q=Datz')
    assert len(tickets_page.pyquery('tr.ticket')) == 1


def test_member_cannot_access_ticket_data(client: Client) -> None:
    # OGC-3775: a member may only reach the public status page of a ticket,
    # never the ticket list, the management detail view or the PDF export,
    # which would leak another person's submission data
    client.login_editor()

    form_page = client.get('/forms/new')
    form_page.form['title'] = "Wohnsitzbestaetigung"
    form_page.form['definition'] = """
        E-Mail *= @@@
        Name *= ___
    """
    form_page.form.submit()

    client.logout()

    # the ticket is submitted by an anonymous citizen, unrelated to the member
    form_page = client.get('/form/wohnsitzbestaetigung')
    form_page.form['e_mail'] = 'citizen@example.org'
    form_page.form['name'] = 'Hans Geheim'
    form_page.form.submit().follow().form.submit().follow()

    # ticket url as the editor sees it
    client.login_editor()
    tickets_page = client.get('/tickets/ALL/open')
    ticket_url = tickets_page.pyquery('tr.ticket a').attr('href')
    assert ticket_url
    client.logout()

    client.login_member()

    # list, direct link and pdf must all stay closed to the member
    assert client.get('/tickets/ALL/open', expect_errors=True).status_code \
        == 403
    assert client.get(ticket_url, expect_errors=True).status_code == 403
    assert client.get(
        ticket_url + '/pdf', expect_errors=True
    ).status_code == 403

    # the public status page, however, stays reachable: this is the only
    # ticket view a member (or any visitor with the link) is meant to see
    assert client.get(ticket_url + '/status').status_code == 200


def test_member_cannot_find_tickets_via_search(
    client_with_fts: Client
) -> None:
    # OGC-3775: tickets are indexed with private access, so a member must not
    # surface another person's submission data through the global search
    client = client_with_fts
    client.login_editor()

    form_page = client.get('/forms/new')
    form_page.form['title'] = "Wohnsitzbestaetigung"
    form_page.form['definition'] = """
        E-Mail *= @@@
        Name *= ___
    """
    form_page.form.submit()

    client.logout()

    form_page = client.get('/form/wohnsitzbestaetigung')
    form_page.form['e_mail'] = 'citizen@example.org'
    form_page.form['name'] = 'Hans Geheim'
    form_page.form.submit().follow().form.submit().follow()

    # ticket url as the editor sees it
    client.login_editor()
    tickets_page = client.get('/tickets/ALL/open')
    ticket_url = tickets_page.pyquery('tr.ticket a').attr('href')
    assert ticket_url

    # a manager still finds the ticket through the search
    search_page = client.get('/search?q=Wohnsitzbestaetigung')
    assert ticket_url in search_page

    client.logout()
    client.login_member()

    # the member does not
    search_page = client.get('/search?q=Wohnsitzbestaetigung')
    assert 'Hans Geheim' not in search_page
    assert ticket_url not in search_page


def test_tickets_search_partial_number(client_with_fts: Client) -> None:
    client = client_with_fts
    client.login_editor()

    form_page = client.get('/forms/new')
    form_page.form['title'] = "Newsletter"
    form_page.form[
        'definition'
    ] = """
        E-Mail *= @@@
        Name *= ___
    """
    form_page.form.submit()

    client.logout()

    form_page = client.get('/form/newsletter')
    form_page.form['e_mail'] = 'paul@example.org'
    form_page.form['name'] = 'Paul Atishon'
    form_page.form.submit().follow().form.submit().follow()

    client.login_editor()

    tickets_page = client.get('/tickets/ALL/open')
    ticket_number = tickets_page.pyquery('.ticket-number-plain').text()
    assert ticket_number.startswith('FRM-')

    # the full number still finds the ticket
    page = client.get(f'/tickets/ALL/open?q={ticket_number}')
    assert len(page.pyquery('tr.ticket')) == 1

    # a partial number (without the handler prefix) finds it too
    partial = ticket_number.split('-', 1)[1]
    page = client.get(f'/tickets/ALL/open?q={partial}')
    assert len(page.pyquery('tr.ticket')) == 1

    # an unrelated number does not match
    page = client.get('/tickets/ALL/open?q=9999-9999')
    assert len(page.pyquery('tr.ticket')) == 0


def test_ticket_states_idempotent(client: Client) -> None:
    client.login_editor()

    page = client.get('/forms/new')
    page.form['title'] = "Newsletter"
    page.form['definition'] = "E-Mail *= @@@"
    page.form.submit()

    page = client.get('/form/newsletter')
    page.form['e_mail'] = 'info@seantis.ch'

    page.form.submit().follow().form.submit().follow()
    assert len(os.listdir(client.app.maildir)) == 1
    assert len(client.get('/timeline/feed').json['messages']) == 1

    page = client.get('/tickets/ALL/open')
    page.click('Annehmen')
    page.click('Annehmen')
    page = page.click('Annehmen').follow()
    assert len(os.listdir(client.app.maildir)) == 1
    assert len(client.get('/timeline/feed').json['messages']) == 2

    page.click('Ticket abschliessen')
    page.click('Ticket abschliessen')
    page.click('Ticket abschliessen').follow()
    assert len(os.listdir(client.app.maildir)) == 2
    assert len(client.get('/timeline/feed').json['messages']) == 3

    page = client.get(
        client.get('/tickets/ALL/closed')
        .pyquery('.ticket-number-plain a').attr('href'))

    page.click('Ticket wieder öffnen')
    page.click('Ticket wieder öffnen')
    page = page.click('Ticket wieder öffnen').follow()
    assert len(os.listdir(client.app.maildir)) == 3
    assert len(client.get('/timeline/feed').json['messages']) == 4

    page.click('Ticket abschliessen').follow()
    assert len(os.listdir(client.app.maildir)) == 4
    assert len(client.get('/timeline/feed').json['messages']) == 5

    page = client.get(
        client.get('/tickets/ALL/closed')
        .pyquery('.ticket-number-plain a').attr('href'))

    page.click('Ticket archivieren')
    page = page.click('Ticket archivieren').follow()
    assert len(os.listdir(client.app.maildir)) == 4  # no new mail
    assert len(client.get('/timeline/feed').json['messages']) == 6

    page.click('Aus dem Archiv holen')
    page.click('Aus dem Archiv holen').follow()
    assert len(os.listdir(client.app.maildir)) == 4  # no new mail
    assert len(client.get('/timeline/feed').json['messages']) == 7

    # check timeline messages of ticket
    messages = client.get('/timeline/feed').json['messages']
    expected_messages = [
        'Ticket eröffnet',
        'Ticket angenommen',
        'Ticket geschlossen',
        'Ticket wieder geöffnet',
        'Ticket geschlossen',
        'Ticket archiviert',
        'Ticket aus dem Archiv geholt'
    ]
    for message, expected in zip(messages, expected_messages):
        assert expected in message['html']


def test_ticket_states_directory_entry(client: Client) -> None:
    client.login_admin()

    page = client.get('/directories').click('^Verzeichnis$')
    page.form['title'] = "Vereinsverzeichnis"
    page.form['structure'] = "Vereinsname *= ___"
    page.form['title_format'] = "[Vereinsname]"
    page.form['enable_submissions'] = True
    page.form.submit()

    anon = client.spawn()
    page = anon.get('/directories/vereinsverzeichnis').click('Eintrag '
                                                             'vorschlagen')
    page.form['vereinsname'] = 'Minions Fan Club'
    page.form['submitter'] = "bob@minionworld.org"
    page.form.submit().follow().form.submit().follow()

    page = client.get('/tickets/ALL/open')
    page = page.click('Annehmen').follow()

    # the directory title is shown prominently as a ticket subtitle
    assert 'Vereinsverzeichnis' in page.pyquery(
        '.ticket-group-subtitle').text()

    # reject
    url = page.request.url
    page.click('Eintrag abweisen')

    # withdraw rejection
    client.get(url).click('Ablehnung zurückziehen')

    # accept entry after rejection withdrawal
    client.get(url).click('Übernehmen')

    client.get(url).click('Ticket abschliessen')

    page = client.get(
        client.get('/tickets/ALL/closed')
        .pyquery('.ticket-number-plain a').attr('href'))

    page = page.click('Ticket wieder öffnen').follow()

    page.click('Ticket abschliessen').follow()

    page = client.get(
        client.get('/tickets/ALL/closed')
        .pyquery('.ticket-number-plain a').attr('href'))

    page.click('Ticket archivieren')
    page = page.click('Ticket archivieren').follow()

    page.click('Aus dem Archiv holen').follow()

    # check timeline messages of ticket
    assert len(client.get('/timeline/feed').json['messages']) == 10
    messages = client.get('/timeline/feed').json['messages']
    expected_messages = [
        'Ticket eröffnet',
        'Ticket angenommen',
        'Verzeichniseintrag abgelehnt',
        'Ablehnung des Verzeichniseintrags zurückgezogen',
        'Verzeichniseintrag übernommen',
        'Ticket geschlossen',
        'Ticket wieder geöffnet',
        'Ticket geschlossen',
        'Ticket archiviert',
        'Ticket aus dem Archiv geholt'
    ]

    for message, expected in zip(messages, expected_messages):
        assert expected in message['html']


def test_send_ticket_email(client: Client) -> None:
    anon = client.spawn()

    admin = client.spawn()
    admin.login_admin()

    # make sure submitted event emails are sent to everyone, unless the
    # logged-in user is the same as the user responsible for the event
    def submit_event(client: Client, email: str) -> None:
        start = date.today() + timedelta(days=1)

        page = client.get('/events').click("Veranstaltung erfassen")
        page.form['email'] = email
        page.form['title'] = "My Event"
        page.form['description'] = "My event is an event."
        page.form['organizer'] = "The Organizer"
        page.form['location'] = "A place"
        page.form['start_date'] = start.isoformat()
        page.form['start_time'] = "18:00"
        page.form['end_time'] = "22:00"
        page.form['repeat'] = 'without'

        page.form.submit().follow().form.submit()

    client.flush_email_queue()

    submit_event(admin, 'admin@example.org')
    assert len(os.listdir(client.app.maildir)) == 0

    submit_event(admin, 'someone-else@example.org')
    assert len(os.listdir(client.app.maildir)) == 1
    assert 'someone-else@example.org' == client.get_email(0)['To']

    submit_event(anon, 'admin@example.org')
    assert len(os.listdir(client.app.maildir)) == 2
    assert 'admin@example.org' == client.get_email(1)['To']

    # ticket notifications can be manually disabled
    page = admin.get('/tickets/ALL/open').click('Annehmen', index=1).follow()
    page = page.click('E-Mails deaktivieren').follow()

    assert 'deaktiviert' in page
    ticket_url = page.request.url
    page = page.click('Ticket abschliessen').follow()

    assert len(os.listdir(client.app.maildir)) == 2
    page = admin.get(ticket_url)
    page = page.click('E-Mails aktivieren').follow()

    page = page.click('Ticket wieder öffnen').follow()
    assert len(os.listdir(client.app.maildir)) == 3

    # make sure the same holds true for forms
    collection = FormCollection(client.app.session())
    collection.definitions.add(
        'Profile',
        parsed=ParsedForm.from_formcode(dedent("""
            Name * = ___
            E-Mail * = @@@
        """)),
        type='custom'
    )
    transaction.commit()

    def submit_form(client: Client, email: str) -> None:
        page = client.get('/forms').click('Profile')
        page.form['name'] = 'foobar'
        page.form['e_mail'] = email
        page.form.submit().follow().form.submit()

    client.flush_email_queue()

    submit_form(admin, 'admin@example.org')
    assert len(os.listdir(client.app.maildir)) == 0

    submit_form(admin, 'someone-else@example.org')
    assert len(os.listdir(client.app.maildir)) == 1
    assert 'someone-else@example.org' == client.get_email(0)['To']

    # and for reservations
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)

    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
        quota=10
    )

    reserve = admin.bound_reserve(allocations[0])
    transaction.commit()

    def submit_reservation(
        client: Client,
        email: str,
        remembered: str | None = None
    ) -> None:
        assert reserve('10:00', '12:00').json == {'success': True}

        # fill out the form
        formular = client.get('/resource/tageskarte/form')

        # check whether we remembered the previous submission
        if remembered:
            assert formular.form['email'].value == remembered
        formular.form['email'] = email

        formular.form.submit().follow().form.submit().follow()

    client.flush_email_queue()

    submit_reservation(admin, 'admin@example.org')
    assert len(os.listdir(client.app.maildir)) == 0

    submit_reservation(admin, 'someone-else@example.org', 'admin@example.org')
    assert len(os.listdir(client.app.maildir)) == 1
    assert 'someone-else@example.org' == client.get_email(0)['To']


def test_email_for_new_tickets(client: Client) -> None:
    client.login_admin()

    # set email adress for new tickets
    settings = client.get('/ticket-settings')
    settings.form['email_for_new_tickets'] = 'new-tickets@test.org'
    settings.form.submit().follow()

    # fill out a form to automatically send a notification mail
    collection = FormCollection(client.app.session())
    collection.definitions.add(
        'Profile',
        parsed=ParsedForm.from_formcode(dedent("""
            Name * = ___
            E-Mail * = @@@
        """)),
        type='custom'
    )
    transaction.commit()

    page = client.get('/forms').click('Profile')
    page.form['name'] = 'foobar'
    page.form['e_mail'] = 'person@example.org'
    page.form.submit().follow().form.submit()

    # same for new events
    start = date.today() + timedelta(days=1)

    page = client.get('/events').click("Veranstaltung erfassen")
    page.form['email'] = "person@example.org"
    page.form['title'] = "My Event"
    page.form['description'] = "My event is an event."
    page.form['organizer'] = "The Organizer"
    page.form['location'] = "A place"
    page.form['start_date'] = start.isoformat()
    page.form['start_time'] = "18:00"
    page.form['end_time'] = "22:00"
    page.form['repeat'] = 'without'

    page.form.submit().follow().form.submit()

    # and for reservations
    resources = ResourceCollection(client.app.libres_context)
    resource = resources.by_name('tageskarte')
    assert resource is not None
    scheduler = resource.get_scheduler(client.app.libres_context)
    allocations = scheduler.allocate(
        dates=(datetime(2015, 8, 28, 10), datetime(2015, 8, 28, 14)),
        whole_day=False,
        partly_available=True,
        quota=10
    )
    reserve = client.bound_reserve(allocations[0])
    transaction.commit()
    assert reserve('10:00', '12:00').json == {'success': True}

    formular = client.get('/resource/tageskarte/form')
    formular.form['email'] = 'person@example.org'
    formular.form.submit().follow().form.submit().follow()

    assert len(os.listdir(client.app.maildir)) == 6
    mails = list()
    for i in range(6):
        mails.append(client.get_email(i))
    mails = sorted(mails, key=lambda d: d['To'])

    assert 'new-tickets@test.org' == mails[0]['To']
    assert 'Das folgende Ticket wurde soeben ' in mails[0]['TextBody']
    assert 'new-tickets@test.org' == mails[1]['To']
    assert 'Das folgende Ticket wurde soeben ' in mails[1]['TextBody']
    assert 'new-tickets@test.org' == mails[2]['To']
    assert 'Das folgende Ticket wurde soeben ' in mails[2]['TextBody']


def test_ticket_notes(client: Client) -> None:
    collection = FormCollection(client.app.session())
    collection.definitions.add(
        'Profile',
        parsed=ParsedForm.from_formcode(dedent("""
            First name * = ___
            Last name * = ___
            E-Mail * = @@@
        """)),
        type='custom'
    )

    transaction.commit()

    # submit a form
    client.login_admin()

    page = client.get('/forms').click('Profile')
    page.form['first_name'] = 'Foo'
    page.form['last_name'] = 'Bar'
    page.form['e_mail'] = 'foo@bar.baz'
    page = page.form.submit().follow().form.submit().follow()

    # make sure a ticket has been created
    assert 'FRM-' in page
    assert 'ticket-state-open' in page

    # add a note
    page = client.get('/tickets/ALL/open').click("Annehmen").follow()
    page = page.click("Neue Notiz")
    # creating a note that contains just whitespace is the same as
    # leaving it empty and will be rejected
    page.form['text'] = " \r\n\r\n  "
    page = page.form.submit()
    assert "Dieses Feld wird benötigt" in page
    page.form['text'] = "Looks like example input to me"
    page = page.form.submit().follow()

    assert "Looks like example input to me" in page

    # make sure we have a badge with the number of notes
    assert page.pyquery('.counts-note .counts-value').text() == '1'

    # edit the note
    note_url_ex = re.compile(r'http://localhost/ticket-notes/[A-Z0-9]+')
    note_url = note_url_ex.search(str(page)).group()  # type: ignore[union-attr]

    page = client.get(note_url + '/edit')
    # editing to just whitespace is also disallowed
    page.form['text'] = " \r\n\r\n  "
    page = page.form.submit()
    assert "Dieses Feld wird benötigt" in page
    page.form['text'] = "I will investigate"
    page = page.form.submit().follow()

    assert "I will investigate" in page

    # delete the note
    csrf_token_ex = re.compile(r'\?csrf-token=[a-zA-Z0-9\._\-]+')
    csrf_token = csrf_token_ex.search(str(page)).group()  # type: ignore[union-attr]

    client.delete(note_url + csrf_token)
    page = client.get(page.request.url)

    assert "I will investigate" not in page

    # upload a single file
    page = page.click("Neue Notiz")
    assert "Anhänge" in page
    page.form['text'] = "The profile is actually okay, I got an ID scan"
    page.form.set('files', [Upload('Test.txt', b'Proof')], -1)
    page = page.form.submit().follow()

    assert "The profile is actually okay" in page
    assert "Test.txt" in page

    ticket_url = page.request.url

    # access the file
    file_url_ex = re.compile(r'http://localhost/storage/[A-Z0-9a-z]+')
    file_url = file_url_ex.search(str(page)).group()  # type: ignore[union-attr]

    page = client.get(file_url)
    assert page.body == b"Proof"

    # anonymous users do not have access to these files
    assert page.cache_control.private
    assert client.spawn().get(file_url, expect_errors=True).status_code == 404

    # supporters do
    supporter = client.spawn()
    supporter.login_supporter()
    assert supporter.get(file_url).body == b"Proof"

    # make sure we see it in the timeline as well
    page = client.get('/timeline')
    assert "The profile is actually okay" in page
    assert "Test.txt" in page

    # upload multiple files to a single note
    page = client.get(ticket_url).click("Neue Notiz")
    page.form['text'] = "Attaching the scan and the signed form"
    page.form.set('files', [
        Upload('Scan.txt', b'Scan content'),
        Upload('Form.txt', b'Form content'),
    ], -1)
    page = page.form.submit().follow()

    assert "Attaching the scan and the signed form" in page
    assert "Scan.txt" in page
    assert "Form.txt" in page

    # both files are accessible with their respective content
    file_urls = file_url_ex.findall(str(page))
    bodies = {client.get(url).body for url in file_urls}
    assert b"Scan content" in bodies
    assert b"Form content" in bodies

    # and both show up in the timeline
    page = client.get('/timeline')
    assert "Attaching the scan and the signed form" in page
    assert "Scan.txt" in page
    assert "Form.txt" in page


def test_migrate_legacy_ticket_message_file(client: Client) -> None:
    collection = FormCollection(client.app.session())
    collection.definitions.add(
        'Profile',
        parsed=ParsedForm.from_formcode(dedent("E-Mail * = @@@\n")),
        type='custom'
    )
    transaction.commit()

    client.login_admin()
    page = client.get('/forms').click('Profile')
    page.form['e_mail'] = 'foo@bar.baz'
    page = page.form.submit().follow().form.submit().follow()
    ticket_page = client.get('/tickets/ALL/open').click("Annehmen").follow()
    ticket_url = ticket_page.request.path

    # a pre-migration message with its attachment in the legacy association
    session = client.app.session()
    ticket = TicketCollection(session).query().one()
    message = TicketChatMessage.bound_messages(session).add(
        channel_id=ticket.number,
        owner='admin@example.org',
        text='Legacy attachment message',
        meta={
            'id': ticket.id.hex,
            'handler_code': ticket.handler_code,
            'group': ticket.group,
            'origin': 'internal',
        },
    )
    # the ORM no longer maps the legacy table, so populate it with raw SQL
    legacy_file = MessageFile(name='legacy-doc.png', reference=create_image())
    session.add(legacy_file)
    session.flush()
    session.execute(text("""
        CREATE TABLE files_for_messages_file (
            messages_id TEXT NOT NULL,
            file_id TEXT NOT NULL,
            CONSTRAINT uq_assoc_files_for_messages_file
                UNIQUE (messages_id, file_id)
        )
    """))
    session.execute(text("""
        INSERT INTO files_for_messages_file (messages_id, file_id)
        VALUES (:messages_id, :file_id)
    """), {'messages_id': message.id, 'file_id': legacy_file.id})
    transaction.commit()

    # before the migration the attachment is invisible in the timeline
    page = client.get(ticket_url)
    assert 'Legacy attachment message' in page
    assert 'legacy-doc.png' not in page

    # run the migration (fresh session, the renders above closed the previous)
    from zope.sqlalchemy import mark_changed
    session = client.app.session()
    adopt_message_file_association_as_files(cast('UpgradeContext', Bunch(
        has_table=lambda table: session.execute(
            text('SELECT to_regclass(:table)'), {'table': table}
        ).scalar() is not None,
        operations=Bunch(execute=session.execute),
        session=session,
    )))
    # raw DDL bypasses the ORM, so flag the session as changed
    mark_changed(session)
    transaction.commit()

    # now the attachment shows up in the timeline and is downloadable
    page = client.get(ticket_url)
    assert 'legacy-doc.png' in page
    file_url = re.search(
        r'http://localhost/storage/[A-Za-z0-9]+', str(page)
    )
    assert file_url is not None
    assert client.get(file_url.group()).status_code == 200

    # the attachment is now reachable through `files`
    message = session.query(TicketChatMessage).one()
    assert {f.name for f in message.files} == {'legacy-doc.png'}


def test_timeline_hides_restricted_ticket_notes(client: Client) -> None:
    session = client.app.session()
    FormCollection(session).definitions.add(
        'Profile',
        parsed=ParsedForm.from_formcode('E-Mail * = @@@'),
        type='custom'
    )
    session.add(TicketPermission(
        handler_code='FRM',
        group='Profile',
        user_group=UserGroup(name='Steueramt'),
        exclusive=True,
        immediate_notification=False,
    ))
    transaction.commit()

    client.login_admin()
    page = client.get('/form/profile')
    page.form['e_mail'] = 'foo@bar.baz'
    page.form.submit().follow().form.submit().follow()

    page = client.get('/tickets/ALL/open').click('Annehmen').follow()
    page = page.click('Neue Notiz')
    page.form['text'] = 'Confidential note'
    page.form.submit().follow()
    assert 'Confidential note' in client.get('/timeline')

    editor = client.spawn()
    editor.login_editor()
    editor.get('/timeline', status=403)
    editor.get('/timeline/feed', status=403)


def test_ticket_chat(client: Client) -> None:
    collection = FormCollection(client.app.session())
    collection.definitions.add(
        'Profile',
        parsed=ParsedForm.from_formcode(dedent("""
            First name * = ___
            Last name * = ___
            E-Mail * = @@@
        """)),
        type='custom'
    )
    client.app.org.ticket_always_notify = False
    transaction.commit()

    # submit a form
    client.login_admin()

    page = client.get('/forms').click('Profile')
    page.form['first_name'] = 'Foo'
    page.form['last_name'] = 'Bar'
    page.form['e_mail'] = 'foo@bar.baz'
    page = page.form.submit().follow().form.submit().follow()

    # make sure a ticket has been created
    assert 'FRM-' in page
    assert 'ticket-state-open' in page

    # to extract the messages from the page
    def extract_messages(page: ExtendedResponse) -> Any:
        text = page.pyquery('[data-feed-data]').attr('data-feed-data')
        data = json.loads(text)

        return data['messages']

    # we should see the initial ticket state in the messages
    msgs = extract_messages(page)
    assert len(msgs) == 1
    assert "Ticket eröffnet" in msgs[0]['html']

    # we should also see one e-mail at this point
    assert len(os.listdir(client.app.maildir)) == 1

    # at this point we have the option to send an initial message
    page.form['text'] = "I spelt my name wrong: it's Baz, not Bar"
    page = page.form.submit().follow()

    # which should show up in the status page and the ticket page
    status_url = page.request.url

    msgs = extract_messages(page)
    assert len(msgs) == 2
    assert "I spelt my name wrong" in msgs[1]['html']

    # we should see the same infos on the ticket page
    page = client.get('/tickets/ALL/open').click("Annehmen").follow()

    msgs = extract_messages(page)
    assert len(msgs) == 3
    assert "I spelt my name wrong" in msgs[1]['html']
    assert "Ticket angenommen" in msgs[2]['html']

    assert page.pyquery('.counts-external .counts-value').text() == '1'

    # no e-mail will have been created for this message, as there's no
    # recipient we could send it to
    assert len(os.listdir(client.app.maildir)) == 1

    # add a note and let's ensure that the status page does not contain it
    page = page.click("Neue Notiz")
    page.form['text'] = "Contacting the user"
    page = page.form.submit().follow()

    msgs = extract_messages(page)
    assert len(msgs) == 4
    assert "Contacting the user" in msgs[3]['html']

    msgs = extract_messages(client.get(status_url))
    assert len(msgs) == 3
    assert "Contacting the user" not in json.dumps(msgs)

    # answer the user, enable notifications to the editor
    ticket_url = page.request.url

    page = page.click("Nachricht senden")
    page.form['text'] = "I will correct your name"
    page.form.get('notify').checked = True
    page.form.submit()

    # ensure the user sees the message on the status page
    msgs = extract_messages(client.get(status_url))

    assert len(msgs) == 4
    assert "I will correct your name" in msgs[-1]['html']

    # ensure the user sees the message in an e-mail
    assert len(os.listdir(client.app.maildir)) == 2
    assert "I will correct your name" in client.get_email(1)['TextBody']

    # make sure the reply-to story is good
    mail = client.get_email(1)
    assert mail['To'] == 'foo@bar.baz'
    assert mail['From'] == 'Govikon <mails@govikon.ch>'
    assert mail['ReplyTo'] == 'Govikon <admin@example.org>'

    # ensure the editor sees the messages in the ticket view
    msgs = extract_messages(client.get(ticket_url))

    assert len(msgs) == 5
    assert "I will correct your name" in msgs[-1]['html']

    page = client.get(ticket_url)
    assert page.pyquery('.counts-internal .counts-value').text() == '1'

    # answer the editor
    page = client.get(status_url)
    page.form['text'] = 'Great, thanks!'
    page.form.submit()

    # the editor should get a notification with the last message
    assert len(os.listdir(client.app.maildir)) == 3

    mail = client.get_email(2)['TextBody']
    assert "I will correct your name" in mail
    assert "Great, thanks!" in mail

    # send a final message from the editor, with no notification
    page = client.get(ticket_url).click("Nachricht senden")
    page.form['text'] = "You're welcome"
    page.form.get('notify').checked = False
    page.form.submit()

    # the user always gets a notification
    assert len(os.listdir(client.app.maildir)) == 4

    # but now, the answering wont create one
    page = client.get(status_url)
    page.form['text'] = 'Can I ask you something else?'
    page.form.submit()

    assert len(os.listdir(client.app.maildir)) == 4

    # though it will still show up in the list
    msgs = extract_messages(client.get(ticket_url))

    assert len(msgs) == 8
    assert "Can I ask you something else?" in msgs[-1]['html']

    # close the ticket
    status_before = client.get(status_url)
    assert "Ticket wurde bereits geschlossen" not in status_before

    page = client.get(ticket_url)
    page.click("Ticket abschliessen")

    # we should no longer be able to send messages
    page = client.get(status_url)
    assert len(page.forms) == 1

    status_before.form['text'] = 'Foo'
    page = status_before.form.submit()

    assert "Ticket wurde bereits geschlossen" in page

    # verify the same for the editor
    page = client.get(ticket_url)
    assert "Zu geschlossenen Tickets können keine Nachrichten" in page

    page = client.get(ticket_url + '/message-to-submitter')
    page.form['text'] = 'One more thing'
    page = page.form.submit()

    assert "Ticket wurde bereits geschlossen" in page


def test_disable_tickets(client: Client) -> None:
    client.login_admin()

    # add form
    manage = client.get('/forms/new')
    manage.form['title'] = 'newsletter'
    manage.form['definition'] = 'E-Mail *= @@@'
    manage = manage.form.submit()

    # add user group
    manage = client.get('/usergroups/new')
    manage.form['name'] = 'Group'
    manage.form['users'].select_multiple(texts=['admin@example.org'])
    manage.form['ticket_permissions'].select_multiple(value=['FRM'])
    manage = manage.form.submit()

    client.logout()

    # open a ticket
    page = client.get('/form/newsletter')
    page.form['e_mail'] = 'hans.maulwurf@simpsons.com'
    page = page.form.submit().follow().form.submit().follow()
    ticket_number = page.pyquery('.ticket-number').text()
    assert ticket_number.startswith('FRM-')

    # check visibility
    client.login_editor()
    page = client.get('/tickets/ALL/open')
    assert ticket_number in page
    assert 'hans.maulwurf@simpsons.com' not in page.pyquery(
        '.ticket-group').text()
    assert 'Annehmen' not in page

    client.logout()

    client.login_admin()
    page = client.get('/tickets/ALL/open')
    assert ticket_number in page
    assert 'hans.maulwurf@simpsons.com' in page.pyquery('.ticket-group').text()
    assert 'hans.maulwurf@simpsons.com' in page.click('Annehmen').follow()


def test_assign_tickets(client: Client) -> None:
    client.login_admin()

    # add form
    manage = client.get('/forms/new')
    manage.form['title'] = 'newsletter'
    manage.form['definition'] = 'E-Mail *= @@@'
    manage = manage.form.submit()

    client.logout()

    # open a ticket
    page = client.get('/form/newsletter')
    page.form['e_mail'] = 'hans.maulwurf@simpsons.com'
    page = page.form.submit().follow().form.submit().follow()
    ticket_number = page.pyquery('.ticket-number').text()
    assert ticket_number.startswith('FRM-')

    # assign ticket
    client.login_admin()

    manage = client.get('/tickets/ALL/open').click(ticket_number)
    manage = manage.click('E-Mails deaktivieren').follow()
    manage = manage.click('Ticket zuweisen')
    manage.form['user'].select(text='editor@example.org')
    page = manage.form.submit().follow()
    # test timeline
    timeline_messages = get_data_feed_messages(page)
    assert len(timeline_messages) == 3
    assert 'Ticket eröffnet.' in timeline_messages[0]['html']
    assert 'Ticket E-Mails deaktiviert.' in timeline_messages[1]['html']
    assert 'Ticket zugewiesen' in timeline_messages[2]['html']

    client.logout()

    # check visibility
    client.login_editor()

    page = client.get('/').click('Meine Tickets')
    page = page.click(ticket_number)
    assert "Ticket zugewiesen" in page
    assert "(editor@example.org)" in page

    # check mail
    assert len(os.listdir(client.app.maildir)) == 2
    message = client.get_email(1)
    assert message['Subject'] == (
        f'{ticket_number} / newsletter: Sie haben ein neues Ticket'
    )
    assert message['To'] == 'editor@example.org'


def test_bcc_field_in_ticket_message(client: Client) -> None:
    anon = client.spawn()
    editor = client.spawn()

    client.login_admin()
    form_page = client.get('/forms/new')
    form_page.form['title'] = "Newsletter"
    form_page.form['definition'] = "E-Mail *= @@@"
    form_page.form.submit()

    form_page = anon.get('/form/newsletter')
    form_page.form['e_mail'] = 'anonymer-user@example.ch'
    form_page.form.submit().follow().form.submit().follow()

    tickets_page = client.get('/tickets/ALL/open')
    ticket_page = tickets_page.click('Annehmen').follow()
    ticket_url = ticket_page.request.url

    page = client.get(ticket_url).click("Nachricht senden")
    page.form['text'] = "'Bcc' — the photo-bomber of the email world."
    page.form['email_bcc'] = ['editor@example.org']
    page.form.submit()

    message = client.get_email(1, flush_queue=True)

    assert 'Ihr Ticket hat eine neue Nachricht' in message['Subject']
    assert message['Bcc'] == 'editor@example.org'

    def extract_link(text: str) -> str | None:
        pattern = r'http://localhost/ticket/FRM/[a-zA-Z0-9]+/status'
        match = re.search(pattern, text)
        return match.group(0) if match else None

    body = message['TextBody']
    assert "'Bcc' — the photo-bomber of the email world." in body
    status_link = extract_link(body)
    assert status_link is not None

    editor.login_editor()
    status_page = editor.get(status_link)
    assert 'fügen Sie der Anfrage eine Nachricht hinzu' in status_page.text

    # test the reply feature now
    msg = 'Hello from the other side, or should I say, Bcc-side?'
    status_page.form['text'] = msg
    status_page.form.submit().follow()

    # the most recent message would be rendered, but requires js.
    # so we go the other way and check the db.
    last_msg = MessageCollection(
        client.app.session(),
        load='newer-first',
        limit=1
    ).query().first()
    assert last_msg is not None
    assert last_msg.text == msg
    #  Note that if the person in email CC field replies using the link to add
    #  a TicketChatMessage, we have to adjust the owner of the message,
    #  because the message is now actually from that person. Therefore below
    #  assertion has to be False
    assert not last_msg.owner == 'anonymer-user@example.ch'
    assert last_msg.owner == 'editor@example.org'

    # test invalid email
    page = client.get(ticket_url).click("Nachricht senden")
    page.form['text'] = "'Bcc' — the photo-bomber of the email world."
    with pytest.raises(ValueError):
        page.form['email_bcc'] = ['not_an_email']

    # test multiple BCC
    page.form['email_bcc'] = [
        'editor@example.org',
        'member@example.org'
    ]
    page.form.submit()

    message = client.get_email(1, flush_queue=True)
    assert 'Ihr Ticket hat eine neue Nachricht' in message['Subject']
    assert 'editor@example.org' in message['Bcc']
    assert 'member@example.org' in message['Bcc']


def test_email_attachment_in_ticket_message(client: Client) -> None:

    client.login_admin()

    form_page = client.get('/forms/new')
    form_page.form['title'] = "Newsletter"
    form_page.form['definition'] = "E-Mail *= @@@"
    form_page.form.submit()

    anon = client.spawn()
    form_page = anon.get('/form/newsletter')
    form_page.form['e_mail'] = 'anonymous-user@example.com'
    form_page.form.submit().follow().form.submit().follow()

    client.login_admin()
    tickets_page = client.get('/tickets/ALL/open')
    ticket_page = tickets_page.click('Annehmen').follow()
    ticket_url = ticket_page.request.url

    page = client.get(ticket_url).click("Nachricht senden")
    # create both BCC and attachment
    page.form['text'] = "Attachments make emails heavy."
    page.form['email_bcc'] = ['editor@example.org']
    page.form['email_attachment'] = Upload(
        'Test.txt', b'attached', 'text/plain')
    page.form.submit()

    client.login_editor()
    message = client.get_email(1)

    assert 'Ihr Ticket hat eine neue Nachricht' in message['Subject']

    assert 'editor@example.org' in message['Bcc']
    msg = message['Attachments'][0]
    assert 'Test.txt' in msg.values()
    decoded_content = base64.b64decode(msg['Content'])
    assert decoded_content == b'attached'


def test_hide_personal_mail_in_tickets(client: Client) -> None:
    admin = client
    client.login_admin()
    anon = client.spawn()

    page = admin.get('/ticket-settings')
    page.form['hide_personal_email'] = True
    page.form['general_email'] = 'info@organisation.org'
    page.form.submit()

    page = admin.get('/forms/new')
    page.form['title'] = 'Test'
    page.form.submit()

    page = anon.get('/form/test')
    page.form['e_mail'] = 'anon@example.org'
    anon_ticketinfo = page.form.submit().follow().form.submit().follow()

    admin_ticketinfo = admin.get('/tickets/ALL/open').click(
        'Annehmen').follow()
    assert 'admin@example.org' in admin_ticketinfo
    assert 'info@organisation.org' not in admin_ticketinfo

    # Admin sends message
    page = admin_ticketinfo.click('Nachricht senden')
    page.form['text'] = 'Admin message'
    page.form.submit().follow()

    # Anon sends message
    anon_ticketinfo.form['text'] = 'Anon message'
    anon_ticketinfo.form.submit().follow()

    assert len(os.listdir(client.app.maildir)) == 3
    mails = list()
    for i in range(3):
        mails.append(client.get_email(i))
    mails = sorted(mails, key=lambda d: d['To'])

    # Admin sees their own email
    assert 'admin@example' in mails[0]['TextBody']
    assert 'info@organisation' not in mails[0]['TextBody']
    assert 'anon@example' in mails[0]['TextBody']

    # Anon only sees general mail in mail and ticket status
    messsage = mails[1]['TextBody']
    ticket_status = re.search(r'Anfragestatus überprüfen\]\(([^\)]+)',  # type: ignore[union-attr]
                              messsage).group(1)
    anon_ticketinfo = anon.get(ticket_status)
    assert 'info@organisation.org' in anon_ticketinfo
    assert 'anon@example.org' not in anon_ticketinfo
    assert 'admin@example.org' not in anon_ticketinfo

    assert 'info@organisation.org' in mails[2]['TextBody']
    assert 'admin@example' not in mails[2]['TextBody']


@freeze_time("2015-08-28", tick=True)
def test_my_tickets_view(client: Client) -> None:
    admin = client.spawn()
    admin.login_admin()

    # create a form
    form_page = admin.get('/forms/new')
    form_page.form['title'] = "Newsletter"
    form_page.form['definition'] = "E-Mail *= @@@"
    form_page = form_page.form.submit()

    # create a submission
    form_page = client.get('/form/newsletter')
    form_page.form['e_mail'] = 'info@seantis.ch'
    status_page = form_page.form.submit().follow().form.submit().follow()

    # by default this view is disabled
    client.get('/tickets/ALL/all/my-tickets', status=404)

    # let's enable it
    settings = admin.get('/').click('Module aktivieren/deaktivieren')
    settings.form['citizen_login_enabled'].checked = True
    settings.form.submit().follow()

    # now we don't have access yet
    login = client.get('/tickets/ALL/all/my-tickets').follow()
    login.form['email'] = 'info@seantis.ch'
    confirm = login.form.submit().follow()
    assert len(os.listdir(client.app.maildir)) == 2
    message = client.get_email(1)['TextBody']
    token = re.search(r'&token=([^)]+)', message).group(1)  # type: ignore[union-attr]
    confirm.form['token'] = token
    tickets = confirm.form.submit().follow()
    assert tickets.request.path_qs == '/tickets/ALL/all/my-tickets'
    assert 'Offen' in tickets

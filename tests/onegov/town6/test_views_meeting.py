import io
import json
import zipfile
from datetime import datetime, timedelta

from freezegun import freeze_time
from markupsafe import Markup
from onegov.org.models.meeting import Meeting
from onegov.org.models.meeting_item import MeetingItem
from onegov.org.models.political_business import PoliticalBusiness
from sedate import utcnow
from tests.shared.utils import create_image
from transaction import commit
from webtest import Upload
from uuid import uuid4


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .conftest import Client


def test_meeting_hides_scheduled_political_businesses(client: Client) -> None:
    client.app.org.ris_enabled = True
    meeting_id = uuid4()
    meeting = Meeting(
        id=meeting_id,
        title='Public Meeting',
        start_datetime=utcnow(),
        address=Markup('Town Hall'),
    )
    business = PoliticalBusiness(
        title='Scheduled Business',
        political_business_type='motion',
        status='pendent_legislative',
        publication_start=utcnow() + timedelta(hours=1),
    )
    business.meta = {'self_id': 'scheduled-business'}
    meeting.meeting_items = [
        MeetingItem(
            title='Linked scheduled item',
            number='1',
            political_business=business,
            meeting=meeting,
        ),
        MeetingItem(
            title='Imported scheduled item',
            number='2',
            political_business_link_id='scheduled-business',
            meeting=meeting,
        ),
    ]
    client.app.session().add(meeting)
    commit()

    page = client.get(f'/meeting/{meeting_id.hex}')
    assert 'Linked scheduled item' not in page
    assert 'Imported scheduled item' not in page


def test_meetings(client: Client) -> None:
    client.login_admin().follow()

    # ris views not enabled
    assert client.get('/meetings', status=404)
    assert client.get('/meetings/new', status=404)

    # enable ris
    settings = client.get('/module-activation-settings')
    settings.form['ris_enabled'] = True
    settings.form.submit()

    with freeze_time("2025-09-08 8:00"):
        page = client.get('/meetings')
        assert 'Sitzungen' in page
        assert 'Noch keine Sitzungen definiert' in page
        assert 'Nächste Sitzung' not in page

        # filters
        assert 'Vergangene Sitzungen' in page
        assert 'Künftige Sitzungen' in page

        # add meeting
        new = page.click('Sitzung', index=0)
        new.form['title'] = 'Test Meeting'
        new.form['address'] = 'Town Hall'
        new.form['start_datetime'] = datetime.now() + timedelta(days=1)
        meeting = new.form.submit().follow()
        assert 'Test Meeting' in meeting
        assert 'Es wurden noch keine Traktanden erfasst' in meeting
        assert 'Town Hall' in meeting

        page = client.get('/meetings')
        assert 'Test Meeting' in page

        # edit meeting
        edit = meeting.click('Bearbeiten')
        edit.form['start_datetime'] = '2025-10-01 13:00'
        edit.form['audio_link'] = 'https://audio.example.com/meeting.mp3'
        edit.form['video_link'] = 'https://video.example.com/meeting.mp4'
        meeting = edit.form.submit().follow()

        assert 'Test Meeting' in meeting
        assert 'Es wurden noch keine Traktanden erfasst' in meeting
        assert 'Town Hall' in meeting
        assert '01.10.2025 13:00' in meeting
        assert 'Links' in meeting
        assert 'https://audio.example.com/meeting.mp3' in meeting
        assert 'https://video.example.com/meeting.mp4' in meeting

        page = client.get('/meetings')
        assert 'Test Meeting' in page
        assert '01.10.2025 13:00' in page
        assert 'Nächste Sitzung' in page

        # add doc to meeting
        edit = meeting.click('Bearbeiten')
        edit.form.set('files', [
            Upload('flyer.jpg', create_image().read())], -1)
        meeting = edit.form.submit().follow()

        assert 'Test Meeting' in meeting
        assert 'Dokumente' in meeting
        assert 'flyer.jpg' in meeting

        # test meeting items
        edit = meeting.click('Bearbeiten')
        edit.form['start_datetime'] = '2025-10-01 14:00'
        edit.form['meeting_items'] = json.dumps({  # many field
            'values': [{
                'number': '0.1',
                'title': 'Intro',
                'agenda_item': ''
            }]
        })
        meeting = edit.form.submit().follow()

        assert 'Test Meeting' in meeting
        assert 'Es wurden noch keine Traktanden erfasst' not in meeting
        assert 'Town Hall' in meeting
        assert '01.10.2025 14:00' in meeting
        assert 'Links' in meeting
        assert 'https://audio.example.com/meeting.mp3' in meeting
        assert 'https://video.example.com/meeting.mp4' in meeting
        assert '0.1'
        assert 'Intro' in meeting

        # test export view
        export = meeting.click('Export')
        assert 'Sitzungsdokumente exportieren' in export
        response = export.form.submit()
        assert response.status_code == 200
        assert response.content_type == 'application/zip'
        assert response.content_disposition == (
            'attachment; filename="Test Meeting 01.10.2025.zip"')
        with zipfile.ZipFile(io.BytesIO(response.body), 'r') as zf:
            file_list = zf.namelist()
            # Verify that meeting and political business documents are stored
            # in their respective folders
            assert 'Test Meeting 01.10.2025/flyer.jpg' in file_list

        # delete meeting
        meeting.click('Löschen')
        assert 'Noch keine Sitzungen definiert' in client.get('/meetings')


def test_imported_business_links_without_agenda(client: Client) -> None:
    client.app.org.ris_enabled = True
    meeting_id = uuid4()
    meeting = Meeting(
        id=meeting_id,
        title='Source Meeting',
        start_datetime=utcnow(),
        address=Markup('<p>Aula Zentrum</p>'),
        description=Markup('<p>Die Sitzung ist öffentlich.</p>'),
        meta={'meeting_id': '20', 'ogi_business_ids': ['10', '11']},
    )
    business = PoliticalBusiness(
        id=uuid4(),
        title='Source Protocol',
        political_business_type='protocol',
        meta={'self_id': '10', 'ogi_meeting_ids': ['20']},
    )
    business.brief_minutes = '<p>Bericht <strong>Inhalt</strong></p>'
    hidden = PoliticalBusiness(
        title='Hidden Protocol',
        political_business_type='protocol',
        publication_start=utcnow() + timedelta(hours=1),
        meta={'self_id': '11', 'ogi_meeting_ids': ['20']},
    )
    client.app.session().add_all([meeting, business, hidden])
    commit()
    page = client.get(f'/meeting/{meeting_id.hex}')
    assert 'Hidden Protocol' not in page
    assert '<p>Aula Zentrum</p>' in page
    assert '<p>Die Sitzung ist öffentlich.</p>' in page
    page = page.click('Source Protocol')
    assert '<strong>Inhalt</strong>' in page
    page = page.click('Source Meeting')
    assert 'Source Protocol' in page
    assert not client.app.session().query(MeetingItem).count()


def test_agenda_links_multiple_businesses(client: Client) -> None:
    client.app.org.ris_enabled = True
    meeting_id = uuid4()
    meeting = Meeting(
        id=meeting_id,
        title='Multiple Business Meeting',
        start_datetime=utcnow(),
        address=Markup('Aula'),
    )
    first = PoliticalBusiness(
        title='Public Proposal', political_business_type='motion'
    )
    second = PoliticalBusiness(
        title='Public Decision', political_business_type='decision'
    )
    hidden = PoliticalBusiness(
        title='Hidden Proposal',
        political_business_type='motion',
        publication_start=utcnow() + timedelta(hours=1),
    )
    meeting.meeting_items.append(
        MeetingItem(
            title='Agenda item',
            number='01',
            political_business=hidden,
            political_businesses=[hidden, first, second],
        )
    )
    client.app.session().add(meeting)
    commit()
    page = client.get(f'/meeting/{meeting_id.hex}')
    assert 'Hidden Proposal' not in page
    page = page.click('Public Decision')
    page = page.click('Multiple Business Meeting')
    page = page.click('Agenda item')
    assert 'Public Proposal' in page

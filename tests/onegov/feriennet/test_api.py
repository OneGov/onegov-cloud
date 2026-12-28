import pytest
import transaction

from datetime import timedelta
from markupsafe import Markup
from onegov.directory import DirectoryCollection, DirectoryConfiguration
from onegov.event import EventCollection
from onegov.form import FormCollection
from onegov.form.parser import ParsedForm
from onegov.org.models.meeting import Meeting
from onegov.org.models.political_business import PoliticalBusiness
from onegov.page import PageCollection
from onegov.people import Person
from sedate import utcnow


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable
    from onegov.org.models import ExtendedDirectory
    from tests.shared.client import ExtendedResponse
    from .conftest import Client, TestApp

    ContentFactory = Callable[[TestApp], tuple[str, dict[str, str]]]


ACCESSES = ('public', 'private', 'secret')
HIDDEN_ACCESSES = ('private', 'secret')


def marker(access: str) -> str:
    return f'{access.capitalize()} Feriennet API Marker'


def add_forms(app: TestApp) -> tuple[str, dict[str, str]]:
    forms = FormCollection(app.session()).definitions
    paths = {}
    for access in ACCESSES:
        form = forms.add(
            marker(access),
            parsed=ParsedForm.from_formcode('E-Mail *= @@@'),
            type='custom',
            meta={'access': access},
        )
        paths[access] = f'/api/forms/{form.name}'
    return '/api/forms', paths


def add_news(app: TestApp) -> tuple[str, dict[str, str]]:
    pages = PageCollection(app.session())
    root = pages.by_path('/news/')
    assert root is not None
    paths = {}
    for access in ACCESSES:
        news = pages.add(
            root,
            title=marker(access),
            type='news',
            meta={'access': access},
        )
        paths[access] = f'/api/news/{news.id}'
    return '/api/news', paths


def add_topics(app: TestApp) -> tuple[str, dict[str, str]]:
    pages = PageCollection(app.session())
    paths = {}
    for access in ACCESSES:
        topic = pages.add_root(
            marker(access),
            type='topic',
            meta={'access': access},
        )
        paths[access] = f'/api/topics/{topic.id}'
    return '/api/topics', paths


def add_events(app: TestApp) -> tuple[str, dict[str, str]]:
    events = EventCollection(app.session())
    start = utcnow() + timedelta(days=7)
    paths = {}
    for access in ACCESSES:
        event = events.add(
            title=marker(access),
            start=start,
            end=start + timedelta(hours=2),
            timezone='Europe/Zurich',
            meta={'access': access},
        )
        event.submit()
        event.publish()
        app.session().flush()
        paths[access] = f'/api/events/{event.occurrences[0].id.hex}'
    return '/api/events', paths


def add_resources(app: TestApp) -> tuple[str, dict[str, str]]:
    paths = {}
    for access in ACCESSES:
        resource = app.libres_resources.add(
            title=marker(access),
            timezone='Europe/Zurich',
            type='room',
            meta={'access': access},
        )
        paths[access] = f'/api/resources/{resource.id.hex}'
    return '/api/resources', paths


def add_directory_entries(app: TestApp) -> tuple[str, dict[str, str]]:
    directory: ExtendedDirectory = DirectoryCollection(
        app.session(), type='extended'
    ).add(
        title='Clubs',
        structure='Name *= ___',
        configuration=DirectoryConfiguration(title='[Name]', order=['Name']),
    )
    paths = {}
    for access in ACCESSES:
        entry = directory.add(values={'name': marker(access)})
        entry.access = access
        paths[access] = f'/api/{directory.name}/{entry.id.hex}'
    return f'/api/{directory.name}', paths


def add_meetings(app: TestApp) -> tuple[str, dict[str, str]]:
    app.org.ris_enabled = True
    session = app.session()
    paths = {}
    for access in ACCESSES:
        meeting = Meeting(
            title=marker(access),
            start_datetime=utcnow(),
            address='Town Hall',
        )
        meeting.access = access
        session.add(meeting)
        session.flush()
        paths[access] = f'/api/meetings/{meeting.id.hex}'
    return '/api/meetings', paths


def add_political_businesses(app: TestApp) -> tuple[str, dict[str, str]]:
    app.org.ris_enabled = True
    session = app.session()
    paths = {}
    for ix, access in enumerate(ACCESSES):
        business = PoliticalBusiness(
            title=marker(access),
            number=f'2024.{ix:03d}',
            political_business_type='motion',
            status='pendent_legislative',
        )
        business.access = access
        session.add(business)
        session.flush()
        paths[access] = f'/api/political_businesses/{business.id.hex}'
    return '/api/political_businesses', paths


CONTENT_FACTORIES: dict[str, ContentFactory] = {
    'forms': add_forms,
    'news': add_news,
    'topics': add_topics,
    'events': add_events,
    'resources': add_resources,
    'directories': add_directory_entries,
    'meetings': add_meetings,
    'political_businesses': add_political_businesses,
}


def setup_content(client: Client, endpoint: str) -> tuple[str, dict[str, str]]:
    collection_path, item_paths = CONTENT_FACTORIES[endpoint](client.app)
    transaction.commit()
    return f'{collection_path}?page_size=100', item_paths


def item_values(response: ExtendedResponse) -> set[str]:
    return {
        entry['value']
        for item in response.json['collection']['items']
        for entry in item['data']
        if isinstance(entry['value'], str)
    }


@pytest.mark.parametrize('endpoint', CONTENT_FACTORIES)
@pytest.mark.parametrize('role', ('anonymous', 'editor'))
def test_api_hides_private_content(
    client: Client, endpoint: str, role: str
) -> None:

    collection_path, item_paths = setup_content(client, endpoint)
    if role == 'editor':
        client.login_editor()

    response = client.get(collection_path)
    assert marker('public') in item_values(response)
    for access in HIDDEN_ACCESSES:
        assert marker(access) not in response.text
        assert item_paths[access] not in response.text

    client.get(item_paths['public'], status=200)
    for access in HIDDEN_ACCESSES:
        client.get(item_paths[access], status=404)


@pytest.mark.parametrize('endpoint', CONTENT_FACTORIES)
def test_api_shows_private_content_to_admins(
    client: Client, endpoint: str
) -> None:

    collection_path, item_paths = setup_content(client, endpoint)
    client.login_admin()

    values = item_values(client.get(collection_path))
    for access in ACCESSES:
        assert marker(access) in values
        client.get(item_paths[access], status=200)


@pytest.mark.parametrize(
    'endpoint',
    ('forms', 'events', 'resources', 'meetings', 'political_businesses'),
)
def test_api_counts_only_visible_content_for_organisers(
    client: Client, endpoint: str
) -> None:

    collection_path, _ = setup_content(client, endpoint)
    client.login_editor()

    collection = client.get(collection_path).json['collection']
    assert collection['total_items_count'] == len(collection['items'])


@pytest.mark.parametrize('role', ('anonymous', 'editor'))
def test_api_people_hides_unpublished_entries(
    client: Client, role: str
) -> None:

    session = client.app.session()
    session.add(Person(first_name='Public', last_name='Person'))
    session.add(
        Person(
            first_name='Scheduled',
            last_name='Person',
            publication_start=utcnow() + timedelta(days=1),
        )
    )
    transaction.commit()
    if role == 'editor':
        client.login_editor()

    collection = client.get('/api/people').json['collection']
    titles = {
        entry['value']
        for item in collection['items']
        for entry in item['data']
        if entry['name'] == 'title'
    }
    assert titles == {'Person Public'}
    assert collection['total_items_count'] == 1


def test_api_private_form_not_disclosed_to_organisers(client: Client) -> None:
    forms = FormCollection(client.app.session()).definitions
    form = forms.add(
        'Private review form',
        parsed=ParsedForm.from_formcode('E-Mail *= @@@'),
        name='private-review-form',
        type='custom',
        meta={'access': 'private'},
    )
    form.text = Markup('<p>confidentialreviewmarker</p>')
    transaction.commit()

    organiser = client.spawn()
    organiser.login_editor()
    organiser.get('/form/private-review-form', status=403)
    organiser.get('/api/forms/private-review-form', status=404)
    response = organiser.get('/api/forms')
    assert 'confidentialreviewmarker' not in response.text
    assert 'Private review form' not in response.text

    admin = client.spawn()
    admin.login_admin()
    assert 'confidentialreviewmarker' in admin.get('/api/forms').text

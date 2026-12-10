from markupsafe import Markup
from onegov.org.models import Topic
from onegov.org.request import OrgRequest
from onegov.org.views.people import get_sub_organisations
from onegov.org.views.people import person_functions_by_organization
from onegov.people import Person
from uuid import UUID


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.orm import Session
    from .conftest import Client, TestOrgApp


def test_people_view(client: Client) -> None:
    client.login_admin()

    # the edit bar link returns here after saving
    people = client.get('/people')
    settings_link = people.pyquery('.edit-bar a.settings-link').attr('href')
    assert settings_link is not None
    assert 'return-to=' in settings_link

    settings = client.get(settings_link)
    settings.form['hidden_people_fields'] = ['academic_title', 'profession']
    settings.form['organisation_hierarchy'] = """
    - Organisation 1:
    """
    assert 'Ungültiges Format.' in settings.form.submit()

    settings.form['organisation_hierarchy'] = """
    - Organisation 1:
      - a
      -
    """
    assert 'Ungültiges Format.' in settings.form.submit()

    settings.form['organisation_hierarchy'] = """
    - Organisation 1
    - Organisation 2:
      - Sub-Organisation 2.1
      - Sub-Organisation 2.2
    """
    saved = settings.form.submit()
    assert saved.headers['Location'].endswith('/people')
    client.logout()

    client.login_editor()

    people = client.get('/people')
    assert people.status_int == 200

    # settings are admin-only, so editors get no link
    assert not people.pyquery('a.settings-link')
    assert client.get(
        '/people-settings', expect_errors=True).status_code == 403

    new_person = people.click('Person', index=1)
    new_person.form['academic_title'] = 'Dr.'
    new_person.form['first_name'] = 'Flash'
    new_person.form['last_name'] = 'Gordon'
    new_person.form['profession'] = 'Hero'
    new_person.form['organisations_multiple'].select_multiple(
        texts=['Organisation 1', 'Organisation 2', '- Sub-Organisation 2.1',
               '- Sub-Organisation 2.2'])
    person = new_person.form.submit().follow()

    assert 'Gordon Flash' in person
    assert 'Dr.' in person
    assert 'Hero' in person
    assert 'Organisation 1' in person
    assert 'Organisation 2 - Sub-Organisation 2.1, Sub' in person

    vcard = person.click('Elektronische Visitenkarte').text
    assert 'FN;CHARSET=utf-8:Dr. Flash Gordon' in vcard
    assert 'N;CHARSET=utf-8:Gordon;Flash;;Dr.;' in vcard

    client.logout()
    people = client.get('/people')
    assert 'Gordon Flash' in people

    person = people.click('Gordon Flash')
    assert 'Gordon Flash' in person
    assert 'Dr.' not in person
    assert 'Hero' not in person

    vcard = person.click('Elektronische Visitenkarte').text
    assert 'FN;CHARSET=utf-8:Flash Gordon' in vcard
    assert 'N;CHARSET=utf-8:Gordon;Flash;;;' in vcard

    client.login_editor()

    person = client.get('/people').click('Gordon Flash')
    edit_person = person.click('Bearbeiten')
    edit_person.form['first_name'] = 'Merciless'
    edit_person.form['last_name'] = 'Ming'
    person = edit_person.form.submit().follow()

    assert 'Ming Merciless' in person

    delete_link = person.pyquery('a.delete-link').attr('ic-delete-from')
    client.delete(delete_link)

    people = client.get('/people')
    assert 'Noch keine Personen erfasst' in people


def test_people_settings_return_to(client: Client) -> None:
    client.login_admin()

    # opening the settings from the people overview remembers the origin,
    # so both the cancel link and a successful save return to the overview
    people = client.get('/people')
    settings = client.get(people.pyquery('a.settings-link').attr('href'))

    cancel_href = settings.pyquery('a.cancel-link').attr('href')
    assert cancel_href is not None and cancel_href.endswith('/people')
    location = settings.form.submit().location
    assert location is not None and location.endswith('/people')

    # opening it directly (no origin) falls back to the settings index
    settings = client.get('/people-settings')
    cancel_href = settings.pyquery('a.cancel-link').attr('href')
    assert cancel_href is not None and cancel_href.endswith('/settings')
    location = settings.form.submit().location
    assert location is not None and location.endswith('/settings')


def test_with_people(client: Client) -> None:
    client.login_editor()

    people = client.get('/people')

    new_person = people.click('Person', index=1)
    new_person.form['first_name'] = 'Flash'
    new_person.form['last_name'] = 'Gordon'
    new_person.form.submit()

    new_person = people.click('Person', index=1)
    new_person.form['first_name'] = 'Merciless'
    new_person.form['last_name'] = 'Ming'
    new_person.form.submit()

    new_page = client.get('/topics/organisation').click('Thema')

    assert 'Gordon Flash' in new_page
    assert 'Ming Merciless' in new_page

    gordon = client.app.session().query(Person) \
        .filter(Person.last_name == 'Gordon') \
        .one()

    new_page.form['title'] = 'About Flash'
    new_page.form['people-0-person'] = gordon.id.hex
    new_page.form['people-0-context_specific_function'] = 'Astronaut'
    new_page.form['people-0-display_function_in_person_directory'] = True
    edit_page = new_page.form.submit().follow().click('Bearbeiten')

    assert edit_page.form['people-0-person'].value == gordon.id.hex
    assert edit_page.form['people-0-context_specific_function'].value == (
           'Astronaut')

    assert edit_page.form['people-1-person'].value == ''
    assert edit_page.form['people-1-context_specific_function'].value == ''


def test_people_view_organisation_filter(client: Client) -> None:
    org_1 = 'The Nexus'
    sub_org_11 = 'Nexus Innovators'
    sub_org_12 = 'Nexus Guardians'
    sub_org_13 = 'Nexus Diplomats'
    org_2 = 'The Vanguard'
    sub_org_21 = 'Vanguard Tech'
    sub_org_22 = 'Vanguard Capital'

    client.login_admin()
    settings = client.get('/people-settings')
    settings.form['organisation_hierarchy'] = f"""
    - {org_1}:
      - {sub_org_11}
      - {sub_org_12}
      - {sub_org_13}
    - {org_2}:
      - {sub_org_21}
      - {sub_org_22}
    """
    settings.form.submit()
    client.logout()


    client.login_editor()

    def add_person(
        first_name: str,
        last_name: str,
        function: str,
        org: str,
        sub_org: str
    ) -> None:
        people = client.get('/people')
        new_person = people.click('Person', index=1)
        new_person.form['first_name'] = first_name
        new_person.form['last_name'] = last_name
        new_person.form['function'] = function
        new_person.form['organisations_multiple'].select_multiple(
        texts=[org, f'- {sub_org}'] if sub_org else [org])
        new_person.form.submit()

    add_person('Aria', 'Chen',
               'brilliant robotics engineer and team leader',
               org_1, sub_org_11)
    add_person('Max', 'Holloway',
               'young prodigy in artificial intelligence',
               org_1, sub_org_11)
    add_person('Olivia', 'Greenwood',
               'leading climate scientists', org_1, sub_org_12)
    add_person('Sofia', 'Mendoza',
               'charismatic public speaker', org_1, sub_org_12)
    add_person('James', 'Thornton',
               'seasoned diplomat', org_1, sub_org_13)
    add_person('Zack', 'Torres',
               'tech-savvy intern, eager to learn from all divisions',
               org_1, '')
    add_person('John', 'Doe', 'CEO and tech mogul',
               org_2, sub_org_21)
    add_person('Victoria', 'Smith',
               'Shrewd investment banker and division head',
               org_2, sub_org_22)

    # no filter
    people = client.get('/people')
    assert 'Chen Aria' in people
    assert 'Holloway Max' in people
    assert 'Greenwood Olivia' in people
    assert 'Mendoza Sofia' in people
    assert 'Thornton James' in people
    assert 'Torres Zack' in people
    assert 'Doe John' in people
    assert 'Smith Victoria' in people

    # filter for organization 'Nexus'
    people = client.get('/people?organisation=The+Nexus')
    assert 'Chen Aria' in people
    assert 'Holloway Max' in people
    assert 'Greenwood Olivia' in people
    assert 'Mendoza Sofia' in people
    assert 'Thornton James' in people
    assert 'Torres Zack' in people
    assert 'Doe John' not in people
    assert 'Smith Victoria' not in people

    # filter for sub organization 'Innovators'
    people = client.get('/people?organisation=The+Nexus&sub_organisation'
                        '=Nexus+Innovators')
    assert 'Chen Aria' in people
    assert 'Holloway Max' in people
    assert 'Greenwood Olivia' not in people
    assert 'Mendoza Sofia' not in people
    assert 'Thornton James' not in people
    assert 'Torres Zack' not in people
    assert 'Doe John' not in people
    assert 'Smith Victoria' not in people

    # filter for sub organization 'Guardians'
    people = client.get('/people?organisation=The+Nexus&sub_organisation'
                        '=Nexus+Guardians')
    assert 'Chen Aria' not in people
    assert 'Holloway Max' not in people
    assert 'Greenwood Olivia' in people
    assert 'Mendoza Sofia' in people
    assert 'Thornton James' not in people
    assert 'Torres Zack' not in people
    assert 'Doe John' not in people
    assert 'Smith Victoria' not in people

    # filter for sub organization 'Diplomats'
    people = client.get('/people?organisation=The+Nexus&sub_organisation'
                        '=Nexus+Diplomats')
    assert 'Chen Aria' not in people
    assert 'Holloway Max' not in people
    assert 'Greenwood Olivia' not in people
    assert 'Mendoza Sofia' not in people
    assert 'Thornton James' in people
    assert 'Torres Zack' not in people
    assert 'Doe John' not in people
    assert 'Smith Victoria' not in people

    # filter for organization 'The Vanguard'
    people = client.get('/people?organisation=The+Vanguard')
    assert 'Chen Aria' not in people
    assert 'Holloway Max' not in people
    assert 'Greenwood Olivia' not in people
    assert 'Mendoza Sofia' not in people
    assert 'Thornton James' not in people
    assert 'Torres Zack' not in people
    assert 'Doe John' in people
    assert 'Smith Victoria' in people

    # filter for sub organization 'Vanguard Tech'
    people = client.get('/people?organisation=The+Vanguard&sub_organisation'
                        '=Vanguard+Tech')
    assert 'Chen Aria' not in people
    assert 'Holloway Max' not in people
    assert 'Greenwood Olivia' not in people
    assert 'Mendoza Sofia' not in people
    assert 'Thornton James' not in people
    assert 'Torres Zack' not in people
    assert 'Doe John' in people
    assert 'Smith Victoria' not in people

    # filter for sub organization 'Vanguard Capital'
    people = client.get('/people?organisation=The+Vanguard&sub_organisation'
                        '=Vanguard+Capital')
    assert 'Chen Aria' not in people
    assert 'Holloway Max' not in people
    assert 'Greenwood Olivia' not in people
    assert 'Mendoza Sofia' not in people
    assert 'Thornton James' not in people
    assert 'Torres Zack' not in people
    assert 'Doe John' not in people
    assert 'Smith Victoria' in people

    # mix filters - no results
    people = client.get('/people?organisation=The+Vanguard&sub_organisation'
                        '=The+Innovators')
    assert 'Keine Personen für aktuelle Filterauswahl gefunden' in people

    # test select options
    people = client.get('/people')
    assert 'The Nexus' in people
    assert 'The Vanguard' in people
    assert 'Nexus Innovators' in people
    assert 'Nexus Guardians' in people
    assert 'Nexus Diplomats' in people
    assert 'Vanguard Tech' in people
    assert 'Vanguard Capital' in people

    people = client.get('/people?organisation=The+Nexus')
    assert 'The Nexus' in people
    assert 'The Vanguard' in people
    assert 'Nexus Innovators' in people
    assert 'Nexus Guardians' in people
    assert 'Nexus Diplomats' in people
    assert 'Vanguard Tech' not in people
    assert 'Vanguard Capital' not in people

    people = client.get('/people?organisation=The+Vanguard')
    assert 'The Nexus' in people
    assert 'The Vanguard' in people
    assert 'Nexus Innovators' not in people
    assert 'Nexus Guardians' not in people
    assert 'Nexus Diplomats' not in people
    assert 'Vanguard Tech' in people
    assert 'Vanguard Capital' in people


def test_people_view_search(client_with_fts: Client) -> None:
    client = client_with_fts
    client.login_admin()
    settings = client.get('/people-settings')
    settings.form['organisation_hierarchy'] = """
    - Nexus Org:
      - Nexus Innovators
      - Nexus Guardians
    """
    settings.form.submit()
    client.login_editor()

    def add_person(
        first_name: str,
        last_name: str,
        function: str,
        orgs: list[str] | None = None,
    ) -> None:
        page = client.get('/people')
        new = page.click('Person', index=1)
        new.form['first_name'] = first_name
        new.form['last_name'] = last_name
        new.form['function'] = function
        if orgs:
            new.form['organisations_multiple'].select_multiple(texts=orgs)
        new.form.submit()

    add_person('Aria', 'Chen', 'robotics engineer',
               ['Nexus Org', '- Nexus Innovators'])
    add_person('Max', 'Holloway', 'artificial intelligence expert',
               ['Nexus Org', '- Nexus Innovators'])
    add_person('Olivia', 'Greenwood', 'climate scientist',
               ['Nexus Org', '- Nexus Guardians'])

    # search by last name — no org filter
    people = client.get('/people?search=Chen')
    assert 'Chen Aria' in people
    assert 'Holloway Max' not in people
    assert 'Greenwood Olivia' not in people

    # search by first name — no org filter
    people = client.get('/people?search=Olivia')
    assert 'Chen Aria' not in people
    assert 'Holloway Max' not in people
    assert 'Greenwood Olivia' in people

    # search by function — no org filter
    people = client.get('/people?search=artificial')
    assert 'Chen Aria' not in people
    assert 'Holloway Max' in people
    assert 'Greenwood Olivia' not in people

    # search with no results shows filter message, not "no people yet"
    people = client.get('/people?search=Klingon')
    assert 'Chen Aria' not in people
    assert 'Noch keine Personen erfasst' not in people
    assert 'Keine Personen für aktuelle Filterauswahl gefunden' in people

    # search combined with org filter — narrows within the sub-org
    people = client.get(
        '/people?organisation=Nexus+Org'
        '&sub_organisation=Nexus+Innovators&search=artificial'
    )
    assert 'Holloway Max' in people
    assert 'Chen Aria' not in people
    assert 'Greenwood Olivia' not in people

    # search combined with org filter — no match
    people = client.get(
        '/people?organisation=Nexus+Org'
        '&sub_organisation=Nexus+Guardians&search=artificial'
    )
    assert 'Holloway Max' not in people
    assert 'Keine Personen für aktuelle Filterauswahl gefunden' in people

    # a malicious search term that produces an over-complex tsquery must
    # not result in a visible error
    people = client.get(
        '/people?search=----------------------------------Aria'
    )
    assert people.status_code == 200
    assert 'Chen Aria' not in people


def test_people_view_search_disabled(client: Client) -> None:
    # not using `client_with_fts`
    assert client.app.fts_search_enabled is False
    client.login_editor()

    page = client.get('/people')
    new = page.click('Person', index=1)
    new.form['first_name'] = 'Aria'
    new.form['last_name'] = 'Chen'
    new.form.submit()

    new = client.get('/people').click('Person', index=1)
    new.form['first_name'] = 'Max'
    new.form['last_name'] = 'Holloway'
    new.form.submit()

    # search input is not rendered when FTS is disabled
    people = client.get('/people')
    assert 'type="search"' not in people

    # search param is ignored — all people still returned
    people = client.get('/people?search=Chen')
    assert 'Chen Aria' in people
    assert 'Holloway Max' in people


def test_delete_linked_person_issue_149(client: Client) -> None:
    client.login_editor()

    people = client.get('/people')

    new_person = people.click('Person', index=1)
    new_person.form['first_name'] = 'Flash'
    new_person.form['last_name'] = 'Gordon'
    new_person.form.submit()

    gordon = (
        client.app.session().query(Person)
        .filter(Person.last_name == 'Gordon')
        .one()
    )

    new_page = client.get('/topics/organisation').click('Thema')
    new_page.form['title'] = 'About Flash'
    new_page.form['people-0-person'] = gordon.id.hex
    new_page.form['people-0-context_specific_function'] = 'Astronaut'
    new_page.form['people-0-display_function_in_person_directory'] = True
    edit_page = new_page.form.submit().follow().click('Bearbeiten')

    person = client.get('/people').click('Gordon Flash')
    delete_link = person.pyquery('a.delete-link').attr('ic-delete-from')
    client.delete(delete_link)

    # this used to throw an error before issue 149 was fixed
    edit_page.form.submit().follow()


def test_get_sub_organisations_none_value() -> None:
    # a top-level org written as "Org:" in the hierarchy yields a None value
    assert get_sub_organisations(['A', {'B': None}, {'C': ['c1']}]) == ['c1']


def test_context_specific_function(
    session: Session,
    org_app: TestOrgApp
) -> None:

    organizations = ["Forum der Ortsparteien und Quartiervereine", "Urnenbüro"]
    context_specific_functions = [
        "Präsidentin Urnenbüro",
        "Mitglied Forum der Ortsparteien und Quartiervereine"
    ]

    person = Person(
        id=UUID("fa471984-7bf3-41ce-a336-0d01a08cd6ba"),
        first_name="Klara",
        last_name="Fall",
    )
    session.add(person)
    person_to_function1 = [[person.id.hex, (context_specific_functions[0],
                                            True)]]
    person_to_function2 = [[person.id.hex, (context_specific_functions[1],
                                            True)]]

    topic1 = Topic(title=organizations[0], name="topic1")
    topic2 = Topic(title=organizations[1], name="topic2")

    # Pretend we have ContentMixin:
    topic1.content = {'people': person_to_function1}
    topic2.content = {'people': person_to_function2}
    session.add(topic1)
    session.add(topic2)
    topics = [topic1, topic2]
    request = OrgRequest(
        environ={
            "wsgi.url_scheme": "https",
            "PATH_INFO": "/",
            "HTTP_HOST": "localhost",
        }, app=org_app,
    )
    link1, link2 = (request.link(t) for t in topics)
    session.flush()

    organization_to_function = list(person_functions_by_organization(
        person, topics, request
    ))

    org_link_1 = f'<a href="{link1}">{organizations[0]}</a>'
    org_link_2 = f'<a href="{link2}">{organizations[1]}</a>'
    first_expected = Markup(f"<span>{org_link_1}: "
                            f"{context_specific_functions[0]}</span>")

    second_expected = Markup(f"<span>{org_link_2}: "
                             f"{context_specific_functions[1]}</span>")
    assert organization_to_function[0] == first_expected
    assert organization_to_function[1] == second_expected

    # Now make it not visible
    person_to_function1 = [[person.id.hex, (context_specific_functions[0],
                                            False)]]
    person_to_function2 = [[person.id.hex, (context_specific_functions[1],
                                            False)]]

    topic1.content = {'people': person_to_function1}
    topic2.content = {'people': person_to_function2}
    session.add(topic1)
    session.add(topic2)
    topics = [topic1, topic2]

    session.flush()

    organization_to_function = list(person_functions_by_organization(
        person, topics, request
    ))
    assert organization_to_function == []

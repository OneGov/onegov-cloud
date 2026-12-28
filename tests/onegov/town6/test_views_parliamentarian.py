import json
from typing import TYPE_CHECKING

from freezegun import freeze_time
from onegov.newsletter import RecipientCollection
from onegov.org.models import RISParliamentarian
from onegov.org.models import RISParliamentarianCollection
from onegov.org.models import RISParliamentarianRole
from onegov.parliament.models.parliamentarian_role import (
    PARLIAMENTARIAN_ROLES
)

if TYPE_CHECKING:
    from .conftest import Client


def test_parliamentarian_role_labels(client: Client) -> None:
    session = client.app.session()
    parliamentarian = RISParliamentarian(first_name='First', last_name='Last')
    session.add(parliamentarian)
    session.flush()

    for value, label in PARLIAMENTARIAN_ROLES.items():
        role = RISParliamentarianRole(
            parliamentarian_id=parliamentarian.id,
            role=value,
        )
        session.add(role)
        session.flush()
        assert role.role_label == label


def test_parliamentarian_creation_requires_private_permission(
    client: Client,
) -> None:
    client.login_admin()
    settings = client.get('/module-activation-settings')
    settings.form['ris_enabled'] = True
    settings.form.submit()
    client.logout()

    for logged_in in (False, True):
        if logged_in:
            client.login_member()

        client.get('/parliamentarians', status=200)
        client.get('/parliamentarians/new', status=403)
        client.post(
            '/parliamentarians/new',
            {
                'first_name': 'Synthetic',
                'last_name': 'Parliamentarian',
                'email_primary': 'synthetic@example.org',
            },
            status=403,
        )
        client.get('/commissions/new', status=403)
        client.post(
            '/commissions/new',
            {
                'name': 'Synthetic Commission',
            },
            status=403,
        )

        session = client.app.session()
        assert RISParliamentarianCollection(session).query().count() == 0
        assert not RecipientCollection(session).by_address(
            'synthetic@example.org'
        )


def test_parliamentary_group_members_sorted_by_name(client: Client) -> None:
    client.login_admin()

    settings = client.get('/module-activation-settings')
    settings.form['ris_enabled'] = True
    settings.form.submit()

    page = client.get('/parliamentary-groups/new')
    page.form['name'] = 'Fraktion'
    page.form.submit()

    # add members out of alphabetical order
    for first, last in (('First', 'Zulu'), ('First', 'Alpha'),
                        ('First', 'Mike')):
        new = client.get('/parliamentarians/new')
        new.form['first_name'] = first
        new.form['last_name'] = last
        new.form['email_primary'] = f'{last.lower()}@example.org'
        parliamentarian = new.form.submit().follow()
        role = parliamentarian.click('Neue Fraktionsfunktion')
        options = role.form['parliamentary_group_id'].options
        id = next(opt[0] for opt in options if opt[2] == 'Fraktion')
        role.form['parliamentary_group_id'] = id
        role.form['parliamentary_group_role'] = 'member'
        role.form.submit()

    group = client.get('/parliamentary-groups').click(
        href='/parliamentary-group/')
    body = group.text
    assert body.index('Alpha') < body.index('Mike') < body.index('Zulu')


def test_parliamentarians(client: Client) -> None:
    client.login_admin()

    # ris views not enabled
    assert client.get('/parliamentarian', status=404)
    assert client.get('/parliamentarian/new', status=404)

    # enable ris and configure interest tie categories
    settings = client.get('/module-activation-settings')
    settings.form['ris_enabled'] = True
    settings.form.submit()

    settings = client.get('/ris-settings')
    settings.form['ris_interest_tie_categories'] = 'Work; Leisure and Fun;'
    settings.form.submit()

    # add parliamentary groups
    groups = client.get('/parliamentary-groups')
    assert 'Noch keine Fraktionen erfasst' in groups

    page = client.get('/parliamentary-groups/new')
    page.form['name'] = 'Die Moderne Fraktion'
    page = page.form.submit().follow()
    assert 'Die Moderne Fraktion' in page

    page = client.get('/parliamentary-groups/new')
    page.form['name'] = 'Old Party Fraktion'
    page = page.form.submit().follow()
    assert 'Old Party Fraktion' in page

    edit = page.click('Bearbeiten')
    edit.form['description'] = 'We the old once!'
    page = edit.form.submit().follow()
    assert 'We the old once!' in page

    # add commissions
    commissions = client.get('/commissions')
    assert 'Keine aktiven Kommissionen' in commissions

    page = client.get('/commissions/new')
    page.form['name'] = 'Verkehrskommission'
    page = page.form.submit().follow()
    assert 'Verkehrskommission' in page

    edit = page.click('Bearbeiten')
    edit.form['description'] = 'Commission for ...'
    page = edit.form.submit().follow()
    assert 'Commission for ...' in page

    parliamentarian_pages = []
    with freeze_time("2025-11-03 8:00"):
        page = client.get('/parliamentarians')
        assert ('Keine Filterergebnisse gefunden oder noch keine '
                'Parlamentarier erfasst') in page

        # filter keywords, the party filter is hidden without any parties
        for keyword in ['Aktiv', 'Inaktiv']:
            assert keyword in page
        assert 'Partei' not in page

        # add parliamentarian
        new = client.get('/parliamentarians/new')
        new.form['first_name'] = 'Funny'
        new.form['last_name'] = 'Comedian'
        new.form['email_primary'] = 'funny.comedian@fun.org'
        new.form['email_secondary'] = 'secondary@fun.org'
        new.form['website'] = 'https://fun.org'
        new.form['private_address'] = 'Fun Street 1'
        new.form['party'] = 'Die Moderne'
        new.form['interest_ties'] = json.dumps({  # many field
            'values': [{
                'interest_tie': 'Manager',
                'category': 'Work'
            }]
        })
        parliamentarian = new.form.submit().follow()
        parliamentarian_pages.append(parliamentarian)
        assert 'Funny' in parliamentarian
        assert 'Comedian' in parliamentarian
        assert 'funny.comedian@fun.org' in parliamentarian
        assert parliamentarian.pyquery(
            'a[href="mailto:funny.comedian@fun.org"]'
        )
        assert parliamentarian.pyquery('a[href="mailto:secondary@fun.org"]')
        assert parliamentarian.pyquery('a[href="https://fun.org"]')
        assert 'Adresse' in parliamentarian.pyquery('dt').text()
        assert 'Privatadresse' not in parliamentarian.pyquery('dt').text()
        assert 'Die Moderne' in parliamentarian
        assert 'Manager' in parliamentarian
        assert 'Work' in parliamentarian

        # edit parliamentarian
        edit = parliamentarian.click('Bearbeiten')
        edit.form['first_name'] = 'Laugh'
        edit.form['interest_ties'] = json.dumps({  # many field
            'values': [{
                'interest_tie': 'Manager',
                'category': 'Work'
            }, {
                'interest_tie': 'Talented Sailor',
                'category': 'Leisure and Fun'
            }]
        })
        parliamentarian = edit.form.submit().follow()
        assert 'Laugh' in parliamentarian
        assert 'Manager' in parliamentarian
        assert 'Work' in parliamentarian
        assert 'Talented Sailor' in parliamentarian
        assert 'Leisure and Fun' in parliamentarian

        # add role
        role = parliamentarian.click('Neue Fraktionsfunktion')
        options = role.form['parliamentary_group_id'].options
        id = next(
            (opt[0] for opt in options if opt[2] == 'Die Moderne Fraktion'))
        role.form['parliamentary_group_id'] = id
        role.form['parliamentary_group_role'] = 'member'
        parliamentarian = role.form.submit().follow()
        assert 'Neue Rolle hinzugefügt' in parliamentarian
        assert 'Mitglied Parlament' in parliamentarian
        assert 'Mitglied Fraktion' in parliamentarian
        assert 'Partei' in parliamentarian  # ensure proper translation
        assert 'Die Moderne Fraktion' in parliamentarian

        # add commission
        commission = parliamentarian.click('Neue Kommissionsfunktion')
        options = commission.form['commission_id'].options
        id = next(
            (opt[0] for opt in options if opt[2] == 'Verkehrskommission'))
        commission.form['commission_id'] = id
        commission.form['role'] = 'substitute_member'
        parliamentarian = commission.form.submit().follow()
        assert 'Neue Rolle hinzugefügt' in parliamentarian
        assert 'Ersatzmitglied' in parliamentarian
        assert 'Verkehrskommission' in parliamentarian

        commission_page = client.get('/commissions').click(
            'Verkehrskommission'
        )
        assert 'Zum Hinzufügen eines Mitglieds' in commission_page
        edit_membership = commission_page.click('Mitgliedschaft bearbeiten')
        assert edit_membership.form is not None
        assert 'Ersatzmitglied' in edit_membership

        # add another parliamentarian
        new = client.get('/parliamentarians/new')
        new.form['first_name'] = 'Old'
        new.form['last_name'] = 'Man'
        new.form['email_primary'] = 'old.man@cov.org'
        new.form['party'] = 'Old Party'
        parliamentarian = new.form.submit().follow()
        parliamentarian_pages.append(parliamentarian)
        assert 'Old' in parliamentarian
        assert 'Man' in parliamentarian
        assert 'old.man@cov.org' in parliamentarian
        assert 'Old Party' in parliamentarian

        # add role
        role = parliamentarian.click('Neue Fraktionsfunktion')
        options = role.form['parliamentary_group_id'].options
        id = next(
            (opt[0] for opt in options if opt[2] == 'Old Party Fraktion'))
        role.form['parliamentary_group_id'] = id
        role.form['parliamentary_group_role'] = 'member'
        parliamentarian = role.form.submit().follow()
        assert 'Neue Rolle hinzugefügt' in parliamentarian
        assert 'Mitglied Parlament' in parliamentarian
        assert 'Mitglied Fraktion' in parliamentarian
        assert 'Old Party' in parliamentarian

        # Test filters on overview
        page = client.get('/parliamentarians')  # default filter = active
        assert 'Comedian Laugh' in page
        assert 'Die Moderne' in page
        assert 'Man Old' in page
        assert 'Old Party' in page
        assert page.pyquery(
            '.filter-panel input[name="active"][value="1"]:checked')

        # the filters are a GET form
        filter_form = page.form_within('.filter-panel')
        assert filter_form.method == 'GET'
        filter_form['party'] = ['Old Party']
        filtered = filter_form.submit()
        assert 'party=Old+Party' in filtered.request.url
        assert 'Comedian Laugh' not in filtered
        assert 'Man Old' in filtered
        page = client.get('/parliamentarians?active=0')
        assert 'Comedian Laugh' not in page
        assert 'Man Old' not in page
        page = client.get('/parliamentarians?party=Die+Moderne')
        assert 'Comedian Laugh' in page
        assert 'Die Moderne' in page
        assert 'Man Old' not in page
        page = client.get('/parliamentarians?party=Old+Party')
        assert 'Comedian Laugh' not in page
        assert 'Man Old' in page
        assert 'Old Party' in page
        page = client.get(
            '/parliamentarians?party=Old+Party&party=Die+Moderne')
        assert 'Comedian Laugh' in page
        assert 'Die Moderne' in page
        assert 'Man Old' in page
        assert 'Old Party' in page

        # delete parliamentarians
        for parliamentarian in parliamentarian_pages:
            parliamentarian.click('Löschen')
        page = client.get('/parliamentarians')
        assert ('Keine Filterergebnisse gefunden oder noch keine '
                'Parlamentarier erfasst') in page

    # delete commissions
    commission_page = client.get('/commissions').click('Verkehrskommission')
    assert 'Kommissionsmitglieder' in commission_page
    assert 'Beschreibung' in commission_page  # sidebar
    commission_page.click('Löschen')
    commissions = client.get('/commissions')
    assert 'Keine aktiven Kommissionen' in commissions

    # delete parliamentary groups
    group_page = client.get('/parliamentary-groups').click(
        'Die Moderne Fraktion'
    )
    assert 'Fraktionsmitglieder' in group_page
    assert 'Beschreibung' in commission_page  # sidebar
    group_page.click('Löschen')
    (client.get('/parliamentary-groups')
     .click('Old Party').click('Löschen'))
    groups = client.get('/parliamentary-groups')
    assert 'Noch keine Fraktionen erfasst' in groups

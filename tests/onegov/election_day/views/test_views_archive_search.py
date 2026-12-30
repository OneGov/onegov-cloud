from __future__ import annotations

import transaction

from datetime import date
from onegov.election_day.models import ArchivedResult
from webtest import TestApp as Client


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..conftest import TestApp


def test_view_search(election_day_app_zg: TestApp) -> None:
    session = election_day_app_zg.session()
    for domain, domain_segment, title, result_type in (
        ('federation', '', 'Bundesabstimmung', 'vote'),
        ('canton', '', 'Kantonsabstimmung', 'vote'),
        ('municipality', 'baar', 'Gemeindeabstimmung', 'vote'),
        ('municipality', '', 'Kommunalabstimmung', 'vote'),
        ('federation', '', 'Bundeswahl', 'election'),
        ('canton', '', 'Kantonsratswahl', 'election'),
        ('municipality', 'baar', 'Gemeindewahl', 'election'),
        ('municipality', '', 'Kommunalwahl', 'election'),
    ):
        session.add(ArchivedResult(
            date=date(2022, 1, 1),
            type=result_type,
            domain=domain,
            name=title,
            url=f'https://example.com/{result_type}/{title}',
            title_translations={'de_CH': title},
            meta={'domain_segment': domain_segment} if domain_segment else {},
            schema='other-instance',
        ))
    transaction.commit()

    client = Client(election_day_app_zg)
    client.get('/locale/de_CH').follow()

    page = client.get('/archive-search/vote')
    assert len(page.pyquery('.archive-search-results .navigation-card')) == 4
    assert page.pyquery('#answers')
    assert 'Bundesabstimmung' in page
    assert 'Kantonsabstimmung' in page
    assert 'Gemeindeabstimmung' in page
    assert 'Kommunalabstimmung' in page
    assert 'Baar' in page        # slug resolved to display name
    assert 'Kommunal' in page    # no slug → label fallback

    page = client.get('/archive-search/vote?domains=federation')
    assert 'Bundesabstimmung' in page
    assert 'Kantonsabstimmung' not in page
    assert 'Gemeindeabstimmung' not in page

    page = client.get('/archive-search/vote?domains=canton')
    assert 'Kantonsabstimmung' in page
    assert 'Bundesabstimmung' not in page
    assert 'Gemeindeabstimmung' not in page

    page = client.get('/archive-search/vote?domains=municipality')
    assert 'Gemeindeabstimmung' in page
    assert 'Kommunalabstimmung' in page
    assert 'Bundesabstimmung' not in page
    assert 'Kantonsabstimmung' not in page
    assert 'Baar' in page
    assert 'Kommunal' in page

    page = client.get('/archive-search/election')
    assert len(page.pyquery('.archive-search-results .navigation-card')) == 4
    assert not page.pyquery('#answers')
    assert 'Bundeswahl' in page
    assert 'Kantonsratswahl' in page
    assert 'Gemeindewahl' in page
    assert 'Kommunalwahl' in page
    assert 'Baar' in page
    assert 'Kommunal' in page

    page = client.get('/archive-search/election?domains=federation')
    assert 'Bundeswahl' in page
    assert 'Kantonsratswahl' not in page
    assert 'Gemeindewahl' not in page

    page = client.get('/archive-search/election?domains=canton')
    assert 'Kantonsratswahl' in page
    assert 'Bundeswahl' not in page
    assert 'Gemeindewahl' not in page

    page = client.get('/archive-search/election?domains=municipality')
    assert 'Gemeindewahl' in page
    assert 'Kommunalwahl' in page
    assert 'Bundeswahl' not in page
    assert 'Kantonsratswahl' not in page
    assert 'Baar' in page
    assert 'Kommunal' in page


def test_view_search_titles(election_day_app_zg: TestApp) -> None:
    session = election_day_app_zg.session()
    session.add(ArchivedResult(
        date=date(2022, 1, 1), type='vote', domain='federation',
        name='Bund', url='https://example.com/vote/steuer',
        title_translations={'de_CH': 'Initiative zu den Bundessteuern'},
        short_title_translations={'de_CH': 'Ehepaarbesteuerung'},
        schema='other-instance',
    ))
    transaction.commit()
    client = Client(election_day_app_zg)
    client.get('/locale/de_CH').follow()

    page = client.get('/archive-search/vote?term=Ehepaar*')
    card = page.pyquery('.archive-search-results .navigation-card')
    assert card.find('strong mark').text() == 'Ehepaarbesteuerung'
    assert not card.find('small')

    page = client.get('/archive-search/vote?term=Bundessteuern')
    card = page.pyquery('.archive-search-results .navigation-card')
    assert card.find('strong').text() == 'Ehepaarbesteuerung'
    assert card.find('small mark').text() == 'Bundessteuern'

    page = client.get('/archive-search/vote?term=*')
    assert not page.pyquery('.archive-search-results mark')


def test_view_search_by_answer(election_day_app_zg: TestApp) -> None:
    session = election_day_app_zg.session()
    for answer, title, result_type in (
        ('accepted', 'Angenommene Abstimmung', 'vote'),
        ('rejected', 'Abgelehnte Abstimmung', 'vote'),
        ('counter_proposal', 'Gegenvorschlag Abstimmung', 'vote'),
        ('proposal', 'Initiative gewinnt', 'complex_vote'),
        ('counter-proposal', 'Gegenvorschlag gewinnt', 'complex_vote'),
        ('', 'Offene Abstimmung', 'vote'),
    ):
        session.add(ArchivedResult(
            date=date(2022, 1, 1),
            type=result_type,
            domain='federation',
            name=title,
            url=f'https://example.com/vote/{answer}',
            title_translations={'de_CH': title},
            meta={'answer': answer},
            schema='other-instance',
        ))
    transaction.commit()

    client = Client(election_day_app_zg)
    client.get('/locale/de_CH').follow()

    page = client.get('/archive-search/vote')
    assert 'Angenommene Abstimmung' in page
    assert 'Abgelehnte Abstimmung' in page
    assert 'Gegenvorschlag Abstimmung' in page
    assert 'Initiative gewinnt' in page
    assert 'Gegenvorschlag gewinnt' in page
    assert 'Offene Abstimmung' in page

    submitted = page.form.submit()
    assert 'Initiative gewinnt' in submitted
    assert 'Gegenvorschlag gewinnt' in submitted
    assert 'Offene Abstimmung' in submitted

    page = client.get('/archive-search/vote?answers=accepted')
    assert 'Angenommene Abstimmung' in page
    assert 'Initiative gewinnt' in page
    assert 'Gegenvorschlag gewinnt' not in page
    assert 'Abgelehnte Abstimmung' not in page
    assert 'Gegenvorschlag Abstimmung' not in page

    page = client.get('/archive-search/vote?answers=rejected')
    assert 'Abgelehnte Abstimmung' in page
    assert 'Angenommene Abstimmung' not in page
    assert 'Gegenvorschlag Abstimmung' not in page

    page = client.get('/archive-search/vote?answers=counter_proposal')
    assert 'Gegenvorschlag Abstimmung' in page
    assert 'Gegenvorschlag gewinnt' in page
    assert 'Initiative gewinnt' not in page
    assert 'Angenommene Abstimmung' not in page
    assert 'Abgelehnte Abstimmung' not in page
    assert len(page.pyquery('.archive-search-results .answer')) == 2

    page = client.get('/archive-search/vote?answers=accepted&answers=rejected')
    assert 'Angenommene Abstimmung' in page
    assert 'Abgelehnte Abstimmung' in page
    assert 'Gegenvorschlag Abstimmung' not in page


def test_view_search_by_date(election_day_app_zg: TestApp) -> None:
    session = election_day_app_zg.session()
    for result_date, title, result_type in (
        (date(2021, 3, 7), 'Abstimmung 2021', 'vote'),
        (date(2023, 6, 18), 'Abstimmung 2023', 'vote'),
        (date(2021, 3, 7), 'Wahl 2021', 'election'),
        (date(2023, 6, 18), 'Wahl 2023', 'election'),
    ):
        session.add(ArchivedResult(
            date=result_date,
            type=result_type,
            domain='federation',
            name=title,
            url=f'https://example.com/{result_type}/{title}',
            title_translations={'de_CH': title},
            meta={},
            schema='other-instance',
        ))
    transaction.commit()

    client = Client(election_day_app_zg)
    client.get('/locale/de_CH').follow()

    page = client.get('/archive-search/vote')
    assert 'Abstimmung 2021' in page
    assert 'Abstimmung 2023' in page

    page = client.get('/archive-search/vote?from_date=2022-01-01')
    assert 'Abstimmung 2023' in page
    assert 'Abstimmung 2021' not in page

    page = client.get('/archive-search/vote?to_date=2022-12-31')
    assert 'Abstimmung 2021' in page
    assert 'Abstimmung 2023' not in page

    page = client.get(
        '/archive-search/vote?from_date=2023-01-01&to_date=2023-12-31'
    )
    assert 'Abstimmung 2023' in page
    assert 'Abstimmung 2021' not in page

    page = client.get('/archive-search/election?from_date=2022-01-01')
    assert 'Wahl 2023' in page
    assert 'Wahl 2021' not in page

    page = client.get('/archive-search/election?to_date=2022-12-31')
    assert 'Wahl 2021' in page
    assert 'Wahl 2023' not in page

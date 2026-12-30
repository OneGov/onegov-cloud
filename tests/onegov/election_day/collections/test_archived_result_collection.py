from datetime import date
from freezegun import freeze_time
from onegov.election_day.collections import ArchivedResultCollection
from onegov.election_day.models import ArchivedResult
from onegov.election_day.models import BallotResult
from onegov.election_day.models import Election
from onegov.election_day.models import ElectionCompound
from onegov.election_day.models import ElectionResult
from onegov.election_day.models import ProporzElection
from onegov.election_day.models import Vote
from tests.onegov.election_day.common import DummyRequest


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def test_archived_result_collection(session: Session) -> None:
    archive = ArchivedResultCollection(session)

    assert archive.for_date(2015).date == 2015  # type: ignore
    assert archive.for_date('2015').date == '2015'
    assert archive.for_date('2015-01-01').date == '2015-01-01'

    assert archive.get_years() == []
    assert archive.current() == ([], None)
    assert archive.for_date(2015).by_date() == ([], None)  # type: ignore[arg-type]
    assert archive.for_date('2015').by_date() == ([], None)
    assert archive.for_date('2015-01-01').by_date() == ([], None)
    assert archive.for_date(2015).by_year(2015) == ([], None)  # type: ignore[arg-type]

    for year in (2009, 2011, 2014, 2016):
        session.add(
            Election(
                title="Election {}".format(year),
                domain='federation',
                date=date(year, 1, 1),
            )
        )
    for year in (2008, 2012):
        session.add(
            ElectionCompound(
                title="Elections {}".format(year),
                domain='federation',
                date=date(year, 1, 1),
            )
        )
    for year in (2007, 2011, 2015, 2016):
        session.add(
            Vote(
                title="Vote {}".format(year),
                domain='federation',
                date=date(year, 1, 1),
            )
        )

    session.flush()

    archive.update_all(DummyRequest())  # type: ignore[arg-type]

    assert archive.get_years() == [
        2016, 2015, 2014, 2012, 2011, 2009, 2008, 2007
    ]

    with freeze_time('2006-08-31'):
        assert archive.current() == archive.for_date('2007').by_date()
    with freeze_time('2007-01-01'):
        assert archive.current() == archive.for_date('2007').by_date()
    with freeze_time('2007-01-02'):
        assert archive.current() == archive.for_date('2008').by_date()
    with freeze_time('2016-08-31'):
        for date_ in (2016, '2016', '2016-01-01'):
            assert archive.current() == archive.for_date(date_).by_date()  # type: ignore[arg-type]

    assert archive.for_date('2016-02-02').by_date() == ([], None)

    for year in (2009, 2011, 2014, 2016):
        query = session.query(ArchivedResult)
        item = query.filter_by(date=date(year, 1, 1), type='election').one()
        items, modified = archive.for_date(year).by_date()  # type: ignore[arg-type]
        assert item in items
        items, modified = archive.for_date(str(year)).by_date()
        assert item in items
        items, modified = archive.by_year(year)
        assert item in items

        groups = archive.group_items(items, DummyRequest())  # type: ignore[arg-type]
        assert groups[date(year, 1, 1)]['federation']['election'] == [item]  # type: ignore[index]

    for year in (2008, 2012):
        query = session.query(ArchivedResult)
        item = query.filter_by(
            date=date(year, 1, 1), type='election_compound'
        ).one()
        items, modified = archive.for_date(year).by_date()  # type: ignore[arg-type]
        assert item in items
        items, modified = archive.for_date(str(year)).by_date()
        assert item in items
        items, modified = archive.by_year(year)
        assert item in items

        groups = archive.group_items(items, DummyRequest())  # type: ignore[arg-type]
        # compounds are grouped as elections!
        assert groups[date(year, 1, 1)]['federation']['election'] == [item]  # type: ignore[index]

    for year in (2007, 2011, 2015, 2016):
        query = session.query(ArchivedResult)
        item = query.filter_by(date=date(year, 1, 1), type='vote').one()
        items, modified = archive.for_date(year).by_date()  # type: ignore[arg-type]
        assert item in items
        items, modified = archive.for_date(str(year)).by_date()
        assert item in items
        items, modified = archive.by_year(year)
        assert item in items

        groups = archive.group_items(items, DummyRequest())  # type: ignore[arg-type]
        assert groups[date(year, 1, 1)]['federation']['vote'] == [item]  # type: ignore[index]


def test_archived_result_collection_grouping(session: Session) -> None:
    # Add a vote and election for each domain on two dates
    for domain in (
        'federation', 'canton', 'region', 'district', 'none', 'municipality'
    ):
        session.add(
            Election(
                title="{} election 1".format(domain),
                domain=domain,
                date=date(2017, 2, 12)
            )
        )
        session.add(
            Vote(
                title="{} vote 1".format(domain),
                domain=domain,
                date=date(2017, 2, 12)
            )
        )
        session.add(
            Election(
                title="{} election 2".format(domain),
                domain=domain,
                date=date(2017, 5, 21)
            )
        )
        session.add(
            Vote(
                title="{} vote 2".format(domain),
                domain=domain,
                date=date(2017, 5, 21)
            )
        )

    # Add a compound for all elections on the first date
    compound = ElectionCompound(
        title='Legislative Elections',
        domain='canton',
        date=date(2017, 2, 12),
    )
    compound.elections = session.query(Election).filter(Election.id.in_([
        'federation-election-1',
        'canton-election-1',
        'region-election-1',
        'district-election-1',
        'none-election-1',
        'municipality-election-1'
    ])).all()
    session.add(compound)
    session.flush()

    # Get the results for a year
    archive = ArchivedResultCollection(session).for_date('2017')
    request: Any = DummyRequest()
    archive.update_all(request)
    days = archive.get_voting_days(2017, request)
    assert list(days) == [date(2017, 5, 21), date(2017, 2, 12)]
    assert len(days[date(2017, 5, 21)]) == 12
    # The six elections in February are represented by their compound.
    february = days[date(2017, 2, 12)]
    assert [item.type for item in february].count('vote') == 6
    assert [item.type for item in february if item.type != 'vote'] == [
        'election_compound'
    ]
    assert archive.get_voting_days(2016, request) == {}
    items, last_modified = archive.by_date()

    # Test grouping of a cantonal instance
    request.app.principal.domain = 'canton'
    expected = ['federation', 'canton', 'region', 'municipality']
    grouped = archive.group_items(items, request)
    assert grouped is not None
    assert list(grouped) == [date(2017, 5, 21), date(2017, 2, 12)]
    assert all([list(group) == expected for group in grouped.values()])
    assert len(grouped[date(2017, 5, 21)]['region']['election']) == 3
    assert len(grouped[date(2017, 2, 12)]['region']['vote']) == 3

    # Test grouping of a communal instance
    request.app.principal.domain = 'municipality'
    expected = ['municipality', 'federation', 'canton', 'region']
    grouped = archive.group_items(items, request)
    assert grouped is not None
    assert list(grouped) == [date(2017, 5, 21), date(2017, 2, 12)]
    assert all(list(group) == expected for group in grouped.values())
    assert len(grouped[date(2017, 5, 21)]['region']['election']) == 3
    assert len(grouped[date(2017, 2, 12)]['region']['vote']) == 3

    # Test grouping with compounds
    assert 'election' not in grouped[date(2017, 2, 12)]['municipality']
    assert 'election' not in grouped[date(2017, 2, 12)]['federation']
    assert 'election' in grouped[date(2017, 2, 12)]['canton']
    assert 'election' not in grouped[date(2017, 2, 12)]['region']

    assert 'election' in grouped[date(2017, 5, 21)]['municipality']
    assert 'election' in grouped[date(2017, 5, 21)]['federation']
    assert 'election' in grouped[date(2017, 5, 21)]['canton']
    assert 'election' in grouped[date(2017, 5, 21)]['region']


def test_archived_result_collection_updates(session: Session) -> None:
    archive = ArchivedResultCollection(session)
    request: Any = DummyRequest()

    # Add elections and votes
    elections = {
        year: ProporzElection(
            title="Election {}".format(year),
            domain='federation',
            date=date(year, 1, 1),
        ) for year in (2001, 2002, 2003)
    }
    election_compounds = {
        year: ElectionCompound(
            title="Elections {}".format(year),
            domain='federation',
            date=date(year, 1, 1),
        ) for year in (2001, 2002, 2003)
    }
    votes = {
        year: Vote(
            title="Vote {}".format(year),
            domain='federation',
            date=date(year, 1, 1),
        ) for year in (2001, 2002, 2003)
    }

    session.add(elections[2001])
    session.add(elections[2002])
    session.add(election_compounds[2001])
    session.add(election_compounds[2002])
    session.add(votes[2001])
    session.add(votes[2002])
    session.flush()
    election_compounds[2001].elections = [elections[2001]]
    election_compounds[2002].elections = [elections[2002]]

    # Test get_years / query
    assert archive.get_years() == []

    # ... update only the items for 2001
    archive.update(elections[2001], request)
    archive.update(election_compounds[2001], request)
    archive.update(votes[2001], request)

    assert archive.get_years() == [2001]
    assert archive.query().count() == 3

    ids = sorted(r.external_id for r in archive.query())  # type: ignore[type-var]
    assert ids == ['election-2001', 'elections-2001', 'vote-2001']

    # ... update the rest (2002) as well
    archive.update_all(request)

    assert archive.get_years() == [2002, 2001]
    assert archive.query().count() == 6

    ids = sorted(r.external_id for r in archive.query())  # type: ignore[type-var]
    assert ids == [
        'election-2001', 'election-2002',
        'elections-2001', 'elections-2002',
        'vote-2001', 'vote-2002'
    ]

    # ... add 2003
    archive.add(elections[2003], request)
    archive.add(election_compounds[2003], request)
    archive.add(votes[2003], request)
    session.flush()
    election_compounds[2003].elections = [elections[2003]]

    assert archive.get_years() == [2003, 2002, 2001]
    assert archive.query().count() == 9

    ids = sorted(r.external_id for r in archive.query())  # type: ignore[type-var]
    assert ids == [
        'election-2001', 'election-2002', 'election-2003',
        'elections-2001', 'elections-2002', 'elections-2003',
        'vote-2001', 'vote-2002', 'vote-2003'
    ]

    # Delete 2002
    archive.delete(elections[2002], request)
    session.expire(election_compounds[2002])
    archive.delete(election_compounds[2002], request)
    archive.delete(votes[2002], request)

    assert archive.get_years() == [2003, 2001]
    assert archive.query().count() == 6

    # Test election compounds (first, elections update their compounds)
    result = archive.update(election_compounds[2001], request)
    assert result.url == 'ElectionCompound/elections-2001'
    assert result.schema
    assert result.domain == 'federation'
    assert result.date == date(2001, 1, 1)
    assert result.shortcode is None
    assert result.title == 'Elections 2001'
    assert result.title_translations == {'de_CH': 'Elections 2001'}
    assert result.last_modified is not None
    assert result.last_result_change is None
    assert result.type == 'election_compound'
    assert result.counted_entities == 0
    assert result.total_entities == 1
    assert result.progress == (0, 1)
    assert result.external_id == 'elections-2001'
    assert result.elections == ['ProporzElection/election-2001']

    election_compounds[2001].title = 'Elections'
    election_compounds[2001].shortcode = 'shortcode'
    result = archive.update(election_compounds[2001], request)

    assert result.last_modified is not None
    assert result.last_result_change is None
    assert result.title == 'Elections'
    assert result.shortcode == 'shortcode'
    assert result.title_translations == {'de_CH': 'Elections'}

    # Test update election
    result = archive.update(elections[2001], request)
    assert result.url == 'ProporzElection/election-2001'
    assert result.schema
    assert result.domain == 'federation'
    assert result.date == date(2001, 1, 1)
    assert result.shortcode is None
    assert result.title == 'Election 2001'
    assert result.title_translations == {'de_CH': 'Election 2001'}
    assert result.last_modified is not None
    assert result.last_result_change is None
    assert result.type == 'election'
    assert result.counted_entities == 0
    assert result.total_entities == 0
    assert result.progress == (0, 0)
    assert result.external_id == 'election-2001'
    assert result.elected_candidates == []

    elections[2001].title = 'Election'
    elections[2001].shortcode = 'shortcode'
    result = archive.update(elections[2001], request)

    assert result.last_modified is not None
    assert result.last_result_change is None
    assert result.title == 'Election'
    assert result.shortcode == 'shortcode'
    assert result.title_translations == {'de_CH': 'Election'}

    elections[2001].results.append(
        ElectionResult(
            name='name',
            entity_id=1,
            counted=True,
            eligible_voters=100,
            received_ballots=50,
            blank_ballots=2,
            invalid_ballots=5,
            blank_votes=4,
            invalid_votes=3
        )
    )
    elections[2001].last_result_change = elections[2001].timestamp()
    if elections[2001].election_compound:
        elections[2001].election_compound.last_result_change = (
            elections[2001].last_result_change)
    result = archive.update(elections[2001], request)
    assert result.last_result_change is not None

    # Test if the compound got updated
    result = archive.query().filter_by(
        date=date(2001, 1, 1), type='election_compound'
    ).one()
    assert result.url == 'ElectionCompound/elections-2001'
    assert result.schema
    assert result.domain == 'federation'
    assert result.date == date(2001, 1, 1)
    assert result.shortcode == 'shortcode'
    assert result.title == 'Elections'
    assert result.title_translations == {'de_CH': 'Elections'}
    assert result.last_modified is not None
    assert result.last_result_change is not None
    assert result.type == 'election_compound'
    assert result.counted_entities == 1
    assert result.total_entities == 1
    assert result.progress == (1, 1)
    assert result.external_id == 'elections-2001'
    assert result.elections == ['ProporzElection/election-2001']

    # Test update vote
    result = archive.update(votes[2001], request)
    assert result.url == 'Vote/vote-2001'
    assert result.schema
    assert result.domain == 'federation'
    assert result.date == date(2001, 1, 1)
    assert result.shortcode is None
    assert result.title == 'Vote 2001'
    assert result.title_translations == {'de_CH': 'Vote 2001'}
    assert result.last_modified is not None
    assert result.last_result_change is None

    votes[2001].title = 'Vote'
    votes[2001].shortcode = 'shortcode'
    result = archive.update(votes[2001], request)

    assert result.last_modified is not None
    assert result.last_result_change is None
    assert result.title == 'Vote'
    assert result.shortcode == 'shortcode'
    assert result.title_translations == {'de_CH': 'Vote'}
    assert result.external_id == 'vote-2001'

    votes[2001].proposal.results.append(
        BallotResult(
            name='x', yeas=100, nays=0, counted=True, entity_id=1
        )
    )
    votes[2001].last_result_change = votes[2001].timestamp()
    result = archive.update(votes[2001], request)
    assert result.last_result_change is not None

    # Test update when changing IDs
    election_compounds[2001].id += '-1'
    session.flush()
    old = 'ElectionCompound/elections-2001'
    result = archive.update(election_compounds[2001], request, old=old)
    assert result.url == 'ElectionCompound/elections-2001-1'
    assert old not in [r.url for r in archive.query()]

    elections[2001].id += '-1'
    session.flush()
    old = 'ProporzElection/election-2001'
    result = archive.update(elections[2001], request, old=old)
    assert result.url == 'ProporzElection/election-2001-1'
    assert old not in [r.url for r in archive.query()]

    votes[2001].id += '-1'
    session.flush()
    old = 'Vote/vote-2001'
    result = archive.update(votes[2001], request, old=old)
    assert result.url == 'Vote/vote-2001-1'
    assert old not in [r.url for r in archive.query()]

    assert archive.query().count() == 6

    # Test update with official host
    request.link = lambda x: 'http://wab-test.testing.ch/vote/2001'
    request.app.principal.official_host = 'https://wab.govikon.ch'
    result = archive.update(votes[2001], request)
    assert result.url == 'https://wab.govikon.ch/vote/2001'


def test_archived_result_collection_delete_compound(
    session: Session
) -> None:
    # a deleted compound must take its members' archived results with it,
    # else they linger as 404 entries
    archive = ArchivedResultCollection(session)
    request: Any = DummyRequest()

    election = ProporzElection(
        title='Election', domain='district', date=date(2024, 1, 1)
    )
    compound = ElectionCompound(
        title='Elections', domain='canton', date=date(2024, 1, 1)
    )
    session.add(election)
    session.add(compound)
    session.flush()
    compound.elections = [election]

    archive.add(election, request)
    archive.add(compound, request)
    assert archive.query().count() == 2

    archive.delete(compound, request)

    # both the compound and its (cascade-deleted) member election are gone
    assert archive.query().count() == 0
    assert session.query(Election).count() == 0
    assert session.query(ElectionCompound).count() == 0


def test_all_municipal_archived_result_collection(session: Session) -> None:
    from onegov.election_day.collections import (
        AllMunicipalArchivedResultCollection,
        MunicipalityArchivedResultCollection,
    )

    collection = AllMunicipalArchivedResultCollection(session)
    mun_archive = MunicipalityArchivedResultCollection(session)

    results, last_modified = collection.by_all()
    assert results == []
    assert last_modified is None
    assert mun_archive.get_latest_year_by_municipality() == {}

    def add(domain: str, slug: str, title: str, d: date, type_: str) -> None:
        session.add(ArchivedResult(
            date=d,
            type=type_,
            domain=domain,
            name=title,
            url=f'https://example.com/{type_}/{title}',
            title_translations={'de_CH': title},
            meta={'domain_segment': slug} if slug else {},
            schema='test',
        ))

    add('municipality', 'baar', 'baar', date(2023, 6, 1), 'election')
    add('municipality', 'baar', 'baar', date(2022, 1, 1), 'vote')
    add('municipality', 'zug', 'zug', date(2022, 1, 1), 'election')
    add('federation', '', 'Bundeswahl', date(2023, 1, 1), 'election')
    add('canton', '', 'Kantonsratswahl', date(2023, 1, 1), 'election')
    session.flush()

    results, _ = collection.by_all()
    names = {r.name for r in results}
    assert 'Bundeswahl' not in names
    assert 'Kantonsratswahl' not in names
    assert len(results) == 3
    assert [r.name for r in results] == ['baar', 'baar', 'zug']

    latest = mun_archive.get_latest_year_by_municipality()
    assert latest == {'baar': 2023, 'zug': 2022}

    # group_items groups by domain_segment → type, not by date (unlike parent)
    class Req:
        pass
    groups = collection.group_items(results, Req())  # type: ignore[arg-type]
    assert groups is not None
    assert set(groups.keys()) == {'baar', 'zug'}
    assert 'election' in groups['baar']
    assert 'vote' in groups['baar']
    assert 'election' in groups['zug']
    assert 'vote' not in groups['zug']

    assert collection.group_items([], Req()) is None  # type: ignore[arg-type]

    assert set(mun_archive.get_years()) == {2022, 2023}

    zug_coll = MunicipalityArchivedResultCollection(session, 'zug')
    assert zug_coll.get_years() == [2022]


def test_sanitize_municipality() -> None:
    from onegov.election_day.collections import (
        MunicipalityArchivedResultCollection,
    )
    sanitize = MunicipalityArchivedResultCollection.sanitize_municipality

    assert sanitize('St. Gallen') == 'stgallen'
    assert sanitize('Au (SG)') == 'au'
    assert sanitize('Zürich') == 'zuerich'
    assert sanitize('Schüpfheim') == 'schuepfheim'
    assert sanitize('Mörschwil') == 'moerschwil'
    assert sanitize('stgallen') == 'stgallen'  # idempotent on slugs

    # slugs invert umlaut order: 'zuerich' < 'zug' but 'Zug' < 'Zürich'
    names = ['Zürich', 'Zug']
    assert sorted(names) == ['Zug', 'Zürich']
    assert sorted(sanitize(n) for n in names) == ['zuerich', 'zug']

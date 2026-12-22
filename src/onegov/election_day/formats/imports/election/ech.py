from onegov.election_day import _
from onegov.election_day import log
from onegov.election_day.formats.imports.common import convert_ech_domain
from onegov.election_day.formats.imports.common import expats_hint_errors
from onegov.election_day.formats.imports.common import is_expats
from onegov.election_day.formats.imports.common import FileImportError
from onegov.election_day.formats.imports.common import get_entity_and_district
from onegov.election_day.models import Candidate
from onegov.election_day.models import CandidatePanachageResult
from onegov.election_day.models import CandidateResult
from onegov.election_day.models import Election
from onegov.election_day.models import ElectionCompound
from onegov.election_day.models import ElectionResult
from onegov.election_day.models import List
from onegov.election_day.models import ListConnection
from onegov.election_day.models import ListPanachageResult
from onegov.election_day.models import ListResult
from onegov.election_day.models import ProporzElection
from xsdata_ech.e_ch_0155_5_2 import ListRelationType
from xsdata_ech.e_ch_0155_5_2 import SexType
from xsdata_ech.e_ch_0155_5_2 import TypeOfElectionType
from xsdata_ech.e_ch_0252_2_0 import VoterTypeType as VoterTypeTypeV2

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from datetime import date
    from onegov.election_day.formats.imports.common import ECHImportResultType
    from onegov.election_day.models import Canton
    from onegov.election_day.models import Municipality
    from onegov.election_day.types import Gender
    from sqlalchemy.orm import Session
    from xsdata_ech.e_ch_0252_2_0 import Delivery
    from xsdata_ech.e_ch_0252_2_0 import ElectedType
    from xsdata_ech.e_ch_0252_2_0 import ElectionResultType
    from xsdata_ech.e_ch_0252_2_0 import EventElectionInformationDeliveryType
    from xsdata_ech.e_ch_0252_2_0 import EventElectionResultDeliveryType

    type MajorityElected = ElectedType.MajorityElection.ElectedCandidate
    type ProportionalElected = (
        ElectedType.ProportionalElection.List.ElectedCandidate)


election_class = {
    TypeOfElectionType.VALUE_1: ProporzElection,
    TypeOfElectionType.VALUE_2: Election,
}

gender: dict[SexType, Gender] = {
    SexType.VALUE_1: 'male',
    SexType.VALUE_2: 'female',
    SexType.VALUE_3: 'undetermined',
}


def import_elections_ech(
    principal: Canton | Municipality,
    delivery: Delivery,
    session: Session,
    default_locale: str,
) -> ECHImportResultType:
    """ Imports all elections in a given eCH-0252 delivery.

    Deletes elections only when the delivery action is 3 (recall).

    :return:
        A tuple consisting of a list with errors, a set with updated
        elections, and a set with deleted elections.

    """

    log.info('eCH-0252 import started')

    polling_day = None
    compounds: list[ElectionCompound] = []
    elections: list[Election] = []
    deleted: set[ElectionCompound | Election] = set()
    errors: set[FileImportError] = set()

    # process compounds, election, list and candidate information
    information_delivery = delivery.election_information_delivery
    if information_delivery:
        (
            polling_day,
            compounds,
            elections,
            deleted,
            errors
        ) = import_information_delivery(
            principal,
            information_delivery,
            session,
            default_locale,
        )

    if information_delivery:
        log.info(
            'eCH information delivery: polling_day=%s, '
            '%d compound(s), %d election(s), %d deleted, %d error(s)',
            polling_day,
            len(compounds),
            len(elections),
            len(deleted),
            len(errors),
        )

    # process election, candidate and list results
    result_delivery = delivery.election_result_delivery
    if result_delivery:
        # query elections
        assert result_delivery.polling_day
        if (
            not polling_day
            or (
                result_delivery.polling_day
                != information_delivery.polling_day  # type:ignore[union-attr]
            )
        ):
            assert result_delivery.polling_day is not None
            polling_day = result_delivery.polling_day.to_date()
            elections = session.query(Election).filter(
                Election.date == polling_day
            ).all()

        import_result_delivery(
            principal, result_delivery, session, polling_day, elections, errors
        )

    log.info(
        'eCH-0252 import finished: %d error(s), %d updated, %d deleted',
        len(errors),
        len(compounds) + len(elections),
        len(deleted),
    )

    return (
        list(errors), compounds + elections, deleted
    )  # type:ignore[return-value]


def import_information_delivery(
    principal: Canton | Municipality,
    delivery: EventElectionInformationDeliveryType,
    session: Session,
    default_locale: str,
) -> tuple[
    date,
    list[ElectionCompound],
    list[Election],
    set[ElectionCompound | Election],
    set[FileImportError]
]:
    """ Import an election information delivery. """

    assert delivery is not None
    errors = set()

    # get polling date and entities
    assert delivery.polling_day is not None
    polling_day = delivery.polling_day.to_date()
    if polling_day.year not in principal.entities:
        errors.add(
            FileImportError(
                _('Cannot import election information. '
                  'Year ${year} does not exist.',
                  mapping={'year': polling_day.year}),
            ))
        return polling_day, [], [], set(), errors
    entities = principal.entities[polling_day.year]

    # query existing compounds
    existing_compounds = session.query(ElectionCompound).filter(
        ElectionCompound.date == polling_day
    ).all()

    # query existing elections
    existing_elections = session.query(Election).filter(
        Election.date == polling_day
    ).all()

    # process compounds
    compounds: dict[str, ElectionCompound] = {}
    for association in delivery.election_association:
        identification = association.election_association_id
        assert identification
        assert association.election_association_description
        title_translations = {}
        for desc in association.election_association_description:
            assert desc.language
            locale = f'{desc.language.lower()}_CH'
            title_translations[locale] = (
                desc.election_association_description
            )

        # get or create compound
        compound = None
        for existing_c in existing_compounds:
            if identification in (existing_c.external_id, existing_c.id):
                compound = existing_c
                break
        if not compound:
            compound = ElectionCompound(
                id=identification.lower(),
                external_id=identification,
                date=polling_day,
                domain='canton',
                title_translations=title_translations
            )
            session.add(compound)
        compounds[identification] = compound
        log.info(
            'eCH compound: id=%s, titles=%s',
            identification,
            title_translations,
        )

    # process elections
    elections: dict[str, Election] = {}
    for group_info in delivery.election_group_info:
        assert group_info.election_group
        group = group_info.election_group
        assert group.domain_of_influence
        counting_circles = {
            int(circle.counting_circle_id)
            for circle in group_info.counting_circle
            if circle.counting_circle_id
        }
        supported, domain, domain_segment = convert_ech_domain(
            group.domain_of_influence, principal, entities, counting_circles
        )
        if not supported:
            doi = group.domain_of_influence
            doi_value = getattr(
                doi.domain_of_influence_type, 'value', None
            )
            errors.add(
                FileImportError(
                    _(
                        'Domain not supported: ${doi_type}'
                        ' (supported: CH, CT, BZ, MU, AN)',
                        mapping={'doi_type': doi_value}
                    ),
                    filename=group.election_group_identification
                )
            )
            continue

        for information in group.election_information:
            assert information.election
            info = information.election
            assert info.election_identification
            identification = info.election_identification
            assert info.type_of_election
            cls = election_class[info.type_of_election]

            # get or create election
            election = None
            for existing_e in existing_elections:
                if identification in (existing_e.external_id, existing_e.id):
                    election = existing_e
                    break
            if not election:
                election = cls(
                    id=identification.lower(),
                    external_id=identification,
                    date=polling_day,
                    domain='federation',
                    title_translations={}
                )
                if not isinstance(election, ProporzElection):
                    election.majority_type = 'relative'
                session.add(election)
            if election.__class__ != cls:
                errors.add(
                    FileImportError(
                        _('Changing types is not supported'),
                        filename=identification
                    )
                )
                continue

            # update election
            elections[identification] = election
            election.domain = domain
            election.domain_segment = domain_segment
            assert info.election_description
            title_translations = {}
            short_title_translations = {}
            for title in info.election_description.election_description_info:
                assert title.language
                assert title.election_description
                locale = f'{title.language.lower()}_CH'
                title_translations[locale] = title.election_description
                short_title_translations[locale] = (
                    title.election_description_short or ''
                )
            election.title_translations = title_translations
            election.short_title_translations = short_title_translations
            if info.election_position is not None:
                election.shortcode = str(info.election_position)
            election.number_of_mandates = info.number_of_mandates or 0
            election_type = (
                'proporz' if isinstance(election, ProporzElection)
                else 'majorz'
            )
            log.info(
                'eCH election: id=%s, type=%s, domain=%s, '
                'mandates=%d, titles=%s, candidates=%d',
                identification,
                election_type,
                domain,
                info.number_of_mandates or 0,
                title_translations,
                len(information.candidate),
            )
            compound_id = information.referenced_election_association_id
            if compound_id:
                # set the relationship (not just the fk) so the compound's
                # elections collection is populated for a fresh import
                election.election_compound = compounds[compound_id]
            else:
                election.election_compound = None

            # update candidates
            existing_candidates = {
                candidate.candidate_id: candidate
                for candidate in election.candidates
            }
            candidates = {}
            for c_info in information.candidate:
                assert c_info.candidate_identification
                candidate_id = c_info.candidate_identification
                candidate = existing_candidates.get(candidate_id)
                if not candidate:
                    candidate = Candidate(
                        candidate_id=candidate_id,
                        elected=False
                    )
                    session.add(candidate)
                candidates[candidate_id] = candidate
                candidate.family_name = c_info.family_name or ''
                candidate.first_name = (
                    c_info.first_name or c_info.call_name or ''
                )
                if not c_info.date_of_birth:
                    errors.add(
                        FileImportError(
                            _('Candidate ${id} is missing a date of birth.',
                              mapping={'id': candidate_id}),
                            filename=identification
                        )
                    )
                    continue
                date_of_birth = c_info.date_of_birth.to_date()
                candidate.year_of_birth = date_of_birth.year
                if not c_info.sex:
                    errors.add(
                        FileImportError(
                            _('Candidate ${id} is missing a sex.',
                              mapping={'id': candidate_id}),
                            filename=identification
                        )
                    )
                    continue
                candidate.gender = gender[c_info.sex]
                if c_info.party_affiliation:
                    names = {
                        f'{(party.language or "").lower()}_CH':
                        party.party_affiliation_short
                        for party
                        in c_info.party_affiliation.party_affiliation_info
                    }
                    candidate.party = names.get(default_locale)
            election.candidates = list(candidates.values())

            if not isinstance(election, ProporzElection):
                continue

            # update lists
            existing_lists = {
                list_.list_id: list_ for list_ in election.lists
            }
            lists = {}
            for l_info in information.list_value:
                assert l_info.list_identification
                list_id = l_info.list_identification
                list_ = existing_lists.get(list_id)
                if not list_:
                    list_ = List()
                    list_.list_id = list_id
                    list_.number_of_mandates = 0
                    list_.election = election
                    session.add(list_)
                lists[list_id] = list_
                assert l_info.list_description
                assert l_info.list_description.list_description_info
                names = {
                    f'{(name.language or "").lower()}_CH':
                    name.list_description
                    for name
                    in l_info.list_description.list_description_info
                }
                list_.name = names.get(default_locale, '') or ''
                if not list_.id:
                    # NOTE: This is required for SQLAlchemy to not get
                    #       confused about the order of add operations
                    #       since the list is referenced in many places
                    session.flush()
                    session.refresh(list_)
                for pos in l_info.candidate_position:
                    assert pos.candidate_identification
                    candidates[pos.candidate_identification].list = list_
            election.lists = list(lists.values())

            # update list connections
            existing_connections = {
                connection.connection_id: connection
                for connection in election.list_connections
            }
            connections = {}
            for union in information.list_union:
                assert union.list_union_identification
                connection_id = union.list_union_identification
                connection = existing_connections.get(connection_id)
                if not connection:
                    connection = ListConnection(
                        connection_id=connection_id
                    )
                    session.add(connection)
                connections[connection_id] = connection
                for list_id in union.referenced_list:
                    lists[list_id].connection = connection
            for union in information.list_union:
                if union.list_union_type != ListRelationType.VALUE_2:
                    continue
                assert union.list_union_identification
                connection_id = union.list_union_identification
                connection = connections[connection_id]
                assert union.referenced_list_union
                parent = connections[union.referenced_list_union]
                connection.parent = parent
            election.list_connections = list(connections.values())

    # delete obsolete compounds (but not standalone elections)
    deleted: set[ElectionCompound | Election] = set()
    deleted.update({
        compound for compound in existing_compounds
        if compound not in compounds.values()
    })

    return (
        polling_day,
        list(compounds.values()),
        list(elections.values()),
        deleted,
        errors
    )


def import_result_delivery(
    principal: Canton | Municipality,
    delivery: EventElectionResultDeliveryType,
    session: Session,
    polling_day: date,
    elections: list[Election],
    errors: set[FileImportError]
) -> None:
    """ Import an election result delivery. """

    if polling_day.year not in principal.entities:
        errors.add(
            FileImportError(
                _('Cannot import election results. '
                  'Year ${year} does not exist.',
                  mapping={'year': polling_day.year}),
            ))
        return

    entities = principal.entities[polling_day.year]
    expats_hints: set[int] = set()

    # process results
    for group_result in delivery.election_group_result:
        for result in group_result.election_result:
            assert result.election_identification
            identification = result.election_identification

            # get election
            election = None
            for existing in elections:
                if identification in (existing.external_id, existing.id):
                    election = existing
                    break
            if not election:
                errors.add(
                    FileImportError(
                        _('Election does not exist'),
                        filename=identification
                    )
                )
                continue

            log.info(
                'eCH result delivery: election=%s, '
                'counting_circles=%d',
                identification,
                len(result.counting_circle_result or []),
            )

            # get candidates and lists
            candidates = {c.candidate_id: c for c in election.candidates}
            lists = {}
            if isinstance(election, ProporzElection):
                lists = {list_.list_id: list_ for list_ in election.lists}

            # update election results
            existing_election_results = {
                result.entity_id: result for result in election.results
            }
            election_results = {}
            assert result.counting_circle_result
            for circle in result.counting_circle_result:
                assert circle.counting_circle.counting_circle_id is not None
                entity_id = int(
                    circle.counting_circle.counting_circle_id
                )
                entity_id = (
                    0 if is_expats(entity_id, expats_hints) else entity_id
                )
                if entity_id == 0:
                    election.has_expats = True
                election_result = existing_election_results.get(entity_id)
                if not election_result:
                    election_result = ElectionResult(
                        entity_id=entity_id
                    )
                    session.add(election_result)
                election_results[entity_id] = election_result

                name, district, superregion = get_entity_and_district(
                    entity_id, entities, election, principal
                )

                result_data = circle.result_data
                is_counted = (
                    result_data.is_fully_counted if result_data else False
                )
                election_result.counted = is_counted
                log.debug(
                    'eCH counting circle: entity_id=%d, name=%s, '
                    'counted=%s',
                    entity_id,
                    name,
                    is_counted,
                )
                election_result.name = name
                election_result.district = district
                election_result.superregion = superregion
                if not is_counted or not result_data:
                    election_result.eligible_voters = 0
                    election_result.received_ballots = 0
                    election_result.blank_ballots = 0
                    election_result.invalid_ballots = 0
                    election_result.invalid_votes = 0
                    election_result.blank_votes = 0
                else:
                    assert result_data.count_of_voters_information
                    election_result.eligible_voters = (
                        result_data
                        .count_of_voters_information
                        .count_of_voters_total or 0)
                    expats = [
                        subtotal.count_of_voters
                        for subtotal
                        in (result_data
                            .count_of_voters_information.subtotal_info)
                        if (
                            subtotal.voter_type
                            == VoterTypeTypeV2.VALUE_2
                            and subtotal.sex is None
                        )
                    ]
                    election_result.expats = expats[0] if expats else None
                    election_result.received_ballots = (
                        result_data.count_of_received_ballots or 0)
                    election_result.blank_ballots = (
                        result_data.count_of_blank_ballots or 0)
                    election_result.invalid_ballots = (
                        result_data.count_of_invalid_ballots or 0)
                    assert result_data.election_result
                    if result_data.election_result.majority_election:
                        import_majority_election_result(
                            session,
                            candidates,
                            election_result,
                            result_data.election_result.majority_election,
                            errors
                        )
                    if result_data.election_result.proportional_election:
                        import_proportional_election_result(
                            session,
                            candidates,
                            lists,
                            election_result,
                            result_data.election_result
                            .proportional_election,
                            errors
                        )

            # add the missing entities
            remaining = set(entities.keys())
            if election.has_expats:
                remaining.add(0)
            remaining -= set(election_results.keys())
            for entity_id in remaining:
                name, district, superregion = get_entity_and_district(
                    entity_id, entities, election, principal
                )
                if election.domain == 'none':
                    continue
                if election.domain == 'municipality':
                    if principal.domain != 'municipality':
                        if name != election.domain_segment:
                            continue
                if election.domain in ('region', 'district'):
                    if district != election.domain_segment:
                        continue
                election_results[entity_id] = ElectionResult(
                    entity_id=entity_id,
                    name=name,
                    district=district,
                    superregion=superregion,
                    counted=False
                )

            # add the results and update the status
            election.results = list(election_results.values())
            counted = all(result.counted for result in election.results)
            election.status = 'final' if counted else 'interim'
            log.info(
                'eCH election results: election=%s, status=%s, '
                '%d result(s), %d counted',
                identification,
                election.status,
                len(election.results),
                sum(1 for r in election.results if r.counted),
            )
            election.last_result_change = election.timestamp()

            # Aggregate candidate panachage to list panachage
            list_panachage: dict[List, dict[List | None, int]] = {}
            for candidate in election.candidates:
                for panachage_result in candidate.panachage_results:
                    source = panachage_result.list
                    target = panachage_result.candidate.list
                    if target is None or source == target:
                        continue
                    list_panachage.setdefault(target, {})
                    list_panachage[target].setdefault(source, 0)
                    list_panachage[target][source] += panachage_result.votes
            for target, sources in list_panachage.items():
                target.panachage_results = []
                for source, votes in sources.items():
                    lpanachage_result = ListPanachageResult(votes=votes)
                    session.add(lpanachage_result)
                    lpanachage_result.target = target
                    if source:
                        lpanachage_result.source = source
                    target.panachage_results.append(lpanachage_result)

            # update absolute majority and elected candidates
            election.absolute_majority = None
            for candidate in candidates.values():
                candidate.elected = False
            elected_candidates: list[
                MajorityElected | ProportionalElected
            ] = []

            if result.elected:
                if result.elected.majority_election:
                    majority = result.elected.majority_election
                    elected_candidates = list(
                        majority.elected_candidate
                    )

                    absolute_majority = majority.absolute_majority
                    if absolute_majority is not None:
                        election.majority_type = 'absolute'
                    election.absolute_majority = absolute_majority

                if result.elected.proportional_election:
                    proportional = result.elected.proportional_election
                    for list_v in proportional.list_value:
                        list_id = list_v.list_identification or ''
                        list_ = get_list(lists, list_id, errors)
                        if not list_:
                            continue
                        list_.number_of_mandates = len(
                            list_v.elected_candidate
                        )
                        elected_candidates.extend(list_v.elected_candidate)

            if elected_candidates:
                log.info(
                    'eCH elected candidates: election=%s, count=%d',
                    identification,
                    len(elected_candidates),
                )

            for elected in elected_candidates:
                candidate_id = getattr(
                    elected, 'candidate_identification', None
                ) or getattr(
                    getattr(elected, 'candidate_or_write_in_candidate', None),
                    'candidate_identification', None
                ) or ''
                e_candidate = get_candidate(candidates, candidate_id, errors)
                if e_candidate:
                    e_candidate.elected = True

    errors.update(expats_hint_errors(expats_hints))

    # the elections' observer only fires on assignment, so propagate the
    # freshly imported result changes to their compounds explicitly
    compounds = {e.election_compound for e in elections if e.election_compound}
    for compound in compounds:
        changes = {
            change
            for member in compound.elections
            if (change := member.last_result_change)
        }
        compound.last_result_change = max(changes) if changes else None


def import_majority_election_result(
    session: Session,
    candidates: dict[str, Candidate],
    election_result: ElectionResult,
    majority_election: ElectionResultType.MajorityElection,
    errors: set[FileImportError]
) -> None:
    """ Helper function to import election results specific to majority
    elections.

    """
    election_result.invalid_votes = (
        majority_election.count_of_invalid_votes_total or 0)
    election_result.blank_votes = (
        majority_election.count_of_blank_votes_total or 0)

    existing_candidate_results = {
        result.candidate.candidate_id: result
        for result in election_result.candidate_results
    }
    candidate_results = {}
    for result in majority_election.candidate_result:
        candidate_id = (
            result.candidate_or_write_in_candidate
            .candidate_identification or ''
        )
        candidate = get_candidate(candidates, candidate_id, errors)
        if not candidate:
            return
        candidate_result = existing_candidate_results.get(candidate_id)
        if not candidate_result:
            candidate_result = CandidateResult(candidate=candidate)
            session.add(candidate_result)
        candidate_results[candidate_id] = candidate_result
        candidate_result.votes = result.count_of_votes_total or 0

    election_result.candidate_results = list(candidate_results.values())


def import_proportional_election_result(
    session: Session,
    candidates: dict[str, Candidate],
    lists: dict[str, List],
    election_result: ElectionResult,
    proportional_election: ElectionResultType.ProportionalElection,
    errors: set[FileImportError]
) -> None:
    """ Helper function to import election results specific to proportional
    elections.

    """
    election_result.invalid_votes = 0
    election_result.blank_votes = (
        proportional_election
        .count_of_blank_votes_of_changed_ballots_without_list_designation
        or 0)

    existing_candidate_results = {
        result.candidate.candidate_id: result
        for result in election_result.candidate_results
    }
    candidate_results = {}
    candidate_panachage_results = election_result.candidate_panachage_results
    existing_list_results = {
        result.list.list_id: result
        for result in election_result.list_results
    }
    list_results = {}

    # election_result
    for l_result in proportional_election.list_results:
        # List result
        list_id = l_result.list_identification or ''
        list_ = get_list(lists, list_id, errors)
        if not list_:
            return
        list_result = existing_list_results.get(list_id)
        if not list_result:
            list_result = ListResult(list=list_)
            session.add(list_result)
        list_results[list_id] = list_result
        list_result.votes = l_result.count_of_candidate_votes or 0

        # Candidate results
        for c_result in l_result.candidate_results:
            candidate_id = c_result.candidate_identification or ''
            candidate = get_candidate(candidates, candidate_id, errors)
            if not candidate:
                return
            candidate_result = existing_candidate_results.get(candidate_id)
            if not candidate_result:
                candidate_result = CandidateResult(candidate=candidate)
                session.add(candidate_result)
            candidate_results[candidate_id] = candidate_result
            candidate_result.votes = (
                (c_result.count_of_votes_from_unchanged_ballots or 0)
                + (c_result.count_of_votes_from_changed_ballots or 0)
            )

            # Panachage
            p_result = c_result.candidate_list_results_info
            if not p_result:
                continue

            existing_panachage_results = {
                getattr(result.list, 'list_id', ''): result
                for result in candidate_panachage_results
                if result.candidate == candidate
            }
            panachage_results = {}

            # ... blank
            panachage_result = existing_panachage_results.get('')
            if not panachage_result:
                panachage_result = CandidatePanachageResult()
                session.add(panachage_result)
                panachage_result.election_result = election_result
                panachage_result.candidate = candidate
            panachage_results[''] = panachage_result
            panachage_result.votes = (
                p_result
                .count_of_votes_from_ballots_without_list_designation or 0)

            # ... lists
            for source in p_result.candidate_list_results:
                assert source.list_identification
                source_id = source.list_identification
                source_list = get_list(lists, source_id, errors)
                if not source_list:
                    return
                panachage_result = existing_panachage_results.get(source_id)
                if not panachage_result:
                    panachage_result = CandidatePanachageResult()
                    session.add(panachage_result)
                    panachage_result.election_result = election_result
                    panachage_result.candidate = candidate
                    panachage_result.list = source_list
                panachage_results[source_id] = panachage_result
                panachage_result.votes = (
                    source.count_of_votes_from_changed_ballots or 0)

            # ... remove obsolete
            obsolete = set(existing_panachage_results) - set(panachage_results)
            for list_id in obsolete:
                election_result.candidate_panachage_results.remove(
                    existing_panachage_results[list_id]
                )

    election_result.candidate_results = list(candidate_results.values())
    election_result.list_results = list(list_results.values())


def get_candidate(
    candidates: dict[str, Candidate],
    candidate_id: str,
    errors: set[FileImportError]
) -> Candidate | None:
    """ Helper function to retreive a candidate of existing candidates. """

    candidate = candidates.get(candidate_id)
    if not candidate:
        errors.add(
            FileImportError(
                _('Candidate does not exist'),
                filename=candidate_id
            )
        )
    return candidate


def get_list(
    lists: dict[str, List],
    list_id: str,
    errors: set[FileImportError]
) -> List | None:
    """ Helper function to retreive a list of existing lists. """

    list_ = lists.get(list_id)
    if not list_:
        errors.add(
            FileImportError(
                _('List does not exist'),
                filename=list_id
            )
        )
    return list_

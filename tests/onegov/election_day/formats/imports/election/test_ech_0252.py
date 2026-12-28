import pytest
from io import BytesIO
from onegov.election_day.formats import import_ech
from onegov.election_day.models import Canton
from onegov.election_day.models import Election
from xsdata_ech.e_ch_0155_5_2 import ElectionDescriptionInformationType
from xsdata_ech.e_ch_0155_5_2 import SexType
from xsdata_ech.e_ch_0155_5_2 import TypeOfElectionType
from xsdata_ech.e_ch_0252_2_0 import CandidateType
from xsdata_ech.e_ch_0252_2_0 import Delivery
from xsdata_ech.e_ch_0252_2_0 import DomainOfInfluenceType
from xsdata_ech.e_ch_0252_2_0 import DomainOfInfluenceTypeType
from xsdata_ech.e_ch_0252_2_0 import ElectionGroupInfoType
from xsdata_ech.e_ch_0252_2_0 import ElectionType
from xsdata_ech.e_ch_0252_2_0 import EventElectionInformationDeliveryType
from xsdata_ech.e_ch_0058_5_0 import HeaderType
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.models.datatype import XmlDate


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def _candidate_delivery(candidates: list[CandidateType]) -> Delivery:
    ElectionGroup = ElectionGroupInfoType.ElectionGroup
    ElectionDesc = ElectionDescriptionInformationType
    ElectionInfo = ElectionDesc.ElectionDescriptionInfo

    return Delivery(
        delivery_header=HeaderType(),
        election_information_delivery=EventElectionInformationDeliveryType(
            canton_id=9,
            polling_day=XmlDate(2023, 1, 1),
            number_of_entries=1,
            election_group_info=[
                ElectionGroupInfoType(
                    election_group=ElectionGroup(
                        domain_of_influence=DomainOfInfluenceType(
                            domain_of_influence_type=DomainOfInfluenceTypeType.MU,
                            domain_of_influence_identification='1701',
                            domain_of_influence_name='Test'
                        ),
                        election_information=[
                            ElectionGroup.ElectionInformation(
                                election=ElectionType(
                                    election_identification='e-1',
                                    type_of_election=TypeOfElectionType.VALUE_2,
                                    number_of_mandates=1,
                                    election_description=ElectionDesc(
                                        election_description_info=[
                                            ElectionInfo(
                                                language='de',
                                                election_description='e-1',
                                            )
                                        ]
                                    )
                                ),
                                candidate=candidates
                            )
                        ]
                    )
                )
            ]
        )
    )


def _candidate(
    id_: str,
    first_name: str | None,
    call_name: str | None,
    family_name: str,
    date_of_birth: XmlDate | None,
    sex: SexType | None
) -> CandidateType:
    return CandidateType(
        candidate_identification=id_,
        first_name=first_name,
        call_name=call_name,
        family_name=family_name,
        date_of_birth=date_of_birth,
        sex=sex
    )


@pytest.mark.parametrize('candidates,expected', [
    # all information given -> no error
    ([_candidate('cand-1', 'Mänz', None, 'Müller',
                 XmlDate(1980, 1, 1), SexType.VALUE_1)], []),
    # missing date of birth
    ([_candidate('cand-1', 'Hans', 'Fränz', 'Müller', None, SexType.VALUE_1)],
     ['Candidate cand-1 is missing a date of birth.']),
    # missing sex
    ([_candidate('cand-1', None, 'Urs', 'Müller', XmlDate(1980, 1, 1), None)],
     ['Candidate cand-1 is missing a sex.']),
    # both missing, across two candidates
    ([_candidate('cand-1', None, 'Fränz', 'Müller', None, SexType.VALUE_1),
      _candidate('cand-2', None, 'Urs', 'Müller', XmlDate(1980, 1, 1), None)],
     ['Candidate cand-1 is missing a date of birth.',
      'Candidate cand-2 is missing a sex.']),
])
def test_import_ech_candidate_missing_fields(
    session: Session,
    candidates: list[CandidateType],
    expected: list[str]
) -> None:
    # missing candidate fields must be import errors, not crashes
    principal = Canton(canton='zg')
    serializer = XmlSerializer(config=SerializerConfig())

    delivery = _candidate_delivery(candidates)
    errors, updated_set, deleted = import_ech(
        principal,
        BytesIO(serializer.render(delivery).encode()),
        session,
        'de_CH'
    )
    assert sorted(
        e.error.interpolate() for e in errors  # type:ignore[attr-defined]
    ) == expected


@pytest.mark.parametrize('first_name,call_name,family_name,expected', [
    # firstName is used when present (BS delivers firstName, no callName)
    ('Eva', '', 'Herzog', ('Eva', 'Herzog')),
    ('Balz', None, 'Herter', ('Balz', 'Herter')),
    # falls back to callName when firstName is missing
    (None, 'Mänz', 'Müller', ('Mänz', 'Müller')),
    ('', 'Urs', 'Meier', ('Urs', 'Meier')),
    # firstName wins over callName when both are present
    ('Eva', 'Evi', 'Herzog', ('Eva', 'Herzog')),
    # names with special characters and whitespace are kept verbatim
    ('Jean-Pierre', None, "O'Brien-Müller", ('Jean-Pierre', "O'Brien-Müller")),
    ('José María', 'Pepe', 'Fernández', ('José María', 'Fernández')),
])
def test_import_ech_candidate_names(
    session: Session,
    first_name: str | None,
    call_name: str | None,
    family_name: str,
    expected: tuple[str, str]
) -> None:
    # regression OGC-3763: BS delivers candidate names via firstName without
    # callName, which previously resulted in empty first names
    principal = Canton(canton='zg')
    serializer = XmlSerializer(config=SerializerConfig())

    delivery = _candidate_delivery([
        _candidate(
            'cand-1', first_name, call_name, family_name,
            XmlDate(1980, 1, 1), SexType.VALUE_1
        )
    ])
    errors, updated, deleted = import_ech(
        principal,
        BytesIO(serializer.render(delivery).encode()),
        session,
        'de_CH'
    )
    assert not errors
    election = next(iter(updated))
    assert isinstance(election, Election)
    candidate = election.candidates[0]
    assert (candidate.first_name, candidate.family_name) == expected

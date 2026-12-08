from io import BytesIO
from onegov.election_day.formats import import_ech
from onegov.election_day.models import Canton
from onegov.election_day.models import Election
from onegov.election_day.models import ElectionCompound
from xsdata_ech.e_ch_0155_5_2 import ElectionDescriptionInformationType
from xsdata_ech.e_ch_0155_5_2 import TypeOfElectionType
from xsdata_ech.e_ch_0252_2_0 import CountingCircleResultType
from xsdata_ech.e_ch_0252_2_0 import CountingCircleType
from xsdata_ech.e_ch_0252_2_0 import Delivery
from xsdata_ech.e_ch_0252_2_0 import DomainOfInfluenceType
from xsdata_ech.e_ch_0252_2_0 import DomainOfInfluenceTypeType
from xsdata_ech.e_ch_0252_2_0 import (
    ElectionAssociationDescriptionInformationType,
)
from xsdata_ech.e_ch_0252_2_0 import ElectionAssociationType
from xsdata_ech.e_ch_0252_2_0 import ElectionGroupInfoType
from xsdata_ech.e_ch_0252_2_0 import ElectionType
from xsdata_ech.e_ch_0252_2_0 import EventElectionInformationDeliveryType
from xsdata_ech.e_ch_0252_2_0 import EventElectionResultDeliveryType
from xsdata_ech.e_ch_0058_5_0 import HeaderType
from xsdata.formats.dataclass.serializers import XmlSerializer
from xsdata.formats.dataclass.serializers.config import SerializerConfig
from xsdata.models.datatype import XmlDate


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.orm import Session


def create_delivery(
    compounds: list[str],
    elections: list[tuple[str, str | None]]
) -> Delivery:

    ElectionGroup = ElectionGroupInfoType.ElectionGroup
    ElectionDesc = ElectionDescriptionInformationType
    ElectionInfo = ElectionDesc.ElectionDescriptionInfo

    return Delivery(
        delivery_header=HeaderType(),
        election_information_delivery=EventElectionInformationDeliveryType(
            canton_id=9,
            polling_day=XmlDate(2023, 1, 1),
            number_of_entries=len(elections),
            election_association=[
                ElectionAssociationType(
                    election_association_id=identification,
                    election_association_description=[
                        ElectionAssociationDescriptionInformationType(
                            language='de',
                            election_association_description=identification
                        )
                    ]
                ) for identification in compounds
            ],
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
                                    election_identification=id_,
                                    type_of_election=(
                                        TypeOfElectionType.VALUE_2
                                    ),
                                    number_of_mandates=1,
                                    election_description=ElectionDesc(
                                        election_description_info=[
                                            ElectionInfo(
                                                language='de',
                                                election_description=id_,
                                            )
                                        ]
                                    )
                                ),
                                referenced_election_association_id=association
                            )
                            for id_, association in elections
                        ]
                    )
                )
            ]
        )
    )


def test_import_ech_compound(session: Session) -> None:
    principal = Canton(canton='zg')
    serializer = XmlSerializer(config=SerializerConfig())

    # initial
    delivery = create_delivery(
        ['c-1', 'c-2', 'c-3'],
        [('e-1', 'c-1'), ('e-2', 'c-1'), ('e-3', 'c-2'), ('e-4', None)]
    )
    errors, updated_set, deleted = import_ech(
        principal,
        BytesIO(serializer.render(delivery).encode()),
        session,
        'de_CH'
    )
    # the compound relationships must be populated in-memory right after the
    # import (before any flush/expire), as archive updates rely on them
    fresh: dict[str, Any] = {item.id: item for item in updated_set}
    assert {e.id for e in fresh['c-1'].elections} == {'e-1', 'e-2'}
    session.flush()
    session.expire_all()
    assert not errors
    assert not deleted
    assert len(updated_set) == 7
    updated: dict[str, Any] = {item.id: item for item in updated_set}
    assert updated['c-1'].domain == 'canton'
    assert set(updated['c-1'].elections) == {updated['e-1'], updated['e-2']}
    assert updated['c-2'].domain == 'canton'
    assert updated['c-2'].elections == [updated['e-3']]
    assert updated['c-3'].domain == 'canton'
    assert updated['c-3'].elections == []
    assert updated['e-1'].domain == 'municipality'
    assert updated['e-2'].domain == 'municipality'
    assert updated['e-3'].domain == 'municipality'
    assert updated['e-3'].domain == 'municipality'

    # update — only obsolete compounds are deleted, not elections
    delivery = create_delivery(
        ['c-1', 'c-3'],
        [('e-1', 'c-1'), ('e-2', 'c-3')]
    )
    errors, updated_set, deleted = import_ech(
        principal,
        BytesIO(serializer.render(delivery).encode()),
        session,
        'de_CH'
    )
    session.flush()
    session.expire_all()
    assert not errors
    assert len(deleted) == 1
    assert {item.id for item in deleted} == {'c-2'}
    assert len(updated_set) == 4
    updated = {item.id: item for item in updated_set}
    assert updated['c-1'].elections == [updated['e-1']]
    assert updated['c-3'].elections == [updated['e-2']]


def _bz_info_delivery(id_: str, counting_circles: list[int]) -> Delivery:
    ElectionGroup = ElectionGroupInfoType.ElectionGroup
    ElectionDesc = ElectionDescriptionInformationType
    ElectionInfo = ElectionDesc.ElectionDescriptionInfo

    return Delivery(
        delivery_header=HeaderType(),
        election_information_delivery=EventElectionInformationDeliveryType(
            canton_id=20,
            polling_day=XmlDate(2023, 1, 1),
            number_of_entries=1,
            election_group_info=[
                ElectionGroupInfoType(
                    counting_circle=[
                        CountingCircleType(counting_circle_id=str(cc))
                        for cc in counting_circles
                    ],
                    election_group=ElectionGroup(
                        domain_of_influence=DomainOfInfluenceType(
                            domain_of_influence_type=(
                                DomainOfInfluenceTypeType.BZ
                            ),
                            domain_of_influence_identification='arbon',
                            domain_of_influence_name='Arbon'
                        ),
                        election_information=[
                            ElectionGroup.ElectionInformation(
                                election=ElectionType(
                                    election_identification=id_,
                                    type_of_election=(
                                        TypeOfElectionType.VALUE_2
                                    ),
                                    number_of_mandates=1,
                                    election_description=ElectionDesc(
                                        election_description_info=[
                                            ElectionInfo(
                                                language='de',
                                                election_description=id_,
                                            )
                                        ]
                                    )
                                )
                            )
                        ]
                    )
                )
            ]
        )
    )


def _bz_result_delivery(id_: str, counting_circles: list[int]) -> Delivery:
    ElectionResult = (
        EventElectionResultDeliveryType.ElectionGroupResult.ElectionResult
    )
    return Delivery(
        delivery_header=HeaderType(),
        election_result_delivery=EventElectionResultDeliveryType(
            canton_id=20,
            polling_day=XmlDate(2023, 1, 1),
            number_of_entries=1,
            election_group_result=[
                EventElectionResultDeliveryType.ElectionGroupResult(
                    election_result=[
                        ElectionResult(
                            election_identification=id_,
                            counting_circle_result=[
                                # result_data=None -> uncounted, skips parsing
                                CountingCircleResultType(
                                    counting_circle=CountingCircleType(
                                        counting_circle_id=str(cc)
                                    ),
                                    result_data=None
                                )
                                for cc in counting_circles
                            ]
                        )
                    ]
                )
            ]
        )
    )


def test_import_ech_district_election_results(session: Session) -> None:
    # a district (BZ) election must only ever pad its own district, never the
    # whole canton; otherwise the padded uncounted entities keep the status at
    # 'interim' forever
    principal = Canton(canton='tg')
    serializer = XmlSerializer(config=SerializerConfig())

    # info: counting circles share one district -> domain='district'
    info = _bz_info_delivery('e-1', [4401, 4406])
    errors, updated_set, deleted = import_ech(
        principal,
        BytesIO(serializer.render(info).encode()),
        session,
        'de_CH'
    )
    assert not errors
    updated: dict[str, Any] = {item.id: item for item in updated_set}
    election = updated['e-1']
    assert election.domain == 'district'
    assert election.domain_segment == 'Arbon'
    session.flush()

    # results: only two of the district's members delivered, both uncounted
    results = _bz_result_delivery('e-1', [4401, 4406])
    errors, _updated, deleted = import_ech(
        principal,
        BytesIO(serializer.render(results).encode()),
        session,
        'de_CH'
    )
    assert not errors
    session.flush()
    session.expire_all()

    election = session.query(Election).filter_by(id='e-1').one()
    arbon = {
        entity_id
        for entity_id, entity in principal.entities[2023].items()
        if entity.get('district') == 'Arbon'
    }
    assert len(arbon) == 12
    # padding stays within Arbon (12), not the whole canton (80)
    assert {result.entity_id for result in election.results} == arbon


def test_import_ech_compound_last_result_change(session: Session) -> None:
    # a result delivery must propagate its member elections' last result
    # change up to the compound, otherwise its status callout stays blank
    principal = Canton(canton='zg')
    serializer = XmlSerializer(config=SerializerConfig())

    info = create_delivery(['c-1'], [('e-1', 'c-1')])
    errors, _updated, _deleted = import_ech(
        principal,
        BytesIO(serializer.render(info).encode()),
        session,
        'de_CH'
    )
    assert not errors

    # no results yet -> nothing to show
    compound = session.query(ElectionCompound).filter_by(id='c-1').one()
    assert compound.last_result_change is None
    session.flush()

    results = _bz_result_delivery('e-1', [1701])
    errors, _updated, _deleted = import_ech(
        principal,
        BytesIO(serializer.render(results).encode()),
        session,
        'de_CH'
    )
    assert not errors
    session.flush()
    session.expire_all()

    election = session.query(Election).filter_by(id='e-1').one()
    compound = session.query(ElectionCompound).filter_by(id='c-1').one()
    assert election.last_result_change is not None
    assert compound.last_result_change == election.last_result_change

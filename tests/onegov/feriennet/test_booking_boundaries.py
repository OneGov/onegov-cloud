import re

from onegov.activity import Booking
from onegov.activity.matching.score import PreferGroups
from onegov.feriennet.models import GroupInvite


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from onegov.activity.models import Occasion
    from uuid import UUID
    from .conftest import Client, Scenario


GROUP_CODE = 'AAA-BBB-CCC'
NOT_PERMITTED = 'Keine Berechtigung um diese Person zu der Gruppe hinzuzufügen'


def csrf_token(client: Client) -> str:
    page = client.get('/my-bookings')
    match = re.search(r'csrf-token=([\w.\-]+)', page.text)
    assert match is not None
    return match.group(1)


def add_group_with_unrelated_occasion(
    scenario: Scenario,
) -> tuple[Occasion, Occasion]:
    """Adds a group of two bookings for a fishing occasion and an unrelated
    hiking occasion (both in a period in the wishlist phase).

    """
    scenario.add_period(confirmed=False)
    scenario.add_activity(title='Fishing', state='accepted')
    fishing = scenario.add_occasion()
    scenario.add_user(username='victim@example.org', role='member')
    scenario.add_attendee(name='Victim One')
    scenario.add_booking(state='open', group_code=GROUP_CODE)
    scenario.add_attendee(name='Victim Two')
    scenario.add_booking(state='open', group_code=GROUP_CODE)

    scenario.add_activity(title='Hiking', state='accepted')
    hiking = scenario.add_occasion()
    return fishing, hiking


def test_join_group_rejects_booking_of_other_occasion(
    client: Client, scenario: Scenario
) -> None:

    fishing, hiking = add_group_with_unrelated_occasion(scenario)
    victim = scenario.bookings[0]

    scenario.add_user(username='attacker@example.org', role='member')
    child = scenario.add_attendee(name='Attacker Child')
    other_occasion = scenario.add_booking(state='open', occasion=hiking)

    # the same activity in an inactive period
    scenario.add_period(active=False)
    scenario.add_occasion(activity=fishing.activity)
    other_period = scenario.add_booking(state='open', attendee=child)

    scenario.add_attendee(name='Attacker Sibling')
    same_occasion = scenario.add_booking(state='open', occasion=fishing)

    scenario.session.flush()
    victim_id, fishing_id = victim.id, fishing.id
    rejected = (other_occasion.id, other_period.id)
    accepted = same_occasion.id
    scenario.commit()

    def victim_score() -> float:
        session = scenario.session
        session.expire_all()
        booking = session.get(Booking, victim_id)
        assert booking is not None
        return PreferGroups.from_session(session)(booking)

    score = victim_score()

    client.login('attacker@example.org', 'hunter2')
    token = csrf_token(client)
    client.get(f'/join/{GROUP_CODE}')

    for booking_id in rejected:
        client.post(
            f'/join/{GROUP_CODE}/join',
            {'booking_id': booking_id.hex, 'csrf-token': token},
        )
        assert NOT_PERMITTED in client.get('/my-bookings')

    session = scenario.session
    session.expire_all()
    for booking_id in rejected:
        booking = session.get(Booking, booking_id)
        assert booking is not None
        assert booking.group_code is None

    assert victim_score() == score

    invite = GroupInvite(session, GROUP_CODE, 'victim@example.org')
    assert invite.occasion.id == fishing_id

    # an own booking for the occasion of the group may still join
    client.post(
        f'/join/{GROUP_CODE}/join',
        {'booking_id': accepted.hex, 'csrf-token': token},
    )

    session.expire_all()
    booking = session.get(Booking, accepted)
    assert booking is not None
    assert booking.group_code == GROUP_CODE


def test_book_occasion_ignores_group_code_of_other_occasion(
    client: Client, scenario: Scenario
) -> None:

    fishing, hiking = add_group_with_unrelated_occasion(scenario)

    scenario.add_user(username='attacker@example.org', role='member')
    child = scenario.add_attendee(name='Attacker Child')

    scenario.session.flush()
    child_id = child.id
    fishing_id, hiking_id = fishing.id, hiking.id
    scenario.commit()

    client.login('attacker@example.org', 'hunter2')

    for occasion_id in (hiking_id, fishing_id):
        page = client.get(
            f'/occasions/{occasion_id.hex}/book'
            f'?attendee_id={child_id.hex}&group_code={GROUP_CODE}'
        )
        assert page.form['group_code'].value == GROUP_CODE
        page.form.submit().follow()

    session = scenario.session
    session.expire_all()

    def group_code(occasion_id: UUID) -> str | None:
        return (
            session.query(Booking.group_code)
            .filter_by(occasion_id=occasion_id, attendee_id=child_id)
            .scalar()
        )

    assert group_code(hiking_id) is None
    assert group_code(fishing_id) == GROUP_CODE


def test_group_invite_spanning_multiple_occasions(
    client: Client, scenario: Scenario
) -> None:

    fishing, hiking = add_group_with_unrelated_occasion(scenario)

    # a corrupted group, created before group joins were validated
    scenario.add_user(username='attacker@example.org', role='member')
    scenario.add_attendee(name='Attacker Child')
    scenario.add_booking(state='open', occasion=hiking, group_code=GROUP_CODE)

    scenario.session.flush()
    fishing_id = fishing.id
    scenario.commit()

    invite = GroupInvite(scenario.session, GROUP_CODE, 'victim@example.org')
    assert invite.occasion.id == fishing_id

    client.login('victim@example.org', 'hunter2')
    page = client.get(f'/join/{GROUP_CODE}')
    assert 'Fishing' in page.pyquery('h3').text()


def test_booking_attendee_and_calendar_boundaries(
    client: Client, scenario: Scenario
) -> None:

    scenario.add_period(confirmed=True)
    scenario.add_activity(title='Fishing', state='accepted')
    scenario.add_occasion()
    scenario.add_user(username='victim@example.org', role='member')
    attendee = scenario.add_attendee(name='Victim Child')
    booking = scenario.add_booking(state='accepted')
    scenario.add_user(username='attacker@example.org', role='member')

    scenario.session.flush()
    attendee_id, booking_id = attendee.id.hex, booking.id.hex
    calendar_token = attendee.subscription_token
    scenario.commit()

    client.get(f'/calendar/attendee/{calendar_token}')
    client.get(f'/calendar/attendee/{attendee_id}', status=404)

    client.login('attacker@example.org', 'hunter2')
    page = client.get('/my-bookings?username=victim@example.org')
    assert 'Victim Child' not in page

    client.get(f'/attendee/{attendee_id}', status=403)
    client.post(f'/booking/{booking_id}/toggle-star', status=403)
    client.post(f'/booking/{booking_id}/cancel', status=403)
    client.delete(f'/booking/{booking_id}', status=403)

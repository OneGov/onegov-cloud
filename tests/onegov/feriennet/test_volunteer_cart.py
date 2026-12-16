import pytest

from datetime import datetime, time, timedelta
from onegov.activity import Volunteer
from onegov.activity.types import BoundedIntegerRange
from onegov.ticket import TicketCollection


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from webtest import TestResponse
    from .conftest import Client, Scenario


def set_volunteers_setting(client: Client, setting: str) -> None:
    admin = client.spawn()
    admin.login_admin()
    page = admin.get('/feriennet-settings')
    page.form['volunteers'] = setting
    page.form.submit()


def add_to_cart(client: Client, need_id: str) -> TestResponse:
    return client.post(f'/volunteer-cart-action/add/{need_id}')


def submit_cart(client: Client) -> TestResponse:
    page = client.get('/volunteer-cart/submit')
    page.form['first_name'] = 'Test'
    page.form['last_name'] = 'Volunteer'
    page.form['birth_date'] = '2000-01-01'
    page.form['address'] = 'Test street'
    page.form['zip_code'] = '8000'
    page.form['place'] = 'Test city'
    page.form['email'] = 'volunteer@example.org'
    page.form['phone'] = '041 222 22 22'
    return page.form.submit()


def registered_need_ids(scenario: Scenario) -> set[str]:
    return {
        need_id.hex for need_id, in scenario.session.query(Volunteer.need_id)
    }


def add_eligible_need(scenario: Scenario, title: str) -> str:
    period = scenario.latest_period
    assert period is not None
    # one day apart, so the needs don't overlap in the cart
    start = datetime.combine(period.execution_start, time(10)) + timedelta(
        days=len(scenario.occasions)
    )

    scenario.add_activity(title=title, state='accepted')
    scenario.add_occasion(dates=[(start, start + timedelta(hours=2))])
    need = scenario.add_need(
        name='Helper', number=BoundedIntegerRange(1, 3), accept_signups=True
    )
    scenario.session.flush()
    return need.id.hex


def test_volunteer_cart_rejects_hidden_need(
    client: Client, scenario: Scenario
) -> None:
    # archived activity in an archived period with signups closed and the
    # volunteer feature disabled, the need id is only known from the past
    scenario.add_period(
        title='Archived', confirmed=True, finalized=True, archived=True
    )
    scenario.add_activity(title='Private archived activity', state='archived')
    scenario.add_occasion()
    need = scenario.add_need(
        name='Closed volunteer need',
        number=BoundedIntegerRange(1, 3),
        accept_signups=False,
    )
    scenario.session.flush()
    need_id = need.id.hex
    scenario.commit()

    client.get('/activity/private-archived-activity', status=404)

    result = add_to_cart(client, need_id)
    assert result.json['success'] is False
    assert result.json['message'] == (
        'Eintrag konnte nicht hinzugefügt werden. Er ist nicht verfügbar.'
    )

    assert client.get('/volunteer-cart').json == []

    submit_cart(client)
    assert scenario.session.query(Volunteer).count() == 0
    session = client.app.session()
    assert TicketCollection(session).by_handler_code('VOL') == []


def test_volunteer_cart_rejects_unknown_need(
    client: Client, scenario: Scenario
) -> None:
    scenario.add_period(title='Current', confirmed=True)
    add_eligible_need(scenario, 'Zoo')
    scenario.commit()
    set_volunteers_setting(client, 'enabled')

    result = add_to_cart(client, '0' * 32)
    assert result.json['success'] is False
    assert client.get('/volunteer-cart').json == []


@pytest.mark.parametrize(
    'condition',
    [
        'eligible',
        'feature_disabled',
        'feature_admins_only',
        'activity_preview',
        'activity_archived',
        'period_inactive',
        'period_archived',
        'signups_closed',
        'occasion_cancelled',
    ],
)
def test_volunteer_cart_eligibility(
    client: Client, scenario: Scenario, condition: str
) -> None:

    scenario.add_period(title='Current', confirmed=True)

    if condition == 'period_inactive':
        scenario.add_period(title='Other', active=False)
    elif condition == 'period_archived':
        scenario.add_period(title='Old', active=False, archived=True)

    need_id = add_eligible_need(scenario, 'Zoo')

    if condition == 'activity_preview':
        scenario.latest_activity.state = 'preview'  # type: ignore[union-attr]
    elif condition == 'activity_archived':
        scenario.latest_activity.state = 'archived'  # type: ignore[union-attr]
    elif condition == 'signups_closed':
        scenario.latest_need.accept_signups = False  # type: ignore[union-attr]
    elif condition == 'occasion_cancelled':
        scenario.latest_occasion.cancelled = True  # type: ignore[union-attr]

    scenario.commit()

    set_volunteers_setting(
        client,
        {
            'feature_disabled': 'disabled',
            'feature_admins_only': 'admins',
        }.get(condition, 'enabled'),
    )

    listing = client.get('/activities/volunteer', expect_errors=True)
    listed = f'data-need="{need_id}"' in listing
    result = add_to_cart(client, need_id)
    cart = client.get('/volunteer-cart').json
    submit_cart(client)

    # the cart accepts exactly what the public listing offers
    assert listed is result.json['success']

    if condition == 'eligible':
        assert result.json['success'] is True
        assert [item['need_id'] for item in cart] == [need_id]
        assert registered_need_ids(scenario) == {need_id}
    else:
        assert result.json['success'] is False
        assert cart == []
        assert registered_need_ids(scenario) == set()


@pytest.mark.parametrize(
    'change',
    [
        'feature_disabled',
        'activity_archived',
        'period_archived',
        'signups_closed',
        'occasion_cancelled',
    ],
)
def test_volunteer_cart_drops_needs_that_became_ineligible(
    client: Client, scenario: Scenario, change: str
) -> None:

    scenario.add_period(title='Current', confirmed=True)
    kept_id = add_eligible_need(scenario, 'Zoo')
    dropped_id = add_eligible_need(scenario, 'Museum')
    scenario.commit()
    set_volunteers_setting(client, 'enabled')

    assert add_to_cart(client, kept_id).json['success'] is True
    assert add_to_cart(client, dropped_id).json['success'] is True
    assert len(client.get('/volunteer-cart').json) == 2

    scenario.refresh()
    if change == 'feature_disabled':
        set_volunteers_setting(client, 'disabled')
    elif change == 'activity_archived':
        scenario.activities[1].state = 'archived'
    elif change == 'period_archived':
        scenario.latest_period.archived = True  # type: ignore[union-attr]
        scenario.latest_period.active = False  # type: ignore[union-attr]
    elif change == 'signups_closed':
        scenario.occasions[1].needs[0].accept_signups = False
    elif change == 'occasion_cancelled':
        scenario.occasions[1].cancelled = True
    scenario.commit()

    cart = client.get('/volunteer-cart').json
    submit_cart(client)

    if change in ('feature_disabled', 'period_archived'):
        # affects both needs
        assert cart == []
        assert registered_need_ids(scenario) == set()
    else:
        assert [item['need_id'] for item in cart] == [kept_id]
        assert registered_need_ids(scenario) == {kept_id}

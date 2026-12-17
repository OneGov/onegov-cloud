from onegov.core.security import Secret
from onegov.org.forms import AgentForm
from onegov.org.models import Agent
from onegov.org.models import Organisation
from onegov.org.views.agent import edit_agent
from onegov.org.views.agent import handle_agents
from onegov.town6 import _
from onegov.town6.app import TownApp
from onegov.town6.layout import SettingsLayout


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.town6.request import TownRequest
    from webob import Response


@TownApp.setting_form(
    model=Organisation,
    name='agents',
    template='agents.pt',
    permission=Secret,
    form=AgentForm,
    setting=_('Agents'),
    icon='fa-robot',
    order=50,
    category=_('Advanced Settings'),
)
def town_handle_agents(
    self: Organisation, request: TownRequest, form: AgentForm
) -> RenderData | Response:
    return handle_agents(
        self, request, form, SettingsLayout(self, request, _('Agents'))
    )


@TownApp.form(
    model=Agent,
    name='edit',
    template='form.pt',
    permission=Secret,
    form=AgentForm,
)
def town_edit_agent(
    self: Agent, request: TownRequest, form: AgentForm
) -> RenderData | Response:
    return edit_agent(
        self, request, form, SettingsLayout(self, request, _('Agents'))
    )

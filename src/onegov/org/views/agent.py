from morepath import redirect
from onegov.core.elements import Confirm
from onegov.core.elements import Intercooler
from onegov.core.elements import Link
from onegov.core.security import Secret
from onegov.org import _
from onegov.org.models.agent import AGENT_ACTIONS
from onegov.org.app import OrgApp
from onegov.org.forms import AgentForm
from onegov.org.layout import SettingsLayout
from onegov.org.models import Agent
from onegov.org.models import AgentRun
from onegov.org.models import Organisation
from onegov.ticket import handlers
from sqlalchemy.orm import joinedload


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from markupsafe import Markup
    from onegov.core.types import RenderData
    from onegov.org.request import OrgRequest
    from webob import Response


RECENT_RUNS = 30


def agent_links(
    agent: Agent, request: OrgRequest, layout: SettingsLayout
) -> list[Markup]:
    return [
        Link(_('Edit'), request.link(agent, 'edit'))(layout),
        Link(
            _('Delete'),
            layout.csrf_protected_url(request.link(agent)),
            traits=(
                Confirm(
                    _('Do you really want to delete this agent?'),
                    _('This cannot be undone.'),
                    _('Delete agent'),
                    _('Cancel'),
                ),
                Intercooler(
                    request_method='DELETE',
                    redirect_after=request.link(request.app.org, 'agents'),
                ),
            ),
        )(layout),
    ]


@OrgApp.setting_form(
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
def handle_agents(
    self: Organisation,
    request: OrgRequest,
    form: AgentForm,
    layout: SettingsLayout | None = None,
) -> RenderData | Response:

    if form.submitted(request):
        agent = Agent()
        form.populate_obj(agent)
        request.session.add(agent)
        request.success(_('Added a new agent'))
        return redirect(request.link(self, 'agents'))

    layout = layout or SettingsLayout(self, request, _('Agents'))
    agents = request.session.query(Agent).order_by(Agent.name).all()
    runs = (
        request.session.query(AgentRun)
        .options(joinedload(AgentRun.agent), joinedload(AgentRun.ticket))
        .order_by(AgentRun.created.desc())
        .limit(RECENT_RUNS)
        .all()
    )

    return {
        'title': _('Agents'),
        'layout': layout,
        'form': form,
        'agents': agents,
        'links': {
            agent.id: agent_links(agent, request, layout) for agent in agents
        },
        'runs': runs,
        'code_label': lambda code: handlers.code_label(request, code),
        'action_labels': {
            'none': request.translate(_('No action')),
            **{
                action: request.translate(label)
                for action, (label, description) in AGENT_ACTIONS.items()
            },
        },
    }


@OrgApp.form(
    model=Agent,
    name='edit',
    template='form.pt',
    permission=Secret,
    form=AgentForm,
)
def edit_agent(
    self: Agent,
    request: OrgRequest,
    form: AgentForm,
    layout: SettingsLayout | None = None,
) -> RenderData | Response:

    if form.submitted(request):
        form.populate_obj(self)
        request.success(_('Your changes were saved'))
        return redirect(request.link(request.app.org, 'agents'))

    if not form.errors:
        form.process(obj=self)

    layout = layout or SettingsLayout(self, request, _('Agents'))

    return {'title': self.name, 'layout': layout, 'form': form}


@OrgApp.view(model=Agent, request_method='DELETE', permission=Secret)
def delete_agent(self: Agent, request: OrgRequest) -> None:
    request.assert_valid_csrf_token()

    request.session.delete(self)
    request.success(_('The agent was deleted'))

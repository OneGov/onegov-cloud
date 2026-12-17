from onegov.form import Form
from onegov.form.fields import MultiCheckboxField
from onegov.form.filters import strip_whitespace
from onegov.org import _
from onegov.org.models.agent import AGENT_ACTIONS
from onegov.ticket import handlers
from wtforms.fields import BooleanField
from wtforms.fields import SelectChoice
from wtforms.fields import StringField
from wtforms.fields import TextAreaField
from wtforms.validators import DataRequired
from wtforms.validators import InputRequired


from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from onegov.org.request import OrgRequest


TASK_DESCRIPTION = _(
    'Describe which tickets the agent should act on and how. The ticket '
    'content is passed to the language model of Infomaniak.'
)

EXAMPLE_TASK = _(
    'Recognize spam in reported changes. Spam is, for instance, '
    'advertising, links to adult websites or text unrelated to the person '
    'or organisation, such as foreign addresses and phone numbers. Archive '
    'such tickets and give a short reason in English. If the report is '
    'genuine or you are unsure, take no action.'
)


class AgentForm(Form):

    request: OrgRequest

    name = StringField(
        label=_('Name'),
        # NOTE: We need both because of strip_whitespace
        validators=[InputRequired(), DataRequired()],
        filters=(strip_whitespace,),
    )

    prompt = TextAreaField(
        label=_('Task'),
        validators=[InputRequired(), DataRequired()],
        filters=(strip_whitespace,),
        render_kw={'rows': 10},
    )

    handler_codes = MultiCheckboxField(
        label=_('Ticket types'), validators=[InputRequired()]
    )

    actions = MultiCheckboxField(
        label=_('Allowed actions'), validators=[InputRequired()]
    )

    active = BooleanField(label=_('Active'), default=True)

    def on_request(self) -> None:
        translate = self.request.translate
        self.prompt.description = (
            f'{translate(TASK_DESCRIPTION)}\n\n'
            f'**{translate(_("Example"))}:** {translate(EXAMPLE_TASK)}'
        )
        self.handler_codes.choices = [
            SelectChoice(code, label)
            for code in sorted(handlers.registry)
            # the registry is global, codes without a label are not used here
            if (label := handlers.code_label(self.request, code)) != code
        ]
        self.actions.choices = [
            SelectChoice(action, self.request.translate(label))
            for action, (label, description) in AGENT_ACTIONS.items()
        ]

from __future__ import annotations

from onegov.core.security import Public
from onegov.form import SurveyDefinition
from onegov.org.views.survey_definition import (
    handle_defined_survey)
from onegov.town6.layout import SurveySubmissionLayout
from onegov.town_bs import TownBsApp


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.form import Form
    from onegov.town6.request import TownRequest
    from webob import Response


@TownBsApp.form(
    model=SurveyDefinition,
    template='form.pt',
    permission=Public,
    form=lambda self, request: self.form_class
)
def town_handle_defined_survey(
    self: SurveyDefinition,
    request: TownRequest,
    form: Form
) -> RenderData | Response:

    result = handle_defined_survey(
        self, request, form, SurveySubmissionLayout(self, request))
    if isinstance(result, dict):
        result['floating_labels'] = False
    return result

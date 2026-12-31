from __future__ import annotations

from onegov.core.security import Public
from onegov.form import SurveySubmissionWindow
from onegov.org.views.survey_submission_window import (
    view_submission_window_survey)
from onegov.town6.layout import SurveySubmissionWindowLayout
from onegov.town_bs import TownBsApp


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.form import Form
    from onegov.town6.request import TownRequest
    from webob import Response


@TownBsApp.form(
    model=SurveySubmissionWindow,
    template='form.pt',
    permission=Public,
    form=lambda self, request: self.survey.form_class
)
def town_view_submission_window_survey(
    self: SurveySubmissionWindow,
    request: TownRequest,
    form: Form
) -> RenderData | Response:

    result = view_submission_window_survey(
        self, request, form, SurveySubmissionWindowLayout(self, request))
    if isinstance(result, dict):
        result['floating_labels'] = False
    return result

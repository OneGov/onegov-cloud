from __future__ import annotations

from onegov.core.security import Public, Private
from onegov.form import FormCollection
from onegov.form.collection import SurveyCollection
from onegov.org.views.form_collection import (view_form_collection,
                                              view_survey_collection)
from onegov.town_bs import TownBsApp
from onegov.town6.layout import FormCollectionLayout, SurveyCollectionLayout


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.town6.request import TownRequest
    from webob import Response


@TownBsApp.html(model=FormCollection, template='forms.pt', permission=Public)
def town_view_form_collection(
    self: FormCollection,
    request: TownRequest
) -> RenderData | Response:

    # the layout includes jQuery, which has to be loaded before multicheckbox
    layout = FormCollectionLayout(self, request)

    request.include('form-modal')
    request.include('multicheckbox')
    request.include('lazy-wolves')

    return view_form_collection(self, request, layout)


@TownBsApp.html(model=SurveyCollection, template='surveys.pt',
              permission=Private)
def town_view_survey_collection(
    self: SurveyCollection,
    request: TownRequest
) -> RenderData:

    request.include('lazy-wolves')
    result = view_survey_collection(
        self, request, SurveyCollectionLayout(self, request))

    # surveys have their own page, so the links don't open a modal
    result['modal_url'] = lambda survey: None
    result['lead_func'] = lambda survey: survey.meta.get('lead') or ''
    return result

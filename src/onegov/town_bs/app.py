from __future__ import annotations

from datetime import datetime

import pytz
from sedate import replace_timezone

from onegov.core import utils
from onegov.core.i18n import default_locale_negotiator
from onegov.core.orm import orm_cached
from onegov.core.templates import render_template
from onegov.core.utils import module_path
from onegov.bootstrap.integration import BootstrapApp
from onegov.form.collection import FormCollection
from onegov.town6.app import TownApp
from onegov.org.app import get_i18n_localedirs as get_org_i18n_localedirs
from onegov.town6.custom import get_api_endpoints
from onegov.town6.custom import get_global_tools, get_modules
from onegov.town6.initial_content import create_new_organisation
from onegov.town_bs.theme import TownBsTheme
from webob import Response


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from onegov.api.models import ApiEndpoint
    from onegov.core.types import RenderData
    from onegov.org.exceptions import MTANAccessLimitExceeded
    from onegov.org.models import Organisation
    from onegov.town6.request import TownRequest


class TownBsApp(TownApp, BootstrapApp):

    @property
    def framework_asset(self) -> str:
        return 'bootstrap'

    def configure_organisation(
        self,
        *,
        enable_user_registration: bool = False,
        enable_yubikey: bool = True,
        disable_password_reset: bool = False,
        **cfg: Any
    ) -> None:
        super().configure_organisation(
            enable_user_registration=enable_user_registration,
            enable_yubikey=enable_yubikey,
            disable_password_reset=disable_password_reset,
            **cfg
        )

    @property
    def font_family(self) -> str | None:
        return self.theme_options.get('body-font-family-ui')

    def chat_open(self, request: TownRequest) -> bool:
        if not request.app.org.specific_opening_hours:
            return True
        opening_hours = request.app.org.opening_hours_chat
        tz = pytz.timezone('Europe/Zurich')
        now = datetime.now(tz=tz)
        if opening_hours:
            for day, start, end in opening_hours:
                if str(now.weekday()) == day:
                    open = replace_timezone(
                        datetime(now.year, now.month, now.day,
                                 int(start.split(':')[0]),
                                 int(start.split(':')[1])), tz)
                    close = replace_timezone(
                        datetime(now.year, now.month, now.day,
                                 int(end.split(':')[0]),
                                 int(end.split(':')[1])), tz)
                    if now > open and now < close:
                        return True
        return False

    @orm_cached(policy='on-table-change:forms')
    def has_forms(self) -> bool:
        return (
            FormCollection(self.session()).definitions.query().first()
            is not None
        )


@TownBsApp.webasset_path()
def get_shared_assets_path() -> str:
    return utils.module_path('onegov.shared', 'assets/js')


@TownBsApp.static_directory()
def get_static_directory() -> str:
    return 'static'


@TownBsApp.template_directory()
def get_template_directory() -> str:
    return 'templates'


@TownBsApp.template_variables()
def get_template_variables(request: TownRequest) -> RenderData:
    return {
        'global_tools': tuple(get_global_tools(request)),
        'modules': get_modules(request)
    }


@TownBsApp.setting(section='core', name='theme')
def get_theme() -> TownBsTheme:
    return TownBsTheme()


@TownBsApp.setting(section='i18n', name='locales')
def get_i18n_used_locales() -> set[str]:
    return {'de_CH', 'fr_CH', 'it_CH'}


@TownBsApp.setting(section='i18n', name='localedirs')
def get_i18n_localedirs() -> list[str]:
    return [
        module_path('onegov.town_bs', 'locale'),
        module_path('onegov.town6', 'locale'),
        *get_org_i18n_localedirs()
    ]


@TownBsApp.setting(section='i18n', name='default_locale')
def get_i18n_default_locale() -> str:
    return 'de_CH'


@TownBsApp.setting(section='i18n', name='locale_negotiator')
def get_locale_negotiator(
) -> Callable[[Sequence[str], TownRequest], str | None]:
    def locale_negotiator(
        locales: Sequence[str],
        request: TownRequest
    ) -> str | None:
        if request.app.org:
            locales = request.app.org.locales or get_i18n_default_locale()

            if isinstance(locales, str):
                locales = (locales, )

            return default_locale_negotiator(locales, request) or locales[0]
        else:
            return default_locale_negotiator(locales, request)
    return locale_negotiator


@TownBsApp.setting(section='org', name='create_new_organisation')
def get_create_new_organisation_factory(
) -> Callable[[TownBsApp, str], Organisation]:
    return create_new_organisation


@TownBsApp.setting(section='org', name='status_mail_roles')
def get_status_mail_roles() -> tuple[str, ...]:
    return ('admin', 'editor')


@TownBsApp.setting(section='org', name='ticket_manager_roles')
def get_ticket_manager_roles() -> tuple[str, ...]:
    return ('admin', 'editor', 'supporter')


@TownBsApp.setting(section='org', name='require_complete_userprofile')
def get_require_complete_userprofile() -> bool:
    return False


@TownBsApp.setting(section='org', name='is_complete_userprofile')
def get_is_complete_userprofile_handler(
) -> Callable[[TownRequest, str], bool]:
    def is_complete_userprofile(request: TownRequest, username: str) -> bool:
        return True

    return is_complete_userprofile


@TownBsApp.setting(section='org', name='default_directory_search_widget')
def get_default_directory_search_widget() -> None:
    return None


@TownBsApp.setting(section='org', name='default_event_search_widget')
def get_default_event_search_widget() -> None:
    return None


@TownBsApp.setting(section='org', name='public_ticket_messages')
def get_public_ticket_messages() -> tuple[str, ...]:
    """ Returns a list of message types which are availble on the ticket
    status page, visible to anyone that knows the unguessable url.

    """

    # do *not* add ticket_note here, those are private!
    return (
        'directory',
        'event',
        'payment',
        'reservation',
        'submission',
        'ticket',
        'ticket_chat',
    )


@TownBsApp.setting(section='org', name='disabled_extensions')
def get_disabled_extensions() -> tuple[str, ...]:
    return ()


@TownBsApp.setting(section='api', name='endpoints')
def get_api_endpoints_handler(
) -> Callable[[TownRequest], Iterator[ApiEndpoint[Any, Any]]]:
    return get_api_endpoints


@TownBsApp.setting(section='org', name='render_mtan_access_limit_exceeded')
def get_render_mtan_access_limit_exceeded(
) -> Callable[[MTANAccessLimitExceeded, TownRequest], Response]:

    # circular import
    from onegov.town6.layout import DefaultLayout

    def render_mtan_access_limit_exceeded(
        self: MTANAccessLimitExceeded,
        request: TownRequest
    ) -> Response:
        return Response(
            render_template('mtan_access_limit_exceeded.pt', request, {
                'layout': DefaultLayout(self, request),
                'title': self.title,
            }),
            status=423
        )
    return render_mtan_access_limit_exceeded


@TownBsApp.webasset_path()
def get_js_path() -> str:
    return 'assets/js'


@TownBsApp.webasset_path()
def get_css_path() -> str:
    return 'assets/css'


@TownBsApp.webasset_output()
def get_webasset_output() -> str:
    return 'assets/bundles'


@TownBsApp.webasset('common')
def get_common_asset() -> Iterator[str]:
    yield 'jquery.js'
    yield 'global.js'
    yield 'polyfills.js'
    yield 'jquery.datetimepicker.css'
    yield 'locale.js'
    yield 'modernizr.js'
    yield 'clipboard.js'
    yield 'intercooler.js'
    yield 'underscore.js'
    yield 'react.js'
    yield 'react-dom.js'
    yield 'form_dependencies.js'
    yield 'typeahead.jsx'
    yield 'pay'
    yield 'moment.js'
    yield 'moment.de-ch.js'
    yield 'moment.fr-ch.js'
    yield 'jquery.datetimepicker.js'
    yield 'jquery.mousewheel.js'
    yield 'jquery.popupoverlay.js'
    yield 'jquery.load.js'
    yield 'videoframe.js'
    yield 'datetimepicker.js'
    yield 'many.jsx'
    yield 'url.js'
    yield 'date-range-selector.js'
    yield 'lazyalttext.js'
    yield 'lazysizes.js'
    yield 'common.js'
    # yield '_blank.js'
    yield 'homepage_video_or_slider.js'
    yield 'animate.js'
    yield 'forms.js'
    yield 'internal_link_check.js'
    yield 'tickets.js'
    yield 'items_selectable.js'
    yield 'aos.js'
    yield 'aos-init.js'
    yield 'aos.css'
    yield 'notifications.js'
    yield 'main_navigation_drilldown.js'
    yield 'chosen_select_hierarchy.js'
    yield 'iframe_request_parameters.js'
    yield 'ai_formcoder.js'
    yield 'htmx.min.js'
    yield 'htmx_confirm_modal.js'
    yield 'filter_form.js'
    yield 'dropdown_open_on_hover.js'
    yield 'lucide.js'
    yield 'lucide_init.js'


@TownBsApp.webasset('form-modal')
def get_modal_customizations_asset() -> Iterator[str]:
    yield 'form-modal.js'


@TownBsApp.webasset('editor')
def get_editor_asset() -> Iterator[str]:
    yield 'bufferbuttons.js'
    yield 'definedlinks.js'
    yield 'filemanager.js'
    yield 'imagemanager.js'
    yield 'table.js'
    yield 'alphalist.js'
    yield 'redactor.de.js'
    yield 'redactor.fr.js'
    yield 'redactor.it.js'
    yield 'input_with_button.js'
    yield 'editor.js'


@TownBsApp.webasset('fullcalendar')
def get_fullcalendar_asset() -> Iterator[str]:
    yield 'fullcalendar.js'
    yield 'fullcalendar.de.js'
    yield 'fullcalendar.fr.js'
    yield 'reservationcalendar.jsx'
    yield 'reservationcalendar_custom.js'


@TownBsApp.webasset('occupancycalendar')
def get_occupancycalendar_asset() -> Iterator[str]:
    yield 'occupancycalendar.jsx'
    yield 'occupancycalendar_custom.js'


# @TownBsApp.webasset('staff-chat')
# def get_staff_chat_asset() -> Iterator[str]:
#     yield 'chat-shared.js'
#     yield 'chat-staff.js'


# @TownBsApp.webasset('client-chat')
# def get_staff_client_asset() -> Iterator[str]:
#     yield 'chat-shared.js'
#     yield 'chat-client.js'


# @TownBsApp.webasset('d3-charts')
# def get_d3_chart_assets() -> Iterator[str]:
#     yield 'd3.v7.min.js'
#     yield 'd3-flextree.js'
#     yield 'd3-org-chart.js'
#     yield 'd3-display.js'

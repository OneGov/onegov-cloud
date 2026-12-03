from functools import cached_property
from onegov.core.elements import Link
from onegov.pas import _
from onegov.pas.layouts.default import DefaultLayout


class AbschlussNotificationSettingsLayout(DefaultLayout):

    @cached_property
    def title(self) -> str:
        return _('Abschluss notifications')

    @cached_property
    def breadcrumbs(self) -> list[Link]:
        return [
            Link(_('Homepage'), self.homepage_url),
            Link(_('PAS settings'), self.pas_settings_url),
            Link(self.title, '#')
        ]

from onegov.core.security import Private
from onegov.org.models import Organisation
from onegov.org.models import (
    MeetingCollection,
    PoliticalBusinessCollection,
    RISCommissionCollection,
    RISParliamentarianCollection,
    RISParliamentaryGroupCollection
)
from onegov.town6 import _
from onegov.town6 import TownApp
from onegov.town6.layout import DefaultLayout
from onegov.town6.layout import parliamentarian_plural_label


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.town6.request import TownRequest


@TownApp.html(
    model=Organisation,
    name='ris-overview',
    template='ris_settings.pt',
    permission=Private
)
def view_ris_settings(
    self: Organisation,
    request: TownRequest
) -> RenderData:

    layout = DefaultLayout(self, request)

    shortcuts = [
        {
            'name': 'parliamentarians',
            'title': parliamentarian_plural_label(request),
            'link': request.class_link(RISParliamentarianCollection),
            'icon': 'fa-user-tie',
            'lucide_icon': 'user-round'
        },
        {
            'name': 'parliamentary-groups',
            'title': _('Parliamentary groups'),
            'link': request.class_link(RISParliamentaryGroupCollection),
            'icon': 'fa-handshake',
            'lucide_icon': 'handshake'
        },
        {
            'name': 'commissions',
            'title': _('Commissions'),
            'link': request.class_link(RISCommissionCollection),
            'icon': 'fa-user-friends',
            'lucide_icon': 'users'
        },
        {
            'name': 'meetings',
            'title': _('Meetings'),
            'link': request.class_link(MeetingCollection),
            'icon': 'fa-chair',
            'lucide_icon': 'calendar-days'
        },
        {
            'name': 'political-businesses',
            'title': _('Political Businesses'),
            'link': request.class_link(PoliticalBusinessCollection),
            'icon': 'fa-file-contract',
            'lucide_icon': 'briefcase'
        },
        # delegations
    ]

    return {
        'layout': layout,
        'title': _('RIS Settings'),
        'shortcuts': shortcuts
    }

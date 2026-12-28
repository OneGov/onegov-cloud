from onegov.core.security.permissions import Personal
from onegov.core.security.permissions import Secret

from onegov.org.models import Organisation
from onegov.pas import _
from onegov.pas import PasApp
from onegov.pas.collections import AttendenceCollection
from onegov.pas.collections import LegislativePeriodCollection
from onegov.pas.collections import PASParliamentarianCollection
from onegov.pas.collections import PartyCollection
from onegov.pas.collections import PresidentialAllowanceCollection
from onegov.pas.collections import RateSetCollection
from onegov.pas.collections import SettlementRunCollection
from onegov.pas.collections.commission import PASCommissionCollection
from onegov.pas.collections.import_log import ImportLogCollection
from onegov.pas.collections.parliamentary_group import (
    PASParliamentaryGroupCollection
)
from onegov.pas.forms.settings import AbschlussNotificationSettingsForm
from onegov.pas.layouts import DefaultLayout
from onegov.pas.layouts.settings import AbschlussNotificationSettingsLayout


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import RenderData
    from onegov.pas.request import PasRequest
    from webob import Response


@PasApp.html(
    model=Organisation,
    name='pas-settings',
    template='pas_dashboard.pt',
    permission=Personal
)
def view_pas_settings(
    self: Organisation,
    request: PasRequest
) -> RenderData:
    """ Dashboard, it's the landing page. """

    layout = DefaultLayout(self, request)
    shortcuts = []

    if request.is_admin:
        # Admin users see all management options
        shortcuts = [
            {
                'name': 'rate-sets',
                'title': _('Rate sets'),
                'link': request.class_link(RateSetCollection),
                'icon': 'fa-exchange-alt'
            },
            {
                'name': 'legislative-periods',
                'title': _('Legislative periods'),
                'link': request.class_link(LegislativePeriodCollection),
                'icon': 'fa-calendar-alt'
            },
            {
                'name': 'settlement-runs',
                'title': _('Settlement runs'),
                'link': request.class_link(SettlementRunCollection),
                'icon': 'fa-hand-holding-usd'
            },
            {
                'name': 'parties',
                'title': _('Parties'),
                'link': request.class_link(PartyCollection),
                'icon': 'fa-users'
            },
            {
                'name': 'parliamentary-groups',
                'title': _('Parliamentary groups'),
                'link': request.class_link(PASParliamentaryGroupCollection),
                'icon': 'fa-handshake'
            },
            {
                'name': 'commissions',
                'title': _('Commissions'),
                'link': request.class_link(PASCommissionCollection),
                'icon': 'fa-user-friends'
            },
            {
                'name': 'parliamentarians',
                'title': _('Parliamentarians'),
                'link': request.class_link(PASParliamentarianCollection),
                'icon': 'fa-user-tie'
            },
            {
                'name': 'presidential-allowances',
                'title': _('Presidential allowances'),
                'link': request.class_link(PresidentialAllowanceCollection),
                'icon': 'fa-award',
            },
            {
                'name': 'presidential-substitute',
                'title': _('Presidential substitute allowance'),
                'link': request.class_link(
                    AttendenceCollection,
                    name='new-presidential-substitute',
                ),
                'icon': 'fa-user-shield',
            },
            {
                'name': 'import-logs',
                'title': _('Import History'),
                'link': request.class_link(ImportLogCollection),
                'icon': 'fa-history'
            },
            {
                'name': 'abschluss-notifications',
                'title': _('Abschluss notifications'),
                'link': request.link(self, 'abschluss-notifications'),
                'icon': 'fa-envelope'
            },
        ]

    if request.is_parliamentarian:
        # Add view attendances shortcut for parliamentarians
        shortcuts.append({
            'name': 'view-attendances',
            'title': _('Attendences'),
            'link': request.class_link(AttendenceCollection),
            'icon': 'fa-calendar-check'
        })

        # Add create attendance shortcut for parliamentarians
        shortcuts.append({
            'name': 'create-attendance',
            'title': _('Create Attendence'),
            'link': request.class_link(AttendenceCollection, name='new'),
            'icon': 'fa-plus-circle'
        })

    return {
        'layout': layout,
        'title': _('PAS settings'),
        'shortcuts': shortcuts
    }


@PasApp.form(
    model=Organisation,
    name='abschluss-notifications',
    template='form.pt',
    permission=Secret,
    form=AbschlussNotificationSettingsForm
)
def handle_abschluss_notification_settings(
    self: Organisation,
    request: PasRequest,
    form: AbschlussNotificationSettingsForm
) -> RenderData | Response:

    layout = AbschlussNotificationSettingsLayout(self, request)

    if form.submitted(request):
        form.populate_obj(self)
        request.success(_('Your changes were saved'))
        return request.redirect(layout.pas_settings_url)

    if not request.POST:
        form.process(obj=self)

    return {
        'layout': layout,
        'title': layout.title,
        'form': form,
    }

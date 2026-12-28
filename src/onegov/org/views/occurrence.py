""" The onegov org collection of images uploaded to the site. """
from datetime import date
from markupsafe import Markup
from morepath import redirect
from morepath.request import Response
from onegov.core.security import Public, Private
from onegov.core.utils import linkify
from onegov.event import Occurrence, OccurrenceCollection
from onegov.org import _, OrgApp
from onegov.org.elements import Link
from onegov.org.forms import ExportForm, EventFilterForm, EventImportForm
from onegov.org.layout import OccurrenceLayout, OccurrencesLayout
from onegov.org.views.utils import show_tags, show_filters
from onegov.ticket import TicketCollection
from sedate import as_datetime, replace_timezone


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.types import JSON_ro, RenderData
    from onegov.org.request import OrgRequest
    from webob import Response as BaseResponse


@OrgApp.html(model=OccurrenceCollection, template='occurrences.pt',
             permission=Public)
def view_occurrences(
    self: OccurrenceCollection,
    request: OrgRequest,
    layout: OccurrencesLayout | None = None
) -> RenderData:
    """ View all occurrences of all events. """

    filter_type = request.app.org.event_filter_type
    filter_config = request.app.org.event_filter_configuration

    layout = layout or OccurrencesLayout(self, request)

    if (
        filter_type in ('filters', 'tags_and_filters')
        and filter_config.get('keywords', None)
    ):
        self.set_event_filter_configuration(filter_config)
        self.set_event_filter_fields(request.app.org.event_filter_fields)

    # construct the filter form and input data
    filter_data: dict[str, Any] = self.valid_keywords(
        self.filter_keywords
    ).dict_of_lists()
    filter_data['tags'] = self.tags
    filter_data['locations'] = self.locations
    filter_data['range'] = self.range
    filter_data['start'] = self.start
    filter_data['end'] = self.end
    filter_form = request.get_form(
        EventFilterForm.with_keyword_filters(self),
        model=self,
        data=filter_data,
        csrf_support=False,
        use_post=False
    )

    files = list(request.app.org.event_files)

    return {
        'active_tags': self.tags,
        'add_link': request.link(self, name='new'),
        'date_placeholder': date.today().isoformat(),
        'end': self.end.isoformat() if self.end else '',
        'layout': layout,
        'occurrences': self.batch,
        'start': self.start.isoformat() if self.start else '',
        'files': files,
        'filter_form': filter_form,
        'title': _('Events'),
        'search_widget': self.search_widget,
        'show_tags': show_tags(request),
        'show_filters': show_filters(request),
        'no_event_link': request.link(
            self.for_filter(range='past', start=None, end=None)
        ),
        'header_html': request.app.org.event_header_html,
        'footer_html': request.app.org.event_footer_html,
    }


@OrgApp.html(model=Occurrence, template='occurrence.pt', permission=Public)
def view_occurrence(
    self: Occurrence,
    request: OrgRequest,
    layout: OccurrenceLayout | None = None
) -> RenderData:
    """ View a single occurrence of an event. """

    layout = layout or OccurrenceLayout(self, request)
    today = replace_timezone(as_datetime(date.today()), self.timezone)
    occurrences = self.event.occurrence_dates(localize=True)
    occurrences = list(filter(lambda x: x >= today, occurrences))
    description = linkify(
        self.event.description or '').replace('\n', Markup('<br>'))
    session = request.session
    ticket = TicketCollection(session).by_handler_id(self.event.id.hex)
    framed = request.GET.get('framed')

    return {
        'description': description,
        'framed': framed,
        'filter_names': request.app.org.event_filter_names,
        'organizer': self.event.organizer,
        'organizer_email': self.event.organizer_email,
        'organizer_phone': self.event.organizer_phone,
        'external_event_url': self.event.external_event_url,
        'layout': layout,
        'occurrence': self,
        'occurrences': occurrences,
        'ticket': ticket,
        'title': self.title,
        'show_tags': show_tags(request),
        'show_filters': show_filters(request),
    }


@OrgApp.view(model=Occurrence, name='ical', permission=Public)
def ical_export_occurence(self: Occurrence, request: OrgRequest) -> Response:
    """ Returns the occurrence as ics. """

    return Response(
        self.as_ical(url=request.link(self)),
        content_type='text/calendar',
        content_disposition='inline; filename=calendar.ics'
    )


@OrgApp.view(model=OccurrenceCollection, name='ical', permission=Public)
def ical_export_occurences(
    self: OccurrenceCollection,
    request: OrgRequest
) -> Response:
    """ Returns the occurrences as ics. """

    return Response(
        self.as_ical(request),
        content_type='text/calendar',
        content_disposition='inline; filename=calendar.ics'
    )


@OrgApp.form(model=OccurrenceCollection, name='export', permission=Public,
             form=ExportForm, template='export.pt')
def export_occurrences(
    self: OccurrenceCollection,
    request: OrgRequest,
    form: ExportForm,
    layout: OccurrencesLayout | None = None
) -> RenderData | BaseResponse:
    """ Export the occurrences in various formats. """

    layout = layout or OccurrencesLayout(self, request)
    layout.breadcrumbs.append(Link(_('Export'), '#'))

    if form.submitted(request):
        import_form = EventImportForm()
        import_form.request = request
        results = import_form.run_export()

        return form.as_export_response(results, title=request.translate(_(
            'Events'
        )))

    return {
        'layout': layout,
        'title': _('Event Export'),
        'form': form,
        'explanation': _('Exports all future events.')
    }


@OrgApp.json(
    model=OccurrenceCollection,
    name='json',
    permission=Public,
    open_data=False
)
def json_export_occurrences(
    self: OccurrenceCollection,
    request: OrgRequest
) -> JSON_ro:
    """ Returns the occurrences as JSON.

    This is used for the senantis.dir.eventsportlet.

    """

    query = self.for_filter(
        tags=request.params.getall('cat1'),  # type:ignore[arg-type]
        locations=request.params.getall('cat2')  # type:ignore[arg-type]
    ).query()

    limit = request.params.get('max')
    if isinstance(limit, str) and limit.isdigit():
        query = query.limit(int(limit))

    return [
        {
            'start': occurrence.start.isoformat(),
            'title': occurrence.title,
            'url': request.link(occurrence),
        } for occurrence in query
    ]


@OrgApp.view(
    model=OccurrenceCollection,
    name='xml',
    permission=Public
)
def xml_export_all_occurrences(
    self: OccurrenceCollection,
    request: OrgRequest
) -> Response:
    """
    Returns events as xml.
    Url for xml view: ../events/xml

    """
    collection = OccurrenceCollection(request.session)
    return Response(
        collection.as_xml(),
        content_type='text/xml',
        content_disposition='inline; filename=events.xml'
    )


@OrgApp.form(
    model=OccurrenceCollection,
    name='import',
    template='form.pt',
    form=EventImportForm,
    permission=Private
)
def import_occurrences(
    self: OccurrenceCollection,
    request: OrgRequest,
    form: EventImportForm,
    layout: OccurrencesLayout | None = None
) -> RenderData | BaseResponse:

    if form.submitted(request):
        count, errors = form.run_import()
        if errors:
            request.alert(_(
                'The following line(s) contain invalid data: ${lines}',
                mapping={'lines': ', '.join(errors)}
            ))
        elif form.dry_run.data:
            request.success(_(
                '${count} events will be imported',
                mapping={'count': count}
            ))
        else:
            request.success(_(
                '${count} events imported',
                mapping={'count': count}
            ))
            return redirect(request.link(self))

    layout = layout or OccurrencesLayout(self, request)
    layout.breadcrumbs.append(Link(_('Import'), '#'))

    return {
        'layout': layout,
        'callout': _(
            'The same format as the export (XLSX) can be used for the '
            'import.'
        ),
        'title': _('Import'),
        'form': form,
        'form_width': 'large',
    }

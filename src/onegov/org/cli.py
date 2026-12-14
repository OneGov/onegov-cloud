""" Provides commands used to initialize org websites. """
import base64
import click
import html
import isodate
import json
import os
import pytz
import re
import sedate
import shutil
import sys
import tempfile
import textwrap
import transaction
import warnings
import yaml

from collections import defaultdict, Counter
from functools import partial
from itertools import chain, islice
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from fnmatch import fnmatch
from io import BytesIO
from libres.modules.errors import (InvalidEmailAddress, AlreadyReservedError,
                                   ReservationTooLong, TimerangeTooLong)
from libres.modules.rasterizer import rasterize_end, rasterize_start
from markupsafe import Markup
from onegov.chat import MessageCollection
from onegov.core.cli import command_group, pass_group_context, abort
from onegov.core.crypto import random_token
from onegov.core.custom import json as custom_json
from onegov.core.orm.utils import QueryChain
from onegov.core.utils import Bunch, normalize_for_url
from onegov.directory import (
    Directory,
    DirectoryEntry,
    DirectoryCollection,
    DirectoryArchive,
)
from onegov.directory.models.directory import DirectoryFile
from onegov.directory.types import DirectoryConfiguration
from onegov.event import Event
from onegov.event import Occurrence
from onegov.event import EventCollection
from onegov.event.collections.events import EventImportItem
from onegov.file.models import File, SigningRequest
from onegov.form import (
    FormCollection,
    FormDefinition,
    FormSubmission,
    FormDefinitionCollection,
    FormSubmissionCollection,
)
from onegov.form.errors import FormError
from onegov.form.utils import remove_empty_links
from onegov.newsletter.collection import RecipientCollection
from onegov.org import log, _
from onegov.org.formats import DigirezDB
from onegov.org.forms.event import TAGS
from onegov.org.kaba import KabaApiError, KabaClient
from onegov.org.management import LinkMigration
from onegov.org.ris_import import OGIArchive, SECTIONS, connect_relationships
from onegov.org.models.file import ImageFileCollection
from onegov.org.models.page import Page
from onegov.org.models import ExtendedDirectory
from onegov.org.models import Organisation, TicketNote, TicketMessage
from onegov.org.models.resource import Resource
from onegov.org.models import (
    MeetingCollection,
    Meeting,
    MeetingItemCollection,
    PoliticalBusiness,
    PoliticalBusinessCollection,
    PoliticalBusinessParticipationCollection,
    RISParliamentarian,
    RISParliamentarianCollection,
    RISParliamentarianRole,
)
from onegov.page.collection import PageCollection
from onegov.page.restore import PageRestore
from onegov.reservation import Reservation, Allocation, ResourceCollection
from onegov.ticket import Ticket, TicketCollection
from onegov.org.horw_laws import import_records as import_horw_law_records
from onegov.town6.upgrade import migrate_homepage_structure_for_town6
from onegov.town6.upgrade import migrate_theme_options
from onegov.user.models import TAN
from onegov.user import UserCollection, User
from openpyxl import load_workbook
from operator import add as add_op, attrgetter, itemgetter
from pathlib import Path
from sedate import utcnow
from sqlalchemy import and_, func, or_
from sqlalchemy.dialects.postgresql import array
from sqlalchemy.exc import SAWarning, StatementError
from sqlalchemy.orm import undefer
from uuid import uuid4
from zipfile import BadZipFile, ZipFile


from typing import IO, Any, NamedTuple, NotRequired, TypedDict, TYPE_CHECKING
if TYPE_CHECKING:
    from bs4 import Tag
    from collections.abc import (
        Callable, Collection, Iterable, Iterator, Sequence)
    from depot.fields.upload import UploadedFile
    from libres.db.models import Reservation as LibresReservation
    from libres.db.scheduler import Scheduler
    from onegov.core.cli.core import GroupContext
    from onegov.core.csv import DefaultRow
    from onegov.core.upgrade import UpgradeContext
    from onegov.form import Form
    from onegov.org.app import OrgApp
    from onegov.org.request import OrgRequest
    from sqlalchemy.orm import Query, Session

    from translationstring import TranslationString
    from uuid import UUID
    from onegov.org.models.political_business import (
        PoliticalBusiness
    )

    # A reservation in the database with its resource and its start and end
    # in the timezone of the resource
    type ReservationSlot = tuple[
        LibresReservation, Resource, tuple[datetime, datetime]]

cli = command_group()


@cli.command(
    context_settings={
        'default_selector': '/onegov_town6/horw',
        'singular': True,
    }
)
@click.argument(
    'path',
    default=Path(tempfile.gettempdir()) / 'horw-laws.zip',
    type=click.Path(
        exists=True, dir_okay=False, resolve_path=True, path_type=Path
    ),
)
@click.option('--dry-run', is_flag=True, help='Validate without saving.')
def import_horw_laws(
    path: Path,
    dry_run: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """Import Horw's law collection from an uploaded ZIP snapshot.

    Defaults to /onegov_town6/horw and PATH=/tmp/horw-laws.zip.
    Upload a ZIP containing records.json and documents before running.
    Existing entries are backed up before importing. Changes are committed
    automatically unless --dry-run is given.
    """

    def import_laws(request: OrgRequest, app: OrgApp) -> None:
        directory = (
            request.session.query(Directory)
            .filter_by(name='systematische-rechtssammlung')
            .one()
        )
        click.echo(f'Importing into {app.schema}')
        if not dry_run:
            backup = path.parent / 'horw-laws-backups' / str(uuid4())
            backup.mkdir(parents=True)
            DirectoryArchive(backup, 'json').write(directory)
            click.echo(f'Backup: {backup}')
        try:
            with ZipFile(path) as archive:
                report = import_horw_law_records(request.session, archive)
        except (BadZipFile, ValueError) as error:
            raise click.ClickException(str(error)) from error
        click.echo(
            f'{report["created"]} created, {report["updated"]} updated, '
            f'{report["unchanged"]} unchanged, '
            f'{report["documents"]} documents imported.'
        )
        if dry_run:
            transaction.abort()
            click.echo('Dry run complete. No changes saved.')

    return import_laws


@cli.command(context_settings={'singular': True})
@click.argument('snapshot', type=click.File('r', encoding='utf-8'))
@click.option('--dry-run', is_flag=True, help='Validate without saving.')
@click.option(
    '--skip-missing-files',
    is_flag=True,
    help='Restore even if some referenced files no longer exist.',
)
def restore_page(
    snapshot: IO[str],
    dry_run: bool,
    skip_missing_files: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """Restore a page and included descendants from audit snapshot JSON.

    Existing pages are overwritten by ID. Children absent from the snapshot
    are retained. File IDs reconnect existing files; binaries are not restored.
    """
    try:
        data = custom_json.load(snapshot)
    except (ValueError, TypeError) as error:
        raise click.ClickException(
            f'Invalid snapshot JSON: {error}'
        ) from error

    def restore(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        try:
            plan = PageRestore.prepare(session, data, skip_missing_files)
            for item in plan.snapshots:
                action = (
                    'Update' if session.get(Page, item['id']) else 'Create'
                )
                click.echo(f"{action} page {item['id']}: {item['title']}")
            if plan.missing_files:
                click.echo(
                    f"Skipping missing files: {', '.join(plan.missing_files)}"
                )
            with app.session_manager.set_current_user(
                None, 'cli:restore-page'
            ):
                plan.apply(session)
            if dry_run:
                transaction.abort()
                click.echo('Dry run complete. No changes saved.')
            else:
                click.echo(f'Restored {len(plan.snapshots)} page(s).')
        except (ValueError, TypeError, StatementError) as error:
            transaction.abort()
            raise click.ClickException(str(error)) from error

    return restore


@cli.command(context_settings={'creates_path': True})
@click.argument('name')
@click.option(
    '--locale',
    default='de_CH',
    type=click.Choice(['de_CH', 'fr_CH', 'it_CH'])
)
@pass_group_context
def add(
    group_context: GroupContext,
    name: str,
    locale: str
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Adds an org with the given name to the database. For example:

    .. code-block:: bash

        onegov-org --select '/onegov_org/evilcorp' add "Evilcorp"

    """

    def add_org(request: OrgRequest, app: OrgApp) -> None:

        if app.session().query(Organisation).first():
            abort('{} already contains an organisation'.format(
                group_context.selector))

        app.settings.org.create_new_organisation(app, name, locale=locale)

        click.echo('{} was created successfully'.format(name))

    return add_org


@cli.command(name='import-digirez', context_settings={'singular': True})
@click.argument('accessdb', type=click.Path(exists=True, resolve_path=True))
@click.option('--min-date', default=None,
              help="Min date in the form '2016-12-31'")
@click.option('--ignore-booking-conflicts', default=False, is_flag=True,
              help='Ignore booking conflicts (TESTING ONlY)')
def import_digirez(
    accessdb: str,
    min_date: str,
    ignore_booking_conflicts: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Imports a Digirez reservation database into onegov.org.

    Example:
    .. code-block:: bash

        onegov-org --select '/orgs/govikon' import-digirez room_booking.mdb

    """

    if not shutil.which('mdb-export'):
        abort("Could not find 'mdb-export', please install mdbtools!")

    min_date_ = min_date and isodate.parse_date(min_date) or date.today()
    min_dt = datetime(min_date_.year, min_date_.month, min_date_.day)

    db = DigirezDB(accessdb)
    db.open()

    # XXX this is currently specific to what Gemeinde Rüti has, we could put
    # this into an external file however.
    form_definition = textwrap.dedent("""
        Name *= ___
        Telefon =___
        Zweck *= ___
        Einrichtungen =
            [ ] Konzertbestuhlung
            [ ] Bankettbestuhlung
            [ ] Flipchart
            [ ] Hellraumprojektor
            [ ] Kinoleinwand (Saal)
            [ ] Mobile Leinwand
            [ ] Lautsprecheranlage
            [ ] Podestelemente
            [ ] Flügel (Saal)
            [ ] Getränke
            [ ] Küche (Saal)
            [ ] Office (Keller)
        Bemerkungen = ...
    """)

    floor_hours = {
        'Amthaus': (8, 24),
        'Löwen': (0, 24),
        'Gemeinschaftszentrum': (8, 24)
    }

    title_map = {
        'Jugend- raum': 'Jugendraum',
        'Spielgruppen- Raum': 'Spielgruppenraum',
        'Vereins- raum': 'Vereinsraum'
    }

    def get_formdata(
        member: DefaultRow,
        booking: DefaultRow
    ) -> dict[str, Any]:

        einrichtungen = []

        if booking.kbest == '1':
            einrichtungen.append('Konzertbestuhlung')

        if booking.bbest == '1':
            einrichtungen.append('Bankettbestuhlung')

        if booking.flip == '1':
            einrichtungen.append('Flipchart')

        if booking.ohproj == '1':
            einrichtungen.append('Hellraumprojektor')

        if booking.klw == '1':
            einrichtungen.append('Kinoleinwand (Saal)')

        if booking.mlw == '1':
            einrichtungen.append('Mobile Leinwand')

        if booking.lspr == '1':
            einrichtungen.append('Lautsprecheranlage')

        if booking.pod == '1':
            einrichtungen.append('Podestelemente')

        if booking.flg == '1':
            einrichtungen.append('Flügel (Saal)')

        if booking.getr == '1':
            einrichtungen.append('Getränke')

        if booking.getr == '1':
            einrichtungen.append('Küche (Saal)')

        if booking.ofk == '1':
            einrichtungen.append('Office (Keller)')

        return {
            'name': booking.anspname or (
                f'{member.member_last_name} {member.member_first_name}'),
            'telefon': booking.ansptel or member.member_phone,
            'zweck': booking.title,
            'bemerkungen': booking.description,
            'einrichtungen': einrichtungen
        }

    def unescape_dictionary(d: dict[str, Any]) -> dict[str, Any]:
        for key, value in d.items():
            if isinstance(value, str):
                d[key] = html.unescape(value)
            if isinstance(value, dict):
                d[key] = unescape_dictionary(value)
            if isinstance(value, list):
                d[key] = [html.unescape(v) for v in value]

        return d

    email_fixes = (
        (re.compile(r'2da-capo-rueti.ch$'), '@da-capo.rueti.ch'),
        (re.compile(r'@mzol$'), '@mzol.ch'),
        (re.compile(r'^jo$'), 'info@rueti.ch'),
        (re.compile(r'@pro-vitalis$'), '@pro-vitalis.ch')
    )

    def run_import(request: OrgRequest, app: OrgApp) -> None:

        # create all resources first, fails if at least one exists already
        click.echo('Creating resources')

        resources = ResourceCollection(app.libres_context)
        floors = {f.id: f.floor_name for f in db.records.floors}
        resources_by_room = {}

        for room in db.records.room:
            resource = resources.add(
                title=title_map.get(room.room_name, room.room_name),
                timezone='Europe/Zurich',
                type='room',
                group=floors[room.floor_id],
                definition=form_definition,
                meta={'access': 'private'}
            )

            resources_by_room[room.id] = resource

        # gather all information needed to create the allocations/reservations
        relevant_bookings = (
            b for b in db.records.room_booking
            if isodate.parse_datetime(b.hour_end) > min_dt
        )

        # group by room id in addition to the multi_id, as digirez supports
        # reservations which span multiple rooms
        reservations = defaultdict(list)

        for booking in relevant_bookings:
            group = f'{booking.room_id}-{booking.multi_id}'
            reservations[group].append(booking)

        # get the max_date per resource
        max_dates = {}

        for reservation_group in reservations:
            resource_id = resources_by_room[reservation_group.split('-')[0]].id

            if resource_id not in max_dates:
                max_dates[resource_id] = min_dt

            for booking in reservations[reservation_group]:
                date = isodate.parse_datetime(booking.hour_end)

                if max_dates[resource_id] < date:
                    max_dates[resource_id] = date

        # get the user associated with the migration (the first admin)
        users = UserCollection(app.session())
        user = users.query().filter(User.role == 'admin').first()

        if not user:
            abort('No admin user found')

        # get the member mails
        members = {}

        for member in db.records.members:
            members[member.member_id] = member

        # create an allocation for all days between min/max date
        click.echo('Creating allocations')

        for resource in resources_by_room.values():

            # true if the resource does not have any bookings
            if resource.id not in max_dates:
                continue

            assert resource.group is not None
            start_hour, end_hour = floor_hours[resource.group]
            days = (max_dates[resource.id].date() - min_dt.date()).days

            first_day_start = datetime(
                min_dt.year, min_dt.month, min_dt.day,
                start_hour
            )

            first_day_end = datetime(
                min_dt.year, min_dt.month, min_dt.day,
                end_hour - 1, 59, 59, 999999
            )

            whole_day = (start_hour, end_hour) == (0, 24)

            for day in range(days + 1):
                start = first_day_start + timedelta(days=day)
                end = first_day_end + timedelta(days=day)

                resource.scheduler.allocate(
                    dates=(start, end),
                    partly_available=True,
                    whole_day=whole_day,
                )

        # create the reservations
        click.echo('Creating reservations')

        booking_conflicts = 0

        for reservation_group, bookings in reservations.items():
            resource = resources_by_room[reservation_group.split('-')[0]]
            scheduler = resource.scheduler
            found_conflict = False

            session_id = uuid4()

            for booking in bookings:
                assert bookings[0].anspmail == booking.anspmail
                assert bookings[0].member_id == booking.member_id
                assert bookings[0].anspname == booking.anspname
                assert bookings[0].ansptel == booking.ansptel
                assert bookings[0].title == booking.title
                assert bookings[0].description == booking.description

                email = booking.anspmail
                email = email or members[booking.member_id].member_email

                for expression, replacement in email_fixes:
                    email = expression.sub(replacement, email)

                try:
                    token_uuid = scheduler.reserve(
                        email=email,
                        dates=(
                            isodate.parse_datetime(booking.hour_start),
                            isodate.parse_datetime(booking.hour_end)
                        ),
                        session_id=session_id,
                        single_token_per_session=True,
                        data={'accepted': True}  # accepted through ticket
                    )
                    token = token_uuid.hex
                except InvalidEmailAddress:
                    abort(f'{email} is an invalid e-mail address')
                except AlreadyReservedError:
                    booking_conflicts += 1
                    found_conflict = True

                    click.echo(
                        f'Booking conflict in {resource.title} '
                        f'at {booking.hour_start}'
                    )

            if found_conflict:
                continue

            assert resource.form_class is not None
            forms = FormCollection(app.session())
            form_data = get_formdata(members[booking.member_id], booking)
            form_data = unescape_dictionary(form_data)
            form = resource.form_class(data=form_data)

            if not form.validate():
                abort(f'{form_data} failed the form check with {form.errors}')

            submission = forms.submissions.add_external(
                form=form,
                state='pending',
                id=token_uuid
            )

            scheduler.queries.confirm_reservations_for_session(session_id)
            scheduler.approve_reservations(token_uuid)

            forms.submissions.complete_submission(submission)

            with forms.session.no_autoflush:
                ticket = TicketCollection(request.session).open_ticket(
                    handler_code='RSV', handler_id=token
                )
                ticket.accept_ticket(user)
                ticket.close_ticket()

        if not ignore_booking_conflicts and booking_conflicts:
            abort(
                f'There were {booking_conflicts} booking conflicts, aborting'
            )

    return run_import


@cli.command(context_settings={'default_selector': '*'})
@click.option('--dry-run', default=False, is_flag=True,
              help='Do not write any changes into the database.')
@pass_group_context
def fix_tags(
    group_context: GroupContext,
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:

    def fixes_german_tags_in_db(request: OrgRequest, app: OrgApp) -> None:
        session = request.session

        de_transl = app.translations.get('de_CH')
        assert de_transl is not None

        defined_tags = list(TAGS)
        defined_tag_ids = [str(s) for s in defined_tags]

        def translate(text: TranslationString) -> str:
            return text.interpolate(de_transl.gettext(text))

        form_de_to_en = {translate(text): str(text) for text in defined_tags}

        predefined = {
            'Theater / Tanz': ('Dancing', 'Theater'),
            'Cultur': ('Culture',),
            'Vortrag / Lesung': ('Talk', 'Reading')
        }

        msg_log = []

        def replace_with_predefined(
            tags: list[str]
        ) -> list[str]:

            new_tags = tags.copy()
            for t in tags:
                predef = predefined.get(t)
                if predef:
                    new_tags.remove(t)
                    new_tags.extend(predef)
                    if dry_run:
                        msg_log.append(
                            f'{t} -> {", ". join(predef)}')
            return new_tags

        undefined_msg_ids = set()

        def handle_occurrence_tags(occurrence: Event | Occurrence) -> None:
            tags = occurrence.tags.copy()
            tags = replace_with_predefined(tags)
            for tag in occurrence.tags:
                if tag in predefined:
                    continue
                if tag not in defined_tag_ids:
                    if tag in form_de_to_en:
                        tags.remove(tag)
                        tags.append(form_de_to_en[tag])
                        msg_log.append(
                            f'{tag} -> {form_de_to_en[tag]}')
                    else:
                        undefined_msg_ids.add(tag)
            if tags != occurrence.tags:
                if not dry_run:
                    occurrence.tags = tags

        for event_ in session.query(Event):
            handle_occurrence_tags(event_)

        for occurrence in session.query(Occurrence):
            handle_occurrence_tags(occurrence)

        if dry_run:
            click.echo('\n'.join(set(msg_log)))

        assert not undefined_msg_ids, (
            f'Define {", ".join(undefined_msg_ids)}'
            f' in org/forms/event.py'
        )

    return fixes_german_tags_in_db


def close_ticket(ticket: Ticket, user: User, request: OrgRequest) -> None:
    # attribute to the logged-in user if any, else the passed acting user
    owner = request.current_username or user.username

    if ticket.state == 'open':
        ticket.accept_ticket(user)
        TicketMessage.create(
            ticket,
            request,
            'opened',
            owner=owner
        )

    TicketMessage.create(
        ticket,
        request,
        'closed',
        owner=owner
    )
    ticket.close_ticket()


@cli.command('fetch')
@pass_group_context
@click.option('--source', multiple=True)
@click.option('--tag', multiple=True)
@click.option('--location', multiple=True)
@click.option('--create-tickets', is_flag=True, default=False)
@click.option('--state-transfers', multiple=True,
              help='Usage: local:remote, e.g. published:withdrawn')
@click.option('--published-only', is_flag=True, default=False,
              help='Only add event is they are published on remote')
@click.option('--delete-orphaned-tickets', is_flag=True)
@click.option('--include-imported', is_flag=True, default=False)
@click.option('--include-imported-source', multiple=True,
              help='Include imported events with this source prefix')
@click.option('--cross-namespace', is_flag=True, default=False)
def fetch(
    group_context: GroupContext,
    source: Sequence[str],
    tag: Sequence[str],
    location: Sequence[str],
    create_tickets: bool,
    state_transfers: Sequence[str],
    published_only: bool,
    delete_orphaned_tickets: bool,
    include_imported: bool,
    include_imported_source: Sequence[str],
    cross_namespace: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    r""" Fetches events from other instances.

    Only fetches events from the same namespace which have not been imported
    themselves.

    Examples
    .. code-block:: bash

        onegov-org --select '/veranstaltungen/zug' fetch \
            --source menzingen --source steinhausen \
            --tag Sport --tag Konzert \
            --location Zug

    To fetch from an entity in another namespace, pass the full
    ``<namespace>-<entity>`` source schema together with ``--cross-namespace``:

    .. code-block:: bash

        onegov-org --select '/onegov_town6/tools_zg' fetch \
            --source onegov_town6_without_yubikey-huenenberg \
            --published-only \
            --cross-namespace

    Additional parameters:

    - ``--state-transfers published:withdrawn``

        Will update the local event.state from published to withdrawn
        automatically. If there are any tickets associated with the event,
        the will be closed automatically.

    - ``--pusblished-only``

        When passing the remote items to the EventCollection, only add
        events if they are published.

    - ``--delete-orphaned-tickets``

        Delete Tickets, TicketNotes and TicketMessasges if an
        event gets deleted automatically.

    - ``--include-imported``

        By default skip events that have a source attribute, which means they
        have been imported. If the flag is set, imported events will be
        included in the fetch transfer.

    - ``--include-imported-source ical-``

        Includes only those imported events whose source starts with the
        given prefix, e.g. events imported from an iCal feed. May be passed
        multiple times. Use separate fetch calls to only apply this to some
        of the sources.

    - ``--cross-namespace``

        By default a source refers to an entity within the selected app's own
        namespace (``<app namespace>-<source>``). If the flag is set, a source
        that already contains a namespace (e.g. ``namespace1-bar``) is used as
        the remote schema as-is, allowing fetches across namespaces.

    The following example will close tickets automatically for
    submitted and published events that were withdrawn on the remote.

    .. code-block:: bash
        onegov-event --select '/veranstaltungen/zug' fetch \
            --source menzingen --source steinhausen \
            --published-only \
            --create-tickets \
            --state-transfers published:withdrawn \
            --state-transfers submitted:withdrawm

    """

    def vector_add(a: Sequence[int], b: Sequence[int]) -> list[int]:
        return list(map(add_op, a, b))

    if not len(source):
        abort('Provide at least one source')

    valid_state_transfers = {}
    valid_choices = ('initiated', 'submitted', 'published', 'withdrawn')
    if len(state_transfers):
        for string in state_transfers:
            local, remote = string.split(':')
            assert local, remote
            assert local in valid_choices
            assert remote in valid_choices
            valid_state_transfers[local] = remote

    def _fetch(request: OrgRequest, app: OrgApp) -> None:

        def event_file(reference: UploadedFile) -> BytesIO:
            # XXX use a proper depot manager for this
            assert app.depot_storage_path is not None
            path = Path(app.depot_storage_path) / reference['path'] / 'file'
            with open(path):
                content = BytesIO(path.open('rb').read())
            return content

        try:
            result = [0, 0, 0]

            schemas = app.session_manager.list_schemas()

            for key in source:
                prefixed = f'{app.namespace}-{key}'
                if prefixed in schemas:
                    # source refers to an entity in the app's own namespace
                    remote_schema = prefixed
                    source_key = key
                elif key in schemas:
                    # source is already a full <namespace>-<entity> schema
                    if not cross_namespace:
                        abort(
                            'Cross-namespace fetches are not allowed; pass '
                            '--cross-namespace to fetch from another namespace'
                        )
                    remote_schema = key
                    source_key = key.split('-', 1)[1]
                else:
                    abort(f'No schema found for source {key!r}')
                local_schema = app.session_manager.current_schema
                assert local_schema is not None

                app.session_manager.set_current_schema(remote_schema)
                remote_session = app.session_manager.session()
                assert remote_session.info['schema'] == remote_schema

                query = remote_session.query(Event)
                if not include_imported:
                    query = query.filter(
                        or_(
                            Event.meta['source'].astext.is_(None),
                            Event.meta['source'].astext == '',
                            *(
                                Event.meta['source'].astext.startswith(
                                    prefix, autoescape=True
                                )
                                for prefix in include_imported_source
                            )
                        )
                    )
                if tag:
                    query = query.filter(Event._tags.has_any(array(tag)))
                if location:
                    query = query.filter(
                        or_(*(
                            Event.location.op('~')(f'\\y{term}\\y')
                            for term in location
                        ))
                    )

                def remote_events(
                    query: Query[Event] = query,
                    source_key: str = source_key
                ) -> Iterator[EventImportItem]:

                    for event_ in query:
                        event_._es_skip = True
                        yield EventImportItem(
                            event=Event(
                                state=event_.state,
                                title=event_.title,
                                start=event_.start,
                                end=event_.end,
                                timezone=event_.timezone,
                                recurrence=event_.recurrence,
                                content=event_.content,
                                location=event_.location,
                                tags=event_.tags,
                                source=f'fetch-{source_key}-{event_.name}',
                                coordinates=event_.coordinates,
                                organizer=event_.organizer,
                                organizer_email=event_.organizer_email,
                                organizer_phone=event_.organizer_phone,
                                price=event_.price,
                            ),
                            image=(
                                event_file(event_.image.reference)
                                if event_.image else None
                            ),
                            image_filename=(
                                event_.image.name
                                if event_.image else None
                            ),
                            pdf=(
                                event_file(event_.pdf.reference)
                                if event_.pdf else None
                            ),
                            pdf_filename=(
                                event_.pdf.name
                                if event_.pdf else None
                            )
                        )

                # be sure to switch back to the local schema, lest we
                # accidentally update things on the remote
                app.session_manager.set_current_schema(local_schema)
                local_session = app.session_manager.session()
                local_events = EventCollection(local_session)

                # the responsible user is the first admin that was added
                local_admin = (
                    local_session.query(User)
                    .filter_by(role='admin')
                    .order_by(User.created).first()
                )

                if create_tickets and not local_admin:
                    abort('Can not create tickets, no admin is registered')

                def ticket_for_event(
                    event_id: UUID,
                    local_session: Session = local_session
                ) -> Ticket | None:
                    return TicketCollection(local_session).by_handler_id(
                        event_id.hex)

                with app.session_manager.disable_change_signals():
                    added, updated, purged = local_events.from_import(
                        remote_events(),
                        to_purge=[f'fetch-{source_key}'],
                        publish_immediately=False,
                        valid_state_transfers=valid_state_transfers,
                        published_only=published_only,
                    )

                    for event_ in added:
                        event_.submit()
                        if not create_tickets:
                            event_.publish()
                            continue

                        assert local_admin is not None
                        with local_session.no_autoflush:
                            tickets = TicketCollection(local_session)
                            new_ticket = tickets.open_ticket(
                                handler_code='EVN',
                                handler_id=event_.id.hex,
                                source=event_.meta['source'],
                                user=local_admin.username,
                            )
                            new_ticket.muted = True
                            TicketNote.create(
                                new_ticket,
                                request,
                                (f'Importiert von Instanz {key}'),
                                owner=local_admin.username,
                            )

                if getattr(app, 'fts_search_enabled', False):
                    if added or updated:
                        app.fts_indexer.process(
                            (
                                task
                                for event_ in chain(added, updated)
                                if (
                                    task := app.fts_orm_events.index_task(
                                        local_schema,
                                        event_,
                                    )
                                )
                                is not None
                            ),
                            local_session,
                        )
                    if purged:
                        app.fts_indexer.process(
                            (
                                {
                                    'action': 'delete',
                                    'schema': local_schema,
                                    'tablename': 'events',
                                    'owner_type': 'Event',
                                    'id': eid,
                                }
                                for eid in purged
                            ),
                            local_session,
                        )
                    local_session.flush()

                helper_request: OrgRequest = Bunch(  # type:ignore
                    current_username=local_admin and local_admin.username,
                    session=local_session)

                for event_id in purged:
                    ticket = ticket_for_event(event_id)
                    if ticket:
                        if not delete_orphaned_tickets:
                            if local_admin is None:
                                abort(
                                    'Can not close orphaned ticket, '
                                    'no admin is registered'
                                )
                            close_ticket(ticket, local_admin, helper_request)
                        else:
                            messages = MessageCollection(
                                local_session,
                                channel_id=ticket.number
                            )
                            for msg in messages.query():
                                local_session.delete(msg)
                            local_session.delete(ticket)

                result = vector_add(
                    result,
                    (len(added), len(updated), len(purged))
                )

            click.secho(
                f'Events successfully fetched '
                f'({result[0]} added, {result[1]} updated, '
                f'{result[2]} deleted)',
                fg='green'
            )

        except Exception:
            log.exception('Error fetching events')
            raise

    return _fetch


@cli.command('fix-directory-files')
@pass_group_context
def fix_directory_files(
    group_context: GroupContext
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    Not sure of this doubles the files, but actually the file
    reference remains, so it shouldn't

    This command will become obsolete as soon as the type of files in
    submissions are set correctly with type 'directory'.

    """
    def execute(request: OrgRequest, app: OrgApp) -> None:
        count = 0
        for entry in request.session.query(DirectoryEntry).all():
            for field in entry.directory.file_fields:
                field_data = entry.content['values'][field.id]
                if field_data and field_data.get('data', '').startswith('@'):
                    file_id = field_data['data'].lstrip('@')
                    file = request.session.query(File).filter_by(
                        id=file_id).first()
                    if file and file.type != 'directory':
                        new = DirectoryFile(
                            id=random_token(),
                            name=file.name,
                            note=file.note,
                            reference=file.reference
                        )
                        entry.files.append(new)
                        entry.content['values'][field.id][
                            'data'] = f'@{new.id}'
                        entry.content.changed()  # type:ignore[attr-defined]
                        count += 1
        if count:
            click.secho(
                f'{app.schema} - {count} files adapted with type `directory`',
                fg='green'
            )
    return execute


@cli.command('fix-submission-file-sizes')
@pass_group_context
def fix_submission_file_sizes(
    group_context: GroupContext
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    Updates the file size stored in form submission data to reflect the
    actual stored size (after resizing/compression) rather than the original
    upload size.

        `onegov-org --select /onegov_org/* fix-submission-file-sizes`
        `onegov-org --select /onegov_town6/* fix-submission-file-sizes`

    """

    def file_dicts(data: dict[str, object]) -> list[dict[str, object]]:
        """ Yields all single-file and multi-file dicts from submission
        data."""
        result = []
        for value in data.values():
            if isinstance(value, dict):
                result.append(value)
            elif isinstance(value, list):
                result.extend(item for item in value if isinstance(item, dict))
        return result

    def execute(request: OrgRequest, app: OrgApp) -> None:
        count = 0
        for submission in request.session.query(FormSubmission).all():
            changed = False
            for file_dict in file_dicts(submission.data):
                ref = file_dict.get('data', '')
                if not isinstance(ref, str) or not ref.startswith('@'):
                    continue
                file = request.session.query(File).filter_by(
                    id=ref[1:]
                ).first()
                if file is None:
                    continue
                try:
                    actual_size = file.reference.file.content_length
                except OSError:
                    continue
                if file_dict.get('size') == actual_size:
                    continue
                file_dict['size'] = actual_size
                changed = True
                count += 1

            if changed:
                submission.data.changed()  # type:ignore[attr-defined]

        click.secho(
            f'{app.schema} - updated sizes for {count} file field(s)',
            fg='green'
        )

    return execute


@cli.command('migrate-town', context_settings={'singular': True})
@pass_group_context
def migrate_town(
    group_context: GroupContext
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Migrates the database from an old town to the new town like in the
    upgrades.

    """

    def migrate_to_new_town(request: OrgRequest, app: OrgApp) -> None:
        context: UpgradeContext = Bunch(session=app.session())  # type:ignore
        migrate_theme_options(context)
        migrate_homepage_structure_for_town6(context)

    return migrate_to_new_town


@cli.command('migrate-links', context_settings={'singular': True})
@pass_group_context
@click.argument('old-uri')
@click.option('--dry-run', is_flag=True, default=False)
def migrate_links_cli(
    group_context: GroupContext,
    old_uri: str,
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Migrates url's in pages. Supports domains and full urls. Most of
    the urls are located in meta and content fields.
    """

    if '.' not in old_uri:
        click.secho('Domain must contain a dot')
        sys.exit(1)

    def execute(request: OrgRequest, app: OrgApp) -> None:
        if old_uri.startswith('http'):
            new_uri = request.host_url
        else:
            new_uri = request.domain
        migration = LinkMigration(request, old_uri=old_uri, new_uri=new_uri)
        total, grouped_count = migration.migrate_site_collection(
            test=dry_run
        )

        if total:
            click.secho(f'Total replaced: {total}')
            click.secho('Replaced links by group:')
            for group, counts in grouped_count.items():
                for field, count in counts.items():
                    if count:
                        click.secho(f'{group}.{field}: {count}')
        else:
            click.secho('Nothing found')

    return execute


@cli.command(context_settings={'default_selector': '*'})
@pass_group_context
def migrate_publications(
    group_context: GroupContext,
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Marks signed files for publication. """

    def mark_as_published(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        files = session.query(File).filter_by(signed=True).all()
        for file in files:
            file.publication = True
        if files:
            click.echo(
                f'{session.info["schema"]}: '
                f'Marked {len(files)} signed files for publication'
            )

    return mark_as_published


@cli.command(name='delete-invisible-links')
def delete_invisible_links() -> Callable[[OrgRequest, OrgApp], None]:
    """ Deletes all the data associated with a period, including:

    Example:
    .. code-block:: bash

        onegov-org --select /foo/bar delete-invisible-links

    """

    def delete_invisible_links(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        query = QueryChain(
            (session.query(Page),
             session.query(Resource),
             session.query(ExtendedDirectory),
             session.query(FormDefinition))
        )  # type:ignore
        models = query.all()

        click.echo(click.style(
            {session.info['schema']},
            fg='yellow'
        ))

        invisible_links: list[Tag] = []
        for page in models:
            # Find links with no text, only br tags and/or whitespaces
            for field in page.content_fields_containing_links_to_files:
                if not page.content.get(field):
                    continue

                cleaned = remove_empty_links(
                    page.content.get(field),
                    invisible_links
                )

                # Save the modified HTML back to page.text
                if page.content[field] != cleaned:
                    page.content[field] = cleaned

        click.echo(
            click.style(
                f'{session.info["schema"]}: '
                f'Deleted {len(invisible_links)} invisible links',
                fg='yellow'
            )
        )

    return delete_invisible_links


@cli.command(name='get-resources-and-forms')
@click.argument('option_file', type=click.File('rb'))
def get_resources_and_forms(
    option_file: IO[bytes]
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Get the resources and forms from the option file. """

    def print_resources_and_forms(request: OrgRequest, app: OrgApp) -> None:
        book = load_workbook(option_file)
        sheet = book['Reservationen']

        class OptionDict(TypedDict):
            options: set[str]
            type: str

        resources: dict[str, dict[str, OptionDict]] = {}
        for index, row in enumerate(sheet.rows):
            if index <= 3:
                continue
            for i, cell in enumerate(row):
                value = str(cell.value)
                if i == 0:
                    resource_name = value
                    if resource_name not in resources:
                        resources[resource_name] = {}
                if i == 13:  # Option name
                    option = value
                    if resources[resource_name].get(option) is None:
                        resources[resource_name][option] = {
                            'type': 'text',
                            'options': set()
                        }
                if i == 14:  # Option answer
                    answer = value
                    resources[resource_name][option]['options'].add(answer)
                if i == 15:  # Option price
                    if int(value) > 0:
                        resources[resource_name][option]['options'].remove(
                            answer)
                        answer = answer.replace(' (', ', ').replace(
                            ')', '') + f' ({value} CHF)'
                        resources[resource_name][option]['options'].add(
                            answer)
                        resources[resource_name][option]['type'] = 'radio'

        for resource in resources.keys():
            click.secho(resource, fg='blue')
            for option in resources[resource]:
                if resources[resource][option]['type'] == 'text':
                    click.secho(f'{option} = ___', fg='cyan')
                else:
                    click.secho(f'{option} =', fg='cyan')
                    for answer in resources[resource][option]['options']:
                        click.echo(f'    ( ) {answer}',)

    return print_resources_and_forms


def normalize_export_header(value: object) -> str:
    """ Removes leading and trailing whitespace and collapses multiple
    whitespace characters of a column header (or a header in the mapping
    yaml), so they match even if their spacing differs. """
    return ' '.join(str(value if value is not None else '').split())


def iter_export_rows(
    sheet: Any,
    required_headers: Iterable[str] = (),
    first_header: str = 'Objekt',
    max_header_row: int = 10,
) -> Iterator[dict[str, Any]]:
    """ Yields the data rows of a reservation or option export sheet as
    dicts keyed by the (normalized) column header.

    The number of rows before the data differs between exports, so the
    header row is located by its first cell. Headers occurring multiple
    times are numbered from their second occurrence on, e.g.
    "Objekt-Verwalter", "Objekt-Verwalter (2)", "Objekt-Verwalter (3)".

    Raises if the header row or one of the required headers isn't found,
    as the import would silently miss the data of these columns otherwise.
    """
    rows: Iterator[tuple[Any, ...]] = sheet.iter_rows(values_only=True)
    for row in islice(rows, max_header_row):
        if row and normalize_export_header(row[0]) == first_header:
            break
    else:
        raise click.ClickException(
            f'Header row starting with "{first_header}" not found in the '
            f'first {max_header_row} rows of sheet "{sheet.title}"')

    headers: list[str] = []
    occurrences: Counter[str] = Counter()
    for cell in row:
        header = normalize_export_header(cell)
        occurrences[header] += 1
        if occurrences[header] > 1:
            header = f'{header} ({occurrences[header]})'
        headers.append(header)

    missing = [
        header for header in dict.fromkeys(required_headers)
        if header not in headers
    ]
    if missing:
        raise click.ClickException(
            f'Columns not found in sheet "{sheet.title}": '
            + ', '.join(f'"{header}"' for header in missing)
            + '\nAvailable columns: '
            + ', '.join(f'"{header}"' for header in headers if header)
        )

    for row in rows:
        if not row:
            continue
        values = dict.fromkeys(headers)
        values.update(zip(headers, row))
        yield values


@cli.command(name='get-resource-options')
@click.argument('option_file', type=click.File('rb'))
@click.option('--field-names', is_flag=True, default=False,
              help='Map each option to its form field name.')
@click.option('--formcode-output', type=click.File('w', encoding='utf-8'),
              default=None,
              help='Also write the formcode snippets to this file.')
def get_resource_options(
    option_file: IO[bytes],
    field_names: bool,
    formcode_output: IO[str] | None
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Prints the resource_options section of the mapping yaml used by
    import-reservations, listing every resource of the option file with its
    options. The name is filled in if a resource with the same title exists.

    Each resource gets a formcode snippet with a field for each option.
    Options with only "ja" and/or "nein" as answers become a ja/nein radio
    defaulting to nein, options with numeric answers only become number
    fields and all others become text fields.

    With --field-names, every option is mapped to the id the formcode parser
    generates for its field. Otherwise the options are listed commented out.

    With --formcode-output, the snippets are written to the given file, to be
    imported with import-resource-options-formcode.

    onegov-org --select '/foo/bar' get-resource-options options.xlsx
        --field-names --formcode-output out.txt
    """
    from onegov.form import parse_formcode

    book = load_workbook(option_file, read_only=True)
    options: dict[str, dict[str, dict[str, None]]] = {}
    for row in iter_export_rows(book['Reservationen'], (
        OPTION_EXPORT_RESOURCE_COLUMN,
        OPTION_EXPORT_OPTION_COLUMN,
        OPTION_EXPORT_ANSWER_COLUMN,
    )):
        if row[OPTION_EXPORT_RESOURCE_COLUMN] is None:
            continue

        resource_name = str(row[OPTION_EXPORT_RESOURCE_COLUMN]).strip()
        resource_options = options.setdefault(resource_name, {})
        option_name = row[OPTION_EXPORT_OPTION_COLUMN]
        if option_name is None:
            continue

        answers = resource_options.setdefault(str(option_name).strip(), {})
        answer = row[OPTION_EXPORT_ANSWER_COLUMN]
        if isinstance(answer, float) and answer.is_integer():
            answer = int(answer)
        if answer is not None and str(answer).strip():
            answers[str(answer).strip()] = None
    book.close()

    def formcode(resource_options: dict[str, dict[str, None]]) -> str:
        lines = ['# Zubehör/Optionen']
        for option_name, answers in resource_options.items():
            if answers and {a.lower() for a in answers} <= {'ja', 'nein'}:
                lines.append(f'{option_name} =')
                lines.append('    ( ) ja')
                lines.append('    (x) nein')
            elif len(answers) > 1 and all(
                re.match(r'^[0-9]+$', a) for a in answers
            ):
                lines.append(f'{option_name} = ___/^[0-9]+$')
            else:
                lines.append(f'{option_name} = ___')
        return '\n'.join(lines)

    snippets = {
        resource_name: formcode(resource_options)
        for resource_name, resource_options in options.items()
        if resource_options
    }

    if formcode_output is not None:
        for resource_name, snippet in snippets.items():
            click.echo(f'# {resource_name}', file=formcode_output)
            click.echo('```', file=formcode_output)
            click.echo(snippet, file=formcode_output)
            click.echo('```', file=formcode_output)
            click.echo('', file=formcode_output)

    def get_field_names(resource_name: str) -> dict[str, str]:
        if resource_name not in snippets:
            return {}
        try:
            fields = parse_formcode(snippets[resource_name])
        except FormError as e:
            click.secho(f'Invalid formcode for {resource_name}: {e!r}',
                        fg='red', err=True)
            return {}
        return {field.label: field.id for field in fields}

    def quote(value: str) -> str:
        return "'{}'".format(value.replace("'", "''"))

    def print_resource_options(request: OrgRequest, app: OrgApp) -> None:
        names = {
            res.title.strip(): res.name
            for res in ResourceCollection(app.libres_context).query()
        }

        click.echo('resource_options:')
        for resource_name, resource_options in options.items():
            click.echo(f'  {quote(resource_name)}:')
            click.echo(f'    name: {names.get(resource_name, "")}')
            click.echo('')
            if field_names:
                ids = get_field_names(resource_name)
                click.echo('    options:')
                for option in resource_options:
                    field_id = ids.get(option, '')
                    click.echo(f'      {quote(option)}: {field_id}')
            else:
                click.echo('    # options:')
                for option in resource_options:
                    click.echo(f'    #   {quote(option)}:')
            click.echo('')

    return print_resource_options


@cli.command(name='import-resource-options-formcode')
@click.argument('formcode_file', type=click.File('r', encoding='utf-8'))
@click.argument('mapping_yaml', type=click.File('rb'))
@click.option('--dry-run', is_flag=True, help='Validate without saving.')
def import_resource_options_formcode(
    formcode_file: IO[str],
    mapping_yaml: IO[bytes],
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Appends the formcode snippets generated by
    get-resource-options --formcode-output to the form of the resource mapped
    to the resource name in the resource_options (or resources) section of
    the mapping yaml. The snippet is added below the existing formcode, the
    existing fields are kept. Resources whose form already contains the
    snippet are skipped.

    onegov-org --select '/foo/bar' import-resource-options-formcode out.txt
        mapping.yaml
    """
    from onegov.form import parse_formcode

    mapping = yaml.safe_load(mapping_yaml) or {}
    resource_names = {
        normalize_resource_name(title): entry['name']
        for section in ('resources', 'resource_options')
        for title, entry in (mapping.get(section) or {}).items()
        if entry and entry.get('name')
    }

    snippets: dict[str, str] = {}
    resource_name: str | None = None
    lines: list[str] | None = None
    for line in formcode_file.read().splitlines():
        if lines is None:
            if line.startswith('# '):
                resource_name = line[2:].strip()
            elif line.strip() == '```' and resource_name is not None:
                lines = []
        elif line.strip() == '```':
            assert resource_name is not None
            snippets[resource_name] = '\n'.join(lines).strip()
            resource_name = None
            lines = None
        else:
            lines.append(line)

    def import_formcode(request: OrgRequest, app: OrgApp) -> None:
        resources = ResourceCollection(app.libres_context)

        updated = 0
        for title, snippet in snippets.items():
            if not snippet:
                continue

            name = resource_names.get(normalize_resource_name(title))
            if name is None:
                click.secho(f'Resource not in mapping: {title}', fg='yellow')
                continue

            resource = resources.by_name(name)
            if resource is None:
                click.secho(f'Resource not found: {title} ({name})',
                            fg='yellow')
                continue

            definition = (resource.definition or '').rstrip()
            if snippet in definition:
                click.echo(f'Already imported: {title}')
                continue

            new_definition = f'{definition}\n\n{snippet}'.lstrip()
            try:
                parse_formcode(new_definition, enable_edit_checks=True)
            except FormError as e:
                click.secho(f'Invalid formcode for {title}: {e!r}', fg='red')
                continue

            resource.definition = new_definition
            updated += 1
            click.secho(f'Updated: {title}', fg='green')

        click.echo(f'{updated} resource(s) updated')
        if dry_run:
            transaction.abort()
            click.echo('Dry run complete. No changes saved.')

    return import_formcode


class ReservationImportLog:
    """ Echoes messages to the console and writes them to three log files:

    - success: only the successfully imported reservations (and blockers)
    - warning: form errors and other problems which don't prevent the
      import, e.g. skipped reservations or options missing in the mapping
    - error: only the reservations (and blockers) which failed
    """

    def __init__(
        self,
        success_fh: IO[str],
        warning_fh: IO[str],
        error_fh: IO[str]
    ) -> None:
        self.success_fh = success_fh
        self.warning_fh = warning_fh
        self.error_fh = error_fh

    @staticmethod
    def _write(fh: IO[str], message: str) -> None:
        fh.write(message + '\n')
        fh.flush()

    def success(self, message: str) -> None:
        click.secho(message, fg='green')
        self._write(self.success_fh, message)

    def warning(self, message: str) -> None:
        click.secho(message, fg='yellow')
        self._write(self.warning_fh, message)

    def failure(self, message: str) -> None:
        click.secho(message, fg='red')
        self._write(self.error_fh, message)

    def info(self, message: str) -> None:
        """ Section headers and totals, only printed to the console. """
        click.echo(message)


RESERVATION_TEST_RUN_LIMIT = 4


class ImportedReservation(TypedDict):
    state: str
    general: dict[str, Any]
    fields: dict[str, Any]
    dates: list[datetime]
    # The number of rows of the export the reservation was read from
    rows: NotRequired[int]
    # The start and end of each of these rows (not split into days)
    ranges: NotRequired[list[tuple[datetime, datetime]]]
    # The distinct comments of these rows, added as a ticket note
    notes: NotRequired[list[str]]


# resource name -> reservation id -> reservation
ImportedReservations = dict[str, dict[str, ImportedReservation]]


def reservation_import_options(
    func: Callable[..., Any]
) -> Callable[..., Any]:
    """ Options shared by all reservation import commands. """

    for option in reversed((
        click.option('--dry-run', is_flag=True, default=False),
        click.option(
            '--test-run', is_flag=True, default=False,
            help=f'Only import the first {RESERVATION_TEST_RUN_LIMIT} '
                 f'reservations per resource (and the first '
                 f'{RESERVATION_TEST_RUN_LIMIT} dates per reservation).'),
        click.option(
            '--success-log', default='import_reservations_success.log',
            type=click.Path(dir_okay=False),
            help='Log file for successfully imported reservations.'),
        click.option(
            '--warning-log', default='import_reservations_warnings.log',
            type=click.Path(dir_okay=False),
            help='Log file for form errors and other warnings.'),
        click.option(
            '--error-log', default='import_reservations_errors.log',
            type=click.Path(dir_okay=False),
            help='Log file for reservations which failed to import.'),
        click.option(
            '--default-email', required=True,
            help='E-mail address used for reservations without one.'),
    )):
        func = option(func)
    return func


def run_logged_reservation_import(
    success_log: str,
    warning_log: str,
    error_log: str,
    run: Callable[[ReservationImportLog], None]
) -> None:
    """ Opens the log files and runs the given import with them. """

    success_path = Path(success_log)
    warning_path = Path(warning_log)
    error_path = Path(error_log)
    for path in (success_path, warning_path, error_path):
        path.parent.mkdir(parents=True, exist_ok=True)

    with (
        success_path.open('w', encoding='utf-8') as success_fh,
        warning_path.open('w', encoding='utf-8') as warning_fh,
        error_path.open('w', encoding='utf-8') as error_fh,
    ):
        log = ReservationImportLog(success_fh, warning_fh, error_fh)
        log.info(f'Reservation import started at '
                 f'{datetime.now():%Y-%m-%d %H:%M:%S}')
        try:
            run(log)
        except BaseException as e:
            log.failure(f'Import aborted with {e!r}. Reservations '
                      f'committed before this point are kept.')
            raise

    click.secho(f'Success log written to {success_path.resolve()}',
                fg='cyan')
    click.secho(f'Warning log written to {warning_path.resolve()}',
                fg='cyan')
    click.secho(f'Error log written to {error_path.resolve()}',
                fg='cyan')


# Headers of the columns of the reservation export (sheet
# "Reservationsdaten") which are read by the import
RESERVATION_EXPORT_RESOURCE_COLUMN = 'Objekt'
RESERVATION_EXPORT_ORDER_COLUMN = 'Bestell-Nr.'
RESERVATION_EXPORT_ID_COLUMN = 'Warenkorb-Nr.'
RESERVATION_EXPORT_START_COLUMN = 'Startdatum'
RESERVATION_EXPORT_END_COLUMN = 'Enddatum'
RESERVATION_EXPORT_EMAIL_COLUMN = 'E-Mail'
RESERVATION_EXPORT_STATE_COLUMN = 'Status'

# Column with the internal note of the manager, which is added as a note to
# the ticket of the reservation
RESERVATION_EXPORT_NOTE_COLUMN = 'Hinweis zur Reservation'

# Columns which are always read by the import, so they are ignored if they
# are listed in the shared_fields of the mapping
RESERVATION_EXPORT_FIXED_COLUMNS = {
    RESERVATION_EXPORT_RESOURCE_COLUMN,
    RESERVATION_EXPORT_ID_COLUMN,
    RESERVATION_EXPORT_START_COLUMN,
    RESERVATION_EXPORT_END_COLUMN,
    RESERVATION_EXPORT_EMAIL_COLUMN,
    RESERVATION_EXPORT_STATE_COLUMN,
}

# Columns that differ between the rows of the same reservation (order
# number, dates, times, weekday, number of dates and duration), so they
# aren't compared when deciding whether to merge rows
RESERVATION_EXPORT_PER_DATE_COLUMNS = {
    RESERVATION_EXPORT_ORDER_COLUMN,
    RESERVATION_EXPORT_START_COLUMN,
    'Start',
    RESERVATION_EXPORT_END_COLUMN,
    'Ende',
    'Wochentag',
    'Anzahl Termine',
    'Buchungsdauer in Stunden',
}

# Columns which are joined with a space instead of a comma if they are
# mapped to the same form field (street and house number)
RESERVATION_EXPORT_SPACE_JOINED_COLUMNS = {'Strasse', 'Nr.'}

# Amount columns, the amounts of all rows of a reservation are added up
# (they differ between its rows, so they aren't compared when merging rows)
RESERVATION_EXPORT_SUMMED_COLUMNS = {
    'Objektbetrag',
    'Zubehörbetrag',
    'Optionsbetrag',
    'Postenbetrag',
    'Totalbetrag exkl. Gebühr',
}

# Headers of the columns of the option export (sheet "Reservationen")
# which are read by the import
OPTION_EXPORT_RESOURCE_COLUMN = 'Objekt'
OPTION_EXPORT_ORDER_COLUMN = 'Reservation'
OPTION_EXPORT_ID_COLUMN = 'Warenkorb-Nr.'
OPTION_EXPORT_OPTION_COLUMN = 'Zubehör/Option'
OPTION_EXPORT_ANSWER_COLUMN = 'Antwort'

# Imported reservations with these states are skipped
IMPORT_SKIPPED_STATES = ('annulliert',)

# Tickets of imported reservations with these states are accepted but not
# closed
IMPORT_OPEN_STATES = ('unbestätigt',)


def split_reservation_into_days(
    start: datetime,
    end: datetime
) -> list[datetime]:
    """ Splits reservations spreading across multiple days into one
    reservation per day, e.g. 1.1. 08:00 - 3.1. 10:00 becomes
    1.1. 08:00 - 24:00, 2.1. 00:00 - 24:00, 3.1. 00:00 - 10:00

    The days end at 23:59:59.999999 (time.max), so libres recognizes
    whole days. Otherwise 00:00 - 23:59 on the day the clocks go back (25
    hours) would be rejected as longer than 24 hours.

    Returns a flat list of alternating start and end dates.
    """
    # Interpret an end at midnight of the same day as the end of that day
    if end.date() == start.date() and end.time() == time(0, 0):
        end = datetime.combine(end.date(), time.max)

    dates = []
    day_start = start
    while day_start.date() < end.date():
        dates.append(day_start)
        dates.append(datetime.combine(day_start.date(), time.max))
        day_start = datetime.combine(
            day_start.date() + timedelta(days=1), time(0, 0))
    # Skip an empty last day if the reservation ends at midnight
    if day_start < end or not dates:
        dates.append(day_start)
        dates.append(end)
    return dates


def select_resources(
    app: OrgApp,
    patterns: Iterable[str]
) -> list[Resource]:
    """ Returns the resources whose name (as used in the URL) matches one of
    the given patterns, which may contain wildcards (e.g. "lagerhaus-*").
    Aborts if a pattern matches no resource. """
    collection = ResourceCollection(app.libres_context)
    resources = collection.query().order_by(Resource.title).all()
    selected: list[Resource] = []
    for pattern in patterns:
        matches = [r for r in resources if fnmatch(r.name or '', pattern)]
        if not matches:
            abort(f'No resource matches {pattern}')
        selected.extend(r for r in matches if r not in selected)
    return [collection.bind(r) for r in selected]


class MissingAllocationError(Exception):
    """ There's no allocation to reserve the given dates on. """


def overnight_stay_days(
    ranges: Iterable[tuple[datetime, datetime]]
) -> list[datetime]:
    """ Turns overnight stays (e.g. 1.1. 15:00 - 3.1. 10:00) into whole days
    from the first day up to the day before the last one (1.1. and 2.1.).
    A stay starting and ending on the same day is booked on that day.

    Returns a flat list of alternating start and end dates, each covering
    exactly one whole day.
    """
    days: set[date] = set()
    for start, end in ranges:
        day = start.date()
        last = max(end.date(), day + timedelta(days=1))
        while day < last:
            days.add(day)
            day += timedelta(days=1)

    dates = []
    for day in sorted(days):
        dates.append(datetime.combine(day, time(0, 0)))
        dates.append(datetime.combine(day, time.max))
    return dates


def ensure_virtual_allocation(
    session: Session,
    day: date,
    scheduler: Scheduler,
    timezone: str
) -> bool:
    """ Creates a whole-day virtual allocation for the given day if none
    exists yet. Returns True if one was created. """

    allocation_range = sedate.get_date_range(
        sedate.replace_timezone(sedate.as_datetime(day), timezone),
        time(0, 0),
        time(23, 59)
    )
    if session.query(
        scheduler.allocations_in_range(*allocation_range).exists()
    ).scalar():
        return False
    scheduler.allocate(
        allocation_range,
        partly_available=True,
        whole_day=True,
        quota=1,
        quota_limit=1,
    )
    return True


def create_imported_reservations(
    request: OrgRequest,
    app: OrgApp,
    log: ReservationImportLog,
    reservations: ImportedReservations,
    skipped_states: Collection[str] = IMPORT_SKIPPED_STATES,
    open_states: Collection[str] = IMPORT_OPEN_STATES,
    unmapped_count: int = 0,
    internal_layer: bool = True,
    hide_import_no: bool = False,
) -> None:
    """ Creates the reservations, their submissions and tickets.

    A reservation is only imported if all its dates can be reserved,
    otherwise all its dates are rolled back and it is logged as failed.

    By default, the reservations are made on the internal (virtual) layer,
    with a whole-day allocation created for each date as needed. With
    ``internal_layer=False`` they are made on the regular allocations
    (availability periods) instead, which need to exist for each date.

    :param reservations: The reservations keyed by the resource name used
        in the database (not the title).
    :param skipped_states: Reservations with these states are skipped.
    :param open_states: Tickets of reservations with these states are
        accepted but not closed.
    :param unmapped_count: The number of reservations which couldn't be
        mapped to a resource, they are counted as failed in the summary.
    :param hide_import_no: Leaves the ja/nein import fields empty unless
        they are answered with ja, so they aren't shown on the ticket (see
        hide_import_no_answers).
    """

    user = UserCollection(request.session).by_username('info@seantis.ch')
    if not user:
        abort('info@seantis.ch not found in users')

    resources = ResourceCollection(app.libres_context)
    forms = FormCollection(request.session)
    tickets = TicketCollection(request.session)

    # Commit in batches, so a late failure doesn't lose everything
    commit_interval = 500
    imported_count = 0
    failed_count = unmapped_count
    skipped_count = 0

    for resource_name, resource_reservations in reservations.items():
        resource = resources.by_name(resource_name.lower())
        if not resource:
            log.failure(
                f'Resource {resource_name} not found in the database, '
                f'{len(resource_reservations)} reservation(s) NOT imported: '
                f'{", ".join(resource_reservations)}'
            )
            failed_count += len(resource_reservations)
            continue

        resource_imported = resource_failed = resource_skipped = 0

        # Creating reservations
        assert resource.form_class is not None
        resource_id = resource.id
        choices = form_choices(resource.form_class)
        decimals = decimal_fields(resource.form_class)
        hidden_fields = (
            import_yes_no_fields(choices) if hide_import_no else set())
        log.info(f'Importing reservations for {resource.title}')
        # The internal (virtual) layer ignores the regular allocations but
        # still blocks against them
        scheduler = (
            resource.virtual_scheduler if internal_layer
            else resource.scheduler
        )

        for id, reservation in resource_reservations.items():
            if reservation['state'] in skipped_states:
                log.warning(
                    f'{id}: Reservation state is {reservation["state"]}, '
                    f'skipping {resource.title}')
                resource_skipped += 1
                continue

            email = str(reservation['general'].get('email'))
            session_id = uuid4()
            reserve = partial(
                scheduler.reserve,
                email=email,
                session_id=session_id,
                single_token_per_session=True,
                data={'accepted': True}
            )

            # All dates of the reservation are rolled back if one fails,
            # otherwise the reserved dates would remain without a ticket
            reservation_savepoint = transaction.savepoint()

            # Conflicts, the reasons are logged together with the failed
            # reservation
            failures: list[str] = []
            token_uuid: UUID | None = None
            dates = reservation['dates']
            for start, end in zip(dates[::2], dates[1::2]):
                savepoint = transaction.savepoint()
                try:
                    if internal_layer:
                        ensure_virtual_allocation(
                            request.session, start.date(), scheduler,
                            resource.timezone)
                    elif not request.session.query(
                        scheduler.allocations_in_range(start, end).exists()
                    ).scalar():
                        # libres would silently reserve nothing
                        raise MissingAllocationError
                    token_uuid = reserve(dates=(start, end))
                    continue
                except MissingAllocationError:
                    reason = 'No availability period (allocation)'
                except InvalidEmailAddress:
                    reason = f'{email} is an invalid e-mail address'
                except ReservationTooLong:
                    reason = ('Reservation longer than 24 hours (e.g. on '
                              'the day the clocks go back)')
                except AlreadyReservedError:
                    reason = 'Booking conflict'
                except TimerangeTooLong:
                    reason = 'Timerange too long'
                except Exception as e:
                    reason = f'Error {e!r}'
                savepoint.rollback()
                failures.append(f'{start} - {end}: {reason}')

            if failures or token_uuid is None:
                reservation_savepoint.rollback()
                details = ''.join(f'\n    {f}' for f in failures)
                log.failure(
                    f'{id}: Reservation NOT imported for {resource.title} '
                    f'({len(failures)} of {len(dates) // 2} date(s) failed, '
                    f'all its dates were rolled back){details}')
                resource_failed += 1
                continue

            # Filling the form
            form_data = {
                key: (
                    [str(v) for v in value]
                    if isinstance(value, list) else str(value)
                )
                for key, value in reservation['fields'].items()
            }
            for field_name, value, choice in resolve_choices(
                form_data, choices
            ):
                log.warning(
                    f'{id}: {field_name}: {value!r} imported as the '
                    f'choice {choice!r}')
            for field_name, value in coerce_decimals(form_data, decimals):
                log.warning(
                    f'{id}: {field_name}: {value!r} is not a number, not '
                    f'imported')
            hide_import_no_answers(form_data, hidden_fields)
            form = resource.form_class(data=form_data)

            # Form errors don't prevent the import, they are warnings
            form_is_valid = form.validate()
            if not form_is_valid:
                has_other_errors = False
                for field_name, errors in form.errors.items():
                    # Hidden "nein" answers are no valid choice on purpose
                    if (
                        field_name in hidden_fields
                        and form_data.get(field_name) is None
                    ):
                        continue
                    for error in errors:
                        is_required = (
                            isinstance(error, str)
                            and error == 'This field is required.'
                        )
                        has_other_errors |= not is_required
                        log.warning(
                            f'{id}: {field_name}: {error} '
                            f'(value: {form_data.get(field_name)!r})')
                if has_other_errors:
                    form_data_show = json.dumps(
                        form_data, indent=4, default=str)
                    log.warning(f'{id}: form data: {form_data_show}')

            submission = forms.submissions.add_external(
                form=form,
                state='pending',
                id=token_uuid
            )

            scheduler.queries.confirm_reservations_for_session(session_id)
            scheduler.approve_reservations(token_uuid)

            if form_is_valid:
                forms.submissions.complete_submission(submission)
            else:
                # complete_submission re-validates and would raise
                # UnableToComplete, so we complete it manually
                submission.state = 'complete'
                with warnings.catch_warnings():
                    warnings.filterwarnings(
                        action='ignore',
                        message=r'Flushing object',
                        category=SAWarning
                    )
                    forms.session.flush()
                forms.session.expunge(submission)

            with forms.session.no_autoflush:
                ticket = tickets.open_ticket(
                    handler_code='RSV', handler_id=token_uuid.hex
                )
                ticket.accept_ticket(user)
                if reservation.get('notes'):
                    TicketNote.create(
                        ticket,
                        request,
                        '\n\n'.join(reservation['notes']),
                        owner=user.username,
                    )
                if reservation['state'] not in open_states:
                    ticket.close_ticket()

            log.success(f'{id}: Successfully imported reservation '
                        f'for {resource.title} at {dates[0]} - '
                        f'{dates[-1]}')
            imported_count += 1
            resource_imported += 1

            if imported_count % commit_interval == 0:
                transaction.commit()
                log.info(f'Committed {imported_count} reservations')

                # The session is closed on commit, so we need to
                # re-fetch the objects we keep using
                user = UserCollection(request.session).by_username(
                    'info@seantis.ch')
                assert user is not None
                refetched = resources.by_id(resource_id)
                if refetched is None:
                    log.failure(f'Failed to re-fetch resource '
                              f'{resource_name}, the rest of its '
                              f'reservations was NOT imported')
                    break
                resource = refetched
                assert resource.form_class is not None
                scheduler = (
                    resource.virtual_scheduler if internal_layer
                    else resource.scheduler
                )

        transaction.commit()
        failed_count += resource_failed
        skipped_count += resource_skipped
        log.info(f'Committed reservations for {resource_name}: '
                 f'{resource_imported} imported, {resource_failed} failed, '
                 f'{resource_skipped} skipped ({imported_count} imported '
                 f'in total)')

    log.info(f'Import finished: {imported_count} reservation(s) imported, '
             f'{failed_count} failed, {skipped_count} skipped (state '
             f'{", ".join(skipped_states)})')


class ImportedBlocker(TypedDict):
    reason: str | None
    dates: list[datetime]


def create_imported_blockers(
    request: OrgRequest,
    app: OrgApp,
    log: ReservationImportLog,
    resource_name: str,
    blockers: dict[str, ImportedBlocker],
) -> None:
    """ Adds the blockers to the virtual layer of the given resource. Each
    blocker gets a single token for all its dates. """

    if not blockers:
        return

    resource = ResourceCollection(app.libres_context).by_name(
        resource_name.lower())
    if not resource:
        log.failure(f'Resource {resource_name} not found in the database, '
                  f'{len(blockers)} blocker(s) NOT imported')
        return

    log.info(f'Importing blockers for {resource.title}')
    scheduler = resource.virtual_scheduler
    imported_count = 0

    for id, blocker in blockers.items():
        dates = blocker['dates']
        ranges = list(zip(dates[::2], dates[1::2]))

        # Also rolls back the virtual allocations created for this blocker
        savepoint = transaction.savepoint()
        try:
            for start, _end in ranges:
                ensure_virtual_allocation(
                    request.session, start.date(), scheduler,
                    resource.timezone)
            scheduler.add_blocker(dates=ranges, reason=blocker['reason'])
        except AlreadyReservedError:
            savepoint.rollback()
            log.failure(
                f'{id}: Blocker NOT imported, it conflicts with an existing '
                f'reservation or blocker in {resource.title} at '
                f'{dates[0]} - {dates[-1]}')
            continue
        except Exception as e:
            savepoint.rollback()
            log.failure(
                f'{id}: Blocker NOT imported, error {e!r} adding it to '
                f'{resource.title} at {dates[0]} - {dates[-1]}')
            continue

        log.success(f'{id}: Successfully imported blocker for '
                    f'{resource.title} at {dates[0]} - {dates[-1]} '
                    f'(reason: {blocker["reason"]!r})')
        imported_count += 1

    transaction.commit()
    log.info(f'Committed {imported_count} blockers for {resource_name}')


def print_imported_reservations(reservations: ImportedReservations) -> None:
    res_show = json.dumps(reservations, indent=4, default=str)
    click.secho(f'Reservations: {res_show}', fg='green')


def normalize_export_detail(value: object) -> str:
    text = re.sub(r'<br\s*/?>', ' ', str(value or ''), flags=re.IGNORECASE)
    return ' '.join(text.split())


def normalize_resource_name(value: object) -> str:
    """ Removes leading and trailing whitespace and collapses multiple
    whitespace characters, so resource names of the export and the mapping
    match even if their spacing differs. """
    return ' '.join(str(value).split())


def mapped_resource_options(yaml_dict: dict[str, Any]) -> dict[str, Any]:
    """ The resource_options section of the mapping yaml, keyed by the
    (normalized) resource name of the export. """
    return {
        normalize_resource_name(name): entry
        for name, entry
        in (yaml_dict.get('resource_options') or {}).items()
    }


def mapped_columns(mapping: dict[Any, str] | None) -> list[tuple[str, str]]:
    """ The (normalized) column headers and form fields of a column mapping
    of the mapping yaml (shared_fields or the fields of a resource).

    The columns which are always read by the import are ignored.
    """
    return [
        (column, field) for column, field in (
            (normalize_export_header(column), field)
            for column, field in (mapping or {}).items()
        )
        if column not in RESERVATION_EXPORT_FIXED_COLUMNS
    ]


def normalize_export_value(value: object) -> str:
    """ Export values (and the values in the mapping yaml) are compared case
    insensitively, ignoring leading, trailing and repeated whitespace. """
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return ' '.join(
        str(value if value is not None else '').split()).casefold()


# column header or option name -> export value -> form fields and values
type ValueMapping = dict[str, dict[str, dict[str, Any]]]


def mapped_values(mapping: dict[Any, Any] | None) -> ValueMapping:
    """ A value mapping of the mapping yaml (the values of the yaml or of a
    resource), with normalized headers / option names and export values.

    An export value mapped to nothing sets no fields, fields without a value
    are ignored.
    """
    return {
        normalize_export_header(source): {
            normalize_export_value(value): {
                field: field_value
                for field, field_value in (fields or {}).items()
                if field_value is not None
            }
            for value, fields in (values or {}).items()
        }
        for source, values in (mapping or {}).items()
    }


def merge_value_mappings(
    shared: ValueMapping,
    resource: ValueMapping
) -> ValueMapping:
    """ The values of a resource override the shared ones per export
    value, the other shared values of the same source still apply. """
    return {
        source: {**shared.get(source, {}), **resource.get(source, {})}
        for source in {**shared, **resource}
    }


def translate_value(
    values: ValueMapping,
    source: str,
    value: object
) -> dict[str, Any] | None:
    """ The form fields and values an export value is mapped to, None if
    there is no mapping for it. """
    mapping = values.get(source)
    if mapping is None:
        return None
    return mapping.get(normalize_export_value(value))


class ExportMappingProblems(NamedTuple):
    """ Parts of the export missing in the mapping yaml. """

    #: '<resource>: <option>', options without a mapping
    options: set[str]
    #: '<resource>: <column or option>: <value>', export values of a
    #: column or option in values, which aren't mapped and not imported
    #: otherwise (the column or option isn't mapped to a field)
    values: set[str]
    #: Columns or options in values which are neither a column of the
    #: reservation export nor an option with answers in the option export
    sources: set[str]

    def report(
        self,
        log: ReservationImportLog,
        export_names: Collection[str] | None = None
    ) -> None:
        """ Logs the problems (of the given export resource names only). """

        def selected(entry: str) -> bool:
            return export_names is None or any(
                entry.startswith(f'{name}: ') for name in export_names)

        for option in sorted(filter(selected, self.options)):
            log.warning(f'Option not found in the mapping file: {option}')
        for value in sorted(filter(selected, self.values)):
            log.warning(f'Value not found in the mapping file: {value}')
        for source in sorted(self.sources):
            log.warning(
                f'Column or option of the values in the mapping file not '
                f'found in the export: {source}')


def form_choices(form_class: type[Form]) -> dict[str, list[str]]:
    """ The choice values of the fields with choices (radio buttons,
    checkboxes, selects) of a form, by field name. """

    def choice_value(choice: Any) -> str:
        # SelectChoice (with value and label) or (value, label) tuples
        if hasattr(choice, 'value'):
            return str(choice.value)
        if isinstance(choice, (tuple, list)):
            return str(choice[0])
        return str(choice)

    return {
        field.name: [choice_value(choice) for choice in choices]
        for field in form_class()
        if isinstance(
            choices := getattr(field, 'choices', None), (list, tuple))
    }


def decimal_fields(form_class: type[Form]) -> set[str]:
    """ The names of the decimal fields of a form. """
    from wtforms.fields import DecimalField

    return {
        field.name for field in form_class()
        if isinstance(field, DecimalField)
    }


def coerce_decimals(
    form_data: dict[str, Any],
    decimals: Collection[str]
) -> list[tuple[str, str]]:
    """ Converts the values of decimal fields to Decimal, as the form
    doesn't convert the data it is created with (and the validation fails
    with a TypeError on strings). Values which aren't a number are removed.

    Returns (field, value) of the removed values.
    """
    invalid = []
    for field in decimals:
        value = form_data.get(field)
        if not isinstance(value, str):
            continue
        try:
            form_data[field] = Decimal(value) if value.strip() else None
        except InvalidOperation:
            invalid.append((field, value))
            form_data[field] = None
    return invalid


def add_amounts(current: str | None, value: str) -> str | None:
    """ Adds an amount of the export to the amounts added up so far. Empty
    values count as 0, but stay empty if all amounts are empty. None if one
    of them isn't a number. """
    amounts = [a for a in (current, value) if a and a.strip()]
    if not amounts:
        return ''
    try:
        return str(sum((Decimal(a) for a in amounts), Decimal(0)))
    except InvalidOperation:
        return None


# Prefix of the ids of the fields added for the import (the "Import"
# fieldset of the formcode imported with import-resource-options-formcode)
IMPORT_FIELD_PREFIX = 'import_'


def import_yes_no_fields(choices: dict[str, list[str]]) -> set[str]:
    """ The import fields (see IMPORT_FIELD_PREFIX) with only ja and nein as
    choices. """
    return {
        field for field, values in choices.items()
        if field.startswith(IMPORT_FIELD_PREFIX)
        and {normalize_export_value(v) for v in values} == {'ja', 'nein'}
    }


def hide_import_no_answers(
    form_data: dict[str, Any],
    fields: Collection[str]
) -> None:
    """ Empties the given ja/nein fields unless they are answered with ja,
    so they aren't shown on the ticket. They are set to None explicitly, as
    missing fields would get their default (nein) instead. """
    for field in fields:
        value = form_data.get(field)
        if not isinstance(value, str) or normalize_export_value(value) != 'ja':
            form_data[field] = None


def first_word(text: str) -> str:
    match = re.search(r'\w+', text)
    return match.group(0).casefold() if match else ''


def match_choice(value: str, choices: Sequence[str]) -> str | None:
    """ The choice matching an export value: the same choice, else the only
    one equal to it case insensitively, else the only one starting with the
    same word (e.g. "Nein, wir reinigen selber" for "Nein, wir reinigen
    die Räume selber."). None if there is no (unique) match. """
    if value in choices:
        return value
    for key in (normalize_export_value, first_word):
        wanted = key(value)
        if not wanted:
            continue
        matches = [choice for choice in choices if key(choice) == wanted]
        if len(matches) == 1:
            return matches[0]
    return None


def resolve_choices(
    form_data: dict[str, Any],
    choices: dict[str, list[str]]
) -> list[tuple[str, str, str]]:
    """ Replaces the values of choice fields which aren't one of their
    choices with the matching choice (see match_choice), values without a
    match are left as they are (and fail the form validation).

    Returns (field, value, choice) of the values which only matched by
    their first word, as these might be wrong.
    """
    word_matches = []

    def resolve(field: str, value: str) -> str:
        choice = match_choice(value, choices[field])
        if choice is None or choice == value:
            return value
        if normalize_export_value(choice) != normalize_export_value(value):
            word_matches.append((field, value, choice))
        return choice

    for field, value in form_data.items():
        if field not in choices:
            continue
        if isinstance(value, list):
            form_data[field] = [resolve(field, str(v)) for v in value]
        elif isinstance(value, str) and value:
            form_data[field] = resolve(field, value)
    return word_matches


def parse_reservation_export(
    reservation_file: IO[bytes],
    option_file: IO[bytes] | None,
    yaml_dict: dict[str, Any],
    default_email: str,
    test_run: bool = False,
) -> tuple[ImportedReservations, ExportMappingProblems]:
    """ Reads the reservations of the export, keyed by the resource name of
    the export and the shopping cart id (Warenkorb-Nr.).

    Rows with the same shopping cart id are merged into one reservation if
    all their imported columns match. Rows whose details differ become
    separate reservations, keyed as "<id> (2)", "<id> (3)", ...

    The columns listed in shared_fields are imported for all resources, the
    ones listed in the fields of a resource (in resource_options) only for
    this resource, in addition to the shared ones.

    The values (of the yaml and of a resource) map export values of a column
    or option to form fields and their values, e.g. a "Preiskategorie" to the
    choices of two form fields. Mapped export values aren't imported as they
    are, even if their column or option is mapped to a field as well.

    The amounts (see RESERVATION_EXPORT_SUMMED_COLUMNS) of all rows of a
    reservation are added up.

    Returns the reservations and the parts of the export missing in the
    mapping.
    """

    shared_fields = mapped_columns(yaml_dict.get('shared_fields'))
    resource_options = mapped_resource_options(yaml_dict)
    resource_fields = {
        resource_name: mapped_columns(entry.get('fields'))
        for resource_name, entry in resource_options.items()
        if entry and entry.get('fields')
    }
    prefilled_fields = yaml_dict.get('prefilled_fields') or {}
    shared_values = mapped_values(yaml_dict.get('values'))
    resource_values = {
        resource_name: merge_value_mappings(
            shared_values, mapped_values(entry.get('values')))
        for resource_name, entry in resource_options.items()
        if entry and entry.get('values')
    }
    problems = ExportMappingProblems(set(), set(), set())

    def columns_of(resource_name: str) -> list[tuple[str, str]]:
        return [*shared_fields, *resource_fields.get(resource_name, ())]

    def values_of(resource_name: str) -> ValueMapping:
        return resource_values.get(resource_name, shared_values)

    # The headers of the reservation export, to tell the columns of the
    # values from the options
    export_headers: set[str] = set()
    value_columns_cache: dict[str, list[str]] = {}

    def value_columns(resource_name: str) -> list[str]:
        if resource_name not in value_columns_cache:
            value_columns_cache[resource_name] = [
                source for source in values_of(resource_name)
                if source in export_headers
            ]
        return value_columns_cache[resource_name]

    # Rows of the same shopping cart (Warenkorb-Nr.) are only merged into
    # one reservation if all imported columns match (e-mail, status and
    # the shared and resource fields of the mapping)
    detail_columns_cache: dict[str, list[str]] = {}

    def detail_columns(resource_name: str) -> list[str]:
        if resource_name not in detail_columns_cache:
            detail_columns_cache[resource_name] = sorted(
                {
                    RESERVATION_EXPORT_EMAIL_COLUMN,
                    RESERVATION_EXPORT_STATE_COLUMN,
                    *(column for column, _ in columns_of(resource_name)),
                    *value_columns(resource_name),
                }
                - RESERVATION_EXPORT_PER_DATE_COLUMNS
                - RESERVATION_EXPORT_SUMMED_COLUMNS)
        return detail_columns_cache[resource_name]

    # A reservation may span multiple (not necessarily consecutive) rows
    # with the same shopping cart id
    reservations: ImportedReservations = {}
    # resource name -> (id, *details) -> reservation key
    keys: dict[str, dict[tuple[str, ...], str]] = {}
    # (resource name, order number) -> reservation key, for the options
    order_keys: dict[tuple[str, str], str] = {}
    book = load_workbook(reservation_file, read_only=True)
    rows = iter_export_rows(book['Reservationsdaten'], (
        *RESERVATION_EXPORT_FIXED_COLUMNS,
        *RESERVATION_EXPORT_PER_DATE_COLUMNS,
        RESERVATION_EXPORT_NOTE_COLUMN,
        *(column for column, _ in shared_fields),
        *(column for columns in resource_fields.values()
          for column, _ in columns),
    ))
    for row in rows:
        if not export_headers:
            export_headers.update(row)
        if row[RESERVATION_EXPORT_RESOURCE_COLUMN] is None:
            continue

        resource_name = normalize_resource_name(
            row[RESERVATION_EXPORT_RESOURCE_COLUMN])
        id = str(row[RESERVATION_EXPORT_ID_COLUMN])
        resource_reservations = reservations.setdefault(resource_name, {})
        resource_keys = keys.setdefault(resource_name, {})

        group = (
            id,
            *(normalize_export_detail(row[column])
              for column in detail_columns(resource_name))
        )
        key = resource_keys.get(group)
        if key is None:
            if (
                test_run
                and len(resource_reservations) >= RESERVATION_TEST_RUN_LIMIT
            ):
                continue
            count = sum(1 for g in resource_keys if g[0] == id)
            key = id if count == 0 else f'{id} ({count + 1})'
            resource_keys[group] = key
            resource_reservations[key] = {
                'state': '',
                'general': {},
                'fields': {},
                'dates': []
            }

        reservation = resource_reservations[key]
        reservation['rows'] = reservation.get('rows', 0) + 1
        order = row[RESERVATION_EXPORT_ORDER_COLUMN]
        if order is not None:
            order_keys[resource_name, str(order)] = key

        fields = reservation['fields']
        email = row[RESERVATION_EXPORT_EMAIL_COLUMN]
        if email is None:
            email = default_email
        reservation['general']['email'] = email
        fields['kontaktangaben_e_mail'] = email
        reservation['state'] = str(row[RESERVATION_EXPORT_STATE_COLUMN])

        note = str(row[RESERVATION_EXPORT_NOTE_COLUMN] or '').strip()
        notes = reservation.setdefault('notes', [])
        if note and note not in notes:
            notes.append(note)

        values = values_of(resource_name)
        for column, field in columns_of(resource_name):
            # Mapped values are set below
            if translate_value(values, column, row[column]) is not None:
                continue
            # 0 is a value (e.g. amounts), only empty cells are empty
            value = '' if row[column] is None else str(row[column])
            current = fields.get(field)
            if column in RESERVATION_EXPORT_SUMMED_COLUMNS:
                total = add_amounts(current, value)
                if total is not None:
                    fields[field] = total
                    continue
            if not current:
                fields[field] = value
            elif value not in current:
                separator = (
                    ' ' if column in RESERVATION_EXPORT_SPACE_JOINED_COLUMNS
                    else ', '
                )
                fields[field] = f'{current}{separator}{value}'

        for column in value_columns(resource_name):
            translated = translate_value(values, column, row[column])
            if translated is None:
                if normalize_export_value(row[column]) and not any(
                    column == c for c, _ in columns_of(resource_name)
                ):
                    problems.values.add(
                        f'{resource_name}: {column}: {row[column]}')
                continue
            for field, value in translated.items():
                if not fields.get(field):
                    fields[field] = value

        for field, value in prefilled_fields.items():
            if fields.get(field) is None:
                fields[field] = value

        # In a test run, also limit the dates of recurring reservations
        start = row[RESERVATION_EXPORT_START_COLUMN]
        end = row[RESERVATION_EXPORT_END_COLUMN]
        if (
            not test_run
            or len(reservation['dates']) < 2 * RESERVATION_TEST_RUN_LIMIT
        ):
            reservation['dates'].extend(
                split_reservation_into_days(start, end))
            reservation.setdefault('ranges', []).append((start, end))
    book.close()

    if option_file is None:
        return reservations, problems

    option_names: set[str] = set()

    resource_name = order = id = ''
    book = load_workbook(option_file, read_only=True)
    rows = iter_export_rows(book['Reservationen'], (
        OPTION_EXPORT_RESOURCE_COLUMN,
        OPTION_EXPORT_ORDER_COLUMN,
        OPTION_EXPORT_ID_COLUMN,
        OPTION_EXPORT_OPTION_COLUMN,
        OPTION_EXPORT_ANSWER_COLUMN,
    ))
    for row in rows:
        # The resource, order number and id are only set on the first row
        # of a reservation in some exports
        if row[OPTION_EXPORT_RESOURCE_COLUMN] is not None:
            resource_name = normalize_resource_name(
                row[OPTION_EXPORT_RESOURCE_COLUMN])
        if row[OPTION_EXPORT_ORDER_COLUMN] is not None:
            order = str(row[OPTION_EXPORT_ORDER_COLUMN])
        if row[OPTION_EXPORT_ID_COLUMN] is not None:
            id = str(row[OPTION_EXPORT_ID_COLUMN])

        # Match by order number, as one shopping cart may have been
        # split into several reservations
        key = order_keys.get((resource_name, order), id)
        option_reservation = reservations.get(resource_name, {}).get(key)
        if row[OPTION_EXPORT_OPTION_COLUMN] is None:
            continue
        option_name = str(row[OPTION_EXPORT_OPTION_COLUMN]).strip()
        source = normalize_export_header(option_name)
        option_names.add(source)
        if option_reservation is None:
            continue
        answer = row[OPTION_EXPORT_ANSWER_COLUMN]

        options = (
            resource_options.get(resource_name) or {}
        ).get('options') or {}
        option_field = options.get(option_name)
        values = values_of(resource_name)
        if answer is not None:
            translated = translate_value(values, source, answer)
            if translated is not None:
                option_fields = option_reservation['fields']
                for translated_field, value in translated.items():
                    if option_fields.get(translated_field) is None:
                        option_fields[translated_field] = value
                continue
        if option_field is None:
            if source not in values:
                problems.options.add(f'{resource_name}: {option_name}')
            elif normalize_export_value(answer):
                problems.values.add(
                    f'{resource_name}: {option_name}: {answer}')
            continue

        if answer is None:
            continue
        if answer in ('Ja', 'Nein'):
            answer = answer.lower()
        if option_reservation['fields'].get(option_field) is None:
            option_reservation['fields'][option_field] = answer
    book.close()

    # Typos in the columns or options of the values would go unnoticed
    for source in {
        source
        for mapping in (shared_values, *resource_values.values())
        for source in mapping
    } - export_headers - option_names:
        problems.sources.add(source)

    return reservations, problems


def map_export_resources(
    reservations: ImportedReservations,
    yaml_dict: dict[str, Any]
) -> tuple[ImportedReservations, list[str]]:
    """ Maps the resource names of the export to the ones in the database.
    Returns the mapped reservations and the export names without mapping.
    """
    resource_options = mapped_resource_options(yaml_dict)
    mapped: ImportedReservations = {}
    unmapped = []
    for resource_name, resource_reservations in reservations.items():
        real_resource_name = (
            resource_options.get(resource_name) or {}
        ).get('name')
        if not real_resource_name:
            unmapped.append(resource_name)
            continue
        mapped.setdefault(real_resource_name, {}).update(
            resource_reservations)
    return mapped, unmapped


hide_import_no_option = click.option(
    '--hide-import-no', is_flag=True, default=False,
    help=f'Leave the ja/nein fields of the import (ids starting with '
         f'"{IMPORT_FIELD_PREFIX}") empty unless they are answered with ja, '
         f'so they are not shown on the ticket. Pass it to '
         f'check-imported-reservations as well if used for the import.')


@cli.command(name='import-reservations', context_settings={'singular': True})
@click.argument('reservation_file', type=click.File('rb'))
@click.argument('option_file', type=click.File('rb'))
@click.argument('mapping_yaml', type=click.File('rb'))
@reservation_import_options
@hide_import_no_option
def import_reservations(
    reservation_file: IO[bytes],
    option_file: IO[bytes],
    mapping_yaml: IO[bytes],
    hide_import_no: bool,
    dry_run: bool,
    test_run: bool,
    success_log: str,
    warning_log: str,
    error_log: str,
    default_email: str,
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Imports reservations from a Excel file (needs to be .xlsx).
    Creates no resources. Reservations are made as internal reservations,
    so they ignore the regular allocations (availability periods).

    Rows with the same shopping cart id (Warenkorb-Nr.) are merged into one
    reservation if all their imported columns match. Rows whose details
    differ become separate reservations, logged as "<id> (2)", "<id> (3)", ...

    Output is printed and additionally written to three log files: the
    successfully imported reservations, warnings (e.g. form errors) and the
    reservations which failed to import.
    """

    def import_reservations(request: OrgRequest, app: OrgApp) -> None:
        run_logged_reservation_import(
            success_log, warning_log, error_log,
            lambda log: run_import(request, app, log)
        )

    def run_import(
        request: OrgRequest,
        app: OrgApp,
        log: ReservationImportLog
    ) -> None:

        yaml_dict = yaml.safe_load(mapping_yaml) or {}
        reservations, problems = parse_reservation_export(
            reservation_file, option_file, yaml_dict, default_email,
            test_run=test_run
        )
        problems.report(log)

        if dry_run:
            print_imported_reservations(reservations)
            return

        mapped, unmapped = map_export_resources(reservations, yaml_dict)
        unmapped_count = 0
        for resource_name in unmapped:
            count = len(reservations[resource_name])
            unmapped_count += count
            log.failure(
                f'Resource {resource_name} not found in the mapping file, '
                f'{count} reservation(s) NOT imported: '
                f'{", ".join(reservations[resource_name])}')

        create_imported_reservations(
            request, app, log, mapped, unmapped_count=unmapped_count,
            hide_import_no=hide_import_no)

    return import_reservations


@cli.command(
    name='import-overnight-reservations',
    context_settings={'singular': True}
)
@click.argument('reservation_file', type=click.File('rb'))
@click.argument('option_file', type=click.File('rb'))
@click.argument('mapping_yaml', type=click.File('rb'))
@click.option('--resource', 'resource_names', multiple=True, required=True,
              help='Name of the resource (as used in its URL) to import the '
                   'reservations of, wildcards like "lagerhaus-*" are '
                   'supported. Can be passed multiple times.')
@reservation_import_options
@hide_import_no_option
def import_overnight_reservations(
    reservation_file: IO[bytes],
    option_file: IO[bytes],
    mapping_yaml: IO[bytes],
    resource_names: tuple[str, ...],
    hide_import_no: bool,
    dry_run: bool,
    test_run: bool,
    success_log: str,
    warning_log: str,
    error_log: str,
    default_email: str,
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Imports the reservations of overnight stays (e.g. a camp house) of
    the given resources from the same files as import-reservations.

    A stay from 15:00 on the first day to 10:00 on the last day becomes a
    whole-day reservation on each day from the first day up to the day
    before the last one, the last day isn't reserved.

    The reservations are made on the regular allocations, so the resource
    needs whole-day availability periods covering all these days. A
    reservation with a day without allocation fails and is rolled back.

    Output is printed and additionally written to three log files: the
    successfully imported reservations, warnings (e.g. form errors) and the
    reservations which failed to import.
    """

    def import_reservations(request: OrgRequest, app: OrgApp) -> None:
        run_logged_reservation_import(
            success_log, warning_log, error_log,
            lambda log: run_import(request, app, log)
        )

    def run_import(
        request: OrgRequest,
        app: OrgApp,
        log: ReservationImportLog
    ) -> None:

        yaml_dict = yaml.safe_load(mapping_yaml) or {}
        reservations, problems = parse_reservation_export(
            reservation_file, option_file, yaml_dict, default_email,
            test_run=test_run
        )
        mapped, _unmapped = map_export_resources(reservations, yaml_dict)

        selected: ImportedReservations = {}
        for pattern in resource_names:
            matches = [name for name in mapped if fnmatch(name, pattern)]
            if not matches:
                abort(f'No reservations for {pattern} found, is it the name '
                      f'of the resource and mapped in the mapping file?')
            for name in matches:
                selected[name] = mapped[name]

        # Only report the missing options and values of the selected
        # resources
        problems.report(log, export_names=[
            export_name for export_name, entry
            in mapped_resource_options(yaml_dict).items()
            if (entry or {}).get('name') in selected
        ])

        for resource_reservations in selected.values():
            for reservation in resource_reservations.values():
                reservation['dates'] = overnight_stay_days(
                    reservation.get('ranges', []))

        if dry_run:
            print_imported_reservations(selected)
            return

        create_imported_reservations(
            request, app, log, selected, internal_layer=False,
            hide_import_no=hide_import_no)

    return import_reservations


@cli.command(
    name='check-imported-reservations',
    context_settings={'singular': True}
)
@click.argument('reservation_file', type=click.File('rb'))
@click.argument('mapping_yaml', type=click.File('rb'))
@click.option('--details', is_flag=True, default=False,
              help='Also compare the e-mail, the reservation status, the '
                   'ticket and the form data.')
@click.option('--option-file', type=click.File('rb'), default=None,
              help='The option export, to also compare the options with '
                   '--details.')
@click.option('--default-email', default='',
              help='The e-mail address the import used for reservations '
                   'without one, compared with --details.')
@click.option('--list-unexpected', is_flag=True, default=False,
              help='List the reservations in the database which are not in '
                   'the export (only their number is shown otherwise).')
@click.option('--report', type=click.Path(dir_okay=False), default=None,
              help='Also write the report to this file.')
@hide_import_no_option
def check_imported_reservations(
    reservation_file: IO[bytes],
    mapping_yaml: IO[bytes],
    details: bool,
    option_file: IO[bytes] | None,
    default_email: str,
    list_unexpected: bool,
    report: str | None,
    hide_import_no: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Checks whether the reservations of an export were imported with
    import-reservations: Each reservation of the export needs to exist in
    the mapped resource at the same times, with all its dates belonging to
    the same reservation (token). Reservations with a skipped state
    (annulliert) must not exist.

    The export is read the same way as by import-reservations, so the keys
    ("<id>", "<id> (2)", ...) match the ones of the import logs.

    Nothing is changed in the database.

    onegov-org --select '/onegov_town6/oberaegeri' check-imported-reservations
        reservations.xlsx mapping.yaml --details --report check.txt
    """

    lines: list[str] = []

    def out(message: str = '', fg: str | None = None) -> None:
        click.secho(message, fg=fg)
        lines.append(message)

    def normalize_value(value: object) -> str:
        if isinstance(value, (list, tuple, set)):
            value = ', '.join(sorted(str(v) for v in value))
        return normalize_export_detail(value)

    def normalize_times(
        start: datetime,
        end: datetime
    ) -> tuple[datetime, datetime]:
        # The import ends the days of multi-day reservations at
        # 23:59:59.999999 (earlier imports at 23:59), libres shows them as
        # the end of the day (00:00 of the next day)
        if end.time() in (time(23, 59), time.max):
            end = datetime.combine(end.date() + timedelta(days=1), time(0, 0))
        return start, end

    def fmt(start: datetime, end: datetime) -> str:
        if start.date() == end.date():
            return f'{start:%d.%m.%Y %H:%M}-{end:%H:%M}'
        return f'{start:%d.%m.%Y %H:%M} - {end:%d.%m.%Y %H:%M}'

    def check(request: OrgRequest, app: OrgApp) -> None:
        from libres.db.models import Reservation
        from onegov.form import FormSubmission
        from onegov.ticket import Ticket

        session = request.session
        yaml_dict = yaml.safe_load(mapping_yaml) or {}
        reservations, _ = parse_reservation_export(
            reservation_file,
            option_file if details else None,
            yaml_dict,
            default_email
        )
        mapped, unmapped = map_export_resources(reservations, yaml_dict)

        resources = ResourceCollection(app.libres_context).query().all()
        by_name = {r.name: r for r in resources}

        # Both the regular and the virtual layer belong to the resource
        owners: dict[UUID, Resource] = {}
        for any_resource in resources:
            owners[any_resource.id] = any_resource
            owners[any_resource.virtual_id] = any_resource

        # by (resource id, start, end), by (resource id, day) and by times
        exact: dict[
            tuple[UUID, datetime, datetime], list[ReservationSlot]] = {}
        by_day: dict[tuple[UUID, date], list[ReservationSlot]] = {}
        by_times: dict[
            tuple[datetime, datetime], list[ReservationSlot]] = {}
        for db_reservation in session.query(Reservation):
            owner = owners.get(db_reservation.resource)
            if owner is None:
                continue
            times = normalize_times(
                db_reservation.display_start(
                    owner.timezone).replace(tzinfo=None),
                db_reservation.display_end(
                    owner.timezone).replace(tzinfo=None),
            )
            slot = (db_reservation, owner, times)
            exact.setdefault((owner.id, *times), []).append(slot)
            by_day.setdefault((owner.id, times[0].date()), []).append(slot)
            by_times.setdefault(times, []).append(slot)

        # The handler ids (reservation tokens) of all reservation tickets
        ticket_ids = {
            handler_id for handler_id, in session.query(
                Ticket.handler_id).filter(Ticket.handler_code == 'RSV')
        }

        def export_counts(
            expected: dict[str, ImportedReservation]
        ) -> Counter[str]:
            """ Rows of the export, reservations (one ticket each) and their
            dates (one entry in the reservations table each) """
            counts: Counter[str] = Counter()
            for reservation in expected.values():
                rows = reservation.get('rows', 0)
                counts['rows'] += rows
                if reservation['state'] in IMPORT_SKIPPED_STATES:
                    counts['skipped'] += 1
                    counts['skipped_rows'] += rows
                else:
                    counts['tickets'] += 1
                    counts['dates'] += len(reservation['dates']) // 2
            return counts

        tickets: dict[str, Ticket] = {}
        submissions: dict[UUID, FormSubmission] = {}
        if details:
            tickets = {
                t.handler_id: t for t in session.query(Ticket).filter(
                    Ticket.handler_code == 'RSV')
            }
            submissions = {
                s.id: s for s in session.query(FormSubmission).filter(
                    FormSubmission.id.in_(
                        session.query(Reservation.token).distinct()))
            }

        totals: Counter[str] = Counter()
        used: set[int] = set()

        # Expected over the whole export, including unchecked resources
        expected_totals: Counter[str] = Counter()
        for resource_reservations in reservations.values():
            expected_totals.update(export_counts(resource_reservations))

        for name in unmapped:
            unchecked = export_counts(reservations[name])
            out(f'Resource {name} not found in the mapping file, its '
                f'{len(reservations[name])} reservation(s) '
                f'({unchecked["rows"]} row(s)) are not checked', fg='red')
            totals['unchecked'] += len(reservations[name])
            totals['unchecked_rows'] += unchecked['rows']

        for resource_name, expected in mapped.items():
            resource = by_name.get(resource_name.lower())
            out()
            if resource is None:
                unchecked = export_counts(expected)
                out(f'Resource {resource_name} not found in the database, '
                    f'its {len(expected)} reservation(s) '
                    f'({unchecked["rows"]} row(s)) are not checked',
                    fg='red')
                totals['unchecked'] += len(expected)
                totals['unchecked_rows'] += unchecked['rows']
                continue

            out(f'{resource.title} ({resource.name})', fg='cyan')
            resource_ok = resource_problems = 0
            # The import replaces values with their matching choices
            choices = (
                form_choices(resource.form_class)
                if details and resource.form_class is not None else {}
            )

            for key, reservation in expected.items():
                dates = reservation['dates']
                pairs = [
                    normalize_times(start, end)
                    for start, end in zip(dates[::2], dates[1::2])
                ]
                email = str(reservation['general'].get('email') or '')
                state = reservation['state']

                def candidates(
                    times: tuple[datetime, datetime],
                    resource_id: UUID = resource.id,
                    email: str = email
                ) -> list[ReservationSlot]:
                    # Prefer reservations with the same e-mail address
                    slots = exact.get((resource_id, *times), [])
                    return [
                        s for s in slots if s[0].email == email
                    ] or slots

                if state in IMPORT_SKIPPED_STATES:
                    existing = [
                        s for times in pairs for s in candidates(times)
                        if s[0].email == email
                    ]
                    if existing:
                        out(f'  {key}: state is {state} but '
                            f'{len(existing)} date(s) exist', fg='yellow')
                        totals['skipped_but_present'] += 1
                    else:
                        totals['skipped'] += 1
                    continue

                problems: list[str] = []
                tokens: Counter[UUID] = Counter()
                for times in pairs:
                    slots = candidates(times)
                    # Keep the dates on the token found so far, if possible
                    slots.sort(key=lambda s: -tokens[s[0].token])
                    if slots:
                        db_reservation = slots[0][0]
                        tokens[db_reservation.token] += 1
                        used.add(db_reservation.id)
                        continue

                    message = f'missing {fmt(*times)}'
                    same_day = by_day.get((resource.id, times[0].date()), [])
                    if same_day:
                        found = ', '.join(
                            f'{fmt(*s[2])} ({s[0].email})'
                            for s in sorted(same_day, key=itemgetter(2)))
                        message += f', that day there is {found}'
                    elsewhere = [
                        s for s in by_times.get(times, [])
                        if s[1].id != resource.id and s[0].email == email
                    ]
                    if elsewhere:
                        names = ', '.join(sorted({
                            s[1].title for s in elsewhere}))
                        message += f', found in {names} instead'
                    problems.append(message)

                if len(tokens) > 1:
                    problems.append(
                        f'dates are split over {len(tokens)} reservations')

                if details and tokens:
                    token = tokens.most_common(1)[0][0]
                    db_reservations = [
                        s[0] for times in pairs
                        for s in exact.get((resource.id, *times), [])
                        if s[0].token == token
                    ]
                    db_emails = {r.email for r in db_reservations}
                    if email and db_emails != {email}:
                        problems.append(
                            f'e-mail is {", ".join(sorted(db_emails))} '
                            f'instead of {email}')
                    statuses = {r.status for r in db_reservations}
                    if statuses != {'approved'}:
                        problems.append(
                            f'status is {", ".join(sorted(statuses))}')

                    ticket = tickets.get(token.hex)
                    if ticket is None:
                        problems.append('no ticket')
                    elif state in IMPORT_OPEN_STATES:
                        if ticket.state == 'closed':
                            problems.append(
                                f'ticket {ticket.number} is closed, '
                                f'state is {state}')
                    elif ticket.state != 'closed':
                        problems.append(
                            f'ticket {ticket.number} is {ticket.state}')

                    submission = submissions.get(token)
                    if submission is None:
                        problems.append('no form submission')
                    else:
                        data = submission.data or {}
                        expected_fields = {
                            field: (
                                [str(v) for v in value]
                                if isinstance(value, list)
                                else value if value is None else str(value)
                            )
                            for field, value in reservation['fields'].items()
                        }
                        resolve_choices(expected_fields, choices)
                        if hide_import_no:
                            hide_import_no_answers(
                                expected_fields,
                                import_yes_no_fields(choices))
                        for field, value in expected_fields.items():
                            # Fields not in the form aren't stored
                            if field not in data:
                                continue
                            if normalize_value(data[field]) != (
                                normalize_value(value)
                            ):
                                problems.append(
                                    f'{field} is {data[field]!r} instead '
                                    f'of {value!r}')

                if problems:
                    resource_problems += 1
                    first, last = pairs[0], pairs[-1]
                    out(f'  {key} ({fmt(first[0], last[1])}, '
                        f'{len(pairs)} date(s)):', fg='red')
                    for problem in problems:
                        out(f'    - {problem}')
                else:
                    resource_ok += 1

            # All reservations of this resource in the database and those
            # which are not in the export
            db_slots = [
                slot
                for (owner_id, _start, _end), slots in exact.items()
                if owner_id == resource.id
                for slot in slots
            ]
            db_tokens = {slot[0].token for slot in db_slots}
            db_tickets = sum(1 for t in db_tokens if t.hex in ticket_ids)
            unexpected: dict[UUID, list[ReservationSlot]] = {}
            for slot in db_slots:
                if slot[0].id not in used:
                    unexpected.setdefault(slot[0].token, []).append(slot)

            counts = export_counts(expected)
            matches = (
                db_tickets == counts['tickets']
                and len(db_slots) == counts['dates']
            )
            out(f'  Export:   {counts["rows"]} row(s) -> '
                f'{counts["tickets"]} ticket(s) and {counts["dates"]} '
                f'reservation date(s) expected ({counts["skipped"]} '
                f'annulliert)')
            out(f'  Database: {db_tickets} ticket(s) and {len(db_slots)} '
                f'reservation date(s) ({len(db_tokens)} reservation(s))',
                fg='green' if matches else 'yellow')
            out(f'  {resource_ok} ok, {resource_problems} with problems, '
                f'{len(unexpected)} not in the export',
                fg='green' if not resource_problems else 'yellow')

            totals['rows'] += counts['rows']
            totals['db_tickets'] += db_tickets
            totals['db_dates'] += len(db_slots)
            totals['db_tokens'] += len(db_tokens)
            if list_unexpected:
                for token, slots in sorted(
                    unexpected.items(), key=lambda i: min(s[2] for s in i[1])
                ):
                    first_slot = min(slots, key=itemgetter(2))
                    out(f'    not in export: {fmt(*first_slot[2])} '
                        f'({len(slots)} date(s), {first_slot[0].email})')

            totals['ok'] += resource_ok
            totals['problems'] += resource_problems
            totals['unexpected'] += len(unexpected)

        out()
        out('Export', fg='cyan')
        out(f'  {expected_totals["rows"]} row(s) read, {totals["rows"]} '
            f'checked, {totals["unchecked_rows"]} not checked')
        out(f'  {expected_totals["tickets"] + expected_totals["skipped"]} '
            f'reservation(s) after grouping the rows, '
            f'{expected_totals["skipped"]} of them annulliert '
            f'({expected_totals["skipped_rows"]} row(s))')
        out(f'  Expected in the database: {expected_totals["tickets"]} '
            f'ticket(s) and {expected_totals["dates"]} reservation date(s)')
        out('Database (checked resources)', fg='cyan')
        out(f'  {totals["db_tickets"]} ticket(s) and {totals["db_dates"]} '
            f'reservation date(s) ({totals["db_tokens"]} reservation(s))',
            fg='green' if (
                totals['db_tickets'] == expected_totals['tickets']
                and totals['db_dates'] == expected_totals['dates']
            ) else 'yellow')
        out('Result', fg='cyan')
        out(f'  {totals["ok"]} reservation(s) ok, '
            f'{totals["problems"]} with problems, '
            f'{totals["unchecked"]} not checked',
            fg='green' if not totals['problems'] else 'red')
        out(f'  {totals["skipped"]} skipped as annulliert, '
            f'{totals["skipped_but_present"]} annulliert but present')
        out(f'  {totals["unexpected"]} reservation(s) in the database which '
            f'are not in the export')

        transaction.abort()

        if report:
            Path(report).write_text('\n'.join(lines) + '\n', encoding='utf-8')
            click.secho(f'Report written to {Path(report).resolve()}',
                        fg='cyan')

    return check


@cli.command(
    name='import-reservations-for-resource',
    context_settings={'singular': True}
)
@click.argument('reservation_file', type=click.File('rb'))
@click.option('--resource', 'resource_name', required=True,
              help='Name of the resource (as used in its URL) all '
                   'reservations of the file are imported to.')
@click.option('--sheet-name', default=None,
              help='Name of the sheet in the Excel file to import. ')
@click.option('--field', 'field_name', required=True,
              help='Id of the form field the value of the field column '
                   'is stored in, e.g. "anlass_bezeichnung".')
@click.option('--email-field', default='kontaktangaben_e_mail',
              show_default=True,
              help='Id of the form field the e-mail address is stored in.')
@click.option('--blocker', 'blocker_values', multiple=True,
              help='Import rows having this value in the blocker column as '
                   'blockers instead of reservations. Can be passed '
                   'multiple times.')
@reservation_import_options
def import_reservations_for_resource(
    reservation_file: IO[bytes],
    resource_name: str,
    field_name: str,
    email_field: str,
    blocker_values: tuple[str, ...],
    sheet_name: str | None,
    dry_run: bool,
    test_run: bool,
    success_log: str,
    warning_log: str,
    error_log: str,
    default_email: str,
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Imports reservations for a single resource from a Excel file (needs
    to be .xlsx). Every row is one reservation, or one blocker if the
    blocker column contains one of the values passed with --blocker. The
    value of the field column is used as the reason of the blocker.

    Creates no resources. Reservations and blockers are made on the internal
    (virtual) layer, so they ignore the regular allocations (availability
    periods).

    Output is printed and additionally written to three log files: the
    successfully imported reservations, warnings (e.g. form errors) and the
    reservations which failed to import.
    """

    # TODO: Adjust to the layout of the export (zero-based column indexes)
    first_row = 2
    start_column = 0
    end_column = 1
    field_column = 2
    email_column = 5
    blocker_column = 3

    # Rows having one of these values in the blocker column are imported as
    # blockers (in addition to the ones passed with --blocker)
    default_blocker_values: set[str] = set()

    all_blocker_values = default_blocker_values | {
        v.strip() for v in blocker_values}
    width = max(
        start_column, end_column, field_column, email_column, blocker_column
    ) + 1

    def import_reservations(request: OrgRequest, app: OrgApp) -> None:
        run_logged_reservation_import(
            success_log, warning_log, error_log,
            lambda log: run_import(request, app, log)
        )

    def run_import(
        request: OrgRequest,
        app: OrgApp,
        log: ReservationImportLog
    ) -> None:

        resource_reservations: dict[str, ImportedReservation] = {}
        blockers: dict[str, ImportedBlocker] = {}
        book = load_workbook(reservation_file, read_only=True)
        sheet = book[sheet_name] if sheet_name else book.worksheets[0]
        rows: Iterator[tuple[Any, ...]] = sheet.iter_rows(
            min_row=first_row, values_only=True)
        for row_number, row in enumerate(rows, start=first_row):
            if not row or all(value is None for value in row):
                continue
            if len(row) < width:
                row = (*row, *(None,) * (width - len(row)))

            id = f'Row {row_number}'
            start, end = row[start_column], row[end_column]
            if not (
                isinstance(start, datetime) and isinstance(end, datetime)
            ):
                log.failure(f'{id}: Reservation NOT imported, invalid dates '
                          f'{start!r} - {end!r}')
                continue

            cell = row[blocker_column]
            blocker_value = '' if cell is None else str(cell).strip()
            if blocker_value in all_blocker_values:
                if (
                    not test_run
                    or len(blockers) < RESERVATION_TEST_RUN_LIMIT
                ):
                    reason = row[field_column]
                    blockers[id] = {
                        'reason': None if reason is None else str(reason),
                        'dates': split_reservation_into_days(start, end),
                    }
                continue

            if (
                test_run
                and len(resource_reservations) >= RESERVATION_TEST_RUN_LIMIT
            ):
                continue

            email = row[email_column]
            if email is None:
                email = default_email
            fields: dict[str, Any] = {email_field: email}
            if row[field_column] is not None:
                fields[field_name] = row[field_column]

            resource_reservations[id] = {
                'state': '',
                'general': {'email': email},
                'fields': fields,
                'dates': split_reservation_into_days(start, end),
            }
        book.close()

        reservations = {resource_name: resource_reservations}
        if dry_run:
            print_imported_reservations(reservations)
            blockers_show = json.dumps(blockers, indent=4, default=str)
            click.secho(f'Blockers: {blockers_show}', fg='green')
            return

        create_imported_reservations(request, app, log, reservations)
        create_imported_blockers(request, app, log, resource_name, blockers)

    return import_reservations


def delete_reservation_tickets(
    request: OrgRequest,
    tokens: Collection[UUID]
) -> int:
    """ Deletes the tickets of the reservations with the given tokens,
    together with their form submissions, ticket messages and invoices.
    Returns the number of deleted tickets. """

    from onegov.org.views.ticket import delete_tickets_and_related_data
    from onegov.ticket import Ticket

    if not tokens:
        return 0

    request.session.flush()
    tickets = request.session.query(Ticket).filter(
        Ticket.handler_code == 'RSV',
        Ticket.handler_id.in_([t.hex for t in tokens])
    )
    not_deletable, deleted = delete_tickets_and_related_data(
        request, tickets)
    for ticket in not_deletable:
        click.secho(f'Ticket {ticket.number} could not be deleted (its '
                    f'data was redacted)', fg='yellow')
    return len(deleted)


def reservation_payment_links() -> Any:
    """ The association table linking reservations to their payment. """
    from onegov.reservation import Reservation as CustomReservation
    from sqlalchemy import inspect as inspect_model

    table = inspect_model(CustomReservation).relationships['payment'].secondary
    assert table is not None
    return table


def unlink_reservation_payments(
    session: Session,
    reservation_ids: Collection[int]
) -> set[UUID]:
    """ Removes the links between the given reservations and their payments
    and returns the ids of these payments.

    The links are removed directly in the association table, as libres
    loads reservations not created by onegov as its own reservation model,
    which doesn't know about the payments. Deleting such a reservation
    would fail because of the remaining link.
    """
    from sqlalchemy import delete, select

    if not reservation_ids:
        return set()

    links = reservation_payment_links()
    reservation_column = links.c.reservations_id
    payment_ids = set(session.execute(
        select(links.c.payment_id).where(
            reservation_column.in_(reservation_ids))
    ).scalars())
    if payment_ids:
        session.execute(
            delete(links).where(reservation_column.in_(reservation_ids)))
    return payment_ids


def count_linked_reservation_payments(
    session: Session,
    reservation_ids: Collection[int]
) -> int:
    """ Returns the number of payments linked to the given reservations. """
    from sqlalchemy import select

    if not reservation_ids:
        return 0

    links = reservation_payment_links()
    return session.execute(
        select(func.count(links.c.payment_id.distinct())).where(
            links.c.reservations_id.in_(reservation_ids))
    ).scalar_one()


def delete_unlinked_payments(
    session: Session,
    payment_ids: Collection[UUID]
) -> tuple[int, int]:
    """ Deletes the given payments if nothing links to them anymore (e.g.
    an invoice item or another reservation). Returns the number of deleted
    and kept payments.

    Only the payment records are deleted, nothing is refunded with the
    payment provider.
    """
    from onegov.pay import Payment

    if not payment_ids:
        return 0, 0

    session.flush()
    deleted = kept = 0
    for payment in session.query(Payment).filter(
        Payment.id.in_(payment_ids)
    ):
        if payment.links.first() is None:
            session.delete(payment)
            deleted += 1
        else:
            kept += 1
    session.flush()
    return deleted, kept


@cli.command(name='delete-reservations', context_settings={'singular': True})
@click.option('--resource', 'resource_names', multiple=True,
              help='Name of the resource (as used in its URL) to delete the '
                   'reservations of, wildcards like "lagerhaus-*" are '
                   'supported. Can be passed multiple times. Defaults to all '
                   'resources.')
@click.option('--include-blockers', is_flag=True, default=False,
              help='Also delete the blockers of the resources.')
@click.option('--without-ticket', is_flag=True, default=False,
              help='Only delete reservations without a ticket, e.g. the '
                   'leftovers of a failed import. Note that this includes '
                   "reservations which are currently in a visitor's cart.")
@click.option('--include-payments', is_flag=True, default=False,
              help='Also delete the payments of the reservations. Payments '
                   'still linked to something else (e.g. an invoice item '
                   'of a ticket which is kept) are only unlinked. Nothing '
                   'is refunded with the payment provider.')
@click.option('--dry-run', is_flag=True, default=False,
              help='Show what would be deleted without saving.')
def delete_reservations(
    resource_names: tuple[str, ...],
    include_blockers: bool,
    without_ticket: bool,
    include_payments: bool,
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Deletes the reservations of the given resources (or of all resources)
    on both the regular and the internal (virtual) layer, together with
    their tickets, form submissions, ticket messages and invoices.

    Allocations are kept. Meant to clean up a local or test instance, e.g.
    before repeating a reservation import.

    With --without-ticket only reservations without a ticket are deleted
    (and listed), e.g. the leftovers of a failed import.

    Reservations with a payment can only be deleted with --include-payments,
    which deletes their payments as well (only in the database, nothing is
    refunded with the payment provider).

    onegov-org --select '/onegov_town6/oberaegeri' delete-reservations
        --dry-run
    """

    def delete(request: OrgRequest, app: OrgApp) -> None:
        from onegov.ticket import Ticket

        ticketed: set[str] = set()
        if without_ticket:
            ticketed = {
                handler_id for handler_id, in request.session.query(
                    Ticket.handler_id).filter(Ticket.handler_code == 'RSV')
            }

        selected = select_resources(app, resource_names or ('*',))

        total_reservations = total_blockers = total_tickets = 0
        total_payments = total_kept_payments = 0
        for resource in selected:
            tokens = set()
            payment_ids: set[UUID] = set()
            reservation_count = blocker_count = 0
            for scheduler in (
                resource.get_scheduler(app.libres_context),
                resource.get_scheduler(app.libres_context, virtual=True),
            ):
                reservations = scheduler.managed_reservations().all()
                if without_ticket:
                    reservations = [
                        r for r in reservations
                        if r.token.hex not in ticketed
                    ]
                reservation_count += len(reservations)
                resource_tokens = {r.token for r in reservations}

                if without_ticket:
                    for token in sorted(resource_tokens, key=str):
                        dates = sorted(
                            (r for r in reservations if r.token == token),
                            key=attrgetter('start'))
                        first = dates[0].display_start(resource.timezone)
                        last = dates[-1].display_end(resource.timezone)
                        click.echo(
                            f'{resource.title}: {first:%d.%m.%Y %H:%M} - '
                            f'{last:%d.%m.%Y %H:%M}, {len(dates)} date(s), '
                            f'{dates[0].email}, {dates[0].status} '
                            f'(token {token})')

                reservation_ids = [r.id for r in reservations]
                if include_payments:
                    payment_ids |= unlink_reservation_payments(
                        request.session, reservation_ids)
                elif linked := count_linked_reservation_payments(
                    request.session, reservation_ids
                ):
                    abort(f'{resource.title}: {linked} payment(s) are linked '
                          f'to the reservations, pass --include-payments to '
                          f'delete them as well')

                for token in resource_tokens:
                    scheduler.remove_reservation(token)
                tokens |= resource_tokens

                if include_blockers:
                    blockers = scheduler.managed_blockers().all()
                    blocker_count += len(blockers)
                    for token in {b.token for b in blockers}:
                        scheduler.remove_blocker(token)

            ticket_count = delete_reservation_tickets(request, tokens)

            # After the tickets, as their invoice items may link to the
            # payments as well
            payment_count, kept_payments = delete_unlinked_payments(
                request.session, payment_ids)

            if reservation_count or blocker_count or ticket_count:
                message = (f'{resource.title}: {reservation_count} '
                           f'reservation(s), {ticket_count} ticket(s)')
                if include_blockers:
                    message += f', {blocker_count} blocker(s)'
                if include_payments:
                    message += f', {payment_count} payment(s)'
                    if kept_payments:
                        message += (f' ({kept_payments} kept as they are '
                                    f'still linked to something else)')
                click.echo(message)

            total_reservations += reservation_count
            total_blockers += blocker_count
            total_tickets += ticket_count
            total_payments += payment_count
            total_kept_payments += kept_payments

        message = (f'Deleted {total_reservations} reservation(s) and '
                   f'{total_tickets} ticket(s)')
        if include_blockers:
            message += f' and {total_blockers} blocker(s)'
        if include_payments:
            message += f' and {total_payments} payment(s)'
            if total_kept_payments:
                message += (f' ({total_kept_payments} unlinked but kept as '
                            f'they are still linked to something else)')
        click.secho(message, fg='green')

        if dry_run:
            transaction.abort()
            click.echo('Dry run complete. No changes saved.')

    return delete


@cli.command(name='delete-allocations', context_settings={'singular': True})
@click.option('--resource', 'resource_names', multiple=True, required=True,
              help='Name of the resource (as used in its URL) to delete the '
                   'allocations of, wildcards like "lagerhaus-*" are '
                   'supported. Can be passed multiple times.')
@click.option('--include-virtual', is_flag=True, default=False,
              help='Also delete the allocations of the internal (virtual) '
                   'layer, which imported reservations use.')
@click.option('--dry-run', is_flag=True, default=False,
              help='Show what would be deleted without saving.')
def delete_allocations(
    resource_names: tuple[str, ...],
    include_virtual: bool,
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Deletes the allocations of the given resources, keeping all
    reservations: Allocations with reservations can't be deleted without
    their reservations, so they are kept and listed.

    The availability periods (rules) of the resource are kept, editing or
    extending them creates their allocations again.

    onegov-org --select '/onegov_town6/oberaegeri' delete-allocations
        --resource lagerhaus-lager --dry-run
    """
    from libres.db.models import Allocation
    from libres.modules.errors import AffectedReservationError

    def delete(request: OrgRequest, app: OrgApp) -> None:
        selected = select_resources(app, resource_names)

        total_deleted = total_kept = 0
        for resource in selected:
            schedulers = [('regular', resource.get_scheduler(
                app.libres_context))]
            if include_virtual:
                schedulers.append(('internal', resource.get_scheduler(
                    app.libres_context, virtual=True)))

            for layer, scheduler in schedulers:
                # Mirrors (quota > 1) are deleted with their master
                masters = scheduler.managed_allocations().filter(
                    Allocation.resource == scheduler.resource
                ).order_by(Allocation._start).all()

                deleted = 0
                kept: list[Allocation] = []
                for allocation in masters:
                    try:
                        scheduler.remove_allocation(allocation.id)
                        deleted += 1
                    except AffectedReservationError:
                        kept.append(allocation)

                click.echo(f'{resource.title} ({layer}): {deleted} '
                           f'allocation(s) deleted, {len(kept)} kept because '
                           f'of their reservations')
                for allocation in kept:
                    start = allocation.display_start()
                    end = allocation.display_end()
                    click.echo(f'  kept {start:%d.%m.%Y %H:%M} - '
                               f'{end:%d.%m.%Y %H:%M}')
                total_deleted += deleted
                total_kept += len(kept)

        click.secho(f'{total_deleted} allocation(s) deleted, {total_kept} '
                    f'kept because of their reservations', fg='green')

        if dry_run:
            transaction.abort()
            click.echo('Dry run complete. No changes saved.')

    return delete


@cli.command(name='make-rules-whole-day', context_settings={'singular': True})
@click.option('--resource', 'resource_names', multiple=True, required=True,
              help='Name of the resource (as used in its URL) to change the '
                   'availability periods of, wildcards like "lagerhaus-*" '
                   'are supported. Can be passed multiple times.')
@click.option('--dry-run', is_flag=True, default=False,
              help='Show what would be changed without saving.')
def make_rules_whole_day(
    resource_names: tuple[str, ...],
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Changes the availability periods (rules) of the given resources to
    whole days ("Ganztägig") and recreates their allocations, similar to
    editing them in the UI: The allocations of a period without
    reservations are deleted and created again as whole-day allocations,
    allocations with reservations are kept. Unlike editing in the UI, the
    automatic extensions of a period are created again as well.

    The times of the periods are cleared, so overnight times (e.g. 15:00 -
    10:00) don't lead to overlapping whole-day allocations.

    onegov-org --select '/onegov_town6/oberaegeri' make-rules-whole-day
        --resource 'lagerhaus-*' --dry-run
    """
    from libres.db.models import Allocation, ReservedSlot
    from libres.db.models import Reservation
    from onegov.org.views.allocation import get_allocation_rule_form_class
    from sqlalchemy import JSON

    def change_rules(request: OrgRequest, app: OrgApp) -> None:
        totals: Counter[str] = Counter()
        for resource in select_resources(app, resource_names):
            rules = resource.content.get('rules', [])
            if not rules:
                click.echo(f'{resource.title}: no availability periods')
                continue

            form_class = get_allocation_rule_form_class(resource, request)
            scheduler = resource.scheduler

            # Allocations with reserved slots or reservations are kept
            slots = scheduler.managed_reserved_slots().with_entities(
                ReservedSlot.allocation_id)
            reservations = scheduler.managed_reservations().with_entities(
                Reservation.target)

            new_rules = []
            for rule in rules:
                form = request.get_form(
                    form_class, csrf_support=False, model=resource)
                # With an iteration count, apply would only create the next
                # extension instead of the range of the period itself
                form.rule = {**rule, 'iteration': 0}
                title = f'{resource.title}: {rule["title"]}'

                if 'as_whole_day' not in form:
                    click.echo(f'{title}: no whole-day option, skipped')
                    new_rules.append(rule)
                    continue
                # Periods which are already whole days are created again as
                # well, e.g. after deleting their allocations
                if form['as_whole_day'].data == 'yes':
                    title += ' (already whole days)'

                form['as_whole_day'].data = 'yes'
                form['start_time'].data = None
                form['end_time'].data = None

                candidates = scheduler.managed_allocations().filter(
                    func.json_extract_path_text(
                        func.cast(Allocation.data, JSON), 'rule'
                    ) == rule['id']
                )
                kept = candidates.filter(or_(
                    Allocation.id.in_(slots.scalar_subquery()),
                    Allocation.group.in_(reservations.scalar_subquery())
                )).count()
                deleted = candidates.filter(
                    Allocation.id.notin_(slots.scalar_subquery()),
                    Allocation.group.notin_(reservations.scalar_subquery())
                ).delete('fetch')

                # The range of the period itself
                created = form.apply(resource)

                # The automatic extensions of the period so far, unlike
                # editing it in the UI, which only creates its range again
                iteration = rule.get('iteration') or 0
                if iteration:
                    form.rule = {**form.rule, 'iteration': iteration}
                    created += form.apply(resource)

                # Keep the iteration and last run, so the period continues
                # to be extended as before
                updated_rule = form.rule
                updated_rule['iteration'] = iteration
                updated_rule['last_run'] = rule.get('last_run')
                new_rules.append(updated_rule)

                message = (f'{title}: {deleted} allocation(s) deleted, '
                           f'{created} whole-day allocation(s) created')
                if iteration:
                    message += (f' (including {iteration} automatic '
                                f'extension(s))')
                if kept:
                    message += (f', {kept} kept because of their '
                                f'reservations (overlapping days are '
                                f'skipped)')
                click.echo(message)

                totals['rules'] += 1
                totals['deleted'] += deleted
                totals['created'] += created
                totals['kept'] += kept

            resource.content['rules'] = new_rules

            # Allocations of other (e.g. stopped) periods or created by hand
            # remain and prevent the whole-day allocations on their days
            rule_ids = [rule['id'] for rule in new_rules]
            unlinked = scheduler.managed_allocations().filter(
                Allocation.resource == scheduler.resource,
                or_(
                    func.json_extract_path_text(
                        func.cast(Allocation.data, JSON), 'rule'
                    ).is_(None),
                    func.json_extract_path_text(
                        func.cast(Allocation.data, JSON), 'rule'
                    ).notin_(rule_ids)
                )
            ).count()
            if unlinked:
                click.secho(
                    f'{resource.title}: {unlinked} allocation(s) not '
                    f'belonging to any of its availability periods remain, '
                    f'no whole-day allocations are created on their days '
                    f'(delete-allocations removes them)', fg='yellow')
                totals['unlinked'] += unlinked

        click.secho(f'{totals["rules"]} availability period(s) changed, '
                    f'{totals["deleted"]} allocation(s) deleted, '
                    f'{totals["created"]} created, {totals["kept"]} kept',
                    fg='green')

        if dry_run:
            transaction.abort()
            click.echo('Dry run complete. No changes saved.')

    return change_rules


FREE_ALLOCATION_COLUMNS = (
    ('Ressource', 40),
    ('Datum', 11),
    ('Wochentag', 11),
    ('Beginn', 16),
    ('Ende', 16),
    ('Verfügbarkeitszeitraum', 40),
)
FREE_ALLOCATION_WEEKDAYS = ('Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So')

# Excel allows 1'048'576 rows per sheet, including the header
EXCEL_MAX_DATA_ROWS = 1_048_575


def free_allocation_rows(
    resource: Resource,
    start: date,
    end: date | None
) -> Iterator[tuple[Any, ...]]:
    """ Yields a row for each free time span of the (regular) allocations of
    the given resource between start and end (inclusive).

    A time span is free if it isn't reserved or blocked in the resource
    itself, its internal (virtual) layer or a blocking resource. Pending
    reservations (submitted, but not yet accepted) don't reserve anything
    yet.
    """
    from bisect import bisect_right
    from libres.db.models import Allocation, ReservedSlot

    scheduler = resource.scheduler
    session = scheduler.session
    timezone = resource.timezone
    assert timezone is not None

    range_start = sedate.replace_timezone(
        datetime.combine(start, time()), timezone)
    range_end = sedate.replace_timezone(
        datetime.combine(end + timedelta(days=1), time()), timezone
    ) if end else None

    def in_range(
        query: Query[Any],
        start_column: Any,
        end_column: Any
    ) -> Query[Any]:
        query = query.filter(end_column >= range_start)
        if range_end is not None:
            query = query.filter(start_column < range_end)
        return query

    rule_titles = {
        rule['id']: rule.get('title', '')
        for rule in resource.content.get('rules', [])
    }

    # The taken spots of each slot of the resource (the quota is
    # implemented using mirrors in the same group)
    taken: defaultdict[UUID, Counter[datetime]] = defaultdict(Counter)
    own_slots = in_range(
        session.query(Allocation.group, ReservedSlot.start)
        .join(Allocation, ReservedSlot.allocation_id == Allocation.id)
        .filter(Allocation.mirror_of == scheduler.resource),
        ReservedSlot.start, ReservedSlot.end
    )
    for group, slot_start in own_slots:
        taken[group][slot_start] += 1

    # The internal layer and blocking resources block the whole time span
    # of their reserved slots, merged to non-overlapping spans
    blocked_starts: list[datetime] = []
    blocked_ends: list[datetime] = []
    if scheduler.blocking_resources:
        blocking_slots = in_range(
            session.query(ReservedSlot.start, ReservedSlot.end)
            .join(Allocation, ReservedSlot.allocation_id == Allocation.id)
            .filter(Allocation.mirror_of.in_(scheduler.blocking_resources)),
            ReservedSlot.start, ReservedSlot.end
        ).order_by(ReservedSlot.start)
        for slot_start, slot_end in blocking_slots:
            if blocked_ends and (
                slot_start <= blocked_ends[-1] + timedelta(microseconds=1)
            ):
                blocked_ends[-1] = max(blocked_ends[-1], slot_end)
            else:
                blocked_starts.append(slot_start)
                blocked_ends.append(slot_end)

    def is_blocked(span_start: datetime, span_end: datetime) -> bool:
        index = bisect_right(blocked_starts, span_end) - 1
        return index >= 0 and blocked_ends[index] >= span_start

    def local(value: datetime) -> datetime:
        return sedate.to_timezone(value, timezone).replace(tzinfo=None)

    masters = in_range(
        scheduler.managed_allocations().filter(
            Allocation.resource == scheduler.resource),
        Allocation._start, Allocation._end
    ).order_by(Allocation._start)

    for allocation in masters:
        counts = taken.get(allocation.group, Counter())
        quota = allocation.quota

        # Consecutive free (or taken) slots are merged
        spans: list[list[Any]] = []
        for slot_start, slot_end in allocation.all_slots():
            free = not is_blocked(slot_start, slot_end) and (
                counts.get(slot_start, 0) < quota
            )

            if spans and spans[-1][2] == free and (
                spans[-1][1] + timedelta(microseconds=1) == slot_start
            ):
                spans[-1][1] = slot_end
            else:
                spans.append([slot_start, slot_end, free])

        for span_start, span_end, free in spans:
            if not free:
                continue

            display_start = local(span_start)
            display_end = local(span_end + timedelta(microseconds=1))
            rule = (allocation.data or {}).get('rule')
            yield (
                resource.title,
                display_start.date(),
                FREE_ALLOCATION_WEEKDAYS[display_start.weekday()],
                display_start,
                display_end,
                rule_titles.get(rule, '') if rule else '',
            )


def write_free_allocations_xlsx(
    path: Path,
    rows: Iterable[tuple[Any, ...]]
) -> int:
    """ Writes the rows of :func:`free_allocation_rows` to an Excel file.
    Returns the number of rows written. """
    from xlsxwriter.workbook import Workbook

    workbook = Workbook(str(path), options={'constant_memory': True})
    header = workbook.add_format({'bold': True})
    date_format = workbook.add_format({'num_format': 'dd.mm.yyyy'})
    datetime_format = workbook.add_format({'num_format': 'dd.mm.yyyy hh:mm'})
    formats = {1: date_format, 3: datetime_format, 4: datetime_format}

    worksheet = workbook.add_worksheet('Freie Verfügbarkeiten')
    for column, (title, width) in enumerate(FREE_ALLOCATION_COLUMNS):
        worksheet.set_column(column, column, width, formats.get(column))
        worksheet.write(0, column, title, header)
    worksheet.freeze_panes(1, 0)

    count = 0
    try:
        for count, row in enumerate(rows, start=1):
            if count > EXCEL_MAX_DATA_ROWS:
                raise click.ClickException(
                    f'More than {EXCEL_MAX_DATA_ROWS} free time spans, which '
                    f'is too many for one Excel sheet, use --per-resource or '
                    f'a shorter date range'
                )
            for column, value in enumerate(row):
                if isinstance(value, datetime):
                    worksheet.write_datetime(
                        count, column, value, formats[column])
                elif isinstance(value, date):
                    worksheet.write_datetime(
                        count, column, datetime.combine(value, time()),
                        formats[column])
                elif isinstance(value, str):
                    worksheet.write_string(count, column, value)
                else:
                    worksheet.write(count, column, value)

        worksheet.autofilter(0, 0, count, len(FREE_ALLOCATION_COLUMNS) - 1)
    finally:
        workbook.close()

    return count


@cli.command(name='export-free-allocations',
             context_settings={'singular': True})
@click.option('--output', 'output', required=True,
              type=click.Path(path_type=Path),
              help='The Excel file to write, or the directory to write one '
                   'Excel file per resource into (with --per-resource).')
@click.option('--resource', 'resource_names', multiple=True, default=('*',),
              help='Name of the resource (as used in its URL) to export, '
                   'wildcards like "lagerhaus-*" are supported. Can be '
                   'passed multiple times. Defaults to all resources.')
@click.option('--start', 'start',
              type=click.DateTime(formats=('%d.%m.%Y', '%Y-%m-%d')),
              default=None,
              help='First day to export (e.g. 01.01.2027), defaults to today.')
@click.option('--end', 'end',
              type=click.DateTime(formats=('%d.%m.%Y', '%Y-%m-%d')),
              default=None,
              help='Last day to export (e.g. 31.12.2027), defaults to all '
                   'future allocations.')
@click.option('--per-resource', is_flag=True, default=False,
              help='Write one Excel file per resource, named after the '
                   'resource, into the --output directory.')
def export_free_allocations(
    output: Path,
    resource_names: tuple[str, ...],
    start: datetime | None,
    end: datetime | None,
    per_resource: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Exports the free time spans of the allocations (availabilities) of
    the given resources to Excel, one row per free time span.

    A time span is free if it isn't reserved or blocked, neither in the
    resource itself, its internal layer (e.g. imported reservations) nor a
    blocking resource. Partly reservable allocations are split into their
    free parts. Pending reservations (not yet accepted) don't reserve
    anything.

    onegov-org --select '/onegov_town6/oberaegeri' export-free-allocations
        --output free-allocations.xlsx --resource 'lagerhaus-*'

    onegov-org --select '/onegov_town6/oberaegeri' export-free-allocations
        --output free-allocations --per-resource --end 31.12.2027
    """

    first_day = start.date() if start else date.today()
    last_day = end.date() if end else None
    if last_day and last_day < first_day:
        abort('--end must not be before --start')

    def export(request: OrgRequest, app: OrgApp) -> None:
        selected = select_resources(app, resource_names)

        if per_resource:
            output.mkdir(parents=True, exist_ok=True)
            total = 0
            for resource in selected:
                path = output / f'{resource.name}.xlsx'
                count = write_free_allocations_xlsx(
                    path, free_allocation_rows(resource, first_day, last_day))
                click.echo(f'{resource.title}: {count} free time span(s) '
                           f'written to {path}')
                total += count
        else:
            if output.is_dir():
                abort(f'{output} is a directory, pass a file name or use '
                      f'--per-resource')

            def rows() -> Iterator[tuple[Any, ...]]:
                for resource in selected:
                    count = 0
                    for row in free_allocation_rows(
                        resource, first_day, last_day
                    ):
                        count += 1
                        yield row
                    click.echo(f'{resource.title}: {count} free time '
                               f'span(s)')

            total = write_free_allocations_xlsx(output, rows())
            click.echo(f'Written to {output}')

        period = f'{first_day:%d.%m.%Y} - ' + (
            f'{last_day:%d.%m.%Y}' if last_day else 'end')
        click.secho(f'{total} free time span(s) of {len(selected)} '
                    f'resource(s) exported ({period})', fg='green')

        # Read only
        transaction.abort()

    return export


@cli.command(name='remove-resource-email-field',
             context_settings={'singular': True})
@click.option('--resource', 'resource_names', multiple=True,
              help='Name of the resource (as used in its URL) to change. '
                   'Can be passed multiple times. Defaults to all resources.')
@click.option('--dry-run', is_flag=True, default=False,
              help='Show what would be changed without saving.')
def remove_resource_email_field(
    resource_names: tuple[str, ...],
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Removes the "E-Mail *= ___" field from the form of the given
    resources (or of all resources). The e-mail address is asked for
    separately during a reservation anyway.

    Existing submissions keep their data.

    onegov-org --select '/onegov_town6/oberaegeri'
        remove-resource-email-field --dry-run
    """
    from onegov.form import parse_formcode

    email_line = re.compile(
        r'^[ \t]*E-Mail[ \t]*\*?[ \t]*=[ \t]*___[ \t]*(?:\r?\n|\Z)',
        re.MULTILINE
    )

    def remove_email_field(request: OrgRequest, app: OrgApp) -> None:
        resources = ResourceCollection(app.libres_context)
        if resource_names:
            selected = []
            for name in resource_names:
                resource = resources.by_name(name)
                if resource is None:
                    abort(f'Resource {name} not found')
                selected.append(resource)
        else:
            selected = resources.query().order_by(Resource.title).all()

        updated = 0
        for resource in selected:
            definition = resource.definition or ''
            new_definition, count = email_line.subn('', definition)
            if not count:
                continue

            try:
                parse_formcode(new_definition, enable_edit_checks=True)
            except FormError as e:
                click.secho(f'Invalid formcode for {resource.title} after '
                            f'removing the e-mail field, skipping: {e!r}',
                            fg='red')
                continue

            resource.definition = new_definition
            updated += 1
            click.echo(f'{resource.title}: removed {count} e-mail field(s)')

        click.secho(f'{updated} resource(s) updated', fg='green')

        if dry_run:
            transaction.abort()
            click.echo('Dry run complete. No changes saved.')

    return remove_email_field


@cli.command(context_settings={'default_selector': '*'})
@click.argument('year', type=click.IntRange(1900, date.today().year))
@click.argument('month', type=click.IntRange(1, 12))
@pass_group_context
def mtan_statistics(
    group_context: GroupContext,
    year: int,
    month: int,
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Generate mTAN SMS statistics for the given year and month. """

    if date(year, month, 1) >= date.today().replace(day=1):
        abort('Year and month needs to be fully in the past')

    def mtan_statistics(request: OrgRequest, app: OrgApp) -> None:
        mtan_count: int = request.session.query(
            func.count(TAN.id)
        ).filter(and_(
            func.extract('year', TAN.created) == year,
            func.extract('month', TAN.created) == month,
            TAN.meta['mobile_number'].isnot(None)
        )).scalar()
        if mtan_count:
            org_name = app.org.name if hasattr(app, 'org') else None
            title = f'{org_name} ({app.schema})' if org_name else app.schema
            click.echo(f'{title}: Sent {mtan_count} mTAN SMS')

    return mtan_statistics


@cli.command(context_settings={'default_selector': '*'})
@click.argument('year', type=click.IntRange(1900, date.today().year))
@click.argument('month', type=click.IntRange(1, 12))
@pass_group_context
def signing_service_statistics(
    group_context: GroupContext,
    year: int,
    month: int,
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Generate mTAN SMS statistics for the given year and month. """

    if date(year, month, 1) >= date.today().replace(day=1):
        abort('Year and month needs to be fully in the past')

    def signing_service_statistics(request: OrgRequest, app: OrgApp) -> None:
        signing_request_counts: dict[str, int] = dict(request.session.query(
            SigningRequest.service_name,
            func.count(SigningRequest.id)
        ).filter(and_(
            func.extract('year', SigningRequest.created) == year,
            func.extract('month', SigningRequest.created) == month,
        )).group_by(SigningRequest.service_name))
        if signing_request_counts:
            org_name = app.org.name if hasattr(app, 'org') else None
            title = f'{org_name} ({app.schema})' if org_name else app.schema
            for name, count in signing_request_counts.items():
                click.echo(f'{title}: Signed {count} PDFs via {name}')

    return signing_service_statistics


def ul(inner: str) -> str:
    return f'<ul>{inner}</ul>'


def ol(inner: str) -> str:
    return f'<ol>{inner}</ol>'


def li(inner: str) -> str:
    return f'<li>{inner}</li>'


def p(inner: str) -> str:
    return f'<p>{inner}</p>'


def b(inner: str) -> str:
    return f'<b>{inner}</b>'


def em(inner: str) -> str:
    return f'<em>{inner}</em>'


def br() -> str:
    return '<br/>'


def a(href: str, text: str) -> str:
    return f'<a href="{href}">{text}</a>'


def h(level: int, text: str) -> str:
    return f'<h{level}>{text}</h{level}>'


def img(src: str, alt: str) -> str:
    return f'<img class="lazyload-alt" src="{src}" alt="{alt}">'


@cli.command(name='import-news')
@click.argument('path', type=click.Path(exists=True, resolve_path=True))
@click.option('--start-date', type=click.DateTime(formats=['%Y-%m-%d']),
              default=None)
@click.option('--end-date', type=click.DateTime(formats=['%Y-%m-%d']),
              default=None)
@click.option('--overwrite-content', is_flag=True, default=False)
@click.option('--local', is_flag=True, default=False)
@click.option('--dry-run', is_flag=True, default=False)
def import_news(
    path: str,
    start_date: datetime | None,
    end_date: datetime | None,
    overwrite_content: bool,
    dry_run: bool,
    local: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Imports news from archive of json files

    Example:
    .. code-block:: bash

        onegov-org --select '/foo/bar' import-news /path/to/news
    """

    # Read all json files in the given directory
    def read_json_files(path: str) -> Iterator[tuple[dict[str, Any], str]]:
        for file in Path(path).iterdir():

            if file.suffix == '.json':
                with open(file) as f:
                    yield (json.load(f), file.name)

    def import_news(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        news_parent = session.query(Page).filter(Page.type == 'news').filter(
            Page.parent_id == None).first()
        news_collection = PageCollection(request.session)
        image_collection = ImageFileCollection(request.session)

        if not news_parent:
            click.echo('No news parent found')
            return

        news = read_json_files(path)
        import_counter = 0
        overwrite_counter = 0

        def content_to_markup(element: dict[str, Any],
                              image_counter: int) -> str:
            element_markup = ''
            children_markup = ''
            bold = element.get('bold', False)
            italic = element.get('italic', False)

            if 'children' in element:
                for child in element['children']:
                    children_markup += content_to_markup(
                        child, image_counter) + ' '

            if element['type'] == 'Text':
                text = element.get('text', '')
                if bold:
                    text = b(text)
                if italic:
                    text = em(text)
                element_markup = text

            if element['type'] == 'Break':
                element_markup = br()

            if element['type'] == 'Link':
                element_markup = a(element['url'], element.get('text', ''))

            if element['type'] == 'Paragraph':
                element_markup = p(children_markup)

            elif element['type'] == 'Heading':
                heading = element.get('text', '')
                level = element.get('level', 1)
                if bold:
                    heading = b(heading)
                if italic:
                    heading = em(heading)
                element_markup = h(level, heading)

            if element['type'] == 'ListItem':
                if bold:
                    element_markup = li(b(children_markup))
                else:
                    element_markup = li(children_markup)

            elif element['type'] == 'UnorderedList':
                element_markup = ul(children_markup)

            elif element['type'] == 'OrderedList':
                element_markup = ol(children_markup)

            elif element['type'] == 'EmbeddedImage' and element['content']:
                base64_string = element['content']
                base64_data = base64_string.split(',', 1)[1]
                image_type = base64_string.split(';')[0].split(
                    '/')[1]
                image_bytes = base64.b64decode(base64_data)
                image_bytes_io = BytesIO(image_bytes)

                try:
                    image = image_collection.add(
                        filename=(f'{article_number}-{image_counter}'
                                  f'.{image_type}'),
                        content=image_bytes_io
                    )
                    if note := element['caption']:
                        image.note = note
                    url = request.link(image)
                    if local:
                        url = '/' + '/'.join(url.split('/')[3:])
                    else:
                        url = '/' + '/'.join(url.split('/')[5:])

                    if image_counter == 0:
                        added.content['page_image'] = url  # type:ignore
                        added.meta['page_image'] = url  # type:ignore
                    else:
                        alt = element['alt'] if element[
                            'alt'] else ''
                        element_markup = img(url, alt)
                    image_counter += 1
                except Exception as e:
                    log.error(
                        f'Error importing image {image_counter}'
                        f' for {article_name}: {e}')
                    if e.args[0].type == 'image':
                        image = e.args[0]
                        url = request.link(image)
                        if local:
                            url = '/' + '/'.join(url.split('/')[3:])
                        else:
                            url = '/' + '/'.join(url.split('/')[5:])
                        if image_counter == 0:
                            added.content['page_image'] = url  # type:ignore
                            added.meta['page_image'] = url  # type:ignore
                        else:
                            alt = element['alt'] if element[
                                'alt'] else ''
                            element_markup = img(url, alt)

            return element_markup

        for news_item, article_name in news:
            content = ''
            image_counter = 0
            article_number = article_name.split('.')[0]

            publication_start = datetime.strptime(
                        news_item['metadata']['published'],
                        '%Y-%m-%dT%H:%M:%S')
            # the --start/--end-date filter uses the article's own publication
            # date from its metadata, not the filename, so plain ``<id>.json``
            # files (as the scraper writes them) work too
            article_date = publication_start
            publication_start = publication_start.replace(
                        tzinfo=pytz.UTC)

            if start_date and end_date and not (
                start_date <= article_date <= end_date
                ) or start_date and (
                    article_date < start_date) or end_date and (
                        article_date > end_date):
                continue

            # Check if article already exists based on title and date
            if added := session.query(Page).filter(
                Page.title == news_item['metadata']['title']
            ).filter(Page.publication_start == publication_start).first():
                if overwrite_content:
                    click.echo(f'Overwriting {article_name}')

                    for element in news_item['elements']:
                        content += content_to_markup(element, image_counter)

                    added.content['text'] = Markup(content)  # nosec: B704
                    overwrite_counter += 1
                else:
                    click.secho((f'Skipped {article_name} with '
                                f'title {news_item["metadata"]["title"]}'
                                f' as it already exists'),
                                fg='yellow')
            else:
                click.echo(f'Importing {article_name}')
                import_counter += 1

                if not dry_run:
                    if news_item['metadata'].get('lead', ''):
                        lead = ' '.join([
                            t.get('text', '') for t in news_item[
                                'metadata']['lead']['children']])
                    else:
                        lead = ''

                    added = news_collection.add(
                        parent=news_parent,
                        title=news_item['metadata']['title'],
                        lead=lead,
                        meta={'trait': 'news'},
                        type='news',
                        publication_start=publication_start,
                    )

                    for element in news_item['elements']:
                        content += content_to_markup(element, image_counter)

                    added.content['text'] = Markup(content)  # nosec: B704

        click.echo(f'{import_counter} news items imported')
        click.echo(f'{overwrite_counter} news items overwritten')

    return import_news


def content_to_markup(element: dict[str, Any]) -> str:
    element_markup = ''
    children_markup = ''
    bold = element.get('bold', False)
    italic = element.get('italic', False)

    if 'children' in element:
        for child in element['children']:
            children_markup += content_to_markup(
                child) + ' '

    if element['type'] == 'Text':
        text = element.get('text', '')
        if bold:
            text = b(text)
        if italic:
            text = em(text)
        element_markup = text

    if element['type'] == 'Break':
        element_markup = br()

    if element['type'] == 'Link':
        element_markup = a(element['url'], element.get('text', ''))

    if element['type'] == 'Paragraph':
        element_markup = p(children_markup)

    elif element['type'] == 'Heading':
        heading = element.get('text', '')
        level = element.get('level', 1)
        if bold:
            heading = b(heading)
        if italic:
            heading = em(heading)
        element_markup = h(level, heading)

    return element_markup


def import_ogi_section(
    path: str,
    dry_run: bool,
    section: str,
) -> Callable[[OrgRequest, OrgApp], None]:
    try:
        archive = OGIArchive(Path(path), section)
    except (ValueError, KeyError, OSError) as error:
        raise click.ClickException(str(error)) from error

    def import_section(request: OrgRequest, app: OrgApp) -> None:
        if dry_run:
            click.echo(f'OGI validated (no changes): {section}')
            return
        counts = archive.importer(request.session).run(section)
        click.echo(f'OGI imported: {counts}')

    return import_section


@cli.command(name='import-meetings')
@click.argument('path', type=click.Path(exists=True, resolve_path=True))
@click.option('--dry-run', is_flag=True, default=False)
def import_meetings(
    path: str,
    dry_run: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """Import OGI meetings JSON, updating records by source ID."""
    return import_ogi_section(path, dry_run, 'meetings')


@cli.command(name='import-commissions')
@click.argument('path', type=click.Path(exists=True, resolve_path=True))
@click.option('--dry-run', is_flag=True, default=False)
def import_commissions(
    path: str,
    dry_run: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """Import OGI commissions JSON, updating records by source ID."""
    return import_ogi_section(path, dry_run, 'commissions')


@cli.command(name='import-parliamentary_groups')
@click.argument('path', type=click.Path(exists=True, resolve_path=True))
@click.option('--dry-run', is_flag=True, default=False)
def import_parliamentary_groups(
    path: str,
    dry_run: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """Import OGI parliamentary_groups JSON, updating records by source ID."""
    return import_ogi_section(path, dry_run, 'parliamentary_groups')


@cli.command(name='import-political-business')
@click.argument('path', type=click.Path(exists=True, resolve_path=True))
@click.option('--dry-run', is_flag=True, default=False)
def import_political_business(
    path: str,
    dry_run: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """Import OGI political-business JSON, updating records by source ID."""
    return import_ogi_section(path, dry_run, 'political-business')


@cli.command(name='import-parliamentarians')
@click.argument('path', type=click.Path(exists=True, resolve_path=True))
@click.option('--dry-run', is_flag=True, default=False)
def import_parliamentarians(
    path: str,
    dry_run: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """Import OGI parliamentarians JSON, updating records by source ID."""
    return import_ogi_section(path, dry_run, 'parliamentarians')


@cli.command(name='create-commission-memberships')
def create_commission_memberships() -> Callable[[OrgRequest, OrgApp], None]:
    """Connect imported RIS records; safe to repeat."""

    def connect(request: OrgRequest, app: OrgApp) -> None:
        connect_relationships(request.session)

    return connect


@cli.command(name='create-political-business-participants')
def create_polical_business_participants(
) -> Callable[[OrgRequest, OrgApp], None]:
    """Connect imported RIS records; safe to repeat."""

    def connect(request: OrgRequest, app: OrgApp) -> None:
        connect_relationships(request.session)

    return connect


@cli.command(name='create-parliamentarian-roles')
def create_parliamentarian_roles(
) -> Callable[[OrgRequest, OrgApp], None]:
    """Connect imported RIS records; safe to repeat."""

    def connect(request: OrgRequest, app: OrgApp) -> None:
        connect_relationships(request.session)

    return connect


@cli.command(name='connect-political-business-meeting-items')
def connect_political_business_meeting_items(
) -> Callable[[OrgRequest, OrgApp], None]:
    """Connect imported RIS records; safe to repeat."""

    def connect(request: OrgRequest, app: OrgApp) -> None:
        connect_relationships(request.session)

    return connect


@cli.command(name='ris-shipping-to-private-address')
def ris_shipping_to_private_address(
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Sets the RIS shipping address to the private address

    onegov-org --select /foo/bar ris-shipping-to-private-address

    """

    def set_private_address(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        parliamentarians = RISParliamentarianCollection(session)

        for p in parliamentarians.query():

            if not p.private_address and p.shipping_address:
                p.private_address = p.shipping_address
                p.shipping_address = None
            if not p.private_address_addition and p.shipping_address_addition:
                p.private_address_addition = p.shipping_address_addition
                p.shipping_address_addition = None
            if not p.private_address_zip_code and p.shipping_address_zip_code:
                p.private_address_zip_code = p.shipping_address_zip_code
                p.shipping_address_zip_code = None
            if not p.private_address_city and p.shipping_address_city:
                p.private_address_city = p.shipping_address_city
                p.shipping_address_city = None

        transaction.commit()

    return set_private_address


@cli.command(name='ris-set-end-date-for-inactive-parliamentarians')
def ris_set_end_date_for_inactive_parliamentarians(
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Sets the end date for inactive parliamentarians

    onegov-org --select /foo/bar ris-set-end-date-for-inactive-parliamentarians

    """

    def set_end_date(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        parliamentarians = RISParliamentarianCollection(session)

        for p in parliamentarians.query():
            if p.active:
                continue

            p.roles.append(RISParliamentarianRole(
                end=date(2024, 12, 31),
                parliamentarian_id=p.id,
                role='member'
            ))

        transaction.commit()

    return set_end_date


@cli.command(name='ris-resolve-parliamentarian-doublette')
def ris_resolve_parliamentarian_doublette(
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    ogc-2394
    replace participants reference for business and delete
    parliamentarian (id_1)
    """

    def resolve_doublette(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        parliamentarians = RISParliamentarianCollection(session)
        businesses = PoliticalBusinessCollection(request)
        id = 'c0293891-7694-4da8-b846-844c7d1c7378'
        id_1 = 'dc83ffc4-2683-490f-ae30-1a0ab95fc0cc'
        business_id = '61964b73-f92e-40b4-8157-23c5048ca0d6'
        changed = False

        parliamentarian = (
            parliamentarians.query()
            .filter(RISParliamentarian.id == id).first())

        if not parliamentarian:
            return

        click.echo(f'parliamentarian: {parliamentarian.last_name} '
                   f'{parliamentarian.first_name} {parliamentarian.active}')
        parliamentarian_1 = (
            parliamentarians.query()
            .filter(RISParliamentarian.id == id_1).first())

        if not parliamentarian_1:
            return

        click.echo(f'parliamentarian_1: {parliamentarian_1.last_name} '
                   f'{parliamentarian_1.first_name} '
                   f'{parliamentarian_1.active}')
        business = businesses.query().filter(
            PoliticalBusiness.id == business_id).first()

        if not business:
            click.echo(f'Business with id {business_id} not found')
            return

        if business.participants:
            for participation in business.participants:
                if str(participation.parliamentarian_id) == id_1:
                    click.echo(f'replace {participation.parliamentarian_id} '
                               f'with {parliamentarian.id}')
                    participation.parliamentarian_id = id  # type: ignore[assignment]
                    changed = True

        transaction.commit()

        if changed:
            click.echo(f'delete {id_1}')
            session.delete(parliamentarian_1)
            transaction.commit()

    return resolve_doublette


@cli.command(name='ris-rename-imported-participation-types-to-english')
def ris_rename_imported_participation_types_to_english(
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Renames imported participation types to English

    onegov-org --select /foo/bar
        ris-rename-imported-participation-types-to-english
    """
    map = {
        'Erstunterzeichner/-in': 'First signatory',
        'Mitunterzeichner/-in': 'Co-signatory',
        'Erstunterzeichner/in': 'First signatory',
        'Mitunterzeichner/in': 'Co-signatory',
        'Vorstösser/in': 'First signatory',
        'Vorstösser/-in': 'First signatory',
    }

    def rename_participation_types(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        collection = PoliticalBusinessParticipationCollection(session)

        for participation in collection.query():
            if participation.participant_type in map:
                old_type = participation.participant_type
                participation.participant_type = map[old_type]
                click.echo(
                    f'Renamed {old_type} to {participation.participant_type}')

        transaction.commit()

    return rename_participation_types


@cli.command(name='ris-rebuild-political-business-links-to-meetings')
def ris_rebuild_political_business_links_to_meetings(
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Rebuilds political business links to meetings. """

    def rebuild_political_business_links(
        request: OrgRequest, app: OrgApp
    ) -> None:
        session = request.session
        businesses = PoliticalBusinessCollection(request)
        meetings = MeetingCollection(session)
        meeting_items = MeetingItemCollection(session)
        already_ok_counter = 0
        no_business_link_id_counter = 0
        assigned_counter = 0
        no_business_found_counter = 0
        multiple_meetings_found_counter = 0
        single_meeting_found_counter = 0
        no_meeting_found_counter = 0

        for meeting_item in meeting_items.query():
            if meeting_item.political_business_id:
                already_ok_counter += 1
                continue

            if not meeting_item.political_business_link_id:
                # possible case, especially for new entries (after migration)
                click.secho(
                    f'No political business link found for meeting '
                    f'item {meeting_item.id}', fg='yellow')
                no_business_link_id_counter += 1
                continue

            if meeting_item.political_business_link_id:
                # click.secho(f'Attempt to link political business ..')
                business = (
                    businesses.query()
                    .filter(PoliticalBusiness.meta['self_id'] ==
                            meeting_item.political_business_link_id)
                ).first()
                if business:
                    click.secho(f'Assign political business id to '
                                f'{meeting_item.title}', fg='green')
                    meeting_item.political_business_id = business.id
                    assigned_counter += 1
                else:
                    no_business_found_counter += 1
                    meeting = meetings.query().filter(
                        Meeting.id == meeting_item.meeting_id).first()
                    if meeting:
                        click.secho(
                            f'No political business found for '
                            f'business link id '
                            f'{meeting_item.political_business_link_id} '
                            f'for meeting from {meeting.start_datetime}',
                            fg='red')
                    else:
                        click.secho(
                            f'No political business found for business '
                            f'link id '
                            f'{meeting_item.political_business_link_id}',
                            fg='red')
        transaction.commit()

        for business in businesses.query():
            collected_meetings = []

            for meeting_item in business.meeting_items:
                meeting = meetings.query().get(meeting_item.meeting_id)
                collected_meetings.append(meeting)

            if len(collected_meetings) > 1:
                multiple_meetings_found_counter += 1
                click.secho(f'Multiple meetings found for political business '
                            f'{business.title}', fg='green')
            elif len(collected_meetings) == 0:
                no_meeting_found_counter += 1
                click.secho(f'No meeting found for political business '
                            f'{business.title}', fg='yellow')
            else:
                single_meeting_found_counter += 1
                click.secho(f'Set meeting for political business '
                            f'{business.title}', fg='green')

        # echo counter results
        click.secho('')
        click.secho(f'Meeting items with political business link id '
                    f'{already_ok_counter}', fg='green')
        click.secho(f'Meeting items with no political business link id '
                    f'{no_business_link_id_counter}', fg='red')
        click.secho(f'No business found for {no_business_found_counter} '
                    f'meeting items', fg='yellow')
        click.secho(f'Political business links assigned to meeting items '
                    f'{assigned_counter}', fg='green')
        click.secho(f'Of totally {meeting_items.query().count()} meeting '
                    f'items', fg='green')

        click.secho('')
        click.secho(f'Multiple meetings found for '
                    f'{multiple_meetings_found_counter} political businesses',
                    fg='green')
        click.secho(f'Single meeting found for {single_meeting_found_counter} '
                    f'political businesses', fg='green')
        click.secho(f'No meeting found for {no_meeting_found_counter} '
                    f'political businesses', fg='yellow')
        click.secho(f'Total number of political businesses '
                    f'{businesses.query().count()}', fg='green')

        transaction.commit()

    return rebuild_political_business_links


@cli.command(name='ris-make-imported-files-general-file')
def ris_make_imported_files_general_file(
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    onegov-org --select /onegov_town6/wil ris-make-imported-files-general-file
    """

    def make_general_file(request: OrgRequest, app: OrgApp) -> None:
        session = request.session
        businesses = PoliticalBusinessCollection(request)
        meetings = MeetingCollection(session)

        counter = 0
        for business in businesses.query():
            for file in business.files:
                if file.type == 'generic':
                    file.type = 'general'
                    counter += 1
        click.secho(f'Set {counter} political business files to '
                    f'type "general"', fg='green')
        transaction.commit()

        counter = 0
        for meeting in meetings.query():
            for file in meeting.files:
                if file.type == 'generic':
                    file.type = 'general'
                    counter += 1
        click.secho(f'Set {counter} meeting files to type "general"',
                    fg='green')

    return make_general_file


@cli.command(name='ris-wil-meetings-fix-audio-links')
def ris_wil_meetings_shorten_audio_links(
) -> Callable[[OrgRequest, OrgApp], None]:

    def ris_wil_meetings_fix_audio_links(
        request: OrgRequest,
        app: OrgApp
    ) -> None:

        meetings = MeetingCollection(request.session)
        recapp_counter = 0
        http_counter = 0
        for meeting in meetings.query():
            if not meeting.audio_link:
                continue

            if (meeting.audio_link ==
                    'https://wil.recapp.ch/viewer/default/timeline'):
                meeting.audio_link = 'https://wil.recapp.ch'
                recapp_counter += 1
                continue

            if 'http://wil.recapp.ch' in meeting.audio_link:
                meeting.audio_link = (
                    meeting.audio_link.replace('http', 'https'))
                http_counter += 1
                continue

            if meeting.audio_link == 'https://wil.recapp.ch':
                continue

            if 'http://verbalix.stadtwil.ch' in meeting.audio_link:
                meeting.audio_link = (
                    meeting.audio_link.replace('http', 'https'))
                http_counter += 1
                continue

            if meeting.audio_link == 'https://verbalix.stadtwil.ch/':
                continue

            if 'https://verbalix.stadtwil.ch/' in meeting.audio_link:
                continue

            click.secho(
                f'audio link for meeting {meeting.title} vom '
                f'{meeting.start_datetime}: {meeting.audio_link}', fg='yellow')

        click.secho(f'Fixed recapp audio links for {recapp_counter} '
                    f'meetings', fg='green')
        click.secho(f'Fixed verbalix http audio links for {http_counter} '
                    f'meetings', fg='green')
        transaction.commit()

    return ris_wil_meetings_fix_audio_links


@cli.command(name='fix-custom-event-tags', context_settings={'logging': False})
@click.option('--auto', default=True, is_flag=True,
              help='Automatically map old tags that match new tags '
                   'after translation')
@click.option('--dry-run', default=False, is_flag=True,
              help='Do not write any changes into the database.')
def fix_custom_event_tags(
    auto: bool,
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:

    def fix_event_tags(
        request: OrgRequest,
        app: OrgApp
    ) -> None:

        click.secho(f'org name: {app.org.name}')
        custom_tags = set(app.custom_event_tags or ())
        if not custom_tags:
            click.secho('This org does not have custom tags', fg='green')
            return

        used_tags: set[str] = {
            tag
            for tag, in request.session.query(
                func.skeys(Event._tags)
            ).union_all(
                request.session.query(
                    func.skeys(Occurrence._tags)
                )
            ).distinct()
        }
        old_tags = used_tags - custom_tags
        if not old_tags:
            click.secho('This org does not use any old tags', fg='green')

        fixed_map = {
            str(old_tag): new_tag
            for old_tag in old_tags
            if (new_tag := request.translate(_(old_tag))) in custom_tags
        } if auto else {}
        removed = old_tags - fixed_map.keys()
        if removed:
            formatted = ', '.join(
                click.style(tag, fg='green')
                for tag in sorted(custom_tags)
            )
            click.secho(
                f'This instance uses the following custom tags: {formatted}'
            )
            actions = ', '.join(
                f'{click.style(action[0:1], bold=True, fg='blue')}{action[1:]}'
                for action in ('Replace', 'Keep', 'Delete')
            )

            for tag in sorted(removed):
                choices = sorted(custom_tags)
                formatted = click.style(tag, bold=True, fg='yellow')

                match click.prompt(
                    f'What should we do with {formatted}? ({actions})',
                    type=click.Choice(('R', 'K', 'D'), case_sensitive=False),
                    default='R',
                    show_choices=False
                ):
                    case 'D':
                        continue
                    case 'R':
                        suggestion: str | None = None
                        translated = request.translate(_(tag))
                        for candidate in custom_tags:
                            if translated in candidate or tag in candidate:
                                suggestion = candidate
                                break
                        replacement = click.prompt(
                            f'What do you want to replace {formatted} with?',
                            type=click.Choice(choices, case_sensitive=False),
                            default=suggestion,
                            show_choices=False
                        )
                        fixed_map[tag] = replacement
                        removed.discard(tag)
                    case 'K':
                        translated = request.translate(_(tag))
                        if translated != tag and click.confirm(
                            f'Do you want to translate {formatted} to '
                            f'{click.style(translated, fg='green')}?',
                            default=True
                        ):
                            fixed_map[tag] = translated
                        removed.discard(tag)
                    case _:
                        raise AssertionError('unreachable')

        if not fixed_map and not removed:
            click.secho('No changes necessary', fg='green')
            return

        click.secho('We will replace the following standard tags:')
        for old_tag, new_tag in sorted(fixed_map.items()):
            old = click.style(f'{old_tag: <12}', fg='yellow')
            new = click.style(new_tag, fg='green')
            click.secho(f'  {old} -> {new}')
        if removed:
            click.secho('The following tags will get removed:', fg='red')
            for tag in sorted(removed):
                click.secho(f'  {tag}', fg='red')
        if kept := used_tags - fixed_map.keys() - removed:
            click.secho(
                'The following tags will be kept as they are:',
                fg='green'
            )
            for tag in sorted(kept):
                click.secho(f'  {tag}', fg='green')

        if not dry_run and not click.confirm('Does that look okay?'):
            return

        events = request.session.query(Event)
        occurrences = request.session.query(Occurrence)
        rewritten_count = 0
        deleted_set = set()
        deleted_count = 0
        for collection in [events, occurrences]:
            for item in collection:  # type: ignore[attr-defined]
                new_tags = {}
                tags = item.tags
                for tag in tags:
                    if tag in removed:
                        deleted_set.add(tag)
                        deleted_count += 1
                        continue

                    fixed = fixed_map.get(tag)
                    if fixed is None:
                        fixed = tag
                    else:
                        rewritten_count += 1
                    new_tags[fixed] = ''
                    rewritten_count += 1
                # manually write to _tags, to avoid triggering regenerating
                # the occurrences
                if not dry_run:
                    item._tags = new_tags

        deletions = ', '.join(sorted(deleted_set))
        if dry_run:
            click.secho(
                f'This will rewrite {rewritten_count} tags and '
                f'delete {deleted_count} tags ({deletions}).',
                fg='yellow'
            )
            return
        click.secho(
            f'Successfully rewrote {rewritten_count} tags.',
            fg='green'
        )
        if deleted_count:
            click.secho(
                f'Successfully deleted {deleted_count} tags ({deletions}).',
                fg='yellow'
            )

    return fix_event_tags


@cli.command(name='subscribe-parliamentarians-to-newsletter')
def subscribe_parliamentarians_to_newsletter(
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    onegov-org --select /foo/bar subscribe-parliamentarians-to-newsletter
    """

    def subscribe_parliamentarians(
        request: OrgRequest,
        app: OrgApp
    ) -> None:

        recipients = RecipientCollection(request.session)
        parliamentarians = RISParliamentarianCollection(
            request.session).query().all()
        subscribe_counter = 0

        for p in parliamentarians:
            if not p.email_primary:
                continue

            recipient = recipients.by_address(p.email_primary)
            if not recipient:
                recipients.add(
                    address=p.email_primary,
                    # group='Parlamentarier',
                    confirmed=True
                )
                click.secho(f'Subscribed {p.email_primary}', fg='green')
                subscribe_counter += 1

    return subscribe_parliamentarians


@cli.command(name='wil-rename-imported-meeting-files')
def wil_rename_imported_meeting_files(
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    onegov-org --select /foo/bar wil-rename-imported-meeting-files
    """

    def rename_imported_meeting_files(
        request: OrgRequest,
        app: OrgApp
    ) -> None:
        if request.app.org.name != 'Stadt Wil':
            return

        rename_counter = 0
        meetings = MeetingCollection(request.session)
        for meeting in meetings.query().order_by(Meeting.start_datetime):
            if meeting.start_datetime is None:
                click.secho(f'{meeting.title} has no start date '
                            f'time set. end date time {meeting.end_datetime}',
                            fg='yellow')
                continue

            if meeting.start_datetime > datetime(
                    2025, 7, 1, tzinfo=pytz.utc):
                continue

            for file in meeting.files:
                if '_' in file.name:
                    click.secho(f'{file.name}', fg='red')
                    file.name = file.name.replace('_', ' ')
                    rename_counter += 1

        click.secho(f'Renamed {rename_counter} files', fg='green')

    return rename_imported_meeting_files


RESOURCE_EXPORT_VERSION = 1


@cli.command(name='export-resources', context_settings={'singular': True})
@click.argument('output_file', type=click.File('w', encoding='utf-8'))
@click.option('--resource', 'resource_names', multiple=True,
              help='Only export the resource with this name (url name), '
                   'may be passed multiple times.')
def export_resources(
    output_file: IO[str],
    resource_names: tuple[str, ...]
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Exports resources with their settings, descriptions, forms,
    availability period rules and allocations to a JSON file, to be imported
    with import-resources. Reservations are not exported.

    The JSON is written with the onegov JSON serializer, so dates and
    datetimes inside the resource content (e.g. the rules) survive the
    round trip unchanged.

    Not exported: attached files, photo albums and the links to people,
    since those reference objects that don't exist on the target.

    onegov-org --select '/foo/bar' export-resources resources.json
    """

    def export(request: OrgRequest, app: OrgApp) -> None:
        resources = ResourceCollection(app.libres_context)
        query = resources.ordered_by_type()
        if resource_names:
            query = query.filter(Resource.name.in_(resource_names))
            found = {name for name, in query.with_entities(Resource.name)}
            for name in sorted(set(resource_names) - found):
                click.secho(f'Resource not found: {name}', fg='yellow')

        exported = []
        for resource in query:
            # Only the master allocations of the regular layer. Mirrors
            # and virtual allocations are created by libres on demand.
            allocations = (
                request.session.query(Allocation)
                .filter(Allocation.resource == resource.id)
                .filter(Allocation.mirror_of == resource.id)
                .order_by(Allocation._start)
            )
            exported_allocations = [
                {
                    'type': allocation.type,
                    'group': str(allocation.group),
                    'start': allocation._start,
                    'end': allocation._end,
                    'raster': allocation._raster,
                    'timezone': allocation.timezone,
                    'quota': allocation.quota,
                    'quota_limit': allocation.quota_limit,
                    'partly_available': allocation.partly_available,
                    'approve_manually': allocation.approve_manually,
                    'data': allocation.data,
                }
                for allocation in allocations
            ]
            exported.append({
                'name': resource.name,
                'title': resource.title,
                'type': resource.type,
                'timezone': resource.timezone,
                'group': resource.group,
                'subgroup': resource.subgroup,
                'definition': resource.definition,
                'meta': resource.meta,
                'content': resource.content,
                'blocking_parents': sorted(
                    parent.name for parent in resource.parents
                    if parent.name
                ),
                'allocations': exported_allocations,
            })
            click.echo(
                f'{resource.title} ({resource.name}): '
                f'{len(resource.content.get("rules", ()))} rule(s), '
                f'{len(exported_allocations)} allocation(s)'
            )

        output_file.write(custom_json.dumps(
            {'version': RESOURCE_EXPORT_VERSION, 'resources': exported},
            indent=2
        ))
        click.secho(f'Exported {len(exported)} resource(s)', fg='green')

    return export


@cli.command(name='import-resources', context_settings={'singular': True})
@click.argument('input_file', type=click.File('rb'))
@click.option('--replace', is_flag=True, default=False,
              help='Delete and recreate resources that already exist with '
                   'the same name, including all their allocations, '
                   'reservations, blockers and reservation tickets.')
@click.option('--dry-run', is_flag=True, default=False,
              help='Run the import, but do not save anything.')
def import_resources(
    input_file: IO[bytes],
    replace: bool,
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Imports the resources exported with export-resources, including
    their forms, rules and allocations.

    Resources are matched by name. Existing resources are skipped, unless
    --replace is passed: Then they are deleted completely, with their
    allocations, reservations, blockers and the tickets (including form
    submissions, messages and invoices) of their reservations, and created
    again from the export. New resources get new ids, allocations are linked
    to them and keep their rule references.

    onegov-org --select '/foo/bar' import-resources resources.json --dry-run
    """

    export = custom_json.loads(input_file.read())
    if export.get('version') != RESOURCE_EXPORT_VERSION:
        abort(f'Unsupported export version: {export.get("version")!r}')

    def run_import(request: OrgRequest, app: OrgApp) -> None:
        resources = ResourceCollection(app.libres_context)
        imported: dict[str, Resource] = {}

        for data in export['resources']:
            name = data['name']
            existing = resources.by_name(name)
            if existing is not None:
                if not replace:
                    click.secho(f'Skipping {name}, it already exists',
                                fg='yellow')
                    continue
                # The tickets reference the reservations by their token, so
                # they are deleted first
                tokens = {
                    reservation.token
                    for virtual in (False, True)
                    for reservation in existing.get_scheduler(
                        app.libres_context, virtual=virtual
                    ).managed_reservations()
                }
                ticket_count = delete_reservation_tickets(request, tokens)
                resources.delete(existing, including_reservations=True)
                request.session.flush()
                click.echo(f'Deleted existing {name} with its allocations, '
                           f'{len(tokens)} reservation(s) and {ticket_count} '
                           f'ticket(s)')

            resource = resources.add(
                title=data['title'],
                timezone=data['timezone'],
                type=data['type'],
                name=name,
                meta=data['meta'],
                content=data['content'],
                definition=data['definition'],
                group=data['group'],
                subgroup=data['subgroup'],
            )

            groups: dict[str, UUID] = defaultdict(uuid4)
            for entry in data['allocations']:
                allocation = Allocation()
                allocation.type = entry['type']
                allocation.resource = resource.id
                allocation.mirror_of = resource.id
                allocation.group = groups[entry['group']]
                # The JSON export drops the microseconds, so the end would
                # be 21:59:59 instead of 21:59:59.999999 and reservations up
                # to the end of the allocation would be rejected
                allocation._start = rasterize_start(
                    entry['start'], entry['raster'])
                allocation._end = rasterize_end(
                    entry['end'], entry['raster'])
                allocation._raster = entry['raster']
                allocation.timezone = entry['timezone']
                allocation.quota = entry['quota']
                allocation.quota_limit = entry['quota_limit']
                allocation.partly_available = entry['partly_available']
                allocation.approve_manually = entry['approve_manually']
                allocation.data = entry['data']
                request.session.add(allocation)
            request.session.flush()

            imported[name] = resource
            click.secho(
                f'Imported {resource.title} ({name}): '
                f'{len(resource.content.get("rules", ()))} rule(s), '
                f'{len(data["allocations"])} allocation(s)', fg='green'
            )

        # Link blocking resources once all resources exist
        for data in export['resources']:
            child = imported.get(data['name'])
            if child is None:
                continue
            for parent_name in data.get('blocking_parents', ()):
                parent = resources.by_name(parent_name)
                if parent is None:
                    click.secho(f'{data["name"]}: blocking resource '
                                f'{parent_name} not found', fg='yellow')
                elif parent not in child.parents:
                    child.parents.append(parent)

        click.echo(f'{len(imported)} resource(s) imported')
        if dry_run:
            transaction.abort()
            click.echo('Dry run complete. No changes saved.')

    return run_import


@cli.command(name='list-resources')
def list_resources(
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    Lists all resources of the selected org ordered by type

    onegov-org --select '/foo/bar' list-resources
    """
    first_header = True

    def list_all_resources(request: OrgRequest, app: OrgApp) -> None:
        nonlocal first_header
        resources = ResourceCollection(app.libres_context)

        if first_header:
            first_header = False
        else:
            click.echo('\n----------------------------------------')
        click.secho(f'Resources of {request.app.org.name}', fg='blue')
        type = None
        for res in resources.ordered_by_type():
            if type != res.type:
                click.secho(f'\n{res.type.title()}', fg='blue')
            type = res.type
            click.secho(f'- {res.title}', fg='green')

    return list_all_resources


def resource_field_ids(
    app: OrgApp
) -> tuple[list[tuple[str, str | None, list[str]]], list[str]]:
    """
    Returns the title, name and field ids of all resources with a form,
    together with the field ids shared by at least 50% of them.

    """
    resources = ResourceCollection(app.libres_context)

    entries = []
    counts: dict[str, int] = defaultdict(int)
    for res in resources.query():
        if res.parsed is None or not res.parsed.fields:
            continue

        fields = res.parsed.flattened_fields
        ids = list(dict.fromkeys(field.id for field in fields))
        entries.append((res.title, res.name, ids))
        for id in ids:
            counts[id] += 1

    total = len(entries)
    shared = [id for id, count in counts.items() if count * 2 >= total]
    return entries, shared


@cli.command(name='get-empty-mapping-file')
def get_empty_mapping_file(
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    Prints an empty mapping yaml for import-reservations.

    The form fields shared by at least 50% of the resources with a form are
    listed under shared_fields, all other fields under the options of their
    resource in resource_options. Resources without a form are ignored.

    The column headers and option names cannot be known here and have to
    be filled in by hand. The resource titles are used as resource names,
    which may have to be adjusted to match the names in the export.

    onegov-org --select '/foo/bar' get-empty-mapping-file > mapping.yaml
    """

    def quote(value: str) -> str:
        return "'{}'".format(value.replace("'", "''"))

    def print_empty_mapping_file(request: OrgRequest, app: OrgApp) -> None:
        entries, shared = resource_field_ids(app)
        shared_ids = set(shared)

        if not entries:
            click.secho('No resources with a form found', fg='yellow',
                        err=True)
            return

        click.echo(
            '# Defines which column in the Excel file corresponds to which '
            'field in the form\n'
            '# (the column is given by its header in the reservation '
            'export)\n'
            '#\n'
            '# Example:\n'
            "# 'Column header': Form field name\n"
            '#\n'
            '# If the information for one form field is in multiple columns, '
            'you can list\n'
            '# them separately with the same field name\n'
            '# Example:\n'
            "# 'Telefon Privat': kontaktangaben_telefon\n"
            "# 'Telefon Mobil': kontaktangaben_telefon\n"
            '#\n'
            '# Headers occurring multiple times are numbered from their '
            'second\n'
            "# occurrence on, e.g. 'Objekt-Verwalter (2)'\n"
            '#\n'
            '# The field names need to be the same as in the form\n'
            '# Remove the fields which are not in the Excel file'
        )
        click.echo('shared_fields:')
        for id in shared:
            click.echo(f'  : {id}')

        click.echo(
            '\n'
            '# Fields which are filled in with the given value for every '
            'reservation\n'
            '# Example:\n'
            '# einverstandniserklarung_benutzungsordnung:\n'
            '#   - Ich akzeptiere die Benutzungsordnung\n'
            'prefilled_fields:\n'
            '\n'
            '# Maps values of a column of the reservation export or of an '
            'option of the\n'
            '# option file to form fields and their values, e.g. if one '
            'value fills in\n'
            '# several fields. The values (compared case insensitively) are '
            'mapped for\n'
            '# every resource, the values of a resource (see below) '
            'override them.\n'
            '# Values not listed are imported as they are if their column or '
            'option is\n'
            '# mapped to a field, otherwise they are reported. Map a value '
            'to nothing to\n'
            '# ignore it. Quote values like yes/no/on/off/true/false.\n'
            '#\n'
            '# Values of choice fields (radio buttons, checkboxes) which '
            "aren't a choice\n"
            '# are replaced by the choice which is the same case '
            'insensitively or, if\n'
            '# there is only one, the choice starting with the same word '
            '(reported as a\n'
            '# warning)\n'
            '# Example:\n'
            "# 'Column header or option name':\n"
            "#   'Value in the export':\n"
            '#     form_field_name: Choice\n'
            '#     other_form_field_name: Other choice\n'
            "#   'Ignored value in the export':\n"
            'values:\n'
            '\n'
            '# OPTIONS FILE\n'
            '# Maps the resource names of the export to the resources and '
            'the option\n'
            '# names of the option file to the form fields of the resource\n'
            '#\n'
            '# Columns of the reservation export can additionally be mapped '
            'to form\n'
            '# fields of a single resource under fields (in addition to the '
            'shared_fields),\n'
            '# e.g. if its form uses other field names\n'
            '# Example:\n'
            "# 'Resource name in the export':\n"
            '#   name: resource-name\n'
            '#\n'
            '#   fields:\n'
            "#     'Column header': form_field_name\n"
            '#\n'
            '#   options:\n'
            "#     'Option name in the option file': form_field_name\n"
            '#\n'
            '#   values:\n'
            "#     'Column header or option name':\n"
            "#       'Value in the export':\n"
            '#         form_field_name: Choice'
        )
        click.echo('resource_options:')
        for title, name, ids in entries:
            click.echo(f'  {quote(title)}:')
            click.echo(f'    name: {name or ""}')

            unique = [id for id in ids if id not in shared_ids]
            if unique:
                click.echo('')
                click.echo('    options:')
                for id in unique:
                    click.echo(f'      : {id}')
            click.echo('')

    return print_empty_mapping_file


@cli.command(name='check-formcode')
def check_forms(
) -> Callable[[OrgRequest, OrgApp], None]:
    """Check stored formcode for parseability.

    Scans form definitions, form submissions and directory structures
    stored in the database and attempts to parse their formcode using
    `onegov.form.parse_formcode`. This helps detect changes to the
    parser that would cause existing formcode to fail when loading
    (`enable_edit_checks=False`).

    NOTE: Currently resource form definition is option input on the form.
    However this causes an error when parsing the formcode

    Usage:
        onegov-org --select /onegov_town6/* check-formcode

    """
    from onegov.form import parse_formcode

    def check_formcode(request: OrgRequest, app: OrgApp) -> None:
        data_to_parse: list[tuple[str, str]] = []
        ok_counter = 0
        notok_counter = 0

        definitions = (
            FormDefinitionCollection(request.session)
            .query()
            .with_entities(
                FormDefinition.title,
                FormDefinition.definition
            )
        )
        data_to_parse.extend(
            (x.title, x.definition) for x in definitions.all()
        )

        submissions = (
            FormSubmissionCollection(request.session, None)
            .query()
            .with_entities(
                FormSubmission.title,
                FormSubmission.definition
            )
        )
        data_to_parse.extend((x.title, x.definition) for x in submissions)

        directories = (
            DirectoryCollection(request.session)
            .query()
            .with_entities(
                Directory.title,
                Directory.structure
            )
        )
        data_to_parse.extend((x.title, x.structure) for x in directories.all())

        resources = (
            ResourceCollection(app.libres_context)
            .query()
            .with_entities(Resource.title, Resource.definition)
        )
        data_to_parse.extend(
            (x.title, x.definition) for x in resources.all() if x.definition
        )

        click.echo(f'\nParsing formcode for "{app.org.name}"')
        count = len(data_to_parse)
        for title, formcode in data_to_parse:
            try:
                parse_formcode(formcode, enable_edit_checks=False)
                ok_counter += 1
            except FormError as e:
                notok_counter += 1
                click.secho(
                    f'Failed parsing formcode for {title}: '
                    f'{e.__repr__()}', fg='red'
                )

        click.secho(f'Summary: {ok_counter} of {count} OK, '
                    f'{notok_counter} of {count} NOK',
                    fg='yellow' if notok_counter > 0 else 'green')

    return check_formcode


@cli.command('migrate-agency', context_settings={'singular': True})
@pass_group_context
def migrate_agency(
    group_context: GroupContext
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Migrates the database from an old agency to the new agency like in the
    upgrades.

    """

    def migrate_to_new_agency(request: OrgRequest, app: OrgApp) -> None:
        context: UpgradeContext = Bunch(session=app.session())  # type:ignore
        migrate_theme_options(context)
        org = context.session.query(Organisation).first()

        if org is None:
            return

        org.meta['homepage_structure'] = textwrap.dedent("""\
        <row-wide bgcolor="gray">
            <column span="12">
                <row class="columns">
                    <column span="4">
                        <icon_link
                            icon="fa-user"
                            title="Alle Personen"
                            link="./people"
                            text="Personen"
                        />
                    </column>
                    <column span="4">
                        <icon_link
                            icon="fa-briefcase"
                            link="./organizations"
                            title="Alle Organisationen"
                            text="Organisationen"
                        />
                    </column>
                    <column span="4">
                        <icon_link
                            icon="fa-folder-open"
                            link="./organizations/pdf"
                            title="Staatskalender"
                            text="PDF-Ausdruck inklusive Inhaltsverzeichnis"
                        />
                    </column>
                </row>
            </column>
        </row-wide>
        """)

    return migrate_to_new_agency


@cli.command('import-from-ogi-scraper')
@click.argument('file', type=click.Path(exists=True))
@click.option('--dry-run', is_flag=True, default=False)
def import_directory_from_ogi_scraper(
    file: str,
    dry_run: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    r""" Imports a directory from a self-describing ogi-scraper JSON export.

    The file carries both the directory spec and its entries::

        {
          "directory": {
            "title": "Vereine",
            "structure": "Name *= ___\\n...",       # onegov formcode
            "configuration": { ... },                # DirectoryConfiguration
            "fields": { "<field_id>": "<record_key>", ... }
          },
          "entries": [ { ...record... }, ... ]
        }

    The scraper is the source that knows the target shape, so this command
    needs no per-directory knowledge. The directory is created if missing and
    entries are matched by name and updated in place, so the import is
    idempotent.

    Example:

        onegov-town6 --select /onegov_town6/malters \\
            import-from-ogi-scraper vereinsliste.json

    """

    def _import(request: OrgRequest, app: OrgApp) -> None:
        with open(file, encoding='utf-8') as f:
            payload = json.load(f)

        if not isinstance(payload, dict) or 'directory' not in payload:
            click.secho(
                'Expected a self-describing export with a "directory" spec '
                'and "entries" (this file is not importable as a directory).',
                fg='red')
            return

        spec = payload['directory']
        entries = payload.get('entries', [])
        title = spec['title']
        mapping = spec.get('fields', {})

        session = app.session()
        directories: DirectoryCollection[Any] = DirectoryCollection(
            session, type='extended')

        configuration = DirectoryConfiguration(**spec.get('configuration', {}))
        directory = directories.by_name(normalize_for_url(title))
        if directory is None:
            directory = directories.add(
                title=title,
                structure=spec['structure'],
                configuration=configuration,
            )
            click.secho(f'Created directory {title!r}', fg='green')
        else:
            # keep structure and configuration in sync with the spec
            directory.structure = spec['structure']
            directory.configuration = configuration
            click.secho(f'Using existing directory {title!r}', fg='yellow')

        field_ids = [f.id for f in directory.basic_fields]
        file_field_ids = [f.id for f in directory.file_fields]
        existing = {entry.name: entry for entry in directory.entries}
        # image paths in the export are relative to the json file's directory
        base_dir = os.path.dirname(os.path.abspath(file))

        def file_value(rec: dict[str, Any], fid: str) -> Any:
            """A Bunch(file, filename) for an image field, or {} if none."""
            rel = rec.get(mapping.get(fid, ''), '')
            if not rel:
                return {}
            path = os.path.join(base_dir, rel)
            if not os.path.exists(path):
                click.secho(f'  missing image {rel}', fg='red')
                return {}
            return Bunch(data=object(), file=open(path, 'rb'),
                         filename=os.path.basename(path))

        created = 0
        updated = 0
        skipped = 0
        for rec in entries:
            values: dict[str, Any] = {fid: '' for fid in field_ids}
            for fid, key in mapping.items():
                if fid in values:
                    values[fid] = rec.get(key) or ''
            for fid in file_field_ids:
                values[fid] = file_value(rec, fid)

            entry_title = directory.configuration.extract_title(values)
            if not entry_title:
                skipped += 1
                continue

            entry = existing.get(normalize_for_url(entry_title))
            if entry is None:
                directory.add(values)
                created += 1
            else:
                directory.update(entry, values)
                updated += 1

        if dry_run:
            transaction.abort()
            click.secho(
                f'Dry run: would create {created} and update {updated} '
                f'entry/entries ({skipped} skipped)', fg='yellow')
        else:
            click.secho(
                f'Imported {created} new and updated {updated} entry/entries '
                f'({skipped} skipped)', fg='green')

    return _import


@cli.command(name='import-ris')
@click.argument(
    'path',
    type=click.Path(
        exists=True,
        file_okay=False,
        resolve_path=True,
        path_type=Path,
    ),
)
@click.option('--dry-run', is_flag=True, help='Validate without writes.')
def import_ris(
    path: Path,
    dry_run: bool,
) -> Callable[[OrgRequest, OrgApp], None]:
    """Import a complete OGI RIS download, including local documents.

    Runs the same imports as the individual RIS commands, in dependency
    order, committing each stage and batches of 100 businesses. Repeat
    the command to resume.
    Run org upgrades first. This command performs no HTTP requests.
    """
    try:
        archive = OGIArchive(path)
    except (ValueError, KeyError, OSError) as error:
        raise click.ClickException(str(error)) from error

    def import_archive(request: OrgRequest, app: OrgApp) -> None:
        if dry_run:
            counts = {
                name: len(pages) for name, pages in archive.pages.items()
            }
            click.echo(f'OGI validated (no changes): {counts}')
            return
        totals: dict[str, int] = {}
        for section in SECTIONS:
            batches: list[set[str] | None] = [None]
            if section == 'political-business':
                ids = sorted(archive.pages[section])
                batches = [
                    set(ids[offset : offset + 100])
                    for offset in range(0, len(ids), 100)
                ]
            for batch in batches:
                counts = archive.importer(app.session()).run(section, batch)
                transaction.commit()
                for key, count in counts.items():
                    if key != 'unavailable_documents':
                        totals[key] = totals.get(key, 0) + count
                click.echo(f'OGI {section} imported: {counts}')
        totals['unavailable_documents'] = len(archive.unavailable)
        click.echo(f'OGI RIS imported: {totals}')

    return import_archive


@cli.command(name='recreate-future-kaba-authorizations')
def recreate_future_kaba_authorizations(
) -> Callable[[OrgRequest, OrgApp], None]:
    """
    Recreates future dormakaba authorizations for each resource

    onegov-org --select '/foo/bar' recreate-future-kaba-authorizations
    """
    from onegov.org.views.reservation import format_reservation_date

    first_header = True

    def recreate_kaba_authorizations(
        request: OrgRequest,
        app: OrgApp
    ) -> None:
        nonlocal first_header
        printed_header = False
        resources = ResourceCollection(app.libres_context)
        for resource in resources.ordered_by_type():
            resource.bind_to_libres_context(app.libres_context)
            clients = KabaClient.from_resource(resource, request.app)
            if not clients:
                continue

            components: dict[str, list[str]] = {}
            for site_id, component in resource.kaba_components:  # type: ignore[attr-defined]
                components.setdefault(site_id, []).append(component)

            if not components:
                continue

            # get all future reservations and tickets
            query: Query[tuple[Reservation, Ticket]]
            query = resource.reservations_with_tickets_query(  # type:ignore[attr-defined]
                start=utcnow(),
                exclude_pending=True,
                only_managed=True
            ).with_entities(Reservation, Ticket).options(
                undefer(Reservation.data),
                undefer(Ticket.handler_data)
            )
            created = 0
            failed_revocations = 0
            failed_creations = 0
            key_codes_for_ticket: dict[UUID, str] = {}
            for reservation, ticket in query:
                data = reservation.data
                if data is None:
                    data = reservation.data = {}

                if 'key_code' in ticket.handler_data:
                    code = ticket.handler_data['key_code']
                    key_codes_for_ticket[ticket.id] = code
                elif ticket.id in key_codes_for_ticket:
                    code = key_codes_for_ticket[ticket.id]
                else:
                    tag_meta = data.get('ticket_tag_meta', {})
                    code = tag_meta.get('Kaba Code', KabaClient.random_code())
                    ticket.handler_data['key_code'] = code
                    key_codes_for_ticket[ticket.id] = code

                lead_delta = timedelta(
                    minutes=ticket.handler_data.setdefault(
                        'key_code_lead_time',
                        request.app.org.default_key_code_lead_time
                    )
                )
                lag_delta = timedelta(
                    minutes=ticket.handler_data.setdefault(
                        'key_code_lag_time',
                        request.app.org.default_key_code_lag_time
                    )
                )
                start = reservation.display_start() - lead_delta
                end = reservation.display_end() + lag_delta
                formatted = format_reservation_date(reservation, request)
                name = f'{ticket.number} ({resource.title}, {formatted})'
                kaba = data.get('kaba') or {}
                old_auth_ids = kaba.get('auth_ids', {})
                auth_ids = {}
                for site_id, group in components.items():
                    try:
                        # if there is an old visit, revoke it
                        old_auth_id = old_auth_ids.get(site_id)
                        if old_auth_id and start > utcnow():
                            try:
                                clients[site_id].revoke_pin_access(old_auth_id)
                            except (KeyError, KabaApiError):
                                failed_revocations += 1

                        if start > utcnow():
                            auth_ids[site_id] = clients[
                                site_id
                            ].create_pin_access(
                                code=code,
                                name=name,
                                message='Managed through OneGov Cloud',
                                start=start,
                                end=end,
                                components=group,
                            )
                    except (KeyError, KabaApiError):
                        failed_creations += 1
                    else:
                        created += 1
                        data['kaba'] = {
                            'code': code,
                            'auth_ids': auth_ids,
                        }

            if not printed_header and (created or failed_creations):
                printed_header = True
                if first_header:
                    first_header = False
                else:
                    click.echo('\n----------------------------------------')
                click.secho(
                    f'Recreating visits of {request.app.org.name}',
                    fg='blue'
                )
            if created:
                click.secho(
                    f'Successfully recreated {created} authorizations '
                    f'for {resource.title}.',
                    fg='green'
                )
            if failed_creations:
                click.secho(
                    f'Failed to recreate {failed_creations} authorizations '
                    f'for {resource.title}.',
                    fg='yellow' if created > failed_creations else 'red'
                )
            if failed_revocations:
                click.secho(
                    f'Failed to revoke {failed_revocations} old '
                    f'authorizations for {resource.title}.',
                    fg='yellow'
                )

    return recreate_kaba_authorizations

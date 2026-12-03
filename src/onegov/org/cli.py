""" Provides commands used to initialize org websites. """
import base64
import click
import difflib
import html
import isodate
import json
import os
import pytz
import re
import shutil
import sys
import tempfile
import textwrap
import transaction
import yaml

from collections import defaultdict
from itertools import chain
from datetime import date, datetime, timedelta
from io import BytesIO
from libres.modules.errors import (InvalidEmailAddress, AlreadyReservedError,
                                   TimerangeTooLong)
from lxml import etree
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
from onegov.reservation import Reservation, ResourceCollection
from onegov.ticket import Ticket, TicketCollection
from onegov.org.horw_laws import import_records as import_horw_law_records
from onegov.town6.upgrade import migrate_homepage_structure_for_town6
from onegov.town6.upgrade import migrate_theme_options
from onegov.user.models import TAN
from onegov.user import UserCollection, User
from openpyxl import load_workbook
from operator import add as add_op
from pathlib import Path
from sedate import utcnow
from sqlalchemy import and_, func, or_
from sqlalchemy.dialects.postgresql import array
from sqlalchemy.exc import StatementError
from sqlalchemy.orm import undefer
from uuid import uuid4
from zipfile import BadZipFile, ZipFile


from typing import IO, Any, TypedDict, TYPE_CHECKING
if TYPE_CHECKING:
    from bs4 import Tag
    from collections.abc import Callable, Iterator, Sequence
    from depot.fields.upload import UploadedFile
    from lxml.etree import _Element
    from onegov.core.cli.core import GroupContext
    from onegov.core.csv import DefaultRow
    from onegov.core.upgrade import UpgradeContext
    from onegov.org.app import OrgApp
    from onegov.org.request import OrgRequest
    from sqlalchemy.orm import Query, Session

    from translationstring import TranslationString
    from uuid import UUID
    from onegov.org.models.political_business import (
        PoliticalBusiness
    )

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


_BREAKPOINTS = {
    'small': '',
    'medium': 'md-',
    'large': 'lg-',
    'xlarge': 'xl-',
    'xxlarge': 'xxl-',
}

# Foundation classes which are dropped without replacement
_FOUNDATION_REMOVED_CLASSES = frozenset(('cell', 'columns', 'column'))

# direct Foundation to Bootstrap replacements, gutters use the defined spacers
_FOUNDATION_CLASS_MAP: dict[str, tuple[str, ...]] = {
    'grid-x': ('row',),
    'grid-y': ('d-flex', 'flex-column'),
    'grid-margin-x': ('gx-lg',),
    'grid-padding-x': ('gx-lg',),
    'grid-margin-y': ('gy-lg',),
    'grid-padding-y': ('gy-lg',),
    'align-center': ('justify-content-center',),
    'align-left': ('justify-content-start',),
    'align-right': ('justify-content-end',),
    'align-justify': ('justify-content-between',),
    'align-spaced': ('justify-content-around',),
    'align-top': ('align-items-start',),
    'align-middle': ('align-items-center',),
    'align-bottom': ('align-items-end',),
    'align-stretch': ('align-items-stretch',),
    'auto': ('col',),
    'shrink': ('col-auto',),
    'text-left': ('text-start',),
    'text-right': ('text-end',),
    'float-left': ('float-start',),
    'float-right': ('float-end',),
    'show-for-medium': ('d-none', 'd-md-block'),
    'show-for-large': ('d-none', 'd-lg-block'),
    'hide-for-medium': ('d-md-none',),
    'hide-for-large': ('d-lg-none',),
    'show-for-small-only': ('d-md-none',),
    'hide-for-small-only': ('d-none', 'd-md-block'),
}

_BOOTSTRAP_BREAKPOINT = r'(?:-(?:sm|md|lg|xl|xxl))?'
_BOOTSTRAP_CLASS = re.compile(
    r'row|col|container(?:-fluid)?'
    r'|(?:col|row-cols|offset|order|g|gx|gy|[mp][tbsexy]?|d|float|text'
    rf'|fs|fw){_BOOTSTRAP_BREAKPOINT}-[\w-]+'
    r'|(?:justify-content|align-(?:items|self|content))'
    rf'{_BOOTSTRAP_BREAKPOINT}-\w+'
    r'|flex-[\w-]+|bg-[\w-]+'
)

_INDENT = '    '
_ROW_TAGS = ('row', 'row-wide')
_TITLED_WIDGETS = ('events', 'news', 'homepage-tiles', 'directories')


def _is_bootstrap_class(class_name: str) -> bool:
    return _BOOTSTRAP_CLASS.fullmatch(class_name) is not None


def _merge_classes(*values: str) -> str:
    """ Merges class values, own classes first, Bootstrap classes last. """

    classes: list[str] = []
    for value in values:
        for class_name in value.split():
            if class_name not in classes:
                classes.append(class_name)

    # sorting is stable, so the original order within each group is kept
    classes.sort(key=_is_bootstrap_class)
    return ' '.join(classes)


def _migrate_responsive_class(class_name: str) -> str:
    match = re.fullmatch(
        r'(?P<breakpoint>small|medium|large|xlarge|xxlarge)-'
        r'(?:(?P<kind>up|offset|order)-)?(?P<value>\d+|auto|shrink)',
        class_name
    )
    if match is None:
        return class_name

    prefix = _BREAKPOINTS[match['breakpoint']]
    kind = match['kind']
    value = match['value']

    if kind == 'up':
        return f'row-cols-{prefix}{value}'
    if kind in ('offset', 'order'):
        return f'{kind}-{prefix}{value}'
    if value == 'auto':
        return f'col-{prefix}'.rstrip('-')
    if value == 'shrink':
        return f'col-{prefix}auto'
    return f'col-{prefix}{value}'


def _migrate_foundation_class_value(value: str) -> str:
    """ Replaces Foundation classes in a single class attribute value. """

    foundation_classes = value.split()
    fluid = (
        'grid-container' in foundation_classes
        and 'fluid' in foundation_classes
    )

    classes: list[str] = []
    for class_name in foundation_classes:
        if class_name in _FOUNDATION_REMOVED_CLASSES:
            continue
        if fluid and class_name == 'fluid':
            continue

        replacements: tuple[str, ...]
        if class_name == 'grid-container':
            replacements = ('container-fluid' if fluid else 'container',)
        elif class_name in _FOUNDATION_CLASS_MAP:
            replacements = _FOUNDATION_CLASS_MAP[class_name]
        else:
            replacements = (_migrate_responsive_class(class_name),)

        classes.extend(replacements)

    return _merge_classes(' '.join(classes))


def _migrate_foundation_grid_classes(structure: str) -> str:
    """Replace Foundation grid classes with Bootstrap classes."""

    def migrate_classes(match: re.Match[str]) -> str:
        quote = match.group('quote')
        value = _migrate_foundation_class_value(match.group('value'))
        return f'{match.group("prefix")}{quote}{value}{quote}'

    return re.sub(
        r'(?P<prefix>(?<![\w:-])class\s*=\s*)(?P<quote>["\'])'
        r'(?P<value>[^"\']*)(?P=quote)',
        migrate_classes,
        structure
    )


def _migrate_attributes(root: _Element) -> None:
    """ Strips attribute values and migrates Foundation classes. """

    for element in root.iter():
        if element is root or not isinstance(element.tag, str):
            continue

        for key, value in list(element.attrib.items()):
            # also removes line breaks which ended up in urls
            value = value.strip()
            if key == 'class':
                value = _migrate_foundation_class_value(value)
                if not value:
                    del element.attrib[key]
                    continue
            element.set(key, value)


def _redundant_inner_row(outer: _Element) -> _Element | None:
    """ Returns the inner row if the outer row only wraps it in a single
    full width column.

    """
    if (outer.text or '').strip() or len(outer) != 1:
        return None

    column = outer[0]
    if column.tag != 'column':
        return None
    if set(column.attrib) - {'span'}:
        return None
    if column.get('span', '12') != '12':
        return None
    if (column.text or '').strip() or len(column) != 1:
        return None
    if (column[0].tail or '').strip():
        return None

    inner = column[0]
    return inner if inner.tag in _ROW_TAGS else None


def _collapse_nested_rows(root: _Element) -> list[str]:
    """ Resolves row > column > row nestings into a single row. The
    attributes of the outer row (e.g. bgcolor) are moved to the inner row.

    """
    warnings: list[str] = []
    changed = True

    while changed:
        changed = False
        for outer in root.iter(*_ROW_TAGS):
            inner = _redundant_inner_row(outer)
            if inner is None:
                continue

            for key, value in outer.attrib.items():
                if key == 'class':
                    inner.set('class', _merge_classes(
                        value, inner.get('class', '')
                    ))
                elif key not in inner.attrib:
                    inner.set(key, value)
                elif inner.get(key) != value:
                    warnings.append(
                        f'Kept {key}="{inner.get(key)}" of the inner row, '
                        f'dropped {key}="{value}" of the outer row'
                    )

            parent = outer.getparent()
            assert parent is not None
            inner.tail = outer.tail
            parent.replace(outer, inner)

            # the tree changed, restart the iteration
            changed = True
            break

    return warnings


def _add_column_classes(root: _Element) -> None:
    """ Columns inside a row with row-cols-* need the col class. """

    for row in root.iter(*_ROW_TAGS):
        row_classes = row.get('class', '').split()
        if not any(c.startswith('row-cols-') for c in row_classes):
            continue

        for column in row.iterchildren('column'):
            if column.get('span'):
                continue

            classes = column.get('class', '').split()
            if not any(c == 'col' or c.startswith('col-') for c in classes):
                column.set('class', _merge_classes(*classes, 'col'))


def _move_titles_into_widgets(root: _Element) -> list[str]:
    """ Moves a <title> directly before a widget into its title
    attribute.

    """
    warnings: list[str] = []

    for widget in list(root.iter(*_TITLED_WIDGETS)):
        # narrows the tag type for mypy, iter() only yields these widgets
        if not isinstance(widget.tag, str):
            continue

        previous = widget.getprevious()
        if previous is None or previous.tag != 'title':
            continue
        if (previous.tail or '').strip():
            continue

        title = ' '.join(''.join(previous.itertext()).split())
        if not title:
            continue

        existing = widget.get('title')
        if existing and existing != title:
            warnings.append(
                f'Replaced title="{existing}" of <{widget.tag}> '
                f'with "{title}"'
            )

        widget.set('title', title)
        parent = previous.getparent()
        assert parent is not None
        parent.remove(previous)

    return warnings


def _format_attribute(key: str, value: str) -> str:
    return f'{key}="{html.escape(value)}"'


def _serialize_node(node: _Element, depth: int) -> str:
    indent = _INDENT * depth

    if not isinstance(node.tag, str):
        # comments and processing instructions are kept as they are
        return indent + etree.tostring(
            node, encoding='unicode', with_tail=False
        )

    children = list(node)
    text = (node.text or '').strip()
    mixed = (text and children) or any(
        (child.tail or '').strip() for child in children
    )
    if mixed:
        # mixed content is kept as it is to avoid breaking inline markup
        return indent + etree.tostring(
            node, encoding='unicode', with_tail=False
        )

    attributes = [
        _format_attribute(key, value) for key, value in node.attrib.items()
    ]
    empty = not children and not text

    if len(attributes) > 2:
        # one attribute per line for widgets with many attributes
        opening = '\n'.join((
            f'{indent}<{node.tag}',
            *(f'{indent}{_INDENT}{attribute}' for attribute in attributes)
        ))
        if empty:
            return f'{opening}\n{indent}/>'
    else:
        opening = ' '.join((f'{indent}<{node.tag}', *attributes))
        if empty:
            return f'{opening} />'

    if text:
        return f'{opening}>{html.escape(text, quote=False)}</{node.tag}>'

    inner = '\n'.join(_serialize_node(child, depth + 1) for child in children)
    return f'{opening}>\n{inner}\n{indent}</{node.tag}>'


def _migrate_homepage_structure(structure: str) -> tuple[str, list[str]]:
    """ Migrates a Foundation homepage structure to Bootstrap.

    Returns the new structure and a list of warnings.

    """
    parser = etree.XMLParser(strip_cdata=False)
    root = etree.fromstring(f'<xml>{structure}</xml>', parser)

    if (root.text or '').strip() or any(
        (child.tail or '').strip() for child in root
    ):
        raise ValueError('Found text outside of the widgets')

    _migrate_attributes(root)
    warnings = _collapse_nested_rows(root)
    _add_column_classes(root)
    warnings.extend(_move_titles_into_widgets(root))

    # top level widgets are separated by an empty line
    migrated = '\n\n'.join(_serialize_node(child, 0) for child in root)
    return migrated, warnings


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


@cli.command(name='import-reservations', context_settings={'singular': True})
@click.argument('reservation_file', type=click.File('rb'))
@click.argument('option_file', type=click.File('rb'))
@click.argument('mapping_yaml', type=click.File('rb'))
@click.option('--dry-run', is_flag=True, default=False)
@click.option('--masked', is_flag=True, default=False)
def import_reservations(
    reservation_file: IO[bytes],
    option_file: IO[bytes],
    mapping_yaml: IO[bytes],
    dry_run: bool,
    masked: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    """ Imports reservations from a Excel file (needs to be .xlsx).
    Creates no resources or allocations, so the availabilty periods need to
    be set in the resource settings.
    """

    def import_reservations(request: OrgRequest, app: OrgApp) -> None:

        class Reservation(TypedDict):
            state: str
            general: dict[str, Any]
            fields: dict[str, Any]
            dates: list[Any]

        yaml_file = mapping_yaml.read()
        yaml_dict = yaml.safe_load(yaml_file)
        shared_fields = yaml_dict.get('shared_fields', {})
        resource_options = yaml_dict.get('resource_options', {})

        book = load_workbook(reservation_file)
        sheet = book['Reservationsdaten']

        book_options = load_workbook(option_file)
        sheet_options = book_options['Reservationen']

        reservations: dict[
            str, dict[str, Reservation]] = {}
        count = 0
        last_reservation_id = ''
        for index, row in enumerate(sheet.rows):
            if index <= 3:  # Skip the first 3 rows, they are headers
                continue

            reservation: Reservation = {
                'state': '',
                'general': {},
                'fields': {},
                'dates': []
            }
            row_empty: bool = True
            id = ''
            resource_name = ''

            for i, cell in enumerate(row):
                value = cell.value
                if i == 0:
                    if value is None:
                        continue
                    row_empty = False
                    resource_name = str(value)
                elif i == 3:
                    id = str(value)
                    if last_reservation_id == id:
                        reservation = reservations[resource_name][id]
                elif i == 6 or i == 8:
                    reservation['dates'].append(value)
                elif i == 22:
                    if value is None:
                        value = 'info@seantis.ch'
                    reservation['general']['email'] = value
                    reservation['fields']['email'] = value
                elif i == 37:
                    reservation['state'] = str(value)
                elif i in shared_fields:
                    value = str(value or '')
                    key = shared_fields[i]
                    if reservation['fields'].get(key) is None or '':
                        reservation['fields'][key] = value
                    elif value not in reservation['fields'][key]:
                        if i == 17 or i == 18:
                            reservation['fields'][key] += f' {value}'
                        else:
                            reservation['fields'][key] += f', {value}'

            if not row_empty:
                # Check if the dates spread across multiple days
                start = reservation['dates'][-2]
                end = reservation['dates'][-1]
                if start.day != end.day:
                    days = (end - start).days + 1
                    for day in range(days):
                        reservation['dates'].insert(
                            -1, start + timedelta(days=day)
                        ) if day != 0 else None
                        end_of_day = datetime.combine(
                            start, end.time()
                        )
                        reservation['dates'].insert(
                            -1, end_of_day + timedelta(days=day)
                        ) if day != days - 1 else None
                count += 1
                if resource_name not in reservations:
                    reservations[resource_name] = {}

                if id not in reservations[resource_name] and (
                    id != last_reservation_id
                ):
                    reservations[resource_name][id] = reservation
                last_reservation_id = id or ''

        options_count = 0
        options_not_found = set()
        for index, row in enumerate(sheet_options.rows):
            row_empty = True
            if index <= 3:
                continue
            for i, cell in enumerate(row):
                value = cell.value
                if value is None:
                    continue
                row_empty = False
                options_count += 1
                if i == 0:
                    resource_name = str(value)
                elif i == 2:
                    id = str(value)
                elif resource_name in reservations:
                    if id in reservations[resource_name]:
                        if i == 13:  # Option name
                            key = resource_options[resource_name][
                                'options'].get(value)
                            if key is None:
                                options_not_found.add(
                                    f'{resource_name}: {value}')
                        if i == 14:  # Option answer
                            if key is not None:
                                reservation = reservations[resource_name][id]
                                if reservation['fields'].get(key) is None:
                                    reservation['fields'][key] = value
        for option in options_not_found:
            click.secho(f'Option not found in the mapping file: {option}',
                        fg='yellow')

        if dry_run:
            res_show = json.dumps(reservations, indent=4, default=str)
            click.secho(f'Reservations: {res_show}', fg='green')

        # Create reservations
        if not dry_run:
            resources = ResourceCollection(app.libres_context)
            for resource_name in reservations.keys():

                real_resource_name = resource_options.get(resource_name, '')
                if not real_resource_name:
                    click.echo(
                        f'Resource {resource_name} not found in the mapping '
                        'file'
                    )
                    continue
                real_resource_name = real_resource_name.get('name', '')
                resource = resources.by_name(real_resource_name.lower())

                if not resource:
                    click.echo(
                        f'Resource {resource} not found in the database'
                    )
                    continue

                click.echo(
                    f'Importing reservations for {resource.title}'
                )
                scheduler = resource.scheduler

                for id, reservation in reservations[resource_name].items():
                    if reservation['state'] == 'annulliert':
                        click.secho(
                            f'{id}: Reservation state is deleted, '
                            f'skipping {resource.title}', fg='yellow')
                        continue
                    found_conflict = False
                    session_id = uuid4()
                    for n in range(int(len(reservation['dates'])/2)):
                        email = reservation['general'].get('email')
                        start = reservation['dates'][n*2]
                        end = reservation['dates'][n*2+1]

                        try:
                            token_uuid = scheduler.reserve(
                                email=str(email),
                                dates=(start, end),
                                session_id=session_id,
                                single_token_per_session=True,
                                data={'accepted': True}
                            )
                            token = token_uuid.hex
                        except InvalidEmailAddress:
                            click.secho(f'{id}: {email} is an invalid e-mail '
                                        'address')
                        except AlreadyReservedError:
                            found_conflict = True
                            click.secho(
                                f'{id}: Booking conflict in {resource.title} '
                                f'at {start} - {end}', fg='red')
                        except TimerangeTooLong:
                            click.secho(
                                f'{id}: Timerange too long: {start} - {end}',
                                fg='yellow')
                            rules = resource.content['rules']
                            relevant_rules = []
                            for rule in rules:
                                rule = rule['options']
                                if rule['start'] <= start.date(
                                ) and rule['end'] >= end.date(
                                ) and start.weekday(
                                ) not in rule['except_for'] and start.time(
                                ) <= rule['start_time'] and end.time(
                                ) >= rule['end_time']:
                                    relevant_rules.append(rule)
                            for i, rule in enumerate(relevant_rules):
                                start = datetime.combine(
                                    start.date(), rule['start_time'])
                                end = datetime.combine(
                                    end.date(), rule['end_time'])
                                click.secho(
                                    f'{id}: Trying to reserve {resource.title}'
                                    f' at {start} - {end} with rule {i+1}',
                                    fg='cyan')
                                try:
                                    token_uuid = scheduler.reserve(
                                        email=str(email),
                                        dates=(start, end),
                                        session_id=session_id,
                                        single_token_per_session=True,
                                        data={'accepted': True}
                                    )
                                    token = token_uuid.hex
                                except Exception as e:
                                    click.secho(
                                        f'{id}: Error reserving '
                                        f'{resource.title} at {start} - {end} '
                                        f'- {e}', fg='red')
                                    found_conflict = True
                            if not relevant_rules:
                                click.secho(
                                    f'{id}: No rules found for '
                                    f'{resource.title} at {start}', fg='red')
                        except Exception as e:
                            click.secho(
                                f'{id}: Error {e} reserving {resource.title} '
                                f'at {start} - {end} outside of availability'
                                'period', fg='red')
                            continue

                    if found_conflict:
                        continue

                    assert resource.form_class is not None
                    forms = FormCollection(app.session())

                    form_data = {}
                    for key, value in reservation['fields'].items():
                        form_data[key] = str(value)

                    form = resource.form_class(data=form_data)

                    if not form.validate():
                        form_data_show = json.dumps(
                            form_data, indent=4, default=str)
                        click.secho(f'{id}: {form_data_show} failed the form '
                            f'check with {form.errors}', fg='red')
                        continue

                    submission = forms.submissions.add_external(
                        form=form,
                        state='pending',
                        id=token_uuid
                    )

                    scheduler.queries.confirm_reservations_for_session(
                        session_id)
                    scheduler.approve_reservations(token_uuid)

                    forms.submissions.complete_submission(submission)

                    users = UserCollection(app.session())
                    user = users.query().filter(
                        User.username == 'info@seantis.ch').first()

                    if not user:
                        abort('info@seantis.ch not found in users')

                    with forms.session.no_autoflush:
                        ticket = TicketCollection(request.session).open_ticket(
                            handler_code='RSV', handler_id=token
                        )
                        ticket.accept_ticket(user)
                        if reservation['state'] != 'unbestätigt':
                            ticket.close_ticket()

                    click.secho(f'{id}: Sucessfully imported reservation '
                                f'at {start} - {end}',
                                fg='green')

    return import_reservations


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


@cli.command(name='migrate-homepage-structure-to-bootstrap')
@click.option('--dry-run', is_flag=True, default=False,
              help='Show the changes without saving them.')
def migrate_homepage_structure_to_bootstrap(
    dry_run: bool
) -> Callable[[OrgRequest, OrgApp], None]:
    r""" Migrates the homepage structure from Foundation to Bootstrap.

    - Replaces Foundation classes with Bootstrap classes
    - Resolves row > column > row nestings, attributes like bgcolor
      are moved to the remaining row
    - Moves a <title> in front of events, news, homepage-tiles and
      directories into their title attribute
    - Reformats the structure with an indentation of 4 spaces

    Example:
    .. code-block:: bash

        onegov-org --select /onegov_town6/meggen \
            migrate-homepage-structure-to-bootstrap --dry-run

    """

    def migrate(request: OrgRequest, app: OrgApp) -> None:
        org = request.session.query(Organisation).first()
        if org is None:
            click.secho(f'{app.schema}: No organisation found', fg='yellow')
            return

        structure = org.meta.get('homepage_structure')
        if not structure:
            click.secho(f'{app.schema}: No homepage structure', fg='yellow')
            return

        try:
            migrated, warnings = _migrate_homepage_structure(structure)
        except (etree.XMLSyntaxError, ValueError) as error:
            click.secho(
                f'{app.schema}: Could not migrate homepage structure: '
                f'{error}',
                fg='red'
            )
            return

        for warning in warnings:
            click.secho(f'{app.schema}: {warning}', fg='yellow')

        if migrated == structure:
            click.secho(f'{app.schema}: No changes necessary', fg='green')
            return

        diff = difflib.unified_diff(
            structure.splitlines(),
            migrated.splitlines(),
            fromfile='before',
            tofile='after',
            lineterm=''
        )
        click.echo('\n'.join(diff))

        if dry_run:
            click.secho(f'{app.schema}: Dry run, nothing saved', fg='yellow')
            return

        org.meta['homepage_structure'] = migrated
        click.secho(f'{app.schema}: Homepage structure migrated', fg='green')

    return migrate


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

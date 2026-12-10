import pytest

from datetime import datetime
from onegov.core.orm.audit import AuditEntry, register_audit_handlers
from onegov.event import Event, EventCollection
from onegov.event.audit import event_snapshot, register_event_auditing
from onegov.event.models.event import EventFile
from onegov.event.restore import EventRestore
from onegov.file.utils import as_fileintent
from sedate import replace_timezone
from tests.shared.utils import create_image


from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator
    from onegov.core.orm import SessionManager
    from sqlalchemy.orm import Session
    from .conftest import TestApp


@pytest.fixture
def audit_handlers(session_manager: SessionManager) -> Iterator[None]:
    register_event_auditing()
    register_audit_handlers(session_manager)
    with session_manager.set_current_user(None, 'admin@example.org'):
        yield


def add_event(
    session: Session,
    title: str = 'Squirrel Park Visit',
    **optional: Any,
) -> Event:
    return EventCollection(session).add(
        title=title,
        start=replace_timezone(datetime(2027, 1, 15, 10), 'Europe/Zurich'),
        end=replace_timezone(datetime(2027, 1, 15, 16), 'Europe/Zurich'),
        timezone='Europe/Zurich',
        **optional,
    )


def audit_entries(session: Session) -> list[AuditEntry]:
    return (
        session.query(AuditEntry)
        .order_by(AuditEntry.created, AuditEntry.id)
        .all()
    )


@pytest.mark.usefixtures('audit_handlers')
def test_event_audit_lifecycle(session: Session) -> None:
    event = add_event(
        session,
        tags=['Music'],
        filter_keywords={'kalender': 'Sport'},
        meta={'submitter_email': 'submitter@example.org'},
    )
    event_id = event.id
    event.submit()
    event.title = 'Squirrel Park Tour'
    event.filter_keywords = {'kalender': 'Kultur'}
    session.flush()
    EventCollection(session).delete(event)

    entries = audit_entries(session)
    assert [entry.operation for entry in entries] == [
        'insert',
        'update',
        'delete',
    ]
    assert all(entry.target_table == 'events' for entry in entries)
    assert all(entry.target_id == str(event_id) for entry in entries)
    assert all(entry.username == 'admin@example.org' for entry in entries)
    assert entries[0].snapshot['id'] == str(event_id)
    assert entries[0].snapshot['state'] == 'initiated'
    assert entries[0].snapshot['_tags'] == {'Music': ''}
    assert entries[0].snapshot['filter_keywords'] == [['kalender', 'Sport']]
    assert entries[1].previous_snapshot['state'] == 'initiated'
    assert entries[1].previous_snapshot['title'] == 'Squirrel Park Visit'
    assert entries[1].snapshot['state'] == 'submitted'
    assert entries[1].snapshot['title'] == 'Squirrel Park Tour'
    assert entries[1].snapshot['filter_keywords'] == [['kalender', 'Kultur']]
    assert entries[2].snapshot['state'] == 'submitted'
    assert entries[2].snapshot['title'] == 'Squirrel Park Tour'
    assert entries[2].snapshot['filter_keywords'] == [['kalender', 'Kultur']]
    assert entries[2].snapshot['meta']['submitter_email'] == (
        'submitter@example.org'
    )


@pytest.mark.usefixtures('audit_handlers')
def test_event_audit_deleted_while_expired(session: Session) -> None:
    event = add_event(session, filter_keywords={'kalender': 'Sport'})
    session.flush()
    session.expire(event)
    EventCollection(session).delete(event)

    entry = session.query(AuditEntry).filter_by(operation='delete').one()
    assert entry.snapshot['title'] == 'Squirrel Park Visit'
    assert entry.snapshot['filter_keywords'] == [['kalender', 'Sport']]


@pytest.mark.usefixtures('audit_handlers')
def test_event_audit_occurrences_not_audited(session: Session) -> None:
    event = add_event(session)
    event.submit()
    event.publish()
    session.flush()
    assert event.occurrences

    entries = audit_entries(session)
    assert [entry.operation for entry in entries] == ['insert', 'update']
    assert entries[1].snapshot['state'] == 'published'
    assert 'occurrences' not in entries[1].snapshot


@pytest.mark.usefixtures('audit_handlers')
def test_event_restore_from_delete_snapshot(session: Session) -> None:
    event = add_event(
        session,
        tags=['Music'],
        filter_keywords={'kalender': ['Sport', 'Kultur']},
        meta={'source': 'guidle-123'},
    )
    event.submit()
    event.publish()
    session.flush()
    event_id = event.id
    EventCollection(session).delete(event)
    snapshot = session.query(AuditEntry).filter_by(operation='delete').one()
    assert snapshot.snapshot['meta']['source'] == 'guidle-123'

    plan = EventRestore.prepare(session, snapshot.snapshot)
    restored = plan.apply(session)

    assert restored.id == event_id
    assert restored.state == 'published'
    assert restored.tags == ['Music']
    assert restored.filter_keywords_ordered() == {
        'kalender': ['Kultur', 'Sport']
    }
    assert len(restored.occurrences) == 1
    assert event_snapshot(restored) == {
        **snapshot.snapshot,
        'modified': restored.modified,
    }
    assert restored.modified is not None


@pytest.mark.parametrize(
    'changes, message',
    [
        ({'id': 'not-a-uuid'}, 'Invalid event ID'),
        ({'title': ''}, 'Event title must be a non-empty string'),
        ({'start': '2027-01-15'}, 'Invalid start'),
        ({'unexpected': True}, 'Invalid snapshot fields'),
    ],
)
@pytest.mark.usefixtures('audit_handlers')
def test_event_restore_validation(
    session: Session,
    changes: dict[str, Any],
    message: str,
) -> None:
    event = add_event(session)
    snapshot = {**event_snapshot(event), **changes}
    with pytest.raises((TypeError, ValueError), match=message):
        EventRestore.prepare(session, snapshot)


@pytest.mark.usefixtures('audit_handlers')
def test_event_restore_name_conflict(session: Session) -> None:
    event = add_event(session)
    snapshot = event_snapshot(event)
    EventCollection(session).delete(event)
    add_event(session)

    with pytest.raises(ValueError, match='already uses name'):
        EventRestore.prepare(session, snapshot)


@pytest.mark.usefixtures('audit_handlers')
def test_event_restore_source_conflict(session: Session) -> None:
    event = add_event(session, meta={'source': 'guidle-123'})
    snapshot = event_snapshot(event)
    EventCollection(session).delete(event)
    add_event(session, title='Reimported', meta={'source': 'guidle-123'})

    with pytest.raises(ValueError, match="already uses source 'guidle-123'"):
        EventRestore.prepare(session, snapshot)


def test_event_audit_image(test_app: TestApp) -> None:
    register_event_auditing()
    session = test_app.session()
    with test_app.session_manager.set_current_user(None, 'admin@example.org'):
        event = add_event(session)
        event.set_image(create_image(), 'event.png')
        session.flush()
        assert event.image is not None
        image_id = event.image.id
        EventCollection(session).delete(event)

    entries = audit_entries(session)
    assert [entry.operation for entry in entries] == [
        'insert',
        'update',
        'delete',
    ]
    assert entries[1].previous_snapshot['image_id'] is None
    assert entries[1].snapshot['image_id'] == image_id
    assert entries[2].snapshot['image_id'] == image_id
    assert session.get(EventFile, image_id) is None

    plan = EventRestore.prepare(session, entries[2].snapshot)
    assert plan.missing_files == [image_id]
    restored = plan.apply(session)
    assert restored.image is None
    assert restored.title == 'Squirrel Park Visit'

    # A file recovered from a backup is reconnected by its ID.
    session.add(EventFile(
        id=image_id,
        name='event.png',
        reference=as_fileintent(create_image(), 'event.png'),
    ))
    session.flush()
    plan = EventRestore.prepare(session, entries[2].snapshot)
    assert plan.missing_files == []
    image = plan.apply(session).image
    assert image is not None
    assert image.id == image_id


def test_event_restore_keeps_current_image(test_app: TestApp) -> None:
    session = test_app.session()
    event = add_event(session)
    snapshot = event_snapshot(event)
    event.set_image(create_image(), 'event.png')
    session.flush()
    assert event.image is not None
    image_id = event.image.id

    EventRestore.prepare(session, snapshot).apply(session)

    assert event.image is not None
    assert event.image.id == image_id

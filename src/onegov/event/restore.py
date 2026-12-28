from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from onegov.event.audit import EVENT_FILE_ATTRIBUTES
from onegov.event.models import Event
from onegov.event.models.event import EventFile
from sqlalchemy import inspect


from typing import Any, TYPE_CHECKING

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


@dataclass
class EventRestore:
    """Validate an event snapshot before applying it to the selected tenant.

    Restoring keeps the event ID, so the ticket of the event finds it again.
    Like pages, file IDs reconnect existing files; binaries are not restored.
    Missing files are skipped: a deleted event takes its image and PDF along.
    """

    event_id: UUID
    snapshot: dict[str, Any]
    missing_files: list[str]

    @classmethod
    def prepare(
        cls,
        session: Session,
        snapshot: object,
    ) -> EventRestore:
        if not isinstance(snapshot, dict):
            raise TypeError('The event snapshot must be a JSON object.')
        file_keys = [f'{name}_id' for name in EVENT_FILE_ATTRIBUTES]
        fields = {
            *inspect(Event).column_attrs.keys(),
            'filter_keywords',
            *file_keys,
        }
        if snapshot.keys() != fields:
            raise ValueError('Invalid snapshot fields for event.')
        if not isinstance(snapshot['id'], str):
            raise TypeError('Event ID must be a string.')
        try:
            event_id = UUID(snapshot['id'])
        except ValueError as error:
            raise ValueError('Invalid event ID.') from error
        if not isinstance(snapshot['title'], str) or not snapshot['title']:
            raise ValueError('Event title must be a non-empty string.')
        for key in ('start', 'end'):
            if not isinstance(snapshot[key], datetime):
                raise TypeError(f'Invalid {key} for event.')

        others = session.query(Event).filter(Event.id != event_id)
        name = snapshot['name']
        if name is not None:
            conflict = others.filter(Event.name == name).first()
            if conflict is not None:
                raise ValueError(
                    f'Event {conflict.id} already uses name {name!r}.'
                )
        # Imports update the first event found by source, never a second one.
        source = snapshot['meta'].get('source')
        if source:
            conflict = others.filter(
                Event.meta['source'].astext == source
            ).first()
            if conflict is not None:
                raise ValueError(
                    f'Event {conflict.id} already uses source {source!r}.'
                )

        file_ids = {snapshot[key] for key in file_keys} - {None}
        available = {
            file.id
            for file in session.query(EventFile).filter(
                EventFile.id.in_(file_ids)
            )
        }
        return cls(event_id, snapshot, sorted(file_ids - available))

    def apply(self, session: Session) -> Event:
        data = self.snapshot
        with session.no_autoflush:
            event = session.get(Event, self.event_id) or Event(
                id=self.event_id
            )
            session.add(event)
            for key in inspect(Event).column_attrs.keys():
                if key not in ('id', 'modified'):
                    setattr(event, key, data[key])
            event.force_update()
            for name in EVENT_FILE_ATTRIBUTES:
                file_id = data[f'{name}_id']
                # Never unset a file, orphaned event files are deleted.
                if file_id is not None and file_id not in self.missing_files:
                    setattr(event, name, session.get(EventFile, file_id))
            keywords: dict[str, list[str]] = {}
            for keyword, value in data['filter_keywords']:
                keywords.setdefault(keyword, []).append(value)
            # Assigned last: this also regenerates the occurrences.
            event.filter_keywords = keywords
        session.flush()
        return event

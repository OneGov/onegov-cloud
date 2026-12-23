from onegov.core.orm.audit import column_snapshot, register_audit_model
from onegov.event.models import Event
from sqlalchemy import inspect


from typing import Any, TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.file import File
    from sqlalchemy.orm import Session


EVENT_FILE_ATTRIBUTES: tuple[str, ...] = ('image', 'pdf')


def file_id(file: File | None) -> str | None:
    return file.id if file is not None else None


def event_snapshot(event: Event) -> dict[str, Any]:
    data = column_snapshot(event)
    data['id'] = str(event.id)
    data['filter_keywords'] = sorted(
        [keyword, value] for keyword, value in event.filter_keyword_list
    )
    for name in EVENT_FILE_ATTRIBUTES:
        data[f'{name}_id'] = file_id(getattr(event, name))
    return data


def event_previous_snapshot(
    session: Session,
    event: Event,
) -> dict[str, Any] | None:
    if not event_changed(session, event):
        return None

    state = inspect(event)
    data: dict[str, Any] = {}
    for attribute in state.mapper.column_attrs:
        history = state.attrs[attribute.key].history
        data[attribute.key] = (
            history.deleted[0]
            if history.deleted
            else getattr(event, attribute.key)
        )
    data['id'] = str(data['id'])

    keyword_history = state.attrs.filter_keyword_objects.history
    keywords = {
        (keyword, value) for keyword, value in event.filter_keyword_list
    }
    keywords.difference_update(item.item for item in keyword_history.added)
    keywords.update(item.item for item in keyword_history.deleted)
    data['filter_keywords'] = sorted(
        [keyword, value] for keyword, value in keywords
    )

    for name in EVENT_FILE_ATTRIBUTES:
        history = state.attrs[name].history
        data[f'{name}_id'] = file_id(
            history.deleted[0] if history.deleted else getattr(event, name)
        )
    return data


def event_changed(session: Session, event: Event) -> bool:
    # Occurrences are derived from the event, they are not audited.
    return (
        session.is_modified(event, include_collections=False)
        or inspect(event).attrs.filter_keyword_objects.history.has_changes()
    )


def event_delete_snapshot(
    _session: Session,
    event: Event,
) -> dict[str, Any]:
    return event_snapshot(event)


def register_event_auditing() -> None:
    register_audit_model(
        Event,
        snapshot=event_snapshot,
        previous_snapshot=event_previous_snapshot,
        changed=event_changed,
        delete_snapshot=event_delete_snapshot,
        # Unloaded columns can't be loaded once the row is deleted.
        capture_before_delete=True,
    )

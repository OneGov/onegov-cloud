from __future__ import annotations

from onegov.chat import Message
from onegov.chat.collections import TextModuleCollection
from onegov.chat.models import TextModule
from uuid import uuid4


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.orm import Session


# --- text module model / collection -------------------------------------


def test_text_module_properties() -> None:
    shared = TextModule(name='greeting', text='Hello\nWorld')
    assert shared.private is False

    private = TextModule(name='p', text='x', user_id=uuid4())
    assert private.private is True

    # formatted text is linkified / paragraphified
    assert 'Hello' in shared.formatted_text

    # preview collapses multi-line / long text
    assert shared.preview_text == 'Hello ...'

    short = TextModule(name='s', text='Just one line')
    assert short.preview_text == 'Just one line'

    long = TextModule(name='l', text='x' * 60)
    assert long.preview_text.endswith(' ...')
    assert len(long.preview_text) == 50


def test_text_module_collection_filters(session: Session) -> None:
    from onegov.user import User

    user = User(username='owner@example.org', password='x', role='member')
    session.add(user)
    session.flush()
    owner = user.id

    session.add_all((
        TextModule(name='shared', text='t'),
        TextModule(name='mine', text='t', user_id=owner),
        TextModule(name='typed', text='t', message_type='ticket'),
        TextModule(name='handled', text='t', handler_code='FRM'),
    ))
    session.flush()

    # default: only shared (user_id is None) modules
    assert TextModuleCollection(session).query().count() == 3

    # owner sees their own plus the shared ones
    assert TextModuleCollection(session, owner=str(owner)).query().count() == 4

    # type filter
    typed = TextModuleCollection(session, type='ticket', owner=str(owner))
    assert typed.query().count() == 1

    # handler filter
    handled = TextModuleCollection(
        session, handler='FRM', owner=str(owner))
    assert handled.query().count() == 1


# --- message model ------------------------------------------------------


def test_message_subtype_and_get(session: Session) -> None:
    message = Message(text='hello', channel_id='c')
    assert message.subtype is None
    # get() returns the raw text for a generic message (request is unused)
    assert message.get(None) == 'hello'  # type: ignore[arg-type]


def test_message_equality(session: Session) -> None:
    message = Message(text='hello', channel_id='c')
    assert message != object()

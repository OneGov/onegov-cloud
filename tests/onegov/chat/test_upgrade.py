from onegov.chat import Message
from onegov.chat.upgrade import adopt_message_file_association_as_files
from onegov.core.utils import Bunch
from onegov.file import File
from sqlalchemy import text
from tests.shared.utils import create_image

from typing import cast, TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.upgrade import UpgradeContext
    from sqlalchemy.orm import Session


CANONICAL = 'uq_assoc_files_for_messages_files'
LEGACY = 'uq_assoc_files_for_messages_file'


def _context(session: Session) -> UpgradeContext:
    def has_table(table: str) -> bool:
        return session.execute(
            text('SELECT to_regclass(:table)'), {'table': table}
        ).scalar() is not None

    context = Bunch(
        has_table=has_table,
        operations=Bunch(execute=session.execute),
        session=session,
    )
    return cast('UpgradeContext', context)


def _create_legacy_table(session: Session, guard: str) -> None:
    # the old one-to-one `file` association's table. depending on the
    # instance's age it carried the unique guard as a named constraint, as a
    # bare unique index (OGC-1969), or not at all
    inline = (
        ', CONSTRAINT uq_assoc_files_for_messages_file '
        'UNIQUE (messages_id, file_id)'
    ) if guard == 'constraint' else ''
    session.execute(text(f"""
        CREATE TABLE files_for_messages_file (
            messages_id TEXT NOT NULL,
            file_id TEXT NOT NULL{inline}
        )
    """))
    if guard == 'index':
        session.execute(text("""
            CREATE UNIQUE INDEX uq_assoc_files_for_messages_file
            ON files_for_messages_file (messages_id, file_id)
        """))


def _guard_count(session: Session, name: str) -> int:
    # objects (constraint-backed or bare index) under the given guard name
    return session.execute(text(
        'SELECT count(*) FROM pg_class WHERE relname = :name'
    ), {'name': name}).scalar() or 0


def _has_canonical_constraint(session: Session) -> bool:
    return session.execute(text("""
        SELECT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = :name
              AND conrelid = 'files_for_messages_files'::regclass
        )
    """), {'name': CANONICAL}).scalar() is True


def _run_and_assert_converged(session: Session, guard: str) -> None:
    message = Message(text='legacy', channel_id='#public')
    file = File(name='legacy.png', reference=create_image(512, 512))
    session.add_all((message, file))
    session.flush()

    _create_legacy_table(session, guard=guard)
    session.execute(text("""
        INSERT INTO files_for_messages_file (messages_id, file_id)
        VALUES (:messages_id, :file_id)
    """), {'messages_id': message.id, 'file_id': file.id})

    adopt_message_file_association_as_files(_context(session))
    session.expire_all()

    # the link is reachable through `files`, in the renamed table
    message = session.query(Message).filter_by(text='legacy').one()
    assert {f.name for f in message.files} == {'legacy.png'}
    assert session.execute(
        text("SELECT to_regclass('files_for_messages_file')")
    ).scalar() is None
    # a single canonical constraint, no stale old-named guard
    assert _has_canonical_constraint(session)
    assert _guard_count(session, CANONICAL) == 1
    assert _guard_count(session, LEGACY) == 0


def test_adopt_message_file_association_from_constraint(
    session: Session
) -> None:
    _run_and_assert_converged(session, guard='constraint')


def test_adopt_message_file_association_from_bare_index(
    session: Session
) -> None:
    # older instances carry the guard as a bare unique index (OGC-1969)
    _run_and_assert_converged(session, guard='index')


def test_adopt_message_file_association_without_guard(
    session: Session
) -> None:
    # some instances have no unique guard at all
    _run_and_assert_converged(session, guard='none')


def test_adopt_message_file_association_is_noop_without_legacy_table(
    session: Session
) -> None:
    message = Message(text='modern', channel_id='#public')
    message.files = [File(name='modern.png', reference=create_image(512, 512))]
    session.add(message)
    session.flush()

    # no legacy table -> noop, data kept
    adopt_message_file_association_as_files(_context(session))
    session.expire_all()

    message = session.query(Message).filter_by(text='modern').one()
    assert {f.name for f in message.files} == {'modern.png'}

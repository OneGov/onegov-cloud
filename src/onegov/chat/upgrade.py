""" Contains upgrade tasks that are executed when the application is being
upgraded on the server. See :class:`onegov.core.upgrade.upgrade_task`.

"""
# pragma: exclude file
from onegov.core.upgrade import upgrade_task
from sqlalchemy import text, Column, Text


from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from onegov.core.upgrade import UpgradeContext


@upgrade_task('Add messages column and remove others1')
def add_messages_column_and_remove_others1(context: UpgradeContext) -> None:
    if not context.has_column('chats', 'messages'):
        context.operations.add_column('chats', Column('messages', Text))
    if context.has_column('chats', 'publication_start'):
        context.operations.drop_column('chats', 'publication_start')
    if context.has_column('chats', 'publication_end'):
        context.operations.drop_column('chats', 'publication_end')
    if context.has_column('chats', ' type'):
        context.operations.drop_column('chats', ' type')

    return None


@upgrade_task('Make Message.type not nullable')
def make_message_type_not_nullable(context: UpgradeContext) -> None:
    if not context.has_table('messages'):
        return

    if context.has_column('messages', 'type'):
        context.operations.execute(text("""
            UPDATE messages
               SET type = 'generic'
             WHERE type IS NULL;
        """))
        context.operations.alter_column('messages', 'type', nullable=False)


@upgrade_task('Adopt single message file association as files')
def adopt_message_file_association_as_files(
    context: UpgradeContext
) -> None:
    # `file` and `files` share an identical table, so adopt the data by
    # renaming the old one (the new one is auto-created empty) instead of
    # copying it.
    if context.has_table('files_for_messages_file'):
        if context.has_table('files_for_messages_files'):
            context.operations.execute(
                text('DROP TABLE files_for_messages_files'))

        context.operations.execute(text("""
            ALTER TABLE files_for_messages_file
            RENAME TO files_for_messages_files
        """))

    if not context.has_table('files_for_messages_files'):
        return

    # drop the old-named unique guard the rename left behind (a constraint, or
    # a bare index from OGC-1969) and (re)create the canonical constraint
    context.operations.execute(text("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'uq_assoc_files_for_messages_file'
                  AND conrelid = 'files_for_messages_files'::regclass
            ) THEN
                ALTER TABLE files_for_messages_files
                DROP CONSTRAINT uq_assoc_files_for_messages_file;
            END IF;
            DROP INDEX IF EXISTS uq_assoc_files_for_messages_file;

            IF NOT EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'uq_assoc_files_for_messages_files'
                  AND conrelid = 'files_for_messages_files'::regclass
            ) THEN
                DROP INDEX IF EXISTS uq_assoc_files_for_messages_files;
                ALTER TABLE files_for_messages_files
                ADD CONSTRAINT uq_assoc_files_for_messages_files
                UNIQUE (messages_id, file_id);
            END IF;
        END $$;
    """))


@upgrade_task('Drop chats table')
def drop_chats_table(context: UpgradeContext) -> None:
    if context.has_table('chats'):
        context.operations.drop_table('chats')

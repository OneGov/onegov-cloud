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
    # the single-file `file` association was replaced by the multi-file
    # `files` association; both use a structurally identical table, so we
    # adopt the existing data by renaming the old table rather than copying
    # it. the new table is auto-created empty, so we drop it first.
    if not context.has_table('files_for_messages_file'):
        return

    if context.has_table('files_for_messages_files'):
        context.operations.execute(
            text('DROP TABLE files_for_messages_files'))

    context.operations.execute(text("""
        ALTER TABLE files_for_messages_file
        RENAME TO files_for_messages_files
    """))
    context.operations.execute(text("""
        ALTER TABLE files_for_messages_files
        RENAME CONSTRAINT uq_assoc_files_for_messages_file
        TO uq_assoc_files_for_messages_files
    """))

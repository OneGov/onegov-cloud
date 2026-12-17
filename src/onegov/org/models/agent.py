from onegov.core.orm import Base
from onegov.core.orm.mixins import TimestampMixin
from onegov.org import _
from onegov.ticket import Ticket
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import mapped_column, relationship, Mapped
from uuid import uuid4, UUID

#: the actions an agent may be allowed to take, with the label shown to
#: admins and the description given to the LLM
AGENT_ACTIONS: dict[str, tuple[str, str]] = {
    'close': (
        _('Close the ticket'),
        'close the ticket and add an internal note with your reason',
    ),
    'archive': (
        _('Close and archive the ticket'),
        (
            'close and archive the ticket and add an internal note with '
            'your reason'
        ),
    ),
}


class Agent(Base, TimestampMixin):
    """An automated worker processing open tickets with an LLM.

    An agent is not a user: it cannot log in and owns no tickets. Its
    actions on tickets are attributed to it by name.

    """

    __tablename__ = 'agents'

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    name: Mapped[str]

    #: the task, given to the LLM as instruction
    prompt: Mapped[str]

    #: the ticket handler codes this agent processes
    handler_codes: Mapped[list[str]] = mapped_column(
        ARRAY(String), default=list
    )

    #: the actions this agent may take, see :data:`AGENT_ACTIONS`
    actions: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)

    active: Mapped[bool] = mapped_column(default=True)

    runs: Mapped[list[AgentRun]] = relationship(
        back_populates='agent',
        cascade='all, delete-orphan',
        passive_deletes=True,
    )


class AgentRun(Base, TimestampMixin):
    """Records the decision of an agent on a ticket, so each ticket is
    processed only once per agent.

    """

    __tablename__ = 'agent_runs'
    __table_args__ = (UniqueConstraint('agent_id', 'ticket_id'),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)

    agent_id: Mapped[UUID] = mapped_column(
        ForeignKey('agents.id', ondelete='CASCADE'), index=True
    )
    agent: Mapped[Agent] = relationship(back_populates='runs')

    ticket_id: Mapped[UUID] = mapped_column(
        ForeignKey('tickets.id', ondelete='CASCADE'), index=True
    )
    ticket: Mapped[Ticket] = relationship()

    action: Mapped[str]

    reason: Mapped[str] = mapped_column(default='')

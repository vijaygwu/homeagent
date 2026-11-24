"""Who or what is calling a command."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from accounts.models import StaffUser
from actions.models import Agent

ActorType = Literal["staff", "agent", "system"]


@dataclass(frozen=True)
class Actor:
    """The caller of a command: a staff user, an agent, or the system.

    It carries no role and no active flag. The permission step reloads the
    staff or agent row by `id`, so a change to either takes effect on the
    next call.
    """

    type: ActorType
    id: UUID | None
    company_id: UUID

    @classmethod
    def for_staff(cls, user: StaffUser) -> "Actor":
        """A signed-in staff user. The API builds this and nothing else."""
        return cls(type="staff", id=user.id, company_id=user.company_id)

    @classmethod
    def for_agent(cls, agent: Agent) -> "Actor":
        """A product agent, held to autonomy levels and spend caps."""
        return cls(type="agent", id=agent.id, company_id=agent.company_id)

    @classmethod
    def system(cls, company_id: UUID) -> "Actor":
        """The system itself, which passes the permission step.

        Only the synthetic-world loader (child 3) and tests may build one.
        """
        return cls(type="system", id=None, company_id=company_id)


@dataclass(frozen=True)
class CommandContext:
    """What a command handler receives as `ctx`."""

    actor: Actor
    company_id: UUID
    request_id: UUID

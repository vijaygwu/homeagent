"""The commands of architectural requests. Importing this package registers
the four there are: the one by which the system sends a request for an
owner, the one by which it records what the agent found for a request, and
the two by which a person records the day to decide by and what was decided."""

from importlib import import_module
from uuid import UUID

from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.registry import CommandDenied
from architectural.models import ArchitecturalRequest
from portal.models import PortalUser


def person(ctx: CommandContext) -> UUID:
    """The staff member who records it. Only a person does: the system
    actor is refused as not allowed, and an agent's call never reaches a
    handler, since the two commands set `agent_may_execute` to false."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


def lock_login(portal_user_id: UUID) -> PortalUser:
    """Lock the login a request was sent from, and give it as it then is.

    Every command of architectural requests takes this lock before it reads
    what stands, so that two calls about one owner take turns and the
    second reads what the first left. The request's own row cannot be
    locked: the app role may not update an append-only table. The lock is
    the no-key kind, which blocks no insert that references the login."""
    return PortalUser.objects.select_for_update(no_key=True).get(pk=portal_user_id)


def association_of_request(request_id: UUID) -> UUID:
    """The association a request is of."""
    return ArchitecturalRequest.objects.values_list("association_id", flat=True).get(
        pk=request_id
    )


def no_nul(value: str) -> str:
    """The database cannot take a NUL character in a text."""
    if "\x00" in value:
        raise PydanticCustomError("nul_character", "must not hold a NUL character")
    return value


# Imported after the helpers, which the command modules take from here.
for _module in (
    "decide_architectural_request",
    "log_architectural_reading",
    "record_architectural_decide_by_day",
    "submit_architectural_request",
):
    import_module(f"{__name__}.{_module}")

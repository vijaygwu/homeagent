"""The commands of owners' questions. Importing this package registers the
three there are: the one by which the system asks for an owner, and the two
by which a person finishes a question."""

from importlib import import_module
from uuid import UUID

from actions.actor import CommandContext
from actions.registry import CommandDenied, CommandError
from assistant.models import OwnerQuestionHandling
from portal.models import PortalUser


def person(ctx: CommandContext) -> UUID:
    """The staff member who finishes a question. Only a person does: the
    system actor is refused as not allowed, and an agent's call never
    reaches a handler, since both commands set `agent_may_execute` to
    false."""
    if ctx.actor.type != "staff" or ctx.actor.id is None:
        raise CommandDenied
    return ctx.actor.id


def lock_login(portal_user_id: UUID) -> PortalUser:
    """Lock the asker's login, and give it as it then is.

    Every command of owners' questions takes this lock before it reads
    what stands, so that two calls about one owner take turns and the
    second reads what the first left. The question's own row cannot be
    locked: the app role may not update an append-only table. The lock is
    the no-key kind, which blocks no insert that references the login."""
    return PortalUser.objects.select_for_update(no_key=True).get(pk=portal_user_id)


def refuse_if_finished(question_id: UUID) -> None:
    """Refuse a question a person has finished. Asked under the lock."""
    if OwnerQuestionHandling.objects.filter(question_id=question_id).exists():
        raise CommandError("already_finished")


# Imported after the helpers, which the command modules take from here.
for _module in (
    "ask_owner_question",
    "close_owner_question",
    "reply_to_owner_question",
):
    import_module(f"{__name__}.{_module}")

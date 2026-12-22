"""The commands of owners' questions. Importing this package registers the
six there are: the two by which the system asks for an owner, a question
and then a person; the one by which the assistant's answer is posted; the one
by which the system records what the assistant read; and the two by which a
person finishes a question."""

from importlib import import_module
from typing import Any
from uuid import UUID

from pydantic import SerializerFunctionWrapHandler, model_serializer

from actions.actor import CommandContext
from actions.registry import CommandDenied, CommandError, CommandPayload
from assistant.models import AssistantAnswer, OwnerQuestionHandling
from portal.models import PortalUser


def person(ctx: CommandContext) -> UUID:
    """The staff member who finishes a question. Only a person does: the
    system actor is refused as not allowed, and an agent's call never
    reaches a handler, since the two commands set `agent_may_execute` to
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


def refuse_if_answered_meanwhile(question_id: UUID, answer_seen: UUID | None) -> None:
    """Refuse a person who has not seen the answer that stands. Asked under
    the lock, so an answer posted while they typed is one they are shown."""
    standing = (
        AssistantAnswer.objects.filter(question_id=question_id)
        .values_list("id", flat=True)
        .first()
    )
    if standing is not None and standing != answer_seen:
        raise CommandError("answered_meanwhile")


# The fields the payload of the two finishing commands gained after calls
# were stored. Whoever adds a field here adds its name to this list.
LATER_FIELDS = ("answer_seen",)


class FinishingPayload(CommandPayload):
    """What the two commands by which a person finishes a question share."""

    question_id: UUID
    # The answer the page showed, where the question has one.
    answer_seen: UUID | None = None

    @model_serializer(mode="wrap")
    def _as_stored(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """What is stored and hashed: a later field is left out where it is
        not given, so that an earlier call keeps its hash (due day rule
        3)."""
        dumped: dict[str, Any] = handler(self)
        for name in LATER_FIELDS:
            if dumped.get(name) is None:
                dumped.pop(name, None)
        return dumped


# Imported after the helpers, which the command modules take from here.
for _module in (
    "ask_for_a_person",
    "ask_owner_question",
    "close_owner_question",
    "log_assistant_reading",
    "post_assistant_answer",
    "reply_to_owner_question",
):
    import_module(f"{__name__}.{_module}")

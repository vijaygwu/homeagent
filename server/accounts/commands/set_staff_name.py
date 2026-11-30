"""set_staff_name: give a staff member a name, change it or remove it
(docs/specs/n1-names-and-records.md).

A name is what a person is called. It is a label and decides nothing: no
permission, no fence and no sign-in reads it, and a person still signs in
by the email address. An admin sets a name for anyone of the company, and
each person for themself, whatever the role.

The payload brings the name to its one form, by `shape_name` of
accounts/names.py, so the payload that is stored, hashed and written to
the log holds the name as it is stored. The handler folds it and refuses a
name that reads as another actor: a word a page or the log says of an
actor that is no named person, a runner's name for its agent, the name of
an agent of the company, and the name another staff member holds. The
database holds what a constraint can, and parts two calls that set one
name at the same moment.

Only this module writes a name. An agent may propose the command and no
more, whatever level is set: the person who approves the proposal carries
it out, and is held to the same check as a caller.
"""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel
from pydantic_core import PydanticCustomError

from accounts.models import StaffUser
from accounts.names import (
    ACTOR_WORDS,
    RUNNER_AGENT_NAMES,
    NameRefused,
    fold_name,
    in_one_form,
    shape_name,
)
from actions.actor import CommandContext
from actions.models import Agent
from actions.registry import (
    Command,
    CommandDenied,
    CommandError,
    CommandPayload,
    register,
)

# Every role: each person may name themself, a read-only member too. The
# handler lets only an admin name another person.
EVERY_ROLE = frozenset({"admin", "manager", "accountant", "read_only"})

# What each rule of `shape_name` says of a text it refuses. Nothing of the
# text is in it: an error holds the field and the rule's name, and no value.
_REFUSALS = {
    "name_empty": "holds no character",
    "name_too_long": "is longer than a name may be",
    "name_has_at": "holds an @",
    "name_not_drawn": "holds a character that is not drawn",
}


def _shaped(value: str) -> str:
    """Field validator: the name in its one form, or an error whose type
    is the name of the rule that refused the text."""
    try:
        return shape_name(value)
    except NameRefused as refused:
        raise PydanticCustomError(refused.rule, _REFUSALS[refused.rule]) from None


class SetStaffNamePayload(CommandPayload):
    staff_user_id: UUID
    # A text, shaped here, or null to remove the name. The key is required
    # either way: a call says what it means.
    name: Annotated[str, AfterValidator(_shaped)] | None


class SetStaffNameResult(BaseModel):
    staff_user_id: UUID
    # The name as it is stored, or null where the call removed it.
    name: str | None


def held_by_another(folded: str, staff_user_id: UUID) -> bool:
    """Whether another staff member of the company holds this folded name.
    The person's own name, sent again in any case or form, is not
    another's."""
    others = StaffUser.objects.filter(name_folded=folded).exclude(pk=staff_user_id)
    return others.exists()


def refusal_of(folded: str, staff_user_id: UUID) -> str | None:
    """The code a folded name is refused with for that staff member, the
    first that holds, or None for a name that is free."""
    if folded in ACTOR_WORDS:
        return "name_reserved"
    # Whether or not that agent has run in the company.
    if folded in {fold_name(name) for name in RUNNER_AGENT_NAMES}:
        return "name_kept_for_agent"
    # The agents' names, read with one statement inside the fence, each
    # brought to the form a staff member's name has before it is folded.
    agents = Agent.objects.values_list("name", flat=True)
    if any(fold_name(in_one_form(name)) == folded for name in agents):
        return "name_of_agent"
    if held_by_another(folded, staff_user_id):
        return "name_taken"
    return None


@register
class SetStaffName(Command):
    name = "set_staff_name"
    Payload = SetStaffNamePayload
    Result = SetStaffNameResult
    permission_roles = EVERY_ROLE
    # A name is a person's to give. An agent may propose one and nothing
    # more, whatever level is set. It is no control command and moves no
    # money.
    agent_may_execute = False

    # `association_of` stays the base's None: a staff member is the
    # company's.

    @staticmethod
    def references(
        payload: SetStaffNamePayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(StaffUser, payload.staff_user_id)]

    @staticmethod
    def handle(payload: SetStaffNamePayload, ctx: CommandContext) -> SetStaffNameResult:
        # 1. Who may. A staff member who names another person must be an
        # admin, by the role of the row, read as the permission step reads
        # it; one who names themself passes, whatever the role. The system
        # actor passes, for anyone. A proposal is carried out by whoever
        # approves it, as that person, so the same holds for an approver.
        actor = ctx.actor
        if actor.type == "staff":
            if actor.id is None:
                raise CommandDenied
            if actor.id != payload.staff_user_id:
                role = (
                    StaffUser.objects.filter(pk=actor.id, is_active=True)
                    .values_list("role", flat=True)
                    .first()
                )
                if role != "admin":
                    raise CommandDenied
        elif actor.type != "system":
            # An agent's call never comes this far: the action layer holds
            # it as a proposal. Refused here all the same.
            raise CommandDenied

        # 2. The name is free.
        folded = None
        if payload.name is not None:
            folded = fold_name(payload.name)
            code = refusal_of(folded, payload.staff_user_id)
            if code is not None:
                raise CommandError(code)

        # 3. Both columns are set together, both null for a removal. A
        # call that matches what is stored changes nothing.
        StaffUser.objects.filter(pk=payload.staff_user_id).update(
            name=payload.name, name_folded=folded
        )
        return SetStaffNameResult(
            staff_user_id=payload.staff_user_id, name=payload.name
        )

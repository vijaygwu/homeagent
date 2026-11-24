"""set_spend_cap: the most an agent may move per call. A control command."""

from typing import Annotated
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.commands.set_autonomy_level import agent_command_name, scope_lookup
from actions.models import SpendCap
from actions.registry import (
    ADMIN,
    Cents,
    Command,
    CommandPayload,
    Text,
    get_command,
    register,
)
from tenancy.models import Association


def _money_command_name(value: str) -> str:
    """Field validator: a cap is only meaningful on a command that moves money."""
    if not get_command(value).moves_money:
        raise PydanticCustomError("command_moves_no_money", "does not move money")
    return value


class SetSpendCapPayload(CommandPayload):
    # Null or omitted sets the cap for the whole company.
    association_id: UUID | None = None
    command_name: Annotated[
        Text, AfterValidator(agent_command_name), AfterValidator(_money_command_name)
    ]
    cap_cents: Cents


class SetSpendCapResult(BaseModel):
    cap_cents: int


@register
class SetSpendCap(Command):
    name = "set_spend_cap"
    Payload = SetSpendCapPayload
    Result = SetSpendCapResult
    permission_roles = ADMIN

    @staticmethod
    def references(
        payload: SetSpendCapPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        if payload.association_id is None:
            return []
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: SetSpendCapPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: SetSpendCapPayload, ctx: CommandContext) -> SetSpendCapResult:
        # One row per (association, command): create it, or update its cap.
        SpendCap.objects.update_or_create(
            **scope_lookup(payload.association_id, payload.command_name),
            company_id=ctx.company_id,
            defaults={"cap_cents": payload.cap_cents},
        )
        return SetSpendCapResult(cap_cents=payload.cap_cents)

"""set_autonomy_level: how far agents may go with a command. A control command."""

from typing import Annotated, Any, Literal, Self
from uuid import UUID

from django.db import models
from pydantic import AfterValidator, BaseModel, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.models import AutonomySetting
from actions.registry import (
    ADMIN,
    CONTROL_COMMANDS,
    Command,
    CommandPayload,
    Text,
    UnknownCommand,
    get_command,
    register,
)
from tenancy.models import Association

AutonomyLevel = Literal["off", "suggest", "auto"]


def agent_command_name(value: str) -> str:
    """Field validator: the name of a registered command an agent may call.

    A control command is refused: agents can never call one, so a level for
    it would mean nothing.
    """
    try:
        get_command(value)
    except UnknownCommand:
        raise PydanticCustomError(
            "command_unknown", "is not a registered command"
        ) from None
    if value in CONTROL_COMMANDS:
        raise PydanticCustomError("command_is_control", "is a control command")
    return value


def scope_lookup(association_id: UUID | None, command_name: str) -> dict[str, Any]:
    """The lookup for the one row that holds a command's level or cap for an
    association, or for the whole company when `association_id` is None."""
    if association_id is None:
        return {"association__isnull": True, "command_name": command_name}
    return {"association_id": association_id, "command_name": command_name}


class SetAutonomyLevelPayload(CommandPayload):
    # Null or omitted sets the level for the whole company.
    association_id: UUID | None = None
    command_name: Annotated[Text, AfterValidator(agent_command_name)]
    level: AutonomyLevel

    @model_validator(mode="after")
    def _level_the_command_allows(self) -> Self:
        """A command an agent may only propose is never set to `auto`. It
        may still be set to `suggest` or `off`."""
        if (
            self.level == "auto"
            and not get_command(self.command_name).agent_may_execute
        ):
            raise PydanticCustomError(
                "level_not_allowed", "an agent may only propose this command"
            )
        return self


class SetAutonomyLevelResult(BaseModel):
    level: AutonomyLevel


@register
class SetAutonomyLevel(Command):
    name = "set_autonomy_level"
    Payload = SetAutonomyLevelPayload
    Result = SetAutonomyLevelResult
    permission_roles = ADMIN

    @staticmethod
    def references(
        payload: SetAutonomyLevelPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        if payload.association_id is None:
            return []
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: SetAutonomyLevelPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(
        payload: SetAutonomyLevelPayload, ctx: CommandContext
    ) -> SetAutonomyLevelResult:
        # One row per (association, command): create it, or update its level.
        AutonomySetting.objects.update_or_create(
            **scope_lookup(payload.association_id, payload.command_name),
            company_id=ctx.company_id,
            defaults={"level": payload.level},
        )
        return SetAutonomyLevelResult(level=payload.level)

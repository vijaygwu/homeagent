"""create_agent: add a product agent to the company. A control command."""

from uuid import UUID

from pydantic import BaseModel

from actions.actor import CommandContext
from actions.models import Agent
from actions.registry import ADMIN, Command, CommandPayload, Text, register


class CreateAgentPayload(CommandPayload):
    name: Text


class CreateAgentResult(BaseModel):
    agent_id: UUID


@register
class CreateAgent(Command):
    name = "create_agent"
    Payload = CreateAgentPayload
    Result = CreateAgentResult
    permission_roles = ADMIN

    @staticmethod
    def handle(payload: CreateAgentPayload, ctx: CommandContext) -> CreateAgentResult:
        # A name already used in the company is reported as `duplicate`.
        agent = Agent.objects.create(company_id=ctx.company_id, name=payload.name)
        return CreateAgentResult(agent_id=agent.id)

"""test_spend: a test-only command that moves money and inserts nothing.

No M0 command moves money, so this is what exercises the spend cap. It is
registered only when settings.TESTING is true, and is then the only valid
target for set_spend_cap.
"""

from uuid import UUID

from django.db import models
from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import ADMIN, Cents, Command, CommandPayload, register
from tenancy.models import Association

# The names below start with "Test", as the spec's naming rule makes them.
# `__test__ = False` keeps pytest from collecting them as test classes, here
# and in any test module that imports them.


class TestSpendPayload(CommandPayload):
    __test__ = False

    association_id: UUID
    amount_cents: Cents


class TestSpendResult(BaseModel):
    __test__ = False

    amount_cents: int


@register
class TestSpend(Command):
    __test__ = False

    name = "test_spend"
    Payload = TestSpendPayload
    Result = TestSpendResult
    permission_roles = ADMIN
    moves_money = True

    @staticmethod
    def amount_cents(payload: TestSpendPayload) -> int:
        return payload.amount_cents

    @staticmethod
    def references(
        payload: TestSpendPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Association, payload.association_id)]

    @staticmethod
    def association_of(payload: TestSpendPayload) -> UUID | None:
        return payload.association_id

    @staticmethod
    def handle(payload: TestSpendPayload, ctx: CommandContext) -> TestSpendResult:
        return TestSpendResult(amount_cents=payload.amount_cents)

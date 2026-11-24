"""create_vendor: add a contractor the company hires."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from actions.actor import CommandContext
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandPayload,
    Email,
    Text,
    register,
)
from tenancy.models import Vendor

Trade = Literal[
    "landscaping",
    "pool",
    "roofing",
    "plumbing",
    "electrical",
    "hvac",
    "painting",
    "paving",
    "pest_control",
    "janitorial",
    "tree_service",
    "general_handyman",
]


class CreateVendorPayload(CommandPayload):
    name: Text
    trade: Trade
    email: Email | None = None
    phone: Text | None = None


class CreateVendorResult(BaseModel):
    vendor_id: UUID


@register
class CreateVendor(Command):
    name = "create_vendor"
    Payload = CreateVendorPayload
    Result = CreateVendorResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    @staticmethod
    def handle(payload: CreateVendorPayload, ctx: CommandContext) -> CreateVendorResult:
        # A name already used in the company is reported as `duplicate`.
        vendor = Vendor.objects.create(
            company_id=ctx.company_id,
            name=payload.name,
            trade=payload.trade,
            email=payload.email,
            phone=payload.phone,
        )
        return CreateVendorResult(vendor_id=vendor.id)

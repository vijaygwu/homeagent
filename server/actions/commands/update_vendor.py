"""update_vendor: change a vendor's details or active flag."""

from typing import Self
from uuid import UUID

from django.db import models
from pydantic import BaseModel, StrictBool, model_validator
from pydantic_core import PydanticCustomError

from actions.actor import CommandContext
from actions.commands.create_vendor import Trade
from actions.registry import (
    ADMIN_MANAGER_ACCOUNTANT,
    Command,
    CommandPayload,
    Email,
    Text,
    register,
)
from tenancy.models import Vendor

_CHANGEABLE = ("name", "trade", "email", "phone", "is_active")


class UpdateVendorPayload(CommandPayload):
    vendor_id: UUID
    name: Text | None = None
    trade: Trade | None = None
    email: Email | None = None
    phone: Text | None = None
    is_active: StrictBool | None = None

    @model_validator(mode="after")
    def _changes_something(self) -> Self:
        if all(getattr(self, field) is None for field in _CHANGEABLE):
            raise PydanticCustomError(
                "no_changes", "needs at least one field besides vendor_id"
            )
        return self


class UpdateVendorResult(BaseModel):
    vendor_id: UUID


@register
class UpdateVendor(Command):
    name = "update_vendor"
    Payload = UpdateVendorPayload
    Result = UpdateVendorResult
    permission_roles = ADMIN_MANAGER_ACCOUNTANT

    @staticmethod
    def references(
        payload: UpdateVendorPayload,
    ) -> list[tuple[type[models.Model], UUID]]:
        return [(Vendor, payload.vendor_id)]

    @staticmethod
    def handle(payload: UpdateVendorPayload, ctx: CommandContext) -> UpdateVendorResult:
        # An omitted or null field is left unchanged, so M0 cannot clear an
        # email or phone. A rename to a name in use is reported as `duplicate`.
        changes = {
            field: getattr(payload, field)
            for field in _CHANGEABLE
            if getattr(payload, field) is not None
        }
        Vendor.objects.filter(pk=payload.vendor_id).update(**changes)
        return UpdateVendorResult(vendor_id=payload.vendor_id)

"""A vendor's invoice, handed to the action layer as the system
(docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The commands").

A vendor is no actor of a command: the system sends for it, and the payload
names its login, which is the session's and never the request body's. This
is the one module of the app that builds the system actor
(`SYSTEM_ACTOR_FILES` of actions/tests/test_permissions.py).
"""

from typing import Any
from uuid import UUID

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from vendorportal.models import VendorPortalUser


def submit(
    login: VendorPortalUser, fields: dict[str, Any], press_id: UUID
) -> CommandOutcome:
    """Send an invoice as the signed-in vendor. `press_id` is the page's
    own, made for one press: the same press sent twice sends one."""
    return execute(
        "submit_vendor_invoice",
        {**fields, "login_id": str(login.id)},
        f"vendor-submission:{login.id}:{press_id}",
        Actor.system(login.company_id),
    )

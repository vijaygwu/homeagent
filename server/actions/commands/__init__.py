"""The commands. Importing this package registers every one of them."""

from django.conf import settings

from actions.commands import (
    approve_proposal,
    assign_staff,
    create_agent,
    create_association,
    create_person,
    create_unit,
    create_vendor,
    reject_proposal,
    set_autonomy_level,
    set_board_seat,
    set_ownership,
    set_residency,
    set_spend_cap,
    update_vendor,
)

__all__ = [
    "approve_proposal",
    "assign_staff",
    "create_agent",
    "create_association",
    "create_person",
    "create_unit",
    "create_vendor",
    "reject_proposal",
    "set_autonomy_level",
    "set_board_seat",
    "set_ownership",
    "set_residency",
    "set_spend_cap",
    "update_vendor",
]

if settings.TESTING:
    # Test-only: the one command that moves money in M0.
    from actions.commands import test_spend

    __all__ += ["test_spend"]

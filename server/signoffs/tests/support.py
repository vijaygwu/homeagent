"""Test support for who checked and what was sent: the four commands and
their tables, payloads the commands accept, what the four tables hold, one
more staff member of a role, and the UTC day of a stored time.

Not a test module. Every name here is made up, and every address is at
example.com.
"""

import datetime
from typing import Any
from uuid import UUID

from django.db import connections

from actions.actor import Actor
from actions.tests.world import World
from agents.models import QuestionnaireAnswerSheet
from conftest import add_staff, executed, staff_actor
from packets.models import BoardPacket

SIGNOFF_TABLES = (
    "reconciliation_review",
    "packet_delivery",
    "packet_ratification",
    "answer_sheet_delivery",
)
REVIEW = "review_bank_reconciliation"
GIVEN = "record_packet_given"
RATIFIED = "record_packet_ratified"
SENT = "record_answer_sheet_sent"
# In the order of the tables.
COMMANDS = (REVIEW, GIVEN, RATIFIED, SENT)
# The key of each command's result.
RESULT_KEYS = {
    REVIEW: "review_id",
    GIVEN: "delivery_id",
    RATIFIED: "ratification_id",
    SENT: "delivery_id",
}
# The table each command writes its one row to.
TABLES = dict(zip(COMMANDS, SIGNOFF_TABLES, strict=True))
# The roles each command allows.
ROLES_OF = {
    REVIEW: frozenset({"admin", "manager", "accountant"}),
    GIVEN: frozenset({"admin", "manager", "accountant"}),
    RATIFIED: frozenset({"admin", "manager", "accountant"}),
    SENT: frozenset({"admin", "manager"}),
}
GIVEN_METHODS = ("email", "meeting", "portal", "paper")
SENT_METHODS = ("email", "lender_portal", "fax", "mail")
# A day no packet and no sheet of a test was made after: the last day a
# date can hold.
LAST_DAY = datetime.date(9999, 12, 31)


def run_sql(
    sql: str, params: list[Any] | None = None, using: str = "default"
) -> list[tuple[Any, ...]]:
    """Run one statement; return its rows, or [] if it returns none."""
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall()) if cursor.description else []


def signoff_rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    """Every row of each of the four tables visible to the company that is
    set, by id."""
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in SIGNOFF_TABLES
    }


def utc_day(moment: datetime.datetime) -> datetime.date:
    """The UTC day of a stored time."""
    return moment.astimezone(datetime.UTC).date()


def made_on(board_packet_id: UUID | str) -> datetime.date:
    """The UTC day a packet was made, read from its row."""
    return utc_day(
        BoardPacket.objects.values_list("created_at", flat=True).get(pk=board_packet_id)
    )


def finalized_on(answer_sheet_id: UUID | str) -> datetime.date:
    """The UTC day an answer sheet was finalized, read from its row."""
    return utc_day(
        QuestionnaireAnswerSheet.objects.values_list("created_at", flat=True).get(
            pk=answer_sheet_id
        )
    )


def _day(day: Any) -> Any:
    return day.isoformat() if isinstance(day, datetime.date) else day


def review_payload(reconciliation_id: UUID | str) -> dict[str, Any]:
    """A payload `review_bank_reconciliation` accepts."""
    return {"reconciliation_id": str(reconciliation_id)}


def given_payload(board_packet_id: UUID | str, **fields: Any) -> dict[str, Any]:
    """A payload `record_packet_given` accepts, on the day the packet was
    made unless the test gives another."""
    return {
        "board_packet_id": str(board_packet_id),
        "given_on": made_on(board_packet_id).isoformat(),
        "method": "email",
        "given_to": "The five directors",
        **{name: _day(value) for name, value in fields.items()},
    }


def ratified_payload(board_packet_id: UUID | str, **fields: Any) -> dict[str, Any]:
    """A payload `record_packet_ratified` accepts, on the day the packet
    was made unless the test gives another."""
    return {
        "board_packet_id": str(board_packet_id),
        "ratified_on": made_on(board_packet_id).isoformat(),
        **{name: _day(value) for name, value in fields.items()},
    }


def sent_payload(answer_sheet_id: UUID | str, **fields: Any) -> dict[str, Any]:
    """A payload `record_answer_sheet_sent` accepts, on the day the sheet
    was finalized unless the test gives another."""
    return {
        "answer_sheet_id": str(answer_sheet_id),
        "sent_on": finalized_on(answer_sheet_id).isoformat(),
        "method": "email",
        "sent_to": "Larkmoor Home Loans, lending@example.com",
        **{name: _day(value) for name, value in fields.items()},
    }


def review(actor: Actor, reconciliation_id: UUID | str) -> UUID:
    """Record a review that the test needs to succeed; returns its id."""
    return UUID(executed(REVIEW, review_payload(reconciliation_id), actor)["review_id"])


def one_more(world: World, role: str) -> tuple[Actor, UUID]:
    """One more staff member of a role in the world's company: the actor
    and the staff member's id."""
    staff_id, _ = add_staff(world.company.id, role)
    return staff_actor(staff_id), staff_id

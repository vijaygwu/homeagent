"""A bill's due day beside a replayed world, at small scale
(docs/specs/w1-when-it-is-due.md, W1-19 and W1-20): a replay of the world is
as it was, since `record_vendor_invoice` and its payload are; a due day
recorded for a replayed bill changes nothing a replay or a verifier reads;
and what the summary calls overdue is what the world's files give.

Every day here is a fixed day.
"""

import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import table_counts, table_rows
from conftest import ApiClient, executed
from ledger.commands.record_vendor_invoice import RecordVendorInvoicePayload
from ledger.models import VendorBill
from ledger.tests.actors import system_actor
from ledger.tests.books import run_sql
from tenancy.context import set_company
from world.tests.conftest import Written
from world.tests.loading import Json, Ran, read_id_map, read_world, run
from world.tests.replaying import (
    SET_UP_COMMANDS,
    close_month,
    loaded_dir,
    money_events,
    read_events,
    read_replay_report,
    reconcile_month,
    replay,
    verify_ledger,
)

# The monthly association of seed 1 at small scale.
MONTHLY = "assoc-001"
RECORD = "record_vendor_bill_due_day"
# The seven names a vendor's invoice is recorded with, written out here.
INVOICE_NAMES = (
    "association_id",
    "vendor_id",
    "invoice_number",
    "invoice_date",
    "amount_cents",
    "expense_account_id",
    "description",
)
# The terms a bill has when none were given, written out here and not
# taken from the rule: thirty days from the invoice day.
THIRTY_DAYS = datetime.timedelta(days=30)


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str) -> Path:
    """A folder of its own holding seed 1's small world and its events,
    loaded into a company of its own."""
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    return loaded_dir(world_dir, small_world)


def _ok(ran: Ran) -> str:
    assert ran.exit_code == 0, ran.output
    return ran.output


def _company(folder: Path) -> UUID:
    return UUID(read_id_map(folder)["company"])


def _association_id(folder: Path, key: str) -> UUID:
    return UUID(read_id_map(folder)["associations"][key])


def _due_days_held() -> int:
    ((held,),) = run_sql("SELECT count(*) FROM vendor_bill_due_day")
    return int(held)


# --- W1-19: a replay of the world is unchanged ---------------------------------------


@pytest.mark.django_db
def test_a_replay_is_as_it_was(folder: Path, small_world: Written) -> None:
    """protects=W1-19, due-day rule 2 and the money path: a bill's due day
    is no field of `record_vendor_invoice`, so every call the world's
    replay stored hashes as it did, and a due day recorded for a replayed
    bill changes nothing a replay or a verifier reads;
    fails_when=the dump of a `record_vendor_invoice` payload holds a name
    beside its seven; or, after a due day is recorded for a bill of a
    replayed association, the replay run again executes a command, fails
    to replay one or changes a row, or `verify_ledger` or
    `verify_statements` fails for that month;
    no_claim=seed 1 at small scale, one association and one month; that
    the command's file is as it was is read from the branch's diff, and
    agents/tests/test_inbox_by_hand.py holds it to a digest.
    """
    company_id = _company(folder)
    association_id = _association_id(folder, MONTHLY)

    # January replayed, its budget adopted, the month reconciled and
    # closed, as the demo's steps do.
    issued = SET_UP_COMMANDS + len(money_events(small_world.events, MONTHLY))
    first = _ok(replay(folder, MONTHLY))
    assert f"issued {issued} commands, executed {issued}, replayed 0" in first
    _ok(run("adopt_world_budget", folder, "--association", MONTHLY, "--year", "2025"))
    _ok(reconcile_month(folder, MONTHLY))
    _ok(close_month(folder, MONTHLY))

    # The payload of a vendor's invoice dumps exactly its seven names: no
    # field came to it for a due day. Read from a bill the replay stored.
    set_company(company_id)
    bills = list(
        VendorBill.objects.filter(association_id=association_id).order_by(
            "invoice_date", "id"
        )
    )
    invoices = [
        event
        for event in money_events(small_world.events, MONTHLY)
        if event["type"] == "vendor_invoice_received"
    ]
    assert len(bills) == len(invoices) >= 5
    bill = bills[0]
    dumped = RecordVendorInvoicePayload.model_validate(
        {
            "association_id": str(association_id),
            "vendor_id": str(bill.vendor_id),
            "invoice_number": bill.invoice_number,
            "invoice_date": bill.invoice_date.isoformat(),
            "amount_cents": bill.amount_cents,
            "expense_account_id": str(bill.expense_account_id),
            "description": bill.description,
        }
    ).model_dump(mode="json")
    assert tuple(dumped) == INVOICE_NAMES
    assert tuple(RecordVendorInvoicePayload.model_fields) == INVOICE_NAMES

    # A due day is recorded for that bill, fifteen days after its invoice
    # day: one row, one stored result and one audit entry, and no bill
    # changed.
    assert _due_days_held() == 0
    stored_bills = run_sql("SELECT * FROM vendor_bill ORDER BY id")
    counts = table_counts()
    due_date = bill.invoice_date + datetime.timedelta(days=15)
    executed(
        RECORD,
        {"bill_id": str(bill.id), "due_date": due_date.isoformat()},
        system_actor(company_id),
    )
    assert table_counts() == {
        **counts,
        "vendor_bill_due_day": 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    assert run_sql("SELECT * FROM vendor_bill ORDER BY id") == stored_bills

    # The replay run again executes no command and replays every one, and
    # no row of any table changes.
    counts, rows = table_counts(), table_rows()
    second = _ok(replay(folder, MONTHLY))
    assert (
        f"run 2 for {MONTHLY} through 2025-01-31 issued {issued} commands, "
        f"executed 0, replayed {issued}"
    ) in second
    set_company(company_id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert [
        (entry["run"], entry["commands_executed"], entry["commands_replayed"])
        for entry in read_replay_report(folder)
    ] == [(1, issued, 0), (2, 0, issued)]

    # Both verifiers hold for the month, the first also that the latest
    # replay executed nothing.
    checked = _ok(verify_ledger(folder, MONTHLY, "--expect-replay"))
    assert "FAILED" not in checked
    statements = _ok(
        run(
            "verify_statements", folder, "--association", MONTHLY, "--period", "2025-01"
        )
    )
    assert "FAILED" not in statements
    set_company(company_id)
    assert _due_days_held() == 1
    assert table_counts() == counts


# --- W1-20: the summary against the world's files -----------------------------------


def _waiting_by_the_files(events: list[Json], through: str) -> list[Json]:
    """The invoices of the monthly association dated on or before a day
    that have no payment dated on or before it, from the events alone."""
    paid = {
        (event["vendor"], event["invoice_number"])
        for event in events
        if event["type"] == "vendor_payment_issued"
        and event["association"] == MONTHLY
        and event["date"] <= through
    }
    return [
        event
        for event in events
        if event["type"] == "vendor_invoice_received"
        and event["association"] == MONTHLY
        and event["date"] <= through
        and (event["vendor"], event["invoice_number"]) not in paid
    ]


def _due_by_the_files(event: Json) -> str:
    """An invoice's due day with no day given: its day plus thirty."""
    return (datetime.date.fromisoformat(event["date"]) + THIRTY_DAYS).isoformat()


@pytest.mark.django_db
def test_what_is_overdue_is_what_the_worlds_files_give(
    folder: Path, staff_password: str
) -> None:
    """protects=W1-20 and due-day rule 5: with no due day recorded, the
    summary's figure of what is overdue is the bills of the world's files
    that wait and whose invoice day plus thirty is before the day handed
    in, and the list under `waiting` holds those first, by their days;
    fails_when=for one of three days the summary's count or sum differs
    from the invoices of `events.jsonl` that have no payment by the
    replay's day and whose day plus thirty is before it, a bill's due day
    in the list is not its invoice day plus thirty or reads as stored, the
    list under `waiting` holds other bills than the files give, a later
    due day stands before an earlier one, or the overdue bills do not
    stand first;
    no_claim=seed 1 at small scale, one association replayed through
    2025-02-28; the figures are worked out here from the events and from
    nothing the product answers.
    """
    through = "2025-02-28"
    _ok(replay(folder, MONTHLY, through=through))
    company_id = _company(folder)
    association_id = _association_id(folder, MONTHLY)
    world, ids = read_world(folder), read_id_map(folder)
    set_company(company_id)
    assert _due_days_held() == 0

    events = read_events(folder)
    waiting = _waiting_by_the_files(events, through)
    every = [
        event
        for event in events
        if event["type"] == "vendor_invoice_received"
        and event["association"] == MONTHLY
        and event["date"] <= through
    ]
    # Some are paid and some wait, or the figures would say little.
    assert 0 < len(waiting) < len(every)

    (admin,) = [row for row in world["staff"] if row["role"] == "admin"]
    client = ApiClient()
    assert client.login(admin["email"], staff_password).status_code == 200
    summary_url = f"/api/associations/{association_id}/bills/summary"
    list_url = f"/api/associations/{association_id}/bills"

    def overdue_by_the_files(on: str) -> list[Json]:
        return [event for event in waiting if _due_by_the_files(event) < on]

    counted = []
    for on in ("2025-03-01", "2025-03-15", "2025-04-30"):
        by_files = overdue_by_the_files(on)
        response = client.get(summary_url, {"on": on})
        assert response.status_code == 200, response.content
        body = response.json()
        assert body["overdue"] == {
            "count": len(by_files),
            "amount_cents": sum(event["amount_cents"] for event in by_files),
        }, on
        # What waits is every bill of the files that has no payment.
        assert body["waiting"] == {
            "count": len(waiting),
            "amount_cents": sum(event["amount_cents"] for event in waiting),
        }, on
        counted.append(len(by_files))
    # By the last day every bill that waits is overdue, and on the first
    # not every one: the three days tell bills apart.
    assert counted[2] == len(waiting)
    assert counted[0] < counted[2]
    assert counted == sorted(counted)

    # The list under `waiting`, all its pages together.
    items: list[Any] = []
    cursor = None
    for _ in range(50):
        query: dict[str, Any] = {"status": "waiting", "limit": 7}
        if cursor is not None:
            query["cursor"] = cursor
        response = client.get(list_url, query)
        assert response.status_code == 200, response.content
        page = response.json()
        items += page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    # Each bill of the files that waits, once, with its invoice day plus
    # thirty as its due day, which nobody gave.
    vendor_keys = {vendor_id: key for key, vendor_id in ids["vendors"].items()}
    assert sorted(
        (
            item["due_date"],
            vendor_keys[item["vendor"]["id"]],
            item["invoice_number"],
            item["invoice_date"],
            item["amount_cents"],
            item["due_stored"],
        )
        for item in items
    ) == sorted(
        (
            _due_by_the_files(event),
            event["vendor"],
            event["invoice_number"],
            event["date"],
            event["amount_cents"],
            False,
        )
        for event in waiting
    )
    # By their days: no later day before an earlier one.
    days = [item["due_date"] for item in items]
    assert days == sorted(_due_by_the_files(event) for event in waiting)
    assert len(set(days)) > 1
    # Those that are overdue stand first, for each of the three days.
    for on in ("2025-03-01", "2025-03-15", "2025-04-30"):
        by_files = overdue_by_the_files(on)
        first = items[: len(by_files)]
        assert sorted(
            (vendor_keys[item["vendor"]["id"]], item["invoice_number"])
            for item in first
        ) == sorted((event["vendor"], event["invoice_number"]) for event in by_files), (
            on
        )
        assert all(item["due_date"] < on for item in first), on
        assert all(item["due_date"] >= on for item in items[len(by_files) :]), on

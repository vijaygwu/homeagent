"""Runs one association's money events through the ledger's commands, and
closes a month for it.

`replay()` reads world.json, id-map.json and events.jsonl from a folder,
sets up the association's ledger, and issues one command per assessment,
owner payment, vendor invoice, approval of a bill and payment of a bill
dated on or before a day, in file order. An approval and a payment of a
bill run as the staff member the event names; everything else runs as the
system actor. The numbered comments are the steps of "Replay" in
docs/specs/m1-4-replay-close.md, as amended by "Replay, oracle and
`verify_ledger`" in docs/specs/m1-6-vendor-payments.md. It follows the
loader's conventions:

- every command carries an idempotency key built from the world's seed and
  scale, the command, the event's type and its `seq`, so a command that has
  already run returns its stored result and changes nothing, and a replay
  that stopped part way is finished by running it again;
- the event commands run in batches of one transaction each, so a failure
  rolls back its own batch and keeps the ones before it;
- the report is written through a `.tmp` sibling, and a crashed run writes
  none.

This module is also the one place outside the loader and the tests that
builds the system actor: `manage.py close_month` gets it here too.
"""

import itertools
import json
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from time import monotonic
from uuid import UUID

from django.db import transaction

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from ledger.models import Account, VendorBill
from tenancy.context import set_company
from world.generator import EVENTS_FILE, SIDE_FILES
from world.loader import (
    ID_MAP_FILE,
    Json,
    LoadError,
    read_id_map,
    read_world,
    write_json,
)

REPLAY_REPORT_FILE = SIDE_FILES[-1]
DEFAULT_BATCH_SIZE = 500
# Every association's ledger starts with the first month of the world.
FIRST_PERIOD = "2025-01"

# The command each money event is recorded with. Every other event type is
# counted and passed over.
EVENT_COMMANDS = {
    "assessment_due": "bill_assessment",
    "payment_received": "record_owner_payment",
    "vendor_invoice_received": "record_vendor_invoice",
    "vendor_bill_approved": "approve_vendor_bill",
    "vendor_payment_issued": "pay_vendor_bill",
}

# The events a staff member acts in, and the field that holds that member's
# key. Their commands run as that member, never as the system actor: who
# approved a bill and who paid it are part of what is recorded, and the two
# must differ.
EVENT_STAFF = {
    "vendor_bill_approved": "approved_by",
    "vendor_payment_issued": "paid_by",
}


class ReplayError(Exception):
    """The replay stopped for a reason the caller prints. `manage.py`
    exits 1."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def system_actor(company_id: UUID) -> Actor:
    """The system actor for a company: what the replay and `close_month`
    issue their commands as."""
    return Actor.system(company_id)


# Files


@dataclass(frozen=True)
class Target:
    """The association a run is about, as the three files describe it."""

    world: Json
    company_id: UUID
    association_key: str
    association_id: str
    # The association's object in world.json.
    association: Json
    id_map: Json


def read_target(folder: Path, association_key: str) -> Target:
    """world.json and id-map.json of `folder`, and the association in them.
    Raises ReplayError naming the file that is missing or does not parse,
    or the association that is not there."""
    try:
        world = read_world(folder)
        id_map = read_id_map(folder)
    except LoadError as exc:
        raise ReplayError(exc.reason) from exc
    if id_map is None:
        raise ReplayError(
            f"{folder / ID_MAP_FILE} does not exist; run load_world first"
        )
    association = next(
        (
            entry
            for entry in world.get("associations", [])
            if entry.get("key") == association_key
        ),
        None,
    )
    if association is None:
        raise ReplayError(f"{association_key} is not an association of this world")
    association_id = id_map.get("associations", {}).get(association_key)
    if association_id is None:
        raise ReplayError(
            f"{association_key} is not in {folder / ID_MAP_FILE}; run load_world first"
        )
    return Target(
        world=world,
        company_id=UUID(id_map["company"]),
        association_key=association_key,
        association_id=association_id,
        association=association,
        id_map=id_map,
    )


def read_replay_report(folder: Path) -> list[Json]:
    """The runs recorded in replay-report.json, oldest first; none when
    there is no such file. A file that is not a JSON array of objects raises
    ReplayError naming its path."""
    path = folder / REPLAY_REPORT_FILE
    if not path.exists():
        return []
    try:
        report = json.loads(path.read_bytes())
    except ValueError as exc:
        raise ReplayError(f"{path} does not parse: {exc}") from exc
    if not isinstance(report, list) or not all(
        isinstance(entry, dict) for entry in report
    ):
        raise ReplayError(f"{path} does not parse: it is not a JSON array of runs")
    return report


def association_events(
    path: Path, association_key: str, through: date
) -> Iterator[Json]:
    """The events of one association dated on or before `through`, in file
    order. The file is read line by line; a line that does not name the
    association is not parsed."""
    last_day = through.isoformat()
    with path.open(encoding="ascii") as file:
        for number, line in enumerate(file, start=1):
            # Cheaper than parsing some 200,000 lines to keep a few hundred:
            # an event of the association has its key in the line.
            if association_key not in line:
                continue
            try:
                event = json.loads(line)
            except ValueError as exc:
                raise ReplayError(
                    f"{path} does not parse at line {number}: {exc}"
                ) from exc
            # Dates are written YYYY-MM-DD, so they compare as text.
            if event["association"] == association_key and event["date"] <= last_day:
                yield event


# The commands


def idempotency_key(world: Json, command: str, entity: str) -> str:
    """`world:<seed>:<scale>:<command>:<entity>`. For an event the entity is
    `<event type>:<seq>`: `seq` starts again at 1 for each event type."""
    return f"world:{world['seed']}:{world['scale']}:{command}:{entity}"


def event_payload(event: Json, target: Target, accounts: dict[str, Account]) -> Json:
    """The payload of the command that records `event`, with every key of
    world.json replaced by its id."""
    ids = target.id_map
    kind = event["type"]
    if kind == "assessment_due":
        return {
            "unit_id": ids["units"][event["unit"]],
            "period_label": event["period"],
            "due_date": event["due_date"],
            "amount_cents": event["amount_cents"],
            "reserve_cents": event["reserve_cents"],
        }
    if kind == "payment_received":
        return {
            "unit_id": ids["units"][event["unit"]],
            "received_date": event["date"],
            "amount_cents": event["amount_cents"],
            "method": event["method"],
            "reference": None,
        }
    if kind == "vendor_invoice_received":
        # The invoice is coded by its trade. The invoice's weight stays behind.
        expense = accounts[f"expense_{event['trade']}"]
        # 4. The world says which fund pays; the chart must say the same.
        if event["fund"] != expense.fund.code:
            raise ReplayError(
                f"{kind} {event['seq']}: the event's fund is {event['fund']} and "
                f"the account {expense.role} is in the {expense.fund.code} fund"
            )
        return {
            "association_id": target.association_id,
            "vendor_id": ids["vendors"][event["vendor"]],
            "invoice_number": event["invoice_number"],
            "invoice_date": event["date"],
            "amount_cents": event["amount_cents"],
            "expense_account_id": str(expense.id),
            "description": event["description"],
        }
    if kind == "vendor_bill_approved":
        return {"bill_id": _bill_id(event, target), "approved_on": event["date"]}
    if kind == "vendor_payment_issued":
        # The event's `account` stays behind: the bill's own fund decides
        # which cash account pays. `verify_ledger` compares the two.
        return {
            "bill_id": _bill_id(event, target),
            "paid_date": event["date"],
            "amount_cents": event["amount_cents"],
            "method": event["method"],
            "check_number": event["check_number"],
            "reference": event["reference"],
        }
    raise ValueError(f"the replay issues no command for a {kind!r} event")


def _bill_id(event: Json, target: Target) -> str:
    """The id of the bill an approval or a payment is about: the one this
    association holds from the event's vendor under its invoice number.
    Raises ReplayError naming the event when there is none."""
    vendor_id = target.id_map.get("vendors", {}).get(event["vendor"])
    bill_id = (
        None
        if vendor_id is None
        else VendorBill.objects.filter(
            association_id=target.association_id,
            vendor_id=vendor_id,
            invoice_number=event["invoice_number"],
        )
        .values_list("id", flat=True)
        .first()
    )
    if bill_id is None:
        raise ReplayError(
            f"{event['type']} {event['seq']}: {target.association_key} has no bill "
            f"{event['invoice_number']} from {event['vendor']}"
        )
    return str(bill_id)


def event_actor(
    event: Json, target: Target, system: Actor, staff: dict[str, Actor]
) -> Actor:
    """Who the command that records `event` runs as: the staff member the
    event names for an approval or a payment of a bill, and `system` for
    everything else. `staff` keeps the actors already built, by staff key.
    Raises ReplayError naming the event when its staff key is not in
    id-map.json, or names no staff member."""
    field = EVENT_STAFF.get(event["type"])
    if field is None:
        return system
    key = event[field]
    if key not in staff:
        staff_id = target.id_map.get("staff", {}).get(key)
        if staff_id is None:
            raise ReplayError(
                f"{event['type']} {event['seq']}: the staff key {key} is not in "
                f"{ID_MAP_FILE}"
            )
        user = StaffUser.objects.filter(pk=staff_id).first()
        if user is None:
            raise ReplayError(
                f"{event['type']} {event['seq']}: {ID_MAP_FILE} gives {key} an id "
                "that is no staff member's"
            )
        staff[key] = Actor.for_staff(user)
    return staff[key]


def _ended(outcome: CommandOutcome) -> str:
    code = f" ({outcome.error_code})" if outcome.error_code else ""
    return f"ended {outcome.outcome}{code}"


def _set_up(target: Target, actor: Actor) -> tuple[CommandOutcome, dict[str, Account]]:
    """2. The association's ledger, in a transaction of its own, and its
    accounts by role."""
    association = target.association
    with transaction.atomic():
        set_company(target.company_id)
        outcome = execute(
            "set_up_ledger",
            {
                "association_id": target.association_id,
                "first_period": FIRST_PERIOD,
                "opening_operating_cash_cents": association[
                    "opening_operating_cash_cents"
                ],
                "opening_reserve_cash_cents": association["opening_reserve_cash_cents"],
            },
            idempotency_key(target.world, "set_up_ledger", target.association_key),
            actor,
        )
        if outcome.outcome != "executed":
            raise ReplayError(
                f"set_up_ledger: {target.association_key} {_ended(outcome)}"
            )
        accounts = {
            account.role: account
            for account in Account.objects.filter(
                association_id=target.association_id
            ).select_related("fund")
        }
    return outcome, accounts


def replay(
    folder: Path,
    association_key: str,
    through: date,
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> Json:
    """Record every money event of one association dated on or before
    `through`, or finish recording them. Returns the entry this run added
    to replay-report.json.

    Raises ReplayError when the replay cannot go on: a command that ends
    in anything but `executed`, an approval or a payment of a bill that is
    not recorded, or one by a staff key that is not in id-map.json. Nothing
    of the batch that failed is kept.
    """
    if batch_size < 1:
        raise ReplayError("the batch size must be at least 1")
    # 1. Read the files before anything changes: one that is missing or does
    # not parse stops the replay here.
    target = read_target(folder, association_key)
    report = read_replay_report(folder)
    events_path = folder / EVENTS_FILE
    if not events_path.exists():
        raise ReplayError(f"{events_path} does not exist; run generate_world first")
    actor = system_actor(target.company_id)
    staff: dict[str, Actor] = {}

    started = monotonic()
    # 2. The ledger. It counts as one command, outside the batches.
    set_up, accounts = _set_up(target, actor)
    issued = 1
    replayed = 1 if set_up.replayed else 0
    skipped = 0

    # 3. One command per money event, in file order, one batch per
    # transaction. A batch holds `batch_size` commands; events that take no
    # command are counted and take no place in one.
    def money_events() -> Iterator[Json]:
        nonlocal skipped
        for event in association_events(events_path, association_key, through):
            if event["type"] in EVENT_COMMANDS:
                yield event
            else:
                skipped += 1

    for batch in itertools.batched(money_events(), batch_size):
        with transaction.atomic():
            set_company(target.company_id)
            for event in batch:
                command = EVENT_COMMANDS[event["type"]]
                outcome = execute(
                    command,
                    event_payload(event, target, accounts),
                    idempotency_key(
                        target.world, command, f"{event['type']}:{event['seq']}"
                    ),
                    event_actor(event, target, actor, staff),
                )
                issued += 1
                # 5. Anything but `executed` stops the replay and rolls back
                # this batch.
                if outcome.outcome != "executed":
                    raise ReplayError(
                        f"{event['type']} {event['seq']}: {command} {_ended(outcome)}"
                    )
                if outcome.replayed:
                    replayed += 1
    elapsed = monotonic() - started

    # 6. This run's line in the report.
    entry = {
        "run": len(report) + 1,
        "association": association_key,
        "through": through.isoformat(),
        "commands_issued": issued,
        "commands_executed": issued - replayed,
        "commands_replayed": replayed,
        "events_skipped": skipped,
        "elapsed_seconds": round(elapsed, 3),
    }
    write_json(folder / REPLAY_REPORT_FILE, [*report, entry])
    return entry


def close_month(folder: Path, association_key: str, period: str) -> CommandOutcome:
    """Run close_period for one association of the world in `folder`, as the
    system actor. A call that has already succeeded is replayed and returns
    its stored result. Raises ReplayError when a file is missing or does not
    parse, or the association is not there."""
    target = read_target(folder, association_key)
    with transaction.atomic():
        set_company(target.company_id)
        return execute(
            "close_period",
            {"association_id": target.association_id, "period": period},
            idempotency_key(
                target.world, "close_period", f"{association_key}:{period}"
            ),
            system_actor(target.company_id),
        )

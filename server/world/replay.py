"""Runs one association's money events through the ledger's commands,
reconciles a month's bank statements for it, closes a month for it, opens
its next twelve months and closes a fiscal year for it.

`replay()` reads world.json, id-map.json and events.jsonl from a folder,
sets up the association's ledger, opens a bank account behind each of its
two cash accounts, and issues one command per assessment, owner payment,
vendor invoice, approval of a bill, payment of a bill and reserve transfer
dated on or before a day, in file order. An approval, a payment of a bill
and a transfer run as the staff member the event names; everything else
runs as the system actor. The numbered comments are the steps of "Replay"
in docs/specs/m1-4-replay-close.md, as amended by "Replay, oracle and
`verify_ledger`" in docs/specs/m1-6-vendor-payments.md and by "Replay,
`reconcile_month`, oracle and `verify_ledger`" in
docs/specs/m1-7-bank-reconciliation.md. It follows the loader's
conventions:

- every command carries an idempotency key built from the world's seed and
  scale, the command, the event's type and its `seq`, so a command that has
  already run returns its stored result and changes nothing, and a replay
  that stopped part way is finished by running it again;
- the event commands run in batches of one transaction each, so a failure
  rolls back its own batch and keeps the ones before it;
- the report is written through a `.tmp` sibling, and a crashed run writes
  none.

`reconcile_month()` takes in the month's two bank statements from the same
event file, matches them, records the fees and the interest on them, and
reconciles each account, one command per transaction.
`import_statements()` takes in the same two statements, under the same
keys, and stops there: the month is then left for the close desk
(docs/specs/m4-5-1-close-desk.md).

This module is also the one place outside the loader and the tests that
builds the system actor: `manage.py close_month`, `manage.py
reconcile_month`, `manage.py import_statements`, `manage.py
adopt_world_budget`, `manage.py open_year`,
`manage.py close_year` and `manage.py prove_years` get it here too. The
third runs `adopt_world_budget()`, which adopts the world's budget for one
year in one `adopt_budget` call and is no part of `replay()`. `open_year()`
and `close_year()` each run one command of the year end, `open_next_year`
and `close_fiscal_year`, as the system actor, as `close_month()` closes a
month: see "The world: replay, oracles and `verify_year_end`" in
docs/specs/m1-9-year-end.md.

Each function reads the files it needs from the folder. A caller that has
read them already, such as `manage.py prove_years`, which takes one
association through 24 months in one process, hands them over by keyword
instead: a `Target`, and for the two functions that read events.jsonl the
association's events as a list in file order. `replay()` also takes the
name of the report file it writes, so that two replays running at once
need never write one file. Called without those keywords, every function
behaves as it did before they existed.
"""

import calendar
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
from ledger.bank import figures, unmatched_line_count
from ledger.models import (
    Account,
    BankAccount,
    BankLine,
    BankMatch,
    BankStatement,
    JournalLine,
    VendorBill,
)
from tenancy.context import set_company
from world.budget import world_budget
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
    "reserve_transfer": "transfer_between_funds",
}

# The events a staff member acts in, and the field that holds that member's
# key. Their commands run as that member, never as the system actor: who
# approved a bill, who paid it and who moved money between the funds are
# part of what is recorded, and the approver and the payer must differ.
EVENT_STAFF = {
    "vendor_bill_approved": "approved_by",
    "vendor_payment_issued": "paid_by",
    "reserve_transfer": "made_by",
}

# The two bank accounts the set-up opens, in this order: the cash account
# each stands behind, the field of world.json that holds its opening cash,
# and its name. Both open on the first day of the ledger's first period.
BANK_ACCOUNTS = (
    ("operating_cash", "opening_operating_cash_cents", "Operating account"),
    ("reserve_cash", "opening_reserve_cash_cents", "Reserve account"),
)
# The commands of the set-up: the ledger and the two bank accounts.
SET_UP_COMMANDS = 1 + len(BANK_ACCOUNTS)
# The cash account behind each account the bank's events name.
BANK_CASH_ROLES = {"operating": "operating_cash", "reserve": "reserve_cash"}
# The kinds of bank line the books do not hold until they are recorded.
BANK_ITEM_KINDS = ("fee", "interest")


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


def read_replay_report(
    folder: Path, report_file: str | Path = REPLAY_REPORT_FILE
) -> list[Json]:
    """The runs recorded in replay-report.json, or in the report file named,
    oldest first; none when there is no such file. A file that is not a
    JSON array of objects raises ReplayError naming its path."""
    path = folder / report_file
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


def _events_through(
    events: list[Json] | None, path: Path, association_key: str, through: date
) -> Iterator[Json]:
    """The events of one association dated on or before `through`, in file
    order: from the list a caller has already read, or from the file."""
    if events is None:
        yield from association_events(path, association_key, through)
        return
    last_day = through.isoformat()
    for event in events:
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
    if kind == "reserve_transfer":
        return {
            "association_id": target.association_id,
            "transfer_date": event["date"],
            "amount_cents": event["amount_cents"],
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
    event names for an approval or a payment of a bill and for a reserve
    transfer, and `system` for everything else. `staff` keeps the actors
    already built, by staff key.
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


def _set_up(
    target: Target, actor: Actor
) -> tuple[list[CommandOutcome], dict[str, Account]]:
    """2. The association's ledger and, straight after it, a bank account
    behind each of its two cash accounts, opened on the ledger's first day
    with that fund's opening cash: three commands in one transaction of
    their own. Returns how each ended, and the ledger's accounts by role."""
    association = target.association
    outcomes = []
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
        outcomes.append(outcome)
        for role, opening_field, name in BANK_ACCOUNTS:
            outcome = execute(
                "open_bank_account",
                {
                    "association_id": target.association_id,
                    "account_role": role,
                    "name": name,
                    "opened_on": f"{FIRST_PERIOD}-01",
                    "opening_balance_cents": association[opening_field],
                },
                idempotency_key(
                    target.world,
                    "open_bank_account",
                    f"{target.association_key}:{role}",
                ),
                actor,
            )
            if outcome.outcome != "executed":
                raise ReplayError(
                    f"open_bank_account: {target.association_key} {role} "
                    f"{_ended(outcome)}"
                )
            outcomes.append(outcome)
        accounts = {
            account.role: account
            for account in Account.objects.filter(
                association_id=target.association_id
            ).select_related("fund")
        }
    return outcomes, accounts


def replay(
    folder: Path,
    association_key: str,
    through: date,
    batch_size: int = DEFAULT_BATCH_SIZE,
    *,
    report_file: str | Path = REPLAY_REPORT_FILE,
    target: Target | None = None,
    events: list[Json] | None = None,
) -> Json:
    """Record every money event of one association dated on or before
    `through`, or finish recording them. Returns the entry this run added
    to replay-report.json, or to the file `report_file` names inside the
    folder.

    `target` and `events` are what a caller has already read: the
    association as `read_target` gives it, and its events in file order,
    of any date. Without them the files are read here.

    Raises ReplayError when the replay cannot go on: a command that ends
    in anything but `executed`, an approval or a payment of a bill that is
    not recorded, or an approval, a payment or a transfer by a staff key
    that is not in id-map.json. Nothing of the batch that failed is kept.
    """
    if batch_size < 1:
        raise ReplayError("the batch size must be at least 1")
    # 1. Read the files before anything changes: one that is missing or does
    # not parse stops the replay here.
    if target is None:
        target = read_target(folder, association_key)
    report = read_replay_report(folder, report_file)
    events_path = folder / EVENTS_FILE
    if events is None and not events_path.exists():
        raise ReplayError(f"{events_path} does not exist; run generate_world first")
    actor = system_actor(target.company_id)
    staff: dict[str, Actor] = {}

    started = monotonic()
    # 2. The ledger and its two bank accounts. They count as three
    # commands, outside the batches.
    set_up, accounts = _set_up(target, actor)
    issued = len(set_up)
    replayed = sum(1 for outcome in set_up if outcome.replayed)
    skipped = 0

    # 3. One command per money event, in file order, one batch per
    # transaction. A batch holds `batch_size` commands; events that take no
    # command are counted and take no place in one.
    def money_events() -> Iterator[Json]:
        nonlocal skipped
        for event in _events_through(events, events_path, association_key, through):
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
    write_json(folder / report_file, [*report, entry])
    return entry


# Reconciling a month


@dataclass(frozen=True)
class Step:
    """One command of `reconcile_month`, as it ended, in words."""

    text: str
    # Whether the command ended `executed`, replayed or not.
    executed: bool
    # The command's name.
    command: str = ""
    # Whether the command was a replay: it returned a stored result and
    # changed nothing.
    replayed: bool = False
    # For a matching, the number of bank lines it matched; zero for every
    # other command.
    lines_matched: int = 0


def month_span(period: str) -> tuple[date, date]:
    """The first and last day of a month written YYYY-MM."""
    year, month = int(period[:4]), int(period[5:])
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _statement_payload(
    events: list[Json], account: str, period: str, bank_account_id: UUID
) -> Json | None:
    """The import_bank_statement payload for one account and month: the
    balances of its `bank_statement` event, and its `bank_transaction`
    events dated in the month, in file order. None when the file has no
    statement of that account for that month."""
    statement = next(
        (
            event
            for event in events
            if event["type"] == "bank_statement"
            and event["account"] == account
            and event["period"] == period
        ),
        None,
    )
    if statement is None:
        return None
    return {
        "bank_account_id": str(bank_account_id),
        "period": period,
        "opening_balance_cents": statement["opening_balance_cents"],
        "closing_balance_cents": statement["closing_balance_cents"],
        "lines": [
            {
                "posted_date": event["date"],
                "kind": event["kind"],
                "direction": event["direction"],
                "amount_cents": event["amount_cents"],
                "reference": event["reference"],
                "description": event["description"],
            }
            for event in events
            if event["type"] == "bank_transaction"
            and event["account"] == account
            and event["date"][:7] == period
        ],
    }


def reconcile_month(
    folder: Path,
    association_key: str,
    period: str,
    *,
    target: Target | None = None,
    events: list[Json] | None = None,
) -> list[Step]:
    """Reconcile one month of one association's two bank accounts, or
    finish reconciling it: for `operating` and then `reserve`, take in the
    month's statement, match it, record each fee and each interest line
    that has no match, and reconcile the account. Every command runs as the
    system actor in a transaction of its own. Returns how each ended, in
    order.

    The key of a matching ends with the number of journal lines on the cash
    account dated by the month's last day and the number of that account's
    journal lines that have a match, to any statement; the key of a
    reconciliation with what a reconciliation states: the number of the
    statement's lines that have no match, and the four figures of rule 9.
    Each is read just before its call. A stored result is therefore
    replayed only while the books are as they were: after a late entry or
    a new match the key is new and the command runs again.

    An account whose command does not end `executed` is left there, and
    the other account is still tried. Raises ReplayError when a file is
    missing or does not parse, the association is not there, an account
    has no bank account or the file no statement for the month.

    `target` and `events` are what a caller has already read, as `replay`
    takes them. Without them the files are read here.
    """
    if target is None:
        target = read_target(folder, association_key)
    events_path = folder / EVENTS_FILE
    if events is None and not events_path.exists():
        raise ReplayError(f"{events_path} does not exist; run generate_world first")
    first_day, last_day = month_span(period)
    events = [
        event
        for event in _events_through(events, events_path, association_key, last_day)
        if event["type"] in ("bank_statement", "bank_transaction")
        and event["date"] >= first_day.isoformat()
    ]
    actor = system_actor(target.company_id)
    steps: list[Step] = []

    def run(account: str, command: str, payload: Json, key_end: str) -> CommandOutcome:
        """One command, under the key `world:<seed>:<scale>:<command>:
        <association key>:<account>:<period>` followed by `key_end`."""
        return execute(
            command,
            payload,
            idempotency_key(
                target.world, command, f"{association_key}:{account}:{period}{key_end}"
            ),
            actor,
        )

    def say(
        account: str,
        command: str,
        outcome: CommandOutcome,
        about: str = "",
        after: str = "",
        lines_matched: int = 0,
    ) -> None:
        """Add the step of a command that ended: `about` names what it was
        run on, `after` is what it found or did, and `lines_matched` the
        number of bank lines a matching matched."""
        replayed = " (replayed)" if outcome.replayed else ""
        detail = f": {outcome.detail}" if outcome.detail else ""
        steps.append(
            Step(
                f"{association_key} {period} {account}: {command}{about} "
                f"{_ended(outcome)}{replayed}{detail}{after}",
                outcome.outcome == "executed",
                command=command,
                replayed=outcome.replayed,
                lines_matched=lines_matched,
            )
        )

    for account, cash_role in BANK_CASH_ROLES.items():
        with transaction.atomic():
            set_company(target.company_id)
            bank_account = BankAccount.objects.filter(
                association_id=target.association_id, cash_account__role=cash_role
            ).first()
        if bank_account is None:
            raise ReplayError(
                f"{association_key} has no bank account behind {cash_role}; run "
                "replay_events first"
            )
        payload = _statement_payload(events, account, period, bank_account.id)
        if payload is None:
            raise ReplayError(
                f"{events_path} has no bank_statement of {association_key} "
                f"{account} for {period}"
            )

        # 1. The statement, whole.
        with transaction.atomic():
            set_company(target.company_id)
            imported = run(account, "import_bank_statement", payload, "")
        if imported.outcome != "executed" or imported.result is None:
            say(account, "import_bank_statement", imported)
            continue
        say(
            account,
            "import_bank_statement",
            imported,
            after=f": {imported.result['line_count']} lines",
        )
        statement_id = imported.result["statement_id"]

        # 2. Match it. The key holds what a matching depends on: the cash
        # lines dated by the month's last day, and how many of the cash
        # account's lines have a match, to any statement.
        with transaction.atomic():
            set_company(target.company_id)
            cash_lines = JournalLine.objects.filter(
                association_id=target.association_id,
                account_id=bank_account.cash_account_id,
            )
            dated = cash_lines.filter(entry__entry_date__lte=last_day).count()
            matched = BankMatch.objects.filter(
                journal_line__account_id=bank_account.cash_account_id,
                association_id=target.association_id,
            ).count()
            matching = run(
                account,
                "match_bank_statement",
                {"statement_id": statement_id},
                f":{dated}:{matched}",
            )
        if matching.outcome != "executed" or matching.result is None:
            say(account, "match_bank_statement", matching)
            continue
        say(
            account,
            "match_bank_statement",
            matching,
            after=(
                f": matched {matching.result['matched']} lines, "
                f"{matching.result['unmatched']} left unmatched"
            ),
            lines_matched=matching.result["matched"],
        )

        # 3. Record each fee and each interest line that has no match. One
        # that has a match was recorded already, by this command or by a
        # person: that is finished work, and the line is passed over.
        with transaction.atomic():
            set_company(target.company_id)
            items = list(
                BankLine.objects.filter(
                    statement_id=statement_id,
                    kind__in=BANK_ITEM_KINDS,
                    bankmatch__isnull=True,
                )
                .order_by("line_no")
                .values_list("id", "line_no")
            )
        recorded = True
        for line_id, line_no in items:
            with transaction.atomic():
                set_company(target.company_id)
                outcome = run(
                    account,
                    "record_bank_item",
                    {"bank_line_id": str(line_id)},
                    f":{line_no}",
                )
            say(account, "record_bank_item", outcome, about=f" for line {line_no}")
            if outcome.outcome != "executed":
                recorded = False
                break
        if not recorded:
            continue

        # 4. Reconcile. The key holds what a reconciliation states.
        with transaction.atomic():
            set_company(target.company_id)
            statement = BankStatement.objects.get(pk=statement_id)
            unmatched = unmatched_line_count(statement.id)
            found = figures(
                UUID(target.association_id), bank_account.cash_account_id, last_day
            )
            four = (
                statement.closing_balance_cents,
                found.ledger_balance_cents,
                found.deposits_in_transit_cents,
                found.outstanding_payments_cents,
            )
            reconciled = run(
                account,
                "reconcile_bank_account",
                {"statement_id": statement_id},
                f":{unmatched}:" + ":".join(str(cents) for cents in four),
            )
        say(
            account,
            "reconcile_bank_account",
            reconciled,
            after=(
                f"; statement closing {four[0]} cents, books {four[1]}, deposits "
                f"in transit {four[2]}, outstanding payments {four[3]}"
            ),
        )
    return steps


def import_statements(
    folder: Path,
    association_key: str,
    period: str,
    *,
    target: Target | None = None,
    events: list[Json] | None = None,
) -> list[Step]:
    """Take in one month's two bank statements of one association, and
    nothing after it: for `operating` and then `reserve`, the
    `import_bank_statement` of `reconcile_month`, with the same payload and
    under the same key, as the system actor, in a transaction of its own.
    Returns how each ended, in order.

    It leaves a month whose statements are in and whose lines wait: what
    the close desk's agent then prepares (docs/specs/m4-5-1-close-desk.md).
    Run again it executes nothing, and `reconcile_month` run after it finds
    both statements as replays and goes on.

    Raises ReplayError where `reconcile_month` does: a file is missing or
    does not parse, the association is not there, an account has no bank
    account or the file no statement for the month. `target` and `events`
    are what a caller has already read, as `replay` takes them.
    """
    if target is None:
        target = read_target(folder, association_key)
    events_path = folder / EVENTS_FILE
    if events is None and not events_path.exists():
        raise ReplayError(f"{events_path} does not exist; run generate_world first")
    first_day, last_day = month_span(period)
    events = [
        event
        for event in _events_through(events, events_path, association_key, last_day)
        if event["type"] in ("bank_statement", "bank_transaction")
        and event["date"] >= first_day.isoformat()
    ]
    actor = system_actor(target.company_id)
    steps: list[Step] = []
    for account, cash_role in BANK_CASH_ROLES.items():
        with transaction.atomic():
            set_company(target.company_id)
            bank_account = BankAccount.objects.filter(
                association_id=target.association_id, cash_account__role=cash_role
            ).first()
        if bank_account is None:
            raise ReplayError(
                f"{association_key} has no bank account behind {cash_role}; run "
                "replay_events first"
            )
        payload = _statement_payload(events, account, period, bank_account.id)
        if payload is None:
            raise ReplayError(
                f"{events_path} has no bank_statement of {association_key} "
                f"{account} for {period}"
            )
        # The key `reconcile_month` gives the same command, so that the two
        # are one call: `world:<seed>:<scale>:import_bank_statement:
        # <association key>:<account>:<period>`.
        with transaction.atomic():
            set_company(target.company_id)
            imported = execute(
                "import_bank_statement",
                payload,
                idempotency_key(
                    target.world,
                    "import_bank_statement",
                    f"{association_key}:{account}:{period}",
                ),
                actor,
            )
        replayed = " (replayed)" if imported.replayed else ""
        detail = f": {imported.detail}" if imported.detail else ""
        lines = (
            f": {imported.result['line_count']} lines"
            if imported.outcome == "executed" and imported.result is not None
            else ""
        )
        steps.append(
            Step(
                f"{association_key} {period} {account}: import_bank_statement "
                f"{_ended(imported)}{replayed}{detail}{lines}",
                imported.outcome == "executed",
                command="import_bank_statement",
                replayed=imported.replayed,
            )
        )
    return steps


def close_month(
    folder: Path, association_key: str, period: str, *, target: Target | None = None
) -> CommandOutcome:
    """Run close_period for one association of the world in `folder`, as the
    system actor. A call that has already succeeded is replayed and returns
    its stored result. Raises ReplayError when a file is missing or does not
    parse, or the association is not there. `target` is the association as
    a caller has already read it; without it the files are read here."""
    if target is None:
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


def adopt_world_budget(
    folder: Path, association_key: str, year: int, *, target: Target | None = None
) -> CommandOutcome:
    """Run adopt_budget for one association of the world in `folder` and one
    year, as the system actor: the world's budget for that year, which
    `world.budget.world_budget` works out from world.json. The fiscal year
    starts in January and is adopted on its first day; the sixteen accounts
    are found by role and listed in account code order, each with twelve
    equal amounts, so that a second call carries the same payload. A call
    that has already succeeded is replayed and returns its stored result.

    It is a step of its own, like reconciling and closing a month, and no
    part of `replay()`: the replay's command counts do not include it.

    Raises ReplayError when a file is missing or does not parse, the
    association is not there, world.json holds no figures for that year, or
    the association's ledger lacks an account the budget names. `target` is
    the association as a caller has already read it; without it the files
    are read here.
    """
    if target is None:
        target = read_target(folder, association_key)
    try:
        monthly = world_budget(target.world, association_key, year)
    except KeyError as exc:
        raise ReplayError(
            f"world.json gives {association_key} no {exc.args[0]}: there is no "
            f"budget to work out for {year}"
        ) from exc
    with transaction.atomic():
        set_company(target.company_id)
        accounts = list(
            Account.objects.filter(
                association_id=target.association_id, role__in=list(monthly)
            ).order_by("code")
        )
        missing = sorted(set(monthly) - {account.role for account in accounts})
        if missing:
            raise ReplayError(
                f"{association_key} has no account with the role {missing[0]}; run "
                "replay_events first"
            )
        return execute(
            "adopt_budget",
            {
                "association_id": target.association_id,
                "first_month": f"{year:04d}-01",
                "adopted_on": f"{year:04d}-01-01",
                "lines": [
                    {
                        "account_id": str(account.id),
                        "monthly_cents": [monthly[account.role]] * 12,
                    }
                    for account in accounts
                ],
            },
            idempotency_key(target.world, "adopt_budget", f"{association_key}:{year}"),
            system_actor(target.company_id),
        )


def open_year(
    folder: Path,
    association_key: str,
    first_period: str,
    *,
    target: Target | None = None,
) -> CommandOutcome:
    """Run open_next_year for one association of the world in `folder`, as
    the system actor: the twelve months from `first_period`, written
    YYYY-MM, which must be the month after the ledger's last. A call that
    has already succeeded is replayed and returns its stored result.

    It is a step of its own, like closing a month, and no part of
    `replay()`. Raises ReplayError when a file is missing or does not
    parse, or the association is not there. `target` is the association as
    a caller has already read it; without it the files are read here."""
    if target is None:
        target = read_target(folder, association_key)
    with transaction.atomic():
        set_company(target.company_id)
        return execute(
            "open_next_year",
            {"association_id": target.association_id, "first_period": first_period},
            idempotency_key(
                target.world, "open_next_year", f"{association_key}:{first_period}"
            ),
            system_actor(target.company_id),
        )


def close_year(
    folder: Path, association_key: str, year: int, *, target: Target | None = None
) -> CommandOutcome:
    """Run close_fiscal_year for one association of the world in `folder`
    and the fiscal year that starts in January of `year`, as the system
    actor, as `close_month` closes a month. A call that has already
    succeeded is replayed and returns its stored result.

    Raises ReplayError when a file is missing or does not parse, or the
    association is not there. `target` is the association as a caller has
    already read it; without it the files are read here."""
    if target is None:
        target = read_target(folder, association_key)
    with transaction.atomic():
        set_company(target.company_id)
        return execute(
            "close_fiscal_year",
            {"association_id": target.association_id, "fiscal_year": f"{year:04d}-01"},
            idempotency_key(
                target.world, "close_fiscal_year", f"{association_key}:{year}"
            ),
            system_actor(target.company_id),
        )

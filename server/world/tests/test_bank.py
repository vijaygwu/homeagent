"""The world's bank (M1 child 5): each association's bank terms, the
approval, payment and clearing of every vendor invoice, the monthly move of
the reserve share, the bank's lines and statements, and proof that nothing
that existed before moved.

Every check on a generated world recomputes from world.json and
events.jsonl with arithmetic written out in this file. None of them calls
the generator's rules, and the numbers they use are the spec's, written out
here and not read from params.py. Dates are worked out with `date` and
`timedelta` here, where the generator counts days from 2025-01-01.

The checks take the invoices' plans as an argument, so that the same checks
run on seed 1, on any seed, on a world made poor on purpose and on the
hand-written association, whose plans are scripted.
"""

import copy
import hashlib
import json
import random
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from world import params
from world.generator import (
    EVENTS_FILE,
    WORLD_FILE,
    BillPlan,
    bill_payers,
    build_bank_events,
    day_offset,
    day_string,
    draw_bank_terms,
    draw_bill_plan,
    generate,
    month_label,
    monthly_interest,
)
from world.tests.conftest import Written, file_hashes
from world.tests.test_generator import SMALL_SEED_1_HASHES
from world.tests.test_generator_units import Scripted

Json = dict[str, Any]

# The two fields this child adds to every association.
BANK_KEYS = ("operating_bank_fee_cents", "reserve_interest_bps")
# The five event types it adds, and the fields each carries besides
# `association`, `date`, `seq` and `type`.
BANK_FIELDS = {
    "vendor_bill_approved": {"approved_by", "invoice_number", "vendor"},
    "vendor_payment_issued": {
        "account",
        "amount_cents",
        "check_number",
        "invoice_number",
        "method",
        "paid_by",
        "reference",
        "vendor",
    },
    "reserve_transfer": {"amount_cents", "made_by"},
    "bank_transaction": {
        "account",
        "amount_cents",
        "description",
        "direction",
        "kind",
        "reference",
    },
    "bank_statement": {
        "account",
        "closing_balance_cents",
        "line_count",
        "opening_balance_cents",
        "period",
    },
}
ACCOUNTS = ("operating", "reserve")
# The account and direction each kind of bank line may have. None is either
# account: a check or an ACH payment leaves the account it was written on.
LINE_KINDS: dict[str, list[tuple[str | None, str]]] = {
    "deposit": [("operating", "in")],
    "check": [(None, "out")],
    "ach": [(None, "out")],
    "transfer": [("operating", "out"), ("reserve", "in")],
    "fee": [("operating", "out")],
    "interest": [("reserve", "in")],
}
# Days from the day owners' payments are received to the day their deposit
# reaches the bank, by method.
DEPOSIT_LAG = {"ach": 1, "card": 2, "check": 2}
FIRST_CHECK = {"operating": 1001, "reserve": 5001}
FIRST_DAY = date(2025, 1, 1)
LAST_DAY = date(2026, 12, 31)

# SHA-256 of world.json and of events.jsonl for seed 1, as the generator
# wrote them before this child (main at f310090), by scale, and the number
# of events in each file.
BEFORE_BANK = {
    "full": (
        "c4a9cab4617f2fcda0b73c982a8ff59045c9dbc97078e52d9a161bffd59fb0dd",
        "a79cdcfda33cea47a98c494991bb6b2ad83fd12784021640a902f4e93a2f8fbc",
    ),
    "small": (
        "253e3c4018587b87b71e6edb6d0dcfb581b9143335d4f328abddcae8b4fe315b",
        "e5fdb951faabe5a7d068e6f8140b8dcef1b6fbb82eba2b6468cb580b005bccd1",
    ),
}
EVENTS_BEFORE_BANK = {"full": 209_245, "small": 9_413}
# The same two hashes after this child, as docs/specs/m1-5-world-bank.md
# gives them (L5-10).
AFTER_BANK = {
    "full": (
        "c9fa4b5dee1f41a96e95b036df9be540e551aa550ac059f8a330113ed0b95e33",
        "b4dc919288dc94e9e760320b11eb843a1a008865c6bf9204f4a609fe7a06336c",
    ),
    "small": (
        "b2d6231e98760927467777d5bd12929765287d62270cb636b8371acdf4bbb515",
        "c258cdfa430039730674cdc4b58c4a9f021fd3983cb53106ef935c3c4aba16d5",
    ),
}
# Seed 1 at full scale, from "What the founder should see" in the spec.
FULL_EVENT_COUNTS = {
    "assessment_due": 89_198,
    "payment_received": 87_217,
    "vendor_invoice_received": 24_480,
    "service_request": 7_200,
    "violation_observed": 650,
    "arc_request_submitted": 500,
    "vendor_bill_approved": 24_387,
    "vendor_payment_issued": 23_939,
    "reserve_transfer": 930,
    "bank_transaction": 52_210,
    "bank_statement": 2_400,
}
FULL_LINE_KINDS = {
    "deposit": 24_214,
    "ach": 14_399,
    "check": 9_337,
    "transfer": 1_860,
    "fee": 1_200,
    "interest": 1_200,
}
FULL_PAYMENT_METHODS = {"ach": 14_425, "check": 9_514}


@pytest.fixture(params=["full", "small"])
def written(
    request: pytest.FixtureRequest, full_world: Written, small_world: Written
) -> Written:
    """Seed 1 at full scale, then at small scale."""
    return full_world if request.param == "full" else small_world


# Reading the two files


def _canonical(value: Any) -> bytes:
    """`value` in the form the generator writes: sorted keys, compact
    separators, ASCII, one trailing newline."""
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return text.encode("ascii") + b"\n"


def _whole(value: Any) -> bool:
    """Whether `value` is an integer, and not a float or a boolean."""
    return type(value) is int


def _day(text: str) -> date:
    return date.fromisoformat(text)


def _month_end(day: date) -> bool:
    """Whether `day` is the last day of its month."""
    return (day + timedelta(days=1)).day == 1


def _of_type(events: list[Json], kind: str) -> list[Json]:
    """The events of one type, in seq order: the order they were made in."""
    found = [event for event in events if event["type"] == kind]
    return sorted(found, key=lambda event: event["seq"])


def _file_order(event: Json) -> tuple[str, str, str, int]:
    """The order of events.jsonl: date, type, association, seq."""
    return (event["date"], event["type"], event["association"], event["seq"])


def _payer_of(world: Json) -> dict[str, str]:
    """Who pays each association's bills: the accountants in key order,
    taken in turn, or the admins in a world with no accountant."""
    accountants = sorted(s["key"] for s in world["staff"] if s["role"] == "accountant")
    admins = sorted(s["key"] for s in world["staff"] if s["role"] == "admin")
    payers = accountants or admins
    return {
        association["key"]: payers[i % len(payers)]
        for i, association in enumerate(world["associations"])
    }


# The third stream, drawn a second time


@dataclass(frozen=True)
class Plan:
    """The five draws of one invoice, under the names the spec gives them,
    with the method already read from `m`."""

    a: int
    p: int
    method: str
    ca: int
    cc: int

    @property
    def clearing_days(self) -> int:
        """Days from the payment to its line at the bank."""
        return self.ca if self.method == "ach" else self.cc


Plans = dict[int, Plan]


def _draw_plans(bank: random.Random, events: list[Json]) -> Plans:
    """Five draws for each invoice in ascending seq, by invoice seq."""
    plans = {}
    for invoice in _of_type(events, "vendor_invoice_received"):
        a = bank.randrange(1, 6)
        p = bank.randrange(3, 26)
        m = bank.randrange(100)
        ca = bank.randrange(1, 3)
        cc = bank.randrange(3, 21)
        plans[invoice["seq"]] = Plan(a, p, "ach" if m < 60 else "check", ca, cc)
    return plans


def _own_stream(world: Json, events: list[Json]) -> tuple[dict[str, Json], Plans]:
    """What the test's own copy of the third stream gives: the two new
    fields of each association, by key, and each invoice's plan."""
    keys = [association["key"] for association in world["associations"]]
    assert keys == sorted(keys)
    bank = random.Random(world["seed"] + 2_000_003)
    terms = {}
    for key in keys:
        fee = 100 * bank.randrange(10, 36)
        bps = bank.randrange(50, 451)
        terms[key] = {"operating_bank_fee_cents": fee, "reserve_interest_bps": bps}
    return terms, _draw_plans(bank, events)


# The checks, shared by the seed 1 tests, the any-seed test, the poor world
# and the hand-written association. Each takes the world, its events in
# file order and the invoices' plans.


def _assert_terms(world: Json, terms: dict[str, Json]) -> None:
    """L5-3, first part: both new fields of every association are what the
    test's own copy of the stream gives."""
    for association in world["associations"]:
        found = {key: association[key] for key in BANK_KEYS}
        assert found == terms[association["key"]], association["key"]
        assert all(_whole(value) for value in found.values())


def _assert_plans_followed(world: Json, events: list[Json], plans: Plans) -> None:
    """L5-3: every approval is dated the invoice date plus `a`, by the
    association's assigned manager; every payment is dated `p` days after
    its approval, by the drawn method, from the invoice's fund, for the
    invoice's amount, by the association's payer; and a payment that
    reaches the bank by the last day has its line `ca` or `cc` days on."""
    manager_of = {
        row["association"]: row["staff"] for row in world["staff_assignments"]
    }
    payer_of = _payer_of(world)
    for association in world["associations"]:
        assert manager_of[association["key"]] != payer_of[association["key"]]
    invoices = _of_type(events, "vendor_invoice_received")
    invoice_of = {invoice["invoice_number"]: invoice for invoice in invoices}
    assert len(invoice_of) == len(invoices)

    approved_on: dict[str, date] = {}
    for approval in _of_type(events, "vendor_bill_approved"):
        invoice = invoice_of[approval["invoice_number"]]
        plan = plans[invoice["seq"]]
        assert approval["association"] == invoice["association"], approval
        assert approval["vendor"] == invoice["vendor"], approval
        approved = _day(invoice["date"]) + timedelta(days=plan.a)
        assert _day(approval["date"]) == approved, approval
        assert approval["approved_by"] == manager_of[invoice["association"]], approval
        approved_on[approval["invoice_number"]] = approved

    cleared_on: dict[tuple[str, str, str, str], list[date]] = {}
    for line in _of_type(events, "bank_transaction"):
        if line["kind"] in ("check", "ach"):
            key = (
                line["association"],
                line["account"],
                line["kind"],
                line["reference"],
            )
            cleared_on.setdefault(key, []).append(_day(line["date"]))
    for payment in _of_type(events, "vendor_payment_issued"):
        invoice = invoice_of[payment["invoice_number"]]
        plan = plans[invoice["seq"]]
        association = invoice["association"]
        assert payment["association"] == association, payment
        assert payment["vendor"] == invoice["vendor"], payment
        assert payment["invoice_number"] in approved_on, payment
        issued = approved_on[payment["invoice_number"]] + timedelta(days=plan.p)
        assert _day(payment["date"]) == issued, payment
        assert payment["method"] == plan.method, payment
        assert payment["account"] == invoice["fund"], payment
        assert payment["amount_cents"] == invoice["amount_cents"], payment
        assert payment["paid_by"] == payer_of[association], payment
        cleared = issued + timedelta(days=plan.clearing_days)
        if cleared <= LAST_DAY:
            reference = (
                payment["reference"]
                if plan.method == "ach"
                else str(payment["check_number"])
            )
            key = (association, invoice["fund"], plan.method, reference)
            assert cleared_on.get(key) == [cleared], payment


def _assert_one_approval_one_payment(
    world: Json, events: list[Json], plans: Plans
) -> None:
    """L5-4: an invoice has at most one approval and at most one payment, a
    payment only if it has an approval, and no approval exactly when its
    approval date falls after 2026-12-31."""
    approvals = Counter(
        e["invoice_number"] for e in events if e["type"] == "vendor_bill_approved"
    )
    payments = Counter(
        e["invoice_number"] for e in events if e["type"] == "vendor_payment_issued"
    )
    numbers = {}
    for invoice in _of_type(events, "vendor_invoice_received"):
        number = invoice["invoice_number"]
        numbers[number] = True
        assert approvals[number] <= 1, invoice
        assert payments[number] <= 1, invoice
        assert payments[number] <= approvals[number], invoice
        approved = _day(invoice["date"]) + timedelta(days=plans[invoice["seq"]].a)
        assert (approvals[number] == 0) == (approved > LAST_DAY), invoice
    # No approval or payment is for an invoice the file does not hold.
    assert all(number in numbers for number in approvals)
    assert all(number in numbers for number in payments)


def _assert_numbering(world: Json, events: list[Json], plans: Plans) -> None:
    """L5-5: taken in date order and then seq order, the checks of each
    association and account are numbered from 1001 or 5001 without a gap,
    and the ACH payments of each association ACH-000001 onward without a
    gap. A check has no reference and an ACH payment no check number."""
    payments = sorted(
        _of_type(events, "vendor_payment_issued"),
        key=lambda event: (event["date"], event["seq"]),
    )
    next_check: dict[tuple[str, str], int] = {}
    next_ach: dict[str, int] = {}
    for payment in payments:
        association, account = payment["association"], payment["account"]
        if payment["method"] == "check":
            number = next_check.get((association, account), FIRST_CHECK[account])
            assert _whole(payment["check_number"]), payment
            assert payment["check_number"] == number, payment
            assert payment["reference"] is None, payment
            next_check[(association, account)] = number + 1
        else:
            assert payment["method"] == "ach", payment
            number = next_ach.get(association, 1)
            assert payment["reference"] == f"ACH-{number:06d}", payment
            assert payment["check_number"] is None, payment
            next_ach[association] = number + 1


@dataclass
class Rewalk:
    """What walking the file by the spec's rules finds."""

    # Where the file breaks a rule of L5-6, and of L5-8.
    cash: list[str] = field(default_factory=list)
    month_end: list[str] = field(default_factory=list)
    # How often cash was short, by the test's own reckoning: invoices the
    # account could not cover on their day, 25ths on which less was moved
    # than was owed, and month ends on which the fee was not covered.
    unpaid_for_cash: int = 0
    short_transfers: int = 0
    skipped_fees: int = 0


def _note(faults: list[str], text: str) -> None:
    """Add a fault to a list. Once a balance is wrong, every later day is,
    so the first twenty are enough."""
    if len(faults) < 20:
        faults.append(text)


def _rewalk(world: Json, events: list[Json], plans: Plans) -> Rewalk:
    """Walk every association day by day, keeping `owed`, `available` and
    `at_bank` by the spec's rules, written out here a second time.

    The walk follows the file: whatever the file says was transferred, paid
    or put through the bank is applied. At each point where the rules
    decide something, what the file did is compared with what the rules
    give at that moment, and a difference is noted.
    """
    found = Rewalk()
    dated: dict[tuple[str, date], list[Json]] = {}
    for event in events:
        key = (event["association"], _day(event["date"]))
        dated.setdefault(key, []).append(event)
    payments: dict[str, list[Json]] = {}
    for payment in _of_type(events, "vendor_payment_issued"):
        payments.setdefault(payment["invoice_number"], []).append(payment)
    # Each invoice on the day its plan issues its payment, in ascending seq.
    to_pay: dict[tuple[str, date], list[Json]] = {}
    for invoice in _of_type(events, "vendor_invoice_received"):
        plan = plans[invoice["seq"]]
        issued = _day(invoice["date"]) + timedelta(days=plan.a + plan.p)
        if issued <= LAST_DAY:
            to_pay.setdefault((invoice["association"], issued), []).append(invoice)
        elif invoice["invoice_number"] in payments:
            _note(found.cash, f"{invoice['invoice_number']}: paid after the last day")
    for association in world["associations"]:
        _rewalk_association(found, association, dated, payments, to_pay)
    return found


def _rewalk_association(
    found: Rewalk,
    association: Json,
    dated: dict[tuple[str, date], list[Json]],
    payments: dict[str, list[Json]],
    to_pay: dict[tuple[str, date], list[Json]],
) -> None:
    """One association's 730 days: its events by day, the payments the file
    holds by invoice number, and its invoices by the day their plans pay
    them. What is found is added to `found`."""
    name = association["key"]
    fee = association["operating_bank_fee_cents"]
    bps = association["reserve_interest_bps"]
    available = {
        "operating": association["opening_operating_cash_cents"],
        "reserve": association["opening_reserve_cash_cents"],
    }
    at_bank = dict(available)
    owed = 0

    def floor(when: str) -> None:
        for label, balances in (("available", available), ("at_bank", at_bank)):
            for account, cents in balances.items():
                if cents < 0:
                    _note(found.cash, f"{when}: {label} {account} is {cents}")

    def put_through(line: Json) -> None:
        cents, account = line["amount_cents"], line["account"]
        at_bank[account] += cents if line["direction"] == "in" else -cents
        if line["kind"] == "deposit":
            available[account] += cents
        elif line["kind"] == "fee":
            available[account] -= cents

    day = FIRST_DAY
    while day <= LAST_DAY:
        when = f"{name} {day}"
        today = dated.get((name, day), [])

        # 1. Receipts: what is owed to the reserve rises as it is billed.
        owed += sum(e["reserve_cents"] for e in today if e["type"] == "assessment_due")

        # 2. Transfer: on the 25th, what is owed or what can be spared.
        moved = [e["amount_cents"] for e in today if e["type"] == "reserve_transfer"]
        due = min(owed, available["operating"]) if day.day == 25 else 0
        if day.day == 25 and due < owed:
            found.short_transfers += 1
        if moved != ([due] if due > 0 else []):
            _note(found.cash, f"{when}: transferred {moved}, the rule gives {due}")
        for cents in moved:
            available["operating"] -= cents
            available["reserve"] += cents
            owed -= cents
        floor(f"{when}, transfer")

        # 4. Payments: in ascending invoice seq, each only if covered.
        for invoice in to_pay.get((name, day), []):
            account, cents = invoice["fund"], invoice["amount_cents"]
            covered = available[account] >= cents
            paid = payments.get(invoice["invoice_number"], [])
            if not covered:
                found.unpaid_for_cash += 1
            if covered != (len(paid) > 0):
                _note(
                    found.cash,
                    f"{when}: {invoice['invoice_number']} for {cents} is "
                    f"{'paid' if paid else 'not paid'} with {available[account]} "
                    f"available in {account}",
                )
            for payment in paid:
                available[payment["account"]] -= payment["amount_cents"]
            floor(f"{when}, payment of {invoice['invoice_number']}")

        # 5. The bank's lines of the day, in the order they were made.
        lines = sorted(
            (e for e in today if e["type"] == "bank_transaction"),
            key=lambda event: event["seq"],
        )
        for line in lines:
            if line["kind"] not in ("fee", "interest"):
                put_through(line)
                floor(f"{when}, {line['kind']} {line['reference']}")

        # 6. Month end: the fee if covered, then interest if any.
        fees = [line for line in lines if line["kind"] == "fee"]
        charged = _month_end(day) and available["operating"] >= fee
        if _month_end(day) and not charged:
            found.skipped_fees += 1
        if [(f["account"], f["direction"], f["amount_cents"]) for f in fees] != (
            [("operating", "out", fee)] if charged else []
        ):
            _note(found.month_end, f"{when}: fee lines {fees}, charged is {charged}")
        for line in fees:
            put_through(line)
        floor(f"{when}, fee")

        credits = [line for line in lines if line["kind"] == "interest"]
        interest = at_bank["reserve"] * bps // 120_000 if _month_end(day) else 0
        if [(c["account"], c["direction"], c["amount_cents"]) for c in credits] != (
            [("reserve", "in", interest)] if interest > 0 else []
        ):
            _note(
                found.month_end,
                f"{when}: interest lines {credits}, the rule gives {interest}",
            )
        for line in credits:
            put_through(line)
        floor(f"{when}, interest")
        day += timedelta(days=1)


def _assert_cash(world: Json, events: list[Json], plans: Plans) -> None:
    """L5-6: one transfer on each 25th of min(owed, available) when that is
    above zero and none otherwise or on any other day; an invoice whose
    payment day is in the calendar is unpaid exactly when the account could
    not cover it; neither balance of either account goes below zero."""
    assert _rewalk(world, events, plans).cash == []


def _assert_month_end(world: Json, events: list[Json], plans: Plans) -> None:
    """L5-8: on each month's last day one fee on the operating account when
    it could be covered, and one interest line on the reserve account for
    the balance times the rate over 120,000, rounded down, when that is
    above zero; no fee or interest line on any other day or account."""
    assert _rewalk(world, events, plans).month_end == []


def _assert_bank_lines(world: Json, events: list[Json], plans: Plans) -> None:
    """L5-7: each deposit is the sum of the owners' payments its reference
    names, the method's lag after they were received, and each batch that
    arrives by the last day has exactly one; each vendor payment that
    arrives by the last day has exactly one check or ACH line with its
    amount, account and reference; each transfer has its two lines."""
    lines = _of_type(events, "bank_transaction")

    # Deposits.
    batches: Counter[tuple[str, str, str]] = Counter()
    for receipt in _of_type(events, "payment_received"):
        key = (receipt["association"], receipt["date"], receipt["method"])
        batches[key] += receipt["amount_cents"]
    deposited: Counter[tuple[str, str, str]] = Counter()
    for line in lines:
        if line["kind"] != "deposit":
            continue
        named = re.fullmatch(
            r"DEP-(ach|card|check)-(\d{4}-\d{2}-\d{2})", line["reference"]
        )
        assert named is not None, line
        method, received = named.group(1), named.group(2)
        key = (line["association"], received, method)
        assert key in batches, line
        assert line["amount_cents"] == batches[key], line
        arrives = _day(received) + timedelta(days=DEPOSIT_LAG[method])
        assert _day(line["date"]) == arrives, line
        assert (line["account"], line["direction"]) == ("operating", "in"), line
        assert line["description"] == (
            f"Deposit of {method} payments received {received}"
        ), line
        deposited[key] += 1
    for key in batches:
        arrives = _day(key[1]) + timedelta(days=DEPOSIT_LAG[key[2]])
        assert deposited[key] == (1 if arrives <= LAST_DAY else 0), key

    # Vendor payments.
    seq_of = {
        invoice["invoice_number"]: invoice["seq"]
        for invoice in _of_type(events, "vendor_invoice_received")
    }
    cleared: dict[tuple[str, str, str, str], list[Json]] = {}
    for line in lines:
        if line["kind"] in ("check", "ach"):
            key4 = (
                line["association"],
                line["account"],
                line["kind"],
                line["reference"],
            )
            cleared.setdefault(key4, []).append(line)
    for payment in _of_type(events, "vendor_payment_issued"):
        if payment["method"] == "check":
            reference = str(payment["check_number"])
            description = f"Check {reference}"
        else:
            reference = payment["reference"]
            description = f"ACH payment {reference}"
        key4 = (
            payment["association"],
            payment["account"],
            payment["method"],
            reference,
        )
        found = cleared.pop(key4, [])
        plan = plans[seq_of[payment["invoice_number"]]]
        arrives = _day(payment["date"]) + timedelta(days=plan.clearing_days)
        if arrives > LAST_DAY:
            assert found == [], payment
            continue
        assert len(found) == 1, payment
        assert _day(found[0]["date"]) == arrives, payment
        assert found[0]["amount_cents"] == payment["amount_cents"], payment
        assert found[0]["direction"] == "out", payment
        assert found[0]["description"] == description, payment
    # No check or ACH line is left that no payment accounts for.
    assert cleared == {}

    # Transfers.
    sides: dict[tuple[str, str], list[Json]] = {}
    for line in lines:
        if line["kind"] == "transfer":
            sides.setdefault((line["association"], line["date"]), []).append(line)
    for transfer in _of_type(events, "reserve_transfer"):
        found = sides.pop((transfer["association"], transfer["date"]), [])
        cents = transfer["amount_cents"]
        reference = f"TRF-{transfer['date'][:7]}"
        assert [
            (s["account"], s["direction"], s["amount_cents"], s["reference"])
            for s in found
        ] == [
            ("operating", "out", cents, reference),
            ("reserve", "in", cents, reference),
        ], transfer
        assert [s["description"] for s in found] == [
            "Transfer to reserve account",
            "Transfer from operating account",
        ], transfer
    assert sides == {}


def _assert_statements(world: Json, events: list[Json], plans: Plans) -> None:
    """L5-9: every association has 24 statements for each account, one a
    month on its last day; each opens with the closing balance of the month
    before, or with the opening cash; each closes with its opening balance
    plus the `in` lines less the `out` lines of its account and month, and
    counts them."""
    months = [f"{year}-{month:02d}" for year in (2025, 2026) for month in range(1, 13)]
    moved: Counter[tuple[str, str, str]] = Counter()
    counted: Counter[tuple[str, str, str]] = Counter()
    for line in _of_type(events, "bank_transaction"):
        key = (line["association"], line["account"], line["date"][:7])
        sign = 1 if line["direction"] == "in" else -1
        moved[key] += sign * line["amount_cents"]
        counted[key] += 1
    statements: dict[tuple[str, str], list[Json]] = {}
    for statement in _of_type(events, "bank_statement"):
        key2 = (statement["association"], statement["account"])
        statements.setdefault(key2, []).append(statement)
    assert len(statements) == 2 * len(world["associations"])
    for association in world["associations"]:
        name = association["key"]
        for account in ACCOUNTS:
            mine = statements.get((name, account), [])
            assert [s["period"] for s in mine] == months, (name, account)
            balance = association[f"opening_{account}_cash_cents"]
            for statement in mine:
                period = statement["period"]
                assert _month_end(_day(statement["date"])), statement
                assert statement["date"][:7] == period, statement
                assert statement["opening_balance_cents"] == balance, statement
                balance += moved[(name, account, period)]
                assert statement["closing_balance_cents"] == balance, statement
                assert statement["line_count"] == counted[(name, account, period)]


def _assert_values(world: Json, events: list[Json], plans: Plans) -> None:
    """What the spec's table of new events says of each field: exactly the
    listed fields, none of `fund`, `weight`, `reserve_cents` or `unit`,
    whole amounts above zero, the listed accounts, methods, directions and
    kinds, staff who exist, dates inside the calendar, and a `seq` that
    counts each type from 1 in the order the walk makes its events."""
    role_of = {staff["key"]: staff["role"] for staff in world["staff"]}
    payer_of = _payer_of(world)
    made: dict[str, list[Json]] = {kind: [] for kind in BANK_FIELDS}
    for event in events:
        kind = event["type"]
        if kind not in BANK_FIELDS:
            continue
        made[kind].append(event)
        base = {"association", "date", "seq", "type"}
        assert set(event) == BANK_FIELDS[kind] | base, event
        assert FIRST_DAY <= _day(event["date"]) <= LAST_DAY, event
        if kind == "vendor_bill_approved":
            approver = role_of.get(event["approved_by"])
            assert approver in ("admin", "manager", "accountant"), event
        elif kind == "vendor_payment_issued":
            assert event["account"] in ACCOUNTS, event
            assert event["method"] in ("ach", "check"), event
            assert _whole(event["amount_cents"]) and event["amount_cents"] > 0, event
            assert role_of.get(event["paid_by"]) in ("admin", "accountant"), event
        elif kind == "reserve_transfer":
            assert _whole(event["amount_cents"]) and event["amount_cents"] > 0, event
            assert event["made_by"] == payer_of[event["association"]], event
        elif kind == "bank_transaction":
            assert _whole(event["amount_cents"]) and event["amount_cents"] > 0, event
            assert event["account"] in ACCOUNTS, event
            assert event["kind"] in LINE_KINDS, event
            allowed = LINE_KINDS[event["kind"]]
            assert (event["account"], event["direction"]) in allowed or (
                None,
                event["direction"],
            ) in allowed, event
            for text in (event["reference"], event["description"]):
                assert isinstance(text, str) and text == text.strip() != "", event
        else:
            assert event["account"] in ACCOUNTS, event
            assert re.fullmatch(r"202[56]-(0[1-9]|1[0-2])", event["period"]), event
            for name in ("opening_balance_cents", "closing_balance_cents"):
                assert _whole(event[name]) and event[name] >= 0, event
            assert _whole(event["line_count"]) and event["line_count"] >= 0, event
    for kind, found in made.items():
        in_seq = sorted(found, key=lambda event: event["seq"])
        assert [e["seq"] for e in in_seq] == list(range(1, len(found) + 1)), kind
        # The walk takes one association at a time, and each day by day.
        walked = [(e["association"], e["date"]) for e in in_seq]
        assert walked == sorted(walked), kind


Check = Callable[[Json, list[Json], Plans], None]
CHECKS: dict[str, Check] = {
    "plans": _assert_plans_followed,
    "one_each": _assert_one_approval_one_payment,
    "numbering": _assert_numbering,
    "cash": _assert_cash,
    "lines": _assert_bank_lines,
    "month_end": _assert_month_end,
    "statements": _assert_statements,
    "values": _assert_values,
}


# Seed 1 at full and small scale: nothing that existed moved (L5-1, L5-2)


def test_entities_unchanged_by_bank(written: Written) -> None:
    """protects=every entity of the world is as it was;
    fails_when=`world.json` without the two new keys hashes differently from
    the recorded value, at either scale;
    no_claim=seed 1 only.
    """
    world = json.loads((written.folder / WORLD_FILE).read_bytes())
    for association in world["associations"]:
        for key in BANK_KEYS:
            del association[key]
    digest = hashlib.sha256(_canonical(world)).hexdigest()
    assert digest == BEFORE_BANK[world["scale"]][0]


def test_events_unchanged_by_bank(written: Written) -> None:
    """protects=every event that existed before this child is as it was;
    fails_when=the file without the five new types is not byte-identical to
    the file generated before this child, at either scale;
    no_claim=seed 1 only.
    """
    lines = (written.folder / EVENTS_FILE).read_bytes().split(b"\n")
    # The file ends with a newline, so the last piece is empty.
    assert lines.pop() == b""
    digest = hashlib.sha256()
    kept = 0
    for line in lines:
        if json.loads(line)["type"] in BANK_FIELDS:
            continue
        # The line's own bytes: nothing is parsed and written again.
        digest.update(line + b"\n")
        kept += 1
    scale = written.world["scale"]
    assert digest.hexdigest() == BEFORE_BANK[scale][1]
    assert kept == EVENTS_BEFORE_BANK[scale]
    assert len(lines) > kept


# Seed 1 at full and small scale: the bank's rules (L5-3 to L5-9)


def test_bank_plans_follow_the_draws(written: Written) -> None:
    """protects=each bill is approved, paid and cleared on the days the
    third stream gives, by the right people;
    fails_when=any date, method, account, amount or staff key differs from
    the value the test derives from its own copy of the stream;
    no_claim=seed 1, both scales; the test repeats the draw order, so a
    change of order in both places would agree.
    """
    assert written.world["seed"] == 1
    terms, plans = _own_stream(written.world, written.events)
    _assert_terms(written.world, terms)
    _assert_plans_followed(written.world, written.events, plans)


def test_every_invoice_has_at_most_one_approval_and_payment(written: Written) -> None:
    """For seed 1 at both scales, an invoice is approved at most once and
    paid at most once, paid only if approved, and left unapproved exactly
    when its approval would fall after 2026-12-31 (L5-4)."""
    _, plans = _own_stream(written.world, written.events)
    _assert_one_approval_one_payment(written.world, written.events, plans)


def test_checks_and_ach_payments_are_numbered_without_a_gap(written: Written) -> None:
    """For seed 1 at both scales, each account's checks count up from 1001
    or 5001 and each association's ACH payments from ACH-000001, in the
    order they were issued (L5-5)."""
    _, plans = _own_stream(written.world, written.events)
    _assert_numbering(written.world, written.events, plans)


def test_cash_never_runs_out(written: Written) -> None:
    """protects=no payment, transfer or fee is made that the account cannot
    cover, and the bank never shows a negative balance;
    fails_when=`available` or `at_bank` goes below zero, a transfer differs
    from `min(owed, available)`, or an invoice goes unpaid for any reason
    but lack of cash or the end of the world;
    no_claim=the availability rule itself is written out a second time in
    the test.
    """
    _, plans = _own_stream(written.world, written.events)
    _assert_cash(written.world, written.events, plans)


def test_bank_lines_match_what_happened(written: Written) -> None:
    """protects=the bank shows each deposit, payment and transfer once, for
    the right amount, on the right day;
    fails_when=a batch, a payment or a transfer has no line, two lines, or a
    line of another amount or date;
    no_claim=says nothing about how a real bank groups deposits.
    """
    _, plans = _own_stream(written.world, written.events)
    _assert_bank_lines(written.world, written.events, plans)


def test_fees_and_interest_follow_the_month_end_rules(written: Written) -> None:
    """For seed 1 at both scales, each month end has the fee when the
    operating account covers it and the interest the reserve balance earns,
    rounded down, and no other day or account has either (L5-8)."""
    _, plans = _own_stream(written.world, written.events)
    _assert_month_end(written.world, written.events, plans)


def test_statements_add_up(written: Written) -> None:
    """protects=each month's statement continues from the last and adds up;
    fails_when=an opening balance differs from the previous closing balance,
    or a closing balance or line count differs from the lines;
    no_claim=24 months, two accounts per association.
    """
    _, plans = _own_stream(written.world, written.events)
    _assert_statements(written.world, written.events, plans)


def test_bank_events_hold_only_the_specified_values(written: Written) -> None:
    """For seed 1 at both scales, each new event has exactly its type's
    fields, values from the lists the spec gives, a date inside the
    calendar, and a seq that counts its type in the order of the walk."""
    _, plans = _own_stream(written.world, written.events)
    _assert_values(written.world, written.events, plans)


# Seed 1: the figures the spec quotes (L5-10, L5-11)


def test_world_bank_figures_for_seed_1(
    full_world: Written, small_world: Written
) -> None:
    """protects=the world the ledger children are tested against is the one
    their specs quote;
    fails_when=a count, a hash or a figure of `assoc-001` differs from the
    value written in this spec;
    no_claim=seed 1 only; the values come from a prototype of this spec.
    """
    world, events = full_world.world, full_world.events

    # L5-10: the files, and the counts by type, by method and by line kind.
    assert file_hashes(full_world.folder) == AFTER_BANK["full"]
    assert file_hashes(small_world.folder) == AFTER_BANK["small"]
    assert SMALL_SEED_1_HASHES == AFTER_BANK["small"]
    assert len(events) == 313_111
    assert Counter(event["type"] for event in events) == FULL_EVENT_COUNTS
    lines = _of_type(events, "bank_transaction")
    assert Counter(line["kind"] for line in lines) == FULL_LINE_KINDS
    payments = _of_type(events, "vendor_payment_issued")
    assert Counter(p["method"] for p in payments) == FULL_PAYMENT_METHODS

    # 93 invoices are never approved and 541 never paid, every one because
    # the date would fall after 2026-12-31.
    _, plans = _own_stream(world, events)
    invoices = _of_type(events, "vendor_invoice_received")
    approval_too_late = payment_too_late = 0
    for invoice in invoices:
        plan = plans[invoice["seq"]]
        approved = _day(invoice["date"]) + timedelta(days=plan.a)
        approval_too_late += approved > LAST_DAY
        payment_too_late += approved + timedelta(days=plan.p) > LAST_DAY
    assert approval_too_late == 93
    assert payment_too_late == 541
    assert len(invoices) - len(_of_type(events, "vendor_bill_approved")) == 93
    assert len(invoices) - len(payments) == 541
    # No invoice goes unpaid for lack of cash, no transfer is smaller than
    # what is owed, and no fee is skipped.
    walked = _rewalk(world, events, plans)
    assert walked.unpaid_for_cash == 0
    assert walked.short_transfers == 0
    assert walked.skipped_fees == 0

    # L5-11: assoc-001, January and February 2025. Fee 25.00 a month,
    # interest 3.76% a year.
    association = world["associations"][0]
    assert association["key"] == "assoc-001"
    assert association["operating_bank_fee_cents"] == 2_500
    assert association["reserve_interest_bps"] == 376

    def figures(month: str) -> Json:
        """What the file holds for assoc-001 in one month."""
        mine = [
            event
            for event in events
            if event["association"] == "assoc-001" and event["date"][:7] == month
        ]
        paid = [e for e in mine if e["type"] == "vendor_payment_issued"]
        statement = {
            e["account"]: (
                e["opening_balance_cents"],
                e["closing_balance_cents"],
                e["line_count"],
            )
            for e in mine
            if e["type"] == "bank_statement"
        }
        return {
            "approved": sum(1 for e in mine if e["type"] == "vendor_bill_approved"),
            "paid": len(paid),
            "paid_from": {
                account: (
                    sum(1 for e in paid if e["account"] == account),
                    sum(e["amount_cents"] for e in paid if e["account"] == account),
                )
                for account in ACCOUNTS
            },
            "transfers": [
                (e["date"], e["amount_cents"])
                for e in mine
                if e["type"] == "reserve_transfer"
            ],
            "statement": statement,
            "interest": [
                e["amount_cents"]
                for e in mine
                if e["type"] == "bank_transaction" and e["kind"] == "interest"
            ],
        }

    january = figures("2025-01")
    assert january["approved"] == 37
    assert january["paid"] == 21
    assert january["paid_from"] == {
        "operating": (19, 2_657_966),
        "reserve": (2, 1_783_906),
    }
    assert january["transfers"] == [("2025-01-25", 2_359_600)]
    assert january["statement"] == {
        "operating": (14_157_600, 25_323_637, 56),
        "reserve": (80_226_400, 81_468_842, 3),
    }
    assert january["interest"] == [254_471]

    february = figures("2025-02")
    assert february["approved"] == 46
    assert february["paid"] == 38
    assert february["transfers"] == [("2025-02-25", 2_359_600)]
    assert february["statement"] == {
        "operating": (25_323_637, 26_327_634, 78),
        "reserve": (81_468_842, 83_677_535, 3),
    }
    assert february["interest"] == [261_370]


# Any seed


@settings(max_examples=20, deadline=None)
@given(seed=st.integers(min_value=0, max_value=2**32 - 1))
def test_bank_rules_hold_for_any_seed(seed: int) -> None:
    """For 20 random seeds at small scale: the association fields and the
    plans follow the draws, every invoice has at most one approval and one
    payment, the numbering has no gap, cash never runs out, the bank's
    lines match what happened, month ends follow their rules and the
    statements add up (L5-3 to L5-9)."""
    world, events = generate(seed, "small")
    terms, plans = _own_stream(world, events)
    _assert_terms(world, terms)
    for check in CHECKS.values():
        check(world, events, plans)


# A world made poor on purpose

# Seed 1 never runs short of cash, so its tests never meet the rules for an
# invoice that cannot be paid, a transfer of less than is owed or a fee that
# is skipped. This world does: nothing in the bank on the first day, and
# only one owner's payment in three ever arrives.
POOR_STREAM_SEED = 20_251_125


@pytest.fixture(scope="module")
def poor_world(small_world: Written) -> tuple[Json, list[Json], Plans]:
    """Seed 1 at small scale with no opening cash and two owners' payments
    in three taken out, walked again from a stream of its own. Returns the
    world, its events in file order and the invoices' plans."""
    world = copy.deepcopy(small_world.world)
    for association in world["associations"]:
        association["opening_operating_cash_cents"] = 0
        association["opening_reserve_cash_cents"] = 0
    older = [
        copy.deepcopy(event)
        for event in small_world.events
        if event["type"] not in BANK_FIELDS
        and not (event["type"] == "payment_received" and event["seq"] % 3 != 0)
    ]
    made = build_bank_events(random.Random(POOR_STREAM_SEED), world, older)
    events = sorted(older + made, key=_file_order)
    return world, events, _draw_plans(random.Random(POOR_STREAM_SEED), events)


def test_bank_rules_hold_when_cash_is_short(
    poor_world: tuple[Json, list[Json], Plans],
) -> None:
    """In a world with too little cash, invoices go unpaid, transfers fall
    short and fees are skipped, and every rule of L5-3 to L5-9 still holds:
    in particular nothing is paid, moved or charged that cash does not
    cover."""
    world, events, plans = poor_world
    walked = _rewalk(world, events, plans)
    assert walked.unpaid_for_cash > 0
    assert walked.short_transfers > 0
    assert walked.skipped_fees > 0
    for check in CHECKS.values():
        check(world, events, plans)
    # Short of cash, but not of everything: some invoices are still paid,
    # some transfers still made and some fees still charged.
    assert _of_type(events, "vendor_payment_issued")
    assert _of_type(events, "reserve_transfer")
    assert any(line["kind"] == "fee" for line in _of_type(events, "bank_transaction"))


# The walk on a hand-written association

# One association of two units, each billed 300.00 a month of which 60.00 is
# for the reserve. It opens with 500.00 in the operating account and
# 10,000.00 in the reserve account, pays the bank 15.00 a month and earns
# 2.50% a year on the reserve account.
HAND_WORLD: Json = {
    "staff": [
        {"key": "staff-admin", "email": "admin@example.com", "role": "admin"},
        {"key": "staff-manager-1", "email": "manager1@example.com", "role": "manager"},
        {
            "key": "staff-accountant-2",
            "email": "accountant2@example.com",
            "role": "accountant",
        },
        {
            "key": "staff-accountant-1",
            "email": "accountant1@example.com",
            "role": "accountant",
        },
    ],
    "associations": [
        {
            "key": "assoc-001",
            "opening_operating_cash_cents": 50_000,
            "opening_reserve_cash_cents": 1_000_000,
            "operating_bank_fee_cents": 1_500,
            "reserve_interest_bps": 250,
        }
    ],
    "staff_assignments": [{"association": "assoc-001", "staff": "staff-manager-1"}],
}


def _assessment(seq: int, unit: int, day: str) -> Json:
    return {
        "type": "assessment_due",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "unit": f"unit-001-000{unit}",
        "due_date": day,
        "period": day[:7],
        "amount_cents": 30_000,
        "reserve_cents": 6_000,
    }


def _receipt(seq: int, unit: int, day: str, method: str, period: str) -> Json:
    return {
        "type": "payment_received",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "unit": f"unit-001-000{unit}",
        "amount_cents": 30_000,
        "method": method,
        "applies_to_period": period,
    }


def _invoice(seq: int, day: str, number: str, fund: str, cents: int) -> Json:
    return {
        "type": "vendor_invoice_received",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "vendor": number[4:14],
        "invoice_number": number,
        "trade": "roofing" if fund == "reserve" else "landscaping",
        "fund": fund,
        "weight": 200_000,
        "amount_cents": cents,
        "description": "Work done.",
    }


# The older events, deliberately not in seq order: the walk must take the
# invoices in ascending seq whatever order it is handed them in.
HAND_OLDER: list[Json] = [
    _invoice(9, "2025-02-27", "INV-vendor-003-00003", "reserve", 90_000),
    _invoice(8, "2025-02-26", "INV-vendor-002-00003", "operating", 5_000),
    _invoice(7, "2025-02-20", "INV-vendor-001-00003", "operating", 10_000),
    _invoice(6, "2025-02-10", "INV-vendor-002-00002", "operating", 30_000),
    _invoice(5, "2025-02-03", "INV-vendor-003-00002", "reserve", 40_000),
    _invoice(4, "2025-02-01", "INV-vendor-001-00002", "operating", 20_000),
    _invoice(3, "2025-01-28", "INV-vendor-003-00001", "reserve", 250_000),
    _invoice(2, "2025-01-06", "INV-vendor-002-00001", "operating", 8_000),
    _invoice(1, "2025-01-15", "INV-vendor-001-00001", "operating", 45_000),
    _assessment(1, 1, "2025-01-01"),
    _assessment(2, 2, "2025-01-01"),
    _assessment(3, 1, "2025-02-01"),
    _assessment(4, 2, "2025-02-01"),
    # Both units pay January late, by check, on the same day.
    _receipt(1, 1, "2025-01-30", "check", "2025-01"),
    _receipt(2, 2, "2025-01-30", "check", "2025-01"),
    # February is paid by ACH and by card, which reach the bank together.
    _receipt(3, 1, "2025-02-10", "ach", "2025-02"),
    _receipt(4, 2, "2025-02-09", "card", "2025-02"),
    # March is paid early by card: it reaches the bank on 2025-03-01.
    _receipt(5, 1, "2025-02-27", "card", "2025-03"),
    {
        "type": "service_request",
        "seq": 1,
        "date": "2025-01-09",
        "association": "assoc-001",
        "unit": None,
        "channel": "email",
        "category": "billing",
        "text": "Not about money: the walk passes over it.",
    },
]
# The five draws of each invoice, by invoice seq: a, p, m, ca, cc.
HAND_SCRIPT = {
    # Approved 01-17, paid 01-22 by check 1001, at the bank 02-06.
    1: (2, 5, 60, 1, 15),
    # Approved 01-11, due to be paid 01-22: after invoice 1, cash is short.
    2: (5, 11, 0, 2, 3),
    # Approved 02-02, paid 02-05 as ACH-000001, at the bank 02-07.
    3: (5, 3, 59, 2, 20),
    # Approved 02-02, paid 02-09 as ACH-000002, at the bank 02-11.
    4: (1, 7, 10, 2, 3),
    # Approved 02-04, paid 02-07 by check 5001, at the bank 02-11.
    5: (1, 3, 75, 2, 4),
    # Approved 02-13, paid 02-23 by check 1002, at the bank 02-28.
    6: (3, 10, 99, 1, 5),
    # Approved 02-23, paid 02-27 as ACH-000003, at the bank 03-01.
    7: (3, 4, 0, 2, 3),
    # Approved 02-28, due to be paid 03-03.
    8: (2, 3, 0, 1, 3),
    # Due to be approved 03-01.
    9: (2, 3, 0, 1, 3),
}
HAND_PLANS: Plans = {
    seq: Plan(a, p, "ach" if m < 60 else "check", ca, cc)
    for seq, (a, p, m, ca, cc) in HAND_SCRIPT.items()
}


def _hand_stream() -> Scripted:
    """The scripted third stream: each invoice's five draws, in seq order."""
    return Scripted([draw for seq in sorted(HAND_SCRIPT) for draw in HAND_SCRIPT[seq]])


def _approval(seq: int, day: str, number: str) -> Json:
    return {
        "type": "vendor_bill_approved",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "vendor": number[4:14],
        "invoice_number": number,
        "approved_by": "staff-manager-1",
    }


def _payment(
    seq: int,
    day: str,
    number: str,
    account: str,
    cents: int,
    method: str,
    check_number: int | None,
    reference: str | None,
) -> Json:
    return {
        "type": "vendor_payment_issued",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "vendor": number[4:14],
        "invoice_number": number,
        "account": account,
        "amount_cents": cents,
        "method": method,
        "check_number": check_number,
        "reference": reference,
        "paid_by": "staff-accountant-1",
    }


def _transfer(seq: int, day: str, cents: int) -> Json:
    return {
        "type": "reserve_transfer",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "amount_cents": cents,
        "made_by": "staff-accountant-1",
    }


def _line(
    seq: int,
    day: str,
    account: str,
    kind: str,
    direction: str,
    cents: int,
    reference: str,
    description: str,
) -> Json:
    return {
        "type": "bank_transaction",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "account": account,
        "kind": kind,
        "direction": direction,
        "amount_cents": cents,
        "reference": reference,
        "description": description,
    }


def _statement(
    seq: int, day: str, account: str, opening: int, closing: int, lines: int
) -> Json:
    return {
        "type": "bank_statement",
        "seq": seq,
        "date": day,
        "association": "assoc-001",
        "account": account,
        "period": day[:7],
        "opening_balance_cents": opening,
        "closing_balance_cents": closing,
        "line_count": lines,
    }


# Every event the walk makes in January and February 2025, worked out by
# hand from the rules of the spec.
#
# January. 01-22: invoice 1 (450.00) is paid from the 500.00 available, and
# invoice 2 (80.00) then finds 50.00 and is never paid. 01-25: 120.00 is
# owed to the reserve and 50.00 is moved. 01-31: nothing is available for
# the 15.00 fee; interest is 10,050.00 * 250 / 120,000 = 20.9375.
#
# February. 02-01: 120.00 more is owed, 190.00 in all, and the 600.00 of
# checks received on 01-30 arrives. 02-25: all 190.00 is moved. 02-28:
# check 1002 arrives, the fee is charged, and interest is
# 7,360.93 * 250 / 120,000 = 15.3352.
HAND_APPROVALS = [
    _approval(1, "2025-01-11", "INV-vendor-002-00001"),
    _approval(2, "2025-01-17", "INV-vendor-001-00001"),
    _approval(3, "2025-02-02", "INV-vendor-003-00001"),
    _approval(4, "2025-02-02", "INV-vendor-001-00002"),
    _approval(5, "2025-02-04", "INV-vendor-003-00002"),
    _approval(6, "2025-02-13", "INV-vendor-002-00002"),
    _approval(7, "2025-02-23", "INV-vendor-001-00003"),
    _approval(8, "2025-02-28", "INV-vendor-002-00003"),
]
HAND_PAYMENTS = [
    _payment(
        1,
        "2025-01-22",
        "INV-vendor-001-00001",
        "operating",
        45_000,
        "check",
        1001,
        None,
    ),
    _payment(
        2,
        "2025-02-05",
        "INV-vendor-003-00001",
        "reserve",
        250_000,
        "ach",
        None,
        "ACH-000001",
    ),
    _payment(
        3, "2025-02-07", "INV-vendor-003-00002", "reserve", 40_000, "check", 5001, None
    ),
    _payment(
        4,
        "2025-02-09",
        "INV-vendor-001-00002",
        "operating",
        20_000,
        "ach",
        None,
        "ACH-000002",
    ),
    _payment(
        5,
        "2025-02-23",
        "INV-vendor-002-00002",
        "operating",
        30_000,
        "check",
        1002,
        None,
    ),
    _payment(
        6,
        "2025-02-27",
        "INV-vendor-001-00003",
        "operating",
        10_000,
        "ach",
        None,
        "ACH-000003",
    ),
]
HAND_TRANSFERS = [
    _transfer(1, "2025-01-25", 5_000),
    _transfer(2, "2025-02-25", 19_000),
]
TO_RESERVE = "Transfer to reserve account"
FROM_OPERATING = "Transfer from operating account"
HAND_LINES = [
    _line(
        1,
        "2025-01-25",
        "operating",
        "transfer",
        "out",
        5_000,
        "TRF-2025-01",
        TO_RESERVE,
    ),
    _line(
        2,
        "2025-01-25",
        "reserve",
        "transfer",
        "in",
        5_000,
        "TRF-2025-01",
        FROM_OPERATING,
    ),
    _line(
        3, "2025-01-31", "reserve", "interest", "in", 2_093, "INT-2025-01", "Interest"
    ),
    _line(
        4,
        "2025-02-01",
        "operating",
        "deposit",
        "in",
        60_000,
        "DEP-check-2025-01-30",
        "Deposit of check payments received 2025-01-30",
    ),
    _line(5, "2025-02-06", "operating", "check", "out", 45_000, "1001", "Check 1001"),
    _line(
        6,
        "2025-02-07",
        "reserve",
        "ach",
        "out",
        250_000,
        "ACH-000001",
        "ACH payment ACH-000001",
    ),
    _line(
        7,
        "2025-02-11",
        "operating",
        "deposit",
        "in",
        30_000,
        "DEP-ach-2025-02-10",
        "Deposit of ach payments received 2025-02-10",
    ),
    _line(
        8,
        "2025-02-11",
        "operating",
        "deposit",
        "in",
        30_000,
        "DEP-card-2025-02-09",
        "Deposit of card payments received 2025-02-09",
    ),
    _line(9, "2025-02-11", "reserve", "check", "out", 40_000, "5001", "Check 5001"),
    _line(
        10,
        "2025-02-11",
        "operating",
        "ach",
        "out",
        20_000,
        "ACH-000002",
        "ACH payment ACH-000002",
    ),
    _line(
        11,
        "2025-02-25",
        "operating",
        "transfer",
        "out",
        19_000,
        "TRF-2025-02",
        TO_RESERVE,
    ),
    _line(
        12,
        "2025-02-25",
        "reserve",
        "transfer",
        "in",
        19_000,
        "TRF-2025-02",
        FROM_OPERATING,
    ),
    _line(13, "2025-02-28", "operating", "check", "out", 30_000, "1002", "Check 1002"),
    _line(
        14,
        "2025-02-28",
        "operating",
        "fee",
        "out",
        1_500,
        "FEE-2025-02",
        "Monthly service fee",
    ),
    _line(
        15, "2025-02-28", "reserve", "interest", "in", 1_533, "INT-2025-02", "Interest"
    ),
]
HAND_STATEMENTS = [
    _statement(1, "2025-01-31", "operating", 50_000, 45_000, 1),
    _statement(2, "2025-01-31", "reserve", 1_000_000, 1_007_093, 2),
    _statement(3, "2025-02-28", "operating", 45_000, 49_500, 8),
    _statement(4, "2025-02-28", "reserve", 1_007_093, 737_626, 4),
]


@pytest.fixture(scope="module")
def hand_walk() -> list[Json]:
    """What the walk makes of the hand-written association in its first two
    months, in the order made."""
    return build_bank_events(
        _hand_stream(), copy.deepcopy(HAND_WORLD), copy.deepcopy(HAND_OLDER), months=2
    )


def _kind(events: list[Json], *kinds: str) -> list[Json]:
    """The bank lines of the given kinds, in the order made."""
    return [
        event
        for event in events
        if event["type"] == "bank_transaction" and event["kind"] in kinds
    ]


def test_walk_deposits_a_day_s_receipts_of_one_method_together(
    hand_walk: list[Json],
) -> None:
    """The two checks received on 01-30 reach the bank as one deposit of
    600.00 two days later; the ACH payment of 02-10 and the card payment of
    02-09 arrive on the same day as two deposits, ACH first; the card
    payment of 02-27 would arrive on 03-01 and has no deposit."""
    assert _kind(hand_walk, "deposit") == [HAND_LINES[i] for i in (3, 6, 7)]


def test_walk_clears_a_check_in_the_next_month(hand_walk: list[Json]) -> None:
    """Check 1001 is written on 01-22 and reaches the bank on 02-06, so
    January's statement does not show it. Payments reach the bank in the
    order they were issued, checks and ACH payments are numbered apart, and
    ACH-000003 would arrive on 03-01 and has no line."""
    assert _of_type(hand_walk, "vendor_payment_issued") == HAND_PAYMENTS
    assert _kind(hand_walk, "check", "ach") == [HAND_LINES[i] for i in (4, 5, 8, 9, 12)]


def test_walk_transfers_no_more_than_cash_allows(hand_walk: list[Json]) -> None:
    """On 01-25 the reserve is owed 120.00 and the operating account can
    spare 50.00, so 50.00 is moved and 70.00 stays owed. On 02-25 the 70.00
    and February's 120.00 are moved together. Each transfer shows at the
    bank as a line out of one account and a line into the other."""
    assert _of_type(hand_walk, "reserve_transfer") == HAND_TRANSFERS
    assert _kind(hand_walk, "transfer") == [HAND_LINES[i] for i in (0, 1, 10, 11)]


def test_walk_never_pays_an_invoice_cash_cannot_cover(hand_walk: list[Json]) -> None:
    """Invoices 1 and 2 are both due to be paid on 01-22. Invoice 1 comes
    first by seq and takes 450.00 of the 500.00; invoice 2, for 80.00, is
    approved and never paid, though cash arrives later. Invoice 8 is
    approved on the last day and invoice 9 not at all."""
    assert _of_type(hand_walk, "vendor_bill_approved") == HAND_APPROVALS
    paid = [p["invoice_number"] for p in _of_type(hand_walk, "vendor_payment_issued")]
    assert "INV-vendor-002-00001" not in paid
    assert "INV-vendor-001-00001" in paid


def test_walk_skips_a_fee_cash_cannot_cover(hand_walk: list[Json]) -> None:
    """Nothing is available on 01-31, so January has no fee. February's is
    charged after the day's other lines."""
    assert _kind(hand_walk, "fee") == [HAND_LINES[13]]


def test_walk_rounds_interest_down(hand_walk: list[Json]) -> None:
    """Interest is the reserve balance at the bank times 250 over 120,000,
    rounded down: 20.9375 becomes 20.93 and 15.3352 becomes 15.33."""
    assert _kind(hand_walk, "interest") == [HAND_LINES[2], HAND_LINES[14]]
    assert 1_005_000 * 250 // 120_000 == 2_093
    assert 736_093 * 250 // 120_000 == 1_533


def test_walk_states_each_account_at_each_month_end(hand_walk: list[Json]) -> None:
    """Each month ends with a statement for the operating account and then
    one for the reserve account: February opens where January closed, and
    each closing balance is the opening balance and the month's lines."""
    assert _of_type(hand_walk, "bank_statement") == HAND_STATEMENTS


def test_walk_makes_the_events_written_out_and_no_other() -> None:
    """The walk of the hand-written association makes the 35 events written
    out above, in the order of the days, after drawing five numbers for
    each invoice in seq order and nothing else."""
    stream = _hand_stream()
    made = build_bank_events(
        stream, copy.deepcopy(HAND_WORLD), copy.deepcopy(HAND_OLDER), months=2
    )
    expected = (
        HAND_APPROVALS + HAND_PAYMENTS + HAND_TRANSFERS + HAND_LINES + HAND_STATEMENTS
    )
    assert len(made) == len(expected) == 35
    assert sorted(made, key=_file_order) == sorted(expected, key=_file_order)
    # Made day by day: the dates never go back.
    assert [event["date"] for event in made] == sorted(e["date"] for e in made)
    assert stream.draws == []
    assert (
        stream.calls
        == [
            ("randrange", 1, 6),
            ("randrange", 3, 26),
            ("randrange", 100, None),
            ("randrange", 1, 3),
            ("randrange", 3, 21),
        ]
        * 9
    )


def test_walk_changes_none_of_the_events_it_reads() -> None:
    """The walk reads the older events and the world and changes neither."""
    world, older = copy.deepcopy(HAND_WORLD), copy.deepcopy(HAND_OLDER)
    build_bank_events(_hand_stream(), world, older, months=2)
    assert world == HAND_WORLD
    assert older == HAND_OLDER


def _hand_file(months: int) -> list[Json]:
    """The hand-written association's older and new events, in file order."""
    made = build_bank_events(
        _hand_stream(), copy.deepcopy(HAND_WORLD), copy.deepcopy(HAND_OLDER), months
    )
    return sorted(copy.deepcopy(HAND_OLDER) + made, key=_file_order)


def test_a_longer_walk_begins_with_the_shorter_one(hand_walk: list[Json]) -> None:
    """Walking all 24 months gives, through 2025-02-28, exactly the events
    of the two-month walk: nothing made on a day depends on a later day."""
    made = build_bank_events(
        _hand_stream(), copy.deepcopy(HAND_WORLD), copy.deepcopy(HAND_OLDER)
    )
    assert [event for event in made if event["date"] <= "2025-02-28"] == hand_walk
    assert len(made) > len(hand_walk)
    # What the two months left waiting arrives in March.
    march = [event for event in made if event["date"][:7] == "2025-03"]
    assert [e["reference"] for e in _kind(march, "deposit", "ach")][:2] == [
        "DEP-card-2025-02-27",
        "ACH-000003",
    ]
    assert [e["invoice_number"] for e in _of_type(march, "vendor_bill_approved")] == [
        "INV-vendor-003-00003"
    ]


def test_two_associations_are_walked_in_turn() -> None:
    """Each association is walked whole before the next: seq runs on from
    one to the next, check and ACH numbers start again, each is approved by
    its own assigned staff member, and the payers take turns."""
    world = copy.deepcopy(HAND_WORLD)
    for number in (2, 3):
        world["associations"].append(
            {**HAND_WORLD["associations"][0], "key": f"assoc-00{number}"}
        )
        world["staff_assignments"].append(
            {"association": f"assoc-00{number}", "staff": "staff-admin"}
        )
    older = []
    for number, seq in ((3, 1), (2, 2), (1, 3)):
        invoice = _invoice(
            seq, "2025-01-02", f"INV-vendor-00{seq}-00001", "operating", 100
        )
        older.append({**invoice, "association": f"assoc-00{number}"})
    # Invoices 1 and 2 are paid by check and invoice 3 by ACH, all on 01-06.
    stream = Scripted([1, 3, 60, 1, 3, 1, 3, 60, 1, 3, 1, 3, 59, 1, 3])
    made = build_bank_events(stream, world, older, months=1)

    def told(kind: str, *names: str) -> list[tuple[Any, ...]]:
        return [
            tuple(event[name] for name in ("seq", "association", *names))
            for event in made
            if event["type"] == kind
        ]

    assert told("vendor_bill_approved", "approved_by", "invoice_number") == [
        (1, "assoc-001", "staff-manager-1", "INV-vendor-003-00001"),
        (2, "assoc-002", "staff-admin", "INV-vendor-002-00001"),
        (3, "assoc-003", "staff-admin", "INV-vendor-001-00001"),
    ]
    assert told("vendor_payment_issued", "paid_by", "check_number", "reference") == [
        (1, "assoc-001", "staff-accountant-1", None, "ACH-000001"),
        (2, "assoc-002", "staff-accountant-2", 1001, None),
        (3, "assoc-003", "staff-accountant-1", 1001, None),
    ]
    assert told("bank_statement", "account") == [
        (1, "assoc-001", "operating"),
        (2, "assoc-001", "reserve"),
        (3, "assoc-002", "operating"),
        (4, "assoc-002", "reserve"),
        (5, "assoc-003", "operating"),
        (6, "assoc-003", "reserve"),
    ]
    assert [event["association"] for event in made] == sorted(
        event["association"] for event in made
    )


# The order of a day's steps, and the last cent


def _one_association(operating_cents: int) -> Json:
    """The hand-written world with another opening operating balance."""
    world = copy.deepcopy(HAND_WORLD)
    world["associations"][0]["opening_operating_cash_cents"] = operating_cents
    return world


def _told(events: list[Json], kind: str, *names: str) -> list[tuple[Any, ...]]:
    """The date and the named fields of each event of a type, as made."""
    return [
        tuple(event[name] for name in ("date", *names))
        for event in events
        if event["type"] == kind
    ]


def test_walk_moves_the_reserve_share_before_it_pays_the_day_s_bills() -> None:
    """On the 25th the transfer comes first: with 50.00 available, 120.00
    owed to the reserve and a bill of 40.00 due the same day, the 50.00 is
    moved and the bill is never paid."""
    older = [
        _assessment(1, 1, "2025-01-01"),
        _assessment(2, 2, "2025-01-01"),
        _invoice(1, "2025-01-17", "INV-vendor-001-00001", "operating", 4_000),
    ]
    # Approved 01-22, due to be paid 01-25.
    made = build_bank_events(
        Scripted([5, 3, 0, 1, 3]), _one_association(5_000), older, months=1
    )
    assert _told(made, "reserve_transfer", "amount_cents") == [("2025-01-25", 5_000)]
    assert _told(made, "vendor_bill_approved") == [("2025-01-22",)]
    assert _told(made, "vendor_payment_issued") == []


def test_walk_pays_bills_before_the_day_s_deposits_arrive() -> None:
    """A bill is paid from what was available before the day's deposits: one
    due on the day a deposit arrives finds nothing and is never paid, and
    one due the day after is paid."""
    older = [
        _receipt(1, 1, "2025-01-08", "check", "2025-01"),
        _invoice(1, "2025-01-02", "INV-vendor-001-00001", "operating", 4_000),
        _invoice(2, "2025-01-03", "INV-vendor-002-00001", "operating", 4_000),
    ]
    # Both approved five days on and due three days after that: 01-10, the
    # day the check of 01-08 reaches the bank, and 01-11.
    made = build_bank_events(
        Scripted([5, 3, 0, 1, 3, 5, 3, 0, 1, 3]), _one_association(0), older, months=1
    )
    assert _told(_kind(made, "deposit"), "bank_transaction") == [("2025-01-10",)]
    assert _told(made, "vendor_payment_issued", "invoice_number") == [
        ("2025-01-11", "INV-vendor-002-00001")
    ]


def test_walk_moves_the_reserve_share_before_the_day_s_deposits_arrive() -> None:
    """A deposit that arrives on the 25th is not yet available to that
    day's transfer: with 10.00 available and 120.00 owed, 10.00 is moved,
    and the other 110.00 a month later."""
    older = [
        _assessment(1, 1, "2025-01-01"),
        _assessment(2, 2, "2025-01-01"),
        _receipt(1, 1, "2025-01-24", "ach", "2025-01"),
    ]
    made = build_bank_events(Scripted([]), _one_association(1_000), older, months=2)
    assert _told(_kind(made, "deposit"), "bank_transaction") == [("2025-01-25",)]
    assert _told(made, "reserve_transfer", "amount_cents") == [
        ("2025-01-25", 1_000),
        ("2025-02-25", 11_000),
    ]


def test_walk_charges_the_fee_after_the_day_s_deposits_arrive() -> None:
    """The fee comes after the day's other lines: a deposit that arrives on
    the month's last day covers it."""
    older = [_receipt(1, 1, "2025-01-30", "ach", "2025-01")]
    made = build_bank_events(Scripted([]), _one_association(0), older, months=1)
    assert _told(_kind(made, "deposit", "fee"), "bank_transaction", "kind") == [
        ("2025-01-31", "deposit"),
        ("2025-01-31", "fee"),
    ]
    statement = _one(made, "bank_statement", account="operating")
    assert statement["closing_balance_cents"] == 30_000 - 1_500
    assert statement["line_count"] == 2


def test_walk_spends_down_to_the_last_cent() -> None:
    """A bill for exactly what is available is paid and a fee of exactly
    what is available is charged; a cent less available and neither is."""
    bills = [
        _invoice(1, "2025-01-02", "INV-vendor-001-00001", "operating", 8_500),
        _invoice(2, "2025-01-03", "INV-vendor-002-00001", "operating", 1_500),
    ]
    script = [1, 3, 0, 1, 3, 1, 3, 0, 1, 3]
    # 100.00 pays both bills to the cent and leaves nothing for the fee.
    made = build_bank_events(Scripted(script), _one_association(10_000), bills, 1)
    assert _told(made, "vendor_payment_issued", "amount_cents") == [
        ("2025-01-06", 8_500),
        ("2025-01-07", 1_500),
    ]
    assert _kind(made, "fee") == []
    # 99.99 pays the first and is a cent short of the second, and then a
    # cent short of the fee.
    made = build_bank_events(Scripted(script), _one_association(9_999), bills, 1)
    assert _told(made, "vendor_payment_issued", "amount_cents") == [
        ("2025-01-06", 8_500)
    ]
    assert _kind(made, "fee") == []
    # 15.00 and no bill: the fee takes it all. 14.99: no fee.
    made = build_bank_events(Scripted([]), _one_association(1_500), [], months=1)
    assert _told(_kind(made, "fee"), "bank_transaction", "amount_cents") == [
        ("2025-01-31", 1_500)
    ]
    statement = _one(made, "bank_statement", account="operating")
    assert statement["closing_balance_cents"] == 0
    made = build_bank_events(Scripted([]), _one_association(1_499), [], months=1)
    assert _kind(made, "fee") == []


def test_walk_never_spends_interest() -> None:
    """Interest shows at the bank and is never available. A reserve account
    that opens with 1,000.00 and earns 3.75 in January never pays a bill
    of 1,002.00, though the bank shows 1,003.75; it pays one of 1,000.00,
    and the 3.75 stays at the bank. The cash check agrees, and fails a
    payment that only the interest would cover."""
    world = copy.deepcopy(HAND_WORLD)
    terms = world["associations"][0]
    terms["opening_reserve_cash_cents"] = 100_000
    terms["reserve_interest_bps"] = 450
    older = [
        _invoice(1, "2025-02-03", "INV-vendor-003-00001", "reserve", 100_200),
        _invoice(2, "2025-02-04", "INV-vendor-003-00002", "reserve", 100_000),
    ]
    # Each approved a day on and due three days after that, by ACH.
    script = [1, 3, 0, 1, 3, 1, 3, 0, 1, 3]
    made = build_bank_events(Scripted(script), world, older, months=2)
    assert _told(_kind(made, "interest"), "bank_transaction", "amount_cents") == [
        ("2025-01-31", 100_000 * 450 // 120_000),
        ("2025-02-28", 375 * 450 // 120_000),
    ]
    assert _told(made, "vendor_payment_issued", "invoice_number", "amount_cents") == [
        ("2025-02-08", "INV-vendor-003-00002", 100_000)
    ]
    february = _one(made, "bank_statement", account="reserve", period="2025-02")
    assert february["opening_balance_cents"] == 100_375
    assert february["closing_balance_cents"] == 376

    plans = {seq: Plan(1, 3, "ach", 1, 3) for seq in (1, 2)}
    file = sorted(
        older + build_bank_events(Scripted(script), world, older), key=_file_order
    )
    for check in CHECKS.values():
        check(world, file, plans)
    paid = _one(file, "vendor_payment_issued", invoice_number="INV-vendor-003-00002")
    _add(
        file,
        paid,
        seq=2,
        date="2025-02-07",
        invoice_number="INV-vendor-003-00001",
        amount_cents=100_200,
        reference="ACH-000002",
    )
    with pytest.raises(AssertionError):
        _assert_cash(world, file, plans)


def test_walk_makes_a_transfer_available_to_the_reserve() -> None:
    """What is moved on the 25th can be spent from the reserve account from
    that day on. A reserve account that opens empty does not pay a bill due
    the day before the transfer; it pays one due on the day itself and one
    due three days later."""
    world = _one_association(50_000)
    world["associations"][0]["opening_reserve_cash_cents"] = 0
    older = [
        _assessment(1, 1, "2025-01-01"),
        _assessment(2, 2, "2025-01-01"),
        _invoice(1, "2025-01-20", "INV-vendor-003-00001", "reserve", 10_000),
        _invoice(2, "2025-01-24", "INV-vendor-003-00002", "reserve", 10_000),
        _invoice(3, "2025-01-21", "INV-vendor-003-00003", "reserve", 1_000),
    ]
    # Each approved a day on and due three days after that: 01-24, 01-28
    # and 01-25.
    made = build_bank_events(Scripted([1, 3, 0, 1, 3] * 3), world, older, months=1)
    assert _told(made, "reserve_transfer", "amount_cents") == [("2025-01-25", 12_000)]
    assert _told(made, "vendor_payment_issued", "invoice_number", "amount_cents") == [
        ("2025-01-25", "INV-vendor-003-00003", 1_000),
        ("2025-01-28", "INV-vendor-003-00002", 10_000),
    ]


def test_walk_takes_a_fee_out_of_what_is_available() -> None:
    """A fee that is charged can no longer be spent: with 16.00 in the
    operating account and a fee of 15.00, January's fee is charged and
    February's is not, and the bank's balance stays at 1.00."""
    made = build_bank_events(Scripted([]), _one_association(1_600), [], months=2)
    assert _told(_kind(made, "fee"), "bank_transaction") == [("2025-01-31",)]
    february = _one(made, "bank_statement", account="operating", period="2025-02")
    assert february["closing_balance_cents"] == 100


# The checks themselves, on the hand-written association over 24 months


@pytest.fixture(scope="module")
def hand_file() -> list[Json]:
    return _hand_file(24)


def test_the_checks_pass_the_hand_written_association(hand_file: list[Json]) -> None:
    """Every check of L5-3 to L5-9 passes the hand-written association over
    all 24 months, and the walk written out in this file meets what seed 1
    never does: an invoice cash cannot cover, a transfer that falls short
    and a fee that is skipped."""
    for check in CHECKS.values():
        check(HAND_WORLD, hand_file, HAND_PLANS)
    walked = _rewalk(HAND_WORLD, hand_file, HAND_PLANS)
    assert walked.unpaid_for_cash == 1
    assert walked.short_transfers == 1
    assert walked.skipped_fees == 1


def _one(events: list[Json], kind: str, **fields: Any) -> Json:
    """The one event of a type with the given values."""
    found = [
        event
        for event in events
        if event["type"] == kind
        and all(event[name] == value for name, value in fields.items())
    ]
    assert len(found) == 1, (kind, fields, len(found))
    return found[0]


def _drop(events: list[Json], kind: str, **fields: Any) -> None:
    events.remove(_one(events, kind, **fields))


def _add(events: list[Json], like: Json, **changes: Any) -> None:
    """A copy of `like` with some values changed, put in file order."""
    events.append({**like, **changes})
    events.sort(key=_file_order)


def _short_transfer_left_out(events: list[Json]) -> None:
    _drop(events, "reserve_transfer", date="2025-01-25")
    _drop(events, "bank_transaction", reference="TRF-2025-01", account="operating")
    _drop(events, "bank_transaction", reference="TRF-2025-01", account="reserve")


def _transfer_of_all_that_is_owed(events: list[Json]) -> None:
    _one(events, "reserve_transfer", date="2025-01-25")["amount_cents"] = 12_000
    for account in ACCOUNTS:
        line = _one(
            events, "bank_transaction", reference="TRF-2025-01", account=account
        )
        line["amount_cents"] = 12_000


def _transfer_on_another_day(events: list[Json]) -> None:
    _one(events, "reserve_transfer", date="2025-02-25")["date"] = "2025-02-24"
    events.sort(key=_file_order)


def _payment_cash_cannot_cover(events: list[Json]) -> None:
    paid = _one(events, "vendor_payment_issued", seq=1)
    _add(
        events,
        paid,
        seq=99,
        vendor="vendor-002",
        invoice_number="INV-vendor-002-00001",
        amount_cents=8_000,
        method="ach",
        check_number=None,
        reference="ACH-000099",
    )


def _bill_unpaid_though_cash_covers_it(events: list[Json]) -> None:
    _drop(events, "vendor_payment_issued", invoice_number="INV-vendor-003-00001")


def _fee_cash_cannot_cover(events: list[Json]) -> None:
    fee = _one(events, "bank_transaction", reference="FEE-2025-02")
    _add(events, fee, seq=98, date="2025-01-31", reference="FEE-2025-01")


def _fee_left_out(events: list[Json]) -> None:
    _drop(events, "bank_transaction", reference="FEE-2025-02")


def _fee_in_mid_month(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="FEE-2025-02")["date"] = "2025-02-27"
    events.sort(key=_file_order)


def _fee_of_another_amount(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="FEE-2025-02")["amount_cents"] = 1_400


def _interest_rounded_up(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="INT-2025-01")["amount_cents"] = 2_094


def _interest_left_out(events: list[Json]) -> None:
    _drop(events, "bank_transaction", reference="INT-2025-02")


def _interest_on_the_operating_account(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="INT-2025-02")["account"] = "operating"


def _deposit_a_cent_short(events: list[Json]) -> None:
    deposit = _one(events, "bank_transaction", reference="DEP-check-2025-01-30")
    deposit["amount_cents"] = 59_999


def _deposit_left_out(events: list[Json]) -> None:
    _drop(events, "bank_transaction", reference="DEP-card-2025-02-09")


def _deposit_a_day_late(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="DEP-ach-2025-02-10")["date"] = (
        "2025-02-12"
    )
    events.sort(key=_file_order)


def _deposit_made_twice(events: list[Json]) -> None:
    deposit = _one(events, "bank_transaction", reference="DEP-ach-2025-02-10")
    _add(events, deposit, seq=97)


def _check_cleared_for_another_amount(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="1001")["amount_cents"] = 44_000


def _check_cleared_twice(events: list[Json]) -> None:
    _add(events, _one(events, "bank_transaction", reference="1001"), seq=96)


def _check_never_cleared(events: list[Json]) -> None:
    _drop(events, "bank_transaction", reference="5001")


def _check_cleared_on_the_other_account(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="1002")["account"] = "reserve"


def _one_side_of_a_transfer_missing(events: list[Json]) -> None:
    _drop(events, "bank_transaction", reference="TRF-2025-02", account="reserve")


def _statement_that_does_not_continue(events: list[Json]) -> None:
    statement = _one(events, "bank_statement", period="2025-02", account="operating")
    statement["opening_balance_cents"] = 44_999


def _statement_that_does_not_add_up(events: list[Json]) -> None:
    statement = _one(events, "bank_statement", period="2025-01", account="reserve")
    statement["closing_balance_cents"] = 1_007_094


def _statement_that_miscounts_its_lines(events: list[Json]) -> None:
    _one(events, "bank_statement", period="2025-02", account="reserve")[
        "line_count"
    ] = 3


def _month_without_a_statement(events: list[Json]) -> None:
    _drop(events, "bank_statement", period="2026-12", account="reserve")


def _approval_a_day_late(events: list[Json]) -> None:
    approval = _one(
        events, "vendor_bill_approved", invoice_number="INV-vendor-001-00001"
    )
    approval["date"] = "2025-01-18"
    events.sort(key=_file_order)


def _approval_by_the_payer(events: list[Json]) -> None:
    approval = _one(
        events, "vendor_bill_approved", invoice_number="INV-vendor-001-00001"
    )
    approval["approved_by"] = "staff-accountant-1"


def _payment_a_day_early(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=4)["date"] = "2025-02-08"
    events.sort(key=_file_order)


def _payment_by_the_other_method(events: list[Json]) -> None:
    payment = _one(events, "vendor_payment_issued", seq=2)
    payment["method"] = "check"


def _payment_from_the_other_account(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=4)["account"] = "reserve"


def _payment_of_part_of_the_invoice(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=4)["amount_cents"] = 19_999


def _payment_by_the_approver(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=4)["paid_by"] = "staff-manager-1"


def _payment_that_clears_a_day_late(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="ACH-000002")["date"] = "2025-02-12"
    events.sort(key=_file_order)


def _second_approval(events: list[Json]) -> None:
    approval = _one(
        events, "vendor_bill_approved", invoice_number="INV-vendor-001-00001"
    )
    _add(events, approval, seq=95)


def _second_payment(events: list[Json]) -> None:
    _add(events, _one(events, "vendor_payment_issued", seq=4), seq=94)


def _approval_missing(events: list[Json]) -> None:
    _drop(events, "vendor_bill_approved", invoice_number="INV-vendor-002-00001")


def _approval_after_the_last_day_made_anyway(events: list[Json]) -> None:
    # An invoice dated 2026-12-30 with a = 2 is due for approval in 2027.
    invoice = _one(events, "vendor_invoice_received", seq=9)
    invoice["date"] = "2026-12-30"
    events.sort(key=_file_order)


def _payment_without_an_approval(events: list[Json]) -> None:
    _drop(events, "vendor_bill_approved", invoice_number="INV-vendor-001-00001")


def _check_number_skipped(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=5)["check_number"] = 1003


def _check_with_a_reference(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=1)["reference"] = "ACH-000009"


def _ach_number_repeated(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=4)["reference"] = "ACH-000001"


def _ach_payment_with_a_check_number(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=2)["check_number"] = 5002


def _amount_of_zero(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="INT-2025-01")["amount_cents"] = 0


def _amount_that_is_not_whole(events: list[Json]) -> None:
    _one(events, "reserve_transfer", date="2025-01-25")["amount_cents"] = 5_000.0


def _field_too_many(events: list[Json]) -> None:
    _one(events, "vendor_payment_issued", seq=1)["fund"] = "operating"


def _line_of_an_unknown_kind(events: list[Json]) -> None:
    _one(events, "bank_transaction", reference="FEE-2025-02")["kind"] = "charge"


def _seq_with_a_gap(events: list[Json]) -> None:
    _one(events, "bank_statement", period="2026-12", account="reserve")["seq"] = 49


DAMAGE: list[tuple[Callable[[list[Json]], None], str]] = [
    (_short_transfer_left_out, "cash"),
    (_transfer_of_all_that_is_owed, "cash"),
    (_transfer_on_another_day, "cash"),
    (_payment_cash_cannot_cover, "cash"),
    (_bill_unpaid_though_cash_covers_it, "cash"),
    (_fee_cash_cannot_cover, "month_end"),
    (_fee_left_out, "month_end"),
    (_fee_in_mid_month, "month_end"),
    (_fee_of_another_amount, "month_end"),
    (_interest_rounded_up, "month_end"),
    (_interest_left_out, "month_end"),
    (_interest_on_the_operating_account, "month_end"),
    (_deposit_a_cent_short, "lines"),
    (_deposit_left_out, "lines"),
    (_deposit_a_day_late, "lines"),
    (_deposit_made_twice, "lines"),
    (_check_cleared_for_another_amount, "lines"),
    (_check_cleared_twice, "lines"),
    (_check_never_cleared, "lines"),
    (_check_cleared_on_the_other_account, "lines"),
    (_one_side_of_a_transfer_missing, "lines"),
    (_statement_that_does_not_continue, "statements"),
    (_statement_that_does_not_add_up, "statements"),
    (_statement_that_miscounts_its_lines, "statements"),
    (_month_without_a_statement, "statements"),
    (_approval_a_day_late, "plans"),
    (_approval_by_the_payer, "plans"),
    (_payment_a_day_early, "plans"),
    (_payment_by_the_other_method, "plans"),
    (_payment_from_the_other_account, "plans"),
    (_payment_of_part_of_the_invoice, "plans"),
    (_payment_by_the_approver, "plans"),
    (_payment_that_clears_a_day_late, "plans"),
    (_second_approval, "one_each"),
    (_second_payment, "one_each"),
    (_approval_missing, "one_each"),
    (_approval_after_the_last_day_made_anyway, "one_each"),
    (_payment_without_an_approval, "one_each"),
    (_check_number_skipped, "numbering"),
    (_check_with_a_reference, "numbering"),
    (_ach_number_repeated, "numbering"),
    (_ach_payment_with_a_check_number, "numbering"),
    (_amount_of_zero, "values"),
    (_amount_that_is_not_whole, "values"),
    (_field_too_many, "values"),
    (_line_of_an_unknown_kind, "values"),
    (_seq_with_a_gap, "values"),
]


@pytest.mark.parametrize(
    ("damage", "check"), DAMAGE, ids=[damage.__name__[1:] for damage, _ in DAMAGE]
)
def test_each_check_sees_the_damage_it_is_for(
    hand_file: list[Json], damage: Callable[[list[Json]], None], check: str
) -> None:
    """Each check fails a file with one thing wrong in it of the kind it is
    for, so a check that passes a generated world has really looked."""
    events = copy.deepcopy(hand_file)
    damage(events)
    with pytest.raises(AssertionError):
        CHECKS[check](HAND_WORLD, events, HAND_PLANS)


def test_walk_credits_no_interest_under_a_cent() -> None:
    """A reserve balance whose month of interest is under a cent gets no
    interest line: at 4.50% a year 2.66 earns nothing and 2.67 earns a
    cent. The month-end check agrees, and fails a cent credited to 2.66."""
    world = copy.deepcopy(HAND_WORLD)
    terms = world["associations"][0]
    terms["reserve_interest_bps"] = 450

    terms["opening_reserve_cash_cents"] = 267
    made = build_bank_events(Scripted([]), world, [], months=2)
    assert [(e["date"], e["amount_cents"]) for e in _kind(made, "interest")] == [
        ("2025-01-31", 1),
        ("2025-02-28", 1),
    ]

    terms["opening_reserve_cash_cents"] = 266
    assert _kind(build_bank_events(Scripted([]), world, [], months=2), "interest") == []
    file = sorted(build_bank_events(Scripted([]), world, []), key=_file_order)
    assert _kind(file, "interest") == []
    assert len(_kind(file, "fee")) == 24
    for check in CHECKS.values():
        check(world, file, {})
    fee = _one(file, "bank_transaction", reference="FEE-2025-01")
    _add(
        file,
        fee,
        seq=25,
        account="reserve",
        kind="interest",
        direction="in",
        amount_cents=1,
        reference="INT-2025-01",
        description="Interest",
    )
    with pytest.raises(AssertionError):
        _assert_month_end(world, file, {})


# The draws and the small parts


def test_bank_terms_draw_order() -> None:
    """Draws, in order: the monthly fee in whole dollars from 10 to 35, and
    the reserve interest rate from 50 to 450 basis points, and nothing
    else. The fee is written in cents."""
    bank = Scripted([10, 450])
    assert draw_bank_terms(bank) == (1_000, 450)
    assert bank.calls == [("randrange", 10, 36), ("randrange", 50, 451)]
    assert bank.draws == []
    assert draw_bank_terms(Scripted([35, 50])) == (3_500, 50)


def test_bill_plan_draw_order() -> None:
    """Draws, in order: approval lag from 1 to 5, payment lag from 3 to 25,
    the method out of 100, ACH clearing days 1 or 2, check clearing days
    from 3 to 20. All five are drawn whatever the method, and 59 is the
    last ACH draw."""
    bank = Scripted([1, 3, 59, 1, 3])
    assert draw_bill_plan(bank) == BillPlan(
        approval_lag=1,
        payment_lag=3,
        method="ach",
        ach_clear_days=1,
        check_clear_days=3,
    )
    assert bank.calls == [
        ("randrange", 1, 6),
        ("randrange", 3, 26),
        ("randrange", 100, None),
        ("randrange", 1, 3),
        ("randrange", 3, 21),
    ]
    assert bank.draws == []
    assert draw_bill_plan(Scripted([5, 25, 60, 2, 20])) == BillPlan(
        approval_lag=5,
        payment_lag=25,
        method="check",
        ach_clear_days=2,
        check_clear_days=20,
    )
    assert draw_bill_plan(Scripted([1, 3, 0, 1, 3])).method == "ach"
    assert draw_bill_plan(Scripted([1, 3, 99, 1, 3])).method == "check"


def test_bill_payers_are_the_accountants_or_else_the_admins() -> None:
    """The payers are the accountants, sorted by key; a world with none is
    paid for by its admins; a world with neither cannot pay."""
    staff = [
        {"key": "staff-admin", "role": "admin"},
        {"key": "staff-manager-1", "role": "manager"},
        {"key": "staff-accountant-2", "role": "accountant"},
        {"key": "staff-accountant-1", "role": "accountant"},
        {"key": "staff-readonly", "role": "read_only"},
    ]
    assert bill_payers(staff) == ["staff-accountant-1", "staff-accountant-2"]
    assert bill_payers(staff[:2]) == ["staff-admin"]
    with pytest.raises(ValueError):
        bill_payers(staff[1:2])
    for scale, expected in (
        ("full", ["staff-accountant-1", "staff-accountant-2"]),
        ("small", ["staff-admin"]),
    ):
        listed = [
            {"key": key, "role": role} for key, _, role in params.SCALES[scale].staff
        ]
        assert bill_payers(listed) == expected


def test_monthly_interest_rounds_down() -> None:
    """A month's interest is the balance times the yearly basis points over
    120,000, rounded down; under a cent it is nothing."""
    assert monthly_interest(120_000, 100) == 100
    assert monthly_interest(81_214_371, 376) == 254_471
    assert monthly_interest(119_999, 1) == 0
    assert monthly_interest(239_999, 1) == 1
    assert monthly_interest(0, 450) == 0


def test_day_offset_undoes_day_string() -> None:
    """A date written by day_string reads back as the same day count."""
    assert day_offset("2025-01-01") == 0
    assert day_offset("2025-03-01") == 59
    assert day_offset("2026-12-31") == 729
    assert all(day_offset(day_string(day)) == day for day in range(730))


def test_month_label_is_year_and_month() -> None:
    """Months count from January 2025 and are labelled YYYY-MM."""
    assert [month_label(month) for month in (0, 1, 11, 12, 23)] == [
        "2025-01",
        "2025-02",
        "2025-12",
        "2026-01",
        "2026-12",
    ]


def test_bank_parameters_are_the_specified_ones() -> None:
    """The eleven bank parameters are the spec's numbers, which the checks
    above write out for themselves."""
    assert params.BANK_SEED_OFFSET == 2_000_003
    assert params.APPROVAL_LAG_DAYS_RANGE == (1, 6)
    assert params.PAYMENT_LAG_DAYS_RANGE == (3, 26)
    assert params.ACH_PERCENT == 60
    assert params.ACH_CLEAR_DAYS_RANGE == (1, 3)
    assert params.CHECK_CLEAR_DAYS_RANGE == (3, 21)
    assert params.BANK_FEE_DOLLARS_RANGE == (10, 36)
    assert params.INTEREST_BPS_RANGE == (50, 451)
    assert params.DEPOSIT_LAG_DAYS == DEPOSIT_LAG
    assert list(params.DEPOSIT_LAG_DAYS) == ["ach", "card", "check"]
    assert params.TRANSFER_DAY == 25
    assert params.FIRST_CHECK_NUMBER == FIRST_CHECK
    # Every way an owner can pay has a deposit lag.
    assert sorted(params.DEPOSIT_LAG_DAYS) == sorted(
        method for _, method in params.PAYMENT_METHODS
    )

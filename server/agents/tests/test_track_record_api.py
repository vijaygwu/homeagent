"""GET /api/agent-track-record (docs/specs/a1-agent-track-record.md, "The
reading", criteria 12 to 16, 20 and 23): what the checks came to, what would
have gone wrong with nobody looking, and what became of the 14 kinds of
proposal. The bound itself is test_bound.py's, and the measurement beside a
kind test_measured.py's.

Every test is rolled back; none starts a thread.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from pytest_django.fixtures import Settings

from accounts.bootstrap import create_company
from actions.models import AutonomySetting
from actions.tests.world import ROLES, World, table_counts, table_rows
from agents.bound import most_in_100
from agents.model import CURRENT_PROMPT
from agents.tests.check_support import (
    STAND_IN,
    TRACK_RECORD,
    Read,
    approve,
    check,
    opened,
    read_bill,
    record_by_hand,
    reject,
    report,
    settle,
    track_record,
    version_of,
)
from agents.tests.support import Inbox
from agents.tests.test_records_api import by_kind, records
from agents.tests.track_rows import MADE_UP, NUMBERS, rows_of_every_kind
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from tenancy.context import set_company

Json = dict[str, Any]
# How many statements the reading sends, a signed-in request's own among
# them, whatever the company holds.
# Measured by the test that holds it.
STATEMENTS = 30
MODEL = "claude-opus-5-5"

# The 14 kinds in the order of the cards: the agent, the command, and what
# the page says of letting the agent act alone. Written out here and not
# imported.
KINDS = [
    ("Invoice agent", "record_vendor_invoice", "not_yet"),
    (
        "Lender questionnaire agent",
        "finalize_lender_questionnaire",
        "only_proposes",
    ),
    ("Board report agent", "make_board_packet", "runner_refuses"),
    ("Close agent", "match_bank_statement", "runner_refuses"),
    ("Close agent", "record_bank_item", "only_proposes"),
    ("Close agent", "reconcile_bank_account", "runner_refuses"),
    ("Close agent", "close_period", "runner_refuses"),
    ("Inspection agent", "record_inspection_finding", "only_proposes"),
    ("Inspection agent", "close_violation", "only_proposes"),
    ("Inspection agent", "make_violation_notice", "only_proposes"),
    ("Owner reply agent", "finalize_owner_reply", "only_proposes"),
    ("Homeowner assistant", "post_assistant_answer", "only_proposes"),
    (
        "Architectural request agent",
        "record_architectural_decide_by_day",
        "only_proposes",
    ),
    ("Onboarding agent", "record_association_rules", "only_proposes"),
]
# The kinds whose rows name no model, and those whose rows tell a change
# from a rejection.
OF_CODE = {
    "match_bank_statement",
    "record_bank_item",
    "reconcile_bank_account",
    "close_period",
    "close_violation",
    "make_violation_notice",
}
TELL_CHANGES = {
    "record_vendor_invoice",
    "finalize_lender_questionnaire",
    "finalize_owner_reply",
}


def _today() -> str:
    return datetime.datetime.now(datetime.UTC).date().isoformat()


def _sum(made_by: str, **numbers: int) -> Json:
    """The numbers of "with nobody looking" of a real model or of the
    stand-in: zeros but for those named."""
    return {
        "made_by": made_by,
        "total": 0,
        "total_cents": 0,
        "reported": 0,
        "reported_cents": 0,
        "then_right": 0,
        "then_right_cents": 0,
        "refused_anyway": 0,
        **numbers,
    }


def _kind(body: Json, command: str) -> Json:
    (found,) = [kind for kind in body["kinds"] if kind["command"] == command]
    held: Json = found
    return held


# --- The bill in the books and the answer that stands (criterion 12) ----------------------


@pytest.mark.django_db
def test_a_bill_that_is_not_the_answer_that_stands_is_told(inbox: Inbox) -> None:
    """protects=criterion 12: where a second person overrules the first, or a
    bill was recorded with other figures, the books hold a bill that is not
    the right one, and the product says so in both places;
    fails_when=after either change of mind the bill recorded before it is
    not in `books_differ` with the field that differs, on the page of the
    record or on its email; one is there after the first ruling where the
    bill is what the person entered or what the agent proposed; one is there
    for its description alone or with no bill recorded; or one recorded with
    another amount than the person entered is not there after the first
    ruling, or stays when the second makes its own values the answer;
    no_claim=one field, the amount; the comparison of each field is
    test_invoice_checks_rule.py's.
    """
    client = inbox.world.client("read_only")
    set_company(inbox.company_id)

    def differ(*reads: Read) -> dict[UUID, list[str]]:
        """What the page of the record says, which each email must too."""
        body = track_record(client)["checks"]
        listed = {UUID(row["email_id"]): row for row in body["books_differ"]}
        assert body["books_differ_total"] == len(listed) == len(body["books_differ"])
        for read in reads:
            own = opened(client, read.email_id)["books_differ"]
            row = listed.get(read.email_id)
            assert own == (
                None
                if row is None
                else {"bill_id": row["bill_id"], "differs": row["differs"]}
            )
        set_company(inbox.company_id)
        return {email_id: row["differs"] for email_id, row in listed.items()}

    by_hand, approved, other, no_bill = (read_bill(inbox) for _ in range(4))
    entered: dict[str, Any] = {"amount_cents": 105_000}
    checked = {
        read.email_id: check(inbox, read, **entered)
        for read in (by_hand, approved, other, no_bill)
    }
    every = (by_hand, approved, other, no_bill)
    assert differ(*every) == {}

    # The person was right, and recorded what they had entered, with a
    # description of their own.
    settle(inbox, checked[by_hand.email_id], "agent_wrong")
    reject(inbox, by_hand)
    bill_id = record_by_hand(inbox, by_hand, **entered)
    # The agent was right, and its own proposal was approved.
    settle(inbox, checked[approved.email_id], "agent_right")
    approve(inbox, approved)
    # Two that nothing was recorded for.
    settle(inbox, checked[other.email_id], "agent_wrong")
    settle(inbox, checked[no_bill.email_id], "agent_wrong")
    reject(inbox, no_bill)
    assert differ(*every) == {}

    # The agent's own amount is recorded where the person was right.
    reject(inbox, other)
    record_by_hand(inbox, other)
    assert differ(*every) == {other.email_id: ["amount"]}

    settle(inbox, checked[other.email_id], "agent_right", "manager")
    assert differ(*every) == {}
    settle(inbox, checked[no_bill.email_id], "agent_right", "manager")
    assert differ(*every) == {}
    settle(inbox, checked[by_hand.email_id], "agent_right", "manager")
    assert differ(*every) == {by_hand.email_id: ["amount"]}
    settle(inbox, checked[approved.email_id], "agent_wrong", "manager")
    assert differ(*every) == {
        by_hand.email_id: ["amount"],
        approved.email_id: ["amount"],
    }
    (row,) = [
        one
        for one in track_record(client)["checks"]["books_differ"]
        if one["email_id"] == str(by_hand.email_id)
    ]
    # The bill as the books hold it, and not as either answer.
    assert (row["bill_id"], row["amount_cents"], row["invoice_number"]) == (
        str(bill_id),
        105_000,
        by_hand.payload["invoice_number"],
    )
    assert row["vendor"] == {"id": str(inbox.vendor_id), "name": inbox.vendor_name}
    assert row["association"]["id"] == str(inbox.association_id)


# --- A mistake reported later (criterion 13) --------------------------------------------------


@pytest.mark.django_db
def test_a_mistake_turns_a_picked_bill_and_no_other_count(inbox: Inbox) -> None:
    """protects=criterion 13: a mistake found after the bill was recorded
    counts against the agent where the bill was picked, and is told and not
    counted where it was not;
    fails_when=a picked bill with a mistake stays right, though its check was
    the same or its ruling says that the agent was right; one that was not
    picked moves a count; or either is not in the list with its fields and
    its note;
    no_claim=one of each of the three.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    same, ruled, free = (
        read_bill(inbox),
        read_bill(inbox),
        read_bill(inbox, drawn=False),
    )
    check(inbox, same)
    settle(inbox, check(inbox, ruled, amount_cents=1), "agent_right")
    for read in (same, ruled, free):
        approve(inbox, read)

    def counted() -> tuple[int, int, int]:
        counts = version_of(track_record(client))
        set_company(inbox.company_id)
        return counts["checked"], counts["right"], counts["wrong"]

    assert counted() == (2, 2, 0)
    for read, after in ((free, (2, 2, 0)), (same, (2, 1, 1)), (ruled, (2, 0, 2))):
        report(inbox, read, ["account"], "It was the pool.")
        assert counted() == after
    told = track_record(client)["on_auto"]
    assert {row["email_id"] for row in told["bills"]} == {
        str(read.email_id) for read in (same, ruled, free)
    }
    for row in told["bills"]:
        assert (row["why"], row["fields"], row["reason"]) == (
            "reported",
            ["account"],
            "It was the pool.",
        )
    assert opened(client, same.email_id)["check_state"] == "wrong"
    assert opened(client, free.email_id)["check_state"] is None


# --- One version and another (criterion 14) ---------------------------------------------------


@pytest.mark.django_db
def test_each_version_has_its_own_record(inbox: Inbox, settings: Settings) -> None:
    """protects=criterion 14: what one version was found to be is said of no
    other;
    fails_when=a version in use that nobody has checked reads anything but
    0 with no bound, or is not the first; the three right of the version
    before it or the two wrong of the stand-in are counted under another, or
    together; a bound is not of its own count; or the version in use is not
    shown with its own passed measurement;
    no_claim=the bills of the version before are written here: no real model
    has read one.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    settings.INVOICE_AGENT_MODEL = MODEL
    for _ in range(3):
        check(inbox, read_bill(inbox, version=(MODEL, "v2")))
    # Two that were decided without the check, which count as wrong.
    for decide in (approve, reject):
        decide(inbox, read_bill(inbox))
    # An eval's coding holds no draw and is in no count.
    read_bill(inbox, drawn=None)

    body = track_record(client)
    versions = body["checks"]["versions"]
    assert [
        (one["model"], one["prompt_version"], one["by"], one["running"])
        for one in versions
    ] == [
        (MODEL, "v3", "model", True),
        (MODEL, "v2", "model", False),
        (*STAND_IN, "stand_in", False),
    ]
    counts = [
        {name: one[name] for name in ("checked", "right", "wrong", "skipped")}
        for one in versions
    ]
    assert counts == [
        {"checked": 0, "right": 0, "wrong": 0, "skipped": 0},
        {"checked": 3, "right": 3, "wrong": 0, "skipped": 0},
        {"checked": 2, "right": 0, "wrong": 2, "skipped": 2},
    ]
    # Of the table of the spec: 3 checked and none wrong is 64.
    assert [one["most_in_100"] for one in versions] == [None, 64, 100]
    assert most_in_100(3, 0) == 64
    day = _today()
    assert [(one["first_on"], one["last_on"]) for one in versions] == [
        (None, None),
        (day, day),
        (day, day),
    ]
    assert body["checks"]["one_in"] == 5
    # The older version's measurement is not the one shown.
    (kind,) = [
        kind for kind in body["kinds"] if kind["command"] == "record_vendor_invoice"
    ]
    assert kind["measured"] == {
        "on": "2026-12-23",
        "model": MODEL,
        "prompt_version": "v3",
        "right": 500,
        "of": 500,
        "missed_since": None,
    }


# --- With nobody looking (criterion 15) ---------------------------------------------------------


@pytest.mark.django_db
def test_what_would_have_gone_wrong_with_nobody_looking(inbox: Inbox) -> None:
    """protects=criterion 15: the bills people stopped or found wrong are
    listed with what they were, picked or not;
    fails_when=one that was turned down, found wrong or reported is missing,
    or has another `why`, field, reason, name or amount; one that nobody
    found anything against is there; one the books would have refused, whose
    vendor and number stand on another bill, is in the list or its sum, or
    is not counted beside; or one that a second ruling found right stays;
    no_claim=one or two of each; a bill that a person records by hand after
    turning the agent's down is that email's own and refuses nothing.
    """
    world = inbox.world
    client = world.client("read_only")
    set_company(inbox.company_id)
    turned_down = read_bill(inbox, drawn=False, amount_cents=1_000)
    reject(inbox, turned_down, "This is not our vendor.")
    unsaid = read_bill(inbox, amount_cents=20_000)
    reject(inbox, unsaid, role="accountant")
    # The bill a person then recorded from the same email does not make it
    # one that the books would have refused.
    record_by_hand(inbox, unsaid, amount_cents=20_001)
    found_wrong = read_bill(inbox, amount_cents=300_000)
    check_id = check(
        inbox,
        found_wrong,
        amount_cents=30_000,
        expense_account_id=str(inbox.account_id("expense_roofing")),
    )
    settle(inbox, check_id, "agent_wrong")
    reported = read_bill(inbox, drawn=False, amount_cents=4_000_000)
    approve(inbox, reported)
    report(inbox, reported, ["vendor"])
    # Nothing was found against these.
    approve(inbox, read_bill(inbox, drawn=False))
    check(inbox, read_bill(inbox))
    check(inbox, read_bill(inbox), amount_cents=2)
    # The number stands on another bill of that vendor already.
    number = inbox.number()
    executed(
        "record_vendor_invoice",
        {**reported.payload, "invoice_number": number, "description": "By hand"},
        inbox.admin,
    )
    refused = read_bill(inbox, drawn=False, invoice_number=number)
    reject(inbox, refused, "We have this one.")

    def row(read: Read, why: str, by: str, **more: Any) -> Json:
        return {
            "email_id": str(read.email_id),
            "subject": opened(client, read.email_id)["subject"],
            "vendor": {"id": str(inbox.vendor_id), "name": inbox.vendor_name},
            "association": {
                "id": str(inbox.association_id),
                "name": inbox.association_name,
            },
            "amount_cents": read.payload["amount_cents"],
            "why": why,
            "fields": [],
            "reason": None,
            "by": world.emails[by],
            "on": _today(),
            "made_by": "stand_in",
            "model": STAND_IN[0],
            "prompt_version": STAND_IN[1],
            **more,
        }

    expected = {
        turned_down.email_id: row(
            turned_down, "turned_down", "manager", reason="This is not our vendor."
        ),
        unsaid.email_id: row(unsaid, "turned_down", "accountant"),
        found_wrong.email_id: row(
            found_wrong, "found_wrong", "accountant", fields=["amount", "account"]
        ),
        reported.email_id: row(reported, "reported", "accountant", fields=["vendor"]),
    }
    told = track_record(client)["on_auto"]
    assert {UUID(one["email_id"]): one for one in told["bills"]} == expected
    assert len(told["bills"]) == 4
    assert told["sums"] == [
        _sum("model"),
        _sum(
            "stand_in",
            total=4,
            total_cents=1_000 + 20_000 + 300_000 + 4_000_000,
            reported=1,
            reported_cents=4_000_000,
            refused_anyway=1,
        ),
    ]

    set_company(inbox.company_id)
    settle(inbox, check_id, "agent_right", "manager")
    told = track_record(client)["on_auto"]
    assert told["sums"][1] == _sum(
        "stand_in",
        total=3,
        total_cents=4_021_000,
        reported=1,
        reported_cents=4_000_000,
        refused_anyway=1,
    )
    assert str(found_wrong.email_id) not in {one["email_id"] for one in told["bills"]}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("first", "second", "why", "numbers"),
    [
        (
            "agent_wrong",
            "agent_right",
            "turned_down_then_right",
            {"then_right": 1, "then_right_cents": 125_000},
        ),
        (
            "agent_right",
            "agent_wrong",
            "found_wrong",
            {"total": 1, "total_cents": 125_000},
        ),
    ],
)
def test_a_bill_turned_down_and_ruled_on_twice_has_the_cause_that_counts(
    inbox: Inbox, first: str, second: str, why: str, numbers: dict[str, int]
) -> None:
    """protects=criterion 15: a bill that counts as right on the page is not
    among what would have gone wrong on the same page;
    fails_when=a bill that was ruled wrong and turned down, and that a second
    person then ruled right, is listed as turned down or is in the count or
    the sum of what went wrong; it is not listed or not counted apart; its
    row tells of a field, or of anyone but the person who turned it down,
    with what was written then; or one that the second ruling found wrong is
    anything but found wrong;
    no_claim=a bill that was checked, never ruled wrong, and then turned
    down stays `turned_down`.
    """
    client = inbox.world.client("read_only")
    set_company(inbox.company_id)
    read = read_bill(inbox, amount_cents=125_000)
    check_id = check(inbox, read, amount_cents=105_000)
    settle(inbox, check_id, first)
    reject(inbox, read, "The check found it wrong", role="accountant")

    def told() -> tuple[Json, list[Json], Json]:
        body = track_record(client)
        set_company(inbox.company_id)
        (row,) = body["on_auto"]["bills"]
        return row, body["on_auto"]["sums"], version_of(body)

    before, _, _ = told()
    assert (
        before["why"]
        == {
            "agent_wrong": "found_wrong",
            "agent_right": "turned_down",
        }[first]
    )

    settle(inbox, check_id, second, "manager")
    row, sums, counts = told()
    assert row["why"] == why
    assert sums == [_sum("model"), _sum("stand_in", **numbers)]
    right = second == "agent_right"
    assert (counts["right"], counts["wrong"]) == ((1, 0) if right else (0, 1))
    assert (row["fields"], row["reason"], row["by"]) == (
        ([], "The check found it wrong", inbox.world.emails["accountant"])
        if right
        else (["amount"], None, inbox.world.emails["manager"])
    )


@pytest.mark.django_db
def test_a_real_models_bills_are_never_added_to_the_stand_ins(inbox: Inbox) -> None:
    """protects=track record rule 5: nothing the stand-in made counts for an
    agent, in what would have gone wrong and in the kinds of proposals;
    fails_when=a number of the one holds a bill of the other, in either
    direction; a row does not say which of the two made it; or the invoice
    agent's kind has one version for both;
    no_claim=what the page adds together itself.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    real = (MODEL, CURRENT_PROMPT.version)
    of_model = [
        read_bill(inbox, drawn=False, version=real, amount_cents=amount)
        for amount in (100, 2_000)
    ]
    of_stand_in = read_bill(inbox, drawn=False, amount_cents=30_000)
    for read in (*of_model, of_stand_in):
        reject(inbox, read)
    body = track_record(client)
    assert body["on_auto"]["sums"] == [
        _sum("model", total=2, total_cents=2_100),
        _sum("stand_in", total=1, total_cents=30_000),
    ]
    assert {row["email_id"]: row["made_by"] for row in body["on_auto"]["bills"]} == {
        **{str(read.email_id): "model" for read in of_model},
        str(of_stand_in.email_id): "stand_in",
    }
    rejected = [
        (version["by"], version["rejected"])
        for version in _kind(body, "record_vendor_invoice")["versions"]
        if version["rejected"]
    ]
    assert rejected == [("model", 2), ("stand_in", 1)]


@pytest.mark.django_db
def test_sixty_bills_are_all_counted_and_fifty_are_shown(inbox: Inbox) -> None:
    """protects=criterion 15: the count and the sum are of every bill, and a
    list that holds fewer says so by them;
    fails_when=of 60 bills turned down the total or the sum is of those
    shown, more or fewer than 50 are shown, or they are not the newest,
    newest first;
    no_claim=nothing of the page.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    reads = [
        read_bill(inbox, drawn=False, amount_cents=1_000 + place) for place in range(60)
    ]
    for read in reads:
        reject(inbox, read)
    told = track_record(client)["on_auto"]
    assert [row["email_id"] for row in told["bills"]] == [
        str(read.email_id) for read in reversed(reads[10:])
    ]
    assert told["sums"] == [
        _sum("model"),
        _sum("stand_in", total=60, total_cents=60 * 1_000 + sum(range(60))),
    ]


# --- The 14 kinds (criterion 16) ------------------------------------------------------------------


def _statuses(body: Json) -> dict[str, tuple[int, int, int]]:
    """What became of each kind, over all its versions."""
    return {
        kind["command"]: (
            sum(one["waiting"] for one in kind["versions"]),
            sum(one["as_proposed"] for one in kind["versions"]),
            sum(one["rejected"] for one in kind["versions"]),
        )
        for kind in body["kinds"]
    }


@pytest.mark.django_db
def test_each_of_the_fourteen_kinds_has_its_own_numbers(world: World) -> None:
    """protects=criterion 16: the page says of each kind what became of its
    proposals, and of no other;
    fails_when=with 42 numbers that are all different, one is under another
    kind, another agent, another status or another version; a kind is
    missing, twice or in another place; a kind says that a person's change
    is known where the rows cannot tell; one says anything else of letting
    the agent act alone; or the sums are not the cards', agent by agent,
    but for the notices of a violation;
    no_claim=the rows are written by SQL, since the agents' own fixtures do
    not make 903 proposals in a test's time; the drafts a person finalized
    with changes, and with none, are test_records_api.py's.
    """
    client = world.client("accountant")
    set_company(world.company.id)
    before = _statuses(track_record(client))
    set_company(world.company.id)
    rows_of_every_kind(world)
    body = track_record(client)
    assert [
        (kind["agent"], kind["command"], kind["auto"]) for kind in body["kinds"]
    ] == KINDS
    assert list(NUMBERS) == [command for _, command, _ in KINDS]

    after = _statuses(body)
    assert {
        command: tuple(
            now - then
            for now, then in zip(after[command], before[command], strict=True)
        )
        for command in after
    } == NUMBERS
    for command, (waiting, approved, rejected) in NUMBERS.items():
        versions = _kind(body, command)["versions"]
        tells = command in TELL_CHANGES
        for one in versions:
            assert (one["changed"] is None) is not tells, command
        if command in OF_CODE:
            assert [
                (one["model"], one["prompt_version"], one["by"], one["running"])
                for one in versions
            ] == [(None, None, "code", True)]
            continue
        (made,) = [
            one for one in versions if (one["model"], one["prompt_version"]) == MADE_UP
        ]
        assert made == {
            "model": MADE_UP[0],
            "prompt_version": MADE_UP[1],
            "by": "model",
            "running": False,
            "waiting": waiting,
            "as_proposed": approved,
            "changed": 0 if tells else None,
            "rejected": rejected,
        }

    # The cards, agent by agent.
    cards = by_kind(records(client))
    sums = {
        "invoice_coding": ["record_vendor_invoice"],
        "questionnaire_draft": ["finalize_lender_questionnaire"],
        "board_report_draft": ["make_board_packet"],
        "close_preparation": [
            "match_bank_statement",
            "record_bank_item",
            "reconcile_bank_account",
            "close_period",
        ],
        "photograph_reading": ["record_inspection_finding"],
        "owner_reply_draft": ["finalize_owner_reply"],
        "assistant_reading": ["post_assistant_answer"],
        "architectural_reading": ["record_architectural_decide_by_day"],
        "sheet_reading": ["record_association_rules"],
    }
    assert set(cards) == set(sums)
    for card, commands in sums.items():
        assert (
            cards[card]["waiting"],
            cards[card]["as_proposed"],
            cards[card]["rejected"],
        ) == tuple(map(sum, zip(*(after[one] for one in commands), strict=True))), card
    # The closings have three counts of their own on the Inspection agent's.
    assert (
        cards["photograph_reading"]["closings_waiting"],
        cards["photograph_reading"]["closings_as_proposed"],
        cards["photograph_reading"]["closings_rejected"],
    ) == after["close_violation"]


@pytest.mark.django_db
def test_a_bill_recorded_by_hand_after_a_rejection_is_a_change(inbox: Inbox) -> None:
    """protects="The agents' cards": a rejected bill that a person then
    recorded from the same email was carried out another way, on the page of
    the record as on the agent's card;
    fails_when=it is counted as rejected, twice or not at all, or the two
    readings say different things;
    no_claim=one of each.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    left, changed, approved, _ = (read_bill(inbox) for _ in range(4))
    reject(inbox, left)
    reject(inbox, changed)
    record_by_hand(inbox, changed, amount_cents=105_000)
    approve(inbox, approved)
    (version,) = [
        one
        for one in _kind(track_record(client), "record_vendor_invoice")["versions"]
        if (one["model"], one["prompt_version"]) == STAND_IN
    ]
    counts = {
        name: version[name]
        for name in ("waiting", "as_proposed", "changed", "rejected")
    }
    assert counts == {"waiting": 1, "as_proposed": 1, "changed": 1, "rejected": 1}
    card = by_kind(records(client))["invoice_coding"]
    assert {name: card[name] for name in counts} == counts


# --- Who reads it, and what it sends (criteria 20 and 23) -------------------------------------------


@pytest.mark.django_db
def test_nothing_of_the_piece_turns_an_agent_on(inbox: Inbox) -> None:
    """protects=criterion 20: the record is read by a person who decides, and
    decides nothing itself;
    fails_when=a row of `autonomy_setting` is written, changed or taken away
    by a reading, a check, a ruling, a report or a decision, whatever they
    find;
    no_claim=the pages are the web's tests'.
    """
    client = inbox.world.client("admin")
    set_company(inbox.company_id)
    AutonomySetting.objects.create(
        company_id=inbox.company_id,
        command_name="record_vendor_invoice",
        level="suggest",
    )
    before = table_rows()["autonomy_setting"]
    assert before
    for _ in range(5):
        right = read_bill(inbox)
        check(inbox, right)
        approve(inbox, right)
    wrong = read_bill(inbox)
    check_id = check(inbox, wrong, amount_cents=1)
    settle(inbox, check_id, "agent_wrong")
    settle(inbox, check_id, "agent_right", "manager")
    reject(inbox, wrong)
    report(inbox, right, ["amount"])
    counts = version_of(track_record(client))
    assert (counts["checked"], counts["right"], counts["wrong"]) == (6, 5, 1)
    set_company(inbox.company_id)
    assert table_rows()["autonomy_setting"] == before


def _a_new_company() -> ApiClient:
    """A client signed in to a company with no row of an agent."""
    email = f"bare-{uuid4().hex[:12]}@example.com"
    create_company("Bare Company", email, PASSWORD)
    client = ApiClient()
    assert client.login(email).status_code == 200
    return client


@pytest.mark.django_db
def test_the_reading_sends_as_many_statements_for_nothing_as_for_everything(
    inbox: Inbox, two_companies: TwoCompanies
) -> None:
    """protects=criterion 23: the number of statements is fixed, and nothing
    crosses from one company to another;
    fails_when=a company with no row, one with a few and one with hundreds
    of proposals, checks, rulings, mistakes and bills do not send the same
    number; or a new company, or the fixture's second, is given a count, a
    sum or a row of the first's;
    no_claim=how long one takes. The number is `STATEMENTS`, and one more or
    one fewer fails too.
    """
    world = inbox.world
    client = world.client("accountant")
    bare = _a_new_company()
    other = ApiClient()
    assert other.login(two_companies.b.admin_email).status_code == 200

    def asked(by: ApiClient) -> tuple[int, Json]:
        with CaptureQueriesContext(connection) as captured:
            body = track_record(by)
        return len(captured.captured_queries), body

    number, nothing = asked(bare)
    assert nothing["checks"]["to_check_total"] == 0
    assert nothing["on_auto"] == {
        "bills": [],
        "sums": [_sum("model"), _sum("stand_in")],
    }
    assert {counts for counts in _statuses(nothing).values()} == {(0, 0, 0)}
    (running,) = nothing["checks"]["versions"]
    assert (running["running"], running["checked"], running["most_in_100"]) == (
        True,
        0,
        None,
    )
    theirs = asked(other)

    set_company(inbox.company_id)
    assert asked(client)[0] == number
    set_company(inbox.company_id)
    rows_of_every_kind(world)
    for verdict in ("agent_right", "agent_wrong"):
        read = read_bill(inbox)
        settle(inbox, check(inbox, read, amount_cents=1), verdict)
        reject(inbox, read)
        record_by_hand(inbox, read, amount_cents=2)
        carried_out = read_bill(inbox)
        approve(inbox, carried_out)
        report(inbox, carried_out, ["amount"])
        read_bill(inbox)
    full = asked(client)
    assert full[1]["checks"]["books_differ_total"] == 2
    assert sum(one["total"] for one in full[1]["on_auto"]["sums"]) > 24
    assert full[0] == number

    assert asked(bare) == (number, nothing)
    assert asked(other) == theirs
    assert theirs[0] == number
    assert number == STATEMENTS


@pytest.mark.django_db
def test_the_reading_reads(inbox: Inbox, api_client: ApiClient) -> None:
    """protects="The reading": any signed-in member of the staff may read it,
    and reading changes nothing;
    fails_when=it answers anything but 401 with no session, or anything but
    200 and the same to one of the four roles; another method is answered;
    or a statement of it writes, or locks, or leaves a row or an entry of
    the log;
    no_claim=the session's own row is the session's.
    """
    world = inbox.world
    read = read_bill(inbox)
    settle(inbox, check(inbox, read, amount_cents=1), "agent_wrong")
    read_bill(inbox)
    assert api_client.get(TRACK_RECORD).status_code == 401
    assert api_client.post(TRACK_RECORD, {}).status_code in (401, 405)
    clients = {role: world.client(role) for role in ROLES}
    set_company(inbox.company_id)
    counts, rows = table_counts(), table_rows()

    statements: list[str] = []
    answers = []
    for role, client in clients.items():
        with CaptureQueriesContext(connection) as captured:
            answers.append(track_record(client))
        statements += [entry["sql"] for entry in captured.captured_queries]
        assert client.post(TRACK_RECORD, {}).status_code == 405, role
    assert all(answer == answers[0] for answer in answers)
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    set_company(inbox.company_id)
    assert table_counts() == counts
    assert table_rows() == rows


@pytest.mark.django_db
def test_the_lists_to_work_through_name_the_email_alone(inbox: Inbox) -> None:
    """protects="The reading": the bills that wait for a check and those that
    wait for a ruling are listed for whoever works through them, oldest
    first, and one that waits for a check says nothing of its answer;
    fails_when=a bill is in the wrong list, in both or in none; the order is
    not that of the days they came; a total is not the number; or a row
    holds a name more than its email's id, subject and day;
    no_claim=two of each.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    later = read_bill(inbox, email={"received_date": "2025-03-12"})
    first = read_bill(inbox, email={"received_date": "2025-03-04"})
    differs = [
        read_bill(inbox, email={"received_date": day})
        for day in ("2025-03-11", "2025-03-02")
    ]
    for read in differs:
        check(inbox, read, amount_cents=1)
    check(inbox, read_bill(inbox))
    reject(inbox, read_bill(inbox))
    read_bill(inbox, drawn=False)

    body = track_record(client)["checks"]

    def rows(*reads: Read) -> list[Json]:
        found = []
        for read in reads:
            email = opened(client, read.email_id)
            found.append(
                {
                    "email_id": email["id"],
                    "subject": email["subject"],
                    "received_date": email["received_date"],
                }
            )
        return found

    assert body["to_check"] == rows(first, later)
    assert body["to_settle"] == rows(*reversed(differs))
    assert (body["to_check_total"], body["to_settle_total"]) == (2, 2)
    counts = version_of(track_record(client))
    assert (counts["to_check"], counts["to_settle"]) == (2, 2)

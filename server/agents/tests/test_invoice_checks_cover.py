"""What hides the invoice agent's answer until a person has checked it
(docs/specs/a1-agent-track-record.md, "What hides the answer", criteria 17,
18 and 26).

Each reading of the product that shows a proposal of the invoice agent, or
anything worked out from one, is asked here whole, and every word and number
of its response is looked at: not the fields a test would think of. A reading
that is added later belongs in `READINGS`.

The Audit log and `GET /api/proposals` list every entry and every proposal,
and withhold the details of a covered one. They have tests of their own at
the end: the log also holds how the test made its associations and vendors.
"""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction
from django.db.models import QuerySet
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from actions.execute import CommandOutcome, execute
from actions.models import Proposal
from agents import checks
from agents.invoice import _agent, code_emails
from agents.model import ModelReply
from agents.models import InvoiceCoding
from agents.tests.check_support import (
    Read,
    approve,
    check,
    opened,
    read_bill,
    record_by_hand,
    reject,
    try_check,
    try_report,
)
from agents.tests.support import Inbox, ScriptedInvoiceModel
from audit.models import AuditEntry
from conftest import (
    ApiClient,
    TwoCompanies,
    executed,
    run_command,
    staff_actor,
)
from ledger.models import Account, VendorBill
from ledger.tests.books import new_association, set_up_payload
from tenancy.context import set_company
from tenancy.models import Association, Vendor
from vendorportal.tests.submission_support import (
    STAFF,
    Sender,
    new_sender,
    record,
    sent,
)
from work.tests.support import board, item, items_of, queue, square, target

Json = dict[str, Any]

# How many statements each reading that asks what is covered sends, a
# signed-in request's own among them, for 3 covered bills and for 30. Measured
# by the test that holds it.
STATEMENTS = {
    "queue": 37,
    "board": 23,
    "waiting": 28,
    "associations": 20,
    "inbox": 14,
    "email": 14,
    "runs": 20,
    "run": 13,
    "submission": 11,
    "log": 13,
    "log, one association": 18,
    "proposals": 7,
}

# A time as a response writes it, in UTC to the microsecond.
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z")

# An email whose own text names nothing of the bill.
SILENT = {
    "from_address": "Billing <billing@example.com>",
    "subject": "Our latest bill",
    "body": "Our latest bill is attached. Please pay it when you can.",
}
# The names of what the agent finds, as `_found_in` gives them.
EVERYTHING = {
    "association",
    "vendor",
    "account",
    "fund",
    "number",
    "date",
    "amount",
    "description",
}
# What each reading gives of a bill once a person has checked it, which is
# what it gives of every other. Some hold a count alone: the board and the
# list of the associations name every association, asked or not, and what they
# say of a bill is that one more waits there; the agents' cards count
# proposals; and the track record names a bill to check, or one that was
# right, by its email alone.
SHOWN_AFTER = {
    "inbox": {"association", "vendor", "amount"},
    "email": EVERYTHING,
    "queue": {"association", "vendor", "number", "amount"},
    "board": set(),
    "waiting": set(),
    "associations": set(),
    "runs": {"number", "date", "amount"},
    "run": EVERYTHING - {"description"},
    "records": set(),
    "track record": set(),
}


def _readings(client: ApiClient, email_id: UUID, coding_id: UUID) -> dict[str, Json]:
    """The whole response of each reading, under its name."""
    paths = {
        "inbox": "/api/invoice-emails",
        "email": f"/api/invoice-emails/{email_id}",
        "queue": "/api/work/queue?scope=all",
        "board": "/api/work/board?scope=all",
        "waiting": "/api/work/waiting",
        "associations": "/api/work/associations",
        "runs": "/api/agent-runs",
        "run": f"/api/agent-runs/invoice-coding:{coding_id}",
        "records": "/api/agent-records",
        "track record": "/api/agent-track-record",
    }
    assert set(paths) == set(SHOWN_AFTER)
    bodies = {}
    for name, path in paths.items():
        response = client.get(path)
        assert response.status_code == 200, (name, response.content)
        bodies[name] = response.json()
    return bodies


def _leaves(value: Any) -> Iterator[Any]:
    """Every name, word and number of a response."""
    if isinstance(value, dict):
        for name, held in value.items():
            yield name
            yield from _leaves(held)
    elif isinstance(value, list):
        for held in value:
            yield from _leaves(held)
    else:
        yield value


@dataclass(frozen=True)
class Answer:
    """What the agent finds in an email, as a test chooses it."""

    association_id: UUID
    vendor_id: UUID
    account_role: str
    invoice_number: str
    invoice_date: str
    amount_cents: int
    description: str
    # The same day and the same amount in the other forms they are written in.
    dates: tuple[str, ...]
    amounts: tuple[str, ...]

    def fields(self) -> Json:
        """The fields of the model's answer."""
        return {
            "association_id": str(self.association_id),
            "vendor_id": str(self.vendor_id),
            "account_role": self.account_role,
            "invoice_number": self.invoice_number,
            "invoice_date": self.invoice_date,
            "amount_cents": self.amount_cents,
            "description": self.description,
        }


def _found_in(body: Json, answer: Answer) -> set[str]:
    """The names of what a response tells of an answer. An id, a name, a
    number, a day, an amount and a description are looked for anywhere in a
    word; an account's code, its name and its fund's, which are ordinary
    words, as a whole one."""
    account = Account.objects.select_related("fund").get(
        association_id=answer.association_id, role=answer.account_role
    )
    association = Association.objects.get(pk=answer.association_id)
    vendor = Vendor.objects.get(pk=answer.vendor_id)
    within: dict[str, tuple[str, ...]] = {
        "association": (str(association.id), association.name),
        "vendor": (str(vendor.id), vendor.name),
        "account": (str(account.id),),
        "number": (answer.invoice_number,),
        "date": (answer.invoice_date, *answer.dates),
        "amount": answer.amounts,
        "description": (answer.description,),
    }
    whole: dict[str, tuple[Any, ...]] = {
        "account": (account.code, account.name, account.role),
        "fund": (str(account.fund_id), account.fund.name),
        "amount": (answer.amount_cents,),
    }
    found = set()
    for leaf in _leaves(body):
        for name, values in whole.items():
            if any(type(leaf) is type(value) and leaf == value for value in values):
                found.add(name)
        if isinstance(leaf, str):
            for name, words in within.items():
                if any(word in leaf for word in words):
                    found.add(name)
    return found


@pytest.fixture
def answers(inbox: Inbox) -> tuple[Answer, Answer]:
    """Two answers that share nothing, each of an association with a ledger
    and a vendor of its own. Nothing else of the company names either
    vendor."""
    set_company(inbox.company_id)

    def named_books(name: str) -> UUID:
        association_id = new_association(inbox.admin, name)
        executed("set_up_ledger", set_up_payload(association_id), inbox.admin)
        return association_id

    def named_vendor(name: str, trade: str) -> UUID:
        return UUID(
            executed("create_vendor", {"name": name, "trade": trade}, inbox.admin)[
                "vendor_id"
            ]
        )

    return (
        Answer(
            association_id=named_books("Quillon Reach Homes"),
            vendor_id=named_vendor("Vexley Treeworks", "tree_service"),
            account_role="expense_tree_service",
            invoice_number="ZQ-77310",
            invoice_date="2025-02-17",
            amount_cents=433_719,
            description="Removing two storm-felled elms",
            dates=("Feb 17", "February 17", "17 Feb", "2/17/2025", "02/17/2025"),
            amounts=("4,337.19", "4337.19", "433719"),
        ),
        Answer(
            association_id=named_books("Tarnbrook Mews"),
            vendor_id=named_vendor("Oxmoor Air", "hvac"),
            account_role="expense_hvac",
            invoice_number="KJ-20846",
            invoice_date="2025-01-28",
            amount_cents=68_952,
            description="Servicing the clubhouse heat pump",
            dates=("Jan 28", "January 28", "28 Jan", "1/28/2025", "01/28/2025"),
            amounts=("689.52", "68952"),
        ),
    )


@contextmanager
def _taken_back(company_id: UUID) -> Iterator[None]:
    """What is written inside is taken back at the end."""
    with transaction.atomic():
        yield
        transaction.set_rollback(True)
    set_company(company_id)


def _times_by_order(value: Any, since: str) -> Any:
    """The same response with each time after `since` replaced by its place
    among them. The two answers are given one after the other and a row keeps
    the time of the clock, so the times themselves always differ; which came
    before which does not, and is still compared."""
    times = {
        leaf
        for leaf in _leaves(value)
        if isinstance(leaf, str) and TIME.fullmatch(leaf) and leaf > since
    }
    places = {time: f"time {n}" for n, time in enumerate(sorted(times), 1)}

    def replaced(held: Any) -> Any:
        if isinstance(held, dict):
            return {name: replaced(one) for name, one in held.items()}
        if isinstance(held, list):
            return [replaced(one) for one in held]
        return places.get(held, held) if isinstance(held, str) else held

    return replaced(value)


def _now() -> str:
    """The time of the clock, as a response writes one."""
    return timezone.now().strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _no_rule() -> QuerySet[InvoiceCoding]:
    """The condition of `agents/checks.py` as if nothing were hidden."""
    return InvoiceCoding.objects.filter(outcome="hidden by no rule")


# --- Nothing of it is sent (criterion 17) ------------------------------------------------


@pytest.mark.django_db
def test_no_reading_tells_anything_of_an_answer_before_the_check(
    inbox: Inbox, answers: tuple[Answer, Answer], monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 17: a person who checks a bill has not been told
    any of what the agent found, by any page of the product;
    fails_when=one of the ten readings holds the association, the vendor,
    the account, its fund, the number, the day, the amount or the
    description of a covered bill, by id or by name and in any form they are
    written in; with the rule taken out, a reading that shows them today is
    not seen to, so that the search itself is blind; or after the check a
    reading gives anything but what it gives of any other bill;
    no_claim=the vendor's submission, which names an email and none of this,
    is held below, and so are the audit log and `GET /api/proposals`.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    answer, _ = answers
    bodies = _readings(client, inbox.world.company.email_id, _any_coding(inbox))
    set_company(inbox.company_id)
    before = {name: _found_in(body, answer) for name, body in bodies.items()}
    # A list of every association names this one, whatever the agent read.
    listed = {
        name: before[name] if name in ("queue", "board", "associations") else set()
        for name in before
    }
    assert before == listed
    assert all(found <= {"association"} for found in listed.values()), listed

    set_company(inbox.company_id)
    read = read_bill(inbox, email=SILENT, **answer.fields())
    assert {
        "association_id": read.payload["association_id"],
        "vendor_id": read.payload["vendor_id"],
        "invoice_number": read.payload["invoice_number"],
        "invoice_date": read.payload["invoice_date"],
        "amount_cents": read.payload["amount_cents"],
        "description": read.payload["description"],
    } == {
        name: value for name, value in answer.fields().items() if name != "account_role"
    }

    def told() -> dict[str, set[str]]:
        bodies = _readings(client, read.email_id, read.coding_id)
        set_company(inbox.company_id)
        return {
            name: _found_in(body, answer) - listed[name]
            for name, body in bodies.items()
        }

    nothing: dict[str, set[str]] = {name: set() for name in SHOWN_AFTER}
    after = {name: SHOWN_AFTER[name] - listed[name] for name in SHOWN_AFTER}
    assert told() == nothing
    # The proposal is not named either: its own page would show it.
    for name, body in _readings(client, read.email_id, read.coding_id).items():
        assert str(read.proposal_id) not in map(str, _leaves(body)), name
    set_company(inbox.company_id)

    # The same search with the rule taken out finds what each reading shows,
    # so each of them asks the rule and the search can see.
    with monkeypatch.context() as patch:
        patch.setattr(checks, "_covered", _no_rule)
        assert told() == after
    assert told() == nothing

    check(inbox, read)
    assert told() == after
    shown = opened(client, read.email_id)
    assert (shown["to_check"], shown["coding"]["proposal"]["id"]) == (
        False,
        str(read.proposal_id),
    )


def _any_coding(inbox: Inbox) -> UUID:
    """The id of the coding the fixture gave the company."""
    coding_id: UUID = InvoiceCoding.objects.values_list("id", flat=True).get(
        email_id=inbox.world.company.email_id
    )
    return coding_id


@pytest.mark.django_db
def test_the_readings_are_the_same_whatever_the_agent_found(
    inbox: Inbox, answers: tuple[Answer, Answer]
) -> None:
    """protects=criterion 17: a list that names every association, or counts
    what waits in each, gives nothing away by which one it is;
    fails_when=for one email and two answers that share nothing, a reading's
    whole responses differ in anything but the id of the coding: a count
    beside another association, an order, a sum, a word; or the track record
    does not tell the two apart once a person turned the bill down, so that
    the comparison is blind there;
    no_claim=the times of the rows written for an answer, which are the
    clock's: their order is compared and not they; the first answer is taken
    back before the second is given.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    email_id = inbox.take_in(**SILENT)
    # The agent is there before either answer, or each would create its own.
    _agent(inbox.company_id)
    since = _now()
    bodies: list[dict[str, str]] = []
    turned_down: list[list[Json]] = []
    for covered in (True, False):
        bodies = []
        for answer in answers:
            with _taken_back(inbox.company_id):
                coding_id = _code(inbox, email_id, answer, covered)
                found = _readings(client, email_id, coding_id)
                bodies.append(
                    {
                        name: repr(_times_by_order(body, since)).replace(
                            str(coding_id), "the coding"
                        )
                        for name, body in found.items()
                    }
                )
                if not covered:
                    turned_down.append(_turned_down(inbox, client, email_id))
        first, second = bodies
        same = {name for name in first if first[name] == second[name]}
        # Of a bill that is not hidden all but three tell the two apart, so
        # the comparison can see. The three count, and give no bill: what
        # waits, the cards, and the track record until a person decides.
        assert same == (
            set(SHOWN_AFTER) if covered else {"waiting", "records", "track record"}
        )
    # The track record shows a bill that was turned down, and tells the two
    # apart by it.
    for turned, answer in zip(turned_down, answers, strict=True):
        (bill,) = turned
        assert (bill["association"]["id"], bill["vendor"]["id"]) == (
            str(answer.association_id),
            str(answer.vendor_id),
        )
        assert bill["amount_cents"] == answer.amount_cents


def _turned_down(inbox: Inbox, client: ApiClient, email_id: UUID) -> list[Json]:
    """The email's bill as the track record lists it once it is rejected."""
    set_company(inbox.company_id)
    proposal_id = InvoiceCoding.objects.values_list("proposal_id", flat=True).get(
        email_id=email_id
    )
    executed("reject_proposal", {"proposal_id": str(proposal_id)}, inbox.admin)
    response = client.get("/api/agent-track-record")
    assert response.status_code == 200, response.content
    set_company(inbox.company_id)
    return [
        bill
        for bill in response.json()["on_auto"]["bills"]
        if bill["email_id"] == str(email_id)
    ]


def _code(inbox: Inbox, email_id: UUID, answer: Answer, covered: bool) -> UUID:
    """The coding of an email that is there, with this answer: its id."""
    reply = ModelReply(
        answer=inbox.coded(**answer.fields()),
        no_answer=None,
        model="stand-in",
        prompt_version="stand-in",
    )
    (coded,) = code_emails(
        inbox.company_id,
        [email_id],
        ScriptedInvoiceModel(reply),
        draw=lambda _: covered,
    )
    assert (coded.state, coded.outcome) == ("coded", "proposed")
    coding_id: UUID = InvoiceCoding.objects.values_list("id", flat=True).get(
        email_id=email_id
    )
    return coding_id


@pytest.mark.django_db
def test_a_covered_email_says_that_it_waits_for_a_check(inbox: Inbox) -> None:
    """protects="What hides the answer": the page is told that the answer is
    hidden, and is not left to take it for an email with none;
    fails_when=the list or the email gives `to_check` false, another status
    than `proposed`, or one of the three fields of the row that is not null;
    a run's steps are anything but the email that was read and the proposal
    that waits; or one that was not picked, or is decided, is marked;
    no_claim=one email of each.
    """
    client = inbox.world.client("read_only")
    set_company(inbox.company_id)
    covered, free = read_bill(inbox), read_bill(inbox, drawn=False)
    rejected = read_bill(inbox)
    reject(inbox, rejected)
    rows = {row["id"]: row for row in client.get("/api/invoice-emails").json()["items"]}
    for read, status, marked in (
        (covered, "proposed", True),
        (free, "proposed", False),
        (rejected, "rejected", False),
    ):
        row, shown = rows[str(read.email_id)], opened(client, read.email_id)
        assert (row["to_check"], row["status"]) == (marked, status)
        assert (shown["to_check"], shown["status"]) == (marked, status)
        for name in ("association", "vendor", "amount_cents"):
            assert (row[name] is None) is marked, name
        assert (shown["coding"]["proposal"] is None) is marked
    assert opened(client, covered.email_id)["check_state"] == "to_check"
    assert opened(client, free.email_id)["check_state"] is None
    assert opened(client, rejected.email_id)["check_state"] == "skipped"

    run = client.get(f"/api/agent-runs/invoice-coding:{covered.coding_id}").json()
    assert [(step["task"], step["state"]) for step in run["steps"]] == [
        ("read_email", "done"),
        ("propose_bill", "waiting"),
    ]
    assert run["steps"][1]["result"] is None
    (listed,) = [
        one
        for one in client.get("/api/agent-runs").json()["items"]
        if one["id"] == run["id"]
    ]
    assert listed["detail"]["task"] == "read_email"


@pytest.mark.django_db
@pytest.mark.parametrize("status", ["approved", "recorded_by_hand"])
def test_a_covered_email_tells_nothing_of_the_bill_of_its_twin(
    inbox: Inbox, answers: tuple[Answer, Answer], status: str
) -> None:
    """protects=criterion 17: an invoice that was sent twice is checked blind
    too. The bill of the first email is as a rule the agent's answer for the
    second;
    fails_when=while the second waits for its check, its page holds the id or
    any of the eight values of the bill its possible duplicate led to, the
    agent's own that was approved or one a person recorded by hand; the
    duplicate itself is no longer named; or after the check the bill is not
    there again, whole;
    no_claim=the duplicate's `status`, which says that there is a bill and
    not what it holds, and its own page, which shows its own answer, are
    left as they are.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    answer, _ = answers
    # The two are a pair by their sender and by a number that is not the
    # bill's, so that the text names nothing of the bill.
    pair = {**SILENT, "body": "Invoice number: 5-0412\nOur bill is attached."}
    twin = read_bill(inbox, drawn=False, email=_sent_as(pair, 1), **answer.fields())
    if status == "approved":
        approve(inbox, twin)
        bill_id: UUID = VendorBill.objects.values_list("id", flat=True).get(
            vendor_id=answer.vendor_id, invoice_number=answer.invoice_number
        )
    else:
        reject(inbox, twin)
        bill_id = record_by_hand(inbox, twin, description=answer.description)
    covered = read_bill(inbox, email=_sent_as(pair, 2), **answer.fields())

    shown = opened(client, covered.email_id)
    set_company(inbox.company_id)
    assert shown["to_check"] is True
    assert _found_in(shown, answer) == set()
    assert str(bill_id) not in map(str, _leaves(shown))
    (detail,) = shown["duplicate_details"]
    assert (detail["email"]["id"], detail["email"]["status"]) == (
        str(twin.email_id),
        status,
    )
    assert detail["bill"] is None

    check(inbox, covered)
    shown = opened(client, covered.email_id)
    set_company(inbox.company_id)
    assert shown["to_check"] is False
    (after,) = shown["duplicate_details"]
    assert after["email"] == detail["email"]
    assert after["bill"]["id"] == str(bill_id)
    assert _found_in(after["bill"], answer) == EVERYTHING


def _sent_as(email: dict[str, str], place: int) -> dict[str, str]:
    """The same email under a source key of its own."""
    return {**email, "source_key": f"twin:{place}"}


# --- In Work (criterion 18) ----------------------------------------------------------------


@pytest.mark.django_db
def test_covered_bills_are_one_line_of_everybodys_and_of_no_association(
    inbox: Inbox,
) -> None:
    """protects=criterion 18: Work says how many bills wait for a check, and
    not where they are;
    fails_when=three covered bills are anything but one line of 3 with no
    association, in `mine` of a person who looks after none; the board
    counts them anywhere but in `unplaced`; the board or the list of the
    associations counts one beside its association; a bill that is checked
    is not one proposal more of its own association, or is still in the
    line; the total of the company moves; or the count of the proposals is
    not that of its list;
    no_claim=the proposals are fewer than the 20 a kind shows.
    """
    world = inbox.world
    everybody = world.client("accountant")
    set_company(inbox.company_id)
    here = inbox.association_id

    def counted() -> dict[str, int]:
        """What the board, the list of the associations and the shell say."""
        everything = board(everybody, scope="all")
        listed = {
            row["id"]: row["waiting"]
            for row in everybody.get("/api/work/associations").json()["items"]
        }
        held = queue(everybody, scope="all")
        counts = {kind["kind"]: kind["count"] for kind in held["kinds"]}
        proposals = items_of(held, "proposal")
        assert counts["proposal"] == len(proposals) < 20
        assert counts["proposal"] == everything["totals"].get("proposal", 0)
        assert counts["bill_to_check"] == everything["totals"].get("bill_to_check", 0)
        waits = square(everything, here)["waiting"]
        assert waits == listed[str(here)]
        waiting = everybody.get("/api/work/waiting").json()["work"]
        assert waiting == sum(everything["totals"].values()) == sum(counts.values())
        set_company(inbox.company_id)
        return {
            "to_check": counts["bill_to_check"],
            "proposals": counts["proposal"],
            "here": waits,
            "unplaced": everything["unplaced"],
            "all": waiting,
        }

    before = counted()
    assert before["to_check"] == 0
    reads = [read_bill(inbox) for _ in range(3)]
    three = {
        **before,
        "to_check": 3,
        "unplaced": before["unplaced"] + 3,
        "all": before["all"] + 3,
    }
    assert counted() == three
    # The accountant looks after no association at all.
    mine = queue(everybody, scope="mine")
    assert items_of(mine, "bill_to_check") == [
        item(None, None, count=3, target=target("track_record"))
    ]
    assert board(everybody, scope="mine")["totals"]["bill_to_check"] == 3
    # One association's own page has neither the line nor a proposal of it.
    own = queue(everybody, association_id=str(here))
    assert items_of(own, "bill_to_check") == []
    named = {
        entry["target"]["email_id"]
        for body in (own, mine)
        for entry in items_of(body, "proposal")
    }
    assert not named & {str(read.email_id) for read in reads}

    set_company(inbox.company_id)
    check(inbox, reads[0])
    assert counted() == {
        **three,
        "to_check": 2,
        "proposals": before["proposals"] + 1,
        "here": before["here"] + 1,
        "unplaced": before["unplaced"] + 2,
    }


@pytest.mark.django_db
def test_a_reading_sends_as_many_statements_for_thirty_as_for_three(
    inbox: Inbox,
) -> None:
    """protects="In Work": the number of statements does not grow with the
    bills that wait for a check, and is written down;
    fails_when=a reading that asks what is covered sends another number for
    thirty covered bills than for three, or another than `STATEMENTS` says;
    no_claim=the company of the fixture, the invoice of one vendor and
    covered bills of one association; the emails have no possible duplicate.
    """
    world = inbox.world
    client = world.client("accountant")
    set_company(inbox.company_id)
    submission_id = sent(world, new_sender(world))
    read = read_bill(inbox)
    # One that is not covered: a page of the log looks its names up.
    read_bill(inbox, drawn=False)
    here = f"association_id={inbox.association_id}"
    paths = {
        "queue": "/api/work/queue?scope=all",
        "board": "/api/work/board?scope=all",
        "waiting": "/api/work/waiting",
        "associations": "/api/work/associations",
        "inbox": "/api/invoice-emails",
        "email": f"/api/invoice-emails/{read.email_id}",
        "runs": "/api/agent-runs",
        "run": f"/api/agent-runs/invoice-coding:{read.coding_id}",
        "submission": f"{STAFF}/{submission_id}",
        "log": "/api/audit?limit=200&command_name=record_vendor_invoice",
        "log, one association": f"/api/audit?limit=200&{here}",
        "proposals": "/api/proposals?limit=200",
    }

    def sent_by_each() -> dict[str, int]:
        numbers = {}
        for name, path in paths.items():
            with CaptureQueriesContext(connection) as captured:
                assert client.get(path).status_code == 200, path
            numbers[name] = len(captured.captured_queries)
        set_company(inbox.company_id)
        return numbers

    for _ in range(2):
        read_bill(inbox)
    three = sent_by_each()
    for _ in range(27):
        read_bill(inbox)
    assert checks.covered_count() == {inbox.company_id: 30}
    assert sent_by_each() == three
    assert three == STATEMENTS


# --- A bill recorded from what the vendor sent (criterion 26) ---------------------------------


def _ended(outcome: CommandOutcome) -> tuple[str, str | None]:
    return outcome.outcome, outcome.error_code


@pytest.mark.django_db
def test_a_bill_recorded_from_what_the_vendor_sent_while_its_email_is_covered(
    inbox: Inbox,
) -> None:
    """protects=criterion 26: a bill that reached the books another way takes
    nothing from the check of the same bill, and nothing tells of the email
    before it;
    fails_when=the submission's reading names the covered email, or does not
    name it once it is checked; the bill cannot be recorded from the
    submission; the check is refused; **Approve** then ends anything but
    `duplicate`, or moves the proposal; **Reject** is refused; or the state
    is not `right` after the check and after the rejection;
    no_claim=one bill of one vendor; the words the page shows for
    `duplicate` are the page's.
    """
    world = inbox.world
    client = world.client("manager")
    set_company(inbox.company_id)
    sender: Sender = new_sender(world)
    submission_id = sent(world, sender, invoice_number="RACE-1", amount_cents=12_500)

    def named() -> str | None:
        response = client.get(f"{STAFF}/{submission_id}")
        assert response.status_code == 200, response.content
        set_company(inbox.company_id)
        email_id: str | None = response.json()["proposed_email_id"]
        return email_id

    def state() -> Any:
        found = opened(client, read.email_id)["check_state"]
        set_company(inbox.company_id)
        return found

    read: Read = read_bill(
        inbox,
        email=SILENT,
        association_id=str(sender.books.association_id),
        vendor_id=str(sender.vendor.vendor_id),
        account_role="expense_plumbing",
        invoice_number="RACE-1",
        amount_cents=12_500,
    )
    assert named() is None
    recorded = record(world, submission_id, sender, "RACE-1")
    assert _ended(recorded) == ("executed", None)
    assert (named(), state()) == (None, "to_check")

    check(inbox, read)
    assert (named(), state()) == (str(read.email_id), "right")

    bills = VendorBill.objects.count()
    approved = run_command(
        "approve_proposal", {"proposal_id": str(read.proposal_id)}, world.admin
    )
    assert _ended(approved) == ("rejected_invalid", "duplicate")
    assert Proposal.objects.get(pk=read.proposal_id).status == "pending"
    assert VendorBill.objects.count() == bills
    assert state() == "right"
    reject(inbox, read)
    assert Proposal.objects.get(pk=read.proposal_id).status == "rejected"
    assert (named(), state()) == (None, "right")


# --- The Audit log and the proposals ---------------------------------------------------------

# What a withheld entry, and a withheld proposal, is sent without.
OF_AN_ENTRY = ("payload", "association_id", "association_name", "thing")
OF_A_PROPOSAL = ("payload", "association_id")
# The payload names the fund by no word: the account is of one.
IN_A_PAYLOAD = EVERYTHING - {"fund"}


def _listed(client: ApiClient, path: str, **query: Any) -> list[Json]:
    """Every row the filters select, which must fit one page of 200."""
    response = client.get(path, {"limit": 200, **query})
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["next_cursor"] is None, "more than a page"
    items: list[Json] = body["items"]
    return items


def _log(inbox: Inbox, client: ApiClient, **query: Any) -> dict[str, Json]:
    """The entries of the Audit log the filters select, by id, newest first."""
    items = _listed(client, "/api/audit", **query)
    set_company(inbox.company_id)
    return {item["id"]: item for item in items}


def _refused_calls(inbox: Inbox, read: Read, other: Answer) -> dict[str, str]:
    """Calls about a covered bill that are refused, each in another way: the
    entry each left, under what it was."""
    actors = inbox.world.actors
    decision = {"proposal_id": str(read.proposal_id)}
    execute("create_person", {"full_name": "Uses a key"}, "log:used", actors["admin"])
    calls = {
        "approve, no permission": run_command(
            "approve_proposal", decision, actors["read_only"]
        ),
        "reject, no permission": run_command(
            "reject_proposal", {**decision, "reason": "No"}, actors["read_only"]
        ),
        # These two end before the proposal is read: the payload alone names it.
        "approve, a used key": execute(
            "approve_proposal", decision, "log:used", actors["admin"]
        ),
        "approve, not valid": run_command(
            "approve_proposal", {**decision, "more": 1}, actors["admin"]
        ),
        "check": try_check(inbox, read, association_id=str(other.association_id)),
        "report": try_report(inbox, read, ["amount"]),
    }
    assert {name: _ended(outcome) for name, outcome in calls.items()} == {
        "approve, no permission": ("denied_permission", "forbidden"),
        "reject, no permission": ("denied_permission", "forbidden"),
        "approve, a used key": ("rejected_invalid", "key_reuse_mismatch"),
        "approve, not valid": ("rejected_invalid", "validation_error"),
        "check": ("rejected_invalid", "account_not_of_association"),
        "report": ("rejected_invalid", "not_carried_out"),
    }
    return {name: str(outcome.audit_id) for name, outcome in calls.items()}


@pytest.mark.django_db
def test_the_log_withholds_every_entry_of_a_covered_bill_until_the_check(
    inbox: Inbox, answers: tuple[Answer, Answer]
) -> None:
    """protects=criterion 17: the Audit log lists every entry of a covered
    bill and tells nothing of the bill;
    fails_when=while it is covered, the agent's proposal, the record of its
    reading, or an approval, a rejection, a check or a report that was
    refused, is missing from the log, holds its payload, its association or
    its thing, or does not say that they are withheld; one of the two calls
    that name the proposal in the payload alone is passed over; anything but
    those four is left out of one; the email's own entry or one of another
    bill is withheld, or changes with the check; the filter by association
    gives a withheld entry, or drops one that is not; or after the check an
    entry is not what is stored, whole and under its association;
    no_claim=an entry's `outcome` and `error_code` are sent, and can say that
    the books refused an approval, as `duplicate`, and not which bill.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    answer, other = answers
    old = set(_log(inbox, client))
    read = read_bill(inbox, email=SILENT, **answer.fields())
    free = read_bill(inbox, drawn=False)
    refused = _refused_calls(inbox, read, other)
    stored = {str(entry.id): entry for entry in AuditEntry.objects.all()}

    def entry_of(command: str, read: Read) -> str:
        """The entry of a call the agent's run made for a bill."""
        (found,) = [
            entry_id
            for entry_id, entry in stored.items()
            if entry.command_name == command
            and str(read.email_id) in f"{entry.payload} {entry.idempotency_key}"
        ]
        return found

    withheld = {
        *refused.values(),
        entry_of("record_vendor_invoice", read),
        entry_of("log_invoice_coding", read),
    }
    assert len(withheld) == 8
    of_free = {
        entry_of("record_vendor_invoice", free),
        entry_of("log_invoice_coding", free),
    }

    def under(association_id: UUID) -> list[str]:
        return list(_log(inbox, client, association_id=str(association_id)))

    before = _log(inbox, client)
    assert set(before) == set(stored)
    assert {one for one, item in before.items() if item["withheld"]} == withheld
    for entry_id in withheld:
        item = before[entry_id]
        assert {name: item[name] for name in OF_AN_ENTRY} == dict.fromkeys(OF_AN_ENTRY)
        entry = stored[entry_id]
        assert (item["command_name"], item["outcome"], item["error_code"]) == (
            entry.command_name,
            entry.outcome,
            entry.error_code,
        )
        assert item["proposal_id"] == (
            None if entry.proposal_id is None else str(entry.proposal_id)
        )
    new = {one: item for one, item in before.items() if one not in old}
    assert _found_in({"items": list(new.values())}, answer) == set()
    assert all(before[one]["thing"] is not None for one in of_free)
    associations = {answer.association_id, other.association_id, inbox.association_id}
    for association_id in associations:
        assert under(association_id) == [
            one
            for one in before
            if stored[one].association_id == association_id and one not in withheld
        ]
    # Each of the three names entries the filter had to leave out, or to keep.
    assert {
        stored[one].association_id for one in withheld if stored[one].association_id
    } == {answer.association_id, other.association_id}
    assert of_free & set(under(inbox.association_id))

    check(inbox, read)
    after = _log(inbox, client)
    assert not [one for one, item in after.items() if item["withheld"]]
    (of_the_check,) = set(after) - set(before)
    assert after[of_the_check]["command_name"] == "check_invoice_coding"
    for entry_id in withheld:
        item, entry = after[entry_id], stored[entry_id]
        assert item["payload"] == entry.payload
        assert item["association_id"] == (
            None if entry.association_id is None else str(entry.association_id)
        )
        assert (item["association_name"] is None) is (entry.association_id is None)
        assert (item["thing"] is None) is (entry_id == refused["approve, not valid"])
    of_the_bill = after[entry_of("record_vendor_invoice", read)]
    assert _found_in(of_the_bill, answer) == IN_A_PAYLOAD
    for association_id in associations:
        assert [one for one in under(association_id) if one != of_the_check] == [
            one for one in before if stored[one].association_id == association_id
        ]
    # Every other entry is what it was, to the letter.
    assert {one: after[one] for one in before if one not in withheld} == {
        one: item for one, item in before.items() if one not in withheld
    }
    # And nothing stored was touched.
    for entry in AuditEntry.objects.filter(pk__in=stored):
        was = stored[str(entry.id)]
        assert (entry.payload, entry.association_id) == (
            was.payload,
            was.association_id,
        )


@pytest.mark.django_db
def test_an_entry_that_names_no_proposal_and_no_email_stays_in_the_filter(
    inbox: Inbox, answers: tuple[Answer, Answer]
) -> None:
    """protects=criterion 17: the filter by association leaves out what is
    hidden and nothing else, whatever an entry does not hold;
    fails_when=while a bill is covered, an entry with no proposal, with no
    such name in its payload, with a null or a text that is no id under it,
    or with a payload that is no object, is lost from its association's list,
    for a command about the reading as for another; one that names the covered
    bill in one of the ways the rule knows is listed; or the list of what is
    covered holds a null;
    no_claim=the entries are written here: a command writes few of them.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    answer, _ = answers
    read = read_bill(inbox, email=SILENT, **answer.fields())
    free = read_bill(inbox, drawn=False)
    bill, email = str(read.proposal_id), str(read.email_id)
    association_id = inbox.association_id

    def written(command: str, payload: Any, proposal_id: UUID | None = None) -> str:
        entry = AuditEntry.objects.create(
            company_id=inbox.company_id,
            association_id=association_id,
            actor_type="system",
            command_name=command,
            payload=payload,
            outcome="executed",
            proposal_id=proposal_id,
            request_id=uuid4(),
        )
        return str(entry.pk)

    about, other = "log_invoice_coding", "create_person"
    payloads: list[Any] = [
        {},
        {"full_name": "Names Nothing"},
        {"proposal_id": None, "email_id": None},
        {"proposal_id": "no id", "email_id": 7},
        {"proposal_id": str(free.proposal_id), "email_id": str(free.email_id)},
        ["proposal_id", "email_id"],
        "text",
        7,
    ]
    kept = {
        written(command, payload, proposal_id)
        for command in (about, other)
        for payload in payloads
        for proposal_id in (None, free.proposal_id)
    }
    # An email's id says something in a command about the reading alone.
    kept.add(written(other, {"email_id": email}))
    hidden = {
        written(other, {}, read.proposal_id),
        written(other, {"proposal_id": bill}),
        written(about, {"email_id": email}),
        written(about, {"email_id": email, "proposal_id": None}),
    }
    assert len(kept) == 33 and len(hidden) == 4

    listed = set(_log(inbox, client, association_id=str(association_id)))
    assert kept <= listed
    assert not hidden & listed
    # The list itself says the same as what each page works out in Python.
    said = checks.covered_entries(AuditEntry.objects.filter(pk__in=kept | hidden))
    assert {str(entry_id) for entry_id in said} == hidden
    pairs = checks._covered().values_list("proposal_id", "email_id")
    assert list(pairs) == [(read.proposal_id, read.email_id)]

    check(inbox, read)
    assert kept | hidden <= set(_log(inbox, client, association_id=str(association_id)))


@pytest.mark.django_db
def test_no_filter_of_the_log_tells_one_answer_from_another(
    inbox: Inbox, answers: tuple[Answer, Answer]
) -> None:
    """protects=criterion 17: what a filter, a count, an order or a page of
    the log gives is the same whatever the agent found;
    fails_when=for one email and two answers that share nothing, the log
    differs under any of its filters, an association of either answer among
    them, or read one entry at a time by its cursor;
    no_claim=the ids of the rows, which are new each time, and the times of
    those written for an answer, whose order alone is compared.
    """
    client = inbox.world.client("accountant")
    set_company(inbox.company_id)
    email_id = inbox.take_in(**SILENT)
    # The agent is there before either answer, or each would create its own.
    _agent(inbox.company_id)
    since = _now()
    queries: dict[str, Json] = {
        "all": {},
        "the first's association": {"association_id": str(answers[0].association_id)},
        "the second's": {"association_id": str(answers[1].association_id)},
        "the proposals": {"outcome": "proposed"},
        "the bills": {"command_name": "record_vendor_invoice"},
        "the agents'": {"actor_type": "agent"},
        "the refused": {"outcome": "denied_permission"},
    }
    ids = ("id", "proposal_id")

    def told() -> dict[str, list[Json]]:
        found = {}
        for name, query in queries.items():
            whole = list(_log(inbox, client, **query).values())
            # One entry at a time, by the cursor: the same, none left out.
            single: list[Json] = []
            cursor: Json = {}
            while len(single) < len(whole):
                body = client.get("/api/audit", {**query, **cursor, "limit": 1}).json()
                single += body["items"]
                assert (body["next_cursor"] is None) is (len(single) == len(whole))
                cursor = {"cursor": body["next_cursor"]}
            set_company(inbox.company_id)
            assert single == whole, name
            found[name] = _times_by_order(
                [
                    {field: held for field, held in item.items() if field not in ids}
                    for item in whole
                ],
                since,
            )
        return found

    for covered in (True, False):
        both = []
        for answer in answers:
            with _taken_back(inbox.company_id):
                _code(inbox, email_id, answer, covered)
                proposal_id = InvoiceCoding.objects.values_list(
                    "proposal_id", flat=True
                ).get(email_id=email_id)
                run_command(
                    "approve_proposal",
                    {"proposal_id": str(proposal_id)},
                    inbox.world.actors["read_only"],
                )
                both.append(told())
        first, second = both
        same = {name for name in queries if first[name] == second[name]}
        # Of a bill that is not hidden every one of them tells the two apart,
        # so the comparison can see.
        assert same == (set(queries) if covered else set())


@pytest.mark.django_db
def test_an_entry_is_shown_again_once_the_bill_is_decided_without_a_check(
    inbox: Inbox,
) -> None:
    """protects="What hides the answer": the log and the proposals hide no
    more than the one rule says;
    fails_when=an entry or a proposal of a bill that was approved, or turned
    down, without the check is still withheld;
    no_claim=one of each.
    """
    client = inbox.world.client("manager")
    set_company(inbox.company_id)
    for decide in (approve, reject):
        read = read_bill(inbox)
        assert any(item["withheld"] for item in _log(inbox, client).values())
        decide(inbox, read)
        assert not any(item["withheld"] for item in _log(inbox, client).values())
        assert not any(item["withheld"] for item in _listed(client, "/api/proposals"))
        set_company(inbox.company_id)


@pytest.mark.django_db
def test_another_companys_log_neither_withholds_nor_tells(
    inbox: Inbox, two_companies: TwoCompanies
) -> None:
    """protects=the fence: what is covered in one company is nothing to
    another;
    fails_when=an entry of the second company is withheld, as one that names
    the first's covered proposal, by which its staff could learn that the
    proposal is there; or an entry of the first's is in the second's log;
    no_claim=two companies, one of them with a covered bill.
    """
    set_company(inbox.company_id)
    read = read_bill(inbox)
    ours = set(_log(inbox, inbox.world.client("admin")))
    b = two_companies.b
    set_company(b.id)
    crossed = run_command(
        "approve_proposal",
        {"proposal_id": str(read.proposal_id)},
        staff_actor(b.admin_id),
    )
    assert _ended(crossed) == ("rejected_invalid", "not_found")
    theirs = ApiClient()
    assert theirs.login(b.admin_email).status_code == 200
    items = {item["id"]: item for item in _listed(theirs, "/api/audit")}
    assert not set(items) & ours
    assert not any(item["withheld"] for item in items.values())
    assert items[str(crossed.audit_id)]["payload"] == {
        "proposal_id": str(read.proposal_id)
    }
    assert not any(item["withheld"] for item in _listed(theirs, "/api/proposals"))


@pytest.mark.django_db
def test_the_proposals_withhold_a_covered_one_until_the_check(
    inbox: Inbox, answers: tuple[Answer, Answer]
) -> None:
    """protects=criterion 17: `GET /api/proposals` lists a covered proposal
    and tells nothing of the bill;
    fails_when=while it is covered it is missing, under any status, holds
    its payload or its association, or does not say that they are withheld;
    another proposal is withheld or changes with the check; or after the
    check it is not what is stored;
    no_claim=no page asks this reading.
    """
    client = inbox.world.client("read_only")
    set_company(inbox.company_id)
    answer, _ = answers
    read = read_bill(inbox, email=SILENT, **answer.fields())
    read_bill(inbox, drawn=False)

    def listed(**query: str) -> dict[str, Json]:
        items = _listed(client, "/api/proposals", **query)
        set_company(inbox.company_id)
        return {item["id"]: item for item in items}

    before, mine = listed(), str(read.proposal_id)
    assert {one for one, item in before.items() if item["withheld"]} == {mine}
    assert listed(status="pending")[mine] == before[mine]
    assert {name: before[mine][name] for name in OF_A_PROPOSAL} == dict.fromkeys(
        OF_A_PROPOSAL
    )
    assert (before[mine]["command_name"], before[mine]["status"]) == (
        "record_vendor_invoice",
        "pending",
    )
    assert _found_in({"items": list(before.values())}, answer) == set()

    check(inbox, read)
    after = listed()
    assert after == {
        **before,
        mine: {
            **before[mine],
            "payload": read.payload,
            "association_id": str(answer.association_id),
            "withheld": False,
        },
    }
    assert _found_in(after[mine], answer) == IN_A_PAYLOAD


@pytest.mark.django_db
def test_the_log_and_the_proposals_ask_once_more_what_is_covered(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=work rule 6: what is covered costs a page one statement;
    fails_when=a page of the log or of the proposals sends anything but one
    statement more than with the question taken out, of one row as of all,
    or the one more reads another table first than the codings;
    no_claim=no bill is covered here; that thirty covered ones cost what
    three do is held above.
    """
    client = inbox.world.client("accountant")

    def sent_for(path: str, limit: int) -> list[str]:
        with CaptureQueriesContext(connection) as captured:
            assert client.get(path, {"limit": limit}).status_code == 200
        return [entry["sql"] for entry in captured.captured_queries]

    for path in ("/api/audit", "/api/proposals"):
        for limit in (1, 200):
            asked = sent_for(path, limit)
            with monkeypatch.context() as patch:
                patch.setattr(checks, "covered_ids", lambda ids: frozenset())
                without = sent_for(path, limit)
            assert len(asked) == len(without) + 1, (path, limit)
            of_the_rule = [sql for sql in asked if 'FROM "invoice_coding"' in sql]
            assert len(of_the_rule) == 1, (path, limit)
            assert not [sql for sql in without if 'FROM "invoice_coding"' in sql]

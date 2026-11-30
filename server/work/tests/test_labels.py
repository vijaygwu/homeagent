"""Every reading names a person by the one label (N1-11 of
docs/specs/n1-names-and-records.md).

One company with two admins, the fixture's, who is given a name by the
command, and one the test adds, who has none. Each of them made a packet,
finalized a questionnaire, decided a proposal, posted an entry, was
assigned to an association, called commands and finished an email. The
test then reads every answer that gives a person, under the names the
spec's part 3 lists, three ways: by the label; with what is sent under
the names for an address taken out; and with another function in the
place of the one rule.

It is about the names by which an answer gives a person, and not about
what an entry stored.
"""

import copy
import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from agents.invoice import code_emails
from agents.model import StandInInvoiceModel
from agents.models import InvoiceCoding
from agents.tests.support import Inbox
from agents.tests.test_inbox_by_hand import record_by_hand, set_email_aside
from audit import api as audit_api
from conftest import ApiClient, add_staff, executed, staff_actor
from ledger.models import Period
from ledger.tests.actors import system_actor
from ledger.tests.books import books_of
from packets.tests.support import make_packet
from tenancy.context import set_company
from work.tests.support import thing

# The name the first admin is given: made up, the world's own for its admin.
NAME = "Morgan Ellery"
# What the replaced rule answers, whatever it is handed.
SOMEBODY = "somebody"
# The month both of them post an entry in, and each one's memo.
MONTH = "2025-03"
MEMOS = {
    "first": "Plumbing, posted by the admin who has a name",
    "second": "Plumbing, posted by the admin who has none",
}

# The names by which an answer gives a person, each with the reading it is
# of: the criterion's first list, written out. `_named` gives a value for
# the first admin and one for the second under each of them, and under no
# other.
NAMES = (
    "label of sign-in",
    "label of GET /api/me",
    "label of GET /api/staff",
    "label of the log's actors",
    "actor_label of an entry of the Audit log",
    "actor_label of a run's trail",
    "a thing's name for an entry of assign_staff",
    "a thing's name for a proposal of assign_staff on Work",
    "posted_by of an account's entries",
    "posted_by of the general ledger",
    "the first value of a run's step that proposes",
    "the first value of that step as the runs' list's detail",
    "the first value of a run's step finalize_answers",
    "the first value of that step as the runs' list's detail, too",
    "finalized_by.label of a questionnaire's sheet",
    "made_by.label in the packets' list",
    "made_by.label in a packet",
    "handling.by of a finished email",
    "the first value of the last step of a finished email's run",
    "the first value of that last step as the runs' list's detail",
)


@dataclass(frozen=True)
class Person:
    id: UUID
    email: str
    actor: Actor


@dataclass(frozen=True)
class Made:
    """The two admins, `first` and `second`, and where the readings find
    what each of them did."""

    people: dict[str, Person]
    # The association whose books are open, its Operating cash by code, and
    # the association each of them is proposed to be assigned to.
    open_association_id: UUID
    cash_code: str
    proposed_for: dict[str, UUID]
    # The association whose January is closed, and its one bank account.
    closed_association_id: UUID
    bank_account_id: UUID
    packets: dict[str, UUID]
    questionnaires: dict[str, UUID]
    finished_emails: dict[str, UUID]
    # The runs, by their ids as the readings write them.
    decided_runs: dict[str, str]
    questionnaire_runs: dict[str, str]
    finished_runs: dict[str, str]


def _build(inbox: Inbox) -> Made:
    """Give the fixture's admin a name, add a second admin with none, and
    have each of them do a thing of every kind a reading shows a person
    for. The fixture's admin made a packet, finalized a questionnaire and
    was assigned to both associations before the test began; everything
    else is made here, by commands."""
    world = inbox.world
    company = world.company
    second_id, second_email = add_staff(company.id, "admin")
    set_company(company.id)
    people = {
        "first": Person(company.admin_id, company.admin_email, world.admin),
        "second": Person(second_id, second_email, staff_actor(second_id)),
    }
    first, second = people["first"], people["second"]
    executed(
        "set_staff_name", {"staff_user_id": str(first.id), "name": NAME}, first.actor
    )
    open_id, closed_id = company.association_ids

    # The fixture's statement is reconciled by the system actor, so that
    # the fixture's one staff member can review it. The first admin
    # reconciles it again here: the reading then shows the latest
    # reconciliation, with that person as `by`, and a packet made after it
    # saves that. The fixture's review stays with the system's.
    executed(
        "reconcile_bank_account",
        {"statement_id": str(company.bank_statement_id)},
        first.actor,
    )
    # A packet each of them made, after that reconciliation: two more
    # versions of the closed January. The fixture's packet, which the first
    # admin made before, holds the system's reconciliation and is not read.
    packets = {
        "first": make_packet(first.actor, closed_id, "2025-01").id,
        "second": make_packet(second.actor, closed_id, "2025-01").id,
    }

    # A questionnaire each of them finalized: the fixture's, and one more
    # for the same home, whose draft the system logged as needing a person,
    # so that it has a run as the fixture's has.
    questionnaire_id = executed(
        "receive_lender_questionnaire",
        {
            "association_id": str(closed_id),
            "unit_id": str(company.unit_ids[1]),
            "lender_name": "Larkmoor Home Loans",
            "received_date": "2025-02-12",
            "questions": ["How many units are in the project?"],
        },
        second.actor,
    )["questionnaire_id"]
    january_id = Period.objects.values_list("id", flat=True).get(
        association_id=closed_id, first_day="2025-01-01"
    )
    draft_id = executed(
        "log_questionnaire_draft",
        {
            "questionnaire_id": questionnaire_id,
            "agent_id": str(company.agent_id),
            "as_of_period_id": str(january_id),
            "outcome": "needs_person",
            "disposition": "refused",
            "reason": "the model declined to answer",
            "unusable": [],
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        system_actor(company.id),
    )["draft_id"]
    executed(
        "finalize_lender_questionnaire",
        {
            "questionnaire_id": questionnaire_id,
            "as_of": "2025-01",
            "answers": [
                {
                    "question": 1,
                    "label": "not_found",
                    "answer": "Nothing on file answers this question.",
                    "value": None,
                    "sources": [],
                }
            ],
        },
        second.actor,
    )

    # A proposal each of them decided, and an email each of them finished:
    # four emails of the test's own, coded by the runner with the stand-in.
    # Two are proposed, and two need a person.
    decided = {
        "first": inbox.take_in(number="GW-D1"),
        "second": inbox.take_in(number="GW-D2"),
    }
    finished = {
        "first": inbox.take_in(number="GW-F1", bill_to="Property Manager"),
        "second": inbox.take_in(number="GW-F2", bill_to="Property Manager"),
    }
    code_emails(
        inbox.company_id,
        [*decided.values(), *finished.values()],
        StandInInvoiceModel(),
    )
    codings = {
        coding.email_id: coding
        for coding in InvoiceCoding.objects.filter(
            email_id__in=[*decided.values(), *finished.values()]
        )
    }
    for email_id in decided.values():
        assert codings[email_id].outcome == "proposed"
    for email_id in finished.values():
        assert codings[email_id].outcome == "needs_person"
    executed(
        "approve_proposal",
        {"proposal_id": str(codings[decided["first"]].proposal_id)},
        first.actor,
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(codings[decided["second"]].proposal_id)},
        second.actor,
    )
    record_by_hand(inbox, finished["first"], first.actor, "GW-F1")
    set_email_aside(finished["second"], second.actor)

    # An entry each of them posted, in one month of the open books.
    books = books_of(open_id)
    for who, person in people.items():
        executed(
            "post_journal_entry",
            books.entry(
                ("expense_plumbing", "debit", 700),
                ("operating_cash", "credit", 700),
                entry_date=f"{MONTH}-20",
                memo=MEMOS[who],
            ),
            person.actor,
        )

    # An association each of them was assigned to: the fixture assigned its
    # admin to both, and the second is assigned here. And a proposal of the
    # same command for each, which waits on Work, each for an association
    # of its own so that the two read apart.
    executed(
        "assign_staff",
        {
            "association_id": str(open_id),
            "staff_user_id": str(second.id),
            "assigned": True,
        },
        first.actor,
    )
    proposed_for = {"first": open_id, "second": closed_id}
    for who, person in people.items():
        world.propose(
            "assign_staff",
            {
                "association_id": str(proposed_for[who]),
                "staff_user_id": str(person.id),
                "assigned": True,
            },
        )

    return Made(
        people=people,
        open_association_id=open_id,
        cash_code=books.accounts["operating_cash"].code,
        proposed_for=proposed_for,
        closed_association_id=closed_id,
        bank_account_id=company.bank_account_id,
        packets=packets,
        questionnaires={
            "first": company.questionnaire_id,
            "second": UUID(questionnaire_id),
        },
        finished_emails=finished,
        decided_runs={
            who: f"invoice-coding:{codings[email_id].id}"
            for who, email_id in decided.items()
        },
        questionnaire_runs={
            "first": f"questionnaire-draft:{company.questionnaire_draft_id}",
            "second": f"questionnaire-draft:{draft_id}",
        },
        finished_runs={
            who: f"invoice-coding:{codings[email_id].id}"
            for who, email_id in finished.items()
        },
    )


def _get(client: ApiClient, path: str, **query: Any) -> Any:
    response = client.get(path, query)
    assert response.status_code == 200, (path, response.content)
    return response.json()


def _answers(made: Made) -> dict[str, Any]:
    """Every answer that gives a person, as the server sends it now: the
    two sign-ins and what each of the two is told of themself, and the
    other readings as the first admin reads them."""
    answers: dict[str, Any] = {}
    reader = ApiClient()
    for who, person in made.people.items():
        client = reader if who == "first" else ApiClient()
        signed_in = client.login(person.email)
        assert signed_in.status_code == 200, signed_in.content
        answers[f"login:{who}"] = signed_in.json()
        answers[f"me:{who}"] = _get(client, "/api/me")
    answers["staff"] = _get(reader, "/api/staff")
    answers["actors"] = _get(reader, "/api/audit/actors")
    # The whole log, page after page.
    entries: list[dict[str, Any]] = []
    cursor = None
    while True:
        query = {"limit": 200} if cursor is None else {"limit": 200, "cursor": cursor}
        page = _get(reader, "/api/audit", **query)
        entries += page["items"]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    answers["audit"] = entries
    answers["queue"] = _get(reader, "/api/work/queue")
    answers["runs"] = _get(reader, "/api/agent-runs", limit=200)
    assert answers["runs"]["next_cursor"] is None
    for runs in (made.decided_runs, made.questionnaire_runs, made.finished_runs):
        for run_id in runs.values():
            answers[f"run:{run_id}"] = _get(reader, f"/api/agent-runs/{run_id}")
    books = f"/api/associations/{made.open_association_id}"
    answers["entries"] = _get(
        reader, f"{books}/accounts/{made.cash_code}/entries", period=MONTH
    )
    answers["general-ledger"] = _get(reader, f"{books}/general-ledger", period=MONTH)
    answers["bills"] = _get(reader, f"{books}/bills")
    answers["reconciliation"] = _get(
        reader,
        f"/api/bank-accounts/{made.bank_account_id}/reconciliation",
        period="2025-01",
    )
    answers["packets"] = _get(
        reader, f"/api/associations/{made.closed_association_id}/board-packets"
    )
    for who in made.people:
        answers[f"packet:{who}"] = _get(
            reader, f"/api/board-packets/{made.packets[who]}"
        )
        answers[f"questionnaire:{who}"] = _get(
            reader, f"/api/lender-questionnaires/{made.questionnaires[who]}"
        )
        answers[f"email:{who}"] = _get(
            reader, f"/api/invoice-emails/{made.finished_emails[who]}"
        )
    return answers


def _one(values: Iterable[Any]) -> Any:
    """The one value these all are: there is at least one, and no two of
    them differ."""
    found = list(values)
    assert found, "the reading holds no such row"
    assert all(value == found[0] for value in found), found
    return found[0]


def _step(steps: list[dict[str, Any]], *tasks: str) -> dict[str, Any]:
    """The one step of these that has one of the tasks."""
    (found,) = [step for step in steps if step["task"] in tasks]
    return found


def _named(answers: dict[str, Any], made: Made) -> dict[str, tuple[Any, Any]]:
    """Under each name of `NAMES`, what the answers give for the first
    admin and for the second."""
    entries = answers["audit"]
    runs = {item["id"]: item for item in answers["runs"]["items"]}
    ledger_lines = [
        line
        for fund in answers["general-ledger"]["funds"]
        for account in fund["accounts"]
        for line in account["lines"]
    ]
    (proposals,) = [
        kind["items"]
        for kind in answers["queue"]["kinds"]
        if kind["kind"] == "proposal"
    ]
    decisions = ("approve_proposal", "reject_proposal")
    handlings = ("record_by_hand", "set_email_aside")

    def run(runs_of: dict[str, str], who: str) -> dict[str, Any]:
        found: dict[str, Any] = answers[f"run:{runs_of[who]}"]
        return found

    def detail(runs_of: dict[str, str], who: str, *tasks: str) -> Any:
        """The first value of a run's detail in the list, which must be
        the step of one of these tasks."""
        step = runs[runs_of[who]]["detail"]
        assert step["task"] in tasks, step
        return step["result"][0]

    def sheet(who: str, person: Person) -> Any:
        by = answers[f"questionnaire:{who}"]["answer_sheet"]["finalized_by"]
        assert {key: value for key, value in by.items() if key != "label"} == {
            "type": "staff",
            "id": str(person.id),
        }
        return by["label"]

    def maker(by: dict[str, Any], person: Person) -> Any:
        assert {key: value for key, value in by.items() if key != "label"} == {
            "type": "staff",
            "id": str(person.id),
        }
        return by["label"]

    of: dict[str, Callable[[str, Person], Any]] = {
        "label of sign-in": lambda who, person: answers[f"login:{who}"]["label"],
        "label of GET /api/me": lambda who, person: answers[f"me:{who}"]["label"],
        "label of GET /api/staff": lambda who, person: _one(
            item["label"]
            for item in answers["staff"]["items"]
            if item["id"] == str(person.id)
        ),
        "label of the log's actors": lambda who, person: _one(
            item["label"]
            for item in answers["actors"]["items"]
            if (item["type"], item["id"]) == ("staff", str(person.id))
        ),
        "actor_label of an entry of the Audit log": lambda who, person: _one(
            entry["actor_label"]
            for entry in entries
            if (entry["actor_type"], entry["actor_id"]) == ("staff", str(person.id))
        ),
        "actor_label of a run's trail": lambda who, person: _one(
            row["actor_label"]
            for row in run(made.decided_runs, who)["trail"]
            if row["command_name"] in decisions
        ),
        "a thing's name for an entry of assign_staff": lambda who, person: _one(
            entry["thing"]["name"]
            for entry in entries
            if entry["command_name"] == "assign_staff"
            and entry["payload"]["staff_user_id"] == str(person.id)
        ),
        "a thing's name for a proposal of assign_staff on Work": (
            lambda who, person: _one(
                item["thing"]["name"]
                for item in proposals
                if item["association"] is not None
                and item["association"]["id"] == str(made.proposed_for[who])
                and item["thing"] is not None
                and item["thing"]["kind"] == "named"
            )
        ),
        "posted_by of an account's entries": lambda who, person: _one(
            line["posted_by"]
            for line in answers["entries"]["items"]
            if line["memo"] == MEMOS[who]
        ),
        "posted_by of the general ledger": lambda who, person: _one(
            line["posted_by"] for line in ledger_lines if line["memo"] == MEMOS[who]
        ),
        "the first value of a run's step that proposes": lambda who, person: _step(
            run(made.decided_runs, who)["steps"], "propose_bill"
        )["result"][0],
        "the first value of that step as the runs' list's detail": (
            lambda who, person: detail(made.decided_runs, who, "propose_bill")
        ),
        "the first value of a run's step finalize_answers": lambda who, person: _step(
            run(made.questionnaire_runs, who)["steps"], "finalize_answers"
        )["result"][0],
        "the first value of that step as the runs' list's detail, too": (
            lambda who, person: detail(made.questionnaire_runs, who, "finalize_answers")
        ),
        "finalized_by.label of a questionnaire's sheet": sheet,
        "made_by.label in the packets' list": lambda who, person: maker(
            _one(
                item["made_by"]
                for item in answers["packets"]["items"]
                if item["id"] == str(made.packets[who])
            ),
            person,
        ),
        "made_by.label in a packet": lambda who, person: maker(
            answers[f"packet:{who}"]["made_by"], person
        ),
        "handling.by of a finished email": lambda who, person: answers[f"email:{who}"][
            "handling"
        ]["by"],
        "the first value of the last step of a finished email's run": (
            lambda who, person: _step(
                run(made.finished_runs, who)["steps"][-1:], *handlings
            )["result"][0]
        ),
        "the first value of that last step as the runs' list's detail": (
            lambda who, person: detail(made.finished_runs, who, *handlings)
        ),
    }
    assert tuple(of) == NAMES
    first, second = made.people["first"], made.people["second"]
    return {
        name: (read("first", first), read("second", second))
        for name, read in of.items()
    }


def _taken_out(answers: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """The answers with what is sent under the names part 3 of the spec
    lists for an address taken out of them, and what was taken out, by
    its name: `email` of sign-in, of `GET /api/me` and of `GET /api/staff`;
    `actor_email` of an entry; the thing of an entry of `create_staff` and
    of `set_staff_name`; every entry's `payload`; a packet's `content`; and
    `by` of a bill and of a reconciliation."""
    left = copy.deepcopy(answers)
    taken: dict[str, Any] = {
        "email of sign-in": {},
        "email of GET /api/me": {},
        "email of GET /api/staff": {},
        "actor_email": {},
        "thing": {"create_staff": [], "set_staff_name": []},
        "payload": {},
        "content": {},
        "by of a bill": [],
    }
    for key, answer in left.items():
        if key.startswith("login:"):
            taken["email of sign-in"][key[6:]] = answer.pop("email")
        elif key.startswith("me:"):
            taken["email of GET /api/me"][key[3:]] = answer.pop("email")
        elif key.startswith("packet:"):
            taken["content"][key[7:]] = answer.pop("content")
    for item in left["staff"]["items"]:
        taken["email of GET /api/staff"][item["id"]] = item.pop("email")
    for entry in left["audit"]:
        taken["actor_email"].setdefault(entry["actor_id"], set()).add(
            entry.pop("actor_email")
        )
        taken["payload"].setdefault(entry["command_name"], []).append(
            entry.pop("payload")
        )
        if entry["command_name"] in taken["thing"]:
            taken["thing"][entry["command_name"]].append(entry.pop("thing"))
    for bill in left["bills"]["items"]:
        for decision in ("approval", "payment"):
            if bill[decision] is not None:
                taken["by of a bill"].append(bill[decision].pop("by"))
    taken["by of a reconciliation"] = left["reconciliation"]["reconciliation"].pop("by")
    return left, taken


@pytest.mark.django_db
def test_every_reading_names_a_person_by_the_one_label(
    inbox: Inbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=N1-11 and work rule 2: every reading that sends a staff
    member to a page sends the one label, the name where one is set and
    the email where none is; a staff member's address is sent under the
    names part 3 of the spec lists for one and under no other; and every
    reading reaches the rule through its module at the time it is asked;
    fails_when=under one of the names of `NAMES` an answer gives anything
    but the first admin's name, or anything but the second admin's email,
    as when the packets' list keeps its own reading of the email, a run's
    step sends the email, the runs' list keeps its own statement of
    emails, or the thing of `assign_staff` is left with the email; the
    first admin's address stands anywhere in an answer once `email` of
    sign-in, of `GET /api/me` and of `GET /api/staff`, an entry's
    `actor_email`, the thing of an entry of `create_staff` and of
    `set_staff_name`, every entry's `payload`, a packet's `content` and
    `by` of a bill and of a reconciliation are taken out; it does not
    stand where part 3 says, the payload of the entry of
    `bootstrap_company` among it; with `staff_label` replaced by a
    function that answers "somebody", one of the names answers anything
    else for either admin, as when a reading binds `staff_label` when its
    file is loaded or works a label out by itself; or `actor_email` then
    answers anything but each one's address;
    no_claim=one company, two admins, so that one person's role allows all
    of it; the fixture's admin made a packet, finalized a questionnaire
    and was assigned to both associations before the test began, and the
    rest is made here by commands, the runs by the runner with the
    stand-in model; a proposal of `assign_staff` on Work is read beside
    the criterion's own list; `posted_by` is read in one month of one
    account; nothing of the fixture is counted by number. What an entry
    stored is not held here, and a look-alike name is another test's.
    """
    made = _build(inbox)
    first, second = made.people["first"], made.people["second"]
    by_name = {name: (NAME, second.email) for name in NAMES}
    replaced = {name: (SOMEBODY, SOMEBODY) for name in NAMES}

    # 1. Under each of the names an answer gives the first one's name and
    # the second one's email.
    answers = _answers(made)
    assert _named(answers, made) == by_name

    # 2. With what is sent under the names for an address taken out, the
    # first admin's address stands nowhere in what is left.
    left, taken = _taken_out(answers)
    for key, answer in left.items():
        assert first.email not in json.dumps(answer), key
    # In what was taken out it stands where part 3 says. A login is the
    # subject of sign-in, of `GET /api/me` and of `GET /api/staff`.
    emails = {"first": first.email, "second": second.email}
    assert taken["email of sign-in"] == taken["email of GET /api/me"] == emails
    staff = taken["email of GET /api/staff"]
    assert (staff[str(first.id)], staff[str(second.id)]) == (first.email, second.email)
    # An entry's `actor_email`: the address of each one's every entry, the
    # one with a name and the one with none, and none for the system.
    addresses = {
        who: taken["actor_email"][str(person.id)] for who, person in made.people.items()
    }
    assert addresses == {"first": {first.email}, "second": {second.email}}
    assert taken["actor_email"][None] == {None}
    # The thing of an entry of `set_staff_name` names the person by the
    # address and holds the name the call set; the thing of an entry of
    # `create_staff` names the login that was made. The fixture's admin
    # was made by `create_company`, and so has no entry of `create_staff`.
    assert taken["thing"]["set_staff_name"] == [
        thing("named", name=first.email, name_set=NAME)
    ]
    made_logins = [made_login["name"] for made_login in taken["thing"]["create_staff"]]
    assert second.email in made_logins and first.email not in made_logins
    # An entry's payload is sent as it was stored: the entry of
    # `bootstrap_company`, which made the first admin's login, holds the
    # address, and no other entry's payload does.
    assert taken["payload"]["bootstrap_company"] == [
        {"name": inbox.world.company.name, "admin_email": first.email}
    ]
    assert {
        command
        for command, payloads in taken["payload"].items()
        if first.email in json.dumps(payloads)
    } == {"bootstrap_company"}
    # A packet's content, a bill's `by` and a reconciliation's `by` hold
    # the address in the shape a packet saved: the first admin reconciled
    # the closed month's one bank account and paid the fixture's bill.
    saved = {"type": "staff", "id": str(first.id), "email": first.email}
    for who in made.people:
        (account,) = taken["content"][who]["bank_accounts"]
        assert account["reconciliation"]["by"] == saved
    assert saved in taken["by of a bill"]
    assert taken["by of a reconciliation"] == saved

    # 3. With another function in the place of the one rule, every one of
    # the names answers by it, for both, and `actor_email` is as it was.
    monkeypatch.setattr(audit_api, "staff_label", lambda name, email: SOMEBODY)
    answers = _answers(made)
    assert _named(answers, made) == replaced
    again = _taken_out(answers)[1]
    assert {
        who: again["actor_email"][str(person.id)] for who, person in made.people.items()
    } == addresses
    # And the entry that set the name still names the person by the
    # address, which is no label.
    assert again["thing"]["set_staff_name"] == taken["thing"]["set_staff_name"]

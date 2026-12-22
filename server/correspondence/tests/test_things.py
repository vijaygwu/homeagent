"""What the Audit log names for the three commands of owners' emails
(criterion 15 of docs/specs/m4-2-1-owner-emails.md, owner email rule 7 and
work rule 10): an entry of `receive_owner_email`, of `finalize_owner_reply`
and of `set_owner_email_aside` names an owner's email, by its subject and
its received day, with the email's own address as its target; and a thing
holds no character of a body, a sender's line, an answer, a point, a note
or a letter.

The things are read over HTTP, as a page reads them: an entry's through
`GET /api/audit` and a proposal's through `GET /api/work/queue`. No test
here counts an entry of the fixture: an entry is read by the id of the
call that made it. Every test is rolled back.
"""

import json
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import CommandOutcome
from actions.tests.world import World
from audit import things
from conftest import ApiClient, TwoCompanies, run_command
from correspondence.models import OwnerEmail, OwnerReply
from correspondence.tests.readings_support import (
    AUDIT,
    email_thing,
    entries_of,
    kind_of,
    naming,
    queue_of,
    statements,
    their_email,
)
from correspondence.tests.support import (
    email_payload,
    finalize_payload,
    part,
    read_letter,
    reply_body,
    section,
)
from tenancy.context import set_company

SUBJECT = "A made-up question about a fence"
# Texts that each stand in one place of a call and nowhere else.
BODY_MARKER = "BODY-MARKER-7f3a"
SENDER_MARKER = "SENDER-MARKER-2b9d"
ANSWER_MARKER = "ANSWER-MARKER-c41e"
POINT_MARKER = "POINT-MARKER-8a06"
NOTE_MARKER = "NOTE-MARKER-e5f2"
# A digest that is well formed and is no letter's.
ANY_DIGEST = "0" * 64


def _did(name: str, payload: Any, actor: Actor) -> CommandOutcome:
    """Run a command that the test needs to succeed, and return how it
    ended: the outcome holds the id of the entry the call wrote."""
    outcome = run_command(name, payload, actor)
    assert outcome.outcome == "executed", (name, outcome)
    assert outcome.audit_id is not None and outcome.result is not None
    return outcome


def _refused(
    name: str, payload: Any, actor: Actor, code: str, outcome: str = "rejected_invalid"
) -> CommandOutcome:
    """Run a command that must end refused with that code."""
    ended = run_command(name, payload, actor)
    assert (ended.outcome, ended.error_code) == (outcome, code), (name, ended)
    assert ended.audit_id is not None
    return ended


def _outside_the_payload(entry: dict[str, Any]) -> str:
    """Everything an entry of the list sends but its payload, as text."""
    return json.dumps(
        {name: value for name, value in entry.items() if name != "payload"}
    )


def _marked_reply(world: World) -> dict[str, Any]:
    """The body of a reply whose answer and whose point each hold a
    marker, and which cites a section, so that its letter holds a line
    that begins `Source:`."""
    company = world.company
    return reply_body(
        company,
        [
            part(
                f"The name is set in the declaration. {ANSWER_MARKER}",
                section(company.document_id, "1"),
                point=f"What the community is called {POINT_MARKER}",
            )
        ],
    )


@pytest.mark.django_db
def test_the_log_names_an_owners_email_for_each_of_the_three_commands(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=criterion 15 and work rule 10: an entry of each of the
    three commands names an owner's email: the kind `owner_email`, the
    subject as its name, the received day, and the email's own address
    as its target; a finalized reply's entry and a setting aside's name
    their email, read inside the fence;
    fails_when=such an entry's thing is not, name for name, the one
    written out here: another kind, a name that is not the subject, a
    day that is not the received day, a target left out or one of
    another page or without the email's id, or a value more; an email
    with no subject has a name or loses its target; a call that ended
    `duplicate`, which made no email, holds anything but the subject and
    the day it was sent, or a target; a call that was refused as not
    valid names anything; a call that names another company's email
    names anything, or that id stands anywhere in the answer but in the
    payload as stored; or one of the three has no rule;
    no_claim=two emails of company A and one of company B; the calls
    that end refused are a repeat of a source key, a reply and a setting
    aside of an email that is finished, a read-only staff member's
    call, and a payload of each command that is not valid.
    """
    company = world.company
    manager = world.actors["manager"]
    line = f"A Made-up Sender <{company.owner_email}>"
    for name in (
        "receive_owner_email",
        "finalize_owner_reply",
        "set_owner_email_aside",
    ):
        assert name in things.RULES and name not in things.NO_THING, name

    first = email_payload(line, subject=SUBJECT, received_date="2025-03-07")
    received = _did("receive_owner_email", first, manager)
    assert received.result is not None
    email_id = UUID(received.result["email_id"])
    # An email with no subject.
    second = email_payload(line, subject="", received_date="2025-03-08")
    received_bare = _did("receive_owner_email", second, manager)
    assert received_bare.result is not None
    bare = UUID(received_bare.result["email_id"])
    # The first one's source key again, with another subject and day: no
    # email is made of it.
    repeat = _refused(
        "receive_owner_email",
        {**first, "subject": "A second sending", "received_date": "2025-03-09"},
        manager,
        "duplicate",
    )

    body = _marked_reply(world)
    read = read_letter(clients["manager"], email_id, body)
    assert read.status_code == 200, read.content
    reply = finalize_payload(email_id, body, read.json()["letter_sha256"])
    finalized = _did("finalize_owner_reply", reply, manager)
    aside = {"email_id": str(bare), "reason": "other", "note": NOTE_MARKER}
    set_aside = _did("set_owner_email_aside", aside, world.actors["accountant"])

    # Refused, and still about their email.
    again = [
        _refused("finalize_owner_reply", reply, manager, "already_finished"),
        _refused(
            "set_owner_email_aside",
            {"email_id": str(email_id), "reason": "duplicate"},
            manager,
            "already_finished",
        ),
        _refused(
            "set_owner_email_aside",
            {"email_id": str(email_id), "reason": "duplicate"},
            world.actors["read_only"],
            "forbidden",
            outcome="denied_permission",
        ),
    ]
    # Refused as not valid: nothing is named.
    not_valid = [
        _refused(
            "receive_owner_email",
            {**email_payload(line), "body": ""},
            manager,
            "validation_error",
        ),
        _refused(
            "finalize_owner_reply", {**reply, "parts": []}, manager, "validation_error"
        ),
        _refused(
            "set_owner_email_aside",
            {"email_id": str(bare), "reason": "other"},
            manager,
            "validation_error",
        ),
    ]
    # Another company's email: not found, and nothing named.
    theirs = their_email(two_companies)
    crossed = [
        _refused(
            "set_owner_email_aside",
            {"email_id": str(theirs), "reason": "duplicate"},
            manager,
            "not_found",
        ),
        _refused(
            "finalize_owner_reply",
            {**reply, "email_id": str(theirs)},
            manager,
            "not_found",
        ),
    ]

    entries = entries_of(clients["read_only"])

    def thing_of(outcome: CommandOutcome) -> Any:
        return entries[str(outcome.audit_id)]["thing"]

    named = email_thing(email_id, SUBJECT, "2025-03-07")
    # Written out once in full; `email_thing` writes the same names.
    assert thing_of(received) == {
        "kind": "owner_email",
        "command_name": None,
        "name": "A made-up question about a fence",
        "name_set": None,
        "home": None,
        "invoice_number": None,
        "amount_cents": None,
        "day": "2025-03-07",
        "period": None,
        "version": None,
        "rule_kind": None,
        "target": {
            "page": "owner_email",
            "association_id": None,
            "period": None,
            "bank_account_id": None,
            "packet_id": None,
            "questionnaire_id": None,
            "email_id": str(email_id),
            "vendor_id": None,
            "document_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
            "reserve_plan_id": None,
        },
    }
    assert thing_of(received) == named
    assert thing_of(finalized) == named
    # An email with no subject: its day and its target, and no name.
    assert thing_of(received_bare) == email_thing(bare, None, "2025-03-08")
    assert thing_of(set_aside) == email_thing(bare, None, "2025-03-08")
    # A repeat made no email: what the call was sent, and no target.
    assert thing_of(repeat) == email_thing(None, "A second sending", "2025-03-09")
    for outcome in again:
        assert thing_of(outcome) == named, outcome
    for outcome in not_valid:
        assert thing_of(outcome) is None, outcome
    for outcome in crossed:
        entry = entries[str(outcome.audit_id)]
        assert entry["thing"] is None, entry["command_name"]
        assert str(theirs) not in _outside_the_payload(entry)
    # The three commands' entries are told apart by their command, and an
    # entry's association is the reply's.
    assert entries[str(finalized.audit_id)]["association_id"] == str(
        company.association_ids[0]
    )
    assert entries[str(received.audit_id)]["association_id"] is None
    assert entries[str(set_aside.audit_id)]["association_id"] is None


@pytest.mark.django_db
def test_a_thing_holds_no_character_of_what_an_email_or_a_reply_says(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15 and owner email rule 7: the thing of an
    entry holds an email's subject and its received day, and no
    character of a body, of a sender's line, of an answer, of a point, of
    a note or of a letter; the entry's stored payload holds what its
    call was sent, and nothing else an entry sends does;
    fails_when=the thing of any entry of the log, or anything an entry
    sends beside its payload, holds the marker of the body, of the
    sender's line, of the answer, of the point or of the note, the
    sender's address, a line of the letter or the letter's digest: as
    when a thing's name is taken from the body, or a rule reads the
    email's text; or the stored payloads of the three calls do not hold
    the body, the sender's line, the answer with its point, and the
    note, which the spec says they do;
    no_claim=one email received, replied to and, a second one, set
    aside, each text with a marker that stands nowhere else; a call that
    ended `duplicate` and one that ended `already_finished` are among
    the entries. The subject holds no marker: it is what a thing shows.
    """
    company = world.company
    manager = world.actors["manager"]
    line = f"{SENDER_MARKER} <{company.owner_email}>"
    body_text = f"Hello,\n\n{BODY_MARKER}\n\nA made-up owner"

    first = email_payload(
        line, subject=SUBJECT, body=body_text, received_date="2025-03-07"
    )
    received = _did("receive_owner_email", first, manager)
    assert received.result is not None
    email_id = UUID(received.result["email_id"])
    received_other = _did(
        "receive_owner_email",
        email_payload(line, subject="Another made-up subject", body=body_text),
        manager,
    )
    assert received_other.result is not None
    other = UUID(received_other.result["email_id"])
    _refused("receive_owner_email", first, manager, "duplicate")

    body = _marked_reply(world)
    read = read_letter(clients["manager"], email_id, body)
    assert read.status_code == 200, read.content
    letter, digest = read.json()["letter"], read.json()["letter_sha256"]
    reply = finalize_payload(email_id, body, digest)
    finalized = _did("finalize_owner_reply", reply, manager)
    _refused("finalize_owner_reply", reply, manager, "already_finished")
    set_aside = _did(
        "set_owner_email_aside",
        {"email_id": str(other), "reason": "other", "note": NOTE_MARKER},
        manager,
    )
    # The letter holds the answer and a line of its source.
    source_line = "Source: Declaration of Alder Association 1, section 1, Name."
    assert letter == (
        f"The name is set in the declaration. {ANSWER_MARKER}\n{source_line}"
    )
    set_company(company.id)
    assert OwnerReply.objects.get().letter == letter
    assert OwnerEmail.objects.filter(body__contains=BODY_MARKER).count() == 2

    entries = entries_of(clients["read_only"])

    # What no entry of the log sends beside its payload.
    never = {
        "the body": BODY_MARKER,
        "the sender's line": SENDER_MARKER,
        "the sender's address": company.owner_email,
        "the answer": ANSWER_MARKER,
        "the point": POINT_MARKER,
        "the note": NOTE_MARKER,
        "a line of the letter": "Source:",
        "the letter's digest": digest,
    }
    # And what no entry of the three commands does: the fixture's own
    # entry of the declaration names it by its title, as that command's
    # rule has it.
    never_of_the_three = {
        **never,
        "the letter's source": "Declaration of Alder Association 1",
    }
    of_the_three = [
        entry
        for entry in entries.values()
        if entry["command_name"]
        in ("receive_owner_email", "finalize_owner_reply", "set_owner_email_aside")
    ]
    assert len(of_the_three) == 6
    assert all(entry["thing"] is not None for entry in of_the_three)
    for entry in entries.values():
        thing = json.dumps(entry["thing"])
        outside = _outside_the_payload(entry)
        for what, text in never.items():
            assert text not in thing, (entry["command_name"], what)
            assert text not in outside, (entry["command_name"], what)
    for entry in of_the_three:
        thing = json.dumps(entry["thing"])
        outside = _outside_the_payload(entry)
        for what, text in never_of_the_three.items():
            assert text not in thing, (entry["command_name"], what)
            assert text not in outside, (entry["command_name"], what)

    # The stored payload does hold what the call was sent: shown once for
    # each of the three.
    def payload_of(outcome: CommandOutcome) -> str:
        return json.dumps(entries[str(outcome.audit_id)]["payload"])

    assert BODY_MARKER in payload_of(received)
    assert SENDER_MARKER in payload_of(received)
    assert company.owner_email in payload_of(received)
    assert ANSWER_MARKER in payload_of(finalized)
    assert POINT_MARKER in payload_of(finalized)
    assert digest in payload_of(finalized)
    assert NOTE_MARKER in payload_of(set_aside)


@pytest.mark.django_db
def test_a_proposed_reply_carries_the_same_thing_on_work(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15 and work rules 2 and 4: a proposal on Work
    and an entry of the Audit log read one rule, so an agent's proposal
    of `finalize_owner_reply` or of `set_owner_email_aside` carries the
    thing its entry carries: the email, by its subject and its day, with
    its own address, and nothing of the answer, the point or the note it
    proposes;
    fails_when=the proposal's item on Work holds another thing than the
    one the log names for the same email; the entry of the proposal or
    of a person's decision on it names another; a decision's thing does
    not hold the command it decided; or the queue's answer holds the
    marker of the answer, of the point, of the note, of the body or of
    the sender's line;
    no_claim=the fixture's agent, whose two calls are proposals at the
    level the fixture leaves; the proposed reply holds a digest that is
    no letter's, since a proposal is made before any handler runs. Where
    such a proposal is decided is not this piece's: its item's own
    target is not held here.
    """
    company = world.company
    manager = world.actors["manager"]
    line = f"{SENDER_MARKER} <{company.owner_email}>"
    received = _did(
        "receive_owner_email",
        email_payload(
            line,
            subject=SUBJECT,
            body=f"Hello,\n\n{BODY_MARKER}",
            received_date="2025-03-07",
        ),
        manager,
    )
    assert received.result is not None
    email_id = UUID(received.result["email_id"])
    named = email_thing(email_id, SUBJECT, "2025-03-07")

    proposed_reply = run_command(
        "finalize_owner_reply",
        finalize_payload(email_id, _marked_reply(world), ANY_DIGEST),
        world.agent,
    )
    proposed_aside = run_command(
        "set_owner_email_aside",
        {"email_id": str(email_id), "reason": "other", "note": NOTE_MARKER},
        world.agent,
    )
    for outcome in (proposed_reply, proposed_aside):
        assert outcome.outcome == "proposed", outcome

    queue = queue_of(clients["read_only"], scope="all")
    proposals = {item["title"]: item for item in kind_of(queue, "proposal")["items"]}
    assert proposals["finalize_owner_reply"]["thing"] == named
    assert proposals["set_owner_email_aside"]["thing"] == named
    assert proposals["finalize_owner_reply"]["agent"] == "Alder Agent"
    for text in (
        ANSWER_MARKER,
        POINT_MARKER,
        NOTE_MARKER,
        BODY_MARKER,
        SENDER_MARKER,
        company.owner_email,
    ):
        assert text not in json.dumps(queue), text
    # The email still waits: a proposal finishes nothing.
    assert kind_of(queue)["count"] == 1

    # The log reads the same rule: the entries of the two proposals, and
    # of a person's decision, which names the command it decided.
    assert proposed_aside.result is not None
    rejected = _did(
        "reject_proposal",
        {"proposal_id": proposed_aside.result["proposal_id"]},
        manager,
    )
    entries = entries_of(clients["read_only"])
    assert entries[str(received.audit_id)]["thing"] == named
    assert entries[str(proposed_reply.audit_id)]["thing"] == named
    assert entries[str(proposed_aside.audit_id)]["thing"] == named
    assert entries[str(rejected.audit_id)]["thing"] == {
        **named,
        "command_name": "set_owner_email_aside",
    }


@pytest.mark.django_db
def test_the_log_asks_as_often_for_fifty_entries_of_the_three_as_for_two(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=work rules 6 and 10: the Audit log with its things asks
    the database the same number of times for a page of fifty entries of
    the three commands as for a page of two, and reads the owners'
    emails of a page once;
    fails_when=the list sends a statement more for fifty such entries
    than for two, as one statement for each entry to read its email; a
    page of fifty reads the table `owner_email`, or the stored results,
    with more than one statement; or an entry of the fifty names no
    email;
    no_claim=fifty entries: twenty-five emails taken in, thirteen of
    them replied to and twelve set aside, the finishing calls last, so
    that a page of two holds two calls that name their email by their
    payload. The two counts are made inside this test and compared with
    each other.
    """
    company = world.company
    manager = world.actors["manager"]
    client = clients["read_only"]
    taken = []
    for number in range(25):
        received = _did(
            "receive_owner_email",
            email_payload(company.owner_email, subject=f"A made-up question {number}"),
            manager,
        )
        assert received.result is not None
        taken.append(UUID(received.result["email_id"]))
    body = reply_body(company, [part("Thank you for writing.")])
    for number, email_id in enumerate(taken):
        if number % 2 == 0:
            read = read_letter(clients["manager"], email_id, body)
            _did(
                "finalize_owner_reply",
                finalize_payload(email_id, body, read.json()["letter_sha256"]),
                manager,
            )
        else:
            _did(
                "set_owner_email_aside",
                {"email_id": str(email_id), "reason": "no_reply_needed"},
                manager,
            )

    of_two = statements(client, AUDIT, limit=2)
    of_fifty = statements(client, AUDIT, limit=50)

    assert len(of_fifty) == len(of_two)
    listed = client.get(AUDIT, {"limit": 50}).json()["items"]
    assert len(listed) == 50
    assert [entry["command_name"] for entry in listed].count(
        "receive_owner_email"
    ) == 25
    assert {entry["command_name"] for entry in listed} == {
        "receive_owner_email",
        "finalize_owner_reply",
        "set_owner_email_aside",
    }
    # Twenty-five emails, each named twice: by the entry that took it in
    # and by the entry that finished it.
    assert all(entry["thing"]["kind"] == "owner_email" for entry in listed)
    assert sorted(entry["thing"]["target"]["email_id"] for entry in listed) == sorted(
        [str(email_id) for email_id in taken] * 2
    )
    assert {entry["thing"]["name"] for entry in listed} == {
        f"A made-up question {number}" for number in range(25)
    }
    # The emails and the stored results are each read once for a page.
    for sent in (of_two, of_fifty):
        assert len(naming(sent, "owner_email")) == 1
        assert len(naming(sent, "command_result")) == 1

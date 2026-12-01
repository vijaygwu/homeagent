"""`set_owner_email_aside` (the command, and the payload's half of
criterion 10 of docs/specs/m4-2-1-owner-emails.md): a person finishes an
email with no reply, for one of five reasons, with a few words for
`other` alone, and an email is finished once. Every test here is rolled
back.
"""

from typing import Any
from uuid import uuid4

import pytest

from actions.actor import CommandContext
from actions.registry import get_command
from actions.tests.world import World, audit_entry_of, table_counts
from conftest import TwoCompanies, run_command, staff_actor
from correspondence.commands.set_owner_email_aside import SetOwnerEmailAside
from correspondence.models import SET_ASIDE_REASONS, OwnerEmailHandling
from correspondence.tests.commands_support import (
    SET_ASIDE,
    Desk,
    ended,
    refused,
    state,
)
from correspondence.tests.support import (
    correspondence_rows,
    part,
    receive,
    reply_body,
    run_sql,
    set_aside,
)
from tenancy.context import set_company

THE_FIVE = [
    "no_reply_needed",
    "not_for_us",
    "answered_another_way",
    "duplicate",
    "other",
]


@pytest.fixture
def desk(world: World) -> Desk:
    return Desk(world)


def _handlings() -> list[tuple[Any, ...]]:
    """Every handling the company holds, by what it says."""
    return run_sql(
        "SELECT email_id, kind, reply_id, reason, note, staff_user_id "
        "FROM owner_email_handling ORDER BY id"
    )


@pytest.mark.django_db
def test_each_of_the_five_reasons_is_stored(desk: Desk) -> None:
    """protects=the table `owner_email_handling` and criterion 10: an
    email is set aside for one of five reasons, with a note for `other`
    alone, by the person who called;
    fails_when=one of the five reasons is refused; the handling's row
    holds another email, another kind than `set_aside`, a reply, another
    reason, a note with a reason that is not `other` or none with `other`,
    or another person than the caller; the result is not the row's id;
    the call stores a reply, a second handling or a row of another table
    beside its stored result and its audit entry; the audit entry names an
    association; or the five reasons of the models are not the spec's, in
    its order;
    no_claim=an email for each reason, set aside by a manager.
    """
    assert SET_ASIDE_REASONS == THE_FIVE
    manager_id = desk.world.staff_ids["manager"]
    for reason in THE_FIVE:
        email_id = desk.email()
        note = "Answered at the front desk" if reason == "other" else None
        before, (rows, counts) = _handlings(), state()
        outcome = set_aside(desk.manager, email_id, reason, note=note)
        assert ended(outcome) == ("executed", None, None), (reason, outcome)
        assert outcome.result is not None and set(outcome.result) == {"handling_id"}
        (row,) = [row for row in _handlings() if row not in before]
        assert row == (email_id, "set_aside", None, reason, note, manager_id), reason
        handling = OwnerEmailHandling.objects.get(pk=outcome.result["handling_id"])
        assert handling.email_id == email_id
        after = correspondence_rows()
        assert (after["owner_email"], after["owner_reply"]) == (
            rows["owner_email"],
            rows["owner_reply"],
        )
        assert table_counts() == {
            **counts,
            "owner_email_handling": counts["owner_email_handling"] + 1,
            "command_result": counts["command_result"] + 1,
            "audit_entry": counts["audit_entry"] + 1,
        }
        entry = audit_entry_of(outcome)
        assert (entry.outcome, entry.association_id, entry.actor_id) == (
            "executed",
            None,
            manager_id,
        )
    # The command names its email and no association.
    command = get_command(SET_ASIDE)
    valid = command.Payload.model_validate(
        {"email_id": str(email_id), "reason": "other", "note": "A few words"}
    )
    assert [
        (model.__name__, row_id) for model, row_id in command.references(valid)
    ] == [("OwnerEmail", email_id)]
    assert command.association_of(valid) is None


@pytest.mark.django_db
def test_a_note_is_trimmed_and_taken_at_its_two_edges(desk: Desk) -> None:
    """protects=the table's rule of a note, 1 to 200 characters, and the
    payload's trimming: a note of one character and of exactly 200 is
    taken, with the white space at its two ends removed and nothing inside
    it changed;
    fails_when=a note of 1 or of 200 characters is refused, is stored
    with the white space of its ends, or is stored with a space or a line
    end inside it changed;
    no_claim=three emails set aside as `other`.
    """
    for sent, stored in (
        ("n", "n"),
        (f"  {'n' * 200}\n", "n" * 200),
        (
            "\tCalled  the owner,\nwho is content. ",
            "Called  the owner,\nwho is content.",
        ),
    ):
        email_id = desk.email()
        outcome = set_aside(desk.manager, email_id, "other", note=sent)
        assert ended(outcome) == ("executed", None, None), outcome
        assert OwnerEmailHandling.objects.get(email_id=email_id).note == stored


NOT_VALID: list[tuple[str, dict[str, Any], str]] = [
    (
        "a note with a reason that is not other",
        {"reason": "duplicate", "note": "Seen before"},
        "payload: note_not_of_reason",
    ),
    (
        "a note with the first reason",
        {"reason": "no_reply_needed", "note": "n"},
        "payload: note_not_of_reason",
    ),
    (
        "other with a note of null",
        {"reason": "other", "note": None},
        "payload: note_not_of_reason",
    ),
    ("other with no note at all", {"reason": "other"}, "payload: note_not_of_reason"),
    (
        "a note of no character",
        {"reason": "other", "note": ""},
        "payload.note: string_too_short",
    ),
    (
        "a note of white space alone",
        {"reason": "other", "note": " \n\t "},
        "payload.note: string_too_short",
    ),
    (
        "a note of 201 characters",
        {"reason": "other", "note": "n" * 201},
        "payload.note: string_too_long",
    ),
    (
        "an empty note with another reason",
        {"reason": "not_for_us", "note": ""},
        "payload.note: string_too_short",
    ),
    (
        "a reason that is none of the five",
        {"reason": "spam", "note": None},
        "payload.reason: literal_error",
    ),
    (
        "the invoice inbox's reason",
        {"reason": "not_invoice", "note": None},
        "payload.reason: literal_error",
    ),
    ("no reason", {"note": None}, "payload.reason: missing"),
    (
        "a field the command does not have",
        {"reason": "duplicate", "note": None, "reply_id": str(uuid4())},
        "payload.reply_id: extra_forbidden",
    ),
    (
        "a kind",
        {"reason": "duplicate", "kind": "replied"},
        "payload.kind: extra_forbidden",
    ),
]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("fields", "detail"),
    [case[1:] for case in NOT_VALID],
    ids=[case[0] for case in NOT_VALID],
)
def test_a_payload_that_breaks_a_rule_is_refused(
    desk: Desk, fields: dict[str, Any], detail: str
) -> None:
    """protects=criterion 10, the payload's half: a note is given exactly
    when the reason is `other`, is 1 to 200 characters, and the reason is
    one of the five;
    fails_when=a note with a reason other than `other`, `other` with no
    note, a note of no character or of 201, a reason that is none of the
    five, or a field the command does not have is taken, ends as anything
    but `rejected_invalid` with `validation_error` and the rule's own
    error, or stores a handling; or the email cannot be set aside
    afterwards with a payload that is right;
    no_claim=one thing wrong at a time, for an email that waits.
    """
    email_id = desk.email()
    refused(
        SET_ASIDE,
        {"email_id": str(email_id), **fields},
        desk.manager,
        "validation_error",
        detail,
    )
    # The email still waits, and the same call put right is carried out.
    assert not OwnerEmailHandling.objects.filter(email_id=email_id).exists()
    right = set_aside(desk.manager, email_id, "other", note="A few words")
    assert ended(right) == ("executed", None, None), right


@pytest.mark.django_db
def test_an_email_that_is_finished_is_not_set_aside(desk: Desk) -> None:
    """protects=criterion 10 and owner email rule 1: an email is finished
    once, by a reply or by being set aside, and a second ending is refused
    by the command itself;
    fails_when=an email that was set aside, or that has a reply, is set
    aside by the same or another person, for the same or another reason,
    or the call ends as anything but `rejected_invalid` with
    `already_finished`, as with `duplicate` where only the unique key
    stopped it, or changes or adds a handling;
    no_claim=calls one after another in one transaction; two that overlap
    are in test_finished_once_real_commit.py.
    """
    accountant = desk.world.actors["accountant"]
    aside = desk.email()
    assert set_aside(desk.manager, aside, "not_for_us").outcome == "executed"
    replied = desk.email()
    body = reply_body(desk.company, [part("Thank you for writing.")])
    desk.carries_out(replied, body, desk.letter(replied, body)[1])
    waiting = desk.email()

    handlings = _handlings()
    for email_id in (aside, replied):
        for actor, fields in (
            (desk.manager, {"reason": "not_for_us", "note": None}),
            (accountant, {"reason": "other", "note": "A second ending"}),
        ):
            refused(
                SET_ASIDE,
                {"email_id": str(email_id), **fields},
                actor,
                "already_finished",
            )
    assert _handlings() == handlings
    # An email nobody has finished is still set aside.
    assert set_aside(accountant, waiting, "duplicate").outcome == "executed"
    assert len(_handlings()) == len(handlings) + 1


@pytest.mark.django_db
def test_an_email_of_another_company_is_not_found(
    desk: Desk, two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=design rule 1 and ledger rule 8: an email that is not the
    company's ends `not_found` before the handler is asked, and reads as
    an id that exists nowhere does;
    fails_when=an email of another company, or an id of no email, is set
    aside, ends as anything but `rejected_invalid` with `not_found` and
    the detail `not found`, reaches the handler, or stores a handling in
    either company;
    no_claim=the handler is replaced for the two calls by one that fails,
    so a call that reached it would end `failed`; the fence itself is the
    tables' tests'.
    """
    other = two_companies.b
    set_company(other.id)
    theirs = receive(staff_actor(other.admin_id), other.owner_email)
    their_rows = correspondence_rows()
    set_company(desk.company.id)

    def reached(payload: Any, ctx: CommandContext) -> Any:
        raise AssertionError("the handler was asked")

    with monkeypatch.context() as patch:
        patch.setattr(SetOwnerEmailAside, "handle", staticmethod(reached))
        for email_id in (theirs, uuid4()):
            refused(
                SET_ASIDE,
                {"email_id": str(email_id), "reason": "duplicate", "note": None},
                desk.manager,
                "not_found",
                "not found",
            )
        # The handler that fails is the one a call reaches.
        ours = desk.email()
        reaching = run_command(
            SET_ASIDE,
            {"email_id": str(ours), "reason": "duplicate", "note": None},
            desk.manager,
        )
        assert reaching.outcome == "failed"
    set_company(other.id)
    assert correspondence_rows() == their_rows
    set_company(desk.company.id)

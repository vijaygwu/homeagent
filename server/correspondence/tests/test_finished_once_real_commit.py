"""An email is finished once, whatever is sent at the same moment
(criterion 10 of docs/specs/m4-2-1-owner-emails.md), in two real
connections: a reply and a setting aside, in either order, two replies,
and two settings aside, each pair sent for one email.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes
a company of its own for each pair, and leaves its rows behind, as the
tests in agents/tests/test_inbox_real_commit.py do. The three tables are
append-only for every role, so a committed email, reply or handling is
never deleted: each is a row of a company no other test is given, which
the fence keeps from every other company's readings and counts. It holds
a thread still blocked after a second, and so it is marked `serial`: the
gate runs it after the side-by-side tests, alone. This file holds no test
that is rolled back.
"""

import secrets
import threading
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction

from accounts.bootstrap import create_staff
from actions import execute as execute_module
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from audit.models import AuditEntry
from conftest import PASSWORD, executed, staff_actor
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReply
from correspondence.tests.commands_support import FINALIZE, SET_ASIDE, digest
from ledger.tests.books import CommittedBooks, commit_books
from ledger.tests.closing import (
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    held_for,
    thread_for,
)
from tenancy.context import set_company

# What each of the two calls of a pair is.
PAIRS = [
    ("reply", "set_aside"),
    ("set_aside", "reply"),
    ("reply", "reply"),
    ("set_aside", "set_aside"),
]
# The reason a setting aside gives, by its place in the pair, so that the
# row that stands says which of two settings aside wrote it.
REASONS = {"first": "no_reply_needed", "second": "answered_another_way"}


def _committed_email(label: str) -> tuple[CommittedBooks, Actor, UUID]:
    """A committed company with an association, a second staff member and
    one new owner's email: the books, the second person and the email's
    id."""
    committed = commit_books(label)
    with transaction.atomic():
        set_company(committed.company_id)
        accountant = staff_actor(
            create_staff(
                committed.company_id,
                f"commit-{secrets.token_hex(8)}@example.com",
                "accountant",
                PASSWORD,
            )
        )
        email_id = UUID(
            executed(
                "receive_owner_email",
                {
                    "source_key": "commit:1",
                    "received_date": "2025-03-10",
                    "from_address": "A Made-up Owner <nobody@owners.example.com>",
                    "subject": "A question asked twice",
                    "body": "Hello,\n\nMay I keep a second cat?",
                },
                committed.admin,
            )["email_id"]
        )
    return committed, accountant, email_id


def _answer(place: str) -> str:
    return f"This is the {place} reply."


def _call(
    kind: str, place: str, email_id: UUID, association_id: UUID
) -> tuple[str, dict[str, Any]]:
    """The command and the payload of one call of a pair: a reply of one
    part that cites nothing, whose letter is its answer, or a setting
    aside."""
    if kind == "reply":
        return FINALIZE, {
            "email_id": str(email_id),
            "association_id": str(association_id),
            "unit_id": None,
            "parts": [{"point": None, "answer": _answer(place), "sources": []}],
            "letter_sha256": digest(_answer(place)),
        }
    return SET_ASIDE, {
        "email_id": str(email_id),
        "reason": REASONS[place],
        "note": None,
    }


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize(("first_kind", "second_kind"), PAIRS)
def test_two_endings_sent_together_for_one_email_leave_one(
    django_db_blocker: Any, first_kind: str, second_kind: str
) -> None:
    """protects=criterion 10 and owner email rule 1: an email is finished
    once, whatever is sent at the same moment: of a reply and a setting
    aside, of two replies and of two settings aside, one is carried out
    and the other is refused, and the email then has one handling and at
    most one reply;
    fails_when=two calls that end one email at once are both carried out,
    or leave two handlings, two replies, a reply with no handling or a
    handling with another's reply; the second is not held while the
    first's rows are not committed; the second, which overlapped the
    first, ends anything but `rejected_invalid` with `duplicate`, as
    `failed` would; the row that stands is not the first one's, by its
    person, its kind, its reason and its letter; or a call sent after
    both have ended is carried out or ends anything but
    `already_finished`;
    no_claim=two threads of one process, each with a connection of its
    own; the first is held after its handler wrote its rows and before
    its call ends, so the second cannot see them and meets the unique
    key; a reply here cites nothing, and its letter is its answer.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed, accountant, email_id = _committed_email(
            f"Concurrent {first_kind} and {second_kind}"
        )
        association_id = committed.books.association_id
        people = {"first": committed.admin, "second": accountant}

        def sending(kind: str, place: str) -> Any:
            name, payload = _call(kind, place, email_id, association_id)
            return lambda: execute(
                name, payload, f"commit:{uuid4().hex}", people[place]
            )

        reached, release = threading.Event(), threading.Event()
        outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
        threads = {
            "a": thread_for("a", sending(first_kind, "first"), outs["a"]),
            "b": thread_for("b", sending(second_kind, "second"), outs["b"]),
        }
        with pytest.MonkeyPatch.context() as patch:
            # The first is held where its handler has written its rows
            # and the call has not ended: nothing of it is committed.
            patch.setattr(
                execute_module,
                "_conclude",
                held_for("a", execute_module._conclude, reached, release),
            )
            try:
                threads["a"].start()
                assert reached.wait(GIVE_UP_AFTER), "the first never wrote its rows"
                # The second does not see the first one's rows, writes
                # its own, and waits at the unique key.
                threads["b"].start()
                threads["b"].join(STILL_BLOCKED_AFTER)
                assert threads["b"].is_alive(), f"the second finished: {outs['b']}"
                assert "result" not in outs["b"]
            finally:
                release.set()
                for thread in threads.values():
                    if thread.ident is not None:
                        thread.join(GIVE_UP_AFTER)
        assert not any(thread.is_alive() for thread in threads.values())
        for name in ("a", "b"):
            assert "error" not in outs[name], (name, outs[name])
        first: CommandOutcome = outs["a"]["result"]
        second: CommandOutcome = outs["b"]["result"]

        assert (first.outcome, first.error_code) == ("executed", None), first
        assert first.result is not None
        # The two overlapped: the second met the unique key.
        assert (second.outcome, second.error_code, second.result) == (
            "rejected_invalid",
            "duplicate",
            None,
        ), second

        def stored() -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
            """The email's replies and its handlings, as a new
            transaction sees them."""
            with transaction.atomic():
                set_company(committed.company_id)
                assert OwnerEmail.objects.filter(pk=email_id).count() == 1
                return (
                    list(
                        OwnerReply.objects.filter(email_id=email_id).values_list(
                            "id", "letter", "letter_sha256", "staff_user_id"
                        )
                    ),
                    list(
                        OwnerEmailHandling.objects.filter(
                            email_id=email_id
                        ).values_list(
                            "id", "kind", "reply_id", "reason", "staff_user_id"
                        )
                    ),
                )

        replies, handlings = stored()
        # One handling, the first one's, and at most one reply.
        assert len(handlings) == 1
        if first_kind == "reply":
            ((reply_id, letter, letter_sha256, replied_by),) = replies
            assert (str(reply_id), letter, letter_sha256, replied_by) == (
                first.result["reply_id"],
                _answer("first"),
                digest(_answer("first")),
                committed.admin.id,
            )
            assert handlings[0][1:] == (
                "replied",
                reply_id,
                None,
                committed.admin.id,
            )
        else:
            # Where the second was a reply, its own row went with it.
            assert replies == []
            assert (str(handlings[0][0]), *handlings[0][1:]) == (
                first.result["handling_id"],
                "set_aside",
                None,
                REASONS["first"],
                committed.admin.id,
            )
        assert second.audit_id is not None
        with transaction.atomic():
            set_company(committed.company_id)
            entry = AuditEntry.objects.get(pk=second.audit_id)
            assert (entry.outcome, entry.error_code, entry.actor_id) == (
                "rejected_invalid",
                "duplicate",
                accountant.id,
            )

        # A call sent after both have ended sees the handling, and is
        # refused by the command itself.
        for kind in ("reply", "set_aside"):
            name, payload = _call(kind, "second", email_id, association_id)
            with transaction.atomic():
                late = execute(name, payload, f"commit:{uuid4().hex}", accountant)
            assert (late.outcome, late.error_code) == (
                "rejected_invalid",
                "already_finished",
            ), (kind, late)
        assert stored() == (replies, handlings)
        assert not connection.in_atomic_block
        connection.close()

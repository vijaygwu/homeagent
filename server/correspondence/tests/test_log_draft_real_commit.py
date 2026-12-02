"""An email is drafted once, whatever is sent at the same moment
(criterion 2 of docs/specs/m4-2-2-owner-reply-agent.md: "Two calls that
overlap end, the second, `duplicate`"), in two real connections: two
calls of `log_owner_reply_draft` for one email, of drafts that need a
person and of drafts that each wait as a proposal of their own.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes
a company of its own for each pair, and leaves its rows behind, as the
tests in test_finished_once_real_commit.py do. The table is append-only
for every role, so a committed draft is never deleted: each is a row of a
company no other test is given, which the fence keeps from every other
company's readings and counts. It holds a thread still blocked after a
second, and so it is marked `serial`: the gate runs it after the
side-by-side tests, alone. This file holds no test that is rolled back.
"""

import threading
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction

from actions import execute as execute_module
from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Proposal
from audit.models import AuditEntry
from conftest import executed
from correspondence.models import OwnerEmail, OwnerReplyDraft
from correspondence.tests.drafts_support import (
    LOG,
    log_payload,
    propose_reply,
    reply_agent,
    waits_as,
)
from correspondence.tests.support import part
from ledger.tests.actors import system_actor
from ledger.tests.books import CommittedBooks, commit_books
from ledger.tests.closing import (
    GIVE_UP_AFTER,
    STILL_BLOCKED_AFTER,
    held_for,
    thread_for,
)
from tenancy.context import set_company

# What the two drafts of a pair are.
KINDS = ["needs_person", "proposed"]


def _committed_email(label: str) -> tuple[CommittedBooks, Actor, UUID]:
    """A committed company with an association, the agent that drafts and
    one new owner's email: the books, the agent and the email's id."""
    committed = commit_books(label)
    with transaction.atomic():
        set_company(committed.company_id)
        agent = reply_agent(committed.company_id)
        email_id = UUID(
            executed(
                "receive_owner_email",
                {
                    "source_key": "commit:draft:1",
                    "received_date": "2025-03-10",
                    "from_address": "A Made-up Owner <nobody@owners.example.com>",
                    "subject": "A question drafted twice",
                    "body": "Hello,\n\nMay I keep a second cat?",
                },
                committed.admin,
            )["email_id"]
        )
    return committed, agent, email_id


def _open_point(place: str) -> str:
    """What the draft of a call says it left open, by its place in the
    pair, so that the row that stands says which of the two wrote it."""
    return f"The {place} call left this open"


def _payload(
    kind: str, place: str, committed: CommittedBooks, agent: Actor, email_id: UUID
) -> dict[str, Any]:
    """The payload of one call of a pair: a draft that needs a person, or
    one that waits as a proposal of its own, which the agent made and
    committed before the two calls are sent."""
    association_id = committed.books.association_id
    fields: dict[str, Any] = {"left_open": [_open_point(place)]}
    if kind == "proposed":
        with transaction.atomic():
            set_company(committed.company_id)
            proposal_id = propose_reply(
                agent,
                email_id,
                {
                    "association_id": str(association_id),
                    "unit_id": None,
                    "parts": [part(f"This is the {place} draft.")],
                },
            )
        fields |= waits_as(proposal_id)
    return log_payload(email_id, agent, association_id, **fields)


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize("kind", KINDS)
def test_two_drafts_sent_together_for_one_email_leave_one(
    django_db_blocker: Any, kind: str
) -> None:
    """protects=criterion 2 and rule 7 of the piece: an email is drafted
    once, whatever is sent at the same moment: of two calls of
    `log_owner_reply_draft` for one email one is carried out and the
    other is refused, and the email then has one draft;
    fails_when=two calls that record a draft of one email at once are
    both carried out, or leave two drafts; the second is not held while
    the first's row is not committed; the second, which overlapped the
    first, ends anything but `rejected_invalid` with `duplicate`, as
    `failed` would; the row that stands is not the first one's, by what
    it left open and by its proposal; or a call sent after both have
    ended is carried out or ends anything but `already_drafted`;
    no_claim=two threads of one process, each with a connection of its
    own; the first is held after its handler wrote its row and before its
    call ends, so the second cannot see it and meets the unique key. That
    the runner then takes back the proposal it made in the same
    transaction is the runner's own test: here each proposal was
    committed before the two calls, and both still wait afterwards.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed, agent, email_id = _committed_email(f"Concurrent {kind} drafts")
        system = system_actor(committed.company_id)
        payloads = {
            place: _payload(kind, place, committed, agent, email_id)
            for place in ("first", "second")
        }

        def sending(place: str) -> Any:
            return lambda: execute(
                LOG, payloads[place], f"commit:{uuid4().hex}", system
            )

        reached, release = threading.Event(), threading.Event()
        outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
        threads = {
            "a": thread_for("a", sending("first"), outs["a"]),
            "b": thread_for("b", sending("second"), outs["b"]),
        }
        with pytest.MonkeyPatch.context() as patch:
            # The first is held where its handler has written its row and
            # the call has not ended: nothing of it is committed.
            patch.setattr(
                execute_module,
                "_conclude",
                held_for("a", execute_module._conclude, reached, release),
            )
            try:
                threads["a"].start()
                assert reached.wait(GIVE_UP_AFTER), "the first never wrote its row"
                # The second does not see the first one's row, writes its
                # own, and waits at the unique key.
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

        def stored() -> list[tuple[Any, ...]]:
            """The email's drafts, as a new transaction sees them."""
            with transaction.atomic():
                set_company(committed.company_id)
                assert OwnerEmail.objects.filter(pk=email_id).count() == 1
                return list(
                    OwnerReplyDraft.objects.filter(email_id=email_id).values_list(
                        "id", "outcome", "proposal_id", "left_open"
                    )
                )

        drafts = stored()
        # One draft, the first one's.
        ((draft_id, outcome, proposal_id, left_open),) = drafts
        assert str(draft_id) == first.result["draft_id"]
        assert left_open == [_open_point("first")]
        assert (outcome, None if proposal_id is None else str(proposal_id)) == (
            payloads["first"]["outcome"],
            payloads["first"]["proposal_id"],
        )
        assert second.audit_id is not None
        with transaction.atomic():
            set_company(committed.company_id)
            entry = AuditEntry.objects.get(pk=second.audit_id)
            assert (entry.outcome, entry.error_code, entry.actor_type) == (
                "rejected_invalid",
                "duplicate",
                "system",
            )
            if kind == "proposed":
                # Each proposal was committed before the calls: both
                # still wait, and one of them is named by no draft.
                assert list(
                    Proposal.objects.filter(
                        pk__in=[
                            payloads["first"]["proposal_id"],
                            payloads["second"]["proposal_id"],
                        ]
                    ).values_list("status", flat=True)
                ) == ["pending", "pending"]

        # A call sent after both have ended sees the draft, and is
        # refused by the command itself.
        with transaction.atomic():
            late = execute(LOG, payloads["second"], f"commit:{uuid4().hex}", system)
        assert (late.outcome, late.error_code) == (
            "rejected_invalid",
            "already_drafted",
        ), late
        assert stored() == drafts
        assert not connection.in_atomic_block
        connection.close()

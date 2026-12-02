"""Two runs of the Owner reply agent's runner at one moment leave one
draft and one proposal (criterion 11 of
docs/specs/m4-2-2-owner-reply-agent.md), in two real connections: the
second run's reply is the first one's again, or another.

Nothing of the runner locks a row: what two writers may not both do is
held by the keys. The two runs make their calls under the same two
idempotency keys, `owner-reply-agent:<email id>` and
`owner-reply-agent:log:<email id>`, so the second waits at the first key
until the first run commits, and then finds what the first stored.

The test uses `django_db_blocker.unblock()` and no django_db mark, makes
a company of its own for each case, and leaves its rows behind, as the
tests in correspondence/tests/test_log_draft_real_commit.py do: the
drafts' table is append-only for every role, so a committed draft is
never deleted, and each is a row of a company no other test is given. It
holds a thread still blocked after a second, and so it is marked
`serial`: the gate runs it after the side-by-side tests, alone. This file
holds no test that is rolled back.
"""

import secrets
import threading
from typing import Any
from uuid import UUID

import pytest
from django.db import connection, transaction

from agents import owner_reply
from agents.owner_reply import (
    GONE,
    PASSED_OVER,
    RECORDED,
    SKIPPED,
    Drafted,
    draft_replies,
)
from agents.owner_reply_model import OwnerReplyDraft
from agents.tests.owner_reply_runner_support import (
    ScriptedOwnerReplyModel,
    drafted,
    never_called,
    no_pause,
    proposals_of,
)
from agents.tests.owner_reply_support import part, quoted, section
from conftest import executed
from correspondence.models import OwnerReplyDraft as DraftRow
from ledger.tests.books import CommittedBooks, commit_books
from ledger.tests.closing import GIVE_UP_AFTER, STILL_BLOCKED_AFTER
from tenancy.context import set_company

# The one section of the one document of the committed association.
RULE = "Quiet hours begin at dusk."
# What the second run's reply is, beside the first one's.
CASES = ["the same reply", "another reply"]


def _committed_email(label: str) -> tuple[CommittedBooks, UUID]:
    """A committed company with an association that has books and one
    document, a person who owns one home of it, and one new email from
    that person's address: the books and the email's id."""
    committed = commit_books(label)
    admin = committed.admin
    association_id = str(committed.books.association_id)
    address = f"commit-{secrets.token_hex(8)}@owners.example.com"
    with transaction.atomic():
        set_company(committed.company_id)
        unit_id = executed(
            "create_unit",
            {
                "association_id": association_id,
                "label": "C1",
                "street": "1 Commit Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
            admin,
        )["unit_id"]
        person_id = executed(
            "create_person", {"full_name": "A Made-up Owner", "email": address}, admin
        )["person_id"]
        executed(
            "set_ownership",
            {"unit_id": unit_id, "person_ids": [person_id], "start_date": "2024-01-01"},
            admin,
        )
        executed(
            "record_document",
            {
                "association_id": association_id,
                "kind": "rules",
                "title": "Rules of a Made-up Place",
                "effective_date": "2024-06-01",
                "sections": [{"number": "1", "heading": "Quiet Hours", "body": RULE}],
            },
            admin,
        )
        email_id = UUID(
            executed(
                "receive_owner_email",
                {
                    "source_key": "commit:run:1",
                    "received_date": "2025-03-10",
                    "from_address": f"A Made-up Owner <{address}>",
                    "subject": "A question drafted twice",
                    "body": "Hello,\n\nWhen do quiet hours begin?",
                },
                admin,
            )["email_id"]
        )
    return committed, email_id


def _reply(point: str) -> OwnerReplyDraft:
    """A draft of one part that quotes the rule whole, under that
    point."""
    return drafted(part(quoted(RULE), section("D1", "1"), point=point))


def _run(company_id: UUID, email_id: UUID, model: Any, out: dict[str, Any]) -> None:
    """Thread body: one run for the one email, on the thread's own
    connection, in the runner's own transactions."""
    try:
        (out["result"],) = draft_replies(company_id, [email_id], model, pause=no_pause)
    except BaseException as exc:  # reported by the test, not swallowed
        out["error"] = exc
        raise
    finally:
        connection.close()


# serial: asserts that a thread is still blocked after one second, and commits rows that two threads race for
@pytest.mark.serial
@pytest.mark.parametrize("case", CASES)
def test_two_runs_at_one_moment_leave_one_draft_and_one_proposal(
    django_db_blocker: Any, case: str
) -> None:
    """protects=criterion 11 and rule 7 of the piece: an email is drafted
    once: two runs that overlap leave one draft and one proposal;
    fails_when=two runs for one email at one moment leave two drafts or
    two proposals, a proposal that no draft names, or a draft that needs
    a person beside one that waits; the second run is not held at the
    first key while the first has not committed; the second run stops,
    or, with another reply, keeps anything of its own; or a run made
    after both calls the model;
    no_claim=two threads of one process, each with a connection of its
    own; the first is held after it has written its proposal and its
    draft and before its transaction ends, so the second sees neither at
    its second look and meets the first key. The runner's keys are the
    email's own, so the second run meets a stored call and never the
    table's unique key: `duplicate` is the log command's own test.
    """
    with django_db_blocker.unblock():
        assert not connection.in_atomic_block
        committed, email_id = _committed_email(f"Concurrent runs, {case}")
        company_id = committed.company_id
        models = {
            "a": ScriptedOwnerReplyModel(_reply("When quiet hours begin")),
            "b": ScriptedOwnerReplyModel(
                _reply(
                    "When quiet hours begin"
                    if case == "the same reply"
                    else "The hours of quiet"
                )
            ),
        }
        reached, release = threading.Event(), threading.Event()
        outs: dict[str, dict[str, Any]] = {"a": {}, "b": {}}
        threads = {
            name: threading.Thread(
                target=_run,
                args=(company_id, email_id, models[name], outs[name]),
                name=f"thread-{name}",
            )
            for name in ("a", "b")
        }
        real_write = owner_reply._write

        def held_write(*arguments: Any) -> Any:
            """The runner's write, except that the first thread stops
            after it: its proposal and its draft are written, and nothing
            of them is committed."""
            written = real_write(*arguments)
            if threading.current_thread().name == "thread-a":
                reached.set()
                assert release.wait(GIVE_UP_AFTER), "the first was never released"
            return written

        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(owner_reply, "_write", held_write)
            try:
                threads["a"].start()
                assert reached.wait(GIVE_UP_AFTER), "the first never wrote its draft"
                # The second sees neither the first one's draft nor its
                # proposal, is sent, and waits at the first key.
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
        first: Drafted = outs["a"]["result"]
        second: Drafted = outs["b"]["result"]
        # Each run was sent once: neither met the other's draft before
        # its own call.
        assert [len(models[name].requests) for name in ("a", "b")] == [1, 1]

        assert (first.state, first.outcome, first.disposition) == (
            RECORDED,
            "proposed",
            "drafted",
        ), first
        if case == "the same reply":
            # The second run's two calls were the first one's again: it
            # was handed what the first stored, and wrote nothing.
            assert (second.state, second.draft_id, second.proposal_id) == (
                RECORDED,
                first.draft_id,
                first.proposal_id,
            ), second
        else:
            # The second run's calls were others under the same keys: it
            # kept nothing of its own.
            assert (second.state, second.why) == (SKIPPED, "key_reuse_mismatch"), second
            assert (second.draft_id, second.proposal_id) == (None, None)

        with transaction.atomic():
            set_company(company_id)
            drafts = list(
                DraftRow.objects.filter(email_id=email_id).values_list(
                    "id", "outcome", "disposition", "proposal_id"
                )
            )
            # One draft, the first one's, which waits as the one proposal.
            assert drafts == [
                (first.draft_id, "proposed", "drafted", first.proposal_id)
            ]
            (proposal,) = proposals_of(email_id)
            assert (proposal.id, proposal.status) == (first.proposal_id, "pending")
            assert [one["point"] for one in proposal.payload["parts"]] == [
                "When quiet hours begin"
            ]

        # A run made after both takes the email up no more.
        (late,) = draft_replies(company_id, [email_id], never_called())
        assert (late.state, late.why) == (PASSED_OVER, GONE)
        with transaction.atomic():
            set_company(company_id)
            assert DraftRow.objects.filter(email_id=email_id).count() == 1
            assert len(proposals_of(email_id)) == 1
        assert not connection.in_atomic_block
        connection.close()

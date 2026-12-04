"""`manage.py draft_owner_replies` (criterion 22 of
docs/specs/m4-2-2-owner-reply-agent.md): what it needs before it starts,
the line it writes in the agent's tracked record before its first request,
the lines it prints for each email, its totals with what it passed over by
reason, and its exit when a run reaches its limit or stops.

The runner's own rules are held by the runner's tests. Every request here
goes to a transport in the provider's place; no test calls a model. Every
test here is rolled back.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.models import Proposal
from actions.tests.world import World
from agents import model as model_module
from agents import owner_reply as runner
from agents.files import AgentFiles
from agents.owner_reply import emails_to_draft
from agents.owner_reply_model import CURRENT_OWNER_REPLY_PROMPT, largest_call_micro
from agents.owner_reply_record import render_owner_reply_document
from agents.prices import micro_to_dollars
from agents.spend import append_line
from agents.tests.owner_reply_runner_support import (
    FINALIZE,
    NAME,
    NAME_POINT,
    Post,
    draft_of,
    status_of,
)
from agents.tests.support import (
    CannedTransport,
    Ran,
    api_error,
    jsonl,
    manage,
    message,
)
from correspondence.models import OwnerReplyDraft as DraftRow

Json = dict[str, Any]
MODEL = "claude-opus-5-5"
QUOTE = chr(0x22)
USAGE = {
    "input_tokens": 300,
    "output_tokens": 150,
    "cache_read_input_tokens": 0,
    "cache_creation_input_tokens": 3_000,
}
# One call of the largest size, and what is left of nine tenths of the
# limit of 60 dollars with nothing spent, in millionths of a dollar.
LARGEST = 1_080_000
RESERVABLE = 54_000_000
NO_LIMIT = (
    f"--max-usd is needed with the model {MODEL}: it is the most this one run "
    "may reserve, and no call is made without it"
)
NO_STAND_IN = (
    "the stand-in is not taken here: it knows no email of a company, so every "
    "email sent to it would come back with no part, and a draft is for good; "
    "the stand-in drafts through seed_owner_reply_drafts alone"
)
OVER_THE_RUNS_LIMIT = (
    "one call of the largest size can cost 1.080000 dollars, which is over "
    "--max-usd, 1.079999"
)
OVER_WHAT_IS_LEFT = (
    "one call of the largest size can cost 1.080000 dollars, and 1.079999 "
    "are left of nine tenths of the limit of 60.000000"
)


def source(kind: str, **named: str) -> Json:
    return {
        "kind": kind,
        "document": named.get("document"),
        "section": named.get("section"),
        "figure": named.get("figure"),
    }


def name_part() -> Json:
    """A usable part: the one sentence of section 1 of the fixture's
    declaration, quoted and cited."""
    return {
        "point": NAME_POINT,
        "answer": f"{QUOTE}{NAME}{QUOTE}",
        "sources": [source("section", document="D1", section="1")],
    }


def drafted(*parts: Json, left_open: tuple[str, ...] = ()) -> Json:
    return {"parts": list(parts), "left_open": list(left_open)}


@pytest.fixture
def post(world: World) -> Post:
    return Post(world)


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model. No wait
    is made between two attempts of one call."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(runner, "wait_between_attempts", lambda seconds: None)
    return transport


def run(post: Post, *arguments: str) -> Ran:
    return manage("draft_owner_replies", "--company", str(post.company_id), *arguments)


def spent_already(files: AgentFiles, micro: int) -> None:
    """A ledger that opens with so much spent already, and nothing else."""
    if files.spend_ledger.exists():
        files.spend_ledger.unlink()
    append_line(
        files.spend_ledger,
        {
            "type": "opening",
            "already_spent_microusd": micro,
            "at": "2026-12-01T08:00:00+00:00",
        },
    )


def proposal_of(email_id: UUID) -> UUID:
    (found,) = [
        proposal.id
        for proposal in Proposal.objects.filter(command_name=FINALIZE)
        if proposal.payload.get("email_id") == str(email_id)
    ]
    return found


@pytest.mark.django_db
def test_a_run_writes_its_line_before_its_first_request_and_says_what_it_did(
    post: Post, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the command takes the guard's lock and appends its one
    line to the agent's tracked record before its first request, prints
    one line for each email that says what became of it, and its totals
    say how many emails it passed over for each reason; with the loop on,
    as the switch of this build has it, the record's line names the
    repair, an answer the checks left out is asked for once more, and the
    email's line says the two counts;
    fails_when=the record's line is written after the first request or
    not at all, or does not hold the repair's version; a line or a total
    is not of what the run did; an email that was passed over is not said
    with its reason; the answer that was left out is not asked for again,
    so that three requests are made and not four; or a line holds a
    character of an email;
    no_claim=the replies are the transport's; the runner's own rules are
    held by its own tests, and what a repair's request holds by the tests
    of the repair's runner. The switch is taken as its module holds it
    and is not set here: the test fails in a build whose switch is None.
    """
    first = post.email()
    nobody = post.email("Nobody <nobody-on-record@owners.example.com>")
    of_two = post.email(
        post.owner(post.association_id, post.company.association_ids[1])
    )
    no_answer = post.email()
    in_part = post.email()
    held: list[list[Json]] = []

    def answering(reply: Json) -> Any:
        def answer(request: Any) -> Any:
            # What the record held when the request was made.
            held.append(jsonl(files.owner_reply_runs_record))
            return message(reply, usage=USAGE)

        return answer

    api.replies = [
        answering(drafted(name_part())),
        answering(drafted(left_open=("A request to do something",))),
        answering(
            drafted(
                name_part(),
                {"point": "Another point", "answer": "No source.", "sources": []},
                left_open=("A report of something broken",),
            )
        ),
        # The repair's reply, for the answer of the third that has no
        # source: it returns no part, so that answer stays left out.
        answering({"parts": []}),
    ]
    ran = run(post, "--max-usd", "3")
    assert ran.exit_code == 0, ran.output
    assert ran.output == (
        f"{first}: drafted, proposal {proposal_of(first)}\n"
        f"{nobody}: passed over: its sender's address is on no record of someone "
        "who owns a home today\n"
        f"{of_two}: passed over: its sender's homes are of more than one "
        "association\n"
        f"{no_answer}: needs a person (nothing_to_cite): the reply held no answer\n"
        f"{in_part}: drafted, proposal {proposal_of(in_part)}, 1 part left out, 1 "
        "point left open; asked again for 1 answer, 0 then passed the checks\n"
        "5 emails: 2 drafted, 1 need a person (nothing_to_cite 1), 2 passed over "
        "(no_association 1, several_associations 1), 0 left with no draft, 0 with "
        "nothing kept, 0 skipped\n"
    )
    # No line holds a word of an email's subject or text.
    assert "second cat" not in ran.output and "question" not in ran.output
    # The record's line was there before the first request was sent, and
    # names the repair the run was made with.
    (line,) = jsonl(files.owner_reply_runs_record)
    assert line == {
        "kind": "replies",
        "at": line["at"],
        "model": MODEL,
        "prompt_version": CURRENT_OWNER_REPLY_PROMPT.version,
        "repair_version": "r1",
    }
    assert held == [[line], [line], [line], [line]]
    document = files.owner_reply_runs_document.read_text()
    assert document == render_owner_reply_document([line])
    assert "- Runs of `draft_owner_replies` with a model: 1\n" in document
    assert [entry["type"] for entry in jsonl(files.spend_ledger)] == [
        "reserved",
        "settled",
    ] * 4
    assert [status_of(email) for email in (first, nobody, of_two, no_answer)] == [
        "drafted",
        "new",
        "new",
        "needs_person",
    ]

    # Run again: the two emails that were passed over are still new, are
    # passed over again and said so, and no request is made.
    again = run(post, "--max-usd", "3")
    assert again.exit_code == 0, again.output
    assert again.output == (
        f"{nobody}: passed over: its sender's address is on no record of someone "
        "who owns a home today\n"
        f"{of_two}: passed over: its sender's homes are of more than one "
        "association\n"
        "2 emails: 0 drafted, 0 need a person, 2 passed over (no_association 1, "
        "several_associations 1), 0 left with no draft, 0 with nothing kept, 0 "
        "skipped\n"
    )
    assert len(api.requests) == 4
    assert DraftRow.objects.count() == 3


@pytest.mark.django_db
def test_it_does_not_start_without_a_limit_with_too_little_or_with_the_stand_in(
    post: Post, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run has a limit of its own: the command does not start
    with no `--max-usd`, with an amount that is none, or with one under a
    call of the largest size, under `--max-usd` or under what is left of
    nine tenths of the limit for everything; and it refuses the stand-in,
    which knows no email of a company;
    fails_when=a run starts with no `--max-usd`, with a millionth of a
    dollar too little under either limit, or with the stand-in; a run
    with exactly enough is refused; or a refused run sends a request,
    writes a line of the record or of the ledger, stores a draft, or
    keeps the guard's lock;
    no_claim=the prices are the table's.
    """
    # With no email there is nothing to start for, and nothing is locked.
    none = run(post, "--max-usd", "3")
    assert (none.exit_code, none.output) == (0, "no email to draft\n")
    assert not files.spend_ledger.exists()
    email = post.email()
    api.replies = [message(drafted(name_part()), usage=USAGE)]

    def nothing_started(ledger_lines: int) -> bool:
        return (
            api.requests == []
            and not files.owner_reply_runs_record.exists()
            and len(jsonl(files.spend_ledger)) == ledger_lines
            and DraftRow.objects.count() == 0
            and emails_to_draft(post.company_id) == [email]
        )

    # No limit: nothing is looked for and nothing is locked.
    without: tuple[tuple[str, ...], ...] = ((), ("--limit", "1"))
    for arguments in without:
        refused = run(post, *arguments)
        assert (refused.exit_code, refused.output) == (1, NO_LIMIT), arguments
    assert not files.spend_ledger.exists()
    # An amount that is none.
    refused = run(post, "--max-usd", "a lot")
    assert refused.exit_code == 1
    assert refused.output.startswith("--max-usd: "), refused.output
    assert run(post, "--max-usd", "3", "--limit", "0").output == (
        "--limit must be at least 1"
    )
    # The stand-in, with a limit and without one.
    for arguments in (
        ("--model", "stand-in"),
        ("--model", "stand-in", "--max-usd", "3"),
    ):
        refused = run(post, *arguments)
        assert (refused.exit_code, refused.output) == (1, NO_STAND_IN), arguments
    assert not files.spend_ledger.exists()
    assert nothing_started(0)

    # One call of the largest size must fit under the run's own limit.
    assert largest_call_micro(MODEL) == LARGEST
    refused = run(post, "--max-usd", "1.079999")
    assert (refused.exit_code, refused.output) == (1, OVER_THE_RUNS_LIMIT)
    assert nothing_started(0)
    # And under what is left of nine tenths of the limit for everything.
    spent_already(files, RESERVABLE - LARGEST + 1)
    refused = run(post, "--max-usd", "3")
    assert (refused.exit_code, refused.output) == (1, OVER_WHAT_IS_LEFT)
    assert nothing_started(1)
    # A model with no price cannot be called, and nothing is written for
    # it.
    priced = run(post, "--model", "no-such-model", "--max-usd", "3")
    assert (priced.exit_code, priced.output) == (
        1,
        "no-such-model cannot be called: the price table has no row for this model",
    )
    assert nothing_started(1)

    # With exactly enough under both the run starts: the lock a refused
    # run took was given back.
    spent_already(files, RESERVABLE - LARGEST)
    ran = run(post, "--max-usd", "1.080000")
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1
    assert draft_of(email) is not None and DraftRow.objects.count() == 1
    assert [line["kind"] for line in jsonl(files.owner_reply_runs_record)] == [
        "replies"
    ]
    assert [line["type"] for line in jsonl(files.spend_ledger)] == [
        "opening",
        "reserved",
        "settled",
    ]


@pytest.mark.django_db
def test_a_run_that_reaches_its_limit_stops_and_leaves_the_rest_new(
    post: Post, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run that reaches its limit stops and exits 1: the guard
    refuses the attempt that would take the run past `--max-usd`, the
    emails the run reached stay drafted, each with its proposal, and the
    rest stay new for a later run;
    fails_when=the run goes on past its limit, by one attempt or to the
    last email; it stops before its limit is reached; a request is sent
    that was not reserved for; the command exits 0; an email it reached
    loses its draft; or an email it did not reach gains one;
    no_claim=what a call costs is the transport's token counts at the
    table's prices; what an attempt reserves is read from the ledger and
    not worked out here.
    """
    emails = [post.email() for _ in range(14)]
    # A reply of 4,000 tokens: 9.62 cents a call.
    dear = {**USAGE, "output_tokens": 4_000}
    cost = 300 * 4 + 4_000 * 20 + 3_000 * 5
    api.replies = [lambda request: message(drafted(name_part()), usage=dear)]
    limit = LARGEST
    stopped = run(post, "--max-usd", "1.08")
    assert stopped.exit_code == 1, stopped.output
    lines = jsonl(files.spend_ledger)
    reserved = [line for line in lines if line["type"] == "reserved"]
    # Every attempt reserves the same: every email here holds the same
    # words, so every request is the same.
    (amount,) = {line["amount_microusd"] for line in reserved}
    assert 0 < amount < LARGEST
    # As many calls as fit under the run's limit, each settled at its
    # cost, and not one more: the next reservation would pass it.
    reached = len(reserved)
    assert reached == len(api.requests)
    assert (reached - 1) * cost + amount <= limit < reached * cost + amount
    assert 2 <= reached < len(emails) - 1
    assert [line["type"] for line in lines] == ["reserved", "settled"] * reached
    said = stopped.output.splitlines()
    assert said[:reached] == [
        f"{email}: drafted, proposal {proposal_of(email)}" for email in emails[:reached]
    ]
    assert said[reached:] == [
        (
            f"an attempt that can cost {micro_to_dollars(amount)} dollars would take "
            f"this run, at {micro_to_dollars(reached * cost)}, past its limit of "
            "1.080000"
        )
    ]
    # The emails it reached are drafted, and the rest are new.
    states = [status_of(email) for email in emails]
    assert states == ["drafted"] * reached + ["new"] * (len(emails) - reached)
    assert DraftRow.objects.count() == reached
    assert emails_to_draft(post.company_id) == emails[reached:]
    # The line that says money was about to be spent was written once.
    assert [line["kind"] for line in jsonl(files.owner_reply_runs_record)] == [
        "replies"
    ]


@pytest.mark.django_db
def test_a_run_that_stops_exits_1_and_the_limit_counts_what_was_sent(
    post: Post, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the command exits 1, with the reason, when the run stops
    before its end; `--limit` counts the emails that were sent or
    recorded, and one that is passed over uses none of it;
    fails_when=a refused credential ends with exit 0, an email whose call
    stopped the run holds a draft, or `--limit 1` ends at an email that
    was passed over;
    no_claim=the email the run stopped at has no draft, and a later run
    takes it up again.
    """
    nobody = post.email("Nobody <nobody-on-record@owners.example.com>")
    first = post.email()
    second = post.email()
    api.replies = [api_error(401, "authentication_error")]
    stopped = run(post, "--max-usd", "3")
    assert stopped.exit_code == 1
    assert stopped.output == (
        f"{nobody}: passed over: its sender's address is on no record of someone "
        "who owns a home today\n"
        "the API answered 401 (authentication_error)"
    )
    assert DraftRow.objects.count() == 0
    # The line that says money was about to be spent stays.
    assert [line["kind"] for line in jsonl(files.owner_reply_runs_record)] == [
        "replies"
    ]
    # Under `--limit 1` the email that is passed over uses none of it:
    # the first email that can be sent is, and the run ends there.
    api.replies = [message(drafted(name_part()), usage=USAGE)]
    limited = run(post, "--max-usd", "3", "--limit", "1")
    assert limited.exit_code == 0, limited.output
    assert limited.output == (
        f"{nobody}: passed over: its sender's address is on no record of someone "
        "who owns a home today\n"
        f"{first}: drafted, proposal {proposal_of(first)}\n"
        "2 emails: 1 drafted, 0 need a person, 1 passed over (no_association 1), 0 "
        "left with no draft, 0 with nothing kept, 0 skipped\n"
    )
    assert draft_of(second) is None
    assert emails_to_draft(post.company_id) == [nobody, second]

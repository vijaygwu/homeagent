"""The runner's second path: what it writes of a run that asks for an
answer again (docs/specs/m4-2-3-owner-reply-repair.md, "The runner";
criteria 3, 5, 7, 9 and 12).

The fixture's company (`owner_reply_runner_support.py`) gives the ground:
an owner of the home `101` whose request holds the declaration's section
1, the amendment's section 2 and the six figures of the home. Each run
here is made with the repair `r1`, through the runner's one entry point,
with a scripted model or, where the spend guard or the size of a request
is the point, with the real model's class behind a transport of the test.

Every test here is rolled back. The graph's own routes, with no database,
are `test_owner_reply_graph.py`'s; how a run with a repair starts is
`test_owner_reply_repair_start.py`'s.
"""

import json
from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest
from django.conf import settings

from actions.models import Agent, CommandResult, Proposal
from actions.tests.world import World
from agents import model as model_module
from agents import owner_reply as runner
from agents import owner_reply_repair
from agents.files import AgentFiles
from agents.invoice import RunStopped
from agents.management.commands.draft_owner_replies import drafted_line
from agents.model import ModelNoAnswer, ModelRejected, ModelRetryable
from agents.owner_reply import (
    CHANGED,
    GONE,
    PASSED_OVER,
    RECORDED,
    THROWN_AWAY,
    Drafted,
    draft_replies,
)
from agents.owner_reply_model import AnthropicOwnerReplyModel
from agents.owner_reply_repair import REPAIRS, RepairRequest
from agents.spend import SpendError, SpendRefused
from agents.tests.owner_reply_repair_support import came, no_parts
from agents.tests.owner_reply_runner_support import (
    AHEAD_POINT,
    FINALIZE,
    NAME,
    NAME_POINT,
    PAID_AHEAD,
    PETS,
    PETS_POINT,
    REPAIR_TOKENS,
    TOKENS,
    Post,
    ScriptedOwnerReplyModel,
    ahead_part,
    draft_of,
    drafted,
    name_part,
    never_called,
    no_pause,
    nothing_of,
    pets_part,
    proposals_of,
    status_of,
    the_draft,
    the_proposal,
)
from agents.tests.owner_reply_support import figure, part, quoted, section
from agents.tests.support import USAGE, CannedTransport, held, jsonl, manage, message
from audit.models import AuditEntry
from conftest import executed
from correspondence.models import OwnerReplyDraft as DraftRow
from correspondence.tests.commands_support import DECLARATION
from correspondence.tests.drafts_support import letter_digest, reply_agent

Json = dict[str, Any]

R1 = REPAIRS["r1"]
MODEL = "claude-opus-5-5"

# Three parts of a reply to the fixture's owner that the checks leave out,
# each of which one change would mend: the declaration's sentence with its
# closing mark gone; the amendment's sentence with no marks; and the
# figure with a digit before it.
LEFT_NAME = part(f'"{NAME}', section("D1", "1"), point=NAME_POINT)
LEFT_PETS = part(PETS, section("D2", "2"), point=PETS_POINT)
LEFT_AHEAD = part(f"1. {PAID_AHEAD}.", figure("paid_ahead"), point=AHEAD_POINT)
RULES_OF = {
    NAME_POINT: "unpaired_quotation",
    PETS_POINT: "unquoted_section",
    AHEAD_POINT: "stray_digit",
}
# A part a repair returns that breaks a rule, with a made-up word no
# document, no email and no fixed text holds.
WOMBATISH = part("A wombatish answer with no source.", point="Wombatish")


@pytest.fixture
def post(world: World) -> Post:
    """The fixture's company with the loop on."""
    return Post(world, repair=R1)


def listed(*points: str, places: tuple[int, ...]) -> list[Json]:
    """The parts a row lists as left out, by their points, at places."""
    return [
        {"part": place, "rule": RULES_OF[point], "point": point}
        for place, point in zip(places, points, strict=True)
    ]


def repairs_of(email_id: UUID) -> tuple[int, int, str | None]:
    row = draft_of(email_id)
    assert row is not None
    return (row.repair_calls, row.repaired, row.repair_version)


def tokens_of(email_id: UUID) -> tuple[int, int, int, int]:
    row = draft_of(email_id)
    assert row is not None
    return (
        row.input_tokens,
        row.output_tokens,
        row.cache_read_tokens,
        row.cache_write_tokens,
    )


def everything_stored(company_id: UUID) -> str:
    """Every stored result of the company's commands, the payload and the
    error of each of its audit entries, its proposals' payloads and its
    drafts' rows, as one text."""
    kept: list[Any] = []
    for stored in CommandResult.objects.all():
        kept.append([stored.idempotency_key, stored.result])
    for entry in AuditEntry.objects.filter(company_id=company_id):
        kept.append([entry.command_name, entry.payload, entry.error_detail])
    for proposal in Proposal.objects.all():
        kept.append(proposal.payload)
    for row in DraftRow.objects.all():
        kept.append([row.reason, row.unusable, row.left_open, row.repair_version])
    return json.dumps(kept, default=str)


# --- A mended part (criterion 3) -------------------------------------------------------


@pytest.mark.django_db
def test_a_mended_part_is_proposed_at_the_place_of_the_part_it_mends(
    post: Post,
) -> None:
    """protects=an answer that was asked for again and passed the checks
    reaches a person as every answer does: in the proposal of
    `finalize_owner_reply`, at the place of the answer it mends, with
    nothing listed as left out (criterion 3; owner reply rules 17 and 23
    as the merge words them);
    fails_when=with one part left out and mended, the run does not make
    two calls; the repair is asked for another part or under another
    rule; the proposal's payload does not hold the mended part at the
    second place, between the parts before and after it; the row lists a
    part as left out; the row does not hold one call asked again, one
    that passed and the repair's version; the email is not `drafted`; or
    the reply kept for the caller is not the first reply;
    no_claim=the model is scripted. Which answer of the proposal was a
    second attempt is not stored: the row holds the two counts alone.
    """
    email_id = post.email()
    model = ScriptedOwnerReplyModel(
        drafted(name_part(), LEFT_PETS, ahead_part()), repairs=[pets_part()]
    )
    (done,) = post.run(model, email_id)

    assert (len(model.requests), model.places) == (1, [2])
    (asked,) = model.asked_again
    assert (asked.rule, asked.part, asked.repair) == ("unquoted_section", LEFT_PETS, R1)
    assert asked.request is model.requests[0]

    assert (done.state, done.outcome, done.disposition) == (
        RECORDED,
        "proposed",
        "drafted",
    )
    assert (done.unusable, done.repair_calls, done.repaired, done.stopped) == (
        (),
        1,
        1,
        None,
    )
    payload = the_proposal(done).payload
    assert [one["point"] for one in payload["parts"]] == [
        NAME_POINT,
        PETS_POINT,
        AHEAD_POINT,
    ]
    assert payload["parts"][1]["answer"] == quoted(PETS)
    assert [source["section"] for source in payload["parts"][1]["sources"]] == ["2"]
    row = the_draft(done)
    assert row.unusable == []
    assert repairs_of(email_id) == (1, 1, "r1")
    assert status_of(email_id) == "drafted"
    # The reply the caller is handed is the first, as the model returned
    # it: its second part is the one that was left out.
    assert done.reply is not None and done.reply.draft is not None
    assert done.reply.draft.parts[1] is LEFT_PETS


@pytest.mark.django_db
def test_a_reply_with_nothing_usable_is_drafted_once_an_answer_is_mended(
    post: Post,
) -> None:
    """protects=an email whose first reply held nothing usable is
    proposed where a repair mends one of its answers, and goes to a
    person, as today, where none does (criterion 3);
    fails_when=a reply whose two parts each broke a rule, the first of
    which is mended, is not recorded as `drafted` with a proposal of that
    one part and the second listed; or the same reply with no repair
    mended is not `nothing_usable`, with no proposal, both parts listed,
    two calls asked again and none passed;
    no_claim=the model is scripted.
    """
    mended, failed = post.email(), post.email()
    model = ScriptedOwnerReplyModel(
        drafted(LEFT_NAME, LEFT_AHEAD),
        repairs=[name_part(), came(), came(), came()],
    )
    first, second = post.run(model, mended, failed)

    assert (first.outcome, first.disposition) == ("proposed", "drafted")
    assert [one["point"] for one in the_proposal(first).payload["parts"]] == [
        NAME_POINT
    ]
    assert the_draft(first).unusable == listed(AHEAD_POINT, places=(2,))
    assert repairs_of(mended) == (2, 1, "r1")

    assert (second.outcome, second.disposition) == ("needs_person", "nothing_usable")
    assert second.proposal_id is None and proposals_of(failed) == []
    assert the_draft(second).unusable == listed(NAME_POINT, AHEAD_POINT, places=(1, 2))
    assert repairs_of(failed) == (2, 0, "r1")
    assert status_of(failed) == "needs_person"


# --- The row and the line (criterion 12) ----------------------------------------------


@pytest.mark.django_db
def test_the_row_holds_the_two_counts_the_version_and_the_tokens_of_every_call(
    post: Post,
) -> None:
    """protects=a draft's row holds how many answers were asked for
    again and how many then passed, and its tokens are the sums over its
    calls; and the line the command prints for the email says the two
    counts (criterion 12; owner reply rule 23 as the merge words it);
    fails_when=after a run with one mended and one failed repair the row
    does not hold `repair_calls` 2, `repaired` 1 and `repair_version`
    `r1`, a count of tokens is not the sum over the draft's call and the
    two repair calls, the failed repair's part is not still listed with
    the rule it broke in the first reply, the line does not say "asked
    again for 2 answers, 1 then passed the checks", or the line of a
    draft no answer of which was asked again says anything of it;
    no_claim=the model is scripted, and states the tokens the support
    writes out for a draft's call and for a repair's.
    """
    email_id, plain = post.email(), post.email()
    model = ScriptedOwnerReplyModel(
        drafted(LEFT_NAME, pets_part(), LEFT_AHEAD),
        drafted(name_part()),
        repairs=[name_part(), WOMBATISH],
    )
    done, other = post.run(model, email_id, plain)

    assert model.places == [1, 3]
    assert repairs_of(email_id) == (2, 1, "r1")
    assert tokens_of(email_id) == tuple(
        draft + 2 * repair for draft, repair in zip(TOKENS, REPAIR_TOKENS, strict=True)
    )
    assert tokens_of(email_id) == (37, 11, 7, 11)
    assert the_draft(done).unusable == listed(AHEAD_POINT, places=(3,))
    assert (done.repair_calls, done.repaired) == (2, 1)
    assert drafted_line(done) == (
        f"{email_id}: drafted, proposal {done.proposal_id}, 1 part left out; "
        "asked again for 2 answers, 1 then passed the checks"
    )

    # A draft no answer of which was asked again: the row and the line
    # are what they were before there was a repair.
    assert repairs_of(plain) == (0, 0, None)
    assert tokens_of(plain) == TOKENS
    assert drafted_line(other) == f"{plain}: drafted, proposal {other.proposal_id}"

    # Nothing of the failed repair is stored: its part's made-up word is
    # in no payload, no result, no entry and no row.
    assert "wombatish" not in everything_stored(post.company_id).lower()
    assert NAME_POINT in everything_stored(post.company_id)


@pytest.mark.django_db
def test_a_draft_that_is_blocked_after_a_repair_holds_its_counts(post: Post) -> None:
    """protects=a draft whose proposal was not taken goes to a person
    with what the run asked again, as the table allows for `blocked`
    (criteria 11 and 12);
    fails_when=a run whose repair mended an answer and whose proposal is
    then refused, the agent having been made inactive while the model was
    called, stops, leaves a proposal, or does not record the email as
    `blocked` with one call asked again and one that passed;
    no_claim=the model is scripted; a letter made too long by a mended
    answer ends `blocked` the same way, and is the spec's known limit.
    """
    email_id = post.email()
    reply_agent(post.company_id)

    def deactivates(request: RepairRequest) -> Any:
        Agent.objects.filter(name=runner.AGENT_NAME).update(is_active=False)
        return name_part()

    model = ScriptedOwnerReplyModel(
        drafted(LEFT_NAME, pets_part()), repairs=[deactivates]
    )
    (done,) = post.run(model, email_id)
    assert (done.state, done.outcome, done.disposition, done.reason) == (
        RECORDED,
        "needs_person",
        "blocked",
        "the proposal was not taken: forbidden",
    )
    assert proposals_of(email_id) == []
    assert repairs_of(email_id) == (1, 1, "r1")
    assert (done.repair_calls, done.repaired) == (1, 1)


# --- What fails (criterion 5) ---------------------------------------------------------


@pytest.mark.django_db
def test_a_repair_call_that_keeps_failing_is_counted_and_the_email_is_recorded(
    post: Post,
) -> None:
    """protects=a repair's call that fails after its last attempt is a
    repair that failed and no more: its part stays listed, the request
    that was sent is counted, and the email is recorded with the draft
    the one-call agent would have proposed (criterion 5);
    fails_when=a repair call that fails with `ModelRetryable` three times
    stops the run, leaves the email with no draft, is tried more or less
    than three times, is not counted in `repair_calls`, or adds tokens to
    the row; or its part is not listed with the rule it broke;
    no_claim=the model is scripted.
    """
    email_id = post.email()
    failing = ModelRetryable("overloaded")
    model = ScriptedOwnerReplyModel(
        drafted(name_part(), LEFT_PETS), repairs=[failing, failing, failing]
    )
    waits: list[float] = []
    (done,) = post.run(model, email_id, pause=waits.append)
    assert model.places == [2, 2, 2] and waits == [5.0, 30.0]
    assert (done.state, done.outcome, done.stopped) == (RECORDED, "proposed", None)
    assert the_draft(done).unusable == listed(PETS_POINT, places=(2,))
    assert repairs_of(email_id) == (1, 0, "r1")
    assert tokens_of(email_id) == TOKENS


@pytest.mark.django_db
@pytest.mark.parametrize(
    "error",
    [
        ModelNoAnswer("no answer came"),
        ModelRejected("the request was refused", 400),
        SpendError("the limit is reached"),
    ],
    ids=["no-answer", "rejected", "the-guard"],
)
def test_a_repair_call_that_stops_the_run_leaves_the_email_recorded_first(
    post: Post, error: ModelNoAnswer | ModelRejected | SpendError
) -> None:
    """protects=where a repair's call stops the run, the email in hand
    is recorded first, with the draft as it stood, so that an email the
    one-call agent would have recorded is recorded with the loop on as
    well; the run then stops as it would have (criterion 5; owner reply
    rule 18 as the merge words it);
    fails_when=`ModelNoAnswer`, `ModelRejected` or the guard's refusal in
    the second repair of the second of three emails does not end so: the
    email in hand is recorded, with the first reply's usable part and the
    first repair's mended part proposed, the left-out parts listed, the
    earlier repair of the same email kept, and the repair that stopped
    counted nowhere; `on_drafted` was called for it, with the error held;
    the run then raises that error; the first email is as it was
    recorded; the third was not reached; and a second run passes the
    email over as `gone`;
    no_claim=the model is scripted, and the guard's refusal is an error
    the script raises: the next test makes the guard itself refuse.
    """
    first, second, third = post.email(), post.email(), post.email()
    model = ScriptedOwnerReplyModel(
        drafted(name_part()),
        drafted(pets_part(), LEFT_NAME, LEFT_AHEAD, LEFT_PETS),
        repairs=[name_part(), error],
    )
    seen: list[Drafted] = []
    with pytest.raises((RunStopped, SpendError)) as raised:
        post.run(model, first, second, third, on_drafted=seen.append)
    if isinstance(error, SpendError):
        assert raised.value is error
    else:
        assert isinstance(raised.value, RunStopped)
        assert raised.value.reason == error.reason

    # Two emails were reached, and `on_drafted` was called for both.
    assert [one.email_id for one in seen] == [first, second]
    assert len(model.requests) == 2 and model.places == [2, 3]
    before, in_hand = seen
    assert (before.state, before.outcome, before.stopped) == (
        RECORDED,
        "proposed",
        None,
    )
    assert repairs_of(first) == (0, 0, None)

    # The email in hand: recorded, with the usable part and the mended
    # one proposed, the two other parts listed, the earlier repair kept
    # and the one that stopped counted nowhere.
    assert in_hand.stopped is raised.value
    assert (in_hand.state, in_hand.outcome, in_hand.disposition) == (
        RECORDED,
        "proposed",
        "drafted",
    )
    assert [one["point"] for one in the_proposal(in_hand).payload["parts"]] == [
        PETS_POINT,
        NAME_POINT,
    ]
    assert the_draft(in_hand).unusable == listed(AHEAD_POINT, PETS_POINT, places=(3, 4))
    assert repairs_of(second) == (1, 1, "r1")
    assert tokens_of(second) == tuple(
        draft + repair for draft, repair in zip(TOKENS, REPAIR_TOKENS, strict=True)
    )
    assert status_of(second) == "drafted"

    # No later email was reached, and a second run passes the email over.
    assert nothing_of(third)
    again = never_called()
    (later,) = post.run(again, second)
    assert (later.state, later.why) == (PASSED_OVER, GONE)
    assert again.requests == [] and again.asked_again == []


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_the_guard_refuses_a_repairs_reservation_and_the_email_is_recorded(
    world: World, files: AgentFiles
) -> None:
    """protects=no model call is made outside the spend guard: a
    repair's call is reserved by the guard as it is made, and where the
    guard refuses the reservation the email is recorded without that
    repair and the run stops (criterion 5; what must hold whatever else);
    fails_when=with the real model's class behind a transport, under a
    run's limit that the draft's call fits and a repair's call after it
    does not, the repair's request is sent all the same; the run does not
    stop with the guard's own refusal; the email is not recorded with the
    first reply's usable part proposed and its left-out part listed; the
    row counts a repair; or the ledger holds a reservation for the
    repair;
    no_claim=the transport stands in the provider's place. The run's
    limit is set to the draft call's own reservation, read from a first
    run of the same request: a repair's request is larger by its section,
    the left-out answer and the rule's sentence, so it cannot fit beside
    what the draft's call cost.
    """
    reply = {
        "parts": [name_part().model_dump(), LEFT_PETS.model_dump()],
        "left_open": [],
    }
    assert settings.OWNER_REPLY_AGENT_MODEL == MODEL

    # What the draft's call reserves, from a run with the loop off.
    off = Post(world)
    probe = CannedTransport(message(reply, usage=USAGE))
    free = held(files)
    off.run(AnthropicOwnerReplyModel(MODEL, free, probe), off.email())
    (reservation,) = [
        line["amount_microusd"]
        for line in jsonl(files.spend_ledger)
        if line["type"] == "reserved"
    ]
    assert reservation == len(probe.bodies[0]) * 5 + 4_000 * 20
    free.unlock()

    on = Post(world, repair=R1)
    email_id = on.email()
    transport = CannedTransport(message(reply, usage=USAGE))
    limited = held(files, run_max_micro=reservation)
    model = AnthropicOwnerReplyModel(MODEL, limited, transport)
    seen: list[Drafted] = []
    with pytest.raises(SpendRefused, match="past its limit"):
        on.run(model, email_id, on_drafted=seen.append)

    # One request was sent, the draft's: the repair's was refused before
    # anything was sent, and the ledger holds no reservation for it.
    assert len(transport.requests) == 1
    reserved = [
        line for line in jsonl(files.spend_ledger) if line["type"] == "reserved"
    ]
    assert len(reserved) == 2 and "repair" not in reserved[-1]["for"]
    (done,) = seen
    assert isinstance(done.stopped, SpendRefused)
    assert (done.state, done.outcome) == (RECORDED, "proposed")
    assert [one["point"] for one in the_proposal(done).payload["parts"]] == [NAME_POINT]
    assert the_draft(done).unusable == listed(PETS_POINT, places=(2,))
    assert repairs_of(email_id) == (0, 0, None)
    assert tokens_of(email_id) == (
        USAGE["input_tokens"],
        USAGE["output_tokens"],
        USAGE["cache_read_input_tokens"],
        USAGE["cache_creation_input_tokens"],
    )


@pytest.mark.django_db
def test_a_repair_that_stops_is_raised_also_where_the_reply_was_thrown_away(
    post: Post,
) -> None:
    """protects=the error a repair's call stopped the run with is held
    and raised whatever the writing came to: also where the second look
    threw the reply away, with nothing written (criterion 5);
    fails_when=where a payment is recorded during a repair whose call
    then stops the run, a draft or a proposal is written for the email,
    the error is not raised, or `on_drafted` is not called for the email
    with its reply thrown away and the error held;
    no_claim=the payment is recorded from inside the scripted model's
    repair, in the test's one session.
    """
    email_id = post.email()
    reply_agent(post.company_id)

    def pays_and_stops(request: RepairRequest) -> Any:
        post.pay(2_500)
        raise ModelNoAnswer("no answer came")

    model = ScriptedOwnerReplyModel(
        drafted(name_part(), LEFT_PETS), repairs=[pays_and_stops]
    )
    seen: list[Drafted] = []
    with pytest.raises(RunStopped, match="no answer came") as raised:
        post.run(model, email_id, on_drafted=seen.append)
    (done,) = seen
    assert (done.state, done.why) == (THROWN_AWAY, CHANGED)
    assert done.stopped is raised.value
    assert (done.draft_id, done.proposal_id) == (None, None)
    assert nothing_of(email_id)
    assert status_of(email_id) == "new"


# --- The second look, with the loop on (criterion 9) -----------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("what", ["finalized", "amended", "paid"])
def test_what_moves_while_a_repair_call_is_made_leaves_nothing_written(
    post: Post, what: str
) -> None:
    """protects=the second look is as it was: it holds the documents'
    block and the figures against the email's request, which every call
    of the email was built from, so what is recorded during a repair's
    call is seen as what is recorded during the draft's call is
    (criterion 9; owner reply rule 13);
    fails_when=an email finalized, an amendment recorded or a payment
    recorded while a repair call is made leaves a draft or a proposal of
    the agent, stops the run, or is not named as the reason the reply was
    thrown away; or the mended answer of such a run is stored anywhere;
    no_claim=each is done from inside the scripted model's repair, in the
    test's one session; a person who acts between the second look and the
    commit is the earlier spec's known limit.
    """
    email_id = post.email()
    reply_agent(post.company_id)

    def finalizes() -> None:
        body: Json = {
            "association_id": str(post.association_id),
            "unit_id": None,
            "parts": [{"point": None, "answer": "Thank you.", "sources": []}],
        }
        executed(
            FINALIZE,
            {
                "email_id": str(email_id),
                **body,
                "letter_sha256": letter_digest(email_id, body),
            },
            post.manager,
        )

    def amends() -> None:
        post.record(
            f"Second Amendment to {DECLARATION}",
            [("1", "Name", "The community is known as Alder Court.")],
            kind="amendment",
            amends_document_id=str(post.company.document_id),
        )

    meanwhile: Callable[[], None]
    meanwhile, why = {
        "finalized": (finalizes, GONE),
        "amended": (amends, CHANGED),
        "paid": (lambda: post.pay(2_500), CHANGED),
    }[what]

    def moves(request: RepairRequest) -> Any:
        meanwhile()
        return pets_part()

    model = ScriptedOwnerReplyModel(
        drafted(name_part(), LEFT_PETS, ahead_part()), repairs=[moves]
    )
    drafts = DraftRow.objects.count()
    (done,) = post.run(model, email_id)
    assert (done.state, done.why, done.stopped) == (THROWN_AWAY, why, None)
    assert (done.draft_id, done.proposal_id) == (None, None)
    assert model.places == [2]
    assert DraftRow.objects.count() == drafts
    assert draft_of(email_id) is None
    assert proposals_of(email_id) == []
    # The mended answer of the run is stored nowhere: the amendment's own
    # sentence is in the documents, and no proposal and no row holds it.
    assert not any(
        PETS in json.dumps(proposal.payload) for proposal in Proposal.objects.all()
    )


# --- A request that is too large (criterion 7) -----------------------------------------


@pytest.mark.django_db
@pytest.mark.usefixtures("marker_key")
def test_repairs_whose_requests_are_too_large_make_no_call_and_are_not_counted(
    world: World, files: AgentFiles
) -> None:
    """protects=a repair whose request the model's class does not send,
    as too large, was entered: it counts toward the three, makes no call
    and reserves nothing, and the row counts no request that was not sent
    (criterion 7; the spec's known limits);
    fails_when=with the real model's class behind a transport, a reply of
    twelve left-out parts each of whose repair requests is over the limit
    of bytes sends a second request, reserves for one, raises, records
    `repair_calls` other than 0 or names the repair's version, or does
    not record the email as needing a person with the twelve listed;
    no_claim=the transport stands in the provider's place; the twelve
    answers are each longer than a request may be, which no reply of a
    model that kept its limit of tokens could hold.
    """
    long = "x" * 200_001
    reply = {
        "parts": [
            {"point": "Too long", "answer": long, "sources": []} for _ in range(12)
        ],
        "left_open": [],
    }
    post = Post(world, repair=R1)
    email_id = post.email()
    transport = CannedTransport(message(reply, usage=USAGE))
    model = AnthropicOwnerReplyModel(MODEL, held(files), transport)
    (done,) = post.run(model, email_id)

    assert len(transport.requests) == 1
    assert (
        len([line for line in jsonl(files.spend_ledger) if line["type"] == "reserved"])
        == 1
    )
    assert (done.state, done.outcome, done.disposition) == (
        RECORDED,
        "needs_person",
        "nothing_usable",
    )
    assert (done.repair_calls, done.repaired, done.stopped) == (0, 0, None)
    assert len(the_draft(done).unusable) == 12
    assert {entry["rule"] for entry in the_draft(done).unusable} == {"unusable_text"}
    assert repairs_of(email_id) == (0, 0, None)


# --- Through the command, with the switch on ------------------------------------------


@pytest.mark.django_db
def test_the_command_with_the_loop_on_sends_a_repair_and_says_the_counts(
    world: World,
    files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=with the switch on, the command that a person and the
    worker run drafts through the graph: a reply that leaves a part out
    is followed by a second request, the repair's, behind the same guard,
    and the email's line says the two counts (criterion 12);
    fails_when=`draft_owner_replies` with the switch naming `r1`, on an
    email whose first reply leaves one part out, does not send two
    requests, the second with three system blocks and the left-out answer
    between its tags; does not reserve the second under the email's
    purpose with the place added; does not record the mended part in the
    proposal; or its line does not say "asked again for 1 answer, 1 then
    passed the checks";
    no_claim=the switch is set for the test's length: in this build it
    is None, and the test of the gate holds it to the record. The
    transport stands in the provider's place.
    """
    post = Post(world)
    email_id = post.email()
    transport = CannedTransport(
        message(
            {
                "parts": [name_part().model_dump(), LEFT_PETS.model_dump()],
                "left_open": [],
            },
            usage=USAGE,
        ),
        message({"parts": [pets_part().model_dump()]}, usage=USAGE),
    )
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(runner, "wait_between_attempts", lambda seconds: None)
    monkeypatch.setattr(owner_reply_repair, "CURRENT_REPAIR", R1)

    ran = manage(
        "draft_owner_replies", "--company", str(post.company_id), "--max-usd", "3"
    )
    assert ran.exit_code == 0, ran.output
    (proposal,) = proposals_of(email_id)
    assert ran.output == (
        f"{email_id}: drafted, proposal {proposal.id}; asked again for 1 answer, "
        "1 then passed the checks\n"
        "1 email: 1 drafted, 0 need a person, 0 passed over, 0 left with no "
        "draft, 0 with nothing kept, 0 skipped\n"
    )
    assert len(transport.requests) == 2
    second = transport.sent(1)
    assert len(second["system"]) == 3
    assert second["system"][:2] == transport.sent(0)["system"]
    content = second["messages"][0]["content"]
    assert content.startswith(transport.sent(0)["messages"][0]["content"])
    assert "<left_out_answer>\n" in content and "<rule_broken>\n" in content
    assert R1.sentence_of("unquoted_section") in content
    assert [one["point"] for one in proposal.payload["parts"]] == [
        NAME_POINT,
        PETS_POINT,
    ]
    assert repairs_of(email_id) == (1, 1, "r1")
    reserved = [
        line["for"] for line in jsonl(files.spend_ledger) if line["type"] == "reserved"
    ]
    assert reserved == [
        {"email": str(email_id)},
        {"email": str(email_id), "repair": "2"},
    ]
    # A direct call that names no repair takes the switch as well.
    other = post.email()
    model = ScriptedOwnerReplyModel(
        drafted(name_part(), LEFT_PETS), repairs=[no_parts("refused")]
    )
    (done,) = draft_replies(post.company_id, [other], model, pause=no_pause)
    assert model.places == [2] and repairs_of(other) == (1, 0, "r1")
    assert done.repair_calls == 1

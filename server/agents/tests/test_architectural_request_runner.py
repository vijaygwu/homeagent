"""The architectural request agent's runner
(docs/specs/m4-8-architectural-request-agent.md, "The runner"): which
requests it takes, what it records with no call, what it proposes, what its
second look throws away, and what a call that brings no reply comes to
(criteria 2, 3, 6 and 21).

The reader is a script of the test's. Every test is rolled back; two calls
at one moment are architectural/tests/test_reading_commit.py's.
"""

import dataclasses
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.execute import CommandOutcome
from actions.models import Agent, AutonomySetting, CommandResult, Proposal
from actions.tests.world import World, table_rows
from agents import architectural_request as runner
from agents.architectural_request import (
    AGENT_NAME,
    REQUEST_OPEN,
    ReaderReply,
    RequestDone,
    requests_to_read,
)
from agents.invoice import RunStopped
from agents.model import ModelNoAnswer, ModelRejected, ModelRetryable
from architectural import reading_log
from architectural.models import ArchitecturalDecideBy, ArchitecturalReading
from architectural.tests.reading_support import (
    DAYS,
    SECTIONS_SENT,
    TOKENS,
    ScriptedReader,
    day_after,
    found,
    never_called,
    record_rules,
    run,
    set_level,
    source,
    the_reading,
)
from architectural.tests.support import (
    DAY,
    Asker,
    day,
    decided,
    new_asker,
    record_day,
    stored,
)
from documents.tests.support import record, section
from ledger.tests.books import new_association
from portal.tests.support import read_today

pytestmark = pytest.mark.django_db


@pytest.fixture
def asker(world: World) -> Asker:
    return new_asker(world)


def _became(request_id: UUID) -> tuple[str, str]:
    reading = the_reading(request_id)
    return reading.outcome, reading.disposition


def _proposals(request_id: UUID) -> list[Proposal]:
    return list(
        Proposal.objects.filter(command_name=DAY, payload__request_id=str(request_id))
    )


def _nothing_of(request_id: UUID) -> bool:
    """Whether a run left no reading, no proposal and no stored key."""
    keys = [f"architectural-{part}:{request_id}" for part in ("day", "reading")]
    return (
        not ArchitecturalReading.objects.filter(request_id=request_id).exists()
        and not _proposals(request_id)
        and not CommandResult.objects.filter(idempotency_key__in=keys).exists()
    )


# --- What it takes -------------------------------------------------------------------


def test_it_takes_what_waits_unread_and_is_not_old(world: World, asker: Asker) -> None:
    """protects="The runner", step 1: the requests that wait with no reading
    and were sent in the last thirty days, oldest first;
    fails_when=a decided, a read or an older one is taken, one of the
    thirtieth day is not, or the order is another;
    no_claim=a company's fence is the shared tests'.
    """
    today = read_today()
    first = stored(world, asker, sent_on=today.plus(-30)).id
    old = stored(world, asker, sent_on=today.plus(-31)).id
    finished, read, last = (stored(world, asker).id for _ in range(3))
    decided(world, finished)
    set_level(world, "off")
    run(world, never_called(), read)
    assert requests_to_read(world.company.id) == [first, last]
    # Named by hand, neither is taken either.
    before = table_rows()
    done = run(world, never_called(), old, finished, read)
    assert [(one.state, one.why) for one in done] == [("passed_over", "gone")] * 3
    assert table_rows() == before


# --- What it proposes ----------------------------------------------------------------


def test_a_day_waits_as_the_agents_proposal(world: World, asker: Asker) -> None:
    """protects="The runner", steps 4 and 5, and criterion 3: the day is
    counted from the day before the request was sent and waits as the
    agent's proposal, and the reading names it, what was found and what the
    call cost;
    fails_when=a value differs, a day is recorded, or the agent is made
    twice;
    no_claim=what the checks leave out is their own file's.
    """
    rules = record_rules(world)
    first = stored(world, asker, sent_on=read_today().plus(-3))
    second = stored(world, asker)
    reader = ScriptedReader(found())
    done = run(world, reader, first.id, second.id)
    (proposal,) = _proposals(first.id)
    due = day_after(first.sent_on)
    assert proposal.status == "pending"
    assert proposal.payload == {
        "request_id": str(first.id),
        "day": due,
        "none_recorded": True,
    }
    assert proposal.association_id == world.association_id
    agent = Agent.objects.get(name=AGENT_NAME)
    reading = the_reading(first.id)
    assert proposal.proposed_by_agent_id == reading.agent_id == agent.id
    assert (reading.proposal_id, str(reading.day)) == (proposal.id, due)
    assert (reading.limit_source, reading.limit_days) == (source(rules, "7.1"), DAYS)
    assert (reading.given_read, reading.missing) == (True, ["materials"])
    assert (reading.dropped, reading.sections_sent) == ([], SECTIONS_SENT)
    assert (reading.model, reading.prompt_version) == ("scripted", "stand-in")
    assert (
        reading.input_tokens,
        reading.output_tokens,
        reading.cache_read_tokens,
        reading.cache_write_tokens,
    ) == TOKENS
    assert [(one.request_id, one.state, one.called) for one in done] == [
        (first.id, "recorded", True),
        (second.id, "recorded", True),
    ]
    assert not ArchitecturalDecideBy.objects.exists()
    # What was sent: the kind, the text, and the rules in force.
    sent = reader.requests[0]
    assert (sent.request.kind, sent.request.text) == (first.kind, first.text)
    assert sent.sections_sent == SECTIONS_SENT
    assert requests_to_read(world.company.id) == []


def test_a_part_that_was_dropped_leaves_its_name_and_its_rule(
    world: World, asker: Asker
) -> None:
    """protects=criterion 6 and "The table": of a part that broke a rule its
    name and the rule are kept, the others stand, and with a dropped `given`
    nothing is called missing;
    fails_when=a word of the reply's own is stored, or a part that stood is
    lost;
    no_claim=the rules are the checks' own tests.
    """
    record_rules(world)
    request_id = stored(world, asker).id
    words = "Never a word of theirs"
    reply = found(
        silence={"quotation": f"{words}."},
        given=[{"thing": "colors", "state": "named", "words": words}],
    )
    run(world, ScriptedReader(reply), request_id)
    reading = the_reading(request_id)
    assert _became(request_id) == ("read", "usable")
    assert reading.dropped == [
        {"part": "silence", "rule": "false_quotation"},
        {"part": "given", "rule": "words_not_given"},
    ]
    assert (reading.silence_source, reading.silence_means) == (None, None)
    assert (reading.given_read, reading.missing) == (False, [])
    assert len(_proposals(request_id)) == 1
    assert words not in str(table_rows())


@pytest.mark.parametrize(
    ("limit", "no_day"),
    [(None, "no_limit"), ({"days": None}, "no_plain_days")],
)
def test_with_no_number_of_days_nothing_is_proposed(
    world: World, asker: Asker, limit: Any, no_day: str
) -> None:
    """protects="The runner", step 4: a request with no day worked out is
    read all the same, with why;
    fails_when=a day is proposed, or the reading does not say why none is;
    no_claim=each rule of a limit is the checks' own test.
    """
    record_rules(world)
    request_id = stored(world, asker).id
    run(world, ScriptedReader(found(limit=limit)), request_id)
    reading = the_reading(request_id)
    assert (reading.outcome, reading.day, reading.no_day) == ("read", None, no_day)
    assert _proposals(request_id) == []


@pytest.mark.parametrize("when", ["before", "during"])
def test_a_persons_day_leaves_nothing_to_propose(
    world: World, asker: Asker, when: str
) -> None:
    """protects="The runner", step 4: where a person recorded a day, before
    the call or during it, the reading keeps the day it worked out and none
    is proposed;
    fails_when=a proposal is made, or the reply is thrown away;
    no_claim=one recorded after the writing is `day_recorded_meanwhile`.
    """
    record_rules(world)
    request = stored(world, asker)

    def records() -> None:
        assert record_day(world, request.id, day(9)).outcome == "executed"

    if when == "before":
        records()
    during = records if when == "during" else None
    run(world, ScriptedReader(found(), during=during), request.id)
    reading = the_reading(request.id)
    assert (str(reading.day), reading.proposal_id) == (day_after(request.sent_on), None)
    assert _proposals(request.id) == []


@pytest.mark.parametrize(
    ("reply", "disposition", "sections"),
    [
        (ReaderReply(None, "refused"), "refused", SECTIONS_SENT),
        (ReaderReply(None, "truncated"), "truncated", SECTIONS_SENT),
        (ReaderReply(None, "unparsed"), "unparsed", SECTIONS_SENT),
        # The client's own refusal: nothing was sent.
        (ReaderReply(None, "too_large"), "too_large", 0),
        (
            found(given=[{"thing": "colors", "state": "named", "words": "x"}] * 7),
            "invalid_answer",
            SECTIONS_SENT,
        ),
    ],
)
def test_a_reply_that_is_none_goes_to_a_person(
    world: World, asker: Asker, reply: Any, disposition: str, sections: int
) -> None:
    """protects="What code checks": a reply that holds no reading is
    recorded under its own name, and the request is not asked about again;
    fails_when=something found is stored, or the request is still to take;
    no_claim=how a client tells them apart is build 2's.
    """
    record_rules(world)
    request_id = stored(world, asker).id
    run(world, ScriptedReader(reply), request_id)
    assert _became(request_id) == ("needs_person", disposition)
    assert the_reading(request_id).sections_sent == sections
    assert _proposals(request_id) == requests_to_read(world.company.id) == []


# --- What needs no call --------------------------------------------------------------


def _level_off(world: World, asker: Asker) -> UUID:
    set_level(world, "off")
    return stored(world, asker).id


def _nothing_to_send(world: World, asker: Asker) -> UUID:
    association_id = new_association(world.admin)
    other = new_asker(world, association_id)
    return stored(world, other, association_id=association_id).id


def _tag_in_the_request(world: World, asker: Asker) -> UUID:
    return stored(world, asker, text=f"A fence. {REQUEST_OPEN}").id


def _tag_in_a_document(world: World, asker: Asker) -> UUID:
    record(world.admin, world.association_id, sections=[section("1", REQUEST_OPEN)])
    return stored(world, asker).id


def _too_large(world: World, asker: Asker) -> UUID:
    for _ in range(11):
        long = section("1", "Long Rules", "A long rule. " * 1_500)
        record(world.admin, world.association_id, sections=[long])
    return stored(world, asker).id


@pytest.mark.parametrize(
    ("made", "disposition"),
    [
        (_level_off, "level_off"),
        (_nothing_to_send, "nothing_to_send"),
        (_tag_in_the_request, "tag_in_text"),
        (_tag_in_a_document, "tag_in_text"),
        (_too_large, "too_large"),
    ],
)
def test_a_request_that_needs_no_call_is_recorded_with_none(
    world: World,
    asker: Asker,
    made: Callable[[World, Asker], UUID],
    disposition: str,
) -> None:
    """protects=criterion 2 and "The runner", step 2: each of these goes to
    a person with nothing asked;
    fails_when=the reader is asked, the disposition is another, or a section
    is said to have been sent;
    no_claim=nothing more.
    """
    request_id = made(world, asker)
    (done,) = run(world, never_called(), request_id)
    assert (done.state, done.called) == ("recorded", False)
    assert _became(request_id) == ("needs_person", disposition)
    assert the_reading(request_id).sections_sent == 0
    assert _proposals(request_id) == []


def test_a_run_counts_only_the_requests_it_asked_about(
    world: World, asker: Asker
) -> None:
    """protects="The runner": one recorded with no call uses none of the
    limit;
    fails_when=it does, or the run goes past the limit;
    no_claim=nothing more.
    """
    settled = _tag_in_the_request(world, asker)
    first, second = stored(world, asker).id, stored(world, asker).id
    reader = ScriptedReader(found(limit=None, silence=None, asked=[], upkeep=None))
    record_rules(world)
    told: list[RequestDone] = []
    done = run(world, reader, settled, first, second, limit=1, on_read=told.append)
    assert [one.request_id for one in done] == [settled, first]
    assert told == done and len(reader.requests) == 1
    assert _nothing_of(second)


# --- The second look -----------------------------------------------------------------


def _amended(world: World, rules: UUID, request_id: UUID) -> None:
    record(
        world.admin,
        world.association_id,
        kind="amendment",
        amends=rules,
        sections=[section("9")],
    )


def _document_recorded(world: World, rules: UUID, request_id: UUID) -> None:
    record(world.admin, world.association_id)


def _decided(world: World, rules: UUID, request_id: UUID) -> None:
    decided(world, request_id)


def _switched_off(world: World, rules: UUID, request_id: UUID) -> None:
    set_level(world, "off")


def _level_moved(world: World, rules: UUID, request_id: UUID) -> None:
    # `set_autonomy_level` refuses `auto`, so the row is written around it.
    AutonomySetting.objects.create(
        company_id=world.company.id,
        association_id=world.association_id,
        command_name=DAY,
        level="auto",
    )


@pytest.mark.parametrize(
    ("meanwhile", "why"),
    [
        (_amended, "changed"),
        (_document_recorded, "changed"),
        (_level_moved, "changed"),
        (_decided, "gone"),
        (_switched_off, "level_off"),
    ],
)
@pytest.mark.parametrize("usable", [True, False])
def test_what_moved_during_the_call_throws_the_reply_away(
    world: World,
    asker: Asker,
    meanwhile: Callable[[World, UUID, UUID], None],
    why: str,
    usable: bool,
) -> None:
    """protects=criterion 21: a document, a level or a decision that moved
    during the call leaves nothing of the reply, usable or not;
    fails_when=a proposal, a reading or a stored key is left, or the run
    stops;
    no_claim=what moves while the runner writes waits for its lock.
    """
    rules = record_rules(world)
    request_id = stored(world, asker).id
    reader = ScriptedReader(
        found() if usable else ReaderReply(None, "refused"),
        during=lambda: meanwhile(world, rules, request_id),
    )
    (done,) = run(world, reader, request_id)
    assert (done.state, done.why, done.called) == ("thrown_away", why, True)
    assert _nothing_of(request_id)


def test_a_reply_that_was_thrown_away_is_asked_for_again(
    world: World, asker: Asker
) -> None:
    """protects=criterion 21: a later pass takes the request, with what
    stands then;
    fails_when=it is not taken, or is sent what stood before;
    no_claim=nothing more.
    """
    rules = record_rules(world)
    request_id = stored(world, asker).id
    moved = ScriptedReader(
        found(), during=lambda: _document_recorded(world, rules, request_id)
    )
    run(world, moved, request_id)
    assert requests_to_read(world.company.id) == [request_id]
    reader = ScriptedReader(found())
    run(world, reader, request_id)
    assert _became(request_id) == ("read", "usable")
    assert reader.requests[0].sections_sent == SECTIONS_SENT + 1


@pytest.mark.parametrize(
    ("outcome", "code"),
    [("executed", None), ("rejected_invalid", "already_decided")],
)
def test_a_day_that_does_not_end_proposed_stops_the_run(
    world: World,
    asker: Asker,
    monkeypatch: pytest.MonkeyPatch,
    outcome: str,
    code: str | None,
) -> None:
    """protects="The runner", step 4: any other end of the agent's call
    keeps nothing of the request and stops the run;
    fails_when=the run goes on, or a reading is stored;
    no_claim=the end is stubbed: the action layer never gives it here.
    """
    record_rules(world)
    first, second = stored(world, asker).id, stored(world, asker).id
    monkeypatch.setattr(
        runner,
        "execute",
        lambda *call: CommandOutcome(
            outcome, {"decide_by_id": str(uuid4())}, uuid4(), code, None, False
        ),
    )
    with pytest.raises(RunStopped, match="may only propose"):
        run(world, ScriptedReader(found()), first, second)
    assert _nothing_of(first) and _nothing_of(second)


def test_a_reading_that_came_meanwhile_rolls_the_proposal_back(
    world: World, asker: Asker, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects="The runner", step 5: a request that gained a reading keeps
    that one, and nothing of the later run;
    fails_when=a proposal no reading names is left, or the run stops;
    no_claim=the log's ending is stubbed: the lock keeps it from coming.
    """
    record_rules(world)
    request_id = stored(world, asker).id
    monkeypatch.setattr(
        reading_log,
        "log_reading",
        lambda *handed: CommandOutcome(
            "rejected_invalid", None, uuid4(), "already_read", None, False
        ),
    )
    (done,) = run(world, ScriptedReader(found()), request_id)
    assert (done.state, done.why) == ("skipped", "already_read")
    assert _nothing_of(request_id)


# --- A call that brings no reply -----------------------------------------------------


@pytest.mark.parametrize(
    ("raised", "calls"),
    [
        (ModelRetryable("the API answered 529"), 3),
        (ModelNoAnswer("no answer came"), 1),
        (ModelRejected("the API refused the request", 401), 1),
    ],
)
def test_a_call_that_brings_no_reply_costs_one_request_and_stops_the_run(
    world: World, asker: Asker, raised: Exception, calls: int
) -> None:
    """protects="The runner": a call that fails three times, brings no
    answer or is refused gives its request to a person, and the run stops
    with the later ones as they were;
    fails_when=the request is asked about again, or the run goes on;
    no_claim=the exit code is build 2's.
    """
    record_rules(world)
    first, second = stored(world, asker).id, stored(world, asker).id
    reader = ScriptedReader(raised)
    done: list[RequestDone] = []
    with pytest.raises(RunStopped) as stopped:
        run(world, reader, first, second, on_read=done.append)
    assert stopped.value.reason == str(raised)
    assert len(reader.requests) == calls
    assert _became(first) == ("needs_person", "call_failed")
    assert the_reading(first).sections_sent == SECTIONS_SENT
    assert [(one.request_id, one.disposition) for one in done] == [
        (first, "call_failed")
    ]
    assert requests_to_read(world.company.id) == [second]


def test_a_call_that_works_the_second_time_is_used(world: World, asker: Asker) -> None:
    """protects="The runner": a failure that passes costs one more attempt;
    fails_when=the run stops, or the request is read twice;
    no_claim=how long it waits is the invoice runner's test.
    """
    record_rules(world)
    request_id = stored(world, asker).id
    reader = ScriptedReader(ModelRetryable("the API answered 529"), found())
    run(world, reader, request_id)
    assert len(reader.requests) == 2 and _became(request_id) == ("read", "usable")


def test_a_request_decided_while_its_call_failed_gets_no_reading(
    world: World, asker: Asker
) -> None:
    """protects="The runner": a person's decision stands, and the run still
    stops;
    fails_when=a reading is stored for it, or the run goes on;
    no_claim=nothing more.
    """
    record_rules(world)
    request_id = stored(world, asker).id
    reader = ScriptedReader(
        ModelNoAnswer("no answer came"), during=lambda: decided(world, request_id)
    )
    with pytest.raises(RunStopped, match="no answer came"):
        run(world, reader, request_id)
    assert _nothing_of(request_id)


def test_what_a_run_tells_of_a_request_has_no_field_for_a_text() -> None:
    """protects="The runner": what it hands its command are ids, codes and a
    day;
    fails_when=a field is added: say here why it can hold no text;
    no_claim=`stopped` is the client's own sentence for a failed call.
    """
    assert [one.name for one in dataclasses.fields(RequestDone)] == [
        "request_id",
        "state",
        "why",
        "reading_id",
        "outcome",
        "disposition",
        "day",
        "proposal_id",
        "called",
        "stopped",
    ]

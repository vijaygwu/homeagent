"""What becomes of a request: the runner, the reading inside the press and
the log's own command (criteria 18 and 24 of
docs/specs/m5-1-association-onboarding.md, "Which way it runs" and "Tables and
commands"). No model is called: a reader is the stand-in or a script of the
test's. Every test is rolled back.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.actor import Actor
from actions.execute import CommandOutcome, execute
from actions.models import Agent, CommandResult, Proposal
from actions.tests.world import World, table_counts
from agents import onboarding as runner
from agents.invoice import MAX_ATTEMPTS, RunStopped
from agents.model import ModelNoAnswer
from agents.onboarding import (
    AGENT_NAME,
    TAGS,
    FoundRead,
    ReaderReply,
    group_key,
    read_sheets,
    requests_to_read,
)
from agents.onboarding import SheetReading as Reply
from agents.onboarding_stand_in import StandInSheetReader
from conftest import run_command
from documents.models import DocumentSection
from onboarding.models import AssociationRule, SheetReading, SheetRequest
from onboarding.tests.support import (
    ASK,
    LOG,
    RECORD,
    REFUSED,
    TOKENS,
    Commons,
    ScriptedReader,
    add_document,
    asked,
    never_called,
    new_commons,
    no_answer_yet,
    proposals_of,
    read_by_the_stand_in,
    reading_of,
    record_rules,
    run,
    set_level,
    typed,
)
from tenancy.context import set_company

pytestmark = pytest.mark.django_db


@pytest.fixture
def commons(world: World) -> Commons:
    return new_commons(world.admin)


@pytest.fixture
def waits(world: World, commons: Commons, settings: Any) -> UUID:
    """A request nothing has read, the stand-in being off."""
    settings.ONBOARDING_STAND_IN = False
    return asked(world.actors["manager"], commons.association_id)


def _nothing_kept(reading: SheetReading) -> None:
    assert (reading.stood, reading.dropped, reading.other) == ([], [], [])
    assert reading.proposals == {}
    assert reading.outcome == "needs_person"
    assert not Proposal.objects.filter(command_name=RECORD).exists()


# --- Inside the press -------------------------------------------------------------------


def test_the_press_is_answered_by_the_stand_in_before_it_ends(
    world: World, commons: Commons
) -> None:
    """protects="Which way it runs": with the setting on, the request and its
    reading are there when the call ends, and a press sent twice is one;
    fails_when=no reading or two are stored; the request names other
    documents than the association's six; the agent that proposed is not the
    one of this name; or tokens are counted where no model was called;
    no_claim=what the stand-in finds is agents/tests/'s.
    """
    key, payload = uuid4().hex, {"association_id": str(commons.association_id)}
    manager = world.actors["manager"]
    first, second = (run_command(ASK, payload, manager, key) for _ in range(2))
    assert first.outcome == second.outcome == "executed"
    assert first.result == second.result and first.result is not None
    request = SheetRequest.objects.get()
    assert first.result == {"request_id": str(request.id)}
    assert request.staff_user_id == world.staff_ids["manager"]
    assert request.document_ids == sorted(map(str, commons.documents.values()))
    reading = reading_of(request.id)
    assert (reading.outcome, reading.disposition) == ("read", "usable")
    assert (reading.model, reading.prompt_version) == ("stand-in", "stand-in")
    assert (reading.input_tokens, reading.output_tokens) == (0, 0)
    assert Agent.objects.get(name=AGENT_NAME).id == reading.agent_id
    assert not AssociationRule.objects.exists()


class _Broken(Exception):
    """An error of the test's."""


@pytest.mark.parametrize("where", ["in the stand-in", "in the database"])
def test_a_failure_leaves_the_request_and_says_that_it_failed(
    world: World,
    commons: Commons,
    caplog: pytest.LogCaptureFixture,
    where: str,
) -> None:
    """protects="Which way it runs": an error raised as the stand-in reads
    leaves the request stored and recorded as one whose call failed, so that
    a person can ask again at once, and no word of a document is logged;
    fails_when=the press fails, a proposal is left, the request waits twenty
    minutes, a second press is refused, or the log holds the error's text;
    no_claim=the error is the test's.
    """

    def breaks(self: Any, request: Any) -> Any:
        if where == "in the database":
            # Leaves the transaction aborted up to the savepoint.
            SheetRequest.objects.extra(where=["no_such_column = 1"]).exists()
        raise _Broken("Marmalade on a doorstep.")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(StandInSheetReader, "read", breaks)
        request_id = asked(world.actors["manager"], commons.association_id)
    reading = reading_of(request_id)
    assert reading.disposition == "call_failed"
    _nothing_kept(reading)
    (line,) = [
        one for one in caplog.records if one.name == "onboarding.reading_at_once"
    ]
    assert str(request_id) in line.getMessage() and line.exc_info is None
    assert "Marmalade" not in caplog.text
    again = asked(world.actors["manager"], commons.association_id)
    assert reading_of(again).disposition == "usable"


def test_with_the_stand_in_off_a_request_waits_for_the_runner(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects="Which way it runs": with the setting off nothing reads in
    the press, and the request is the runner's to take once;
    fails_when=it is read in the press, the runner does not find it, or it
    finds it again after it was read;
    no_claim=the runner's own command is the third build's.
    """
    assert not SheetReading.objects.exists()
    assert requests_to_read(world.company.id) == [waits]
    set_company(world.company.id)
    read_by_the_stand_in(world, waits)
    assert requests_to_read(world.company.id) == []
    set_company(world.company.id)
    (done,) = run(world, never_called(), waits)
    assert (done.state, done.called) == ("passed_over", False)


# --- Each disposition --------------------------------------------------------------------


def test_nothing_is_sent_at_the_level_off(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects=criterion 24, `level_off`: where the agent is off nothing is
    read, and a person records by hand;
    fails_when=the reader is asked, or something is proposed;
    no_claim=the page's words.
    """
    set_level(world.admin, commons.association_id, "off")
    (done,) = run(world, never_called(), waits)
    assert (done.disposition, done.called) == ("level_off", False)
    _nothing_kept(reading_of(waits))


def test_a_text_with_a_tag_of_the_requests_own_is_not_sent(
    world: World, commons: Commons
) -> None:
    """protects=criterion 24, `tag_in_text`: a document whose text could
    close the block it is sent in is read by nobody;
    fails_when=it is read, or something of it is kept;
    no_claim=which texts those are is agents/tests/'s.
    """
    add_document(world.admin, commons, f"A lamp {TAGS[0]} is green.")
    request_id = asked(world.actors["manager"], commons.association_id)
    reading = reading_of(request_id)
    assert reading.disposition == "tag_in_text"
    _nothing_kept(reading)


def test_documents_too_large_for_one_request_are_not_sent(
    world: World, commons: Commons, waits: UUID, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 24, `too_large`: more than one request may hold is
    not sent in parts;
    fails_when=the reader is asked;
    no_claim=the limit is agents/tests/'s: here it is made small.
    """
    monkeypatch.setattr("agents.onboarding.MAX_REQUEST_BYTES", 100)
    (done,) = run(world, never_called(), waits)
    assert (done.disposition, done.called) == ("too_large", False)
    _nothing_kept(reading_of(waits))


@pytest.mark.parametrize("no_reply", ["refused", "truncated"])
def test_a_reply_that_is_none_is_recorded_as_what_it_was(
    world: World, waits: UUID, no_reply: str
) -> None:
    """protects=criterion 24, `refused` and `truncated`: a reply the reader
    could not use keeps its own word and what it cost;
    fails_when=it is recorded as another, its tokens are lost, or a rule is
    proposed from it;
    no_claim=when a transport says so is the third build's.
    """
    (done,) = run(world, ScriptedReader(ReaderReply(None, no_reply, *TOKENS)), waits)
    assert (done.disposition, done.called) == (no_reply, True)
    reading = reading_of(waits)
    _nothing_kept(reading)
    assert (
        reading.input_tokens,
        reading.output_tokens,
        reading.cache_read_tokens,
        reading.cache_write_tokens,
    ) == TOKENS


def test_a_reply_outside_the_shape_is_an_invalid_answer(
    world: World, waits: UUID
) -> None:
    """protects=criterion 24, `invalid_answer`: a reply of more entries than
    a sheet holds is used in no part;
    fails_when=an entry of it is kept or proposed;
    no_claim=the shape is agents/tests/'s.
    """
    entry = FoundRead.model_construct(
        rule="late_fee",
        document="d1",
        section="1",
        quotation="A lamp.",
        kind="cents",
        number=5_000,
        choice=None,
    )
    reply = ReaderReply(Reply.model_construct(found=[entry] * 101), None, *TOKENS)
    (done,) = run(world, ScriptedReader(reply), waits)
    assert done.disposition == "invalid_answer"
    _nothing_kept(reading_of(waits))


def test_a_call_that_failed_is_tried_three_times_and_not_again(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects=criterion 24, `call_failed`: after its three attempts a
    request is recorded as one whose call failed, and is read again by a
    person's press alone;
    fails_when=it is tried another number of times, the run goes on to the
    next request, or a later run asks again;
    no_claim=how long the waits are is agents/invoice.py's.
    """
    reader = ScriptedReader(no_answer_yet())
    with pytest.raises(RunStopped, match="cut off"):
        run(world, reader, waits)
    assert len(reader.requests) == MAX_ATTEMPTS == 3
    reading = reading_of(waits)
    assert reading.disposition == "call_failed"
    _nothing_kept(reading)
    assert requests_to_read(world.company.id) == []
    set_company(world.company.id)
    # One that may still be running at the provider is not made again.
    second = asked(world.actors["manager"], commons.association_id)
    reader = ScriptedReader(ModelNoAnswer("no answer came"))
    with pytest.raises(RunStopped):
        run(world, reader, second)
    assert len(reader.requests) == 1
    assert reading_of(second).disposition == "call_failed"


def test_a_document_added_while_a_reading_runs_stops_it(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects=criteria 18 and 24, `documents_changed`: what is read is
    held to the documents there are when it is written;
    fails_when=a reading whose documents changed during the call, or before
    it, proposes a rule or keeps a sentence; or one that waited is sent;
    no_claim=two connections at once are `test_real_commit.py`'s.
    """
    reader = ScriptedReader(during=lambda: add_document(world.admin, commons))
    (done,) = run(world, reader, waits)
    assert (done.disposition, done.called) == ("documents_changed", True)
    reading = reading_of(waits)
    _nothing_kept(reading)
    assert reading.input_tokens == TOKENS[0]

    second = asked(world.actors["manager"], commons.association_id)
    add_document(world.admin, commons)
    (done,) = run(world, never_called(), second)
    assert (done.disposition, done.called) == ("documents_changed", False)


def test_a_level_changed_while_a_reading_runs_stops_it(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects=criterion 24, `level_changed`: an agent that was switched off
    during its call proposes nothing;
    fails_when=a rule is proposed;
    no_claim=the level is asked twice, and not between the two.
    """
    reader = ScriptedReader(
        during=lambda: set_level(world.admin, commons.association_id, "off")
    )
    (done,) = run(world, reader, waits)
    assert (done.disposition, done.called) == ("level_changed", True)
    _nothing_kept(reading_of(waits))


def test_a_request_that_a_later_one_follows_gives_nothing(
    world: World,
    commons: Commons,
    waits: UUID,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=criterion 24, `superseded`: only the last request is read,
    and a call that was under way proposes nothing;
    fails_when=an earlier request is sent, or its reply is proposed, or the
    later one is not read;
    no_claim=how long a request waits is `test_ask_and_record.py`'s.
    """
    manager = world.actors["manager"]
    monkeypatch.setattr("onboarding.standing.ASKED_FOR", datetime.timedelta(0))
    later: list[UUID] = []
    reader = ScriptedReader(
        during=lambda: later.append(asked(manager, commons.association_id))
    )
    (done,) = run(world, reader, waits)
    assert (done.disposition, done.called) == ("superseded", True)
    _nothing_kept(reading_of(waits))
    (second,) = later
    third = asked(manager, commons.association_id)
    (done,) = run(world, never_called(), second)
    assert (done.disposition, done.called) == ("superseded", False)
    assert read_by_the_stand_in(world, third).disposition == "usable"


# --- What a reading proposes ------------------------------------------------------------


def test_the_agent_proposes_what_a_person_did_not_type(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects=criterion 18 and work rule 2: only a value that differs from
    what stands is proposed, never beside one a person typed, by the agent
    under its own key, with the row that stood;
    fails_when=a typed rule is in a proposal; a rule is recorded; the
    proposal is the system's, of another agent or under another key; or the
    replaced section is sent;
    no_claim=that a press then confirms them is `test_ask_and_record.py`'s.
    """
    manager = world.actors["manager"]
    record_rules(manager, commons.association_id, typed("late_fee", 7_500))
    reader = ScriptedReader()
    (done,) = run(world, reader, waits)
    assert (done.outcome, done.disposition) == ("read", "usable")
    (sent,) = reader.requests
    for document in sent.documents:
        if document.id == str(commons.documents["declaration"]):
            assert "4.3" not in [section.number for section in document.sections]
    reading = reading_of(waits)
    assert reading.model == "scripted"
    proposals = proposals_of(reading)
    money = {rule["rule"] for rule in proposals["money"].payload["rules"]}
    assert "late_fee" not in money and money
    for group, proposal in proposals.items():
        kept = CommandResult.objects.get(idempotency_key=group_key(waits, group))
        assert (kept.command_name, kept.actor_id) == (RECORD, reading.agent_id)
        assert str(proposal.id) in str(kept.result)
        assert proposal.proposed_by_agent_id == reading.agent_id
        for rule in proposal.payload["rules"]:
            assert rule["sheet_request_id"] == str(waits)
            assert rule["stands_id"] is None
    assert AssociationRule.objects.count() == 1


# --- The log ----------------------------------------------------------------------------


def _log(world: World, request_id: UUID, **changed: Any) -> dict[str, Any]:
    return {
        "request_id": str(request_id),
        "agent_id": str(world.company.agent_id),
        "outcome": "needs_person",
        "disposition": "call_failed",
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **changed,
    }


def _entry(commons: Commons, **source: Any) -> dict[str, Any]:
    """A late fee of $50.00 with the amendment's own sentence."""
    body = DocumentSection.objects.get(
        document_id=commons.documents["amendment"], number="4.3"
    ).body
    return {
        "rule": "late_fee",
        "value": {"kind": "cents", "number": 5_000, "choice": None},
        "source": {
            "document_id": str(commons.documents["amendment"]),
            "section_number": "4.3",
            "quotation": body,
            **source,
        },
    }


def test_only_the_system_logs_a_reading_and_once(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects="Tables and commands": a reading is the system's record, and
    a request has one;
    fails_when=a person's or the agent's call is carried out, or a second
    reading of a request is;
    no_claim=the shared test of the control commands calls it at each level.
    """
    payload = _log(world, waits)
    for actor in (*world.actors.values(), world.agent):
        assert run_command(LOG, payload, actor).outcome == "denied_permission"
    system = Actor.system(world.company.id)
    assert run_command(LOG, payload, system).outcome == "executed"
    outcome = run_command(LOG, payload, system)
    assert (outcome.outcome, outcome.error_code) == (REFUSED, "already_read")


def test_the_log_takes_no_word_that_is_not_a_documents(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects=criterion 13 and "a model's own words are stored nowhere":
    each sentence stands in its section of the association's own documents,
    and an entry dropped for a wrong source or sentence keeps neither;
    fails_when=a sentence or a section that is not there is stored, a field
    for a model's text is taken, or an entry of a request that was not read;
    no_claim=what the check drops is agents/tests/'s.
    """
    system = Actor.system(world.company.id)
    read = {"outcome": "read", "disposition": "usable"}
    good = _entry(commons)
    dropped = {"rule": "late_fee", "broke": "false_quotation", "source": None}

    def ended(**changed: Any) -> tuple[str, str | None]:
        outcome = run_command(LOG, _log(world, waits, **changed), system)
        return outcome.outcome, outcome.error_code

    before = table_counts()["sheet_reading"]
    assert ended(**read, stood=[_entry(commons, quotation="A made-up fee.")]) == (
        REFUSED,
        "false_quotation",
    )
    fixtures = str(world.company.document_id)
    for source in (
        {"section_number": "99"},
        {"document_id": fixtures, "section_number": "1"},
    ):
        assert ended(**read, stood=[_entry(commons, **source)]) == (
            REFUSED,
            "unknown_source",
        )
    for changed in (
        {**read, "words": "The model said so."},
        {**read, "stood": [{**good, "note": "The model said so."}]},
        {**read, "dropped": [{**dropped, "source": good["source"]}]},
        {**read, "dropped": [{**dropped, "rule": "a_rule_of_the_models"}]},
        {**read, "stood": [good] * 101},
        {"stood": [good]},
        {"outcome": "read"},
    ):
        assert ended(**changed)[0] == "rejected_invalid", changed
    assert table_counts()["sheet_reading"] == before
    assert ended(**read, stood=[good], dropped=[dropped])[0] == "executed"
    reading = reading_of(waits)
    assert reading.dropped == [dropped]


def test_a_reading_lists_only_proposals_of_what_it_found(
    world: World, commons: Commons, waits: UUID
) -> None:
    """protects=criterion 13: no proposal the sheet offers holds a rule that
    needs a person;
    fails_when=a proposal of another agent, another association, another
    request, another command, another value than was found or another
    sentence or section than gave it, one that was
    decided or one under another group's name is listed;
    no_claim=what the runner proposes is a test above.
    """
    system = Actor.system(world.company.id)
    good = _entry(commons)
    association = str(commons.association_id)
    rule = {
        "rule": "late_fee",
        "value": good["value"],
        "source": good["source"],
        "sheet_request_id": str(waits),
        "stands_id": None,
    }

    def ended(proposal_id: UUID, group: str = "money", **changed: Any) -> str | None:
        payload = _log(
            world,
            waits,
            outcome="read",
            disposition="usable",
            stood=[good],
            proposals={group: str(proposal_id)},
        )
        return run_command(LOG, {**payload, **changed}, system).error_code

    def proposed(**changed: Any) -> UUID:
        return world.propose(
            RECORD, {"association_id": association, "rules": [{**rule, **changed}]}
        )

    wrong = "proposal_mismatch"
    assert ended(world.pending_proposal()) == wrong
    assert ended(proposed(value={**good["value"], "number": 9_900})) == wrong
    assert ended(proposed(sheet_request_id=None)) == wrong
    source = good["source"]
    for other_source in (
        {**source, "quotation": source["quotation"][:-1]},
        {**source, "section_number": "99"},
        {**source, "document_id": str(world.company.document_id)},
    ):
        assert ended(proposed(source=other_source)) == wrong, other_source
    elsewhere = world.propose(
        RECORD,
        {
            "association_id": str(world.association_id),
            "rules": [{**rule, "sheet_request_id": None, "source": None}],
        },
    )
    assert ended(elsewhere) == wrong
    fits = proposed()
    assert ended(fits, "meetings") == wrong
    # Two values of one rule: nobody chose between them.
    other = {**good, "value": {**good["value"], "number": 2_500}}
    assert ended(fits, stood=[good, other]) == wrong
    gone = proposed()
    run_command("reject_proposal", {"proposal_id": str(gone)}, world.admin)
    assert ended(gone) == wrong
    assert ended(fits) is None
    assert reading_of(waits).proposals == {"money": str(fits)}


def test_a_run_that_cannot_propose_keeps_nothing(
    world: World, waits: UUID, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=work rule 2: where a group's rules end as anything but a
    proposal, nothing of the request is kept and the run stops;
    fails_when=a part of the groups is proposed, or a reading is recorded;
    no_claim=no such end is known: the test makes one.
    """
    real = execute
    calls: list[str] = []

    def ends(name: str, *args: Any, **kwargs: Any) -> Any:
        calls.append(name)
        if len(calls) == 3:
            return CommandOutcome(REFUSED, None, None, "a_code", None, False)
        return real(name, *args, **kwargs)

    monkeypatch.setattr(runner, "execute", ends)
    with pytest.raises(RunStopped, match="a_code"):
        read_sheets(world.company.id, [waits], ScriptedReader(), pause=lambda _: None)
    set_company(world.company.id)
    assert not SheetReading.objects.exists()
    assert not Proposal.objects.filter(command_name=RECORD).exists()

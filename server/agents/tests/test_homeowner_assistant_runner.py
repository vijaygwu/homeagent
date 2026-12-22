"""The homeowner assistant's runner (docs/specs/m4-3-homeowner-assistant.md,
"The runner"): what it records with no call, what it proposes, what its
second look throws away (criteria 6, 11 and 12), and what a call that brings
no reply comes to.

The model is a script of the test's, but where a request's size is held to
the body a transport is sent. Every test is rolled back; two runs at one
moment are test_homeowner_assistant_real_commit.py's.
"""

import dataclasses
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.execute import CommandOutcome
from actions.models import Agent
from actions.tests.world import World, table_rows
from agents import homeowner_assistant as runner
from agents.homeowner_assistant import AGENT_NAME, questions_to_answer, settle_questions
from agents.homeowner_assistant_model import (
    ACCOUNT_OPEN,
    CURRENT_HOMEOWNER_PROMPT,
    HomeownerRequest,
    StandInHomeownerModel,
)
from agents.invoice import RunStopped
from agents.model import ModelNoAnswer, ModelRejected, ModelRetryable
from agents.spend import SpendError
from agents.tests.homeowner_assistant_support import (
    PETS,
    TOKENS,
    Portal,
    ScriptedHomeownerModel,
    balance_pick,
    became,
    never_called,
    no_reply,
    nothing_of,
    pets_pick,
    picked,
    proposals_of,
    status_of,
    the_reading,
)
from assistant import asking
from assistant.models import AssistantAnswer, AssistantReading
from assistant.tests.support import POST, close, reply
from ledger.tests.books import new_association
from portal.tests.support import read_today, set_owners

pytestmark = pytest.mark.django_db


@pytest.fixture
def portal(world: World, settings: Any) -> Portal:
    """The company with the runner answering: a question asked stays new."""
    settings.ASSISTANT_STAND_IN = False
    return Portal(world)


# --- What it proposes ----------------------------------------------------------------


def test_a_usable_pick_waits_as_the_agents_proposal(portal: Portal) -> None:
    """protects="The runner", steps 4 and 5: the usable picks wait as one
    proposal of the agent, and the reading names it, what was sent and what
    the call cost;
    fails_when=the payload is not the stored question's home and the checked
    picks, a value differs, an answer is posted, or the agent is made twice;
    no_claim=what the checks leave out is their own file's.
    """
    asker = portal.asker()
    first, second = portal.ask(by=asker), portal.ask("What do I owe?")
    model = ScriptedHomeownerModel(picked(pets_pick(), balance_pick()))
    done = portal.run(model, first, second)
    (proposal,) = proposals_of(first)
    assert proposal.status == "pending"
    assert proposal.payload == {
        "question_id": str(first),
        "unit_id": str(asker.unit_id),
        "association_id": str(portal.world.association_id),
        "picks": [
            {
                "kind": "section",
                "document_id": str(portal.world.company.amendment_id),
                "section_number": "2",
                "quotation": PETS,
            },
            {"kind": "figures", "group": "balance", "values": ["$0.00", "$0.00"]},
        ],
    }
    agent = Agent.objects.get(name=AGENT_NAME)
    assert proposal.proposed_by_agent_id == agent.id
    reading = the_reading(first)
    assert became(first) == became(second) == ("proposed", "usable")
    assert (reading.agent_id, reading.proposal_id) == (agent.id, proposal.id)
    assert (reading.codes, reading.left_out, reading.sections_sent) == ([], [], 2)
    assert (reading.model, reading.prompt_version) == ("scripted", "v1")
    assert (
        reading.input_tokens,
        reading.output_tokens,
        reading.cache_read_tokens,
        reading.cache_write_tokens,
    ) == TOKENS
    assert [(one.question_id, one.state, one.called) for one in done] == [
        (first, "recorded", True),
        (second, "recorded", True),
    ]
    assert status_of(first) == "to_approve"
    assert not AssistantAnswer.objects.exists()
    # Neither is taken again, and no model is called for either.
    assert questions_to_answer(portal.company_id) == []
    again = portal.run(never_called(), first)
    assert [(one.state, one.why) for one in again] == [("passed_over", "gone")]


def test_a_part_left_out_and_a_code_are_recorded_beside_the_proposal(
    portal: Portal,
) -> None:
    """protects=criterion 5's share: a usable pick beside one left out waits,
    and the reading holds the place, the rule and the codes;
    fails_when=the reading holds a word of the pick left out, or loses it;
    no_claim=the four rules are the checks' own tests.
    """
    question_id = portal.ask()
    portal.run(
        ScriptedHomeownerModel(
            picked(pets_pick(quotation="My own words."), pets_pick(), codes=("report",))
        ),
        question_id,
    )
    reading = the_reading(question_id)
    assert became(question_id) == ("proposed", "usable")
    assert reading.left_out == [{"pick": 1, "rule": "false_quotation"}]
    assert reading.codes == ["report"]


@pytest.mark.parametrize(
    ("given", "disposition", "sections"),
    [
        # Criterion 6: no pick and no code.
        (picked(), "nothing_picked", 2),
        (picked(codes=("complaint",)), "nothing_picked", 2),
        (picked(pets_pick(document="D9")), "nothing_usable", 2),
        (picked(*[pets_pick()] * 7), "invalid_answer", 2),
        (no_reply("refused"), "refused", 2),
        (no_reply("truncated"), "truncated", 2),
        (no_reply("unparsed"), "unparsed", 2),
        # The client's own refusal: nothing was sent.
        (no_reply("too_large"), "too_large", 0),
    ],
)
def test_a_reply_with_nothing_usable_goes_to_a_person(
    portal: Portal, given: Any, disposition: str, sections: int
) -> None:
    """protects=criterion 6 and "What code checks": a reply with nothing to
    show goes to a person under its own name, one with no pick and no code
    among them;
    fails_when=a proposal is made, the disposition is another, or the
    question stays new;
    no_claim=how a client tells the four replies that are none is its own
    test.
    """
    question_id = portal.ask()
    portal.run(ScriptedHomeownerModel(given), question_id)
    assert became(question_id) == ("needs_person", disposition)
    assert the_reading(question_id).sections_sent == sections
    assert proposals_of(question_id) == []
    assert status_of(question_id) == "needs_person"


def test_the_stand_in_goes_by_its_own_name(portal: Portal) -> None:
    """protects="The stand-in and the demo": what it read is stored under
    its own name, with nothing spent;
    fails_when=a reading of it names a version of the fixed text;
    no_claim=its picks are the model's own tests.
    """
    question_id = portal.ask("How much do I owe?")
    portal.run(StandInHomeownerModel(), question_id)
    reading = the_reading(question_id)
    assert became(question_id) == ("proposed", "usable")
    assert (reading.model, reading.prompt_version) == ("stand-in", "stand-in")
    assert reading.input_tokens == reading.output_tokens == 0


# --- What needs no call --------------------------------------------------------------


def _level_off(portal: Portal) -> UUID:
    question_id = portal.ask()
    portal.set_level("off")
    return question_id


def _nothing_to_send(portal: Portal) -> UUID:
    # An association with no books and no document.
    return portal.ask(by=portal.asker(new_association(portal.world.admin)))


def _tag_in_the_question(portal: Portal) -> UUID:
    return portal.ask(f"What is {ACCOUNT_OPEN}?")


def _tag_in_a_document(portal: Portal) -> UUID:
    portal.record(body=f"A line with {ACCOUNT_OPEN} in it.")
    return portal.ask()


def _too_large(portal: Portal) -> UUID:
    for number in range(11):
        portal.record(title=f"Long Rules {number}", body="A long rule. " * 1_500)
    return portal.ask()


def _sold(portal: Portal) -> UUID:
    asker = portal.asker()
    question_id = portal.ask(by=asker)
    set_owners(
        portal.world.admin,
        asker.unit_id,
        [portal.world.company.person_ids[1]],
        start_date=read_today().iso,
    )
    return question_id


@pytest.mark.parametrize(
    ("made", "disposition"),
    [
        (_level_off, "level_off"),
        (_nothing_to_send, "nothing_to_send"),
        (_tag_in_the_question, "tag_in_text"),
        (_tag_in_a_document, "tag_in_text"),
        (_too_large, "too_large"),
        (_sold, "not_the_askers_home"),
    ],
)
@pytest.mark.parametrize("how", ["settled", "run"])
def test_a_question_that_needs_no_call_is_recorded_with_none(
    portal: Portal, made: Callable[[Portal], UUID], disposition: str, how: str
) -> None:
    """protects=criterion 11 and "The runner", step 2: each of these goes to
    a person with no model called, both before a run and inside one;
    fails_when=the model is called, the disposition is another, a section is
    said to have been sent, or the question stays new;
    no_claim=`not_cleared` comes with part three.
    """
    question_id = made(portal)
    if how == "settled":
        done: list[Any] = []
        left = settle_questions(
            portal.company_id, [question_id], "a-model", on_answered=done.append
        )
        assert left == []
    else:
        done = portal.run(never_called(), question_id, limit=1)
    assert became(question_id) == ("needs_person", disposition)
    reading = the_reading(question_id)
    assert (reading.sections_sent, reading.input_tokens) == (0, 0)
    assert reading.prompt_version == CURRENT_HOMEOWNER_PROMPT.version
    assert [(one.state, one.called) for one in done] == [("recorded", False)]
    assert status_of(question_id) == "needs_person"


def test_a_run_counts_only_the_questions_it_called_for(portal: Portal) -> None:
    """protects="The runner": a pass calls for so many questions, and one
    settled with no call is not counted;
    fails_when=the settled one uses the limit, or the run goes past it;
    no_claim=the command's own five are its test's.
    """
    settled = _tag_in_the_question(portal)
    first, second = portal.ask(), portal.ask()
    model = ScriptedHomeownerModel(picked(pets_pick()))
    done = portal.run(model, settled, first, second, limit=1)
    assert [one.question_id for one in done] == [settled, first]
    assert len(model.requests) == 1 and nothing_of(second)


# --- The second look (criterion 12) --------------------------------------------------


def _amended(portal: Portal, question_id: UUID) -> None:
    portal.amend()


def _document_recorded(portal: Portal, question_id: UUID) -> None:
    portal.record()


def _paid(portal: Portal, question_id: UUID) -> None:
    portal.pay(portal.askers[0].unit_id)


def _home_sold(portal: Portal, question_id: UUID) -> None:
    set_owners(
        portal.world.admin,
        portal.askers[0].unit_id,
        [portal.world.company.person_ids[1]],
        start_date=read_today().iso,
    )


def _replied(portal: Portal, question_id: UUID) -> None:
    assert reply(portal.world.actors["manager"], question_id).outcome == "executed"


def _closed(portal: Portal, question_id: UUID) -> None:
    assert close(portal.world.actors["manager"], question_id).outcome == "executed"


def _switched_off(portal: Portal, question_id: UUID) -> None:
    portal.set_level("off")


def _level_moved(portal: Portal, question_id: UUID) -> None:
    # `set_autonomy_level` refuses `auto`, so the row is written around it.
    from actions.models import AutonomySetting

    AutonomySetting.objects.create(
        company_id=portal.company_id,
        association_id=portal.world.association_id,
        command_name=POST,
        level="auto",
    )


@pytest.mark.parametrize(
    ("meanwhile", "why"),
    [
        (_amended, "changed"),
        (_document_recorded, "changed"),
        (_paid, "changed"),
        (_level_moved, "changed"),
        (_home_sold, "not_the_askers_home"),
        (_replied, "gone"),
        (_closed, "gone"),
        # Criterion 11: off while the model is called.
        (_switched_off, "level_off"),
    ],
)
@pytest.mark.parametrize("usable", [True, False])
def test_what_moved_during_the_call_throws_the_reply_away(
    portal: Portal,
    meanwhile: Callable[[Portal, UUID], None],
    why: str,
    usable: bool,
) -> None:
    """protects=criteria 11 and 12: an amendment, a payment, a sale, a
    person's reply or a switch to `off` that arrives during the call leaves
    nothing of the reply, usable or not;
    fails_when=a proposal, a reading or a stored key is left, or the run
    stops;
    no_claim=what moves after the second look is the next test's.
    """
    question_id = portal.ask()

    def answer(request: HomeownerRequest) -> Any:
        meanwhile(portal, question_id)
        # A pick that all of these but the sale would still pass.
        return picked(pets_pick()) if usable else picked()

    (done,) = portal.run(ScriptedHomeownerModel(answer), question_id)
    assert (done.state, done.why, done.called) == ("thrown_away", why, True)
    assert nothing_of(question_id)


def test_a_reply_that_was_thrown_away_is_asked_for_again(portal: Portal) -> None:
    """protects="The runner", step 3: a later pass takes the question, with
    what stands then;
    fails_when=the question is not new, or the later request holds the
    figures of before;
    no_claim=nothing more.
    """
    question_id = portal.ask("What do I owe?")

    def answer(request: HomeownerRequest) -> Any:
        portal.pay(portal.askers[0].unit_id)
        return picked(balance_pick())

    portal.run(ScriptedHomeownerModel(answer), question_id)
    assert questions_to_answer(portal.company_id) == [question_id]
    portal.run(ScriptedHomeownerModel(picked(balance_pick())), question_id)
    (proposal,) = proposals_of(question_id)
    assert proposal.payload["picks"][0]["values"] == ["$0.00", "$25.00"]


def _stubbed(monkeypatch: pytest.MonkeyPatch, code: str) -> None:
    """The agent's call ends in a refusal of that code."""

    def ends(*call: Any) -> CommandOutcome:
        assert call[0] == POST
        return CommandOutcome(
            outcome="rejected_invalid",
            result=None,
            audit_id=uuid4(),
            error_code=code,
            detail=None,
            replayed=False,
        )

    monkeypatch.setattr(runner, "execute", ends)


@pytest.mark.parametrize(
    "code",
    [
        "figure_changed",
        "replaced_source",
        "not_the_askers_home",
        "already_answered",
        "already_finished",
    ],
)
def test_an_ending_that_says_something_moved_throws_the_reply_away(
    portal: Portal, monkeypatch: pytest.MonkeyPatch, code: str
) -> None:
    """protects=criterion 12: five of the six endings that say something
    moved after the second look leave nothing;
    fails_when=one of them makes a reading;
    no_claim=the outcome is stubbed: in part one a proposal runs no handler.
    """
    question_id = portal.ask()
    _stubbed(monkeypatch, code)
    (done,) = portal.run(ScriptedHomeownerModel(picked(pets_pick())), question_id)
    assert (done.state, done.why) == ("thrown_away", code)
    assert nothing_of(question_id)


def test_off_after_the_second_look_throws_the_reply_away(
    portal: Portal, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 12, the sixth ending: `blocked_off`, through the
    command itself;
    fails_when=a reading or a proposal is left;
    no_claim=the level is set by the test between the look and the call.
    """
    question_id = portal.ask()
    real = runner._post

    def late(*handed: Any) -> Any:
        portal.set_level("off")
        return real(*handed)

    monkeypatch.setattr(runner, "_post", late)
    (done,) = portal.run(ScriptedHomeownerModel(picked(pets_pick())), question_id)
    assert (done.state, done.why) == ("thrown_away", "blocked_off")
    assert nothing_of(question_id)


@pytest.mark.parametrize(
    "code", ["false_quotation", "wrong_home", "key_reuse_mismatch"]
)
def test_any_other_ending_gives_the_question_to_a_person(
    portal: Portal, monkeypatch: pytest.MonkeyPatch, code: str
) -> None:
    """protects="The runner", step 4: an answer that is not taken for
    another reason is `blocked`, and a person has the question;
    fails_when=it is thrown away, to be asked for again without end, or the
    codes of the reply are lost;
    no_claim=the outcome is stubbed.
    """
    question_id = portal.ask()
    _stubbed(monkeypatch, code)
    given = picked(pets_pick(), codes=("request",))
    portal.run(ScriptedHomeownerModel(given), question_id)
    assert became(question_id) == ("needs_person", "blocked")
    assert the_reading(question_id).codes == ["request"]


def test_a_reading_that_came_meanwhile_rolls_the_proposal_back(
    portal: Portal, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects="The runner", step 5: a question that gained a reading keeps
    that one, and nothing of the later run;
    fails_when=a proposal no reading names is left, or the run stops;
    no_claim=the log's ending is stubbed: the lock keeps it from coming.
    """
    question_id = portal.ask()
    monkeypatch.setattr(
        asking,
        "log_reading",
        lambda *handed: CommandOutcome(
            "rejected_invalid", None, uuid4(), "already_read", None, False
        ),
    )
    (done,) = portal.run(ScriptedHomeownerModel(picked(pets_pick())), question_id)
    assert (done.state, done.why) == ("skipped", "already_read")
    assert nothing_of(question_id)


def test_an_answer_the_agent_carried_out_stops_the_run(
    portal: Portal, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 10's share: while the command is one an agent only
    proposes, a call of it that ends `executed` keeps nothing;
    fails_when=the run goes on or a reading says `answered`;
    no_claim=the outcome is stubbed: the action layer never gives it.
    """
    question_id = portal.ask()
    monkeypatch.setattr(
        runner,
        "execute",
        lambda *call: CommandOutcome(
            "executed", {"answer_id": str(uuid4())}, uuid4(), None, None, False
        ),
    )
    with pytest.raises(RunStopped, match="may only propose"):
        portal.run(ScriptedHomeownerModel(picked(pets_pick())), question_id)
    assert nothing_of(question_id)


# --- A call that brings no reply -----------------------------------------------------


@pytest.mark.parametrize(
    ("raised", "calls"),
    [
        (ModelRetryable("the API answered 529"), 3),
        (ModelNoAnswer("no answer came"), 1),
        (ModelRejected("the API refused the request", 401), 1),
    ],
)
def test_a_call_that_brings_no_reply_costs_one_question_and_stops_the_run(
    portal: Portal, raised: BaseException, calls: int
) -> None:
    """protects=criterion 12: a call that fails three times, brings no answer
    or is refused gives its question to a person, the run stops there with
    the later ones new, and the next run takes the next;
    fails_when=the question stays new and holds up the others, the run goes
    on, or it is asked about again;
    no_claim=the exit code is the command's test's.
    """
    first, second, third = (portal.ask() for _ in range(3))
    model = ScriptedHomeownerModel(raised)
    done: list[Any] = []
    with pytest.raises(RunStopped) as stopped:
        portal.run(model, first, second, third, on_answered=done.append)
    assert stopped.value.reason == str(raised)
    assert len(model.requests) == calls
    assert became(first) == ("needs_person", "call_failed")
    assert the_reading(first).sections_sent == 2
    assert [(one.question_id, one.disposition) for one in done] == [
        (first, "call_failed")
    ]
    assert questions_to_answer(portal.company_id) == [second, third]


def test_a_question_finished_while_its_call_failed_gets_no_reading(
    portal: Portal,
) -> None:
    """protects="The runner": a person's reply stands, and the run still
    stops;
    fails_when=a reading is stored for a finished question, or the run goes
    on;
    no_claim=nothing more.
    """
    question_id = portal.ask()

    def answer(request: HomeownerRequest) -> Any:
        _replied(portal, question_id)
        return ModelNoAnswer("no answer came")

    with pytest.raises(RunStopped, match="no answer came"):
        portal.run(ScriptedHomeownerModel(answer), question_id)
    assert nothing_of(question_id) and status_of(question_id) == "replied"


def test_a_run_the_guard_stops_records_nothing(portal: Portal) -> None:
    """protects="The runner": a run that stops at its spend limit leaves its
    questions new, on the staff's list;
    fails_when=a row is written for the question it stopped at;
    no_claim=the guard's own rules are its tests'.
    """
    first, second = portal.ask(), portal.ask()
    portal.run(never_called())
    model = ScriptedHomeownerModel(picked(pets_pick()), SpendError("over the limit"))
    with pytest.raises(SpendError):
        portal.run(model, first, second)
    assert became(first) == ("proposed", "usable")
    before = table_rows()
    with pytest.raises(SpendError):
        portal.run(ScriptedHomeownerModel(SpendError("over the limit")), second)
    assert table_rows() == before and AssistantReading.objects.count() == 1


def test_what_a_run_tells_of_a_question_has_no_field_for_a_text(
    portal: Portal,
) -> None:
    """protects=criterion 7's share: what the runner hands its command are
    ids and codes;
    fails_when=a field is added: say here why it can hold no text;
    no_claim=`stopped` is the client's own sentence for a failed call.
    """
    names = [one.name for one in dataclasses.fields(runner.Answered)]
    assert names == [
        "question_id",
        "state",
        "why",
        "called",
        "reading_id",
        "outcome",
        "disposition",
        "codes",
        "left_out",
        "proposal_id",
        "answer_id",
        "stopped",
    ]

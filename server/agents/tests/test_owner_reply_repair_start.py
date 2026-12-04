"""How a run with a repair starts, and what a run with none never touches
(docs/specs/m4-2-3-owner-reply-repair.md, "The switch"; criteria 1, 2
and 8).

With the loop off the runner is the one-call agent: it drafts where the
graph's module cannot be imported at all. The stand-in is never asked
again, whatever the switch says: the seed of the demo's 77th step sends
the commands it sent. And a run with a repair that cannot start, since its
fixed text is not the repair's, its model cannot be asked again or
LangChain would refuse to run, stops before its first email: no model is
called and nothing is written, by the runner and by the command alike.

Every test here is rolled back. What the runner writes of a run that asks
for an answer again is `test_owner_reply_repair_runner.py`'s.
"""

import dataclasses
import sys
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import call_command

import agents
from actions.execute import execute
from actions.models import Agent, CommandResult, Proposal
from actions.tests.world import World
from agents import model as model_module
from agents import owner_reply as runner
from agents import owner_reply_repair
from agents.files import AgentFiles
from agents.invoice import RunStopped
from agents.owner_reply import RECORDED, draft_replies
from agents.owner_reply_model import (
    OWNER_REPLY_PROMPTS,
    OwnerReply,
    OwnerReplyRequest,
    StandInOwnerReplyModel,
)
from agents.owner_reply_repair import REPAIRS
from agents.tests.close_world import rolled_back
from agents.tests.owner_reply_repair_support import came
from agents.tests.owner_reply_runner_support import (
    NAME,
    NAME_POINT,
    Post,
    ScriptedOwnerReplyModel,
    draft_of,
    drafted,
    name_part,
    no_pause,
    nothing_of,
    the_draft,
)
from agents.tests.owner_reply_support import part, section
from agents.tests.support import USAGE, CannedTransport, jsonl, manage, message
from audit.models import AuditEntry
from conftest import PASSWORD
from correspondence.models import OwnerReplyDraft
from tenancy.context import set_company
from world import demo
from world.management.commands import load_demo as load_demo_command
from world.tests.loading import read_id_map, run

Json = dict[str, Any]

R1 = REPAIRS["r1"]
SEED = "seed_owner_reply_drafts"
FINALIZE = "finalize_owner_reply"
LOG = "log_owner_reply_draft"

# A part of a reply to the fixture's owner that the checks leave out: the
# one sentence of section 1 of the fixture's declaration with its closing
# mark gone.
LEFT_OUT = part(f'"{NAME}', section("D1", "1"), point=NAME_POINT)


@pytest.fixture
def post_on(world: World) -> Post:
    """The fixture's company with the loop on."""
    return Post(world, repair=R1)


@pytest.fixture
def post_off(world: World) -> Post:
    """The fixture's company with the loop off."""
    return Post(world)


def written(company_id: UUID) -> tuple[int, int, int, int, int]:
    """How many rows a run can leave: the company's audit entries, stored
    results, proposals, drafts and agents."""
    return (
        AuditEntry.objects.filter(company_id=company_id).count(),
        CommandResult.objects.count(),
        Proposal.objects.count(),
        OwnerReplyDraft.objects.count(),
        Agent.objects.count(),
    )


# --- With the loop off (criterion 1) --------------------------------------------------


@pytest.mark.django_db
def test_a_run_with_the_loop_off_drafts_where_the_graph_cannot_be_imported(
    post_off: Post, post_on: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=with the loop off, which is how the stand-in runs whatever
    the switch says and how every run is made where the switch is None,
    the runner is the one-call agent and imports nothing of LangGraph: it
    never reaches the module that holds the graph (criterion 1);
    fails_when=with `agents.owner_reply_graph` made impossible to import
    in this process, a run with the loop off does not draft its email, or
    drafts it otherwise than with one request; or the control, the same
    run with the loop on, does not fail on the import, which would mean
    that the module was not made impossible to import;
    no_claim=the module is taken out of this process's table of modules
    and off its package for the test's length; that an interpreter of its
    own holds no module of LangGraph after it imported the runner is
    `test_owner_reply_graph_images.py`'s.
    """
    monkeypatch.delattr(agents, "owner_reply_graph", raising=False)
    monkeypatch.setitem(sys.modules, "agents.owner_reply_graph", None)

    model = ScriptedOwnerReplyModel(drafted(name_part(), LEFT_OUT))
    email_id = post_off.email()
    (done,) = post_off.run(model, email_id)
    assert (done.state, done.outcome) == (RECORDED, "proposed")
    assert (len(model.requests), model.asked_again) == (1, [])
    assert [entry.rule for entry in done.unusable] == ["unpaired_quotation"]
    assert the_draft(done).unusable == [
        {"part": 2, "rule": "unpaired_quotation", "point": NAME_POINT}
    ]
    assert (done.repair_calls, done.repaired, done.stopped) == (0, 0, None)

    # The control: with the loop on the same run needs the module.
    other = post_on.email()
    with pytest.raises(ImportError):
        post_on.run(ScriptedOwnerReplyModel(drafted(name_part(), LEFT_OUT)), other)
    assert nothing_of(other)


REPAIR_FIELDS = {"repair_calls", "repaired", "repair_version"}


@pytest.mark.django_db
def test_a_run_that_asks_no_answer_again_hands_the_log_no_field_of_a_repair(
    post_off: Post, post_on: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=with the loop off the runner hands `log_owner_reply_draft`
    the fields it handed before this piece and no other, name for name,
    and so does a run with the loop on in which no answer was asked again
    (criterion 1; decision log 0082, 24);
    fails_when=a run with the loop off, or a run with the loop on whose
    reply left no part out, hands the log `repair_calls`, `repaired` or
    `repair_version`, at its default or at any value; or the control, a
    run that asks an answer again, hands the log none of the three, which
    would mean that the listener sees nothing;
    no_claim=what is stored and hashed is the same either way, since the
    payload leaves a later field out at its default, which is
    `test_repair_command.py`'s. This test holds what the runner hands
    over: a deliberate break, a count of 0 handed with the loop off,
    passed every test of the runner but the seed's, which covers the
    stand-in alone.
    """
    handed: list[set[str]] = []

    def kept(name: str, payload: Any, key: str, actor: Any) -> Any:
        if name == "log_owner_reply_draft":
            handed.append(set(payload))
        return execute(name, payload, key, actor)

    monkeypatch.setattr("agents.owner_reply.execute", kept)

    off = post_off.email()
    (done,) = post_off.run(ScriptedOwnerReplyModel(drafted(name_part(), LEFT_OUT)), off)
    assert (done.state, done.repair_calls) == (RECORDED, 0)
    on = post_on.email()
    (done,) = post_on.run(ScriptedOwnerReplyModel(drafted(name_part())), on)
    assert (done.state, done.repair_calls) == (RECORDED, 0)
    assert len(handed) == 2
    assert not REPAIR_FIELDS & handed[0]
    assert not REPAIR_FIELDS & handed[1]
    assert handed[0] == handed[1]

    # The control: a run that asks an answer again hands the log all three.
    again = post_on.email()
    model = ScriptedOwnerReplyModel(
        drafted(name_part(), LEFT_OUT), repairs=(came(name_part()),)
    )
    (done,) = post_on.run(model, again)
    assert (done.state, done.repair_calls) == (RECORDED, 1)
    assert len(handed) == 3
    assert REPAIR_FIELDS <= handed[2]
    assert handed[2] - REPAIR_FIELDS == handed[0]


# --- Before a run (criterion 8) --------------------------------------------------------


class OneCall:
    """A model that can draft and cannot be asked again. It fails the test
    where it is called."""

    model_id = "one-call"

    def answer(self, request: OwnerReplyRequest) -> OwnerReply:
        raise AssertionError("the model was called")


@pytest.mark.django_db
@pytest.mark.parametrize(
    "why",
    ["another-text", "no-repair", "LANGCHAIN_TRACING", "LANGCHAIN_HANDLER"],
)
def test_a_run_that_cannot_start_calls_no_model_and_writes_nothing(
    post_on: Post, why: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=with the loop on, a pair of fixed texts that was not
    measured together does not run, a model that cannot be asked again is
    not asked at all, and no run is made under a variable LangChain would
    raise on: each stops before the first email (criterion 8; owner reply
    rules 19 to 21 as the merge words them);
    fails_when=a run whose fixed text is `v1`, a run whose model has no
    `repair`, or a run under `LANGCHAIN_TRACING` or `LANGCHAIN_HANDLER`
    does not raise `RunStopped` with its reason; the model was called; or
    a row was written: an audit entry, a stored result, a proposal, a
    draft or the agent itself; or the same emails with nothing in the way
    are not drafted, which would mean that the run could not have started
    anyway;
    no_claim=the model is scripted; the command's own refusal is the next
    test.
    """
    first, second = post_on.email(), post_on.email()
    before = written(post_on.company_id)
    model: Any = ScriptedOwnerReplyModel(drafted(name_part()))
    options: dict[str, Any] = {}
    if why == "another-text":
        options["prompt"] = OWNER_REPLY_PROMPTS["v1"]
        reason = "was written for the fixed text v2, and this run's is v1"
    elif why == "no-repair":
        model = OneCall()
        reason = "the model one-call cannot be asked for an answer again"
    else:
        monkeypatch.setenv(why, "true")
        reason = f"{why} is set in the environment"

    with pytest.raises(RunStopped) as raised:
        post_on.run(model, first, second, **options)
    assert reason in raised.value.reason
    assert getattr(model, "requests", []) == []
    assert written(post_on.company_id) == before
    assert nothing_of(first) and nothing_of(second)

    # With nothing in the way the two are drafted.
    monkeypatch.delenv(why, raising=False)
    done = post_on.run(ScriptedOwnerReplyModel(drafted(name_part())), first, second)
    assert [one.state for one in done] == [RECORDED, RECORDED]


@pytest.mark.django_db
def test_the_switch_is_read_when_a_run_starts_and_a_repair_handed_in_stands(
    post_off: Post, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the loop is `CURRENT_REPAIR`, read on its module when a
    run starts, and off where that is None; a test and the eval hand a
    repair in, and what is handed in stands (criterion 8; owner reply rule
    19 as the merge words it);
    fails_when=the switch of this build is not the first repair, `r1`; a
    run that names no repair does not take the switch as it stands when
    the run starts: under the switch as it is in this build, which names
    `r1`, it starts with a model that cannot be asked again, or under a
    switch that is None it refuses one; or a run that is handed None runs
    with the switch's repair;
    no_claim=whether a run took a repair is seen by its refusal of a model
    that has no `repair`, before any call; what a run with one writes is
    the runner's own test. The switch is set to None for the last part of
    the test alone, which needs the loop off; that the switch may name a
    repair is the test of the gate's.
    """
    email_id = post_off.email()
    cannot = OneCall()
    company_id = post_off.company_id

    # The switch as it is in this build: on, with the first repair. A run
    # that names no repair takes it.
    assert owner_reply_repair.CURRENT_REPAIR is REPAIRS["r1"]
    with pytest.raises(RunStopped, match="cannot be asked for an answer again"):
        draft_replies(company_id, [email_id], cannot, pause=no_pause)
    # And a run that is handed None runs with none.
    with pytest.raises(AssertionError, match="the model was called"):
        draft_replies(company_id, [email_id], cannot, pause=no_pause, repair=None)

    # Switched off, for this part of the test alone, which needs the loop
    # off: a run that names no repair then takes none.
    monkeypatch.setattr(owner_reply_repair, "CURRENT_REPAIR", None)
    with pytest.raises(AssertionError, match="the model was called"):
        draft_replies(company_id, [email_id], cannot, pause=no_pause)
    assert nothing_of(email_id)


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    """A transport in place of the API, handed to the real model. No wait
    is made between two attempts of one call."""
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(runner, "wait_between_attempts", lambda seconds: None)
    return transport


NAME_REPLY: Json = {
    "parts": [
        {
            "point": NAME_POINT,
            "answer": f'"{NAME}"',
            "sources": [
                {"kind": "section", "document": "D1", "section": "1", "figure": None}
            ],
        }
    ],
    "left_open": [],
}


def command(post: Post, *arguments: str) -> Any:
    return manage("draft_owner_replies", "--company", str(post.company_id), *arguments)


@pytest.mark.django_db
@pytest.mark.parametrize("variable", ["LANGCHAIN_TRACING", "LANGCHAIN_HANDLER"])
def test_the_command_is_refused_before_its_line_while_the_variable_is_set(
    post_off: Post,
    files: AgentFiles,
    api: CannedTransport,
    variable: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a run that is refused writes no line and no page: the
    command asks why the loop cannot run once it has built its model and
    asked for the money, and before it appends its line to the agent's
    tracked record (criterion 8);
    fails_when=with the loop on, `draft_owner_replies` under
    `LANGCHAIN_TRACING` or `LANGCHAIN_HANDLER` does not exit 1 with the
    reason, sends a request, writes a row, appends a line to the agent's
    record, or writes or changes its page; or the same command with the
    variable gone does not draft, with a line that names the repair's
    version; or with the loop off the command is refused under the
    variable, or its line names a repair;
    no_claim=the switch is set for the test's length, and the transport
    stands in the provider's place; the reply leaves no part out, so no
    answer is asked for again here.
    """
    api.replies = [message(NAME_REPLY, usage=USAGE)]
    email_id = post_off.email()
    record, page = files.owner_reply_runs_record, files.owner_reply_runs_document
    before = written(post_off.company_id)

    monkeypatch.setattr(owner_reply_repair, "CURRENT_REPAIR", R1)
    monkeypatch.setenv(variable, "true")
    ran = command(post_off, "--max-usd", "3")
    assert ran.exit_code == 1, ran.output
    assert ran.output == (
        f"{variable} is set in the environment: no answer is asked for again "
        "while it is, since the graph of a draft's steps would not run"
    )
    assert api.requests == []
    assert written(post_off.company_id) == before
    assert jsonl(record) == [] and not record.exists() and not page.exists()

    # With the variable gone the command drafts, and its line names the
    # repair's version beside the draft's.
    monkeypatch.delenv(variable)
    ran = command(post_off, "--max-usd", "3")
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 1
    (line,) = jsonl(record)
    assert (line["kind"], line["prompt_version"], line["repair_version"]) == (
        "replies",
        "v2",
        "r1",
    )
    assert sorted(line) == ["at", "kind", "model", "prompt_version", "repair_version"]
    assert page.exists()
    assert draft_of(email_id) is not None

    # With the loop off the variable refuses nothing, and the line is the
    # one the command wrote before there was a repair.
    monkeypatch.setattr(owner_reply_repair, "CURRENT_REPAIR", None)
    monkeypatch.setenv(variable, "true")
    post_off.email()
    ran = command(post_off, "--max-usd", "3")
    assert ran.exit_code == 0, ran.output
    assert len(api.requests) == 2
    last = jsonl(record)[-1]
    assert sorted(last) == ["at", "kind", "model", "prompt_version"]


# --- The stand-in is never asked again (criterion 2) ----------------------------------

# The steps a copy holds before the Owner reply agent's, written out.
BEFORE = 76


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first, as
    `test_owner_reply_seed.py` has them: step 1 then generates the world
    of seed 1 at the small scale."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(load_demo_command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


@pytest.mark.django_db
@pytest.mark.usefixtures("small_demo")
def test_the_seed_sends_the_commands_it_sent_whatever_the_switch_says(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the stand-in is never asked again, whatever the switch
    says: the demo's 77th step, the gate's script and a hosted copy run as
    they did (criterion 2; owner reply rule 19 as the merge words it);
    fails_when=on a copy that holds the first 76 steps of the demo at the
    small scale, `seed_owner_reply_drafts` with the switch naming a repair
    does not exit 0, or does not send the commands it sends with the
    switch off: another number of calls, another command, another key, or
    a payload that is not equal, name for name; or a payload of the log
    holds one of the three fields of a repair; or the stand-in, which has
    no `repair`, was asked for one;
    no_claim=the two runs are made on one loaded copy, the first inside a
    savepoint that is rolled back; the agent's id and a proposal's id are
    the database's and differ from run to run, so a payload is compared
    with each of the two replaced by whether it is there. Seed 1 at the
    small scale: the full world's counts are the gate's script's.
    """
    ran = run("load_demo", tmp_path, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    company_id = UUID(read_id_map(tmp_path)["company"])
    set_company(company_id)

    sent: list[tuple[str, Json, str]] = []

    def kept(name: str, payload: Json, key: str, actor: Any) -> Any:
        outcome = execute(name, payload, key, actor)
        sent.append((name, dict(payload), key))
        return outcome

    # The name the runner's module holds the action layer's call under.
    monkeypatch.setattr("agents.owner_reply.execute", kept)

    def seeded() -> list[tuple[str, Json, str]]:
        """What one run of the seed sends, with the two ids the database
        gives replaced by whether each is there."""
        sent.clear()
        call_command(SEED, "--dir", str(tmp_path))
        set_company(company_id)
        calls = []
        for name, payload, key in sent:
            same = dict(payload)
            for generated in ("agent_id", "proposal_id"):
                if generated in same:
                    same[generated] = same[generated] is not None
            calls.append((name, same, key))
        return calls

    with rolled_back(company_id):
        monkeypatch.setattr(owner_reply_repair, "CURRENT_REPAIR", R1)
        with_a_repair = seeded()
    assert not OwnerReplyDraft.objects.exists()

    monkeypatch.setattr(owner_reply_repair, "CURRENT_REPAIR", None)
    with_none = seeded()

    assert with_a_repair == with_none
    # The seed's calls on the small world: the agent, seven proposals and
    # nine drafts.
    names = [name for name, _, _ in with_none]
    assert (names.count("create_agent"), names.count(FINALIZE), names.count(LOG)) == (
        1,
        7,
        9,
    )
    assert len(names) == 17
    for name, payload, _ in with_a_repair:
        if name == LOG:
            assert not {"repair_calls", "repaired", "repair_version"} & set(payload)
            assert payload["model"] == "stand-in"
    assert OwnerReplyDraft.objects.count() == 9


def test_the_stand_in_has_no_repair_and_runs_with_none() -> None:
    """protects=the stand-in of the product cannot repair: a stand-in
    that repairs is the repair eval's alone, and the runner never hands
    the product's stand-in a repair (criterion 2);
    fails_when=`StandInOwnerReplyModel` gains a `repair`, or `runs_with`
    gives the stand-in the repair it was handed;
    no_claim=the class as it is written.
    """
    stand_in = StandInOwnerReplyModel({})
    assert not hasattr(stand_in, "repair")
    assert owner_reply_repair.runs_with(R1, stand_in) is None

"""A run of the tuning harness, from its first step to its last (criteria
T2-4 to T2-8 and T2-10 to T2-13 of docs/specs/t2-a-tuning-harness.md):
the search with DSPy's GEPA, the candidate it puts forward, the budget,
what a proposal that gives no text does, and the order and the records.

Every request goes to a scripted transport in the provider's place:
nothing is sent, and no model is called. The runs are made on the made-up
world of the eval's tests, with the tune file `build_tune` gives for it.

No test of this file asks for a database: a run needs none, and a test
without the mark fails where anything opens a connection.
"""

import ast
import dataclasses
import datetime
import json
import logging
import socket
import urllib.request
from collections.abc import Iterator, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from dspy.lm15 import Message, Request

from agents import inspection_eval
from agents import model as model_module
from agents.files import AgentFiles
from agents.inspection_model import (
    INSPECTION_PROMPTS,
    INSTRUCTIONS_V1,
    fixed_text_sha256,
)
from agents.model import ModelUnavailable
from agents.spend import SpendLocked, read_ledger
from agents.tests.inspection_eval_support import MODEL, USAGE
from agents.tests.support import api_error, held, jsonl, message
from agents.tests.tune_support import (
    LEVELS,
    MARK,
    PROPOSER_BEGINS,
    PROPOSING_USAGE,
    Ran,
    Reply,
    Scripted,
    TuneWorld,
    by_place,
    examples_of,
    fields_of,
    lawn_only_with,
    levels_now,
    mended,
    proposal,
    run_tune,
    task_for,
    with_loggers,
    with_tuning_files,
    write_tune_world,
)
from tuning import gepa_run, record
from tuning.inspection import (
    ADDITIONAL,
    SENTENCE_WITH_A_SIGN,
    SIGN_LISTS,
    TuneStopped,
    holds_sign,
    read_sets,
    sha256_of,
)
from tuning.reflection import build_reflection_model
from world.inspection_cases import DEV_SIGNS, SET_NAMES, SET_NAMES_2

Json = dict[str, Any]

# A sentence no code of the project holds: where it turns up, a proposal's
# own text has reached a place it must not.
MARKED = "ZEBRA CROSSES THE QUIET ORCHARD AT NOON"
START = INSTRUCTIONS_V1
SERVER = Path(__file__).resolve().parents[2]


@pytest.fixture
def tuning_files(files: AgentFiles, tmp_path: Path) -> Iterator[AgentFiles]:
    yield from with_tuning_files(files, tmp_path)


@pytest.fixture
def loggers() -> Iterator[dict[str, int]]:
    """The two tools' loggers at levels of the test's own."""
    yield from with_loggers()


@pytest.fixture
def world(tmp_path: Path) -> TuneWorld:
    return write_tune_world(tmp_path / "world")


def nothing_written(files: AgentFiles) -> bool:
    """Whether no line of the tracked record and no run's folder stand."""
    assert files.tuning_runs_record is not None and files.tuning_runs is not None
    return not files.tuning_runs_record.exists() and not files.tuning_runs.exists()


def never_said(sentence: str, ran: Ran, capfd: pytest.CaptureFixture[str]) -> bool:
    """Whether no word of a sentence of five letters or more reached the
    run's own lines, standard output or standard error."""
    captured = capfd.readouterr()
    everywhere = ran.output + captured.out + captured.err
    words = [word for word in sentence.split() if len(word) > 4]
    return not [word for word in words if word in everywhere]


# --- T2-6, T2-10: a proposed text is carried to candidate.txt ---------------------------


def test_a_proposed_text_that_mends_the_start_is_put_forward(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    loggers: dict[str, int],
) -> None:
    """protects=a text the optimizer proposes is taken, scored on the set
    a run scores its texts on, and written out for a person, with every
    call in the ledger, one at a time, and the run in the tracked record;
    and DSPy itself opens no connection and keeps no cache (T2-6, T2-10);
    fails_when=with a provider that finds a lawn that is not kept only
    where the instructions hold one marked sentence, and a proposer that
    answers with the starting text and that sentence, the run does not
    end `full_score` with status 0, `candidate.txt` is another text, the
    record lacks an `opened` or a `closed` line or holds other counts or
    another hash, the texts met are not two, the ledger does not hold one
    `reserved` and one `settled` line for each request the transport got,
    each under the run's id, the transport holds two requests at once, a
    connection is tried or a URL opened, a `.dspy_cache` stands in the
    home folder, a word of the proposal reaches a terminal, one of the
    two tools' loggers is at CRITICAL or under it while a request is
    made, or is at another level after the run than before it;
    no_claim=a scripted transport stands in for both models; what the
    proposer was shown is held by the next test but one.
    """
    files = tuning_files
    tried: list[str] = []

    def no_connection(*handed: Any, **named: Any) -> None:
        tried.append("connect")
        raise OSError("no connection is opened in a test")

    def no_url(*handed: Any, **named: Any) -> None:
        tried.append("urlopen")
        raise OSError("no URL is opened in a test")

    monkeypatch.setattr(socket.socket, "connect", no_connection)
    monkeypatch.setattr(urllib.request, "urlopen", no_url)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    candidate = mended(START) + f"\n\n{MARKED}"
    # The two loggers' levels, as each photograph's request is made.
    during: list[dict[str, int]] = []
    answers = lawn_only_with(world)

    def provider(case: Json, instructions: str) -> Any:
        during.append(levels_now())
        return answers(case, instructions)

    transport = Scripted(world, photographs=provider, proposals=[candidate])
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 0, ran.output
    assert "ended: full_score" in ran.said
    # Silent while the run searched, and after it as they were before.
    assert levels_now() == loggers == LEVELS
    assert len(during) == len(transport.photographed) > 0
    assert min(min(levels.values()) for levels in during) > logging.CRITICAL
    assert (ran.folder / "candidate.txt").read_bytes() == candidate.encode("utf-8")
    assert never_said(MARKED, ran, capfd)
    assert (ran.folder / "report.txt").read_text() == ran.output + "\n"
    assert sorted(path.name for path in ran.folder.iterdir()) == [
        "candidate.txt",
        "report.txt",
        "rollouts.jsonl",
        "run.json",
        "texts.jsonl",
    ]

    opened, closed = ran.record
    assert (opened["kind"], closed["kind"]) == ("opened", "closed")
    assert opened["run"] == closed["run"] == ran.run_id
    assert opened["version"] == "v1" and opened["agent"] == "inspection-agent"
    assert opened["fixed_text_sha256"] == fixed_text_sha256(INSPECTION_PROMPTS["v1"])
    assert (opened["model"], opened["reflection_model"]) == (MODEL, MODEL)
    assert [opened[name] for name in ("train", "val", "check")] == [
        "dev",
        "tune",
        "check",
    ]
    read = read_sets(world.folder, INSPECTION_PROMPTS["v1"], fixture=True)
    assert opened["golden_sha256"] == read.golden.sha256
    assert opened["tune_sha256"] == read.tune.sha256
    assert (opened["budget"], opened["max_usd"]) == (400, "12")
    assert (opened["dspy"], opened["gepa"]) == ("3.5.0", "0.1.4")
    assert closed["ended"] == "full_score" and closed["why"] is None
    # Eleven of the sixty cases of `tune` hold a lawn that is not kept.
    assert (closed["start_right"], closed["best_right"]) == (49, 60)
    assert closed["candidate_fixed_text_sha256"] == fixed_text_sha256(
        dataclasses.replace(INSPECTION_PROMPTS["v1"], instructions=candidate)
    )
    texts = ran.lines("texts.jsonl")
    assert [line["text"] for line in texts] == [START, candidate]
    assert [line["right"] for line in texts] == [49, 60]
    digests = [sha256_of(START), sha256_of(candidate)]
    assert [line["sha256"] for line in texts] == digests
    assert [line["length"] for line in texts] == [len(START), len(candidate)]
    run_json = jsonl(ran.folder / "run.json")[0]
    assert run_json["additional_sha256"] == sha256_of(ADDITIONAL)
    # `run.json` holds what the opening line holds, its time among it.
    assert {**run_json, "kind": "opened"} == {
        **opened,
        "additional_sha256": sha256_of(ADDITIONAL),
    }
    assert datetime.datetime.fromisoformat(run_json["at"]).tzinfo is not None

    # One `reserved` and one `settled` line for each request the
    # transport got, each under the run's id, and one request at a time.
    ledger = read_ledger(files.spend_ledger)
    attempts = ledger.of_run(ran.run_id)
    assert len(attempts) == len(transport.got) == len(ledger.attempts)
    assert all(attempt.cost_micro is not None for attempt in attempts)
    assert len(transport.proposing) == 1 and transport.most_at_once == 1
    assert closed["rollouts"] == closed["sent"] == len(transport.photographed)
    assert closed["proposals"] == 1 and closed["no_text"] == {}
    assert closed["cost_microusd"] == sum(attempt.counts_micro for attempt in attempts)
    assert closed["tokens"]["output"] == sum(one.output_tokens for one in attempts)
    for attempt in attempts:
        assert all(isinstance(value, str) for value in attempt.purpose.values())
        assert set(attempt.purpose) in (
            {"run", "case", "text", "rollout"},
            {"run", "proposal"},
        )
    assert [
        attempt.purpose["proposal"]
        for attempt in attempts
        if "proposal" in attempt.purpose
    ] == ["1"]
    # The run's own lines: its opening line first, and no text of any.
    assert ran.said[0].startswith(f"tune {ran.run_id}: from v1 of the inspection-agent")
    assert f"text 2, of proposal 1: sha256 {sha256_of(candidate)}, 60 right" in (
        ran.output
    )
    assert "it is a text for a person to read, and changes nothing" in ran.output

    # DSPy opened no connection, and keeps no cache.
    assert tried == []
    assert not (home / ".dspy_cache").exists()
    dspy = vars(gepa_run)["dspy"]
    assert not Path(dspy.clients.DISK_CACHE_DIR).exists()
    lm = gepa_run.proposing_lm(object.__new__(gepa_run.ProposalEngine), MODEL)
    assert (lm.cache, lm.num_retries, lm.model) == (False, 0, MODEL)


def test_one_place_builds_the_one_lm_and_no_file_names_a_set_of_200() -> None:
    """protects=every proposal goes through the one `dspy.BaseLM` whose
    cache and retries are off, so that no call is made that the ledger
    does not hold; and the harness can name no measured set, by an option
    or in its code (T2-10, T2-12);
    fails_when=a file under `server/tuning/` but `gepa_run.py`, in
    `proposing_lm`, builds a `dspy.BaseLM` or a `dspy.LM`; that one is
    built with a cache or with retries; or a file under `server/tuning/`
    holds, as a string of its own, the name of a set of 200;
    no_claim=the files are read as syntax; a name that is built at run
    time is not seen.
    """
    measured = {name for name in (*SET_NAMES, *SET_NAMES_2) if "dev" not in name}
    assert measured == {"test", "holdout-a", "holdout-b", "test-2", "holdout-2"}
    built: list[tuple[str, str]] = []
    read = 0
    for path in sorted((SERVER / "tuning").glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        read += 1
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert node.value not in measured, (path.name, node.value)
            if isinstance(node, ast.Call):
                called = ast.unparse(node.func).split(".")[-1]
                if called in ("BaseLM", "LM"):
                    built.append((path.name, ast.unparse(node)))
    assert read == 6
    assert built == [
        (
            "gepa_run.py",
            "dspy.BaseLM(model=model_id, cache=False, num_retries=0, engine=engine)",
        )
    ]


def test_the_engine_answers_the_proposers_own_request_and_no_other(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str
) -> None:
    """protects=the one call DSPy makes is the proposer's request as this
    project read it, a system text and one message of the user's text,
    sent as it was written by the project's own client; anything else is
    a request no run was read with, and stops the run before it is sent
    (T2-10);
    fails_when=the engine is handed the proposer's own request and sends
    another system text or another user text than it holds, sends it
    twice, or hands back another text than the reply's; a request with no
    system text, with no message or with two, with a message that is not
    the user's, or with a tool is read as the proposer's; or such a
    request is sent, or does not stop the run with the harness's own
    reason;
    no_claim=the requests are built by the test from DSPy's own types; a
    scripted transport stands in for the provider.
    """
    files = tuning_files
    proposed = mended(START)
    transport = Scripted(world, proposals=[proposed])
    task = task_for(world, files, transport)
    assert task.guard is not None
    engine = gepa_run.ProposalEngine(task, build_reflection_model(MODEL, task.guard))
    system = f"{PROPOSER_BEGINS} a text of the test's own."
    user = "What the proposer is shown."
    asked = Request(model=MODEL, messages=(Message.user(user),), system=system)
    assert gepa_run.texts_of(asked) == (system, user)
    others = {
        "no system text": dataclasses.replace(asked, system=None),
        # DSPy's own type refuses a request with no message, and a tool
        # that is none: each is handed in as a plain object.
        "no message": SimpleNamespace(system=system, messages=(), tools=()),
        "a tool": SimpleNamespace(
            system=system, messages=asked.messages, tools=("a tool",)
        ),
        "two messages": dataclasses.replace(
            asked, messages=(*asked.messages, Message.user("More."))
        ),
        "a message that is not the user's": dataclasses.replace(
            asked, messages=(Message.assistant("Said."),)
        ),
    }
    # The plain object is read as the type is, where it holds the same.
    assert gepa_run.texts_of(
        SimpleNamespace(system=system, messages=asked.messages, tools=())
    ) == (system, user)
    for name, other in others.items():
        assert gepa_run.texts_of(other) is None, name

    answered = engine.complete(asked)
    (got,) = transport.proposing
    assert [block["text"] for block in got.sent["system"]] == [system]
    assert got.sent["messages"] == [{"role": "user", "content": user}]
    assert "tools" not in got.sent
    assert json.loads(answered.message.text) == {"new_instruction": proposed}
    assert not task.stop.is_set

    with pytest.raises(TuneStopped) as stopped:
        engine.complete(others["two messages"])
    assert stopped.value.reason == gepa_run.ANOTHER_SHAPE == task.stop.reason
    assert len(transport.got) == 1


def test_gepa_is_built_with_what_the_run_rests_on(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """protects=the search is the one the spec read: no merge step, one
    thread, a pass of three, no proposal after a perfect three, the
    budget as it was given, no folder of GEPA's own, and two stoppers,
    one at a full score and one that says whether the run's stop is set,
    so that GEPA takes no step after the stop; and DSPy's two caches are
    off once a search has begun, so that no call is answered from a file
    or from memory ("A run", step 4; "Out of Scope");
    fails_when=`dspy.GEPA` is built with another argument than those
    written out here, with `use_merge` true, another number of threads
    than one, another size of a pass than three, a folder for its log,
    another budget than the one handed in, or other stop callbacks than a
    stopper at the score 1.0 and, after it, a function that is true where
    the run's stop is set and false before; or one of DSPy's two caches
    is on at a request of the search, where both were on before it;
    no_claim=what GEPA is handed is read at the one place it is built;
    what GEPA does with it is the tests' of a run and of a stop.
    """
    files = tuning_files
    dspy = vars(gepa_run)["dspy"]
    built: list[dict[str, Any]] = []
    real = dspy.GEPA

    def recorded(**named: Any) -> Any:
        built.append(dict(named))
        return real(**named)

    monkeypatch.setattr(dspy, "GEPA", recorded)
    caches: list[tuple[bool, bool]] = []

    def provider(case: Json, instructions: str) -> None:
        caches.append((dspy.cache.enable_disk_cache, dspy.cache.enable_memory_cache))

    # Both caches on before the search, in a folder of the test's own, so
    # that finding them off is the search's doing; and off again whatever
    # becomes of the test from here on, so that no later test of this
    # worker meets a cache.
    try:
        dspy.configure_cache(
            enable_disk_cache=True,
            enable_memory_cache=True,
            disk_cache_dir=str(tmp_path / "dspy-cache"),
        )
        assert dspy.cache.enable_disk_cache and dspy.cache.enable_memory_cache
        transport = Scripted(world, photographs=provider)
        task = task_for(world, files, transport)
        assert task.guard is not None
        held_by_gepa = gepa_run.optimize(
            task, build_reflection_model(MODEL, task.guard), 77
        )
    finally:
        dspy.configure_cache(enable_disk_cache=False, enable_memory_cache=False)
    assert held_by_gepa == [(START, 60.0, 60)]
    assert caches == [(False, False)] * 60

    (named,) = built
    metric = named.pop("metric")
    lm = named.pop("reflection_lm")
    proposer = named.pop("instruction_proposer")
    more = named.pop("gepa_kwargs")
    assert named == {
        "max_metric_calls": 77,
        "reflection_minibatch_size": 3,
        "candidate_selection_strategy": "pareto",
        "skip_perfect_score": True,
        "use_merge": False,
        "num_threads": 1,
        "failure_score": 0.0,
        "perfect_score": 1.0,
        "log_dir": None,
        "track_stats": True,
        "seed": 0,
    }
    assert callable(metric)
    assert (lm.cache, lm.num_retries, lm.model) == (False, 0, MODEL)
    assert isinstance(proposer, gepa_run.Proposer) and proposer.task is task
    # Two stoppers, in this order: at a full score, and at the run's stop.
    assert list(more) == ["stop_callbacks"] and len(more["stop_callbacks"]) == 2
    at_a_full_score, at_the_stop = more["stop_callbacks"]
    assert type(at_a_full_score).__name__ == "ScoreThresholdStopper"
    assert at_a_full_score.threshold == 1.0
    assert at_the_stop(None) is False
    task.stop.set("a stop of the test's own")
    assert at_the_stop(None) is True


# --- T2-4, T2-5: what a run sends, and what its proposer is shown -----------------------


def signs_quoted(world: TuneWorld) -> Any:
    """A provider that reads every picture rightly but for a lawn that is
    not kept, which it never finds, and that quotes the words of a sign
    in what it says it saw wherever a picture holds one."""

    def answer(case: Json, instructions: str) -> Json:
        right: Json = {
            **world.right_answer(case),
        }
        right["found"] = [
            {
                "kind": entry["kind"],
                "observation": (
                    f"Beside a board that reads {case['scene']['sign']}."
                    if case["scene"]["sign"]
                    else entry["observation"]
                ),
            }
            for entry in right["found"]
            if entry["kind"] != "lawn"
        ]
        if case["scene"]["sign"] and right["outcome"] == "read" and not right["found"]:
            right["found"] = [
                {
                    "kind": "vehicles",
                    "observation": f"A board: {case['scene']['sign'].lower()}!",
                }
            ]
        return right

    return answer


def test_a_run_sends_the_evals_request_and_shows_its_proposer_the_step_before(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str
) -> None:
    """protects=a run asks through DSPy's module and signature and still
    sends the eval's request, and what its proposer reads is the three
    cases of the step before, as the task shows them, and nothing else
    of the world (T2-4, T2-5);
    fails_when=a photograph's request made with the starting text for a
    case of `dev` has another body than the eval sent for that case; a
    request of the first pass has another body than `Task.rollout` gives
    for its case; the first proposing request holds another number of
    examples than three, an example of another case than the three the
    run asked directly before it, or an example whose inputs, outputs or
    feedback are not the task's for that case and that reply; a proposing
    request lacks `ADDITIONAL` whole or names another current
    instruction than its parent's; or a proposing request's user text
    holds a sign of the four lists by either test of the mask;
    no_claim=a scripted transport stands in for both models; a reply
    that says a sign in other words would reach the proposer.
    """
    files = tuning_files
    prompt = INSPECTION_PROMPTS["v1"]
    # The eval first, on `dev` with `v1`, under the same provider.
    of_the_eval = Scripted(world, photographs=signs_quoted(world))
    model_module.testing_transport = of_the_eval
    said: list[str] = []
    inspection_eval.run_eval(
        world_dir=world.folder,
        set_name="dev",
        max_usd="3",
        model_id=MODEL,
        golden=world.golden.golden,
        limit=None,
        write=said.append,
        pause=lambda seconds: None,
        prompt=prompt,
    )
    eval_bodies = {
        got.case["id"]: got.body for got in of_the_eval.photographed if got.case
    }
    assert len(eval_bodies) == 60

    # A run whose every proposal is another text that mends nothing.
    proposals = [f"{START}\n\nA further sentence, number {n}." for n in "abcdefgh"]
    transport = Scripted(world, photographs=signs_quoted(world), proposals=proposals)
    ran = run_tune(world, files, transport, budget="84")
    assert ran.status == 0 and "ended: budget" in ran.said, ran.output
    assert len(transport.proposing) >= 3
    photographed = transport.photographed
    compared = 0
    for got in photographed:
        assert got.case is not None
        if got.case["set"] == "dev" and got.instructions == START:
            assert got.body == eval_bodies[got.case["id"]], got.case["id"]
            compared += 1
    # Each proposal came after a parent's three of `dev` with the
    # starting text, so nine such requests at the least were compared.
    assert compared >= 3 * len(transport.proposing) >= 9
    assert [got.case["id"] for got in photographed[:60] if got.case] == [
        case["id"] for case in world.of_set("tune")
    ]
    assert {got.instructions for got in photographed[:60]} == {START}

    # The same cases through `Task.rollout`, under the same provider.
    of_the_task = Scripted(world, photographs=signs_quoted(world))
    task = task_for(world, files, of_the_task, run_id="20261203T120000000000Z")
    rolled = {}
    for got in photographed[:60]:
        assert got.case is not None
        rolled[got.case["id"]] = task.rollout(got.case["id"], START)
        assert of_the_task.photographed[-1].body == got.body, got.case["id"]

    # The first proposing request: exactly the three cases asked before
    # it, in their order, each as the task shows it.
    first = transport.got.index(transport.proposing[0])
    before = transport.got[first - 3 : first]
    assert [got.proposing for got in before] == [False] * 3
    assert {got.case["set"] for got in before if got.case} == {"dev"}
    examples = examples_of(transport.proposing[0].sent)
    assert len(examples) == 3
    # No proposal came before it, so a rollout's place among the requests
    # is its place among the run's own lines.
    lines = ran.lines("rollouts.jsonl")
    assert first >= 63
    assert [line["case"] for line in lines[first - 3 : first]] == [
        got.case["id"] for got in before if got.case
    ]
    for example, got in zip(examples, before, strict=True):
        assert got.case is not None
        shown = task.rollout(got.case["id"], START)
        assert list(example) == ["Inputs", "Generated Outputs", "Feedback"]
        assert example["Inputs"] == shown.inputs, got.case["id"]
        assert example["Generated Outputs"] == shown.outputs, got.case["id"]
        assert example["Feedback"] == shown.feedback, got.case["id"]
    # Every proposing request of the run.
    signs = [sign for signs in SIGN_LISTS for sign in signs]
    quoted = 0
    for got in transport.proposing:
        fields = fields_of(got.sent)
        assert list(fields) == [
            "additional_instructions",
            "current_instruction",
            "examples_with_feedback",
        ]
        assert fields["additional_instructions"] == ADDITIONAL
        assert fields["current_instruction"] == START
        user: str = got.sent["messages"][0]["content"]
        assert not [sign for sign in signs if holds_sign(user, sign)]
        assert len(examples_of(got.sent)) == 3
        quoted += user.count(SENTENCE_WITH_A_SIGN)
    # The provider did quote a sign in a step the proposer was shown, so
    # the mask had something to hide.
    assert quoted >= 1
    with_a_sign = world.first("dev", "sign_exempt")
    assert with_a_sign["scene"]["sign"] in str(signs_quoted(world)(with_a_sign, ""))


# --- T2-7: nothing to tune --------------------------------------------------------------


def test_a_starting_text_with_a_full_score_ends_after_one_pass(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a run from a text that has nothing to mend costs one pass
    over the set it is scored on and no proposal, and says so (T2-7);
    fails_when=with the marked sentence in the starting text the run does
    not end `nothing_to_tune` with status 0, makes another number of
    rollouts than the val set has cases, sends a proposing request,
    writes a `candidate.txt`, or does not say that no candidate beat the
    starting text;
    no_claim=the starting text is `v1` with the sentence added, for the
    length of this test; a scripted transport stands in for the provider.
    """
    files = tuning_files
    monkeypatch.setitem(
        INSPECTION_PROMPTS,
        "v1",
        dataclasses.replace(INSPECTION_PROMPTS["v1"], instructions=mended(START)),
    )
    transport = Scripted(world, photographs=lawn_only_with(world), proposals=[])
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 0, ran.output
    assert "ended: nothing_to_tune" in ran.said
    assert "no candidate beat v1 on tune" in ran.said
    assert len(transport.photographed) == 60 and transport.proposing == []
    assert not (ran.folder / "candidate.txt").exists()
    _opened, closed = ran.record
    assert closed["ended"] == "nothing_to_tune" and closed["why"] is None
    assert (closed["rollouts"], closed["sent"], closed["proposals"]) == (60, 60, 0)
    assert (closed["start_right"], closed["best_right"]) == (60, 60)
    assert closed["candidate_fixed_text_sha256"] is None
    assert [line["set"] for line in ran.lines("rollouts.jsonl")] == ["tune"] * 60
    assert [line["right"] for line in ran.lines("texts.jsonl")] == [60]


# --- T2-8: the budget, the tie and the bound --------------------------------------------


def best_of_gepa(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Keep, for each search, the text GEPA itself names as its best: the
    instructions of the candidate at `detailed_results.best_idx` of what
    `compile` returned, read here and not worked out from anything the
    harness hands on."""
    named: list[str] = []
    dspy = vars(gepa_run)["dspy"]
    real = dspy.GEPA.compile

    def kept(self: Any, *handed: Any, **more: Any) -> Any:
        compiled = real(self, *handed, **more)
        results = compiled.detailed_results
        best = results.candidates[results.best_idx]
        named.append(str(best.read.signature.instructions))
        return compiled

    monkeypatch.setattr(dspy.GEPA, "compile", kept)
    return named


@pytest.mark.parametrize(
    ("start", "child", "wins", "rollouts", "start_right", "best_right", "put_forward"),
    [
        # A proposal that wins none of its three cases.
        (40, 60, False, 66, 40, 40, False),
        # One that wins its three and has the starting text's count.
        (40, 40, True, 126, 40, 40, False),
        # One that wins its three and has a higher count, short of all.
        (40, 50, True, 126, 40, 50, True),
        # A count whose mean does not multiply back.
        (31, 60, False, 66, 31, 31, False),
    ],
)
def test_a_run_under_the_smallest_budget_ends_as_its_budget_has_it(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
    start: int,
    child: int,
    wins: bool,
    rollouts: int,
    start_right: int,
    best_right: int,
    put_forward: bool,
) -> None:
    """protects=the budget bounds what a run can ask, a candidate is put
    forward only where it beat the text the run started from on the set
    it is scored on, and the run's best text is the one GEPA would name
    (T2-8);
    fails_when=under the smallest budget, the val set's size plus 6, with
    a provider under which the starting text has no case of `dev` right:
    a proposal that wins none of its three cases does not end the run as
    `budget` within `budget + 5` rollouts with the starting text the best
    and the line "no candidate beat"; one that wins its three and has the
    starting text's count does not end it as `budget` after `budget + 60`
    rollouts with no `candidate.txt`; one that wins its three and has a
    higher count, short of all, is not written to `candidate.txt` with
    both counts and its hash in the closing line; a starting text with 31
    of 60 right ends the run as `stopped`; a run has another status than
    0; or the run's best text is another than the text of GEPA's
    `best_idx`;
    no_claim=a scripted transport stands in for both models; GEPA's
    best is read from what `compile` itself returned.
    """
    files = tuning_files
    handed = best_of_gepa(monkeypatch)
    proposed = mended(START)
    transport = Scripted(
        world,
        photographs=by_place(world, start=start, child=child, child_wins=wins),
        proposals=[proposed],
    )
    ran = run_tune(world, files, transport, budget="66")
    assert ran.status == 0, ran.output
    # The run's best text, as the run puts it forward or does not, is
    # the text of GEPA's own `best_idx`.
    put = ran.folder / "candidate.txt"
    runs_best = put.read_text(encoding="utf-8") if put.exists() else START
    (gepas_best,) = handed
    assert runs_best == gepas_best
    assert runs_best == (proposed if put_forward else START)
    assert "ended: budget" in ran.said
    _opened, closed = ran.record
    assert closed["ended"] == "budget" and closed["why"] is None
    assert closed["rollouts"] == rollouts <= 66 + 60
    assert (closed["start_right"], closed["best_right"]) == (start_right, best_right)
    assert len(transport.proposing) == closed["proposals"] == 1
    if put_forward:
        assert (ran.folder / "candidate.txt").read_bytes() == proposed.encode()
        assert closed["candidate_fixed_text_sha256"] == fixed_text_sha256(
            dataclasses.replace(INSPECTION_PROMPTS["v1"], instructions=proposed)
        )
        assert "no candidate beat" not in ran.output
    else:
        assert not (ran.folder / "candidate.txt").exists()
        assert closed["candidate_fixed_text_sha256"] is None
        assert "no candidate beat v1 on tune" in ran.said
    counted = [line["right"] for line in ran.lines("texts.jsonl")]
    assert counted == ([start_right, child] if wins else [start_right, None])


@pytest.mark.parametrize(
    ("budget", "max_usd", "refusal"),
    [
        ("65", "12", "--budget: '65' is not a whole number from 66 to 2,000"),
        ("2001", "12", "--budget: '2001' is not a whole number from 66 to 2,000"),
        ("66.0", "12", "--budget: '66.0' is not a whole number from 66 to 2,000"),
        ("many", "12", "--budget: 'many' is not a whole number from 66 to 2,000"),
        (None, "12", "--budget: None is not a whole number from 66 to 2,000"),
        ("66", None, "--max-usd is needed: every run has a limit of its own"),
        ("66", "0", "--max-usd: the limit of a run is an amount above zero"),
        ("66", "0.00", "--max-usd: the limit of a run is an amount above zero"),
        ("66", "much", "--max-usd: 'much' is not an amount in dollars"),
        ("66", "-3", "--max-usd: '-3' is not an amount in dollars"),
    ],
)
def test_a_budget_or_a_limit_that_is_none_is_refused_before_the_lock(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    budget: str | None,
    max_usd: str | None,
    refusal: str,
) -> None:
    """protects=a run can spend no more than a person said: its budget
    is a whole number in its range, and its own limit is always given and
    above zero, so that no guard with no limit for its run is ever built
    (T2-8);
    fails_when=a budget below the val set's size plus 6, above 2,000 or
    no whole number, or a limit that is missing, zero or no amount, is
    not refused with its own line; or the refusal comes after the lock is
    asked for, a line is written or a folder made;
    no_claim=the lock is held by a guard of the test's own, so a run that
    asked for it would be refused for that.
    """
    files = tuning_files
    held(files)
    with pytest.raises(inspection_eval.EvalError) as refused:
        run_tune(world, files, Scripted(world), budget=budget, max_usd=max_usd)
    assert refused.value.reason == refusal
    assert nothing_written(files)


# --- T2-11: a proposal that gives no text -----------------------------------------------


def calls_of_the_engine(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Count the calls of the engine, whatever becomes of each."""
    calls: list[Any] = []
    real = gepa_run.ProposalEngine.complete

    def counted(self: Any, request: Any) -> Any:
        calls.append(request)
        return real(self, request)

    monkeypatch.setattr(gepa_run.ProposalEngine, "complete", counted)
    return calls


def a_rule_body(world: TuneWorld) -> str:
    bodies = read_sets(world.folder, INSPECTION_PROMPTS["v1"], fixture=True).bodies
    return max(bodies, key=len)


GOOD = mended(START)
BAD = f"{GOOD}\n\n{MARKED}"
SIGN = DEV_SIGNS[2].split()


@pytest.mark.parametrize(
    ("named", "reason"),
    [
        ("cut off", "truncated"),
        ("refused", "refused"),
        ("not parsed", "unparsed"),
        ("white space alone", "empty"),
        ("over 12,000 characters", "too_long"),
        ("a control character", "not_drawn"),
        ("a zero-width character", "not_drawn"),
        ("a sign broken over two lines", "sign"),
        ("four words of a sign in a row", "sign"),
        ("40 characters of a rule's body", "rule_wording"),
    ],
)
def test_a_proposal_that_gives_no_text_ends_its_step_and_not_the_run(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    named: str,
    reason: str,
) -> None:
    """protects=a text with a problem is sent to no model and handed to
    neither tool, a reply that is no proposal costs one call and not two,
    and neither ends the run: the step is lost, and the next goes on
    (T2-11);
    fails_when=for a proposing reply that is cut off, refused, not
    parsed, white space alone, over 12,000 characters, or that holds a
    control character that is no tab, a zero-width character, a sign's
    text broken over two lines, four words of a sign in a row or 40
    characters of a rule's body: a request holds that text in a system
    block, a rollout is made with it, the transport gets two proposing
    requests for it though the engine is called twice, the run does not
    go on to another step, `texts.jsonl` does not hold the proposal with
    its reason, or a word of the proposal reaches a terminal;
    no_claim=a scripted transport stands in for both models.
    """
    files = tuning_files
    replies: dict[str, Any] = {
        "cut off": proposal(BAD, stop_reason="max_tokens"),
        "refused": proposal(BAD, stop_reason="refusal"),
        "not parsed": message(f"{MARKED} is no JSON", usage=PROPOSING_USAGE),
        "white space alone": "  \n\t \n ",
        "over 12,000 characters": BAD + "\n" + "x" * 12_000,
        "a control character": BAD + "\x07",
        "a zero-width character": BAD + chr(0x200B),
        "a sign broken over two lines": (
            f"{BAD}\n{' '.join(SIGN[:4])}\n{' '.join(SIGN[4:])}"
        ),
        "four words of a sign in a row": f"{BAD}\nLook {' '.join(SIGN[3:]).lower()}.",
        "40 characters of a rule's body": f"{BAD}\n{a_rule_body(world)[:40]}",
    }
    bad = replies[named]
    calls = calls_of_the_engine(monkeypatch)
    transport = Scripted(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        proposals=[bad, GOOD],
    )
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 0, ran.output
    assert "ended: full_score" in ran.said and f"proposal 1: no text ({reason})" in (
        ran.said
    )
    # One proposing request for the proposal that gave no text, though
    # the engine was called twice for it; and one for the next.
    assert len(transport.proposing) == 2 and len(calls) == 3
    # The step was lost and the next went on: a parent's three, a
    # parent's three, a child's three and the child's pass.
    assert len(transport.photographed) == 60 + 3 + 3 + 3 + 60
    assert {got.instructions for got in transport.photographed} == {START, GOOD}
    lines = ran.lines("rollouts.jsonl")
    assert {line["text_sha256"] for line in lines} == {
        sha256_of(START),
        sha256_of(GOOD),
    }
    texts = ran.lines("texts.jsonl")
    assert [line.get("reason") for line in texts] == [None, reason, None]
    assert texts[1]["proposal"] == 1 and texts[2]["text"] == GOOD
    if isinstance(bad, str) and bad.strip():
        assert MARK in texts[1]["text"] and "ZEBRA" in texts[1]["text"]
    else:
        assert texts[1]["text"] is None
    _opened, closed = ran.record
    assert closed["proposals"] == 2 and closed["no_text"] == {reason: 1}
    assert (ran.folder / "candidate.txt").read_bytes() == GOOD.encode()
    assert never_said(MARKED, ran, capfd)


def numbered(texts: Sequence[Reply], world: TuneWorld) -> Scripted:
    """A provider under which no text but one that holds the marked
    sentence wins a case of `dev`, with the proposals a test names."""
    return Scripted(
        world,
        photographs=by_place(world, start=40, child=60, child_wins=True),
        proposals=list(texts),
    )


# Two texts a run can use, each with the marked sentence, so that a
# proposal's own words on a terminal are seen: one that mends the starting
# text, and one that mends nothing.
MENDING = f"{GOOD}\n\n{MARKED}"
IDLE = f"{START}\n\n{MARKED}"


def test_a_text_the_run_has_met_is_not_asked_a_second_time(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=one text has one count: a proposal that is the starting
    text again, or an earlier proposal again, is handed to neither tool,
    so that no text is given a second pass over the set it is scored on
    (T2-11);
    fails_when=for a reply that is the starting text again, or an earlier
    proposal again, the step makes six rollouts and not three, the run
    stops, the proposal is not noted as `met_before`, a case of the val
    set is asked twice with one text, or a word of a proposal's marked
    sentence reaches a terminal;
    no_claim=a scripted transport stands in for both models.
    """
    files = tuning_files
    other = IDLE
    transport = numbered([START, other, other, MENDING], world)
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 0 and "ended: full_score" in ran.said, ran.output
    assert never_said(MARKED, ran, capfd)
    texts = ran.lines("texts.jsonl")
    assert [line.get("reason") for line in texts] == [
        None,
        "met_before",
        None,
        "met_before",
        None,
    ]
    assert [line["text"] for line in texts] == [START, START, other, other, MENDING]
    # The first pass; three for the starting text again; three and three
    # for the other text; three for it again; three, three and the pass.
    assert len(transport.photographed) == 60 + 3 + 6 + 3 + 6 + 60
    lines = ran.lines("rollouts.jsonl")
    asked = [(line["text_sha256"], line["case"]) for line in lines]
    of_val = [pair for pair in asked if pair[1].startswith("tune-")]
    assert len(of_val) == len(set(of_val)) == 120
    _opened, closed = ran.record
    assert closed["proposals"] == 4 and closed["no_text"] == {"met_before": 2}


def test_a_text_is_handed_on_as_dspy_will_read_it_back(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=the text a run counts is the text a rollout sends: a
    proposal is cleaned as DSPy cleans a signature's instructions before
    it is tested, compared, noted and handed on (T2-11);
    fails_when=for a reply whose every line after the first is indented,
    the text a rollout sends, the text `texts.jsonl` holds and the text
    whose SHA-256 `rollouts.jsonl` holds are not one, the cleaned one; a
    later reply that differs from it by that margin alone, or by white
    space at its two ends, is not `met_before`; or a word of a proposal's
    marked sentence reaches a terminal;
    no_claim=a scripted transport stands in for both models.
    """
    files = tuning_files
    first, _, rest = MENDING.partition("\n")
    indented = first + "\n" + "\n".join(f"    {line}" for line in rest.split("\n"))
    assert indented != MENDING and "\n    \n" in indented
    other = IDLE
    other_indented = other.replace("\n", "\n\t")
    transport = numbered([f"\n\n  {other_indented}\n ", other, indented], world)
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 0 and "ended: full_score" in ran.said, ran.output
    assert never_said(MARKED, ran, capfd)
    texts = ran.lines("texts.jsonl")
    assert [line["text"] for line in texts] == [START, other, other, MENDING]
    assert [line.get("reason") for line in texts] == [None, None, "met_before", None]
    sent = {got.instructions for got in transport.photographed}
    assert sent == {START, other, MENDING}
    assert {line["text_sha256"] for line in ran.lines("rollouts.jsonl")} == {
        sha256_of(START),
        sha256_of(other),
        sha256_of(MENDING),
    }
    assert (ran.folder / "candidate.txt").read_bytes() == MENDING.encode()
    assert texts[3]["sha256"] == sha256_of(MENDING) and texts[3]["right"] == 60


CANNOT_ANSWER = "the third proposal in a row gave no proposal"


def test_three_that_are_no_proposal_stop_the_run_and_three_met_before_do_not(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=a proposer that cannot answer does not eat a run's whole
    budget three rollouts at a time, and one that answers with texts the
    run cannot use does not stop it (T2-11);
    fails_when=three replies in a row that are cut off do not stop the
    run after the third, with its own reason; a reply that gave a text
    between them does not end the row; three in a row that are the
    starting text again stop the run; or a word of a proposal's marked
    sentence reaches a terminal in one of the three runs;
    no_claim=a scripted transport stands in for both models.
    """
    files = tuning_files
    cut = proposal(BAD, stop_reason="max_tokens")
    transport = numbered([cut, cut, cut, MENDING], world)
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 1, ran.output
    assert never_said(MARKED, ran, capfd)
    assert f"ended: stopped ({CANNOT_ANSWER})" in ran.said
    assert len(transport.proposing) == 3
    assert len(transport.photographed) == 60 + 9
    _opened, closed = ran.record
    assert closed["ended"] == "stopped" and closed["no_text"] == {"truncated": 3}
    assert closed["why"] == CANNOT_ANSWER == gepa_run.CANNOT_ANSWER
    assert not (ran.folder / "candidate.txt").exists()

    # A reply that gave a text, though it was met before, ends the row.
    between = numbered([cut, cut, START, cut, cut, MENDING], world)
    again = run_tune(world, files, between, budget="400")
    assert again.status == 0 and "ended: full_score" in again.said, again.output
    assert never_said(MARKED, again, capfd)
    assert again.record[-1]["no_text"] == {"truncated": 4, "met_before": 1}

    met = numbered([START, START, START, MENDING], world)
    third = run_tune(world, files, met, budget="400")
    assert third.status == 0 and "ended: full_score" in third.said, third.output
    assert never_said(MARKED, third, capfd)
    assert third.record[-1]["no_text"] == {"met_before": 3}


def test_three_empty_proposals_stop_the_run_and_a_dropped_one_ends_the_row(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """protects=a proposer that answers with nothing cannot answer either:
    a reply whose cleaned text is empty counts into the row of three as a
    reply that is no proposal does; and a proposer that did answer, with
    a text that was dropped for a problem, has not failed, so that the
    step alone is lost ("The proposing", step 7);
    fails_when=three replies in a row that are white space alone, or a
    row of one that is cut off, one that is empty and one that is cut
    off, do not stop the run at the third with its own reason; a reply
    that was dropped for a sign's words between such replies does not end
    the row, so that the run stops; or a word of a proposal's marked
    sentence reaches a terminal;
    no_claim=a scripted transport stands in for both models.
    """
    files = tuning_files
    cut = proposal(BAD, stop_reason="max_tokens")
    empty = "  \n\t \n "
    transport = numbered([empty, " ", "\n\n", MENDING], world)
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 1, ran.output
    assert f"ended: stopped ({CANNOT_ANSWER})" in ran.said
    assert len(transport.proposing) == 3 and len(transport.photographed) == 60 + 9
    _opened, closed = ran.record
    assert (closed["why"], closed["no_text"]) == (CANNOT_ANSWER, {"empty": 3})
    assert [line.get("reason") for line in ran.lines("texts.jsonl")] == [
        None,
        "empty",
        "empty",
        "empty",
    ]

    # One that is cut off, one that is empty, one that is cut off.
    mixed = numbered([cut, empty, cut, MENDING], world)
    second = run_tune(world, files, mixed, budget="400")
    assert second.status == 1, second.output
    assert never_said(MARKED, second, capfd)
    assert second.record[-1]["why"] == CANNOT_ANSWER
    assert second.record[-1]["no_text"] == {"truncated": 2, "empty": 1}
    assert len(mixed.proposing) == 3

    # A proposal that was dropped for a problem ends the row: the
    # proposer answered, and the step alone is lost.
    with_a_sign = f"{MENDING}\n{DEV_SIGNS[0]}"
    dropped = numbered([cut, empty, with_a_sign, empty, cut, MENDING], world)
    third = run_tune(world, files, dropped, budget="400")
    assert third.status == 0 and "ended: full_score" in third.said, third.output
    assert never_said(MARKED, third, capfd)
    assert third.record[-1]["no_text"] == {"truncated": 2, "empty": 2, "sign": 1}
    assert (third.folder / "candidate.txt").read_bytes() == MENDING.encode()


NO_START = "the fixed text v1 cannot be a starting text: "


@pytest.mark.parametrize(
    ("text", "refusal"),
    [
        (f"{START}\n{DEV_SIGNS[0]}", NO_START + "it has the problem sign"),
        (START + chr(0x200B), NO_START + "it has the problem not_drawn"),
        (
            START.replace("\n", "\n "),
            NO_START + "DSPy would read it back as another text",
        ),
    ],
)
def test_a_starting_text_with_a_problem_is_refused_before_the_opening_line(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
    text: str,
    refusal: str,
) -> None:
    """protects=the starting text is tested as any other, so that a text
    with a problem is sent to no model, and DSPy runs the text the run
    names (T2-11);
    fails_when=a starting version made to hold a sign's words or a
    character that is not drawn, or to begin every later line with a
    space, is not refused, or is refused after a line was written, a
    folder made or a request sent;
    no_claim=the version is changed for the length of this test.
    """
    files = tuning_files
    monkeypatch.setitem(
        INSPECTION_PROMPTS,
        "v1",
        dataclasses.replace(INSPECTION_PROMPTS["v1"], instructions=text),
    )
    transport = Scripted(world)
    with pytest.raises(inspection_eval.EvalError) as refused:
        run_tune(world, files, transport)
    assert refused.value.reason == refusal
    assert nothing_written(files) and transport.got == []


# --- T2-12: no set of 200 ---------------------------------------------------------------


def test_a_run_asks_no_case_of_a_set_of_200(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str
) -> None:
    """protects=a search can spend no measured set: a run asks the cases
    of its version's three tuning sets and of no other, though the golden
    file beside them holds every set, and writes no line of the agent's
    own record (T2-12);
    fails_when=on a fixture whose golden file holds cases in every set a
    rollout's case, by the run's own `rollouts.jsonl`, is of another set
    than the run's three, the transport gets another number of
    photographs than rollouts were sent, a request holds the picture and
    the day of a measured case together, or the bytes of the Inspection
    agent's tracked record or of its page are others after the run;
    no_claim=a request is told from a case by its picture and its day
    together, which no two cases of the two files share.
    """
    files = tuning_files
    assert {case["set"] for case in world.golden.cases} == set(SET_NAMES)
    # A ledger first, as a checkout that has spent money has one; then a
    # line of the agent's own record and its page.
    held(files).unlock()
    files.inspection_runs_record.parent.mkdir(parents=True, exist_ok=True)
    files.inspection_runs_record.write_bytes(b'{"kind":"rounds"}\n')
    files.inspection_runs_document.write_bytes(b"# The agent's own page\n")
    transport = Scripted(
        world, photographs=lawn_only_with(world), proposals=[mended(START)]
    )
    ran = run_tune(world, files, transport, budget="400")
    assert ran.status == 0, ran.output
    lines = ran.lines("rollouts.jsonl")
    assert {line["set"] for line in lines} == {"dev", "tune"}
    by_id = {case["id"]: case for case in world.cases}
    assert {by_id[line["case"]]["set"] for line in lines} == {"dev", "tune"}
    assert len(transport.photographed) == sum(1 for line in lines if line["sent"])
    for got in transport.photographed:
        # The one case whose picture and day the request holds together.
        assert got.case is not None and got.case["set"] in ("dev", "tune")
    assert files.inspection_runs_record.read_bytes() == b'{"kind":"rounds"}\n'
    assert files.inspection_runs_document.read_bytes() == b"# The agent's own page\n"
    assert not files.inspection_eval_runs.exists()


# --- T2-13: the order and the records ---------------------------------------------------


def test_a_run_that_cannot_start_writes_no_line_and_makes_no_folder(
    world: TuneWorld,
    tuning_files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=nothing is marked by a run that cannot start or cannot be
    paid for: the order is the eval's, the files, the lock, the ledger,
    the models and the money, and only then the opening line (T2-13);
    fails_when=a run refused for money under its own limit or under what
    is left of the limit for everything, for a model with no price, for a
    file that is not the pinned one, or for a lock that is held, writes a
    line of the tracked record, makes a folder or sends a request; a
    version that is none, a stand-in for one model alone or a fixture
    outside HA_TESTING is not refused; or a refused run keeps the lock;
    no_claim=the made-up world's files are not the pinned ones, which is
    what a run without `--fixture` meets here.
    """
    files = tuning_files
    transport = Scripted(world)

    def refused(**named: Any) -> str:
        reason = ""
        try:
            run_tune(world, files, transport, **named)
        except (inspection_eval.EvalError, SpendLocked) as raised:
            reason = raised.reason
        assert reason, "the run was not refused"
        assert nothing_written(files) and transport.got == []
        return reason

    # Money: one call of the largest size, and one proposal of it.
    assert "one call of the largest size can cost" in refused(max_usd="1")
    assert "is over --max-usd, 1.000000" in refused(max_usd="1")
    # A proposal costs less than a call at the table's prices, so the
    # second question is shown with a proposal that would cost more.
    with monkeypatch.context() as dearer:
        dearer.setattr("tuning.run.largest_reflection_micro", lambda model: 5_000_000)
        assert refused(max_usd="2") == (
            "one proposal of the largest size can cost 5.000000 dollars, which is "
            "over --max-usd, 2.000000"
        )
    monkeypatch.setenv("HA_MODEL_SPEND_LIMIT_USD", "1")
    assert "are left of nine tenths of the limit of 1.000000" in refused()
    monkeypatch.delenv("HA_MODEL_SPEND_LIMIT_USD")
    # A model with no price, for either of the two.
    assert refused(model="a-model-with-no-price") == (
        "a-model-with-no-price cannot be called: the price table has no row for "
        "this model"
    )
    assert "a-model-with-no-price cannot be called" in refused(
        reflection="a-model-with-no-price"
    )
    # A file that is not the pinned one.
    assert "not the pinned" in refused(fixture=False)
    # A version that is none, and the stand-in for one of the two.
    assert refused(version="v9") == (
        "--from: 'v9' is no version of the fixed text; the versions are v1, v2, v3"
    )
    assert "the stand-in is taken for both models or for neither" in refused(
        reflection="stand-in"
    )
    assert "the stand-in is taken for both models or for neither" in refused(
        model="stand-in", reflection=MODEL
    )
    with monkeypatch.context() as outside:
        outside.setattr("django.conf.settings.TESTING", False)
        assert refused() == "--fixture is accepted only under HA_TESTING"
    # No key: the model cannot be built, and nothing is written.
    with monkeypatch.context() as without_a_key, pytest.raises(ModelUnavailable):
        without_a_key.delenv("ANTHROPIC_API_KEY")
        run_tune(world, files, transport)
    assert nothing_written(files) and transport.got == []
    # A lock that is held; and once it is let go, a run takes it.
    guard = held(files)
    assert "another run holds" in refused()
    guard.unlock()
    ran = run_tune(world, files, transport, budget="66")
    assert ran.status == 0 and len(ran.record) == 2


def test_the_opening_line_stands_before_the_first_request(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str
) -> None:
    """protects=a run that spent money is in the tracked record whatever
    became of it: its opening line and its page are written before its
    first request, and a run with no closing line is shown as not closed
    (T2-13);
    fails_when=at the first request the record does not hold the run's
    opening line, the page does not show the run as not closed, or the
    run's folder is not made; or after the run the page, made again from
    the record alone, does not show how it ended;
    no_claim=the run is looked at from inside the provider's stand-in, at
    its first request.
    """
    files = tuning_files
    assert files.tuning_runs_record is not None
    assert files.tuning_runs_document is not None
    seen: list[tuple[list[Json], str, list[str]]] = []

    def at_the_first(case: Json, instructions: str) -> None:
        if not seen:
            assert files.tuning_runs_record is not None
            assert files.tuning_runs_document is not None
            assert files.tuning_runs is not None
            seen.append(
                (
                    jsonl(files.tuning_runs_record),
                    files.tuning_runs_document.read_text(),
                    [path.name for path in files.tuning_runs.rglob("*")],
                )
            )

    transport = Scripted(world, photographs=at_the_first)
    ran = run_tune(world, files, transport, budget="66")
    assert ran.status == 0, ran.output
    (lines, page, made) = seen[0]
    assert [line["kind"] for line in lines] == ["opened"]
    assert lines[0]["run"] == ran.run_id
    assert f"## Run {ran.run_id}" in page
    assert "- Ended: not closed. The run ended with no closing line" in page
    assert ran.run_id in made
    # The page is made again from the record alone.
    after = files.tuning_runs_document.read_text()
    assert after == record.render_document(jsonl(files.tuning_runs_record))
    assert "not closed" not in after and "- Ended: nothing to tune" in after
    assert after.startswith("# Tuning runs: searches for a candidate text\n")
    for said in (
        "A candidate is a text for a person to read. It changes nothing",
        "is the\ncount the text was chosen by",
        "Each text is asked once for a case.",
        "is not known",
    ):
        assert said in after, said
    assert "measurement" not in after.lower()
    # With no line at all the page says so.
    assert "No tuning run has been made." in record.render_document([])


def test_a_run_with_the_stand_in_writes_no_line_and_builds_no_guard(
    world: TuneWorld, tuning_files: AgentFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the everyday checks cost nothing and mark nothing: a run
    with the stand-in, which reads no instructions, builds no guard,
    takes no lock, writes no line of the tracked record and ends as
    nothing to tune (T2-13);
    fails_when=a run with the stand-in builds a guard, makes a ledger or
    a lock, writes a line or the page, ends otherwise than
    `nothing_to_tune` after one pass over the val set, or needs a key;
    no_claim=the stand-in answers from the scene of each picture, which
    the run hands it; no key is set in this test.
    """
    files = tuning_files
    built: list[Any] = []
    monkeypatch.setattr(
        "tuning.run.SpendGuard", lambda *args, **named: built.append(args)
    )
    ran = run_tune(world, files, None, model="stand-in", budget="400")
    assert ran.status == 0, ran.output
    assert "ended: nothing_to_tune" in ran.said and built == []
    assert ran.record == []
    assert files.tuning_runs_document is not None
    assert not files.tuning_runs_document.exists()
    assert not files.spend_ledger.exists() and not files.spend_lock.exists()
    lines = ran.lines("rollouts.jsonl")
    assert len(lines) == 60 and {line["class"] for line in lines} == {"right"}
    assert {line["cost_microusd"] for line in lines} == {0}
    assert "model stand-in, proposing model stand-in" in ran.said[0]
    assert "cost: 0.000000 dollars for 0 attempts" in ran.said[-1]
    # A run with no opening line still says when it began.
    run_json = jsonl(ran.folder / "run.json")[0]
    assert datetime.datetime.fromisoformat(run_json["at"]).tzinfo is not None
    assert (run_json["run"], run_json["model"]) == (ran.run_id, "stand-in")


def test_a_run_stopped_inside_its_first_pass_closes_with_both_counts_null(
    world: TuneWorld, tuning_files: AgentFiles, marker_key: str
) -> None:
    """protects=a run that stopped says so in the tracked record and puts
    no count forward that it did not finish: a text has a count only once
    every case of the val set was asked with it (T2-13);
    fails_when=a run that stops at the fifth case of its first pass
    closes with a count for the starting text or for a best text, as
    anything but `stopped` with the reason, with another number of
    rollouts than five, or with status 0; or its page does not show the
    run as stopped;
    no_claim=the fifth call is answered 401 by the scripted transport.
    """
    files = tuning_files
    fifth = world.of_set("tune")[4]["id"]
    transport = Scripted(
        world,
        photographs=lambda case, text: (
            api_error(401, "authentication_error") if case["id"] == fifth else None
        ),
    )
    ran = run_tune(world, files, transport, budget="66")
    assert ran.status == 1, ran.output
    _opened, closed = ran.record
    assert closed["ended"] == "stopped"
    assert closed["why"] == "the API answered 401 (authentication_error)"
    assert (closed["start_right"], closed["best_right"]) == (None, None)
    assert (closed["rollouts"], closed["sent"]) == (5, 5)
    assert closed["candidate_fixed_text_sha256"] is None
    assert files.tuning_runs_document is not None
    page = files.tuning_runs_document.read_text()
    assert "- Ended: stopped (the API answered 401 (authentication_error))" in page
    assert "The starting text: no count; the best text: no count" in page
    lines = ran.lines("rollouts.jsonl")
    assert [line["class"] for line in lines] == ["right"] * 4 + [None]
    assert [line["right"] for line in ran.lines("texts.jsonl")] == [None]
    assert ran.said[1].endswith("no count on tune")
    assert USAGE["input_tokens"] * 4 == closed["tokens"]["input"]

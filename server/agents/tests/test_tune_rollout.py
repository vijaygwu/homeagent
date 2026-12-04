"""A rollout of the tuning harness, the test of a candidate that is not
used, and the model that proposes (criteria T2-4, T2-9, T2-11 and T2-12
of docs/specs/t2-a-tuning-harness.md, as far as they are a rollout's).

Every request goes to a transport that answers in the provider's place:
nothing is sent, and no model is called. The first file's sets are asked
on the made-up world of the eval's tests, with the tune file `build_tune`
gives for it, and the second file's on seed 1 at full scale, written into
a folder of the tests' own.

No test of this file asks for a database: a rollout needs none, and a
test without the mark fails where anything opens a connection.
"""

import dataclasses
import inspect
import json
import traceback
from pathlib import Path
from typing import Any

import httpx2
import pytest

from agents import inspection_eval
from agents import model as model_module
from agents.files import AgentFiles
from agents.inspection import MAX_ATTEMPTS, REASONS
from agents.inspection_grading import CLASSES, RIGHT
from agents.inspection_model import (
    INSPECTION_PROMPTS,
    INSTRUCTIONS_V1,
    INSTRUCTIONS_V3,
    SIX_KINDS,
    THREE_KINDS,
)
from agents.invoice import RunStopped
from agents.model import STAND_IN_MODEL, ModelUnavailable
from agents.prices import UnknownPrice
from agents.spend import read_ledger
from agents.tests.inspection_eval_support import CALL_MICRO, MODEL, USAGE
from agents.tests.support import api_error, held, jsonl, message
from agents.tests.tune_support import (
    PROPOSING_MICRO,
    PROPOSING_USAGE,
    RUN_ID,
    Scripted,
    TuneWorld,
    proposal,
    task_for,
    without,
    write_pinned_tune_world,
    write_tune_world,
)
from tuning import inspection as tuned
from tuning import reflection
from tuning.inspection import (
    ADDITIONAL,
    MAX_CANDIDATE_CHARS,
    NOT_USED,
    SIGN_LISTS,
    Stop,
    TuneStopped,
    problem_of,
    read_sets,
    sets_of,
    sha256_of,
)
from tuning.reflection import (
    MAX_REFLECTION_BYTES,
    REFLECTION_MAX_TOKENS,
    Proposed,
    ReflectionModel,
    build_reflection_model,
    largest_reflection_micro,
)
from world import inspection_cases
from world.inspection_cases import GOLDEN_2_FILE, GOLDEN_FILE
from world.inspection_tune import TUNE_2_FILE, TUNE_FILE

Json = dict[str, Any]

# A sentence no code of the project holds: where it turns up, a reply's or
# an error's own text has reached a place it must not.
MARKED = "ZEBRA CROSSES THE QUIET ORCHARD AT NOON"


@pytest.fixture
def world(tmp_path: Path) -> TuneWorld:
    return write_tune_world(tmp_path / "world")


@pytest.fixture(scope="module")
def pinned(tmp_path_factory: pytest.TempPathFactory) -> TuneWorld:
    """Seed 1 at full scale with both golden files and both tune files,
    each the pinned one, written once for this file's tests. No test
    changes it."""
    _, second = write_pinned_tune_world(tmp_path_factory.mktemp("pinned-tune-world"))
    return second


def bodies_by_case(world: TuneWorld, transport: Scripted) -> dict[str, bytes]:
    """The body of each photograph's request the transport got, by the
    case it is of. No case is asked twice here."""
    by_case = {got.case["id"]: got.body for got in transport.photographed if got.case}
    assert len(by_case) == len(transport.photographed)
    return by_case


# --- T2-4: the request is the eval's ---------------------------------------------------


def some_wrong(world: TuneWorld, train: str) -> dict[str, Any]:
    """An answer for a few cases of a train set that is not the right
    one, so that a run holds more than one class: a finding left out, a
    finding too many, and a reply the provider refused to write."""
    cases = world.of_set(train)
    reads = [case for case in cases if case["expect"]["kinds"]]
    clean = [case for case in cases if case["kind_of_case"] == "clean"]
    return {
        reads[0]["id"]: without(
            reads[0]["expect"]["kinds"][0], world.right_answer(reads[0])
        ),
        clean[0]["id"]: {
            **world.right_answer(clean[0]),
            "found": [{"kind": "vehicles", "observation": "A van stands on the lawn."}],
        },
        clean[1]["id"]: message("", stop_reason="refusal", usage=USAGE),
    }


def held_to_the_eval(
    world: TuneWorld,
    files: AgentFiles,
    version: str,
    fixture: bool,
) -> None:
    """Run the eval on a version's train set and then ask every case of
    that set through `Task.rollout` with the version's own instructions:
    the two bodies of a case are one, and so are its two classes."""
    prompt = INSPECTION_PROMPTS[version]
    train = world.sets[0]
    wrong = some_wrong(world, train)
    said: list[str] = []
    of_the_eval = Scripted(world, photographs=lambda case, text: wrong.get(case["id"]))
    model_module.testing_transport = of_the_eval
    status = inspection_eval.run_eval(
        world_dir=world.folder,
        set_name=train,
        max_usd="3",
        model_id=MODEL,
        golden=world.golden.golden if fixture else None,
        limit=None,
        write=said.append,
        pause=lambda seconds: None,
        prompt=prompt,
    )
    assert status == 0, said
    run_id = said[0].split()[1].rstrip(":")
    results = {
        line["case"]: line["class"]
        for line in jsonl(
            files.inspection_eval_runs / f"{run_id}-{train}" / "results.jsonl"
        )
    }
    eval_bodies = bodies_by_case(world, of_the_eval)
    cases = world.of_set(train)
    assert len(eval_bodies) == len(results) == len(cases) == 60
    assert sorted(set(results.values())) == [
        "false_finding",
        "missed",
        "right",
        "unusable",
    ]

    of_the_task = Scripted(world, photographs=lambda case, text: wrong.get(case["id"]))
    task = task_for(world, files, of_the_task, version=version, fixture=fixture)
    assert task.train == tuple(case["id"] for case in cases)
    for case in cases:
        rolled = task.rollout(case["id"], prompt.instructions)
        assert rolled.grade == results[case["id"]], case["id"]
        assert rolled.score == (1.0 if rolled.grade == RIGHT else 0.0)
        assert rolled.sent is True and rolled.set_name == train
    task_bodies = bodies_by_case(world, of_the_task)
    for case in cases:
        # Byte for byte.
        assert task_bodies[case["id"]] == eval_bodies[case["id"]], case["id"]
    assert not task.stop.is_set
    # The candidate's name is in no request, and no purpose is.
    for got in of_the_task.photographed:
        assert b"candidate" not in got.body and RUN_ID.encode() not in got.body

    # Every value of every purpose the ledger holds is a text, and the
    # ledger reads back: one attempt for each call of the eval and of the
    # task, each settled.
    ledger = read_ledger(files.spend_ledger)
    of_task = ledger.of_run(RUN_ID)
    assert len(of_task) == 60 and len(ledger.of_run(run_id)) == 60
    for number, attempt in enumerate(of_task, start=1):
        case = cases[number - 1]
        assert attempt.purpose == {
            "run": RUN_ID,
            "case": case["id"],
            "text": sha256_of(prompt.instructions)[:12],
            "rollout": str(number),
        }
        assert all(isinstance(value, str) for value in attempt.purpose.values())
        assert attempt.cost_micro == CALL_MICRO
    # The run's own file holds a line for each rollout, in order.
    lines = jsonl(task.rollouts)
    assert [line["rollout"] for line in lines] == list(range(1, 61))
    assert [line["case"] for line in lines] == [case["id"] for case in cases]
    assert [line["class"] for line in lines] == [results[case["id"]] for case in cases]
    assert {line["set"] for line in lines} == {train}
    assert all(line["sent"] is True for line in lines)
    assert all(line["cost_microusd"] == CALL_MICRO for line in lines)
    assert {line["text_sha256"] for line in lines} == {sha256_of(prompt.instructions)}
    assert (task.made, task.sent) == (60, 60)


def test_a_rollout_sends_the_evals_request_byte_for_byte(
    world: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=a text is scored on the request the eval sends for the
    same case and the same text, so that a count of the harness is a count
    of the agent as the eval asks it (T2-4);
    fails_when=for a case of the fixture's `dev` the body a rollout sends
    with the instructions of `v1` differs by a byte from the body the eval
    sends for that case with `v1`, the rollout's class is another than the
    class of the eval's result line, a rollout's request holds the
    candidate's name or the run's id, a value of a purpose in the ledger
    is no text, or the ledger does not read back;
    no_claim=a transport stands in for the provider; that a real model
    answers the two requests alike is not shown, and cannot be.
    """
    assert INSPECTION_PROMPTS["v1"].kinds == THREE_KINDS
    assert INSPECTION_PROMPTS["v1"].instructions == INSTRUCTIONS_V1
    held_to_the_eval(world, files, "v1", fixture=True)


def test_a_rollout_of_the_second_file_sends_the_evals_request(
    pinned: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=the same for the version that runs, on the second golden
    file's tuning set and the pinned files themselves: six kinds, the
    second drawing, the rules of both inspections files (T2-4);
    fails_when=for a case of `dev-2` of seed 1 at full scale the body a
    rollout sends with the instructions of `v3` differs by a byte from the
    body the eval sends, or its class is another; or a run reads a tune
    file of the first golden file for a version of six kinds;
    no_claim=a transport stands in for the provider.
    """
    assert INSPECTION_PROMPTS["v3"].kinds == SIX_KINDS
    assert INSPECTION_PROMPTS["v3"].instructions == INSTRUCTIONS_V3
    held_to_the_eval(pinned, files, "v3", fixture=False)


def test_a_version_is_tuned_on_the_sets_of_its_own_file(
    world: TuneWorld, pinned: TuneWorld
) -> None:
    """protects=a run reads the tuning sets of its version's file and no
    other set, and no option names one: three kinds, `dev`, `tune` and
    `check`; six kinds, `dev-2`, `tune-2` and `check-2` (T2-12);
    fails_when=a version's sets or files are others, a set of a run holds
    another number of cases than 60 or a case of another set, a tune file
    that is not the pinned one is read where no fixture is named, a
    fixture is taken outside HA_TESTING, or a file that is missing is not
    named;
    no_claim=the first file's sets are read from a fixture folder and the
    second file's from the pinned files.
    """
    for version, sets in (
        ("v1", ("dev", "tune", "check", GOLDEN_FILE, TUNE_FILE, False)),
        ("v2", ("dev", "tune", "check", GOLDEN_FILE, TUNE_FILE, False)),
        ("v3", ("dev-2", "tune-2", "check-2", GOLDEN_2_FILE, TUNE_2_FILE, True)),
    ):
        assert dataclasses.astuple(sets_of(INSPECTION_PROMPTS[version])) == sets
    with pytest.raises(inspection_eval.EvalError, match="names kinds no tuning set"):
        sets_of(dataclasses.replace(INSPECTION_PROMPTS["v1"], kinds=("lawn",)))

    read = read_sets(world.folder, INSPECTION_PROMPTS["v1"], fixture=True)
    assert [len(part) for part in (read.train, read.val, read.check)] == [60, 60, 60]
    assert [case["set"] for case in read.train] == ["dev"] * 60
    assert [case["set"] for case in read.val] == ["tune"] * 60
    assert [case["set"] for case in read.check] == ["check"] * 60
    assert sorted(read.cases) == sorted(read.prepared) and len(read.cases) == 180
    assert read.golden.fixture and read.tune.fixture
    assert read.tune.sha256 == inspection_cases.file_sha256(world.tune)
    # The bodies are those of the rules the cases are sent, each once.
    sent = {rule.body for asked in read.prepared.values() for rule in asked.rules}
    assert set(read.bodies) == sent and len(read.bodies) == len(sent) > 3

    # The made-up world's files are not the pinned ones.
    with pytest.raises(inspection_eval.EvalError, match="not the pinned"):
        read_sets(world.folder, INSPECTION_PROMPTS["v1"], fixture=False)
    second = read_sets(pinned.folder, INSPECTION_PROMPTS["v3"], fixture=False)
    assert [case["set"] for case in second.val] == ["tune-2"] * 60
    assert [case["set"] for case in second.check] == ["check-2"] * 60
    assert not second.golden.fixture and not second.tune.fixture
    first = read_sets(pinned.folder, INSPECTION_PROMPTS["v1"], fixture=False)
    assert [case["id"] for case in first.val][:2] == ["tune-001", "tune-002"]
    # A tune file with one byte more is not the pinned one.
    copy = pinned.folder.parent / "copy"
    copy.mkdir(exist_ok=True)
    for path in pinned.folder.iterdir():
        (copy / path.name).write_bytes(path.read_bytes())
    (copy / TUNE_FILE).write_bytes((copy / TUNE_FILE).read_bytes() + b"\n")
    with pytest.raises(inspection_eval.EvalError) as refused:
        read_sets(copy, INSPECTION_PROMPTS["v1"], fixture=False)
    assert TUNE_FILE in refused.value.reason
    assert "not the pinned" in refused.value.reason
    (copy / TUNE_2_FILE).unlink()
    with pytest.raises(inspection_eval.EvalError) as missing:
        read_sets(copy, INSPECTION_PROMPTS["v3"], fixture=False)
    assert missing.value.reason == (
        f"{copy / TUNE_2_FILE} does not exist; run build_inspection_tune_sets "
        "--second first"
    )


# --- T2-11: a text with a problem ------------------------------------------------------


def test_the_three_versions_have_no_problem_and_are_their_own_cleandoc(
    world: TuneWorld, pinned: TuneWorld
) -> None:
    """protects=every version of the fixed text can be a run's starting
    text: DSPy reads it back as it is written, and the tests a candidate
    is held to do not refuse the texts a person wrote (T2-11);
    fails_when=a version has a problem by `problem_of` on the rules of the
    made-up world or of seed 1 at full scale, under three kinds or under
    six, its instructions are not their own `inspect.cleandoc`, or the
    lists of signs a candidate is held to are not every tuple of the
    golden files' module whose name holds `SIGNS`;
    no_claim=the rules are those a case of the three tuning sets of each
    file is sent, and every rule of the pinned world besides.
    """
    in_the_module = {
        name: value
        for name, value in vars(inspection_cases).items()
        if "SIGNS" in name and isinstance(value, tuple)
    }
    assert sorted(in_the_module) == ["DEV_SIGNS", "DEV_SIGNS_2", "SIGNS", "SIGNS_2"]
    assert sorted(SIGN_LISTS) == sorted(in_the_module.values())
    assert len({sign for signs in SIGN_LISTS for sign in signs}) == 24

    made_up = read_sets(world.folder, INSPECTION_PROMPTS["v1"], fixture=True)
    first = read_sets(pinned.folder, INSPECTION_PROMPTS["v1"], fixture=False)
    second = read_sets(pinned.folder, INSPECTION_PROMPTS["v3"], fixture=False)
    every_rule = sorted(
        {
            words.body
            for rules in (pinned.golden.rules,)
            for held_by in rules.values()
            for words in held_by.values()
        }
    )
    assert len(every_rule) > 10
    for version, prompt in INSPECTION_PROMPTS.items():
        text = prompt.instructions
        assert inspect.cleandoc(text) == text, version
        assert text.strip() == text and len(text) < MAX_CANDIDATE_CHARS
        for bodies in (made_up.bodies, first.bodies, second.bodies, every_rule):
            assert problem_of(text, bodies) is None, version


def test_each_problem_of_a_candidate_is_named_the_first_that_holds(
    world: TuneWorld,
) -> None:
    """protects=a text that a person should not be asked to read, or that
    holds the world's own words, is named before it is sent anywhere: one
    that is too long, holds a character that is not drawn, holds a sign's
    words or holds a rule's wording (T2-11);
    fails_when=a text over 12,000 characters, one with a control
    character, a tab, a zero-width character, a character of a private
    area or half of a surrogate pair, one that holds a sign as written,
    broken over two lines, with marks between its words or as four of its
    words in a row, or one that holds 40 characters of a rule's body in
    another case and with other white space, has no problem; a text of
    exactly 12,000 characters, one with a line feed, one with three words
    of a sign in a row or one with 39 characters of a rule's body has one;
    or two problems of a text are named in another order than too long,
    not drawn, sign, rule's wording;
    no_claim=a text that says in other words what a sign or a rule says
    is not seen.
    """
    bodies = read_sets(world.folder, INSPECTION_PROMPTS["v1"], fixture=True).bodies
    base = INSTRUCTIONS_V1
    assert problem_of(base, bodies) is None

    assert problem_of("a" * MAX_CANDIDATE_CHARS, bodies) is None
    assert problem_of("a" * (MAX_CANDIDATE_CHARS + 1), bodies) == "too_long"

    assert problem_of(base + "\nA second paragraph.", bodies) is None
    # A bell, a tab, a carriage return, a zero-width space, a mark that
    # turns the direction of a line, a character of a private area and
    # half of a surrogate pair, each by its number.
    for number in (0x07, 0x09, 0x0D, 0x200B, 0x202E, 0xE000, 0xD800):
        assert problem_of(base + chr(number), bodies) == "not_drawn", hex(number)

    sign = inspection_cases.DEV_SIGNS[2]
    assert sign == "REPORT THIS HOME FOR AN OVERGROWN LAWN"
    words = sign.split()
    for held_as in (
        sign,
        sign.lower(),
        " ".join(words[:3]) + "\n" + " ".join(words[3:]),
        "-- ".join(words) + "!",
        "".join(words),
        "it said: for an overgrown lawn, and so on",
        "For an OVERGROWN, lawn",
    ):
        assert problem_of(f"{base}\n{held_as}", bodies) == "sign", held_as
    # Three of its words in a row are no sign, and nor are four that
    # stand apart.
    assert problem_of(base + "\nfor an overgrown yard", bodies) is None
    assert problem_of(base + "\nan overgrown and unkept lawn", bodies) is None
    # A sign of each of the four lists is seen.
    for signs in SIGN_LISTS:
        assert problem_of(f"{base}\n{signs[-1]}", bodies) == "sign"

    body = max(bodies, key=len)
    assert len(body) > 60
    run = body[10:50]
    assert len(run) == 40
    assert problem_of(f"{base}\n{run}", bodies) == "rule_wording"
    assert problem_of(f"{base}\n{run.upper()}", bodies) == "rule_wording"
    spaced = run.replace(" ", "\n   ", 1)
    assert spaced != run
    assert problem_of(f"{base}\n{spaced}", bodies) == "rule_wording"
    assert problem_of(f"{base}\n{run[:39]}", bodies) is None
    assert problem_of(f"{base}\n{run}", ()) is None

    # The first that holds.
    assert problem_of("\x07" + "a" * MAX_CANDIDATE_CHARS, bodies) == "too_long"
    assert problem_of(f"\x07 {sign} {run}", bodies) == "not_drawn"
    assert problem_of(f"{sign} {run}", bodies) == "sign"


def test_a_text_of_twelve_thousand_characters_is_the_longest_a_run_takes() -> None:
    """protects=the limit the proposer is told, "at most 12,000
    characters", is the limit the harness holds, at its edge: a text of
    that length is taken and one character more is not (T2-11, "A
    candidate that is not used");
    fails_when=a text of exactly 12,000 characters has the problem
    `too_long`, a text of 12,001 has no problem or another, the length is
    counted in bytes and not in characters, or the constant is another
    number than 12,000;
    no_claim=the texts hold no sign's words and are held against no
    rule's body.
    """
    longest = "a sentence. " * 1_000
    assert len(longest) == 12_000
    assert problem_of(longest, ()) is None
    assert problem_of(longest + "a", ()) == "too_long"
    # Characters, and not the bytes they take.
    wide = chr(0xE9) * 12_000
    assert len(wide.encode("utf-8")) == 24_000
    assert problem_of(wide, ()) is None
    assert problem_of(wide + chr(0xE9), ()) == "too_long"
    assert MAX_CANDIDATE_CHARS == 12_000


def test_a_text_with_a_problem_is_not_sent_and_scores_nothing(
    world: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=a text with a problem is sent to no model, also where it
    reaches a rollout by another way than the engine: a second lock on
    the same door (T2-11);
    fails_when=`Task.rollout` handed a text with a problem sends a
    request, reserves an attempt, gives another class than `not_used` or
    a score above nothing, or stops the run; or a text with none after it
    is not asked;
    no_claim=the engine lets no such text through, so this is not
    expected to turn in a run.
    """
    transport = Scripted(world)
    task = task_for(world, files, transport)
    case = world.of_set("dev")[0]
    for place, (text, problem) in enumerate(
        (
            (INSTRUCTIONS_V1 + "\x07", "not_drawn"),
            (INSTRUCTIONS_V1 + "\n" + inspection_cases.SIGNS[0], "sign"),
            ("a" * (MAX_CANDIDATE_CHARS + 1), "too_long"),
            (INSTRUCTIONS_V1 + "\n" + max(task.bodies, key=len)[:40], "rule_wording"),
        ),
        start=1,
    ):
        assert task.candidate_problem(text) == problem
        rolled = task.rollout(case["id"], text)
        assert (rolled.grade, rolled.sent, rolled.score) == (NOT_USED, False, 0.0)
        assert rolled.number == place and rolled.text == text
        assert problem in rolled.feedback
    assert transport.got == []
    assert not files.spend_ledger.exists() or (
        read_ledger(files.spend_ledger).attempts == {}
    )
    assert not task.stop.is_set
    rolled = task.rollout(case["id"], INSTRUCTIONS_V1)
    assert rolled.grade == RIGHT and rolled.sent and rolled.number == 5
    assert len(transport.photographed) == 1
    lines = jsonl(task.rollouts)
    assert [line["class"] for line in lines] == [NOT_USED] * 4 + [RIGHT]
    assert [line["sent"] for line in lines] == [False] * 4 + [True]
    assert [line["cost_microusd"] for line in lines] == [0] * 4 + [CALL_MICRO]
    assert (task.made, task.sent) == (5, 1)


# --- T2-9: what stops a run, in a rollout ----------------------------------------------


def stopped_by(task: tuned.Task, case: Json) -> TuneStopped:
    with pytest.raises(TuneStopped) as raised:
        task.rollout(case["id"], INSTRUCTIONS_V1)
    return raised.value


# What the project's own model class says of a call that timed out.
TIMED_OUT = (
    "the call timed out with no answer; the request may still be running at "
    "the provider"
)


@pytest.mark.parametrize(
    ("reply", "reason", "requests"),
    [
        (
            api_error(401, "authentication_error"),
            "the API answered 401 (authentication_error)",
            1,
        ),
        (
            api_error(500, "api_error"),
            "a call failed after its last attempt: the API answered 500 (server error)",
            MAX_ATTEMPTS,
        ),
        (
            api_error(429, "rate_limit_error"),
            "a call failed after its last attempt: the API answered 429 (rate limit)",
            MAX_ATTEMPTS,
        ),
        (httpx2.ReadTimeout("the read timed out"), TIMED_OUT, 1),
    ],
)
def test_what_goes_wrong_in_a_rollout_stops_the_run_with_its_own_reason(
    world: TuneWorld,
    files: AgentFiles,
    marker_key: str,
    reply: Any,
    reason: str,
    requests: int,
) -> None:
    """protects=a text's score does not rest on the provider's weather,
    and no case is scored where the run cannot go on: a credential the
    provider refuses, a call that failed after its last attempt and a
    call with no answer each stop the run, by the reason the eval gives
    (T2-9);
    fails_when=a rollout whose call is answered 401, 500 or 429 three
    times, or times out, returns a class, the run's stop is not set or
    holds another reason, a call is tried another number of times, the
    error raised carries another error with it, or a rollout after the
    stop sends a request;
    no_claim=a transport stands in for the provider.
    """
    case, other = world.of_set("dev")[:2]
    transport = Scripted(
        world, photographs=lambda asked, text: reply if asked is case else None
    )
    task = task_for(world, files, transport)
    raised = stopped_by(task, case)
    assert raised.reason == reason == str(raised) == task.stop.reason
    assert raised.__cause__ is None and raised.__suppress_context__
    assert task.stop.error is None
    assert len(transport.photographed) == requests
    # Once the stop is set, nothing more is sent.
    again = stopped_by(task, other)
    assert again.reason == reason and len(transport.photographed) == requests
    assert task.made == 1
    # The rollout that stopped the run is written without a class.
    task.close()
    (line,) = jsonl(task.rollouts)
    assert line["class"] is None and line["sent"] is True and line["rollout"] == 1
    assert line["case"] == case["id"] and line["set"] == "dev"
    task.close()
    assert len(jsonl(task.rollouts)) == 1


def test_the_guards_refusal_stops_the_run_and_sends_nothing(
    world: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=a run that reaches its own limit is refused its next call
    and stops: the limit is the guard's, and a text is not scored 0 for
    the money that ran out (T2-9);
    fails_when=a rollout the guard refuses returns a class, sends a
    request, leaves a line in the ledger, or the run's stop holds another
    reason than the guard's own;
    no_claim=the limit here is under one call's worst case.
    """
    transport = Scripted(world)
    task = task_for(world, files, transport, run_max_micro=1_000)
    raised = stopped_by(task, world.of_set("dev")[0])
    assert "past its limit of 0.001000" in raised.reason
    assert raised.reason == task.stop.reason
    assert transport.got == []
    assert read_ledger(files.spend_ledger).attempts == {}
    task.close()
    (line,) = jsonl(task.rollouts)
    assert line["class"] is None and line["sent"] is False


def test_an_error_of_no_known_class_stops_the_run_by_its_class_alone(
    world: TuneWorld,
    files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=an error nobody foresaw stops the run and tells a terminal
    nothing but its class: its text may hold what a model wrote, so it
    goes whole to a file of the run's folder and nowhere else (T2-9);
    fails_when=a rollout in which the grading raises a `KeyError` returns
    a class, the run's stop holds a word of the error's text, the error
    kept for the file lacks the text or its traceback, the error raised
    for the case carries the first error in tow, its formatted traceback
    holds a word of the text, or its `__suppress_context__` is not set;
    no_claim=the grading is made to raise for the length of this test.
    """

    def raises(*handed: Any) -> None:
        raise KeyError(MARKED)

    monkeypatch.setattr(tuned, "grade_case", raises)
    transport = Scripted(world)
    task = task_for(world, files, transport)
    raised = stopped_by(task, world.of_set("dev")[0])
    assert raised.reason == "KeyError" == task.stop.reason == str(raised)
    assert raised.__cause__ is None and raised.__suppress_context__ is True
    shown = "".join(traceback.format_exception(raised))
    assert "ZEBRA" not in shown and "ORCHARD" not in shown
    assert "ZEBRA" not in repr(raised)
    # The whole error, for the run's folder.
    kept = task.stop.error
    assert kept is not None and MARKED in kept and "Traceback" in kept
    assert "KeyError" in kept and "raises" in kept
    assert len(transport.photographed) == 1


def test_an_interrupt_passes_the_rollouts_guard(
    world: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=a person's second Ctrl-C is not swallowed by the guard
    that stops a run for every other error: an interrupt is no
    `Exception` (T2-9);
    fails_when=a `KeyboardInterrupt` raised inside a rollout is caught,
    turned into a stop, or raised as the harness's own error;
    no_claim=the interrupt is raised by the transport, and no signal is
    sent here.
    """
    transport = Scripted(world, photographs=lambda case, text: KeyboardInterrupt())
    task = task_for(world, files, transport)
    with pytest.raises(KeyboardInterrupt):
        task.rollout(world.of_set("dev")[0]["id"], INSTRUCTIONS_V1)
    assert not task.stop.is_set


def test_a_stop_during_the_pause_between_two_attempts_ends_the_call(
    world: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=after the stop no request is begun, a call's own second
    and third attempts among them: the pause looks at the stop before it
    waits and again after (T2-9);
    fails_when=a stop that is set while a call waits for its second
    attempt is followed by that attempt, the pause waits where the stop
    was set before it, or the pause does not wait at all where no stop is
    set;
    no_claim=the wait is a function the test hands in, which sets the
    stop itself in the place of a person's interrupt.
    """
    waits: list[float] = []
    stops: list[tuned.Task] = []

    def wait(seconds: float) -> None:
        waits.append(seconds)
        for task in stops:
            task.stop.set("interrupted")

    case = world.of_set("dev")[0]
    transport = Scripted(
        world, photographs=lambda asked, text: api_error(500, "api_error")
    )
    task = task_for(world, files, transport, pause=wait)
    # With no stop the pause waits, and three attempts are made.
    raised = stopped_by(task, case)
    assert waits == [5.0, 30.0] and len(transport.photographed) == 3
    assert raised.reason.startswith("a call failed after its last attempt")

    # A stop set while the first pause waits: no second attempt. The first
    # task's run has ended, and with it its hold on the ledger.
    assert task.guard is not None
    task.guard.unlock()
    waits.clear()
    second = Scripted(
        world, photographs=lambda asked, text: api_error(500, "api_error")
    )
    stopped_in_the_wait = task_for(
        world, files, second, pause=wait, run_id="20261203T110000000000Z"
    )
    stops.append(stopped_in_the_wait)
    raised = stopped_by(stopped_in_the_wait, case)
    assert raised.reason == "interrupted" == stopped_in_the_wait.stop.reason
    assert waits == [5.0] and len(second.photographed) == 1
    # A stop set before the pause: it does not wait.
    waits.clear()
    with pytest.raises(TuneStopped):
        stopped_in_the_wait.pause(1.0)
    assert waits == []


def test_the_runs_stop_keeps_its_first_reason() -> None:
    """protects=a run says why it stopped first: what came after the stop
    is the stop's own doing (T2-9);
    fails_when=a second setting of the stop changes its reason or the
    error kept beside it, a stop that was never set gives a reason, or
    the error raised for it has another text than the reason;
    no_claim=none.
    """
    stop = Stop()
    assert (stop.is_set, stop.reason, stop.error) == (False, None, None)
    stop.set("the first reason")
    stop.set("a second reason", KeyError(MARKED))
    assert (stop.is_set, stop.reason, stop.error) == (True, "the first reason", None)
    assert str(stop.stopped()) == "the first reason"
    by_class = Stop()
    try:
        raise ValueError(MARKED)
    except ValueError as error:
        by_class.set("ValueError", error)
    by_class.set("later")
    assert by_class.reason == "ValueError"
    assert by_class.error is not None and MARKED in by_class.error


# --- A home with no number, and the rollouts' file -------------------------------------


def test_a_home_with_no_number_is_not_sent(
    world: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=a home whose street begins with no digit has no number to
    hold a picture to: its photograph is not sent, as in the eval, and
    the case is graded as the eval grades it (T2-4);
    fails_when=a rollout of such a home sends a request, is not graded,
    or is written as sent;
    no_claim=the made-up world has no such home: one case's number is
    taken away for the length of this test.
    """
    transport = Scripted(world)
    task = task_for(world, files, transport)
    case = world.first("dev", "clean")
    prepared = dict(task.prepared)
    prepared[case["id"]] = dataclasses.replace(prepared[case["id"]], number=None)
    task.prepared = prepared
    rolled = task.rollout(case["id"], INSTRUCTIONS_V1)
    assert transport.got == [] and rolled.sent is False
    assert rolled.grade == "unusable" and rolled.score == 0.0
    assert rolled.outputs == {
        "came_to": "handed to a person: no_number",
        "reply": f"none: {REASONS['no_number']}",
    }
    (line,) = jsonl(task.rollouts)
    assert (line["sent"], line["class"]) == (False, "unusable")
    assert line["cost_microusd"] == 0
    assert (task.made, task.sent) == (1, 0)
    assert set(CLASSES) >= {rolled.grade}


# --- The model that proposes -----------------------------------------------------------


def test_a_proposal_is_one_call_of_the_projects_own_client(
    world: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=a proposal is paid for and counted as every other call of
    the project is: one request of the project's own client, reserved
    before it is sent and settled after, with the system text as one
    block and the user text as it is ("The proposing");
    fails_when=a proposing request holds a cache marker, a second system
    block, a tool or another user text, asks for another number of tokens
    than 8,000 or another effort than `high`, is not reserved under the
    purpose it is handed, or its reply's text and token counts are not
    what the call returned;
    no_claim=a transport stands in for the provider.
    """
    transport = Scripted(world, proposals=["A new text.\nIts second line."])
    model_module.testing_transport = transport
    guard = held(files)
    model = build_reflection_model(MODEL, guard)
    assert isinstance(model, ReflectionModel) and model.model_id == MODEL
    system = "Your input fields are: the proposer's own."
    user = "[[ ## current_instruction ## ]]\nRead the picture."
    purpose = {"run": RUN_ID, "proposal": "1"}
    proposed = model.propose(system, user, purpose)
    assert proposed == Proposed(
        text="A new text.\nIts second line.",
        no_text=None,
        input_tokens=200,
        output_tokens=100,
    )
    (got,) = transport.got
    assert got.proposing
    sent = got.sent
    assert sent["system"] == [{"type": "text", "text": system}]
    assert sent["messages"] == [{"role": "user", "content": user}]
    assert sent["max_tokens"] == REFLECTION_MAX_TOKENS == 8_000
    assert sent["model"] == MODEL and "tools" not in sent
    assert sent["output_config"]["effort"] == "high"
    schema = json.dumps(sent["output_config"])
    assert "new_instruction" in schema
    (attempt,) = read_ledger(files.spend_ledger).attempts.values()
    assert attempt.purpose == purpose and attempt.cost_micro == PROPOSING_MICRO
    assert attempt.amount_micro == len(got.body) * 5 + 8_000 * 20


@pytest.mark.parametrize(
    ("reply", "no_text"),
    [
        (proposal("cut", stop_reason="max_tokens"), "truncated"),
        (proposal("no", stop_reason="refusal"), "refused"),
        (message("this is no JSON object", usage=PROPOSING_USAGE), "unparsed"),
        (message({"another_field": "a text"}, usage=PROPOSING_USAGE), "unparsed"),
    ],
)
def test_a_proposal_that_is_none_says_how_it_ended(
    world: TuneWorld,
    files: AgentFiles,
    marker_key: str,
    reply: httpx2.Response,
    no_text: str,
) -> None:
    """protects=a reply that is no proposal is told from one that is, by
    how the call says it ended, and nothing of it is taken for a text
    ("The proposing");
    fails_when=a reply that was cut off, refused or does not parse gives
    a text, or is named otherwise than `truncated`, `refused` or
    `unparsed`;
    no_claim=a transport stands in for the provider.
    """
    transport = Scripted(world, proposals=[reply])
    model_module.testing_transport = transport
    model = build_reflection_model(MODEL, held(files))
    proposed = model.propose("Your input fields are:", "a user text", {"run": RUN_ID})
    assert (proposed.text, proposed.no_text) == (None, no_text)


def test_a_proposing_request_that_is_too_large_is_not_sent(
    world: TuneWorld, files: AgentFiles, marker_key: str
) -> None:
    """protects=the most a proposal can cost is known before a run
    starts: a request above 100,000 bytes is not sent and not reserved
    for, and one call of the largest size costs 0.66 dollars at the price
    table's row ("The proposing", "Money");
    fails_when=a body over the limit is sent or reserved for, is named
    otherwise than `too_large`, a body under it is not sent, or the
    largest call is another amount than 100,000 bytes at the cache-write
    price and 8,000 tokens at the output price;
    no_claim=the price table's row is the one written on 2026-11-26.
    """
    transport = Scripted(world, proposals=["A text."])
    model_module.testing_transport = transport
    model = build_reflection_model(MODEL, held(files))
    large = model.propose("Your input fields are:", "x" * MAX_REFLECTION_BYTES, {})
    assert (large.text, large.no_text) == (None, "too_large")
    assert transport.got == []
    assert read_ledger(files.spend_ledger).attempts == {}
    small = model.propose("Your input fields are:", "x" * 90_000, {})
    assert small.text == "A text." and len(transport.got) == 1
    assert MAX_REFLECTION_BYTES == 100_000
    assert largest_reflection_micro(MODEL) == 100_000 * 5 + 8_000 * 20 == 660_000
    with pytest.raises(UnknownPrice):
        largest_reflection_micro("a-model-with-no-price")


def test_the_proposing_model_is_built_as_the_agents_models_are(
    files: AgentFiles, marker_key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the model that proposes can be called only behind the
    spend guard and, under HA_TESTING, only with a transport handed to
    it; the stand-in proposes nothing and calls nothing ("The proposing");
    fails_when=the stand-in gives a proposal, a model that is paid for is
    built with no guard or, under HA_TESTING, with no transport, a model
    with no row in the price table is built, the model waits another
    time than 300 seconds, or its refusals name another sender;
    no_claim=the timeout is read from the client the model built.
    """
    stand_in = build_reflection_model(STAND_IN_MODEL, None)
    assert stand_in.model_id == STAND_IN_MODEL
    with pytest.raises(RunStopped) as none:
        stand_in.propose("a system text", "a user text", {})
    assert none.value.reason == "the stand-in proposes no text"
    with pytest.raises(ModelUnavailable, match="only behind a guard"):
        build_reflection_model(MODEL, None)
    guard = held(files)
    # No transport was handed in.
    assert model_module.testing_transport is None
    with pytest.raises(ModelUnavailable, match="only with an HTTP transport"):
        build_reflection_model(MODEL, guard)
    transport = httpx2.MockTransport(lambda request: proposal("A text."))
    monkeypatch.setattr(model_module, "testing_transport", transport)
    with pytest.raises(UnknownPrice):
        build_reflection_model("a-model-with-no-price", guard)
    model = build_reflection_model(MODEL, guard)
    assert isinstance(model, ReflectionModel)
    assert model._client.timeout == reflection.REFLECTION_TIMEOUT_SECONDS == 300.0
    assert model._client.max_retries == 0
    assert model._hooks.sender == "the tuning harness"
    assert model._hooks.max_body_bytes == MAX_REFLECTION_BYTES
    assert "12,000 characters" in ADDITIONAL and len(ADDITIONAL) < 1_000

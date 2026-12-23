"""The eval of the architectural request agent on its second golden file
(docs/specs/m4-8-4-instructions-after-the-trial.md, sections 4 and 5), with a
transport in the provider's place: which text a run is made with, the order of the
sets, where the builder is told to stop, and the comparison it ends with. No test
calls a model.

The cases are made in `architectural_second_support.py`, which also stands in for
the module that writes the real file: no test here reads a case or a wording of it.
No test of this file asks for a database.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx2
import pytest

from agents import architectural_request_eval, silence_words, tracing
from agents import model as model_module
from agents.architectural_request import documents_text, request_text
from agents.architectural_request_eval import SECOND_FILE_VERSIONS
from agents.architectural_request_model import (
    CURRENT_ARCHITECTURAL_PROMPT,
    INSTRUCTIONS_V2,
    INSTRUCTIONS_V3,
    INSTRUCTIONS_V4,
)
from agents.architectural_request_record import render_document
from agents.files import AgentFiles
from agents.spend import append_line
from agents.tests import architectural_second_support as second
from agents.tests.architectural_request_eval_support import (
    CALL_MICRO,
    MODEL,
    NOTHING,
    USAGE,
    replies,
    write_request_world,
)
from agents.tests.support import CannedTransport, Ran, jsonl, manage, message, run_id_of
from agents.tests.tracing_support import StandInTracer

Json = dict[str, Any]
Answer = Callable[[httpx2.Request], httpx2.Response]
PIN = "ARCHITECTURAL_GOLDEN_2_SHA256"
V2, V3 = {"--prompt": "v2"}, {"--prompt": "v3"}
V4 = {"--prompt": "v4"}
ENOUGH = {"--max-usd": "12"}


@dataclass
class SecondWorld:
    """A folder with the world's files and a second golden file made here."""

    folder: Path
    golden: Path
    cases: list[Json]

    def of_set(self, set_name: str) -> list[Json]:
        return [case for case in self.cases if case["set"] == set_name]

    def write(self, cases: list[Json]) -> None:
        second.write_second(self.golden, cases)


@pytest.fixture
def made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SecondWorld:
    monkeypatch.setattr(
        architectural_request_eval, "SECOND_CASES_MODULE", second.__name__
    )
    folder = write_request_world(tmp_path / "world").folder
    golden = folder / "second-fixture.jsonl"
    world = SecondWorld(folder, golden, second.second_file())
    world.write(world.cases)
    return world


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch, marker_key: str) -> CannedTransport:
    transport = CannedTransport()
    monkeypatch.setattr(model_module, "testing_transport", transport)
    monkeypatch.setattr(
        architectural_request_eval, "wait_between_attempts", lambda seconds: None
    )
    return transport


def answers(
    world: SecondWorld,
    set_name: str,
    changed: Mapping[str, Json] | None = None,
    usage: Json = USAGE,
    failing: Sequence[str] = (),
) -> Answer:
    """Answers each request of a run with the right reading of its case, or with
    what a test gives in its place, or with an error 529 where the case is one of
    `failing`."""
    by_text = {}
    for case in world.of_set(set_name):
        request = second.request_of_2(case)
        by_text[documents_text(request), request_text(request)] = case
    assert len(by_text) == len(world.of_set(set_name))

    def reply(request: httpx2.Request) -> httpx2.Response:
        sent = json.loads(request.read())
        case = by_text[sent["system"][1]["text"], sent["messages"][0]["content"]]
        if case["id"] in failing:
            return httpx2.Response(529, json={"type": "error"})
        right = second.right_reading_2(case).model_dump(mode="json")
        return message((changed or {}).get(case["id"], right), usage=usage)

    return reply


def run(world: SecondWorld, set_name: str, **options: str) -> Ran:
    arguments = {
        "--dir": str(world.folder),
        "--set": set_name,
        "--max-usd": "3",
        "--golden": str(world.golden),
        **options,
    }
    return manage(
        "eval_architectural_request_agent",
        *(piece for pair in arguments.items() for piece in pair),
    )


def record_of(files: AgentFiles) -> list[Json]:
    return jsonl(files.architectural_request_runs_record)


def missing_some(world: SecondWorld, set_name: str, many: int) -> dict[str, Json]:
    """Replies that find nothing, for the first cases of a set that hold something
    to find."""
    return {case["id"]: NOTHING for case in world.of_set(set_name)[:many]}


def tune(
    world: SecondWorld,
    api: CannedTransport,
    prompt: Mapping[str, str],
    missed: int = 0,
    usage: Json = USAGE,
) -> Ran:
    api.replies = [answers(world, "dev-2", missing_some(world, "dev-2", missed), usage)]
    ran = run(world, "dev-2", **prompt)
    assert ran.exit_code == 0, ran.output
    return ran


# --- Which text -----------------------------------------------------------------------


def test_a_set_of_the_second_file_names_its_text_and_no_other_set_takes_one(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=`--prompt v2` or `v3`, for the second file alone: a run on it says
    which text it is of, and that text is what is sent; a set of the first file
    runs with the version in use;
    fails_when=a run on the second file takes a text by default, one on the first
    takes another than the one in use, version 1 is taken, or another text is
    sent than the one that is named;
    no_claim=nothing of what a text makes a model do.
    """
    assert SECOND_FILE_VERSIONS == ("v2", "v3", "v4")
    refused = run(made, "dev-2")
    assert refused.exit_code == 1
    assert (
        "names its version of the instructions: --prompt v2 or v3 or v4"
        in refused.output
    )
    for set_name in ("dev", "test", "holdout-a"):
        refused = run(made, set_name, **V3)
        assert refused.exit_code == 1
        assert "--prompt is for the sets of the second golden file alone" in (
            refused.output
        )
    first = run(made, "dev-2", **{"--prompt": "v1"})
    assert first.exit_code == 1 and "invalid choice: 'v1'" in first.output
    assert api.requests == [] and record_of(files) == []
    for prompt, instructions in ((V2, INSTRUCTIONS_V2), (V3, INSTRUCTIONS_V3)):
        tune(made, api, prompt, missed=10)
        sent = json.loads(api.bodies[-1])
        assert sent["system"][0]["text"] == instructions
        assert record_of(files)[-1]["prompt_version"] == prompt["--prompt"]
    assert CURRENT_ARCHITECTURAL_PROMPT.version == "v2"


# --- The whole order ------------------------------------------------------------------


def test_the_sets_from_dev_2_to_the_comparison(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the order of section 4 from its first run to its last: both texts on
    `dev-2`, the later one once on `test-2`, and after its pass version 2 once on
    `compare-2`, whose run ends with the comparison, case by case, and leaves it in
    the record;
    fails_when=a step opens before the one it waits for, a set is run twice, the
    comparison is of other cases, or `compare-2` is said to pass or to fail;
    no_claim=the replies are made here, and show nothing of either text.
    """
    refused = run(made, "test-2", **V3, **ENOUGH)
    assert "no completed live run of dev-2 with version 2" in refused.output
    refused = run(made, "compare-2", **V2, **ENOUGH)
    assert "before the measurement on test-2 has been made" in refused.output
    tune(made, api, V2, missed=10)
    refused = run(made, "test-2", **V3, **ENOUGH)
    assert "the record shows no completed live run of dev-2 with" in refused.output
    tune(made, api, V3)
    before = record_of(files)
    refused = run(made, "test-2", **V2, **ENOUGH)
    assert "version 2 is not run on it" in refused.output
    assert record_of(files) == before

    # Version 3 misses one case that version 2 will have right.
    api.replies = [answers(made, "test-2", missing_some(made, "test-2", 1))]
    ran = run(made, "test-2", **V3, **ENOUGH)
    assert ran.exit_code == 0, ran.output
    assert "passed: the marks are 14 rows" in ran.output
    assert "says nothing of how often the agent is right on a real" in ran.output
    closing = record_of(files)[-1]
    assert (closing["set"], closing["passed"], closing["reached"]) == (
        "test-2",
        True,
        120,
    )
    assert (
        closing["classes"]["test-2-001"] == "missed" and len(closing["classes"]) == 120
    )
    refused = run(made, "test-2", **V3, **ENOUGH)
    assert refused.exit_code == 1 and "test-2 is spent" in refused.output
    refused = run(made, "compare-2", **V3, **ENOUGH)
    assert "with this very fixed text" in refused.output

    # Of the 68, version 2 misses the seven after the first.
    missed = {case["id"]: NOTHING for case in made.of_set("compare-2")[1:8]}
    api.replies = [answers(made, "compare-2", missed)]
    ran = run(made, "compare-2", **V2, **ENOUGH)
    assert ran.exit_code == 0, ran.output
    assert "compare-2 is held to no mark" in ran.output
    assert (
        f"compared with run {closing['run']} on test-2, 68 cases: both right 60, only "
        "the later version right 7, only version 2 right 1, neither right 0"
    ) in ran.output
    assert "the later version is better: with 1 that version 2 alone" in ran.output
    last = record_of(files)[-1]
    assert (last["set"], last["completed"], last["passed"]) == ("compare-2", True, None)
    assert last["comparison"]["with"] == closing["run"]
    assert last["comparison"]["better"] is True
    assert last["comparison"]["without_elevations"]["cases"] == 63
    for name, counts in (("first_planned", (42, 7, 1)), ("added", (26, 0, 0))):
        part = last["comparison"][name]
        assert (part["cases"], part["only_new"], part["only_old"]) == counts, name
    assert "of the cases first planned alone" in ran.output
    assert "of the cases added on 2026-12-23 alone" in ran.output
    assert json.loads(api.bodies[-1])["system"][0]["text"] == INSTRUCTIONS_V2
    refused = run(made, "compare-2", **V2)
    assert "compare-2 is spent" in refused.output
    page = files.architectural_request_runs_document.read_text()
    assert page == render_document(record_of(files))
    assert "- The later version is better" in page
    # Neither an owner's text nor a clause is in the record or was printed.
    for kept in (ran.output, page, files.architectural_request_runs_record.read_text()):
        assert "ochre" not in kept and "Committee" not in kept


def test_version_4_takes_the_place_of_version_3(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a text that was mended after its run of `dev-2` is the later version
    in the place of the one before: it runs on `dev-2` after version 2, `test-2`
    waits for its own run there and not for another text's, and `compare-2` sets
    version 2 beside it;
    fails_when=the run of version 3 opens `test-2` for version 4, or version 4 is
    refused where version 3 was not;
    no_claim=that version 3 is not run on `test-2` in its place is the builder's
    to see to: the set is run once, for whichever comes first.
    """
    tune(made, api, V2, missed=5)
    tune(made, api, V3, missed=3)
    refused = run(made, "test-2", **V4, **ENOUGH)
    assert refused.exit_code == 1
    assert "no completed live run of dev-2 with the model" in refused.output
    tune(made, api, V4)
    assert json.loads(api.bodies[-1])["system"][0]["text"] == INSTRUCTIONS_V4
    api.replies = [answers(made, "test-2")]
    ran = run(made, "test-2", **V4, **ENOUGH)
    assert ran.exit_code == 0, ran.output
    refused = run(made, "test-2", **V3, **ENOUGH)
    assert "test-2 is spent" in refused.output
    refused = run(made, "compare-2", **V3, **ENOUGH)
    assert "for version 2 alone" in refused.output
    api.replies = [answers(made, "compare-2")]
    ran = run(made, "compare-2", **V2, **ENOUGH)
    assert ran.exit_code == 0 and "compared with run" in ran.output


def test_a_failed_test_2_ends_the_measuring(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of `test-2` that misses one mark fails: it says which by its
    number, exits 1, gives the one section behind three wrong answers, and
    `compare-2` stays shut;
    fails_when=a failed run exits 0 or opens the comparison;
    no_claim=each mark's own edge is the grader's test.
    """
    # Three cases where nobody is said to maintain the part, each with a sentence
    # on another part that the reply takes for it, and none beside a rule for
    # another kind of change, where it would miss that mark as well.
    wrong: dict[str, Json] = {}
    for case in made.of_set("test-2"):
        if (
            case["upkeep"]["state"] == "none"
            and case["other_rule"] is None
            and len(wrong) < 3
        ):
            right = second.right_reading_2(case).model_dump(mode="json")
            section = {
                "document": "D1",
                "section": "5.9",
                "quotation": "Each Owner keeps a gate shut.",
            }
            case["changes"].append(
                {
                    "document": second.DECLARATION,
                    "section": "5.9",
                    "heading": "Gates",
                    "body": section["quotation"],
                }
            )
            case["wordings"]["sections"].append("gates")
            wrong[case["id"]] = {**right, "upkeep": {**section, "who": "owner"}}
    assert len(wrong) == 3
    made.write(made.cases)
    tune(made, api, V2, missed=10)
    tune(made, api, V3)
    api.replies = [answers(made, "test-2", wrong)]
    ran = run(made, "test-2", **V3, **ENOUGH)
    assert ran.exit_code == 1, ran.output
    assert (
        "failed: the marks are 14 rows\n  8. who maintains, stated wrongly: 3, and at "
        "most 2 are allowed\n"
    ) in ran.output
    # Three wrong answers, and one section behind them.
    assert "wrong answers, by the section each stands on: section " in ran.output
    assert list(record_of(files)[-1]["numbers"]["wrong_by_section"].values()) == [3]
    refused = run(made, "compare-2", **V2)
    assert refused.exit_code == 1
    assert "failed, which ends the measuring" in refused.output


# --- Where the builder stops ----------------------------------------------------------


@pytest.mark.parametrize(("missed", "is_open"), [(4, True), (3, False)])
def test_version_2_with_27_of_30_right_stops_the_builder(
    made: SecondWorld,
    files: AgentFiles,
    api: CannedTransport,
    missed: int,
    is_open: bool,
) -> None:
    """protects=the stop rule of section 4, said by the run itself and held by the
    next one: with 27 right nothing is marked and `test-2` is refused;
    fails_when=the run of `dev-2` ends without saying it, says it at 26, or `test-2`
    opens after it;
    no_claim=the run of `dev-2` still exits 0, since it reached its end.
    """
    ran = tune(made, api, V2, missed=missed)
    told = f"STOP: version 2 has {30 - missed} of the 30 cases of dev-2 right"
    assert (told in ran.output) is not is_open
    before, asked = record_of(files), len(api.requests)
    api.replies = [answers(made, "dev-2")]
    later = run(made, "dev-2", **V3)
    assert (later.exit_code == 0) is is_open and "STOP" not in later.output
    api.replies = [answers(made, "test-2")]
    ran = run(made, "test-2", **V3, **ENOUGH)
    assert (ran.exit_code == 0) is is_open, ran.output
    if not is_open:
        assert "the cases are too easy: nothing more is spent" in ran.output
        assert record_of(files) == before and len(api.requests) == asked


def test_a_call_over_seven_cents_stops_the_builder(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a call of `dev-2` over 7 cents is said by a whole run and closes
    `test-2`;
    fails_when=it goes unsaid, or `test-2` opens;
    no_claim=a run that is not whole is the test below.
    """
    dear = {**USAGE, "output_tokens": 2_500}
    dearest = CALL_MICRO + (2_500 - 400) * 20
    assert dearest == 74_200
    tune(made, api, V2, missed=10)
    ran = tune(made, api, V3, usage=dear)
    assert "STOP: the dearest call of run" in ran.output
    assert record_of(files)[-1]["dearest_call_microusd"] == dearest
    refused = run(made, "test-2", **V3, **{"--max-usd": "20"})
    assert refused.exit_code == 1
    assert "the builder stops and brings a new price" in refused.output


@pytest.mark.parametrize(
    ("prompt", "options"),
    [(V3, {"--limit": "1"}), (V2, {"--limit": "1"}), (V3, {"--max-usd": "1.2"})],
)
def test_a_call_over_seven_cents_in_a_run_that_is_not_whole_is_kept(
    made: SecondWorld,
    files: AgentFiles,
    api: CannedTransport,
    prompt: Mapping[str, str],
    options: Mapping[str, str],
) -> None:
    """protects=the dearest call of a run of `dev-2` that stopped or was made under
    `--limit` stands in the record, and one over 7 cents closes `dev-2` for the
    later text and `test-2`, as one of a whole run does;
    fails_when=such a run leaves nothing to refuse by, or its line stands for a
    completed run;
    no_claim=a run that is killed writes no line: the ledger alone has its calls.
    """
    tune(made, api, V2, missed=10)
    tune(made, api, V3)
    api.replies = [answers(made, "dev-2", usage={**USAGE, "output_tokens": 2_500})]
    ran = run(made, "dev-2", **prompt, **options)
    assert "STOP: the dearest call of run" in ran.output, ran.output
    line = record_of(files)[-1]
    assert (line["event"], line["dearest_call_microusd"]) == ("ended", 74_200)
    assert "classes" not in line and 0 < line["reached"] < 30
    page = files.architectural_request_runs_document.read_text()
    assert f"- It ended after {line['reached']} cases. Dearest settled" in page
    before, asked = record_of(files), len(api.requests)
    for set_name in ("dev-2", "test-2"):
        refused = run(made, set_name, **V3, **{"--max-usd": "20"})
        assert refused.exit_code == 1
        assert "the builder stops and brings a new price" in refused.output
    assert record_of(files) == before and len(api.requests) == asked


def test_calls_that_failed_never_speak_for_the_later_text(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=calls that brought no reply are no evidence: five errors 529 of
    version 2 on `compare-2`, with everything else right, show nothing for the
    later text, and the run says how many there were;
    fails_when=a failed call counts as a case version 2 has wrong;
    no_claim=a reply that came and was no answer is still not right.
    """
    tune(made, api, V2, missed=10)
    tune(made, api, V3)
    api.replies = [answers(made, "test-2")]
    assert run(made, "test-2", **V3, **ENOUGH).exit_code == 0
    assert record_of(files)[-1]["failed_calls"] == []
    failing = [case["id"] for case in made.of_set("compare-2")[:5]]
    api.replies = [answers(made, "compare-2", failing=failing)]
    ran = run(made, "compare-2", **V2, **ENOUGH)
    assert ran.exit_code == 0, ran.output
    last = record_of(files)[-1]
    assert last["failed_calls"] == failing
    assert last["comparison"]["better"] is False
    assert last["comparison"]["all"]["only_new"] == 0
    said = "cases whose call failed: 0 of the later version and 5 of version 2"
    assert said in ran.output
    page = files.architectural_request_runs_document.read_text()
    assert f"- C{said[1:]}" in page


def test_failed_calls_of_version_2_on_dev_2_settle_nothing(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=24 right and 3 failed calls of version 2 neither open the way nor
    stop the builder for good: the run says that nothing is settled, version 3 is
    refused, and a whole run of version 2 without that doubt opens it;
    fails_when=errors of the provider make the cases look hard enough, or shut
    `test-2` for good;
    no_claim=26 is the record's test.
    """
    cases = [case["id"] for case in made.of_set("dev-2")]
    missed = missing_some(made, "dev-2", 3)
    api.replies = [answers(made, "dev-2", missed, failing=cases[-3:])]
    ran = run(made, "dev-2", **V2, **ENOUGH)
    assert ran.exit_code == 0 and "STOP" not in ran.output, ran.output
    told = "version 2 has 24 of the 30 cases of dev-2 right"
    assert f"NOT SETTLED: {told}" in ran.output
    for set_name in ("dev-2", "test-2"):
        refused = run(made, set_name, **V3, **ENOUGH)
        assert refused.exit_code == 1 and told in refused.output
    again = tune(made, api, V2, missed=10)
    assert "NOT SETTLED" not in again.output
    tune(made, api, V3)


# --- The same checks ------------------------------------------------------------------


def test_every_run_of_a_measurement_is_made_with_the_same_checks(
    made: SecondWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=each opening line of the second file holds the digest of the
    checks, and a run made after they changed is refused: the later text on
    `dev-2`, `test-2` where either of the two runs of `dev-2` had others, and
    `compare-2` where `test-2` had;
    fails_when=two runs that differ in more than the instructions are compared;
    no_claim=what a model is sent is held by the hashes of the text and the file.
    """

    def with_checks(digest: str) -> None:
        monkeypatch.setattr(architectural_request_eval, "checks_sha256", lambda: digest)

    def refused(set_name: str, prompt: Mapping[str, str], words: str) -> None:
        before = record_of(files)
        ran = run(made, set_name, **prompt, **ENOUGH)
        assert ran.exit_code == 1 and words in ran.output, ran.output
        assert record_of(files) == before

    own = architectural_request_eval.checks_sha256()
    tune(made, api, V2, missed=10)
    assert [line["checks_sha256"] for line in record_of(files)] == [own, own]
    with_checks("f" * 64)
    refused("dev-2", V3, "only with other checks than the code has now")
    tune(made, api, V2, missed=10)
    tune(made, api, V3)
    with_checks(own)
    # Version 2 has a run with these checks, and version 3 has none.
    refused("test-2", V3, "and with the checks as they are now")
    tune(made, api, V3)
    with_checks("9" * 64)
    refused("test-2", V3, "only with other checks than the code has now")
    with_checks(own)
    api.replies = [answers(made, "test-2")]
    assert run(made, "test-2", **V3, **ENOUGH).exit_code == 0
    opened = [line for line in record_of(files) if line.get("event") == "opened"]
    assert [line["checks_sha256"] for line in opened] == [own]
    with_checks("f" * 64)
    refused("compare-2", V2, "was made with other checks than the code has now")


def test_the_digest_moves_with_each_file_of_the_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a change of any file that builds a request, makes a reading or
    grades it is seen, the two writers of the cases among them, and one of the most
    tokens a reply may hold;
    fails_when=a file of the list is not read, or one is not there;
    no_claim=that the list is whole is a person's to see.
    """
    names = architectural_request_eval.CHECK_FILES
    assert {"world/architectural_cases.py", "world/architectural_cases_2.py"} < set(
        names
    )
    for name in names:
        source = Path(architectural_request_eval.__file__).parent.parent / name
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_bytes(source.read_bytes())
    digest = architectural_request_eval.checks_sha256
    assert digest(tmp_path) == digest()
    seen = {digest()}
    for name in names:
        kept = (tmp_path / name).read_bytes()
        (tmp_path / name).write_bytes(kept + b"#\n")
        seen.add(digest(tmp_path))
        (tmp_path / name).write_bytes(kept)
    assert len(seen) == len(names) + 1 == 11
    monkeypatch.setattr(architectural_request_eval, "MAX_TOKENS", 4_001)
    assert digest() not in seen


def test_no_run_is_made_without_the_check_on_needing_approval(
    made: SecondWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=the second file is measured with `speaks_of_need` in the code, or not
    at all;
    fails_when=a run starts on a branch that has not got it;
    no_claim=what that check does is its own tests'.
    """
    monkeypatch.delattr(silence_words, "speaks_of_need")
    for set_name in ("dev-2", "test-2", "compare-2"):
        refused = run(made, set_name, **V2, **ENOUGH)
        assert refused.exit_code == 1
        assert "the check speaks_of_need is not in" in refused.output
    assert api.requests == [] and record_of(files) == []


@pytest.mark.parametrize("options", [{}, {"--limit": "1"}])
def test_a_later_text_waits_on_dev_2_for_version_2(
    made: SecondWorld,
    files: AgentFiles,
    api: CannedTransport,
    options: Mapping[str, str],
) -> None:
    """protects=nothing is spent on version 3 before version 2 has completed `dev-2`
    and said nothing against it, under `--limit` too;
    fails_when=version 3 runs first, after a run of version 2 that did not
    complete, or after a STOP;
    no_claim=version 2 itself may be run again.
    """

    def refused(words: str) -> None:
        before, asked = record_of(files), len(api.requests)
        ran = run(made, "dev-2", **V3, **options)
        assert ran.exit_code == 1 and words in ran.output, ran.output
        assert record_of(files) == before and len(api.requests) == asked

    refused("no completed live run of dev-2 with version 2")
    api.replies = [answers(made, "dev-2")]
    assert run(made, "dev-2", **V2, **{"--limit": "1"}).exit_code == 0
    refused("no completed live run of dev-2 with version 2")
    tune(made, api, V2)
    refused("the cases are too easy")


def test_test_2_needs_room_for_one_and_a_half_times_its_calls(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=`MAX_USD` is at least 180 times the dearest call of the text's own
    run of `dev-2`; with a millionth less nothing is marked spent;
    fails_when=the number of calls or the factor is another, or the dearest call is
    another text's;
    no_claim=an estimate from `dev-2` and no promise.
    """
    tune(made, api, V2, missed=10, usage={**USAGE, "cache_creation_input_tokens": 9})
    tune(made, api, V3)
    before = record_of(files)
    refused = run(made, "test-2", **V3, **{"--max-usd": "5.795999"})
    assert "120 calls at one and a half times" in refused.output
    assert "can cost 5.796000 dollars" in refused.output
    assert "nothing is marked spent" in refused.output
    assert record_of(files) == before
    api.replies = [answers(made, "test-2")]
    ran = run(made, "test-2", **V3, **{"--max-usd": "5.796"})
    assert ran.exit_code == 0, ran.output


def test_compare_2_needs_room_for_its_68_calls(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=`compare-2` opens with 102 times the dearest call of version 2's own
    run of `dev-2`, and not with a millionth less;
    fails_when=it is taken for a set of 120, or priced by the later text's run;
    no_claim=an estimate.
    """
    tune(made, api, V2, missed=10)
    tune(made, api, V3)
    api.replies = [answers(made, "test-2")]
    assert run(made, "test-2", **V3, **ENOUGH).exit_code == 0
    needed = 102 * CALL_MICRO
    assert needed == 3_284_400
    before = record_of(files)
    refused = run(made, "compare-2", **V2, **{"--max-usd": "3.284399"})
    assert "68 calls at one and a half times" in refused.output
    assert record_of(files) == before
    api.replies = [answers(made, "compare-2")]
    ran = run(made, "compare-2", **V2, **{"--max-usd": "3.2844"})
    assert ran.exit_code == 0, ran.output
    assert "the later version is not shown to be better" in ran.output


# --- What a run may not do ------------------------------------------------------------


def test_dev_2_is_never_traced_and_takes_a_limit(
    made: SecondWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=no call on the second file is traced, `dev-2` among them; and
    `--limit` is taken for `dev-2` and for no measured set;
    fails_when=a tracer is handed a call, or a measured set is run in part;
    no_claim=the tracer keeps what it is handed and sends nothing.
    """
    tracer = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", tracer)
    api.replies = [answers(made, "dev-2")]
    ran = run(made, "dev-2", **V2, **{"--limit": "2"})
    assert ran.exit_code == 0, ran.output
    opened, ended = record_of(files)
    assert (opened["set"], opened["limit"]) == ("dev-2", 2)
    assert (ended["event"], ended["reached"]) == ("ended", 2)
    tune(made, api, V2)
    assert (tracer.calls, tracer.closings) == ([], 0)
    for set_name in ("test-2", "compare-2"):
        refused = run(made, set_name, **V3, **{"--limit": "1"})
        assert "--limit is for dev-2 alone" in refused.output


def test_a_set_that_is_not_whole_is_not_run(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=the marks, the stop rule and the comparison are counted over what
    the spec says, or nothing is paid for;
    fails_when=a set with a case fewer is run, or one with a case the checks would
    not bear;
    no_claim=what the real file holds is its own tests'.
    """
    for set_name, said in (
        ("dev-2", "dev-2 is not the set it has to be: cases: 29 and not 30"),
        ("test-2", "cases: 119, and the marks are counted over 120"),
        ("compare-2", "cases: 67 and not 68"),
    ):
        first = made.of_set(set_name)[0]
        made.write([case for case in made.cases if case is not first])
        refused = run(made, set_name, **V3, **ENOUGH)
        assert refused.exit_code == 1 and said in refused.output, refused.output
        made.write(
            [{**case, "broken": True} if case is first else case for case in made.cases]
        )
        refused = run(made, set_name, **V3, **ENOUGH)
        assert f"{first['id']}: the agent's checks would not let" in refused.output
    assert api.requests == [] and record_of(files) == []


def test_an_id_that_two_cases_have_keeps_a_set_from_being_run(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=each case is counted once: a set with an id twice is refused, though
    its number of cases is right, and under `--limit` too;
    fails_when=one result stands for two cases;
    no_claim=none.
    """
    for set_name in ("dev-2", "test-2", "compare-2"):
        first, other = made.of_set(set_name)[-2:]
        made.write(
            [
                {**case, "id": first["id"]} if case is other else case
                for case in made.cases
            ]
        )
        limits: list[dict[str, str]] = [{}]
        if set_name == "dev-2":
            limits.append({"--limit": "1"})
        for limit in limits:
            refused = run(made, set_name, **V2, **ENOUGH, **limit)
            assert refused.exit_code == 1
            assert "cases with the id of another: 1" in refused.output
    assert api.requests == [] and record_of(files) == []


def test_a_run_that_lost_a_result_is_no_pass(
    made: SecondWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a pass needs every case reached: with one result of 120 not there,
    which every mark would let through, the run is not completed;
    fails_when=it passes, or `compare-2` opens after it;
    no_claim=none.
    """
    tune(made, api, V2, missed=10)
    tune(made, api, V3)

    def losing(path: Path, line: Json) -> None:
        if line.get("case") != "test-2-120":
            append_line(path, line)

    monkeypatch.setattr(architectural_request_eval, "append_line", losing)
    api.replies = [answers(made, "test-2")]
    ran = run(made, "test-2", **V3, **ENOUGH)
    assert ran.exit_code == 1, ran.output
    assert "the results do not hold every case of the set" in ran.output
    closing = record_of(files)[-1]
    assert (closing["reached"], closing["cases"]) == (119, 120)
    assert (closing["completed"], closing["passed"]) == (False, None)
    assert "did not complete" in run(made, "compare-2", **V2).output


def test_no_run_is_made_without_a_pin_or_without_the_writer(
    made: SecondWorld,
    files: AgentFiles,
    api: CannedTransport,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=while no hash is pinned for the second file, or it has another, no
    run is made on a set of it; and where the module that writes it is not there,
    that is said;
    fails_when=a run starts, or the first file's pin is taken for the second's;
    no_claim=the pin here is this test's own.
    """

    def without_a_fixture(set_name: str = "dev-2") -> str:
        ran = manage(
            "eval_architectural_request_agent",
            *("--dir", str(made.folder), "--set", set_name, "--max-usd", "3"),
            *("--prompt", "v3"),
        )
        assert ran.exit_code == 1
        return ran.output

    monkeypatch.setattr(second, PIN, None)
    for set_name in ("dev-2", "test-2", "compare-2"):
        assert f"no hash is pinned for {second.GOLDEN_2_FILE} yet" in (
            without_a_fixture(set_name)
        )
    monkeypatch.setattr(second, PIN, "0" * 64)
    assert "does not exist; run build_architectural_request_golden_set --second" in (
        without_a_fixture()
    )
    second.write_second(made.folder / second.GOLDEN_2_FILE, made.cases)
    assert "has the SHA-256" in without_a_fixture()
    monkeypatch.setattr(
        architectural_request_eval, "SECOND_CASES_MODULE", "world.no_such_writer"
    )
    assert "world.no_such_writer, is not there" in without_a_fixture()
    assert api.requests == [] and record_of(files) == []


def test_the_cases_of_a_passed_set_are_not_shown(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run of `dev-2` can be read case by case, and one of `compare-2`
    cannot: its cases are those of `test-2`, which passed;
    fails_when=a case of `compare-2` or of a passed `test-2` is printed;
    no_claim=nothing in the system keeps anybody from opening a file.
    """

    def show(run_id: str) -> Ran:
        return manage(
            "show_architectural_request_failures",
            *("--run", run_id, "--dir", str(made.folder)),
            *("--golden", str(made.golden)),
        )

    tuned = tune(made, api, V2, missed=10)
    shown = show(run_id_of(tuned))
    assert shown.exit_code == 0, shown.output
    assert "10 of 30 cases were not right" in shown.output
    tune(made, api, V3)
    for set_name, prompt in (("test-2", V3), ("compare-2", V2)):
        api.replies = [answers(made, set_name, missing_some(made, set_name, 1))]
        ran = run(made, set_name, **prompt, **ENOUGH)
        assert ran.exit_code == 0, ran.output
        refused = show(run_id_of(ran))
        assert refused.exit_code == 1 and "ochre" not in refused.output


def test_a_run_of_dev_opens_nothing_of_the_second_file(
    made: SecondWorld, files: AgentFiles, api: CannedTransport, tmp_path: Path
) -> None:
    """protects=the two files' orders are apart in a run too: a completed `dev` with
    version 2 is no run of `dev-2`;
    fails_when=`test-2` opens after it;
    no_claim=that `dev-2` opens nothing of the first file is the record's test.
    """
    first = write_request_world(tmp_path / "first")
    api.replies = [replies(first, "dev")]
    ran = manage(
        "eval_architectural_request_agent",
        *("--dir", str(first.folder), "--set", "dev", "--max-usd", "3"),
        *("--golden", str(first.golden), "--model", MODEL),
    )
    assert ran.exit_code == 0, ran.output
    for set_name in ("dev-2", "test-2"):
        refused = run(made, set_name, **V3, **ENOUGH)
        assert "no completed live run of dev-2 with version 2" in refused.output


def test_a_stopped_run_of_test_2_is_no_measurement(
    made: SecondWorld, files: AgentFiles, api: CannedTransport
) -> None:
    """protects=a run that stops inside `test-2` has spent it, passes nothing and
    opens no comparison;
    fails_when=it counts as failed or passed, or `compare-2` opens;
    no_claim=the guard stops it here.
    """
    tune(made, api, V2, missed=10)
    tune(made, api, V3)
    # The record says that a call is cheap, and the calls of the set are not.
    line = {**record_of(files)[-1], "dearest_call_microusd": 4_000}
    append_line(files.architectural_request_runs_record, line)
    api.replies = [answers(made, "test-2")]
    ran = run(made, "test-2", **V3, **{"--max-usd": "1.2"})
    assert ran.exit_code == 1 and "not completed" in ran.output
    closing = record_of(files)[-1]
    assert (closing["completed"], closing["passed"]) == (False, None)
    assert 0 < closing["reached"] == len(closing["classes"]) < 120
    refused = run(made, "compare-2", **V2)
    assert "did not complete" in refused.output

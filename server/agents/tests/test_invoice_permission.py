"""The founder's permission to measure the invoice agent's corrected wording
once (criteria 27 and 28 of docs/specs/a1-agent-track-record.md).

The rule is asked of lines written here. The runs go through the command
with a scripted transport in the place of the API. Most of them stand in for
the steps of a run that need the database, and one runs them all."""

import hashlib
import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest

from agents import evalrun, invoice_permission, lender_eval, report_eval
from agents import model as model_module
from agents.evalrun import EvalError, run_eval
from agents.files import AgentFiles
from agents.invoice import RunStopped
from agents.invoice_permission import PERMISSIONS, Permission, refusal_to_measure
from agents.model import (
    CURRENT_PROMPT,
    INSTRUCTIONS_V2,
    INSTRUCTIONS_V3,
    PROMPTS,
    EmailText,
    InvoiceModel,
    ModelRequest,
    Prompt,
    instructions_sha256,
)
from agents.prices import PRICES
from agents.record import read_record, refusal_to_open
from agents.spend import SpendGuard, append_line
from agents.tests.support import (
    CannedTransport,
    FixtureWorld,
    Inbox,
    Ran,
    fixture_case,
    jsonl,
    manage,
    write_fixture_world,
)

Json = dict[str, Any]

MODEL = "claude-opus-5-5"
# The hash of the text the founder allowed, written out a second time, so
# that a constant moved in the code alone fails here.
V3_SHA256 = "e098bf4f9d9b80800ed776082203e0e8cc452786babba6b3d68a257f8cce1c80"
ALLOWED = Permission("holdout-a", "v3", V3_SHA256, MODEL)

OLD_SENTENCE = (
    "You take no action yourself: a person reviews every answer before anything "
    "is recorded."
)
NEW_SENTENCE = (
    "You take no action yourself. Your answer may be recorded without a person "
    "reading it first."
)


def opened(set_name: str, run: str, kind: str = "measurement") -> Json:
    return {
        "kind": kind,
        "event": "opened",
        "at": "2026-12-22T10:00:00+00:00",
        "run": run,
        "set": set_name,
        "model": MODEL,
        "prompt_version": "v2",
        "instructions_sha256": "1" * 64,
        "golden_sha256": "2" * 64,
    }


def closed(set_name: str, run: str, *, passed: bool) -> Json:
    return {
        "kind": "measurement",
        "event": "closed",
        "at": "2026-12-22T11:00:00+00:00",
        "run": run,
        "set": set_name,
        "counts": {
            "right": 500 if passed else 0,
            "wrong": 0 if passed else 500,
            "handed_over": 0,
            "unusable": 0,
            "error": 0,
        },
        "passed": passed,
        "tokens": {},
        "cost_microusd": 1,
        "finalized": False,
    }


def inspected(set_name: str) -> Json:
    return {
        "kind": "inspected",
        "at": "2026-12-22T12:00:00+00:00",
        "run": "R",
        "set": set_name,
    }


PASSED = [opened("test", "T"), closed("test", "T", passed=True)]
# Each way a line of the set can stand in the record.
SPENT: dict[str, list[Json]] = {
    "an opening with no closing": [opened("holdout-a", "A")],
    "passed": [opened("holdout-a", "A"), closed("holdout-a", "A", passed=True)],
    "failed": [opened("holdout-a", "A"), closed("holdout-a", "A", passed=False)],
    "inspected": [inspected("holdout-a")],
    "a line of a kind nobody writes": [{"kind": "tuning", "set": "holdout-a"}],
}


# --- The text and the constant ----------------------------------------------------


def test_the_third_version_is_the_second_with_one_sentence_replaced() -> None:
    """protects=what is measured is the correction the founder approved and
    nothing beside it, and the version in use is the one that was measured;
    fails_when=`v3` differs from `v2` anywhere but in that sentence, or in
    its effort; or another is made the current one without this test being
    changed with it;
    no_claim=what the model makes of the sentence is the measurement's.
    """
    assert INSTRUCTIONS_V2.count(OLD_SENTENCE) == 1
    before, after = INSTRUCTIONS_V2.split(OLD_SENTENCE)
    assert before + NEW_SENTENCE + after == INSTRUCTIONS_V3
    assert PROMPTS["v3"] == Prompt("v3", PROMPTS["v2"].effort, INSTRUCTIONS_V3)
    # The effort is no part of the hash the permission holds.
    assert PROMPTS["v3"].effort == "medium"
    assert CURRENT_PROMPT is PROMPTS["v3"]


def test_the_permission_is_the_one_that_was_given() -> None:
    """protects=the founder's yes was to one run: one set, one text, one
    model;
    fails_when=the constant holds another line or one more, or the text of
    `v3` is no longer the text it names;
    no_claim=whoever changes the constant can change this test with it; the
    two together are what a reviewer sees.
    """
    assert PERMISSIONS == (ALLOWED,)
    assert instructions_sha256(PROMPTS["v3"]) == V3_SHA256
    assert hashlib.sha256(INSTRUCTIONS_V3.encode("utf-8")).hexdigest() == V3_SHA256


# --- The rule (criterion 27) ------------------------------------------------------


def test_the_permission_opens_its_set_for_exactly_what_it_names() -> None:
    """protects=the one unused set is opened once, for what was allowed;
    fails_when=with `test` passed and no line of `holdout-a` the run is
    refused; or it opens for a text that differs by one space, for another
    version's name, for another model or for `holdout-b`;
    no_claim=that a run asks with what it sends is the runs' below.
    """
    assert refusal_to_open(PASSED, "holdout-a") is not None
    assert refusal_to_measure(PASSED, ALLOWED) is None
    ends = "passed, which ends the measuring: no further set is opened"
    spaced = Prompt("v3", "medium", INSTRUCTIONS_V3 + " ")
    for changed in (
        replace(ALLOWED, instructions_sha256=instructions_sha256(spaced)),
        replace(ALLOWED, prompt_version="v2"),
        replace(ALLOWED, prompt_version="V3"),
        replace(ALLOWED, model="claude-opus-5-6"),
        replace(ALLOWED, model=f"{MODEL} "),
    ):
        said = refusal_to_measure(PASSED, changed)
        assert said is not None and ends in said, changed
    said = refusal_to_measure(PASSED, replace(ALLOWED, set_name="holdout-b"))
    assert said == refusal_to_open(PASSED, "holdout-b") and said is not None
    # The first set is open as it always was: a run on it is a rerun.
    assert refusal_to_measure(PASSED, replace(ALLOWED, set_name="test")) is None


@pytest.mark.parametrize("how", SPENT)
def test_any_line_of_the_set_spends_the_permission(how: str) -> None:
    """protects=there is no second try, whatever became of the first;
    fails_when=`holdout-a` opens again after an opening with no closing,
    which a crash and a stop at the cap both leave, after a finished run or
    after an inspection; or `holdout-b` opens after any of them;
    no_claim=a line taken out of the file is not seen.
    """
    lines = PASSED + SPENT[how]
    assert refusal_to_measure(lines, ALLOWED) is not None
    for prompt in PROMPTS.values():
        asked = Permission(
            "holdout-b", prompt.version, instructions_sha256(prompt), MODEL
        )
        assert refusal_to_measure(lines, asked) is not None
    if how == "failed":
        # The shared rule would open it, so the refusal is this module's.
        assert refusal_to_open(lines, "holdout-b") is None
        said = refusal_to_measure(lines, replace(ALLOWED, set_name="holdout-b"))
        assert said is not None and "no permission in" in said


def test_a_line_added_to_the_constant_opens_what_it_names_and_no_more(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=the founder can allow another run, and only that one;
    fails_when=a permission for `holdout-b` opens nothing, opens for another
    text, or gives `holdout-a` back;
    no_claim=the line is stood in for here.
    """
    more = replace(ALLOWED, set_name="holdout-b", instructions_sha256="3" * 64)
    monkeypatch.setattr(invoice_permission, "PERMISSIONS", (ALLOWED, more))
    lines = PASSED + SPENT["failed"]
    assert refusal_to_measure(lines, more) is None
    assert refusal_to_measure(lines, replace(ALLOWED, set_name="holdout-b"))
    assert refusal_to_measure(lines, ALLOWED)
    assert refusal_to_measure([*lines, opened("holdout-b", "B")], more)


@pytest.mark.parametrize(
    "lines",
    [
        [],
        [opened("test", "T")],
        [opened("test", "T"), closed("test", "T", passed=False)],
        [inspected("test")],
    ],
    ids=["no line", "not closed", "closed as failed", "only looked at"],
)
def test_the_permission_is_not_asked_unless_the_first_set_passed(
    lines: list[Json], monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the order of the sets is what it was wherever no measurement
    has passed;
    fails_when=the answer is another than `refusal_to_open`'s, or the
    permissions are looked at;
    no_claim=`refusal_to_open` itself is held by tests/test_eval.py.
    """

    class NotAsked:
        def __contains__(self, asked: object) -> bool:
            raise AssertionError("the permissions were asked")

    monkeypatch.setattr(invoice_permission, "PERMISSIONS", NotAsked())
    # It is asked where the first set passed, so the stand-in is reached.
    with pytest.raises(AssertionError, match="were asked"):
        refusal_to_measure(PASSED, ALLOWED)
    for set_name in ("test", "holdout-a", "holdout-b"):
        for more in ([], SPENT["failed"], SPENT["passed"]):
            asked = replace(ALLOWED, set_name=set_name)
            both = [*lines, *more]
            assert refusal_to_measure(both, asked) == refusal_to_open(both, set_name)


def test_the_other_agents_evals_ask_what_they_asked() -> None:
    """protects=a permission of this agent's opens nothing for another;
    fails_when=the lender questionnaire's eval or the board report's asks
    this module, or another function than the shared one, or the shared one
    opens a set after a pass;
    no_claim=their own runs are their own tests'.
    """
    for module in (lender_eval, report_eval):
        assert vars(module)["refusal_to_open"] is refusal_to_open
        source = Path(str(module.__file__)).read_text(encoding="utf-8")
        assert "refusal_to_open(lines, set_name)" in source
        assert "invoice_permission" not in source
    source = Path(str(evalrun.__file__)).read_text(encoding="utf-8")
    assert "invoice_permission" in source
    assert refusal_to_open(PASSED, "holdout-a") == (
        "the measurement on test, run T, passed, which ends the measuring: no "
        "further set is opened"
    )


# --- The runs (criterion 28) ------------------------------------------------------


@pytest.fixture
def small(tmp_path: Path) -> FixtureWorld:
    """A fixture world with two cases of each set and no database."""
    inbox = cast(
        Inbox,
        SimpleNamespace(
            company_id=uuid4(),
            association_id=uuid4(),
            association_name="Alder Association 1",
            bare_association_id=uuid4(),
            vendor_id=uuid4(),
            vendor_name="Greenway Lawn Care",
            sender="Greenway Lawn Care <billing@example.com>",
        ),
    )
    cases = [
        fixture_case(inbox, set_name, n)
        for set_name in ("test", "dev", "holdout-a", "holdout-b")
        for n in (1, 2)
    ]
    return write_fixture_world(tmp_path / "world", inbox, cases)


@pytest.fixture
def api(
    small: FixtureWorld, marker_key: str, monkeypatch: pytest.MonkeyPatch
) -> CannedTransport:
    transport = CannedTransport(small.oracle())
    monkeypatch.setattr(model_module, "testing_transport", transport)
    return transport


@pytest.fixture
def no_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """The steps of a run that write to the database, stood in for: the
    emails are taken in under ids of the test's, and each is sent to the
    model as the runner sends it, with the version the run handed on. None
    is recorded as coded, so a run ends as one that reached no case."""

    def take_in(company: Any, run_id: str, cases: list[Json]) -> dict[UUID, Json]:
        by_email = {uuid4(): case for case in cases}
        taken.update(by_email)
        return by_email

    def code(
        company_id: UUID,
        email_ids: list[UUID],
        model: InvoiceModel,
        *,
        purpose_of: Callable[[UUID], dict[str, str]],
        on_coded: object,
        prompt: Prompt,
    ) -> None:
        for email_id in email_ids:
            email = taken[email_id]["email"]
            model.answer(
                ModelRequest(
                    prompt=prompt,
                    accounts=(),
                    associations=(),
                    vendors=(),
                    email=EmailText(
                        from_address=email["from"],
                        subject=email["subject"],
                        received_date=email["received_date"],
                        body=email["body"],
                    ),
                    purpose=purpose_of(email_id),
                )
            )

    taken: dict[UUID, Json] = {}
    monkeypatch.setattr(evalrun, "set_up_missing_ledgers", lambda company: 0)
    monkeypatch.setattr(evalrun, "take_in_cases", take_in)
    monkeypatch.setattr(evalrun, "code_emails", code)


def run(world: FixtureWorld, set_name: str, *more: str, max_usd: str = "5") -> Ran:
    return manage(
        "eval_invoice_agent",
        "--dir",
        str(world.folder),
        "--golden",
        str(world.golden),
        "--set",
        set_name,
        "--max-usd",
        max_usd,
        *more,
    )


def have(files: AgentFiles, lines: list[Json]) -> None:
    """The record as it stands before a run, and a ledger beside it."""
    for line in lines:
        append_line(files.runs_record, line)
    files.spend_ledger.parent.mkdir(parents=True, exist_ok=True)
    files.spend_ledger.touch()


def openings(files: AgentFiles) -> list[Json]:
    return [line for line in jsonl(files.runs_record) if line.get("event") == "opened"]


def test_a_run_sends_the_version_it_is_told_and_says_so_in_its_line(
    small: FixtureWorld, api: CannedTransport, files: AgentFiles, no_database: None
) -> None:
    """protects=what is measured is the text the record names;
    fails_when=`--prompt v3` sends another text than `v3`'s, or writes
    another version or hash in the opening line; `--prompt v2` sends the
    text in use and not its own; `dev` names another version
    in its line; or with no `--prompt` a run is made with another version
    than the one in use;
    no_claim=the run's emails are stood in for.
    """
    have(files, PASSED)
    ran = run(small, "dev", "--prompt", "v3")
    assert ran.exit_code == 0, ran.output
    assert f"model {MODEL}, instructions v3" in ran.output
    tuning = jsonl(files.runs_record)[-1]
    assert (tuning["kind"], tuning["prompt_version"]) == ("tuning", "v3")

    ran = run(small, "holdout-a", "--prompt", "v3", "--model", MODEL)
    assert ran.exit_code == 1 and "failed: the bar is" in ran.output
    opening = openings(files)[-1]
    assert (
        opening["set"],
        opening["kind"],
        opening["model"],
        opening["prompt_version"],
        opening["instructions_sha256"],
    ) == ("holdout-a", "measurement", MODEL, "v3", V3_SHA256)
    # Two cases of `dev` and two of `holdout-a`, each with the third text.
    assert len(api.bodies) == 4
    for body in api.bodies:
        assert json.loads(body)["system"][0]["text"] == INSTRUCTIONS_V3
    # An older one is still sent as it was where it is named.
    ran = run(small, "dev", "--prompt", "v2")
    assert "instructions v2" in ran.output, ran.output
    assert api.sent()["system"][0]["text"] == INSTRUCTIONS_V2
    assert jsonl(files.runs_record)[-1]["prompt_version"] == "v2"

    # Left out, it is the one in use.
    assert CURRENT_PROMPT is PROMPTS["v3"]
    for set_name in ("dev", "test"):
        ran = run(small, set_name)
        assert "instructions v3" in ran.output, ran.output
        assert api.sent()["system"][0]["text"] == INSTRUCTIONS_V3
    opening = openings(files)[-1]
    assert (opening["prompt_version"], opening["instructions_sha256"]) == (
        "v3",
        V3_SHA256,
    )


def test_an_unknown_version_is_refused_before_any_line(
    small: FixtureWorld, api: CannedTransport, files: AgentFiles, no_database: None
) -> None:
    """protects=a slip of the hand spends no set;
    fails_when=an unknown name of a version, by the command or by the
    function under it, writes a line, sends a request or runs another
    version; or `--finalize` takes a version and passes over it;
    no_claim=none.
    """
    have(files, PASSED)
    record = files.runs_record.read_bytes()
    for name in ("v4", "V3", "v3 ", ""):
        ran = run(small, "holdout-a", "--prompt", name)
        assert ran.exit_code == 1 and "invalid choice" in ran.output, name
        with pytest.raises(EvalError, match="is no version of the instructions"):
            run_eval(
                world_dir=small.folder,
                set_name="holdout-a",
                max_usd="5",
                model_id=MODEL,
                golden=small.golden,
                write=lambda text: None,
                prompt_version=name,
            )
    ran = manage("eval_invoice_agent", "--finalize", "T", "--prompt", "v3")
    assert ran.exit_code == 1 and "--finalize takes no --prompt" in ran.output
    # The runner that reads the inbox runs the one in use and no other.
    ran = manage("code_invoice_emails", "--company", str(uuid4()), "--prompt", "v3")
    assert ran.exit_code == 1 and "unrecognized arguments: --prompt" in ran.output
    assert files.runs_record.read_bytes() == record and api.requests == []


def test_a_run_that_is_not_the_one_allowed_writes_nothing_and_sends_nothing(
    small: FixtureWorld,
    api: CannedTransport,
    files: AgentFiles,
    no_database: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a run asks with what it would send, so the set cannot be
    spent on, or opened for, anything else;
    fails_when=an earlier version, a text changed by one space under the
    name `v3`, a model named by the setting, or `holdout-b` opens a set,
    writes a line or sends a request;
    no_claim=a changed effort is not in the hash; the test of the text
    above holds it.
    """
    have(files, PASSED)
    record = files.runs_record.read_bytes()

    def refused(ran: Ran) -> None:
        assert ran.exit_code == 1, ran.output
        assert "no further set is opened" in ran.output or "holdout-b" in ran.output
        assert files.runs_record.read_bytes() == record and api.requests == []

    refused(run(small, "holdout-a", "--prompt", "v1"))
    refused(run(small, "holdout-a", "--prompt", "v2"))
    refused(run(small, "holdout-b"))
    refused(run(small, "holdout-b", "--prompt", "v3"))
    with monkeypatch.context() as patch:
        spaced = Prompt("v3", "medium", INSTRUCTIONS_V3.replace(". ", ".  ", 1))
        patch.setitem(PROMPTS, "v3", spaced)
        refused(run(small, "holdout-a", "--prompt", "v3"))
    with monkeypatch.context() as patch:
        # As HA_INVOICE_AGENT_MODEL sets it. The model has a price, so that
        # it is the permission that refuses it.
        other = "claude-opus-5-6"
        patch.setitem(PRICES, other, PRICES[MODEL])
        patch.setattr("django.conf.settings.INVOICE_AGENT_MODEL", other)
        refused(run(small, "holdout-a", "--prompt", "v3"))
    # The one that was allowed is still to be had.
    run(small, "holdout-a", "--prompt", "v3")
    assert openings(files)[-1]["set"] == "holdout-a"


def test_a_run_that_stops_has_spent_the_set(
    small: FixtureWorld,
    api: CannedTransport,
    files: AgentFiles,
    no_database: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=nobody tries again after a bad start;
    fails_when=after a run stopped at its cap before its first request the
    same run opens again, before or after it is closed, or `holdout-b` does;
    no_claim=a crash leaves the same one line, and the rule's test holds it.
    """
    have(files, PASSED)
    ran = run(small, "holdout-a", "--prompt", "v3", max_usd="0.01")
    assert ran.exit_code == 1 and "past its limit" in ran.output
    assert api.requests == []
    opening = openings(files)[-1]
    assert opening["set"] == "holdout-a"
    record = files.runs_record.read_bytes()
    for set_name in ("holdout-a", "holdout-b"):
        assert run(small, set_name, "--prompt", "v3").exit_code == 1
    assert files.runs_record.read_bytes() == record
    ran = manage(
        "eval_invoice_agent",
        "--finalize",
        opening["run"],
        "--dir",
        str(small.folder),
        "--golden",
        str(small.golden),
    )
    assert "is closed" in ran.output
    record = files.runs_record.read_bytes()
    for set_name in ("holdout-a", "holdout-b"):
        ran = run(small, set_name, "--prompt", "v3")
        assert ran.exit_code == 1
    assert "no permission in" in ran.output
    assert files.runs_record.read_bytes() == record and api.requests == []


def test_of_two_runs_at_one_moment_one_opens_the_set(
    small: FixtureWorld,
    api: CannedTransport,
    files: AgentFiles,
    no_database: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=two runs cannot both find the set unused;
    fails_when=a run started while another holds the lock, before that one
    has written its line or after, writes a line or sends a request;
    no_claim=another checkout has a lock and a record of its own.
    """
    have(files, PASSED)
    record = files.runs_record.read_bytes()
    first = SpendGuard(files.spend)
    first.lock()
    ran = run(small, "holdout-a", "--prompt", "v3")
    assert ran.exit_code == 1 and "another run holds" in ran.output
    assert files.runs_record.read_bytes() == record
    first.unlock()

    second: list[Ran] = []

    def meanwhile(company: Any) -> int:
        second.append(run(small, "holdout-a", "--prompt", "v3"))
        raise RunStopped("stopped by the test")

    monkeypatch.setattr(evalrun, "set_up_missing_ledgers", meanwhile)
    ran = run(small, "holdout-a", "--prompt", "v3")
    assert "stopped by the test" in ran.output
    (other,) = second
    assert other.exit_code == 1 and "another run holds" in other.output
    assert [line["set"] for line in openings(files)] == ["test", "holdout-a"]
    assert api.requests == []


@pytest.mark.django_db
def test_the_allowed_run_through_every_step(
    inbox: Inbox,
    tmp_path: Path,
    files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=the run the founder pays for works from end to end;
    fails_when=with nothing stood in for but the API, the third version is
    not what every request of the run holds, a case answered right is not
    graded so, or the set opens a second time;
    no_claim=three made-up cases are no measurement, and so it is closed as
    failed.
    """
    cases = [fixture_case(inbox, "holdout-a", n) for n in (1, 2, 3)]
    world = write_fixture_world(tmp_path / "whole", inbox, cases)
    transport = CannedTransport(world.oracle())
    monkeypatch.setattr(model_module, "testing_transport", transport)
    have(files, PASSED)
    ran = run(world, "holdout-a", "--prompt", "v3")
    assert "right 3 (100.0%)" in ran.output, ran.output
    assert len(transport.bodies) == 3
    for body in transport.bodies:
        assert json.loads(body)["system"][0]["text"] == INSTRUCTIONS_V3
    lines = read_record(files.runs_record)
    assert [(line["event"], line["set"]) for line in lines[2:]] == [
        ("opened", "holdout-a"),
        ("closed", "holdout-a"),
    ]
    assert f"`v3` (SHA-256 `{V3_SHA256}`)" in files.runs_document.read_text()
    assert run(world, "holdout-a", "--prompt", "v3").exit_code == 1
    assert read_record(files.runs_record) == lines

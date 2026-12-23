"""The tracing of the evals' `dev` runs (T1-1 to T1-9 of
docs/specs/t1-model-call-traces.md).

Every request to a model here goes to a transport that answers from canned
replies, and so does every request to Braintrust: nothing is sent, to a
model or to Braintrust, and the two keys are markers. A `BraintrustTracer`
is built here only with a transport handed to it; with none it cannot be
built in a test, which the first test shows.

No test asserts that a thread is still blocked after a time: the one wait
is on an event the test holds.
"""

import datetime
import json
import os
import socket
import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from uuid import UUID

import httpx2
import pytest
from pytest_django.fixtures import Settings

from actions.tests.world import World
from agents import model as model_module
from agents import questionnaire_model, report_model, tracing
from agents.datasheet import Figure
from agents.files import REPO_ROOT, AgentFiles
from agents.model import (
    CURRENT_PROMPT,
    AnthropicInvoiceModel,
    AnthropicStructuredModel,
    ModelNoAnswer,
    ModelRejected,
    ModelRetryable,
    instructions_sha256,
)
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import (
    CURRENT_LENDER_PROMPT,
    AnthropicQuestionnaireModel,
    DocumentText,
    QuestionnaireRequest,
    SectionText,
)
from agents.report import build_request as build_report_request
from agents.report_model import (
    CURRENT_REPORT_PROMPT,
    REPORT_PROMPTS,
    AnthropicReportModel,
)
from agents.report_sheet import BILLS_WAITING, Bill, Item
from agents.spend import SpendGuard, SpendHalted, SpendLocked, SpendRefused
from agents.tests.lender_support import Desk, build_desk
from agents.tests.report_support import build_office, statements
from agents.tests.support import (
    USAGE,
    CannedTransport,
    Inbox,
    Ran,
    api_error,
    held,
    jsonl,
    message,
    write_fixture_world,
)
from agents.tests.test_checks import REQUEST as INVOICE_REQUEST
from agents.tests.test_checks import coded as invoice_answer
from agents.tests.test_eval import cases_of as invoice_cases
from agents.tests.test_eval import run as run_invoice_eval
from agents.tests.test_lender_eval import fixture_case as lender_case
from agents.tests.test_lender_eval import run as run_lender_eval
from agents.tests.test_lender_eval import write_fixture as write_lender_fixture
from agents.tests.test_report_eval import KEYS as REPORT_KEYS
from agents.tests.test_report_eval import Fixture as ReportFixture
from agents.tests.test_report_eval import _line as report_line
from agents.tests.test_report_eval import good_replies as good_report_replies
from agents.tests.test_report_eval import run as run_report_eval
from agents.tests.test_report_model import FULL_PLAN, GOOD
from agents.tests.tracing_support import (
    MARKER_BRAINTRUST_KEY,
    MARKER_SECRET_KEY,
    PROJECT,
    PROJECT_ID,
    BraintrustTransport,
    RefusingTracer,
    StandInTracer,
    project_reply,
    rows_reply,
)
from agents.tracing import (
    API_URL,
    MAX_BODY_BYTES,
    REFUSAL_CHARACTERS,
    SEND_SECONDS,
    TRACED_SET,
    BraintrustTracer,
    Call,
    Tracer,
    event_of,
    tracer_for_eval,
)
from tenancy.models import Association
from world import mail, questions, reports
from world.generator import dump_line

Json = dict[str, Any]

MODEL = "claude-opus-5-5"
# The hash the report agent's tracked record holds for its `v1`.
REPORT_V1_SHA256 = "203aeb5e53dd2d31ad63f749dde8877a20936c977a1a34b469abda52083a7f7d"
NOON = datetime.datetime(2026, 11, 28, 12, 0, 0, tzinfo=datetime.UTC)
# The headers of a request to the model that the `anthropic` SDK varies by
# itself between two requests that are otherwise the same. There is none:
# were the SDK to start varying one, the test of T1-3 names it.
SDK_VARIES: frozenset[str] = frozenset()


def noon() -> datetime.datetime:
    """A clock that stands still, so that two ledgers can be compared."""
    return NOON


def tracing_lines(capsys: pytest.CaptureFixture[str]) -> list[str]:
    """The lines of standard error since it was last read that are this
    piece's."""
    return [
        line
        for line in capsys.readouterr().err.splitlines()
        if line.startswith("tracing:")
    ]


def sending_threads() -> list[threading.Thread]:
    """The threads a tracer started to send, that have not ended."""
    return [thread for thread in threading.enumerate() if thread.name == "tracing-send"]


def holds_a_part_of(key: str, text: str, least: int = 6) -> bool:
    """Whether a text holds any `least` characters of a key in a row."""
    return any(
        key[start : start + least] in text for start in range(len(key) - least + 1)
    )


# --- The three agents, as these tests address their models ---------------------------

LENDER_REQUEST = QuestionnaireRequest(
    prompt=CURRENT_LENDER_PROMPT,
    documents=(
        DocumentText(
            reference="D1",
            id=UUID("01960000-0000-7000-8000-0000000000d1"),
            kind="rules",
            title="Rules",
            effective_date="2001-02-03",
            sections=(SectionText("1", "First", "There is a total of 3 homes."),),
        ),
    ),
    figures=(Figure("units_total", "Homes in the association", "3", False),),
    lender_name="A Lender",
    unit_label="7",
    questions=("How many homes are there?",),
    purpose={"questionnaire": "made-up"},
)
LENDER_ANSWER: Json = {
    "answers": [
        {
            "question": 1,
            "answer": "There are 3 homes.",
            "value": "3",
            "sources": [
                {
                    "kind": "figure",
                    "document": None,
                    "section": None,
                    "figure": "units_total",
                }
            ],
        }
    ]
}
REPORT_REQUEST = build_report_request(
    "Abbott Townhomes", "2025-01", FULL_PLAN, {"test": "tracing"}, CURRENT_REPORT_PROMPT
)

ModelClass = (
    type[AnthropicInvoiceModel]
    | type[AnthropicQuestionnaireModel]
    | type[AnthropicReportModel]
)


@dataclass(frozen=True)
class Agent:
    """One of the three agents: its model's class, a request built with no
    database, a canned reply that parses, and what a trace says of it."""

    name: str
    model: ModelClass
    # The model's one method, by name.
    method: str
    request: Any
    # The reply's text as JSON, which is the parsed output as JSON too.
    answer: Json
    max_tokens: int
    system: tuple[str, ...]
    user: str
    prompt_version: str
    fixed_text_sha256: str
    # The module whose function gives the hash, and the function's name:
    # what the model's own function of no argument calls.
    hash_module: Any
    hash_function: str

    def build(
        self,
        guard: SpendGuard,
        transport: httpx2.BaseTransport,
        tracer: Tracer | None = None,
    ) -> AnthropicStructuredModel:
        return self.model(MODEL, guard, transport, tracer=tracer)

    def ask(self, model: AnthropicStructuredModel) -> Any:
        return getattr(model, self.method)(self.request)

    def good(self) -> httpx2.Response:
        return message(self.answer)


AGENTS = (
    Agent(
        name="invoice-agent",
        model=AnthropicInvoiceModel,
        method="answer",
        request=INVOICE_REQUEST,
        answer=invoice_answer().model_dump(),
        max_tokens=4_000,
        system=tuple(model_module.system_texts(INVOICE_REQUEST)),
        user=model_module.user_text(INVOICE_REQUEST),
        prompt_version=CURRENT_PROMPT.version,
        fixed_text_sha256=instructions_sha256(CURRENT_PROMPT),
        hash_module=model_module,
        hash_function="instructions_sha256",
    ),
    Agent(
        name="lender-agent",
        model=AnthropicQuestionnaireModel,
        method="answer",
        request=LENDER_REQUEST,
        answer=LENDER_ANSWER,
        max_tokens=12_000,
        system=tuple(questionnaire_model.system_texts(LENDER_REQUEST)),
        user=questionnaire_model.user_text(LENDER_REQUEST),
        prompt_version=CURRENT_LENDER_PROMPT.version,
        fixed_text_sha256=questionnaire_model.fixed_text_sha256(CURRENT_LENDER_PROMPT),
        hash_module=questionnaire_model,
        hash_function="fixed_text_sha256",
    ),
    Agent(
        name="report-agent",
        model=AnthropicReportModel,
        method="write",
        request=REPORT_REQUEST,
        answer=statements(*GOOD).model_dump(),
        max_tokens=4_000,
        system=tuple(report_model.system_texts(REPORT_REQUEST)),
        user=report_model.user_text(REPORT_REQUEST),
        prompt_version=CURRENT_REPORT_PROMPT.version,
        fixed_text_sha256=report_model.fixed_text_sha256(CURRENT_REPORT_PROMPT),
        hash_module=report_model,
        hash_function="fixed_text_sha256",
    ),
)
INVOICE, LENDER, REPORT = AGENTS
each_agent = pytest.mark.parametrize("agent", AGENTS, ids=lambda agent: agent.name)


def as_sent(transport: CannedTransport, index: int) -> Json:
    """One request as the transport got it: its method, its address, its
    headers in order, each name in lower case, its time limits and its
    body, byte for byte. The headers the SDK varies by itself are left
    out."""
    request = transport.requests[index]
    return {
        "method": request.method,
        "address": str(request.url),
        "headers": [
            (name.lower(), value)
            for name, value in request.headers.raw
            if name.lower().decode("ascii") not in SDK_VARIES
        ],
        "timeout": request.extensions["timeout"],
        "body": transport.bodies[index],
    }


def but_for_the_attempt(lines: list[Json]) -> list[Json]:
    """Lines of the spend ledger without their attempt's id."""
    return [
        {name: value for name, value in line.items() if name != "attempt"}
        for line in lines
    ]


def a_call(attempt: str, **changes: Any) -> Call:
    """A call as a model would hand it to a tracer, written out by hand: a
    parsed reply of the report agent, unless `changes` say otherwise."""
    call = Call(
        attempt=attempt,
        agent="report-agent",
        prompt_version="v1",
        fixed_text_sha256=REPORT_V1_SHA256,
        model=MODEL,
        max_tokens=4_000,
        effort="medium",
        purpose={"run": "20261128T191754617096Z", "case": "dev-01"},
        system=("The first system text.", 'A second, with é and a "quote".'),
        user="<report>\nThe user text.\n</report>",
        output={"statements": [{"item": 1, "text": "The fund held $4,900.00."}]},
        no_output=None,
        error=None,
        stop_reason="end_turn",
        input_tokens=120,
        output_tokens=80,
        cache_read_tokens=900,
        cache_write_tokens=7,
        started=STARTED,
        seconds=3.25,
    )
    return replace(call, **changes)


# A start that a float holds exactly, so that the times of an event can be
# compared as written.
STARTED = datetime.datetime(
    2026, 11, 28, 19, 17, 54, 500000, tzinfo=datetime.UTC
).timestamp()
ATTEMPTS = tuple(f"{n:032x}" for n in range(1, 6))


@pytest.fixture
def braintrust_key(monkeypatch: pytest.MonkeyPatch) -> str:
    """A marker value as the Braintrust key, as the sending thread reads
    it, and a marker as the server's secret key."""
    monkeypatch.setenv("BRAINTRUST_API_KEY", MARKER_BRAINTRUST_KEY)
    monkeypatch.setenv("HA_SECRET_KEY", MARKER_SECRET_KEY)
    return MARKER_BRAINTRUST_KEY


# --- T1-1: off --------------------------------------------------------------------------


def test_tracing_is_off_unless_a_key_and_a_project_are_set(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=with no Braintrust key nothing is traced and nothing is
    said, and no test can build a tracer that could send;
    fails_when=a run on `dev` is given a tracer with the key unset or empty
    or with no project named, the line for a key without a project is not
    printed or another is, or a `BraintrustTracer` is built in a test with
    no transport handed to it, whatever the setting says;
    no_claim=the last step, which builds the tracer for the project, is
    seen to hand the project's name on and to be refused here; a tracer
    that could send is never built, so that it would send is not shown.
    (T1-1)
    """
    # With the setting false, as on the laptop outside a test, and a
    # project named: a key unset, and an empty one, give no tracer and no
    # line.
    settings.TESTING = False
    settings.BRAINTRUST_PROJECT = PROJECT
    monkeypatch.delenv("BRAINTRUST_API_KEY", raising=False)
    assert tracer_for_eval("dev") is None
    monkeypatch.setenv("BRAINTRUST_API_KEY", "")
    assert tracer_for_eval("dev") is None
    assert capsys.readouterr().err == ""

    # A key with no project: no tracer, and the one line.
    monkeypatch.setenv("BRAINTRUST_API_KEY", MARKER_BRAINTRUST_KEY)
    settings.BRAINTRUST_PROJECT = ""
    assert tracer_for_eval("dev") is None
    assert capsys.readouterr().err == (
        "tracing: BRAINTRUST_API_KEY is set and HA_BRAINTRUST_PROJECT is not; "
        "this run is not traced\n"
    )

    # A key and a project reach the last step, where the building is
    # refused: the test process's own environment holds HA_TESTING.
    settings.BRAINTRUST_PROJECT = PROJECT
    assert os.environ["HA_TESTING"] == "1"
    with pytest.raises(RuntimeError, match="only with a transport handed to it"):
        tracer_for_eval("dev")
    # What that step builds is a tracer for the project the setting names,
    # with no transport and nothing else handed to it.
    built: list[tuple[tuple[Any, ...], dict[str, Any]]] = []

    def stand_in_class(*arguments: Any, **options: Any) -> StandInTracer:
        built.append((arguments, options))
        return StandInTracer()

    with monkeypatch.context() as patch:
        patch.setattr(tracing, "BraintrustTracer", stand_in_class)
        assert isinstance(tracer_for_eval("dev"), StandInTracer)
    assert built == [((PROJECT,), {})]

    # With the setting as the tests have it and both variables set: no
    # tracer, or the stand-in when one is handed in.
    settings.TESTING = True
    assert tracer_for_eval("dev") is None
    stand_in = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", stand_in)
    assert tracer_for_eval("dev") is stand_in
    monkeypatch.setattr(tracing, "testing_tracer", None)

    # A tracer with no transport handed to it cannot be built in a test,
    # whatever the setting is set to: it reads the variable itself.
    for testing in (True, False):
        settings.TESTING = testing
        with pytest.raises(RuntimeError, match="only with a transport handed to it"):
            BraintrustTracer(PROJECT)
    # With a transport it is built, and building it sends nothing.
    transport = BraintrustTransport()
    BraintrustTracer(PROJECT, transport)
    assert transport.requests == []
    assert (SEND_SECONDS, MAX_BODY_BYTES) == (30.0, 4_000_000)
    assert API_URL == "https://api.braintrust.dev"
    # Nothing more was said, and the key is in no line.
    assert capsys.readouterr().err == ""


# --- T1-2: only `dev` -------------------------------------------------------------------


def test_only_the_set_named_dev_gives_a_tracer(
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=a held-out set does not leave the laptop: no run on a set
    but `dev` is given a tracer, whatever is set;
    fails_when=`tracer_for_eval` gives a tracer for `test`, `holdout-a`,
    `holdout-b` or a name that is no set's, with a stand-in handed in or
    with a key and a project set, or says nothing where a run on `dev`
    would have been traced;
    no_claim=the names tried are the three agents' sets and a handful of
    others. (T1-2)
    """
    assert TRACED_SET == "dev"
    measured = [
        name
        for names in (mail.SET_NAMES, questions.SET_NAMES, reports.SET_NAMES)
        for name in names
        if name != "dev"
    ]
    # Each golden file has `dev` and three measured sets.
    assert sorted(set(measured)) == ["holdout-a", "holdout-b", "test"]
    assert len(measured) == 9
    no_sets = ["", "Dev", "DEV", "dev ", " dev", "devel", "dev-2", "all", "dev\n"]

    # Under testing, with a stand-in handed in: none of them gets it, and
    # each is told that it is never traced.
    stand_in = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", stand_in)
    assert tracer_for_eval("dev") is stand_in
    for name in [*measured, *no_sets]:
        assert tracer_for_eval(name) is None, name
    assert capsys.readouterr().err == "".join(
        f"tracing: a run on {name} is never traced\n" for name in [*measured, *no_sets]
    )

    # With no stand-in, nothing would have been traced, and nothing is
    # said.
    monkeypatch.setattr(tracing, "testing_tracer", None)
    for name in [*measured, *no_sets]:
        assert tracer_for_eval(name) is None, name
    assert capsys.readouterr().err == ""

    # Outside testing, with a key and a project: none again, and no tracer
    # is so much as built, which this process's environment would refuse
    # with an error.
    settings.TESTING = False
    settings.BRAINTRUST_PROJECT = PROJECT
    monkeypatch.setenv("BRAINTRUST_API_KEY", MARKER_BRAINTRUST_KEY)
    for name in [*measured, *no_sets]:
        assert tracer_for_eval(name) is None, name
    err = capsys.readouterr().err
    assert err == "".join(
        f"tracing: a run on {name} is never traced\n" for name in [*measured, *no_sets]
    )
    assert not holds_a_part_of(MARKER_BRAINTRUST_KEY, err)
    # With a key and no project, or a project and no key, a run on `dev`
    # would not have been traced either: nothing is said of a measured set.
    settings.BRAINTRUST_PROJECT = ""
    assert tracer_for_eval("test") is None
    settings.BRAINTRUST_PROJECT = PROJECT
    monkeypatch.setenv("BRAINTRUST_API_KEY", "")
    assert tracer_for_eval("test") is None
    assert capsys.readouterr().err == ""


@dataclass
class EvalUnderTest:
    """One agent's eval on its fixture: how a run on one set of the fixture
    file is made, with the real model unless another is named, and the
    transport that stands in for the API."""

    run: Callable[..., Ran]
    transport: CannedTransport


@pytest.fixture
def invoice_eval(
    inbox: Inbox, tmp_path: Path, marker_key: str, monkeypatch: pytest.MonkeyPatch
) -> EvalUnderTest:
    """The invoice agent's eval on a fixture file of three cases a set."""
    cases = [
        case
        for set_name in ("test", "dev", "holdout-a", "holdout-b")
        for case in invoice_cases(inbox, set_name, 3)
    ]
    world = write_fixture_world(tmp_path / "invoice-world", inbox, cases)
    transport = CannedTransport(world.oracle())
    monkeypatch.setattr(model_module, "testing_transport", transport)
    return EvalUnderTest(
        lambda set_name, model=MODEL: run_invoice_eval(world, set_name, model),
        transport,
    )


@pytest.fixture
def lender_eval(
    world: World, tmp_path: Path, marker_key: str, monkeypatch: pytest.MonkeyPatch
) -> EvalUnderTest:
    """The lender questionnaire agent's eval on a fixture file of two
    questionnaires a set."""
    desk: Desk = build_desk(world)
    cases = [
        lender_case(set_name, n)
        for set_name in ("test", "dev", "holdout-a", "holdout-b")
        for n in (1, 2)
    ]
    fixture = write_lender_fixture(tmp_path / "lender-world", desk, cases)
    transport = CannedTransport(fixture.oracle())
    monkeypatch.setattr(model_module, "testing_transport", transport)
    return EvalUnderTest(lambda set_name: run_lender_eval(fixture, set_name), transport)


@pytest.fixture
def report_eval(
    world: World, tmp_path: Path, marker_key: str, monkeypatch: pytest.MonkeyPatch
) -> EvalUnderTest:
    """The board report agent's eval on a fixture file of two pairs a
    set, each an office's closed January."""
    offices = {key: build_office(world) for key in REPORT_KEYS[:2]}
    folder = tmp_path / "report-world"
    folder.mkdir()
    (folder / "id-map.json").write_text(
        dump_line(
            {
                "company": str(world.company.id),
                "associations": {
                    key: str(office.association_id) for key, office in offices.items()
                },
            }
        ),
        encoding="ascii",
    )
    texts = {}
    for office in offices.values():
        name = Association.objects.values_list("name", flat=True).get(
            pk=office.association_id
        )
        texts[name] = [report_model.stand_in_text(item) for item in office.plan()]
    lines = [
        report_line(set_name, place, REPORT_KEYS[place - 1], None)
        for set_name in ("test", "dev", "holdout-a", "holdout-b")
        for place in (1, 2)
    ]
    fixture = ReportFixture(
        folder, tmp_path / "fixture-report-golden.jsonl", offices, texts, lines
    )
    fixture.write()
    transport = CannedTransport(good_report_replies(fixture))
    monkeypatch.setattr(model_module, "testing_transport", transport)
    return EvalUnderTest(lambda set_name: run_report_eval(fixture, set_name), transport)


@pytest.fixture(params=["invoice_eval", "lender_eval", "report_eval"])
def eval_under_test(request: pytest.FixtureRequest) -> EvalUnderTest:
    """Each of the three evals in turn, on its fixture."""
    under: EvalUnderTest = request.getfixturevalue(request.param)
    return under


@pytest.mark.django_db
def test_an_evals_run_is_traced_on_dev_alone(
    eval_under_test: EvalUnderTest,
    files: AgentFiles,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=of an eval's runs only the one on `dev` is traced, each of
    its model calls once, and its tracer is asked for once the guard's lock
    is held and closed once, at its end, after the lock is let go;
    fails_when=a run on `test`, `holdout-a` or `holdout-b` hands a call to
    the stand-in or closes it or does not say that it is never traced, or a
    run on `dev` keeps more or fewer calls than requests were made, is not
    closed exactly once, or is closed while it still holds the lock, or a
    run that another run locks out asks for a tracer;
    no_claim=a scripted transport and a fixture file of a few cases a set;
    each measured run fails its bar, which is what lets the next set open.
    (T1-2)
    """
    under = eval_under_test
    lock_was_free: list[bool] = []

    def at_close() -> None:
        """Whether another command could take the guard's lock now."""
        other = SpendGuard(files.spend)
        try:
            other.lock()
        except SpendLocked:
            lock_was_free.append(False)
        else:
            lock_was_free.append(True)
            other.unlock()

    # `dev` first: a measured set is run only once a run of `dev` is done.
    on_dev = StandInTracer(at_close)
    monkeypatch.setattr(tracing, "testing_tracer", on_dev)
    ran = under.run("dev")
    assert ran.exit_code == 0, ran.output
    made = len(under.transport.requests)
    assert made >= 2
    assert (len(on_dev.calls), on_dev.missed_calls, on_dev.closings) == (made, 0, 1)
    # It was closed after the run had let go of the lock.
    assert lock_was_free == [True]
    # Each call is one of this run's requests, in order.
    assert [call.user for call in on_dev.calls] == [
        json.loads(body)["messages"][0]["content"] for body in under.transport.bodies
    ]
    assert len({call.attempt for call in on_dev.calls}) == made
    assert tracing_lines(capsys) == []

    for set_name in ("test", "holdout-a", "holdout-b"):
        stand_in = StandInTracer()
        monkeypatch.setattr(tracing, "testing_tracer", stand_in)
        before = len(under.transport.requests)
        ran = under.run(set_name)
        # The run was made, and its few cases cannot reach the bar.
        assert ran.exit_code == 1, ran.output
        assert "failed: the bar is at least" in ran.output, ran.output
        assert len(under.transport.requests) > before
        assert (stand_in.calls, stand_in.missed_calls, stand_in.closings) == ([], 0, 0)
        assert tracing_lines(capsys) == [
            f"tracing: a run on {set_name} is never traced"
        ]

    # With nothing handed in a run on a measured set says nothing, and the
    # tracer of the run on `dev` was touched by no later run.
    monkeypatch.setattr(tracing, "testing_tracer", None)
    ran = under.run("test")
    assert ran.exit_code == 1, ran.output
    assert tracing_lines(capsys) == []
    assert (len(on_dev.calls), on_dev.missed_calls, on_dev.closings) == (made, 0, 1)

    # The tracer is asked for only once the guard's lock is held: a run
    # that another run locks out asks for none, on `dev` or on a measured
    # set, which is not even told that it is never traced.
    locked_out = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", locked_out)
    other_run = held(files)
    for set_name in ("dev", "test"):
        ran = under.run(set_name)
        assert ran.exit_code == 1 and "another run holds" in ran.output, ran.output
    assert (locked_out.calls, locked_out.closings) == ([], 0)
    assert tracing_lines(capsys) == []
    other_run.unlock()


@pytest.mark.django_db
def test_a_run_that_stops_still_closes_its_tracer(
    invoice_eval: EvalUnderTest,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A run on `dev` that the API stops with a refusal closes its tracer
    all the same, once, with the call that was refused kept; and a run of
    the stand-in model, which calls nothing, is given no tracer. (T1-2)"""
    stand_in = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", stand_in)
    invoice_eval.transport.replies = [api_error(401, "authentication_error")]
    ran = invoice_eval.run("dev")
    assert ran.exit_code == 1
    assert "the run stopped: the API answered 401" in ran.output
    assert len(invoice_eval.transport.requests) == 1
    assert [call.error for call in stand_in.calls] == [
        "ModelRejected: the API answered 401 (authentication_error)"
    ]
    assert stand_in.closings == 1

    untouched = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", untouched)
    ran = invoice_eval.run("dev", "stand-in")
    assert ran.exit_code == 0, ran.output
    assert (untouched.calls, untouched.closings) == ([], 0)
    assert len(invoice_eval.transport.requests) == 1
    assert tracing_lines(capsys) == []


def test_a_model_gets_a_tracer_by_one_path() -> None:
    """protects=no product command and no run but an eval's is ever traced:
    a tracer reaches a model through `tracer_for_eval` alone;
    fails_when=`tracer_for_eval` is called anywhere but once in each of the
    six eval modules, `BraintrustTracer` or `testing_tracer` is named
    outside agents/tracing.py, or any file but the seven eval modules, the
    seven models' modules and the tracing module so much as names a tracer;
    no_claim=the Python files under server/ outside the tests' folders are
    read as text; a tracer built under another name in an unlisted file is
    caught by its name alone. (T1-2)
    """
    server = Path(__file__).resolve().parents[2]
    evals = {
        "agents/evalrun.py",
        "agents/lender_eval.py",
        "agents/report_eval.py",
        "agents/inspection_eval.py",
        "agents/owner_reply_eval.py",
        "agents/homeowner_assistant_eval.py",
        "agents/architectural_request_eval.py",
    }
    models = {
        "agents/model.py",
        "agents/questionnaire_model.py",
        "agents/report_model.py",
        "agents/inspection_model.py",
        "agents/owner_reply_model.py",
        "agents/homeowner_assistant_model.py",
        "agents/architectural_request_model.py",
    }
    seen = set()
    scanned = 0
    for path in sorted(server.rglob("*.py")):
        relative = path.relative_to(server)
        if "tests" in relative.parts:
            continue
        scanned += 1
        name = relative.as_posix()
        source = path.read_text()
        if name == "agents/tracing.py":
            assert source.count("def tracer_for_eval(") == 1
            assert source.count("tracer_for_eval(") == 1
            seen.add(name)
            continue
        assert "BraintrustTracer" not in source, name
        assert "testing_tracer" not in source, name
        if name in evals:
            # Its import and its one call, which is given the run's set.
            assert source.count("tracer_for_eval(") == 1, name
            assert source.count("tracer_for_eval") == 2, name
            assert source.count("tracer = tracer_for_eval(set_name)") == 1, name
            assert source.count("tracer.close()") == 1, name
            seen.add(name)
        else:
            assert "tracer_for_eval" not in source, name
        if name in models:
            seen.add(name)
        elif name not in evals:
            # No command, no runner and no other module names a tracer.
            assert "tracer" not in source.lower(), name
    assert seen == evals | models | {"agents/tracing.py"}
    assert scanned > 60
    # The five product commands that call a real model are among the
    # files read.
    for command in (
        "code_invoice_emails",
        "draft_lender_questionnaires",
        "draft_board_reports",
        "read_inspection_photographs",
        "draft_owner_replies",
    ):
        assert (
            server / "agents" / "management" / "commands" / f"{command}.py"
        ).exists()


# --- T1-3: the request is not changed ---------------------------------------------------


@each_agent
def test_the_request_is_the_same_with_a_tracer(
    agent: Agent, files: AgentFiles, marker_key: str
) -> None:
    """protects=tracing changes nothing that is sent to a model, nothing a
    model's reply becomes and nothing the spend guard writes;
    fails_when=with a tracer the request differs from the untraced one in
    its method, its address, a header, a time limit or a byte of its body,
    the reply differs, or a line of the ledger differs in anything but the
    attempt's id;
    no_claim=a canned transport stands in for the API, and the clock of
    the guard stands still; no header was found that the SDK varies by
    itself between two equal requests, and the test says so. (T1-3)
    """
    transport = CannedTransport(agent.good())
    guard = held(files, noon)
    untraced = agent.build(guard, transport)
    first = agent.ask(untraced)
    second = agent.ask(untraced)
    stand_in = StandInTracer()
    traced = agent.build(guard, transport, stand_in)
    third = agent.ask(traced)
    assert len(transport.requests) == 3

    # The two untraced requests first: what differs between them is the
    # SDK's own doing, and is left out of what follows.
    raw = [
        {name.lower().decode("ascii"): value for name, value in request.headers.raw}
        for request in transport.requests
    ]
    assert set(raw[0]) == set(raw[1]) == set(raw[2])
    assert {name for name in raw[0] if raw[0][name] != raw[1][name]} == SDK_VARIES
    one, two, three = (as_sent(transport, index) for index in range(3))
    assert one == two
    # With the stand-in: the same, byte for byte.
    assert three == one
    assert three["method"] == "POST"
    assert three["address"] == "https://api.anthropic.com/v1/messages"
    assert len(three["headers"]) == len(raw[0]) - len(SDK_VARIES) > 5
    # The replies are equal, and the reply is the canned one.
    assert first == second == third
    assert first.model == MODEL and first.prompt_version == agent.prompt_version
    # The ledgers are equal but for the attempt's id.
    ledger = jsonl(files.spend_ledger)
    assert [line["type"] for line in ledger] == ["reserved", "settled"] * 3
    assert but_for_the_attempt(ledger[4:6]) == but_for_the_attempt(ledger[0:2])
    assert but_for_the_attempt(ledger[2:4]) == but_for_the_attempt(ledger[0:2])
    assert len({line["attempt"] for line in ledger}) == 3
    # The traced path was the one taken: the call was noted, once.
    assert [call.attempt for call in stand_in.calls] == [ledger[4]["attempt"]]
    assert stand_in.missed_calls == 0
    guard.unlock()


@pytest.mark.django_db
def test_a_traced_run_of_dev_sends_what_an_untraced_one_sends(
    eval_under_test: EvalUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a traced run of `dev` asks the model what an untraced run
    asks it, so that a traced run can stand beside the runs before it;
    fails_when=the bodies of a run with the stand-in differ in a byte, in
    their number or in their order from the bodies of a run without it;
    no_claim=two runs of one fixture set on one scripted transport. (T1-3)
    """
    under = eval_under_test
    ran = under.run("dev")
    assert ran.exit_code == 0, ran.output
    untraced = list(under.transport.bodies)
    stand_in = StandInTracer()
    monkeypatch.setattr(tracing, "testing_tracer", stand_in)
    ran = under.run("dev")
    assert ran.exit_code == 0, ran.output
    traced = under.transport.bodies[len(untraced) :]
    assert len(untraced) >= 2
    assert traced == untraced
    assert len(stand_in.calls) == len(traced) and stand_in.closings == 1


def test_the_fixed_texts_are_the_ones_the_records_hold() -> None:
    """The report agent's `v1` hashes to what its tracked record holds, so
    that a traced run of it can be laid beside the run made without
    tracing; the hash a trace carries for each agent is the one its record
    is written with. Tests that exist pin the other two agents' texts.
    (T1-3)"""
    assert report_model.fixed_text_sha256(REPORT_PROMPTS["v1"]) == REPORT_V1_SHA256
    assert CURRENT_REPORT_PROMPT is REPORT_PROMPTS["v1"]
    record = jsonl(REPO_ROOT / "docs" / "evals" / "report-agent-runs.jsonl")
    hashes = [
        line["fixed_text_sha256"] for line in record if "fixed_text_sha256" in line
    ]
    assert len(hashes) >= 3 and set(hashes) == {REPORT_V1_SHA256}
    assert REPORT.fixed_text_sha256 == REPORT_V1_SHA256
    assert INVOICE.fixed_text_sha256 == (
        "ae19109e607dfec867b1b699b4fcd68e1f1e1101c65da0fb1f1401106fbad6c7"
    )
    assert [agent.name for agent in AGENTS] == [
        "invoice-agent",
        "lender-agent",
        "report-agent",
    ]


# --- T1-4: one event for each call that was reserved ------------------------------------


class Clocks:
    """Stands in for the `time` module in agents/model.py: a wall clock
    that stands still, and a monotonic clock that gives the next of the
    times it was handed. It counts how often each was read."""

    def __init__(self, wall: float, monotonic: list[float]) -> None:
        self.wall = wall
        self.left = list(monotonic)
        self.wall_reads = 0
        self.monotonic_reads = 0

    def time(self) -> float:
        self.wall_reads += 1
        return self.wall

    def monotonic(self) -> float:
        self.monotonic_reads += 1
        return self.left.pop(0)


@each_agent
def test_a_parsed_reply_gives_one_call_with_every_field(
    agent: Agent,
    files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a traced call is kept whole: whose it was, what was asked,
    what came back, what it used and when;
    fails_when=a field of the kept call is not the request's, the reply's
    or the ledger's, the start is read after the request went out, the
    length is not the monotonic clock's, a clock is read with no tracer, or
    the kept call holds an object of the SDK's;
    no_claim=a canned reply; the clocks are stand-ins, so that the two
    times can be written out. (T1-4)
    """
    clocks = Clocks(wall=STARTED, monotonic=[100.0, 103.25])
    monkeypatch.setattr(model_module, "time", clocks)
    reads_at_the_request: list[tuple[int, int]] = []

    def reply(request: httpx2.Request) -> httpx2.Response:
        reads_at_the_request.append((clocks.wall_reads, clocks.monotonic_reads))
        return agent.good()

    transport = CannedTransport(reply)
    guard = held(files)
    stand_in = StandInTracer()
    answered = agent.ask(agent.build(guard, transport, stand_in))
    reserved, settled = jsonl(files.spend_ledger)
    assert (reserved["type"], settled["type"]) == ("reserved", "settled")

    (call,) = stand_in.calls
    assert call == Call(
        # A line of the ledger.
        attempt=reserved["attempt"],
        agent=agent.name,
        prompt_version=agent.prompt_version,
        fixed_text_sha256=agent.fixed_text_sha256,
        model=MODEL,
        max_tokens=agent.max_tokens,
        effort="medium",
        purpose=dict(agent.request.purpose),
        system=agent.system,
        user=agent.user,
        output=agent.answer,
        no_output=None,
        error=None,
        stop_reason="end_turn",
        input_tokens=USAGE["input_tokens"],
        output_tokens=USAGE["output_tokens"],
        cache_read_tokens=USAGE["cache_read_input_tokens"],
        cache_write_tokens=USAGE["cache_creation_input_tokens"],
        # The wall clock's, read before the call, and the monotonic clock's.
        started=STARTED,
        seconds=3.25,
    )
    assert reads_at_the_request == [(1, 1)]
    assert (clocks.wall_reads, clocks.monotonic_reads) == (1, 2)
    assert stand_in.missed_calls == 0 and stand_in.closings == 0
    # What is kept is what was sent and what was settled.
    sent = transport.sent()
    assert [block["text"] for block in sent["system"]] == list(call.system)
    assert sent["messages"] == [{"role": "user", "content": call.user}]
    assert (sent["model"], sent["max_tokens"]) == (call.model, call.max_tokens)
    assert sent["output_config"]["effort"] == call.effort
    assert reserved["for"] == call.purpose and reserved["max_tokens"] == call.max_tokens
    assert (
        settled["input_tokens"],
        settled["output_tokens"],
        settled["cache_read_tokens"],
        settled["cache_write_tokens"],
    ) == (
        call.input_tokens,
        call.output_tokens,
        call.cache_read_tokens,
        call.cache_write_tokens,
    )
    # Plain values, and a copy: nothing of the SDK's or of the request's own
    # objects, so nothing that changes later.
    assert call.purpose is not agent.request.purpose
    assert json.loads(json.dumps(event_of(call)))["output"] == agent.answer
    assert answered.model == MODEL
    # Its end is not before its start.
    metrics = event_of(call)["metrics"]
    assert metrics["start"] == STARTED and metrics["end"] == STARTED + 3.25
    assert metrics["end"] >= metrics["start"]

    # With no tracer neither clock is read: `_parse` is the call alone.
    agent.ask(agent.build(guard, transport))
    assert (clocks.wall_reads, clocks.monotonic_reads) == (1, 2)
    assert len(transport.requests) == 2
    guard.unlock()


def test_a_reply_with_no_output_gives_one_call(
    files: AgentFiles, marker_key: str
) -> None:
    """A reply that was refused, one cut off for length and one that does
    not parse each give the stand-in one call, with why there is no output,
    no output and no error; so does a reply whose usage cannot be read,
    whose reservation stays as spent. (T1-4)"""
    transport = CannedTransport(
        message("", stop_reason="refusal"),
        message('{"outcome": "coded", "reason": nu', stop_reason="max_tokens"),
        message("no JSON here"),
        httpx2.Response(200, text="<html>not the API</html>"),
    )
    guard = held(files)
    stand_in = StandInTracer()
    model = INVOICE.build(guard, transport, stand_in)
    replies = [INVOICE.ask(model) for _ in range(4)]
    assert [reply.no_answer for reply in replies] == [
        "refused",
        "truncated",
        "unparsed",
        "unparsed",
    ]
    assert [
        (call.no_output, call.stop_reason, call.output, call.error)
        for call in stand_in.calls
    ] == [
        ("refused", "refusal", None, None),
        ("truncated", "max_tokens", None, None),
        ("unparsed", "end_turn", None, None),
        ("unparsed", None, None, None),
    ]
    ledger = jsonl(files.spend_ledger)
    assert [call.attempt for call in stand_in.calls] == [
        line["attempt"] for line in ledger if line["type"] == "reserved"
    ]
    assert [line["type"] for line in ledger[-2:]] == ["reserved", "failed"]
    # The tokens of the three that were settled, and none for the one that
    # was not.
    assert [call.input_tokens for call in stand_in.calls] == [120, 120, 120, 0]
    assert all(call.seconds >= 0 for call in stand_in.calls)
    assert stand_in.missed_calls == 0
    guard.unlock()


def test_a_call_that_raises_gives_one_call(files: AgentFiles, marker_key: str) -> None:
    """A rate limit, a request the API refused and a call interrupted from
    the keyboard each give the stand-in one call, and each is raised as it
    is with no tracer. The call holds the error's class name, and its
    reason where the error is this project's own. (T1-4)"""

    def interrupted(request: httpx2.Request) -> httpx2.Response:
        raise KeyboardInterrupt

    transport = CannedTransport(
        api_error(429, "rate_limit_error", {"retry-after": "7"}),
        api_error(400, "invalid_request_error"),
        interrupted,
    )
    guard = held(files)
    stand_in = StandInTracer()
    model = INVOICE.build(guard, transport, stand_in)
    with pytest.raises(ModelRetryable) as limited:
        INVOICE.ask(model)
    assert limited.value.retry_after == 7.0
    with pytest.raises(ModelRejected):
        INVOICE.ask(model)
    with pytest.raises(KeyboardInterrupt):
        INVOICE.ask(model)
    assert [call.error for call in stand_in.calls] == [
        "ModelRetryable: the API answered 429 (rate limit)",
        "ModelRejected: the API answered 400 (invalid_request_error)",
        "KeyboardInterrupt",
    ]
    assert [
        (call.output, call.no_output, call.stop_reason, call.input_tokens)
        for call in stand_in.calls
    ] == [(None, None, None, 0)] * 3
    ledger = jsonl(files.spend_ledger)
    assert [line["type"] for line in ledger] == [
        "reserved",
        "failed",
        "reserved",
        "failed",
        "reserved",
    ]
    assert [call.attempt for call in stand_in.calls] == [
        line["attempt"] for line in ledger if line["type"] == "reserved"
    ]
    assert stand_in.missed_calls == 0
    guard.unlock()


def test_a_timeout_and_a_halt_each_give_one_call(
    files: AgentFiles, marker_key: str
) -> None:
    """A call that timed out gives one call under `ModelNoAnswer`, with
    nothing of the HTTP client's message; a reply billed more input tokens
    than its reservation's bytes gives one under the guard's own error,
    with the tokens it was billed. (T1-4)"""
    transport = CannedTransport(
        message(INVOICE.answer, usage={**USAGE, "input_tokens": 9_000_000}),
        httpx2.ReadTimeout(f"the read timed out, said with {MARKER_BRAINTRUST_KEY}"),
    )
    stand_in = StandInTracer()
    guard = held(files)
    model = INVOICE.build(guard, transport, stand_in)
    with pytest.raises(SpendHalted):
        INVOICE.ask(model)
    (halted,) = stand_in.calls
    assert halted.error is not None
    assert halted.error.startswith("SpendHalted: attempt ")
    assert f"attempt {halted.attempt} was billed 9000900 input tokens" in halted.error
    assert (halted.input_tokens, halted.output_tokens, halted.cache_read_tokens) == (
        9_000_000,
        80,
        900,
    )
    assert halted.output is None and halted.no_output is None
    guard.unlock()

    # A ledger of its own for the timeout: the halt above stops every call.
    files.spend_ledger.unlink()
    guard = held(files)
    model = INVOICE.build(guard, transport, stand_in)
    with pytest.raises(ModelNoAnswer):
        INVOICE.ask(model)
    timed_out = stand_in.calls[1]
    assert timed_out.error == (
        "ModelNoAnswer: the call timed out with no answer; the request may still "
        "be running at the provider"
    )
    (reserved,) = jsonl(files.spend_ledger)
    assert (reserved["type"], reserved["attempt"]) == ("reserved", timed_out.attempt)
    assert len(stand_in.calls) == 2 and stand_in.missed_calls == 0
    guard.unlock()


def test_a_call_that_was_not_reserved_gives_none(
    files: AgentFiles, marker_key: str
) -> None:
    """A call the guard refuses, and a request too large to send, give the
    stand-in nothing and count nothing as missed: there is one call for
    each `reserved` line of the ledger and no other. (T1-4)"""
    transport = CannedTransport(REPORT.good())
    stand_in = StandInTracer()
    # A run's limit that one call's worst case does not fit under.
    guard = held(files, run_max_micro=1)
    with pytest.raises(SpendRefused):
        REPORT.ask(REPORT.build(guard, transport, stand_in))
    guard.unlock()

    # A request of more than 60,000 bytes is not sent and not reserved for.
    long = Bill(
        "7100", "Roofing", "Zeta Roofing", "R-1", "2025-01-15", "x" * 60_000, "3,000.00"
    )
    items = (*FULL_PLAN[:4], Item(BILLS_WAITING, FULL_PLAN[4].figures, (long,)))
    too_large = build_report_request(
        "Abbott Townhomes", "2025-01", items, {"test": "tracing"}, CURRENT_REPORT_PROMPT
    )
    guard = held(files)
    model = REPORT.build(guard, transport, stand_in)
    assert isinstance(model, AnthropicReportModel)
    reply = model.write(too_large)
    assert (reply.draft, reply.no_draft) == (None, "too_large")

    assert transport.requests == []
    assert jsonl(files.spend_ledger) == []
    assert (stand_in.calls, stand_in.missed_calls, stand_in.closings) == ([], 0, 0)
    # One that is reserved is kept, by the same model.
    REPORT.ask(model)
    assert len(stand_in.calls) == 1 and len(transport.requests) == 1
    guard.unlock()


@pytest.mark.django_db
def test_a_runners_three_calls_give_three(
    world: World, files: AgentFiles, marker_key: str
) -> None:
    """The lender agent's runner asks again for a reply that is not whole,
    up to three calls for one questionnaire: each is one call kept, each
    under its own attempt of the ledger, all for the one purpose and with
    the one request. (T1-4)"""
    desk = build_desk(world)
    questionnaire_id = desk.take_in(["How many units are in the project?", "Two?"])
    # A reply that leaves the second question out, each time.
    short = message(
        {
            "answers": [
                {
                    "question": 1,
                    "answer": "Nothing given answers this question.",
                    "value": None,
                    "sources": [],
                }
            ]
        }
    )
    transport = CannedTransport(short)
    stand_in = StandInTracer()
    guard = held(files)
    model = AnthropicQuestionnaireModel(MODEL, guard, transport, tracer=stand_in)
    (done,) = draft_questionnaires(desk.company_id, [questionnaire_id], model)
    assert done.calls == 3
    assert len(transport.requests) == 3 == len(stand_in.calls)
    reserved = [
        line for line in jsonl(files.spend_ledger) if line["type"] == "reserved"
    ]
    assert [call.attempt for call in stand_in.calls] == [
        line["attempt"] for line in reserved
    ]
    assert len({call.attempt for call in stand_in.calls}) == 3
    assert {tuple(call.purpose.items()) for call in stand_in.calls} == {
        (("questionnaire", str(questionnaire_id)),)
    }
    assert len({call.user for call in stand_in.calls}) == 1
    assert len(set(transport.bodies)) == 1
    assert {call.agent for call in stand_in.calls} == {"lender-agent"}
    assert stand_in.missed_calls == 0 and stand_in.closings == 0
    guard.unlock()


# --- T1-5: noting never raises into a call ----------------------------------------------


@each_agent
@pytest.mark.parametrize("failing", ["the agent's function", "the tracer's record"])
def test_noting_never_raises_into_a_call(
    agent: Agent,
    failing: str,
    files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a trace never breaks a model call: whatever the noting
    raises, the call's reply and what it cost are as they are with no
    tracer, and the failure is counted;
    fails_when=an error of the function that names the agent, or of the
    tracer's `record`, reaches the caller, changes the reply or the ledger,
    or is not counted exactly once by `missed`;
    no_claim=two ways of failing, each an ordinary exception. (T1-5)
    """
    transport = CannedTransport(agent.good())
    guard = held(files, noon)
    expected = agent.ask(agent.build(guard, transport))

    stand_in: StandInTracer
    if failing == "the agent's function":
        stand_in = StandInTracer()

        def no_hash(prompt: object) -> str:
            raise RuntimeError("no hash, on purpose")

        monkeypatch.setattr(agent.hash_module, agent.hash_function, no_hash)
    else:
        stand_in = RefusingTracer()
    reply = agent.ask(agent.build(guard, transport, stand_in))

    assert reply == expected
    assert (stand_in.calls, stand_in.missed_calls, stand_in.closings) == ([], 1, 0)
    ledger = jsonl(files.spend_ledger)
    assert [line["type"] for line in ledger] == ["reserved", "settled"] * 2
    assert but_for_the_attempt(ledger[2:4]) == but_for_the_attempt(ledger[0:2])
    assert as_sent(transport, 1) == as_sent(transport, 0)
    guard.unlock()


def test_a_tracer_that_fails_twice_over_still_does_not_break_a_call(
    files: AgentFiles, marker_key: str
) -> None:
    """A tracer whose `record` raises and whose `missed` raises as well
    still leaves the call as it is, when it returns and when it raises.
    (T1-5)"""

    class Broken(RefusingTracer):
        def missed(self) -> None:
            super().missed()
            raise RuntimeError("cannot even count, on purpose")

    transport = CannedTransport(INVOICE.good(), api_error(500, "api_error"))
    guard = held(files)
    broken = Broken()
    model = INVOICE.build(guard, transport, broken)
    reply = INVOICE.ask(model)
    assert reply.answer is not None and reply.no_answer is None
    with pytest.raises(ModelRetryable, match="500"):
        INVOICE.ask(model)
    assert broken.missed_calls == 2 and broken.calls == []
    guard.unlock()


def test_calls_that_could_not_be_noted_are_said_at_the_close(
    files: AgentFiles,
    marker_key: str,
    braintrust_key: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=a total failure of noting is not silent;
    fails_when=with two calls that could both not be noted, `close` makes a
    request, prints anything but the one line that counts them, or says it
    twice;
    no_claim=the calls fail at the function that names the agent; a canned
    transport stands in for Braintrust. (T1-5)
    """

    def no_hash(prompt: object) -> str:
        raise RuntimeError("no hash, on purpose")

    monkeypatch.setattr(model_module, "instructions_sha256", no_hash)
    braintrust = BraintrustTransport(project_reply(), rows_reply)
    tracer = BraintrustTracer(PROJECT, braintrust)
    guard = held(files)
    model = INVOICE.build(guard, CannedTransport(INVOICE.good()), tracer)
    for _ in range(2):
        assert INVOICE.ask(model).answer is not None
    guard.unlock()
    assert capsys.readouterr().err == ""

    tracer.close()
    assert braintrust.requests == []
    assert capsys.readouterr().err == (
        "tracing: 0 calls sent to Braintrust; 2 calls could not be noted\n"
    )
    tracer.close()
    assert braintrust.requests == [] and capsys.readouterr().err == ""


# --- T1-6: the two requests -------------------------------------------------------------

EVENT_FIELDS = {
    "id",
    "span_id",
    "root_span_id",
    "created",
    "span_attributes",
    "input",
    "output",
    "metadata",
    "metrics",
}


def test_the_two_requests(
    braintrust_key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=what Braintrust is sent is the project's name and then one
    event for each kept call, with the fields the spec's table names and no
    other, to Braintrust's own address, with the key in one header;
    fails_when=a request goes to another address or path, lacks the key or
    holds it in its body, an event lacks a field of the table or holds
    another, its three ids are not the attempt's, its times are not the
    call's, a body holds the server's secret or the machine's name, or the
    line does not say that two calls were sent;
    no_claim=a canned transport stands in for Braintrust: that Braintrust
    takes these events, and shows them as a trace of one span each, is
    first seen at the live run. (T1-6)
    """
    parsed = a_call(ATTEMPTS[0])
    raised = a_call(
        ATTEMPTS[1],
        output=None,
        error="ModelRetryable: the API answered 429 (rate limit)",
        stop_reason=None,
        input_tokens=0,
        output_tokens=0,
        cache_read_tokens=0,
        cache_write_tokens=0,
        started=STARTED + 10,
        seconds=0.5,
    )
    transport = BraintrustTransport(project_reply(), rows_reply)
    tracer = BraintrustTracer(PROJECT, transport)
    tracer.record(parsed)
    tracer.record(raised)
    tracer.close()

    project, insert = transport.requests
    assert (project.method, str(project.url)) == (
        "POST",
        "https://api.braintrust.dev/v1/project",
    )
    # The body of the first is the project's name alone.
    assert json.loads(transport.bodies[0]) == {"name": PROJECT}
    assert (insert.method, str(insert.url)) == (
        "POST",
        f"https://api.braintrust.dev/v1/project_logs/{PROJECT_ID}/insert",
    )
    for request in transport.requests:
        assert request.headers["authorization"] == f"Bearer {braintrust_key}"
        assert request.headers["content-type"] == "application/json"
        assert request.url.host == "api.braintrust.dev"
        # The piece's one time limit is each request's socket time limit.
        assert request.extensions["timeout"] == {
            "connect": 30.0,
            "read": 30.0,
            "write": 30.0,
            "pool": 30.0,
        }

    body = json.loads(transport.bodies[1])
    assert list(body) == ["events"]
    first, second = body["events"]
    assert first == {
        "id": ATTEMPTS[0],
        "span_id": ATTEMPTS[0],
        "root_span_id": ATTEMPTS[0],
        "created": "2026-11-28T19:17:54.500000+00:00",
        "span_attributes": {"name": "report-agent", "type": "llm"},
        "input": [
            {"role": "system", "content": "The first system text."},
            {"role": "system", "content": 'A second, with é and a "quote".'},
            {"role": "user", "content": "<report>\nThe user text.\n</report>"},
        ],
        "output": {"statements": [{"item": 1, "text": "The fund held $4,900.00."}]},
        "metadata": {
            "model": MODEL,
            "agent": "report-agent",
            "prompt_version": "v1",
            "fixed_text_sha256": REPORT_V1_SHA256,
            "max_tokens": 4_000,
            "effort": "medium",
            "purpose": {"run": "20261128T191754617096Z", "case": "dev-01"},
            "attempt": ATTEMPTS[0],
            "stop_reason": "end_turn",
            "no_output": None,
        },
        "metrics": {
            "start": STARTED,
            "end": STARTED + 3.25,
            # The input, cache-read and cache-write tokens together.
            "prompt_tokens": 120 + 900 + 7,
            "completion_tokens": 80,
            "tokens": 120 + 900 + 7 + 80,
            "prompt_cached_tokens": 900,
            "prompt_cache_creation_tokens": 7,
        },
    }
    # The table's fields and no other: `error` only where the call raised.
    assert set(first) == EVENT_FIELDS
    assert set(second) == EVENT_FIELDS | {"error"}
    assert second["error"] == "ModelRetryable: the API answered 429 (rate limit)"
    assert second["output"] is None
    assert second["id"] == second["span_id"] == second["root_span_id"] == ATTEMPTS[1]
    assert second["created"] == "2026-11-28T19:18:04.500000+00:00"
    assert second["metrics"] == {
        "start": STARTED + 10,
        "end": STARTED + 10.5,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "tokens": 0,
        "prompt_cached_tokens": 0,
        "prompt_cache_creation_tokens": 0,
    }
    assert set(first["metadata"]) == set(second["metadata"])
    assert len(first["metadata"]) == 10 and len(first["metrics"]) == 7
    assert first["metrics"]["end"] >= first["metrics"]["start"]

    # No body holds the key, the server's secret or the machine's name.
    host = socket.gethostname()
    assert len(host) > 3
    assert os.environ["HA_SECRET_KEY"] == MARKER_SECRET_KEY
    for sent in transport.bodies:
        text = sent.decode("ascii")
        assert braintrust_key not in text
        assert not holds_a_part_of(braintrust_key, text)
        assert MARKER_SECRET_KEY not in text
        assert host not in text
    # The key is in one header of each request, and the secret in none.
    for request in transport.requests:
        holding = [
            name
            for name, value in request.headers.items()
            if holds_a_part_of(braintrust_key, value)
        ]
        assert holding == ["authorization"]
        assert MARKER_SECRET_KEY not in str(request.headers)

    assert capsys.readouterr().err == "tracing: 2 calls sent to Braintrust\n"


def test_the_client_is_built_for_this_alone(
    braintrust_key: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=the key goes to Braintrust's own address and no other, and
    no variable of the environment shapes the client that carries it;
    fails_when=the client is built for another address, without the key's
    header, trusting the environment, following redirects, with another
    time limit than the tracer's one, or with anything more;
    no_claim=the client's class is wrapped to see what it is built with;
    what `trust_env=False` leaves out is the HTTP client's to keep. (T1-6)
    """
    built: list[dict[str, Any]] = []
    real = httpx2.Client

    def client(**options: Any) -> httpx2.Client:
        built.append(options)
        return real(**options)

    monkeypatch.setattr(httpx2, "Client", client)
    transport = BraintrustTransport(project_reply(), rows_reply)
    # A limit of the test's own, longer than the tracer's thirty seconds: a
    # thread that other workers starve has the longer to answer.
    tracer = BraintrustTracer(PROJECT, transport, send_seconds=45.0)
    tracer.record(a_call(ATTEMPTS[0]))
    tracer.close()
    assert built == [
        {
            "base_url": "https://api.braintrust.dev",
            "headers": {"Authorization": f"Bearer {braintrust_key}"},
            "timeout": 45.0,
            "trust_env": False,
            "follow_redirects": False,
            "transport": transport,
        }
    ]
    assert [
        request.extensions["timeout"]["read"] for request in transport.requests
    ] == [
        45.0,
        45.0,
    ]
    assert capsys.readouterr().err == "tracing: 1 calls sent to Braintrust\n"


def test_calls_sent_and_calls_missed_are_one_line(
    braintrust_key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """A run whose calls were sent, and in which one could not be noted,
    says both in its one line. (T1-6)"""
    transport = BraintrustTransport(project_reply(), rows_reply)
    tracer = BraintrustTracer(PROJECT, transport)
    tracer.record(a_call(ATTEMPTS[0]))
    tracer.missed()
    tracer.record(a_call(ATTEMPTS[1]))
    tracer.close()
    assert len(transport.requests) == 2
    assert capsys.readouterr().err == (
        "tracing: 2 calls sent to Braintrust; 1 calls could not be noted\n"
    )


# --- T1-7: when and where it sends ------------------------------------------------------


def test_nothing_is_sent_before_the_close_and_it_is_sent_on_a_daemon_thread(
    braintrust_key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=a traced run opens no connection while it works, and what
    sends at its end cannot hold the process at its exit;
    fails_when=a request is made before `close`, `close` with no call kept
    makes one, a request is made on the caller's thread or on a thread that
    is not a daemon, or a second `close` sends again;
    no_claim=a canned transport: that no socket is opened is seen as no
    request reaching the transport the client was built with. (T1-7)
    """
    transport = BraintrustTransport(project_reply(), rows_reply)
    tracer = BraintrustTracer(PROJECT, transport)
    assert sending_threads() == []
    for attempt in ATTEMPTS[:3]:
        tracer.record(a_call(attempt))
    assert transport.requests == []
    # No thread of the tracer's is started before the close. The threads of
    # the process are not counted: a worker of the side-by-side run has
    # threads of its own, which come and go.
    assert sending_threads() == []
    assert capsys.readouterr().err == ""

    tracer.close()
    assert len(transport.requests) == 2
    assert len(transport.threads) == 2
    for thread in transport.threads:
        assert thread.daemon
        assert thread is not threading.current_thread()
        assert thread is not threading.main_thread()
    assert transport.threads[0] is transport.threads[1]
    assert [event["id"] for event in json.loads(transport.bodies[1])["events"]] == list(
        ATTEMPTS[:3]
    )
    assert capsys.readouterr().err == "tracing: 3 calls sent to Braintrust\n"
    # A second close does nothing.
    tracer.close()
    assert len(transport.requests) == 2 and capsys.readouterr().err == ""

    # With no call kept, close sends nothing, and starts no thread.
    empty = BraintrustTransport(project_reply(), rows_reply)
    nothing_kept = BraintrustTracer(PROJECT, empty)
    nothing_kept.close()
    assert empty.requests == [] and empty.threads == []
    assert capsys.readouterr().err == "tracing: 0 calls sent to Braintrust\n"


def test_calls_that_do_not_fit_one_request_go_out_in_several(
    braintrust_key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=a run larger than one request's body is sent whole, in
    order, in requests that each fit;
    fails_when=with a limit that holds two events five calls go out in one
    insert, out of order, with an event twice or missing, or in an insert
    that is over the limit and holds more than one event;
    no_claim=the limit is handed in, and is some two thousand bytes, since
    one event of the table's fields is some nine hundred; Braintrust's own
    limit on a request, which its documentation does not give, is first met
    at the live run. (T1-7)
    """
    # An event of these calls is some nine hundred bytes. The limit holds
    # two of them, with the few bytes of the body around them, and not
    # three.
    small = len(json.dumps(event_of(a_call(ATTEMPTS[0])), separators=(",", ":")))
    limit = 2 * small + 20
    assert 500 < small and limit < 3 * small
    long = "a long user text. " * 150
    assert len(long) > limit
    calls = [
        a_call(ATTEMPTS[0]),
        a_call(ATTEMPTS[1]),
        a_call(ATTEMPTS[2]),
        # One event that is over the limit by itself.
        a_call(ATTEMPTS[3], user=long),
        a_call(ATTEMPTS[4]),
    ]
    transport = BraintrustTransport(project_reply(), rows_reply)
    tracer = BraintrustTracer(PROJECT, transport, max_body_bytes=limit)
    for call in calls:
        tracer.record(call)
    tracer.close()

    inserts = transport.bodies[1:]
    held_events = [json.loads(body)["events"] for body in inserts]
    # In order, each once.
    assert [event["id"] for events in held_events for event in events] == list(ATTEMPTS)
    assert [event_of(call) for call in calls] == [
        event for events in held_events for event in events
    ]
    # Each within the limit, or holding one event.
    assert [len(events) for events in held_events] == [2, 1, 1, 1]
    assert all(
        len(body) <= limit or len(events) == 1
        for body, events in zip(inserts, held_events, strict=True)
    )
    assert len(inserts[0]) <= limit < len(inserts[0]) + len(inserts[1])
    assert len(inserts[2]) > limit
    for request in transport.requests[1:]:
        assert request.url.path == f"/v1/project_logs/{PROJECT_ID}/insert"
    assert capsys.readouterr().err == "tracing: 5 calls sent to Braintrust\n"


# --- T1-8: a failure is said once and stays there ---------------------------------------

# A body that holds control characters, and the key across its 200th
# character: two control characters, 188 letters, then the key.
REFUSAL_BODY = (
    "\x00\x07" + "x" * 188 + MARKER_BRAINTRUST_KEY + " tail\x1b[31m\n" + "y" * 300
)
REFUSAL_TEXT = ("x" * 188 + " tail[31m" + "y" * 300)[:200]


def one_row(request: httpx2.Request) -> httpx2.Response:
    """A reply to an insert with one row id, however many events came."""
    return httpx2.Response(200, json={"row_ids": ["only-one"]})


@dataclass(frozen=True)
class Failure:
    """One way a send can fail: the calls kept, the canned replies, what
    the one line says after `tracing: `, and how many requests are made."""

    name: str
    replies: tuple[Any, ...]
    line: str
    requests: int
    calls: int = 2
    limit: int = MAX_BODY_BYTES


FAILURES = (
    Failure(
        "the project call raises a connection error",
        (httpx2.ConnectError(f"refused, said with {MARKER_BRAINTRUST_KEY}"),),
        "0 of 2 calls sent to Braintrust; the project call failed (ConnectError)",
        1,
    ),
    Failure(
        "401 with a body that repeats the key",
        (httpx2.Response(401, text=f"No valid API key: {MARKER_BRAINTRUST_KEY}"),),
        "0 of 2 calls sent to Braintrust; it answered 401 to the project call",
        1,
    ),
    Failure(
        "403 with a body that repeats the key",
        (httpx2.Response(403, json={"error": f"{MARKER_BRAINTRUST_KEY} may not"}),),
        "0 of 2 calls sent to Braintrust; it answered 403 to the project call",
        1,
    ),
    Failure(
        "200 with no id",
        (httpx2.Response(200, json={"name": PROJECT}),),
        "0 of 2 calls sent to Braintrust; its reply to the project call was not "
        "the one expected",
        1,
    ),
    Failure(
        "200 with an id that holds a slash",
        (project_reply("abc/../../v1/other"), rows_reply),
        "0 of 2 calls sent to Braintrust; its reply to the project call was not "
        "the one expected",
        1,
    ),
    Failure(
        "200 with an id that holds a question mark",
        (project_reply(f"{PROJECT_ID}?x=1"), rows_reply),
        "0 of 2 calls sent to Braintrust; its reply to the project call was not "
        "the one expected",
        1,
    ),
    Failure(
        "200 with an id that holds a letter that is not ASCII",
        (project_reply("é" + PROJECT_ID), rows_reply),
        "0 of 2 calls sent to Braintrust; its reply to the project call was not "
        "the one expected",
        1,
    ),
    Failure(
        "200 with an empty id",
        (project_reply(""), rows_reply),
        "0 of 2 calls sent to Braintrust; its reply to the project call was not "
        "the one expected",
        1,
    ),
    Failure(
        "200 with an id that is no text",
        (project_reply(12), rows_reply),
        "0 of 2 calls sent to Braintrust; its reply to the project call was not "
        "the one expected",
        1,
    ),
    Failure(
        "200 with a body that is no JSON",
        (httpx2.Response(200, text="<html>a page</html>"), rows_reply),
        "0 of 2 calls sent to Braintrust; its reply to the project call was not "
        "the one expected",
        1,
    ),
    Failure(
        "307 to another address",
        (
            httpx2.Response(
                307, headers={"Location": "https://elsewhere.example/v1/project"}
            ),
            project_reply(),
            rows_reply,
        ),
        "0 of 2 calls sent to Braintrust; it answered 307 to the project call",
        1,
    ),
    Failure(
        "an insert answered 400, with control characters and the key in its body",
        (project_reply(), httpx2.Response(400, text=REFUSAL_BODY)),
        "0 of 2 calls sent to Braintrust; it answered 400 to the insert call: "
        + REFUSAL_TEXT,
        2,
    ),
    Failure(
        "an insert answered 500 with no body",
        (project_reply(), httpx2.Response(500)),
        "0 of 2 calls sent to Braintrust; it answered 500 to the insert call",
        2,
    ),
    Failure(
        "200 with too few row ids",
        (project_reply(), one_row),
        "0 of 2 calls sent to Braintrust; its reply to the insert call was not "
        "the one expected",
        2,
    ),
    Failure(
        "an insert raises a timeout",
        (project_reply(), httpx2.ReadTimeout("no reply in time")),
        "0 of 2 calls sent to Braintrust; the insert call failed (ReadTimeout)",
        2,
    ),
    Failure(
        "the second of three inserts answered 429",
        (
            project_reply(),
            rows_reply,
            httpx2.Response(429, headers={"Retry-After": "1"}, text="slow down"),
            rows_reply,
        ),
        "1 of 3 calls sent to Braintrust; it answered 429 to the insert call: "
        "slow down",
        3,
        calls=3,
        # So small that each event goes out by itself.
        limit=1,
    ),
)


@pytest.mark.parametrize("failure", FAILURES, ids=lambda failure: failure.name)
def test_a_failure_is_said_once_and_stays_there(
    failure: Failure, braintrust_key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=a send that fails cannot break or hold a run, is said in
    one line that names what failed and how many calls were sent, and is
    not tried again; and the key reaches no line;
    fails_when=`close` raises, standard error holds anything but the one
    line of the case, the counts are wrong, the line holds a part of the
    key, a request is made after the one that failed or to another
    address, or a second `close` prints or sends;
    no_claim=a canned transport stands in for Braintrust; the shape of a
    refusal's body is not documented, so the bodies here are made up.
    (T1-8)
    """
    transport = BraintrustTransport(*failure.replies)
    tracer = BraintrustTracer(PROJECT, transport, max_body_bytes=failure.limit)
    for attempt in ATTEMPTS[: failure.calls]:
        tracer.record(a_call(attempt))
    tracer.close()

    err = capsys.readouterr().err
    assert err == f"tracing: {failure.line}\n"
    assert not holds_a_part_of(braintrust_key, err)
    assert all(character.isprintable() for character in err[:-1])
    # No further request was made, and none to another address.
    assert len(transport.requests) == failure.requests
    assert {request.url.host for request in transport.requests} == {
        "api.braintrust.dev"
    }
    assert transport.requests[0].url.path == "/v1/project"
    # A second close prints nothing and sends nothing.
    tracer.close()
    assert capsys.readouterr().err == ""
    assert len(transport.requests) == failure.requests


def test_the_text_of_a_refusal_is_cut_after_the_key_is_taken_out(
    braintrust_key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """The body of the 400 above holds the key across its 200th character,
    and the line holds 200 characters of it, the key and the control
    characters gone: the key is taken out of the whole body before anything
    is cut. A key that a dropped character stands inside is taken out as
    well. (T1-8)"""
    at = REFUSAL_BODY.index(braintrust_key)
    assert at == 190
    assert at < REFUSAL_CHARACTERS < at + len(braintrust_key)
    assert len(REFUSAL_TEXT) == REFUSAL_CHARACTERS == 200
    assert REFUSAL_TEXT.startswith("x" * 188 + " tail[31myyy")
    assert not holds_a_part_of(braintrust_key, REFUSAL_TEXT)

    split = braintrust_key[:10] + "\x00" + braintrust_key[10:]
    transport = BraintrustTransport(
        project_reply(), httpx2.Response(400, text=f"bad request: {split} was refused")
    )
    tracer = BraintrustTracer(PROJECT, transport)
    tracer.record(a_call(ATTEMPTS[0]))
    tracer.close()
    err = capsys.readouterr().err
    assert err == (
        "tracing: 0 of 1 calls sent to Braintrust; it answered 400 to the insert "
        "call: bad request:  was refused\n"
    )
    assert not holds_a_part_of(braintrust_key, err)


def test_a_send_that_takes_too_long_is_given_up(
    braintrust_key: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=a send cannot hold a run longer than its one time limit,
    and once it is given up nothing more goes out;
    fails_when=`close` waits past its limit, raises, prints anything but
    the line for a send given up, or the thread goes on to the insert
    after `close` has given up;
    no_claim=the limit is 0.2 seconds here and 30 in a run. The project
    call waits on an event this test holds, for at most 20 seconds of its
    own: a `close` that does not give up returns only then, and the test
    fails. The test holds whichever way the thread and the limit raced,
    so it is safe beside other workers: a thread they starved, which had
    not started the project call when `close` gave up, starts no request
    at all, and one that had started it starts no second. The send cannot
    end within the limit either way, since its first request waits on the
    event. (T1-8)
    """
    held_back = threading.Event()

    def waits(request: httpx2.Request) -> httpx2.Response:
        # The transport's own wait: it ends when the test lets go, or after
        # twenty seconds.
        held_back.wait(20)
        return project_reply()

    transport = BraintrustTransport(waits, rows_reply)
    tracer = BraintrustTracer(PROJECT, transport, send_seconds=0.2)
    tracer.record(a_call(ATTEMPTS[0]))
    tracer.record(a_call(ATTEMPTS[1]))
    try:
        # `close` comes back at its limit and says so: the project call
        # still waits, or the thread has not got as far as to make it.
        tracer.close()
        err = capsys.readouterr().err
        assert err == (
            "tracing: 0 of 2 calls sent to Braintrust; not sent within 0.2 seconds\n"
        )
        assert not holds_a_part_of(braintrust_key, err)
        assert len(transport.requests) <= 1
        tracer.close()
        assert capsys.readouterr().err == ""
    finally:
        # Let the project call go.
        held_back.set()
    # The thread ends, and it has started no request since `close` gave up:
    # at most the project call, and never the insert. Thirty seconds are
    # for a thread that is starved, and fail loudly when they are not
    # enough.
    for thread in sending_threads():
        thread.join(30)
        assert not thread.is_alive()
    assert len(transport.requests) <= 1
    assert [request.url.path for request in transport.requests] in (
        [],
        ["/v1/project"],
    )
    assert capsys.readouterr().err == ""


def test_a_thread_too_slow_to_start_its_first_request_starts_none(
    braintrust_key: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A thread that has not started the project call when `close` gives
    up, as one that other workers starved would not have, starts no request
    at all. The thread is held where it builds its client, on an event this
    test sets once `close` has come back, so the order is the test's own
    and not the machine's. (T1-8)"""
    after_the_close = threading.Event()
    real = httpx2.Client

    def slow_client(**options: Any) -> httpx2.Client:
        # Held until `close` has given up, or for thirty seconds, after
        # which `close` has given up as well: its limit is 0.2 seconds.
        after_the_close.wait(30)
        return real(**options)

    monkeypatch.setattr(httpx2, "Client", slow_client)
    transport = BraintrustTransport(project_reply(), rows_reply)
    tracer = BraintrustTracer(PROJECT, transport, send_seconds=0.2)
    tracer.record(a_call(ATTEMPTS[0]))
    tracer.record(a_call(ATTEMPTS[1]))
    try:
        tracer.close()
        assert capsys.readouterr().err == (
            "tracing: 0 of 2 calls sent to Braintrust; not sent within 0.2 seconds\n"
        )
        assert transport.requests == []
    finally:
        after_the_close.set()
    for thread in sending_threads():
        thread.join(30)
        assert not thread.is_alive()
    assert transport.requests == []
    assert capsys.readouterr().err == ""


def test_a_thread_that_cannot_be_started_is_a_failure_said_once(
    braintrust_key: str,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """When no thread can be started nothing is sent, `close` raises
    nothing, and the one line says so. (T1-8)"""

    class NoThread:
        """Stands in for `threading.Thread` in agents/tracing.py alone, so
        that no other thread of the process is kept from starting."""

        def __init__(self, **options: Any) -> None:
            self.options = options

        def start(self) -> None:
            raise RuntimeError("can't start new thread")

    transport = BraintrustTransport(project_reply(), rows_reply)
    tracer = BraintrustTracer(PROJECT, transport)
    tracer.record(a_call(ATTEMPTS[0]))
    tracer.record(a_call(ATTEMPTS[1]))
    with monkeypatch.context() as patch:
        patch.setattr("agents.tracing.threading", SimpleNamespace(Thread=NoThread))
        tracer.close()
    assert sending_threads() == []
    assert transport.requests == []
    assert capsys.readouterr().err == (
        "tracing: 0 of 2 calls sent to Braintrust; the project call failed "
        "(RuntimeError)\n"
    )


# --- T1-9: Compose and the example of .env ----------------------------------------------


def services_of(compose: str) -> dict[str, str]:
    """The services of a Compose file, each as the text of its block."""
    lines = compose.split("\n")
    blocks: dict[str, list[str]] = {}
    name: str | None = None
    for line in lines[lines.index("services:") + 1 :]:
        if line and not line.startswith(" "):
            # The next top-level key ends the services.
            break
        is_a_name = (
            line.startswith("  ")
            and not line.startswith("   ")
            and line.endswith(":")
            and not line.lstrip().startswith("#")
        )
        if is_a_name:
            name = line.strip().removesuffix(":")
            blocks[name] = []
        elif name is not None:
            blocks[name].append(line)
    return {name: "\n".join(block) for name, block in blocks.items()}


def test_compose_hands_the_two_variables_to_the_server_alone() -> None:
    """protects=the Braintrust key reaches the one service the evals run in
    and no other: not the service the tests run in, and nothing of the
    production stack;
    fails_when=docker-compose.yml hands either variable to a service but
    `server` or does not hand it to `server` as the model key is handed,
    docker-compose.prod.yml or a Dockerfile names either, or .env.example
    lacks either or holds a value for one;
    no_claim=the files are read as text; what a host's services are given
    is the host's, and the settings' refusal is tested beside the model
    key's. (T1-9)
    """
    compose = (REPO_ROOT / "docker-compose.yml").read_text()
    services = services_of(compose)
    assert list(services) == [
        "db",
        "server",
        "tools",
        "temporal",
        "worker",
        "web",
        "e2e",
    ]
    server = services["server"].split("\n")
    # Written as the model key is.
    assert "      ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY:-}" in server
    assert server.count("      BRAINTRUST_API_KEY: ${BRAINTRUST_API_KEY:-}") == 1
    assert server.count("      HA_BRAINTRUST_PROJECT: ${HA_BRAINTRUST_PROJECT:-}") == 1
    # To `server` alone: `tools`, where the tests run, never sees them.
    for name, block in services.items():
        if name != "server":
            assert "BRAINTRUST" not in block.upper(), name
    assert compose.upper().count("BRAINTRUST") == services["server"].upper().count(
        "BRAINTRUST"
    )
    assert "ANTHROPIC_API_KEY" in services["tools"]

    # Nothing of the production stack names either.
    for path in ("docker-compose.prod.yml", "Dockerfile", "db/Dockerfile"):
        assert "BRAINTRUST" not in (REPO_ROOT / path).read_text().upper(), path
    assert "BRAINTRUST" not in (REPO_ROOT / "server" / "Dockerfile").read_text().upper()

    # The example holds both, empty, and says what a key switches on.
    example = (REPO_ROOT / ".env.example").read_text().split("\n")
    assert example.count("BRAINTRUST_API_KEY=") == 1
    assert example.count("HA_BRAINTRUST_PROJECT=") == 1
    assert [line for line in example if "BRAINTRUST" in line.upper()][-2:] == [
        "BRAINTRUST_API_KEY=",
        "HA_BRAINTRUST_PROJECT=",
    ]
    before = "\n".join(example[: example.index("BRAINTRUST_API_KEY=")])
    comment = before[before.rindex("# Tracing.") :]
    assert all(line.startswith("#") for line in comment.split("\n"))
    assert (
        "switches that\n# on" in comment
        and "Only a run on\n# `dev` is traced" in comment
    )

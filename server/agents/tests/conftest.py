"""Fixtures shared by the invoice agent's tests."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from actions.tests.world import World, build_world
from agents import model as model_module
from agents import tracing
from agents.files import AgentFiles, use_files
from agents.tests.support import HELD, MARKER_KEY, Inbox, build_inbox
from conftest import TwoCompanies


@pytest.fixture(autouse=True)
def no_real_key(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test sees an API key of the environment: the variable is taken
    away for every test, and no transport is left handed in. Nor does a
    test see a Braintrust key or a project's name, and no stand-in tracer
    is left handed in."""
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_AUTH_TOKEN", raising=False)
    monkeypatch.delenv("HA_MODEL_SPEND_LIMIT_USD", raising=False)
    monkeypatch.setattr(model_module, "testing_transport", None)
    monkeypatch.delenv("BRAINTRUST_API_KEY", raising=False)
    monkeypatch.delenv("HA_BRAINTRUST_PROJECT", raising=False)
    monkeypatch.setattr(tracing, "testing_tracer", None)


@pytest.fixture
def marker_key(monkeypatch: pytest.MonkeyPatch) -> str:
    """A marker value as the API key, as the SDK reads it."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", MARKER_KEY)
    return MARKER_KEY


@pytest.fixture(autouse=True)
def files(tmp_path: Path) -> Iterator[AgentFiles]:
    """Files of the test's own in place of the checkout's: no test writes
    to the tracked record or to this checkout's spend ledger."""
    handed_in = AgentFiles(
        spend_ledger=tmp_path / "var" / "model-spend.jsonl",
        spend_lock=tmp_path / "var" / "model-spend.lock",
        runs_record=tmp_path / "docs" / "invoice-agent-runs.jsonl",
        runs_document=tmp_path / "docs" / "invoice-agent.md",
        eval_runs=tmp_path / "var" / "evals" / "invoice-agent",
        # The lender questionnaire agent's, under the test's own folder too.
        lender_runs_record=tmp_path / "docs" / "lender-agent-runs.jsonl",
        lender_runs_document=tmp_path / "docs" / "lender-agent.md",
        lender_eval_runs=tmp_path / "var" / "evals" / "lender-agent",
        # The board report agent's, under the test's own folder as well.
        report_runs_record=tmp_path / "docs" / "report-agent-runs.jsonl",
        report_runs_document=tmp_path / "docs" / "report-agent.md",
        report_eval_runs=tmp_path / "var" / "evals" / "report-agent",
        # The inspection agent's, under the test's own folder as well.
        inspection_runs_record=tmp_path / "docs" / "inspection-agent-runs.jsonl",
        inspection_runs_document=tmp_path / "docs" / "inspection-agent.md",
        inspection_eval_runs=tmp_path / "var" / "evals" / "inspection-agent",
        # The Owner reply agent's, under the test's own folder as well.
        owner_reply_runs_record=tmp_path / "docs" / "owner-reply-agent-runs.jsonl",
        owner_reply_runs_document=tmp_path / "docs" / "owner-reply-agent.md",
        owner_reply_eval_runs=tmp_path / "var" / "evals" / "owner-reply-agent",
        # The eval of the Owner reply agent's repair, under the test's own
        # folder as well.
        owner_reply_repair_runs_record=(
            tmp_path / "docs" / "owner-reply-repair-runs.jsonl"
        ),
        owner_reply_repair_runs_document=tmp_path / "docs" / "owner-reply-repair.md",
        owner_reply_repair_eval_runs=tmp_path / "var" / "evals" / "owner-reply-repair",
        # The homeowner assistant's, under the test's own folder as well.
        homeowner_assistant_runs_record=(
            tmp_path / "docs" / "homeowner-assistant-runs.jsonl"
        ),
        homeowner_assistant_runs_document=(
            tmp_path / "docs" / "homeowner-assistant.md"
        ),
        homeowner_assistant_eval_runs=(
            tmp_path / "var" / "evals" / "homeowner-assistant"
        ),
        # The architectural request agent's, under the test's own folder too.
        architectural_request_runs_record=(
            tmp_path / "docs" / "architectural-request-agent-runs.jsonl"
        ),
        architectural_request_runs_document=(
            tmp_path / "docs" / "architectural-request-agent.md"
        ),
        architectural_request_eval_runs=(
            tmp_path / "var" / "evals" / "architectural-request-agent"
        ),
    )
    use_files(handed_in)
    yield handed_in
    use_files(None)
    # Every lock a test took is let go of, as when a command ends.
    for guard in HELD:
        guard.unlock()
    HELD.clear()


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


@pytest.fixture
def inbox(world: World) -> Inbox:
    """Company A with an association that has a ledger, one that has none,
    and a vendor with an email address."""
    return build_inbox(world)

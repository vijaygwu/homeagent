"""Where the agents keep what they write outside the database.

Sixteen of these files are under docs/evals/, which git tracks: for each
of the six agents that call a model, and for the eval of the Owner reply
agent's repair, the record of every run that spent money or a set, for the
command and for a person; and the record of the tuning harness's runs, for
its two commands and for a person (docs/specs/t2-a-tuning-harness.md).
The homeowner assistant's record and its page are not there yet: each is
written by a first live run, and is tracked from then. The rest are under
var/, which git ignores: the spend ledger and its lock, which are one for
all the agents and the harness, the results of each run of each eval, and
the folder of each run of the harness.

Under HA_TESTING none of them can be reached: a test hands in files of its
own with `use_files`, so that no test writes to the tracked record or to
this checkout's ledger.
"""

from dataclasses import dataclass
from pathlib import Path

from django.conf import settings

from agents.spend import SpendFiles

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class AgentFiles:
    # var/model-spend.jsonl and var/model-spend.lock.
    spend_ledger: Path
    spend_lock: Path
    # docs/evals/invoice-agent-runs.jsonl: only ever appended to, and only
    # by the commands the spec names.
    runs_record: Path
    # docs/evals/invoice-agent.md: the same record for a person to read.
    runs_document: Path
    # var/evals/invoice-agent/: one folder per run of the eval.
    eval_runs: Path
    # The same three for the lender questionnaire agent:
    # docs/evals/lender-agent-runs.jsonl, docs/evals/lender-agent.md and
    # var/evals/lender-agent/.
    lender_runs_record: Path
    lender_runs_document: Path
    lender_eval_runs: Path
    # The same three for the board report agent:
    # docs/evals/report-agent-runs.jsonl, docs/evals/report-agent.md and
    # var/evals/report-agent/.
    report_runs_record: Path
    report_runs_document: Path
    report_eval_runs: Path
    # The same three for the inspection agent, which reads the photographs:
    # docs/evals/inspection-agent-runs.jsonl, docs/evals/inspection-agent.md
    # and var/evals/inspection-agent/.
    inspection_runs_record: Path
    inspection_runs_document: Path
    inspection_eval_runs: Path
    # The same three for the Owner reply agent, which drafts replies to
    # owners' emails: docs/evals/owner-reply-agent-runs.jsonl,
    # docs/evals/owner-reply-agent.md and var/evals/owner-reply-agent/.
    owner_reply_runs_record: Path
    owner_reply_runs_document: Path
    owner_reply_eval_runs: Path
    # The same three for the eval of the Owner reply agent's repair, which
    # asks once more for an answer code left out
    # (docs/specs/m4-2-3-owner-reply-repair.md):
    # docs/evals/owner-reply-repair-runs.jsonl,
    # docs/evals/owner-reply-repair.md and var/evals/owner-reply-repair/.
    owner_reply_repair_runs_record: Path
    owner_reply_repair_runs_document: Path
    owner_reply_repair_eval_runs: Path
    # The same three for the homeowner assistant, which answers owners'
    # questions in the portal (docs/specs/m4-3-homeowner-assistant.md):
    # docs/evals/homeowner-assistant-runs.jsonl,
    # docs/evals/homeowner-assistant.md and var/evals/homeowner-assistant/.
    homeowner_assistant_runs_record: Path
    homeowner_assistant_runs_document: Path
    homeowner_assistant_eval_runs: Path
    # The same three for the architectural request agent, which reads what an
    # association's documents say of a request to change a home
    # (docs/specs/m4-8-architectural-request-agent.md):
    # docs/evals/architectural-request-agent-runs.jsonl,
    # docs/evals/architectural-request-agent.md and
    # var/evals/architectural-request-agent/.
    architectural_request_runs_record: Path
    architectural_request_runs_document: Path
    architectural_request_eval_runs: Path
    # The tuning harness's three: docs/evals/tuning-runs.jsonl, only ever
    # appended to, and only by the harness's two commands;
    # docs/evals/tuning.md, the same record for a person to read; and
    # var/tune/, one folder per run under the folder of its agent. Each
    # has a default of None, and they stand last, so that no place that
    # builds these files without them changes.
    tuning_runs_record: Path | None = None
    tuning_runs_document: Path | None = None
    tuning_runs: Path | None = None

    @property
    def spend(self) -> SpendFiles:
        """The guard's files: one ledger, one lock, and the one list of the
        tracked records: the first five agents', the repair eval's, the
        sixth, the homeowner assistant's, the seventh, the
        architectural request agent's, the eighth, and the tuning
        harness's after them where it is set. Whichever command
        builds a guard, it asks every one of them whether money was ever
        spent: a ledger that is missing is not started empty where a
        tuning run has spent money."""
        records: tuple[Path, ...] = (
            self.runs_record,
            self.lender_runs_record,
            self.report_runs_record,
            self.inspection_runs_record,
            self.owner_reply_runs_record,
            self.owner_reply_repair_runs_record,
            self.homeowner_assistant_runs_record,
            self.architectural_request_runs_record,
        )
        if self.tuning_runs_record is not None:
            records = (*records, self.tuning_runs_record)
        return SpendFiles(
            ledger=self.spend_ledger, lock=self.spend_lock, runs_records=records
        )


def repository_files() -> AgentFiles:
    """The files of this checkout."""
    return AgentFiles(
        spend_ledger=REPO_ROOT / "var" / "model-spend.jsonl",
        spend_lock=REPO_ROOT / "var" / "model-spend.lock",
        runs_record=REPO_ROOT / "docs" / "evals" / "invoice-agent-runs.jsonl",
        runs_document=REPO_ROOT / "docs" / "evals" / "invoice-agent.md",
        eval_runs=REPO_ROOT / "var" / "evals" / "invoice-agent",
        lender_runs_record=REPO_ROOT / "docs" / "evals" / "lender-agent-runs.jsonl",
        lender_runs_document=REPO_ROOT / "docs" / "evals" / "lender-agent.md",
        lender_eval_runs=REPO_ROOT / "var" / "evals" / "lender-agent",
        report_runs_record=REPO_ROOT / "docs" / "evals" / "report-agent-runs.jsonl",
        report_runs_document=REPO_ROOT / "docs" / "evals" / "report-agent.md",
        report_eval_runs=REPO_ROOT / "var" / "evals" / "report-agent",
        inspection_runs_record=(
            REPO_ROOT / "docs" / "evals" / "inspection-agent-runs.jsonl"
        ),
        inspection_runs_document=REPO_ROOT / "docs" / "evals" / "inspection-agent.md",
        inspection_eval_runs=REPO_ROOT / "var" / "evals" / "inspection-agent",
        owner_reply_runs_record=(
            REPO_ROOT / "docs" / "evals" / "owner-reply-agent-runs.jsonl"
        ),
        owner_reply_runs_document=(
            REPO_ROOT / "docs" / "evals" / "owner-reply-agent.md"
        ),
        owner_reply_eval_runs=REPO_ROOT / "var" / "evals" / "owner-reply-agent",
        owner_reply_repair_runs_record=(
            REPO_ROOT / "docs" / "evals" / "owner-reply-repair-runs.jsonl"
        ),
        owner_reply_repair_runs_document=(
            REPO_ROOT / "docs" / "evals" / "owner-reply-repair.md"
        ),
        owner_reply_repair_eval_runs=REPO_ROOT / "var" / "evals" / "owner-reply-repair",
        homeowner_assistant_runs_record=(
            REPO_ROOT / "docs" / "evals" / "homeowner-assistant-runs.jsonl"
        ),
        homeowner_assistant_runs_document=(
            REPO_ROOT / "docs" / "evals" / "homeowner-assistant.md"
        ),
        homeowner_assistant_eval_runs=(
            REPO_ROOT / "var" / "evals" / "homeowner-assistant"
        ),
        architectural_request_runs_record=(
            REPO_ROOT / "docs" / "evals" / "architectural-request-agent-runs.jsonl"
        ),
        architectural_request_runs_document=(
            REPO_ROOT / "docs" / "evals" / "architectural-request-agent.md"
        ),
        architectural_request_eval_runs=(
            REPO_ROOT / "var" / "evals" / "architectural-request-agent"
        ),
        tuning_runs_record=REPO_ROOT / "docs" / "evals" / "tuning-runs.jsonl",
        tuning_runs_document=REPO_ROOT / "docs" / "evals" / "tuning.md",
        tuning_runs=REPO_ROOT / "var" / "tune",
    )


_in_use: AgentFiles | None = None


def use_files(files: AgentFiles | None) -> None:
    """Hand in the files to use in place of the checkout's own, or None to
    go back to them. For tests."""
    global _in_use
    _in_use = files


def agent_files() -> AgentFiles:
    """The files a command writes to."""
    if _in_use is not None:
        return _in_use
    if settings.TESTING:
        raise RuntimeError(
            "under HA_TESTING the agent's files are handed in with use_files, "
            "so that no test writes to the tracked record or the spend ledger"
        )
    return repository_files()

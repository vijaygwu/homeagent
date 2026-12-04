"""Where the agents keep what they write outside the database.

Twelve of these files are under docs/evals/, which git tracks: for each of
the five agents that call a model, and for the eval of the Owner reply
agent's repair, the record of every run that spent money or a set, for the
command and for a person. Eleven of the twelve are there today: the repair
eval's record of its runs is written by its first live run, and is tracked
from then. The rest are under var/, which git ignores: the
spend ledger and its lock, which are one for all the agents, and the
results of each run of each eval.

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

    @property
    def spend(self) -> SpendFiles:
        """The guard's files: one ledger, one lock, and the one list of the
        tracked records: every agent's, and the repair eval's, the sixth.
        Whichever command builds a guard, it asks all six records whether
        money was ever spent."""
        return SpendFiles(
            ledger=self.spend_ledger,
            lock=self.spend_lock,
            runs_records=(
                self.runs_record,
                self.lender_runs_record,
                self.report_runs_record,
                self.inspection_runs_record,
                self.owner_reply_runs_record,
                self.owner_reply_repair_runs_record,
            ),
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

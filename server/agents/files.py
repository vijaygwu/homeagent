"""Where the invoice agent keeps what it writes outside the database.

Two of these files are tracked by git, under docs/evals/: the record of
every run that spent money or a set, for the command and for a person. The
rest are under var/, which git ignores: the spend ledger, its lock, and the
results of each run of the eval.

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

    @property
    def spend(self) -> SpendFiles:
        return SpendFiles(
            ledger=self.spend_ledger,
            lock=self.spend_lock,
            runs_record=self.runs_record,
        )


def repository_files() -> AgentFiles:
    """The files of this checkout."""
    return AgentFiles(
        spend_ledger=REPO_ROOT / "var" / "model-spend.jsonl",
        spend_lock=REPO_ROOT / "var" / "model-spend.lock",
        runs_record=REPO_ROOT / "docs" / "evals" / "invoice-agent-runs.jsonl",
        runs_document=REPO_ROOT / "docs" / "evals" / "invoice-agent.md",
        eval_runs=REPO_ROOT / "var" / "evals" / "invoice-agent",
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

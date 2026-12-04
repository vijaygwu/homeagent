"""The tracked record of the tuning harness's runs, and the page made
from it (docs/specs/t2-a-tuning-harness.md, "The records").

`docs/evals/tuning-runs.jsonl` is only ever appended to, one JSON object
a line, by the harness's two commands and by nothing else. A run with the
stand-in writes none. With the five agents' records and the repair
eval's it tells the spend guard whether money has ever been spent,
whatever has become of the ledger. Its lines hold no text of a candidate,
no reply and no picture: a time, an id, a version of the fixed text and
its hash, two models, the sets and the hashes of their files, counts, and
what the ledger holds.

There are five kinds of line:

- `opened`: a run is about to make its first request;
- `closed`: a run ended, and how;
- `check_opened`: a check of a run's candidate is about to make its
  first request;
- `checked`: a check asked both texts for every case of its set;
- `check_stopped`: a check stopped before it had.

`docs/evals/tuning.md` is the same record for a person to read. It is
written again from the lines each time one is added. Nothing in either is
a measurement, and no sentence of the page calls one so.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from agents.inspection_grading import CLASSES
from agents.prices import micro_to_dollars
from agents.record import Json, read_record
from agents.spend import append_line

OPENED = "opened"
CLOSED = "closed"
CHECK_OPENED = "check_opened"
CHECKED = "checked"
CHECK_STOPPED = "check_stopped"

# How a run can end.
STOPPED = "stopped"
NOTHING_TO_TUNE = "nothing_to_tune"
FULL_SCORE = "full_score"
BUDGET = "budget"
ENDINGS = (STOPPED, NOTHING_TO_TUNE, FULL_SCORE, BUDGET)

# What a check prints, and the page says under each check.
ASKED_ONCE = (
    "Each text was asked once for each case. How far one text differs from "
    "itself between two passes was not measured, so a difference of a few "
    "cases may be chance."
)


# --- Appending -----------------------------------------------------------------------


def append_opened(
    path: Path,
    *,
    at: str,
    run_id: str,
    agent: str,
    version: str,
    fixed_text_sha256: str,
    model: str,
    reflection_model: str,
    train: str,
    val: str,
    check: str,
    golden_sha256: str,
    tune_sha256: str,
    budget: int,
    max_usd: str,
    dspy: str,
    gepa: str,
) -> None:
    """A run is about to make its first request: its id, the agent, the
    time, the starting version with the hash of its fixed text, both
    models, the three sets with the hashes of the two files they are read
    from, the budget, the run's own limit, and the two tools' versions as
    they are installed."""
    append_line(
        path,
        {
            "kind": OPENED,
            "at": at,
            "run": run_id,
            "agent": agent,
            "version": version,
            "fixed_text_sha256": fixed_text_sha256,
            "model": model,
            "reflection_model": reflection_model,
            "train": train,
            "val": val,
            "check": check,
            "golden_sha256": golden_sha256,
            "tune_sha256": tune_sha256,
            "budget": budget,
            "max_usd": max_usd,
            "dspy": dspy,
            "gepa": gepa,
        },
    )


def append_closed(
    path: Path,
    *,
    at: str,
    run_id: str,
    ended: str,
    why: str | None,
    rollouts: int,
    sent: int,
    proposals: int,
    no_text: Mapping[str, int],
    start_right: int | None,
    best_right: int | None,
    candidate_fixed_text_sha256: str | None,
    tokens: Mapping[str, int],
    cost_microusd: int,
) -> None:
    """A run ended: how, and for a run that stopped why; the rollouts
    made and how many were sent; the proposals and how many gave no text,
    by reason; the starting text's and the best text's count of right
    cases on the val set, each null where the text has no count; the hash
    of the candidate's fixed text where one was put forward; and the cost
    and the tokens the ledger holds under the run's id."""
    append_line(
        path,
        {
            "kind": CLOSED,
            "at": at,
            "run": run_id,
            "ended": ended,
            "why": why,
            "rollouts": rollouts,
            "sent": sent,
            "proposals": proposals,
            "no_text": dict(no_text),
            "start_right": start_right,
            "best_right": best_right,
            "candidate_fixed_text_sha256": candidate_fixed_text_sha256,
            "tokens": dict(tokens),
            "cost_microusd": cost_microusd,
        },
    )


def append_check_opened(
    path: Path,
    *,
    at: str,
    check_id: str,
    run_id: str,
    model: str,
    check: str,
    tune_sha256: str,
    start_fixed_text_sha256: str,
    candidate_fixed_text_sha256: str,
    max_usd: str,
) -> None:
    """A check of a run's candidate is about to make its first request:
    its own id, the run's, the time, the model, the set with the hash of
    the tune file, the hash of each of the two fixed texts, and the
    check's own limit."""
    append_line(
        path,
        {
            "kind": CHECK_OPENED,
            "at": at,
            "check_id": check_id,
            "run": run_id,
            "model": model,
            "check": check,
            "tune_sha256": tune_sha256,
            "start_fixed_text_sha256": start_fixed_text_sha256,
            "candidate_fixed_text_sha256": candidate_fixed_text_sha256,
            "max_usd": max_usd,
        },
    )


def append_checked(
    path: Path,
    *,
    at: str,
    check_id: str,
    run_id: str,
    start: Mapping[str, int],
    candidate: Mapping[str, int],
    sent: int,
    tokens: Mapping[str, int],
    cost_microusd: int,
) -> None:
    """A check asked both texts for every case of its set: for each text
    its count of each of the five classes, the rollouts sent, and the
    cost and the tokens the ledger holds under the check's id."""
    append_line(
        path,
        {
            "kind": CHECKED,
            "at": at,
            "check_id": check_id,
            "run": run_id,
            "start": {name: start.get(name, 0) for name in CLASSES},
            "candidate": {name: candidate.get(name, 0) for name in CLASSES},
            "sent": sent,
            "tokens": dict(tokens),
            "cost_microusd": cost_microusd,
        },
    )


def append_check_stopped(
    path: Path,
    *,
    at: str,
    check_id: str,
    run_id: str,
    why: str,
    rollouts: int,
    tokens: Mapping[str, int],
    cost_microusd: int,
) -> None:
    """A check stopped: why, how many rollouts it had made, and the cost
    and the tokens the ledger holds under the check's id."""
    append_line(
        path,
        {
            "kind": CHECK_STOPPED,
            "at": at,
            "check_id": check_id,
            "run": run_id,
            "why": why,
            "rollouts": rollouts,
            "tokens": dict(tokens),
            "cost_microusd": cost_microusd,
        },
    )


# --- Reading -------------------------------------------------------------------------


def opening_of(lines: list[Json], run_id: str) -> Json | None:
    """The line a run wrote when it started, or None."""
    return next(
        (
            line
            for line in lines
            if line["kind"] == OPENED and line.get("run") == run_id
        ),
        None,
    )


def closing_of(lines: list[Json], run_id: str) -> Json | None:
    """The line a run wrote when it ended, or None."""
    return next(
        (
            line
            for line in lines
            if line["kind"] == CLOSED and line.get("run") == run_id
        ),
        None,
    )


# --- For a person --------------------------------------------------------------------

DOCUMENT_HEAD = """\
# Tuning runs: searches for a candidate text

Written by `manage.py tune_inspection_agent` and `manage.py
tune_check_inspection_agent` from `docs/evals/tuning-runs.jsonl`, each
time a line is added there. Do not edit it by hand.

A tuning run is a search on made-up cases for a candidate text. It starts
from a version of an agent's fixed text. An optimizer is shown the cases
of one set, three at a time, with what the agent's own grader found
wrong, and proposes other texts; each text that wins its three cases is
asked every case of a second set. The cases are drawings of made-up homes
with made-up rules, written by this project's own code.

A candidate is a text for a person to read. It changes nothing: no fixed
text, no request and nothing the product runs. It becomes a version only
by a person's change to the code, with the agent's own tests of its fixed
text and a live run of its tuning set.

A count on the set a run scores its texts on, `tune` or `tune-2`, is the
count the text was chosen by. It is no count of how good the text is: a
text chosen on a set is not judged on it. A check asks the starting text
and the candidate on a third set, which no run scores a text on.

Each text is asked once for a case. How far one text differs from itself
between two passes is not known, so a difference of a few cases, in a run
or in a check, may be chance. Nothing on this page was measured on a set
of 200, and no figure here says what an agent scores.
"""

_ENDED_IN_WORDS = {
    STOPPED: "stopped",
    NOTHING_TO_TUNE: (
        "nothing to tune: the starting text has every case of the set it is "
        "scored on right"
    ),
    FULL_SCORE: (
        "full score: a text that is not the starting text has every case of "
        "the set it is scored on right"
    ),
    BUDGET: "the budget is used, and no text has every case right",
}


def _tokens(line: Mapping[str, Any]) -> str:
    tokens = line.get("tokens") or {}
    return ", ".join(
        f"{name.replace('_', ' ')} {tokens.get(name, 0)}"
        for name in ("input", "output", "cache_read", "cache_write")
    )


def _cost_lines(line: Mapping[str, Any]) -> str:
    return (
        f"- Tokens: {_tokens(line)}\n"
        f"- Cost: {micro_to_dollars(line.get('cost_microusd', 0))} dollars, by "
        "the project's own ledger; the provider's bill is the authority\n"
    )


def _count(right: Any, of: str) -> str:
    return "no count" if right is None else f"{right} right on `{of}`"


def _opening_lines(opening: Mapping[str, Any]) -> str:
    """What a run's opening line holds, as the page lists it."""
    return (
        f"- Date: {str(opening['at'])[:10]}\n"
        f"- Agent: `{opening['agent']}`\n"
        f"- Starting text: `{opening['version']}` "
        f"(SHA-256 `{opening['fixed_text_sha256']}`)\n"
        f"- Model: `{opening['model']}`; the model that proposes: "
        f"`{opening['reflection_model']}`\n"
        f"- Shown `{opening['train']}`, scored on `{opening['val']}`, with "
        f"`{opening['check']}` held back\n"
        f"- Golden file SHA-256: `{opening['golden_sha256']}`; tune file "
        f"SHA-256: `{opening['tune_sha256']}`\n"
        f"- Budget: {opening['budget']} rollouts; limit: {opening['max_usd']} "
        "dollars\n"
        f"- DSPy {opening['dspy']}, GEPA {opening['gepa']}\n"
    )


def _closing_lines(opening: Mapping[str, Any], closing: Mapping[str, Any]) -> str:
    """What a run's closing line holds, as the page lists it."""
    ended = _ENDED_IN_WORDS.get(str(closing["ended"]), str(closing["ended"]))
    if closing["ended"] == STOPPED:
        ended += f" ({closing.get('why')})"
    no_text = closing.get("no_text") or {}
    without = (
        ", ".join(f"{reason} {count}" for reason, count in sorted(no_text.items()))
        or "none"
    )
    val = str(opening["val"])
    candidate = closing.get("candidate_fixed_text_sha256")
    return (
        f"- Ended: {ended}\n"
        f"- Rollouts: {closing.get('rollouts', 0)}, of which "
        f"{closing.get('sent', 0)} were sent\n"
        f"- Proposals: {closing.get('proposals', 0)}; gave no text: {without}\n"
        f"- The starting text: {_count(closing.get('start_right'), val)}; the "
        f"best text: {_count(closing.get('best_right'), val)}\n"
        + (
            "- Candidate: none was put forward\n"
            if candidate is None
            else f"- Candidate: put forward (SHA-256 of its fixed text `{candidate}`)\n"
        )
        + _cost_lines(closing)
    )


def _counts(counts: Mapping[str, Any]) -> str:
    return ", ".join(
        f"{name.replace('_', ' ')} {counts.get(name, 0)}" for name in CLASSES
    )


def _check_lines(lines: list[Json], opened: Mapping[str, Any]) -> str:
    """One check of a run, as the page lists it under the run."""
    check_id = opened.get("check_id")
    ended = next(
        (
            line
            for line in lines
            if line["kind"] in (CHECKED, CHECK_STOPPED)
            and line.get("check_id") == check_id
        ),
        None,
    )
    text = (
        f"\n### Check {check_id}\n\n"
        f"- Date: {str(opened['at'])[:10]}\n"
        f"- Model: `{opened['model']}`\n"
        f"- Set: `{opened['check']}` (tune file SHA-256 `{opened['tune_sha256']}`)\n"
        f"- Limit: {opened['max_usd']} dollars\n"
    )
    if ended is None:
        return text + "- Result: not closed. The check ended with no closing line.\n"
    if ended["kind"] == CHECK_STOPPED:
        return text + (
            f"- Result: stopped ({ended.get('why')}) after "
            f"{ended.get('rollouts', 0)} rollouts\n" + _cost_lines(ended)
        )
    return text + (
        f"- The starting text: {_counts(ended.get('start') or {})}\n"
        f"- The candidate: {_counts(ended.get('candidate') or {})}\n"
        f"- Rollouts sent: {ended.get('sent', 0)}\n"
        f"- {ASKED_ONCE}\n" + _cost_lines(ended)
    )


def render_document(lines: list[Json]) -> str:
    """The record as a page: its head, which says what a tuning run is
    and what a count is not, and then one entry for each run, in the order
    they were made, with its checks under it. A run with an opening line
    and no closing line, which a process that was killed leaves, is shown
    as not closed, with what its opening line holds; a check the same."""
    parts = [DOCUMENT_HEAD]
    openings = [line for line in lines if line["kind"] == OPENED]
    if not openings:
        parts.append("\nNo tuning run has been made.\n")
    for opening in openings:
        run_id = opening.get("run")
        parts.append(f"\n## Run {run_id}\n\n")
        parts.append(_opening_lines(opening))
        closing = closing_of(lines, str(run_id))
        if closing is None:
            parts.append(
                "- Ended: not closed. The run ended with no closing line, and "
                "put nothing forward.\n"
            )
        else:
            parts.append(_closing_lines(opening, closing))
        for line in lines:
            if line["kind"] == CHECK_OPENED and line.get("run") == run_id:
                parts.append(_check_lines(lines, line))
    return "".join(parts)


def write_document(record: Path, document: Path) -> None:
    """Write the page again from the record's lines."""
    document.parent.mkdir(parents=True, exist_ok=True)
    document.write_text(render_document(read_record(record)), encoding="utf-8")

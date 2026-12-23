"""What each agent was measured at, held to the tracked runs files
(docs/specs/a1-agent-track-record.md, criterion 25). No database.
"""

import datetime
import json
from collections.abc import Iterable
from pathlib import Path

from agents import measured as module
from agents.architectural_request_model import CURRENT_ARCHITECTURAL_PROMPT
from agents.measured import MEASUREMENTS, Closed, measured

EVALS = Path(__file__).resolve().parents[3] / "docs" / "evals"
# The tracked runs file of each agent's command. The other files of the
# folder are an agent that has no version of its own, or none.
FILES = {
    "record_vendor_invoice": "invoice-agent-runs.jsonl",
    "finalize_lender_questionnaire": "lender-agent-runs.jsonl",
    "make_board_packet": "report-agent-runs.jsonl",
    "record_inspection_finding": "inspection-agent-runs.jsonl",
    "finalize_owner_reply": "owner-reply-agent-runs.jsonl",
    "post_assistant_answer": "homeowner-assistant-runs.jsonl",
    "record_architectural_decide_by_day": "architectural-request-agent-runs.jsonl",
}
# The runs files that are no agent's version: the repair of an owner's
# reply, and the search for a wording.
OTHERS = {"owner-reply-repair-runs.jsonl", "tuning-runs.jsonl"}
_MODEL = "claude-opus-5-5"


def _closings(lines: Iterable[str]) -> tuple[Closed, ...]:
    """Every measurement a runs file closed, oldest first, with the version
    its opening names. A report's usable drafts are its right cases. A line that
    closes a comparison of two versions is held to no mark, and is none."""
    opened: dict[str, tuple[str, str]] = {}
    closed = []
    for line in lines:
        entry = json.loads(line)
        if entry.get("kind") != "measurement":
            continue
        if entry["event"] == "opened":
            opened[entry["run"]] = (entry["model"], entry["prompt_version"])
        elif entry["event"] == "closed" and "comparison" not in entry:
            counts = entry["counts"]
            closed.append(
                Closed(
                    datetime.datetime.fromisoformat(entry["at"])
                    .astimezone(datetime.UTC)
                    .date(),
                    *opened[entry["run"]],
                    right=counts["right"] if "right" in counts else counts["usable"],
                    of=sum(counts.values()),
                    passed=entry["passed"],
                )
            )
    return tuple(closed)


def _lines(name: str) -> list[str]:
    return (EVALS / name).read_text(encoding="utf-8").splitlines()


def test_the_constant_is_what_the_runs_files_give() -> None:
    """protects=criterion 25: what the page says an agent was measured at is
    what the tracked record says;
    fails_when=`MEASUREMENTS` lacks a closed measurement of a runs file,
    holds one no file has, or gives another day, version, count or outcome;
    a closing line is added to a file with no change to the constant; or a
    runs file is in the folder that this test does not know;
    no_claim=the files as they are in this tree.
    """
    assert {path.name for path in EVALS.glob("*-runs.jsonl")} == {
        *FILES.values(),
        *OTHERS,
    }
    assert set(MEASUREMENTS) == set(FILES)
    for command, name in FILES.items():
        assert _closings(_lines(name)) == MEASUREMENTS[command], command
        assert MEASUREMENTS[command], command


def test_one_closing_more_fails_the_comparison() -> None:
    """protects=criterion 25: the test above sees a measurement nobody
    wrote into the constant;
    fails_when=two lines that open and close a measurement more leave the
    comparison as it was, or the lines of a tuning run change it;
    no_claim=lines made here and added to the invoice agent's in memory.
    """
    held = _lines("invoice-agent-runs.jsonl")
    tuning = json.dumps({"kind": "tuning", "run": "t", "event": "closed"})
    assert _closings([*held, tuning]) == MEASUREMENTS["record_vendor_invoice"]
    more = _made(("2026-12-23", "v3", 498, 500, True))
    assert _closings([*held, *more]) != MEASUREMENTS["record_vendor_invoice"]


def test_the_comparison_of_two_versions_is_no_measurement() -> None:
    """protects=the architectural request agent's version in use is shown with its
    own pass, and the comparison after it, of the older version, is told neither as
    a pass nor as a miss;
    fails_when=the version in use has no measurement of its own, or the comparison's
    line counts as one;
    no_claim=the record as it is in this tree.
    """
    command = "record_architectural_decide_by_day"
    compared = [line for line in _lines(FILES[command]) if '"comparison"' in line]
    assert len(compared) == 1 and json.loads(compared[0])["passed"] is None
    found = measured(
        MEASUREMENTS[command], _MODEL, CURRENT_ARCHITECTURAL_PROMPT.version
    )
    assert found is not None and found.missed_since is None
    assert (found.passed.right, found.passed.of) == (116, 120)


def _made(*runs: tuple[str, str, int, int, bool]) -> list[str]:
    """The lines of a runs file of these measurements: the day, the
    wording, the right cases of all of them, and whether it passed."""
    lines = []
    for place, (day, wording, right, of, passed) in enumerate(runs):
        run = f"run-{place}"
        at = f"{day}T12:00:00+00:00"
        lines += [
            json.dumps(
                {
                    "at": at,
                    "kind": "measurement",
                    "event": "opened",
                    "run": run,
                    "model": _MODEL,
                    "prompt_version": wording,
                }
            ),
            json.dumps(
                {
                    "at": at,
                    "kind": "measurement",
                    "event": "closed",
                    "run": run,
                    "counts": {"right": right, "wrong": of - right},
                    "passed": passed,
                }
            ),
        ]
    return lines


PASS_V2 = ("2026-11-26", "v2", 500, 500, True)
FAIL_V3 = ("2026-12-23", "v3", 480, 500, False)
PASS_V3 = ("2026-12-23", "v3", 500, 500, True)


def test_the_measurement_shown_is_the_running_versions_own_last_pass() -> None:
    """protects=criterion 25 and the spec's `measured`: a version is shown
    with the measurement it passed and with no other, and a later miss of
    another wording is told beside it;
    fails_when=a version with no measurement, or with a failed one alone, is
    given another version's; the wording that was measured last and passed
    is not given once it runs, or is given while another runs; a miss of
    another wording after the pass is left out, or one before it is told;
    the version's own later failure takes its pass away or is told as
    another's; or the last of two passes is not the one given;
    no_claim=runs files made here.
    """

    def shown(
        wording: str, *runs: tuple[str, str, int, int, bool]
    ) -> tuple[str, int, tuple[str, str] | None] | None:
        found = measured(_closings(_made(*runs)), _MODEL, wording)
        if found is None:
            return None
        missed = found.missed_since
        assert (found.passed.model, found.passed.prompt_version) == (_MODEL, wording)
        return (
            found.passed.on.isoformat(),
            found.passed.right,
            None if missed is None else (missed.on.isoformat(), missed.prompt_version),
        )

    old = ("2026-11-26", 500, None)
    # None run since: the running wording's own.
    assert shown("v2", PASS_V2) == old
    # The new wording passed and is in use, and was not taken up.
    assert shown("v3", PASS_V2, PASS_V3) == ("2026-12-23", 500, None)
    assert shown("v2", PASS_V2, PASS_V3) == old
    # The new wording failed: the old pass stands, with the miss beside it.
    assert shown("v2", PASS_V2, FAIL_V3) == ("2026-11-26", 500, ("2026-12-23", "v3"))
    # A running version with no pass of its own.
    assert shown("v3", PASS_V2, FAIL_V3) is None
    assert shown("v3", PASS_V2) is None
    assert shown("v2") is None
    assert measured(_closings(_made(PASS_V2)), "another-model", "v2") is None
    # A miss before the pass is not told; the later of two passes is given.
    earlier = ("2026-11-25", "v1", 400, 500, False)
    assert shown("v2", earlier, PASS_V2) == old
    again = ("2026-12-24", "v2", 499, 500, True)
    assert shown("v2", PASS_V2, FAIL_V3, again) == ("2026-12-24", 499, None)
    # Its own later failure is no other version's miss.
    own = ("2026-12-24", "v2", 470, 500, False)
    assert shown("v2", PASS_V2, own) == old


def test_the_module_reads_no_file() -> None:
    """protects=the runs files are not in the image, so what the page shows
    cannot need them;
    fails_when=agents/measured.py names a path, opens a file or imports
    another module than those written out here;
    no_claim=the source is read as text.
    """
    source = Path(module.__file__).read_text(encoding="utf-8")
    imports = [
        line for line in source.splitlines() if line.startswith(("import ", "from "))
    ]
    assert imports == [
        "import datetime",
        "from collections.abc import Sequence",
        "from dataclasses import dataclass",
    ]
    assert "open(" not in source and "read_text" not in source

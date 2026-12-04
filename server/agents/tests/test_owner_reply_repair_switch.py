"""The gate's hold on the switch of the Owner reply agent's repair loop
(docs/specs/m4-2-3-owner-reply-repair.md, "The switch is held to the
record"; criterion 23): the loop is on only with a repair that names the
draft's fixed text that runs and whose fixed text, with that draft's, has
a measurement in the tracked record of the repair eval that was closed,
completed and passed.

Two tests. The first asks `why_the_switch_is_not_measured` of the switch
as the module holds it, of the draft's fixed text that runs and of the
tracked record of this checkout, and fails on a reason: it is the test a
commit that switches the loop on without its measurement fails. The
second hands the same function records written out, so that each of its
conditions is held alone.

What a line of the record is, what a completed run of `repair-dev` is and
the page are `test_owner_reply_repair_record.py`'s.

No test of this file asks for a database, and none calls a model.
"""

from typing import Any

from agents import owner_reply_repair
from agents.files import repository_files
from agents.owner_reply_model import CURRENT_OWNER_REPLY_PROMPT, OWNER_REPLY_PROMPTS
from agents.owner_reply_repair import Repair, pair_version, repair_fixed_text_sha256
from agents.owner_reply_repair_record import (
    is_completed_dev_run,
    why_the_switch_is_not_measured,
)
from agents.record import read_record
from agents.tests.owner_reply_eval_support import MODEL
from agents.tests.owner_reply_repair_eval_support import (
    R1,
    REPAIR_DEV,
    REPAIR_HOLDOUT,
    REPAIR_TEST,
    closed_dev,
)

Json = dict[str, Any]
# The pair of fixed texts that would run, and its digest.
PROMPT = CURRENT_OWNER_REPLY_PROMPT
DIGEST = repair_fixed_text_sha256(PROMPT, R1)


def opened(
    run: str = "run-1",
    set_name: str = REPAIR_TEST,
    kind: str = "measurement",
    digest: str = DIGEST,
) -> Json:
    """The line a run on a set of 128 writes when it starts."""
    return {
        "kind": kind,
        "event": "opened",
        "at": "2026-12-05T10:00:00+00:00",
        "run": run,
        "set": set_name,
        "model": MODEL,
        "prompt_version": pair_version(PROMPT, R1),
        "fixed_text_sha256": digest,
        "golden_sha256": "c" * 64,
    }


def closed(
    run: str = "run-1",
    set_name: str = REPAIR_TEST,
    kind: str = "measurement",
    **ended: Any,
) -> Json:
    """The line that closes a run on a set of 128: completed and passed,
    but for what a test changes."""
    return {
        "kind": kind,
        "event": "closed",
        "at": "2026-12-05T10:30:00+00:00",
        "run": run,
        "set": set_name,
        "completed": True,
        "cases": 128,
        "reached": 128,
        "passed": True,
        **ended,
    }


def test_the_switch_is_on_only_with_a_repair_that_passed_its_measurement() -> None:
    """protects=the loop is on only where the repair that would run, with
    the draft's fixed text that runs, has passed on a set of 128 of the
    repair file that no run had touched: a commit that switches the loop
    on without its measurement, and one that moves the draft's fixed text
    while the loop is on, each fail the gate (criterion 23; owner reply
    rule 19 as the merge words it);
    fails_when=`CURRENT_REPAIR` is a repair and the tracked record of the
    repair eval holds no measurement of a set of 128 that was closed,
    completed and passed with the digest of that repair's fixed text and
    the draft's that runs, or the repair names another version of the
    draft's fixed text than the one that runs;
    no_claim=the tracked record of this checkout, read as it stands, and
    the switch as the module holds it when the test runs; with the loop
    off, as part one leaves it, the test holds nothing but that. It does
    not hold that the code of the graph is the code that was measured.
    """
    tracked = repository_files()
    lines = read_record(tracked.owner_reply_repair_runs_record)
    reason = why_the_switch_is_not_measured(
        owner_reply_repair.CURRENT_REPAIR, CURRENT_OWNER_REPLY_PROMPT, lines
    )
    assert reason is None, reason


def test_what_holds_the_switch_to_the_record() -> None:
    """protects=`why_the_switch_is_not_measured` gives no reason for the
    loop off, and for a repair only where it names the draft's fixed text
    that runs and the record holds a measurement of a set of 128 that was
    closed, completed and passed and whose digest is the digest of that
    pair (criterion 23);
    fails_when=a reason is given for a passed measurement of the right
    digest, on `repair-test` or, after a failed one there of another
    digest, on `repair-holdout`; or none is given for a record with no
    line, a failed measurement, one that was not completed or has no
    closing line, a run of `repair-dev`, a passed run on a set that an
    earlier run or an inspection had spent, a passed run that is no
    measurement, a passed measurement of another digest, a passed
    measurement on `repair-holdout` of the digest that failed on
    `repair-test`, which is a second try of one pair, or a repair whose
    `draft_version` is not the prompt's;
    no_claim=the records are written out here, some as no run of the eval
    would write them, so that each condition is held alone.
    """
    passed = [opened(), closed()]
    assert why_the_switch_is_not_measured(R1, PROMPT, passed) is None
    # The loop off needs no measurement.
    for lines in ([], passed, [opened(), closed(passed=False)]):
        assert why_the_switch_is_not_measured(None, PROMPT, lines) is None
    # A passed measurement on the second set, after a failed one on the
    # first of another pair: the second set is for a changed repair, and
    # this is the record of one.
    of_a_changed_repair = [
        opened(digest="0" * 64),
        closed(passed=False),
        opened("run-2", REPAIR_HOLDOUT),
        closed("run-2", REPAIR_HOLDOUT),
    ]
    assert why_the_switch_is_not_measured(R1, PROMPT, of_a_changed_repair) is None

    def reason(lines: list[Json], *said: str) -> None:
        why = why_the_switch_is_not_measured(R1, PROMPT, lines)
        assert why is not None, lines
        assert why.startswith(
            "the loop is on with the repair r1, and the record of the repair eval "
            "holds no measurement of a set of 128 that was closed, completed and "
            f"passed with the fixed text {pair_version(PROMPT, R1)} ({DIGEST}): "
        )
        for words in said:
            assert words in why, why

    # No line.
    reason([], "no run was made on repair-test; no run was made on repair-holdout")
    # A failed line.
    reason([opened(), closed(passed=False)], "run run-1, failed")
    reason([opened(), closed(passed=None)], "run run-1, failed")
    # A line that was not completed, and a run with no closing line.
    reason(
        [opened(), closed(completed=False, passed=None)],
        "run run-1, did not complete",
    )
    reason([opened(), closed(completed=False)], "run run-1, did not complete")
    reason([opened()], "run run-1, has no closing line")
    reason([opened(), closed("run-2")], "run run-1, has no closing line")
    # A run of `repair-dev`: as the eval writes one, and as a line that
    # calls itself a passed measurement.
    dev = closed_dev(fixed_text_sha256=DIGEST)
    assert is_completed_dev_run(dev)
    reason([dev], "no run was made on repair-test")
    reason(
        [opened(set_name=REPAIR_DEV), closed(set_name=REPAIR_DEV)],
        "no run was made on repair-test",
    )
    # A passed run on a set an earlier run had spent, which is no
    # measurement: as the eval writes it, a rerun.
    spent = [opened(), closed(completed=False, passed=None)]
    reason(
        [*spent, opened("run-2", kind="rerun"), closed("run-2", kind="rerun")],
        "run run-1, did not complete",
    )
    # The same where the later run calls itself a measurement, and where
    # the set was spent by an inspection.
    reason([*spent, opened("run-2"), closed("run-2")], "run run-1, did not complete")
    inspected = {
        "kind": "inspected",
        "at": "2026-12-05T09:00:00+00:00",
        "run": "run-0",
        "set": REPAIR_TEST,
    }
    reason(
        [inspected, opened(), closed()],
        "repair-test was spent by a line that opens no measurement",
    )
    # A passed run that is no measurement, with no line before it.
    reason(
        [opened(kind="rerun"), closed(kind="rerun")],
        "repair-test was spent by a line that opens no measurement",
    )
    # A passed line of another digest.
    reason(
        [opened(digest="0" * 64), closed()],
        "run run-1, was made with another fixed text",
    )
    with_no_digest = opened()
    del with_no_digest["fixed_text_sha256"]
    reason([with_no_digest, closed()], "run run-1, was made with another fixed text")
    # A passed measurement on the second set whose digest is the one that
    # failed on the first: a second try of one pair, which the eval makes
    # for nobody and which counts for nothing.
    a_second_try = [
        opened(),
        closed(passed=False),
        opened("run-2", REPAIR_HOLDOUT),
        closed("run-2", REPAIR_HOLDOUT),
    ]
    reason(
        a_second_try,
        "the measurement on repair-test, run run-1, failed; the pass on "
        "repair-holdout counts for nothing: the pair of fixed texts "
        f"{pair_version(PROMPT, R1)} ({DIGEST}) had its measurement on "
        "repair-test, run run-1: repair-holdout is for a changed repair, and no "
        "run is made on it with a pair that was measured on repair-test",
    )

    # A repair whose `draft_version` is not the prompt's, though the
    # record holds a passed measurement of the digest of that very pair.
    for repair, prompt in (
        (R1, OWNER_REPLY_PROMPTS["v1"]),
        (Repair("r1", "v1", R1.calls, R1.section, R1.rules), PROMPT),
    ):
        assert repair.draft_version != prompt.version
        digest = repair_fixed_text_sha256(prompt, repair)
        why = why_the_switch_is_not_measured(
            repair, prompt, [opened(digest=digest), closed()]
        )
        assert why == (
            f"the repair r1 was written for and is measured with the draft's "
            f"fixed text {repair.draft_version}, and the draft's fixed text that "
            f"runs is {prompt.version}: the loop is on only with the pair that "
            "was measured together"
        )
    # The pair that runs today names the draft's text that runs.
    assert R1.draft_version == PROMPT.version

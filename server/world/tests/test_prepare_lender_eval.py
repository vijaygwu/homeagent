"""`prepare_lender_eval` at small scale (A6-23): one association of the
small world brought to the end of June 2025 by the program of `make
prepare-lender-eval`, on a freshly loaded folder with its documents loaded.

All 50 associations of the full world, in shards side by side, are
prepared by `make prepare-lender-eval` alone.
"""

import datetime
from pathlib import Path
from uuid import UUID

import pytest
from django.db import connection

from agents.datasheet import data_sheet
from ledger.models import Budget, Period
from tenancy.context import set_company
from world.generator import EVENTS_FILE
from world.loader import ID_MAP_FILE
from world.management.commands import prepare_lender_eval
from world.management.commands.prove_years import shard_keys
from world.tests.conftest import Written
from world.tests.loading import Json, Ran, read_id_map, read_world, run
from world.tests.replaying import (
    REPLAY_REPORT_FILE,
    copy_dir,
    loaded_dir,
    read_events,
    write_events,
)
from world.tests.test_questions import SHEET_ORDER, Golden, own_figures

# The association of seed 1 at small scale that the test prepares, and the
# six months that are closed.
ANNUAL = "assoc-002"
MONTHS = [f"2025-{month:02d}" for month in range(1, 7)]
# The tables of the journal and of the bank: no row is added to them by a
# second or a third run.
BOOKS_AND_BANK = (
    "journal_entry",
    "journal_line",
    "owner_charge",
    "owner_payment",
    "owner_application",
    "vendor_bill",
    "vendor_bill_approval",
    "vendor_payment",
    "period_balance",
    "bank_account",
    "bank_statement",
    "bank_line",
    "bank_match",
    "bank_reconciliation",
    "ledger_budget",
    "ledger_budget_line",
)


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str, db: None) -> Path:
    """A folder of its own holding seed 1's small world and its events,
    loaded into a company of its own, with its documents written and
    loaded."""
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    loaded_dir(world_dir, small_world)
    for command in ("build_documents", "load_documents"):
        ran = run(command, world_dir)
        assert ran.exit_code == 0, ran.output
    return world_dir


def prepare(folder: Path, *flags: str) -> Ran:
    return run("prepare_lender_eval", folder, *flags)


def _ids(folder: Path) -> Json:
    return read_id_map(folder)


def _months(folder: Path, status: str) -> list[str]:
    """The months of the association with that status, in order."""
    return [
        first_day.isoformat()[:7]
        for first_day in Period.objects.filter(
            association_id=_ids(folder)["associations"][ANNUAL], status=status
        )
        .order_by("first_day")
        .values_list("first_day", flat=True)
    ]


def _rows() -> dict[str, int]:
    """How many rows each table of the books and the bank holds."""
    counts = {}
    with connection.cursor() as cursor:
        for table in BOOKS_AND_BANK:
            cursor.execute(f"SELECT count(*) FROM {table}")
            counts[table] = int(cursor.fetchone()[0])
    return counts


def _executed(ran: Ran) -> tuple[int, int, int, int]:
    """What one run of one association executed, from the line it prints:
    the replay's commands, the matchings, the lines they matched, and the
    other commands."""
    line = next(text for text in ran.output.splitlines() if text.startswith(ANNUAL))
    words = line.replace(",", "").split()
    replayed = int(words[words.index("executed") + 1])
    matchings = int(words[words.index("matchings") - 1])
    matched = int(words[words.index("matched") + 1])
    other = int(words[words.index("other") - 1])
    return replayed, matchings, matched, other


@pytest.mark.django_db
def test_prepare_lender_eval(folder: Path, small_world: Written) -> None:
    """protects=the eval's books are those a replay gives, closed through
    June 2025;
    fails_when=a month is left open, a second run executes a command, or a
    figure of the data sheet differs from the oracles;
    no_claim=one association of the small world.
    """
    ids = _ids(folder)
    set_company(UUID(ids["company"]))
    association_id = UUID(ids["associations"][ANNUAL])
    assert not (folder / REPLAY_REPORT_FILE).exists()
    assert _months(folder, "closed") == []

    first = prepare(folder, "--association", ANNUAL)
    assert first.exit_code == 0, first.output
    # January to June 2025 are closed, July is open, and the budget for
    # 2025 is adopted.
    assert _months(folder, "closed") == MONTHS
    assert _months(folder, "open")[0] == "2025-07"
    budget = Budget.objects.get(association_id=association_id)
    assert budget.first_month == datetime.date(2025, 1, 1)
    # Its replay wrote a report of its own, and left replay-report.json as
    # it was: there is none.
    assert (folder / "lender-eval" / f"{ANNUAL}-replay.json").exists()
    assert not (folder / REPLAY_REPORT_FILE).exists()
    assert sorted(path.name for path in (folder / "lender-eval").iterdir()) == [
        f"{ANNUAL}-replay.json"
    ]
    replayed, matchings, matched, other = _executed(first)
    # Three commands set the ledger up, and one for each money event; two
    # matchings a month; and the budget, the statements, the fees and the
    # interest, the reconciliations and the closes.
    assert replayed > 100 and matchings == 12 and matched > 0 and other > 12
    assert f"{ANNUAL}: January to June 2025 are closed" in first.output

    # The data sheet for its first unit and June equals, figure by figure,
    # what this test works out from the two oracles and world.json as of
    # 2025-06-30.
    world = read_world(folder)
    events = [
        event
        for event in read_events(folder)
        if event["association"] == ANNUAL and event["date"] <= "2025-06-30"
    ]
    golden = Golden(
        path=folder, world=world, events={ANNUAL: events}, facts={}, lines=[]
    )
    unit_key = golden.units(ANNUAL)[0]
    june = Period.objects.get(association_id=association_id, first_day="2025-06-01")
    sheet = data_sheet(association_id, UUID(ids["units"][unit_key]), june)
    expected = own_figures(golden, ANNUAL, unit_key)
    assert {figure.name: figure.value for figure in sheet} == expected
    assert [figure.name for figure in sheet] == SHEET_ORDER
    assert expected["as_of_date"] == "2025-06-30"
    # This association bills once a year, so the figures are not trivial:
    # it holds cash, its budget has assessments, and a home has a charge.
    assert expected["budget_annual_assessments"] != "0.00"
    assert expected["unit_latest_charge_period"] == "2025"
    assert expected["operating_cash"] not in ("0.00", expected["reserve_cash"])

    # A second run executes twelve commands, the two matchings of each of
    # the six months, which match no line; a third executes none; and no
    # row of the journal or of the bank's tables is added by either.
    rows = _rows()
    assert rows["journal_entry"] > 100 and rows["bank_reconciliation"] == 12
    second = prepare(folder, "--association", ANNUAL)
    assert second.exit_code == 0, second.output
    assert _executed(second) == (0, 12, 0, 0)
    assert _rows() == rows
    third = prepare(folder, "--association", ANNUAL)
    assert third.exit_code == 0, third.output
    assert _executed(third) == (0, 0, 0, 0)
    assert _rows() == rows
    assert _months(folder, "closed") == MONTHS
    assert not (folder / REPLAY_REPORT_FILE).exists()
    # The other two associations were not touched.
    assert Period.objects.filter(status="closed").count() == 6
    assert small_world.world["scale"] == "small"


@pytest.mark.django_db
def test_prepare_lender_eval_stops_at_the_first_step_that_fails(
    folder: Path, tmp_path: Path
) -> None:
    """With one event of the association made to fail in a copy of the
    folder, `prepare_lender_eval` exits 1 with a line that names the
    association and the step; `--shard 4/4`, which holds none of the three
    associations, exits 0; and an association or a shard that is none, and
    a folder with no id-map.json, are refused before anything runs."""
    ids = _ids(folder)
    set_company(UUID(ids["company"]))

    # A shard with no association says so and exits 0.
    empty = prepare(folder, "--shard", "4/4")
    assert empty.exit_code == 0, empty.output
    assert "shard 4 of 4 holds no association: nothing to prepare" in empty.output
    assert Period.objects.count() == 0
    # Bad arguments.
    unknown = prepare(folder, "--association", "assoc-999")
    assert unknown.exit_code == 1
    assert "assoc-999 is not an association of this world" in unknown.output
    for flags in (("--shard", "5/4"), ("--shard", "0/4"), ("--shard", "one"), ()):
        refused = prepare(folder, *flags)
        assert refused.exit_code != 0, flags
    both = prepare(folder, "--association", ANNUAL, "--shard", "1/4")
    assert both.exit_code != 0
    assert Period.objects.count() == 0

    # An assessment of the association for a unit the loader never made:
    # the replay fails, and the line names the association and the step.
    broken = copy_dir(folder, tmp_path / "broken")
    events = read_events(broken)
    place = next(
        index
        for index, event in enumerate(events)
        if event["association"] == ANNUAL and event["type"] == "assessment_due"
    )
    events[place] = {**events[place], "unit": "unit-002-9999"}
    write_events(broken, events)
    failed = prepare(broken, "--association", ANNUAL)
    assert failed.exit_code == 1, failed.output
    assert (
        f"{ANNUAL}: replay for 2025-06-30 failed: unit-002-9999 is not in {ID_MAP_FILE}"
    ) in failed.output
    assert _months(folder, "closed") == []

    # A month whose bank statement is not in the file: the months before it
    # are closed, and the line names the association, the step and the
    # month.
    no_statement = copy_dir(folder, tmp_path / "no-statement")
    events = [
        event
        for event in read_events(no_statement)
        if not (
            event["association"] == ANNUAL
            and event["type"] == "bank_statement"
            and event["period"] == "2025-03"
        )
    ]
    write_events(no_statement, events)
    failed = prepare(no_statement, "--association", ANNUAL)
    assert failed.exit_code == 1, failed.output
    assert f"{ANNUAL}: reconcile_month for 2025-03 failed: " in failed.output
    assert _months(folder, "closed") == ["2025-01", "2025-02"]

    # A folder with no id-map.json, and one with no events.jsonl.
    bare = copy_dir(folder, tmp_path / "bare")
    (bare / EVENTS_FILE).unlink()
    assert "events.jsonl does not exist" in prepare(bare, "--shard", "1/1").output
    (bare / ID_MAP_FILE).unlink()
    refused = prepare(bare, "--association", ANNUAL)
    assert refused.exit_code == 1 and "run load_world first" in refused.output


def test_the_shards_are_those_of_the_year_end_proof() -> None:
    """The associations of a shard are those `prove_years` gives it: the
    place of an association in key order, counted from 1, and the shard's
    number leave the same remainder."""
    keys = [f"assoc-{n:03d}" for n in range(1, 51)]
    shards = [shard_keys(keys, shard, 4) for shard in range(1, 5)]
    assert sorted(key for shard in shards for key in shard) == keys
    assert shards[0][:3] == ["assoc-001", "assoc-005", "assoc-009"]
    assert shards[3][:2] == ["assoc-004", "assoc-008"]
    assert shard_keys(["assoc-001", "assoc-002", "assoc-003"], 4, 4) == []
    assert prepare_lender_eval.MONTHS == MONTHS
    assert (prepare_lender_eval.YEAR, prepare_lender_eval.REPORT_FOLDER) == (
        2025,
        "lender-eval",
    )
    assert prepare_lender_eval.report_file("assoc-002") == (
        "lender-eval/assoc-002-replay.json"
    )

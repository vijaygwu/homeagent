"""The close desk on the world of seed 1 at the small scale (CD-8 and
CD-11 of docs/specs/m4-5-1-close-desk.md): a month closed through the desk
is the month `reconcile_month` and `close_month` leave, but for who did
it; `import_statements` takes in what `reconcile_month` takes in, under
its keys; and `seed_close_desk` prepares a named month and ends well
whatever has been done with it."""

from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.models import Proposal
from actions.tests.world import table_counts
from agents.close import AGENT_NAME
from agents.tests.close_support import (
    SEVEN,
    approve_step,
    approve_steps,
    carried_out,
    proposals_of,
    reject_pending,
)
from agents.tests.close_world import (
    ASSOCIATION,
    MONTH,
    SmallDesk,
    books_of_the_month,
    month_command,
    ok,
    rolled_back,
    small_desk,
)
from audit.models import AuditEntry
from conftest import executed
from ledger.models import BankMatch, BankStatement, JournalEntry
from tenancy.context import set_company
from tenancy.models import Unit
from world.tests.conftest import Written
from world.tests.loading import read_id_map, run
from world.tests.replaying import (
    bank_lines,
    close_month,
    loaded_dir,
    reconcile_month,
    replay,
    verify_ledger,
)

FEBRUARY, FEBRUARY_END = "2025-02", "2025-02-28"


@pytest.fixture
def desk(tmp_path: Path, small_world: Written, staff_password: str) -> SmallDesk:
    """The small world in a company of its own, with `assoc-003` replayed
    through January, its budget adopted and its two statements taken in."""
    folder = tmp_path / "world"
    folder.mkdir()
    return small_desk(folder, small_world)


def _verified(desk: SmallDesk, month: str = MONTH) -> tuple[str, str]:
    """What `verify_ledger` and `verify_statements` print for a month, each
    of which must find every check to hold."""
    ledger = ok(verify_ledger(desk.folder, ASSOCIATION, period=month))
    statements = ok(month_command("verify_statements", desk.folder, month))
    for output in (ledger, statements):
        assert "FAILED" not in output
        assert f"{ASSOCIATION} {month}: all " in output.splitlines()[-1]
        assert output.splitlines()[-1].endswith(" checks hold")
    set_company(desk.company_id)
    return ledger, statements


def _seed(desk: SmallDesk, month: str = MONTH, association: str = ASSOCIATION) -> Any:
    ran = run(
        "seed_close_desk", desk.folder, "--association", association, "--period", month
    )
    set_company(desk.company_id)
    return ran


# --- CD-8: the proof --------------------------------------------------------------


@pytest.mark.django_db
def test_a_month_closed_through_the_desk_is_the_month_the_commands_leave(
    desk: SmallDesk, small_world: Written
) -> None:
    """protects=the books come first: a month a person closes with the
    desk's seven approvals is, to the cent and line for line, the month
    `reconcile_month` and `close_month` leave, and passes both oracles;
    every entry and every step records the person who approved it;
    fails_when=an entry, a match, a reconciliation's figure, a stored
    balance or a month's status differs between the two ways, a check of
    `verify_ledger` or of `verify_statements` fails, a step leaves another
    number of audit entries than two by the accountant, a bank's item
    names another actor or command, or February does not close on top;
    no_claim=`assoc-003` of seed 1 at the small scale, January 2025; who
    reconciled and who closed differ between the two ways, on purpose,
    and are held here and not by the oracles.
    """
    association_id = desk.association_id
    events = small_world.events
    assert carried_out(association_id) == {
        "matches": 0,
        "bank_items": 0,
        "reconciliations": 0,
        "closed": [],
    }

    # The month as the two management commands leave it, read and then
    # undone.
    with rolled_back(desk.company_id):
        ok(reconcile_month(desk.folder, ASSOCIATION))
        ok(close_month(desk.folder, ASSOCIATION))
        set_company(desk.company_id)
        by_commands = books_of_the_month(association_id)
        verified_by_commands = _verified(desk)
        assert carried_out(association_id)["closed"] == [MONTH]
    assert carried_out(association_id)["closed"] == []

    # The month through the desk: prepared by the runner, and the seven
    # proposals approved in order by an accountant.
    prepared = desk.prepare()
    assert (prepared.state, prepared.month, prepared.number, prepared.steps) == (
        "prepared",
        MONTH,
        1,
        7,
    )
    (preparation,) = desk.preparations()
    assert [step["command"] for step in preparation.steps] == SEVEN
    assert carried_out(association_id)["matches"] == 0
    approve_steps(desk.accountant, preparation, 7)
    proposals = proposals_of(preparation)
    assert {
        (proposal.status, proposal.decided_by_staff_id) for proposal in proposals
    } == {("approved", desk.accountant_id)}

    # The same books, the same bank's side, the same stored balances.
    through_the_desk = books_of_the_month(association_id)
    assert through_the_desk == by_commands
    assert [status for _, status in through_the_desk["months"]][:2] == [
        "closed",
        "open",
    ]
    assert len(through_the_desk["balances"]) == 26
    # Every check of both oracles holds, and each prints what it printed
    # for the month the commands closed.
    assert _verified(desk) == verified_by_commands

    # The world's month has one fee on the operating account and one
    # interest line on the reserve account, and every other line matched.
    lines = {
        account: bank_lines(events, ASSOCIATION, account)
        for account in ("operating", "reserve")
    }
    assert [
        [line["kind"] for line in lines[account] if line["kind"] in ("fee", "interest")]
        for account in ("operating", "reserve")
    ] == [["fee"], ["interest"]]
    assert BankMatch.objects.filter(association_id=association_id).values(
        "bank_line_id"
    ).distinct().count() == sum(len(found) for found in lines.values())

    # Two audit entries for each step, both by the accountant: the
    # approval, and the command it carried out. The third entry that names
    # the proposal is the agent's own call, which ended `proposed`.
    for proposal in proposals:
        entries = list(
            AuditEntry.objects.filter(proposal_id=proposal.id).order_by("occurred_at")
        )
        assert sorted(
            (entry.actor_type, entry.command_name, entry.outcome) for entry in entries
        ) == sorted(
            [
                ("agent", proposal.command_name, "proposed"),
                ("staff", "approve_proposal", "executed"),
                ("staff", proposal.command_name, "executed"),
            ]
        )
        assert {entry.actor_id for entry in entries if entry.actor_type == "staff"} == {
            desk.accountant_id
        }
    # The two bank's items name the accountant and `record_bank_item`; so
    # do the reconciliations and the close.
    items = list(
        JournalEntry.objects.filter(association_id=association_id, kind="bank_item")
    )
    assert len(items) == 2
    for entry in items:
        assert (entry.actor_type, entry.actor_id, entry.command_name) == (
            "staff",
            desk.accountant_id,
            "record_bank_item",
        )
    january = desk.period()
    assert (january.status, january.closed_by_type, january.closed_by_id) == (
        "closed",
        "staff",
        desk.accountant_id,
    )
    for statement in BankStatement.objects.filter(association_id=association_id):
        (reconciliation,) = statement.bankreconciliation_set.all()
        assert (
            reconciliation.reconciled_by_type,
            reconciliation.reconciled_by_id,
        ) == ("staff", desk.accountant_id)
    # Nothing of the month was done by the system or by the agent.
    assert not AuditEntry.objects.filter(
        association_id=association_id,
        actor_type__in=("system", "agent"),
        outcome="executed",
        command_name__in=SEVEN,
    ).exists()

    # February on top, reconciled and closed by the management commands.
    ok(replay(desk.folder, ASSOCIATION, through=FEBRUARY_END))
    ok(reconcile_month(desk.folder, ASSOCIATION, FEBRUARY))
    ok(close_month(desk.folder, ASSOCIATION, FEBRUARY))
    checked = ok(verify_ledger(desk.folder, ASSOCIATION, period=FEBRUARY))
    assert "FAILED" not in checked
    assert f"{ASSOCIATION} {FEBRUARY}: all " in checked.splitlines()[-1]


# --- CD-11: import_statements ----------------------------------------------------


@pytest.mark.django_db
def test_import_statements_takes_in_what_reconcile_month_takes_in(
    tmp_path: Path, small_world: Written, staff_password: str
) -> None:
    """protects=a month can be left for the desk with its statements in and
    nothing after them, and the management command that reconciles it
    later finds them as its own;
    fails_when=`import_statements` matches, records or reconciles
    anything, runs under a key of its own so that `reconcile_month` is
    refused the statement, executes anything when it is run again, or
    exits 0 for a month the file has no statement of;
    no_claim=`assoc-003` of seed 1 at the small scale.
    """
    folder = loaded_dir(tmp_path, small_world)
    ok(replay(folder, ASSOCIATION))
    ids = read_id_map(folder)
    company_id, association_id = (
        UUID(ids["company"]),
        UUID(ids["associations"][ASSOCIATION]),
    )
    events = small_world.events

    set_company(company_id)
    before = table_counts()
    first = ok(month_command("import_statements", folder))
    set_company(company_id)
    lines = {
        account: len(bank_lines(events, ASSOCIATION, account))
        for account in ("operating", "reserve")
    }
    taken_in = "import_bank_statement ended executed"
    assert first.splitlines() == [
        f"{ASSOCIATION} {MONTH} operating: {taken_in}: {lines['operating']} lines",
        f"{ASSOCIATION} {MONTH} reserve: {taken_in}: {lines['reserve']} lines",
        f"{ASSOCIATION} {MONTH}: all 2 commands ended executed",
    ]
    # Two statements with their lines, two stored results, two audit
    # entries: nothing is matched, recorded or reconciled.
    assert table_counts() == {
        **before,
        "bank_statement": before["bank_statement"] + 2,
        "bank_line": before["bank_line"] + sum(lines.values()),
        "command_result": before["command_result"] + 2,
        "audit_entry": before["audit_entry"] + 2,
    }
    assert carried_out(association_id) == {
        "matches": 0,
        "bank_items": 0,
        "reconciliations": 0,
        "closed": [],
    }

    # Run again it executes nothing.
    counts = table_counts()
    again = ok(month_command("import_statements", folder))
    set_company(company_id)
    assert [line for line in again.splitlines() if "(replayed)" in line] == (
        again.splitlines()[:2]
    )
    assert table_counts() == counts

    # `reconcile_month` after it ends `executed`, with both imports found
    # as replays, and the month then closes and passes the oracle.
    reconciled = ok(reconcile_month(folder, ASSOCIATION))
    imports = [line for line in reconciled.splitlines() if "import_bank" in line]
    assert len(imports) == 2
    assert all("ended executed (replayed)" in line for line in imports)
    others = [
        line
        for line in reconciled.splitlines()
        if " ended " in line and "import_bank" not in line and ": all " not in line
    ]
    assert others and all(
        " ended executed" in line and "(replayed)" not in line for line in others
    )
    ok(close_month(folder, ASSOCIATION))
    assert "FAILED" not in ok(verify_ledger(folder, ASSOCIATION))

    # It exits 1 where `reconcile_month` raises: a month the file has no
    # statement of, an association that is not the world's, and a month
    # that is not written as one.
    for flags, reason in (
        (
            ("--association", ASSOCIATION, "--period", "2027-03"),
            "has no bank_statement",
        ),
        (
            ("--association", "assoc-999", "--period", MONTH),
            "is not an association of this world",
        ),
        (("--association", ASSOCIATION, "--period", "January"), "is not a month"),
    ):
        refused = run("import_statements", folder, *flags)
        assert refused.exit_code == 1, refused.output
        assert reason in refused.output
        assert reconcile_month(folder, flags[1], flags[3]).exit_code == 1


# --- CD-11: seed_close_desk ------------------------------------------------------


@pytest.mark.django_db
def test_seed_close_desk_prepares_a_named_month_and_ends_well(desk: SmallDesk) -> None:
    """protects=the demo's step prepares its month and never fails a
    release on a copy that visitors have used: it writes nothing where a
    level stands in the way, where the month's steps wait, where the
    month is closed or not the next to close, or where it is logged
    already as needing a person, and prepares again what a visitor turned
    down;
    fails_when=the seed prepares another month, executes anything in one
    of those cases, exits with anything but 0 in them, does not prepare
    again after every step was rejected, or exits 0 for an association or
    a month the world's ledger does not have;
    no_claim=`assoc-003` of seed 1 at the small scale; the levels are set
    by the world's admin through the command.
    """
    association_id = desk.association_id
    name = f"{ASSOCIATION} {MONTH}"

    def unchanged(why: str, month: str = MONTH) -> None:
        """The seed exits 0, says why in one line, and writes nothing."""
        before = table_counts()
        ran = _seed(desk, month)
        assert ran.exit_code == 0, ran.output
        assert ran.output.strip() == f"{ASSOCIATION} {month}: not prepared: {why}"
        assert table_counts() == before

    def level(command: str, value: str, association: UUID | None = None) -> None:
        payload: dict[str, Any] = {"command_name": command, "level": value}
        if association is not None:
            payload["association_id"] = str(association)
        executed("set_autonomy_level", payload, desk.admin)

    # Exit 1 for an association the world does not have, for one of the
    # world's that has no ledger, and for a month its ledger does not
    # have. Nothing is written.
    before = table_counts()
    for association, month, reason in (
        ("assoc-999", MONTH, "is not an association of this world"),
        ("assoc-001", MONTH, "its ledger has no such month"),
        (ASSOCIATION, "2031-01", "its ledger has no such month"),
        (ASSOCIATION, "January", "--period is a month written YYYY-MM"),
    ):
        refused = _seed(desk, month, association)
        assert refused.exit_code == 1, refused.output
        assert reason in refused.output
    assert table_counts() == before

    # `auto` for one of the three, for another association and then for
    # the company: nothing is written, and the release goes on.
    other = UUID(read_id_map(desk.folder)["associations"]["assoc-001"])
    for command in ("match_bank_statement", "reconcile_bank_account", "close_period"):
        for scope in (other, None):
            level(command, "auto", scope)
            unchanged(
                f"the level of {command} is auto, for the company or for an "
                "association; the close agent only proposes, so nothing is "
                "prepared"
            )
            level(command, "suggest", scope)
    # `off` for one of the four, for the association.
    for command in SEVEN[:3] + SEVEN[-1:]:
        level(command, "off", association_id)
        unchanged(f"agents are switched off for {command} there")
        level(command, "suggest", association_id)
    # A month that is not the association's earliest open month.
    unchanged(f"{FEBRUARY} is not its earliest open month", FEBRUARY)
    assert not Proposal.objects.filter(association_id=association_id).exists()

    # The named month is prepared: seven proposals that wait.
    first = _seed(desk)
    assert first.exit_code == 0, first.output
    assert first.output.strip() == f"{name}: prepared as number 1, 7 steps proposed"
    (preparation,) = desk.preparations()
    assert [step["command"] for step in preparation.steps] == SEVEN
    assert {proposal.status for proposal in proposals_of(preparation)} == {"pending"}
    assert proposals_of(preparation)[0].proposed_by_agent.name == AGENT_NAME
    assert carried_out(association_id)["matches"] == 0

    # Run again, the month's steps wait: nothing is executed. Also when a
    # visitor approved three of them, and rejected one and left three.
    waits = "it has a preparation whose steps wait for a person"
    unchanged(waits)
    approve_steps(desk.accountant, preparation, 3)
    unchanged(waits)
    executed(
        "reject_proposal",
        {"proposal_id": str(proposals_of(preparation)[6].id)},
        desk.admin,
    )
    unchanged(waits)

    # Once the rest is rejected, the seed prepares what is left of the
    # month: the four steps still needed, as number 2.
    assert reject_pending(desk.admin, preparation) == 3
    second = _seed(desk)
    assert second.exit_code == 0, second.output
    assert second.output.strip() == f"{name}: prepared as number 2, 4 steps proposed"
    _, left = desk.preparations()
    assert [step["command"] for step in left.steps] == SEVEN[3:]

    # Every step rejected: prepared again, as number 3.
    assert reject_pending(desk.admin, left) == 4
    third = _seed(desk)
    assert third.output.strip() == f"{name}: prepared as number 3, 4 steps proposed"
    *_, last = desk.preparations()
    assert (last.number, [step["command"] for step in last.steps]) == (3, SEVEN[3:])

    # Every step approved: the month is closed, and the seed writes
    # nothing from then on.
    approve_steps(desk.accountant, last, 4)
    assert desk.period().status == "closed"
    unchanged(f"{MONTH} is not its earliest open month")
    assert len(desk.preparations()) == 3


@pytest.mark.django_db
def test_seed_close_desk_logs_a_month_that_needs_a_person_once(
    desk: SmallDesk,
) -> None:
    """protects=a release does not fail, and says once what a person must
    look at, on a copy whose month cannot be prepared: the seed logs a
    month that needs a person with its reason and exits 0, and logs it no
    second time;
    fails_when=the seed exits other than 0 for such a month, proposes a
    step for it, logs another reason, or logs it again at the next run;
    no_claim=the one cause tried is a month whose operating account was
    reconciled through the desk and whose books then moved; `assoc-003` of
    seed 1 at the small scale.
    """
    association_id = desk.association_id
    prepared = desk.prepare()
    assert prepared.steps == 7
    (preparation,) = desk.preparations()
    approve_steps(desk.accountant, preparation, 3)
    reject_pending(desk.admin, preparation)
    # A payment is posted into the month: the reconciliation no longer
    # stands.
    unit_id = Unit.objects.filter(association_id=association_id).values_list(
        "id", flat=True
    )[0]
    executed(
        "record_owner_payment",
        {
            "unit_id": str(unit_id),
            "received_date": "2025-01-28",
            "amount_cents": 1_000,
            "method": "ach",
            "reference": None,
        },
        desk.admin,
    )
    logged = _seed(desk)
    assert logged.exit_code == 0, logged.output
    assert logged.output.strip() == (
        f"{ASSOCIATION} {MONTH}: needs a person (not_tied), logged as number 2"
    )
    assert [(one.number, one.outcome, one.reason) for one in desk.preparations()] == [
        (1, "prepared", None),
        (2, "needs_person", "not_tied"),
    ]
    before = table_counts()
    again = _seed(desk)
    assert again.exit_code == 0, again.output
    assert again.output.strip() == (
        f"{ASSOCIATION} {MONTH}: not prepared: it needs a person (not_tied), "
        "as preparation 2 says"
    )
    assert table_counts() == before
    assert approve_step(
        desk.accountant, proposals_of(preparation)[6].id
    ).error_code == ("proposal_not_pending")

"""A close that is refused part of the way (CD-10 of
docs/specs/m4-5-1-close-desk.md), on the world of seed 1 at the small
scale: three steps of January 2025 of `assoc-003` are approved, and then
the books change under the four that are left.

Each approval is a transaction of its own, so the steps carried out before
a refusal stay, a refused step stays pending, and the card says that the
books changed. One loaded world serves the three ways on: each is undone
before the next.
"""

from pathlib import Path

import pytest

from actions.tests.world import table_counts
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
    month_command,
    ok,
    rolled_back,
    small_desk,
)
from conftest import PASSWORD, executed
from ledger.models import Account, BankLine
from tenancy.context import set_company
from tenancy.models import Vendor
from world.generator import write_world
from world.tests.conftest import read_written
from world.tests.replaying import close_month, reconcile_month, verify_ledger

# What the first three steps leave: the operating account matched, its fee
# recorded and the account reconciled.
THREE = ["approved"] * 3
FOUR = ["pending"] * 4


@pytest.fixture
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SmallDesk:
    """The world of seed 1 at the small scale, written for this test and
    loaded into a company of its own, with `assoc-003` replayed through
    January, its budget adopted and its two statements taken in. The staff
    password is set as the loader reads it."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    written = tmp_path / "written"
    written.mkdir()
    write_world(written, 1, "small")
    folder = tmp_path / "world"
    folder.mkdir()
    return small_desk(folder, read_written(written))


def _interest_line(desk: SmallDesk) -> BankLine:
    """The reserve account's interest line of January."""
    return BankLine.objects.get(
        association_id=desk.association_id,
        kind="interest",
        statement__period__first_day=f"{MONTH}-01",
    )


def _verified(desk: SmallDesk) -> None:
    """Every check of both oracles holds for January."""
    for output in (
        ok(verify_ledger(desk.folder, ASSOCIATION)),
        ok(month_command("verify_statements", desk.folder)),
    ):
        assert "FAILED" not in output
        assert output.splitlines()[-1].endswith(" checks hold")
    set_company(desk.company_id)


@pytest.mark.django_db
def test_a_close_refused_part_of_the_way(desk: SmallDesk) -> None:
    """protects=a close that stops part of the way leaves books that are
    right as far as they go, says on its card that the books changed, and
    is finished by rejecting what is left and letting the next run prepare
    exactly the steps still needed;
    fails_when=after three approved steps and (a) a bill recorded in the
    month, (b) the reserve account's interest recorded by a person, or (c)
    the month reconciled and closed by the management commands, the card is
    not `changed`, a step that was carried out is undone, a refused step
    does not stay pending, the refusal is another than `already_matched`
    or `period_closed`; or in (a) and (b) the next run prepares other
    steps than those still needed or the month does not close; or in (c)
    the next run prepares anything for that month;
    no_claim=`assoc-003` of seed 1 at the small scale; one accountant.
    """
    association_id = desk.association_id
    accountant, admin = desk.accountant, desk.admin
    assert desk.prepare().steps == 7
    (first,) = desk.preparations()
    assert [step["command"] for step in first.steps] == SEVEN
    approve_steps(accountant, first, 3)
    assert desk.states() == [(1, "waiting", THREE + FOUR)]
    after_three = carried_out(association_id)
    assert (
        after_three["bank_items"],
        after_three["reconciliations"],
        after_three["closed"],
    ) == (1, 1, [])
    assert after_three["matches"] > 0
    pending = proposals_of(first)[3:]
    assert [proposal.command_name for proposal in pending] == SEVEN[3:]

    # (a) A bill is recorded in the month.
    with rolled_back(desk.company_id):
        executed(
            "record_vendor_invoice",
            {
                "association_id": str(association_id),
                "vendor_id": str(Vendor.objects.values_list("id", flat=True)[0]),
                "invoice_number": "CD-10-A",
                "invoice_date": "2025-01-27",
                "amount_cents": 2_500,
                "expense_account_id": str(
                    Account.objects.values_list("id", flat=True).get(
                        association_id=association_id, role="expense_landscaping"
                    )
                ),
                "description": "Work recorded after the close was prepared",
            },
            admin,
        )
        assert desk.states() == [(1, "changed", THREE + FOUR)]
        assert carried_out(association_id) == after_three
        # The pending steps are rejected, and the next run prepares the
        # four still needed, as number 2. Approving them closes the month.
        assert reject_pending(admin, first) == 4
        again = desk.prepare()
        assert (again.state, again.number, again.steps) == ("prepared", 2, 4)
        _, second = desk.preparations()
        assert [step["command"] for step in second.steps] == SEVEN[3:]
        assert desk.states() == [
            (2, "waiting", FOUR),
            (1, "not_used", THREE + ["rejected"] * 4),
        ]
        approve_steps(accountant, second, 4)
        assert desk.states()[0] == (2, "closed", ["approved"] * 4)
        assert carried_out(association_id)["closed"] == [MONTH]

    # (b) A person records the reserve account's interest.
    with rolled_back(desk.company_id):
        executed(
            "record_bank_item", {"bank_line_id": str(_interest_line(desk).id)}, admin
        )
        before = table_counts()
        refused = approve_step(accountant, pending[1].id)
        assert (pending[1].command_name, refused.outcome, refused.error_code) == (
            "record_bank_item",
            "rejected_invalid",
            "already_matched",
        )
        # The refusal left an audit entry and nothing else: the step stays
        # pending and the three before it stay carried out.
        assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
        assert desk.states() == [(1, "changed", THREE + FOUR)]
        assert carried_out(association_id) == {
            **after_three,
            "matches": after_three["matches"] + 1,
            "bank_items": 2,
        }
        # Rejected, the next run prepares the three still needed: the
        # interest is recorded. Approving them closes the month, and both
        # oracles hold.
        assert reject_pending(admin, first) == 4
        again = desk.prepare()
        assert (again.state, again.number, again.steps) == ("prepared", 2, 3)
        _, second = desk.preparations()
        assert [step["command"] for step in second.steps] == [
            "match_bank_statement",
            "reconcile_bank_account",
            "close_period",
        ]
        approve_steps(accountant, second, 3)
        assert desk.states()[0] == (2, "closed", ["approved"] * 3)
        assert desk.period().status == "closed"
        _verified(desk)

    # (c) The month is reconciled and closed by the management commands.
    with rolled_back(desk.company_id):
        ok(reconcile_month(desk.folder, ASSOCIATION))
        ok(close_month(desk.folder, ASSOCIATION))
        set_company(desk.company_id)
        item = approve_step(accountant, pending[1].id)
        assert (item.outcome, item.error_code) == (
            "rejected_invalid",
            "already_matched",
        )
        the_close = approve_step(accountant, pending[3].id)
        assert (pending[3].command_name, the_close.outcome, the_close.error_code) == (
            "close_period",
            "rejected_invalid",
            "period_closed",
        )
        assert desk.states() == [(1, "changed", THREE + FOUR)]
        assert carried_out(association_id)["closed"] == [MONTH]
        # The next run prepares nothing for that month: the association's
        # month is now February, which waits for its statements.
        before = table_counts()
        nothing = desk.prepare()
        assert (nothing.state, nothing.month, nothing.why) == (
            "passed",
            "2025-02",
            "a bank statement of the month is not in",
        )
        assert table_counts() == before
        assert len(desk.preparations()) == 1
        _verified(desk)

    # Undone three times, the month is as the three approvals left it.
    assert desk.states() == [(1, "waiting", THREE + FOUR)]
    assert carried_out(association_id) == after_three

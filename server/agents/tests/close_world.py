"""Test support for the close desk on the world of seed 1 at the small
scale: `assoc-003` replayed through January 2025 with its budget adopted
and its two statements taken in, an accountant, and the books of an
association as two ways of closing a month must leave them alike.

Not a test module. The small world has an admin and a manager and no
accountant, so one is added with `add_staff`.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from django.db import transaction

from actions.actor import Actor
from agents.close import Prepared, prepare_month
from agents.models import ClosePreparation
from agents.tests.close_support import preparations
from conftest import ApiClient, add_staff, staff_actor
from ledger.models import (
    BankLine,
    BankMatch,
    BankReconciliation,
    BankStatement,
    JournalEntry,
    JournalLine,
    Period,
    PeriodBalance,
)
from tenancy.context import set_company
from world.tests.conftest import Written
from world.tests.loading import Ran, read_id_map, run
from world.tests.replaying import (
    SET_UP_COMMANDS,
    loaded_dir,
    money_events,
    read_events,
    replay,
)

# The association the close desk's month belongs to, in `make check` and in
# the demo, and the month. Written out here, not taken from the code.
ASSOCIATION = "assoc-003"
MONTH = "2025-01"
MONTH_END = "2025-01-31"


def ok(ran: Ran) -> str:
    assert ran.exit_code == 0, ran.output
    return ran.output


def month_command(command: str, folder: Path, month: str = MONTH) -> Ran:
    """A command that is given the association and one month, as
    `manage.py` runs it."""
    return run(command, folder, "--association", ASSOCIATION, "--period", month)


@dataclass(frozen=True)
class SmallDesk:
    """The small world loaded into a company of its own, with `assoc-003`
    replayed through January 2025, its budget for 2025 adopted and its two
    January statements taken in: nothing is matched, recorded or
    reconciled. The company is left set."""

    folder: Path
    company_id: UUID
    association_id: UUID
    accountant_id: UUID
    accountant_email: str
    accountant: Actor
    admin: Actor

    def prepare(self) -> Prepared:
        """Run the runner for the association, as of the database's date."""
        prepared = prepare_month(self.company_id, self.association_id)
        set_company(self.company_id)
        return prepared

    def desk(self) -> dict[str, Any]:
        """The close desk's endpoint, as the accountant reads it. The
        company is set again afterwards."""
        client = ApiClient()
        assert client.login(self.accountant_email).status_code == 200
        response = client.get(f"/api/associations/{self.association_id}/close-desk")
        assert response.status_code == 200, response.content
        body: dict[str, Any] = response.json()
        set_company(self.company_id)
        return body

    def states(self) -> list[tuple[int, str, list[str]]]:
        """Each preparation as the endpoint gives it, the newest first: its
        number, its state and the status of each of its steps."""
        return [
            (one["number"], one["state"], [step["status"] for step in one["steps"]])
            for one in self.desk()["preparations"]
        ]

    def preparations(self) -> list[ClosePreparation]:
        return preparations(self.association_id)

    def period(self, month: str = MONTH) -> Period:
        return Period.objects.get(
            association_id=self.association_id, first_day=f"{month}-01"
        )


def small_desk(folder: Path, small_world: Written) -> SmallDesk:
    """Load the small world into `folder`, replay `assoc-003` through
    January, adopt its budget and take in its two statements.
    HA_STAFF_PASSWORD must be set."""
    loaded_dir(folder, small_world)
    ok(replay(folder, ASSOCIATION, through=MONTH_END))
    ok(
        run(
            "adopt_world_budget", folder, "--association", ASSOCIATION, "--year", "2025"
        )
    )
    ok(month_command("import_statements", folder))
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    accountant_id, accountant_email = add_staff(company_id, "accountant")
    set_company(company_id)
    admin_key = next(
        member["key"]
        for member in small_world.world["staff"]
        if member["role"] == "admin"
    )
    return SmallDesk(
        folder=folder,
        company_id=company_id,
        association_id=UUID(ids["associations"][ASSOCIATION]),
        accountant_id=accountant_id,
        accountant_email=accountant_email,
        accountant=staff_actor(accountant_id),
        admin=staff_actor(UUID(ids["staff"][admin_key])),
    )


class _RolledBack(Exception):
    """Raised to roll a savepoint back."""


@contextmanager
def rolled_back(company_id: UUID) -> Iterator[None]:
    """Everything done inside is undone at the end, so that one loaded
    world serves several ways on from one state. The company is set again
    afterwards."""
    try:
        with transaction.atomic():
            yield
            raise _RolledBack
    except _RolledBack:
        pass
    set_company(company_id)


def books_of_the_month(association_id: UUID) -> dict[str, Any]:
    """The books and the bank's side of an association as a close leaves
    them, with nothing of who did it, when, or under which id: every
    entry with its lines, every statement with what each line is matched
    to and the figures of each reconciliation, the months' statuses and
    the balances stored for each closed month. Two ways of closing one
    month must leave this the same."""
    lines: dict[UUID, list[tuple[str, int]]] = {}
    for entry_id, role, cents in JournalLine.objects.filter(
        association_id=association_id
    ).values_list("entry_id", "account__role", "amount_cents"):
        lines.setdefault(entry_id, []).append((role, cents))
    entries = {
        entry.id: (
            entry.entry_date.isoformat(),
            entry.kind,
            entry.memo,
            entry.command_name,
            tuple(sorted(lines[entry.id])),
        )
        for entry in JournalEntry.objects.filter(association_id=association_id)
    }
    entry_of_line = dict(
        JournalLine.objects.filter(association_id=association_id).values_list(
            "id", "entry_id"
        )
    )
    matched: dict[UUID, list[Any]] = {}
    for bank_line_id, journal_line_id in BankMatch.objects.filter(
        association_id=association_id
    ).values_list("bank_line_id", "journal_line_id"):
        matched.setdefault(bank_line_id, []).append(
            entries[entry_of_line[journal_line_id]]
        )
    statements = []
    for statement in BankStatement.objects.filter(
        association_id=association_id
    ).select_related("bank_account__cash_account", "period"):
        statements.append(
            (
                statement.bank_account.cash_account.role,
                statement.period.first_day.isoformat(),
                statement.opening_balance_cents,
                statement.closing_balance_cents,
                [
                    (
                        line.line_no,
                        line.kind,
                        line.amount_cents,
                        sorted(matched.get(line.id, [])),
                    )
                    for line in BankLine.objects.filter(
                        statement_id=statement.id
                    ).order_by("line_no")
                ],
                # The latest reconciliation is the one that counts.
                BankReconciliation.objects.filter(statement_id=statement.id)
                .order_by("-id")
                .values_list(
                    "statement_closing_cents",
                    "ledger_balance_cents",
                    "deposits_in_transit_cents",
                    "outstanding_payments_cents",
                )
                .first(),
            )
        )
    return {
        "entries": sorted(entries.values()),
        "statements": sorted(statements, key=lambda one: (one[0], one[1])),
        "months": list(
            Period.objects.filter(association_id=association_id)
            .order_by("first_day")
            .values_list("first_day", "status")
        ),
        "balances": sorted(
            PeriodBalance.objects.filter(association_id=association_id).values_list(
                "period__first_day",
                "account__role",
                "opening_cents",
                "debit_cents",
                "credit_cents",
                "closing_cents",
            )
        ),
    }


# --- The demo's four steps of the close desk -----------------------------------

# The commands of the seven proposals the demo's last step leaves waiting,
# sorted, as a test that lists every proposal that waits reads them.
CLOSE_STEPS_SORTED = [
    "close_period",
    "match_bank_statement",
    "match_bank_statement",
    "reconcile_bank_account",
    "reconcile_bank_account",
    "record_bank_item",
    "record_bank_item",
]


def close_desk_commands(folder: Path) -> int:
    """How many commands the demo's four steps of the close desk execute on
    a database that does not hold them, counted from the folder's events
    alone: the ledger of `assoc-003` and its two bank accounts, one command
    for each of its money events of January 2025, the budget, the two
    statements taken in, the agent created, the seven steps proposed and
    the preparation logged."""
    return (
        SET_UP_COMMANDS
        + len(money_events(read_events(folder), ASSOCIATION, MONTH_END))
        + 1
        + 2
        + 1
        + len(CLOSE_STEPS_SORTED)
        + 1
    )

"""Nothing of these records blocks or waits (R1-5): a month closes with no
review, what stops a close is the same whether a reconciliation is
reviewed or not, no command of the ledger and no module of the close
reads a record, and a review is no kind of work.
"""

import ast
from pathlib import Path
from uuid import UUID

import pytest

import agents
import ledger.commands
import work.items
from actions.tests.world import World
from conftest import run_command
from ledger.commands.close_period import close_conditions
from ledger.models import BankReconciliation, Period
from ledger.tests.actors import system_actor
from ledger.tests.banking import import_statement, open_account, reconcile
from ledger.tests.books import Books, new_books
from ledger.tests.closing import close_payload
from signoffs.models import ReconciliationReview
from signoffs.tests.support import SIGNOFF_TABLES, review

# The four models of the records, by the names a module would import.
SIGNOFF_MODELS = (
    "ReconciliationReview",
    "PacketDelivery",
    "PacketRatification",
    "AnswerSheetDelivery",
)
# The modules of the close desk and of the close agent, which ask what
# stops a close.
CLOSE_MODULES = ("close.py", "close_api.py", "close_sheet.py")
OPENING = 80_000


def _reconciled_january(world: World) -> tuple[Books, UUID]:
    """New books whose one bank account, behind operating cash, has
    January's statement, of no line, reconciled by the system actor: the
    books and the reconciliation's id. January is open, and is the
    ledger's first month."""
    books = new_books(world.admin, operating=OPENING)
    account = open_account(world.admin, books, "operating_cash", OPENING)
    statement = import_statement(world.admin, account, "2025-01", OPENING, [])
    result = reconcile(system_actor(world.company.id), statement)
    return books, UUID(result["reconciliation_id"])


@pytest.mark.django_db
def test_a_month_closes_with_no_review(world: World) -> None:
    """protects=R1-5: a review is no condition of a close: what stops a
    close is the same for a month whose reconciliation is reviewed and for
    one whose is not, and a month closes with none;
    fails_when=`close_conditions` yields another condition, or another
    answer, once the month's reconciliation is reviewed, as it does when a
    review is asked for; or `close_period` does not close a month whose
    reconciliation nobody reviewed, or one whose was reviewed;
    no_claim=two sets of books built by commands, each with one bank
    account and January 2025 reconciled by the system; the other
    conditions of a close are held by the ledger's own tests.
    """
    reviewed_books, reviewed = _reconciled_january(world)
    plain_books, plain = _reconciled_january(world)

    def conditions(books: Books) -> list[tuple[str, bool, str | None, bool]]:
        """What the close of the books' January checks, without the ids
        that differ between two sets of books."""
        period = Period.objects.get(pk=books.periods["2025-01"].id)
        return [
            (
                condition.code,
                condition.holds,
                condition.detail,
                condition.bank_account_id is not None,
            )
            for condition in close_conditions(period)
        ]

    period = Period.objects.get(pk=reviewed_books.periods["2025-01"].id)
    before = list(close_conditions(period))
    assert [condition.code for condition in before] == [
        "earlier_period_open",
        "prior_year_open",
        "not_tied",
        "not_reconciled",
    ]
    assert all(condition.holds for condition in before)

    # One of the two months is reviewed, by the accountant.
    review(world.actors["accountant"], reviewed)
    assert ReconciliationReview.objects.filter(reconciliation_id=reviewed).exists()
    assert not ReconciliationReview.objects.filter(reconciliation_id=plain).exists()

    # The same conditions, with the same answers, for the month after its
    # review as before it, and for the month with no review.
    assert list(close_conditions(period)) == before
    assert conditions(reviewed_books) == conditions(plain_books)

    # Both months close: the one with no review first.
    for books, reconciliation_id in ((plain_books, plain), (reviewed_books, reviewed)):
        outcome = run_command(
            "close_period", close_payload(books.association_id, "2025-01"), world.admin
        )
        assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
        assert (
            Period.objects.values_list("status", flat=True).get(
                pk=books.periods["2025-01"].id
            )
            == "closed"
        )
        # The close wrote no review and took none away.
        assert ReconciliationReview.objects.filter(
            reconciliation_id=reconciliation_id
        ).count() == (1 if reconciliation_id == reviewed else 0)
    assert BankReconciliation.objects.filter(pk__in=(reviewed, plain)).count() == 2


def _imports(source: str) -> list[str]:
    """Every module a source imports, by its full name."""
    modules: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            modules.append(node.module or "")
    return modules


def test_no_command_of_the_ledger_and_no_module_of_the_close_reads_a_record() -> None:
    """protects=R1-5: no command of the ledger and nothing of the close
    reads a record of who checked or what was sent, so that none can come
    to refuse, hold or wait for one;
    fails_when=a module under server/ledger/commands/, or one of
    server/agents/close.py, close_api.py and close_sheet.py, imports
    `signoffs`, or names one of the four tables or one of the four models;
    no_claim=the modules are read on their syntax trees and as text; a
    record read through another module would not be seen.
    """
    commands = sorted(Path(ledger.commands.__file__).parent.glob("*.py"))
    assert len(commands) > 15
    assert "close_period.py" in {path.name for path in commands}
    close = [Path(agents.__file__).parent / name for name in CLOSE_MODULES]
    assert all(path.is_file() for path in close)
    for path in (*commands, *close):
        source = path.read_text(encoding="utf-8")
        for module in _imports(source):
            assert module.split(".")[0] != "signoffs", (path.name, module)
        assert "signoffs" not in source, path.name
        for table in SIGNOFF_TABLES:
            assert table not in source, (path.name, table)
        for model in SIGNOFF_MODELS:
            assert model not in source, (path.name, model)


def test_a_review_is_no_kind_of_work() -> None:
    """protects=R1-5: "Not reviewed" is plain words and no kind of work:
    the kinds of work are the seven they were, the inspections' two, the
    owners' emails' one, the owners' questions' one, the vendors' invoices'
    one, the architectural requests' one and the bills to check's one;
    fails_when=`KINDS` of server/work/items.py gains, loses or reorders a
    kind, or that module imports `signoffs` or names one of the four
    tables or models, as it would to count what is not reviewed, not given
    or not sent;
    no_claim=the module is read on its syntax tree and as text; the
    board's and the queue's own tests hold what each kind counts.
    """
    assert work.items.KINDS == (
        "proposal",
        "invoice_email",
        "bill_to_approve",
        "bill_to_pay",
        "bank_to_reconcile",
        "month_to_close",
        "packet_to_make",
        "violation_to_notice",
        "photograph_to_look_at",
        "owner_email",
        "owner_question",
        "vendor_submission",
        "architectural_request",
        "bill_to_check",
    )
    source = Path(work.items.__file__).read_text(encoding="utf-8")
    for module in _imports(source):
        assert module.split(".")[0] != "signoffs", module
    for name in (*SIGNOFF_TABLES, *SIGNOFF_MODELS, "signoffs"):
        assert name not in source, name

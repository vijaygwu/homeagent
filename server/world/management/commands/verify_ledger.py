"""manage.py verify_ledger: check one closed month of one association
against what the event file says its books should show."""

import calendar
import re
from argparse import ArgumentParser
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models import Sum

from ledger.balances import account_balances, fund_totals
from ledger.bank import figures as bank_figures
from ledger.checks import (
    bank_problems,
    document_link_problems,
    interfund_problems,
    owner_ledger_problems,
    vendor_ledger_problems,
)
from ledger.models import (
    Account,
    BankAccount,
    BankReconciliation,
    BankStatement,
    Fund,
    JournalLine,
    OwnerCharge,
    OwnerPayment,
    Period,
    PeriodBalance,
    VendorBill,
    VendorBillApproval,
    VendorPayment,
)
from tenancy.context import set_company
from world.generator import EVENTS_FILE
from world.loader import ID_MAP_FILE, Json
from world.management.commands.verify_world import Check
from world.oracle import Expected, expected, read_events
from world.replay import (
    REPLAY_REPORT_FILE,
    SET_UP_COMMANDS,
    ReplayError,
    Target,
    read_replay_report,
    read_target,
)

# A period as the command line gives it: YYYY-MM, a year from 2000 to 2099.
_MONTH = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")

CHECKS = (
    owner_ledger_problems,
    vendor_ledger_problems,
    interfund_problems,
    document_link_problems,
    bank_problems,
)
PAYABLE_ROLES = ("operating_payable", "reserve_payable")
# The role of the cash account a payment's event names as `account`, which
# is also the cash account behind the bank account of that name.
CASH_ROLE_OF = {"operating": "operating_cash", "reserve": "reserve_cash"}


def month_span(period: str) -> tuple[date, date]:
    """The first and last day of a month written YYYY-MM."""
    year, month = int(period[:4]), int(period[5:])
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _equal(name: str, wanted: object, found: object) -> Check:
    """`found` is `wanted`, and of the same type: True is not 1."""
    holds = type(found) is type(wanted) and found == wanted
    return Check(name, holds, str(wanted), str(found))


def _same_list(name: str, wanted: Sequence[Any], found: Sequence[Any]) -> Check:
    """Two sorted lists are equal, row for row. A failure shows the first
    row that differs and not the whole lists."""
    if list(wanted) == list(found):
        return Check(name, True, f"{len(wanted)} rows", f"{len(found)} rows")
    at = next(
        (
            index
            for index, (one, other) in enumerate(zip(wanted, found, strict=False))
            if one != other
        ),
        min(len(wanted), len(found)),
    )
    return Check(
        name,
        False,
        f"{len(wanted)} rows, row {at + 1} being "
        f"{wanted[at] if at < len(wanted) else 'absent'}",
        f"{len(found)} rows, row {at + 1} being "
        f"{found[at] if at < len(found) else 'absent'}",
    )


def _actor(actor_type: str, actor_id: object) -> str:
    """Who approved or paid, as one text: `staff:<id>`. The system actor has
    no id and reads `system:None`, which no staff member's text equals."""
    return f"{actor_type}:{actor_id}"


def _same_amounts(
    name: str, wanted: Mapping[str, int], found: Mapping[str, int]
) -> Check:
    """Two sets of amounts by id are equal, an id missing from one counting
    as zero there. A failure shows the first id that differs."""
    different = sorted(
        key for key in {*wanted, *found} if wanted.get(key, 0) != found.get(key, 0)
    )
    if not different:
        return Check(name, True, f"{len(wanted)} amounts", f"{len(wanted)} agree")
    first = different[0]
    return Check(
        name,
        False,
        f"{first}: {wanted.get(first, 0)}",
        f"{first}: {found.get(first, 0)}, and {len(different) - 1} more differ",
    )


def ledger_checks(target: Target, period: str, want: Expected) -> list[Check]:
    """Every check of the books of the association for the month, for the
    company that is set."""
    association_id = UUID(target.association_id)
    first_day, last_day = month_span(period)
    ids = target.id_map
    accounts = list(
        Account.objects.filter(association_id=association_id).order_by("code")
    )
    role_of = {account.id: account.role for account in accounts}
    checks: list[Check] = []

    # The period is closed.
    stored_period = Period.objects.filter(
        association_id=association_id, first_day=first_day
    ).first()
    status = "no such period" if stored_period is None else stored_period.status
    checks.append(_equal(f"period {period}", "closed", status))

    # Each of the 26 accounts, as of the month's last day, against the oracle.
    balances = account_balances(association_id, last_day)
    checks.append(
        _same_list(
            "account roles",
            sorted(want.balances),
            sorted(account.role for account in accounts),
        )
    )
    for account in accounts:
        checks.append(
            _equal(
                f"{account.code} {account.role}",
                want.balances.get(account.role, "no such role"),
                balances[account.id],
            )
        )

    # Every fund sums to zero, and the ledger's own five checks pass, the
    # bank check among them.
    totals = fund_totals(association_id, last_day)
    for fund in Fund.objects.filter(association_id=association_id).order_by("code"):
        checks.append(_equal(f"{fund.code} fund total", 0, totals[fund.id]))
    for check in CHECKS:
        problems = check(association_id, last_day)
        found = (
            f"{len(problems)} problems, the first: {problems[0]}"
            if problems
            else "no problem"
        )
        checks.append(Check(check.__name__, not problems, "no problem", found))

    # The stored balances of the month are what the lines give, computed
    # here line by line and not by the code that stored them.
    from_lines: dict[str, list[int]] = {account.role: [0, 0, 0] for account in accounts}
    for account_id, entry_date, cents in JournalLine.objects.filter(
        association_id=association_id, entry__entry_date__lte=last_day
    ).values_list("account_id", "entry__entry_date", "amount_cents"):
        figures = from_lines[role_of[account_id]]
        if entry_date < first_day:
            figures[0] += cents
        elif cents > 0:
            figures[1] += cents
        else:
            figures[2] -= cents
    stored = sorted(
        PeriodBalance.objects.filter(
            association_id=association_id, period__first_day=first_day
        ).values_list(
            "account__role",
            "opening_cents",
            "debit_cents",
            "credit_cents",
            "closing_cents",
        )
    )
    checks.append(_equal(f"stored balances of {period}", 26, len(stored)))
    checks.append(
        _same_list(
            f"stored balances of {period} against the lines",
            sorted(
                (role, opening, debits, credits, opening + debits - credits)
                for role, (opening, debits, credits) in from_lines.items()
            ),
            stored,
        )
    )

    # The documents dated by the month's last day are the events', row for
    # row, so a transaction recorded against the wrong unit or vendor fails
    # even when every total agrees.
    checks.append(
        _same_list(
            "charges",
            sorted(
                (ids["units"][unit], label, due, cents, reserve)
                for unit, label, due, cents, reserve in want.charges
            ),
            sorted(
                (str(unit_id), label, due.isoformat(), cents, reserve)
                for unit_id, label, due, cents, reserve in OwnerCharge.objects.filter(
                    association_id=association_id, due_date__lte=last_day
                ).values_list(
                    "unit_id",
                    "period_label",
                    "due_date",
                    "amount_cents",
                    "reserve_cents",
                )
            ),
        )
    )
    checks.append(
        _same_list(
            "payments",
            sorted(
                (ids["units"][unit], received, cents, method)
                for unit, received, cents, method in want.payments
            ),
            sorted(
                (str(unit_id), received.isoformat(), cents, method)
                for unit_id, received, cents, method in OwnerPayment.objects.filter(
                    association_id=association_id, received_date__lte=last_day
                ).values_list("unit_id", "received_date", "amount_cents", "method")
            ),
        )
    )
    checks.append(
        _same_list(
            "bills",
            sorted(
                (ids["vendors"][vendor], number, dated, cents, f"expense_{trade}")
                for vendor, number, dated, cents, trade in want.bills
            ),
            sorted(
                (str(vendor_id), number, dated.isoformat(), cents, role)
                for vendor_id, number, dated, cents, role in VendorBill.objects.filter(
                    association_id=association_id, invoice_date__lte=last_day
                ).values_list(
                    "vendor_id",
                    "invoice_number",
                    "invoice_date",
                    "amount_cents",
                    "expense_account__role",
                )
            ),
        )
    )
    # An approval counts from the day it was given and a payment from the
    # day it was made, whenever the bill was invoiced, so a month that was
    # verified still verifies after later months are replayed. Each row
    # carries the staff member who acted, and a payment the cash account it
    # came out of. A bill is approved once and paid once, so two rows of a
    # list differ in their first two places and sorting never compares a
    # check number or a reference with a null.
    checks.append(
        _same_list(
            "approvals",
            sorted(
                (
                    ids["vendors"][vendor],
                    number,
                    dated,
                    _actor("staff", ids["staff"][approved_by]),
                )
                for vendor, number, dated, approved_by in want.approvals
            ),
            sorted(
                (str(vendor_id), number, dated.isoformat(), _actor(by_type, by_id))
                for vendor_id, number, dated, by_type, by_id in (
                    VendorBillApproval.objects.filter(
                        association_id=association_id, approved_on__lte=last_day
                    ).values_list(
                        "bill__vendor_id",
                        "bill__invoice_number",
                        "approved_on",
                        "approved_by_type",
                        "approved_by_id",
                    )
                )
            ),
        )
    )
    checks.append(
        _same_list(
            "vendor payments",
            sorted(
                (
                    ids["vendors"][vendor],
                    number,
                    dated,
                    cents,
                    method,
                    check_number,
                    reference,
                    CASH_ROLE_OF[account],
                    _actor("staff", ids["staff"][paid_by]),
                )
                for (
                    vendor,
                    number,
                    dated,
                    cents,
                    method,
                    check_number,
                    reference,
                    account,
                    paid_by,
                ) in want.vendor_payments
            ),
            sorted(
                (
                    str(vendor_id),
                    number,
                    dated.isoformat(),
                    cents,
                    method,
                    check_number,
                    reference,
                    cash_role,
                    _actor(by_type, by_id),
                )
                for (
                    vendor_id,
                    number,
                    dated,
                    cents,
                    method,
                    check_number,
                    reference,
                    cash_role,
                    by_type,
                    by_id,
                ) in VendorPayment.objects.filter(
                    association_id=association_id, paid_date__lte=last_day
                ).values_list(
                    "vendor_id",
                    "bill__invoice_number",
                    "paid_date",
                    "amount_cents",
                    "method",
                    "check_number",
                    "reference",
                    "cash_account__role",
                    "paid_by_type",
                    "paid_by_id",
                )
            ),
        )
    )

    # The transfers from the operating account to the reserve account dated
    # by the month's last day: each on its day, for its amount, made by the
    # staff member its event names. The amount is read from the line that
    # took the cash out of the operating account.
    checks.append(
        _same_list(
            "transfers",
            sorted(
                (dated, cents, _actor("staff", ids["staff"][made_by]))
                for dated, cents, made_by in want.transfers
            ),
            sorted(
                (dated.isoformat(), -cents, _actor(by_type, by_id))
                for dated, cents, by_type, by_id in JournalLine.objects.filter(
                    association_id=association_id,
                    entry__kind="interfund_transfer",
                    entry__entry_date__lte=last_day,
                    account__role="operating_cash",
                ).values_list(
                    "entry__entry_date",
                    "amount_cents",
                    "entry__actor_type",
                    "entry__actor_id",
                )
            ),
        )
    )

    # The bank's side. Each of the two bank accounts has a statement for
    # the month and a reconciliation of it; the statement, the four figures
    # of the latest reconciliation and the payments that have not reached
    # the bank are the oracle's. The bank check above has already found the
    # stored figures to be the figures the books give now.
    for account_name, cash_role in CASH_ROLE_OF.items():
        expected_bank = want.bank[account_name]
        bank_account = BankAccount.objects.filter(
            association_id=association_id, cash_account__role=cash_role
        ).first()
        statement = (
            None
            if bank_account is None
            else BankStatement.objects.filter(
                bank_account_id=bank_account.id, period__first_day=first_day
            ).first()
        )
        checks.append(
            _equal(
                f"{account_name} statement of {period}",
                (
                    expected_bank.opening_balance_cents,
                    expected_bank.closing_balance_cents,
                    expected_bank.line_count,
                ),
                "no statement"
                if statement is None
                else (
                    statement.opening_balance_cents,
                    statement.closing_balance_cents,
                    statement.line_count,
                ),
            )
        )
        latest = (
            None
            if statement is None
            else BankReconciliation.objects.filter(statement_id=statement.id)
            .order_by("-id")
            .first()
        )
        checks.append(
            _equal(
                f"{account_name} reconciliation of {period}",
                (
                    expected_bank.closing_balance_cents,
                    expected_bank.ledger_balance_cents,
                    expected_bank.deposits_in_transit_cents,
                    sum(cents for _, _, cents in expected_bank.outstanding_payments),
                ),
                "no reconciliation"
                if latest is None
                else (
                    latest.statement_closing_cents,
                    latest.ledger_balance_cents,
                    latest.deposits_in_transit_cents,
                    latest.outstanding_payments_cents,
                ),
            )
        )
        # What the books say has not reached the bank by the month's last
        # day, each payment under the name the oracle gives it: a check
        # under its number, a bank transfer under its reference. Anything
        # else outstanding goes under its entry's kind and id, which no row
        # of the oracle's equals.
        outstanding: list[tuple[str, str, int]] = []
        if bank_account is not None:
            books = bank_figures(association_id, bank_account.cash_account_id, last_day)
            paid = {
                entry_id: (method, str(number) if method == "check" else str(reference))
                for entry_id, method, number, reference in VendorPayment.objects.filter(
                    entry_id__in=[item.entry_id for item in books.outstanding]
                ).values_list("entry_id", "method", "check_number", "reference")
            }
            outstanding = sorted(
                (
                    *paid.get(item.entry_id, (item.entry_kind, str(item.entry_id))),
                    item.amount_cents,
                )
                for item in books.outstanding
            )
        checks.append(
            _same_list(
                f"{account_name} outstanding payments",
                expected_bank.outstanding_payments,
                outstanding,
            )
        )

    # Unit by unit and vendor by vendor: the sub-ledger lines against the
    # oracle's figures.
    by_party: defaultdict[str, dict[str, int]] = defaultdict(dict)
    for role, unit_id, vendor_id, total in (
        JournalLine.objects.filter(
            association_id=association_id,
            entry__entry_date__lte=last_day,
            account__role__in=(
                "assessments_receivable",
                "prepaid_assessments",
                *PAYABLE_ROLES,
            ),
        )
        .values_list("account__role", "unit_id", "vendor_id")
        .annotate(total=Sum("amount_cents"))
    ):
        # The two payable accounts are taken together, vendor by vendor.
        group = "payable" if role in PAYABLE_ROLES else role
        party = str(unit_id or vendor_id)
        by_party[group][party] = by_party[group].get(party, 0) + int(total)
    owed = {ids["units"][unit]: b for unit, b in want.unit_balances.items()}
    checks.append(
        _same_amounts(
            "receivable by unit",
            {unit_id: max(b, 0) for unit_id, b in owed.items()},
            by_party["assessments_receivable"],
        )
    )
    checks.append(
        _same_amounts(
            "prepaid by unit",
            {unit_id: -max(-b, 0) for unit_id, b in owed.items()},
            by_party["prepaid_assessments"],
        )
    )
    checks.append(
        _same_amounts(
            "payable by vendor",
            {
                ids["vendors"][vendor]: -cents
                for vendor, cents in want.vendor_payables.items()
            },
            by_party["payable"],
        )
    )
    return checks


def command_count(want: Expected) -> int:
    """How many commands a replay issues for what the oracle counts: the
    three of the set-up, and one per charge, owner payment, bill, approval,
    vendor payment and transfer."""
    return (
        SET_UP_COMMANDS
        + len(want.charges)
        + len(want.payments)
        + len(want.bills)
        + len(want.approvals)
        + len(want.vendor_payments)
        + len(want.transfers)
    )


def _runs(report: list[Json], target: Target) -> list[Json]:
    """The runs of replay-report.json for this association, oldest first."""
    return [
        entry for entry in report if entry.get("association") == target.association_key
    ]


def _reaches(run: Json, last_day: date) -> bool:
    """Whether a run replayed through the month's last day or a later one.
    Days are written YYYY-MM-DD, so they compare as text."""
    through = run.get("through")
    return isinstance(through, str) and through >= last_day.isoformat()


def first_run_through(runs: list[Json], last_day: date) -> int | None:
    """The place among the association's runs of the first one that
    replayed through the month's last day or later, or None."""
    return next(
        (index for index, run in enumerate(runs) if _reaches(run, last_day)), None
    )


def first_replay_checks(
    runs: list[Json], at: int | None, commands: int, max_seconds: float
) -> list[Check]:
    """The first replay through the month, the run at `at`, took less than
    `max_seconds`, issued `commands` commands, and replayed exactly as many
    as the run before it issued, or none if it is the first: a month is
    replayed on top of the months before it, and nothing of its own had
    been recorded. A crashed attempt writes no report, so a replay that
    needed a rerun replayed more than that and fails here."""
    if at is None:
        return [Check(f"a run in {REPLAY_REPORT_FILE}", False, "present", "missing")]
    first = runs[at]
    before = runs[at - 1].get("commands_issued") if at > 0 else 0
    elapsed = first.get("elapsed_seconds")
    in_time = (
        isinstance(elapsed, int | float)
        and not isinstance(elapsed, bool)
        and elapsed < max_seconds
    )
    return [
        _equal(
            "first replay commands_replayed", before, first.get("commands_replayed")
        ),
        _equal("first replay commands_issued", commands, first.get("commands_issued")),
        Check(
            "first replay elapsed_seconds",
            in_time,
            f"below {max_seconds:g}",
            str(elapsed),
        ),
    ]


def later_replay_checks(runs: list[Json], last_day: date) -> list[Check]:
    """The latest replay of the association went through the month's last
    day or later, executed nothing and replayed everything it issued."""
    if not runs:
        return [Check(f"a run in {REPLAY_REPORT_FILE}", False, "present", "missing")]
    latest = runs[-1]
    return [
        Check(
            "latest replay through",
            _reaches(latest, last_day),
            f"{last_day.isoformat()} or later",
            str(latest.get("through")),
        ),
        _equal("latest replay commands_executed", 0, latest.get("commands_executed")),
        _equal(
            "latest replay commands_replayed",
            latest.get("commands_issued"),
            latest.get("commands_replayed"),
        ),
    ]


class Command(BaseCommand):
    help = (
        "Check one month of one association of the world in a folder: the "
        "month is closed, every account, unit, vendor, document and "
        "transfer agrees with what events.jsonl alone gives, both bank "
        "accounts have a statement and a reconciliation of the month whose "
        "figures are the file's, the ledger's own checks pass and the "
        "stored balances are those of the lines. --max-seconds also checks "
        "that the first replay through the month ran in time and replayed "
        "only what the run before it had issued; --expect-replay that the "
        "latest one only replayed. Prints every check and exits 1 if one "
        "fails."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--period", required=True)
        parser.add_argument("--max-seconds", type=float, default=None)
        parser.add_argument("--expect-replay", action="store_true")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        period: str = options["period"]
        if not _MONTH.fullmatch(period):
            raise CommandError(f"{period!r} is not a month written YYYY-MM")
        events_path = folder / EVENTS_FILE
        try:
            target = read_target(folder, options["association"])
            report = read_replay_report(folder)
        except ReplayError as exc:
            raise CommandError(exc.reason) from exc
        if not events_path.exists():
            raise CommandError(f"{events_path} does not exist; run generate_world")

        _, last_day = month_span(period)
        try:
            want = expected(
                target.world, read_events(events_path), target.association_key, last_day
            )
        except ValueError as exc:
            raise CommandError(f"{events_path} does not parse: {exc}") from exc
        try:
            with transaction.atomic():
                set_company(target.company_id)
                checks = ledger_checks(target, period, want)
        except KeyError as exc:
            # A unit, a vendor or a staff member of the events that the
            # loader never made.
            raise CommandError(
                f"{exc.args[0]} is not in {folder / ID_MAP_FILE}; run load_world"
            ) from exc
        runs = _runs(report, target)
        if options["max_seconds"] is not None:
            # The first run through this month may have gone further than
            # the month's last day: what it should have issued is what the
            # oracle counts through the day it did go through.
            at = first_run_through(runs, last_day)
            commands = command_count(want)
            if at is not None and runs[at]["through"] != last_day.isoformat():
                try:
                    through = date.fromisoformat(runs[at]["through"])
                except ValueError as exc:
                    raise CommandError(
                        f"{folder / REPLAY_REPORT_FILE} does not parse: {exc}"
                    ) from exc
                commands = command_count(
                    expected(
                        target.world,
                        read_events(events_path),
                        target.association_key,
                        through,
                    )
                )
            checks += first_replay_checks(runs, at, commands, options["max_seconds"])
        if options["expect_replay"]:
            checks += later_replay_checks(runs, last_day)

        for check in checks:
            self.stdout.write(check.line())
        failed = sum(1 for check in checks if not check.holds)
        name = f"{target.association_key} {period}"
        if failed:
            raise CommandError(f"{name}: {failed} of {len(checks)} checks failed")
        self.stdout.write(f"{name}: all {len(checks)} checks hold")

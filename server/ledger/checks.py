"""Checks that the owner and vendor documents agree with the journal, and
the bank's statements, matches and reconciliations with the books; and,
apart from those, a check of an association's budgets and a check of the
fiscal years it has closed.

Each of the first five functions takes one association and a date, and
returns a list of problems as plain strings, empty when all is well. The
close of a month runs all five. The sixth, `budget_problems`, and the
seventh, `year_end_problems`, take an association and no date, and the
close does not run them: see the last two paragraphs.

What a check reads is fixed by the date, the same way for all four. An entry
is in scope if it is dated on or before `as_of`, and a line if its entry is;
a charge by its due date, a payment by its received date, a bill by its
invoice date, an application by its effective date, the approval of a bill
by its `approved_on` and the payment of a bill by its paid date. Nothing
dated later is added into a balance or a total, so damage dated in a later
month does not stop an earlier month from closing. Only to check a link does
a check follow a reference out of the scope: a document in scope is compared
with the entry it points at whatever that entry's date, an application in
scope with its charge, its payment and its entry whatever their dates, and
the approval and the payment of a bill with that bill, and the payment with
the bill's approval, whatever their dates.

Nothing here shares code with the commands that post: the lines an entry
should have are written out again below, from the documents alone. The bank
check is the one exception, and only for two things: whether a match is
sound and the figures of ledger rule 9 come from `ledger/bank.py`, which the
commands that match and reconcile and the reconciliation endpoint read as
well, so that a statement is reconciled, checked and shown by one rule. What
a statement must add up to is written out again here.

The bank check examines what exists: a statement dated by `as_of`, the
matches of its lines, and its reconciliation if it has one. A month with no
statement, or a statement with no reconciliation, is not its business: that
is the close's own rule.

`budget_problems` stands apart from the five. A budget is a plan kept
beside the books, not part of them: the check takes no date, and the close
does not run it. `verify_statements` and the tests do.

`year_end_problems` stands apart as well. It examines the fiscal years an
association has closed, each with the `year_end` entry that closed it,
whatever their dates: a year end is not a month's business, and the close
of a month does not run it. `verify_year_end` and the tests do. What a
closing entry must do is written out again there, from the rows and the
lines alone, and not taken from the command that posts one.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date
from uuid import UUID

from django.db.models import Sum

from ledger import bank
from ledger.balances import account_balances
from ledger.models import (
    BUDGET_MONTHS,
    Account,
    BankAccount,
    BankLine,
    BankMatch,
    BankReconciliation,
    BankStatement,
    Budget,
    BudgetLine,
    FiscalYearClose,
    JournalEntry,
    JournalLine,
    OwnerApplication,
    OwnerCharge,
    OwnerPayment,
    VendorBill,
    VendorBillApproval,
    VendorPayment,
)
from tenancy.models import Association

# The kinds of entry that only a document command posts.
DOCUMENT_KINDS = (
    "assessment",
    "owner_payment",
    "prepaid_application",
    "vendor_invoice",
    "vendor_payment",
)
# The kinds of entry that only a bank command posts: a transfer between the
# funds, and a fee or interest the bank's statement showed.
BANK_KINDS = ("interfund_transfer", "bank_item")
PAYABLE_ROLES = ("operating_payable", "reserve_payable")
CASH_ROLES = ("operating_cash", "reserve_cash")
# The types of account a budget may name, written out again here and not
# taken from the command that adopts one.
BUDGETABLE_TYPES = ("revenue", "expense")
# The types of account a year end brings to zero, and the types a line of a
# `year_end` entry may be on: those, and the fund balance accounts that
# take the difference. Written out again here, as the line above is.
YEAR_END_RESULT_TYPES = ("revenue", "expense")
YEAR_END_LINE_TYPES = ("revenue", "expense", "equity")

# What is wrong with a match, in words.
_MATCH_FLAWS = {
    bank.WRONG_ACCOUNT: "is matched to a journal line that is not on its cash account",
    bank.WRONG_SIDE: "is matched to a journal line of the other side",
    bank.DATED_AFTER_BANK: "is matched to a journal line dated after it",
    bank.DOES_NOT_ADD_UP: "is matched to journal lines that do not sum to its amount",
}

# One line as the checks compare it: (account, unit, vendor, signed cents).
LineKey = tuple[UUID, UUID | None, UUID | None, int]


def _accounts(association_id: UUID) -> dict[str, Account]:
    """The association's accounts by role; empty if it has no ledger, and
    then it has no document and no line to check either."""
    return {
        account.role: account
        for account in Account.objects.filter(association_id=association_id)
    }


def _line_sums(
    association_id: UUID, as_of: date, account_ids: Iterable[UUID], party: str
) -> dict[tuple[UUID, UUID], int]:
    """The signed sum of the lines in scope on the given accounts, by
    (account, unit) or (account, vendor)."""
    sums = (
        JournalLine.objects.filter(
            association_id=association_id,
            entry__entry_date__lte=as_of,
            account_id__in=list(account_ids),
        )
        .values_list("account_id", party)
        .annotate(total=Sum("amount_cents"))
    )
    return {(account_id, party_id): int(total) for account_id, party_id, total in sums}


def owner_ledger_problems(association_id: UUID, as_of: date) -> list[str]:
    """For every unit: its receivable lines sum to what it owes, its prepaid
    lines to what it has in credit, neither is negative, and no charge or
    payment is applied beyond its amount."""
    accounts = _accounts(association_id)
    if not accounts:
        return []
    receivable = accounts["assessments_receivable"].id
    prepaid = accounts["prepaid_assessments"].id
    problems: list[str] = []

    charged: defaultdict[UUID, int] = defaultdict(int)
    paid: defaultdict[UUID, int] = defaultdict(int)
    applied: defaultdict[UUID, int] = defaultdict(int)
    applied_to_charge: defaultdict[UUID, int] = defaultdict(int)
    applied_from_payment: defaultdict[UUID, int] = defaultdict(int)
    for unit_id, charge_id, payment_id, amount_cents in OwnerApplication.objects.filter(
        association_id=association_id, effective_date__lte=as_of
    ).values_list("unit_id", "charge_id", "payment_id", "amount_cents"):
        applied[unit_id] += amount_cents
        applied_to_charge[charge_id] += amount_cents
        applied_from_payment[payment_id] += amount_cents
    for charge_id, unit_id, amount_cents in (
        OwnerCharge.objects.filter(association_id=association_id, due_date__lte=as_of)
        .order_by("id")
        .values_list("id", "unit_id", "amount_cents")
    ):
        charged[unit_id] += amount_cents
        if applied_to_charge[charge_id] > amount_cents:
            problems.append(
                f"charge {charge_id} of {amount_cents} cents has applications "
                f"of {applied_to_charge[charge_id]} cents by {as_of}"
            )
    for payment_id, unit_id, amount_cents in (
        OwnerPayment.objects.filter(
            association_id=association_id, received_date__lte=as_of
        )
        .order_by("id")
        .values_list("id", "unit_id", "amount_cents")
    ):
        paid[unit_id] += amount_cents
        if applied_from_payment[payment_id] > amount_cents:
            problems.append(
                f"payment {payment_id} of {amount_cents} cents has applications "
                f"of {applied_from_payment[payment_id]} cents by {as_of}"
            )

    lines = _line_sums(association_id, as_of, (receivable, prepaid), "unit_id")
    units = set(charged) | set(paid) | set(applied) | {unit_id for _, unit_id in lines}
    for unit_id in sorted(units):
        # R: what the unit owes. P: what it has paid and not yet used.
        owed = charged[unit_id] - applied[unit_id]
        credit = paid[unit_id] - applied[unit_id]
        if owed < 0:
            problems.append(
                f"unit {unit_id}: applications exceed the charges due by {as_of} "
                f"by {-owed} cents"
            )
        if credit < 0:
            problems.append(
                f"unit {unit_id}: applications exceed the payments received by "
                f"{as_of} by {-credit} cents"
            )
        receivable_lines = lines.get((receivable, unit_id), 0)
        if receivable_lines != owed:
            problems.append(
                f"unit {unit_id}: receivable lines sum to {receivable_lines} cents "
                f"as of {as_of}, its charges and applications give {owed}"
            )
        prepaid_lines = lines.get((prepaid, unit_id), 0)
        if prepaid_lines != -credit:
            problems.append(
                f"unit {unit_id}: prepaid lines sum to {prepaid_lines} cents "
                f"as of {as_of}, its payments and applications give {-credit}"
            )
    return problems


def vendor_ledger_problems(association_id: UUID, as_of: date) -> list[str]:
    """For every vendor and each of the two payable accounts: the lines sum
    to the vendor's payments from that fund's cash account, less the
    vendor's bills in that account's fund."""
    accounts = _accounts(association_id)
    if not accounts:
        return []
    payable_of_fund = {accounts[role].fund_id: accounts[role] for role in PAYABLE_ROLES}
    billed: defaultdict[tuple[UUID, UUID], int] = defaultdict(int)
    bills = (
        VendorBill.objects.filter(
            association_id=association_id, invoice_date__lte=as_of
        )
        .values_list("vendor_id", "expense_account__fund_id")
        .annotate(total=Sum("amount_cents"))
    )
    for vendor_id, fund_id, total in bills:
        billed[(payable_of_fund[fund_id].id, vendor_id)] += int(total)
    # A payment counts in the fund of the cash account it names, whatever
    # its bill says: that is the account whose payable its entry should move.
    paid: defaultdict[tuple[UUID, UUID], int] = defaultdict(int)
    payments = (
        VendorPayment.objects.filter(
            association_id=association_id, paid_date__lte=as_of
        )
        .values_list("vendor_id", "cash_account__fund_id")
        .annotate(total=Sum("amount_cents"))
    )
    for vendor_id, fund_id, total in payments:
        paid[(payable_of_fund[fund_id].id, vendor_id)] += int(total)
    lines = _line_sums(
        association_id,
        as_of,
        (account.id for account in payable_of_fund.values()),
        "vendor_id",
    )
    role_of = {account.id: account.role for account in payable_of_fund.values()}
    problems = []
    for key in sorted(set(billed) | set(paid) | set(lines)):
        account_id, vendor_id = key
        payable_lines = lines.get(key, 0)
        expected = paid.get(key, 0) - billed.get(key, 0)
        if payable_lines != expected:
            documents = "bills and payments" if key in paid else "bills"
            problems.append(
                f"vendor {vendor_id}: {role_of[account_id]} lines sum to "
                f"{payable_lines} cents as of {as_of}, its {documents} give "
                f"{expected}"
            )
    return problems


def interfund_problems(association_id: UUID, as_of: date) -> list[str]:
    """What the operating fund owes the reserve fund equals what the reserve
    fund is owed: the two interfund balances sum to zero."""
    accounts = _accounts(association_id)
    if not accounts:
        return []
    balances = account_balances(association_id, as_of)
    due_to = balances[accounts["due_to_reserve"].id]
    due_from = balances[accounts["due_from_operating"].id]
    if due_to + due_from == 0:
        return []
    problem = (
        f"due_to_reserve is {due_to} cents and due_from_operating is "
        f"{due_from} cents as of {as_of}: they do not sum to zero"
    )
    return [problem]


def document_link_problems(association_id: UUID, as_of: date) -> list[str]:
    """Totals can agree while lines or links are wrong, so every entry of a
    document kind is rebuilt from its documents and compared line by line,
    and every document, application, approval and payment of a bill is
    compared with what it points at. A transfer between the funds and a
    bank item have no document: each is compared with the lines its kind
    allows, and a bank item with the bank line it records."""
    accounts = _accounts(association_id)
    if not accounts:
        return []
    receivable = accounts["assessments_receivable"].id
    prepaid = accounts["prepaid_assessments"].id
    payable_of_fund = {
        accounts[role].fund_id: accounts[role].id for role in PAYABLE_ROLES
    }
    cash_of_fund = {accounts[role].fund_id: accounts[role].id for role in CASH_ROLES}
    problems: list[str] = []

    # Everything in scope.
    in_scope = {"association_id": association_id}
    entries = {
        entry.id: entry
        for entry in JournalEntry.objects.filter(
            **in_scope, entry_date__lte=as_of, kind__in=DOCUMENT_KINDS
        )
    }
    lines: defaultdict[UUID, Counter[LineKey]] = defaultdict(Counter)
    for (
        entry_id,
        account_id,
        unit_id,
        vendor_id,
        amount_cents,
    ) in JournalLine.objects.filter(
        **in_scope,
        entry__entry_date__lte=as_of,
        entry__kind__in=DOCUMENT_KINDS,
    ).values_list("entry_id", "account_id", "unit_id", "vendor_id", "amount_cents"):
        lines[entry_id][(account_id, unit_id, vendor_id, amount_cents)] += 1
    charges = list(
        OwnerCharge.objects.filter(**in_scope, due_date__lte=as_of).order_by("id")
    )
    payments = list(
        OwnerPayment.objects.filter(**in_scope, received_date__lte=as_of).order_by("id")
    )
    bills = list(
        VendorBill.objects.filter(**in_scope, invoice_date__lte=as_of)
        .select_related("expense_account")
        .order_by("id")
    )
    applications = list(
        OwnerApplication.objects.filter(**in_scope, effective_date__lte=as_of).order_by(
            "id"
        )
    )
    approvals = list(
        VendorBillApproval.objects.filter(**in_scope, approved_on__lte=as_of).order_by(
            "id"
        )
    )
    vendor_payments = list(
        VendorPayment.objects.filter(**in_scope, paid_date__lte=as_of).order_by("id")
    )

    # What an application or a document in scope points at, wherever that is
    # dated: only to compare, never to add into a total.
    charge_of = {charge.id: charge for charge in charges}
    charge_of.update(
        OwnerCharge.objects.in_bulk(
            {application.charge_id for application in applications} - set(charge_of)
        )
    )
    payment_of = {payment.id: payment for payment in payments}
    payment_of.update(
        OwnerPayment.objects.in_bulk(
            {application.payment_id for application in applications} - set(payment_of)
        )
    )
    # The bill of an approval or a payment in scope, and the approval of a
    # paid bill, likewise.
    bill_of = {bill.id: bill for bill in bills}
    named_bills = {approval.bill_id for approval in approvals} | {
        vendor_payment.bill_id for vendor_payment in vendor_payments
    }
    bill_of.update(
        VendorBill.objects.select_related("expense_account").in_bulk(
            named_bills - set(bill_of)
        )
    )
    approval_of_bill = {
        approval.bill_id: approval
        for approval in VendorBillApproval.objects.filter(
            bill_id__in={vendor_payment.bill_id for vendor_payment in vendor_payments}
        )
    }
    pointed_at = (
        {charge.entry_id for charge in charges}
        | {payment.entry_id for payment in payments}
        | {bill.entry_id for bill in bills}
        | {application.entry_id for application in applications}
        | {vendor_payment.entry_id for vendor_payment in vendor_payments}
    )
    entry_of = dict(entries)
    entry_of.update(JournalEntry.objects.in_bulk(pointed_at - set(entry_of)))

    charges_at: defaultdict[UUID, list[OwnerCharge]] = defaultdict(list)
    payments_at: defaultdict[UUID, list[OwnerPayment]] = defaultdict(list)
    bills_at: defaultdict[UUID, list[VendorBill]] = defaultdict(list)
    applications_at: defaultdict[UUID, list[OwnerApplication]] = defaultdict(list)
    vendor_payments_at: defaultdict[UUID, list[VendorPayment]] = defaultdict(list)
    for charge in charges:
        charges_at[charge.entry_id].append(charge)
    for payment in payments:
        payments_at[payment.entry_id].append(payment)
    for bill in bills:
        bills_at[bill.entry_id].append(bill)
    for application in applications:
        applications_at[application.entry_id].append(application)
    for vendor_payment in vendor_payments:
        vendor_payments_at[vendor_payment.entry_id].append(vendor_payment)

    def compare_lines(entry: JournalEntry, expected: Iterable[LineKey]) -> None:
        if lines[entry.id] != Counter(expected):
            problems.append(
                f"{entry.kind} entry {entry.id} dated {entry.entry_date}: its "
                "lines are not the lines its documents give"
            )

    # Every entry of a document kind, rebuilt from its documents.
    for entry in sorted(entries.values(), key=lambda row: (row.entry_date, row.id)):
        name = f"{entry.kind} entry {entry.id} dated {entry.entry_date}"
        its_applications = applications_at[entry.id]
        applied = sum(application.amount_cents for application in its_applications)

        if entry.kind == "assessment":
            if len(charges_at[entry.id]) != 1:
                problems.append(
                    f"{name}: {len(charges_at[entry.id])} charges point at it, not 1"
                )
                continue
            charge = charges_at[entry.id][0]
            if entry.entry_date != charge.due_date:
                problems.append(f"{name}: its charge is due {charge.due_date}")
            if any(
                application.charge_id != charge.id for application in its_applications
            ):
                problems.append(
                    f"{name}: an application that points at it is for another charge"
                )
            operating_share = charge.amount_cents - charge.reserve_cents
            expected: list[LineKey] = [
                (receivable, charge.unit_id, None, charge.amount_cents)
            ]
            if operating_share > 0:
                expected.append(
                    (
                        accounts["operating_assessment_revenue"].id,
                        None,
                        None,
                        -operating_share,
                    )
                )
            if charge.reserve_cents > 0:
                expected += [
                    (accounts["due_to_reserve"].id, None, None, -charge.reserve_cents),
                    (
                        accounts["due_from_operating"].id,
                        None,
                        None,
                        charge.reserve_cents,
                    ),
                    (
                        accounts["reserve_assessment_revenue"].id,
                        None,
                        None,
                        -charge.reserve_cents,
                    ),
                ]
            if applied > 0:
                expected += [
                    (prepaid, charge.unit_id, None, applied),
                    (receivable, charge.unit_id, None, -applied),
                ]
            compare_lines(entry, expected)

        elif entry.kind == "owner_payment":
            if len(payments_at[entry.id]) != 1:
                problems.append(
                    f"{name}: {len(payments_at[entry.id])} payments point at it, not 1"
                )
                continue
            payment = payments_at[entry.id][0]
            if entry.entry_date != payment.received_date:
                problems.append(
                    f"{name}: its payment was received {payment.received_date}"
                )
            if any(
                application.payment_id != payment.id for application in its_applications
            ):
                problems.append(
                    f"{name}: an application that points at it is from another payment"
                )
            expected = [
                (accounts["operating_cash"].id, None, None, payment.amount_cents)
            ]
            if applied > 0:
                expected.append((receivable, payment.unit_id, None, -applied))
            if payment.amount_cents - applied > 0:
                expected.append(
                    (prepaid, payment.unit_id, None, applied - payment.amount_cents)
                )
            compare_lines(entry, expected)

        elif entry.kind == "prepaid_application":
            documents = (
                len(charges_at[entry.id])
                + len(payments_at[entry.id])
                + len(bills_at[entry.id])
            )
            if documents:
                problems.append(
                    f"{name}: {documents} charges, payments or bills point at it"
                )
            if not its_applications:
                problems.append(f"{name}: no application points at it")
                continue
            unit_ids = {application.unit_id for application in its_applications}
            if len(unit_ids) != 1:
                problems.append(
                    f"{name}: the applications that point at it are for "
                    f"{len(unit_ids)} units"
                )
                continue
            (unit_id,) = unit_ids
            compare_lines(
                entry,
                [
                    (prepaid, unit_id, None, applied),
                    (receivable, unit_id, None, -applied),
                ],
            )

        elif entry.kind == "vendor_invoice":
            if len(bills_at[entry.id]) != 1:
                problems.append(
                    f"{name}: {len(bills_at[entry.id])} bills point at it, not 1"
                )
                continue
            bill = bills_at[entry.id][0]
            if entry.entry_date != bill.invoice_date:
                problems.append(f"{name}: its bill is dated {bill.invoice_date}")
            compare_lines(
                entry,
                [
                    (bill.expense_account_id, None, None, bill.amount_cents),
                    (
                        payable_of_fund[bill.expense_account.fund_id],
                        None,
                        bill.vendor_id,
                        -bill.amount_cents,
                    ),
                ],
            )

        else:  # vendor_payment
            if len(vendor_payments_at[entry.id]) != 1:
                problems.append(
                    f"{name}: {len(vendor_payments_at[entry.id])} vendor payments "
                    "point at it, not 1"
                )
                continue
            vendor_payment = vendor_payments_at[entry.id][0]
            if entry.entry_date != vendor_payment.paid_date:
                problems.append(
                    f"{name}: its payment was made {vendor_payment.paid_date}"
                )
            # What the bill's vendor is owed in the fund that bore the
            # expense goes down, and the cash account the payment names pays.
            bill = bill_of[vendor_payment.bill_id]
            compare_lines(
                entry,
                [
                    (
                        payable_of_fund[bill.expense_account.fund_id],
                        None,
                        bill.vendor_id,
                        vendor_payment.amount_cents,
                    ),
                    (
                        vendor_payment.cash_account_id,
                        None,
                        None,
                        -vendor_payment.amount_cents,
                    ),
                ],
            )

    # Every document points at an entry of its own kind and date, of its own
    # association, wherever that entry is dated.
    def compare_entry(
        document: str, document_id: UUID, entry_id: UUID, kind: str, day: date
    ) -> None:
        entry = entry_of[entry_id]
        if (entry.kind, entry.entry_date, entry.association_id) != (
            kind,
            day,
            association_id,
        ):
            problems.append(
                f"{document} {document_id} dated {day} points at the "
                f"{entry.kind} entry {entry.id} dated {entry.entry_date}"
            )

    for charge in charges:
        compare_entry(
            "charge", charge.id, charge.entry_id, "assessment", charge.due_date
        )
    for payment in payments:
        compare_entry(
            "payment",
            payment.id,
            payment.entry_id,
            "owner_payment",
            payment.received_date,
        )
    for bill in bills:
        compare_entry(
            "bill", bill.id, bill.entry_id, "vendor_invoice", bill.invoice_date
        )

    # Every payment of a bill points at a vendor_payment entry of its own
    # date, pays its bill's vendor its bill's amount from the cash account of
    # the fund that bore the expense, and follows an approval of the bill
    # that was given on or before its date by someone other than the payer.
    for vendor_payment in vendor_payments:
        compare_entry(
            "vendor payment",
            vendor_payment.id,
            vendor_payment.entry_id,
            "vendor_payment",
            vendor_payment.paid_date,
        )
        name = f"vendor payment {vendor_payment.id} dated {vendor_payment.paid_date}"
        bill = bill_of[vendor_payment.bill_id]
        if vendor_payment.vendor_id != bill.vendor_id:
            problems.append(
                f"{name} names the vendor {vendor_payment.vendor_id}; its bill "
                f"is from the vendor {bill.vendor_id}"
            )
        if vendor_payment.amount_cents != bill.amount_cents:
            problems.append(
                f"{name} is of {vendor_payment.amount_cents} cents; its bill is "
                f"of {bill.amount_cents}"
            )
        if vendor_payment.cash_account_id != cash_of_fund[bill.expense_account.fund_id]:
            problems.append(
                f"{name}: its cash account is not the cash account of the fund "
                "of its bill's expense account"
            )
        approval = approval_of_bill.get(vendor_payment.bill_id)
        if approval is None:
            problems.append(f"{name}: its bill has no approval")
            continue
        if approval.approved_on > vendor_payment.paid_date:
            problems.append(f"{name}: its bill was approved on {approval.approved_on}")
        if (approval.approved_by_type, approval.approved_by_id) == (
            vendor_payment.paid_by_type,
            vendor_payment.paid_by_id,
        ):
            problems.append(f"{name}: its payer is the actor that approved its bill")

    # Every approval is dated on or after its bill.
    for approval in approvals:
        bill = bill_of[approval.bill_id]
        if approval.approved_on < bill.invoice_date:
            problems.append(
                f"approval {approval.id} is dated {approval.approved_on}; its "
                f"bill is dated {bill.invoice_date}"
            )

    # Every application takes effect on the later of its charge's due date
    # and its payment's received date, and is recorded by its charge's entry,
    # its payment's entry or a prepaid_application entry, dated the day it
    # takes effect.
    for application in applications:
        charge = charge_of[application.charge_id]
        payment = payment_of[application.payment_id]
        rule = max(charge.due_date, payment.received_date)
        if application.effective_date != rule:
            problems.append(
                f"application {application.id} takes effect on "
                f"{application.effective_date}; its charge is due {charge.due_date} "
                f"and its payment was received {payment.received_date}, which "
                f"gives {rule}"
            )
        entry = entry_of[application.entry_id]
        if (
            entry.id not in (charge.entry_id, payment.entry_id)
            and entry.kind != "prepaid_application"
        ):
            problems.append(
                f"application {application.id} points at the {entry.kind} entry "
                f"{entry.id}, which is neither its charge's entry, its payment's "
                "entry nor a prepaid_application entry"
            )
        if entry.entry_date != application.effective_date:
            problems.append(
                f"application {application.id} takes effect on "
                f"{application.effective_date} and points at the entry {entry.id} "
                f"dated {entry.entry_date}"
            )

    # Every transfer between the funds and every bank item has exactly the
    # lines of its kind, and no document points at a transfer.
    problems += _bank_entry_problems(association_id, as_of, accounts, pointed_at)

    # Every line on a sub-ledger account is in an entry of a document kind.
    strays = (
        JournalLine.objects.filter(**in_scope, entry__entry_date__lte=as_of)
        .exclude(subledger="none")
        .exclude(entry__kind__in=DOCUMENT_KINDS)
        .order_by("entry_id", "line_number")
        .values_list("entry_id", "line_number", "entry__kind", "account__role")
    )
    for entry_id, line_number, kind, role in strays:
        problems.append(
            f"line {line_number} of the {kind} entry {entry_id} is on the "
            f"sub-ledger account {role}"
        )
    return problems


def _bank_entry_problems(
    association_id: UUID,
    as_of: date,
    accounts: dict[str, Account],
    pointed_at: set[UUID],
) -> list[str]:
    """The two kinds of entry the bank commands post, dated by `as_of`.

    An `interfund_transfer` entry has exactly four lines of one amount: a
    debit on `due_to_reserve`, a credit on `operating_cash`, a debit on
    `reserve_cash` and a credit on `due_from_operating`; and no document
    points at it. A `bank_item` entry has exactly two lines of one amount,
    a debit on `expense_bank_fees` and a credit on `operating_cash`, or a
    debit on `reserve_cash` and a credit on `reserve_interest_income`; and
    exactly one bank line is matched to its cash line, a `fee` for the
    first and `interest` for the second, posted on the entry's date, of
    that amount. `pointed_at` is every entry a document in scope points at.
    """
    entries = {
        entry.id: entry
        for entry in JournalEntry.objects.filter(
            association_id=association_id, entry_date__lte=as_of, kind__in=BANK_KINDS
        )
    }
    if not entries:
        return []
    # Per entry: (line id, account id, signed cents).
    lines: defaultdict[UUID, list[tuple[UUID, UUID, int]]] = defaultdict(list)
    for entry_id, line_id, account_id, amount_cents in (
        JournalLine.objects.filter(entry_id__in=list(entries))
        .order_by("entry_id", "line_number")
        .values_list("entry_id", "id", "account_id", "amount_cents")
    ):
        lines[entry_id].append((line_id, account_id, amount_cents))

    def id_of(role: str) -> UUID | None:
        # A ledger set up before the chart had the account has none.
        return accounts[role].id if role in accounts else None

    # The lines each kind allows, for an amount: (account, signed cents).
    def transfer_lines(cents: int) -> Counter[tuple[UUID | None, int]]:
        return Counter(
            [
                (id_of("due_to_reserve"), cents),
                (id_of("operating_cash"), -cents),
                (id_of("reserve_cash"), cents),
                (id_of("due_from_operating"), -cents),
            ]
        )

    def fee_lines(cents: int) -> Counter[tuple[UUID | None, int]]:
        return Counter(
            [(id_of("expense_bank_fees"), cents), (id_of("operating_cash"), -cents)]
        )

    def interest_lines(cents: int) -> Counter[tuple[UUID | None, int]]:
        return Counter(
            [(id_of("reserve_cash"), cents), (id_of("reserve_interest_income"), -cents)]
        )

    cash_ids = {id_of(role) for role in CASH_ROLES}
    # The bank lines matched to a line of one of these entries.
    matched: defaultdict[UUID, list[tuple[str, date, int]]] = defaultdict(list)
    for journal_line_id, kind, posted_date, amount_cents in BankMatch.objects.filter(
        journal_line__entry_id__in=list(entries)
    ).values_list(
        "journal_line_id",
        "bank_line__kind",
        "bank_line__posted_date",
        "bank_line__amount_cents",
    ):
        matched[journal_line_id].append((kind, posted_date, amount_cents))

    problems = []
    for entry in sorted(entries.values(), key=lambda row: (row.entry_date, row.id)):
        name = f"{entry.kind} entry {entry.id} dated {entry.entry_date}"
        its_lines = lines[entry.id]
        found: Counter[tuple[UUID | None, int]] = Counter(
            (account, cents) for _, account, cents in its_lines
        )
        cents = abs(its_lines[0][2]) if its_lines else 0
        if entry.kind == "interfund_transfer":
            if found != transfer_lines(cents):
                problems.append(
                    f"{name}: its lines are not the four lines of a transfer "
                    "between the funds"
                )
            if entry.id in pointed_at:
                problems.append(f"{name}: a document points at it")
            continue
        # A bank item.
        if found == fee_lines(cents):
            item = "fee"
        elif found == interest_lines(cents):
            item = "interest"
        else:
            problems.append(
                f"{name}: its lines are not the two lines of a bank fee or of interest"
            )
            continue
        (cash_line_id,) = (
            line_id for line_id, account, _ in its_lines if account in cash_ids
        )
        if matched[cash_line_id] != [(item, entry.entry_date, cents)]:
            problems.append(
                f"{name}: it is not matched to exactly one {item} line of the "
                f"bank posted that day for {cents} cents"
            )
    return problems


def _opening_cash_cents(association_id: UUID, cash_account_id: UUID) -> int:
    """The cash account's line in the `opening` entry, or zero if it has
    none."""
    total = JournalLine.objects.filter(
        association_id=association_id,
        account_id=cash_account_id,
        entry__kind="opening",
    ).aggregate(total=Sum("amount_cents"))["total"]
    return int(total or 0)


def bank_problems(association_id: UUID, as_of: date) -> list[str]:
    """Ledger rule 9, and what it rests on, for every bank account of the
    association.

    Each bank account opened with what the opening entry gave its cash
    account. Each statement whose month ends on or before `as_of` continues
    from the statement before it, or from the account's opening balance;
    its lines are dated in its month; it adds up; and it has the number of
    lines it says. Every match of its lines is sound. And if it has a
    reconciliation: every line has a match, the four figures of the latest
    reconciliation are the figures the books give now, and those figures
    agree with each other. The last is checked on its own: figures can be
    stored truthfully and still not agree.

    A month with no statement and a statement with no reconciliation are
    not reported here, and an association with no bank account has nothing
    to report.
    """
    problems: list[str] = []
    accounts = BankAccount.objects.filter(association_id=association_id).order_by(
        "cash_account__code", "id"
    )
    for account in accounts:
        opening = _opening_cash_cents(association_id, account.cash_account_id)
        if account.opening_balance_cents != opening:
            problems.append(
                f"bank account {account.name}: it opened with "
                f"{account.opening_balance_cents} cents and the opening entry "
                f"gives its cash account {opening}"
            )
        # What each statement must open with: the balance the one before it
        # closed with.
        carried = account.opening_balance_cents
        for statement in (
            BankStatement.objects.filter(
                bank_account_id=account.id, period__last_day__lte=as_of
            )
            .select_related("period")
            .order_by("period__first_day", "id")
        ):
            period = statement.period
            name = f"bank account {account.name}, {period.first_day.isoformat()[:7]}"
            lines = list(
                BankLine.objects.filter(statement_id=statement.id).values_list(
                    "posted_date", "direction", "amount_cents"
                )
            )
            if statement.opening_balance_cents != carried:
                problems.append(
                    f"{name}: the statement opens with "
                    f"{statement.opening_balance_cents} cents and the balance "
                    f"before it is {carried}"
                )
            if any(
                not period.first_day <= posted_date <= period.last_day
                for posted_date, _, _ in lines
            ):
                problems.append(f"{name}: a line of the statement is dated outside it")
            closing = statement.opening_balance_cents + sum(
                cents if direction == "in" else -cents for _, direction, cents in lines
            )
            if statement.closing_balance_cents != closing:
                problems.append(
                    f"{name}: the statement closes with "
                    f"{statement.closing_balance_cents} cents and its lines give "
                    f"{closing}"
                )
            if statement.line_count != len(lines):
                problems.append(
                    f"{name}: the statement says it has {statement.line_count} "
                    f"lines and has {len(lines)}"
                )
            carried = statement.closing_balance_cents

            # Every match is sound. A line with no match at all is not a
            # problem here.
            for line_no, wrong in bank.unsound_lines(
                statement.id, account.cash_account_id
            ):
                problems.append(f"{name}: line {line_no} {_MATCH_FLAWS[wrong]}")

            reconciliation = (
                BankReconciliation.objects.filter(statement_id=statement.id)
                .order_by("-id")
                .first()
            )
            if reconciliation is None:
                continue
            unmatched = bank.unmatched_line_count(statement.id)
            if unmatched:
                problems.append(
                    f"{name}: it is reconciled and {unmatched} of its lines "
                    "have no match"
                )
            now = bank.figures(association_id, account.cash_account_id, period.last_day)
            stored = (
                reconciliation.statement_closing_cents,
                reconciliation.ledger_balance_cents,
                reconciliation.deposits_in_transit_cents,
                reconciliation.outstanding_payments_cents,
            )
            current = (
                statement.closing_balance_cents,
                now.ledger_balance_cents,
                now.deposits_in_transit_cents,
                now.outstanding_payments_cents,
            )
            if stored != current:
                problems.append(
                    f"{name}: its reconciliation no longer agrees with the "
                    f"books: it holds {stored} and the books now give {current}"
                )
            if statement.closing_balance_cents != now.bank_balance_cents:
                problems.append(
                    f"{name}: the statement closes with "
                    f"{statement.closing_balance_cents} cents and the books give "
                    f"{now.bank_balance_cents} after deposits in transit and "
                    "outstanding payments"
                )
    return problems


def budget_problems(association_id: UUID) -> list[str]:
    """What is wrong with the association's budgets, one line of text each.

    A budget's fiscal year starts in the association's own first month. A
    budget has at least one line. Every account a budget names has exactly
    twelve lines: the database keeps a line's month inside the budget's
    twelve and allows one line for an account and a month, so twelve lines
    are the twelve months. And every account a budget names is a revenue or
    an expense account. The last two are reported once for a budget and an
    account, however many lines the account has.

    A budget is a plan kept beside the books, so this takes no date and is
    not one of the checks the close of a month runs.
    """
    start_month = (
        Association.objects.filter(pk=association_id)
        .values_list("fiscal_year_start_month", flat=True)
        .first()
    )
    problems: list[str] = []
    for budget in Budget.objects.filter(association_id=association_id).order_by(
        "first_month", "id"
    ):
        name = f"budget for the year from {budget.first_month.isoformat()[:7]}"
        if budget.first_month.month != start_month:
            problems.append(
                f"{name}: its first month is month {budget.first_month.month} and "
                f"the association's fiscal year starts in month {start_month}"
            )
        # Per account, in code order: (code, type, how many lines it has).
        accounts: dict[UUID, tuple[str, str, int]] = {}
        for account_id, code, account_type in (
            BudgetLine.objects.filter(budget_id=budget.id)
            .order_by("account__code", "account_id")
            .values_list("account_id", "account__code", "account__type")
        ):
            lines = accounts.get(account_id, (code, account_type, 0))[2]
            accounts[account_id] = (code, account_type, lines + 1)
        if not accounts:
            problems.append(f"{name}: it has no line at all")
        for code, account_type, lines in accounts.values():
            if lines != BUDGET_MONTHS:
                problems.append(
                    f"{name}: account {code} has {lines} of the {BUDGET_MONTHS} "
                    "lines a budget holds for an account"
                )
            if account_type not in BUDGETABLE_TYPES:
                problems.append(
                    f"{name}: account {code} is of the type {account_type}, and a "
                    "budget names only revenue and expense accounts"
                )
    return problems


def year_end_problems(association_id: UUID) -> list[str]:
    """What is wrong with the fiscal years the association has closed, one
    line of text each.

    1. A closed year's closing entry is of the kind `year_end` and is dated
       the day after the year's last day. That it belongs to the year's
       association is kept by the database.
    2. Every entry of the kind `year_end` is some closed year's closing
       entry.
    3. Every line of a `year_end` entry is on a revenue, an expense or a
       fund balance account.
    4. For a closed year, every revenue and expense account's lines dated
       on or before the year's last day, together with its lines in the
       year's closing entry, add up to zero.
    5. A closed year starts in the association's own first month.
    6. A closed year that is not the association's earliest follows one
       that ends the day before it starts: years close in order, with no
       gap.

    A year end is not a month's business, so this takes no date and is not
    one of the checks the close of a month runs.
    """
    start_month = (
        Association.objects.filter(pk=association_id)
        .values_list("fiscal_year_start_month", flat=True)
        .first()
    )
    rows = list(
        FiscalYearClose.objects.filter(association_id=association_id)
        .select_related("closing_entry")
        .order_by("first_month", "id")
    )
    problems: list[str] = []
    closing_entry_ids = set()
    ends = {row.last_day for row in rows}
    for place, row in enumerate(rows):
        name = f"fiscal year from {row.first_month.isoformat()[:7]}"
        entry = row.closing_entry
        # 1. The closing entry is a year-end entry, dated the first day of
        # the next year.
        if entry is not None:
            closing_entry_ids.add(entry.id)
            if entry.kind != "year_end":
                problems.append(
                    f"{name}: its closing entry {entry.id} is of the kind "
                    f"{entry.kind}, not year_end"
                )
            next_first_day = date.fromordinal(row.last_day.toordinal() + 1)
            if entry.entry_date != next_first_day:
                problems.append(
                    f"{name}: its closing entry {entry.id} is dated "
                    f"{entry.entry_date}, not {next_first_day}, the day after the "
                    "year's last day"
                )
        # 4. Every revenue and expense account is at zero as of the year's
        # last day, once the closing entry's lines are counted in.
        totals: defaultdict[str, int] = defaultdict(int)
        dated_by_then = JournalLine.objects.filter(
            association_id=association_id,
            entry__entry_date__lte=row.last_day,
            account__type__in=YEAR_END_RESULT_TYPES,
        )
        in_the_entry = (
            JournalLine.objects.none()
            if entry is None
            else JournalLine.objects.filter(
                entry_id=entry.id, account__type__in=YEAR_END_RESULT_TYPES
            )
        )
        for lines in (dated_by_then, in_the_entry):
            for code, total in lines.values_list("account__code").annotate(
                total=Sum("amount_cents")
            ):
                totals[code] += int(total)
        for code in sorted(totals):
            if totals[code] != 0:
                problems.append(
                    f"{name}: account {code} is left with {totals[code]} cents as "
                    f"of {row.last_day} once the closing entry is counted"
                )
        # 5. The year starts in the association's own first month.
        if row.first_month.month != start_month:
            problems.append(
                f"{name}: its first month is month {row.first_month.month} and "
                f"the association's fiscal year starts in month {start_month}"
            )
        # 6. No gap: every year but the earliest follows a closed one.
        day_before = date.fromordinal(row.first_month.toordinal() - 1)
        if place > 0 and day_before not in ends:
            problems.append(
                f"{name}: no closed year ends on {day_before}, the day before it starts"
            )

    # 2. A year-end entry that closes no year.
    for entry_id, entry_date in (
        JournalEntry.objects.filter(association_id=association_id, kind="year_end")
        .exclude(pk__in=closing_entry_ids)
        .order_by("entry_date", "id")
        .values_list("id", "entry_date")
    ):
        problems.append(
            f"year_end entry {entry_id} dated {entry_date} is no closed year's "
            "closing entry"
        )
    # 3. A line of a year-end entry on an account that is not revenue, an
    # expense or a fund balance.
    for entry_id, line_number, code, account_type in (
        JournalLine.objects.filter(
            association_id=association_id, entry__kind="year_end"
        )
        .exclude(account__type__in=YEAR_END_LINE_TYPES)
        .order_by("entry__entry_date", "entry_id", "line_number")
        .values_list("entry_id", "line_number", "account__code", "account__type")
    ):
        problems.append(
            f"line {line_number} of the year_end entry {entry_id} is on account "
            f"{code}, which is of the type {account_type}"
        )
    return problems

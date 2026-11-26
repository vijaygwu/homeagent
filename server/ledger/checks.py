"""Checks that the owner and vendor documents agree with the journal.

Each function takes one association and a date, and returns a list of
problems as plain strings, empty when all is well. The close of a month runs
all four.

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
should have are written out again below, from the documents alone.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable
from datetime import date
from uuid import UUID

from django.db.models import Sum

from ledger.balances import account_balances
from ledger.models import (
    Account,
    JournalEntry,
    JournalLine,
    OwnerApplication,
    OwnerCharge,
    OwnerPayment,
    VendorBill,
    VendorBillApproval,
    VendorPayment,
)

# The kinds of entry that only a document command posts.
DOCUMENT_KINDS = (
    "assessment",
    "owner_payment",
    "prepaid_application",
    "vendor_invoice",
    "vendor_payment",
)
PAYABLE_ROLES = ("operating_payable", "reserve_payable")
CASH_ROLES = ("operating_cash", "reserve_cash")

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
    compared with what it points at."""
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

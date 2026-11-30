"""The general ledger: funds, a chart of accounts, monthly periods and the
journal, beside the journal the owner and vendor documents: charges,
payments, applications and bills, the balances a closed month stores, the
approval and the payment of a vendor's bill, and the bank's side: a bank
account behind each cash account, its monthly statements and their lines,
the journal lines each bank line accounts for, and the reconciliations. And,
beside the books and posting nothing, the budget an association adopts for
a fiscal year: an amount for each month, for each revenue and expense
account it names. And the fiscal years an association has closed, each
with the entry that carried its revenue and expenses into the fund
balances.

Every table here carries company_id and is fenced by row-level security in
the migration that creates it. The same migration holds the ledger rules the
database enforces: the composite keys that keep a line inside one
association, the triggers that make an entry balance in every fund and keep
the lines it was posted with, and the grants and triggers that make posted
rows permanent.
"""

from django.db import models
from django.db.models import F, Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company
from audit.models import ACTOR_TYPES
from tenancy.models import Association, Unit, Vendor

FUND_CODES = ["operating", "reserve"]
ACCOUNT_TYPES = ["asset", "liability", "equity", "revenue", "expense"]
SUBLEDGERS = ["none", "owner", "vendor"]
PERIOD_STATUSES = ["open", "closed"]
ENTRY_KINDS = [
    "opening",
    "general",
    "reversal",
    "assessment",
    "owner_payment",
    "prepaid_application",
    "vendor_invoice",
    "vendor_payment",
    "interfund_transfer",
    "bank_item",
    # The entry that closes a fiscal year. It is dated the first day of the
    # next one, and a statement counts its lines as before that year.
    "year_end",
]
CHARGE_KINDS = ["assessment"]
PAYMENT_METHODS = ["ach", "check", "card"]
# How a vendor is paid: by check, or by bank transfer.
VENDOR_PAYMENT_METHODS = ["check", "ach"]
# A check number is 1 to this. A bank transfer's reference is 1 to this many
# characters.
MAX_CHECK_NUMBER = 999_999_999
MAX_PAYMENT_REFERENCE_LENGTH = 100
# What a charge is for: a year, optionally followed by a month or a quarter.
PERIOD_LABEL_PATTERN = r"^[0-9]{4}(-(0[1-9]|1[0-2]|Q[1-4]))?$"
# What a line of a bank statement is, and which way the money went.
BANK_LINE_KINDS = ["deposit", "check", "ach", "transfer", "fee", "interest"]
BANK_LINE_DIRECTIONS = ["in", "out"]
# A bank account's name and a bank line's reference are 1 to this many
# characters; a bank line's description is 1 to 200.
MAX_BANK_NAME_LENGTH = 100
MAX_BANK_REFERENCE_LENGTH = 100
MAX_BANK_DESCRIPTION_LENGTH = 200
# The months of a fiscal year, and so of a budget, and the largest amount a
# budget gives one account for one month: the largest a payload's Cents is.
BUDGET_MONTHS = 12
MAX_BUDGET_CENTS = 10**12


class Fund(models.Model):
    """A pool of money an association keeps apart, with books that balance
    on their own."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    code = models.TextField()
    name = models.TextField()

    class Meta:
        db_table = "ledger_fund"
        constraints = (
            models.UniqueConstraint(
                fields=["association", "code"], name="ledger_fund_association_code_uniq"
            ),
            models.CheckConstraint(
                condition=Q(code__in=FUND_CODES), name="ledger_fund_code_check"
            ),
        )


class Account(models.Model):
    """One account of an association's chart. It belongs to exactly one fund.

    `role` is the fixed name the commands find it by. `subledger` says
    whether its lines carry a unit (`owner`), a vendor (`vendor`) or neither.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT)
    code = models.TextField()
    role = models.TextField()
    name = models.TextField()
    type = models.TextField()
    subledger = models.TextField()

    class Meta:
        db_table = "ledger_account"
        constraints = (
            models.UniqueConstraint(
                fields=["association", "code"],
                name="ledger_account_association_code_uniq",
            ),
            models.UniqueConstraint(
                fields=["association", "role"],
                name="ledger_account_association_role_uniq",
            ),
            models.CheckConstraint(
                condition=Q(code__regex=r"^[0-9]{4}$"), name="ledger_account_code_check"
            ),
            models.CheckConstraint(
                condition=Q(type__in=ACCOUNT_TYPES), name="ledger_account_type_check"
            ),
            models.CheckConstraint(
                condition=Q(subledger__in=SUBLEDGERS),
                name="ledger_account_subledger_check",
            ),
        )


class Period(models.Model):
    """One calendar month of one association's books. It is open or closed,
    and the database lets it go only from open to closed."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    first_day = models.DateField()
    last_day = models.DateField()
    status = models.TextField(db_default="open")
    closed_at = models.DateTimeField(null=True)
    # The actor that closed it. `closed_by_id` stays null for the system actor.
    closed_by_type = models.TextField(null=True)
    closed_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "ledger_period"
        constraints = (
            models.UniqueConstraint(
                fields=["association", "first_day"],
                name="ledger_period_association_first_day_uniq",
            ),
            models.CheckConstraint(
                condition=Q(status__in=PERIOD_STATUSES),
                name="ledger_period_status_check",
            ),
            models.CheckConstraint(
                condition=Q(closed_by_type__isnull=True)
                | Q(closed_by_type__in=ACTOR_TYPES),
                name="ledger_period_closed_by_type_check",
            ),
            # Null while open.
            models.CheckConstraint(
                condition=Q(status="closed")
                | Q(
                    closed_at__isnull=True,
                    closed_by_type__isnull=True,
                    closed_by_id__isnull=True,
                ),
                name="ledger_period_open_has_no_closer_check",
            ),
        )


class JournalEntry(models.Model):
    """One posted entry: who or what posted it, through which command, when,
    and how many lines it was posted with. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    posted_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    period = models.ForeignKey(Period, on_delete=models.PROTECT)
    entry_date = models.DateField()
    kind = models.TextField()
    memo = models.TextField()
    line_count = models.SmallIntegerField()
    actor_type = models.TextField()
    actor_id = models.UUIDField(null=True)
    command_name = models.TextField()
    # The same value as the request_id of the call's audit entry.
    request_id = models.UUIDField()
    reverses_entry = models.ForeignKey("self", on_delete=models.PROTECT, null=True)

    class Meta:
        db_table = "journal_entry"
        constraints = (
            models.CheckConstraint(
                condition=Q(kind__in=ENTRY_KINDS), name="journal_entry_kind_check"
            ),
            models.CheckConstraint(
                condition=Q(line_count__gte=2), name="journal_entry_line_count_check"
            ),
            models.CheckConstraint(
                condition=Q(actor_type__in=ACTOR_TYPES),
                name="journal_entry_actor_type_check",
            ),
            # An entry is reversed at most once.
            models.UniqueConstraint(
                fields=["reverses_entry"],
                condition=Q(reverses_entry__isnull=False),
                name="journal_entry_reverses_entry_uniq",
            ),
        )


class JournalLine(models.Model):
    """One debit or credit of an entry. `amount_cents` is signed: positive
    is a debit, negative a credit, zero is refused.

    `fund` and `subledger` repeat the account's own, which a composite
    foreign key requires, so the balance trigger can sum by fund and the
    checks below can tell which lines must name a unit or a vendor.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT)
    line_number = models.SmallIntegerField()
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    fund = models.ForeignKey(Fund, on_delete=models.PROTECT)
    subledger = models.TextField()
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, null=True)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, null=True)
    amount_cents = models.BigIntegerField()

    class Meta:
        db_table = "journal_line"
        constraints = (
            models.UniqueConstraint(
                fields=["entry", "line_number"],
                name="journal_line_entry_line_number_uniq",
            ),
            models.CheckConstraint(
                condition=Q(line_number__gte=1), name="journal_line_line_number_check"
            ),
            models.CheckConstraint(
                condition=~Q(amount_cents=0), name="journal_line_amount_cents_check"
            ),
        )
        indexes = (
            models.Index(
                fields=["association", "account"],
                name="journal_line_assoc_account_idx",
            ),
        )


class OwnerCharge(models.Model):
    """What a unit was billed. `entry` is the entry that billed it. Never
    edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    kind = models.TextField()
    period_label = models.TextField()
    due_date = models.DateField()
    amount_cents = models.BigIntegerField()
    # The part of the amount that is revenue of the reserve fund.
    reserve_cents = models.BigIntegerField()
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT)

    class Meta:
        db_table = "owner_charge"
        constraints = (
            # A unit is billed once for a period.
            models.UniqueConstraint(
                fields=["company", "unit", "kind", "period_label"],
                name="owner_charge_unit_kind_period_label_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=CHARGE_KINDS), name="owner_charge_kind_check"
            ),
            models.CheckConstraint(
                condition=Q(period_label__regex=PERIOD_LABEL_PATTERN),
                name="owner_charge_period_label_check",
            ),
            models.CheckConstraint(
                condition=Q(amount_cents__gt=0), name="owner_charge_amount_cents_check"
            ),
            models.CheckConstraint(
                condition=Q(reserve_cents__gte=0)
                & Q(reserve_cents__lte=F("amount_cents")),
                name="owner_charge_reserve_cents_check",
            ),
        )


class OwnerPayment(models.Model):
    """Money received from a unit's owner. `entry` is the receipt entry.
    Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    received_date = models.DateField()
    amount_cents = models.BigIntegerField()
    method = models.TextField()
    # The payer's own reference, such as a check number. 1 to 200 characters.
    reference = models.TextField(null=True)
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT)

    class Meta:
        db_table = "owner_payment"
        constraints = (
            models.CheckConstraint(
                condition=Q(amount_cents__gt=0),
                name="owner_payment_amount_cents_check",
            ),
            models.CheckConstraint(
                condition=Q(method__in=PAYMENT_METHODS),
                name="owner_payment_method_check",
            ),
        )


class OwnerApplication(models.Model):
    """Part of one payment used against one charge of the same unit.

    It takes effect on `effective_date`, the later of the charge's due date
    and the payment's received date; until then the money is a prepaid
    liability. `entry` is the entry whose lines record it. Never edited,
    moved or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    charge = models.ForeignKey(OwnerCharge, on_delete=models.PROTECT)
    payment = models.ForeignKey(OwnerPayment, on_delete=models.PROTECT)
    amount_cents = models.BigIntegerField()
    effective_date = models.DateField()
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT)

    class Meta:
        db_table = "owner_application"
        constraints = (
            models.CheckConstraint(
                condition=Q(amount_cents__gt=0),
                name="owner_application_amount_cents_check",
            ),
        )


class VendorBill(models.Model):
    """An invoice from a vendor, coded to one expense account. `entry` is
    the entry that recorded it. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    # 1 to 100 characters.
    invoice_number = models.TextField()
    invoice_date = models.DateField()
    amount_cents = models.BigIntegerField()
    expense_account = models.ForeignKey(Account, on_delete=models.PROTECT)
    # 1 to 200 characters.
    description = models.TextField()
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT)

    class Meta:
        db_table = "vendor_bill"
        constraints = (
            # A vendor uses an invoice number once.
            models.UniqueConstraint(
                fields=["company", "vendor", "invoice_number"],
                name="vendor_bill_vendor_invoice_number_uniq",
            ),
            models.CheckConstraint(
                condition=Q(amount_cents__gt=0), name="vendor_bill_amount_cents_check"
            ),
        )


class PeriodBalance(models.Model):
    """One account's figures for one closed month, written by the close.

    Nothing posts into a closed month and months close in order, so the
    lines these were computed from can never change. Amounts are signed
    cents where a sign has a meaning: `opening_cents` and `closing_cents`
    are positive for a debit balance. Never edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    period = models.ForeignKey(Period, on_delete=models.PROTECT)
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    # The signed sum of the account's lines dated before the period.
    opening_cents = models.BigIntegerField()
    # Its debits and its credits dated in the period, each zero or more.
    debit_cents = models.BigIntegerField()
    credit_cents = models.BigIntegerField()
    # opening_cents + debit_cents - credit_cents.
    closing_cents = models.BigIntegerField()

    class Meta:
        db_table = "period_balance"
        constraints = (
            # A closed month holds one row per account.
            models.UniqueConstraint(
                fields=["company", "period", "account"],
                name="period_balance_period_account_uniq",
            ),
            models.CheckConstraint(
                condition=Q(debit_cents__gte=0) & Q(credit_cents__gte=0),
                name="period_balance_debit_credit_check",
            ),
            models.CheckConstraint(
                condition=Q(
                    closing_cents=F("opening_cents")
                    + F("debit_cents")
                    - F("credit_cents")
                ),
                name="period_balance_closing_cents_check",
            ),
        )


class VendorBillApproval(models.Model):
    """Someone approved a vendor's bill for payment. A bill has at most one.

    `approved_on` is the approval's date in the books, the way `paid_date`
    is a payment's; `created_at` only says when the row was written, which
    for a replayed world is long after the day it describes. Never edited
    or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    # DO_NOTHING, where the ledger's other references say PROTECT: a bill is
    # never deleted, and it is the database that refuses, for every role.
    # With PROTECT the ORM would refuse first and never ask the database.
    bill = models.ForeignKey(VendorBill, on_delete=models.DO_NOTHING)
    approved_on = models.DateField()
    # The actor that approved it. `approved_by_id` is null exactly when the
    # type is `system`.
    approved_by_type = models.TextField()
    approved_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "vendor_bill_approval"
        constraints = (
            # A bill is approved once.
            models.UniqueConstraint(
                fields=["company", "bill"], name="vendor_bill_approval_bill_uniq"
            ),
            models.CheckConstraint(
                condition=Q(approved_by_type__in=ACTOR_TYPES),
                name="vendor_bill_approval_approved_by_type_check",
            ),
        )


class VendorPayment(models.Model):
    """A vendor's bill was paid, in full, by check or by bank transfer.

    `cash_account` is the account the money left and `entry` the entry that
    posted it. A bill has at most one payment. Never edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    # DO_NOTHING for the reason given on the approval's `bill`.
    bill = models.ForeignKey(VendorBill, on_delete=models.DO_NOTHING)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    paid_date = models.DateField()
    amount_cents = models.BigIntegerField()
    method = models.TextField()
    # Set for a check and null for a bank transfer.
    check_number = models.BigIntegerField(null=True)
    # Set for a bank transfer and null for a check.
    reference = models.TextField(null=True)
    cash_account = models.ForeignKey(Account, on_delete=models.PROTECT)
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT)
    # The actor that paid it. `paid_by_id` is null exactly when the type is
    # `system`.
    paid_by_type = models.TextField()
    paid_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "vendor_payment"
        constraints = (
            # A bill is paid once.
            models.UniqueConstraint(
                fields=["company", "bill"], name="vendor_payment_bill_uniq"
            ),
            # A check number and a reference are used once on a cash account.
            # A null does not collide with a null.
            models.UniqueConstraint(
                fields=["company", "cash_account", "check_number"],
                name="vendor_payment_cash_account_check_number_uniq",
            ),
            models.UniqueConstraint(
                fields=["company", "cash_account", "reference"],
                name="vendor_payment_cash_account_reference_uniq",
            ),
            models.CheckConstraint(
                condition=Q(amount_cents__gt=0),
                name="vendor_payment_amount_cents_check",
            ),
            models.CheckConstraint(
                condition=Q(method__in=VENDOR_PAYMENT_METHODS),
                name="vendor_payment_method_check",
            ),
            models.CheckConstraint(
                condition=Q(paid_by_type__in=ACTOR_TYPES),
                name="vendor_payment_paid_by_type_check",
            ),
        )


class VendorBillDueDay(models.Model):
    """A due day a person gave a vendor's bill
    (docs/specs/w1-when-it-is-due.md). A bill may have several: the row
    recorded last stands, which is the one with the greatest id, and
    `ledger/due.py` is the one place that says so. A bill with none is due
    by the default terms. The bill's own row is never altered. Never
    edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    # DO_NOTHING for the reason given on the approval's `bill`.
    bill = models.ForeignKey(VendorBill, on_delete=models.DO_NOTHING)
    due_date = models.DateField()
    # The actor that recorded it. `recorded_by_id` is null exactly when the
    # type is `system`.
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "vendor_bill_due_day"
        constraints = (
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="vendor_bill_due_day_recorded_by_type_check",
            ),
        )


class BankAccount(models.Model):
    """One bank account, standing behind one cash account of the ledger.

    It opens on the ledger's first day with the cash the opening entry gave
    that account. Never edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    cash_account = models.ForeignKey(Account, on_delete=models.PROTECT)
    # 1 to 100 characters.
    name = models.TextField()
    opened_on = models.DateField()
    opening_balance_cents = models.BigIntegerField()

    class Meta:
        db_table = "bank_account"
        constraints = (
            # One bank account stands behind a cash account.
            models.UniqueConstraint(
                fields=["company", "cash_account"],
                name="bank_account_cash_account_uniq",
            ),
            models.CheckConstraint(
                condition=Q(opening_balance_cents__gte=0),
                name="bank_account_opening_balance_cents_check",
            ),
        )


class BankStatement(models.Model):
    """One month of one bank account, as the bank reports it: the balance
    it opened and closed with, and how many lines it has. Never edited or
    deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    bank_account = models.ForeignKey(BankAccount, on_delete=models.PROTECT)
    period = models.ForeignKey(Period, on_delete=models.PROTECT)
    opening_balance_cents = models.BigIntegerField()
    closing_balance_cents = models.BigIntegerField()
    line_count = models.IntegerField()

    class Meta:
        db_table = "bank_statement"
        constraints = (
            # An account has one statement for a month.
            models.UniqueConstraint(
                fields=["company", "bank_account", "period"],
                name="bank_statement_bank_account_period_uniq",
            ),
            models.CheckConstraint(
                condition=Q(opening_balance_cents__gte=0)
                & Q(closing_balance_cents__gte=0),
                name="bank_statement_balances_check",
            ),
            models.CheckConstraint(
                condition=Q(line_count__gte=0), name="bank_statement_line_count_check"
            ),
        )


class BankLine(models.Model):
    """One line of a bank statement: money that went into the account or out
    of it on a day, as the bank describes it. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    statement = models.ForeignKey(BankStatement, on_delete=models.PROTECT)
    # From 1, in the order the statement lists its lines.
    line_no = models.IntegerField()
    posted_date = models.DateField()
    kind = models.TextField()
    direction = models.TextField()
    amount_cents = models.BigIntegerField()
    # 1 to 100 characters.
    reference = models.TextField()
    # 1 to 200 characters.
    description = models.TextField()

    class Meta:
        db_table = "bank_line"
        constraints = (
            models.UniqueConstraint(
                fields=["statement", "line_no"], name="bank_line_statement_line_no_uniq"
            ),
            models.CheckConstraint(
                condition=Q(line_no__gte=1), name="bank_line_line_no_check"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=BANK_LINE_KINDS), name="bank_line_kind_check"
            ),
            models.CheckConstraint(
                condition=Q(direction__in=BANK_LINE_DIRECTIONS),
                name="bank_line_direction_check",
            ),
            models.CheckConstraint(
                condition=Q(amount_cents__gt=0), name="bank_line_amount_cents_check"
            ),
        )


class BankMatch(models.Model):
    """One journal line that a bank line accounts for. A bank line may
    account for many journal lines; a journal line is matched once. Never
    edited or deleted: a match cannot be undone."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    bank_line = models.ForeignKey(BankLine, on_delete=models.PROTECT)
    journal_line = models.ForeignKey(JournalLine, on_delete=models.PROTECT)

    class Meta:
        db_table = "bank_match"
        constraints = (
            # A journal line is matched once.
            models.UniqueConstraint(
                fields=["company", "journal_line"], name="bank_match_journal_line_uniq"
            ),
        )


class BankReconciliation(models.Model):
    """Someone found that a statement agrees with the books: the four
    figures of ledger rule 9 as they stood then, and who found it.

    A statement may be reconciled more than once; the latest row, by `id`,
    is the one that counts. Never edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    statement = models.ForeignKey(BankStatement, on_delete=models.PROTECT)
    # statement closing = ledger balance - deposits in transit
    #                     + outstanding payments
    statement_closing_cents = models.BigIntegerField()
    ledger_balance_cents = models.BigIntegerField()
    deposits_in_transit_cents = models.BigIntegerField()
    outstanding_payments_cents = models.BigIntegerField()
    # The actor that reconciled it. `reconciled_by_id` is null exactly when
    # the type is `system`.
    reconciled_by_type = models.TextField()
    reconciled_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "bank_reconciliation"
        constraints = (
            models.CheckConstraint(
                condition=Q(reconciled_by_type__in=ACTOR_TYPES),
                name="bank_reconciliation_reconciled_by_type_check",
            ),
        )


class Budget(models.Model):
    """An association adopted a budget for a fiscal year.

    The year is named by its first month: `first_month` is the first day of
    that month. `adopted_on` is the day the adoption counts from, the way
    `approved_on` is an approval's. A budget is a plan kept beside the
    books: it posts nothing. Never edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    first_month = models.DateField()
    adopted_on = models.DateField()
    # The actor that adopted it. `adopted_by_id` is null exactly when the
    # type is `system`.
    adopted_by_type = models.TextField()
    adopted_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "ledger_budget"
        constraints = (
            # An association adopts one budget for a fiscal year.
            models.UniqueConstraint(
                fields=["company", "association", "first_month"],
                name="ledger_budget_association_first_month_uniq",
            ),
            models.CheckConstraint(
                condition=Q(adopted_by_type__in=ACTOR_TYPES),
                name="ledger_budget_adopted_by_type_check",
            ),
        )


class BudgetLine(models.Model):
    """One account's amount for one month of a budget.

    `first_month` repeats the budget's own, which a composite foreign key
    requires, so that a check can keep `month` inside the budget's twelve
    months. `month` is the first day of the month the amount is for. Never
    edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    budget = models.ForeignKey(Budget, on_delete=models.PROTECT)
    first_month = models.DateField()
    account = models.ForeignKey(Account, on_delete=models.PROTECT)
    month = models.DateField()
    amount_cents = models.BigIntegerField()

    class Meta:
        db_table = "ledger_budget_line"
        constraints = (
            # A budget holds one amount for an account and a month.
            models.UniqueConstraint(
                fields=["company", "budget", "account", "month"],
                name="ledger_budget_line_budget_account_month_uniq",
            ),
            models.CheckConstraint(
                condition=Q(amount_cents__gte=0)
                & Q(amount_cents__lte=MAX_BUDGET_CENTS),
                name="ledger_budget_line_amount_cents_check",
            ),
        )


class FiscalYearClose(models.Model):
    """An association closed a fiscal year.

    The year is named by its first month: `first_month` is the first day of
    that month, and `last_day` the day before the same day one year later.
    `closing_entry` is the `year_end` entry that brought every revenue and
    expense account to zero as of `last_day`, against the fund balance
    account of the same fund; it is dated the day after `last_day`, and is
    null when the year had nothing to close. The row's `created_at` is when
    the year was closed. Years close in order, and a closed year never
    reopens. Never edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    first_month = models.DateField()
    last_day = models.DateField()
    closing_entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, null=True)
    # The actor that closed it. `closed_by_id` is null exactly when the type
    # is `system`.
    closed_by_type = models.TextField()
    closed_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "ledger_fiscal_year_close"
        constraints = (
            # An association closes a fiscal year once.
            models.UniqueConstraint(
                fields=["company", "association", "first_month"],
                name="ledger_fiscal_year_close_association_first_month_uniq",
            ),
            # An entry closes one year.
            models.UniqueConstraint(
                fields=["closing_entry"],
                condition=Q(closing_entry__isnull=False),
                name="ledger_fiscal_year_close_closing_entry_uniq",
            ),
            models.CheckConstraint(
                condition=Q(closed_by_type__in=ACTOR_TYPES),
                name="ledger_fiscal_year_close_closed_by_type_check",
            ),
        )

"""The general ledger: funds, a chart of accounts, monthly periods and the
journal.

Every table here carries company_id and is fenced by row-level security in
the migration that creates it. The same migration holds the ledger rules the
database enforces: the composite keys that keep a line inside one
association, the triggers that make an entry balance in every fund and keep
the lines it was posted with, and the grants and triggers that make posted
rows permanent.
"""

from django.db import models
from django.db.models import Q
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
]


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

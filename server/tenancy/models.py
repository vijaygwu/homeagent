"""Associations and the people, units and vendors that belong to them.

Every table here carries company_id and is fenced by row-level security in
the migration that creates it.
"""

from typing import TYPE_CHECKING, Any

from django.db import models
from django.db.models import F, Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser

ASSOCIATION_KINDS = ["hoa", "condo", "townhome"]
BOARD_TITLES = ["president", "vice_president", "treasurer", "secretary", "director"]
VENDOR_TRADES = [
    "landscaping",
    "pool",
    "roofing",
    "plumbing",
    "electrical",
    "hvac",
    "painting",
    "paving",
    "pest_control",
    "janitorial",
    "tree_service",
    "general_handyman",
]


# Django's field classes take type parameters only under the type checker.
if TYPE_CHECKING:
    _CharField = models.CharField[str, str]
else:
    _CharField = models.CharField


class FixedCharField(_CharField):
    """A fixed-width char(n) column, where CharField would make varchar(n)."""

    def db_type(self, connection: Any) -> str:
        return f"char({self.max_length})"


class Association(models.Model):
    """A community association managed by a company."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    name = models.TextField()
    kind = models.TextField()
    state = FixedCharField(max_length=2)
    fiscal_year_start_month = models.SmallIntegerField(db_default=1)

    class Meta:
        db_table = "association"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "name"], name="association_company_name_uniq"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=ASSOCIATION_KINDS), name="association_kind_check"
            ),
            models.CheckConstraint(
                condition=Q(state__regex=r"^[A-Z]{2}$"), name="association_state_check"
            ),
            models.CheckConstraint(
                condition=Q(fiscal_year_start_month__gte=1)
                & Q(fiscal_year_start_month__lte=12),
                name="association_fiscal_year_start_month_check",
            ),
        )


class Unit(models.Model):
    """A home or lot inside an association."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    label = models.TextField()
    street = models.TextField()
    city = models.TextField()
    postal_code = models.TextField()

    class Meta:
        db_table = "unit"
        constraints = (
            models.UniqueConstraint(
                fields=["association", "label"], name="unit_association_label_uniq"
            ),
        )


class Person(models.Model):
    """An owner, resident or board member. People do not sign in during M0."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    full_name = models.TextField()
    email = models.TextField(null=True)
    phone = models.TextField(null=True)

    class Meta:
        db_table = "person"


class Ownership(models.Model):
    """A person owning a unit for a span of dates."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date = models.DateField(null=True)

    class Meta:
        db_table = "ownership"
        constraints = (
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gt=F("start_date")),
                name="ownership_end_after_start",
            ),
        )


class Residency(models.Model):
    """A person living in a unit for a span of dates."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    start_date = models.DateField()
    end_date = models.DateField(null=True)

    class Meta:
        db_table = "residency"
        constraints = (
            models.CheckConstraint(
                condition=Q(end_date__isnull=True) | Q(end_date__gt=F("start_date")),
                name="residency_end_after_start",
            ),
        )


class BoardSeat(models.Model):
    """A person holding a board title in an association."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    title = models.TextField()
    start_date = models.DateField()
    end_date = models.DateField(null=True)

    class Meta:
        db_table = "board_seat"
        constraints = (
            models.CheckConstraint(
                condition=Q(title__in=BOARD_TITLES), name="board_seat_title_check"
            ),
            models.UniqueConstraint(
                fields=["association", "person"],
                condition=Q(end_date__isnull=True),
                name="board_seat_association_person_open_uniq",
            ),
        )


class Vendor(models.Model):
    """A contractor a company hires for its associations."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    name = models.TextField()
    trade = models.TextField()
    email = models.TextField(null=True)
    phone = models.TextField(null=True)
    is_active = models.BooleanField(db_default=True)

    class Meta:
        db_table = "vendor"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "name"], name="vendor_company_name_uniq"
            ),
            models.CheckConstraint(
                condition=Q(trade__in=VENDOR_TRADES), name="vendor_trade_check"
            ),
        )


class StaffAssignment(models.Model):
    """Records which staff user looks after which association.

    Recorded only: M0 does not limit a manager to assigned associations.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "staff_assignment"
        constraints = (
            models.UniqueConstraint(
                fields=["association", "staff_user"],
                name="staff_assignment_association_staff_user_uniq",
            ),
        )

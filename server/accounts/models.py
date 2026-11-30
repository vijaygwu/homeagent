"""The management company and its staff users."""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Lower, Now

STAFF_ROLES = ["admin", "manager", "accountant", "read_only"]


class Company(models.Model):
    """A management company: the unit every other row is fenced by."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    name = models.TextField()

    class Meta:
        db_table = "company"


class StaffUser(AbstractBaseUser):
    """A person who works for a management company and signs in.

    Rows are created only by accounts/bootstrap.py, which is why the manager
    has no create methods.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # Stored lowercase and unique across all companies.
    email = models.TextField()
    password = models.TextField()
    role = models.TextField()
    is_active = models.BooleanField(db_default=True)
    # What the person is called, as it is shown, in the one form
    # `shape_name` of accounts/names.py gives a name; null where none is
    # set. Only the command `set_staff_name` writes it.
    name = models.TextField(null=True)
    # The same name folded for comparing, by `fold_name` of that module:
    # null exactly where `name` is, and unique among the company's staff.
    # The checks and the index are the migration's, written in SQL.
    name_folded = models.TextField(null=True)

    objects = BaseUserManager["StaffUser"]()

    USERNAME_FIELD = "email"

    class Meta:
        db_table = "staff_user"
        constraints = (
            models.UniqueConstraint(fields=["email"], name="staff_user_email_uniq"),
            models.CheckConstraint(
                condition=Q(email=Lower("email")), name="staff_user_email_lower"
            ),
            models.CheckConstraint(
                condition=Q(role__in=STAFF_ROLES), name="staff_user_role_check"
            ),
        )

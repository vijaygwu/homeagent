"""What is on file for a vendor: a tax form, insurance certificates and
licenses (docs/specs/v2-vendor-records.md).

A tax form's row holds that a form is on file, the day it was received and
the classification the vendor gave. It has no other column: nothing in it
can hold a taxpayer number, or any part of one.

The three tables carry company_id and are fenced by row-level security in
the migration that creates them. The same migration holds what the
database itself enforces: a row is never changed or deleted, and names a
vendor of its own company. A newer form, certificate or license is a new
row, and `vendors/standing.py` says which row stands.

Two more tables, fenced and never changed as those are, came with
docs/specs/v3-insurance-required.md: what stands on a certificate beside
its days, and what the company requires of every vendor.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company
from audit.models import ACTOR_TYPES
from tenancy.models import Vendor
from vendors.fields import TextArrayField
from vendors.settings import TAX_CLASSIFICATIONS

# The two kinds of cover a certificate can be of, in the order a vendor's
# page lists them.
INSURANCE_KINDS = ("general_liability", "workers_compensation")
# The one kind that can be required, and that has amounts here.
LIABILITY = "general_liability"
# An amount of cover, required or on a certificate, is 1 to this many cents:
# a billion dollars.
MAX_COVER_CENTS = 100_000_000_000
# A certificate names at most this many others as insured.
MAX_ALSO_INSURED = 10
# A carrier and an issuer are 1 to this many characters.
MAX_NAME_LENGTH = 200
# A policy number and a license number are 1 to this many characters: ASCII
# letters and digits, and after the first also a space, a dot, a slash and
# a hyphen.
MAX_NUMBER_LENGTH = 40
NUMBER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9 ./-]{0,39}$"


class VendorTaxForm(models.Model):
    """A tax form a vendor gave: the day it was received and the
    classification on it. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    received_on = models.DateField()
    tax_classification = models.TextField()
    # The actor that recorded it. `recorded_by_id` is null exactly when the
    # type is `system`.
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "vendor_tax_form"
        constraints = (
            models.CheckConstraint(
                condition=Q(tax_classification__in=TAX_CLASSIFICATIONS),
                name="vendor_tax_form_classification_check",
            ),
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="vendor_tax_form_recorded_by_type_check",
            ),
        )


class VendorInsuranceCertificate(models.Model):
    """A certificate of insurance of a vendor. `expires_on` is the last day
    of the cover. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    kind = models.TextField()
    carrier = models.TextField()
    policy_number = models.TextField()
    expires_on = models.DateField()
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "vendor_insurance_certificate"
        constraints = (
            models.CheckConstraint(
                condition=Q(kind__in=INSURANCE_KINDS),
                name="vendor_insurance_certificate_kind_check",
            ),
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="vendor_insurance_certificate_recorded_by_type_check",
            ),
        )


class VendorLicense(models.Model):
    """A license of a vendor. `expires_on` is the last day of the license.
    Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    license_number = models.TextField()
    issued_by = models.TextField()
    expires_on = models.DateField()
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "vendor_license"
        constraints = (
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="vendor_license_recorded_by_type_check",
            ),
        )


def _cover_cents(field: str) -> Q:
    """An amount of cover that is null or in its range. The null is said in
    so many words, though a check that comes out null passes."""
    return Q(**{f"{field}__isnull": True}) | Q(
        **{f"{field}__gte": 1, f"{field}__lte": MAX_COVER_CENTS}
    )


class VendorInsuranceDetail(models.Model):
    """What stands on a certificate beside its kind, its carrier, its number
    and its last day. A certificate has at most one, written in the same
    call. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # The unique constraint below is its index.
    certificate = models.ForeignKey(
        VendorInsuranceCertificate, on_delete=models.PROTECT, db_index=False
    )
    # The first day of the cover. The command holds that it is not after
    # the certificate's last, and that workers' compensation has no amount.
    begins_on = models.DateField()
    each_occurrence_cents = models.BigIntegerField(null=True)
    total_cents = models.BigIntegerField(null=True)
    # The names as the certificate writes them.
    insured_name = models.TextField()
    also_insured = TextArrayField()
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "vendor_insurance_detail"
        constraints = (
            models.UniqueConstraint(
                fields=("certificate",), name="vendor_insurance_detail_certificate_uniq"
            ),
            models.CheckConstraint(
                condition=_cover_cents("each_occurrence_cents"),
                name="vendor_insurance_detail_each_check",
            ),
            models.CheckConstraint(
                condition=_cover_cents("total_cents"),
                name="vendor_insurance_detail_total_check",
            ),
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="vendor_insurance_detail_recorded_by_type_check",
            ),
        )


class LiabilityRequirement(models.Model):
    """What general liability insurance the company requires of every vendor.
    The row with the greatest id stands. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    certificate_required = models.BooleanField()
    # Null where no amount of that kind is asked.
    least_each_cents = models.BigIntegerField(null=True)
    least_total_cents = models.BigIntegerField(null=True)
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "liability_requirement"
        constraints = (
            models.CheckConstraint(
                condition=_cover_cents("least_each_cents"),
                name="liability_requirement_least_each_check",
            ),
            models.CheckConstraint(
                condition=_cover_cents("least_total_cents"),
                name="liability_requirement_least_total_check",
            ),
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="liability_requirement_recorded_by_type_check",
            ),
        )

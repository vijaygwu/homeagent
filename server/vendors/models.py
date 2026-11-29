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
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company
from audit.models import ACTOR_TYPES
from tenancy.models import Vendor
from vendors.settings import TAX_CLASSIFICATIONS

# The two kinds of cover a certificate can be of, in the order a vendor's
# page lists them.
INSURANCE_KINDS = ("general_liability", "workers_compensation")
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

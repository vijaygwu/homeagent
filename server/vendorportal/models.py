"""A vendor's login, the invites that lead to one, and the invoices a
vendor sent from its portal.

The first two tables carry company_id and are fenced by row-level security in the
migration that creates them. The same migration holds what the database
itself enforces: an invite is never changed or deleted, a login is never
deleted, a vendor has one login, and an email is the login of one vendor of
a company.

The other two are of docs/specs/m3-6-a-vendor-sends-an-invoice.md: what a
vendor sent, and that a person returned it. Both are fenced and append-only
for every role, by the app's second migration, which also holds the length
of each text, the size of an amount and that a submission names one
association, chosen or typed. A submission's status is not stored: the one
rule is `vendorportal/submissions.py`.
"""

import datetime
from uuid import UUID

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Lower, Now

from accounts.models import Company, StaffUser
from tenancy.models import Association, Vendor

# The name a vendor's sign-in is made and counted under starts with this.
# The staff sign-in refuses a name that starts with it, in its backend and
# in its view, and the owner's backend answers only for its own prefix, so
# that nothing typed on one side counts against another.
USERNAME_PREFIX = "vendor:"


def vendor_username(company_id: UUID, email: str) -> str:
    """The name the lockout counts a sign-in under: `vendor:`, the company's
    id as text and the email. A login is looked for in one company only, so
    one email at two companies is two names with two counts."""
    return f"{USERNAME_PREFIX}{company_id}:{email}"


# How long a link works, counted from the moment the invite is made.
INVITE_LIFETIME = datetime.timedelta(days=7)
# The ledger's own limit on an invoice's number, so that what was sent can
# be recorded.
MAX_NUMBER_LENGTH = 100
# How long the reason of a return may be, in characters.
MAX_REASON_LENGTH = 500
# How many invoices one login may send on one day of the database's date.
SUBMISSIONS_A_DAY = 20


class VendorPortalInvite(models.Model):
    """A staff member invited a vendor to set a password. Never edited or
    deleted. The link is not here: it is worked out from this row's id when a
    staff member takes it, and this row decides whether it still works."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    # The vendor's email on the day of the invite, trimmed and lowercase. It
    # becomes the login's email when the link is used, and the link works
    # only while it is still the vendor's.
    email = models.TextField()
    # Seven days after created_at: both come from one reading of the
    # database's clock, since one statement inserts the row.
    expires_at = models.DateTimeField(db_default=Now() + INVITE_LIFETIME)
    invited_by = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "vendor_portal_invite"
        constraints = (
            models.CheckConstraint(
                condition=Q(email=Lower("email")),
                name="vendor_portal_invite_email_lower",
            ),
        )


class VendorPortalUser(AbstractBaseUser):
    """A vendor's login to the vendor's portal: one per vendor of a company.

    Rows are created and changed only by vendorportal/logins.py, which is
    why the manager has no create methods.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    # Stored lowercase and unique within the company: sign-in is given the
    # company, so one email may be a login at several. Null for a login that
    # was shut before any link set a password.
    email = models.TextField(null=True)
    # The hash, or Django's unusable password.
    password = models.TextField()
    is_active = models.BooleanField(db_default=True)
    # The invite that set the current password; null while the login has no
    # password. That invite is spent.
    password_invite = models.ForeignKey(
        VendorPortalInvite, on_delete=models.PROTECT, null=True
    )
    # When set_vendor_portal_access last changed is_active, by the database's
    # clock. Every invite made before it is spent.
    access_changed_at = models.DateTimeField(null=True)

    objects = BaseUserManager["VendorPortalUser"]()

    USERNAME_FIELD = "email"

    class Meta:
        db_table = "vendor_portal_user"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "vendor"],
                name="vendor_portal_user_company_vendor_uniq",
            ),
            # Within the company, and not across companies: nothing a company
            # does may be blocked by, or tell of, a login somewhere else.
            models.UniqueConstraint(
                fields=["company", "email"],
                name="vendor_portal_user_company_email_uniq",
            ),
            models.CheckConstraint(
                condition=Q(email=Lower("email")),
                name="vendor_portal_user_email_lower",
            ),
        )

    def get_username(self) -> str:
        """The name the lockout counts this login under. Django's signal for
        a successful sign-in resets the count kept under this name, so it
        clears this login's count and no other: not the staff count of the
        same address, not an owner's, and not another company's."""
        return vendor_username(self.company_id, self.email or "")

    def clean(self) -> None:
        """Nothing. The base class writes get_username() back into the
        username field, which here would put the prefix into the email."""


class VendorSubmission(models.Model):
    """An invoice a vendor sent from its portal, as it typed it: a claim and
    no bill. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    login = models.ForeignKey(VendorPortalUser, on_delete=models.PROTECT)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT)
    # The association the vendor chose from its list, or the name it typed:
    # exactly one of the two is set.
    association = models.ForeignKey(Association, on_delete=models.PROTECT, null=True)
    other_association = models.TextField(null=True)
    invoice_number = models.TextField()
    invoice_date = models.DateField()
    amount_cents = models.BigIntegerField()
    description = models.TextField()
    # The database's date when it was sent. The limit of a day counts it.
    sent_on = models.DateField()

    class Meta:
        db_table = "vendor_submission"


class VendorSubmissionReturn(models.Model):
    """A person gave a submission back to its vendor, with a reason the
    vendor reads. A submission has one or none. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    submission = models.ForeignKey(VendorSubmission, on_delete=models.PROTECT)
    reason = models.TextField()
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "vendor_submission_return"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "submission"],
                name="vendor_submission_return_submission_uniq",
            ),
        )

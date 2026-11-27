"""An owner's login and the invites that lead to one.

Both tables carry company_id and are fenced by row-level security in the
migration that creates them. The same migration holds what the database
itself enforces: an invite is never changed or deleted, a login is never
deleted, a person has one login, and an email is the login of one person of
a company.
"""

import datetime
from uuid import UUID

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Lower, Now

from accounts.models import Company, StaffUser
from tenancy.models import Person

# The name an owner's sign-in is made and counted under starts with this.
# The staff sign-in refuses a name that starts with it, in its backend and
# in its view, so that nothing typed on one side counts against the other.
USERNAME_PREFIX = "portal:"


def portal_username(company_id: UUID, email: str) -> str:
    """The name the lockout counts a sign-in under: `portal:`, the company's
    id as text and the email. A login is looked for in one company only, so
    one email at two companies is two names with two counts."""
    return f"{USERNAME_PREFIX}{company_id}:{email}"


# How long a link works, counted from the moment the invite is made.
INVITE_LIFETIME = datetime.timedelta(days=7)


class PortalInvite(models.Model):
    """A staff member invited a person to set a password. Never edited or
    deleted. The link is not here: it is worked out from this row's id when a
    staff member takes it, and this row decides whether it still works."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    # The person's email on the day of the invite, lowercase. It becomes the
    # login's email when the link is used.
    email = models.TextField()
    # Seven days after created_at: both come from one reading of the
    # database's clock, since one statement inserts the row.
    expires_at = models.DateTimeField(db_default=Now() + INVITE_LIFETIME)
    invited_by = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "portal_invite"
        constraints = (
            models.CheckConstraint(
                condition=Q(email=Lower("email")), name="portal_invite_email_lower"
            ),
        )


class PortalUser(AbstractBaseUser):
    """A person's login to the owner portal: one per person, across all of
    that person's units and associations in one company.

    Rows are created and changed only by portal/logins.py, which is why the
    manager has no create methods.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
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
        PortalInvite, on_delete=models.PROTECT, null=True
    )
    # When set_portal_access last changed is_active, by the database's clock.
    # Every invite made before it is spent.
    access_changed_at = models.DateTimeField(null=True)

    objects = BaseUserManager["PortalUser"]()

    USERNAME_FIELD = "email"

    class Meta:
        db_table = "portal_user"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "person"], name="portal_user_company_person_uniq"
            ),
            # Within the company, and not across companies: nothing a company
            # does may be blocked by, or tell of, a login somewhere else.
            models.UniqueConstraint(
                fields=["company", "email"], name="portal_user_company_email_uniq"
            ),
            models.CheckConstraint(
                condition=Q(email=Lower("email")), name="portal_user_email_lower"
            ),
        )

    def get_username(self) -> str:
        """The name the lockout counts this login under. Django's signal for
        a successful sign-in resets the count kept under this name, so it
        clears this login's count and no other: not the staff count of the
        same address, and not another company's."""
        return portal_username(self.company_id, self.email or "")

    def clean(self) -> None:
        """Nothing. The base class writes get_username() back into the
        username field, which here would put the prefix into the email."""

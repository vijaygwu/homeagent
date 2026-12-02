"""The authentication backend for staff sign-in."""

from typing import Any
from uuid import UUID

from django.db import connection
from django.http import HttpRequest

from accounts.models import StaffUser
from tenancy.context import set_company


class StaffBackend:
    """Finds a staff user by email across companies, then fences to theirs.

    The lookup goes through the owner-owned staff_lookup function, because
    the company is not known until the user is found and the app role sees
    no staff_user rows without it.
    """

    def authenticate(
        self,
        request: HttpRequest | None,
        username: str | None = None,
        password: str | None = None,
        **kwargs: Any,
    ) -> StaffUser | None:
        if username is None or password is None:
            return None
        # A name that starts with `portal:` is an owner's, and the portal's
        # backend answers for it. Refused before any lookup or hashing, so
        # that this backend does nothing at all for the other kind of name.
        if username.startswith("portal:"):
            return None
        # A name that starts with `vendor:` is a vendor's, and the vendor
        # portal's backend answers for it. Refused the same way.
        if username.startswith("vendor:"):
            return None
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, company_id FROM staff_lookup(%s)", [username])
            row = cursor.fetchone()
        if row is None:
            # Hash anyway, so an unknown email takes as long as a wrong password.
            StaffUser().set_password(password)
            return None
        user_id, company_id = row
        set_company(company_id)
        user = StaffUser.objects.get(pk=user_id)
        return user if user.check_password(password) else None

    def get_user(self, user_id: UUID) -> StaffUser | None:
        return StaffUser.objects.filter(pk=user_id).first()

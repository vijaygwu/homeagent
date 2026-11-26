"""The authentication backend for an owner's sign-in."""

from typing import Any
from uuid import UUID

from django.http import HttpRequest

from portal.models import USERNAME_PREFIX, PortalUser
from tenancy.context import set_company


def company_and_email(username: str) -> tuple[UUID, str] | None:
    """The company and the email a sign-in name is made of, or None for a
    name that is not `portal:<company id>:<email>` with the id written as
    the database writes one. The name is what the lockout counts under, so a
    second spelling of one id must not be a second name for one login."""
    if not username.startswith(USERNAME_PREFIX):
        return None
    company_text, colon, email = username.removeprefix(USERNAME_PREFIX).partition(":")
    if not colon:
        return None
    try:
        company_id = UUID(company_text)
    except ValueError:
        return None
    if str(company_id) != company_text:
        return None
    return company_id, email


class PortalBackend:
    """Signs an owner in to one company's portal.

    It handles only a name that starts with `portal:`, which is what the
    portal's sign-in passes and what the lockout counts under; the staff
    backend handles only a name that does not. The name gives the company,
    so the backend fences to that company first and then looks for the
    login among that company's logins, through the fence. Nothing here reads
    across companies, and no function of the database does it either.
    """

    def authenticate(
        self,
        request: HttpRequest | None,
        username: str | None = None,
        password: str | None = None,
        **kwargs: Any,
    ) -> PortalUser | None:
        if (
            username is None
            or password is None
            or not username.startswith(USERNAME_PREFIX)
        ):
            return None
        named = company_and_email(username)
        user = None
        if named is not None:
            company_id, email = named
            set_company(company_id)
            # A company that does not exist has no login, and neither has
            # the fence for it: both find nothing here.
            user = PortalUser.objects.filter(email=email, is_active=True).first()
        if user is None:
            # Hash anyway, so that every refusal takes as long as a wrong
            # password: an unknown email, a login that is off, a company
            # that does not exist.
            PortalUser().set_password(password)
            set_company(None)
            return None
        # A login with no usable password answers as a wrong password does,
        # and Django hashes once for it as well. A refusal leaves the request
        # fenced to no company, as it was.
        if user.check_password(password):
            return user
        set_company(None)
        return None

    def get_user(self, user_id: UUID) -> PortalUser | None:
        return PortalUser.objects.filter(pk=user_id).first()

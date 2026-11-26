"""The auth class on every endpoint an owner calls signed in."""

from django.http import HttpRequest
from ninja.security import APIKeyCookie

from portal.models import PortalUser
from tenancy.context import set_company


class PortalRequest(HttpRequest):
    """A request that PortalSessionAuth has accepted."""

    auth: PortalUser


class PortalSessionAuth(APIKeyCookie):
    """Accepts a signed-in owner's session and fences the request to its
    company: StaffSessionAuth for the other model.

    Staff and owners share the session cookie, and a browser holds one
    session at a time. This class accepts only a session whose user is an
    owner's login, and StaffSessionAuth only one whose user is a staff user,
    so neither kind of session opens the other kind's endpoints. CSRF
    checking is left on.
    """

    param_name = "sessionid"

    def authenticate(self, request: HttpRequest, key: str | None) -> PortalUser | None:
        company_id = request.session.get("company_id")
        if not company_id:
            return None
        set_company(company_id)
        # Only now read request.user. Read any earlier, the lookup runs with no
        # company set, finds nothing, and the request stays anonymous.
        # Declared as any object: the stubs say request.user is a staff user,
        # and it is whatever the backend named in the session loaded.
        user: object = request.user
        if (
            isinstance(user, PortalUser)
            and user.is_active
            and str(user.company_id) == company_id
        ):
            return user
        return None

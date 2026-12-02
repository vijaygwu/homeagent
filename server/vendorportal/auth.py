"""The auth class on every endpoint a vendor calls signed in."""

from django.http import HttpRequest
from ninja.security import APIKeyCookie

from tenancy.context import set_company
from vendorportal.models import VendorPortalUser


class VendorRequest(HttpRequest):
    """A request that VendorSessionAuth has accepted."""

    auth: VendorPortalUser


class VendorSessionAuth(APIKeyCookie):
    """Accepts a signed-in vendor's session and fences the request to its
    company: PortalSessionAuth for the other model.

    Staff, owners and vendors share the session cookie, and a browser holds
    one session at a time. This class accepts only a session whose user is a
    vendor's login, PortalSessionAuth only one whose user is an owner's, and
    StaffSessionAuth only one whose user is a staff user, so no kind of
    session opens another kind's endpoints. Whether the vendor is marked
    active is not read: a vendor's access is its login's alone. CSRF
    checking is left on.
    """

    param_name = "sessionid"

    def authenticate(
        self, request: HttpRequest, key: str | None
    ) -> VendorPortalUser | None:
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
            isinstance(user, VendorPortalUser)
            and user.is_active
            and str(user.company_id) == company_id
        ):
            return user
        return None

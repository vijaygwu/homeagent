"""The auth class on every signed-in endpoint."""

from django.http import HttpRequest
from ninja.security import APIKeyCookie

from accounts.models import StaffUser
from tenancy.context import set_company


class StaffRequest(HttpRequest):
    """A request that StaffSessionAuth has accepted."""

    auth: StaffUser


class StaffSessionAuth(APIKeyCookie):
    """Accepts a signed-in staff session and fences the request to its company.

    Ninja runs this inside the request transaction, which is the only place a
    transaction-local setting can be made. CSRF checking is left on.
    """

    param_name = "sessionid"

    def authenticate(self, request: HttpRequest, key: str | None) -> StaffUser | None:
        company_id = request.session.get("company_id")
        if not company_id:
            return None
        set_company(company_id)
        # Only now read request.user. Read any earlier, the lookup runs with no
        # company set, finds nothing, and the request stays anonymous.
        user = request.user
        if (
            isinstance(user, StaffUser)
            and user.is_active
            and str(user.company_id) == company_id
        ):
            return user
        return None

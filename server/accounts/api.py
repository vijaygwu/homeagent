"""Sign-in, sign-out and the signed-in user."""

from typing import Any, Literal
from uuid import UUID

from django.contrib.auth import authenticate, login, logout
from django.http import HttpRequest
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from ninja import Router, Schema, Status
from ninja.decorators import decorate_view

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from tenancy.context import set_company

router = Router()


class LoginIn(Schema):
    email: str
    password: str


class CompanyOut(Schema):
    id: UUID
    name: str


class StaffUserOut(Schema):
    id: UUID
    email: str
    role: Literal["admin", "manager", "accountant", "read_only"]
    company: CompanyOut


class ErrorOut(Schema):
    error: str


def _staff_user_out(user: StaffUser) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "role": user.role,
        "company": {"id": user.company_id, "name": user.company.name},
    }


@router.get("/auth/csrf", response={204: None})
@decorate_view(ensure_csrf_cookie)
def csrf(request: HttpRequest) -> Status[None]:
    """Set the csrftoken cookie that every non-GET request must echo back."""
    return Status(204, None)


@router.post("/auth/login", response={200: StaffUserOut, 401: ErrorOut, 403: ErrorOut})
@decorate_view(csrf_protect)
def login_view(request: HttpRequest, body: LoginIn) -> Status[dict[str, Any]]:
    """Sign a staff user in with email and password."""
    set_company(None)
    # Normalized here so a differently capitalized address cannot get its own
    # lockout counter.
    email = body.email.strip().lower()
    # A name that starts with `portal:` is the name an owner's sign-in is
    # counted under. Refused here, once trimmed and lowercased and before
    # authenticate() is called, so that nothing typed on the staff page,
    # however it is typed, counts against an owner's login or reads its lock.
    if email.startswith("portal:"):
        return Status(401, {"error": "invalid_credentials"})
    user = authenticate(request, username=email, password=body.password)
    if getattr(request, "axes_locked_out", False):
        return Status(403, {"error": "locked"})
    if not isinstance(user, StaffUser):
        return Status(401, {"error": "invalid_credentials"})
    login(request, user)
    request.session["company_id"] = str(user.company_id)
    return Status(200, _staff_user_out(user))


@router.post("/auth/logout", auth=StaffSessionAuth(), response={204: None})
def logout_view(request: StaffRequest) -> Status[None]:
    """End the session."""
    logout(request)
    return Status(204, None)


@router.get("/me", auth=StaffSessionAuth(), response=StaffUserOut)
def me(request: StaffRequest) -> dict[str, Any]:
    """The signed-in staff user and their company."""
    return _staff_user_out(request.auth)

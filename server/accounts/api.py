"""Sign-in, sign-out, the signed-in user, and the company's staff.

A person is sent with a label (docs/specs/n1-names-and-records.md): the
name where one is set and the email where none is, by the one rule,
`staff_label` of audit/api.py, reached through that module at the time a
reading is asked. The email is sent beside it here, where a login is the
subject: it is what the person signs in with.
"""

from typing import Any, Literal
from uuid import UUID

from django.contrib.auth import authenticate, login, logout
from django.http import HttpRequest
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from ninja import Router, Schema, Status
from ninja.decorators import decorate_view

from accounts.auth import StaffRequest, StaffSessionAuth
from accounts.models import StaffUser
from audit import api as audit_api
from tenancy.context import set_company

router = Router()

StaffRole = Literal["admin", "manager", "accountant", "read_only"]


class LoginIn(Schema):
    email: str
    password: str


class CompanyOut(Schema):
    id: UUID
    name: str


class StaffUserOut(Schema):
    id: UUID
    email: str
    # What the person is called, or null where no name is set.
    name: str | None
    # The name where one is set, and the email where none is.
    label: str
    role: StaffRole
    company: CompanyOut


class StaffMemberOut(Schema):
    """One of the company's staff who can sign in."""

    id: UUID
    email: str
    name: str | None
    label: str
    role: StaffRole


class StaffListOut(Schema):
    # The staff members who can sign in, by label in lower case and then by
    # email.
    items: list[StaffMemberOut]


class ErrorOut(Schema):
    error: str


def _staff_user_out(user: StaffUser) -> dict[str, Any]:
    return {
        "id": user.id,
        "email": user.email,
        "name": user.name,
        "label": audit_api.staff_label(user.name, user.email),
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
    # A name that starts with `vendor:` is the name a vendor's sign-in is
    # counted under, and is refused the same way, for the same reason.
    if email.startswith("vendor:"):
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


def staff_members() -> list[dict[str, Any]]:
    """The staff members of the company who can sign in, each with the
    label the one rule gives, by label in lower case and then by email.
    The rows are read with one statement inside the company's fence, in no
    order: the order comes of the labels the rule gave, and no statement
    sorts by a name."""
    rows = (
        StaffUser.objects.filter(is_active=True)
        .order_by()
        .values_list("id", "email", "name", "role")
    )
    labelled = [
        (audit_api.staff_label(name, email), email, name, role, staff_id)
        for staff_id, email, name, role in rows
    ]
    labelled.sort(key=lambda member: (member[0].lower(), member[1]))
    return [
        {"id": staff_id, "email": email, "name": name, "label": label, "role": role}
        for label, email, name, role, staff_id in labelled
    ]


@router.get("/staff", auth=StaffSessionAuth(), response=StaffListOut)
def list_staff(request: StaffRequest) -> dict[str, Any]:
    """The company's staff who can sign in, for the Staff page. It needs a
    staff session and no role, as GET /api/me does, and it writes
    nothing. It is not paged: a company has tens of staff."""
    return {"items": staff_members()}

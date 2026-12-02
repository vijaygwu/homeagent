"""The vendor portal's endpoints: for staff, the state of one vendor's
access and the taking of an invite's link; for anyone, what a link is for,
setting a password with it, and signing in to one company's vendor portal;
for a signed-in vendor, who it is and where each of its own invoices stands.

A staff session opens the first two and no other of these; a vendor's
session opens the last three and no other endpoint of the server. Every
answer of an endpoint under `/api/vendor-portal/` and of the taking of a
link, a refusal included, is marked not to be stored.

The sibling of `portal/api.py`, the owner's, and it imports nothing of it:
what it needs of that file's small things it writes as its own, and every
class here that a schema is made from has a name no other class of the
server has.
"""

import datetime
from collections.abc import Sequence
from typing import Any, Literal
from uuid import UUID

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import is_password_usable
from django.db import connection
from django.http import HttpRequest
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from ninja import Field, Query, Router, Schema, Status
from ninja.decorators import decorate_view
from ninja.errors import ValidationError

from accounts.api import CompanyOut, ErrorOut
from accounts.auth import StaffRequest, StaffSessionAuth
from actions.registry import ADMIN_MANAGER
from audit.api import iso_utc
from ledger.api import MAX_SAFE_CENTS, DetailOut, largest_magnitude
from tenancy.context import set_company
from vendorportal import invoices, logins
from vendorportal.auth import VendorRequest, VendorSessionAuth
from vendorportal.models import VendorPortalUser, vendor_username

router = Router()

_NOT_FOUND = {"detail": "not found"}
_TOO_LARGE = {"detail": "figure too large"}
_INVALID_CREDENTIALS = {"error": "invalid_credentials"}
# The backend a session of a vendor is opened under: its path as
# AUTHENTICATION_BACKENDS in the settings lists it.
_VENDOR_BACKEND = "vendorportal.backends.VendorBackend"
# An email longer than this is no login's: a vendor's email is at most this
# long. It is refused before it is made part of a name the lockout counts
# under, which has room for 255 characters and would be cut short.
MAX_EMAIL_LENGTH = 200
# Nor is one that holds this character: the database stores no text with it,
# so the name could be neither looked for nor counted under.
NUL = "\x00"

# `never_cache` is applied to each of the operations named above through
# `decorate_view`, which wraps the whole operation: the answer of the
# session check, of the CSRF check and of the validation of the request
# passes through it as a success does. It writes a `Cache-Control` header
# that says `no-store`, among other things that say the same.
# `decorate_view` wraps with its arguments in the order they are given, so
# the last one named is the outermost. Where an operation has `csrf_protect`
# as well, `never_cache` is named after it and is the outer of the two: the
# 403 of a missing CSRF token passes through it and carries the header.


def _bad_cursor(exc: ValueError) -> ValidationError:
    return ValidationError(
        [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
    )


# --- For staff: one vendor's access ------------------------------------------------

VendorPortalState = Literal["none", "invited", "active", "disabled"]


class VendorPortalAccessInviteOut(Schema):
    id: UUID
    # ISO 8601 in UTC with six microsecond digits.
    expires_at: str
    # `reset` when using the link replaces a password; `new` otherwise.
    kind: Literal["new", "reset"]


class VendorPortalAccessOut(Schema):
    # `disabled` for a login that is off; `active` for a login that is on
    # and has a password; `invited` for a vendor with a usable invite and no
    # password; `none` otherwise, also for an invite that a change of the
    # vendor's address has spent.
    portal: VendorPortalState
    # When the vendor's access was last shut or opened; null if never.
    access_changed_at: str | None
    # The vendor's newest invite, usable or spent; null when there has been
    # none.
    last_invite_id: UUID | None
    # The vendor's usable invite, if there is one, also beside `active`.
    invite: VendorPortalAccessInviteOut | None
    # The address the vendor signs in with, where `portal` is `active`;
    # null otherwise.
    login_email: str | None


# One statement gives the vendor's login, its usable invite and its newest
# invite, so the answer is one moment of the database. A vendor has at most
# one login and at most one usable invite, so neither join adds a row.
# Whether the vendor is marked active is not read.
_ACCESS_SQL = f"""
SELECT l.id, l.is_active, l.password, l.access_changed_at, l.email,
       i.id, i.expires_at,
       (SELECT newest.id FROM vendor_portal_invite newest
        WHERE newest.vendor_id = v.id
        ORDER BY newest.created_at DESC, newest.id DESC LIMIT 1)
FROM vendor v
LEFT JOIN vendor_portal_user l ON l.vendor_id = v.id
LEFT JOIN vendor_portal_invite i ON i.vendor_id = v.id AND {logins.USABLE_INVITE_SQL}
WHERE v.id = %s
"""


def _access_out(row: Sequence[Any]) -> dict[str, Any]:
    """The row of the statement above as the answer. The password's hash is
    read here to ask Django whether it is usable, and goes no further."""
    (
        login_id,
        is_active,
        password,
        access_changed_at,
        login_email,
        invite_id,
        expires_at,
        last_invite_id,
    ) = row
    has_password = login_id is not None and is_password_usable(password)
    state: VendorPortalState
    if login_id is not None and not is_active:
        state = "disabled"
    elif has_password:
        state = "active"
    elif invite_id is not None:
        state = "invited"
    else:
        state = "none"
    invite = None
    if invite_id is not None:
        invite = {
            "id": invite_id,
            "expires_at": iso_utc(expires_at),
            # Not stored: what the invite is for at this moment.
            "kind": "reset" if has_password else "new",
        }
    return {
        "portal": state,
        "access_changed_at": (
            None if access_changed_at is None else iso_utc(access_changed_at)
        ),
        "last_invite_id": last_invite_id,
        "invite": invite,
        "login_email": login_email if state == "active" else None,
    }


@router.get(
    "/vendors/{vendor_id}/portal",
    auth=StaffSessionAuth(),
    response={200: VendorPortalAccessOut, 404: DetailOut},
)
def vendor_portal_access(
    request: StaffRequest, vendor_id: UUID
) -> Status[dict[str, Any]]:
    """The state of one vendor's access to the vendor's portal: whether it
    has a login, whether a link waits to be used, and the address it signs
    in with. It reads, and writes nothing."""
    with connection.cursor() as cursor:
        cursor.execute(_ACCESS_SQL, [vendor_id])
        row = cursor.fetchone()
    # No vendor: it is not this company's, or does not exist.
    if row is None:
        return Status(404, _NOT_FOUND)
    return Status(200, _access_out(row))


# --- For staff: taking a link ----------------------------------------------------


class VendorPortalLinkOut(Schema):
    # The page's origin is not known here: the path, with the token after `#`.
    path: str


@router.post(
    "/vendor-invites/{invite_id}/link",
    auth=StaffSessionAuth(),
    response={200: VendorPortalLinkOut, 403: DetailOut, 404: DetailOut},
)
@decorate_view(never_cache)
def take_vendor_invite_link(
    request: StaffRequest, invite_id: UUID
) -> Status[dict[str, Any]]:
    """Take the link of a usable invite, to hand to the vendor. A POST,
    because each taking is recorded in the audit log under the staff
    member's name."""
    # Decided before the invite is looked at, so that the answer says nothing
    # about the invite to a role that may not have its link.
    if request.auth.role not in ADMIN_MANAGER:
        return Status(403, {"detail": "forbidden"})
    path = logins.take_link(request.auth, invite_id)
    if path is None:
        return Status(404, _NOT_FOUND)
    return Status(200, {"path": path})


# --- For anyone: a link, a password, signing in -----------------------------------


class VendorPortalTokenIn(Schema):
    token: str


class VendorPortalActivateIn(Schema):
    token: str
    password: str


class VendorPortalLoginIn(Schema):
    # The company whose sign-in address the request comes from.
    company_id: UUID
    email: str
    password: str


class VendorPortalInviteDetailsOut(Schema):
    # The vendor's name and the invite's address.
    name: str
    email: str


class VendorPortalVendorOut(Schema):
    # No id: no screen of the vendor's needs one, and an id carries the
    # moment the company first recorded the vendor.
    name: str


class VendorPortalMeOut(Schema):
    vendor: VendorPortalVendorOut
    email: str
    company: CompanyOut


class VendorPortalWeakPasswordOut(Schema):
    error: Literal["weak_password"]
    # What the password validators said, one sentence each.
    messages: list[str]


def _me_out(user: VendorPortalUser) -> dict[str, Any]:
    return {
        "vendor": {"name": user.vendor.name},
        "email": user.email,
        "company": {"id": user.company_id, "name": user.company.name},
    }


def _sign_in(request: HttpRequest, user: VendorPortalUser) -> None:
    """Open a session for a vendor's login. Django ends a session that
    belonged to another user, so a browser that was signed in as staff or as
    an owner is signed in as the vendor and nothing else."""
    # login() takes any user object with a key and a password hash. The type
    # checker's stubs know one user model, the staff one, so the login is
    # handed over as an object of no declared type.
    vendor: Any = user
    login(request, vendor, backend=_VENDOR_BACKEND)
    request.session["company_id"] = str(user.company_id)


@router.post(
    "/vendor-portal/invite",
    response={200: VendorPortalInviteDetailsOut, 404: DetailOut},
)
@decorate_view(csrf_protect, never_cache)
def vendor_invite_details(
    request: HttpRequest, body: VendorPortalTokenIn
) -> Status[dict[str, Any]]:
    """Whose password a link sets, for a link that still works."""
    set_company(None)
    try:
        company_id, invite_id = logins.read_token(body.token)
        name, email = logins.invite_details(company_id, invite_id)
    except logins.LinkNotFound:
        return Status(404, _NOT_FOUND)
    return Status(200, {"name": name, "email": email})


@router.post(
    "/vendor-portal/activate",
    response={
        200: VendorPortalMeOut,
        400: VendorPortalWeakPasswordOut,
        404: DetailOut,
        409: ErrorOut,
    },
)
@decorate_view(csrf_protect, never_cache)
def vendor_activate(
    request: HttpRequest, body: VendorPortalActivateIn
) -> Status[dict[str, Any]]:
    """Set a password with a link, and sign its vendor in, whoever the
    browser was signed in as before."""
    set_company(None)
    try:
        company_id, invite_id = logins.read_token(body.token)
        user = logins.set_password(company_id, invite_id, body.password)
    except logins.LinkNotFound:
        return Status(404, _NOT_FOUND)
    except logins.WeakPassword as exc:
        return Status(400, {"error": "weak_password", "messages": exc.messages})
    except logins.EmailInUse:
        return Status(409, {"error": "email_in_use"})
    _sign_in(request, user)
    return Status(200, _me_out(user))


@router.post(
    "/vendor-portal/login",
    response={200: VendorPortalMeOut, 401: ErrorOut, 403: ErrorOut},
)
@decorate_view(csrf_protect, never_cache)
def vendor_login(
    request: HttpRequest, body: VendorPortalLoginIn
) -> Status[dict[str, Any]]:
    """Sign a vendor in to one company's vendor portal, with email and
    password."""
    set_company(None)
    # Normalized here so a differently capitalized address cannot get its own
    # lockout counter.
    email = body.email.strip().lower()
    if len(email) > MAX_EMAIL_LENGTH or NUL in email:
        return Status(401, _INVALID_CREDENTIALS)
    # The name says which company and which email, and nothing else is
    # looked at: the lockout counts under it, apart from staff, apart from
    # owners and apart for each company, and the vendor's backend finds the
    # login through that company's fence. The id is written as the database
    # writes one, so that one company is one name however its id was sent.
    # Declared as any object: the stubs say authenticate() returns a staff
    # user, and it returns whatever the backend that answered found.
    user: object = authenticate(
        request,
        username=vendor_username(body.company_id, email),
        password=body.password,
    )
    if getattr(request, "axes_locked_out", False):
        return Status(403, {"error": "locked"})
    if not isinstance(user, VendorPortalUser):
        return Status(401, _INVALID_CREDENTIALS)
    _sign_in(request, user)
    return Status(200, _me_out(user))


# --- For a signed-in vendor ---------------------------------------------------------


@router.post("/vendor-portal/logout", auth=VendorSessionAuth(), response={204: None})
@decorate_view(never_cache)
def vendor_logout(request: VendorRequest) -> Status[None]:
    """End the vendor's session."""
    logout(request)
    return Status(204, None)


@router.get("/vendor-portal/me", auth=VendorSessionAuth(), response=VendorPortalMeOut)
@decorate_view(never_cache)
def vendor_me(request: VendorRequest) -> dict[str, Any]:
    """The signed-in vendor and the management company it works for."""
    return _me_out(request.auth)


class VendorPortalInvoiceParams(Schema):
    # `waiting` for the bills that are received or approved and not paid,
    # `paid` for the paid ones; absent means every bill.
    status: invoices.InvoiceFilter | None = None
    cursor: str | None = None
    limit: int = Field(50, ge=1, le=200)


class VendorPortalPaymentOut(Schema):
    paid_date: datetime.date
    # As the payment's row holds it.
    method: Literal["check", "ach"]
    # A check's number, and a transfer's reference: each null for the other.
    check_number: int | None
    reference: str | None


class VendorPortalInvoiceOut(Schema):
    # The association the invoice was billed to.
    association_name: str
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int
    # `received` for a bill that stands in the books and is not approved.
    status: invoices.InvoiceStatus
    # The day the approval counts from; null where the bill has none.
    approved_on: datetime.date | None
    # Null where the bill is not paid.
    payment: VendorPortalPaymentOut | None


class VendorPortalCountOut(Schema):
    count: int
    cents: int


class VendorPortalSummaryOut(Schema):
    # Of all the vendor's bills, whatever `status` asks for.
    received: VendorPortalCountOut
    approved: VendorPortalCountOut
    paid: VendorPortalCountOut
    # The days from invoice to payment over the paid bills, on average, a
    # half going up; null where none is paid.
    days_to_pay: int | None


class VendorPortalInvoicePage(Schema):
    summary: VendorPortalSummaryOut
    items: list[VendorPortalInvoiceOut]
    next_cursor: str | None


@router.get(
    "/vendor-portal/invoices",
    auth=VendorSessionAuth(),
    response={200: VendorPortalInvoicePage, 500: DetailOut},
)
@decorate_view(never_cache)
def vendor_invoices(
    request: VendorRequest, params: Query[VendorPortalInvoiceParams]
) -> Status[dict[str, Any]]:
    """Where each of the signed-in vendor's invoices stands: its bills in
    every association of the company, the later invoice day first, a page
    at a time, and the sums of all of them by state. The vendor is the
    session's, and nothing a request says names another. It reads, and
    writes nothing."""
    after = None
    if params.cursor:
        try:
            after = invoices.place_of(params.cursor)
        except ValueError as exc:
            raise _bad_cursor(exc) from exc
    body, next_place = invoices.invoices(
        request.auth.vendor_id, params.status, after, params.limit
    )
    # Not sent: a browser would read a figure this large inexactly.
    if largest_magnitude(body) > MAX_SAFE_CENTS:
        return Status(500, _TOO_LARGE)
    body["next_cursor"] = None if next_place is None else invoices.cursor_of(next_place)
    return Status(200, body)

"""The vendor portal's endpoints: for staff, the state of one vendor's
access and the taking of an invite's link; for anyone, what a link is for,
setting a password with it, and signing in to one company's vendor portal;
for a signed-in vendor, who it is, where each of its own invoices stands,
and sending one; and for staff, the invoices vendors sent
(docs/specs/m3-6-a-vendor-sends-an-invoice.md).

A staff session opens those for staff and no other of these; a vendor's
session opens those of a signed-in vendor and no other endpoint of the
server. Every
answer of an endpoint under `/api/vendor-portal/` and of the taking of a
link, a refusal included, is marked not to be stored.

The sibling of `portal/api.py`, the owner's, and it imports nothing of it:
what it needs of that file's small things it writes as its own, and every
class here that a schema is made from has a name no other class of the
server has.
"""

import datetime
from collections.abc import Sequence
from typing import Annotated, Any, Literal, Self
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
from pydantic import AfterValidator, ConfigDict, StringConstraints, model_validator
from pydantic_core import PydanticCustomError

from accounts.api import CompanyOut, ErrorOut
from accounts.auth import StaffRequest, StaffSessionAuth
from actions.registry import ADMIN_MANAGER, IsoDate
from agents import checks
from agents.models import InvoiceCoding

# A staff member's label is read through this module at the time a reading
# is asked (name rule 2).
from audit import api as audit_api
from audit.api import iso_utc
from ledger.api import (
    MAX_SAFE_CENTS,
    DetailOut,
    VendorStandingOut,
    largest_magnitude,
    standing_out,
)
from ledger.models import VendorBill
from ledger.types import PositiveCents
from tenancy.context import set_company
from vendorportal import invoices, logins, submissions
from vendorportal.auth import VendorRequest, VendorSessionAuth
from vendorportal.models import (
    MAX_NUMBER_LENGTH,
    VendorPortalUser,
    VendorSubmission,
    VendorSubmissionReturn,
    vendor_username,
)
from vendorportal.submitting import submit
from vendors import standing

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


# --- For a signed-in vendor: sending an invoice --------------------------------------

# What a vendor's list of what it sent holds at most, with no cursor.
SUBMISSIONS_SHOWN = 100


def _no_nul(value: str) -> str:
    """The database cannot take a NUL character in a text."""
    if NUL in value:
        raise PydanticCustomError("nul_character", "must not hold a NUL character")
    return value


SubmittedText = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(_no_nul),
]


class VendorPortalSubmissionFormOut(Schema):
    # False for a vendor the company has marked inactive: the page then
    # offers no form.
    can_send: bool
    # The names of the associations it has a bill of, in the order of their
    # names. No id of one is sent: an id carries the moment its row was
    # written.
    associations: list[str]


class VendorPortalSubmissionIn(Schema):
    model_config = ConfigDict(extra="forbid")

    # Made by the page for one press. The same press sent twice sends one.
    press_id: UUID
    # Exactly one of the two: a name chosen from the list, or one typed.
    association_name: SubmittedText | None = None
    other_association: SubmittedText | None = None
    invoice_number: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=MAX_NUMBER_LENGTH
        ),
        AfterValidator(_no_nul),
    ]
    invoice_date: IsoDate
    amount_cents: PositiveCents
    description: SubmittedText

    @model_validator(mode="after")
    def one_association(self) -> Self:
        if (self.association_name is None) == (self.other_association is None):
            raise PydanticCustomError(
                "one_association", "must name one association, chosen or typed"
            )
        return self


class VendorPortalSubmissionOut(Schema):
    """What a vendor sent, as its page shows it."""

    # The association's name: the one chosen, or the one typed.
    association_name: str
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int
    description: str
    # `recorded` is given to a press sent again alone: the list holds what
    # is no bill yet.
    state: Literal["sent", "returned", "recorded"]
    # Why the staff returned it, for `returned`.
    reason: str | None


class VendorPortalSubmissionList(Schema):
    # Sent last first, at most 100.
    items: list[VendorPortalSubmissionOut]
    # Whether there are others.
    more: bool


class VendorPortalSubmissionRefusedOut(Schema):
    # One of the codes of `submit_vendor_invoice`, or `key_reuse_mismatch`
    # where the page sent other values under a press it had used.
    error: str


def _association_name(submission: VendorSubmission) -> str:
    """The name of the association chosen, or the one typed."""
    if submission.association is not None:
        return submission.association.name
    return submission.other_association or ""


def _sent_out(
    submission: VendorSubmission,
    bill: VendorBill | None,
    returned: VendorSubmissionReturn | None,
) -> dict[str, Any]:
    status = submissions.submission_status(bill, returned)
    return {
        "association_name": _association_name(submission),
        "invoice_number": submission.invoice_number,
        "invoice_date": submission.invoice_date,
        "amount_cents": submission.amount_cents,
        "description": submission.description,
        "state": "sent" if status == "waiting" else status,
        "reason": returned.reason
        if status == "returned" and returned is not None
        else None,
    }


@router.get(
    "/vendor-portal/submission-form",
    auth=VendorSessionAuth(),
    response=VendorPortalSubmissionFormOut,
)
@decorate_view(never_cache)
def vendor_submission_form(request: VendorRequest) -> dict[str, Any]:
    """What the form that sends an invoice offers: the names of the
    associations the signed-in vendor has a bill of, and whether it may
    send one at all. Whether the company has another association is not
    said."""
    vendor = request.auth.vendor
    return {
        "can_send": vendor.is_active,
        "associations": list(
            submissions.associations_of(vendor.id).values_list("name", flat=True)
        ),
    }


@router.get(
    "/vendor-portal/submissions",
    auth=VendorSessionAuth(),
    response=VendorPortalSubmissionList,
)
@decorate_view(never_cache)
def vendor_submissions(request: VendorRequest) -> dict[str, Any]:
    """What the signed-in vendor sent that is no bill yet, sent last first.
    It holds no id, no name of a person and nothing of another vendor."""
    rows = list(
        VendorSubmission.objects.filter(
            submissions.still_with_vendor(), vendor_id=request.auth.vendor_id
        )
        .select_related("association")
        .order_by("-id")[: SUBMISSIONS_SHOWN + 1]
    )
    shown = rows[:SUBMISSIONS_SHOWN]
    returns = submissions.returns_of(shown)
    return {
        "items": [_sent_out(row, None, returns.get(row.id)) for row in shown],
        "more": len(rows) > SUBMISSIONS_SHOWN,
    }


@router.post(
    "/vendor-portal/submissions",
    auth=VendorSessionAuth(),
    response={
        200: VendorPortalSubmissionOut,
        409: VendorPortalSubmissionRefusedOut,
        500: DetailOut,
    },
)
@decorate_view(csrf_protect, never_cache)
def send_vendor_invoice(
    request: VendorRequest, body: VendorPortalSubmissionIn
) -> Status[dict[str, Any]]:
    """Send an invoice to the company's staff. It is a claim and no bill
    until one of them records it. The vendor is the session's."""
    fields = body.model_dump(mode="json", exclude={"press_id"})
    outcome = submit(request.auth, fields, body.press_id)
    if outcome.outcome == "rejected_invalid":
        return Status(409, {"error": str(outcome.error_code)})
    if outcome.outcome != "executed" or outcome.result is None:
        return Status(500, {"detail": "internal error"})
    # Read by its id and not through the list: a press sent again after the
    # staff recorded or returned it is answered with what it now is.
    sent = VendorSubmission.objects.select_related("association").get(
        pk=outcome.result["submission_id"]
    )
    return Status(
        200,
        _sent_out(
            sent,
            submissions.bills_of([sent]).get(sent.id),
            submissions.returns_of([sent]).get(sent.id),
        ),
    )


# --- For staff: the invoices vendors sent -------------------------------------------


class VendorSubmissionParams(Schema):
    status: submissions.SubmissionStatus | None = None
    # The day each vendor's standing is asked for, written YYYY-MM-DD.
    # Absent means no standing.
    on: IsoDate | None = None
    cursor: UUID | None = None
    limit: int = Field(50, ge=1, le=200)


class VendorSubmissionVendorOut(Schema):
    id: UUID
    name: str
    # Null when the request names no day. It warns and blocks nothing.
    standing: VendorStandingOut | None


class VendorSubmissionAssociationOut(Schema):
    # Null where the vendor typed the name.
    id: UUID | None
    name: str


class VendorSubmissionOut(Schema):
    """An invoice a vendor sent, as a row of the staff's list."""

    id: UUID
    sent_on: datetime.date
    status: submissions.SubmissionStatus
    vendor: VendorSubmissionVendorOut
    association: VendorSubmissionAssociationOut
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int


class VendorSubmissionPage(Schema):
    items: list[VendorSubmissionOut]
    # The id of the page's last row, or null.
    next_cursor: str | None


class VendorSubmissionBillOut(Schema):
    """The bill that finished a submission."""

    id: UUID
    association_id: UUID
    association_name: str
    invoice_number: str
    invoice_date: datetime.date
    amount_cents: int


class VendorSubmissionDetailOut(VendorSubmissionOut):
    description: str
    # The person's reason, label and the UTC day, where one returned it.
    reason: str | None
    returned_by: str | None
    returned_on: datetime.date | None
    # The newest submission of the same vendor and number sent after it.
    sent_again_as: UUID | None
    bill: VendorSubmissionBillOut | None
    # The email whose waiting proposal is of the same vendor and number. Null
    # while that email waits for a blind check.
    proposed_email_id: UUID | None
    # The key the bill of this submission is recorded under.
    bill_key: str
    # The code of the expense account of the vendor's trade.
    suggested_account_code: str | None


def _submission_rows(
    rows: Sequence[VendorSubmission],
    bills: dict[UUID, VendorBill],
    returns: dict[UUID, VendorSubmissionReturn],
    on: datetime.date | None,
) -> list[dict[str, Any]]:
    facts = (
        {} if on is None else standing.standing_facts({row.vendor_id for row in rows})
    )
    return [
        {
            "id": row.id,
            "sent_on": row.sent_on,
            "status": submissions.submission_status(
                bills.get(row.id), returns.get(row.id)
            ),
            "vendor": {
                "id": row.vendor_id,
                "name": row.vendor.name,
                "standing": None
                if on is None
                else standing_out(facts[row.vendor_id], on),
            },
            "association": {
                "id": row.association_id,
                "name": _association_name(row),
            },
            "invoice_number": row.invoice_number,
            "invoice_date": row.invoice_date,
            "amount_cents": row.amount_cents,
        }
        for row in rows
    ]


@router.get(
    "/vendor-submissions", auth=StaffSessionAuth(), response=VendorSubmissionPage
)
def list_vendor_submissions(
    request: StaffRequest, params: Query[VendorSubmissionParams]
) -> dict[str, Any]:
    """The invoices vendors sent, one page at a time: those that wait in
    the order they were sent, and any other choice sent last first. The
    order is the id's, which is given as a row is written. Each statement
    is one for a page of any size."""
    rows = VendorSubmission.objects.select_related("vendor", "association")
    if params.status is not None:
        rows = rows.filter(submissions.with_status(params.status))
    oldest_first = params.status == "waiting"
    if params.cursor is not None:
        rows = rows.filter(
            **{"id__gt" if oldest_first else "id__lt": params.cursor},
        )
    found = list(rows.order_by("id" if oldest_first else "-id")[: params.limit + 1])
    page = found[: params.limit]
    return {
        "items": _submission_rows(
            page, submissions.bills_of(page), submissions.returns_of(page), params.on
        ),
        "next_cursor": str(page[-1].id) if len(found) > params.limit else None,
    }


class VendorSubmissionDetailParams(Schema):
    on: IsoDate | None = None


@router.get(
    "/vendor-submissions/{submission_id}",
    auth=StaffSessionAuth(),
    response={200: VendorSubmissionDetailOut, 404: DetailOut},
)
def vendor_submission(
    request: StaffRequest,
    submission_id: UUID,
    params: Query[VendorSubmissionDetailParams],
) -> Status[dict[str, Any]]:
    """One invoice a vendor sent: what it typed, what became of it, and
    what the form that records its bill opens with."""
    row = (
        VendorSubmission.objects.select_related("vendor", "association")
        .filter(pk=submission_id)
        .first()
    )
    if row is None:
        return Status(404, _NOT_FOUND)
    bills = submissions.bills_of([row])
    returns = submissions.returns_of([row])
    bill = bills.get(row.id)
    returned = returns.get(row.id)
    labels = audit_api.staff_labels(
        [] if returned is None else [returned.staff_user_id]
    )
    # An email whose answer is hidden until a person has checked it is not
    # named: that it has this vendor and this number is two parts of it.
    proposed_email_id = (
        checks.without_covered(InvoiceCoding.objects.all())
        .filter(
            proposal__status="pending",
            proposal__command_name=submissions.RECORD_COMMAND,
            proposal__payload__vendor_id=str(row.vendor_id),
            proposal__payload__invoice_number=row.invoice_number,
        )
        .order_by("id")
        .values_list("email_id", flat=True)
        .first()
    )
    (listed,) = _submission_rows([row], bills, returns, params.on)
    return Status(
        200,
        {
            **listed,
            "description": row.description,
            "reason": None if returned is None else returned.reason,
            "returned_by": None if returned is None else labels[returned.staff_user_id],
            "returned_on": None
            if returned is None
            else returned.created_at.astimezone(datetime.UTC).date(),
            "sent_again_as": submissions.sent_again_as(row),
            "bill": None
            if bill is None
            else {
                "id": bill.id,
                "association_id": bill.association_id,
                "association_name": bill.association.name,
                "invoice_number": bill.invoice_number,
                "invoice_date": bill.invoice_date,
                "amount_cents": bill.amount_cents,
            },
            "proposed_email_id": proposed_email_id,
            "bill_key": submissions.bill_key(row.id),
            "suggested_account_code": submissions.trade_account_code(row.vendor.trade),
        },
    )

"""The portal's endpoints: for staff, the owners of an association with the
state of each person's access, and the taking of an invite's link; for
anyone, what a link is for, setting a password with it, and signing in to
one company's portal; for a signed-in owner, who they are, the units they
own today and what each owes, one unit's charges and payments, and where
the assessments of an association they own a home in go: its adopted
budgets, what its books hold through a closed month, and what was billed
to their own homes.

A staff session opens the first two and no other; an owner's session opens
the last five and no other. Every answer of an endpoint under `/api/portal/`
and of the taking of a link, a refusal included, is marked not to be stored.
"""

import base64
import binascii
import datetime
import json
from collections.abc import Sequence
from typing import Any, Literal
from uuid import UUID

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.hashers import is_password_usable
from django.db import connection
from django.db.models.functions import Collate
from django.http import HttpRequest
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from ninja import Query, Router, Schema, Status
from ninja.decorators import decorate_view
from ninja.errors import ValidationError

from accounts.api import CompanyOut, ErrorOut
from accounts.auth import StaffRequest, StaffSessionAuth
from actions.registry import ADMIN_MANAGER
from audit.api import iso_utc
from ledger.api import MAX_SAFE_CENTS, DetailOut, largest_magnitude
from ledger.types import Month
from portal import dues, logins
from portal.auth import PortalRequest, PortalSessionAuth
from portal.balances import ActivityPlace, unit_activity, unit_figures
from portal.models import PortalUser, portal_username
from portal.ownership import OWNS_TODAY_SQL, database_date, units_owned_today
from tenancy.api import PageParams
from tenancy.context import set_company
from tenancy.models import Association, Unit

router = Router()

_NOT_FOUND = {"detail": "not found"}
# What the reading of where the assessments go answers for a fiscal year
# the association has no budget of, to an owner of a home of it.
_NO_BUDGET_OF_THAT_YEAR = {"detail": "No budget of that year"}
_TOO_LARGE = {"detail": "figure too large"}
_INVALID_CREDENTIALS = {"error": "invalid_credentials"}
# The backend a session of an owner is opened under: its path as
# AUTHENTICATION_BACKENDS in the settings lists it.
_PORTAL_BACKEND = "portal.backends.PortalBackend"
# An email longer than this is no login's: a person's email is at most this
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


# --- Cursors -------------------------------------------------------------------


def encode_cursor(*parts: str | int) -> str:
    """The unpadded base64url of the compact JSON array of `parts`: the
    place of the last row of a page in its list's order."""
    raw = json.dumps(list(parts), separators=(",", ":"))
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def decode_cursor(cursor: str, kinds: Sequence[type]) -> list[Any]:
    """Reverse encode_cursor for an array whose items have the types
    `kinds`. Raises ValueError for anything it did not make."""
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        value = json.loads(base64.b64decode(padded, altchars=b"-_", validate=True))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("cursor does not decode") from exc
    if (
        not isinstance(value, list)
        or len(value) != len(kinds)
        # A bool is an int to isinstance, and is no part of a cursor.
        or any(
            isinstance(item, bool) or not isinstance(item, kind)
            for item, kind in zip(value, kinds, strict=True)
        )
    ):
        raise ValueError("cursor is not one this list made")
    return value


def _bad_cursor(exc: ValueError) -> ValidationError:
    return ValidationError(
        [{"type": "value_error", "loc": ["query", "cursor"], "msg": str(exc)}]
    )


# --- For staff: the owners of an association -------------------------------------

PortalState = Literal["none", "invited", "active", "disabled"]


class OwnerUnitRef(Schema):
    id: UUID
    label: str


class OwnerPersonOut(Schema):
    id: UUID
    full_name: str
    email: str | None


class OwnerInviteOut(Schema):
    id: UUID
    # ISO 8601 in UTC with six microsecond digits.
    expires_at: str
    # `reset` when using the link replaces a password; `new` otherwise.
    kind: Literal["new", "reset"]


class OwnerOut(Schema):
    unit: OwnerUnitRef
    person: OwnerPersonOut
    # `disabled` for a login that is off; `active` for a login that is on
    # and has a password; `invited` for a person with a usable invite and no
    # password; `none` otherwise.
    portal: PortalState
    # When the person's access was last shut or opened; null if never.
    access_changed_at: str | None
    # The person's newest invite, usable or spent; null when there has been
    # none.
    last_invite_id: UUID | None
    # The person's usable invite, if there is one, also beside `active`.
    invite: OwnerInviteOut | None


class OwnerPage(Schema):
    items: list[OwnerOut]
    next_cursor: str | None


# One statement gives each pair of a unit and a person who owns it today,
# with the person's login, usable invite and newest invite, so a row of the
# response is one moment of the database. `COLLATE "C"` orders the labels by
# code point, whatever the database's own collation is. A person has at most
# one login and at most one usable invite, so neither join adds a row.
_OWNERS_SQL = f"""
SELECT u.id, u.label, p.id, p.full_name, p.email,
       l.id, l.is_active, l.password, l.access_changed_at,
       i.id, i.expires_at,
       (SELECT newest.id FROM portal_invite newest
        WHERE newest.person_id = p.id
        ORDER BY newest.created_at DESC, newest.id DESC LIMIT 1)
FROM (SELECT DISTINCT o.unit_id, o.person_id
      FROM ownership o
      JOIN unit owned ON owned.id = o.unit_id
      WHERE owned.association_id = %s AND {OWNS_TODAY_SQL}) pair
JOIN unit u ON u.id = pair.unit_id
JOIN person p ON p.id = pair.person_id
LEFT JOIN portal_user l ON l.person_id = p.id
LEFT JOIN portal_invite i ON i.person_id = p.id AND {logins.USABLE_INVITE_SQL}
{{after}}
ORDER BY u.label COLLATE "C", u.id, p.id
LIMIT %s
"""
_AFTER_OWNER_SQL = 'WHERE (u.label COLLATE "C", u.id, p.id) > (%s, %s, %s)'


def _owner_out(row: Sequence[Any]) -> dict[str, Any]:
    """One row of the statement above as an item of the response. The
    password's hash is read here to ask Django whether it is usable, and
    goes no further."""
    (
        unit_id,
        label,
        person_id,
        full_name,
        email,
        login_id,
        is_active,
        password,
        access_changed_at,
        invite_id,
        expires_at,
        last_invite_id,
    ) = row
    has_password = login_id is not None and is_password_usable(password)
    state: PortalState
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
        "unit": {"id": unit_id, "label": label},
        "person": {"id": person_id, "full_name": full_name, "email": email},
        "portal": state,
        "access_changed_at": (
            None if access_changed_at is None else iso_utc(access_changed_at)
        ),
        "last_invite_id": last_invite_id,
        "invite": invite,
    }


@router.get(
    "/associations/{association_id}/owners",
    auth=StaffSessionAuth(),
    response={200: OwnerPage, 404: DetailOut},
)
def list_owners(
    request: StaffRequest, association_id: UUID, params: Query[PageParams]
) -> Status[dict[str, Any]]:
    """An association's units and who owns each today, with the state of
    each person's portal access: by unit label, then unit, then person, one
    page at a time."""
    if not Association.objects.filter(pk=association_id).exists():
        return Status(404, _NOT_FOUND)
    sql_params: list[Any] = [association_id]
    after = ""
    if params.cursor:
        try:
            label, unit_id, person_id = decode_cursor(params.cursor, (str, str, str))
            sql_params += [label, UUID(unit_id), UUID(person_id)]
        except ValueError as exc:
            raise _bad_cursor(exc) from exc
        after = _AFTER_OWNER_SQL
    # One row more than asked for: its presence means another page exists.
    sql_params.append(params.limit + 1)
    with connection.cursor() as cursor:
        cursor.execute(_OWNERS_SQL.format(after=after), sql_params)
        rows = cursor.fetchall()
    page = rows[: params.limit]
    next_cursor = (
        encode_cursor(page[-1][1], str(page[-1][0]), str(page[-1][2]))
        if len(rows) > params.limit
        else None
    )
    return Status(
        200, {"items": [_owner_out(row) for row in page], "next_cursor": next_cursor}
    )


# --- For staff: taking a link ----------------------------------------------------


class LinkOut(Schema):
    # The page's origin is not known here: the path, with the token after `#`.
    path: str


@router.post(
    "/portal-invites/{invite_id}/link",
    auth=StaffSessionAuth(),
    response={200: LinkOut, 403: DetailOut, 404: DetailOut},
)
@decorate_view(never_cache)
def take_invite_link(request: StaffRequest, invite_id: UUID) -> Status[dict[str, Any]]:
    """Take the link of a usable invite, to hand to the owner. A POST,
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


class TokenIn(Schema):
    token: str


class ActivateIn(Schema):
    token: str
    password: str


class PortalLoginIn(Schema):
    # The company whose sign-in address the request comes from.
    company_id: UUID
    email: str
    password: str


class InviteDetailsOut(Schema):
    full_name: str
    email: str


class PortalPersonOut(Schema):
    id: UUID
    full_name: str


class PortalMeOut(Schema):
    person: PortalPersonOut
    email: str
    company: CompanyOut


class WeakPasswordOut(Schema):
    error: Literal["weak_password"]
    # What the password validators said, one sentence each.
    messages: list[str]


def _me_out(user: PortalUser) -> dict[str, Any]:
    return {
        "person": {"id": user.person_id, "full_name": user.person.full_name},
        "email": user.email,
        "company": {"id": user.company_id, "name": user.company.name},
    }


def _sign_in(request: HttpRequest, user: PortalUser) -> None:
    """Open a session for an owner's login. Django ends a session that
    belonged to another user, so a browser that was signed in as staff is
    signed in as the owner and nothing else."""
    # login() takes any user object with a key and a password hash. The type
    # checker's stubs know one user model, the staff one, so the login is
    # handed over as an object of no declared type.
    owner: Any = user
    login(request, owner, backend=_PORTAL_BACKEND)
    request.session["company_id"] = str(user.company_id)


@router.post("/portal/invite", response={200: InviteDetailsOut, 404: DetailOut})
@decorate_view(csrf_protect, never_cache)
def invite_details(request: HttpRequest, body: TokenIn) -> Status[dict[str, Any]]:
    """Whose password a link sets, for a link that still works."""
    set_company(None)
    try:
        company_id, invite_id = logins.read_token(body.token)
        full_name, email = logins.invite_details(company_id, invite_id)
    except logins.LinkNotFound:
        return Status(404, _NOT_FOUND)
    return Status(200, {"full_name": full_name, "email": email})


@router.post(
    "/portal/activate",
    response={200: PortalMeOut, 400: WeakPasswordOut, 404: DetailOut, 409: ErrorOut},
)
@decorate_view(csrf_protect, never_cache)
def activate(request: HttpRequest, body: ActivateIn) -> Status[dict[str, Any]]:
    """Set a password with a link, and sign its person in, whoever the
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


@router.post("/portal/login", response={200: PortalMeOut, 401: ErrorOut, 403: ErrorOut})
@decorate_view(csrf_protect, never_cache)
def portal_login(request: HttpRequest, body: PortalLoginIn) -> Status[dict[str, Any]]:
    """Sign an owner in to one company's portal, with email and password."""
    set_company(None)
    # Normalized here so a differently capitalized address cannot get its own
    # lockout counter.
    email = body.email.strip().lower()
    if len(email) > MAX_EMAIL_LENGTH or NUL in email:
        return Status(401, _INVALID_CREDENTIALS)
    # The name says which company and which email, and nothing else is
    # looked at: the lockout counts under it, apart from staff and apart for
    # each company, and the portal's backend finds the login through that
    # company's fence. The id is written as the database writes one, so that
    # one company is one name however its id was sent.
    # Declared as any object: the stubs say authenticate() returns a staff
    # user, and it returns whatever the backend that answered found.
    user: object = authenticate(
        request,
        username=portal_username(body.company_id, email),
        password=body.password,
    )
    if getattr(request, "axes_locked_out", False):
        return Status(403, {"error": "locked"})
    if not isinstance(user, PortalUser):
        return Status(401, _INVALID_CREDENTIALS)
    _sign_in(request, user)
    return Status(200, _me_out(user))


# --- For a signed-in owner ---------------------------------------------------------


@router.post("/portal/logout", auth=PortalSessionAuth(), response={204: None})
@decorate_view(never_cache)
def portal_logout(request: PortalRequest) -> Status[None]:
    """End the owner's session."""
    logout(request)
    return Status(204, None)


@router.get("/portal/me", auth=PortalSessionAuth(), response=PortalMeOut)
@decorate_view(never_cache)
def portal_me(request: PortalRequest) -> dict[str, Any]:
    """The signed-in owner and the company that manages their home."""
    return _me_out(request.auth)


class PortalUnitRef(Schema):
    id: UUID
    label: str
    street: str
    city: str
    postal_code: str


class PortalAssociationRef(Schema):
    id: UUID
    name: str


class PortalUnitOut(Schema):
    unit: PortalUnitRef
    association: PortalAssociationRef
    # The first day of the person's unbroken ownership of the unit.
    owned_since: datetime.date
    # False for a unit whose association has no ledger; both figures are
    # then zero.
    has_ledger: bool
    # Signed cents as of `as_of`: above zero is owed, below zero a credit.
    balance_cents: int
    # Signed cents: the unit's charges less its payments before
    # `owned_since`.
    brought_forward_cents: int


class PortalUnitsOut(Schema):
    # The database's `CURRENT_DATE`. An entry dated later is not counted.
    as_of: datetime.date
    items: list[PortalUnitOut]


@router.get(
    "/portal/units",
    auth=PortalSessionAuth(),
    response={200: PortalUnitsOut, 500: DetailOut},
)
@decorate_view(never_cache)
def portal_units(request: PortalRequest) -> Status[dict[str, Any]]:
    """Every unit the signed-in person owns today, with what it owes or has
    in credit: by association name, then unit label, both by code point,
    then unit."""
    owned_since = units_owned_today(request.auth.person_id)
    as_of = database_date()
    units = (
        Unit.objects.filter(pk__in=list(owned_since))
        .select_related("association")
        # `COLLATE "C"` orders by code point, whatever the database's own
        # collation is.
        .order_by(Collate("association__name", "C"), Collate("label", "C"), "id")
    )
    items = []
    for unit in units:
        figure = unit_figures(unit.id, owned_since[unit.id], as_of)
        # Not sent: a browser would read a figure this large inexactly.
        if (
            max(abs(figure.balance_cents), abs(figure.brought_forward_cents))
            > MAX_SAFE_CENTS
        ):
            return Status(500, {"detail": "figure too large"})
        items.append(
            {
                "unit": {
                    "id": unit.id,
                    "label": unit.label,
                    "street": unit.street,
                    "city": unit.city,
                    "postal_code": unit.postal_code,
                },
                "association": {
                    "id": unit.association_id,
                    "name": unit.association.name,
                },
                "owned_since": owned_since[unit.id],
                "has_ledger": figure.has_ledger,
                "balance_cents": figure.balance_cents,
                "brought_forward_cents": figure.brought_forward_cents,
            }
        )
    return Status(200, {"as_of": as_of, "items": items})


class ActivityItemOut(Schema):
    # A charge's due date, a payment's received date.
    date: datetime.date
    kind: Literal["charge", "payment"]
    description: str
    # Above zero. The kind says which way it counts.
    amount_cents: int


class ActivityPage(Schema):
    items: list[ActivityItemOut]
    next_cursor: str | None


def _activity_place(cursor: str) -> ActivityPlace:
    """The place in a unit's activity that a cursor of that list names.
    Raises ValueError for anything the list did not make."""
    day, kind, row_id = decode_cursor(cursor, (str, int, str))
    if kind not in (0, 1):
        raise ValueError("cursor is not one this list made")
    return datetime.date.fromisoformat(day), kind, UUID(row_id)


@router.get(
    "/portal/units/{unit_id}/activity",
    auth=PortalSessionAuth(),
    response={200: ActivityPage, 404: DetailOut},
)
@decorate_view(never_cache)
def portal_activity(
    request: PortalRequest, unit_id: UUID, params: Query[PageParams]
) -> Status[dict[str, Any]]:
    """The charges and payments of a unit the signed-in person owns today,
    from the day their ownership began to today, newest first, one page at
    a time. What happened before that day is not listed: it is the one
    figure the units list gives as brought forward."""
    # One answer for a unit of another owner, a unit of another company, a
    # unit the person used to own and an id that names nothing.
    owned_since = units_owned_today(request.auth.person_id).get(unit_id)
    if owned_since is None:
        return Status(404, _NOT_FOUND)
    after = None
    if params.cursor:
        try:
            after = _activity_place(params.cursor)
        except ValueError as exc:
            raise _bad_cursor(exc) from exc
    items, next_place = unit_activity(
        unit_id, owned_since, database_date(), after, params.limit
    )
    next_cursor = (
        None
        if next_place is None
        else encode_cursor(next_place[0].isoformat(), next_place[1], str(next_place[2]))
    )
    return Status(
        200,
        {
            "items": [
                {
                    "date": item.date,
                    "kind": item.kind,
                    "description": item.description,
                    "amount_cents": item.amount_cents,
                }
                for item in items
            ],
            "next_cursor": next_cursor,
        },
    )


# --- For a signed-in owner: where the assessments go ----------------------------


class PortalDuesParams(Schema):
    # The fiscal year to show, named by its first month, written YYYY-MM.
    # Without it the latest year that has begun by the database's date.
    first_month: Month | None = None


class PortalDuesYearRef(Schema):
    # Both written YYYY-MM. A fiscal year is named by its first month.
    first_month: str
    last_month: str


class PortalDuesPreviousOut(Schema):
    # The fiscal year before the one in view, written YYYY-MM.
    first_month: str


class PortalDuesThroughOut(Schema):
    # The month, written YYYY-MM, and its first and last day.
    label: str
    first_day: datetime.date
    last_day: datetime.date


class PortalDuesFiguresOut(Schema):
    # Whole cents. What the year's budget gives, over its twelve months.
    budget_cents: int
    # The same of the year before's budget; null where there is none.
    previous_budget_cents: int | None
    # The first less the second, signed; null where there is no year
    # before.
    change_cents: int | None
    # What the books hold from the year's first day through its latest
    # closed month, signed, on the natural side: null while no month of the
    # year is closed.
    so_far_cents: int | None


class PortalDuesLineOut(PortalDuesFiguresOut):
    code: str
    name: str


class PortalDuesFundOut(Schema):
    code: str
    name: str
    # The fund's revenue accounts, and its expense accounts, by code.
    comes_in: list[PortalDuesLineOut]
    pays_for: list[PortalDuesLineOut]
    # Each figure the sum of the lines' own.
    comes_in_total: PortalDuesFiguresOut
    pays_for_total: PortalDuesFiguresOut


class PortalDuesYearOut(Schema):
    first_month: str
    last_month: str
    # The day the year's budget was adopted.
    adopted_on: datetime.date
    # The year twelve months before, where it has a budget; else null.
    previous: PortalDuesPreviousOut | None
    # The latest closed month of the year; null while none is closed.
    through: PortalDuesThroughOut | None
    funds: list[PortalDuesFundOut]


class PortalDuesChargesOut(Schema):
    # Charges of one amount and one reserve part, and how many they are.
    amount_cents: int
    # The part of each that is revenue of the reserve fund.
    reserve_cents: int
    count: int


class PortalDuesHomeOut(Schema):
    unit: OwnerUnitRef
    # The first day of the person's unbroken ownership of the unit.
    owned_since: datetime.date
    # The assessments billed to the unit that are due in the year in view,
    # on or after `owned_since` and on or before the database's date.
    charges: list[PortalDuesChargesOut]


class PortalDuesOut(Schema):
    association: PortalAssociationRef
    # Every fiscal year that has a budget, oldest first.
    years: list[PortalDuesYearRef]
    # The year in view; null where `years` is empty.
    year: PortalDuesYearOut | None
    # The person's homes of this association; empty where `year` is null.
    homes: list[PortalDuesHomeOut]


@router.get(
    "/portal/associations/{association_id}/assessments",
    auth=PortalSessionAuth(),
    response={200: PortalDuesOut, 404: DetailOut, 500: DetailOut},
)
@decorate_view(never_cache)
def portal_assessments(
    request: PortalRequest, association_id: UUID, params: Query[PortalDuesParams]
) -> Status[dict[str, Any]]:
    """Where the assessments of an association go, for a person who owns a
    home of it today: the fiscal years that have an adopted budget, one
    year's budget line by line with the year before's and the difference,
    what the books hold through that year's latest closed month, and what
    was billed to the person's own homes for that year, from the day their
    ownership began. It reads, and writes nothing."""
    # Asked first, before anything of a budget is read. One answer for an
    # association the person owns no home in today, one of another company
    # and an id that names nothing, whatever year is asked for.
    owned_since = units_owned_today(request.auth.person_id)
    units = list(
        Unit.objects.filter(pk__in=list(owned_since), association_id=association_id)
        .select_related("association")
        # The order the units' own reading lists the homes of one
        # association in: by label, by code point, then by id.
        .order_by(Collate("label", "C"), "id")
    )
    if not units:
        return Status(404, _NOT_FOUND)
    first_month = None
    if params.first_month is not None:
        year, month = (int(part) for part in params.first_month.split("-"))
        first_month = datetime.date(year, month, 1)
    try:
        body = dues.assessments(
            association_id,
            units[0].association.name,
            [dues.Home(unit.id, unit.label, owned_since[unit.id]) for unit in units],
            first_month,
            database_date(),
        )
    except dues.NoBudgetOfThatYear:
        return Status(404, _NO_BUDGET_OF_THAT_YEAR)
    # Not sent: a browser would read a figure this large inexactly.
    if largest_magnitude(body) > MAX_SAFE_CENTS:
        return Status(500, _TOO_LARGE)
    return Status(200, body)

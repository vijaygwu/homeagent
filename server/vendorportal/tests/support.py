"""Test support for the vendor's portal: vendors with an address, invites
and their tokens, vendors signed in, and invites written by raw SQL with
times of the past. The sibling of `portal/tests/support.py`.

Not a test module. No token and no password made here is ever printed.
Every name and address here is made up.
"""

import datetime
from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

from django.db import connection, connections

from actions.actor import Actor
from actions.tests.world import World
from conftest import ApiClient, executed
from tenancy.context import set_company
from vendorportal import logins
from vendorportal.models import INVITE_LIFETIME, VendorPortalInvite, VendorPortalUser

# The two tables of this piece, in the order a row of each can be written.
VENDOR_PORTAL_TABLES = ("vendor_portal_invite", "vendor_portal_user")

# Made up here. Long enough and unusual enough to pass the password
# validators, and neither the staff password nor the owners' tests' own.
VENDOR_PASSWORD = "synthetic-vendor-pass-2026"
OTHER_PASSWORD = "another-vendor-pass-2027"
WRONG = "not-the-right-password"

# The one body of every "not found" answer, and of a refusal by an auth class.
NOT_FOUND = {"detail": "not found"}
UNAUTHORIZED = {"detail": "Unauthorized"}


def run_sql(
    sql: str, params: list[Any] | None = None, using: str = "default"
) -> list[tuple[Any, ...]]:
    """Run one statement and give its rows, or none where it returns none."""
    with connections[using].cursor() as cursor:
        cursor.execute(sql, params or [])
        return list(cursor.fetchall()) if cursor.description else []


def new_email(label: str = "vendor") -> str:
    """An email at example.com that no other call returned."""
    return f"{label}-{uuid4().hex[:12]}@example.com"


@dataclass(frozen=True)
class VendorOf:
    """A vendor of a company with an address, and the company whose vendor
    portal it signs in to."""

    vendor_id: UUID
    email: str
    name: str
    company_id: UUID


def new_vendor(
    world: World, email: str | None = None, name: str | None = None
) -> VendorOf:
    """A new vendor of the world's company, made by `create_vendor` as the
    admin, with an email unless `email` is the empty string."""
    name = name or f"Made-Up Vendor {uuid4().hex[:8]}"
    payload: dict[str, Any] = {"name": name, "trade": "plumbing"}
    if email != "":
        email = email or new_email()
        payload["email"] = email
    vendor_id = UUID(executed("create_vendor", payload, world.admin)["vendor_id"])
    return VendorOf(vendor_id, email or "", name, world.company.id)


def change_vendor(actor: Actor, vendor_id: UUID, **changes: Any) -> None:
    """Run update_vendor, which must succeed: a new address, or the vendor
    marked active or not."""
    executed("update_vendor", {"vendor_id": str(vendor_id), **changes}, actor)


def invite(actor: Actor, vendor_id: UUID) -> UUID:
    """Run invite_vendor, which must succeed, and return the invite's id."""
    result = executed("invite_vendor", {"vendor_id": str(vendor_id)}, actor)
    return UUID(result["invite_id"])


def set_access(actor: Actor, vendor_id: UUID, active: bool) -> None:
    """Run set_vendor_portal_access, which must succeed."""
    executed(
        "set_vendor_portal_access",
        {"vendor_id": str(vendor_id), "active": active},
        actor,
    )


def token_of(invite_id: UUID) -> str:
    """The token of an invite the set company can see, as a staff member
    would get it in a link."""
    company_id = VendorPortalInvite.objects.values_list("company_id", flat=True).get(
        pk=invite_id
    )
    return logins.invite_token(company_id, invite_id)


def activate(
    client: ApiClient, token: str, password: str = VENDOR_PASSWORD, csrf: bool = True
) -> Any:
    """POST /api/vendor-portal/activate."""
    return client.post(
        "/api/vendor-portal/activate",
        {"token": token, "password": password},
        csrf=csrf,
    )


def vendor_login(
    client: ApiClient, company_id: UUID, email: str, password: str = VENDOR_PASSWORD
) -> Any:
    """POST /api/vendor-portal/login, at the sign-in address of one company."""
    return client.post(
        "/api/vendor-portal/login",
        {"company_id": str(company_id), "email": email, "password": password},
    )


def must_be(status: int, expected: int) -> None:
    """Hold an answer's status to what it must be. The assertion stands in
    a function of its own, which is handed a status and nothing else: where
    an assertion fails, pytest prints the arguments of the function it
    stands in and the values of the expression it holds, and neither may be
    a password, a token or a link."""
    assert status == expected


def signed_up(
    world: World, vendor: VendorOf, password: str = VENDOR_PASSWORD
) -> ApiClient:
    """Invite a vendor as the admin, use the link, and return the client the
    link was used in, which is signed in as the vendor. The company is left
    set to the world's."""
    token = token_of(invite(world.admin, vendor.vendor_id))
    client = ApiClient()
    status = activate(client, token, password).status_code
    must_be(status, 200)
    set_company(world.company.id)
    return client


def signed_in(
    company_id: UUID, email: str, password: str = VENDOR_PASSWORD
) -> ApiClient:
    """A new client signed in to a company's vendor portal as the vendor
    with that email."""
    client = ApiClient()
    status = vendor_login(client, company_id, email, password).status_code
    must_be(status, 200)
    return client


def login_row(vendor_id: UUID) -> VendorPortalUser | None:
    """The vendor's login as stored. The company must be set."""
    return VendorPortalUser.objects.filter(vendor_id=vendor_id).first()


def insert_invite(
    company_id: UUID,
    vendor_id: UUID,
    email: str,
    invited_by_id: UUID,
    age: datetime.timedelta,
) -> UUID:
    """Insert, as the app role, an invite that was made `age` ago: its
    `created_at` is that far in the past and its `expires_at` seven days
    after it, as the command leaves them. No clock is moved and no row is
    updated."""
    # Both times come from one reading of the database's clock, less the age
    # in seconds, so the two are exactly seven days apart.
    seconds = age.total_seconds()
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO vendor_portal_invite (company_id, vendor_id, email, "
            "invited_by_id, created_at, expires_at) "
            "VALUES (%s, %s, %s, %s, "
            "statement_timestamp() - make_interval(secs => %s), "
            "statement_timestamp() - make_interval(secs => %s) "
            "+ make_interval(secs => %s)) RETURNING id",
            [
                company_id,
                vendor_id,
                email,
                invited_by_id,
                seconds,
                seconds,
                INVITE_LIFETIME.total_seconds(),
            ],
        )
        (invite_id,) = cursor.fetchone()
    assert isinstance(invite_id, UUID)
    return invite_id


def vendor_portal_rows() -> dict[str, list[tuple[Any, ...]]]:
    """Every row of the two tables visible to the company that is set,
    without the login's `last_login`, which a sign-in moves."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT id, vendor_id, email, password, is_active, password_invite_id, "
            "access_changed_at FROM vendor_portal_user ORDER BY id"
        )
        users = list(cursor.fetchall())
        cursor.execute("SELECT * FROM vendor_portal_invite ORDER BY id")
        invites = list(cursor.fetchall())
    return {"vendor_portal_user": users, "vendor_portal_invite": invites}

"""The staff's reading of one vendor's access to the vendor's portal
(docs/specs/m3-5-a-vendors-own-view.md, acceptance criterion 13):
`GET /api/vendors/{vendor_id}/portal`.

It gives one of four states, `none`, `invited`, `active` and `disabled`,
the vendor's usable invite, its newest invite, when its access was last
changed, and, where the state is `active`, the address the vendor signs in
with. It reads, for every staff role, and answers no other kind of session.

Every test here is rolled back. No token, link or password is printed: a
statement of a request is kept only with its literals taken out.
"""

import datetime
import json
import re
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.contrib.auth.hashers import make_password
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, build_world, table_rows
from audit.api import iso_utc
from conftest import PASSWORD, ApiClient, TwoCompanies
from portal.tests.support import portal_login
from tenancy.context import set_company
from vendorportal import api as vendor_api
from vendorportal.models import VendorPortalInvite
from vendorportal.tests.support import (
    NOT_FOUND,
    UNAUTHORIZED,
    activate,
    change_vendor,
    insert_invite,
    invite,
    login_row,
    new_email,
    new_vendor,
    run_sql,
    set_access,
    signed_up,
    token_of,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
# The five names of the answer and the three of its invite, by the spec.
FIVE = {"portal", "access_changed_at", "last_invite_id", "invite", "login_email"}
INVITE_NAMES = {"id", "expires_at", "kind"}
# An id that names no row.
MISSING = UUID("01960000-0000-7000-8000-00000000dead")
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
# A vendor that was never invited.
NEVER = {
    "portal": "none",
    "access_changed_at": None,
    "last_invite_id": None,
    "invite": None,
    "login_email": None,
}


def _url(vendor_id: UUID | str) -> str:
    return f"/api/vendors/{vendor_id}/portal"


def _read(client: ApiClient, world: World, vendor_id: UUID) -> Any:
    """The reading's answer for a vendor, which holds exactly the five
    names, and its invite exactly the three. The company is left set to the
    world's, for what the test does next."""
    response = client.get(_url(vendor_id))
    assert response.status_code == 200, response.status_code
    body = response.json()
    assert set(body) == FIVE
    if body["invite"] is not None:
        assert set(body["invite"]) == INVITE_NAMES
    set_company(world.company.id)
    return body


def _invite_out(invite_id: UUID, kind: str) -> dict[str, str]:
    """An invite as the reading gives it: its id, the moment its row says
    it expires, in UTC with six digits of microseconds, and what it is for.
    The company must be set."""
    expires_at = VendorPortalInvite.objects.get(pk=invite_id).expires_at
    return {"id": str(invite_id), "expires_at": iso_utc(expires_at), "kind": kind}


def _status_is(status: int, expected: int) -> None:
    """Hold an answer's status to what it must be, in a function that is
    handed a status and nothing else: where an assertion fails, pytest shows
    the values of its expression and the arguments of the function it stands
    in, and neither may be a token or a password."""
    assert status == expected


def _use(world: World, invite_id: UUID) -> None:
    """Use an invite's link in a browser of its own, with the vendors' test
    password, which must succeed. The company is left set to the world's."""
    status = activate(ApiClient(), token_of(invite_id)).status_code
    _status_is(status, 200)
    set_company(world.company.id)


def _masked(sql: str) -> str:
    """A statement with every literal taken out: a session's key is among
    the literals of a request's statements."""
    return re.sub(r"'(?:[^']|'')*'", "'?'", sql)


# --- The four states -------------------------------------------------------------


@pytest.mark.django_db
def test_the_reading_follows_a_vendor_through_every_state(world: World) -> None:
    """protects=criterion 13: the staff's reading gives each of the four
    states through an invite, a newer invite, its use, a reset invite, its
    use, the access turned off and on again, a new invite and its use, with
    the usable invite, the newest invite and `login_email` as they stand at
    each step;
    fails_when=a vendor never invited reads other than `none`; an invite
    reads other than `invited` with its id, the moment it expires and the
    kind `new`; a used invite is still given as usable; a login with a
    password reads other than `active`, or with another address than the
    one it signs in with; a reset invite is not given beside `active`, or
    not as `reset`; a login that is off reads other than `disabled`, keeps
    an invite or gives its address; a login that is on again with no
    password and no usable invite reads other than `none`; `login_email` is
    sent in a state that is not `active`; or `access_changed_at` is not the
    moment the access last changed;
    no_claim=two vendors of one company, the second shut before it ever set
    a password; the moments are the database's and are compared with each
    other and with the rows, never with a clock.
    """
    admin = world.admin
    vendor = new_vendor(world)
    vendor_id, address = vendor.vendor_id, vendor.email
    client = world.client("read_only")

    def read() -> Any:
        return _read(client, world, vendor_id)

    # Never invited.
    assert read() == NEVER

    # Invited: the invite is usable, and it is the newest.
    first = invite(admin, vendor_id)
    assert read() == {
        "portal": "invited",
        "access_changed_at": None,
        "last_invite_id": str(first),
        "invite": _invite_out(first, "new"),
        "login_email": None,
    }
    # Seven days, to the microsecond, in the form every time is sent in.
    row = VendorPortalInvite.objects.get(pk=first)
    assert row.expires_at - row.created_at == datetime.timedelta(days=7)
    assert re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z", read()["invite"]["expires_at"]
    )
    # A newer invite takes its place.
    second = invite(admin, vendor_id)
    assert read() == {
        "portal": "invited",
        "access_changed_at": None,
        "last_invite_id": str(second),
        "invite": _invite_out(second, "new"),
        "login_email": None,
    }

    # Used: active, no invite is usable, the newest is still the one that
    # was, and the address the vendor signs in with is given.
    _use(world, second)
    assert read() == {
        "portal": "active",
        "access_changed_at": None,
        "last_invite_id": str(second),
        "invite": None,
        "login_email": address,
    }

    # A reset invite: still active, with the invite beside it, as `reset`.
    reset = invite(admin, vendor_id)
    assert read() == {
        "portal": "active",
        "access_changed_at": None,
        "last_invite_id": str(reset),
        "invite": _invite_out(reset, "reset"),
        "login_email": address,
    }
    # Its use.
    _use(world, reset)
    assert read() == {
        "portal": "active",
        "access_changed_at": None,
        "last_invite_id": str(reset),
        "invite": None,
        "login_email": address,
    }

    # Turned off while one more reset invite waits: disabled, no invite, no
    # address, and the moment the access changed.
    waiting = invite(admin, vendor_id)
    assert read()["invite"] == _invite_out(waiting, "reset")
    set_access(admin, vendor_id, False)
    off = read()
    shut_at = off["access_changed_at"]
    assert off == {
        "portal": "disabled",
        "access_changed_at": shut_at,
        "last_invite_id": str(waiting),
        "invite": None,
        "login_email": None,
    }
    login = login_row(vendor_id)
    assert login is not None and login.access_changed_at is not None
    assert shut_at == iso_utc(login.access_changed_at)
    # The login keeps its address while it is off: it is not sent.
    assert (login.email, login.is_active) == (address, False)

    # On again: a login that is on, with no usable password and no usable
    # invite, reads `none`, and still no address is sent.
    set_access(admin, vendor_id, True)
    on = read()
    opened_at = on["access_changed_at"]
    assert on == {
        "portal": "none",
        "access_changed_at": opened_at,
        "last_invite_id": str(waiting),
        "invite": None,
        "login_email": None,
    }
    assert opened_at is not None and opened_at > shut_at
    login = login_row(vendor_id)
    assert login is not None
    assert (login.email, login.is_active) == (address, True)

    # A new invite, and its use.
    again = invite(admin, vendor_id)
    assert read() == {
        "portal": "invited",
        "access_changed_at": opened_at,
        "last_invite_id": str(again),
        "invite": _invite_out(again, "new"),
        "login_email": None,
    }
    _use(world, again)
    assert read() == {
        "portal": "active",
        "access_changed_at": opened_at,
        "last_invite_id": str(again),
        "invite": None,
        "login_email": address,
    }

    # Shut before any password was set: disabled, and no invite is offered.
    newcomer = new_vendor(world)
    newcomers = invite(admin, newcomer.vendor_id)
    set_access(admin, newcomer.vendor_id, False)
    shut = _read(client, world, newcomer.vendor_id)
    assert shut == {
        "portal": "disabled",
        "access_changed_at": shut["access_changed_at"],
        "last_invite_id": str(newcomers),
        "invite": None,
        "login_email": None,
    }
    assert shut["access_changed_at"] is not None
    # On again it has a login with no address and no password: `none`.
    set_access(admin, newcomer.vendor_id, True)
    opened = _read(client, world, newcomer.vendor_id)
    assert (opened["portal"], opened["invite"], opened["login_email"]) == (
        "none",
        None,
        None,
    )
    # The first vendor's reading is its own.
    assert read()["last_invite_id"] == str(again)


@pytest.mark.django_db
def test_a_login_that_is_off_reads_disabled_whatever_else_it_holds(
    world: World,
) -> None:
    """protects=criterion 13: `disabled` is asked first, as an owner's row
    asks it: a login that is off reads `disabled`, also where it still holds
    a password, and no address is sent for it;
    fails_when=a login that is off and holds a usable password reads
    `active`, or its address is sent;
    no_claim=the command that shuts access throws the password away, so a
    login that is off with its password in place is made here by an UPDATE
    as the app role, around `vendorportal/logins.py`, which `open_access`
    says can happen "in some other way".
    """
    vendor = new_vendor(world)
    client = world.client("read_only")
    _use(world, invite(world.admin, vendor.vendor_id))
    assert _read(client, world, vendor.vendor_id)["portal"] == "active"

    run_sql(
        "UPDATE vendor_portal_user SET is_active = false WHERE vendor_id = %s",
        [vendor.vendor_id],
    )
    login = login_row(vendor.vendor_id)
    assert login is not None
    assert (login.is_active, login.has_usable_password()) == (False, True)
    off = _read(client, world, vendor.vendor_id)
    assert (off["portal"], off["invite"], off["login_email"]) == (
        "disabled",
        None,
        None,
    )

    # A login written off from the start, with a password, for a vendor
    # with no invite at all. The password is made up here and is nobody's.
    other = new_vendor(world)
    run_sql(
        "INSERT INTO vendor_portal_user "
        "(company_id, vendor_id, email, password, is_active) "
        "VALUES (%s, %s, %s, %s, false)",
        [
            world.company.id,
            other.vendor_id,
            other.email,
            make_password(f"nobody-signs-in-with-{uuid4().hex}"),
        ],
    )
    assert _read(client, world, other.vendor_id) == {**NEVER, "portal": "disabled"}


# --- An invite that is spent ---------------------------------------------------------


@pytest.mark.django_db
def test_an_invite_spent_by_a_change_of_address_reads_none(world: World) -> None:
    """protects=criterion 13: an invite that a change of the vendor's
    address has spent reads `none`, with no usable invite, and
    `last_invite_id` still names it; where the address is put back within
    its seven days it reads `invited` again, by the same invite;
    fails_when=the reading gives an invite made for another address than
    the vendor's as usable, forgets the newest invite, does not give the
    invite again once the address is the invite's, or does not take the
    vendor's address trimmed and in lower case;
    no_claim=one vendor; `update_vendor` stores an address in lower case, so
    the address in capitals with spaces around it is written by an UPDATE as
    the app role.
    """
    admin = world.admin
    vendor = new_vendor(world)
    client = world.client("read_only")

    def read() -> Any:
        return _read(client, world, vendor.vendor_id)

    first = invite(admin, vendor.vendor_id)
    invited = read()
    assert invited == {
        "portal": "invited",
        "access_changed_at": None,
        "last_invite_id": str(first),
        "invite": _invite_out(first, "new"),
        "login_email": None,
    }

    change_vendor(admin, vendor.vendor_id, email=new_email("corrected"))
    assert read() == {**NEVER, "last_invite_id": str(first)}

    # Put back: the same invite is usable again.
    change_vendor(admin, vendor.vendor_id, email=vendor.email)
    assert read() == invited
    # The same address as a person might have typed it into the row.
    run_sql(
        "UPDATE vendor SET email = %s WHERE id = %s",
        [f"  {vendor.email.upper()} ", vendor.vendor_id],
    )
    assert read() == invited
    # No address at all: none again.
    run_sql("UPDATE vendor SET email = NULL WHERE id = %s", [vendor.vendor_id])
    assert read() == {**NEVER, "last_invite_id": str(first)}


@pytest.mark.django_db
def test_an_invite_that_is_no_longer_usable_is_not_given(world: World) -> None:
    """protects=criterion 13: the invite the reading gives is the usable
    one, by the app's own `USABLE_INVITE_SQL`: one that has expired is not
    given and reads `none`, and one that still has a day is;
    fails_when=the reading gives the vendor's newest invite whatever its
    age, or leaves out one that has not expired;
    no_claim=invites written by raw SQL as the app role, with times of the
    past: no clock is moved.
    """
    client = world.client("read_only")
    admin_id = world.staff_ids["admin"]
    set_company(world.company.id)

    expired = new_vendor(world)
    old = insert_invite(
        world.company.id,
        expired.vendor_id,
        expired.email,
        admin_id,
        datetime.timedelta(days=7, seconds=1),
    )
    assert _read(client, world, expired.vendor_id) == {
        **NEVER,
        "last_invite_id": str(old),
    }

    young = new_vendor(world)
    fresh = insert_invite(
        world.company.id,
        young.vendor_id,
        young.email,
        admin_id,
        datetime.timedelta(days=6),
    )
    assert _read(client, world, young.vendor_id) == {
        "portal": "invited",
        "access_changed_at": None,
        "last_invite_id": str(fresh),
        "invite": _invite_out(fresh, "new"),
        "login_email": None,
    }


@pytest.mark.django_db
def test_the_address_given_is_the_logins_and_not_the_records(world: World) -> None:
    """protects=criterion 13 and the spec's known limit: `login_email` is
    the address the login holds, which stays as it is where the vendor's
    record's address is changed after activation, until a new invite is
    used;
    fails_when=`login_email` follows the vendor's record after a change, a
    reset invite made after the change reads other than `active` with the
    old address beside it, or the use of that invite does not bring the
    login to the new address;
    no_claim=one vendor and one change of address.
    """
    admin = world.admin
    vendor = new_vendor(world)
    client = world.client("read_only")

    def read() -> Any:
        return _read(client, world, vendor.vendor_id)

    first = invite(admin, vendor.vendor_id)
    _use(world, first)
    assert read()["login_email"] == vendor.email

    corrected = new_email("corrected")
    change_vendor(admin, vendor.vendor_id, email=corrected)
    assert read() == {
        "portal": "active",
        "access_changed_at": None,
        "last_invite_id": str(first),
        "invite": None,
        "login_email": vendor.email,
    }

    # A new invite is for the record's address, and the login still signs
    # in with the old one until the link is used.
    newer = invite(admin, vendor.vendor_id)
    assert VendorPortalInvite.objects.get(pk=newer).email == corrected
    assert read() == {
        "portal": "active",
        "access_changed_at": None,
        "last_invite_id": str(newer),
        "invite": _invite_out(newer, "reset"),
        "login_email": vendor.email,
    }
    _use(world, newer)
    assert read() == {
        "portal": "active",
        "access_changed_at": None,
        "last_invite_id": str(newer),
        "invite": None,
        "login_email": corrected,
    }


@pytest.mark.django_db
def test_whether_the_vendor_is_marked_active_plays_no_part(world: World) -> None:
    """protects=vendor portal rule 5, for this reading: whether a vendor is
    marked active is not read;
    fails_when=a vendor marked inactive reads another state, another invite
    or another address than it read while it was marked active, invited or
    with a login;
    no_claim=one vendor, marked inactive while invited and again while
    active.
    """
    admin = world.admin
    vendor = new_vendor(world)
    client = world.client("read_only")

    def read() -> Any:
        return _read(client, world, vendor.vendor_id)

    first = invite(admin, vendor.vendor_id)
    invited = read()
    assert invited["portal"] == "invited"
    change_vendor(admin, vendor.vendor_id, is_active=False)
    assert read() == invited

    _use(world, first)
    active = read()
    assert (active["portal"], active["login_email"]) == ("active", vendor.email)
    change_vendor(admin, vendor.vendor_id, is_active=True)
    assert read() == active
    change_vendor(admin, vendor.vendor_id, is_active=False)
    assert read() == active


# --- Who may read ------------------------------------------------------------------


@pytest.mark.django_db
def test_every_staff_role_reads_the_access(world: World) -> None:
    """protects=criterion 13: the reading answers each of the four staff
    roles, the read-only member and the accountant among them, with the
    same answer;
    fails_when=a role is answered anything but 200, or another answer than
    the admin's;
    no_claim=one vendor that is invited and one that is active.
    """
    assert ROLES == ("admin", "manager", "accountant", "read_only")
    invited = new_vendor(world)
    waiting = invite(world.admin, invited.vendor_id)
    active = new_vendor(world)
    _use(world, invite(world.admin, active.vendor_id))

    for role in ROLES:
        client = world.client(role)
        set_company(world.company.id)
        assert _read(client, world, invited.vendor_id) == {
            "portal": "invited",
            "access_changed_at": None,
            "last_invite_id": str(waiting),
            "invite": _invite_out(waiting, "new"),
            "login_email": None,
        }, role
        read = _read(client, world, active.vendor_id)
        assert (read["portal"], read["invite"], read["login_email"]) == (
            "active",
            None,
            active.email,
        ), role


@pytest.mark.django_db
def test_a_vendor_of_another_company_is_not_found(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 13: a vendor of another company answers 404, as
    an id that names nothing does, and tells nothing of its access;
    fails_when=the reading answers anything but 404 `not found` for the id
    of another company's vendor, invited or not, or for an id that names no
    vendor; an id that is no id is answered anything but 422; or the other
    company's own staff cannot read its vendor;
    no_claim=company B's vendor of the fixture, and one more of company B
    that is invited.
    """
    other = build_world(two_companies.b)
    theirs = new_vendor(other)
    their_invite = invite(other.admin, theirs.vendor_id)
    set_company(world.company.id)
    client = world.client("read_only")

    for vendor_id in (theirs.vendor_id, two_companies.b.vendor_id, MISSING):
        response = client.get(_url(vendor_id))
        assert response.status_code == 404, vendor_id
        assert response.json() == NOT_FOUND
    assert client.get(_url("not-an-id")).status_code == 422

    # Company B's own member reads its vendor's access, and not company A's.
    b_client = other.client("read_only")
    set_company(other.company.id)
    assert _read(b_client, other, theirs.vendor_id) == {
        "portal": "invited",
        "access_changed_at": None,
        "last_invite_id": str(their_invite),
        "invite": _invite_out(their_invite, "new"),
        "login_email": None,
    }
    assert _read(b_client, other, two_companies.b.vendor_id) == NEVER
    response = b_client.get(_url(world.company.vendor_id))
    assert response.status_code == 404
    assert response.json() == NOT_FOUND


@pytest.mark.django_db
def test_the_reading_needs_a_staff_session(world: World, api_client: ApiClient) -> None:
    """protects=criterion 13 and vendor portal rule 2: the reading answers
    401 without a session, to an owner's session and to a vendor's, the
    vendor's own among them;
    fails_when=a visitor who is not signed in, an owner or a vendor is
    answered anything but 401 `Unauthorized`, for a vendor with a login,
    for one never invited or for an id that names nothing;
    no_claim=the fixture's owner, signed in at the owner's portal, and a
    vendor signed in at the vendor's.
    """
    vendor = new_vendor(world)
    as_vendor = signed_up(world, vendor)
    # The fixture's owner, signed in at the owner's portal of the company.
    as_owner = ApiClient()
    status = portal_login(
        as_owner, world.company.id, world.company.owner_email, PASSWORD
    ).status_code
    _status_is(status, 200)
    # Each of the two sessions is a real one, on its own side.
    assert as_vendor.get("/api/vendor-portal/me").status_code == 200
    assert as_owner.get("/api/portal/me").status_code == 200
    set_company(world.company.id)

    sessions = {"none": api_client, "an owner's": as_owner, "a vendor's": as_vendor}
    for label, client in sessions.items():
        for vendor_id in (vendor.vendor_id, world.company.vendor_id, MISSING):
            response = client.get(_url(vendor_id))
            assert response.status_code == 401, (label, vendor_id)
            assert response.json() == UNAUTHORIZED, label
    # And a staff member is answered.
    set_company(world.company.id)
    read = _read(world.client("read_only"), world, vendor.vendor_id)
    assert read["portal"] == "active"


# --- The names, and nothing written --------------------------------------------------


@pytest.mark.django_db
def test_the_answer_holds_exactly_the_five_names(world: World) -> None:
    """protects=criterion 13: the answer holds exactly `portal`,
    `access_changed_at`, `last_invite_id`, `invite` and `login_email`, and
    its invite exactly `id`, `expires_at` and `kind`, in the generated
    schema, in the classes the server answers by and in a real answer, and
    nothing of the login's password;
    fails_when=the component of the answer or of its invite in
    `web/openapi.json` gains or loses a name, a name is not always sent,
    `portal` has another state than the four, the operation needs another
    session than a staff member's, a real answer holds another name, or the
    text of an answer holds the word `password` or the login's stored hash;
    no_claim=the schema is the committed file, which the gate holds to what
    the server exports; one vendor with a login and a reset invite.
    """
    schema = json.loads((REPO_ROOT / "web" / "openapi.json").read_bytes())
    components = schema["components"]["schemas"]
    answer, its_invite = (
        components["VendorPortalAccessOut"],
        components["VendorPortalAccessInviteOut"],
    )
    assert set(answer["properties"]) == FIVE
    assert sorted(answer["required"]) == sorted(FIVE)
    assert set(its_invite["properties"]) == INVITE_NAMES
    assert sorted(its_invite["required"]) == sorted(INVITE_NAMES)
    assert answer["properties"]["portal"]["enum"] == [
        "none",
        "invited",
        "active",
        "disabled",
    ]
    assert its_invite["properties"]["kind"]["enum"] == ["new", "reset"]
    assert answer["properties"]["invite"] == {
        "anyOf": [
            {"$ref": "#/components/schemas/VendorPortalAccessInviteOut"},
            {"type": "null"},
        ]
    }
    path = "/api/vendors/{vendor_id}/portal"
    assert set(schema["paths"][path]) == {"get"}
    operation = schema["paths"][path]["get"]
    assert set(operation["responses"]) == {"200", "404"}
    assert operation["responses"]["200"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/VendorPortalAccessOut"
    }
    assert operation["security"] == [{"StaffSessionAuth": []}]
    assert [(asked["name"], asked["in"]) for asked in operation["parameters"]] == [
        ("vendor_id", "path")
    ]
    assert set(vendor_api.VendorPortalAccessOut.model_fields) == FIVE
    assert set(vendor_api.VendorPortalAccessInviteOut.model_fields) == INVITE_NAMES

    # A real answer, for a vendor with a login and a reset invite.
    vendor = new_vendor(world)
    _use(world, invite(world.admin, vendor.vendor_id))
    reset = invite(world.admin, vendor.vendor_id)
    response = world.client("accountant").get(_url(vendor.vendor_id))
    assert response.status_code == 200
    set_company(world.company.id)
    assert response.json() == {
        "portal": "active",
        "access_changed_at": None,
        "last_invite_id": str(reset),
        "invite": _invite_out(reset, "reset"),
        "login_email": vendor.email,
    }
    text = response.content.decode()
    assert "password" not in text.lower()
    login = login_row(vendor.vendor_id)
    assert login is not None and login.has_usable_password()
    # Looked for apart from the assertion: the hash is never shown.
    leaked = login.password in text
    assert leaked is False


@pytest.mark.django_db
def test_the_reading_changes_nothing(world: World, two_companies: TwoCompanies) -> None:
    """protects=criterion 13: the reading reads. The rows of every table
    are the same before and after, in each of the four states, and one
    statement gives the login, the usable invite and the newest invite;
    fails_when=a request inserts, updates or deletes a row of a fenced table
    of either company, writes an audit entry, sends a statement that changes
    anything, sends more than one statement that names a table of the
    vendor's portal, sends another number of statements in one state than
    in another, or the address accepts a POST;
    no_claim=four vendors of company A, one in each state, and a vendor of
    company B, read by a read-only member and by the admin of company A.
    """
    admin = world.admin
    never = new_vendor(world)
    invited = new_vendor(world)
    invite(admin, invited.vendor_id)
    active = new_vendor(world)
    _use(world, invite(admin, active.vendor_id))
    disabled = new_vendor(world)
    _use(world, invite(admin, disabled.vendor_id))
    set_access(admin, disabled.vendor_id, False)
    states = {
        "none": never.vendor_id,
        "invited": invited.vendor_id,
        "active": active.vendor_id,
        "disabled": disabled.vendor_id,
    }
    clients = [world.client("read_only"), world.client("admin")]

    def everything() -> dict[str, list[tuple[Any, ...]]]:
        """Every row of every fenced table, as each company sees them."""
        rows: dict[str, list[tuple[Any, ...]]] = {}
        for company in (two_companies.a, two_companies.b):
            set_company(company.id)
            for table, found in table_rows().items():
                rows[f"{company.name}: {table}"] = found
        set_company(world.company.id)
        return rows

    before = everything()
    # Counted apart, and compared below as truths: a login's row is never
    # part of what a failure shows.
    rows_of = {table: len(found) for table, found in before.items()}
    assert rows_of["Alder Management: vendor_portal_user"] == 2
    assert rows_of["Alder Management: vendor_portal_invite"] == 3

    counts: set[int] = set()
    for client in clients:
        for state, vendor_id in states.items():
            with CaptureQueriesContext(connection) as captured:
                response = client.get(_url(vendor_id))
            assert response.status_code == 200, state
            assert response.json()["portal"] == state
            sent = [_masked(entry["sql"]) for entry in captured.captured_queries]
            for sql in sent:
                assert not sql.lstrip().upper().startswith(CHANGING), sql[:60]
            # One statement names the two tables of the vendor's portal:
            # the answer is one moment of the database.
            naming = [sql for sql in sent if "vendor_portal_" in sql]
            assert len(naming) == 1, state
            assert "vendor_portal_user" in naming[0]
            assert "vendor_portal_invite" in naming[0]
            counts.add(len(sent))
        # Refused, and nothing written either.
        assert client.get(_url(two_companies.b.vendor_id)).status_code == 404
        assert client.get(_url(MISSING)).status_code == 404
        assert client.post(_url(active.vendor_id), {}).status_code == 405
    # The savepoint, the session, the fence, the staff member, the reading
    # and the savepoint's release: six statements, whatever the state.
    assert counts == {6}

    after = everything()
    assert sorted(after) == sorted(before)
    for table in before:
        same = after[table] == before[table]
        assert same, table

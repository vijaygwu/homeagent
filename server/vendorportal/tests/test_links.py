"""Links and setting a password for a vendor: taking an invite's link, what
a link is for, using it once, and what is stored and what is not (criteria
3 and 4 of docs/specs/m3-5-a-vendors-own-view.md, and the half of 7 that
says a newer invite's password ends a session).

The sibling of `portal/tests/test_links.py`, the owner's, test for test, on
the owner's own cases written for a vendor. What differs: an owner's invite
is spent once the person no longer owns a unit, which has no meaning for a
vendor, and this file has no test of it; in its place a vendor's invite is
spent while its address is not the vendor's own, trimmed and in lower case.
A vendor that is marked inactive can still use its link. And a link signed
for an owner opens nothing here, as one signed here opens nothing of an
owner's.

No test here prints a token, a link or a password. pytest shows the values
of an assertion that failed, and of every call inside it, so no assertion
here holds one of the three, nor a call that takes or gives one: the status,
or the yes or the no, is worked out on a line of its own and the assertion
is made on that. It prints the arguments of a test that failed as well, and
of the function the failure was raised in: so no test is handed one, and
where one is handed to a function that could itself fail, or on to the
database, it is handed as a `NotShown`. What could hold one by a fault, an
audit entry's payload or an answer's body, is held to its names before it
is held to its values. One thing no test here can keep back: where an error
nobody expected is raised inside a function of the server's own, pytest
prints that function's arguments, and `set_password` is handed a password.
"""

import datetime
import logging
from contextlib import ExitStack
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.contrib.sessions.models import Session
from django.core import signing
from django.db import connection

from actions.actor import Actor
from actions.models import CommandResult
from actions.tests.world import World, post_command, table_rows
from audit.models import AuditEntry
from conftest import (
    PASSWORD,
    ApiClient,
    CompanyData,
    TwoCompanies,
    executed,
    run_command,
    staff_actor,
)
from portal import logins as owner_logins
from portal.tests import support as owner_support
from tenancy.context import set_company
from tenancy.models import Vendor
from vendorportal import logins
from vendorportal.models import VendorPortalInvite, VendorPortalUser
from vendorportal.tests.support import (
    NOT_FOUND,
    OTHER_PASSWORD,
    UNAUTHORIZED,
    VENDOR_PASSWORD,
    WRONG,
    VendorOf,
    activate,
    change_vendor,
    insert_invite,
    invite,
    login_row,
    new_email,
    new_vendor,
    set_access,
    signed_in,
    signed_up,
    token_of,
    vendor_login,
    vendor_portal_rows,
)

LINK_PREFIX = "/vendor-portal/activate#token="
NO_STORE = "no-store"
INVITE = "/api/vendor-portal/invite"
ACTIVATE = "/api/vendor-portal/activate"
ME = "/api/vendor-portal/me"
INVOICES = "/api/vendor-portal/invoices"
LOGIN = "/api/vendor-portal/login"
LOGOUT = "/api/vendor-portal/logout"
# The owner's two endpoints for a link, and the owner's own reading.
OWNER_INVITE = "/api/portal/invite"
OWNER_ACTIVATE = "/api/portal/activate"
OWNER_ME = "/api/portal/me"

# Made up here: eleven characters, one fewer than the validators ask for.
REFUSED_PASSWORD = "Zq7!wN3x$Rt"

Rows = dict[str, list[tuple[Any, ...]]]


class NotShown(str):
    """A token, a link or a password where it is handed to a function as an
    argument: where a failure is raised in a function, pytest prints that
    function's arguments, and prints this one as three words. In every
    other way it is the text it was made from."""

    def __repr__(self) -> str:
        return "<not shown>"


def _link(invite_id: UUID) -> str:
    return f"/api/vendor-invites/{invite_id}/link"


def _not_stored(response: Any) -> bool:
    """Whether an answer is marked not to be stored."""
    return NO_STORE in response.headers.get("Cache-Control", "")


def _changed(before: Rows, after: Rows) -> list[str]:
    """The tables whose rows differ between two readings, by name: an
    assertion on it names the tables and shows no row."""
    return sorted(
        table
        for table in before.keys() | after.keys()
        if before.get(table) != after.get(table)
    )


def _shown(token: str) -> int:
    """The status POST /api/vendor-portal/invite answers a token with, in a
    client of its own."""
    return int(ApiClient().post(INVITE, {"token": token}).status_code)


def _used(
    token: str, password: str = VENDOR_PASSWORD, client: ApiClient | None = None
) -> int:
    """The status POST /api/vendor-portal/activate answers a token and a
    password with, in `client` or in a client of its own."""
    return int(activate(client or ApiClient(), token, password).status_code)


def _signed_in(vendor: VendorOf, password: str) -> int:
    """The status a sign-in of the vendor with that password is answered
    with, in a client of its own."""
    response = vendor_login(ApiClient(), vendor.company_id, vendor.email, password)
    return int(response.status_code)


def _owner_client(world: World) -> ApiClient:
    """A client signed in to the owner's portal as the fixture's owner of
    the world's company, whose password is the staff's."""
    client = ApiClient()
    response = owner_support.portal_login(
        client, world.company.id, world.company.owner_email, PASSWORD
    )
    assert response.status_code == 200
    return client


def _their_vendor(company: CompanyData) -> tuple[Actor, VendorOf]:
    """A vendor with an address in a company that is not the world's, made
    by that company's admin, and that admin. That company is left set."""
    set_company(company.id)
    admin = staff_actor(company.admin_id)
    email, name = new_email("theirs"), f"Made-Up Vendor {uuid4().hex[:8]}"
    made = executed(
        "create_vendor", {"name": name, "trade": "plumbing", "email": email}, admin
    )
    return admin, VendorOf(UUID(made["vendor_id"]), email, name, company.id)


def _spent(world: World) -> dict[str, tuple[VendorOf, UUID]]:
    """One invite of each kind that is spent, each the newest invite of a
    vendor of its own, with that vendor. The company is left set.

    The owner's nine kinds but one: a person who no longer owns a unit has
    no sibling here, since nothing of a vendor ends an invite but its
    login, its address and time. In its place stands the vendor's own: an
    address that was changed after the invite was made. And a tenth, which
    the owner's file does not have: an invite made while the login is off,
    which only the condition that the login is on spends."""
    admin = world.admin
    admin_id = world.staff_ids["admin"]
    spent: dict[str, tuple[VendorOf, UUID]] = {}

    # Made seven days and a second ago: it expired a second ago.
    vendor = new_vendor(world)
    spent["expired"] = (
        vendor,
        insert_invite(
            world.company.id,
            vendor.vendor_id,
            vendor.email,
            admin_id,
            datetime.timedelta(days=7, seconds=1),
        ),
    )

    # Used: it set the password the login has.
    vendor = new_vendor(world)
    invite_id = invite(admin, vendor.vendor_id)
    used = _used(token_of(invite_id))
    assert used == 200
    set_company(world.company.id)
    spent["used"] = (vendor, invite_id)

    # Replaced: a newer invite was made by the command a moment later.
    vendor = new_vendor(world)
    invite_id = invite(admin, vendor.vendor_id)
    invite(admin, vendor.vendor_id)
    spent["replaced"] = (vendor, invite_id)

    # Replaced, with days between the two: the older row has a past time.
    vendor = new_vendor(world)
    invite_id = insert_invite(
        world.company.id,
        vendor.vendor_id,
        vendor.email,
        admin_id,
        datetime.timedelta(days=2),
    )
    invite(admin, vendor.vendor_id)
    spent["replaced days later"] = (vendor, invite_id)

    # Made before the access was shut, for a vendor with no password yet.
    vendor = new_vendor(world)
    invite_id = invite(admin, vendor.vendor_id)
    set_access(admin, vendor.vendor_id, False)
    spent["shut"] = (vendor, invite_id)

    # The same, and the access opened again afterwards.
    vendor = new_vendor(world)
    invite_id = invite(admin, vendor.vendor_id)
    set_access(admin, vendor.vendor_id, False)
    set_access(admin, vendor.vendor_id, True)
    spent["shut and opened"] = (vendor, invite_id)

    # A reset invite made before the access of a login with a password was
    # shut and opened again.
    vendor = new_vendor(world)
    signed_up(world, vendor)
    invite_id = invite(admin, vendor.vendor_id)
    set_access(admin, vendor.vendor_id, False)
    set_access(admin, vendor.vendor_id, True)
    spent["reset, shut and opened"] = (vendor, invite_id)

    # Used, and the access then shut and opened again: the login no longer
    # names the invite that set its password, and the invite is spent still.
    vendor = new_vendor(world)
    invite_id = invite(admin, vendor.vendor_id)
    used = _used(token_of(invite_id))
    assert used == 200
    set_company(world.company.id)
    set_access(admin, vendor.vendor_id, False)
    set_access(admin, vendor.vendor_id, True)
    spent["used, shut and opened"] = (vendor, invite_id)

    # The vendor's address was put right after the invite was made: the
    # invite's address is no longer the vendor's.
    vendor = new_vendor(world)
    invite_id = invite(admin, vendor.vendor_id)
    change_vendor(admin, vendor.vendor_id, email=new_email("put-right"))
    spent["address changed"] = (vendor, invite_id)

    # Made while the login is off, after it was turned off. The command
    # refuses such an invite, so the row is written around it.
    vendor = new_vendor(world)
    signed_up(world, vendor)
    set_access(admin, vendor.vendor_id, False)
    refused = run_command("invite_vendor", {"vendor_id": str(vendor.vendor_id)}, admin)
    assert (refused.outcome, refused.error_code) == (
        "rejected_invalid",
        "login_disabled",
    )
    spent["made while shut"] = (
        vendor,
        insert_invite(
            world.company.id,
            vendor.vendor_id,
            vendor.email,
            admin_id,
            datetime.timedelta(0),
        ),
    )
    return spent


def _tampered(token: str) -> dict[str, str]:
    """Tokens that are not this server's links for a vendor: one character
    of each of the three parts of a real one changed, and strings signed
    for something else, an owner's link among them, or not signed at all.
    None of them is the token itself, which the caller holds."""
    payload, stamp, signature = token.split(":")
    company_id, invite_id = logins.read_token(token)
    names = {"c": str(company_id), "i": str(invite_id)}

    def changed(text: str) -> str:
        return ("A" if text[0] != "A" else "B") + text[1:]

    bad = {
        "payload changed": f"{changed(payload)}:{stamp}:{signature}",
        "time changed": f"{payload}:{changed(stamp)}:{signature}",
        "signature changed": f"{payload}:{stamp}:{changed(signature)}",
        "last character changed": token[:-1] + ("A" if token[-1] != "A" else "B"),
        "another salt": signing.dumps(names, salt="vendor-portal.other"),
        # Signed by this server as an owner's link, by the owner's own
        # function, with the vendor's invite and its company in it.
        "the owner's salt": owner_logins.invite_token(company_id, invite_id),
        "no salt": signing.dumps(names),
        "another secret": signing.dumps(
            names, key="not-the-servers-secret", salt=logins.TOKEN_SALT
        ),
        "unsigned": payload,
        "empty": "",
        "not a token": "token",
        # Signed by this server as a vendor's link, and naming nothing that
        # exists.
        "no such invite": logins.invite_token(company_id, uuid4()),
        "no such company": logins.invite_token(uuid4(), invite_id),
        "another shape": signing.dumps(
            {"invite": str(invite_id)}, salt=logins.TOKEN_SALT
        ),
        "not ids": signing.dumps(
            {"c": "company", "i": "invite"}, salt=logins.TOKEN_SALT
        ),
        "a list": signing.dumps(
            [str(company_id), str(invite_id)], salt=logins.TOKEN_SALT
        ),
    }
    return bad


# --- Criterion 4: taking a link ---------------------------------------------------


@pytest.mark.django_db
def test_taking_a_link_is_recorded(world: World) -> None:
    """protects=every link a staff member takes for a vendor leaves their
    name in the audit log, in one entry that names the vendor and the
    invite and holds nothing else;
    fails_when=a link is returned with no entry, the entry's payload holds
    a name beside `vendor_id` and `invite_id`, a link is given to a role or
    a session that may not have it, a role that may not is told whether the
    invite exists, or an answer is not marked not to be stored;
    no_claim=one invite.
    """
    vendor = new_vendor(world)
    invite_id = invite(world.admin, vendor.vendor_id)
    path = _link(invite_id)

    def takings() -> list[tuple[Any, ...]]:
        set_company(world.company.id)
        entries = AuditEntry.objects.filter(
            command_name="take_vendor_link",
            payload__vendor_id=str(vendor.vendor_id),
        ).order_by("occurred_at", "id")
        return [
            (
                entry.actor_type,
                entry.actor_id,
                # The payload by its names, and the values of the two it
                # may hold: a payload that held a link would show no link.
                tuple(sorted(entry.payload)),
                entry.payload.get("vendor_id"),
                entry.payload.get("invite_id"),
                entry.outcome,
                # Every other column is null.
                entry.association_id,
                entry.proposal_id,
                entry.idempotency_key,
                entry.error_code,
                entry.error_detail,
            )
            for entry in entries
        ]

    def request_ids(command_name: str | None = None) -> list[UUID]:
        set_company(world.company.id)
        entries = AuditEntry.objects.all()
        if command_name is not None:
            entries = entries.filter(command_name=command_name)
        return list(entries.values_list("request_id", flat=True))

    assert takings() == []
    expected: list[tuple[Any, ...]] = []
    # Signed in first: a sign-in moves the staff member's last_login.
    clients = {role: world.client(role) for role in ("admin", "manager")}
    for role in ("admin", "manager", "admin"):
        set_company(world.company.id)
        before = table_rows()
        response = clients[role].post(path)
        assert response.status_code == 200, role
        assert _not_stored(response), role
        body = response.json()
        names = set(body)
        assert names == {"path"}, role
        is_a_link = body["path"].startswith(LINK_PREFIX)
        assert is_a_link, role
        # The link is this invite's, and it works.
        token = body["path"].removeprefix(LINK_PREFIX)
        named = logins.read_token(NotShown(token))
        assert named == (world.company.id, invite_id), role
        shown = ApiClient().post(INVITE, {"token": token})
        assert shown.status_code == 200, role
        assert shown.json() == {"name": vendor.name, "email": vendor.email}, role
        # One entry for each taking, naming who took it, and nothing else
        # written.
        expected.append(
            (
                "staff",
                world.staff_ids[role],
                ("invite_id", "vendor_id"),
                str(vendor.vendor_id),
                str(invite_id),
                "executed",
                None,
                None,
                None,
                None,
                None,
            )
        )
        assert takings() == expected
        # Under a request id of its own, which no other entry has.
        taken = request_ids("take_vendor_link")
        assert len(set(taken)) == len(taken) == len(expected)
        everyone = request_ids()
        assert all(everyone.count(request_id) == 1 for request_id in taken)
        after = table_rows()
        gained = len(after.pop("audit_entry")) - len(before.pop("audit_entry"))
        assert gained == 1, role
        changed = _changed(before, after)
        assert changed == [], role

    # The two roles that may not have a link are refused before the invite
    # is looked at: the same answer for one that exists and one that does not.
    for role in ("accountant", "read_only"):
        client = world.client(role)
        for target in (path, _link(uuid4())):
            response = client.post(target)
            assert response.status_code == 403, role
            assert response.json() == {"detail": "forbidden"}
            assert _not_stored(response), role
    # And nothing was written for them: the invite was not looked at.
    assert takings() == expected

    # No session, a vendor's session and an owner's session.
    vendor_client = signed_up(world, vendor)
    assert vendor_client.get(ME).status_code == 200
    owner_client = _owner_client(world)
    assert owner_client.get(OWNER_ME).status_code == 200
    sessions = {
        "none": ApiClient(),
        "a vendor's": vendor_client,
        "an owner's": owner_client,
    }
    for whose, client in sessions.items():
        response = client.post(path)
        assert response.status_code == 401, whose
        assert response.json() == UNAUTHORIZED, whose
        assert _not_stored(response), whose

    # Without the CSRF header a signed-in admin is refused as well.
    no_csrf = world.client("admin").post(path, csrf=False)
    assert no_csrf.status_code == 403
    assert no_csrf.json() == {"detail": "CSRF check Failed"}
    assert _not_stored(no_csrf)

    # An invite's id that is no id is refused for its shape.
    malformed = world.client("admin").post("/api/vendor-invites/not-an-id/link")
    assert malformed.status_code == 422
    assert _not_stored(malformed)

    # None of the refusals left an entry.
    assert takings() == expected


@pytest.mark.django_db
def test_a_spent_invite_has_no_link(world: World, two_companies: TwoCompanies) -> None:
    """Taking a link answers 404 for an invite of another company, an
    expired one, a used one, one a newer invite replaced, one made before
    the access was shut, one made while it was shut, one made before the
    vendor's address was changed, and an id that names nothing; with one
    body, and with nothing written."""
    spent = _spent(world)
    targets = {kind: invite_id for kind, (_, invite_id) in spent.items()}
    assert len(targets) == 10
    targets["no such invite"] = uuid4()
    # Another company's: one that was used there, and one that is usable
    # there, which its own admin can take.
    their_admin, theirs = _their_vendor(two_companies.b)
    used_there = invite(their_admin, theirs.vendor_id)
    used = _used(token_of(used_there))
    assert used == 200
    set_company(two_companies.b.id)
    usable_there = invite(their_admin, theirs.vendor_id)
    targets["another company's"] = used_there
    targets["another company's, usable"] = usable_there
    their_client = ApiClient()
    assert their_client.login(two_companies.b.admin_email).status_code == 200
    assert their_client.post(_link(usable_there)).status_code == 200

    client = world.client("manager")
    set_company(world.company.id)
    before = table_rows()
    for kind, invite_id in targets.items():
        response = client.post(_link(invite_id))
        assert response.status_code == 404, kind
        assert response.json() == NOT_FOUND, kind
        assert _not_stored(response), kind
    set_company(world.company.id)
    changed = _changed(before, table_rows())
    assert changed == []


# --- Criterion 4: what is stored, and what is logged ------------------------------


@dataclass(frozen=True)
class Flow:
    """What one vendor's way through two links left to look for: an invite,
    its link and its use, and then a reset, each step over HTTP."""

    vendor: VendorOf
    # Of the two calls of invite_vendor, the first for a new login and the
    # second for a reset: the invite each made, the audit entry of the call
    # and the result it answered with.
    invite_ids: tuple[str, ...]
    audit_ids: tuple[str, ...]
    results: tuple[dict[str, Any], ...]
    # The two links as the staff member was handed them, and their tokens:
    # no part of what is printed of a flow.
    paths: tuple[str, ...] = field(repr=False)
    tokens: tuple[str, ...] = field(repr=False)

    def secrets(self) -> dict[str, str]:
        """Everything that must be stored and logged nowhere, by a name
        that can be shown: each token whole, the part of it that names its
        invite and its signature, each link, and every password that was
        typed, the refused and the wrong one among them. Each is handed on
        as a text that is not shown."""
        texts = {
            "first password": VENDOR_PASSWORD,
            "second password": OTHER_PASSWORD,
            "refused password": REFUSED_PASSWORD,
            "wrong password": WRONG,
        }
        for which, path, token in zip(
            ("first", "second"), self.paths, self.tokens, strict=True
        ):
            first_part, _, signature = token.split(":")
            texts[f"{which} link"] = path
            texts[f"{which} token"] = token
            texts[f"{which} token's first part"] = first_part
            texts[f"{which} token's signature"] = signature
        return {what: NotShown(text) for what, text in texts.items()}


def _whole_flow(world: World) -> Flow:
    """Take one vendor through two links, each step over HTTP: as a manager
    the invite and the taking of its link, twice; then what the link is
    for, a password the validators refuse, the password that is set, the
    vendor's own reading, the same link once more, signing out, a wrong
    password and the right one. The second round is a reset. The company is
    left set to the world's."""
    vendor = new_vendor(world)
    manager = world.client("manager")
    vendor_client = ApiClient()
    invite_ids, audit_ids, results, paths, tokens = [], [], [], [], []
    for kind, password in (("new", VENDOR_PASSWORD), ("reset", OTHER_PASSWORD)):
        invited = post_command(
            manager, "invite_vendor", {"vendor_id": str(vendor.vendor_id)}
        )
        assert invited.status_code == 200, kind
        answer = invited.json()
        result = answer["result"]
        result_names = set(result)
        assert result_names == {"invite_id", "expires_at", "kind"}, kind
        assert result["kind"] == kind
        link = _link(UUID(result["invite_id"]))
        taken = manager.post(link)
        assert taken.status_code == 200, kind
        path = taken.json()["path"]
        token = path.removeprefix(LINK_PREFIX)
        # The part that names the invite is the same every time the link is
        # taken, and is long enough to be looked for.
        first_part = token.split(":")[0]
        again = manager.post(link).json()["path"].removeprefix(LINK_PREFIX)
        same_first_part = again.split(":")[0] == first_part
        assert same_first_part, kind
        length = len(first_part)
        assert length > 40, kind

        statuses = {
            "what the link is for": _shown(token),
            "a refused password": _used(token, REFUSED_PASSWORD, vendor_client),
            "the password": _used(token, password, vendor_client),
            "the vendor's reading": vendor_client.get(ME).status_code,
            "the link once more": _used(token, password),
            "signing out": vendor_client.post(LOGOUT).status_code,
            "a wrong password": _signed_in(vendor, WRONG),
            "the right password": _signed_in(vendor, password),
        }
        assert statuses == {
            "what the link is for": 200,
            "a refused password": 400,
            "the password": 200,
            "the vendor's reading": 200,
            "the link once more": 404,
            "signing out": 204,
            "a wrong password": 401,
            "the right password": 200,
        }, kind
        invite_ids.append(result["invite_id"])
        audit_ids.append(answer["audit_id"])
        results.append(result)
        paths.append(path)
        tokens.append(token)
    set_company(world.company.id)
    return Flow(
        vendor,
        tuple(invite_ids),
        tuple(audit_ids),
        tuple(results),
        tuple(paths),
        tuple(tokens),
    )


def _tables_holding(texts: dict[str, str]) -> tuple[list[str], list[tuple[str, str]]]:
    """Every table of the database, and (table, name) for each table a row
    of which, written out as text, holds one of `texts`: the name the text
    is given under, never the text."""
    held: list[tuple[str, str]] = []
    columns = ", ".join(
        ["coalesce(bool_or(strpos(t::text, %s) > 0), false)"] * len(texts)
    )
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
            "ORDER BY table_name"
        )
        tables = [str(name) for (name,) in cursor.fetchall()]
        for table in tables:
            cursor.execute(f'SELECT {columns} FROM "{table}" t', list(texts.values()))
            found = cursor.fetchone()
            held.extend(
                (table, what) for what, there in zip(texts, found, strict=True) if there
            )
    return tables, held


@pytest.mark.django_db
def test_link_is_stored_nowhere(world: World) -> None:
    """protects=a vendor's link, its token and a password cannot be read
    back out of the database: not out of a command's stored result, not
    out of the audit log, not out of any other table;
    fails_when=the part of a token that names its invite, a token, a link
    or a password that was typed is found in a row of any table, the
    stored result of `invite_vendor` holds more than its three names, or an
    audit entry of the three writers holds a name it should not;
    no_claim=the tables as the app role reads them, with the company set;
    the server's log lines are held by the next test.
    """
    flow = _whole_flow(world)
    vendor_id = str(flow.vendor.vendor_id)

    # The search can find what is there: each of the three tables names
    # both invites by their ids.
    named = ("command_result", "audit_entry", "vendor_portal_invite")
    invites = dict(zip(("first invite", "second invite"), flow.invite_ids, strict=True))
    every_table, held = _tables_holding(invites)
    assert set(named) <= set(every_table)
    assert {
        "vendor_portal_user",
        "django_session",
        "axes_accesslog",
        "axes_accessattempt",
    } <= set(every_table)
    assert {(table, what) for table in named for what in invites} <= set(held)
    # And no table at all holds a token, the part of one that names its
    # invite, its signature, a link or a password.
    secrets = flow.secrets()
    assert len(secrets) == 12
    _, held = _tables_holding(secrets)
    assert held == []

    # The stored result of each invite is the result it answered with: the
    # invite, when it ends and what it is for, and no more.
    for audit_id, result in zip(flow.audit_ids, flow.results, strict=True):
        kept = CommandResult.objects.get(audit_id=audit_id)
        assert kept.command_name == "invite_vendor"
        # A row with no result has no names, and fails on the next line.
        kept_result: dict[str, Any] = kept.result or {}
        kept_names = set(kept_result)
        assert kept_names == {"invite_id", "expires_at", "kind"}
        is_the_answer = kept_result == result
        assert is_the_answer

    # What the three writers stored says who, which vendor and which invite,
    # and no more: four entries for each of the two links, the refused
    # password and the second use of each link having left none.
    entries = list(
        AuditEntry.objects.filter(
            command_name__in=(
                "invite_vendor",
                "take_vendor_link",
                "activate_vendor_login",
            ),
            payload__vendor_id=vendor_id,
        ).order_by("occurred_at", "id")
    )
    round_names = [
        ("invite_vendor", ("vendor_id",)),
        ("take_vendor_link", ("invite_id", "vendor_id")),
        ("take_vendor_link", ("invite_id", "vendor_id")),
        ("activate_vendor_login", ("invite_id", "kind", "vendor_id")),
    ]
    stored_names = [
        (entry.command_name, tuple(sorted(entry.payload))) for entry in entries
    ]
    assert stored_names == round_names * 2
    # Held to their names above, the payloads are now held to their values.
    first, second = flow.invite_ids
    assert [entry.payload for entry in entries] == [
        {"vendor_id": vendor_id},
        {"vendor_id": vendor_id, "invite_id": first},
        {"vendor_id": vendor_id, "invite_id": first},
        {"vendor_id": vendor_id, "invite_id": first, "kind": "new"},
        {"vendor_id": vendor_id},
        {"vendor_id": vendor_id, "invite_id": second},
        {"vendor_id": vendor_id, "invite_id": second},
        {"vendor_id": vendor_id, "invite_id": second, "kind": "reset"},
    ]
    assert [entry.outcome for entry in entries] == ["executed"] * 8


def _flow_and_its_log_lines(
    world: World, caplog: pytest.LogCaptureFixture, canary: str
) -> tuple[Flow, list[str]]:
    """Run `_whole_flow` with every logger at DEBUG, after one line of the
    test's own that holds `canary` as an argument, and give the flow and
    everything that was logged meanwhile: for each record its message as a
    handler writes it, its arguments, and everything else it carries; and
    the text pytest formatted.

    A failure of the test that reads the lines must not print them: a line
    that held a secret would be shown with it. So for the length of the
    flow only pytest's own handlers stand on the root logger, and the
    console's writes nothing to the captured error output; and afterwards
    what pytest's handlers kept is taken out of them, so that its report of
    a failure has no log to show."""
    root = logging.getLogger()
    pytests_own = type(caplog.handler)
    try:
        with pytest.MonkeyPatch.context() as patch, ExitStack() as levels:
            patch.setattr(
                root,
                "handlers",
                [
                    handler
                    for handler in root.handlers
                    if isinstance(handler, pytests_own)
                ],
            )
            levels.enter_context(caplog.at_level(logging.DEBUG))
            # A logger with a level of its own would keep its DEBUG lines
            # back.
            for name, logger in list(logging.root.manager.loggerDict.items()):
                if isinstance(logger, logging.Logger):
                    levels.enter_context(caplog.at_level(logging.DEBUG, logger=name))
            logging.getLogger("vendorportal.tests.links").debug(
                "a line of the test's own: %s", canary
            )
            flow = _whole_flow(world)
            lines = [caplog.text]
            for record in caplog.records:
                lines.extend((record.getMessage(), str(record.args), str(vars(record))))
    finally:
        # Also where the flow itself failed: its lines are not shown either.
        for handler in root.handlers:
            if isinstance(handler, pytests_own):
                handler.reset()
    return flow, lines


@pytest.mark.django_db
def test_no_token_link_or_password_is_in_a_log_line(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    """protects=nothing the server logs while a vendor is invited, a link
    is taken, shown, refused a password, used, used again and reset, and
    the vendor signs out and in, holds a token, a link or a password;
    fails_when=a token, the part of it that names its invite, its
    signature, a link or a password that was typed, the refused and the
    wrong one among them, is in the message, the arguments or anything
    else of a log record of any logger at DEBUG or above;
    no_claim=the loggers of this process as the tests configure them, with
    DEBUG off in the settings, where the database's statements are not
    logged; what a web server in front of the app writes is not seen, and
    a link's token stands after `#`, which a browser sends to no server.
    """
    canary = uuid4().hex
    flow, lines = _flow_and_its_log_lines(world, caplog, canary)

    # The capture sees a DEBUG line with its argument, and the server's own
    # lines of this flow: the refusals of the activations name their path,
    # and so do the lockout's lines of the four sign-ins, which stand
    # nearest to a password.
    canary_seen = any(canary in line for line in lines)
    assert canary_seen
    refusals_seen = sum(ACTIVATE in line for line in lines)
    assert refusals_seen >= 4
    sign_ins_seen = sum("AXES" in line and LOGIN in line for line in lines)
    assert sign_ins_seen >= 4

    secrets = flow.secrets()
    assert len(secrets) == 12
    held = sorted(
        what for what, text in secrets.items() if any(text in line for line in lines)
    )
    assert held == []


# --- Criterion 3: a link works once -------------------------------------------------


@pytest.mark.django_db
def test_invite_works_once(world: World, two_companies: TwoCompanies) -> None:
    """protects=a link sets one password, once, within seven days, and only
    while it is the newest and its address is still the vendor's;
    fails_when=a used, expired, replaced or shut link, one made before the
    vendor's address was changed, a tampered one, one signed for an owner
    or one that names another company is accepted, or the answers differ in
    a way that tells them apart;
    no_claim=expired and older invites are rows inserted with past times.
    """
    # A usable invite, to tamper with and to prove the endpoints work.
    usable_vendor = new_vendor(world)
    usable_id = invite(world.admin, usable_vendor.vendor_id)
    usable = token_of(usable_id)
    dead = {
        f"spent: {kind}": token_of(invite_id)
        for kind, (_, invite_id) in _spent(world).items()
    }
    tampered = _tampered(NotShown(usable))
    dead.update({f"tampered: {kind}": token for kind, token in tampered.items()})
    usable_is_among_them = usable in dead.values()
    assert usable_is_among_them is False
    # Signed by this server as a vendor's link, with the ids of two
    # companies in one token: this invite under another company's id, and
    # another company's usable invite under this company's.
    their_admin, theirs = _their_vendor(two_companies.b)
    their_usable = invite(their_admin, theirs.vendor_id)
    dead["crossed: this invite, another company"] = logins.invite_token(
        two_companies.b.id, usable_id
    )
    dead["crossed: another company's invite, this company"] = logins.invite_token(
        world.company.id, their_usable
    )
    count = len(dead)
    assert count == 10 + 16 + 2

    set_company(world.company.id)
    before = vendor_portal_rows()
    sessions = Session.objects.count()
    answers = set()
    for kind, token in dead.items():
        for path, body in (
            (INVITE, {"token": token}),
            (ACTIVATE, {"token": token, "password": VENDOR_PASSWORD}),
        ):
            client = ApiClient()
            response = client.post(path, body)
            assert response.status_code == 404, (kind, path)
            assert response.json() == NOT_FOUND, (kind, path)
            assert _not_stored(response), (kind, path)
            assert "sessionid" not in client.client.cookies, (kind, path)
            assert client.get(ME).status_code == 401, (kind, path)
            # Nothing tells one dead link from another: the same bytes and
            # the same headers, but for the CSRF cookie a client is given
            # and the second the answer was written in, which `Expires`
            # holds.
            headers = {
                name: value
                for name, value in response.headers.items()
                if name not in ("Set-Cookie", "Expires")
            }
            answers.add((response.content, tuple(sorted(headers.items()))))
    distinct = len(answers)
    assert distinct == 1
    # No dead link made or changed a login, used up an invite, or opened a
    # session.
    set_company(world.company.id)
    changed = _changed(before, vendor_portal_rows())
    assert changed == []
    assert Session.objects.count() == sessions
    # The other company's invite is as usable as it was, under its own id.
    theirs_shown = _shown(logins.invite_token(two_companies.b.id, their_usable))
    assert theirs_shown == 200

    # The usable link was not harmed by any of that: it says whose password
    # it sets, and sets it once.
    shown = ApiClient().post(INVITE, {"token": usable})
    assert shown.status_code == 200
    assert _not_stored(shown)
    assert shown.json() == {"name": usable_vendor.name, "email": usable_vendor.email}
    used = _used(usable)
    assert used == 200
    set_company(world.company.id)
    after_use = vendor_portal_rows()
    for path, body in (
        (INVITE, {"token": usable}),
        (ACTIVATE, {"token": usable, "password": OTHER_PASSWORD}),
    ):
        again = ApiClient().post(path, body)
        assert again.status_code == 404, path
        assert again.json() == NOT_FOUND, path
    set_company(world.company.id)
    changed = _changed(after_use, vendor_portal_rows())
    assert changed == []
    # The password is the one the first use set.
    with_the_first = _signed_in(usable_vendor, VENDOR_PASSWORD)
    with_the_second = _signed_in(usable_vendor, OTHER_PASSWORD)
    assert (with_the_first, with_the_second) == (200, 401)


@pytest.mark.django_db
def test_an_invite_lasts_seven_days_and_the_newest_wins(world: World) -> None:
    """An invite made almost seven days ago still works. Of two invites
    made at the same instant the one with the greater id is the newest, and
    the other is spent."""
    admin_id = world.staff_ids["admin"]
    vendor = new_vendor(world)
    old = insert_invite(
        world.company.id,
        vendor.vendor_id,
        vendor.email,
        admin_id,
        datetime.timedelta(days=6, hours=23),
    )
    assert logins.usable_invite(vendor.vendor_id) is not None
    used = _used(token_of(old))
    assert used == 200
    set_company(world.company.id)

    twin = new_vendor(world)
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO vendor_portal_invite "
            "(company_id, vendor_id, email, invited_by_id) "
            "VALUES (%s, %s, %s, %s), (%s, %s, %s, %s) RETURNING id, created_at",
            [world.company.id, twin.vendor_id, twin.email, admin_id] * 2,
        )
        (first, first_at), (second, second_at) = cursor.fetchall()
    assert first_at == second_at
    older, newer = sorted((first, second))
    usable = logins.usable_invite(twin.vendor_id)
    assert usable is not None and usable.id == newer
    used = _used(token_of(older))
    assert used == 404
    set_company(world.company.id)
    assert login_row(twin.vendor_id) is None
    used = _used(token_of(newer))
    assert used == 200


@pytest.mark.django_db
def test_a_token_has_no_age_of_its_own(world: World) -> None:
    """The invite's row decides how long a link works, and the token has no
    age of its own: a token that was signed four hundred days ago opens an
    invite that is usable today, and one signed this moment opens nothing
    of an invite that expired a second ago."""
    admin_id = world.staff_ids["admin"]
    vendor = new_vendor(world)
    invite_id = invite(world.admin, vendor.vendor_id)
    fresh = token_of(invite_id)
    signed_at = signing.b62_decode(fresh.split(":")[1])
    long_ago = signed_at - 400 * 24 * 60 * 60
    with pytest.MonkeyPatch.context() as patch:
        # The signer reads the clock for the token's second part and for
        # nothing else of this call.
        patch.setattr("django.core.signing.time.time", lambda: float(long_ago))
        old = logins.invite_token(world.company.id, invite_id)
    old_parts, fresh_parts = old.split(":"), fresh.split(":")
    same_invite = old_parts[0] == fresh_parts[0]
    assert same_invite
    assert signing.b62_decode(old_parts[1]) == long_ago
    named = logins.read_token(NotShown(old))
    assert named == (world.company.id, invite_id)
    shown = _shown(old)
    assert shown == 200
    used = _used(old)
    assert used == 200

    # And the reverse: a token signed now, for an invite of the past.
    set_company(world.company.id)
    late = new_vendor(world)
    expired = insert_invite(
        world.company.id,
        late.vendor_id,
        late.email,
        admin_id,
        datetime.timedelta(days=7, seconds=1),
    )
    token = token_of(expired)
    statuses = (_shown(token), _used(token))
    assert statuses == (404, 404)


# --- Criterion 3: the two portals' links, and the vendor's own address --------------


@pytest.mark.django_db
def test_a_link_signed_for_one_portal_opens_nothing_of_the_other(world: World) -> None:
    """protects=a link is the vendor's portal's or the owner's, never both:
    a token signed with the owner's salt that names a usable vendor's
    invite and its company is refused here, and a token signed with the
    vendor's salt that names a usable owner's invite and its company is
    refused by the owner's portal;
    fails_when=one of the two crossed tokens is told whose password it
    sets, or sets one, at either portal, or anything is written for it;
    no_claim=one company, one vendor and one owner; each crossed token is
    made by the other module's own `invite_token`.
    """
    company_id = world.company.id
    vendor = new_vendor(world)
    vendor_invite = invite(world.admin, vendor.vendor_id)
    owner = owner_support.new_owner(world)
    owner_invite = owner_support.invite(world.admin, owner.person_id)
    assert logins.usable_invite(vendor.vendor_id) is not None
    assert owner_logins.usable_invite(owner.person_id) is not None

    crossed = {
        "the owner's salt, a vendor's invite": owner_logins.invite_token(
            company_id, vendor_invite
        ),
        "the vendor's salt, an owner's invite": logins.invite_token(
            company_id, owner_invite
        ),
    }
    # Each is refused where its salt is not the portal's, and at the other
    # portal names an invite that portal does not have.
    portals = {
        "the vendor's": (INVITE, ACTIVATE, ME, VENDOR_PASSWORD),
        "the owner's": (
            OWNER_INVITE,
            OWNER_ACTIVATE,
            OWNER_ME,
            owner_support.OWNER_PASSWORD,
        ),
    }
    before = table_rows()
    sessions = Session.objects.count()
    for kind, token in crossed.items():
        for portal, (shows, uses, reads, password) in portals.items():
            for path, body in (
                (shows, {"token": token}),
                (uses, {"token": token, "password": password}),
            ):
                client = ApiClient()
                response = client.post(path, body)
                assert response.status_code == 404, (kind, portal, path)
                assert response.json() == NOT_FOUND, (kind, portal, path)
                assert _not_stored(response), (kind, portal, path)
                assert "sessionid" not in client.client.cookies, (kind, portal)
                assert client.get(reads).status_code == 401, (kind, portal)
    set_company(company_id)
    changed = _changed(before, table_rows())
    assert changed == []
    assert Session.objects.count() == sessions
    assert login_row(vendor.vendor_id) is None
    assert owner_support.login_row(owner.person_id) is None

    # Both invites were usable all along: each opens at its own portal,
    # under its own salt, and sets a password there.
    own = logins.invite_token(company_id, vendor_invite)
    owners_own = owner_logins.invite_token(company_id, owner_invite)
    statuses = {
        "the vendor's link is shown": _shown(own),
        "the owner's link is shown": ApiClient()
        .post(OWNER_INVITE, {"token": owners_own})
        .status_code,
        "the vendor's link is used": _used(own),
        "the owner's link is used": owner_support.activate(
            ApiClient(), owners_own
        ).status_code,
    }
    assert set(statuses.values()) == {200}, statuses

    # The two modules sign under two names, the spec's.
    assert logins.TOKEN_SALT == "vendor-portal.invite"
    assert owner_logins.TOKEN_SALT == "portal.invite"
    assert logins.ACTIVATE_PATH == "/vendor-portal/activate"


@pytest.mark.django_db
def test_a_link_made_before_the_address_was_changed_opens_nothing(
    world: World,
) -> None:
    """protects=a link made for an address that was put right opens
    nothing: an invite is usable only while its address is the vendor's,
    trimmed and in lower case;
    fails_when=after `update_vendor` gave the vendor another address the
    link is shown, used or taken; or the address put back, with no newer
    invite, does not make it work again, which is the spec's known limit,
    pinned here; or an address that differs from the invite's only by
    capitals and by spaces around it counts as another;
    no_claim=the address with capitals and spaces is written around the
    commands, since `update_vendor` stores an address in lower case.
    """
    admin = world.admin
    manager = world.client("manager")
    vendor = new_vendor(world)
    invite_id = invite(admin, vendor.vendor_id)
    token = token_of(invite_id)
    is_shown = {"name": vendor.name, "email": vendor.email}

    def opens() -> tuple[int, int]:
        """What the link's page and the staff member who takes the link are
        answered with."""
        set_company(world.company.id)
        return _shown(token), manager.post(_link(invite_id)).status_code

    def usable_id() -> UUID | None:
        set_company(world.company.id)
        usable = logins.usable_invite(vendor.vendor_id)
        return None if usable is None else usable.id

    assert opens() == (200, 200)
    assert usable_id() == invite_id

    # The address is put right: the link opens nothing, at both endpoints
    # and for the staff, each with the one answer and with nothing written.
    moved = new_email("moved")
    change_vendor(admin, vendor.vendor_id, email=moved)
    assert usable_id() is None
    before = table_rows()
    sessions = Session.objects.count()
    for path, body in (
        (INVITE, {"token": token}),
        (ACTIVATE, {"token": token, "password": VENDOR_PASSWORD}),
    ):
        client = ApiClient()
        response = client.post(path, body)
        assert response.status_code == 404, path
        assert response.json() == NOT_FOUND, path
        assert _not_stored(response), path
        assert "sessionid" not in client.client.cookies, path
    taken = manager.post(_link(invite_id))
    assert taken.status_code == 404
    assert taken.json() == NOT_FOUND
    set_company(world.company.id)
    changed = _changed(before, table_rows())
    assert changed == []
    assert Session.objects.count() == sessions
    assert login_row(vendor.vendor_id) is None

    # The known limit: the address is put back within the invite's seven
    # days and no newer invite was made, and the same link works again.
    change_vendor(admin, vendor.vendor_id, email=vendor.email)
    assert usable_id() == invite_id
    assert opens() == (200, 200)
    again = ApiClient().post(INVITE, {"token": token})
    assert again.json() == is_shown

    # The same address with capitals, and with spaces around it, as only a
    # row written around the commands can hold it, is still the vendor's.
    set_company(world.company.id)
    Vendor.objects.filter(pk=vendor.vendor_id).update(
        email=f"  {vendor.email.upper()} "
    )
    assert usable_id() == invite_id
    assert opens() == (200, 200)

    # With a newer invite, made for the new address, the older link is
    # spent for good: putting the address back spends the newer one too,
    # and leaves the vendor with no usable invite.
    change_vendor(admin, vendor.vendor_id, email=moved)
    newer = invite(admin, vendor.vendor_id)
    newer_token = token_of(newer)
    assert usable_id() == newer
    assert opens() == (404, 404)
    change_vendor(admin, vendor.vendor_id, email=vendor.email)
    assert usable_id() is None
    statuses = (*opens(), _shown(newer_token), _used(newer_token))
    assert statuses == (404, 404, 404, 404)
    # The newer one works once the address is the one it was made for.
    change_vendor(admin, vendor.vendor_id, email=moved)
    assert usable_id() == newer
    client = ApiClient()
    used = _used(newer_token, client=client)
    assert used == 200
    assert client.get(ME).json()["email"] == moved
    set_company(world.company.id)
    login = login_row(vendor.vendor_id)
    assert login is not None
    assert (login.email, login.password_invite_id) == (moved, newer)


@pytest.mark.django_db
def test_a_vendor_marked_inactive_can_still_use_its_link(world: World) -> None:
    """Whether a vendor is marked active plays no part in a link: a vendor
    that was marked inactive after its invite, and one that was marked so
    before it, are each handed their link, told whose it is, and set a
    password with it; and the vendor stays marked as it was."""
    admin = world.admin
    after_invite = new_vendor(world)
    first = invite(admin, after_invite.vendor_id)
    change_vendor(admin, after_invite.vendor_id, is_active=False)
    before_invite = new_vendor(world)
    change_vendor(admin, before_invite.vendor_id, is_active=False)
    second = invite(admin, before_invite.vendor_id)

    manager = world.client("manager")
    for case, vendor, invite_id in (
        ("marked after the invite", after_invite, first),
        ("marked before the invite", before_invite, second),
    ):
        set_company(world.company.id)
        assert Vendor.objects.get(pk=vendor.vendor_id).is_active is False, case
        usable = logins.usable_invite(vendor.vendor_id)
        assert usable is not None and usable.id == invite_id, case
        taken = manager.post(_link(invite_id))
        assert taken.status_code == 200, case
        token = taken.json()["path"].removeprefix(LINK_PREFIX)
        shown = ApiClient().post(INVITE, {"token": token})
        assert shown.status_code == 200, case
        assert shown.json() == {"name": vendor.name, "email": vendor.email}, case
        client = ApiClient()
        used = _used(token, client=client)
        assert used == 200, case
        assert client.get(ME).status_code == 200, case
        set_company(world.company.id)
        login = login_row(vendor.vendor_id)
        assert login is not None and login.is_active, case
        assert login.password_invite_id == invite_id, case
        # The link changed nothing of the vendor, and is used up as any is.
        assert Vendor.objects.get(pk=vendor.vendor_id).is_active is False, case
        again = _shown(token)
        assert again == 404, case


# --- Criteria 3 and 4: setting a password -------------------------------------------


@pytest.mark.django_db
def test_activation_creates_the_login_and_signs_in(world: World) -> None:
    """A usable link and a good password make the login with the invite's
    email, answer as GET /api/vendor-portal/me does, and leave a session."""
    vendor = new_vendor(world)
    # The vendor's address with capitals and with spaces around it, as only
    # a row written around the commands can hold it: the invite holds it
    # trimmed and in lower case, and the login gets the invite's.
    Vendor.objects.filter(pk=vendor.vendor_id).update(
        email=f"  {vendor.email.upper()} "
    )
    invite_id = invite(world.admin, vendor.vendor_id)
    assert VendorPortalInvite.objects.get(pk=invite_id).email == vendor.email
    assert login_row(vendor.vendor_id) is None
    token = token_of(invite_id)
    # The link's page is told the vendor's name and the invite's email, and
    # the staff's reading of the vendor says a link waits.
    shown = ApiClient().post(INVITE, {"token": token})
    assert shown.status_code == 200
    assert shown.json() == {"name": vendor.name, "email": vendor.email}
    read = world.client("read_only").get(f"/api/vendors/{vendor.vendor_id}/portal")
    assert read.status_code == 200
    state = read.json()
    assert (state["portal"], state["invite"]["id"], state["login_email"]) == (
        "invited",
        str(invite_id),
        None,
    )
    set_company(world.company.id)

    client = ApiClient()
    response = activate(client, token)
    assert response.status_code == 200
    assert _not_stored(response)
    expected = {
        "vendor": {"name": vendor.name},
        "email": vendor.email,
        "company": {"id": str(world.company.id), "name": world.company.name},
    }
    assert response.json() == expected
    cookie = response.cookies["sessionid"]
    flags = (cookie["httponly"], cookie["samesite"])
    assert flags == (True, "Lax")

    me = client.get(ME)
    assert me.status_code == 200
    assert me.json() == expected
    assert _not_stored(me)

    set_company(world.company.id)
    login = login_row(vendor.vendor_id)
    assert login is not None
    assert (login.email, login.is_active, login.password_invite_id) == (
        vendor.email,
        True,
        invite_id,
    )
    assert login.company_id == world.company.id
    is_hashed = login.password.startswith("argon2")
    is_the_password = login.check_password(VENDOR_PASSWORD)
    assert (is_hashed, is_the_password) == (True, True)
    assert login.access_changed_at is None
    assert login.last_login is not None
    assert VendorPortalUser.objects.filter(vendor_id=vendor.vendor_id).count() == 1


@pytest.mark.django_db
def test_using_a_link_ends_the_session_the_client_had(world: World) -> None:
    """Setting a password with a link signs the vendor in, whoever the
    browser was signed in as before: a staff member's session in that
    client is ended, for good, and so is an owner's."""
    vendor = new_vendor(world)
    signed_as_staff = world.client("admin")
    staff_key = signed_as_staff.client.cookies["sessionid"].value
    assert signed_as_staff.get("/api/me").status_code == 200
    set_company(world.company.id)
    used = _used(
        token_of(invite(world.admin, vendor.vendor_id)), client=signed_as_staff
    )
    assert used == 200
    assert signed_as_staff.get(ME).json()["email"] == vendor.email
    assert signed_as_staff.get("/api/me").status_code == 401
    assert signed_as_staff.get("/api/vendors").status_code == 401
    # The staff session is gone for good, not just from this client.
    assert not Session.objects.filter(session_key=staff_key).exists()
    thief = ApiClient()
    thief.client.cookies["sessionid"] = staff_key
    assert thief.get("/api/me").status_code == 401

    # The same in a client that is signed in as an owner.
    set_company(world.company.id)
    second = new_vendor(world)
    signed_as_owner = _owner_client(world)
    owner_key = signed_as_owner.client.cookies["sessionid"].value
    assert signed_as_owner.get(OWNER_ME).status_code == 200
    set_company(world.company.id)
    used = _used(
        token_of(invite(world.admin, second.vendor_id)), client=signed_as_owner
    )
    assert used == 200
    assert signed_as_owner.get(ME).json()["email"] == second.email
    assert signed_as_owner.get(OWNER_ME).status_code == 401
    assert not Session.objects.filter(session_key=owner_key).exists()

    # A link that opens nothing ends nothing.
    staff_client = world.client("accountant")
    set_company(world.company.id)
    dead = _used(logins.invite_token(world.company.id, uuid4()), client=staff_client)
    assert dead == 404
    assert staff_client.get("/api/me").status_code == 200


@pytest.mark.django_db
def test_activation_is_audited_without_secrets(world: World) -> None:
    """protects=setting a password leaves one record, by the system actor,
    that names the vendor, the invite and what the invite was for, and
    holds no secret;
    fails_when=no entry is written, more than one is, its payload holds a
    name beside `vendor_id`, `invite_id` and `kind`, or the entry's row
    holds the password, the token or a part of the token;
    no_claim=one invite of each kind.
    """
    vendor = new_vendor(world)

    def entries() -> list[AuditEntry]:
        set_company(world.company.id)
        return list(
            AuditEntry.objects.filter(
                command_name="activate_vendor_login",
                payload__vendor_id=str(vendor.vendor_id),
            ).order_by("occurred_at", "id")
        )

    assert entries() == []
    for kind, password in (("new", VENDOR_PASSWORD), ("reset", OTHER_PASSWORD)):
        set_company(world.company.id)
        invite_id = invite(world.admin, vendor.vendor_id)
        token = token_of(invite_id)
        before = table_rows()
        used = _used(token, password)
        assert used == 200, kind

        written = entries()
        assert len(written) == (1 if kind == "new" else 2), kind
        entry = written[-1]
        assert (entry.actor_type, entry.actor_id, entry.outcome) == (
            "system",
            None,
            "executed",
        )
        # Its names first, so that a payload with a secret would show none.
        payload_names = sorted(entry.payload)
        assert payload_names == ["invite_id", "kind", "vendor_id"], kind
        assert entry.payload == {
            "vendor_id": str(vendor.vendor_id),
            "invite_id": str(invite_id),
            "kind": kind,
        }
        assert (entry.idempotency_key, entry.error_code, entry.error_detail) == (
            None,
            None,
            None,
        )
        assert entry.association_id is None and entry.proposal_id is None
        # Under a request id of its own, which no other entry has.
        assert AuditEntry.objects.filter(request_id=entry.request_id).count() == 1
        # Exactly one entry, and beside it only the login changed.
        after = table_rows()
        gained = len(after.pop("audit_entry")) - len(before.pop("audit_entry"))
        assert gained == 1, kind
        changed = _changed(before, after)
        assert changed == ["vendor_portal_user"], kind
        # No column of the entry holds the password or any part of the token.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT t::text FROM audit_entry t WHERE t.id = %s", [entry.id]
            )
            (row_text,) = cursor.fetchone()
        parts = {"password": password, "token": token}
        parts.update(zip(("first part", "time", "signature"), token.split(":")))
        held = sorted(what for what, text in parts.items() if text in row_text)
        assert held == [], kind

        # The same link again writes nothing.
        again = _used(token, password)
        assert again == 404, kind
        assert len(entries()) == len(written)


@pytest.mark.django_db
def test_a_reset_link_replaces_the_password(world: World) -> None:
    """Using a reset link replaces the password: the old one answers 401,
    the new one 200, and a session opened with the old one answers 401."""
    vendor = new_vendor(world)
    old_session = signed_up(world, vendor)
    assert old_session.get(ME).status_code == 200
    set_company(world.company.id)
    first = login_row(vendor.vendor_id)
    assert first is not None

    reset = invite(world.admin, vendor.vendor_id)
    new_session = ApiClient()
    used = _used(token_of(reset), OTHER_PASSWORD, new_session)
    assert used == 200

    set_company(world.company.id)
    login = login_row(vendor.vendor_id)
    assert login is not None
    assert (login.id, login.email) == (first.id, vendor.email)
    assert login.password_invite_id == reset
    is_replaced = login.password != first.password
    assert is_replaced
    assert VendorPortalUser.objects.filter(vendor_id=vendor.vendor_id).count() == 1

    with_the_old = _signed_in(vendor, VENDOR_PASSWORD)
    with_the_new = _signed_in(vendor, OTHER_PASSWORD)
    assert (with_the_old, with_the_new) == (401, 200)
    stale = old_session.get(ME)
    assert stale.status_code == 401
    assert stale.json() == UNAUTHORIZED
    assert new_session.get(ME).status_code == 200


@pytest.mark.django_db
def test_a_password_set_by_a_newer_invite_ends_a_session(world: World) -> None:
    """protects=criterion 7, its second half: a vendor's session is
    answered 401 from its next request once the password is set again by a
    newer invite;
    fails_when=a session that was opened under the old password, by the
    first link or by a sign-in, still reads the vendor's own page or its
    invoices after the newer invite's link set a password, or the newer
    invite alone, before its link is used, already ends one;
    no_claim=two sessions of one vendor; that turning the login off ends a
    session, the first half of the criterion, is held by another file.
    """
    vendor = new_vendor(world)
    by_link = signed_up(world, vendor)
    by_password = signed_in(vendor.company_id, vendor.email)
    opened = {"by the first link": by_link, "by a sign-in": by_password}
    for how, client in opened.items():
        assert client.get(ME).status_code == 200, how
        assert client.get(INVOICES).status_code == 200, how

    # A newer invite ends nothing by itself: the password it will replace
    # stands until its link is used.
    set_company(world.company.id)
    reset = invite(world.admin, vendor.vendor_id)
    for how, client in opened.items():
        assert client.get(ME).status_code == 200, how
    set_company(world.company.id)
    new_session = ApiClient()
    used = _used(token_of(reset), OTHER_PASSWORD, new_session)
    assert used == 200

    # From its next request, whichever endpoint that asks, and from then on.
    for (how, client), next_request in zip(opened.items(), (ME, INVOICES), strict=True):
        stale = client.get(next_request)
        assert stale.status_code == 401, how
        assert stale.json() == UNAUTHORIZED, how
        assert _not_stored(stale), how
        for path in (ME, INVOICES):
            assert client.get(path).status_code == 401, (how, path)
        assert client.post(LOGOUT).status_code == 401, how
    # The session the newer link opened reads on.
    assert new_session.get(ME).status_code == 200
    assert new_session.get(INVOICES).status_code == 200


# --- Criterion 3: what setting a password refuses -----------------------------------


# The passwords the validators refuse, each with what they say of it, by a
# name: a test is handed the name, so that neither its id nor the arguments
# pytest prints with a failure show a password a case tried.
WEAK_PASSWORDS: dict[str, tuple[str | None, str]] = {
    # Eleven characters.
    "too short": ("Xk9!mQ2z$Lp", "This password is too short."),
    # Digits only.
    "digits only": ("839201746528", "This password is entirely numeric."),
    # On Django's list of common passwords.
    "common": ("qwertyuiop123", "This password is too common."),
    # Equal to the invite's email, which is given to the validators as the
    # user's: no text of its own here, the test fills it in.
    "the email": (None, "The password is too similar to the email."),
    # And one that is only the email's own name.
    "the email's name": (
        "longvendorname",
        "The password is too similar to the email.",
    ),
}


@pytest.mark.django_db
@pytest.mark.parametrize("case", list(WEAK_PASSWORDS))
def test_a_weak_password_is_refused(world: World, case: str) -> None:
    """A password of 11 characters, and three of at least 12 characters,
    one of digits only, a common one and one equal to the invite's email,
    each answer 400 with messages; nothing is created and the invite stays
    usable."""
    password, message = WEAK_PASSWORDS[case]
    vendor = new_vendor(world, email=f"longvendorname-{uuid4().hex[:6]}@example.com")
    invite_id = invite(world.admin, vendor.vendor_id)
    token = token_of(invite_id)
    if password is None:
        password = VendorPortalInvite.objects.get(pk=invite_id).email
        is_the_email = password == vendor.email
        assert is_the_email
    # Only the first is refused for its length.
    length = len(password)
    if message == "This password is too short.":
        assert length == 11
    else:
        assert length >= 12
    before = table_rows()

    client = ApiClient()
    response = activate(client, token, password)
    assert response.status_code == 400
    assert _not_stored(response)
    body = response.json()
    assert set(body) == {"error", "messages"}
    assert body["error"] == "weak_password"
    says_why = any(text.startswith(message) for text in body["messages"])
    assert says_why, message
    assert "sessionid" not in client.client.cookies
    assert client.get(ME).status_code == 401

    set_company(world.company.id)
    changed = _changed(before, table_rows())
    assert changed == []
    assert login_row(vendor.vendor_id) is None
    # The link still works, with a good password.
    used = _used(token)
    assert used == 200


@pytest.mark.django_db
def test_an_email_taken_since_the_invite_is_a_conflict(world: World) -> None:
    """When the login of another vendor of the same company has taken the
    invite's email since the invite was made, using the link answers 409
    `email_in_use` and creates nothing; the same for a reset link whose
    email another vendor's login took in the meantime."""
    admin = world.admin
    # Two vendors of one company with one email, both invited while neither
    # has a login. The first to use a link gets the login.
    first = new_vendor(world)
    second = new_vendor(world, email=first.email)
    first_token = token_of(invite(admin, first.vendor_id))
    second_token = token_of(invite(admin, second.vendor_id))
    used = _used(first_token)
    assert used == 200
    set_company(world.company.id)
    before = table_rows()

    client = ApiClient()
    response = activate(client, second_token, OTHER_PASSWORD)
    assert response.status_code == 409
    assert response.json() == {"error": "email_in_use"}
    assert _not_stored(response)
    assert "sessionid" not in client.client.cookies
    assert client.get(ME).status_code == 401
    set_company(world.company.id)
    changed = _changed(before, table_rows())
    assert changed == []
    assert login_row(second.vendor_id) is None
    # The link is not used up by the refusal: it still says whose it is.
    shown = _shown(second_token)
    assert shown == 200
    # The first vendor's login is as it was.
    with_its_own = _signed_in(first, VENDOR_PASSWORD)
    with_the_other = _signed_in(first, OTHER_PASSWORD)
    assert (with_its_own, with_the_other) == (200, 401)

    # A login that exists, whose vendor's address became the first
    # vendor's: the reset link is refused and the login keeps its email and
    # password.
    set_company(world.company.id)
    existing = new_vendor(world)
    signed_up(world, existing)
    change_vendor(admin, existing.vendor_id, email=first.email)
    # The command refuses this invite, so the row is written around it.
    refused = run_command(
        "invite_vendor", {"vendor_id": str(existing.vendor_id)}, admin
    )
    assert (refused.outcome, refused.error_code) == ("rejected_invalid", "email_in_use")
    reset = token_of(
        insert_invite(
            world.company.id,
            existing.vendor_id,
            first.email,
            world.staff_ids["admin"],
            datetime.timedelta(0),
        )
    )
    before = table_rows()
    used = _used(reset, OTHER_PASSWORD)
    assert used == 409
    set_company(world.company.id)
    changed = _changed(before, table_rows())
    assert changed == []
    still_signs_in = _signed_in(existing, VENDOR_PASSWORD)
    assert still_signs_in == 200


@pytest.mark.django_db
def test_the_token_endpoints_require_csrf(world: World) -> None:
    """Showing a link and using one without a CSRF token answer 403 as the
    staff sign-in does, and nothing is created."""
    vendor = new_vendor(world)
    token = token_of(invite(world.admin, vendor.vendor_id))
    sessions = Session.objects.count()
    for path, body in (
        (INVITE, {"token": token}),
        (ACTIVATE, {"token": token, "password": VENDOR_PASSWORD}),
    ):
        # No cookie and no header, and the cookie without the header.
        bare = ApiClient()
        with_cookie = ApiClient()
        with_cookie.csrf_token()
        for client in (bare, with_cookie):
            response = client.post(path, body, csrf=False)
            assert response.status_code == 403, path
            assert response.json() == {"error": "csrf_failed"}, path
            assert _not_stored(response), path
            assert "sessionid" not in client.client.cookies
    set_company(world.company.id)
    assert login_row(vendor.vendor_id) is None
    assert Session.objects.count() == sessions
    # With the token the same request is accepted.
    used = _used(token)
    assert used == 200


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "body"),
    [
        (INVITE, {}),
        (INVITE, {"token": 7}),
        (ACTIVATE, {"token": "x"}),
        (ACTIVATE, {"password": "a password with no token"}),
    ],
    ids=["no token", "a number", "no password", "no token, a password"],
)
def test_a_body_without_its_fields_is_422(
    world: World, path: str, body: dict[str, Any]
) -> None:
    """A request without a token or a password is rejected with 422, and
    the answer is not stored either."""
    response = ApiClient().post(path, body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert _not_stored(response)

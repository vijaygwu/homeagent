"""The vendor portal's two commands, in process and over HTTP (criterion 2
of docs/specs/m3-5-a-vendors-own-view.md): `invite_vendor` and
`set_vendor_portal_access`, who may call them, what each refuses and in
which order, what an invite stores and answers, and what shutting a
vendor's access does to a password, a session and a link.

The sibling of `portal/tests/test_commands.py`, test for test, with a
vendor in a person's place. No token and no password stands in an asserted
expression: an answer is taken first and its status asserted, so that a
failure shows neither.
"""

import datetime
import re
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import CommandOutcome, autonomy_level
from actions.models import AutonomySetting, CommandResult, Proposal
from actions.registry import registered_commands
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_rows,
)
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from ledger.tests.actors import system_actor
from tenancy.context import set_company
from tenancy.models import Vendor
from vendorportal.models import VendorPortalInvite, VendorPortalUser
from vendorportal.tests.raw_rows import one_of_each
from vendorportal.tests.support import (
    NOT_FOUND,
    OTHER_PASSWORD,
    UNAUTHORIZED,
    activate,
    change_vendor,
    insert_invite,
    invite,
    login_row,
    new_vendor,
    run_sql,
    set_access,
    signed_in,
    signed_up,
    token_of,
    vendor_login,
    vendor_portal_rows,
)

COMMANDS = ("invite_vendor", "set_vendor_portal_access")
MAY_CALL = frozenset({"admin", "manager"})

# What a link or a password would show itself by: none of these stands in
# anything a command answers or the action layer stores of a call.
LINK_MARKS = ("token", "#", "/vendor-portal/activate", "password")

# A table of the owner's portal, and not one of the vendor's, whose names
# end the same way.
OWNERS_TABLE = re.compile(r"(?<!vendor_)portal_(user|invite)")


def _payload(name: str, vendor_id: UUID) -> dict[str, Any]:
    payload: dict[str, Any] = {"vendor_id": str(vendor_id)}
    if name == "set_vendor_portal_access":
        payload["active"] = False
    return payload


def _refused(
    name: str, payload: dict[str, Any], actor: Actor, code: str
) -> CommandOutcome:
    """The call ends `rejected_invalid` with `code`, and changes nothing but
    the audit log, which gains its one entry."""
    before = table_rows()
    outcome = run_command(name, payload, actor)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), outcome
    after = table_rows()
    assert len(after.pop("audit_entry")) == len(before.pop("audit_entry")) + 1
    assert after == before
    return outcome


def _stored_of(outcome: CommandOutcome) -> str:
    """Everything the action layer stored of one call that was carried out,
    as text: the whole row of its stored result and the whole row of its
    audit entry, every column of each."""
    rows = [
        *run_sql(
            "SELECT row_to_json(r)::text FROM command_result r WHERE audit_id = %s",
            [outcome.audit_id],
        ),
        *run_sql(
            "SELECT row_to_json(e)::text FROM audit_entry e WHERE id = %s",
            [outcome.audit_id],
        ),
    ]
    assert len(rows) == 2
    return "\n".join(str(text) for (text,) in rows)


def _holds_no_link(text: str, invite_id: UUID | None = None) -> None:
    """The text holds nothing a link or a password would show itself by,
    and not the part of the invite's own token that is the same each time
    the token is made. Each is looked for first and the finding asserted,
    so that a failure shows the mark and never the text."""
    for mark in LINK_MARKS:
        found = mark in text
        assert found is False, mark
    if invite_id is not None:
        fixed_part = token_of(invite_id).split(":")[0]
        leaked = fixed_part in text
        assert leaked is False


# --- An invite ------------------------------------------------------------------


@pytest.mark.django_db
def test_invite_stores_the_email_the_expiry_and_the_caller(world: World) -> None:
    """An invite holds the vendor's email trimmed and in lowercase, expires
    exactly seven days after it was made, and names the staff member who
    made it; the result has three keys and no more, and says `new`, or
    `reset` for a vendor whose login has a password."""
    vendor = new_vendor(world)
    # A vendor's email written with capitals and spaces around it, as only
    # a row written around the commands can hold it.
    Vendor.objects.filter(pk=vendor.vendor_id).update(email="  Mixed.Case@Example.com ")
    manager = world.actors["manager"]

    outcome = run_command(
        "invite_vendor", {"vendor_id": str(vendor.vendor_id)}, manager
    )
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"invite_id", "expires_at", "kind"}
    stored = VendorPortalInvite.objects.get(pk=outcome.result["invite_id"])
    assert (stored.vendor_id, stored.email, stored.invited_by_id) == (
        vendor.vendor_id,
        "mixed.case@example.com",
        world.staff_ids["manager"],
    )
    assert stored.expires_at - stored.created_at == datetime.timedelta(days=7)
    assert outcome.result == {
        "invite_id": str(stored.id),
        "expires_at": iso_utc(stored.expires_at),
        "kind": "new",
    }
    # What is stored against the key and in the audit log is that and no more.
    kept = CommandResult.objects.get(audit_id=outcome.audit_id)
    assert kept.result == outcome.result
    assert audit_entry_of(outcome).payload == {"vendor_id": str(vendor.vendor_id)}
    # An invite makes no login.
    assert login_row(vendor.vendor_id) is None

    # Once the link has set a password, the next invite is a reset.
    used = activate(ApiClient(), token_of(stored.id))
    assert used.status_code == 200
    set_company(world.company.id)
    again = run_command(
        "invite_vendor", {"vendor_id": str(vendor.vendor_id)}, world.admin
    )
    assert again.outcome == "executed" and again.result is not None
    assert again.result["kind"] == "reset"
    assert set(again.result) == {"invite_id", "expires_at", "kind"}
    second = VendorPortalInvite.objects.get(pk=again.result["invite_id"])
    assert second.invited_by_id == world.staff_ids["admin"]
    assert second.expires_at - second.created_at == datetime.timedelta(days=7)
    assert second.created_at > stored.created_at


@pytest.mark.django_db
def test_an_invite_stores_and_answers_no_link_no_token_and_no_password(
    world: World,
) -> None:
    """protects=a password, a token and a link are in no command's result,
    stored result or audit entry;
    fails_when=the result of `invite_vendor` holds a name beyond its three,
    or the row of a stored result or of an audit entry of either command,
    any column of it, or an answer over HTTP, holds `token`, `#`, the path
    of the activation page, `password`, or the fixed part of the invite's
    own token;
    no_claim=a new invite, a reset and one change of access; the taking of
    a link and the setting of a password write their own entries, which the
    tests of the links hold.
    """
    vendor = new_vendor(world)
    payload = {"vendor_id": str(vendor.vendor_id)}

    # A first invite, in process and then over HTTP, and a reset.
    first = run_command("invite_vendor", payload, world.admin)
    assert first.outcome == "executed" and first.result is not None
    assert set(first.result) == {"invite_id", "expires_at", "kind"}
    assert first.result["kind"] == "new"
    first_invite = UUID(first.result["invite_id"])
    _holds_no_link(str(first.result), first_invite)
    _holds_no_link(_stored_of(first), first_invite)

    over_http = post_command(world.client("manager"), "invite_vendor", payload)
    assert over_http.status_code == 200
    set_company(world.company.id)
    answered = over_http.json()
    assert set(answered["result"]) == {"invite_id", "expires_at", "kind"}
    _holds_no_link(over_http.content.decode(), UUID(answered["result"]["invite_id"]))

    used = activate(ApiClient(), token_of(UUID(answered["result"]["invite_id"])))
    assert used.status_code == 200
    set_company(world.company.id)
    reset = run_command("invite_vendor", payload, world.admin)
    assert reset.outcome == "executed" and reset.result is not None
    assert set(reset.result) == {"invite_id", "expires_at", "kind"}
    assert reset.result["kind"] == "reset"
    reset_invite = UUID(reset.result["invite_id"])
    _holds_no_link(str(reset.result), reset_invite)
    _holds_no_link(_stored_of(reset), reset_invite)

    # And a change of access, whose result is the state asked for.
    shut = run_command(
        "set_vendor_portal_access", {**payload, "active": False}, world.admin
    )
    assert shut.outcome == "executed" and shut.result == {"active": False}
    _holds_no_link(_stored_of(shut), reset_invite)


@pytest.mark.django_db
def test_invite_over_http(world: World) -> None:
    """POST /api/commands/invite_vendor answers 200 with the three keys, and
    the same key again answers with the stored result and makes no second
    invite."""
    vendor = new_vendor(world)
    client = world.client("manager")
    key = uuid4().hex
    payload = {"vendor_id": str(vendor.vendor_id)}

    response = post_command(client, "invite_vendor", payload, key)
    assert response.status_code == 200, response.content
    body = response.json()
    assert set(body) == {"outcome", "result", "audit_id"}
    assert set(body["result"]) == {"invite_id", "expires_at", "kind"}
    assert body["result"]["kind"] == "new"
    set_company(world.company.id)
    stored = VendorPortalInvite.objects.get(vendor_id=vendor.vendor_id)
    assert body["result"] == {
        "invite_id": str(stored.id),
        "expires_at": iso_utc(stored.expires_at),
        "kind": "new",
    }

    replayed = post_command(client, "invite_vendor", payload, key)
    assert replayed.status_code == 200
    assert replayed.json() == body
    set_company(world.company.id)
    assert VendorPortalInvite.objects.filter(vendor_id=vendor.vendor_id).count() == 1


# --- What an invite refuses --------------------------------------------------------


@pytest.mark.django_db
def test_invite_vendor_rules(world: World) -> None:
    """protects=only a vendor with an email no other vendor's login of the
    company uses, and whose own login is not off, can be invited;
    fails_when=an invite is stored for anyone else, a refused call stores
    anything, or of two refusals that apply the later one is reported;
    no_claim=one company.
    """
    admin = world.admin

    def refused(vendor_id: UUID, code: str) -> None:
        """Refused with `code`, with nothing changed but the audit log, and
        no invite made for the vendor by this call or before it."""
        _refused("invite_vendor", {"vendor_id": str(vendor_id)}, admin, code)
        assert not VendorPortalInvite.objects.filter(vendor_id=vendor_id).exists()

    def refused_and_invited_before(vendor_id: UUID, code: str) -> None:
        """Refused with `code`, with nothing changed but the audit log, for
        a vendor that holds invites: it gains none."""
        invites = VendorPortalInvite.objects.filter(vendor_id=vendor_id).count()
        assert invites > 0
        _refused("invite_vendor", {"vendor_id": str(vendor_id)}, admin, code)
        assert VendorPortalInvite.objects.filter(vendor_id=vendor_id).count() == invites

    # No email on file; and an email that is nothing but spaces, as only a
    # row written around the commands can hold it.
    refused(new_vendor(world, email="").vendor_id, "no_email")
    blank = new_vendor(world)
    Vendor.objects.filter(pk=blank.vendor_id).update(email="   ")
    refused(blank.vendor_id, "no_email")

    # A login that is off: shut after a password was set, and shut before.
    shut = new_vendor(world)
    signed_up(world, shut)
    set_access(admin, shut.vendor_id, False)
    never_signed_in = new_vendor(world)
    invite(admin, never_signed_in.vendor_id)
    set_access(admin, never_signed_in.vendor_id, False)
    for vendor_id in (shut.vendor_id, never_signed_in.vendor_id):
        refused_and_invited_before(vendor_id, "login_disabled")

    # Another vendor of the same company has a login with that email,
    # whatever capitals and spaces the vendor's own row holds it with.
    holder = new_vendor(world)
    signed_up(world, holder)
    namesake = new_vendor(world, email=holder.email)
    refused(namesake.vendor_id, "email_in_use")
    Vendor.objects.filter(pk=namesake.vendor_id).update(
        email=f" {holder.email.upper()} "
    )
    refused(namesake.vendor_id, "email_in_use")
    # The holder of the login can still be invited: a reset. Its own login
    # is no obstacle to it.
    assert (
        executed("invite_vendor", {"vendor_id": str(holder.vendor_id)}, admin)["kind"]
        == "reset"
    )
    # A login that is off keeps its address, and holds it against another
    # vendor as one that is on does.
    set_access(admin, holder.vendor_id, False)
    refused(namesake.vendor_id, "email_in_use")
    # An invite alone holds no email: two vendors with one email can both be
    # invited while neither has a login.
    twin_a = new_vendor(world)
    twin_b = new_vendor(world, email=twin_a.email)
    assert invite(admin, twin_a.vendor_id) and invite(admin, twin_b.vendor_id)

    # The refusals are checked in order, so of two that apply the first is
    # the one reported. No email before a login that is off: a vendor whose
    # login was shut and whose address was then taken off its record.
    gone = new_vendor(world)
    invite(admin, gone.vendor_id)
    set_access(admin, gone.vendor_id, False)
    Vendor.objects.filter(pk=gone.vendor_id).update(email=None)
    refused_and_invited_before(gone.vendor_id, "no_email")
    Vendor.objects.filter(pk=gone.vendor_id).update(email="  ")
    refused_and_invited_before(gone.vendor_id, "no_email")
    # The second refusal did apply: with the address back, it is the answer.
    change_vendor(admin, gone.vendor_id, email=gone.email)
    refused_and_invited_before(gone.vendor_id, "login_disabled")

    # A login that is off before an email in use: a vendor whose login was
    # shut, and whose address another vendor's login has taken since.
    off = new_vendor(world)
    invite(admin, off.vendor_id)
    set_access(admin, off.vendor_id, False)
    taker = new_vendor(world, email=off.email)
    signed_up(world, taker)
    refused_and_invited_before(off.vendor_id, "login_disabled")
    # The second refusal did apply: with the login on again, it is the
    # answer.
    set_access(admin, off.vendor_id, True)
    refused_and_invited_before(off.vendor_id, "email_in_use")

    # The system actor has no staff user to record as the one who invited.
    invitable = new_vendor(world)
    before = vendor_portal_rows()
    denied = run_command(
        "invite_vendor",
        {"vendor_id": str(invitable.vendor_id)},
        system_actor(world.company.id),
    )
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert vendor_portal_rows() == before
    # The same vendor, invited by a staff member: nothing else was in the way.
    assert invite(admin, invitable.vendor_id)


@pytest.mark.django_db
def test_email_in_use_is_asked_among_this_companys_vendor_logins_alone(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=`email_in_use` looks at the vendor logins of the caller's
    company and at nothing else;
    fails_when=a vendor is refused an invite because an owner's login of
    the same company, or a vendor's login of another company, holds its
    address, or the command reads a table of the owner's portal;
    no_claim=the fixture's one owner's login, and one vendor's login of
    company B written by raw SQL.
    """
    admin = world.admin
    company = world.company
    # An owner of this company signs in with an address: the fixture's
    # first person's.
    owners_login = "SELECT count(*) FROM portal_user WHERE email = %s"
    assert run_sql(owners_login, [company.owner_email]) == [(1,)]
    shared = new_vendor(world, email=company.owner_email)
    with CaptureQueriesContext(connection) as queries:
        invite(admin, shared.vendor_id)
    statements = [query["sql"] for query in queries]
    # The owner's login is never looked at: no statement of the call names
    # a table of the owner's portal, and the call did ask its own.
    assert [sql for sql in statements if OWNERS_TABLE.search(sql)] == []
    assert any("vendor_portal_user" in sql for sql in statements)
    # The link is used: one address, an owner's login and a vendor's, in
    # one company, each in its own table.
    signed_up(world, shared)
    login = login_row(shared.vendor_id)
    assert login is not None and login.email == company.owner_email
    assert run_sql(owners_login, [company.owner_email]) == [(1,)]
    assert (
        executed("invite_vendor", {"vendor_id": str(shared.vendor_id)}, admin)["kind"]
        == "reset"
    )

    # A vendor of company B signs in with an address. A vendor of this
    # company with the same address is invited and uses its link.
    b = two_companies.b
    set_company(b.id)
    theirs = one_of_each(b.id)["vendor_portal_user"]
    ((their_email,),) = run_sql(
        "SELECT email FROM vendor_portal_user WHERE id = %s", [theirs]
    )
    their_rows = vendor_portal_rows()
    set_company(company.id)
    abroad = new_vendor(world, email=str(their_email))
    signed_up(world, abroad)
    ours = login_row(abroad.vendor_id)
    assert ours is not None and ours.email == their_email
    assert ours.id != theirs
    # Company B's rows are as they were.
    set_company(b.id)
    assert vendor_portal_rows() == their_rows
    set_company(company.id)
    # Within this company the address is now taken: a third vendor with it
    # is refused, so the question was asked, of this company's logins.
    third = new_vendor(world, email=str(their_email))
    _refused(
        "invite_vendor", {"vendor_id": str(third.vendor_id)}, admin, "email_in_use"
    )


@pytest.mark.django_db
def test_a_vendor_marked_inactive_can_be_invited(world: World) -> None:
    """Whether a vendor is marked active plays no part: a vendor the
    company has stopped using is invited, uses its link, is invited again
    as a reset, and has its access shut and opened, and stays inactive
    throughout."""
    admin = world.admin
    vendor = new_vendor(world)
    change_vendor(admin, vendor.vendor_id, is_active=False)
    assert Vendor.objects.get(pk=vendor.vendor_id).is_active is False

    invited = executed(
        "invite_vendor", {"vendor_id": str(vendor.vendor_id)}, world.actors["manager"]
    )
    assert invited["kind"] == "new"
    stored = VendorPortalInvite.objects.get(pk=invited["invite_id"])
    assert (stored.vendor_id, stored.email) == (vendor.vendor_id, vendor.email)
    used = activate(ApiClient(), token_of(stored.id))
    assert used.status_code == 200
    set_company(world.company.id)
    login = login_row(vendor.vendor_id)
    assert login is not None and login.is_active is True
    assert login.has_usable_password() is True
    again = executed("invite_vendor", {"vendor_id": str(vendor.vendor_id)}, admin)
    assert again["kind"] == "reset"
    for active in (False, True):
        set_access(admin, vendor.vendor_id, active)
        login = login_row(vendor.vendor_id)
        assert login is not None and login.is_active is active
    # Nothing of this piece changed the vendor's own mark.
    assert Vendor.objects.get(pk=vendor.vendor_id).is_active is False


@pytest.mark.parametrize("name", COMMANDS)
def test_each_command_names_the_vendor_as_its_reference(name: str) -> None:
    """Each command names the vendor of its payload as the one row it
    references, and has no association."""
    command = registered_commands()[name]
    vendor_id = uuid4()
    payload = command.Payload.model_validate(_payload(name, vendor_id))
    assert command.references(payload) == [(Vendor, vendor_id)]
    assert command.association_of(payload) is None


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_a_vendor_of_another_company_is_not_found(
    world: World, two_companies: TwoCompanies, name: str
) -> None:
    """A vendor of another company ends `not_found`, in process and over
    HTTP, with the body any id that names nothing gets, and nothing of
    either company changes."""
    theirs = two_companies.b.vendor_id
    set_company(two_companies.b.id)
    # The fixture holds no row of the two tables: B is given one of each.
    one_of_each(two_companies.b.id)
    their_rows = vendor_portal_rows()
    assert all(their_rows.values())
    set_company(world.company.id)
    client = world.client("admin")
    set_company(world.company.id)

    outcome = _refused(name, _payload(name, theirs), world.admin, "not_found")
    assert outcome.detail == "not found"
    answers = []
    for vendor_id in (theirs, uuid4()):
        response = post_command(client, name, _payload(name, vendor_id))
        assert response.status_code == 404
        body = response.json()
        body.pop("audit_id")
        answers.append(body)
    assert answers[0] == answers[1]
    assert answers[0] == {
        "outcome": "rejected_invalid",
        "error_code": "not_found",
        "detail": "not found",
    }
    set_company(two_companies.b.id)
    assert vendor_portal_rows() == their_rows


@pytest.mark.django_db
def test_refusals_answer_409_over_http(world: World) -> None:
    """Each of the four error codes of the two commands answers 409 over
    HTTP, with the code in the body; a vendor that is not this company's
    answers 404."""
    admin = world.admin
    client = world.client("admin")
    set_company(world.company.id)
    no_email = new_vendor(world, email="")
    shut = new_vendor(world)
    invite(admin, shut.vendor_id)
    set_access(admin, shut.vendor_id, False)
    holder = new_vendor(world)
    signed_up(world, holder)
    namesake = new_vendor(world, email=holder.email)
    never_invited = new_vendor(world)

    cases: list[tuple[str, dict[str, Any], str]] = [
        ("invite_vendor", {"vendor_id": str(no_email.vendor_id)}, "no_email"),
        ("invite_vendor", {"vendor_id": str(shut.vendor_id)}, "login_disabled"),
        ("invite_vendor", {"vendor_id": str(namesake.vendor_id)}, "email_in_use"),
        (
            "set_vendor_portal_access",
            {"vendor_id": str(never_invited.vendor_id), "active": False},
            "no_access",
        ),
        (
            "set_vendor_portal_access",
            {"vendor_id": str(never_invited.vendor_id), "active": True},
            "no_access",
        ),
    ]
    for name, payload, code in cases:
        response = post_command(client, name, payload)
        assert response.status_code == 409, (name, code, response.content)
        body = response.json()
        assert (body["outcome"], body["error_code"], body["detail"]) == (
            "rejected_invalid",
            code,
            code,
        )
    for name in COMMANDS:
        response = post_command(client, name, _payload(name, uuid4()))
        assert response.status_code == 404, name
        assert response.json()["error_code"] == "not_found"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("name", "payload", "detail"),
    [
        ("invite_vendor", {}, "payload.vendor_id: missing"),
        ("invite_vendor", {"vendor_id": "nobody"}, "payload.vendor_id: uuid_parsing"),
        (
            "invite_vendor",
            {"vendor_id": str(uuid4()), "email": "x@example.com"},
            "payload.email: extra_forbidden",
        ),
        (
            "set_vendor_portal_access",
            {"vendor_id": str(uuid4())},
            "payload.active: missing",
        ),
        (
            "set_vendor_portal_access",
            {"vendor_id": str(uuid4()), "active": "false"},
            "payload.active: bool_type",
        ),
        (
            "set_vendor_portal_access",
            {"vendor_id": str(uuid4()), "active": 0},
            "payload.active: bool_type",
        ),
    ],
)
def test_payload_rules(
    world: World, name: str, payload: dict[str, Any], detail: str
) -> None:
    """A payload names one vendor and nothing else, and `active` is a
    boolean and not a word or a number that reads like one."""
    outcome = _refused(name, payload, world.admin, "validation_error")
    assert outcome.detail == detail


# --- Who may call --------------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_roles(world: World, name: str) -> None:
    """An admin and a manager may invite a vendor and change a vendor's
    access; an accountant and a read-only user may do neither, in process
    and over HTTP."""
    assert registered_commands()[name].permission_roles == MAY_CALL
    for role in ROLES:
        for over_http in (False, True):
            set_company(world.company.id)
            vendor = new_vendor(world)
            # Something for set_vendor_portal_access to shut.
            invite(world.admin, vendor.vendor_id)
            payload = _payload(name, vendor.vendor_id)
            before = vendor_portal_rows()
            if over_http:
                response = post_command(world.client(role), name, payload)
                outcome_name = response.json()["outcome"]
                status = response.status_code
            else:
                outcome_name = run_command(name, payload, world.actors[role]).outcome
                status = None
            set_company(world.company.id)
            if role in MAY_CALL:
                assert outcome_name == "executed", (role, over_http)
                assert status in (None, 200)
                assert vendor_portal_rows() != before
            else:
                assert outcome_name == "denied_permission", (role, over_http)
                assert status in (None, 403)
                assert vendor_portal_rows() == before


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_an_agent_may_only_propose(world: World, name: str) -> None:
    """An agent's call ends `proposed` at the default level and changes no
    login and no invite; `auto` is refused for the command, and a stored
    `auto` is read as `suggest`. A proposal a staff member approves runs
    under that staff member's name. At `off` the agent's call is refused,
    makes no proposal and changes nothing."""
    assert registered_commands()[name].agent_may_execute is False
    assert registered_commands()[name].moves_money is False
    vendor = new_vendor(world)
    invite(world.admin, vendor.vendor_id)
    payload = _payload(name, vendor.vendor_id)
    before = vendor_portal_rows()

    proposed = run_command(name, payload, world.agent)
    assert proposed.outcome == "proposed", proposed
    assert vendor_portal_rows() == before

    refused = run_command(
        "set_autonomy_level", {"command_name": name, "level": "auto"}, world.admin
    )
    assert (refused.outcome, refused.error_code, refused.detail) == (
        "rejected_invalid",
        "validation_error",
        "payload: level_not_allowed",
    )
    assert not AutonomySetting.objects.filter(command_name=name).exists()
    # `suggest` and `off` may still be set.
    executed(
        "set_autonomy_level", {"command_name": name, "level": "suggest"}, world.admin
    )

    # A row that says `auto`, written around the command, carries nothing out.
    AutonomySetting.objects.filter(command_name=name).update(level="auto")
    assert autonomy_level(None, name) == "auto"
    still_proposed = run_command(name, payload, world.agent)
    assert still_proposed.outcome == "proposed", still_proposed
    assert vendor_portal_rows() == before

    # Approved by the manager, the stored call runs as the manager.
    assert still_proposed.result is not None
    proposal_id = still_proposed.result["proposal_id"]
    approved = run_command(
        "approve_proposal", {"proposal_id": proposal_id}, world.actors["manager"]
    )
    assert approved.outcome == "executed", approved
    assert Proposal.objects.get(pk=proposal_id).status == "approved"
    if name == "invite_vendor":
        newest = VendorPortalInvite.objects.filter(vendor_id=vendor.vendor_id).latest(
            "created_at"
        )
        assert newest.invited_by_id == world.staff_ids["manager"]
    else:
        login = login_row(vendor.vendor_id)
        assert login is not None and login.is_active is False

    # At `off`, set through the command, the agent's call is refused: it is
    # not carried out and it is not proposed.
    executed("set_autonomy_level", {"command_name": name, "level": "off"}, world.admin)
    assert autonomy_level(None, name) == "off"
    another = new_vendor(world)
    invite(world.admin, another.vendor_id)
    stored = vendor_portal_rows()
    proposals = Proposal.objects.count()
    at_off = run_command(name, _payload(name, another.vendor_id), world.agent)
    assert (at_off.outcome, at_off.error_code) == ("blocked_off", "blocked_off")
    assert at_off.result is None
    assert vendor_portal_rows() == stored
    assert Proposal.objects.count() == proposals


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_the_system_actor_is_refused(world: World, name: str) -> None:
    """Neither command runs for the system actor: an invite and a change of
    access are recorded under a staff member's name."""
    vendor = new_vendor(world)
    invite(world.admin, vendor.vendor_id)
    before = vendor_portal_rows()
    outcome = run_command(
        name, _payload(name, vendor.vendor_id), system_actor(world.company.id)
    )
    assert (outcome.outcome, outcome.error_code) == ("denied_permission", "forbidden")
    assert vendor_portal_rows() == before


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_commands_take_the_no_key_lock_on_the_vendor(world: World, name: str) -> None:
    """Both commands lock the vendor's row before they look at anything, and
    with the lock that lets an insert naming the vendor through."""
    vendor = new_vendor(world)
    invite(world.admin, vendor.vendor_id)
    with CaptureQueriesContext(connection) as queries:
        executed(name, _payload(name, vendor.vendor_id), world.admin)
    statements = [query["sql"] for query in queries]
    locks = [
        index
        for index, sql in enumerate(statements)
        if 'FROM "vendor"' in sql and "FOR " in sql
    ]
    assert len(locks) == 1
    assert statements[locks[0]].endswith("FOR NO KEY UPDATE")

    # Nothing of the vendor portal's two tables is read or written before
    # the lock.
    def touches_the_portal(sql: str) -> bool:
        return "vendor_portal_user" in sql or "vendor_portal_invite" in sql

    assert not any(touches_the_portal(sql) for sql in statements[: locks[0]])
    assert any(touches_the_portal(sql) for sql in statements[locks[0] :])


# --- Shutting access, and opening it again -------------------------------------------


@pytest.mark.django_db
def test_shut_access_stays_shut(world: World) -> None:
    """protects=shutting a vendor's access ends sign-in, open sessions and
    old links for good, also after it is opened again;
    fails_when=an old password, session or link works after a disabling,
    with or without an enabling after it, or a login shut by a direct update
    comes back with its password;
    no_claim=one login, and one vendor invited and never signed in.
    """
    admin = world.admin
    vendor = new_vendor(world)
    # Two sessions opened before: one is tried after the disabling, the
    # other only after the enabling, so that it is still there to be tried.
    used_invite = invite(admin, vendor.vendor_id)
    used_token = token_of(used_invite)
    first_session = ApiClient()
    first_use = activate(first_session, used_token)
    assert first_use.status_code == 200
    second_session = signed_in(vendor.company_id, vendor.email)
    for session in (first_session, second_session):
        assert session.get("/api/vendor-portal/me").status_code == 200
    set_company(world.company.id)
    # A reset invite made before the disabling.
    reset_token = token_of(invite(admin, vendor.vendor_id))
    details = ApiClient().post("/api/vendor-portal/invite", {"token": reset_token})
    assert details.status_code == 200
    assert details.json() == {"name": vendor.name, "email": vendor.email}
    set_company(world.company.id)
    reset_invite = VendorPortalInvite.objects.filter(vendor_id=vendor.vendor_id).latest(
        "created_at"
    )

    def all_shut(stage: str) -> None:
        """The right password, the link that set it, the reset link and the
        manager's taking of either link all fail."""
        wrong = vendor_login(ApiClient(), vendor.company_id, vendor.email)
        assert wrong.status_code == 401, stage
        assert wrong.json() == {"error": "invalid_credentials"}, stage
        for token in (reset_token, used_token):
            for path, body in (
                ("/api/vendor-portal/invite", {"token": token}),
                (
                    "/api/vendor-portal/activate",
                    {"token": token, "password": OTHER_PASSWORD},
                ),
            ):
                answer = ApiClient().post(path, body)
                assert answer.status_code == 404, (stage, path)
                assert answer.json() == NOT_FOUND, (stage, path)
        manager = world.client("manager")
        for invite_id in (reset_invite.id, used_invite):
            taken = manager.post(f"/api/vendor-invites/{invite_id}/link")
            assert taken.status_code == 404, stage
            assert taken.json() == NOT_FOUND, stage
        set_company(world.company.id)

    set_access(admin, vendor.vendor_id, False)
    login = login_row(vendor.vendor_id)
    assert login is not None
    assert (login.is_active, login.has_usable_password()) == (False, False)
    # The invite that set the password is forgotten with the password.
    assert login.password_invite_id is None
    assert login.access_changed_at is not None
    assert login.access_changed_at > reset_invite.created_at
    shut_at, shut_hash = login.access_changed_at, login.password

    gone = first_session.get("/api/vendor-portal/me")
    assert gone.status_code == 401
    assert gone.json() == UNAUTHORIZED
    all_shut("shut")

    # Opened again: nothing that existed comes back.
    set_access(admin, vendor.vendor_id, True)
    login = login_row(vendor.vendor_id)
    assert login is not None
    assert (login.is_active, login.has_usable_password()) == (True, False)
    assert login.access_changed_at is not None and login.access_changed_at > shut_at
    assert login.email == vendor.email
    # Thrown away once more: not even the unusable password is the same.
    same_hash = login.password == shut_hash
    assert same_hash is False and login.password_invite_id is None
    still_gone = second_session.get("/api/vendor-portal/me")
    assert still_gone.status_code == 401
    assert still_gone.json() == UNAUTHORIZED
    assert first_session.get("/api/vendor-portal/me").status_code == 401
    all_shut("opened again")

    # A new invite, once used, signs the vendor in, with the new password
    # and not the old one.
    new_token = token_of(invite(admin, vendor.vendor_id))
    fresh = ApiClient()
    renewed = activate(fresh, new_token, OTHER_PASSWORD)
    assert renewed.status_code == 200
    assert fresh.get("/api/vendor-portal/me").status_code == 200
    with_new = vendor_login(
        ApiClient(), vendor.company_id, vendor.email, OTHER_PASSWORD
    )
    assert with_new.status_code == 200
    with_old = vendor_login(ApiClient(), vendor.company_id, vendor.email)
    assert with_old.status_code == 401
    # And the links from before the disabling are still dead.
    for token in (reset_token, used_token):
        dead = activate(ApiClient(), token)
        assert dead.status_code == 404
    set_company(world.company.id)

    # A login turned off by a direct update of its row, around the command:
    # its password is still in place, and nothing says when it was shut.
    direct = new_vendor(world)
    direct_invite = invite(admin, direct.vendor_id)
    direct_token = token_of(direct_invite)
    direct_session = ApiClient()
    direct_use = activate(direct_session, direct_token)
    assert direct_use.status_code == 200
    set_company(world.company.id)
    assert VendorPortalUser.objects.filter(vendor_id=direct.vendor_id).update(
        is_active=False
    )
    turned_off = login_row(direct.vendor_id)
    assert turned_off is not None
    assert turned_off.has_usable_password() and turned_off.access_changed_at is None
    assert turned_off.password_invite_id == direct_invite
    while_off = vendor_login(ApiClient(), direct.company_id, direct.email)
    assert while_off.status_code == 401
    set_company(world.company.id)
    # Opened by the command, it does not come back with its password.
    set_access(admin, direct.vendor_id, True)
    opened = login_row(direct.vendor_id)
    assert opened is not None
    assert (opened.is_active, opened.has_usable_password()) == (True, False)
    assert opened.password_invite_id is None and opened.access_changed_at is not None
    old_password = vendor_login(ApiClient(), direct.company_id, direct.email)
    assert old_password.status_code == 401
    assert old_password.json() == {"error": "invalid_credentials"}
    assert direct_session.get("/api/vendor-portal/me").status_code == 401
    spent = activate(ApiClient(), direct_token)
    assert spent.status_code == 404


@pytest.mark.django_db
def test_shutting_before_a_password_is_set_kills_the_link(world: World) -> None:
    """For a vendor with a usable invite and no login, shutting makes a
    login that is off, with no email and no password, and the invite is
    spent, also after access is opened again; a new invite then works."""
    admin = world.admin
    vendor = new_vendor(world)
    invite_id = invite(admin, vendor.vendor_id)
    token = token_of(invite_id)
    opens = ApiClient().post("/api/vendor-portal/invite", {"token": token})
    assert opens.status_code == 200
    set_company(world.company.id)

    set_access(admin, vendor.vendor_id, False)
    login = login_row(vendor.vendor_id)
    assert login is not None
    assert (login.email, login.is_active, login.password_invite_id) == (
        None,
        False,
        None,
    )
    assert login.has_usable_password() is False
    assert login.access_changed_at is not None

    def link_is_dead() -> None:
        asked = ApiClient().post("/api/vendor-portal/invite", {"token": token})
        assert asked.status_code == 404
        used = activate(ApiClient(), token)
        assert used.status_code == 404
        taken = world.client("admin").post(f"/api/vendor-invites/{invite_id}/link")
        assert taken.status_code == 404
        set_company(world.company.id)

    link_is_dead()
    assert login_row(vendor.vendor_id) == login

    set_access(admin, vendor.vendor_id, True)
    link_is_dead()
    opened = login_row(vendor.vendor_id)
    assert opened is not None
    assert (opened.email, opened.is_active, opened.has_usable_password()) == (
        None,
        True,
        False,
    )

    # A second vendor shut the same way: two logins with no email do not
    # collide.
    second = new_vendor(world)
    invite(admin, second.vendor_id)
    set_access(admin, second.vendor_id, False)
    assert VendorPortalUser.objects.filter(email__isnull=True).count() == 2

    new_token = token_of(invite(admin, vendor.vendor_id))
    client = ApiClient()
    renewed = activate(client, new_token)
    assert renewed.status_code == 200
    assert client.get("/api/vendor-portal/me").json()["email"] == vendor.email
    set_company(world.company.id)
    signed = login_row(vendor.vendor_id)
    assert signed is not None and signed.email == vendor.email


@pytest.mark.django_db
def test_no_access_and_the_present_state(world: World) -> None:
    """`no_access` for a vendor with no login and no invite, and for opening
    the access of a vendor with no login. A call that asks for the state the
    login is already in ends `executed` and changes nothing, the time of the
    last change included."""
    admin = world.admin
    never_invited = new_vendor(world)
    for active in (False, True):
        _refused(
            "set_vendor_portal_access",
            {"vendor_id": str(never_invited.vendor_id), "active": active},
            admin,
            "no_access",
        )
    assert login_row(never_invited.vendor_id) is None

    # Invited, with no login: there is nothing to open.
    invited = new_vendor(world)
    invite(admin, invited.vendor_id)
    _refused(
        "set_vendor_portal_access",
        {"vendor_id": str(invited.vendor_id), "active": True},
        admin,
        "no_access",
    )
    assert login_row(invited.vendor_id) is None

    def unchanged(vendor_id: UUID, active: bool) -> None:
        before = vendor_portal_rows()
        result = executed(
            "set_vendor_portal_access",
            {"vendor_id": str(vendor_id), "active": active},
            admin,
        )
        assert result == {"active": active}
        assert vendor_portal_rows() == before

    # On, with a password: asked to be on.
    vendor = new_vendor(world)
    session = signed_up(world, vendor)
    set_company(world.company.id)
    unchanged(vendor.vendor_id, True)
    assert session.get("/api/vendor-portal/me").status_code == 200
    set_company(world.company.id)

    # Off: asked to be off, twice over.
    set_access(admin, vendor.vendor_id, False)
    unchanged(vendor.vendor_id, False)
    unchanged(vendor.vendor_id, False)

    # On again, with no password: asked to be on.
    set_access(admin, vendor.vendor_id, True)
    unchanged(vendor.vendor_id, True)


@pytest.mark.django_db
def test_set_vendor_portal_access_result_and_audit(world: World) -> None:
    """The result is `{active}`, and the audit entry names the vendor, the
    state asked for and the staff member, for the whole company."""
    vendor = new_vendor(world)
    invite(world.admin, vendor.vendor_id)
    manager = world.actors["manager"]
    outcome = run_command(
        "set_vendor_portal_access",
        {"vendor_id": str(vendor.vendor_id), "active": False},
        manager,
    )
    assert outcome.outcome == "executed"
    assert outcome.result == {"active": False}
    entry = audit_entry_of(outcome)
    assert (entry.actor_type, entry.actor_id, entry.association_id) == (
        "staff",
        world.staff_ids["manager"],
        None,
    )
    assert entry.payload == {"vendor_id": str(vendor.vendor_id), "active": False}
    assert entry.actor_id is not None
    assert StaffUser.objects.get(pk=entry.actor_id).role == "manager"
    assert (
        AuditEntry.objects.filter(command_name="set_vendor_portal_access").count() == 1
    )


@pytest.mark.django_db
def test_an_expired_invite_can_still_be_shut(world: World) -> None:
    """A vendor whose only invite has expired has been invited: shutting
    its access makes a login that is off, so that no later link works until
    a staff member opens it."""
    vendor = new_vendor(world)
    insert_invite(
        world.company.id,
        vendor.vendor_id,
        vendor.email,
        world.staff_ids["admin"],
        datetime.timedelta(days=30),
    )
    set_access(world.admin, vendor.vendor_id, False)
    login = login_row(vendor.vendor_id)
    assert login is not None and login.is_active is False
    _refused(
        "invite_vendor",
        {"vendor_id": str(vendor.vendor_id)},
        world.admin,
        "login_disabled",
    )

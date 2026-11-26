"""The portal's two commands, in process and over HTTP (P1-1 to P1-4):
`invite_owner` and `set_portal_access`, who may call them, what each
refuses, and what shutting a person's access does to a password, a session
and a link."""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import CommandOutcome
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
from portal.models import PortalInvite, PortalUser
from portal.tests.support import (
    NOT_FOUND,
    OTHER_PASSWORD,
    OWNER_PASSWORD,
    UNAUTHORIZED,
    activate,
    insert_invite,
    invite,
    login_row,
    new_owner,
    new_person,
    portal_login,
    portal_rows,
    read_today,
    set_access,
    set_owners,
    signed_in,
    signed_up,
    token_of,
)
from tenancy.context import set_company
from tenancy.models import Person

COMMANDS = ("invite_owner", "set_portal_access")
MAY_CALL = frozenset({"admin", "manager"})


def _payload(name: str, person_id: UUID) -> dict[str, Any]:
    payload: dict[str, Any] = {"person_id": str(person_id)}
    if name == "set_portal_access":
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


# --- P1-1: an invite ------------------------------------------------------------


@pytest.mark.django_db
def test_invite_stores_the_email_the_expiry_and_the_caller(world: World) -> None:
    """An invite holds the person's email trimmed and in lowercase, expires
    exactly seven days after it was made, and names the staff member who
    made it; the
    result has three keys and no more, and says `new`, or `reset` for a
    person whose login has a password."""
    owner = new_owner(world)
    # A person's email written with capitals and spaces around it, as only
    # a row written around the commands can hold it.
    Person.objects.filter(pk=owner.person_id).update(email="  Mixed.Case@Example.com ")
    manager = world.actors["manager"]

    outcome = run_command("invite_owner", {"person_id": str(owner.person_id)}, manager)
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"invite_id", "expires_at", "kind"}
    stored = PortalInvite.objects.get(pk=outcome.result["invite_id"])
    assert (stored.person_id, stored.email, stored.invited_by_id) == (
        owner.person_id,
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
    assert audit_entry_of(outcome).payload == {"person_id": str(owner.person_id)}
    # An invite makes no login.
    assert login_row(owner.person_id) is None

    # Once the link has set a password, the next invite is a reset.
    assert activate(ApiClient(), token_of(stored.id)).status_code == 200
    set_company(world.company.id)
    again = run_command(
        "invite_owner", {"person_id": str(owner.person_id)}, world.admin
    )
    assert again.outcome == "executed" and again.result is not None
    assert again.result["kind"] == "reset"
    assert set(again.result) == {"invite_id", "expires_at", "kind"}
    second = PortalInvite.objects.get(pk=again.result["invite_id"])
    assert second.invited_by_id == world.staff_ids["admin"]
    assert second.expires_at - second.created_at == datetime.timedelta(days=7)
    assert second.created_at > stored.created_at


@pytest.mark.django_db
def test_invite_over_http(world: World) -> None:
    """POST /api/commands/invite_owner answers 200 with the three keys, and
    the same key again answers with the stored result and makes no second
    invite."""
    owner = new_owner(world)
    client = world.client("manager")
    key = uuid4().hex
    payload = {"person_id": str(owner.person_id)}

    response = post_command(client, "invite_owner", payload, key)
    assert response.status_code == 200, response.content
    body = response.json()
    assert set(body) == {"outcome", "result", "audit_id"}
    assert set(body["result"]) == {"invite_id", "expires_at", "kind"}
    assert body["result"]["kind"] == "new"
    set_company(world.company.id)
    stored = PortalInvite.objects.get(person_id=owner.person_id)
    assert body["result"] == {
        "invite_id": str(stored.id),
        "expires_at": iso_utc(stored.expires_at),
        "kind": "new",
    }

    replayed = post_command(client, "invite_owner", payload, key)
    assert replayed.status_code == 200
    assert replayed.json() == body
    set_company(world.company.id)
    assert PortalInvite.objects.filter(person_id=owner.person_id).count() == 1


# --- P1-2: what an invite refuses -------------------------------------------------


@pytest.mark.django_db
def test_invite_owner_rules(world: World) -> None:
    """protects=only a person who owns a home today, with an email no other
    login of the company uses, can be invited;
    fails_when=an invite is stored for anyone else, or a refused call stores
    anything;
    no_claim=one company.
    """
    admin = world.admin
    today = read_today()
    other_owner = new_person(admin)

    def refused(person_id: UUID, code: str) -> None:
        """Refused with `code`, with nothing changed but the audit log, and
        no invite made for the person by this call or before it."""
        _refused("invite_owner", {"person_id": str(person_id)}, admin, code)
        assert not PortalInvite.objects.filter(person_id=person_id).exists()

    # No email on file, though the person owns a unit today; and an email
    # that is nothing but spaces, as only a row written around the commands
    # can hold it.
    no_email = new_person(admin, email="")
    set_owners(admin, world.fresh_unit(), [no_email])
    refused(no_email, "no_email")
    blank = new_owner(world)
    Person.objects.filter(pk=blank.person_id).update(email="   ")
    refused(blank.person_id, "no_email")

    # Not an owner today: no ownership at all; one that ended today, and one
    # that ended earlier; one that starts tomorrow; a person who only lives
    # in a unit; and one who only sits on the board.
    refused(new_person(admin), "not_an_owner")
    for ended in (today.iso, today.plus(-1), "2025-06-01"):
        former = new_person(admin)
        unit_id = world.fresh_unit()
        set_owners(admin, unit_id, [former])
        set_owners(admin, unit_id, [other_owner], ended)
        refused(former, "not_an_owner")
    future = new_person(admin)
    set_owners(admin, world.fresh_unit(), [future], today.plus(1))
    refused(future, "not_an_owner")
    tenant = new_person(admin)
    executed(
        "set_residency",
        {
            "unit_id": str(world.fresh_unit()),
            "person_ids": [str(tenant)],
            "start_date": "2024-01-01",
        },
        admin,
    )
    refused(tenant, "not_an_owner")
    director = new_person(admin)
    executed(
        "set_board_seat",
        {
            "association_id": str(world.association_id),
            "person_id": str(director),
            "title": "director",
            "start_date": "2024-01-01",
        },
        admin,
    )
    refused(director, "not_an_owner")
    # The day counts: an ownership that began today, and one that ends
    # tomorrow, are ownerships of today.
    began_today = new_person(admin)
    until_tomorrow = new_person(admin)
    unit_id = world.fresh_unit()
    set_owners(admin, unit_id, [until_tomorrow])
    set_owners(admin, world.fresh_unit(), [began_today], today.iso)
    set_owners(admin, unit_id, [other_owner], today.plus(1))
    for person_id in (began_today, until_tomorrow):
        assert invite(admin, person_id)

    # A login that is off: shut after a password was set, and shut before.
    shut = new_owner(world)
    signed_up(world, shut)
    set_company(world.company.id)
    set_access(admin, shut.person_id, False)
    never_signed_in = new_owner(world)
    invite(admin, never_signed_in.person_id)
    set_access(admin, never_signed_in.person_id, False)
    for person_id in (shut.person_id, never_signed_in.person_id):
        invites = PortalInvite.objects.filter(person_id=person_id).count()
        _refused("invite_owner", {"person_id": str(person_id)}, admin, "login_disabled")
        assert PortalInvite.objects.filter(person_id=person_id).count() == invites

    # Another person of the same company has a login with that email,
    # whatever capitals and spaces the person's own row holds it with.
    holder = new_owner(world)
    signed_up(world, holder)
    set_company(world.company.id)
    namesake = new_owner(world, email=holder.email)
    refused(namesake.person_id, "email_in_use")
    Person.objects.filter(pk=namesake.person_id).update(
        email=f" {holder.email.upper()} "
    )
    refused(namesake.person_id, "email_in_use")
    # The holder of the login can still be invited: a reset.
    assert (
        executed("invite_owner", {"person_id": str(holder.person_id)}, admin)["kind"]
        == "reset"
    )
    # An invite alone holds no email: two people with one email can both be
    # invited while neither has a login.
    twin_a = new_owner(world)
    twin_b = new_owner(world, email=twin_a.email)
    assert invite(admin, twin_a.person_id) and invite(admin, twin_b.person_id)

    # The refusals are checked in order, so of two that apply the first is
    # the one reported: no email before not an owner; not an owner before a
    # login that is off; a login that is off before an email in use.
    refused(new_person(admin, email=""), "no_email")
    sold = new_owner(world)
    invite(admin, sold.person_id)
    set_access(admin, sold.person_id, False)
    set_owners(admin, sold.unit_id, [other_owner], today.iso)
    invites = PortalInvite.objects.filter(person_id=sold.person_id).count()
    _refused("invite_owner", {"person_id": str(sold.person_id)}, admin, "not_an_owner")
    off = new_owner(world)
    invite(admin, off.person_id)
    set_access(admin, off.person_id, False)
    taker = new_owner(world, email=off.email)
    signed_up(world, taker)
    set_company(world.company.id)
    _refused("invite_owner", {"person_id": str(off.person_id)}, admin, "login_disabled")
    assert PortalInvite.objects.filter(person_id=sold.person_id).count() == invites

    # The system actor has no staff user to record as the one who invited.
    invitable = new_owner(world)
    before = portal_rows()
    denied = run_command(
        "invite_owner",
        {"person_id": str(invitable.person_id)},
        system_actor(world.company.id),
    )
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert portal_rows() == before
    # The same person, invited by a staff member: nothing else was in the way.
    assert invite(admin, invitable.person_id)


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_a_person_of_another_company_is_not_found(
    world: World, two_companies: TwoCompanies, name: str
) -> None:
    """A person of another company ends `not_found`, in process and over
    HTTP, with the body any id that names nothing gets, and nothing of
    either company changes."""
    theirs = two_companies.b.person_ids[0]
    set_company(two_companies.b.id)
    their_rows = portal_rows()
    assert all(their_rows.values())
    set_company(world.company.id)
    client = world.client("admin")
    set_company(world.company.id)

    outcome = _refused(name, _payload(name, theirs), world.admin, "not_found")
    assert outcome.detail == "not found"
    answers = []
    for person_id in (theirs, uuid4()):
        response = post_command(client, name, _payload(name, person_id))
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
    assert portal_rows() == their_rows


@pytest.mark.django_db
def test_refusals_answer_409_over_http(world: World) -> None:
    """Each of the five new error codes answers 409 over HTTP, with the code
    in the body; a person who is not this company's answers 404."""
    admin = world.admin
    client = world.client("admin")
    set_company(world.company.id)
    no_email = new_person(admin, email="")
    set_owners(admin, world.fresh_unit(), [no_email])
    shut = new_owner(world)
    invite(admin, shut.person_id)
    set_access(admin, shut.person_id, False)
    holder = new_owner(world)
    signed_up(world, holder)
    set_company(world.company.id)
    namesake = new_owner(world, email=holder.email)
    never_invited = new_owner(world)

    cases: list[tuple[str, dict[str, Any], str]] = [
        ("invite_owner", {"person_id": str(no_email)}, "no_email"),
        ("invite_owner", {"person_id": str(new_person(admin))}, "not_an_owner"),
        ("invite_owner", {"person_id": str(shut.person_id)}, "login_disabled"),
        ("invite_owner", {"person_id": str(namesake.person_id)}, "email_in_use"),
        (
            "set_portal_access",
            {"person_id": str(never_invited.person_id), "active": False},
            "no_access",
        ),
        (
            "set_portal_access",
            {"person_id": str(never_invited.person_id), "active": True},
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
        ("invite_owner", {}, "payload.person_id: missing"),
        ("invite_owner", {"person_id": "nobody"}, "payload.person_id: uuid_parsing"),
        (
            "invite_owner",
            {"person_id": str(uuid4()), "email": "x@example.com"},
            "payload.email: extra_forbidden",
        ),
        (
            "set_portal_access",
            {"person_id": str(uuid4())},
            "payload.active: missing",
        ),
        (
            "set_portal_access",
            {"person_id": str(uuid4()), "active": "false"},
            "payload.active: bool_type",
        ),
        (
            "set_portal_access",
            {"person_id": str(uuid4()), "active": 0},
            "payload.active: bool_type",
        ),
    ],
)
def test_payload_rules(
    world: World, name: str, payload: dict[str, Any], detail: str
) -> None:
    """A payload names one person and nothing else, and `active` is a
    boolean and not a word or a number that reads like one."""
    outcome = _refused(name, payload, world.admin, "validation_error")
    assert outcome.detail == detail


# --- P1-3: who may call ------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_roles(world: World, name: str) -> None:
    """An admin and a manager may invite an owner and change a person's
    access; an accountant and a read-only user may do neither, in process
    and over HTTP."""
    assert registered_commands()[name].permission_roles == MAY_CALL
    for role in ROLES:
        for over_http in (False, True):
            set_company(world.company.id)
            owner = new_owner(world)
            # Something for set_portal_access to shut.
            invite(world.admin, owner.person_id)
            payload = _payload(name, owner.person_id)
            before = portal_rows()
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
                assert portal_rows() != before
            else:
                assert outcome_name == "denied_permission", (role, over_http)
                assert status in (None, 403)
                assert portal_rows() == before


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_an_agent_may_only_propose(world: World, name: str) -> None:
    """An agent's call ends `proposed` at the default level and changes no
    login and no invite; `auto` is refused for the command, and a stored
    `auto` is read as `suggest`. A proposal a staff member approves runs
    under that staff member's name."""
    assert registered_commands()[name].agent_may_execute is False
    assert registered_commands()[name].moves_money is False
    owner = new_owner(world)
    invite(world.admin, owner.person_id)
    payload = _payload(name, owner.person_id)
    before = portal_rows()

    proposed = run_command(name, payload, world.agent)
    assert proposed.outcome == "proposed", proposed
    assert portal_rows() == before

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
    still_proposed = run_command(name, payload, world.agent)
    assert still_proposed.outcome == "proposed", still_proposed
    assert portal_rows() == before

    # Approved by the manager, the stored call runs as the manager.
    assert still_proposed.result is not None
    proposal_id = still_proposed.result["proposal_id"]
    approved = run_command(
        "approve_proposal", {"proposal_id": proposal_id}, world.actors["manager"]
    )
    assert approved.outcome == "executed", approved
    assert Proposal.objects.get(pk=proposal_id).status == "approved"
    if name == "invite_owner":
        newest = PortalInvite.objects.filter(person_id=owner.person_id).latest(
            "created_at"
        )
        assert newest.invited_by_id == world.staff_ids["manager"]
    else:
        login = login_row(owner.person_id)
        assert login is not None and login.is_active is False


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_the_system_actor_is_refused(world: World, name: str) -> None:
    """Neither command runs for the system actor: an invite and a change of
    access are recorded under a staff member's name."""
    owner = new_owner(world)
    invite(world.admin, owner.person_id)
    before = portal_rows()
    outcome = run_command(
        name, _payload(name, owner.person_id), system_actor(world.company.id)
    )
    assert (outcome.outcome, outcome.error_code) == ("denied_permission", "forbidden")
    assert portal_rows() == before


@pytest.mark.django_db
@pytest.mark.parametrize("name", COMMANDS)
def test_commands_take_the_no_key_lock_on_the_person(world: World, name: str) -> None:
    """Both commands lock the person's row before they look at anything, and
    with the lock that lets an insert naming the person through."""
    owner = new_owner(world)
    invite(world.admin, owner.person_id)
    with CaptureQueriesContext(connection) as queries:
        executed(name, _payload(name, owner.person_id), world.admin)
    statements = [query["sql"] for query in queries]
    locks = [
        index
        for index, sql in enumerate(statements)
        if 'FROM "person"' in sql and "FOR " in sql
    ]
    assert len(locks) == 1
    assert statements[locks[0]].endswith("FOR NO KEY UPDATE")

    # Nothing of the portal's two tables is read or written before the lock.
    def touches_the_portal(sql: str) -> bool:
        return "portal_user" in sql or "portal_invite" in sql

    assert not any(touches_the_portal(sql) for sql in statements[: locks[0]])
    assert any(touches_the_portal(sql) for sql in statements[locks[0] :])


# --- P1-4: shutting access, and opening it again -----------------------------------


@pytest.mark.django_db
def test_shut_access_stays_shut(world: World) -> None:
    """protects=shutting a person's access ends sign-in, open sessions and
    old links for good, also after it is opened again;
    fails_when=an old password, session or link works after a disabling,
    with or without an enabling after it, or a login shut by a direct update
    comes back with its password;
    no_claim=one login, and one person invited and never signed in.
    """
    admin = world.admin
    owner = new_owner(world)
    # Two sessions opened before: one is tried after the disabling, the
    # other only after the enabling, so that it is still there to be tried.
    used_invite = invite(admin, owner.person_id)
    used_token = token_of(used_invite)
    first_session = ApiClient()
    assert activate(first_session, used_token).status_code == 200
    second_session = signed_in(owner.company_id, owner.email)
    for session in (first_session, second_session):
        assert session.get("/api/portal/me").status_code == 200
    set_company(world.company.id)
    # A reset invite made before the disabling.
    reset_token = token_of(invite(admin, owner.person_id))
    assert ApiClient().post("/api/portal/invite", {"token": reset_token}).json() == {
        "full_name": Person.objects.get(pk=owner.person_id).full_name,
        "email": owner.email,
    }
    set_company(world.company.id)
    reset_invite = PortalInvite.objects.filter(person_id=owner.person_id).latest(
        "created_at"
    )

    def all_shut(stage: str) -> None:
        """The right password, the link that set it, the reset link and the
        manager's taking of either link all fail."""
        wrong = portal_login(ApiClient(), owner.company_id, owner.email, OWNER_PASSWORD)
        assert wrong.status_code == 401, stage
        assert wrong.json() == {"error": "invalid_credentials"}, stage
        for token in (reset_token, used_token):
            for path, body in (
                ("/api/portal/invite", {"token": token}),
                ("/api/portal/activate", {"token": token, "password": OTHER_PASSWORD}),
            ):
                answer = ApiClient().post(path, body)
                assert answer.status_code == 404, (stage, path)
                assert answer.json() == NOT_FOUND, (stage, path)
        manager = world.client("manager")
        for invite_id in (reset_invite.id, used_invite):
            taken = manager.post(f"/api/portal-invites/{invite_id}/link")
            assert taken.status_code == 404, stage
            assert taken.json() == NOT_FOUND, stage
        set_company(world.company.id)

    set_access(admin, owner.person_id, False)
    login = login_row(owner.person_id)
    assert login is not None
    assert (login.is_active, login.has_usable_password()) == (False, False)
    # The invite that set the password is forgotten with the password.
    assert login.password_invite_id is None
    assert login.access_changed_at is not None
    assert login.access_changed_at > reset_invite.created_at
    shut_at, shut_password = login.access_changed_at, login.password

    gone = first_session.get("/api/portal/me")
    assert gone.status_code == 401
    assert gone.json() == UNAUTHORIZED
    all_shut("shut")

    # Opened again: nothing that existed comes back.
    set_access(admin, owner.person_id, True)
    login = login_row(owner.person_id)
    assert login is not None
    assert (login.is_active, login.has_usable_password()) == (True, False)
    assert login.access_changed_at is not None and login.access_changed_at > shut_at
    assert login.email == owner.email
    # Thrown away once more: not even the unusable password is the same.
    assert login.password != shut_password and login.password_invite_id is None
    still_gone = second_session.get("/api/portal/me")
    assert still_gone.status_code == 401
    assert still_gone.json() == UNAUTHORIZED
    assert first_session.get("/api/portal/me").status_code == 401
    all_shut("opened again")

    # A new invite, once used, signs the person in, with the new password
    # and not the old one.
    new_token = token_of(invite(admin, owner.person_id))
    fresh = ApiClient()
    assert activate(fresh, new_token, OTHER_PASSWORD).status_code == 200
    assert fresh.get("/api/portal/me").status_code == 200
    assert (
        portal_login(
            ApiClient(), owner.company_id, owner.email, OTHER_PASSWORD
        ).status_code
        == 200
    )
    assert (
        portal_login(
            ApiClient(), owner.company_id, owner.email, OWNER_PASSWORD
        ).status_code
        == 401
    )
    # And the links from before the disabling are still dead.
    for token in (reset_token, used_token):
        assert activate(ApiClient(), token, OWNER_PASSWORD).status_code == 404

    # A login turned off by a direct update of its row, around the command:
    # its password is still in place, and nothing says when it was shut.
    direct = new_owner(world)
    direct_invite = invite(admin, direct.person_id)
    direct_token = token_of(direct_invite)
    direct_session = ApiClient()
    assert activate(direct_session, direct_token).status_code == 200
    set_company(world.company.id)
    assert PortalUser.objects.filter(person_id=direct.person_id).update(is_active=False)
    turned_off = login_row(direct.person_id)
    assert turned_off is not None
    assert turned_off.has_usable_password() and turned_off.access_changed_at is None
    assert turned_off.password_invite_id == direct_invite
    assert portal_login(ApiClient(), direct.company_id, direct.email).status_code == 401
    set_company(world.company.id)
    # Opened by the command, it does not come back with its password.
    set_access(admin, direct.person_id, True)
    opened = login_row(direct.person_id)
    assert opened is not None
    assert (opened.is_active, opened.has_usable_password()) == (True, False)
    assert opened.password_invite_id is None and opened.access_changed_at is not None
    old_password = portal_login(ApiClient(), direct.company_id, direct.email)
    assert old_password.status_code == 401
    assert old_password.json() == {"error": "invalid_credentials"}
    assert direct_session.get("/api/portal/me").status_code == 401
    assert activate(ApiClient(), direct_token).status_code == 404


@pytest.mark.django_db
def test_shutting_before_a_password_is_set_kills_the_link(world: World) -> None:
    """For a person with a usable invite and no login, shutting makes a
    login that is off, with no email and no password, and the invite is
    spent, also after access is opened again; a new invite then works."""
    admin = world.admin
    owner = new_owner(world)
    invite_id = invite(admin, owner.person_id)
    token = token_of(invite_id)
    assert ApiClient().post("/api/portal/invite", {"token": token}).status_code == 200
    set_company(world.company.id)

    set_access(admin, owner.person_id, False)
    login = login_row(owner.person_id)
    assert login is not None
    assert (login.email, login.is_active, login.password_invite_id) == (
        None,
        False,
        None,
    )
    assert login.has_usable_password() is False
    assert login.access_changed_at is not None

    def link_is_dead() -> None:
        assert (
            ApiClient().post("/api/portal/invite", {"token": token}).status_code == 404
        )
        assert activate(ApiClient(), token).status_code == 404
        taken = world.client("admin").post(f"/api/portal-invites/{invite_id}/link")
        assert taken.status_code == 404
        set_company(world.company.id)

    link_is_dead()
    assert login_row(owner.person_id) == login

    set_access(admin, owner.person_id, True)
    link_is_dead()
    opened = login_row(owner.person_id)
    assert opened is not None
    assert (opened.email, opened.is_active, opened.has_usable_password()) == (
        None,
        True,
        False,
    )

    # A second person shut the same way: two logins with no email do not
    # collide.
    second = new_owner(world)
    invite(admin, second.person_id)
    set_access(admin, second.person_id, False)
    assert PortalUser.objects.filter(email__isnull=True).count() == 2

    new_token = token_of(invite(admin, owner.person_id))
    client = ApiClient()
    assert activate(client, new_token).status_code == 200
    assert client.get("/api/portal/me").json()["email"] == owner.email
    set_company(world.company.id)
    signed = login_row(owner.person_id)
    assert signed is not None and signed.email == owner.email


@pytest.mark.django_db
def test_no_access_and_the_present_state(world: World) -> None:
    """`no_access` for a person with no login and no invite, and for opening
    the access of a person with no login. A call that asks for the state the
    login is already in ends `executed` and changes nothing, the time of the
    last change included."""
    admin = world.admin
    never_invited = new_owner(world)
    for active in (False, True):
        _refused(
            "set_portal_access",
            {"person_id": str(never_invited.person_id), "active": active},
            admin,
            "no_access",
        )
    assert login_row(never_invited.person_id) is None

    # Invited, with no login: there is nothing to open.
    invited = new_owner(world)
    invite(admin, invited.person_id)
    _refused(
        "set_portal_access",
        {"person_id": str(invited.person_id), "active": True},
        admin,
        "no_access",
    )
    assert login_row(invited.person_id) is None

    def unchanged(person_id: UUID, active: bool) -> None:
        before = portal_rows()
        result = executed(
            "set_portal_access", {"person_id": str(person_id), "active": active}, admin
        )
        assert result == {"active": active}
        assert portal_rows() == before

    # On, with a password: asked to be on.
    owner = new_owner(world)
    session = signed_up(world, owner)
    set_company(world.company.id)
    unchanged(owner.person_id, True)
    assert session.get("/api/portal/me").status_code == 200
    set_company(world.company.id)

    # Off: asked to be off, twice over.
    set_access(admin, owner.person_id, False)
    unchanged(owner.person_id, False)
    unchanged(owner.person_id, False)

    # On again, with no password: asked to be on.
    set_access(admin, owner.person_id, True)
    unchanged(owner.person_id, True)


@pytest.mark.django_db
def test_set_portal_access_result_and_audit(world: World) -> None:
    """The result is `{active}`, and the audit entry names the person, the
    state asked for and the staff member, for the whole company."""
    owner = new_owner(world)
    invite(world.admin, owner.person_id)
    manager = world.actors["manager"]
    outcome = run_command(
        "set_portal_access",
        {"person_id": str(owner.person_id), "active": False},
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
    assert entry.payload == {"person_id": str(owner.person_id), "active": False}
    assert entry.actor_id is not None
    assert StaffUser.objects.get(pk=entry.actor_id).role == "manager"
    assert AuditEntry.objects.filter(command_name="set_portal_access").count() == 1


@pytest.mark.django_db
def test_an_expired_invite_can_still_be_shut(world: World) -> None:
    """A person whose only invite has expired has been invited: shutting
    their access makes a login that is off, so that no later link works
    until a staff member opens it."""
    owner = new_owner(world)
    insert_invite(
        world.company.id,
        owner.person_id,
        owner.email,
        world.staff_ids["admin"],
        datetime.timedelta(days=30),
    )
    set_access(world.admin, owner.person_id, False)
    login = login_row(owner.person_id)
    assert login is not None and login.is_active is False
    _refused(
        "invite_owner",
        {"person_id": str(owner.person_id)},
        world.admin,
        "login_disabled",
    )

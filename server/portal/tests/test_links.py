"""Links and setting a password (P1-5 to P1-8): taking an invite's link,
what a link is for, using it once, and what is stored and what is not.

No test here prints a token, a link or a password: an assertion that
compares one says only which case failed.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.contrib.sessions.models import Session
from django.core import signing
from django.db import connection

from actions.tests.world import World, post_command, table_rows
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, staff_actor
from portal import logins
from portal.models import PortalInvite, PortalUser
from portal.tests.support import (
    NOT_FOUND,
    OTHER_PASSWORD,
    OWNER_PASSWORD,
    UNAUTHORIZED,
    Owner,
    activate,
    fixture_invite_id,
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

LINK_PREFIX = "/portal/activate#token="
NO_STORE = "no-store"


def _link(invite_id: UUID) -> str:
    return f"/api/portal-invites/{invite_id}/link"


def _spent(world: World) -> dict[str, tuple[Owner, UUID]]:
    """One invite of each kind that is spent, each the newest invite of a
    person of its own, with that person. The company is left set."""
    admin = world.admin
    today = read_today()
    admin_id = world.staff_ids["admin"]
    spent: dict[str, tuple[Owner, UUID]] = {}

    # Made seven days and a second ago: it expired a second ago.
    owner = new_owner(world)
    spent["expired"] = (
        owner,
        insert_invite(
            world.company.id,
            owner.person_id,
            owner.email,
            admin_id,
            datetime.timedelta(days=7, seconds=1),
        ),
    )

    # Used: it set the password the login has.
    owner = new_owner(world)
    invite_id = invite(admin, owner.person_id)
    assert activate(ApiClient(), token_of(invite_id)).status_code == 200
    set_company(world.company.id)
    spent["used"] = (owner, invite_id)

    # Replaced: a newer invite was made by the command a moment later.
    owner = new_owner(world)
    invite_id = invite(admin, owner.person_id)
    invite(admin, owner.person_id)
    spent["replaced"] = (owner, invite_id)

    # Replaced, with days between the two: the older row has a past time.
    owner = new_owner(world)
    invite_id = insert_invite(
        world.company.id,
        owner.person_id,
        owner.email,
        admin_id,
        datetime.timedelta(days=2),
    )
    invite(admin, owner.person_id)
    spent["replaced days later"] = (owner, invite_id)

    # Made before the access was shut, for a person with no password yet.
    owner = new_owner(world)
    invite_id = invite(admin, owner.person_id)
    set_access(admin, owner.person_id, False)
    spent["shut"] = (owner, invite_id)

    # The same, and the access opened again afterwards.
    owner = new_owner(world)
    invite_id = invite(admin, owner.person_id)
    set_access(admin, owner.person_id, False)
    set_access(admin, owner.person_id, True)
    spent["shut and opened"] = (owner, invite_id)

    # A reset invite made before the access of a login with a password was
    # shut and opened again.
    owner = new_owner(world)
    signed_up(world, owner)
    set_company(world.company.id)
    invite_id = invite(admin, owner.person_id)
    set_access(admin, owner.person_id, False)
    set_access(admin, owner.person_id, True)
    spent["reset, shut and opened"] = (owner, invite_id)

    # Used, and the access then shut and opened again: the login no longer
    # names the invite that set its password, and the invite is spent still.
    owner = new_owner(world)
    invite_id = invite(admin, owner.person_id)
    assert activate(ApiClient(), token_of(invite_id)).status_code == 200
    set_company(world.company.id)
    set_access(admin, owner.person_id, False)
    set_access(admin, owner.person_id, True)
    spent["used, shut and opened"] = (owner, invite_id)

    # The person sold: the unit has another owner from today on.
    owner = new_owner(world)
    invite_id = invite(admin, owner.person_id)
    set_owners(admin, owner.unit_id, [new_person(admin)], today.iso)
    spent["no longer an owner"] = (owner, invite_id)
    return spent


def _tampered(token: str) -> dict[str, str]:
    """Tokens that are not this server's links: one character of each of
    the three parts of a real one changed, and strings signed for something
    else or not signed at all. None of them is the token itself."""
    payload, stamp, signature = token.split(":")
    company_id, invite_id = logins.read_token(token)

    def changed(text: str) -> str:
        return ("A" if text[0] != "A" else "B") + text[1:]

    bad = {
        "payload changed": f"{changed(payload)}:{stamp}:{signature}",
        "time changed": f"{payload}:{changed(stamp)}:{signature}",
        "signature changed": f"{payload}:{stamp}:{changed(signature)}",
        "last character changed": token[:-1] + ("A" if token[-1] != "A" else "B"),
        "another salt": signing.dumps(
            {"c": str(company_id), "i": str(invite_id)}, salt="portal.other"
        ),
        "no salt": signing.dumps({"c": str(company_id), "i": str(invite_id)}),
        "another secret": signing.dumps(
            {"c": str(company_id), "i": str(invite_id)},
            key="not-the-servers-secret",
            salt=logins.TOKEN_SALT,
        ),
        "unsigned": payload,
        "empty": "",
        "not a token": "token",
        # Signed by this server as a link, and naming nothing that exists.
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
    assert token not in bad.values()
    return bad


# --- P1-5: taking a link ----------------------------------------------------------


@pytest.mark.django_db
def test_taking_a_link_is_recorded(world: World) -> None:
    """protects=every link a staff member takes leaves their name in the
    audit log;
    fails_when=a link is returned with no entry, or to a role or a session
    that may not have it;
    no_claim=one invite.
    """
    owner = new_owner(world)
    invite_id = invite(world.admin, owner.person_id)
    path = _link(invite_id)

    def takings() -> list[tuple[Any, ...]]:
        set_company(world.company.id)
        return list(
            AuditEntry.objects.filter(
                command_name="take_portal_link",
                payload__person_id=str(owner.person_id),
            )
            .order_by("occurred_at", "id")
            .values_list(
                "actor_type",
                "actor_id",
                "payload",
                "outcome",
                # Every other column is null.
                "association_id",
                "proposal_id",
                "idempotency_key",
                "error_code",
                "error_detail",
            )
        )

    def request_ids(command_name: str | None = None) -> list[UUID]:
        set_company(world.company.id)
        entries = AuditEntry.objects.all()
        if command_name is not None:
            entries = entries.filter(command_name=command_name)
        return list(entries.values_list("request_id", flat=True))

    assert takings() == []
    expected = []
    # Signed in first: a sign-in moves the staff member's last_login.
    clients = {role: world.client(role) for role in ("admin", "manager")}
    for role in ("admin", "manager", "admin"):
        set_company(world.company.id)
        before = table_rows()
        response = clients[role].post(path)
        assert response.status_code == 200, role
        assert NO_STORE in response.headers["Cache-Control"]
        body = response.json()
        assert set(body) == {"path"}
        assert body["path"].startswith(LINK_PREFIX)
        # The link is this invite's, and it works.
        token = body["path"].removeprefix(LINK_PREFIX)
        assert logins.read_token(token) == (world.company.id, invite_id)
        shown = ApiClient().post("/api/portal/invite", {"token": token})
        assert shown.status_code == 200, role
        assert shown.json()["email"] == owner.email
        # One entry for each taking, naming who took it, and nothing else
        # written.
        expected.append(
            (
                "staff",
                world.staff_ids[role],
                {"person_id": str(owner.person_id), "invite_id": str(invite_id)},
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
        taken = request_ids("take_portal_link")
        assert len(set(taken)) == len(taken) == len(expected)
        everyone = request_ids()
        assert all(everyone.count(request_id) == 1 for request_id in taken)
        after = table_rows()
        assert len(after.pop("audit_entry")) == len(before.pop("audit_entry")) + 1
        assert after == before

    # The two roles that may not have a link are refused before the invite
    # is looked at: the same answer for one that exists and one that does not.
    for role in ("accountant", "read_only"):
        client = world.client(role)
        for target in (path, _link(uuid4())):
            response = client.post(target)
            assert response.status_code == 403, role
            assert response.json() == {"detail": "forbidden"}
            assert NO_STORE in response.headers["Cache-Control"]

    # No session, and an owner's session.
    signed_up(world, owner)
    for client in (ApiClient(), signed_in(owner.company_id, owner.email)):
        response = client.post(path)
        assert response.status_code == 401
        assert response.json() == UNAUTHORIZED
        assert NO_STORE in response.headers["Cache-Control"]

    # Without the CSRF header a signed-in admin is refused as well.
    no_csrf = world.client("admin").post(path, csrf=False)
    assert no_csrf.status_code == 403
    assert no_csrf.json() == {"detail": "CSRF check Failed"}
    assert NO_STORE in no_csrf.headers["Cache-Control"]

    # An invite's id that is no id is refused for its shape.
    malformed = world.client("admin").post("/api/portal-invites/not-an-id/link")
    assert malformed.status_code == 422
    assert NO_STORE in malformed.headers["Cache-Control"]

    # None of the refusals left an entry.
    assert takings() == expected


@pytest.mark.django_db
def test_a_spent_invite_has_no_link(world: World, two_companies: TwoCompanies) -> None:
    """Taking a link answers 404 for an invite of another company, an
    expired one, a used one, one a newer invite replaced, one made before
    the access was shut, and one whose person no longer owns a unit; with
    one body, and with nothing written."""
    spent = _spent(world)
    targets = {kind: invite_id for kind, (_, invite_id) in spent.items()}
    # The fixture's invite of the other company's owner, which was used.
    targets["another company's"] = fixture_invite_id(two_companies.b.id)
    targets["no such invite"] = uuid4()
    # The other company's invite is a usable one: its own admin can take it.
    set_company(two_companies.b.id)
    usable_there = invite(
        staff_actor(two_companies.b.admin_id), two_companies.b.person_ids[0]
    )
    targets["another company's, usable"] = usable_there
    theirs = ApiClient()
    assert theirs.login(two_companies.b.admin_email).status_code == 200
    assert theirs.post(_link(usable_there)).status_code == 200

    client = world.client("manager")
    set_company(world.company.id)
    before = table_rows()
    for kind, invite_id in targets.items():
        response = client.post(_link(invite_id))
        assert response.status_code == 404, kind
        assert response.json() == NOT_FOUND, kind
        assert NO_STORE in response.headers["Cache-Control"], kind
    set_company(world.company.id)
    assert table_rows() == before


@pytest.mark.django_db
def test_link_is_stored_nowhere(world: World) -> None:
    """protects=a link cannot be read back out of the database or the audit
    log;
    fails_when=the part of the token that names the invite is found in any
    stored row, or the command's result holds more than its three keys;
    no_claim=the three tables named; not the server's logs.
    """
    owner = new_owner(world)
    manager = world.client("manager")

    # An invite, its taking and its use, each over HTTP.
    invited = post_command(manager, "invite_owner", {"person_id": str(owner.person_id)})
    assert invited.status_code == 200
    result = invited.json()["result"]
    assert set(result) == {"invite_id", "expires_at", "kind"}
    invite_id = result["invite_id"]
    taken = manager.post(_link(UUID(invite_id)))
    assert taken.status_code == 200
    token = taken.json()["path"].removeprefix(LINK_PREFIX)
    # The first part is the same every time the link is taken.
    first_part = token.split(":")[0]
    again = manager.post(_link(UUID(invite_id)))
    assert again.json()["path"].removeprefix(LINK_PREFIX).split(":")[0] == first_part
    assert len(first_part) > 40
    owner_client = ApiClient()
    assert activate(owner_client, token).status_code == 200
    assert owner_client.get("/api/portal/me").status_code == 200

    set_company(world.company.id)

    def rows_holding(table: str, text: str) -> int:
        with connection.cursor() as cursor:
            cursor.execute(
                f'SELECT count(*) FROM "{table}" t WHERE strpos(t::text, %s) > 0',
                [text],
            )
            return int(cursor.fetchone()[0])

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
            "ORDER BY table_name"
        )
        every_table = [str(name) for (name,) in cursor.fetchall()]
    named = ("command_result", "audit_entry", "portal_invite")
    assert set(named) <= set(every_table)
    assert {"portal_user", "django_session", "axes_accesslog"} <= set(every_table)

    # The search can find what is there: each of the three tables names the
    # invite by its id.
    for table in named:
        assert rows_holding(table, invite_id) >= 1, table
    # And no table at all holds the part of the token that names the invite,
    # the whole token, or the password.
    secrets = {
        "token's first part": first_part,
        "token": token,
        "password": OWNER_PASSWORD,
    }
    for table in every_table:
        for what, text in secrets.items():
            assert rows_holding(table, text) == 0, (table, what)

    # What the three calls stored says who, whom and which invite, and no more.
    stored = {
        entry.command_name: entry.payload
        for entry in AuditEntry.objects.filter(
            command_name__in=(
                "invite_owner",
                "take_portal_link",
                "activate_portal_login",
            )
        ).order_by("occurred_at", "id")
    }
    person = str(owner.person_id)
    assert stored == {
        "invite_owner": {"person_id": person},
        "take_portal_link": {"person_id": person, "invite_id": invite_id},
        "activate_portal_login": {
            "person_id": person,
            "invite_id": invite_id,
            "kind": "new",
        },
    }


# --- P1-6 and P1-7: a link works once ------------------------------------------------


@pytest.mark.django_db
def test_invite_works_once(world: World) -> None:
    """protects=a link sets one password, once, within seven days, and only
    while it is the newest and the person still owns;
    fails_when=a used, expired, replaced, shut or tampered link is accepted,
    or the answers differ in a way that tells them apart;
    no_claim=expired and older invites are rows inserted with past times.
    """
    # A usable invite, to tamper with and to prove the endpoints work.
    usable_owner = new_owner(world)
    usable = token_of(invite(world.admin, usable_owner.person_id))
    dead = {
        f"spent: {kind}": token_of(invite_id)
        for kind, (_, invite_id) in _spent(world).items()
    }
    dead.update(
        {f"tampered: {kind}": token for kind, token in _tampered(usable).items()}
    )
    assert len(dead) == 9 + 15

    set_company(world.company.id)
    before = portal_rows()
    sessions = Session.objects.count()
    answers = set()
    for kind, token in dead.items():
        for path, body in (
            ("/api/portal/invite", {"token": token}),
            ("/api/portal/activate", {"token": token, "password": OWNER_PASSWORD}),
        ):
            client = ApiClient()
            response = client.post(path, body)
            assert response.status_code == 404, (kind, path)
            assert response.json() == NOT_FOUND, (kind, path)
            assert NO_STORE in response.headers["Cache-Control"], (kind, path)
            assert "sessionid" not in client.client.cookies, (kind, path)
            assert client.get("/api/portal/me").status_code == 401, (kind, path)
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
    assert len(answers) == 1
    # No dead link made or changed a login, used up an invite, or opened a
    # session.
    set_company(world.company.id)
    assert portal_rows() == before
    assert Session.objects.count() == sessions

    # The usable link was not harmed by any of that: it says whose password
    # it sets, and sets it once.
    shown = ApiClient().post("/api/portal/invite", {"token": usable})
    assert shown.status_code == 200
    assert NO_STORE in shown.headers["Cache-Control"]
    set_company(world.company.id)
    assert shown.json() == {
        "full_name": Person.objects.get(pk=usable_owner.person_id).full_name,
        "email": usable_owner.email,
    }
    assert activate(ApiClient(), usable).status_code == 200
    set_company(world.company.id)
    after_use = portal_rows()
    for path, body in (
        ("/api/portal/invite", {"token": usable}),
        ("/api/portal/activate", {"token": usable, "password": OTHER_PASSWORD}),
    ):
        again = ApiClient().post(path, body)
        assert again.status_code == 404, path
        assert again.json() == NOT_FOUND, path
    set_company(world.company.id)
    assert portal_rows() == after_use
    # The password is the one the first use set.
    assert (
        portal_login(
            ApiClient(), usable_owner.company_id, usable_owner.email, OWNER_PASSWORD
        ).status_code
        == 200
    )
    assert (
        portal_login(
            ApiClient(), usable_owner.company_id, usable_owner.email, OTHER_PASSWORD
        ).status_code
        == 401
    )


@pytest.mark.django_db
def test_an_invite_lasts_seven_days_and_the_newest_wins(world: World) -> None:
    """An invite made almost seven days ago still works. Of two invites
    made at the same instant the one with the greater id is the newest, and
    the other is spent."""
    admin_id = world.staff_ids["admin"]
    owner = new_owner(world)
    old = insert_invite(
        world.company.id,
        owner.person_id,
        owner.email,
        admin_id,
        datetime.timedelta(days=6, hours=23),
    )
    assert logins.usable_invite(owner.person_id) is not None
    assert activate(ApiClient(), token_of(old)).status_code == 200
    set_company(world.company.id)

    twin = new_owner(world)
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO portal_invite (company_id, person_id, email, invited_by_id) "
            "VALUES (%s, %s, %s, %s), (%s, %s, %s, %s) RETURNING id, created_at",
            [world.company.id, twin.person_id, twin.email, admin_id] * 2,
        )
        (first, first_at), (second, second_at) = cursor.fetchall()
    assert first_at == second_at
    older, newer = sorted((first, second))
    usable = logins.usable_invite(twin.person_id)
    assert usable is not None and usable.id == newer
    assert activate(ApiClient(), token_of(older)).status_code == 404
    set_company(world.company.id)
    assert login_row(twin.person_id) is None
    assert activate(ApiClient(), token_of(newer)).status_code == 200


@pytest.mark.django_db
def test_activation_creates_the_login_and_signs_in(world: World) -> None:
    """A usable link and a good password make the login with the invite's
    email, answer as GET /api/portal/me does, and leave a session."""
    owner = new_owner(world)
    invite_id = invite(world.admin, owner.person_id)
    # The person's email changes after the invite: the login gets the email
    # the invite was made for.
    Person.objects.filter(pk=owner.person_id).update(email="moved@example.com")
    assert login_row(owner.person_id) is None
    full_name = Person.objects.get(pk=owner.person_id).full_name
    # The link's page is told the invite's email, and the staff's list
    # shows the person's email as it is today.
    shown = ApiClient().post("/api/portal/invite", {"token": token_of(invite_id)})
    assert shown.status_code == 200
    assert shown.json() == {"full_name": full_name, "email": owner.email}
    listed = world.client("read_only").get(
        f"/api/associations/{world.association_id}/owners", {"limit": 200}
    )
    (row,) = [
        item
        for item in listed.json()["items"]
        if item["person"]["id"] == str(owner.person_id)
    ]
    assert row["person"]["email"] == "moved@example.com"
    assert (row["portal"], row["invite"]["id"]) == ("invited", str(invite_id))
    set_company(world.company.id)

    client = ApiClient()
    response = activate(client, token_of(invite_id))
    assert response.status_code == 200
    assert NO_STORE in response.headers["Cache-Control"]
    expected = {
        "person": {"id": str(owner.person_id), "full_name": full_name},
        "email": owner.email,
        "company": {"id": str(world.company.id), "name": world.company.name},
    }
    assert response.json() == expected
    session_cookie = response.cookies["sessionid"]
    assert session_cookie["httponly"] is True
    assert session_cookie["samesite"] == "Lax"

    me = client.get("/api/portal/me")
    assert me.status_code == 200
    assert me.json() == expected
    assert NO_STORE in me.headers["Cache-Control"]

    set_company(world.company.id)
    login = login_row(owner.person_id)
    assert login is not None
    assert (login.email, login.is_active, login.password_invite_id) == (
        owner.email,
        True,
        invite_id,
    )
    assert login.company_id == world.company.id
    assert login.password.startswith("argon2")
    assert login.check_password(OWNER_PASSWORD)
    assert login.access_changed_at is None
    assert login.last_login is not None
    assert PortalUser.objects.filter(person_id=owner.person_id).count() == 1


@pytest.mark.django_db
def test_activation_is_audited_without_secrets(world: World) -> None:
    """protects=setting a password leaves a record that holds no secret;
    fails_when=no entry is written, or it holds the password or the token;
    no_claim=one invite of each kind.
    """
    owner = new_owner(world)

    def entries() -> list[AuditEntry]:
        set_company(world.company.id)
        return list(
            AuditEntry.objects.filter(
                command_name="activate_portal_login",
                payload__person_id=str(owner.person_id),
            ).order_by("occurred_at", "id")
        )

    assert entries() == []
    for kind, password in (("new", OWNER_PASSWORD), ("reset", OTHER_PASSWORD)):
        set_company(world.company.id)
        invite_id = invite(world.admin, owner.person_id)
        token = token_of(invite_id)
        before = table_rows()
        assert activate(ApiClient(), token, password).status_code == 200

        written = entries()
        assert len(written) == (1 if kind == "new" else 2), kind
        entry = written[-1]
        assert (entry.actor_type, entry.actor_id, entry.outcome) == (
            "system",
            None,
            "executed",
        )
        assert entry.payload == {
            "person_id": str(owner.person_id),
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
        assert len(after.pop("audit_entry")) == len(before.pop("audit_entry")) + 1
        before.pop("portal_user")
        after.pop("portal_user")
        assert after == before
        # No column of the entry holds the password or any part of the token.
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT t::text FROM audit_entry t WHERE t.id = %s", [entry.id]
            )
            (row_text,) = cursor.fetchone()
        for part in (password, token, *token.split(":")):
            assert part not in row_text, kind

        # The same link again writes nothing.
        assert activate(ApiClient(), token, password).status_code == 404
        assert len(entries()) == len(written)


@pytest.mark.django_db
def test_a_reset_link_replaces_the_password(world: World) -> None:
    """Using a reset link replaces the password: the old one answers 401,
    the new one 200, and a session opened with the old one answers 401."""
    owner = new_owner(world)
    old_session = signed_up(world, owner)
    assert old_session.get("/api/portal/me").status_code == 200
    set_company(world.company.id)
    first = login_row(owner.person_id)
    assert first is not None

    reset = invite(world.admin, owner.person_id)
    new_session = ApiClient()
    assert activate(new_session, token_of(reset), OTHER_PASSWORD).status_code == 200

    set_company(world.company.id)
    login = login_row(owner.person_id)
    assert login is not None
    assert (login.id, login.email) == (first.id, owner.email)
    assert login.password_invite_id == reset
    assert login.password != first.password
    assert PortalUser.objects.filter(person_id=owner.person_id).count() == 1

    assert (
        portal_login(
            ApiClient(), owner.company_id, owner.email, OWNER_PASSWORD
        ).status_code
        == 401
    )
    assert (
        portal_login(
            ApiClient(), owner.company_id, owner.email, OTHER_PASSWORD
        ).status_code
        == 200
    )
    stale = old_session.get("/api/portal/me")
    assert stale.status_code == 401
    assert stale.json() == UNAUTHORIZED
    assert new_session.get("/api/portal/me").status_code == 200


# --- P1-8: what setting a password refuses -------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("password", "message"),
    [
        # Eleven characters.
        ("Xk9!mQ2z$Lp", "This password is too short."),
        # Digits only.
        ("839201746528", "This password is entirely numeric."),
        # On Django's list of common passwords.
        ("qwertyuiop123", "This password is too common."),
        # Equal to the invite's email, which is given to the validators as
        # the user's: no text of its own here, the test fills it in.
        (None, "The password is too similar to the email."),
        # And one that is only the email's own name.
        ("longownername", "The password is too similar to the email."),
    ],
)
def test_a_weak_password_is_refused(
    world: World, password: str | None, message: str
) -> None:
    """A password of 11 characters, and three of at least 12 characters,
    one of digits only, a common one and one equal to the invite's email,
    each answer 400 with messages; nothing is created and the invite stays
    usable."""
    owner = new_owner(world, email=f"longownername-{uuid4().hex[:6]}@example.com")
    invite_id = invite(world.admin, owner.person_id)
    token = token_of(invite_id)
    if password is None:
        password = PortalInvite.objects.get(pk=invite_id).email
        assert password == owner.email
    # Only the first is refused for its length.
    if message == "This password is too short.":
        assert len(password) == 11
    else:
        assert len(password) >= 12
    before = table_rows()

    client = ApiClient()
    response = activate(client, token, password)
    assert response.status_code == 400, response.content
    assert NO_STORE in response.headers["Cache-Control"]
    body = response.json()
    assert set(body) == {"error", "messages"}
    assert body["error"] == "weak_password"
    assert any(text.startswith(message) for text in body["messages"]), body
    assert "sessionid" not in client.client.cookies
    assert client.get("/api/portal/me").status_code == 401

    set_company(world.company.id)
    assert table_rows() == before
    assert login_row(owner.person_id) is None
    # The link still works, with a good password.
    assert activate(ApiClient(), token).status_code == 200


@pytest.mark.django_db
def test_an_email_taken_since_the_invite_is_a_conflict(world: World) -> None:
    """When the login of another person of the same company has taken the
    invite's email since the invite was made, using the link answers 409
    `email_in_use` and creates nothing; the same for a reset link whose
    email another person's login took in the meantime."""
    admin = world.admin
    # Two people of one company with one email, both invited while neither
    # has a login. The first to use a link gets the login.
    first = new_owner(world)
    second = new_owner(world, email=first.email)
    first_token = token_of(invite(admin, first.person_id))
    second_token = token_of(invite(admin, second.person_id))
    assert activate(ApiClient(), first_token).status_code == 200
    set_company(world.company.id)
    before = table_rows()

    client = ApiClient()
    response = activate(client, second_token, OTHER_PASSWORD)
    assert response.status_code == 409
    assert response.json() == {"error": "email_in_use"}
    assert NO_STORE in response.headers["Cache-Control"]
    assert "sessionid" not in client.client.cookies
    assert client.get("/api/portal/me").status_code == 401
    set_company(world.company.id)
    assert table_rows() == before
    assert login_row(second.person_id) is None
    # The link is not used up by the refusal: it still says whose it is.
    assert (
        ApiClient().post("/api/portal/invite", {"token": second_token}).status_code
        == 200
    )
    # The first person's login is as it was.
    assert (
        portal_login(
            ApiClient(), first.company_id, first.email, OWNER_PASSWORD
        ).status_code
        == 200
    )
    assert (
        portal_login(
            ApiClient(), first.company_id, first.email, OTHER_PASSWORD
        ).status_code
        == 401
    )

    # A login that exists, whose person's email became the first person's:
    # the reset link is refused and the login keeps its email and password.
    set_company(world.company.id)
    existing = new_owner(world)
    signed_up(world, existing)
    set_company(world.company.id)
    Person.objects.filter(pk=existing.person_id).update(email=first.email)
    # The command would refuse this invite, so the row is written around it.
    reset = token_of(
        insert_invite(
            world.company.id,
            existing.person_id,
            first.email,
            world.staff_ids["admin"],
            datetime.timedelta(0),
        )
    )
    before = table_rows()
    refused = activate(ApiClient(), reset, OTHER_PASSWORD)
    assert refused.status_code == 409
    assert refused.json() == {"error": "email_in_use"}
    set_company(world.company.id)
    assert table_rows() == before
    assert (
        portal_login(
            ApiClient(), existing.company_id, existing.email, OWNER_PASSWORD
        ).status_code
        == 200
    )


@pytest.mark.django_db
def test_the_token_endpoints_require_csrf(world: World) -> None:
    """Showing a link and using one without a CSRF token answer 403 as the
    staff sign-in does, and nothing is created."""
    owner = new_owner(world)
    token = token_of(invite(world.admin, owner.person_id))
    sessions = Session.objects.count()
    for path, body in (
        ("/api/portal/invite", {"token": token}),
        ("/api/portal/activate", {"token": token, "password": OWNER_PASSWORD}),
    ):
        # No cookie and no header, and the cookie without the header.
        bare = ApiClient()
        with_cookie = ApiClient()
        with_cookie.csrf_token()
        for client in (bare, with_cookie):
            response = client.post(path, body, csrf=False)
            assert response.status_code == 403, path
            assert response.json() == {"error": "csrf_failed"}, path
            assert NO_STORE in response.headers["Cache-Control"], path
            assert "sessionid" not in client.client.cookies
    set_company(world.company.id)
    assert login_row(owner.person_id) is None
    assert Session.objects.count() == sessions
    # With the token the same request is accepted.
    assert activate(ApiClient(), token).status_code == 200


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/portal/invite", {}),
        ("/api/portal/invite", {"token": 7}),
        ("/api/portal/activate", {"token": "x"}),
        ("/api/portal/activate", {"password": OWNER_PASSWORD}),
    ],
)
def test_a_body_without_its_fields_is_422(
    world: World, path: str, body: dict[str, Any]
) -> None:
    """A request without a token or a password is rejected with 422, and
    the answer is not stored either."""
    response = ApiClient().post(path, body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert NO_STORE in response.headers["Cache-Control"]

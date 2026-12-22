"""An owner's sign-in at the address of one company, the lockout counted
apart from staff and apart for each company, and the two kinds of session,
which never open each other's endpoints (P1-10 to P1-13).
"""

import json
import re
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from axes.models import AccessAttempt
from django.contrib.auth.hashers import get_hasher
from django.contrib.auth.models import AnonymousUser
from django.contrib.sessions.models import Session
from django.db import connection
from django.http import HttpRequest
from django.test.utils import CaptureQueriesContext

from accounts.backends import StaffBackend
from accounts.bootstrap import create_staff
from accounts.models import StaffUser
from actions.registry import registered_commands
from actions.tests.world import World
from conftest import PASSWORD, ApiClient, TwoCompanies
from portal import backends
from portal.api import MAX_EMAIL_LENGTH
from portal.auth import PortalSessionAuth
from portal.models import USERNAME_PREFIX, PortalUser, portal_username
from portal.tests.support import (
    OWNER_PASSWORD,
    UNAUTHORIZED,
    WRONG,
    Owner,
    activate,
    invite,
    login_row,
    new_email,
    new_owner,
    portal_login,
    set_access,
    signed_in,
    signed_up,
    token_of,
)
from tenancy.context import set_company
from tenancy.models import Person

INVALID = {"error": "invalid_credentials"}
LOCKED = {"error": "locked"}
NO_STORE = "no-store"

# The schema the web app is built against, as committed.
OPENAPI_FILE = Path(__file__).resolve().parents[3] / "web" / "openapi.json"

# The five portal endpoints that need an owner's session.
OWNER_ENDPOINTS = (
    ("post", "/api/portal/logout"),
    ("get", "/api/portal/me"),
    ("get", "/api/portal/units"),
    ("get", "/api/portal/units/{unit_id}/activity"),
    ("get", "/api/portal/associations/{association_id}/assessments"),
)
# The four of the questions an owner asks
# (docs/specs/m4-3-homeowner-assistant.md), which need that session too. What
# each answers its owner is held in assistant/tests/.
QUESTION_ENDPOINTS = (
    ("get", "/api/portal/questions"),
    ("post", "/api/portal/questions"),
    ("get", "/api/portal/questions/{question_id}"),
    ("post", "/api/portal/questions/{question_id}/person"),
)
# The two of the requests an owner sends to change a home
# (docs/specs/m2-3-architectural-requests.md), which need that session too.
# What each answers its owner is held in architectural/tests/.
ARCHITECTURAL_ENDPOINTS = (
    ("get", "/api/portal/architectural-requests"),
    ("post", "/api/portal/architectural-requests"),
)
# The two operations outside /api/portal/ that need no session at all.
OPEN_TO_ALL = {("get", "/api/auth/csrf"), ("post", "/api/auth/login")}


def _owner_with_password(world: World, email: str | None = None) -> Owner:
    """An owner whose link has been used: they can sign in. The company is
    left set to the world's."""
    owner = new_owner(world, email=email)
    signed_up(world, owner)
    set_company(world.company.id)
    return owner


def _expected_me(world: World, owner: Owner) -> dict[str, Any]:
    set_company(world.company.id)
    return {
        "person": {
            "id": str(owner.person_id),
            "full_name": Person.objects.get(pk=owner.person_id).full_name,
        },
        "email": owner.email,
        "company": {"id": str(world.company.id), "name": world.company.name},
    }


def _staff_fails(email: str, times: int) -> list[int]:
    return [ApiClient().login(email, WRONG).status_code for _ in range(times)]


def _portal_fails(company_id: UUID, email: str, times: int) -> list[int]:
    return [
        portal_login(ApiClient(), company_id, email, WRONG).status_code
        for _ in range(times)
    ]


def _counts() -> set[tuple[str, int]]:
    """What the lockout has counted so far: (name, failures)."""
    return {
        (str(name), int(failures))
        for name, failures in AccessAttempt.objects.values_list(
            "username", "failures_since_start"
        )
    }


# --- P1-10: signing in ---------------------------------------------------------


@pytest.mark.django_db
def test_portal_login_opens_a_session(world: World) -> None:
    """The right company, email and password answer 200 as GET
    /api/portal/me does and open an HttpOnly, SameSite=Lax session of twelve
    hours."""
    owner = _owner_with_password(world)
    expected = _expected_me(world, owner)

    client = ApiClient()
    response = portal_login(client, owner.company_id, owner.email)
    assert response.status_code == 200
    assert response.json() == expected
    assert NO_STORE in response.headers["Cache-Control"]
    cookie = response.cookies["sessionid"]
    assert cookie.value
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    assert cookie["max-age"] == 43200

    me = client.get("/api/portal/me")
    assert me.status_code == 200
    assert me.json() == expected
    assert NO_STORE in me.headers["Cache-Control"]
    set_company(world.company.id)
    login = login_row(owner.person_id)
    assert login is not None and login.last_login is not None
    # The name the lockout counts this login under.
    assert login.get_username() == f"portal:{world.company.id}:{owner.email}"
    assert login.get_username() == portal_username(world.company.id, owner.email)
    assert PortalUser.USERNAME_FIELD == "email"
    # Nothing in the portal calls full_clean() on a login: Django's own
    # clean() would write that name into the email. The model's clean()
    # leaves the email as it is, should anything ever call it.
    sources = [
        path
        for path in Path(__file__).resolve().parents[1].rglob("*.py")
        if "tests" not in path.parts
    ]
    assert len(sources) >= 10
    assert [path.name for path in sources if "full_clean" in path.read_text()] == []
    login.clean()
    assert login.email == owner.email


@pytest.mark.django_db
def test_portal_login_normalizes_the_email(world: World) -> None:
    """Capitals and surrounding spaces in the email still sign the owner in:
    the fixture's email, written in capitals with a space before and after
    it, signs in as the fixture's owner."""
    company = world.company
    email = company.owner_email
    typed = f" {email.upper()} "
    assert typed.strip().lower() == email and typed.strip() != email
    client = ApiClient()
    response = portal_login(client, company.id, typed, PASSWORD)
    assert response.status_code == 200, response.content
    assert response.json()["email"] == email
    assert response.json()["person"]["id"] == str(company.person_ids[0])
    assert client.get("/api/portal/me").json()["email"] == email
    # Typed as it is stored, the same login.
    plain = portal_login(ApiClient(), company.id, email, PASSWORD)
    assert plain.json() == response.json()

    # The same for an owner made here, with capitals in the middle too.
    made = f"owner-{uuid4().hex[:8]}@example.com"
    owner = _owner_with_password(world, email=made)
    mixed = f"  {made[0].upper()}{made[1:].replace('example', 'Example')} "
    assert mixed.strip().lower() == made and mixed.strip() != made
    response = portal_login(ApiClient(), owner.company_id, mixed)
    assert response.status_code == 200
    assert response.json()["email"] == owner.email


@pytest.mark.django_db
def test_bad_portal_credentials_are_one_401(
    world: World, two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A wrong password, an unknown email, a login with no usable password,
    a login that is off, the id of a company that does not exist, the id of
    another company, an email of 201 characters and an email that holds a
    NUL character answer 401 with one body and open no session; the unknown
    email, the unknown company and the login with no usable password each
    still hash a password, seen by counting the calls to the password
    hasher, so that every refusal takes as long as a wrong password."""
    ours, theirs = world.company.id, two_companies.b.id
    owner = _owner_with_password(world)
    # On, with no usable password: opened again after a disabling.
    reopened = _owner_with_password(world)
    set_access(world.admin, reopened.person_id, False)
    set_access(world.admin, reopened.person_id, True)
    # Off.
    shut = _owner_with_password(world)
    set_access(world.admin, shut.person_id, False)
    # Invited and never signed up: there is no login at all.
    invited = new_owner(world)
    invite(world.admin, invited.person_id)

    # The password the backend hashes itself when it finds no login.
    hashed: list[str] = []
    real = PortalUser.set_password

    def recording(self: PortalUser, raw_password: str | None) -> None:
        hashed.append(str(raw_password))
        real(self, raw_password)

    monkeypatch.setattr(PortalUser, "set_password", recording)

    # What the password hasher is asked to do, by anyone: `hash` for a
    # password it makes a hash of, `check` for one it compares with a hash.
    hasher = type(get_hasher())
    work: list[str] = []
    real_encode, real_verify = hasher.encode, hasher.verify

    def encode(self: Any, *args: Any, **kwargs: Any) -> Any:
        work.append("hash")
        return real_encode(self, *args, **kwargs)

    def verify(self: Any, *args: Any, **kwargs: Any) -> Any:
        work.append("check")
        return real_verify(self, *args, **kwargs)

    monkeypatch.setattr(hasher, "encode", encode)
    monkeypatch.setattr(hasher, "verify", verify)

    longest = f"{'a' * (MAX_EMAIL_LENGTH - len('@example.com'))}@example.com"
    assert MAX_EMAIL_LENGTH == 200 and len(longest) == 200
    # (company, email, password, whether the backend hashes for no login)
    cases: dict[str, tuple[UUID, str, str, bool]] = {
        "wrong password": (ours, owner.email, WRONG, False),
        "unknown email": (ours, new_email("nobody"), OWNER_PASSWORD, True),
        "no usable password": (ours, reopened.email, OWNER_PASSWORD, False),
        "login is off": (ours, shut.email, OWNER_PASSWORD, True),
        "invited only": (ours, invited.email, OWNER_PASSWORD, True),
        # A staff member's email and password, typed on the owners' page.
        "staff email": (ours, world.emails["manager"], PASSWORD, True),
        "no such company": (uuid4(), owner.email, OWNER_PASSWORD, True),
        # The right email and password, at another company's address.
        "another company": (theirs, owner.email, OWNER_PASSWORD, True),
        "an email of 200 characters": (ours, longest, OWNER_PASSWORD, True),
        "an email of 201 characters": (ours, f"b{longest}", OWNER_PASSWORD, False),
        # The owner's own email with a NUL character in it, which the
        # database could neither look for nor count under.
        "an email with a NUL": (
            ours,
            owner.email.replace("@", "\x00@"),
            OWNER_PASSWORD,
            False,
        ),
        "an email that is a NUL": (ours, "\x00", OWNER_PASSWORD, False),
    }
    # The two kinds of email that are refused at once, before anything is
    # looked for, hashed or counted.
    at_once = {case for case in cases if "201" in case or "NUL" in case}
    assert len(at_once) == 3
    answers = set()
    for case, (company_id, email, password, hashes) in cases.items():
        hashed.clear()
        work.clear()
        counted = _counts()
        client = ApiClient()
        response = portal_login(client, company_id, email, password)
        assert response.status_code == 401, case
        assert response.json() == INVALID, case
        assert NO_STORE in response.headers["Cache-Control"], case
        assert "sessionid" not in client.client.cookies, case
        assert client.get("/api/portal/me").status_code == 401, case
        answers.add(response.content)
        # No login was found for these: the backend hashes the password that
        # was typed anyway, once, so that the answer takes as long.
        assert hashed == ([password] if hashes else []), case
        # Every refusal costs the hasher one piece of work and no more: a
        # comparison for a wrong password, and a hash for everything else,
        # the login with no usable password among them, for which Django
        # hashes a text of its own. Only an email that no login can have,
        # one that is too long or holds a NUL, is answered without any.
        if case in at_once:
            assert work == [], case
        elif case == "wrong password":
            assert work == ["check"], case
        else:
            assert work == ["hash"], case
        # Each is counted under the name of that company and that email,
        # but for those two kinds of email, which are not looked at.
        if case in at_once:
            assert _counts() == counted, case
        else:
            assert _counts() - counted == {(f"portal:{company_id}:{email}", 1)}, case
    assert len(answers) == 1
    # The right company's address still signs the owner in, for one
    # comparison.
    work.clear()
    assert portal_login(ApiClient(), ours, owner.email).status_code == 200
    assert work == ["check"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "body",
    [
        {"company_id": str(uuid4()), "email": "owner@example.com"},
        {"company_id": str(uuid4()), "password": OWNER_PASSWORD},
        {"email": "owner@example.com", "password": OWNER_PASSWORD},
        {"company_id": "acme", "email": "owner@example.com", "password": WRONG},
        {},
    ],
)
def test_portal_login_missing_field_is_422(world: World, body: dict[str, str]) -> None:
    """A sign-in body without a company, an email or a password, or with a
    company that is no id, is rejected with 422, and nothing is counted."""
    before = _counts()
    response = ApiClient().post("/api/portal/login", body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert NO_STORE in response.headers["Cache-Control"]
    assert _counts() == before


@pytest.mark.django_db
def test_portal_login_requires_csrf(world: World) -> None:
    """The owners' sign-in cannot be driven cross-site: without a CSRF token
    it answers 403 `csrf_failed`, as the staff sign-in does, and opens no
    session."""
    owner = _owner_with_password(world)
    body = {
        "company_id": str(owner.company_id),
        "email": owner.email,
        "password": OWNER_PASSWORD,
    }
    sessions = Session.objects.count()
    bare = ApiClient()
    with_cookie = ApiClient()
    with_cookie.csrf_token()
    for client in (bare, with_cookie):
        response = client.post("/api/portal/login", body, csrf=False)
        assert response.status_code == 403
        assert response.json() == {"error": "csrf_failed"}
        assert NO_STORE in response.headers["Cache-Control"]
        assert "sessionid" not in client.client.cookies
    assert Session.objects.count() == sessions
    assert with_cookie.post("/api/portal/login", body).status_code == 200


# --- P1-11: lockout --------------------------------------------------------------


@pytest.mark.django_db
def test_portal_lockout_is_apart_from_staff(world: World) -> None:
    """protects=failures on one side never lock or unlock the other side's
    login of the same email;
    fails_when=a count is shared, a success resets the other side's count,
    or the staff page counts against a portal login, however the name is
    typed;
    no_claim=one email on both sides.
    """
    company_id = world.company.id

    def both_sides(label: str) -> str:
        """An email that is a staff user's and an owner's login at once."""
        email = new_email(label)
        _owner_with_password(world, email=email)
        create_staff(company_id, email, "manager", PASSWORD)
        set_company(company_id)
        return email

    def owner_signs_in(email: str) -> int:
        response = portal_login(ApiClient(), company_id, email, OWNER_PASSWORD)
        status: int = response.status_code
        return status

    # Five wrong passwords lock the email at this company's portal, and the
    # right password is then refused; the staff user of that email still
    # signs in.
    email = both_sides("locked-on-portal")
    assert _portal_fails(company_id, email, 4) == [401] * 4
    fifth = portal_login(ApiClient(), company_id, email, WRONG)
    assert (fifth.status_code, fifth.json()) == (403, LOCKED)
    assert NO_STORE in fifth.headers["Cache-Control"]
    for typed in (email, f"  {email.upper()} "):
        refused = portal_login(ApiClient(), company_id, typed, OWNER_PASSWORD)
        assert (refused.status_code, refused.json()) == (403, LOCKED)
    assert ApiClient().login(email).status_code == 200
    # The portal's lock is still on after the staff sign-in.
    assert owner_signs_in(email) == 403

    # Five failures on the staff side lock the staff user and not the owner.
    email = both_sides("locked-on-staff")
    assert _staff_fails(email, 5) == [401] * 4 + [403]
    assert ApiClient().login(email).status_code == 403
    assert owner_signs_in(email) == 200
    assert ApiClient().login(email).status_code == 403

    # A success on the portal resets that login's count and leaves the staff
    # count of that email as it was.
    email = both_sides("portal-success")
    assert _staff_fails(email, 2) == [401] * 2
    assert _portal_fails(company_id, email, 2) == [401] * 2
    assert owner_signs_in(email) == 200
    # The portal counts from nothing again: four more failures do not lock.
    assert _portal_fails(company_id, email, 4) == [401] * 4
    # The staff side still stands at two: its fifth failure is three away.
    assert _staff_fails(email, 3) == [401, 401, 403]

    # And the other way round.
    email = both_sides("staff-success")
    assert _portal_fails(company_id, email, 2) == [401] * 2
    assert _staff_fails(email, 2) == [401] * 2
    assert ApiClient().login(email).status_code == 200
    assert _staff_fails(email, 4) == [401] * 4
    assert _portal_fails(company_id, email, 3) == [401, 401, 403]

    # The staff page refuses a name that starts with `portal:`, once it has
    # trimmed and lowercased it, before it counts anything: nobody can lock
    # an owner out from there, however the name is typed.
    email = both_sides("named-on-staff-page")
    name = f"portal:{company_id}:{email}"
    before = _counts()
    for typed in (name, f" {name.upper()}", f"portal:{email}", "PORTAL:"):
        for password in (WRONG, OWNER_PASSWORD, PASSWORD):
            for _ in range(5):
                response = ApiClient().login(typed, password)
                assert response.status_code == 401
                assert response.json() == INVALID
    assert _counts() == before
    assert owner_signs_in(email) == 200
    assert ApiClient().login(email).status_code == 200

    # What the lockout counted: the portal under `portal:<company>:<email>`,
    # staff under the bare email, and never one under the other's name.
    names = {counted for counted, _ in _counts()}
    portal_names = {counted for counted in names if counted.startswith("portal:")}
    assert portal_names and names - portal_names
    assert all(counted.startswith(f"portal:{company_id}:") for counted in portal_names)


@pytest.mark.django_db
def test_failures_with_the_id_in_capitals_count_under_the_same_name(
    world: World,
) -> None:
    """Five failures sent with the company's id written in capitals count
    under the same name as the lowercase id: the next attempt, with the id
    in lowercase and the right password, answers 403 `locked`. So does any
    other way of writing the id. A company id that is no id answers 422 and
    counts nothing."""
    owner = _owner_with_password(world)
    company = str(owner.company_id)
    name = f"portal:{company}:{owner.email}"
    assert company == company.lower() and company.upper() != company

    def fails(company_text: str, email: str) -> Any:
        return ApiClient().post(
            "/api/portal/login",
            {"company_id": company_text, "email": email, "password": WRONG},
        )

    before = _counts()
    statuses = [fails(company.upper(), owner.email).status_code for _ in range(5)]
    assert statuses == [401, 401, 401, 401, 403]
    assert _counts() - before == {(name, 5)}
    locked = portal_login(ApiClient(), owner.company_id, owner.email)
    assert (locked.status_code, locked.json()) == (403, LOCKED)

    # Every spelling of one id is one name: five failures, each with the id
    # written another way, are five failures of one login.
    other = _owner_with_password(world)
    spellings = [
        company,
        company.upper(),
        company.replace("-", ""),
        f"{{{company}}}",
        f"urn:uuid:{company}",
    ]
    before = _counts()
    statuses = [fails(spelling, other.email).status_code for spelling in spellings]
    assert statuses == [401, 401, 401, 401, 403]
    assert _counts() - before == {(f"portal:{company}:{other.email}", 5)}
    locked = portal_login(ApiClient(), other.company_id, other.email)
    assert (locked.status_code, locked.json()) == (403, LOCKED)

    # Something that is no id is refused for its shape, and counts nothing.
    third = _owner_with_password(world)
    before = _counts()
    for not_an_id in ("acme", "", company[:-1], f"{company}0", f"portal:{company}"):
        response = fails(not_an_id, third.email)
        assert response.status_code == 422, not_an_id
    assert _counts() == before
    assert portal_login(ApiClient(), third.company_id, third.email).status_code == 200


@pytest.mark.django_db
def test_each_backend_answers_only_for_its_own_kind_of_name(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The staff backend returns nothing for a name that starts with
    `portal:`, before any lookup or hashing; the portal backend returns
    nothing for a name that does not, without hashing either, and for a
    name that is not `portal:<company id>:<email>` exactly, with one hash."""
    owner = _owner_with_password(world)
    name = portal_username(owner.company_id, owner.email)
    assert USERNAME_PREFIX == "portal:" and name.startswith(USERNAME_PREFIX)
    hashed: list[str] = []
    monkeypatch.setattr(
        StaffUser, "set_password", lambda self, raw: hashed.append("staff")
    )
    monkeypatch.setattr(
        PortalUser, "set_password", lambda self, raw: hashed.append("portal")
    )
    staff, portal = StaffBackend(), backends.PortalBackend()

    with CaptureQueriesContext(connection) as queries:
        for portal_name in (name, f"portal:{world.emails['admin']}", "portal:"):
            for password in (OWNER_PASSWORD, PASSWORD):
                assert (
                    staff.authenticate(None, username=portal_name, password=password)
                    is None
                )
        for bare in (owner.email, world.emails["admin"], f" {name}", name.upper()):
            for password in (OWNER_PASSWORD, PASSWORD):
                assert (
                    portal.authenticate(None, username=bare, password=password) is None
                )
    assert list(queries) == []
    assert hashed == []

    # A name with the prefix that names no company and email as the sign-in
    # writes them: nothing is found, and the password is hashed once.
    company = str(owner.company_id)
    malformed = (
        f"portal:{owner.email}",
        f"portal:{company}",
        f"portal:{company.upper()}:{owner.email}",
        f"portal:{company.replace('-', '')}:{owner.email}",
        f"portal:{{{company}}}:{owner.email}",
        f"portal:not-an-id:{owner.email}",
        f"portal::{owner.email}",
    )
    for bad in malformed:
        hashed.clear()
        assert (
            portal.authenticate(None, username=bad, password=OWNER_PASSWORD) is None
        ), bad
        assert hashed == ["portal"], bad
        assert backends.company_and_email(bad) is None, bad
    assert backends.company_and_email(name) == (owner.company_id, owner.email)
    # An email may hold a colon: the company ends at the first one.
    assert backends.company_and_email(f"portal:{company}:a:b@example.com") == (
        owner.company_id,
        "a:b@example.com",
    )

    # Each still answers for its own kind of name.
    hashed.clear()
    set_company(None)
    found = portal.authenticate(None, username=name, password=OWNER_PASSWORD)
    assert isinstance(found, PortalUser) and found.person_id == owner.person_id
    assert found.get_username() == name
    set_company(None)
    found_staff = staff.authenticate(
        None, username=world.emails["admin"], password=PASSWORD
    )
    assert isinstance(found_staff, StaffUser)
    assert found_staff.get_username() == world.emails["admin"]
    assert hashed == []
    # A login is found by its id, as a staff user is, through the fence.
    set_company(owner.company_id)
    by_id = portal.get_user(found.id)
    assert by_id is not None and by_id.id == found.id
    assert portal.get_user(uuid4()) is None
    set_company(None)
    assert portal.get_user(found.id) is None


# --- P1-12: the two kinds of session ------------------------------------------------


def _operations() -> list[tuple[str, str]]:
    """Every (method, path) of the committed schema, web/openapi.json."""
    schema = json.loads(OPENAPI_FILE.read_text())
    return sorted(
        (method, path)
        for path, methods in schema["paths"].items()
        for method in methods
        if method in ("get", "post", "put", "patch", "delete")
    )


def _call(client: ApiClient, method: str, path: str, ids: dict[str, UUID]) -> Any:
    """Make the request, with each `{name}` of the path replaced by a real
    id of the caller's own company where the test has one."""
    url = re.sub(
        r"\{(\w+)\}", lambda match: str(ids.get(match.group(1), uuid4())), path
    )
    assert "{" not in url
    if method == "get":
        return client.get(url)
    assert method == "post", method
    return client.post(url, {})


@pytest.mark.django_db
def test_sessions_do_not_cross(world: World) -> None:
    """protects=an owner's session opens no staff endpoint and a staff
    session no owner endpoint;
    fails_when=any operation of the schema answers other than 401 to the
    wrong kind of session;
    no_claim=the operations the schema lists on the day it runs.
    """
    owner = _owner_with_password(world)
    reset_invite = invite(world.admin, owner.person_id)
    ids = {
        "association_id": world.association_id,
        "invite_id": reset_invite,
        "unit_id": owner.unit_id,
        "bank_account_id": world.company.bank_account_id,
    }
    operations = _operations()
    staff_side = [
        (method, path)
        for method, path in operations
        if not path.startswith(("/api/portal/", "/api/vendor-portal/"))
        and (method, path) not in OPEN_TO_ALL
    ]
    # The list is the committed schema's: every command is in it, and so is
    # the taking of a link, whose path only looks like a portal path.
    commands = {f"/api/commands/{name}" for name in registered_commands()}
    # test_spend is registered under testing only and is no part of the
    # schema the web app is built against.
    commands.discard("/api/commands/test_spend")
    assert commands <= {path for method, path in staff_side if method == "post"}
    assert ("post", "/api/portal-invites/{invite_id}/link") in staff_side
    assert ("get", "/api/associations/{association_id}/owners") in staff_side
    assert ("get", "/api/me") in staff_side
    assert ("post", "/api/auth/logout") in staff_side
    assert len(staff_side) >= len(commands) + 12
    assert OPEN_TO_ALL <= set(operations)
    assert set(OWNER_ENDPOINTS) <= set(operations)
    assert set(QUESTION_ENDPOINTS) <= set(operations)

    # With an owner's session: every staff operation answers 401.
    owner_client = signed_in(owner.company_id, owner.email)
    for method, path in staff_side:
        response = _call(owner_client, method, path, ids)
        assert response.status_code == 401, (method, path)
        assert response.json() == UNAUTHORIZED, (method, path)
    # The session itself was not harmed, and nothing was done with it.
    assert owner_client.get("/api/portal/me").status_code == 200
    set_company(world.company.id)
    assert login_row(owner.person_id) is not None
    # The same requests are not refused for their shape: a staff session
    # gets an answer other than 401 from each.
    staff_client = world.client("admin")
    for method, path in staff_side:
        if path == "/api/auth/logout":
            continue
        response = _call(staff_client, method, path, ids)
        assert response.status_code != 401, (method, path)

    # With a staff session: the eight owner endpoints answer 401.
    for role in ("admin", "read_only"):
        staff_client = world.client(role)
        for method, path in (
            *OWNER_ENDPOINTS,
            *QUESTION_ENDPOINTS,
            *ARCHITECTURAL_ENDPOINTS,
        ):
            response = _call(staff_client, method, path, ids)
            assert response.status_code == 401, (role, method, path)
            assert response.json() == UNAUTHORIZED, (role, method, path)
            assert NO_STORE in response.headers["Cache-Control"], (method, path)
        assert staff_client.get("/api/me").status_code == 200
    # And an owner's session gets an answer other than 401 from each.
    for method, path in OWNER_ENDPOINTS:
        if path == "/api/portal/logout":
            continue
        assert _call(owner_client, method, path, ids).status_code == 200, path
    for method, path in (*QUESTION_ENDPOINTS, *ARCHITECTURAL_ENDPOINTS):
        assert _call(owner_client, method, path, ids).status_code != 401, path

    # No session at all: 401 from every operation that needs one.
    nobody = ApiClient()
    for method, path in [
        *staff_side,
        *OWNER_ENDPOINTS,
        *QUESTION_ENDPOINTS,
        *ARCHITECTURAL_ENDPOINTS,
    ]:
        assert _call(nobody, method, path, ids).status_code == 401, (method, path)


@pytest.mark.django_db
def test_every_portal_answer_is_marked_not_to_be_stored(world: World) -> None:
    """Every answer of every endpoint under `/api/portal/`, and of the
    taking of a link, carries a `Cache-Control` header that contains
    `no-store`: a success, and a refusal by the session check, by the CSRF
    check and by the validation of the request. The list of endpoints is the
    committed schema's."""
    owner = _owner_with_password(world)
    ids = {
        "invite_id": invite(world.admin, owner.person_id),
        "unit_id": owner.unit_id,
        "association_id": world.association_id,
        # No question of the owner's: its answer is a 404, marked as well.
        "question_id": uuid4(),
    }
    marked = [
        (method, path)
        for method, path in _operations()
        if path.startswith("/api/portal/")
    ]
    owners = {*OWNER_ENDPOINTS, *QUESTION_ENDPOINTS, *ARCHITECTURAL_ENDPOINTS}
    assert owners < set(marked)
    assert {path for _, path in marked} - {path for _, path in owners} == {
        "/api/portal/invite",
        "/api/portal/activate",
        "/api/portal/login",
    }
    marked.append(("post", "/api/portal-invites/{invite_id}/link"))

    clients = {
        "nobody": ApiClient(),
        "staff": world.client("admin"),
        "owner": signed_in(owner.company_id, owner.email),
    }
    answered: dict[str, set[int]] = {name: set() for name in clients}
    for name, client in clients.items():
        # Every GET first, while the session is still open; then every POST,
        # without the CSRF header and with it. The last of them signs out.
        for method, path in marked:
            url = re.sub(r"\{(\w+)\}", lambda match: str(ids[match.group(1)]), path)
            for csrf in (True,) if method == "get" else (False, True):
                response = (
                    client.get(url)
                    if method == "get"
                    else client.post(url, {}, csrf=csrf)
                )
                assert NO_STORE in response.headers.get("Cache-Control", ""), (
                    name,
                    method,
                    path,
                    csrf,
                    response.status_code,
                )
                answered[name].add(response.status_code)
    # Each kind of answer was among them.
    assert answered["nobody"] == {401, 403, 422}
    assert answered["staff"] == {200, 401, 403, 422}
    assert answered["owner"] == {200, 204, 401, 403, 404, 422}
    # A unit that is not the owner's, and a body that is not JSON at all.
    again = signed_in(owner.company_id, owner.email)
    missing = again.get(f"/api/portal/units/{uuid4()}/activity")
    assert missing.status_code == 404
    assert NO_STORE in missing.headers["Cache-Control"]
    garbled = again.client.post(
        "/api/portal/login",
        data="{not json",
        content_type="application/json",
        headers={"X-CSRFToken": again.csrf_token()},
    )
    assert garbled.status_code == 400
    assert NO_STORE in garbled.headers["Cache-Control"]
    # An endpoint outside the two is not marked: the mark is these
    # endpoints' own, and not something every answer carries.
    assert "Cache-Control" not in world.client("admin").get("/api/me").headers


@pytest.mark.django_db
def test_signing_in_on_one_side_ends_the_session_of_the_other(world: World) -> None:
    """A browser holds one session: signing in as an owner ends a staff
    session in that browser, and signing in as staff ends an owner's."""
    owner = _owner_with_password(world)

    # Staff first, then the owner, in one browser.
    browser = world.client("manager")
    staff_key = browser.client.cookies["sessionid"].value
    assert browser.get("/api/me").status_code == 200
    assert portal_login(browser, owner.company_id, owner.email).status_code == 200
    owner_key = browser.client.cookies["sessionid"].value
    assert owner_key != staff_key
    assert browser.get("/api/portal/me").status_code == 200
    assert browser.get("/api/me").status_code == 401
    assert browser.get("/api/associations").status_code == 401
    # The staff session is gone for good, not just from this browser.
    assert not Session.objects.filter(session_key=staff_key).exists()
    thief = ApiClient()
    thief.client.cookies["sessionid"] = staff_key
    assert thief.get("/api/me").status_code == 401

    # Then staff again, in the same browser.
    assert browser.login(world.emails["manager"]).status_code == 200
    assert browser.client.cookies["sessionid"].value not in (staff_key, owner_key)
    assert browser.get("/api/me").status_code == 200
    assert browser.get("/api/portal/me").status_code == 401
    assert browser.get("/api/portal/units").status_code == 401
    assert not Session.objects.filter(session_key=owner_key).exists()
    thief = ApiClient()
    thief.client.cookies["sessionid"] = owner_key
    assert thief.get("/api/portal/me").status_code == 401

    # Using a link in a browser that is signed in as staff does the same.
    second = new_owner(world)
    signed_as_staff = world.client("admin")
    staff_key = signed_as_staff.client.cookies["sessionid"].value
    set_company(world.company.id)
    token = token_of(invite(world.admin, second.person_id))
    assert activate(signed_as_staff, token).status_code == 200
    assert signed_as_staff.get("/api/portal/me").json()["email"] == second.email
    assert signed_as_staff.get("/api/me").status_code == 401
    assert not Session.objects.filter(session_key=staff_key).exists()

    # A failed sign-in on the other side ends nothing.
    staff_browser = world.client("accountant")
    failed = portal_login(staff_browser, owner.company_id, owner.email, WRONG)
    assert failed.status_code == 401
    assert staff_browser.get("/api/me").status_code == 200


@pytest.mark.django_db
def test_an_owners_session_is_tied_to_its_company_and_its_login(
    world: World, two_companies: TwoCompanies
) -> None:
    """An owner's session whose company is changed is rejected, and so is
    one whose login was turned off around the command."""
    owner = _owner_with_password(world)
    client = signed_in(owner.company_id, owner.email)
    session = client.client.session
    session["company_id"] = str(two_companies.b.id)
    session.save()
    assert client.get("/api/portal/me").status_code == 401
    assert client.get("/api/portal/units").status_code == 401

    other = signed_in(owner.company_id, owner.email)
    assert other.get("/api/portal/me").status_code == 200
    set_company(world.company.id)
    assert PortalUser.objects.filter(person_id=owner.person_id).update(is_active=False)
    assert other.get("/api/portal/me").status_code == 401
    assert other.get("/api/portal/units").status_code == 401


@pytest.mark.django_db
def test_the_session_class_holds_each_of_its_rules_on_its_own(
    world: World, two_companies: TwoCompanies
) -> None:
    """The session class refuses a login whose company is not the
    session's, a login that is off, a staff user and nobody, each by a rule
    of its own: handed the user directly, with no fence between, it accepts
    only an active login of the session's company."""
    owner = _owner_with_password(world)
    login = login_row(owner.person_id)
    assert login is not None and login.is_active
    staff = StaffUser.objects.get(pk=world.staff_ids["admin"])
    auth = PortalSessionAuth()

    def accepted(user: object, company_id: UUID | None) -> object:
        request: Any = HttpRequest()
        request.session = {} if company_id is None else {"company_id": str(company_id)}
        request.user = user
        return auth.authenticate(request, "a-session-key")

    ours, theirs = world.company.id, two_companies.b.id
    assert accepted(login, ours) is login
    # The session names another company than the login's.
    assert accepted(login, theirs) is None
    # No company in the session at all.
    assert accepted(login, None) is None
    # The other kind of user, and nobody.
    assert accepted(staff, ours) is None
    assert accepted(AnonymousUser(), ours) is None
    # A login that is off.
    login.is_active = False
    assert accepted(login, ours) is None
    set_company(None)


# --- P1-13: signing out ------------------------------------------------------------


@pytest.mark.django_db
def test_portal_logout_ends_the_session(world: World) -> None:
    """POST /api/portal/logout answers 204 and ends the session; the next
    GET /api/portal/me answers 401. Without the CSRF header it answers 403
    and the session stays."""
    owner = _owner_with_password(world)
    client = signed_in(owner.company_id, owner.email)
    key = client.client.cookies["sessionid"].value

    refused = client.post("/api/portal/logout", csrf=False)
    assert refused.status_code == 403
    assert refused.json() == {"detail": "CSRF check Failed"}
    assert client.get("/api/portal/me").status_code == 200

    response = client.post("/api/portal/logout")
    assert response.status_code == 204
    assert response.content == b""
    after = client.get("/api/portal/me")
    assert after.status_code == 401
    assert after.json() == UNAUTHORIZED
    assert not Session.objects.filter(session_key=key).exists()
    # Signed out, there is nothing to sign out of.
    assert client.post("/api/portal/logout").status_code == 401

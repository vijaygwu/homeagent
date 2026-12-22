"""A vendor's sign-in at the address of one company, the lockout counted
apart from staff, apart from owners and apart for each company, and the
three kinds of session, none of which opens another's endpoints (acceptance
criteria 5 to 8 of docs/specs/m3-5-a-vendors-own-view.md). The sibling of
`portal/tests/test_signin.py`, test for test.

No password, token or session key stands in an assertion here: an answer is
taken first and the assertion is on its status, and what is compared with a
password is a yes or a no, so that a failure shows none of them.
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
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from portal.backends import PortalBackend
from portal.models import PortalUser, portal_username
from portal.tests import support as owners
from tenancy.context import set_company
from tenancy.models import Vendor
from vendorportal import api as vendor_api
from vendorportal import backends
from vendorportal.api import MAX_EMAIL_LENGTH
from vendorportal.auth import VendorSessionAuth
from vendorportal.models import (
    USERNAME_PREFIX,
    VendorPortalInvite,
    VendorPortalUser,
    vendor_username,
)
from vendorportal.tests.support import (
    OTHER_PASSWORD,
    UNAUTHORIZED,
    VENDOR_PASSWORD,
    WRONG,
    VendorOf,
    activate,
    change_vendor,
    invite,
    login_row,
    new_email,
    new_vendor,
    set_access,
    signed_in,
    signed_up,
    token_of,
    vendor_login,
)

INVALID = {"error": "invalid_credentials"}
LOCKED = {"error": "locked"}
NO_STORE = "no-store"

# The schema the web app is built against, as committed.
OPENAPI_FILE = Path(__file__).resolve().parents[3] / "web" / "openapi.json"

UNDER = "/api/vendor-portal/"
ME = "/api/vendor-portal/me"
INVOICES = "/api/vendor-portal/invoices"
LOGIN = "/api/vendor-portal/login"
LOGOUT = "/api/vendor-portal/logout"
INVITE = "/api/vendor-portal/invite"
ACTIVATE = "/api/vendor-portal/activate"
FORM = "/api/vendor-portal/submission-form"
SENT = "/api/vendor-portal/submissions"
LINK = "/api/vendor-invites/{invite_id}/link"

# The six endpoints under /api/vendor-portal/ that need a vendor's session,
# the last three of them the sending of an invoice
# (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
VENDOR_ENDPOINTS = (
    ("post", LOGOUT),
    ("get", ME),
    ("get", INVOICES),
    ("get", FORM),
    ("get", SENT),
    ("post", SENT),
)
# The three under it that need no session at all.
VENDOR_OPEN = (("post", INVITE), ("post", ACTIVATE), ("post", LOGIN))
# The two for staff, which stand outside it.
STAFF_ENDPOINTS = (("post", LINK), ("get", "/api/vendors/{vendor_id}/portal"))
# The operations outside /api/vendor-portal/ that need no session at all:
# the staff's two and the owner's three.
OPEN_TO_ALL = {
    ("get", "/api/auth/csrf"),
    ("post", "/api/auth/login"),
    ("post", "/api/portal/invite"),
    ("post", "/api/portal/activate"),
    ("post", "/api/portal/login"),
}
# The three kinds of session, by the names the schema has for them.
STAFF_SESSION = "StaffSessionAuth"
OWNER_SESSION = "PortalSessionAuth"
VENDOR_SESSION = "VendorSessionAuth"

SIDES = ("staff", "owner", "vendor")


def _vendor_with_password(world: World, email: str | None = None) -> VendorOf:
    """A vendor whose link has been used: it can sign in. The company is
    left set to the world's."""
    vendor = new_vendor(world, email=email)
    signed_up(world, vendor)
    set_company(world.company.id)
    return vendor


def _owner_with_password(world: World, email: str | None = None) -> owners.Owner:
    """An owner whose link has been used, made with the owner's own
    helpers. The company is left set to the world's."""
    owner = owners.new_owner(world, email=email)
    owners.signed_up(world, owner)
    set_company(world.company.id)
    return owner


def _fixtures_vendor(world: World) -> VendorOf:
    """The one vendor the fixture gave the world's company, which has one
    bill of 12,500 cents, paid by a check, given an address here and a
    password. The company is left set to the world's."""
    company = world.company
    email = new_email("billed")
    change_vendor(world.admin, company.vendor_id, email=email)
    name = Vendor.objects.values_list("name", flat=True).get(pk=company.vendor_id)
    vendor = VendorOf(company.vendor_id, email, name, company.id)
    signed_up(world, vendor)
    set_company(company.id)
    return vendor


def _expected_me(world: World, vendor: VendorOf) -> dict[str, Any]:
    set_company(world.company.id)
    return {
        "vendor": {"name": Vendor.objects.get(pk=vendor.vendor_id).name},
        "email": vendor.email,
        "company": {"id": str(world.company.id), "name": world.company.name},
    }


def _status(response: Any) -> int:
    status: int = response.status_code
    return status


def _staff_fails(email: str, times: int) -> list[int]:
    return [_status(ApiClient().login(email, WRONG)) for _ in range(times)]


def _owner_fails(company_id: UUID, email: str, times: int) -> list[int]:
    return [
        _status(owners.portal_login(ApiClient(), company_id, email, WRONG))
        for _ in range(times)
    ]


def _vendor_fails(company_id: UUID, email: str, times: int) -> list[int]:
    return [
        _status(vendor_login(ApiClient(), company_id, email, WRONG))
        for _ in range(times)
    ]


def _staff_signs_in(email: str) -> int:
    """The status of a staff sign-in with the right password."""
    return _status(ApiClient().login(email))


def _owner_signs_in(company_id: UUID, email: str) -> int:
    """The status of an owner's sign-in with the right password."""
    return _status(owners.portal_login(ApiClient(), company_id, email))


def _vendor_signs_in(company_id: UUID, email: str) -> int:
    """The status of a vendor's sign-in with the right password."""
    return _status(vendor_login(ApiClient(), company_id, email))


def _counts() -> set[tuple[str, int]]:
    """What the lockout has counted so far: (name, failures)."""
    return {
        (str(name), int(failures))
        for name, failures in AccessAttempt.objects.values_list(
            "username", "failures_since_start"
        )
    }


def _session_is_stored(key: str) -> bool:
    return Session.objects.filter(session_key=key).exists()


def _has_session(client: ApiClient) -> bool:
    return "sessionid" in client.client.cookies


def _session_key(client: ApiClient) -> str:
    return client.client.cookies["sessionid"].value


# --- Criterion 5: signing in ---------------------------------------------------


@pytest.mark.django_db
def test_vendor_login_opens_a_session(world: World) -> None:
    """The right company, email and password answer 200 as GET
    /api/vendor-portal/me does and open an HttpOnly, SameSite=Lax session of
    twelve hours. The answer names the vendor and holds no id of it."""
    vendor = _vendor_with_password(world)
    expected = _expected_me(world, vendor)
    assert expected["vendor"] == {"name": vendor.name}

    client = ApiClient()
    response = vendor_login(client, vendor.company_id, vendor.email)
    assert response.status_code == 200
    assert response.json() == expected
    assert NO_STORE in response.headers["Cache-Control"]
    cookie = response.cookies["sessionid"]
    has_a_key = bool(cookie.value)
    assert has_a_key
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Lax"
    assert cookie["max-age"] == 43200

    me = client.get(ME)
    assert me.status_code == 200
    assert me.json() == expected
    assert NO_STORE in me.headers["Cache-Control"]
    set_company(world.company.id)
    login = login_row(vendor.vendor_id)
    assert login is not None and login.last_login is not None
    # The name the lockout counts this login under: a success resets the
    # count kept under this name, and no other.
    assert login.get_username() == f"vendor:{world.company.id}:{vendor.email}"
    assert login.get_username() == vendor_username(world.company.id, vendor.email)
    assert VendorPortalUser.USERNAME_FIELD == "email"
    # Nothing in the vendor's portal calls full_clean() on a login: Django's
    # own clean() would write that name into the email. The model's clean()
    # leaves the email as it is, should anything ever call it.
    sources = [
        path
        for path in Path(__file__).resolve().parents[1].rglob("*.py")
        if "tests" not in path.parts
    ]
    assert len(sources) >= 10
    assert [path.name for path in sources if "full_clean" in path.read_text()] == []
    login.clean()
    assert login.email == vendor.email


@pytest.mark.django_db
def test_vendor_login_normalizes_the_email(world: World) -> None:
    """Capitals and surrounding white space in the email still sign the
    vendor in: its address, written in capitals with a space before and
    after it, signs in as that vendor, and so does one with capitals in the
    middle and a tab and a line's end around it."""
    made = f"vendor-{uuid4().hex[:8]}@example.com"
    vendor = _vendor_with_password(world, email=made)
    expected = _expected_me(world, vendor)
    typed = f" {made.upper()} "
    assert typed.strip().lower() == made and typed.strip() != made
    client = ApiClient()
    response = vendor_login(client, vendor.company_id, typed)
    assert response.status_code == 200
    assert response.json() == expected
    assert client.get(ME).json() == expected
    # Typed as it is stored, the same login.
    plain = vendor_login(ApiClient(), vendor.company_id, made)
    assert plain.status_code == 200
    assert plain.json() == response.json()

    # The same with capitals in the middle too.
    mixed = f"\t {made[0].upper()}{made[1:].replace('example', 'Example')} \n"
    assert mixed.strip().lower() == made and mixed.strip() != made
    response = vendor_login(ApiClient(), vendor.company_id, mixed)
    assert response.status_code == 200
    assert response.json()["email"] == vendor.email


@pytest.mark.django_db
def test_bad_vendor_credentials_are_one_401(
    world: World, two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A wrong password, an unknown email, a login with no usable password,
    a login that is off, with its password thrown away or still in place,
    the id of a company that does not exist, the id of another company, a
    staff member's and an owner's email and password, an email of 201
    characters and an email that holds a NUL character answer 401 with one
    body and open no session; each still hashes once, seen by counting the
    calls to the password hasher, so that every refusal takes as long as a
    wrong password, but for the two kinds of email no login can have, which
    are answered at once and count nothing."""
    ours, theirs = world.company.id, two_companies.b.id
    vendor = _vendor_with_password(world)
    # On, with no usable password: opened again after a disabling.
    reopened = _vendor_with_password(world)
    set_access(world.admin, reopened.vendor_id, False)
    set_access(world.admin, reopened.vendor_id, True)
    # Off, by the command, which throws the password away.
    shut = _vendor_with_password(world)
    set_access(world.admin, shut.vendor_id, False)
    # Off, with its password still in place: turned off around the command,
    # so that only the backend's own look at `is_active` refuses it.
    off = _vendor_with_password(world)
    assert VendorPortalUser.objects.filter(vendor_id=off.vendor_id).update(
        is_active=False
    )
    # Invited and never signed up: there is no login at all.
    invited = new_vendor(world)
    invite(world.admin, invited.vendor_id)
    # Invited and shut before any link was used: a login that is off, with
    # no email and no password.
    shut_early = new_vendor(world)
    invite(world.admin, shut_early.vendor_id)
    set_access(world.admin, shut_early.vendor_id, False)
    set_company(ours)
    early = login_row(shut_early.vendor_id)
    assert early is not None and early.email is None and not early.is_active

    # The password the backend hashes itself when it finds no login: for
    # each time it did, whether what it hashed is what was typed. The
    # password is compared here and kept nowhere.
    typed = [""]
    hashed: list[bool] = []
    real = VendorPortalUser.set_password

    def recording(self: VendorPortalUser, raw_password: str | None) -> None:
        hashed.append(raw_password == typed[0])
        real(self, raw_password)

    monkeypatch.setattr(VendorPortalUser, "set_password", recording)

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
        "wrong password": (ours, vendor.email, WRONG, False),
        "unknown email": (ours, new_email("nobody"), VENDOR_PASSWORD, True),
        "no usable password": (ours, reopened.email, VENDOR_PASSWORD, False),
        "login is off": (ours, shut.email, VENDOR_PASSWORD, True),
        "login is off, with its password": (ours, off.email, VENDOR_PASSWORD, True),
        "invited only": (ours, invited.email, VENDOR_PASSWORD, True),
        "shut before a password": (ours, shut_early.email, VENDOR_PASSWORD, True),
        # A staff member's email and password, typed on the vendors' page.
        "staff email": (ours, world.emails["manager"], PASSWORD, True),
        # An owner's email and password, typed there: the fixture's owner
        # has a login to the owner's portal with that password.
        "owner email": (ours, world.company.owner_email, PASSWORD, True),
        "no such company": (uuid4(), vendor.email, VENDOR_PASSWORD, True),
        # The right email and password, at another company's address.
        "another company": (theirs, vendor.email, VENDOR_PASSWORD, True),
        "an email of 200 characters": (ours, longest, VENDOR_PASSWORD, True),
        "an email of 201 characters": (ours, f"b{longest}", VENDOR_PASSWORD, False),
        # The vendor's own email with a NUL character in it, which the
        # database could neither look for nor count under.
        "an email with a NUL": (
            ours,
            vendor.email.replace("@", "\x00@"),
            VENDOR_PASSWORD,
            False,
        ),
        "an email that is a NUL": (ours, "\x00", VENDOR_PASSWORD, False),
    }
    # The two kinds of email that are refused at once, before anything is
    # looked for, hashed or counted.
    at_once = {case for case in cases if "201" in case or "NUL" in case}
    assert len(at_once) == 3
    answers = set()
    for case, (company_id, email, password, hashes) in cases.items():
        typed[0] = password
        hashed.clear()
        work.clear()
        counted = _counts()
        client = ApiClient()
        response = vendor_login(client, company_id, email, password)
        assert response.status_code == 401, case
        assert response.json() == INVALID, case
        assert NO_STORE in response.headers["Cache-Control"], case
        assert not _has_session(client), case
        assert client.get(ME).status_code == 401, case
        answers.add(response.content)
        # No login was found for these: the backend hashes the password that
        # was typed anyway, once, so that the answer takes as long.
        assert hashed == ([True] if hashes else []), case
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
            assert _counts() - counted == {(f"vendor:{company_id}:{email}", 1)}, case
    assert len(answers) == 1
    # The right company's address still signs the vendor in, for one
    # comparison.
    work.clear()
    assert _vendor_signs_in(ours, vendor.email) == 200
    assert work == ["check"]


@pytest.mark.django_db
def test_a_login_that_is_off_does_not_sign_in_with_its_password(world: World) -> None:
    """A login that was turned off around the command, so that its password
    is still in place, is refused by the backend's own look at whether the
    login is on: the right password answers 401 as any wrong sign-in does,
    opens no session and counts one failure. (Turned off by the command,
    the password is thrown away as well, and the refusal is then the
    password's too.)"""
    vendor = _vendor_with_password(world)
    name = f"vendor:{vendor.company_id}:{vendor.email}"
    assert _vendor_signs_in(vendor.company_id, vendor.email) == 200
    set_company(world.company.id)
    logins = VendorPortalUser.objects.filter(vendor_id=vendor.vendor_id)
    assert logins.update(is_active=False) == 1
    login = login_row(vendor.vendor_id)
    assert login is not None and not login.is_active
    assert login.has_usable_password()

    before = _counts()
    client = ApiClient()
    response = vendor_login(client, vendor.company_id, vendor.email)
    assert (response.status_code, response.json()) == (401, INVALID)
    assert NO_STORE in response.headers["Cache-Control"]
    assert not _has_session(client)
    assert client.get(ME).status_code == 401
    assert _counts() - before == {(name, 1)}
    # The backend, asked itself, finds nobody.
    set_company(None)
    found = backends.VendorBackend().authenticate(
        None, username=name, password=VENDOR_PASSWORD
    )
    assert found is None

    # Turned on again the same way, the password signs the vendor in: the
    # switch alone refused it.
    set_company(world.company.id)
    assert logins.update(is_active=True) == 1
    assert _vendor_signs_in(vendor.company_id, vendor.email) == 200


@pytest.mark.django_db
@pytest.mark.parametrize(
    "left_out",
    ["password", "email", "company_id", "a company that is no id", "everything"],
)
def test_vendor_login_missing_field_is_422(world: World, left_out: str) -> None:
    """A sign-in body without a company, an email or a password, or with a
    company that is no id, is rejected with 422, and nothing is counted."""
    whole = {
        "company_id": str(uuid4()),
        "email": "vendor@example.com",
        "password": VENDOR_PASSWORD,
    }
    if left_out == "everything":
        body = {}
    elif left_out == "a company that is no id":
        body = {**whole, "company_id": "acme"}
    else:
        body = {name: value for name, value in whole.items() if name != left_out}
        assert len(body) == 2
    before = _counts()
    response = ApiClient().post(LOGIN, body)
    assert response.status_code == 422
    is_a_list = isinstance(response.json()["detail"], list)
    assert is_a_list
    assert NO_STORE in response.headers["Cache-Control"]
    assert _counts() == before


@pytest.mark.django_db
def test_the_three_open_endpoints_require_csrf(world: World) -> None:
    """None of the three endpoints that need no session can be driven
    cross-site: without a CSRF token the reading of a link, the setting of
    a password and the sign-in each answer 403 `csrf_failed`, as the staff
    sign-in does, open no session, set no password, write no audit entry
    and count nothing. (The sign-out's refusal is with the sign-out's own
    test, below.)"""
    vendor = _vendor_with_password(world)
    invited = new_vendor(world)
    token = token_of(invite(world.admin, invited.vendor_id))
    bodies = {
        INVITE: {"token": token},
        ACTIVATE: {"token": token, "password": VENDOR_PASSWORD},
        LOGIN: {
            "company_id": str(vendor.company_id),
            "email": vendor.email,
            "password": VENDOR_PASSWORD,
        },
    }
    assert list(bodies) == [path for _, path in VENDOR_OPEN]
    sessions = Session.objects.count()
    set_company(world.company.id)
    entries = AuditEntry.objects.count()
    counted = _counts()
    for path, body in bodies.items():
        bare = ApiClient()
        with_cookie = ApiClient()
        with_cookie.csrf_token()
        for client in (bare, with_cookie):
            response = client.post(path, body, csrf=False)
            assert response.status_code == 403, path
            assert response.json() == {"error": "csrf_failed"}, path
            assert NO_STORE in response.headers["Cache-Control"], path
            assert not _has_session(client), path
    assert Session.objects.count() == sessions
    set_company(world.company.id)
    assert login_row(invited.vendor_id) is None
    assert AuditEntry.objects.count() == entries
    assert _counts() == counted
    # With the token each is answered: the link is read, then used, and the
    # vendor signs in.
    for path, body in bodies.items():
        response = ApiClient().post(path, body)
        assert response.status_code == 200, path
        assert NO_STORE in response.headers["Cache-Control"], path
    set_company(world.company.id)
    assert login_row(invited.vendor_id) is not None


# --- Criterion 5: lockout --------------------------------------------------------


@pytest.mark.django_db
def test_vendor_lockout_is_apart_from_staff_and_from_owners(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=failures on one of the three sides never lock or unlock
    another side's login of the same email, and a vendor's lock is that
    company's alone;
    fails_when=a count is shared, a success resets another side's count,
    or the staff page counts against a vendor's login or reads its lock,
    however the name is typed;
    no_claim=one email on all three sides of one company.
    """
    company_id = world.company.id
    names_at_start = {counted_under for counted_under, _ in _counts()}

    def all_sides(label: str) -> str:
        """An email that is a staff user's, an owner's login and a vendor's
        login at once, each with a password of its own."""
        email = new_email(label)
        _vendor_with_password(world, email=email)
        _owner_with_password(world, email=email)
        create_staff(company_id, email, "manager", PASSWORD)
        set_company(company_id)
        return email

    def name_of(side: str, email: str) -> str:
        """The name the lockout counts a side's sign-in under."""
        return {
            "staff": email,
            "owner": f"portal:{company_id}:{email}",
            "vendor": f"vendor:{company_id}:{email}",
        }[side]

    def counted(email: str) -> set[tuple[str, int]]:
        """What the lockout holds for that email on the three sides of this
        company: (name, failures), without a name that stands at nothing."""
        names = {name_of(side, email) for side in SIDES}
        return {
            (name, failures)
            for name, failures in _counts()
            if name in names and failures
        }

    def fails(side: str, email: str, times: int) -> list[int]:
        if side == "staff":
            return _staff_fails(email, times)
        if side == "owner":
            return _owner_fails(company_id, email, times)
        return _vendor_fails(company_id, email, times)

    def signs_in(side: str, email: str) -> int:
        if side == "staff":
            return _staff_signs_in(email)
        if side == "owner":
            return _owner_signs_in(company_id, email)
        return _vendor_signs_in(company_id, email)

    # Five wrong passwords lock the vendor's name at this company, and the
    # right password is then refused, however the email is typed; the staff
    # user and the owner of that email still sign in, and nothing was
    # counted against either.
    email = all_sides("locked-as-vendor")
    assert _vendor_fails(company_id, email, 4) == [401] * 4
    fifth = vendor_login(ApiClient(), company_id, email, WRONG)
    assert (fifth.status_code, fifth.json()) == (403, LOCKED)
    assert NO_STORE in fifth.headers["Cache-Control"]
    assert counted(email) == {(f"vendor:{company_id}:{email}", 5)}
    for typed in (email, f"  {email.upper()} "):
        refused = vendor_login(ApiClient(), company_id, typed)
        assert (refused.status_code, refused.json()) == (403, LOCKED), typed
        assert NO_STORE in refused.headers["Cache-Control"]
    assert _staff_signs_in(email) == 200
    assert _owner_signs_in(company_id, email) == 200
    # That company's alone: the same email at another company's address is
    # a wrong sign-in there, and not a locked one.
    elsewhere = vendor_login(ApiClient(), two_companies.b.id, email)
    assert (elsewhere.status_code, elsewhere.json()) == (401, INVALID)
    # The vendor's lock is still on after the other two signed in.
    assert _vendor_signs_in(company_id, email) == 403
    assert {name for name, _ in counted(email)} == {name_of("vendor", email)}

    # Five failures on the staff side lock the staff user, and neither the
    # vendor nor the owner.
    email = all_sides("locked-as-staff")
    assert _staff_fails(email, 5) == [401] * 4 + [403]
    assert _staff_signs_in(email) == 403
    assert _vendor_signs_in(company_id, email) == 200
    assert _owner_signs_in(company_id, email) == 200
    assert _staff_signs_in(email) == 403
    assert {name for name, _ in counted(email)} == {email}

    # Five failures on the owner's side lock the owner, and neither the
    # vendor nor the staff user.
    email = all_sides("locked-as-owner")
    assert _owner_fails(company_id, email, 5) == [401] * 4 + [403]
    assert _owner_signs_in(company_id, email) == 403
    assert _vendor_signs_in(company_id, email) == 200
    assert _staff_signs_in(email) == 200
    assert _owner_signs_in(company_id, email) == 403
    assert {name for name, _ in counted(email)} == {name_of("owner", email)}

    # A success on one side resets that side's count and leaves the counts
    # of the other two as they were: for each of the three sides in turn.
    for winner in SIDES:
        email = all_sides(f"{winner}-success")
        others = [side for side in SIDES if side != winner]
        for side in SIDES:
            assert fails(side, email, 2) == [401] * 2, (winner, side)
        assert counted(email) == {(name_of(side, email), 2) for side in SIDES}
        assert signs_in(winner, email) == 200, winner
        assert counted(email) == {(name_of(side, email), 2) for side in others}
        # That side counts from nothing again: four more failures do not
        # lock.
        assert fails(winner, email, 4) == [401] * 4, winner
        # The other two still stand at two: the fifth failure of each is
        # three away.
        for side in others:
            assert fails(side, email, 3) == [401, 401, 403], (winner, side)

    # The staff page refuses a name that starts with `vendor:`, once it has
    # trimmed and lowercased it, before it counts anything: five sign-ins
    # there under the vendor's counted name, however it is typed and
    # whatever the password, are each a wrong sign-in, and nobody can lock
    # a vendor out from there.
    email = all_sides("named-on-staff-page")
    name = f"vendor:{company_id}:{email}"
    assert name == vendor_username(company_id, email)
    counted_name = (name, name.upper(), f"  {name} ", f" {name.upper()}\t")
    typings = (*counted_name, f"vendor:{email}", "VENDOR:")
    before = _counts()
    for typed in typings:
        for password in (WRONG, VENDOR_PASSWORD, PASSWORD):
            for _ in range(5):
                response = ApiClient().login(typed, password)
                assert response.status_code == 401, typed
                assert response.json() == INVALID, typed
    assert _counts() == before
    for side in SIDES:
        assert signs_in(side, email) == 200, side

    # Nor does the staff page read the vendor's lock: with the vendor
    # locked, the same sign-ins there are still wrong ones, never `locked`,
    # and add nothing to the count.
    assert _vendor_fails(company_id, email, 5) == [401] * 4 + [403]
    locked_at = counted(email)
    assert locked_at == {(name, 5)}
    for typed in counted_name:
        for password in (WRONG, VENDOR_PASSWORD):
            response = ApiClient().login(typed, password)
            assert (response.status_code, response.json()) == (401, INVALID), typed
    assert counted(email) == locked_at
    assert _vendor_signs_in(company_id, email) == 403
    assert _staff_signs_in(email) == 200
    assert _owner_signs_in(company_id, email) == 200

    # What the lockout counted in this test: a vendor under
    # `vendor:<company>:<email>`, an owner under `portal:<company>:<email>`,
    # staff under the bare email, and never one under another's name.
    names = {counted_under for counted_under, _ in _counts()} - names_at_start
    an_email = r"[^:@\s]+@example\.com"
    a_company = f"({company_id}|{two_companies.b.id})"
    vendor_names = {found for found in names if found.startswith("vendor:")}
    owner_names = {found for found in names if found.startswith("portal:")}
    staff_names = names - vendor_names - owner_names
    assert vendor_names and owner_names and staff_names
    for found in vendor_names:
        assert re.fullmatch(f"vendor:{a_company}:{an_email}", found), found
    for found in owner_names:
        assert re.fullmatch(f"portal:{a_company}:{an_email}", found), found
    for found in staff_names:
        assert re.fullmatch(an_email, found), found


@pytest.mark.django_db
def test_failures_with_the_id_in_capitals_count_under_the_same_name(
    world: World,
) -> None:
    """Five failures sent with the company's id written in capitals count
    under the same name as the lowercase id: the next attempt, with the id
    in lowercase and the right password, answers 403 `locked`. So does any
    other way of writing the id, and any way of typing the email. A company
    id that is no id answers 422 and counts nothing."""
    vendor = _vendor_with_password(world)
    company = str(vendor.company_id)
    name = f"vendor:{company}:{vendor.email}"
    assert company == company.lower() and company.upper() != company

    def fails(company_text: str, email: str) -> Any:
        return ApiClient().post(
            LOGIN,
            {"company_id": company_text, "email": email, "password": WRONG},
        )

    before = _counts()
    statuses = [fails(company.upper(), vendor.email).status_code for _ in range(5)]
    assert statuses == [401, 401, 401, 401, 403]
    assert _counts() - before == {(name, 5)}
    locked = vendor_login(ApiClient(), vendor.company_id, vendor.email)
    assert (locked.status_code, locked.json()) == (403, LOCKED)

    # Every spelling of one id is one name: five failures, each with the id
    # written another way, are five failures of one login.
    other = _vendor_with_password(world)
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
    assert _counts() - before == {(f"vendor:{company}:{other.email}", 5)}
    locked = vendor_login(ApiClient(), other.company_id, other.email)
    assert (locked.status_code, locked.json()) == (403, LOCKED)

    # Every typing of one email is one name too: five failures, each with
    # the email typed another way, are five failures of one login, and no
    # typing has a count of its own.
    fourth = _vendor_with_password(world)
    email = fourth.email
    typings = [
        email,
        email.upper(),
        f"  {email}",
        f"{email}\t",
        f" {email.capitalize()} \n",
    ]
    assert len(set(typings)) == 5
    assert {typing.strip().lower() for typing in typings} == {email}
    before = _counts()
    statuses = [fails(company, typing).status_code for typing in typings]
    assert statuses == [401, 401, 401, 401, 403]
    assert _counts() - before == {(f"vendor:{company}:{email}", 5)}
    locked = vendor_login(ApiClient(), fourth.company_id, email)
    assert (locked.status_code, locked.json()) == (403, LOCKED)

    # Something that is no id is refused for its shape, and counts nothing.
    third = _vendor_with_password(world)
    before = _counts()
    for not_an_id in ("acme", "", company[:-1], f"{company}0", f"vendor:{company}"):
        response = fails(not_an_id, third.email)
        assert response.status_code == 422, not_an_id
    assert _counts() == before
    assert _vendor_signs_in(third.company_id, third.email) == 200


@pytest.mark.django_db
def test_each_backend_answers_only_for_its_own_kind_of_name(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The staff backend and the owner's return nothing for a name that
    starts with `vendor:`, before any lookup or hashing; the vendor's
    returns nothing for a name that starts with `portal:` or with neither,
    without hashing either, and for a name that is not
    `vendor:<company id>:<email>` exactly, with one hash."""
    vendor = _vendor_with_password(world)
    name = vendor_username(vendor.company_id, vendor.email)
    assert USERNAME_PREFIX == "vendor:"
    assert name == f"vendor:{vendor.company_id}:{vendor.email}"
    # The fixture's owner, who has a login to the owner's portal.
    owner_email = world.company.owner_email
    owner_name = portal_username(world.company.id, owner_email)
    assert owner_name == f"portal:{world.company.id}:{owner_email}"
    hashed: list[str] = []
    monkeypatch.setattr(
        StaffUser, "set_password", lambda self, raw: hashed.append("staff")
    )
    monkeypatch.setattr(
        PortalUser, "set_password", lambda self, raw: hashed.append("owner")
    )
    monkeypatch.setattr(
        VendorPortalUser, "set_password", lambda self, raw: hashed.append("vendor")
    )
    staff, owner, vendors = StaffBackend(), PortalBackend(), backends.VendorBackend()

    vendor_names = (
        name,
        f"vendor:{world.emails['admin']}",
        f"vendor:{world.company.id}:{owner_email}",
        "vendor:",
    )
    not_a_vendors = (
        owner_name,
        f"portal:{vendor.company_id}:{vendor.email}",
        "portal:",
        vendor.email,
        world.emails["admin"],
        f" {name}",
        name.upper(),
        name.removeprefix("vendor:"),
        "",
    )
    found: object
    with CaptureQueriesContext(connection) as queries:
        for vendor_name in vendor_names:
            for password in (VENDOR_PASSWORD, PASSWORD):
                found = staff.authenticate(
                    None, username=vendor_name, password=password
                )
                assert found is None, vendor_name
                found = owner.authenticate(
                    None, username=vendor_name, password=password
                )
                assert found is None, vendor_name
        for other_name in not_a_vendors:
            for password in (VENDOR_PASSWORD, PASSWORD):
                found = vendors.authenticate(
                    None, username=other_name, password=password
                )
                assert found is None, other_name
        # No name, or no password, is nothing to answer for either.
        found = vendors.authenticate(None, username=None, password=VENDOR_PASSWORD)
        assert found is None
        found = vendors.authenticate(None, username=name, password=None)
        assert found is None
    assert list(queries) == []
    assert hashed == []

    # A name with the prefix that names no company and email as the sign-in
    # writes them: nothing is found, and the password is hashed once. The
    # name is strict: a second spelling of the company's id, no colon and
    # an id that is none each name nothing.
    company = str(vendor.company_id)
    malformed = (
        f"vendor:{vendor.email}",
        f"vendor:{company}",
        f"vendor:{company.upper()}:{vendor.email}",
        f"vendor:{company.replace('-', '')}:{vendor.email}",
        f"vendor:{{{company}}}:{vendor.email}",
        f"vendor:urn:uuid:{company}:{vendor.email}",
        f"vendor:not-an-id:{vendor.email}",
        f"vendor::{vendor.email}",
    )
    for bad in malformed:
        hashed.clear()
        found = vendors.authenticate(None, username=bad, password=VENDOR_PASSWORD)
        assert found is None, bad
        assert hashed == ["vendor"], bad
        assert backends.company_and_email(bad) is None, bad
    assert backends.company_and_email(name) == (vendor.company_id, vendor.email)
    # An email may hold a colon: the company ends at the first one.
    assert backends.company_and_email(f"vendor:{company}:a:b@example.com") == (
        vendor.company_id,
        "a:b@example.com",
    )
    # A name of another kind is no vendor's name.
    for other_name in not_a_vendors:
        assert backends.company_and_email(other_name) is None, other_name

    # Each still answers for its own kind of name.
    hashed.clear()
    set_company(None)
    found = vendors.authenticate(None, username=name, password=VENDOR_PASSWORD)
    assert isinstance(found, VendorPortalUser) and found.vendor_id == vendor.vendor_id
    assert found.get_username() == name
    set_company(None)
    found_owner = owner.authenticate(None, username=owner_name, password=PASSWORD)
    assert isinstance(found_owner, PortalUser)
    assert found_owner.get_username() == owner_name
    set_company(None)
    found_staff = staff.authenticate(
        None, username=world.emails["admin"], password=PASSWORD
    )
    assert isinstance(found_staff, StaffUser)
    assert found_staff.get_username() == world.emails["admin"]
    assert hashed == []
    # A login is found by its id, as a staff user is, through the fence,
    # and the vendor's backend finds no other kind of user by an id.
    set_company(vendor.company_id)
    by_id = vendors.get_user(found.id)
    assert by_id is not None and by_id.id == found.id
    assert vendors.get_user(uuid4()) is None
    assert vendors.get_user(found_owner.id) is None
    assert vendors.get_user(found_staff.id) is None
    set_company(None)
    assert vendors.get_user(found.id) is None


# --- Criterion 6: the three kinds of session ----------------------------------------


def _operations() -> list[tuple[str, str]]:
    """Every (method, path) of the committed schema, web/openapi.json."""
    schema = json.loads(OPENAPI_FILE.read_text())
    return sorted(
        (method, path)
        for path, methods in schema["paths"].items()
        for method in methods
        if method in ("get", "post", "put", "patch", "delete")
    )


def _sessions_needed() -> dict[tuple[str, str], str]:
    """For each operation of the committed schema that needs a session, the
    kind of session it needs: the name of its one security scheme. An
    operation with no `security` is open to all and is not among them."""
    schema = json.loads(OPENAPI_FILE.read_text())
    # Every scheme of the schema is the one session cookie.
    schemes = schema["components"]["securitySchemes"]
    assert set(schemes) == {STAFF_SESSION, OWNER_SESSION, VENDOR_SESSION}
    for scheme in schemes.values():
        assert scheme == {"in": "cookie", "name": "sessionid", "type": "apiKey"}
    needed = {}
    for method, path in _operations():
        security = schema["paths"][path][method].get("security")
        if not security:
            continue
        assert len(security) == 1 and len(security[0]) == 1, (method, path)
        (kind,) = security[0]
        needed[(method, path)] = str(kind)
    return needed


def _call(client: ApiClient, method: str, path: str, ids: dict[str, UUID]) -> Any:
    """Make the request, with each `{name}` of the path replaced by a real
    id of the caller's own company where the test has one. An operation
    that is neither a GET nor a POST cannot be called, and fails the test."""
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
    """protects=a vendor's session opens no staff endpoint and no owner's,
    and neither a staff session nor an owner's opens a vendor's;
    fails_when=any operation of the schema answers other than 401 to a
    session of another kind;
    no_claim=the operations the schema lists on the day it runs.
    """
    vendor = _vendor_with_password(world)
    owner = _owner_with_password(world)
    reset_invite = invite(world.admin, vendor.vendor_id)
    ids = {
        "association_id": world.association_id,
        "invite_id": reset_invite,
        "unit_id": owner.unit_id,
        "vendor_id": vendor.vendor_id,
        "bank_account_id": world.company.bank_account_id,
    }
    operations = _operations()
    needed = _sessions_needed()
    # What needs a vendor's session, and what needs a staff session or an
    # owner's: every operation whose security is the session cookie and
    # whose path is not under /api/vendor-portal/.
    vendor_side = [found for found in operations if needed.get(found) == VENDOR_SESSION]
    other_sides = [
        found
        for found in operations
        if found in needed and not found[1].startswith(UNDER)
    ]
    staff_side = [found for found in other_sides if needed[found] == STAFF_SESSION]
    owner_side = [found for found in other_sides if needed[found] == OWNER_SESSION]
    # The lists are the committed schema's, and its `security` says what
    # the paths say: under /api/vendor-portal/ six need a vendor's session
    # and three none, and nothing outside it needs a vendor's.
    assert sorted(vendor_side) == sorted(VENDOR_ENDPOINTS)
    assert [found for found in operations if found[1].startswith(UNDER)] == sorted(
        [*VENDOR_ENDPOINTS, *VENDOR_OPEN]
    )
    assert set(operations) - set(needed) == OPEN_TO_ALL | set(VENDOR_OPEN)
    assert sorted(staff_side + owner_side) == other_sides
    assert staff_side == [
        found
        for found in operations
        if not found[1].startswith(("/api/portal/", UNDER)) and found not in OPEN_TO_ALL
    ]
    assert owner_side == [
        found
        for found in operations
        if found[1].startswith("/api/portal/") and found not in OPEN_TO_ALL
    ]
    # Every command is among the staff's, and so are the two endpoints of
    # this piece for staff, whose paths only look like a vendor's.
    commands = {f"/api/commands/{name}" for name in registered_commands()}
    # test_spend is registered under testing only and is no part of the
    # schema the web app is built against.
    commands.discard("/api/commands/test_spend")
    assert commands <= {path for method, path in staff_side if method == "post"}
    assert "/api/commands/invite_vendor" in commands
    assert set(STAFF_ENDPOINTS) <= set(staff_side)
    assert ("post", "/api/portal-invites/{invite_id}/link") in staff_side
    assert ("get", "/api/me") in staff_side
    assert ("post", "/api/auth/logout") in staff_side
    assert len(staff_side) >= len(commands) + 12
    assert ("get", "/api/portal/me") in owner_side
    assert ("post", "/api/portal/logout") in owner_side
    assert len(owner_side) >= 5

    # With a vendor's session: every staff operation and every owner's
    # answers 401.
    set_company(world.company.id)
    entries = AuditEntry.objects.count()
    vendor_client = signed_in(vendor.company_id, vendor.email)
    for method, path in other_sides:
        response = _call(vendor_client, method, path, ids)
        assert response.status_code == 401, (method, path)
        assert response.json() == UNAUTHORIZED, (method, path)
    # The session itself was not harmed, and nothing was done with it: no
    # command wrote an entry, not even of a refusal.
    assert vendor_client.get(ME).status_code == 200
    set_company(world.company.id)
    assert login_row(vendor.vendor_id) is not None
    assert AuditEntry.objects.count() == entries
    # The same requests are not refused for their shape: a staff session
    # gets an answer other than 401 from each of the staff's, and an
    # owner's session from each of the owner's.
    staff_client = world.client("admin")
    for method, path in staff_side:
        if path == "/api/auth/logout":
            continue
        response = _call(staff_client, method, path, ids)
        assert response.status_code != 401, (method, path)
    owner_client = owners.signed_in(owner.company_id, owner.email)
    for method, path in owner_side:
        if path == "/api/portal/logout":
            continue
        response = _call(owner_client, method, path, ids)
        assert response.status_code != 401, (method, path)

    # With a staff session, and with an owner's: the six vendor endpoints
    # answer 401, and the session is still good for its own side.
    others = {
        "admin": (world.client("admin"), "/api/me"),
        "read_only": (world.client("read_only"), "/api/me"),
        "owner": (owner_client, "/api/portal/me"),
    }
    for who, (client, own) in others.items():
        for method, path in VENDOR_ENDPOINTS:
            response = _call(client, method, path, ids)
            assert response.status_code == 401, (who, method, path)
            assert response.json() == UNAUTHORIZED, (who, method, path)
            assert NO_STORE in response.headers["Cache-Control"], (who, path)
        assert client.get(own).status_code == 200, who
    # And a vendor's session gets 200 from each, but for an invoice of no
    # fields, which is refused for its shape.
    for method, path in VENDOR_ENDPOINTS:
        if path == LOGOUT:
            continue
        expected = 422 if (method, path) == ("post", SENT) else 200
        response = _call(vendor_client, method, path, ids)
        assert response.status_code == expected, (method, path)

    # No session at all: 401 from every operation that needs one.
    nobody = ApiClient()
    for method, path in [*other_sides, *vendor_side]:
        assert _call(nobody, method, path, ids).status_code == 401, (method, path)


@pytest.mark.django_db
def test_signing_in_on_one_side_ends_the_session_of_the_other_two(
    world: World,
) -> None:
    """A browser holds one session: signing in as a vendor ends a staff
    session and an owner's in that browser, and signing in as staff or as
    an owner ends a vendor's."""
    vendor = _vendor_with_password(world)
    owner = _owner_with_password(world)

    def gone(key: str) -> bool:
        """Whether a session is gone for good, and not just from the
        browser: it is stored nowhere, and its key opens nothing."""
        thief = ApiClient()
        thief.client.cookies["sessionid"] = key
        opened = [
            thief.get(path).status_code for path in ("/api/me", "/api/portal/me", ME)
        ]
        return not _session_is_stored(key) and opened == [401, 401, 401]

    # Staff first, then the vendor, in one browser.
    browser = world.client("manager")
    staff_key = _session_key(browser)
    assert browser.get("/api/me").status_code == 200
    response = vendor_login(browser, vendor.company_id, vendor.email)
    assert response.status_code == 200
    vendor_key = _session_key(browser)
    is_another = vendor_key != staff_key
    assert is_another
    assert browser.get(ME).status_code == 200
    assert browser.get("/api/me").status_code == 401
    assert browser.get("/api/associations").status_code == 401
    staff_ended = gone(staff_key)
    assert staff_ended

    # Then the owner, in the same browser: the vendor's session is ended.
    response = owners.portal_login(browser, owner.company_id, owner.email)
    assert response.status_code == 200
    owner_key = _session_key(browser)
    is_another = owner_key not in (staff_key, vendor_key)
    assert is_another
    assert browser.get("/api/portal/me").status_code == 200
    assert browser.get(ME).status_code == 401
    assert browser.get(INVOICES).status_code == 401
    vendor_ended = gone(vendor_key)
    assert vendor_ended

    # Then the vendor again: the owner's session is ended.
    response = vendor_login(browser, vendor.company_id, vendor.email)
    assert response.status_code == 200
    vendor_key = _session_key(browser)
    assert browser.get(ME).status_code == 200
    assert browser.get("/api/portal/me").status_code == 401
    assert browser.get("/api/portal/units").status_code == 401
    owner_ended = gone(owner_key)
    assert owner_ended

    # Then staff again: the vendor's session is ended.
    assert browser.login(world.emails["manager"]).status_code == 200
    is_another = _session_key(browser) not in (staff_key, owner_key, vendor_key)
    assert is_another
    assert browser.get("/api/me").status_code == 200
    assert browser.get(ME).status_code == 401
    assert browser.get(INVOICES).status_code == 401
    vendor_ended = gone(vendor_key)
    assert vendor_ended

    # Using a link in a browser that is signed in as staff, or as an owner,
    # does the same.
    for side, own in (("staff", "/api/me"), ("owner", "/api/portal/me")):
        second = new_vendor(world)
        if side == "staff":
            signed = world.client("admin")
        else:
            signed = owners.signed_in(owner.company_id, owner.email)
        earlier_key = _session_key(signed)
        assert signed.get(own).status_code == 200, side
        set_company(world.company.id)
        token = token_of(invite(world.admin, second.vendor_id))
        response = activate(signed, token)
        assert response.status_code == 200, side
        assert signed.get(ME).json()["email"] == second.email, side
        assert signed.get(own).status_code == 401, side
        earlier_ended = gone(earlier_key)
        assert earlier_ended, side

    # A failed sign-in on another side ends nothing.
    staff_browser = world.client("accountant")
    failed = vendor_login(staff_browser, vendor.company_id, vendor.email, WRONG)
    assert failed.status_code == 401
    assert staff_browser.get("/api/me").status_code == 200
    vendor_browser = signed_in(vendor.company_id, vendor.email)
    failed = vendor_browser.login(world.emails["manager"], WRONG)
    assert failed.status_code == 401
    failed = owners.portal_login(vendor_browser, owner.company_id, owner.email, WRONG)
    assert failed.status_code == 401
    assert vendor_browser.get(ME).status_code == 200


@pytest.mark.django_db
def test_a_vendors_session_is_tied_to_its_company_and_its_login(
    world: World, two_companies: TwoCompanies
) -> None:
    """A vendor's session whose company is changed is rejected, and so is
    one whose login was turned off around the command."""
    vendor = _vendor_with_password(world)
    client = signed_in(vendor.company_id, vendor.email)
    session = client.client.session
    session["company_id"] = str(two_companies.b.id)
    session.save()
    assert client.get(ME).status_code == 401
    assert client.get(INVOICES).status_code == 401

    other = signed_in(vendor.company_id, vendor.email)
    assert other.get(ME).status_code == 200
    set_company(world.company.id)
    assert VendorPortalUser.objects.filter(vendor_id=vendor.vendor_id).update(
        is_active=False
    )
    assert other.get(ME).status_code == 401
    assert other.get(INVOICES).status_code == 401


@pytest.mark.django_db
def test_the_session_class_holds_each_of_its_rules_on_its_own(
    world: World, two_companies: TwoCompanies
) -> None:
    """The session class refuses a login whose company is not the
    session's, a login that is off, a staff user, an owner's login and
    nobody, each by a rule of its own: handed the user directly, with no
    fence between, it accepts only an active vendor's login of the
    session's company."""
    vendor = _vendor_with_password(world)
    login = login_row(vendor.vendor_id)
    assert login is not None and login.is_active
    # A staff user and an owner's login of the same company, each on: only
    # their kind stands between them and a vendor's endpoint.
    staff = StaffUser.objects.get(pk=world.staff_ids["admin"])
    owners_login = owners.login_row(world.company.person_ids[0])
    assert owners_login is not None and owners_login.is_active
    assert staff.is_active
    assert staff.company_id == owners_login.company_id == login.company_id
    auth = VendorSessionAuth()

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
    # The two other kinds of user, and nobody.
    assert accepted(staff, ours) is None
    assert accepted(owners_login, ours) is None
    assert accepted(AnonymousUser(), ours) is None
    # A login that is off.
    login.is_active = False
    assert accepted(login, ours) is None
    set_company(None)


# --- Criterion 7: what ends a session, and what does not ---------------------------


@pytest.mark.django_db
def test_a_session_ends_once_the_login_is_turned_off_and_stays_ended(
    world: World,
) -> None:
    """protects=a vendor's access is its login's: turning the login off
    ends every session of it from the session's next request, and turning
    it on again brings none back;
    fails_when=a reading answers other than 401 to a session opened before
    the login was turned off, at any moment after;
    no_claim=two sessions of one vendor.
    """
    vendor = _vendor_with_password(world)
    untouched = _vendor_with_password(world)
    sessions = [signed_in(vendor.company_id, vendor.email) for _ in range(2)]
    bystander = signed_in(untouched.company_id, untouched.email)
    for client in sessions:
        assert client.get(ME).status_code == 200
        assert client.get(INVOICES).status_code == 200

    def all_ended() -> None:
        for client in sessions:
            for path in (ME, INVOICES):
                response = client.get(path)
                assert response.status_code == 401, path
                assert response.json() == UNAUTHORIZED, path
                assert NO_STORE in response.headers["Cache-Control"], path
            assert client.post(LOGOUT).status_code == 401
        # Another vendor's session is as it was.
        assert bystander.get(ME).status_code == 200

    set_access(world.admin, vendor.vendor_id, False)
    all_ended()
    # And the vendor cannot sign in again.
    assert _vendor_signs_in(vendor.company_id, vendor.email) == 401

    # Turned on again, the sessions stay ended and the old password opens
    # nothing: the vendor needs a new link.
    set_access(world.admin, vendor.vendor_id, True)
    set_company(world.company.id)
    login = login_row(vendor.vendor_id)
    assert login is not None and login.is_active
    all_ended()
    assert _vendor_signs_in(vendor.company_id, vendor.email) == 401

    # A new link gives a new session, and the old ones stay ended.
    token = token_of(invite(world.admin, vendor.vendor_id))
    fresh = ApiClient()
    response = activate(fresh, token, OTHER_PASSWORD)
    assert response.status_code == 200
    assert fresh.get(ME).status_code == 200
    all_ended()


@pytest.mark.django_db
def test_a_vendor_marked_inactive_signs_in_and_reads_as_before(
    world: World,
) -> None:
    """Whether a vendor is marked active plays no part: a vendor the
    company marked inactive keeps its session, signs in, reads what it read
    before and can be invited, and one that was inactive before it was
    ever invited gets a login like any other. Only the login's own switch
    ends its access."""
    vendor = _fixtures_vendor(world)
    client = signed_in(vendor.company_id, vendor.email)
    me_before = client.get(ME)
    page_before = client.get(INVOICES)
    assert me_before.status_code == page_before.status_code == 200
    assert me_before.json() == _expected_me(world, vendor)
    # The fixture's one bill of this vendor, paid.
    assert len(page_before.json()["items"]) == 1
    assert page_before.json()["summary"]["paid"] == {"count": 1, "cents": 12_500}

    change_vendor(world.admin, vendor.vendor_id, is_active=False)
    set_company(world.company.id)
    assert Vendor.objects.get(pk=vendor.vendor_id).is_active is False
    login = login_row(vendor.vendor_id)
    assert login is not None and login.is_active

    def reads_as_before(session: ApiClient) -> None:
        me, page = session.get(ME), session.get(INVOICES)
        assert me.status_code == page.status_code == 200
        assert me.json() == me_before.json()
        assert page.json() == page_before.json()

    # The session it had, and a new sign-in.
    reads_as_before(client)
    again = ApiClient()
    response = vendor_login(again, vendor.company_id, vendor.email)
    assert response.status_code == 200
    assert response.json() == me_before.json()
    reads_as_before(again)

    # It can be invited: the invite is a reset, its link is read and used,
    # and the new password signs it in.
    payload = {"vendor_id": str(vendor.vendor_id)}
    result = executed("invite_vendor", payload, world.admin)
    assert result["kind"] == "reset"
    token = token_of(UUID(result["invite_id"]))
    shown = ApiClient().post(INVITE, {"token": token})
    assert shown.status_code == 200
    assert shown.json() == {"name": vendor.name, "email": vendor.email}
    reset = ApiClient()
    response = activate(reset, token, OTHER_PASSWORD)
    assert response.status_code == 200
    reads_as_before(reset)

    # A vendor that was marked inactive before it was ever invited.
    never = new_vendor(world)
    change_vendor(world.admin, never.vendor_id, is_active=False)
    payload = {"vendor_id": str(never.vendor_id)}
    result = executed("invite_vendor", payload, world.admin)
    assert result["kind"] == "new"
    first = ApiClient()
    response = activate(first, token_of(UUID(result["invite_id"])))
    assert response.status_code == 200
    assert first.get(ME).json() == _expected_me(world, never)
    page = first.get(INVOICES)
    assert page.status_code == 200
    assert page.json()["items"] == []
    assert _vendor_signs_in(never.company_id, never.email) == 200
    # Made active again, nothing changes for it.
    change_vendor(world.admin, never.vendor_id, is_active=True)
    assert first.get(ME).status_code == 200
    # Its access is ended by the login's switch, inactive or not.
    change_vendor(world.admin, never.vendor_id, is_active=False)
    set_access(world.admin, never.vendor_id, False)
    assert first.get(ME).status_code == 401
    assert first.get(INVOICES).status_code == 401


# --- Criterion 8: no answer is stored ------------------------------------------------


@pytest.mark.django_db
def test_every_vendor_portal_answer_is_marked_not_to_be_stored(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every answer of every endpoint under `/api/vendor-portal/`, and of
    the taking of a link, carries a `Cache-Control` header that contains
    `no-store`: a success, and a refusal by the session check, by the CSRF
    check, by the role, by the validation of the request and for a figure
    too large to send. The list of endpoints is the committed schema's."""
    vendor = _fixtures_vendor(world)
    # The invite whose link the vendor used, which is spent, and a newer
    # one, which is usable.
    used_invite = VendorPortalInvite.objects.values_list("id", flat=True).get(
        vendor_id=vendor.vendor_id
    )
    reset_invite = invite(world.admin, vendor.vendor_id)
    ids = {"invite_id": reset_invite}
    marked = [
        (method, path) for method, path in _operations() if path.startswith(UNDER)
    ]
    assert set(VENDOR_ENDPOINTS) < set(marked)
    assert {path for _, path in marked} - {path for _, path in VENDOR_ENDPOINTS} == {
        INVITE,
        ACTIVATE,
        LOGIN,
    }
    assert len(marked) == 9
    assert ("post", LINK) in _operations()
    marked.append(("post", LINK))

    clients = {
        "nobody": ApiClient(),
        "staff": world.client("admin"),
        "vendor": signed_in(vendor.company_id, vendor.email),
    }
    answered: dict[str, set[int]] = {name: set() for name in clients}
    for name, client in clients.items():
        # Every GET first, while the session is still open; then every POST,
        # without the CSRF header and with it. The last of them under
        # /api/vendor-portal/ signs out.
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
    assert answered["vendor"] == {200, 204, 401, 403, 422}
    seen: set[int] = set().union(*answered.values())

    def held(response: Any, status: int) -> None:
        """The answer has that status and is marked not to be stored."""
        assert response.status_code == status
        assert NO_STORE in response.headers.get("Cache-Control", "")
        seen.add(status)

    # 404: a link that is dead, at the reading of it and at its use, for a
    # text that is no link and for a link that was used; and the taking of
    # a spent invite's link, and of one that is not there.
    set_company(world.company.id)
    nobody = ApiClient()
    for dead in ("no-link-at-all", token_of(used_invite)):
        held(nobody.post(INVITE, {"token": dead}), 404)
        held(nobody.post(ACTIVATE, {"token": dead, "password": OTHER_PASSWORD}), 404)
    admin = world.client("admin")
    for no_invite in (used_invite, uuid4()):
        held(admin.post(f"/api/vendor-invites/{no_invite}/link"), 404)
    # 403: the link's endpoint for a role that may not take one.
    for role in ("accountant", "read_only"):
        forbidden = world.client(role).post(f"/api/vendor-invites/{reset_invite}/link")
        held(forbidden, 403)
        assert forbidden.json() == {"detail": "forbidden"}
    held(world.client("manager").post(f"/api/vendor-invites/{reset_invite}/link"), 200)
    # 422: a cursor the list did not make, and a page of no length.
    again = signed_in(vendor.company_id, vendor.email)
    for query in ({"cursor": "not-a-cursor"}, {"limit": "0"}, {"status": "open"}):
        held(again.get(INVOICES, query), 422)
    # 400: a body that is not JSON at all, and a password too weak to set.
    garbled = again.client.post(
        LOGIN,
        data="{not json",
        content_type="application/json",
        headers={"X-CSRFToken": again.csrf_token()},
    )
    held(garbled, 400)
    set_company(world.company.id)
    weak = activate(ApiClient(), token_of(reset_invite), "short")
    held(weak, 400)
    assert weak.json()["error"] == "weak_password"
    # 401: a wrong sign-in. (The 403 of a locked one is with the lockout.)
    held(vendor_login(ApiClient(), vendor.company_id, vendor.email, WRONG), 401)
    # 500: a figure a browser would not read exactly is not sent. The
    # vendor's one bill is of 12,500 cents, and no figure of the answer is
    # greater.
    page = again.get(INVOICES)
    held(page, 200)
    assert [item["amount_cents"] for item in page.json()["items"]] == [12_500]
    assert page.json()["summary"]["paid"] == {"count": 1, "cents": 12_500}
    monkeypatch.setattr(vendor_api, "MAX_SAFE_CENTS", 12_500)
    held(again.get(INVOICES), 200)
    monkeypatch.setattr(vendor_api, "MAX_SAFE_CENTS", 12_499)
    too_large = again.get(INVOICES)
    held(too_large, 500)
    assert too_large.json() == {"detail": "figure too large"}
    assert seen == {200, 204, 400, 401, 403, 404, 422, 500}
    # An endpoint outside the two is not marked: the mark is these
    # endpoints' own, and not something every answer carries.
    assert "Cache-Control" not in world.client("admin").get("/api/me").headers


# --- Signing out ---------------------------------------------------------------------


@pytest.mark.django_db
def test_vendor_logout_ends_the_session(world: World) -> None:
    """POST /api/vendor-portal/logout answers 204 and ends the session; the
    next GET /api/vendor-portal/me answers 401. Without the CSRF header it
    answers 403 and the session stays."""
    vendor = _vendor_with_password(world)
    client = signed_in(vendor.company_id, vendor.email)
    key = _session_key(client)

    refused = client.post(LOGOUT, csrf=False)
    assert refused.status_code == 403
    assert refused.json() == {"detail": "CSRF check Failed"}
    assert NO_STORE in refused.headers["Cache-Control"]
    assert client.get(ME).status_code == 200
    is_stored = _session_is_stored(key)
    assert is_stored

    response = client.post(LOGOUT)
    assert response.status_code == 204
    assert response.content == b""
    assert NO_STORE in response.headers["Cache-Control"]
    after = client.get(ME)
    assert after.status_code == 401
    assert after.json() == UNAUTHORIZED
    is_gone = not _session_is_stored(key)
    assert is_gone
    # Signed out, there is nothing to sign out of.
    assert client.post(LOGOUT).status_code == 401

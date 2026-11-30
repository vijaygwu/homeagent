"""Sign-in, sign-out, lockout, CSRF and deactivation, over HTTP."""

import pytest
from django.contrib.sessions.models import Session

from accounts.bootstrap import create_staff
from accounts.models import StaffUser
from conftest import PASSWORD, ApiClient, TwoCompanies
from tenancy.context import set_company

WRONG = "not-the-right-password"


def _expected_user(two_companies: TwoCompanies) -> dict[str, object]:
    a = two_companies.a
    return {
        "id": str(a.admin_id),
        "email": a.admin_email,
        "name": None,
        "label": a.admin_email,
        "role": "admin",
        "company": {"id": str(a.id), "name": a.name},
    }


@pytest.mark.django_db
def test_csrf_endpoint_sets_readable_cookie(api_client: ApiClient) -> None:
    """GET /auth/csrf answers 204 and sets a csrftoken cookie scripts can read."""
    response = api_client.get("/api/auth/csrf")
    assert response.status_code == 204
    assert response.content == b""
    cookie = response.cookies["csrftoken"]
    assert cookie.value
    assert not cookie["httponly"]


@pytest.mark.django_db
def test_login_me_logout(two_companies: TwoCompanies, api_client: ApiClient) -> None:
    """A correct login sets an HttpOnly, SameSite=Lax session; /me repeats the
    login body; after logout /me is 401."""
    expected = _expected_user(two_companies)

    login = api_client.login(two_companies.a.admin_email)
    assert login.status_code == 200
    assert login.json() == expected
    session_cookie = login.cookies["sessionid"]
    assert session_cookie.value
    assert session_cookie["httponly"] is True
    assert session_cookie["samesite"] == "Lax"
    assert session_cookie["max-age"] == 43200

    me = api_client.get("/api/me")
    assert me.status_code == 200
    assert me.json() == expected

    logout = api_client.post("/api/auth/logout")
    assert logout.status_code == 204
    after = api_client.get("/api/me")
    assert after.status_code == 401
    assert after.json() == {"detail": "Unauthorized"}


@pytest.mark.django_db
def test_login_normalizes_email(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """Capitals and surrounding spaces in the email still sign the user in."""
    padded = f"  {two_companies.a.admin_email.upper()} "
    login = api_client.login(padded)
    assert login.status_code == 200
    assert login.json()["email"] == two_companies.a.admin_email


@pytest.mark.django_db
def test_login_updates_last_login(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """Signing in records last_login, the one write Django makes by itself."""
    a = two_companies.a
    set_company(a.id)
    assert StaffUser.objects.get(pk=a.admin_id).last_login is None
    assert api_client.login(a.admin_email).status_code == 200
    set_company(a.id)
    assert StaffUser.objects.get(pk=a.admin_id).last_login is not None


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("email", "password"),
    [
        ("admin@alder.example.com", WRONG),
        ("nobody@example.com", PASSWORD),
    ],
)
def test_bad_credentials_are_401(
    two_companies: TwoCompanies, api_client: ApiClient, email: str, password: str
) -> None:
    """A wrong password and an unknown email get the same 401 and no session."""
    response = api_client.login(email, password)
    assert response.status_code == 401
    assert response.json() == {"error": "invalid_credentials"}
    assert "sessionid" not in response.cookies
    assert api_client.get("/api/me").status_code == 401


@pytest.mark.django_db
@pytest.mark.parametrize(
    "body", [{"email": "admin@alder.example.com"}, {"password": PASSWORD}, {}]
)
def test_login_missing_field_is_422(
    two_companies: TwoCompanies, api_client: ApiClient, body: dict[str, str]
) -> None:
    """A login body without email or password is rejected with 422."""
    response = api_client.post("/api/auth/login", body)
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


@pytest.mark.django_db
def test_inactive_user_cannot_login(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """A deactivated user's correct password is answered like a wrong one."""
    a = two_companies.a
    set_company(a.id)
    StaffUser.objects.filter(pk=a.admin_id).update(is_active=False)
    response = api_client.login(a.admin_email)
    assert response.status_code == 401
    assert response.json() == {"error": "invalid_credentials"}


@pytest.mark.django_db
def test_login_lockout(two_companies: TwoCompanies, api_client: ApiClient) -> None:
    """protects=five failures lock the account, whatever the capitalization;
    fails_when=attempt 6 with the right password returns 200, attempts 1 to 4
    return anything but 401, or the capitalized variant is not locked;
    no_claim=lockout is per email; does not prove the 15-minute expiry.
    """
    email = two_companies.a.admin_email
    for attempt in range(1, 5):
        response = api_client.login(email, WRONG)
        assert response.status_code == 401, attempt
        assert response.json() == {"error": "invalid_credentials"}, attempt

    fifth = api_client.login(email, WRONG)
    assert fifth.status_code == 403
    assert fifth.json() == {"error": "locked"}

    sixth = api_client.login(email, PASSWORD)
    assert sixth.status_code == 403
    assert sixth.json() == {"error": "locked"}

    capitalized = api_client.login(f"  {email.upper()}  ", PASSWORD)
    assert capitalized.status_code == 403
    assert capitalized.json() == {"error": "locked"}

    assert "sessionid" not in api_client.client.cookies
    assert api_client.get("/api/me").status_code == 401

    # Lockout is per email: another company's admin still signs in.
    assert ApiClient().login(two_companies.b.admin_email).status_code == 200


@pytest.mark.django_db
def test_lockout_resets_on_success(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=a successful sign-in clears the counter;
    fails_when=the final right attempt in C1-5 is locked;
    no_claim=none beyond protects.
    """
    email = two_companies.b.admin_email
    for _ in range(2):
        assert api_client.login(email, WRONG).status_code == 401
    assert api_client.login(email, PASSWORD).status_code == 200
    for attempt in range(1, 5):
        response = api_client.login(email, WRONG)
        assert response.status_code == 401, attempt
        assert response.json() == {"error": "invalid_credentials"}, attempt
    final = api_client.login(email, PASSWORD)
    assert final.status_code == 200
    assert final.json()["email"] == email


@pytest.mark.django_db
def test_login_requires_csrf(two_companies: TwoCompanies) -> None:
    """protects=sign-in cannot be driven cross-site;
    fails_when=a login without a token returns anything but 403 `csrf_failed`,
    or a session exists afterward;
    no_claim=uses the Django test client with CSRF checks enforced.
    """
    body = {"email": two_companies.a.admin_email, "password": PASSWORD}
    sessions_before = Session.objects.count()

    # No cookie and no header: what a cross-site form post looks like.
    bare = ApiClient()
    response = bare.post("/api/auth/login", body, csrf=False)
    assert response.status_code == 403
    assert response.json() == {"error": "csrf_failed"}
    assert "sessionid" not in bare.client.cookies

    # The cookie alone is not enough: the header must echo it.
    with_cookie = ApiClient()
    with_cookie.csrf_token()
    response = with_cookie.post("/api/auth/login", body, csrf=False)
    assert response.status_code == 403
    assert response.json() == {"error": "csrf_failed"}
    assert "sessionid" not in with_cookie.client.cookies
    assert with_cookie.get("/api/me").status_code == 401

    assert Session.objects.count() == sessions_before

    # The same request with the token is accepted, so the 403 is the CSRF check.
    assert with_cookie.post("/api/auth/login", body).status_code == 200


@pytest.mark.django_db
def test_logout_requires_csrf(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """POST /auth/logout without X-CSRFToken is 403 and leaves the session."""
    assert api_client.login(two_companies.a.admin_email).status_code == 200

    response = api_client.post("/api/auth/logout", csrf=False)
    assert response.status_code == 403
    assert response.json() == {"detail": "CSRF check Failed"}
    assert api_client.get("/api/me").status_code == 200


@pytest.mark.django_db
def test_logout_without_session_is_401(api_client: ApiClient) -> None:
    """Logging out with a valid token but no session is 401, not an error."""
    response = api_client.post("/api/auth/logout")
    assert response.status_code == 401


@pytest.mark.django_db
def test_deactivated_session_rejected(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=deactivation takes effect on existing sessions;
    fails_when=`GET /me` returns 200 after `is_active` is false;
    no_claim=the flag is changed through the ORM.
    """
    a = two_companies.a
    assert api_client.login(a.admin_email).status_code == 200
    assert api_client.get("/api/me").status_code == 200

    set_company(a.id)
    assert StaffUser.objects.filter(pk=a.admin_id).update(is_active=False) == 1

    response = api_client.get("/api/me")
    assert response.status_code == 401
    assert api_client.get("/api/associations").status_code == 401


@pytest.mark.django_db
def test_session_of_one_company_cannot_be_pointed_at_another(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """A session whose company_id does not match its user is rejected."""
    assert api_client.login(two_companies.a.admin_email).status_code == 200
    session = api_client.client.session
    session["company_id"] = str(two_companies.b.id)
    session.save()

    assert api_client.get("/api/me").status_code == 401
    assert api_client.get("/api/associations").status_code == 401


@pytest.mark.django_db
def test_role_change_shows_in_me(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """/me reads the user fresh each request, so a role change shows at once."""
    a = two_companies.a
    create_staff(a.id, "manager@alder.example.com", "manager", PASSWORD)
    assert api_client.login("manager@alder.example.com").json()["role"] == "manager"

    set_company(a.id)
    StaffUser.objects.filter(email="manager@alder.example.com").update(role="read_only")
    assert api_client.get("/api/me").json()["role"] == "read_only"

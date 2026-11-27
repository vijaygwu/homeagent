"""The hosted address: which host names are answered, and which origin a
sign-in is accepted from (H1-2).

The hosts and the origins are overridden as `HA_PUBLIC_HOSTS` and
`HA_PUBLIC_ORIGINS` would set them, and the client enforces the forgery
check. A host's edge serves HTTPS and the server sees plain HTTP: here the
edge is a host name and an `Origin` header on a plain request.

Sign-in is checked by one `CsrfViewMiddleware` object, which Django makes
when accounts/api.py is imported, and that object works out its trusted
origins once and keeps them for the life of the process. An override of
the setting alone would be read by whichever test came first and stay on
the view for every test after it. So `read_origins_at_each_request` puts,
on the class, a plain property made from Django's own function in place of
each kept list: a property on the class is read before anything an object
has kept, keeps nothing itself, and is taken off again when the test ends.
That a running process reads the hosted list from its environment is the
probe's to show, against the running image.
"""

from secrets import token_hex
from typing import Any

import pytest
from django.middleware.csrf import CsrfViewMiddleware
from django.test import Client
from django.utils.functional import cached_property
from pytest_django.fixtures import Settings

HOSTED = "demo.example.com"
HEALTH_CHECK = "healthcheck.railway.app"
LOCAL_HOSTS = ["localhost", "127.0.0.1", "server", "web"]
KEPT_LISTS = ("allowed_origins_exact", "allowed_origin_subdomains")


def read_origins_at_each_request(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every `CsrfViewMiddleware` object read `CSRF_TRUSTED_ORIGINS`
    at each request, for as long as `monkeypatch` holds."""
    for name in KEPT_LISTS:
        kept = CsrfViewMiddleware.__dict__[name]
        assert isinstance(kept, cached_property)
        monkeypatch.setattr(CsrfViewMiddleware, name, property(kept.func))


@pytest.fixture
def fresh_origins(monkeypatch: pytest.MonkeyPatch) -> None:
    read_origins_at_each_request(monkeypatch)


def sign_in(client: Client, host: str, origin: str | None) -> Any:
    """A sign-in over plain HTTP to `host`, with the client's token and a
    made-up email and password, from `origin` or with no `Origin` at all."""
    if "csrftoken" not in client.cookies:
        assert client.get("/api/auth/csrf", headers={"host": host}).status_code == 204
    headers = {"host": host, "X-CSRFToken": client.cookies["csrftoken"].value}
    if origin is not None:
        headers["Origin"] = origin
    return client.post(
        "/api/auth/login",
        data={
            "email": f"nobody-{token_hex(8)}@example.com",
            "password": f"made-up-{token_hex(8)}",
        },
        content_type="application/json",
        headers=headers,
    )


@pytest.mark.django_db
@pytest.mark.parametrize("local", ([], LOCAL_HOSTS), ids=("hosted", "laptop"))
def test_public_and_health_check_hosts(settings: Settings, local: list[str]) -> None:
    """protects=the hosted address and the host's health check are answered,
    and no other name is;
    fails_when=a listed host name gets 400, or an unlisted one is answered;
    no_claim=Railway itself is not asked.
    """
    client = Client(enforce_csrf_checks=True)

    def status(host: str) -> int:
        return client.get("/api/auth/csrf", headers={"host": host}).status_code

    # As the app's second deploy sets them: its address and the health
    # check's host. Under HA_HTTPS=1 no local name is beside them.
    settings.ALLOWED_HOSTS = [*local, HOSTED, HEALTH_CHECK]
    assert status(HOSTED) == 204
    assert status(HEALTH_CHECK) == 204
    assert status(f"{HOSTED}:8080") == 204
    for unlisted in ("other.example.com", f"x.{HOSTED}", "example.com", "testserver"):
        assert status(unlisted) == 400
    for name in LOCAL_HOSTS:
        assert status(name) == (204 if local else 400)
    # A page is refused as the API is.
    assert (
        client.get("/associations", headers={"host": "other.example.com"}).status_code
        == 400
    )

    # With the health check's host not listed, it is refused too.
    settings.ALLOWED_HOSTS = [*local, HOSTED]
    assert status(HOSTED) == 204
    assert status(HEALTH_CHECK) == 400

    # As the app's first deploy sets them: the health check's host alone.
    settings.ALLOWED_HOSTS = [*local, HEALTH_CHECK]
    assert status(HEALTH_CHECK) == 204
    assert status(HOSTED) == 400

    # With none given, as the release job has it, nothing is answered.
    settings.ALLOWED_HOSTS = [*local]
    assert status(HOSTED) == 400
    assert status(HEALTH_CHECK) == 400


@pytest.mark.django_db
@pytest.mark.parametrize(
    "listed, unlisted",
    (
        ("https://demo.example.com", "https://other.example.com"),
        # The same test again in the same process, with the two exchanged:
        # a list kept from the first run would fail it.
        ("https://other.example.com", "https://demo.example.com"),
    ),
)
def test_sign_in_with_the_hosted_origin(
    settings: Settings, fresh_origins: None, listed: str, unlisted: str
) -> None:
    """protects=a person can sign in at the hosted address, and a page of
    another origin cannot act for them;
    fails_when=the listed origin is refused, or an unlisted one is let
    through;
    no_claim=the edge is imitated by a host name and an `Origin` header over
    plain HTTP; Django is made to read the list at each request, so the list
    a running process keeps is the probe's to show.
    """
    settings.ALLOWED_HOSTS = [HOSTED, HEALTH_CHECK]
    settings.CSRF_TRUSTED_ORIGINS = [listed]
    client = Client(enforce_csrf_checks=True)

    # The listed origin is let through the forgery check: what answers is
    # sign-in itself, which knows no such email.
    accepted = sign_in(client, HOSTED, listed)
    assert accepted.status_code == 401
    assert accepted.json() == {"error": "invalid_credentials"}

    # An origin that is not listed is stopped by the forgery check.
    refused = sign_in(client, HOSTED, unlisted)
    assert refused.status_code == 403
    assert refused.json() == {"error": "csrf_failed"}
    for origin in (
        f"{listed}:8443",
        f"{listed}/",
        listed.upper(),
        "http://not-the-host.example",
        "null",
    ):
        assert sign_in(client, HOSTED, origin).status_code == 403, origin

    # The listed origin, once more, after the refusals.
    assert sign_in(client, HOSTED, listed).status_code == 401
    # With no `Origin` the token alone decides, as on the laptop.
    assert sign_in(client, HOSTED, None).status_code == 401
    # And without the token nothing gets through, whatever the origin.
    no_token = client.post(
        "/api/auth/login",
        data={"email": "nobody@example.com", "password": "made-up"},
        content_type="application/json",
        headers={"host": HOSTED, "Origin": listed},
    )
    assert no_token.status_code == 403
    assert no_token.json() == {"error": "csrf_failed"}


@pytest.mark.django_db
def test_no_origin_is_trusted_with_none_listed(
    settings: Settings, fresh_origins: None
) -> None:
    """With no origin listed, as at the app's first deploy, a sign-in from
    an `https` origin is refused, and one with no `Origin` relies on the
    token."""
    settings.ALLOWED_HOSTS = [HOSTED]
    settings.CSRF_TRUSTED_ORIGINS = []
    client = Client(enforce_csrf_checks=True)
    refused = sign_in(client, HOSTED, f"https://{HOSTED}")
    assert refused.status_code == 403
    assert refused.json() == {"error": "csrf_failed"}
    assert sign_in(client, HOSTED, None).status_code == 401
    # The server sees plain HTTP, so it takes `http://` and its own host for
    # its own origin and lets that one through without the list: a known
    # limit of the spec, which ends when the settings trust the edge's
    # `X-Forwarded-Proto`.
    assert sign_in(client, HOSTED, f"http://{HOSTED}").status_code == 401


def test_the_stand_in_for_the_kept_lists_is_taken_off_again() -> None:
    """The property is on the class only while the test's patch holds:
    afterwards the class has Django's own `cached_property` back, so a test
    that runs later is checked as it always was."""
    before = {name: CsrfViewMiddleware.__dict__[name] for name in KEPT_LISTS}
    with pytest.MonkeyPatch.context() as patch:
        read_origins_at_each_request(patch)
        for name in KEPT_LISTS:
            assert isinstance(CsrfViewMiddleware.__dict__[name], property)
    for name in KEPT_LISTS:
        assert CsrfViewMiddleware.__dict__[name] is before[name]
        assert isinstance(before[name], cached_property)

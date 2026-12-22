"""The five variables of a hosted copy, and what `HA_HTTPS=1` refuses (H1-1).

Each case runs settings.py afresh under the environment it names, as
`load_settings` of accounts/tests/test_settings.py does. The tests run in
`tools`, whose environment holds `HA_TESTING=1` and the four secrets of
`.env`, which begin `dev-only-`, and may hold a model key and the switch
that takes in a photograph from a person, `HA_PHOTOGRAPH_UPLOADS`: so
every case with `HA_HTTPS=1` starts from `hosted`, which sets the four
secrets to values of its own and takes the others out, and then puts back
the one thing it shows refused.
"""

import importlib.util
import os
from pathlib import Path
from types import ModuleType

import pytest
from django.core.exceptions import ImproperlyConfigured

import homeagent.settings

FIVE = (
    "HA_DB_HOST",
    "HA_PUBLIC_HOSTS",
    "HA_PUBLIC_ORIGINS",
    "HA_HTTPS",
    "HA_SCREENS_DIR",
)
SECRETS = (
    "HA_SECRET_KEY",
    "HA_DB_APP_PASSWORD",
    "HA_DB_OWNER_PASSWORD",
    "HA_STAFF_PASSWORD",
)
# What `main` has, written out here and not read from the settings.
LOCAL_HOSTS = ["localhost", "127.0.0.1", "server", "web"]
# Settings that would redirect to HTTPS or trust a header of a proxy.
PROXY_SETTINGS = (
    "SECURE_SSL_REDIRECT",
    "SECURE_PROXY_SSL_HEADER",
    "USE_X_FORWARDED_HOST",
    "USE_X_FORWARDED_PORT",
    "SECURE_HSTS_SECONDS",
)

# A value of each variable that breaks its rule. The error must name the
# variable and hold neither the value nor the item at fault.
BAD_VALUES = (
    ("HA_PUBLIC_HOSTS", "*", "*"),
    ("HA_PUBLIC_HOSTS", "demo.example.com,*", "*"),
    ("HA_PUBLIC_HOSTS", ".example.com", ".example.com"),
    ("HA_PUBLIC_HOSTS", "demo.example.com:8080", "demo.example.com:8080"),
    ("HA_PUBLIC_HOSTS", "demo example.com", "demo example.com"),
    ("HA_PUBLIC_HOSTS", "https://demo.example.com", "demo.example.com"),
    # An origin without a scheme, with a path, with a trailing slash.
    ("HA_PUBLIC_ORIGINS", "demo.example.com", "demo.example.com"),
    ("HA_PUBLIC_ORIGINS", "https://demo.example.com/app", "demo.example.com"),
    ("HA_PUBLIC_ORIGINS", "https://demo.example.com/", "demo.example.com"),
    # With `*`, with a capital letter in its host, with no host at all,
    # ending in a colon, with a port of six digits, with a query.
    ("HA_PUBLIC_ORIGINS", "https://*.example.com", "*"),
    ("HA_PUBLIC_ORIGINS", "https://Demo.example.com", "Demo.example.com"),
    ("HA_PUBLIC_ORIGINS", "https://", "https://"),
    ("HA_PUBLIC_ORIGINS", "https://demo.example.com:", "demo.example.com"),
    ("HA_PUBLIC_ORIGINS", "https://demo.example.com:123456", "123456"),
    ("HA_PUBLIC_ORIGINS", "https://demo.example.com?next=1", "demo.example.com"),
    ("HA_PUBLIC_ORIGINS", "https://.example.com", ".example.com"),
    ("HA_PUBLIC_ORIGINS", "ftp://demo.example.com", "demo.example.com"),
    ("HA_PUBLIC_ORIGINS", "https://good.example.com,https://", "good.example.com"),
    ("HA_HTTPS", "yes", "yes"),
    ("HA_HTTPS", "true", "true"),
    ("HA_HTTPS", "2", "2"),
    ("HA_HTTPS", " 1", " 1"),
    ("HA_SCREENS_DIR", "web/dist", "web/dist"),
    ("HA_SCREENS_DIR", "./dist", "./dist"),
)


def load_settings() -> ModuleType:
    """Execute settings.py afresh against the current environment."""
    path = Path(homeagent.settings.__file__)
    spec = importlib.util.spec_from_file_location("settings_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def laptop(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """The tests' own environment with none of the five variables set."""
    for name in FIVE:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.fixture
def hosted(laptop: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """An environment the settings load under with `HA_HTTPS=1`: the four
    secrets have values of the test's own, which do not begin `dev-only-`,
    and neither the testing switch nor a model key nor a Braintrust key
    nor the switch that takes in a photograph or a document from a person is
    set, nor the one of the architectural request agent's or the onboarding
    agent's stand-in."""
    for name in SECRETS:
        laptop.setenv(name, f"made-up-for-this-test-{name.lower()}")
    laptop.delenv("HA_TESTING", raising=False)
    laptop.delenv("ANTHROPIC_API_KEY", raising=False)
    laptop.delenv("BRAINTRUST_API_KEY", raising=False)
    laptop.delenv("HA_PHOTOGRAPH_UPLOADS", raising=False)
    laptop.delenv("HA_ARCHITECTURAL_STAND_IN", raising=False)
    laptop.delenv("HA_DOCUMENT_ENTRY", raising=False)
    laptop.delenv("HA_ONBOARDING_STAND_IN", raising=False)
    laptop.setenv("HA_HTTPS", "1")
    return laptop


def six_settings(module: ModuleType) -> dict[str, object]:
    """The settings the five variables decide."""
    return {
        "ALLOWED_HOSTS": module.ALLOWED_HOSTS,
        "CSRF_TRUSTED_ORIGINS": module.CSRF_TRUSTED_ORIGINS,
        "HOSTS": {alias: db["HOST"] for alias, db in module.DATABASES.items()},
        "SESSION_COOKIE_SECURE": module.SESSION_COOKIE_SECURE,
        "CSRF_COOKIE_SECURE": module.CSRF_COOKIE_SECURE,
        "SCREENS_DIR": module.SCREENS_DIR,
    }


def as_on_main() -> dict[str, object]:
    """What `main` has for the six, in the tests' environment, which holds
    the owner's password and so has both aliases."""
    return {
        "ALLOWED_HOSTS": LOCAL_HOSTS,
        "CSRF_TRUSTED_ORIGINS": [
            f"http://localhost:{os.environ.get('HA_WEB_PORT', '5173')}",
            "http://web:5173",
        ],
        "HOSTS": {"default": "db", "owner": "db"},
        "SESSION_COOKIE_SECURE": False,
        "CSRF_COOKIE_SECURE": False,
        "SCREENS_DIR": None,
    }


def refusal(name: str) -> str:
    """The message the settings stop with, which must name `name`."""
    with pytest.raises(ImproperlyConfigured) as caught:
        load_settings()
    message = str(caught.value)
    assert name in message
    return message


def test_settings_are_unchanged_without_the_new_variables(
    laptop: pytest.MonkeyPatch,
) -> None:
    """protects=the laptop's stack is configured as before;
    fails_when=any of the six settings differs with the variables unset;
    no_claim=the settings file is run afresh in the test's process; no
    server is started.
    """
    laptop.setenv("HA_DB_OWNER_PASSWORD", "owner-secret")
    module = load_settings()
    assert six_settings(module) == as_on_main()
    assert set(module.DATABASES) == {"default", "owner"}
    for name in PROXY_SETTINGS:
        assert not hasattr(module, name)


@pytest.mark.parametrize("name", FIVE)
def test_an_empty_variable_is_as_an_unset_one(
    laptop: pytest.MonkeyPatch, name: str
) -> None:
    """An empty value of any of the five variables changes no setting."""
    laptop.setenv("HA_DB_OWNER_PASSWORD", "owner-secret")
    laptop.setenv(name, "")
    assert six_settings(load_settings()) == as_on_main()


def test_public_hosts_origins_and_https(
    laptop: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """protects=a hosted copy accepts its own address and marks its cookies
    Secure;
    fails_when=a host or an origin is not added, a cookie is not Secure, or
    a bad value is accepted or echoed;
    no_claim=no request is made over HTTPS.
    """
    local_origins = as_on_main()["CSRF_TRUSTED_ORIGINS"]
    assert isinstance(local_origins, list)

    # A host and an origin are added after the local ones, each stripped,
    # an empty item skipped.
    laptop.setenv("HA_PUBLIC_HOSTS", " demo.example.com , ,healthcheck.railway.app,")
    laptop.setenv(
        "HA_PUBLIC_ORIGINS", " https://demo.example.com ,, http://demo.example.com:8080"
    )
    module = load_settings()
    assert module.ALLOWED_HOSTS == [
        *LOCAL_HOSTS,
        "demo.example.com",
        "healthcheck.railway.app",
    ]
    assert module.CSRF_TRUSTED_ORIGINS == [
        *local_origins,
        "https://demo.example.com",
        "http://demo.example.com:8080",
    ]
    # Neither turns the cookies on.
    assert module.SESSION_COOKIE_SECURE is False
    assert module.CSRF_COOKIE_SECURE is False

    laptop.setenv("HA_PUBLIC_HOSTS", ",healthcheck.railway.app")
    laptop.delenv("HA_PUBLIC_ORIGINS")
    module = load_settings()
    assert module.ALLOWED_HOSTS == [*LOCAL_HOSTS, "healthcheck.railway.app"]
    assert module.CSRF_TRUSTED_ORIGINS == local_origins
    laptop.delenv("HA_PUBLIC_HOSTS")

    # HA_HTTPS: 0 leaves the cookies off, and anything else is refused
    # below. 1 is shown in the tests that start from `hosted`.
    laptop.setenv("HA_HTTPS", "0")
    module = load_settings()
    assert module.SESSION_COOKIE_SECURE is False
    assert module.CSRF_COOKIE_SECURE is False
    assert module.ALLOWED_HOSTS == LOCAL_HOSTS
    laptop.delenv("HA_HTTPS")

    # HA_DB_HOST is the host of both aliases, and the port stays.
    laptop.setenv("HA_DB_OWNER_PASSWORD", "owner-secret")
    laptop.setenv("HA_DB_HOST", "db.internal.example")
    databases = load_settings().DATABASES
    assert {alias: db["HOST"] for alias, db in databases.items()} == {
        "default": "db.internal.example",
        "owner": "db.internal.example",
    }
    assert {db["PORT"] for db in databases.values()} == {"5432"}
    laptop.delenv("HA_DB_HOST")

    # HA_SCREENS_DIR becomes a Path. The folder need not exist.
    laptop.setenv("HA_SCREENS_DIR", str(tmp_path / "dist"))
    assert load_settings().SCREENS_DIR == tmp_path / "dist"
    laptop.delenv("HA_SCREENS_DIR")

    # A value that breaks its rule stops the settings, with an error that
    # names the variable and holds neither the value nor the item at fault.
    for name, value, at_fault in BAD_VALUES:
        laptop.setenv(name, value)
        message = refusal(name)
        assert value not in message, (name, value)
        assert at_fault not in message, (name, value)
        laptop.delenv(name)
    # The environment is as it was: the settings load again.
    assert load_settings().ALLOWED_HOSTS == LOCAL_HOSTS


def test_https_marks_the_cookies_and_leaves_the_local_names_out(
    hosted: pytest.MonkeyPatch,
) -> None:
    """Under `HA_HTTPS=1` both cookies are Secure, and the hosts and the
    origins are the given ones alone; with none given both lists are empty
    and the settings still load, as the release job's do."""
    module = load_settings()
    assert module.SESSION_COOKIE_SECURE is True
    assert module.CSRF_COOKIE_SECURE is True
    assert module.ALLOWED_HOSTS == []
    assert module.CSRF_TRUSTED_ORIGINS == []
    assert module.TESTING is False
    assert module.DEBUG is False
    for name in PROXY_SETTINGS:
        assert not hasattr(module, name)

    # The app at its first deploy: the health check's host, and no origin.
    hosted.setenv("HA_PUBLIC_HOSTS", "healthcheck.railway.app")
    hosted.setenv("HA_PUBLIC_ORIGINS", "")
    module = load_settings()
    assert module.ALLOWED_HOSTS == ["healthcheck.railway.app"]
    assert module.CSRF_TRUSTED_ORIGINS == []

    # The app with its address.
    hosted.setenv("HA_PUBLIC_HOSTS", "demo.example.com,healthcheck.railway.app")
    hosted.setenv("HA_PUBLIC_ORIGINS", "https://demo.example.com")
    module = load_settings()
    assert module.ALLOWED_HOSTS == ["demo.example.com", "healthcheck.railway.app"]
    assert module.CSRF_TRUSTED_ORIGINS == ["https://demo.example.com"]
    assert module.SESSION_COOKIE_SECURE is True
    assert module.CSRF_COOKIE_SECURE is True
    for name in PROXY_SETTINGS:
        assert not hasattr(module, name)


@pytest.mark.parametrize("name", SECRETS)
def test_hosted_copy_refuses_development_secrets(
    hosted: pytest.MonkeyPatch, name: str
) -> None:
    """protects=a copy on the internet cannot run on the secrets that are in
    git;
    fails_when=a `dev-only-` value is accepted under `HA_HTTPS=1`;
    no_claim=four variables; a weak value of another shape is not caught.
    """
    value = "dev-only-as-in-the-example-file"
    hosted.setenv(name, value)
    message = refusal(name)
    assert value not in message
    # Only the one that was put back is named.
    assert not any(other in message for other in SECRETS if other != name)

    # Without HA_HTTPS the same value is accepted, as on the laptop: unset,
    # empty and 0.
    for off in (None, "", "0"):
        if off is None:
            hosted.delenv("HA_HTTPS")
        else:
            hosted.setenv("HA_HTTPS", off)
        module = load_settings()
        assert module.SESSION_COOKIE_SECURE is False
        assert module.ALLOWED_HOSTS == LOCAL_HOSTS


def test_hosted_copy_refuses_a_model_key_and_the_testing_switch(
    hosted: pytest.MonkeyPatch,
) -> None:
    """Under `HA_HTTPS=1` a model key that is set and not empty, and
    `HA_TESTING=1`, each stop the settings; without it both are accepted."""
    key = "made-up-key-of-no-provider"
    hosted.setenv("ANTHROPIC_API_KEY", key)
    assert key not in refusal("ANTHROPIC_API_KEY")
    # An empty key is no key.
    hosted.setenv("ANTHROPIC_API_KEY", "")
    assert load_settings().SESSION_COOKIE_SECURE is True
    hosted.delenv("ANTHROPIC_API_KEY")

    hosted.setenv("HA_TESTING", "1")
    refusal("HA_TESTING")
    # Only 1 is the switch.
    hosted.setenv("HA_TESTING", "0")
    assert load_settings().TESTING is False

    hosted.setenv("HA_TESTING", "1")
    hosted.setenv("ANTHROPIC_API_KEY", key)
    hosted.setenv("HA_HTTPS", "0")
    module = load_settings()
    assert module.TESTING is True
    assert module.SESSION_COOKIE_SECURE is False


def test_hosted_copy_refuses_a_braintrust_key(hosted: pytest.MonkeyPatch) -> None:
    """protects=a copy on the internet holds no key that sends an eval's
    calls to be read elsewhere;
    fails_when=under `HA_HTTPS=1` a Braintrust key that is set and not empty
    is accepted, the message repeats the key or does not name its variable,
    an empty key is taken for one, or the key is refused on the laptop;
    no_claim=the settings file is run afresh in the test's process; what a
    host is given is not looked at. (T1-9)
    """
    key = "made-up-braintrust-key-of-no-account"
    hosted.setenv("BRAINTRUST_API_KEY", key)
    message = refusal("BRAINTRUST_API_KEY")
    assert key not in message
    # In the model key's words, and naming no other variable of a key.
    assert message == (
        "BRAINTRUST_API_KEY is set; HA_HTTPS=1 refuses it, since no key goes on a host"
    )
    assert "ANTHROPIC_API_KEY" not in message
    # An empty key is no key.
    hosted.setenv("BRAINTRUST_API_KEY", "")
    assert load_settings().SESSION_COOKIE_SECURE is True
    hosted.delenv("BRAINTRUST_API_KEY")
    assert load_settings().SESSION_COOKIE_SECURE is True

    # Without HA_HTTPS the key is accepted, as on the laptop: unset, empty
    # and 0.
    hosted.setenv("BRAINTRUST_API_KEY", key)
    for off in (None, "", "0"):
        if off is None:
            hosted.delenv("HA_HTTPS")
        else:
            hosted.setenv("HA_HTTPS", off)
        assert load_settings().SESSION_COOKIE_SECURE is False

    # The project's name is a setting, read from its variable; unset and
    # empty are no name, and a name is no key: a host may hold one.
    hosted.delenv("HA_BRAINTRUST_PROJECT", raising=False)
    assert load_settings().BRAINTRUST_PROJECT == ""
    hosted.setenv("HA_BRAINTRUST_PROJECT", "")
    assert load_settings().BRAINTRUST_PROJECT == ""
    hosted.setenv("HA_BRAINTRUST_PROJECT", "a-made-up-project")
    assert load_settings().BRAINTRUST_PROJECT == "a-made-up-project"
    hosted.delenv("BRAINTRUST_API_KEY")
    hosted.setenv("HA_HTTPS", "1")
    assert load_settings().BRAINTRUST_PROJECT == "a-made-up-project"


def test_the_architectural_stand_in_is_on_unless_it_is_switched_off(
    laptop: pytest.MonkeyPatch,
) -> None:
    """protects="Which way it runs" of m4-8: the stand-in reads an owner's
    request where HA_ARCHITECTURAL_STAND_IN is unset, empty or 1, and only 0
    switches it off;
    fails_when=another value is taken for one of them, or the error repeats
    it;
    no_claim=what is read is server/architectural/tests/.
    """
    laptop.delenv("HA_ARCHITECTURAL_STAND_IN", raising=False)
    assert load_settings().ARCHITECTURAL_STAND_IN is True
    for value, expected in (("", True), ("1", True), ("0", False)):
        laptop.setenv("HA_ARCHITECTURAL_STAND_IN", value)
        assert load_settings().ARCHITECTURAL_STAND_IN is expected, value
    for value in ("no", "false", " 0"):
        laptop.setenv("HA_ARCHITECTURAL_STAND_IN", value)
        with pytest.raises(ImproperlyConfigured) as refused:
            load_settings()
        assert "HA_ARCHITECTURAL_STAND_IN" in str(refused.value)
        assert repr(value) not in str(refused.value)


def test_hosted_copy_refuses_an_architectural_agent_with_no_stand_in(
    hosted: pytest.MonkeyPatch,
) -> None:
    """protects="Which way it runs" of m4-8: a hosted copy runs no worker, so
    HA_HTTPS=1 refuses HA_ARCHITECTURAL_STAND_IN=0;
    fails_when=the settings load, or refuse the stand-in where it is on;
    no_claim=nothing of build 2's runner.
    """
    assert load_settings().ARCHITECTURAL_STAND_IN is True
    hosted.setenv("HA_ARCHITECTURAL_STAND_IN", "0")
    with pytest.raises(ImproperlyConfigured, match="HA_ARCHITECTURAL_STAND_IN is 0"):
        load_settings()
    hosted.setenv("HA_HTTPS", "0")
    assert load_settings().ARCHITECTURAL_STAND_IN is False


def test_a_document_is_taken_from_a_person_only_where_the_switch_is_1(
    laptop: pytest.MonkeyPatch,
) -> None:
    """protects=decision 1 of docs/specs/m5-1-association-onboarding.md: a
    person records a document only on a copy that says so;
    fails_when=HA_DOCUMENT_ENTRY unset, empty or anything but 1 switches it
    on, or 1 does not;
    no_claim=what the switch keeps out is server/onboarding/tests/'s.
    """
    laptop.delenv("HA_DOCUMENT_ENTRY", raising=False)
    assert load_settings().DOCUMENT_ENTRY is False
    for value in ("", "0", "true", "yes", " 1", "1 ", "2"):
        laptop.setenv("HA_DOCUMENT_ENTRY", value)
        assert load_settings().DOCUMENT_ENTRY is False, repr(value)
    laptop.setenv("HA_DOCUMENT_ENTRY", "1")
    assert load_settings().DOCUMENT_ENTRY is True


def test_hosted_copy_refuses_to_take_in_a_document(
    hosted: pytest.MonkeyPatch,
) -> None:
    """protects=decision 1: a visitor of the hosted demo pastes no document,
    which could be a real association's;
    fails_when=the settings load with HA_HTTPS=1 and HA_DOCUMENT_ENTRY=1, or
    refuse the switch where it is off or on the laptop;
    no_claim=that the production stack is never handed the switch is
    scripts/check_prod.sh's.
    """
    assert load_settings().DOCUMENT_ENTRY is False
    hosted.setenv("HA_DOCUMENT_ENTRY", "1")
    with pytest.raises(ImproperlyConfigured, match="HA_DOCUMENT_ENTRY is 1"):
        load_settings()
    hosted.setenv("HA_HTTPS", "0")
    assert load_settings().DOCUMENT_ENTRY is True


def test_the_onboarding_stand_in_is_on_unless_it_is_switched_off(
    laptop: pytest.MonkeyPatch,
) -> None:
    """protects="Which way it runs" of m5-1: the stand-in reads an
    association's documents where HA_ONBOARDING_STAND_IN is unset, empty or
    1, and only 0 switches it off;
    fails_when=another value is taken for one of them, or the error repeats
    it;
    no_claim=what is read is server/onboarding/tests/'s.
    """
    laptop.delenv("HA_ONBOARDING_STAND_IN", raising=False)
    assert load_settings().ONBOARDING_STAND_IN is True
    for value, expected in (("", True), ("1", True), ("0", False)):
        laptop.setenv("HA_ONBOARDING_STAND_IN", value)
        assert load_settings().ONBOARDING_STAND_IN is expected, value
    for value in ("no", "false", " 0"):
        laptop.setenv("HA_ONBOARDING_STAND_IN", value)
        with pytest.raises(ImproperlyConfigured) as refused:
            load_settings()
        assert "HA_ONBOARDING_STAND_IN" in str(refused.value)
        assert repr(value) not in str(refused.value)


def test_hosted_copy_refuses_an_onboarding_agent_with_no_stand_in(
    hosted: pytest.MonkeyPatch,
) -> None:
    """protects="Which way it runs" of m5-1: a hosted copy runs no worker, so
    HA_HTTPS=1 refuses HA_ONBOARDING_STAND_IN=0;
    fails_when=the settings load, or refuse the stand-in where it is on;
    no_claim=nothing of the third build's runner.
    """
    assert load_settings().ONBOARDING_STAND_IN is True
    hosted.setenv("HA_ONBOARDING_STAND_IN", "0")
    with pytest.raises(ImproperlyConfigured, match="HA_ONBOARDING_STAND_IN is 0"):
        load_settings()
    hosted.setenv("HA_HTTPS", "0")
    assert load_settings().ONBOARDING_STAND_IN is False

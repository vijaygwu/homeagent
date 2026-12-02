"""Settings read the environment the way the Compose services rely on."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

import homeagent.settings


def load_settings() -> ModuleType:
    """Execute settings.py afresh against the current environment."""
    path = Path(homeagent.settings.__file__)
    spec = importlib.util.spec_from_file_location("settings_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_owner_password_not_in_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """protects=the running server cannot act as the owner;
    fails_when=the `owner` alias exists without the variable;
    no_claim=checks settings, not the Compose file; C1-2 covers that by command.
    """
    monkeypatch.delenv("HA_DB_OWNER_PASSWORD", raising=False)
    assert set(load_settings().DATABASES) == {"default"}

    monkeypatch.setenv("HA_DB_OWNER_PASSWORD", "")
    assert set(load_settings().DATABASES) == {"default"}


def test_owner_alias_defined_with_password(monkeypatch: pytest.MonkeyPatch) -> None:
    """With the owner password set, the owner alias uses the owner role."""
    monkeypatch.setenv("HA_DB_OWNER_PASSWORD", "owner-secret")
    databases = load_settings().DATABASES
    assert set(databases) == {"default", "owner"}
    owner = databases["owner"]
    assert owner["USER"] == "homeagent_owner"
    assert owner["PASSWORD"] == "owner-secret"
    assert owner["ATOMIC_REQUESTS"] is False
    assert owner["HOST"] == databases["default"]["HOST"] == "db"
    assert owner["NAME"] == databases["default"]["NAME"]


def test_default_database_is_app_role(monkeypatch: pytest.MonkeyPatch) -> None:
    """The default alias is the app role, with a transaction around each view."""
    monkeypatch.setenv("HA_DB_APP_PASSWORD", "app-secret")
    monkeypatch.delenv("HA_DB_NAME", raising=False)
    module = load_settings()
    default = module.DATABASES["default"]
    assert default["USER"] == "homeagent_app"
    assert default["PASSWORD"] == "app-secret"
    assert default["NAME"] == "homeagent"
    assert default["ATOMIC_REQUESTS"] is True
    # A top-level ATOMIC_REQUESTS is ignored by Django, so none may stand in.
    assert not hasattr(module, "ATOMIC_REQUESTS")

    monkeypatch.setenv("HA_DB_NAME", "homeagent_test")
    assert load_settings().DATABASES["default"]["NAME"] == "homeagent_test"


def test_testing_flag_follows_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """TESTING is true only when HA_TESTING is exactly 1; DEBUG is never on."""
    monkeypatch.delenv("HA_TESTING", raising=False)
    module = load_settings()
    assert module.TESTING is False
    assert module.DEBUG is False

    monkeypatch.setenv("HA_TESTING", "1")
    module = load_settings()
    assert module.TESTING is True
    assert module.DEBUG is False


def test_no_axes_middleware_and_no_admin() -> None:
    """Lockout is answered by the view, and the Django admin is not enabled."""
    module = load_settings()
    assert not any("axes" in entry for entry in module.MIDDLEWARE)
    assert "django.contrib.admin" not in module.INSTALLED_APPS
    assert module.AUTHENTICATION_BACKENDS == [
        "axes.backends.AxesStandaloneBackend",
        "accounts.backends.StaffBackend",
        "portal.backends.PortalBackend",
        "vendorportal.backends.VendorBackend",
    ]
    assert module.PASSWORD_HASHERS[0].endswith("Argon2PasswordHasher")

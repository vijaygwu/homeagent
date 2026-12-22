"""The switch that lets a person add and withdraw a photograph
(docs/specs/m4-7-1-inspections.md, "Where the bytes travel" and the
settings' half of acceptance criterion 8): `PHOTOGRAPH_UPLOADS` is true
only where `HA_PHOTOGRAPH_UPLOADS` is `1`, and under `HA_HTTPS=1` the
settings refuse to start with it set, as they refuse a model key.

Each case runs settings.py afresh under the environment it names. The
tests run in `tools`, whose environment holds `HA_TESTING=1`, the four
secrets of `.env`, which begin `dev-only-`, and the switch itself: so
`laptop` takes the switch and the five variables of a hosted copy out,
and `hosted` then gives the four secrets values of its own and takes the
testing switch and the two keys out. Both are this file's own, written
after `load_settings` and `hosted` of homeagent/tests/test_settings.py.
No test here needs the database.
"""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from django.core.exceptions import ImproperlyConfigured

import homeagent.settings

SWITCH = "HA_PHOTOGRAPH_UPLOADS"
# The five variables of a hosted copy.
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
    """The tests' own environment with the switch and the five variables
    of a hosted copy unset."""
    monkeypatch.delenv(SWITCH, raising=False)
    for name in FIVE:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.fixture
def hosted(laptop: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """An environment the settings load under with `HA_HTTPS=1`: the four
    secrets have values of the test's own, which do not begin `dev-only-`,
    and neither the testing switch nor a model key nor a Braintrust key
    nor the switch of this file nor the one that takes in a document is set."""
    for name in SECRETS:
        laptop.setenv(name, f"made-up-for-this-test-{name.lower()}")
    laptop.delenv("HA_TESTING", raising=False)
    laptop.delenv("ANTHROPIC_API_KEY", raising=False)
    laptop.delenv("BRAINTRUST_API_KEY", raising=False)
    laptop.delenv("HA_DOCUMENT_ENTRY", raising=False)
    laptop.setenv("HA_HTTPS", "1")
    return laptop


def test_the_switch_is_off_where_the_variable_is_unset(
    laptop: pytest.MonkeyPatch,
) -> None:
    """protects=criterion 8 and inspection rule 5: a copy takes in no
    photograph from a person unless it is told to: with
    `HA_PHOTOGRAPH_UPLOADS` unset the setting is false;
    fails_when=`PHOTOGRAPH_UPLOADS` is anything but False where the
    variable is not in the environment, with `HA_HTTPS` unset and with it
    `0`;
    no_claim=the settings file is run afresh in the test's process; no
    server is started.
    """
    assert load_settings().PHOTOGRAPH_UPLOADS is False
    laptop.setenv("HA_HTTPS", "0")
    assert load_settings().PHOTOGRAPH_UPLOADS is False


def test_the_switch_is_on_where_the_variable_is_1(laptop: pytest.MonkeyPatch) -> None:
    """protects=criterion 8: the laptop's stack, which sets
    `HA_PHOTOGRAPH_UPLOADS=1`, lets a person add a picture the world drew,
    so that the form is exercised;
    fails_when=`PHOTOGRAPH_UPLOADS` is anything but True where the
    variable is `1`, with `HA_HTTPS` unset and with it `0`;
    no_claim=that `.env.example` and the Compose file set and pass the
    variable is not read here.
    """
    laptop.setenv(SWITCH, "1")
    assert load_settings().PHOTOGRAPH_UPLOADS is True
    laptop.setenv("HA_HTTPS", "0")
    assert load_settings().PHOTOGRAPH_UPLOADS is True


@pytest.mark.parametrize(
    "value", ["", "0", "true", "True", "yes", "on", " 1", "1 ", "01", "11", "2"]
)
def test_the_switch_is_on_for_no_other_value(
    laptop: pytest.MonkeyPatch, value: str
) -> None:
    """protects=the setting is true only where the variable is `1`: a
    value somebody meant as off, or mistyped, never opens the form;
    fails_when=`PHOTOGRAPH_UPLOADS` is anything but False for an empty
    value, `0`, a word, a `1` with a space beside it or with another digit
    beside it, or another number, or the settings refuse to load for one;
    no_claim=eleven values.
    """
    laptop.setenv(SWITCH, value)
    assert load_settings().PHOTOGRAPH_UPLOADS is False


def test_a_hosted_copy_refuses_to_start_with_the_switch_on(
    hosted: pytest.MonkeyPatch,
) -> None:
    """protects=criterion 8, inspection rule 5 and hosting rule 1: a copy
    on a public address can never take in a photograph from a visitor:
    under `HA_HTTPS=1` the settings refuse to start with
    `HA_PHOTOGRAPH_UPLOADS=1`, as they refuse a model key;
    fails_when=the settings load under `HA_HTTPS=1` with the variable
    `1`; the error they stop with does not name the variable; or they do
    not load under `HA_HTTPS=1` with the variable unset, empty or `0`, or
    then give anything but False, so that the refusal would be of
    something else;
    no_claim=the environment is a test's, with secrets made up for it; the
    production image's own environment is `make check-prod`'s.
    """
    assert load_settings().PHOTOGRAPH_UPLOADS is False
    for off in ("", "0"):
        hosted.setenv(SWITCH, off)
        assert load_settings().PHOTOGRAPH_UPLOADS is False

    hosted.setenv(SWITCH, "1")
    with pytest.raises(ImproperlyConfigured) as caught:
        load_settings()
    assert SWITCH in str(caught.value)

    # The switch alone was in the way: without it the settings load again.
    hosted.delenv(SWITCH)
    assert load_settings().PHOTOGRAPH_UPLOADS is False

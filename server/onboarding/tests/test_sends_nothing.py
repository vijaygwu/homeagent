"""Onboarding sends nothing and asks no model
(docs/specs/m5-1-association-onboarding.md, "Which way it runs"). What reads
an association's documents inside the press is the stand-in, which is code.

Most of this file reads the code on its syntax tree and needs no database. It
is written from `architectural/tests/test_sends_nothing.py`, as this app's
own. It reads imports and follows none. The last two tests press Read the
documents and are rolled back.
"""

import ast
import socket
from pathlib import Path
from typing import Any, NoReturn

import pytest

import agents
import onboarding
from actions.tests.world import World
from onboarding.models import SheetReading, SheetRequest
from onboarding.tests.support import asked, new_commons, reading_of

APP = Path(onboarding.__file__).parent
AGENTS = Path(agents.__file__).parent

# What a file would import to send something out of the process, or to
# ask a model: by the first name of the module.
SENDS = frozenset(
    {
        "anthropic",
        "braintrust",
        "smtplib",
        "imaplib",
        "poplib",
        "ftplib",
        "socket",
        "ssl",
        "http",
        "urllib",
        "urllib3",
        "requests",
        "httpx",
        "httpx2",
        "aiohttp",
        "websockets",
        "subprocess",
        "asyncio",
    }
)
# `agents.model` imports two clients, so what is taken from it is written out
# name by name. Of the others whole modules are allowed.
MODEL = "agents.model"
STAND_INS_NAME = "STAND_IN_MODEL"
THE_APP_TAKES = frozenset(
    {
        "agents.papers",
        "agents.quoting",
        "agents.silence",
        "agents.onboarding",
        "agents.onboarding_stand_in",
        f"{MODEL}.{STAND_INS_NAME}",
    }
)
# The runner asks the reader it is handed, and takes of the model's module
# the ways a call can fail, and no client.
THE_AGENT_TAKES = {
    "onboarding.py": frozenset(
        {
            "agents.papers",
            "agents.quoting",
            "agents.invoice",
            "agents.owner_reply",
            "agents.owner_reply_model",
            f"{MODEL}.{STAND_INS_NAME}",
            f"{MODEL}.ModelNoAnswer",
            f"{MODEL}.ModelRejected",
            f"{MODEL}.ModelRetryable",
        }
    ),
    "onboarding_stand_in.py": frozenset(
        {
            "agents.onboarding",
            "agents.quoting",
            f"{MODEL}.{STAND_INS_NAME}",
        }
    ),
}

# The files of the app that are neither a test nor a migration, written
# out: a file that is added is read against this test by whoever adds it.
FILES = (
    "__init__.py",
    "api.py",
    "apps.py",
    "commands/__init__.py",
    "commands/log_sheet_reading.py",
    "commands/record_association_rules.py",
    "commands/request_sheet_reading.py",
    "models.py",
    "reading_at_once.py",
    "reading_log.py",
    "rules.py",
    "sheet.py",
    "sheet_api.py",
    "splitting.py",
    "standing.py",
)


def _files() -> list[Path]:
    """Every file of the app that is neither a test nor a migration."""
    return sorted(
        path
        for path in APP.rglob("*.py")
        if "tests" not in path.parts and "migrations" not in path.parts
    )


def _taken(source: str) -> set[str]:
    """What a file imports, each by its whole name. Of the agents' modules it
    is the module, but of the model's, and of the package itself, each name
    that is taken."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None, "a relative import"
            if node.module.startswith("agents.") and node.module != MODEL:
                found.add(node.module)
            else:
                found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def _breaks(source: str, may_take: frozenset[str]) -> set[str]:
    """What a file imports that sends, or asks a model, or is of the agents
    and not among what it may take."""
    return {
        name
        for name in _taken(source)
        if name.split(".")[0] in SENDS
        or f"{name}.".startswith("django.core.mail.")
        or (name.split(".")[0] == "agents" and name not in may_take)
    }


def test_no_file_of_the_app_imports_what_sends() -> None:
    """protects="Which way it runs": no file imports a client of a model, of
    email or of any outside service;
    fails_when=one imports a module of those written out here, or of the
    agents another than those the app may take, or another name of the
    model's module than the stand-in's; or the app gains or loses a file and
    the list here is not brought to it;
    no_claim=imports are read and none is followed.
    """
    files = _files()
    assert [str(path.relative_to(APP)) for path in files] == sorted(FILES)
    for path in files:
        assert _breaks(path.read_text(), THE_APP_TAKES) == set(), path.name


def test_the_agent_and_its_stand_in_import_no_client() -> None:
    """protects="Which way it runs": the runner and the stand-in take of the
    model's module a name and three ways to fail, and no client;
    fails_when=either imports anything else of it, a module that sends, or
    another module of the agents than those written out;
    no_claim=imports are read and none is followed: two of the modules the
    agent takes import the model's module for agents of their own.
    """
    for name, may_take in THE_AGENT_TAKES.items():
        source = (AGENTS / name).read_text()
        assert _breaks(source, may_take) == set(), name
        # Written out exactly: what is no longer taken leaves the list.
        assert {one for one in _taken(source) if one.startswith("agents.")} == may_take


@pytest.mark.parametrize(
    "line",
    [
        "import httpx2",
        "from anthropic import Anthropic",
        "import socket",
        "from urllib.request import urlopen",
        "from django.core.mail import send_mail",
        "from django.core import mail",
        "from agents import model",
        "import agents.model",
        "from agents.model import call_model",
        "from agents.model import STAND_IN_MODEL, call_model",
        "from agents.owner_reply_model import OwnerReplyReader",
    ],
)
def test_an_import_that_sends_is_seen(line: str) -> None:
    """protects=the two tests above see what they look for, in each form an
    import is written in and inside a function;
    fails_when=one of these lines passes in a file of the app;
    no_claim=these lines are made up, and no such name need be there.
    """
    assert _breaks(line, THE_APP_TAKES)
    assert _breaks(f"def later() -> None:\n    {line}\n", THE_APP_TAKES)


def test_only_its_commands_are_imported_by_name() -> None:
    """protects=the tests above read every import the app makes: the only
    modules it imports by a name worked out when it runs are its commands;
    fails_when=another file calls `import_module` or `__import__`;
    no_claim=the calls' arguments are read as text of the source.
    """
    calls = {
        str(path.relative_to(APP)): ast.unparse(node)
        for path in _files()
        for node in ast.walk(ast.parse(path.read_text()))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in ("import_module", "__import__")
    }
    assert calls == {
        "apps.py": "import_module('onboarding.commands')",
        "commands/__init__.py": "import_module(f'{__name__}.{_module}')",
    }


@pytest.fixture
def no_socket(monkeypatch: pytest.MonkeyPatch) -> list[Any]:
    """Every connection Python's own sockets are asked for, each of which
    fails. The database's connection is open by then, and is libpq's."""
    asked_for: list[Any] = []

    def refuse(_socket: socket.socket, address: Any) -> NoReturn:
        asked_for.append(address)
        raise OSError("this test lets nothing out")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    return asked_for


@pytest.mark.django_db
def test_a_press_reads_with_no_connection_out(
    world: World, no_socket: list[Any]
) -> None:
    """protects="Which way it runs": the press is answered by code, in the
    process, and nothing is sent;
    fails_when=a connection is asked for, or the documents are not read
    without one;
    no_claim=a connection that is not made by Python's sockets is not seen.
    """
    commons = new_commons(world.admin)
    reading = reading_of(asked(world.actors["manager"], commons.association_id))
    assert (reading.outcome, reading.disposition) == ("read", "usable")
    assert no_socket == []


@pytest.mark.django_db
def test_with_the_stand_in_off_nothing_is_asked_to_read(
    world: World, settings: Any, monkeypatch: pytest.MonkeyPatch, no_socket: list[Any]
) -> None:
    """protects="Which way it runs": until the third build no reader is there
    but the stand-in, so with it off the request is stored and waits;
    fails_when=a reader is made or the runner is started, a reading is
    stored, or a connection is asked for;
    no_claim=the third build's worker is not there to be looked at.
    """

    def never(*_args: Any, **_named: Any) -> NoReturn:
        raise AssertionError("something was asked to read")

    monkeypatch.setattr("onboarding.reading_at_once.StandInSheetReader", never)
    monkeypatch.setattr("onboarding.reading_at_once.read_sheets", never)
    monkeypatch.setattr("onboarding.reading_at_once.record_failure", never)
    settings.ONBOARDING_STAND_IN = False
    commons = new_commons(world.admin)
    request_id = asked(world.actors["manager"], commons.association_id)
    assert SheetRequest.objects.get().id == request_id
    assert not SheetReading.objects.exists()
    assert no_socket == []

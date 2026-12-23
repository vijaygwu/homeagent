"""The code of architectural requests sends nothing and asks no model
(criterion 24 of docs/specs/m2-3-architectural-requests.md). What reads a
request for its owner while they wait is the stand-in, which is code
(docs/specs/m4-8-architectural-request-agent.md, "Which way it runs").

This file reads the code on its syntax tree and needs no database. It is
written from `vendorportal/tests/test_sends_nothing.py`, as this app's own.
It reads imports and follows none.
"""

import ast
from pathlib import Path

import architectural

APP = Path(architectural.__file__).parent

# What a file would import to send something out of the process, or to
# ask a model: by the first name of the module, and of this project's own
# modules by their whole name.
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
        "aiohttp",
        "websockets",
        "subprocess",
        "asyncio",
    }
)
SENDS_OF_THIS_PROJECT = ("django.core.mail", "agents")
# What the app takes of the agents: the module that reads an association's
# documents, the rule of a quotation, the one that holds what silence means to
# its sentence, which imports no model client, and, for the reading inside the
# request, the runner's code and the stand-in for its model. By none of them
# is anything sent, and no model is asked: a runner asks the reader it is
# handed, and the one the app hands it is the stand-in.
READS_THE_DOCUMENTS = [
    ("api.py", "agents", ("papers",)),
    ("api.py", "agents.silence_held", ("held_meaning",)),
    ("commands/decide_architectural_request.py", "agents", ("papers",)),
    ("commands/log_architectural_reading.py", "agents", ("papers",)),
    ("commands/log_architectural_reading.py", "agents.quoting", ("stands_in",)),
    (
        "commands/log_architectural_reading.py",
        "agents.silence_held",
        ("held_meaning",),
    ),
    ("reading_at_once.py", "agents.architectural_request", ("read_requests",)),
    (
        "reading_at_once.py",
        "agents.architectural_request_stand_in",
        ("StandInRequestReader",),
    ),
]

# The files of the app that are neither a test nor a migration, written
# out: a file that is added is read against this test by whoever adds it.
FILES = (
    "__init__.py",
    "api.py",
    "apps.py",
    "commands/__init__.py",
    "commands/decide_architectural_request.py",
    "commands/log_architectural_reading.py",
    "commands/record_architectural_decide_by_day.py",
    "commands/submit_architectural_request.py",
    "due.py",
    "models.py",
    "reading_at_once.py",
    "reading_log.py",
    "status.py",
    "submitting.py",
)


def _files() -> list[Path]:
    """Every file of the app that is neither a test nor a migration."""
    return sorted(
        path
        for path in APP.rglob("*.py")
        if "tests" not in path.parts and "migrations" not in path.parts
    )


def _imports(tree: ast.AST) -> list[tuple[str, tuple[str, ...]]]:
    """Every import of a file: the module, and the names taken from it."""
    found: list[tuple[str, tuple[str, ...]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(alias.name, ()) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.append((node.module, tuple(alias.name for alias in node.names)))
    return found


def _sends(module: str, names: tuple[str, ...]) -> bool:
    """Whether an import is of something that sends, or asks a model."""
    return any(
        name.split(".")[0] in SENDS
        or any(
            name == sender or name.startswith(f"{sender}.")
            for sender in SENDS_OF_THIS_PROJECT
        )
        for name in (module, *(f"{module}.{taken}" for taken in names))
    )


def test_no_file_of_the_app_imports_what_sends() -> None:
    """protects=criterion 24: no file imports a client of a model, of email
    or of any outside service;
    fails_when=one imports a module of those written out here but those of
    `READS_THE_DOCUMENTS`, or the app gains or loses a file and the list here is
    not brought to it;
    no_claim=imports are read and none is followed.
    """
    files = _files()
    assert [str(path.relative_to(APP)) for path in files] == sorted(FILES)
    assert [
        (str(path.relative_to(APP)), module, names)
        for path in files
        for module, names in _imports(ast.parse(path.read_text()))
        if _sends(module, names)
    ] == READS_THE_DOCUMENTS


def test_only_its_commands_are_imported_by_name() -> None:
    """protects=the test above reads every import the app makes: the only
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
        "apps.py": "import_module('architectural.commands')",
        "commands/__init__.py": "import_module(f'{__name__}.{_module}')",
    }

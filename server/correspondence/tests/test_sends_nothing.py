"""The code of owners' emails sends nothing: no file of the app imports
what could send an email's text to a model or to another service, or send
a letter to anyone (docs/specs/m4-2-1-owner-emails.md: "An email's text,
its subject and what its sender calls themself are data: stored, sent to
no model and to no other service"; "the product sends nothing").

The one thing the app takes from the model client's module is
`sender_address`, the function that takes the address out of a sender's
line, in `sender.py` alone. This file reads the code on its syntax tree
and needs no database. Which files of the server name the model of an
owner's email at all is test_files.py's.
"""

import ast
from pathlib import Path

import correspondence

APP = Path(correspondence.__file__).parent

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
SENDS_OF_THIS_PROJECT = (
    # Django's own way to send an email.
    "django.core.mail",
    # The agents' runners, their model modules, their spend and their
    # traces: each asks a model or sends what one was asked.
    "agents.invoice",
    "agents.questionnaire",
    "agents.questionnaire_model",
    "agents.report",
    "agents.report_model",
    "agents.close",
    "agents.inspection",
    "agents.inspection_model",
    # The Owner reply agent's, which is sent an owner's email: no file of
    # this app imports its runner, its model module or its eval.
    "agents.owner_reply",
    "agents.owner_reply_model",
    "agents.owner_reply_eval",
    "agents.evalrun",
    "agents.spend",
    "agents.tracing",
)
# The model client's module, of which the app takes one function.
MODEL_CLIENT = "agents.model"
THE_ONE_FUNCTION = "sender_address"


def _files() -> list[Path]:
    """Every file of the app that is neither a test nor a migration."""
    return sorted(
        path
        for path in APP.rglob("*.py")
        if "tests" not in path.parts and "migrations" not in path.parts
    )


def _imports(tree: ast.AST) -> list[tuple[str, tuple[str, ...]]]:
    """Every import of a file: the module, and the names taken from it,
    none for a plain `import`."""
    found: list[tuple[str, tuple[str, ...]]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(alias.name, ()) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            found.append((node.module, tuple(alias.name for alias in node.names)))
    return found


def _sends(module: str, names: tuple[str, ...]) -> bool:
    """Whether an import is of something that sends, or asks a model: the
    module itself, or a name taken from a package, as `from agents import
    tracing` takes one."""
    whole = [module, *(f"{module}.{name}" for name in names)]
    return any(
        name.split(".")[0] in SENDS
        or any(
            name == sender or name.startswith(f"{sender}.")
            for sender in SENDS_OF_THIS_PROJECT
        )
        for name in whole
    )


def test_no_file_of_the_app_imports_what_sends() -> None:
    """protects=what must hold whatever else: an email's text, its subject
    and its sender's line are sent to no model and to no other service,
    and the product sends nothing: a finalized reply is a letter a person
    sends by their own means;
    fails_when=a file of the app that is no test and no migration imports
    a module that sends something out of the process or asks a model, of
    those written out here, as `anthropic`, `smtplib`, `requests`,
    `django.core.mail` or a runner of the agents would; a file imports the
    model client's module for anything but `sender_address`, or a file
    other than `sender.py` imports it at all; calls `import_module` or
    `__import__` with a name that is not written out in the file; or the
    app has fewer files than the ones this piece wrote;
    no_claim=the imports are read on the syntax tree and no code is run:
    what a module the app does import sends is not followed, so a helper
    of another app that came to send would not be seen here. The names
    are a list a person wrote, and a library that is not on it is not
    held. The loader of the world's file and the pages are not files of
    this app.
    """
    files = _files()
    assert len(files) >= 12, [str(path.relative_to(APP)) for path in files]
    takes_the_address: dict[str, tuple[str, ...]] = {}
    for path in files:
        name = str(path.relative_to(APP))
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for module, names in _imports(tree):
            assert not _sends(module, names), (name, module, names)
            if module == MODEL_CLIENT:
                takes_the_address[name] = names
            # The module is not taken as a name of its package either.
            assert not (module == "agents" and "model" in names), name
        # A module is imported by a name written out, where a file imports
        # one by a call: the commands' package and the app's configuration
        # do, for the app's own commands.
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in ("import_module", "__import__")
            ):
                (argument,) = node.args
                written_out = isinstance(argument, ast.Constant) or (
                    isinstance(argument, ast.JoinedStr)
                    and name == "commands/__init__.py"
                )
                assert written_out, (name, ast.dump(argument))
    assert takes_the_address == {"sender.py": (THE_ONE_FUNCTION,)}

    # And the check sees what it looks for.
    probe = ast.parse(
        "import smtplib\n"
        "from django.core.mail import send_mail\n"
        "from agents import tracing\n"
        "from agents.model import complete\n"
        "import json\n"
    )
    assert [_sends(module, names) for module, names in _imports(probe)] == [
        True,
        True,
        True,
        False,
        False,
    ]

"""The code of the vendor's portal sends nothing and asks no model: no file
of the app imports what could send a link, an invoice's figures or anything
else out of the process (docs/specs/m3-5-a-vendors-own-view.md: "It calls
no model and moves no money", "the product sends nothing: the link is
handed over by a person").

This file reads the code on its syntax tree and needs no database. It is
written from `correspondence/tests/test_sends_nothing.py`, as this app's
own. It reads imports and follows none: whoever has the app call a helper
of another app reads that helper.
"""

import ast
from pathlib import Path

import vendorportal

APP = Path(vendorportal.__file__).parent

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
    # Every module of the agents: most ask a model, send what one was asked,
    # or are a runner's. The vendor's portal takes the two of READS_A_TABLE
    # and nothing else.
    "agents",
)
# The two imports of the agents there are, both for the staff's page of a
# submission, which names the email of a waiting proposal of the same invoice.
# The table of the codings says which email that is. The rule of
# `agents/checks.py` leaves out one whose answer is hidden until a person has
# checked it (docs/specs/a1-agent-track-record.md): that it has this vendor
# and this number is a part of that answer. Tables are read; nothing is sent
# and no model asked. `agents/checks.py` takes the agent's name from
# `agents/invoice.py`, so the code that asks a model is loaded with it.
# Loading it asks nothing, and the rule calls none of it.
READS_A_TABLE = [
    ("api.py", "agents", ("checks",)),
    ("api.py", "agents.models", ("InvoiceCoding",)),
]

# The files of the app that are neither a test nor a migration, written
# out: a file that is added is read against this test by whoever adds it.
FILES = (
    "__init__.py",
    "api.py",
    "apps.py",
    "auth.py",
    "backends.py",
    "commands/__init__.py",
    "commands/invite_vendor.py",
    "commands/return_vendor_submission.py",
    "commands/set_vendor_portal_access.py",
    "commands/submit_vendor_invoice.py",
    "invoices.py",
    "logins.py",
    "models.py",
    "submissions.py",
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
    module itself, or a name taken from a package, as `from django.core
    import mail` takes one."""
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
    """protects=what must hold whatever else: the product sends nothing,
    a sign-up link is handed over by a person, and nothing of the vendor's
    portal calls a model;
    fails_when=a file of the app that is no test and no migration imports
    a module that sends something out of the process or asks a model, of
    those written out here, as `smtplib`, `requests`, `django.core.mail`
    or anything of the agents but the one rule and the one table that
    `READS_A_TABLE` names;
    or the app gains or loses a file and the list here is not brought to
    it;
    no_claim=imports are read and none is followed: a helper of another
    app that the app calls is not read here. A module that sends and is
    not in the lists is not seen. `importlib` with a name worked out at
    run time is not seen either: the app's two uses of `import_module`
    name its own commands, which a second test holds.
    """
    files = _files()
    assert [str(path.relative_to(APP)) for path in files] == sorted(FILES)
    senders = [
        (str(path.relative_to(APP)), module, names)
        for path in files
        for module, names in _imports(ast.parse(path.read_text()))
        if _sends(module, names)
    ]
    assert senders == READS_A_TABLE


def test_the_app_imports_by_name_only_its_own_commands() -> None:
    """protects=the first test reads every import the app makes: the only
    modules the app imports by a name worked out when it runs are its own
    commands' package and its four commands;
    fails_when=a file of the app calls `import_module` or `__import__`
    anywhere but in `apps.py` and `commands/__init__.py`, or one of those
    two imports another name than the package's own;
    no_claim=the two calls' arguments are read as text of the source.
    """
    calls = {}
    for path in _files():
        tree = ast.parse(path.read_text())
        found = [
            ast.unparse(node)
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("import_module", "__import__")
        ]
        if found:
            calls[str(path.relative_to(APP))] = found
    assert calls == {
        "apps.py": ["import_module('vendorportal.commands')"],
        "commands/__init__.py": ["import_module(f'{__name__}.{_module}')"],
    }
    # The four names the second call is made with are the four commands'.
    source = (APP / "commands" / "__init__.py").read_text()
    (named,) = [
        ast.literal_eval(node.iter)
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.For)
    ]
    assert named == (
        "invite_vendor",
        "set_vendor_portal_access",
        "submit_vendor_invoice",
        "return_vendor_submission",
    )

"""Nothing is sent to anyone (R1-36): no module of who checked and what
was sent opens a connection to anything but the database. A record says
that a person gave a packet or sent a sheet; the product sends neither.
"""

import ast
from pathlib import Path

import signoffs

# What a module would import to send something, or to reach another
# machine.
SENDING_MODULES = frozenset(
    {"smtplib", "email", "socket", "urllib", "http", "requests", "httpx"}
)
# What a module would call to send an email through Django.
SENDING_CALLS = frozenset({"send_mail", "send_mass_mail", "EmailMessage"})


def _modules() -> list[Path]:
    """Every module under server/signoffs/, its tests among them, but for
    this one, which names what it looks for."""
    folder = Path(signoffs.__file__).parent
    return sorted(path for path in folder.rglob("*.py") if path != Path(__file__))


def test_no_module_of_the_app_sends_anything() -> None:
    """protects=the product sends nothing: a record is a person's word
    that they gave a packet or sent a sheet, and no code of the app reaches
    anyone;
    fails_when=a module under server/signoffs/ imports `smtplib`, `email`,
    `socket`, `urllib`, `http`, `requests` or `httpx`, or anything under
    one of them, or imports or names `send_mail`, `send_mass_mail` or
    `EmailMessage`;
    no_claim=the modules are read on their syntax trees; something sent
    through another app's module would not be seen, and neither would a
    module loaded by its name at run time.
    """
    paths = _modules()
    # The app's own modules, the four commands, the two seeds and the
    # migration among them.
    names = {str(path.relative_to(Path(signoffs.__file__).parent)) for path in paths}
    assert {
        "__init__.py",
        "apps.py",
        "models.py",
        "reading.py",
        "standing.py",
        "commands/__init__.py",
        "commands/record_answer_sheet_sent.py",
        "commands/record_packet_given.py",
        "commands/record_packet_ratified.py",
        "commands/review_bank_reconciliation.py",
        "management/commands/seed_packet_signoffs.py",
        "management/commands/seed_reconciliation_review.py",
        "migrations/0001_initial.py",
    } <= names
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            modules: list[str] = []
            imported: list[str] = []
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                modules = [node.module or ""]
                imported = [alias.name for alias in node.names]
            for module in modules:
                assert module.split(".")[0] not in SENDING_MODULES, (path.name, module)
                # Django's own module for sending email.
                assert not module.startswith("django.core.mail"), (path.name, module)
            for name in imported:
                assert name not in SENDING_CALLS, (path.name, name)
            if isinstance(node, ast.Name):
                assert node.id not in SENDING_CALLS, (path.name, node.id)
            if isinstance(node, ast.Attribute):
                assert node.attr not in SENDING_CALLS, (path.name, node.attr)

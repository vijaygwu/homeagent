"""The code of owners' emails reads no clock but the database's date, and
that through the portal's own module
(docs/specs/m4-2-1-owner-emails.md: "The rule reads today from the
database, as the portal does, and reads no other clock"; "Which day a
figure is of: the database's own day when the reply is finalized").

No test sets a clock, and on a day when a server's clock and the
database's date agree a reply reads the same whichever was asked. So this
file reads the code itself, on its syntax tree, and needs no database.
That exactly one statement asks the database its date for a reply is held
in test_figures.py; that the stored day is the database's, there too.
"""

import ast
from pathlib import Path

import correspondence

APP = Path(correspondence.__file__).parent
# The files of the app that a command or a reading runs. The models' and
# the migration's `Now()` is a column's default, which the database gives.
FILES = (
    "sender.py",
    "sheet.py",
    "letter.py",
    "rules.py",
    "status.py",
    "api.py",
    "drafting.py",
    "commands/__init__.py",
    "commands/receive_owner_email.py",
    "commands/finalize_owner_reply.py",
    "commands/set_owner_email_aside.py",
    "commands/log_owner_reply_draft.py",
)
# What a file would name to read a clock of the server's own, or to ask
# the database the time by itself.
CLOCK_NAMES = frozenset(
    {
        "today",
        "now",
        "utcnow",
        "time",
        "time_ns",
        "localtime",
        "localdate",
        "gmtime",
        "monotonic",
        "perf_counter",
        "fromtimestamp",
        "timezone",
        "Now",
        "TruncDate",
        "CurrentDate",
    }
)
# What the database's own words for a clock are, in a statement written
# out by hand. The portal's module writes them once; no file here does.
CLOCK_SQL = ("current_date", "current_time", "now()", "localtime", "clock_timestamp")


def _names(tree: ast.AST) -> set[str]:
    """Every name a file uses or imports: a plain name, an attribute, and
    the names of its imports."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.Import | ast.ImportFrom):
            for alias in node.names:
                names.add(alias.name.split(".")[-1])
                if alias.asname:
                    names.add(alias.asname)
    return names


def _texts(tree: ast.AST) -> list[str]:
    """Every text a file writes out that is no docstring: a statement
    written by hand is among them."""
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(
            node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
        )
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    return [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
    ]


def _reached_on(tree: ast.AST, module: str, name: str) -> int:
    """How many times a name is reached on a module, as `module.name`."""
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and node.attr == name
        and isinstance(node.value, ast.Name)
        and node.value.id == module
    )


def test_no_file_of_the_app_reads_a_clock_of_its_own() -> None:
    """protects=what must hold whatever else: a figure's day is the
    database's own date when the reply is finalized, and who owns a home
    today is asked of the database, as the portal asks it; no command and
    no reading of this piece reads another clock;
    fails_when=a file a command or a reading of the app runs names
    `today`, `now`, `time`, `timezone` or another of the names written out
    here, as `datetime.date.today()` in the place of the database's date
    would; writes a statement by hand that asks the database the time
    itself; the files that ask the database's date are others than
    `rules.py` and `api.py`, each once, through `portal/ownership.py`; or
    `sender.py` no longer reaches the portal's condition of today and its
    `units_owned_today` on that module;
    no_claim=the files are read on their syntax tree and no code is run:
    a clock reached through a name built at run time, or through another
    module's function, is not seen. The list of files is written out, and
    a file the app gains is not read until it is added here; a second
    assertion holds the list to the folder.
    """
    # The list is every file of the app that is neither its models, its
    # app's configuration, its migrations nor a test.
    found = sorted(
        str(path.relative_to(APP))
        for path in APP.rglob("*.py")
        if "tests" not in path.parts
        and "migrations" not in path.parts
        and path.name not in ("models.py", "apps.py")
        and str(path.relative_to(APP)) != "__init__.py"
    )
    assert found == sorted(FILES)

    asks_the_date: dict[str, int] = {}
    for name in FILES:
        source = (APP / name).read_text(encoding="utf-8")
        tree = ast.parse(source)
        assert _names(tree) & CLOCK_NAMES == set(), name
        for text in _texts(tree):
            lowered = text.lower()
            for words in CLOCK_SQL:
                assert words not in lowered, (name, words)
        asked = _reached_on(tree, "ownership", "database_date")
        if asked:
            asks_the_date[name] = asked
    # The date is asked where a reply is drafted and where a home's sheet
    # is read, once in each, and nowhere else.
    assert asks_the_date == {"rules.py": 1, "api.py": 1}

    sender = ast.parse((APP / "sender.py").read_text(encoding="utf-8"))
    assert _reached_on(sender, "ownership", "OWNS_TODAY_SQL") == 1
    assert _reached_on(sender, "ownership", "units_owned_today") == 1
    # And the names written out here are ones a clock would be read by.
    probe = ast.parse("import datetime\nday = datetime.date.today()\n")
    assert _names(probe) & CLOCK_NAMES == {"today"}

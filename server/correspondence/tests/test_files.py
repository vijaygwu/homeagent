"""The files of the server that name the model of an owner's email or its
table (criterion 20 of docs/specs/m4-2-1-owner-emails.md, and owner email
rule 7): an email's text is data that no code reads but to store it and
show it, so the files that can reach one are written out here, and a file
that comes to name the model or the table fails this test until it is
added.

The files are read as text. No test here asks the database.

What counts as naming, and what does not:

- The model: `OwnerEmail` as a word of its own, in any case, so that an
  import, an attribute, `get_model("correspondence", "OwnerEmail")`, the
  label `correspondence.owneremail` and a relation such as
  `owneremail_set` are all caught. `OwnerEmailHandling`,
  `OwnerEmailStatus` and the readings' schemas are other names.
- The table: `owner_email` as a word of its own where a statement names a
  table, after `FROM`, `JOIN`, `INTO`, `UPDATE`, `TABLE`, `TRUNCATE`,
  `ONLY`, `LOCK`, `COPY` or `REFERENCES`, quoted or not, with a schema or
  not; and as a model's `db_table`. `owner_email_handling` is another
  table.
- Not the text `"owner_email"` by itself, which is the kind of work, the
  kind of a thing and the name of the page, and names no table.
"""

import re
from pathlib import Path

import pytest

SERVER = Path(__file__).resolve().parents[2]

# The model's name, in any case, as a word of its own or before an
# underscore: not followed by a letter or a digit.
MODEL = re.compile(r"(?<![A-Za-z0-9_])owneremail(?![A-Za-z0-9])", re.IGNORECASE)
# The table's name where a statement names a table.
TABLE = re.compile(
    r"\b(?:from|join|into|update|table|truncate|only|lock|copy|references)\s+"
    r"(?:(?:if\s+(?:not\s+)?exists|only)\s+)?"
    r"(?:\"?public\"?\.)?\"?owner_email\"?(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
# The table's name as a model's.
DB_TABLE = re.compile(r"""db_table\s*=\s*["']owner_email["']""")

# The files of the server, outside its tests and its migrations, that name
# the model or the table today, written out.
NAMED = {
    # The app's own: the model, the four readings, what stops a reply, and
    # the three commands.
    "correspondence/models.py",
    "correspondence/api.py",
    "correspondence/rules.py",
    "correspondence/commands/receive_owner_email.py",
    "correspondence/commands/finalize_owner_reply.py",
    "correspondence/commands/set_owner_email_aside.py",
    # What the Owner reply agent made of an email
    # (docs/specs/m4-2-2-owner-reply-agent.md): what stands in the way of
    # a draft, which is handed an email and reads its id, and the command
    # that records a draft, which names the email as a reference. Neither
    # reads an email's text.
    "correspondence/drafting.py",
    "correspondence/commands/log_owner_reply_draft.py",
    # The Owner reply agent's runner: it reads an email's row to build the
    # request, and is the one place that sends an email's day, subject
    # and text to the model the agent is set to. It reads the text for
    # nothing else but to look, through `holds_a_tag`, for the ten tags of
    # the request's frame.
    "agents/owner_reply.py",
    # A run of the Owner reply agent on the Agents page: the email's
    # subject and its received day, for the run's subject and its trigger.
    # It reads no text of an email and no sender's line.
    "agents/api.py",
    # The seed of the Owner reply agent's drafts: it finds the emails of
    # the world's file that the company holds, each by its source key,
    # and hands their ids to the runner. It reads no text of an email:
    # what the stand-in knows is worked out from the world's file.
    "agents/management/commands/seed_owner_reply_drafts.py",
    # The shell's count.
    "work/api.py",
    # The subject and the received day, for Work and for the Audit log.
    "work/items.py",
    "audit/things.py",
    # The world's loader and its verifier, which are one module: the look
    # at an email before a line is sent, and every row held to the file.
    # The two management commands that run them name neither the model
    # nor the table.
    "world/owner_mail_load.py",
}


def names_an_owner_email(source: str) -> bool:
    """Whether a file's text names the model of an owner's email or its
    table."""
    return any(pattern.search(source) for pattern in (MODEL, TABLE, DB_TABLE))


def _outside_the_list(relative: Path) -> bool:
    """Tests and migrations stand outside the list, and so do the tests'
    shared `conftest.py` and a folder a tool keeps, whose name begins
    with a dot."""
    return (
        "tests" in relative.parts
        or "migrations" in relative.parts
        or relative.name == "conftest.py"
        or any(part.startswith(".") for part in relative.parts)
    )


@pytest.mark.parametrize(
    "line",
    [
        "from correspondence.models import OwnerEmail",
        "from correspondence.models import MAX_BODY_LENGTH, OwnerEmail, OwnerReply",
        "emails = models.OwnerEmail.objects.all()",
        "def waiting() -> QuerySet[OwnerEmail]:",
        'model = apps.get_model("correspondence", "OwnerEmail")',
        'model = apps.get_model("correspondence.owneremail")',
        "texts = company.owneremail_set.values_list('body', flat=True)",
        'Company.objects.filter(owneremail__subject="x")',
        'cursor.execute("SELECT body FROM owner_email WHERE id = %s", [email_id])',
        'SQL = "SELECT e.body FROM unit u JOIN owner_email e ON e.id = u.id"',
        "cursor.execute('SELECT * FROM \"owner_email\"')",
        'cursor.execute("SELECT subject FROM public.owner_email")',
        'cursor.execute("INSERT INTO owner_email (id) VALUES (%s)")',
        'cursor.execute("TRUNCATE owner_email")',
        'cursor.execute("LOCK TABLE owner_email")',
        'cursor.execute("SELECT 1 FROM ONLY owner_email")',
        "    FROM owner_email",
        '        db_table = "owner_email"',
        "        db_table = 'owner_email'",
    ],
)
def test_a_line_that_names_the_model_or_the_table_is_caught(line: str) -> None:
    """protects=criterion 20: what the test of the files looks for is
    held, so that it cannot come to pass every file;
    fails_when=a line that imports the model, reaches it by an attribute,
    by its label or by a relation, reads or writes its table in a
    statement, or gives the table to another model, is not taken as
    naming it;
    no_claim=the lines written out here; a statement whose table's name
    is put together from parts, and a reading that reaches an email
    through a reply or a handling without naming either, are not caught
    by reading a file as text.
    """
    assert names_an_owner_email(line)


@pytest.mark.parametrize(
    "line",
    [
        # The kind of work, the kind of a thing and the page's name.
        'OWNER_EMAIL = "owner_email"',
        '    "owner_email",',
        '            page="owner_email",',
        'return Thing("owner_email")',
        '    "owner_email": _read_owner_emails,',
        "    owner_email        an owner's email that is not finished",
        "    # `owner_email`.",
        # Other names of this piece.
        "from correspondence.models import HANDLING_KINDS, OwnerEmailHandling",
        "from correspondence.status import OwnerEmailStatus, owner_email_status",
        "class OwnerEmailOut(Schema):",
        "class OwnerEmailListParams(Schema):",
        "from correspondence.models import OwnerReply",
        'cursor.execute("SELECT kind FROM owner_email_handling")',
        'SQL = "SELECT 1 FROM owner_reply r JOIN owner_email_handling h ON true"',
        '        db_table = "owner_email_handling"',
        '"receive_owner_email": _receive_owner_email,',
        "def _waiting_owner_emails() -> None:",
        "unplaced[OWNER_EMAIL] += 1",
        "    owner_emails: int",
        'name = "set_owner_email_aside"',
        "owner_email = company.owner_email",
        "# The kind is read from owner_email_handling, a row at a time.",
    ],
)
def test_a_line_that_names_neither_is_passed_over(line: str) -> None:
    """protects=criterion 20: the list holds the files that can reach an
    owner's email and no others, so that it stays a list a person reads;
    fails_when=the kind of work `owner_email`, the kind of a thing, the
    page's name, the handling's model or its table, a reply's model, a
    schema of the readings, a command's name or a name that only begins
    as the table's is taken as naming the model or the table;
    no_claim=the lines written out here.
    """
    assert not names_an_owner_email(line)


def test_the_files_that_name_an_owners_email_are_written_out() -> None:
    """protects=criterion 20 and owner email rule 7: the files of the
    server that name the model of an owner's email or its table are those
    of its own app, `work/api.py` for the shell's count, `work/items.py`
    and `audit/things.py` for the subject, and the world's loader and
    verifier, `world/owner_mail_load.py`; a file that comes to name one
    is added here by a person who has looked at what it reads;
    fails_when=a file of the server outside its tests and its migrations
    names the model or the table and is not in the list, as a new module
    that imports `OwnerEmail` or reads `owner_email` in a statement; or
    a file of the list no longer names either, or is gone;
    no_claim=the files are read as text, by the patterns the two tests
    above hold: a file that reaches an email through a reply's or a
    handling's `email` names neither and is not held.
    """
    found = set()
    scanned = 0
    for path in sorted(SERVER.rglob("*.py")):
        relative = path.relative_to(SERVER)
        if _outside_the_list(relative):
            continue
        scanned += 1
        if names_an_owner_email(path.read_text(encoding="utf-8")):
            found.add(relative.as_posix())
    assert scanned > 250, scanned

    not_listed = found - NAMED
    assert not_listed == set(), (
        "these files name the model of an owner's email or its table and "
        f"are not in the list: {sorted(not_listed)}"
    )
    no_longer = NAMED - found
    assert no_longer == set(), (
        f"these files of the list name neither any more: {sorted(no_longer)}"
    )
    # The tests and the migrations stand outside: the app's own migration
    # names the table, and is not in the list.
    migration = SERVER / "correspondence" / "migrations" / "0001_initial.py"
    assert names_an_owner_email(migration.read_text(encoding="utf-8"))
    assert _outside_the_list(migration.relative_to(SERVER))

"""The three tables of owners' emails in the database itself (criterion 1
of docs/specs/m4-2-1-owner-emails.md, and its section "Tables"): an email
as it came, the reply a person finalized for it, and what finished it.
They are append-only for every role, they are fenced with `FORCE`, a row
names rows of its own company, and their checks and keys keep a row well
formed: an email's texts have their lengths, a reply's digest is its
letter's, a handling's columns go with its kind, and an email is finished
once. Checked with rows written by raw SQL, around the commands. Every
test here is rolled back.

The fence with two companies is in test_fence.py. What the commands
refuse, the sender, the sheet and the readings are other files'.
"""

import hashlib
import re
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, NotSupportedError, ProgrammingError, transaction
from django.db.models import F, ProtectedError

from actions.tests.world import World
from agents import models as invoice_inbox
from conftest import TwoCompanies
from correspondence import models as owner_mail
from correspondence.commands.set_owner_email_aside import (
    OwnerSetAsideReason,
    SetOwnerEmailAsidePayload,
)
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReply
from correspondence.tests.raw_rows import (
    LETTER,
    email_row,
    handling_row,
    insert,
    insert_email,
    insert_handling,
    insert_reply,
    letter_sha256,
    one_of_each,
    replied,
    reply_row,
)
from correspondence.tests.support import (
    CORRESPONDENCE_TABLES,
    correspondence_rows,
    run_sql,
)
from inspections.tests.raw_rows import insert_unit
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

# The three tables, written out, in the order the spec lists them, each
# with its model.
MODELS: dict[str, Any] = {
    "owner_email": OwnerEmail,
    "owner_reply": OwnerReply,
    "owner_email_handling": OwnerEmailHandling,
}
TABLES = tuple(MODELS)
# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000c7")

# A few changes of a row's own columns for each table, beside the changes
# every table is tried with. Some would leave a row no check refuses and
# some a row a check refuses: none is carried out.
CHANGES: dict[str, tuple[str, ...]] = {
    "owner_email": (
        "body = 'Other words.'",
        "subject = ''",
        "from_address = 'another-sender@example.com'",
        "source_key = 'another-key'",
    ),
    "owner_reply": (
        "letter = 'Another letter.'",
        "letter_sha256 = repeat('0', 64)",
        "parts = '[]'::jsonb",
        "as_of = '2099-01-01'",
        "unit_id = NULL",
    ),
    "owner_email_handling": (
        "note = 'Another note.'",
        "reason = 'other'",
        "kind = 'set_aside'",
        "reply_id = NULL",
    ),
}
# What stops the ORM's delete of the one row `one_of_each` writes. A row
# that another row references is refused by the ORM before the database is
# asked; the one that nothing references gets as far as the database, which
# refuses the app role.
ORM_DELETE: dict[str, type[Exception]] = {
    "owner_email": ProtectedError,
    "owner_reply": ProtectedError,
    "owner_email_handling": ProgrammingError,
}
# For each table that another of the three references: every table that
# must be named with it for a `TRUNCATE` with no `CASCADE` to get as far as
# a trigger, which is every table that references it and every table that
# references one of those. The fourth table of the app, what the Owner
# reply agent made of an email, references an email
# (docs/specs/m4-2-2-owner-reply-agent.md, "Fixture"; sign-off rule 10).
TRUNCATED_WITH: dict[str, tuple[str, ...]] = {
    "owner_email": ("owner_reply", "owner_email_handling", "owner_reply_draft"),
    "owner_reply": ("owner_email_handling",),
}
# The one that nothing references.
REFERENCED_BY_NONE = ("owner_email_handling",)

# The seven references of one column, each to a row of the same company:
# (table, column, the table it points at). Written out from the spec's
# tables.
REFERENCES = (
    ("owner_reply", "email_id", "owner_email"),
    ("owner_reply", "association_id", "association"),
    ("owner_reply", "unit_id", "unit"),
    ("owner_reply", "staff_user_id", "staff_user"),
    ("owner_email_handling", "email_id", "owner_email"),
    ("owner_email_handling", "reply_id", "owner_reply"),
    ("owner_email_handling", "staff_user_id", "staff_user"),
)

# The columns of each table beside the three every table has, with the
# type the database gives each.
COLUMNS: dict[str, dict[str, str]] = {
    "owner_email": {
        "source_key": "text",
        "received_date": "date",
        "from_address": "text",
        "subject": "text",
        "body": "text",
        "received_by_type": "text",
        "received_by_id": "uuid",
    },
    "owner_reply": {
        "email_id": "uuid",
        "association_id": "uuid",
        "unit_id": "uuid",
        "as_of": "date",
        "parts": "jsonb",
        "letter": "text",
        "letter_sha256": "text",
        "staff_user_id": "uuid",
    },
    "owner_email_handling": {
        "email_id": "uuid",
        "kind": "text",
        "reply_id": "uuid",
        "reason": "text",
        "note": "text",
        "staff_user_id": "uuid",
    },
}
# The columns that may hold no value: the id of the actor that took an
# email in, a reply's home, and a handling's reply, reason and note. Every
# other column must hold one.
MAY_BE_EMPTY = {
    ("owner_email", "received_by_id"),
    ("owner_reply", "unit_id"),
    ("owner_email_handling", "reply_id"),
    ("owner_email_handling", "reason"),
    ("owner_email_handling", "note"),
}

# Every constraint of the three tables, by its name, as the catalog has it:
# the definition is what `pg_get_constraintdef` writes out. A constraint
# that goes missing, comes back under another name or with another
# condition, or is added, fails the test that reads these. A reference
# whose name holds eight hexadecimal characters is the one Django makes
# for a column; the one that ends `_same_company` is the migration's, to a
# row of the same company, and is not deferred.
CONSTRAINTS: dict[str, dict[str, str]] = {
    "owner_email": {
        "owner_email_pkey": "PRIMARY KEY (id)",
        "owner_email_company_id_uniq": "UNIQUE (company_id, id)",
        "owner_email_company_source_key_uniq": "UNIQUE (company_id, source_key)",
        "owner_email_company_id_d0339094_fk_company_id": (
            "FOREIGN KEY (company_id) REFERENCES company(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_email_source_key_check": (
            "CHECK (((char_length(source_key) >= 1) "
            "AND (char_length(source_key) <= 200)))"
        ),
        "owner_email_from_address_check": (
            "CHECK (((char_length(from_address) >= 1) "
            "AND (char_length(from_address) <= 320)))"
        ),
        "owner_email_subject_check": "CHECK ((char_length(subject) <= 500))",
        "owner_email_body_check": (
            "CHECK (((char_length(body) >= 1) AND (char_length(body) <= 20000)))"
        ),
        "owner_email_received_by_type_check": (
            "CHECK ((received_by_type = "
            "ANY (ARRAY['staff'::text, 'agent'::text, 'system'::text])))"
        ),
        "owner_email_received_by_id_check": (
            "CHECK (((received_by_type = 'system'::text) = (received_by_id IS NULL)))"
        ),
    },
    "owner_reply": {
        "owner_reply_pkey": "PRIMARY KEY (id)",
        "owner_reply_company_id_uniq": "UNIQUE (company_id, id)",
        "owner_reply_email_uniq": "UNIQUE (company_id, email_id)",
        "owner_reply_company_id_4fb91400_fk_company_id": (
            "FOREIGN KEY (company_id) REFERENCES company(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_reply_email_id_6b4f88a4_fk_owner_email_id": (
            "FOREIGN KEY (email_id) REFERENCES owner_email(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_reply_association_id_6fc67398_fk_association_id": (
            "FOREIGN KEY (association_id) REFERENCES association(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_reply_unit_id_e5611532_fk_unit_id": (
            "FOREIGN KEY (unit_id) REFERENCES unit(id) DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_reply_staff_user_id_5ec60898_fk_staff_user_id": (
            "FOREIGN KEY (staff_user_id) REFERENCES staff_user(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_reply_email_id_same_company": (
            "FOREIGN KEY (company_id, email_id) REFERENCES owner_email(company_id, id)"
        ),
        "owner_reply_association_id_same_company": (
            "FOREIGN KEY (company_id, association_id) "
            "REFERENCES association(company_id, id)"
        ),
        "owner_reply_unit_id_same_company": (
            "FOREIGN KEY (company_id, unit_id) REFERENCES unit(company_id, id)"
        ),
        "owner_reply_unit_id_same_association": (
            "FOREIGN KEY (company_id, association_id, unit_id) "
            "REFERENCES unit(company_id, association_id, id)"
        ),
        "owner_reply_staff_user_id_same_company": (
            "FOREIGN KEY (company_id, staff_user_id) "
            "REFERENCES staff_user(company_id, id)"
        ),
        "owner_reply_letter_check": (
            "CHECK (((char_length(letter) >= 1) AND (char_length(letter) <= 60000)))"
        ),
        "owner_reply_letter_sha256_check": (
            "CHECK ((letter_sha256 = "
            "encode(sha256(convert_to(letter, 'UTF8'::name)), 'hex'::text)))"
        ),
    },
    "owner_email_handling": {
        "owner_email_handling_pkey": "PRIMARY KEY (id)",
        "owner_email_handling_company_id_uniq": "UNIQUE (company_id, id)",
        "owner_email_handling_email_uniq": "UNIQUE (company_id, email_id)",
        "owner_email_handling_reply_uniq": "UNIQUE (company_id, reply_id)",
        "owner_email_handling_company_id_362d772e_fk_company_id": (
            "FOREIGN KEY (company_id) REFERENCES company(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_email_handling_email_id_e122143c_fk_owner_email_id": (
            "FOREIGN KEY (email_id) REFERENCES owner_email(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_email_handling_reply_id_a8ff1617_fk_owner_reply_id": (
            "FOREIGN KEY (reply_id) REFERENCES owner_reply(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_email_handling_staff_user_id_3ea8d16a_fk_staff_user_id": (
            "FOREIGN KEY (staff_user_id) REFERENCES staff_user(id) "
            "DEFERRABLE INITIALLY DEFERRED"
        ),
        "owner_email_handling_email_id_same_company": (
            "FOREIGN KEY (company_id, email_id) REFERENCES owner_email(company_id, id)"
        ),
        "owner_email_handling_reply_id_same_company": (
            "FOREIGN KEY (company_id, reply_id) REFERENCES owner_reply(company_id, id)"
        ),
        "owner_email_handling_staff_user_id_same_company": (
            "FOREIGN KEY (company_id, staff_user_id) "
            "REFERENCES staff_user(company_id, id)"
        ),
        "owner_email_handling_kind_check": (
            "CHECK ((kind = ANY (ARRAY['replied'::text, 'set_aside'::text])))"
        ),
        "owner_email_handling_reason_check": (
            "CHECK (((reason IS NULL) OR (reason = ANY (ARRAY["
            "'no_reply_needed'::text, 'not_for_us'::text, "
            "'answered_another_way'::text, 'duplicate'::text, 'other'::text]))))"
        ),
        "owner_email_handling_reply_of_kind_check": (
            "CHECK (((kind = 'replied'::text) = (reply_id IS NOT NULL)))"
        ),
        "owner_email_handling_reason_of_kind_check": (
            "CHECK (((kind = 'set_aside'::text) = (reason IS NOT NULL)))"
        ),
        "owner_email_handling_note_check": (
            "CHECK (((((reason IS NOT NULL) AND (reason = 'other'::text)) "
            "= (note IS NOT NULL)) AND ((note IS NULL) OR "
            "((char_length(note) >= 1) AND (char_length(note) <= 200)))))"
        ),
    },
}
# Every trigger of the three tables, by its name, with the bits of its
# type: 1 for each row, 2 for before, 8 for a delete, 16 for an update and
# 32 for a truncate.
TRIGGERS: dict[str, dict[str, int]] = {
    "owner_email": {
        "owner_email_immutable": 1 + 2 + 8 + 16,
        "owner_email_no_truncate": 2 + 32,
    },
    "owner_reply": {
        "owner_reply_immutable": 1 + 2 + 8 + 16,
        "owner_reply_no_truncate": 2 + 32,
    },
    "owner_email_handling": {
        "owner_email_handling_immutable": 1 + 2 + 8 + 16,
        "owner_email_handling_no_truncate": 2 + 32,
    },
}
# Every index of the three tables, by its name: one for each key, and the
# one Django gives each of its references, the company's among them.
INDEXES: dict[str, set[str]] = {
    "owner_email": {
        "owner_email_pkey",
        "owner_email_company_id_uniq",
        "owner_email_company_source_key_uniq",
        "owner_email_company_id_d0339094",
    },
    "owner_reply": {
        "owner_reply_pkey",
        "owner_reply_company_id_uniq",
        "owner_reply_email_uniq",
        "owner_reply_company_id_4fb91400",
        "owner_reply_email_id_6b4f88a4",
        "owner_reply_association_id_6fc67398",
        "owner_reply_unit_id_e5611532",
        "owner_reply_staff_user_id_5ec60898",
    },
    "owner_email_handling": {
        "owner_email_handling_pkey",
        "owner_email_handling_company_id_uniq",
        "owner_email_handling_email_uniq",
        "owner_email_handling_reply_uniq",
        "owner_email_handling_company_id_362d772e",
        "owner_email_handling_email_id_e122143c",
        "owner_email_handling_reply_id_a8ff1617",
        "owner_email_handling_staff_user_id_3ea8d16a",
    },
}

# A SHA-256 as a row holds it: 64 hexadecimal characters in lower case.
# It is no letter's digest here.
DIGEST = "0123456789abcdef" * 4
# A letter with characters outside ASCII, written with their names so that
# this file holds none: a made-up name with an e acute and an n tilde, and
# a sum in euros.
LETTER_OUTSIDE_ASCII = (
    "Hello Ren\N{LATIN SMALL LETTER E WITH ACUTE}e Pe"
    "\N{LATIN SMALL LETTER N WITH TILDE}a,\n\n"
    "The made-up fee is 12 \N{EURO SIGN}.\n"
)
# A character that is two bytes as UTF-8, for a text that is at its limit
# in characters and past it in bytes.
TWO_BYTES = "\N{LATIN SMALL LETTER E WITH ACUTE}"


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _column(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "column_name", None)
    return None if name is None else str(name)


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


def _sha256(content: bytes) -> str:
    """The SHA-256 of bytes, in lowercase hexadecimal: for a letter's bytes
    in an encoding that is not UTF-8, which no reply's row may hold."""
    return hashlib.sha256(content).hexdigest()


def _refused(constraint: str, table: str, row: dict[str, Any]) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(table, row)
    assert _constraint(error.value) == constraint, (constraint, row)


def _needs_a_value(table: str, row: dict[str, Any], column: str) -> None:
    """The row with no value in that column is refused since the column
    must hold one, and by no check; the transaction stays usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(table, {**row, column: None})
    assert _constraint(error.value) is None, (table, column)
    assert _column(error.value) == column, (table, column)
    assert "null value" in str(error.value)


def _definition(table: str, name: str) -> str:
    """A constraint's definition, as the catalog writes it out."""
    ((definition,),) = run_sql(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conname = %s AND conrelid = %s::regclass",
        [name, table],
    )
    return str(definition)


# --- Append-only (criterion 1) ----------------------------------------------------


@pytest.mark.django_db
def test_the_app_role_cannot_change_a_row(world: World) -> None:
    """protects=criterion 1 and rule 1 of the piece: an owner's email, a
    reply and what finished an email cannot be changed or removed through
    the database by the app;
    fails_when=an `UPDATE`, a `DELETE` or a `TRUNCATE` of one of the three
    tables, or a lock of its rows for an update, is accepted for the app
    role, by raw SQL or through the ORM, as when `UPDATE` is granted again
    on `owner_reply`, or is refused by anything but the role's missing
    privilege on that very table; or a row is not as it was afterwards;
    no_claim=one row of each table, written by raw SQL; the owner role is
    in the next two tests, and the grants themselves in the one after.
    """
    assert _current_user() == "homeagent_app"
    company = world.company
    made = one_of_each(company.id, world.association_id, company.unit_ids[0])
    stored = correspondence_rows()
    assert tuple(stored) == TABLES == CORRESPONDENCE_TABLES
    assert [len(rows) for rows in stored.values()] == [1, 1, 1]
    for table in TABLES:
        row_id = [made[table]]
        attempts: list[tuple[str, list[Any]]] = [
            (f"UPDATE {table} SET created_at = now()", []),
            (f"UPDATE {table} SET company_id = company_id", []),
            *((f"UPDATE {table} SET {change}", []) for change in CHANGES[table]),
            (f"UPDATE {table} SET created_at = now() WHERE id = %s", row_id),
            (f"DELETE FROM {table}", []),
            (f"DELETE FROM {table} WHERE id = %s", row_id),
            (f"TRUNCATE {table}", []),
            (f"TRUNCATE {table} CASCADE", []),
            # A row's lock for an update needs the right to update.
            (f"SELECT id FROM {table} FOR UPDATE", []),
        ]
        for sql, params in attempts:
            with (
                pytest.raises(
                    ProgrammingError, match=f"permission denied for table {table}\n?$"
                ),
                transaction.atomic(),
            ):
                run_sql(sql, params)
    with (
        pytest.raises(
            ProgrammingError, match="permission denied for table owner_email\n?$"
        ),
        transaction.atomic(),
    ):
        run_sql(f"TRUNCATE {', '.join(TABLES)}")
    for table, model in MODELS.items():
        manager = model._default_manager
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            manager.update(company_id=F("company_id"))
        row = manager.get()
        assert row.pk == made[table]
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            row.save()
        with pytest.raises(ORM_DELETE[table]) as stopped, transaction.atomic():
            manager.all().delete()
        if ORM_DELETE[table] is ProgrammingError:
            assert "permission denied" in str(stopped.value), table
    assert correspondence_rows() == stored


def _owner_rows() -> dict[str, UUID]:
    """A company with one association, one home and one staff member, and
    one row of each of the three tables, written through the owner alias,
    which the fixtures' uncommitted rows are invisible to. Returns the id
    of the row in each table."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Mail Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = insert(
        "association",
        {
            "company_id": OWNER_COMPANY,
            "name": "Owner Mail Association",
            "kind": "hoa",
            "state": "TX",
        },
        "owner",
    )
    unit_id = insert_unit(OWNER_COMPANY, association_id, "1", "owner")
    return one_of_each(OWNER_COMPANY, association_id, unit_id, using="owner")


@pytest.mark.django_db(databases=["default", "owner"])
def test_rows_cannot_be_changed_by_the_owner_role() -> None:
    """protects=criterion 1: a row of the three tables cannot be changed
    or deleted even by the role that holds every privilege, and that role,
    too, reads a row only inside its company's fence;
    fails_when=a table lacks the trigger that refuses an `UPDATE` or a
    `DELETE`, so that the owner role's statement is carried out, the
    trigger does not say which table and which statement it refused, or
    the fence of one of the three is not forced, so that the owner role
    reads its rows with another company set;
    no_claim=rows written through the owner alias, in this test; the owner
    role can still drop a trigger.
    """
    made = _owner_rows()
    assert _current_user("owner") == "homeagent_owner"
    assert tuple(made) == TABLES
    stored = correspondence_rows("owner")
    assert [len(rows) for rows in stored.values()] == [1, 1, 1]
    # The fence is forced: the owner role, too, reads a row of the three
    # only with the row's own company set.
    set_company(uuid4(), using="owner")
    assert correspondence_rows("owner") == {table: [] for table in TABLES}
    set_company(None, using="owner")
    assert correspondence_rows("owner") == {table: [] for table in TABLES}
    set_company(OWNER_COMPANY, using="owner")
    assert correspondence_rows("owner") == stored
    for table, row_id in made.items():
        attempts = [
            ("UPDATE", f"UPDATE {table} SET created_at = now() WHERE id = %s"),
            ("UPDATE", f"UPDATE {table} SET company_id = company_id WHERE id = %s"),
            *(
                ("UPDATE", f"UPDATE {table} SET {change} WHERE id = %s")
                for change in CHANGES[table]
            ),
            ("DELETE", f"DELETE FROM {table} WHERE id = %s"),
        ]
        for statement, sql in attempts:
            with (
                pytest.raises(
                    ProgrammingError,
                    match=f"^{table} is append-only: {statement} is not allowed",
                ),
                transaction.atomic(using="owner"),
            ):
                run_sql(sql, [row_id], using="owner")
        # The statements did find a row: with nothing to touch they pass,
        # because a row-level trigger fires once per row.
        assert run_sql(f"DELETE FROM {table} WHERE id = %s", [uuid4()], "owner") == []
        assert (
            run_sql(
                f"UPDATE {table} SET created_at = now() WHERE id = %s",
                [uuid4()],
                "owner",
            )
            == []
        )
        # With no row named, too.
        for statement, sql in (
            ("UPDATE", f"UPDATE {table} SET created_at = now()"),
            ("DELETE", f"DELETE FROM {table}"),
        ):
            with (
                pytest.raises(
                    ProgrammingError,
                    match=f"^{table} is append-only: {statement} is not allowed",
                ),
                transaction.atomic(using="owner"),
            ):
                run_sql(sql, using="owner")
    assert correspondence_rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_tables() -> None:
    """protects=criterion 1: none of the three tables can be emptied, even
    by the role that holds every privilege;
    fails_when=a `TRUNCATE` of one of the three, with `CASCADE`, with
    every table that references it, or alone where nothing references it,
    is carried out for the owner role, or is refused by anything but that
    table's own trigger; or a `TRUNCATE` of a table another of the three
    references, alone, is refused by anything but the reference to it;
    no_claim=the owner role can still drop a trigger. The three tables
    reference `association`, `unit` and `staff_user`, none of which has a
    trigger a truncate could reach: no test of the server truncates one.
    """
    # No fixture and no insert in this test: a TRUNCATE in the transaction
    # of an insert fails earlier, on pending trigger events.
    assert _current_user("owner") == "homeagent_owner"

    def refused_by_the_trigger_of(table: str, sql: str) -> None:
        with (
            pytest.raises(
                ProgrammingError,
                match=f"^{table} is append-only: TRUNCATE is not allowed",
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")

    assert set(TRUNCATED_WITH) | set(REFERENCED_BY_NONE) == set(TABLES)
    assert not set(TRUNCATED_WITH) & set(REFERENCED_BY_NONE)
    for table in TABLES:
        # With `CASCADE` the table that is named is asked first.
        refused_by_the_trigger_of(table, f"TRUNCATE {table} CASCADE")
    for table in REFERENCED_BY_NONE:
        refused_by_the_trigger_of(table, f"TRUNCATE {table}")
    for table, others in TRUNCATED_WITH.items():
        # Alone, PostgreSQL refuses a referenced table before it asks any
        # trigger; with every table that references it, its own trigger
        # refuses it.
        with (
            pytest.raises(NotSupportedError, match="foreign key"),
            transaction.atomic(using="owner"),
        ):
            run_sql(f"TRUNCATE {table}", using="owner")
        refused_by_the_trigger_of(table, f"TRUNCATE {table}, {', '.join(others)}")
        # One of them left out, and the reference to that one refuses it
        # again: the list holds no table more than is needed.
        for left_out in others:
            kept = [other for other in others if other != left_out]
            with (
                pytest.raises(NotSupportedError, match="foreign key"),
                transaction.atomic(using="owner"),
            ):
                run_sql(f"TRUNCATE {', '.join([table, *kept])}", using="owner")
    # All three together, in either order, with the drafts' table, which
    # references an email, named after them: the trigger of the table
    # named first.
    refused_by_the_trigger_of(
        "owner_email", f"TRUNCATE {', '.join(TABLES)}, owner_reply_draft"
    )
    refused_by_the_trigger_of(
        "owner_email_handling",
        f"TRUNCATE {', '.join(reversed(TABLES))}, owner_reply_draft",
    )


@pytest.mark.django_db
def test_triggers_privileges_and_constraints_exist() -> None:
    """protects=criterion 1 and the section "Tables": each of the three
    tables exists with the columns the spec gives it and has what the
    migration gives it: its two append-only triggers; the app role's
    `SELECT` and `INSERT` and nothing else; the fence, forced; and every
    constraint, by its name and as the catalog writes it out: its keys,
    its checks, its references of one column to a row of the same company
    and the references Django makes; and no index beyond those of its keys
    and of its references;
    fails_when=a table, a column, a trigger, a grant, the fence or its
    forcing, a key, a check or a reference is missing, is under another
    name or is another, as a check with a wider condition is; a column
    that must hold a value may be empty; a constraint, a trigger or an
    index was added; or the fence test's two lists do not hold the three
    tables and their seven references;
    no_claim=the catalog is read, in the form PostgreSQL 18 writes a
    definition out; what each constraint refuses is held by the other
    tests of this file.
    """
    tables = list(TABLES)
    assert len(tables) == len(set(tables)) == 3
    assert set(CONSTRAINTS) == set(TRIGGERS) == set(INDEXES) == set(tables)
    # Each of the three is a table.
    assert run_sql(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
        "AND table_name = ANY(%s) ORDER BY 1",
        [tables],
    ) == [(table,) for table in sorted(tables)]

    # The columns, their types, and which of them may hold no value.
    columns: dict[str, dict[str, str]] = {table: {} for table in tables}
    may_be_empty = set()
    for table, column, kind, nullable in run_sql(
        "SELECT table_name, column_name, data_type, is_nullable "
        "FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = ANY(%s)",
        [tables],
    ):
        columns[table][column] = kind
        if nullable == "YES":
            may_be_empty.add((table, column))
    assert columns == {
        table: {
            "id": "uuid",
            "created_at": "timestamp with time zone",
            "company_id": "uuid",
            **own,
        }
        for table, own in COLUMNS.items()
    }
    assert may_be_empty == MAY_BE_EMPTY

    # The triggers, each enabled, on the function of this app's own.
    triggers: dict[str, dict[str, int]] = {table: {} for table in tables}
    for table, name, enabled, function, kind in run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled::text, p.proname, tgtype "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal",
        [tables],
    ):
        assert (enabled, function) == ("O", "correspondence_append_only"), name
        triggers[table][name] = kind
    assert triggers == TRIGGERS
    assert sum(len(found) for found in triggers.values()) == 6
    # The function is one statement, with no condition: it raises for
    # every role and every statement it is asked about, and says which
    # table and which statement.
    ((source,),) = run_sql(
        "SELECT prosrc FROM pg_proc WHERE proname = 'correspondence_append_only'"
    )
    assert source.split() == [
        "BEGIN",
        "RAISE",
        "EXCEPTION",
        *["'%", "is", "append-only:", "%", "is", "not", "allowed',"],
        "TG_TABLE_NAME,",
        "TG_OP;",
        "END",
    ]

    # The app role's privileges: SELECT and INSERT, and nothing else, on
    # the table or on any column of it.
    privileges = (
        "SELECT",
        "INSERT",
        "UPDATE",
        "DELETE",
        "TRUNCATE",
        "REFERENCES",
        "TRIGGER",
    )
    for table in tables:
        held = [
            privilege
            for privilege in privileges
            if run_sql(
                "SELECT has_table_privilege('homeagent_app', %s, %s)",
                [table, privilege],
            )
            == [(True,)]
        ]
        assert held == ["SELECT", "INSERT"], table
        for privilege in ("UPDATE", "REFERENCES"):
            assert run_sql(
                "SELECT has_any_column_privilege('homeagent_app', %s, %s)",
                [table, privilege],
            ) == [(False,)], (table, privilege)
    grants: dict[str, list[str]] = {table: [] for table in tables}
    for table, privilege in run_sql(
        "SELECT table_name, privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = ANY(%s) AND grantee = 'homeagent_app' ORDER BY 1, 2",
        [tables],
    ):
        grants[table].append(privilege)
    assert grants == {table: ["INSERT", "SELECT"] for table in tables}

    # The fence, forced, with one policy for every statement.
    flags = run_sql(
        "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
        "WHERE relname = ANY(%s)",
        [tables],
    )
    assert sorted(flags) == [(table, True, True) for table in sorted(tables)]
    policies = run_sql(
        "SELECT tablename, policyname, cmd, permissive, qual = with_check, "
        "qual LIKE %s FROM pg_policies WHERE tablename = ANY(%s)",
        ["%company_id = %app.company_id%", tables],
    )
    assert sorted(policies) == [
        (table, "tenant_isolation", "ALL", "PERMISSIVE", True, True)
        for table in sorted(tables)
    ]

    # Every constraint, by its name, as the catalog writes it out.
    # PostgreSQL 18 lists a column that must hold a value as a constraint
    # of the kind `n`: those are read above, and are left out here.
    constraints: dict[str, dict[str, str]] = {table: {} for table in tables}
    for table, name, definition in run_sql(
        "SELECT c.conrelid::regclass::text, c.conname, pg_get_constraintdef(c.oid) "
        "FROM pg_constraint c "
        "WHERE c.conrelid::regclass::text = ANY(%s) AND c.contype <> 'n'",
        [tables],
    ):
        constraints[table][name] = definition
    for table in tables:
        assert sorted(constraints[table]) == sorted(CONSTRAINTS[table]), table
    assert constraints == CONSTRAINTS
    assert [len(CONSTRAINTS[table]) for table in tables] == [10, 15, 16]
    # The seven references to a row of the same company are among them,
    # each under the name of its column, and each beside the reference
    # Django makes for that column alone.
    for child, column, parent in REFERENCES:
        assert CONSTRAINTS[child][f"{child}_{column}_same_company"] == (
            f"FOREIGN KEY (company_id, {column}) REFERENCES {parent}(company_id, id)"
        )
        assert (
            sum(
                definition.startswith(f"FOREIGN KEY ({column}) REFERENCES {parent}(id)")
                for definition in CONSTRAINTS[child].values()
            )
            == 1
        ), (child, column)
    assert len(REFERENCES) == len(set(REFERENCES)) == 7
    assert sum(
        name.endswith("_same_company")
        for names in CONSTRAINTS.values()
        for name in names
    ) == len(REFERENCES)

    # The fence test knows the three tables, with no row for a company of
    # the fixture, and their seven references.
    for table in tables:
        assert FENCED_TABLES[table] == ("company_id", 0)
    assert {
        reference for reference in SAME_COMPANY_REFERENCES if reference[0] in tables
    } == set(REFERENCES)

    # No index beyond one for each key and the one Django gives each of
    # its references, the company's among them.
    indexes: dict[str, set[str]] = {table: set() for table in tables}
    for table, name in run_sql(
        "SELECT tablename, indexname FROM pg_indexes WHERE tablename = ANY(%s)",
        [tables],
    ):
        indexes[table].add(name)
    assert indexes == INDEXES
    # A key of two columns takes two rows with no value in the second for
    # two rows: two handlings with no reply stand apart.
    assert run_sql(
        "SELECT indnullsnotdistinct FROM pg_index "
        "WHERE indexrelid = 'owner_email_handling_reply_uniq'::regclass"
    ) == [(False,)]


# --- A row keeps the rules of the section "Tables" --------------------------------


@pytest.mark.django_db
def test_the_database_refuses_an_email_that_is_not_well_formed(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 1 and the table `owner_email`: an email is well
    formed whoever writes it: a source key of 1 to 200 characters, a
    sender's line of 1 to 320, a subject of at most 500, which may be
    empty, a body of 1 to 20,000, an actor of one of the three types with
    an id exactly when it is not the system, and one email for a company's
    source key;
    fails_when=the database accepts a text past its length or an empty
    one where one character is the least, an actor's type outside the
    three, the system with an id or a staff member or an agent with none,
    a row with no value in a column that must hold one, or a second email
    with a company's source key; or refuses a text at either end of its
    length, a length counted in characters that is longer in bytes, an
    actor of each type, or the same source key in another company;
    no_claim=rows written by raw SQL as the app role; a length is counted
    as the database counts it, with the white space at a text's ends,
    which the payload removes before it counts.
    """
    a, b = world.company, two_companies.b
    assert _current_user() == "homeagent_app"
    staff = world.staff_ids["manager"]
    for constraint, columns in (
        ("owner_email_source_key_check", {"source_key": ""}),
        ("owner_email_source_key_check", {"source_key": "k" * 201}),
        ("owner_email_from_address_check", {"from_address": ""}),
        ("owner_email_from_address_check", {"from_address": "a" * 321}),
        ("owner_email_subject_check", {"subject": "s" * 501}),
        ("owner_email_body_check", {"body": ""}),
        ("owner_email_body_check", {"body": "b" * 20_001}),
        ("owner_email_body_check", {"body": TWO_BYTES * 20_001}),
        # An actor outside the three, with an id, so that the type alone
        # is what is wrong.
        (
            "owner_email_received_by_type_check",
            {"received_by_type": "owner", "received_by_id": staff},
        ),
        (
            "owner_email_received_by_type_check",
            {"received_by_type": "Staff", "received_by_id": staff},
        ),
        (
            "owner_email_received_by_type_check",
            {"received_by_type": "", "received_by_id": staff},
        ),
        # The system with an id, and a staff member and an agent with none.
        ("owner_email_received_by_id_check", {"received_by_id": staff}),
        (
            "owner_email_received_by_id_check",
            {"received_by_type": "staff", "received_by_id": None},
        ),
        (
            "owner_email_received_by_id_check",
            {"received_by_type": "agent", "received_by_id": None},
        ),
    ):
        _refused(constraint, "owner_email", email_row(a.id, **columns))
    # Every column but the actor's id must hold a value.
    for column in (
        "source_key",
        "received_date",
        "from_address",
        "subject",
        "body",
        "received_by_type",
    ):
        _needs_a_value("owner_email", email_row(a.id), column)

    # Each text at both ends of its length, a body whose 20,000 characters
    # are 40,000 bytes, and an actor of each type.
    accepted: list[dict[str, Any]] = [
        {"source_key": "k"},
        {"source_key": "k" * 200},
        {"from_address": "a"},
        {"from_address": "a" * 320},
        {"subject": ""},
        {"subject": "s" * 500},
        {"body": "b"},
        {"body": "b" * 20_000},
        {"body": TWO_BYTES * 20_000},
        {"received_by_type": "staff", "received_by_id": staff},
        {"received_by_type": "agent", "received_by_id": a.agent_id},
        {"received_by_type": "system", "received_by_id": None},
    ]
    for columns in accepted:
        insert_email(a.id, **columns)
    assert OwnerEmail.objects.count() == len(accepted) == 12
    assert run_sql(
        "SELECT char_length(body), octet_length(body) FROM owner_email "
        "WHERE octet_length(body) > 20000"
    ) == [(20_000, 40_000)]

    # One email for a company's source key, whatever else the second says.
    key = "raw-owner-mail:one-key"
    first = insert_email(a.id, source_key=key)
    _refused(
        "owner_email_company_source_key_uniq",
        "owner_email",
        email_row(a.id, source_key=key),
    )
    _refused(
        "owner_email_company_source_key_uniq",
        "owner_email",
        email_row(
            a.id,
            source_key=key,
            received_date="2025-04-01",
            from_address="another-sender@example.com",
            subject="Another subject",
            body="Another body.",
            received_by_type="staff",
            received_by_id=staff,
        ),
    )
    # A key is compared as it is written: with a capital it is another.
    insert_email(a.id, source_key=key.upper())
    # The same key in another company is accepted.
    set_company(b.id)
    theirs = insert_email(b.id, source_key=key)
    assert run_sql(
        "SELECT id, company_id FROM owner_email WHERE source_key = %s", [key]
    ) == [(theirs, b.id)]
    set_company(a.id)
    assert run_sql(
        "SELECT id, company_id FROM owner_email WHERE source_key = %s", [key]
    ) == [(first, a.id)]


@pytest.mark.django_db
def test_the_database_holds_a_reply_to_its_letter(world: World) -> None:
    """protects=criterion 1 and the table `owner_reply`: a reply holds a
    letter of 1 to 60,000 characters and the SHA-256 of that letter as
    UTF-8, in lowercase hexadecimal, whoever writes the row, and an email
    has one reply or none;
    fails_when=the database accepts a reply whose digest is not its
    letter's: another digest, the digest of another letter or of the
    letter without its last line end, the digest in capitals, with a space
    after it or empty, or, for a letter with characters outside ASCII, the
    digest of its bytes in another encoding; accepts an empty letter or
    one of 60,001 characters, a row with no value in a column that must
    hold one, the digest among them, or a second reply of an email; or
    refuses a letter at either end of its length, a letter outside ASCII
    with the digest of its UTF-8 bytes, or a reply that names no home;
    no_claim=rows written by raw SQL as the app role, each reply on an
    email of its own; that the letter is the one `reply_letter` writes
    from the parts is the command's, and no test of this file reads the
    parts.
    """
    a = world.company
    assert _current_user() == "homeagent_app"
    staff = world.staff_ids["manager"]
    association_id, unit_id = a.association_ids[0], a.unit_ids[0]
    email = insert_email(a.id)

    def reply(email_id: UUID, **columns: Any) -> dict[str, Any]:
        return reply_row(a.id, email_id, association_id, unit_id, staff, **columns)

    def stored(**columns: Any) -> UUID:
        """A reply the database accepts, on an email of its own."""
        return insert("owner_reply", reply(insert_email(a.id), **columns))

    assert len(letter_sha256(LETTER)) == 64 == len(DIGEST)
    assert LETTER.endswith("\n") and not LETTER_OUTSIDE_ASCII.isascii()
    utf8 = letter_sha256(LETTER_OUTSIDE_ASCII)
    for digest, letter in (
        # A digest that is no letter's, and one of all zeros.
        (DIGEST, LETTER),
        ("0" * 64, LETTER),
        # The digest of another letter, and of this one without its last
        # line end or with one more.
        (letter_sha256("Another made-up letter.\n"), LETTER),
        (letter_sha256(LETTER.removesuffix("\n")), LETTER),
        (letter_sha256(LETTER + "\n"), LETTER),
        (letter_sha256(LETTER), LETTER.removesuffix("\n")),
        # The letter's own digest, written another way.
        (letter_sha256(LETTER).upper(), LETTER),
        (letter_sha256(LETTER) + " ", LETTER),
        (" " + letter_sha256(LETTER), LETTER),
        (letter_sha256(LETTER)[:63], LETTER),
        (f"sha256:{letter_sha256(LETTER)}", LETTER),
        ("", LETTER),
        # Outside ASCII the digest is of the letter's UTF-8 bytes, and of
        # no other encoding's.
        (_sha256(LETTER_OUTSIDE_ASCII.encode("utf-16-le")), LETTER_OUTSIDE_ASCII),
        (_sha256(LETTER_OUTSIDE_ASCII.encode("cp1252")), LETTER_OUTSIDE_ASCII),
        (utf8.upper(), LETTER_OUTSIDE_ASCII),
        (utf8, LETTER),
    ):
        _refused(
            "owner_reply_letter_sha256_check",
            "owner_reply",
            reply(email, letter=letter, letter_sha256=digest),
        )
    # A letter's length, each with the letter's own digest, so that the
    # length alone is what is wrong.
    for letter in ("", "l" * 60_001, TWO_BYTES * 60_001):
        _refused("owner_reply_letter_check", "owner_reply", reply(email, letter=letter))
    # Every column but the home must hold a value. With no digest the
    # check alone would pass: a comparison with nothing is nothing.
    for column in (
        "email_id",
        "association_id",
        "as_of",
        "parts",
        "letter_sha256",
        "staff_user_id",
    ):
        _needs_a_value("owner_reply", reply(email), column)
    _needs_a_value("owner_reply", reply(email, letter_sha256=DIGEST), "letter")

    # What is well formed is taken: a letter at both ends of its length,
    # one whose 60,000 characters are 120,000 bytes, one outside ASCII
    # with the digest of its UTF-8 bytes, and a reply that names no home.
    stored(letter="l")
    stored(letter="l" * 60_000)
    stored(letter=TWO_BYTES * 60_000)
    outside = stored(letter=LETTER_OUTSIDE_ASCII, letter_sha256=utf8)
    stored(unit_id=None)
    assert OwnerReply.objects.count() == 5
    assert run_sql(
        "SELECT letter, letter_sha256, octet_length(letter) > char_length(letter) "
        "FROM owner_reply WHERE id = %s",
        [outside],
    ) == [(LETTER_OUTSIDE_ASCII, utf8, True)]
    # The digest the database works out is the one Python works out.
    assert run_sql(
        "SELECT encode(sha256(convert_to(%s, 'UTF8')), 'hex')", [LETTER_OUTSIDE_ASCII]
    ) == [(utf8,)]
    assert run_sql(
        "SELECT count(*) FROM owner_reply "
        "WHERE letter_sha256 = encode(sha256(convert_to(letter, 'UTF8')), 'hex')"
    ) == [(5,)]

    # An email has one reply or none, whatever the second says.
    first = insert("owner_reply", reply(email))
    _refused("owner_reply_email_uniq", "owner_reply", reply(email))
    _refused(
        "owner_reply_email_uniq",
        "owner_reply",
        reply_row(
            a.id,
            email,
            a.association_ids[1],
            None,
            world.staff_ids["accountant"],
            letter="Another made-up letter.\n",
            as_of="2025-04-01",
        ),
    )
    assert list(
        OwnerReply.objects.filter(email_id=email).values_list("id", flat=True)
    ) == [first]


@pytest.mark.django_db
def test_the_database_refuses_a_handling_that_is_not_well_formed(
    world: World,
) -> None:
    """protects=criterion 1 and the table `owner_email_handling`: an email
    is finished once, a reply finishes one email, and a handling's columns
    go with its kind, whoever writes the row;
    fails_when=the database accepts a kind outside the two, a replied row
    with no reply or a set-aside row with one, a replied row with a reason
    or a set-aside row with none, a reason outside the five, a note with a
    reason that is not `other` or on a replied row, `other` with no note,
    an empty note or one of 201 characters, a second handling of one
    email, of either kind, or a second handling that names one reply; or
    refuses a well-formed row of either kind, one of the five reasons, a
    note of 1 or of 200 characters, or two rows with no reply;
    no_claim=rows written by raw SQL as the app role. The database does
    not hold that a handling's reply is the reply of the handling's own
    email (the spec, "Tables"): the handler writes the two rows together,
    and the last row here is the one the database takes.
    """
    a = world.company
    assert _current_user() == "homeagent_app"
    staff = world.staff_ids["manager"]
    emails = [insert_email(a.id) for _ in range(9)]
    reply = insert_reply(a.id, emails[0], a.association_ids[0], a.unit_ids[0], staff)

    def handling(email_id: UUID, **columns: Any) -> dict[str, Any]:
        return handling_row(a.id, email_id, staff, **columns)

    for constraint, columns in (
        # A kind outside the two, with no reply and no reason, so that the
        # kind alone is what is wrong. The second is the invoice inbox's.
        ("owner_email_handling_kind_check", {"kind": "approved", "reason": None}),
        (
            "owner_email_handling_kind_check",
            {"kind": "recorded_by_hand", "reason": None},
        ),
        ("owner_email_handling_kind_check", {"kind": "", "reason": None}),
        # A replied row with no reply, and a set-aside row with one.
        (
            "owner_email_handling_reply_of_kind_check",
            {**replied(reply), "reply_id": None},
        ),
        ("owner_email_handling_reply_of_kind_check", {"reply_id": reply}),
        # A replied row with a reason, and a set-aside row with none.
        (
            "owner_email_handling_reason_of_kind_check",
            {**replied(reply), "reason": "duplicate"},
        ),
        (
            "owner_email_handling_reason_of_kind_check",
            {**replied(reply), "reason": "other", "note": "A few words"},
        ),
        ("owner_email_handling_reason_of_kind_check", {"reason": None}),
        # A reason outside the five. The second is the invoice inbox's.
        ("owner_email_handling_reason_check", {"reason": "spam"}),
        ("owner_email_handling_reason_check", {"reason": "not_invoice"}),
        ("owner_email_handling_reason_check", {"reason": "Other"}),
        ("owner_email_handling_reason_check", {"reason": ""}),
        # A note goes with `other`, and with nothing else.
        (
            "owner_email_handling_note_check",
            {"reason": "duplicate", "note": "Seen before"},
        ),
        ("owner_email_handling_note_check", {"reason": "other", "note": None}),
        ("owner_email_handling_note_check", {"reason": "other", "note": ""}),
        ("owner_email_handling_note_check", {"reason": "other", "note": "n" * 201}),
        ("owner_email_handling_note_check", {**replied(reply), "note": "A note"}),
    ):
        _refused(constraint, "owner_email_handling", handling(emails[0], **columns))
    for column in ("email_id", "kind", "staff_user_id"):
        _needs_a_value("owner_email_handling", handling(emails[0]), column)

    # Both well-formed shapes are taken: a replied row, a set-aside row
    # for each of the five reasons, and the note of `other` at both ends
    # of its length.
    insert_handling(a.id, emails[0], staff, **replied(reply))
    insert_handling(a.id, emails[1], staff)
    insert_handling(a.id, emails[2], staff, reason="not_for_us")
    insert_handling(a.id, emails[3], staff, reason="answered_another_way")
    insert_handling(a.id, emails[4], staff, reason="duplicate")
    insert_handling(a.id, emails[5], staff, reason="other", note="n" * 200)
    insert_handling(a.id, emails[6], staff, reason="other", note="n")
    set_aside = run_sql(
        "SELECT reason FROM owner_email_handling WHERE reason IS NOT NULL"
    )
    assert sorted(reason for (reason,) in set_aside) == sorted(
        [*owner_mail.SET_ASIDE_REASONS, "other"]
    )

    # An email is finished once, whatever the second row says: set aside
    # again, for another reason, or replied to after it was set aside;
    # and set aside after it was replied to.
    other_reply = insert_reply(
        a.id, emails[1], a.association_ids[0], a.unit_ids[0], staff
    )
    for row in (
        handling(emails[1]),
        handling(emails[1], reason="other", note="Again"),
        handling(emails[1], **replied(other_reply)),
        handling(emails[0]),
        handling(emails[0], **replied(other_reply)),
    ):
        _refused("owner_email_handling_email_uniq", "owner_email_handling", row)
    # A reply finishes one email: a second handling that names it, of an
    # email nobody has finished, is refused.
    _refused(
        "owner_email_handling_reply_uniq",
        "owner_email_handling",
        handling(emails[7], **replied(reply)),
    )
    # Two rows with no reply stand apart: six are stored above.
    assert OwnerEmailHandling.objects.filter(reply_id__isnull=True).count() == 6
    # The same row with a reply no handling names is taken, so the refusal
    # above is the key on the reply and nothing else.
    insert_handling(a.id, emails[7], staff, **replied(other_reply))
    assert OwnerEmailHandling.objects.count() == 8


# --- A row names rows of its own company ------------------------------------------


@pytest.mark.django_db
def test_a_row_names_rows_of_its_own_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=design rule 1's fence at a reference: a reply names an
    email, an association, a home and a staff member of its own company,
    and a handling an email, a reply and a staff member, through each of
    the seven references of one column;
    fails_when=a row of company A that names a row of company B in one of
    the seven columns is accepted, or is refused by anything but that
    column's reference to a row of the same company; a row that names a
    row that does not exist is accepted; or the same row with company A's
    own rows is refused;
    no_claim=company B's rows are one of each table, written by raw SQL,
    and its first association, that association's home and its admin,
    which the fixture made.
    """
    assert _current_user() == "homeagent_app"
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = one_of_each(b.id, b.association_ids[0], b.unit_ids[0], b.admin_id)
    their_rows = correspondence_rows()
    assert [len(rows) for rows in their_rows.values()] == [1, 1, 1]
    set_company(a.id)
    assert correspondence_rows() == {table: [] for table in TABLES}
    staff = world.staff_ids["manager"]
    foreign = {
        "association": b.association_ids[0],
        "unit": b.unit_ids[0],
        "staff_user": b.admin_id,
        **theirs,
    }

    def acceptable(table: str) -> dict[str, Any]:
        """One more row of company A that the database accepts, on an
        email of its own; a handling is of the kind that names a reply."""
        email = insert_email(a.id)
        if table == "owner_reply":
            return reply_row(a.id, email, a.association_ids[0], a.unit_ids[0], staff)
        reply = insert_reply(a.id, email, a.association_ids[0], a.unit_ids[0], staff)
        return handling_row(a.id, email, staff, **replied(reply))

    for child, column, parent in REFERENCES:
        row = acceptable(child)
        # The other company's row is there, and a reference of one column
        # alone would take it.
        _refused(
            f"{child}_{column}_same_company", child, {**row, column: foreign[parent]}
        )
        # A row that exists nowhere.
        _refused(f"{child}_{column}_same_company", child, {**row, column: uuid4()})
        # The same row with its own company's rows is accepted, so each
        # refusal above is the reference and nothing else.
        insert(child, row)
    assert {table: len(rows) for table, rows in correspondence_rows().items()} == {
        "owner_email": 7,
        "owner_reply": 7,
        "owner_email_handling": 3,
    }
    # Nothing of company B was changed by what was tried.
    set_company(b.id)
    assert correspondence_rows() == their_rows


# --- The lists and the lengths ----------------------------------------------------


@pytest.mark.django_db
def test_the_reasons_and_the_kinds_are_one_list_each() -> None:
    """protects=the spec's `SET_ASIDE_REASONS` and the two kinds of a
    handling: the model's two lists, the choices of the payload of
    `set_owner_email_aside` and the database's two checks hold the same
    words in the same order, and the three checks written in SQL name
    words of those lists;
    fails_when=a reason or a kind is added to, taken from or renamed in
    the model, the payload's `Literal` or a check of the migration and not
    in the others, or the lists are not the ones the spec writes out;
    no_claim=the checks are read as the catalog writes them out; which
    rows they refuse is held by the test of a handling above.
    """
    reasons = [
        "no_reply_needed",
        "not_for_us",
        "answered_another_way",
        "duplicate",
        "other",
    ]
    kinds = ["replied", "set_aside"]
    assert reasons == owner_mail.SET_ASIDE_REASONS
    assert kinds == owner_mail.HANDLING_KINDS
    # The payload's choices: the `Literal` of the command's module, which
    # is what the field `reason` is read by.
    assert list(get_args(OwnerSetAsideReason)) == reasons
    assert (
        list(get_args(SetOwnerEmailAsidePayload.model_fields["reason"].annotation))
        == reasons
    )
    # The database's two checks, and the words the three checks written
    # in SQL name.
    quoted = re.compile(r"'([A-Za-z_]*)'::text")
    table = "owner_email_handling"

    def words(name: str) -> list[str]:
        return quoted.findall(_definition(table, f"{table}_{name}_check"))

    assert words("reason") == reasons
    assert words("kind") == kinds
    assert words("reply_of_kind") == ["replied"] == kinds[:1]
    assert words("reason_of_kind") == ["set_aside"] == kinds[1:]
    assert words("note") == ["other"] == reasons[-1:]


@pytest.mark.django_db
def test_an_owners_email_has_the_lengths_of_an_invoice_email() -> None:
    """protects=the spec's "the same lengths": the four lengths of an
    owner's email are those of an invoice email, in the model and in the
    database, and the lengths of a letter, a digest and a note the model
    states are the ones the database holds;
    fails_when=one of the four lengths of `correspondence/models.py` is
    not the one of `agents/models.py`, a check of `owner_email` is not the
    check of `inbound_email` for the same column, or a number of a check
    is not the model's;
    no_claim=the checks are read as the catalog writes them out; which
    rows they refuse is held by the tests above.
    """
    lengths = {
        "source_key": ("MAX_SOURCE_KEY_LENGTH", 200),
        "from_address": ("MAX_FROM_ADDRESS_LENGTH", 320),
        "subject": ("MAX_SUBJECT_LENGTH", 500),
        "body": ("MAX_BODY_LENGTH", 20_000),
    }
    number = re.compile(r"\b[0-9]+\b")

    def numbers(definition: str) -> list[int]:
        return sorted(int(found) for found in number.findall(definition))

    for column, (name, length) in lengths.items():
        assert getattr(owner_mail, name) == getattr(invoice_inbox, name) == length
        ours = _definition("owner_email", f"owner_email_{column}_check")
        theirs = _definition("inbound_email", f"inbound_email_{column}_check")
        assert ours == theirs, column
        assert f"char_length({column})" in ours
        # A subject may be empty: its check holds the one number.
        assert numbers(ours) == ([length] if column == "subject" else [1, length])
    letter = _definition("owner_reply", "owner_reply_letter_check")
    assert "char_length(letter)" in letter
    assert numbers(letter) == [1, owner_mail.MAX_LETTER_LENGTH] == [1, 60_000]
    note = _definition("owner_email_handling", "owner_email_handling_note_check")
    assert "char_length(note)" in note
    assert numbers(note) == [1, owner_mail.MAX_NOTE_LENGTH] == [1, 200]
    assert owner_mail.MAX_NOTE_LENGTH == invoice_inbox.MAX_NOTE_LENGTH
    assert owner_mail.SHA256_LENGTH == len(letter_sha256(LETTER)) == 64


def _refused_as_owner(constraint: str, table: str, row: dict[str, Any]) -> None:
    """The owner role's insert is refused by the constraint with that
    name, and leaves the owner's transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic(using="owner"):
        insert(table, row, "owner")
    assert _constraint(error.value) == constraint, (constraint, row)


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_is_held_to_the_checks_and_the_keys_too() -> None:
    """protects=criterion 1, in its own words: a handling of each kind with
    the other kind's columns is refused, a second handling of an email is
    refused, and a reply whose `letter_sha256` is not its letter's is
    refused, each by the database, as the owner role, which no grant and
    no fence stops;
    fails_when=the owner role can insert a reply with another digest than
    its letter's, or that digest in capitals; a `replied` handling with a
    reason or with no reply, a `set_aside` handling with a reply or with
    no reason, or a note beside a reply; or a second handling of an email
    that has one, of either kind; or the same rows, well formed, are
    refused;
    no_claim=rows written by raw SQL through the owner alias, in a company
    of this test's own; the other tests of this file show the same rules,
    and every length, as the app role.
    """
    ids = _owner_rows()
    assert _current_user("owner") == "homeagent_owner"
    ((association_id, unit_id, staff),) = run_sql(
        "SELECT association_id, unit_id, staff_user_id FROM owner_reply WHERE id = %s",
        [ids["owner_reply"]],
        using="owner",
    )
    finished = ids["owner_email"]
    waiting = insert_email(OWNER_COMPANY, using="owner")

    # A reply whose digest is not its letter's.
    for digest in ("0" * 64, DIGEST, letter_sha256(LETTER).upper()):
        _refused_as_owner(
            "owner_reply_letter_sha256_check",
            "owner_reply",
            reply_row(
                OWNER_COMPANY,
                waiting,
                association_id,
                unit_id,
                staff,
                letter_sha256=digest,
            ),
        )
    reply = insert_reply(
        OWNER_COMPANY, waiting, association_id, unit_id, staff, using="owner"
    )

    def handling(email_id: UUID, **columns: Any) -> dict[str, Any]:
        return handling_row(OWNER_COMPANY, email_id, staff, **columns)

    # A handling of each kind with the other kind's columns, on an email
    # nothing has finished, so that the columns alone are what is wrong.
    for constraint, columns in (
        (
            "owner_email_handling_reason_of_kind_check",
            {**replied(reply), "reason": "no_reply_needed"},
        ),
        (
            "owner_email_handling_reply_of_kind_check",
            {"kind": "replied", "reply_id": None, "reason": None},
        ),
        ("owner_email_handling_reply_of_kind_check", {"reply_id": reply}),
        ("owner_email_handling_reason_of_kind_check", {"reason": None}),
        (
            "owner_email_handling_note_check",
            {**replied(reply), "note": "A made-up note"},
        ),
    ):
        _refused_as_owner(
            constraint, "owner_email_handling", handling(waiting, **columns)
        )

    # A second handling of an email that has one, of either kind.
    for columns in ({}, replied(reply)):
        _refused_as_owner(
            "owner_email_handling_email_uniq",
            "owner_email_handling",
            handling(finished, **columns),
        )

    # What is well formed is taken from the owner role as from any other.
    made = insert("owner_email_handling", handling(waiting, **replied(reply)), "owner")
    assert run_sql(
        "SELECT email_id, kind, reply_id FROM owner_email_handling ORDER BY id",
        using="owner",
    ) == [
        (finished, "replied", ids["owner_reply"]),
        (waiting, "replied", reply),
    ]
    assert made != ids["owner_email_handling"]
    _refused_as_owner(
        "owner_email_handling_email_uniq", "owner_email_handling", handling(waiting)
    )


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_database_holds_a_replys_home_to_its_association(world: World) -> None:
    """protects=the founder's decision of 2026-12-01: a reply's home is a
    home of the reply's association, and the database holds it for every
    role, by the key `unit` has of the company, the association and the
    id, as the command holds it with `wrong_association`; a reply with no
    home names no unit and is taken;
    fails_when=the database accepts a reply that names an association of
    the company and a home of another association of the same company,
    written as the app role or as the owner role, either way round; or
    refuses a reply that names a home with the home's own association, or
    a reply that names no home, with either association;
    no_claim=rows written by raw SQL, around the command: the fixture's
    two associations with a home each as the app role, and a company of
    this test's own with two associations as the owner role. That the
    command refuses first is the test of the second refusal in
    test_refusals.py; that the home is the sender's is the command's
    alone.
    """
    a = world.company
    assert _current_user() == "homeagent_app"
    staff = world.staff_ids["manager"]
    first, second = a.association_ids
    of_the_first, of_the_second = a.unit_ids
    key = "owner_reply_unit_id_same_association"

    # As the app role: a home of the other association, either way round.
    for association_id, unit_id in ((second, of_the_first), (first, of_the_second)):
        _refused(
            key,
            "owner_reply",
            reply_row(a.id, insert_email(a.id), association_id, unit_id, staff),
        )
    # A home with its own association is taken, and so is no home, with
    # either association.
    insert_reply(a.id, insert_email(a.id), first, of_the_first, staff)
    insert_reply(a.id, insert_email(a.id), second, of_the_second, staff)
    insert_reply(a.id, insert_email(a.id), first, None, staff)
    insert_reply(a.id, insert_email(a.id), second, None, staff)
    assert OwnerReply.objects.count() == 4

    # As the owner role, which no grant and no fence stops.
    ids = _owner_rows()
    assert _current_user("owner") == "homeagent_owner"
    ((association_id, unit_id, owner_staff),) = run_sql(
        "SELECT association_id, unit_id, staff_user_id FROM owner_reply WHERE id = %s",
        [ids["owner_reply"]],
        using="owner",
    )
    other = insert(
        "association",
        {
            "company_id": OWNER_COMPANY,
            "name": "Owner Mail Association Two",
            "kind": "hoa",
            "state": "TX",
        },
        "owner",
    )

    def waiting() -> UUID:
        return insert_email(OWNER_COMPANY, using="owner")

    _refused_as_owner(
        key,
        "owner_reply",
        reply_row(OWNER_COMPANY, waiting(), other, unit_id, owner_staff),
    )
    insert_reply(
        OWNER_COMPANY, waiting(), association_id, unit_id, owner_staff, using="owner"
    )
    insert_reply(OWNER_COMPANY, waiting(), other, None, owner_staff, using="owner")
    assert run_sql(
        "SELECT association_id, unit_id FROM owner_reply ORDER BY id", using="owner"
    ) == [
        (association_id, unit_id),
        (association_id, unit_id),
        (other, None),
    ]

"""The table of the Owner reply agent's drafts in the database itself
(criterion 1 of docs/specs/m4-2-2-owner-reply-agent.md, and its section
"The table and its command"): what the agent made of one owner's email.
It is append-only for every role, it is fenced with `FORCE`, a row names
rows of its own company and a home of its own association, and its checks
and keys keep a row well formed: an email is drafted once, a proposal is
named exactly when the draft is proposed and by one draft alone, a reason
is given exactly when the draft needs a person, and `drafted` goes with
`proposed` and with nothing else. Checked with rows written by raw SQL,
around the command. Every test here is rolled back.

The three tables a person's work is made of are test_tables.py's. What the
command refuses is test_log_draft.py's, and what a reading shows of a
draft test_draft_reading.py's.
"""

import importlib
import re
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import (
    DataError,
    IntegrityError,
    NotSupportedError,
    ProgrammingError,
    transaction,
)
from django.db.models import F

from actions.models import PROPOSAL_STATUSES
from actions.tests.world import World
from conftest import TwoCompanies
from correspondence import api as correspondence_api
from correspondence import drafting, status
from correspondence import models as owner_mail
from correspondence.commands import log_owner_reply_draft as log_command
from correspondence.models import OwnerReplyDraft
from correspondence.tests.drafts_support import DISPOSITIONS, PART_RULES
from correspondence.tests.raw_rows import (
    DRAFT_REASON,
    draft_row,
    insert,
    insert_draft,
    insert_email,
    one_of_each,
    proposed,
    the_draft_of,
)
from correspondence.tests.support import DRAFT_TABLE, draft_rows, run_sql
from inspections.tests.raw_rows import an_agent, insert_proposal, insert_unit
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

TABLE = "owner_reply_draft"
# Rows the owner-role tests make for themselves: the owner alias cannot
# see what the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000d7")

# The columns of the table beside the three every table has, with the type
# the database gives each, written out from the spec's table.
COLUMNS = {
    "email_id": "uuid",
    "agent_id": "uuid",
    "association_id": "uuid",
    "unit_id": "uuid",
    "sections_sent": "smallint",
    "outcome": "text",
    "disposition": "text",
    "proposal_id": "uuid",
    "reason": "text",
    "unusable": "jsonb",
    "left_open": "jsonb",
    "model": "text",
    "prompt_version": "text",
    "input_tokens": "bigint",
    "output_tokens": "bigint",
    "cache_read_tokens": "bigint",
    "cache_write_tokens": "bigint",
    # The three of the app's third migration
    # (docs/specs/m4-2-3-owner-reply-repair.md, "The table and its
    # command").
    "repair_calls": "smallint",
    "repaired": "smallint",
    "repair_version": "text",
}
# The three columns the third migration added, which the second migration
# does not create.
THIRD_MIGRATION = {"repair_calls", "repaired", "repair_version"}
# The columns that may hold no value: the home, the proposal, the reason
# and the repair's version. Every other column must hold one.
MAY_BE_EMPTY = {"unit_id", "proposal_id", "reason", "repair_version"}
TOKENS = ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")

# The five references of one column, each to a row of the same company:
# the column and the table it points at, written out from the spec's
# table.
REFERENCES = (
    ("email_id", "owner_email"),
    ("agent_id", "agent"),
    ("association_id", "association"),
    ("unit_id", "unit"),
    ("proposal_id", "proposal"),
)

# Every constraint of the table, by its name, as the catalog has it: the
# definition is what `pg_get_constraintdef` writes out. A constraint that
# goes missing, comes back under another name or with another condition,
# or is added, fails the test that reads these. A reference whose name
# holds eight hexadecimal characters is the one Django makes for a column;
# the one that ends `_same_company` is the migration's, to a row of the
# same company, and is not deferred.
CONSTRAINTS = {
    "owner_reply_draft_pkey": "PRIMARY KEY (id)",
    "owner_reply_draft_company_id_uniq": "UNIQUE (company_id, id)",
    "owner_reply_draft_email_uniq": "UNIQUE (company_id, email_id)",
    "owner_reply_draft_proposal_uniq": "UNIQUE (company_id, proposal_id)",
    "owner_reply_draft_company_id_d3247bb5_fk_company_id": (
        "FOREIGN KEY (company_id) REFERENCES company(id) DEFERRABLE INITIALLY DEFERRED"
    ),
    "owner_reply_draft_email_id_80435ce4_fk_owner_email_id": (
        "FOREIGN KEY (email_id) REFERENCES owner_email(id) "
        "DEFERRABLE INITIALLY DEFERRED"
    ),
    "owner_reply_draft_agent_id_57421375_fk_agent_id": (
        "FOREIGN KEY (agent_id) REFERENCES agent(id) DEFERRABLE INITIALLY DEFERRED"
    ),
    "owner_reply_draft_association_id_0205727e_fk_association_id": (
        "FOREIGN KEY (association_id) REFERENCES association(id) "
        "DEFERRABLE INITIALLY DEFERRED"
    ),
    "owner_reply_draft_unit_id_2de10c42_fk_unit_id": (
        "FOREIGN KEY (unit_id) REFERENCES unit(id) DEFERRABLE INITIALLY DEFERRED"
    ),
    "owner_reply_draft_proposal_id_2675b243_fk_proposal_id": (
        "FOREIGN KEY (proposal_id) REFERENCES proposal(id) "
        "DEFERRABLE INITIALLY DEFERRED"
    ),
    "owner_reply_draft_email_id_same_company": (
        "FOREIGN KEY (company_id, email_id) REFERENCES owner_email(company_id, id)"
    ),
    "owner_reply_draft_agent_id_same_company": (
        "FOREIGN KEY (company_id, agent_id) REFERENCES agent(company_id, id)"
    ),
    "owner_reply_draft_association_id_same_company": (
        "FOREIGN KEY (company_id, association_id) "
        "REFERENCES association(company_id, id)"
    ),
    "owner_reply_draft_unit_id_same_company": (
        "FOREIGN KEY (company_id, unit_id) REFERENCES unit(company_id, id)"
    ),
    "owner_reply_draft_proposal_id_same_company": (
        "FOREIGN KEY (company_id, proposal_id) REFERENCES proposal(company_id, id)"
    ),
    "owner_reply_draft_unit_id_same_association": (
        "FOREIGN KEY (company_id, association_id, unit_id) "
        "REFERENCES unit(company_id, association_id, id)"
    ),
    "owner_reply_draft_outcome_check": (
        "CHECK ((outcome = ANY (ARRAY['proposed'::text, 'needs_person'::text])))"
    ),
    "owner_reply_draft_disposition_check": (
        "CHECK ((disposition = ANY (ARRAY['drafted'::text, "
        "'nothing_to_cite'::text, 'nothing_usable'::text, 'invalid_answer'::text, "
        "'refused'::text, 'truncated'::text, 'unparsed'::text, 'too_large'::text, "
        "'tag_in_text'::text, 'blocked'::text])))"
    ),
    "owner_reply_draft_sections_sent_check": "CHECK ((sections_sent >= 0))",
    "owner_reply_draft_tokens_check": (
        "CHECK (((input_tokens >= 0) AND (output_tokens >= 0) "
        "AND (cache_read_tokens >= 0) AND (cache_write_tokens >= 0)))"
    ),
    "owner_reply_draft_proposal_check": (
        "CHECK (((outcome = 'proposed'::text) = (proposal_id IS NOT NULL)))"
    ),
    "owner_reply_draft_reason_check": (
        "CHECK ((((outcome = 'needs_person'::text) = (reason IS NOT NULL)) AND "
        "((reason IS NULL) OR ((char_length(reason) >= 1) AND "
        "(char_length(reason) <= 500)))))"
    ),
    "owner_reply_draft_drafted_check": (
        "CHECK (((outcome = 'proposed'::text) = (disposition = 'drafted'::text)))"
    ),
    "owner_reply_draft_unusable_check": (
        "CHECK ((jsonb_typeof(unusable) = 'array'::text))"
    ),
    "owner_reply_draft_left_open_check": (
        "CHECK ((jsonb_typeof(left_open) = 'array'::text))"
    ),
    "owner_reply_draft_model_check": (
        "CHECK ((((char_length(model) >= 1) AND (char_length(model) <= 200)) AND "
        "((char_length(prompt_version) >= 1) AND "
        "(char_length(prompt_version) <= 200))))"
    ),
    # The three checks of the app's third migration.
    "owner_reply_draft_repair_calls_check": (
        "CHECK (((repair_calls >= 0) AND (repair_calls <= 3)))"
    ),
    "owner_reply_draft_repaired_check": (
        "CHECK (((repaired >= 0) AND (repaired <= repair_calls)))"
    ),
    "owner_reply_draft_repair_version_check": (
        "CHECK ((((repair_calls = 0) AND (repair_version IS NULL)) OR "
        "((repair_calls > 0) AND (repair_version IS NOT NULL) AND "
        "(length(repair_version) >= 1) AND (length(repair_version) <= 200))))"
    ),
}
# The two triggers of the table, by their names, with the bits of their
# types: 1 for each row, 2 for before, 8 for a delete, 16 for an update
# and 32 for a truncate.
TRIGGERS = {
    "owner_reply_draft_immutable": 1 + 2 + 8 + 16,
    "owner_reply_draft_no_truncate": 2 + 32,
}
# Every index of the table, by its name: one for each key, and the one
# Django gives each of its references, the company's among them.
INDEXES = {
    "owner_reply_draft_pkey",
    "owner_reply_draft_company_id_uniq",
    "owner_reply_draft_email_uniq",
    "owner_reply_draft_proposal_uniq",
    "owner_reply_draft_company_id_d3247bb5",
    "owner_reply_draft_email_id_80435ce4",
    "owner_reply_draft_agent_id_57421375",
    "owner_reply_draft_association_id_0205727e",
    "owner_reply_draft_unit_id_2de10c42",
    "owner_reply_draft_proposal_id_2675b243",
}

# A few changes of a row's own columns, beside the changes every table is
# tried with. Some would leave a row no check refuses and some a row a
# check refuses: none is carried out.
CHANGES = (
    "reason = 'Another reason.'",
    "outcome = 'proposed'",
    "disposition = 'blocked'",
    "proposal_id = NULL",
    "unit_id = NULL",
    "unusable = '[]'::jsonb",
    "left_open = '[\"Another point\"]'::jsonb",
    "model = 'another-model'",
    "input_tokens = 1",
)

EMAIL_UNIQ = "owner_reply_draft_email_uniq"
PROPOSAL_UNIQ = "owner_reply_draft_proposal_uniq"
PROPOSAL_CHECK = "owner_reply_draft_proposal_check"
REASON_CHECK = "owner_reply_draft_reason_check"
DRAFTED_CHECK = "owner_reply_draft_drafted_check"
OUTCOME_CHECK = "owner_reply_draft_outcome_check"
DISPOSITION_CHECK = "owner_reply_draft_disposition_check"
UNUSABLE_CHECK = "owner_reply_draft_unusable_check"
LEFT_OPEN_CHECK = "owner_reply_draft_left_open_check"
MODEL_CHECK = "owner_reply_draft_model_check"
TOKENS_CHECK = "owner_reply_draft_tokens_check"
SECTIONS_CHECK = "owner_reply_draft_sections_sent_check"
SAME_ASSOCIATION = "owner_reply_draft_unit_id_same_association"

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


def _refused(constraint: str, row: dict[str, Any], using: str = "default") -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic(using=using):
        insert(TABLE, row, using)
    assert _constraint(error.value) == constraint, (constraint, row)


def _needs_a_value(row: dict[str, Any], column: str) -> None:
    """The row with no value in that column is refused since the column
    must hold one, and by no check; the transaction stays usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert(TABLE, {**row, column: None})
    assert _constraint(error.value) is None, column
    assert _column(error.value) == column, column
    assert "null value" in str(error.value)


def _definition(name: str) -> str:
    """A constraint's definition, as the catalog writes it out."""
    ((definition,),) = run_sql(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conname = %s AND conrelid = %s::regclass",
        [name, TABLE],
    )
    return str(definition)


def _words(definition: str) -> list[str]:
    """The quoted words of a check's definition, in its order."""
    return re.findall(r"'([^']*)'::text", definition)


def _owner_rows() -> tuple[UUID, UUID, UUID]:
    """A company with one association and one home, one row of each of the
    app's four tables, and the agent the draft names, written through the
    owner alias, which the fixtures' uncommitted rows are invisible to:
    the association, the home, and the email that holds the draft."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Draft Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = insert(
        "association",
        {
            "company_id": OWNER_COMPANY,
            "name": "Owner Draft Association",
            "kind": "hoa",
            "state": "TX",
        },
        "owner",
    )
    unit_id = insert_unit(OWNER_COMPANY, association_id, "1", "owner")
    made = one_of_each(OWNER_COMPANY, association_id, unit_id, using="owner")
    return association_id, unit_id, made["owner_email"]


# --- What the migration gives the table (criterion 1) ------------------------------


@pytest.mark.django_db
def test_the_table_is_what_the_migration_gives_it() -> None:
    """protects=criterion 1 and the section "The table and its command":
    `owner_reply_draft` exists with the columns the spec gives it and has
    what the second migration gives it: the two append-only triggers, on
    the function the first migration made; the app role's `SELECT` and
    `INSERT` and nothing else; the fence, forced; and every constraint, by
    its name and as the catalog writes it out: its keys, its checks, its
    five references of one column to a row of the same company beside the
    references Django makes, and the key that holds its home to its
    association; and no index beyond those of its keys and of its
    references;
    fails_when=the table, a column, a trigger, a grant, the fence or its
    forcing, a key, a check or a reference is missing, is under another
    name or is another, as a check with a wider condition is; a column
    that must hold a value may be empty; a constraint, a trigger or an
    index was added; or the fence test's two lists do not hold the table
    and its five references;
    no_claim=the catalog is read, in the form PostgreSQL 18 writes a
    definition out; what each constraint refuses is held by the other
    tests of this file.
    """
    assert TABLE == DRAFT_TABLE == OwnerReplyDraft._meta.db_table
    assert run_sql(
        "SELECT table_name FROM information_schema.tables "
        "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
        "AND table_name = %s",
        [TABLE],
    ) == [(TABLE,)]

    # The columns, their types, and which of them may hold no value.
    columns: dict[str, str] = {}
    may_be_empty = set()
    for column, kind, nullable in run_sql(
        "SELECT column_name, data_type, is_nullable "
        "FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = %s",
        [TABLE],
    ):
        columns[column] = kind
        if nullable == "YES":
            may_be_empty.add(column)
    assert columns == {
        "id": "uuid",
        "created_at": "timestamp with time zone",
        "company_id": "uuid",
        **COLUMNS,
    }
    assert may_be_empty == MAY_BE_EMPTY

    # The triggers, each enabled, on the function the first migration
    # made for its three tables.
    triggers: dict[str, int] = {}
    for name, enabled, function, kind in run_sql(
        "SELECT tgname, tgenabled::text, p.proname, tgtype "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid = %s::regclass AND NOT tgisinternal",
        [TABLE],
    ):
        assert (enabled, function) == ("O", "correspondence_append_only"), name
        triggers[name] = kind
    assert triggers == TRIGGERS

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
    held = [
        privilege
        for privilege in privileges
        if run_sql(
            "SELECT has_table_privilege('homeagent_app', %s, %s)", [TABLE, privilege]
        )
        == [(True,)]
    ]
    assert held == ["SELECT", "INSERT"]
    for privilege in ("UPDATE", "REFERENCES"):
        assert run_sql(
            "SELECT has_any_column_privilege('homeagent_app', %s, %s)",
            [TABLE, privilege],
        ) == [(False,)], privilege
    assert run_sql(
        "SELECT privilege_type FROM information_schema.role_table_grants "
        "WHERE table_name = %s AND grantee = 'homeagent_app' ORDER BY 1",
        [TABLE],
    ) == [("INSERT",), ("SELECT",)]

    # The fence, forced, with one policy for every statement.
    assert run_sql(
        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class WHERE relname = %s",
        [TABLE],
    ) == [(True, True)]
    assert run_sql(
        "SELECT policyname, cmd, permissive, qual = with_check, qual LIKE %s "
        "FROM pg_policies WHERE tablename = %s",
        ["%company_id = %app.company_id%", TABLE],
    ) == [("tenant_isolation", "ALL", "PERMISSIVE", True, True)]

    # Every constraint, by its name, as the catalog writes it out.
    # PostgreSQL 18 lists a column that must hold a value as a constraint
    # of the kind `n`: those are read above, and are left out here.
    constraints = {
        name: definition
        for name, definition in run_sql(
            "SELECT c.conname, pg_get_constraintdef(c.oid) FROM pg_constraint c "
            "WHERE c.conrelid = %s::regclass AND c.contype <> 'n'",
            [TABLE],
        )
    }
    assert sorted(constraints) == sorted(CONSTRAINTS)
    assert constraints == CONSTRAINTS
    assert len(CONSTRAINTS) == 29
    # The five references to a row of the same company are among them,
    # each under the name of its column, and each beside the reference
    # Django makes for that column alone.
    for column, parent in REFERENCES:
        assert CONSTRAINTS[f"{TABLE}_{column}_same_company"] == (
            f"FOREIGN KEY (company_id, {column}) REFERENCES {parent}(company_id, id)"
        )
        assert (
            sum(
                definition.startswith(f"FOREIGN KEY ({column}) REFERENCES {parent}(id)")
                for definition in CONSTRAINTS.values()
            )
            == 1
        ), column
    assert len(REFERENCES) == len(set(REFERENCES)) == 5
    assert sum(name.endswith("_same_company") for name in CONSTRAINTS) == 5

    # The fence test knows the table, with no row for a company of the
    # fixture, and its five references.
    assert FENCED_TABLES[TABLE] == ("company_id", 0)
    assert {
        reference for reference in SAME_COMPANY_REFERENCES if reference[0] == TABLE
    } == {(TABLE, column, parent) for column, parent in REFERENCES}

    # No index beyond one for each key and the one Django gives each of
    # its references, the company's among them.
    assert {
        name
        for (name,) in run_sql(
            "SELECT indexname FROM pg_indexes WHERE tablename = %s", [TABLE]
        )
    } == INDEXES
    # A key of two columns takes two rows with no value in the second for
    # two rows: two drafts with no proposal stand apart.
    assert run_sql(
        "SELECT indnullsnotdistinct FROM pg_index "
        "WHERE indexrelid = 'owner_reply_draft_proposal_uniq'::regclass"
    ) == [(False,)]


# --- Append-only (criterion 1) ----------------------------------------------------


@pytest.mark.django_db
def test_the_app_role_cannot_change_a_draft(world: World) -> None:
    """protects=criterion 1 and rule 7 of the piece: a draft is never
    changed or deleted, and the app cannot change or remove one through
    the database;
    fails_when=an `UPDATE`, a `DELETE` or a `TRUNCATE` of the table, or a
    lock of its rows for an update, is accepted for the app role, by raw
    SQL or through the ORM, as when `UPDATE` is granted again, or is
    refused by anything but the role's missing privilege on that very
    table; or a row is not as it was afterwards;
    no_claim=two rows written by raw SQL, one that needs a person and one
    that waits as a proposal; the owner role is in the next two tests, and
    the grants themselves in the one above.
    """
    assert _current_user() == "homeagent_app"
    company = world.company
    association_id = world.association_id
    needs_person = insert_draft(
        company.id, insert_email(company.id), company.agent_id, association_id
    )
    waits = insert_draft(
        company.id,
        insert_email(company.id),
        company.agent_id,
        association_id,
        unit_id=company.unit_ids[0],
        **proposed(insert_proposal(company.id, company.agent_id)),
    )
    stored = draft_rows()
    assert [row[0] for row in stored] == [needs_person, waits]
    for row_id in (needs_person, waits):
        attempts: list[tuple[str, list[Any]]] = [
            (f"UPDATE {TABLE} SET created_at = now()", []),
            (f"UPDATE {TABLE} SET company_id = company_id", []),
            *((f"UPDATE {TABLE} SET {change}", []) for change in CHANGES),
            (f"UPDATE {TABLE} SET created_at = now() WHERE id = %s", [row_id]),
            (f"DELETE FROM {TABLE}", []),
            (f"DELETE FROM {TABLE} WHERE id = %s", [row_id]),
            (f"TRUNCATE {TABLE}", []),
            (f"TRUNCATE {TABLE} CASCADE", []),
            # A row's lock for an update needs the right to update.
            (f"SELECT id FROM {TABLE} FOR UPDATE", []),
        ]
        for sql, params in attempts:
            with (
                pytest.raises(
                    ProgrammingError, match=f"permission denied for table {TABLE}\n?$"
                ),
                transaction.atomic(),
            ):
                run_sql(sql, params)
    manager = OwnerReplyDraft.objects
    with (
        pytest.raises(ProgrammingError, match="permission denied"),
        transaction.atomic(),
    ):
        manager.update(company_id=F("company_id"))
    for row_id in (needs_person, waits):
        row = manager.get(pk=row_id)
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            row.save()
    # Nothing references a draft: the ORM's delete gets as far as the
    # database, which refuses the app role.
    with (
        pytest.raises(ProgrammingError, match="permission denied"),
        transaction.atomic(),
    ):
        manager.all().delete()
    assert draft_rows() == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_a_draft_cannot_be_changed_by_the_owner_role() -> None:
    """protects=criterion 1: a draft cannot be changed or deleted even by
    the role that holds every privilege, and that role, too, reads a draft
    only inside its company's fence;
    fails_when=the table lacks the trigger that refuses an `UPDATE` or a
    `DELETE`, so that the owner role's statement is carried out, the
    trigger does not say which table and which statement it refused, or
    the fence is not forced, so that the owner role reads the row with
    another company set;
    no_claim=one row written through the owner alias, in this test; the
    owner role can still drop a trigger.
    """
    _, _, email_id = _owner_rows()
    assert _current_user("owner") == "homeagent_owner"
    row_id = the_draft_of(email_id, "owner")
    stored = draft_rows("owner")
    assert [row[0] for row in stored] == [row_id]
    # The fence is forced: the owner role, too, reads the row only with
    # the row's own company set.
    set_company(uuid4(), using="owner")
    assert draft_rows("owner") == []
    set_company(None, using="owner")
    assert draft_rows("owner") == []
    set_company(OWNER_COMPANY, using="owner")
    assert draft_rows("owner") == stored
    attempts = [
        ("UPDATE", f"UPDATE {TABLE} SET created_at = now() WHERE id = %s"),
        ("UPDATE", f"UPDATE {TABLE} SET company_id = company_id WHERE id = %s"),
        *(
            ("UPDATE", f"UPDATE {TABLE} SET {change} WHERE id = %s")
            for change in CHANGES
        ),
        ("DELETE", f"DELETE FROM {TABLE} WHERE id = %s"),
    ]
    for statement, sql in attempts:
        with (
            pytest.raises(
                ProgrammingError,
                match=f"^{TABLE} is append-only: {statement} is not allowed",
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [row_id], using="owner")
    # The statements did find a row: with nothing to touch they pass,
    # because a row-level trigger fires once per row.
    assert run_sql(f"DELETE FROM {TABLE} WHERE id = %s", [uuid4()], "owner") == []
    assert (
        run_sql(
            f"UPDATE {TABLE} SET created_at = now() WHERE id = %s", [uuid4()], "owner"
        )
        == []
    )
    # With no row named, too.
    for statement, sql in (
        ("UPDATE", f"UPDATE {TABLE} SET created_at = now()"),
        ("DELETE", f"DELETE FROM {TABLE}"),
    ):
        with (
            pytest.raises(
                ProgrammingError,
                match=f"^{TABLE} is append-only: {statement} is not allowed",
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    assert draft_rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_cannot_truncate_the_table() -> None:
    """protects=criterion 1: the table cannot be emptied, even by the role
    that holds every privilege; and a table it references is not emptied
    without it;
    fails_when=a `TRUNCATE` of the table, alone, with `CASCADE` or with
    the emails it references, is carried out for the owner role, or is
    refused by anything but the table's own trigger; or a `TRUNCATE` of
    `owner_email` with the two tables of the first piece that reference
    it, and without this one, is refused by anything but the reference to
    it;
    no_claim=the owner role can still drop a trigger. The table also
    references `agent`, `association`, `unit` and `proposal`, none of
    which has a trigger a truncate could reach: no test of the server
    truncates one (sign-off rule 10).
    """
    # No fixture and no insert in this test: a TRUNCATE in the transaction
    # of an insert fails earlier, on pending trigger events.
    assert _current_user("owner") == "homeagent_owner"
    for sql in (
        f"TRUNCATE {TABLE}",
        f"TRUNCATE {TABLE} CASCADE",
        f"TRUNCATE {TABLE}, owner_email_handling, owner_reply, owner_email",
    ):
        with (
            pytest.raises(
                ProgrammingError,
                match=f"^{TABLE} is append-only: TRUNCATE is not allowed",
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # An email is referenced by a draft: without the drafts' table
    # PostgreSQL refuses before it asks any trigger, and says which table
    # stands in the way.
    with (
        pytest.raises(NotSupportedError, match="foreign key") as stopped,
        transaction.atomic(using="owner"),
    ):
        run_sql(
            "TRUNCATE owner_email, owner_reply, owner_email_handling", using="owner"
        )
    assert f'Table "{TABLE}" references "owner_email"' in str(stopped.value)
    # Nothing references a draft: no table needs to be named with it.
    assert (
        run_sql(
            "SELECT conrelid::regclass::text FROM pg_constraint "
            "WHERE contype = 'f' AND confrelid = %s::regclass",
            [TABLE],
            "owner",
        )
        == []
    )


# --- A row keeps the rules of the spec's table ------------------------------------


@pytest.mark.django_db
def test_the_database_refuses_a_draft_that_is_not_well_formed(world: World) -> None:
    """protects=criterion 1 and the spec's table of the columns: an email
    is drafted once; a proposal is named exactly when the outcome is
    `proposed`, and by one draft alone; a reason of 1 to 500 characters is
    given exactly when the outcome is `needs_person`; the outcome is
    `proposed` exactly when the disposition is `drafted`; the outcome and
    the disposition are of their lists; `unusable` and `left_open` are
    arrays; the model and the version are 1 to 200 characters each; and no
    count is below zero;
    fails_when=the database accepts a second draft of an email, of either
    outcome; a `proposed` draft with no proposal or a `needs_person` draft
    with one; a `needs_person` draft with no reason, with an empty one or
    with one of 501 characters, or a `proposed` draft with one; `drafted`
    with `needs_person`, or another disposition with `proposed`; a second
    draft that names a proposal another names; an outcome or a disposition
    outside its list, in another case too; `unusable` or `left_open` that
    is a JSON null, an object, a text, a number or a boolean, or no value;
    a model or a version of no character or of 201; a count of tokens or
    of sections below zero, or a count of sections past what the column
    holds; or a column that must hold a value with none; refuses one of
    them by another constraint than its own; or refuses the same row well
    formed, a reason and a model at their limits among them;
    no_claim=rows written by raw SQL as the app role, inside the company's
    fence, each wrong in one thing; the owner role is the next test. That
    a part named in `unusable` has a rule of the list, and that a point is
    1 to 200 characters, are the command's payload's to hold, in
    test_log_draft.py.
    """
    assert _current_user() == "homeagent_app"
    a = world.company
    agent = a.agent_id
    first, second = a.association_ids

    def email() -> UUID:
        return insert_email(a.id)

    def proposal() -> UUID:
        return insert_proposal(a.id, agent)

    def row(**columns: Any) -> dict[str, Any]:
        """A draft of an email of its own that needs a person, which the
        database accepts, with those columns in the place of its own."""
        return draft_row(a.id, email(), agent, first, **columns)

    def waits(**columns: Any) -> dict[str, Any]:
        """The same, of the other outcome: it waits as a proposal of its
        own."""
        return row(**{**proposed(proposal()), **columns})

    # --- An email is drafted once ---------------------------------------------
    taken = email()
    insert_draft(a.id, taken, agent, first)
    _refused(EMAIL_UNIQ, draft_row(a.id, taken, agent, first))
    _refused(EMAIL_UNIQ, draft_row(a.id, taken, agent, second, **proposed(proposal())))

    # --- A proposal exactly when the draft is proposed -------------------------
    _refused(PROPOSAL_CHECK, waits(proposal_id=None))
    _refused(PROPOSAL_CHECK, row(proposal_id=proposal()))
    # A proposal is named by one draft. Two drafts with none stand apart.
    shared = proposal()
    insert(TABLE, waits(proposal_id=shared))
    _refused(PROPOSAL_UNIQ, waits(proposal_id=shared))
    insert(TABLE, row())
    insert(TABLE, row())

    # --- A reason exactly when the draft needs a person ------------------------
    _refused(REASON_CHECK, row(reason=None))
    _refused(REASON_CHECK, waits(reason=DRAFT_REASON))
    _refused(REASON_CHECK, row(reason=""))
    _refused(REASON_CHECK, row(reason="r" * 501))
    insert(TABLE, row(reason="r"))
    insert(TABLE, row(reason="r" * 500))
    # The length is of characters and not of bytes.
    insert(TABLE, row(reason=TWO_BYTES * 500))
    _refused(REASON_CHECK, row(reason=TWO_BYTES * 501))

    # --- `drafted` goes with `proposed`, and with nothing else ----------------
    assert DISPOSITIONS[0] == "drafted"
    _refused(DRAFTED_CHECK, row(disposition="drafted"))
    for disposition in DISPOSITIONS[1:]:
        _refused(DRAFTED_CHECK, waits(disposition=disposition))
        insert(TABLE, row(disposition=disposition))
    insert(TABLE, waits())

    # --- The outcome and the disposition are of their lists -------------------
    for outcome in ("executed", "Proposed", "", "nothing_found"):
        # No proposal, no reason and a disposition other than `drafted`:
        # every other check holds for this row.
        _refused(
            OUTCOME_CHECK, row(outcome=outcome, disposition="blocked", reason=None)
        )
    for disposition in ("declined", "Drafted", "", "read_nothing"):
        _refused(DISPOSITION_CHECK, row(disposition=disposition))

    # --- The parts left out and the points left open are arrays ---------------
    for column, check in (("unusable", UNUSABLE_CHECK), ("left_open", LEFT_OPEN_CHECK)):
        for not_an_array in ("null", "{}", '"a made-up text"', "3", "true"):
            _refused(check, row(**{column: not_an_array}))
        _needs_a_value(row(), column)
    insert(
        TABLE,
        row(
            unusable=[{"part": 1, "rule": "no_source", "point": None}],
            left_open=["A made-up point"],
        ),
    )

    # --- The model and the version ---------------------------------------------
    for column in ("model", "prompt_version"):
        _refused(MODEL_CHECK, row(**{column: ""}))
        _refused(MODEL_CHECK, row(**{column: "m" * 201}))
        insert(TABLE, row(**{column: "m" * 200}))
        insert(TABLE, row(**{column: "m"}))

    # --- No count is below zero -------------------------------------------------
    for column in TOKENS:
        _refused(TOKENS_CHECK, row(**{column: -1}))
        insert(TABLE, row(**{column: 10**12}))
    _refused(SECTIONS_CHECK, row(sections_sent=-1))
    insert(TABLE, row(sections_sent=32_767))
    # Past what a smallint holds the database refuses the value itself.
    with pytest.raises(DataError, match="out of range"), transaction.atomic():
        insert(TABLE, row(sections_sent=32_768))

    # --- Every column but the four must hold a value ----------------------------
    for column in sorted(set(COLUMNS) - MAY_BE_EMPTY):
        _needs_a_value(row(), column)

    # What was accepted is what stands: 1 of the first block, 3 of the
    # second, 3 of the reasons, 9 and 1 of the dispositions, 1 with its
    # arrays, 4 of the model, 4 of the tokens and 1 of the sections.
    assert OwnerReplyDraft.objects.count() == 27
    assert OwnerReplyDraft.objects.filter(outcome="proposed").count() == 2


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_is_held_to_the_checks_and_the_keys_too() -> None:
    """protects=criterion 1, in its own words: a second draft of an email,
    a `proposed` draft with no proposal, a `needs_person` draft with one,
    a draft with no reason that needs a person, and a unit of another
    association are each refused by the database, as the owner role, which
    no grant and no fence stops;
    fails_when=the owner role can insert one of the five; one is refused
    by another constraint than its own; or the same rows, well formed, are
    refused: a draft that waits as a proposal with a home of its own
    association, and one that needs a person;
    no_claim=rows written by raw SQL through the owner alias, in a company
    of this test's own; the test above shows the same rules, and every
    other check, as the app role.
    """
    association_id, unit_id, finished = _owner_rows()
    assert _current_user("owner") == "homeagent_owner"
    agent = an_agent(OWNER_COMPANY, "owner")
    other = insert(
        "association",
        {
            "company_id": OWNER_COMPANY,
            "name": "Owner Draft Association Two",
            "kind": "hoa",
            "state": "TX",
        },
        "owner",
    )

    def row(**columns: Any) -> dict[str, Any]:
        email_id = insert_email(OWNER_COMPANY, using="owner")
        return draft_row(OWNER_COMPANY, email_id, agent, association_id, **columns)

    def proposal() -> UUID:
        return insert_proposal(OWNER_COMPANY, agent, using="owner")

    # A second draft of an email that has one.
    _refused(
        EMAIL_UNIQ, draft_row(OWNER_COMPANY, finished, agent, association_id), "owner"
    )
    # A `proposed` draft with no proposal.
    _refused(
        PROPOSAL_CHECK, row(**{**proposed(proposal()), "proposal_id": None}), "owner"
    )
    # A `needs_person` draft with one.
    _refused(PROPOSAL_CHECK, row(proposal_id=proposal()), "owner")
    # A draft with no reason that needs a person.
    _refused(REASON_CHECK, row(reason=None), "owner")
    # A unit of another association.
    _refused(SAME_ASSOCIATION, row(association_id=other, unit_id=unit_id), "owner")

    # What is well formed is taken from the owner role as from any other.
    waits = insert(TABLE, row(unit_id=unit_id, **proposed(proposal())), "owner")
    needs_person = insert(TABLE, row(association_id=other), "owner")
    assert run_sql(
        f"SELECT id, outcome, association_id, unit_id FROM {TABLE} ORDER BY id",
        using="owner",
    ) == [
        (the_draft_of(finished, "owner"), "needs_person", association_id, None),
        (waits, "proposed", association_id, unit_id),
        (needs_person, "needs_person", other, None),
    ]


@pytest.mark.django_db
def test_the_database_holds_a_drafts_home_to_its_association(world: World) -> None:
    """protects=the spec's table: the home whose sheet was sent is a home
    of the association whose sections were sent, and the database holds
    it, by the key `unit` has of the company, the association and the id,
    as `owner_reply` holds its own; a draft with no home names no unit
    and is taken;
    fails_when=the database accepts a draft that names an association of
    the company and a home of another association of the same company,
    either way round; or refuses a draft that names a home with the home's
    own association, or a draft that names no home, with either
    association;
    no_claim=rows written by raw SQL as the app role, around the command:
    the fixture's two associations with a home each; the owner role is in
    the test above. That the command refuses first, as
    `wrong_association`, is test_log_draft.py's.
    """
    a = world.company
    assert _current_user() == "homeagent_app"
    first, second = a.association_ids
    of_the_first, of_the_second = a.unit_ids

    def row(association_id: UUID, unit_id: UUID | None) -> dict[str, Any]:
        return draft_row(
            a.id, insert_email(a.id), a.agent_id, association_id, unit_id=unit_id
        )

    for association_id, unit_id in ((second, of_the_first), (first, of_the_second)):
        _refused(SAME_ASSOCIATION, row(association_id, unit_id))
    taken: list[tuple[UUID, UUID | None]] = [
        (first, of_the_first),
        (second, of_the_second),
        (first, None),
        (second, None),
    ]
    for association_id, home in taken:
        insert(TABLE, row(association_id, home))
    assert list(
        OwnerReplyDraft.objects.order_by("id").values_list("association_id", "unit_id")
    ) == [
        (first, of_the_first),
        (second, of_the_second),
        (first, None),
        (second, None),
    ]


@pytest.mark.django_db
def test_a_draft_names_rows_of_its_own_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=design rule 1's fence at a reference: a draft names an
    email, an agent, an association, a home and a proposal of its own
    company, through each of the five references of one column;
    fails_when=a draft of company A that names a row of company B in one
    of the five columns is accepted, or is refused by anything but that
    column's reference to a row of the same company; a draft that names a
    row that does not exist is accepted; or the same draft with company
    A's own rows is refused;
    no_claim=company B's rows are its email, written by raw SQL, and its
    agent, its first association, that association's home and its
    proposal, which the fixture made.
    """
    assert _current_user() == "homeagent_app"
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = one_of_each(b.id, b.association_ids[0], b.unit_ids[0], b.admin_id)
    their_rows = draft_rows()
    assert len(their_rows) == 1
    set_company(a.id)
    assert draft_rows() == []
    foreign = {
        "owner_email": theirs["owner_email"],
        "agent": b.agent_id,
        "association": b.association_ids[0],
        "unit": b.unit_ids[0],
        "proposal": b.proposal_id,
    }

    def acceptable() -> dict[str, Any]:
        """One more draft of company A that the database accepts, on an
        email of its own: it waits as a proposal of its own and names the
        fixture's first home, so that every one of the five columns holds
        a row of company A."""
        return draft_row(
            a.id,
            insert_email(a.id),
            a.agent_id,
            a.association_ids[0],
            unit_id=a.unit_ids[0],
            **proposed(insert_proposal(a.id, a.agent_id)),
        )

    for column, parent in REFERENCES:
        row = acceptable()
        # The other company's row is there, and a reference of one column
        # alone would take it.
        _refused(f"{TABLE}_{column}_same_company", {**row, column: foreign[parent]})
        # A row that exists nowhere.
        _refused(f"{TABLE}_{column}_same_company", {**row, column: uuid4()})
        # The same row with its own company's rows is accepted, so each
        # refusal above is the reference and nothing else.
        insert(TABLE, row)
    assert len(draft_rows()) == 5
    # Nothing of company B was changed by what was tried.
    set_company(b.id)
    assert draft_rows() == their_rows


@pytest.mark.django_db
def test_neither_company_reads_the_others_drafts(two_companies: TwoCompanies) -> None:
    """protects=design rule 1's fence and ledger rule 8 for the table: a
    company reads and writes only its own drafts, by raw SQL and through
    the ORM;
    fails_when=with one company set, a draft of the other is returned
    from the table, when all rows are asked for, when the other's row is
    asked for by its id, by its company or by a row it names, by raw SQL
    or through the model; a copy of the other company's row can be
    written from here, by raw SQL or through the model; a row of either
    is read with no company set; or the fixture's companies hold a draft
    before this test writes one;
    no_claim=two companies of the fixture, each given one draft by raw
    SQL, which names its email, its agent and its first association; the
    readings and the command are other tests'.
    """
    a, b = two_companies.a, two_companies.b
    assert _current_user() == "homeagent_app"
    assert FENCED_TABLES[TABLE] == ("company_id", 0)
    made: dict[UUID, UUID] = {}
    names: dict[UUID, dict[str, UUID]] = {}
    for company in (a, b):
        set_company(company.id)
        assert draft_rows() == []
        email_id = one_of_each(
            company.id, company.association_ids[0], company.unit_ids[0]
        )["owner_email"]
        made[company.id] = the_draft_of(email_id)
        names[company.id] = {
            "email_id": email_id,
            "agent_id": company.agent_id,
            "association_id": company.association_ids[0],
        }

    manager = OwnerReplyDraft.objects
    for company, other in ((a, b), (b, a)):
        # What the other company holds, read as that company: its row as
        # the model gives it, to be tried from this company below.
        set_company(other.id)
        the_others = draft_rows()
        (copy,) = manager.values()
        assert (copy["id"], copy["company_id"]) == (made[other.id], other.id)
        del copy["id"], copy["created_at"]

        set_company(company.id)
        own = draft_rows()
        assert [row[0] for row in own] == [made[company.id]]
        assert run_sql(f"SELECT id, company_id FROM {TABLE}") == [
            (made[company.id], company.id)
        ]
        for column, value in (
            ("id", made[other.id]),
            ("company_id", other.id),
            *names[other.id].items(),
        ):
            assert (
                run_sql(f"SELECT 1 FROM {TABLE} WHERE {column} = %s", [value]) == []
            ), column
            assert not manager.filter(**{column: value}).exists(), column
        assert list(manager.values_list("id", "company_id")) == [
            (made[company.id], company.id)
        ]
        with pytest.raises(OwnerReplyDraft.DoesNotExist):
            manager.get(pk=made[other.id])
        # A copy of the other company's row cannot be written from here,
        # by raw SQL or through the ORM.
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            insert(
                TABLE,
                draft_row(
                    other.id,
                    names[other.id]["email_id"],
                    names[other.id]["agent_id"],
                    names[other.id]["association_id"],
                ),
            )
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            manager.create(**copy)
        # A draft found by what it names leads only to rows of this
        # company.
        draft = manager.select_related("email", "agent", "association").get()
        assert {
            draft.company_id,
            draft.email.company_id,
            draft.agent.company_id,
            draft.association.company_id,
        } == {company.id}
        # Nothing of either company was changed by what was tried.
        assert draft_rows() == own
        set_company(other.id)
        assert draft_rows() == the_others

    # With no company set, no row of either.
    set_company(None)
    assert run_sql(f"SELECT 1 FROM {TABLE}") == []
    assert not manager.exists()
    for company in (a, b):
        assert not manager.filter(pk=made[company.id]).exists()


# --- The lists and the lengths ----------------------------------------------------


def _choices(schema: Any, name: str) -> tuple[str, ...]:
    """The words a field of a schema or of a payload takes, in its order:
    those of its `Literal`, with a `None` beside them left out."""
    annotation = schema.model_fields[name].annotation
    found = get_args(annotation)
    if all(isinstance(word, str) for word in found):
        return tuple(found)
    (literal,) = [one for one in found if one is not type(None)]
    return tuple(get_args(literal))


@pytest.mark.django_db
def test_the_words_of_a_draft_are_one_list_each() -> None:
    """protects=the spec's two outcomes, ten dispositions and ten rules of
    a part: the model's lists, the choices of the payload of
    `log_owner_reply_draft`, the choices of the email's reading and the
    database's two checks hold the same words in the same order; the
    status's two lists, the list's choices and what stands in the way of a
    draft agree with them; and the lengths the payload holds are the
    model's and the database's;
    fails_when=an outcome, a disposition or a rule is added to, taken
    from, renamed in or moved in the model's list, the payload's
    `Literal`, the reading's or a check of the migration and not in the
    others; the dispositions or the rules are not the spec's ten, in its
    order; the reading says a status of a proposal the action layer does
    not have, or a reason an email is passed over that `why_no_draft`
    does not give; the list's choices are not the five statuses and
    `waiting`; a status that is not finished is no status; or a limit of
    the payload is not the model's constant and the database's number;
    no_claim=the lists and the limits as they are written; what each
    refuses is the tests' above and test_log_draft.py's.
    """
    # The outcomes.
    assert tuple(owner_mail.DRAFT_OUTCOMES) == ("proposed", "needs_person")
    assert get_args(log_command.OwnerDraftOutcome) == tuple(owner_mail.DRAFT_OUTCOMES)
    assert _choices(correspondence_api.OwnerReplyDraftOut, "outcome") == tuple(
        owner_mail.DRAFT_OUTCOMES
    )
    assert _words(_definition(OUTCOME_CHECK)) == owner_mail.DRAFT_OUTCOMES
    # The dispositions: the spec's ten, in the order of its table.
    assert tuple(owner_mail.DRAFT_DISPOSITIONS) == DISPOSITIONS
    assert len(DISPOSITIONS) == len(set(DISPOSITIONS)) == 10
    assert get_args(log_command.OwnerDraftDisposition) == DISPOSITIONS
    assert (
        _choices(correspondence_api.OwnerReplyDraftOut, "disposition") == DISPOSITIONS
    )
    assert _words(_definition(DISPOSITION_CHECK)) == list(DISPOSITIONS)
    # The rules a part can break: the spec's ten, in the order they are
    # tried.
    assert tuple(owner_mail.UNUSABLE_PART_RULES) == PART_RULES
    assert len(PART_RULES) == len(set(PART_RULES)) == 10
    assert get_args(log_command.UnusablePartRule) == PART_RULES
    assert _choices(correspondence_api.OwnerDraftUnusablePartOut, "rule") == PART_RULES
    # The three checks written in SQL name words of those lists.
    for name, words in (
        (PROPOSAL_CHECK, ["proposed"]),
        (REASON_CHECK, ["needs_person"]),
        (DRAFTED_CHECK, ["proposed", "drafted"]),
    ):
        assert _words(_definition(name)) == words, name
    # The proposal's states are the action layer's.
    assert _choices(correspondence_api.OwnerDraftProposalOut, "status") == tuple(
        PROPOSAL_STATUSES
    )

    # The statuses: the five, the three that are not finished and the two
    # a person writes the reply to.
    assert get_args(status.OwnerEmailStatus) == status.OWNER_EMAIL_STATUSES
    assert status.OWNER_EMAIL_STATUSES == (
        "new",
        "drafted",
        "needs_person",
        "replied",
        "set_aside",
    )
    assert status.OWNER_EMAILS_NOT_FINISHED == ("new", "drafted", "needs_person")
    assert status.OWNER_EMAILS_TO_ANSWER == ("new", "needs_person")
    assert set(status.OWNER_EMAILS_TO_ANSWER) < set(status.OWNER_EMAILS_NOT_FINISHED)
    assert set(status.OWNER_EMAILS_NOT_FINISHED) < set(status.OWNER_EMAIL_STATUSES)
    assert _choices(correspondence_api.OwnerEmailOut, "status") == (
        status.OWNER_EMAIL_STATUSES
    )
    assert get_args(correspondence_api.OwnerEmailListStatus) == (
        *status.OWNER_EMAIL_STATUSES,
        "waiting",
    )
    # What stands in the way of a draft: four reasons, of which the
    # reading says the three an email whose status is `new` can have.
    assert drafting.NO_DRAFT_REASONS == (
        "gone",
        "no_association",
        "several_associations",
        "level_off",
    )
    assert (
        _choices(correspondence_api.OwnerEmailDetailOut, "agent_drafts")
        == drafting.NO_DRAFT_REASONS[1:]
    )
    assert drafting.FINALIZE_COMMAND == log_command.FINALIZE_COMMAND
    assert log_command.FINALIZE_COMMAND == "finalize_owner_reply"

    # The lengths: the model's constants, the payload's limits and the
    # database's numbers.
    assert (
        owner_mail.MAX_DRAFT_REASON_LENGTH,
        owner_mail.MAX_DRAFT_MODEL_LENGTH,
        owner_mail.MAX_LEFT_OPEN,
        owner_mail.MAX_OPEN_POINT_LENGTH,
        owner_mail.MAX_PARTS,
        owner_mail.MAX_POINT_LENGTH,
    ) == (500, 200, 5, 200, 12, 200)
    assert "<= 500" in _definition(REASON_CHECK)
    assert _definition(MODEL_CHECK).count("<= 200") == 2
    schema = log_command.LogOwnerReplyDraftPayload.model_json_schema()
    properties = schema["properties"]
    assert properties["unusable"]["maxItems"] == owner_mail.MAX_PARTS
    assert properties["left_open"]["maxItems"] == owner_mail.MAX_LEFT_OPEN
    assert properties["left_open"]["items"] == {
        "type": "string",
        "minLength": 1,
        "maxLength": owner_mail.MAX_OPEN_POINT_LENGTH,
    }
    assert properties["sections_sent"]["maximum"] == 32_767
    part = schema["$defs"]["UnusablePartPayload"]["properties"]
    assert (part["part"]["minimum"], part["part"]["maximum"]) == (
        1,
        owner_mail.MAX_PARTS,
    )


# --- The migration as it is written -----------------------------------------------


def test_the_migration_makes_one_table_and_its_reverse_leaves_nothing_of_it() -> None:
    """protects=the section "The table and its command" and the spec's
    "Rollback Plan": the correspondence app's second migration makes the
    one table and nothing else, on the first migration, and taken back it
    leaves nothing of the table: every constraint, trigger, grant and
    policy it adds by SQL it takes away again by name, and the table
    itself is dropped by the reverse of its `CreateModel`;
    fails_when=the migration depends on another than the first of its app
    and the two that give `proposal` and `unit` the keys it references; an
    operation after the table's is no SQL with a reverse; a constraint, a
    trigger or the policy that the SQL adds is not dropped by the reverse;
    the grants that are revoked are not given back; the fence that is
    enabled and forced is not taken down; the SQL alters another table
    than this one; or the migration makes, or its reverse drops, the
    function the first migration made for its three tables;
    no_claim=the operations are read as the migration states them. That
    `manage.py migrate` applies it and takes it back on a database that
    holds the demo's world, with the rows beside it as they were, is
    shown by hand, and the progress file says what was seen.
    """
    migration = importlib.import_module("correspondence.migrations.0002_reply_drafts")
    stated = migration.Migration
    assert set(stated.dependencies) == {
        ("actions", "0002_proposal_company_key"),
        ("correspondence", "0001_initial"),
        ("tenancy", "0002_unit_association_key"),
    }
    created, *others = stated.operations
    assert type(created).__name__ == "CreateModel"
    assert (created.name, created.options["db_table"]) == ("OwnerReplyDraft", TABLE)
    # The columns of the table less the three the third migration added.
    assert {name for name, _ in created.fields} == {"id", "created_at", "company"} | {
        column.removesuffix("_id") for column in set(COLUMNS) - THIRD_MIGRATION
    }
    for operation in others:
        assert type(operation).__name__ == "RunSQL"
        assert isinstance(operation.sql, str) and operation.sql.strip()
        assert isinstance(operation.reverse_sql, str) and operation.reverse_sql.strip()
    forward = "\n".join(operation.sql for operation in others)
    backward = "\n".join(operation.reverse_sql for operation in others)

    # Every constraint the SQL adds is dropped again, by its name, and
    # they are the catalog's own but those Django makes for the model.
    added = re.findall(r"ADD CONSTRAINT (\w+)", forward)
    assert sorted(added) == sorted(re.findall(r"DROP CONSTRAINT (\w+)", backward))
    assert len(added) == len(set(added)) == 13
    by_the_model = {constraint.name for constraint in OwnerReplyDraft._meta.constraints}
    # The six the second migration makes with the table, and the three
    # checks of the third.
    assert len(by_the_model) == 9
    assert {f"{TABLE}_{column}_check" for column in THIRD_MIGRATION} < by_the_model
    assert set(added) | by_the_model == {
        name
        for name, definition in CONSTRAINTS.items()
        if not definition.endswith("DEFERRABLE INITIALLY DEFERRED")
        and not definition.startswith("PRIMARY KEY")
    }
    # The two triggers, the policy, the fence and the grants.
    assert sorted(re.findall(r"CREATE TRIGGER (\w+)", forward)) == sorted(TRIGGERS)
    assert sorted(re.findall(r"DROP TRIGGER (\w+)", backward)) == sorted(TRIGGERS)
    assert re.findall(r"CREATE POLICY (\w+) ON (\w+)", forward) == [
        ("tenant_isolation", TABLE)
    ]
    assert re.findall(r"DROP POLICY (\w+) ON (\w+)", backward) == [
        ("tenant_isolation", TABLE)
    ]
    for made, taken_back in (
        (
            f"ALTER TABLE {TABLE} ENABLE ROW LEVEL SECURITY;",
            "DISABLE ROW LEVEL SECURITY",
        ),
        (
            f"ALTER TABLE {TABLE} FORCE ROW LEVEL SECURITY;",
            "NO FORCE ROW LEVEL SECURITY",
        ),
    ):
        assert made in forward
        assert f"ALTER TABLE {TABLE} {taken_back};" in backward
    assert f"REVOKE UPDATE, DELETE, TRUNCATE ON {TABLE} FROM homeagent_app;" in forward
    assert f"GRANT UPDATE, DELETE ON {TABLE} TO homeagent_app;" in backward
    # The SQL touches this table and no other, and neither makes nor
    # drops the function its triggers call: that is the first migration's.
    for sql in (forward, backward):
        assert set(re.findall(r"ALTER TABLE (\w+)", sql)) == {TABLE}
        assert set(re.findall(r"\bON (\w+)", sql)) == {TABLE}
        assert "FUNCTION correspondence_append_only" not in sql.replace(
            "EXECUTE FUNCTION correspondence_append_only", ""
        )
    assert forward.count("EXECUTE FUNCTION correspondence_append_only()") == 2
    first = importlib.import_module("correspondence.migrations.0001_initial")
    assert "CREATE FUNCTION correspondence_append_only()" in first.APPEND_ONLY_SQL

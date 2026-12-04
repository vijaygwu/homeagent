"""The three columns a draft's row gained for the answers that were asked
for again, in the database itself (criterion 10 of
docs/specs/m4-2-3-owner-reply-repair.md, and its section "The table and its
command"): `repair_calls`, 0 to 3; `repaired`, 0 to `repair_calls`; and
`repair_version`, 1 to 200 characters, present exactly when `repair_calls`
is over 0. A row written with no value for the three reads 0, 0 and none,
as every draft written before the app's third migration does.

Checked with rows written by raw SQL, around the command, as the owner
role, which no grant and no fence stops, and as the app role; and with the
third migration read as it is written. Every test here is rolled back.

The table's other columns and checks are test_draft_tables.py's, which
holds every constraint by its name as the catalog writes it out. What the
command refuses is test_repair_command.py's.
"""

import importlib
import io
import re
from typing import Any
from uuid import UUID

import pytest
from django.core.management import call_command
from django.db import DataError, IntegrityError, transaction

from actions.tests.world import World
from correspondence import models as owner_mail
from correspondence.commands import log_owner_reply_draft as log_command
from correspondence.models import OwnerReplyDraft
from correspondence.tests.raw_rows import (
    draft_row,
    insert,
    insert_email,
    proposed,
)
from correspondence.tests.support import DRAFT_TABLE, run_sql
from inspections.tests.raw_rows import an_agent, insert_proposal
from tenancy.context import set_company

TABLE = "owner_reply_draft"
# Rows the owner-role test makes for itself: the owner alias cannot see
# what the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e3")

# The three columns and their three checks, by their names, written out
# from the spec's table and not read from the code.
THREE = ("repair_calls", "repaired", "repair_version")
CALLS_CHECK = "owner_reply_draft_repair_calls_check"
REPAIRED_CHECK = "owner_reply_draft_repaired_check"
VERSION_CHECK = "owner_reply_draft_repair_version_check"
CHECKS = (CALLS_CHECK, REPAIRED_CHECK, VERSION_CHECK)

# The name of a repair's fixed text, made up: the spec's first is `r1`.
VERSION = "r1"
# A character that is two bytes as UTF-8, for a text that is at its limit
# in characters and past it in bytes.
TWO_BYTES = "\N{LATIN SMALL LETTER E WITH ACUTE}"


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _refused(constraint: str, row: dict[str, Any], using: str = "default") -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic(using=using):
        insert(TABLE, row, using)
    assert _constraint(error.value) == constraint, (constraint, row)


def _the_three(draft_id: UUID, using: str = "default") -> tuple[Any, ...]:
    """What a draft's row holds in the three columns."""
    (row,) = run_sql(
        f"SELECT repair_calls, repaired, repair_version FROM {TABLE} WHERE id = %s",
        [draft_id],
        using,
    )
    return tuple(row)


def _held_to_the_three_checks(
    row: Any, waits: Any, using: str
) -> dict[UUID, tuple[Any, ...]]:
    """Every row of the criterion and its neighbours, for one role. `row`
    gives a draft of an email of its own that needs a person, with the
    columns it is handed in the place of its own, and `waits` the same of
    the other outcome. It gives what was accepted, by id, with what its
    three columns must read."""

    def refused(constraint: str, columns: dict[str, Any]) -> None:
        _refused(constraint, row(**columns), using)

    accepted: dict[UUID, tuple[Any, ...]] = {}

    def taken(columns: dict[str, Any], reads: tuple[Any, ...], make: Any = row) -> None:
        accepted[insert(TABLE, make(**columns), using)] = reads

    # --- 0 to 3 ------------------------------------------------------------------
    # With a version, so that the row is wrong in its count alone.
    refused(CALLS_CHECK, {"repair_calls": 4, "repair_version": VERSION})
    refused(CALLS_CHECK, {"repair_calls": 5, "repaired": 5, "repair_version": VERSION})
    # A count below zero breaks the two other checks too: no version goes
    # with it and nothing passed is as few. The database names the first
    # by name that fails, and a check that held counts of zero or more by
    # another check alone would name that one.
    refused(CALLS_CHECK, {"repair_calls": -1})
    refused(CALLS_CHECK, {"repair_calls": -1, "repair_version": VERSION})
    for calls in (1, 2, 3):
        taken({"repair_calls": calls, "repair_version": VERSION}, (calls, 0, VERSION))

    # --- 0 to `repair_calls` -----------------------------------------------------
    refused(REPAIRED_CHECK, {"repaired": 1})
    refused(
        REPAIRED_CHECK,
        {"repair_calls": 1, "repaired": 2, "repair_version": VERSION},
    )
    refused(
        REPAIRED_CHECK,
        {"repair_calls": 3, "repaired": 4, "repair_version": VERSION},
    )
    refused(REPAIRED_CHECK, {"repaired": -1})
    refused(
        REPAIRED_CHECK,
        {"repair_calls": 2, "repaired": -1, "repair_version": VERSION},
    )
    for calls, passed in ((1, 1), (2, 1), (3, 3)):
        taken(
            {"repair_calls": calls, "repaired": passed, "repair_version": VERSION},
            (calls, passed, VERSION),
        )

    # --- A version exactly where an answer was asked for again -------------------
    # A version with no call, and a call with no version.
    refused(VERSION_CHECK, {"repair_version": VERSION})
    refused(VERSION_CHECK, {"repair_calls": 0, "repair_version": VERSION})
    for calls in (1, 2, 3):
        refused(VERSION_CHECK, {"repair_calls": calls})
        refused(VERSION_CHECK, {"repair_calls": calls, "repair_version": None})
    # 1 to 200 characters, and no character is no version either, with a
    # call or with none.
    refused(VERSION_CHECK, {"repair_calls": 1, "repair_version": ""})
    refused(VERSION_CHECK, {"repair_version": ""})
    refused(VERSION_CHECK, {"repair_calls": 1, "repair_version": "v" * 201})
    taken({"repair_calls": 1, "repair_version": "v"}, (1, 0, "v"))
    taken({"repair_calls": 1, "repair_version": "v" * 200}, (1, 0, "v" * 200))
    # The length is of characters and not of bytes.
    taken(
        {"repair_calls": 1, "repair_version": TWO_BYTES * 200},
        (1, 0, TWO_BYTES * 200),
    )
    refused(VERSION_CHECK, {"repair_calls": 1, "repair_version": TWO_BYTES * 201})

    # --- A count must hold a value, and one a smallint can hold ------------------
    for column in ("repair_calls", "repaired"):
        with pytest.raises(IntegrityError) as stopped, transaction.atomic(using=using):
            insert(TABLE, row(**{column: None}), using)
        assert _constraint(stopped.value) is None, column
        assert "null value" in str(stopped.value), column
        with (
            pytest.raises(DataError, match="out of range"),
            transaction.atomic(using=using),
        ):
            insert(TABLE, row(**{column: 32_768}), using)

    # --- A row that names none of the three reads 0, 0 and none ------------------
    # `draft_row` names every column the table had before the third
    # migration and none of the three.
    assert not set(THREE) & set(row())
    taken({}, (0, 0, None))
    taken({}, (0, 0, None), waits)
    # And the same three written out.
    taken({"repair_calls": 0, "repaired": 0, "repair_version": None}, (0, 0, None))
    # A draft that waits as a proposal holds them as one that needs a
    # person does: the database holds no rule of the disposition here,
    # which is the command's alone.
    taken(
        {"repair_calls": 2, "repaired": 2, "repair_version": VERSION},
        (2, 2, VERSION),
        waits,
    )
    for draft_id, reads in accepted.items():
        assert _the_three(draft_id, using) == reads, reads
    assert len(accepted) == 13
    return accepted


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_is_held_to_the_three_checks_of_the_repairs() -> None:
    """protects=criterion 10, in its own words: `repair_calls` of 4 and of
    -1, `repaired` over `repair_calls`, a version with no call and a call
    with no version are each refused by the database, as the owner role,
    which no grant and no fence stops; and a row written with no value for
    the three reads 0, 0 and none;
    fails_when=the owner role can insert a draft with `repair_calls` of 4,
    5 or -1, with `repaired` over `repair_calls` or below zero, with a
    version and no call, with a call and no version, or with a version of
    no character or of 201; one of them is refused by another check than
    its own; a count takes no value or one a smallint cannot hold; the
    same rows well formed are refused, 1 to 3 calls, as many passed as
    were asked, a version of 1 and of 200 characters, of two bytes each
    among them; a row that names none of the three, of either outcome,
    reads anything but 0, 0 and none; or the catalog's three definitions
    do not hold the numbers the model's constants give;
    no_claim=rows written by raw SQL through the owner alias, in a company
    of this test's own, each wrong in one thing but a count below zero,
    which no row can hold alone: there the database names the first check
    by name that fails, the count's own. That the catalog's definitions
    are the ones written out is test_draft_tables.py's.
    """
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Repair Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = insert(
        "association",
        {
            "company_id": OWNER_COMPANY,
            "name": "Owner Repair Association",
            "kind": "hoa",
            "state": "TX",
        },
        "owner",
    )
    ((user,),) = run_sql("SELECT current_user", using="owner")
    assert user == "homeagent_owner"
    agent = an_agent(OWNER_COMPANY, "owner")

    def row(**columns: Any) -> dict[str, Any]:
        email_id = insert_email(OWNER_COMPANY, using="owner")
        return draft_row(OWNER_COMPANY, email_id, agent, association_id, **columns)

    def waits(**columns: Any) -> dict[str, Any]:
        proposal_id = insert_proposal(OWNER_COMPANY, agent, using="owner")
        return row(**{**proposed(proposal_id), **columns})

    accepted = _held_to_the_three_checks(row, waits, "owner")

    assert run_sql(f"SELECT count(*) FROM {TABLE}", using="owner") == [(len(accepted),)]
    # The numbers of the three checks are the model's constants.
    definitions = dict(
        run_sql(
            "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = %s::regclass AND conname = ANY(%s)",
            [TABLE, list(CHECKS)],
            "owner",
        )
    )
    assert sorted(definitions) == sorted(CHECKS)
    assert (
        f"(repair_calls <= {owner_mail.MAX_REPAIR_CALLS})" in definitions[CALLS_CHECK]
    )
    assert "(repaired <= repair_calls)" in definitions[REPAIRED_CHECK]
    assert (
        f"(length(repair_version) <= {owner_mail.MAX_REPAIR_VERSION_LENGTH})"
        in definitions[VERSION_CHECK]
    )


@pytest.mark.django_db
def test_the_app_role_is_held_to_the_three_checks_of_the_repairs(world: World) -> None:
    """protects=the spec's table of the three columns, for the role the
    product writes as: the same rows are refused and accepted for the app
    role, inside the company's fence, and the model reads the three as the
    database holds them;
    fails_when=a row the owner role's test names is accepted for the app
    role, refused by another check than its own, or, well formed, refused;
    a row that names none of the three reads anything but 0, 0 and none
    through the model; or the model reads a count or a version other than
    the row's;
    no_claim=rows written by raw SQL as the app role, around the command,
    for the fixture's first company; what the command itself refuses and
    stores is test_repair_command.py's.
    """
    ((user,),) = run_sql("SELECT current_user")
    assert user == "homeagent_app"
    company = world.company
    first = company.association_ids[0]

    def row(**columns: Any) -> dict[str, Any]:
        return draft_row(
            company.id, insert_email(company.id), company.agent_id, first, **columns
        )

    def waits(**columns: Any) -> dict[str, Any]:
        proposal_id = insert_proposal(company.id, company.agent_id)
        return row(**{**proposed(proposal_id), **columns})

    accepted = _held_to_the_three_checks(row, waits, "default")

    assert OwnerReplyDraft.objects.count() == len(accepted)
    for draft_id, reads in accepted.items():
        draft = OwnerReplyDraft.objects.get(pk=draft_id)
        assert (draft.repair_calls, draft.repaired, draft.repair_version) == reads


# --- The migration as it is written -----------------------------------------------


def _sql_of_the_third_migration(backwards: bool) -> str:
    """The statements the third migration sends, forward or taken back, as
    `manage.py sqlmigrate` writes them out: nothing is carried out."""
    out = io.StringIO()
    call_command(
        "sqlmigrate",
        "correspondence",
        "0003_reply_repairs",
        backwards=backwards,
        stdout=out,
    )
    return out.getvalue()


def _statements(sql: str) -> list[str]:
    """The statements of a migration's SQL, without its comments and
    without the transaction's own two."""
    lines = [line for line in sql.splitlines() if line and not line.startswith("--")]
    return [line for line in lines if line not in ("BEGIN;", "COMMIT;")]


@pytest.mark.django_db
def test_the_third_migration_adds_three_columns_and_three_checks_and_no_more() -> None:
    """protects=criterion 10 and the section "The table and its command":
    the correspondence app's third migration adds the three columns and
    the three checks to the one table and does nothing else, and taken
    back it drops each check by its name and each column, and names no
    other table;
    fails_when=the migration depends on another than the app's second and
    the three its model's references need; it holds another operation than
    three `AddField` and three `AddConstraint`, of another model than the
    draft's, in another order than the columns and then the checks; a
    column is of another type, a count has no database default of 0 or may
    hold no value, or the version must hold one; a check is not the
    model's own check of that name, as one whose number was changed in
    the migration alone is not; the statements it sends are not the six
    written out here; taken back it sends anything but three `DROP
    CONSTRAINT`, each of a check's own name, and three `DROP COLUMN`; or a
    statement of either way names another table, changes a row or makes or
    drops a trigger, a policy or a grant;
    no_claim=the operations are read as the migration states them and the
    statements as `sqlmigrate` writes them out for PostgreSQL: nothing is
    carried out here. That `manage.py migrate correspondence 0002` takes
    it back on a database that holds the demo's world, with the drafts'
    rows as they were but for the three columns, is shown by hand, and the
    progress file says what was seen.
    """
    migration = importlib.import_module("correspondence.migrations.0003_reply_repairs")
    stated = migration.Migration
    assert set(stated.dependencies) == {
        ("accounts", "0005_owner_reply_agent_name"),
        ("actions", "0002_proposal_company_key"),
        ("correspondence", "0002_reply_drafts"),
        ("tenancy", "0002_unit_association_key"),
    }
    operations = list(stated.operations)
    assert [type(operation).__name__ for operation in operations] == [
        "AddField",
        "AddField",
        "AddField",
        "AddConstraint",
        "AddConstraint",
        "AddConstraint",
    ]
    assert {operation.model_name for operation in operations} == {"ownerreplydraft"}
    assert OwnerReplyDraft._meta.model_name == "ownerreplydraft"
    assert OwnerReplyDraft._meta.db_table == TABLE == DRAFT_TABLE

    # The three columns, in the spec's order: two counts with a database
    # default of 0, which must hold a value, and a text that may hold none.
    fields = operations[:3]
    assert tuple(operation.name for operation in fields) == THREE
    described = [
        (
            type(operation.field).__name__,
            operation.field.null,
            operation.field.db_default,
        )
        for operation in fields[:2]
    ]
    assert described == [("SmallIntegerField", False, 0)] * 2
    version = fields[2].field
    assert (type(version).__name__, version.null) == ("TextField", True)
    assert not version.has_db_default()

    # The three checks, each the model's own check of that name.
    of_the_model = {
        constraint.name: constraint for constraint in OwnerReplyDraft._meta.constraints
    }
    checks = [operation.constraint for operation in operations[3:]]
    assert [check.name for check in checks] == [
        CALLS_CHECK,
        REPAIRED_CHECK,
        VERSION_CHECK,
    ]
    for check in checks:
        assert type(check).__name__ == "CheckConstraint", check.name
        assert check == of_the_model[check.name], check.name

    # What it sends: the six statements, written out.
    forward = _statements(_sql_of_the_third_migration(backwards=False))
    assert forward == [
        f'ALTER TABLE "{TABLE}" ADD COLUMN "repair_calls" smallint DEFAULT 0 NOT NULL;',
        f'ALTER TABLE "{TABLE}" ADD COLUMN "repaired" smallint DEFAULT 0 NOT NULL;',
        f'ALTER TABLE "{TABLE}" ADD COLUMN "repair_version" text NULL;',
        (
            f'ALTER TABLE "{TABLE}" ADD CONSTRAINT "{CALLS_CHECK}" '
            'CHECK (("repair_calls" >= 0 AND "repair_calls" <= 3));'
        ),
        (
            f'ALTER TABLE "{TABLE}" ADD CONSTRAINT "{REPAIRED_CHECK}" '
            'CHECK (("repaired" >= 0 AND "repaired" <= ("repair_calls")));'
        ),
        (
            f'ALTER TABLE "{TABLE}" ADD CONSTRAINT "{VERSION_CHECK}" '
            'CHECK ((("repair_calls" = 0 AND "repair_version" IS NULL) OR '
            '("repair_calls" > 0 AND "repair_version" IS NOT NULL AND '
            'LENGTH("repair_version") >= 1 AND LENGTH("repair_version") <= 200)));'
        ),
    ]

    # Taken back: each check by its name, and then each column.
    backward = _statements(_sql_of_the_third_migration(backwards=True))
    assert sorted(backward) == sorted(
        [f'ALTER TABLE "{TABLE}" DROP CONSTRAINT "{name}";' for name in CHECKS]
        + [f'ALTER TABLE "{TABLE}" DROP COLUMN "{name}";' for name in THREE]
    )
    dropped = [statement.split(" DROP ")[1].split(" ")[0] for statement in backward]
    assert dropped == ["CONSTRAINT"] * 3 + ["COLUMN"] * 3

    # Neither way names another table, changes a row, or touches a
    # trigger, a policy or a grant: the table's own are the second
    # migration's, and stand.
    for statements in (forward, backward):
        text = "\n".join(statements)
        assert set(re.findall(r'ALTER TABLE "(\w+)"', text)) == {TABLE}
        assert len(re.findall(r"ALTER TABLE", text)) == len(statements) == 6
        for word in (
            "UPDATE",
            "INSERT",
            "DELETE",
            "TRUNCATE",
            "TRIGGER",
            "POLICY",
            "GRANT",
            "REVOKE",
            "REFERENCES",
            "FUNCTION",
        ):
            assert word not in text, word


def test_the_tables_numbers_are_the_payloads() -> None:
    """protects=the number of answers a run may ask for again has one
    value in the table's own module, 3, and the command's payload holds
    its fields to that number and to the version's length, so that the
    table's checks, the model's constants and the payload's limits are one;
    fails_when=`MAX_REPAIR_CALLS` of correspondence/models.py is not 3, or
    `MAX_REPAIR_VERSION_LENGTH` not 200; the payload takes a count below 0
    or over `MAX_REPAIR_CALLS` for `repair_calls` or `repaired`, or a
    version of no character or of more than the model's length; or the
    three are not the payload's last names, each with a default;
    no_claim=the constants and the payload's schema are read: no database
    is asked. That the repair's own module holds the same number is that
    module's test.
    """
    assert owner_mail.MAX_REPAIR_CALLS == 3
    assert owner_mail.MAX_REPAIR_VERSION_LENGTH == 200
    payload = log_command.LogOwnerReplyDraftPayload
    schema = payload.model_json_schema()
    properties = schema["properties"]
    for name in ("repair_calls", "repaired"):
        assert properties[name] == {
            "default": 0,
            "maximum": owner_mail.MAX_REPAIR_CALLS,
            "minimum": 0,
            "title": name.replace("_", " ").title(),
            "type": "integer",
        }, name
    assert properties["repair_version"] == {
        "anyOf": [
            {
                "maxLength": owner_mail.MAX_REPAIR_VERSION_LENGTH,
                "minLength": 1,
                "type": "string",
            },
            {"type": "null"},
        ],
        "default": None,
        "title": "Repair Version",
    }
    assert not set(THREE) & set(schema["required"])
    assert tuple(payload.model_fields)[-3:] == THREE
    assert log_command.LATER_FIELDS == THREE

"""The ten tables of the inspections in the database itself (criterion 2 of
docs/specs/m4-7-1-inspections.md, and its section "Tables"): they are
append-only for every role, they are fenced with `FORCE`, a row names rows
of its own company, and their checks and keys keep a row well formed.
Checked with rows written by raw SQL, around the commands. Every test here
is rolled back.

What the database holds of a photograph's bytes and of a home's one open
violation is in test_database_rules.py, and the fence with two companies in
test_fence.py.

The five tables of the agent that reads the photographs
(docs/specs/m4-7-2-photograph-reading.md, "Tables") stand in the lists of
this file beside the ten, so that what holds for every table is held for
the fifteen: append-only for both roles, the catalog, a value in every
column that must hold one, and a reference to a row of the same company.
What a row of the five must hold, check by check and key by key, is in
test_reading_tables.py.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import (
    DataError,
    IntegrityError,
    NotSupportedError,
    ProgrammingError,
    transaction,
)
from django.db.models import F, ProtectedError

from actions.tests.world import World
from conftest import TwoCompanies
from documents.tests.support import insert_document
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionPhotographWithdrawal,
    InspectionRound,
    InspectionRule,
    PhotographLook,
    PhotographReading,
    PhotographReadingProposal,
    PhotographReadingRule,
    Violation,
    ViolationClosing,
    ViolationClosingProposal,
    ViolationNotice,
    ViolationNoticeSighting,
)
from inspections.tests.raw_rows import (
    Ground,
    a_proposal,
    insert,
    insert_closing,
    insert_finding,
    insert_image,
    insert_notice,
    insert_sighting,
    insert_unit,
    insert_violation,
    insert_withdrawal,
    one_of_each,
)
from inspections.tests.support import inspection_rows, run_sql, sha256
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

# The ten tables, written out, in the order the spec lists them, each with
# its model, and after them the five of the agent that reads the
# photographs, in the order its spec lists them.
MODELS: dict[str, Any] = {
    "inspection_rule": InspectionRule,
    "inspection_round": InspectionRound,
    "inspection_photograph": InspectionPhotograph,
    "inspection_photograph_image": InspectionPhotographImage,
    "inspection_photograph_withdrawal": InspectionPhotographWithdrawal,
    "violation": Violation,
    "violation_closing": ViolationClosing,
    "inspection_finding": InspectionFinding,
    "violation_notice": ViolationNotice,
    "violation_notice_sighting": ViolationNoticeSighting,
    "photograph_reading": PhotographReading,
    "photograph_reading_rule": PhotographReadingRule,
    "photograph_reading_proposal": PhotographReadingProposal,
    "violation_closing_proposal": ViolationClosingProposal,
    "photograph_look": PhotographLook,
}
TABLES = tuple(MODELS)
# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000f7")

# One change of a row's own columns for each table, beside the changes
# every table is tried with.
CHANGES: dict[str, tuple[str, ...]] = {
    "inspection_rule": (
        "in_force = false",
        "section_number = '2'",
        "kind = 'vehicles'",
    ),
    "inspection_round": ("walked_on = '2099-01-01'",),
    "inspection_photograph": (
        "unit_id = unit_id",
        "sha256 = repeat('0', 64)",
        "width = 1",
    ),
    "inspection_photograph_image": (
        "content = 'other bytes'::bytea",
        "sha256 = repeat('0', 64)",
    ),
    "inspection_photograph_withdrawal": ("why = 'Another reason.'",),
    "violation": ("previous_closing_id = NULL", "kind = 'vehicles'"),
    "violation_closing": ("reason = 'cured'", "note = ''"),
    "inspection_finding": (
        "observation = 'Other words.'",
        "violation_id = violation_id",
    ),
    "violation_notice": (
        "letter = 'Another letter.'",
        "cure_by = '2099-01-01'",
        "number = number + 1",
    ),
    "violation_notice_sighting": ("finding_id = finding_id",),
    "photograph_reading": (
        "reason = 'Another reason.'",
        "outcome = 'needs_person'",
        "number_seen = '7'",
    ),
    "photograph_reading_rule": (
        "text_sha256 = repeat('0', 64)",
        "kind = 'vehicles'",
    ),
    "photograph_reading_proposal": (
        "kind = 'vehicles'",
        "proposal_id = proposal_id",
    ),
    "violation_closing_proposal": (
        "photograph_id = photograph_id",
        "proposal_id = proposal_id",
    ),
    "photograph_look": ("note = 'Another note.'",),
}
# What stops the ORM's delete of the one row `one_of_each` writes. A row
# that another row references is refused by the ORM before the database is
# asked; the eight that nothing references there get as far as the
# database, which refuses the app role. A closing is referenced only by a
# violation that follows it, and `one_of_each` writes none.
ORM_DELETE: dict[str, type[Exception]] = {
    "inspection_rule": ProtectedError,
    "inspection_round": ProtectedError,
    "inspection_photograph": ProtectedError,
    "inspection_photograph_image": ProgrammingError,
    "inspection_photograph_withdrawal": ProgrammingError,
    "violation": ProtectedError,
    "violation_closing": ProgrammingError,
    "inspection_finding": ProtectedError,
    "violation_notice": ProtectedError,
    "violation_notice_sighting": ProgrammingError,
    "photograph_reading": ProtectedError,
    "photograph_reading_rule": ProgrammingError,
    "photograph_reading_proposal": ProgrammingError,
    "violation_closing_proposal": ProgrammingError,
    "photograph_look": ProgrammingError,
}
# For each table that another of the fifteen references: every table that
# must be named with it for a `TRUNCATE` with no `CASCADE` to get as far as
# a trigger, which is every table that references it and every table that
# references one of those.
TRUNCATED_WITH: dict[str, tuple[str, ...]] = {
    "inspection_rule": (
        "inspection_finding",
        "violation_notice",
        "violation_notice_sighting",
        "photograph_reading_rule",
    ),
    "inspection_round": (
        "inspection_photograph",
        "inspection_photograph_image",
        "inspection_photograph_withdrawal",
        "violation",
        "violation_closing",
        "inspection_finding",
        "violation_notice",
        "violation_notice_sighting",
        "photograph_reading",
        "photograph_reading_rule",
        "photograph_reading_proposal",
        "violation_closing_proposal",
        "photograph_look",
    ),
    "inspection_photograph": (
        "inspection_photograph_image",
        "inspection_photograph_withdrawal",
        "violation",
        "violation_closing",
        "inspection_finding",
        "violation_notice",
        "violation_notice_sighting",
        "photograph_reading",
        "photograph_reading_rule",
        "photograph_reading_proposal",
        "violation_closing_proposal",
        "photograph_look",
    ),
    "violation": (
        "violation_closing",
        "inspection_finding",
        "violation_notice",
        "violation_notice_sighting",
        "violation_closing_proposal",
    ),
    "violation_closing": (
        "violation",
        "inspection_finding",
        "violation_notice",
        "violation_notice_sighting",
        "violation_closing_proposal",
    ),
    "inspection_finding": ("violation_notice_sighting",),
    "violation_notice": ("violation_notice_sighting",),
    "photograph_reading": (
        "photograph_reading_rule",
        "photograph_reading_proposal",
    ),
}
# The seven that nothing references.
REFERENCED_BY_NONE = (
    "inspection_photograph_image",
    "inspection_photograph_withdrawal",
    "violation_notice_sighting",
    "photograph_reading_rule",
    "photograph_reading_proposal",
    "violation_closing_proposal",
    "photograph_look",
)

# The 33 references of one column, each to a row of the same company:
# (table, column, the table it points at). Written out from the two specs'
# tables: the 21 of the ten tables, and the 12 of the five.
REFERENCES = (
    ("inspection_rule", "association_id", "association"),
    ("inspection_rule", "document_id", "document"),
    ("inspection_round", "association_id", "association"),
    ("inspection_photograph", "round_id", "inspection_round"),
    ("inspection_photograph", "unit_id", "unit"),
    ("inspection_photograph_image", "photograph_id", "inspection_photograph"),
    ("inspection_photograph_withdrawal", "photograph_id", "inspection_photograph"),
    ("violation", "association_id", "association"),
    ("violation", "unit_id", "unit"),
    ("violation", "previous_closing_id", "violation_closing"),
    ("violation_closing", "violation_id", "violation"),
    ("violation_closing", "unit_id", "unit"),
    ("violation_closing", "photograph_id", "inspection_photograph"),
    ("inspection_finding", "photograph_id", "inspection_photograph"),
    ("inspection_finding", "rule_id", "inspection_rule"),
    ("inspection_finding", "violation_id", "violation"),
    ("violation_notice", "violation_id", "violation"),
    ("violation_notice", "rule_id", "inspection_rule"),
    ("violation_notice", "photograph_id", "inspection_photograph"),
    ("violation_notice_sighting", "notice_id", "violation_notice"),
    ("violation_notice_sighting", "finding_id", "inspection_finding"),
    ("photograph_reading", "photograph_id", "inspection_photograph"),
    ("photograph_reading", "agent_id", "agent"),
    ("photograph_reading_rule", "reading_id", "photograph_reading"),
    ("photograph_reading_rule", "rule_id", "inspection_rule"),
    ("photograph_reading_proposal", "reading_id", "photograph_reading"),
    ("photograph_reading_proposal", "proposal_id", "proposal"),
    ("violation_closing_proposal", "violation_id", "violation"),
    ("violation_closing_proposal", "photograph_id", "inspection_photograph"),
    ("violation_closing_proposal", "agent_id", "agent"),
    ("violation_closing_proposal", "proposal_id", "proposal"),
    ("photograph_look", "photograph_id", "inspection_photograph"),
    ("photograph_look", "staff_user_id", "staff_user"),
)
# The four references of several columns: the columns, the table they point
# at and its columns.
WideReference = tuple[tuple[str, ...], str, tuple[str, ...]]
WIDE_REFERENCES: dict[str, dict[str, WideReference]] = {
    "inspection_photograph_image": {
        "inspection_photograph_image_photograph_sha256_fk": (
            ("photograph_id", "sha256"),
            "inspection_photograph",
            ("id", "sha256"),
        ),
    },
    "violation": {
        "violation_previous_closing_unit_kind_fk": (
            ("previous_closing_id", "unit_id", "kind"),
            "violation_closing",
            ("id", "unit_id", "kind"),
        ),
    },
    "violation_closing": {
        "violation_closing_violation_unit_kind_fk": (
            ("violation_id", "unit_id", "kind"),
            "violation",
            ("id", "unit_id", "kind"),
        ),
    },
    "inspection_finding": {
        "inspection_finding_violation_kind_fk": (
            ("violation_id", "kind"),
            "violation",
            ("id", "kind"),
        ),
    },
}
# The keys of each table beside its primary key and its key of the company
# and the id: the columns, in the key's order.
KEYS: dict[str, dict[str, tuple[str, ...]]] = {
    "inspection_rule": {},
    "inspection_round": {
        "inspection_round_association_day_uniq": (
            "company_id",
            "association_id",
            "walked_on",
        ),
    },
    "inspection_photograph": {
        "inspection_photograph_id_sha256_uniq": ("id", "sha256"),
    },
    "inspection_photograph_image": {
        "inspection_photograph_image_photograph_uniq": (
            "company_id",
            "photograph_id",
        ),
    },
    "inspection_photograph_withdrawal": {
        "inspection_photograph_withdrawal_photograph_uniq": (
            "company_id",
            "photograph_id",
        ),
    },
    "violation": {
        "violation_unit_kind_previous_closing_uniq": (
            "company_id",
            "unit_id",
            "kind",
            "previous_closing_id",
        ),
        "violation_id_unit_kind_uniq": ("id", "unit_id", "kind"),
        "violation_id_kind_uniq": ("id", "kind"),
    },
    "violation_closing": {
        "violation_closing_violation_uniq": ("company_id", "violation_id"),
        "violation_closing_id_unit_kind_uniq": ("id", "unit_id", "kind"),
    },
    "inspection_finding": {
        "inspection_finding_photograph_violation_uniq": (
            "company_id",
            "photograph_id",
            "violation_id",
        ),
    },
    "violation_notice": {
        "violation_notice_violation_number_uniq": (
            "company_id",
            "violation_id",
            "number",
        ),
    },
    "violation_notice_sighting": {
        "violation_notice_sighting_notice_finding_uniq": (
            "company_id",
            "notice_id",
            "finding_id",
        ),
    },
    "photograph_reading": {
        "photograph_reading_photograph_uniq": ("company_id", "photograph_id"),
    },
    "photograph_reading_rule": {
        "photograph_reading_rule_reading_kind_uniq": (
            "company_id",
            "reading_id",
            "kind",
        ),
    },
    "photograph_reading_proposal": {
        "photograph_reading_proposal_reading_kind_uniq": (
            "company_id",
            "reading_id",
            "kind",
        ),
        "photograph_reading_proposal_proposal_uniq": ("company_id", "proposal_id"),
    },
    "violation_closing_proposal": {
        "violation_closing_proposal_violation_photograph_uniq": (
            "company_id",
            "violation_id",
            "photograph_id",
        ),
        "violation_closing_proposal_proposal_uniq": ("company_id", "proposal_id"),
    },
    "photograph_look": {
        "photograph_look_photograph_uniq": ("company_id", "photograph_id"),
    },
}
# The checks of each table: the columns each reads, by name.
CHECKS: dict[str, dict[str, tuple[str, ...]]] = {
    "inspection_rule": {
        "inspection_rule_kind_check": ("kind",),
        "inspection_rule_recorded_by_type_check": ("recorded_by_type",),
        "inspection_rule_recorded_by_id_check": (
            "recorded_by_id",
            "recorded_by_type",
        ),
        "inspection_rule_section_number_check": ("section_number",),
        "inspection_rule_pickup_weekday_check": ("pickup_weekday",),
        "inspection_rule_pickup_weekday_kind_check": ("kind", "pickup_weekday"),
    },
    "inspection_round": {
        "inspection_round_started_by_type_check": ("started_by_type",),
        "inspection_round_started_by_id_check": ("started_by_id", "started_by_type"),
    },
    "inspection_photograph": {
        "inspection_photograph_sha256_check": ("sha256",),
        "inspection_photograph_byte_count_check": ("byte_count",),
        "inspection_photograph_content_type_check": ("content_type",),
        "inspection_photograph_width_check": ("width",),
        "inspection_photograph_height_check": ("height",),
        "inspection_photograph_added_by_type_check": ("added_by_type",),
        "inspection_photograph_added_by_id_check": ("added_by_id", "added_by_type"),
    },
    "inspection_photograph_image": {
        "inspection_photograph_image_content_length_check": ("content",),
        "inspection_photograph_image_content_sha256_check": ("content", "sha256"),
    },
    "inspection_photograph_withdrawal": {
        "inspection_photograph_withdrawal_why_check": ("why",),
        "inspection_photograph_withdrawal_withdrawn_by_type_check": (
            "withdrawn_by_type",
        ),
        "inspection_photograph_withdrawal_withdrawn_by_id_check": (
            "withdrawn_by_id",
            "withdrawn_by_type",
        ),
    },
    "violation": {"violation_kind_check": ("kind",)},
    "violation_closing": {
        "violation_closing_kind_check": ("kind",),
        "violation_closing_reason_check": ("reason",),
        "violation_closing_photograph_check": ("photograph_id", "reason"),
        "violation_closing_note_check": ("note",),
        "violation_closing_note_withdrawn_check": ("note", "reason"),
        "violation_closing_closed_by_type_check": ("closed_by_type",),
        "violation_closing_closed_by_id_check": ("closed_by_id", "closed_by_type"),
    },
    "inspection_finding": {
        "inspection_finding_kind_check": ("kind",),
        "inspection_finding_observation_check": ("observation",),
        "inspection_finding_recorded_by_type_check": ("recorded_by_type",),
        "inspection_finding_recorded_by_id_check": (
            "recorded_by_id",
            "recorded_by_type",
        ),
    },
    "violation_notice": {
        "violation_notice_number_check": ("number",),
        "violation_notice_cure_by_check": ("cure_by", "notice_date"),
        "violation_notice_letter_check": ("letter",),
        "violation_notice_made_by_type_check": ("made_by_type",),
        "violation_notice_made_by_id_check": ("made_by_id", "made_by_type"),
    },
    "violation_notice_sighting": {},
    "photograph_reading": {
        "photograph_reading_outcome_check": ("outcome",),
        "photograph_reading_disposition_check": ("disposition",),
        "photograph_reading_rules_sent_check": ("rules_sent",),
        "photograph_reading_tokens_check": (
            "cache_read_tokens",
            "cache_write_tokens",
            "input_tokens",
            "output_tokens",
        ),
        "photograph_reading_outcome_nothing_found_check": ("disposition", "outcome"),
        "photograph_reading_outcome_proposed_check": ("disposition", "outcome"),
        "photograph_reading_number_seen_check": ("number_seen",),
        "photograph_reading_reason_check": ("outcome", "reason"),
        "photograph_reading_reason_length_check": ("reason",),
        "photograph_reading_model_check": ("model",),
        "photograph_reading_prompt_version_check": ("prompt_version",),
    },
    "photograph_reading_rule": {
        "photograph_reading_rule_kind_check": ("kind",),
        "photograph_reading_rule_text_sha256_check": ("text_sha256",),
    },
    "photograph_reading_proposal": {
        "photograph_reading_proposal_kind_check": ("kind",),
    },
    "violation_closing_proposal": {},
    "photograph_look": {"photograph_look_note_check": ("note",)},
}
# The seven pairs that say who recorded a row: the table and the pair's
# name.
ACTORS = {
    "inspection_rule": "recorded_by",
    "inspection_round": "started_by",
    "inspection_photograph": "added_by",
    "inspection_photograph_withdrawal": "withdrawn_by",
    "violation_closing": "closed_by",
    "inspection_finding": "recorded_by",
    "violation_notice": "made_by",
}
# The columns of each table beside the three every table has, with the
# type the database gives each.
COLUMNS: dict[str, dict[str, str]] = {
    "inspection_rule": {
        "association_id": "uuid",
        "kind": "text",
        "document_id": "uuid",
        "section_number": "text",
        "pickup_weekday": "smallint",
        "in_force": "boolean",
        "recorded_by_type": "text",
        "recorded_by_id": "uuid",
    },
    "inspection_round": {
        "association_id": "uuid",
        "walked_on": "date",
        "started_by_type": "text",
        "started_by_id": "uuid",
    },
    "inspection_photograph": {
        "round_id": "uuid",
        "unit_id": "uuid",
        "sha256": "text",
        "byte_count": "integer",
        "content_type": "text",
        "width": "integer",
        "height": "integer",
        "added_by_type": "text",
        "added_by_id": "uuid",
    },
    "inspection_photograph_image": {
        "photograph_id": "uuid",
        "sha256": "text",
        "content": "bytea",
    },
    "inspection_photograph_withdrawal": {
        "photograph_id": "uuid",
        "why": "text",
        "withdrawn_by_type": "text",
        "withdrawn_by_id": "uuid",
    },
    "violation": {
        "association_id": "uuid",
        "unit_id": "uuid",
        "kind": "text",
        "previous_closing_id": "uuid",
    },
    "violation_closing": {
        "violation_id": "uuid",
        "unit_id": "uuid",
        "kind": "text",
        "reason": "text",
        "photograph_id": "uuid",
        "note": "text",
        "closed_by_type": "text",
        "closed_by_id": "uuid",
    },
    "inspection_finding": {
        "photograph_id": "uuid",
        "kind": "text",
        "rule_id": "uuid",
        "observation": "text",
        "violation_id": "uuid",
        "recorded_by_type": "text",
        "recorded_by_id": "uuid",
    },
    "violation_notice": {
        "violation_id": "uuid",
        "number": "integer",
        "notice_date": "date",
        "cure_by": "date",
        "rule_id": "uuid",
        "letter": "text",
        "photograph_id": "uuid",
        "made_by_type": "text",
        "made_by_id": "uuid",
    },
    "violation_notice_sighting": {"notice_id": "uuid", "finding_id": "uuid"},
    "photograph_reading": {
        "photograph_id": "uuid",
        "agent_id": "uuid",
        "outcome": "text",
        "disposition": "text",
        "rules_sent": "smallint",
        "number_seen": "text",
        "reason": "text",
        "model": "text",
        "prompt_version": "text",
        "input_tokens": "bigint",
        "output_tokens": "bigint",
        "cache_read_tokens": "bigint",
        "cache_write_tokens": "bigint",
    },
    "photograph_reading_rule": {
        "reading_id": "uuid",
        "kind": "text",
        "rule_id": "uuid",
        "text_sha256": "text",
    },
    "photograph_reading_proposal": {
        "reading_id": "uuid",
        "kind": "text",
        "proposal_id": "uuid",
    },
    "violation_closing_proposal": {
        "violation_id": "uuid",
        "photograph_id": "uuid",
        "agent_id": "uuid",
        "proposal_id": "uuid",
    },
    "photograph_look": {
        "photograph_id": "uuid",
        "staff_user_id": "uuid",
        "note": "text",
    },
}
# The columns that may hold no value: a pickup weekday, the id of each of
# the seven actors, the closing a violation follows, the photograph of a
# closing, and the digits and the reason of a reading. Every other column
# must hold one.
MAY_BE_EMPTY = {
    ("inspection_rule", "pickup_weekday"),
    ("violation", "previous_closing_id"),
    ("violation_closing", "photograph_id"),
    ("photograph_reading", "number_seen"),
    ("photograph_reading", "reason"),
    *((table, f"{actor}_id") for table, actor in ACTORS.items()),
}
# A SHA-256 as a row holds it: 64 hexadecimal characters in lower case.
DIGEST = "0123456789abcdef" * 4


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


def _refused(constraint: str, insert_row: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_row(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


def _needs_a_value(column: str, insert_row: Any, *arguments: Any) -> None:
    """The insert is refused since that column holds no value, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_row(*arguments, **{column: None})
    assert _constraint(error.value) is None, (column, arguments)
    assert _column(error.value) == column, (column, arguments)
    assert "null value" in str(error.value)


def _ground(world: World) -> Ground:
    """The fixture's first association, its one home and its declaration,
    with one rule line for the lawn and one round."""
    company = world.company
    return Ground(
        company.id, world.association_id, company.unit_ids[0], company.document_id
    )


# --- Append-only (criterion 2) ----------------------------------------------------


@pytest.mark.django_db
def test_the_app_role_cannot_change_a_row(world: World) -> None:
    """protects=criterion 2: a rule line, a round, a photograph, its bytes,
    a withdrawal, a violation, a closing, a finding, a notice and a
    sighting cannot be changed or removed through the database by the app;
    fails_when=an `UPDATE`, a `DELETE` or a `TRUNCATE` of one of the ten
    tables, or a lock of its rows for an update, is accepted for the app
    role, by raw SQL or through the ORM, or is refused by anything but the
    role's missing privilege on that very table;
    no_claim=one row of each table, written by raw SQL; the owner role is
    in the next two tests, and the grants themselves in the one after.
    """
    assert _current_user() == "homeagent_app"
    company = world.company
    made = one_of_each(
        company.id, world.association_id, company.unit_ids[0], company.document_id
    )
    stored = inspection_rows()
    assert tuple(stored) == TABLES
    assert [len(rows) for rows in stored.values()] == [1] * 15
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
            ProgrammingError, match="permission denied for table inspection_rule"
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
    assert inspection_rows() == stored


def _owner_rows() -> dict[str, UUID]:
    """A company with one association, one home and one document, and one
    row of each of the ten tables, written through the owner alias, which
    the fixtures' uncommitted rows are invisible to. Returns the id of the
    row in each table."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Inspections Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = insert(
        "association",
        {
            "company_id": OWNER_COMPANY,
            "name": "Owner Inspections Association",
            "kind": "hoa",
            "state": "TX",
        },
        "owner",
    )
    unit_id = insert_unit(OWNER_COMPANY, association_id, "1", "owner")
    document_id = insert_document(OWNER_COMPANY, association_id, using="owner")
    return one_of_each(OWNER_COMPANY, association_id, unit_id, document_id, "owner")


@pytest.mark.django_db(databases=["default", "owner"])
def test_rows_cannot_be_changed_by_the_owner_role() -> None:
    """protects=criterion 2: a row of the ten tables cannot be changed or
    deleted even by the role that holds every privilege, and that role,
    too, reads a row only inside its company's fence;
    fails_when=a table lacks the trigger that refuses an `UPDATE` or a
    `DELETE`, so that the owner role's statement is carried out, the
    trigger does not say which table and which statement it refused, or
    the fence of one of the ten is not forced, so that the owner role
    reads its rows with another company set;
    no_claim=rows written through the owner alias, in this test; the owner
    role can still drop a trigger.
    """
    made = _owner_rows()
    assert _current_user("owner") == "homeagent_owner"
    assert tuple(made) == TABLES
    stored = inspection_rows("owner")
    assert [len(rows) for rows in stored.values()] == [1] * 15
    # The fence is forced: the owner role, too, reads a row of the ten only
    # with the row's own company set.
    set_company(uuid4(), using="owner")
    assert inspection_rows("owner") == {table: [] for table in TABLES}
    set_company(None, using="owner")
    assert inspection_rows("owner") == {table: [] for table in TABLES}
    set_company(OWNER_COMPANY, using="owner")
    assert inspection_rows("owner") == stored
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
    assert inspection_rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_tables() -> None:
    """protects=criterion 2: none of the ten tables can be emptied, even by
    the role that holds every privilege;
    fails_when=a `TRUNCATE` of one of the ten, with `CASCADE`, with every
    table that references it, or alone where nothing references it, is
    carried out for the owner role, or is refused by anything but that
    table's own trigger; or a `TRUNCATE` of a table another of the ten
    references, alone, is refused by anything but the reference to it;
    no_claim=the owner role can still drop a trigger.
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
    refused_by_the_trigger_of("inspection_rule", f"TRUNCATE {', '.join(TABLES)}")
    refused_by_the_trigger_of(
        "photograph_look", f"TRUNCATE {', '.join(reversed(TABLES))}"
    )


@pytest.mark.django_db
def test_triggers_privileges_and_constraints_exist() -> None:
    """protects=criterion 2 and the section "Tables": each of the ten
    tables exists with the columns the spec gives it and has what the
    migration gives it: its two append-only triggers; the app role's
    `SELECT` and `INSERT` and nothing else; the fence, forced; its keys,
    its checks, its references of one column to a row of the same company
    and its references of several columns, none of them deferred; and no
    index beyond those of its keys and of its references;
    fails_when=a table, a column, a trigger, a grant, the fence or its
    forcing, a key, a check or a reference is missing or is another, a
    column that must hold a value may be empty, a constraint or an index
    was added, the key of a home's one open violation takes two rows that
    name no closing for two, or the fence test's two lists do not hold the
    fifteen tables and their 33 references;
    no_claim=the catalog is read; what each of them refuses is held by the
    other tests of this file, by test_database_rules.py and, for the five
    tables of the agent that reads the photographs, by
    test_reading_tables.py. A check's condition is not read here.
    """
    tables = list(TABLES)
    assert len(tables) == len(set(tables)) == 15
    # Each of the fifteen is a table.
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
    assert len(MAY_BE_EMPTY) == 12

    # The triggers. A trigger's type is a set of bits: 1 for each row, 2
    # for before, 8 for a delete, 16 for an update and 32 for a truncate.
    triggers = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgenabled::text, p.proname, tgtype "
        "FROM pg_trigger t JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid::regclass::text = ANY(%s) AND NOT tgisinternal",
        [tables],
    )
    assert sorted(triggers) == sorted(
        (table, f"{table}_{suffix}", "O", "inspections_append_only", kind)
        for table in tables
        for suffix, kind in (("immutable", 1 + 2 + 8 + 16), ("no_truncate", 2 + 32))
    )
    assert len(triggers) == 30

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

    # Every constraint. PostgreSQL 18 lists a column that must hold a value
    # as a constraint of the kind `n`: those are read above, and are left
    # out here.
    names = (
        "(SELECT array_agg(a.attname::text ORDER BY k.ord) "
        "FROM unnest({key}) WITH ORDINALITY AS k(attnum, ord) "
        "JOIN pg_attribute a ON a.attrelid = {rel} AND a.attnum = k.attnum)"
    )
    keys: dict[str, dict[str, tuple[str, ...]]] = {table: {} for table in tables}
    checks: dict[str, dict[str, tuple[str, ...]]] = {table: {} for table in tables}
    same_company = set()
    wide: dict[str, dict[str, Any]] = {table: {} for table in tables}
    made_by_django: dict[str, set[tuple[str, str]]] = {table: set() for table in tables}
    for table, name, kind, own, target, theirs, deferrable in run_sql(
        "SELECT c.conrelid::regclass::text, c.conname, c.contype::text, "
        + names.format(key="c.conkey", rel="c.conrelid")
        + ", CASE WHEN c.confrelid = 0 THEN NULL "
        "ELSE c.confrelid::regclass::text END, "
        + names.format(key="c.confkey", rel="c.confrelid")
        + ", c.condeferrable FROM pg_constraint c "
        "WHERE c.conrelid::regclass::text = ANY(%s) AND c.contype <> 'n'",
        [tables],
    ):
        if kind in ("p", "u"):
            keys[table][name] = tuple(own)
        elif kind == "c":
            checks[table][name] = tuple(sorted(own))
        elif name.endswith("_same_company"):
            assert kind == "f"
            # To the same company's row, and held at once: not deferred.
            assert (tuple(own[:1]), tuple(theirs), deferrable) == (
                ("company_id",),
                ("company_id", "id"),
                False,
            ), name
            assert name == f"{table}_{own[1]}_same_company"
            same_company.add((table, own[1], target))
        elif name.endswith("_fk"):
            assert (kind, deferrable) == ("f", False), name
            wide[table][name] = (tuple(own), target, tuple(theirs))
        else:
            # Django names its own references of one column with a hash:
            # they are held by what they point at, not by name.
            assert kind == "f" and len(own) == 1 and theirs == ["id"], name
            made_by_django[table].add((own[0], target))
    assert keys == {
        table: {
            f"{table}_pkey": ("id",),
            f"{table}_company_id_uniq": ("company_id", "id"),
            **own_keys,
        }
        for table, own_keys in KEYS.items()
    }
    assert checks == CHECKS
    assert same_company == set(REFERENCES)
    assert len(REFERENCES) == len(set(REFERENCES)) == 33
    assert wide == {table: WIDE_REFERENCES.get(table, {}) for table in tables}
    assert made_by_django == {
        table: {
            ("company_id", "company"),
            *(
                (column, parent)
                for child, column, parent in REFERENCES
                if child == table
            ),
        }
        for table in tables
    }
    # Two violations of a home and a kind that name no closing are one key
    # and not two: the key takes two empty values for the same.
    assert run_sql(
        "SELECT indnullsnotdistinct FROM pg_index "
        "WHERE indexrelid = 'violation_unit_kind_previous_closing_uniq'::regclass"
    ) == [(True,)]
    # The seven pairs of an actor have their two checks, and the eight
    # tables with no actor none.
    for table in tables:
        of_an_actor = {
            name
            for name in CHECKS[table]
            if name.endswith(("_by_type_check", "_by_id_check"))
        }
        pairs = {
            column.removesuffix("_type").removesuffix("_id")
            for column in COLUMNS[table]
            if column.endswith(("_by_type", "_by_id"))
        }
        if table in ACTORS:
            assert pairs == {ACTORS[table]}
            assert of_an_actor == {
                f"{table}_{ACTORS[table]}_type_check",
                f"{table}_{ACTORS[table]}_id_check",
            }
        else:
            assert (pairs, of_an_actor) == (set(), set())
    assert len(ACTORS) == 7

    # The fence test knows the fifteen tables, with no row for a company
    # of the fixture, and their 33 references.
    for table in tables:
        assert FENCED_TABLES[table] == ("company_id", 0)
    assert {
        reference for reference in SAME_COMPANY_REFERENCES if reference[0] in tables
    } == set(REFERENCES)

    # No index beyond one for each key and the one Django gives each of
    # its references, the company's among them.
    indexes = dict(
        run_sql(
            "SELECT tablename, count(*) FROM pg_indexes WHERE tablename = ANY(%s) "
            "GROUP BY 1",
            [tables],
        )
    )
    assert indexes == {
        table: 2 + len(KEYS[table]) + len(made_by_django[table]) for table in tables
    }
    assert indexes == {
        "inspection_rule": 5,
        "inspection_round": 5,
        "inspection_photograph": 6,
        "inspection_photograph_image": 5,
        "inspection_photograph_withdrawal": 5,
        "violation": 9,
        "violation_closing": 8,
        "inspection_finding": 7,
        "violation_notice": 7,
        "violation_notice_sighting": 6,
        "photograph_reading": 6,
        "photograph_reading_rule": 6,
        "photograph_reading_proposal": 7,
        "violation_closing_proposal": 9,
        "photograph_look": 6,
    }


# --- A row keeps the rules of the section "Tables" --------------------------------


@pytest.mark.django_db
def test_a_rule_line_and_a_round_keep_the_rules(world: World) -> None:
    """protects=a rule line and a round are well formed whoever writes
    them: a rule line is of one of the six kinds, cites a section number
    of 1 to 20 characters, and holds a pickup weekday from 0 to 6 exactly
    when it is for trash containers; an association has one round for a
    day;
    fails_when=the database accepts a kind outside the six, an empty
    section number or one of 21 characters, a weekday of -1 or 7, a rule
    line for trash containers with no weekday or one for another kind with
    one, a second round of an association on one day, or a day that is
    none;
    no_claim=each insert is made as the app role with the company set, and
    differs from one that is accepted in the one thing that is wrong; the
    database does not hold a rule line's document to its association or
    its section to the document: both are the command's. The rows that
    are taken here are of the first three kinds: each of the six in each
    table that holds a kind is test_six_kinds_tables.py's.
    """
    assert _current_user() == "homeagent_app"
    ground = _ground(world)
    rule, walk = "inspection_rule", "inspection_round"

    # A kind is one of the six, as written.
    for value in ("paint", "fences", "Lawn", "LAWN", "trash", " lawn", ""):
        _refused("inspection_rule_kind_check", ground.row, rule, kind=value)
    ground.row(rule, kind="lawn")
    ground.row(rule, kind="vehicles")
    ground.row(rule, kind="trash_containers", pickup_weekday=3)

    # A section's number is 1 to 20 characters, counted as characters.
    for value in ("", "4" * 21, "é" * 21):
        _refused(
            "inspection_rule_section_number_check",
            ground.row,
            rule,
            section_number=value,
        )
    for value in ("4", "5.8", "4" * 20, "é" * 20):
        ground.row(rule, section_number=value)

    # A pickup weekday is 0, Monday, to 6, Sunday.
    for weekday in (-1, 7, 70):
        _refused(
            "inspection_rule_pickup_weekday_check",
            ground.row,
            rule,
            kind="trash_containers",
            pickup_weekday=weekday,
        )
    for weekday in (0, 1, 2, 3, 4, 5, 6):
        ground.row(rule, kind="trash_containers", pickup_weekday=weekday)
    # And is set exactly when the kind is trash containers.
    _refused(
        "inspection_rule_pickup_weekday_kind_check",
        ground.row,
        rule,
        kind="trash_containers",
    )
    for kind in ("lawn", "vehicles"):
        for weekday in (0, 3, 6):
            _refused(
                "inspection_rule_pickup_weekday_kind_check",
                ground.row,
                rule,
                kind=kind,
                pickup_weekday=weekday,
            )

    # A line that withdraws the kind's rule, and a line equal to the one
    # before it: each is one more row, and none is refused.
    lines = [
        ground.row(rule, in_force=False),
        ground.row(rule, in_force=True),
        ground.row(rule, in_force=True),
    ]
    assert len(set(lines)) == 3

    # One round for a day of an association.
    day = "2025-03-10"
    ground.row(walk, walked_on=day)
    _refused("inspection_round_association_day_uniq", ground.row, walk, walked_on=day)
    _refused(
        "inspection_round_association_day_uniq",
        ground.row,
        walk,
        walked_on=day,
        started_by_type="staff",
        started_by_id=world.staff_ids["manager"],
    )
    # The same day in the company's other association, and another day in
    # this one, a day in the future among them.
    ground.row(walk, walked_on=day, association_id=world.company.association_ids[1])
    for other_day in ("2025-03-09", "2025-03-11", "9999-12-31"):
        ground.row(walk, walked_on=other_day)
    with pytest.raises(DataError), transaction.atomic():
        ground.row(walk, walked_on="2025-02-30")


@pytest.mark.django_db
def test_a_photograph_its_bytes_and_a_withdrawal_keep_the_rules(world: World) -> None:
    """protects=a photograph's row is well formed whoever writes it: its
    SHA-256 is 64 hexadecimal characters in lower case, its count 1 to
    1,500,000, its type `image/png` and each side 1 to 4,096 pixels; its
    bytes are 1 to 1,500,000; and a withdrawal says why in 1 to 300
    characters;
    fails_when=the database accepts a SHA-256 of another length, in upper
    case, with a character outside the sixteen or with a line's end after
    it; a count or a side of 0 or one past its limit; another type than
    `image/png`; no bytes or 1,500,001 of them; or a withdrawal with no
    reason or one of 301 characters;
    no_claim=the database does not hold a photograph's count to the length
    of its bytes, or its home to the round's association: both are the
    command's. That the bytes have the SHA-256 their row names is in
    test_database_rules.py.
    """
    assert _current_user() == "homeagent_app"
    ground = _ground(world)
    company_id = ground.company_id
    photograph = "inspection_photograph"

    # A SHA-256 is 64 hexadecimal characters in lower case, and nothing
    # more.
    assert len(DIGEST) == 64
    for value in (
        "",
        DIGEST[:63],
        DIGEST + "0",
        DIGEST.upper(),
        "A" + DIGEST[1:],
        "g" + DIGEST[1:],
        " " + DIGEST[1:],
        DIGEST[:63] + " ",
        DIGEST[:63] + "\n",
        DIGEST + "\n",
        "é" + DIGEST[1:],
        # A digit of full width, which a pattern of another collation
        # could take for a digit.
        "０" + DIGEST[1:],
    ):
        _refused(
            "inspection_photograph_sha256_check", ground.row, photograph, sha256=value
        )
    for value in (DIGEST, "0" * 64, "f" * 64, sha256(b"any bytes")):
        ground.row(photograph, sha256=value)

    # A count of 1 to 1,500,000 bytes.
    for count in (0, -1, 1_500_001):
        _refused(
            "inspection_photograph_byte_count_check",
            ground.row,
            photograph,
            byte_count=count,
        )
    for count in (1, 1_500_000):
        ground.row(photograph, byte_count=count)

    # PNG alone.
    for value in (
        "image/jpeg",
        "image/gif",
        "image/svg+xml",
        "text/plain",
        "IMAGE/PNG",
        "image/png ",
        "png",
        "",
    ):
        _refused(
            "inspection_photograph_content_type_check",
            ground.row,
            photograph,
            content_type=value,
        )

    # Each side 1 to 4,096 pixels.
    for side in ("width", "height"):
        for pixels in (0, -1, 4_097):
            _refused(
                f"inspection_photograph_{side}_check",
                ground.row,
                photograph,
                **{side: pixels},
            )
        for pixels in (1, 4_096):
            ground.row(photograph, **{side: pixels})
    ground.row(photograph, width=4_096, height=4_096)

    # The bytes are 1 to 1,500,000. Each photograph's row names the bytes
    # that are tried, so that their length alone is what is wrong.
    def a_photograph_of(content: bytes) -> UUID:
        return ground.row(photograph, sha256=sha256(content), byte_count=1)

    largest = b"\x00" * 1_500_000
    for content in (b"", largest + b"\x00"):
        _refused(
            "inspection_photograph_image_content_length_check",
            insert_image,
            company_id,
            a_photograph_of(content),
            content,
        )
    for content in (b"\x00", largest):
        stored = insert_image(company_id, a_photograph_of(content), content)
        assert run_sql(
            "SELECT octet_length(content) FROM inspection_photograph_image "
            "WHERE id = %s",
            [stored],
        ) == [(len(content),)]

    # Why a photograph was withdrawn: 1 to 300 characters.
    withdrawal = "inspection_photograph_withdrawal"
    for value in ("", "w" * 301, "é" * 301):
        _refused(
            "inspection_photograph_withdrawal_why_check",
            ground.row,
            withdrawal,
            why=value,
        )
    for value in ("w", "w" * 300, "é" * 300):
        ground.row(withdrawal, why=value)


@pytest.mark.django_db
def test_a_violation_its_closing_and_a_finding_keep_the_rules(world: World) -> None:
    """protects=a violation, its closing and a finding are well formed
    whoever writes them: each is of one of the six kinds; a closing and
    a finding carry the home and the kind of the violation they name; a
    closing is `cured` or `withdrawn`, names a photograph exactly when it
    is a cure, and has a note of at most 300 characters, of at least one
    for a withdrawal; a finding says what was seen in 1 to 300 characters;
    fails_when=the database accepts a kind outside the six, a closing
    with another home or another kind than its violation's, a finding of
    another kind than its violation's, a reason outside the two, a cure
    with no photograph, a withdrawal with one, a note of 301 characters, a
    withdrawal with no note, or an observation that is empty or of 301
    characters;
    no_claim=each insert differs from one that is accepted in the one
    thing that is wrong. The database does not hold a finding's rule line
    to its kind, a finding's photograph to its violation's home, a
    violation's home to its association, or a closing's photograph to the
    violation's home: those are the commands'. The rows that are taken
    here are of the first three kinds: each of the six in each table that
    holds a kind is test_six_kinds_tables.py's.
    """
    assert _current_user() == "homeagent_app"
    ground = _ground(world)
    company_id, association_id = ground.company_id, ground.association_id
    violation, closing, finding = "violation", "violation_closing", "inspection_finding"

    # A kind is one of the six, in each of the three tables.
    for value in ("paint", "fences", "Lawn", "trash", ""):
        _refused("violation_kind_check", ground.row, violation, kind=value)
        _refused("violation_closing_kind_check", ground.row, closing, kind=value)
        _refused("inspection_finding_kind_check", ground.row, finding, kind=value)
    for kind in ("lawn", "trash_containers", "vehicles"):
        home = ground.home()
        of_kind = insert_violation(company_id, association_id, home, kind=kind)
        insert_finding(
            company_id,
            ground.row("inspection_photograph"),
            ground.rule_id,
            of_kind,
            kind=kind,
        )
        insert_closing(company_id, of_kind, home, kind=kind)

    # A closing carries its violation's home and its kind, and a finding
    # its violation's kind.
    home, another_home = ground.home(), ground.home()
    open_one = insert_violation(company_id, association_id, home)
    photograph_id = ground.row("inspection_photograph")
    _refused(
        "violation_closing_violation_unit_kind_fk",
        insert_closing,
        company_id,
        open_one,
        another_home,
    )
    for kind in ("trash_containers", "vehicles"):
        _refused(
            "violation_closing_violation_unit_kind_fk",
            insert_closing,
            company_id,
            open_one,
            home,
            kind=kind,
        )
        _refused(
            "inspection_finding_violation_kind_fk",
            insert_finding,
            company_id,
            photograph_id,
            ground.rule_id,
            open_one,
            kind=kind,
        )

    # A closing's reason is one of the two.
    for value in ("fixed", "Cured", "CURED", "closed", "open", ""):
        _refused(
            "violation_closing_reason_check",
            insert_closing,
            company_id,
            open_one,
            home,
            reason=value,
        )
    # It names a photograph exactly when it is a cure.
    _refused(
        "violation_closing_photograph_check",
        insert_closing,
        company_id,
        open_one,
        home,
        reason="cured",
        note="",
    )
    _refused(
        "violation_closing_photograph_check",
        insert_closing,
        company_id,
        open_one,
        home,
        photograph_id=photograph_id,
    )
    # Its note is at most 300 characters, whatever the reason, and at
    # least one for a withdrawal.
    cure = {"reason": "cured", "photograph_id": photograph_id}
    for value in ("n" * 301, "é" * 301):
        _refused(
            "violation_closing_note_check",
            insert_closing,
            company_id,
            open_one,
            home,
            note=value,
        )
        _refused(
            "violation_closing_note_check",
            insert_closing,
            company_id,
            open_one,
            home,
            note=value,
            **cure,
        )
    _refused(
        "violation_closing_note_withdrawn_check",
        insert_closing,
        company_id,
        open_one,
        home,
        note="",
    )
    for columns in (
        {**cure, "note": ""},
        {**cure, "note": "n"},
        {**cure, "note": "é" * 300},
        {"note": "n"},
        {"note": "é" * 300},
    ):
        ground.row(closing, **columns)
    # Nothing above closed the violation.
    assert not run_sql(
        "SELECT 1 FROM violation_closing WHERE violation_id = %s", [open_one]
    )

    # What was seen: 1 to 300 characters.
    for value in ("", "o" * 301, "é" * 301):
        _refused(
            "inspection_finding_observation_check",
            ground.row,
            finding,
            observation=value,
        )
    for value in ("o", "o" * 300, "é" * 300):
        ground.row(finding, observation=value)


@pytest.mark.django_db
def test_a_notice_keeps_the_rules(world: World) -> None:
    """protects=a notice is well formed whoever writes it: its number is 1
    or more, its cure-by day is on or after its own date, and its letter
    is 1 to 40,000 characters;
    fails_when=the database accepts a number of 0 or below, a cure-by day
    before the notice's date, a day that is none, an empty letter or one
    of 40,001 characters;
    no_claim=each insert differs from one that is accepted in the one
    thing that is wrong. The database does not hold a notice's number to
    the notices before it, its date to a sighting's or its rule line and
    its photograph to its violation: those are the command's. What a
    letter says is not the database's.
    """
    assert _current_user() == "homeagent_app"
    ground = _ground(world)
    notice = "violation_notice"

    for number in (0, -1):
        _refused("violation_notice_number_check", ground.row, notice, number=number)
    for number in (1, 2, 40):
        ground.row(notice, number=number)

    for cure_by in ("2025-02-13", "2024-02-14", "0001-01-01"):
        _refused(
            "violation_notice_cure_by_check",
            ground.row,
            notice,
            notice_date="2025-02-14",
            cure_by=cure_by,
        )
    for cure_by in ("2025-02-14", "2025-02-15", "9999-12-31"):
        ground.row(notice, notice_date="2025-02-14", cure_by=cure_by)
    for column in ("notice_date", "cure_by"):
        with pytest.raises(DataError), transaction.atomic():
            ground.row(notice, **{column: "2025-02-30"})

    for value in ("", "l" * 40_001, "é" * 40_001):
        _refused("violation_notice_letter_check", ground.row, notice, letter=value)
    for value in ("l", "l" * 40_000, "é" * 40_000):
        ground.row(notice, letter=value)


@pytest.mark.django_db
def test_a_row_says_who_recorded_it(world: World) -> None:
    """protects=each of the seven tables that say who recorded a row holds
    an actor of one of the three types, with an id exactly when the actor
    is not the system;
    fails_when=the database accepts a type outside `staff`, `agent` and
    `system`, the system with an id, or a staff member or an agent with
    none, in one of the seven tables;
    no_claim=the id is not a reference: the database does not hold it to a
    staff member or an agent of the company.
    """
    assert _current_user() == "homeagent_app"
    ground = _ground(world)
    staff, agent = world.staff_ids["manager"], world.agent.id
    for table, actor in ACTORS.items():
        kind, who = f"{actor}_type", f"{actor}_id"
        its_id = f"{table}_{actor}_id_check"
        _refused(its_id, ground.row, table, **{kind: "system", who: staff})
        _refused(its_id, ground.row, table, **{kind: "staff", who: None})
        _refused(its_id, ground.row, table, **{kind: "agent", who: None})
        for value in ("owner", "person", "Staff", "SYSTEM", ""):
            _refused(
                f"{table}_{actor}_type_check",
                ground.row,
                table,
                **{kind: value, who: staff},
            )
        ground.row(table, **{kind: "system", who: None})
        ground.row(table, **{kind: "staff", who: staff})
        ground.row(table, **{kind: "agent", who: agent})


@pytest.mark.django_db
def test_one_row_where_a_key_allows_one(world: World) -> None:
    """protects=a photograph has one row of bytes and is withdrawn once, a
    violation is closed once, a photograph holds one finding for a
    violation, a violation's notices have each a number of its own, and a
    notice reports a finding once;
    fails_when=the database accepts a second row of bytes or a second
    withdrawal of one photograph, a second closing of one violation, a
    second finding of one photograph for one violation, two notices of one
    violation with one number, or one finding twice under one notice; or
    refuses the row beside it that the key allows;
    no_claim=the key of a round's day is in the test of a rule line and a
    round, and the key of a home's one open violation in
    test_database_rules.py.
    """
    assert _current_user() == "homeagent_app"
    ground = _ground(world)
    company_id, association_id = ground.company_id, ground.association_id
    rule_id = ground.rule_id
    photograph_id = ground.row("inspection_photograph")
    another_photograph = ground.row("inspection_photograph")

    insert_image(company_id, photograph_id)
    _refused(
        "inspection_photograph_image_photograph_uniq",
        insert_image,
        company_id,
        photograph_id,
    )
    insert_image(company_id, another_photograph)

    insert_withdrawal(company_id, photograph_id)
    _refused(
        "inspection_photograph_withdrawal_photograph_uniq",
        insert_withdrawal,
        company_id,
        photograph_id,
        why="Once more.",
    )
    insert_withdrawal(company_id, another_photograph)

    home = ground.home()
    lawn = insert_violation(company_id, association_id, home)
    vehicles = insert_violation(company_id, association_id, home, kind="vehicles")

    # One finding of a photograph for a violation: the same photograph
    # holds one for another violation, and another photograph one for
    # this.
    finding_id = insert_finding(company_id, photograph_id, rule_id, lawn)
    _refused(
        "inspection_finding_photograph_violation_uniq",
        insert_finding,
        company_id,
        photograph_id,
        rule_id,
        lawn,
        observation="Other words.",
    )
    insert_finding(company_id, photograph_id, rule_id, vehicles, kind="vehicles")
    later_finding = insert_finding(company_id, another_photograph, rule_id, lawn)

    # A number of its own for each notice of a violation.
    notice_id = insert_notice(company_id, lawn, rule_id, photograph_id)
    _refused(
        "violation_notice_violation_number_uniq",
        insert_notice,
        company_id,
        lawn,
        rule_id,
        another_photograph,
        notice_date="2025-03-14",
        cure_by="2025-03-28",
    )
    second_notice = insert_notice(
        company_id, lawn, rule_id, another_photograph, number=2
    )
    insert_notice(company_id, vehicles, rule_id, photograph_id)

    # A notice reports a finding once, and two notices may report one.
    insert_sighting(company_id, notice_id, finding_id)
    _refused(
        "violation_notice_sighting_notice_finding_uniq",
        insert_sighting,
        company_id,
        notice_id,
        finding_id,
    )
    insert_sighting(company_id, second_notice, finding_id)
    insert_sighting(company_id, second_notice, later_finding)

    # A violation is closed once, whatever the second closing says.
    insert_closing(company_id, lawn, home)
    _refused(
        "violation_closing_violation_uniq",
        insert_closing,
        company_id,
        lawn,
        home,
        note="Once more.",
    )
    _refused(
        "violation_closing_violation_uniq",
        insert_closing,
        company_id,
        lawn,
        home,
        reason="cured",
        photograph_id=another_photograph,
        note="",
    )
    insert_closing(company_id, vehicles, home, kind="vehicles")


@pytest.mark.django_db
def test_a_row_holds_every_value_it_must(world: World) -> None:
    """protects=a row of the ten tables holds every value the spec's
    tables give it: only a pickup weekday, an actor's id, the closing a
    violation follows and a closing's photograph may be empty;
    fails_when=the database accepts a row with no value in a column that
    must hold one, or a row that names no company;
    no_claim=which columns may be empty is read from the catalog in the
    test of the triggers, the privileges and the constraints; here each
    other column is tried with none.
    """
    assert _current_user() == "homeagent_app"
    ground = _ground(world)
    tried = 0
    for table, own in COLUMNS.items():
        for column in own:
            if (table, column) in MAY_BE_EMPTY:
                continue
            _needs_a_value(column, ground.row, table)
            tried += 1
        # A row that names no company is outside every company's fence.
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            ground.row(table, company_id=None)
    assert tried == sum(len(own) for own in COLUMNS.values()) - len(MAY_BE_EMPTY)
    assert tried == 73
    # The same rows with every value are accepted.
    for table in TABLES:
        ground.row(table)


@pytest.mark.django_db
def test_a_row_names_rows_of_its_own_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=design rule 1's fence at a reference: a row of the fifteen
    tables names an association, a document, a home, an agent, a proposal,
    a staff member and rows of the fifteen of its own company, through
    each of its 33 references of one column;
    fails_when=a row of company A that names a row of company B in one of
    the 33 columns is accepted, or is refused by anything but that
    column's reference to a row of the same company; or a row that names a
    row that does not exist is accepted;
    no_claim=company B's rows are one of each table, written by raw SQL,
    and its agent, its proposal and its admin, which the fixture made.
    Where the row also breaks a reference of several columns, a
    violation's closing before it and a closing's violation and home, the
    reference of one column is the one PostgreSQL asks first, since the
    migration made it first.
    """
    assert _current_user() == "homeagent_app"
    a, b = world.company, two_companies.b
    set_company(b.id)
    theirs = one_of_each(b.id, b.association_ids[0], b.unit_ids[0], b.document_id)
    their_rows = inspection_rows()
    # The proposal a row of the five would name: the one `one_of_each`
    # found for company B.
    their_proposal = a_proposal(b.id)
    set_company(a.id)
    assert inspection_rows() == {table: [] for table in TABLES}
    ground = _ground(world)
    foreign = {
        "association": b.association_ids[0],
        "document": b.document_id,
        "unit": b.unit_ids[0],
        "agent": b.agent_id,
        "proposal": their_proposal,
        "staff_user": b.admin_id,
        **theirs,
    }
    for child, column, parent in REFERENCES:
        # A closing names a photograph only as a cure.
        cure = (
            {"reason": "cured", "note": ""}
            if (child, column) == ("violation_closing", "photograph_id")
            else {}
        )
        # The other company's row is there, and a reference of one column
        # alone would take it.
        _refused(
            f"{child}_{column}_same_company",
            ground.row,
            child,
            **{column: foreign[parent]},
            **cure,
        )
        with pytest.raises(IntegrityError), transaction.atomic():
            ground.row(child, **{column: uuid4()}, **cure)
    # The same rows with their own company's rows are accepted, a cure
    # with its photograph among them.
    for table in TABLES:
        ground.row(table)
    ground.row(
        "violation_closing",
        reason="cured",
        note="",
        photograph_id=ground.row("inspection_photograph"),
    )
    # A row of the other company cannot be written from here either.
    for table in TABLES:
        with (
            pytest.raises(ProgrammingError, match="row-level security"),
            transaction.atomic(),
        ):
            ground.row(table, company_id=b.id)
    set_company(b.id)
    assert inspection_rows() == their_rows

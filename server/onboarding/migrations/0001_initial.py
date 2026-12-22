"""The three tables of an association's rule sheet
(docs/specs/m5-1-association-onboarding.md, "Tables and commands"). Written by
hand.

It creates three tables and touches no other."""

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

# In the order they are made: a rule names a reading, which names a request.
TABLES = ("sheet_request", "sheet_reading", "association_rule")

# Checks Django's constraint classes do not express plainly. A side that
# could be null says so in so many words: a check that comes out null passes.
CHECKS = (
    (
        "sheet_request",
        "documents",
        (
            "jsonb_typeof(document_ids) = 'array'"
            " AND jsonb_array_length(document_ids) >= 1"
        ),
    ),
    (
        "sheet_request",
        "names",
        (
            "char_length(model) BETWEEN 1 AND 200"
            " AND char_length(prompt_version) BETWEEN 1 AND 200"
        ),
    ),
    ("sheet_reading", "usable", "(outcome = 'read') = (disposition = 'usable')"),
    (
        "sheet_reading",
        "lists",
        (
            "jsonb_typeof(stood) = 'array' AND jsonb_typeof(dropped) = 'array'"
            " AND jsonb_typeof(other) = 'array' AND jsonb_typeof(proposals) = 'object'"
            # A reply holds at most this many, whatever became of each.
            " AND jsonb_array_length(stood) + jsonb_array_length(dropped)"
            " + jsonb_array_length(other) <= 100"
        ),
    ),
    # A request whose documents were not read holds nothing found.
    (
        "sheet_reading",
        "nothing_read",
        (
            "outcome = 'read' OR (stood = '[]'::jsonb AND dropped = '[]'::jsonb"
            " AND other = '[]'::jsonb AND proposals = '{}'::jsonb)"
        ),
    ),
    (
        "sheet_reading",
        "names",
        (
            "char_length(model) BETWEEN 1 AND 200"
            " AND char_length(prompt_version) BETWEEN 1 AND 200"
        ),
    ),
    # A value is a number, a choice or a text, by its kind, and none of them
    # where no rule is set.
    (
        "association_rule",
        "value",
        (
            "(number IS NOT NULL) = (kind NOT IN ('choice', 'no_rule', 'text'))"
            " AND (choice IS NOT NULL) = (kind = 'choice')"
            " AND (text IS NOT NULL) = (kind = 'text')"
            " AND (number IS NULL OR number >= 0)"
            " AND (choice IS NULL OR char_length(choice) BETWEEN 1 AND 200)"
            " AND (text IS NULL OR char_length(text) BETWEEN 1 AND 200)"
        ),
    ),
    (
        "association_rule",
        "source",
        (
            "(document_id IS NULL) = (section_number IS NULL)"
            " AND (document_id IS NULL) = (quotation IS NULL)"
            " AND (quotation IS NULL OR char_length(quotation) BETWEEN 1 AND 20000)"
        ),
    ),
    # What a reading gave stands on a sentence, and is never a person's text.
    (
        "association_rule",
        "read",
        "reading_id IS NULL OR (document_id IS NOT NULL AND kind <> 'text')",
    ),
    ("association_rule", "rule", "char_length(rule) BETWEEN 1 AND 200"),
)
CHECKS_SQL = "".join(
    f"""
ALTER TABLE {table} ADD CONSTRAINT {table}_{name}_check
  CHECK ({condition});
"""
    for table, name, condition in CHECKS
)
CHECKS_REVERSE_SQL = "".join(
    f"""
ALTER TABLE {table} DROP CONSTRAINT {table}_{name}_check;
"""
    for table, name, _ in reversed(CHECKS)
)

# On top of the two-column same-company constraints: a reading is of its
# request's association, and a rule's document and reading are of the rule's.
# `document` has its key of three columns from its own app; the first two
# statements give this app's tables theirs.
SAME_PARENT_SQL = """
ALTER TABLE sheet_request
  ADD CONSTRAINT sheet_request_association_id_uniq
  UNIQUE (company_id, association_id, id);
ALTER TABLE sheet_reading
  ADD CONSTRAINT sheet_reading_association_id_uniq
  UNIQUE (company_id, association_id, id);
ALTER TABLE sheet_reading
  ADD CONSTRAINT sheet_reading_request_id_same_association
  FOREIGN KEY (company_id, association_id, request_id)
  REFERENCES sheet_request (company_id, association_id, id);
ALTER TABLE association_rule
  ADD CONSTRAINT association_rule_document_id_same_association
  FOREIGN KEY (company_id, association_id, document_id)
  REFERENCES document (company_id, association_id, id);
ALTER TABLE association_rule
  ADD CONSTRAINT association_rule_reading_id_same_association
  FOREIGN KEY (company_id, association_id, reading_id)
  REFERENCES sheet_reading (company_id, association_id, id);
"""
SAME_PARENT_REVERSE_SQL = """
ALTER TABLE association_rule
  DROP CONSTRAINT association_rule_reading_id_same_association;
ALTER TABLE association_rule
  DROP CONSTRAINT association_rule_document_id_same_association;
ALTER TABLE sheet_reading
  DROP CONSTRAINT sheet_reading_request_id_same_association;
ALTER TABLE sheet_reading
  DROP CONSTRAINT sheet_reading_association_id_uniq;
ALTER TABLE sheet_request
  DROP CONSTRAINT sheet_request_association_id_uniq;
"""

# The tables are append-only, for every role, the owner role included, by a
# function of this migration's own.
APPEND_ONLY_SQL = """
CREATE FUNCTION onboarding_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION onboarding_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION onboarding_append_only();
"""
    for table in TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(TABLES)
    )
    + """
DROP FUNCTION onboarding_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on the three.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(TABLES)} FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(TABLES)} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT


def _to(model: str, null: bool = False) -> Any:
    return models.ForeignKey(null=null, on_delete=PROTECT, to=model)


def _base() -> list[tuple[str, Any]]:
    """The two columns every table begins with."""
    return [
        (
            "id",
            models.UUIDField(
                db_default=django.db.models.functions.uuid.UUID7(),
                primary_key=True,
                serialize=False,
            ),
        ),
        (
            "created_at",
            models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
        ),
    ]


class Migration(migrations.Migration):
    initial = True

    dependencies = (
        ("accounts", "0001_initial"),
        ("actions", "0002_proposal_company_key"),
        ("documents", "0001_initial"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="SheetRequest",
            fields=[
                *_base(),
                ("document_ids", models.JSONField()),
                ("model", models.TextField()),
                ("prompt_version", models.TextField()),
                ("association", _to("tenancy.association")),
                ("company", _to("accounts.company")),
                ("staff_user", _to("accounts.staffuser")),
            ],
            options={"db_table": "sheet_request"},
        ),
        migrations.CreateModel(
            name="SheetReading",
            fields=[
                *_base(),
                ("outcome", models.TextField()),
                ("disposition", models.TextField()),
                ("stood", models.JSONField()),
                ("dropped", models.JSONField()),
                ("other", models.JSONField()),
                ("proposals", models.JSONField()),
                ("model", models.TextField()),
                ("prompt_version", models.TextField()),
                ("input_tokens", models.BigIntegerField()),
                ("output_tokens", models.BigIntegerField()),
                ("cache_read_tokens", models.BigIntegerField()),
                ("cache_write_tokens", models.BigIntegerField()),
                ("agent", _to("actions.agent")),
                ("association", _to("tenancy.association")),
                ("company", _to("accounts.company")),
                ("request", _to("onboarding.sheetrequest")),
            ],
            options={
                "db_table": "sheet_reading",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "request"),
                        name="sheet_reading_request_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(outcome__in=["read", "needs_person"]),
                        name="sheet_reading_outcome_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            disposition__in=[
                                "usable",
                                "level_off",
                                "tag_in_text",
                                "too_large",
                                "call_failed",
                                "refused",
                                "truncated",
                                "invalid_answer",
                                "documents_changed",
                                "level_changed",
                                "superseded",
                            ]
                        ),
                        name="sheet_reading_disposition_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(input_tokens__gte=0)
                        & models.Q(output_tokens__gte=0)
                        & models.Q(cache_read_tokens__gte=0)
                        & models.Q(cache_write_tokens__gte=0),
                        name="sheet_reading_counts_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="AssociationRule",
            fields=[
                *_base(),
                ("rule", models.TextField()),
                ("kind", models.TextField()),
                ("number", models.BigIntegerField(null=True)),
                ("choice", models.TextField(null=True)),
                ("text", models.TextField(null=True)),
                ("section_number", models.TextField(null=True)),
                ("quotation", models.TextField(null=True)),
                ("association", _to("tenancy.association")),
                ("company", _to("accounts.company")),
                ("document", _to("documents.document", null=True)),
                ("reading", _to("onboarding.sheetreading", null=True)),
                ("staff_user", _to("accounts.staffuser")),
            ],
            options={
                "db_table": "association_rule",
                "indexes": [
                    models.Index(
                        fields=["company", "association", "rule", "-id"],
                        name="association_rule_latest_idx",
                    )
                ],
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            kind__in=[
                                "cents",
                                "percent",
                                "days",
                                "months",
                                "years",
                                "month",
                                "count",
                                "pounds",
                                "choice",
                                "no_rule",
                                "text",
                            ]
                        ),
                        name="association_rule_kind_check",
                    )
                ],
            },
        ),
        *company_unique("sheet_request"),
        *company_unique("sheet_reading"),
        *company_unique("association_rule"),
        *same_company_fk("sheet_request", "association_id", "association"),
        *same_company_fk("sheet_request", "staff_user_id", "staff_user"),
        *same_company_fk("sheet_reading", "request_id", "sheet_request"),
        *same_company_fk("sheet_reading", "association_id", "association"),
        *same_company_fk("sheet_reading", "agent_id", "agent"),
        *same_company_fk("association_rule", "association_id", "association"),
        *same_company_fk("association_rule", "document_id", "document"),
        *same_company_fk("association_rule", "reading_id", "sheet_reading"),
        *same_company_fk("association_rule", "staff_user_id", "staff_user"),
        migrations.RunSQL(sql=SAME_PARENT_SQL, reverse_sql=SAME_PARENT_REVERSE_SQL),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *enable_rls("sheet_request"),
        *enable_rls("sheet_reading"),
        *enable_rls("association_rule"),
    )

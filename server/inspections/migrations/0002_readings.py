"""The five tables of the agent that reads the photographs
(docs/specs/m4-7-2-photograph-reading.md): what the agent made of a
photograph, the rule lines a reading was held against, the findings a
reading led to, the closings the runner proposed, and a person's word that
they looked. All five are fenced and never changed or deleted, as the ten
tables of the first migration are.

The models are as Django 6.1.3 generates them, written with their
constraints in their own options. What follows them is written by hand:
the references to rows of the same company, the checks Django's constraint
classes do not express plainly, the triggers, the grants and the fence.
The triggers call the function the first migration made.

Taking this migration back drops the five tables with every row they
hold. It is never done on a hosted copy (inbox rule 10).
"""

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

READING_TABLES = (
    "photograph_reading",
    "photograph_reading_rule",
    "photograph_reading_proposal",
    "violation_closing_proposal",
    "photograph_look",
)

# Every reference, each to a row of the same company. The six tables they
# reach are `inspection_photograph`, `inspection_rule`, `violation`,
# `agent`, `proposal` and `staff_user`.
SAME_COMPANY = (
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

# Checks Django's constraint classes do not express plainly. A reading's
# outcome is `nothing_found` exactly for `read_nothing` and `proposed`
# exactly for `read_findings`. The digits read are 1 to 20 of 0 to 9, or
# none; a reason is 1 to 500 characters and is set exactly when a person
# must look; a model's id and a fixed text's name are 1 to 200 characters.
# A digest of a rule's words is 64 hexadecimal characters in lower case;
# the "C" collation keeps the ranges to ASCII whatever the database's own
# collation is. A look's note is at most 300 characters.
CHECKS = (
    (
        "photograph_reading",
        "outcome_nothing_found",
        "(outcome = 'nothing_found') = (disposition = 'read_nothing')",
    ),
    (
        "photograph_reading",
        "outcome_proposed",
        "(outcome = 'proposed') = (disposition = 'read_findings')",
    ),
    (
        "photograph_reading",
        "number_seen",
        "number_seen IS NULL OR number_seen COLLATE \"C\" ~ '^[0-9]{1,20}$'",
    ),
    (
        "photograph_reading",
        "reason",
        "(outcome = 'needs_person') = (reason IS NOT NULL)",
    ),
    (
        "photograph_reading",
        "reason_length",
        "reason IS NULL OR char_length(reason) BETWEEN 1 AND 500",
    ),
    ("photograph_reading", "model", "char_length(model) BETWEEN 1 AND 200"),
    (
        "photograph_reading",
        "prompt_version",
        "char_length(prompt_version) BETWEEN 1 AND 200",
    ),
    (
        "photograph_reading_rule",
        "text_sha256",
        "text_sha256 COLLATE \"C\" ~ '^[0-9a-f]{64}$'",
    ),
    ("photograph_look", "note", "char_length(note) <= 300"),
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

# All five tables are append-only, for every role, the owner role included,
# by the function the first migration made.
APPEND_ONLY_SQL = "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION inspections_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION inspections_append_only();
"""
    for table in READING_TABLES
)
APPEND_ONLY_REVERSE_SQL = "".join(
    f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
    for table in reversed(READING_TABLES)
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on all five.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(READING_TABLES)} FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(READING_TABLES)} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT
RULE_KINDS = ["lawn", "trash_containers", "vehicles"]


def _id() -> tuple[str, Any]:
    return (
        "id",
        models.UUIDField(
            db_default=django.db.models.functions.uuid.UUID7(),
            primary_key=True,
            serialize=False,
        ),
    )


def _created_at() -> tuple[str, Any]:
    return (
        "created_at",
        models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
    )


def _to(name: str, model: str) -> tuple[str, Any]:
    return (name, models.ForeignKey(on_delete=PROTECT, to=model))


def _kind_check(table: str) -> models.CheckConstraint:
    return models.CheckConstraint(
        condition=models.Q(("kind__in", RULE_KINDS)), name=f"{table}_kind_check"
    )


class Migration(migrations.Migration):
    dependencies = (
        ("accounts", "0003_staff_name"),
        ("actions", "0002_proposal_company_key"),
        ("inspections", "0001_initial"),
    )

    operations = (
        migrations.CreateModel(
            name="PhotographReading",
            fields=[
                _id(),
                _created_at(),
                ("outcome", models.TextField()),
                ("disposition", models.TextField()),
                ("rules_sent", models.SmallIntegerField()),
                ("number_seen", models.TextField(null=True)),
                ("reason", models.TextField(null=True)),
                ("model", models.TextField()),
                ("prompt_version", models.TextField()),
                ("input_tokens", models.BigIntegerField()),
                ("output_tokens", models.BigIntegerField()),
                ("cache_read_tokens", models.BigIntegerField()),
                ("cache_write_tokens", models.BigIntegerField()),
                _to("agent", "actions.agent"),
                _to("company", "accounts.company"),
                _to("photograph", "inspections.inspectionphotograph"),
            ],
            options={
                "db_table": "photograph_reading",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "photograph"),
                        name="photograph_reading_photograph_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "outcome__in",
                                ["nothing_found", "proposed", "needs_person"],
                            )
                        ),
                        name="photograph_reading_outcome_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "disposition__in",
                                [
                                    "read_nothing",
                                    "read_findings",
                                    "declined",
                                    "no_number",
                                    "wrong_number",
                                    "invalid_answer",
                                    "refused",
                                    "truncated",
                                    "unparsed",
                                    "too_large",
                                    "rejected_picture",
                                    "blocked",
                                ],
                            )
                        ),
                        name="photograph_reading_disposition_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("rules_sent__gte", 0), ("rules_sent__lte", 3)
                        ),
                        name="photograph_reading_rules_sent_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("input_tokens__gte", 0),
                            ("output_tokens__gte", 0),
                            ("cache_read_tokens__gte", 0),
                            ("cache_write_tokens__gte", 0),
                        ),
                        name="photograph_reading_tokens_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PhotographReadingRule",
            fields=[
                _id(),
                _created_at(),
                ("kind", models.TextField()),
                ("text_sha256", models.TextField()),
                _to("company", "accounts.company"),
                _to("reading", "inspections.photographreading"),
                _to("rule", "inspections.inspectionrule"),
            ],
            options={
                "db_table": "photograph_reading_rule",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "reading", "kind"),
                        name="photograph_reading_rule_reading_kind_uniq",
                    ),
                    _kind_check("photograph_reading_rule"),
                ],
            },
        ),
        migrations.CreateModel(
            name="PhotographReadingProposal",
            fields=[
                _id(),
                _created_at(),
                ("kind", models.TextField()),
                _to("company", "accounts.company"),
                _to("proposal", "actions.proposal"),
                _to("reading", "inspections.photographreading"),
            ],
            options={
                "db_table": "photograph_reading_proposal",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "reading", "kind"),
                        name="photograph_reading_proposal_reading_kind_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("company", "proposal"),
                        name="photograph_reading_proposal_proposal_uniq",
                    ),
                    _kind_check("photograph_reading_proposal"),
                ],
            },
        ),
        migrations.CreateModel(
            name="ViolationClosingProposal",
            fields=[
                _id(),
                _created_at(),
                _to("agent", "actions.agent"),
                _to("company", "accounts.company"),
                _to("photograph", "inspections.inspectionphotograph"),
                _to("proposal", "actions.proposal"),
                _to("violation", "inspections.violation"),
            ],
            options={
                "db_table": "violation_closing_proposal",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "violation", "photograph"),
                        name="violation_closing_proposal_violation_photograph_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("company", "proposal"),
                        name="violation_closing_proposal_proposal_uniq",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PhotographLook",
            fields=[
                _id(),
                _created_at(),
                ("note", models.TextField()),
                _to("company", "accounts.company"),
                _to("photograph", "inspections.inspectionphotograph"),
                _to("staff_user", "accounts.staffuser"),
            ],
            options={
                "db_table": "photograph_look",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "photograph"),
                        name="photograph_look_photograph_uniq",
                    ),
                ],
            },
        ),
        *(op for table in READING_TABLES for op in company_unique(table)),
        *(
            op
            for child, column, parent in SAME_COMPANY
            for op in same_company_fk(child, column, parent)
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in READING_TABLES for op in enable_rls(table)),
    )

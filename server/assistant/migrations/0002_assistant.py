"""What the homeowner assistant makes of a question
(docs/specs/m4-3-homeowner-assistant.md, "The tables"). Written by hand.

It creates three tables and touches no other table, the app's first two
among them."""

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

TABLES = ("assistant_answer", "assistant_reading", "person_asked")

# Checks Django's constraint classes do not express plainly. Each side that
# could be null says so in so many words: a check that comes out null
# passes.
CHECKS = (
    (
        "assistant_answer",
        "parts",
        "jsonb_typeof(parts) = 'array' AND jsonb_array_length(parts) BETWEEN 1 AND 6",
    ),
    (
        "assistant_reading",
        "usable",
        "(outcome = 'needs_person') = (disposition <> 'usable')",
    ),
    (
        "assistant_reading",
        "proposal",
        "(outcome = 'proposed') = (proposal_id IS NOT NULL)",
    ),
    (
        "assistant_reading",
        "answer",
        "(outcome = 'answered') = (answer_id IS NOT NULL)",
    ),
    (
        "assistant_reading",
        "lists",
        (
            "jsonb_typeof(codes) = 'array' AND jsonb_array_length(codes) <= 5"
            " AND jsonb_typeof(left_out) = 'array'"
            " AND jsonb_array_length(left_out) <= 6"
        ),
    ),
    (
        "assistant_reading",
        "names",
        (
            "char_length(model) BETWEEN 1 AND 200"
            " AND char_length(prompt_version) BETWEEN 1 AND 200"
        ),
    ),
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

# Append-only for every role, by the function of the app's first migration.
APPEND_ONLY_SQL = "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION assistant_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION assistant_append_only();
"""
    for table in TABLES
)
APPEND_ONLY_REVERSE_SQL = "".join(
    f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
    for table in reversed(TABLES)
)

GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(TABLES)}
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(TABLES)} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT


def _base() -> list[tuple[str, Any]]:
    """The four columns every table has. Each call makes fields of its
    own."""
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
        ("company", models.ForeignKey(on_delete=PROTECT, to="accounts.company")),
        (
            "question",
            models.ForeignKey(on_delete=PROTECT, to="assistant.ownerquestion"),
        ),
    ]


class Migration(migrations.Migration):
    dependencies = (
        ("actions", "0002_proposal_company_key"),
        ("assistant", "0001_initial"),
    )

    operations = (
        migrations.CreateModel(
            name="AssistantAnswer",
            fields=[
                *_base(),
                ("parts", models.JSONField()),
                ("as_of", models.DateField()),
                (
                    "agent",
                    models.ForeignKey(null=True, on_delete=PROTECT, to="actions.agent"),
                ),
                (
                    "staff_user",
                    models.ForeignKey(
                        null=True, on_delete=PROTECT, to="accounts.staffuser"
                    ),
                ),
            ],
            options={
                "db_table": "assistant_answer",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "question"),
                        name="assistant_answer_question_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            models.Q(agent__isnull=True, staff_user__isnull=False),
                            models.Q(agent__isnull=False, staff_user__isnull=True),
                            _connector="OR",
                        ),
                        name="assistant_answer_poster_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="AssistantReading",
            fields=[
                *_base(),
                ("outcome", models.TextField()),
                ("disposition", models.TextField()),
                ("codes", models.JSONField()),
                ("left_out", models.JSONField()),
                ("sections_sent", models.SmallIntegerField()),
                ("model", models.TextField()),
                ("prompt_version", models.TextField()),
                ("input_tokens", models.BigIntegerField()),
                ("output_tokens", models.BigIntegerField()),
                ("cache_read_tokens", models.BigIntegerField()),
                ("cache_write_tokens", models.BigIntegerField()),
                ("agent", models.ForeignKey(on_delete=PROTECT, to="actions.agent")),
                (
                    "answer",
                    models.ForeignKey(
                        null=True, on_delete=PROTECT, to="assistant.assistantanswer"
                    ),
                ),
                (
                    "proposal",
                    models.ForeignKey(
                        null=True, on_delete=PROTECT, to="actions.proposal"
                    ),
                ),
            ],
            options={
                "db_table": "assistant_reading",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "question"),
                        name="assistant_reading_question_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("company", "proposal"),
                        name="assistant_reading_proposal_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            outcome__in=["answered", "proposed", "needs_person"]
                        ),
                        name="assistant_reading_outcome_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            disposition__in=[
                                "usable",
                                "level_off",
                                "nothing_to_send",
                                "tag_in_text",
                                "too_large",
                                "not_the_askers_home",
                                "not_cleared",
                                "call_failed",
                                "refused",
                                "truncated",
                                "unparsed",
                                "invalid_answer",
                                "nothing_usable",
                                "nothing_picked",
                                "blocked",
                            ]
                        ),
                        name="assistant_reading_disposition_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(sections_sent__gte=0)
                        & models.Q(input_tokens__gte=0)
                        & models.Q(output_tokens__gte=0)
                        & models.Q(cache_read_tokens__gte=0)
                        & models.Q(cache_write_tokens__gte=0),
                        name="assistant_reading_counts_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PersonAsked",
            fields=_base(),
            options={
                "db_table": "person_asked",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "question"),
                        name="person_asked_question_uniq",
                    ),
                ],
            },
        ),
        *(op for table in TABLES for op in company_unique(table)),
        *(
            op
            for table in TABLES
            for op in same_company_fk(table, "question_id", "owner_question")
        ),
        *same_company_fk("assistant_answer", "staff_user_id", "staff_user"),
        *same_company_fk("assistant_answer", "agent_id", "agent"),
        *same_company_fk("assistant_reading", "agent_id", "agent"),
        *same_company_fk("assistant_reading", "proposal_id", "proposal"),
        *same_company_fk("assistant_reading", "answer_id", "assistant_answer"),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in TABLES for op in enable_rls(table)),
    )

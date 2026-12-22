"""What the agent found for an architectural request in its association's
documents (docs/specs/m4-8-architectural-request-agent.md, "The table, the
command and the readings"). Written by hand.

It creates one table and touches no other."""

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

TABLE = "architectural_reading"


def _source(column: str) -> str:
    """Whether a column holds a source: the three fields and no other, and a
    quotation of 1 to 2,000 characters."""
    return (
        f"jsonb_typeof({column}) = 'object'"
        f" AND {column} - 'document_id'::text - 'section_number'::text"
        f" - 'quotation'::text = '{{}}'::jsonb"
        f" AND {column} ->> 'document_id' IS NOT NULL"
        f" AND {column} ->> 'section_number' IS NOT NULL"
        f" AND coalesce(char_length({column} ->> 'quotation'), 0)"
        " BETWEEN 1 AND 2000"
    )


# Checks Django's constraint classes do not express plainly. The side that
# could be null says so in so many words: a check that comes out null
# passes.
CHECKS = (
    ("usable", "(outcome = 'read') = (disposition = 'usable')"),
    # A request nobody's documents were read for holds nothing found.
    (
        "nothing_read",
        (
            "outcome = 'read' OR ("
            "limit_source IS NULL AND silence_source IS NULL"
            " AND upkeep_source IS NULL AND NOT given_read"
            " AND asked = '[]'::jsonb AND missing = '[]'::jsonb"
            " AND dropped = '[]'::jsonb"
            " AND day IS NULL AND no_day IS NULL AND proposal_id IS NULL)"
        ),
    ),
    # One that was read has a day, or says why it has none; and the day
    # comes of a number of days, which comes of a sentence.
    (
        "day",
        (
            "outcome <> 'read' OR ("
            "(day IS NULL) = (no_day IS NOT NULL)"
            " AND (day IS NULL) = (limit_days IS NULL)"
            " AND (limit_source IS NULL) = (no_day IS NOT DISTINCT FROM 'no_limit'))"
        ),
    ),
    (
        "limit",
        (
            f"(limit_source IS NULL OR ({_source('limit_source')}))"
            " AND (limit_days IS NULL OR"
            " (limit_source IS NOT NULL AND limit_days BETWEEN 1 AND 365))"
        ),
    ),
    (
        "silence",
        (
            "(silence_source IS NULL) = (silence_means IS NULL)"
            f" AND (silence_source IS NULL OR ({_source('silence_source')}))"
        ),
    ),
    (
        "upkeep",
        (
            "(upkeep_source IS NULL) = (upkeep_who IS NULL)"
            f" AND (upkeep_source IS NULL OR ({_source('upkeep_source')}))"
        ),
    ),
    (
        "lists",
        (
            "jsonb_typeof(asked) = 'array' AND jsonb_array_length(asked) <= 3"
            " AND jsonb_typeof(missing) = 'array'"
            " AND jsonb_array_length(missing) <= 2"
            " AND jsonb_typeof(dropped) = 'array'"
            " AND jsonb_array_length(dropped) <= 12"
            " AND (given_read OR missing = '[]'::jsonb)"
        ),
    ),
    # Only a day is proposed.
    ("proposal", "proposal_id IS NULL OR day IS NOT NULL"),
    (
        "names",
        (
            "char_length(model) BETWEEN 1 AND 200"
            " AND char_length(prompt_version) BETWEEN 1 AND 200"
        ),
    ),
)
CHECKS_SQL = "".join(
    f"""
ALTER TABLE {TABLE} ADD CONSTRAINT {TABLE}_{name}_check
  CHECK ({condition});
"""
    for name, condition in CHECKS
)
CHECKS_REVERSE_SQL = "".join(
    f"""
ALTER TABLE {TABLE} DROP CONSTRAINT {TABLE}_{name}_check;
"""
    for name, _ in reversed(CHECKS)
)

# A reading carries its request's association: it names whole the key the
# first migration gave the requests.
SAME_PARENT_SQL = f"""
ALTER TABLE {TABLE}
  ADD CONSTRAINT {TABLE}_request_id_same_association
  FOREIGN KEY (company_id, association_id, request_id)
  REFERENCES architectural_request (company_id, association_id, id);
"""
SAME_PARENT_REVERSE_SQL = f"""
ALTER TABLE {TABLE}
  DROP CONSTRAINT {TABLE}_request_id_same_association;
"""

# Append-only for every role, by the function of the app's first migration.
APPEND_ONLY_SQL = f"""
CREATE TRIGGER {TABLE}_immutable BEFORE UPDATE OR DELETE ON {TABLE}
  FOR EACH ROW EXECUTE FUNCTION architectural_append_only();
CREATE TRIGGER {TABLE}_no_truncate BEFORE TRUNCATE ON {TABLE}
  FOR EACH STATEMENT EXECUTE FUNCTION architectural_append_only();
"""
APPEND_ONLY_REVERSE_SQL = f"""
DROP TRIGGER {TABLE}_no_truncate ON {TABLE};
DROP TRIGGER {TABLE}_immutable ON {TABLE};
"""

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {TABLE} FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {TABLE} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT


class Migration(migrations.Migration):
    dependencies = (
        ("actions", "0002_proposal_company_key"),
        ("architectural", "0001_initial"),
    )

    operations = (
        migrations.CreateModel(
            name="ArchitecturalReading",
            fields=[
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
                    models.DateTimeField(
                        db_default=django.db.models.functions.datetime.Now()
                    ),
                ),
                ("outcome", models.TextField()),
                ("disposition", models.TextField()),
                ("limit_source", models.JSONField(null=True)),
                ("limit_days", models.SmallIntegerField(null=True)),
                ("day", models.DateField(null=True)),
                ("no_day", models.TextField(null=True)),
                ("silence_source", models.JSONField(null=True)),
                ("silence_means", models.TextField(null=True)),
                ("asked", models.JSONField()),
                ("given_read", models.BooleanField()),
                ("missing", models.JSONField()),
                ("upkeep_source", models.JSONField(null=True)),
                ("upkeep_who", models.TextField(null=True)),
                ("dropped", models.JSONField()),
                ("sections_sent", models.SmallIntegerField()),
                ("model", models.TextField()),
                ("prompt_version", models.TextField()),
                ("input_tokens", models.BigIntegerField()),
                ("output_tokens", models.BigIntegerField()),
                ("cache_read_tokens", models.BigIntegerField()),
                ("cache_write_tokens", models.BigIntegerField()),
                ("agent", models.ForeignKey(on_delete=PROTECT, to="actions.agent")),
                (
                    "association",
                    models.ForeignKey(on_delete=PROTECT, to="tenancy.association"),
                ),
                (
                    "company",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.company"),
                ),
                (
                    "proposal",
                    models.ForeignKey(
                        null=True, on_delete=PROTECT, to="actions.proposal"
                    ),
                ),
                (
                    "request",
                    models.ForeignKey(
                        on_delete=PROTECT, to="architectural.architecturalrequest"
                    ),
                ),
            ],
            options={
                "db_table": "architectural_reading",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "request"),
                        name="architectural_reading_request_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("company", "proposal"),
                        name="architectural_reading_proposal_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(outcome__in=["read", "needs_person"]),
                        name="architectural_reading_outcome_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            disposition__in=[
                                "usable",
                                "level_off",
                                "nothing_to_send",
                                "tag_in_text",
                                "too_large",
                                "call_failed",
                                "refused",
                                "truncated",
                                "unparsed",
                                "invalid_answer",
                            ]
                        ),
                        name="architectural_reading_disposition_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(no_day__isnull=True)
                        | models.Q(
                            no_day__in=[
                                "no_limit",
                                "no_plain_days",
                                "number_not_quoted",
                                "other_number",
                                "out_of_range",
                            ]
                        ),
                        name="architectural_reading_no_day_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(silence_means__isnull=True)
                        | models.Q(silence_means__in=["approved", "denied", "other"]),
                        name="architectural_reading_silence_means_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(upkeep_who__isnull=True)
                        | models.Q(upkeep_who__in=["association", "owner", "shared"]),
                        name="architectural_reading_upkeep_who_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(sections_sent__gte=0)
                        & models.Q(input_tokens__gte=0)
                        & models.Q(output_tokens__gte=0)
                        & models.Q(cache_read_tokens__gte=0)
                        & models.Q(cache_write_tokens__gte=0),
                        name="architectural_reading_counts_check",
                    ),
                ],
            },
        ),
        *company_unique(TABLE),
        *same_company_fk(TABLE, "request_id", "architectural_request"),
        *same_company_fk(TABLE, "association_id", "association"),
        *same_company_fk(TABLE, "agent_id", "agent"),
        *same_company_fk(TABLE, "proposal_id", "proposal"),
        migrations.RunSQL(sql=SAME_PARENT_SQL, reverse_sql=SAME_PARENT_REVERSE_SQL),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *enable_rls(TABLE),
    )

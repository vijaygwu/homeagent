"""What the Owner reply agent made of one email
(docs/specs/m4-2-2-owner-reply-agent.md, "The table and its command").
Written by hand.

One table, `owner_reply_draft`: the company's, fenced with FORCE,
append-only for every role by the function the app's first migration made,
with the grants that migration revoked for its three tables, and a
composite key to each row it names."""

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

TABLE = "owner_reply_draft"

# Checks Django's constraint classes do not express plainly. A draft names
# a proposal exactly when its outcome is `proposed`, carries a reason of 1
# to 500 characters exactly when it is `needs_person`, and is `proposed`
# exactly when its disposition is `drafted`. The parts that were left out
# and the points left open are arrays: a JSON null is not one. The model
# and the name of the fixed text are 1 to 200 characters each. Each side
# that could be null says so in so many words: a comparison with a null is
# null, and a check that comes out null passes.
CHECKS = (
    ("proposal", "(outcome = 'proposed') = (proposal_id IS NOT NULL)"),
    (
        "reason",
        (
            "(outcome = 'needs_person') = (reason IS NOT NULL)"
            " AND (reason IS NULL OR char_length(reason) BETWEEN 1 AND 500)"
        ),
    ),
    ("drafted", "(outcome = 'proposed') = (disposition = 'drafted')"),
    ("unusable", "jsonb_typeof(unusable) = 'array'"),
    ("left_open", "jsonb_typeof(left_open) = 'array'"),
    (
        "model",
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

# A draft's home is a home of its association, by the key `unit` has of
# the company, the association and the id (tenancy's second migration), as
# a reply's home is held by the first migration. A draft with no home
# names no unit: a key with a null in it is not checked.
SAME_ASSOCIATION_SQL = f"""
ALTER TABLE {TABLE} ADD CONSTRAINT {TABLE}_unit_id_same_association
  FOREIGN KEY (company_id, association_id, unit_id)
  REFERENCES unit (company_id, association_id, id);
"""
SAME_ASSOCIATION_REVERSE_SQL = f"""
ALTER TABLE {TABLE} DROP CONSTRAINT {TABLE}_unit_id_same_association;
"""

# Append-only, for every role, the owner role included, by the function
# the first migration made for its three tables.
APPEND_ONLY_SQL = f"""
CREATE TRIGGER {TABLE}_immutable BEFORE UPDATE OR DELETE ON {TABLE}
  FOR EACH ROW EXECUTE FUNCTION correspondence_append_only();
CREATE TRIGGER {TABLE}_no_truncate BEFORE TRUNCATE ON {TABLE}
  FOR EACH STATEMENT EXECUTE FUNCTION correspondence_append_only();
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
        ("correspondence", "0001_initial"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="OwnerReplyDraft",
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
                (
                    "company",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.company"),
                ),
                ("sections_sent", models.SmallIntegerField()),
                ("outcome", models.TextField()),
                ("disposition", models.TextField()),
                ("reason", models.TextField(null=True)),
                ("unusable", models.JSONField()),
                ("left_open", models.JSONField()),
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
                    "email",
                    models.ForeignKey(
                        on_delete=PROTECT, to="correspondence.owneremail"
                    ),
                ),
                (
                    "proposal",
                    models.ForeignKey(
                        null=True, on_delete=PROTECT, to="actions.proposal"
                    ),
                ),
                (
                    "unit",
                    models.ForeignKey(null=True, on_delete=PROTECT, to="tenancy.unit"),
                ),
            ],
            options={
                "db_table": "owner_reply_draft",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "email"),
                        name="owner_reply_draft_email_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("company", "proposal"),
                        name="owner_reply_draft_proposal_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("outcome__in", ["proposed", "needs_person"])
                        ),
                        name="owner_reply_draft_outcome_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "disposition__in",
                                [
                                    "drafted",
                                    "nothing_to_cite",
                                    "nothing_usable",
                                    "invalid_answer",
                                    "refused",
                                    "truncated",
                                    "unparsed",
                                    "too_large",
                                    "tag_in_text",
                                    "blocked",
                                ],
                            )
                        ),
                        name="owner_reply_draft_disposition_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("sections_sent__gte", 0)),
                        name="owner_reply_draft_sections_sent_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("input_tokens__gte", 0),
                            ("output_tokens__gte", 0),
                            ("cache_read_tokens__gte", 0),
                            ("cache_write_tokens__gte", 0),
                        ),
                        name="owner_reply_draft_tokens_check",
                    ),
                ],
            },
        ),
        *company_unique(TABLE),
        *same_company_fk(TABLE, "email_id", "owner_email"),
        *same_company_fk(TABLE, "agent_id", "agent"),
        *same_company_fk(TABLE, "association_id", "association"),
        *same_company_fk(TABLE, "unit_id", "unit"),
        *same_company_fk(TABLE, "proposal_id", "proposal"),
        migrations.RunSQL(
            sql=SAME_ASSOCIATION_SQL, reverse_sql=SAME_ASSOCIATION_REVERSE_SQL
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *enable_rls(TABLE),
    )

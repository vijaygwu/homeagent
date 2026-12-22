"""An owner's question and what a person did with it
(docs/specs/m4-3-homeowner-assistant.md, "The tables"). Written by hand.

It creates two tables and touches no other app's."""

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

ASSISTANT_TABLES = ("owner_question", "owner_question_handling")

# Checks Django's constraint classes do not express plainly. A handling
# holds a reply exactly when the question was replied to. The side that
# could be null says so in so many words: a check that comes out null
# passes.
CHECKS = (
    ("owner_question", "text", "char_length(text) BETWEEN 1 AND 1000"),
    (
        "owner_question_handling",
        "reply",
        (
            "(kind = 'replied') = (reply IS NOT NULL)"
            " AND (reply IS NULL OR char_length(reply) BETWEEN 1 AND 4000)"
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

# A question's home is a home of its association: it names whole the key
# `unit` has of the company, the association and the id (tenancy's second
# migration), on top of the two-column same-company constraint.
SAME_ASSOCIATION_SQL = """
ALTER TABLE owner_question ADD CONSTRAINT owner_question_unit_id_same_association
  FOREIGN KEY (company_id, association_id, unit_id)
  REFERENCES unit (company_id, association_id, id);
"""
SAME_ASSOCIATION_REVERSE_SQL = """
ALTER TABLE owner_question DROP CONSTRAINT owner_question_unit_id_same_association;
"""

# Both tables are append-only, for every role, the owner role included, by
# a function of this migration's own.
APPEND_ONLY_SQL = """
CREATE FUNCTION assistant_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION assistant_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION assistant_append_only();
"""
    for table in ASSISTANT_TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(ASSISTANT_TABLES)
    )
    + """
DROP FUNCTION assistant_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on both.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(ASSISTANT_TABLES)}
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(ASSISTANT_TABLES)} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT


def _base() -> list[tuple[str, Any]]:
    """The three columns every table has. Each call makes fields of its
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
    ]


class Migration(migrations.Migration):
    initial = True

    dependencies = (
        ("accounts", "0005_owner_reply_agent_name"),
        ("portal", "0001_initial"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="OwnerQuestion",
            fields=[
                *_base(),
                ("asked_on", models.DateField()),
                ("text", models.TextField()),
                (
                    "association",
                    models.ForeignKey(on_delete=PROTECT, to="tenancy.association"),
                ),
                (
                    "portal_user",
                    models.ForeignKey(on_delete=PROTECT, to="portal.portaluser"),
                ),
                ("unit", models.ForeignKey(on_delete=PROTECT, to="tenancy.unit")),
            ],
            options={"db_table": "owner_question"},
        ),
        migrations.CreateModel(
            name="OwnerQuestionHandling",
            fields=[
                *_base(),
                ("kind", models.TextField()),
                ("reply", models.TextField(null=True)),
                (
                    "question",
                    models.ForeignKey(on_delete=PROTECT, to="assistant.ownerquestion"),
                ),
                (
                    "staff_user",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={
                "db_table": "owner_question_handling",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "question"),
                        name="owner_question_handling_question_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("kind__in", ["replied", "closed"])),
                        name="owner_question_handling_kind_check",
                    ),
                ],
            },
        ),
        *(op for table in ASSISTANT_TABLES for op in company_unique(table)),
        *same_company_fk("owner_question", "portal_user_id", "portal_user"),
        *same_company_fk("owner_question", "association_id", "association"),
        *same_company_fk("owner_question", "unit_id", "unit"),
        *same_company_fk("owner_question_handling", "question_id", "owner_question"),
        *same_company_fk("owner_question_handling", "staff_user_id", "staff_user"),
        migrations.RunSQL(
            sql=SAME_ASSOCIATION_SQL, reverse_sql=SAME_ASSOCIATION_REVERSE_SQL
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in ASSISTANT_TABLES for op in enable_rls(table)),
    )

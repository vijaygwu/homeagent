"""An owner's email, the reply a person finalized for it, and what finished
it (docs/specs/m4-2-1-owner-emails.md, "Tables"). Written by hand."""

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

CORRESPONDENCE_TABLES = ("owner_email", "owner_reply", "owner_email_handling")

# Checks Django's constraint classes do not express plainly. An email's
# texts have the lengths of an invoice email's, and the actor that took it
# in has an id exactly when it is not the system. A reply's letter is 1 to
# 60,000 characters and its digest is the SHA-256 of the letter as UTF-8,
# in lowercase hexadecimal, which `encode` writes. A handling names a reply
# exactly when the email was replied to, carries a reason exactly when it
# was set aside, and a note exactly when that reason is `other`. Each side
# that could be null says so in so many words: a comparison with a null is
# null, and a check that comes out null passes.
CHECKS = (
    ("owner_email", "source_key", "char_length(source_key) BETWEEN 1 AND 200"),
    ("owner_email", "from_address", "char_length(from_address) BETWEEN 1 AND 320"),
    ("owner_email", "subject", "char_length(subject) <= 500"),
    ("owner_email", "body", "char_length(body) BETWEEN 1 AND 20000"),
    (
        "owner_email",
        "received_by_id",
        "(received_by_type = 'system') = (received_by_id IS NULL)",
    ),
    ("owner_reply", "letter", "char_length(letter) BETWEEN 1 AND 60000"),
    (
        "owner_reply",
        "letter_sha256",
        "letter_sha256 = encode(sha256(convert_to(letter, 'UTF8')), 'hex')",
    ),
    (
        "owner_email_handling",
        "reply_of_kind",
        "(kind = 'replied') = (reply_id IS NOT NULL)",
    ),
    (
        "owner_email_handling",
        "reason_of_kind",
        "(kind = 'set_aside') = (reason IS NOT NULL)",
    ),
    (
        "owner_email_handling",
        "note",
        (
            "(reason IS NOT NULL AND reason = 'other') = (note IS NOT NULL)"
            " AND (note IS NULL OR char_length(note) BETWEEN 1 AND 200)"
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

# A reply's home is a home of its association. `unit` has a key of the
# company, the association and the id (tenancy's second migration), and a
# reply names it whole, as the ledger's documents name their unit, on top
# of the two-column same-company constraint. A reply with no home names no
# unit: a key with a null in it is not checked.
SAME_ASSOCIATION_SQL = """
ALTER TABLE owner_reply ADD CONSTRAINT owner_reply_unit_id_same_association
  FOREIGN KEY (company_id, association_id, unit_id)
  REFERENCES unit (company_id, association_id, id);
"""
SAME_ASSOCIATION_REVERSE_SQL = """
ALTER TABLE owner_reply DROP CONSTRAINT owner_reply_unit_id_same_association;
"""

# All three tables are append-only, for every role, the owner role
# included, by a function of this migration's own, as the inspections' is.
APPEND_ONLY_SQL = """
CREATE FUNCTION correspondence_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION correspondence_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION correspondence_append_only();
"""
    for table in CORRESPONDENCE_TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(CORRESPONDENCE_TABLES)
    )
    + """
DROP FUNCTION correspondence_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on all three.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(CORRESPONDENCE_TABLES)}
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(CORRESPONDENCE_TABLES)} TO homeagent_app;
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
        ("accounts", "0004_inspection_agent_name"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="OwnerEmail",
            fields=[
                *_base(),
                ("source_key", models.TextField()),
                ("received_date", models.DateField()),
                ("from_address", models.TextField()),
                ("subject", models.TextField()),
                ("body", models.TextField()),
                ("received_by_type", models.TextField()),
                ("received_by_id", models.UUIDField(null=True)),
            ],
            options={
                "db_table": "owner_email",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "source_key"),
                        name="owner_email_company_source_key_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("received_by_type__in", ["staff", "agent", "system"])
                        ),
                        name="owner_email_received_by_type_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="OwnerReply",
            fields=[
                *_base(),
                ("as_of", models.DateField()),
                ("parts", models.JSONField()),
                ("letter", models.TextField()),
                ("letter_sha256", models.TextField()),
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
                    "staff_user",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
                (
                    "unit",
                    models.ForeignKey(null=True, on_delete=PROTECT, to="tenancy.unit"),
                ),
            ],
            options={
                "db_table": "owner_reply",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "email"), name="owner_reply_email_uniq"
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="OwnerEmailHandling",
            fields=[
                *_base(),
                ("kind", models.TextField()),
                ("reason", models.TextField(null=True)),
                ("note", models.TextField(null=True)),
                (
                    "email",
                    models.ForeignKey(
                        on_delete=PROTECT, to="correspondence.owneremail"
                    ),
                ),
                (
                    "reply",
                    models.ForeignKey(
                        null=True, on_delete=PROTECT, to="correspondence.ownerreply"
                    ),
                ),
                (
                    "staff_user",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={
                "db_table": "owner_email_handling",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "email"),
                        name="owner_email_handling_email_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("company", "reply"),
                        name="owner_email_handling_reply_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("kind__in", ["replied", "set_aside"])),
                        name="owner_email_handling_kind_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("reason__isnull", True),
                            (
                                "reason__in",
                                [
                                    "no_reply_needed",
                                    "not_for_us",
                                    "answered_another_way",
                                    "duplicate",
                                    "other",
                                ],
                            ),
                            _connector="OR",
                        ),
                        name="owner_email_handling_reason_check",
                    ),
                ],
            },
        ),
        *(op for table in CORRESPONDENCE_TABLES for op in company_unique(table)),
        *same_company_fk("owner_reply", "email_id", "owner_email"),
        *same_company_fk("owner_reply", "association_id", "association"),
        *same_company_fk("owner_reply", "unit_id", "unit"),
        *same_company_fk("owner_reply", "staff_user_id", "staff_user"),
        *same_company_fk("owner_email_handling", "email_id", "owner_email"),
        *same_company_fk("owner_email_handling", "reply_id", "owner_reply"),
        *same_company_fk("owner_email_handling", "staff_user_id", "staff_user"),
        migrations.RunSQL(
            sql=SAME_ASSOCIATION_SQL, reverse_sql=SAME_ASSOCIATION_REVERSE_SQL
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in CORRESPONDENCE_TABLES for op in enable_rls(table)),
    )

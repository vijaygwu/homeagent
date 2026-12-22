"""An invoice a vendor sent from its portal, and that a person returned it
(docs/specs/m3-6-a-vendor-sends-an-invoice.md, "The tables"). Written by
hand.

It creates two tables and touches no other app's."""

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

SUBMISSION_TABLES = ("vendor_submission", "vendor_submission_return")

# The limits are the ledger's, so that what was sent can be recorded. The
# side that could be null says so in so many words: a check that comes out
# null passes.
CHECKS = (
    (
        "vendor_submission",
        "one_association",
        "(association_id IS NULL) <> (other_association IS NULL)",
    ),
    (
        "vendor_submission",
        "other_association",
        "other_association IS NULL OR char_length(other_association) BETWEEN 1 AND 200",
    ),
    (
        "vendor_submission",
        "invoice_number",
        "char_length(invoice_number) BETWEEN 1 AND 100",
    ),
    ("vendor_submission", "description", "char_length(description) BETWEEN 1 AND 200"),
    ("vendor_submission", "amount_cents", "amount_cents BETWEEN 1 AND 1000000000000"),
    ("vendor_submission_return", "reason", "char_length(reason) BETWEEN 1 AND 500"),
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

# Both tables are append-only, for every role, the owner role included, by
# a function of this migration's own. Its name holds no `portal`: a test of
# the owner's portal holds the database's functions of that name to its one.
APPEND_ONLY_SQL = """
CREATE FUNCTION vendor_submission_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION vendor_submission_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION vendor_submission_append_only();
"""
    for table in SUBMISSION_TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(SUBMISSION_TABLES)
    )
    + """
DROP FUNCTION vendor_submission_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on both.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(SUBMISSION_TABLES)}
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(SUBMISSION_TABLES)} TO homeagent_app;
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
    dependencies = (
        ("vendorportal", "0001_initial"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="VendorSubmission",
            fields=[
                *_base(),
                ("other_association", models.TextField(null=True)),
                ("invoice_number", models.TextField()),
                ("invoice_date", models.DateField()),
                ("amount_cents", models.BigIntegerField()),
                ("description", models.TextField()),
                ("sent_on", models.DateField()),
                (
                    "association",
                    models.ForeignKey(
                        null=True, on_delete=PROTECT, to="tenancy.association"
                    ),
                ),
                (
                    "login",
                    models.ForeignKey(
                        on_delete=PROTECT, to="vendorportal.vendorportaluser"
                    ),
                ),
                ("vendor", models.ForeignKey(on_delete=PROTECT, to="tenancy.vendor")),
            ],
            options={"db_table": "vendor_submission"},
        ),
        migrations.CreateModel(
            name="VendorSubmissionReturn",
            fields=[
                *_base(),
                ("reason", models.TextField()),
                (
                    "staff_user",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
                (
                    "submission",
                    models.ForeignKey(
                        on_delete=PROTECT, to="vendorportal.vendorsubmission"
                    ),
                ),
            ],
            options={
                "db_table": "vendor_submission_return",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "submission"),
                        name="vendor_submission_return_submission_uniq",
                    ),
                ],
            },
        ),
        *(op for table in SUBMISSION_TABLES for op in company_unique(table)),
        *same_company_fk("vendor_submission", "login_id", "vendor_portal_user"),
        *same_company_fk("vendor_submission", "vendor_id", "vendor"),
        *same_company_fk("vendor_submission", "association_id", "association"),
        *same_company_fk(
            "vendor_submission_return", "submission_id", "vendor_submission"
        ),
        *same_company_fk("vendor_submission_return", "staff_user_id", "staff_user"),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in SUBMISSION_TABLES for op in enable_rls(table)),
    )

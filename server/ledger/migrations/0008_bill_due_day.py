# Written by hand for docs/specs/w1-when-it-is-due.md.

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

# Rule 8: a due day stays inside one association. The bill belongs to the
# row's own association, on top of the two-column same-company constraints.
# The key it points at is the one 0004 gave vendor_bill.
SAME_ASSOCIATION_SQL = """
ALTER TABLE vendor_bill_due_day
  ADD CONSTRAINT vendor_bill_due_day_bill_id_same_association
  FOREIGN KEY (company_id, association_id, bill_id)
  REFERENCES vendor_bill (company_id, association_id, id);
"""
SAME_ASSOCIATION_REVERSE_SQL = """
ALTER TABLE vendor_bill_due_day
  DROP CONSTRAINT vendor_bill_due_day_bill_id_same_association;
"""

# The actor's id is null exactly when the actor is the system.
CHECKS_SQL = """
ALTER TABLE vendor_bill_due_day
  ADD CONSTRAINT vendor_bill_due_day_recorded_by_id_check
  CHECK ((recorded_by_type = 'system') = (recorded_by_id IS NULL));
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE vendor_bill_due_day
  DROP CONSTRAINT vendor_bill_due_day_recorded_by_id_check;
"""

# Append-only, like an approval and a payment: a due day that was recorded
# stays, and a newer one is a new row. The triggers reuse
# ledger_append_only() from 0001 and raise for every role, the owner role
# included.
APPEND_ONLY_SQL = """
CREATE TRIGGER vendor_bill_due_day_immutable
  BEFORE UPDATE OR DELETE ON vendor_bill_due_day
  FOR EACH ROW EXECUTE FUNCTION ledger_append_only();
CREATE TRIGGER vendor_bill_due_day_no_truncate
  BEFORE TRUNCATE ON vendor_bill_due_day
  FOR EACH STATEMENT EXECUTE FUNCTION ledger_append_only();
"""
APPEND_ONLY_REVERSE_SQL = """
DROP TRIGGER vendor_bill_due_day_no_truncate ON vendor_bill_due_day;
DROP TRIGGER vendor_bill_due_day_immutable ON vendor_bill_due_day;
"""

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT.
GRANTS_SQL = """
REVOKE UPDATE, DELETE, TRUNCATE ON vendor_bill_due_day FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = """
GRANT UPDATE, DELETE ON vendor_bill_due_day TO homeagent_app;
"""


class Migration(migrations.Migration):
    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("ledger", "0007_year_end"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="VendorBillDueDay",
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
                ("due_date", models.DateField()),
                ("recorded_by_type", models.TextField()),
                ("recorded_by_id", models.UUIDField(null=True)),
                (
                    "association",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="tenancy.association",
                    ),
                ),
                (
                    "bill",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        to="ledger.vendorbill",
                    ),
                ),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="accounts.company",
                    ),
                ),
            ],
            options={"db_table": "vendor_bill_due_day"},
        ),
        migrations.AddConstraint(
            model_name="vendorbilldueday",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("recorded_by_type__in", ["staff", "agent", "system"])
                ),
                name="vendor_bill_due_day_recorded_by_type_check",
            ),
        ),
        *company_unique("vendor_bill_due_day"),
        *same_company_fk("vendor_bill_due_day", "association_id", "association"),
        *same_company_fk("vendor_bill_due_day", "bill_id", "vendor_bill"),
        migrations.RunSQL(
            sql=SAME_ASSOCIATION_SQL, reverse_sql=SAME_ASSOCIATION_REVERSE_SQL
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *enable_rls("vendor_bill_due_day"),
    )

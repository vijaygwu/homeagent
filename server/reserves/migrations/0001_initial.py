"""The one table of the reserve fund planner
(docs/specs/f1-reserve-fund-planner.md, "What is stored"). Written by hand
after `packets/migrations/0001_initial.py`.

It creates one table and touches no other."""

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

# A plan stays inside one association: its month belongs to its own
# association, on top of the two-column same-company constraints.
SAME_ASSOCIATION_SQL = """
ALTER TABLE reserve_plan
  ADD CONSTRAINT reserve_plan_period_id_same_association
  FOREIGN KEY (company_id, association_id, period_id)
  REFERENCES ledger_period (company_id, association_id, id);
"""
SAME_ASSOCIATION_REVERSE_SQL = """
ALTER TABLE reserve_plan DROP CONSTRAINT reserve_plan_period_id_same_association;
"""

# Checks Django's constraint classes do not express plainly. A name is 1 to
# 100 characters. The maker's id is null exactly when the maker is the
# system. The content is a JSON object.
CHECKS_SQL = """
ALTER TABLE reserve_plan ADD CONSTRAINT reserve_plan_name_check
  CHECK (char_length(name) BETWEEN 1 AND 100);
ALTER TABLE reserve_plan ADD CONSTRAINT reserve_plan_made_by_id_check
  CHECK ((made_by_type = 'system') = (made_by_id IS NULL));
ALTER TABLE reserve_plan ADD CONSTRAINT reserve_plan_content_check
  CHECK (jsonb_typeof(content) = 'object');
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE reserve_plan DROP CONSTRAINT reserve_plan_content_check;
ALTER TABLE reserve_plan DROP CONSTRAINT reserve_plan_made_by_id_check;
ALTER TABLE reserve_plan DROP CONSTRAINT reserve_plan_name_check;
"""

# A plan starts from a closed month only: nothing posts into a closed month
# and a closed month never reopens, so the start can never move. The rule is
# the database's and not the command's alone. The month is read through the
# fence, so another company's is not visible and is refused as well. It is
# read with no lock: a month found closed stays closed.
PERIOD_CLOSED_SQL = """
CREATE FUNCTION reserve_plan_period_closed() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM ledger_period
    WHERE id = NEW.period_id AND status = 'closed'
  ) THEN
    RAISE EXCEPTION 'reserve_plan needs a closed period';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER reserve_plan_period_closed BEFORE INSERT ON reserve_plan
  FOR EACH ROW EXECUTE FUNCTION reserve_plan_period_closed();
"""
PERIOD_CLOSED_REVERSE_SQL = """
DROP TRIGGER reserve_plan_period_closed ON reserve_plan;
DROP FUNCTION reserve_plan_period_closed();
"""

# Append-only for every role, the owner role included, by the function of
# the ledger's first migration: "reserve_plan is append-only".
APPEND_ONLY_SQL = """
CREATE TRIGGER reserve_plan_immutable BEFORE UPDATE OR DELETE ON reserve_plan
  FOR EACH ROW EXECUTE FUNCTION ledger_append_only();
CREATE TRIGGER reserve_plan_no_truncate BEFORE TRUNCATE ON reserve_plan
  FOR EACH STATEMENT EXECUTE FUNCTION ledger_append_only();
"""
APPEND_ONLY_REVERSE_SQL = """
DROP TRIGGER reserve_plan_no_truncate ON reserve_plan;
DROP TRIGGER reserve_plan_immutable ON reserve_plan;
"""

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT.
GRANTS_SQL = """
REVOKE UPDATE, DELETE, TRUNCATE ON reserve_plan FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = """
GRANT UPDATE, DELETE ON reserve_plan TO homeagent_app;
"""


class Migration(migrations.Migration):
    initial = True

    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("ledger", "0006_budget"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="ReservePlan",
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
                ("version", models.IntegerField()),
                ("name", models.TextField()),
                ("content_version", models.IntegerField()),
                ("content", models.JSONField()),
                ("made_by_type", models.TextField()),
                ("made_by_id", models.UUIDField(null=True)),
                (
                    "association",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="tenancy.association",
                    ),
                ),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="accounts.company",
                    ),
                ),
                (
                    "period",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="ledger.period",
                    ),
                ),
            ],
            options={
                "db_table": "reserve_plan",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "association", "version"),
                        name="reserve_plan_association_version_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("version__gte", 1)),
                        name="reserve_plan_version_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("content_version", 1)),
                        name="reserve_plan_content_version_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("made_by_type__in", ["staff", "agent", "system"])
                        ),
                        name="reserve_plan_made_by_type_check",
                    ),
                ],
            },
        ),
        *company_unique("reserve_plan"),
        *same_company_fk("reserve_plan", "association_id", "association"),
        *same_company_fk("reserve_plan", "period_id", "ledger_period"),
        migrations.RunSQL(
            sql=SAME_ASSOCIATION_SQL, reverse_sql=SAME_ASSOCIATION_REVERSE_SQL
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=PERIOD_CLOSED_SQL, reverse_sql=PERIOD_CLOSED_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *enable_rls("reserve_plan"),
    )

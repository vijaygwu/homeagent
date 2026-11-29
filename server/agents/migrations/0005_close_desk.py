# Written from Django 6.1.3's own draft of it on 2026-11-28
# (docs/specs/m4-5-1-close-desk.md). It is numbered after the lender
# agent's second piece, whose migration is 0004, and depends on it: this
# piece was joined with `main` second, and whoever merges second makes its
# own migration depend on the other's.

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

TABLE = "close_preparation"

# A preparation stays inside one association: its month is a month of its
# own association, on top of the two-column same-company constraints, as a
# drafted board report's is.
SAME_ASSOCIATION_SQL = """
ALTER TABLE close_preparation
  ADD CONSTRAINT close_preparation_period_id_same_association
  FOREIGN KEY (company_id, association_id, period_id)
  REFERENCES ledger_period (company_id, association_id, id);
"""
SAME_ASSOCIATION_REVERSE_SQL = """
ALTER TABLE close_preparation
  DROP CONSTRAINT close_preparation_period_id_same_association;
"""

# Checks Django's constraint classes do not express plainly. Each outcome
# has the fields that go with it and no others: a prepared month has at
# least one step, a sheet and the sheet's hash, and no reason; a month that
# needs a person has a reason, and no step, no sheet and no hash. Each side
# that could be null says so in so many words: a comparison with a null is
# null, and a check that comes out null passes. The steps are an array of
# at most 1,005, which is what two statements of 500 lines can come to; a
# JSON null is not an array. The sheet is a JSON object. The hash is a
# SHA-256 written as 64 lowercase hexadecimal digits.
CHECKS_SQL = """
ALTER TABLE close_preparation
  ADD CONSTRAINT close_preparation_reason_of_outcome_check
  CHECK ((outcome = 'needs_person') = (reason IS NOT NULL));
ALTER TABLE close_preparation
  ADD CONSTRAINT close_preparation_steps_check
  CHECK (CASE WHEN jsonb_typeof(steps) = 'array'
    THEN jsonb_array_length(steps) <= 1005
      AND (outcome = 'prepared') = (jsonb_array_length(steps) > 0)
    ELSE false END);
ALTER TABLE close_preparation
  ADD CONSTRAINT close_preparation_sheet_check
  CHECK ((outcome = 'prepared') = (sheet IS NOT NULL)
    AND (sheet IS NULL OR jsonb_typeof(sheet) = 'object'));
ALTER TABLE close_preparation
  ADD CONSTRAINT close_preparation_figures_sha256_check
  CHECK ((outcome = 'prepared') = (figures_sha256 IS NOT NULL)
    AND (figures_sha256 IS NULL OR figures_sha256 ~ '^[0-9a-f]{64}$'));
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE close_preparation
  DROP CONSTRAINT close_preparation_figures_sha256_check;
ALTER TABLE close_preparation DROP CONSTRAINT close_preparation_sheet_check;
ALTER TABLE close_preparation DROP CONSTRAINT close_preparation_steps_check;
ALTER TABLE close_preparation
  DROP CONSTRAINT close_preparation_reason_of_outcome_check;
"""

# The table is append-only: what the agent made of a month stays as it was
# logged. The triggers call the function the app's first migration made,
# and raise for every role, the owner role included, with a text that
# holds "is append-only".
APPEND_ONLY_SQL = """
CREATE TRIGGER close_preparation_immutable
  BEFORE UPDATE OR DELETE ON close_preparation
  FOR EACH ROW EXECUTE FUNCTION agents_append_only();
CREATE TRIGGER close_preparation_no_truncate
  BEFORE TRUNCATE ON close_preparation
  FOR EACH STATEMENT EXECUTE FUNCTION agents_append_only();
"""
APPEND_ONLY_REVERSE_SQL = """
DROP TRIGGER close_preparation_no_truncate ON close_preparation;
DROP TRIGGER close_preparation_immutable ON close_preparation;
"""

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT.
GRANTS_SQL = """
REVOKE UPDATE, DELETE, TRUNCATE ON close_preparation FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = """
GRANT UPDATE, DELETE ON close_preparation TO homeagent_app;
"""


class Migration(migrations.Migration):
    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("agents", "0004_questionnaire_draft_calls"),
        ("ledger", "0007_year_end"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="ClosePreparation",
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
                ("number", models.IntegerField()),
                ("outcome", models.TextField()),
                ("reason", models.TextField(null=True)),
                ("steps", models.JSONField()),
                ("sheet", models.JSONField(null=True)),
                ("figures_sha256", models.TextField(null=True)),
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
                        on_delete=django.db.models.deletion.PROTECT, to="ledger.period"
                    ),
                ),
            ],
            options={
                "db_table": "close_preparation",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "association", "period", "number"),
                        name="close_preparation_association_period_number_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("outcome__in", ["prepared", "needs_person"])
                        ),
                        name="close_preparation_outcome_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("reason__isnull", True),
                            (
                                "reason__in",
                                [
                                    "prior_year_open",
                                    "not_tied",
                                    "unplaced_line",
                                    "out_of_balance",
                                ],
                            ),
                            _connector="OR",
                        ),
                        name="close_preparation_reason_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("number__gte", 1)),
                        name="close_preparation_number_check",
                    ),
                ],
            },
        ),
        *company_unique(TABLE),
        *same_company_fk(TABLE, "association_id", "association"),
        *same_company_fk(TABLE, "period_id", "ledger_period"),
        migrations.RunSQL(
            sql=SAME_ASSOCIATION_SQL, reverse_sql=SAME_ASSOCIATION_REVERSE_SQL
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *enable_rls(TABLE),
    )

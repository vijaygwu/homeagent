"""The four records of who checked and what was sent
(docs/specs/r1-who-checked-and-what-was-sent.md)."""

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

SIGNOFF_TABLES = (
    "reconciliation_review",
    "packet_delivery",
    "packet_ratification",
    "answer_sheet_delivery",
)

# Checks Django's constraint classes do not express plainly: the text that
# says whom something was given or sent to is 1 to 200 characters.
CHECKS_SQL = """
ALTER TABLE packet_delivery ADD CONSTRAINT packet_delivery_given_to_check
  CHECK (char_length(given_to) BETWEEN 1 AND 200);
ALTER TABLE answer_sheet_delivery
  ADD CONSTRAINT answer_sheet_delivery_sent_to_check
  CHECK (char_length(sent_to) BETWEEN 1 AND 200);
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE answer_sheet_delivery
  DROP CONSTRAINT answer_sheet_delivery_sent_to_check;
ALTER TABLE packet_delivery DROP CONSTRAINT packet_delivery_given_to_check;
"""

# The reviewer is not the person who reconciled. The rule is the
# database's as well as the command's. The reconciliation is read through
# the fence, and with no lock: a reconciliation is never changed.
NOT_THE_RECONCILER_SQL = """
CREATE FUNCTION reconciliation_review_not_the_reconciler() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM bank_reconciliation
    WHERE id = NEW.reconciliation_id
      AND reconciled_by_type = 'staff'
      AND reconciled_by_id = NEW.reviewed_by_id
  ) THEN
    RAISE EXCEPTION
      'reconciliation_review needs a reviewer who did not reconcile';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER reconciliation_review_not_the_reconciler
  BEFORE INSERT ON reconciliation_review
  FOR EACH ROW EXECUTE FUNCTION reconciliation_review_not_the_reconciler();
"""
NOT_THE_RECONCILER_REVERSE_SQL = """
DROP TRIGGER reconciliation_review_not_the_reconciler ON reconciliation_review;
DROP FUNCTION reconciliation_review_not_the_reconciler();
"""

# All four tables are append-only, for every role, the owner role included,
# by a function of this migration's own, as the vendors' records' is.
APPEND_ONLY_SQL = """
CREATE FUNCTION signoffs_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION signoffs_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION signoffs_append_only();
"""
    for table in SIGNOFF_TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(SIGNOFF_TABLES)
    )
    + """
DROP FUNCTION signoffs_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on all four.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(SIGNOFF_TABLES)} FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(SIGNOFF_TABLES)} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT


class Migration(migrations.Migration):
    initial = True

    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("agents", "0002_lender_questionnaire"),
        ("ledger", "0005_bank"),
        ("packets", "0001_initial"),
    )

    operations = (
        migrations.CreateModel(
            name="ReconciliationReview",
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
                (
                    "reconciliation",
                    models.ForeignKey(
                        on_delete=PROTECT, to="ledger.bankreconciliation"
                    ),
                ),
                (
                    "reviewed_by",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={
                "db_table": "reconciliation_review",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "reconciliation"),
                        name="reconciliation_review_reconciliation_uniq",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PacketDelivery",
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
                ("given_on", models.DateField()),
                ("method", models.TextField()),
                ("given_to", models.TextField()),
                (
                    "company",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.company"),
                ),
                (
                    "packet",
                    models.ForeignKey(on_delete=PROTECT, to="packets.boardpacket"),
                ),
                (
                    "recorded_by",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={
                "db_table": "packet_delivery",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("method__in", ["email", "meeting", "portal", "paper"])
                        ),
                        name="packet_delivery_method_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PacketRatification",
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
                ("ratified_on", models.DateField()),
                (
                    "company",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.company"),
                ),
                (
                    "packet",
                    models.ForeignKey(on_delete=PROTECT, to="packets.boardpacket"),
                ),
                (
                    "recorded_by",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={"db_table": "packet_ratification"},
        ),
        migrations.CreateModel(
            name="AnswerSheetDelivery",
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
                ("sent_on", models.DateField()),
                ("method", models.TextField()),
                ("sent_to", models.TextField()),
                (
                    "answer_sheet",
                    models.ForeignKey(
                        on_delete=PROTECT, to="agents.questionnaireanswersheet"
                    ),
                ),
                (
                    "company",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.company"),
                ),
                (
                    "recorded_by",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={
                "db_table": "answer_sheet_delivery",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("method__in", ["email", "lender_portal", "fax", "mail"])
                        ),
                        name="answer_sheet_delivery_method_check",
                    ),
                ],
            },
        ),
        *(op for table in SIGNOFF_TABLES for op in company_unique(table)),
        *same_company_fk(
            "reconciliation_review", "reconciliation_id", "bank_reconciliation"
        ),
        *same_company_fk("reconciliation_review", "reviewed_by_id", "staff_user"),
        *same_company_fk("packet_delivery", "packet_id", "board_packet"),
        *same_company_fk("packet_delivery", "recorded_by_id", "staff_user"),
        *same_company_fk("packet_ratification", "packet_id", "board_packet"),
        *same_company_fk("packet_ratification", "recorded_by_id", "staff_user"),
        *same_company_fk(
            "answer_sheet_delivery", "answer_sheet_id", "questionnaire_answer_sheet"
        ),
        *same_company_fk("answer_sheet_delivery", "recorded_by_id", "staff_user"),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(
            sql=NOT_THE_RECONCILER_SQL, reverse_sql=NOT_THE_RECONCILER_REVERSE_SQL
        ),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in SIGNOFF_TABLES for op in enable_rls(table)),
    )

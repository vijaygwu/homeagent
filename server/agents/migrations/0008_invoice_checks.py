# Written by hand for docs/specs/a1-agent-track-record.md. It is numbered
# after the questionnaires' return-by day, 0007, and depends on it.

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

import agents.models
from tenancy.rls import company_unique, enable_rls, same_company_fk

CHECK_TABLES = ("invoice_check", "invoice_check_ruling", "invoice_mistake")

# What a check and a mistake may name, as CHECK_FIELDS of agents/models.py
# has them. Written out: a migration stays as it was when it ran.
FIELDS = (
    "association",
    "vendor",
    "invoice_number",
    "invoice_date",
    "amount",
    "account",
    "not_a_bill",
)


def names_of_fields(column: str) -> str:
    """The condition that a `text[]` holds names of FIELDS and nothing
    else, each at most once: it is within the list, which also refuses a
    null, and it has as many items as there are names of the list in it."""
    listed = ", ".join(f"'{name}'" for name in FIELDS)
    present = " + ".join(f"('{name}' = ANY ({column}))::int" for name in FIELDS)
    return (
        f"{column} <@ ARRAY[{listed}]::text[] AND cardinality({column}) = ({present})"
    )


# Checks Django's constraint classes do not express plainly. A coding that
# needs a person was never picked. A check holds the six parts of a bill,
# or none of them where the person says the email holds no bill, and then,
# and only then, `not_a_bill` is all it differs in. A mistake names a field
# or says something. Each side that could be null says so in so many words:
# a comparison with a null is null, and a check that comes out null passes.
CHECKS_SQL = f"""
ALTER TABLE invoice_coding ADD CONSTRAINT invoice_coding_drawn_check
  CHECK (drawn IS NOT TRUE OR outcome = 'proposed');
ALTER TABLE invoice_check ADD CONSTRAINT invoice_check_bill_check
  CHECK (num_nonnulls(association_id, vendor_id, expense_account_id,
    invoice_number, invoice_date, amount_cents)
    = CASE WHEN not_a_bill THEN 0 ELSE 6 END);
ALTER TABLE invoice_check ADD CONSTRAINT invoice_check_number_check
  CHECK (invoice_number IS NULL OR char_length(invoice_number) BETWEEN 1 AND 100);
ALTER TABLE invoice_check ADD CONSTRAINT invoice_check_amount_check
  CHECK (amount_cents IS NULL OR amount_cents BETWEEN 1 AND 1000000000000);
ALTER TABLE invoice_check ADD CONSTRAINT invoice_check_differs_check
  CHECK ({names_of_fields("differs")});
ALTER TABLE invoice_check ADD CONSTRAINT invoice_check_not_a_bill_check
  CHECK (CASE WHEN not_a_bill THEN differs = ARRAY['not_a_bill']::text[]
    ELSE NOT ('not_a_bill' = ANY (differs)) END);
ALTER TABLE invoice_mistake ADD CONSTRAINT invoice_mistake_fields_check
  CHECK ({names_of_fields("fields")});
ALTER TABLE invoice_mistake ADD CONSTRAINT invoice_mistake_note_check
  CHECK (note IS NULL OR char_length(note) BETWEEN 1 AND 500);
ALTER TABLE invoice_mistake ADD CONSTRAINT invoice_mistake_says_check
  CHECK (cardinality(fields) > 0 OR note IS NOT NULL);
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE invoice_mistake DROP CONSTRAINT invoice_mistake_says_check;
ALTER TABLE invoice_mistake DROP CONSTRAINT invoice_mistake_note_check;
ALTER TABLE invoice_mistake DROP CONSTRAINT invoice_mistake_fields_check;
ALTER TABLE invoice_check DROP CONSTRAINT invoice_check_not_a_bill_check;
ALTER TABLE invoice_check DROP CONSTRAINT invoice_check_differs_check;
ALTER TABLE invoice_check DROP CONSTRAINT invoice_check_amount_check;
ALTER TABLE invoice_check DROP CONSTRAINT invoice_check_number_check;
ALTER TABLE invoice_check DROP CONSTRAINT invoice_check_bill_check;
ALTER TABLE invoice_coding DROP CONSTRAINT invoice_coding_drawn_check;
"""

# The three tables are append-only: what a person entered, how one ruled and
# what one reported stay as they were. The triggers call the function the
# app's first migration made, and raise for every role, the owner role
# included.
APPEND_ONLY_SQL = "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION agents_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION agents_append_only();
"""
    for table in CHECK_TABLES
)
APPEND_ONLY_REVERSE_SQL = "".join(
    f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
    for table in reversed(CHECK_TABLES)
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on the three.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(CHECK_TABLES)}
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(CHECK_TABLES)} TO homeagent_app;
"""


def _reference(to: str, **options: Any) -> Any:
    return models.ForeignKey(
        on_delete=django.db.models.deletion.PROTECT, to=to, **options
    )


def _base() -> list[tuple[str, Any]]:
    """The four columns every table here has. Each call makes fields of its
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
        ("company", _reference("accounts.company")),
        ("staff_user", _reference("accounts.staffuser")),
    ]


class Migration(migrations.Migration):
    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("agents", "0007_questionnaire_return_by"),
        ("ledger", "0007_year_end"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        # A column with no default writes no row, so the append-only triggers
        # are not asked, and every coding there is reads null.
        migrations.AddField(
            model_name="invoicecoding",
            name="drawn",
            field=models.BooleanField(null=True),
        ),
        migrations.CreateModel(
            name="InvoiceCheck",
            fields=[
                *_base(),
                ("email", _reference("agents.inboundemail")),
                ("coding", _reference("agents.invoicecoding")),
                ("not_a_bill", models.BooleanField()),
                ("association", _reference("tenancy.association", null=True)),
                ("vendor", _reference("tenancy.vendor", null=True)),
                ("expense_account", _reference("ledger.account", null=True)),
                ("invoice_number", models.TextField(null=True)),
                ("invoice_date", models.DateField(null=True)),
                ("amount_cents", models.BigIntegerField(null=True)),
                ("differs", agents.models.TextArrayField()),
            ],
            options={
                "db_table": "invoice_check",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "email"), name="invoice_check_email_uniq"
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="InvoiceCheckRuling",
            fields=[
                *_base(),
                (
                    "invoice_check",
                    _reference("agents.invoicecheck", db_column="check_id"),
                ),
                ("number", models.SmallIntegerField()),
                ("verdict", models.TextField()),
            ],
            options={
                "db_table": "invoice_check_ruling",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "invoice_check", "number"),
                        name="invoice_check_ruling_number_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("company", "invoice_check", "staff_user"),
                        name="invoice_check_ruling_staff_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("number__in", [1, 2])),
                        name="invoice_check_ruling_number_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("verdict__in", ["agent_right", "agent_wrong"])
                        ),
                        name="invoice_check_ruling_verdict_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="InvoiceMistake",
            fields=[
                *_base(),
                ("email", _reference("agents.inboundemail")),
                ("fields", agents.models.TextArrayField()),
                ("note", models.TextField(null=True)),
            ],
            options={
                "db_table": "invoice_mistake",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "email"), name="invoice_mistake_email_uniq"
                    ),
                ],
            },
        ),
        *(op for table in CHECK_TABLES for op in company_unique(table)),
        *same_company_fk("invoice_check", "email_id", "inbound_email"),
        *same_company_fk("invoice_check", "coding_id", "invoice_coding"),
        *same_company_fk("invoice_check", "association_id", "association"),
        *same_company_fk("invoice_check", "vendor_id", "vendor"),
        *same_company_fk("invoice_check", "expense_account_id", "ledger_account"),
        *same_company_fk("invoice_check", "staff_user_id", "staff_user"),
        *same_company_fk("invoice_check_ruling", "check_id", "invoice_check"),
        *same_company_fk("invoice_check_ruling", "staff_user_id", "staff_user"),
        *same_company_fk("invoice_mistake", "email_id", "inbound_email"),
        *same_company_fk("invoice_mistake", "staff_user_id", "staff_user"),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in CHECK_TABLES for op in enable_rls(table)),
    )

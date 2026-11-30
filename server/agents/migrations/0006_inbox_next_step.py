# Written by hand for docs/specs/i2-a-next-step-in-the-inbox.md. It is
# numbered after the close desk's migration, 0005, and depends on it.

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

INBOX_TABLES = ("email_handling", "different_invoices")

# Checks Django's constraint classes do not express plainly. A handling
# names a bill exactly when a bill was recorded by hand, carries a reason
# exactly when the email was set aside, and a note exactly when that reason
# is `other`. Each side that could be null says so in so many words: a
# comparison with a null is null, and a check that comes out null passes.
# A pair is stored with its smaller id first, so that it has one form.
CHECKS_SQL = """
ALTER TABLE email_handling ADD CONSTRAINT email_handling_bill_of_kind_check
  CHECK ((kind = 'recorded_by_hand') = (bill_id IS NOT NULL));
ALTER TABLE email_handling ADD CONSTRAINT email_handling_reason_of_kind_check
  CHECK ((kind = 'set_aside') = (reason IS NOT NULL));
ALTER TABLE email_handling ADD CONSTRAINT email_handling_note_check
  CHECK ((reason IS NOT NULL AND reason = 'other') = (note IS NOT NULL)
    AND (note IS NULL OR char_length(note) BETWEEN 1 AND 200));
ALTER TABLE different_invoices ADD CONSTRAINT different_invoices_order_check
  CHECK (first_email_id < second_email_id);
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE different_invoices DROP CONSTRAINT different_invoices_order_check;
ALTER TABLE email_handling DROP CONSTRAINT email_handling_note_check;
ALTER TABLE email_handling DROP CONSTRAINT email_handling_reason_of_kind_check;
ALTER TABLE email_handling DROP CONSTRAINT email_handling_bill_of_kind_check;
"""

# Both tables are append-only: what a person did with an email stays as it
# was recorded. The triggers call the function the app's first migration
# made, and raise for every role, the owner role included.
APPEND_ONLY_SQL = "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION agents_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION agents_append_only();
"""
    for table in INBOX_TABLES
)
APPEND_ONLY_REVERSE_SQL = "".join(
    f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
    for table in reversed(INBOX_TABLES)
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on both.
GRANTS_SQL = """
REVOKE UPDATE, DELETE, TRUNCATE ON email_handling, different_invoices
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = """
GRANT UPDATE, DELETE ON email_handling, different_invoices TO homeagent_app;
"""


def _base() -> list[tuple[str, Any]]:
    """The four columns both tables have. Each call makes fields of its own."""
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
        (
            "company",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, to="accounts.company"
            ),
        ),
        (
            "staff_user",
            models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT, to="accounts.staffuser"
            ),
        ),
    ]


def _email(related_name: str | None = None) -> Any:
    """A reference to an email. The two of a pair name no way back."""
    named: dict[str, Any] = (
        {} if related_name is None else {"related_name": related_name}
    )
    return models.ForeignKey(
        on_delete=django.db.models.deletion.PROTECT, to="agents.inboundemail", **named
    )


class Migration(migrations.Migration):
    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("agents", "0005_close_desk"),
        ("ledger", "0007_year_end"),
    )

    operations = (
        migrations.CreateModel(
            name="EmailHandling",
            fields=[
                *_base(),
                ("email", _email()),
                ("kind", models.TextField()),
                (
                    "bill",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.DO_NOTHING,
                        to="ledger.vendorbill",
                    ),
                ),
                ("reason", models.TextField(null=True)),
                ("note", models.TextField(null=True)),
            ],
            options={
                "db_table": "email_handling",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "email"), name="email_handling_email_uniq"
                    ),
                    models.UniqueConstraint(
                        fields=("company", "bill"), name="email_handling_bill_uniq"
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("kind__in", ["recorded_by_hand", "set_aside"])
                        ),
                        name="email_handling_kind_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("reason__isnull", True),
                            (
                                "reason__in",
                                ["not_invoice", "duplicate", "wrong_company", "other"],
                            ),
                            _connector="OR",
                        ),
                        name="email_handling_reason_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="DifferentInvoices",
            fields=[
                *_base(),
                ("first_email", _email("+")),
                ("second_email", _email("+")),
            ],
            options={
                "db_table": "different_invoices",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "first_email", "second_email"),
                        name="different_invoices_pair_uniq",
                    ),
                ],
            },
        ),
        *(op for table in INBOX_TABLES for op in company_unique(table)),
        *same_company_fk("email_handling", "email_id", "inbound_email"),
        *same_company_fk("email_handling", "bill_id", "vendor_bill"),
        *same_company_fk("email_handling", "staff_user_id", "staff_user"),
        *same_company_fk("different_invoices", "first_email_id", "inbound_email"),
        *same_company_fk("different_invoices", "second_email_id", "inbound_email"),
        *same_company_fk("different_invoices", "staff_user_id", "staff_user"),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in INBOX_TABLES for op in enable_rls(table)),
    )

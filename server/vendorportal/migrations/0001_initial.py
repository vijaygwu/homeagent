# Written for docs/specs/m3-5-a-vendors-own-view.md, from the owner's
# portal's first migration, table for table.

import datetime

import django.db.models.deletion
import django.db.models.expressions
import django.db.models.functions.datetime
import django.db.models.functions.text
import django.db.models.functions.uuid
from django.conf import settings
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

VENDOR_PORTAL_TABLES = (
    "vendor_portal_invite",
    "vendor_portal_user",
)

# An invite is never changed or deleted, like a row of the journal: whether
# a link works is read from what was written when it was made. The triggers
# raise for every role, the owner role included. They call a function of
# this migration's own, as the owner's portal's do, so the two tables depend
# on no other app's migration for it. Its name holds no `portal`: a test of
# the owner's portal holds the database's functions of that name to its one.
APPEND_ONLY_SQL = """
CREATE FUNCTION vendor_invite_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION 'vendor_portal_invite is append-only: % is not allowed', TG_OP;
END $$;
CREATE TRIGGER vendor_portal_invite_immutable
  BEFORE UPDATE OR DELETE ON vendor_portal_invite
  FOR EACH ROW EXECUTE FUNCTION vendor_invite_append_only();
CREATE TRIGGER vendor_portal_invite_no_truncate
  BEFORE TRUNCATE ON vendor_portal_invite
  FOR EACH STATEMENT EXECUTE FUNCTION vendor_invite_append_only();
"""
APPEND_ONLY_REVERSE_SQL = """
DROP TRIGGER vendor_portal_invite_no_truncate ON vendor_portal_invite;
DROP TRIGGER vendor_portal_invite_immutable ON vendor_portal_invite;
DROP FUNCTION vendor_invite_append_only();
"""

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on
# vendor_portal_invite, and SELECT, INSERT and UPDATE on vendor_portal_user,
# whose password and state do change. A login is never deleted.
GRANTS_SQL = """
REVOKE UPDATE, DELETE, TRUNCATE ON vendor_portal_invite FROM homeagent_app;
REVOKE DELETE, TRUNCATE ON vendor_portal_user FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = """
GRANT DELETE ON vendor_portal_user TO homeagent_app;
GRANT UPDATE, DELETE ON vendor_portal_invite TO homeagent_app;
"""


class Migration(migrations.Migration):
    initial = True

    # What the owner's portal's first migration depends on, and the ledger's
    # first, which gives `vendor` the key of company and id that the two
    # composite keys below point at, as the vendors' records' migration has
    # it. This migration changes no table that exists.
    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("tenancy", "0002_unit_association_key"),
        ("ledger", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    )

    operations = (
        migrations.CreateModel(
            name="VendorPortalInvite",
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
                ("email", models.TextField()),
                (
                    "expires_at",
                    models.DateTimeField(
                        db_default=django.db.models.expressions.CombinedExpression(
                            django.db.models.functions.datetime.Now(),
                            "+",
                            models.Value(datetime.timedelta(days=7)),
                        )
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
                    "invited_by",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "vendor",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="tenancy.vendor",
                    ),
                ),
            ],
            options={
                "db_table": "vendor_portal_invite",
            },
        ),
        migrations.CreateModel(
            name="VendorPortalUser",
            fields=[
                (
                    "last_login",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="last login"
                    ),
                ),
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
                ("email", models.TextField(null=True)),
                ("password", models.TextField()),
                ("is_active", models.BooleanField(db_default=True)),
                ("access_changed_at", models.DateTimeField(null=True)),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="accounts.company",
                    ),
                ),
                (
                    "password_invite",
                    models.ForeignKey(
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        to="vendorportal.vendorportalinvite",
                    ),
                ),
                (
                    "vendor",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="tenancy.vendor",
                    ),
                ),
            ],
            options={
                "db_table": "vendor_portal_user",
            },
        ),
        migrations.AddConstraint(
            model_name="vendorportalinvite",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("email", django.db.models.functions.text.Lower("email"))
                ),
                name="vendor_portal_invite_email_lower",
            ),
        ),
        migrations.AddConstraint(
            model_name="vendorportaluser",
            constraint=models.UniqueConstraint(
                fields=("company", "vendor"),
                name="vendor_portal_user_company_vendor_uniq",
            ),
        ),
        migrations.AddConstraint(
            model_name="vendorportaluser",
            constraint=models.UniqueConstraint(
                fields=("company", "email"),
                name="vendor_portal_user_company_email_uniq",
            ),
        ),
        migrations.AddConstraint(
            model_name="vendorportaluser",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("email", django.db.models.functions.text.Lower("email"))
                ),
                name="vendor_portal_user_email_lower",
            ),
        ),
        *(op for table in VENDOR_PORTAL_TABLES for op in company_unique(table)),
        *same_company_fk("vendor_portal_invite", "vendor_id", "vendor"),
        *same_company_fk("vendor_portal_invite", "invited_by_id", "staff_user"),
        *same_company_fk("vendor_portal_user", "vendor_id", "vendor"),
        *same_company_fk(
            "vendor_portal_user", "password_invite_id", "vendor_portal_invite"
        ),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        # Both tables are fenced like every other table, with FORCE. Sign-in
        # is given the company before it looks for a login, so nothing here
        # reads across companies and the migration creates no function that
        # does.
        *(op for table in VENDOR_PORTAL_TABLES for op in enable_rls(table)),
    )

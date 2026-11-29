# The vendors' records (docs/specs/v2-vendor-records.md, part 2): three
# tables, fenced, never changed or deleted. The models are as Django 6.1.3
# generated them on 2026-11-29; what follows them is written by hand.

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

VENDOR_RECORD_TABLES = (
    "vendor_tax_form",
    "vendor_insurance_certificate",
    "vendor_license",
)

# Checks Django's constraint classes do not express plainly. The actor's id
# is null exactly when the actor is the system. A carrier and an issuer are
# 1 to 200 characters. A policy number and a license number are 1 to 40
# characters: ASCII letters and digits, and after the first also a space, a
# dot, a slash and a hyphen. The "C" collation keeps the ranges to ASCII
# whatever the database's own collation is.
CHECKS_SQL = """
ALTER TABLE vendor_tax_form ADD CONSTRAINT vendor_tax_form_recorded_by_id_check
  CHECK ((recorded_by_type = 'system') = (recorded_by_id IS NULL));
ALTER TABLE vendor_insurance_certificate ADD CONSTRAINT vendor_insurance_certificate_recorded_by_id_check
  CHECK ((recorded_by_type = 'system') = (recorded_by_id IS NULL));
ALTER TABLE vendor_insurance_certificate ADD CONSTRAINT vendor_insurance_certificate_carrier_check
  CHECK (char_length(carrier) BETWEEN 1 AND 200);
ALTER TABLE vendor_insurance_certificate ADD CONSTRAINT vendor_insurance_certificate_policy_number_check
  CHECK (policy_number COLLATE "C" ~ '^[A-Za-z0-9][A-Za-z0-9 ./-]{0,39}$');
ALTER TABLE vendor_license ADD CONSTRAINT vendor_license_recorded_by_id_check
  CHECK ((recorded_by_type = 'system') = (recorded_by_id IS NULL));
ALTER TABLE vendor_license ADD CONSTRAINT vendor_license_license_number_check
  CHECK (license_number COLLATE "C" ~ '^[A-Za-z0-9][A-Za-z0-9 ./-]{0,39}$');
ALTER TABLE vendor_license ADD CONSTRAINT vendor_license_issued_by_check
  CHECK (char_length(issued_by) BETWEEN 1 AND 200);
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE vendor_license DROP CONSTRAINT vendor_license_issued_by_check;
ALTER TABLE vendor_license DROP CONSTRAINT vendor_license_license_number_check;
ALTER TABLE vendor_license DROP CONSTRAINT vendor_license_recorded_by_id_check;
ALTER TABLE vendor_insurance_certificate
  DROP CONSTRAINT vendor_insurance_certificate_policy_number_check;
ALTER TABLE vendor_insurance_certificate
  DROP CONSTRAINT vendor_insurance_certificate_carrier_check;
ALTER TABLE vendor_insurance_certificate
  DROP CONSTRAINT vendor_insurance_certificate_recorded_by_id_check;
ALTER TABLE vendor_tax_form DROP CONSTRAINT vendor_tax_form_recorded_by_id_check;
"""

# The three tables are append-only, like a document: a record is recorded
# once and never changed. The triggers raise for every role, the owner role
# included. They call a function of this migration's own, as the documents'
# and the portal's do, so these tables depend on no other app's migration
# for it.
APPEND_ONLY_SQL = """
CREATE FUNCTION vendor_record_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION vendor_record_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION vendor_record_append_only();
"""
    for table in VENDOR_RECORD_TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(VENDOR_RECORD_TABLES)
    )
    + """
DROP FUNCTION vendor_record_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on the three.
GRANTS_SQL = """
REVOKE UPDATE, DELETE, TRUNCATE
  ON vendor_tax_form, vendor_insurance_certificate, vendor_license
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = """
GRANT UPDATE, DELETE
  ON vendor_tax_form, vendor_insurance_certificate, vendor_license
  TO homeagent_app;
"""


class Migration(migrations.Migration):
    initial = True

    # The ledger's first migration gives `vendor` the key (company_id, id)
    # that a same-company reference to it points at.
    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("tenancy", "0002_unit_association_key"),
        ("ledger", "0001_initial"),
    )

    operations = (
        migrations.CreateModel(
            name="VendorTaxForm",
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
                ("received_on", models.DateField()),
                ("tax_classification", models.TextField()),
                ("recorded_by_type", models.TextField()),
                ("recorded_by_id", models.UUIDField(null=True)),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="accounts.company",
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
                "db_table": "vendor_tax_form",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "tax_classification__in",
                                (
                                    "individual",
                                    "c_corporation",
                                    "s_corporation",
                                    "partnership",
                                    "trust_or_estate",
                                    "limited_liability_company",
                                    "other",
                                ),
                            )
                        ),
                        name="vendor_tax_form_classification_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("recorded_by_type__in", ["staff", "agent", "system"])
                        ),
                        name="vendor_tax_form_recorded_by_type_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="VendorInsuranceCertificate",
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
                ("kind", models.TextField()),
                ("carrier", models.TextField()),
                ("policy_number", models.TextField()),
                ("expires_on", models.DateField()),
                ("recorded_by_type", models.TextField()),
                ("recorded_by_id", models.UUIDField(null=True)),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="accounts.company",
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
                "db_table": "vendor_insurance_certificate",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("kind__in", ("general_liability", "workers_compensation"))
                        ),
                        name="vendor_insurance_certificate_kind_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("recorded_by_type__in", ["staff", "agent", "system"])
                        ),
                        name="vendor_insurance_certificate_recorded_by_type_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="VendorLicense",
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
                ("license_number", models.TextField()),
                ("issued_by", models.TextField()),
                ("expires_on", models.DateField()),
                ("recorded_by_type", models.TextField()),
                ("recorded_by_id", models.UUIDField(null=True)),
                (
                    "company",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        to="accounts.company",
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
                "db_table": "vendor_license",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("recorded_by_type__in", ["staff", "agent", "system"])
                        ),
                        name="vendor_license_recorded_by_type_check",
                    ),
                ],
            },
        ),
        *(op for table in VENDOR_RECORD_TABLES for op in company_unique(table)),
        *(
            op
            for table in VENDOR_RECORD_TABLES
            for op in same_company_fk(table, "vendor_id", "vendor")
        ),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in VENDOR_RECORD_TABLES for op in enable_rls(table)),
    )

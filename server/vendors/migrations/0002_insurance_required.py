"""What the company requires of every vendor, and what stands on a
certificate beside its days (docs/specs/v3-insurance-required.md, "What is
stored"). Written by hand.

It creates two tables and touches no other."""

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

import vendors.fields
from tenancy.rls import company_unique, enable_rls, same_company_fk

REQUIREMENT = "liability_requirement"
DETAIL = "vendor_insurance_detail"
TABLES = (REQUIREMENT, DETAIL)

# Checks Django's constraint classes do not express plainly. The actor's id
# is null exactly when the actor is the system.
CHECKS = (
    (
        REQUIREMENT,
        "recorded_by_id",
        "(recorded_by_type = 'system') = (recorded_by_id IS NULL)",
    ),
    # An amount is asked only of a certificate.
    (
        REQUIREMENT,
        "amount_of_certificate",
        (
            "certificate_required"
            " OR (least_each_cents IS NULL AND least_total_cents IS NULL)"
        ),
    ),
    (
        REQUIREMENT,
        "total_not_below_each",
        (
            "least_each_cents IS NULL OR least_total_cents IS NULL"
            " OR least_total_cents >= least_each_cents"
        ),
    ),
    (
        DETAIL,
        "recorded_by_id",
        "(recorded_by_type = 'system') = (recorded_by_id IS NULL)",
    ),
    (DETAIL, "insured_name", "char_length(insured_name) BETWEEN 1 AND 200"),
    # At most ten names, none null and none empty. The command holds each
    # name's length.
    (
        DETAIL,
        "also_insured",
        (
            "cardinality(also_insured) <= 10"
            " AND array_position(also_insured, NULL::text) IS NULL"
            " AND array_position(also_insured, ''::text) IS NULL"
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

# Append-only for every role, by the function of the app's first migration.
APPEND_ONLY_SQL = "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION vendor_record_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION vendor_record_append_only();
"""
    for table in TABLES
)
APPEND_ONLY_REVERSE_SQL = "".join(
    f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
    for table in reversed(TABLES)
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on the two.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {REQUIREMENT}, {DETAIL} FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {REQUIREMENT}, {DETAIL} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT
ACTOR_TYPES = ["staff", "agent", "system"]


def _cover_cents(field: str) -> models.Q:
    """Null, or one cent to a billion dollars."""
    return models.Q((f"{field}__isnull", True)) | models.Q(
        (f"{field}__gte", 1), (f"{field}__lte", 100_000_000_000)
    )


class Migration(migrations.Migration):
    dependencies = (("vendors", "0001_initial"),)

    operations = (
        migrations.CreateModel(
            name="LiabilityRequirement",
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
                ("certificate_required", models.BooleanField()),
                ("least_each_cents", models.BigIntegerField(null=True)),
                ("least_total_cents", models.BigIntegerField(null=True)),
                ("recorded_by_type", models.TextField()),
                ("recorded_by_id", models.UUIDField(null=True)),
                (
                    "company",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.company"),
                ),
            ],
            options={
                "db_table": "liability_requirement",
                "constraints": [
                    models.CheckConstraint(
                        condition=_cover_cents("least_each_cents"),
                        name="liability_requirement_least_each_check",
                    ),
                    models.CheckConstraint(
                        condition=_cover_cents("least_total_cents"),
                        name="liability_requirement_least_total_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("recorded_by_type__in", ACTOR_TYPES)),
                        name="liability_requirement_recorded_by_type_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="VendorInsuranceDetail",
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
                ("begins_on", models.DateField()),
                ("each_occurrence_cents", models.BigIntegerField(null=True)),
                ("total_cents", models.BigIntegerField(null=True)),
                ("insured_name", models.TextField()),
                ("also_insured", vendors.fields.TextArrayField()),
                ("recorded_by_type", models.TextField()),
                ("recorded_by_id", models.UUIDField(null=True)),
                (
                    "certificate",
                    models.ForeignKey(
                        db_index=False,
                        on_delete=PROTECT,
                        to="vendors.vendorinsurancecertificate",
                    ),
                ),
                (
                    "company",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.company"),
                ),
            ],
            options={
                "db_table": "vendor_insurance_detail",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("certificate",),
                        name="vendor_insurance_detail_certificate_uniq",
                    ),
                    models.CheckConstraint(
                        condition=_cover_cents("each_occurrence_cents"),
                        name="vendor_insurance_detail_each_check",
                    ),
                    models.CheckConstraint(
                        condition=_cover_cents("total_cents"),
                        name="vendor_insurance_detail_total_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("recorded_by_type__in", ACTOR_TYPES)),
                        name="vendor_insurance_detail_recorded_by_type_check",
                    ),
                ],
            },
        ),
        *(op for table in TABLES for op in company_unique(table)),
        *same_company_fk(DETAIL, "certificate_id", "vendor_insurance_certificate"),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in TABLES for op in enable_rls(table)),
    )

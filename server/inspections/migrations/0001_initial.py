"""The ten tables of inspections by hand
(docs/specs/m4-7-1-inspections.md): rule lines, rounds, photographs, a
photograph's bytes, withdrawals, violations, closings, findings, notices
and a notice's sightings. All ten are fenced and never changed or deleted.

The models are as Django 6.1.3 generates them, written with their
constraints in their own options. What follows them is written by hand:
the keys a reference points at, the references of several columns, the
checks Django's constraint classes do not express plainly, the triggers,
the grants and the fence.
"""

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

INSPECTION_TABLES = (
    "inspection_rule",
    "inspection_round",
    "inspection_photograph",
    "inspection_photograph_image",
    "inspection_photograph_withdrawal",
    "violation",
    "violation_closing",
    "inspection_finding",
    "violation_notice",
    "violation_notice_sighting",
)

# Every reference of one column, each to a row of the same company.
SAME_COMPANY = (
    ("inspection_rule", "association_id", "association"),
    ("inspection_rule", "document_id", "document"),
    ("inspection_round", "association_id", "association"),
    ("inspection_photograph", "round_id", "inspection_round"),
    ("inspection_photograph", "unit_id", "unit"),
    ("inspection_photograph_image", "photograph_id", "inspection_photograph"),
    ("inspection_photograph_withdrawal", "photograph_id", "inspection_photograph"),
    ("violation", "association_id", "association"),
    ("violation", "unit_id", "unit"),
    ("violation", "previous_closing_id", "violation_closing"),
    ("violation_closing", "violation_id", "violation"),
    ("violation_closing", "unit_id", "unit"),
    ("violation_closing", "photograph_id", "inspection_photograph"),
    ("inspection_finding", "photograph_id", "inspection_photograph"),
    ("inspection_finding", "rule_id", "inspection_rule"),
    ("inspection_finding", "violation_id", "violation"),
    ("violation_notice", "violation_id", "violation"),
    ("violation_notice", "rule_id", "inspection_rule"),
    ("violation_notice", "photograph_id", "inspection_photograph"),
    ("violation_notice_sighting", "notice_id", "violation_notice"),
    ("violation_notice_sighting", "finding_id", "inspection_finding"),
)

# The keys the references of several columns point at.
KEYS_SQL = """
ALTER TABLE inspection_photograph
  ADD CONSTRAINT inspection_photograph_id_sha256_uniq UNIQUE (id, sha256);
ALTER TABLE violation
  ADD CONSTRAINT violation_id_unit_kind_uniq UNIQUE (id, unit_id, kind);
ALTER TABLE violation ADD CONSTRAINT violation_id_kind_uniq UNIQUE (id, kind);
ALTER TABLE violation_closing
  ADD CONSTRAINT violation_closing_id_unit_kind_uniq UNIQUE (id, unit_id, kind);
"""
KEYS_REVERSE_SQL = """
ALTER TABLE violation_closing DROP CONSTRAINT violation_closing_id_unit_kind_uniq;
ALTER TABLE violation DROP CONSTRAINT violation_id_kind_uniq;
ALTER TABLE violation DROP CONSTRAINT violation_id_unit_kind_uniq;
ALTER TABLE inspection_photograph DROP CONSTRAINT inspection_photograph_id_sha256_uniq;
"""

# The references of several columns. The bytes of a photograph name the
# photograph and its SHA-256 together. A violation names the closing it
# follows with its own home and kind, and a closing names its violation the
# same way: so, with the key on a violation's home, kind and closing before
# it, a home has at most one violation of a kind that is not closed. A
# finding names its violation with its own kind.
REFERENCES_SQL = """
ALTER TABLE inspection_photograph_image
  ADD CONSTRAINT inspection_photograph_image_photograph_sha256_fk
  FOREIGN KEY (photograph_id, sha256)
  REFERENCES inspection_photograph (id, sha256);
ALTER TABLE violation
  ADD CONSTRAINT violation_previous_closing_unit_kind_fk
  FOREIGN KEY (previous_closing_id, unit_id, kind)
  REFERENCES violation_closing (id, unit_id, kind);
ALTER TABLE violation_closing
  ADD CONSTRAINT violation_closing_violation_unit_kind_fk
  FOREIGN KEY (violation_id, unit_id, kind)
  REFERENCES violation (id, unit_id, kind);
ALTER TABLE inspection_finding
  ADD CONSTRAINT inspection_finding_violation_kind_fk
  FOREIGN KEY (violation_id, kind) REFERENCES violation (id, kind);
"""
REFERENCES_REVERSE_SQL = """
ALTER TABLE inspection_finding DROP CONSTRAINT inspection_finding_violation_kind_fk;
ALTER TABLE violation_closing
  DROP CONSTRAINT violation_closing_violation_unit_kind_fk;
ALTER TABLE violation DROP CONSTRAINT violation_previous_closing_unit_kind_fk;
ALTER TABLE inspection_photograph_image
  DROP CONSTRAINT inspection_photograph_image_photograph_sha256_fk;
"""

# The seven pairs that say who recorded a row. The actor's id is null
# exactly when the actor is the system.
ACTORS = (
    ("inspection_rule", "recorded_by"),
    ("inspection_round", "started_by"),
    ("inspection_photograph", "added_by"),
    ("inspection_photograph_withdrawal", "withdrawn_by"),
    ("violation_closing", "closed_by"),
    ("inspection_finding", "recorded_by"),
    ("violation_notice", "made_by"),
)

# Checks Django's constraint classes do not express plainly. A section's
# number is 1 to 20 characters. A pickup weekday is 0 to 6 and is set
# exactly for trash containers. A SHA-256 is 64 hexadecimal characters in
# lower case; the "C" collation keeps the ranges to ASCII whatever the
# database's own collation is. A photograph's bytes are 1 to 1,500,000 and
# have the SHA-256 their row names. A closing names a photograph exactly
# when it is a cure, and says why when it is a withdrawal. The texts have
# their lengths.
CHECKS = (
    (
        "inspection_rule",
        "section_number",
        "char_length(section_number) BETWEEN 1 AND 20",
    ),
    ("inspection_rule", "pickup_weekday", "pickup_weekday BETWEEN 0 AND 6"),
    (
        "inspection_rule",
        "pickup_weekday_kind",
        "(kind = 'trash_containers') = (pickup_weekday IS NOT NULL)",
    ),
    ("inspection_photograph", "sha256", "sha256 COLLATE \"C\" ~ '^[0-9a-f]{64}$'"),
    (
        "inspection_photograph_image",
        "content_length",
        "octet_length(content) BETWEEN 1 AND 1500000",
    ),
    (
        "inspection_photograph_image",
        "content_sha256",
        "encode(sha256(content), 'hex') = sha256",
    ),
    (
        "inspection_photograph_withdrawal",
        "why",
        "char_length(why) BETWEEN 1 AND 300",
    ),
    (
        "violation_closing",
        "photograph",
        "(reason = 'cured') = (photograph_id IS NOT NULL)",
    ),
    ("violation_closing", "note", "char_length(note) <= 300"),
    (
        "violation_closing",
        "note_withdrawn",
        "reason <> 'withdrawn' OR char_length(note) >= 1",
    ),
    (
        "inspection_finding",
        "observation",
        "char_length(observation) BETWEEN 1 AND 300",
    ),
    ("violation_notice", "letter", "char_length(letter) BETWEEN 1 AND 40000"),
)
ALL_CHECKS = (
    *(
        (table, f"{actor}_id", f"({actor}_type = 'system') = ({actor}_id IS NULL)")
        for table, actor in ACTORS
    ),
    *CHECKS,
)
CHECKS_SQL = "".join(
    f"""
ALTER TABLE {table} ADD CONSTRAINT {table}_{name}_check
  CHECK ({condition});
"""
    for table, name, condition in ALL_CHECKS
)
CHECKS_REVERSE_SQL = "".join(
    f"""
ALTER TABLE {table} DROP CONSTRAINT {table}_{name}_check;
"""
    for table, name, _ in reversed(ALL_CHECKS)
)

# All ten tables are append-only, for every role, the owner role included,
# by a function of this migration's own, as the vendors' records' is.
APPEND_ONLY_SQL = """
CREATE FUNCTION inspections_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION inspections_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION inspections_append_only();
"""
    for table in INSPECTION_TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(INSPECTION_TABLES)
    )
    + """
DROP FUNCTION inspections_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on all ten.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(INSPECTION_TABLES)} FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(INSPECTION_TABLES)} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT
RULE_KINDS = ["lawn", "trash_containers", "vehicles"]
ACTOR_TYPES = ["staff", "agent", "system"]


def _id() -> tuple[str, Any]:
    return (
        "id",
        models.UUIDField(
            db_default=django.db.models.functions.uuid.UUID7(),
            primary_key=True,
            serialize=False,
        ),
    )


def _created_at() -> tuple[str, Any]:
    return (
        "created_at",
        models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),
    )


def _to(name: str, model: str, **options: Any) -> tuple[str, Any]:
    return (name, models.ForeignKey(on_delete=PROTECT, to=model, **options))


def _by(actor: str) -> list[tuple[str, Any]]:
    return [
        (f"{actor}_type", models.TextField()),
        (f"{actor}_id", models.UUIDField(null=True)),
    ]


def _by_check(table: str, actor: str) -> models.CheckConstraint:
    return models.CheckConstraint(
        condition=models.Q((f"{actor}_type__in", ACTOR_TYPES)),
        name=f"{table}_{actor}_type_check",
    )


def _kind_check(table: str) -> models.CheckConstraint:
    return models.CheckConstraint(
        condition=models.Q(("kind__in", RULE_KINDS)), name=f"{table}_kind_check"
    )


class Migration(migrations.Migration):
    initial = True

    dependencies = (
        ("accounts", "0003_staff_name"),
        ("documents", "0001_initial"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="InspectionRule",
            fields=[
                _id(),
                _created_at(),
                ("kind", models.TextField()),
                ("section_number", models.TextField()),
                ("pickup_weekday", models.SmallIntegerField(null=True)),
                ("in_force", models.BooleanField()),
                *_by("recorded_by"),
                _to("association", "tenancy.association"),
                _to("company", "accounts.company"),
                _to("document", "documents.document"),
            ],
            options={
                "db_table": "inspection_rule",
                "constraints": [
                    _kind_check("inspection_rule"),
                    _by_check("inspection_rule", "recorded_by"),
                ],
            },
        ),
        migrations.CreateModel(
            name="InspectionRound",
            fields=[
                _id(),
                _created_at(),
                ("walked_on", models.DateField()),
                *_by("started_by"),
                _to("association", "tenancy.association"),
                _to("company", "accounts.company"),
            ],
            options={
                "db_table": "inspection_round",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "association", "walked_on"),
                        name="inspection_round_association_day_uniq",
                    ),
                    _by_check("inspection_round", "started_by"),
                ],
            },
        ),
        migrations.CreateModel(
            name="InspectionPhotograph",
            fields=[
                _id(),
                _created_at(),
                ("sha256", models.TextField()),
                ("byte_count", models.IntegerField()),
                ("content_type", models.TextField()),
                ("width", models.IntegerField()),
                ("height", models.IntegerField()),
                *_by("added_by"),
                _to("company", "accounts.company"),
                _to("round", "inspections.inspectionround"),
                _to("unit", "tenancy.unit"),
            ],
            options={
                "db_table": "inspection_photograph",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("byte_count__gte", 1), ("byte_count__lte", 1500000)
                        ),
                        name="inspection_photograph_byte_count_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("content_type", "image/png")),
                        name="inspection_photograph_content_type_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("width__gte", 1), ("width__lte", 4096)),
                        name="inspection_photograph_width_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("height__gte", 1), ("height__lte", 4096)),
                        name="inspection_photograph_height_check",
                    ),
                    _by_check("inspection_photograph", "added_by"),
                ],
            },
        ),
        migrations.CreateModel(
            name="InspectionPhotographImage",
            fields=[
                _id(),
                _created_at(),
                ("sha256", models.TextField()),
                ("content", models.BinaryField()),
                _to("company", "accounts.company"),
                _to("photograph", "inspections.inspectionphotograph"),
            ],
            options={
                "db_table": "inspection_photograph_image",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "photograph"),
                        name="inspection_photograph_image_photograph_uniq",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="InspectionPhotographWithdrawal",
            fields=[
                _id(),
                _created_at(),
                ("why", models.TextField()),
                *_by("withdrawn_by"),
                _to("company", "accounts.company"),
                _to("photograph", "inspections.inspectionphotograph"),
            ],
            options={
                "db_table": "inspection_photograph_withdrawal",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "photograph"),
                        name="inspection_photograph_withdrawal_photograph_uniq",
                    ),
                    _by_check("inspection_photograph_withdrawal", "withdrawn_by"),
                ],
            },
        ),
        # A violation names a closing and a closing a violation: the
        # violation is made first, and gains its closing before it, and the
        # key that holds it, once the closing's table is there.
        migrations.CreateModel(
            name="Violation",
            fields=[
                _id(),
                _created_at(),
                ("kind", models.TextField()),
                _to("association", "tenancy.association"),
                _to("company", "accounts.company"),
                _to("unit", "tenancy.unit"),
            ],
            options={
                "db_table": "violation",
                "constraints": [_kind_check("violation")],
            },
        ),
        migrations.CreateModel(
            name="ViolationClosing",
            fields=[
                _id(),
                _created_at(),
                ("kind", models.TextField()),
                ("reason", models.TextField()),
                ("note", models.TextField()),
                *_by("closed_by"),
                _to("company", "accounts.company"),
                _to("photograph", "inspections.inspectionphotograph", null=True),
                _to("unit", "tenancy.unit"),
                _to("violation", "inspections.violation"),
            ],
            options={
                "db_table": "violation_closing",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "violation"),
                        name="violation_closing_violation_uniq",
                    ),
                    _kind_check("violation_closing"),
                    models.CheckConstraint(
                        condition=models.Q(("reason__in", ["cured", "withdrawn"])),
                        name="violation_closing_reason_check",
                    ),
                    _by_check("violation_closing", "closed_by"),
                ],
            },
        ),
        migrations.AddField(
            model_name="violation",
            name="previous_closing",
            field=models.ForeignKey(
                null=True,
                on_delete=PROTECT,
                related_name="+",
                to="inspections.violationclosing",
            ),
        ),
        migrations.AddConstraint(
            model_name="violation",
            constraint=models.UniqueConstraint(
                fields=("company", "unit", "kind", "previous_closing"),
                name="violation_unit_kind_previous_closing_uniq",
                nulls_distinct=False,
            ),
        ),
        migrations.CreateModel(
            name="InspectionFinding",
            fields=[
                _id(),
                _created_at(),
                ("kind", models.TextField()),
                ("observation", models.TextField()),
                *_by("recorded_by"),
                _to("company", "accounts.company"),
                _to("photograph", "inspections.inspectionphotograph"),
                _to("rule", "inspections.inspectionrule"),
                _to("violation", "inspections.violation"),
            ],
            options={
                "db_table": "inspection_finding",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "photograph", "violation"),
                        name="inspection_finding_photograph_violation_uniq",
                    ),
                    _kind_check("inspection_finding"),
                    _by_check("inspection_finding", "recorded_by"),
                ],
            },
        ),
        migrations.CreateModel(
            name="ViolationNotice",
            fields=[
                _id(),
                _created_at(),
                ("number", models.IntegerField()),
                ("notice_date", models.DateField()),
                ("cure_by", models.DateField()),
                ("letter", models.TextField()),
                *_by("made_by"),
                _to("company", "accounts.company"),
                _to("photograph", "inspections.inspectionphotograph"),
                _to("rule", "inspections.inspectionrule"),
                _to("violation", "inspections.violation"),
            ],
            options={
                "db_table": "violation_notice",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "violation", "number"),
                        name="violation_notice_violation_number_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("number__gte", 1)),
                        name="violation_notice_number_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("cure_by__gte", models.F("notice_date"))),
                        name="violation_notice_cure_by_check",
                    ),
                    _by_check("violation_notice", "made_by"),
                ],
            },
        ),
        migrations.CreateModel(
            name="ViolationNoticeSighting",
            fields=[
                _id(),
                _created_at(),
                _to("company", "accounts.company"),
                _to("finding", "inspections.inspectionfinding"),
                _to("notice", "inspections.violationnotice"),
            ],
            options={
                "db_table": "violation_notice_sighting",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "notice", "finding"),
                        name="violation_notice_sighting_notice_finding_uniq",
                    ),
                ],
            },
        ),
        *(op for table in INSPECTION_TABLES for op in company_unique(table)),
        *(
            op
            for child, column, parent in SAME_COMPANY
            for op in same_company_fk(child, column, parent)
        ),
        migrations.RunSQL(sql=KEYS_SQL, reverse_sql=KEYS_REVERSE_SQL),
        migrations.RunSQL(sql=REFERENCES_SQL, reverse_sql=REFERENCES_REVERSE_SQL),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in INSPECTION_TABLES for op in enable_rls(table)),
    )

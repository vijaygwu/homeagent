"""An owner's request to change a home, the day it is to be decided by, and
what was decided (docs/specs/m2-3-architectural-requests.md, "The tables").
Written by hand.

It creates three tables and touches no other app's."""

from typing import Any

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

ARCHITECTURAL_TABLES = (
    "architectural_request",
    "architectural_decide_by",
    "architectural_decision",
)

_DECIDED = "outcome IN ('approved', 'approved_with_conditions', 'denied')"

# Checks Django's constraint classes do not express plainly. The side that
# could be null says so in so many words: a check that comes out null
# passes. An id is time-ordered, so a row names only an earlier one: with
# the keys below, the records of a request are one line with one end.
CHECKS = (
    ("architectural_request", "text", "char_length(text) BETWEEN 1 AND 2000"),
    (
        "architectural_request",
        "follows_earlier",
        "follows_id IS NULL OR follows_id < id",
    ),
    (
        "architectural_decision",
        "replaces_earlier",
        "replaces_id IS NULL OR replaces_id < id",
    ),
    (
        "architectural_decision",
        "not_decided",
        "outcome <> 'not_decided' OR replaces_id IS NOT NULL",
    ),
    (
        "architectural_decision",
        "decided_fields",
        (
            f"({_DECIDED}) = (decided_by IS NOT NULL)"
            f" AND ({_DECIDED}) = (decided_on IS NOT NULL)"
            f" AND ({_DECIDED}) = (document_id IS NOT NULL)"
            f" AND ({_DECIDED}) = (section_number IS NOT NULL)"
        ),
    ),
    (
        "architectural_decision",
        "text",
        (
            "(outcome IN ('approved', 'not_decided')) = (text IS NULL)"
            " AND (text IS NULL OR char_length(text) BETWEEN 1 AND 2000)"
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

# On top of the two-column same-company constraints: a request's home is a
# home of its association, a day and a decision carry their request's
# association, a decision's document is a document of that association, and
# a correction takes the place of a record of the same request. Each names
# whole a key of three columns: `unit` and `document` have theirs from their
# own apps, and the first two statements give this app's tables theirs.
SAME_PARENT_SQL = """
ALTER TABLE architectural_request
  ADD CONSTRAINT architectural_request_association_id_uniq
  UNIQUE (company_id, association_id, id);
ALTER TABLE architectural_decision
  ADD CONSTRAINT architectural_decision_request_id_uniq
  UNIQUE (company_id, request_id, id);
ALTER TABLE architectural_request
  ADD CONSTRAINT architectural_request_unit_id_same_association
  FOREIGN KEY (company_id, association_id, unit_id)
  REFERENCES unit (company_id, association_id, id);
ALTER TABLE architectural_decide_by
  ADD CONSTRAINT architectural_decide_by_request_id_same_association
  FOREIGN KEY (company_id, association_id, request_id)
  REFERENCES architectural_request (company_id, association_id, id);
ALTER TABLE architectural_decision
  ADD CONSTRAINT architectural_decision_request_id_same_association
  FOREIGN KEY (company_id, association_id, request_id)
  REFERENCES architectural_request (company_id, association_id, id);
ALTER TABLE architectural_decision
  ADD CONSTRAINT architectural_decision_document_id_same_association
  FOREIGN KEY (company_id, association_id, document_id)
  REFERENCES document (company_id, association_id, id);
ALTER TABLE architectural_decision
  ADD CONSTRAINT architectural_decision_replaces_id_same_request
  FOREIGN KEY (company_id, request_id, replaces_id)
  REFERENCES architectural_decision (company_id, request_id, id);
"""
SAME_PARENT_REVERSE_SQL = """
ALTER TABLE architectural_decision
  DROP CONSTRAINT architectural_decision_replaces_id_same_request;
ALTER TABLE architectural_decision
  DROP CONSTRAINT architectural_decision_document_id_same_association;
ALTER TABLE architectural_decision
  DROP CONSTRAINT architectural_decision_request_id_same_association;
ALTER TABLE architectural_decide_by
  DROP CONSTRAINT architectural_decide_by_request_id_same_association;
ALTER TABLE architectural_request
  DROP CONSTRAINT architectural_request_unit_id_same_association;
ALTER TABLE architectural_decision
  DROP CONSTRAINT architectural_decision_request_id_uniq;
ALTER TABLE architectural_request
  DROP CONSTRAINT architectural_request_association_id_uniq;
"""

# The tables are append-only, for every role, the owner role included, by a
# function of this migration's own.
APPEND_ONLY_SQL = """
CREATE FUNCTION architectural_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION architectural_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION architectural_append_only();
"""
    for table in ARCHITECTURAL_TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(ARCHITECTURAL_TABLES)
    )
    + """
DROP FUNCTION architectural_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on the three.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(ARCHITECTURAL_TABLES)}
  FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(ARCHITECTURAL_TABLES)} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT


def _to(model: str, null: bool = False) -> Any:
    return models.ForeignKey(null=null, on_delete=PROTECT, to=model)


def _base() -> list[tuple[str, Any]]:
    """The three columns every table has. Each call makes fields of its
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
        ("company", _to("accounts.company")),
    ]


class Migration(migrations.Migration):
    initial = True

    dependencies = (
        ("accounts", "0005_owner_reply_agent_name"),
        ("documents", "0001_initial"),
        ("portal", "0001_initial"),
        ("tenancy", "0002_unit_association_key"),
    )

    operations = (
        migrations.CreateModel(
            name="ArchitecturalRequest",
            fields=[
                *_base(),
                ("kind", models.TextField()),
                ("text", models.TextField()),
                ("sent_on", models.DateField()),
                ("association", _to("tenancy.association")),
                ("follows", _to("architectural.architecturalrequest", null=True)),
                ("portal_user", _to("portal.portaluser")),
                ("unit", _to("tenancy.unit")),
            ],
            options={
                "db_table": "architectural_request",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "follows"),
                        name="architectural_request_follows_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "kind__in",
                                [
                                    "paint",
                                    "fence",
                                    "roof",
                                    "solar",
                                    "landscaping",
                                    "addition",
                                    "other",
                                ],
                            )
                        ),
                        name="architectural_request_kind_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="ArchitecturalDecideBy",
            fields=[
                *_base(),
                ("day", models.DateField()),
                ("association", _to("tenancy.association")),
                ("request", _to("architectural.architecturalrequest")),
                ("staff_user", _to("accounts.staffuser")),
            ],
            options={"db_table": "architectural_decide_by"},
        ),
        migrations.CreateModel(
            name="ArchitecturalDecision",
            fields=[
                *_base(),
                ("outcome", models.TextField()),
                ("decided_by", models.TextField(null=True)),
                ("decided_on", models.DateField(null=True)),
                ("section_number", models.TextField(null=True)),
                ("text", models.TextField(null=True)),
                ("association", _to("tenancy.association")),
                ("document", _to("documents.document", null=True)),
                ("replaces", _to("architectural.architecturaldecision", null=True)),
                ("request", _to("architectural.architecturalrequest")),
                ("staff_user", _to("accounts.staffuser")),
            ],
            options={
                "db_table": "architectural_decision",
                "constraints": [
                    models.UniqueConstraint(
                        condition=models.Q(("replaces__isnull", True)),
                        fields=("company", "request"),
                        name="architectural_decision_first_uniq",
                    ),
                    models.UniqueConstraint(
                        fields=("company", "replaces"),
                        name="architectural_decision_replaces_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "outcome__in",
                                [
                                    "approved",
                                    "approved_with_conditions",
                                    "denied",
                                    "more_information",
                                    "closed",
                                    "not_decided",
                                ],
                            )
                        ),
                        name="architectural_decision_outcome_check",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("decided_by__isnull", True),
                            ("decided_by__in", ["committee", "board"]),
                            _connector="OR",
                        ),
                        name="architectural_decision_decided_by_check",
                    ),
                ],
            },
        ),
        *(op for table in ARCHITECTURAL_TABLES for op in company_unique(table)),
        *same_company_fk("architectural_request", "portal_user_id", "portal_user"),
        *same_company_fk("architectural_request", "association_id", "association"),
        *same_company_fk("architectural_request", "unit_id", "unit"),
        *same_company_fk(
            "architectural_request", "follows_id", "architectural_request"
        ),
        *same_company_fk(
            "architectural_decide_by", "request_id", "architectural_request"
        ),
        *same_company_fk("architectural_decide_by", "association_id", "association"),
        *same_company_fk("architectural_decide_by", "staff_user_id", "staff_user"),
        *same_company_fk(
            "architectural_decision", "request_id", "architectural_request"
        ),
        *same_company_fk("architectural_decision", "association_id", "association"),
        *same_company_fk(
            "architectural_decision", "replaces_id", "architectural_decision"
        ),
        *same_company_fk("architectural_decision", "document_id", "document"),
        *same_company_fk("architectural_decision", "staff_user_id", "staff_user"),
        migrations.RunSQL(sql=SAME_PARENT_SQL, reverse_sql=SAME_PARENT_REVERSE_SQL),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in ARCHITECTURAL_TABLES for op in enable_rls(table)),
    )

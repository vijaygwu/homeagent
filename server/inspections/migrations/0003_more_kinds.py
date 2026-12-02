"""Three more kinds of rule: weeds, mildew and mailboxes
(docs/specs/m4-7-3-three-more-kinds.md).

The list of the kinds is written out here, six names, as the two
migrations before this one write three. The six checks on `kind` are taken
away and added again with the six names, each under the name it has, and
so is the check on how many rule lines a reading was held against, with 6
in the place of 3: a reading holds at most one rule line for each kind.

It adds no table, no column, no trigger and no index, and changes no row.

Taken back on a database that holds no row of a new kind it leaves the
seven checks as the second migration wrote them. Where a row of a new kind
is there, or a reading that was held against more than three rule lines,
the database refuses to take it back. It is never taken back on a hosted
copy (inbox rule 10).
"""

from django.db import migrations, models

RULE_KINDS = ["lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox"]

# Each model that holds a kind, with its table: the check's name is the
# table's with `_kind_check` after it.
KIND_CHECKS = (
    ("inspectionrule", "inspection_rule"),
    ("violation", "violation"),
    ("violationclosing", "violation_closing"),
    ("inspectionfinding", "inspection_finding"),
    ("photographreadingrule", "photograph_reading_rule"),
    ("photographreadingproposal", "photograph_reading_proposal"),
)

RULES_SENT_CHECK = "photograph_reading_rules_sent_check"


def _kind_check(table: str) -> models.CheckConstraint:
    return models.CheckConstraint(
        condition=models.Q(("kind__in", RULE_KINDS)), name=f"{table}_kind_check"
    )


def _again(model: str, table: str) -> tuple[migrations.operations.base.Operation, ...]:
    """A table's check on `kind` taken away and added again with the six
    names."""
    return (
        migrations.RemoveConstraint(model_name=model, name=f"{table}_kind_check"),
        migrations.AddConstraint(model_name=model, constraint=_kind_check(table)),
    )


class Migration(migrations.Migration):
    dependencies = (("inspections", "0002_readings"),)

    operations = (
        *(
            operation
            for model, table in KIND_CHECKS
            for operation in _again(model, table)
        ),
        migrations.RemoveConstraint(
            model_name="photographreading", name=RULES_SENT_CHECK
        ),
        migrations.AddConstraint(
            model_name="photographreading",
            constraint=models.CheckConstraint(
                condition=models.Q(("rules_sent__gte", 0), ("rules_sent__lte", 6)),
                name=RULES_SENT_CHECK,
            ),
        ),
    )

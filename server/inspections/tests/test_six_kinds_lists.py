"""Every place of the server that writes the kinds of rule out, held to
the one list (criterion 3 of docs/specs/m4-7-3-three-more-kinds.md):
`RULE_KINDS` of `inspections/kinds.py` is the six, in their order, and so
are the kinds of the readings' responses, of the audit's things, of the
three payloads, of the third migration and of the models' checks, and the
keys of what a notice says it is about. The two earlier migrations and
the tuple the world's first files are written with keep three.

No test here asks a database: the lists are read from the modules, the
migrations as Django loads them from the disk, and two files of the world
on their syntax trees. The screens' own list, `RULE_KIND` of
`web/src/states.ts`, is held by the screens' tests.
"""

import ast
import datetime
from importlib import import_module
from pathlib import Path
from typing import Any, get_args

from django.db import migrations, models
from django.db.migrations.loader import MigrationLoader

from audit import things
from inspections import api, kinds
from inspections import models as tables
from inspections.commands import (
    log_photograph_reading,
    record_inspection_finding,
    record_inspection_rule,
)
from inspections.kinds import ABOUT, RULE_KINDS
from inspections.letter import Home, Quoted, Seen, notice_letter
from inspections.models import MAX_RULES_SENT
from world import inspections as first_files

# The six kinds, written out here, in their order, and the three the
# first piece had.
SIX = ("lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox")
FIRST_THREE = ("lawn", "trash_containers", "vehicles")
# What a notice says it is about, after the word "about", by kind.
WORDS_AFTER_ABOUT = {
    "lawn": "the lawn",
    "trash_containers": "trash containers",
    "vehicles": "vehicles",
    "weeds": "weeds",
    "mildew": "mildew",
    "mailbox": "the mailbox",
}
# The six tables that hold a kind, each with its model.
KIND_MODELS: dict[str, Any] = {
    "inspection_rule": tables.InspectionRule,
    "violation": tables.Violation,
    "violation_closing": tables.ViolationClosing,
    "inspection_finding": tables.InspectionFinding,
    "photograph_reading_rule": tables.PhotographReadingRule,
    "photograph_reading_proposal": tables.PhotographReadingProposal,
}
RULES_SENT_CHECK = "photograph_reading_rules_sent_check"
SERVER_DIR = Path(__file__).resolve().parents[2]
# The two files of the world that write the first files, which keep the
# three kinds they were written with.
WRITERS_OF_THE_FIRST_FILES = ("world/inspections.py", "world/inspection_cases.py")


def _names_in(constraint: Any) -> list[str]:
    """The names a check on `kind` takes, in the order it writes them. The
    check says that `kind` is one of them, and nothing else."""
    assert type(constraint) is models.CheckConstraint
    condition = constraint.condition
    assert isinstance(condition, models.Q)
    assert (condition.connector, condition.negated) == ("AND", False)
    (only,) = condition.children
    assert isinstance(only, tuple)
    lookup, names = only
    assert lookup == "kind__in"
    return list(names)


def _checks_written_by(migration: Any) -> dict[str, Any]:
    """Every check a migration writes, by name: those of the models it
    makes and those it adds."""
    written: dict[str, Any] = {}
    for operation in migration.operations:
        if isinstance(operation, migrations.CreateModel):
            made = operation.options.get("constraints", [])
        elif isinstance(operation, migrations.AddConstraint):
            made = [operation.constraint]
        else:
            made = []
        for constraint in made:
            if isinstance(constraint, models.CheckConstraint):
                assert constraint.name not in written, constraint.name
                written[str(constraint.name)] = constraint
    return written


def _kinds_of(payload: Any, name: str = "kind") -> tuple[Any, ...]:
    """The names a payload takes for a field, in the order it writes
    them."""
    return get_args(payload.model_fields[name].annotation)


def test_every_list_of_the_kinds_is_the_six_in_their_order() -> None:
    """protects=criterion 3 and the piece's first rule: the kinds are
    six, in one order, and every place of the server that writes the
    list out writes that list, so that no response, no audit entry, no
    payload, no table and no letter knows fewer kinds than another;
    fails_when=`RULE_KINDS` is anything but lawn, trash_containers,
    vehicles, weeds, mildew, mailbox, in that order; or one of these
    differs from it in a name or in the order: the kinds a response is
    typed with, `RuleKindOut`; the audit's `RuleKind`, and the type of a
    thing's `rule_kind`; the `kind` of the payload of
    `record_inspection_rule`, of `record_inspection_finding`, and of a
    rule line and of a proposal of `log_photograph_reading`; the list the
    third migration writes out and the names inside each of the six
    checks it adds; the names inside each model's check on `kind`; or
    the keys of `ABOUT`; or what a notice says a kind is about is another
    than the words written out here; or the letter's line for a kind
    does not hold them;
    no_claim=the lists are read from the modules and the migration as
    they are loaded, and nothing is called but the letter's function.
    What the database's checks hold is test_six_kinds_tables.py's. The
    kinds a reply of the agent is parsed with go by the version of the
    fixed text, and are not held here.
    """
    assert RULE_KINDS == SIX
    assert (
        kinds.LAWN,
        kinds.TRASH_CONTAINERS,
        kinds.VEHICLES,
        kinds.WEEDS,
        kinds.MILDEW,
        kinds.MAILBOX,
    ) == SIX
    assert len(set(RULE_KINDS)) == 6

    # The readings' responses and the audit's things.
    assert get_args(api.RuleKindOut) == RULE_KINDS
    assert get_args(things.RuleKind) == RULE_KINDS
    (of_a_thing, none) = get_args(things.ThingOut.model_fields["rule_kind"].annotation)
    assert get_args(of_a_thing) == RULE_KINDS and none is type(None)

    # The three payloads.
    assert _kinds_of(record_inspection_rule.RecordInspectionRulePayload) == RULE_KINDS
    assert (
        _kinds_of(record_inspection_finding.RecordInspectionFindingPayload)
        == RULE_KINDS
    )
    assert get_args(log_photograph_reading.RuleKind) == RULE_KINDS
    assert _kinds_of(log_photograph_reading.ReadingRulePayload) == RULE_KINDS
    assert _kinds_of(log_photograph_reading.ReadingProposalPayload) == RULE_KINDS

    # The third migration: the list it writes out, and the names inside
    # each check it adds.
    third = import_module("inspections.migrations.0003_more_kinds")
    assert third.RULE_KINDS == list(RULE_KINDS)
    added = _checks_written_by(third.Migration)
    assert sorted(added) == sorted(
        [*(f"{table}_kind_check" for table in KIND_MODELS), RULES_SENT_CHECK]
    )
    for table in KIND_MODELS:
        assert _names_in(added[f"{table}_kind_check"]) == list(RULE_KINDS), table

    # The models' own checks, which `makemigrations` holds the migrations
    # to.
    for table, model in KIND_MODELS.items():
        assert model._meta.db_table == table
        (check,) = (
            constraint
            for constraint in model._meta.constraints
            if constraint.name == f"{table}_kind_check"
        )
        assert _names_in(check) == list(RULE_KINDS), table

    # What a notice says a kind is about, and the letter's line.
    assert tuple(ABOUT) == RULE_KINDS
    assert ABOUT == WORDS_AFTER_ABOUT
    assert tuple(WORDS_AFTER_ABOUT) == SIX
    for number, kind in enumerate(RULE_KINDS, start=1):
        letter = notice_letter(
            company="Example Management",
            association="Taylor Homeowners Association",
            home=Home(
                label="0042",
                street="961 Ashlee Grove",
                city="Springfield",
                postal_code="32003",
            ),
            number=number,
            kind=kind,
            notice_date=datetime.date(2025, 2, 14),
            cure_by=datetime.date(2025, 2, 28),
            sightings=[
                Seen(day=datetime.date(2025, 2, 12), observation="A made-up sight.")
            ],
            rule=Quoted(
                title="A made-up title",
                number="1",
                heading="A made-up heading",
                body="A made-up rule.",
            ),
        )
        assert letter.split("\n\n")[3] == (
            f"Notice {number} about {WORDS_AFTER_ABOUT[kind]}"
        ), kind


def test_a_reading_holds_six_rule_lines_at_most_since_the_kinds_are_six() -> None:
    """protects=a reading holds at most one rule line for each kind, so
    the most it holds follows the list of the kinds: six, in the model,
    in the third migration and in the payload;
    fails_when=`MAX_RULES_SENT` is anything but 6 or but the number of
    `RULE_KINDS`; the model's check on `rules_sent`, or the one the third
    migration adds, is anything but 0 to 6; or the payload of
    `log_photograph_reading` takes a `rules_sent` above 6 or below 0, or
    more than six rule lines or six proposals;
    no_claim=the bounds are read from the model, the migration and the
    payload's schema; what a call and the database refuse are
    test_six_kinds.py's and test_six_kinds_tables.py's.
    """
    assert MAX_RULES_SENT == 6 == len(RULE_KINDS)
    third = import_module("inspections.migrations.0003_more_kinds")
    (of_the_model,) = (
        constraint
        for constraint in tables.PhotographReading._meta.constraints
        if constraint.name == RULES_SENT_CHECK
    )
    for check in (of_the_model, _checks_written_by(third.Migration)[RULES_SENT_CHECK]):
        assert type(check) is models.CheckConstraint
        condition = check.condition
        assert isinstance(condition, models.Q)
        assert (condition.connector, condition.negated, condition.children) == (
            "AND",
            False,
            [("rules_sent__gte", 0), ("rules_sent__lte", 6)],
        )
    schema = log_photograph_reading.LogPhotographReadingPayload.model_json_schema()
    held = schema["properties"]
    assert (held["rules_sent"]["minimum"], held["rules_sent"]["maximum"]) == (0, 6)
    assert held["rules"]["maxItems"] == 6
    assert held["proposals"]["maxItems"] == 6


def _names(tree: ast.AST) -> set[str]:
    """Every name a syntax tree holds: a name that is read or bound, the
    last part of a dotted name, and what an import brings in, under the
    name it has where it comes from and the name it is given."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                found.add(alias.name.split(".")[-1])
                if alias.asname is not None:
                    found.add(alias.asname)
    return found


def test_what_was_written_with_three_kinds_keeps_three() -> None:
    """protects=criterion 3 and the four things that hold whatever else:
    the two earlier migrations write the three kinds they were written
    with, so that a database built from them is what it was until the
    third runs, and the world's first files are written from a tuple of
    three of their own, so that no line of them changes when the kinds
    are six;
    fails_when=the list the first or the second migration writes out is
    anything but lawn, trash_containers, vehicles; a check on `kind`
    either of them writes names another list, or they write another
    number of such checks than four and two; the second migration's
    check on `rules_sent` is anything but 0 to 3; `FIRST_KINDS` of
    `world/inspections.py` is anything but those three, or is the six;
    or `world/inspections.py` or `world/inspection_cases.py` imports or
    names `RULE_KINDS`, under that name or as a part of a dotted one;
    no_claim=the two files are read on their syntax trees, so that the
    words of a comment cannot trip the check; a list of six built there
    under another name is not found. That the first files are the pinned
    ones is held by the tests of the world.
    """
    loader = MigrationLoader(None)
    first = import_module("inspections.migrations.0001_initial")
    second = import_module("inspections.migrations.0002_readings")
    assert first.RULE_KINDS == list(FIRST_THREE)
    assert second.RULE_KINDS == list(FIRST_THREE)
    of_the_first = _checks_written_by(
        loader.disk_migrations[("inspections", "0001_initial")]
    )
    of_the_second = _checks_written_by(
        loader.disk_migrations[("inspections", "0002_readings")]
    )
    by_migration = {
        "0001_initial": (
            of_the_first,
            ["inspection_rule", "violation", "violation_closing", "inspection_finding"],
        ),
        "0002_readings": (
            of_the_second,
            ["photograph_reading_rule", "photograph_reading_proposal"],
        ),
    }
    for name, (written, held) in by_migration.items():
        on_kind = sorted(check for check in written if check.endswith("_kind_check"))
        # The check that holds a pickup day to trash containers is written
        # as SQL, and is no check of a model.
        assert on_kind == sorted(f"{table}_kind_check" for table in held), name
        for check in on_kind:
            assert _names_in(written[check]) == list(FIRST_THREE), check
    rules_sent = of_the_second[RULES_SENT_CHECK].condition
    assert (rules_sent.connector, rules_sent.negated, rules_sent.children) == (
        "AND",
        False,
        [("rules_sent__gte", 0), ("rules_sent__lte", 3)],
    )

    # The tuple the first files are written with.
    assert first_files.FIRST_KINDS == FIRST_THREE
    assert first_files.FIRST_KINDS == RULE_KINDS[:3]
    assert len(first_files.FIRST_KINDS) == 3 < len(RULE_KINDS)
    for path in WRITERS_OF_THE_FIRST_FILES:
        tree = ast.parse((SERVER_DIR / path).read_text(encoding="utf-8"))
        names = _names(tree)
        assert "RULE_KINDS" not in names, path
        # The file was read: it holds the three kinds' own names.
        assert {"LAWN", "TRASH_CONTAINERS", "VEHICLES"} <= names, path
    assert "FIRST_KINDS" in _names(
        ast.parse((SERVER_DIR / "world/inspections.py").read_text(encoding="utf-8"))
    )

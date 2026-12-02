"""The six kinds of rule in the database itself (criterion 1 of
docs/specs/m4-7-3-three-more-kinds.md, and its section "The migration"):
each of the six tables that hold a kind takes a row of each of the six
kinds and refuses a seventh name, a reading was held against 0 to 6 rule
lines, a home has one open violation of each kind at most, the seven
checks carry the names they had and name exactly the six, in their
order, and the third migration takes those seven checks away, adds them
again and does nothing else.

Checked with rows written by raw SQL, around the commands, as the app
role, as test_tables.py and test_reading_tables.py write theirs; with the
catalog; and with the migrations as Django loads them from the disk.
Every test here is rolled back.

What the commands make of the new kinds is in test_six_kinds.py, and the
lists that write the kinds out are in test_six_kinds_lists.py.
"""

import re
from typing import Any

import pytest
from django.apps import apps
from django.db import IntegrityError, migrations, models, transaction
from django.db.migrations.autodetector import MigrationAutodetector
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.state import ModelState, ProjectState

from actions.tests.world import World
from inspections.tests.raw_rows import (
    Ground,
    insert_closing,
    insert_finding,
    insert_reading_proposal,
    insert_reading_rule,
    insert_violation,
)
from inspections.tests.support import run_sql

# The six kinds, written out here, in their order.
SIX = ("lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox")
# The three the first two migrations wrote.
FIRST_THREE = ("lawn", "trash_containers", "vehicles")
# The six tables that hold a kind, in the order the third migration takes
# them, each with its model's name as a migration writes it.
KIND_TABLES = {
    "inspection_rule": "inspectionrule",
    "violation": "violation",
    "violation_closing": "violationclosing",
    "inspection_finding": "inspectionfinding",
    "photograph_reading_rule": "photographreadingrule",
    "photograph_reading_proposal": "photographreadingproposal",
}
# The check on how many rule lines a reading was held against.
RULES_SENT_CHECK = "photograph_reading_rules_sent_check"
# The seven checks the third migration writes again: (table, check).
SEVEN = (
    *((table, f"{table}_kind_check") for table in KIND_TABLES),
    ("photograph_reading", RULES_SENT_CHECK),
)
# Names that are no kind: a made-up one, near misses of the three new
# names in case, in number and in white space, a kind's words in the place
# of its name, a near miss of an older name, and no name at all.
NO_KINDS = (
    "fences",
    "Weeds",
    "WEEDS",
    "weed",
    " weeds",
    "Mildew",
    "mildews",
    "mildew ",
    "mailboxes",
    "Mailbox",
    "mail_box",
    "the mailbox",
    "Lawn",
    "",
)
# The key that gives a home one violation of a kind for each closing it can
# follow, and one that follows none; and the reference that holds a
# violation to a closing of its own home and kind.
ONE_FOR_A_CLOSING = "violation_unit_kind_previous_closing_uniq"
A_CLOSING_OF_ITS_OWN = "violation_previous_closing_unit_kind_fk"
# The three migrations of the app, as Django names them.
FIRST = ("inspections", "0001_initial")
SECOND = ("inspections", "0002_readings")
THIRD = ("inspections", "0003_more_kinds")


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _refused(constraint: str, insert_row: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_row(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


def _ground(world: World) -> Ground:
    """The fixture's first association, its one home and its declaration,
    with one rule line for the lawn and one round."""
    company = world.company
    return Ground(
        company.id, world.association_id, company.unit_ids[0], company.document_id
    )


def _kinds_held(table: str) -> list[str]:
    """The kinds the company's rows of a table hold, each once, in the
    order of the six. A kind that is none of the six fails here."""
    held = {kind for (kind,) in run_sql(f"SELECT DISTINCT kind FROM {table}")}
    assert held <= set(SIX), (table, held)
    return [kind for kind in SIX if kind in held]


# --- Rows (criterion 1) -----------------------------------------------------------


@pytest.mark.django_db
def test_each_table_takes_the_six_kinds_and_refuses_a_seventh(world: World) -> None:
    """protects=criterion 1: a rule line, a violation, its closing, a
    finding, a rule line a reading was held against and a finding a
    reading led to can each be of any of the six kinds, weeds, mildew and
    the mailbox among them, and of no other, whoever writes the row;
    fails_when=one of the six tables refuses a row of one of the six
    kinds, as when the third migration leaves that table's check out or
    its list lacks a name; or takes a row whose kind is a seventh name, a
    made-up one, a near miss of a new name in case, in number or in white
    space, a kind's words in the place of its name, or no name; or
    refuses such a row by anything but the table's own check on `kind`;
    no_claim=rows written by raw SQL as the app role, each differing from
    one that is taken in its kind alone; the owner role is held to the
    same checks by PostgreSQL and is not tried. A rule line of trash
    containers holds a pickup day, as its own check asks, and a closing
    and a finding carry their violation's kind, as their references ask.
    """
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    ground = _ground(world)
    company_id, association_id = ground.company_id, ground.association_id

    for kind in SIX:
        home = ground.home()
        violation = insert_violation(company_id, association_id, home, kind=kind)
        made = {
            "inspection_rule": ground.row(
                "inspection_rule",
                kind=kind,
                pickup_weekday=3 if kind == "trash_containers" else None,
            ),
            "violation": violation,
            "violation_closing": insert_closing(company_id, violation, home, kind=kind),
            "inspection_finding": insert_finding(
                company_id,
                ground.row("inspection_photograph"),
                ground.rule_id,
                violation,
                kind=kind,
            ),
            "photograph_reading_rule": ground.row("photograph_reading_rule", kind=kind),
            "photograph_reading_proposal": ground.row(
                "photograph_reading_proposal", kind=kind
            ),
        }
        assert set(made) == set(KIND_TABLES)
        # Each row is stored, under the kind it was written with.
        for table, row_id in made.items():
            assert run_sql(f"SELECT kind FROM {table} WHERE id = %s", [row_id]) == [
                (kind,)
            ], (table, kind)
    for table in KIND_TABLES:
        assert _kinds_held(table) == list(SIX), table

    # A seventh name, in each of the six tables: the table's own check.
    before = {table: run_sql(f"SELECT count(*) FROM {table}") for table in KIND_TABLES}
    for value in NO_KINDS:
        assert value not in SIX
        for table in KIND_TABLES:
            _refused(f"{table}_kind_check", ground.row, table, kind=value)
    assert len(NO_KINDS) == len(set(NO_KINDS)) == 14
    # Nothing that was refused is stored.
    for table in KIND_TABLES:
        assert run_sql(f"SELECT count(*) FROM {table}") == before[table], table
        assert _kinds_held(table) == list(SIX), table
    assert len(KIND_TABLES) == 6


@pytest.mark.django_db
def test_a_reading_was_held_against_six_rule_lines_at_most(world: World) -> None:
    """protects=criterion 1: a reading holds at most one rule line for
    each kind, so it was held against 0 to 6 of them, in the database and
    not only in a payload;
    fails_when=`photograph_reading` refuses `rules_sent` of 0 to 6, as
    when the third migration leaves the check at 3 or writes 5; takes -1,
    7, 8 or 30; refuses one of those by anything but the check on
    `rules_sent`; a reading cannot hold a row of
    `photograph_reading_rule` or of `photograph_reading_proposal` for
    each of the six kinds; or it takes a seventh row of either, of a kind
    it holds already or of a seventh name;
    no_claim=rows written by raw SQL as the app role. The database does
    not hold `rules_sent` to the rows of `photograph_reading_rule`: the
    command does, and test_six_kinds.py holds it there.
    """
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    ground = _ground(world)
    company_id, rule_id = ground.company_id, ground.rule_id
    reading = "photograph_reading"

    for count in (-1, 7, 8, 30):
        _refused(RULES_SENT_CHECK, ground.row, reading, rules_sent=count)
    for count in (0, 1, 2, 3, 4, 5, 6):
        row_id = ground.row(reading, rules_sent=count)
        assert run_sql(
            "SELECT rules_sent FROM photograph_reading WHERE id = %s", [row_id]
        ) == [(count,)]

    # One reading that was held against six rule lines, one of each kind,
    # and led to a finding of each. A seventh row has no kind left: the
    # key takes one row for a kind, and the check no seventh name.
    reading_id = ground.row(reading, rules_sent=6)
    for kind in SIX:
        insert_reading_rule(company_id, reading_id, rule_id, kind=kind)
        insert_reading_proposal(company_id, reading_id, ground.proposal(), kind=kind)
    for kind in SIX:
        _refused(
            "photograph_reading_rule_reading_kind_uniq",
            insert_reading_rule,
            company_id,
            reading_id,
            rule_id,
            kind=kind,
        )
        _refused(
            "photograph_reading_proposal_reading_kind_uniq",
            insert_reading_proposal,
            company_id,
            reading_id,
            ground.proposal(),
            kind=kind,
        )
    _refused(
        "photograph_reading_rule_kind_check",
        insert_reading_rule,
        company_id,
        reading_id,
        rule_id,
        kind="fences",
    )
    _refused(
        "photograph_reading_proposal_kind_check",
        insert_reading_proposal,
        company_id,
        reading_id,
        ground.proposal(),
        kind="fences",
    )
    for table in ("photograph_reading_rule", "photograph_reading_proposal"):
        held = [
            kind
            for (kind,) in run_sql(
                f"SELECT kind FROM {table} WHERE reading_id = %s", [reading_id]
            )
        ]
        assert sorted(held, key=SIX.index) == list(SIX), table


@pytest.mark.django_db
def test_a_home_has_one_open_violation_of_each_of_the_six_kinds(world: World) -> None:
    """protects=criterion 2 and inspection rule 7, for the six kinds: a
    home has at most one violation of a kind that is not closed, held by
    the database whoever writes the row, for weeds, mildew and the
    mailbox as for the first three;
    fails_when=a home cannot hold an open violation of each of the six
    kinds at once; while one of a kind is open the database takes a
    second of that home and kind that names no closing, or refuses it by
    anything but the key on a home, a kind and the closing before; once
    each is closed, a second that names no closing is taken, one that
    names the closing of another kind is taken or is refused by anything
    but the reference to a closing of the same home and kind, the one
    that names its own kind's closing is refused, or a second that names
    that closing is taken;
    no_claim=one home, one transaction, rows written by raw SQL one
    statement at a time; two transactions at once are
    test_two_violations.py's, for the lawn.
    """
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    ground = _ground(world)
    company_id, home = ground.company_id, ground.home()
    scope = (company_id, ground.association_id, home)

    def open_ones() -> dict[str, int]:
        """How many violations of the home that are not closed each kind
        has: worked out here, from the two tables."""
        return dict(
            run_sql(
                "SELECT v.kind, count(*) FROM violation v WHERE v.unit_id = %s "
                "AND NOT EXISTS (SELECT 1 FROM violation_closing c "
                "WHERE c.violation_id = v.id) GROUP BY v.kind",
                [home],
            )
        )

    # One of each kind, all open at once, and no second of any.
    first = {kind: insert_violation(*scope, kind=kind) for kind in SIX}
    assert open_ones() == dict.fromkeys(SIX, 1)
    for kind in SIX:
        _refused(ONE_FOR_A_CLOSING, insert_violation, *scope, kind=kind)

    # Each is closed. The one that follows names its own kind's closing,
    # and no other.
    closings = {
        kind: insert_closing(company_id, first[kind], home, kind=kind) for kind in SIX
    }
    assert open_ones() == {}
    for place, kind in enumerate(SIX):
        another = SIX[(place + 1) % len(SIX)]
        _refused(ONE_FOR_A_CLOSING, insert_violation, *scope, kind=kind)
        _refused(
            A_CLOSING_OF_ITS_OWN,
            insert_violation,
            *scope,
            kind=kind,
            previous_closing_id=closings[another],
        )
        insert_violation(*scope, kind=kind, previous_closing_id=closings[kind])
        _refused(
            ONE_FOR_A_CLOSING,
            insert_violation,
            *scope,
            kind=kind,
            previous_closing_id=closings[kind],
        )
    assert open_ones() == dict.fromkeys(SIX, 1)


# --- The catalog (criterion 1) ----------------------------------------------------


def _array_of(names: tuple[str, ...]) -> str:
    """A list of names as PostgreSQL writes one out in a check."""
    return ", ".join(f"'{name}'::text" for name in names)


@pytest.mark.django_db
def test_the_seven_checks_carry_their_names_and_name_the_six_in_order() -> None:
    """protects=criterion 1 and the section "The migration": the six
    checks on `kind` and the check on `rules_sent` stand under the names
    they had, each on its own table, and each says exactly what the third
    migration writes: the six names in their order, and 0 to 6;
    fails_when=one of the seven is missing, stands on another table, is
    not a check or is not validated; the condition of a check on `kind`
    is anything but that `kind` is one of the six names, in the order
    lawn, trash_containers, vehicles, weeds, mildew, mailbox, as when a
    name is left out, a seventh is added or two stand in each other's
    place; the condition on `rules_sent` is anything but 0 to 6; or one
    of the seven tables holds a second check that reads `kind` alone or
    `rules_sent`, as when a check was added under a new name and the old
    one left;
    no_claim=the catalog is read: each condition as `pg_get_constraintdef`
    writes it out, which is PostgreSQL 18's wording. What a check
    refuses is the two tests above. The other checks, the keys, the
    references, the triggers and the indexes of the fifteen tables are
    held by test_tables.py, whose lists this piece does not change.
    """
    names = [name for _, name in SEVEN]
    assert len(names) == len(set(names)) == 7
    found = run_sql(
        "SELECT conrelid::regclass::text, conname, contype::text, convalidated, "
        "pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = ANY(%s)",
        [names],
    )
    kind_condition = f"CHECK ((kind = ANY (ARRAY[{_array_of(SIX)}])))"
    assert sorted(found) == sorted(
        [
            *(
                (table, f"{table}_kind_check", "c", True, kind_condition)
                for table in KIND_TABLES
            ),
            (
                "photograph_reading",
                RULES_SENT_CHECK,
                "c",
                True,
                "CHECK (((rules_sent >= 0) AND (rules_sent <= 6)))",
            ),
        ]
    )
    # The six names, read out of each condition, in their order.
    for table, name, _, _, definition in found:
        if name != RULES_SENT_CHECK:
            assert re.findall(r"'([^']*)'::text", definition) == list(SIX), table

    # No other check of the seven tables reads `kind` alone or
    # `rules_sent`: every check of each, with the columns it reads.
    columns = (
        "(SELECT array_agg(a.attname::text ORDER BY a.attname) "
        "FROM unnest(c.conkey) AS k(attnum) "
        "JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = k.attnum)"
    )
    reads: dict[tuple[str, ...], list[tuple[str, str]]] = {}
    for table, name, read in run_sql(
        f"SELECT c.conrelid::regclass::text, c.conname, {columns} "
        "FROM pg_constraint c WHERE c.contype = 'c' "
        "AND c.conrelid::regclass::text = ANY(%s)",
        [[table for table, _ in SEVEN]],
    ):
        reads.setdefault(tuple(read), []).append((table, name))
    assert sorted(reads[("kind",)]) == sorted(SEVEN[:6])
    assert reads[("rules_sent",)] == [SEVEN[6]]


# --- The migration (the section "The migration") ----------------------------------


def _kind_in(names: tuple[str, ...]) -> tuple[str, bool, list[Any]]:
    """A check on `kind` as `_condition` gives one: that `kind` is one of
    these names, in this order, and nothing else."""
    return ("AND", False, [("kind__in", list(names))])


def _from_0_to(most: int) -> tuple[str, bool, list[Any]]:
    """The check on `rules_sent` as `_condition` gives it: 0 to `most`."""
    return ("AND", False, [("rules_sent__gte", 0), ("rules_sent__lte", most)])


def _shape(part: Any) -> Any:
    """A condition, or a part of one, written out: for a `Q`, how its
    parts are joined, whether it is negated, and its parts; for a lookup,
    its name and its value. Names are a list, whatever the code wrote
    them as, a tuple or a list; a value that is no plain one is written
    as its text."""
    if isinstance(part, models.Q):
        return (
            part.connector,
            part.negated,
            [_shape(child) for child in part.children],
        )
    lookup, value = part
    if isinstance(value, (tuple, list)):
        return (lookup, list(value))
    if value is None or isinstance(value, (str, int, bool)):
        return (lookup, value)
    return (lookup, repr(value))


def _condition(constraint: Any) -> Any:
    """A check's condition as Django holds it, written out by `_shape`."""
    assert type(constraint) is models.CheckConstraint
    assert isinstance(constraint.condition, models.Q)
    return _shape(constraint.condition)


def test_the_third_migration_takes_seven_checks_away_and_adds_them_again() -> None:
    """protects=the section "The migration": the third migration takes
    the six checks on `kind` away and adds them again with the six names,
    under their names as they are, does the same for the check on
    `rules_sent` with 6 in the place of 3, and does nothing else: it adds
    no table, no column, no trigger and no index, runs no SQL and no code
    of its own, and so changes no row;
    fails_when=the migration holds an operation that is neither
    `RemoveConstraint` nor `AddConstraint`; its fourteen operations are
    not, for each of the seven checks in the order written out here, the
    check taken away and then added under the same name on the same
    model, as when a table's check is left out or added under a new
    name; a check on `kind` it adds names anything but the six in their
    order; the check on `rules_sent` it adds is anything but 0 to 6; it
    stands on anything but the second migration; or the app has another
    migration than the three;
    no_claim=the migration is read as Django loads it from the disk, and
    none of it is run: what the database holds after it is the tests
    above. That taking a check away and adding it again leaves every row
    as it was is PostgreSQL's.
    """
    loader = MigrationLoader(None)
    assert sorted(key for key in loader.disk_migrations if key[0] == "inspections") == [
        FIRST,
        SECOND,
        THIRD,
    ]
    migration = loader.disk_migrations[THIRD]
    assert list(migration.dependencies) == [SECOND]
    assert migration.initial is None and migration.atomic is True
    assert (list(migration.run_before), list(migration.replaces)) == ([], [])

    # Two kinds of operation and no other: no model is made, renamed or
    # deleted, no field is added, altered or taken away, no index is
    # added, and neither SQL nor code is run.
    written = []
    for operation in migration.operations:
        assert type(operation) in (
            migrations.RemoveConstraint,
            migrations.AddConstraint,
        ), operation
        if isinstance(operation, migrations.AddConstraint):
            name = str(operation.constraint.name)
        else:
            assert isinstance(operation, migrations.RemoveConstraint)
            name = operation.name
        written.append((type(operation).__name__, operation.model_name, name))
    assert written == [
        (action, model, f"{table}_kind_check")
        for table, model in KIND_TABLES.items()
        for action in ("RemoveConstraint", "AddConstraint")
    ] + [
        ("RemoveConstraint", "photographreading", RULES_SENT_CHECK),
        ("AddConstraint", "photographreading", RULES_SENT_CHECK),
    ]
    assert len(written) == 14

    # What each of the seven that are added says.
    added = {
        str(operation.constraint.name): _condition(operation.constraint)
        for operation in migration.operations
        if isinstance(operation, migrations.AddConstraint)
    }
    assert added == {
        **{f"{table}_kind_check": _kind_in(SIX) for table in KIND_TABLES},
        RULES_SENT_CHECK: _from_0_to(6),
    }
    assert len(added) == 7


def _checks_of(state: ModelState) -> dict[str, Any]:
    """The checks of a model as a state of the migrations holds them, by
    name."""
    return {
        str(constraint.name): _condition(constraint)
        for constraint in state.options.get("constraints", [])
        if isinstance(constraint, models.CheckConstraint)
    }


def _but_for_the_checks(state: ModelState) -> tuple[Any, ...]:
    """Everything a state of the migrations holds of a model but its
    checks: its fields as they deconstruct, its options without the
    constraints, its bases, its managers' names, and its constraints that
    are no check, by name."""
    options = {
        name: value for name, value in state.options.items() if name != "constraints"
    }
    others = sorted(
        (str(constraint.name), repr(constraint.deconstruct()))
        for constraint in state.options.get("constraints", [])
        if not isinstance(constraint, models.CheckConstraint)
    )
    fields = [(name, repr(field.deconstruct())) for name, field in state.fields.items()]
    managers = [name for name, _ in state.managers]
    return fields, options, state.bases, managers, others


def test_the_third_migration_changes_the_seven_checks_and_nothing_else() -> None:
    """protects=the section "The migration", by what the three migrations
    come to: after the third, the app's fifteen tables are what they were
    after the second in every field, option, key and check but the seven,
    which name six kinds where they named three and 6 where they said 3;
    and what the three migrations come to is what the models say, so that
    `makemigrations --check --dry-run` finds nothing to make;
    fails_when=the state after the third migration holds a model the
    state after the second does not, or lacks one; a model's fields, its
    options, its keys or a check that is not one of the seven differ
    between the two; one of the seven does not name the three kinds, or
    0 to 3, after the second, or the six kinds in their order, or 0 to 6,
    after the third; or Django's own comparison of the migrations with
    the models finds a change left to make in any app, as when a model's
    check names a kind the migration does not, or names the six in
    another order;
    no_claim=the states are worked out from the migrations on the disk,
    as `makemigrations` works them out, with no database: what the
    catalog holds is the test above. The comparison is of every app, as
    the command's is with no app named. Triggers, grants and policies
    are written by the earlier migrations as SQL and are in no state:
    the third migration runs no SQL, which the test above holds.
    """
    loader = MigrationLoader(None)
    before = loader.project_state(SECOND)
    after = loader.project_state(THIRD)

    def of_the_app(state: ProjectState) -> dict[str, ModelState]:
        return {
            name: model
            for (app, name), model in state.models.items()
            if app == "inspections"
        }

    then, now = of_the_app(before), of_the_app(after)
    assert sorted(then) == sorted(now) and len(now) == 15
    seven_by_model = {
        **{model: f"{table}_kind_check" for table, model in KIND_TABLES.items()},
        "photographreading": RULES_SENT_CHECK,
    }
    assert len(seven_by_model) == 7
    changed = []
    for name in sorted(now):
        assert _but_for_the_checks(then[name]) == _but_for_the_checks(now[name]), name
        earlier, later = _checks_of(then[name]), _checks_of(now[name])
        assert sorted(earlier) == sorted(later), name
        for check in sorted(later):
            if earlier[check] != later[check]:
                changed.append((name, check, earlier[check], later[check]))
    assert sorted(changed, key=repr) == sorted(
        [
            *(
                (model, check, _kind_in(FIRST_THREE), _kind_in(SIX))
                for model, check in seven_by_model.items()
                if check != RULES_SENT_CHECK
            ),
            ("photographreading", RULES_SENT_CHECK, _from_0_to(3), _from_0_to(6)),
        ],
        key=repr,
    )

    # What `makemigrations --check --dry-run` asks, of every app: the
    # migrations on the disk come to what the models say.
    whole = MigrationLoader(None, ignore_no_migrations=True)
    autodetector = MigrationAutodetector(
        whole.project_state(), ProjectState.from_apps(apps)
    )
    assert autodetector.changes(graph=whole.graph) == {}

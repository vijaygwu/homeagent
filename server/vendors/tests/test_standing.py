"""A vendor's standing: the one rule (V2-11), at the end of the calendar
(V2-34), and its condition for a statement, which is the rule.

Every day here is a fixed day: the rule is handed its day and reads no
clock.
"""

import ast
import datetime
import itertools
from pathlib import Path
from uuid import UUID

import pytest

from actions.tests.world import World
from vendors import settings, standing
from vendors.standing import (
    STANDINGS,
    StandingFacts,
    facts_of_rows,
    record_state,
    standing_facts,
    standing_rows,
    tax_form_state,
    vendor_standing,
)
from vendors.tests.support import (
    ENDED,
    NOT_SOON,
    ON,
    SOON,
    new_vendor,
    record_insurance,
    record_license,
    record_tax_form,
    run_sql,
    state_of,
    vendors_in_every_state,
)

FIRST_DAY = datetime.date(1, 1, 1)
LAST_DAY = datetime.date(9999, 12, 31)


def facts(
    form: bool = True,
    insured: datetime.date | None = None,
    licensed: datetime.date | None = None,
) -> StandingFacts:
    return StandingFacts(
        tax_form_on_file=form, insured_through=insured, licensed_through=licensed
    )


# What makes each of the five states that are not good apply on `ON`, as a
# change to facts that are otherwise good, in the order of the rule.
APPLIES: dict[str, tuple[str, datetime.date | None]] = {
    "no_tax_form": ("form", None),
    "insurance_expired": ("insured", ENDED),
    "license_expired": ("licensed", ENDED),
    "insurance_expiring": ("insured", SOON),
    "license_expiring": ("licensed", SOON),
}


def applying(*states: str) -> StandingFacts:
    """Facts that are good but for what makes each of `states` apply."""
    changed = dict(APPLIES[state] for state in states)
    assert len(changed) == len(states), "two states of one fact"
    return StandingFacts(
        tax_form_on_file="form" not in changed,
        insured_through=changed.get("insured"),
        licensed_through=changed.get("licensed"),
    )


def test_each_state_and_their_order() -> None:
    """protects=a vendor's standing follows the one rule, and of two states
    that apply the first of the table is given;
    fails_when=a state is given on the wrong day, a certificate is taken as
    expired on its last day, soon is taken as fewer than thirty days, or
    the order of two states is another;
    no_claim=facts written here; which row stands is held elsewhere.
    """
    assert ON == datetime.date(2026, 12, 15)
    assert (ENDED, SOON, NOT_SOON) == (
        datetime.date(2026, 12, 14),
        datetime.date(2027, 1, 14),
        datetime.date(2027, 1, 15),
    )
    assert settings.SOON_DAYS == 30
    assert STANDINGS == (
        "no_tax_form",
        "insurance_expired",
        "license_expired",
        "insurance_expiring",
        "license_expiring",
        "good",
    )
    # No tax form is `no_tax_form` whatever the days.
    for insured, licensed in itertools.product(
        (None, ENDED, ON, SOON, NOT_SOON), repeat=2
    ):
        assert vendor_standing(facts(False, insured, licensed), ON) == "no_tax_form"
    # A form and cover through the day before is expired; through the day
    # itself it still counts, and expires soon.
    assert vendor_standing(facts(insured=ENDED), ON) == "insurance_expired"
    assert vendor_standing(facts(insured=ON), ON) == "insurance_expiring"
    assert vendor_standing(facts(licensed=ENDED), ON) == "license_expired"
    assert vendor_standing(facts(licensed=ON), ON) == "license_expiring"
    # Thirty days on is soon, and thirty-one is not.
    assert (SOON - ON).days == 30 and (NOT_SOON - ON).days == 31
    assert vendor_standing(facts(insured=SOON), ON) == "insurance_expiring"
    assert vendor_standing(facts(insured=NOT_SOON), ON) == "good"
    assert vendor_standing(facts(licensed=SOON), ON) == "license_expiring"
    assert vendor_standing(facts(licensed=NOT_SOON), ON) == "good"
    # A form and no certificate and no license is in good standing.
    assert vendor_standing(facts(), ON) == "good"
    assert vendor_standing(facts(insured=NOT_SOON, licensed=NOT_SOON), ON) == "good"

    # Each of the five alone, and every pair of them: the first of the
    # table is the one given.
    order = list(APPLIES)
    assert order == list(STANDINGS[:5])
    for state in order:
        assert vendor_standing(applying(state), ON) == state
    pairs = list(itertools.combinations(order, 2))
    assert len(pairs) == 10
    tried = 0
    for first, second in pairs:
        if APPLIES[first][0] == APPLIES[second][0]:
            # The two are of one fact, cover or a license. One day is
            # either before `on` or within thirty days of it and never
            # both, so no facts make both apply: a day before `on` gives
            # the expired one, which is the earlier of the table.
            assert (first, second) in (
                ("insurance_expired", "insurance_expiring"),
                ("license_expired", "license_expiring"),
            )
            continue
        assert vendor_standing(applying(first, second), ON) == first, (first, second)
        tried += 1
    assert tried == 8
    # All five at once, as far as facts can hold them: the first.
    assert vendor_standing(facts(False, ENDED, ENDED), ON) == "no_tax_form"
    assert vendor_standing(facts(True, ENDED, ENDED), ON) == "insurance_expired"
    assert vendor_standing(facts(True, SOON, ENDED), ON) == "license_expired"
    assert vendor_standing(facts(True, SOON, SOON), ON) == "insurance_expiring"

    # A row that stands: expired, expiring and in force on the same days;
    # one that does not stand is replaced, whatever its day.
    assert record_state(ENDED, True, ON) == "expired"
    assert record_state(ON, True, ON) == "expiring"
    assert record_state(SOON, True, ON) == "expiring"
    assert record_state(NOT_SOON, True, ON) == "in_force"
    for day in (ENDED, ON, SOON, NOT_SOON, LAST_DAY, FIRST_DAY):
        assert record_state(day, False, ON) == "replaced"
    assert tax_form_state(True) == "on_file"
    assert tax_form_state(False) == "replaced"


def test_the_days_that_count_as_soon_are_read_when_asked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=the days that count as soon are a setting, which the rule
    reads each time it is asked, in Python and in the condition for a
    statement;
    fails_when=the rule or the condition keeps the number it was first
    read with, or writes thirty itself;
    no_claim=the setting is put in place by the test, with 45.
    """
    monkeypatch.setattr(settings, "SOON_DAYS", 45)
    forty_five = datetime.date(2027, 1, 29)
    assert (forty_five - ON).days == 45
    assert vendor_standing(facts(insured=forty_five), ON) == "insurance_expiring"
    assert record_state(forty_five, True, ON) == "expiring"
    assert (
        vendor_standing(facts(licensed=forty_five + datetime.timedelta(days=1)), ON)
        == "good"
    )
    assert "<= 45" in standing.not_good_sql()
    assert "<= 30" not in standing.not_good_sql()


def test_the_rule_answers_at_the_end_of_the_calendar() -> None:
    """protects=the rule answers for every day a date can hold;
    fails_when=days are added to a day, which the last day cannot take, so
    that the rule raises;
    no_claim=the rule in Python; the readings' half is in
    ledger/tests/test_vendor_standing_api.py.
    """
    assert vendor_standing(facts(insured=LAST_DAY), LAST_DAY) == "insurance_expiring"
    assert vendor_standing(facts(licensed=LAST_DAY), LAST_DAY) == "license_expiring"
    assert vendor_standing(facts(insured=LAST_DAY), datetime.date(9999, 11, 30)) == (
        "good"
    )
    assert vendor_standing(facts(insured=LAST_DAY), FIRST_DAY) == "good"
    assert vendor_standing(facts(insured=FIRST_DAY), LAST_DAY) == "insurance_expired"
    assert vendor_standing(facts(licensed=FIRST_DAY), FIRST_DAY) == "license_expiring"
    assert vendor_standing(facts(False), LAST_DAY) == "no_tax_form"
    assert vendor_standing(facts(), LAST_DAY) == "good"
    assert record_state(LAST_DAY, True, LAST_DAY) == "expiring"
    assert record_state(LAST_DAY, True, datetime.date(9999, 12, 1)) == "expiring"
    assert record_state(LAST_DAY, True, datetime.date(9999, 11, 30)) == "in_force"
    assert record_state(LAST_DAY, True, FIRST_DAY) == "in_force"
    assert record_state(FIRST_DAY, True, LAST_DAY) == "expired"
    assert record_state(LAST_DAY, False, LAST_DAY) == "replaced"


def test_which_row_stands_is_the_row_recorded_last() -> None:
    """protects=of the rows of one group the one with the greatest id
    stands, whatever the days, and a vendor's facts are those of the rows
    that stand, the earliest of them where there are two groups;
    fails_when=the row with the later day stands, the order the rows come
    in decides, or a row that does not stand is counted;
    no_claim=ids and days written here; the statement's own way of
    choosing the row is held by `test_the_condition_is_the_rule`.
    """
    first, second, third, fourth = (UUID(int=number) for number in (1, 2, 3, 4))
    assert standing_rows([(first, "a"), (second, "a"), (third, "b")]) == {
        "a": second,
        "b": third,
    }
    assert standing_rows([(second, "a"), (first, "a")]) == {"a": second}
    assert standing_rows([]) == {}
    early, late = datetime.date(2026, 1, 1), datetime.date(2031, 1, 1)
    # The newer row stands, with the later day and with the earlier one.
    assert facts_of_rows(
        1,
        [(first, "general_liability", early), (second, "general_liability", late)],
        [],
    ) == facts(insured=late)
    assert facts_of_rows(
        1,
        [(first, "general_liability", late), (second, "general_liability", early)],
        [],
    ) == facts(insured=early)
    # Whatever order the rows come in.
    assert facts_of_rows(
        1,
        [(second, "general_liability", early), (first, "general_liability", late)],
        [],
    ) == facts(insured=early)
    # Two kinds of cover, and two license numbers: the earliest of the rows
    # that stand.
    assert facts_of_rows(
        0,
        [
            (first, "general_liability", early),
            (second, "general_liability", late),
            (third, "workers_compensation", late),
            (fourth, "workers_compensation", early),
        ],
        [(first, "DEMO-LIC-000001", late), (second, "DEMO-LIC-000002", early)],
    ) == facts(False, insured=early, licensed=early)
    assert facts_of_rows(3, [], []) == facts()
    assert facts_of_rows(0, [], []) == facts(False)


@pytest.mark.django_db
def test_the_condition_is_the_rule(world: World) -> None:
    """protects=the condition a statement keeps the vendors that need
    attention by is `vendor_standing`, and the facts a statement reads are
    those of the rows that stand;
    fails_when=the condition and the rule differ for a vendor in any state,
    on any of the days around the edges, or the facts are read from a row
    that does not stand;
    no_claim=the fixture's vendor and nine vendors made by commands.
    """
    admin = world.admin
    vendors = vendors_in_every_state(admin)
    assert {state_of(label) for label in vendors} == set(STANDINGS)
    by_id = {vendor_id: label for label, vendor_id in vendors.items()}
    every = [world.company.vendor_id, *vendors.values()]
    found = standing_facts(every)
    assert set(found) == set(every)
    # One statement, whatever the number of vendors, and none for none.
    assert standing_facts([]) == {}
    assert standing_facts([UUID(int=7)]) == {}
    for label, vendor_id in vendors.items():
        assert vendor_standing(found[vendor_id], ON) == state_of(label), label
    # The fixture's vendor: a form, and cover and a license through
    # 2025-12-31.
    end = datetime.date(2025, 12, 31)
    assert found[world.company.vendor_id] == facts(insured=end, licensed=end)

    def not_good(on: datetime.date) -> set[UUID]:
        rows = run_sql(
            "SELECT v.id FROM vendor v"
            f"{standing.FACTS_JOIN_SQL}{standing.ASKED_JOIN_SQL}"
            f"WHERE {standing.not_good_sql()}",
            [on],
        )
        return {row[0] for row in rows}

    days = [
        FIRST_DAY,
        datetime.date(2025, 11, 30),
        datetime.date(2025, 12, 1),
        datetime.date(2025, 12, 31),
        datetime.date(2026, 1, 1),
        datetime.date(2026, 11, 13),
        datetime.date(2026, 11, 14),
        datetime.date(2026, 11, 15),
        ENDED,
        ON,
        datetime.date(2026, 12, 16),
        SOON,
        NOT_SOON,
        datetime.date(2027, 1, 16),
        LAST_DAY,
    ]
    states_seen = set()
    for on in days:
        expected = {
            vendor_id
            for vendor_id in every
            if vendor_standing(found[vendor_id], on) != "good"
        }
        assert not_good(on) == expected, (on, [by_id.get(v) for v in expected])
        states_seen |= {vendor_standing(found[vendor_id], on) for vendor_id in every}
    assert states_seen == set(STANDINGS)
    # On the stated day: every vendor but the two that are good.
    assert not_good(ON) == set(every) - {vendors["good"], vendors["good: renewed"]}

    # A vendor with nothing on file but a form is in neither case of a day,
    # and one with a license under two numbers is licensed through the
    # earlier of the two rows that stand.
    two_numbers = new_vendor(admin)
    record_tax_form(admin, two_numbers)
    record_license(admin, two_numbers, license_number="DEMO-LIC-000001")
    record_license(
        admin, two_numbers, license_number="DEMO-LIC-000002", expires_on=ENDED
    )
    record_license(
        admin, two_numbers, license_number="DEMO-LIC-000002", expires_on=NOT_SOON
    )
    record_insurance(admin, two_numbers)
    assert standing_facts([two_numbers])[two_numbers] == facts(
        insured=datetime.date(2031, 6, 1), licensed=NOT_SOON
    )
    assert two_numbers not in not_good(ON)
    assert two_numbers in not_good(datetime.date(2026, 12, 16))


def test_the_rule_reads_no_clock_and_nothing_of_the_ledger() -> None:
    """protects=a standing is worked out from the records and a day handed
    in, by a module that depends on nothing of the ledger;
    fails_when=vendors/standing.py imports from `ledger`, names
    `date.today`, `datetime.now` or `timezone.now`, or writes
    `CURRENT_DATE`, `now(` or `clock_timestamp` in a statement;
    no_claim=the module is read on its syntax tree; the statements the
    readings send are read in ledger/tests/test_vendor_standing_api.py.
    """
    source = Path(standing.__file__).read_text()
    tree = ast.parse(source)
    modules = []
    names = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules.append(node.module or "")
        elif isinstance(node, ast.Attribute):
            names.append(ast.unparse(node))
    assert modules and all(m.split(".")[0] != "ledger" for m in modules), modules
    for name in names:
        assert not name.endswith((".today", ".now", ".utcnow")), name
    statements = [
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]
    sql = " ".join(
        (
            *statements,
            standing.FACTS_JOIN_SQL,
            standing.ASKED_JOIN_SQL,
            standing.not_good_sql(),
        )
    ).lower()
    for clock in ("current_date", "now(", "clock_timestamp", "current_timestamp"):
        assert clock not in sql, clock

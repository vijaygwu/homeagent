"""The rule sheet's one table (criteria 10, 11 and part of 13 of
docs/specs/m5-1-association-onboarding.md): what a sentence must hold for a
value to pass, on sentences written out here and on every wording the
made-up documents have of each rule.

No test here has a database, and none calls a model.
"""

import ast
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from onboarding import rules
from onboarding.rules import (
    DENIAL_NOT_QUOTED,
    GROUPS,
    READ_ONLY,
    RULES,
    SHEET_RULES,
    VALUE_NOT_QUOTED,
    WRONG_KIND,
    Value,
    kind_fits,
    number_in_words,
    rule_of,
    rules_of,
    same_value,
    sentences_held,
    why_not_held,
)
from world import documents as world_documents

NONE = Value("no_rule")


def cents(number: int) -> Value:
    return Value("cents", number=number)


def percent(number: int) -> Value:
    return Value("percent", number=number)


def days(number: int) -> Value:
    return Value("days", number=number)


def choice(text: str) -> Value:
    return Value("choice", choice=text)


def why(rule: str, value: Value, sentence: str) -> str | None:
    row = rule_of(rule)
    assert row is not None
    return why_not_held(row, value, sentence, sentence)


# --- The table itself ----------------------------------------------------------------


def test_the_table_holds_32_rules_in_five_groups_and_two_more() -> None:
    """protects=the sheet's 32 rules and 34 answers, each in the group the
    spec gives it;
    fails_when=a rule is added, lost, moved to another group or named twice;
    no_claim=nothing is said of what a sentence must hold.
    """
    assert [(group.name, len(rules_of(group.name))) for group in GROUPS] == [
        ("money", 5),
        ("meetings", 7),
        ("pets_and_leasing", 5),
        ("fines_and_approvals", 6),
        ("upkeep", 9),
    ]
    assert len(SHEET_RULES) == 32
    assert [rule.name for rule in READ_ONLY] == ["unit_count", "state"]
    assert len({rule.name for rule in RULES}) == len(RULES) == 34
    assert {rule.name for rule in RULES if rule.may_be_none} == {
        rule.name for rule in rules_of("pets_and_leasing")
    }
    assert {rule.name for rule in RULES} <= set(world_documents.FACT_NAMES)
    assert rule_of("no such rule") is None and rule_of(None) is None


# --- The made-up documents' own wordings ---------------------------------------------

HOMES = (20, 84, 120, 401)
# Every value the made-up world has of each rule, from the tables its
# documents are drawn from.
WORLD_VALUES: dict[str, tuple[Any, ...]] = {
    "assessment_frequency": ("monthly", "quarterly", "annual"),
    "late_fee": world_documents.LATE_FEES,
    "late_fee_grace_days": world_documents.GRACE_DAYS,
    "overdue_interest_percent": world_documents.INTEREST_PERCENTS,
    "special_assessment_board_limit_percent": (
        world_documents.SPECIAL_ASSESSMENT_LIMITS
    ),
    "annual_meeting_month": tuple(range(1, 13)),
    "fiscal_year_start_month": tuple(range(1, 13)),
    "meeting_notice_days": world_documents.MEETING_NOTICE_DAYS,
    "quorum_percent": world_documents.QUORUM_PERCENTS,
    "amendment_vote_percent": world_documents.AMENDMENT_VOTE_PERCENTS,
    "board_size": (3, 5, 7),
    "board_term_years": world_documents.BOARD_TERM_YEARS,
    "pet_limit": world_documents.PET_LIMITS,
    "pet_weight_limit_lbs": world_documents.PET_WEIGHT_LIMITS,
    "rental_cap_percent": world_documents.RENTAL_CAPS,
    "minimum_lease_months": world_documents.MINIMUM_LEASE_MONTHS,
    "short_term_rentals": world_documents.SHORT_TERM_RENTALS,
    "fine_first_cents": world_documents.FIRST_FINES_CENTS,
    "fine_second_cents": (5_000, 10_000, 20_000),
    "fine_later_cents": (10_000, 20_000, 40_000),
    "hearing_notice_days": world_documents.HEARING_NOTICE_DAYS,
    "architectural_response_days": world_documents.ARCHITECTURAL_RESPONSE_DAYS,
    "architectural_no_response": world_documents.ARCHITECTURAL_NO_RESPONSE,
    **{
        f"maintenance_{part}": world_documents.MAINTAINERS
        for part in world_documents.MAINTENANCE_PARTS
    },
    "unit_count": HOMES,
    "state": tuple(world_documents.STATE_NAMES),
}
# What stands in the place of every other fact of a wording.
FILLED = {
    "name": "Made-Up Commons",
    "city": "Madeup City",
    "state": "Texas",
    "section": "4.3",
}


def value_of(rule: str, fact: Any) -> Value:
    """A value of the made-up world as the table writes it."""
    if fact is None:
        return NONE
    if isinstance(fact, dict):
        kind = "cents" if fact["kind"] == "flat" else "percent"
        return Value(kind, number=fact.get("cents", fact.get("percent")))
    if isinstance(fact, str):
        return choice(fact)
    row = rule_of(rule)
    assert row is not None
    return Value(row.kinds[0], number=fact)


def clause_of(rule: str, fact: Any) -> str:
    if fact is None:
        return world_documents.no_rule_text(rule)
    return world_documents.fact_text(rule, fact)


def wordings_of(rule: str) -> list[str]:
    """Every wording of the made-up documents that holds the rule's clause,
    an amendment's among them."""
    texts = world_documents.load_wordings()
    held = [one for ones in texts.values() for one in ones if f"{{{rule}}}" in one]
    assert held
    return held


def sentence_with(wording: str, rule: str, fact: Any) -> str:
    """The sentence of a wording that holds the rule's clause, with every
    other clause of it filled in."""
    clause = clause_of(rule, fact)
    others = {
        name: clause_of(name, values[-1])
        for name, values in WORLD_VALUES.items()
        if name != rule and name != "state"
    }
    body = world_documents.render(wording, {**others, **FILLED, rule: clause})
    (sentence,) = (one for one in rules.split_quotation(body) if clause in one)
    return sentence


@pytest.mark.parametrize("rule", [rule.name for rule in RULES])
def test_each_row_passes_every_wording_of_the_made_up_documents(rule: str) -> None:
    """protects=the table takes each sentence the made-up documents state a
    rule in, for each value the world has, and takes no other of the world's
    values from it;
    fails_when=a wording's own value is dropped, or a value that is not in
    the sentence passes, or a sentence with a value passes as no rule;
    no_claim=these are wordings this project wrote. In the sentence that
    lists the three fines each of the three amounts passes for each fine,
    since the table does not say which is which.
    """
    values = WORLD_VALUES[rule]
    for wording in wordings_of(rule):
        for fact in values:
            sentence = sentence_with(wording, rule, fact)
            own = value_of(rule, fact)
            assert why(rule, own, sentence) is None, sentence
            assert sentences_held(rule_of(rule), own, sentence) == (sentence,)  # type: ignore[arg-type]
            for other in values:
                value = value_of(rule, other)
                if value == own or rule.startswith("fine_"):
                    continue
                assert why(rule, value, sentence) is not None, (sentence, value)


def test_no_sentence_on_money_of_the_made_up_documents_is_compound() -> None:
    """protects=the words that make an amount or a percent no plain one stand
    in none of the made-up documents' own sentences on fines, late fees and
    percents;
    fails_when=one of them reads as more than one figure;
    no_claim=nothing is said of a real document.
    """
    for rule in RULES:
        if not {"cents", "percent"} & set(rule.kinds):
            continue
        for wording in wordings_of(rule.name):
            for fact in WORLD_VALUES[rule.name]:
                sentence = sentence_with(wording, rule.name, fact)
                assert not rules._is_compound(sentence), sentence


# --- A number, its unit and its clause -----------------------------------------------


@pytest.mark.parametrize(
    ("rule", "value", "sentence"),
    [
        ("late_fee_grace_days", days(45), "A grace period of forty-five (45) days."),
        ("late_fee_grace_days", days(45), "A grace period of forty-five days."),
        ("late_fee_grace_days", days(15), "There is a 15-day grace period."),
        ("meeting_notice_days", days(30), "A 30-day notice is given."),
        ("meeting_notice_days", days(10), "Notice is given 10 calendar days before."),
        ("meeting_notice_days", days(10), "TEN (10) DAYS' notice is given."),
        ("meeting_notice_days", days(120), "One hundred and twenty days before it."),
        ("board_term_years", Value("years", number=2), "Each serves a two-year term."),
        ("board_term_years", Value("years", number=1), "A term of one (1) year."),
        ("board_size", Value("count", number=5), "The Board has five (5) directors."),
        ("board_size", Value("count", number=7), "Seven persons make up the Board."),
        ("unit_count", Value("count", number=1204), "There are 1,204 lots."),
        ("unit_count", Value("count", number=84), "It has eighty-four (84) units."),
        ("late_fee", cents(125_000), "A late fee of $1,250.00 is added."),
        ("late_fee", cents(2_500), "Twenty-five dollars ($25.00) is added."),
        ("late_fee", cents(2_500), "A late fee of $25 is added."),
        ("late_fee", percent(5), "A late fee of 5% of the overdue amount."),
        ("late_fee", cents(0), "No late fee is charged."),
        ("overdue_interest_percent", percent(0), "It bears no interest."),
        ("overdue_interest_percent", percent(12), "Interest at 12 percent per annum."),
        ("quorum_percent", percent(67), "Two-thirds of the owners are a quorum."),
        ("quorum_percent", percent(75), "Three quarters of the votes."),
        ("amendment_vote_percent", percent(51), "It takes a majority of all owners."),
        ("minimum_lease_months", Value("months", number=12), "A term of one year."),
        ("minimum_lease_months", Value("months", number=6), "A six-month lease."),
        ("pet_weight_limit_lbs", Value("pounds", number=25), "No dog over 25 lbs."),
        ("pet_weight_limit_lbs", Value("pounds", number=25), "A 25-pound limit."),
        ("pet_limit", Value("count", number=2), "No more than two (2) dogs or cats."),
        (
            "meeting_notice_days",
            days(10),
            "At least 10 days and not more than 60 days before it.",
        ),
        ("annual_meeting_month", Value("month", number=5), "It is held in May."),
        ("annual_meeting_month", Value("month", number=5), "HELD EACH MAY."),
        ("state", choice("TX"), "The land lies in Travis County, Texas."),
        ("state", choice("WV"), "The land lies in West Virginia."),
        ("state", choice("IN"), "The land lies in Muncie, IN."),
        ("assessment_frequency", choice("quarterly"), "It is due each quarter."),
        ("assessment_frequency", choice("annual"), "It is due yearly."),
    ],
)
def test_a_value_its_sentence_holds_passes(
    rule: str, value: Value, sentence: str
) -> None:
    """protects=a number in figures, in words or in both passes with the unit
    that stands next to it, and so do the other words of the table;
    fails_when=one of these plain sentences is dropped;
    no_claim=other wordings can be dropped, and then a person reads them.
    """
    assert why(rule, value, sentence) is None


@pytest.mark.parametrize(
    ("rule", "value", "sentence"),
    [
        # Another unit, or none.
        ("late_fee_grace_days", days(25), "It is $25.00 within 10 days."),
        ("late_fee_grace_days", days(30), "The owner pays within thirty (30)."),
        ("late_fee_grace_days", days(30), "Within thirty (30) of the due date."),
        ("late_fee_grace_days", days(2), "Within 2 weeks, and not in days."),
        ("late_fee", cents(1_000), "It is $25.00 within 10 days."),
        ("late_fee", percent(25), "A late fee of $25.00."),
        ("fine_first_cents", cents(2_500), "A fine of twenty-five for a first one."),
        ("fine_first_cents", cents(2_500), "A fine of 25 for a first violation."),
        ("board_size", Value("count", number=3), "A term of 3 years."),
        ("unit_count", Value("count", number=5), "The Board has 5 directors."),
        ("pet_limit", Value("count", number=40), "No pet over 40 pounds."),
        ("pet_limit", Value("count", number=40), "No pet over 40-lb."),
        ("pet_limit", Value("count", number=10), "Two pets, within 10 days."),
        ("pet_limit", Value("count", number=6), "Under Section 6 a pet is kept."),
        ("pet_weight_limit_lbs", Value("pounds", number=2), "No more than 2 pets."),
        # Business days, and days that are not all counted.
        ("hearing_notice_days", days(10), "Ten (10) business days before it."),
        ("hearing_notice_days", days(10), "Within 10 working days."),
        ("hearing_notice_days", days(10), "Within 10 days (business days)."),
        ("hearing_notice_days", days(10), "Within 10 days, excluding weekends."),
        ("hearing_notice_days", days(10), "10 days, not counting legal holidays."),
        ("hearing_notice_days", days(10), "10 days, Sundays excluded."),
        ("hearing_notice_days", days(10), "It is not 10 days."),
        # Two writings of one number that differ.
        ("late_fee_grace_days", days(30), "Within thirty (45) days."),
        ("late_fee_grace_days", days(45), "Within thirty (45) days."),
        ("late_fee", cents(5_000), "A fee of twenty-five dollars ($50.00)."),
        # Half of a longer number.
        ("meeting_notice_days", days(20), "One hundred and twenty days before."),
        ("late_fee", percent(5), "A late fee of 1.5 percent."),
        ("late_fee", percent(5), "A late fee of 7 1/5 percent."),
        ("late_fee", cents(1_250), "A late fee of $1,250.00."),
        ("late_fee", cents(2), "A late fee of $2.5."),
        # A range, or a choice of two.
        ("meeting_notice_days", days(14), "From 10 to 14 days before it."),
        ("meeting_notice_days", days(14), "Some 10-14 days before it."),
        ("meeting_notice_days", days(60), "Not less than 10 nor more than 60 days."),
        ("late_fee", cents(2_500), "Between $25.00 and $50.00."),
        ("late_fee", cents(5_000), "Between $25.00 and $50.00."),
        ("late_fee", cents(5_000), "A late fee of $25.00 or $50.00."),
        ("board_size", Value("count", number=7), "Three to seven directors."),
        (
            "board_size",
            Value("count", number=7),
            "Not fewer than three nor more than seven directors.",
        ),
        ("pet_limit", Value("count", number=2), "One or two pets are kept."),
        # Another number by the word before it.
        ("quorum_percent", percent(1), "One half of one percent of the owners."),
        ("late_fee_grace_days", days(30), "Twice 30 days."),
        # A name inside another word, or a word that is a name.
        ("annual_meeting_month", Value("month", number=5), "The owners may meet."),
        ("state", choice("VA"), "The land lies in West Virginia."),
        ("state", choice("KS"), "The land lies in Arkansas."),
        ("state", choice("IN"), "The homes in the plat, in Ohio."),
        ("assessment_frequency", choice("annual"), "It is due semi-annually."),
        ("assessment_frequency", choice("monthly"), "It is due bi-monthly."),
        # "No late fee" of some cases only.
        ("late_fee", cents(0), "No late fee is charged until 15 days have passed."),
        ("late_fee", cents(0), "No late fee may exceed $25.00."),
        ("late_fee", cents(0), "If it is paid by then, no late fee is charged."),
        ("overdue_interest_percent", percent(0), "He has no interest in the land."),
        ("overdue_interest_percent", percent(0), "No interest runs before June."),
    ],
)
def test_a_value_its_sentence_does_not_plainly_hold_is_dropped(
    rule: str, value: Value, sentence: str
) -> None:
    """protects=a number is held to its own unit and is never half of a
    range, half of a longer number, a count of business days, or a number
    whose unit was left out;
    fails_when=one of these passes as a plain value;
    no_claim=a sentence that is about another rule can still pass.
    """
    assert why(rule, value, sentence) == VALUE_NOT_QUOTED


@pytest.mark.parametrize(
    "sentence",
    [
        "A late fee of the greater of $25.00 and 5 percent of the overdue amount.",
        "The lesser of $25.00 or 5 percent is added as a late fee.",
        "$25.00 or 5 percent of the overdue amount, whichever is greater.",
        "$25.00 or 5 percent of the overdue amount.",
        "5 percent of the overdue amount, but not less than $25.00.",
        "5 percent of the overdue amount, with a minimum of $25.00.",
        "$25.00 or, if greater, 5 percent of the overdue amount.",
        "$25.00 together with 5 percent of the overdue amount.",
        "$25.00, plus $5.00 per day.",
        "$25.00 and 5 percent, for each day it is late.",
        "$25.00 a day, and 5 percent a month.",
        "$25.00 for each month, or 5 percent each month.",
        "A late fee of $25.00 is added. The greater of it and 5 percent is owed.",
    ],
)
def test_an_amount_worded_as_more_than_one_figure_is_no_plain_one(
    sentence: str,
) -> None:
    """protects=a figure that is one of two, or grows by the day, never reads
    as the plain amount or percent;
    fails_when=$25.00 or 5 percent passes for one of these late fees;
    no_claim=a shape worded in none of these ways can pass.
    """
    assert why("late_fee", cents(2_500), sentence) == VALUE_NOT_QUOTED
    assert why("late_fee", percent(5), sentence) == VALUE_NOT_QUOTED


def test_a_fee_beside_a_rate_of_interest_is_plain() -> None:
    """protects=a sentence that states the late fee and the interest gives
    both, though it holds an amount and a percent;
    fails_when=either is dropped;
    no_claim=nothing says which rule the percent is of.
    """
    sentence = "A late fee of $25.00 is added, and interest runs at 12 percent a year."
    assert why("late_fee", cents(2_500), sentence) is None
    assert why("overdue_interest_percent", percent(12), sentence) is None


def test_a_monthly_rate_is_no_yearly_one() -> None:
    """protects=interest of 1 percent a month is not read as 1 percent;
    fails_when=it passes as a plain percent;
    no_claim=nothing works out the yearly rate.
    """
    for words in ("1 percent a month", "1% per month", "one percent monthly"):
        assert (
            why("overdue_interest_percent", percent(1), f"Interest at {words}.")
            == VALUE_NOT_QUOTED
        )


def test_an_amount_of_one_clause_is_not_lost_to_another_clause() -> None:
    """protects=of a sentence on two fines, the one that is worded with its
    sign passes and the one that is not is dropped;
    fails_when=the first passes or the second is dropped;
    no_claim=nothing says which amount is which fine's.
    """
    sentence = (
        "A fine of twenty-five for a first violation, and a fine of $100.00 for "
        "a second."
    )
    assert why("fine_first_cents", cents(2_500), sentence) == VALUE_NOT_QUOTED
    assert why("fine_second_cents", cents(10_000), sentence) is None


# --- Who looks after what ------------------------------------------------------------

PARTIES = ("association", "owner", "shared")


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        (
            "The Association shall maintain, repair and replace the roofs.",
            {"association"},
        ),
        ("The roofs are maintained by the Association.", {"association"}),
        ("The Association is responsible for the roofs.", {"association"}),
        ("The roofs are maintained by each owner.", {"owner"}),
        ("Each owner must repair the roof.", {"owner"}),
        ("The owner of the home shall keep the roof in repair.", {"owner"}),
        ("Owners are responsible for their roofs.", {"owner"}),
        (
            (
                "The Association shall replace the roofs, and each owner shall "
                "repair their gutters."
            ),
            {"association", "owner", "shared"},
        ),
        ("The Association shall not maintain the roofs.", set()),
        ("The roofs are not maintained by the Association.", set()),
        ("The roofs shall not be repaired or replaced by the Association.", set()),
        ("The Association is not responsible for the roofs.", set()),
        ("The owner, and not the Association, shall maintain the roof.", set()),
        ("The roofs are looked after by the Owners Association.", set()),
        (
            "Roofs used by the owners are maintained by the Association.",
            {"association"},
        ),
        ("Roofs are an Association responsibility.", set()),
    ],
)
def test_who_looks_after_what(sentence: str, passes: set[str]) -> None:
    """protects=a duty is the party's whose words stand with it, and nobody's
    where the sentence denies it;
    fails_when=a denied duty passes, or a plain one is dropped or passes for
    the other party;
    no_claim=where both parties stand, which part is whose is for the person.
    """
    held = {
        party
        for party in PARTIES
        if why("maintenance_roofs", choice(party), sentence) is None
    }
    assert held == passes


# --- Short-term rentals --------------------------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "says"),
    [
        ("Short-term rentals are permitted and are not subject to approval.", "a"),
        ("Short-term rentals, including stays booked online, are prohibited.", "p"),
        ("In any home, short-term rentals, of any kind, are prohibited.", "p"),
        ("Short-term rentals are permitted in winter and prohibited in summer.", ""),
        ("No short-term rentals are allowed.", "p"),
        ("No such short-term rentals are allowed.", "p"),
        ("Short-term rentals are never permitted.", "p"),
        ("Short-term leasing is not allowed.", "p"),
        ("Short-term rentals aren't allowed.", "p"),
        ("Short-term rentals shall not, for any reason, be permitted.", "p"),
        ("Short-term rentals are not prohibited.", ""),
        ("This Declaration prohibits short-term rentals.", "p"),
        ("This Declaration allows short-term rentals.", "a"),
        ("Short-term rentals are allowed, but prohibited in summer.", ""),
        ("Short-term rentals are allowed. They are few.", "a"),
        ("Short-term rentals are allowed. Short-term leases are prohibited.", ""),
        ("This Declaration sets the shortest term of a lease at 6 months.", ""),
        ("Pets are allowed.", ""),
    ],
)
def test_what_a_sentence_says_of_short_term_rentals(sentence: str, says: str) -> None:
    """protects=the short-term rule as the spec words it, with its examples;
    fails_when=a denied "allowed" passes as allowed, "not prohibited" passes
    as either, or a sentence that says both passes at all;
    no_claim=a condition, as "with the Board's approval", is not looked for.
    """
    rule = "short_term_rentals"
    assert (why(rule, choice("allowed"), sentence) is None) == (says == "a")
    assert (why(rule, choice("prohibited"), sentence) is None) == (says == "p")


# --- No rule -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rule", "sentence"),
    [
        ("pet_limit", "The number of pets kept in a home is not limited."),
        ("pet_limit", "There is no limit on how many pets a home has."),
        ("pet_weight_limit_lbs", "No restrictions are placed on a pet's weight."),
        ("short_term_rentals", "Short-term rentals are subject to no restriction."),
        ("rental_cap_percent", "The share of the homes leased is not restricted."),
        ("rental_cap_percent", "It sets no rule on the homes that may be leased."),
        ("minimum_lease_months", "There is no limit on the length of a lease."),
        (
            "pet_weight_limit_lbs",
            "No home keeps more than 2 pets, and no rule is set on their weight.",
        ),
    ],
)
def test_a_sentence_that_sets_no_rule_passes_as_none(rule: str, sentence: str) -> None:
    """protects="No rule is set" is said where a sentence says so of the
    rule's own subject;
    fails_when=one of these is dropped;
    no_claim=other words of denial are not known.
    """
    assert why(rule, NONE, sentence) is None


@pytest.mark.parametrize(
    ("rule", "sentence"),
    [
        ("pet_limit", "Pets, including but not limited to dogs, number of pets two."),
        ("pet_limit", "The number of pets is two, including but not limited to dogs."),
        ("pet_limit", "The number of pets kept in a home is two."),
        ("pet_limit", "The number of pets, not limited to dogs, is two."),
        ("pet_limit", "A number of pets including but not limited to dogs is kept."),
        ("pet_limit", "There is no limit on the weight of a pet."),
        ("pet_limit", "No limit is set on weight, and the number of pets is two."),
        ("pet_limit", "The number of pets is not limited unless the Board says so."),
        ("pet_limit", "Pets are welcome."),
        ("minimum_lease_months", "It sets no rule on the homes that may be leased."),
        ("minimum_lease_months", "No rule is set on a lease."),
        ("rental_cap_percent", "It sets no rule on the term of a lease."),
        ("short_term_rentals", "It sets no rule on the term of a lease."),
        ("rental_cap_percent", "The Board may levy it without a vote of the owners."),
    ],
)
def test_a_sentence_that_sets_no_rule_on_something_else_is_none_for_it_alone(
    rule: str, sentence: str
) -> None:
    """protects="No rule is set" needs a denial and the rule's own subject in
    one clause, so that a near rule's sentence, "not limited to" and "without
    a vote" never make it;
    fails_when=one of these passes as no rule;
    no_claim=nothing is said of a rule nobody wrote.
    """
    assert why(rule, NONE, sentence) == DENIAL_NOT_QUOTED


def test_without_a_vote_is_never_no_rule() -> None:
    """protects=criterion 11: the made-up sentences on special assessments,
    which all hold "without a vote of the owners", deny nothing;
    fails_when=one passes as no rule for any rule that can be none, or the
    rule on special assessments itself can be none;
    no_claim=this is the made-up world's wording.
    """
    name = "special_assessment_board_limit_percent"
    for wording in wordings_of(name):
        sentence = sentence_with(wording, name, 10)
        assert "without a vote of the owners" in sentence
        assert why(name, NONE, sentence) == WRONG_KIND
        for rule in rules_of("pets_and_leasing"):
            assert why(rule.name, NONE, sentence) == DENIAL_NOT_QUOTED


# --- Bylaw wording that an independent review tried -----------------------------------


def months(number: int) -> Value:
    return Value("months", number=number)


def month(number: int) -> Value:
    return Value("month", number=number)


def count(number: int) -> Value:
    return Value("count", number=number)


FINE = "fine_first_cents"
FEE = "late_fee"
INTEREST = "overdue_interest_percent"
LEASE = "minimum_lease_months"
STAYS = "short_term_rentals"


def test_a_figure_longer_than_any_bylaws_has_no_value() -> None:
    """protects=a run of 5,000 digits, which Python makes no number of, has no
    value, and the rest of its sentence is read;
    fails_when=it raises, or the $50.00 beside it is dropped;
    no_claim=a number of twelve digits is still read and is then too large.
    """
    long = "9" * 5_000
    first = "a fine of $50.00 for a first violation is set."
    assert why(FINE, cents(5_000), f"A fine of ${long}.00 is set.") is not None
    # Within the longest sentence that is read, with a figure in both forms.
    short = "9" * 700
    assert why(FINE, cents(5_000), f"Call {short} or ${short}.00, and {first}") is None
    assert rules._whole("9" * 12) == 999_999_999_999
    assert rules._whole("9" * 13) is None


@pytest.mark.parametrize(
    "sentence",
    [
        "Interest runs at a monthly rate of 1 percent.",
        "Interest at 1 percent for every thirty days.",
        "Interest at 1 percent per calendar month.",
        "Interest at 1% each and every month.",
        "Interest at one percent (1%) monthly.",
        "Interest at one percent (1%), charged by the quarter.",
        "Interest at 1/2 of 1 percent.",
        "Interest at one-half (1/2) of one percent.",
        "Interest at one-half (1/2) of one percent (1%).",
        "Interest at three-eighths of 1 percent.",
        "Interest at \u00bd of 1 percent.",
        "Interest at one percent over prime.",
        "Interest at not more than 1 percent.",
        "The rate is 1 percent. Interest is added each month.",
    ],
)
def test_a_rate_that_is_no_plain_yearly_one_is_dropped(sentence: str) -> None:
    """protects=a rate by the month, a part of a percent and a rate over
    another never read as 1 percent a year;
    fails_when=1 passes for one of them;
    no_claim=nothing works out the yearly rate.
    """
    assert why(INTEREST, percent(1), sentence) == VALUE_NOT_QUOTED


@pytest.mark.parametrize(
    ("value", "sentence"),
    [
        (75, "Interest at .75% per year."),
        (5, "Interest at .5 percent."),
        (2, "Interest at two percent over prime."),
    ],
)
def test_a_figure_after_a_point_and_a_margin_are_no_rate(
    value: int, sentence: str
) -> None:
    """protects=".75%" is never 75 percent, and "two percent over prime" is
    never 2;
    fails_when=one of them passes;
    no_claim=no value is made of either.
    """
    assert why(INTEREST, percent(value), sentence) == VALUE_NOT_QUOTED


@pytest.mark.parametrize(
    "sentence",
    [
        "Interest at 12 percent, compounded monthly.",
        "If it is unpaid for thirty (30) days, it bears interest at 12% per annum.",
        "Interest at twelve percent (12%) a year once a month has passed.",
        "Interest runs at an annual rate of 12 percent from the tenth day.",
    ],
)
def test_a_yearly_rate_beside_days_and_months_is_read(sentence: str) -> None:
    """protects=a rate that is said to be yearly, or only compounded by the
    month, is 12 percent though its sentence speaks of days or months;
    fails_when=one of these is dropped;
    no_claim=a yearly rate that is not said to be one is dropped beside them.
    """
    assert why(INTEREST, percent(12), sentence) is None


@pytest.mark.parametrize(
    "sentence",
    [
        "A fine of $50.00 per calendar day.",
        "A fine of $50.00 for each additional day.",
        "A fine of $50.00 for each such day.",
        "A fine of $50.00 for each 24-hour period.",
        "A fine of $50.00 every thirty days.",
        "A fine of $50.00 for each and every month.",
        "A fine of $50.00 shall accrue monthly.",
        "A fine of $50.00 is charged per diem.",
        "A fine of $50.00 per violation per week.",
        "A fine of $50.00 per violation per month.",
        "A fine of $50.00 per violation per quarter.",
        "A fine of $50.00 may be levied for each week.",
        "A fine of $50.00 may be levied every month.",
        # A most or a least is not the fine.
        "A fine of up to $50.00.",
        "A fine not to exceed $50.00.",
        "A fine of not more than fifty dollars ($50.00).",
        "A fine of at least $50.00.",
        "A fine starting at $50.00.",
        "A fine of $50.00 or more.",
        "A fine of $50.00 (or less).",
        # Ranges whose second number lacks its sign.
        "A fine of $50-75.",
        "A fine of $50 to 75.",
        "A fine of $50 or 75 dollars.",
        # Another number than it seems.
        "A fine of $50 thousand.",
        "A fine of $50 million.",
        "A fine of $50 1/2.",
        "A fine of double the sum of $50.00.",
    ],
)
def test_an_amount_that_recurs_or_is_a_bound_is_no_plain_fine(sentence: str) -> None:
    """protects=an amount that comes again by the day, week, month or quarter,
    the most or the least of a fine, and half of a range never read as a fine
    of $50.00;
    fails_when=$50.00 passes for one of them;
    no_claim=a shape worded in none of these ways can pass.
    """
    assert why(FINE, cents(5_000), sentence) == VALUE_NOT_QUOTED


def test_up_to_is_a_value_where_the_rule_asks_for_a_most() -> None:
    """protects="up to 10 percent" is no late fee, and is the board's limit
    on special assessments, the share of homes leased and the number of pets;
    fails_when=it passes for the fee or is dropped for one of the three;
    no_claim=nothing is said of a rule that asks for a least.
    """
    assert why(FEE, cents(2_500), "A late fee of up to $25.00.") == VALUE_NOT_QUOTED
    assert why(FEE, percent(10), "A fee of up to 10 percent.") == VALUE_NOT_QUOTED
    limit = "special_assessment_board_limit_percent"
    assert why(limit, percent(10), "Up to 10 percent of the budget.") is None
    leased = "Up to 10 percent of the homes are leased."
    assert why("rental_cap_percent", percent(10), leased) is None
    assert why("pet_limit", count(2), "Up to 2 pets are kept.") is None


def test_an_amount_of_a_monthly_assessment_comes_once() -> None:
    """protects=a fee on "each monthly assessment", or on what fell due on the
    first day of each month, is a plain one;
    fails_when=either is dropped as a fee that recurs;
    no_claim=nothing says which assessment is meant.
    """
    for sentence in (
        "A late fee of $25.00 is added to the monthly assessment.",
        "It is due on the first day of each month, and a late fee of $25.00 is added.",
    ):
        assert why(FEE, cents(2_500), sentence) is None


@pytest.mark.parametrize(
    ("rule", "sentence", "passes"),
    [
        ("fiscal_year_start_month", "The fiscal year ends in December.", set()),
        (
            "fiscal_year_start_month",
            "The fiscal year shall end on the last day of December of each year.",
            set(),
        ),
        (
            "fiscal_year_start_month",
            "The fiscal year runs from January 1 to December 31.",
            {1},
        ),
        (
            "fiscal_year_start_month",
            "The fiscal year begins in July and ends in June.",
            {7},
        ),
        (
            "fiscal_year_start_month",
            "The fiscal year commences on the first (1st) day of April.",
            {4},
        ),
        ("fiscal_year_start_month", "The fiscal year starts in May.", {5}),
        (
            "fiscal_year_start_month",
            "The fiscal year does not begin in January.",
            set(),
        ),
        (
            "fiscal_year_start_month",
            "The fiscal year begins in January or July.",
            set(),
        ),
        (
            "annual_meeting_month",
            "The annual meeting shall not be held in August.",
            set(),
        ),
        (
            "annual_meeting_month",
            "The annual meeting is held in the month before May.",
            set(),
        ),
        (
            "annual_meeting_month",
            "The annual meeting is held within sixty days after December 31.",
            set(),
        ),
        (
            "annual_meeting_month",
            "The annual meeting is held in October or November.",
            set(),
        ),
        (
            "annual_meeting_month",
            "The annual meeting is held no later than April 30.",
            set(),
        ),
        (
            "annual_meeting_month",
            "The annual meeting is held on the second Tuesday of March.",
            {3},
        ),
    ],
)
def test_the_month_of_a_year_and_of_a_meeting(
    rule: str, sentence: str, passes: set[int]
) -> None:
    """protects=the fiscal year's month is the one it begins in and never the
    one it ends in, and the annual meeting's is the one it is held in;
    fails_when=another month of the sentence passes, or the right one is
    dropped;
    no_claim=a year that "is" January to December gives nothing.
    """
    held = {one for one in range(1, 13) if why(rule, month(one), sentence) is None}
    assert held == passes


@pytest.mark.parametrize(
    ("rule", "sentence", "passes"),
    [
        (LEASE, "A lease may not exceed 12 months.", set()),
        (LEASE, "A lease has a maximum term of two years.", set()),
        (LEASE, "A lease has a term of one year or less.", set()),
        (LEASE, "A lease of less than 6 months is recorded.", set()),
        (LEASE, "No lease is for less than 6 months.", {6}),
        (LEASE, "A lease is for 6 months or longer.", {6}),
        (
            LEASE,
            "No lease is for less than six (6) months nor more than one year.",
            {6},
        ),
        ("meeting_notice_days", "Not more than sixty (60) days before it.", set()),
        (
            "meeting_notice_days",
            "At least ten days but not more than sixty days before it.",
            {10},
        ),
        ("meeting_notice_days", "Within 60 days, but at least 14 days.", {14}),
        ("meeting_notice_days", "At most 60 days before it.", set()),
        ("hearing_notice_days", "No later than 10 days after it.", set()),
        ("hearing_notice_days", "Up to 10 days before the hearing.", set()),
    ],
)
def test_a_most_is_never_the_least_that_is_asked_for(
    rule: str, sentence: str, passes: set[int]
) -> None:
    """protects=the longest lease is never the shortest, and the most days of
    a notice are never the least;
    fails_when=a most passes, or the least beside it is dropped;
    no_claim=other words for a least and a most are not known.
    """
    unit = months if rule == LEASE else days
    numbers = (1, 6, 10, 12, 14, 24, 60)
    assert {one for one in numbers if why(rule, unit(one), sentence) is None} == passes


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        (
            (
                "Each Owner shall maintain the roof in a manner approved by the "
                "Association."
            ),
            {"owner"},
        ),
        ("Approved by the Association, each Owner shall maintain the roof.", {"owner"}),
        (
            "The roof shall be maintained in a manner approved by the Association.",
            set(),
        ),
        (
            "Damage to roofs caused by an Owner is repaired by the Association.",
            {"association"},
        ),
        ("The roofs are kept in good repair by the Association.", {"association"}),
        ("The Association shall maintain insurance on the roofs.", set()),
        ("The Association shall keep records of roof repairs.", set()),
        ("The Association shall maintain a list of roofers.", set()),
        ("The Association is responsible for the cost of the roofs.", set()),
        ("No part of a roof shall be repaired by the Association.", set()),
        (
            "Under no circumstances will roofs be maintained by the Association.",
            set(),
        ),
        (
            (
                "Under no circumstances, storms included, will roofs be maintained by "
                "the Association."
            ),
            set(),
        ),
        ("Nothing requires roofs to be maintained by the Association.", set()),
        (
            "If an owner fails to maintain a roof, it is repaired by the Association.",
            set(),
        ),
        # "Owners" is an owner's word, and "Owners Association" is none.
        ("The roofs are maintained by owners.", {"owner"}),
        ("The roofs are maintained by Owners Association.", set()),
    ],
)
def test_upkeep_needs_a_word_of_upkeep(sentence: str, passes: set[str]) -> None:
    """protects="by the Association" gives it a duty only after a word such as
    "maintained", and "shall maintain" only before what is no insurance, no
    record and no list;
    fails_when=an approval, a policy or a denied duty makes it the
    association's or shared;
    no_claim=other words of upkeep are not known, and then nobody's is read.
    """
    held = {
        party
        for party in PARTIES
        if why("maintenance_roofs", choice(party), sentence) is None
    }
    assert held == passes


@pytest.mark.parametrize(
    ("sentence", "says"),
    [
        ("No owner or tenant shall permit a short-term rental.", ""),
        ("In no event shall any short-term rental be allowed.", ""),
        ("Under no circumstances are short-term rentals to be allowed.", ""),
        ("Short-term rentals are allowed in no event.", ""),
        ("Neither an owner nor a tenant may allow short-term rentals.", ""),
        ("Owners are forbidden to allow short-term rentals.", ""),
        ("It is a violation to allow short-term rentals.", ""),
        ("It is unlawful to allow short-term rentals.", ""),
        ("Nothing in this shall be deemed to prohibit short-term rentals.", ""),
        ("Short-term rentals require a City permit.", ""),
        ("A short-term rental permit is required.", ""),
        ("Short-term rentals are permitted only with the Board's consent.", ""),
        ("Short-term rentals are permitted with the consent of the Board.", ""),
        ("Short-term rentals are permitted, subject to approval.", ""),
        ("Short-term rentals are prohibited unless the Board approves.", ""),
        ("Short-term rentals are prohibited without a permit.", ""),
        ("Short-term rentals are prohibited except in summer.", ""),
        ("Short-term rentals are prohibited until rules are adopted.", ""),
        ("The Board may prohibit short-term rentals.", ""),
        ("Short-term rentals may be allowed by the Board.", ""),
        ("Parking is permitted for guests of short-term rentals.", ""),
        ("Parking is permitted for short-term rentals.", ""),
        ("Pets are allowed in short-term rentals.", ""),
        # What is still read.
        ("No owner shall allow short-term rentals.", "p"),
        ("Short-term rentals are never to be permitted.", "p"),
        ("The use of a home for short-term rentals is prohibited.", "p"),
        ("Owners may permit short-term rentals.", "a"),
    ],
)
def test_the_opposite_of_what_is_said_of_short_term_rentals_never_passes(
    sentence: str, says: str
) -> None:
    """protects=a "no" too far off to be read, a condition, a power of the
    board, a permit and what is allowed of something else give neither
    answer, and a "never" three words before the verb still denies it;
    fails_when=one of them passes, or one of the last four is dropped;
    no_claim=what gives neither is for a person to read.
    """
    assert (why(STAYS, choice("allowed"), sentence) is None) == (says == "a")
    assert (why(STAYS, choice("prohibited"), sentence) is None) == (says == "p")


@pytest.mark.parametrize(
    ("rule", "sentence"),
    [
        (LEASE, "There shall be no limit on the maximum term of a lease."),
        (LEASE, "There is no restriction on the length of a lease over 6 months."),
        (LEASE, "There is no limit on the term of a lease renewal."),
        (
            "rental_cap_percent",
            "No limit is placed on the number of homes leased by the Declarant.",
        ),
        (STAYS, "There is no limit on the fine for short-term rentals."),
        (STAYS, "No limit on the number of guests applies to short-term rentals."),
        (
            "pet_weight_limit_lbs",
            "There is no limit on the weight or size of service animals.",
        ),
        # Each word that takes a denial back.
        *(
            ("pet_limit", f"The number of pets is not limited {bound}.")
            for bound in (
                *("except in summer", "excepting birds", "until the Board acts"),
                *("other than by law", "provided they are quiet"),
                *("so long as they are quiet", "as long as they are quiet"),
            )
        ),
    ],
)
def test_no_limit_on_something_else_is_not_no_rule(rule: str, sentence: str) -> None:
    """protects="No rule is set" needs the denial to be of the rule's own
    subject, of every case and with nothing that takes it back;
    fails_when=no limit on a fine, on the longest lease, on the declarant or
    on service animals passes as no rule;
    no_claim=a case worded in none of these ways can pass.
    """
    assert why(rule, NONE, sentence) == DENIAL_NOT_QUOTED


@pytest.mark.parametrize(
    ("rule", "value", "sentence"),
    [
        (FEE, cents(0), "No late fee shall be waived by the manager."),
        (FEE, cents(0), "No late fee is refunded."),
        (FEE, cents(0), "No late fee is added with no notice."),
        (
            INTEREST,
            percent(0),
            "No interest shall be paid by the Association on prepaid assessments.",
        ),
    ],
)
def test_no_fee_that_is_waived_is_not_no_fee(
    rule: str, value: Value, sentence: str
) -> None:
    """protects="no late fee" and "no interest" are 0 only where none is
    charged;
    fails_when=a fee that may not be waived, or interest the association does
    not pay, reads as 0;
    no_claim=nothing is said of other words.
    """
    assert why(rule, value, sentence) == VALUE_NOT_QUOTED


@pytest.mark.parametrize(
    ("rule", "value", "sentence"),
    [
        # "A" between "of" and the number.
        ("quorum_percent", percent(1), "One half of a 1 percent share."),
        # A number of weeks joined to one of days.
        ("hearing_notice_days", days(10), "Two weeks or 10 days before it."),
        # Two thirds of a majority is neither.
        ("quorum_percent", percent(67), "Two-thirds of a majority of the owners."),
        ("quorum_percent", percent(51), "Two-thirds of a majority of the owners."),
        ("quorum_percent", percent(51), "Less than a majority of the owners."),
    ],
)
def test_a_number_changed_by_the_words_beside_it_is_dropped(
    rule: str, value: Value, sentence: str
) -> None:
    """protects=a part of a number and a choice of two times are no plain
    number;
    fails_when=one of these passes;
    no_claim=other words that change a number are not known.
    """
    assert why(rule, value, sentence) == VALUE_NOT_QUOTED


def test_numbers_of_two_families_are_not_joined() -> None:
    """protects="$25.00 or 10 days in the pool's log" is no range, since an
    amount and a number of days are of two kinds;
    fails_when=the days are dropped as half of a choice;
    no_claim=an amount beside a percent is held elsewhere.
    """
    sentence = "It is owed after $25.00 or 10 days."
    assert why("late_fee_grace_days", days(10), sentence) is None


# --- Bylaw wording that a second review tried -----------------------------------------


def numbers_held(rule: str, unit: Callable[[int], Value], sentence: str) -> set[int]:
    """Which whole numbers up to 100 pass for a rule on a sentence."""
    return {one for one in range(101) if why(rule, unit(one), sentence) is None}


@pytest.mark.parametrize(
    ("rule", "sentence", "passes"),
    [
        (
            "fiscal_year_start_month",
            "The fiscal year begins on the day following June 30.",
            set(),
        ),
        (
            "fiscal_year_start_month",
            "The fiscal year begins in the month preceding July.",
            set(),
        ),
        (
            "fiscal_year_start_month",
            "The first fiscal year begins in May 2020 and later ones in January.",
            set(),
        ),
        (
            "fiscal_year_start_month",
            "The fiscal year begins on the first day of May.",
            {5},
        ),
        (
            "annual_meeting_month",
            "The annual meeting is held in the month following March.",
            set(),
        ),
        (
            "annual_meeting_month",
            "The annual meeting is held in the month preceding March.",
            set(),
        ),
        (
            "annual_meeting_month",
            "Notice of the annual meeting is mailed in September.",
            set(),
        ),
        (
            "annual_meeting_month",
            "The annual meeting is held in March following the close of the year.",
            {3},
        ),
    ],
)
def test_a_month_beside_the_one_that_is_asked_for_is_dropped(
    rule: str, sentence: str, passes: set[int]
) -> None:
    """protects=the month before or after one that is named, the month of the
    very first year and the month of a mailing are none that is asked for;
    fails_when=one of them passes, or a plain month is dropped;
    no_claim=nothing works out which month follows another.
    """
    held = {one for one in range(1, 13) if why(rule, month(one), sentence) is None}
    assert held == passes


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        (
            (
                "An owner must have owned the home for at least twelve months before "
                "leasing it."
            ),
            set(),
        ),
        (
            "A home may not be leased during the first 12 months of ownership.",
            set(),
        ),
        ("A home may not be leased during its first 12 months.", set()),
        ("An owner must occupy a home for 12 months before leasing it.", set()),
        ("A lease may be renewed for 12 months.", set()),
        (
            (
                "A lease is for at least 6 months, and an owner must own the home "
                "for one year."
            ),
            {6},
        ),
        ("The owner of a home may lease it for no less than 12 months.", {12}),
    ],
)
def test_months_of_ownership_are_no_term_of_a_lease(
    sentence: str, passes: set[int]
) -> None:
    """protects=how long a home was owned or lived in, and how long a lease is
    renewed for, is never the shortest lease;
    fails_when=one of them passes, or the term of the lease beside it is
    dropped;
    no_claim=a time worded in none of these ways can pass.
    """
    assert numbers_held(LEASE, months, sentence) == passes


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        ("Interest at 6 percent semi-annually.", set()),
        ("Interest at 6 percent each half year.", set()),
        ("Interest at a semi-annual rate of 6 percent.", set()),
        ("Interest at 1 percent per installment.", set()),
        ("Interest at 1 percent for each billing period.", set()),
        ("Interest at 3 percent above the rate of the Bank.", set()),
        ("Interest at 3 percent higher than the Treasury rate.", set()),
        ("Interest at 3 percent per annum above the rate of the Bank.", set()),
        # The usual wording says the yearly rate and the monthly one.
        ("Interest at 18 percent per annum (1.5 percent per month).", {18}),
        ("Interest at 12 percent per annum (1 percent per month).", {12}),
        ("Interest at 1 percent per month (12 percent per annum).", {12}),
        ("Interest at 1% per month, an annual rate of 12%.", {12}),
        ("Interest at 1 percent per month.", set()),
        ("The annual interest is 1 percent for each month.", set()),
        ("Interest at 12 percent on each overdue installment.", {12}),
        ("Interest at 12 percent per annum, compounded monthly.", {12}),
        ("Interest at the greater of 12 percent per annum and the rate of law.", set()),
    ],
)
def test_the_rate_of_a_year_and_no_other(sentence: str, passes: set[int]) -> None:
    """protects=a rate by the half year, the installment or the month, and a
    margin over another rate, are no yearly rate, and the yearly one passes
    beside the monthly one;
    fails_when=another rate passes or the yearly one is dropped;
    no_claim=nothing checks that the two rates agree.
    """
    assert numbers_held(INTEREST, percent, sentence) == passes


@pytest.mark.parametrize(
    "bound",
    [
        "are allowed after one year of ownership",
        "are allowed during the winter",
        "are allowed so long as the owner lives in the home",
        "are allowed pursuant to a license",
        "are allowed once a license is given",
        "are allowed where the law permits",
        "were permitted before this amendment",
        "were permitted",
    ],
)
def test_short_term_rentals_of_some_time_or_case_give_nothing(bound: str) -> None:
    """protects=a time, a condition and what was once so never read as
    allowed;
    fails_when=either answer passes for one of these;
    no_claim=what gives neither is for a person to read.
    """
    for one in ("allowed", "prohibited"):
        sentence = f"Short-term rentals {bound}."
        assert why(STAYS, choice(one), sentence) == VALUE_NOT_QUOTED


def test_a_vote_to_prohibit_prohibits_nothing() -> None:
    """protects=what a vote or a power would do is not done yet;
    fails_when="a vote to prohibit" reads as prohibited;
    no_claim=nothing is said of the vote.
    """
    for sentence in (
        "A vote to prohibit short-term rentals takes two thirds of the owners.",
        "The Board has the power to prohibit short-term rentals.",
        "The owners propose that short-term rentals be prohibited.",
    ):
        assert why(STAYS, choice("prohibited"), sentence) == VALUE_NOT_QUOTED
        assert why(STAYS, choice("allowed"), sentence) == VALUE_NOT_QUOTED


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        (
            "Each owner is responsible for damage to the roofs caused by a guest.",
            set(),
        ),
        ("The Association shall maintain the right to enter the roofs.", set()),
        ("The Association shall maintain access to the roofs.", set()),
        ("The Association is responsible for inspecting the roofs.", set()),
        ("The Association shall maintain control of the roofs.", set()),
        # Who pays is not who does it.
        (
            "The Association shall maintain the roofs at the expense of the owner.",
            {"association"},
        ),
        (
            "The Association shall maintain the roofs at the owner's cost.",
            {"association"},
        ),
        ("The Association is responsible for the cost of the roofs.", set()),
        (
            "Maintenance of the roofs shall be performed by the Association.",
            {"association"},
        ),
        ("An inspection of the roofs is performed by the Association.", set()),
    ],
)
def test_what_is_maintained_must_be_the_part_itself(
    sentence: str, passes: set[str]
) -> None:
    """protects=damage, a right, access and an inspection are no upkeep, and
    upkeep at another's expense is;
    fails_when=one of the first gives a party the duty, or the last is
    dropped;
    no_claim=other words after "maintain" are not known.
    """
    held = {
        party
        for party in PARTIES
        if why("maintenance_roofs", choice(party), sentence) is None
    }
    assert held == passes


CAP = "rental_cap_percent"


@pytest.mark.parametrize(
    ("rule", "sentence", "passes"),
    [
        *(
            ("pet_limit", f"There is no limit on the number of pets{rest}.", passes)
            for rest, passes in (
                (" if the Board agrees", False),
                (" with the Board's consent", False),
                (" kept indoors", False),
                (" in homes that are leased", False),
                (" of an owner who lives alone", False),
                (", if the Board agrees", False),
                (", with the Board's approval", False),
                ("", True),
                (" kept in a home", True),
                (" an owner may keep", True),
            )
        ),
        (
            "pet_limit",
            "Nothing here means there is no limit on the number of pets.",
            False,
        ),
        (
            "pet_limit",
            "Nothing here means this, that there is no limit on the number of pets.",
            False,
        ),
        (
            CAP,
            "The former rule set no limit on the number of homes that may be leased.",
            False,
        ),
        (
            CAP,
            "There was no limit on the number of homes that may be leased.",
            False,
        ),
        (
            CAP,
            "There is no limit on the number of homes that may be leased at one time.",
            True,
        ),
    ],
)
def test_no_rule_is_said_of_every_case_in_plain_words(
    rule: str, sentence: str, passes: bool
) -> None:
    """protects="No rule is set" passes only where each word of its clause is
    one of a plain denial, so that a consent, a kind of pet or a rule of the
    past never makes it;
    fails_when=one of some cases passes, or a plain one is dropped;
    no_claim=a plain denial in a word that is not known is dropped.
    """
    assert (why(rule, NONE, sentence) is None) == passes


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        ("A late fee of $25.00, which rises by $10.00 with each notice.", set()),
        ("A late fee of $25.00 that doubles with each notice.", set()),
        ("A late fee of $25.00 (fifty dollars).", set()),
        ("A late fee of $25.00 (twenty-five dollars).", {25}),
        ("A late fee of $25.00 (one late fee an assessment).", {25}),
        ("A late fee of $25.00 each thirty (30) day period.", set()),
        ("A late fee of $25.00 for each thirty-day period.", set()),
    ],
)
def test_a_fee_that_grows_or_is_written_two_ways_is_no_plain_one(
    sentence: str, passes: set[int]
) -> None:
    """protects=a fee that rises, that comes again after some days, or whose
    words after it name another amount is for a person to read;
    fails_when=one of its figures passes;
    no_claim=other words for growth are not known.
    """
    held = {
        dollars
        for dollars in (10, 25, 50)
        if why(FEE, cents(100 * dollars), sentence) is None
    }
    assert held == passes


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        ("Assessments are payable twice each year.", ""),
        ("The annual assessment is due twice a year.", ""),
        ("Assessments are due every other month.", ""),
        ("Assessments are due every three months.", ""),
        ("Assessments are due in four installments each year.", ""),
        ("The annual assessment shall be payable in monthly installments.", "monthly"),
        (
            (
                "The annual assessment is payable in equal installments on the first "
                "day of each month."
            ),
            "monthly",
        ),
        ("The annual assessment is due quarterly.", "quarterly"),
        ("The annual assessment is payable in installments.", ""),
        ("The annual assessment is due on January 1.", "annual"),
        ("Assessments are due on the first day of each calendar month.", "monthly"),
        ("Assessments are payable monthly or annually.", ""),
        ("Assessments are payable monthly, quarterly or annually.", ""),
        ("Assessments are payable quarterly, as the annual budget says.", "quarterly"),
        ("A monthly statement shows the annual assessment.", ""),
        ("The annual meeting is held in March.", ""),
    ],
)
def test_how_often_an_assessment_is_paid(sentence: str, passes: str) -> None:
    """protects=of two frequencies in a sentence the one that is tied to
    "payable", "due" or "installments" passes alone, and neither where that
    is unclear;
    fails_when="annual assessment" beside monthly installments reads as
    annual, or "twice each year" does;
    no_claim=nothing says that the sentence is on regular assessments.
    """
    rule = "assessment_frequency"
    held = [
        one
        for one in ("monthly", "quarterly", "annual")
        if why(rule, choice(one), sentence) is None
    ]
    assert held == ([passes] if passes else [])


@pytest.mark.parametrize(
    ("rule", "sentence", "passes"),
    [
        (INTEREST, "No interest holder is bound by this.", False),
        (INTEREST, "No interest of a member may be assigned.", False),
        (INTEREST, "No interest is charged to the Declarant.", False),
        (
            FEE,
            "No late fee is charged for a payment postmarked by the tenth day.",
            False,
        ),
        (FEE, "No late fee is charged on a special assessment.", False),
        (FEE, "No late fee is charged.", True),
        (FEE, "The Association charges no late fee on an overdue assessment.", True),
        (FEE, "There is no late fee.", True),
        (INTEREST, "An overdue amount bears no interest.", True),
        (INTEREST, "No interest is charged on an overdue assessment.", True),
    ],
)
def test_nothing_is_charged_only_where_a_plain_sentence_says_so(
    rule: str, sentence: str, passes: bool
) -> None:
    """protects=0 passes only where each word of the clause is one of a fee or
    an interest that is not charged to anyone;
    fails_when=a share in the land, a fee of some payments or what one owner
    is spared reads as 0;
    no_claim=a plain sentence in a word that is not known is dropped.
    """
    unit = cents if rule == FEE else percent
    assert (why(rule, unit(0), sentence) is None) == passes


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        ("A pet weighing 40 or more pounds is not kept.", set()),
        ("A pet of 40 or fewer pounds is kept.", set()),
        ("Three or more pets are not kept.", set()),
        ("Rule No. 7 is on pets.", set()),
        ("Rule No. 7 allows 2 pets.", {2}),
        ("On May 1 each pet is listed.", set()),
        ("On 1 June each pet is listed.", set()),
        ("No pet is walked before 6 a.m.", set()),
        ("No pet is walked after 10 p.m. or before 6:30 a.m.", set()),
        ("No pet is walked after 10 PM.", set()),
        ("No more than 2 may be kept.", {2}),
        ("A home keeps 2 or fewer pets.", {2}),
    ],
)
def test_a_number_of_something_else_is_no_number_of_pets(
    sentence: str, passes: set[int]
) -> None:
    """protects=a weight, the number of a rule, a day and an hour are no
    number of pets;
    fails_when=one of them passes, or the number of pets beside it does not;
    no_claim=a count of another thing can still pass.
    """
    assert numbers_held("pet_limit", count, sentence) == passes


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        ("Notice is given not later than ten days before the meeting.", {10}),
        ("Notice is given no later than ten (10) days prior to it.", {10}),
        ("Notice is given not later than 10 days in advance of it.", {10}),
        ("Notice is given no later than 10 days after the request.", set()),
        ("Notice is given no later than 10 days.", set()),
        ("Notice is given no earlier than 60 days before it.", set()),
        ("Notice is given no sooner than 60 days before it.", set()),
        ("Notice is given less than ten days before it.", set()),
    ],
)
def test_not_later_than_some_days_before_is_a_least(
    sentence: str, passes: set[int]
) -> None:
    """protects="not later than ten days before the meeting" is the least of a
    notice, and the same words with "after", or "no earlier than", are none;
    fails_when=the first is dropped or one of the others passes;
    no_claim=other words for it are dropped.
    """
    for rule in ("meeting_notice_days", "hearing_notice_days"):
        assert numbers_held(rule, days, sentence) == passes


@pytest.mark.parametrize("rule", ["quorum_percent", "amendment_vote_percent"])
@pytest.mark.parametrize(
    "voters",
    [
        *("the Board", "directors", "the directors", "the entire Board"),
        *("the members of the Board", "those present", "those voting"),
        *("the first mortgagees", "the committee", "the authorized directors"),
    ],
)
def test_a_vote_of_others_than_the_owners_is_none_of_theirs(
    rule: str, voters: str
) -> None:
    """protects=a majority of the Board, of the directors or of those present
    is neither the owners' quorum nor their vote on an amendment;
    fails_when=51, 67, 75 or a percent of any of them passes;
    no_claim=a sentence that names no voters can still be the Board's.
    """
    for share, number in (
        *(("A majority", 51), ("Two thirds", 67), ("Three quarters", 75)),
        *(("40 percent", 40), ("Forty percent (40%)", 40), ("A majority vote", 51)),
    ):
        sentence = f"{share} of {voters} is a quorum."
        assert why(rule, percent(number), sentence) == VALUE_NOT_QUOTED
    sentence = "A quorum of the Board is a majority."
    assert why(rule, percent(51), sentence) == VALUE_NOT_QUOTED
    assert why(rule, percent(51), "A majority of the owners is a quorum.") is None
    assert why(rule, percent(40), "40 percent of the owners is a quorum.") is None


def test_years_of_records_are_no_term_of_the_board() -> None:
    """protects=how long records are kept is no director's term;
    fails_when=7 passes for it, or a plain term is dropped;
    no_claim=a sentence that names a term of something else can pass.
    """

    def years(number: int) -> Value:
        return Value("years", number=number)

    rule = "board_term_years"
    for sentence, passes in (
        ("Records are kept for seven years.", set()),
        ("Records are kept at the office for seven years.", set()),
        ("Each director serves for two years.", {2}),
        ("Directors are elected for three years.", {3}),
        ("A director holds office for 2 years.", {2}),
    ):
        assert numbers_held(rule, years, sentence) == passes


def test_a_chain_of_percents_in_brackets_is_read_in_few_steps() -> None:
    """protects="1% (" again and again to the longest sentence costs steps in
    proportion to its length;
    fails_when=each number asks again about all those before it;
    no_claim=no clock is read.
    """

    def work(times: int) -> int:
        sentence = "1% (" * times
        return calls_of(lambda: why(INTEREST, percent(2), sentence))

    assert work(480) <= 2.5 * work(240) + 100


# --- Bylaw wording that a third look tried --------------------------------------------


@pytest.mark.parametrize(
    ("sentence", "passes"),
    [
        ("No interest is added to a late fee.", False),
        ("No interest is charged on a late fee.", False),
        ("No interest shall be charged on a late charge.", False),
        ("No interest is charged on any charge.", False),
        ("A late charge bears no interest.", False),
        ("No interest is owed by the Association.", False),
        ("No interest is owed an owner.", False),
        ("The Association charges no interest on a late assessment.", True),
    ],
)
def test_no_interest_on_something_else_is_not_none(sentence: str, passes: bool) -> None:
    """protects=no interest on a late fee, and none that the association or to
    an owner is owed, says nothing of an overdue assessment;
    fails_when=one of them reads as 0 percent, or the plain one is dropped;
    no_claim=a plain sentence in a word that is not known is dropped.
    """
    assert (why(INTEREST, percent(0), sentence) is None) == passes


@pytest.mark.parametrize(
    "sentence",
    [
        "Lots have no limit on the number of pets, but units are limited to two.",
        "Lots have no limit on the number of pets; units are limited to two.",
        "There is no limit on the number of pets, however two is usual.",
    ],
)
def test_a_limit_beside_no_limit_is_a_limit(sentence: str) -> None:
    """protects="no limit" of some homes beside a limit of others is no
    answer;
    fails_when=it passes as no rule on the number of pets;
    no_claim=a limit worded in none of these ways is not seen.
    """
    assert why("pet_limit", NONE, sentence) == DENIAL_NOT_QUOTED


def test_no_limit_on_short_term_rentals_is_none_on_leasing() -> None:
    """protects=a sentence on homes leased for short stays says nothing of the
    share of homes leased or of the shortest lease;
    fails_when=it passes as no rule for either;
    no_claim=what it says of short-term rentals is held elsewhere.
    """
    for rule, sentence in (
        (CAP, "There is no limit on the number of homes leased as short-term rentals."),
        (CAP, "Short-term rental has no limit on the number of homes leased."),
        (LEASE, "There is no limit on the term of a short-term lease."),
        (LEASE, "There is no limit on the term of a lease of a short-term rental."),
    ):
        assert why(rule, NONE, sentence) == DENIAL_NOT_QUOTED


@pytest.mark.parametrize(
    ("rule", "sentence", "passes"),
    [
        (
            "meeting_notice_days",
            (
                "Notice is given not less than ten (10) nor more than sixty (60) days "
                "before the meeting."
            ),
            {10},
        ),
        (
            "meeting_notice_days",
            "It is mailed no fewer than 10 and not more than 60 days before it.",
            {10},
        ),
        ("hearing_notice_days", "At least 10 but not more than 30 days.", {10}),
        (LEASE, "A lease is for not less than 6 nor more than 24 months.", {6}),
        ("meeting_notice_days", "Less than 10 nor more than 60 days.", set()),
        (
            "meeting_notice_days",
            "Not less than 10 nor more than 60 business days before it.",
            set(),
        ),
        (
            "meeting_notice_days",
            "Not less than ten (12) nor more than sixty (60) days before it.",
            set(),
        ),
        # Of these no least is asked for, so it stays a range.
        ("late_fee_grace_days", "Not less than 10 nor more than 60 days.", set()),
        ("board_size", "Not less than 3 nor more than 7 directors.", set()),
    ],
)
def test_the_least_of_not_less_than_nor_more_than(
    rule: str, sentence: str, passes: set[int]
) -> None:
    """protects="not less than ten (10) nor more than sixty (60) days", the
    usual wording of a notice, gives the 10 where a least is asked for;
    fails_when=10 is dropped, 60 passes, or a range passes for another rule;
    no_claim=with a comma between the two it is dropped.
    """
    unit = {LEASE: months, "board_size": count}.get(rule, days)
    assert numbers_held(rule, unit, sentence) == passes


# --- The work of one sentence --------------------------------------------------------


def calls_of(work: Callable[[], object]) -> int:
    """How many calls of functions some work makes, which no clock moves."""
    made = 0

    def one(_frame: object, event: str, _arg: object) -> None:
        nonlocal made
        made += event in ("call", "c_call")

    before = sys.getprofile()
    sys.setprofile(one)
    try:
        work()
    finally:
        sys.setprofile(before)
    return made


def test_a_sentence_too_long_to_read_gives_nothing() -> None:
    """protects=a sentence of more than 2,000 characters is given up, so that
    a person reads it, and one of 2,000 is read;
    fails_when=the longer one gives its value, or the shorter one does not;
    no_claim=nothing is said of a section of many short sentences.
    """
    start = "A late fee of $25.00 is added"
    assert rules.MAX_SENTENCE == 2_000
    rest = 2_000 - len(start) - 1
    assert why(FEE, cents(2_500), f"{start}{' ' + 'a' * (rest - 1)}.") is None
    longer = f"{start}{' ' + 'a' * rest}."
    assert why(FEE, cents(2_500), longer) == VALUE_NOT_QUOTED


@pytest.mark.parametrize(
    ("rule", "value", "start"),
    [
        (FEE, cents(2_500), "A late fee of $25.00 is added"),
        ("hearing_notice_days", days(9), "9 days are given"),
        (STAYS, choice("allowed"), "Short-term rentals"),
        ("maintenance_roofs", choice("owner"), "The roof"),
        ("rental_cap_percent", NONE, "No limit on the number of homes"),
    ],
)
def test_the_work_of_a_sentence_is_bounded(rule: str, value: Value, start: str) -> None:
    """protects=a sentence of commas costs a bounded number of steps: twice as
    many commas within the longest sentence take no more than about twice as
    many, and one beyond it next to none;
    fails_when=each comma is tried with each other one, or a long sentence is
    read through;
    no_claim=what a pattern does inside itself is bounded by the length alone.
    """

    def work(commas: int) -> int:
        sentence = f"{start}{', a' * commas}."
        return calls_of(lambda: why(rule, value, sentence))

    assert work(600) <= 2.5 * work(300) + 100
    assert work(9_000) < 200


# --- Kinds, values and words ---------------------------------------------------------


@pytest.mark.parametrize(
    ("rule", "value"),
    [
        ("late_fee", days(10)),
        ("late_fee", NONE),
        ("late_fee", Value("cents")),
        ("late_fee", Value("cents", number=-1)),
        ("late_fee", Value("cents", number=2_000_000_001)),
        ("late_fee", Value("cents", number=True)),
        ("late_fee", Value("cents", number=2_500, choice="owner")),
        ("late_fee", Value("text", text="the greater of $25 and 5 percent")),
        ("late_fee", Value("no such kind", number=1)),
        ("annual_meeting_month", Value("month", number=13)),
        ("annual_meeting_month", Value("month", number=0)),
        ("maintenance_roofs", choice("tenant")),
        ("maintenance_roofs", Value("choice")),
        ("short_term_rentals", Value("choice", number=1, choice="allowed")),
        ("pet_limit", Value("no_rule", number=2)),
        ("state", choice("Texas")),
    ],
)
def test_a_value_of_a_form_the_rule_has_not_is_of_the_wrong_kind(
    rule: str, value: Value
) -> None:
    """protects=a value has a kind of its row, with a whole number the
    database takes or one of its choices, and nothing beside it;
    fails_when=another form fits, whatever its sentence says;
    no_claim=a person's own text is held by the command that records it.
    """
    row = rule_of(rule)
    assert row is not None
    assert not kind_fits(row, value)
    assert why(rule, value, "Anything at all.") == WRONG_KIND


def test_two_values_are_the_same_where_kind_and_number_or_choice_are() -> None:
    """protects=$5.00 and 5 percent are two values, and a text is never the
    same as another kind;
    fails_when=two that differ are merged;
    no_claim=nothing compares a text's meaning.
    """
    assert same_value(cents(500), cents(500))
    assert not same_value(cents(5), percent(5))
    assert not same_value(choice("owner"), choice("shared"))
    assert not same_value(NONE, Value("count", number=0))
    assert not same_value(cents(500), Value("text", text="$5.00"))


@pytest.mark.parametrize(
    ("words", "number"),
    [
        ("zero", 0),
        ("forty five", 45),
        ("one hundred", 100),
        ("one hundred and twenty", 120),
        ("three hundred five", 305),
        ("one thousand two hundred and six", 1206),
        ("two thousand", 2000),
        ("twenty twenty", None),
        ("five hundred and", None),
        ("hundred", None),
        ("thousand", None),
        ("", None),
    ],
)
def test_a_number_in_words(words: str, number: int | None) -> None:
    """protects=a number in words is read whole or not at all;
    fails_when=a run of words gives another number than it writes;
    no_claim=numbers from a million on are not read.
    """
    assert number_in_words(words.split()) == number


def test_what_a_value_rests_on_is_the_sentence_that_bears_it() -> None:
    """protects=a sentence that was only quoted beside the one that states a
    value is not taken for one the value rests on;
    fails_when=the second sentence is among them;
    no_claim=where no sentence bears the value alone, all are given.
    """
    row = rule_of("late_fee_grace_days")
    assert row is not None
    first = "There is a grace period of 15 days."
    assert sentences_held(row, days(15), f"{first} It is not extended.") == (first,)


def test_the_table_imports_no_model_and_nothing_of_django() -> None:
    """protects=the command, the runner and the page can ask the table with
    no client and no database behind it;
    fails_when=either module imports more than the standard library and the
    two modules on quotations;
    no_claim=what those two import is held by their own tests.
    """
    folder = Path(rules.__file__).parent
    for name in ("rules.py", "splitting.py"):
        tree = ast.parse((folder / name).read_text())
        modules = {
            node.module
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom) and node.module
        } | {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        assert modules <= {
            *("re", "collections.abc", "dataclasses", "typing"),
            *("agents.quoting", "agents.silence"),
        }

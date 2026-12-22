"""Read the documents, and what a person records of them: the commands
`request_sheet_reading` and `record_association_rules` (criteria 9 and 14 to
18 of docs/specs/m5-1-association-onboarding.md). The readings are the
stand-in's, inside the press. Every test is rolled back.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection

from actions.models import Proposal
from actions.tests.world import World, build_world
from conftest import TwoCompanies, run_command
from onboarding import standing as standing_module
from onboarding.models import AssociationRule, SheetReading, SheetRequest
from onboarding.rules import GROUPS, rule_of
from onboarding.tests.support import (
    CONTRADICTED,
    FOUND,
    NOTHING_ON,
    RECORD,
    REFUSED,
    Commons,
    add_document,
    approve,
    ask,
    asked,
    new_commons,
    proposals_of,
    reading_of,
    record_rules,
    reject,
    set_level,
    standing,
    typed,
)
from tenancy.context import set_company

pytestmark = pytest.mark.django_db

# A rule that can be set to none, and that the made-up documents give a number.
DENIED = "pet_limit"


@pytest.fixture
def commons(world: World) -> Commons:
    return new_commons(world.admin)


def _refusal(outcome: Any) -> tuple[str, str | None]:
    return outcome.outcome, outcome.error_code


def _read(world: World, commons: Commons) -> SheetReading:
    return reading_of(asked(world.actors["manager"], commons.association_id))


def _rule(reading: SheetReading, name: str) -> dict[str, Any]:
    """One rule as the agent proposed it."""
    group = rule_of(name)
    assert group is not None and group.group is not None
    (one,) = [
        rule
        for rule in proposals_of(reading)[group.group].payload["rules"]
        if rule["rule"] == name
    ]
    return dict(one)


# --- Asking -----------------------------------------------------------------------------


def test_only_a_person_who_may_asks_and_never_the_agent(
    world: World, commons: Commons
) -> None:
    """protects=criterion 9 and work rule 5: a reading starts by the press of
    an admin or a manager alone;
    fails_when=an accountant's, a reader's or an agent's call is carried out,
    at any level, or leaves a request;
    no_claim=the system actor has no press: the runner makes no request.
    """
    for role in ("accountant", "read_only"):
        outcome = ask(world.actors[role], commons.association_id)
        assert outcome.outcome == "denied_permission", role
    assert ask(world.agent, commons.association_id).outcome == "denied_permission"
    assert not SheetRequest.objects.exists()
    for role in ("admin", "manager"):
        other = new_commons(world.admin, f"Commons of the {role}")
        assert ask(world.actors[role], other.association_id).outcome == "executed"


def test_a_press_is_refused_where_nothing_or_nothing_new_would_be_read(
    world: World, commons: Commons, settings: Any
) -> None:
    """protects=criterion 16: a press with no document, one while another
    waits, and one that could give nothing new are refused, and each is
    allowed again once that is over;
    fails_when=one of them is stored or refused by another code; a request
    of twenty minutes ago still keeps another out; or a reading is refused
    after a group was dismissed, after a rule of a waiting group was recorded
    by hand, after a document was added or under another reader;
    no_claim=two presses at one moment are `test_real_commit.py`'s.
    """
    manager = world.actors["manager"]
    bare = run_command(
        "create_association",
        {"name": "Bare Commons", "kind": "hoa", "state": "TX"},
        world.admin,
    )
    assert bare.result is not None
    empty = UUID(bare.result["association_id"])
    assert _refusal(ask(manager, empty)) == (REFUSED, "nothing_to_read")

    # Nothing answers while the stand-in is off.
    settings.ONBOARDING_STAND_IN = False
    waits = asked(manager, commons.association_id)
    assert _refusal(ask(manager, commons.association_id)) == (REFUSED, "already_asked")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(standing_module, "ASKED_FOR", datetime.timedelta(0))
        assert asked(manager, commons.association_id) != waits
    settings.ONBOARDING_STAND_IN = True

    # The stand-in's own, of a third association.
    other = new_commons(world.admin, "Third Commons")
    reading = reading_of(asked(manager, other.association_id))
    again = (REFUSED, "already_read")
    assert _refusal(ask(manager, other.association_id)) == again
    groups = list(proposals_of(reading).values())
    assert approve(manager, groups[0]).outcome == "executed"
    assert _refusal(ask(manager, other.association_id)) == again
    # A dismissed group can be asked for again, and then confirmed.
    assert reject(manager, groups[1]).outcome == "executed"
    second = reading_of(asked(manager, other.association_id))
    name = next(g for g, p in proposals_of(reading).items() if p.id == groups[1].id)
    assert approve(manager, proposals_of(second)[name]).outcome == "executed"
    assert _refusal(ask(manager, other.association_id)) == again
    # So can one with a rule that was recorded by hand meanwhile.
    waiting = next(p for p in proposals_of(second).values() if p.status == "pending")
    by_hand = waiting.payload["rules"][0]
    hand = {**by_hand, "sheet_request_id": None}
    assert record_rules(manager, other.association_id, hand).outcome == "executed"
    asked(manager, other.association_id)
    assert _refusal(ask(manager, other.association_id)) == again
    add_document(world.admin, other)
    asked(manager, other.association_id)
    assert _refusal(ask(manager, other.association_id)) == again
    # Another reader has read none of it.
    settings.ONBOARDING_STAND_IN = False
    asked(manager, other.association_id)


# --- What the agent proposes, and what a press confirms -----------------------------------


def test_one_press_confirms_a_group_and_never_what_needs_a_person(
    world: World, commons: Commons
) -> None:
    """protects=criteria 12 to 14 and work rule 1: a press on a group records
    what was found in it, whole, and nothing that needs a person;
    fails_when=a rule with two answers or with none is in a proposal, or in
    a row after every group was confirmed; a found one is missing; a row
    names no reading or another person; or the replaced section is a source;
    no_claim=which rules are found is world/tests/test_quillmere.py's.
    """
    reading = _read(world, commons)
    proposals = proposals_of(reading)
    # One for each group: the database keeps the names in no order of ours.
    assert set(proposals) == {group.name for group in GROUPS}
    named = [
        rule["rule"]
        for proposal in proposals.values()
        for rule in proposal.payload["rules"]
    ]
    assert len(named) == len(set(named)) == FOUND
    needs_a_person = {CONTRADICTED, *NOTHING_ON}
    assert not needs_a_person & set(named)
    assert not AssociationRule.objects.exists()
    for proposal in proposals.values():
        assert proposal.proposed_by_agent_id == reading.agent_id
        assert approve(world.actors["manager"], proposal).outcome == "executed"
    rows = standing(commons.association_id)
    assert set(rows) == set(named)
    for row in rows.values():
        assert row.reading_id == reading.id
        assert row.staff_user_id == world.staff_ids["manager"]
        assert (row.document_id, row.section_number) != (
            commons.documents["declaration"],
            "4.3",
        )
    late_fee = rows["late_fee"]
    assert late_fee.number == 5_000
    assert late_fee.document_id == commons.documents["amendment"]


def test_no_level_lets_the_agent_record(world: World, commons: Commons) -> None:
    """protects=criterion 9 and work rule 2: a value is recorded by a person;
    fails_when=`auto` is accepted for the command; the agent's call is
    carried out; or an accountant's or a reader's call is;
    no_claim=what stands at `off` is test_runner.py's.
    """
    refused = set_level(world.admin, commons.association_id, "auto")
    assert refused.outcome == "rejected_invalid"
    rule = typed("late_fee", 5_000)
    outcome = record_rules(world.agent, commons.association_id, rule)
    assert outcome.outcome == "proposed"
    for role in ("accountant", "read_only"):
        outcome = record_rules(world.actors[role], commons.association_id, rule)
        assert outcome.outcome == "denied_permission", role
    assert not AssociationRule.objects.exists()


def test_a_group_that_changed_meanwhile_is_refused_whole(
    world: World, commons: Commons
) -> None:
    """protects=criteria 17 and 18: a confirmation stores all of a group or
    nothing, and none of it where a rule was recorded or a document added
    since;
    fails_when=a part of a group is stored; the refusal is another or does
    not name the rule; a rule recorded by hand is replaced; or a group
    beside it that nothing touched is refused as well;
    no_claim=two people at one moment are `test_real_commit.py`'s.
    """
    manager = world.actors["manager"]
    reading = _read(world, commons)
    proposals = proposals_of(reading)
    assert (
        record_rules(manager, commons.association_id, typed("late_fee", 7_500)).outcome
        == "executed"
    )
    outcome = approve(manager, proposals["money"])
    assert _refusal(outcome) == (REFUSED, "changed_meanwhile")
    assert "late_fee" in str(outcome.detail)
    assert set(standing(commons.association_id)) == {"late_fee"}
    assert standing(commons.association_id)["late_fee"].number == 7_500
    assert approve(manager, proposals["meetings"]).outcome == "executed"

    add_document(world.admin, commons)
    count = AssociationRule.objects.count()
    for group in ("pets_and_leasing", "upkeep"):
        outcome = approve(manager, proposals[group])
        assert _refusal(outcome) == (REFUSED, "documents_changed"), group
    assert AssociationRule.objects.count() == count
    # A person's own value names no reading, and waits for none.
    own = typed("pet_limit", 3, "count")
    assert record_rules(manager, commons.association_id, own).outcome == "executed"


def test_a_group_of_an_earlier_reading_is_refused(
    world: World, commons: Commons
) -> None:
    """protects=criterion 18: once the documents were read again, no group of
    the earlier reading can be confirmed, though no document and no rule
    changed;
    fails_when=it is confirmed, or refused by another code; a row is written;
    the later reading's own group is refused as well; or a person's call that
    names the earlier request is stored;
    no_claim=that the page offers Dismiss alone is `test_sheet_api.py`'s.
    """
    manager = world.actors["manager"]
    first = _read(world, commons)
    earlier = proposals_of(first)
    assert reject(manager, earlier["money"]).outcome == "executed"
    second = _read(world, commons)
    assert second.request_id != first.request_id
    assert second.request.document_ids == first.request.document_ids

    outcome = approve(manager, earlier["meetings"])
    assert _refusal(outcome) == (REFUSED, "reading_superseded")
    by_hand = _rule(first, "late_fee")
    outcome = record_rules(manager, commons.association_id, by_hand)
    assert _refusal(outcome) == (REFUSED, "reading_superseded")
    assert "late_fee" in str(outcome.detail)
    assert not AssociationRule.objects.exists()

    outcome = approve(manager, proposals_of(second)["meetings"])
    assert outcome.outcome == "executed", outcome
    assert {row.reading_id for row in AssociationRule.objects.all()} == {second.id}


def test_no_rule_is_recorded_as_read_where_the_sentence_denies_none(
    world: World, commons: Commons
) -> None:
    """protects=criterion 15: that no rule is set, said to have been read,
    needs a sentence that says so;
    fails_when=it is stored on a sentence that gives a value, or is refused
    by another code;
    no_claim=which sentences deny a rule is `test_rules.py`'s.
    """
    manager = world.actors["manager"]
    reading = _read(world, commons)
    rule = _rule(reading, DENIED)
    assert rule["value"]["number"] is not None
    none = {"kind": "no_rule", "number": None, "choice": None, "text": None}
    outcome = record_rules(manager, commons.association_id, {**rule, "value": none})
    assert _refusal(outcome) == (REFUSED, "denial_not_quoted")
    assert DENIED in str(outcome.detail)
    assert not AssociationRule.objects.exists()
    # The same sentence bears the value it gives.
    assert record_rules(manager, commons.association_id, rule).outcome == "executed"


def test_a_group_with_one_value_changed_says_which_were_read(
    world: World, commons: Commons
) -> None:
    """protects=criterion 17: a group confirmed with one value changed
    stores the reading on every other row and none on that one;
    fails_when=the changed value names a reading, another does not, or a
    call that says the changed value was read is stored;
    no_claim=that the page then dismisses the proposal is the page's.
    """
    manager = world.actors["manager"]
    reading = _read(world, commons)
    rules = [dict(rule) for rule in proposals_of(reading)["money"].payload["rules"]]
    changed = next(rule for rule in rules if rule["rule"] == "late_fee")
    changed["value"] = {**changed["value"], "number": 9_900}
    outcome = record_rules(manager, commons.association_id, *rules)
    assert _refusal(outcome) == (REFUSED, "value_not_quoted")
    assert not AssociationRule.objects.exists()
    changed["sheet_request_id"] = None
    assert record_rules(manager, commons.association_id, *rules).outcome == "executed"
    rows = standing(commons.association_id)
    assert rows["late_fee"].reading_id is None
    assert {row.reading_id for name, row in rows.items() if name != "late_fee"} == {
        reading.id
    }


def test_a_contradiction_is_settled_by_a_persons_choice_of_a_sentence(
    world: World, commons: Commons
) -> None:
    """protects=criterion 14: This one stands records the value a reading
    gave with its sentence, and either of the two;
    fails_when=one of the two answers is refused, or the amount of the one is
    taken with the sentence of the other;
    no_claim=what the page then shows is test_sheet_api.py's.
    """
    manager = world.actors["manager"]
    reading = _read(world, commons)
    both = [one for one in reading.stood if one["rule"] == CONTRADICTED]
    assert len(both) == 2

    def chosen(value: Any, source: Any, stands: UUID | None) -> dict[str, Any]:
        return {
            "rule": CONTRADICTED,
            "value": value,
            "source": source,
            "sheet_request_id": str(reading.request_id),
            "stands_id": None if stands is None else str(stands),
        }

    one, other = both
    mixed = chosen(one["value"], other["source"], None)
    assert _refusal(record_rules(manager, commons.association_id, mixed)) == (
        REFUSED,
        "value_not_quoted",
    )
    stands = None
    for entry in both:
        rule = chosen(entry["value"], entry["source"], stands)
        outcome = record_rules(manager, commons.association_id, rule)
        assert outcome.outcome == "executed", outcome
        row = standing(commons.association_id)[CONTRADICTED]
        assert (row.number, row.reading_id) == (entry["value"]["number"], reading.id)
        stands = row.id


def test_a_source_is_held_to_the_association_and_to_its_words(
    world: World, commons: Commons, two_companies: TwoCompanies
) -> None:
    """protects=criteria 8 and 15: a sentence is cited only from a section in
    force of the association's own documents, and as it stands there;
    fails_when=a section of another association or of another company, one
    that is not there, one an amendment replaced or a sentence that is not in
    its section is stored, or is refused by another code;
    no_claim=how a sentence is compared is agents/tests/'s.
    """
    manager = world.actors["manager"]
    declaration = str(commons.documents["declaration"])
    reading = _read(world, commons)
    good = {**_rule(reading, "late_fee"), "sheet_request_id": None}

    def refused(**source: Any) -> str | None:
        rule = {**good, "source": {**good["source"], **source}}
        return record_rules(manager, commons.association_id, rule).error_code

    assert refused(section_number="99") == "unknown_source"
    fixture = str(world.company.document_id)
    assert refused(document_id=fixture, section_number="1") == "unknown_source"
    assert refused(document_id=declaration) == "replaced_source"
    assert refused(quotation="A late fee of $1.00 is due.") == "false_quotation"
    theirs = str(two_companies.b.document_id)
    rule = {**good, "source": {**good["source"], "document_id": theirs}}
    outcome = record_rules(manager, commons.association_id, rule)
    assert outcome.outcome != "executed"
    assert not AssociationRule.objects.exists()
    assert record_rules(manager, commons.association_id, good).outcome == "executed"


def test_one_company_never_reaches_anothers_sheet(
    world: World, commons: Commons, two_companies: TwoCompanies
) -> None:
    """protects=criterion 8: a company's staff can neither ask for, record
    on, confirm nor dismiss anything of another company's sheet;
    fails_when=one of the four calls is carried out, or changes a row;
    no_claim=the reading of the sheet is test_sheet_api.py's.
    """
    reading = _read(world, commons)
    proposal = proposals_of(reading)["money"]
    other = build_world(two_companies.b)
    for outcome in (
        ask(other.admin, commons.association_id),
        record_rules(other.admin, commons.association_id, typed("late_fee", 1)),
        approve(other.admin, proposal),
        reject(other.admin, proposal),
        # A request of A's named on an association of B's own.
        record_rules(
            other.admin, other.association_id, dict(proposal.payload["rules"][0])
        ),
    ):
        assert outcome.outcome != "executed", outcome
    assert not AssociationRule.objects.exists()
    set_company(world.company.id)
    assert Proposal.objects.get(pk=proposal.id).status == "pending"
    assert SheetRequest.objects.count() == 1
    assert not AssociationRule.objects.exists()


@pytest.mark.parametrize(
    ("changed", "code"),
    [
        ({"rule": "unit_count"}, None),
        ({"rule": "no_such_rule"}, None),
        ({"value": {"kind": "cents", "number": None}}, None),
        ({"value": {"kind": "cents", "number": 1, "text": "One cent."}}, None),
        ({"value": {"kind": "text", "text": ""}}, None),
        ({"value": {"kind": "cents", "number": -1}}, None),
        ({"value": {"kind": "months", "number": 2}}, "wrong_kind"),
        ({"value": {"kind": "no_rule"}}, "wrong_kind"),
        ({"stands_id": str(uuid4())}, "changed_meanwhile"),
    ],
)
def test_a_value_is_one_its_rule_can_have(
    world: World, commons: Commons, changed: dict[str, Any], code: str | None
) -> None:
    """protects="Tables and commands": what is recorded is one of the 32
    rules with a value of a kind it may have;
    fails_when=another is stored, or one a person may give is refused;
    no_claim=the kinds of each rule are `test_rules.py`'s.
    """
    manager = world.actors["manager"]
    rule = {**typed("late_fee", 5_000), **changed}
    outcome = record_rules(manager, commons.association_id, rule)
    assert outcome.outcome == "rejected_invalid"
    if code is not None:
        assert outcome.error_code == code
    assert not AssociationRule.objects.exists()


def test_a_call_holds_the_rules_of_one_group_each_once(
    world: World, commons: Commons
) -> None:
    """protects="Tables and commands": a call is of one group;
    fails_when=rules of two groups, a rule twice or none are recorded, or a
    person's own words are refused;
    no_claim=the groups are the table's.
    """
    manager, association_id = world.actors["manager"], commons.association_id
    late_fee, grace = typed("late_fee", 5_000), typed("late_fee_grace_days", 5, "days")
    for rules in (
        (),
        (late_fee, late_fee),
        (late_fee, typed("quorum_percent", 20, "percent")),
    ):
        assert record_rules(manager, association_id, *rules).outcome == (
            "rejected_invalid"
        )
    assert not AssociationRule.objects.exists()
    words = {
        "rule": "overdue_interest_percent",
        "value": {"kind": "text", "text": "Ask the board."},
        "source": None,
        "sheet_request_id": None,
        "stands_id": None,
    }
    outcome = record_rules(manager, association_id, late_fee, grace, words)
    assert outcome.outcome == "executed", outcome
    assert outcome.result is not None
    rows = standing(association_id)
    assert outcome.result["rule_ids"] == [
        str(rows[name].id)
        for name in ("late_fee", "late_fee_grace_days", "overdue_interest_percent")
    ]


def test_the_order_of_the_rows_is_the_order_they_were_written(
    world: World, commons: Commons
) -> None:
    """protects="The row of the greatest id stands": a later row replaces an
    earlier one, and the earlier stays;
    fails_when=an earlier value stands, or a history row is gone;
    no_claim=ids of one transaction are made by the database in order.
    """
    manager, association_id = world.actors["manager"], commons.association_id
    stands: UUID | None = None
    for number in (1_000, 2_000, 1_500):
        rule = typed("late_fee", number, stands_id=stands)
        assert record_rules(manager, association_id, rule).outcome == "executed"
        stands = standing_module.standing_rows(association_id)["late_fee"].id
    row = standing_module.standing_rows(association_id)["late_fee"]
    assert row.number == 1_500
    numbers = AssociationRule.objects.order_by("id").values_list("number", flat=True)
    assert list(numbers) == [1_000, 2_000, 1_500]
    with connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM association_rule")
        assert cursor.fetchone() == (3,)
    assert RECORD == standing_module.RULES_COMMAND

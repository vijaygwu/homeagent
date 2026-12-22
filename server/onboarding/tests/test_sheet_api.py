"""The rule sheet as it is read: GET /api/associations/{id}/rule-sheet
(criteria 13, 14 and 18 to 21 of docs/specs/m5-1-association-onboarding.md),
and what Work and the Audit log say of it. Every test is rolled back.
"""

import datetime
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Proposal
from actions.tests.world import World, build_world, table_counts
from conftest import ApiClient, TwoCompanies, executed
from onboarding.models import READING_DISPOSITIONS, SheetReading
from onboarding.rules import GROUPS, SHEET_RULE_NAMES, rules_of
from onboarding.sheet_api import _STATE_OF, _THE_READERS, GroupName, RuleName
from onboarding.tests.support import (
    CONTRADICTED,
    FOUND,
    NOTHING_ON,
    RECORD,
    Commons,
    ScriptedReader,
    add_document,
    approve,
    asked,
    new_commons,
    proposals_of,
    reading_of,
    record_rules,
    reject,
    run,
    set_level,
    standing,
    typed,
)
from tenancy.context import set_company
from work.tests.support import items_of, queue, target, thing, thing_target

pytestmark = pytest.mark.django_db

Json = dict[str, Any]


@pytest.fixture
def commons(world: World) -> Commons:
    return new_commons(world.admin)


def _path(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/rule-sheet"


def _sheet(world: World, commons: Commons, client: ApiClient | None = None) -> Json:
    response = (client or world.client("read_only")).get(_path(commons.association_id))
    set_company(world.company.id)
    assert response.status_code == 200, response.content
    body: Json = response.json()
    return body


def _rows(sheet: Json) -> dict[str, Json]:
    return {row["rule"]: row for group in sheet["groups"] for row in group["rules"]}


def _groups(sheet: Json) -> dict[str, Json]:
    return {group["key"]: group for group in sheet["groups"]}


def _read(world: World, commons: Commons) -> SheetReading:
    return reading_of(asked(world.actors["manager"], commons.association_id))


def test_a_sheet_nobody_asked_for_holds_every_rule_and_no_answer(
    world: World, commons: Commons, two_companies: TwoCompanies
) -> None:
    """protects="The rule sheet" and criterion 8: every staff member reads
    the five groups with all 32 rules before anything was read, and nobody of
    another company does;
    fails_when=a rule is missing or has a state, a role is refused, another
    company's staff or nobody reads the sheet, or a kind of document that is
    there is called missing;
    no_claim=the words are the page's.
    """
    for role in ("admin", "manager", "accountant", "read_only"):
        assert _sheet(world, commons, world.client(role))["state"] == "not_asked"
    sheet = _sheet(world, commons)
    assert [group["key"] for group in sheet["groups"]] == [one.name for one in GROUPS]
    for group in sheet["groups"]:
        names = [row["rule"] for row in group["rules"]]
        assert names == [rule.name for rule in rules_of(group["key"])]
        assert group["proposal"] is None
    assert set(_rows(sheet)) == set(SHEET_RULE_NAMES)
    for row in _rows(sheet).values():
        assert (row["state"], row["standing"], row["place"]) == (None, None, "group")
        assert (row["answers"], row["open"], row["history"]) == ([], [], [])
    assert (sheet["request"], sheet["read_at"], sheet["product"]) == (None, None, [])
    assert len(sheet["documents"]) == 6 and sheet["missing_kinds"] == []
    assert not sheet["documents_changed"]

    bare = _sheet(world, Commons(world.company.association_ids[1], {}))
    assert bare["state"] == "no_documents"
    assert len(bare["missing_kinds"]) == 5 and "amendment" not in bare["missing_kinds"]

    path = _path(commons.association_id)
    assert ApiClient().get(path).status_code == 401
    assert build_world(two_companies.b).client("admin").get(path).status_code == 404
    set_company(world.company.id)
    assert world.client("admin").get(_path(uuid4())).status_code == 404


def test_what_was_read_stands_in_its_group_or_under_a_person(
    world: World, commons: Commons
) -> None:
    """protects=criteria 12 to 14: a found rule stands in its group with its
    sentence, and a contradiction with both values and neither marked;
    fails_when=the 29 are not found; one of the three others is in a group
    or in a proposal; a value has no sentence, or one that is not in its
    section; the page's homes are not beside the declaration's; or a press on
    a group is not offered;
    no_claim=what the stand-in finds is agents/tests/'s.
    """
    reading = _read(world, commons)
    sheet = _sheet(world, commons)
    assert sheet["state"] == "read" and sheet["read_at"] is not None
    assert sheet["request"]["id"] == str(reading.request_id)
    rows = _rows(sheet)
    in_a_group = {name for name, row in rows.items() if row["place"] == "group"}
    assert len(in_a_group) == FOUND
    assert set(rows) - in_a_group == {CONTRADICTED, *NOTHING_ON}
    for name in in_a_group:
        assert rows[name]["state"] in ("found", "no_rule")
        (answer,) = rows[name]["answers"]
        assert answer["sources"][0]["quotation"]
        assert not answer["sources"][0]["replaced"]
    contradicted = rows[CONTRADICTED]
    assert contradicted["state"] == "two_answers"
    assert sorted(one["value"]["number"] for one in contradicted["answers"]) == [
        2_500,
        5_000,
    ]
    for name in NOTHING_ON:
        assert (rows[name]["state"], rows[name]["answers"]) == ("nothing_found", [])
    offered = [
        rule["rule"] for group in sheet["groups"] for rule in group["proposal"]["rules"]
    ]
    assert set(offered) == in_a_group and len(offered) == FOUND
    assert all(group["proposal"]["may_confirm"] for group in sheet["groups"])
    (homes,) = [line for line in sheet["product"] if line["fact"] == "unit_count"]
    # The world of this test gave the association no home.
    assert (homes["read"]["number"], homes["recorded"]["number"]) == (84, 0)
    amended = rows["late_fee"]["answers"][0]["sources"][0]
    assert amended["amendment"] and amended["section_number"] == "4.3"


def test_what_a_person_did_is_shown_and_settles_what_needed_one(
    world: World, commons: Commons
) -> None:
    """protects=criteria 14, 18 and 19: a confirmed group shows its rows with
    who confirmed them, a chosen answer is settled with both sentences, and a
    value a person typed is shown beside another that was read later;
    fails_when=a row names nobody or is called typed where it was read; a
    settled rule still needs a person, or loses a sentence; the earlier value
    is gone; or a group nobody can confirm any more offers its press;
    no_claim=the words are the page's.
    """
    manager = world.actors["manager"]
    reading = _read(world, commons)
    proposals = proposals_of(reading)
    assert approve(manager, proposals["money"]).outcome == "executed"
    assert reject(manager, proposals["upkeep"]).outcome == "executed"
    chosen = next(one for one in reading.stood if one["rule"] == CONTRADICTED)
    rule = {
        "rule": CONTRADICTED,
        "value": chosen["value"],
        "source": chosen["source"],
        "sheet_request_id": str(reading.request_id),
        "stands_id": None,
    }
    assert record_rules(manager, commons.association_id, rule).outcome == "executed"
    quorum = typed("quorum_percent", 99, "percent")
    assert record_rules(manager, commons.association_id, quorum).outcome == "executed"

    sheet = _sheet(world, commons)
    groups, rows = _groups(sheet), _rows(sheet)
    money = groups["money"]["proposal"]
    assert (money["status"], money["may_confirm"]) == ("approved", False)
    assert money["decided_by"] and money["decided_at"]
    assert groups["upkeep"]["proposal"]["status"] == "rejected"
    meetings = groups["meetings"]["proposal"]
    assert (meetings["may_confirm"], meetings["why_not"]) == (False, "rule_recorded")
    late_fee = rows["late_fee"]["standing"]
    assert late_fee["value"]["number"] == 5_000
    assert late_fee["from_reading"]
    # The manager of this world has set no name, and reads by the address.
    assert late_fee["by"] == money["decided_by"] == world.emails["manager"]
    settled = rows[CONTRADICTED]
    assert (settled["place"], settled["state"]) == ("group", "two_answers")
    assert settled["settled"] is not None and len(settled["answers"]) == 2
    assert not rows["quorum_percent"]["standing"]["from_reading"]

    # Read again, with a document that says nothing new.
    add_document(world.admin, commons)
    changed = _sheet(world, commons)
    assert changed["documents_changed"]
    left = _groups(changed)["fines_and_approvals"]["proposal"]
    assert (left["may_confirm"], left["why_not"]) == (False, "documents_changed")
    second = _read(world, commons)
    sheet = _sheet(world, commons)
    rows = _rows(sheet)
    assert not sheet["documents_changed"]
    assert rows["quorum_percent"]["state"] == "recorded_otherwise"
    assert rows["quorum_percent"]["place"] == "person"
    assert rows[CONTRADICTED]["place"] == "group"
    # What the first reading proposed and nobody decided is left to dismiss.
    waiting = {
        str(proposal.id)
        for proposal in proposals_of(reading).values()
        if proposal.status == "pending"
    }
    assert {one["id"] for one in sheet["earlier_proposals"]} == waiting and waiting
    assert "money" not in second.proposals

    stands = standing(commons.association_id)["late_fee"].id
    later = typed("late_fee", 6_000, stands_id=stands)
    assert record_rules(manager, commons.association_id, later).outcome == "executed"
    row = _rows(_sheet(world, commons))["late_fee"]
    assert row["standing"]["value"]["number"] == 6_000
    assert [one["value"]["number"] for one in row["history"]] == [5_000]


def test_a_confirmed_rule_says_that_its_section_was_replaced(
    world: World, commons: Commons
) -> None:
    """protects=criterion 19: a value whose section an amendment replaced
    since is still shown, with that said;
    fails_when=the sheet fails, or the source is not marked;
    no_claim=which rules it changes is for a person to read.
    """
    manager = world.actors["manager"]
    reading = _read(world, commons)
    assert approve(manager, proposals_of(reading)["money"]).outcome == "executed"
    row = next(
        one
        for one in standing(commons.association_id).values()
        if one.document_id == commons.documents["declaration"]
    )
    executed(
        "record_document",
        {
            "association_id": str(commons.association_id),
            "kind": "amendment",
            "title": "Another amendment",
            "effective_date": "2024-06-01",
            "amends_document_id": str(row.document_id),
            "sections": [
                {
                    "number": row.section_number,
                    "heading": "Changed",
                    "body": "This section is replaced.",
                }
            ],
        },
        world.admin,
    )
    shown = _rows(_sheet(world, commons))[row.rule]["standing"]
    assert shown["source"]["replaced"]


def test_each_state_of_a_request_is_said(
    world: World, commons: Commons, settings: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=criterion 19: a sheet that waits, waited too long or was not
    read says so, and shows no state of a rule;
    fails_when=a state is another, or an earlier reading's states are shown
    while a later request waits or was not read; or what an earlier reading
    proposed is not said, or stands in another order than the groups;
    no_claim=the other dispositions go by one table, which the last lines
    hold to the model's list.
    """
    manager = world.actors["manager"]
    first = _read(world, commons)
    assert reject(manager, proposals_of(first)["money"]).outcome == "executed"
    settings.ONBOARDING_STAND_IN = False
    asked(manager, commons.association_id)
    sheet = _sheet(world, commons)
    assert (sheet["state"], sheet["read_at"]) == ("asked", None)
    assert {row["state"] for row in _rows(sheet).values()} == {None}
    assert [group["proposal"] for group in sheet["groups"]] == [None] * 5
    # The four that wait stand in the sheet's order.
    assert [one["group"] for one in sheet["earlier_proposals"]] == [
        one.name for one in GROUPS if one.name != "money"
    ]
    with monkeypatch.context() as patch:
        patch.setattr("onboarding.standing.ASKED_FOR", datetime.timedelta(0))
        assert _sheet(world, commons)["state"] == "overdue"
        set_level(world.admin, commons.association_id, "off")
        settings.ONBOARDING_STAND_IN = True
        asked(manager, commons.association_id)
    sheet = _sheet(world, commons)
    assert sheet["state"] == "by_hand" and sheet["read_at"] is not None
    assert {row["state"] for row in _rows(sheet).values()} == {None}
    assert set(_STATE_OF) == set(READING_DISPOSITIONS)


def test_the_sheet_says_who_reads_and_who_read(
    world: World, commons: Commons, settings: Any
) -> None:
    """protects=criterion 19: a person is told before the press whether a
    stand-in would read or nothing would, and beside the result whether a
    stand-in did;
    fails_when=`reader` is not the setting's, or names a model while none is
    built; `read_by` is the setting's
    where the stored row says another; it is given before there is a reading
    or for a request that nobody read; or a new disposition is in no list;
    no_claim=the words are the page's.
    """
    manager = world.actors["manager"]

    def said() -> tuple[str, str | None]:
        sheet = _sheet(world, commons)
        return sheet["reader"], sheet["read_by"]

    assert said() == ("stand_in", None)
    settings.ONBOARDING_STAND_IN = False
    assert said() == ("none", None)
    settings.ONBOARDING_STAND_IN = True
    _read(world, commons)
    assert said() == ("stand_in", "stand_in")

    # What was read stays the stand-in's when the setting moves, and the next
    # request is another's.
    settings.ONBOARDING_STAND_IN = False
    assert said() == ("none", "stand_in")
    add_document(world.admin, commons)
    waits = asked(manager, commons.association_id)
    assert said() == ("none", None)
    run(world, ScriptedReader(), waits)
    set_company(world.company.id)
    assert reading_of(waits).disposition == "usable"
    assert said() == ("none", "model")
    settings.ONBOARDING_STAND_IN = True
    assert said() == ("stand_in", "model")

    set_level(world.admin, commons.association_id, "off")
    add_document(world.admin, commons)
    assert _read(world, commons).disposition == "level_off"
    assert said() == ("stand_in", None)
    nobodys = {
        "level_off",
        "tag_in_text",
        "too_large",
        "documents_changed",
        "level_changed",
        "superseded",
    }
    assert _THE_READERS == set(READING_DISPOSITIONS) - nobodys


def test_a_full_sheet_asks_as_often_as_an_empty_one(
    world: World, commons: Commons
) -> None:
    """protects=criterion 20 and work rule 6: a sheet of recorded rules, with
    a history and readings, sends as many statements as one of none, and
    writes nothing;
    fails_when=a statement is sent for each rule, sentence, person or
    proposal; or a row is left behind;
    no_claim=how many statements that is.
    """
    client = world.client("read_only")

    def statements() -> int:
        with CaptureQueriesContext(connection) as captured:
            _sheet(world, commons, client)
        return len(captured.captured_queries)

    _read(world, commons)
    fresh = statements()
    manager = world.actors["manager"]
    reading = SheetReading.objects.get()
    for proposal in proposals_of(reading).values():
        assert approve(manager, proposal).outcome == "executed"
    for name, number in ((CONTRADICTED, 5_000), ("hearing_notice_days", 10)):
        kind = "cents" if name == CONTRADICTED else "days"
        rule = typed(name, number, kind)
        assert record_rules(manager, commons.association_id, rule).outcome == "executed"
    add_document(world.admin, commons)
    _read(world, commons)
    before = table_counts()
    assert statements() == fresh
    assert table_counts() == before


def test_work_and_the_log_name_the_group_and_no_word_of_it(
    world: World, commons: Commons
) -> None:
    """protects=criterion 21: a group that waits stands on Work with its
    association and its group, leading to the sheet, and the log says the
    same of each call; neither holds a value or a sentence;
    fails_when=an item is missing, leads elsewhere or names no group; or a
    sentence, a section or an amount is in a thing or an item;
    no_claim=what the log keeps of a payload is every command's.
    """
    reading = _read(world, commons)
    client = world.client("admin")
    items = [
        one
        for one in items_of(queue(client, scope="all"), "proposal")
        if one["title"] == RECORD
    ]
    set_company(world.company.id)
    assert len(items) == len(reading.proposals) == 5
    its_sheet = thing_target("rule_sheet", association_id=commons.association_id)
    assert {one["thing"]["name"] for one in items} == {one.name for one in GROUPS}
    for one in items:
        assert one["target"] == target(
            "rule_sheet", association_id=commons.association_id
        )
        assert one["thing"] == thing(
            "rule_sheet", name=one["thing"]["name"], target=its_sheet
        )
    proposal = Proposal.objects.get(pk=reading.proposals["money"])
    approve(world.actors["manager"], proposal)
    entries = client.get("/api/audit", {"limit": 50}).json()["items"]
    of_the_sheet = [
        one for one in entries if (one["thing"] or {}).get("kind") == "rule_sheet"
    ]
    # The request, its reading, five proposals, the approval and what it ran.
    assert len(of_the_sheet) >= 8
    said = str([one["thing"] for one in of_the_sheet]) + str(items)
    for entry in reading.stood:
        assert entry["source"]["quotation"] not in said
    assert "$" not in said and "quotation" not in said


def test_the_schema_names_the_rules_and_the_groups_of_the_table() -> None:
    """protects=the exported schema names each rule and each group, so the
    page's type check finds one that has no words;
    fails_when=a rule or a group is added to the table, renamed or moved and
    not in the schema;
    no_claim=what the names mean is `test_rules.py`'s.
    """
    assert get_args(RuleName) == SHEET_RULE_NAMES
    assert get_args(GroupName) == tuple(one.name for one in GROUPS)

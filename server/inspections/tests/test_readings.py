"""Five of the nine readings (docs/specs/m4-7-1-inspections.md, "Reading",
1, 2, 3, 5 and 6): what the page opens on, a round's photographs, one
photograph, and the homes and the documents the two forms choose from.
The violations' readings are `test_violation_readings.py`'s, the draft of
a notice `test_draft.py`'s and the image `test_image.py`'s.

Each reading is held to rows this file makes, with the values written
out here: names, order, counts and what is null. A staff session is
needed and every role may read; a row of another company and an unknown
id answer 404; an owner's session opens none.

The rows are one walk of the fixture's first association, which this file
gives five homes, added out of the order of their labels: three rule
lines, by three actors, one of whose sections an amendment has replaced;
three rounds, the last with no photograph; photographs with one finding,
with two, with none, with one that was taken back, one that shows a
violation put right, one a staff member added and one that was withdrawn;
and violations of each state. Every test is rolled back.
"""

import base64
import json
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest
from pytest_django.fixtures import Settings

from actions.tests.world import ROLES, World, build_world, table_counts
from conftest import ApiClient, TwoCompanies
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionRule,
)
from inspections.tests.reading import (
    MISSING,
    NOT_FOUND,
    UNAUTHORIZED,
    document,
    home,
    name_staff,
    owner_client,
    read,
    utc,
    withdraw,
)
from inspections.tests.support import (
    LAWN,
    TRASH,
    VEHICLES,
    added,
    close_as_cured,
    close_as_withdrawn,
    make_notice,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from tenancy.context import set_company

# The fixture's own words: its first association's declaration, the
# amendment that replaces the declaration's second section, and its admin.
DECLARATION = "Declaration of Alder Association 1"
AMENDMENT = "First Amendment to Declaration of Alder Association 1"
SECTION_1 = {
    "number": "1",
    "heading": "Name",
    "body": "The community is known as Alder Association 1.",
    "replaced_by": None,
}
# The second section as it stands: the amendment's body.
AMENDED_BODY = "A home may keep a cat, a dog or a caged bird."
ADMIN = "admin@alder.example.com"
# The name this file gives the manager: made up.
MANAGER = "Rowan Halloway"

FEBRUARY, MARCH, APRIL = "2025-02-10", "2025-03-10", "2025-04-07"
FILE_A = png(tail=b"A made-up file, the first.")
FILE_B = png(tail=b"A made-up file, the second.")

# What a round of the walk says of readings that were not held against a
# rule that stands: the three kinds in force, and no photograph for any,
# since the agent read none (docs/specs/m4-7-2-photograph-reading.md).
NONE_NOT_READ_AGAINST = [
    {"kind": "lawn", "photographs": 0},
    {"kind": "trash_containers", "photographs": 0},
    {"kind": "vehicles", "photographs": 0},
]

# What was seen, by the finding's name here.
SEEN = {
    "101": "The front lawn has not been mowed.",
    "102": "A trailer stands on the driveway.",
    "103v": "A boat on its trailer stands on the driveway.",
    "103l": "Weeds stand above the door's sill.",
    "105": "The lawn is overgrown across the whole yard.",
}


@dataclass(frozen=True)
class Walked:
    """The rows of the walk, each by the name this file gives it."""

    association_id: UUID
    homes: dict[str, UUID]
    rules: dict[str, UUID]
    rounds: dict[str, UUID]
    photographs: dict[str, UUID]
    findings: dict[str, UUID]
    violations: dict[str, UUID]


def _walk(world: World) -> Walked:
    """The walk this file's readings are held to. The company is left
    set."""
    name_staff(world, "manager", MANAGER)
    manager = world.actors["manager"]
    homes = {"101": world.company.unit_ids[0]}
    for label in ("104", "102", "105", "103"):
        homes[label] = home(world, label, f"{label} Alder Way")
    rules = {
        LAWN: record_rule(world, LAWN),
        TRASH: record_rule(world, TRASH, actor=system(world)),
        VEHICLES: record_rule(world, VEHICLES, section_number="2", actor=manager),
    }
    rounds = {
        "feb": start_round(world, FEBRUARY),
        "apr": start_round(world, APRIL),
        "mar": start_round(world, MARCH),
    }
    photographs: dict[str, UUID] = {}
    # February, added out of the order of the homes' labels.
    for name, label, content in (
        ("104", "104", FILE_A),
        ("103a", "103", FILE_A),
        ("101", "101", FILE_A),
        ("103b", "103", FILE_B),
        ("102", "102", FILE_A),
        ("105", "105", FILE_A),
    ):
        photographs[name] = added(system(world), rounds["feb"], homes[label], content)
    for name, label in (("105m", "105"), ("101m", "101")):
        photographs[name] = added(system(world), rounds["mar"], homes[label], FILE_B)
    # A staff member adds a file the company holds.
    photographs["102m"] = added(manager, rounds["mar"], homes["102"], FILE_A)

    found = {
        "101": record_finding(world, photographs["101"], LAWN, SEEN["101"]),
        "102": record_finding(
            world, photographs["102"], VEHICLES, SEEN["102"], actor=manager
        ),
        "103v": record_finding(world, photographs["103b"], VEHICLES, SEEN["103v"]),
        "103l": record_finding(
            world, photographs["103b"], LAWN, SEEN["103l"], actor=manager
        ),
        "105": record_finding(world, photographs["105"], LAWN, SEEN["105"]),
    }
    assert all(finding["opened"] for finding in found.values())
    violations = {
        name: UUID(finding["violation_id"]) for name, finding in found.items()
    }
    # One has a notice, one was recorded by mistake, one was put right;
    # the two of home 103 wait for a notice.
    make_notice(world, violations["101"], "2025-02-12", "2025-02-26")
    close_as_withdrawn(world, violations["102"])
    close_as_cured(world, violations["105"], photographs["105m"])
    withdraw(world, photographs["104"])
    set_company(world.company.id)
    return Walked(
        association_id=world.association_id,
        homes=homes,
        rules=rules,
        rounds=rounds,
        photographs=photographs,
        findings={name: UUID(finding["finding_id"]) for name, finding in found.items()},
        violations=violations,
    )


def _unit(walked: Walked, label: str) -> dict[str, str]:
    return {
        "id": str(walked.homes[label]),
        "label": label,
        "street": f"{label} Alder Way",
    }


def _rules_out(world: World, walked: Walked) -> list[dict[str, Any]]:
    """The three rule lines of the walk as a reading sends them, in the
    order of the kinds."""
    declaration = {"id": str(world.company.document_id), "title": DECLARATION}

    def line(kind: str, **rest: Any) -> dict[str, Any]:
        return {
            "kind": kind,
            "rule_id": str(walked.rules[kind]),
            "in_force": True,
            "document": declaration,
            "recorded_at": utc(
                InspectionRule.objects.get(pk=walked.rules[kind]).created_at
            ),
            **rest,
        }

    return [
        line("lawn", pickup_weekday=None, section=SECTION_1, recorded_by=ADMIN),
        line(
            "trash_containers",
            pickup_weekday=3,
            section=SECTION_1,
            recorded_by="system",
        ),
        line(
            "vehicles",
            pickup_weekday=None,
            section={
                "number": "2",
                "heading": "Pets",
                "body": AMENDED_BODY,
                "replaced_by": {
                    "document_id": str(world.company.amendment_id),
                    "title": AMENDMENT,
                },
            },
            recorded_by=MANAGER,
        ),
    ]


def _finding(walked: Walked, name: str, kind: str, taken_back: bool) -> dict[str, Any]:
    """A finding as a round's list sends it."""
    return {
        "id": str(walked.findings[name]),
        "kind": kind,
        "observation": SEEN[name],
        "violation_id": str(walked.violations[name]),
        "taken_back": taken_back,
    }


def _february(walked: Walked) -> list[dict[str, Any]]:
    """The photographs of February as the round's list sends them: by the
    home's label, and of one home the one added first."""

    def row(name: str, label: str, state: str, *findings: Any) -> dict[str, Any]:
        return {
            "id": str(walked.photographs[name]),
            "unit": _unit(walked, label),
            "state": state,
            "findings": list(findings),
            # No photograph of the walk was read by the agent or marked by
            # a person (docs/specs/m4-7-2-photograph-reading.md).
            "reading": None,
            "looked_at": False,
        }

    return [
        row("101", "101", "finding_recorded", _finding(walked, "101", "lawn", False)),
        # Its finding was taken back and no person has marked it since: it
        # needs a person.
        row("102", "102", "needs_person", _finding(walked, "102", "vehicles", True)),
        # Neither read nor looked at.
        row("103a", "103", "not_read"),
        row(
            "103b",
            "103",
            "finding_recorded",
            _finding(walked, "103v", "vehicles", False),
            _finding(walked, "103l", "lawn", False),
        ),
        row("105", "105", "finding_recorded", _finding(walked, "105", "lawn", False)),
    ]


def _inspections(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/inspections"


def _photographs(round_id: UUID) -> str:
    return f"/api/inspection-rounds/{round_id}/photographs"


def _photograph(photograph_id: UUID) -> str:
    return f"/api/inspection-photographs/{photograph_id}"


def _homes(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/inspection-homes"


def _documents(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/inspection-documents"


@pytest.mark.django_db
def test_what_the_page_opens_on(
    world: World, clients: dict[str, ApiClient], settings: Settings
) -> None:
    """protects=reading 1: the Inspections page opens on the rule lines
    that stand, in the words a letter would quote, the rounds and how
    many violations there are of each state;
    fails_when=the answer is not, to the value, `uploads` true, the three
    rule lines in the order lawn, trash containers, vehicles, each with
    the document it cites, its section's number, heading and body, the
    amendment's body and title where one stands in the section's place
    and null where none does, the pickup weekday for trash containers
    alone, and the label of who recorded it (an email, `system`, a name);
    the rounds with the latest day first, with 0 and 0, 3 and 0, 5 and 3,
    where a withdrawn photograph is counted nowhere and a photograph with
    two findings or with a finding taken back is counted once or not at
    all; and 2 violations to notice, 1 noticed and 2 closed; or an
    association with no line and no round is not answered three empty
    things; or a line recorded again and not in force is not the one
    shown for its kind; or `uploads` is not false on a copy that takes in
    none;
    no_claim=one walk, read by a read-only member; `recorded_at` is held
    to the time the row itself holds, read from the row.
    """
    walked = _walk(world)
    client = clients["read_only"]

    assert read(client, _inspections(walked.association_id)) == {
        "uploads": True,
        "rules": _rules_out(world, walked),
        "rounds": [
            {
                "id": str(walked.rounds["apr"]),
                "walked_on": APRIL,
                "photographs": 0,
                "with_finding": 0,
            },
            {
                "id": str(walked.rounds["mar"]),
                "walked_on": MARCH,
                "photographs": 3,
                "with_finding": 0,
            },
            {
                "id": str(walked.rounds["feb"]),
                "walked_on": FEBRUARY,
                "photographs": 5,
                "with_finding": 3,
            },
        ],
        "violations": {"to_notice": 2, "noticed": 1, "closed": 2},
    }
    # The fixture's second association has no line, no round and no
    # violation.
    assert read(client, _inspections(world.company.association_ids[1])) == {
        "uploads": True,
        "rules": [],
        "rounds": [],
        "violations": {"to_notice": 0, "noticed": 0, "closed": 0},
    }

    # A line recorded again stands in the first one's place, in force or
    # not, and the other two are as they were.
    again = record_rule(world, LAWN, section_number="2", in_force=False)
    after = read(client, _inspections(walked.association_id))
    expected = _rules_out(world, walked)
    assert after["rules"] == [
        {
            **expected[2],
            "kind": "lawn",
            "rule_id": str(again),
            "in_force": False,
            "recorded_by": ADMIN,
            "recorded_at": utc(InspectionRule.objects.get(pk=again).created_at),
        },
        *expected[1:],
    ]
    # One photograph's reading names the kinds in force alone.
    shown = read(client, _photograph(walked.photographs["103a"]))
    assert shown["rules"] == expected[1:]

    settings.PHOTOGRAPH_UPLOADS = False
    assert read(client, _inspections(walked.association_id))["uploads"] is False


@pytest.mark.django_db
def test_a_rounds_photographs_in_their_two_states(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=reading 2: a round's list shows each photograph that is
    not withdrawn once, with its home and what was found on it, and its
    filter and its counts go by the photograph's one state;
    fails_when=the list of February is not, to the value, its round, the
    counts 5 in all, 3 with a finding recorded, 1 that needs a person and
    1 not read, and the five photographs by the home's label and then the
    id (101, 102, the first of 103, the second of 103, 105), each with
    its home's label and street, its state and its findings in the order
    they were recorded; the photograph whose finding was taken back does
    not show that finding with `taken_back` and stand under
    `needs_person`; the withdrawn photograph is shown or counted; a
    `state` gives other rows than those of that state, or other counts
    than the round's; or a round with no photograph is not answered an
    empty list and a zero for each count;
    no_claim=one round of five photographs on one page; the paging is the
    next test's.
    """
    walked = _walk(world)
    client = clients["accountant"]
    february = _february(walked)
    whole = {
        "round": {
            "id": str(walked.rounds["feb"]),
            "association_id": str(walked.association_id),
            "walked_on": FEBRUARY,
        },
        "counts": {
            "all": 5,
            "finding_proposed": 0,
            "finding_recorded": 3,
            "needs_person": 1,
            "nothing_found": 0,
            "not_read": 1,
        },
        "not_read_against": NONE_NOT_READ_AGAINST,
        "next_cursor": None,
    }
    url = _photographs(walked.rounds["feb"])

    assert read(client, url) == {**whole, "items": february}
    assert read(client, url, {"state": "finding_recorded"}) == {
        **whole,
        "items": [february[0], february[3], february[4]],
    }
    assert read(client, url, {"state": "needs_person"}) == {
        **whole,
        "items": [february[1]],
    }
    assert read(client, url, {"state": "not_read"}) == {
        **whole,
        "items": [february[2]],
    }
    for state in ("finding_proposed", "nothing_found"):
        assert read(client, url, {"state": state}) == {**whole, "items": []}
    assert [item["unit"]["label"] for item in read(client, url)["items"]] == [
        "101",
        "102",
        "103",
        "103",
        "105",
    ]
    assert str(walked.photographs["104"]) not in json.dumps(read(client, url))

    assert read(client, _photographs(walked.rounds["apr"])) == {
        "round": {
            "id": str(walked.rounds["apr"]),
            "association_id": str(walked.association_id),
            "walked_on": APRIL,
        },
        "counts": {
            "all": 0,
            "finding_proposed": 0,
            "finding_recorded": 0,
            "needs_person": 0,
            "nothing_found": 0,
            "not_read": 0,
        },
        "not_read_against": NONE_NOT_READ_AGAINST,
        "items": [],
        "next_cursor": None,
    }


def _cursor(values: list[Any]) -> str:
    """A cursor as a client could make one up: the base64url of a JSON
    array, without padding."""
    raw = json.dumps(values, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


@pytest.mark.django_db
def test_a_rounds_photographs_page_by_page(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=reading 2: **Load more** shows every photograph of a
    round once, whatever the size of a page, and a request the reading
    cannot read is refused and not guessed at;
    fails_when=for a page of 1, 2, 3 or 4, with no `state` or with one of
    the three that have a row, the pages followed by their cursors do not
    hold exactly the rows of that state in their order, with no row twice
    and none missing, a page but the last is not full, the last gives a
    cursor, or a page gives other counts than the round's; a page of
    exactly the rows there are gives a cursor; or a `state` that is no
    state, an empty one, a limit of 0 or 201, or a cursor that is no
    cursor is answered anything but 422, or writes a row;
    no_claim=five photographs, two of them of one home, so that a page
    ends between two rows of one label; a list that changes between two
    pages is not shown.
    """
    walked = _walk(world)
    client = clients["manager"]
    url = _photographs(walked.rounds["feb"])
    february = _february(walked)
    rows = {
        None: february,
        "finding_recorded": [february[0], february[3], february[4]],
        "needs_person": [february[1]],
        "not_read": [february[2]],
    }

    for state, expected in rows.items():
        for limit in (1, 2, 3, 4):
            query: dict[str, Any] = {"limit": limit}
            if state is not None:
                query["state"] = state
            seen: list[dict[str, Any]] = []
            pages = 0
            while True:
                page = read(client, url, query)
                pages += 1
                assert page["counts"] == {
                    "all": 5,
                    "finding_proposed": 0,
                    "finding_recorded": 3,
                    "needs_person": 1,
                    "nothing_found": 0,
                    "not_read": 1,
                }
                seen += page["items"]
                if page["next_cursor"] is None:
                    break
                assert len(page["items"]) == limit, (state, limit)
                query = {**query, "cursor": page["next_cursor"]}
                assert pages < 10
            assert seen == expected, (state, limit)
            assert pages == -(-len(expected) // limit), (state, limit)
    # A page of exactly the rows there are is the last.
    assert read(client, url, {"limit": 5})["next_cursor"] is None
    assert read(client, url, {"limit": 200})["items"] == february
    # An empty cursor is no cursor.
    assert read(client, url, {"cursor": ""})["items"] == february
    # "All" and "Not finished" are the filter's own two choices: every
    # row, and the three states of a photograph that is not finished.
    assert read(client, url, {"state": "all"})["items"] == february
    assert read(client, url, {"state": "unfinished"})["items"] == [
        february[1],
        february[2],
    ]

    set_company(world.company.id)
    before = table_counts()
    for bad in (
        "state=withdrawn",
        # The first piece's state that is gone.
        "state=no_finding",
        "state=",
        "limit=0",
        "limit=201",
        "limit=two",
        "cursor=%%%",
        f"cursor={_cursor(['101'])}",
        f"cursor={_cursor(['101', 'no-id'])}",
        f"cursor={_cursor(['101', str(MISSING), 3])}",
        f"cursor={_cursor([])}",
    ):
        response = client.client.get(f"{url}?{bad}")
        assert response.status_code == 422, (bad, response.content)
        assert isinstance(response.json()["detail"], list), bad
    set_company(world.company.id)
    assert table_counts() == before


def _added(photograph_id: UUID) -> str:
    return utc(InspectionPhotograph.objects.get(pk=photograph_id).created_at)


def _recorded(finding_id: UUID) -> str:
    return utc(InspectionFinding.objects.get(pk=finding_id).created_at)


@pytest.mark.django_db
def test_one_photograph(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=reading 3: a person who opens a photograph sees whose
    home it is of and when, what was found on it and by whom, the rules
    in force it can be held to, the home's open violations a finding
    would be added to, and whether it may still be withdrawn;
    fails_when=the photograph with two findings is not answered, to the
    value, with its round and day, its home, 8 by 6, its count of bytes,
    `system` and the time it was added, its two findings in the order
    they were recorded, each with its kind, its words, its violation,
    whether it was taken back and the label of who recorded it, the three
    rule lines in force, the home's two open violations in the order of
    the kinds and not of their opening, each with `to_notice` and the day
    first seen, and `may_withdraw` false; a finding that was taken back
    is not marked so, or keeps its photograph's violation open; a
    violation with a notice does not read `noticed`, or a closed one is
    among the open; a photograph a staff member added does not name that
    person; or `may_withdraw` is true for a photograph with a finding,
    taken back or not, or one a closing names, or false for one that
    holds neither;
    no_claim=the nine photographs of the walk, read by a read-only
    member; a notice names the photograph of its latest sighting, which
    holds a finding, so no photograph here is kept by a notice alone.
    """
    walked = _walk(world)
    client = clients["read_only"]
    rules = _rules_out(world, walked)
    february = {
        "id": str(walked.rounds["feb"]),
        "association_id": str(walked.association_id),
        "walked_on": FEBRUARY,
    }
    march = {**february, "id": str(walked.rounds["mar"]), "walked_on": MARCH}
    # The two violations of home 103 that wait: the lawn's before the
    # vehicles', though the vehicles' was opened first.
    of_103 = [
        {
            "id": str(walked.violations["103l"]),
            "kind": "lawn",
            "status": "to_notice",
            "first_seen": FEBRUARY,
        },
        {
            "id": str(walked.violations["103v"]),
            "kind": "vehicles",
            "status": "to_notice",
            "first_seen": FEBRUARY,
        },
    ]
    of_101 = [
        {
            "id": str(walked.violations["101"]),
            "kind": "lawn",
            "status": "noticed",
            "first_seen": FEBRUARY,
        }
    ]

    def finding(name: str, kind: str, taken_back: bool, by: str) -> dict[str, Any]:
        return {
            **_finding(walked, name, kind, taken_back),
            "recorded_by": by,
            "recorded_at": _recorded(walked.findings[name]),
        }

    def shown(
        name: str,
        label: str,
        walked_in: dict[str, str],
        content: bytes,
        findings: list[dict[str, Any]],
        open_violations: list[dict[str, Any]],
        may_withdraw: bool,
        added_by: str = "system",
        state: str = "not_read",
    ) -> dict[str, Any]:
        return {
            "id": str(walked.photographs[name]),
            "round": walked_in,
            "unit": _unit(walked, label),
            "width": 8,
            "height": 6,
            "byte_count": len(content),
            "added_by": added_by,
            "added_at": _added(walked.photographs[name]),
            # The state the round's list gives the photograph. The agent
            # read none of the walk, no proposal was made on one and no
            # person marked one
            # (docs/specs/m4-7-2-photograph-reading.md).
            "state": state,
            "reading": None,
            "proposals": [],
            "rejected": [],
            "look": None,
            "findings": findings,
            "rules": rules,
            "open_violations": open_violations,
            "may_withdraw": may_withdraw,
        }

    expected = {
        "103b": shown(
            "103b",
            "103",
            february,
            FILE_B,
            [
                finding("103v", "vehicles", False, ADMIN),
                finding("103l", "lawn", False, MANAGER),
            ],
            of_103,
            False,
            state="finding_recorded",
        ),
        # No finding and named by nothing: it may be withdrawn.
        "103a": shown("103a", "103", february, FILE_A, [], of_103, True),
        "101": shown(
            "101",
            "101",
            february,
            FILE_A,
            [finding("101", "lawn", False, ADMIN)],
            of_101,
            False,
            state="finding_recorded",
        ),
        "101m": shown("101m", "101", march, FILE_B, [], of_101, True),
        # A finding that was taken back still keeps its photograph, and
        # its violation is closed.
        "102": shown(
            "102",
            "102",
            february,
            FILE_A,
            [finding("102", "vehicles", True, MANAGER)],
            [],
            False,
            # Taken back, and no person has marked it since.
            state="needs_person",
        ),
        "102m": shown("102m", "102", march, FILE_A, [], [], True, added_by=MANAGER),
        # Its violation was put right: the finding stands, and nothing is
        # open.
        "105": shown(
            "105",
            "105",
            february,
            FILE_A,
            [finding("105", "lawn", False, ADMIN)],
            [],
            False,
            state="finding_recorded",
        ),
        # The photograph a closing names holds no finding, and stays.
        "105m": shown("105m", "105", march, FILE_B, [], [], False),
    }
    for name, answer in expected.items():
        assert read(client, _photograph(walked.photographs[name])) == answer, name
    assert FILE_A != FILE_B and len(FILE_A) != len(FILE_B)
    # The withdrawn one has no reading.
    gone = client.get(_photograph(walked.photographs["104"]))
    assert (gone.status_code, gone.json()) == (404, NOT_FOUND)


@pytest.mark.django_db
def test_the_homes_and_the_documents_the_forms_choose_from(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=readings 5 and 6: the form that adds a photograph lists
    every home of the association and no other, and the form that records
    a rule line every document with its sections;
    fails_when=the homes are not the association's five by label, each
    with its id, its label and its street, though they were made in
    another order, or hold a home of the second association; the
    documents are not the declaration, the rules and the amendment, in
    the order the documents' own list has them, each with its title and
    the numbers and headings of its sections in the order of the document
    and not of their numbers; or the second association is not answered
    its one home and no document;
    no_claim=one association of five homes and three documents; a
    section's body is not sent here, and is not asked for.
    """
    walked = _walk(world)
    rules = document(
        world,
        "rules",
        "Rules of Alder Association 1",
        "2021-06-01",
        [
            ("10", "Trash", "Bins are kept out of sight but on pickup day."),
            ("9", "Parking", "No trailer is kept on a driveway."),
            ("2.1", "Lawns", "Each owner keeps the lawn of the lot mowed."),
        ],
    )
    set_company(world.company.id)
    client = clients["read_only"]

    assert read(client, _homes(walked.association_id)) == {
        "items": [_unit(walked, label) for label in ("101", "102", "103", "104", "105")]
    }
    assert read(client, _homes(world.company.association_ids[1])) == {
        "items": [
            {
                "id": str(world.company.unit_ids[1]),
                "label": "201",
                "street": "201 Alder Way",
            }
        ]
    }

    listed = read(client, _documents(walked.association_id))
    assert listed == {
        "items": [
            {
                "id": str(world.company.document_id),
                "title": DECLARATION,
                "sections": [
                    {"number": "1", "heading": "Name"},
                    {"number": "2", "heading": "Pets"},
                ],
            },
            {
                "id": str(rules),
                "title": "Rules of Alder Association 1",
                "sections": [
                    {"number": "10", "heading": "Trash"},
                    {"number": "9", "heading": "Parking"},
                    {"number": "2.1", "heading": "Lawns"},
                ],
            },
            {
                "id": str(world.company.amendment_id),
                "title": AMENDMENT,
                "sections": [{"number": "2", "heading": "Pets"}],
            },
        ]
    }
    # The order is the documents' own list's.
    of_the_documents = read(
        client, f"/api/associations/{walked.association_id}/documents"
    )
    assert [item["id"] for item in listed["items"]] == [
        item["id"] for item in of_the_documents["items"]
    ]
    assert read(client, _documents(world.company.association_ids[1])) == {"items": []}


@pytest.mark.django_db
def test_every_role_reads_and_no_other_session_does(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=the rule of "Reading": a staff session is needed and
    every role may read; a row of another company and an unknown id
    answer 404; and an owner's session opens none of the readings (portal
    rule 2);
    fails_when=one of the five readings answers a role anything but 200
    with the body the admin is given; answers an id no row has, or the
    id of another company's association, round or photograph, anything
    but 404 `not found`; answers a request with no session, or with the
    session of the owner of the very home, anything but 401
    `Unauthorized`; or the other company's own staff are not answered
    their row, so that the 404 would be the id's fault;
    no_claim=the five readings of this file, each at one address of this
    company and one of another; the other four readings have the same
    test in their own files.
    """
    walked = _walk(world)
    other = build_world(two_companies.b)
    record_rule(other, LAWN)
    their_round = start_round(other, FEBRUARY)
    their_photograph = added(
        system(other), their_round, other.company.unit_ids[0], FILE_A
    )
    their_client = other.client("read_only")
    set_company(world.company.id)

    # Each reading: its address for a row of this company, for an id no
    # row has, and for the other company's row.
    readings = [
        (
            _inspections(walked.association_id),
            _inspections(MISSING),
            _inspections(other.association_id),
        ),
        (
            _photographs(walked.rounds["feb"]),
            _photographs(MISSING),
            _photographs(their_round),
        ),
        (
            _photograph(walked.photographs["103b"]),
            _photograph(MISSING),
            _photograph(their_photograph),
        ),
        (
            _homes(walked.association_id),
            _homes(MISSING),
            _homes(other.association_id),
        ),
        (
            _documents(walked.association_id),
            _documents(MISSING),
            _documents(other.association_id),
        ),
    ]
    owner = owner_client(world)
    for mine, unknown, theirs in readings:
        answer = read(clients["admin"], mine)
        for role in ROLES:
            assert read(clients[role], mine) == answer, (role, mine)
            for url in (unknown, theirs):
                response = clients[role].get(url)
                assert response.status_code == 404, (role, url)
                assert response.json() == NOT_FOUND, (role, url)
        for who, client in (("nobody", ApiClient()), ("an owner", owner)):
            for url in (mine, unknown, theirs):
                response = client.get(url)
                assert response.status_code == 401, (who, url)
                assert response.json() == UNAUTHORIZED, (who, url)
        # The other company's staff read their own row, and not this
        # company's.
        assert their_client.get(theirs).status_code == 200, theirs
        assert their_client.get(mine).status_code == 404, mine
    assert owner.get("/api/portal/me").status_code == 200

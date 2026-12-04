"""The two readings of violations (docs/specs/m4-7-1-inspections.md,
"Reading", 7 and 8): the violations of an association, and one violation.

The list is held to twelve violations this file makes, of every status,
in the order the spec gives: those that are not closed first, those with
no notice by the day first seen, then those with one by the day its
latest notice gives to put it right, the earliest first; the closed after
them, the one closed last first. Of two with one day the home's label
decides, and then the id. One violation is held to its home, its rule, its
sightings in the order of their rounds' days, its notices, its closing and
the later photographs of its home, with the pickup day marked for trash
containers.

The homes are made out of the order of their labels and the violations
opened out of the order they are listed in, so that no order here is the
order of the ids by chance. Every test is rolled back.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import ROLES, World, build_world, table_counts
from conftest import ApiClient, TwoCompanies, executed
from inspections.models import (
    InspectionFinding,
    InspectionRule,
    ViolationClosing,
    ViolationNotice,
)
from inspections.tests.reading import (
    MISSING,
    NOT_FOUND,
    UNAUTHORIZED,
    home,
    letter_digest,
    name_staff,
    owner_client,
    pages,
    read,
    utc,
    withdraw,
)
from inspections.tests.support import (
    CLOSE,
    LAWN,
    NOTICE,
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

DECLARATION = "Declaration of Alder Association 1"
ADMIN = "admin@alder.example.com"
# The name this file gives the manager: made up.
MANAGER = "Rowan Halloway"

JANUARY, FEBRUARY, MARCH = "2025-01-15", "2025-02-10", "2025-03-10"
FILE = png(tail=b"A made-up file.")
OTHER_FILE = png(tail=b"Another made-up file.")

# What was seen, by the name this file gives the finding: the letter of
# its violation, and `a0` for the first violation's sighting of January.
SEEN = {
    "a": "The front lawn has not been mowed.",
    "a0": "Weeds stand in the front lawn.",
    "b": "The lawn is overgrown beside the walk.",
    "c": "A trailer stands on the driveway.",
    "d": "Grass stands above the door's sill.",
    "e": "A boat on its trailer stands on the driveway.",
    "f": "The lawn is overgrown across the whole yard.",
    "g": "Weeds stand above the door's sill.",
    "h": "A car stands on the lawn.",
    "i": "The front lawn is not kept.",
    "j": "A car stands across the walk.",
    "k": "The lawn has not been mowed.",
    "l": "A trailer stands beside the garage.",
}

# The letter the manager makes for the violation `f`, written out: the
# first notice about the lawn of home 105, seen in February.
LETTER_F = """Alder Management
On behalf of Alder Association 1

February 12, 2025

To the owner of 105, 105 Alder Way, Springfield 00000

Notice 1 about the lawn

On February 10, 2025, during an inspection of the community, this was seen at the home: The lawn is overgrown across the whole yard.

Declaration of Alder Association 1, section 1, Name, says:

The community is known as Alder Association 1.

Please put this right by March 31, 2025.

If you have put it right already, or if you believe this notice is a mistake, contact Alder Management."""


@dataclass(frozen=True)
class Listed:
    """The rows of this file's ground, each by the name the file gives
    it."""

    association_id: UUID
    homes: dict[str, UUID]
    rounds: dict[str, UUID]
    # By the round's name and the home's label.
    photographs: dict[tuple[str, str], UUID]
    findings: dict[str, UUID]
    violations: dict[str, UUID]
    lawn_rule: UUID


def _ground(world: World) -> Listed:
    """Twelve violations of the fixture's first association, `a` to `l`,
    named in the order the list has them under `all`. The company is left
    set."""
    name_staff(world, "manager", MANAGER)
    manager = world.actors["manager"]
    homes = {"101": world.company.unit_ids[0]}
    for label in ("106", "103", "108", "102", "105", "104", "107"):
        homes[label] = home(world, label, f"{label} Alder Way")
    lawn_rule = record_rule(world, LAWN)
    record_rule(world, VEHICLES, section_number="2")
    record_rule(world, TRASH)
    rounds = {
        "feb": start_round(world, FEBRUARY),
        "jan": start_round(world, JANUARY),
        "mar": start_round(world, MARCH),
    }
    photographs = {
        (walked, label): added(system(world), rounds[walked], homes[label], FILE)
        for walked, labels in (
            ("jan", ("101", "103", "104", "106", "108")),
            ("feb", ("101", "102", "103", "104", "105", "107")),
            ("mar", ("101", "104")),
        )
        for label in labels
    }
    findings: dict[str, UUID] = {}
    violations: dict[str, UUID] = {}
    # In the order they are recorded, which is not the order of the list:
    # the name, the round, the home, the kind and who records it.
    for name, walked, label, kind, actor in (
        ("j", "jan", "103", VEHICLES, None),
        ("k", "jan", "104", LAWN, None),
        ("g", "jan", "106", LAWN, None),
        ("i", "jan", "108", LAWN, None),
        ("d", "feb", "103", LAWN, None),
        ("c", "feb", "102", VEHICLES, None),
        ("b", "feb", "102", LAWN, None),
        # February's sighting is recorded before January's, which is
        # added to the violation it opened.
        ("a", "feb", "101", LAWN, manager),
        ("a0", "jan", "101", LAWN, None),
        ("h", "feb", "107", VEHICLES, None),
        ("f", "feb", "105", LAWN, None),
        ("l", "feb", "101", VEHICLES, None),
        ("e", "mar", "104", VEHICLES, None),
    ):
        found = record_finding(
            world, photographs[(walked, label)], kind, SEEN[name], actor
        )
        findings[name] = UUID(found["finding_id"])
        if name == "a0":
            assert found["opened"] is False
            assert UUID(found["violation_id"]) == violations["a"]
        else:
            assert found["opened"] is True
            violations[name] = UUID(found["violation_id"])

    # The notices: two for `g`, whose second gives the latest day of all
    # to put it right, and one for `i`, `k`, `h` and `f`; `f`'s is the
    # manager's, made from the letter written out above.
    make_notice(world, violations["g"], "2025-01-17", "2025-01-31")
    make_notice(world, violations["i"], "2025-01-17", "2025-01-20")
    make_notice(world, violations["k"], "2025-01-17", "2025-01-31")
    make_notice(world, violations["h"], "2025-02-12", "2025-03-31")
    executed(
        NOTICE,
        {
            "violation_id": str(violations["f"]),
            "notice_date": "2025-02-12",
            "cure_by": "2025-03-31",
            "letter_sha256": letter_digest(LETTER_F, photographs[("feb", "105")]),
        },
        manager,
    )
    make_notice(world, violations["g"], "2025-02-20", "2025-04-15")
    # The closings, in this order: `j` first and `l` last.
    close_as_withdrawn(world, violations["j"])
    close_as_cured(world, violations["k"], photographs[("feb", "104")])
    executed(
        CLOSE,
        {
            "violation_id": str(violations["l"]),
            "reason": "withdrawn",
            "note": "The trailer is a neighbour's.",
        },
        manager,
    )
    set_company(world.company.id)
    return Listed(
        association_id=world.association_id,
        homes=homes,
        rounds=rounds,
        photographs=photographs,
        findings=findings,
        violations=violations,
        lawn_rule=lawn_rule,
    )


def _unit(listed: Listed, label: str) -> dict[str, str]:
    return {
        "id": str(listed.homes[label]),
        "label": label,
        "street": f"{label} Alder Way",
    }


def _closed_at(violation_id: UUID) -> str:
    return utc(ViolationClosing.objects.get(violation_id=violation_id).created_at)


def _items(listed: Listed) -> dict[str, dict[str, Any]]:
    """The twelve violations as the list sends them, by name, written
    out."""

    def item(
        name: str,
        label: str,
        kind: str,
        status: str,
        first_seen: str,
        last_seen: str,
        sightings: int = 1,
        notice: tuple[int, str, str] | None = None,
        closed: str | None = None,
    ) -> dict[str, Any]:
        return {
            "id": str(listed.violations[name]),
            "unit": _unit(listed, label),
            "kind": kind,
            "status": status,
            "first_seen": first_seen,
            "last_seen": last_seen,
            "sightings": sightings,
            "notice": (
                None
                if notice is None
                else {
                    "number": notice[0],
                    "notice_date": notice[1],
                    "cure_by": notice[2],
                }
            ),
            "closed": (
                None
                if closed is None
                else {"reason": closed, "at": _closed_at(listed.violations[name])}
            ),
        }

    return {
        # No notice: by the day first seen, then the label, then the id.
        "a": item("a", "101", "lawn", "to_notice", JANUARY, FEBRUARY, sightings=2),
        "c": item("c", "102", "vehicles", "to_notice", FEBRUARY, FEBRUARY),
        "b": item("b", "102", "lawn", "to_notice", FEBRUARY, FEBRUARY),
        "d": item("d", "103", "lawn", "to_notice", FEBRUARY, FEBRUARY),
        "e": item("e", "104", "vehicles", "to_notice", MARCH, MARCH),
        # A notice: by the day the latest gives to put it right.
        "i": item(
            "i",
            "108",
            "lawn",
            "noticed",
            JANUARY,
            JANUARY,
            notice=(1, "2025-01-17", "2025-01-20"),
        ),
        "f": item(
            "f",
            "105",
            "lawn",
            "noticed",
            FEBRUARY,
            FEBRUARY,
            notice=(1, "2025-02-12", "2025-03-31"),
        ),
        "h": item(
            "h",
            "107",
            "vehicles",
            "noticed",
            FEBRUARY,
            FEBRUARY,
            notice=(1, "2025-02-12", "2025-03-31"),
        ),
        "g": item(
            "g",
            "106",
            "lawn",
            "noticed",
            JANUARY,
            JANUARY,
            notice=(2, "2025-02-20", "2025-04-15"),
        ),
        # Closed: the one closed last first.
        "l": item(
            "l", "101", "vehicles", "withdrawn", FEBRUARY, FEBRUARY, closed="withdrawn"
        ),
        "k": item(
            "k",
            "104",
            "lawn",
            "cured",
            JANUARY,
            JANUARY,
            notice=(1, "2025-01-17", "2025-01-31"),
            closed="cured",
        ),
        "j": item(
            "j", "103", "vehicles", "withdrawn", JANUARY, JANUARY, closed="withdrawn"
        ),
    }


# The order of the list under each `status`, by the violations' names.
ORDER = {
    "all": "acbdeifhglkj",
    "open": "acbdeifhg",
    "to_notice": "acbde",
    "noticed": "ifhg",
    "closed": "lkj",
}


def _violations(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/violations"


def _violation(violation_id: UUID) -> str:
    return f"/api/violations/{violation_id}"


@pytest.mark.django_db
def test_the_violations_in_the_order_the_spec_gives(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=reading 7: a person who opens the violations sees first
    what waits longest for a notice, then what is to be put right
    soonest, and the closed last, each with its home, its kind, its
    status, the days it was first and last seen, its latest notice and
    its closing;
    fails_when=under `all` the twelve are not, to the value, in this
    order: the five with no notice by the day first seen (January's,
    then February's three by the home's label and, of one home's two, by
    the id, then March's), the four with a notice by the day the latest
    notice gives to put it right (one whose day is before every day
    first seen still after the five; two of one day by the label; the
    one with two notices by its second and not its first), and the three
    closed, the one closed last first; `first_seen`, `last_seen` and
    `sightings` are not those of the findings' rounds; `notice` is not
    the latest, or is dropped once the violation is closed; `closed` is
    not null for an open one, or does not hold the reason and the time of
    the closing; a `status` gives other rows than those of that status in
    that order, or `open` is not what a request with no `status` is
    answered; or an association with no violation is not answered an
    empty list;
    no_claim=twelve violations of one association on one page, read by
    an accountant; the mark of what is overdue is the page's, by its own
    day, and no reading's.
    """
    listed = _ground(world)
    items = _items(listed)
    client = clients["accountant"]
    url = _violations(listed.association_id)

    for status, order in ORDER.items():
        assert read(client, url, {"status": status}) == {
            "items": [items[name] for name in order],
            "next_cursor": None,
        }, status
    assert read(client, url) == read(client, url, {"status": "open"})
    # The second association of the company has none.
    assert read(client, _violations(world.company.association_ids[1])) == {
        "items": [],
        "next_cursor": None,
    }
    # The orders above are not the order the violations were opened in.
    opened = sorted(listed.violations, key=lambda name: listed.violations[name])
    assert "".join(opened) == "jkgidcbahfle"


@pytest.mark.django_db
def test_the_violations_page_by_page(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=reading 7: **Load more** shows every violation once and
    in the list's order, whatever the size of a page and wherever a page
    ends: among those with no notice, between them and those with one,
    among the closed;
    fails_when=for each of the five values of `status` and a page of 1,
    2, 3, 4, 5 or 7, the pages followed by their cursors do not hold
    exactly the rows of that status in the list's order, with no row
    twice and none missing; a page but the last is not full; a page of
    exactly the rows there are gives a cursor; or a `status` that is none
    of the five, an empty one, a limit of 0 or 201, or a cursor that is
    no cursor is answered anything but 422, or writes a row;
    no_claim=twelve violations; a list that changes between two pages is
    not shown.
    """
    listed = _ground(world)
    items = _items(listed)
    client = clients["manager"]
    url = _violations(listed.association_id)

    for status, order in ORDER.items():
        expected = [items[name] for name in order]
        for limit in (1, 2, 3, 4, 5, 7):
            read_pages = pages(client, url, {"status": status}, limit)
            assert [row for page in read_pages for row in page] == expected, (
                status,
                limit,
            )
            assert len(read_pages) == -(-len(expected) // limit), (status, limit)
    assert read(client, url, {"status": "all", "limit": 12})["next_cursor"] is None
    assert read(client, url, {"status": "all", "limit": 11})["next_cursor"] is not None
    assert read(client, url, {"cursor": ""}) == read(client, url)

    set_company(world.company.id)
    before = table_counts()
    for bad in (
        "status=cured",
        "status=withdrawn",
        "status=",
        "status=OPEN",
        "limit=0",
        "limit=201",
        "cursor=%%%",
        "cursor=WzFd",
        "cursor=bm90IGEgY3Vyc29y",
    ):
        response = client.client.get(f"{url}?{bad}")
        assert response.status_code == 422, (bad, response.content)
        assert isinstance(response.json()["detail"], list), bad
    set_company(world.company.id)
    assert table_counts() == before


def _picture(listed: Listed, walked: str, label: str) -> dict[str, Any]:
    """A photograph as one violation's reading sends it."""
    return {
        "id": str(listed.photographs[(walked, label)]),
        "round_id": str(listed.rounds[walked]),
        "walked_on": {"jan": JANUARY, "feb": FEBRUARY, "mar": MARCH}[walked],
        "width": 8,
        "height": 6,
    }


@pytest.mark.django_db
def test_one_violation(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=reading 8: a person who opens a violation sees the rule
    it is held to, in the words a letter would quote, every sighting in
    the order the home was walked, every notice as it was made, and how
    it ended;
    fails_when=the violation with two sightings is not answered, to the
    value, with its home, `lawn`, `to_notice`, the lawn's rule line with
    its section's words, January's sighting before February's though it
    was recorded after it, each with its finding, its photograph, the
    round's day, the observation and the label of who recorded it, no
    notice, no closing, and March's photograph of the home as the one
    later photograph; a violation's notices are not in the order of their
    numbers, each with its two days, the letter as stored, the photograph
    of the sighting it reports and who made it, `system` or a name; the
    manager's notice does not hold the letter written out in this file;
    a closing does not hold its reason, the photograph that shows it put
    right or none, its note and who closed it; or a closed violation
    still has later photographs;
    no_claim=five of the twelve violations, read by a read-only member;
    the letters' words are the notice's own tests'; the pickup day is the
    next test's.
    """
    listed = _ground(world)
    client = clients["read_only"]
    rule = InspectionRule.objects.get(pk=listed.lawn_rule)
    lawn = {
        "kind": "lawn",
        "rule_id": str(listed.lawn_rule),
        "in_force": True,
        "pickup_weekday": None,
        "document": {"id": str(world.company.document_id), "title": DECLARATION},
        "section": {
            "number": "1",
            "heading": "Name",
            "body": "The community is known as Alder Association 1.",
            "replaced_by": None,
        },
        "recorded_by": ADMIN,
        "recorded_at": utc(rule.created_at),
    }

    def sighting(name: str, walked: str, label: str, by: str) -> dict[str, Any]:
        return {
            "finding_id": str(listed.findings[name]),
            "photograph": _picture(listed, walked, label),
            "observation": SEEN[name],
            "recorded_by": by,
            "recorded_at": utc(
                InspectionFinding.objects.get(pk=listed.findings[name]).created_at
            ),
        }

    def whole(name: str, label: str, kind: str, status: str) -> dict[str, Any]:
        return {
            "id": str(listed.violations[name]),
            "association_id": str(listed.association_id),
            "unit": _unit(listed, label),
            "kind": kind,
            "status": status,
            # No agent has proposed anything on this ground: no closing
            # waits for a violation, and no finding on a later photograph
            # (docs/specs/m4-7-2-photograph-reading.md).
            "closing_proposals": [],
            "finding_waits_on": None,
            # Nor does a notice wait as a proposal
            # (docs/specs/s3-a-violation-followed.md).
            "notice_proposals": [],
        }

    def notices(name: str) -> list[ViolationNotice]:
        return list(
            ViolationNotice.objects.filter(
                violation_id=listed.violations[name]
            ).order_by("number")
        )

    def closing(name: str) -> ViolationClosing:
        return ViolationClosing.objects.get(violation_id=listed.violations[name])

    # `a`: two sightings, by the days of their rounds.
    assert read(client, _violation(listed.violations["a"])) == {
        **whole("a", "101", "lawn", "to_notice"),
        "rule": lawn,
        "sightings": [
            sighting("a0", "jan", "101", ADMIN),
            sighting("a", "feb", "101", MANAGER),
        ],
        "notices": [],
        "closing": None,
        "later_photographs": [{**_picture(listed, "mar", "101"), "pickup_day": False}],
    }
    assert listed.findings["a"] < listed.findings["a0"]

    # `g`: two notices, by their numbers, each as it was made.
    first, second = notices("g")
    answer = read(client, _violation(listed.violations["g"]))
    assert answer == {
        **whole("g", "106", "lawn", "noticed"),
        "rule": lawn,
        "sightings": [sighting("g", "jan", "106", ADMIN)],
        "notices": [
            {
                "id": str(first.id),
                "number": 1,
                "notice_date": "2025-01-17",
                "cure_by": "2025-01-31",
                "letter": first.letter,
                "photograph": _picture(listed, "jan", "106"),
                "made_by": "system",
                "made_at": utc(first.created_at),
            },
            {
                "id": str(second.id),
                "number": 2,
                "notice_date": "2025-02-20",
                "cure_by": "2025-04-15",
                "letter": second.letter,
                "photograph": _picture(listed, "jan", "106"),
                "made_by": "system",
                "made_at": utc(second.created_at),
            },
        ],
        "closing": None,
        "later_photographs": [],
    }
    assert "\n\nNotice 1 about the lawn\n\n" in answer["notices"][0]["letter"]
    assert "\n\nNotice 2 about the lawn\n\n" in answer["notices"][1]["letter"]
    assert "\n\nPlease put this right by April 15, 2025.\n\n" in second.letter

    # `f`: the manager's notice, whose letter is the one written out.
    (made,) = notices("f")
    assert read(client, _violation(listed.violations["f"])) == {
        **whole("f", "105", "lawn", "noticed"),
        "rule": lawn,
        "sightings": [sighting("f", "feb", "105", ADMIN)],
        "notices": [
            {
                "id": str(made.id),
                "number": 1,
                "notice_date": "2025-02-12",
                "cure_by": "2025-03-31",
                "letter": LETTER_F,
                "photograph": _picture(listed, "feb", "105"),
                "made_by": MANAGER,
                "made_at": utc(made.created_at),
            }
        ],
        "closing": None,
        "later_photographs": [],
    }

    # `k`: put right, by February's photograph of the home. The home has
    # that photograph and March's after its sighting, and neither is
    # offered once it is closed.
    (noticed,) = notices("k")
    assert read(client, _violation(listed.violations["k"])) == {
        **whole("k", "104", "lawn", "cured"),
        "rule": lawn,
        "sightings": [sighting("k", "jan", "104", ADMIN)],
        "notices": [
            {
                "id": str(noticed.id),
                "number": 1,
                "notice_date": "2025-01-17",
                "cure_by": "2025-01-31",
                "letter": noticed.letter,
                "photograph": _picture(listed, "jan", "104"),
                "made_by": "system",
                "made_at": utc(noticed.created_at),
            }
        ],
        "closing": {
            "reason": "cured",
            "photograph": _picture(listed, "feb", "104"),
            "note": "",
            "closed_by": ADMIN,
            "at": utc(closing("k").created_at),
        },
        "later_photographs": [],
    }

    # `l`: withdrawn by the manager, with the reason typed.
    answer = read(client, _violation(listed.violations["l"]))
    assert answer["rule"]["kind"] == "vehicles"
    assert {name: value for name, value in answer.items() if name != "rule"} == {
        **whole("l", "101", "vehicles", "withdrawn"),
        "sightings": [sighting("l", "feb", "101", ADMIN)],
        "notices": [],
        "closing": {
            "reason": "withdrawn",
            "photograph": None,
            "note": "The trailer is a neighbour's.",
            "closed_by": MANAGER,
            "at": utc(closing("l").created_at),
        },
        "later_photographs": [],
    }


@pytest.mark.django_db
def test_the_later_photographs_of_a_violation_and_the_pickup_day(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=reading 8, `later_photographs`: the form that closes a
    violation offers the photographs that could show it put right, and
    says of each whether it was taken when containers may stand out;
    fails_when=the later photographs of a violation for trash containers
    are not the home's photographs of rounds walked after its last
    sighting's, the latest first, each with its id, its round, its day
    and its size: one of an earlier round or of the sighting's own, one
    of another home or a withdrawn one is among them, or one that holds a
    finding of another kind, or a finding of the kind that was taken
    back, is missing; `pickup_day` is not true exactly for the rounds
    walked on the pickup weekday and on the day before it, a Sunday
    before a Monday among them, by the rule line that stands; it is true
    for any photograph of a violation of another kind; a photograph that
    gains a finding of the kind is still offered, or the ones before it
    are; or a closed violation has any;
    no_claim=one home, eight rounds of February 2025 and two pickup days,
    Thursday and then Monday; which of the photographs shows it put right
    is a person's to judge.
    """
    unit_id = world.company.unit_ids[0]
    other_home = home(world, "102", "102 Alder Way")
    record_rule(world, LAWN)
    record_rule(world, VEHICLES, section_number="2")
    # Collected on Thursdays.
    record_rule(world, TRASH, pickup_weekday=3)
    days = {
        "mon-03": "2025-02-03",
        "mon-10": "2025-02-10",
        "wed-12": "2025-02-12",
        "thu-13": "2025-02-13",
        "fri-14": "2025-02-14",
        "sun-16": "2025-02-16",
        "wed-19": "2025-02-19",
        "mon-24": "2025-02-24",
    }
    # Started out of the order of their days.
    rounds = {name: start_round(world, days[name]) for name in reversed(days)}
    photographs = {
        name: added(system(world), rounds[name], unit_id, FILE) for name in days
    }
    # Of the last round also a second photograph, which is withdrawn, and
    # of Friday's one of another home.
    gone = added(system(world), rounds["mon-24"], unit_id, OTHER_FILE)
    added(system(world), rounds["fri-14"], other_home, FILE)

    # A finding for trash containers on the last photograph, taken back:
    # the photograph holds it and can still show a later violation put
    # right.
    mistaken = record_finding(world, photographs["mon-24"], TRASH, "Bins at the curb.")
    close_as_withdrawn(world, mistaken["violation_id"])
    # The second Monday's photograph is the sighting, of two kinds.
    trash = UUID(
        record_finding(
            world, photographs["mon-10"], TRASH, "Two bins stand at the curb."
        )["violation_id"]
    )
    lawn = UUID(
        record_finding(world, photographs["mon-10"], LAWN, SEEN["a"])["violation_id"]
    )
    # A finding of another kind on Friday's photograph.
    record_finding(world, photographs["fri-14"], VEHICLES, SEEN["c"])
    withdraw(world, gone)
    set_company(world.company.id)
    client = clients["manager"]

    def later(name: str, pickup_day: bool) -> dict[str, Any]:
        return {
            "id": str(photographs[name]),
            "round_id": str(rounds[name]),
            "walked_on": days[name],
            "width": 8,
            "height": 6,
            "pickup_day": pickup_day,
        }

    def offered(violation_id: UUID) -> Any:
        return read(client, _violation(violation_id))["later_photographs"]

    # Thursday is the pickup day: Wednesdays and the Thursday are marked.
    assert offered(trash) == [
        later("mon-24", False),
        later("wed-19", True),
        later("sun-16", False),
        later("fri-14", False),
        later("thu-13", True),
        later("wed-12", True),
    ]
    # The lawn's violation is offered the same photographs, none marked.
    assert offered(lawn) == [
        later(name, False)
        for name in ("mon-24", "wed-19", "sun-16", "fri-14", "thu-13", "wed-12")
    ]

    # The rule line is recorded again, with Monday: the Monday and the
    # Sunday before a Monday are marked, by the line that stands.
    record_rule(world, TRASH, pickup_weekday=0)
    assert offered(trash) == [
        later("mon-24", True),
        later("wed-19", False),
        later("sun-16", True),
        later("fri-14", False),
        later("thu-13", False),
        later("wed-12", False),
    ]

    # A finding of the kind on Friday's photograph is the violation's
    # last sighting: that photograph and the ones before it are no longer
    # later ones.
    record_finding(world, photographs["fri-14"], TRASH, "The bins still stand out.")
    assert offered(trash) == [
        later("mon-24", True),
        later("wed-19", False),
        later("sun-16", True),
    ]
    assert len(offered(lawn)) == 6

    # Put right by Wednesday's photograph: a closed violation has none.
    close_as_cured(world, trash, photographs["wed-19"])
    answer = read(client, _violation(trash))
    assert (answer["status"], answer["later_photographs"]) == ("cured", [])
    assert answer["closing"]["photograph"]["id"] == str(photographs["wed-19"])
    assert len(offered(lawn)) == 6


@pytest.mark.django_db
def test_every_role_reads_the_violations_and_no_other_session_does(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=the rule of "Reading" for the violations' two readings: a
    staff session is needed and every role may read; a row of another
    company and an unknown id answer 404; an owner's session opens
    neither (portal rule 2);
    fails_when=one of the two readings answers a role anything but 200
    with the body the admin is given; answers an id no row has, or the id
    of another company's association or violation, anything but 404 `not
    found`; answers a request with no session, or with the session of an
    owner of the company, anything but 401 `Unauthorized`; or the other
    company's own staff are not answered their row;
    no_claim=the two readings, each at one address of this company and
    one of another.
    """
    listed = _ground(world)
    other = build_world(two_companies.b)
    record_rule(other, LAWN)
    their_photograph = added(
        system(other), start_round(other, FEBRUARY), other.company.unit_ids[0], FILE
    )
    theirs = UUID(record_finding(other, their_photograph)["violation_id"])
    their_client = other.client("read_only")
    set_company(world.company.id)

    readings = [
        (
            _violations(listed.association_id),
            _violations(MISSING),
            _violations(other.association_id),
        ),
        (
            _violation(listed.violations["g"]),
            _violation(MISSING),
            _violation(theirs),
        ),
    ]
    owner = owner_client(world)
    for mine, unknown, of_theirs in readings:
        answer = read(clients["admin"], mine)
        for role in ROLES:
            assert read(clients[role], mine) == answer, (role, mine)
            for url in (unknown, of_theirs):
                response = clients[role].get(url)
                assert response.status_code == 404, (role, url)
                assert response.json() == NOT_FOUND, (role, url)
        for who, client in (("nobody", ApiClient()), ("an owner", owner)):
            for url in (mine, unknown, of_theirs):
                response = client.get(url)
                assert response.status_code == 401, (who, url)
                assert response.json() == UNAUTHORIZED, (who, url)
        assert their_client.get(of_theirs).status_code == 200, of_theirs
        assert their_client.get(mine).status_code == 404, mine

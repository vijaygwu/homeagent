"""The draft of a notice, and one rule line's words in every place
(docs/specs/m4-7-1-inspections.md, "Reading", 9, and criterion 15).

`GET /api/violations/{id}/notice-draft?notice_date=&cure_by=` returns the
notice `make_violation_notice` would make for those two days: its number,
its letter, the photograph of the latest sighting, and the digest that
binds the two, the SHA-256 of the letter followed by one line with the
photograph's id. The command, handed that digest, stores exactly that
letter. Where the command would refuse, the draft answers 409 with the
command's own code.

And the letter, the three readings that show a rule (what the page opens
on, one photograph, whose rules the finding form shows, and one
violation) hold the same words for one rule line, before an amendment
replaces its section and after.

The letters are written out here, for the fixture's first association.
Every test is rolled back.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import ROLES, World, build_world, table_counts
from conftest import ApiClient, TwoCompanies, executed, run_command
from inspections.models import ViolationNotice
from inspections.tests.reading import (
    MISSING,
    NOT_FOUND,
    UNAUTHORIZED,
    document,
    home,
    letter_digest,
    owner_client,
    read,
)
from inspections.tests.support import (
    LAWN,
    NOTICE,
    VEHICLES,
    added,
    close_as_withdrawn,
    make_notice,
    png,
    record_finding,
    record_rule,
    start_round,
    system,
)
from tenancy.context import set_company

FEBRUARY, MARCH = "2025-02-12", "2025-03-12"
FIRST_SEEN = "The front lawn has not been mowed and weeds stand above the door's sill."
SEEN_AGAIN = "Grass and weeds still stand above the door's sill."

# The first notice of the fixture's home, dated two days after the round
# of February with fourteen days to put it right.
LETTER_1 = """Alder Management
On behalf of Alder Association 1

February 14, 2025

To the owner of 101, 101 Alder Way, Springfield 00000

Notice 1 about the lawn

On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill.

Declaration of Alder Association 1, section 1, Name, says:

The community is known as Alder Association 1.

Please put this right by February 28, 2025.

If you have put it right already, or if you believe this notice is a mistake, contact Alder Management."""

# The second, made after a second sighting: it differs in its date, in
# "Notice 2", in its cure-by day, and in one more sentence at the end of
# the paragraph of what was seen.
LETTER_2 = """Alder Management
On behalf of Alder Association 1

March 14, 2025

To the owner of 101, 101 Alder Way, Springfield 00000

Notice 2 about the lawn

On February 12, 2025, during an inspection of the community, this was seen at the home: The front lawn has not been mowed and weeds stand above the door's sill. It was seen again on March 12, 2025: Grass and weeds still stand above the door's sill.

Declaration of Alder Association 1, section 1, Name, says:

The community is known as Alder Association 1.

Please put this right by March 28, 2025.

If you have put it right already, or if you believe this notice is a mistake, contact Alder Management."""

FILE = png(tail=b"A made-up file.")
OTHER_FILE = png(tail=b"Another made-up file.")


def _draft(violation_id: UUID | str) -> str:
    return f"/api/violations/{violation_id}/notice-draft"


def _days(notice_date: str, cure_by: str) -> dict[str, str]:
    return {"notice_date": notice_date, "cure_by": cure_by}


def _made(
    world: World, violation_id: UUID, days: dict[str, str], digest: str, role: str
) -> ViolationNotice:
    """The notice a staff member makes with a draft's digest, as stored."""
    result = executed(
        NOTICE,
        {"violation_id": str(violation_id), **days, "letter_sha256": digest},
        world.actors[role],
    )
    return ViolationNotice.objects.get(pk=result["notice_id"])


@pytest.mark.django_db
def test_the_draft_is_the_letter_the_command_then_stores(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15 and inspection rule 8: a person makes the
    letter they read. The draft is the notice the command would make, and
    the command, handed the draft's digest, stores that letter and no
    other;
    fails_when=the draft of the first notice is not, to the character,
    the letter written out in this file, with the number 1, the
    photograph of the sighting and the SHA-256 of the letter followed by
    one line with that photograph's id; the notice a manager then makes
    with that digest does not store exactly the draft's letter, number
    and photograph; after a second sighting the draft is not the second
    letter written out, with the number 2 and the later photograph, or
    the command does not store it; a draft read twice differs, or a
    draft for other days does not differ in letter and digest; or a role
    is answered another draft than the admin;
    no_claim=one violation of the fixture's home, for the lawn, with one
    sighting and then two; that the letter is right in every case is the
    notice's own tests'.
    """
    unit_id = world.company.unit_ids[0]
    record_rule(world, LAWN)
    first = added(system(world), start_round(world, FEBRUARY), unit_id, FILE)
    second = added(system(world), start_round(world, MARCH), unit_id, OTHER_FILE)
    violation_id = UUID(record_finding(world, first, LAWN, FIRST_SEEN)["violation_id"])
    set_company(world.company.id)
    url = _draft(violation_id)
    days = _days("2025-02-14", "2025-02-28")

    draft = read(clients["read_only"], url, days)
    assert draft == {
        "number": 1,
        "letter": LETTER_1,
        "letter_sha256": letter_digest(LETTER_1, first),
        "photograph_id": str(first),
    }
    for role in ROLES:
        assert read(clients[role], url, days) == draft, role
    # Other days are another letter under another digest.
    other = read(clients["manager"], url, _days("2025-02-15", "2025-02-28"))
    assert other["letter"] == LETTER_1.replace("February 14, 2025", "February 15, 2025")
    assert other["letter_sha256"] == letter_digest(other["letter"], first)
    assert other["letter_sha256"] != draft["letter_sha256"]

    stored = _made(world, violation_id, days, draft["letter_sha256"], "manager")
    assert (stored.letter, stored.number, stored.photograph_id) == (LETTER_1, 1, first)
    assert letter_digest(stored.letter, stored.photograph_id) == draft["letter_sha256"]

    # A second sighting, and the second notice.
    record_finding(world, second, LAWN, SEEN_AGAIN)
    set_company(world.company.id)
    days = _days("2025-03-14", "2025-03-28")
    draft = read(clients["accountant"], url, days)
    assert draft == {
        "number": 2,
        "letter": LETTER_2,
        "letter_sha256": letter_digest(LETTER_2, second),
        "photograph_id": str(second),
    }
    stored = _made(world, violation_id, days, draft["letter_sha256"], "admin")
    assert (stored.letter, stored.number, stored.photograph_id) == (LETTER_2, 2, second)
    # The first notice is as it was made.
    assert ViolationNotice.objects.get(violation_id=violation_id, number=1).letter == (
        LETTER_1
    )


def _refused_alike(
    world: World,
    client: ApiClient,
    violation_id: UUID,
    days: dict[str, str],
    code: str,
) -> None:
    """The draft answers 409 with `code`, and the command, sent the same
    violation and days, ends with that code: as the system actor, which
    is held to no draft, and as a manager with a digest of zeros."""
    set_company(world.company.id)
    before = table_counts()
    response = client.get(_draft(violation_id), days)
    assert response.status_code == 409, (code, response.content)
    assert response.json() == {"error_code": code}, code
    set_company(world.company.id)
    assert table_counts() == before, code
    payload = {"violation_id": str(violation_id), **days}
    for actor, sent in (
        (system(world), payload),
        (world.actors["manager"], {**payload, "letter_sha256": "0" * 64}),
    ):
        outcome = run_command(NOTICE, sent, actor)
        assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), (
            code,
            actor.type,
        )


@pytest.mark.django_db
def test_the_draft_refuses_where_the_command_would_with_the_commands_code(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15: the form is told what the command would
    say before a person presses, in the command's own code;
    fails_when=the draft is answered anything but 409 with
    `before_last_seen` for a day before the latest sighting's round,
    `before_last_notice` for a day before the latest notice's,
    `letter_too_long` for a letter over 40,000 characters, `no_rule` once
    the kind's rule line is not in force, or `closed` once the violation
    is closed; the command, as the system actor and as a manager, ends
    with another code for the same violation and days; a day on which the
    command would not refuse is refused, the day of the sighting and the
    day of the last notice among them; where two things stop a notice the
    draft names another than the first in the spec's order; a letter of
    40,000 characters or fewer is refused, or one of more is drafted; or
    a refused draft writes a row;
    no_claim=the five codes the reading can give; `draft_changed` is the
    command's alone, since a reading has no draft to hold a call to. The
    letter that is too long quotes a section of 20,000 characters and
    reports some sixty sightings of one home on one day, each of 300
    characters, so the limit is held to within one sighting's sentence
    and not to the character.
    """
    unit_id = world.company.unit_ids[0]
    record_rule(world, LAWN)
    first = added(system(world), start_round(world, FEBRUARY), unit_id, FILE)
    violation_id = UUID(record_finding(world, first, LAWN, FIRST_SEEN)["violation_id"])
    set_company(world.company.id)
    client = clients["manager"]
    url = _draft(violation_id)

    # Before the day it was last seen; the day itself is taken.
    _refused_alike(
        world,
        client,
        violation_id,
        _days("2025-02-11", "2025-02-28"),
        "before_last_seen",
    )
    assert read(client, url, _days(FEBRUARY, FEBRUARY))["number"] == 1
    # Before the day of the latest notice; that day itself is taken.
    make_notice(world, violation_id, "2025-02-20", "2025-03-06")
    _refused_alike(
        world,
        client,
        violation_id,
        _days("2025-02-19", "2025-03-06"),
        "before_last_notice",
    )
    assert read(client, url, _days("2025-02-20", "2025-03-06"))["number"] == 2
    # Before both: the sighting's day is asked first.
    _refused_alike(
        world,
        client,
        violation_id,
        _days("2025-02-01", "2025-03-06"),
        "before_last_seen",
    )

    # A letter that would pass 40,000 characters: a rule line for
    # vehicles that cites a section of 20,000 characters, and sightings
    # of 300 characters each, added one by one until the draft refuses.
    body = ("No vehicle is kept on a lawn or across a walk. " * 430)[:19_999] + "."
    seen = ("A trailer stands on the driveway beside the garage. " * 6)[:299] + "."
    assert (len(body), len(seen)) == (20_000, 300)
    rules = document(
        world,
        "rules",
        "Rules of Alder Association 1",
        "2021-06-01",
        [("7", "Vehicles", body)],
    )
    record_rule(world, VEHICLES, section_number="7", document_id=rules)
    other_home = home(world, "102", "102 Alder Way")
    walked = start_round(world, "2025-04-07")

    def sighting(number: int) -> UUID:
        photograph = added(
            system(world), walked, other_home, png(tail=f"Sighting {number}.".encode())
        )
        return UUID(record_finding(world, photograph, VEHICLES, seen)["violation_id"])

    long_one = sighting(0)
    for number in range(1, 55):
        assert sighting(number) == long_one
    set_company(world.company.id)
    days = _days("2025-04-09", "2025-04-23")
    again = f" It was seen again on April 7, 2025: {seen}"
    sightings = 55
    length = 0
    while True:
        response = client.get(_draft(long_one), days)
        if response.status_code != 200:
            break
        length = len(response.json()["letter"])
        assert length <= 40_000, sightings
        assert sightings < 70
        sighting(sightings)
        sightings += 1
        set_company(world.company.id)
    # The letter that is refused is the last one drafted with one sighting
    # more, which passes 40,000 characters.
    assert 39_000 < length <= 40_000 < length + len(again)
    _refused_alike(world, client, long_one, days, "letter_too_long")

    # The kind's rule line is recorded again, not in force.
    record_rule(world, LAWN, in_force=False)
    _refused_alike(
        world, client, violation_id, _days("2025-02-20", "2025-03-06"), "no_rule"
    )
    # No rule, and a day before the last sighting: the rule is asked
    # first.
    _refused_alike(
        world, client, violation_id, _days("2025-02-01", "2025-03-06"), "no_rule"
    )
    # Closed, with no rule in force: that it is closed is asked first.
    close_as_withdrawn(world, violation_id)
    _refused_alike(
        world, client, violation_id, _days("2025-02-20", "2025-03-06"), "closed"
    )
    assert ViolationNotice.objects.filter(violation_id=violation_id).count() == 1
    assert not ViolationNotice.objects.filter(violation_id=long_one).exists()


def _rule_words(shown: dict[str, Any]) -> dict[str, Any]:
    """What a reading says a rule line's words are: the document it
    cites and its section as it stands."""
    return {"document": shown["document"], "section": shown["section"]}


@pytest.mark.django_db
def test_one_rule_line_reads_the_same_before_and_after_an_amendment(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 15 and inspection rule 6: a person holds a
    picture to the very words a notice then quotes. What the page opens
    on, one photograph, whose rules the finding form shows, one
    violation, the draft and the stored letter all give one rule line's
    words as they stand;
    fails_when=before an amendment one of the three readings does not
    give the cited document's title and the section's own number,
    heading and body, with nothing in its place, or the three differ, or
    the draft's and the stored letter's rule paragraphs are not that
    title, number, heading and body; after an amendment replaces the
    section one of the three does not give the amendment's heading and
    body under the cited document, with the amendment's id and title as
    what replaced it, or the draft and the next stored letter do not
    quote the amendment's title, heading and body; a letter made before
    the amendment changes; the command still takes the digest of a draft
    read before the amendment; or, once the rule line is recorded again
    for another section, a reading or the draft still gives the words of
    the line before it;
    no_claim=one rule line, for the lawn, which cites a section of a
    document this test records and then amends; the finding form is a
    page's, and is held here by the reading it shows.
    """
    unit_id = world.company.unit_ids[0]
    rules = document(
        world,
        "rules",
        "Rules of Alder Association 1",
        "2021-06-01",
        [
            ("3", "Trash", "Bins are kept out of sight but on pickup day."),
            ("4", "Lawns", "Each owner keeps the lawn of the lot mowed."),
        ],
    )
    rule_id = record_rule(world, LAWN, section_number="4", document_id=rules)
    photograph = added(system(world), start_round(world, FEBRUARY), unit_id, FILE)
    violation_id = UUID(
        record_finding(world, photograph, LAWN, FIRST_SEEN)["violation_id"]
    )
    set_company(world.company.id)
    client = clients["manager"]

    def shown(line_id: UUID = rule_id) -> list[dict[str, Any]]:
        """The rule line as each of the three readings gives it."""
        opened = read(client, f"/api/associations/{world.association_id}/inspections")
        one = read(client, f"/api/inspection-photographs/{photograph}")
        violation = read(client, f"/api/violations/{violation_id}")
        (of_page,) = opened["rules"]
        (of_photograph,) = one["rules"]
        lines = [of_page, of_photograph, violation["rule"]]
        assert all(line["rule_id"] == str(line_id) for line in lines)
        assert lines[0] == lines[1] == lines[2]
        return lines

    cited = {"id": str(rules), "title": "Rules of Alder Association 1"}
    before = {
        "document": cited,
        "section": {
            "number": "4",
            "heading": "Lawns",
            "body": "Each owner keeps the lawn of the lot mowed.",
            "replaced_by": None,
        },
    }
    quoted_before = (
        "\n\nRules of Alder Association 1, section 4, Lawns, says:"
        "\n\nEach owner keeps the lawn of the lot mowed."
        "\n\nPlease put this right by"
    )
    assert [_rule_words(line) for line in shown()] == [before] * 3
    days = _days("2025-02-14", "2025-02-28")
    draft = read(client, _draft(violation_id), days)
    assert quoted_before in draft["letter"]
    first = _made(world, violation_id, days, draft["letter_sha256"], "manager")
    assert first.letter == draft["letter"]
    # A draft of the second notice, read before the amendment.
    later = _days("2025-03-14", "2025-03-28")
    stale = read(client, _draft(violation_id), later)
    assert quoted_before in stale["letter"]

    amendment = document(
        world,
        "amendment",
        "Second Amendment to Rules of Alder Association 1",
        "2025-03-01",
        [
            (
                "4",
                "Lawns and planting",
                "Each owner keeps the lawn and the planting trimmed.",
            )
        ],
        amends=rules,
    )
    set_company(world.company.id)
    after = {
        "document": cited,
        "section": {
            "number": "4",
            "heading": "Lawns and planting",
            "body": "Each owner keeps the lawn and the planting trimmed.",
            "replaced_by": {
                "document_id": str(amendment),
                "title": "Second Amendment to Rules of Alder Association 1",
            },
        },
    }
    quoted_after = (
        "\n\nSecond Amendment to Rules of Alder Association 1, section 4, "
        "Lawns and planting, says:"
        "\n\nEach owner keeps the lawn and the planting trimmed."
        "\n\nPlease put this right by"
    )
    assert [_rule_words(line) for line in shown()] == [after] * 3
    draft = read(client, _draft(violation_id), later)
    assert quoted_after in draft["letter"]
    assert "Each owner keeps the lawn of the lot mowed." not in draft["letter"]
    assert draft["letter_sha256"] != stale["letter_sha256"]
    # The digest of the draft read before the amendment is no longer
    # taken, and nothing is stored for it.
    refused = run_command(
        NOTICE,
        {
            "violation_id": str(violation_id),
            **later,
            "letter_sha256": stale["letter_sha256"],
        },
        world.actors["manager"],
    )
    assert (refused.outcome, refused.error_code) == (
        "rejected_invalid",
        "draft_changed",
    )
    assert ViolationNotice.objects.filter(violation_id=violation_id).count() == 1
    second = _made(world, violation_id, later, draft["letter_sha256"], "manager")
    assert second.letter == draft["letter"] and second.number == 2
    # The letter made before the amendment still quotes what stood then,
    # in the row and as the violation's reading sends it.
    set_company(world.company.id)
    assert ViolationNotice.objects.get(pk=first.id).letter == first.letter
    notices = read(client, f"/api/violations/{violation_id}")["notices"]
    assert [notice["letter"] for notice in notices] == [first.letter, second.letter]
    assert quoted_before in notices[0]["letter"]
    assert quoted_after in notices[1]["letter"]

    # The rule line is recorded again, for another section: the three
    # readings and the draft go by the line that stands now.
    again = record_rule(world, LAWN, section_number="3", document_id=rules)
    set_company(world.company.id)
    assert [_rule_words(line) for line in shown(again)] == [
        {
            "document": cited,
            "section": {
                "number": "3",
                "heading": "Trash",
                "body": "Bins are kept out of sight but on pickup day.",
                "replaced_by": None,
            },
        }
    ] * 3
    draft = read(client, _draft(violation_id), _days("2025-04-14", "2025-04-28"))
    assert draft["number"] == 3
    assert (
        "\n\nRules of Alder Association 1, section 3, Trash, says:"
        "\n\nBins are kept out of sight but on pickup day."
        "\n\nPlease put this right by April 28, 2025."
    ) in draft["letter"]
    assert "Lawns" not in draft["letter"]


@pytest.mark.django_db
def test_every_role_reads_a_draft_and_no_other_session_does(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=the rule of "Reading" for the draft: a staff session is
    needed and every role may read, a read-only member among them, since
    a draft makes nothing; a violation of another company and an unknown
    id answer 404; an owner's session opens no draft (portal rule 2);
    and two days the command would not take as a payload are not valid;
    fails_when=a role is answered anything but 200 with the draft the
    admin is given; an id no violation has, or the id of another
    company's violation, is answered anything but 404 `not found`; a
    request with no session, or with an owner's, anything but 401
    `Unauthorized`; a day to put it right by that is before the notice's
    day, a missing day or a day that is no day is answered anything but
    422; or one of these writes a row;
    no_claim=one violation of each of two companies.
    """
    unit_id = world.company.unit_ids[0]
    record_rule(world, LAWN)
    photograph = added(system(world), start_round(world, FEBRUARY), unit_id, FILE)
    mine = UUID(record_finding(world, photograph, LAWN, FIRST_SEEN)["violation_id"])
    other = build_world(two_companies.b)
    record_rule(other, LAWN)
    their_photograph = added(
        system(other), start_round(other, FEBRUARY), other.company.unit_ids[0], FILE
    )
    theirs = UUID(record_finding(other, their_photograph)["violation_id"])
    their_client = other.client("read_only")
    set_company(world.company.id)
    before = table_counts()
    days = _days("2025-02-14", "2025-02-28")

    draft = read(clients["admin"], _draft(mine), days)
    assert draft["letter"] == LETTER_1
    owner = owner_client(world)
    for role in ROLES:
        assert read(clients[role], _draft(mine), days) == draft, role
        for violation_id in (MISSING, theirs):
            response = clients[role].get(_draft(violation_id), days)
            assert response.status_code == 404, (role, violation_id)
            assert response.json() == NOT_FOUND, (role, violation_id)
    for who, client in (("nobody", ApiClient()), ("an owner", owner)):
        for violation_id in (mine, MISSING, theirs):
            response = client.get(_draft(violation_id), days)
            assert response.status_code == 401, (who, violation_id)
            assert response.json() == UNAUTHORIZED, (who, violation_id)
    assert their_client.get(_draft(theirs), days).status_code == 200
    assert their_client.get(_draft(mine), days).status_code == 404

    for bad in (
        "notice_date=2025-02-14&cure_by=2025-02-13",
        "notice_date=2025-02-14",
        "cure_by=2025-02-28",
        "",
        "notice_date=14.2.2025&cure_by=2025-02-28",
        "notice_date=2025-02-14&cure_by=2025-02-30",
        "notice_date=&cure_by=",
    ):
        response = clients["manager"].client.get(f"{_draft(mine)}?{bad}")
        assert response.status_code == 422, (bad, response.content)
        assert isinstance(response.json()["detail"], list), bad
    # A day to put it right by that is the notice's own day is taken.
    assert read(clients["manager"], _draft(mine), _days("2025-02-14", "2025-02-14"))
    set_company(world.company.id)
    assert table_counts() == before

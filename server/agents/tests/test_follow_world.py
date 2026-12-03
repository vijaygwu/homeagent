"""A look at each violation of a loaded world
(docs/specs/s3-a-violation-followed.md, criterion 2), and the proposing
for the one of them that was seen again (criterion 3, which names "the
violation that is `seen_again` there").

The world is the demo's, loaded as the tests of the demo's steps load it
(agents/tests/test_photograph_readings_demo.py): `load_demo` with its own
steps, the small scale put in the place of the full one in its first
step, here through the 69th step, which has the Inspection agent read the
round of March with the stand-in and then code propose closings. The
world's inspections hold the same lines of `assoc-001` at either scale,
two rounds of a hundred homes.

Which violation is which is read from the world's own file,
inspections.jsonl, by the types of its lines, and from the scenes of its
photographs, and not from the product: a violation's key in the file is
its home, its kind and a number, and the load's own report gives the id
each key was stored under.

The one test here is rolled back. This file imports nothing of
`temporalio` and starts no server.
"""

import dataclasses
import datetime
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.models import Agent, Proposal
from actions.tests.world import table_counts
from agents.follow import Look, Proposing, look, propose_notice, to_follow
from agents.tests.follow_rows import key_of, notices_proposed
from audit.models import AuditEntry
from conftest import PASSWORD, executed, staff_actor
from inspections import rules
from inspections.models import Violation, ViolationNotice
from tenancy.context import set_company
from world import demo
from world.inspections import REPORT_FILE
from world.management.commands import load_demo as command
from world.tests.inspecting import WALKED, Folder, read_folder
from world.tests.loading import read_id_map, read_json, read_world, run

Json = dict[str, Any]

# The step that has the Inspection agent read the round of March: a load
# here stops after it.
THROUGH = ("--steps", "69")
AGENT = "Inspection agent"
FINDING = "record_inspection_finding"
CLOSING = "close_violation"
NOTICE = "make_violation_notice"
TRASH = "trash_containers"
# Three days of 2026, long after every day of the world.
DAYS_OF_2026 = (
    datetime.date(2026, 1, 1),
    datetime.date(2026, 6, 10),
    datetime.date(2026, 12, 31),
)
A_DAY = datetime.timedelta(days=1)


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first: step 1 then
    generates the world of seed 1 at the small scale. The staff password is
    set as the loader reads it."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.command == "generate_world"
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


def day_of(text: str) -> datetime.date:
    return datetime.date.fromisoformat(text)


@dataclasses.dataclass(frozen=True)
class ByTheFile:
    """What the world's file says of the violations of the walked
    association, each by its key in the file, in the order of the keys."""

    # Every violation a finding of the file opens, those a line closes,
    # and the others.
    every: list[str]
    closed: list[str]
    open: list[str]
    # The open ones the file records again in its second round: those it
    # gives no second notice, and those it gives one.
    seen_again: list[str]
    not_seen_since: list[str]
    # The other open ones: those whose home's picture of the second round
    # no longer shows the kind, and those whose picture still shows it.
    gone: list[str]
    still_there: list[str]
    # The two days of each violation's notices, by their numbers.
    notices: dict[str, dict[int, tuple[datetime.date, datetime.date]]]
    # The lines of a violation's findings, in the order of the file, in
    # which the load records them: the first round's before the second's.
    findings: dict[str, list[Json]]

    def cure_by(self, violation: str) -> datetime.date:
        """The day to put right by of a violation's latest notice."""
        numbered = self.notices[violation]
        return numbered[max(numbered)][1]


def home_and_kind(violation: str) -> tuple[str, str]:
    """A violation's home and kind, from its key in the file."""
    unit, kind, number = violation.split(":")
    assert number == "1", violation
    return unit, kind


def by_the_file(walked: Folder) -> ByTheFile:
    """Read the violations from the lines of inspections.jsonl, by their
    types, and from the scenes of the second round's photographs."""
    findings = walked.of("finding")
    second_round = f"{WALKED}:round:2:"
    every = sorted({line["violation"] for line in findings})
    closed = sorted(line["violation"] for line in walked.of("closing"))
    still_open = [violation for violation in every if violation not in closed]
    again = {
        line["violation"]
        for line in findings
        if line["photograph"].startswith(second_round)
    }
    notices: dict[str, dict[int, tuple[datetime.date, datetime.date]]] = {}
    for line in walked.of("notice"):
        notices.setdefault(line["violation"], {})[line["number"]] = (
            day_of(line["notice_date"]),
            day_of(line["cure_by"]),
        )
    of_each: dict[str, list[Json]] = {}
    for line in findings:
        of_each.setdefault(line["violation"], []).append(line)
    others = [violation for violation in still_open if violation not in again]
    shows = {
        violation: home_and_kind(violation)[1]
        in walked.shows(2, home_and_kind(violation)[0])
        for violation in others
    }
    return ByTheFile(
        every=every,
        closed=closed,
        open=still_open,
        seen_again=sorted(v for v in again if 2 not in notices[v]),
        not_seen_since=sorted(v for v in again if 2 in notices[v]),
        gone=[violation for violation in others if not shows[violation]],
        still_there=[violation for violation in others if shows[violation]],
        notices=notices,
        findings=of_each,
    )


@dataclasses.dataclass(frozen=True)
class Loaded:
    """The demo's world through its 69th step, with what its files say
    and the ids the loads gave their rows. The company is set."""

    company_id: UUID
    world: Json
    ids: Json
    walked: Folder
    named: ByTheFile
    # The report of the load of the inspections: the id of every row its
    # lines made, and of every violation by its key.
    made: Json

    def id_of(self, violation: str) -> str:
        """The id a violation of the file was stored under, as text."""
        found: str = self.made["violations"][violation]
        return found

    def photograph_of_march(self, unit: str) -> str:
        """The id of a home's photograph of the second round."""
        found: str = self.made["rows"][f"{WALKED}:round:2:{unit}"]
        return found

    @property
    def manager(self) -> Actor:
        """The manager the world assigns the walked association."""
        (key,) = [
            row["staff"]
            for row in self.world["staff_assignments"]
            if row["association"] == WALKED
        ]
        (role,) = [row["role"] for row in self.world["staff"] if row["key"] == key]
        assert role == "manager"
        return staff_actor(UUID(self.ids["staff"][key]))


def loaded(folder: Path) -> Loaded:
    """Load the demo through its 69th step into `folder`, and read its
    files back. The world's file is what the spec says of it: fourteen
    violations, two of them closed; two recorded again in the second
    round, one with a second notice and one with none; six whose
    condition is gone; and four whose condition is still there."""
    ran = run("load_demo", folder, *THROUGH)
    assert ran.exit_code == 0, ran.output
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    walked = read_folder("the demo's", folder)
    named = by_the_file(walked)
    assert (len(named.every), len(named.closed), len(named.open)) == (14, 2, 12)
    assert (len(named.seen_again), len(named.not_seen_since)) == (1, 1)
    assert (len(named.gone), len(named.still_there)) == (6, 4)
    # Every violation has a first notice, and all of those name one day.
    assert sorted(named.notices) == named.every
    assert all(1 in numbered for numbered in named.notices.values())
    company_id = UUID(ids["company"])
    set_company(company_id)
    return Loaded(
        company_id=company_id,
        world=world,
        ids=ids,
        walked=walked,
        named=named,
        made=read_json(folder / REPORT_FILE),
    )


def waiting(command: str, **named: str) -> int:
    """How many proposals of a command wait whose stored payload holds
    each value given under its name."""
    lookups = {f"payload__{name}": value for name, value in named.items()}
    return Proposal.objects.filter(
        command_name=command, status="pending", **lookups
    ).count()


@pytest.mark.django_db
def test_a_look_at_each_violation_of_the_loaded_world_and_the_notice_it_leads_to(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=criterion 2, and criterion 3 for "the violation that is
    `seen_again` there": on the world a hosted copy and the gate hold,
    once the round of March is read, a course of each violation is told
    what the world's own file leads to. The one violation that was
    recorded again after its notice's day, and has no second notice, is
    the one a notice is proposed for, once, with as many days as its
    first notice gave, and the manager the world assigns the association
    makes notice 2 with the letter that was proposed, which reports both
    sightings as the file has them. The one with a second notice was not
    seen since; a closing that waits and a later round's photograph each
    come first; and until a notice's day has passed a course waits for
    it;
    fails_when=for a day of 2026 a look gives `seen_again` for another
    violation than the one the file records again in its second round
    and gives no second notice, or for more than one; another code than
    `not_seen_since` for the one it gives a second notice; than
    `closing_waits` for one whose condition is gone from its home's
    picture of March, and whose closing waits; than `later_round` for
    one whose condition is still in that picture, where a proposed
    finding waits; or than `closed` for a closed one; for the day the
    first notices name a look gives an open violation anything but
    `before_day` with the day of its own latest notice; the violations
    to follow are not the open ones; or a look writes a row. Then:
    `propose_notice` for a violation that was not seen again proposes,
    writes a row, or gives another code than its look's; for the one
    that was, on a day of 2026, it gives another code than `proposed` or
    another line, leaves another number of pending proposals of
    `make_violation_notice` than one, by another agent than the
    Inspection agent, or with a payload that is not the violation, that
    day, the day as many days after it as the file's first notice gave,
    and the digest of the draft for the two, writes another number of
    audit entries than one, or stores its call under another key than
    the one that names the violation's last finding; a second call on
    that day, or one on the next, proposes or gives another code than
    `notice_waits`; or the manager's approval is refused, or makes
    another notice than number 2 with the two days and the draft's
    letter, with both observations of the file in it;
    no_claim=seed 1 at the small scale, loaded through the demo's 69th
    step in one process, as the tests of the demo's steps load it; the
    full world is the gate's script's. The file names the violations;
    that a closing or a proposed finding then waits is the stand-in's
    reading, which this test finds as the file leads it to expect and
    which agents/tests/test_photograph_readings_demo.py holds. The
    letter is held to the draft and to the file's two observations, and
    not written out: the test of the fixture's home in test_follow.py
    holds a letter character by character. One load serves both
    criteria, since a load takes most of a minute.
    """
    world = loaded(tmp_path / "world")
    company_id, named, walked = world.company_id, world.named, world.walked

    # What the file leads the readings to: a closing waits for each
    # violation whose condition is gone, and a proposed finding of the
    # kind on the home's photograph of March for each that is still there.
    (trash_rule,) = [
        line
        for line in walked.of("rule")
        if line["association"] == WALKED and line["kind"] == TRASH
    ]
    pickup = trash_rule["pickup_weekday"]
    assert walked.day(2).weekday() not in (pickup, (pickup - 1) % 7)
    for violation in named.gone:
        unit, _ = home_and_kind(violation)
        first, second = walked.photograph(1, unit), walked.photograph(2, unit)
        # The picture can be read: it is not covered, and its number is
        # the home's.
        assert not second["scene"]["covered"], violation
        assert second["scene"]["number"] == first["scene"]["number"], violation
        assert waiting(CLOSING, violation_id=world.id_of(violation)) == 1, violation
    for violation in named.still_there:
        unit, kind = home_and_kind(violation)
        assert (
            waiting(FINDING, photograph_id=world.photograph_of_march(unit), kind=kind)
            == 1
        ), violation
        assert waiting(CLOSING, violation_id=world.id_of(violation)) == 0, violation
    for violation in (*named.seen_again, *named.not_seen_since):
        assert waiting(CLOSING, violation_id=world.id_of(violation)) == 0, violation
    assert waiting(NOTICE) == 0

    expected = {
        **dict.fromkeys(named.closed, "closed"),
        **dict.fromkeys(named.seen_again, "seen_again"),
        **dict.fromkeys(named.not_seen_since, "not_seen_since"),
        **dict.fromkeys(named.gone, "closing_waits"),
        **dict.fromkeys(named.still_there, "later_round"),
    }
    assert sorted(expected) == named.every
    before = table_counts()

    # A day of 2026.
    for today in DAYS_OF_2026:
        looks = {
            violation: look(company_id, world.id_of(violation), today)
            for violation in named.every
        }
        assert looks == {
            violation: Look(code) for violation, code in expected.items()
        }, today
        assert [
            violation for violation, one in looks.items() if one.code == "seen_again"
        ] == named.seen_again

    # The day the first notices name: every open one waits for its day,
    # which for the one with a second notice is that notice's.
    (the_day,) = {numbered[1][1] for numbered in named.notices.values()}
    (twice,) = named.not_seen_since
    assert named.cure_by(twice) > the_day
    assert {
        violation: look(company_id, world.id_of(violation), the_day)
        for violation in named.every
    } == {
        **dict.fromkeys(named.closed, Look("closed")),
        **{
            violation: Look("before_day", named.cure_by(violation))
            for violation in named.open
        },
    }
    # The day after it: each is what it is in 2026, but the one whose
    # second notice's day has not passed.
    assert {
        violation: look(company_id, world.id_of(violation), the_day + A_DAY)
        for violation in named.every
    } == {
        **{violation: Look(code) for violation, code in expected.items()},
        twice: Look("before_day", named.cure_by(twice)),
    }

    # The violations to follow are the open ones, each of which has a
    # notice.
    assert to_follow(company_id) == sorted(
        UUID(world.id_of(violation)) for violation in named.open
    )
    assert table_counts() == before

    # --- Criterion 3, there: the notice of the one that was seen again ---
    (seen,) = named.seen_again
    handed = world.id_of(seen)
    violation_id = UUID(handed)
    agent = Agent.objects.get(name=AGENT)
    manager = world.manager
    today = DAYS_OF_2026[1]
    # As many days as the file's first notice of that violation gave.
    notice_date, first_cure_by = named.notices[seen][1]
    assert sorted(named.notices[seen]) == [1]
    cure_by = today + (first_cure_by - notice_date)
    assert cure_by - today == datetime.timedelta(days=14)
    # Its two sightings, of the first round and of the second, the second
    # being the finding the load recorded last.
    first_seen, last_seen = named.findings[seen]
    assert [
        line["photograph"].rsplit(":", 1)[0] for line in (first_seen, last_seen)
    ] == [
        f"{WALKED}:round:1",
        f"{WALKED}:round:2",
    ]

    # No other violation of the world is proposed a notice for.
    before = table_counts()
    for violation in named.every:
        if violation != seen:
            looked = look(company_id, world.id_of(violation), today)
            assert looked.code != "seen_again", violation
            assert propose_notice(
                company_id, world.id_of(violation), today
            ) == Proposing(looked.code), violation
    assert table_counts() == before

    proposing = propose_notice(company_id, handed, today)
    (proposal,) = notices_proposed(violation_id)
    assert proposing == Proposing(
        "proposed",
        f"notice 2 proposed for {today.isoformat()}, to put right by "
        f"{cure_by.isoformat()}, proposal {proposal.id}",
    )
    draft = rules.notice_draft(Violation.objects.get(pk=violation_id), today, cure_by)
    assert (proposal.status, proposal.proposed_by_agent_id) == ("pending", agent.id)
    assert proposal.association_id == UUID(world.ids["associations"][WALKED])
    assert proposal.payload == {
        "violation_id": handed,
        "notice_date": today.isoformat(),
        "cure_by": cure_by.isoformat(),
        "letter_sha256": draft.letter_sha256,
    }
    assert table_counts() == {
        **before,
        "proposal": before["proposal"] + 1,
        "command_result": before["command_result"] + 1,
        "audit_entry": before["audit_entry"] + 1,
    }
    assert waiting(NOTICE) == 1
    last_finding = world.made["rows"][last_seen["key"]]
    (entry,) = AuditEntry.objects.filter(proposal_id=proposal.id)
    assert (entry.actor_type, entry.actor_id, entry.outcome) == (
        "agent",
        agent.id,
        "proposed",
    )
    assert entry.idempotency_key == key_of(violation_id, UUID(last_finding))

    # A second call on that day, and one on the next.
    before = table_counts()
    for day in (today, today + A_DAY):
        assert look(company_id, handed, day) == Look("notice_waits")
        assert propose_notice(company_id, handed, day) == Proposing("notice_waits")
    assert table_counts() == before

    # The manager approves: notice 2, with the letter of that draft.
    approved = executed("approve_proposal", {"proposal_id": str(proposal.id)}, manager)
    notice = ViolationNotice.objects.get(pk=approved["result"]["notice_id"])
    assert (notice.number, notice.notice_date, notice.cure_by) == (2, today, cure_by)
    assert notice.letter == draft.letter
    assert "\n\nNotice 2 about " in notice.letter
    for line in (first_seen, last_seen):
        assert line["observation"] in notice.letter
    assert (notice.made_by_type, notice.made_by_id) == ("staff", manager.id)
    assert look(company_id, handed, today + A_DAY) == Look("before_day", cure_by)

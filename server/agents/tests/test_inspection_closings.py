"""The closings the Inspection agent's runner proposes (criterion 8 of
docs/specs/m4-7-2-photograph-reading.md): `propose_closings`, which calls
no model.

Every test here is rolled back. A violation is a person's finding on a
photograph of the first round; a later photograph is read by the runner
itself, with a scripted model, so that a reading here is one the runner
wrote.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import execute
from actions.models import Agent, CommandResult, Proposal
from actions.tests.world import table_counts
from agents import inspection
from agents.inspection import AGENT_NAME, ClosingProposed, propose_closings
from agents.invoice import RunStopped
from agents.tests.inspection_support import (
    FRIDAY,
    PARKING_NUMBER,
    TRASH_NUMBER,
    ScriptedInspectionModel,
    Walk,
    answer,
    build_walk,
    declines,
    found,
    scene,
)
from conftest import executed, run_command
from inspections.models import (
    PhotographReading,
    Violation,
    ViolationClosing,
    ViolationClosingProposal,
)
from inspections.tests.support import LAWN, TRASH, VEHICLES

Json = dict[str, Any]

FINDING = "record_inspection_finding"
CLOSE = "close_violation"
LOG_CLOSE = "log_closing_proposal"
WITHDRAW = "withdraw_inspection_photograph"
# Three later rounds: a Wednesday, the day before the pickup day, and the
# pickup day, which is a Friday.
WEDNESDAY = "2025-04-09"
THURSDAY = "2025-04-10"
FRIDAY_DAY = "2025-04-11"
LATER = "2025-05-14"

SEEN = {
    LAWN: "The front lawn has not been mowed.",
    TRASH: "Two bins stand at the street's edge.",
    VEHICLES: "A car is parked on the grass.",
}


class Street:
    """A walk with homes whose streets all begin with 961, so that one
    scripted answer reads the number of each, and the violations and the
    later photographs a test gives them."""

    def __init__(self, walk: Walk) -> None:
        self.walk = walk
        self._homes = 0
        self._gardens = 0

    def home(self) -> UUID:
        self._homes += 1
        return self.walk.home(f"07{self._homes:02d}", f"961 Row {self._homes}")

    def violation(self, kind: str = VEHICLES, unit_id: UUID | None = None) -> UUID:
        """A violation of a kind on a home: a photograph of the first round
        and a person's finding on it. On a new home unless one is named."""
        photograph = self.walk.photograph(
            self.walk.taylor.first_round, unit_id or self.home(), self.shown()
        )
        result = executed(
            FINDING,
            {"photograph_id": str(photograph), "kind": kind, "observation": SEEN[kind]},
            self.walk.admin,
        )
        return UUID(result["violation_id"])

    def shown(self) -> Any:
        """A clean scene no earlier call gave: two photographs of one home
        in one round are two pictures."""
        self._gardens += 1
        garden, roof = self._gardens % 4, self._gardens // 4 % 4
        return scene(garden=garden, house=(0, self._gardens // 16 % 6, roof))

    def later(self, violation_id: UUID, round_id: UUID | None = None) -> UUID:
        """One more photograph of a violation's home, in the second round
        or in another, not read."""
        unit_id = Violation.objects.get(pk=violation_id).unit_id
        return self.walk.photograph(
            round_id or self.walk.taylor.second_round, unit_id, self.shown()
        )

    def read(self, photograph_id: UUID, given: Any = None) -> None:
        """The runner's reading of a photograph: nothing found, unless
        another answer is given."""
        model = ScriptedInspectionModel(answer() if given is None else given)
        (done,) = self.walk.read(model, photograph_id)
        assert done.state == "read", done

    def clean(self, violation_id: UUID, round_id: UUID | None = None) -> UUID:
        """A later photograph of a violation's home that the runner read
        and found nothing on."""
        photograph = self.later(violation_id, round_id)
        self.read(photograph)
        return photograph

    def propose(self) -> dict[UUID, ClosingProposed]:
        """Run `propose_closings`: what became of each violation that is
        not closed, by violation."""
        done = propose_closings(self.walk.company_id)
        assert [one.violation_id for one in done] == sorted(
            one.violation_id for one in done
        )
        return {one.violation_id: one for one in done}


@pytest.fixture
def street() -> Street:
    return Street(build_walk())


def waiting(violation_id: UUID) -> list[Proposal]:
    """The proposals to close a violation that wait."""
    return list(
        Proposal.objects.filter(
            command_name=CLOSE,
            status="pending",
            payload__violation_id=str(violation_id),
        ).order_by("id")
    )


def passed_over(violation_id: UUID, why: str) -> ClosingProposed:
    return ClosingProposed(violation_id, "passed_over", why=why)


def another_agent(walk: Walk) -> Actor:
    result = executed("create_agent", {"name": "Another agent"}, walk.admin)
    return Actor.for_agent(Agent.objects.get(pk=result["agent_id"]))


# --- Where the four conditions hold ---------------------------------------------------


@pytest.mark.django_db
def test_a_closing_is_proposed_where_the_later_photograph_was_read_clean(
    street: Street,
) -> None:
    """protects=code proposes closing a violation where every later
    photograph of the home was read and none shows that kind, and a person
    decides: nothing is closed by the runner;
    fails_when=no closing is proposed where the four conditions hold, the
    proposal does not hold `from_readings`, names another photograph than
    the one of the greatest id or holds a note, the record of the proposal
    is not written, a violation is closed, or the keys are not the spec's;
    no_claim=no model is asked whether it was put right: `propose_closings`
    takes none.
    """
    walk = street.walk
    violation = street.violation(VEHICLES)
    untouched = street.violation(LAWN)
    first = street.clean(violation)
    second = street.clean(violation)
    assert first < second
    before = table_counts()
    done = street.propose()

    agent = Agent.objects.get(name=AGENT_NAME)
    (proposal,) = waiting(violation)
    assert done == {
        violation: ClosingProposed(
            violation, "proposed", photograph_id=second, proposal_id=proposal.id
        ),
        # The other violation's home has no later photograph.
        untouched: passed_over(untouched, "no_later_photograph"),
    }
    # The agent's call: a cure by the photograph of the greatest id, with
    # an empty note, that rests on the readings.
    assert proposal.payload == {
        "violation_id": str(violation),
        "reason": "cured",
        "photograph_id": str(second),
        "note": "",
        "from_readings": True,
    }
    assert proposal.proposed_by_agent_id == agent.id
    assert proposal.association_id == walk.association_id
    # The record that the runner proposed it.
    (row,) = ViolationClosingProposal.objects.all()
    assert (row.violation_id, row.photograph_id, row.agent_id, row.proposal_id) == (
        violation,
        second,
        agent.id,
        proposal.id,
    )
    # Nothing was carried out.
    assert not ViolationClosing.objects.exists()
    # Two calls, each with its stored result and its entry, one proposal
    # and one record of it.
    assert table_counts() == {
        **before,
        "proposal": before["proposal"] + 1,
        "violation_closing_proposal": 1,
        "command_result": before["command_result"] + 2,
        "audit_entry": before["audit_entry"] + 2,
    }
    keys = CommandResult.objects.filter(command_name__in=[CLOSE, LOG_CLOSE])
    assert sorted(keys.values_list("command_name", "idempotency_key")) == [
        (CLOSE, f"inspection-agent:close:{violation}:{second}"),
        (LOG_CLOSE, f"inspection-agent:log-close:{violation}:{second}"),
    ]

    # Run twice, it proposes nothing the second time: one violation never
    # has two closings waiting.
    before = table_counts()
    assert street.propose() == {
        violation: passed_over(violation, "closing_waits"),
        untouched: passed_over(untouched, "no_later_photograph"),
    }
    assert table_counts() == before
    assert len(waiting(violation)) == 1

    # A person approves it, beside the two pictures: the violation is
    # closed as that person, and is then no violation the runner takes up.
    approved = executed(
        "approve_proposal", {"proposal_id": str(proposal.id)}, walk.admin
    )
    closing = ViolationClosing.objects.get(pk=approved["result"]["closing_id"])
    assert (closing.violation_id, closing.reason, closing.photograph_id) == (
        violation,
        "cured",
        second,
    )
    assert (closing.closed_by_type, closing.closed_by_id) == ("staff", walk.admin.id)
    assert street.propose() == {
        untouched: passed_over(untouched, "no_later_photograph")
    }


@pytest.mark.django_db
def test_the_runner_makes_its_agent_and_asks_no_model() -> None:
    """protects=`propose_closings` is code: it takes no model, and the
    agent it proposes as is the company's Inspection agent, made where
    there is none;
    fails_when=it needs a model or a reading's run before it, or proposes
    as another agent;
    no_claim=a company with no violation at all.
    """
    walk = build_walk()
    assert not Agent.objects.filter(name=AGENT_NAME).exists()
    assert propose_closings(walk.company_id) == []
    (agent,) = Agent.objects.filter(name=AGENT_NAME)
    assert CommandResult.objects.get(command_name="create_agent").idempotency_key == (
        "inspection-agent:create_agent"
    )
    assert propose_closings(walk.company_id) == []
    assert Agent.objects.filter(name=AGENT_NAME).get() == agent
    assert Proposal.objects.count() == 0


# --- Where one of the four does not hold ----------------------------------------------


@pytest.mark.django_db
def test_no_closing_is_proposed_from_a_photograph_that_was_not_read_clean(
    street: Street,
) -> None:
    """protects=a closing rests on readings: every photograph of the home
    in the latest later round was read, by a reading that is a read, and
    none has ever had a proposal of a finding of the kind;
    fails_when=a closing is proposed where a later photograph of the home
    in that round was not read, needs a person, or has or had a proposal
    of the kind, pending, rejected or approved; or none is proposed where
    the proposal was of another kind;
    no_claim=the readings are the runner's own, of scripted answers.
    """
    walk = street.walk
    # 1. Not read at all.
    not_read = street.violation()
    street.later(not_read)
    # 2. One of two photographs of the home in the round was not read.
    one_of_two = street.violation()
    street.clean(one_of_two)
    left_unread = street.later(one_of_two)
    # 3. Handed to a person, by the model and by the check.
    declined = street.violation()
    street.read(street.later(declined), declines())
    wrong_number = street.violation()
    street.read(street.later(wrong_number), answer(number_seen="7"))
    # 4. A proposal of a finding of the kind waits on it.
    proposed = street.violation()
    with_proposal = street.later(proposed)
    street.read(with_proposal, answer(found=[found(VEHICLES, "A car on the grass.")]))
    # 5. A proposal of the kind on it was rejected.
    rejected = street.violation()
    with_rejected = street.later(rejected)
    street.read(with_rejected, answer(found=[found(VEHICLES, "A trailer.")]))
    (waits,) = Proposal.objects.filter(
        status="pending", payload__photograph_id=str(with_rejected)
    )
    executed("reject_proposal", {"proposal_id": str(waits.id)}, walk.admin)
    # 6. A proposal of the kind by another agent, with no reading of it.
    by_another = street.violation()
    with_another = street.clean(by_another)
    run_command(
        FINDING,
        {"photograph_id": str(with_another), "kind": VEHICLES, "observation": "A van."},
        another_agent(walk),
    )
    # 7. A proposal of another kind does not bar a closing of this one.
    other_kind = street.violation()
    with_other_kind = street.later(other_kind)
    street.read(with_other_kind, answer(found=[found(LAWN, "Tall grass.")]))

    done = street.propose()
    assert {violation: (one.state, one.why) for violation, one in done.items()} == {
        not_read: ("passed_over", "not_read"),
        one_of_two: ("passed_over", "not_read"),
        declined: ("passed_over", "not_read"),
        wrong_number: ("passed_over", "not_read"),
        proposed: ("passed_over", "proposed_before"),
        rejected: ("passed_over", "proposed_before"),
        by_another: ("passed_over", "proposed_before"),
        other_kind: ("proposed", None),
    }
    assert done[other_kind].photograph_id == with_other_kind
    assert ViolationClosingProposal.objects.count() == 1
    assert Proposal.objects.filter(command_name=CLOSE).count() == 1

    # Once the photograph that was not read is read clean, every
    # photograph of the home in the round is read: a closing is proposed,
    # from the one of the greatest id.
    street.read(left_unread)
    again = street.propose()[one_of_two]
    assert (again.state, again.photograph_id) == ("proposed", left_unread)
    assert PhotographReading.objects.filter(photograph_id=left_unread).exists()


@pytest.mark.django_db
def test_no_closing_is_proposed_from_a_reading_held_against_another_rule(
    street: Street,
) -> None:
    """protects=a reading that found nothing says so of the rule line it
    was held against: a closing rests only on a reading held against the
    very line and the very words that stand, and that are in force;
    fails_when=a closing is proposed where the kind's rule line was
    recorded again after the reading, though with the same words, where an
    amendment replaced the section's words, where the line that stands is
    not in force, or where the kind gained its first line after the
    reading; or none is proposed where another kind's line changed;
    no_claim=one association; the lines are recorded again by a person.
    """
    walk = street.walk
    vehicles = street.violation(VEHICLES)
    trash = street.violation(TRASH)
    lawn = street.violation(LAWN)
    for violation in (vehicles, trash, lawn):
        street.clean(violation)

    # The vehicles' line is recorded again, with the same section: the
    # reading was held against another row.
    walk.rule(VEHICLES, PARKING_NUMBER)
    assert {v: (one.state, one.why) for v, one in street.propose().items()} == {
        vehicles: ("passed_over", "rule_changed"),
        # Another kind's line changed: these two are proposed.
        trash: ("proposed", None),
        lawn: ("proposed", None),
    }

    # A second association of readings: the words change and the line
    # stays, by an amendment that replaces the cited section.
    amended = street.violation(TRASH)
    street.clean(amended)
    executed(
        "record_document",
        {
            "association_id": str(walk.association_id),
            "kind": "amendment",
            "title": "First Amendment to the Rules and Regulations",
            "effective_date": "2025-03-01",
            "amends_document_id": str(walk.rules_document_id),
            "sections": [
                {"number": TRASH_NUMBER, "heading": "Trash", "body": "Bins are tidy."}
            ],
        },
        walk.admin,
    )
    assert street.propose()[amended] == passed_over(amended, "rule_changed")

    # The line that stands is not in force.
    not_in_force = street.violation(LAWN)
    street.clean(not_in_force)
    walk.rule(LAWN, "5.8", document_id=walk.taylor.document_id, in_force=False)
    assert street.propose()[not_in_force] == passed_over(not_in_force, "rule_changed")
    # In force again, by a line recorded after the reading: still another
    # row than the reading was held against.
    walk.rule(LAWN, "5.8", document_id=walk.taylor.document_id)
    assert street.propose()[not_in_force] == passed_over(not_in_force, "rule_changed")
    # A photograph read since, in a later round, is held against the line
    # that stands: a closing is proposed from it.
    later = street.clean(not_in_force, walk.round(LATER))
    proposed = street.propose()[not_in_force]
    assert (proposed.state, proposed.photograph_id) == ("proposed", later)


@pytest.mark.django_db
def test_no_closing_of_trash_containers_from_a_round_on_the_pickup_day(
    street: Street,
) -> None:
    """protects=for trash containers a clean picture shows nothing on a
    day when the rule lets them stand out: no closing is proposed from a
    round walked on the pickup weekday of the rule line or on the day
    before it;
    fails_when=a closing of a trash violation is proposed from such a
    round, none is proposed from a round on another day, or the pickup day
    bars a closing of another kind;
    no_claim=the pickup day is a Friday; the three rounds are of one week.
    """
    walk = street.walk
    days = {
        "wednesday": walk.round(WEDNESDAY),
        "thursday": walk.round(THURSDAY),
        "friday": walk.round(FRIDAY_DAY),
    }
    assert walk.rule_ids[TRASH] and FRIDAY == 4
    trash = {name: street.violation(TRASH) for name in days}
    vehicles = {name: street.violation(VEHICLES) for name in days}
    for name, round_id in days.items():
        street.clean(trash[name], round_id)
        street.clean(vehicles[name], round_id)
    done = street.propose()
    of_trash = {name: done[trash[name]] for name in days}
    assert {name: (one.state, one.why) for name, one in of_trash.items()} == {
        "wednesday": ("proposed", None),
        "thursday": ("passed_over", "pickup_day"),
        "friday": ("passed_over", "pickup_day"),
    }
    # The pickup day is the trash containers' alone.
    assert {done[vehicles[name]].state for name in days} == {"proposed"}


@pytest.mark.django_db
def test_a_closing_rests_on_the_latest_later_round_alone(street: Street) -> None:
    """protects=a cure is shown by the home's latest photograph: a closing
    is proposed from the latest round, walked after the violation's last
    sighting, that holds a photograph of the home that is not withdrawn;
    fails_when=a closing is proposed from an earlier round where a later
    one holds a photograph of the home that was not read, a withdrawn
    photograph counts as the home's latest, a round on or before the last
    sighting's is taken, or a home with no later photograph gets one;
    no_claim=three rounds of one association.
    """
    walk = street.walk
    later_round = walk.round(LATER)
    # 1. Read clean in the second round, and not read in a later one.
    stale = street.violation()
    street.clean(stale)
    street.later(stale, later_round)
    # 2. Read clean in the second round; the later round's photograph of
    # the home was withdrawn, so the second round is the latest.
    withdrawn = street.violation()
    from_second = street.clean(withdrawn)
    gone = street.later(withdrawn, later_round)
    executed(WITHDRAW, {"photograph_id": str(gone), "why": "By mistake."}, walk.system)
    # 3. Read clean in both: the later round's photograph is named.
    both = street.violation()
    street.clean(both)
    from_later = street.clean(both, later_round)
    # 4. A second photograph of the first round, read clean: it is no
    # later photograph.
    same_round = street.violation()
    street.clean(same_round, walk.taylor.first_round)
    # 5. A violation whose last sighting is of the second round: a clean
    # photograph of that round is no later one either.
    seen_again = street.violation()
    sighting = street.later(seen_again)
    executed(
        FINDING,
        {
            "photograph_id": str(sighting),
            "kind": VEHICLES,
            "observation": SEEN[VEHICLES],
        },
        walk.admin,
    )
    street.clean(seen_again)

    done = street.propose()
    assert {v: (one.state, one.why, one.photograph_id) for v, one in done.items()} == {
        stale: ("passed_over", "not_read", None),
        withdrawn: ("proposed", None, from_second),
        both: ("proposed", None, from_later),
        same_round: ("passed_over", "no_later_photograph", None),
        seen_again: ("passed_over", "no_later_photograph", None),
    }


# --- A closing waits, and what follows a rejection ------------------------------------


@pytest.mark.django_db
def test_no_closing_while_one_waits_and_none_again_from_a_rejected_photograph(
    street: Street,
) -> None:
    """protects=one violation never has two closings waiting, a closing
    that was proposed from a photograph and rejected is not proposed again
    from it, and a later round can lead to a new proposal;
    fails_when=a second closing is proposed while one waits, whoever
    proposed the first, a rejected closing is proposed again from the same
    photograph, or no closing is proposed from a later round after a
    rejection;
    no_claim=the rejection is a person's, through `reject_proposal`.
    """
    walk = street.walk
    violation = street.violation()
    photograph = street.clean(violation)
    # Another agent's proposal to close it waits: the runner proposes none.
    other = run_command(
        CLOSE,
        {
            "violation_id": str(violation),
            "reason": "cured",
            "photograph_id": str(photograph),
            "note": "Seen put right.",
        },
        another_agent(walk),
    )
    assert other.outcome == "proposed" and other.result is not None
    assert street.propose() == {violation: passed_over(violation, "closing_waits")}
    assert not ViolationClosingProposal.objects.exists()
    executed(
        "reject_proposal", {"proposal_id": other.result["proposal_id"]}, walk.admin
    )

    # Now the runner proposes, and a person rejects.
    first = street.propose()[violation]
    assert (first.state, first.photograph_id) == ("proposed", photograph)
    executed("reject_proposal", {"proposal_id": str(first.proposal_id)}, walk.admin)
    assert waiting(violation) == []
    # Nothing from that photograph again, however often it runs.
    for _ in range(2):
        assert street.propose() == {
            violation: passed_over(violation, "proposed_from_it")
        }
    assert ViolationClosingProposal.objects.count() == 1
    assert Proposal.objects.filter(command_name=CLOSE).count() == 2

    # A later round, read clean, leads to a new proposal, from its own
    # photograph.
    later = street.clean(violation, walk.round(LATER))
    second = street.propose()[violation]
    assert (second.state, second.photograph_id) == ("proposed", later)
    assert second.proposal_id != first.proposal_id
    assert sorted(
        ViolationClosingProposal.objects.values_list("photograph_id", flat=True)
    ) == sorted([photograph, later])
    assert [proposal.id for proposal in waiting(violation)] == [second.proposal_id]


@pytest.mark.django_db
def test_a_closing_the_runner_proposed_keeps_its_photograph(street: Street) -> None:
    """protects=a proposal never waits on a photograph nobody can open: a
    photograph that a waiting closing names cannot be withdrawn;
    fails_when=the photograph a proposed closing names is withdrawn while
    the proposal waits, or cannot be withdrawn once it was rejected;
    no_claim=the command's own refusals are held by its own tests; here
    the proposal is the runner's.
    """
    walk = street.walk
    violation = street.violation()
    photograph = street.clean(violation)
    proposed = street.propose()[violation]
    assert proposed.state == "proposed"
    payload = {"photograph_id": str(photograph), "why": "By mistake."}
    refused = run_command(WITHDRAW, payload, walk.system)
    assert (refused.outcome, refused.error_code) == ("rejected_invalid", "in_use")
    executed("reject_proposal", {"proposal_id": str(proposed.proposal_id)}, walk.admin)
    executed(WITHDRAW, payload, walk.system)
    # The home then has no later photograph.
    assert street.propose() == {
        violation: passed_over(violation, "no_later_photograph")
    }


# --- The agent proposes and nothing is carried out ------------------------------------


@pytest.mark.django_db
def test_a_closing_that_is_carried_out_stops_the_run_and_leaves_no_row(
    street: Street, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the agent proposes and no more: where a call of
    `close_violation` ends `executed` all the same, the violation's
    transaction is rolled back and the run stops; where the level is `off`
    no closing is proposed; and a call that ends anything else writes no
    row and is counted;
    fails_when=a closing, a proposal or a record of one is left after a
    call that was carried out, the run goes on, a closing is proposed with
    the level `off`, or a refused call leaves a row;
    no_claim=the action layer never carries the command out for an agent;
    the call is made to end so by a stand-in for `execute` that carries it
    out as a staff member.
    """
    walk = street.walk
    first, second = street.violation(), street.violation()
    street.clean(first)
    street.clean(second)
    inspection._agent(walk.company_id)

    # No level lets the command through for an agent.
    refused = run_command(
        "set_autonomy_level", {"command_name": CLOSE, "level": "auto"}, walk.admin
    )
    assert refused.detail == "payload: level_not_allowed"

    # With the level `off`, nothing is proposed, and nothing is called.
    walk.set_level(CLOSE, "off", walk.association_id)
    before = table_counts()
    assert street.propose() == {
        first: passed_over(first, "level_off"),
        second: passed_over(second, "level_off"),
    }
    assert table_counts() == before
    walk.set_level(CLOSE, "suggest", walk.association_id)

    # An agent that is no longer active: its call is refused, no row is
    # written, and the run goes on to the next violation.
    Agent.objects.filter(name=AGENT_NAME).update(is_active=False)
    assert street.propose() == {
        first: passed_over(first, "denied_permission (forbidden)"),
        second: passed_over(second, "denied_permission (forbidden)"),
    }
    assert not ViolationClosingProposal.objects.exists()
    assert Proposal.objects.count() == 0
    Agent.objects.filter(name=AGENT_NAME).update(is_active=True)

    calls: list[str] = []

    def carried_out(name: str, payload: Any, key: str, actor: Any) -> Any:
        calls.append(name)
        if name == CLOSE:
            # As a person, for whom the command is carried out.
            return execute(name, payload, key, walk.admin)
        return execute(name, payload, key, actor)

    monkeypatch.setattr(inspection, "execute", carried_out)
    before = table_counts()
    with pytest.raises(RunStopped, match="was carried out") as stopped:
        street.propose()
    assert "may only propose" in stopped.value.reason
    assert "was not closed" in stopped.value.reason
    # The first violation's closing was carried out, and nothing after it
    # was called: neither its log nor the second violation's closing.
    assert calls == [CLOSE]
    assert table_counts() == before
    assert not ViolationClosing.objects.exists()
    assert not ViolationClosingProposal.objects.exists()


@pytest.mark.django_db
def test_a_log_that_is_refused_leaves_no_proposed_closing(
    street: Street, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a proposed closing and the record of it are one thing:
    where `log_closing_proposal` does not end `executed`, the violation's
    transaction is rolled back, its proposal with it;
    fails_when=a proposal to close is left with no record that the runner
    made it, or the run stops;
    no_claim=the log is made to be refused by a stand-in for `execute`
    that hands it another agent's proposal.
    """
    walk = street.walk
    first, second = street.violation(), street.violation()
    street.clean(first)
    street.clean(second)
    inspection._agent(walk.company_id)
    # A proposal of another command, which the record of a closing cannot
    # name.
    stray = run_command(
        "create_vendor", {"name": "A Vendor", "trade": "plumbing"}, another_agent(walk)
    )
    assert stray.outcome == "proposed" and stray.result is not None
    stray_id = stray.result["proposal_id"]
    calls: list[str] = []

    def refused_log(name: str, payload: Any, key: str, actor: Any) -> Any:
        if name == LOG_CLOSE and payload["violation_id"] == str(first):
            payload = {**payload, "proposal_id": stray_id}
        outcome = execute(name, payload, key, actor)
        calls.append(f"{name}: {outcome.outcome}")
        return outcome

    monkeypatch.setattr(inspection, "execute", refused_log)
    before = table_counts()
    done = street.propose()
    assert calls == [
        f"{CLOSE}: proposed",
        f"{LOG_CLOSE}: rejected_invalid",
        f"{CLOSE}: proposed",
        f"{LOG_CLOSE}: executed",
    ]
    assert done[first] == passed_over(first, "rejected_invalid (proposal_mismatch)")
    assert done[second].state == "proposed"
    # The first violation's proposal went with its transaction; the
    # second's is there, with its record.
    assert waiting(first) == []
    assert [proposal.id for proposal in waiting(second)] == [done[second].proposal_id]
    assert table_counts() == {
        **before,
        "proposal": before["proposal"] + 1,
        "violation_closing_proposal": 1,
        "command_result": before["command_result"] + 2,
        "audit_entry": before["audit_entry"] + 2,
    }

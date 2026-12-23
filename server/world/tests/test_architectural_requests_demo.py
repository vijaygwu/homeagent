"""The demo's step of the requests two owners send to change their homes,
with real commands, on the world of seed 1 at the small scale
(docs/specs/m4-8-architectural-request-agent.md, "The demo and the gate";
hosting rule 4 of CLAUDE.md).

A copy that held what the first 78 steps loaded runs the list through this
piece's step on that database at its next release: the 78 are found there,
and the one step of this piece executes. The step after it, one
association more, is server/world/tests/test_onboarding_demo.py's. Every release
after that runs this one again, on a database that visitors have used, and
it must then end well and execute nothing: a release that fails is a deploy
that fails.

Nothing is stubbed. The one thing that differs from a host is the scale, as
in server/world/tests/test_owner_questions_demo.py. Every test here is
rolled back.
"""

import dataclasses
import datetime
from collections import Counter
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from django.core.management import get_commands

from actions.models import Agent, Proposal
from agents.management.commands import seed_architectural_requests as seeding
from agents.management.commands.seed_owner_questions import the_owner
from agents.tests.close_world import rolled_back
from architectural.models import (
    REQUESTS_A_DAY,
    ArchitecturalDecideBy,
    ArchitecturalDecision,
    ArchitecturalReading,
    ArchitecturalRequest,
)
from architectural.submitting import submit
from audit.models import AuditEntry
from conftest import PASSWORD, executed
from portal import logins
from portal.models import PortalInvite, PortalUser
from tenancy.context import set_company
from tenancy.models import Person
from world import demo
from world.management.commands import load_demo as command
from world.replay import read_target
from world.tests.loading import Ran, read_id_map, run
from world.tests.owner_mailing import MANAGER, person
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the last of them the
# owners' questions, the steps with this piece's own, which is where every
# load here stops, and the list. The step after it, one association more
# (docs/specs/m5-1-association-onboarding.md), is another piece's.
BEFORE = 78
THROUGH = ("--steps", "79")
ALL = 82
SEED = "seed_architectural_requests"
SUBMIT = "submit_architectural_request"
DAY = "record_architectural_decide_by_day"
# The matchings of the fourteen reconciled months, once more at a second
# load.
MATCHING = "match_bank_statement"
MATCHINGS = 28
# What the step leaves on a copy nobody has used, an entry for each call: the
# owner of assoc-003 has no login yet, and the one of assoc-001 has.
OF_THE_LOGIN = {"invite_owner": 1, "activate_portal_login": 1}
OF_THE_AGENT = {"create_agent": 1}
OF_ONE_REQUEST = {SUBMIT: 1, f"{DAY} proposed": 1, "log_architectural_reading": 1}
OF_THE_REQUESTS = OF_THE_AGENT | {name: 2 for name in OF_ONE_REQUEST}
BY_COMMAND = OF_THE_LOGIN | OF_THE_REQUESTS
# The days each association's declaration gives the committee, in the order
# the requests are sent.
DAYS = {seeding.ROOF.text: 60, seeding.PERGOLA.text: 45}


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


def hosted_copy(folder: Path) -> UUID:
    """What a hosted copy holds before this piece: the first 78 steps. The
    company is left set."""
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    company_id = UUID(read_id_map(folder)["company"])
    set_company(company_id)
    assert not ArchitecturalRequest.objects.exists()
    return company_id


def entries(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def seed(folder: Path, company_id: UUID) -> list[str]:
    """The command by itself, which must end well: the lines it printed.
    The company is set again afterwards."""
    ran: Ran = run(SEED, folder)
    set_company(company_id)
    assert ran.exit_code == 0, ran.output
    return ran.output.splitlines()


def gained(count: int) -> str:
    return f"architectural requests: the company gained {count} audit entries"


def left(asked: seeding.Asked, reason: str) -> str:
    return (
        f"architectural requests: {asked.association}: {reason}; this request was left"
    )


def texts() -> list[str]:
    """The texts of the requests, in the order they were sent."""
    return list(
        ArchitecturalRequest.objects.order_by("id").values_list("text", flat=True)
    )


def by_text() -> dict[str, ArchitecturalReading]:
    return {
        reading.request.text: reading
        for reading in ArchitecturalReading.objects.select_related(
            "request", "proposal"
        )
    }


def test_the_step_is_the_demos_79th() -> None:
    """protects=hosting rule 4: `load_demo` holds its new step after every
    step a hosted copy holds, and no step that exists is changed;
    fails_when=the list holds another number of steps than 82; the step is
    missing, stands twice or anywhere but as the 79th; it is given anything
    but the folder, writes a report or is handed `--expect-replay`; one of
    the 78 before it is changed or moved; or the help or the docstring of
    `load_demo` does not name `--steps 78`;
    no_claim=the list alone: the tests below run it.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (one.command, one.command_line(folder, expect_replay=True))
        for one in demo.DEMO_STEPS
    ]
    assert lines[BEFORE] == (SEED, ["--dir", str(folder)])
    assert demo.DEMO_STEPS[BEFORE].report is None
    assert [name for name, _ in lines].count(SEED) == 1
    assert [
        (one.command, one.command_line(folder, expect_replay=False))
        for one in demo.DEMO_STEPS[:BEFORE]
    ] == expected_steps(folder)[:BEFORE]
    assert get_commands()[SEED] == "agents"
    said = "--steps 78 what it held before an owner asked to change their home,"
    assert said in " ".join(command.Command.help.split())
    assert "`--steps 78` what it held before an owner asked to change" in " ".join(
        (command.__doc__ or "").split()
    )


@pytest.mark.django_db
def test_the_next_release_gains_the_requests_and_a_later_one_gains_nothing(
    tmp_path: Path, small_demo: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=hosting rule 4: a hosted copy that holds the first 78 steps
    gains the two requests at its next load, once, and a release after
    that, on a copy a visitor has used, executes nothing and changes
    nothing the visitor did;
    fails_when=the first 79 steps on that database gain other entries than the
    28 matchings and the 9 of this step; the requests are not the roof of an
    owner of assoc-003 and the pergola of the owner of assoc-001 whose login
    the 78th step made; either is not read, once, by the stand-in, with the
    day its declaration gives, counted from the day before it was sent, as a
    proposal that waits; a day or a decision is recorded; the pergola's
    reading does not call the colors and the materials missing, or the
    roof's calls anything so; the step prints more than its one line; or,
    after a visitor approved one day, dismissed the other and closed that
    request, those steps exit other than 0 or gain an entry;
    no_claim=seed 1 at the small scale, in one process; the full world and
    a new process are scripts/check_prod.sh's.
    """
    folder = tmp_path / "world"
    company_id = hosted_copy(folder)
    before = entries(company_id)
    first_login = PortalUser.objects.get()
    capsys.readouterr()

    ran = run("load_demo", folder, *THROUGH, "--expect-replay")
    assert ran.exit_code == 0, ran.output
    total = MATCHINGS + sum(BY_COMMAND.values())
    assert total == 37
    assert ran.output.splitlines()[-2:] == [
        f"load_demo: step {BEFORE + 1} ({SEED}) of {ALL}: --dir {folder}",
        (
            f"load_demo: the first {BEFORE + 1} of {ALL} steps ran; the company "
            f"gained {total} audit entries"
        ),
    ]
    said = [
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("architectural requests")
    ]
    assert said == [gained(sum(BY_COMMAND.values()))]
    assert entries(company_id) - before == Counter({MATCHING: MATCHINGS} | BY_COMMAND)

    assert texts() == [asked.text for asked in seeding.REQUESTS]
    ids = read_id_map(folder)
    for asked in seeding.REQUESTS:
        owner_id, unit_id = the_owner(read_target(folder, asked.association))
        request = ArchitecturalRequest.objects.select_related("portal_user").get(
            text=asked.text
        )
        assert request.portal_user.person_id == owner_id
        assert request.portal_user.is_active
        assert (request.unit_id, request.kind) == (unit_id, asked.kind)
        assert str(request.association_id) == ids["associations"][asked.association]
        assert request.follows_id is None
    assert PortalUser.objects.count() == 2
    assert (
        ArchitecturalRequest.objects.get(text=seeding.PERGOLA.text).portal_user_id
        == first_login.id
    )

    readings = by_text()
    assert set(readings) == set(DAYS)
    for text, reading in readings.items():
        day = reading.request.sent_on + datetime.timedelta(days=DAYS[text] - 1)
        assert (reading.outcome, reading.disposition) == ("read", "usable")
        assert reading.model == "stand-in"
        assert (reading.limit_days, reading.day) == (DAYS[text], day)
        assert reading.given_read
        assert reading.proposal is not None
        assert reading.proposal.command_name == DAY
        assert reading.proposal.status == "pending"
    assert readings[seeding.ROOF.text].missing == []
    assert sorted(readings[seeding.PERGOLA.text].missing) == ["colors", "materials"]
    assert readings[seeding.ROOF.text].silence_means == "approved"
    assert readings[seeding.PERGOLA.text].silence_means == "denied"
    assert Agent.objects.filter(name="Architectural request agent").count() == 1
    assert not ArchitecturalDecideBy.objects.exists()
    assert not ArchitecturalDecision.objects.exists()

    # A visitor decides, and the release after that finds it as it stands.
    manager = person(ids, MANAGER)
    roof, pergola = readings[seeding.ROOF.text], readings[seeding.PERGOLA.text]
    executed("approve_proposal", {"proposal_id": str(roof.proposal_id)}, manager)
    executed("reject_proposal", {"proposal_id": str(pergola.proposal_id)}, manager)
    executed(
        "decide_architectural_request",
        {
            "request_id": str(pergola.request_id),
            "replaces_id": None,
            "outcome": "closed",
            "text": "Withdrawn by the owner.",
        },
        manager,
    )
    again = run(
        "load_demo", folder, *THROUGH, "--expect-replay", "--expect-entries", "0"
    )
    assert again.exit_code == 0, again.output
    set_company(company_id)
    assert len(texts()) == 2
    assert ArchitecturalDecideBy.objects.get().day == roof.day
    assert ArchitecturalDecision.objects.get().outcome == "closed"
    assert sorted(
        Proposal.objects.filter(command_name=DAY).values_list("status", flat=True)
    ) == ["approved", "rejected"]


@pytest.mark.django_db
def test_the_step_ends_well_where_a_visitor_stood_first(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=on a copy a visitor used before the step came, it changes no
    login that is there, says in one line for each request it left what
    stopped it, still sends the other, and exits 0, and what it left is done
    by a later release once nothing stops it;
    fails_when=a person with no email address, a shut login or the asker's
    sixth request of the day exits other than 0, prints more than its line
    and the count, or keeps the other request from being sent; a line holds
    an email address or a name; a login that is there is given another
    password or invite; a shut login is opened or asked with, or makes an
    entry; or a release after the shut login was opened does not send its
    request;
    no_claim=seed 1 at the small scale; another refusal takes the same way
    out.
    """
    folder = tmp_path / "world"
    company_id = hosted_copy(folder)
    ids = read_id_map(folder)
    manager = person(ids, MANAGER)
    roof_owner, _ = the_owner(read_target(folder, seeding.ROOF.association))
    owner, unit_id = the_owner(read_target(folder, seeding.PERGOLA.association))
    one = sum(OF_ONE_REQUEST.values())
    agent = sum(OF_THE_AGENT.values())

    # A person with no address to be invited at: the refused invite is one
    # entry.
    with rolled_back(company_id):
        Person.objects.filter(pk=roof_owner).update(email=None)
        assert seed(folder, company_id) == [
            left(seeding.ROOF, "invite_owner ended no_email"),
            gained(1 + agent + one),
        ]
        assert texts() == [seeding.PERGOLA.text]

    # The visitor's own login for the first owner is used as it is.
    with rolled_back(company_id):
        invite = executed("invite_owner", {"person_id": str(roof_owner)}, manager)
        logins.set_password(company_id, UUID(invite["invite_id"]), PASSWORD)
        kept = list(PortalUser.objects.order_by("id").values())
        invites = PortalInvite.objects.count()
        before = entries(company_id)
        assert seed(folder, company_id) == [gained(sum(OF_THE_REQUESTS.values()))]
        assert entries(company_id) - before == Counter(OF_THE_REQUESTS)
        assert list(PortalUser.objects.order_by("id").values()) == kept
        assert PortalInvite.objects.count() == invites

    # One that has sent its requests of the day is refused another.
    with rolled_back(company_id):
        login = PortalUser.objects.get(person_id=owner)
        for number in range(REQUESTS_A_DAY):
            sent = submit(
                login,
                {
                    "unit_id": str(unit_id),
                    "kind": "other",
                    "text": f"Request {number}.",
                    "follows_id": None,
                },
                uuid4(),
            )
            assert sent.outcome == "executed"
        assert seed(folder, company_id) == [
            left(seeding.PERGOLA, "submit_architectural_request ended too_many_today"),
            gained(sum(OF_THE_LOGIN.values()) + agent + one + 1),
        ]
        assert ArchitecturalRequest.objects.count() == REQUESTS_A_DAY + 1

    # A shut one stays shut, and is asked with once it is opened.
    access = {"person_id": str(owner)}
    executed("set_portal_access", access | {"active": False}, manager)
    assert seed(folder, company_id) == [
        left(seeding.PERGOLA, "the owner's login is shut"),
        gained(sum(OF_THE_LOGIN.values()) + agent + one),
    ]
    assert not PortalUser.objects.get(person_id=owner).is_active
    assert texts() == [seeding.ROOF.text]
    assert seed(folder, company_id) == [
        left(seeding.PERGOLA, "the owner's login is shut"),
        gained(0),
    ]
    executed("set_portal_access", access | {"active": True}, manager)
    assert seed(folder, company_id) == [gained(one)]
    assert texts() == [seeding.ROOF.text, seeding.PERGOLA.text]
    assert seed(folder, company_id) == [gained(0)]

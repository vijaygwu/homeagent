"""The demo's step of the questions an owner asks in the portal, with real
commands, on the world of seed 1 at the small scale
(docs/specs/m4-3-homeowner-assistant.md, "The stand-in and the demo";
hosting rule 4 of CLAUDE.md).

A copy that held what the first 77 steps loaded ran the list through this
piece's step, the 78th, on that database: the 77 are found there, and the
one step of this piece executes. Every release after that runs it again, on a
database that visitors have used, and it must then end well and execute
nothing: a release that fails is a deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale, as
in server/world/tests/test_owner_reply_demo.py. Every test here is rolled
back.
"""

import dataclasses
from collections import Counter
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from django.core.management import get_commands

from actions.models import Proposal
from agents.management.commands import seed_owner_questions as seeding
from agents.tests.close_world import rolled_back
from assistant import asking
from assistant.models import (
    AssistantAnswer,
    AssistantReading,
    OwnerQuestion,
    OwnerQuestionHandling,
)
from assistant.status import OWNER_QUESTION_STATUSES, owner_questions_with_status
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
# Owner reply agent's drafts, this piece's own, and the list's
# length.
BEFORE = 77
THIS = 78
ALL = 80
# This piece's step and no later one: `--steps 78`.
THROUGH = ("--steps", str(THIS))
SEED = "seed_owner_questions"
POST = "post_assistant_answer"
# The matchings of the fourteen reconciled months, once more at a second
# load.
MATCHING = "match_bank_statement"
MATCHINGS = 28
# What the step leaves on a copy nobody has used, an entry for each call.
OF_THE_LOGIN = {"invite_owner": 1, "activate_portal_login": 1}
OF_THE_QUESTIONS = {
    "create_agent": 1,
    "ask_owner_question": 6,
    f"{POST} proposed": 4,
    "log_assistant_reading": 6,
    "approve_proposal": 1,
    POST: 1,
    "reply_to_owner_question": 1,
}
BY_COMMAND = {**OF_THE_LOGIN, **OF_THE_QUESTIONS}
BY_STATUS = {
    "new": 0,
    "to_approve": 3,
    "needs_person": 1,
    "answered": 1,
    "replied": 1,
    "closed": 0,
}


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
    """What a hosted copy holds before this piece: the first 77 steps. The
    company is left set."""
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    company_id = UUID(read_id_map(folder)["company"])
    set_company(company_id)
    assert not OwnerQuestion.objects.exists()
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
    return f"owners' questions: the company gained {count} audit entries"


def by_status() -> dict[str, int]:
    return {
        status: OwnerQuestion.objects.filter(
            owner_questions_with_status(status)
        ).count()
        for status in OWNER_QUESTION_STATUSES
    }


def test_the_step_is_the_demos_78th() -> None:
    """protects=hosting rule 4: `load_demo` holds its new step after every
    step a hosted copy holds, and no step that exists is changed;
    fails_when=the list holds another number of steps than 80; the step is
    missing, stands twice or anywhere but as the 78th; it is given anything
    but the folder, writes a report or is handed `--expect-replay`; one of
    the 77 before it is changed or moved; or the help or the docstring of
    `load_demo` does not name `--steps 77`;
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
    said = "--steps 77 what it held before an owner asked questions in the portal,"
    assert said in " ".join(command.Command.help.split())
    assert "`--steps 77` what it held before an owner asked questions" in " ".join(
        (command.__doc__ or "").split()
    )


@pytest.mark.django_db
def test_the_next_release_gains_the_questions_and_a_later_one_gains_nothing(
    tmp_path: Path, small_demo: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=hosting rule 4: a hosted copy that holds the first 77 steps
    gains the six questions at its next load, once, and a release after
    that, on a copy a visitor has used, executes nothing and changes
    nothing the visitor did;
    fails_when=the list through this step on that database gains other entries than the
    28 matchings and the 21 calls and one login of this step; the questions
    are not three to approve, one that needs a person, one answered and one
    replied to; the roof's answer or the road's reply is another's than the
    manager's; what waits is not of what is owed, the last payment and the
    pets; the step prints more than its one line; or, after a visitor
    approved one draft, rejected another, closed the question on the key and
    sent the roof back to a person, that list exits other than 0, gains
    an entry or changes a question's status;
    no_claim=seed 1 at the small scale, in one process; the full world and
    a new process are scripts/check_prod.sh's.
    """
    folder = tmp_path / "world"
    company_id = hosted_copy(folder)
    before = entries(company_id)
    capsys.readouterr()

    ran = run("load_demo", folder, *THROUGH, "--expect-replay")
    assert ran.exit_code == 0, ran.output
    total = MATCHINGS + sum(BY_COMMAND.values())
    assert total == 50
    assert ran.output.splitlines()[-2:] == [
        f"load_demo: step {THIS} ({SEED}) of {ALL}: --dir {folder}",
        (
            f"load_demo: the first {THIS} of {ALL} steps ran; the company gained "
            f"{total} audit entries"
        ),
    ]
    said = [
        line
        for line in capsys.readouterr().out.splitlines()
        if line.startswith("owners' questions")
    ]
    assert said == [gained(sum(BY_COMMAND.values()))]
    assert entries(company_id) - before == Counter({MATCHING: MATCHINGS} | BY_COMMAND)
    assert by_status() == BY_STATUS
    login = PortalUser.objects.get()
    assert login.is_active
    assert set(OwnerQuestion.objects.values_list("portal_user_id", flat=True)) == {
        login.id
    }
    manager = person(read_id_map(folder), MANAGER)
    assert manager.id is not None
    answer = AssistantAnswer.objects.select_related("question").get()
    assert (answer.question.text, answer.staff_user_id) == (seeding.ROOF, manager.id)
    handled = OwnerQuestionHandling.objects.select_related("question").get()
    assert (handled.question.text, handled.reply, handled.staff_user_id) == (
        seeding.ROAD,
        seeding.ROAD_REPLY,
        manager.id,
    )
    waiting = {
        reading.question.text: str(reading.proposal_id)
        for reading in AssistantReading.objects.select_related("question").filter(
            proposal__status="pending"
        )
    }
    assert set(waiting) == {seeding.OWED, seeding.LAST_PAYMENT, seeding.PETS}
    assert set(AssistantReading.objects.values_list("model", flat=True)) == {"stand-in"}

    # A visitor decides, and the release after that finds it as it stands.
    executed("approve_proposal", {"proposal_id": waiting[seeding.PETS]}, manager)
    executed("reject_proposal", {"proposal_id": waiting[seeding.OWED]}, manager)
    key = OwnerQuestion.objects.get(text=seeding.KEY)
    executed("close_owner_question", {"question_id": str(key.id)}, manager)
    assert asking.ask_for_a_person(login, answer.question_id).outcome == "executed"
    stood = by_status()
    again = run(
        "load_demo", folder, *THROUGH, "--expect-replay", "--expect-entries", "0"
    )
    assert again.exit_code == 0, again.output
    set_company(company_id)
    assert by_status() == stood
    assert stood != BY_STATUS


@pytest.mark.django_db
def test_the_step_ends_well_where_a_visitor_stood_first(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=on a copy a visitor used before the step came, it changes no
    login that is there, says in one line what stopped it, leaves the rest
    and exits 0, and what it left is done by a later release once nothing
    stops it;
    fails_when=a login that is there is given another password or invite, or
    its owner is not asked for; a shut login is opened or asked with, or
    makes an entry; an invite that is refused, for a person with no email
    address, or a question that is refused, the asker's eleventh of the day,
    exits other than 0 or prints more than its line and the count; a line
    holds an email address or a name; or a release after the shut login was
    opened does not ask the six;
    no_claim=seed 1 at the small scale; another refusal takes the same way
    out.
    """
    folder = tmp_path / "world"
    company_id = hosted_copy(folder)
    ids = read_id_map(folder)
    manager = person(ids, MANAGER)
    owner_id, unit_id = seeding.the_owner(read_target(folder, seeding.ASSOCIATION))
    of_questions = sum(OF_THE_QUESTIONS.values())

    # A person with no address to be invited at.
    with rolled_back(company_id):
        Person.objects.filter(pk=owner_id).update(email=None)
        said = seed(folder, company_id)
        assert said == [
            "owners' questions: invite_owner ended no_email; the rest was left",
            gained(1),
        ]
        assert not PortalUser.objects.exists() and not OwnerQuestion.objects.exists()

    # The visitor's own login for that owner.
    invite = executed("invite_owner", {"person_id": str(owner_id)}, manager)
    login = logins.set_password(company_id, UUID(invite["invite_id"]), PASSWORD)
    kept = PortalUser.objects.values().get()

    # An active one is used as it is.
    with rolled_back(company_id):
        before = entries(company_id)
        assert seed(folder, company_id) == [gained(of_questions)]
        assert entries(company_id) - before == Counter(OF_THE_QUESTIONS)
        assert PortalUser.objects.values().get() == kept
        assert PortalInvite.objects.count() == 1
        assert by_status() == BY_STATUS

    # One that has asked its ten questions of the day is refused another.
    with rolled_back(company_id):
        for number in range(10):
            asked = asking.ask(login, unit_id, f"Question {number}?", uuid4())
            assert asked.outcome == "executed"
        said = seed(folder, company_id)
        assert len(said) == 2 and said[1] == gained(1)
        assert said[0].startswith("owners' questions: ask_owner_question ended ")
        assert said[0].endswith("; the rest was left")
        assert OwnerQuestion.objects.count() == 10

    # A shut one stays shut, and is asked with once it is opened.
    access = {"person_id": str(owner_id)}
    executed("set_portal_access", access | {"active": False}, manager)
    assert seed(folder, company_id) == [
        "owners' questions: the owner's login is shut; the rest was left",
        gained(0),
    ]
    assert not PortalUser.objects.get().is_active
    assert not OwnerQuestion.objects.exists()
    executed("set_portal_access", access | {"active": True}, manager)
    assert PortalUser.objects.get().is_active
    assert seed(folder, company_id) == [gained(of_questions)]
    assert by_status() == BY_STATUS
    assert Proposal.objects.filter(command_name=POST).count() == 4
    assert seed(folder, company_id) == [gained(0)]

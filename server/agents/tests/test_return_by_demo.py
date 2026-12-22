"""The demo's step of the questionnaire with a return-by day, with real
commands, on the world of seed 1 at the small scale (hosting rule 4 of
CLAUDE.md, and W1-24 and W1-25 of docs/specs/w1-when-it-is-due.md).

A hosted copy holds what the first 61 steps loaded. Its next release runs
the whole list on that database: the 61 are found there, and the step
takes one questionnaire in, with a return-by day and a lender's contact.
Every release after that runs the step again, on a database that visitors
have used, and it must then execute nothing and end well: a release that
fails is a deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/agents/tests/test_lender_demo.py does.
scripts/check_prod.sh runs the full world in the image a host runs.

Every test here is rolled back.
"""

import dataclasses
import datetime
import re
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import get_commands
from django.db import transaction

from actions.models import Proposal
from agents.management.commands import seed_lender_return_by as step_module
from agents.models import (
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import StandInQuestionnaireModel
from agents.tests.lender_support import not_found
from audit.models import AuditEntry
from conftest import PASSWORD, run_command, staff_actor
from tenancy.context import set_company
from world import demo, params
from world.management.commands import load_demo as command
from world.tests.loading import Json, Ran, read_id_map, read_world, run
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, and the list's length
# today: the two steps of the staff's names
# (docs/specs/n1-names-and-records.md) come after this piece's one, the
# two of who checked and what was sent
# (docs/specs/r1-who-checked-and-what-was-sent.md) after those, the two of
# the inspections (docs/specs/m4-7-1-inspections.md) after them, the
# one of the agent that reads the photographs
# (docs/specs/m4-7-2-photograph-reading.md) after those, the two of
# the owners' emails (docs/specs/m4-2-1-owner-emails.md) after it, the one
# of the second budget (docs/specs/m3-4-where-the-assessments-go.md) after
# them, and the four of three more kinds
# (docs/specs/m4-7-3-three-more-kinds.md) last. Written out here, not
# taken from the code.
BEFORE = 61
ALL = 79
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
STEP = "seed_lender_return_by"
# The key the step takes its questionnaire in under.
KEY = "demo:lender:3"
# What the step leaves, written out here: a questionnaire of the second
# association's second home, from the world's second lender, with its two
# days and a contact that is made up for this project.
ASSOCIATION = "assoc-002"
LENDER = "Tessway Mortgage"
RECEIVED = datetime.date(2025, 3, 12)
RETURN_BY = datetime.date(2025, 3, 26)
CONTACT_NAME = "Marlow Quince"
CONTACT_EMAIL = "marlow.quince@example.com"
CONTACT_PHONE = "555-0147"
# The lender of the two questionnaires the 53rd step left.
EARLIER_LENDER = "Larkmoor Home Loans"
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
# What the list's 67th and 68th steps execute on a database that does not
# hold them: one command for each line of the file the first of them writes
# beside the world, which at the small scale holds 8 rule lines, 2 rounds,
# 200 photographs, 16 findings, 15 notices and 2 closings.
INSPECTIONS = 8 + 2 + 200 + 16 + 15 + 2
# What the list's 69th step leaves on a database that does not hold it, an
# audit entry for each: the Inspection agent is made, 98 readings are
# recorded, 7 findings and 6 closings are proposed, and the 6 closings are
# recorded as proposed. And the proposals it leaves waiting.
READINGS = 1 + 98 + 7 + 6 + 6
READINGS_WAIT = ["close_violation"] * 6 + ["record_inspection_finding"] * 7
# What the list's 70th and 71st steps execute on a database that does not
# hold them: one command for each line of the file the first of them writes
# beside the world, which at the small scale holds 16 owners' emails, 4
# replies and 1 setting aside. None of them leaves a proposal.
OWNER_EMAILS = 16 + 4 + 1
# What the list's 72nd step executes on a database that does not hold it:
# one budget adopted, the world's of 2026 for the second association. It
# leaves no proposal.
SECOND_BUDGET = 1
# What the list's last four steps leave on a database that does not hold
# them, an audit entry for each: one command for each line of the world's
# two second files, which at the small scale hold 2 documents, 5 rule
# lines, one round and its 10 photographs, and then the agent's reading of
# that round, 10 readings recorded and 6 findings proposed. And the
# proposals they leave waiting.
MORE_KINDS = 2 + 5 + 1 + 10 + 10 + 6
MORE_KINDS_WAIT = ["record_inspection_finding"] * 6

GAINED = re.compile(r"; the company gained (\d+) audit entries$")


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


def load_demo(folder: Path, *flags: str) -> Ran:
    """Run `load_demo` on `folder`, as `manage.py` does, through the
    list's 76th step: a `--steps` among the flags stands in its place."""
    return run("load_demo", folder, "--steps", str(LOADED), *flags)


def gained(ran: Ran) -> int:
    """How many audit entries a load that ended well said its company
    gained."""
    assert ran.exit_code == 0, ran.output
    found = GAINED.search(ran.output.splitlines()[-1])
    assert found is not None, ran.output
    return int(found.group(1))


def rows(company_id: UUID) -> list[dict[str, Any]]:
    """Every lender questionnaire of the company, oldest first, each as
    its whole row."""
    set_company(company_id)
    return [
        dict(row)
        for row in LenderQuestionnaire.objects.order_by("created_at", "id").values()
    ]


def waiting(company_id: UUID) -> list[str]:
    """The commands of the proposals that wait, sorted."""
    set_company(company_id)
    return sorted(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    )


def second_unit(world: Json, ids: Json, association: str) -> UUID:
    """The id of the association's second home in key order."""
    keys = sorted(
        unit["key"] for unit in world["units"] if unit["association"] == association
    )
    return UUID(ids["units"][keys[1]])


def test_the_step_follows_the_61_and_stands_before_the_staffs_names() -> None:
    """protects=W1-24: a copy that holds what the first 61 steps loaded
    gains the questionnaire with a return-by day at its next load, since
    the step comes after them;
    fails_when=the list holds another number of steps than 79, the step is
    missing or stands anywhere but directly after the 61, as the 62nd, as
    before the two of the vendors' records, one of the 61 before it is
    changed, moved or renumbered, the step is given anything but the
    folder, or `manage.py` has no such command;
    no_claim=the list alone: the test below runs it. The two steps after
    this one, of the staff's names, are held by
    world/tests/test_staff_names_demo.py, the two after those, of who
    checked and what was sent, by signoffs/tests/test_demo.py, the two
    after those, of the inspections, by
    `test_the_two_steps_follow_the_66_and_stand_before_the_readings` of
    world/tests/test_inspections_demo.py, the one after those, of the
    agent's reading of the photographs, by
    `test_the_step_is_the_demos_69th` of
    agents/tests/test_photograph_readings_demo.py, the two after
    it, of the owners' emails, by
    `test_the_two_steps_are_the_demos_70th_and_71st` of
    world/tests/test_owner_emails_demo.py, the one after those, of the
    second budget, by `test_the_step_is_the_demos_72nd` of
    world/tests/test_second_budget_demo.py, and the four after it, of
    three more kinds, by `test_the_four_steps_are_the_demos_73rd_to_76th`
    of world/tests/test_more_kinds_demo.py.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (step.command, step.command_line(folder, expect_replay=False), step.report)
        for step in demo.DEMO_STEPS
    ]
    # The one after the 61, and before the fifteen steps that follow it.
    assert lines[BEFORE : BEFORE + 1] == [(STEP, ["--dir", str(folder)], None)]
    assert len(lines[BEFORE + 1 :]) == 17
    # The 61 before it are as they were, the two of the vendors' records
    # the 60th and the 61st.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert [name for name, _, _ in lines[BEFORE - 2 : BEFORE]] == [
        "build_vendor_records",
        "load_vendor_records",
    ]
    assert [name for name, _, _ in lines].count(STEP) == 1
    the_step = demo.DEMO_STEPS[BEFORE]
    assert the_step.command == STEP
    assert the_step.arguments == ("--dir", demo.FOLDER)
    assert not the_step.takes_expect_replay
    assert STEP in get_commands()


@pytest.mark.django_db
def test_the_demo_gains_the_questionnaire_and_leaves_it_to_its_visitors(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=W1-24: a hosted copy that holds what the first 61 steps
    loaded gains one questionnaire with a return-by day and a contact at
    its next load, new, with the two of the 53rd step as they were; and no
    release after that fails at the step, or takes a questionnaire in,
    because of what a visitor did with it;
    fails_when=the step fails on the 61's database, executes another
    number of commands than one, takes the questionnaire in under another
    key than `demo:lender:3`, for another home, lender, day or contact, or
    as another actor than the system, drafts it or leaves a proposal more
    that waits, or changes one of the two earlier questionnaires; a later
    load, or the step run alone, executes any command or exits other than
    0, on a copy nobody touched, after a visitor finalized the
    questionnaire by hand, or after its draft was logged and its proposal
    rejected; or the questionnaire's row then reads otherwise than it
    read;
    no_claim=seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's;
    the commands are called as the page calls them, not through a browser;
    the draft of the second visit is the stand-in's, which calls no model.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 61 steps and nothing
    # more. Two questionnaires, those of the 53rd step, neither with a
    # return-by day or a contact.
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    earlier = rows(company_id)
    assert [row["lender_name"] for row in earlier] == [EARLIER_LENDER] * 2
    for row in earlier:
        assert (
            row["return_by"],
            row["contact_name"],
            row["contact_email"],
            row["contact_phone"],
        ) == (None, None, None, None)
    waiting_before = waiting(company_id)
    assert len(waiting_before) == 11
    assert not AuditEntry.objects.filter(idempotency_key=KEY).exists()

    # 2. The next release: the whole list on that database. The 61 are
    # found there, but for the matchings; the step executes one command,
    # the two steps of the staff's names after it one for each line of
    # the file the first of them wrote, the two of who checked and what
    # was sent after those three: the packet recorded as given, its
    # review as ratified, and one reconciliation as reviewed, the two
    # of the inspections after them one for each line of the file the
    # first of them wrote, the one of the agent that reads the
    # photographs after those, an entry for each reading and each
    # proposal, the two of the owners' emails after it, one for each line
    # of the file the first of them wrote, the one of the second budget
    # one adoption, and the four of three more kinds last, one for each
    # line of the world's second files and an entry for each reading and
    # each proposal of their round.
    ran = load_demo(folder)
    names = len((folder / "staff-names.jsonl").read_bytes().splitlines())
    assert names > 0
    assert gained(ran) == (
        MATCHINGS
        + 1
        + names
        + 3
        + INSPECTIONS
        + READINGS
        + OWNER_EMAILS
        + SECOND_BUDGET
        + MORE_KINDS
    )
    said = ran.output.splitlines()
    assert said[-16] == f"load_demo: step 62 ({STEP}) of {ALL}: --dir {folder}"
    assert said[-1] == (
        f"load_demo: the first {LOADED} of {ALL} steps ran; the company gained "
        f"{MATCHINGS + 1 + names + 3 + INSPECTIONS + READINGS + OWNER_EMAILS + SECOND_BUDGET + MORE_KINDS} "
        "audit entries"
    )
    # The two earlier questionnaires are as they were, and after them the
    # one the step left, held to its fields.
    now = rows(company_id)
    assert now[:2] == earlier
    assert len(now) == 3
    left = now[2]
    assert left["association_id"] == UUID(ids["associations"][ASSOCIATION])
    assert left["unit_id"] == second_unit(world, ids, ASSOCIATION)
    assert left["unit_id"] not in {row["unit_id"] for row in earlier}
    assert left["lender_name"] == LENDER
    assert (left["received_date"], left["return_by"]) == (RECEIVED, RETURN_BY)
    assert (left["contact_name"], left["contact_email"], left["contact_phone"]) == (
        CONTACT_NAME,
        CONTACT_EMAIL,
        CONTACT_PHONE,
    )
    assert len(left["questions"]) == 5
    assert left["questions"] == earlier[0]["questions"]
    assert (left["received_by_type"], left["received_by_id"]) == ("system", None)
    questionnaire_id: UUID = left["id"]
    # It is new: nothing drafted it, and the eleven proposals that waited
    # still wait, with the thirteen the list's 69th step proposed, six
    # closings and seven findings, the six findings its 76th proposed,
    # and no other.
    assert not QuestionnaireDraft.objects.filter(
        questionnaire_id=questionnaire_id
    ).exists()
    assert not QuestionnaireAnswerSheet.objects.filter(
        questionnaire_id=questionnaire_id
    ).exists()
    assert waiting(company_id) == sorted(
        [*waiting_before, *READINGS_WAIT, *MORE_KINDS_WAIT]
    )
    # One call under the step's own key, by the system, with the four
    # fields beside the five.
    (entry,) = AuditEntry.objects.filter(idempotency_key=KEY)
    assert (entry.command_name, entry.outcome, entry.actor_type) == (
        "receive_lender_questionnaire",
        "executed",
        "system",
    )
    assert entry.actor_id is None
    assert set(entry.payload) == {
        "association_id",
        "unit_id",
        "lender_name",
        "received_date",
        "questions",
        "return_by",
        "contact_name",
        "contact_email",
        "contact_phone",
    }
    assert entry.payload["return_by"] == RETURN_BY.isoformat()

    def nothing_more_is_executed() -> None:
        """The step alone, and then a whole load: each ends well and
        executes nothing, and the questionnaires' rows are as they were."""
        before = rows(company_id)
        entries = demo.audit_entry_count(folder)
        alone = run(STEP, folder)
        assert alone.exit_code == 0, alone.output
        # One line: the questionnaire's id and the day.
        assert alone.output.splitlines() == [
            f"{questionnaire_id}: to return by {RETURN_BY.isoformat()}"
        ]
        assert demo.audit_entry_count(folder) == entries
        whole = load_demo(folder, "--expect-replay", "--expect-entries", "0")
        assert gained(whole) == 0
        assert rows(company_id) == before == now
        set_company(company_id)
        assert AuditEntry.objects.filter(idempotency_key=KEY).count() == 1

    # 3. The release after that executes nothing at all, and so does the
    # step by itself.
    nothing_more_is_executed()

    # 4. What a visitor may have done before a release, each time on the
    # demo as it was loaded.
    (admin_key,) = [row["key"] for row in world["staff"] if row["role"] == "admin"]
    admin_id = UUID(ids["staff"][admin_key])

    def as_admin(name: str, payload: Json) -> None:
        set_company(company_id)
        outcome = run_command(name, payload, staff_actor(admin_id))
        assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome

    def finalize_by_hand() -> None:
        """A visitor answers the questionnaire, as of the last month of
        its association's closed year."""
        as_admin(
            "finalize_lender_questionnaire",
            {
                "questionnaire_id": str(questionnaire_id),
                "as_of": "2025-12",
                "answers": [not_found(number) for number in range(1, 6)],
            },
        )
        set_company(company_id)
        assert QuestionnaireAnswerSheet.objects.filter(
            questionnaire_id=questionnaire_id
        ).exists()

    def draft_and_reject() -> None:
        """The questionnaire's draft is logged, here by the stand-in, and
        a visitor rejects its proposal."""
        (drafted,) = draft_questionnaires(
            company_id, [questionnaire_id], StandInQuestionnaireModel()
        )
        assert (drafted.state, drafted.outcome) == ("drafted", "proposed")
        set_company(company_id)
        draft = QuestionnaireDraft.objects.get(questionnaire_id=questionnaire_id)
        assert draft.proposal_id is not None
        # The eleven, the thirteen of the list's 69th step, the six of its
        # 76th, and the draft's.
        assert len(waiting(company_id)) == (
            12 + len(READINGS_WAIT) + len(MORE_KINDS_WAIT)
        )
        as_admin("reject_proposal", {"proposal_id": str(draft.proposal_id)})
        assert waiting(company_id) == sorted(
            [*waiting_before, *READINGS_WAIT, *MORE_KINDS_WAIT]
        )

    for visit in (finalize_by_hand, draft_and_reject):
        savepoint = transaction.savepoint_create()
        visit()
        # The questionnaire's row is as it was, and the step and a whole
        # load execute nothing.
        assert rows(company_id) == now, visit.__name__
        nothing_more_is_executed()
        transaction.savepoint_rollback(savepoint)

    # The visits are undone, and the demo is as it was loaded.
    set_company(company_id)
    assert rows(company_id) == now
    assert not QuestionnaireDraft.objects.filter(
        questionnaire_id=questionnaire_id
    ).exists()
    assert not QuestionnaireAnswerSheet.objects.filter(
        questionnaire_id=questionnaire_id
    ).exists()


# --- W1-25 ---------------------------------------------------------------------

REPOSITORY = Path(__file__).resolve().parents[3]
# Where the files of the piece stand, and the kinds of file that are read.
SCANNED_FOLDERS = (
    "server",
    "scripts",
    "docs/hosting",
    "web/src",
    "web/e2e",
    "web/e2e-close",
    "web/e2e-inbox",
)
SCANNED_SUFFIXES = (".py", ".sh", ".md", ".ts", ".tsx")
# What marks a file as one that holds a lender's contact: a name of the
# command's fields, a name of the page's list, or one of the two made-up
# names of the spec.
CONTACT_MARKS = (
    "contact_name",
    "contact_email",
    "contact_phone",
    "Lender's contact",
    "Marlow Quince",
    "Ines Calloway",
)
# The two contacts the spec makes up: the demo's, and the one a person
# types in the browser file.
MADE_UP_NAMES = {"Marlow Quince", "Ines Calloway"}
ADDRESS = re.compile(r"[A-Za-z0-9._+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
# A phone number of the form the world draws: three digits, a hyphen and
# four, standing alone.
PHONE = re.compile(r"(?<![\w-])\d{3}-\d{4}(?![\w-])")
# A text that reads as a first and a last name.
A_PERSONS_NAME = re.compile(r"[A-Z][a-z]+ [A-Z][a-z]+")
# A contact's name given as a literal in a Python file: as a payload's
# key, as an argument or as a constant.
NAME_GIVEN = re.compile(
    r"""(?:["']contact_name["']\s*:|contact_name\s*=|CONTACT_NAME\s*=)"""
    r"""\s*(?:\(\s*)?["']([^"'\n]*)["']"""
)


def files_that_hold_a_contact() -> dict[str, str]:
    """Every file of the scanned folders that holds a mark of a lender's
    contact, by its path from the repository's top, with its text."""
    found = {}
    for folder in SCANNED_FOLDERS:
        top = REPOSITORY / folder
        if not top.is_dir():
            continue
        for path in sorted(top.rglob("*")):
            if (
                not path.is_file()
                or path.suffix not in SCANNED_SUFFIXES
                or "node_modules" in path.parts
            ):
                continue
            text = path.read_text()
            if any(mark in text for mark in CONTACT_MARKS):
                found[str(path.relative_to(REPOSITORY))] = text
    return found


def problems_of(text: str, python: bool) -> list[str]:
    """What a file's text holds that is no made-up contact of this
    project: an address at another domain than example.com, a phone number
    of another kind than the world draws, and, in a Python file, a
    contact's name written out that reads as another person's."""
    found = []
    for address in ADDRESS.findall(text):
        domain = address.lower().rsplit("@", 1)[1]
        if not (domain == "example.com" or domain.endswith(".example.com")):
            found.append(f"address at another domain: {address}")
    for phone in PHONE.findall(text):
        if re.fullmatch(re.escape(params.PHONE_PREFIX) + r"\d\d", phone) is None:
            found.append(f"phone number of another kind: {phone}")
    if python:
        for name in NAME_GIVEN.findall(text):
            given = name.strip()
            if A_PERSONS_NAME.fullmatch(given) and given not in MADE_UP_NAMES:
                found.append(f"another person's name: {given}")
    return found


def test_the_contact_is_made_up() -> None:
    """protects=W1-25 and the clean-room rule: the demo's contact is the
    made-up one of the spec, at example.com, with a phone number of the
    world's kind, and no file of the piece that holds a lender's contact
    holds a person, an address or a phone number of another kind, a test's
    own stubs among them;
    fails_when=the step's contact has another name, an address that does
    not end `@example.com` or a phone number that is not
    `params.PHONE_PREFIX` and two digits; or a file that holds a lender's
    contact holds an address at another domain, a phone number of three
    digits, a hyphen and four that the world does not draw, or, in a
    Python file, a contact's name written out as a first and a last name
    that is neither of the two made-up ones;
    no_claim=the files are found by the names of the contact's fields, the
    page's words for it and the two made-up names, under the folders
    listed; a name written in another form, as in a sentence, in the part
    of an address before its `@` or in a file of the screens, is not
    found, and nothing here can tell whether a name is a real person's:
    that is rule 8 of the spec, for the builder to say.
    """
    # The step's own contact, written out.
    assert step_module.DEMO_CONTACT_NAME == CONTACT_NAME == "Marlow Quince"
    assert step_module.DEMO_CONTACT_EMAIL == CONTACT_EMAIL
    assert step_module.DEMO_CONTACT_EMAIL.endswith("@example.com")
    assert step_module.DEMO_CONTACT_PHONE == CONTACT_PHONE
    assert params.PHONE_PREFIX == "555-01"
    assert re.fullmatch(
        re.escape(params.PHONE_PREFIX) + r"\d\d", step_module.DEMO_CONTACT_PHONE
    )
    assert step_module.DEMO_LENDER == params.LENDERS[1] == LENDER
    assert step_module.DEMO_KEY == KEY

    # The files of the piece that hold a contact: the step's command and
    # this file are among them, so the list is not empty by a misreading.
    files = files_that_hold_a_contact()
    assert "server/agents/management/commands/seed_lender_return_by.py" in files
    assert "server/agents/tests/test_return_by_demo.py" in files
    assert "server/agents/commands/receive_lender_questionnaire.py" in files
    for path, text in files.items():
        # This file writes its own examples of what is refused, below.
        if path == "server/agents/tests/test_return_by_demo.py":
            text = text.split("# What the scan refuses", 1)[0]
        assert problems_of(text, python=path.endswith(".py")) == [], path

    # What the scan refuses, so that it is seen to find each kind.
    refused = {
        "write to quince@lender.test": "address at another domain",
        "write to quince@example.org": "address at another domain",
        "call 415-5550": "phone number of another kind",
        '"contact_name": "Avery Stone"': "another person's name",
        'contact_name="Avery Stone"': "another person's name",
    }
    for text, why in refused.items():
        found = problems_of(text, python=True)
        assert len(found) == 1 and found[0].startswith(why), (text, found)
    # And what it lets through: the two made-up contacts, an address of
    # the world's kind, and a name that is no person's.
    for text in (
        '"contact_name": "Marlow Quince"',
        'contact_name="  Ines Calloway  "',
        "marlow.quince@example.com and Ines.Calloway@Example.com",
        "manager1@example.com and owner@alder.example.com",
        f"{params.PHONE_PREFIX}47 and 555-0163",
        '"contact_name": "n" * 200',
        "INV-vendor-078-00001 of 2025-0310",
    ):
        assert problems_of(text, python=True) == [], text

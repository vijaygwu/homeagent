"""The demo's step of the lender questionnaires, with real commands, on the
world of seed 1 at the small scale (hosting rule 4 of CLAUDE.md, and A6-25
of docs/specs/m4-6-lender-questionnaire.md).

A hosted copy holds what the first 52 steps loaded. Its next release runs
the whole list on that database: the 52 are found there, and the step of
the questionnaires executes. Every release after that runs the step again,
on a database that visitors have used, and it must then execute nothing
and end well: a release that fails is a deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/world/tests/test_demo_year_and_packet.py does.
scripts/check_prod.sh runs the full world in the image a host runs.
"""

import dataclasses
import datetime
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import transaction

from actions.models import Agent, Proposal
from agents.models import (
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from agents.tests.close_world import CLOSE_STEPS_SORTED, close_desk_commands
from agents.tests.lender_support import not_found
from conftest import PASSWORD, run_command, staff_actor
from ledger.models import Period
from tenancy.context import set_company
from vendors.tests.support import vendor_record_commands
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import Json, Ran, read_id_map, read_world, run

# The association with two closed months, whose questionnaire is drafted,
# and the one with the closed year, whose questionnaire is left new.
# Written out here, not taken from the code.
FIRST = "assoc-001"
SECOND = "assoc-002"
LENDER = "Larkmoor Home Loans"
RECEIVED = datetime.date(2025, 3, 10)
AGENT = "Lender questionnaire agent"
FINALIZE = "finalize_lender_questionnaire"
# The steps a hosted copy had run before this piece, the place of this
# piece's step, and the list's length today: the two steps of the drafted
# board reports (docs/specs/m4-4-board-report-agent.md) come after it,
# after those the four of the close desk
# (docs/specs/m4-5-1-close-desk.md), after those the two of the vendors'
# records (docs/specs/v2-vendor-records.md), after those the one of the
# questionnaire with a return-by day (docs/specs/w1-when-it-is-due.md),
# after it the two of the staff's names
# (docs/specs/n1-names-and-records.md), after those the two of who checked
# and what was sent (docs/specs/r1-who-checked-and-what-was-sent.md),
# after those the two of the inspections
# (docs/specs/m4-7-1-inspections.md), after those the one of the agent
# that reads the photographs (docs/specs/m4-7-2-photograph-reading.md),
# after it the two of the owners' emails
# (docs/specs/m4-2-1-owner-emails.md), after those the one of the second
# budget (docs/specs/m3-4-where-the-assessments-go.md), and last the four
# of three more kinds (docs/specs/m4-7-3-three-more-kinds.md).
BEFORE = 52
PLACE = 53
ALL = 77
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
STEP = "seed_lender_questionnaires"
# What the step executes on a database that does not hold it: the two
# questionnaires taken in, the agent created, the draft proposed as the
# agent, and the draft logged.
SEEDED = 5
# What a whole load executes after the first, apart from the step: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
# What the two steps after this piece's execute on a database that does
# not hold them: the board report agent created, and for each of two months
# a packet proposed and a draft logged.
REPORTS = 5
# What the list's 62nd step executes on a database that does not hold it:
# one questionnaire more taken in, and nothing drafted. And what that
# questionnaire holds, written out here: it is of the second association's
# second home, from the world's second lender, with a return-by day and a
# made-up contact.
RETURN_BY = 1
THIRD_LENDER = "Tessway Mortgage"
THIRD_RECEIVED = datetime.date(2025, 3, 12)
THIRD_RETURN_BY = datetime.date(2025, 3, 26)
THIRD_CONTACT = ("Marlow Quince", "marlow.quince@example.com", "555-0147")
# What the list's 67th and 68th steps execute on a database that does not
# hold them: one command for each line of the file the first of them writes
# beside the world, which at the small scale holds 8 rule lines, 2 rounds,
# 200 photographs, 16 findings, 15 notices and 2 closings.
INSPECTIONS = 8 + 2 + 200 + 16 + 15 + 2
# What the list's 69th step leaves on a database that does not hold it, an
# audit entry for each: the Inspection agent is made, 98 readings are
# recorded, 7 findings and 6 closings are proposed, and the 6 closings are
# recorded as proposed.
READINGS = 1 + 98 + 7 + 6 + 6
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
# that round, 10 readings recorded and 6 findings proposed, which wait.
MORE_KINDS = 2 + 5 + 1 + 10 + 10 + 6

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


def closed_months(association_id: str) -> list[str]:
    return [
        first_day.isoformat()[:7]
        for first_day in Period.objects.filter(
            association_id=association_id, status="closed"
        )
        .order_by("first_day")
        .values_list("first_day", flat=True)
    ]


@dataclasses.dataclass(frozen=True)
class Held:
    """One questionnaire as the database holds it, with its draft, that
    draft's proposal and its answer sheet."""

    questionnaire: LenderQuestionnaire
    draft: QuestionnaireDraft | None
    proposal: Proposal | None
    sheet: QuestionnaireAnswerSheet | None

    def as_stored(self) -> tuple[Any, ...]:
        """What a later run of the step must leave as it is."""
        return (
            self.questionnaire.id,
            None if self.draft is None else self.draft.id,
            None if self.proposal is None else (self.proposal.id, self.proposal.status),
            None if self.sheet is None else (self.sheet.id, self.sheet.answers),
        )


def held(company_id: UUID) -> list[Held]:
    """Every lender questionnaire of the company, oldest first."""
    set_company(company_id)
    found = []
    for questionnaire in LenderQuestionnaire.objects.order_by("created_at", "id"):
        draft = (
            QuestionnaireDraft.objects.filter(questionnaire_id=questionnaire.id)
            .select_related("as_of_period", "agent", "proposal")
            .first()
        )
        sheet = (
            QuestionnaireAnswerSheet.objects.filter(questionnaire_id=questionnaire.id)
            .select_related("as_of_period")
            .first()
        )
        found.append(
            Held(questionnaire, draft, None if draft is None else draft.proposal, sheet)
        )
    return found


def first_unit(world: Json, ids: Json, association: str) -> UUID:
    """The id of the association's first home in key order."""
    key = min(
        unit["key"] for unit in world["units"] if unit["association"] == association
    )
    return UUID(ids["units"][key])


def second_unit(world: Json, ids: Json, association: str) -> UUID:
    """The id of the association's second home in key order."""
    keys = sorted(
        unit["key"] for unit in world["units"] if unit["association"] == association
    )
    return UUID(ids["units"][keys[1]])


def assert_seeded(folder: Path) -> tuple[Held, Held, Held]:
    """After a whole load the company holds exactly three questionnaires.
    The two the step leaves: the first association's, drafted by the
    stand-in as of February 2025 with a proposal that waits, and the
    second one's, with neither a draft nor an answer sheet; neither holds a
    return-by day or a contact. And after them the one the list's 62nd
    step leaves: the second association's second home's, with its lender,
    its two days and its contact, taken in by the system, with neither a
    draft nor an answer sheet."""
    world, ids = read_world(folder), read_id_map(folder)
    first, second, third = held(UUID(ids["company"]))
    for one, association in ((first, FIRST), (second, SECOND)):
        questionnaire = one.questionnaire
        assert questionnaire.association_id == UUID(ids["associations"][association])
        assert questionnaire.unit_id == first_unit(world, ids, association)
        assert questionnaire.lender_name == LENDER
        assert questionnaire.received_date == RECEIVED
        assert len(questionnaire.questions) == 5
        assert (questionnaire.received_by_type, questionnaire.received_by_id) == (
            "system",
            None,
        )
        # Neither came with a return-by day or a contact.
        assert (
            questionnaire.return_by,
            questionnaire.contact_name,
            questionnaire.contact_email,
            questionnaire.contact_phone,
        ) == (None, None, None, None)
    assert first.questionnaire.questions == second.questionnaire.questions
    # The one the list's 62nd step leaves, held to its fields.
    last = third.questionnaire
    assert last.association_id == UUID(ids["associations"][SECOND])
    assert last.unit_id == second_unit(world, ids, SECOND)
    assert last.unit_id != second.questionnaire.unit_id
    assert last.lender_name == THIRD_LENDER
    assert (last.received_date, last.return_by) == (THIRD_RECEIVED, THIRD_RETURN_BY)
    assert (
        last.contact_name,
        last.contact_email,
        last.contact_phone,
    ) == THIRD_CONTACT
    assert last.questions == first.questionnaire.questions
    assert (last.received_by_type, last.received_by_id) == ("system", None)
    assert (third.draft, third.proposal, third.sheet) == (None, None, None)

    draft, proposal = first.draft, first.proposal
    assert draft is not None and proposal is not None
    assert (draft.outcome, draft.disposition, draft.reason) == (
        "proposed",
        "drafted",
        None,
    )
    assert draft.as_of_period.first_day == datetime.date(2025, 2, 1)
    assert (draft.model, draft.prompt_version) == ("stand-in", "stand-in")
    assert draft.agent.name == AGENT
    assert draft.unusable == []
    assert (proposal.status, proposal.command_name) == ("pending", FINALIZE)
    assert proposal.association_id == first.questionnaire.association_id
    assert proposal.payload["questionnaire_id"] == str(first.questionnaire.id)
    assert proposal.payload["as_of"] == "2025-02"
    # Four answers from a figure of the data sheet, the count of homes
    # that owners live in among them, which a person is to confirm, and one
    # that nothing on file answers.
    assert [answer["label"] for answer in proposal.payload["answers"]] == [
        "supported",
        "supported",
        "needs_confirmation",
        "supported",
        "not_found",
    ]
    assert first.sheet is None

    assert (second.draft, second.proposal, second.sheet) == (None, None, None)
    return first, second, third


def run_the_step_again(folder: Path, whole_load: bool = False) -> str:
    """The step once more on the database as it is, and after it a whole
    load when that is asked for: each must end well and execute nothing,
    and leave every questionnaire, draft, proposal and answer sheet as it
    was. Returns what the step printed."""
    company_id = UUID(read_id_map(folder)["company"])
    before = [one.as_stored() for one in held(company_id)]
    entries = demo.audit_entry_count(folder)
    ran = run(STEP, folder)
    assert ran.exit_code == 0, ran.output
    assert demo.audit_entry_count(folder) == entries
    if whole_load:
        load = load_demo(folder, "--expect-replay", "--expect-entries", "0")
        assert gained(load) == 0
    assert [one.as_stored() for one in held(company_id)] == before
    return ran.output


@pytest.mark.django_db
def test_the_demo_gains_the_questionnaires_and_leaves_them_to_its_visitors(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=a hosted copy that holds what the first 52 steps loaded
    gains the two questionnaires at its next load, the first drafted as of
    February 2025 with a proposal that waits and the second new although
    its association has closed months; and no release after that fails at
    the step because of what a visitor did with them: run again it
    executes nothing and exits 0, and so does the whole load;
    fails_when=the step is not the 53rd, fails on the 52's database,
    drafts the second questionnaire, drafts the first from another month,
    with another model or with no proposal, or executes another number of
    commands than five; or the step, run again, takes a questionnaire in
    or drafts one a second time, executes any command, changes a draft, a
    proposal or an answer sheet, or exits other than 0, on a copy nobody
    touched or after a visitor approved the draft, finalized the
    questionnaire with a changed answer and rejected the draft, finalized
    it and left the draft waiting, rejected the draft alone, or finalized
    the second questionnaire by hand;
    no_claim=seed 1 at the small scale, in one process; the full world, a
    new process and a new disk for each load are scripts/check_prod.sh's;
    the commands are called as the page calls them, not through a
    browser; the whole load is run after two of the five visits; a visitor
    who closes a month of the first association before the step first
    runs is not tried, and the step would then draft from that month.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 52 steps and nothing
    # more. No questionnaire, no agent of that name, and the one proposal
    # that waits is the invoice's.
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    company_id = UUID(ids["company"])
    assert held(company_id) == []
    assert not Agent.objects.filter(name=AGENT).exists()
    assert list(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    ) == ["record_vendor_invoice"]
    # The second association's whole year is closed, and the first one's
    # two months.
    assert closed_months(ids["associations"][FIRST]) == ["2025-01", "2025-02"]
    assert len(closed_months(ids["associations"][SECOND])) == 12

    # 2. The next release: the whole list on that database. The 52 are
    # found there, but for the matchings; this piece's step executes, the
    # two steps of the drafted board reports after it, the four of the
    # close desk after those, the two of the vendors' records after them,
    # the one of the questionnaire with a return-by day after those, the
    # two of the staff's names after it, one command for each line of the
    # file the first of them wrote, the two of who checked and what was
    # sent after those, three commands: the packet recorded as given, its
    # review as ratified, and one reconciliation as reviewed, the two
    # of the inspections after those, one command for each line of the
    # file the first of them wrote, the one of the agent that reads the
    # photographs after those, an entry for each reading and each
    # proposal, the two of the owners' emails after it, one command for
    # each line of the file the first of them wrote, the one of the
    # second budget after those, one adoption, and the four of three more
    # kinds last, one command for each line of the world's second files
    # and an entry for each reading and each proposal of their round.
    ran = load_demo(folder)
    close_desk = close_desk_commands(folder)
    records = vendor_record_commands(folder)
    names = len((folder / "staff-names.jsonl").read_bytes().splitlines())
    assert names > 0
    whole = (
        MATCHINGS
        + SEEDED
        + REPORTS
        + close_desk
        + records
        + RETURN_BY
        + names
        + 3
        + INSPECTIONS
        + READINGS
        + OWNER_EMAILS
        + SECOND_BUDGET
        + MORE_KINDS
    )
    assert gained(ran) == whole
    # The step is the 53rd, the two after it are the board reports', the
    # four after those the close desk's, the two after those the vendors'
    # records', the one after those the questionnaire's with a return-by
    # day, the two after that the staff's names', the two after those the
    # ones of who checked and what was sent, the two after those the
    # inspections', the one after those the agent's reading of the
    # photographs, the two after it the owners' emails', the one after
    # those the second budget's, the four after it those of three more
    # kinds, and the load says so.
    assert ran.output.splitlines()[-25] == (
        f"load_demo: step {PLACE} ({STEP}) of {ALL}: --dir {folder}"
    )
    assert [line.split(" of ")[0] for line in ran.output.splitlines()[-24:-1]] == [
        f"load_demo: step {PLACE + 1} (seed_board_report)",
        f"load_demo: step {PLACE + 2} (seed_board_report)",
        f"load_demo: step {PLACE + 3} (replay_events)",
        f"load_demo: step {PLACE + 4} (adopt_world_budget)",
        f"load_demo: step {PLACE + 5} (import_statements)",
        f"load_demo: step {PLACE + 6} (seed_close_desk)",
        f"load_demo: step {PLACE + 7} (build_vendor_records)",
        f"load_demo: step {PLACE + 8} (load_vendor_records)",
        f"load_demo: step {PLACE + 9} (seed_lender_return_by)",
        f"load_demo: step {PLACE + 10} (build_staff_names)",
        f"load_demo: step {PLACE + 11} (load_staff_names)",
        f"load_demo: step {PLACE + 12} (seed_packet_signoffs)",
        f"load_demo: step {PLACE + 13} (seed_reconciliation_review)",
        f"load_demo: step {PLACE + 14} (build_inspections)",
        f"load_demo: step {PLACE + 15} (load_inspections)",
        f"load_demo: step {PLACE + 16} (seed_photograph_readings)",
        f"load_demo: step {PLACE + 17} (build_owner_emails)",
        f"load_demo: step {PLACE + 18} (load_owner_emails)",
        f"load_demo: step {PLACE + 19} (seed_second_budget)",
        f"load_demo: step {PLACE + 20} (build_upkeep)",
        f"load_demo: step {PLACE + 21} (load_documents)",
        f"load_demo: step {PLACE + 22} (load_inspections)",
        f"load_demo: step {LOADED} (seed_photograph_readings)",
    ]
    assert ran.output.splitlines()[-1] == (
        f"load_demo: the first {LOADED} of {ALL} steps ran; the company gained "
        f"{whole} audit entries"
    )
    first, second, third = assert_seeded(folder)
    assert sorted(
        Proposal.objects.filter(status="pending").values_list("command_name", flat=True)
    ) == sorted(
        [
            FINALIZE,
            "make_board_packet",
            "make_board_packet",
            "record_vendor_invoice",
            *CLOSE_STEPS_SORTED,
            # What the list's 69th step proposed: six closings and seven
            # findings.
            *["close_violation"] * 6,
            *["record_inspection_finding"] * 7,
            # What the list's 76th step proposed: six findings more.
            *["record_inspection_finding"] * 6,
        ]
    )

    # 3. The release after that executes nothing at all, and the three
    # are as they were; and so does the step by itself.
    stored = [first.as_stored(), second.as_stored(), third.as_stored()]
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    assert [one.as_stored() for one in assert_seeded(folder)] == stored
    printed = run_the_step_again(folder)
    assert printed.splitlines() == [
        f"{first.questionnaire.id}: skipped: it has a draft already",
        f"{second.questionnaire.id}: not drafted: it is left for a person",
    ]

    # 4. What a visitor may have done before a release, each time on the
    # demo as it was loaded.
    assert first.proposal is not None
    proposal_id = first.proposal.id
    drafted_answers: list[Json] = first.proposal.payload["answers"]
    (admin_key,) = [row["key"] for row in world["staff"] if row["role"] == "admin"]
    admin_id = UUID(ids["staff"][admin_key])
    by_hand = "The association knows of no such matter."

    def as_admin(name: str, payload: Json) -> None:
        set_company(company_id)
        outcome = run_command(name, payload, staff_actor(admin_id))
        assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome

    def changed_answers() -> Json:
        """The draft's answers with the last one written by a person."""
        answers = [dict(answer) for answer in drafted_answers]
        answers[4] = not_found(5, by_hand)
        return {
            "questionnaire_id": str(first.questionnaire.id),
            "as_of": "2025-02",
            "answers": answers,
        }

    def approve() -> None:
        as_admin("approve_proposal", {"proposal_id": str(proposal_id)})

    def change_and_reject() -> None:
        as_admin(FINALIZE, changed_answers())
        as_admin("reject_proposal", {"proposal_id": str(proposal_id)})

    def change_alone() -> None:
        as_admin(FINALIZE, changed_answers())

    def reject() -> None:
        as_admin("reject_proposal", {"proposal_id": str(proposal_id)})

    def finalize_the_second() -> None:
        as_admin(
            FINALIZE,
            {
                "questionnaire_id": str(second.questionnaire.id),
                "as_of": "2025-12",
                "answers": [not_found(number) for number in range(1, 6)],
            },
        )

    # What a visitor does; what the first questionnaire's proposal then
    # is, and whether it has an answer sheet; the reason the step gives
    # for passing it over; and whether the whole load is run as well.
    visits: list[tuple[Callable[[], None], str, bool, str, bool]] = [
        (approve, "approved", True, "it is finalized already", False),
        (change_and_reject, "rejected", True, "it is finalized already", True),
        (change_alone, "pending", True, "it is finalized already", False),
        (reject, "rejected", False, "it has a draft already", True),
        (finalize_the_second, "pending", False, "it has a draft already", False),
    ]
    for visit, proposal_status, finalized, why, whole_load in visits:
        savepoint = transaction.savepoint_create()
        visit()
        now_first, now_second, now_third = held(company_id)
        # The one the list's 62nd step left is as it was, whatever the
        # visit did with the two.
        assert now_third.as_stored() == third.as_stored(), visit.__name__
        assert now_first.proposal is not None
        assert now_first.proposal.status == proposal_status, visit.__name__
        assert (now_first.sheet is not None) == finalized, visit.__name__
        assert (now_second.sheet is not None) == (visit is finalize_the_second)
        if visit in (change_and_reject, change_alone):
            assert now_first.sheet is not None
            assert now_first.sheet.answers[4]["answer"] == by_hand
        printed = run_the_step_again(folder, whole_load)
        assert printed.splitlines() == [
            f"{first.questionnaire.id}: skipped: {why}",
            f"{second.questionnaire.id}: not drafted: it is left for a person",
        ], visit.__name__
        transaction.savepoint_rollback(savepoint)

    # The visits are undone, and the demo is as it was loaded.
    assert [one.as_stored() for one in assert_seeded(folder)] == stored


@pytest.mark.django_db
def test_the_step_fails_when_the_first_questionnaire_gets_no_draft(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=the step says so, and fails the load, when it could not
    leave the draft the demo shows;
    fails_when=the step exits 0 with the first questionnaire undrafted;
    no_claim=the one cause tried is an association with no closed month.
    """
    folder = tmp_path / "world"
    # The world loaded and nothing replayed: no month is closed anywhere.
    assert load_demo(folder, "--steps", "2").exit_code == 0
    company_id = UUID(read_id_map(folder)["company"])

    ran = run(STEP, folder)
    assert ran.exit_code == 1
    first, second = held(company_id)
    assert ran.output.splitlines() == [
        (
            f"{first.questionnaire.id}: not drafted: its association has no "
            "closed month yet"
        ),
        f"{second.questionnaire.id}: not drafted: it is left for a person",
        (
            "the first questionnaire did not come to a draft that waits for a "
            "person: it has no draft"
        ),
    ]
    assert (first.draft, first.sheet, second.draft, second.sheet) == (None,) * 4

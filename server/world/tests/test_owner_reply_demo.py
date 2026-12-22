"""The demo's step of the agent that drafts replies to owners' emails,
with real commands, on the world of seed 1 at the small scale (criterion
19 and "What `make check` and the demo run" of
docs/specs/m4-2-2-owner-reply-agent.md; hosting rule 4 of CLAUDE.md).

A copy that held what the first 76 steps loaded ran the list through this
piece's step, the 77th, on that database: the 76 are found there, and the one step
of this piece executes: the Owner reply agent drafts a reply to the
world's own owners' emails that are not finished, with a stand-in for the
model. Every release after that runs the step again, on a database that
visitors have used, and it must then end well and execute nothing: a
release that fails is a deploy that fails.

The last test here is the one the piece before asks of this one
(docs/specs/m4-7-3-three-more-kinds.md, "Settled at the merge", point 5):
the list, twice, on a copy a visitor used across the earlier steps.
The tests of the pieces before stop at the step they were written for;
this one runs the 77 through this piece's, on a copy where a visitor decided proposals of the
69th step and of the 76th, marked a photograph as looked at, started a
round, replied to one of the world's emails and set another aside.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/world/tests/test_owner_emails_demo.py does.
A small world has no `assoc-004`, so its file holds sixteen emails where
the full world's holds seventeen: the step drafts nine of them, seven
proposed and two that need a person, and leaves 17 audit entries, one for
the agent, seven for the proposals and nine for the drafts, where the
full world's numbers are ten, eight, two and 19, which
scripts/check_owner_reply_drafts.sh and scripts/check_prod.sh hold. Which
email is drafted with what is server/agents/tests/test_owner_reply_seed.py's.

Every test here is rolled back.
"""

import dataclasses
import re
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import get_commands
from django.db import connection

from actions.models import Agent, Proposal
from audit.models import AuditEntry
from conftest import PASSWORD, executed
from correspondence.models import OwnerEmail, OwnerReplyDraft
from correspondence.status import owner_emails_with_status
from inspections.models import (
    PhotographReading,
    PhotographReadingProposal,
    ViolationClosingProposal,
)
from tenancy.context import set_company
from world import demo
from world.management.commands import load_demo as command
from world.tests import inspecting, owner_mailing
from world.tests.loading import Json, Ran, read_id_map, read_world, run
from world.tests.owner_mailing import (
    MANAGER,
    a_reply,
    person,
    set_aside,
    visitors_part,
)
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, the last of them the
# Inspection agent's reading of the round of May
# (docs/specs/m4-7-3-three-more-kinds.md), this piece's own, and
# the list's length. Written out here, not taken from the code.
BEFORE = 76
THIS = 77
ALL = 78
# This piece's step and no later one: `--steps 77`.
THROUGH = ("--steps", str(THIS))
SEED = "seed_owner_reply_drafts"
AGENT = "Owner reply agent"
FINALIZE = "finalize_owner_reply"
LOG = "log_owner_reply_draft"
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
MATCHING = "match_bank_statement"
# What the step leaves on a copy that holds the first 76 steps and that
# nobody has used, an audit entry for each of its calls: the agent is
# made, seven replies are proposed, which are calls that were not carried
# out and stand under their command and their outcome, and nine drafts
# are recorded. At the full scale they are 1, 8 and 10: 19.
BY_COMMAND = {"create_agent": 1, f"{FINALIZE} proposed": 7, LOG: 9}
SEEDED = 1 + 7 + 9
# The two emails of the world's a visitor finishes in the last test: a
# question on a fact that the step would draft and propose, and the
# broken light, which it would record as needing a person.
REPLIED_BY_A_VISITOR = "owner-mail-005"
SET_ASIDE_BY_A_VISITOR = "owner-mail-012"
# What the step then leaves on that copy: one proposal and one draft
# fewer for the email the visitor replied to, and one draft fewer for the
# one the visitor set aside.
AFTER_A_VISIT = {"create_agent": 1, f"{FINALIZE} proposed": 6, LOG: 7}
# The line of its totals the step prints there: of the sixteen emails of
# the file, the five the world finished and the two the visitor finished
# are passed over as finished, and none is taken up and then skipped. And
# the line at a later load, which takes no email up again: the seven that
# then have a draft are passed over with the seven that are finished.
SAID_AFTER_A_VISIT = (
    "16 emails of owner-emails.jsonl, 16 of them in the database: 16 emails: "
    "6 drafted, 1 need a person (nothing_to_cite 1), 9 passed over (gone 7, "
    "no_association 2), 0 left with no draft, 0 with nothing kept, 0 skipped"
)
SAID_AT_A_LATER_LOAD = (
    "16 emails of owner-emails.jsonl, 16 of them in the database: 16 emails: "
    "0 drafted, 0 need a person, 16 passed over (gone 14, no_association 2), "
    "0 left with no draft, 0 with nothing kept, 0 skipped"
)
# The round of March, which the 69th step read, and the round of May,
# which the 76th read; and a day for a round of a visitor's own.
ROUND_OF_MARCH = "2025-03-10"
ROUND_OF_MAY = "2025-05-12"
VISITORS_DAY = "2025-06-16"
# The five tables of what the Inspection agent read and of a person's
# look.
READING_TABLES = (
    "photograph_reading",
    "photograph_reading_rule",
    "photograph_reading_proposal",
    "violation_closing_proposal",
    "photograph_look",
)

GAINED = re.compile(
    r"^load_demo: the first 77 of 78 steps ran; the company gained (\d+) audit entries$"
)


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
    """Run `load_demo` on `folder`, as `manage.py` does."""
    return run("load_demo", folder, *flags)


def gained(ran: Ran) -> int:
    """How many audit entries a whole load that ended well said its
    company gained."""
    assert ran.exit_code == 0, ran.output
    found = GAINED.match(ran.output.splitlines()[-1])
    assert found is not None, ran.output
    return int(found.group(1))


def entries_by_command(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def rows_of(tables: tuple[str, ...]) -> dict[str, list[tuple[Any, ...]]]:
    """Every row of each of these tables that the company that is set
    holds, by id."""
    rows = {}
    with connection.cursor() as cursor:
        for table in tables:
            cursor.execute(f"SELECT * FROM {table} ORDER BY id")
            rows[table] = list(cursor.fetchall())
    return rows


def drafts_by_outcome() -> Counter[str]:
    return Counter(OwnerReplyDraft.objects.values_list("outcome", flat=True))


def emails_by_status() -> dict[str, int]:
    """The company's owners' emails by the one rule of a status."""
    return {
        status: OwnerEmail.objects.filter(owner_emails_with_status(status)).count()
        for status in ("new", "drafted", "needs_person", "replied", "set_aside")
    }


def hosted_copy(folder: Path, loads: int = 1) -> tuple[Json, UUID]:
    """What a hosted copy holds today: the first 76 steps and nothing
    more, loaded `loads` times. No agent of this piece's, no draft and no
    proposal of a reply. Returns the ids of the world and the company's,
    with the company set."""
    for _ in range(loads):
        ran = load_demo(folder, "--steps", str(BEFORE))
        assert ran.exit_code == 0, ran.output
        assert ran.output.splitlines()[-1].startswith(
            f"load_demo: the first {BEFORE} of {ALL} steps ran; "
        )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    set_company(company_id)
    assert not Agent.objects.filter(name=AGENT).exists()
    assert not OwnerReplyDraft.objects.exists()
    assert not Proposal.objects.filter(command_name=FINALIZE).exists()
    assert not [
        name
        for name in entries_by_command(company_id)
        if name.split()[0] in (FINALIZE, LOG) and name != FINALIZE
    ]
    return ids, company_id


def test_the_step_is_the_demos_77th() -> None:
    """protects=criterion 19 and hosting rule 4: `load_demo` holds its new
    step after every step a hosted copy holds, so that a copy that holds
    what the first 76 steps loaded gains the drafted replies at its next
    load, after its owners' emails are loaded and its documents recorded,
    and no step that exists loads anything it did not load;
    fails_when=the list holds another number of steps than 78; the step is
    missing, stands twice or anywhere but as the 77th; it is given
    anything but the folder, writes a report, is handed `--expect-replay`
    or is said to pass lines over; one of the 76 before it is changed,
    moved or renumbered; `manage.py` has no such command in the app
    `agents`; or the help or the docstring of `load_demo` does not name
    `--steps 76` with the drafted replies;
    no_claim=the list alone: the tests below run it. The 76 are held to
    the list world/tests/test_load_demo.py writes out. A later piece's
    step stands after this one, and this test then holds this step's own
    place.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (one.command, one.command_line(folder, expect_replay=False), one.report)
        for one in demo.DEMO_STEPS
    ]
    # The one after the 76, the 77th by its place.
    assert lines[BEFORE : BEFORE + 1] == [(SEED, ["--dir", str(folder)], None)]
    # The 76 before it are as they were, the last of them the Inspection
    # agent's reading of the round of the world's second file.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert lines[BEFORE - 1][0] == "seed_photograph_readings"
    names = [name for name, _, _ in lines]
    assert names.count(SEED) == 1
    the_step = demo.DEMO_STEPS[BEFORE]
    assert demo.DEMO_STEPS.index(the_step) == BEFORE
    # The world's emails are loaded and its documents recorded before a
    # reply to one is drafted from them.
    assert names.index("load_documents") < names.index("load_owner_emails") < BEFORE
    # It is given the folder alone, writes no report, is not handed
    # `--expect-replay` and passes no line of a file over: a load holds
    # it by its entries.
    assert the_step.arguments == ("--dir", demo.FOLDER)
    assert the_step.report is None
    assert not the_step.takes_expect_replay and not the_step.may_pass_over
    assert the_step.command_line(folder, expect_replay=True) == [
        "--dir",
        str(folder),
    ]
    assert get_commands()[SEED] == "agents"
    # `load_demo` says how to load what the demo held before the step, in
    # its help and in its docstring.
    said = (
        "--steps 76 what it held before the Owner reply agent drafted replies "
        "to its owners' emails"
    )
    assert said in " ".join(command.Command.help.split())
    assert command.__doc__ is not None
    assert f"`--steps 76` {said.removeprefix('--steps 76 ')}" in " ".join(
        command.__doc__.split()
    )


@pytest.mark.django_db
def test_the_next_release_gains_the_drafts_and_a_later_one_gains_nothing(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=criterion 19 and hosting rule 4: `--steps 76` loads what
    the demo held before the Owner reply agent drafted a reply; a hosted
    copy that holds that gains the drafts at its next load, once; and the
    release after that executes nothing;
    fails_when=`--steps 76` leaves an agent named `Owner reply agent`, a
    draft, a proposal of a reply or a call of the two commands; the whole
    list on that database gains other audit entries than 45, the 28
    matchings and the 17 of the step: 1 `create_agent`, 7
    `finalize_owner_reply` that end `proposed` and 9
    `log_owner_reply_draft`; the last lines do not name the step as the
    77th of 78 and that count; `--expect-replay` fails that load, which
    holds no step with a report that executed a command; the drafts are
    not 9, 7 proposed and 2 that need a person, or the emails not 2 new,
    7 drafted, 2 that need a person, 4 replied and 1 set aside by the
    status's own rule; or a later load under `--expect-replay` and
    `--expect-entries 0` exits other than 0, gains an entry or changes a
    draft or a proposal;
    no_claim=seed 1 at the small scale, in one process: 17 entries, 9
    drafts and 7 proposals where the full world has 19, 10 and 8; the
    full world, a new process and a new disk for each load are
    scripts/check_prod.sh's. Which email is drafted with what, held to
    the world's key, is agents/tests/test_owner_reply_seed.py's.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 76 steps and nothing
    # more, which is what `--steps 76` loads.
    _, company_id = hosted_copy(folder)
    before = entries_by_command(company_id)
    assert emails_by_status() == {
        "new": 11,
        "drafted": 0,
        "needs_person": 0,
        "replied": 4,
        "set_aside": 1,
    }

    # 2. The next release: the list through the step on that database. The 76 are
    # found there, but for the matchings, and the step leaves its 17
    # entries: 45 in all. The step writes no report, so `--expect-replay`
    # holds it by nothing: the load passes under the flag.
    ran = load_demo(folder, *THROUGH, "--expect-replay")
    assert sum(BY_COMMAND.values()) == SEEDED == 17
    assert MATCHINGS + SEEDED == 45
    assert ran.output.splitlines()[-2:] == [
        f"load_demo: step 77 ({SEED}) of {ALL}: --dir {folder}",
        (
            f"load_demo: the first {THIS} of {ALL} steps ran; the company gained "
            "45 audit entries"
        ),
    ]
    assert gained(ran) == 45
    assert entries_by_command(company_id) - before == Counter(
        {MATCHING: MATCHINGS, **BY_COMMAND}
    )
    assert drafts_by_outcome() == Counter({"proposed": 7, "needs_person": 2})
    assert emails_by_status() == {
        "new": 2,
        "drafted": 7,
        "needs_person": 2,
        "replied": 4,
        "set_aside": 1,
    }
    # Every reply was proposed by the one agent and none was carried out.
    agent = Agent.objects.get(name=AGENT)
    assert set(
        Proposal.objects.filter(command_name=FINALIZE).values_list(
            "status", "proposed_by_agent_id"
        )
    ) == {("pending", agent.id)}
    assert Proposal.objects.filter(command_name=FINALIZE).count() == 7
    assert not AuditEntry.objects.filter(
        command_name=FINALIZE, actor_type="agent", outcome="executed"
    ).exists()
    as_drafted = rows_of(("owner_reply_draft",))
    as_proposed = list(
        Proposal.objects.filter(command_name=FINALIZE)
        .order_by("id")
        .values_list("id", "status", "payload")
    )

    # 3. The release after that executes nothing at all.
    again = load_demo(folder, *THROUGH, "--expect-replay", "--expect-entries", "0")
    assert gained(again) == 0
    set_company(company_id)
    assert rows_of(("owner_reply_draft",)) == as_drafted
    assert (
        list(
            Proposal.objects.filter(command_name=FINALIZE)
            .order_by("id")
            .values_list("id", "status", "payload")
        )
        == as_proposed
    )

    # A load that stops before the step, on the copy that holds it, says
    # so and gains nothing.
    earlier = load_demo(folder, "--steps", str(BEFORE), "--expect-replay")
    assert earlier.exit_code == 0, earlier.output
    assert earlier.output.splitlines()[-1] == (
        f"load_demo: the first {BEFORE} of {ALL} steps ran; the company gained "
        "0 audit entries"
    )


@pytest.mark.django_db
def test_the_list_through_the_step_twice_on_a_copy_a_visitor_used_across_the_earlier_steps(
    tmp_path: Path, small_demo: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=hosting rule 4, and what the piece before asked of this
    one: every step of the demo ends well on a copy a visitor has used,
    the whole list among them and not only the step a test was written
    for; and the new step ends well on such a copy and drafts nothing for
    an email a visitor finished;
    fails_when=on a copy that holds the first 76 steps, loaded twice,
    where a visitor approved one and rejected one of the proposals the
    69th step left, marked a photograph as looked at, started a round of
    their own, approved a proposed finding of the round of May, finalized
    a reply to one of the world's emails and set another aside, the whole
    list exits other than 0; gains other audit entries than the 14 of
    this piece's step, 1 `create_agent`, 6 replies that end `proposed`
    and 7 drafts recorded; a step before it executes or proposes
    anything; a draft or a proposal is made for one of the two emails the
    visitor finished; the step's own line of its totals says anything but
    6 drafted, 1 that needs a person and 9 passed over, 7 of them as
    finished, with none skipped, or at the second load anything but all
    16 passed over, 14 of them as finished or drafted; a row the visitor
    made, or a row of the inspections, of the agent's readings or of the
    three tables of the owners' emails, is changed; a proposal the visitor
    decided waits again or another is made in its place; the photograph
    of nothing is read for the visitor's round; or a second whole load
    under `--expect-replay` and `--expect-entries 0` exits other than 0,
    gains an entry or changes a row;
    no_claim=seed 1 at the small scale, in one process; one copy and one
    visit, where a host has many: the visitor is the manager the world
    assigns the association, and the commands are called as the page
    calls them, not through a browser. The visitor's round holds no
    photograph: a copy that takes one in from a person is
    agents/tests/test_photograph_readings_demo.py's.
    """
    folder = tmp_path / "world"
    # A copy that holds the first 76 steps and has been released twice,
    # so that the matchings of its reconciled months are behind it.
    ids, company_id = hosted_copy(folder, loads=2)
    manager = person(ids, MANAGER)
    assert manager.id is not None

    # What the visitor does. Of the proposals the 69th step left, the
    # first proposed closing is approved and the first proposed finding
    # of the round of March is rejected.
    closing = ViolationClosingProposal.objects.order_by("id").first()
    assert closing is not None
    closed = executed(
        "approve_proposal", {"proposal_id": str(closing.proposal_id)}, manager
    )
    assert closed["result"]["closing_id"]
    of_march = (
        PhotographReadingProposal.objects.filter(
            reading__photograph__round__walked_on=ROUND_OF_MARCH
        )
        .order_by("id")
        .first()
    )
    assert of_march is not None
    executed("reject_proposal", {"proposal_id": str(of_march.proposal_id)}, manager)
    # A photograph the agent handed to a person is marked as looked at.
    handed = (
        PhotographReading.objects.filter(
            outcome="needs_person", photograph__round__walked_on=ROUND_OF_MARCH
        )
        .order_by("id")
        .first()
    )
    assert handed is not None
    looked = executed(
        "record_photograph_looked_at",
        {"photograph_id": str(handed.photograph_id), "note": ""},
        manager,
    )
    assert looked["look_id"]
    # A round of the visitor's own, for a later day.
    started = executed(
        "start_inspection_round",
        {
            "association_id": ids["associations"][inspecting.WALKED],
            "walked_on": VISITORS_DAY,
        },
        manager,
    )
    # A proposed finding of the round of May is approved.
    of_may = (
        PhotographReadingProposal.objects.filter(
            reading__photograph__round__walked_on=ROUND_OF_MAY
        )
        .order_by("id")
        .first()
    )
    assert of_may is not None
    found = executed(
        "approve_proposal", {"proposal_id": str(of_may.proposal_id)}, manager
    )
    assert found["result"]["finding_id"]
    # A reply to one of the world's emails is finalized by hand, and
    # another is set aside.
    replied = OwnerEmail.objects.get(source_key=REPLIED_BY_A_VISITOR)
    aside = OwnerEmail.objects.get(source_key=SET_ASIDE_BY_A_VISITOR)
    a_reply(
        folder,
        ids,
        str(replied.id),
        [visitors_part("assoc-001:bylaws", "2.1")],
        staff=MANAGER,
    )
    set_aside(ids, str(aside.id), staff=MANAGER)
    set_company(company_id)
    assert emails_by_status() == {
        "new": 9,
        "drafted": 0,
        "needs_person": 0,
        "replied": 5,
        "set_aside": 2,
    }

    def as_it_stands() -> dict[str, Any]:
        """Everything a visitor made or decided, and every row beside it:
        the ten tables of the inspections, the five of the agent's
        readings, the three of the owners' emails, and every proposal
        that is no proposal of a reply, with its status."""
        return {
            "inspections": inspecting.table_rows(),
            "readings": rows_of(READING_TABLES),
            "owner emails": owner_mailing.table_rows(),
            "proposals": list(
                Proposal.objects.exclude(command_name=FINALIZE)
                .order_by("id")
                .values_list("id", "command_name", "status", "decided_by_staff_id")
            ),
        }

    visited, entries = as_it_stands(), entries_by_command(company_id)
    decided = [status for _, _, status, by in visited["proposals"] if by == manager.id]
    assert sorted(decided) == ["approved", "approved", "rejected"]

    def seed_said() -> list[str]:
        """What this piece's step printed since this was last asked, among
        what the process wrote out: the line of its totals."""
        return [
            line
            for line in capsys.readouterr().out.splitlines()
            if " emails of owner-emails.jsonl, " in line
        ]

    # No step of the first 76 prints such a line.
    assert seed_said() == []

    # 1. The list through this piece's step. It ends well, and the company
    # gains the entries of this piece's step alone: the agent, six
    # replies proposed and seven drafts recorded. No step before it
    # executes or proposes anything.
    first = load_demo(folder, *THROUGH)
    assert sum(AFTER_A_VISIT.values()) == 14
    assert gained(first) == 14
    assert first.output.splitlines()[-2] == (
        f"load_demo: step 77 ({SEED}) of {ALL}: --dir {folder}"
    )
    set_company(company_id)
    assert entries_by_command(company_id) - entries == Counter(AFTER_A_VISIT)
    # The step's own account of it, in the one line of its totals.
    assert seed_said() == [SAID_AFTER_A_VISIT]
    # Every row the visitor made, and every row beside it, is as it was:
    # nothing is proposed in the place of what the visitor rejected, no
    # closing is proposed for the violation the approved finding opened,
    # and nothing is read for the visitor's round.
    assert as_it_stands() == visited
    assert not PhotographReading.objects.filter(
        photograph__round_id=UUID(started["round_id"])
    ).exists()
    # The step drafts nothing for the two emails the visitor finished,
    # and drafts the others as on a copy nobody has used: one proposal
    # and one draft that needs a person fewer.
    assert not OwnerReplyDraft.objects.filter(
        email_id__in=[replied.id, aside.id]
    ).exists()
    assert not Proposal.objects.filter(
        command_name=FINALIZE,
        payload__email_id__in=[str(replied.id), str(aside.id)],
    ).exists()
    assert drafts_by_outcome() == Counter({"proposed": 6, "needs_person": 1})
    assert emails_by_status() == {
        "new": 2,
        "drafted": 6,
        "needs_person": 1,
        "replied": 5,
        "set_aside": 2,
    }
    as_drafted = rows_of(("owner_reply_draft",))
    waiting = list(
        Proposal.objects.filter(command_name=FINALIZE)
        .order_by("id")
        .values_list("id", "status", "payload")
    )
    assert [status for _, status, _ in waiting] == ["pending"] * 6

    # 2. The same a second time, under both flags: it ends well and
    # gains nothing, and every row is as the first left it.
    second = load_demo(folder, *THROUGH, "--expect-replay", "--expect-entries", "0")
    assert gained(second) == 0
    # The step takes no email up again.
    assert seed_said() == [SAID_AT_A_LATER_LOAD]
    set_company(company_id)
    assert as_it_stands() == visited
    assert rows_of(("owner_reply_draft",)) == as_drafted
    assert (
        list(
            Proposal.objects.filter(command_name=FINALIZE)
            .order_by("id")
            .values_list("id", "status", "payload")
        )
        == waiting
    )
    assert entries_by_command(company_id) - entries == Counter(AFTER_A_VISIT)

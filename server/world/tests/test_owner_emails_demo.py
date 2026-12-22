"""The demo's two steps of the owners' emails, with real commands, on the
world of seed 1 at the small scale (criterion 17 and "What `make check`
and the demo run" of docs/specs/m4-2-1-owner-emails.md; hosting rule 4 of
CLAUDE.md).

A hosted copy holds what the first 69 steps loaded. Its next release runs
the whole list on that database: the 69 are found there, and the two steps
of the owners' emails execute: the file is written beside the world and
each of its lines is recorded, an email as the system actor and a reply
and the setting aside as the staff member the line names. Every release
after that runs the two again, on a database that visitors have used, and
they must then end well and execute nothing: a release that fails is a
deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale:
`DEMO_STEPS` of the command's module is put in place with `--scale small`
in its first step, as server/world/tests/test_inspections_demo.py does. A
small world has no `assoc-004`, so its file holds sixteen emails where the
full world's holds seventeen, and eleven are left for a person where the
full world leaves twelve; the four replies and the one setting aside are
the same rows of the table at either scale. scripts/check_owner_emails.sh
and scripts/check_prod.sh hold the full world's counts.

What a visitor does here, and what a load then says of a line, are those
of server/world/tests/test_owner_mail_copies.py, which shows the same
copies at the loader's own level, with more ways of each. Here each goes
through `load_demo`, with every step of the demo before the two.

One loaded demo serves several copies: what a visitor does and the loads
after it run inside a savepoint that is rolled back. Every test here is
rolled back.
"""

import dataclasses
import re
from collections import Counter
from pathlib import Path
from uuid import UUID

import pytest
from django.core.management import get_commands

from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD
from correspondence.models import OwnerEmail, OwnerEmailHandling
from correspondence.status import owner_emails_not_finished, owner_emails_with_status
from tenancy.context import set_company
from world import demo
from world.management.commands import load_demo as command
from world.owner_mail import OWNER_EMAILS_FILE, REPORT_FILE
from world.tests.loading import Ran, read_id_map, read_world, run
from world.tests.owner_mailing import (
    ADMIN,
    FINALIZE,
    LEFT,
    MANAGER,
    NO_ROWS,
    RECEIVE,
    REPLIED,
    SET_ASIDE,
    SET_ASIDE_EMAIL,
    SMALL_LINES,
    SMALL_ROWS,
    Json,
    a_reply,
    amend,
    entries,
    of_type,
    place,
    report_of,
    row_counts,
    set_aside,
    table_rows,
    take_in,
    verify,
    visitors_part,
    written,
)
from world.tests.test_load_demo import expected_steps
from world.tests.upkeeping import SMALL_ENTRIES_2, the_four_steps_said

# The steps a hosted copy had run before this piece, the last of them the
# one of the agent that reads the photographs
# (docs/specs/m4-7-2-photograph-reading.md), and the list's length with
# this piece's two and, after them, the one of the second budget
# (docs/specs/m3-4-where-the-assessments-go.md) and the four of three more
# kinds (docs/specs/m4-7-3-three-more-kinds.md). Written out here, not
# taken from the code.
BEFORE = 69
ALL = 78
# Every load here stops at the list's 76th step, with `--steps 76`: the
# step after it, the drafted replies of the Owner reply agent
# (docs/specs/m4-2-2-owner-reply-agent.md), is another piece's, and
# server/world/tests/test_owner_reply_demo.py runs the whole list, also on
# a copy a visitor has used. A load that names `--steps` itself stops
# where it says.
LOADED = 76
BUILD = "build_owner_emails"
LOAD = "load_owner_emails"
# What a whole load executes after the first, apart from the steps: the two
# matchings of each of the fourteen reconciled months, once more.
MATCHINGS = 28
MATCHING = "match_bank_statement"
# What the two steps execute on a database that does not hold them: one
# command for each line of the file the first of them writes beside the
# world. At the small scale that file holds 16 emails, 4 replies and 1
# setting aside; at the full scale 17, 4 and 1, which is 22.
BY_COMMAND = {RECEIVE: 16, FINALIZE: 4, SET_ASIDE: 1}
OWNER_EMAILS = 16 + 4 + 1
# What the list's 72nd step executes on a database that does not hold it:
# one budget adopted, the world's of 2026 for the second association.
SECOND_BUDGET = 1
# What the list's last four steps leave on a database that does not hold
# them, an audit entry for each: one command for each line of the world's
# two second files, which at the small scale hold 2 documents, 5 rule
# lines, one round and its 10 photographs, and then the agent's reading of
# that round, 10 readings recorded and 6 findings proposed. By command
# they are `SMALL_ENTRIES_2` of world/tests/upkeeping.py.
MORE_KINDS = 2 + 5 + 1 + 10 + 10 + 6
# What the emails then come to by the one rule of a status: four replied,
# one set aside, and eleven that are not finished, where the full world
# has twelve.
STATUSES = {"emails": 16, "replied": 4, "set aside": 1, "not finished": 11}
# The first of the four replies, the section it cites and the place of its
# line in the small world's file, after the sixteen emails; and the place
# of that email's own line.
FIRST_REPLIED = "owner-mail-001"
CITED = ("assoc-001:declaration", "5.3")
REPLY_LINE = 17
EMAIL_LINE = 1
# Why a load passes a line over, as its report says it.
REPLACED = "replaced_source"
OTHERWISE = "finished_otherwise"
DUPLICATE = "duplicate"
EMAIL_PASSED_OVER = "email_passed_over"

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


def entries_by_command(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def statuses(company_id: UUID) -> dict[str, int]:
    """The company's owners' emails, counted by the one rule of a status,
    as scripts/check_owner_emails.sh and scripts/check_prod.sh count
    them."""
    set_company(company_id)
    return {
        "emails": OwnerEmail.objects.count(),
        "replied": OwnerEmail.objects.filter(
            owner_emails_with_status("replied")
        ).count(),
        "set aside": OwnerEmail.objects.filter(
            owner_emails_with_status("set_aside")
        ).count(),
        "not finished": OwnerEmail.objects.filter(owner_emails_not_finished()).count(),
    }


def passed(line: int, kind: str, email: str, reason: str) -> Json:
    """A line a load passed over, as its report names it."""
    return {"line": line, "type": kind, "email": email, "reason": reason}


def counted(report: Json) -> tuple[int, int, int, int, int]:
    """What a load's report says it issued, executed, replayed and was
    refused, and how many lines it held."""
    return (
        report["commands_issued"],
        report["commands_executed"],
        report["commands_replayed"],
        report["commands_refused"],
        report["lines_held"],
    )


def hosted_copy(folder: Path) -> tuple[Json, UUID]:
    """What a hosted copy holds today: the first 69 steps and nothing
    more. No file of the owners' emails, no report of theirs, no row of
    the three tables and no call of the three commands. Returns the ids
    of the world and the company's."""
    ran = load_demo(folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    assert not (folder / OWNER_EMAILS_FILE).exists()
    assert not (folder / REPORT_FILE).exists()
    set_company(company_id)
    assert row_counts() == NO_ROWS
    assert not [
        name for name in entries_by_command(company_id) if name.split()[0] in BY_COMMAND
    ]
    return ids, company_id


def test_the_two_steps_are_the_demos_70th_and_71st() -> None:
    """protects=a copy that holds what the first 69 steps loaded gains the
    owners' emails at its next load, after its documents are recorded,
    since the two steps come after every step it holds;
    fails_when=the list holds another number of steps than 78, one of the
    two steps is missing or stands twice, the two stand anywhere but as
    the 70th and the 71st, in that order, are given anything but the
    folder, the second writes another report than the one `load_demo`
    reads under `--expect-replay` or none, either is handed
    `--expect-replay`, one of the 69 before them is changed, moved or
    renumbered, `manage.py` has no such command in the app `world`, or the
    help of `load_demo` does not name `--steps 69`;
    no_claim=the list alone: the tests below run it. The 69 are held to
    the list world/tests/test_load_demo.py writes out.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (one.command, one.command_line(folder, expect_replay=False), one.report)
        for one in demo.DEMO_STEPS
    ]
    # The two after the 69, the 70th and the 71st by their places.
    assert lines[BEFORE : BEFORE + 2] == [
        (BUILD, ["--dir", str(folder)], None),
        (LOAD, ["--dir", str(folder)], "owner-emails-report.json"),
    ]
    assert REPORT_FILE == "owner-emails-report.json"
    # The 69 before them are as they were, the two of the inspections the
    # 67th and the 68th and the agent's reading of a round the 69th.
    assert [(name, arguments) for name, arguments, _ in lines[:BEFORE]] == (
        expected_steps(folder)[:BEFORE]
    )
    assert [name for name, _, _ in lines[BEFORE - 3 : BEFORE]] == [
        "build_inspections",
        "load_inspections",
        "seed_photograph_readings",
    ]
    names = [name for name, _, _ in lines]
    assert (names.count(BUILD), names.count(LOAD)) == (1, 1)
    # The world is loaded and its documents are recorded before a reply
    # cites a section of one.
    assert names.index("load_world") < names.index("load_documents") < BEFORE
    # Neither step is given an association, a month or a day, and neither
    # is handed `--expect-replay`: `load_demo` reads the second's report.
    for the_step in demo.DEMO_STEPS[BEFORE : BEFORE + 2]:
        assert the_step.arguments == ("--dir", demo.FOLDER)
        assert not the_step.takes_expect_replay
        assert the_step.command_line(folder, expect_replay=True) == [
            "--dir",
            str(folder),
        ]
    commands = get_commands()
    assert (commands[BUILD], commands[LOAD]) == ("world", "world")
    assert (
        "--steps 69 what it held before it gained its owners' emails"
        in command.Command.help
    )


@pytest.mark.django_db
def test_the_demo_gains_the_owners_emails_and_leaves_them_to_its_visitors(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=criterion 17: `--steps 69` loads what the demo held before
    it gained its owners' emails; a hosted copy that holds that gains them
    at its next load, once; and no release after that fails at the two
    steps, or sends anything, because a visitor replied to an email the
    world leaves for a person, set one aside, or recorded an amendment
    that replaces a section one of the four replies cites;
    fails_when=`--steps 69` leaves a file, a report, a row or a call of
    the owners' emails; the whole load on that database gains other audit
    entries than 84, the 28 matchings, the 21 of the two steps: 16
    emails taken in as the system actor, and 4 replies and 1 setting aside
    as the manager the world assigns, the 1 of the second budget and the
    34 of the four steps of three more kinds; `--expect-replay` does not
    say of that load, with exit 1, that `load_owner_emails` executed 21
    commands, and of the two loads of the world's second files that
    `load_documents` executed 2 and `load_inspections` 16,
    or says it of another step; the emails do not come to 4 replied, 1 set
    aside and 11 not finished by the status's own rule; the check fails on
    them; a later load under `--expect-replay` exits other than 0, gains
    an audit entry, changes a row of the three tables or does not say in
    its report that it replayed the 16 emails and held the 5 other lines;
    or a whole load under `--expect-replay` exits other than 0, gains an
    entry, changes a row or names a line as passed over where a visitor
    replied to one of the eleven, set one of them aside, or recorded such
    an amendment after the steps first ran, where the line is held and
    the check with `--expect-replay` still passes;
    no_claim=seed 1 at the small scale, in one process: 16 emails and 21
    lines where the full world has 17 and 22, and 11 left where it has
    12; the full world, a new process and a new disk for each load are
    scripts/check_prod.sh's; the visitor is the world's admin, and the
    commands are called as the page calls them, not through a browser;
    each visit is undone before the next.
    """
    folder = tmp_path / "world"

    # 1. What a hosted copy holds today: the first 69 steps and nothing
    # more, which is what `--steps 69` loads. No owner's email.
    ids, company_id = hosted_copy(folder)
    before = entries_by_command(company_id)

    # 2. The next release: the whole list on that database. The 69 are
    # found there, but for the matchings; the two steps execute one
    # command for each line of the file the first of them wrote: 21, and
    # with the 28 matchings 49; the step of the second budget adopts one
    # budget, 50; and the four steps of three more kinds leave 34 more,
    # 84 in all. The load is run under `--expect-replay`,
    # which runs every step all the same and then says, with exit 1,
    # which of the steps that write a report executed a command: the
    # second of the two and the two loads of the world's second files,
    # and no other.
    ran = load_demo(folder, "--expect-replay")
    assert OWNER_EMAILS == 21 and MORE_KINDS == 34
    assert MATCHINGS + OWNER_EMAILS + SECOND_BUDGET + MORE_KINDS == 84
    assert ran.exit_code == 1, ran.output
    assert ran.output.splitlines()[-9:] == [
        f"load_demo: step 70 ({BUILD}) of {ALL}: --dir {folder}",
        f"load_demo: step 71 ({LOAD}) of {ALL}: --dir {folder}",
        f"load_demo: step 72 (seed_second_budget) of {ALL}: --dir {folder}",
        *the_four_steps_said(folder, ALL),
        (
            f"load_demo: the first {LOADED} of {ALL} steps ran; the company gained "
            "84 audit entries"
        ),
        (
            f"load_demo: --expect-replay: {LOAD} executed 21 commands, "
            "load_documents executed 2 commands, load_inspections executed 16 "
            "commands"
        ),
    ]
    # Exactly the commands of the two steps, each carried out, the
    # matchings, the one adoption of the second budget, and what the four
    # steps of three more kinds leave.
    assert entries_by_command(company_id) - before == Counter(
        {MATCHING: MATCHINGS, **BY_COMMAND, "adopt_budget": SECOND_BUDGET}
    ) + Counter(SMALL_ENTRIES_2)
    assert sum(SMALL_ENTRIES_2.values()) == MORE_KINDS
    assert sum(BY_COMMAND.values()) == OWNER_EMAILS
    # An email is taken in as the system actor, and a reply and the
    # setting aside are a person's: the manager the world assigns.
    manager_id = UUID(ids["staff"][MANAGER])
    assert set(
        AuditEntry.objects.filter(command_name__in=BY_COMMAND).values_list(
            "command_name", "actor_type", "actor_id", "outcome"
        )
    ) == {
        (RECEIVE, "system", None, "executed"),
        (FINALIZE, "staff", manager_id, "executed"),
        (SET_ASIDE, "staff", manager_id, "executed"),
    }
    lines = written(folder)
    assert {kind: len(of_type(lines, kind)) for kind in SMALL_LINES} == SMALL_LINES
    assert len(lines) == OWNER_EMAILS
    report = report_of(folder)
    assert report["lines"] == 21 and counted(report) == (21, 21, 0, 0, 0)
    assert report["passed_over"] == []
    assert sorted(report["replies"]) == REPLIED
    assert sorted(report["set_aside"]) == [SET_ASIDE_EMAIL]
    assert row_counts() == SMALL_ROWS
    assert statuses(company_id) == STATUSES
    assert verify(folder).exit_code == 0
    # The check under `--expect-replay` is for the load after a first.
    assert verify(folder, "--expect-replay").exit_code == 1
    as_loaded = table_rows()

    # 3. The release after that executes nothing at all: the sixteen
    # emails are replays, and nothing is sent for the five other lines.
    assert gained(load_demo(folder, "--expect-replay", "--expect-entries", "0")) == 0
    set_company(company_id)
    assert table_rows() == as_loaded
    replayed = report_of(folder)
    assert counted(replayed) == (16, 0, 16, 0, 5)
    assert replayed == {
        **report,
        "commands_issued": 16,
        "commands_executed": 0,
        "commands_replayed": 16,
        "lines_held": 5,
    }
    checked = verify(folder, "--expect-replay")
    assert checked.exit_code == 0, checked.output
    entries_as_loaded = entries_by_command(company_id)
    left = report["emails"][LEFT]
    admin_id = UUID(ids["staff"][ADMIN])
    assert admin_id != manager_id

    def ends_well_and_sends_nothing() -> None:
        """A whole load on the copy as a visitor left it, under both
        flags: it exits 0, gains no audit entry, changes no row of the
        three tables, and its report is the replay's, with no line passed
        over."""
        rows, audits = table_rows(), entries_by_command(company_id)
        load = load_demo(folder, "--expect-replay", "--expect-entries", "0")
        assert gained(load) == 0
        set_company(company_id)
        assert table_rows() == rows
        assert entries_by_command(company_id) == audits
        assert report_of(folder) == replayed

    # 4. What a visitor may have done before a release, each time on the
    # demo as it was loaded. A visitor replied to one of the eleven: the
    # reply stands, and is that email's one reply.
    with rolled_back(company_id):
        made = a_reply(folder, ids, left, [visitors_part("assoc-001:bylaws", "2.1")])
        assert row_counts() == {
            **SMALL_ROWS,
            "owner_reply": 5,
            "owner_email_handling": 6,
        }
        ends_well_and_sends_nothing()
        (handling,) = OwnerEmailHandling.objects.filter(email_id=left)
        assert (handling.kind, str(handling.reply_id), handling.staff_user_id) == (
            "replied",
            made["reply_id"],
            admin_id,
        )
        assert statuses(company_id) == {**STATUSES, "replied": 5, "not finished": 10}
    assert row_counts() == SMALL_ROWS

    # A visitor set one of the eleven aside.
    with rolled_back(company_id):
        set_aside(ids, left)
        assert row_counts() == {**SMALL_ROWS, "owner_email_handling": 6}
        ends_well_and_sends_nothing()
        (handling,) = OwnerEmailHandling.objects.filter(email_id=left)
        assert (handling.kind, handling.reason, handling.staff_user_id) == (
            "set_aside",
            "answered_another_way",
            admin_id,
        )
        assert statuses(company_id) == {
            **STATUSES,
            "set aside": 2,
            "not finished": 10,
        }
    assert row_counts() == SMALL_ROWS

    # An amendment replaced a section one of the four replies cites, after
    # the steps first ran: the email is finished by the line's own row, so
    # the load sends nothing for the line, which is held, the report names
    # nothing, and the check passes, since no row of the three tables is a
    # person's.
    cites = [
        (line["email"], source["document"], source["section"])
        for line in of_type(lines, "reply")
        for part in line["parts"]
        for source in part["sources"]
    ]
    assert cites[0] == (FIRST_REPLIED, *CITED)
    with rolled_back(company_id):
        amend(folder, ids, *CITED)
        ends_well_and_sends_nothing()
        assert report_of(folder)["passed_over"] == []
        assert report_of(folder)["lines_held"] == 5
        checked = verify(folder, "--expect-replay")
        assert checked.exit_code == 0, checked.output
        assert (
            "16 emails, 4 replies and 1 set aside are in the database as written, "
            "and 0 lines were passed over"
        ) in checked.output
        assert statuses(company_id) == STATUSES

    # Nothing of the three visits is left: the copy is as it was loaded.
    assert table_rows() == as_loaded
    assert entries_by_command(company_id) == entries_as_loaded


@pytest.mark.django_db
def test_a_copy_a_visitor_used_before_the_two_steps_first_ran_still_ends_well(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=criterion 17, on a copy a visitor used before the release
    that first carries the two steps: the release ends well where a person
    has recorded an amendment that replaces a section one of the four
    replies cites, leaving that email for a person and saying so; a later
    release sends nothing for that email and names it again, also once a
    visitor has replied to it; and a release ends well where a visitor
    took an email in under a source key of the world's, and names that
    email's lines as passed over;
    fails_when=on a copy that holds the 69 and such an amendment the whole
    load exits other than 0, gains other audit entries than the 28
    matchings, 20 of the two steps, the 1 of the second budget and the 34
    of the four steps of three more kinds, sends a call for the reply whose
    section is replaced, finishes its email, makes another of the replies
    less, or its report does not name line 17 as passed over for a
    replaced source; the next load under `--expect-replay` exits other
    than 0, gains an entry or does not name the line again; a load after a
    visitor replied to that email sends a call for it, gains an entry,
    changes a row or does not name the line as finished otherwise; or, on
    a copy that holds the 69 and an email a visitor took in under
    `owner-mail-001`, the whole load exits other than 0, gains other
    entries than the 28 matchings, 19 commands of the two steps, the
    one refused call of that email, the 1 of the second budget and the 34
    of the four steps of three more kinds, changes the visitor's email, replies
    to it, or its report does not name line 1 as a duplicate and line 17
    as passed over with its email; or the next load under
    `--expect-replay` exits other than 0, executes a command, or gains
    anything but that one refused call once more;
    no_claim=seed 1 at the small scale, in one process; the amendment
    replaces section 5.3 of the declaration of `assoc-001`, which the
    first of the four replies cites and no other; the visitor is the
    world's admin, and the commands are called as the page calls them. On
    a copy where a visitor holds a key of the world's every load sends
    that email's call again and it is refused again: one refused call in
    the audit log for each load, so such a load gains one entry and would
    not pass `--expect-entries 0`. The other ways a visitor can reach an
    email before its line, a reply or a setting aside between the email's
    line and the reply's and the world's own idempotency key, are shown at
    the loader's own level and not through `load_demo`, by
    world/tests/test_owner_mail_copies.py.
    """
    folder = tmp_path / "world"
    ids, company_id = hosted_copy(folder)
    before = entries_by_command(company_id)
    manager_id = UUID(ids["staff"][MANAGER])

    # An amendment replaced the section the first reply cites, before the
    # steps first ran. The release that carries the two steps ends well:
    # twenty commands are carried out, the reply to that email is not
    # sent, and the report names its line.
    with rolled_back(company_id):
        amend(folder, ids, *CITED)
        amended = entries_by_command(company_id)
        assert amended - before == Counter({"record_document": 1})
        over = passed(REPLY_LINE, "reply", FIRST_REPLIED, REPLACED)

        assert gained(load_demo(folder)) == (
            MATCHINGS + 20 + SECOND_BUDGET + MORE_KINDS
        )
        set_company(company_id)
        assert entries_by_command(company_id) - amended == Counter(
            {
                MATCHING: MATCHINGS,
                RECEIVE: 16,
                FINALIZE: 3,
                SET_ASIDE: 1,
                "adopt_budget": SECOND_BUDGET,
            }
        ) + Counter(SMALL_ENTRIES_2)
        lines = written(folder)
        # The line the report names is the reply that cites that section,
        # and no other reply cites it.
        assert place(lines, "reply", FIRST_REPLIED) == REPLY_LINE
        cites = [
            (line["email"], source["document"], source["section"])
            for line in of_type(lines, "reply")
            for part in line["parts"]
            for source in part["sources"]
        ]
        assert cites[0] == (FIRST_REPLIED, *CITED)
        assert [cited[1:] for cited in cites].count(CITED) == 1
        report = report_of(folder)
        assert counted(report) == (20, 20, 0, 0, 0)
        assert report["passed_over"] == [over]
        assert sorted(report["replies"]) == REPLIED[1:]
        assert sorted(report["set_aside"]) == [SET_ASIDE_EMAIL]
        # The email is taken in and is left not finished: no call was
        # sent for its reply, and none was refused.
        email_id = report["emails"][FIRST_REPLIED]
        assert not OwnerEmailHandling.objects.filter(email_id=email_id).exists()
        assert row_counts() == {
            "owner_email": 16,
            "owner_reply": 3,
            "owner_email_handling": 4,
        }
        assert statuses(company_id) == {
            "emails": 16,
            "replied": 3,
            "set aside": 1,
            "not finished": 12,
        }
        assert [entry.outcome for entry in entries(FINALIZE)] == ["executed"] * 3

        # The release after that executes nothing, sends nothing for the
        # line and names it again; the check takes the line as it finds
        # it.
        rows = table_rows()
        again = load_demo(folder, "--expect-replay", "--expect-entries", "0")
        assert gained(again) == 0
        set_company(company_id)
        assert table_rows() == rows
        second = report_of(folder)
        assert counted(second) == (16, 0, 16, 0, 4)
        assert second["passed_over"] == [over]
        checked = verify(folder, "--expect-replay")
        assert checked.exit_code == 0, checked.output
        assert (
            "16 emails, 3 replies and 1 set aside are in the database as written, "
            "and 1 lines were passed over"
        ) in checked.output

        # A visitor replied to the email the load passed over: the next
        # load sends nothing for it and names it again, now as finished
        # otherwise. The visitor's reply is the email's one reply.
        made = a_reply(
            folder, ids, email_id, [visitors_part("assoc-001:bylaws", "2.1")]
        )
        rows, audits = table_rows(), entries_by_command(company_id)
        otherwise = passed(REPLY_LINE, "reply", FIRST_REPLIED, OTHERWISE)
        third = load_demo(folder, "--expect-replay", "--expect-entries", "0")
        assert gained(third) == 0
        set_company(company_id)
        assert table_rows() == rows
        assert entries_by_command(company_id) == audits
        last = report_of(folder)
        assert counted(last) == (16, 0, 16, 0, 4)
        assert last["passed_over"] == [otherwise]
        (handling,) = OwnerEmailHandling.objects.filter(email_id=email_id)
        assert str(handling.reply_id) == made["reply_id"]
        assert handling.staff_user_id != manager_id
    assert row_counts() == NO_ROWS

    # A visitor took an email in under a source key of the world's before
    # the steps first ran. The release ends well: the world's email of
    # that key is refused as a duplicate, its line is named, and so is
    # the reply's line that names that email, for which nothing is sent.
    with rolled_back(company_id):
        taken = take_in(ids, FIRST_REPLIED)
        assert taken.outcome == "executed" and taken.result is not None
        held = entries_by_command(company_id)
        assert held - before == Counter({RECEIVE: 1})
        over_both = [
            passed(EMAIL_LINE, "email", FIRST_REPLIED, DUPLICATE),
            passed(REPLY_LINE, "reply", FIRST_REPLIED, EMAIL_PASSED_OVER),
        ]

        assert gained(load_demo(folder)) == (
            MATCHINGS + 19 + 1 + SECOND_BUDGET + MORE_KINDS
        )
        set_company(company_id)
        assert entries_by_command(company_id) - held == Counter(
            {
                MATCHING: MATCHINGS,
                RECEIVE: 15,
                f"{RECEIVE} rejected_invalid": 1,
                FINALIZE: 3,
                SET_ASIDE: 1,
                "adopt_budget": SECOND_BUDGET,
            }
        ) + Counter(SMALL_ENTRIES_2)
        report = report_of(folder)
        assert counted(report) == (20, 19, 0, 1, 0)
        assert report["passed_over"] == over_both
        assert FIRST_REPLIED not in report["emails"]
        assert len(report["emails"]) == 15
        assert sorted(report["replies"]) == REPLIED[1:]
        # The visitor's email is the one email of that key, a person's,
        # and nothing finished it: no reply was sent for it.
        (email,) = OwnerEmail.objects.filter(source_key=FIRST_REPLIED)
        assert str(email.id) == taken.result["email_id"]
        assert (email.received_by_type, email.subject) == (
            "staff",
            "A made-up question",
        )
        assert not OwnerEmailHandling.objects.filter(email_id=email.id).exists()
        assert row_counts() == {
            "owner_email": 16,
            "owner_reply": 3,
            "owner_email_handling": 4,
        }
        # The one refused call is the world's, as the system actor.
        refused = [entry for entry in entries(RECEIVE) if entry.outcome != "executed"]
        assert [
            (entry.outcome, entry.error_code, entry.actor_type) for entry in refused
        ] == [("rejected_invalid", DUPLICATE, "system")]

        # The release after that ends well too, executes no command and
        # names the two lines again. The email's call is sent once more
        # and refused once more, which is the one entry the load gains.
        rows, audits = table_rows(), entries_by_command(company_id)
        again = load_demo(folder, "--expect-replay", "--expect-entries", "1")
        assert gained(again) == 1
        set_company(company_id)
        assert table_rows() == rows
        assert entries_by_command(company_id) - audits == Counter(
            {f"{RECEIVE} rejected_invalid": 1}
        )
        second = report_of(folder)
        assert counted(second) == (16, 0, 15, 1, 4)
        assert second["passed_over"] == over_both
    assert row_counts() == NO_ROWS

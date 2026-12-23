"""The demo a hosted copy shows: the made-up company as the four scripts of
`make check` leave it, then the fiscal year 2025 of a second association
and one board packet, then two lender questionnaires, then two drafted
board reports, then a month of a third association that waits at the close
desk, then what is on file for every vendor, then one lender questionnaire
with a return-by day and a contact, then the names of its staff, then a
packet recorded as given and ratified and a reconciliation as reviewed,
then the inspections of one association with a rule line for each, then
what the Inspection agent made of that association's latest round, then
the emails of its owners with four of them replied to and one set aside,
then the budget of a second year for the association whose year is
closed, then the standards of upkeep with a rule line for weeds, for
mildew and for mailboxes and one more round of the first association,
which the Inspection agent reads, then what the Owner reply agent made of
the owners' emails that are not finished, and how a load on a new disk
finds its company again.

`DEMO_STEPS` begin with the commands that leave data in
scripts/check_full_world.sh, scripts/check_month_close.sh,
scripts/check_invoice_inbox.sh and scripts/check_documents.sh, without
their checks and second passes. After those come the steps of
docs/specs/h2-demo-year-and-packet.md: the whole fiscal year 2025 of a
second association, each month replayed, reconciled and closed before the
next, in the order the first association's two months have, then the
months of 2026 opened and the year closed; and the board packet of the
first association's February. Last comes the command that leaves data in
scripts/check_lender_questionnaire.sh
(docs/specs/m4-6-lender-questionnaire.md): two lender questionnaires, the
first association's drafted by the stand-in and the second one's left new.
And after it the command of scripts/check_board_report.sh
(docs/specs/m4-4-board-report-agent.md), twice: the manager's report of the
first association's January and of the second association's December,
each drafted by the stand-in and waiting for a person.
And last the four commands of scripts/check_close_desk.sh
(docs/specs/m4-5-1-close-desk.md): January 2025 of a third association is
replayed, its budget adopted, its two bank statements taken in and nothing
after them, and its close prepared: seven steps, each proposed by the
close agent, wait at the close desk for a person to approve. No other step
posts into that association's books.
And after them the two commands of scripts/check_vendor_records.sh
(docs/specs/v2-vendor-records.md): the vendors' records are written beside
the world, a tax form, insurance certificates and licenses, which fails
unless the file is the pinned one, and each line is recorded as the system
actor. They post nothing into any books.
And after them the command of scripts/check_return_by.sh
(docs/specs/w1-when-it-is-due.md): one lender questionnaire more, for the
second home of the second association, which came with a return-by day and
a lender's contact, a made-up name, an address at example.com and a phone
number of the world's kind. Nothing is drafted for it, and the two
questionnaires of the earlier step are as they were.
And after it the two commands of scripts/check_staff_names.sh
(docs/specs/n1-names-and-records.md): the staff's names are written beside
the world, a made-up name for each staff member but the read-only one,
which fails unless the file is the pinned one, and each name is set with
`set_staff_name` as the system actor. The staff are still made with no
name, by the loader's step, as they were.
And after them two commands of who checked and what was sent
(docs/specs/r1-who-checked-and-what-was-sent.md), each as the manager the
world assigns the first association, and never as the system actor: the
board packet of its February, version 1, is recorded as given to the
board, by email, and its review as ratified, each on the UTC day the
packet was made; and the reconciliation of its operating account for
February is recorded as reviewed. The reserve account's is left with no
review. Nothing is sent to anyone, and neither posts into any books.
And after them the two commands of scripts/check_inspections.sh
(docs/specs/m4-7-1-inspections.md): the world's inspections are written
beside the world, which fails unless the file is the pinned one, and each
line is recorded as the system actor: a rule line of each kind for every
association, and for the first association two rounds of a hundred drawn
photographs each, sixteen findings, fourteen violations, fifteen notices
and two closings. Every picture is a drawing made by this project's code,
drawn as its command is carried out; the letters are made and nothing is
sent to anyone.
And after them the command of scripts/check_photograph_readings.sh
(docs/specs/m4-7-2-photograph-reading.md): the Inspection agent reads the
first association's latest round with a stand-in for the model, which
calls nothing and reads no picture: it knows the scene of every picture
the world's file names. A finding is proposed for each thing found, seven
on seven photographs; three photographs go to a person, two that are
covered and one that shows another home's number; eighty-eight are read
with nothing found; and code, with no model, proposes closing the six
violations whose condition is gone and that are not closed. Nothing is
carried out for the agent: each proposal waits for a person. The step
writes no report.
And after it the two commands of scripts/check_owner_emails.sh
(docs/specs/m4-2-1-owner-emails.md): the world's owners' emails are
written beside the world, which fails unless the file is the pinned one,
and each line is recorded: seventeen emails that owners and residents of
the made-up company are said to have written, each taken in as the system
actor, and, each as the staff member the world assigns the association
and never as the system actor, four replies, each a letter that cites one
section of the association's documents and no figure of an account, and
one email set aside as needing no reply. Twelve emails are left for a
person. Nothing is sent to anyone, no model is called, and neither step
posts into any books.
And after them one command that no script of `make check` runs
(docs/specs/m3-4-where-the-assessments-go.md): the second association,
whose fiscal year 2025 is closed, is given the world's budget for 2026, as
the system actor, so that one association has the budgets of two years
and an owner's page **Where the assessments go** has a change to show. It
posts nothing into any books, and no month of 2026 is closed. The
development database keeps one budget for each association that has one.
And after it the four commands that leave data in
scripts/check_more_kinds.sh
(docs/specs/m4-7-3-three-more-kinds.md): the world's second files are
written beside the world, which fails unless each is the pinned one, and
each line is recorded as the system actor: the standards of upkeep of
every association whose owners keep their lots, thirty-five documents,
with a rule line for weeds and one for the mailbox for each and one for
mildew for the twenty-five whose owners keep the outside walls, and for
the first association one more round, of 2025-05-12, with a drawn
photograph of each of fifty homes after its first hundred. The Inspection
agent then reads that round with a stand-in for the model, which knows
the scene of every picture the second file names: twelve findings are
proposed on eleven photographs, three of weeds, four of mildew, four of
the mailbox and one of the lawn; one photograph, which is covered, goes
to a person; thirty-eight are read with nothing found; and no closing is
proposed, since no home of the round has a violation. Nothing is carried
out for the agent, and the two loads and the reading are given the second
file by name: the steps of the first files load what they loaded.
And after them the command of scripts/check_owner_reply_drafts.sh
(docs/specs/m4-2-2-owner-reply-agent.md): the Owner reply agent drafts a
reply to the world's own owners' emails that are not finished, with a
stand-in for the model, which calls nothing: it knows what each email of
the world's file asks and what the world's answer key gives it. Of the
twelve emails the steps before it leave for a person, ten are drafted:
eight wait as a proposal for a person to finalize, the five questions on
a fact that the world did not reply to, the question on what is owed, the
question on a payment, and the email of the owner of two homes, whose
draft answers its fact and leaves what is owed open; and two need a
person, the broken light and the complaint, to which the agent drafts no
answer. The two emails from an address on no owner's record of a home are
passed over and stay new. Nothing is carried out for the agent, nothing is
sent to anyone, and the step writes no report.
And after it `seed_owner_questions`
(docs/specs/m4-3-homeowner-assistant.md): one owner of one home of the
first association is given a login and asks six questions in the portal,
which the homeowner assistant reads with a stand-in for the model. What is
owed, the last payment and the pets wait as proposals of the answer; the
roof is approved, and the question on the road replied to, by the manager
the world assigns; and the question on a key needs a person.
And after it `seed_architectural_requests`
(docs/specs/m4-8-architectural-request-agent.md): one owner of one home of
the third association is given a login and asks to replace the roof with
metal, and the owner of the step before it asks to add a pergola. The
Architectural request agent reads the documents for each with a stand-in,
which calls no model, and proposes the day to decide by. Both requests and
both proposed days wait for a person; nothing is recorded for the agent.
And after it `seed_onboarding`
(docs/specs/m5-1-association-onboarding.md): one association more, Quillmere
Commons, which is not the world's, with 82 homes, five documents and an
amendment, and no owner, no books and no manager. Its documents are not read:
whoever looks at the demo presses for that. Nothing waits by it.
And after it `seed_invoice_checks`
(docs/specs/a1-agent-track-record.md): three more emails of one vendor to
the first association, which the stand-in codes and which are picked for a
blind check. Each waits for a person to enter the bill before the agent's
answer is shown, and the third corrects its own amount, which the stand-in
does not see. No check is made.
A step is added after those that exist, and none is changed, moved or
renumbered, so that a database an earlier list loaded gains the rest at
its next load. The year is not the first association's: the invoice that
waits in the demo's inbox is dated in its March, and nothing posts into a
closed month.

`manage.py load_demo` runs the steps in this order. Run again on a database
that holds the demo they load nothing: every command of the loader, the
replays, the adoptions of the budgets, the opening and the closing of the
year, the making of the packet, the recording of the documents and of the
vendors' records, the setting of the staff's names, the recording of the
inspections and the taking in of the questionnaires is a replay, whatever
a visitor has recorded for a vendor, called a staff member, or found,
written or closed at a home since, and no picture is drawn again; and a
packet that has a delivery
or a ratification and a reconciliation that has a review, the demo's own
or a visitor's, are sent nothing more, and a questionnaire that has
a draft or an answer sheet is not drafted again, whatever a visitor has
done with it; and a month that has a draft of its report is left as it is,
as is one a visitor has made a packet of; and a month whose prepared steps
still wait is left as it is, as is one a visitor has closed, while a month
whose steps a visitor rejected is prepared again; and a photograph the
agent has read is not read again, whatever a visitor has approved,
rejected or marked since, and no photograph of a round a visitor started
is read, while a closing that has become possible since may be proposed;
and an owner's email is taken in again as a replay, a reply and a setting
aside the demo made are sent nothing more, and an email a visitor has
replied to or set aside, or whose reply cites a section a visitor's
amendment has replaced, is passed over and named in the step's report;
and the second association's budget for 2026 is looked for and, where one
stands, the demo's own or one a visitor adopted, nothing is sent; and the
standards, their rule lines, the round of May and its photographs are
replays, and a photograph of that round the agent has read is not read
again. Two rows of a visitor can stand in the way of the second files
before their steps first run, since a row of these tables is never
changed or deleted: a document of an association under the title of its
standards, and a round of the first association on the round's day. The
load then passes that line over, with the rule lines that cite the
document or the photographs of the round, says so and ends well, and the
agent reads no round a person started, though it stand on the round's
day. A refused call frees its key, so every later load sends that one
call again, is refused again and leaves one more refused entry in the
audit log: `load_demo` says in its last line how many lines were passed
over and how many calls were refused, and such a copy gains the part
that was passed over only when it is started afresh. And an owner's email
that has a draft is not drafted again, whatever a visitor has done with
its proposal, and neither is one a visitor has replied to or set aside;
an email a visitor took in, under a key of the world's or through the
form, is drafted by nobody; and where a visitor's amendment has replaced
the section a question's answer stood in, that question is left open for
a person.
No step calls a model: the invoice emails are coded by a stand-in, the
questionnaire and the two reports are drafted by one, the photographs are
read by one, the replies to the owners' emails are drafted by one, and
the close is prepared and the closings are proposed by code alone.

A host's disk is new on every deploy, and the first step removes the
loader's files in any case. The loader continues a load only from
id-map.json, and stops rather than guess when that file is gone and the
world's staff emails are in use. `find_company` is what stands between the
two: it asks the database which company the world's first staff member
belongs to and writes that one id for the loader to continue from, but only
when that company holds this very world's first stored command or holds no
association yet. The loader itself is not changed, and what it kept shut
stays shut.

Nothing here builds an actor: the company is counted and looked at with
`set_company`, as the loader sets it.
"""

import calendar
import json
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from django.db import connection, transaction

from actions.models import CommandResult
from audit.models import AuditEntry
from tenancy.context import set_company
from tenancy.models import Association
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.inspections import REPORT_FILE as INSPECTIONS_REPORT_FILE
from world.loader import (
    ID_MAP_FILE,
    LOAD_REPORT_FILE,
    Json,
    entity_steps,
    idempotency_key,
    read_id_map,
    read_world,
    write_json,
)
from world.owner_mail import REPORT_FILE as OWNER_EMAILS_REPORT_FILE
from world.replay import REPLAY_REPORT_FILE
from world.staff_names import REPORT_FILE as STAFF_NAMES_REPORT_FILE
from world.upkeep import (
    DOCUMENTS_2_FILE,
    DOCUMENTS_2_REPORT_FILE,
    INSPECTIONS_2_FILE,
    INSPECTIONS_2_REPORT_FILE,
)
from world.vendor_records import REPORT_FILE as VENDOR_RECORDS_REPORT_FILE

# Where the release job writes the world: inside the image, on a disk that
# is new each time.
DEFAULT_DIR = Path("/repo/var/world/seed-1-full")
SEED = "1"
SCALE = "full"
# The association with two closed months, the invoice that waits in the
# inbox and the board packet.
ASSOCIATION = "assoc-001"
# The association with a whole closed fiscal year, and the year.
YEAR_ASSOCIATION = "assoc-002"
YEAR = 2025
# The association whose first month waits at the close desk, and the
# month. No other step posts into its books.
CLOSE_ASSOCIATION = "assoc-003"
CLOSE_PERIOD = "2025-01"
CLOSE_THROUGH = "2025-01-31"


# Stands in a step's arguments for the folder the demo is written in.
FOLDER = "<folder>"


@dataclass(frozen=True)
class DemoStep:
    """One command of the demo, as `manage.py` would be given it."""

    command: str
    # The arguments after the command's name, with `FOLDER` for the folder.
    arguments: tuple[str, ...] = ("--dir", FOLDER)
    # The file the command adds a run to, or writes, that says how many
    # commands it executed; None when it writes none.
    report: str | None = None
    # Whether the command is given --expect-replay when load_demo is.
    takes_expect_replay: bool = False
    # Whether the command may pass a line of its file over, where a
    # visitor's row stands in its way, and says in its report how many
    # lines it passed over and how many of its calls were refused.
    may_pass_over: bool = False

    def command_line(self, folder: Path, expect_replay: bool) -> list[str]:
        """The arguments after the command's name, for `folder`."""
        arguments = [str(folder) if word == FOLDER else word for word in self.arguments]
        if expect_replay and self.takes_expect_replay:
            arguments.append("--expect-replay")
        return arguments


def _month(command: str, association: str, period: str) -> DemoStep:
    """A command that is given one association and one month."""
    return DemoStep(
        command, ("--dir", FOLDER, "--association", association, "--period", period)
    )


def _replay(association: str, through: str) -> DemoStep:
    return DemoStep(
        "replay_events",
        ("--dir", FOLDER, "--association", association, "--through", through),
        report=REPLAY_REPORT_FILE,
    )


def _budget(association: str, year: int) -> DemoStep:
    return DemoStep(
        "adopt_world_budget",
        ("--dir", FOLDER, "--association", association, "--year", str(year)),
        takes_expect_replay=True,
    )


def _year(association: str, year: int) -> tuple[DemoStep, ...]:
    """One association's whole fiscal year, which starts in January: each
    month replayed through its last day, reconciled and closed before the
    next, with the world's budget adopted once January is replayed, as the
    first association's two months are; then the next year's months opened
    and the year closed, which needs them open."""
    steps: list[DemoStep] = []
    for month in range(1, 13):
        period = f"{year:04d}-{month:02d}"
        last_day = calendar.monthrange(year, month)[1]
        steps.append(_replay(association, f"{period}-{last_day:02d}"))
        if month == 1:
            steps.append(_budget(association, year))
        steps.append(_month("reconcile_month", association, period))
        steps.append(_month("close_month", association, period))
    steps.append(
        DemoStep(
            "open_year",
            (
                "--dir",
                FOLDER,
                "--association",
                association,
                "--first-period",
                f"{year + 1:04d}-01",
            ),
        )
    )
    steps.append(
        DemoStep(
            "close_year",
            ("--dir", FOLDER, "--association", association, "--year", str(year)),
        )
    )
    return tuple(steps)


DEMO_STEPS: tuple[DemoStep, ...] = (
    # What the four scripts of `make check` leave. These are not changed,
    # moved or renumbered: a hosted copy has run them.
    DemoStep("generate_world", ("--seed", SEED, "--scale", SCALE, "--out", FOLDER)),
    DemoStep("load_world", report=LOAD_REPORT_FILE),
    _replay(ASSOCIATION, "2025-01-31"),
    _budget(ASSOCIATION, 2025),
    _month("reconcile_month", ASSOCIATION, "2025-01"),
    _month("close_month", ASSOCIATION, "2025-01"),
    _replay(ASSOCIATION, "2025-02-28"),
    _month("reconcile_month", ASSOCIATION, "2025-02"),
    _month("close_month", ASSOCIATION, "2025-02"),
    DemoStep("seed_invoice_inbox"),
    DemoStep("build_documents"),
    DemoStep("load_documents", report=DOCUMENTS_REPORT_FILE),
    # The whole fiscal year of a second association, closed.
    *_year(YEAR_ASSOCIATION, YEAR),
    # The board packet of the first association's February, which is
    # closed. Its March stays open, for the invoice that waits in the inbox.
    _month("make_packet", ASSOCIATION, "2025-02"),
    # Two lender questionnaires: the first association's is drafted by the
    # stand-in as of its February and waits for a person, and the second
    # one's is left new.
    DemoStep("seed_lender_questionnaires"),
    # Two drafted board reports, each by the stand-in, each with its
    # proposal of the month's packet waiting for a person: the first
    # association's January, which has no packet, and the last month of the
    # second association's closed year.
    _month("seed_board_report", ASSOCIATION, "2025-01"),
    _month("seed_board_report", YEAR_ASSOCIATION, f"{YEAR:04d}-12"),
    # A month that waits at the close desk: the first month of a third
    # association is replayed, its budget adopted and its two bank
    # statements taken in, with nothing matched, recorded or reconciled;
    # and the close agent prepares its close, seven steps that are each
    # proposed and wait for an accountant or an admin to approve.
    _replay(CLOSE_ASSOCIATION, CLOSE_THROUGH),
    _budget(CLOSE_ASSOCIATION, YEAR),
    _month("import_statements", CLOSE_ASSOCIATION, CLOSE_PERIOD),
    _month("seed_close_desk", CLOSE_ASSOCIATION, CLOSE_PERIOD),
    # What is on file for every vendor: a tax form, insurance certificates
    # and licenses, written beside the world, which fails unless the file
    # is the pinned one, and recorded line by line as the system actor.
    # Five vendors are not in good standing on 2026-12-15.
    DemoStep("build_vendor_records"),
    DemoStep("load_vendor_records", report=VENDOR_RECORDS_REPORT_FILE),
    # One lender questionnaire more, which came with a return-by day and a
    # lender's contact: for the second home of the second association,
    # from a second lender, taken in as the system actor and left new.
    # The two of the step above it are as they were.
    DemoStep("seed_lender_return_by"),
    # What the staff are called: a made-up name for each staff member of
    # the world but the read-only one, written beside the world, which
    # fails unless the file is the pinned one, and set name by name as the
    # system actor. A name a visitor has changed since is left as it is.
    DemoStep("build_staff_names"),
    DemoStep("load_staff_names", report=STAFF_NAMES_REPORT_FILE),
    # Who checked and what was sent, each as the manager the world assigns
    # the first association, after the staff are named: the packet of its
    # February, version 1, is recorded as given to the board and its
    # review as ratified, on the UTC day the packet was made; and the
    # reconciliation of its operating account for February is recorded as
    # reviewed, while the reserve account's is left with no review. A
    # record that is there, the demo's own or a visitor's, is sent nothing
    # more.
    _month("seed_packet_signoffs", ASSOCIATION, "2025-02"),
    _month("seed_reconciliation_review", ASSOCIATION, "2025-02"),
    # The inspections: a rule line of each kind for every association, and
    # two rounds of drawn photographs of the first association with what
    # the made-up company found, wrote and closed, written beside the
    # world, which fails unless the file is the pinned one, and recorded
    # line by line as the system actor. What a visitor has found, written
    # or closed since is left as it is, and no picture is drawn a second
    # time.
    DemoStep("build_inspections"),
    DemoStep("load_inspections", report=INSPECTIONS_REPORT_FILE),
    # The agent that reads the photographs: the first association's latest
    # round is read with a stand-in for the model, which knows the scene
    # of every picture the world's file names, and closings are then
    # proposed by code alone. Seven findings and six closings are
    # proposed and wait for a person, and three photographs go to one;
    # nothing is carried out for the agent. A photograph that has a
    # reading is not read again, whatever a visitor has approved, rejected
    # or marked since. It writes no report.
    DemoStep(
        "seed_photograph_readings", ("--dir", FOLDER, "--association", ASSOCIATION)
    ),
    # The owners' emails: seventeen emails that owners and residents of
    # the made-up company are said to have written, four replies of the
    # company, each a letter that cites one section of the association's
    # documents, and the one email it set aside, written beside the world,
    # which fails unless the file is the pinned one, and recorded line by
    # line: an email as the system actor, and a reply and the setting
    # aside as the staff member the world assigns the association. Twelve
    # emails are left for a person. At a later load an email is a replay
    # and a reply and the setting aside are sent nothing more; an email a
    # visitor has replied to or set aside since is left as it is, and so
    # is one whose reply cites a section a visitor's amendment has
    # replaced: the report names each such line as passed over.
    DemoStep("build_owner_emails"),
    DemoStep("load_owner_emails", report=OWNER_EMAILS_REPORT_FILE),
    # A second budget: the world's budget for the year after the closed
    # one, for the association whose year is closed, adopted as the system
    # actor, so that one association has two years to set side by side on
    # the owner's page **Where the assessments go**. The step takes the
    # folder alone: the association and the year are `YEAR_ASSOCIATION`
    # and the year after `YEAR`. Where that association has a budget of
    # that year, the demo's own or one a visitor adopted, it sends
    # nothing. It writes no report.
    DemoStep("seed_second_budget"),
    # Three more kinds: the world's second files, written beside the
    # world, which fails unless each is the pinned one, and recorded line
    # by line as the system actor: the standards of upkeep of every
    # association whose owners keep their lots, a rule line for weeds,
    # for mildew and for the mailbox for each section they hold, and one
    # more round of the first association, of its homes after the first
    # hundred, with a drawn photograph of each. The two loads are those of
    # the first files, given the second file by name, and each writes a
    # report of its own. A line whose place a visitor's row has taken, a
    # document under the standards' title or a round on the round's day,
    # is passed over with what rests on it, and the report says so.
    DemoStep("build_upkeep"),
    DemoStep(
        "load_documents",
        ("--dir", FOLDER, "--file", DOCUMENTS_2_FILE),
        report=DOCUMENTS_2_REPORT_FILE,
        may_pass_over=True,
    ),
    DemoStep(
        "load_inspections",
        ("--dir", FOLDER, "--file", INSPECTIONS_2_FILE),
        report=INSPECTIONS_2_REPORT_FILE,
        may_pass_over=True,
    ),
    # The agent reads that round, and no other: the round the load of the
    # second file recorded, found by its id in that load's report, with a
    # stand-in for the model that knows the scene of every picture the
    # second file names. Twelve findings are proposed and wait for a
    # person, and one photograph goes to one; no closing is proposed,
    # since no home of the round has a violation. Where the load passed
    # the round over it reads nothing and says so. A photograph that has
    # a reading is not read again. It writes no report.
    DemoStep(
        "seed_photograph_readings",
        (
            "--dir",
            FOLDER,
            "--association",
            ASSOCIATION,
            "--file",
            INSPECTIONS_2_FILE,
        ),
    ),
    # The agent that drafts replies to owners' emails: the world's own
    # emails that are not finished are drafted with a stand-in for the
    # model, which knows what each email of the world's file asks and what
    # the world's answer key gives it. Eight drafts wait as a proposal for
    # a person to finalize, two emails need a person, and the two from an
    # address on no owner's record of a home are passed over and stay
    # new; nothing is carried out for the agent. An email that is
    # finished or has a draft is not drafted again, whatever a visitor
    # has done since, and an email a visitor took in is drafted by
    # nobody. It takes the folder alone and writes no report.
    DemoStep("seed_owner_reply_drafts"),
    # Six questions of one owner of the first association, asked in the
    # portal and read by the homeowner assistant with a stand-in, which
    # calls nothing: three answers wait as proposals, one is approved and
    # one question replied to by the manager the world assigns, and one
    # needs a person. The owner is given a login where they have none, with
    # a random password that is printed nowhere. A part whose row is there
    # is not done again, whatever a visitor has done since, and where the
    # login is shut or a call is refused the step says so and ends well. It
    # takes the folder alone and writes no report.
    DemoStep("seed_owner_questions"),
    # Two requests to change the outside of a home, sent in the portal: a
    # metal roof by an owner of the third association, whose documents say
    # that a request nobody answers in time is approved, and a pergola by
    # the owner of the step above, whose documents say that it is denied.
    # A stand-in reads the documents for each and proposes the day to
    # decide by: two requests and two proposed days wait for a person. The
    # first owner is given a login where they have none, as the step above
    # gives one. A request that was sent is not sent again and one that was
    # read is not read again, whatever a visitor has done since, and where a
    # login is shut or a call is refused the step says so and ends well. It
    # takes the folder alone and writes no report.
    DemoStep("seed_architectural_requests"),
    # One association more, Quillmere Commons, with its homes and its
    # documents, as the system, for the rule sheet: nothing of it is read,
    # so nothing waits. Every call has the same key each time, whatever a
    # visitor has recorded since, and where a visitor has used the name the
    # step says so and ends well. It takes the folder alone and writes no
    # report.
    DemoStep("seed_onboarding"),
    # A reserve plan of the association whose year is closed, from the last
    # month of that year: the roof done in 2029, with the costs of its
    # reserve study, and a raise, a special assessment and waiting beside
    # it (docs/specs/f1-reserve-fund-planner.md). It is saved as the staff
    # member the world assigns the association, and posts nothing. Where the
    # association has a plan, the demo's own or a visitor's, the step sends
    # nothing, and where the call is refused it says so and ends well. It
    # takes the folder alone and writes no report.
    DemoStep("seed_reserve_plan"),
    # Three emails of one vendor to the first association, coded by the
    # stand-in, which calls nothing, and picked for a blind check: three
    # proposals whose answer is hidden until a person has entered the bill.
    # The third corrects its own amount and is read at the first figure. An
    # email that was taken in is not taken in again and one that has a
    # coding is not coded again, whatever a visitor has done since. It takes
    # the folder alone and writes no report.
    DemoStep("seed_invoice_checks"),
)
# The step the company is found before: the loader's.
LOADER_COMMAND = "load_world"


class DemoError(Exception):
    """The demo cannot be loaded, for a reason the caller prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def find_company(folder: Path) -> UUID | None:
    """Write id-map.json with the id of the company this world was loaded
    into, when `folder` holds no such file and the database holds such a
    company. Returns that id, or None when nothing was written: a file was
    there already, or no active staff member has the world's first email,
    and the loader's run is then a first load.

    Raises DemoError when that email belongs to a company that holds
    something else, such as the world of another scale, whose staff have
    the same emails. Nothing is written then.
    """
    if (folder / ID_MAP_FILE).exists():
        return None
    world = read_world(folder)
    # Written as the loader writes it.
    email = str(world["staff"][0]["email"]).strip().lower()
    # Through the function sign-in uses: no company is set yet, and the app
    # role sees no staff member without one.
    with connection.cursor() as cursor:
        cursor.execute("SELECT company_id FROM staff_lookup(%s)", [email])
        row = cursor.fetchone()
    if row is None:
        return None
    company_id: UUID = row[0]
    steps = entity_steps(world)
    with transaction.atomic():
        set_company(company_id)
        # This world was loaded here, in whole or in part.
        loaded_here = (
            bool(steps)
            and CommandResult.objects.filter(
                company_id=company_id, idempotency_key=idempotency_key(world, steps[0])
            ).exists()
        )
        # A load died before its first command.
        empty = not Association.objects.filter(company_id=company_id).exists()
    if not loaded_here and not empty:
        raise DemoError(
            f"the staff email {email} belongs to a company that holds "
            "something other than this world: it has an association, and no "
            f"stored result of the first command of seed {world['seed']} at "
            f"scale {world['scale']}; nothing was loaded"
        )
    write_json(folder / ID_MAP_FILE, {"company": str(company_id)})
    return company_id


def audit_entry_count(folder: Path) -> int:
    """The audit entries of the company id-map.json in `folder` names, as
    the app role sees them through the fence; 0 when there is no such
    file. A replayed command writes none, so over a run in which no command
    was refused the count grows by the commands the run executed and the
    staff members it made."""
    id_map = read_id_map(folder)
    if id_map is None:
        return 0
    company_id = UUID(id_map["company"])
    with transaction.atomic():
        set_company(company_id)
        return AuditEntry.objects.filter(company_id=company_id).count()


def _read_report(folder: Path, report: str) -> list[Json] | Json | None:
    """A report file of `folder` as its command wrote it: the list of runs
    of load-report.json or replay-report.json, or the one object of
    documents-report.json. None when there is no such file. Raises
    DemoError when the file is neither."""
    path = folder / report
    if not path.exists():
        return None
    try:
        content = json.loads(path.read_bytes())
    except ValueError as exc:
        raise DemoError(f"{path} does not parse: {exc}") from exc
    if isinstance(content, dict):
        return content
    if isinstance(content, list) and all(isinstance(run, dict) for run in content):
        return content
    raise DemoError(f"{path} does not parse: it holds something other than runs")


def runs_recorded(folder: Path, report: str) -> int:
    """How many runs a report that is a list holds; 0 for one that is
    missing, and for one that is a single object, which its command
    writes anew each time."""
    content = _read_report(folder, report)
    return len(content) if isinstance(content, list) else 0


def run_recorded(folder: Path, report: str, runs_before: int) -> Json:
    """What the step that has just run wrote in its report: the one run it
    added to a list that held `runs_before`, or the single object. Raises
    DemoError when it wrote none, so that an older run is never read for
    it."""
    content = _read_report(folder, report)
    path = folder / report
    if content is None:
        raise DemoError(f"{path} was not written")
    if isinstance(content, dict):
        return content
    if len(content) != runs_before + 1:
        raise DemoError(
            f"{path} holds {len(content)} runs where {runs_before + 1} were "
            "expected: the step did not add exactly one"
        )
    return content[-1]


def commands_executed(run: Json) -> int | None:
    """How many commands a run says it executed, or None when it does not
    say."""
    executed = run.get("commands_executed")
    return executed if isinstance(executed, int) else None


def passed_over(folder: Path, report: str) -> tuple[int, int]:
    """What the report of a load of one of the world's second files says
    it passed over: how many lines, and how many of its calls were
    refused. A line that rests on one that was refused is passed over and
    not sent, so the lines can be more than the calls; each refused call
    left one audit entry. Neither where the file is missing or says
    neither: a report says both whenever its load ended well."""
    content = _read_report(folder, report)
    if not isinstance(content, dict):
        return 0, 0
    lines = content.get("lines_passed_over")
    refused = content.get("commands_refused")
    return (
        lines if isinstance(lines, int) else 0,
        refused if isinstance(refused, int) else 0,
    )

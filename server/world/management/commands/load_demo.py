"""manage.py load_demo: load the demo a hosted copy shows, or find it
loaded (docs/specs/h1-demo-hosting.md,
docs/specs/h2-demo-year-and-packet.md; then the step of
docs/specs/m4-6-lender-questionnaire.md, the two of
docs/specs/m4-4-board-report-agent.md, the four of
docs/specs/m4-5-1-close-desk.md, the two of
docs/specs/v2-vendor-records.md, which write and record what is on file
for every vendor, the one of docs/specs/w1-when-it-is-due.md, which takes
in one lender questionnaire with a return-by day and a lender's contact,
the two of docs/specs/n1-names-and-records.md, which write and set the
names of the staff, the two of
docs/specs/r1-who-checked-and-what-was-sent.md, which record that the
demo's board packet was given to the board and its review ratified, and
that one reconciliation was reviewed, the two of
docs/specs/m4-7-1-inspections.md, which write and record the world's
inspections: a rule line of each kind for every association, and two
rounds of drawn photographs of assoc-001 with their findings, notices and
closings, the one of docs/specs/m4-7-2-photograph-reading.md, which
has the Inspection agent read the latest of those rounds with a stand-in
for the model and then propose closings, each for a person to decide,
and the two of docs/specs/m4-2-1-owner-emails.md, which write and record
the world's owners' emails: seventeen emails, four of them replied to by
the staff member the world assigns, each with a letter that cites a
section, one set aside, and twelve left for a person, and the one of
docs/specs/m3-4-where-the-assessments-go.md, which adopts the world's
budget for 2026 for assoc-002, whose year 2025 is closed, so that one
association has the budgets of two years, and the four of
docs/specs/m4-7-3-three-more-kinds.md, which write and record the world's
second files: the standards of upkeep of every association whose owners
keep their lots, with a rule line for weeds, for mildew and for
mailboxes, and one more round of drawn photographs of assoc-001, of fifty
homes after its first hundred, and then have the Inspection agent read
that round with a stand-in for the model, each finding it proposes
waiting for a person, and the one of
docs/specs/m4-2-2-owner-reply-agent.md, which has the Owner reply agent
draft a reply to the world's own owners' emails that are not finished,
with a stand-in for the model that knows what each email asks: eight
drafts wait as a proposal for a person to finalize, two emails need a
person, and two are passed over, since code can place their sender in no
association, the one of docs/specs/m4-3-homeowner-assistant.md, in which
one owner of assoc-001 asks six questions in the portal, the one of
docs/specs/m4-8-architectural-request-agent.md, in which that owner and one
of assoc-003 each ask to change their home, and a stand-in reads what the
documents say of it and proposes the day to decide by, the one of
docs/specs/m5-1-association-onboarding.md, which adds one association more
with its homes and its documents, and reads none of them, the one of
docs/specs/f1-reserve-fund-planner.md, which saves one reserve plan for
assoc-002 as the staff member the world assigns it, and the one of
docs/specs/a1-agent-track-record.md, in which the stand-in reads three more
emails whose bills wait for a blind check).

It runs the commands of `world.demo.DEMO_STEPS` in order, in its own
process, and stops at the first that fails. Before the loader's step it
finds the company this world was loaded into, since a host's disk is new
on every deploy (`world.demo.find_company`), and it counts the audit
entries of its company before that step and after the last. Where a load
of one of the world's second files passed a line over, since a visitor's
row stands in its way, the call that was refused left an audit entry: the
last line then says, after the count, how many lines were passed over and
how many calls were refused, so that the count is not read as commands
carried out. How many steps there are is the length of that list and is
written nowhere else.
`--steps N` runs the first N and no more: it is how a test and a person
load what an earlier list loaded. `--steps 61` loads what the demo held
before it gained its questionnaire with a return-by day, `--steps 62`
what it held before it gained its staff's names, `--steps 64` what it
held before it gained its records of who checked and what was sent,
`--steps 66` what it held before it gained its inspections,
`--steps 68` what it held before the Inspection agent read a round of
them, `--steps 69` what it held before it gained its owners' emails,
`--steps 71` what it held before it gained its second budget,
`--steps 72` what it held before it gained its three more kinds,
`--steps 76` what it held before the Owner reply agent drafted replies to
its owners' emails, `--steps 77` what it held before an owner asked
questions in the portal, `--steps 78` what it held before an owner
asked to change their home, `--steps 79` what it held before it gained
an association whose documents nobody has read, `--steps 80` what it
held before it gained its reserve plan, and `--steps 81` what it held
before its three bills to check.
"""

from argparse import ArgumentParser
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from world.demo import (
    DEFAULT_DIR,
    DEMO_STEPS,
    LOADER_COMMAND,
    audit_entry_count,
    commands_executed,
    find_company,
    passed_over,
    run_recorded,
    runs_recorded,
)
from world.management.commands.wait_for_migrations import one_line

# What is done between two steps, as a failure's line names it.
FIND_COMPANY = "find company"
COUNT_ENTRIES = "count audit entries"
READ_PASSED_OVER = "read the lines passed over"


class Command(BaseCommand):
    help = (
        "Write the made-up company for seed 1 at full scale into a folder "
        "and load it as the four scripts of `make check` leave it: the "
        "world, January and February 2025 of assoc-001 replayed, "
        "reconciled and closed with the budget for 2025 adopted, three "
        "invoice emails coded by the stand-in, and every association's "
        "governing documents. Then the whole fiscal year 2025 of "
        "assoc-002, each month replayed, reconciled and closed, the months "
        "of 2026 opened and the year closed; and the board packet of "
        "February 2025 of assoc-001. Then two lender questionnaires, the "
        "one of assoc-001 drafted by the stand-in and the one of assoc-002 "
        "left new. Then two drafted board reports, of January 2025 of "
        "assoc-001 and of December 2025 of assoc-002, each by the stand-in "
        "and waiting for a person. Then January 2025 of assoc-003 replayed "
        "with its budget adopted and its two bank statements taken in, and "
        "its close prepared: seven steps, each proposed, that wait at the "
        "close desk. Then what is on file for every vendor, a tax form, "
        "insurance certificates and licenses, written beside the world and "
        "recorded as the system actor. Then one lender questionnaire more, "
        "for the second unit of assoc-002, with a return-by day and a "
        "made-up contact, left new. Then the names of the staff, a "
        "made-up name for each staff member but the read-only one, written "
        "beside the world and set as the system actor. Then, as the "
        "manager the world assigns assoc-001, the record that the board "
        "packet of February 2025 of assoc-001, version 1, was given to "
        "the board, by email, and that its review was ratified, and the "
        "record that the reconciliation of that month's operating account "
        "was reviewed. Then the world's inspections, written beside the "
        "world and recorded as the system actor: a rule line of each kind "
        "for every association, and two rounds of a hundred drawn "
        "photographs of assoc-001 with sixteen findings, fifteen notices "
        "and two closings. Then what the Inspection agent makes of the "
        "later of those rounds, read with a stand-in for the model: seven "
        "findings proposed, three photographs handed to a person, and six "
        "closings proposed by code alone, each waiting for a person, with "
        "nothing carried out for the agent. Then the world's owners' "
        "emails, written beside the world and recorded: seventeen emails "
        "taken in as the system actor, four of them replied to and one set "
        "aside, each as the staff member the world assigns the "
        "association, and twelve left for a person. Then the world's "
        "budget for 2026 for assoc-002, adopted as the system actor, so "
        "that one association has the budgets of two years. Then the "
        "world's second files, written beside the world and recorded as "
        "the system actor: the standards of upkeep of every association "
        "whose owners keep their lots, a rule line for weeds, for mildew "
        "and for the mailbox for each section they hold, and one more "
        "round of assoc-001, of 2025-05-12, with fifty drawn photographs "
        "of its homes after the first hundred; and what the Inspection "
        "agent makes of that round, read with a stand-in for the model: "
        "twelve findings proposed and one photograph handed to a person, "
        "each waiting, with nothing carried out for the agent. Then what "
        "the Owner reply agent makes of the world's own owners' emails "
        "that are not finished, drafted with a stand-in for the model that "
        "knows what each email of the world's file asks: eight drafts that "
        "wait as a proposal for a person to finalize, two emails that need "
        "a person and two that are passed over, with nothing carried out "
        "for the agent. Then six questions one owner of assoc-001 asks in "
        "the portal, read by the homeowner assistant's stand-in, and two "
        "requests to change a home, one of an owner of assoc-003 and one of "
        "that owner of assoc-001, each read by the Architectural request "
        "agent's stand-in, whose proposed day waits for a person. Then one "
        "association more, with 82 homes, five documents and an amendment, "
        "none of them read. Then one "
        "reserve plan of assoc-002 from December 2025, with its roof done "
        "in 2029, saved as the staff member the world assigns it. And "
        "three more invoice emails, read by the stand-in, whose bills "
        "wait for a person to check them blind. On a "
        "database "
        "that holds the demo it loads nothing, and leaves a name a visitor "
        "has changed and a record a visitor has made as they are, and "
        "reads no photograph a second time, and sends nothing for an "
        "owner's email a visitor has replied to or set aside, nor for a "
        "budget of 2026 that assoc-002 holds, the demo's own or one a "
        "visitor adopted, and drafts no reply a second time, nor one to "
        "an email a visitor finished or took in, and saves no reserve plan "
        "where assoc-002 has one. Where a visitor recorded a "
        "document under the "
        "title of an association's standards, or started a round of "
        "assoc-001 for 2025-05-12, before the second files were first "
        "loaded, that line is passed over with what rests on it, its call "
        "is sent again at every load and refused again, and the agent "
        "reads no round a person started. Exits 1 at "
        "the first step that fails, with one "
        "line that names the step and the error. Prints how many audit "
        "entries its company gained and, where a line of the second files "
        "was passed over, how many lines were and how many calls were "
        "refused: the count holds an entry for each refused call. "
        "--steps N runs the first N steps and "
        "no more: --steps 61 loads what the demo held before it gained its "
        "questionnaire with a return-by day, --steps 62 what it held "
        "before it gained its staff's names, --steps 64 what it held "
        "before it gained its records of who checked and what was sent, "
        "--steps 66 what it held before it gained its inspections, "
        "--steps 68 what it held before the Inspection agent read a round "
        "of them, --steps 69 what it held before it gained its owners' "
        "emails, --steps 71 what it held before it gained its second "
        "budget, --steps 72 what it held before it gained its three "
        "more kinds, --steps 76 what it held before the Owner reply "
        "agent drafted replies to its owners' emails, --steps 77 what it "
        "held before an owner asked questions in the portal, --steps 78 "
        "what it held before an owner asked to change their home, --steps "
        "79 what it held before it gained an association whose documents "
        "nobody has read, --steps 80 what it held before it gained its "
        "reserve plan, and --steps 81 what it held before its three bills "
        "to check. "
        "--expect-replay also exits 1 "
        "unless the loader, the replays, the adoptions of the budgets for "
        "2025, the documents, the vendors' records, the staff's names, the "
        "inspections, the owners' emails and the two loads of the second "
        "files executed "
        "no command; a call that was refused is no command executed; the "
        "step of the second budget is not held by it, and "
        "adopts only where assoc-002 holds no budget of 2026. "
        "--expect-entries N also exits 1 unless the company "
        "gained exactly N audit entries, the entries of refused calls "
        "among them."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
        parser.add_argument("--steps", type=int, default=None)
        parser.add_argument("--expect-replay", action="store_true")
        parser.add_argument("--expect-entries", type=int, default=None)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        expect_replay: bool = options["expect_replay"]
        expect_entries: int | None = options["expect_entries"]
        # How many steps the demo has: the length of the list.
        total = len(DEMO_STEPS)
        first: int | None = options["steps"]
        if first is not None and not 1 <= first <= total:
            raise CommandError(
                f"load_demo: --steps {first}: the demo has {total} steps, and "
                f"the number must be from 1 to {total}; nothing was run"
            )
        steps = DEMO_STEPS if first is None else DEMO_STEPS[:first]
        entries_before = 0
        # Whether the loader's step was reached: before it no company is
        # found, and none is counted.
        found = False
        # What each step that writes a report said it executed.
        executed: list[tuple[str, int | None]] = []

        for number, step in enumerate(steps, start=1):
            if step.command == LOADER_COMMAND:
                # Between the generator's step, which removes the loader's
                # files, and the loader's: the company, and its entries
                # before anything is loaded.
                with self._guarded(FIND_COMPANY):
                    company_id = find_company(folder)
                if company_id is not None:
                    self._say(
                        f"this world's company is in the database, as "
                        f"{company_id}: the load continues there"
                    )
                with self._guarded(COUNT_ENTRIES):
                    entries_before = audit_entry_count(folder)
                found = True
            name = f"step {number} ({step.command})"
            arguments = step.command_line(folder, expect_replay)
            self._say(f"{name} of {total}: {' '.join(arguments)}")
            # A step's report is read only when it must say that nothing
            # was executed.
            report = step.report if expect_replay else None
            with self._guarded(name):
                runs_before = 0 if report is None else runs_recorded(folder, report)
                self._run(step.command, arguments)
                if report is not None:
                    run = run_recorded(folder, report, runs_before)
                    executed.append((step.command, commands_executed(run)))

        # Every step asked for has run: the difference is the commands
        # this run executed and the staff members it made, and one entry
        # for each call a load of a second file was refused, where a
        # visitor's row stands in the way of a line. A run that stopped
        # before the loader's step loaded nothing into any company.
        gained = 0
        if found:
            with self._guarded(COUNT_ENTRIES):
                gained = audit_entry_count(folder) - entries_before
        # What the loads of the second files that ran passed over, as
        # each says in the report it wrote in this run: the step before
        # them removes the reports of an earlier one.
        lines_over = calls_refused = 0
        with self._guarded(READ_PASSED_OVER):
            for step in steps:
                if step.may_pass_over and step.report is not None:
                    lines, refused = passed_over(folder, step.report)
                    lines_over += lines
                    calls_refused += refused
        ran = (
            f"all {total} steps ran"
            if first is None
            else f"the first {first} of {total} steps ran"
        )
        said = f"{ran}; the company gained {gained} audit entries"
        if lines_over:
            # The count is then no count of commands carried out, and a
            # person who reads it must know.
            said += (
                f"; {lines_over} lines of the world's second files were "
                "passed over, since a visitor's row stands in their way, "
                f"and {calls_refused} calls were refused: the count holds "
                "an entry for each refused call"
            )
        self._say(said)

        # Each flag holds by itself, and both when both are given.
        failures = []
        loaded = [
            f"{command} executed "
            f"{'a number it does not say' if count is None else count} commands"
            for command, count in executed
            if count != 0
        ]
        if loaded:
            failures.append(f"--expect-replay: {', '.join(loaded)}")
        if expect_entries is not None and gained != expect_entries:
            failures.append(
                f"--expect-entries {expect_entries}: the company gained "
                f"{gained} audit entries"
            )
        if failures:
            raise CommandError(f"load_demo: {'; '.join(failures)}")

    def _say(self, text: str) -> None:
        self.stdout.write(f"load_demo: {text}")
        self.stdout.flush()

    def _run(self, command: str, arguments: list[str]) -> None:
        """Run one command of the demo, as `manage.py` would. One that
        exits with 0 has ended well. It prints where this one prints:
        handing it this command's own output would end each of its lines
        twice."""
        try:
            call_command(command, *arguments)
        except SystemExit as stopped:
            if stopped.code not in (0, None):
                raise

    @contextmanager
    def _guarded(self, name: str) -> Iterator[None]:
        """A step, or what is done between two. It fails when it raises an
        exception of any kind, a database's error as much as a
        CommandError, or exits with a code other than 0: load_demo then
        exits 1 with one line that names it and the error, and no later
        step is run."""
        try:
            yield
        except SystemExit as stopped:
            raise CommandError(
                f"load_demo: {name} failed: it exited with {stopped.code!r}"
            ) from stopped
        except Exception as error:
            raise CommandError(
                f"load_demo: {name} failed: {type(error).__name__}: {one_line(error)}"
            ) from error

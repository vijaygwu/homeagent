"""manage.py read_inspection_photographs: have the Inspection agent read a
company's photographs that nobody has read, and then propose closings."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from agents.files import agent_files
from agents.inspection import (
    PASSED_OVER_WORDS,
    ClosingProposed,
    Read,
    photographs_to_read,
    propose_closings,
    read_photographs,
)
from agents.inspection_model import (
    CURRENT_INSPECTION_PROMPT,
    build_inspection_model,
    largest_call_micro,
    money_problem,
)
from agents.inspection_record import append_rounds, write_inspection_document
from agents.invoice import RunStopped
from agents.management.commands.seed_photograph_readings import stand_in_knowing
from agents.model import ModelError, is_live
from agents.prices import UnknownPrice, dollars_to_micro
from agents.record import RecordError
from agents.spend import SpendError, SpendGuard
from inspections.models import NEEDS_PERSON, NOTHING_FOUND, PROPOSED
from world.inspections import INSPECTIONS_FILE, InspectionsError, read_lines
from world.upkeep import INSPECTIONS_2_FILE

Json = dict[str, Any]


def read_line(read: Read) -> str:
    """One photograph of a run, as the command prints it: what became of
    it."""
    name = read.photograph_id
    if read.state == "passed_over":
        why = PASSED_OVER_WORDS.get(str(read.why), str(read.why))
        return f"{name}: passed over: {why}"
    if read.state == "left":
        return f"{name}: left with no reading ({read.why})"
    if read.outcome == NOTHING_FOUND:
        return f"{name}: read, nothing found"
    if read.outcome == PROPOSED:
        proposals = ", ".join(str(proposal) for proposal in read.proposal_ids)
        return (
            f"{name}: read, {_counted(len(read.proposal_ids), 'finding')} "
            f"proposed: {proposals}"
        )
    kept = (
        f"; {_counted(len(read.proposal_ids), 'finding')} proposed before it"
        if read.proposal_ids
        else ""
    )
    return f"{name}: needs a person ({read.disposition}): {read.reason}{kept}"


def closing_line(closing: ClosingProposed) -> str:
    """One closing a run proposed, as the command prints it."""
    return (
        f"violation {closing.violation_id}: closing proposed from photograph "
        f"{closing.photograph_id}, proposal {closing.proposal_id}"
    )


def _counted(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def lines_of_the_world(folder: Path) -> list[list[Json]]:
    """The lines of each file of inspections a world's folder holds:
    those of inspections.jsonl, which must be there, and those of
    inspections-2.jsonl where the folder holds one. Raises
    InspectionsError where the first is missing or either does not
    parse."""
    files = [read_lines(folder / INSPECTIONS_FILE, "build_inspections")]
    second = folder / INSPECTIONS_2_FILE
    if second.exists():
        files.append(read_lines(second, "build_upkeep"))
    return files


def _by(names: list[str]) -> str:
    """Names with how often each stands, in the order they were first met:
    ` (declined 2, wrong_number 1)`, or nothing for none."""
    counts: dict[str, int] = {}
    for name in names:
        counts[name] = counts.get(name, 0) + 1
    if not counts:
        return ""
    return " (" + ", ".join(f"{name} {count}" for name, count in counts.items()) + ")"


def read_totals(done: list[Read]) -> str:
    """The totals of the photographs of a run: by how each ended, those
    handed to a person by disposition and those passed over by reason."""
    nothing = sum(1 for read in done if read.outcome == NOTHING_FOUND)
    proposed = [read for read in done if read.outcome == PROPOSED]
    handed = [read for read in done if read.outcome == NEEDS_PERSON]
    passed = [read for read in done if read.state == "passed_over"]
    left = sum(1 for read in done if read.state == "left")
    findings = sum(len(read.proposal_ids) for read in done)
    return (
        f"{_counted(len(done), 'photograph')}: {nothing} read with nothing "
        f"found, {len(proposed)} read with {_counted(findings, 'finding')} "
        f"proposed in all, {len(handed)} handed to a person"
        f"{_by([str(read.disposition) for read in handed])}, {len(passed)} "
        f"passed over{_by([str(read.why) for read in passed])}, {left} left "
        "with no reading"
    )


def closing_totals(done: list[ClosingProposed]) -> str:
    """The totals of the violations a run took up: the closings proposed,
    and those passed over by what did not hold."""
    proposed = sum(1 for closing in done if closing.state == "proposed")
    passed = [closing for closing in done if closing.state != "proposed"]
    return (
        f"{_counted(len(done), 'violation')} not closed: "
        f"{_counted(proposed, 'closing')} proposed, {len(passed)} passed over"
        f"{_by([str(closing.why) for closing in passed])}"
    )


class Command(BaseCommand):
    help = (
        "Have the Inspection agent read one company's photographs that are "
        "not withdrawn and have no reading, no look and no finding: those "
        "of the round --round names, or, with no round named, of the latest "
        "round of each association, by the home's label, one model call "
        "each; and then propose closing each violation that the readings of "
        "a later round show put right, which calls no model. Prints one "
        "line for each photograph and for each closing proposed, and the "
        "totals. --limit counts the photographs. The agent proposes and no "
        "more: a person approves or rejects each finding and each closing. "
        "The model is the setting INSPECTION_AGENT_MODEL unless --model "
        "names another. `stand-in` calls nothing and is handed no picture "
        "here, so with it every photograph goes to a person as one the "
        "stand-in does not know: the stand-in knows only the world's own "
        "pictures, which `seed_photograph_readings` hands it. --dir names "
        "the folder of a loaded world and is taken with `stand-in` alone: "
        "the stand-in is then handed the pictures that inspections.jsonl "
        "in that folder names, and those of inspections-2.jsonl where the "
        "folder holds one, and reads a photograph of the world as "
        "`seed_photograph_readings` does. The files are read only where a "
        "photograph is to be read. With a real "
        "model the command needs --max-usd, the most this one run may "
        "reserve: a call that failed keeps its reservation as spent, so "
        "without it a provider's outage could use up what is left under "
        "the guard. It takes the spend guard's lock, refuses to start "
        "unless one call of the largest size fits under --max-usd and "
        "under what is left of nine tenths of the limit for everything, "
        "and before its first request appends a `rounds` line to "
        "docs/evals/inspection-agent-runs.jsonl. The stand-in needs no "
        "--max-usd. Exits 1 when the run stops before its end, as it does "
        "at the run's limit."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--company", type=UUID, required=True)
        parser.add_argument("--round", type=UUID)
        parser.add_argument("--limit", type=int)
        parser.add_argument("--model", default=settings.INSPECTION_AGENT_MODEL)
        parser.add_argument("--max-usd")
        parser.add_argument("--dir", type=Path)

    def handle(self, *args: Any, **options: Any) -> None:
        company_id: UUID = options["company"]
        model_id: str = options["model"]
        limit = options["limit"]
        if limit is not None and limit < 1:
            raise CommandError("--limit must be at least 1")
        # A world's folder is for the stand-in, which is handed its
        # pictures: a model that is called reads a picture itself.
        folder: Path | None = options["dir"]
        if folder is not None and is_live(model_id):
            raise CommandError(
                f"--dir is taken with --model stand-in alone, and not with the "
                f"model {model_id}: it names the folder of a world whose "
                "pictures the stand-in is handed"
            )
        # The run's own limit, before anything is looked for: a model that
        # is called is given one, and an amount that is none is refused
        # whichever model was asked for.
        max_micro: int | None = None
        if options["max_usd"] is not None:
            try:
                max_micro = dollars_to_micro(options["max_usd"])
            except ValueError as exc:
                raise CommandError(f"--max-usd: {exc}") from None
        if is_live(model_id) and max_micro is None:
            raise CommandError(
                f"--max-usd is needed with the model {model_id}: it is the most "
                "this one run may reserve, and no call is made without it"
            )
        guard = None
        try:
            photograph_ids = photographs_to_read(company_id, options["round"], limit)
            done: list[Read] = []
            if not photograph_ids:
                self.stdout.write("no photograph to read")
            else:
                if max_micro is not None and is_live(model_id):
                    files = agent_files()
                    guard = SpendGuard(files.spend, run_max_micro=max_micro)
                    # The lock, then the ledger, then the model, then the
                    # money; and only then the line that says money is
                    # about to be spent.
                    guard.lock()
                    ledger = guard.ready()
                    model = build_inspection_model(model_id, guard)
                    problem = money_problem(
                        guard=guard,
                        ledger=ledger,
                        max_micro=max_micro,
                        needed_micro=largest_call_micro(model_id),
                        what="one call of the largest size",
                    )
                    if problem is not None:
                        raise CommandError(problem)
                    append_rounds(
                        files.inspection_runs_record,
                        at=guard.clock().isoformat(),
                        model=model_id,
                        prompt_version=CURRENT_INSPECTION_PROMPT.version,
                    )
                    write_inspection_document(
                        files.inspection_runs_record, files.inspection_runs_document
                    )
                elif folder is not None:
                    model = stand_in_knowing(*lines_of_the_world(folder))
                else:
                    model = build_inspection_model(model_id, None)
                done = read_photographs(
                    company_id,
                    photograph_ids,
                    model,
                    on_read=lambda read: self.stdout.write(read_line(read)),
                )
                self.stdout.write(read_totals(done))
            closings = propose_closings(company_id)
        except UnknownPrice as exc:
            raise CommandError(f"{exc.model} cannot be called: {exc.reason}") from None
        except (
            RunStopped,
            SpendError,
            ModelError,
            RecordError,
            InspectionsError,
        ) as exc:
            raise CommandError(exc.reason) from None
        finally:
            if guard is not None:
                guard.unlock()
        for closing in closings:
            if closing.state == "proposed":
                self.stdout.write(closing_line(closing))
        self.stdout.write(closing_totals(closings))

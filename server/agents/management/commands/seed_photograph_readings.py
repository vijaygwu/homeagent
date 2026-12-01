"""manage.py seed_photograph_readings: have the Inspection agent read the
latest round of the world's inspections with a stand-in for the model, and
then propose closings (docs/specs/m4-7-2-photograph-reading.md). For the
demo a hosted copy shows and for `make check`; it calls no model.

The stand-in reads no picture. It is handed what it knows, the scene of
every picture the world's file names, by the picture's SHA-256, and works
each answer out from the scene and from what the request holds. The
runner then does what it does with any model's answer: it checks it,
proposes a finding for each thing found, hands a photograph it cannot
hold to its home to a person, and records the reading. Then code, with no
model, proposes closing a violation where every later photograph of the
home was read and none shows that kind. A person decides everything.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a
database that people have used. It reads the photographs of the latest
round the world's file gives the association, and not of a round a person
started since. Run again on a copy nobody has touched it executes
nothing. On a copy a person has changed it reads no photograph a second
time, and may propose a closing that has become possible since. Where
agents are switched off for `record_inspection_finding` it reads nothing,
and where they are for `close_violation` it proposes no closing. It ends
well where a person has recorded a rule line again, with another pickup
day or another section: the stand-in then hands the photographs it cannot
hold to that rule to a person. It writes no report.
"""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from agents.inspection import (
    PASSED_OVER_WORDS,
    ClosingProposed,
    Read,
    photographs_to_read,
    propose_closings,
    read_photographs,
)
from agents.inspection_model import build_inspection_model
from agents.invoice import RunStopped
from agents.lender_eval import EvalError, company_of
from agents.model import STAND_IN_MODEL
from inspections.models import InspectionRound
from tenancy.context import set_company
from world import pictures
from world.inspections import (
    INSPECTIONS_FILE,
    PHOTOGRAPH,
    ROUND,
    InspectionsError,
    read_lines,
    scene_of,
)

Json = dict[str, Any]


def known_pictures(lines: list[Json]) -> dict[str, pictures.Scene]:
    """What the stand-in knows: the scene of every picture the world's
    file names, by the picture's SHA-256. Nothing is drawn: the file holds
    each picture's digest."""
    return {
        line["sha256"]: scene_of(line["scene"])
        for line in lines
        if line["type"] == PHOTOGRAPH
    }


def latest_round_day(lines: list[Json], association: str) -> str | None:
    """The day of the latest round the world's file gives an association,
    or None where it gives it none."""
    days = [
        line["walked_on"]
        for line in lines
        if line["type"] == ROUND and line["association"] == association
    ]
    return max(days, default=None)


def read_line(read: Read) -> str:
    """One photograph of a run, as the command prints it."""
    name = read.photograph_id
    if read.state == "passed_over":
        return f"{name}: passed over: {PASSED_OVER_WORDS.get(str(read.why), read.why)}"
    if read.state == "left":
        return f"{name}: left with no reading ({read.why})"
    if read.outcome == "nothing_found":
        return f"{name}: read, nothing found"
    if read.outcome == "proposed":
        return f"{name}: read, {len(read.proposal_ids)} findings proposed"
    return f"{name}: needs a person ({read.disposition}): {read.reason}"


def closing_line(closing: ClosingProposed) -> str | None:
    """One violation of a run, as the command prints it: a line for a
    closing that was proposed, and none for a violation that was passed
    over, which the totals count."""
    if closing.state != "proposed":
        return None
    return (
        f"violation {closing.violation_id}: closing proposed from photograph "
        f"{closing.photograph_id}, proposal {closing.proposal_id}"
    )


def totals(read: list[Read], closings: list[ClosingProposed]) -> list[str]:
    """What a run did, in two lines."""
    nothing = sum(1 for one in read if one.outcome == "nothing_found")
    proposed = sum(1 for one in read if one.outcome == "proposed")
    findings = sum(len(one.proposal_ids) for one in read)
    handed = sum(1 for one in read if one.outcome == "needs_person")
    left = sum(1 for one in read if one.state == "left")
    passed = sum(1 for one in read if one.state == "passed_over")
    closed = sum(1 for one in closings if one.state == "proposed")
    photographs = (
        f"{len(read)} photographs: {nothing} with nothing found, {proposed} with "
        f"{findings} findings proposed, {handed} need a person, {left} left "
        f"with no reading, {passed} passed over"
    )
    violations = (
        f"{len(closings)} violations that are not closed: {closed} closings "
        f"proposed, {len(closings) - closed} passed over"
    )
    return [photographs, violations]


class Command(BaseCommand):
    help = (
        "Read, with a stand-in for the model, the photographs of the latest "
        "round the world's inspections.jsonl gives one association of the "
        "loaded world in a folder, and then propose closings. The stand-in "
        "calls nothing and reads no picture: it knows the scene of every "
        "picture the file names. A finding is proposed for each thing found, "
        "a photograph that cannot be held to its home goes to a person, and "
        "a closing is proposed for a violation whose later photographs were "
        "read and show nothing of its kind. Nothing is carried out: a person "
        "decides each. Prints one line for each photograph and for each "
        "closing proposed, and the totals. Run again it executes nothing, "
        "and it reads no photograph a second time, whatever a person has "
        "done since. Exits 1 when the run stops before its end."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        association: str = options["association"]
        try:
            company = company_of(folder)
            lines = read_lines(folder / INSPECTIONS_FILE, "build_inspections")
        except (EvalError, InspectionsError) as exc:
            raise CommandError(exc.reason) from None
        if association not in company.association_ids:
            raise CommandError(f"{association} is not in id-map.json")
        day = latest_round_day(lines, association)
        if day is None:
            raise CommandError(
                f"{folder / INSPECTIONS_FILE} gives {association} no round"
            )
        with transaction.atomic():
            set_company(company.id)
            round_id: UUID | None = (
                InspectionRound.objects.filter(
                    association_id=company.association_ids[association], walked_on=day
                )
                .values_list("id", flat=True)
                .first()
            )
        if round_id is None:
            raise CommandError(
                f"the round of {association} walked on {day} is not loaded; run "
                "load_inspections first"
            )
        model = build_inspection_model(
            STAND_IN_MODEL, None, known=known_pictures(lines)
        )
        try:
            read = read_photographs(
                company.id,
                photographs_to_read(company.id, round_id),
                model,
                on_read=lambda one: self.stdout.write(read_line(one)),
            )
            closings = propose_closings(company.id)
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        for closing in closings:
            line = closing_line(closing)
            if line is not None:
                self.stdout.write(line)
        for line in totals(read, closings):
            self.stdout.write(line)

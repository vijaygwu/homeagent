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

The world has a second file of inspections, inspections-2.jsonl
(docs/specs/m4-7-3-three-more-kinds.md, "What `make check` and the demo
run"). Without `--file` the command reads what it read before there was
one: the latest round inspections.jsonl gives the association, found by
its day, with the stand-in knowing that file's pictures. With `--file`,
which takes the name of the second file and no other, it reads the latest
round the second file gives the association, with the stand-in knowing
the second file's pictures, and finds that round by the id the load of
the second file wrote for the round's key in inspections-2-report.json:
the round the load recorded, and never a round a person started, though
that round stand on the same day. Where that load passed the round over,
since a person's round holds its day, the report gives the key no id: the
command then reads nothing, proposes nothing, says so in one line and
ends well, at every release. A report that is missing, or that neither
gives the round an id nor names it as passed over, is a load that was not
run: the command exits 1, as it does without `--file` for a round that is
not loaded.
"""

import json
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
from agents.inspection_model import InspectionModel, build_inspection_model
from agents.invoice import RunStopped
from agents.lender_eval import Company, EvalError, company_of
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
from world.upkeep import INSPECTIONS_2_FILE, INSPECTIONS_2_REPORT_FILE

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


def stand_in_knowing(*files: list[Json]) -> InspectionModel:
    """The stand-in for the model, knowing the pictures that the lines of
    one or more of a world's files of inspections name. The one place
    that builds it from a world: this seed hands it the lines of the file
    it is named, and `read_inspection_photographs --dir` the lines of each
    file of inspections its folder holds."""
    known: dict[str, pictures.Scene] = {}
    for lines in files:
        known.update(known_pictures(lines))
    return build_inspection_model(STAND_IN_MODEL, None, known=known)


def latest_round_day(lines: list[Json], association: str) -> str | None:
    """The day of the latest round the world's file gives an association,
    or None where it gives it none."""
    days = [
        line["walked_on"]
        for line in lines
        if line["type"] == ROUND and line["association"] == association
    ]
    return max(days, default=None)


def names_the_second(name: str | None) -> bool:
    """Whether `--file` names the world's second file of inspections:
    false where it is left out. It takes that one name and no other, in
    the words `load_inspections` refuses another name with, and a run that
    is given another reads nothing."""
    if name is None:
        return False
    if name != INSPECTIONS_2_FILE:
        raise CommandError(
            f"--file takes the name {INSPECTIONS_2_FILE} and no other: "
            f"{name!r} was given"
        )
    return True


def latest_round_key(lines: list[Json], association: str) -> str | None:
    """The key of the latest round the world's file gives an association,
    or None where it gives it none."""
    rounds = [
        (line["walked_on"], line["key"])
        for line in lines
        if line["type"] == ROUND and line["association"] == association
    ]
    return max(rounds)[1] if rounds else None


def read_load_report(folder: Path) -> Json:
    """inspections-2-report.json, which the load of the second file wrote:
    the ids of the rows its lines made, by their keys, and the lines it
    passed over. Raises CommandError where it is missing or holds neither:
    the load was not run, or did not end."""
    path = folder / INSPECTIONS_2_REPORT_FILE
    if not path.exists():
        raise CommandError(
            f"{path} is missing; run load_inspections --file {INSPECTIONS_2_FILE} first"
        )
    try:
        report = json.loads(path.read_bytes())
    except ValueError as exc:
        raise CommandError(f"{path} does not parse: {exc}") from None
    if (
        not isinstance(report, dict)
        or not isinstance(report.get("rows"), dict)
        or not isinstance(report.get("passed_over"), list)
    ):
        raise CommandError(
            f"{path} does not parse: it names no rows or no lines passed over"
        )
    return report


def refusal_of(report: Json, key: str) -> str | None:
    """The code the call of a line was refused with, where the load's
    report names the line as passed over; None where it does not."""
    for entry in report["passed_over"]:
        if isinstance(entry, dict) and entry.get("key") == key:
            return str(entry.get("refusal"))
    return None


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
        "done since. Exits 1 when the run stops before its end. "
        "--file inspections-2.jsonl reads the latest round the world's "
        "second file of inspections gives the association in the same way, "
        "with the stand-in knowing that file's pictures; it takes no other "
        "name. The round is then the one the load of that file recorded, "
        "found by its id in inspections-2-report.json, and never a round a "
        "person started. Where that load passed the round over, the command "
        "reads nothing, proposes nothing, says so in one line and exits 0; "
        "where the report is missing it exits 1."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--file")

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        association: str = options["association"]
        # Another name is refused before anything is read.
        second = names_the_second(options["file"])
        name = INSPECTIONS_2_FILE if second else INSPECTIONS_FILE
        try:
            company = company_of(folder)
            lines = read_lines(
                folder / name, "build_upkeep" if second else "build_inspections"
            )
        except (EvalError, InspectionsError) as exc:
            raise CommandError(exc.reason) from None
        if association not in company.association_ids:
            raise CommandError(f"{association} is not in id-map.json")
        round_id = (
            self._round_of_the_second(folder, lines, association)
            if second
            else self._round_of_the_first(folder, lines, association, company)
        )
        if round_id is None:
            # The load of the second file passed the round over, and the
            # line that says so is printed: nothing is read.
            return
        model = stand_in_knowing(lines)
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

    def _round_of_the_first(
        self, folder: Path, lines: list[Json], association: str, company: Company
    ) -> UUID:
        """The round of the first file the command reads, as it found it
        before there was a second: the association's round on the day of
        the latest round inspections.jsonl gives it."""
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
        return round_id

    def _round_of_the_second(
        self, folder: Path, lines: list[Json], association: str
    ) -> UUID | None:
        """The round of the second file the command reads: the one the
        load of that file recorded for the key of the latest round the
        file gives the association, by the id in that load's report. None,
        with one line printed, where the load passed that round over. No
        round is looked for by its day: a person's round can stand on
        it."""
        key = latest_round_key(lines, association)
        if key is None:
            raise CommandError(
                f"{folder / INSPECTIONS_2_FILE} gives {association} no round"
            )
        report = read_load_report(folder)
        found = report["rows"].get(key)
        if isinstance(found, str):
            return UUID(found)
        refusal = refusal_of(report, key)
        if refusal is None:
            raise CommandError(
                f"{folder / INSPECTIONS_2_REPORT_FILE} gives {key} no id and "
                "does not name it as passed over; run load_inspections --file "
                f"{INSPECTIONS_2_FILE} first"
            )
        self.stdout.write(
            f"{key}: the load of {INSPECTIONS_2_FILE} passed this round over "
            f"({refusal}), since another round of {association} holds its day: "
            "no photograph is read and nothing is proposed"
        )
        return None

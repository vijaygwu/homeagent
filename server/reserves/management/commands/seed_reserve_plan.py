"""manage.py seed_reserve_plan: save one reserve plan for the demo's
association whose year is closed, assoc-002
(docs/specs/f1-reserve-fund-planner.md). For the demo a hosted copy shows
and for `make check`; it calls no model.

The plan is a person's, so it is saved as the staff member the world's
`staff_assignments` gives the association, as `manage.py make_packet` makes
a packet, and never as the system actor. It starts from the last month of
the closed year. Its costs, their sections and the years of the painting
and the paving are read from the association's reserve study, as
document-facts.jsonl holds them; the contribution is the world's budget for
the next year; and the section that speaks of a special assessment is the
declaration's. The rest is what a board might ask: the roof done early, in
2029, and three rates and a floor, made up for the demo. The study names no
year's dollars, so each cost says that its source does not say, and the
page says that the study's own year is an assumption.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a database
that people have used. Where the association has a plan, the demo's own or
a visitor's, nothing is sent. Nor is it where the call would be refused for
what a visitor did: an amendment replaced a section the plan cites, or the
staff member may no longer save a plan. The next release would send it again,
and each refusal would stand in the audit log under that person's name. Any
other refusal is said in one line. Each of these exits 0: a release that
fails is a deploy that fails.
"""

import json
from argparse import ArgumentParser
from pathlib import Path
from typing import Any, cast

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import StaffUser
from actions.actor import Actor
from actions.execute import execute
from agents import papers
from packets.management.commands.make_packet import assigned_staff_key, staff_actor
from reserves.commands.save_reserve_plan import SaveReservePlan
from reserves.models import ReservePlan
from reserves.projection import Inputs
from reserves.start import named_sections
from tenancy.context import set_company
from world.budget import world_budget
from world.demo import YEAR, YEAR_ASSOCIATION
from world.documents import FACTS_FILE
from world.documents import REPORT_FILE as DOCUMENTS_REPORT_FILE
from world.replay import ReplayError, Target, idempotency_key, read_target

SAVE = "save_reserve_plan"
NAME = "The roof in 2029"
# What the board of the demo asks about, and what a person would have typed.
ROOF_YEAR = 2029
LAST_YEAR = 2035
FLOOR_CENTS = 500_000
CONTRIBUTION_CHANGE_BPS = 0
INTEREST_BPS = 150
COST_CHANGE_BPS = 600
RAISE_FROM = 2027
WAIT_UNTIL = 2032
WAITING_ADDS_CENTS = 500_000
SPECIAL_ASSESSMENT_FACT = "special_assessment_board_limit_percent"

Json = dict[str, Any]


class SeedError(Exception):
    """The seed could not be made up, for a reason printed in one line."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _facts(folder: Path, association_key: str) -> Json:
    """What the association's documents say, each fact with its value and
    the sections it is written in."""
    path = folder / FACTS_FILE
    try:
        lines = [json.loads(line) for line in path.read_bytes().splitlines()]
    except FileNotFoundError:
        raise SeedError(f"{path} does not exist; run build_documents first") from None
    except ValueError as exc:
        raise SeedError(f"{path} does not parse: {exc}") from None
    for line in lines:
        if line.get("association") == association_key:
            facts: Json = line["facts"]
            return facts
    raise SeedError(f"{path} holds no line of {association_key}")


def _document_ids(folder: Path) -> Json:
    """The id each document of the world has in the database, by its key."""
    path = folder / DOCUMENTS_REPORT_FILE
    try:
        documents: Json = json.loads(path.read_bytes())["documents"]
    except FileNotFoundError:
        raise SeedError(f"{path} does not exist; run load_documents first") from None
    except (ValueError, KeyError) as exc:
        raise SeedError(f"{path} does not hold the documents' ids: {exc}") from None
    return documents


def _section(fact: Json, ids: Json) -> Json:
    """The section a fact is written in, or, where the documents give it no
    value, the one that speaks of it."""
    place = fact["sources"][0] if fact["sources"] else fact["speaks_of"]
    return {
        "document_id": ids[place["document"]],
        "section_number": place["section"],
    }


def payload(folder: Path, target: Target) -> Json:
    """What the staff member sends: the demo's plan, from the files of the
    world in `folder`. Raises SeedError where a file is missing or does not
    hold what the plan needs."""
    key = target.association_key
    facts, ids = _facts(folder, key), _document_ids(folder)
    next_year = YEAR + 1
    try:
        study_year = facts["reserve_study_year"]["value"]

        def thing(name: str, due_year: int) -> Json:
            cost = facts[f"{name.lower()}_replacement_cost_cents"]
            return {
                "name": name,
                "cost_cents": cost["value"],
                "cost_year": study_year,
                # A year that has passed is done in the plan's first.
                "due_year": max(due_year, next_year),
                "every_years": None,
                **_section(cost, ids),
                "source_gives_cost_year": False,
            }

        def by_the_study(name: str) -> int:
            life = facts[f"{name.lower()}_remaining_life_years"]["value"]
            return int(study_year + life)

        monthly = world_budget(target.world, key, next_year)
        return {
            "association_id": target.association_id,
            "period": f"{YEAR:04d}-12",
            "name": NAME,
            "last_year": LAST_YEAR,
            "floor_cents": FLOOR_CENTS,
            "contribution_yearly_cents": monthly["reserve_assessment_revenue"] * 12,
            "contribution_change_bps": CONTRIBUTION_CHANGE_BPS,
            "interest_bps": INTEREST_BPS,
            "cost_change_bps": COST_CHANGE_BPS,
            "components": [
                thing("Roofing", ROOF_YEAR),
                thing("Painting", by_the_study("Painting")),
                thing("Paving", by_the_study("Paving")),
            ],
            "question": 0,
            "raise_dues": {"from_year": RAISE_FROM, "yearly_cents": None},
            "special_assessment": {
                "year": ROOF_YEAR,
                "amount_cents": None,
                **_section(facts[SPECIAL_ASSESSMENT_FACT], ids),
            },
            "wait": {"until_year": WAIT_UNTIL, "added_cents": WAITING_ADDS_CENTS},
        }
    except (KeyError, TypeError) as exc:
        raise SeedError(
            f"the files in {folder} do not give what the plan of {key} needs: {exc!r}"
        ) from None


def _in_the_way(sent: Json, actor: Actor) -> str | None:
    """What a visitor did that the call would be refused for, or None. The
    company must be set."""
    may_save = StaffUser.objects.filter(
        is_active=True, role__in=SaveReservePlan.permission_roles
    )
    if actor.id is None or not may_save.filter(pk=actor.id).exists():
        return "the staff member who saves it may not save a plan"
    cited = papers.sections(pair for _, pair in named_sections(cast(Inputs, sent)))
    if any(section.replaced for section in cited.values()):
        return "a section it cites was replaced"
    return None


def seed_reserve_plan(folder: Path) -> str:
    """Save the demo's plan, or send nothing where the association has one or
    the call would be refused for what a visitor did. Returns one line that
    says which, or how the call was refused.

    Raises ReplayError and SeedError when a file is missing or does not
    parse, or the world does not hold the association or its staff
    member."""
    key = YEAR_ASSOCIATION
    target = read_target(folder, key)
    head = f"{key}: {SAVE}"
    with transaction.atomic():
        set_company(target.company_id)
        if ReservePlan.objects.filter(association_id=target.association_id).exists():
            # The demo's own plan or a visitor's: it stands.
            return f"{head}: a plan is there, so nothing was sent"
        sent = payload(folder, target)
        actor = staff_actor(target, assigned_staff_key(target))
        reason = _in_the_way(sent, actor)
        if reason is not None:
            return f"{head}: {reason}, so nothing was sent"
        outcome = execute(SAVE, sent, idempotency_key(target.world, SAVE, key), actor)
    code = f" ({outcome.error_code})" if outcome.error_code else ""
    replayed = " (replayed)" if outcome.replayed else ""
    left = "" if outcome.outcome == "executed" else ": no plan was saved"
    return f"{head} ended {outcome.outcome}{code}{replayed}{left}"


class Command(BaseCommand):
    help = (
        "Save one reserve plan for assoc-002 of the world in a folder, from "
        "December 2025, as the staff member the world assigns that "
        "association: the roof done in 2029, the costs of its reserve "
        "study, and a raise, a special assessment and waiting beside it. "
        "It posts nothing to the books and calls no model. Where the "
        "association has a plan, the demo's own or one a person saved, it "
        "sends nothing: run again it executes nothing. It sends nothing "
        "either where a section it cites was replaced or that staff member "
        "may not save a plan. Prints one line and exits 0, also where the "
        "call was refused. Exits 1 with one line "
        "when a file is missing or the world does not hold the association."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            line = seed_reserve_plan(options["dir"])
        except (ReplayError, SeedError) as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(line)

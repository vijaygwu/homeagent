"""manage.py seed_second_budget: give the demo's second association the
world's budget for the year after its closed one, so that one association
has two years to set side by side on the owner's page **Where the
assessments go** (docs/specs/m3-4-where-the-assessments-go.md). For the
demo a hosted copy shows; it calls no model and reads no clock.

The association and the year are the demo's own, `YEAR_ASSOCIATION` and
the year after `YEAR` of `world.demo`, and are taken as no argument. The
budget is the one `world.json` gives that association for that year,
adopted with `adopt_world_budget` of `world.replay`, as the system actor,
as every budget of the demo is. It posts nothing into any books.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a
database that people have used. A fiscal year has one budget and a budget
is never changed, so the command looks first: where the association has a
budget whose first month is January of that year, the demo's own or one a
person adopted, nothing is sent and no audit entry is written. A person's
adoption between the look and the call is refused `already_adopted` by the
ledger's own command, and is no failure of the seed either: that budget
stands.
"""

import datetime
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from ledger.models import Budget
from tenancy.context import set_company
from world.demo import YEAR, YEAR_ASSOCIATION
from world.replay import ReplayError, Target, adopt_world_budget, read_target

# The refusal of `adopt_budget` that is no failure of the seed: a budget of
# that year was adopted between the look and the call, and it stands.
ALREADY_ADOPTED = "already_adopted"


class SeedError(Exception):
    """The seed stopped, for a reason the caller prints in one line."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def budget_stands(target: Target, year: int) -> bool:
    """Whether the association has a budget whose first month is January
    of `year`, whoever adopted it."""
    with transaction.atomic():
        set_company(target.company_id)
        return Budget.objects.filter(
            association_id=target.association_id,
            first_month=datetime.date(year, 1, 1),
        ).exists()


def seed_second_budget(folder: Path) -> str:
    """Adopt the world's budget for the year after the demo's closed year,
    for the demo's second association of the world in `folder`; or send
    nothing, where the association has a budget of that year. Returns one
    line that says which.

    Raises ReplayError when a file is missing or does not parse, the
    association is not there, world.json holds no figures for that year or
    the association's ledger lacks an account the budget names, and
    SeedError, with the line `manage.py adopt_world_budget` would print,
    when the call ended as anything but `executed` or the refusal
    `already_adopted`."""
    association, year = YEAR_ASSOCIATION, YEAR + 1
    target = read_target(folder, association)
    if budget_stands(target, year):
        # The demo's own budget or a person's: it stands.
        return (
            f"{association} {year}: a budget of that year is there, so nothing was sent"
        )
    outcome = adopt_world_budget(folder, association, year, target=target)
    # The line as `manage.py adopt_world_budget` builds it.
    code = f" ({outcome.error_code})" if outcome.error_code else ""
    replayed = " (replayed)" if outcome.replayed else ""
    line = f"{association} {year}: adopt_budget ended {outcome.outcome}{code}{replayed}"
    if outcome.outcome == "executed":
        return line
    if outcome.outcome == "rejected_invalid" and outcome.error_code == ALREADY_ADOPTED:
        return f"{line}: a budget of that year was adopted first, and it stands"
    raise SeedError(line)


class Command(BaseCommand):
    help = (
        "Adopt, for the demo's second association of the world in a folder, "
        "assoc-002, the world's budget for the year after its closed one, "
        "2026, as the system actor: the budget world.json's own figures "
        "give, as adopt_world_budget adopts one. It posts nothing to the "
        "books. Sends nothing, says so in one line and exits 0 where that "
        "association has a budget of that year, the demo's own or one a "
        "person adopted: run again it executes nothing. Exits 0 as well "
        "where the call is refused already_adopted, which is a person's "
        "adoption between the look and the call. Exits 1 with one line for "
        "any other ending: a file that is missing, an association that is "
        "not in the world, or another refusal, with the line "
        "adopt_world_budget would print."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            line = seed_second_budget(options["dir"])
        except (ReplayError, SeedError) as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(line)

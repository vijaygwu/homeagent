"""manage.py seed_board_report: draft the manager's report of one named
closed month of a loaded world with the stand-in model, which calls
nothing. For the merge check, the browser test and the demo a hosted copy
shows.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a database
that people have used. It drafts by the runner's own code, and it ends well
whatever a visitor has done: a month that has a draft is left as it is,
and a month that has a packet, or whose association has the level of
`make_board_packet` at `off` or `auto`, is not drafted. Only a month that
is not closed, and an association the world does not have, fail it.
"""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from pydantic import TypeAdapter, ValidationError

from agents.invoice import RunStopped
from agents.report import OPEN, company_of_world, draft_reports, drafted_line
from agents.report_model import StandInReportModel
from ledger.types import Month

_MONTH = TypeAdapter(Month)


class Command(BaseCommand):
    help = (
        "Draft the manager's report of one closed month of one association "
        "of the loaded world in a folder, with the stand-in model, which "
        "calls nothing, and propose that month's board packet with it: the "
        "draft waits for a person. In this order: a month that has a draft "
        "is left as it is, and the command executes nothing and exits 0; a "
        "month that has a packet and no draft, and a month whose "
        "association has make_board_packet at off or at auto, is not "
        "drafted, and the command says so and exits 0. It exits 1 for a "
        "month that is not closed and for an association the world does not "
        "have."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--period", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        key: str = options["association"]
        try:
            month = _MONTH.validate_python(options["period"])
        except ValidationError:
            raise CommandError("--period is a month written YYYY-MM") from None
        try:
            company_id, association_ids = company_of_world(options["dir"])
            if key not in association_ids:
                raise CommandError(f"{key} is not an association of this world")
            (drafted,) = draft_reports(
                company_id, [(UUID(association_ids[key]), month)], StandInReportModel()
            )
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        line = drafted_line(drafted, f"{key} {month}")
        if drafted.state == OPEN:
            raise CommandError(line)
        self.stdout.write(line)

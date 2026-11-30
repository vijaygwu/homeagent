"""manage.py seed_reconciliation_review: record a review of the
reconciliation of the operating account of one association of a loaded
world for one month
(docs/specs/r1-who-checked-and-what-was-sent.md). For the demo a hosted
copy shows; it calls no model, reads no clock and sends nothing to anyone.

A review is a person's word. The command runs `review_bank_reconciliation`
through the action layer as the staff member the world's
`staff_assignments` gives the association, as `manage.py make_packet`
makes the packet, and never as the system actor, which the command
refuses.

The reconciliation is the earliest, by id, of the operating account's
statement of the month: the one the demo's own load made. It is a step of
`world.demo.DEMO_STEPS`, so a release runs it on a database that people
have used. Nothing is sent where that reconciliation has a review, the
demo's own or a visitor's; where a visitor has reconciled the account
again, so that it is no longer the statement's latest; and where its
figures are no longer the books'. Whether it is the latest and current is
asked of the command's own rule, and worked out nowhere else. The reserve
account's reconciliation is left with no review, so that the demo shows
both.
"""

import re
from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from actions.execute import execute
from ledger.models import BankReconciliation
from packets.management.commands.make_packet import assigned_staff_key, staff_actor
from signoffs.commands.review_bank_reconciliation import why_not_to_review
from signoffs.management.commands.seed_packet_signoffs import SeedError
from signoffs.models import ReconciliationReview
from tenancy.context import set_company
from world.replay import (
    BANK_CASH_ROLES,
    ReplayError,
    idempotency_key,
    month_span,
    read_target,
)

COMMAND = "review_bank_reconciliation"
# The account whose reconciliation the demo reviews, as the bank's events
# name it.
DEMO_ACCOUNT = "operating"
# Why nothing was sent, for each of the two reasons the command's rule
# gives.
_NOT_SENT = {
    "superseded": "the account was reconciled again",
    "not_current": "its figures are no longer the books'",
}
# A period as the command line gives it: YYYY-MM, a year from 2000 to 2099.
_MONTH = re.compile(r"20[0-9]{2}-(0[1-9]|1[0-2])")


def seed_reconciliation_review(folder: Path, association_key: str, period: str) -> str:
    """Record a review of the earliest reconciliation of the operating
    account's statement of one association and one month, as the staff
    member the world assigns the association; or send nothing, where that
    reconciliation has a review, is no longer the statement's latest, or
    is no longer current. Returns one line that says which.

    Raises ReplayError when a file is missing or does not parse, the
    association is not there or the world assigns it no staff member, and
    SeedError when the statement has no reconciliation or the call did not
    end `executed`."""
    target = read_target(folder, association_key)
    staff_key = assigned_staff_key(target)
    first_day, _ = month_span(period)
    head = f"{association_key} {period} {DEMO_ACCOUNT}: {COMMAND}"
    with transaction.atomic():
        set_company(target.company_id)
        # The earliest reconciliation of that account's statement of the
        # month, read with what the command's rule reads of it.
        reconciliation = (
            BankReconciliation.objects.filter(
                association_id=target.association_id,
                statement__bank_account__cash_account__role=BANK_CASH_ROLES[
                    DEMO_ACCOUNT
                ],
                statement__period__first_day=first_day,
            )
            .select_related("statement__bank_account", "statement__period")
            .order_by("id")
            .first()
        )
        if reconciliation is None:
            raise SeedError(
                f"{association_key} {period}: the {DEMO_ACCOUNT} account has "
                "no reconciliation of the month, so nothing was recorded"
            )
        if ReconciliationReview.objects.filter(
            reconciliation_id=reconciliation.id
        ).exists():
            # The demo's own review or a visitor's: it stands.
            return f"{head}: a review is there, so nothing was sent"
        refused = why_not_to_review(reconciliation)
        if refused is not None:
            return f"{head}: {_NOT_SENT[refused]}, so nothing was sent"
        outcome = execute(
            COMMAND,
            {"reconciliation_id": str(reconciliation.id)},
            idempotency_key(
                target.world, COMMAND, f"{association_key}:{DEMO_ACCOUNT}:{period}"
            ),
            staff_actor(target, staff_key),
        )
    code = f" ({outcome.error_code})" if outcome.error_code else ""
    replayed = " (replayed)" if outcome.replayed else ""
    line = f"{head} ended {outcome.outcome}{code}{replayed}"
    if outcome.outcome != "executed":
        raise SeedError(line)
    return line


class Command(BaseCommand):
    help = (
        "Record, for one association of the world in a folder and one "
        "month, written YYYY-MM, a review of the earliest reconciliation of "
        "the operating account's statement of that month, as the staff "
        "member the world assigns that association. Sends nothing, says "
        "why in one line and exits 0 where that reconciliation has a "
        "review, where the account was reconciled again, or where its "
        "figures are no longer the books': run again it sends nothing, and "
        "a visitor's review is left standing. The reserve account's "
        "reconciliation is left with no review. Exits 1 with one line when "
        "the statement has no reconciliation, the call did not end "
        "executed, the association is not in the world or it has no "
        "assigned staff member."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)
        parser.add_argument("--association", required=True)
        parser.add_argument("--period", required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        association, period = options["association"], options["period"]
        if not _MONTH.fullmatch(period):
            raise CommandError(f"{period!r} is not a month written YYYY-MM")
        try:
            line = seed_reconciliation_review(options["dir"], association, period)
        except (ReplayError, SeedError) as exc:
            raise CommandError(exc.reason) from exc
        self.stdout.write(line)

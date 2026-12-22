"""manage.py seed_onboarding: one association more for the demo, Quillmere
Commons, with its homes and its documents and nothing read
(docs/specs/m5-1-association-onboarding.md, "The demo and the gate"). For the
demo a hosted copy shows and for `make check`; it calls no model.

The association, its 82 homes, its five documents and the amendment are
`world/quillmere.py`, written for this project. They are recorded as the
system, as the world's own are: a hosted copy records no document from a
person. It has no owner, no books and no manager. Its documents are not
read: whoever looks at the demo presses **Read the documents**.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a database
that people have used. Every call has the same key each time, so a second run
executes nothing, whatever a visitor has recorded since, and a run that
stopped part of the way is finished by the next. Where a visitor has used the
association's name, or a call is refused for another reason of theirs, it
says so in one line, leaves the rest and exits 0: a release that fails is a
deploy that fails.
"""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from actions.execute import execute
from audit.models import AuditEntry
from tenancy.context import set_company
from world import quillmere
from world.replay import (
    ReplayError,
    Target,
    idempotency_key,
    read_target,
    system_actor,
)

# Any association of the world: it shows that the folder's world was loaded.
LOADED = "assoc-001"


class Left(Exception):
    """The rest of the seed is left undone, for a reason said in one line."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _call(
    target: Target, command: str, entity: str, payload: dict[str, Any], result: str
) -> str:
    """One call as the system, and the id its result holds under `result`:
    the same id on a replay."""
    with transaction.atomic():
        set_company(target.company_id)
        outcome = execute(
            command,
            payload,
            idempotency_key(target.world, command, f"{quillmere.KEY}:{entity}"),
            system_actor(target.company_id),
        )
    if outcome.outcome != "executed" or outcome.result is None:
        ended = outcome.error_code or outcome.outcome
        if command == "create_association" and ended == "duplicate":
            raise Left(f"an association named {quillmere.NAME} is there already")
        raise Left(f"{command} ended {ended}")
    return str(outcome.result[result])


def seed(target: Target) -> None:
    """The association, then its homes, then its documents, the amendment
    last. Raises Left where a call was refused."""
    association_id = _call(
        target,
        "create_association",
        "association",
        {
            "name": quillmere.NAME,
            "kind": quillmere.KIND,
            "state": quillmere.STATE,
            "fiscal_year_start_month": quillmere.FISCAL_YEAR_START_MONTH,
        },
        "association_id",
    )
    for number, (label, street) in enumerate(quillmere.HOMES, start=1):
        _call(
            target,
            "create_unit",
            f"home-{number:03}",
            {
                "association_id": association_id,
                "label": label,
                "street": street,
                "city": quillmere.CITY,
                "postal_code": quillmere.POSTAL_CODE,
            },
            "unit_id",
        )
    recorded: dict[str, str] = {}
    for document in quillmere.documents():
        amends = document["amends"]
        recorded[document["key"]] = _call(
            target,
            "record_document",
            document["key"],
            {
                "association_id": association_id,
                "kind": document["kind"],
                "title": document["title"],
                "effective_date": document["effective_date"],
                "amends_document_id": None if amends is None else recorded[amends],
                "sections": document["sections"],
            },
            "document_id",
        )


def entries(target: Target) -> int:
    with transaction.atomic():
        set_company(target.company_id)
        return AuditEntry.objects.count()


class Command(BaseCommand):
    help = (
        "Add one made-up association, Quillmere Commons, with 82 homes, five "
        "documents and one amendment, to the company of the world in a folder, "
        "as the system actor. It has no owner and no books, and its documents "
        "are not read. Prints how many audit entries the company gained. Run "
        "again it executes nothing. Where an association of that name is there "
        "already, or a call is refused, it says so in one line, leaves the "
        "rest and exits 0."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            target = read_target(options["dir"], LOADED)
        except ReplayError as exc:
            raise CommandError(exc.reason) from None
        before = entries(target)
        try:
            seed(target)
        except Left as left:
            self.stdout.write(f"onboarding: {left.reason}; the rest was left")
        self.stdout.write(
            f"onboarding: the company gained {entries(target) - before} audit entries"
        )

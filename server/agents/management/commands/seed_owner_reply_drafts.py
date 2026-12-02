"""manage.py seed_owner_reply_drafts: have the Owner reply agent draft a
reply to the world's own owners' emails with a stand-in for the model
(docs/specs/m4-2-2-owner-reply-agent.md, "The stand-in" and "What `make
check` and the demo run"). For the demo a hosted copy shows and for `make
check`; it calls no model.

The stand-in knows the world's file. It is handed what it knows,
`known_emails`: for each email of owner-emails.jsonl whose line names a
sender with a home, what the world's own reading says the email asks, each
ask with what the world's answer key gives it, under the SHA-256 of the
email's subject, a line feed and its body. The runner then does what it
does with any model's reply: code says which association and which home
the email is about, the reply is checked, the answers that pass wait as a
proposal of `finalize_owner_reply`, and an email with no usable answer
goes to a person. Nothing is carried out: a person decides everything.

The emails it hands the runner are the emails of the file that the company
holds, in the file's order: for each email's line, the email that was
taken in under the line's key as the system actor, which is how the load
of the file takes every line in. An email a person took in under a key of
the world's is no email of the file: the stand-in does not know it, a
draft is for good, and so nothing is drafted for it; and an email a person
added through the form has a key of its own. The command reads no text of
an email: it finds each by its source key.

It is a step of `world.demo.DEMO_STEPS`, so a release runs it on a
database that people have used. Run again it executes nothing, whatever a
person has done since: an email that is finished or has a draft is passed
over, and so is one whose sender code cannot place in one association.
Where a person recorded an amendment that replaced the section a fact's
clause stood in, the stand-in leaves that fact open, and an email with
nothing else to rest on needs a person. It writes no report.
"""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from agents.invoice import RunStopped
from agents.lender_eval import EvalError, company_of
from agents.management.commands.draft_owner_replies import drafted_line, totals
from agents.model import STAND_IN_MODEL
from agents.owner_reply import Drafted, draft_replies
from agents.owner_reply_model import KnownAsk, build_owner_reply_model, email_sha256
from audit.models import AuditEntry
from correspondence.models import OwnerEmail
from tenancy.context import set_company
from world.documents import DOCUMENTS_FILE, FACTS_FILE
from world.owner_mail import (
    EMAIL,
    FIGURE_LATEST_PAYMENT,
    FIGURE_OWED,
    OWNER_EMAILS_FILE,
    OwnerMailError,
    read_lines,
    read_world_file,
)

Json = dict[str, Any]

# How the load of the world's file takes every email's line in: as the
# system actor.
TAKEN_IN_BY = "system"


class SeedError(Exception):
    """The world's files do not hold what the stand-in is told, for a
    reason the command prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def email_lines(lines: list[Json]) -> list[Json]:
    """The emails' lines of the world's file, in file order."""
    return [line for line in lines if line.get("type") == EMAIL]


def known_emails(
    lines: list[Json], world: Json, documents: list[Json], facts: list[Json]
) -> dict[str, tuple[KnownAsk, ...]]:
    """What the stand-in knows: for each email's line of owner-emails.jsonl
    that names a sender with a home, what the world's own reading says the
    email asks, under the SHA-256 of its subject, a line feed and its
    body. A fact is given the first source the answer key has for it in
    the association of the sender's homes, as the world's own replies cite
    it: the title of that source's document, the section's number and the
    clause. What is owed, whether a payment arrived, and an email that
    asks nothing need no more than their name.

    `world` is world.json, which says which association a home is of;
    `documents` the lines of documents.jsonl, for a document's title; and
    `facts` the lines of document-facts.jsonl. A line that names no
    sender, or a sender who owns no home, is not among them: code can
    place no such email in an association, and no model is asked. Neither
    is one whose sender's homes are of more than one association, for the
    same reason.

    Raises SeedError where the files are not of one world."""
    try:
        association_of = {unit["key"]: unit["association"] for unit in world["units"]}
        titles = {document["key"]: document["title"] for document in documents}
        facts_of = {line["association"]: line["facts"] for line in facts}
        known: dict[str, tuple[KnownAsk, ...]] = {}
        for line in email_lines(lines):
            if not line["sender"] or not line["homes"]:
                continue
            associations = {association_of[home] for home in line["homes"]}
            if len(associations) != 1:
                continue
            (association,) = associations
            asks: list[KnownAsk] = []
            for ask in line["asks"]:
                if "fact" in ask:
                    sources = facts_of[association][ask["fact"]]["sources"]
                    if not sources:
                        raise SeedError(
                            f"document-facts.jsonl gives {ask['fact']} of "
                            f"{association} no source, which {line['key']} of "
                            f"{OWNER_EMAILS_FILE} asks: the files are not of one "
                            "world"
                        )
                    source = sources[0]
                    asks.append(
                        KnownAsk.fact(
                            titles[source["document"]],
                            source["section"],
                            source["text"],
                        )
                    )
                elif ask.get("figure") == FIGURE_OWED:
                    asks.append(KnownAsk.owed())
                elif ask.get("figure") == FIGURE_LATEST_PAYMENT:
                    asks.append(KnownAsk.latest_payment())
                else:
                    asks.append(KnownAsk.nothing())
            known[email_sha256(line["subject"], line["body"])] = tuple(asks)
    except KeyError as exc:
        raise SeedError(
            f"the world's files lack {exc.args[0]!r}, which what the stand-in "
            "knows is worked out from"
        ) from exc
    return known


def emails_held(company_id: UUID, lines: list[Json]) -> dict[str, UUID]:
    """The emails of the file that the company holds, by their keys: for
    each email's line, the email that was taken in under the line's key as
    the system actor. One statement, which reads no text of an email."""
    keys = [line["key"] for line in email_lines(lines)]
    with transaction.atomic():
        set_company(company_id)
        return dict(
            OwnerEmail.objects.filter(
                source_key__in=keys, received_by_type=TAKEN_IN_BY
            ).values_list("source_key", "id")
        )


def entries_of(company_id: UUID) -> int:
    """How many audit entries the company holds: every call a run makes
    leaves one, whether it was carried out, proposed or refused."""
    with transaction.atomic():
        set_company(company_id)
        return AuditEntry.objects.filter(company_id=company_id).count()


class Command(BaseCommand):
    help = (
        "Have the Owner reply agent draft, with a stand-in for the model, a "
        "reply to the emails of the world's owner-emails.jsonl that the "
        "company of the loaded world in a folder holds, in the file's order. "
        "The stand-in calls nothing: it knows what each email of the file "
        "asks and what the world's answer key gives it. An email whose "
        "sender owns homes of one association is drafted: the answers that "
        "pass the checks wait as a proposal of finalize_owner_reply, and an "
        "email with no answer needs a person. An email that is finished or "
        "has a draft, and one whose sender's address is on no record of "
        "someone who owns a home today, is passed over. An email a person "
        "took in under a key of the world's, and one a person added through "
        "the form, is drafted by nobody. Nothing is carried out: a person "
        "finalizes each reply. Prints one line for each email of the file "
        "with what became of it, the totals, and how many audit entries the "
        "company gained, one for each call the run made. Run again it "
        "executes nothing, whatever a person has done since. Exits 1 when "
        "a file of the world is missing or the run stops before its end."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        folder: Path = options["dir"]
        try:
            company = company_of(folder)
            world = read_world_file(folder)
            lines = read_lines(folder / OWNER_EMAILS_FILE, "build_owner_emails")
            documents = read_lines(folder / DOCUMENTS_FILE, "build_documents")
            facts = read_lines(folder / FACTS_FILE, "build_documents")
            known = known_emails(lines, world, documents, facts)
        except (EvalError, OwnerMailError, SeedError) as exc:
            raise CommandError(exc.reason) from None
        held = emails_held(company.id, lines)
        before = entries_of(company.id)
        # The emails of the file that the company holds, in the file's
        # order, each named by its line's key as it is printed.
        keys = [line["key"] for line in email_lines(lines)]
        in_order = [key for key in keys if key in held]
        key_of = {held[key]: key for key in in_order}
        for key in keys:
            if key not in held:
                self.stdout.write(
                    f"{key}: not in the database as the world's own email: no "
                    "reply is drafted"
                )

        def said(drafted: Drafted) -> None:
            self.stdout.write(f"{key_of[drafted.email_id]}: {drafted_line(drafted)}")

        model = build_owner_reply_model(STAND_IN_MODEL, None, known=known)
        try:
            done = draft_replies(
                company.id,
                [held[key] for key in in_order],
                model,
                on_drafted=said,
            )
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        self.stdout.write(
            f"{len(keys)} emails of {OWNER_EMAILS_FILE}, {len(in_order)} of them "
            f"in the database: {totals(done)}"
        )
        self.stdout.write(
            f"the company gained {entries_of(company.id) - before} audit entries, "
            "one for each call of this run"
        )

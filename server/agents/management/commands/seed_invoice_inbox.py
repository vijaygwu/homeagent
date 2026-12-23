"""manage.py seed_invoice_inbox: give the invoice inbox three known emails,
coded by the stand-in model. For the browser test; it calls no model."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from agents.evalrun import EvalError, company_of
from agents.invoice import (
    HELD_BACK,
    RunStopped,
    code_emails,
    coding_outcomes,
    held_back_by_auto,
    take_in_email,
)
from agents.management.commands.code_invoice_emails import coded_line
from agents.model import StandInInvoiceModel
from world.mail import NO_ASSOCIATION_BILL_TO, dollars

DEMO_ASSOCIATION = "assoc-001"
DEMO_DATE = "2025-03-10"
DEMO_INVOICE_NUMBER = "DEMO-0001"
DEMO_AMOUNT_CENTS = 125_000
DEMO_DESCRIPTION = "Spring cleanup of the common area beds"
# A sender that is in no vendor's record.
DEMO_UNKNOWN_SENDER = ("Lakeside Supply Co.", "lakeside-billing@example.com")
# What the three emails must have come to, in the order `demo:1` to
# `demo:3`: the browser test relies on it.
DEMO_OUTCOMES = ["proposed", "needs_person", "needs_person"]


def plain_body(bill_to: str, number: str, signed: str) -> str:
    """The body of a plain email, as world/mail.py writes one."""
    return "\n".join(
        [
            f"Bill to: {bill_to}",
            f"Invoice number: {number}",
            f"Invoice date: {DEMO_DATE}",
            "",
            DEMO_DESCRIPTION,
            "",
            f"Amount due: {dollars(DEMO_AMOUNT_CENTS)}",
            "",
            "Thank you for your business.",
            signed,
        ]
    )


def demo_emails(world: dict[str, Any]) -> list[dict[str, str]]:
    """The three hand-written emails, with the source keys `demo:1` to
    `demo:3`. The first is a plain email billed to `assoc-001` by its full
    name, from the world's first vendor in key order. The second is the
    same with Bill to `Property Manager`. The third comes from a sender
    that is in no vendor's record."""
    association = next(
        entry for entry in world["associations"] if entry["key"] == DEMO_ASSOCIATION
    )
    vendor = min(world["vendors"], key=lambda entry: entry["key"])
    sender = f"{vendor['name']} <{vendor['email']}>"
    unknown_name, unknown_address = DEMO_UNKNOWN_SENDER
    subject = f"Invoice {DEMO_INVOICE_NUMBER}"
    return [
        {
            "source_key": "demo:1",
            "received_date": DEMO_DATE,
            "from_address": sender,
            "subject": subject,
            "body": plain_body(
                association["name"], DEMO_INVOICE_NUMBER, vendor["name"]
            ),
        },
        {
            "source_key": "demo:2",
            "received_date": DEMO_DATE,
            "from_address": sender,
            "subject": subject,
            "body": plain_body(
                NO_ASSOCIATION_BILL_TO, DEMO_INVOICE_NUMBER, vendor["name"]
            ),
        },
        {
            "source_key": "demo:3",
            "received_date": DEMO_DATE,
            "from_address": f"{unknown_name} <{unknown_address}>",
            "subject": "Invoice DEMO-0003",
            "body": plain_body(association["name"], "DEMO-0003", unknown_name),
        },
    ]


class Command(BaseCommand):
    help = (
        "Take in three hand-written emails dated 2025-03-10 for the company "
        "of the loaded world in a folder, and code them with the stand-in "
        "model, which calls nothing: one becomes a proposal and two need a "
        "person, and the command exits 1 if they came to anything else. Where "
        "one is not coded yet and record_vendor_invoice is at auto, it takes in "
        "and reads nothing, says so and exits 0. Run again, it changes nothing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            company = company_of(options["dir"])
        except EvalError as exc:
            raise CommandError(exc.reason) from None
        emails = demo_emails(company.world)
        if held_back_by_auto(company.id, [email["source_key"] for email in emails]):
            self.stdout.write(f"invoice inbox: {HELD_BACK}")
            return
        email_ids = []
        for email in emails:
            # The same key and payload on a second run returns the stored
            # result, so the email is not taken in twice.
            outcome = take_in_email(
                company.id, email, f"seed_invoice_inbox:{email['source_key']}"
            )
            if outcome.outcome != "executed" or outcome.result is None:
                raise CommandError(
                    f"receive_invoice_email: {email['source_key']} ended "
                    f"{outcome.outcome}"
                )
            email_ids.append(UUID(outcome.result["email_id"]))
        try:
            done = code_emails(company.id, email_ids, StandInInvoiceModel())
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        for coded in done:
            self.stdout.write(coded_line(coded))
        # Whether this run coded them or an earlier one did: one proposal
        # and two for a person, or the inbox is not what the browser test
        # is written for.
        found = coding_outcomes(company.id, email_ids)
        if found != DEMO_OUTCOMES:
            raise CommandError(
                "the three emails did not come to one proposal and two that "
                f"need a person: {', '.join(str(outcome) for outcome in found)}"
            )

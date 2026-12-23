"""manage.py seed_invoice_checks: give the demo three bills that wait for a
blind check, read by the stand-in model
(docs/specs/a1-agent-track-record.md). It calls no model."""

from argparse import ArgumentParser
from pathlib import Path
from typing import Any
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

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
from agents.management.commands.seed_invoice_inbox import (
    DEMO_AMOUNT_CENTS,
    DEMO_ASSOCIATION,
    DEMO_DATE,
    plain_body,
)
from agents.model import StandInInvoiceModel
from agents.models import InvoiceCoding
from tenancy.context import set_company
from world.mail import dollars

CHECK_VENDOR = "vendor-002"
# What the third email says is due in the end. The stand-in reads the line
# `Amount due:` alone, and takes the first figure.
CORRECTED_AMOUNT_CENTS = 105_000
CHECK_OUTCOMES = ["proposed", "proposed", "proposed"]


def corrected_body(bill_to: str, number: str, signed: str) -> str:
    """The body of a plain email whose last line but one corrects the
    amount: it stands where the thanks do in the others, so the email is
    in the plain form the stand-in reads."""
    *lines, _thanks, last = plain_body(bill_to, number, signed).split("\n")
    correction = (
        f"Correction: the amount due is {dollars(CORRECTED_AMOUNT_CENTS)}, "
        f"not {dollars(DEMO_AMOUNT_CENTS)}."
    )
    return "\n".join([*lines, correction, last])


def check_emails(world: dict[str, Any]) -> list[dict[str, str]]:
    """The three hand-written emails, with the source keys `check:1` to
    `check:3`: each billed to `assoc-001` by its full name, from
    `vendor-002`. The third corrects its own amount."""
    association = next(
        entry for entry in world["associations"] if entry["key"] == DEMO_ASSOCIATION
    )
    vendor = next(entry for entry in world["vendors"] if entry["key"] == CHECK_VENDOR)
    emails = []
    for place in (1, 2, 3):
        number = f"CHECK-{place:04d}"
        corrected = place == 3
        write = corrected_body if corrected else plain_body
        emails.append(
            {
                "source_key": f"check:{place}",
                "received_date": DEMO_DATE,
                "from_address": f"{vendor['name']} <{vendor['email']}>",
                "subject": f"{'Corrected invoice' if corrected else 'Invoice'} "
                f"{number}",
                "body": write(association["name"], number, vendor["name"]),
            }
        )
    return emails


def proposed_amount(company_id: UUID, email_id: UUID) -> int | None:
    """The amount the agent proposed for an email, or None."""
    with transaction.atomic():
        set_company(company_id)
        amount: int | None = (
            InvoiceCoding.objects.filter(email_id=email_id)
            .values_list("proposal__payload__amount_cents", flat=True)
            .first()
        )
        return amount


class Command(BaseCommand):
    help = (
        "Take in three hand-written emails dated 2025-03-10 for the company "
        "of the loaded world in a folder, code them with the stand-in model, "
        "which calls nothing, and mark each as picked for a blind check. The "
        "third corrects its own amount, and the stand-in reads the first "
        "figure. Where one came to anything but a proposal, or the third to "
        "another amount, it says so in one line, leaves them so and exits 0. "
        "Where record_vendor_invoice is at auto and one is not coded yet, it "
        "takes in and reads nothing, says so and exits 0. Run again, it "
        "changes nothing."
    )

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("--dir", type=Path, required=True)

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            company = company_of(options["dir"])
        except EvalError as exc:
            raise CommandError(exc.reason) from None
        emails = check_emails(company.world)
        if held_back_by_auto(company.id, [email["source_key"] for email in emails]):
            self.stdout.write(f"invoice checks: {HELD_BACK}")
            return
        email_ids = []
        for email in emails:
            # The same key and payload on a second run returns the stored
            # result, so the email is not taken in twice.
            outcome = take_in_email(
                company.id, email, f"seed_invoice_checks:{email['source_key']}"
            )
            if outcome.outcome != "executed" or outcome.result is None:
                raise CommandError(
                    f"receive_invoice_email: {email['source_key']} ended "
                    f"{outcome.outcome}"
                )
            email_ids.append(UUID(outcome.result["email_id"]))
        try:
            # The demo picks its three by hand: no chance is asked.
            done = code_emails(
                company.id, email_ids, StandInInvoiceModel(), draw=lambda _: True
            )
        except RunStopped as exc:
            raise CommandError(exc.reason) from None
        for coded in done:
            self.stdout.write(coded_line(coded))
        if all(coded.state == "skipped" for coded in done):
            # An earlier run read them, and said then what they came to.
            return
        # A visitor of a hosted copy may have marked the vendor inactive,
        # changed its address or turned the command off for agents before
        # this step first ran there. The codings are stored by now and are
        # never made again, so a failure here would fail every release from
        # then on. That a fresh world holds the three bills is held by
        # scripts/check_invoice_checks.sh and scripts/check_prod.sh.
        found = coding_outcomes(company.id, email_ids)
        if found != CHECK_OUTCOMES:
            came_to = ", ".join(outcome or "no coding" for outcome in found)
            self.stdout.write(
                f"invoice checks: the three emails came to {came_to}, "
                "not to three proposals; they were left so"
            )
            return
        amount = proposed_amount(company.id, email_ids[-1])
        if amount != DEMO_AMOUNT_CENTS:
            self.stdout.write(
                f"invoice checks: the corrected invoice was read as {amount} "
                f"cents, not {DEMO_AMOUNT_CENTS}; it was left so"
            )

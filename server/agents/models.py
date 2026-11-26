"""What the invoice agent works on and what it made of it: an email as it
arrived, and the coding of that email.

Both tables carry company_id and are fenced by row-level security in the
migration that creates them. Both are append-only: the same migration
leaves the app role SELECT and INSERT, and adds triggers that refuse
UPDATE, DELETE and TRUNCATE for every role. It also holds the checks
written in SQL: the length of each text, and which of a coding's fields go
with which outcome.

An email's status is not stored. It is `new` with no coding,
`needs_person`, or the status of its proposal: `proposed` while that is
pending, then `approved` or `rejected`.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company
from actions.models import Agent, Proposal

# How long each part of an email may be, in characters, after the
# whitespace at its two ends is removed.
MAX_SOURCE_KEY_LENGTH = 200
MAX_FROM_ADDRESS_LENGTH = 320
MAX_SUBJECT_LENGTH = 500
MAX_BODY_LENGTH = 20_000
# A reason a person reads: why an email was handed over.
MAX_REASON_LENGTH = 500
# The model id and the name of the instructions.
MAX_MODEL_LENGTH = 200

# What became of an email: a proposal to record it, or a person must look.
CODING_OUTCOMES = ["proposed", "needs_person"]
# How it got there. `coded`: the model coded it and it was proposed.
# `declined`: the model itself answered that it needs a person.
# `invalid_answer`: an answer the checks refused. `refused`, `truncated`,
# `unparsed`: no usable reply. `blocked`: the action layer did not take the
# proposal. The outcome is `proposed` exactly when this is `coded`.
CODING_DISPOSITIONS = [
    "coded",
    "declined",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "blocked",
]


class InboundEmail(models.Model):
    """An email as it arrived. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # What whoever takes the email in knows it by, so that the same email is
    # not taken in twice: 1 to 200 characters.
    source_key = models.TextField()
    received_date = models.DateField()
    # As written, with any display name: 1 to 320 characters.
    from_address = models.TextField()
    # 0 to 500 characters.
    subject = models.TextField()
    # 1 to 20,000 characters.
    body = models.TextField()

    class Meta:
        db_table = "inbound_email"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "source_key"],
                name="inbound_email_company_source_key_uniq",
            ),
        )


class InvoiceCoding(models.Model):
    """What the agent made of one email. An email is coded once. Never
    edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    email = models.ForeignKey(InboundEmail, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    outcome = models.TextField()
    disposition = models.TextField()
    # Set exactly when the outcome is `proposed`.
    proposal = models.ForeignKey(Proposal, on_delete=models.PROTECT, null=True)
    # Set exactly when the outcome is `needs_person`: 1 to 500 characters.
    reason = models.TextField(null=True)
    # The model id, and the name of the instructions it was given.
    model = models.TextField()
    prompt_version = models.TextField()
    # What the API reported for the call. All zero for a model that calls
    # nothing.
    input_tokens = models.BigIntegerField()
    output_tokens = models.BigIntegerField()
    cache_read_tokens = models.BigIntegerField()
    cache_write_tokens = models.BigIntegerField()

    class Meta:
        db_table = "invoice_coding"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "email"], name="invoice_coding_email_uniq"
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=CODING_OUTCOMES),
                name="invoice_coding_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(disposition__in=CODING_DISPOSITIONS),
                name="invoice_coding_disposition_check",
            ),
            models.CheckConstraint(
                condition=Q(input_tokens__gte=0)
                & Q(output_tokens__gte=0)
                & Q(cache_read_tokens__gte=0)
                & Q(cache_write_tokens__gte=0),
                name="invoice_coding_tokens_check",
            ),
        )

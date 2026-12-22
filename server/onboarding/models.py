"""The rule sheet of an association: what a person recorded for each rule,
who asked for its documents to be read, and what the agent made of them
(docs/specs/m5-1-association-onboarding.md, "Tables and commands").

The three tables carry company_id and are fenced by row-level security,
with FORCE, in the migration that creates them, and all are append-only: that
migration leaves the app role SELECT and INSERT, and adds triggers that
refuse UPDATE, DELETE and TRUNCATE for every role. It also holds the checks
written in SQL, and the keys that hold a rule's document and reading, and a
reading's request, to the row's own association.

Nothing of the sheet is stored that can be worked out: which row stands is
the greatest id, and in which state a rule is, whether it is settled and
whether a proposal can still be confirmed are `onboarding/standing.py`.
"""

from typing import Literal

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
from actions.models import Agent
from documents.models import Document
from tenancy.models import Association

# A person's own words for a rule no kind fits.
MAX_TEXT_LENGTH = 200
# One whole sentence of a section, or several that follow each other: at most
# all of its text (MAX_BODY_LENGTH of documents/models.py).
MAX_QUOTATION_LENGTH = 20_000
MAX_NAME_LENGTH = 200

# What a stored value can be: the kinds of a reply less `other`, which holds
# no value, and a person's text.
ValueKind = Literal[
    "cents",
    "percent",
    "days",
    "months",
    "years",
    "month",
    "count",
    "pounds",
    "choice",
    "no_rule",
    "text",
]
VALUE_KINDS = [
    "cents",
    "percent",
    "days",
    "months",
    "years",
    "month",
    "count",
    "pounds",
    "choice",
    "no_rule",
    "text",
]
NUMBER_KINDS = [
    "cents",
    "percent",
    "days",
    "months",
    "years",
    "month",
    "count",
    "pounds",
]
CHOICE = "choice"
NO_RULE = "no_rule"
TEXT = "text"

ReadingOutcome = Literal["read", "needs_person"]
READING_OUTCOMES = ["read", "needs_person"]
READ = "read"
NEEDS_PERSON = "needs_person"
# `usable` is a request that was read. Every other one has a sentence of its
# own on the sheet, but `superseded`: there the later request's state stands.
ReadingDisposition = Literal[
    "usable",
    "level_off",
    "tag_in_text",
    "too_large",
    "call_failed",
    "refused",
    "truncated",
    "invalid_answer",
    "documents_changed",
    "level_changed",
    "superseded",
]
READING_DISPOSITIONS = [
    "usable",
    "level_off",
    "tag_in_text",
    "too_large",
    "call_failed",
    "refused",
    "truncated",
    "invalid_answer",
    "documents_changed",
    "level_changed",
    "superseded",
]


class SheetRequest(models.Model):
    """One press of **Read the documents**: who asked, of which documents
    and of which reader."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)
    # The ids of the documents the association had then, as texts in order.
    document_ids = models.JSONField()
    # The reader and the prompt's version it was asked of.
    model = models.TextField()
    prompt_version = models.TextField()

    class Meta:
        db_table = "sheet_request"


class SheetReading(models.Model):
    """What became of a request. A request has one at most.

    `stood`, `other` and `dropped` are lists of what the reply gave, after
    the checks: what stood, the sentences no kind holds, and what broke a
    rule. A sentence is stored only where it stands in its section, so none
    of these holds a model's own words."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    request = models.ForeignKey(SheetRequest, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    outcome = models.TextField()
    disposition = models.TextField()
    stood = models.JSONField()
    dropped = models.JSONField()
    other = models.JSONField()
    # The id of each group's proposal, as text, by the group's key.
    proposals = models.JSONField()
    model = models.TextField()
    prompt_version = models.TextField()
    # What the API reported. All zero where nothing was called.
    input_tokens = models.BigIntegerField()
    output_tokens = models.BigIntegerField()
    cache_read_tokens = models.BigIntegerField()
    cache_write_tokens = models.BigIntegerField()

    class Meta:
        db_table = "sheet_reading"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "request"], name="sheet_reading_request_uniq"
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=READING_OUTCOMES),
                name="sheet_reading_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(disposition__in=READING_DISPOSITIONS),
                name="sheet_reading_disposition_check",
            ),
            models.CheckConstraint(
                condition=Q(input_tokens__gte=0)
                & Q(output_tokens__gte=0)
                & Q(cache_read_tokens__gte=0)
                & Q(cache_write_tokens__gte=0),
                name="sheet_reading_counts_check",
            ),
        )


class AssociationRule(models.Model):
    """What a person recorded for one rule of an association. The row of the
    greatest id stands; the earlier ones are its history."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    rule = models.TextField()
    # The value: a number for the kinds that count, a choice or a text for
    # those two, and neither where no rule is set.
    kind = models.TextField()
    number = models.BigIntegerField(null=True)
    choice = models.TextField(null=True)
    text = models.TextField(null=True)
    # The sentence it rests on and where that stands, or all three null.
    document = models.ForeignKey(Document, on_delete=models.PROTECT, null=True)
    section_number = models.TextField(null=True)
    quotation = models.TextField(null=True)
    # The reading that gave the value, or null for one a person typed or
    # changed.
    reading = models.ForeignKey(SheetReading, on_delete=models.PROTECT, null=True)
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "association_rule"
        indexes = (
            models.Index(
                fields=["company", "association", "rule", "-id"],
                name="association_rule_latest_idx",
            ),
        )
        constraints = (
            models.CheckConstraint(
                condition=Q(kind__in=VALUE_KINDS), name="association_rule_kind_check"
            ),
        )

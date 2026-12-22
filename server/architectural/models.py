"""An owner's request to change the outside of a home, the day it is to be
decided by, and what the association decided
(docs/specs/m2-3-architectural-requests.md, "The tables").

The four tables carry company_id and are fenced by row-level security,
with FORCE, in the migration that creates them, and all are append-only:
that migration leaves the app role SELECT and INSERT, and adds triggers
that refuse UPDATE, DELETE and TRUNCATE for every role. It also holds the
checks written in SQL, which fields go with which outcome among them, and
the keys that hold a home and a document to the request's association and a
correction to the request it corrects. The second migration does the same for
the fourth table, what the agent found for a request in its association's
documents (docs/specs/m4-8-architectural-request-agent.md).

A request's status is not stored: the one rule is `architectural/status.py`.
Nor is which day stands: that rule is `architectural/due.py`.
"""

from typing import Literal

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
from actions.models import Agent, Proposal
from documents.models import Document
from portal.models import PortalUser
from tenancy.models import Association, Unit

# How long a request, and the text of a decision, may be, in characters,
# after the white space at the two ends is removed.
MAX_REQUEST_LENGTH = 2_000
MAX_DECISION_TEXT_LENGTH = 2_000
# How many requests one login may send on one day of the database's date.
REQUESTS_A_DAY = 5

# The six kinds of the world's requests (ARC_PROJECT_TYPES of
# world/params.py), and one for anything else.
Kind = Literal["paint", "fence", "roof", "solar", "landscaping", "addition", "other"]
KINDS = ["paint", "fence", "roof", "solar", "landscaping", "addition", "other"]

# Who decides: the committee or the board, outside the product.
DecidedBy = Literal["committee", "board"]
DECIDERS = ["committee", "board"]

Outcome = Literal[
    "approved",
    "approved_with_conditions",
    "denied",
    "more_information",
    "closed",
    "not_decided",
]
OUTCOMES = [
    "approved",
    "approved_with_conditions",
    "denied",
    "more_information",
    "closed",
    "not_decided",
]
# The three the association decided. Each names who decided, the day and one
# section of the association's documents; the other three name none of them.
DECISIONS = ["approved", "approved_with_conditions", "denied"]
# A correction alone: the record it takes the place of was a mistake, and
# the request waits again.
NOT_DECIDED = "not_decided"
# The outcomes that hold no text. The other four each hold one.
WITHOUT_TEXT = ["approved", NOT_DECIDED]


class ArchitecturalRequest(models.Model):
    """What an owner asked to change, as they typed it. Never edited or
    deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # The login that sent it. A co-owner's login never reads it.
    portal_user = models.ForeignKey(PortalUser, on_delete=models.PROTECT)
    # The home, and the association it is a home of.
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    kind = models.TextField()
    # 1 to 2,000 characters.
    text = models.TextField()
    # The database's date when it was sent. The limit of a day counts it.
    sent_on = models.DateField()
    # The earlier request this one sends again, or null.
    follows = models.ForeignKey("self", null=True, on_delete=models.PROTECT)

    class Meta:
        db_table = "architectural_request"
        constraints = (
            # A request is sent again once.
            models.UniqueConstraint(
                fields=["company", "follows"],
                name="architectural_request_follows_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=KINDS), name="architectural_request_kind_check"
            ),
        )


class ArchitecturalDecideBy(models.Model):
    """A day a person recorded for a request to be decided by. Of several
    rows of one request the one recorded last stands. Never edited or
    deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    request = models.ForeignKey(ArchitecturalRequest, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    day = models.DateField()
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "architectural_decide_by"


class ArchitecturalDecision(models.Model):
    """What a person recorded of a request: what the association decided, a
    call for more information, a closing with no decision, or that nothing
    was decided after all. A correction names in `replaces` the record it
    takes the place of, so the records of a request are one line, and the
    one no other replaces stands. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    request = models.ForeignKey(ArchitecturalRequest, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    replaces = models.ForeignKey("self", null=True, on_delete=models.PROTECT)
    outcome = models.TextField()
    # Set for the three decisions, and null for the other three outcomes.
    decided_by = models.TextField(null=True)
    decided_on = models.DateField(null=True)
    document = models.ForeignKey(Document, null=True, on_delete=models.PROTECT)
    section_number = models.TextField(null=True)
    # The conditions, the reason or what is needed, as the owner reads it: 1
    # to 2,000 characters. Null for `approved` and `not_decided`.
    text = models.TextField(null=True)
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "architectural_decision"
        constraints = (
            # A request has one first record, and a record is replaced once.
            models.UniqueConstraint(
                fields=["company", "request"],
                condition=Q(replaces__isnull=True),
                name="architectural_decision_first_uniq",
            ),
            models.UniqueConstraint(
                fields=["company", "replaces"],
                name="architectural_decision_replaces_uniq",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=OUTCOMES),
                name="architectural_decision_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(decided_by__isnull=True) | Q(decided_by__in=DECIDERS),
                name="architectural_decision_decided_by_check",
            ),
        )


# --- What the agent read of a request -----------------------------------------------
# (docs/specs/m4-8-architectural-request-agent.md)

# How long a quotation, and the name of a model or of a prompt, may be, in
# characters.
MAX_QUOTATION_LENGTH = 2_000
MAX_READING_MODEL_LENGTH = 200
# How many sections `asked` may name, and how many parts of one reply can
# have been dropped: the time limit, silence, three of `asked`, six of
# `given` and who looks after the part.
MAX_ASKED = 3
MAX_DROPPED = 12
# The most days a time limit gives a day for.
MAX_LIMIT_DAYS = 365

ReadingOutcome = Literal["read", "needs_person"]
READING_OUTCOMES = ["read", "needs_person"]
# What became of a request: `usable` exactly where it was read, and every
# other where a person looks in the documents.
ReadingDisposition = Literal[
    "usable",
    "level_off",
    "nothing_to_send",
    "tag_in_text",
    "too_large",
    "call_failed",
    "refused",
    "truncated",
    "unparsed",
    "invalid_answer",
]
READING_DISPOSITIONS = [
    "usable",
    "level_off",
    "nothing_to_send",
    "tag_in_text",
    "too_large",
    "call_failed",
    "refused",
    "truncated",
    "unparsed",
    "invalid_answer",
]
# Why a request that was read has no day: no time limit was found, or the
# rule by which the day was withheld from a sentence that is shown.
WithheldRule = Literal[
    "no_plain_days", "number_not_quoted", "other_number", "out_of_range"
]
NO_LIMIT = "no_limit"
NO_DAY = [
    NO_LIMIT,
    "no_plain_days",
    "number_not_quoted",
    "other_number",
    "out_of_range",
]
SilenceMeans = Literal["approved", "denied", "other"]
SILENCE_MEANS = ["approved", "denied", "other"]
UpkeepWho = Literal["association", "owner", "shared"]
UPKEEP_WHO = ["association", "owner", "shared"]
AskedThing = Literal["plans", "drawings", "samples", "colors", "materials"]
# What a person checks by hand, since the product takes no file: never
# called missing.
ByHandThing = Literal["plans", "drawings", "samples"]
BY_HAND = ["plans", "drawings", "samples"]
# What a request can be said not to name.
NamedThing = Literal["colors", "materials"]
NAMED_THINGS = ["colors", "materials"]
ReadingPart = Literal["limit", "silence", "asked", "given", "upkeep"]
DropRule = Literal[
    "malformed",
    "unknown_source",
    "false_quotation",
    "words_not_given",
    "who_not_quoted",
]


class ArchitecturalReading(models.Model):
    """What the agent found for one request in its association's documents.
    A request is read once. Never edited or deleted.

    It holds quotations, codes and numbers, and no sentence a model wrote:
    of a part that was dropped its name and the rule it broke. A source is
    `{document_id, section_number, quotation}`, as
    `log_architectural_reading` held it to the document when it ran."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    request = models.ForeignKey(ArchitecturalRequest, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    outcome = models.TextField()
    disposition = models.TextField()
    # The time to decide: its source and its number of days, which is null
    # where the sentence stands and no day is worked out from it.
    limit_source = models.JSONField(null=True)
    limit_days = models.SmallIntegerField(null=True)
    # The day worked out, or null, and then why none was: exactly one of the
    # two where the request was read.
    day = models.DateField(null=True)
    no_day = models.TextField(null=True)
    # What the documents say of a request nobody answers.
    silence_source = models.JSONField(null=True)
    silence_means = models.TextField(null=True)
    # An array of up to three `{source, things}`: what the rules ask for.
    asked = models.JSONField()
    # Whether the request was read for what it names, and what of colors and
    # materials it does not name: an array, empty where it was not read.
    given_read = models.BooleanField()
    missing = models.JSONField()
    # Who looks after the part of the home the request changes.
    upkeep_source = models.JSONField(null=True)
    upkeep_who = models.TextField(null=True)
    # An array of `{part, rule}`.
    dropped = models.JSONField()
    # The day that was proposed, or null: none is where a person had
    # recorded one.
    proposal = models.ForeignKey(Proposal, on_delete=models.PROTECT, null=True)
    # How many sections in force the request held; 0 where none was sent.
    sections_sent = models.SmallIntegerField()
    model = models.TextField()
    prompt_version = models.TextField()
    # What the API reported. All zero where nothing was called.
    input_tokens = models.BigIntegerField()
    output_tokens = models.BigIntegerField()
    cache_read_tokens = models.BigIntegerField()
    cache_write_tokens = models.BigIntegerField()

    class Meta:
        db_table = "architectural_reading"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "request"],
                name="architectural_reading_request_uniq",
            ),
            models.UniqueConstraint(
                fields=["company", "proposal"],
                name="architectural_reading_proposal_uniq",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=READING_OUTCOMES),
                name="architectural_reading_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(disposition__in=READING_DISPOSITIONS),
                name="architectural_reading_disposition_check",
            ),
            models.CheckConstraint(
                condition=Q(no_day__isnull=True) | Q(no_day__in=NO_DAY),
                name="architectural_reading_no_day_check",
            ),
            models.CheckConstraint(
                condition=Q(silence_means__isnull=True)
                | Q(silence_means__in=SILENCE_MEANS),
                name="architectural_reading_silence_means_check",
            ),
            models.CheckConstraint(
                condition=Q(upkeep_who__isnull=True) | Q(upkeep_who__in=UPKEEP_WHO),
                name="architectural_reading_upkeep_who_check",
            ),
            models.CheckConstraint(
                condition=Q(sections_sent__gte=0)
                & Q(input_tokens__gte=0)
                & Q(output_tokens__gte=0)
                & Q(cache_read_tokens__gte=0)
                & Q(cache_write_tokens__gte=0),
                name="architectural_reading_counts_check",
            ),
        )

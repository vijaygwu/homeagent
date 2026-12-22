"""An owner's request to change the outside of a home, the day it is to be
decided by, and what the association decided
(docs/specs/m2-3-architectural-requests.md, "The tables").

The three tables carry company_id and are fenced by row-level security,
with FORCE, in the migration that creates them, and all are append-only:
the same migration leaves the app role SELECT and INSERT, and adds triggers
that refuse UPDATE, DELETE and TRUNCATE for every role. It also holds the
checks written in SQL, which fields go with which outcome among them, and
the keys that hold a home and a document to the request's association and a
correction to the request it corrects.

A request's status is not stored: the one rule is `architectural/status.py`.
Nor is which day stands: that rule is `architectural/due.py`.
"""

from typing import Literal

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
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

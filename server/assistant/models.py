"""An owner's question asked in the portal, and what a person did with it
(docs/specs/m4-3-homeowner-assistant.md, "The tables" and "The two builds
of part one").

Both tables carry company_id and are fenced by row-level security, with
FORCE, in the migration that creates them, and both are append-only: the
same migration leaves the app role SELECT and INSERT, and adds triggers
that refuse UPDATE, DELETE and TRUNCATE for every role. It also holds the
checks written in SQL, the length of each text and that a reply's text goes
with its kind, and the key that holds a question's home to its association.

A question's status is not stored: the one rule is `assistant/status.py`.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
from portal.models import PortalUser
from tenancy.models import Association, Unit

# How long a question and a reply may be, in characters, after the white
# space at the two ends is removed.
MAX_QUESTION_LENGTH = 1_000
MAX_REPLY_LENGTH = 4_000
# How many questions one login may ask on one day of the database's date.
QUESTIONS_A_DAY = 10

# What finished a question: a person's reply, or a closing with none.
HANDLING_KINDS = ["replied", "closed"]


class OwnerQuestion(models.Model):
    """What an owner asked, as they typed it. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # The login that asked. A co-owner's login never reads it.
    portal_user = models.ForeignKey(PortalUser, on_delete=models.PROTECT)
    # The home the owner chose, and the association it is a home of.
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    # The database's date when it was asked. The limit of a day counts it.
    asked_on = models.DateField()
    # 1 to 1,000 characters.
    text = models.TextField()

    class Meta:
        db_table = "owner_question"


class OwnerQuestionHandling(models.Model):
    """What a person did with a question: a reply the owner reads in the
    portal, or a closing without one. A question has one or none. Never
    edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    question = models.ForeignKey(OwnerQuestion, on_delete=models.PROTECT)
    kind = models.TextField()
    # 1 to 4,000 characters, and set exactly when the kind is `replied`.
    reply = models.TextField(null=True)
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "owner_question_handling"
        constraints = (
            # A question is finished once.
            models.UniqueConstraint(
                fields=["company", "question"],
                name="owner_question_handling_question_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=HANDLING_KINDS),
                name="owner_question_handling_kind_check",
            ),
        )

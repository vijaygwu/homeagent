"""An owner's question asked in the portal, what the assistant made of it,
and what a person did with it (docs/specs/m4-3-homeowner-assistant.md, "The
tables").

The five tables carry company_id and are fenced by row-level security, with
FORCE, in the migration that creates them, and all are append-only: the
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
from actions.models import Agent, Proposal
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

# How many picks and how many codes a reply of the model may hold, and how
# long a quotation may be, in characters.
MAX_PICKS = 6
MAX_CODES = 5
MAX_QUOTATION_LENGTH = 2_000
MAX_READING_MODEL_LENGTH = 200

# What became of a question the assistant read: its answer was posted, waits
# for a person as a proposal, or a person has the question.
READING_OUTCOMES = ["answered", "proposed", "needs_person"]
# `usable` exactly when the outcome is not `needs_person`.
READING_DISPOSITIONS = [
    "usable",
    "level_off",
    "nothing_to_send",
    "tag_in_text",
    "too_large",
    "not_the_askers_home",
    "not_cleared",
    "call_failed",
    "refused",
    "truncated",
    "unparsed",
    "invalid_answer",
    "nothing_usable",
    "nothing_picked",
    "blocked",
]
# What a reply leaves for a person, and the rules a pick is left out by.
PERSON_CODES = ["not_answered", "report", "complaint", "request", "other"]
PICK_RULES = ["malformed", "unknown_source", "false_quotation", "repeated"]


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


class AssistantAnswer(models.Model):
    """An answer of picks the owner reads: sections quoted word for word, and
    figures of the home's account. A question has one or none. Never edited
    or deleted.

    `parts` is an array of 1 to 6, each a section with its title, number,
    heading and quotation, or a group of figures, each with its text and its
    value, as `post_assistant_answer` read them when it ran."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    question = models.ForeignKey(OwnerQuestion, on_delete=models.PROTECT)
    parts = models.JSONField()
    # The database's date when the account was read, and the day the owner
    # reads the figures as of.
    as_of = models.DateField()
    # Who posted it: the person who approved or posted it, or the agent
    # where it posted alone. Exactly one.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT, null=True)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT, null=True)

    class Meta:
        db_table = "assistant_answer"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "question"], name="assistant_answer_question_uniq"
            ),
            models.CheckConstraint(
                condition=Q(staff_user__isnull=False, agent__isnull=True)
                | Q(staff_user__isnull=True, agent__isnull=False),
                name="assistant_answer_poster_check",
            ),
        )


class AssistantReading(models.Model):
    """What the assistant made of one question. A question is read once.
    Never edited or deleted.

    It holds no word of a model: the codes, and of a pick that was left out
    its place and the rule it broke."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    question = models.ForeignKey(OwnerQuestion, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    outcome = models.TextField()
    disposition = models.TextField()
    # An array of PERSON_CODES, and an array of `{pick, rule}`, the pick by
    # its place counted from 1.
    codes = models.JSONField()
    left_out = models.JSONField()
    # Set exactly when the outcome is `proposed`, and `answered`.
    proposal = models.ForeignKey(Proposal, on_delete=models.PROTECT, null=True)
    answer = models.ForeignKey(AssistantAnswer, on_delete=models.PROTECT, null=True)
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
        db_table = "assistant_reading"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "question"], name="assistant_reading_question_uniq"
            ),
            models.UniqueConstraint(
                fields=["company", "proposal"], name="assistant_reading_proposal_uniq"
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=READING_OUTCOMES),
                name="assistant_reading_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(disposition__in=READING_DISPOSITIONS),
                name="assistant_reading_disposition_check",
            ),
            models.CheckConstraint(
                condition=Q(sections_sent__gte=0)
                & Q(input_tokens__gte=0)
                & Q(output_tokens__gte=0)
                & Q(cache_read_tokens__gte=0)
                & Q(cache_write_tokens__gte=0),
                name="assistant_reading_counts_check",
            ),
        )


class PersonAsked(models.Model):
    """The owner pressed **Ask a person** under an answer. Once for a
    question. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    question = models.ForeignKey(OwnerQuestion, on_delete=models.PROTECT)

    class Meta:
        db_table = "person_asked"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "question"], name="person_asked_question_uniq"
            ),
        )

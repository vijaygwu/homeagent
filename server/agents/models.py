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

The lender questionnaire agent has three tables of its own, made by the
app's second migration with the same fence, the same triggers and the same
grants: a lender's questions about one home as they arrived, what the agent
made of them, and the answers a person finalized. A questionnaire's status
is not stored either: `finalized` with an answer sheet; otherwise `new`
with no draft, `drafted` while its draft's proposal is pending, and
`needs_person` in every other case.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company
from actions.models import Agent, Proposal
from audit.models import ACTOR_TYPES
from ledger.models import Period
from tenancy.models import Association, Unit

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


# --- The lender questionnaire agent ---------------------------------------------

# How long a lender's name and one of its questions may be, in characters,
# after the white space at its two ends is removed, and how many questions
# a questionnaire may hold. Twenty is what one call's tokens hold with room
# to think; a longer form is taken in as two.
MAX_LENDER_NAME_LENGTH = 200
MAX_QUESTION_LENGTH = 1_000
MAX_QUESTIONS = 20
# How long an answer's sentence and its bare value may be.
MAX_ANSWER_LENGTH = 600
MAX_VALUE_LENGTH = 200

# What became of a questionnaire: a proposal to finalize the agent's
# answers, or a person must look.
DRAFT_OUTCOMES = ["proposed", "needs_person"]
# How it got there. `drafted`: the reply was a draft and it was proposed.
# `invalid_answer`: a reply that is no draft. `too_large`: the request was
# too large to send. `refused`, `truncated`, `unparsed`: no usable reply.
# `blocked`: the action layer did not take the proposal. The outcome is
# `proposed` exactly when this is `drafted`.
DRAFT_DISPOSITIONS = [
    "drafted",
    "invalid_answer",
    "too_large",
    "refused",
    "truncated",
    "unparsed",
    "blocked",
]
# Why one answer of a draft was set aside, in the order the rules are
# tried in: the first an answer breaks is the one recorded. The first is
# for a question the reply has no answer for.
UNUSABLE_RULES = [
    "missing_answer",
    "text_length",
    "malformed_source",
    "unknown_document",
    "unknown_section",
    "unknown_figure",
    "replaced_section",
    "uncited_value",
    "source_without_value",
]
# The three labels an answer carries.
ANSWER_LABELS = ["supported", "needs_confirmation", "not_found"]
# The sentence that stands in a draft where an answer was set aside. No
# finalized sheet may hold it: a person answers every question the draft
# could not.
PLACEHOLDER_ANSWER = "No usable answer was drafted for this question."


class LenderQuestionnaire(models.Model):
    """A lender's questions about one home, as they arrived. Never edited
    or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    # A home of that association: the command checks it.
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    # 1 to 200 characters.
    lender_name = models.TextField()
    received_date = models.DateField()
    # An array of 1 to 20 strings, each 1 to 1,000 characters, in the
    # lender's order.
    questions = models.JSONField()
    # The actor that took it in. `received_by_id` is null exactly when the
    # type is `system`.
    received_by_type = models.TextField()
    received_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "lender_questionnaire"
        constraints = (
            models.CheckConstraint(
                condition=Q(received_by_type__in=ACTOR_TYPES),
                name="lender_questionnaire_received_by_type_check",
            ),
        )


class QuestionnaireDraft(models.Model):
    """What the agent made of one questionnaire. A questionnaire is drafted
    once. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    questionnaire = models.ForeignKey(LenderQuestionnaire, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    # The closed month the data sheet was for.
    as_of_period = models.ForeignKey(Period, on_delete=models.PROTECT)
    outcome = models.TextField()
    disposition = models.TextField()
    # Set exactly when the outcome is `proposed`.
    proposal = models.ForeignKey(Proposal, on_delete=models.PROTECT, null=True)
    # Set exactly when the outcome is `needs_person`: 1 to 500 characters.
    reason = models.TextField(null=True)
    # An array of `{question, rule}`, in question order: the answers that
    # were set aside. Empty unless the outcome is `proposed`.
    unusable = models.JSONField()
    # The model id, and the name of the fixed text it was given.
    model = models.TextField()
    prompt_version = models.TextField()
    # What the API reported for the call. All zero for a model that calls
    # nothing.
    input_tokens = models.BigIntegerField()
    output_tokens = models.BigIntegerField()
    cache_read_tokens = models.BigIntegerField()
    cache_write_tokens = models.BigIntegerField()

    class Meta:
        db_table = "questionnaire_draft"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "questionnaire"],
                name="questionnaire_draft_questionnaire_uniq",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=DRAFT_OUTCOMES),
                name="questionnaire_draft_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(disposition__in=DRAFT_DISPOSITIONS),
                name="questionnaire_draft_disposition_check",
            ),
            models.CheckConstraint(
                condition=Q(input_tokens__gte=0)
                & Q(output_tokens__gte=0)
                & Q(cache_read_tokens__gte=0)
                & Q(cache_write_tokens__gte=0),
                name="questionnaire_draft_tokens_check",
            ),
        )


class QuestionnaireAnswerSheet(models.Model):
    """The answers a person finalized for one questionnaire. A
    questionnaire is finalized once. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    questionnaire = models.ForeignKey(LenderQuestionnaire, on_delete=models.PROTECT)
    # The closed month the figures are of.
    as_of_period = models.ForeignKey(Period, on_delete=models.PROTECT)
    # An array, one item for each question, in order, each `{question,
    # label, answer, value, sources}`. A section source is `{kind,
    # document_id, section}`; a figure source `{kind, figure, text, value}`,
    # the figure's text and value being those the data sheet gave when the
    # sheet was finalized.
    answers = models.JSONField()
    # The actor that finalized it. `finalized_by_id` is null exactly when
    # the type is `system`.
    finalized_by_type = models.TextField()
    finalized_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "questionnaire_answer_sheet"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "questionnaire"],
                name="questionnaire_answer_sheet_questionnaire_uniq",
            ),
            models.CheckConstraint(
                condition=Q(finalized_by_type__in=ACTOR_TYPES),
                name="questionnaire_answer_sheet_finalized_by_type_check",
            ),
        )

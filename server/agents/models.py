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
`needs_person` in every other case. The app's fourth migration gives a
draft the number of replies that were asked for it.

The board report agent has one table, made by the app's third migration
with the same fence, triggers and grants: what the agent made of one
closed month of an association, a draft of the manager's report or the
reason a person must write it.

The close agent has one table as well, with the same fence, triggers and
grants: what it made of an association's earliest open month, the steps
that close it, each proposed, or the reason a person must look first.

The inbox's next step has two tables, made by the app's sixth migration
with the same fence, triggers and grants: what a person did with one
email, and that a person called two emails different invoices
(docs/specs/i2-a-next-step-in-the-inbox.md). An email's status puts what a
person did first: `recorded_by_hand` or `set_aside`, by its row of
`email_handling`, and otherwise what the three lines above give.

The blind check has three tables, made by the app's eighth migration with
the same fence, triggers and grants: what a person entered for an email
before seeing what the agent wrote, who was right where the two differ, and
a mistake found later in a bill that was recorded from an agent's reading
(docs/specs/a1-agent-track-record.md). Whether an answer is covered, and
what a check has come to, is not stored: `agents/checks.py` works both out.
"""

from typing import TYPE_CHECKING, Any

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
from actions.models import Agent, Proposal
from audit.models import ACTOR_TYPES
from ledger.models import Account, Period, VendorBill
from tenancy.models import Association, Unit, Vendor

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
    # Whether the proposal was picked for a blind check, by `actions/draw.py`.
    # Null means that the coding is no part of any record of checks: an
    # eval's, the stand-in's outside the demo's step, and every one made
    # before there were checks. Never true for one that needs a person.
    drawn = models.BooleanField(null=True)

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
# How long each part of a lender's contact may be, in characters, after the
# white space at its two ends is removed
# (docs/specs/w1-when-it-is-due.md).
MAX_CONTACT_NAME_LENGTH = 200
MAX_CONTACT_EMAIL_LENGTH = 320
MAX_CONTACT_PHONE_LENGTH = 40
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
# The most replies that are asked for one questionnaire: what a draft's
# `calls` may hold. The runner's own number is `REPLY_CALLS` of
# agents/questionnaire.py, and a test holds the two to each other.
MAX_DRAFT_CALLS = 3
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
    # The day the lender asks for the answers by, and the lender's contact:
    # a name of 1 to 200 characters, an email address of 1 to 320, kept as
    # it was typed, and a phone number of 1 to 40. Each of the four stands
    # alone and is null for a questionnaire that came without it. The
    # lengths are checks of the database, written in the migration.
    return_by = models.DateField(null=True)
    contact_name = models.TextField(null=True)
    contact_email = models.TextField(null=True)
    contact_phone = models.TextField(null=True)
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
    # The model id, and the name of the fixed text it was given: those of
    # the reply that stands.
    model = models.TextField()
    prompt_version = models.TextField()
    # What the API reported, summed over the replies that came. All zero
    # for a model that calls nothing.
    input_tokens = models.BigIntegerField()
    output_tokens = models.BigIntegerField()
    cache_read_tokens = models.BigIntegerField()
    cache_write_tokens = models.BigIntegerField()
    # How many replies the runner asked for, whether or not the last came:
    # 1 to 3. A reply that is not whole is asked for again, and the reply
    # that leaves the fewest questions without a usable answer stands;
    # nothing of the others is stored. The database gives 1 to a row that
    # names none, as every row written before the runner asked again reads.
    calls = models.SmallIntegerField(db_default=1)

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
            models.CheckConstraint(
                condition=Q(calls__gte=1) & Q(calls__lte=MAX_DRAFT_CALLS),
                name="questionnaire_draft_calls_check",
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


# --- The board report agent -----------------------------------------------------

# What became of a closed month: a draft of the manager's report, proposed
# as the note of that month's board packet, or a person must write it.
REPORT_OUTCOMES = ["drafted", "needs_person"]
# Why a month needs a person. `invalid_report`: a reply the checks refused.
# `too_large`: the request was too large to send. `refused`, `truncated`,
# `unparsed`: no usable reply. A drafted month has none.
REPORT_DISPOSITIONS = [
    "invalid_report",
    "too_large",
    "refused",
    "truncated",
    "unparsed",
]
# The kinds of statement a report is made of, in the plan's order.
REPORT_KINDS = ["cash", "result", "over_budget", "owners", "bills_waiting"]
# How long one statement of a report may be, in characters.
MAX_STATEMENT_LENGTH = 400
# A plan has at most seven items: cash, the result, three accounts, the
# owners and the bills that wait.
MAX_STATEMENTS = 7
# The SHA-256 of a month's sheet, as lowercase hexadecimal.
SHA256_LENGTH = 64


class BoardReportDraft(models.Model):
    """What the board report agent made of one closed month of an
    association. A month is drafted once. Never edited or deleted.

    A `drafted` row names the pending proposal of `make_board_packet` whose
    note is the report, and keeps the note and, for each statement, what it
    rests on. A `needs_person` row says why, in a fixed sentence that holds
    nothing of a reply.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    # The closed month the report is about: a month of that association.
    period = models.ForeignKey(Period, on_delete=models.PROTECT)
    outcome = models.TextField()
    # Both set exactly when the outcome is `needs_person`; the reason is 1
    # to 500 characters.
    disposition = models.TextField(null=True)
    reason = models.TextField(null=True)
    # Both set exactly when the outcome is `drafted`: the proposal of
    # `make_board_packet`, and the report, which is that proposal's note,
    # 1 to 5,000 characters.
    proposal = models.ForeignKey(Proposal, on_delete=models.PROTECT, null=True)
    note = models.TextField(null=True)
    # For a drafted month, an array with one item for each statement of the
    # report, in order: `{kind, text, figures, bills}`, with each figure
    # `{name, text, value}` and each bill `{vendor, invoice_number,
    # invoice_date, amount}`. Empty otherwise.
    statements = models.JSONField()
    # The SHA-256 of the month's sheet, figures and bills, as it stood when
    # the month was drafted.
    figures_sha256 = models.TextField()
    # The model id, and the name of the fixed text it was given.
    model = models.TextField()
    prompt_version = models.TextField()
    # What the API reported for the call. All zero when no call was made.
    input_tokens = models.BigIntegerField()
    output_tokens = models.BigIntegerField()
    cache_read_tokens = models.BigIntegerField()
    cache_write_tokens = models.BigIntegerField()

    class Meta:
        db_table = "board_report_draft"
        constraints = (
            # A month of an association is drafted once.
            models.UniqueConstraint(
                fields=["company", "association", "period"],
                name="board_report_draft_association_period_uniq",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=REPORT_OUTCOMES),
                name="board_report_draft_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(disposition__isnull=True)
                | Q(disposition__in=REPORT_DISPOSITIONS),
                name="board_report_draft_disposition_check",
            ),
            models.CheckConstraint(
                condition=Q(input_tokens__gte=0)
                & Q(output_tokens__gte=0)
                & Q(cache_read_tokens__gte=0)
                & Q(cache_write_tokens__gte=0),
                name="board_report_draft_tokens_check",
            ),
        )


# --- The close agent ------------------------------------------------------------

# What the close agent made of an association's earliest open month: the
# steps that close it, each proposed, or a person must look first.
CLOSE_OUTCOMES = ["prepared", "needs_person"]
# Why a month needs a person, as the month's sheet names it: the year
# before is not closed, the books do not tie, a line of a bank statement
# matches no rule, or the bank and the books would not agree after the
# steps. A prepared month has none.
CLOSE_REASONS = ["prior_year_open", "not_tied", "unplaced_line", "out_of_balance"]


class ClosePreparation(models.Model):
    """What the close agent made of one open month of an association, at
    one run: the close agent's one table, made by the migration
    `0005_close_desk` with the fence, the triggers and the grants of the
    agents' other tables (docs/specs/m4-5-1-close-desk.md). Never edited
    or deleted. A month can be prepared more than once, each
    time under the next number: after its steps were rejected, or after
    the reason it needed a person for changed.

    A `prepared` row keeps the steps in their order, each the name of a
    command and the proposal of it, the month's sheet as it was hashed, and
    that hash. A `needs_person` row keeps the reason and none of the three.
    What a preparation has come to is not stored: it is read from its
    proposals and from the books, in `agents/close_api.py`.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    # The month that was prepared: a month of that association.
    period = models.ForeignKey(Period, on_delete=models.PROTECT)
    # From 1, for each month of an association.
    number = models.IntegerField()
    outcome = models.TextField()
    # Set exactly when the outcome is `needs_person`: one of CLOSE_REASONS.
    reason = models.TextField(null=True)
    # For a prepared month, an array with one item for each step, in the
    # order they are to be carried out: `{command, proposal_id}`. Empty
    # otherwise.
    steps = models.JSONField()
    # For a prepared month, what was hashed, as named values: the month,
    # the number of entries, and for each bank account its id, its
    # statement's id, closing balance and number of lines, each fee and
    # interest line of the statement, and the three figures of the books
    # after the steps. Null otherwise.
    sheet = models.JSONField(null=True)
    # The SHA-256 of `sheet` in the world's canonical form of JSON. Null
    # for a month that needs a person.
    figures_sha256 = models.TextField(null=True)

    class Meta:
        db_table = "close_preparation"
        constraints = (
            # One row to an association, a month and a number.
            models.UniqueConstraint(
                fields=["company", "association", "period", "number"],
                name="close_preparation_association_period_number_uniq",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=CLOSE_OUTCOMES),
                name="close_preparation_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(reason__isnull=True) | Q(reason__in=CLOSE_REASONS),
                name="close_preparation_reason_check",
            ),
            models.CheckConstraint(
                condition=Q(number__gte=1), name="close_preparation_number_check"
            ),
        )


# --- The inbox's next step ------------------------------------------------------

# What a person did with an email: recorded its bill by hand, or set the
# email aside with nothing recorded in the books.
HANDLING_KINDS = ["recorded_by_hand", "set_aside"]
# Why an email was set aside. `other` comes with a few words, the note.
SET_ASIDE_REASONS = ["not_invoice", "duplicate", "wrong_company", "other"]
# How long the note of `other` may be, in characters.
MAX_NOTE_LENGTH = 200


class EmailHandling(models.Model):
    """What a person did with one email: one of the two tables of the
    inbox's next step, made by the migration `0006_inbox_next_step` with
    the fence, the triggers and the grants of the agents' other tables
    (docs/specs/i2-a-next-step-in-the-inbox.md). An email is finished once.
    Never edited or deleted.

    The same migration holds the checks written in SQL: a bill is named
    exactly when the kind is `recorded_by_hand`, a reason is given exactly
    when it is `set_aside`, and a note of 1 to 200 characters exactly when
    that reason is `other`.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    email = models.ForeignKey(InboundEmail, on_delete=models.PROTECT)
    # One of HANDLING_KINDS.
    kind = models.TextField()
    # Set exactly when the kind is `recorded_by_hand`: the bill that stands
    # under the email's key. DO_NOTHING, as an approval's reference to its
    # bill is (ledger/models.py): a bill is never deleted, and it is the
    # database that refuses, for every role.
    bill = models.ForeignKey(VendorBill, on_delete=models.DO_NOTHING, null=True)
    # Set exactly when the kind is `set_aside`: one of SET_ASIDE_REASONS.
    reason = models.TextField(null=True)
    # Set exactly when the reason is `other`: 1 to 200 characters.
    note = models.TextField(null=True)
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "email_handling"
        constraints = (
            # An email is finished once.
            models.UniqueConstraint(
                fields=["company", "email"], name="email_handling_email_uniq"
            ),
            # A bill is named by one email. Two rows with no bill stand
            # apart: a unique key takes two nulls for two values.
            models.UniqueConstraint(
                fields=["company", "bill"], name="email_handling_bill_uniq"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=HANDLING_KINDS),
                name="email_handling_kind_check",
            ),
            models.CheckConstraint(
                condition=Q(reason__isnull=True) | Q(reason__in=SET_ASIDE_REASONS),
                name="email_handling_reason_check",
            ),
        )


class DifferentInvoices(models.Model):
    """A person said that two emails are different invoices: the other
    table of the inbox's next step, made by the same migration with the
    same fence, triggers and grants. The first email is the one with the
    smaller id, as the database compares ids, which a check of that
    migration holds, so that a pair has one form. Never edited or
    deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # The two of a pair name no way back from an email.
    first_email = models.ForeignKey(
        InboundEmail, on_delete=models.PROTECT, related_name="+"
    )
    second_email = models.ForeignKey(
        InboundEmail, on_delete=models.PROTECT, related_name="+"
    )
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "different_invoices"
        constraints = (
            # A pair is recorded once.
            models.UniqueConstraint(
                fields=["company", "first_email", "second_email"],
                name="different_invoices_pair_uniq",
            ),
        )


# --- The blind check --------------------------------------------------------------

# What a person's bill and the agent's can differ in, in the order a page
# gives them. The last stands alone: the person says the email holds no
# bill to record.
CHECK_FIELDS = [
    "association",
    "vendor",
    "invoice_number",
    "invoice_date",
    "amount",
    "account",
    "not_a_bill",
]
# Who was right where the two differ.
VERDICTS = ["agent_right", "agent_wrong"]
# How long the words about a mistake may be, in characters.
MAX_MISTAKE_NOTE_LENGTH = 500

if TYPE_CHECKING:
    _TextArrayBase = models.Field[list[str], list[str]]
else:
    _TextArrayBase = models.Field


class TextArrayField(_TextArrayBase):
    """A `text[]` of PostgreSQL: a list of strings, read and written as
    psycopg reads and writes one. Django's own array field asks for
    `django.contrib.postgres` among the installed apps, which sends
    statements of its own on every new connection; this needs neither. It
    has no lookup of its own: nothing filters by what is in one."""

    def db_type(self, connection: Any) -> str:
        return "text[]"


class InvoiceCheck(models.Model):
    """What a person entered for one email before seeing what the agent
    wrote, and in what the two differ. An email is checked once. Never
    edited or deleted.

    The migration holds the checks written in SQL: the six parts of a bill
    are all null where the person says the email holds none and all set
    otherwise, and `differs` holds names of CHECK_FIELDS, each once,
    `not_a_bill` alone exactly where the person said so.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    email = models.ForeignKey(InboundEmail, on_delete=models.PROTECT)
    coding = models.ForeignKey(InvoiceCoding, on_delete=models.PROTECT)
    not_a_bill = models.BooleanField()
    association = models.ForeignKey(Association, on_delete=models.PROTECT, null=True)
    vendor = models.ForeignKey(Vendor, on_delete=models.PROTECT, null=True)
    expense_account = models.ForeignKey(Account, on_delete=models.PROTECT, null=True)
    invoice_number = models.TextField(null=True)
    invoice_date = models.DateField(null=True)
    amount_cents = models.BigIntegerField(null=True)
    # Empty where the two are the same.
    differs = TextArrayField()
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "invoice_check"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "email"], name="invoice_check_email_uniq"
            ),
        )


class InvoiceCheckRuling(models.Model):
    """Who was right where a check differs. The one with the greatest
    number stands, and a second is another person's. Never edited or
    deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # Django keeps `check` for a method of every model, so the reference
    # has a longer name here; the column is `check_id`.
    invoice_check = models.ForeignKey(
        InvoiceCheck, on_delete=models.PROTECT, db_column="check_id"
    )
    # 1, or 2 for the ruling of another person.
    number = models.SmallIntegerField()
    verdict = models.TextField()
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "invoice_check_ruling"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "invoice_check", "number"],
                name="invoice_check_ruling_number_uniq",
            ),
            models.UniqueConstraint(
                fields=["company", "invoice_check", "staff_user"],
                name="invoice_check_ruling_staff_uniq",
            ),
            models.CheckConstraint(
                condition=Q(number__in=[1, 2]),
                name="invoice_check_ruling_number_check",
            ),
            models.CheckConstraint(
                condition=Q(verdict__in=VERDICTS),
                name="invoice_check_ruling_verdict_check",
            ),
        )


class InvoiceMistake(models.Model):
    """A mistake a person found later in a bill that was recorded from an
    agent's reading of an email. One for an email. It changes no bill.
    Never edited or deleted.

    The migration holds the checks written in SQL: `fields` holds names of
    CHECK_FIELDS, each once, the note is 1 to 500 characters, and there is
    a field or a note.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    email = models.ForeignKey(InboundEmail, on_delete=models.PROTECT)
    fields = TextArrayField()
    note = models.TextField(null=True)
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "invoice_mistake"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "email"], name="invoice_mistake_email_uniq"
            ),
        )

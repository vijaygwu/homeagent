"""An owner's email as it came, the reply a person finalized for it, and
what finished it (docs/specs/m4-2-1-owner-emails.md, "Tables").

The three tables carry company_id and are fenced by row-level security,
with FORCE, in the migration that creates them. All three are append-only:
the same migration leaves the app role SELECT and INSERT, and adds triggers
that refuse UPDATE, DELETE and TRUNCATE for every role. It also holds the
checks written in SQL: the length of each text, that a reply's digest is
the SHA-256 of its letter, and which of a handling's columns go with which
kind; and the key that holds a reply's home to the reply's association.

An owner's email is no row of `inbound_email`: the invoice agent's runner
takes up every email of that table nobody has finished, and an owner's
email is never an invoice.

An email's status is not stored. It is `replied` or `set_aside` by its row
of `owner_email_handling`, and otherwise `new`, `drafted` or `needs_person`
by its row of `owner_reply_draft` and that draft's proposal: the one rule is
`correspondence/status.py`.

A fourth table, `owner_reply_draft`, is what the Owner reply agent made of
one email (docs/specs/m4-2-2-owner-reply-agent.md, "The table and its
command"). The app's second migration creates it, fenced and append-only as
the three, with its own checks: a proposal exactly when the draft is
proposed, a reason exactly when it needs a person, and its home held to its
association by the key a reply's home is held by.
"""

from django.db import models
from django.db.models import F, Q
from django.db.models.functions import UUID7, Length, Now
from django.db.models.lookups import GreaterThanOrEqual, LessThanOrEqual

from accounts.models import Company, StaffUser
from actions.models import Agent, Proposal
from audit.models import ACTOR_TYPES
from tenancy.models import Association, Unit

# How long each part of an email may be, in characters, after the white
# space at its two ends is removed: the lengths of an invoice email
# (agents/models.py), which a test holds these to.
MAX_SOURCE_KEY_LENGTH = 200
MAX_FROM_ADDRESS_LENGTH = 320
MAX_SUBJECT_LENGTH = 500
MAX_BODY_LENGTH = 20_000

# A reply is 1 to 12 parts. A part's point, what it answers in the writer's
# words, is 1 to 200 characters or none, its answer 1 to 4,000, and it
# cites at most 5 sources.
MAX_PARTS = 12
MAX_POINT_LENGTH = 200
MAX_ANSWER_LENGTH = 4_000
MAX_SOURCES = 5
# The letter code writes from the parts: 1 to 60,000 characters.
MAX_LETTER_LENGTH = 60_000
# The SHA-256 of a letter as UTF-8, as lowercase hexadecimal.
SHA256_LENGTH = 64

# What finished an email.
HANDLING_KINDS = ["replied", "set_aside"]
# Why a person set an email aside. `other` carries a note.
SET_ASIDE_REASONS = [
    "no_reply_needed",
    "not_for_us",
    "answered_another_way",
    "duplicate",
    "other",
]
MAX_NOTE_LENGTH = 200

# What the Owner reply agent made of an email: a draft that waits as a
# proposal, or an email that needs a person.
DRAFT_OUTCOMES = ["proposed", "needs_person"]
# What a draft came to. `drafted` goes with `proposed` and every other with
# `needs_person`: the reply held no answer; no answer of it could be used;
# it held more than a draft may; the model declined, was cut short, could
# not be read, or the request was too large to send; the email's own text
# holds a tag of the request's frame and was not sent; or the proposal was
# not taken.
DRAFT_DISPOSITIONS = [
    "drafted",
    "nothing_to_cite",
    "nothing_usable",
    "invalid_answer",
    "refused",
    "truncated",
    "unparsed",
    "too_large",
    "tag_in_text",
    "blocked",
]
# The rules a part of a reply can break, in the order they are tried: a
# part gets the first it breaks (agents/owner_reply.py, `check_reply`).
UNUSABLE_PART_RULES = [
    "unusable_text",
    "no_source",
    "malformed_source",
    "unknown_source",
    "unpaired_quotation",
    "false_quotation",
    "unquoted_section",
    "figure_not_stated",
    "uncited_figure",
    "stray_digit",
]
# A draft names at most 5 points it left open, each 1 to 200 characters.
MAX_LEFT_OPEN = 5
MAX_OPEN_POINT_LENGTH = 200
# Why a draft needs a person: 1 to 500 characters.
MAX_DRAFT_REASON_LENGTH = 500
# The model id and the name of the fixed text: each 1 to 200 characters.
MAX_DRAFT_MODEL_LENGTH = 200
# For how many answers of one reply a draft's agent asked again, at most
# (docs/specs/m4-2-3-owner-reply-repair.md, "The table and its command"),
# and the length of the name of the repair's fixed text: 1 to 200
# characters, as the draft's own.
MAX_REPAIR_CALLS = 3
MAX_REPAIR_VERSION_LENGTH = 200


class OwnerEmail(models.Model):
    """An owner's email as it came. Never edited or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # What whoever takes the email in knows it by, so that the same email is
    # not taken in twice: 1 to 200 characters.
    source_key = models.TextField()
    received_date = models.DateField()
    # As written, with any name the sender gave: 1 to 320 characters.
    from_address = models.TextField()
    # 0 to 500 characters.
    subject = models.TextField()
    # 1 to 20,000 characters.
    body = models.TextField()
    # The actor that took it in. `received_by_id` is null exactly when the
    # type is `system`.
    received_by_type = models.TextField()
    received_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "owner_email"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "source_key"],
                name="owner_email_company_source_key_uniq",
            ),
            models.CheckConstraint(
                condition=Q(received_by_type__in=ACTOR_TYPES),
                name="owner_email_received_by_type_check",
            ),
        )


class OwnerReply(models.Model):
    """The reply a person finalized for one email: its parts as they were
    sent, and the letter code wrote from them. An email has one reply or
    none. Never edited or deleted.

    The database holds that the home is a home of the association, by the
    key `unit` has of the company, the association and the id, which the
    migration has a reply name whole. The command holds it too, and
    refuses first, as `wrong_association`. A reply with no home names no
    unit.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    email = models.ForeignKey(OwnerEmail, on_delete=models.PROTECT)
    # The association whose documents the reply may cite.
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    # The home whose account the reply may cite, or none.
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, null=True)
    # The database's date when the reply was finalized: the day its figures
    # are of. No payload holds it.
    as_of = models.DateField()
    # An array, one item for each part, in order, each `{point, answer,
    # sources}`. A section source is `{kind, document_id, section}`; a
    # figure source `{kind, figure, text, value}`, the figure's text being
    # the one the home's sheet gave when the reply was finalized.
    parts = models.JSONField()
    # The letter as it was made: 1 to 60,000 characters.
    letter = models.TextField()
    # The SHA-256 of the letter as UTF-8, which the database holds it to.
    letter_sha256 = models.TextField()
    # The person who finalized. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "owner_reply"
        constraints = (
            # An email has one reply or none.
            models.UniqueConstraint(
                fields=["company", "email"], name="owner_reply_email_uniq"
            ),
        )


class OwnerEmailHandling(models.Model):
    """What finished an email: a reply, or a person set it aside. An email
    is finished once. Never edited or deleted.

    The migration holds the checks written in SQL: a reply is named exactly
    when the kind is `replied`, a reason is given exactly when it is
    `set_aside`, and a note of 1 to 200 characters exactly when that reason
    is `other`. The database does not hold that the reply named is the
    reply of the handling's own email: the handler writes the two rows
    together.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    email = models.ForeignKey(OwnerEmail, on_delete=models.PROTECT)
    # One of HANDLING_KINDS.
    kind = models.TextField()
    # Set exactly when the kind is `replied`.
    reply = models.ForeignKey(OwnerReply, on_delete=models.PROTECT, null=True)
    # Set exactly when the kind is `set_aside`: one of SET_ASIDE_REASONS.
    reason = models.TextField(null=True)
    # Set exactly when the reason is `other`: 1 to 200 characters.
    note = models.TextField(null=True)
    # The person. Never an agent and never the system.
    staff_user = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "owner_email_handling"
        constraints = (
            # An email is finished once.
            models.UniqueConstraint(
                fields=["company", "email"], name="owner_email_handling_email_uniq"
            ),
            # A reply finishes one email. Two rows with no reply stand
            # apart: a unique key takes two nulls for two values.
            models.UniqueConstraint(
                fields=["company", "reply"], name="owner_email_handling_reply_uniq"
            ),
            models.CheckConstraint(
                condition=Q(kind__in=HANDLING_KINDS),
                name="owner_email_handling_kind_check",
            ),
            models.CheckConstraint(
                condition=Q(reason__isnull=True) | Q(reason__in=SET_ASIDE_REASONS),
                name="owner_email_handling_reason_check",
            ),
        )


class OwnerReplyDraft(models.Model):
    """What the Owner reply agent made of one email: a draft that waits as
    a proposal of `finalize_owner_reply`, or an email that needs a person.
    An email is drafted once. Never edited or deleted.

    The migration holds the checks written in SQL: a proposal is named
    exactly when the outcome is `proposed`, a reason of 1 to 500 characters
    is given exactly when it is `needs_person`, the outcome is `proposed`
    exactly when the disposition is `drafted`, `unusable` and `left_open`
    are arrays, and the model and the version are 1 to 200 characters each.
    It also holds the home to the association, by the key `unit` has of the
    company, the association and the id, as a reply's home is held.

    The association is the one whose sections were sent, or would have
    been; the home is the one whose sheet was sent, or none. A draft that
    was not sent holds no home, no section sent and four zeros. What the
    draft's parts are is not stored here: they are the stored payload of
    the proposal the row names.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    email = models.ForeignKey(OwnerEmail, on_delete=models.PROTECT)
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT, null=True)
    # How many sections in force the request held: zero or more.
    sections_sent = models.SmallIntegerField()
    # One of DRAFT_OUTCOMES.
    outcome = models.TextField()
    # One of DRAFT_DISPOSITIONS; `drafted` exactly when `proposed`.
    disposition = models.TextField()
    # Set exactly when the outcome is `proposed`.
    proposal = models.ForeignKey(Proposal, on_delete=models.PROTECT, null=True)
    # Set exactly when the outcome is `needs_person`: 1 to 500 characters.
    # It holds no character of an email or of a reply.
    reason = models.TextField(null=True)
    # An array of `{part, rule, point}`, in the order of the parts: the
    # parts of the reply that code left out, each with its place, counted
    # from 1, the rule it broke, one of UNUSABLE_PART_RULES, and its point
    # where that is a usable text, else null.
    unusable = models.JSONField()
    # An array of texts: the usable points the reply left for a person.
    left_open = models.JSONField()
    # The model id, and the name of the fixed text it was given.
    model = models.TextField()
    prompt_version = models.TextField()
    # What the API reported for the call. All zero for a model that calls
    # nothing and for a draft that was not sent.
    input_tokens = models.BigIntegerField()
    output_tokens = models.BigIntegerField()
    cache_read_tokens = models.BigIntegerField()
    cache_write_tokens = models.BigIntegerField()
    # For how many answers code left out the agent asked once more with a
    # request that was sent, 0 to 3, and how many of those then passed the
    # checks (docs/specs/m4-2-3-owner-reply-repair.md). Both are 0 for
    # every draft written before the third migration, by the column's
    # default, and for every draft of a run with no repair. With a call
    # asked again, the four counts of tokens above are the sums over the
    # draft's call and every repair call that returned a reply.
    repair_calls = models.SmallIntegerField(db_default=0)
    repaired = models.SmallIntegerField(db_default=0)
    # The name of the repair's fixed text, 1 to 200 characters, exactly
    # where an answer was asked for again.
    repair_version = models.TextField(null=True)

    class Meta:
        db_table = "owner_reply_draft"
        constraints = (
            # An email is drafted once.
            models.UniqueConstraint(
                fields=["company", "email"], name="owner_reply_draft_email_uniq"
            ),
            # A proposal is named once. Two rows with no proposal stand
            # apart: a unique key takes two nulls for two values.
            models.UniqueConstraint(
                fields=["company", "proposal"],
                name="owner_reply_draft_proposal_uniq",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=DRAFT_OUTCOMES),
                name="owner_reply_draft_outcome_check",
            ),
            models.CheckConstraint(
                condition=Q(disposition__in=DRAFT_DISPOSITIONS),
                name="owner_reply_draft_disposition_check",
            ),
            models.CheckConstraint(
                condition=Q(sections_sent__gte=0),
                name="owner_reply_draft_sections_sent_check",
            ),
            models.CheckConstraint(
                condition=Q(input_tokens__gte=0)
                & Q(output_tokens__gte=0)
                & Q(cache_read_tokens__gte=0)
                & Q(cache_write_tokens__gte=0),
                name="owner_reply_draft_tokens_check",
            ),
            # The three of the app's third migration. No more answers were
            # asked for again than a run may ask; no more passed than were
            # asked; and the repair's version is named exactly where one
            # was asked. The side that could be null says so in so many
            # words: a check that comes out null passes.
            models.CheckConstraint(
                condition=Q(repair_calls__gte=0)
                & Q(repair_calls__lte=MAX_REPAIR_CALLS),
                name="owner_reply_draft_repair_calls_check",
            ),
            models.CheckConstraint(
                condition=Q(repaired__gte=0) & Q(repaired__lte=F("repair_calls")),
                name="owner_reply_draft_repaired_check",
            ),
            models.CheckConstraint(
                condition=Q(repair_calls=0, repair_version__isnull=True)
                | (
                    Q(repair_calls__gt=0, repair_version__isnull=False)
                    & Q(GreaterThanOrEqual(Length("repair_version"), 1))
                    & Q(
                        LessThanOrEqual(
                            Length("repair_version"), MAX_REPAIR_VERSION_LENGTH
                        )
                    )
                ),
                name="owner_reply_draft_repair_version_check",
            ),
        )

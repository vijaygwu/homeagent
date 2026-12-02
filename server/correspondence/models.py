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
of `owner_email_handling`, and `new` with none: the one rule is
`correspondence/status.py`.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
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

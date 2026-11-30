"""The four records of who checked and what was sent
(docs/specs/r1-who-checked-and-what-was-sent.md): a review of a bank
reconciliation, a board packet given to the board, the board's review of a
packet ratified, and an answer sheet sent to the lender.

Each row names the person who recorded it by a reference to `staff_user`,
which is never null: only a person records one of these, so no column
holds an actor's type.

The four tables carry company_id and are fenced by row-level security in
the migration that creates them. The same migration holds what the
database itself enforces: a row is never changed or deleted, it names rows
of its own company, a reconciliation has one review, and the reviewer is
not the person who reconciled. A later row of a packet or of a sheet is a
new row, and `signoffs/standing.py` says which row stands.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
from agents.models import QuestionnaireAnswerSheet
from ledger.models import BankReconciliation
from packets.models import BoardPacket

# How a packet was given to the board, in the order a form lists the ways.
GIVEN_METHODS = ["email", "meeting", "portal", "paper"]
# How an answer sheet was sent to the lender, in the order a form lists the
# ways.
SENT_METHODS = ["email", "lender_portal", "fax", "mail"]
# The text that says whom something was given or sent to is 1 to this many
# characters.
MAX_TO_LENGTH = 200


class ReconciliationReview(models.Model):
    """A person reviewed a reconciliation. It holds no day and no text: its
    day is the UTC day of `created_at`, and its association is its
    reconciliation's. A reconciliation has one review or none. Never edited
    or deleted."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    reconciliation = models.ForeignKey(BankReconciliation, on_delete=models.PROTECT)
    # Not the person who reconciled: the command and a trigger both hold
    # it.
    reviewed_by = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "reconciliation_review"
        constraints = (
            # One review for a reconciliation.
            models.UniqueConstraint(
                fields=("company", "reconciliation"),
                name="reconciliation_review_reconciliation_uniq",
            ),
        )


class PacketDelivery(models.Model):
    """A version of a packet was given to the board, as a person recorded
    it: the day, the way and to whom. Never edited or deleted: a wrong row
    is put right by a later one."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    packet = models.ForeignKey(BoardPacket, on_delete=models.PROTECT)
    # The day it was given.
    given_on = models.DateField()
    method = models.TextField()
    # 1 to 200 characters, as a person typed it.
    given_to = models.TextField()
    recorded_by = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "packet_delivery"
        constraints = (
            models.CheckConstraint(
                condition=Q(method__in=GIVEN_METHODS),
                name="packet_delivery_method_check",
            ),
        )


class PacketRatification(models.Model):
    """The board's review of a version of a packet was ratified, as a
    person recorded it. Never edited or deleted: a wrong row is put right
    by a later one."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    packet = models.ForeignKey(BoardPacket, on_delete=models.PROTECT)
    # The day of the meeting.
    ratified_on = models.DateField()
    recorded_by = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "packet_ratification"


class AnswerSheetDelivery(models.Model):
    """An answer sheet was sent to the lender, as a person recorded it: the
    day, the way and to whom. Never edited or deleted: a wrong row is put
    right by a later one."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    answer_sheet = models.ForeignKey(QuestionnaireAnswerSheet, on_delete=models.PROTECT)
    # The day it was sent.
    sent_on = models.DateField()
    method = models.TextField()
    # 1 to 200 characters, as a person typed it.
    sent_to = models.TextField()
    recorded_by = models.ForeignKey(StaffUser, on_delete=models.PROTECT)

    class Meta:
        db_table = "answer_sheet_delivery"
        constraints = (
            models.CheckConstraint(
                condition=Q(method__in=SENT_METHODS),
                name="answer_sheet_delivery_method_check",
            ),
        )

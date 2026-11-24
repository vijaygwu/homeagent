"""Agents, the limits staff set on them, proposals, and stored command results.

Every table here carries company_id and is fenced by row-level security in
the migration that creates it.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company, StaffUser
from tenancy.models import Association

AUTONOMY_LEVELS = ["off", "suggest", "auto"]
PROPOSAL_REASONS = ["suggest", "over_cap"]
PROPOSAL_STATUSES = ["pending", "approved", "rejected"]


class Agent(models.Model):
    """A product agent: an actor whose commands are held to autonomy levels
    and spend caps that only staff can change."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    name = models.TextField()
    is_active = models.BooleanField(db_default=True)

    class Meta:
        db_table = "agent"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "name"], name="agent_company_name_uniq"
            ),
        )


class AutonomySetting(models.Model):
    """How far agents may go with one command: off, suggest or auto.

    A row with an association applies to that association. A row without one
    applies to the whole company wherever no association row exists.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT, null=True)
    command_name = models.TextField()
    level = models.TextField()

    class Meta:
        db_table = "autonomy_setting"
        constraints = (
            models.CheckConstraint(
                condition=Q(level__in=AUTONOMY_LEVELS),
                name="autonomy_setting_level_check",
            ),
            # NULLS NOT DISTINCT: one company-level row per command, not many.
            models.UniqueConstraint(
                fields=["company", "association", "command_name"],
                nulls_distinct=False,
                name="autonomy_setting_scope_uniq",
            ),
        )


class SpendCap(models.Model):
    """The most an agent may move with one call of one command, in cents."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT, null=True)
    command_name = models.TextField()
    cap_cents = models.BigIntegerField()

    class Meta:
        db_table = "spend_cap"
        constraints = (
            models.CheckConstraint(
                condition=Q(cap_cents__gte=0), name="spend_cap_cap_cents_check"
            ),
            models.UniqueConstraint(
                fields=["company", "association", "command_name"],
                nulls_distinct=False,
                name="spend_cap_scope_uniq",
            ),
        )


class Proposal(models.Model):
    """A command an agent asked for and staff must approve or reject."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT, null=True)
    command_name = models.TextField()
    payload = models.JSONField()
    proposed_by_agent = models.ForeignKey(Agent, on_delete=models.PROTECT)
    reason = models.TextField()
    status = models.TextField(db_default="pending")
    decided_by_staff = models.ForeignKey(StaffUser, on_delete=models.PROTECT, null=True)
    decided_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "proposal"
        constraints = (
            models.CheckConstraint(
                condition=Q(reason__in=PROPOSAL_REASONS), name="proposal_reason_check"
            ),
            models.CheckConstraint(
                condition=Q(status__in=PROPOSAL_STATUSES), name="proposal_status_check"
            ),
        )


class CommandResult(models.Model):
    """The stored answer to one idempotency key.

    A row is inserted to claim the key before the command runs, and filled in
    when it ends. A call that did not succeed deletes its row, so the key can
    be retried.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    idempotency_key = models.TextField()
    command_name = models.TextField()
    payload_sha256 = models.TextField()
    actor_type = models.TextField()
    actor_id = models.UUIDField(null=True)
    outcome = models.TextField(null=True)
    result = models.JSONField(null=True)
    audit_id = models.UUIDField(null=True)

    class Meta:
        db_table = "command_result"
        constraints = (
            models.UniqueConstraint(
                fields=["company", "idempotency_key"],
                name="command_result_company_key_uniq",
            ),
        )

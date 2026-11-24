"""The audit log: one row for every command call that reached the action layer.

Rows are append-only. The migration revokes UPDATE, DELETE and TRUNCATE from
the app role and adds triggers that stop the owner role as well.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company

ACTOR_TYPES = ["staff", "agent", "system"]
OUTCOMES = [
    "executed",
    "proposed",
    "held_over_cap",
    "blocked_off",
    "denied_permission",
    "rejected_invalid",
    "failed",
]


class AuditEntry(models.Model):
    """Who or what called which command, with what payload, and how it ended."""

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    occurred_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    # Plain ids, not foreign keys: an entry records what was asked for, and
    # must stay insertable whatever happens to the rows it names.
    association_id = models.UUIDField(null=True)
    actor_type = models.TextField()
    actor_id = models.UUIDField(null=True)
    command_name = models.TextField()
    payload = models.JSONField()
    outcome = models.TextField()
    proposal_id = models.UUIDField(null=True)
    idempotency_key = models.TextField(null=True)
    request_id = models.UUIDField()
    error_code = models.TextField(null=True)
    error_detail = models.TextField(null=True)

    class Meta:
        db_table = "audit_entry"
        constraints = (
            models.CheckConstraint(
                condition=Q(actor_type__in=ACTOR_TYPES),
                name="audit_entry_actor_type_check",
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=OUTCOMES), name="audit_entry_outcome_check"
            ),
        )

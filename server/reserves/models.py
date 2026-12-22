"""A reserve plan saved for one association
(docs/specs/f1-reserve-fund-planner.md).

The table carries company_id and is fenced by row-level security in the
migration that creates it. The same migration holds what the database
itself enforces: a plan is never changed or deleted, it starts from a
closed month of its own association, its versions are numbered from 1 with
no number twice, and its name, its maker and its content are well formed.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company
from audit.models import ACTOR_TYPES
from ledger.models import Period
from tenancy.models import Association

# The one shape and the one arithmetic `content` has today. A change to
# what `projection.py` works out gets the next number, so that a plan saved
# before it still reads as the board was given it.
CONTENT_VERSION = 1
# A plan's name is 1 to this many characters.
MAX_NAME_LENGTH = 100


class ReservePlan(models.Model):
    """What a reserve fund would hold year by year, on assumptions a person
    typed.

    `content` is the value `projection.work_out` returns: the inputs, the
    start read from the books, and every result. `period` is the closed
    month the plan starts from. Saving another plan for the association
    adds the next `version`. Never edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    period = models.ForeignKey(Period, on_delete=models.PROTECT)
    # From 1, within the association.
    version = models.IntegerField()
    name = models.TextField()
    content_version = models.IntegerField()
    content = models.JSONField()
    # The actor that saved it. `made_by_id` is null exactly when the type is
    # `system`.
    made_by_type = models.TextField()
    made_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "reserve_plan"
        constraints = (
            # An association has one plan of each version.
            models.UniqueConstraint(
                fields=["company", "association", "version"],
                name="reserve_plan_association_version_uniq",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1), name="reserve_plan_version_check"
            ),
            models.CheckConstraint(
                condition=Q(content_version=CONTENT_VERSION),
                name="reserve_plan_content_version_check",
            ),
            models.CheckConstraint(
                condition=Q(made_by_type__in=ACTOR_TYPES),
                name="reserve_plan_made_by_type_check",
            ),
        )

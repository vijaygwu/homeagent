"""A board packet made for one association and one closed month.

The table carries company_id and is fenced by row-level security in the
migration that creates it. The same migration holds what the database
itself enforces: a packet is never changed or deleted, it is made only for
a closed month of its own association, its versions are numbered from 1
with no number twice, and its note, its maker and its content are well
formed.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company
from audit.models import ACTOR_TYPES
from ledger.models import Period
from tenancy.models import Association

# The one shape `content` has today. A later shape gets the next number, so
# that a packet saved in this one can still be told from it and read.
CONTENT_VERSION = 1
# A note is 1 to this many characters when there is one.
MAX_NOTE_LENGTH = 5_000


class BoardPacket(models.Model):
    """What a board was given for one month: the figures as they stood when
    it was made, and a note.

    `content` is the value `packets/content.py` builds, a JSON object whose
    shape `content_version` names. `created_at` is when the packet was made.
    Making a packet again for the same month adds the next `version`. Never
    edited or deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    period = models.ForeignKey(Period, on_delete=models.PROTECT)
    # From 1, within the association and the month.
    version = models.IntegerField()
    # Plain text, 1 to 5,000 characters; null when the maker wrote none.
    note = models.TextField(null=True)
    content_version = models.IntegerField()
    content = models.JSONField()
    # The actor that made it. `made_by_id` is null exactly when the type is
    # `system`.
    made_by_type = models.TextField()
    made_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "board_packet"
        constraints = (
            # A month has one packet of each version.
            models.UniqueConstraint(
                fields=["company", "association", "period", "version"],
                name="board_packet_association_period_version_uniq",
            ),
            models.CheckConstraint(
                condition=Q(version__gte=1), name="board_packet_version_check"
            ),
            models.CheckConstraint(
                condition=Q(content_version=CONTENT_VERSION),
                name="board_packet_content_version_check",
            ),
            models.CheckConstraint(
                condition=Q(made_by_type__in=ACTOR_TYPES),
                name="board_packet_made_by_type_check",
            ),
        )

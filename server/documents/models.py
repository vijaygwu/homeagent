"""The written documents of an association: a declaration, bylaws, rules,
an insurance summary, a reserve study and amendments, each kept as numbered
sections of plain text. A section is what an answer cites and what a link
on the documents page points at.

Both tables carry company_id and are fenced by row-level security in the
migration that creates them. The same migration holds what the database
itself enforces: a document and its sections are never changed or deleted,
a title is used once in an association, an amendment names a document of
its own association, and a section belongs to its document's association.
"""

from django.db import models
from django.db.models import Q
from django.db.models.functions import UUID7, Now

from accounts.models import Company
from audit.models import ACTOR_TYPES
from tenancy.models import Association

# The six kinds of document, in the order a list of an association's
# documents shows them. An amendment names the document it amends.
DOCUMENT_KINDS = (
    "declaration",
    "bylaws",
    "rules",
    "insurance_summary",
    "reserve_study",
    "amendment",
)
AMENDMENT = "amendment"
# A title and a heading are 1 to this many characters.
MAX_TITLE_LENGTH = 200
MAX_HEADING_LENGTH = 200
# A section's number is 1 to this many ASCII letters, digits and dots.
MAX_NUMBER_LENGTH = 20
# A section's body is 1 to this many characters.
MAX_BODY_LENGTH = 20_000


class Document(models.Model):
    """A document of an association, as it was recorded.

    `effective_date` is the date the document carries. `amends` is the
    document an amendment amends, and is set exactly when the kind is
    `amendment`. Never edited or deleted: a change to the rules is another
    document.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    kind = models.TextField()
    title = models.TextField()
    effective_date = models.DateField()
    amends = models.ForeignKey("self", null=True, on_delete=models.PROTECT)
    # The actor that recorded it. `recorded_by_id` is null exactly when the
    # type is `system`.
    recorded_by_type = models.TextField()
    recorded_by_id = models.UUIDField(null=True)

    class Meta:
        db_table = "document"
        constraints = (
            # A title names one document of an association.
            models.UniqueConstraint(
                fields=["company", "association", "title"],
                name="document_association_title_uniq",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=DOCUMENT_KINDS), name="document_kind_check"
            ),
            models.CheckConstraint(
                condition=Q(recorded_by_type__in=ACTOR_TYPES),
                name="document_recorded_by_type_check",
            ),
        )


class DocumentSection(models.Model):
    """One numbered section of a document.

    `position` is its place in the document, from 1. `number` is what the
    document calls it, such as `4.3` or `7`. `association` repeats the
    document's own, which a composite foreign key requires. Never edited or
    deleted.
    """

    id = models.UUIDField(primary_key=True, db_default=UUID7())
    created_at = models.DateTimeField(db_default=Now())
    company = models.ForeignKey(Company, on_delete=models.PROTECT)
    association = models.ForeignKey(Association, on_delete=models.PROTECT)
    document = models.ForeignKey(Document, on_delete=models.PROTECT)
    position = models.IntegerField()
    number = models.TextField()
    heading = models.TextField()
    body = models.TextField()

    class Meta:
        db_table = "document_section"
        constraints = (
            # A document has one section at a place, and one of a number.
            models.UniqueConstraint(
                fields=["company", "document", "position"],
                name="document_section_document_position_uniq",
            ),
            models.UniqueConstraint(
                fields=["company", "document", "number"],
                name="document_section_document_number_uniq",
            ),
            models.CheckConstraint(
                condition=Q(position__gte=1), name="document_section_position_check"
            ),
        )

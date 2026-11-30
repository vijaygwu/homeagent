"""Which rule line stands, and what a rule line's words are: one rule
each, written here once (docs/specs/m4-7-1-inspections.md).

Of an association's rule lines of one kind the row recorded last stands,
which is the row with the greatest id. An id is time-ordered, and no
`created_at` is read. A kind's rule is in force when that row says so.

A rule line's words are the cited section's, as they stand: where the
documents piece says an amendment has replaced the section, they are the
amendment's. Which amendment that is, is asked of the documents piece and
never worked out here. The letter, the readings and the forms all ask
`rule_text`, so that a person holds a picture to the very words a notice
then quotes.
"""

from dataclasses import dataclass
from uuid import UUID

from agents import papers
from inspections.models import InspectionRule


def stands_sql(rule: str) -> str:
    """For a statement: the condition that the row `rule` of
    `inspection_rule` is the one that stands for its association and its
    kind."""
    return (
        "NOT EXISTS (SELECT 1 FROM inspection_rule later "
        f"WHERE later.association_id = {rule}.association_id "
        f"AND later.kind = {rule}.kind AND later.id > {rule}.id)"
    )


def standing_rules(association_id: UUID) -> dict[str, InspectionRule]:
    """The rule line that stands for each kind an association has a line
    of, by kind. A line that stands and is not in force is among them."""
    rows = InspectionRule.objects.raw(
        "SELECT * FROM inspection_rule rule WHERE rule.association_id = %s AND "
        + stands_sql("rule"),
        [association_id],
    )
    return {row.kind: row for row in rows}


def rules_in_force(association_id: UUID) -> dict[str, InspectionRule]:
    """The rule line of each kind whose rule is in force for an
    association, by kind."""
    return {
        kind: rule
        for kind, rule in standing_rules(association_id).items()
        if rule.in_force
    }


@dataclass(frozen=True)
class RuleText:
    """The words of a rule line, as they stand."""

    # The document the line cites, and its title.
    document_id: UUID
    document_title: str
    # The title the words stand under: the cited document's, or the
    # amendment's where one has replaced the cited section.
    title: str
    number: str
    heading: str
    body: str
    # The amendment that stands in the section's place, or None.
    replaced_by_id: UUID | None
    replaced_by_title: str | None


class RuleTextMissing(Exception):
    """A rule line cites a section the documents piece does not give. It
    cannot happen while a document is never changed or deleted."""


def rule_text(rule: InspectionRule) -> RuleText:
    """The title of the document, the section's number, its heading and
    its body, as they stand. Where an amendment has replaced the cited
    section, the title is the amendment's, and the heading and the body
    are those of the amendment's section of the same number."""
    cited = papers.read(rule.document_id)
    section = None if cited is None else cited.section(rule.section_number)
    if cited is None or section is None:
        raise RuleTextMissing(str(rule.id))
    title = cited.title
    heading = section.heading
    body = section.body
    if section.replaced_by_id is not None:
        amendment = papers.read(section.replaced_by_id)
        stands = None if amendment is None else amendment.section(rule.section_number)
        if amendment is None or stands is None:
            raise RuleTextMissing(str(rule.id))
        title = amendment.title
        heading = stands.heading
        body = stands.body
    return RuleText(
        document_id=cited.id,
        document_title=cited.title,
        title=title,
        number=rule.section_number,
        heading=heading,
        body=body,
        replaced_by_id=section.replaced_by_id,
        replaced_by_title=section.replaced_by_title,
    )

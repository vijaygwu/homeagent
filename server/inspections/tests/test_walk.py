"""One walk through the inspections, from a rule line to a closing
(docs/specs/m4-7-1-inspections.md): every command once, as it is used, and
what the ten tables then hold. Each command's refusals have a file of
their own.
"""

from uuid import UUID

import pytest

from actions.tests.world import World
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographImage,
    Violation,
    ViolationClosing,
    ViolationNotice,
)
from inspections.tests.support import (
    LAWN,
    added,
    close_as_cured,
    inspection_rows,
    make_notice,
    png,
    record_finding,
    record_rule,
    sha256,
    start_round,
    system,
)


@pytest.mark.django_db
def test_a_walk_from_a_rule_line_to_a_closing(world: World) -> None:
    """protects=the seven commands fit together as a walk of a community
    uses them: a rule line, a round, a photograph, a finding that opens a
    violation, a notice, a later photograph and the closing it shows;
    fails_when=one of them is not carried out on the rows the one before
    it left, a row of the ten tables is missing or is there twice, the
    stored bytes are not the ones that came beside the call, or a row
    names another row than the walk gave it;
    no_claim=one home, one kind and one of each row; what each command
    refuses is its own file's.
    """
    unit_id = world.company.unit_ids[0]
    rule_id = record_rule(world, LAWN)
    first = start_round(world, "2025-02-12")
    seen = png(tail=b"February")
    first_photograph = added(system(world), first, unit_id, seen)

    found = record_finding(world, first_photograph)
    assert found["opened"] is True
    violation_id = UUID(found["violation_id"])
    notice = make_notice(world, violation_id, "2025-02-14", "2025-02-28")
    assert notice["number"] == 1

    second = start_round(world, "2025-03-12")
    later = png(tail=b"March")
    second_photograph = added(system(world), second, unit_id, later)
    closing_id = close_as_cured(world, violation_id, second_photograph)

    assert {table: len(rows) for table, rows in inspection_rows().items()} == {
        "inspection_rule": 1,
        "inspection_round": 2,
        "inspection_photograph": 2,
        "inspection_photograph_image": 2,
        "inspection_photograph_withdrawal": 0,
        "violation": 1,
        "violation_closing": 1,
        "inspection_finding": 1,
        "violation_notice": 1,
        "violation_notice_sighting": 1,
        # A walk by hand reads nothing, proposes nothing and marks nothing.
        "photograph_reading": 0,
        "photograph_reading_rule": 0,
        "photograph_reading_proposal": 0,
        "violation_closing_proposal": 0,
        "photograph_look": 0,
    }
    photograph = InspectionPhotograph.objects.get(pk=first_photograph)
    assert (
        photograph.round_id,
        photograph.unit_id,
        photograph.sha256,
        photograph.byte_count,
        photograph.content_type,
        photograph.width,
        photograph.height,
        photograph.added_by_type,
        photograph.added_by_id,
    ) == (first, unit_id, sha256(seen), len(seen), "image/png", 8, 6, "system", None)
    image = InspectionPhotographImage.objects.get(photograph_id=first_photograph)
    assert (bytes(image.content), image.sha256) == (seen, sha256(seen))
    violation = Violation.objects.get(pk=violation_id)
    assert (
        violation.association_id,
        violation.unit_id,
        violation.kind,
        violation.previous_closing_id,
    ) == (world.association_id, unit_id, LAWN, None)
    finding = InspectionFinding.objects.get(pk=found["finding_id"])
    assert (
        finding.photograph_id,
        finding.kind,
        finding.rule_id,
        finding.observation,
        finding.violation_id,
        finding.recorded_by_type,
        finding.recorded_by_id,
    ) == (
        first_photograph,
        LAWN,
        rule_id,
        "The front lawn has not been mowed.",
        violation_id,
        "staff",
        world.admin.id,
    )
    stored = ViolationNotice.objects.get(pk=notice["notice_id"])
    assert (stored.violation_id, stored.rule_id, stored.photograph_id) == (
        violation_id,
        rule_id,
        first_photograph,
    )
    assert stored.letter.startswith(f"{world.company.name}\nOn behalf of ")
    closing = ViolationClosing.objects.get(pk=closing_id)
    assert (
        closing.violation_id,
        closing.unit_id,
        closing.kind,
        closing.reason,
        closing.photograph_id,
        closing.note,
    ) == (violation_id, unit_id, LAWN, "cured", second_photograph, "")

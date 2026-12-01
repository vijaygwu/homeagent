"""No command of the inspections reaches another company's rows
(docs/specs/m4-7-1-inspections.md, "Tables": every reference is a
same-company reference; `server/actions/tests/test_api.py` shows the same
for the commands of the action layer, and
`server/ledger/tests/test_registry.py` for the ledger's).

Each of the seven commands is sent over HTTP, as a page sends it, by an
admin of company A, with an id of company B in each place its payload has
for one. Company B holds a row of each of the ten tables. Every call must
answer 404 with `not_found`, as it would for an id that is no row at all,
and must change nothing of B and nothing of A but the audit entry of the
refused call.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from actions.registry import registered_commands
from actions.tests.world import World, post_command, table_counts, table_rows
from audit.models import AuditEntry
from conftest import CompanyData, TwoCompanies
from inspections.tests.raw_rows import one_of_each
from inspections.tests.support import (
    ADD,
    CLOSE,
    COMMANDS,
    FINDING,
    LAWN,
    NOTICE,
    ROUND,
    RULE,
    WITHDRAW,
    added,
    png,
    record_finding,
    record_rule,
    sha256,
    start_round,
    system,
)
from tenancy.context import set_company

# What a builder is handed: the caller's world, company B, the ids of the
# one row of each of the ten tables B holds, by table, and the ids of the
# caller's own rows that a payload names beside B's, by a name of its own.
Build = Callable[[World, CompanyData, dict[str, UUID], dict[str, UUID]], dict[str, Any]]

# A day no round of either company was walked on.
DAY = "2025-05-05"
# A digest in the form a payload takes: no draft has it.
DIGEST = "0" * 64

# For each of the seven commands, a payload for each place it has for an
# id, with company B's id in that place and the caller's own, or none, in
# every other.
CROSS_COMPANY: dict[str, list[Build]] = {
    RULE: [
        # B's association with the caller's document.
        lambda world, b, theirs, own: {
            "association_id": str(b.association_ids[0]),
            "kind": LAWN,
            "document_id": str(world.company.document_id),
            "section_number": "1",
            "pickup_weekday": None,
            "in_force": True,
        },
        # The caller's association with B's document.
        lambda world, b, theirs, own: {
            "association_id": str(world.association_id),
            "kind": LAWN,
            "document_id": str(b.document_id),
            "section_number": "1",
            "pickup_weekday": None,
            "in_force": True,
        },
    ],
    ROUND: [
        lambda world, b, theirs, own: {
            "association_id": str(b.association_ids[0]),
            "walked_on": DAY,
        },
    ],
    ADD: [
        # B's round with the caller's home.
        lambda world, b, theirs, own: {
            "round_id": str(theirs["inspection_round"]),
            "unit_id": str(world.company.unit_ids[0]),
            "sha256": sha256(png()),
            "byte_count": len(png()),
        },
        # The caller's round with B's home.
        lambda world, b, theirs, own: {
            "round_id": str(own["round"]),
            "unit_id": str(b.unit_ids[0]),
            "sha256": sha256(png()),
            "byte_count": len(png()),
        },
    ],
    WITHDRAW: [
        lambda world, b, theirs, own: {
            "photograph_id": str(theirs["inspection_photograph"]),
            "why": "Added by mistake.",
        },
    ],
    FINDING: [
        lambda world, b, theirs, own: {
            "photograph_id": str(theirs["inspection_photograph"]),
            "kind": LAWN,
            "observation": "The front lawn has not been mowed.",
        },
    ],
    NOTICE: [
        lambda world, b, theirs, own: {
            "violation_id": str(theirs["violation"]),
            "notice_date": DAY,
            "cure_by": DAY,
            "letter_sha256": DIGEST,
        },
    ],
    CLOSE: [
        # B's violation, taken back.
        lambda world, b, theirs, own: {
            "violation_id": str(theirs["violation"]),
            "reason": "withdrawn",
            "note": "Recorded by mistake.",
        },
        # B's violation, with the caller's own later photograph.
        lambda world, b, theirs, own: {
            "violation_id": str(theirs["violation"]),
            "reason": "cured",
            "photograph_id": str(own["later_photograph"]),
            "note": "",
        },
        # The caller's own violation, with B's photograph.
        lambda world, b, theirs, own: {
            "violation_id": str(own["violation"]),
            "reason": "cured",
            "photograph_id": str(theirs["inspection_photograph"]),
            "note": "",
        },
    ],
}


def test_no_command_of_the_inspections_reaches_another_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=no command of the inspections changes or reveals a row of
    another management company: a rule line, a round, a photograph, a
    finding, a notice and a closing are a company's own;
    fails_when=one of the seven commands, sent over HTTP by an admin of
    company A with an id of company B in a place its payload has for one,
    answers anything but 404 `rejected_invalid` with `not_found`, changes
    a row of B in any fenced table, changes a count of A beyond the audit
    entry of the refused call, records B's association on that entry, or
    one of the seven has no payload here;
    no_claim=an admin, and the ids of one row of each table, written by
    raw SQL; the fence itself and the same-company references are
    test_fence.py's and test_tables.py's; a command another piece adds is
    held by that piece's own such test.
    """
    assert set(CROSS_COMPANY) == set(COMMANDS)
    assert set(COMMANDS) == {
        name
        for name, command in registered_commands().items()
        if command.__module__.startswith("inspections.commands.")
    }
    # The caller's own rows that a payload names beside B's: a round, a
    # violation with one sighting, and a later photograph of its home.
    record_rule(world, LAWN)
    walked = start_round(world, "2025-02-12")
    home = world.company.unit_ids[0]
    found = record_finding(world, added(system(world), walked, home, png()))
    later = start_round(world, "2025-03-12")
    own = {
        "round": walked,
        "violation": UUID(found["violation_id"]),
        "later_photograph": added(system(world), later, home, png()),
    }

    b = two_companies.b
    set_company(b.id)
    theirs = one_of_each(b.id, b.association_ids[0], b.unit_ids[0], b.document_id)
    b_before = table_rows()
    assert all(b_before.values())

    set_company(world.company.id)
    client = world.client("admin")
    calls = 0
    for name, builders in CROSS_COMPANY.items():
        for build in builders:
            payload = build(world, b, theirs, own)
            set_company(world.company.id)
            a_before = table_counts()
            response = post_command(client, name, payload)
            calls += 1
            assert response.status_code == 404, (name, payload, response.content)
            body = response.json()
            assert (body["outcome"], body["error_code"], body["detail"]) == (
                "rejected_invalid",
                "not_found",
                "not found",
            ), (name, payload)
            set_company(world.company.id)
            # Nothing of A's changed either, beyond the audit entry.
            assert table_counts() == {
                **a_before,
                "audit_entry": a_before["audit_entry"] + 1,
            }, name
            entry = AuditEntry.objects.get(pk=body["audit_id"])
            # The refused reference is not recorded as the entry's
            # association.
            assert (entry.outcome, entry.association_id) == ("rejected_invalid", None)
    assert calls == 11

    set_company(b.id)
    assert table_rows() == b_before

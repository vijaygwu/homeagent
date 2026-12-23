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

The package holds three commands more since the agent reads the
photographs (docs/specs/m4-7-2-photograph-reading.md): the two records
only the system actor writes, and a person's look. Each is sent the same
way, and company B holds a row of each of the five tables too. A row a
payload names is looked for before the caller's role is asked, so an
admin who names another company's row in a record is answered 404 as
well, and not 403.
"""

from collections.abc import Callable
from typing import Any
from uuid import UUID

from actions.registry import registered_commands
from actions.tests.world import World, post_command, table_counts, table_rows
from agents.tests.check_rows import one_of_each as one_of_each_of_checks
from architectural.tests.raw_rows import (
    one_of_each as one_of_each_of_architectural_requests,
)
from assistant.tests.raw_rows import one_of_each as one_of_each_of_questions
from audit.models import AuditEntry
from conftest import CompanyData, TwoCompanies
from correspondence.tests.raw_rows import one_of_each as one_of_each_of_owner_mail
from inspections.tests.raw_rows import a_proposal, one_of_each
from inspections.tests.support import (
    ADD,
    CLOSE,
    COMMANDS,
    FINDING,
    LAWN,
    LOG_CLOSING,
    LOG_READING,
    LOOKED_AT,
    NOTICE,
    READING_COMMANDS,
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
from onboarding.tests.raw_rows import one_of_each as one_of_each_of_rule_sheet
from reserves.tests.raw_rows import one_of_each as one_of_each_of_reserve_plans
from tenancy.context import set_company
from vendorportal.tests.raw_rows import one_of_each as one_of_each_of_vendor_portal
from vendors.tests.raw_rows import one_of_each as one_of_each_of_insurance

# What a builder is handed: the caller's world, company B, the ids of the
# one row of each of the ten tables B holds, by table, and the ids of the
# caller's own rows that a payload names beside B's, by a name of its own.
Build = Callable[[World, CompanyData, dict[str, UUID], dict[str, UUID]], dict[str, Any]]

# A day no round of either company was walked on.
DAY = "2025-05-05"
# A digest in the form a payload takes: no draft has it.
DIGEST = "0" * 64


def _reading(
    photograph_id: UUID,
    agent_id: UUID,
    rule_id: UUID | None = None,
    proposal_id: UUID | None = None,
) -> dict[str, Any]:
    """A payload of `log_photograph_reading` that is valid by itself: a
    reading by a model that calls nothing, held against the rule line for
    the lawn where one is named, which proposed a finding where a proposal
    is named and found nothing where none is."""
    proposed = proposal_id is not None
    return {
        "photograph_id": str(photograph_id),
        "agent_id": str(agent_id),
        "outcome": "proposed" if proposed else "nothing_found",
        "disposition": "read_findings" if proposed else "read_nothing",
        "rules_sent": 0 if rule_id is None else 1,
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        "rules": (
            []
            if rule_id is None
            else [{"kind": LAWN, "rule_id": str(rule_id), "text_sha256": DIGEST}]
        ),
        "proposals": (
            [{"kind": LAWN, "proposal_id": str(proposal_id)}] if proposed else []
        ),
    }


def _closing(
    violation_id: UUID, photograph_id: UUID, agent_id: UUID, proposal_id: UUID
) -> dict[str, Any]:
    """A payload of `log_closing_proposal`."""
    return {
        "violation_id": str(violation_id),
        "photograph_id": str(photograph_id),
        "agent_id": str(agent_id),
        "proposal_id": str(proposal_id),
    }


# For each of the ten commands, a payload for each place it has for an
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
    LOG_READING: [
        # B's photograph, read by the caller's agent.
        lambda world, b, theirs, own: _reading(
            theirs["inspection_photograph"], world.company.agent_id
        ),
        # The caller's photograph, read by B's agent.
        lambda world, b, theirs, own: _reading(own["later_photograph"], b.agent_id),
        # The caller's photograph and agent, held against B's rule line.
        lambda world, b, theirs, own: _reading(
            own["later_photograph"],
            world.company.agent_id,
            rule_id=theirs["inspection_rule"],
        ),
        # The caller's photograph, agent and rule line, with B's proposal.
        lambda world, b, theirs, own: _reading(
            own["later_photograph"],
            world.company.agent_id,
            rule_id=own["rule"],
            proposal_id=theirs["proposal"],
        ),
    ],
    LOG_CLOSING: [
        # B's violation, with the caller's photograph, agent and proposal.
        lambda world, b, theirs, own: _closing(
            theirs["violation"],
            own["later_photograph"],
            world.company.agent_id,
            own["proposal"],
        ),
        # The caller's violation, with B's photograph.
        lambda world, b, theirs, own: _closing(
            own["violation"],
            theirs["inspection_photograph"],
            world.company.agent_id,
            own["proposal"],
        ),
        # The caller's violation and photograph, with B's agent.
        lambda world, b, theirs, own: _closing(
            own["violation"], own["later_photograph"], b.agent_id, own["proposal"]
        ),
        # The caller's violation, photograph and agent, with B's proposal.
        lambda world, b, theirs, own: _closing(
            own["violation"],
            own["later_photograph"],
            world.company.agent_id,
            theirs["proposal"],
        ),
    ],
    LOOKED_AT: [
        lambda world, b, theirs, own: {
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
    fails_when=one of the ten commands of the package, sent over HTTP by
    an admin of company A with an id of company B in a place its payload
    has for one, answers anything but 404 `rejected_invalid` with
    `not_found`, changes a row of B in any fenced table, changes a count
    of A beyond the audit entry of the refused call, records B's
    association on that entry, or one of the ten has no payload here;
    no_claim=an admin, and the ids of one row of each table, written by
    raw SQL; the fence itself and the same-company references are
    test_fence.py's and test_tables.py's; a command another piece adds
    outside this package is held by that piece's own such test.
    """
    assert set(CROSS_COMPANY) == set(COMMANDS) | set(READING_COMMANDS)
    assert set(COMMANDS) | set(READING_COMMANDS) == {
        name
        for name, command in registered_commands().items()
        if command.__module__.startswith("inspections.commands.")
    }
    assert len(CROSS_COMPANY) == 10
    # The caller's own rows that a payload names beside B's: a rule line,
    # a round, a violation with one sighting, a later photograph of its
    # home, and a proposal of its agent.
    rule = record_rule(world, LAWN)
    walked = start_round(world, "2025-02-12")
    home = world.company.unit_ids[0]
    found = record_finding(world, added(system(world), walked, home, png()))
    later = start_round(world, "2025-03-12")
    later_photograph = added(system(world), later, home, png())
    own = {
        "rule": rule,
        "round": walked,
        "violation": UUID(found["violation_id"]),
        "later_photograph": later_photograph,
        "proposal": world.propose(
            CLOSE,
            {
                "violation_id": found["violation_id"],
                "reason": "cured",
                "photograph_id": str(later_photograph),
                "note": "",
                "from_readings": True,
            },
        ),
    }

    b = two_companies.b
    set_company(b.id)
    theirs = one_of_each(b.id, b.association_ids[0], b.unit_ids[0], b.document_id)
    # The proposal B's rows of the five name: the one the fixture gave B.
    theirs["proposal"] = a_proposal(b.id)
    # The fixture holds no row of the three tables of owners' emails
    # (docs/specs/m4-2-1-owner-emails.md, "Fixture"): B is given one of
    # each, so that every fenced table holds a row of B.
    one_of_each_of_owner_mail(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of owners' questions
    # (docs/specs/m4-3-homeowner-assistant.md): B is given one of each.
    one_of_each_of_questions(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of the vendor's portal
    # (docs/specs/m3-5-a-vendors-own-view.md, "Fixture"): B is given one of
    # each, for its own vendor.
    one_of_each_of_vendor_portal(b.id)
    # Nor of the four tables of architectural requests
    # (docs/specs/m2-3-architectural-requests.md): B is given one of
    # each.
    one_of_each_of_architectural_requests(b.id, b.association_ids[0], b.unit_ids[0])
    # Nor of the two tables of what insurance a vendor must carry
    # (docs/specs/v3-insurance-required.md): B is given one of each.
    one_of_each_of_insurance(b.id)
    # Nor of the three tables of an association's rule sheet
    # (docs/specs/m5-1-association-onboarding.md): B is given one of each.
    one_of_each_of_rule_sheet(b.id, b.association_ids[0], b.document_id)
    # Nor of the table of reserve plans
    # (docs/specs/f1-reserve-fund-planner.md): B is given one, from the
    # month it has closed.
    one_of_each_of_reserve_plans(b.id)
    # Nor of the three tables of the invoice agent's track record
    # (docs/specs/a1-agent-track-record.md): B is given one of each.
    one_of_each_of_checks(b.id)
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
    assert calls == 20

    set_company(b.id)
    assert table_rows() == b_before

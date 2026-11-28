"""`log_board_report_draft` (BR-7): only the system actor may run it, it is
a control command, and it refuses each of its four cases."""

from typing import Any
from uuid import UUID

import pytest

from actions.models import AutonomySetting
from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import ROLES, World, post_command, table_counts
from agents.models import BoardReportDraft
from agents.report import LOG_COMMAND, MAKE_COMMAND
from agents.tests.report_support import Office, build_office
from conftest import executed, run_command
from packets.models import MAX_NOTE_LENGTH

Json = dict[str, Any]
JANUARY = "2025-01"
STATEMENTS = [
    {
        "kind": "cash",
        "text": "The funds held $4,900.00 and $6,000.00.",
        "figures": [{"name": "cash.operating", "text": "Cash", "value": "4,900.00"}],
        "bills": [],
    },
    {
        "kind": "bills_waiting",
        "text": "Zeta Roofing is owed $3,000.00.",
        "figures": [],
        "bills": [
            {
                "vendor": "Zeta Roofing",
                "invoice_number": "R-1",
                "invoice_date": "2025-01-15",
                "amount": "3,000.00",
            }
        ],
    },
]
NOTE = "The funds held $4,900.00 and $6,000.00.\n\nZeta Roofing is owed $3,000.00."


def _needs_person(office: Office, **parts: Any) -> Json:
    return {
        "association_id": str(office.association_id),
        "period": JANUARY,
        "outcome": "needs_person",
        "disposition": "refused",
        "reason": "The model refused to write this month's report.",
        "statements": [],
        "figures_sha256": "ab" * 32,
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 1,
        "output_tokens": 2,
        "cache_read_tokens": 3,
        "cache_write_tokens": 4,
        **parts,
    }


def _drafted(office: Office, proposal_id: UUID, **parts: Any) -> Json:
    payload = _needs_person(
        office,
        outcome="drafted",
        proposal_id=str(proposal_id),
        note=NOTE,
        statements=STATEMENTS,
    )
    del payload["disposition"], payload["reason"]
    return {**payload, **parts}


def _propose(office: Office, month: str = JANUARY, note: str | None = NOTE) -> UUID:
    """A pending proposal of `make_board_packet` by the world's agent."""
    return office.world.propose(
        MAKE_COMMAND,
        {"association_id": str(office.association_id), "period": month, "note": note},
    )


@pytest.mark.django_db
def test_only_the_system_logs_a_draft(world: World) -> None:
    """protects=what an agent did is recorded by the system and by nothing
    else: no staff member and no agent can write or forge a draft;
    fails_when=a staff member of any role, or an agent at any level, gets
    anything but `denied_permission`, or the system actor is refused;
    no_claim=the levels of a control command cannot be set through the
    command, so they are written through the ORM.
    """
    office = build_office(world)
    payload = _needs_person(office)
    command = get_command(LOG_COMMAND)
    assert command.permission_roles == frozenset()
    assert LOG_COMMAND in CONTROL_COMMANDS
    assert command.moves_money is False

    for role in ROLES:
        before = table_counts()
        outcome = run_command(LOG_COMMAND, payload, world.actors[role])
        assert (outcome.outcome, outcome.error_code) == (
            "denied_permission",
            "forbidden",
        )
        assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}
        response = post_command(world.client(role), LOG_COMMAND, payload)
        assert response.status_code == 403, response.content
    setting = AutonomySetting.objects.create(
        company_id=office.company_id, command_name=LOG_COMMAND, level="suggest"
    )
    for level in ("off", "suggest", "auto"):
        setting.level = level
        setting.save(update_fields=["level"])
        outcome = run_command(LOG_COMMAND, payload, world.agent)
        assert (outcome.outcome, outcome.error_code) == (
            "denied_permission",
            "forbidden",
        ), level
    assert office.draft_of() is None

    logged = run_command(LOG_COMMAND, payload, office.system)
    assert logged.outcome == "executed" and logged.result is not None
    draft = BoardReportDraft.objects.get(pk=logged.result["draft_id"])
    assert set(logged.result) == {"draft_id"}
    assert (draft.association_id, draft.period_id) == (
        office.association_id,
        office.period().id,
    )
    assert (draft.outcome, draft.disposition, draft.reason) == (
        "needs_person",
        "refused",
        "The model refused to write this month's report.",
    )
    assert (draft.note, draft.proposal_id, draft.statements) == (None, None, [])
    assert draft.figures_sha256 == "ab" * 32
    assert (
        draft.input_tokens,
        draft.output_tokens,
        draft.cache_read_tokens,
        draft.cache_write_tokens,
    ) == (1, 2, 3, 4)


@pytest.mark.django_db
def test_a_drafted_month_is_logged_with_its_proposal(world: World) -> None:
    """A drafted month is stored with its pending proposal, its note and
    its statements, each statement with what it rests on."""
    office = build_office(world)
    proposal_id = _propose(office)
    logged = executed(LOG_COMMAND, _drafted(office, proposal_id), office.system)
    draft = BoardReportDraft.objects.get(pk=logged["draft_id"])
    assert (draft.outcome, draft.disposition, draft.reason) == ("drafted", None, None)
    assert (draft.proposal_id, draft.note) == (proposal_id, NOTE)
    assert draft.statements == STATEMENTS


@pytest.mark.django_db
def test_the_log_refuses_its_four_cases(world: World) -> None:
    """protects=a draft is logged once, for a closed month, and a drafted
    one names the proposal a person will be asked to approve;
    fails_when=a month the ledger does not have, an open month, a month
    that has a draft, or a proposal that is not the month's pending
    proposal of `make_board_packet` is accepted, or a refusal stores
    anything;
    no_claim=one association; the proposals are the world's agent's.
    """
    office = build_office(world)
    system = office.system

    def refused(payload: Json, code: str) -> None:
        before = table_counts()
        outcome = run_command(LOG_COMMAND, payload, system)
        assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), (
            payload
        )
        assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 1}

    # 1. A month the ledger does not have.
    refused(_needs_person(office, period="2031-07"), "no_period")
    # 2. An open month.
    refused(_needs_person(office, period="2025-02"), "period_open")

    # 4. `proposal_mismatch`: not a pending proposal of `make_board_packet`
    # for that association and month.
    other_command = world.pending_proposal()
    refused(_drafted(office, other_command), "proposal_mismatch")
    other_office = build_office(world)
    refused(_drafted(office, _propose(other_office)), "proposal_mismatch")
    # Another month of the association: the proposal is February's.
    refused(_drafted(office, _propose(office, "2025-02")), "proposal_mismatch")
    # Another note than the proposal would make the packet with.
    refused(
        _drafted(office, _propose(office, note="Another note.")), "proposal_mismatch"
    )
    refused(_drafted(office, _propose(office, note=None)), "proposal_mismatch")
    # A proposal that is decided, one way or the other.
    for decision in ("reject_proposal", "approve_proposal"):
        decided = _propose(office)
        executed(decision, {"proposal_id": str(decided)}, office.admin)
        refused(_drafted(office, decided), "proposal_mismatch")
    # An unknown proposal is not found.
    unknown = run_command(
        LOG_COMMAND,
        _drafted(office, UUID("01960000-0000-7000-8000-00000000beef")),
        system,
    )
    assert (unknown.outcome, unknown.error_code) == ("rejected_invalid", "not_found")
    assert office.draft_of() is None

    # 3. A month that has a draft: a second log is refused, whatever it
    # says, also when the first needed a person.
    executed(LOG_COMMAND, _drafted(office, _propose(office)), system)
    refused(_needs_person(office), "already_drafted")
    refused(_drafted(office, _propose(office)), "already_drafted")
    assert (
        BoardReportDraft.objects.filter(association_id=office.association_id).count()
        == 1
    )


@pytest.mark.django_db
def test_the_payload_keeps_each_outcome_to_its_fields(world: World) -> None:
    """A payload whose fields do not go with its outcome, whose note is not
    its statements' texts with one empty line between them, or whose texts
    are outside their lengths ends `validation_error` and stores nothing."""
    office = build_office(world)
    proposal_id = _propose(office)
    before = table_counts()
    wrong: list[Json] = [
        _needs_person(office, proposal_id=str(proposal_id)),
        _needs_person(office, note="A note."),
        _needs_person(office, statements=STATEMENTS),
        _needs_person(office, disposition=None),
        _needs_person(office, reason=None),
        _needs_person(office, disposition="blocked"),
        _needs_person(office, outcome="proposed"),
        _needs_person(office, reason="r" * 501),
        _needs_person(office, figures_sha256="0" * 63),
        _needs_person(office, figures_sha256="A" * 64),
        _needs_person(office, input_tokens=-1),
        _needs_person(office, period="2025-13"),
        _needs_person(office, unknown="field"),
        _drafted(office, proposal_id, disposition="refused"),
        _drafted(office, proposal_id, reason="A reason."),
        _drafted(office, proposal_id, statements=[]),
        _drafted(office, proposal_id, note=None),
        _drafted(office, proposal_id, note="Another text than the statements'."),
        _drafted(office, proposal_id, note=NOTE.replace("\n\n", "\n")),
        _drafted(
            office,
            proposal_id,
            statements=[{**STATEMENTS[0], "kind": "weather"}, STATEMENTS[1]],
        ),
        _drafted(
            office,
            proposal_id,
            note="x" * 401,
            statements=[{**STATEMENTS[0], "text": "x" * 401}],
        ),
        _drafted(
            office, proposal_id, statements=STATEMENTS * 4, note="\n\n".join([NOTE] * 4)
        ),
    ]
    for payload in wrong:
        outcome = run_command(LOG_COMMAND, payload, office.system)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), payload
    assert table_counts() == {
        **before,
        "audit_entry": before["audit_entry"] + len(wrong),
    }
    assert MAX_NOTE_LENGTH == 5_000

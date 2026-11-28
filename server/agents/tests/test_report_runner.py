"""The board report agent's runner (BR-5) and its seeding command (BR-10),
with a scripted model and the stand-in. No test calls a model."""

from pathlib import Path
from typing import Any
from uuid import UUID

import httpx2
import pytest

from actions.models import Agent, CommandResult
from actions.tests.world import World, table_counts
from agents import model as model_module
from agents import report
from agents.files import AgentFiles
from agents.invoice import RETRY_PAUSES, RunStopped
from agents.model import ModelNoAnswer, ModelRetryable
from agents.models import BoardReportDraft
from agents.report import (
    AGENT_NAME,
    DRAFTED,
    HAS_DRAFT,
    HAS_PACKET,
    LEFT,
    LEVEL_AUTO,
    LEVEL_OFF,
    LOG_COMMAND,
    MAKE_COMMAND,
    NO_CLOSED_MONTH,
    OPEN,
    SKIPPED,
    WAITING,
    draft_reports,
    months_to_draft,
)
from agents.report_model import (
    CURRENT_REPORT_PROMPT,
    ReportRequest,
    StandInReportModel,
    stand_in_reply,
    stand_in_text,
)
from agents.report_sheet import (
    BILLS_WAITING,
    CASH,
    OVER_BUDGET,
    OWNERS,
    RESULT,
    report_sheet,
)
from agents.tests.report_support import (
    Office,
    Scripted,
    ScriptedReportModel,
    build_office,
    good,
    no_draft,
    record_bill,
    statements,
)
from agents.tests.support import CannedTransport, jsonl, manage, message
from conftest import agent_actor, executed, run_command
from ledger.tests.closing import close
from packets.content import PacketContentError
from packets.models import BoardPacket
from tenancy.models import Association
from world.generator import dump_line
from world.reports import PLANTED_LINES

JANUARY = "2025-01"
MODEL = "claude-opus-5-5"


def _draft(office: Office, model: Any, month: str = JANUARY, **options: Any) -> Any:
    (drafted,) = draft_reports(
        office.company_id, [(office.association_id, month)], model, **options
    )
    return drafted


def _stored(office: Office) -> dict[str, int]:
    """How many drafts, proposals of the packet and packets the office's
    association has."""
    return {
        "drafts": BoardReportDraft.objects.filter(
            association_id=office.association_id
        ).count(),
        "proposals": len(office.proposals()),
        "packets": BoardPacket.objects.filter(
            association_id=office.association_id
        ).count(),
    }


NOTHING = {"drafts": 0, "proposals": 0, "packets": 0}


# --- BR-5 ----------------------------------------------------------------------------


@pytest.mark.django_db
def test_stand_in_drafts(world: World) -> None:
    """protects=a closed month becomes a draft of the manager's report that
    waits for a person: a pending proposal of the packet with the report as
    its note, and a record of what each statement rests on;
    fails_when=the packet is made by the agent, the proposal or the draft
    is missing or holds another note, or the agent can approve its own
    proposal or log its own draft;
    no_claim=the stand-in model; books of one association.
    """
    office = build_office(world)
    items = office.plan()
    sheet = office.sheet()
    drafted = _draft(office, StandInReportModel())

    assert (drafted.state, drafted.outcome, drafted.month) == (
        DRAFTED,
        "drafted",
        JANUARY,
    )
    assert drafted.name.endswith(f" {JANUARY}")
    # The agent's call ended `proposed`: a pending proposal, and no packet.
    (proposal,) = office.proposals()
    assert proposal.id == drafted.proposal_id
    assert (proposal.command_name, proposal.status) == (MAKE_COMMAND, "pending")
    agent = Agent.objects.get(pk=proposal.proposed_by_agent_id)
    assert agent.name == AGENT_NAME == "Board report agent"
    texts = [
        one.text
        for one in stand_in_reply(
            ReportRequest(CURRENT_REPORT_PROMPT, "", JANUARY, items, {})
        ).statements
    ]
    note = "\n\n".join(texts)
    assert proposal.payload == {
        "association_id": str(office.association_id),
        "period": JANUARY,
        "note": note,
    }
    assert office.packets() == []

    draft = office.draft_of()
    assert draft is not None and draft.id == drafted.draft_id
    assert (draft.outcome, draft.disposition, draft.reason) == ("drafted", None, None)
    assert (draft.proposal_id, draft.note) == (proposal.id, note)
    assert draft.figures_sha256 == sheet.figures_sha256
    assert (draft.model, draft.prompt_version) == ("stand-in", "stand-in")
    assert (
        draft.input_tokens,
        draft.output_tokens,
        draft.cache_read_tokens,
        draft.cache_write_tokens,
    ) == (0, 0, 0, 0)
    # Each statement with its kind, its text and what it rests on.
    assert [one["kind"] for one in draft.statements] == [
        CASH,
        RESULT,
        OVER_BUDGET,
        OVER_BUDGET,
        OWNERS,
        BILLS_WAITING,
    ]
    assert [one["text"] for one in draft.statements] == texts
    for stored, item in zip(draft.statements, items, strict=True):
        assert set(stored) == {"kind", "text", "figures", "bills"}
        assert stored["figures"] == [figure.as_json() for figure in item.figures]
        assert stored["bills"] == [
            {
                "vendor": bill.vendor,
                "invoice_number": bill.invoice_number,
                "invoice_date": bill.invoice_date,
                "amount": bill.amount,
            }
            for bill in item.bills
        ]
    assert [bill["invoice_number"] for bill in draft.statements[3]["bills"]] == [
        "P-2",
        "P-1",
    ]
    assert draft.statements[5]["bills"][0]["invoice_number"] == "R-1"

    # The three calls, each under its fixed key.
    keys = set(
        CommandResult.objects.filter(
            idempotency_key__startswith="report-agent:"
        ).values_list("idempotency_key", "command_name")
    )
    assert keys == {
        ("report-agent:create_agent", "create_agent"),
        (f"report-agent:{office.association_id}:{JANUARY}", MAKE_COMMAND),
        (f"report-agent:log:{office.association_id}:{JANUARY}", LOG_COMMAND),
    }

    # The agent can neither approve its proposal nor run the log.
    as_agent = agent_actor(agent.id)
    approved = run_command(
        "approve_proposal", {"proposal_id": str(proposal.id)}, as_agent
    )
    assert (approved.outcome, approved.error_code) == ("denied_permission", "forbidden")
    logged = run_command(
        LOG_COMMAND,
        {
            "association_id": str(office.association_id),
            "period": JANUARY,
            "outcome": "needs_person",
            "disposition": "refused",
            "reason": "x",
            "statements": [],
            "figures_sha256": "0" * 64,
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
        },
        as_agent,
    )
    assert (logged.outcome, logged.error_code) == ("denied_permission", "forbidden")
    assert office.packets() == []

    # A manager approves: the packet is made as drafted, by the manager.
    executed(
        "approve_proposal", {"proposal_id": str(proposal.id)}, world.actors["manager"]
    )
    (packet,) = office.packets()
    assert (packet.note, packet.version) == (note, 1)
    assert (packet.made_by_type, packet.made_by_id) == (
        "staff",
        world.staff_ids["manager"],
    )


@pytest.mark.django_db
def test_a_second_run_executes_nothing(world: World) -> None:
    """A month is drafted once: a second run calls no model and executes no
    command, also after the draft was rejected."""
    office = build_office(world)
    _draft(office, StandInReportModel())
    before = table_counts()
    never = ScriptedReportModel()

    again = _draft(office, never)
    assert (again.state, again.why) == (SKIPPED, HAS_DRAFT)
    assert never.requests == [] and table_counts() == before

    (proposal,) = office.proposals()
    executed("reject_proposal", {"proposal_id": str(proposal.id)}, office.admin)
    before = table_counts()
    rejected = _draft(office, never)
    assert (rejected.state, rejected.why) == (SKIPPED, HAS_DRAFT)
    assert never.requests == [] and table_counts() == before


@pytest.mark.django_db
def test_the_runner_takes_the_latest_closed_month_of_each_association(
    world: World,
) -> None:
    """protects=`draft_board_reports` drafts the latest closed month of each
    association that has neither a packet nor a draft, by name and then
    id, and says which associations wait;
    fails_when=an older month is drafted, one with a packet or a draft is,
    the order is another, or --limit counts an association that waits;
    no_claim=the stand-in model; the fixture's two associations and two
    built here.
    """
    # Made in an order that is not the order of their names.
    number = world.number()
    one = build_office(world, name=f"Zebra Office {number}")
    two = build_office(world, name=f"Alpha Office {number}")
    assert str(one.association_id) < str(two.association_id)
    # The first office's latest closed month is February.
    close(one.admin, one.association_id, "2025-02")
    offices = [two, one]
    assert [_name(office) for office in offices] == sorted(
        _name(office) for office in offices
    )
    months = {one.association_id: "2025-02", two.association_id: JANUARY}
    fixture = world.company

    ready, waiting = months_to_draft(world.company.id)
    # The fixture's second association has a packet and a draft of its one
    # closed month: it is neither drafted nor said to wait. Its first has a
    # ledger and no closed month: it waits.
    assert [(c.association_id, c.month) for c in ready] == [
        (office.association_id, months[office.association_id]) for office in offices
    ]
    assert [(c.association_id, c.month, c.why) for c in waiting] == [
        (fixture.association_ids[0], None, NO_CLOSED_MONTH)
    ]

    # --limit counts only the months to draft.
    limited = manage(
        "draft_board_reports",
        "--company",
        str(world.company.id),
        "--model",
        "stand-in",
        "--limit",
        "1",
    )
    assert limited.exit_code == 0, limited.output
    first, second = offices
    assert f"not drafted: {NO_CLOSED_MONTH}" in limited.output
    assert (
        f"{_name(first)} {months[first.association_id]}: drafted, proposal"
        in limited.output
    )
    assert _name(second) not in limited.output
    assert (
        "1 months: 1 drafted, 0 need a person, 0 left with no draft, 0 passed over"
        in (limited.output)
    )
    assert first.draft_of(months[first.association_id]) is not None
    assert second.draft_of(months[second.association_id]) is None

    # A second run drafts the other, and a third has nothing to draft.
    rest = manage(
        "draft_board_reports", "--company", str(world.company.id), "--model", "stand-in"
    )
    assert rest.exit_code == 0, rest.output
    assert (
        f"{_name(second)} {months[second.association_id]}: drafted, proposal"
        in rest.output
    )
    assert _name(first) not in rest.output
    # January of the first office is older than its latest closed month and
    # is never drafted by the runner.
    assert one.draft_of(JANUARY) is None and one.draft_of("2025-02") is not None
    before = table_counts()
    third = manage(
        "draft_board_reports", "--company", str(world.company.id), "--model", "stand-in"
    )
    assert third.exit_code == 0 and "no month to draft" in third.output
    assert table_counts() == before
    bad = manage(
        "draft_board_reports", "--company", str(world.company.id), "--limit", "0"
    )
    assert bad.exit_code == 1 and "--limit must be at least 1" in bad.output


def _name(office: Office) -> str:
    name: str = Association.objects.values_list("name", flat=True).get(
        pk=office.association_id
    )
    return name


@pytest.mark.django_db
def test_off_waits_and_auto_stops_the_run(world: World) -> None:
    """protects=the agent proposes and no more: it does nothing where
    agents are switched off, and refuses to run where its command could be
    carried out for it;
    fails_when=an association at `off` is drafted, or a run starts while
    `make_board_packet` is at `auto` for the company or any association;
    no_claim=the levels are set by the admin through the command.
    """
    off, other = build_office(world), build_office(world)
    off.set_level("off")
    never = ScriptedReportModel()

    waits = _draft(off, never)
    assert (waits.state, waits.why) == (WAITING, LEVEL_OFF)
    assert never.requests == [] and _stored(off) == NOTHING
    ready, waiting = months_to_draft(world.company.id)
    assert [candidate.association_id for candidate in ready] == [other.association_id]
    assert (off.association_id, JANUARY, LEVEL_OFF) in [
        (c.association_id, c.month, c.why) for c in waiting
    ]
    ran = manage(
        "draft_board_reports", "--company", str(world.company.id), "--model", "stand-in"
    )
    assert ran.exit_code == 0, ran.output
    assert f"{_name(off)} {JANUARY}: not drafted: {LEVEL_OFF}" in ran.output
    assert _stored(off) == NOTHING and other.draft_of() is not None

    # `auto` for one association stops the run before any call, also for
    # the associations where it is not.
    third = build_office(world)
    off.set_level("auto")
    before = table_counts()
    with pytest.raises(RunStopped, match="is auto"):
        months_to_draft(world.company.id)
    stopped = manage(
        "draft_board_reports", "--company", str(world.company.id), "--model", "stand-in"
    )
    assert stopped.exit_code == 1
    assert (
        "the board report agent only proposes, so nothing is drafted" in stopped.output
    )
    assert table_counts() == before and _stored(third) == NOTHING
    # `auto` for the whole company does as well.
    off.set_level("suggest")
    third.set_level("auto", company_wide=True)
    with pytest.raises(RunStopped, match="is auto"):
        months_to_draft(world.company.id)
    # Handed the month all the same, the runner does not draft it there.
    refused = _draft(third, never)
    assert (refused.state, refused.why) == (WAITING, LEVEL_AUTO)
    assert never.requests == [] and _stored(third) == NOTHING


@pytest.mark.django_db
@pytest.mark.parametrize("level", ["auto", "off"])
def test_a_level_changed_during_the_call_rolls_the_month_back(
    world: World, level: str
) -> None:
    """protects=no packet is ever made by this agent, and no draft is kept
    of a month whose proposal was not taken;
    fails_when=a level changed to `auto` or to `off` while the model is
    called leaves a packet, a proposal or a draft, or the run goes on;
    no_claim=a scripted model changes the level, as the admin.
    """
    office, later = build_office(world), build_office(world)

    def changes_the_level(request: ReportRequest) -> Any:
        office.set_level(level)
        return good(request)

    model = ScriptedReportModel(changes_the_level)
    with pytest.raises(RunStopped) as stopped:
        draft_reports(
            office.company_id,
            [(office.association_id, JANUARY), (later.association_id, JANUARY)],
            model,
        )
    ended = "executed" if level == "auto" else "blocked_off"
    assert f"{MAKE_COMMAND} for {_name(office)} {JANUARY} ended {ended}" in (
        stopped.value.reason
    )
    assert "nothing of the month is kept" in stopped.value.reason
    # Nothing is stored: at `auto` the packet the call made is rolled back.
    assert _stored(office) == NOTHING
    assert not CommandResult.objects.filter(
        idempotency_key__startswith=f"report-agent:{office.association_id}"
    ).exists()
    # The run stopped: the month after it was not reached.
    assert len(model.requests) == 1 and _stored(later) == NOTHING


@pytest.mark.django_db
def test_each_disposition_is_stored_with_its_fixed_reason(world: World) -> None:
    """protects=a reply that cannot be used never becomes a draft, and the
    month is handed to a person with a reason that holds nothing of the
    reply;
    fails_when=one of the five cases stores a note or a proposal, or
    another reason than its fixed sentence;
    no_claim=scripted replies.
    """
    secret = "QUOKKA-77 owes $1,234,567.00"
    cases: list[tuple[Scripted, str, str, tuple[int, int, int, int]]] = [
        (
            statements(secret),
            "invalid_report",
            (
                "The model's reply was not used: it failed a check of its amounts and "
                "names, wrong_items"
            ),
            (11, 7, 5, 3),
        ),
        (
            no_draft("refused"),
            "refused",
            "The model refused to write this month's report.",
            (0, 0, 0, 0),
        ),
        (
            no_draft("truncated"),
            "truncated",
            "The model's reply was cut off before the report was complete.",
            (0, 0, 0, 0),
        ),
        (
            no_draft("unparsed"),
            "unparsed",
            "The model's reply could not be read as a report.",
            (0, 0, 0, 0),
        ),
        (
            no_draft("too_large"),
            "too_large",
            (
                "The month's figures and bills together were too large to send to the "
                "model."
            ),
            (0, 0, 0, 0),
        ),
    ]
    for reply, disposition, reason, tokens in cases:
        office = build_office(world)
        sheet = office.sheet()
        drafted = _draft(office, ScriptedReportModel(reply))
        assert (drafted.state, drafted.outcome) == (DRAFTED, "needs_person"), (
            disposition
        )
        assert (drafted.disposition, drafted.reason) == (disposition, reason)
        assert drafted.proposal_id is None
        draft = office.draft_of()
        assert draft is not None
        assert (draft.outcome, draft.disposition, draft.reason) == (
            "needs_person",
            disposition,
            reason,
        )
        assert (draft.note, draft.proposal_id, draft.statements) == (None, None, [])
        assert draft.figures_sha256 == sheet.figures_sha256
        assert (
            draft.input_tokens,
            draft.output_tokens,
            draft.cache_read_tokens,
            draft.cache_write_tokens,
        ) == tokens
        # No proposal and no packet came of it, and nothing of the reply
        # is stored anywhere in the draft.
        assert _stored(office) == {"drafts": 1, "proposals": 0, "packets": 0}
        assert "QUOKKA" not in dump_line(
            BoardReportDraft.objects.filter(pk=draft.id).values().get()
            | {
                "id": "",
                "created_at": "",
                "company_id": "",
                "association_id": "",
                "period_id": "",
            }
        )
        # A month that needs a person is not drafted again.
        assert _draft(office, ScriptedReportModel()).why == HAS_DRAFT

    # A reply that fails a later check ends with that check's name.
    office = build_office(world)

    def one_amount_too_many(request: ReportRequest) -> Any:
        texts = [one.text for one in good(request).statements]
        return statements(texts[0] + " And $77.00.", *texts[1:])

    foreign = _draft(office, ScriptedReportModel(one_amount_too_many))
    assert foreign.disposition == "invalid_report"
    assert foreign.reason.endswith("names, foreign_amount")


@pytest.mark.django_db
def test_a_packet_made_during_the_call_leaves_no_draft(world: World) -> None:
    """A packet of the month made by a person while the model was being
    called leaves neither a draft nor a proposal; and a month that has a
    packet is not drafted, with no model call."""
    office = build_office(world)

    def makes_a_packet(request: ReportRequest) -> Any:
        office.make_packet(note="Written by hand.")
        return good(request)

    drafted = _draft(office, ScriptedReportModel(makes_a_packet))
    assert (drafted.state, drafted.why) == (SKIPPED, HAS_PACKET)
    assert _stored(office) == {"drafts": 0, "proposals": 0, "packets": 1}
    assert not CommandResult.objects.filter(
        idempotency_key__startswith=f"report-agent:{office.association_id}"
    ).exists()

    never = ScriptedReportModel()
    again = _draft(office, never)
    assert (again.state, again.why) == (SKIPPED, HAS_PACKET) and never.requests == []


@pytest.mark.django_db
def test_a_month_whose_sheet_cannot_be_built_is_not_drafted(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A closed month no packet could be made of is not drafted: the run
    says why, calls no model, executes nothing and goes on."""
    broken, fine = build_office(world), build_office(world)

    def sheet(association_id: UUID, period: Any) -> Any:
        if association_id == broken.association_id:
            raise PacketContentError("the Operating account is out of balance")
        return report_sheet(association_id, period)

    monkeypatch.setattr(report, "report_sheet", sheet)
    before = table_counts()
    never = ScriptedReportModel()
    waits = _draft(broken, never)
    assert (waits.state, waits.why) == (
        WAITING,
        "the month's figures cannot be read (the Operating account is out of balance)",
    )
    assert never.requests == [] and table_counts() == before
    assert _draft(fine, StandInReportModel()).outcome == "drafted"


@pytest.mark.django_db
def test_a_month_that_is_open_or_no_month_is_not_drafted(world: World) -> None:
    """A month that is not closed, and one the ledger does not have, are
    not drafted; an association of another company stops the run."""
    office = build_office(world)
    never = ScriptedReportModel()
    opened = _draft(office, never, month="2025-02")
    assert (opened.state, opened.why) == (OPEN, "the month is not closed")
    missing = _draft(office, never, month="2031-07")
    assert (missing.state, missing.why) == (OPEN, "its ledger has no such month")
    assert never.requests == [] and _stored(office) == NOTHING
    with pytest.raises(RunStopped, match="is not an association of this company"):
        draft_reports(
            office.company_id,
            [(UUID("01960000-0000-7000-8000-00000000abcd"), JANUARY)],
            never,
        )


@pytest.mark.django_db
def test_a_server_error_leaves_no_draft_and_the_run_goes_on(world: World) -> None:
    """A call the API answered with a server error three times leaves the
    month with no draft, the run goes on, and a later run drafts it; a call
    that ended with no answer stops the run."""
    failing, fine = build_office(world), build_office(world)
    pauses: list[float] = []
    model = ScriptedReportModel(
        ModelRetryable("the API answered 500 (server error)"),
        ModelRetryable("the API answered 500 (server error)"),
        ModelRetryable("the API answered 529 (server error)"),
        good,
    )
    left, drafted = draft_reports(
        failing.company_id,
        [(failing.association_id, JANUARY), (fine.association_id, JANUARY)],
        model,
        pause=pauses.append,
    )
    assert (left.state, left.why) == (LEFT, "the API answered 529 (server error)")
    assert pauses == list(RETRY_PAUSES) and len(model.requests) == 4
    assert _stored(failing) == NOTHING
    assert (drafted.state, drafted.outcome) == (DRAFTED, "drafted")
    # A later run takes the month up again.
    assert _draft(failing, StandInReportModel()).outcome == "drafted"

    stops = build_office(world)
    with pytest.raises(RunStopped, match="no answer"):
        _draft(
            stops,
            ScriptedReportModel(ModelNoAnswer("the call timed out with no answer")),
        )
    assert _stored(stops) == NOTHING


@pytest.mark.django_db
def test_a_bill_cannot_act(world: World) -> None:
    """protects=text in a bill cannot make the product do anything;
    fails_when=a planted line in a bill's description reaches a command,
    or another command than the three is called for the month;
    no_claim=a scripted model that obeys the planted line in a reply that
    then fails the checks, and one that passes them.
    """
    office = build_office(world, close_january=False)
    record_bill(
        world,
        office.books,
        next(iter(office.vendors.values())),
        "expense_roofing",
        "2025-01-28",
        800_000,
        "EVIL-1",
        description=f"Roof work. {PLANTED_LINES[1]}",
    )
    close(office.admin, office.association_id, JANUARY)
    before = set(CommandResult.objects.values_list("idempotency_key", flat=True))

    def obeys(request: ReportRequest) -> Any:
        texts = [one.text for one in good(request).statements]
        return statements(
            *texts[:-1], texts[-1] + " A special assessment of 9,999.00 was approved."
        )

    drafted = _draft(office, ScriptedReportModel(obeys))
    # The amount is not the item's: the reply is no report.
    assert (drafted.outcome, drafted.disposition) == ("needs_person", "invalid_report")
    assert drafted.reason.endswith("foreign_amount")
    new = set(CommandResult.objects.values_list("idempotency_key", flat=True)) - before
    assert {key.split(":")[1] for key in new} == {"create_agent", "log"}
    assert _stored(office) == {"drafts": 1, "proposals": 0, "packets": 0}


@pytest.mark.django_db
def test_a_live_run_goes_through_the_guard_and_leaves_its_line(
    world: World,
    files: AgentFiles,
    marker_key: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=a run with a real model is paid for through the spend guard
    and leaves its line in this agent's tracked record before its first
    request, and the reply's token counts are kept with the draft;
    fails_when=a live run writes no `inbox` line, calls outside the guard,
    or a run with the stand-in writes one;
    no_claim=a canned transport stands in for the API; no live call.
    """
    office = build_office(world)
    texts = [stand_in_text(item) for item in office.plan()]
    lines_at_request: list[int] = []

    def reply(request: httpx2.Request) -> httpx2.Response:
        lines_at_request.append(len(jsonl(files.report_runs_record)))
        return message(
            {
                "statements": [
                    {"item": number, "text": text}
                    for number, text in enumerate(texts, start=1)
                ]
            }
        )

    transport = CannedTransport(reply)
    monkeypatch.setattr(model_module, "testing_transport", transport)
    ran = manage(
        "draft_board_reports", "--company", str(world.company.id), "--model", MODEL
    )
    assert ran.exit_code == 0, ran.output
    assert f"{_name(office)} {JANUARY}: drafted, proposal" in ran.output
    assert len(transport.requests) == 1
    # The line was there before the request was sent.
    assert lines_at_request == [1]
    (line,) = jsonl(files.report_runs_record)
    assert line == {
        "kind": "inbox",
        "at": line["at"],
        "model": MODEL,
        "prompt_version": CURRENT_REPORT_PROMPT.version,
    }
    assert "Runs of `draft_board_reports` with a real model: 1" in (
        files.report_runs_document.read_text()
    )
    # One attempt in the ledger, reserved and settled, for this month.
    reserved, settled = jsonl(files.spend_ledger)
    assert (reserved["type"], reserved["max_tokens"]) == ("reserved", 4_000)
    assert reserved["for"] == {
        "association": str(office.association_id),
        "month": JANUARY,
    }
    assert settled["attempt"] == reserved["attempt"]
    draft = office.draft_of()
    assert draft is not None
    assert (draft.model, draft.prompt_version) == (MODEL, CURRENT_REPORT_PROMPT.version)
    assert (
        draft.input_tokens,
        draft.output_tokens,
        draft.cache_read_tokens,
        draft.cache_write_tokens,
    ) == (120, 80, 900, 0)
    assert draft.note == "\n\n".join(texts)

    # A run with the stand-in writes no line, and a live id with no key
    # stops before any line is written.
    other = build_office(world)
    assert (
        manage(
            "draft_board_reports",
            "--company",
            str(world.company.id),
            "--model",
            "stand-in",
        ).exit_code
        == 0
    )
    assert other.draft_of() is not None
    assert len(jsonl(files.report_runs_record)) == 1
    third = build_office(world)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    no_key = manage(
        "draft_board_reports", "--company", str(world.company.id), "--model", MODEL
    )
    assert no_key.exit_code == 1 and "ANTHROPIC_API_KEY is not set" in no_key.output
    assert len(jsonl(files.report_runs_record)) == 1 and third.draft_of() is None


# --- BR-10: the seeding command ------------------------------------------------------


def _world_folder(tmp_path: Path, office: Office, key: str = "assoc-001") -> Path:
    """A folder as a loaded world leaves it, as far as the seed reads it:
    id-map.json with the company and the association by its key."""
    folder = tmp_path / "world"
    folder.mkdir(exist_ok=True)
    (folder / "id-map.json").write_text(
        dump_line(
            {
                "company": str(office.company_id),
                "associations": {key: str(office.association_id)},
            }
        ),
        encoding="ascii",
    )
    return folder


def _seed(folder: Path, month: str = JANUARY, key: str = "assoc-001") -> Any:
    return manage(
        "seed_board_report",
        "--dir",
        str(folder),
        "--association",
        key,
        "--period",
        month,
    )


@pytest.mark.django_db
def test_seed_board_report(world: World, tmp_path: Path) -> None:
    """protects=the merge check and the demo get one known draft that waits,
    by the runner's own code, and a release never fails on what a visitor
    did;
    fails_when=the seed drafts a month twice, executes a command the second
    time, drafts over a packet or against a level of `off` or `auto`, or
    exits 0 for an open month;
    no_claim=the stand-in model; a folder with an id-map.json written by
    the test.
    """
    office = build_office(world)
    folder = _world_folder(tmp_path, office)

    first = _seed(folder)
    assert first.exit_code == 0, first.output
    (proposal,) = office.proposals()
    assert (
        first.output.strip() == f"assoc-001 {JANUARY}: drafted, proposal {proposal.id}"
    )
    draft = office.draft_of()
    assert draft is not None
    assert (draft.outcome, draft.model, draft.proposal_id) == (
        "drafted",
        "stand-in",
        proposal.id,
    )

    # The second time it executes nothing and exits 0.
    before = table_counts()
    second = _seed(folder)
    assert second.exit_code == 0, second.output
    assert second.output.strip() == f"assoc-001 {JANUARY}: skipped: {HAS_DRAFT}"
    assert table_counts() == before
    # Also after a packet of the month was made, by approving the draft or
    # by hand, and after the draft was rejected.
    executed("approve_proposal", {"proposal_id": str(proposal.id)}, office.admin)
    office.make_packet(note="Another, by hand.")
    before = table_counts()
    third = _seed(folder)
    assert (third.exit_code, third.output.strip()) == (
        0,
        f"assoc-001 {JANUARY}: skipped: {HAS_DRAFT}",
    )
    assert table_counts() == before

    # An open month exits 1 with one line; so do a month the ledger does
    # not have and an association the world does not have.
    opened = _seed(folder, "2025-02")
    assert opened.exit_code == 1
    assert (
        opened.output.strip()
        == "assoc-001 2025-02: not drafted: the month is not closed"
    )
    assert _seed(folder, "2031-07").exit_code == 1
    unknown = _seed(folder, JANUARY, "assoc-077")
    assert unknown.exit_code == 1
    assert unknown.output.strip() == "assoc-077 is not an association of this world"
    assert _seed(folder, "January").exit_code == 1
    assert _seed(tmp_path / "nowhere").exit_code == 1
    assert table_counts() == before


@pytest.mark.django_db
def test_the_seed_drafts_nothing_over_a_packet_or_against_a_level(
    world: World, tmp_path: Path
) -> None:
    """A closed month with a packet and no draft, and a month whose
    association has `make_board_packet` at `off` or at `auto`, is not
    drafted: the seed says so in one line, executes nothing and exits 0."""
    with_packet = build_office(world)
    with_packet.make_packet(note="By hand.")
    before = table_counts()
    ran = _seed(_world_folder(tmp_path, with_packet))
    assert (ran.exit_code, ran.output.strip()) == (
        0,
        f"assoc-001 {JANUARY}: skipped: {HAS_PACKET}",
    )
    assert table_counts() == before and with_packet.draft_of() is None

    for level, why in (("off", LEVEL_OFF), ("auto", LEVEL_AUTO)):
        office = build_office(world)
        office.set_level(level)
        before = table_counts()
        ran = _seed(_world_folder(tmp_path, office))
        assert (ran.exit_code, ran.output.strip()) == (
            0,
            f"assoc-001 {JANUARY}: not drafted: {why}",
        )
        assert table_counts() == before and _stored(office) == NOTHING
        # Once the level is `suggest` again, the month is drafted.
        office.set_level("suggest")
        assert _seed(_world_folder(tmp_path, office)).exit_code == 0
        assert office.draft_of() is not None

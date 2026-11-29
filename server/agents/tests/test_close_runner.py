"""The close agent's runner (CD-4) and who may carry its steps out, and in
what order (CD-9), on books built by commands in the test. No model is
called anywhere in this piece."""

import datetime
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import execute
from actions.models import Agent, AutonomySetting, CommandResult, Proposal
from actions.tests.world import World, table_counts
from agents import close
from agents.close import (
    AGENT_NAME,
    LOG_COMMAND,
    LOGGED_NEEDS_PERSON,
    PASSED,
    PREPARED,
    prepare_closes,
    prepare_month,
    prepared_line,
)
from agents.close_sheet import NOT_TIED, UNPLACED_LINE
from agents.invoice import RunStopped
from agents.tests.close_support import (
    AFTER_JANUARY,
    JANUARY,
    LAST_OF_JANUARY,
    NOTHING_CARRIED_OUT,
    OPERATING_FIGURES,
    RESERVE_FIGURES,
    SEVEN,
    approve_step,
    approve_steps,
    build_desk,
    carried_out,
    preparations,
    proposals_of,
    reject_pending,
)
from agents.tests.support import manage
from conftest import agent_actor, executed, run_command
from ledger.models import JournalEntry, Period
from ledger.tests.banking import reconciliations_of, record_item
from ledger.tests.books import new_books

STEP_COMMANDS = (
    "match_bank_statement",
    "record_bank_item",
    "reconcile_bank_account",
    "close_period",
)


def _set_level(
    world: World, command: str, level: str, association_id: UUID | None = None
) -> None:
    """Set a command's level for agents as the admin: for one association,
    or for the whole company."""
    payload: dict[str, Any] = {"command_name": command, "level": level}
    if association_id is not None:
        payload["association_id"] = str(association_id)
    executed("set_autonomy_level", payload, world.admin)


def _never_reached(*args: Any, **options: Any) -> Any:
    """Stands in for the runner's work on one association where a run must
    stop before it gets there."""
    raise AssertionError("an association was looked at")


def _proposals(association_id: UUID) -> list[Proposal]:
    """The proposals of the four commands for an association, oldest first."""
    return list(
        Proposal.objects.filter(
            association_id=association_id, command_name__in=STEP_COMMANDS
        ).order_by("created_at", "id")
    )


# --- CD-4: a ready month is prepared ---------------------------------------------


@pytest.mark.django_db
def test_a_ready_month_is_prepared_and_nothing_is_carried_out(world: World) -> None:
    """protects=the agent proposes each step of a close and no more: every
    call ends `proposed`, the books are as they were, and the system, not
    the agent, records the preparation;
    fails_when=a step is missing, out of order or under another key, a
    match, an entry, a reconciliation or a closed month comes of the run,
    the preparation's sheet or hash is not the month's, the agent can
    approve its own proposal or log its own preparation, or a second run
    executes anything;
    no_claim=the desk's books, written by hand.
    """
    desk = build_desk(world)
    sheet = desk.sheet()
    before = table_counts()
    prepared = desk.prepare()

    assert (prepared.state, prepared.month, prepared.number, prepared.steps) == (
        PREPARED,
        JANUARY,
        1,
        7,
    )
    assert prepared_line(prepared) == (
        f"{prepared.association_name} {JANUARY}: prepared as number 1, 7 steps proposed"
    )
    # Nothing of the close was carried out.
    assert carried_out(desk.association_id) == NOTHING_CARRIED_OUT
    assert desk.period().status == "open"

    (preparation,) = preparations(desk.association_id)
    assert preparation.id == prepared.preparation_id
    assert (preparation.outcome, preparation.reason, preparation.number) == (
        "prepared",
        None,
        1,
    )
    assert preparation.period_id == desk.period().id
    assert preparation.sheet == sheet.hashed
    assert preparation.figures_sha256 == sheet.figures_sha256
    proposals = proposals_of(preparation)
    assert [step["command"] for step in preparation.steps] == SEVEN
    assert [proposal.command_name for proposal in proposals] == SEVEN
    assert {proposal.status for proposal in proposals} == {"pending"}
    assert {proposal.association_id for proposal in proposals} == {desk.association_id}
    assert proposals == _proposals(desk.association_id)
    operating = {"statement_id": str(desk.operating_statement)}
    reserve = {"statement_id": str(desk.reserve_statement)}
    assert [proposal.payload for proposal in proposals] == [
        operating,
        {"bank_line_id": str(desk.line(desk.operating_statement, 4))},
        operating,
        reserve,
        {"bank_line_id": str(desk.line(desk.reserve_statement, 2))},
        reserve,
        {"association_id": str(desk.association_id), "period": JANUARY},
    ]

    # Each call was the agent "Close agent"'s, under its own key, and ended
    # `proposed`; the log was the system's.
    agent = Agent.objects.get(name=AGENT_NAME)
    assert AGENT_NAME == "Close agent"
    assert {proposal.proposed_by_agent_id for proposal in proposals} == {agent.id}
    stored = {
        result.idempotency_key: result
        for result in CommandResult.objects.filter(
            idempotency_key__startswith="close-agent:"
        )
    }
    keys = [
        f"close-agent:{desk.association_id}:{JANUARY}:1:{number}"
        for number in range(1, 8)
    ]
    log_key = f"close-agent:log:{desk.association_id}:{JANUARY}:1"
    assert set(stored) == {*keys, log_key, "close-agent:create_agent"}
    for key, command, proposal in zip(keys, SEVEN, proposals, strict=True):
        result = stored[key]
        assert (result.command_name, result.outcome) == (command, "proposed")
        assert (result.actor_type, result.actor_id) == ("agent", agent.id)
        assert result.result == {"proposal_id": str(proposal.id)}
    assert (stored[log_key].command_name, stored[log_key].actor_type) == (
        LOG_COMMAND,
        "system",
    )
    assert stored["close-agent:create_agent"].actor_type == "system"
    # Seven proposals, the agent, the preparation, and nine stored results
    # with their nine audit entries: nothing else was written.
    assert table_counts() == {
        **before,
        "agent": before["agent"] + 1,
        "proposal": before["proposal"] + 7,
        "close_preparation": before["close_preparation"] + 1,
        "command_result": before["command_result"] + 9,
        "audit_entry": before["audit_entry"] + 9,
    }

    # The agent can neither approve its proposals nor run the log.
    actor = Actor.for_agent(agent)
    for proposal in proposals:
        refused = approve_step(actor, proposal.id)
        assert (refused.outcome, refused.error_code) == (
            "denied_permission",
            "forbidden",
        )
    logged = run_command(
        LOG_COMMAND,
        {
            "association_id": str(desk.association_id),
            "period": JANUARY,
            "number": 2,
            "outcome": "needs_person",
            "reason": "not_tied",
            "steps": [],
        },
        actor,
    )
    assert (logged.outcome, logged.error_code) == ("denied_permission", "forbidden")
    assert {proposal.status for proposal in _proposals(desk.association_id)} == {
        "pending"
    }

    # A second run executes nothing: the month's steps wait.
    counts = table_counts()
    again = desk.prepare()
    assert (again.state, again.why) == (
        PASSED,
        "it has a preparation whose steps wait for a person",
    )
    assert table_counts() == counts
    assert carried_out(desk.association_id) == NOTHING_CARRIED_OUT


# --- CD-4: a month that waits, and one that needs a person ----------------------


@pytest.mark.django_db
def test_a_month_that_waits_is_not_logged_and_one_that_needs_a_person_is_once(
    world: World,
) -> None:
    """protects=the desk is told once what a person must look at, and
    nothing is written about a month there is nothing to do for;
    fails_when=a month that has not ended or lacks a statement is logged or
    prepared, a month that needs a person is logged twice for one reason
    or not again for another, or steps are proposed for it;
    no_claim=the reasons `unplaced_line` and `not_tied`.
    """
    # Not ended, and no statement: nothing is written.
    desk = build_desk(world)
    before = table_counts()
    early = desk.prepare(today=LAST_OF_JANUARY)
    assert (early.state, early.month, early.why) == (
        PASSED,
        JANUARY,
        "the month has not ended",
    )
    waiting = build_desk(world, statements=False)
    counts = table_counts()
    no_statement = waiting.prepare()
    assert (no_statement.state, no_statement.why) == (
        PASSED,
        "a bank statement of the month is not in",
    )
    assert table_counts() == counts
    assert preparations(desk.association_id) == []
    assert before["close_preparation"] == counts["close_preparation"]

    # A line no rule places: logged, once, with no proposal and no agent.
    odd = build_desk(world, operating_extra=[("2025-01-28", "check", 900, "9999")])
    counts = table_counts()
    logged = odd.prepare()
    assert (logged.state, logged.reason, logged.number, logged.steps) == (
        LOGGED_NEEDS_PERSON,
        UNPLACED_LINE,
        1,
        0,
    )
    assert prepared_line(logged) == (
        f"{logged.association_name} {JANUARY}: needs a person (unplaced_line), "
        "logged as number 1"
    )
    (first,) = preparations(odd.association_id)
    assert first.id == logged.preparation_id
    assert (first.outcome, first.reason, first.number) == (
        "needs_person",
        UNPLACED_LINE,
        1,
    )
    assert (first.steps, first.sheet, first.figures_sha256) == ([], None, None)
    assert table_counts() == {
        **counts,
        "close_preparation": counts["close_preparation"] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    assert not Agent.objects.filter(name=AGENT_NAME).exists()
    assert CommandResult.objects.filter(
        idempotency_key=f"close-agent:log:{odd.association_id}:{JANUARY}:1",
        command_name=LOG_COMMAND,
        actor_type="system",
    ).exists()

    # A second run finds the reason logged and writes nothing.
    counts = table_counts()
    again = odd.prepare()
    assert (again.state, again.why) == (
        PASSED,
        "it needs a person (unplaced_line), as preparation 1 says",
    )
    assert table_counts() == counts

    # The reason changes: the books no longer tie. Logged again, as number 2.
    executed(
        "match_bank_statement",
        {"statement_id": str(odd.reserve_statement)},
        world.admin,
    )
    record_item(world.admin, odd.line(odd.reserve_statement, 2))
    executed(
        "reconcile_bank_account",
        {"statement_id": str(odd.reserve_statement)},
        world.admin,
    )
    executed(
        "post_journal_entry",
        odd.books.entry(
            ("reserve_cash", "debit", 100),
            ("reserve_fund_balance", "credit", 100),
            entry_date="2025-01-20",
        ),
        world.admin,
    )
    changed = odd.prepare()
    assert (changed.state, changed.reason, changed.number) == (
        LOGGED_NEEDS_PERSON,
        NOT_TIED,
        2,
    )
    assert [
        (one.number, one.outcome, one.reason)
        for one in preparations(odd.association_id)
    ] == [(1, "needs_person", UNPLACED_LINE), (2, "needs_person", NOT_TIED)]
    assert _proposals(odd.association_id) == []


# --- CD-4: the levels ------------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("command", STEP_COMMANDS)
def test_an_association_at_off_waits_and_nothing_is_written(
    world: World, command: str
) -> None:
    """protects=the agent does nothing where agents are switched off for
    one of the four commands of a close;
    fails_when=a month is prepared, or logged as needing a person, where
    one of the four is at `off`, by the association's row or the
    company's;
    no_claim=the levels are set by the admin through the command.
    """
    ready = build_desk(world)
    # Its month needs a person: at `off` not even that is written.
    odd = build_desk(world, operating_extra=[("2025-01-28", "check", 900, "9999")])
    for desk in (ready, odd):
        _set_level(world, command, "off", desk.association_id)
    before = table_counts()
    for desk in (ready, odd):
        waits = desk.prepare()
        assert (waits.state, waits.month, waits.why) == (
            PASSED,
            None,
            f"agents are switched off for {command} there",
        )
        assert prepared_line(waits) == (
            f"{waits.association_name}: not prepared: agents are switched off "
            f"for {command} there"
        )
    assert table_counts() == before

    # `suggest` again for the one, and `off` for the whole company: the
    # association's own row holds for it, and the other still waits.
    _set_level(world, command, "suggest", ready.association_id)
    _set_level(world, command, "off")
    assert ready.prepare().state == PREPARED
    assert odd.prepare().state == PASSED
    assert preparations(odd.association_id) == []


@pytest.mark.django_db
def test_auto_anywhere_stops_the_run_before_a_call(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the agent refuses to run where one of its commands would be
    carried out for it, and a level that can never carry a bank's item out
    does not stop it;
    fails_when=a run starts while `match_bank_statement`,
    `reconcile_bank_account` or `close_period` is at `auto` for the company
    or for any association, an association is looked at before the run
    stops, or anything is written by it; or a stored `auto` for
    `record_bank_item` stops the run or carries the item out;
    no_claim=the levels are set by the admin through the command, and the
    stored `auto` of `record_bank_item` by a row written around it.
    """
    desk, other = build_desk(world), build_desk(world)
    company_id = world.company.id
    for command in ("match_bank_statement", "reconcile_bank_account", "close_period"):
        # For another association than the one that is ready, and then for
        # the whole company.
        for association_id in (other.association_id, None):
            _set_level(world, command, "auto", association_id)
            before = table_counts()
            with pytest.raises(RunStopped, match=f"the level of {command} is auto"):
                prepare_closes(company_id, today=AFTER_JANUARY)
            # The run stops before any association is looked at.
            with monkeypatch.context() as patch:
                patch.setattr(close, "prepare_month", _never_reached)
                with pytest.raises(RunStopped, match="the close agent only proposes"):
                    prepare_closes(company_id, today=AFTER_JANUARY)
            with pytest.raises(RunStopped, match="the close agent only proposes"):
                desk.prepare()
            # Handed the month with the run not to be stopped, as the seed
            # hands it, the runner writes nothing either.
            passed = desk.prepare(stop_at_auto=False)
            assert passed.state == PASSED and passed.why is not None
            assert passed.why.startswith(f"the level of {command} is auto")
            ran = manage("prepare_closes", "--company", str(company_id))
            assert ran.exit_code == 1
            assert "the close agent only proposes, so nothing is prepared" in ran.output
            assert table_counts() == before
            _set_level(world, command, "suggest", association_id)
    assert preparations(desk.association_id) == []
    assert not Agent.objects.filter(name=AGENT_NAME).exists()

    # `auto` cannot be set for `record_bank_item`; a stored one is read as
    # `suggest`: the run goes on, and the item is proposed.
    refused = run_command(
        "set_autonomy_level",
        {"command_name": "record_bank_item", "level": "auto"},
        world.admin,
    )
    assert (refused.outcome, refused.error_code) == (
        "rejected_invalid",
        "validation_error",
    )
    AutonomySetting.objects.create(
        company_id=company_id, command_name="record_bank_item", level="auto"
    )
    prepared = desk.prepare()
    assert (prepared.state, prepared.steps) == (PREPARED, 7)
    assert carried_out(desk.association_id) == NOTHING_CARRIED_OUT
    (preparation,) = preparations(desk.association_id)
    assert {proposal.status for proposal in proposals_of(preparation)} == {"pending"}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("command", "level", "ended"),
    [
        # The reserve statement's matching is carried out for the agent.
        ("match_bank_statement", "auto", "executed"),
        # The close is refused for the agent: no account is reconciled.
        ("close_period", "auto", "rejected_invalid (not_reconciled)"),
        ("reconcile_bank_account", "off", "blocked_off"),
    ],
)
def test_a_level_changed_between_two_calls_rolls_the_month_back(
    world: World, monkeypatch: pytest.MonkeyPatch, command: str, level: str, ended: str
) -> None:
    """protects=nothing of a close is ever carried out by this agent, and
    no part of a preparation is kept when one of its calls was not taken
    as a proposal;
    fails_when=a level changed after the first call leaves a proposal, a
    preparation, a match or anything else of the month behind, or the run
    goes on;
    no_claim=the level is changed inside the runner's own transaction, by
    a stand-in for `execute` that changes it after the first call; a
    change committed by another session is the real-commit test's kind.
    """
    desk = build_desk(world)
    # The agent is there beforehand, so that the counts below are the
    # month's alone.
    close._agent(world.company.id)
    before = table_counts()
    calls: list[str] = []

    def changed_after_the_first(name: str, payload: Any, key: str, actor: Any) -> Any:
        outcome = execute(name, payload, key, actor)
        calls.append(f"{name}: {outcome.outcome}")
        if len(calls) == 1:
            _set_level(world, command, level, desk.association_id)
        return outcome

    monkeypatch.setattr(close, "execute", changed_after_the_first)
    with pytest.raises(RunStopped) as stopped:
        desk.prepare()
    assert f"ended {ended} for the agent, which only proposes" in stopped.value.reason
    assert stopped.value.reason.startswith(f"{command} for ")
    assert stopped.value.reason.endswith("nothing of the month is kept")
    assert calls[0] == "match_bank_statement: proposed"
    assert calls[-1].startswith(f"{command}: ")

    # Everything of the month went with the transaction: the proposals that
    # were taken, what the last call carried out, and the changed level.
    assert table_counts() == before
    assert carried_out(desk.association_id) == NOTHING_CARRIED_OUT
    assert _proposals(desk.association_id) == []
    assert preparations(desk.association_id) == []


# --- CD-4: the run over a company ------------------------------------------------


@pytest.mark.django_db
def test_the_runner_takes_each_association_in_its_order(world: World) -> None:
    """protects=a run prepares the earliest open month of every association
    that is ready, in an order a person can foresee, and `--limit` counts
    the months it prepares and no other;
    fails_when=associations are taken in another order than by name and
    then id, one that waits or needs a person counts towards the limit, an
    association with no ledger is looked at, or a month is prepared twice;
    no_claim=the fixture's two associations are among those looked at: the
    first has no bank account and is ready, the second lacks a statement.
    """
    company_id = world.company.id
    # Made in an order that is not the order of their names. "Aa" stands
    # before the fixture's "Alder", "Zz" after it.
    last = build_desk(world, name="Zz Close Last")
    waits = build_desk(world, name="Aa Close Waits", statements=False)
    odd = build_desk(
        world,
        name="Ab Close Odd",
        operating_extra=[("2025-01-28", "check", 900, "9999")],
    )
    first = build_desk(world, name="Ac Close First")
    alder_one, alder_two = world.company.association_ids
    today = datetime.date(2025, 3, 1)

    # With a limit of one, the two that wait or need a person before the
    # first ready one do not count: it is the one that is prepared.
    seen: list[str] = []
    done = prepare_closes(
        company_id,
        1,
        today=today,
        on_done=lambda one: seen.append(prepared_line(one)),
    )
    assert [(one.association_id, one.state) for one in done] == [
        (waits.association_id, PASSED),
        (odd.association_id, LOGGED_NEEDS_PERSON),
        (first.association_id, PREPARED),
    ]
    no_statement = "not prepared: a bank statement of the month is not in"
    assert seen == [
        f"Aa Close Waits {JANUARY}: {no_statement}",
        f"Ab Close Odd {JANUARY}: needs a person (unplaced_line), logged as number 1",
        f"Ac Close First {JANUARY}: prepared as number 1, 7 steps proposed",
    ]
    assert preparations(last.association_id) == []

    # The whole company, through the command: every association with a
    # ledger, by name, each said in one line.
    ran = manage("prepare_closes", "--company", str(company_id))
    assert ran.exit_code == 0, ran.output
    lines = ran.output.splitlines()
    assert [line.split(":")[0] for line in lines[:-1]] == [
        f"Aa Close Waits {JANUARY}",
        f"Ab Close Odd {JANUARY}",
        f"Ac Close First {JANUARY}",
        f"Alder Association 1 {JANUARY}",
        "Alder Association 2 2025-02",
        f"Zz Close Last {JANUARY}",
    ]
    assert lines[2].endswith("it has a preparation whose steps wait for a person")
    assert lines[3].endswith("prepared as number 1, 1 steps proposed")
    assert lines[4].endswith("a bank statement of the month is not in")
    assert lines[5].endswith("prepared as number 1, 7 steps proposed")
    assert lines[-1] == (
        "6 associations: 2 months prepared, 0 logged as needing a person, 4 passed over"
    )
    # The first association of the fixture has no bank account: its close
    # is the one command.
    (plain,) = preparations(alder_one)
    assert [step["command"] for step in plain.steps] == ["close_period"]
    # The second holds what the fixture logged for it, and no more.
    assert [
        (one.number, one.outcome, one.reason) for one in preparations(alder_two)
    ] == [(1, "needs_person", "not_tied")]
    # Nothing was carried out anywhere, and no month was prepared twice.
    for association_id in (first.association_id, last.association_id, alder_one):
        assert len(preparations(association_id)) == 1
        assert not Period.objects.filter(
            association_id=association_id, status="closed"
        ).exists()

    # A limit below one is refused before anything is looked at.
    refused = manage("prepare_closes", "--company", str(company_id), "--limit", "0")
    assert refused.exit_code == 1
    assert "--limit must be at least 1" in refused.output


@pytest.mark.django_db
def test_a_month_whose_steps_were_all_rejected_is_prepared_again(world: World) -> None:
    """protects=a person who turns a prepared close down gets a new one at
    the next run, and never the proposals they rejected;
    fails_when=a month whose steps were all rejected is not prepared again,
    is prepared under its first number or keys, or reuses a proposal;
    no_claim=a manager rejects; the desk's books.
    """
    desk = build_desk(world)
    assert desk.prepare().number == 1
    (first,) = preparations(desk.association_id)
    assert reject_pending(world.actors["manager"], first, "not this month") == 7
    assert {proposal.status for proposal in proposals_of(first)} == {"rejected"}

    again = desk.prepare()
    assert (again.state, again.number, again.steps) == (PREPARED, 2, 7)
    _, second = preparations(desk.association_id)
    assert (second.number, second.outcome) == (2, "prepared")
    assert second.figures_sha256 == first.figures_sha256
    new = proposals_of(second)
    assert {proposal.status for proposal in new} == {"pending"}
    assert not {proposal.id for proposal in new} & {
        proposal.id for proposal in proposals_of(first)
    }
    assert [proposal.payload for proposal in new] == [
        proposal.payload for proposal in proposals_of(first)
    ]
    keys = set(
        CommandResult.objects.filter(
            idempotency_key__startswith=f"close-agent:{desk.association_id}:"
        ).values_list("idempotency_key", flat=True)
    )
    assert keys == {
        f"close-agent:{desk.association_id}:{JANUARY}:{number}:{step}"
        for number in (1, 2)
        for step in range(1, 8)
    }
    assert carried_out(desk.association_id) == NOTHING_CARRIED_OUT


# --- CD-9: who may, and in what order --------------------------------------------


@pytest.mark.django_db
def test_who_may_approve_a_step_and_in_what_order(world: World) -> None:
    """protects=a close is carried out by an accountant or an admin, step
    by step, each command deciding for itself: a manager and a read-only
    member cannot approve one, and a step out of its order is refused by
    the ledger's own rule;
    fails_when=a manager's or a read-only member's approval of any step is
    carried out or changes anything, the close is approved before the
    accounts are reconciled, a reconciliation before its lines are
    matched, or a refused step does not stay pending;
    no_claim=a manager's rejection is carried out at the end, on one step.
    """
    desk = build_desk(world)
    desk.prepare()
    (preparation,) = preparations(desk.association_id)
    proposals = proposals_of(preparation)
    before = table_counts()

    for role in ("manager", "read_only"):
        for proposal in proposals:
            denied = approve_step(world.actors[role], proposal.id)
            assert (denied.outcome, denied.error_code) == (
                "denied_permission",
                "forbidden",
            ), (role, proposal.command_name)
    # Each refusal left an audit entry and nothing else.
    assert table_counts() == {**before, "audit_entry": before["audit_entry"] + 14}

    # With every step pending, the close first and a reconciliation first
    # are refused by the ledger, and stay pending.
    accountant = desk.accountant
    the_close = approve_step(accountant, proposals[6].id)
    assert (the_close.outcome, the_close.error_code, the_close.detail) == (
        "rejected_invalid",
        "not_reconciled",
        "Operating account",
    )
    for index, unmatched in ((2, "4"), (5, "2")):
        reconciliation = approve_step(accountant, proposals[index].id)
        assert (
            reconciliation.outcome,
            reconciliation.error_code,
            reconciliation.detail,
        ) == ("rejected_invalid", "unmatched_lines", unmatched)
    assert {proposal.status for proposal in proposals_of(preparation)} == {"pending"}
    assert carried_out(desk.association_id) == NOTHING_CARRIED_OUT

    # In order, the accountant carries all seven out, and the month is
    # closed by that member.
    approve_steps(accountant, preparation, 7)
    assert {proposal.status for proposal in proposals_of(preparation)} == {"approved"}
    assert carried_out(desk.association_id) == {
        "matches": 6,
        "bank_items": 2,
        "reconciliations": 2,
        "closed": [JANUARY],
    }
    assert reconciliations_of(desk.operating_statement) == [OPERATING_FIGURES]
    assert reconciliations_of(desk.reserve_statement) == [RESERVE_FIGURES]
    january = desk.period()
    accountant_id = world.staff_ids["accountant"]
    assert (january.closed_by_type, january.closed_by_id) == ("staff", accountant_id)
    for entry in JournalEntry.objects.filter(
        association_id=desk.association_id, kind="bank_item"
    ):
        assert (entry.actor_type, entry.actor_id, entry.command_name) == (
            "staff",
            accountant_id,
            "record_bank_item",
        )

    # A manager's rejection is carried out: of a new month's preparation.
    other = build_desk(world)
    other.prepare()
    (waiting,) = preparations(other.association_id)
    assert reject_pending(world.actors["manager"], waiting) == 7
    assert {proposal.status for proposal in proposals_of(waiting)} == {"rejected"}
    assert carried_out(other.association_id) == NOTHING_CARRIED_OUT
    # A read-only member's rejection is not.
    third = build_desk(world)
    third.prepare()
    (kept,) = preparations(third.association_id)
    denied = run_command(
        "reject_proposal",
        {"proposal_id": str(proposals_of(kept)[0].id)},
        world.actors["read_only"],
    )
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert {proposal.status for proposal in proposals_of(kept)} == {"pending"}


@pytest.mark.django_db
def test_an_agent_of_the_company_cannot_carry_a_step_out(world: World) -> None:
    """protects=no agent decides a step of a close: only a person carries
    one out or turns it down;
    fails_when=another agent of the company than the close agent is let
    approve or reject a step, or anything is carried out by its call;
    no_claim=the fixture's agent stands for every other agent; the close
    agent itself is tried in the test of a prepared month.
    """
    desk = build_desk(world)
    desk.prepare()
    (preparation,) = preparations(desk.association_id)
    first = proposals_of(preparation)[0]
    for command in ("approve_proposal", "reject_proposal"):
        denied = run_command(
            command,
            {"proposal_id": str(first.id)},
            agent_actor(world.company.agent_id),
        )
        assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    assert carried_out(desk.association_id) == NOTHING_CARRIED_OUT


@pytest.mark.django_db
def test_an_association_of_another_company_stops_the_run(world: World) -> None:
    """protects=the runner works inside the company's fence: it prepares
    nothing for an association that is not the company's;
    fails_when=an association that the company does not have is looked at
    or prepared, or the run goes on; or one of the company's own with a
    ledger and no bank account is not prepared with its one step;
    no_claim=an id that no association has stands for another company's:
    through the fence the two read the same.
    """
    with pytest.raises(RunStopped, match="is not an association of this company"):
        prepare_month(world.company.id, UUID(int=7), today=AFTER_JANUARY)
    # One of the company's own, with a ledger and no bank account, is.
    books = new_books(world.admin)
    prepared = prepare_month(
        world.company.id, books.association_id, today=AFTER_JANUARY
    )
    assert (prepared.state, prepared.steps) == (PREPARED, 1)

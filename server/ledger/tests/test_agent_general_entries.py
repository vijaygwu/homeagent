"""General entries and reversals by agents (L6-7a): an agent can propose
either and can carry out neither, whatever level is set or stored.

`post_journal_entry` and `reverse_journal_entry` can take cash out of an
account with no cash check and no spend cap. A person with the role may do
that. An agent may not: it could go around the limits on money.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.execute import autonomy_level
from actions.models import AutonomySetting, Proposal
from actions.registry import Command, registered_commands
from actions.tests.world import World, post_command, table_counts
from conftest import executed, run_command
from ledger.balances import account_balances
from ledger.models import JournalEntry
from ledger.tests.books import Books, journal, new_books, run_sql
from ledger.tests.documents import (
    assert_ties,
    bill,
    day,
    document_rows,
    invoice_payload,
)
from tenancy.context import set_company

GENERAL_COMMANDS = ("post_journal_entry", "reverse_journal_entry")


def _state(association_id: UUID) -> tuple[Any, ...]:
    """The journal and the documents of an association."""
    return journal(association_id), document_rows(association_id)


def _cash(books: Books, role: str) -> int:
    balances = account_balances(books.association_id, day("2025-12-31"))
    return balances[books.accounts[role].id]


def test_the_two_general_commands_are_closed_to_agents() -> None:
    """A command may be carried out by an agent unless it says otherwise.
    The two commands that post and reverse general entries say otherwise,
    and no command of the action layer itself does. Which other ledger
    commands do is listed in test_registry.py, command by command."""
    assert Command.agent_may_execute is True
    commands = registered_commands()
    assert all(commands[name].agent_may_execute is False for name in GENERAL_COMMANDS)
    of_the_action_layer = [
        command
        for command in commands.values()
        if command.__module__.startswith("actions.commands.")
    ]
    assert len(of_the_action_layer) >= 14
    assert all(command.agent_may_execute is True for command in of_the_action_layer)


@pytest.mark.django_db
def test_agent_cannot_post_general_entries(world: World) -> None:
    """protects=an agent cannot go around the cash check and the cap by
    taking cash out through a general entry, a transfer's four lines among
    them, or through a reversal;
    fails_when=`auto` is accepted for either command, or an agent's general
    entry or reversal is posted at any level;
    no_claim=one agent; the stored `auto` row is written by raw SQL.
    """
    books = new_books(world.admin, operating=1_000_000, reserve=2_000_000)
    association_id = books.association_id
    agent = world.agent
    client = world.client("admin")

    def set_level(name: str, level: str) -> None:
        executed(
            "set_autonomy_level",
            {
                "association_id": str(association_id),
                "command_name": name,
                "level": level,
            },
            world.admin,
        )

    # `auto` is refused for both, for an association and for the company,
    # in process and over HTTP, and stores nothing.
    settings = AutonomySetting.objects.count()
    counts = table_counts()
    for name in GENERAL_COMMANDS:
        for scope in ({"association_id": str(association_id)}, {}):
            payload = {**scope, "command_name": name, "level": "auto"}
            outcome = run_command("set_autonomy_level", payload, world.admin)
            assert (outcome.outcome, outcome.error_code, outcome.detail) == (
                "rejected_invalid",
                "validation_error",
                "payload: level_not_allowed",
            ), name
            response = post_command(client, "set_autonomy_level", payload)
            assert response.status_code == 422, response.content
            body = response.json()
            assert (body["error_code"], body["detail"]) == (
                "validation_error",
                "payload: level_not_allowed",
            )
            set_company(world.company.id)
    assert AutonomySetting.objects.count() == settings
    assert table_counts() == {**counts, "audit_entry": counts["audit_entry"] + 8}
    # `suggest` and `off` are accepted, and so is `auto` for another command.
    for name in GENERAL_COMMANDS:
        for level in ("suggest", "off", "suggest"):
            set_level(name, level)
            assert autonomy_level(association_id, name) == level
    set_level("record_vendor_invoice", "auto")
    AutonomySetting.objects.filter(association_id=association_id).delete()

    # The operating fund owes the reserve fund 8,675 cents. These are the
    # four lines that would move it: no line is on a sub-ledger account, and
    # 8,675 cents of operating cash would leave with no cash check.
    unit_id = world.fresh_unit(association_id)
    bill(world.admin, unit_id, "2025-03", "2025-03-01", 34_700, 8_675)
    transfer = books.entry(
        ("reserve_cash", "debit", 8_675),
        ("due_from_operating", "credit", 8_675),
        ("due_to_reserve", "debit", 8_675),
        ("operating_cash", "credit", 8_675),
        entry_date="2025-03-05",
        memo="Reserve share to the reserve account",
    )
    # A general entry that brought cash in, for the agent to try to reverse.
    receipt = executed(
        "post_journal_entry",
        books.entry(
            ("operating_cash", "debit", 5_000),
            ("operating_fund_balance", "credit", 5_000),
            entry_date="2025-03-02",
        ),
        world.admin,
    )["entry_id"]
    reversal = {"entry_id": receipt, "entry_date": "2025-03-06", "memo": "Undo"}
    calls = {"post_journal_entry": transfer, "reverse_journal_entry": reversal}

    def stored_level(name: str, level: str, scope: UUID | None) -> None:
        """Write the one level row of a command by raw SQL, around
        set_autonomy_level: for the association, or for the whole company
        when `scope` is None."""
        run_sql("DELETE FROM autonomy_setting WHERE command_name = %s", [name])
        run_sql(
            "INSERT INTO autonomy_setting (company_id, association_id, "
            "command_name, level) VALUES (%s, %s, %s, %s)",
            [world.company.id, scope, name, level],
        )
        assert autonomy_level(association_id, name) == level

    # At every level, stored for the association or for the company: the
    # agent's call is proposed or blocked, and nothing is posted.
    expected = {"auto": "proposed", "suggest": "proposed", "off": "blocked_off"}
    proposals: dict[str, UUID] = {}
    for name, payload in calls.items():
        for stored_for in (association_id, None):
            for level, ending in expected.items():
                stored_level(name, level, stored_for)
                before = _state(association_id)
                outcome = run_command(name, payload, agent)
                assert outcome.outcome == ending, (name, level, outcome)
                assert _state(association_id) == before, (name, level)
                if level == "auto":
                    assert outcome.result is not None
                    proposals[name] = UUID(outcome.result["proposal_id"])
                    proposal = Proposal.objects.get(pk=proposals[name])
                    assert (
                        proposal.command_name,
                        proposal.reason,
                        proposal.status,
                    ) == (name, "suggest", "pending")
    assert _cash(books, "operating_cash") == 1_005_000
    assert _cash(books, "reserve_cash") == 2_000_000

    # The stored row does carry a command out where the agent may: the same
    # agent's invoice, at the same level written the same way, is recorded.
    stored_level("record_vendor_invoice", "auto", association_id)
    invoiced = run_command(
        "record_vendor_invoice", invoice_payload(books, world.company.vendor_id), agent
    )
    assert invoiced.outcome == "executed", invoiced

    # A staff member with the role still posts the same entry, with the
    # stored level at `auto`.
    stored_level("post_journal_entry", "auto", association_id)
    posted = executed("post_journal_entry", transfer, world.actors["accountant"])
    entry = JournalEntry.objects.get(pk=posted["entry_id"])
    assert (entry.kind, entry.line_count, entry.actor_type, entry.actor_id) == (
        "general",
        4,
        "staff",
        world.staff_ids["accountant"],
    )
    assert _cash(books, "operating_cash") == 1_005_000 - 8_675
    assert _cash(books, "reserve_cash") == 2_000_000 + 8_675
    # And what the agent proposed is made in the name of the staff member
    # who approves it.
    approved = executed(
        "approve_proposal",
        {"proposal_id": str(proposals["reverse_journal_entry"])},
        world.admin,
    )
    undone = JournalEntry.objects.get(pk=approved["result"]["entry_id"])
    assert (undone.kind, undone.actor_type, undone.actor_id) == (
        "reversal",
        "staff",
        world.staff_ids["admin"],
    )
    assert _cash(books, "operating_cash") == 1_000_000 - 8_675
    assert_ties(association_id)

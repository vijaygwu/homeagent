"""The accounts app's one command in the registry, and what a call of it
names (N1-8 of docs/specs/n1-names-and-records.md).

`set_staff_name` is the accounts app's, registered when the app is ready.
An entry of it names the person by the email address, which no command
changes, and holds the name that call set, so that the log shows every
name a person has had. The things are read over HTTP, as a page reads
them: an entry's through `GET /api/audit` and a proposal's through
`GET /api/work/queue`. Every test that asks for a database is rolled back.
"""

import os
import subprocess
import sys
from typing import Any

import pytest

from actions.registry import CONTROL_COMMANDS, registered_commands
from actions.tests.world import COMMAND_NAMES, World, build_world
from audit import things
from conftest import ApiClient, TwoCompanies, run_command
from tenancy.context import set_company
from work.tests.support import items_of, queue, thing

COMMAND = "set_staff_name"
AUDIT = "/api/audit"


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


def test_the_registry_holds_the_accounts_apps_one_command() -> None:
    """protects=N1-8 and design rule 1: the name is set by one registered
    command of the accounts app, which every role may call and no agent
    may carry out, and every command that names something has its rule;
    fails_when=the commands registered from `accounts.commands.` are not
    `set_staff_name` alone, under its own name; its roles are not the four;
    it is open to agents, moves money or is a control command; the
    commands of `server/actions/commands/` are not the fourteen they were,
    and `test_spend`; or the command has no rule in `RULES`, is listed in
    `NO_THING`, or is taken for a decision;
    no_claim=the registry of this process; a fresh process is asked by the
    test below.
    """
    of_accounts = {
        name: command
        for name, command in registered_commands().items()
        if command.__module__.startswith("accounts.commands.")
    }
    assert set(of_accounts) == {COMMAND}
    command = of_accounts[COMMAND]
    assert command.name == COMMAND
    assert command.__module__ == "accounts.commands.set_staff_name"
    assert command.permission_roles == frozenset(
        {"admin", "manager", "accountant", "read_only"}
    )
    assert command.agent_may_execute is False
    assert command.moves_money is False
    assert COMMAND not in CONTROL_COMMANDS
    # The commands of the action layer's own folder are the fourteen they
    # were, and the one the tests register.
    of_actions = {
        name
        for name, registered in registered_commands().items()
        if registered.__module__.startswith("actions.commands.")
    }
    assert of_actions == {*COMMAND_NAMES, "test_spend"}
    assert len(COMMAND_NAMES) == 14 and COMMAND not in COMMAND_NAMES
    # It names something: a rule of its own, and no place among the
    # commands that name nothing or among the decisions.
    assert COMMAND in things.RULES
    assert COMMAND not in things.NO_THING and COMMAND not in things.DECISIONS


@pytest.mark.parametrize("testing", [False, True])
def test_the_command_registers_at_start_up(testing: bool) -> None:
    """protects=N1-8: the server knows the command as soon as Django has
    started, with nothing imported by hand, so that its endpoint and its
    rule are there in every process;
    fails_when=a new Python process that starts Django, with or without
    TESTING, does not register `set_staff_name` from `accounts.commands.`,
    registers another command from there, or registers other commands of
    `server/actions/commands/` than the fourteen, with `test_spend` under
    TESTING alone;
    no_claim=two fresh processes, which read no database.
    """
    env = {key: value for key, value in os.environ.items() if key != "HA_TESTING"}
    env["DJANGO_SETTINGS_MODULE"] = "homeagent.settings"
    if testing:
        env["HA_TESTING"] = "1"
    script = (
        "import django; django.setup(); "
        "from actions.registry import registered_commands; "
        "found = registered_commands(); "
        "print(' '.join(name for name, command in found.items() "
        "if command.__module__.startswith('accounts.commands.'))); "
        "print(' '.join(name for name, command in found.items() "
        "if command.__module__.startswith('actions.commands.')))"
    )
    done = subprocess.run(
        [sys.executable, "-c", script],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    of_accounts, of_actions = (line.split() for line in done.stdout.splitlines())
    assert of_accounts == [COMMAND]
    assert of_actions == sorted([*COMMAND_NAMES, *(["test_spend"] if testing else [])])


def _entries(client: ApiClient) -> dict[str, dict[str, Any]]:
    """Every entry of the company's log, by its id: the list is paged to
    its end."""
    found: dict[str, dict[str, Any]] = {}
    cursor = None
    while True:
        asked: dict[str, Any] = {"limit": 200}
        if cursor is not None:
            asked["cursor"] = cursor
        response = client.get(AUDIT, asked)
        assert response.status_code == 200, response.content
        body = response.json()
        for entry in body["items"]:
            found[entry["id"]] = entry
        cursor = body["next_cursor"]
        if cursor is None:
            return found


@pytest.mark.django_db
def test_an_entry_of_the_command_names_the_person_and_the_name_it_set(
    world: World,
) -> None:
    """protects=N1-8, work rule 10 and name rule 8: an entry of
    `set_staff_name` names the person by the email address and shows the
    name that call set, so that the log shows every name a person has had,
    on any day;
    fails_when=an entry of the command names another kind than `named`,
    another `name` than the staff member's email address, another
    `name_set` than the name its own payload holds, or a target; three
    entries of one person, who was given a name, then another, then none,
    do not read apart as the address with the first name, the address with
    the second and the address alone, as when the thing holds the person's
    label of today or the name of the row and not of the payload; one of
    them reads otherwise after the person is named again; a proposal of
    the command on Work, the entry that proposed it, the approval's entry
    or the entry the approval wrote for the stored command holds another
    thing; an entry that was denied, or refused by the handler, does not
    hold the address and the name it would have set; an entry refused as
    not valid names anything; any other thing of the log or of Work holds
    a `name_set`; or an entry of `assign_staff` names the person otherwise
    than by the label of today;
    no_claim=the world's manager and accountant, named by the admin, by
    themselves and by the company's agent; the things are read as the
    read-only member.
    """
    company = world.company
    ids, emails = world.staff_ids, world.emails
    manager, manager_email = ids["manager"], emails["manager"]
    set_company(company.id)
    client = world.client("read_only")

    def call(name: str | None) -> str:
        """The admin names the manager; the id of the entry it wrote."""
        outcome = run_command(
            COMMAND, {"staff_user_id": str(manager), "name": name}, world.admin
        )
        assert outcome.outcome == "executed", outcome
        return str(outcome.audit_id)

    # A name, then another, then none: three entries of one person.
    given = [
        (call("Dana Whitcombe"), "Dana Whitcombe"),
        (call("Dana W. Okafor"), "Dana W. Okafor"),
        (call(None), None),
    ]
    expected = {
        entry_id: thing("named", name=manager_email, name_set=name)
        for entry_id, name in given
    }
    # They read apart, and the one that removed the name holds the address
    # alone.
    assert len({str(named) for named in expected.values()}) == 3
    assert expected[given[2][0]] == thing("named", name=manager_email)

    def holds_what_is_expected() -> dict[str, dict[str, Any]]:
        entries = _entries(client)
        set_company(company.id)
        for entry_id, named in expected.items():
            assert entries[entry_id]["command_name"] == COMMAND
            assert entries[entry_id]["thing"] == named, entry_id
            assert entries[entry_id]["thing"]["target"] is None
        return entries

    holds_what_is_expected()
    # Each still reads so after the person is named again.
    expected[call("Priya Venkat")] = thing(
        "named", name=manager_email, name_set="Priya Venkat"
    )
    holds_what_is_expected()

    # An entry that was denied holds the address and the name it would
    # have set: the manager may not name the accountant.
    denied = run_command(
        COMMAND,
        {"staff_user_id": str(ids["accountant"]), "name": "Grace Okonkwo"},
        world.actors["manager"],
    )
    assert (denied.outcome, denied.error_code) == ("denied_permission", "forbidden")
    expected[str(denied.audit_id)] = thing(
        "named", name=emails["accountant"], name_set="Grace Okonkwo"
    )
    # So does one the handler refused: the name is the manager's.
    taken = run_command(
        COMMAND,
        {"staff_user_id": str(ids["accountant"]), "name": "PRIYA VENKAT"},
        world.admin,
    )
    assert (taken.outcome, taken.error_code) == ("rejected_invalid", "name_taken")
    expected[str(taken.audit_id)] = thing(
        "named", name=emails["accountant"], name_set="PRIYA VENKAT"
    )
    # And one refused as not valid names nothing.
    not_valid = run_command(
        COMMAND,
        {"staff_user_id": str(ids["accountant"]), "name": "grace@example.com"},
        world.admin,
    )
    assert (not_valid.outcome, not_valid.error_code) == (
        "rejected_invalid",
        "validation_error",
    )

    # A proposal of the command on Work holds the same thing, and so do
    # the entry that proposed it, the approval's own entry and the entry
    # the approval wrote for the stored command.
    proposed = run_command(
        COMMAND,
        {"staff_user_id": str(ids["accountant"]), "name": "Rafael Ibarrola"},
        world.agent,
    )
    assert proposed.outcome == "proposed" and proposed.result is not None
    of_the_proposal = thing(
        "named", name=emails["accountant"], name_set="Rafael Ibarrola"
    )
    expected[str(proposed.audit_id)] = of_the_proposal
    waiting = [
        item for item in items_of(queue(client), "proposal") if item["title"] == COMMAND
    ]
    set_company(company.id)
    assert [item["thing"] for item in waiting] == [of_the_proposal]
    approved = run_command(
        "approve_proposal",
        {"proposal_id": proposed.result["proposal_id"]},
        world.admin,
    )
    assert approved.outcome == "executed", approved

    # An entry of `assign_staff` names the person by the label of today,
    # which the same reader of the staff gives: the manager's name.
    assigned = run_command(
        "assign_staff",
        {
            "association_id": str(world.association_id),
            "staff_user_id": str(manager),
            "assigned": True,
        },
        world.admin,
    )
    assert assigned.outcome == "executed", assigned

    entries = holds_what_is_expected()
    assert entries[str(not_valid.audit_id)]["thing"] is None
    assert entries[str(assigned.audit_id)]["thing"] == thing(
        "named", name="Priya Venkat"
    )
    # The approval's own entry holds the stored command's name with the
    # thing.
    assert entries[str(approved.audit_id)]["command_name"] == "approve_proposal"
    assert entries[str(approved.audit_id)]["thing"] == {
        **of_the_proposal,
        "command_name": COMMAND,
    }
    # The entry the approval wrote for the stored command has no key, and
    # names the person and the name from its payload.
    of_the_stored = [
        entry
        for entry in entries.values()
        if entry["command_name"] == COMMAND
        and entry["proposal_id"] == proposed.result["proposal_id"]
        and entry["outcome"] == "executed"
    ]
    assert [entry["thing"] for entry in of_the_stored] == [of_the_proposal]

    # Every other thing holds `name_set` as null: the fixture's entries of
    # every other command, and the items of Work.
    others = [
        entry["thing"]
        for entry in entries.values()
        if entry["thing"] is not None
        and entry["command_name"] != COMMAND
        and entry["thing"]["command_name"] != COMMAND
    ]
    assert len({named["kind"] for named in others}) > 5
    assert all("name_set" in named for named in others)
    assert {named["name_set"] for named in others} == {None}
    on_work = [
        item["thing"]
        for kind in queue(client)["kinds"]
        for item in kind["items"]
        if item["thing"] is not None
    ]
    assert on_work and {named["name_set"] for named in on_work} == {None}

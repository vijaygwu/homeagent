"""A staff member's name: the two columns in the database itself, the
command that sets, changes and removes a name, who may, what a payload and
the handler refuse, the company's fence, and the reading of the staff
(N1-1, N1-3, N1-4, N1-5, N1-7 and, for `GET /api/staff`, N1-26 of
docs/specs/n1-names-and-records.md).

The fixture gives nobody a name: a test that needs one sets it, by the
command or, where the database's own rules are tried, by raw SQL as the
app role. Every test here is rolled back, and every name is made up.

This file is written in ASCII alone: a character it needs is written as an
escape.
"""

import re
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext

from accounts.api import staff_members
from accounts.commands import set_staff_name
from accounts.commands.set_staff_name import EVERY_ROLE, SetStaffName
from accounts.models import StaffUser
from accounts.names import ACTOR_WORDS, RUNNER_AGENT_NAMES, fold_name
from accounts.tests.test_names import class_of_the_migration, full_width
from actions.actor import Actor, CommandContext
from actions.execute import CommandOutcome, autonomy_level
from actions.models import Agent, Proposal
from actions.registry import CONTROL_COMMANDS, CommandDenied, get_command
from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    build_world,
    post_command,
    table_counts,
    table_rows,
)
from audit import api as audit_api
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, add_staff, run_command, staff_actor
from ledger.tests.books import run_sql
from tenancy.context import set_company

COMMAND = "set_staff_name"
STAFF = "/api/staff"
SERVER = Path(__file__).resolve().parents[2]
NAME = "Dana Whitcombe"
FOLDED = "dana whitcombe"

NAME_CHECK = "staff_user_name_check"
FOLDED_CHECK = "staff_user_name_folded_check"
NAME_UNIQUE = "staff_user_company_name_folded_uniq"

# The characters this file needs, each written as an escape.
DELETE = "\u007f"
NO_BREAK_SPACE = "\u00a0"
E_ACUTE = "\u00e9"
ZERO_WIDTH_SPACE = "\u200b"
VARIATION_SELECTOR = "\ufe0f"

# The characters N1-1 names, beside those the class lists alone and the
# two ends of each of its ranges.
NAMED_IN_THE_CRITERION = (
    0x0009,
    0x00AD,
    0x1680,
    0x200B,
    0x202E,
    0xFE0F,
    0xFEFF,
    0xE000,
    0x16FE4,
    0xE0001,
)


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


def stored(staff_id: UUID) -> tuple[str | None, str | None]:
    """The name and the folded name a staff member's row holds, read by
    raw SQL inside the fence that is set."""
    ((name, folded),) = run_sql(
        "SELECT name, name_folded FROM staff_user WHERE id = %s", [staff_id]
    )
    return name, folded


def set_raw(staff_id: UUID, name: str | None, folded: str | None) -> None:
    """Write a name around the command, as the app role, inside the fence
    that is set."""
    rows = run_sql(
        "UPDATE staff_user SET name = %s, name_folded = %s WHERE id = %s RETURNING id",
        [name, folded, staff_id],
    )
    assert len(rows) == 1


def constraint_of(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def raw_refused(
    constraint: str, staff_id: UUID, name: str | None, folded: str | None
) -> None:
    """The database refuses the two values by the constraint with that
    name, and the transaction stays usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        set_raw(staff_id, name, folded)
    assert constraint_of(error.value) == constraint, (constraint, ascii(name), folded)


def raw_name_refused(constraint: str, staff_id: UUID, name: str) -> None:
    """The database refuses a name written with the folded column set to
    what `fold_name` gives it."""
    raw_refused(constraint, staff_id, name, fold_name(name))


def other_rules_hold(name: str) -> bool:
    """Whether a name passes every rule of the check on `name` but the
    class of characters, asked of the database itself."""
    ((holds,),) = run_sql(
        "SELECT char_length(%s) BETWEEN 1 AND 100 AND %s IS NFKC NORMALIZED "
        "AND %s = btrim(%s) AND position('  ' in %s) = 0 "
        "AND position('@' in %s) = 0",
        [name] * 6,
    )
    return bool(holds)


def name_someone(
    actor: Actor, staff_id: UUID, name: str | None, key: str | None = None
) -> CommandOutcome:
    """A call of the command, through the action layer."""
    payload = {"staff_user_id": str(staff_id), "name": name}
    return run_command(COMMAND, payload, actor, key)


def ended(outcome: CommandOutcome) -> tuple[str, str | None]:
    return outcome.outcome, outcome.error_code


def row_of(staff_id: UUID) -> dict[str, Any]:
    """Every column of a staff member's row."""
    return dict(StaffUser.objects.filter(pk=staff_id).values().get())


# --- N1-1 ------------------------------------------------------------------------


@pytest.mark.django_db
def test_what_the_database_holds_of_a_name(two_companies: TwoCompanies) -> None:
    """protects=N1-1 and name rule 6: the database itself holds what a
    constraint can of a name, for every role and for a row written around
    the command: its form, the characters that are never stored, the fourteen
    words on the folded column and one holder of a folded name in a
    company;
    fails_when=a staff member made by `create_staff` has a name or a folded
    name; the database takes an empty name, one of 101 characters, one with
    a space at an end or two together, one that holds `@`, one that is not
    in NFKC, one that holds a character the class lists alone, an end of
    one of its ranges or one of the ten characters the criterion names, a
    name that folds to one of the fourteen words, a name with no folded name
    or a folded name with no name, a folded name that is one of those words
    under a name that is not, or a second staff member of one company under
    a folded name another holds, in another case too; refuses one of them
    by another constraint than its own; reads a character of the class
    otherwise than the migration's text names it, tried for every character
    of Unicode but the surrogates; refuses one name for a person of each of
    two companies, a name of 100 characters, or a name with an accent, a
    hyphen and an apostrophe; or leaves a refused value in the row;
    no_claim=rows written by raw SQL as the app role, inside the company's
    fence, with the folded column as `fold_name` gives it but where the
    case says otherwise. That the folded column is the fold of the name,
    and the clash with an agent's name, are the command's alone to hold.
    """
    a, b = two_companies.a, two_companies.b
    set_company(a.id)
    first, _ = add_staff(a.id, "manager")
    second, _ = add_staff(a.id, "accountant")
    # Made by `create_staff`, and by the company's bootstrap: no name.
    for staff_id in (first, second, a.admin_id):
        assert stored(staff_id) == (None, None)

    # --- The form of a name -------------------------------------------------
    for name in (
        "",
        "n" * 101,
        " " + NAME,
        NAME + " ",
        "Dana  Whitcombe",
        "Dana@Whitcombe",
        "dana@example.com",
        # Not in NFKC: a no-break space, and full-width letters.
        "Dana" + NO_BREAK_SPACE + "Whitcombe",
        full_width(NAME),
        full_width("system"),
    ):
        raw_name_refused(NAME_CHECK, first, name)

    # --- The class of characters ---------------------------------------------
    ranges = class_of_the_migration()
    tried = sorted(
        {number for low, high in ranges for number in (low, high)}
        | set(NAMED_IN_THE_CRITERION)
    )
    in_class = {number for low, high in ranges for number in range(low, high + 1)}
    assert set(tried) <= in_class
    for number in tried:
        name = "Dana" + chr(number) + "Whitcombe"
        # Every other rule of the check holds for this name: the class
        # alone refuses it.
        assert other_rules_hold(name), hex(number)
        raw_name_refused(NAME_CHECK, first, name)
    # The same name with a letter in that place is stored.
    assert other_rules_hold("DanaxWhitcombe")

    # The database reads the class as the migration's text names it:
    # every character of the class matches it and no other does, tried for
    # every character a text of the database can hold.
    text = (SERVER / "accounts" / "migrations" / "0003_staff_name.py").read_text(
        encoding="ascii"
    )
    (pattern,) = re.findall(r"name !~ '(\[[^\]']*\])'", text)
    otherwise = run_sql(
        "SELECT n FROM generate_series(1, 1114111) AS n "
        "WHERE n NOT BETWEEN 55296 AND 57343 "
        "AND (chr(n) ~ %s) IS DISTINCT FROM EXISTS ("
        "SELECT 1 FROM unnest(%s::int[], %s::int[]) AS r(low, high) "
        "WHERE n BETWEEN r.low AND r.high)",
        [pattern, [low for low, _ in ranges], [high for _, high in ranges]],
    )
    assert otherwise == []

    # --- The fourteen words, on the folded column -------------------------------
    for name in (
        "System",
        "the system",
        "An Agent",
        "STAFF",
        "A staff member",
        "Invoice agent",
        *ACTOR_WORDS,
        *RUNNER_AGENT_NAMES,
    ):
        raw_name_refused(FOLDED_CHECK, first, name)
    kept_words = [*ACTOR_WORDS, *(fold_name(name) for name in RUNNER_AGENT_NAMES)]
    assert len(kept_words) == 14
    for word in kept_words:
        # One of the fourteen words under a name that is not.
        raw_refused(FOLDED_CHECK, first, NAME, word)
    # The folded name stands exactly where a name does, and is not empty.
    raw_refused(FOLDED_CHECK, first, NAME, None)
    raw_refused(FOLDED_CHECK, first, None, FOLDED)
    raw_refused(FOLDED_CHECK, first, NAME, "")
    assert stored(first) == (None, None)

    # --- One holder of a folded name in a company -----------------------------
    set_raw(first, NAME, FOLDED)
    assert stored(first) == (NAME, FOLDED)
    raw_refused(NAME_UNIQUE, second, NAME, FOLDED)
    # In another case the name is not the same text, and its fold is.
    raw_refused(NAME_UNIQUE, second, NAME.upper(), FOLDED)
    raw_refused(NAME_UNIQUE, a.admin_id, NAME.lower(), FOLDED)
    assert stored(second) == (None, None)
    # Two companies may each hold a person of one name.
    set_company(b.id)
    set_raw(b.admin_id, NAME, FOLDED)
    assert stored(b.admin_id) == (NAME, FOLDED)
    set_company(a.id)
    assert stored(first) == (NAME, FOLDED)

    # --- What is stored --------------------------------------------------------
    longest = "n" * 100
    set_raw(second, longest, longest)
    assert stored(second) == (longest, longest)
    accented = "Ren" + E_ACUTE + "e D'Arcy-O'Neil"
    set_raw(second, accented, fold_name(accented))
    assert stored(second) == (accented, fold_name(accented))
    # And a name is taken away: both null.
    set_raw(second, None, None)
    assert stored(second) == (None, None)


# --- N1-3 ------------------------------------------------------------------------


def _changed_tables(before: dict[str, list[tuple[Any, ...]]]) -> set[str]:
    after = table_rows()
    assert set(after) == set(before)
    return {table for table in before if after[table] != before[table]}


@pytest.mark.django_db
def test_the_command_sets_changes_and_removes_a_name(world: World) -> None:
    """protects=N1-3 and design rule 1: a name is set, changed and removed
    by one command, which writes both columns together and one audit
    entry, and nothing writes a name around it;
    fails_when=a call by the admin ends anything but `executed`; the row
    does not hold the name and its fold after it, as when the handler sets
    the name and leaves the folded column as it was; a second name does not
    replace both; `name` null is refused or leaves one of the two; a call
    that matches what is stored is refused or changes the row; a name
    given with a space before and after and two between its words is
    stored, answered or written to the log in another form than its one;
    a call writes more or fewer than one audit entry, an entry that holds
    another payload than the staff member's id and the shaped name, or a
    row of any other table; the same call under the same key is carried
    out again or writes a row; or a file of the server outside the tests
    and the migration, other than the model and the command's module,
    names the folded column;
    no_claim=calls one after another, in process, as the admin, for the
    world's manager; the sources are read as text.
    """
    admin = world.admin
    target = world.staff_ids["manager"]
    target_id = str(target)
    set_company(world.company.id)
    assert stored(target) == (None, None)
    untouched = row_of(target)

    def call(name: str | None, key: str | None = None) -> CommandOutcome:
        """One call, which must be carried out, write one audit entry with
        the shaped payload and one stored result, and change no row of
        another table and no other column of the staff member's row."""
        rows = table_rows()
        counts = table_counts()
        others = list(StaffUser.objects.exclude(pk=target).order_by("id").values())
        outcome = name_someone(admin, target, name, key)
        assert outcome.outcome == "executed", outcome
        assert not outcome.replayed
        # One audit entry and one stored result, and no row of another
        # table or of another staff member.
        assert _changed_tables(rows) <= {"staff_user", "audit_entry", "command_result"}
        after = table_counts()
        assert after.pop("audit_entry") == counts.pop("audit_entry") + 1
        assert after.pop("command_result") == counts.pop("command_result") + 1
        assert after == counts
        assert others == list(
            StaffUser.objects.exclude(pk=target).order_by("id").values()
        )
        entry = audit_entry_of(outcome)
        assert (entry.command_name, entry.outcome) == (COMMAND, "executed")
        assert (entry.actor_type, entry.actor_id) == ("staff", world.staff_ids["admin"])
        assert entry.association_id is None and entry.proposal_id is None
        assert entry.payload == {
            "staff_user_id": target_id,
            "name": outcome.result and outcome.result["name"],
        }
        now = row_of(target)
        assert {column for column in now if now[column] != untouched[column]} <= {
            "name",
            "name_folded",
        }
        return outcome

    # A name for a person with none: the row holds it and its fold.
    first = call(NAME)
    assert first.result == {"staff_user_id": target_id, "name": NAME}
    assert stored(target) == (NAME, FOLDED)
    # A second name replaces both.
    second = call("Dana W. Okafor")
    assert second.result == {"staff_user_id": target_id, "name": "Dana W. Okafor"}
    assert stored(target) == ("Dana W. Okafor", "dana w. okafor")
    # Null removes both.
    removed = call(None)
    assert removed.result == {"staff_user_id": target_id, "name": None}
    assert audit_entry_of(removed).payload == {"staff_user_id": target_id, "name": None}
    assert stored(target) == (None, None)
    # A call that matches what is stored is carried out and changes
    # nothing: a removal where there is no name, and the name again.
    assert call(None).result == {"staff_user_id": target_id, "name": None}
    assert row_of(target) == untouched
    call(NAME)
    held = row_of(target)
    assert call(NAME).result == {"staff_user_id": target_id, "name": NAME}
    assert row_of(target) == held

    # A space before and after and two between the words: stored, answered
    # and written to the log in the one form.
    call(None)
    typed = " Tomas  Villaseca "
    shaped = call(typed)
    assert shaped.result == {"staff_user_id": target_id, "name": "Tomas Villaseca"}
    assert stored(target) == ("Tomas Villaseca", "tomas villaseca")
    assert audit_entry_of(shaped).payload == {
        "staff_user_id": target_id,
        "name": "Tomas Villaseca",
    }

    # The same call under the same key is a replay and writes nothing; so
    # is the same name typed with other spaces, since the payload that is
    # hashed holds the name in its one form.
    key = uuid4().hex
    once = call("Morgan Ellery", key)
    rows = table_rows()
    for again in ("Morgan Ellery", "  Morgan   Ellery"):
        replay = name_someone(admin, target, again, key)
        assert replay.replayed
        assert (replay.outcome, replay.result, replay.audit_id) == (
            "executed",
            once.result,
            once.audit_id,
        )
        assert table_rows() == rows

    # Only the command's module sets the folded column: the model names
    # the field, and no other file of the server outside the tests and the
    # migration names it.
    naming = sorted(
        str(path.relative_to(SERVER))
        for path in SERVER.rglob("*.py")
        if "tests" not in path.parts
        and "migrations" not in path.parts
        and path.name != "conftest.py"
        and "name_folded" in path.read_text(encoding="utf-8")
    )
    assert naming == ["accounts/commands/set_staff_name.py", "accounts/models.py"]
    command_text = (SERVER / "accounts" / "commands" / "set_staff_name.py").read_text()
    assert command_text.count("name_folded=") == 2


# --- N1-4 ------------------------------------------------------------------------


@pytest.mark.django_db
def test_who_may_set_a_name(world: World) -> None:
    """protects=N1-4 and design rule 2: an admin names anyone of the
    company, each person themself whatever the role, and an agent nobody:
    it may propose a name and no more, whatever level is set, and the
    person who approves is held to the same check as a caller;
    fails_when=the admin is refused for a member of one of the four roles;
    a manager, an accountant or a read-only member is refused their own
    name, as when `read_only` is left out of the command's roles; one of
    those three names another person, or a name changes when they try; a
    staff member who is not active is carried out; the system actor is
    refused; `agent_may_execute` is true, the command moves money or is a
    control command; an agent's call is carried out at any level or
    changes a name; `auto` can be set for the command; the admin's
    approval of an agent's proposal does not set the name; a manager's
    approval of a proposal that names another person is carried out, sets
    the name, or leaves the proposal anything but pending; or the handler
    carries out an agent's call that reached it;
    no_claim=one agent; the stored row of `auto` is written by raw SQL,
    around `set_autonomy_level`; the handler is called by itself once, for
    the agent that the action layer never lets through.
    """
    registered = get_command(COMMAND)
    assert registered is SetStaffName
    assert registered.permission_roles == EVERY_ROLE == frozenset(ROLES)
    assert registered.agent_may_execute is False
    assert registered.moves_money is False
    assert COMMAND not in CONTROL_COMMANDS
    ids = world.staff_ids
    names = {
        "admin": "Morgan Ellery",
        "manager": "Dana Whitcombe",
        "accountant": "Rafael Ibarrola",
        "read_only": "Tessa Lindgren",
    }

    # The admin, for a member of each of the four roles.
    for role in ROLES:
        outcome = name_someone(world.admin, ids[role], names[role])
        assert outcome.outcome == "executed", (role, outcome)
        assert stored(ids[role]) == (names[role], fold_name(names[role]))
    # Each of the other three, for themself.
    own = {
        "manager": "Priya Venkat",
        "accountant": "Mei-Ling Zhao",
        "read_only": "Owen Halvorsen",
    }
    for role, name in own.items():
        outcome = name_someone(world.actors[role], ids[role], name)
        assert outcome.outcome == "executed", (role, outcome)
        assert stored(ids[role]) == (name, fold_name(name))
        # And they take their own name away.
        assert name_someone(world.actors[role], ids[role], None).outcome == "executed"
        assert stored(ids[role]) == (None, None)
        assert name_someone(world.actors[role], ids[role], name).outcome == "executed"
    # Each of those three, naming another person: denied, and no name
    # changes.
    before = {role: stored(ids[role]) for role in ROLES}
    for role in own:
        for other in ROLES:
            if other == role:
                continue
            for tried in ("Grace Okonkwo", None):
                denied = name_someone(world.actors[role], ids[other], tried)
                assert ended(denied) == ("denied_permission", "forbidden"), (
                    role,
                    other,
                )
    assert {role: stored(ids[role]) for role in ROLES} == before

    # A staff member who is not active is denied, their own name too.
    StaffUser.objects.filter(pk=ids["accountant"]).update(is_active=False)
    inactive = name_someone(world.actors["accountant"], ids["accountant"], "Any Name")
    assert ended(inactive) == ("denied_permission", "forbidden")
    StaffUser.objects.filter(pk=ids["accountant"]).update(is_active=True)
    assert {role: stored(ids[role]) for role in ROLES} == before

    # The system actor, for anyone.
    system = Actor.system(world.company.id)
    for role in ROLES:
        assert name_someone(system, ids[role], names[role]).outcome == "executed"
        assert stored(ids[role]) == (names[role], fold_name(names[role]))
    before = {role: stored(ids[role]) for role in ROLES}

    # An agent: proposed at the default level, and no name changes.
    assert not Proposal.objects.filter(command_name=COMMAND).exists()
    for_manager = name_someone(world.agent, ids["manager"], "Grace Okonkwo")
    assert for_manager.outcome == "proposed" and for_manager.result is not None
    for_reader = name_someone(world.agent, ids["read_only"], "Tomas Villaseca")
    assert for_reader.outcome == "proposed" and for_reader.result is not None
    assert {role: stored(ids[role]) for role in ROLES} == before
    # `auto` cannot be set for the command.
    not_allowed = run_command(
        "set_autonomy_level", {"command_name": COMMAND, "level": "auto"}, world.admin
    )
    assert (not_allowed.outcome, not_allowed.error_code, not_allowed.detail) == (
        "rejected_invalid",
        "validation_error",
        "payload: level_not_allowed",
    )
    # With a row of `auto` written around that command, the agent's call
    # still ends `proposed`.
    run_sql(
        "INSERT INTO autonomy_setting (company_id, association_id, command_name, "
        "level) VALUES (%s, NULL, %s, 'auto')",
        [world.company.id, COMMAND],
    )
    assert autonomy_level(None, COMMAND) == "auto"
    at_auto = name_someone(world.agent, ids["accountant"], "Owen Halvorsen")
    assert at_auto.outcome == "proposed"
    assert {role: stored(ids[role]) for role in ROLES} == before
    # A call of an agent that reached the handler all the same is denied.
    with pytest.raises(CommandDenied):
        SetStaffName.handle(
            SetStaffName.Payload.model_validate(
                {"staff_user_id": str(ids["manager"]), "name": "Grace Okonkwo"}
            ),
            CommandContext(
                actor=world.agent, company_id=world.company.id, request_id=uuid4()
            ),
        )

    # A manager approves the proposal that names another person: the
    # approval is denied, the proposal stays pending and no name changes.
    by_manager = run_command(
        "approve_proposal",
        {"proposal_id": for_reader.result["proposal_id"]},
        world.actors["manager"],
    )
    assert ended(by_manager) == ("denied_permission", "forbidden")
    assert Proposal.objects.get(pk=for_reader.result["proposal_id"]).status == "pending"
    assert {role: stored(ids[role]) for role in ROLES} == before
    # The admin approves the first proposal: the name is set.
    approved = run_command(
        "approve_proposal",
        {"proposal_id": for_manager.result["proposal_id"]},
        world.admin,
    )
    assert approved.outcome == "executed", approved
    assert Proposal.objects.get(pk=for_manager.result["proposal_id"]).status == (
        "approved"
    )
    assert stored(ids["manager"]) == ("Grace Okonkwo", "grace okonkwo")
    # A manager approves a proposal that names the manager: carried out,
    # since a person may name themself.
    for_self = name_someone(world.agent, ids["manager"], "Priya Venkat")
    assert for_self.outcome == "proposed" and for_self.result is not None
    own_approval = run_command(
        "approve_proposal",
        {"proposal_id": for_self.result["proposal_id"]},
        world.actors["manager"],
    )
    assert own_approval.outcome == "executed", own_approval
    assert stored(ids["manager"]) == ("Priya Venkat", "priya venkat")


# --- N1-5 ------------------------------------------------------------------------


@pytest.mark.django_db
def test_payload_rules_and_the_handlers_codes(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=N1-5: a text that cannot be a name is refused when the
    payload is validated, with the field and the rule's name and no value,
    and a name that reads as another actor is refused by the handler under
    a code of its own, which the page words;
    fails_when=an empty name, one of spaces alone, one of 101 characters,
    one that holds `@`, U+007F, U+200B or U+FE0F, a payload with no `name`
    or a field that is not the command's ends anything but
    `validation_error`, with another detail than the field and the rule's
    type, with a value in it, or stores anything but its one audit entry;
    a name with a tab or a line break inside it is refused or stored with
    anything but one space there; the name another staff member holds, the
    name of an agent of the company, a runner's name whose agent the
    company does not hold, or a word of `ACTOR_WORDS` is carried out, ends
    with another code than its own, or changes a name; a person's own name
    sent again in another case is refused; with the handler's check put
    aside a clash of two staff members is carried out or changes a name;
    or over HTTP the first group answers anything but 422 and a code of
    the handler anything but 409;
    no_claim=in process and over HTTP as the admin; the clash that the
    index parts is shown in one transaction, with the handler's own check
    replaced in the test, and not by two connections.
    """
    company = world.company
    admin = world.admin
    client = world.client("admin")
    set_company(company.id)
    manager, accountant = world.staff_ids["manager"], world.staff_ids["accountant"]
    target = str(accountant)

    # --- What the payload refuses --------------------------------------------
    not_valid: list[tuple[dict[str, Any], str]] = [
        ({"staff_user_id": target, "name": ""}, "payload.name: name_empty"),
        ({"staff_user_id": target, "name": "   "}, "payload.name: name_empty"),
        ({"staff_user_id": target, "name": "n" * 101}, "payload.name: name_too_long"),
        (
            {"staff_user_id": target, "name": "Dana@Whitcombe"},
            "payload.name: name_has_at",
        ),
        *(
            (
                {"staff_user_id": target, "name": "Dana" + character + "Whitcombe"},
                "payload.name: name_not_drawn",
            )
            for character in (DELETE, ZERO_WIDTH_SPACE, VARIATION_SELECTOR)
        ),
        ({"staff_user_id": target}, "payload.name: missing"),
        (
            {"staff_user_id": target, "name": "Dana", "role": "admin"},
            "payload.role: extra_forbidden",
        ),
    ]
    for payload, detail in not_valid:
        counts = table_counts()
        outcome = run_command(COMMAND, payload, admin)
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "rejected_invalid",
            "validation_error",
            detail,
        ), ascii(payload)
        # Nothing but the one audit entry is stored.
        after = table_counts()
        assert after.pop("audit_entry") == counts.pop("audit_entry") + 1
        assert after == counts
        assert stored(accountant) == (None, None)
        # Over HTTP the same call answers 422 with the same detail, which
        # holds no value.
        response = post_command(client, COMMAND, payload)
        set_company(company.id)
        assert response.status_code == 422, response.content
        body = response.json()
        assert (body["outcome"], body["error_code"], body["detail"]) == (
            "rejected_invalid",
            "validation_error",
            detail,
        )
        typed = str(payload.get("name", "")).strip()
        if typed:
            assert typed not in body["detail"] and typed not in str(outcome.detail)
        assert stored(accountant) == (None, None)

    # --- A tab or a line break inside a name is one space ---------------------
    for typed in ("Rafael\tIbarrola", "Rafael\nIbarrola", "Rafael \r\n Ibarrola"):
        outcome = name_someone(admin, accountant, typed)
        assert outcome.outcome == "executed", ascii(typed)
        assert outcome.result == {"staff_user_id": target, "name": "Rafael Ibarrola"}
        assert stored(accountant) == ("Rafael Ibarrola", "rafael ibarrola")
    assert name_someone(admin, accountant, None).outcome == "executed"

    # --- The handler's four codes ----------------------------------------------
    assert name_someone(admin, manager, NAME).outcome == "executed"
    agent_name = Agent.objects.get(pk=company.agent_id).name
    assert agent_name == "Alder Agent"
    # The company holds none of the five runners' agents.
    assert not Agent.objects.filter(name__in=RUNNER_AGENT_NAMES).exists()
    refused_names: list[tuple[str, str]] = [
        (NAME, "name_taken"),
        (NAME.lower(), "name_taken"),
        (agent_name, "name_of_agent"),
        ("Invoice agent", "name_kept_for_agent"),
        *((word, "name_reserved") for word in ACTOR_WORDS),
    ]
    for name, code in refused_names:
        outcome = name_someone(admin, accountant, name)
        assert (outcome.outcome, outcome.error_code, outcome.detail) == (
            "rejected_invalid",
            code,
            code,
        ), name
        response = post_command(
            client, COMMAND, {"staff_user_id": target, "name": name}
        )
        set_company(company.id)
        assert response.status_code == 409, (name, response.content)
        assert response.json()["error_code"] == code, name
        # No name changes.
        assert stored(accountant) == (None, None)
        assert stored(manager) == (NAME, FOLDED)

    # A person's own name sent again, in another case, is not another's.
    for again in (NAME.upper(), NAME):
        outcome = name_someone(admin, manager, again)
        assert outcome.outcome == "executed", again
        assert stored(manager) == (again, FOLDED)
    own = name_someone(world.actors["manager"], manager, NAME.lower())
    assert own.outcome == "executed"
    assert stored(manager) == (NAME.lower(), FOLDED)

    # With the handler's own check put aside, the index parts two staff
    # members of one folded name: the call ends `duplicate`, and no name
    # changes.
    monkeypatch.setattr(
        set_staff_name, "held_by_another", lambda folded, staff_user_id: False
    )
    for name in (NAME, NAME.upper()):
        clash = name_someone(admin, accountant, name)
        assert (clash.outcome, clash.error_code) == ("rejected_invalid", "duplicate")
        assert stored(accountant) == (None, None)
        assert stored(manager) == (NAME.lower(), FOLDED)
    response = post_command(client, COMMAND, {"staff_user_id": target, "name": NAME})
    set_company(company.id)
    assert response.status_code == 409, response.content
    assert response.json()["error_code"] == "duplicate"
    assert stored(accountant) == (None, None)


# --- N1-7 ------------------------------------------------------------------------


def _staff_ids_by_raw_sql() -> set[str]:
    """The staff who can sign in, inside the fence that is set."""
    return {
        str(staff_id)
        for (staff_id,) in run_sql("SELECT id FROM staff_user WHERE is_active")
    }


@pytest.mark.django_db
def test_a_name_stays_in_its_company(two_companies: TwoCompanies) -> None:
    """protects=N1-7 and work rule 7: a name is set, compared and listed
    inside one company's fence;
    fails_when=the admin of company A names a staff member of company B
    and the call ends anything but `not_found`, as when the staff member is
    left out of the command's references, or a row of B changes; a name
    held in B, or the name of an agent of B, is refused in A; or
    `GET /api/staff` of one company lists a staff member of the other, or
    not exactly the staff the fenced table holds;
    no_claim=two companies, each with the fixture's admin and three staff
    members more in A; the staff are read by raw SQL as the app role.
    """
    a, b = two_companies.a, two_companies.b
    world = build_world(a)
    set_company(b.id)
    b_manager, b_manager_email = add_staff(b.id, "manager")
    b_admin = staff_actor(b.admin_id)
    assert name_someone(b_admin, b_manager, "Rowan Castellane").outcome == "executed"
    b_agent = Agent.objects.get(pk=b.agent_id).name
    assert b_agent == "Birch Agent"
    b_rows = table_rows()

    # The admin of A names a staff member of B: not found, in process and
    # over HTTP, and no row of B changes.
    set_company(a.id)
    for staff_id in (b.admin_id, b_manager, uuid4()):
        outcome = name_someone(world.admin, staff_id, "Grace Okonkwo")
        assert ended(outcome) == ("rejected_invalid", "not_found")
        removal = name_someone(world.admin, staff_id, None)
        assert ended(removal) == ("rejected_invalid", "not_found")
    response = post_command(
        world.client("admin"),
        COMMAND,
        {"staff_user_id": str(b_manager), "name": "Grace Okonkwo"},
    )
    assert response.status_code == 404, response.content
    set_company(b.id)
    assert table_rows() == b_rows
    assert stored(b_manager) == ("Rowan Castellane", "rowan castellane")

    # A name held in B is free in A, and so is the name of an agent of B.
    set_company(a.id)
    ids = world.staff_ids
    assert name_someone(world.admin, ids["manager"], "Rowan Castellane").outcome == (
        "executed"
    )
    assert name_someone(world.admin, ids["accountant"], b_agent).outcome == "executed"
    assert stored(ids["manager"]) == ("Rowan Castellane", "rowan castellane")
    assert stored(ids["accountant"]) == (b_agent, fold_name(b_agent))
    # And B's own agent's name is refused in B.
    set_company(b.id)
    assert ended(name_someone(b_admin, b.admin_id, b_agent)) == (
        "rejected_invalid",
        "name_of_agent",
    )

    # Each company's reading lists its own staff alone.
    set_company(a.id)
    in_a = _staff_ids_by_raw_sql()
    set_company(b.id)
    in_b = _staff_ids_by_raw_sql()
    assert in_a == {str(staff_id) for staff_id in ids.values()}
    assert in_b == {str(b.admin_id), str(b_manager)}
    listed_a = world.client("read_only").get(STAFF)
    client_b = ApiClient()
    assert client_b.login(b_manager_email).status_code == 200
    listed_b = client_b.get(STAFF)
    assert listed_a.status_code == 200 and listed_b.status_code == 200
    assert {item["id"] for item in listed_a.json()["items"]} == in_a
    assert {item["id"] for item in listed_b.json()["items"]} == in_b
    # One name, two people, each in their own company's list.
    of_a = [i for i in listed_a.json()["items"] if i["name"] == "Rowan Castellane"]
    of_b = [i for i in listed_b.json()["items"] if i["name"] == "Rowan Castellane"]
    assert [item["id"] for item in of_a] == [str(ids["manager"])]
    assert [item["id"] for item in of_b] == [str(b_manager)]


# --- The reading of the staff (part 4, and N1-26) -------------------------------------


@pytest.mark.django_db
def test_the_staffs_reading_lists_who_can_sign_in(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=part 4 of the spec and name rule 2: the Staff page is sent
    the people who can sign in, each with the email, the name, the label
    the one rule gives and the role, in the order of the labels;
    fails_when=an item holds other names than `id`, `email`, `name`,
    `label` and `role`; a person with a name is not labelled by it or one
    with none not by the email; the list is not in the order of the labels
    in lower case and then of the emails; a staff member who cannot sign
    in is listed; the label is worked out anywhere but in `staff_label`,
    reached through its module when the reading is asked; or sign-in and
    `GET /api/me` do not send the signed-in person's name and label;
    no_claim=four staff members of one company; that no statement puts the
    rows in order by a name is held with the statements, by the test of
    N1-14.
    """
    ids, emails = world.staff_ids, world.emails
    # A name in capitals and one in small letters, so that the order is of
    # the labels in lower case.
    assert name_someone(world.admin, ids["manager"], "Zed Quillfeather").outcome == (
        "executed"
    )
    assert name_someone(world.admin, ids["accountant"], "aaron Pikeworth").outcome == (
        "executed"
    )
    expected: list[dict[str, Any]] = sorted(
        [
            {
                "id": str(ids["admin"]),
                "email": emails["admin"],
                "name": None,
                "label": emails["admin"],
                "role": "admin",
            },
            {
                "id": str(ids["manager"]),
                "email": emails["manager"],
                "name": "Zed Quillfeather",
                "label": "Zed Quillfeather",
                "role": "manager",
            },
            {
                "id": str(ids["accountant"]),
                "email": emails["accountant"],
                "name": "aaron Pikeworth",
                "label": "aaron Pikeworth",
                "role": "accountant",
            },
            {
                "id": str(ids["read_only"]),
                "email": emails["read_only"],
                "name": None,
                "label": emails["read_only"],
                "role": "read_only",
            },
        ],
        key=lambda item: (str(item["label"]).lower(), item["email"]),
    )
    labels = [item["label"] for item in expected]
    assert labels[0] == "aaron Pikeworth" and labels[-1] == "Zed Quillfeather"
    # In the order of the stored texts the capital would come first.
    assert sorted(labels) != labels
    client = world.client("read_only")
    response = client.get(STAFF)
    assert response.status_code == 200
    assert response.json() == {"items": expected}

    # The signed-in person: the name and the label beside the email.
    as_manager = ApiClient()
    signed_in = as_manager.login(emails["manager"])
    assert signed_in.status_code == 200
    for body in (signed_in.json(), as_manager.get("/api/me").json()):
        assert (body["email"], body["name"], body["label"]) == (
            emails["manager"],
            "Zed Quillfeather",
            "Zed Quillfeather",
        )
    me = client.get("/api/me").json()
    assert (me["email"], me["name"], me["label"]) == (
        emails["read_only"],
        None,
        emails["read_only"],
    )

    # A staff member who cannot sign in is not listed.
    set_company(world.company.id)
    StaffUser.objects.filter(pk=ids["accountant"]).update(is_active=False)
    listed = client.get(STAFF).json()["items"]
    assert [item["id"] for item in listed] == [
        item["id"] for item in expected if item["id"] != str(ids["accountant"])
    ]
    set_company(world.company.id)
    StaffUser.objects.filter(pk=ids["accountant"]).update(is_active=True)

    # The label is the one rule's, reached when the reading is asked: with
    # another function in its place every label is that function's, the
    # signed-in person's too, and the order is of the emails.
    monkeypatch.setattr(audit_api, "staff_label", lambda name, email: "somebody")
    replaced = client.get(STAFF).json()["items"]
    assert {item["label"] for item in replaced} == {"somebody"}
    assert [item["email"] for item in replaced] == sorted(emails.values())
    assert client.get("/api/me").json()["label"] == "somebody"
    assert {item["name"] for item in replaced} == {
        None,
        "Zed Quillfeather",
        "aaron Pikeworth",
    }


@pytest.mark.django_db
def test_the_staffs_reading_reads(world: World) -> None:
    """protects=N1-26, work rule 1 and portal rule 2: `GET /api/staff`
    reads, for every staff member who is signed in and for nobody else;
    fails_when=it leaves a fenced table's rows or the audit entries
    otherwise than they were, runs a statement that changes a row other
    than the session's, takes a lock, reads `staff_user` with more than
    one statement of its own, answers anything but 401 with no session or
    anything but 200 to one of the four roles, or accepts a POST;
    no_claim=four staff members, two with a name; the statements are read
    as text; an owner's session is no staff session, which the portal's
    own tests hold for every staff endpoint.
    """
    ids = world.staff_ids
    assert name_someone(world.admin, ids["manager"], NAME).outcome == "executed"
    assert name_someone(world.admin, ids["admin"], "Morgan Ellery").outcome == (
        "executed"
    )
    clients = {role: world.client(role) for role in ROLES}
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    with CaptureQueriesContext(connection) as captured:
        for role in ROLES:
            response = clients[role].get(STAFF)
            assert response.status_code == 200, role
            assert len(response.json()["items"]) == len(ROLES)
    statements = [entry["sql"] for entry in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    assert not any("LOCK TABLE" in sql.upper() for sql in statements)
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries

    # The reading itself is one statement, which names `staff_user` and
    # puts its rows in no order.
    with CaptureQueriesContext(connection) as captured:
        members = staff_members()
    assert len(members) == len(ROLES)
    (statement,) = [entry["sql"] for entry in captured.captured_queries]
    assert '"staff_user"' in statement
    assert "ORDER BY" not in statement.upper()

    # No session: 401. And the address takes no POST, signed in or not.
    assert ApiClient().get(STAFF).status_code == 401
    assert clients["admin"].post(STAFF, {}).status_code == 405
    assert ApiClient().post(STAFF, {}).status_code in (401, 405)
    set_company(world.company.id)
    assert table_counts() == counts

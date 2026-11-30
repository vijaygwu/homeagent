"""A name in one form, and what it cannot be (N1-6 of
docs/specs/n1-names-and-records.md).

Four ways a name can read as another actor, and a look-alike of each: by
white space and by case, by a character that is not drawn, by a word a
page says of an actor, and by the name of an agent. Each is tried through
the command and then by raw SQL as the app role, around it. One look-alike
is carried out, and held here so that the limit is on record: a letter of
another script. The test is rolled back, and every name is made up.

This file is written in ASCII alone: a character it needs is written as an
escape.
"""

from uuid import UUID

import pytest

from accounts.names import ACTOR_WORDS, RUNNER_AGENT_NAMES, fold_name
from accounts.tests.test_names import full_width
from accounts.tests.test_staff_name import (
    FOLDED,
    FOLDED_CHECK,
    NAME,
    NAME_CHECK,
    NAME_UNIQUE,
    name_someone,
    raw_name_refused,
    set_raw,
    stored,
)
from actions.actor import Actor
from actions.models import Agent
from actions.tests.world import World, audit_entry_of, build_world
from agents import invoice
from audit import api as audit_api
from conftest import TwoCompanies, executed
from tenancy.context import set_company

# The characters this file needs, each written as an escape.
NO_BREAK_SPACE = "\u00a0"
SOFT_HYPHEN = "\u00ad"
CYRILLIC_A = "\u0430"
EM_SPACE = "\u2003"
ZERO_WIDTH_SPACE = "\u200b"
RIGHT_TO_LEFT_OVERRIDE = "\u202e"
WORD_JOINER = "\u2060"
VARIATION_SELECTOR = "\ufe0f"
ZERO_WIDTH_NO_BREAK_SPACE = "\ufeff"
KHITAN_FILLER = "\U00016fe4"

NOT_DRAWN = (
    ZERO_WIDTH_SPACE,
    WORD_JOINER,
    RIGHT_TO_LEFT_OVERRIDE,
    ZERO_WIDTH_NO_BREAK_SPACE,
    # Their look-alikes.
    SOFT_HYPHEN,
    VARIATION_SELECTOR,
    KHITAN_FILLER,
)
NOT_VALID = "validation_error"

# Each name, the code the command refuses it with, and the constraint the
# database refuses it by when it is written around the command with the
# folded column as `fold_name` gives it; None where only the command
# refuses it.
CASES: list[tuple[str, str, str | None]] = [
    # --- White space and case: the manager's own name ------------------------
    ("Dana  Whitcombe", "name_taken", NAME_CHECK),
    ("Dana" + NO_BREAK_SPACE + "Whitcombe", "name_taken", NAME_CHECK),
    ("Dana" + EM_SPACE + "Whitcombe", "name_taken", NAME_CHECK),
    ("DANA WHITCOMBE", "name_taken", NAME_UNIQUE),
    # --- A character that is not drawn ------------------------------------------
    *(
        (before + character + after, NOT_VALID, NAME_CHECK)
        for before, after in (("sys", "tem"), ("Dana", " Whitcombe"))
        for character in NOT_DRAWN
    ),
    # --- A word a page says of an actor ---------------------------------------
    *(
        (word, "name_reserved", FOLDED_CHECK)
        for word in (
            "the system",
            "an agent",
            "The system",
            "An agent",
            "A staff member",
            "a staff member",
            "system",
            "agent",
            "staff",
            "THE SYSTEM",
        )
    ),
    ("the  system", "name_reserved", NAME_CHECK),
    (full_width("system"), "name_reserved", NAME_CHECK),
    # --- A runner's name, before that agent has run in the company ---------------
    *((name, "name_kept_for_agent", FOLDED_CHECK) for name in RUNNER_AGENT_NAMES),
    ("invoice agent", "name_kept_for_agent", FOLDED_CHECK),
    ("INVOICE  AGENT", "name_kept_for_agent", NAME_CHECK),
    (full_width("Invoice agent"), "name_kept_for_agent", NAME_CHECK),
    # --- The name of an agent of the company -------------------------------------
    ("Alder Agent", "name_of_agent", None),
    ("alder agent", "name_of_agent", None),
    ("ALDER  AGENT", "name_of_agent", NAME_CHECK),
]


@pytest.fixture
def world(two_companies: TwoCompanies) -> World:
    """Company A of two_companies with a staff user in every role. The
    company is left set to A."""
    return build_world(two_companies.a)


def _refused(world: World, staff_id: UUID, name: str, code: str) -> None:
    """The admin's call for that person is refused with that code."""
    outcome = name_someone(world.admin, staff_id, name)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), (
        ascii(name),
        outcome,
    )
    if code == NOT_VALID:
        assert outcome.detail == "payload.name: name_not_drawn", ascii(name)


@pytest.mark.django_db
def test_a_name_in_one_form_and_what_it_cannot_be(world: World) -> None:
    """protects=N1-6 and name rules 5 to 7: a name cannot read as another
    actor by white space, by case, by width, by a character that is not
    drawn, by a word the pages say of an actor or by the name of an agent,
    through the command, and around it for what a constraint can hold;
    fails_when=on a company whose manager is named "Dana Whitcombe" and
    which holds the agent "Alder Agent", the admin gives another person
    that name with two spaces, a no-break space or an em space inside it
    or in capitals; a name with a character that is not drawn, as
    `shape_name` leaving out the format characters would let through; a
    word the pages say of an actor, as written, in capitals, with two
    spaces or in full-width letters, as when "the system" is left out of
    `ACTOR_WORDS` or the words are compared with the name as typed; a
    runner's name before or after that agent has run in the company, as
    when the runners' names are looked for among the company's agents
    alone; or the agent's name, as when the clash with an agent is not
    looked for; one of them ends with another code than its own or sets a
    name; the database, asked the same names by raw SQL, takes one but
    "Alder Agent" and "alder agent", or refuses one by another constraint
    than its own; or "Dana Whitcombe" with a Cyrillic letter in the place
    of its first "a" is refused;
    no_claim=the names of the table above, each given by the admin to the
    world's accountant, in process. The look-alike that is carried out is
    a known limit: such a name is another name, and the log tells the two
    people apart by the address, which `actor_emails` gives each entry.
    The invoice agent's row is made as the runner makes it, by
    `create_agent` as the system actor under the runner's own name; no
    runner is run.
    """
    company = world.company
    ids = world.staff_ids
    manager, other = ids["manager"], ids["accountant"]
    set_company(company.id)
    assert name_someone(world.admin, manager, NAME).outcome == "executed"
    assert Agent.objects.get(pk=company.agent_id).name == "Alder Agent"
    assert not Agent.objects.filter(name__in=RUNNER_AGENT_NAMES).exists()

    # --- Through the command -------------------------------------------------------
    codes = {code for _, code, _ in CASES}
    assert codes == {
        "name_taken",
        NOT_VALID,
        "name_reserved",
        "name_kept_for_agent",
        "name_of_agent",
    }
    # Every word of an actor and every runner's name is among the names.
    assert {word for word, _, _ in CASES} >= {*ACTOR_WORDS, *RUNNER_AGENT_NAMES}
    for name, code, _ in CASES:
        _refused(world, other, name, code)
        # It sets nothing.
        assert stored(other) == (None, None), ascii(name)
        assert stored(manager) == (NAME, FOLDED), ascii(name)

    # After the invoice agent has run in the company, its name is still
    # refused, with the same code: it is kept for the agent either way.
    executed("create_agent", {"name": invoice.AGENT_NAME}, Actor.system(company.id))
    assert Agent.objects.filter(name=invoice.AGENT_NAME).exists()
    for name in ("Invoice agent", "invoice agent", "INVOICE  AGENT"):
        _refused(world, other, name, "name_kept_for_agent")
    assert stored(other) == (None, None)

    # --- Around the command, by raw SQL as the app role ----------------------------
    only_the_command = []
    for name, _, constraint in CASES:
        if constraint is None:
            # Only the command refuses it: the database holds no clash
            # with an agent's name, which is another table.
            set_raw(other, name, fold_name(name))
            assert stored(other) == (name, fold_name(name))
            set_raw(other, None, None)
            only_the_command.append(name)
        else:
            raw_name_refused(constraint, other, name)
        assert stored(other) == (None, None), ascii(name)
    assert only_the_command == ["Alder Agent", "alder agent"]

    # --- The look-alike that is carried out ------------------------------------------
    look_alike = "D" + CYRILLIC_A + "na Whitcombe"
    assert look_alike != NAME and fold_name(look_alike) != FOLDED
    assert look_alike.replace(CYRILLIC_A, "a") == NAME
    carried_out = name_someone(world.admin, other, look_alike)
    assert carried_out.outcome == "executed", carried_out
    assert stored(other) == (look_alike, fold_name(look_alike))
    assert stored(manager) == (NAME, FOLDED)
    # The entries of the two people read apart by the address: each sends
    # their own name once more, and each entry holds its person's address
    # beside a label that looks like the other's.
    entries = [
        audit_entry_of(name_someone(world.actors["manager"], manager, NAME)),
        audit_entry_of(name_someone(world.actors["accountant"], other, look_alike)),
    ]
    labels = audit_api.actor_labels(entries)
    emails = audit_api.actor_emails(entries)
    assert [labels[entry.id] for entry in entries] == [NAME, look_alike]
    assert [emails[entry.id] for entry in entries] == [
        world.emails["manager"],
        world.emails["accountant"],
    ]
    assert world.emails["manager"] != world.emails["accountant"]

"""The five tables of the agent that reads the photographs in the database
itself (docs/specs/m4-7-2-photograph-reading.md, "Tables" and "Fixture"):
what the agent made of a photograph, the rule lines a reading was held
against, the findings a reading led to, the closings the runner proposed,
and a person's word that they looked.

What holds for every table of the inspections, that it is append-only for
the app role and for the owner role, that it is fenced with `FORCE`, what
the catalog holds of it, that a column that must hold a value holds one
and that a row names rows of its own company, is held for the five in
test_tables.py, whose lists hold the fifteen. Here are the five's own
rules: each check of the second migration with rows it refuses and rows
it takes, each key, and the fence with two companies, the agent, the
proposal and the staff member a row names among what is asked for.

Checked with rows written by raw SQL, around the commands. Every test
here is rolled back.
"""

from importlib import import_module
from typing import Any
from uuid import UUID

import pytest
from django.db import IntegrityError, ProgrammingError, transaction

from actions.tests.world import World
from conftest import CompanyData, TwoCompanies
from inspections.models import (
    READING_DISPOSITIONS,
    READING_OUTCOMES,
    PhotographLook,
    PhotographReading,
    PhotographReadingProposal,
    PhotographReadingRule,
    ViolationClosingProposal,
)
from inspections.tests.raw_rows import (
    WORDS_SHA256,
    Ground,
    a_proposal,
    insert,
    insert_closing_proposal,
    insert_look,
    insert_reading,
    insert_reading_proposal,
    insert_reading_rule,
    insert_violation,
    one_of_each,
)
from inspections.tests.support import (
    INSPECTION_TABLES,
    KINDS,
    READING_TABLES,
    inspection_rows,
    png,
    run_sql,
)
from inspections.tests.test_tables import CHECKS, KEYS, REFERENCES, TABLES
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

# The five tables, written out, in the order the spec lists them, each
# with its model.
MODELS: dict[str, Any] = {
    "photograph_reading": PhotographReading,
    "photograph_reading_rule": PhotographReadingRule,
    "photograph_reading_proposal": PhotographReadingProposal,
    "violation_closing_proposal": ViolationClosingProposal,
    "photograph_look": PhotographLook,
}
FIVE = tuple(MODELS)

# The twelve references of the five, each of one column, to a row of the
# same company: (table, column, the table it points at). Written out from
# the spec's tables. Six tables are reached, three of them outside the
# inspections.
REFERENCES_OF_THE_FIVE = (
    ("photograph_reading", "photograph_id", "inspection_photograph"),
    ("photograph_reading", "agent_id", "agent"),
    ("photograph_reading_rule", "reading_id", "photograph_reading"),
    ("photograph_reading_rule", "rule_id", "inspection_rule"),
    ("photograph_reading_proposal", "reading_id", "photograph_reading"),
    ("photograph_reading_proposal", "proposal_id", "proposal"),
    ("violation_closing_proposal", "violation_id", "violation"),
    ("violation_closing_proposal", "photograph_id", "inspection_photograph"),
    ("violation_closing_proposal", "agent_id", "agent"),
    ("violation_closing_proposal", "proposal_id", "proposal"),
    ("photograph_look", "photograph_id", "inspection_photograph"),
    ("photograph_look", "staff_user_id", "staff_user"),
)
# The checks the second migration writes by hand: (table, the name's
# middle part). The checks Django's own classes write stand with the
# models.
CHECKS_BY_HAND = (
    ("photograph_reading", "outcome_nothing_found"),
    ("photograph_reading", "outcome_proposed"),
    ("photograph_reading", "number_seen"),
    ("photograph_reading", "reason"),
    ("photograph_reading", "reason_length"),
    ("photograph_reading", "model"),
    ("photograph_reading", "prompt_version"),
    ("photograph_reading_rule", "text_sha256"),
    ("photograph_look", "note"),
)
# The twelve dispositions, written out, in the order the runner's check
# gives them, each with the one outcome it goes with.
OUTCOME_OF = {
    "read_nothing": "nothing_found",
    "read_findings": "proposed",
    "declined": "needs_person",
    "no_number": "needs_person",
    "wrong_number": "needs_person",
    "invalid_answer": "needs_person",
    "refused": "needs_person",
    "truncated": "needs_person",
    "unparsed": "needs_person",
    "too_large": "needs_person",
    "rejected_picture": "needs_person",
    "blocked": "needs_person",
}
# Why a reading handed a photograph to a person, unless a test says
# otherwise.
REASON = "The yard and the driveway cannot be seen."


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _refused(constraint: str, insert_row: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_row(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


def _definition(table: str, name: str) -> str:
    """A check's condition, as the catalog writes it out."""
    ((definition,),) = run_sql(
        "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
        "WHERE conname = %s AND conrelid = %s::regclass",
        [name, table],
    )
    return str(definition)


def _ground(world: World) -> Ground:
    """The fixture's first association, its one home and its declaration,
    with one rule line for the lawn and one round, and the company's agent
    and its admin."""
    company = world.company
    return Ground(
        company.id, world.association_id, company.unit_ids[0], company.document_id
    )


def _handed_over(disposition: str = "declined", **columns: Any) -> dict[str, Any]:
    """The columns of a reading that handed its photograph to a person."""
    return {
        "outcome": "needs_person",
        "disposition": disposition,
        "reason": REASON,
        **columns,
    }


# --- The lists -------------------------------------------------------------------


def test_the_second_migration_makes_the_five_tables_and_no_other() -> None:
    """protects=the five tables are the ones the spec's section "Tables"
    lists, in its order, each with the references and the checks the spec
    gives it, and the tests' lists hold them;
    fails_when=the second migration makes another table or leaves one out,
    gives a table another reference of one column or leaves one out,
    writes another check by hand or leaves one out, does not stand on the
    first migration and on the two apps whose rows the five name; or the
    list of tables of the tests' support, the lists of test_tables.py or
    the two lists of the shared test of the fence do not hold the five and
    their twelve references;
    no_claim=the migration's own lists are read, not the database: the
    catalog is read in test_tables.py, and what each check and key refuses
    in the tests below.
    """
    migration = import_module("inspections.migrations.0002_readings")
    assert migration.READING_TABLES == FIVE
    assert tuple(migration.SAME_COMPANY) == REFERENCES_OF_THE_FIVE
    assert len(REFERENCES_OF_THE_FIVE) == len(set(REFERENCES_OF_THE_FIVE)) == 12
    assert tuple((table, name) for table, name, _ in migration.CHECKS) == CHECKS_BY_HAND
    assert set(migration.Migration.dependencies) == {
        ("accounts", "0003_staff_name"),
        ("actions", "0002_proposal_company_key"),
        ("inspections", "0001_initial"),
    }
    # The six tables the five reference: three of the ten, and three
    # outside the inspections.
    assert {parent for _, _, parent in REFERENCES_OF_THE_FIVE} - set(FIVE) == {
        "inspection_rule",
        "inspection_photograph",
        "violation",
        "proposal",
        "agent",
        "staff_user",
    }

    # The tests' own lists hold the five after the ten.
    assert READING_TABLES == FIVE
    assert INSPECTION_TABLES[10:] == FIVE and len(INSPECTION_TABLES) == 15
    assert TABLES == INSPECTION_TABLES
    assert tuple(REFERENCES[21:]) == REFERENCES_OF_THE_FIVE
    for table in FIVE:
        assert FENCED_TABLES[table] == ("company_id", 0)
        # Every check written by hand is among the table's checks, under
        # the name the migration gives it.
        by_hand = {
            f"{table}_{name}_check" for held, name in CHECKS_BY_HAND if held == table
        }
        assert by_hand <= set(CHECKS[table]), table
        assert KEYS[table], table
    assert {
        reference for reference in SAME_COMPANY_REFERENCES if reference[0] in FIVE
    } == set(REFERENCES_OF_THE_FIVE)
    # What the models say of an outcome and a disposition is what is
    # written out here.
    assert READING_OUTCOMES == ("nothing_found", "proposed", "needs_person")
    assert tuple(OUTCOME_OF) == READING_DISPOSITIONS
    assert len(OUTCOME_OF) == 12


# --- A row keeps the rules of the section "Tables" --------------------------------


@pytest.mark.django_db
def test_a_reading_keeps_the_rules(world: World) -> None:
    """protects=a reading is well formed whoever writes it: its outcome is
    one of three and its disposition one of twelve, the outcome is
    `nothing_found` exactly for `read_nothing` and `proposed` exactly for
    `read_findings`, it was held against 0 to 6 rule lines, the digits it
    kept are 1 to 20 of 0 to 9 or none, it gives a reason of 1 to 500
    characters exactly when a person must look, it names a model and a
    fixed text of 1 to 200 characters each, and no count of tokens is
    below zero;
    fails_when=the database accepts another outcome or disposition; a
    reading that found nothing or proposed under another disposition, or
    one of those two dispositions under another outcome; -1 or 7 rule
    lines; digits that are none, 21, or hold a letter, a space, a sign, a
    point or a digit of another script; a reason where no person must
    look, none where one must, an empty one or one of 501 characters; a
    model or a fixed text's name of no character or of 201; a count of
    tokens of -1; or refuses a row at the edge of one of these; or the
    check on the digits does not say that its range is of ASCII;
    no_claim=rows written by raw SQL; a count of tokens above what a
    bigint holds and a count of rule lines above what a smallint holds are
    refused by the column's type and are not tried. The database does not
    hold `rules_sent` to the rows of `photograph_reading_rule`, nor an
    outcome to the rows of `photograph_reading_proposal`: the command
    does.
    """
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    ground = _ground(world)
    reading = "photograph_reading"

    # An outcome is one of three, and a disposition one of twelve. Each
    # is tried under values that break no other check.
    for value in ("found", "Proposed", "read_nothing", ""):
        _refused(
            "photograph_reading_outcome_check",
            ground.row,
            reading,
            outcome=value,
            disposition="declined",
        )
    for value in ("coded", "drafted", "Declined", "needs_person", ""):
        _refused(
            "photograph_reading_disposition_check",
            ground.row,
            reading,
            **_handed_over(value),
        )

    # The outcome is `nothing_found` exactly for `read_nothing` and
    # `proposed` exactly for `read_findings`. Where a row breaks both,
    # PostgreSQL names the check whose name comes first.
    nothing_found = "photograph_reading_outcome_nothing_found_check"
    proposed = "photograph_reading_outcome_proposed_check"
    for disposition, outcome in OUTCOME_OF.items():
        reason = REASON if outcome == "needs_person" else None
        ground.row(reading, outcome=outcome, disposition=disposition, reason=reason)
        if disposition != "read_nothing":
            _refused(
                nothing_found,
                ground.row,
                reading,
                outcome="nothing_found",
                disposition=disposition,
            )
        if disposition != "read_findings":
            _refused(
                nothing_found if disposition == "read_nothing" else proposed,
                ground.row,
                reading,
                outcome="proposed",
                disposition=disposition,
            )
    _refused(nothing_found, ground.row, reading, **_handed_over("read_nothing"))
    _refused(proposed, ground.row, reading, **_handed_over("read_findings"))

    # 0 to 6 rule lines.
    for count in (-1, 7, 30):
        _refused(
            "photograph_reading_rules_sent_check", ground.row, reading, rules_sent=count
        )
    for count in (0, 1, 2, 3, 4, 5, 6):
        ground.row(reading, rules_sent=count)

    # The digits read on the home: 1 to 20 of 0 to 9, or none. A digit of
    # another script is no digit here, whatever the database's collation.
    arabic_indic, fullwidth = chr(0x0661) * 3, chr(0xFF11) + chr(0xFF12)
    for value in (
        "",
        "a",
        "12a",
        "6 16",
        " 616",
        "616 ",
        "616\n",
        "-1",
        "+1",
        "1.5",
        "1" * 21,
        arabic_indic,
        fullwidth,
    ):
        _refused(
            "photograph_reading_number_seen_check",
            ground.row,
            reading,
            number_seen=value,
        )
    for digits in (None, "0", "7", "0616", "00000", "9" * 20):
        ground.row(reading, number_seen=digits)
    # The check itself says that its range is of ASCII, whatever the
    # database's own collation is. In this cluster the range is taken so
    # with those words or without them, so no row could show them gone:
    # the condition is read.
    assert '(number_seen COLLATE "C") ~' in _definition(
        reading, "photograph_reading_number_seen_check"
    )
    # A reading that hands its photograph over keeps the digits too.
    ground.row(reading, **_handed_over("wrong_number", number_seen="617"))
    ground.row(reading, **_handed_over("no_number", number_seen=None))

    # A reason exactly when a person must look, of 1 to 500 characters.
    with_reason = "photograph_reading_reason_check"
    _refused(with_reason, ground.row, reading, **_handed_over(reason=None))
    _refused(with_reason, ground.row, reading, reason=REASON)
    _refused(
        with_reason,
        ground.row,
        reading,
        outcome="proposed",
        disposition="read_findings",
        reason=REASON,
    )
    for value in ("", "r" * 501, "é" * 501):
        _refused(
            "photograph_reading_reason_length_check",
            ground.row,
            reading,
            **_handed_over(reason=value),
        )
    for value in ("r", "r" * 500, "é" * 500, "Two\nlines."):
        ground.row(reading, **_handed_over(reason=value))

    # A model's id and a fixed text's name: 1 to 200 characters.
    for column in ("model", "prompt_version"):
        for value in ("", "m" * 201):
            _refused(
                f"photograph_reading_{column}_check",
                ground.row,
                reading,
                **{column: value},
            )
        for value in ("m", "m" * 200, "claude-opus-5-5"):
            ground.row(reading, **{column: value})

    # No count of tokens is below zero.
    for column in (
        "input_tokens",
        "output_tokens",
        "cache_read_tokens",
        "cache_write_tokens",
    ):
        _refused("photograph_reading_tokens_check", ground.row, reading, **{column: -1})
        ground.row(reading, **{column: 0})
        ground.row(reading, **{column: 10**12})


@pytest.mark.django_db
def test_what_a_reading_names_and_a_look_keep_the_rules(world: World) -> None:
    """protects=a rule line a reading was held against and a finding a
    reading led to are each of one of the six kinds, the digest of a
    rule's words is 64 hexadecimal characters in lower case, and a look's
    note is at most 300 characters;
    fails_when=the database accepts another kind in either table; a digest
    in upper case, of 63 or 65 characters, with a letter after `f`, with a
    letter of another script, or empty; or a note of 301 characters; or
    refuses each of the six kinds, a digest of the form, or a note of no
    character or of 300; or the check on the digest does not say that its
    ranges are of ASCII;
    no_claim=rows written by raw SQL. The database does not hold a row's
    kind to the kind of the rule line it names, nor a proposal to the
    command and the photograph it is of: `log_photograph_reading` and
    `log_closing_proposal` do, and their tests hold it.
    """
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    ground = _ground(world)

    for table in ("photograph_reading_rule", "photograph_reading_proposal"):
        for value in ("paint", "Lawn", "trash", "vehicle", ""):
            _refused(f"{table}_kind_check", ground.row, table, kind=value)
        for kind in KINDS:
            ground.row(table, kind=kind)
    assert KINDS == (
        "lawn",
        "trash_containers",
        "vehicles",
        "weeds",
        "mildew",
        "mailbox",
    )

    digest = "photograph_reading_rule_text_sha256_check"
    for value in (
        "",
        WORDS_SHA256.upper(),
        WORDS_SHA256[:63],
        WORDS_SHA256 + "0",
        "g" * 64,
        " " + WORDS_SHA256[:63],
        # The letter a at full width: no hexadecimal character here.
        chr(0xFF41) * 64,
    ):
        _refused(digest, ground.row, "photograph_reading_rule", text_sha256=value)
    assert WORDS_SHA256 != WORDS_SHA256.upper()
    for value in ("0" * 64, "f" * 64, "0123456789abcdef" * 4, WORDS_SHA256):
        ground.row("photograph_reading_rule", text_sha256=value)
    # The check itself says that its ranges are of ASCII, whatever the
    # database's own collation is: the condition is read, since no row
    # could show those words gone in this cluster.
    assert '(text_sha256 COLLATE "C") ~' in _definition(
        "photograph_reading_rule", "photograph_reading_rule_text_sha256_check"
    )

    for value in ("n" * 301, "é" * 301):
        _refused(
            "photograph_look_note_check", ground.row, "photograph_look", note=value
        )
    for value in ("", "n", "n" * 300, "é" * 300, "Two\nlines."):
        ground.row("photograph_look", note=value)


# --- One row where a key allows one ---------------------------------------------------


@pytest.mark.django_db
def test_one_row_where_a_key_allows_one(world: World) -> None:
    """protects=a photograph is read once and marked as looked at once, a
    reading holds one rule line and one proposal for a kind, a closing is
    proposed from a photograph once, and a proposal is named once in each
    of the two tables that name one;
    fails_when=the database accepts a second reading or a second look of
    one photograph, whatever it says and whoever looked; a second rule
    line or a second proposal of one reading for one kind; a second
    closing proposed for one violation from one photograph; or one
    proposal under two readings or under two closings; or refuses the row
    beside it that the key allows: another photograph, another kind,
    another reading, another violation, a later photograph of the same
    violation, another proposal;
    no_claim=rows written by raw SQL, one key broken at a time. The two
    keys on a proposal are each table's own: the database takes one
    proposal under a reading and under a closing, which no command
    writes.
    """
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    ground = _ground(world)
    company_id, association_id = ground.company_id, ground.association_id
    rule_id, agent_id = ground.rule_id, ground.agent_id
    admin, manager = ground.staff_user_id, world.staff_ids["manager"]
    assert admin == world.company.admin_id and admin != manager
    photograph_id = ground.row("inspection_photograph")
    another_photograph = ground.row("inspection_photograph")

    # A photograph is read once, whatever the second reading says.
    reading_id = insert_reading(company_id, photograph_id, agent_id)
    _refused(
        "photograph_reading_photograph_uniq",
        insert_reading,
        company_id,
        photograph_id,
        agent_id,
    )
    _refused(
        "photograph_reading_photograph_uniq",
        insert_reading,
        company_id,
        photograph_id,
        agent_id,
        **_handed_over(),
    )
    another_reading = insert_reading(company_id, another_photograph, agent_id)

    # A reading holds one rule line for a kind.
    insert_reading_rule(company_id, reading_id, rule_id)
    _refused(
        "photograph_reading_rule_reading_kind_uniq",
        insert_reading_rule,
        company_id,
        reading_id,
        rule_id,
        text_sha256="0" * 64,
    )
    insert_reading_rule(company_id, reading_id, rule_id, kind="vehicles")
    insert_reading_rule(company_id, another_reading, rule_id)

    # A reading holds one proposal for a kind, and a proposal stands under
    # one reading.
    first_proposal, second_proposal = ground.proposal(), ground.proposal()
    insert_reading_proposal(company_id, reading_id, first_proposal)
    _refused(
        "photograph_reading_proposal_reading_kind_uniq",
        insert_reading_proposal,
        company_id,
        reading_id,
        second_proposal,
    )
    _refused(
        "photograph_reading_proposal_proposal_uniq",
        insert_reading_proposal,
        company_id,
        reading_id,
        first_proposal,
        kind="vehicles",
    )
    _refused(
        "photograph_reading_proposal_proposal_uniq",
        insert_reading_proposal,
        company_id,
        another_reading,
        first_proposal,
    )
    insert_reading_proposal(company_id, reading_id, second_proposal, kind="vehicles")
    insert_reading_proposal(company_id, another_reading, ground.proposal())

    # A closing is proposed from a photograph once, and a proposal stands
    # under one closing. A later photograph can lead to a new proposal for
    # the same violation, and one photograph to a closing of each of a
    # home's violations.
    home = ground.home()
    lawn = insert_violation(company_id, association_id, home)
    vehicles = insert_violation(company_id, association_id, home, kind="vehicles")
    to_close = ground.proposal()
    insert_closing_proposal(company_id, lawn, photograph_id, agent_id, to_close)
    _refused(
        "violation_closing_proposal_violation_photograph_uniq",
        insert_closing_proposal,
        company_id,
        lawn,
        photograph_id,
        agent_id,
        ground.proposal(),
    )
    _refused(
        "violation_closing_proposal_proposal_uniq",
        insert_closing_proposal,
        company_id,
        lawn,
        another_photograph,
        agent_id,
        to_close,
    )
    _refused(
        "violation_closing_proposal_proposal_uniq",
        insert_closing_proposal,
        company_id,
        vehicles,
        photograph_id,
        agent_id,
        to_close,
    )
    insert_closing_proposal(
        company_id, lawn, another_photograph, agent_id, ground.proposal()
    )
    insert_closing_proposal(
        company_id, vehicles, photograph_id, agent_id, ground.proposal()
    )

    # A photograph is marked once, whoever looks a second time.
    insert_look(company_id, photograph_id, admin)
    _refused(
        "photograph_look_photograph_uniq",
        insert_look,
        company_id,
        photograph_id,
        admin,
        note="Once more.",
    )
    _refused(
        "photograph_look_photograph_uniq",
        insert_look,
        company_id,
        photograph_id,
        manager,
    )
    insert_look(company_id, another_photograph, manager)


# --- The fence, with two companies ------------------------------------------------

# The columns of each of the five that name another row, each with what
# it names: a table of the fifteen, or one of the three outside them.
NAMES = {
    table: {
        column: parent
        for child, column, parent in REFERENCES_OF_THE_FIVE
        if child == table
    }
    for table in FIVE
}


def _picture_of(company: CompanyData) -> bytes:
    """A file of the company's own."""
    return png(tail=company.name.encode())


@pytest.mark.django_db
def test_neither_company_reads_the_others_rows_of_the_five(
    two_companies: TwoCompanies,
) -> None:
    """protects=design rule 1's fence and ledger rule 8 for the five
    tables: a company reads and writes only its own readings, the rule
    lines and the proposals they name, the closings its runner proposed
    and its people's looks, by raw SQL and through the ORM;
    fails_when=with one company set, a row of the other is returned from
    one of the five tables, when all rows are asked for, when the other's
    row is asked for by its id, by its company or by a row it names, the
    other's agent, proposal and staff member among them, by raw SQL or
    through a model; a copy of the other company's row can be written from
    here, by raw SQL or through a model; a row found by what it names
    leads to a row of the other company; a row of either is read with no
    company set; or the fixture's companies hold a row of the five before
    this test writes one;
    no_claim=two companies of the fixture, each given one row of each of
    the fifteen tables by raw SQL; the readings and the commands are other
    tests'.
    """
    a, b = two_companies.a, two_companies.b
    assert run_sql("SELECT current_user") == [("homeagent_app",)]

    made: dict[UUID, dict[str, UUID]] = {}
    outside: dict[UUID, dict[str, UUID]] = {}
    for company in (a, b):
        set_company(company.id)
        # The fixture gave the company no row of the five, and the shared
        # test of the fence says so.
        for table in FIVE:
            assert FENCED_TABLES[table] == ("company_id", 0)
            assert inspection_rows()[table] == []
        made[company.id] = one_of_each(
            company.id,
            company.association_ids[0],
            company.unit_ids[0],
            company.document_id,
            content=_picture_of(company),
        )
        # What a row of the five names outside the fifteen: the company's
        # own agent, proposal and admin, which the fixture made.
        outside[company.id] = {
            "agent": company.agent_id,
            "proposal": a_proposal(company.id),
            "staff_user": company.admin_id,
        }
        assert run_sql("SELECT count(*) FROM agent") == [(1,)]
        assert run_sql("SELECT count(*) FROM staff_user") == [(1,)]
        assert run_sql("SELECT count(*) FROM proposal") == [(1,)]
    assert not set(outside[a.id].values()) & set(outside[b.id].values())

    for company, other in ((a, b), (b, a)):
        own_ids, their_ids = made[company.id], made[other.id]
        named_by_them = {**outside[other.id], **their_ids}

        # What the other company holds, read as that company: every row as
        # its model gives it, to be tried from this company below.
        set_company(other.id)
        the_others = inspection_rows()
        copies: dict[str, dict[str, Any]] = {}
        for table, model in MODELS.items():
            (row,) = model._default_manager.values()
            assert (row["id"], row["company_id"]) == (their_ids[table], other.id)
            del row["id"], row["created_at"]
            copies[table] = row
        # Each row of the other names the other's own rows outside the
        # fifteen.
        assert copies["photograph_reading"]["agent_id"] == other.agent_id
        assert copies["photograph_look"]["staff_user_id"] == other.admin_id
        assert (
            copies["photograph_reading_proposal"]["proposal_id"]
            == copies["violation_closing_proposal"]["proposal_id"]
            == outside[other.id]["proposal"]
        )

        set_company(company.id)
        own = inspection_rows()
        for table, model in MODELS.items():
            manager = model._default_manager
            assert [row[0] for row in own[table]] == [own_ids[table]]
            # By raw SQL: its own row, and nothing of the other company's,
            # also when asked for by id, by company or by a row it names.
            assert run_sql(f"SELECT id, company_id FROM {table}") == [
                (own_ids[table], company.id)
            ]
            asked = 0
            for column, value in (
                ("id", their_ids[table]),
                ("company_id", other.id),
                *(
                    (column, named_by_them[names])
                    for column, names in NAMES[table].items()
                ),
            ):
                assert (
                    run_sql(f"SELECT 1 FROM {table} WHERE {column} = %s", [value]) == []
                ), (table, column)
                # Through the ORM: the same.
                assert not manager.filter(**{column: value}).exists(), (table, column)
                asked += 1
            assert asked == 2 + len(NAMES[table])
            assert list(manager.values_list("id", "company_id")) == [
                (own_ids[table], company.id)
            ]
            assert manager.count() == 1
            with pytest.raises(model.DoesNotExist):
                manager.get(pk=their_ids[table])
            # A copy of the other company's row cannot be written from
            # here, by raw SQL or through the ORM.
            with (
                pytest.raises(ProgrammingError, match="row-level security"),
                transaction.atomic(),
            ):
                insert(table, copies[table])
            with (
                pytest.raises(ProgrammingError, match="row-level security"),
                transaction.atomic(),
            ):
                manager.create(**copies[table])

        # A row found by what it names leads only to rows of this company.
        reading = PhotographReading.objects.select_related(
            "photograph__round", "photograph__unit", "agent"
        ).get()
        held = PhotographReadingRule.objects.select_related(
            "reading", "rule__document"
        ).get()
        led_to = PhotographReadingProposal.objects.select_related(
            "reading", "proposal"
        ).get()
        closing = ViolationClosingProposal.objects.select_related(
            "violation", "photograph", "agent", "proposal"
        ).get()
        look = PhotographLook.objects.select_related("photograph", "staff_user").get()
        assert {
            reading.company_id,
            reading.photograph.company_id,
            reading.photograph.round.company_id,
            reading.photograph.unit.company_id,
            reading.agent.company_id,
            held.company_id,
            held.reading.company_id,
            held.rule.company_id,
            held.rule.document.company_id,
            led_to.company_id,
            led_to.reading.company_id,
            led_to.proposal.company_id,
            closing.company_id,
            closing.violation.company_id,
            closing.photograph.company_id,
            closing.agent.company_id,
            closing.proposal.company_id,
            look.company_id,
            look.photograph.company_id,
            look.staff_user.company_id,
        } == {company.id}
        assert reading.agent_id == company.agent_id
        assert look.staff_user_id == company.admin_id

        # Nothing of either company was changed by what was tried.
        assert inspection_rows() == own
        set_company(other.id)
        assert inspection_rows() == the_others

    # With no company set, no row of either.
    set_company(None)
    for table, model in MODELS.items():
        assert run_sql(f"SELECT 1 FROM {table}") == [], table
        assert not model._default_manager.exists(), table
        for company in (a, b):
            assert not model._default_manager.filter(
                pk=made[company.id][table]
            ).exists(), table
    assert len(NAMES) == 5 and sum(len(names) for names in NAMES.values()) == 12

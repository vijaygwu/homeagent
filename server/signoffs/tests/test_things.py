"""What a call of the four commands names (R1-19 of
docs/specs/r1-who-checked-and-what-was-sent.md).

One rule says what a call names, `audit/things.py`. A review names the
bank account and the month of its reconciliation's statement, a record
that a packet was given or ratified the packet's month and version, and a
record that a sheet was sent the lender and the home of the sheet's
questionnaire. No kind and no page came with them: an entry reads as the
entry of the reconciliation, of the packet and of the finalizing reads,
and is told apart by its phrase.

The things are read over HTTP, as a page reads them: an entry's through
`GET /api/audit` and a proposal's through `GET /api/work/queue`. The test
of every command's thing, `server/work/tests/test_things.py`, holds an
entry of each of the four on books of its own; here are the fixture's own
entries, what is refused, the fence, the number of statements and a
proposal. Every test is rolled back.
"""

import datetime
import json
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.registry import registered_commands
from actions.tests.world import World
from audit import things
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from ledger.models import BankAccount
from ledger.tests.actors import system_actor
from ledger.tests.banking import reconcile
from signoffs.tests.support import (
    COMMANDS,
    GIVEN,
    RATIFIED,
    REVIEW,
    SENT,
    finalized_on,
    given_payload,
    made_on,
    ratified_payload,
    review_payload,
    sent_payload,
)
from tenancy.context import set_company
from tenancy.models import Unit
from work.tests.support import (
    MISSING,
    banked_books,
    items_of,
    queue,
    quiet_statement,
    thing,
    thing_target,
)

AUDIT = "/api/audit"
MONTH = "2025-01"
# The command each of the four reads as, by the thing its entry names.
READS_AS = {
    REVIEW: "reconcile_bank_account",
    GIVEN: "make_board_packet",
    RATIFIED: "make_board_packet",
    SENT: "finalize_lender_questionnaire",
}
# The name of each command's one id, as its payload holds it.
ID_NAMES = {
    REVIEW: "reconciliation_id",
    GIVEN: "board_packet_id",
    RATIFIED: "board_packet_id",
    SENT: "answer_sheet_id",
}
# The fifteen kinds and the nine pages a thing had before this piece.
KINDS = (
    "bill",
    "bank_month",
    "bank_line",
    "named",
    "month",
    "year",
    "packet",
    "report",
    "close",
    "questionnaire",
    "email",
    "home",
    "entry",
    "transfer",
    "command",
    # The four the inspections added (docs/specs/m4-7-1-inspections.md).
    "inspection_rule",
    "inspection_round",
    "inspection_photograph",
    "violation",
    # The one owners' emails added (docs/specs/m4-2-1-owner-emails.md).
    "owner_email",
    # The one owners' questions added (docs/specs/m4-3-homeowner-assistant.md).
    "owner_question",
    "vendor_submission",
    "architectural_request",
    # The one an association's rule sheet added.
    "rule_sheet",
    # The one the reserve plans added (docs/specs/f1-reserve-fund-planner.md).
    "reserve_plan",
)
PAGES = (
    "bank",
    "trial-balance",
    "board-packet",
    "board-reports",
    "close",
    "questionnaire",
    "invoices",
    "vendor",
    "document",
    # The one the inspections added.
    "inspections",
    # The one owners' emails added.
    "owner_email",
    # The one owners' questions added.
    "owner_question",
    "vendor_submission",
    "architectural_request",
    # The one an association's rule sheet added.
    "rule_sheet",
    # The one the reserve plans added.
    "reserve-plan",
)


def _entries(client: ApiClient, **query: Any) -> dict[str, dict[str, Any]]:
    """Every entry of the company's log the query selects, by its id: the
    list is paged to its end, and must answer 200 for every page."""
    found: dict[str, dict[str, Any]] = {}
    cursor = None
    while True:
        asked = {"limit": 200, **query}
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


def _insert(company_id: UUID, command_name: str, payload: Any) -> str:
    """An entry the test writes itself, as a command that was carried out
    with no key leaves one, and its id. The company must be set."""
    entry = AuditEntry.objects.create(
        company_id=company_id,
        actor_type="system",
        actor_id=None,
        command_name=command_name,
        payload=payload,
        outcome="executed",
        request_id=uuid4(),
    )
    return str(entry.id)


def _statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


def _fixtures_things(company: Any) -> dict[str, dict[str, Any]]:
    """What an entry of each of the four names, for the rows the fixture
    made for a company: written out from the rows, and not from the rule.
    The company must be set."""
    closed_id = company.association_ids[1]
    account_name = BankAccount.objects.values_list("name", flat=True).get(
        pk=company.bank_account_id
    )
    home = Unit.objects.values_list("label", flat=True).get(pk=company.unit_ids[1])
    of_packet = thing(
        "packet",
        period=MONTH,
        version=1,
        target=thing_target(
            "board-packet", association_id=closed_id, packet_id=company.board_packet_id
        ),
    )
    return {
        REVIEW: thing(
            "bank_month",
            name=account_name,
            period=MONTH,
            target=thing_target(
                "bank",
                association_id=closed_id,
                bank_account_id=company.bank_account_id,
                period=MONTH,
            ),
        ),
        GIVEN: of_packet,
        RATIFIED: of_packet,
        SENT: thing(
            "questionnaire",
            name="Larkmoor Home Loans",
            home=home,
            target=thing_target(
                "questionnaire", questionnaire_id=company.questionnaire_id
            ),
        ),
    }


def _fixtures_payloads(company: Any) -> dict[str, dict[str, Any]]:
    """A payload of each of the four that names the fixture's row. The
    company must be set."""
    return {
        REVIEW: review_payload(company.reconciliation_id),
        GIVEN: given_payload(company.board_packet_id),
        RATIFIED: ratified_payload(company.board_packet_id),
        SENT: sent_payload(company.answer_sheet_id),
    }


def test_the_table_holds_the_four_commands_and_no_new_kind() -> None:
    """protects=R1-19: each of the four commands has its rule in the one
    table, three rules for the four, and came with no kind, no page and no
    name of a thing, so that the pages that word a thing are as they
    were;
    fails_when=one of the four has no rule, is listed as naming nothing or
    as a decision; the two records of a packet do not share one rule, or
    the review or the sheet's record shares one with another of the four;
    a rule of the four is the rule of the command its entry reads as,
    which names another id; the kinds, the pages or the names of a thing
    or of a target are others than the fifteen, the nine, the eleven and
    the nine written out here, with what the inspections added to each,
    owners' emails to the first two and owners' questions, the vendors'
    invoices, the architectural requests and the reserve plans to the
    kinds, the pages and a target;
    no_claim=the table and the types are read, and no call is made: what a
    rule gives is in the tests below and in the test of every command's
    thing. That the table holds every registered command is that test
    file's first test, which this piece does not change.
    """
    assert set(COMMANDS) <= set(registered_commands())
    assert set(COMMANDS) <= set(things.RULES)
    assert not set(COMMANDS) & set(things.NO_THING)
    assert not set(COMMANDS) & set(things.DECISIONS)
    # Three rules for the four.
    assert things.RULES[GIVEN] is things.RULES[RATIFIED]
    assert len({things.RULES[name] for name in COMMANDS}) == 3
    # None is the rule of the command its entry reads as: a review names a
    # reconciliation and not a statement, a record of a packet the packet
    # of its payload and not of a result, a sheet's record the sheet and
    # not the questionnaire.
    for name, reads_as in READS_AS.items():
        assert things.RULES[name] is not things.RULES[reads_as], name
    # No kind, no page, and no name of a thing or of a target.
    assert get_args(things.ThingKind) == KINDS
    assert get_args(things.ThingPage) == PAGES
    assert list(things.ThingOut.model_fields) == [
        "kind",
        "command_name",
        "name",
        "name_set",
        "home",
        "invoice_number",
        "amount_cents",
        "day",
        "period",
        "version",
        "rule_kind",
        "target",
    ]
    assert list(things.ThingTargetOut.model_fields) == [
        "page",
        "association_id",
        "period",
        "bank_account_id",
        "packet_id",
        "questionnaire_id",
        "email_id",
        "vendor_id",
        "document_id",
        "round_id",
        "photograph_id",
        "violation_id",
        "question_id",
        "submission_id",
        "architectural_request_id",
        "reserve_plan_id",
    ]


@pytest.mark.django_db
def test_an_entry_of_each_of_the_four_names_its_thing(world: World) -> None:
    """protects=R1-19 and work rule 10: an entry of each of the four
    commands names what the spec's table states, read from the row its
    payload names: the bank account and the month of the reconciliation's
    statement with the target `bank`, the packet's month and version with
    the target `board-packet`, the lender and the home of the sheet's
    questionnaire with the target `questionnaire`; an entry a handler
    refused with a code of its own and one that was denied name it too,
    and one refused as not valid names nothing;
    fails_when=the fixture's entry of one of the four names another kind,
    value or target than the row the fixture made, or another thing than
    the entry of the reconciliation, of the packet's making or of the
    finalizing names; an entry refused with `already_reviewed`,
    `given_before_made`, `ratified_before_made` or `sent_before_finalized`,
    or denied for a read-only member or for the system actor, names
    anything else than its row; or an entry refused with
    `validation_error` names a thing;
    no_claim=the rows are the fixture's, of its first company: one
    reconciliation the system made, one packet and one sheet; an entry of
    each command on books a test builds is in
    server/work/tests/test_things.py.
    """
    company = world.company
    expected = _fixtures_things(company)
    payloads = _fixtures_payloads(company)
    # Written out once, so that the helpers are not taken at their word.
    assert expected[REVIEW] == {
        "kind": "bank_month",
        "command_name": None,
        "name": "Alder reserve account",
        "name_set": None,
        "home": None,
        "invoice_number": None,
        "amount_cents": None,
        "day": None,
        "period": "2025-01",
        "version": None,
        "rule_kind": None,
        "target": {
            "page": "bank",
            "association_id": str(company.association_ids[1]),
            "period": "2025-01",
            "bank_account_id": str(company.bank_account_id),
            "packet_id": None,
            "questionnaire_id": None,
            "email_id": None,
            "vendor_id": None,
            "document_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
            "reserve_plan_id": None,
        },
    }

    # What is refused, each by a call of its own, on the fixture's rows.
    day_before_made = made_on(company.board_packet_id) - datetime.timedelta(days=1)
    day_before_final = finalized_on(company.answer_sheet_id) - datetime.timedelta(
        days=1
    )
    manager, read_only = world.actors["manager"], world.actors["read_only"]
    refused = {
        "already_reviewed": run_command(REVIEW, payloads[REVIEW], manager),
        "given_before_made": run_command(
            GIVEN,
            given_payload(company.board_packet_id, given_on=day_before_made),
            manager,
        ),
        "ratified_before_made": run_command(
            RATIFIED,
            ratified_payload(company.board_packet_id, ratified_on=day_before_made),
            manager,
        ),
        "sent_before_finalized": run_command(
            SENT,
            sent_payload(company.answer_sheet_id, sent_on=day_before_final),
            manager,
        ),
    }
    for code, outcome in refused.items():
        assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code)
    denied = {
        name: [
            run_command(name, payloads[name], read_only),
            run_command(name, payloads[name], system_actor(company.id)),
        ]
        for name in COMMANDS
    }
    for name, outcomes in denied.items():
        for outcome in outcomes:
            assert (outcome.outcome, outcome.error_code) == (
                "denied_permission",
                "forbidden",
            ), name
    not_valid = [
        run_command(REVIEW, {**payloads[REVIEW], "note": "looked at it"}, manager),
        run_command(GIVEN, {**payloads[GIVEN], "method": "carrier pigeon"}, manager),
        run_command(RATIFIED, {**payloads[RATIFIED], "ratified_on": "soon"}, manager),
        run_command(SENT, {**payloads[SENT], "sent_to": ""}, manager),
    ]
    for outcome in not_valid:
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        )

    client = world.client("read_only")
    entries = _entries(client)
    set_company(company.id)

    def one_entry(name: str) -> dict[str, Any]:
        """The one entry of a command that was carried out."""
        (found,) = [
            entry
            for entry in entries.values()
            if entry["command_name"] == name and entry["outcome"] == "executed"
        ]
        return found

    # The fixture's four entries, each with its thing, which is the thing
    # of the entry of the command it reads as: two entries of one thing
    # read alike.
    for name in COMMANDS:
        assert one_entry(name)["thing"] == expected[name], name
        assert one_entry(READS_AS[name])["thing"] == expected[name], name
    # An entry a handler refused with a code of its own names its thing.
    for code, name in (
        ("already_reviewed", REVIEW),
        ("given_before_made", GIVEN),
        ("ratified_before_made", RATIFIED),
        ("sent_before_finalized", SENT),
    ):
        assert entries[str(refused[code].audit_id)]["thing"] == expected[name], code
    # So does one that was denied, for a member whose role may not and for
    # the system actor.
    for name, outcomes in denied.items():
        for outcome in outcomes:
            assert entries[str(outcome.audit_id)]["thing"] == expected[name], name
    # One refused as not valid names nothing.
    for outcome in not_valid:
        assert entries[str(outcome.audit_id)]["thing"] is None


@pytest.mark.django_db
def test_nothing_crosses_the_fence_and_nothing_is_guessed(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=R1-19 and work rule 7: an entry of one of the four whose
    payload names a row of another company, or no row, names nothing and
    holds no target: an id of a payload is never sent on unread, and a
    value that is no id never fails the reading;
    fails_when=an entry of one of the four that names the other company's
    reconciliation, packet or sheet, a row that does not exist, a row of
    another table of its own company, or holds a text that is no id, a
    number, no id at all or no object for a payload, has a thing; the
    other company's id stands anywhere in a thing of this company's log;
    the log fails to answer; or the other company's own entries name
    anything but its own rows;
    no_claim=the entries that name another company's row are of two
    kinds: a real call, which ends `not_found`, and an entry the test
    writes itself as carried out, which no command of the product leaves.
    The readings' own fence is the test of the tables.
    """
    a, b = world.company, two_companies.b
    manager = world.actors["manager"]
    # The other company's rows, by the name of the id each command takes.
    set_company(b.id)
    theirs = _fixtures_payloads(b)
    of_theirs = _fixtures_things(b)
    set_company(a.id)
    ours = _fixtures_payloads(a)
    for name in COMMANDS:
        assert theirs[name][ID_NAMES[name]] != ours[name][ID_NAMES[name]]

    # Real calls: the other company's row and a row that does not exist
    # both end `not_found`.
    called = []
    for name in COMMANDS:
        for row_id in (theirs[name][ID_NAMES[name]], str(MISSING)):
            outcome = run_command(name, {**ours[name], ID_NAMES[name]: row_id}, manager)
            assert (outcome.outcome, outcome.error_code) == (
                "rejected_invalid",
                "not_found",
            ), (name, row_id)
            called.append(str(outcome.audit_id))
    # Entries the test writes itself, as carried out: the other company's
    # row, no row, a row of another table of this company, and what is no
    # id at all.
    of_another_table = {
        REVIEW: str(a.bank_statement_id),
        GIVEN: str(a.association_ids[1]),
        RATIFIED: str(a.association_ids[1]),
        SENT: str(a.questionnaire_id),
    }
    written = []
    for name in COMMANDS:
        key = ID_NAMES[name]
        for held in (
            {**ours[name], key: theirs[name][key]},
            {**ours[name], key: str(MISSING)},
            {**ours[name], key: of_another_table[name]},
            {**ours[name], key: "not-an-id"},
            {**ours[name], key: 7},
            {**ours[name], key: None},
            {name_: value for name_, value in ours[name].items() if name_ != key},
            [theirs[name][key]],
            theirs[name][key],
        ):
            written.append(_insert(a.id, name, held))
    # And one of each that names this company's own row, so that the rule
    # is seen to answer for an entry written this way.
    own = {name: _insert(a.id, name, ours[name]) for name in COMMANDS}

    entries = _entries(world.client("read_only"))
    set_company(a.id)
    assert len(called) == 8 and len(written) == 36
    for entry_id in (*called, *written):
        assert entries[entry_id]["thing"] is None, entries[entry_id]
    expected = _fixtures_things(a)
    for name, entry_id in own.items():
        assert entries[entry_id]["thing"] == expected[name], name
    # The other company's ids stand in no thing of this company's log.
    all_things = json.dumps([entry["thing"] for entry in entries.values()])
    for name in COMMANDS:
        assert theirs[name][ID_NAMES[name]] not in all_things, name
    for row_id in (
        b.bank_account_id,
        b.board_packet_id,
        b.questionnaire_id,
        *b.association_ids,
    ):
        assert str(row_id) not in all_things

    # The other company reads its own rows, and nothing of this one's.
    their_client = ApiClient()
    assert their_client.login(b.admin_email).status_code == 200
    their_entries = _entries(their_client)
    assert not set(their_entries) & set(entries)
    for name in COMMANDS:
        (entry,) = [
            entry for entry in their_entries.values() if entry["command_name"] == name
        ]
        assert entry["thing"] == of_theirs[name], name


@pytest.mark.django_db
def test_a_page_of_reviews_reads_the_reconciliations_with_one_statement(
    world: World,
) -> None:
    """protects=R1-19 and work rule 6: a page of the log that holds twenty
    entries of `review_bank_reconciliation` for ten reconciliations, ten
    carried out and ten refused with `already_reviewed`, names each
    entry's reconciliation and reads the reconciliations with one
    statement, as a page of two does;
    fails_when=an entry of the twenty names another bank account, month or
    target than its reconciliation's statement's; more than one statement
    of the page names `bank_reconciliation`, as when the reconciliations
    are read once for each entry or once for each id; or the page of
    twenty sends another number of statements than the page of two;
    no_claim=ten statements of one bank account, of the first ten months
    of 2025, each with no line and reconciled by the admin; the two counts
    are made inside this test, on its own rows.
    """
    admin = world.admin
    accountant, manager = world.actors["accountant"], world.actors["manager"]
    books, accounts = banked_books(world, "operating_cash")
    account_id = accounts["operating_cash"]
    account_name = BankAccount.objects.values_list("name", flat=True).get(pk=account_id)
    months = [f"2025-{month:02d}" for month in range(1, 11)]
    reconciliations = {}
    for month in months:
        statement_id = quiet_statement(admin, account_id, "operating_cash", month)
        reconciliations[month] = reconcile(admin, statement_id)["reconciliation_id"]
    # Each is reviewed by the accountant, and then once more by the
    # manager, which is refused: twenty entries, the newest of the log.
    made: dict[str, tuple[str, str]] = {}
    for month, reconciliation_id in reconciliations.items():
        carried_out = run_command(REVIEW, review_payload(reconciliation_id), accountant)
        assert carried_out.outcome == "executed", carried_out
        again = run_command(REVIEW, review_payload(reconciliation_id), manager)
        assert (again.outcome, again.error_code) == (
            "rejected_invalid",
            "already_reviewed",
        )
        made[str(carried_out.audit_id)] = (month, "executed")
        made[str(again.audit_id)] = (month, "rejected_invalid")

    client = world.client("read_only")

    def page(limit: int) -> tuple[list[dict[str, Any]], list[str]]:
        """A page of the log's entries of the review, the newest first,
        and the statements the request ran."""
        with CaptureQueriesContext(connection) as captured:
            response = client.get(AUDIT, {"command_name": REVIEW, "limit": limit})
        assert response.status_code == 200, response.content
        set_company(world.company.id)
        items: list[dict[str, Any]] = response.json()["items"]
        return items, [entry["sql"] for entry in captured.captured_queries]

    of_two, statements_of_two = page(2)
    of_twenty, statements_of_twenty = page(20)
    assert len(of_two) == 2 and len(of_twenty) == 20
    # The twenty are the test's own, each naming its reconciliation: the
    # bank account and the month of that reconciliation's statement.
    assert {entry["id"] for entry in of_twenty} == set(made)
    for entry in of_twenty:
        month, outcome = made[entry["id"]]
        assert entry["outcome"] == outcome
        assert entry["thing"] == thing(
            "bank_month",
            name=account_name,
            period=month,
            target=thing_target(
                "bank",
                association_id=books.association_id,
                bank_account_id=account_id,
                period=month,
            ),
        ), entry["id"]
    assert [made[entry["id"]][1] for entry in of_twenty].count("executed") == 10
    assert len({entry["thing"]["period"] for entry in of_twenty}) == 10
    # One statement reads the reconciliations, for two entries and for
    # twenty, and the page of twenty sends as many statements as the page
    # of two.
    for statements in (statements_of_two, statements_of_twenty):
        assert len([sql for sql in statements if '"bank_reconciliation"' in sql]) == 1
    assert len(statements_of_twenty) == len(statements_of_two)


@pytest.mark.django_db
def test_a_proposal_of_each_of_the_four_reads_as_its_entry_reads(
    world: World,
) -> None:
    """protects=R1-19 and work rule 9: a proposal of one of the four,
    which no agent of the product makes, reads on Work as its entry reads
    in the Audit log: the same thing, by the one rule;
    fails_when=an agent's call of one of the four ends anything but
    `proposed`; its proposal on Work has no thing, another thing than the
    spec's table states for the row, or another than the entry that
    proposed it holds in the log; or its title is not the command's name;
    no_claim=the fixture's agent proposes at the default level, for the
    fixture's packet and sheet and for a reconciliation the accountant
    made here; that an approval carries the proposal out as the approver
    is the test of only a person.
    """
    company = world.company
    closed_id = company.association_ids[1]
    # A reconciliation that has no review yet: the accountant reconciles
    # the fixture's statement again.
    reconciliation_id = executed(
        "reconcile_bank_account",
        {"statement_id": str(company.bank_statement_id)},
        world.actors["accountant"],
    )["reconciliation_id"]
    payloads = {
        **_fixtures_payloads(company),
        REVIEW: review_payload(reconciliation_id),
    }
    expected = _fixtures_things(company)
    proposed = {}
    for name in COMMANDS:
        outcome = run_command(name, payloads[name], world.agent)
        assert outcome.outcome == "proposed", (name, outcome)
        assert outcome.result is not None
        proposed[name] = outcome

    client = world.client("read_only")
    on_work = {
        entry["title"]: entry
        for entry in items_of(queue(client, association_id=closed_id), "proposal")
        if entry["title"] in COMMANDS
    }
    entries = _entries(client)
    set_company(company.id)
    assert set(on_work) == set(COMMANDS)
    for name in COMMANDS:
        assert on_work[name]["thing"] == expected[name], name
        in_the_log = entries[str(proposed[name].audit_id)]
        assert in_the_log["outcome"] == "proposed"
        assert in_the_log["thing"] == on_work[name]["thing"], name

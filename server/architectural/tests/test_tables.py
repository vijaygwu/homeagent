"""The four tables of architectural requests, in the database itself
(criterion 1 of docs/specs/m2-3-architectural-requests.md, and criterion 1
of docs/specs/m4-8-architectural-request-agent.md for the reading's), with
rows written by raw SQL, around the commands. Every test is rolled back.
"""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import DatabaseError, IntegrityError, ProgrammingError, transaction

from architectural.models import KINDS, OUTCOMES
from architectural.tests.raw_rows import (
    ARCHITECTURAL_TABLES,
    decide_by_row,
    decision_row,
    found_columns,
    one_of_each,
    reading_row,
    request_row,
    source_text,
)
from assistant.tests.raw_rows import a_login, an_agent
from conftest import CompanyData, TwoCompanies
from correspondence.tests.raw_rows import insert
from correspondence.tests.support import run_sql
from inspections.tests.raw_rows import a_staff_member
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES

pytestmark = pytest.mark.django_db

CHANGES = {
    "architectural_request": "text = 'Another text.'",
    "architectural_decide_by": "day = DATE '2025-05-01'",
    "architectural_decision": "text = 'Another reason.'",
    "architectural_reading": "model = 'another'",
}
DECIDED = ("approved", "approved_with_conditions", "denied")


def _one(company: CompanyData) -> dict[str, UUID]:
    set_company(company.id)
    return one_of_each(company.id, company.association_ids[0], company.unit_ids[0])


def _refused(table: str, row: dict[str, Any], constraint: str) -> None:
    with pytest.raises(IntegrityError) as caught, transaction.atomic():
        insert(table, row)
        run_sql("SET CONSTRAINTS ALL IMMEDIATE")
    assert constraint in str(caught.value)


def _request(company: CompanyData, **columns: Any) -> UUID:
    """Another request of the company's first home."""
    return insert(
        "architectural_request",
        request_row(
            company.id,
            a_login(company.id),
            company.association_ids[0],
            company.unit_ids[0],
            **columns,
        ),
    )


def _decision(company: CompanyData, request_id: UUID, **columns: Any) -> dict[str, Any]:
    return decision_row(
        company.id,
        request_id,
        company.association_ids[0],
        a_staff_member(company.id),
        **columns,
    )


def _fields(company: CompanyData, outcome: str) -> dict[str, Any]:
    """The fields that go with an outcome."""
    decided = outcome in DECIDED
    return {
        "outcome": outcome,
        "decided_by": "board" if decided else None,
        "decided_on": "2025-03-20" if decided else None,
        "document_id": company.document_id if decided else None,
        "section_number": "1" if decided else None,
        "text": None if outcome in ("approved", "not_decided") else "As written.",
    }


def test_the_tables_are_fenced_with_force(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: a company reads and writes only its own
    requests, days and decisions;
    fails_when=a table is not fenced with FORCE, or one company reads, or
    writes a row for, the other;
    no_claim=the shared test of the fence covers every policy's text.
    """
    rows = {company.id: _one(company) for company in (two_companies.a, two_companies.b)}
    fenced = run_sql(
        "SELECT relname FROM pg_class WHERE relrowsecurity AND relforcerowsecurity "
        "AND relname = ANY(%s)",
        [list(ARCHITECTURAL_TABLES)],
    )
    assert {name for (name,) in fenced} == set(ARCHITECTURAL_TABLES)
    assert set(ARCHITECTURAL_TABLES) <= set(FENCED_TABLES)
    for company_id, made in rows.items():
        set_company(company_id)
        for table in ARCHITECTURAL_TABLES:
            assert run_sql(f"SELECT id FROM {table}") == [(made[table],)]
    # A's row cannot be written while B is set.
    a = two_companies.a
    set_company(a.id)
    row = request_row(a.id, a_login(a.id), a.association_ids[0], a.unit_ids[0])
    set_company(two_companies.b.id)
    with pytest.raises(ProgrammingError), transaction.atomic():
        insert("architectural_request", row)


@pytest.mark.parametrize("table", ARCHITECTURAL_TABLES)
def test_the_app_role_changes_and_deletes_nothing(
    two_companies: TwoCompanies, table: str
) -> None:
    """protects=criterion 1: the app role adds rows and no more;
    fails_when=an UPDATE, a DELETE or a TRUNCATE of a table is carried out;
    no_claim=the owner role is a later test's.
    """
    made = _one(two_companies.a)
    for statement in (
        f"UPDATE {table} SET {CHANGES[table]} WHERE id = %s",
        f"DELETE FROM {table} WHERE id = %s",
    ):
        with pytest.raises(ProgrammingError), transaction.atomic():
            run_sql(statement, [made[table]])
    with pytest.raises(ProgrammingError), transaction.atomic():
        run_sql(f"TRUNCATE {table} CASCADE")


def test_the_triggers_stand_for_every_role() -> None:
    """protects=criterion 1: the tables refuse an UPDATE, a DELETE and a
    TRUNCATE for every role, the owner role among them;
    fails_when=either trigger of a table is gone, is off, or runs on fewer
    of the three;
    no_claim=that the function raises is shown by the owner role's test.
    """
    found = run_sql(
        "SELECT tgrelid::regclass::text, tgname, tgtype::int, tgenabled::text "
        "FROM pg_trigger WHERE NOT tgisinternal AND tgrelid::regclass::text = ANY(%s)",
        [list(ARCHITECTURAL_TABLES)],
    )
    expected = set()
    for table in ARCHITECTURAL_TABLES:
        # Before each row, on delete and update; before the statement, on
        # truncate.
        expected.add((table, f"{table}_immutable", 1 + 2 + 8 + 16, "O"))
        expected.add((table, f"{table}_no_truncate", 2 + 32, "O"))
    assert set(found) == expected


@pytest.mark.django_db(databases=["default", "owner"])
def test_the_owner_role_is_refused_by_the_triggers() -> None:
    """protects=criterion 1: append-only for the owner role too;
    fails_when=the owner role updates, deletes or truncates a row;
    no_claim=the company is made here by raw SQL and rolled back.
    """
    company = UUID("01960000-0000-7000-8000-0000000000e7")
    run_sql("SELECT set_config('app.company_id', %s, true)", [str(company)], "owner")
    insert("company", {"id": company, "name": "Owner role requests"}, "owner")
    association = insert(
        "association",
        {"company_id": company, "name": "Raw", "kind": "hoa", "state": "TX"},
        "owner",
    )
    unit = insert(
        "unit",
        {
            "company_id": company,
            "association_id": association,
            "label": "1",
            "street": "1 Made-up Way",
            "city": "Springfield",
            "postal_code": "00000",
        },
        "owner",
    )
    made = one_of_each(company, association, unit, "owner")
    # A table with a foreign-key check still to come is not truncated at all.
    run_sql("SET CONSTRAINTS ALL IMMEDIATE", using="owner")
    for table in ARCHITECTURAL_TABLES:
        for statement in (
            f"UPDATE {table} SET {CHANGES[table]} WHERE id = '{made[table]}'",
            f"DELETE FROM {table} WHERE id = '{made[table]}'",
            f"TRUNCATE {', '.join(ARCHITECTURAL_TABLES)}",
        ):
            with (
                pytest.raises(DatabaseError, match="is append-only"),
                transaction.atomic(using="owner"),
            ):
                run_sql(statement, using="owner")


def test_the_records_of_a_request_are_one_line(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: one first record, each replaced by one other
    at most, and only by one of the same request, so exactly one stands;
    fails_when=a second first record, a second row that replaces the same
    one, a row that replaces another request's record, or itself, is
    stored;
    no_claim=what the command answers is test_decide.py's.
    """
    company = two_companies.a
    made = _one(company)
    request, first = made["architectural_request"], made["architectural_decision"]
    table = "architectural_decision"
    _refused(table, _decision(company, request), "architectural_decision_first_uniq")
    second = insert(table, _decision(company, request, replaces_id=first))
    _refused(
        table,
        _decision(company, request, replaces_id=first),
        "architectural_decision_replaces_uniq",
    )
    other = _request(company)
    _refused(
        table,
        _decision(company, other, replaces_id=second),
        "architectural_decision_replaces_id_same_request",
    )
    own = uuid4()
    _refused(
        table,
        _decision(company, request, id=own, replaces_id=own),
        "architectural_decision_replaces_earlier_check",
    )


def test_a_request_is_followed_once(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: a request is followed by one request or none;
    fails_when=a second one follows it, or a request follows itself;
    no_claim=whether it may be followed at all is the command's.
    """
    company = two_companies.a
    first = _one(company)["architectural_request"]
    _request(company, follows_id=first)
    own = uuid4()
    for columns, constraint in (
        ({"follows_id": first}, "architectural_request_follows_uniq"),
        ({"id": own, "follows_id": own}, "architectural_request_follows_earlier_check"),
    ):
        _refused(
            "architectural_request",
            request_row(
                company.id,
                a_login(company.id),
                company.association_ids[0],
                company.unit_ids[0],
                **columns,
            ),
            constraint,
        )


@pytest.mark.parametrize("outcome", OUTCOMES)
def test_the_fields_are_those_of_the_outcome(
    two_companies: TwoCompanies, outcome: str
) -> None:
    """protects=criterion 1: a decision holds who decided, the day, the
    document and the section, all four, and no other outcome one of them;
    and a text exactly where the outcome has one;
    fails_when=the right fields are refused, or a row with one field more
    or one field less is stored;
    no_claim=each field is changed alone.
    """
    company = two_companies.a
    made = _one(company)
    request, first = made["architectural_request"], made["architectural_decision"]
    right = _fields(company, outcome)
    given = _fields(company, "denied")
    for name in ("decided_by", "decided_on", "document_id", "section_number", "text"):
        changed = {**right, name: given[name] if right[name] is None else None}
        _refused(
            "architectural_decision",
            _decision(company, request, replaces_id=first, **changed),
            "architectural_decision_text_check"
            if name == "text"
            else "architectural_decision_decided_fields_check",
        )
    insert(
        "architectural_decision",
        _decision(company, request, replaces_id=first, **right),
    )
    fresh = _request(company)
    row = _decision(company, fresh, **right)
    if outcome == "not_decided":
        _refused(
            "architectural_decision", row, "architectural_decision_not_decided_check"
        )
    else:
        insert("architectural_decision", row)


def test_each_value_is_one_of_its_list_and_inside_its_length(
    two_companies: TwoCompanies,
) -> None:
    """protects=criterion 1: the kinds, the outcomes and who decided are
    lists, and each text is 1 to 2,000 characters;
    fails_when=a value outside is stored, or one at the limit is refused;
    no_claim=that spaces at the ends are taken off is the commands'.
    """
    company = two_companies.a
    request = _one(company)["architectural_request"]
    login, association, unit = (
        a_login(company.id),
        company.association_ids[0],
        company.unit_ids[0],
    )
    for columns, name in (
        ({"kind": "pool"}, "kind"),
        ({"text": ""}, "text"),
        ({"text": "a" * 2_001}, "text"),
    ):
        _refused(
            "architectural_request",
            request_row(company.id, login, association, unit, **columns),
            f"architectural_request_{name}_check",
        )
    for kind in KINDS:
        _request(company, kind=kind, text="a" * 2_000)
    fresh = _request(company)
    denied = _fields(company, "denied")
    for changed, name in (
        ({"outcome": "maybe"}, "outcome"),
        ({**denied, "decided_by": "staff"}, "decided_by"),
        ({"text": ""}, "text"),
        ({"text": "a" * 2_001}, "text"),
    ):
        _refused(
            "architectural_decision",
            _decision(company, fresh, **changed),
            f"architectural_decision_{name}_check",
        )
    insert("architectural_decision", _decision(company, fresh, text="a" * 2_000))
    # Two days for one request are two rows.
    insert(
        "architectural_decide_by",
        decide_by_row(company.id, request, association, a_staff_member(company.id)),
    )


def test_a_row_names_rows_of_its_own_association(two_companies: TwoCompanies) -> None:
    """protects=criterion 1: a request's home is a home of its association,
    and a day, a decision and its document are of the request's;
    fails_when=a row that names another association of the company is
    stored;
    no_claim=another company's rows are the next test's.
    """
    company = two_companies.a
    request = _one(company)["architectural_request"]
    fresh = _request(company)
    other = company.association_ids[1]
    staff = a_staff_member(company.id)
    _refused(
        "architectural_request",
        request_row(company.id, a_login(company.id), other, company.unit_ids[0]),
        "architectural_request_unit_id_same_association",
    )
    _refused(
        "architectural_decide_by",
        decide_by_row(company.id, request, other, staff),
        "architectural_decide_by_request_id_same_association",
    )
    _refused(
        "architectural_decision",
        decision_row(company.id, fresh, other, staff),
        "architectural_decision_request_id_same_association",
    )
    # A request of the second association, decided by the first's document.
    theirs = insert(
        "architectural_request",
        request_row(company.id, a_login(company.id), other, company.unit_ids[1]),
    )
    _refused(
        "architectural_decision",
        decision_row(company.id, theirs, other, staff, **_fields(company, "denied")),
        "architectural_decision_document_id_same_association",
    )


def test_a_row_names_rows_of_its_own_company(two_companies: TwoCompanies) -> None:
    """protects=criterion 1 and ledger rule 8: each reference is held
    together with the company;
    fails_when=a row names another company's login, home, request, record,
    document or staff member;
    no_claim=the shared test of the fence covers how each key is written.
    """
    a, b = two_companies.a, two_companies.b
    theirs = _one(b)
    their_login, their_staff = a_login(b.id), a_staff_member(b.id)
    ours = _one(a)
    fresh = _request(a)
    login, staff = a_login(a.id), a_staff_member(a.id)
    association, unit = a.association_ids[0], a.unit_ids[0]
    their_request = theirs["architectural_request"]
    rows = [
        (
            "architectural_request",
            request_row(a.id, their_login, association, unit),
        ),
        (
            "architectural_request",
            request_row(a.id, login, b.association_ids[0], b.unit_ids[0]),
        ),
        (
            "architectural_request",
            request_row(a.id, login, association, unit, follows_id=their_request),
        ),
        (
            "architectural_decide_by",
            decide_by_row(a.id, their_request, association, staff),
        ),
        (
            "architectural_decide_by",
            decide_by_row(a.id, fresh, association, their_staff),
        ),
        (
            "architectural_decision",
            decision_row(a.id, their_request, association, staff),
        ),
        ("architectural_decision", decision_row(a.id, fresh, association, their_staff)),
        (
            "architectural_decision",
            decision_row(
                a.id,
                ours["architectural_request"],
                association,
                staff,
                replaces_id=theirs["architectural_decision"],
            ),
        ),
        (
            "architectural_decision",
            decision_row(
                a.id,
                fresh,
                association,
                staff,
                **{**_fields(a, "denied"), "document_id": b.document_id},
            ),
        ),
    ]
    for table, row in rows:
        _refused(table, row, "violates foreign key constraint")


# --- What the agent read --------------------------------------------------------


def _reading(company: CompanyData, request_id: UUID, **columns: Any) -> dict[str, Any]:
    return reading_row(
        company.id,
        request_id,
        company.association_ids[0],
        an_agent(company.id),
        **columns,
    )


def test_a_request_is_read_once(two_companies: TwoCompanies) -> None:
    """protects=criterion 1 of m4-8: a request has at most one reading, and
    a proposal is one reading's;
    fails_when=a second reading of a request is stored, or two readings
    name one proposal;
    no_claim=what the command answers is test_log_reading.py's.
    """
    company = two_companies.a
    request = _one(company)["architectural_request"]
    _refused(
        "architectural_reading",
        _reading(company, request),
        "architectural_reading_request_uniq",
    )
    proposal = insert(
        "proposal",
        {
            "company_id": company.id,
            "association_id": company.association_ids[0],
            "command_name": "record_architectural_decide_by_day",
            "payload": "{}",
            "proposed_by_agent_id": an_agent(company.id),
            "reason": "suggest",
            "status": "pending",
        },
    )
    first, second = _request(company), _request(company)
    columns = found_columns(proposal_id=proposal)
    insert("architectural_reading", _reading(company, first, **columns))
    _refused(
        "architectural_reading",
        _reading(company, second, **columns),
        "architectural_reading_proposal_uniq",
    )


def test_a_reading_names_rows_of_its_own_association_and_company(
    two_companies: TwoCompanies,
) -> None:
    """protects=criterion 1 of m4-8 and ledger rule 8: a reading is of its
    request's association, and its request and its agent are its
    company's;
    fails_when=a row that names another association, or another company's
    request or agent, is stored;
    no_claim=a source is JSON and no foreign key: the command holds it to
    the association.
    """
    a, b = two_companies.a, two_companies.b
    their_request, their_agent = _one(b)["architectural_request"], an_agent(b.id)
    set_company(a.id)
    fresh, agent = _request(a), an_agent(a.id)
    association = a.association_ids[0]
    _refused(
        "architectural_reading",
        reading_row(a.id, fresh, a.association_ids[1], agent),
        "architectural_reading_request_id_same_association",
    )
    for row in (
        reading_row(a.id, their_request, association, agent),
        reading_row(a.id, fresh, association, their_agent),
    ):
        _refused("architectural_reading", row, "violates foreign key constraint")


def test_what_a_reading_holds_goes_together(two_companies: TwoCompanies) -> None:
    """protects=criterion 1 of m4-8, "The table": one that needs a person
    holds nothing found; a request that was read has a day or says why it
    has none; a day comes of a number of days, which comes of a sentence; a
    meaning and a party each come with a sentence; a quotation is 1 to 2,000
    characters; and only a day is proposed;
    fails_when=one of the rows below is stored, or a right one is refused;
    no_claim=each is changed alone; what is quoted is the command's.
    """
    company = two_companies.a
    set_company(company.id)
    fresh = _request(company)
    for changed, name in (
        ({"outcome": "read", "no_day": "no_limit"}, "usable"),
        ({"outcome": "maybe"}, "outcome"),
        ({"disposition": "bored"}, "disposition"),
        ({"given_read": True}, "nothing_read"),
        ({"limit_source": source_text()}, "nothing_read"),
        ({"dropped": '[{"part": "limit", "rule": "malformed"}]'}, "nothing_read"),
        ({"no_day": "no_limit"}, "nothing_read"),
        ({"input_tokens": -1}, "counts"),
        ({"model": ""}, "names"),
        (found_columns(day=None), "day"),
        (found_columns(no_day="no_limit"), "day"),
        (found_columns(limit_days=None), "day"),
        (found_columns(limit_days=366), "limit"),
        (found_columns(limit_source=source_text("")), "limit"),
        (found_columns(limit_source=source_text("a" * 2_001)), "limit"),
        (found_columns(limit_source=source_text(said="more")), "limit"),
        (found_columns(silence_means=None), "silence"),
        (found_columns(silence_means="perhaps"), "silence_means"),
        (found_columns(upkeep_source=None), "upkeep"),
        (found_columns(upkeep_who="nobody"), "upkeep_who"),
        (found_columns(given_read=False), "lists"),
        (found_columns(asked="{}"), "lists"),
    ):
        _refused(
            "architectural_reading",
            _reading(company, fresh, **changed),
            f"architectural_reading_{name}_check",
        )
    for right in (
        found_columns(),
        found_columns(limit_days=None, day=None, no_day="no_plain_days"),
        found_columns(limit_source=None, limit_days=None, day=None, no_day="no_limit"),
        found_columns(limit_source=source_text("a" * 2_000)),
        {"disposition": "call_failed", "sections_sent": 4},
    ):
        insert("architectural_reading", _reading(company, _request(company), **right))

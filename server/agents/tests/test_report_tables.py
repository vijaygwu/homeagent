"""The table of drafted board reports in the database itself (BR-6): it is
append-only for every role, it is fenced, a month is drafted once, and its
checks keep each outcome to the fields it has. Checked with rows written
by raw SQL, around the command."""

import json
from typing import Any
from uuid import UUID

import pytest
from django.db import (
    DataError,
    IntegrityError,
    NotSupportedError,
    ProgrammingError,
    transaction,
)

from agents.models import BoardReportDraft
from conftest import ApiClient, CompanyData, TwoCompanies
from ledger.tests.books import run_sql
from tenancy.context import set_company
from tenancy.tests.test_fence import FENCED_TABLES, SAME_COMPANY_REFERENCES

TABLE = "board_report_draft"
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e4")
STATEMENTS = [{"kind": "cash", "text": "Cash.", "figures": [], "bills": []}]


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _rows(using: str = "default") -> list[tuple[Any, ...]]:
    return run_sql(f"SELECT * FROM {TABLE} ORDER BY id", using=using)


def _insert(row: dict[str, Any], using: str = "default") -> UUID:
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {TABLE} ({columns}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    inserted: UUID = row_id
    return inserted


def _needs_person(
    company_id: UUID, association_id: UUID, period_id: Any, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "association_id": association_id,
        "period_id": period_id,
        "outcome": "needs_person",
        "disposition": "refused",
        "reason": "The model refused to write this month's report.",
        "proposal_id": None,
        "note": None,
        "statements": "[]",
        "figures_sha256": "0" * 64,
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }


def _drafted(
    company_id: UUID,
    association_id: UUID,
    period_id: Any,
    proposal_id: Any,
    **columns: Any,
) -> dict[str, Any]:
    return _needs_person(
        company_id,
        association_id,
        period_id,
        **{
            "outcome": "drafted",
            "disposition": None,
            "reason": None,
            "proposal_id": proposal_id,
            "note": "Cash.",
            "statements": json.dumps(STATEMENTS),
            **columns,
        },
    )


def _period(association_id: UUID, month: str = "2025-01") -> UUID:
    ((period_id,),) = run_sql(
        "SELECT id FROM ledger_period WHERE association_id = %s AND first_day = %s",
        [association_id, f"{month}-01"],
    )
    found: UUID = period_id
    return found


def _refused(constraint: str, row: dict[str, Any]) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        _insert(row)
    assert _constraint(error.value) == constraint, (constraint, row)


@pytest.mark.django_db
def test_the_fence_test_knows_the_table_and_the_fixture_holds_a_row(
    two_companies: TwoCompanies,
) -> None:
    """The table is among the fenced tables with one row for a company of
    the fixture, its three references are among the same-company ones, and
    that row is the fixture's: the second association's closed January
    2025, which needs a person."""
    assert FENCED_TABLES[TABLE] == ("company_id", 1)
    assert {
        (TABLE, "association_id", "association"),
        (TABLE, "period_id", "ledger_period"),
        (TABLE, "proposal_id", "proposal"),
    } <= SAME_COMPANY_REFERENCES
    for company in (two_companies.a, two_companies.b):
        set_company(company.id)
        (draft,) = BoardReportDraft.objects.all()
        assert draft.id == company.board_report_draft_id
        assert draft.association_id == company.association_ids[1]
        assert draft.period_id == _period(company.association_ids[1])
        assert (draft.outcome, draft.disposition) == ("needs_person", "refused")
        assert (draft.proposal_id, draft.note, draft.statements) == (None, None, [])
        assert draft.figures_sha256 == "0" * 64


@pytest.mark.django_db
def test_the_table_refuses_changes(two_companies: TwoCompanies) -> None:
    """protects=what the agent made of a month cannot be changed or removed
    through the database;
    fails_when=an update, a delete or a truncate is accepted from the app
    role;
    no_claim=the owner role is tried in the tests below; it can still drop
    a trigger.
    """
    set_company(two_companies.a.id)
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    stored = _rows()
    assert len(stored) == 1
    for sql in (
        f"UPDATE {TABLE} SET outcome = 'drafted'",
        f"UPDATE {TABLE} SET reason = 'changed'",
        f"UPDATE {TABLE} SET note = 'changed'",
        f"DELETE FROM {TABLE}",
        f"TRUNCATE {TABLE}",
    ):
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        BoardReportDraft.objects.update(reason="changed")
    with pytest.raises(ProgrammingError), transaction.atomic():
        BoardReportDraft.objects.all().delete()
    assert _rows() == stored
    granted = {
        str(privilege)
        for (privilege,) in run_sql(
            "SELECT privilege_type FROM information_schema.role_table_grants "
            "WHERE grantee = 'homeagent_app' AND table_name = %s",
            [TABLE],
        )
    }
    assert granted == {"SELECT", "INSERT"}


def _owner_row() -> UUID:
    """A company with one draft, written through the owner alias, which the
    fixtures' uncommitted rows are invisible to."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Report Management')",
        [OWNER_COMPANY],
        "owner",
    )
    ((association_id,),) = run_sql(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
        "owner",
    )
    ((period_id,),) = run_sql(
        "INSERT INTO ledger_period (company_id, association_id, first_day, "
        "last_day) VALUES (%s, %s, DATE '2025-01-01', DATE '2025-01-31') "
        "RETURNING id",
        [OWNER_COMPANY, association_id],
        "owner",
    )
    return _insert(_needs_person(OWNER_COMPANY, association_id, period_id), "owner")


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_update_or_delete_a_draft() -> None:
    """The owner role is refused an `UPDATE` and a `DELETE` by the table's
    trigger."""
    draft_id = _owner_row()
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    stored = _rows("owner")
    assert len(stored) == 1
    for sql in (
        f"UPDATE {TABLE} SET reason = 'changed' WHERE id = %s",
        f"DELETE FROM {TABLE} WHERE id = %s",
    ):
        with (
            pytest.raises(ProgrammingError, match=f"{TABLE} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [draft_id], "owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_table() -> None:
    """The owner role is refused a `TRUNCATE` by the table's trigger, alone
    and when a truncate of the months reaches it. No row is inserted here:
    a truncate in the transaction of an insert fails earlier, on pending
    trigger events."""
    for sql in (f"TRUNCATE {TABLE}", "TRUNCATE ledger_period CASCADE"):
        with (
            pytest.raises(
                (ProgrammingError, NotSupportedError), match="is append-only"
            ),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")


@pytest.mark.django_db
def test_the_table_keeps_each_outcome_to_its_fields(
    two_companies: TwoCompanies,
) -> None:
    """protects=a draft row is one the page and the commands can read: a
    drafted month has its proposal and its note, a month that needs a
    person has neither, and a month is drafted once;
    fails_when=a second draft of a month, a `drafted` row with no proposal
    or no note, a `needs_person` row with one, or an outcome outside the
    two is accepted;
    no_claim=rows written by raw SQL as the app role, for the fixture's
    company.
    """
    a = two_companies.a
    set_company(a.id)
    first, second = a.association_ids
    # The first association's ledger has an open January; the table itself
    # does not ask for a closed month, the command does.
    period = _period(first)
    proposal = a.proposal_id
    stored = _rows()

    def needs(**columns: Any) -> dict[str, Any]:
        return _needs_person(a.id, first, period, **columns)

    def drafted(**columns: Any) -> dict[str, Any]:
        return {**_drafted(a.id, first, period, proposal), **columns}

    # A second draft of the month the fixture drafted.
    _refused(
        "board_report_draft_association_period_uniq",
        _needs_person(a.id, second, _period(second)),
    )
    # A `drafted` row with no proposal, and one with no note.
    _refused("board_report_draft_proposal_check", drafted(proposal_id=None))
    _refused("board_report_draft_note_check", drafted(note=None))
    # A `needs_person` row with a proposal, and one with a note.
    _refused("board_report_draft_proposal_check", needs(proposal_id=proposal))
    _refused("board_report_draft_note_check", needs(note="A note."))
    # An outcome outside the two, in a row that breaks no other rule.
    _refused(
        "board_report_draft_outcome_check",
        needs(outcome="proposed", disposition=None, reason=None),
    )
    # The other fields of each outcome.
    _refused("board_report_draft_disposition_of_outcome_check", needs(disposition=None))
    _refused("board_report_draft_disposition_check", needs(disposition="blocked"))
    _refused("board_report_draft_reason_check", needs(reason=None))
    _refused("board_report_draft_reason_check", needs(reason="r" * 501))
    _refused(
        "board_report_draft_disposition_of_outcome_check",
        drafted(disposition="refused"),
    )
    _refused("board_report_draft_reason_check", drafted(reason="A reason."))
    # The note is held to the packet's limit.
    _refused("board_report_draft_note_check", drafted(note=""))
    _refused("board_report_draft_note_check", drafted(note="n" * 5_001))
    # The statements: an array, empty exactly when the month needs a
    # person, of seven at most.
    _refused("board_report_draft_statements_check", drafted(statements="[]"))
    _refused(
        "board_report_draft_statements_check", needs(statements=json.dumps(STATEMENTS))
    )
    _refused("board_report_draft_statements_check", needs(statements="{}"))
    _refused("board_report_draft_statements_check", needs(statements="null"))
    _refused(
        "board_report_draft_statements_check",
        drafted(statements=json.dumps(STATEMENTS * 8)),
    )
    _refused("board_report_draft_figures_sha256_check", needs(figures_sha256="abc"))
    _refused("board_report_draft_figures_sha256_check", needs(figures_sha256="G" * 64))
    _refused("board_report_draft_model_check", needs(model=""))
    _refused("board_report_draft_tokens_check", needs(input_tokens=-1))
    # A month of another association of the company.
    _refused(
        "board_report_draft_period_id_same_association",
        _needs_person(a.id, first, _period(second)),
    )
    with pytest.raises((IntegrityError, DataError)), transaction.atomic():
        _insert(needs(statements="not json"))
    assert _rows() == stored

    # What the rules allow goes in: a month that needs a person, and a
    # drafted one, each once.
    _insert(needs())
    _refused("board_report_draft_association_period_uniq", drafted())
    _insert(
        _drafted(a.id, first, _period(first, "2025-02"), proposal, note="n" * 5_000)
    )
    assert len(_rows()) == len(stored) + 2


@pytest.mark.django_db
def test_the_table_is_fenced(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=a company reads and writes only its own drafts;
    fails_when=a draft of another company is read by raw SQL or through
    the endpoint, or a row is written for another company or with another
    company's association, month or proposal;
    no_claim=the two companies of the fixture.
    """
    a, b = two_companies.a, two_companies.b

    def own(company: CompanyData) -> list[UUID]:
        set_company(company.id)
        return [row_id for (row_id,) in run_sql(f"SELECT id FROM {TABLE}")]

    assert own(a) == [a.board_report_draft_id]
    assert own(b) == [b.board_report_draft_id]
    set_company(None)
    assert run_sql(f"SELECT id FROM {TABLE}") == []

    # A row of another company: refused by the fence.
    set_company(a.id)
    theirs = _needs_person(b.id, b.association_ids[0], None)
    set_company(b.id)
    their_period = _period(b.association_ids[0])
    set_company(a.id)
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        _insert({**theirs, "period_id": their_period})
    # A row of this company that names the other company's association,
    # month or proposal: refused by the same-company references.
    own_period = _period(a.association_ids[0])
    _refused(
        "board_report_draft_association_id_same_company",
        _needs_person(a.id, b.association_ids[0], own_period),
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        _insert(_needs_person(a.id, a.association_ids[0], their_period))
    _refused(
        "board_report_draft_proposal_id_same_company",
        _drafted(a.id, a.association_ids[0], own_period, b.proposal_id),
    )

    # Through the endpoint each admin reads its own, and gets a 404 for the
    # other company's association.
    for company, other in ((a, b), (b, a)):
        set_company(None)
        client = ApiClient()
        assert client.login(company.admin_email).status_code == 200
        mine = client.get(
            f"/api/associations/{company.association_ids[1]}/board-report-drafts"
        )
        assert mine.status_code == 200
        assert [item["id"] for item in mine.json()["items"]] == [
            str(company.board_report_draft_id)
        ]
        theirs_response = client.get(
            f"/api/associations/{other.association_ids[1]}/board-report-drafts"
        )
        assert theirs_response.status_code == 404

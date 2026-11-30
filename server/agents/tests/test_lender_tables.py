"""The three tables of the lender questionnaire agent in the database
itself (A6-11): they are append-only for every role, they are fenced, a
questionnaire is drafted once and finalized once, and their checks keep a
row well formed. Checked with rows written by raw SQL, around the commands.
"""

import json
from typing import Any
from uuid import UUID

import pytest
from django.db import IntegrityError, NotSupportedError, ProgrammingError, transaction
from django.db.models import ProtectedError

from agents.models import (
    LenderQuestionnaire,
    QuestionnaireAnswerSheet,
    QuestionnaireDraft,
)
from conftest import ApiClient, CompanyData, TwoCompanies
from ledger.tests.books import run_sql
from tenancy.context import set_company

LENDER_TABLES = (
    "lender_questionnaire",
    "questionnaire_draft",
    "questionnaire_answer_sheet",
)
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e6")
ANSWERS = [
    {"question": 1, "label": "not_found", "answer": "No.", "value": None, "sources": []}
]


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _rows(using: str = "default") -> dict[str, list[tuple[Any, ...]]]:
    return {
        table: run_sql(f"SELECT * FROM {table} ORDER BY id", using=using)
        for table in LENDER_TABLES
    }


def _insert(table: str, row: dict[str, Any], using: str = "default") -> UUID:
    columns = ", ".join(row)
    marks = ", ".join(["%s"] * len(row))
    ((row_id,),) = run_sql(
        f"INSERT INTO {table} ({columns}) VALUES ({marks}) RETURNING id",
        list(row.values()),
        using,
    )
    inserted: UUID = row_id
    return inserted


def _questionnaire(
    company_id: UUID, association_id: UUID, unit_id: UUID, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "association_id": association_id,
        "unit_id": unit_id,
        "lender_name": "Tessway Mortgage",
        "received_date": "2025-02-10",
        "questions": json.dumps(["How many units are in the project?"]),
        "received_by_type": "system",
        "received_by_id": None,
        **columns,
    }


def _draft(
    company_id: UUID,
    questionnaire_id: UUID,
    agent_id: UUID,
    period_id: Any,
    **columns: Any,
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "questionnaire_id": questionnaire_id,
        "agent_id": agent_id,
        "as_of_period_id": period_id,
        "outcome": "needs_person",
        "disposition": "refused",
        "proposal_id": None,
        "reason": "the model declined to answer",
        "unusable": "[]",
        "model": "stand-in",
        "prompt_version": "stand-in",
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        **columns,
    }


def _sheet(
    company_id: UUID, questionnaire_id: UUID, period_id: Any, **columns: Any
) -> dict[str, Any]:
    return {
        "company_id": company_id,
        "questionnaire_id": questionnaire_id,
        "as_of_period_id": period_id,
        "answers": json.dumps(ANSWERS),
        "finalized_by_type": "system",
        "finalized_by_id": None,
        **columns,
    }


def _closed_january(company: CompanyData) -> UUID:
    """The closed January 2025 of a fixture company's second association."""
    ((period_id,),) = run_sql(
        "SELECT id FROM ledger_period WHERE association_id = %s AND first_day = "
        "DATE '2025-01-01'",
        [company.association_ids[1]],
    )
    found: UUID = period_id
    return found


def _refused(constraint: str, table: str, row: dict[str, Any]) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        _insert(table, row)
    assert _constraint(error.value) == constraint, (constraint, row)


# --- Append-only ---------------------------------------------------------------------


@pytest.mark.django_db
def test_questionnaire_tables_refuse_changes(two_companies: TwoCompanies) -> None:
    """protects=what a lender was told cannot be changed or damaged through
    the database;
    fails_when=an update, a delete, a truncate or a row outside the rules
    is accepted;
    no_claim=the owner role can still drop a trigger.
    """
    set_company(two_companies.a.id)
    assert run_sql("SELECT current_user") == [("homeagent_app",)]
    stored = _rows()
    assert all(len(rows) == 1 for rows in stored.values())
    attempts = [
        "UPDATE lender_questionnaire SET questions = '[\"changed\"]'",
        "UPDATE lender_questionnaire SET lender_name = 'changed'",
        "DELETE FROM lender_questionnaire",
        "TRUNCATE lender_questionnaire",
        "TRUNCATE lender_questionnaire CASCADE",
        "UPDATE questionnaire_draft SET outcome = 'proposed'",
        "UPDATE questionnaire_draft SET reason = 'changed'",
        "DELETE FROM questionnaire_draft",
        "TRUNCATE questionnaire_draft",
        "UPDATE questionnaire_answer_sheet SET answers = '[]'",
        "UPDATE questionnaire_answer_sheet SET finalized_by_id = NULL",
        "DELETE FROM questionnaire_answer_sheet",
        "TRUNCATE questionnaire_answer_sheet",
        (
            "TRUNCATE lender_questionnaire, questionnaire_draft, "
            "questionnaire_answer_sheet"
        ),
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        LenderQuestionnaire.objects.update(lender_name="changed")
    with pytest.raises(ProgrammingError), transaction.atomic():
        QuestionnaireDraft.objects.update(reason="changed")
    with pytest.raises(ProgrammingError), transaction.atomic():
        QuestionnaireAnswerSheet.objects.update(answers=[])
    # Nothing references a draft, so the ORM gets as far as the database.
    with pytest.raises(ProgrammingError), transaction.atomic():
        QuestionnaireDraft.objects.all().delete()
    # The fixture's record that the sheet was sent references the fixture's
    # sheet (docs/specs/r1-who-checked-and-what-was-sent.md), so the ORM
    # refuses the delete before the database is asked.
    with pytest.raises(ProtectedError), transaction.atomic():
        QuestionnaireAnswerSheet.objects.all().delete()
    assert _rows() == stored
    # A row outside the rules is refused as well: a second answer sheet for
    # the fixture's questionnaire.
    _refused(
        "questionnaire_answer_sheet_questionnaire_uniq",
        "questionnaire_answer_sheet",
        _sheet(
            two_companies.a.id,
            two_companies.a.questionnaire_id,
            _closed_january(two_companies.a),
        ),
    )
    assert _rows() == stored


@pytest.mark.django_db
def test_the_app_role_holds_select_and_insert_alone_on_the_three() -> None:
    """What the migration leaves the app role on the three tables: SELECT
    and INSERT, and nothing else."""
    for table in LENDER_TABLES:
        granted = {
            str(privilege)
            for (privilege,) in run_sql(
                "SELECT privilege_type FROM information_schema.role_table_grants "
                "WHERE grantee = 'homeagent_app' AND table_name = %s",
                [table],
            )
        }
        assert granted == {"SELECT", "INSERT"}, table


def _owner_rows() -> dict[str, UUID]:
    """A company with one questionnaire, its draft and its answer sheet,
    written through the owner alias, which the fixtures' uncommitted rows
    are invisible to."""
    set_company(OWNER_COMPANY, using="owner")
    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Lender Management')",
        [OWNER_COMPANY],
        "owner",
    )
    ((agent_id,),) = run_sql(
        "INSERT INTO agent (company_id, name) VALUES (%s, 'Owner agent') RETURNING id",
        [OWNER_COMPANY],
        "owner",
    )
    ((association_id,),) = run_sql(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
        "owner",
    )
    ((unit_id,),) = run_sql(
        "INSERT INTO unit (company_id, association_id, label, street, city, "
        "postal_code) VALUES (%s, %s, '1', '1 Owner Way', 'Springfield', '00000') "
        "RETURNING id",
        [OWNER_COMPANY, association_id],
        "owner",
    )
    ((period_id,),) = run_sql(
        "INSERT INTO ledger_period (company_id, association_id, first_day, "
        "last_day) VALUES (%s, %s, DATE '2025-01-01', DATE '2025-01-31') "
        "RETURNING id",
        [OWNER_COMPANY, association_id],
        "owner",
    )
    questionnaire_id = _insert(
        "lender_questionnaire",
        _questionnaire(OWNER_COMPANY, association_id, unit_id),
        "owner",
    )
    draft_id = _insert(
        "questionnaire_draft",
        _draft(OWNER_COMPANY, questionnaire_id, agent_id, period_id),
        "owner",
    )
    sheet_id = _insert(
        "questionnaire_answer_sheet",
        _sheet(OWNER_COMPANY, questionnaire_id, period_id),
        "owner",
    )
    return {
        "lender_questionnaire": questionnaire_id,
        "questionnaire_draft": draft_id,
        "questionnaire_answer_sheet": sheet_id,
    }


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_update_or_delete_a_questionnaire_row() -> None:
    """The owner role is refused an `UPDATE` and a `DELETE` on the three
    tables by their triggers."""
    ids = _owner_rows()
    assert run_sql("SELECT current_user", using="owner") == [("homeagent_owner",)]
    stored = _rows("owner")
    assert all(len(rows) == 1 for rows in stored.values())
    statements = [
        (
            "lender_questionnaire",
            "UPDATE lender_questionnaire SET lender_name = 'changed' WHERE id = %s",
        ),
        ("lender_questionnaire", "DELETE FROM lender_questionnaire WHERE id = %s"),
        (
            "questionnaire_draft",
            "UPDATE questionnaire_draft SET reason = 'changed' WHERE id = %s",
        ),
        ("questionnaire_draft", "DELETE FROM questionnaire_draft WHERE id = %s"),
        (
            "questionnaire_answer_sheet",
            "UPDATE questionnaire_answer_sheet SET answers = '[]' WHERE id = %s",
        ),
        (
            "questionnaire_answer_sheet",
            "DELETE FROM questionnaire_answer_sheet WHERE id = %s",
        ),
    ]
    for table, sql in statements:
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [ids[table]], "owner")
    assert _rows("owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_a_questionnaire_table() -> None:
    """The owner role is refused a `TRUNCATE` of each table by its trigger.
    No row is inserted here: a truncate in the transaction of an insert
    fails earlier, on pending trigger events."""
    by_trigger = [
        ("questionnaire_draft", "TRUNCATE questionnaire_draft"),
        (
            "questionnaire_answer_sheet",
            "TRUNCATE questionnaire_answer_sheet, answer_sheet_delivery",
        ),
        (
            "lender_questionnaire",
            (
                "TRUNCATE lender_questionnaire, questionnaire_draft, "
                "questionnaire_answer_sheet, answer_sheet_delivery"
            ),
        ),
        ("lender_questionnaire", "TRUNCATE lender_questionnaire CASCADE"),
    ]
    for table, sql in by_trigger:
        with (
            pytest.raises(ProgrammingError, match=f"{table} is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # A questionnaire is referenced by its draft and its sheet, so
    # PostgreSQL refuses to truncate the questionnaires alone before it
    # asks any trigger.
    with (
        pytest.raises(NotSupportedError, match="foreign key"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE lender_questionnaire", using="owner")
    # And an answer sheet is referenced by the record that it was sent, so
    # the sheets alone are refused in the same way.
    with (
        pytest.raises(NotSupportedError, match="foreign key"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE questionnaire_answer_sheet", using="owner")


@pytest.mark.django_db
def test_the_three_tables_have_their_append_only_triggers_and_their_fence() -> None:
    """Each table has its two triggers, enabled, on the function that
    raises for every role, and its fence is forced."""
    found = {
        (str(table), str(name), str(enabled), str(function))
        for table, name, enabled, function in run_sql(
            "SELECT c.relname, t.tgname, t.tgenabled, p.proname FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid "
            "WHERE NOT t.tgisinternal AND c.relname = ANY(%s)",
            [list(LENDER_TABLES)],
        )
    }
    assert found == {
        (table, f"{table}_{suffix}", "O", "agents_append_only")
        for table in LENDER_TABLES
        for suffix in ("immutable", "no_truncate")
    }
    fenced = run_sql(
        "SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class "
        "WHERE relname = ANY(%s) ORDER BY relname",
        [list(LENDER_TABLES)],
    )
    assert fenced == [(table, True, True) for table in sorted(LENDER_TABLES)]


# --- The fence -----------------------------------------------------------------------


@pytest.mark.django_db
def test_each_company_reads_only_its_own_questionnaires(
    two_companies: TwoCompanies,
) -> None:
    """With two companies that each hold a questionnaire, a draft and an
    answer sheet, each reads only its own through the endpoints and by raw
    SQL, and a row of another company cannot be written."""
    a, b = two_companies.a, two_companies.b
    for mine, other in ((a, b), (b, a)):
        set_company(mine.id)
        assert run_sql("SELECT id FROM lender_questionnaire") == [
            (mine.questionnaire_id,)
        ]
        assert run_sql("SELECT id FROM questionnaire_draft") == [
            (mine.questionnaire_draft_id,)
        ]
        assert run_sql("SELECT id FROM questionnaire_answer_sheet") == [
            (mine.answer_sheet_id,)
        ]
        assert run_sql(
            "SELECT count(*) FROM lender_questionnaire WHERE id = %s",
            [other.questionnaire_id],
        ) == [(0,)]
        # Through the endpoints.
        client = ApiClient()
        assert client.login(mine.admin_email).status_code == 200
        listed = client.get("/api/lender-questionnaires").json()
        assert [item["id"] for item in listed["items"]] == [str(mine.questionnaire_id)]
        own = client.get(f"/api/lender-questionnaires/{mine.questionnaire_id}")
        assert own.status_code == 200
        assert own.json()["answer_sheet"]["id"] == str(mine.answer_sheet_id)
        assert (
            client.get(
                f"/api/lender-questionnaires/{other.questionnaire_id}"
            ).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/associations/{other.association_ids[1]}/questionnaire-options"
            ).status_code
            == 404
        )
    # A row of another company is refused by the fence itself, and a row
    # that names another company's rows by its same-company references.
    set_company(a.id)
    january = _closed_january(a)
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        _insert(
            "lender_questionnaire",
            _questionnaire(b.id, b.association_ids[1], b.unit_ids[1]),
        )
    _refused(
        "lender_questionnaire_association_id_same_company",
        "lender_questionnaire",
        _questionnaire(a.id, b.association_ids[1], a.unit_ids[1]),
    )
    _refused(
        "lender_questionnaire_unit_id_same_company",
        "lender_questionnaire",
        _questionnaire(a.id, a.association_ids[1], b.unit_ids[1]),
    )
    questionnaire_id = _insert(
        "lender_questionnaire",
        _questionnaire(a.id, a.association_ids[1], a.unit_ids[1]),
    )
    set_company(b.id)
    other_january = _closed_january(b)
    set_company(a.id)
    for constraint, row in (
        (
            "questionnaire_draft_questionnaire_id_same_company",
            _draft(a.id, b.questionnaire_id, a.agent_id, january),
        ),
        (
            "questionnaire_draft_agent_id_same_company",
            _draft(a.id, questionnaire_id, b.agent_id, january),
        ),
        (
            "questionnaire_draft_as_of_period_id_same_company",
            _draft(a.id, questionnaire_id, a.agent_id, other_january),
        ),
        (
            "questionnaire_draft_proposal_id_same_company",
            _draft(
                a.id,
                questionnaire_id,
                a.agent_id,
                january,
                outcome="proposed",
                disposition="drafted",
                proposal_id=b.proposal_id,
                reason=None,
            ),
        ),
    ):
        _refused(constraint, "questionnaire_draft", row)
    for constraint, row in (
        (
            "questionnaire_answer_sheet_questionnaire_id_same_company",
            _sheet(a.id, b.questionnaire_id, january),
        ),
        (
            "questionnaire_answer_sheet_as_of_period_id_same_company",
            _sheet(a.id, questionnaire_id, other_january),
        ),
    ):
        _refused(constraint, "questionnaire_answer_sheet", row)


# --- What the database refuses -------------------------------------------------------


@pytest.mark.django_db
def test_the_database_refuses_a_questionnaire_outside_the_rules(
    two_companies: TwoCompanies,
) -> None:
    """`questions` that is not an array, an empty array, and one of 21 are
    refused, and so are a lender's name outside its length and an actor
    whose id does not go with its type."""
    a = two_companies.a
    set_company(a.id)

    def questionnaire(**columns: Any) -> dict[str, Any]:
        return _questionnaire(a.id, a.association_ids[1], a.unit_ids[1], **columns)

    for constraint, columns in (
        ("lender_questionnaire_questions_check", {"questions": '"one question"'}),
        ("lender_questionnaire_questions_check", {"questions": '{"1": "one"}'}),
        ("lender_questionnaire_questions_check", {"questions": "null"}),
        ("lender_questionnaire_questions_check", {"questions": "[]"}),
        (
            "lender_questionnaire_questions_check",
            {"questions": json.dumps([f"Question {n}?" for n in range(21)])},
        ),
        ("lender_questionnaire_lender_name_check", {"lender_name": ""}),
        ("lender_questionnaire_lender_name_check", {"lender_name": "L" * 201}),
        (
            "lender_questionnaire_received_by_type_check",
            {"received_by_type": "owner", "received_by_id": a.admin_id},
        ),
        (
            "lender_questionnaire_received_by_id_check",
            {"received_by_type": "staff", "received_by_id": None},
        ),
        (
            "lender_questionnaire_received_by_id_check",
            {"received_by_type": "system", "received_by_id": a.admin_id},
        ),
    ):
        _refused(constraint, "lender_questionnaire", questionnaire(**columns))
    with pytest.raises(IntegrityError), transaction.atomic():
        _insert("lender_questionnaire", questionnaire(questions=None))
    # What is inside the rules is taken: one question, twenty, a name of
    # 200, and a staff member with an id.
    _insert("lender_questionnaire", questionnaire(lender_name="L" * 200))
    _insert(
        "lender_questionnaire",
        questionnaire(
            questions=json.dumps([f"Question {n}?" for n in range(20)]),
            received_by_type="staff",
            received_by_id=a.admin_id,
        ),
    )


@pytest.mark.django_db
def test_the_database_refuses_a_draft_whose_fields_do_not_go_together(
    two_companies: TwoCompanies,
) -> None:
    """A second draft of one questionnaire, a draft whose outcome and
    disposition do not go together, one with both a proposal and a reason,
    one with no month, and one that needs a person with a non-empty
    `unusable` are each refused by the database."""
    a = two_companies.a
    set_company(a.id)
    january = _closed_january(a)
    questionnaire_id = _insert(
        "lender_questionnaire",
        _questionnaire(a.id, a.association_ids[1], a.unit_ids[1]),
    )

    def draft(**columns: Any) -> dict[str, Any]:
        return _draft(a.id, questionnaire_id, a.agent_id, january, **columns)

    proposed = {
        "outcome": "proposed",
        "disposition": "drafted",
        "proposal_id": a.proposal_id,
        "reason": None,
    }
    one_set_aside = json.dumps([{"question": 1, "rule": "uncited_value"}])
    # The outcome and the disposition do not go together.
    for disposition in ("invalid_answer", "too_large", "refused", "blocked"):
        _refused(
            "questionnaire_draft_drafted_check",
            "questionnaire_draft",
            draft(**{**proposed, "disposition": disposition}),
        )
    _refused(
        "questionnaire_draft_drafted_check",
        "questionnaire_draft",
        draft(disposition="drafted"),
    )
    # Both a proposal and a reason; neither; a proposal with a draft that
    # needs a person.
    _refused(
        "questionnaire_draft_reason_check",
        "questionnaire_draft",
        draft(**{**proposed, "reason": "the model declined to answer"}),
    )
    _refused(
        "questionnaire_draft_reason_check", "questionnaire_draft", draft(reason=None)
    )
    _refused(
        "questionnaire_draft_proposal_check",
        "questionnaire_draft",
        draft(proposal_id=a.proposal_id),
    )
    _refused(
        "questionnaire_draft_proposal_check",
        "questionnaire_draft",
        draft(**{**proposed, "proposal_id": None}),
    )
    # No month.
    with pytest.raises(IntegrityError, match="as_of_period_id"), transaction.atomic():
        _insert("questionnaire_draft", draft(as_of_period_id=None))
    # A draft that needs a person with an answer set aside, and an
    # `unusable` that is no array.
    _refused(
        "questionnaire_draft_unusable_check",
        "questionnaire_draft",
        draft(unusable=one_set_aside),
    )
    for unusable in ("{}", "null", '"none"'):
        _refused(
            "questionnaire_draft_unusable_check",
            "questionnaire_draft",
            draft(**{**proposed, "unusable": unusable}),
        )
    for constraint, columns in (
        ("questionnaire_draft_reason_check", {"reason": ""}),
        ("questionnaire_draft_reason_check", {"reason": "r" * 501}),
        ("questionnaire_draft_outcome_check", {"outcome": "approved"}),
        ("questionnaire_draft_disposition_check", {"disposition": "declined"}),
        ("questionnaire_draft_tokens_check", {"input_tokens": -1}),
        ("questionnaire_draft_tokens_check", {"output_tokens": -1}),
        ("questionnaire_draft_tokens_check", {"cache_read_tokens": -1}),
        ("questionnaire_draft_tokens_check", {"cache_write_tokens": -1}),
        ("questionnaire_draft_model_check", {"model": ""}),
        ("questionnaire_draft_model_check", {"prompt_version": ""}),
    ):
        _refused(constraint, "questionnaire_draft", draft(**columns))

    # Both well-formed shapes are taken, and a questionnaire is drafted
    # once, whoever drafts it the second time and whatever the draft says.
    _insert("questionnaire_draft", draft(**{**proposed, "unusable": one_set_aside}))
    _refused("questionnaire_draft_questionnaire_uniq", "questionnaire_draft", draft())
    another_agent = _insert("agent", {"company_id": a.id, "name": "Another agent"})
    _refused(
        "questionnaire_draft_questionnaire_uniq",
        "questionnaire_draft",
        _draft(a.id, questionnaire_id, another_agent, january, model="m"),
    )
    other = _insert(
        "lender_questionnaire",
        _questionnaire(a.id, a.association_ids[1], a.unit_ids[1]),
    )
    _insert(
        "questionnaire_draft",
        _draft(a.id, other, a.agent_id, january, reason="r" * 500),
    )


@pytest.mark.django_db
def test_the_database_keeps_a_drafts_calls_from_one_to_three(
    two_companies: TwoCompanies,
) -> None:
    """protects=every draft row says how many replies were asked for it,
    and a row written without the number, as every row written before the
    runner asked again was, reads 1;
    fails_when=a row inserted without `calls` reads anything but 1, or the
    database takes 0, 4 or no number at all;
    no_claim=rows written by raw SQL as the app role; the migration's
    reverse is not run here. (S2-11)
    """
    a = two_companies.a
    set_company(a.id)
    january = _closed_january(a)

    def draft(**columns: Any) -> dict[str, Any]:
        """A draft of a questionnaire of its own."""
        questionnaire_id = _insert(
            "lender_questionnaire",
            _questionnaire(a.id, a.association_ids[1], a.unit_ids[1]),
        )
        return _draft(a.id, questionnaire_id, a.agent_id, january, **columns)

    def calls_of(draft_id: UUID) -> list[tuple[Any, ...]]:
        return run_sql(
            "SELECT calls FROM questionnaire_draft WHERE id = %s", [draft_id]
        )

    # The fixture's draft was logged by a call that names no number.
    assert calls_of(a.questionnaire_draft_id) == [(1,)]
    # A row inserted without `calls` is given 1 by the database.
    unnamed = draft()
    assert "calls" not in unnamed
    assert calls_of(_insert("questionnaire_draft", unnamed)) == [(1,)]
    for calls in (1, 2, 3):
        assert calls_of(_insert("questionnaire_draft", draft(calls=calls))) == [
            (calls,)
        ]
    for calls in (0, 4, -1, 32_767):
        _refused(
            "questionnaire_draft_calls_check",
            "questionnaire_draft",
            draft(calls=calls),
        )
    with pytest.raises(IntegrityError, match="calls"), transaction.atomic():
        _insert("questionnaire_draft", draft(calls=None))
    # The column as the migration made it.
    assert run_sql(
        "SELECT data_type, column_default, is_nullable FROM "
        "information_schema.columns WHERE table_name = 'questionnaire_draft' "
        "AND column_name = 'calls'"
    ) == [("smallint", "1", "NO")]


@pytest.mark.django_db
def test_the_database_refuses_a_second_answer_sheet(
    two_companies: TwoCompanies,
) -> None:
    """A second answer sheet for one questionnaire is refused, and so are
    answers that are no array or hold no answer, a sheet with no month, and
    an actor whose id does not go with its type."""
    a = two_companies.a
    set_company(a.id)
    january = _closed_january(a)
    questionnaire_id = _insert(
        "lender_questionnaire",
        _questionnaire(a.id, a.association_ids[1], a.unit_ids[1]),
    )

    def sheet(**columns: Any) -> dict[str, Any]:
        return _sheet(a.id, questionnaire_id, january, **columns)

    for constraint, columns in (
        ("questionnaire_answer_sheet_answers_check", {"answers": "{}"}),
        ("questionnaire_answer_sheet_answers_check", {"answers": "null"}),
        ("questionnaire_answer_sheet_answers_check", {"answers": "[]"}),
        (
            "questionnaire_answer_sheet_answers_check",
            {"answers": json.dumps(ANSWERS * 21)},
        ),
        (
            "questionnaire_answer_sheet_finalized_by_type_check",
            {"finalized_by_type": "lender", "finalized_by_id": a.admin_id},
        ),
        (
            "questionnaire_answer_sheet_finalized_by_id_check",
            {"finalized_by_type": "staff", "finalized_by_id": None},
        ),
        (
            "questionnaire_answer_sheet_finalized_by_id_check",
            {"finalized_by_type": "system", "finalized_by_id": a.admin_id},
        ),
    ):
        _refused(constraint, "questionnaire_answer_sheet", sheet(**columns))
    with pytest.raises(IntegrityError, match="as_of_period_id"), transaction.atomic():
        _insert("questionnaire_answer_sheet", sheet(as_of_period_id=None))

    _insert(
        "questionnaire_answer_sheet",
        sheet(finalized_by_type="staff", finalized_by_id=a.admin_id),
    )
    _refused(
        "questionnaire_answer_sheet_questionnaire_uniq",
        "questionnaire_answer_sheet",
        sheet(),
    )
    _refused(
        "questionnaire_answer_sheet_questionnaire_uniq",
        "questionnaire_answer_sheet",
        sheet(answers=json.dumps(ANSWERS * 2)),
    )

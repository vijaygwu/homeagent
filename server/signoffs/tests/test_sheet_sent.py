"""An answer sheet sent to the lender, in process and over HTTP (R1-7):
what the command stores, who may call it, what a payload must hold, and
that only a sheet can be named.

The days are in test_days.py, that only a person records in
test_only_a_person.py, and the table itself in test_tables.py.
"""

import datetime
import json
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import (
    ROLES,
    World,
    audit_entry_of,
    post_command,
    table_counts,
)
from agents.models import QuestionnaireAnswerSheet
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from signoffs.models import AnswerSheetDelivery
from signoffs.tests.support import (
    SENT,
    SENT_METHODS,
    finalized_on,
    run_sql,
    sent_payload,
    signoff_rows,
)
from tenancy.context import set_company

MISSING = "01960000-0000-7000-8000-00000000dead"
TABLE = "answer_sheet_delivery"
# Who may say that a sheet went out: who may finalize one.
MAY_RECORD = ("admin", "manager")
# A day that is no day, as a payload may come to hold one.
BAD_DAYS = (
    "2026-02-31",
    "2026-13-01",
    "today",
    "",
    "20260101",
    "2026-1-1",
    "2026-01-01T00:00:00Z",
    20260101,
    None,
)


def _stored(row_id: str | UUID) -> dict[str, Any]:
    """One row as it is stored, by the names of its columns, but for its
    id and the time it was written."""
    ((row,),) = run_sql(
        f"SELECT to_jsonb(r) - 'id' - 'created_at' FROM {TABLE} r WHERE id = %s",
        [row_id],
    )
    stored: dict[str, Any] = json.loads(row) if isinstance(row, str) else row
    return stored


def _state() -> tuple[Any, ...]:
    """Everything a refused call must leave as it was: every row of the
    four tables, and the row counts of every table but the audit log."""
    counts = table_counts()
    del counts["audit_entry"]
    return (signoff_rows(), counts)


def _sheet_rows() -> list[tuple[Any, ...]]:
    """Every answer sheet of the company that is set, as stored, with its
    answers as the text the database holds."""
    return run_sql(
        "SELECT id, created_at, company_id, questionnaire_id, as_of_period_id, "
        "answers::text, finalized_by_type, finalized_by_id "
        "FROM questionnaire_answer_sheet ORDER BY id"
    )


# --- What is stored, and who may record ---------------------------------------


@pytest.mark.django_db
def test_an_admin_and_a_manager_record_a_sheet_sent(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=R1-7: an admin and a manager each record that an answer
    sheet was sent to the lender, and the row holds the sheet, the day,
    the way, to whom and the caller, and nothing else; an accountant and a
    read-only member record none;
    fails_when=an admin or a manager is refused, or an accountant's or a
    read-only member's call is carried out, in process or over HTTP; a
    field is changed or lost; the text of to whom is stored with the space
    it was given with; the caller is not the one stored; one of the four
    ways is refused; a second record of one sheet is refused and not
    stored as a new row; or the sheet itself is changed;
    no_claim=the fixture's answer sheet of company A, which holds the
    fixture's own delivery before the test begins; the day is the UTC day
    the sheet was finalized, read from its row.
    """
    sheet_id = world.company.answer_sheet_id
    company_id = str(world.company.id)
    day = finalized_on(sheet_id).isoformat()
    sheets = _sheet_rows()
    before = signoff_rows()
    # The fixture recorded one delivery of this sheet, as the admin.
    assert len(before[TABLE]) == 1

    for role in ROLES:
        actor, client = world.actors[role], clients[role]
        # Each role is given a way of its own.
        method = SENT_METHODS[ROLES.index(role)]
        payload = sent_payload(
            sheet_id,
            method=method,
            # A space before and a line break after are not stored; the
            # two spaces inside are.
            sent_to=f"  Larkmoor  Home Loans, by {role} \n",
        )
        stored = _state()
        outcome = run_command(SENT, payload, actor)
        response = post_command(client, SENT, payload)
        set_company(world.company.id)
        if role not in MAY_RECORD:
            assert (outcome.outcome, outcome.error_code) == (
                "denied_permission",
                "forbidden",
            ), (role, outcome)
            assert response.status_code == 403, response.content
            assert response.json()["outcome"] == "denied_permission"
            assert _state() == stored
            continue
        assert (outcome.outcome, outcome.error_code) == ("executed", None), (
            role,
            outcome,
        )
        assert response.status_code == 200, (role, response.content)
        assert outcome.result is not None
        assert set(outcome.result) == {"delivery_id"}
        ids = [outcome.result["delivery_id"], response.json()["result"]["delivery_id"]]
        # Two calls under two keys are two rows: a later row is a new row.
        assert len(set(ids)) == 2
        expected = {
            "company_id": company_id,
            "answer_sheet_id": str(sheet_id),
            "sent_on": day,
            "method": method,
            "sent_to": f"Larkmoor  Home Loans, by {role}",
            "recorded_by_id": str(world.staff_ids[role]),
        }
        for row_id in ids:
            assert _stored(row_id) == expected, role
        # The row names a staff member and nothing else: no column holds
        # an actor's type.
        assert set(expected) | {"id", "created_at"} == {
            name
            for (name,) in run_sql(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = %s",
                [TABLE],
            )
        }

    after = signoff_rows()
    assert {table: len(after[table]) - len(before[table]) for table in after} == {
        "reconciliation_review": 0,
        "packet_delivery": 0,
        "packet_ratification": 0,
        "answer_sheet_delivery": 4,
    }
    # The two ways the accountant and the read-only member were given and
    # did not store are taken as the others are.
    assert [SENT_METHODS[ROLES.index(role)] for role in ROLES[2:]] == ["fax", "mail"]
    for method in ("fax", "mail"):
        result = executed(SENT, sent_payload(sheet_id, method=method), world.admin)
        assert _stored(result["delivery_id"])["method"] == method
    assert set(
        AnswerSheetDelivery.objects.filter(answer_sheet_id=sheet_id).values_list(
            "method", flat=True
        )
    ) == set(SENT_METHODS)
    # The longest text a payload may hold, and a day handed in as a date
    # and not as its text.
    longest = executed(
        SENT,
        {
            **sent_payload(sheet_id, sent_to="s" * 200),
            "sent_on": datetime.date(9999, 12, 31),
        },
        world.actors["manager"],
    )
    assert _stored(longest["delivery_id"]) == {
        "company_id": company_id,
        "answer_sheet_id": str(sheet_id),
        "sent_on": "9999-12-31",
        "method": "email",
        "sent_to": "s" * 200,
        "recorded_by_id": str(world.staff_ids["manager"]),
    }
    # A second press under the same key replays and adds no row.
    key = "a-key-of-the-test"
    payload = sent_payload(sheet_id)
    count = len(signoff_rows()[TABLE])
    response = post_command(clients["manager"], SENT, payload, key)
    assert response.status_code == 200, response.content
    replay = post_command(clients["manager"], SENT, payload, key).json()
    assert replay == response.json()
    set_company(world.company.id)
    assert len(signoff_rows()[TABLE]) == count + 1
    # The sheet is read and never changed.
    assert _sheet_rows() == sheets


# --- Payload rules ---------------------------------------------------------------


@pytest.mark.django_db
def test_payload_rules_of_a_sheets_record(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=R1-7: a payload outside the rules stores nothing but its
    one audit entry: the rules are those of a packet's delivery, with the
    four ways of a sheet;
    fails_when=a way outside the four, as a way of a packet is, an empty
    text of to whom or one of 201 characters, a day that is no day, a
    field that is not the command's or a field left out is accepted, or a
    refused call leaves anything but its audit entry;
    no_claim=the cases listed here; the database's own checks are in
    test_tables.py, and a day before the sheet was finalized in
    test_days.py.
    """
    sheet_id = world.company.answer_sheet_id
    refused: list[dict[str, Any]] = []

    def changed(**fields: Any) -> None:
        refused.append(sent_payload(sheet_id, **fields))

    # A way outside the four: the ways of a packet are not a sheet's.
    for value in ("meeting", "portal", "paper", "Email", "post", "", None, 1):
        changed(method=value)
    # An empty text of to whom, one that is white space alone, and one of
    # 201 characters.
    for value in ("", "   ", "\n", "s" * 201, None, 7):
        changed(sent_to=value)
    # A day that is no day.
    for value in BAD_DAYS:
        changed(sent_on=value)
    # A field that is not the command's, the fields of a packet's two
    # commands among them.
    for field in (
        "note",
        "id",
        "company_id",
        "recorded_by_id",
        "created_at",
        "given_on",
        "given_to",
        "ratified_on",
        "board_packet_id",
        "questionnaire_id",
    ):
        changed(**{field: "DEMO"})
    # An id that is no id, and each field left out.
    refused.append({**sent_payload(sheet_id), "answer_sheet_id": "not-an-id"})
    for field in sent_payload(sheet_id):
        payload = sent_payload(sheet_id)
        del payload[field]
        refused.append(payload)

    assert len(refused) > 35
    before = _state()
    audits = AuditEntry.objects.count()
    for payload in refused:
        outcome = run_command(SENT, payload, world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        ), (payload, outcome)
        assert audit_entry_of(outcome).error_code == "validation_error"
        # Nothing a caller sent is echoed back.
        assert "DEMO" not in (outcome.detail or "")
    assert _state() == before
    # Each refused call left its one audit entry and nothing else.
    assert AuditEntry.objects.count() == audits + len(refused)
    # Over HTTP a payload outside the rules answers 422.
    response = post_command(
        clients["admin"], SENT, {**sent_payload(sheet_id), "note": "DEMO"}
    )
    assert response.status_code == 422, response.content
    assert response.json()["error_code"] == "validation_error"
    set_company(world.company.id)
    assert _state() == before


# --- Only a sheet can be named ----------------------------------------------------


@pytest.mark.django_db
def test_an_id_that_is_no_sheets_is_not_found(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=R1-7: a questionnaire that is not finalized has no sheet
    to name, so nothing can be recorded as sent for it; and a sheet of
    another company is not found;
    fails_when=a call that names a questionnaire's id, the fixture's
    finalized one or one that is not finalized, another company's sheet or
    an id that is nothing's is carried out or ends in anything but
    `not_found`, or leaves anything but its audit entry;
    no_claim=one questionnaire taken in here for the fixture's second
    association and left new; the day is the last a date can hold, so
    that no call is refused for its day.
    """
    company = world.company
    taken_in = executed(
        "receive_lender_questionnaire",
        {
            "association_id": str(company.association_ids[1]),
            "unit_id": str(company.unit_ids[1]),
            "lender_name": "Larkmoor Home Loans",
            "received_date": "2025-02-20",
            "questions": ["How many units are in the project?"],
        },
        world.admin,
    )
    new_questionnaire = UUID(taken_in["questionnaire_id"])
    # It has no sheet: nothing was finalized for it.
    assert not QuestionnaireAnswerSheet.objects.filter(
        questionnaire_id=new_questionnaire
    ).exists()
    assert QuestionnaireAnswerSheet.objects.count() == 1

    before = _state()
    audits = AuditEntry.objects.count()
    not_sheets = (
        new_questionnaire,
        # A finalized questionnaire's own id is no sheet's either.
        company.questionnaire_id,
        two_companies.b.answer_sheet_id,
        MISSING,
    )
    for other in not_sheets:
        payload = {
            **sent_payload(company.answer_sheet_id, sent_on="9999-12-31"),
            "answer_sheet_id": str(other),
        }
        outcome = run_command(SENT, payload, world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "not_found",
        ), (other, outcome)
        response = post_command(clients["admin"], SENT, payload)
        assert response.status_code == 404, response.content
        set_company(company.id)
    assert _state() == before
    assert AuditEntry.objects.count() == audits + 2 * len(not_sheets)
    # Company B's sheet holds what it held: the fixture's one delivery.
    set_company(two_companies.b.id)
    assert [len(rows) for rows in signoff_rows().values()] == [1, 1, 1, 1]
    set_company(company.id)

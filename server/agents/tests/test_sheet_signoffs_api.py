"""What one questionnaire's reading says of who prepared an answer sheet
and what was sent (R1-17 of
docs/specs/r1-who-checked-and-what-was-sent.md): the management
company's name, and the records that the sheet was sent to the lender,
the row recorded last first. The stored sheet is read and not changed.
"""

import datetime
import re
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import World
from agents.models import QuestionnaireAnswerSheet
from agents.tests.lender_support import Desk, build_desk, figure_of, found, not_found
from audit.api import iso_utc
from conftest import ApiClient, executed
from signoffs.models import AnswerSheetDelivery
from signoffs.tests.support import SENT, finalized_on, run_sql, sent_payload
from tenancy.context import set_company

LIST = "/api/lender-questionnaires"
ISO_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z")
# The names of one questionnaire's answer, in order, as they were.
DETAIL_KEYS = [
    "id",
    "received_date",
    "return_by",
    "contact",
    "lender_name",
    "association",
    "unit",
    "questions",
    "status",
    "draft",
    "answer_sheet",
]
# The names of an answer sheet, in order: the five it had, and the two
# this piece adds.
SHEET_KEYS = [
    "id",
    "finalized_at",
    "finalized_by",
    "as_of",
    "answers",
    "company_name",
    "deliveries",
]
DELIVERY_KEYS = ["id", "sent_on", "method", "sent_to", "recorded_by", "recorded_at"]
CONTACT = {
    "name": "Marlow Quince",
    "email": "marlow.quince@example.com",
    "phone": "555-0147",
}


@pytest.fixture
def desk(world: World) -> Desk:
    return build_desk(world)


def _detail(client: ApiClient, questionnaire_id: UUID | str) -> dict[str, Any]:
    response = client.get(f"{LIST}/{questionnaire_id}")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert list(body) == DETAIL_KEYS
    return body


def _names(value: Any) -> set[str]:
    """Every name an answer holds, at any depth."""
    if isinstance(value, dict):
        return set(value) | {name for item in value.values() for name in _names(item)}
    if isinstance(value, list):
        return {name for item in value for name in _names(item)}
    return set()


def _staff(world: World, role: str) -> dict[str, Any]:
    """A staff member of the world as a reading sends one who has no
    name: by the email."""
    return {
        "type": "staff",
        "id": str(world.staff_ids[role]),
        "label": world.emails[role],
    }


@pytest.mark.django_db
def test_a_sheet_names_the_company_and_what_was_sent(desk: Desk) -> None:
    """protects=R1-17: a finalized questionnaire's answer sheet is
    answered with the management company's name, for the preparer's
    block, and with the records that it was sent, the row recorded last
    first, each with who recorded it and when its own row was stored; the
    sheet's other names are as they were, and a questionnaire with no
    sheet answers as before;
    fails_when=`answer_sheet` holds other names than its five and then
    `company_name` and `deliveries`; `company_name` is not the name the
    company's row holds, as when it is left out of the reading for the
    page to take from its session; an entry holds another name, another
    value or another order of names than part 4 gives; `recorded_at` is
    not the time of the entry's own row; an earlier row is left out or
    stands first; a name of the sheet that was there reads otherwise once
    a record is there, or its `answers` are not the stored ones; a
    questionnaire with no sheet, or the list of the questionnaires, gains
    a name; the return-by day or the contact reads otherwise; the reading
    sends more than one statement more for a sheet with two records than
    for a sheet with none; or a statement names a journal table;
    no_claim=one questionnaire of the desk's association, taken in with a
    return-by day and a contact and finalized by the manager with two
    answers that cite a figure and one that found nothing, and the
    fixture's own; the company's name cannot be changed by any command,
    so that it is read when the sheet is opened is not shown here; the
    counts are made inside this test and compared with each other.
    """
    world = desk.world
    company = world.company
    manager = world.actors["manager"]
    questionnaire_id = desk.take_in(
        ["Homes?", "Rented?", "Pets?"],
        return_by="2025-03-01",
        contact_name=CONTACT["name"],
        contact_email=CONTACT["email"],
        contact_phone=CONTACT["phone"],
    )
    outcome = desk.finalize(
        questionnaire_id,
        [
            found(1, "3", figure_of("units_total", "3")),
            found(2, "1", figure_of("units_rented", "1"), label="needs_confirmation"),
            not_found(3),
        ],
        manager,
    )
    assert outcome.outcome == "executed" and outcome.result is not None
    sheet_id = UUID(outcome.result["answer_sheet_id"])
    client = world.client("read_only")

    def asked() -> list[str]:
        with CaptureQueriesContext(connection) as captured:
            _detail(client, questionnaire_id)
        set_company(company.id)
        return [query["sql"] for query in captured.captured_queries]

    # With no record: the company's name and an empty list.
    set_company(company.id)
    with_none = asked()
    body = _detail(client, questionnaire_id)
    set_company(company.id)
    sheet = body["answer_sheet"]
    assert list(sheet) == SHEET_KEYS
    ((stored_name,),) = run_sql("SELECT name FROM company WHERE id = %s", [company.id])
    assert sheet["company_name"] == stored_name == company.name == "Alder Management"
    assert sheet["deliveries"] == []
    stored = QuestionnaireAnswerSheet.objects.get(pk=sheet_id)
    # The five names that were there, with the answers as they are stored.
    assert {name: sheet[name] for name in SHEET_KEYS[:5]} == {
        "id": str(sheet_id),
        "finalized_at": iso_utc(stored.created_at),
        "finalized_by": _staff(world, "manager"),
        "as_of": {"label": "2025-01", "last_day": "2025-01-31"},
        "answers": stored.answers,
    }
    assert len(sheet["answers"]) == 3
    # What came with the questionnaire is as it was.
    assert (body["return_by"], body["contact"]) == ("2025-03-01", CONTACT)

    # Two records: the first on a later day than the second.
    day = finalized_on(sheet_id)
    later = day + datetime.timedelta(days=9)
    first = executed(
        SENT,
        sent_payload(
            sheet_id,
            sent_on=later,
            method="mail",
            sent_to="  The lender's <i>desk</i>, lending@example.com ",
        ),
        world.admin,
    )["delivery_id"]
    second = executed(
        SENT,
        sent_payload(sheet_id, method="lender_portal", sent_to="Larkmoor Home Loans"),
        manager,
    )["delivery_id"]
    with_two = asked()
    after = _detail(client, questionnaire_id)
    set_company(company.id)
    sent = after["answer_sheet"]
    assert list(sent) == SHEET_KEYS
    rows = {
        str(row.id): row
        for row in AnswerSheetDelivery.objects.filter(answer_sheet_id=sheet_id)
    }
    assert set(rows) == {first, second}
    for entry in sent["deliveries"]:
        assert list(entry) == DELIVERY_KEYS
        # The time the entry's own row was stored, written as
        # `finalized_at` is.
        assert ISO_UTC.fullmatch(entry["recorded_at"])
        assert entry["recorded_at"] == iso_utc(rows[entry["id"]].created_at)
    # The row recorded last first: the second stands, though its day is
    # the earlier one, and the first is still listed.
    assert [
        {name: value for name, value in entry.items() if name != "recorded_at"}
        for entry in sent["deliveries"]
    ] == [
        {
            "id": second,
            "sent_on": day.isoformat(),
            "method": "lender_portal",
            "sent_to": "Larkmoor Home Loans",
            "recorded_by": _staff(world, "manager"),
        },
        {
            "id": first,
            "sent_on": later.isoformat(),
            "method": "mail",
            # As a person typed it, less the space around it: text, with
            # nothing taken for markup.
            "sent_to": "The lender's <i>desk</i>, lending@example.com",
            "recorded_by": _staff(world, "admin"),
        },
    ]
    # Everything else the questionnaire answers is as it was before the
    # records: the sheet's other names, the stored answers among them,
    # the status, the return-by day and the contact.
    assert {
        **after,
        "answer_sheet": {**sent, "deliveries": []},
    } == body
    assert sent["answers"] == QuestionnaireAnswerSheet.objects.get(pk=sheet_id).answers
    assert after["status"] == "finalized"
    # Nothing this piece adds holds the name `email`; the contact's does,
    # as it did.
    added = {"company_name": sent["company_name"], "deliveries": sent["deliveries"]}
    assert "email" not in _names(added)
    assert after["contact"]["email"] == CONTACT["email"]

    # One statement more with two records than with none, for the labels
    # of those who recorded them; the deliveries and the company's name
    # are read once each; and no statement names a journal table.
    assert len(with_two) == len(with_none) + 1
    for statements in (with_none, with_two):
        assert len([sql for sql in statements if '"answer_sheet_delivery"' in sql]) == 1
        assert len([sql for sql in statements if 'FROM "company"' in sql]) == 1
        assert not any("journal_" in sql for sql in statements)

    # A questionnaire with no sheet answers as before: the same names,
    # and no sheet.
    new = _detail(client, desk.take_in(["New?"]))
    set_company(company.id)
    assert (new["status"], new["draft"], new["answer_sheet"]) == ("new", None, None)
    # The list of the questionnaires is not changed: it holds no record.
    response = client.get(LIST)
    assert response.status_code == 200, response.content
    assert not _names(response.json()) & {
        "deliveries",
        "company_name",
        "sent_on",
        "sent_to",
        "recorded_by",
        "recorded_at",
    }
    set_company(company.id)

    # The fixture's questionnaire: the sheet the admin finalized, with the
    # fixture's one record that it was sent.
    fixture = _detail(client, company.questionnaire_id)["answer_sheet"]
    set_company(company.id)
    assert list(fixture) == SHEET_KEYS
    assert fixture["company_name"] == "Alder Management"
    assert [
        {name: value for name, value in entry.items() if name != "recorded_at"}
        for entry in fixture["deliveries"]
    ] == [
        {
            "id": str(company.sheet_delivery_id),
            "sent_on": finalized_on(company.answer_sheet_id).isoformat(),
            "method": "email",
            "sent_to": "Larkmoor Home Loans",
            "recorded_by": _staff(world, "admin"),
        }
    ]

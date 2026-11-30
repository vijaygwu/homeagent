"""Nothing stored changes (R1-13): each of the four commands writes one row
of its own table, one stored result and one audit entry, and leaves the
packet, the answer sheet and the reconciliation it names as they were,
read back by raw SQL and through the endpoints.

The test that stores `web/src/pages/board-packet-v1.sample.json` and reads
it back equal is `test_saved_packet_reads_back_equal` of
`server/packets/tests/test_api.py`. This piece changes no line of it. The
sample's content is stored here as well, as that test stores it, and is
answered the same byte for byte before and after a delivery and a
ratification of the packet that holds it.
"""

import json
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import World, table_counts
from conftest import ApiClient, run_command
from ledger.models import BankReconciliation
from ledger.tests.books import books_of
from packets.tests.support import (
    insert_packet,
    make_packet,
    one_bank_books,
    packet_rows,
    read_sample,
)
from signoffs.tests.support import (
    GIVEN,
    RATIFIED,
    REVIEW,
    SENT,
    TABLES,
    given_payload,
    ratified_payload,
    review_payload,
    run_sql,
    sent_payload,
)
from tenancy.context import set_company


def _body(client: ApiClient, url: str, query: dict[str, str] | None = None) -> bytes:
    """An answer as it was sent, byte for byte."""
    response = client.get(url, query or {})
    assert response.status_code == 200, response.content
    content: bytes = response.content
    return content


@pytest.mark.django_db
def test_each_command_leaves_what_it_names_as_it_was(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=R1-13, packet rule 1 and questionnaire rule 1: a record
    of who checked and what was sent is a row of its own; a packet, an
    answer sheet and a reconciliation are read and never changed;
    fails_when=one of the four commands changes a column of a packet's
    row, its content, note, version, maker or time, of an answer sheet's
    row, its answers, month, finalizer or time, or of a reconciliation's
    row; one packet's answer is not the same bytes after it; the Bank
    reading's nine names, the sheet's names that were there or a list
    item's six names read otherwise after it; or a table gains or loses a
    row beyond one of the command's own table, one stored result and one
    audit entry;
    no_claim=one packet made by the command, of books built here with one
    bank account the admin reconciled, and one packet that holds the
    tracked sample's content, stored by raw SQL as the packets' own test
    stores it; the fixture's answer sheet; six calls, each compared with
    what was read just before it.
    """
    company = world.company
    reader = clients["read_only"]
    set_company(company.id)
    books, account_id = one_bank_books(world)
    reconciliation_id = BankReconciliation.objects.values_list("id", flat=True).get(
        statement__bank_account_id=account_id
    )
    made = make_packet(
        world.admin, books.association_id, "2025-01", "A note.\nOf two lines."
    )
    sample = read_sample()
    sample_id = insert_packet(
        books_of(company.association_ids[1]),
        "2025-01",
        2,
        note=sample["note"],
        content=json.dumps(sample["content"]),
        made_by_type="staff",
        made_by_id=world.staff_ids["accountant"],
    )
    packet_ids = (made.id, sample_id, company.board_packet_id)
    sheet_id, questionnaire_id = company.answer_sheet_id, company.questionnaire_id
    associations = (books.association_id, company.association_ids[1])

    def held() -> dict[str, Any]:
        """What must read the same before and after every command."""
        sheet = json.loads(
            _body(reader, f"/api/lender-questionnaires/{questionnaire_id}")
        )["answer_sheet"]
        bank = json.loads(
            _body(
                reader,
                f"/api/bank-accounts/{account_id}/reconciliation",
                {"period": "2025-01"},
            )
        )
        lists = {
            str(association_id): json.loads(
                _body(reader, f"/api/associations/{association_id}/board-packets")
            )
            for association_id in associations
        }
        answers = {
            str(packet_id): _body(reader, f"/api/board-packets/{packet_id}")
            for packet_id in packet_ids
        }
        set_company(company.id)
        return {
            # The rows, by raw SQL: every packet of the company with its
            # content as the text the database holds, every answer sheet
            # with its answers the same way, and every reconciliation.
            "packet rows": packet_rows(),
            "sheet rows": run_sql(
                "SELECT id, created_at, company_id, questionnaire_id, "
                "as_of_period_id, answers::text, finalized_by_type, "
                "finalized_by_id FROM questionnaire_answer_sheet ORDER BY id"
            ),
            "reconciliation rows": run_sql(
                "SELECT * FROM bank_reconciliation ORDER BY id"
            ),
            # The endpoints. One packet's answer, byte for byte.
            "packet answers": answers,
            # The names the three widened readings held before this
            # piece: what the piece adds is left out here and read below.
            "sheet": {
                name: value for name, value in sheet.items() if name != "deliveries"
            },
            "bank": {name: value for name, value in bank.items() if name != "review"},
            "lists": {
                association: {
                    **listed,
                    "items": [
                        {
                            name: value
                            for name, value in item.items()
                            if name not in ("deliveries", "ratifications")
                        }
                        for item in listed["items"]
                    ],
                }
                for association, listed in lists.items()
            },
        }

    def added() -> dict[str, int]:
        """How many records the readings show, where this piece adds
        them."""
        sheet = json.loads(
            _body(reader, f"/api/lender-questionnaires/{questionnaire_id}")
        )["answer_sheet"]
        bank = json.loads(
            _body(
                reader,
                f"/api/bank-accounts/{account_id}/reconciliation",
                {"period": "2025-01"},
            )
        )
        items = [
            item
            for association_id in associations
            for item in json.loads(
                _body(reader, f"/api/associations/{association_id}/board-packets")
            )["items"]
        ]
        set_company(company.id)
        return {
            REVIEW: int(bank["review"]["reviewed_at"] is not None),
            GIVEN: sum(len(item["deliveries"]) for item in items),
            RATIFIED: sum(len(item["ratifications"]) for item in items),
            SENT: len(sheet["deliveries"]),
        }

    calls: list[tuple[str, dict[str, Any], str]] = [
        # The admin reconciled, so another person reviews.
        (REVIEW, review_payload(reconciliation_id), "manager"),
        (GIVEN, given_payload(made.id, method="meeting"), "accountant"),
        (RATIFIED, ratified_payload(made.id), "accountant"),
        (GIVEN, given_payload(sample_id, method="paper"), "admin"),
        (RATIFIED, ratified_payload(sample_id), "manager"),
        (SENT, sent_payload(sheet_id), "manager"),
    ]
    # The fixture's own records, of its packet and of its sheet.
    assert added() == {REVIEW: 0, GIVEN: 1, RATIFIED: 1, SENT: 1}
    for command, payload, role in calls:
        before, shown, counts = held(), added(), table_counts()
        outcome = run_command(command, payload, world.actors[role])
        assert (outcome.outcome, outcome.error_code) == ("executed", None), (
            command,
            outcome,
        )
        where = (command, payload)
        after = held()
        for name in before:
            assert after[name] == before[name], (where, name)
        # The row counts of every table differ by one row of the
        # command's own table, one stored result and one audit entry.
        now = table_counts()
        assert {
            table: now[table] - counts[table]
            for table in now
            if now[table] != counts[table]
        } == {TABLES[command]: 1, "command_result": 1, "audit_entry": 1}, where
        # And the readings show the one record more, where this piece
        # adds it, and no other.
        assert added() == {**shown, command: shown[command] + 1}, where

    # The sample's content is answered as it was stored, to the key.
    answered = json.loads(_body(reader, f"/api/board-packets/{sample_id}"))
    assert answered["content"] == sample["content"]
    assert answered["note"] == sample["note"]
    assert "deliveries" not in answered and "ratifications" not in answered
    # The packet made by the command still holds its reconciliation as it
    # saved it: the admin's, with no word of the review.
    set_company(company.id)
    (saved,) = [
        row for row in packet_rows(books.association_id) if row[0] == UUID(str(made.id))
    ]
    content = json.loads(saved[8])
    (account,) = content["bank_accounts"]
    assert set(account["reconciliation"]) == {"reconciled_at", "by", "current"}
    assert account["reconciliation"]["by"]["id"] == str(world.staff_ids["admin"])
    assert "review" not in saved[8]

"""Which row stands (R1-12): of the deliveries of a packet, of its
ratifications and of the deliveries of an answer sheet, the row recorded
last, whatever the days the rows name. The earlier rows are still listed,
after it. Read through the two readings that show them.
"""

import datetime
import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import models

from actions.actor import Actor
from actions.tests.world import World
from conftest import ApiClient, executed
from packets.tests.support import make_packet
from signoffs import standing
from signoffs.models import AnswerSheetDelivery, PacketDelivery, PacketRatification
from signoffs.tests.support import (
    GIVEN,
    RATIFIED,
    RESULT_KEYS,
    SENT,
    TABLES,
    finalized_on,
    given_payload,
    made_on,
    ratified_payload,
    run_sql,
    sent_payload,
)
from tenancy.context import set_company

# The name each reading gives the day of an entry, and the column and the
# model of the rows' parent.
DAY = {GIVEN: "given_on", RATIFIED: "ratified_on", SENT: "sent_on"}
PARENT = {GIVEN: "packet_id", RATIFIED: "packet_id", SENT: "answer_sheet_id"}
MODELS: dict[str, type[models.Model]] = {
    GIVEN: PacketDelivery,
    RATIFIED: PacketRatification,
    SENT: AnswerSheetDelivery,
}
PAYLOADS: dict[str, Callable[..., dict[str, Any]]] = {
    GIVEN: given_payload,
    RATIFIED: ratified_payload,
    SENT: sent_payload,
}


@dataclass(frozen=True)
class Fresh:
    """A packet and an answer sheet made in the test, with no record."""

    association_id: UUID
    packet_id: UUID
    questionnaire_id: UUID
    sheet_id: UUID

    def parent(self, command: str) -> UUID:
        return self.sheet_id if command == SENT else self.packet_id

    def made(self, command: str) -> datetime.date:
        """The UTC day the packet was made or the sheet was finalized,
        read from its row."""
        return (
            finalized_on(self.sheet_id) if command == SENT else made_on(self.packet_id)
        )


def _fresh(world: World) -> Fresh:
    """One more version of the packet of the fixture's closed January, and
    one more questionnaire of the fixture's second association, finalized
    as of that month: neither has a record."""
    company = world.company
    association_id = company.association_ids[1]
    packet = make_packet(world.admin, association_id, "2025-01")
    questionnaire_id = executed(
        "receive_lender_questionnaire",
        {
            "association_id": str(association_id),
            "unit_id": str(company.unit_ids[1]),
            "lender_name": "Larkmoor Home Loans",
            "received_date": "2025-02-20",
            "questions": ["How many units are in the project?"],
        },
        world.admin,
    )["questionnaire_id"]
    sheet_id = executed(
        "finalize_lender_questionnaire",
        {
            "questionnaire_id": questionnaire_id,
            "as_of": "2025-01",
            "answers": [
                {
                    "question": 1,
                    "label": "not_found",
                    "answer": "Nothing on file answers this question.",
                    "value": None,
                    "sources": [],
                }
            ],
        },
        world.admin,
    )["answer_sheet_id"]
    fresh = Fresh(association_id, packet.id, UUID(questionnaire_id), UUID(sheet_id))
    for command in (GIVEN, RATIFIED, SENT):
        assert _rows(command, fresh.parent(command)) == []
    return fresh


def _rows(command: str, parent_id: UUID) -> list[Any]:
    """The rows of one packet or of one sheet, in whatever order the
    database gives them."""
    return list(MODELS[command]._default_manager.filter(**{PARENT[command]: parent_id}))


def _record(
    command: str, fresh: Fresh, actor: Actor, day: datetime.date, **fields: Any
) -> str:
    """Record one row for the test's packet or sheet, on a day; returns
    the row's id as the readings write it."""
    payload = PAYLOADS[command](fresh.parent(command), **{DAY[command]: day}, **fields)
    return str(executed(command, payload, actor)[RESULT_KEYS[command]])


def _listed(client: ApiClient, world: World, command: str, fresh: Fresh) -> list[Any]:
    """The entries the reading lists for the test's packet or sheet, in
    the reading's order: the packets' list for a packet's deliveries and
    ratifications, and one questionnaire's reading for a sheet's."""
    if command == SENT:
        response = client.get(f"/api/lender-questionnaires/{fresh.questionnaire_id}")
        assert response.status_code == 200, response.content
        entries = response.json()["answer_sheet"]["deliveries"]
    else:
        response = client.get(f"/api/associations/{fresh.association_id}/board-packets")
        assert response.status_code == 200, response.content
        (item,) = [
            item
            for item in response.json()["items"]
            if item["id"] == str(fresh.packet_id)
        ]
        entries = item["deliveries" if command == GIVEN else "ratifications"]
    set_company(world.company.id)
    assert isinstance(entries, list)
    return entries


@pytest.mark.django_db
def test_the_row_recorded_last_stands_whatever_the_days(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=R1-12: a wrong record is put right by recording the right
    one after it: of a packet's deliveries, of its ratifications and of a
    sheet's deliveries the row recorded last stands, whatever the days,
    and the earlier rows are still shown, after it;
    fails_when=for one of the three, a first row dated later is listed
    before a second row dated earlier, as when the row with the latest
    day is made to stand; the first row is no longer listed once a second
    is there, or is listed before it; or a third row, recorded by another
    person, does not stand first with that person;
    no_claim=one packet and one answer sheet made here, with no record
    before the test's own; the rows are recorded one after another on one
    connection, where an id rises with each row; two rows recorded in the
    same thousandth of a second by two requests may stand in either
    order, which the spec's known limits say.
    """
    fresh = _fresh(world)
    admin, manager = world.admin, world.actors["manager"]
    reader = clients["read_only"]
    for command in (GIVEN, RATIFIED, SENT):
        made = fresh.made(command)
        later = made + datetime.timedelta(days=400)
        day = DAY[command]
        assert _listed(reader, world, command, fresh) == []

        # A first row, dated later than the second will be.
        first = _record(command, fresh, admin, later)
        entries = _listed(reader, world, command, fresh)
        assert [(entry["id"], entry[day]) for entry in entries] == [
            (first, later.isoformat())
        ]

        # A second row, dated earlier: it was recorded last, so it stands,
        # and the first is still listed, after it.
        second = _record(command, fresh, admin, made)
        entries = _listed(reader, world, command, fresh)
        assert [(entry["id"], entry[day]) for entry in entries] == [
            (second, made.isoformat()),
            (first, later.isoformat()),
        ], command
        assert all(
            entry["recorded_by"]
            == {
                "type": "staff",
                "id": str(world.staff_ids["admin"]),
                "label": world.emails["admin"],
            }
            for entry in entries
        )

        # A third row, by another person, on a day between the two: it
        # then stands, with that person.
        between = made + datetime.timedelta(days=30)
        third = _record(command, fresh, manager, between)
        entries = _listed(reader, world, command, fresh)
        assert [(entry["id"], entry[day]) for entry in entries] == [
            (third, between.isoformat()),
            (second, made.isoformat()),
            (first, later.isoformat()),
        ], command
        assert entries[0]["recorded_by"] == {
            "type": "staff",
            "id": str(world.staff_ids["manager"]),
            "label": world.emails["manager"],
        }
        # The order is the order of the ids, the greatest first, and of
        # nothing else: neither the days nor who recorded.
        ids = [UUID(entry["id"]) for entry in entries]
        assert ids == sorted(ids, reverse=True)
        assert [entry[day] for entry in entries] != sorted(
            (entry[day] for entry in entries), reverse=True
        )


@dataclass(frozen=True)
class _Row:
    """A row as the rule needs one: its id and nothing else."""

    id: UUID


@pytest.mark.django_db
def test_the_rule_reads_no_time_and_its_two_forms_agree(world: World) -> None:
    """protects=R1-12 and the piece's rule 6: which row stands has one
    place, `signoffs/standing.py`, which gives one order in two forms, for
    rows in a list and for a statement, and reads no time a row holds;
    fails_when=`standing.py` names `created_at` or a day of a row; its
    function puts rows in another order than its statement's order does,
    for the ORM or for a statement written out; or either is not the
    order of the ids with the greatest first;
    no_claim=four rows of each of the three tables, recorded here one
    after another with days that rise and fall; the module is read as
    text.
    """
    source = Path(standing.__file__).read_text(encoding="utf-8")
    for name in ("created_at", "given_on", "ratified_on", "sent_on", "recorded_at"):
        assert name not in source, name
    assert standing.ORDER_BY == ("-id",)
    assert standing.ORDER_BY_SQL == "ORDER BY id DESC"

    # Rows that hold an id and nothing else are put in order: the rule
    # needs nothing more of a row.
    bare = [_Row(UUID(int=number)) for number in (3, 1, 4, 2)]
    assert [row.id.int for row in standing.recorded_last_first(bare)] == [4, 3, 2, 1]
    assert standing.recorded_last_first([]) == []

    fresh = _fresh(world)
    for command in (GIVEN, RATIFIED, SENT):
        made = fresh.made(command)
        # Days that rise and fall, so that no order of the days is the
        # order of the rows.
        recorded = [
            _record(command, fresh, world.admin, made + datetime.timedelta(days=days))
            for days in (5, 0, 9, 2)
        ]
        newest_first = [UUID(row_id) for row_id in reversed(recorded)]
        parent = {PARENT[command]: fresh.parent(command)}
        rows = _rows(command, fresh.parent(command))
        assert len(rows) == 4
        # For rows in a list, handed over in any order.
        shuffled = list(rows)
        random.Random(7).shuffle(shuffled)
        for handed in (rows, list(reversed(rows)), shuffled):
            assert [
                row.id for row in standing.recorded_last_first(handed)
            ] == newest_first, command
        # For a statement the ORM builds.
        assert (
            list(
                MODELS[command]
                ._default_manager.filter(**parent)
                .order_by(*standing.ORDER_BY)
                .values_list("id", flat=True)
            )
            == newest_first
        ), command
        # For a statement written out.
        assert [
            row_id
            for (row_id,) in run_sql(
                f"SELECT id FROM {TABLES[command]} WHERE {PARENT[command]} = %s "
                f"{standing.ORDER_BY_SQL}",
                [fresh.parent(command)],
            )
        ] == newest_first, command

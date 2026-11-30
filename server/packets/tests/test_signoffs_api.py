"""What the packets' readings say of who checked and what was sent
(R1-15 and R1-16 of docs/specs/r1-who-checked-and-what-was-sent.md): a
packet made after a review holds what a packet held before this piece,
and the list says, for each packet, what was recorded as given to the
board and as ratified, while one packet's own answer holds neither.
"""

import datetime
import json
import re
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.actor import Actor
from actions.tests.world import World
from audit.api import iso_utc
from conftest import ApiClient, executed
from ledger.api import (
    ReconciliationStateOut,
    build_reconciliation,
    reconciliation_body,
    reconciliation_view,
)
from ledger.models import BankAccount, BankReconciliation, Period
from packets.api import BoardPacketItemOut, PacketBankAccountOut
from packets.tests.support import make_packet, packet_books
from signoffs.models import PacketDelivery, PacketRatification
from signoffs.tests.support import (
    GIVEN,
    RATIFIED,
    given_payload,
    made_on,
    ratified_payload,
    review,
)
from tenancy.context import set_company

ISO_UTC = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z")
# The nine names the Bank reading's body had before this piece, which a
# packet stores for each bank account less three of them.
BODY_KEYS = {
    "bank_account",
    "association",
    "period",
    "statement",
    "ledger_balance_cents",
    "deposits_in_transit",
    "outstanding_payments",
    "difference_cents",
    "reconciliation",
}
# The keys of one bank account in a packet's content, written out here as
# a packet of `content_version` 1 has always held them.
PACKET_ACCOUNT_KEYS = {
    "bank_account",
    "account",
    "fund",
    "statement",
    "ledger_balance_cents",
    "deposits_in_transit",
    "outstanding_payments",
    "difference_cents",
    "reconciliation",
}
# The keys of one packet's answer, in order, as they were.
PACKET_KEYS = [
    "id",
    "association",
    "period",
    "version",
    "latest_version",
    "latest_id",
    "content_version",
    "note",
    "made_at",
    "made_by",
    "content",
]
# The names of a list's item, in order: the six it had, and the two lists.
ITEM_KEYS = [
    "id",
    "period",
    "version",
    "has_note",
    "made_at",
    "made_by",
    "deliveries",
    "ratifications",
]
DELIVERY_KEYS = ["id", "given_on", "method", "given_to", "recorded_by", "recorded_at"]
RATIFICATION_KEYS = ["id", "ratified_on", "recorded_by", "recorded_at"]


def _list_url(association_id: UUID | str) -> str:
    return f"/api/associations/{association_id}/board-packets"


def _listed(client: ApiClient, association_id: UUID | str) -> dict[str, Any]:
    response = client.get(_list_url(association_id))
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert list(body) == ["association", "items", "drafts_to_decide"]
    for item in body["items"]:
        assert list(item) == ITEM_KEYS
    return body


def _item(listed: dict[str, Any], packet_id: UUID | str) -> dict[str, Any]:
    (item,) = [item for item in listed["items"] if item["id"] == str(packet_id)]
    found: dict[str, Any] = item
    return found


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


# --- R1-15: a packet stores what it stored ----------------------------------------


@pytest.mark.django_db
def test_a_new_packet_holds_no_review(world: World) -> None:
    """protects=R1-15 and packet rules 1 and 2: a review is no part of
    what a packet saves: a packet made after a review holds, for each bank
    account, exactly what a packet held before this piece;
    fails_when=a packet made after its month's reconciliations were
    reviewed holds another key for a bank account than the nine it held,
    its `reconciliation` holds another name than `reconciled_at`, `by`
    and `current`, or its content differs from the content of a packet of
    the same month made before the review; `reconciliation_body` or
    `build_reconciliation` answers another set of names than the nine, as
    when `review` is set inside the body a packet stores; or the types a
    packet's bank account and a reconciliation's state are sent by gain a
    name;
    no_claim=the books of `packet_books`, whose February has two bank
    accounts the admin reconciled; the manager reviews the operating
    account's reconciliation and the accountant the reserve account's.
    """
    made = packet_books(world)
    association_id = made.association_id
    client = world.client("read_only")
    set_company(world.company.id)
    before_review = make_packet(world.admin, association_id, "2025-02")

    reviewers = {"operating": "manager", "reserve": "accountant"}
    for fund, role in reviewers.items():
        reconciliation_id = BankReconciliation.objects.values_list("id", flat=True).get(
            statement_id=made.statements[(fund, "2025-02")]
        )
        review(world.actors[role], reconciliation_id)
    after_review = make_packet(world.admin, association_id, "2025-02")
    assert (before_review.version, after_review.version) == (1, 2)

    # The Bank reading now says who reviewed, for both accounts.
    period = Period.objects.get(pk=made.books.periods["2025-02"].id)
    for fund, role in reviewers.items():
        account_id = made.bank_accounts[fund]
        response = client.get(
            f"/api/bank-accounts/{account_id}/reconciliation", {"period": "2025-02"}
        )
        assert response.status_code == 200, response.content
        answered = response.json()
        set_company(world.company.id)
        # The endpoint sets `review` beside the nine names, and outside
        # the body a packet stores.
        assert set(answered) == BODY_KEYS | {"review"}
        assert answered["review"]["reviewed_by"] == _staff(world, role)
        account = BankAccount.objects.select_related("association").get(pk=account_id)
        view = reconciliation_view(account, period)
        assert set(reconciliation_body(view)) == BODY_KEYS
        assert set(build_reconciliation(view)) == BODY_KEYS
        assert "review" not in _names(reconciliation_body(view))
        # The state of the reconciliation is the same in both.
        stated = json.loads(
            json.dumps(reconciliation_body(view)["reconciliation"], default=str)
        )
        assert stated == answered["reconciliation"]

    # The packet made after the reviews holds what the one made before
    # them holds, to the key.
    for packet in (before_review, after_review):
        accounts = packet.content["bank_accounts"]
        assert len(accounts) == 2
        for account_held in accounts:
            assert set(account_held) == PACKET_ACCOUNT_KEYS
            assert set(account_held["reconciliation"]) == {
                "reconciled_at",
                "by",
                "current",
            }
            assert set(account_held["reconciliation"]["by"]) == {"type", "id", "email"}
        held = _names(packet.content)
        assert not held & {
            "review",
            "reconciliation_id",
            "reconciled_by",
            "reviewed_at",
            "reviewed_by",
            "reviewer_payments",
        }
    assert after_review.content == before_review.content
    # And is answered so, through its own endpoint.
    response = client.get(f"/api/board-packets/{after_review.id}")
    assert response.status_code == 200, response.content
    answered_accounts = response.json()["content"]["bank_accounts"]
    assert answered_accounts == before_review.content["bank_accounts"]
    set_company(world.company.id)
    # The types the two are sent by hold the names they held.
    assert set(PacketBankAccountOut.model_fields) == PACKET_ACCOUNT_KEYS
    assert set(ReconciliationStateOut.model_fields) == {
        "reconciled_at",
        "by",
        "current",
    }


# --- R1-16: the packets' list -----------------------------------------------------


def _given(actor: Actor, packet_id: UUID, **fields: Any) -> str:
    return str(
        executed(GIVEN, given_payload(packet_id, **fields), actor)["delivery_id"]
    )


def _ratified(actor: Actor, packet_id: UUID, **fields: Any) -> str:
    return str(
        executed(RATIFIED, ratified_payload(packet_id, **fields), actor)[
            "ratification_id"
        ]
    )


@pytest.mark.django_db
def test_the_list_says_what_was_given_and_ratified(world: World) -> None:
    """protects=R1-16 and work rule 6: the packets' list says, for each
    packet, what people recorded of it as given to the board and as
    ratified, the row recorded last first, each entry with its day, who
    recorded it and when its own row was stored; one packet's own answer
    holds neither list; and the list asks the database as often for five
    packets with records as for one;
    fails_when=an item's names are not its six and then the two lists; an
    entry holds another name, another value or another order of names
    than part 4 gives; `recorded_at` is not the time of the entry's own
    row written as `made_at` is; a packet with no record does not hold
    two empty lists; a record is listed for another packet than its own;
    an earlier row is left out or stands first; `drafts_to_decide` reads
    otherwise once records are there; one packet's answer holds
    `deliveries` or `ratifications`; the list sends another number of
    statements for five packets with records than for one, as when a
    packet's records are read by one statement for each packet, or reads
    one of the two tables with another number of statements than one; or
    a statement names a journal table;
    no_claim=the books of `packet_books`, with two closed months; every
    count is made inside this test and compared with another made here.
    The months whose draft waits are held by the list's own test of them,
    which passes with no line changed.
    """
    made = packet_books(world)
    association_id = made.association_id
    company_id = world.company.id
    admin, manager = world.admin, world.actors["manager"]
    accountant = world.actors["accountant"]
    client = world.client("read_only")

    def asked() -> list[str]:
        with CaptureQueriesContext(connection) as captured:
            _listed(client, association_id)
        set_company(company_id)
        return [query["sql"] for query in captured.captured_queries]

    # One packet, with no record: two empty lists.
    set_company(company_id)
    first = make_packet(admin, association_id, "2025-02")
    with_none = asked()
    listed = _listed(client, association_id)
    set_company(company_id)
    assert (listed["items"][0]["deliveries"], listed["items"][0]["ratifications"]) == (
        [],
        [],
    )
    drafts = listed["drafts_to_decide"]

    # Its records: two deliveries and two ratifications, the second of
    # each on an earlier day than the first.
    day = made_on(first.id)
    later = day + datetime.timedelta(days=7)
    delivery_1 = _given(admin, first.id, given_on=later, given_to="The board")
    delivery_2 = _given(
        manager,
        first.id,
        method="meeting",
        given_to="  The five directors <b>and</b> the manager ",
    )
    ratification_1 = _ratified(accountant, first.id, ratified_on=later)
    ratification_2 = _ratified(admin, first.id)
    with_one = asked()
    listed = _listed(client, association_id)
    set_company(company_id)
    assert listed["drafts_to_decide"] == drafts
    (item,) = listed["items"]
    rows = {
        str(row.id): row
        for model in (PacketDelivery, PacketRatification)
        for row in model._default_manager.filter(packet_id=first.id)
    }
    assert len(rows) == 4
    for entry in (*item["deliveries"], *item["ratifications"]):
        # The time of the entry's own row, written as `made_at` is.
        assert ISO_UTC.fullmatch(entry["recorded_at"])
        assert entry["recorded_at"] == iso_utc(rows[entry["id"]].created_at)
    assert ISO_UTC.fullmatch(item["made_at"])
    for entry in item["deliveries"]:
        assert list(entry) == DELIVERY_KEYS
    for entry in item["ratifications"]:
        assert list(entry) == RATIFICATION_KEYS
    # The row recorded last first: the second delivery stands, though its
    # day is the earlier one, and the first is still listed.
    assert [
        {name: value for name, value in entry.items() if name != "recorded_at"}
        for entry in item["deliveries"]
    ] == [
        {
            "id": delivery_2,
            "given_on": day.isoformat(),
            "method": "meeting",
            # As a person typed it, less the space around it: text, with
            # nothing taken for markup.
            "given_to": "The five directors <b>and</b> the manager",
            "recorded_by": _staff(world, "manager"),
        },
        {
            "id": delivery_1,
            "given_on": later.isoformat(),
            "method": "email",
            "given_to": "The board",
            "recorded_by": _staff(world, "admin"),
        },
    ]
    assert [
        {name: value for name, value in entry.items() if name != "recorded_at"}
        for entry in item["ratifications"]
    ] == [
        {
            "id": ratification_2,
            "ratified_on": day.isoformat(),
            "recorded_by": _staff(world, "admin"),
        },
        {
            "id": ratification_1,
            "ratified_on": later.isoformat(),
            "recorded_by": _staff(world, "accountant"),
        },
    ]
    # Nothing this piece adds to an item holds an email address's name.
    added = {"deliveries": item["deliveries"], "ratifications": item["ratifications"]}
    assert "email" not in _names(added)
    # The six names that were there are as they were.
    assert {name: item[name] for name in ITEM_KEYS[:6]} == {
        "id": str(first.id),
        "period": {
            "label": "2025-02",
            "first_day": "2025-02-01",
            "last_day": "2025-02-28",
        },
        "version": 1,
        "has_note": False,
        "made_at": iso_utc(first.created_at),
        "made_by": _staff(world, "admin"),
    }

    # Four packets more, of both months, each with records of its own, by
    # three people.
    others = [
        make_packet(manager, association_id, "2025-01", "January's."),
        make_packet(admin, association_id, "2025-02"),
        make_packet(accountant, association_id, "2025-01"),
        make_packet(admin, association_id, "2025-02", "x"),
    ]
    recorded: dict[str, tuple[list[str], list[str]]] = {}
    for number, packet in enumerate(others):
        actors = (admin, manager, accountant)
        deliveries = [
            _given(actors[(number + turn) % 3], packet.id, given_to=f"Board {turn}")
            for turn in range(number + 1)
        ]
        ratifications = [_ratified(actors[number % 3], packet.id)]
        recorded[str(packet.id)] = (deliveries, ratifications)
    with_five = asked()
    listed = _listed(client, association_id)
    set_company(company_id)
    assert len(listed["items"]) == 5
    assert listed["drafts_to_decide"] == drafts
    # The packets stand in the order they stood in: the latest month
    # first, and within a month the highest version first.
    assert [(one["period"]["label"], one["version"]) for one in listed["items"]] == [
        ("2025-02", 3),
        ("2025-02", 2),
        ("2025-02", 1),
        ("2025-01", 2),
        ("2025-01", 1),
    ]
    # Each packet holds its own records and no other packet's, the row
    # recorded last first.
    for packet_id, (deliveries, ratifications) in recorded.items():
        held = _item(listed, packet_id)
        assert [entry["id"] for entry in held["deliveries"]] == deliveries[::-1]
        assert [entry["id"] for entry in held["ratifications"]] == ratifications
    held = _item(listed, first.id)
    assert [entry["id"] for entry in held["deliveries"]] == [delivery_2, delivery_1]
    assert [entry["id"] for entry in held["ratifications"]] == [
        ratification_2,
        ratification_1,
    ]

    # One more packet, with no record, among five that have them.
    bare = make_packet(admin, association_id, "2025-01")
    with_six = asked()
    listed = _listed(client, association_id)
    set_company(company_id)
    held = _item(listed, bare.id)
    assert (held["deliveries"], held["ratifications"]) == ([], [])

    # The same number of statements for one packet with records as for
    # five and for six: each of the two tables is read once, and the
    # labels of those who recorded once.
    assert len(with_one) == len(with_five) == len(with_six)
    for statements in (with_none, with_one, with_five, with_six):
        assert len([sql for sql in statements if '"packet_delivery"' in sql]) == 1
        assert len([sql for sql in statements if '"packet_ratification"' in sql]) == 1
        # No statement names a journal table: a record is read from its
        # own row.
        assert not any("journal_" in sql for sql in statements)
    # With no record there is nobody's label to read: one statement
    # fewer, and no more than three come with this piece.
    assert len(with_none) == len(with_one) - 1
    of_this_piece = [
        sql
        for sql in with_five
        if '"packet_delivery"' in sql or '"packet_ratification"' in sql
    ]
    assert len(of_this_piece) == 2
    of_staff = [sql for sql in with_five if '"staff_user"' in sql]
    assert len(of_staff) == len([s for s in with_none if '"staff_user"' in s]) + 1

    # One packet's own answer: the names it held, and neither list at any
    # depth.
    for packet in (first, *others, bare):
        response = client.get(f"/api/board-packets/{packet.id}")
        assert response.status_code == 200, response.content
        body = response.json()
        assert list(body) == PACKET_KEYS
        assert not _names(body) & {
            "deliveries",
            "ratifications",
            "recorded_by",
            "recorded_at",
            "given_on",
            "given_to",
            "ratified_on",
        }
    set_company(company_id)
    assert list(BoardPacketItemOut.model_fields) == ITEM_KEYS

    # The fixture's packet, of another association: the fixture's one
    # delivery and one ratification, each by the admin on the day the
    # packet was made, and none of this test's.
    fixture = _listed(client, world.company.association_ids[1])
    set_company(company_id)
    (item,) = fixture["items"]
    fixture_day = made_on(world.company.board_packet_id).isoformat()
    assert [
        {name: value for name, value in entry.items() if name != "recorded_at"}
        for entry in item["deliveries"]
    ] == [
        {
            "id": str(world.company.packet_delivery_id),
            "given_on": fixture_day,
            "method": "email",
            "given_to": "The board",
            "recorded_by": _staff(world, "admin"),
        }
    ]
    assert [
        {name: value for name, value in entry.items() if name != "recorded_at"}
        for entry in item["ratifications"]
    ] == [
        {
            "id": str(world.company.packet_ratification_id),
            "ratified_on": fixture_day,
            "recorded_by": _staff(world, "admin"),
        }
    ]

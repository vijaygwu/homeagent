"""The invoices vendors sent on Work, in the shell's counts and in the
Audit log (criterion 11 of docs/specs/m3-6-a-vendor-sends-an-invoice.md).
Every test is rolled back.
"""

from typing import Any

import pytest

from actions.tests.world import World
from vendorportal.tests.submission_support import (
    REASON,
    RETURN,
    STAFF,
    SUBMIT,
    TYPED,
    Sender,
    give_back,
    new_sender,
    record,
    sent,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def sender(world: World) -> Sender:
    return new_sender(world)


def _kind(client: Any, **query: Any) -> dict[str, Any]:
    kinds = client.get("/api/work/queue", query).json()["kinds"]
    assert kinds[-2]["kind"] == "vendor_submission" and len(kinds) == 13
    found: dict[str, Any] = kinds[-2]
    return found


def test_a_submission_nobody_finished_waits_on_work(
    world: World, sender: Sender
) -> None:
    """protects=criterion 11: what waits is an item of its association, or
    of none where the name was typed, on the queue, the board and in the
    shell's count, which is the number the staff's list has under
    `waiting`;
    fails_when=it is missing, stays after a bill or a return, stands under
    another association, or an item holds what the vendor typed in words;
    no_claim=the page's own words are its test's.
    """
    client = world.client("admin")
    before = client.get("/api/work/waiting").json()
    assert before["vendor_submissions"] == 0
    chosen = sent(world, sender, description="Words of the vendor")
    typed = sent(world, sender, association_name=None, other_association=TYPED)
    everything = _kind(client, scope="all")
    assert everything["count"] == 2
    assert [item["target"]["submission_id"] for item in everything["items"]] == [
        str(chosen),
        str(typed),
    ]
    first = everything["items"][0]
    assert first["title"] == sender.vendor.name
    assert first["total_cents"] == 12_500
    assert first["association"]["id"] == str(sender.books.association_id)
    assert everything["items"][1]["association"] is None
    assert "Words of the vendor" not in str(everything) and TYPED not in str(everything)
    own = _kind(client, association_id=str(sender.books.association_id))
    assert [item["target"]["submission_id"] for item in own["items"]] == [str(chosen)]
    assert _kind(client, association_id=str(world.association_id))["count"] == 0
    board = client.get("/api/work/board", {"scope": "all"}).json()
    assert board["totals"]["vendor_submission"] == 2
    waiting = client.get(STAFF, {"status": "waiting"}).json()["items"]
    after = client.get("/api/work/waiting").json()
    assert after["vendor_submissions"] == len(waiting) == 2

    give_back(world, typed)
    record(world, chosen, sender, "ANOTHER-NUMBER")
    assert _kind(client, scope="all")["count"] == 0
    assert client.get("/api/work/waiting").json()["vendor_submissions"] == 0


def test_work_gives_the_oldest_first(world: World) -> None:
    """protects=work rule 3's order: the oldest first, and no more than
    twenty of them beside an exact count;
    fails_when=the order or the count differs;
    no_claim=every one here is of one day, so the id decides.
    """
    ids = []
    for _ in range(3):
        sender = new_sender(world)
        ids += [str(sent(world, sender)) for _ in range(8)]
    kind = _kind(world.client("manager"), scope="all")
    assert kind["count"] == 24
    assert [item["target"]["submission_id"] for item in kind["items"]] == ids[:20]


def test_the_log_names_the_vendor_and_the_number(world: World, sender: Sender) -> None:
    """protects="Work, the counts and the log": the log names what each of
    the two commands touched, and links to it;
    fails_when=an entry's thing is missing or differs, or holds a text the
    vendor or the person typed;
    no_claim=an entry's payload holds what was stored, and no page shows
    it.
    """
    submission_id = sent(world, sender, invoice_number="L-1")
    give_back(world, submission_id)
    client = world.client("admin")
    for command in (SUBMIT, RETURN):
        (item,) = client.get("/api/audit", {"command_name": command}).json()["items"]
        thing = item["thing"]
        target = {k: v for k, v in thing["target"].items() if v is not None}
        assert target == {
            "page": "vendor_submission",
            "submission_id": str(submission_id),
        }
        held = {k: v for k, v in thing.items() if v is not None and k != "target"}
        assert held == {
            "kind": "vendor_submission",
            "name": sender.vendor.name,
            "invoice_number": "L-1",
            "amount_cents": 12_500,
        }
        assert REASON not in str(thing)

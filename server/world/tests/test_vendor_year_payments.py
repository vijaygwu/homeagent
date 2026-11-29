"""A year's payments to a vendor, by association, against the world's own
files (V2-16).

Two associations of seed 1's small world are replayed through two
different fixed days of 2025. What each then paid each vendor in 2025 is
worked out here from events.jsonl, and from nothing the product answers,
and a vendor's reading is held to it.
"""

from pathlib import Path
from typing import Any

import pytest

from conftest import ApiClient
from world.tests.conftest import Written
from world.tests.loading import read_id_map, read_world
from world.tests.replaying import loaded_dir, read_events, replay

Json = dict[str, Any]

# The day each association's events are replayed through: one at the end
# of a month and one in the middle of another, so that a payment dated
# after a day shows.
THROUGH = {"assoc-001": "2025-03-31", "assoc-002": "2025-05-15"}
# The threshold for payments made in 2025, as the spec writes it.
THRESHOLD_2025 = {
    "cents": 60_000,
    "read_in": "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025)",
}


def paid_in_2025(events: list[Json]) -> dict[str, dict[str, int]]:
    """For each vendor, what each of the two associations paid it in 2025
    through its day: the sum of the `amount_cents` of its
    `vendor_payment_issued` events of that association dated on or before
    that day."""
    paid: dict[str, dict[str, int]] = {}
    for event in events:
        if event["type"] != "vendor_payment_issued":
            continue
        through = THROUGH.get(event["association"])
        if through is None or event["date"] > through:
            continue
        assert event["date"].startswith("2025-")
        assert type(event["amount_cents"]) is int and event["amount_cents"] > 0
        own = paid.setdefault(event["vendor"], {})
        own[event["association"]] = (
            own.get(event["association"], 0) + event["amount_cents"]
        )
    return paid


@pytest.mark.django_db
def test_a_years_payments_are_the_worlds_by_association(
    tmp_path: Path, small_world: Written, staff_password: str, db: None
) -> None:
    """protects=what a vendor's page says each association paid it in a
    year is what the world's events say, by the day each payment was made;
    fails_when=a payment is counted in another association's row, in the
    year of its invoice's day or after the day the replay went through, an
    association that paid nothing has a row, a vendor with no payment has a
    year, or a year's sum is not the sum of its rows;
    no_claim=seed 1 at the small scale, two associations, payments of 2025
    only; the events are the world's own and are not checked here.
    """
    folder = loaded_dir(tmp_path, small_world)
    for association, through in THROUGH.items():
        ran = replay(folder, association, through=through)
        assert ran.exit_code == 0, ran.output
    world, ids = read_world(folder), read_id_map(folder)
    expected = paid_in_2025(read_events(folder))
    names = {row["key"]: row["name"] for row in world["associations"]}
    # The events hold what the test needs: vendors paid by both, by one
    # and by neither, and a payment after each association's day.
    assert sum(1 for own in expected.values() if len(own) == 2) >= 1
    assert sum(1 for own in expected.values() if len(own) == 1) >= 3
    assert len(expected) < len(world["vendors"])
    later = [
        event
        for event in read_events(folder)
        if event["type"] == "vendor_payment_issued"
        and event["association"] in THROUGH
        and THROUGH[event["association"]] < event["date"] < "2026"
    ]
    assert {event["association"] for event in later} == set(THROUGH)

    (admin,) = [row for row in world["staff"] if row["role"] == "admin"]
    client = ApiClient()
    assert client.login(admin["email"], staff_password).status_code == 200
    checked = 0
    for vendor in world["vendors"]:
        response = client.get(
            f"/api/vendors/{ids['vendors'][vendor['key']]}", {"on": "2026-12-15"}
        )
        assert response.status_code == 200, vendor["key"]
        body = response.json()
        own = expected.get(vendor["key"], {})
        if not own:
            # A vendor with no payment has no year.
            assert body["by_year"] == [], vendor["key"]
            assert body["totals"]["paid_cents"] == 0
            continue
        (year,) = body["by_year"]
        # An association that paid the vendor nothing has no row: the rows
        # are those of the events, by the association's name.
        in_order = sorted(own, key=lambda key: (names[key], ids["associations"][key]))
        assert year == {
            "year": 2025,
            "threshold": THRESHOLD_2025,
            "associations": [
                {
                    "association": {
                        "id": ids["associations"][key],
                        "name": names[key],
                    },
                    "paid_cents": own[key],
                    "reached": own[key] >= 60_000,
                }
                for key in in_order
            ],
            "paid_cents": sum(own.values()),
        }, vendor["key"]
        assert body["totals"]["paid_cents"] == sum(own.values())
        checked += 1
    assert checked == len(expected) >= 4

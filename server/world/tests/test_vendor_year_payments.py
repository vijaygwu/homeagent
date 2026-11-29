"""A year's payments to a vendor, by association, against the world's own
files (V2-16).

Two associations of seed 1's small world are replayed through two
different fixed days of 2025, and the third over the end of that year,
into January 2026, where a payment of 2026 pays an invoice of 2025. What
each then paid each vendor in each year is worked out here from
events.jsonl, and from nothing the product answers, and a vendor's reading
is held to it.
"""

from pathlib import Path
from typing import Any

import pytest

from conftest import ApiClient
from world.tests.conftest import Written
from world.tests.loading import read_id_map, read_world, run
from world.tests.replaying import loaded_dir, read_events, replay

Json = dict[str, Any]

# The day each association's events are replayed through: one at the end
# of a month and one in the middle of another, so that a payment dated
# after a day shows, and one in the middle of January 2026, so that a
# payment made in one year for an invoice of the year before shows.
THROUGH = {
    "assoc-001": "2025-03-31",
    "assoc-002": "2025-05-15",
    "assoc-003": "2026-01-15",
}
# The association that is taken over the end of 2025: its events of 2025,
# then the months of 2026 opened, then its events through its day.
OVER_THE_YEAR = "assoc-003"
YEAR_END = "2025-12-31"
# The threshold for payments made in each of the two years, as the spec
# writes them.
THRESHOLD_CENTS = {2025: 60_000, 2026: 200_000}
READ_IN = {
    2025: "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025)",
    2026: "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026)",
}


def paid_by_year(events: list[Json]) -> dict[str, dict[int, dict[str, int]]]:
    """For each vendor and each year, what each association paid it in
    that year through the association's day: the sum of the `amount_cents`
    of its `vendor_payment_issued` events of that association dated on or
    before that day, by the year of the payment's own day."""
    paid: dict[str, dict[int, dict[str, int]]] = {}
    for event in events:
        if event["type"] != "vendor_payment_issued":
            continue
        if event["date"] > THROUGH[event["association"]]:
            continue
        assert type(event["amount_cents"]) is int and event["amount_cents"] > 0
        year = int(event["date"][:4])
        assert year in THRESHOLD_CENTS
        own = paid.setdefault(event["vendor"], {}).setdefault(year, {})
        own[event["association"]] = (
            own.get(event["association"], 0) + event["amount_cents"]
        )
    return paid


def paid_for_the_year_before(events: list[Json]) -> list[Json]:
    """The payments the test replays that were made in 2026 for an invoice
    dated in 2025."""
    invoiced = {
        (event["association"], event["vendor"], event["invoice_number"]): event["date"]
        for event in events
        if event["type"] == "vendor_invoice_received"
    }
    return [
        event
        for event in events
        if event["type"] == "vendor_payment_issued"
        and "2026" <= event["date"] <= THROUGH[event["association"]]
        and invoiced[
            (event["association"], event["vendor"], event["invoice_number"])
        ].startswith("2025-")
    ]


@pytest.mark.django_db
def test_a_years_payments_are_the_worlds_by_association(
    tmp_path: Path, small_world: Written, staff_password: str, db: None
) -> None:
    """protects=what a vendor's page says each association paid it in a
    year is what the world's events say, by the day each payment was made;
    fails_when=a payment is counted in another association's row, in the
    year of its invoice's day or after the day the replay went through, an
    association that paid nothing in a year has a row there, a vendor with
    no payment has a year, a year is held against another year's threshold,
    or a year's sum is not the sum of its rows;
    no_claim=seed 1 at the small scale, its three associations, 2025 and
    half of January 2026; the events are the world's own and are not
    checked here.
    """
    folder = loaded_dir(tmp_path, small_world)
    for association, through in THROUGH.items():
        if association == OVER_THE_YEAR:
            # The months of 2026 are opened once the events of 2025 are in
            # the books; no month is closed.
            ran = replay(folder, association, through=YEAR_END)
            assert ran.exit_code == 0, ran.output
            ran = run(
                "open_year",
                folder,
                "--association",
                association,
                "--first-period",
                "2026-01",
            )
            assert ran.exit_code == 0, ran.output
        ran = replay(folder, association, through=through)
        assert ran.exit_code == 0, ran.output
    world, ids = read_world(folder), read_id_map(folder)
    assert sorted(row["key"] for row in world["associations"]) == sorted(THROUGH)
    events = read_events(folder)
    expected = paid_by_year(events)
    names = {row["key"]: row["name"] for row in world["associations"]}

    # The events hold what the test needs. Vendors paid by several
    # associations in a year, by one and by none.
    payers = [
        len(by_association)
        for own in expected.values()
        for by_association in own.values()
    ]
    assert sum(1 for count in payers if count >= 2) >= 1
    assert sum(1 for count in payers if count == 1) >= 3
    assert len(expected) < len(world["vendors"])
    # A payment after each association's day.
    later = {
        event["association"]
        for event in events
        if event["type"] == "vendor_payment_issued"
        and event["date"] > THROUGH[event["association"]]
    }
    assert later == set(THROUGH)
    # Payments made in 2026 for invoices of 2025, each of them of the
    # association taken over the year's end: counted in the year of its
    # invoice's day, such a payment would stand in 2025.
    crossing = paid_for_the_year_before(events)
    assert len(crossing) >= 3
    assert {event["association"] for event in crossing} == {OVER_THE_YEAR}
    # A vendor with payments in both years, and one paid in 2026 alone.
    assert sum(1 for own in expected.values() if set(own) == {2025, 2026}) >= 1
    assert sum(1 for own in expected.values() if 2026 in own) >= 3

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
        # The newest year first. In a year, an association that paid the
        # vendor nothing has no row: the rows are those of the events, by
        # the association's name.
        assert body["by_year"] == [
            {
                "year": year,
                "threshold": {
                    "cents": THRESHOLD_CENTS[year],
                    "read_in": READ_IN[year],
                },
                "associations": [
                    {
                        "association": {
                            "id": ids["associations"][key],
                            "name": names[key],
                        },
                        "paid_cents": own[year][key],
                        "reached": own[year][key] >= THRESHOLD_CENTS[year],
                    }
                    for key in sorted(
                        own[year],
                        key=lambda key: (names[key], ids["associations"][key]),
                    )
                ],
                "paid_cents": sum(own[year].values()),
            }
            for year in sorted(own, reverse=True)
        ], vendor["key"]
        assert body["totals"]["paid_cents"] == sum(
            cents
            for by_association in own.values()
            for cents in by_association.values()
        )
        checked += 1
    assert checked == len(expected) >= 4

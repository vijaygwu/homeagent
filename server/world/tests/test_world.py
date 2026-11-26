"""The generated company: its shape (C3-3), its keys (C3-4), the entity
rules behind them, and whether the loader's commands will accept it."""

import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from django.core.validators import validate_email

from accounts.models import STAFF_ROLES
from tenancy.models import ASSOCIATION_KINDS, BOARD_TITLES, VENDOR_TRADES
from world.generator import write_world
from world.tests.conftest import Written, read_written

TOP_LEVEL_KEYS = {
    "seed",
    "scale",
    "company",
    "staff",
    "associations",
    "units",
    "persons",
    "ownerships",
    "residencies",
    "board_seats",
    "vendors",
    "staff_assignments",
}
ARRAY_KEYS = {
    "staff": {"key", "email", "role"},
    "associations": {
        "key",
        "name",
        "kind",
        "state",
        "city",
        "postal_code",
        "fiscal_year_start_month",
        "assessment_frequency",
        "assessment_cents_2025",
        "assessment_cents_2026",
        "reserve_cents_2025",
        "reserve_cents_2026",
        "operating_spend_percent",
        "opening_operating_cash_cents",
        "opening_reserve_cash_cents",
        "operating_bank_fee_cents",
        "reserve_interest_bps",
    },
    "units": {"key", "association", "label", "street"},
    "persons": {"key", "full_name", "email", "phone"},
    "ownerships": {"unit", "persons", "start_date"},
    "residencies": {"unit", "persons", "start_date"},
    "board_seats": {"association", "person", "title", "start_date"},
    "vendors": {"key", "name", "trade", "email", "phone"},
    "staff_assignments": {"association", "staff"},
}
FULL_STAFF = [
    ("staff-admin", "admin@example.com", "admin"),
    ("staff-manager-1", "manager1@example.com", "manager"),
    ("staff-manager-2", "manager2@example.com", "manager"),
    ("staff-manager-3", "manager3@example.com", "manager"),
    ("staff-manager-4", "manager4@example.com", "manager"),
    ("staff-manager-5", "manager5@example.com", "manager"),
    ("staff-manager-6", "manager6@example.com", "manager"),
    ("staff-accountant-1", "accountant1@example.com", "accountant"),
    ("staff-accountant-2", "accountant2@example.com", "accountant"),
    ("staff-readonly", "readonly@example.com", "read_only"),
]
TRADES = [
    "landscaping",
    "pool",
    "roofing",
    "plumbing",
    "electrical",
    "hvac",
    "painting",
    "paving",
    "pest_control",
    "janitorial",
    "tree_service",
    "general_handyman",
]
KIND_SUFFIX = {
    "hoa": "Homeowners Association",
    "condo": "Condominiums",
    "townhome": "Townhomes",
}


@pytest.fixture(scope="module", params=[2, 3, 4])
def other_small_world(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> Written:
    """A small world for a seed other than 1."""
    folder: Path = tmp_path_factory.mktemp("world-small-other")
    write_world(folder, request.param, "small")
    return read_written(folder)


def _owners_by_association(world: dict[str, Any]) -> dict[str, list[str]]:
    """Each association's owners, with repeats, in unit order."""
    association_of = {unit["key"]: unit["association"] for unit in world["units"]}
    owners: dict[str, list[str]] = {a["key"]: [] for a in world["associations"]}
    for ownership in world["ownerships"]:
        owners[association_of[ownership["unit"]]] += ownership["persons"]
    return owners


def _share(part: int, whole: int, low: int, high: int) -> bool:
    """Whether part / whole is from low% through high%, in whole numbers."""
    return low * whole <= 100 * part <= high * whole


# C3-3


def test_world_structure_full(full_world: Written) -> None:
    """protects=the generated company has the specified shape;
    fails_when=any count, range or format in C3-3 is off;
    no_claim=seed 1 only.
    """
    world = full_world.world
    assert (world["seed"], world["scale"]) == (1, "full")

    # 1 company.
    assert world["company"] == {
        "key": "company",
        "name": "Synthetic Management Co. (seed 1, full)",
    }

    # 10 staff with the listed emails and roles.
    staff = [(s["key"], s["email"], s["role"]) for s in world["staff"]]
    assert staff == FULL_STAFF

    # 50 associations split 20, 15, 15 by state and 25, 15, 10 by kind.
    associations = world["associations"]
    assert len(associations) == 50
    assert Counter(a["state"] for a in associations) == {"FL": 20, "TX": 15, "CA": 15}
    assert Counter(a["kind"] for a in associations) == {
        "hoa": 25,
        "condo": 15,
        "townhome": 10,
    }
    association_keys = [a["key"] for a in associations]

    # 20 to 399 units each and 4,800 to 5,200 in total.
    units = world["units"]
    units_in = Counter(unit["association"] for unit in units)
    assert sorted(units_in) == association_keys
    assert all(20 <= count <= 399 for count in units_in.values())
    assert 4_800 <= len(units) <= 5_200

    # 1 or 2 owners on every unit; two-owner units between 15% and 25%.
    unit_keys = [unit["key"] for unit in units]
    assert [o["unit"] for o in world["ownerships"]] == unit_keys
    assert all(len(o["persons"]) in (1, 2) for o in world["ownerships"])
    two_owners = sum(1 for o in world["ownerships"] if len(o["persons"]) == 2)
    assert _share(two_owners, len(units), 15, 25)

    # Rented units between 10% and 20%: the residents are not the owners.
    assert [r["unit"] for r in world["residencies"]] == unit_keys
    rented = sum(
        1
        for ownership, residency in zip(
            world["ownerships"], world["residencies"], strict=True
        )
        if residency["persons"] != ownership["persons"]
    )
    assert _share(rented, len(units), 10, 20)

    # 3 to 7 board seats per association with exactly one president, one
    # treasurer and one secretary, all owners in that association.
    owners = _owners_by_association(world)
    seats: dict[str, list[dict[str, Any]]] = {key: [] for key in association_keys}
    for seat in world["board_seats"]:
        seats[seat["association"]].append(seat)
    for key in association_keys:
        titles = Counter(seat["title"] for seat in seats[key])
        assert 3 <= len(seats[key]) <= 7
        assert titles["president"] == 1
        assert titles["treasurer"] == 1
        assert titles["secretary"] == 1
        members = [seat["person"] for seat in seats[key]]
        assert len(set(members)) == len(members)
        assert set(members) <= set(owners[key])

    # 100 to 140 vendors with at least 5 per trade and no repeated name.
    vendors = world["vendors"]
    assert 100 <= len(vendors) <= 140
    per_trade = Counter(vendor["trade"] for vendor in vendors)
    assert sorted(per_trade) == sorted(TRADES)
    assert all(count >= 5 for count in per_trade.values())
    assert len({vendor["name"] for vendor in vendors}) == len(vendors)

    # Exactly one staff assignment per association.
    assigned = [a["association"] for a in world["staff_assignments"]]
    assert assigned == association_keys

    # Every email ends @example.com; every phone matches 555-01\d\d.
    people = world["persons"] + vendors
    emails = [row["email"] for row in world["staff"] + people]
    assert all(email.endswith("@example.com") for email in emails)
    assert all(re.fullmatch(r"555-01\d\d", row["phone"]) for row in people)


# C3-4


def test_world_has_exactly_the_listed_keys(
    full_world: Written, small_world: Written
) -> None:
    """world.json has exactly the spec's keys at the top level, in the
    company object, and in every object of every array."""
    for world in (full_world.world, small_world.world):
        assert set(world) == TOP_LEVEL_KEYS
        assert set(world["company"]) == {"key", "name"}
        for name, keys in ARRAY_KEYS.items():
            assert world[name], name
            assert all(set(row) == keys for row in world[name]), name


# The entity rules the spec states outside C3-3


def test_keys_run_in_creation_order(full_world: Written) -> None:
    """Associations, units, persons and vendors are numbered from 1 in the
    order they appear, and a unit's label is its four-digit number within
    its association."""
    world = full_world.world
    associations = [a["key"] for a in world["associations"]]
    assert associations == [f"assoc-{n:03d}" for n in range(1, 51)]
    assert [p["key"] for p in world["persons"]] == [
        f"person-{n:06d}" for n in range(1, len(world["persons"]) + 1)
    ]
    assert [v["key"] for v in world["vendors"]] == [
        f"vendor-{n:03d}" for n in range(1, len(world["vendors"]) + 1)
    ]
    expected_units = []
    units_in = Counter(unit["association"] for unit in world["units"])
    for association in associations:
        for number in range(1, units_in[association] + 1):
            expected_units.append(
                (f"unit-{association[-3:]}-{number:04d}", association, f"{number:04d}")
            )
    assert [
        (u["key"], u["association"], u["label"]) for u in world["units"]
    ] == expected_units


def test_association_rules(full_world: Written) -> None:
    """Names are a last name plus the kind's words and never repeat; the
    fiscal year starts in January; frequencies split 35, 10, 5; the 2025
    amount is whole dollars from 150 to 650 and 2026 is 0% to 8% above it,
    rounded to a cent."""
    associations = full_world.world["associations"]
    names = [a["name"] for a in associations]
    assert len(set(names)) == len(names)
    for association in associations:
        suffix = KIND_SUFFIX[association["kind"]]
        assert re.fullmatch(rf"\S.* {suffix}( [2-9])?", association["name"])
        assert association["fiscal_year_start_month"] == 1
        assert re.fullmatch(r"\d{5}", association["postal_code"])
        cents_2025 = association["assessment_cents_2025"]
        assert cents_2025 % 100 == 0
        assert 15_000 <= cents_2025 <= 65_000
        assert association["assessment_cents_2026"] in [
            (cents_2025 * (100 + percent) + 50) // 100 for percent in range(9)
        ]
    assert Counter(a["assessment_frequency"] for a in associations) == {
        "monthly": 35,
        "quarterly": 10,
        "annual": 5,
    }


def test_persons_are_created_as_units_need_them(full_world: Written) -> None:
    """Walking units in order, owners before residents, each new person is
    the next person key: nobody is created early, late or unused. Every
    ownership, residency and board seat starts on 2025-01-01."""
    world = full_world.world
    seen: dict[str, bool] = {}
    first_seen = []
    for ownership, residency in zip(
        world["ownerships"], world["residencies"], strict=True
    ):
        for person in ownership["persons"] + residency["persons"]:
            if person not in seen:
                seen[person] = True
                first_seen.append(person)
    assert first_seen == [person["key"] for person in world["persons"]]
    for person in world["persons"]:
        assert person["email"] == f"{person['key']}@example.com"
    for name in ("ownerships", "residencies", "board_seats"):
        assert all(row["start_date"] == "2025-01-01" for row in world[name]), name


def test_streets_and_phones_are_drawn_per_row(full_world: Written) -> None:
    """Each unit gets its own street address and each person and vendor its
    own phone draw: streets almost never repeat, and all 100 phone endings
    occur."""
    world = full_world.world
    streets = {unit["street"] for unit in world["units"]}
    assert 100 * len(streets) >= 99 * len(world["units"])
    for name in ("persons", "vendors"):
        endings = {row["phone"][-2:] for row in world[name]}
        assert len(endings) > 50, name
    assert len({person["phone"] for person in world["persons"]}) == 100


def test_owner_reuse_and_tenants(full_world: Written) -> None:
    """About 3% of units have as first owner an earlier owner of the same
    association; nobody owns in two associations or twice in one unit; a
    rented unit has 1 to 3 tenants who own nothing."""
    world = full_world.world
    association_of = {unit["key"]: unit["association"] for unit in world["units"]}
    owned_in: dict[str, str] = {}
    reused = 0
    for ownership in world["ownerships"]:
        association = association_of[ownership["unit"]]
        persons = ownership["persons"]
        assert len(set(persons)) == len(persons)
        for position, person in enumerate(persons):
            if person in owned_in:
                assert position == 0
                assert owned_in[person] == association
                reused += 1
            owned_in[person] = association
    # 3% of 4,878 units is 146; 1.5% to 4.5% is more than six deviations wide.
    assert 15 * len(world["units"]) <= 1_000 * reused <= 45 * len(world["units"])

    tenant_counts: Counter[int] = Counter()
    for ownership, residency in zip(
        world["ownerships"], world["residencies"], strict=True
    ):
        if residency["persons"] == ownership["persons"]:
            continue
        tenant_counts[len(residency["persons"])] += 1
        assert not any(person in owned_in for person in residency["persons"])
    assert sorted(tenant_counts) == [1, 2, 3]


def test_board_titles_follow_the_seating_order(full_world: Written) -> None:
    """Within an association the seats read president, treasurer, secretary,
    then vice president if there are four or more, then directors. Every
    board size from 3 to 7 occurs."""
    world = full_world.world
    titles: dict[str, list[str]] = {a["key"]: [] for a in world["associations"]}
    for seat in world["board_seats"]:
        titles[seat["association"]].append(seat["title"])
    order = ["president", "treasurer", "secretary", "vice_president"]
    for seated in titles.values():
        expected = order[: len(seated)] + ["director"] * (len(seated) - 4)
        assert seated == expected
    assert sorted({len(seated) for seated in titles.values()}) == [3, 4, 5, 6, 7]


def test_vendor_rules(full_world: Written) -> None:
    """The first 60 vendors are 5 per trade in trade-list order, the rest
    spread over the trades, and each email is the vendor's key."""
    vendors = full_world.world["vendors"]
    first_60 = [vendor["trade"] for vendor in vendors[:60]]
    assert first_60 == [trade for trade in TRADES for _ in range(5)]
    assert len({vendor["trade"] for vendor in vendors[60:]}) > 6
    for vendor in vendors:
        assert vendor["email"] == f"{vendor['key']}@example.com"


def test_staff_assignments_rotate_over_six_managers(full_world: Written) -> None:
    """Association i, counted from 0, goes to staff-manager-<(i mod 6) + 1>."""
    world = full_world.world
    assert world["staff_assignments"] == [
        {"association": f"assoc-{i + 1:03d}", "staff": f"staff-manager-{i % 6 + 1}"}
        for i in range(50)
    ]


# What the loader will send to the commands


def _assert_fits_command_payloads(world: dict[str, Any]) -> None:
    """Every value is one that child 2's payload rules and child 1's table
    constraints accept: text of 1 to 200 characters with no surrounding
    whitespace, valid lowercase emails, two-letter states, listed kinds,
    trades, titles and roles, unique names and labels, 1 to 4 distinct
    owners, 0 to 8 distinct residents, real dates, and references that
    resolve."""

    def text(value: Any) -> bool:
        return (
            isinstance(value, str) and 1 <= len(value) <= 200 and value == value.strip()
        )

    association_keys = [a["key"] for a in world["associations"]]
    unit_keys = [u["key"] for u in world["units"]]
    person_keys = {p["key"]: True for p in world["persons"]}
    staff_keys = [s["key"] for s in world["staff"]]

    assert text(world["company"]["name"])
    for staff in world["staff"]:
        assert staff["role"] in STAFF_ROLES
        assert staff["email"] == staff["email"].lower()
        validate_email(staff["email"])
    assert len({s["email"] for s in world["staff"]}) == len(world["staff"])
    assert len(set(staff_keys)) == len(staff_keys)

    # create_association, and unique (company, name).
    for association in world["associations"]:
        assert text(association["name"])
        assert association["kind"] in ASSOCIATION_KINDS
        assert re.fullmatch(r"[A-Z]{2}", association["state"])
        assert 1 <= association["fiscal_year_start_month"] <= 12
        assert text(association["city"]) and text(association["postal_code"])
    names = [a["name"] for a in world["associations"]]
    assert len(set(names)) == len(names)
    assert len(set(association_keys)) == len(association_keys)

    # create_unit, and unique (association, label).
    for unit in world["units"]:
        assert unit["association"] in association_keys
        assert text(unit["label"]) and text(unit["street"])
    labels = [(u["association"], u["label"]) for u in world["units"]]
    assert len(set(labels)) == len(labels)
    assert len(set(unit_keys)) == len(unit_keys)

    # create_person and create_vendor.
    for row in world["persons"] + world["vendors"]:
        assert text(row.get("full_name", row.get("name")))
        assert text(row["phone"])
        assert row["email"] == row["email"].lower()
        validate_email(row["email"])
    for vendor in world["vendors"]:
        assert vendor["trade"] in VENDOR_TRADES
    vendor_names = [v["name"] for v in world["vendors"]]
    assert len(set(vendor_names)) == len(vendor_names)

    # set_ownership (1 to 4 persons) and set_residency (0 to 8), one per unit.
    for name, fewest, most in (("ownerships", 1, 4), ("residencies", 0, 8)):
        assert [row["unit"] for row in world[name]] == unit_keys
        for row in world[name]:
            persons = row["persons"]
            assert fewest <= len(persons) <= most
            assert len(set(persons)) == len(persons)
            assert all(person in person_keys for person in persons)
            assert date.fromisoformat(row["start_date"])

    # set_board_seat: one open seat per person per association.
    for seat in world["board_seats"]:
        assert seat["association"] in association_keys
        assert seat["person"] in person_keys
        assert seat["title"] in BOARD_TITLES
        assert date.fromisoformat(seat["start_date"])
    seated = [(s["association"], s["person"]) for s in world["board_seats"]]
    assert len(set(seated)) == len(seated)

    # assign_staff.
    for assignment in world["staff_assignments"]:
        assert assignment["association"] in association_keys
        assert assignment["staff"] in staff_keys
    pairs = [(a["association"], a["staff"]) for a in world["staff_assignments"]]
    assert len(set(pairs)) == len(pairs)


def test_full_world_fits_the_command_payloads(full_world: Written) -> None:
    """Seed 1 at full scale holds nothing a command payload or a table
    constraint would reject."""
    _assert_fits_command_payloads(full_world.world)


# Small scale


def test_small_world_fits_the_command_payloads(other_small_world: Written) -> None:
    """Small worlds for other seeds also hold nothing a command would reject,
    and every person in them is used."""
    world = other_small_world.world
    _assert_fits_command_payloads(world)
    used = {
        person: True
        for name in ("ownerships", "residencies")
        for row in world[name]
        for person in row["persons"]
    }
    assert sorted(used) == [person["key"] for person in world["persons"]]


def test_small_world_structure(
    small_world: Written, other_small_world: Written
) -> None:
    """Small scale has the admin and one manager; 3 associations, one per
    state, kind and frequency, of 50 to 150 units; 24 vendors, 2 per trade
    in trade-list order; and every association assigned to the one manager."""
    for world in (small_world.world, other_small_world.world):
        assert world["scale"] == "small"
        assert world["company"]["name"] == (
            f"Synthetic Management Co. (seed {world['seed']}, small)"
        )
        assert [(s["key"], s["email"], s["role"]) for s in world["staff"]] == [
            ("staff-admin", "admin@example.com", "admin"),
            ("staff-manager-1", "manager1@example.com", "manager"),
        ]
        associations = world["associations"]
        assert [a["key"] for a in associations] == [
            "assoc-001",
            "assoc-002",
            "assoc-003",
        ]
        assert sorted(a["state"] for a in associations) == ["CA", "FL", "TX"]
        assert sorted(a["kind"] for a in associations) == ["condo", "hoa", "townhome"]
        assert sorted(a["assessment_frequency"] for a in associations) == [
            "annual",
            "monthly",
            "quarterly",
        ]
        units_in = Counter(unit["association"] for unit in world["units"])
        assert len(units_in) == 3
        assert all(50 <= count <= 150 for count in units_in.values())
        assert [v["trade"] for v in world["vendors"]] == [
            trade for trade in TRADES for _ in range(2)
        ]
        assert world["staff_assignments"] == [
            {"association": a["key"], "staff": "staff-manager-1"} for a in associations
        ]
        seats = Counter(seat["association"] for seat in world["board_seats"])
        assert all(3 <= seats[a["key"]] <= 7 for a in associations)

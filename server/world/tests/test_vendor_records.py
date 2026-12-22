"""The world's vendor records (V2-1 to V2-5): the file `vendor_records.py`
writes beside a world, from world.json alone.

No test here needs a database. What the table of draws and the four rules
give is worked out again in this file, from world.json and a stream seeded
as the spec says, and not by the module.
"""

import ast
import datetime
import hashlib
import json
import random
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from actions.registry import CommandPayload
from vendors.commands.record_vendor_insurance import RecordVendorInsurancePayload
from vendors.commands.record_vendor_license import RecordVendorLicensePayload
from vendors.commands.record_vendor_tax_form import RecordVendorTaxFormPayload
from vendors.standing import StandingFacts, vendor_standing
from world import params, vendor_records
from world.generator import EVENTS_FILE, WORLD_FILE, write_world
from world.tests.conftest import Written, file_hashes
from world.tests.loading import run
from world.tests.test_documents import world_rule_faults
from world.vendor_records import (
    REPORT_FILE,
    VENDOR_RECORDS_FILE,
    VendorRecordsError,
    build,
    few_places,
    write_vendor_records,
)

Json = dict[str, Any]

# The spec's table of draws: the bound of each of a vendor's eleven draws,
# in order.
BOUNDS = [12, 28, 8, 8, 6, 1_000_000, 1_000_000, 12, 5, 1_000_000, 12]
SEED_OFFSET = 7_000_003
# What draw 3 chooses from.
CLASSIFICATIONS = [
    "c_corporation",
    "c_corporation",
    "s_corporation",
    "s_corporation",
    "limited_liability_company",
    "limited_liability_company",
    "partnership",
    "individual",
]
# The two lists a carrier is made of, written out here.
INSURER_NAMES = [
    "Alderwick",
    "Brambleton",
    "Corvane",
    "Dunmere",
    "Elmhollow",
    "Fenwright",
    "Garrowby",
    "Halvering",
]
INSURER_KINDS = ["Casualty", "Indemnity", "Assurance", "Surety", "Property", "General"]
LICENSED_TRADES = ["roofing", "plumbing", "electrical", "hvac", "pest_control", "pool"]
ISSUER = "Demo licensing board"
# The names a line of each kind holds, and no other.
NAMES = {
    "tax_form": {"key", "vendor", "record", "received_on", "tax_classification"},
    "insurance": {
        "key",
        "vendor",
        "record",
        "kind",
        "carrier",
        "policy_number",
        "expires_on",
    },
    "license": {"key", "vendor", "record", "license_number", "issued_by", "expires_on"},
}
# The stated day the five are told against, and the two days on which every
# other vendor is still in good standing.
STATED_DAY = datetime.date(2026, 12, 15)
QUIET_DAYS = (datetime.date(2026, 11, 28), datetime.date(2030, 12, 1))
# The k of each of the five, with the state its vendor stands in on the
# stated day.
THE_FEW = {
    4: "no_tax_form",
    6: "insurance_expired",
    8: "license_expired",
    10: "insurance_expiring",
    11: "license_expiring",
}


@dataclass(frozen=True)
class Folder:
    """One world with its vendor records, read back from its folder."""

    label: str
    path: Path
    world: Json
    lines: list[Json]

    @property
    def vendors(self) -> list[Json]:
        """The world's vendors in key order."""
        return sorted(self.world["vendors"], key=lambda vendor: vendor["key"])

    def lines_of(self, vendor_key: str) -> list[Json]:
        return [line for line in self.lines if line["vendor"] == vendor_key]


def read_lines(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def read_folder(label: str, path: Path) -> Folder:
    return Folder(
        label=label,
        path=path,
        world=json.loads((path / WORLD_FILE).read_bytes()),
        lines=read_lines(path / VENDOR_RECORDS_FILE),
    )


@pytest.fixture(scope="session")
def folders(
    tmp_path_factory: pytest.TempPathFactory, full_world: Written, small_world: Written
) -> list[Folder]:
    """Seeds 1 to 5 at small scale and seed 1 at full scale, each in a
    folder of its own with the file `write_vendor_records` wrote. The last
    is the full one."""
    made = []
    for seed in range(1, 6):
        path = tmp_path_factory.mktemp(f"vendor-records-small-{seed}")
        if seed == 1:
            for name in (WORLD_FILE, EVENTS_FILE):
                shutil.copy(small_world.folder / name, path / name)
        else:
            write_world(path, seed, "small")
        write_vendor_records(path)
        made.append(read_folder(f"seed {seed} small", path))
    path = tmp_path_factory.mktemp("vendor-records-full")
    for name in (WORLD_FILE, EVENTS_FILE):
        shutil.copy(full_world.folder / name, path / name)
    write_vendor_records(path)
    made.append(read_folder("seed 1 full", path))
    return made


@pytest.fixture(scope="session")
def full(folders: list[Folder]) -> Folder:
    """Seed 1 at full scale."""
    return folders[-1]


# --- What the table and the rules give, worked out here ----------------------------


def draws_of(world: Json) -> list[list[int]]:
    """Every vendor's eleven draws, in key order, from a stream seeded with
    the seed and the offset."""
    stream = random.Random(world["seed"] + SEED_OFFSET)
    return [[stream.randrange(bound) for bound in BOUNDS] for _ in world["vendors"]]


def place_of(k: int, count: int) -> int:
    """The place, counted from 1, of the vendor that differs for `k`."""
    return 1 + (k * count) // 12


def expected_lines(world: Json) -> list[Json]:
    """The lines of the file for `world`, by the table of draws, the four
    rules and the table of the few."""
    vendors = sorted(world["vendors"], key=lambda vendor: vendor["key"])
    differs = {place_of(k, len(vendors)): k for k in THE_FEW}
    assert len(differs) == 5
    lines: list[Json] = []
    for place, (vendor, drawn) in enumerate(
        zip(vendors, draws_of(world), strict=True), start=1
    ):
        key = vendor["key"]
        k = differs.get(place)
        if k != 4:
            lines.append(
                {
                    "key": f"{key}:tax-form:1",
                    "vendor": key,
                    "record": "tax_form",
                    "received_on": datetime.date(
                        2024, drawn[0] + 1, drawn[1] + 1
                    ).isoformat(),
                    "tax_classification": CLASSIFICATIONS[drawn[2]],
                }
            )
        carrier = f"{INSURER_NAMES[drawn[3]]} {INSURER_KINDS[drawn[4]]} Mutual"
        cover = [
            datetime.date(2026, drawn[7] + 1, 1),
            datetime.date(2031, drawn[7] + 1, 1),
        ]
        liability = list(cover)
        if k == 6:
            liability = [datetime.date(2026, 6, 30)]
        if k == 10:
            liability[1] = datetime.date(2027, 1, 9)
        kinds = [("general_liability", f"DEMO-GL-{drawn[5]:06d}", liability)]
        if drawn[8] < 4:
            kinds.append(("workers_compensation", f"DEMO-WC-{drawn[6]:06d}", cover))
        for kind, number, ends in kinds:
            for count, day in enumerate(ends, start=1):
                lines.append(
                    {
                        "key": f"{key}:insurance:{kind}:{count}",
                        "vendor": key,
                        "record": "insurance",
                        "kind": kind,
                        "carrier": carrier,
                        "policy_number": number,
                        "expires_on": day.isoformat(),
                    }
                )
        licensed = vendor["trade"] in LICENSED_TRADES or k in (8, 11)
        ends = [
            datetime.date(2026, drawn[10] + 1, 1),
            datetime.date(2031, drawn[10] + 1, 1),
        ]
        if k == 8:
            ends = [datetime.date(2026, 9, 30)]
        if k == 11:
            ends[1] = datetime.date(2027, 1, 4)
        if licensed:
            for count, day in enumerate(ends, start=1):
                lines.append(
                    {
                        "key": f"{key}:license:{count}",
                        "vendor": key,
                        "record": "license",
                        "license_number": f"DEMO-LIC-{drawn[9]:06d}",
                        "issued_by": ISSUER,
                        "expires_on": day.isoformat(),
                    }
                )
    return lines


def facts_of(lines: list[Json]) -> StandingFacts:
    """The five facts of one vendor from its lines: the row that stands
    is the one written last, of a kind of cover and of a license number,
    since the lines are recorded in file order. Nothing is required in the
    world, so the two facts of a requirement are false."""
    cover: dict[str, datetime.date] = {}
    licenses: dict[str, datetime.date] = {}
    for line in lines:
        if line["record"] == "insurance":
            cover[line["kind"]] = datetime.date.fromisoformat(line["expires_on"])
        elif line["record"] == "license":
            licenses[line["license_number"]] = datetime.date.fromisoformat(
                line["expires_on"]
            )
    return StandingFacts(
        tax_form_on_file=any(line["record"] == "tax_form" for line in lines),
        insured_through=min(cover.values(), default=None),
        licensed_through=min(licenses.values(), default=None),
        insurance_missing=False,
        insurance_below=False,
    )


def standing_of(folder: Folder, vendor_key: str, on: datetime.date) -> str:
    return vendor_standing(facts_of(folder.lines_of(vendor_key)), on)


# --- V2-1 --------------------------------------------------------------------------


def test_vendor_records_are_deterministic(
    folders: list[Folder], tmp_path: Path
) -> None:
    """protects=the same seed gives the same file and leaves the world's
    own files alone;
    fails_when=a byte differs between runs, or another file changes;
    no_claim=seeds 1 to 5 small, seed 1 full.
    """
    for folder in folders:
        before = {
            path.name: path.read_bytes() for path in sorted(folder.path.iterdir())
        }
        assert {VENDOR_RECORDS_FILE, WORLD_FILE} <= set(before), folder.label
        write_vendor_records(folder.path)
        after = {path.name: path.read_bytes() for path in sorted(folder.path.iterdir())}
        assert after == before, folder.label
        # The file is ASCII, one JSON object a line, keys sorted.
        text = before[VENDOR_RECORDS_FILE].decode("ascii")
        assert text.endswith("\n") and "\r" not in text
        for line in text.splitlines():
            assert line == json.dumps(
                json.loads(line), sort_keys=True, separators=(",", ":")
            )

    # A folder as the generator wrote it, with one more file and a report:
    # only the one file is added, and world.json and events.jsonl are what
    # they were.
    write_world(tmp_path, 3, "small")
    (tmp_path / "notes.txt").write_text("keep")
    (tmp_path / REPORT_FILE).write_text("{}")
    world_hashes = file_hashes(tmp_path)
    summary = write_vendor_records(tmp_path)
    assert sorted(path.name for path in tmp_path.iterdir()) == sorted(
        [WORLD_FILE, EVENTS_FILE, "notes.txt", REPORT_FILE, VENDOR_RECORDS_FILE]
    )
    assert file_hashes(tmp_path) == world_hashes
    assert (tmp_path / "notes.txt").read_text() == "keep"
    assert (tmp_path / REPORT_FILE).read_text() == "{}"
    assert summary.path == tmp_path / VENDOR_RECORDS_FILE
    content = (tmp_path / VENDOR_RECORDS_FILE).read_bytes()
    assert summary.sha256 == hashlib.sha256(content).hexdigest()
    assert summary.lines == len(content.splitlines())
    # The same seed in another folder gives the same bytes.
    seed_3 = next(folder for folder in folders if folder.label == "seed 3 small")
    assert content == (seed_3.path / VENDOR_RECORDS_FILE).read_bytes()
    # And another seed gives others.
    seed_2 = next(folder for folder in folders if folder.label == "seed 2 small")
    assert content != (seed_2.path / VENDOR_RECORDS_FILE).read_bytes()


def test_the_new_parameter_is_the_specified_one() -> None:
    """protects=the records' stream is seeded with the seed and an offset of
    its own, 7,000,003, so that no draw of an older stream moves;
    fails_when=the offset is another, is one an older stream uses, or does
    not stand last in the parameters;
    no_claim=the tests of the parameters themselves are unchanged.
    """
    assert params.VENDOR_RECORDS_SEED_OFFSET == 7_000_003 == SEED_OFFSET
    offsets = [
        params.MONEY_SEED_OFFSET,
        params.BANK_SEED_OFFSET,
        params.MAIL_SEED_OFFSET,
        params.DOCUMENTS_SEED_OFFSET,
        params.QUESTIONS_SEED_OFFSET,
        params.REPORTS_SEED_OFFSET,
        params.VENDOR_RECORDS_SEED_OFFSET,
    ]
    assert len(set(offsets)) == 7 and 0 not in offsets
    assert offsets == sorted(offsets)
    source = Path(params.__file__).read_text().rstrip().splitlines()
    assert source[-1] == "VENDOR_RECORDS_SEED_OFFSET = 7_000_003"


# --- V2-2 --------------------------------------------------------------------------


def test_rows_follow_the_draws_and_the_rules(folders: list[Folder]) -> None:
    """protects=every vendor's rows are those the table of draws and the
    rules give, and the five that differ are at their places;
    fails_when=a row is missing, added, out of order or holds another
    value than the draws give, a key does not count from 1 with the
    earlier row first, or a line is outside its command's payload rules;
    no_claim=seeds 1 to 5 small, seed 1 full.
    """
    assert [folder.label for folder in folders] == [
        *(f"seed {seed} small" for seed in range(1, 6)),
        "seed 1 full",
    ]
    assert [len(folder.vendors) for folder in folders] == [24] * 5 + [122]
    payloads: dict[str, type[CommandPayload]] = {
        "tax_form": RecordVendorTaxFormPayload,
        "insurance": RecordVendorInsurancePayload,
        "license": RecordVendorLicensePayload,
    }
    for folder in folders:
        assert folder.lines == expected_lines(folder.world), folder.label
        vendors = folder.vendors
        # The lines are in key order of their vendors, and a vendor's lines
        # stand in the order of the four rules.
        order = {vendor["key"]: place for place, vendor in enumerate(vendors)}
        places = [order[line["vendor"]] for line in folder.lines]
        assert places == sorted(places), folder.label
        assert len({line["key"] for line in folder.lines}) == len(folder.lines)
        kinds_in_order = ["tax_form", "insurance", "license"]
        for vendor in vendors:
            own = folder.lines_of(vendor["key"])
            ranks = [kinds_in_order.index(line["record"]) for line in own]
            assert ranks == sorted(ranks), vendor["key"]
            # Each key counts the rows of its kind from 1, the earlier row
            # first, so that the row in force is recorded last.
            groups: dict[str, list[Json]] = {}
            for line in own:
                groups.setdefault(line["key"].rsplit(":", 1)[0], []).append(line)
            for prefix, group in groups.items():
                assert [line["key"] for line in group] == [
                    f"{prefix}:{count}" for count in range(1, len(group) + 1)
                ]
                days = [line.get("expires_on", "") for line in group]
                assert days == sorted(days), prefix
                assert len(group) <= 2
        for line in folder.lines:
            assert set(line) == NAMES[line["record"]], line["key"]
            assert line["key"].startswith(f"{line['vendor']}:")
            # Every line passes the payload rules of its command, and is
            # stored as it is written.
            fields = {
                name: value
                for name, value in line.items()
                if name not in ("key", "vendor", "record")
            }
            payload = payloads[line["record"]].model_validate(
                {"vendor_id": "01960000-0000-7000-8000-000000000001", **fields}
            )
            assert json.loads(payload.model_dump_json(exclude={"vendor_id"})) == fields

        # The five are at their places and differ as the table says.
        count = len(vendors)
        few = {k: vendors[place_of(k, count) - 1] for k in THE_FEW}
        assert few_places(count) == {k: place_of(k, count) for k in THE_FEW}
        records = {
            k: [line["key"].split(":", 1)[1] for line in folder.lines_of(v["key"])]
            for k, v in few.items()
        }
        assert not any(key.startswith("tax-form") for key in records[4])
        for k in (6, 8, 10, 11):
            assert records[k][0] == "tax-form:1"
        liability = [
            line
            for line in folder.lines_of(few[6]["key"])
            if line.get("kind") == "general_liability"
        ]
        assert [line["expires_on"] for line in liability] == ["2026-06-30"]
        licenses = [
            line
            for line in folder.lines_of(few[8]["key"])
            if line["record"] == "license"
        ]
        assert [line["expires_on"] for line in licenses] == ["2026-09-30"]
        liability = [
            line
            for line in folder.lines_of(few[10]["key"])
            if line.get("kind") == "general_liability"
        ]
        assert [line["expires_on"] for line in liability][1] == "2027-01-09"
        licenses = [
            line
            for line in folder.lines_of(few[11]["key"])
            if line["record"] == "license"
        ]
        assert [line["expires_on"] for line in licenses][1] == "2027-01-04"
        # Every other vendor has one tax form, two rows of general
        # liability, and two rows of a license exactly when its trade is
        # one of the six.
        others = [vendor for vendor in vendors if vendor not in few.values()]
        assert len(others) == count - 5
        for vendor in others:
            keys = [
                line["key"].split(":", 1)[1] for line in folder.lines_of(vendor["key"])
            ]
            assert keys[:3] == [
                "tax-form:1",
                "insurance:general_liability:1",
                "insurance:general_liability:2",
            ]
            assert ("license:2" in keys) == (vendor["trade"] in LICENSED_TRADES)
            assert ("license:1" in keys) == (vendor["trade"] in LICENSED_TRADES)


def test_too_few_vendors_for_the_five(small_world: Written) -> None:
    """protects=the five that differ are five vendors, or the module says
    why they cannot be;
    fails_when=two of the five places are one for a world of twelve
    vendors or more, or a world with too few vendors, or with none named,
    is given records and no error;
    no_claim=worlds of 0 to 199 vendors.
    """
    for count in range(12, 200):
        assert len(set(few_places(count).values())) == 5
        assert max(few_places(count).values()) <= count
    for count in (0, 1, 2, 5, 6):
        with pytest.raises(VendorRecordsError):
            few_places(count)
    world = {**small_world.world, "vendors": small_world.world["vendors"][:5]}
    with pytest.raises(VendorRecordsError, match="too few"):
        build(world)
    with pytest.raises(VendorRecordsError, match="vendors"):
        build({"seed": 1, "scale": "small"})


# --- V2-3 --------------------------------------------------------------------------


class Stream(random.Random):
    """Stands in for the stream: it records the bound of every draw and
    answers a number of its own choosing below it."""

    def __init__(self, answer: int = 0) -> None:
        super().__init__(0)
        self.bounds: list[int] = []
        self.answer = answer

    def randrange(self, start: int, stop: int | None = None, step: int = 1) -> int:
        assert stop is None and step == 1, "a draw is randrange with one bound"
        self.bounds.append(start)
        return self.answer % start


def test_draw_order(folders: list[Folder]) -> None:
    """protects=adding nothing moves a vendor's draws;
    fails_when=a draw is skipped for a vendor whose trade has no license,
    for one of the five or for one with no workers' compensation, or the
    order or a bound differs from the table;
    no_claim=a stub stands in for the stream.
    """
    assert [bound for _, bound in vendor_records.DRAWS] == BOUNDS
    assert [name for name, _ in vendor_records.DRAWS] == [
        "tax_form_month",
        "tax_form_day",
        "classification",
        "carrier_name",
        "carrier_kind",
        "liability_policy",
        "compensation_policy",
        "cover_month",
        "compensation",
        "license_number",
        "license_month",
    ]
    for folder in (folders[0], folders[-1]):
        vendors = folder.vendors
        trades = {vendor["trade"] for vendor in vendors}
        # Trades with a license and without one are both among them.
        assert trades & set(LICENSED_TRADES) and trades - set(LICENSED_TRADES)
        for answer in (0, 3, 4, 999_999):
            stream = Stream(answer)
            built = build(folder.world, stream)
            # Eleven draws for each vendor, in key order, each run in the
            # order of the table with the table's bounds, whatever the
            # vendor's trade or place and whether or not it has workers'
            # compensation.
            assert stream.bounds == BOUNDS * len(vendors), (folder.label, answer)
            assert built.draws == [[answer % bound for bound in BOUNDS]] * len(vendors)
            has_compensation = any(
                line.get("kind") == "workers_compensation" for line in built.lines
            )
            assert has_compensation == (answer % 5 < 4)
        # The module's own stream is the seed and the offset, and nothing
        # else is drawn.
        assert build(folder.world).draws == draws_of(folder.world)


# What the founder should see, for seed 1 at full scale.
DRAWS_SHA256 = "876e565f55cd3e0c57184f78e5b9761ef7430caf8d5b1964a8544b4ada7f63e1"
FIRST_VENDOR_DRAWS = [6, 18, 0, 2, 5, 222869, 277802, 5, 4, 119833, 0]
# Place, key, name, trade and state on 2026-12-15 of each of the five.
THE_FIVE = [
    (41, "vendor-041", "Benjamin, Tucker and Moore", "pest_control", "no_tax_form"),
    (62, "vendor-062", "Collins, Johnson and Bryant", "plumbing", "insurance_expired"),
    (82, "vendor-082", "Chan-Mitchell", "landscaping", "license_expired"),
    (102, "vendor-102", "Robinson Group 2", "pool", "insurance_expiring"),
    (
        112,
        "vendor-112",
        "Reid, Scott and Cunningham",
        "tree_service",
        "license_expiring",
    ),
]


def test_the_five_are_what_the_founder_should_see(
    full: Folder, folders: list[Folder]
) -> None:
    """protects=the figures the spec states for seed 1 at full scale are
    the ones the build gives;
    fails_when=the draws' hash, the draws of the first vendor, one of the
    four counts or one of the five vendors differs, or a vendor's standing
    on one of the three stated days is another;
    no_claim=seed 1; the other seeds are held to the rule and not to
    figures.
    """
    built = build(full.world)
    text = "".join(",".join(str(draw) for draw in row) + "\n" for row in built.draws)
    assert hashlib.sha256(text.encode("ascii")).hexdigest() == DRAWS_SHA256
    assert built.draws[0] == FIRST_VENDOR_DRAWS
    assert draws_of(full.world)[0] == FIRST_VENDOR_DRAWS

    assert len(full.lines) == 695
    counts = {
        "tax_form": sum(1 for line in full.lines if line["record"] == "tax_form"),
        "general_liability": sum(
            1 for line in full.lines if line.get("kind") == "general_liability"
        ),
        "workers_compensation": sum(
            1 for line in full.lines if line.get("kind") == "workers_compensation"
        ),
        "license": sum(1 for line in full.lines if line["record"] == "license"),
    }
    assert counts == {
        "tax_form": 121,
        "general_liability": 243,
        "workers_compensation": 196,
        "license": 135,
    }

    vendors = full.vendors
    assert len(vendors) == 122
    for place, key, name, trade, _ in THE_FIVE:
        vendor = vendors[place - 1]
        assert (vendor["key"], vendor["name"], vendor["trade"]) == (key, name, trade)
    assert sorted(place_of(k, 122) for k in THE_FEW) == [row[0] for row in THE_FIVE]

    def line(key: str) -> Json:
        (found,) = [row for row in full.lines if row["key"] == key]
        return found

    # No tax form; cover and a license in force.
    assert not any(row["record"] == "tax_form" for row in full.lines_of("vendor-041"))
    assert line("vendor-041:insurance:general_liability:2")["expires_on"] > "2031"
    assert line("vendor-041:license:2")["expires_on"] > "2031"
    # A form received 2024-10-11, `individual`; one certificate, expired.
    assert line("vendor-062:tax-form:1") == {
        "key": "vendor-062:tax-form:1",
        "vendor": "vendor-062",
        "record": "tax_form",
        "received_on": "2024-10-11",
        "tax_classification": "individual",
    }
    assert [
        row for row in full.lines_of("vendor-062") if row["record"] == "insurance"
    ] == [
        {
            "key": "vendor-062:insurance:general_liability:1",
            "vendor": "vendor-062",
            "record": "insurance",
            "kind": "general_liability",
            "carrier": "Fenwright Surety Mutual",
            "policy_number": "DEMO-GL-458311",
            "expires_on": "2026-06-30",
        }
    ]
    assert [
        row["key"] for row in full.lines_of("vendor-062") if row["record"] == "license"
    ] == ["vendor-062:license:1", "vendor-062:license:2"]
    # A form received 2024-10-02; one license, expired.
    assert line("vendor-082:tax-form:1")["received_on"] == "2024-10-02"
    assert [
        row for row in full.lines_of("vendor-082") if row["record"] == "license"
    ] == [
        {
            "key": "vendor-082:license:1",
            "vendor": "vendor-082",
            "record": "license",
            "license_number": "DEMO-LIC-023373",
            "issued_by": ISSUER,
            "expires_on": "2026-09-30",
        }
    ]
    # General liability that expires soon.
    soon = line("vendor-102:insurance:general_liability:2")
    assert (soon["carrier"], soon["policy_number"], soon["expires_on"]) == (
        "Elmhollow General Mutual",
        "DEMO-GL-324798",
        "2027-01-09",
    )
    # A license that expires soon.
    soon = line("vendor-112:license:2")
    assert (soon["license_number"], soon["expires_on"]) == (
        "DEMO-LIC-106503",
        "2027-01-04",
    )

    # On 2026-12-15 the five stand one in each state, and the other 117
    # are in good standing.
    states = {
        vendor["key"]: standing_of(full, vendor["key"], STATED_DAY)
        for vendor in vendors
    }
    assert {key: state for key, state in states.items() if state != "good"} == {
        key: state for _, key, _, _, state in THE_FIVE
    }
    assert sum(1 for state in states.values() if state == "good") == 117
    assert STATED_DAY.isoformat() == vendor_records.STATED_DAY
    # On 2026-11-28 and on 2030-12-01 the vendors that are not among the
    # five are in good standing; the day after the second, the first of
    # them reads a mark.
    five = {key for _, key, _, _, _ in THE_FIVE}
    for folder in folders:
        count = len(folder.vendors)
        few = {folder.vendors[place_of(k, count) - 1]["key"]: k for k in THE_FEW}
        for vendor in folder.vendors:
            key = vendor["key"]
            if key in few:
                assert standing_of(folder, key, STATED_DAY) == THE_FEW[few[key]]
                continue
            for day in (*QUIET_DAYS, STATED_DAY):
                assert standing_of(folder, key, day) == "good", (folder.label, key, day)
    late = [
        vendor["key"]
        for vendor in vendors
        if vendor["key"] not in five
        and standing_of(full, vendor["key"], datetime.date(2030, 12, 2)) != "good"
    ]
    assert late, "a vendor whose cover or license ends on 2031-01-01"
    # When each of the two that expire soon turns: the dates the spec gives
    # for the list on the day it is opened.
    for key, first_soon, first_expired, soon_state, expired_state in (
        (
            "vendor-112",
            datetime.date(2026, 12, 5),
            datetime.date(2027, 1, 5),
            "license_expiring",
            "license_expired",
        ),
        (
            "vendor-102",
            datetime.date(2026, 12, 10),
            datetime.date(2027, 1, 10),
            "insurance_expiring",
            "insurance_expired",
        ),
    ):
        one_day = datetime.timedelta(days=1)
        assert standing_of(full, key, first_soon - one_day) == "good"
        assert standing_of(full, key, first_soon) == soon_state
        assert standing_of(full, key, first_expired - one_day) == soon_state
        assert standing_of(full, key, first_expired) == expired_state


# --- V2-4 --------------------------------------------------------------------------


def test_nothing_real_in_vendor_records(folders: list[Folder]) -> None:
    """protects=nothing real and no taxpayer number is in the file;
    fails_when=a line holds a name outside those of its kind, a text holds
    nine digits in a row or digits grouped as such a number is written, a
    number does not begin DEMO-, a carrier is not one of the 48 or an
    issuer is another, or an address is found;
    no_claim=patterns only; a real name outside them would pass.
    """
    carriers = [
        f"{name} {kind} Mutual" for name in INSURER_NAMES for kind in INSURER_KINDS
    ]
    assert len(set(carriers)) == 48
    nine_digits = re.compile(r"\d{9}")
    three_two_four = re.compile(r"\d{3}-\d{2}-\d{4}")
    two_seven = re.compile(r"\d{2}-\d{7}")
    email = re.compile(r"@")
    street = re.compile(
        r"\b\d+\s+\w+\s+(Street|St|Avenue|Ave|Road|Rd|Way|Lane|Ln|Drive|Dr|Boulevard|Blvd)\b",
        re.IGNORECASE,
    )
    checked = 0
    seen_carriers = set()
    for folder in folders:
        raw = (folder.path / VENDOR_RECORDS_FILE).read_text(encoding="ascii")
        for line in folder.lines:
            # No name outside those of "The file".
            assert set(line) == NAMES[line["record"]], line["key"]
            for name, value in line.items():
                assert isinstance(value, str), (line["key"], name)
                assert not nine_digits.search(value), value
                assert not three_two_four.search(value), value
                assert not two_seven.search(value), value
                assert not email.search(value), value
                assert not street.search(value), value
                checked += 1
            if line["record"] == "insurance":
                prefix = (
                    "DEMO-GL-" if line["kind"] == "general_liability" else "DEMO-WC-"
                )
                assert re.fullmatch(prefix + r"\d{6}", line["policy_number"])
                assert line["carrier"] in carriers
                seen_carriers.add(line["carrier"])
            if line["record"] == "license":
                assert re.fullmatch(r"DEMO-LIC-\d{6}", line["license_number"])
                # A name no agency has.
                assert line["issued_by"] == "Demo licensing board"
            if line["record"] == "tax_form":
                # A tax form's line holds a day and a classification, and
                # no text a number could be written in.
                assert re.fullmatch(r"2024-\d{2}-\d{2}", line["received_on"])
                assert line["tax_classification"] in CLASSIFICATIONS
        assert not nine_digits.search(raw)
        assert "taxpayer" not in raw.lower()
    assert checked > 5_000
    assert len(seen_carriers) > 30
    # The module's carriers are made of the documents' three names.
    assert [
        vendor_records.carrier(name, kind) for name in range(8) for kind in range(6)
    ] == carriers
    # The check sees what it looks for.
    assert three_two_four.search("123-45-6789") and two_seven.search("12-3456789")
    assert nine_digits.search("DEMO-123456789")
    assert not three_two_four.search("DEMO-GL-458311")
    assert not two_seven.search("2024-10-11")


# --- V2-5 --------------------------------------------------------------------------


def test_build_vendor_records_checks_the_pinned_hash(
    folders: list[Folder], monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """protects=the file for seed 1 at full scale is the one the builder
    reported;
    fails_when=`build_vendor_records` exits 0 for that world with another
    hash than the pinned one, exits 1 for another seed, leaves a report in
    the folder, or writes something with no world.json;
    no_claim=the hash says the file is the same, not that it is right: the
    other tests of this file say that.
    """
    full, other = folders[-1], folders[1]
    before = (full.path / VENDOR_RECORDS_FILE).read_bytes()
    assert hashlib.sha256(before).hexdigest() == vendor_records.VENDOR_RECORDS_SHA256
    (full.path / REPORT_FILE).write_text("{}")
    ran = run("build_vendor_records", full.path)
    assert ran.exit_code == 0, ran.output
    assert "the file is the pinned one" in ran.output
    assert (
        "695 lines for 122 vendors: 121 tax forms, 243 general liability "
        "certificates, 196 workers' compensation certificates and 135 licenses"
    ) in ran.output
    assert vendor_records.VENDOR_RECORDS_SHA256 in ran.output
    assert not (full.path / REPORT_FILE).exists()
    # No line of the file is printed.
    assert "DEMO-" not in ran.output and "vendor-0" not in ran.output
    assert (full.path / VENDOR_RECORDS_FILE).read_bytes() == before

    with monkeypatch.context() as patch:
        patch.setattr(vendor_records, "VENDOR_RECORDS_SHA256", "0" * 64)
        ran = run("build_vendor_records", full.path)
        assert ran.exit_code == 1
        assert "does not hold the pinned file" in ran.output
        # Another seed is not held to the hash, whatever it is.
        (other.path / REPORT_FILE).write_text("{}")
        ran = run("build_vendor_records", other.path)
        assert ran.exit_code == 0, ran.output
        assert "no hash is pinned for this seed and scale" in ran.output
        assert not (other.path / REPORT_FILE).exists()
    assert run("build_vendor_records", full.path).exit_code == 0

    # With no world.json it exits 1 with one line that names it, and writes
    # nothing; so does `write_vendor_records`.
    (tmp_path / REPORT_FILE).write_text("{}")
    ran = run("build_vendor_records", tmp_path)
    assert ran.exit_code == 1
    assert ran.output.count("\n") == 0 and str(tmp_path / WORLD_FILE) in ran.output
    assert [path.name for path in tmp_path.iterdir()] == [REPORT_FILE]
    with pytest.raises(VendorRecordsError) as error:
        write_vendor_records(tmp_path)
    assert str(tmp_path / WORLD_FILE) in error.value.reason
    assert [path.name for path in tmp_path.iterdir()] == [REPORT_FILE]
    # A world.json that does not parse, or that lacks what the records are
    # worked out from, stops it as well.
    (tmp_path / WORLD_FILE).write_text("[]")
    assert run("build_vendor_records", tmp_path).exit_code == 1
    (tmp_path / WORLD_FILE).write_text('{"seed": 1, "scale": "small"}')
    ran = run("build_vendor_records", tmp_path)
    assert ran.exit_code == 1 and "vendors" in ran.output
    assert sorted(path.name for path in tmp_path.iterdir()) == [REPORT_FILE, WORLD_FILE]


SOURCE = Path(vendor_records.__file__).read_text()
TREE = ast.parse(SOURCE)


def test_the_module_imports_nothing_of_the_application() -> None:
    """protects=the world's code can be run with no database and no
    application;
    fails_when=world/vendor_records.py imports from `ledger`, `actions`,
    `vendors` or `django`, more from `world.generator` than `dump_line`
    and `WORLD_FILE`, or more from `world.documents` than the three names
    of the made-up insurers;
    no_claim=the module's imports are read on its syntax tree.
    """
    modules = []
    names: dict[str, list[str]] = {}
    for node in ast.walk(TREE):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0 and node.module is not None
            modules.append(node.module)
            names.setdefault(node.module, []).extend(alias.name for alias in node.names)
    assert modules, "the module's imports were read"
    for module in modules:
        root = module.split(".")[0]
        assert root not in ("ledger", "actions", "vendors", "django"), module
    assert sorted(names["world.generator"]) == ["WORLD_FILE", "dump_line"]
    assert sorted(names["world.documents"]) == [
        "INSURER_KINDS",
        "INSURER_NAMES",
        "INSURER_SUFFIX",
    ]
    assert names["world"] == ["params"]
    assert sorted(m for m in modules if m.split(".")[0] == "world") == [
        "world",
        "world.documents",
        "world.generator",
    ]
    assert sorted(m for m in modules if m.split(".")[0] != "world") == [
        "dataclasses",
        "hashlib",
        "json",
        "pathlib",
        "random",
        "typing",
    ]


def test_the_module_keeps_the_worlds_rules() -> None:
    """protects=the file is the same on every machine and on every day;
    fails_when=the module draws with anything but `randrange`, builds a
    set, imports `time` or `datetime`, or has a second stream or a second
    place that draws;
    no_claim=checked on the syntax tree, so that the words of a comment
    cannot trip the check.
    """
    assert world_rule_faults(TREE) == []
    drawn_from = [
        ast.unparse(node.func.value)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "randrange"
    ]
    assert drawn_from == ["rng"]
    streams = [
        ast.unparse(node)
        for node in ast.walk(TREE)
        if isinstance(node, ast.Call) and ast.unparse(node.func) == "random.Random"
    ]
    assert streams == [
        "random.Random(world['seed'] + params.VENDOR_RECORDS_SEED_OFFSET)"
    ]
    # The check sees what the module must not do.
    assert world_rule_faults(ast.parse("value = rng.random()\n")) != []
    assert world_rule_faults(ast.parse("value = random.random()\n")) != []

"""Writes what is on file for every vendor of the synthetic world: a tax
form, insurance certificates and licenses, each with its day.

It is part of the synthetic world's code and keeps its rules: integer
arithmetic only, no random call but randrange, no set, no clock, and a
stream of its own, random.Random(seed + VENDOR_RECORDS_SEED_OFFSET), so that
no draw of the seven older streams moves. It reads world.json and changes
nothing but its own one file.

The rules are those of "The world's vendor records" in
docs/specs/v2-vendor-records.md. Every vendor, in key order, takes the
eleven draws of `DRAWS`, in that order, whatever its trade or its place and
whether or not a draw's result is used. Its rows follow from them, and five
vendors differ from the rest in one thing each, so that on one stated day
each of the five states that are not good has a vendor.

The records are made up, written for this project. A tax form's line holds
the day the form was received and the classification the vendor gave, and
nothing else: no taxpayer number is generated, and the file has no field
for one. Every policy and license number begins `DEMO-`, every carrier is
one of the world's made-up insurers, and every license is issued by a body
that does not exist.
"""

import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from world import params
from world.documents import INSURER_KINDS, INSURER_NAMES, INSURER_SUFFIX
from world.generator import WORLD_FILE, dump_line

Json = dict[str, Any]

VENDOR_RECORDS_FILE = "vendor-records.jsonl"
# Written by load_vendor_records. A new file makes it stale.
REPORT_FILE = "vendor-records-report.json"

# The file for seed 1 at full scale, as the builder reported it.
VENDOR_RECORDS_SHA256 = (
    "76d396a69ec070339da926fb27224fdd5217c1f0a1fe0f7d57c998eae7b598db"
)
PINNED_SEED = 1
PINNED_SCALE = "full"

# The three kinds of line, in the order a vendor's lines are written in.
TAX_FORM = "tax_form"
INSURANCE = "insurance"
LICENSE = "license"
RECORDS = (TAX_FORM, INSURANCE, LICENSE)
# The two kinds of cover, in the order a vendor's certificates are written
# in.
GENERAL_LIABILITY = "general_liability"
WORKERS_COMPENSATION = "workers_compensation"

# --- The draws ----------------------------------------------------------------

# The eleven draws of one vendor, in order: a name and the bound given to
# randrange.
DRAWS = (
    ("tax_form_month", 12),
    ("tax_form_day", 28),
    ("classification", 8),
    ("carrier_name", 8),
    ("carrier_kind", 6),
    ("liability_policy", 1_000_000),
    ("compensation_policy", 1_000_000),
    ("cover_month", 12),
    ("compensation", 5),
    ("license_number", 1_000_000),
    ("license_month", 12),
)

# What a draw chooses from.
TAX_FORM_YEAR = 2024
CLASSIFICATIONS = (
    "c_corporation",
    "c_corporation",
    "s_corporation",
    "s_corporation",
    "limited_liability_company",
    "limited_liability_company",
    "partnership",
    "individual",
)
# A vendor has workers' compensation when its draw is below this.
COMPENSATION_BELOW = 4
LIABILITY_PREFIX = "DEMO-GL-"
COMPENSATION_PREFIX = "DEMO-WC-"
LICENSE_PREFIX = "DEMO-LIC-"
# The trades whose vendors hold a license.
LICENSED_TRADES = (
    "roofing",
    "plumbing",
    "electrical",
    "hvac",
    "pest_control",
    "pool",
)
# No agency has this name.
LICENSE_ISSUER = "Demo licensing board"

# The year the earlier row of a kind of cover and of a license ends in, and
# the year the row in force ends in. A real policy runs a year; these run
# longer, on purpose, so that nothing in the demo or in a browser test goes
# stale before December 2030.
EARLIER_YEAR = 2026
LATER_YEAR = 2031

# --- The few ------------------------------------------------------------------

# Five vendors differ, each in one thing. With N vendors, the vendor at
# place 1 + (k * N) // FEW_OF in key order, counted from 1, for these k.
FEW_OF = 12
NO_TAX_FORM = 4
EXPIRED_INSURANCE = 6
EXPIRED_LICENSE = 8
INSURANCE_SOON = 10
LICENSE_SOON = 11
THE_FEW = (
    NO_TAX_FORM,
    EXPIRED_INSURANCE,
    EXPIRED_LICENSE,
    INSURANCE_SOON,
    LICENSE_SOON,
)
# The day the five are told against: on it they stand in the five states
# that are not good, one each, and every other vendor is in good standing.
STATED_DAY = "2026-12-15"
# The days on which the four of them that have a day end.
EXPIRED_INSURANCE_DAY = "2026-06-30"
EXPIRED_LICENSE_DAY = "2026-09-30"
INSURANCE_SOON_DAY = "2027-01-09"
LICENSE_SOON_DAY = "2027-01-04"


class VendorRecordsError(Exception):
    """The records cannot be worked out, for a reason the caller prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Formats ------------------------------------------------------------------


def day(year: int, month: int, day_of_month: int) -> str:
    """A day, written YYYY-MM-DD."""
    return f"{year:04d}-{month:02d}-{day_of_month:02d}"


def first_of(year: int, month: int) -> str:
    """The first day of a month, counted from 1."""
    return day(year, month, 1)


def numbered(prefix: str, draw: int) -> str:
    """A policy or license number: the prefix and six digits."""
    return f"{prefix}{draw:06d}"


def carrier(name_draw: int, kind_draw: int) -> str:
    """One of the world's made-up insurers: the name, the kind and
    "Mutual"."""
    return f"{INSURER_NAMES[name_draw]} {INSURER_KINDS[kind_draw]} {INSURER_SUFFIX}"


def few_places(count: int) -> dict[int, int]:
    """For each k of `THE_FEW`, the place in key order, counted from 1, of
    its vendor among `count` vendors. Raises when two of the five places
    are one, which cannot happen with twelve vendors or more."""
    places = {k: 1 + (k * count) // FEW_OF for k in THE_FEW}
    taken: list[int] = []
    for place in places.values():
        if place in taken:
            raise VendorRecordsError(
                f"world.json holds {count} vendors, too few for the five that "
                f"differ to be five vendors: with {FEW_OF} or more they are"
            )
        taken.append(place)
    return places


# --- The rows -----------------------------------------------------------------


def _insurance(
    vendor: str, kind: str, name: str, number: str, ends: list[str]
) -> list[Json]:
    """The certificates of one kind of cover, the earlier row first."""
    return [
        {
            "key": f"{vendor}:insurance:{kind}:{count}",
            "vendor": vendor,
            "record": INSURANCE,
            "kind": kind,
            "carrier": name,
            "policy_number": number,
            "expires_on": expires_on,
        }
        for count, expires_on in enumerate(ends, start=1)
    ]


def vendor_lines(vendor: Json, drawn: list[int], differs: int | None) -> list[Json]:
    """The lines of one vendor, in the order they are written in: its tax
    form, its general liability, its workers' compensation and its license.
    `drawn` is its eleven draws and `differs` the k of `THE_FEW` it is the
    vendor of, or None."""
    (
        tax_form_month,
        tax_form_day,
        classification,
        carrier_name,
        carrier_kind,
        liability_policy,
        compensation_policy,
        cover_month,
        compensation,
        license_number,
        license_month,
    ) = drawn
    key: str = vendor["key"]
    lines: list[Json] = []

    # 1. One tax form, but for the vendor that has none.
    if differs != NO_TAX_FORM:
        lines.append(
            {
                "key": f"{key}:tax-form:1",
                "vendor": key,
                "record": TAX_FORM,
                "received_on": day(TAX_FORM_YEAR, tax_form_month + 1, tax_form_day + 1),
                "tax_classification": CLASSIFICATIONS[classification],
            }
        )

    # 2. General liability: an earlier row and the one in force.
    name = carrier(carrier_name, carrier_kind)
    earlier = first_of(EARLIER_YEAR, cover_month + 1)
    later = first_of(LATER_YEAR, cover_month + 1)
    liability = [earlier, later]
    if differs == EXPIRED_INSURANCE:
        liability = [EXPIRED_INSURANCE_DAY]
    elif differs == INSURANCE_SOON:
        liability = [earlier, INSURANCE_SOON_DAY]
    lines += _insurance(
        key,
        GENERAL_LIABILITY,
        name,
        numbered(LIABILITY_PREFIX, liability_policy),
        liability,
    )

    # 3. Workers' compensation, for four vendors of five.
    if compensation < COMPENSATION_BELOW:
        lines += _insurance(
            key,
            WORKERS_COMPENSATION,
            name,
            numbered(COMPENSATION_PREFIX, compensation_policy),
            [earlier, later],
        )

    # 4. A license, by the vendor's trade, and for two of the few whatever
    # their trade.
    licensed = vendor["trade"] in LICENSED_TRADES
    ends = [
        first_of(EARLIER_YEAR, license_month + 1),
        first_of(LATER_YEAR, license_month + 1),
    ]
    if differs == EXPIRED_LICENSE:
        licensed, ends = True, [EXPIRED_LICENSE_DAY]
    elif differs == LICENSE_SOON:
        licensed, ends = True, [ends[0], LICENSE_SOON_DAY]
    if licensed:
        lines += [
            {
                "key": f"{key}:license:{count}",
                "vendor": key,
                "record": LICENSE,
                "license_number": numbered(LICENSE_PREFIX, license_number),
                "issued_by": LICENSE_ISSUER,
                "expires_on": expires_on,
            }
            for count, expires_on in enumerate(ends, start=1)
        ]
    return lines


@dataclass(frozen=True)
class Built:
    """What is worked out for one world: the lines of the file, in file
    order, and every vendor's eleven draws, in key order."""

    lines: list[Json]
    draws: list[list[int]]


def _vendor_key(vendor: Json) -> str:
    key: str = vendor["key"]
    return key


def build(world: Json, rng: random.Random | None = None) -> Built:
    """The records of every vendor of `world`, in key order. `rng` stands in
    for the stream in a test; left out, the stream is the world's own."""
    try:
        if rng is None:
            rng = random.Random(world["seed"] + params.VENDOR_RECORDS_SEED_OFFSET)
        vendors = sorted(world["vendors"], key=_vendor_key)
        # Every draw is taken for every vendor, whether or not its result
        # is used, so that no vendor's draws depend on another's trade.
        draws = [[rng.randrange(bound) for _, bound in DRAWS] for _ in vendors]
        places = few_places(len(vendors))
        differs = {place: k for k, place in places.items()}
        lines: list[Json] = []
        for place, (vendor, drawn) in enumerate(
            zip(vendors, draws, strict=True), start=1
        ):
            lines += vendor_lines(vendor, drawn, differs.get(place))
    except KeyError as exc:
        raise VendorRecordsError(
            f"world.json lacks {exc.args[0]!r}, which the vendor records are "
            "worked out from"
        ) from exc
    return Built(lines=lines, draws=draws)


def lines_text(lines: list[Json]) -> str:
    """Lines as the file holds them: one canonical line each."""
    return "".join(dump_line(line) for line in lines)


def read_world_file(folder: Path) -> Json:
    """world.json in `folder`."""
    path = folder / WORLD_FILE
    if not path.exists():
        raise VendorRecordsError(f"{path} does not exist; run generate_world first")
    try:
        world = json.loads(path.read_bytes())
    except ValueError as exc:
        raise VendorRecordsError(f"{path} does not parse: {exc}") from exc
    if not isinstance(world, dict):
        raise VendorRecordsError(f"{path} does not parse: it is not a JSON object")
    return world


# --- The file -----------------------------------------------------------------


@dataclass(frozen=True)
class VendorRecordsSummary:
    """What was written: the file, its hash and its counts. It holds no
    line of the file, so it can be printed."""

    path: Path
    sha256: str
    vendors: int
    tax_forms: int
    general_liability: int
    workers_compensation: int
    licenses: int
    # Whether the folder holds the world the hash is pinned for.
    is_pinned_world: bool

    @property
    def lines(self) -> int:
        return (
            self.tax_forms
            + self.general_liability
            + self.workers_compensation
            + self.licenses
        )

    @property
    def is_pinned(self) -> bool:
        """Whether the file is the one the builder reported."""
        return self.sha256 == VENDOR_RECORDS_SHA256


def _count(lines: list[Json], record: str, kind: str | None = None) -> int:
    return sum(
        1
        for line in lines
        if line["record"] == record and (kind is None or line["kind"] == kind)
    )


def write_vendor_records(folder: Path) -> VendorRecordsSummary:
    """Write vendor-records.jsonl into `folder` from the world.json there,
    which is read and not changed. No other file is touched."""
    world = read_world_file(folder)
    built = build(world)
    text = lines_text(built.lines)
    path = folder / VENDOR_RECORDS_FILE
    path.write_text(text, encoding="ascii", newline="\n")
    return VendorRecordsSummary(
        path=path,
        sha256=hashlib.sha256(text.encode("ascii")).hexdigest(),
        vendors=len(built.draws),
        tax_forms=_count(built.lines, TAX_FORM),
        general_liability=_count(built.lines, INSURANCE, GENERAL_LIABILITY),
        workers_compensation=_count(built.lines, INSURANCE, WORKERS_COMPENSATION),
        licenses=_count(built.lines, LICENSE),
        is_pinned_world=(
            world.get("seed") == PINNED_SEED and world.get("scale") == PINNED_SCALE
        ),
    )

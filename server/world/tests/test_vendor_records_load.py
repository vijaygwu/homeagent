"""The world's vendor records in the database (V2-20, V2-21, V2-35):
`build_vendor_records`, `load_vendor_records` and `verify_vendor_records`
on a freshly loaded small world.

Every test loads seed 1's small world into a company of its own, inside
the test's transaction, and runs the three commands the way `manage.py`
does.
"""

import json
import shutil
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import table_counts
from audit.models import AuditEntry
from conftest import executed
from ledger.tests.actors import system_actor
from tenancy.context import set_company
from tenancy.models import Vendor
from vendors.api import liability_counts
from vendors.models import VendorInsuranceCertificate, VendorLicense, VendorTaxForm
from vendors.standing import standing_facts
from vendors.tests.support import LEAST_EACH, REQUIRE, requirement_payload, run_sql
from world import vendor_records
from world.generator import EVENTS_FILE, WORLD_FILE, dump_line, write_world
from world.loader import ID_MAP_FILE, LOAD_REPORT_FILE
from world.tests.conftest import Written
from world.tests.loading import (
    Ran,
    expected_counts,
    read_id_map,
    read_json,
    read_world,
    run,
)
from world.tests.replaying import copy_dir, loaded_dir
from world.vendor_records import (
    REPORT_FILE,
    VENDOR_RECORDS_FILE,
    write_vendor_records,
)

Json = dict[str, Any]

# The command that records a line of each kind, and the table it writes to.
COMMANDS = {
    "tax_form": "record_vendor_tax_form",
    "insurance": "record_vendor_insurance",
    "license": "record_vendor_license",
}
TABLES = {
    "tax_form": "vendor_tax_form",
    "insurance": "vendor_insurance_certificate",
    "license": "vendor_license",
}


def build(folder: Path) -> Ran:
    return run("build_vendor_records", folder)


def load(folder: Path) -> Ran:
    return run("load_vendor_records", folder)


def verify(folder: Path, *flags: str) -> Ran:
    return run("verify_vendor_records", folder, *flags)


def written(folder: Path) -> list[Json]:
    """The lines of vendor-records.jsonl in `folder`."""
    lines = (folder / VENDOR_RECORDS_FILE).read_bytes().splitlines()
    return [json.loads(line) for line in lines]


def write_lines(folder: Path, lines: list[Json]) -> None:
    (folder / VENDOR_RECORDS_FILE).write_text(
        "".join(dump_line(line) for line in lines), encoding="ascii"
    )


def stored(company_id: str) -> dict[str, Json]:
    """Every row of the three tables of the company, by id, as the file
    would write it, with who recorded it."""
    set_company(company_id)
    rows: dict[str, Json] = {}
    for form in VendorTaxForm.objects.all():
        rows[str(form.id)] = {
            "record": "tax_form",
            "vendor_id": str(form.vendor_id),
            "received_on": form.received_on.isoformat(),
            "tax_classification": form.tax_classification,
            "recorded_by": (form.recorded_by_type, form.recorded_by_id),
        }
    for certificate in VendorInsuranceCertificate.objects.all():
        rows[str(certificate.id)] = {
            "record": "insurance",
            "vendor_id": str(certificate.vendor_id),
            "kind": certificate.kind,
            "carrier": certificate.carrier,
            "policy_number": certificate.policy_number,
            "expires_on": certificate.expires_on.isoformat(),
            "recorded_by": (certificate.recorded_by_type, certificate.recorded_by_id),
        }
    for row in VendorLicense.objects.all():
        rows[str(row.id)] = {
            "record": "license",
            "vendor_id": str(row.vendor_id),
            "license_number": row.license_number,
            "issued_by": row.issued_by,
            "expires_on": row.expires_on.isoformat(),
            "recorded_by": (row.recorded_by_type, row.recorded_by_id),
        }
    return rows


def as_stored(line: Json, ids: Json) -> Json:
    """What a line's row holds once the system actor has recorded it."""
    return {
        **{
            name: value for name, value in line.items() if name not in ("key", "vendor")
        },
        "vendor_id": ids["vendors"][line["vendor"]],
        "recorded_by": ("system", None),
    }


def _canonical(row: Json) -> str:
    """A row as one text, whatever order its names were written in."""
    return json.dumps(row, sort_keys=True, default=str)


def counts_by_kind(lines: list[Json]) -> dict[str, int]:
    return {
        TABLES[kind]: sum(1 for line in lines if line["record"] == kind)
        for kind in TABLES
    }


def _counts(company_id: str) -> dict[str, int]:
    set_company(company_id)
    return table_counts()


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str, db: None) -> Path:
    """A folder with seed 1's small world, loaded, and the file of its
    vendor records built: what `make vendor-records` leaves after `make
    load-world`."""
    path = loaded_dir(tmp_path, small_world)
    built = build(path)
    assert built.exit_code == 0, built.output
    assert "no hash is pinned for this seed and scale" in built.output
    return path


# --- V2-20 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_world_vendor_records_load_and_verify(folder: Path) -> None:
    """protects=the world's vendor records are in the database exactly as
    written, once;
    fails_when=a row is missing, doubled or altered, the report names
    another id, or a second load writes anything;
    no_claim=seed 1, small scale.
    """
    world = read_world(folder)
    ids = read_id_map(folder)
    lines = written(folder)
    # 24 vendors: a tax form for all but one, two rows of general liability
    # for all but one, and workers' compensation and licenses for some.
    assert len(world["vendors"]) == 24
    by_kind = counts_by_kind(lines)
    assert by_kind["vendor_tax_form"] == 23
    assert by_kind["vendor_insurance_certificate"] >= 47
    assert by_kind["vendor_license"] >= 3
    loader_files = {
        name: (folder / name).read_bytes() for name in (ID_MAP_FILE, LOAD_REPORT_FILE)
    }
    assert _counts(ids["company"]) == expected_counts(world)

    first = load(folder)
    assert first.exit_code == 0, first.output
    assert (
        f"issued {len(lines)} commands, executed {len(lines)}, replayed 0"
        in first.output
    )
    report = read_json(folder / REPORT_FILE)
    assert set(report) == {
        "commands_issued",
        "commands_executed",
        "commands_replayed",
        "records",
    }
    assert (
        report["commands_issued"],
        report["commands_executed"],
        report["commands_replayed"],
    ) == (len(lines), len(lines), 0)

    # The rows stored are the lines of the file, and the report maps every
    # key to the id its row has in the database.
    rows = stored(ids["company"])
    assert len(rows) == len(lines)
    assert list(report["records"]) == sorted(line["key"] for line in lines)
    assert sorted(report["records"].values()) == sorted(rows)
    for line in lines:
        assert rows[report["records"][line["key"]]] == as_stored(line, ids), line["key"]
    # The rows were recorded in file order: the earlier row of a kind has
    # the smaller id, so the row in force is the one recorded last.
    recorded = [UUID(report["records"][line["key"]]) for line in lines]
    assert recorded == sorted(recorded)
    verified = verify(folder)
    assert verified.exit_code == 0, verified.output
    assert (
        f"{by_kind['vendor_tax_form']} tax forms, "
        f"{by_kind['vendor_insurance_certificate']} certificates and "
        f"{by_kind['vendor_license']} licenses are in the database as written"
    ) in verified.output
    # One audit entry for each line, under the key the loader's own keys
    # are built like, with the command of the line's kind.
    for kind, command in COMMANDS.items():
        entries = AuditEntry.objects.filter(command_name=command)
        of_kind = [line for line in lines if line["record"] == kind]
        assert entries.count() == len(of_kind)
        assert set(entries.values_list("actor_type", "outcome")) == {
            ("system", "executed")
        }
        assert sorted(
            key or "" for key in entries.values_list("idempotency_key", flat=True)
        ) == sorted(f"world:1:small:{command}:{line['key']}" for line in of_kind)
    # A first load is not a replay.
    assert verify(folder, "--expect-replay").exit_code == 1

    # `load_world`'s own counts and report are unchanged: what the loader
    # made is as it was, and only the records and their commands are new.
    after_first = _counts(ids["company"])
    assert after_first == {
        **expected_counts(world),
        **by_kind,
        "command_result": expected_counts(world)["command_result"] + len(lines),
        "audit_entry": expected_counts(world)["audit_entry"] + len(lines),
    }
    for name, content in loader_files.items():
        assert (folder / name).read_bytes() == content, name

    # A second load executes nothing, and writes nothing to the database.
    second = load(folder)
    assert second.exit_code == 0, second.output
    assert f"issued {len(lines)} commands, executed 0, replayed {len(lines)}" in (
        second.output
    )
    assert _counts(ids["company"]) == after_first
    assert stored(ids["company"]) == rows
    again = read_json(folder / REPORT_FILE)
    assert again == {
        "commands_issued": len(lines),
        "commands_executed": 0,
        "commands_replayed": len(lines),
        "records": report["records"],
    }
    replayed = verify(folder, "--expect-replay")
    assert replayed.exit_code == 0, replayed.output
    assert verify(folder).exit_code == 0
    # Building again removes the report, which a new file makes stale, and
    # does not change the file.
    content = (folder / VENDOR_RECORDS_FILE).read_bytes()
    assert build(folder).exit_code == 0
    assert not (folder / REPORT_FILE).exists()
    assert (folder / VENDOR_RECORDS_FILE).read_bytes() == content


@pytest.mark.django_db
def test_load_vendor_records_needs_its_files_and_the_worlds_own_records(
    folder: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=only the world's own records are loaded, and only into a
    world that was loaded whole;
    fails_when=`load_vendor_records` runs a command with id-map.json,
    vendor-records.jsonl or world.json missing and does not name the first
    of them, loads the file of another seed or its own file after one day
    of one line was changed, or loads for a vendor that has no id;
    no_claim=seed 1 and seed 2 at the small scale.
    """
    ids = read_id_map(folder)
    before = _counts(ids["company"])
    kept = {
        name: (folder / name).read_bytes()
        for name in (WORLD_FILE, VENDOR_RECORDS_FILE, ID_MAP_FILE)
    }

    def refused(naming: str) -> None:
        ran = load(folder)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output and ran.output.count("\n") == 0, ran.output
        assert not (folder / REPORT_FILE).exists()
        assert _counts(ids["company"]) == before

    # The first of the three that is missing is named, in the stated order.
    (folder / ID_MAP_FILE).unlink()
    refused(f"{folder / ID_MAP_FILE} is missing")
    (folder / VENDOR_RECORDS_FILE).unlink()
    refused(f"{folder / VENDOR_RECORDS_FILE} is missing")
    (folder / WORLD_FILE).unlink()
    refused(f"{folder / WORLD_FILE} is missing")
    for name, content in kept.items():
        (folder / name).write_bytes(content)

    # The records of another seed at the same scale: a file that parses,
    # names the same vendor keys, and is not this world's.
    other = tmp_path_factory.mktemp("other-seed")
    write_world(other, 2, "small")
    write_vendor_records(other)
    assert [line["vendor"] for line in written(other)][:3] == [
        line["vendor"] for line in written(folder)
    ][:3]
    shutil.copy(other / VENDOR_RECORDS_FILE, folder / VENDOR_RECORDS_FILE)
    refused("is not what")
    # Its own file after one day of one line was changed.
    lines = [json.loads(line) for line in kept[VENDOR_RECORDS_FILE].splitlines()]
    at = next(
        place for place, line in enumerate(lines) if line["record"] == "insurance"
    )
    assert lines[at]["expires_on"] != "2031-12-31"
    lines[at]["expires_on"] = "2031-12-31"
    write_lines(folder, lines)
    refused("is not what")
    # A world that was not loaded whole: a vendor with no id.
    (folder / VENDOR_RECORDS_FILE).write_bytes(kept[VENDOR_RECORDS_FILE])
    id_map = json.loads(kept[ID_MAP_FILE])
    del id_map["vendors"]["vendor-002"]
    (folder / ID_MAP_FILE).write_text(dump_line(id_map), encoding="ascii")
    refused("has no id for vendor-002")
    # With its own files back, it loads.
    (folder / ID_MAP_FILE).write_bytes(kept[ID_MAP_FILE])
    assert load(folder).exit_code == 0
    assert verify(folder).exit_code == 0


@pytest.mark.django_db
def test_load_vendor_records_stops_at_a_refusal(folder: Path) -> None:
    """protects=a load that is refused stops where it is, says so, and can
    be finished by running it again;
    fails_when=`load_vendor_records` goes on after a command that did not
    end `executed`, writes a report, loses the rows before it, or a second
    run executes them again;
    no_claim=the one refusal tried is a vendor whose id names nothing.
    """
    ids = read_id_map(folder)
    lines = written(folder)
    keys = [line["key"] for line in lines]
    at = next(
        place for place, line in enumerate(lines) if line["vendor"] == "vendor-003"
    )
    assert 0 < at < len(lines) - 1
    id_map = read_json(folder / ID_MAP_FILE)
    kept = (folder / ID_MAP_FILE).read_bytes()
    id_map["vendors"]["vendor-003"] = "01960000-0000-7000-8000-00000000dead"
    (folder / ID_MAP_FILE).write_text(dump_line(id_map), encoding="ascii")
    set_company(ids["company"])
    audits = AuditEntry.objects.count()

    ran = load(folder)
    assert ran.exit_code == 1, ran.output
    command = COMMANDS[lines[at]["record"]]
    assert f"{keys[at]}: {command} ended rejected_invalid (not_found)" in ran.output
    assert f"as command {at + 1} of {len(lines)}" in ran.output
    assert not (folder / REPORT_FILE).exists()
    # The rows before that line are stored, and none after it.
    rows = stored(ids["company"])
    assert len(rows) == at
    assert sorted(rows.values(), key=_canonical) == sorted(
        (as_stored(line, ids) for line in lines[:at]), key=_canonical
    )
    set_company(ids["company"])
    assert AuditEntry.objects.count() == audits + at + 1
    # Nothing is verified without a report.
    checked = verify(folder)
    assert checked.exit_code == 1
    assert f"{folder / REPORT_FILE} is missing" in checked.output
    # Running it again replays what was stored and stops at the same place;
    # with the right id back it finishes, and the rows are the file's.
    again = load(folder)
    assert again.exit_code == 1
    assert f"0 were executed and {at} replayed before it" in again.output
    (folder / ID_MAP_FILE).write_bytes(kept)
    finished = load(folder)
    assert finished.exit_code == 0, finished.output
    assert (
        f"issued {len(lines)} commands, executed {len(lines) - at}, replayed {at}"
        in finished.output
    )
    assert verify(folder).exit_code == 0


# --- V2-21 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_verify_vendor_records_sees_each_difference(
    folder: Path, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """protects=`verify_vendor_records` passes only when the database, the
    file and the report agree;
    fails_when=it exits 0 with a field changed or a line removed in a copy
    of the file, one more row in the database for a vendor of the world,
    two ids swapped in a copy of the report, or the report gone;
    no_claim=seed 1, small scale; one change at a time.
    """
    ids = read_id_map(folder)
    assert load(folder).exit_code == 0
    assert verify(folder).exit_code == 0
    lines = written(folder)
    report = read_json(folder / REPORT_FILE)
    copies = tmp_path_factory.mktemp("copies")
    order = (WORLD_FILE, VENDOR_RECORDS_FILE, ID_MAP_FILE, REPORT_FILE)

    def failing(copy: Path, naming: str) -> None:
        ran = verify(copy)
        assert ran.exit_code == 1, ran.output
        assert naming in ran.output, ran.output
        # The folder it was copied from still verifies.
        assert verify(folder).exit_code == 0

    def a_copy(label: str) -> Path:
        # The events are not read, and are large: they stay behind.
        copy = copy_dir(folder, copies / label)
        (copy / EVENTS_FILE).unlink()
        return copy

    # Two of the four files taken away: the first of them is named.
    for first, second in ((0, 3), (1, 2), (2, 3), (1, 3), (0, 1)):
        copy = a_copy(f"missing-{first}-{second}")
        (copy / order[first]).unlink()
        (copy / order[second]).unlink()
        ran = verify(copy)
        assert ran.exit_code == 1 and ran.output.count("\n") == 0
        assert f"{copy / order[first]} is missing" in ran.output
        assert order[second] not in ran.output
    # The report alone taken away.
    copy = a_copy("no-report")
    (copy / REPORT_FILE).unlink()
    failing(copy, f"{copy / REPORT_FILE} is missing")

    # One field changed, of a line of each kind and of each of its fields.
    changes = {
        "tax_form": {
            "received_on": "2023-01-01",
            "tax_classification": "other",
            "vendor": "vendor-024",
        },
        "insurance": {
            "kind": "workers_compensation",
            "carrier": "Another Carrier Mutual",
            "policy_number": "DEMO-GL-999999",
            "expires_on": "2031-12-31",
            "vendor": "vendor-024",
        },
        "license": {
            "license_number": "DEMO-LIC-999999",
            "issued_by": "Another board",
            "expires_on": "2031-12-31",
            "vendor": "vendor-024",
        },
    }
    for kind, fields in changes.items():
        at = next(
            place
            for place, line in enumerate(lines)
            if line["record"] == kind
            and line.get("kind") != "workers_compensation"
            and line["vendor"] != "vendor-024"
        )
        for field, value in fields.items():
            copy = a_copy(f"changed-{kind}-{field}")
            changed = written(copy)
            assert changed[at][field] != value
            changed[at][field] = value
            write_lines(copy, changed)
            failing(copy, f"{changed[at]['key']}: expected")
    # A line whose kind is another: a certificate read as a license.
    copy = a_copy("another-kind")
    changed = written(copy)
    at = next(
        place for place, line in enumerate(changed) if line["record"] == "insurance"
    )
    changed[at] = {
        "key": changed[at]["key"],
        "vendor": changed[at]["vendor"],
        "record": "license",
        "license_number": changed[at]["policy_number"],
        "issued_by": changed[at]["carrier"],
        "expires_on": changed[at]["expires_on"],
    }
    write_lines(copy, changed)
    failing(copy, f"{changed[at]['key']}: expected")

    # One line removed: the database then holds one more row than the
    # file, and the report names one more.
    copy = a_copy("one-line-less")
    write_lines(copy, lines[:2] + lines[3:])
    failing(copy, "does not hold")
    failing(copy, "or their keys differ")

    # Two ids swapped in the report.
    copy = a_copy("swapped")
    swapped = {**report, "records": dict(report["records"])}
    first_key, second_key = lines[0]["key"], lines[1]["key"]
    swapped["records"][first_key] = report["records"][second_key]
    swapped["records"][second_key] = report["records"][first_key]
    (copy / REPORT_FILE).write_text(dump_line(swapped), encoding="ascii")
    failing(copy, f"{first_key}: expected")
    # A key the file does not have, and an id that names nothing.
    copy = a_copy("another-key")
    other = {**report, "records": {**report["records"], "vendor-001:minutes:1": "x"}}
    (copy / REPORT_FILE).write_text(dump_line(other), encoding="ascii")
    failing(copy, "or their keys differ")
    copy = a_copy("no-such-id")
    other = {
        **report,
        "records": {
            **report["records"],
            first_key: "01960000-0000-7000-8000-00000000dead",
        },
    }
    (copy / REPORT_FILE).write_text(dump_line(other), encoding="ascii")
    failing(copy, f"{first_key}: the database holds no row with its id")
    # A report that says the last load executed a command.
    copy = a_copy("not-a-replay")
    assert load(copy).exit_code == 0
    assert verify(copy, "--expect-replay").exit_code == 0
    again = read_json(copy / REPORT_FILE)
    (copy / REPORT_FILE).write_text(
        dump_line(
            {
                **again,
                "commands_executed": 1,
                "commands_replayed": again["commands_replayed"] - 1,
            }
        ),
        encoding="ascii",
    )
    assert verify(copy).exit_code == 0
    ran = verify(copy, "--expect-replay")
    assert ran.exit_code == 1 and "it was to execute none" in ran.output

    # One more row recorded in the database for a vendor of the world, of
    # each kind in turn: the folder itself no longer verifies. A row for a
    # vendor that is not the world's is no difference.
    set_company(ids["company"])
    system = system_actor(UUID(ids["company"]))
    stranger = executed(
        "create_vendor", {"name": "A Vendor By Hand", "trade": "paving"}, system
    )["vendor_id"]
    executed(
        "record_vendor_tax_form",
        {
            "vendor_id": stranger,
            "received_on": "2024-01-02",
            "tax_classification": "other",
        },
        system,
    )
    assert verify(folder).exit_code == 0
    set_company(ids["company"])
    executed(
        "record_vendor_insurance",
        {
            "vendor_id": ids["vendors"]["vendor-001"],
            "kind": "general_liability",
            "carrier": "Corvane Property Mutual",
            "policy_number": "DEMO-GL-000099",
            "expires_on": "2032-01-01",
        },
        system,
    )
    ran = verify(folder)
    assert ran.exit_code == 1
    assert "a insurance row of the world's vendors" in ran.output
    assert "1 problems" in ran.output
    set_company(ids["company"])
    executed(
        "record_vendor_tax_form",
        {
            "vendor_id": ids["vendors"]["vendor-009"],
            "received_on": "2025-01-02",
            "tax_classification": "partnership",
        },
        system,
    )
    executed(
        "record_vendor_license",
        {
            "vendor_id": ids["vendors"]["vendor-005"],
            "license_number": "DEMO-LIC-000099",
            "issued_by": "Demo licensing board",
            "expires_on": "2032-01-01",
        },
        system,
    )
    ran = verify(folder)
    assert ran.exit_code == 1 and "3 problems" in ran.output
    assert "a tax_form row" in ran.output and "a license row" in ran.output


# --- V2-35 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_load_records_as_the_system_actor(folder: Path) -> None:
    """protects=the world's records are recorded by the system, and by no
    staff member;
    fails_when=a row or an audit entry of the load names a staff member or
    an agent;
    no_claim=seed 1, small scale.
    """
    ids = read_id_map(folder)
    lines = written(folder)
    assert load(folder).exit_code == 0
    rows = stored(ids["company"])
    assert len(rows) == len(lines)
    assert {row["recorded_by"] for row in rows.values()} == {("system", None)}
    for table in TABLES.values():
        assert run_sql(
            f"SELECT DISTINCT recorded_by_type, recorded_by_id FROM {table}"
        ) == [("system", None)]
    entries = AuditEntry.objects.filter(command_name__in=COMMANDS.values())
    assert entries.count() == len(lines)
    assert set(entries.values_list("actor_type", "actor_id", "outcome")) == {
        ("system", None, "executed")
    }
    # The world's staff exist, and none of them recorded a row.
    world = read_world(folder)
    assert len(world["staff"]) > 0
    staff_ids = set(ids["staff"].values())
    assert staff_ids and not staff_ids & {
        str(actor_id) for actor_id in entries.values_list("actor_id", flat=True)
    }


# --- What a vendor must carry ------------------------------------------------------


@pytest.mark.django_db
def test_the_made_up_company_has_no_amount_recorded(folder: Path) -> None:
    """protects=criterion 14 of docs/specs/v3-insurance-required.md for the
    made-up company: with an amount required, every vendor is counted as
    one whose amount is not recorded, and none is marked for it;
    fails_when=a certificate of the world is counted as enough or below, a
    vendor of the world has none of general liability, or a vendor is given
    one of the two new states;
    no_claim=seed 1, small scale, 24 vendors; that each of the 122 of the
    full world has such a certificate is held by the test after this one.
    """
    assert load(folder).exit_code == 0
    company_id = UUID(read_id_map(folder)["company"])
    set_company(company_id)
    executed(
        REQUIRE,
        requirement_payload(least_total_cents=None),
        system_actor(company_id),
    )
    assert liability_counts(LEAST_EACH, None) == {
        "active": 24,
        "enough": 0,
        "below": 0,
        "none_on_file": 0,
        "not_recorded": 24,
    }
    found = standing_facts(Vendor.objects.values_list("id", flat=True))
    assert len(found) == 24
    assert not any(
        one.insurance_missing or one.insurance_below for one in found.values()
    )


def test_each_vendor_of_the_full_world_has_general_liability(
    full_world: Written,
) -> None:
    """protects=the counts of the made-up company, 0, 0, 0 and 122: each of
    its vendors is active and has a general liability certificate;
    fails_when=a vendor of the full world has none, or is not active;
    no_claim=the lines as built, with no database.
    """
    vendors = full_world.world["vendors"]
    assert len(vendors) == 122
    assert all(vendor.get("is_active", True) for vendor in vendors)
    assert {
        line["vendor"]
        for line in vendor_records.build(full_world.world).lines
        if line.get("kind") == "general_liability"
    } == {vendor["key"] for vendor in vendors}

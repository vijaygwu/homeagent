"""Loads the world's vendor records into the database, through the action
layer, and checks what the database then holds against the file they came
from.

It is a step of its own after `load_world`, as loading the world's
documents is: the loader and its counts do not change. Every line is
recorded with the command of its kind as the system actor, under an
idempotency key built as the loader builds its own, so that a second run
records nothing.
"""

import json
from pathlib import Path
from typing import Any
from uuid import UUID

from django.db import transaction

from actions.actor import Actor
from actions.execute import execute
from tenancy.context import set_company
from vendors.models import VendorInsuranceCertificate, VendorLicense, VendorTaxForm
from world.generator import WORLD_FILE
from world.loader import ID_MAP_FILE, LoadError, read_id_map, write_json
from world.vendor_records import (
    INSURANCE,
    LICENSE,
    REPORT_FILE,
    TAX_FORM,
    VENDOR_RECORDS_FILE,
    VendorRecordsError,
    build,
    lines_text,
    read_world_file,
)

Json = dict[str, Any]

# The command that records a line of each kind, the fields of the line it
# takes as they are, and the name its result gives the row's id.
COMMANDS: dict[str, tuple[str, tuple[str, ...], str]] = {
    TAX_FORM: (
        "record_vendor_tax_form",
        ("received_on", "tax_classification"),
        "tax_form_id",
    ),
    INSURANCE: (
        "record_vendor_insurance",
        ("kind", "carrier", "policy_number", "expires_on"),
        "certificate_id",
    ),
    LICENSE: (
        "record_vendor_license",
        ("license_number", "issued_by", "expires_on"),
        "license_id",
    ),
}
# What load_vendor_records reads, and what verify_vendor_records reads: the
# first of them that is missing is named.
LOAD_FILES = (WORLD_FILE, VENDOR_RECORDS_FILE, ID_MAP_FILE)
VERIFY_FILES = (*LOAD_FILES, REPORT_FILE)
# The most problems verify_vendor_records names before it stops listing
# them.
MAX_PROBLEMS = 20


class VendorRecordsLoadError(Exception):
    """The records cannot be loaded or checked, for a reason the caller
    prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- Files -------------------------------------------------------------------------


def _require(folder: Path, names: tuple[str, ...]) -> None:
    """Raise, naming the first of `names` that is not in `folder`."""
    for name in names:
        if not (folder / name).exists():
            raise VendorRecordsLoadError(f"{folder / name} is missing")


def _read_lines(path: Path) -> list[Json]:
    """The lines of a file of one JSON object a line."""
    lines = []
    for number, line in enumerate(path.read_bytes().splitlines(), start=1):
        try:
            value = json.loads(line)
        except ValueError as exc:
            raise VendorRecordsLoadError(
                f"{path} does not parse at line {number}: {exc}"
            ) from exc
        if not isinstance(value, dict):
            raise VendorRecordsLoadError(f"{path} does not parse at line {number}")
        lines.append(value)
    return lines


def _read_ids(folder: Path) -> Json:
    """id-map.json, which `load_world` wrote."""
    try:
        id_map = read_id_map(folder)
    except LoadError as exc:
        raise VendorRecordsLoadError(exc.reason) from exc
    if id_map is None:
        raise VendorRecordsLoadError(f"{folder / ID_MAP_FILE} is missing")
    if not isinstance(id_map.get("vendors"), dict):
        raise VendorRecordsLoadError(
            f"{folder / ID_MAP_FILE} holds no vendors; run load_world again"
        )
    return id_map


def _read_report(folder: Path) -> Json:
    """vendor-records-report.json, which the last `load_vendor_records`
    wrote."""
    path = folder / REPORT_FILE
    try:
        report = json.loads(path.read_bytes())
    except ValueError as exc:
        raise VendorRecordsLoadError(f"{path} does not parse: {exc}") from exc
    if not isinstance(report, dict) or not isinstance(report.get("records"), dict):
        raise VendorRecordsLoadError(f"{path} does not parse: it names no records")
    return report


def _vendor_id(id_map: Json, folder: Path, vendor_key: str) -> str:
    vendor_id = id_map["vendors"].get(vendor_key)
    if not isinstance(vendor_id, str):
        raise VendorRecordsLoadError(
            f"{folder / ID_MAP_FILE} has no id for {vendor_key}; run load_world"
        )
    return vendor_id


def _read_world(folder: Path) -> Json:
    try:
        return read_world_file(folder)
    except VendorRecordsError as exc:
        raise VendorRecordsLoadError(exc.reason) from exc


def idempotency_key(world: Json, command: str, record_key: str) -> str:
    """`world:<seed>:<scale>:<command>:<record key>`, as the loader builds
    its own. The same world gives the same key on every run, which is what
    makes a second run a replay."""
    return f"world:{world['seed']}:{world['scale']}:{command}:{record_key}"


# --- Loading -----------------------------------------------------------------------


def load_vendor_records(folder: Path) -> Json:
    """Record every line of vendor-records.jsonl in `folder`, in file
    order, or find it recorded already. Returns the report it wrote.

    Raises VendorRecordsLoadError, before any command, when a file is
    missing or vendor-records.jsonl is not, byte for byte, what world.json
    gives when the records are worked out again: the generator leaves this
    file in place when it writes a new world, so a file of an older world,
    or of another, could otherwise be loaded and then verified against
    itself. Raises it as well at the first command that ends in anything
    but `executed`. Each command commits on its own, so the rows before
    that one stay, and so does the audit entry of the call that was
    refused; no report is written.
    """
    _require(folder, LOAD_FILES)
    world = _read_world(folder)
    try:
        expected = lines_text(build(world).lines)
    except VendorRecordsError as exc:
        raise VendorRecordsLoadError(exc.reason) from exc
    path = folder / VENDOR_RECORDS_FILE
    if path.read_bytes() != expected.encode("ascii"):
        raise VendorRecordsLoadError(
            f"{path} is not what {folder / WORLD_FILE} gives; run build_vendor_records"
        )
    records = _read_lines(path)
    id_map = _read_ids(folder)
    company_id = UUID(id_map["company"])
    # Every id is looked up before the first command, so that a world that
    # was not loaded whole stops here.
    vendor_ids = {
        record["vendor"]: _vendor_id(id_map, folder, record["vendor"])
        for record in records
    }

    actor = Actor.system(company_id)
    ids: dict[str, str] = {}
    replayed = 0
    for issued, record in enumerate(records, start=1):
        key: str = record["key"]
        command, fields, result_key = COMMANDS[record["record"]]
        payload = {
            "vendor_id": vendor_ids[record["vendor"]],
            **{field: record[field] for field in fields},
        }
        with transaction.atomic():
            set_company(company_id)
            outcome = execute(
                command, payload, idempotency_key(world, command, key), actor
            )
        # The command's transaction is committed by now, a refusal's audit
        # entry with it.
        if outcome.outcome != "executed" or outcome.result is None:
            code = f" ({outcome.error_code})" if outcome.error_code else ""
            raise VendorRecordsLoadError(
                f"{key}: {command} ended {outcome.outcome}{code}, as command "
                f"{issued} of {len(records)}; {issued - 1 - replayed} were "
                f"executed and {replayed} replayed before it"
            )
        if outcome.replayed:
            replayed += 1
        ids[key] = outcome.result[result_key]

    report = {
        "commands_issued": len(records),
        "commands_executed": len(records) - replayed,
        "commands_replayed": replayed,
        "records": ids,
    }
    write_json(folder / REPORT_FILE, report)
    return report


# --- Checking ----------------------------------------------------------------------


def _stored(vendor_ids: list[str]) -> dict[str, tuple[str, tuple[Any, ...]]]:
    """Every row of the three tables for those vendors, by its id: the kind
    of its line and what the line would hold, the vendor's id first."""
    stored: dict[str, tuple[str, tuple[Any, ...]]] = {}
    for form in VendorTaxForm.objects.filter(vendor_id__in=vendor_ids):
        stored[str(form.id)] = (
            TAX_FORM,
            (
                str(form.vendor_id),
                form.received_on.isoformat(),
                form.tax_classification,
            ),
        )
    for certificate in VendorInsuranceCertificate.objects.filter(
        vendor_id__in=vendor_ids
    ):
        stored[str(certificate.id)] = (
            INSURANCE,
            (
                str(certificate.vendor_id),
                certificate.kind,
                certificate.carrier,
                certificate.policy_number,
                certificate.expires_on.isoformat(),
            ),
        )
    for row in VendorLicense.objects.filter(vendor_id__in=vendor_ids):
        stored[str(row.id)] = (
            LICENSE,
            (
                str(row.vendor_id),
                row.license_number,
                row.issued_by,
                row.expires_on.isoformat(),
            ),
        )
    return stored


def verify_vendor_records(folder: Path, expect_replay: bool = False) -> dict[str, int]:
    """Check that the database holds, for the vendors of the world in
    `folder`, exactly the rows of vendor-records.jsonl, each with its
    fields and its vendor, and no other row of the three tables for those
    vendors; and that vendor-records-report.json names exactly those rows
    by their ids. Returns how many rows of each kind were checked.

    Raises VendorRecordsLoadError naming the first file that is missing,
    or listing what differs: a row that is missing, one more than the file
    has, a field or a vendor that is not as written, or an id the report
    gets wrong. With `expect_replay` it also requires that the last
    `load_vendor_records` executed no command, as the report says.
    """
    _require(folder, VERIFY_FILES)
    world = _read_world(folder)
    written = _read_lines(folder / VENDOR_RECORDS_FILE)
    id_map = _read_ids(folder)
    report = _read_report(folder)
    recorded_ids: Json = report["records"]
    try:
        vendor_ids = [
            _vendor_id(id_map, folder, vendor["key"]) for vendor in world["vendors"]
        ]
    except KeyError as exc:
        raise VendorRecordsLoadError(
            f"{folder / WORLD_FILE} lacks {exc.args[0]!r}"
        ) from exc

    problems: list[str] = []
    keys = [record["key"] for record in written]
    if sorted(recorded_ids) != sorted(keys):
        problems.append(
            f"{REPORT_FILE} names {len(recorded_ids)} records and "
            f"{VENDOR_RECORDS_FILE} holds {len(keys)}, or their keys differ"
        )

    with transaction.atomic():
        set_company(UUID(id_map["company"]))
        stored = _stored(vendor_ids)

    counts = dict.fromkeys(COMMANDS, 0)
    for record in written:
        key = record["key"]
        kind = record["record"]
        recorded_id = recorded_ids.get(key)
        row = stored.pop(recorded_id, None) if isinstance(recorded_id, str) else None
        if row is None:
            problems.append(f"{key}: the database holds no row with its id")
            continue
        if kind not in COMMANDS:
            problems.append(f"{key}: {kind!r} is no kind of record")
            continue
        expected = (
            kind,
            (
                id_map["vendors"].get(record["vendor"]),
                *(record.get(field) for field in COMMANDS[kind][1]),
            ),
        )
        if row != expected:
            problems.append(f"{key}: expected {expected}, found {row}")
        counts[kind] += 1
    # What is left is in the database and not in the file.
    problems += [
        f"{row_id}: a {kind} row of the world's vendors that "
        f"{VENDOR_RECORDS_FILE} does not hold"
        for row_id, (kind, _) in stored.items()
    ]

    if expect_replay:
        issued = report.get("commands_issued")
        if (
            report.get("commands_executed") != 0
            or report.get("commands_replayed") != issued
            or issued != len(keys)
        ):
            problems.append(
                f"the last load_vendor_records issued {issued} commands, executed "
                f"{report.get('commands_executed')} and replayed "
                f"{report.get('commands_replayed')}: it was to execute none"
            )

    if problems:
        listed = "; ".join(problems[:MAX_PROBLEMS])
        more = len(problems) - MAX_PROBLEMS
        raise VendorRecordsLoadError(
            f"{folder}: {len(problems)} problems: {listed}"
            + (f"; and {more} more" if more > 0 else "")
        )
    return counts

"""Creates the generated company in the database, through the action layer.

`load()` reads world.json from a folder and makes the company it describes:
the company and its staff through the two bootstrap functions, everything
else through `execute()` as the system actor. The numbered comments are the
steps of docs/specs/m0-3-synthetic-world.md.

Every step is safe to repeat, so a crash at any point is recovered by
running the loader again:

- the company id is written to id-map.json before anything is inserted, so
  a rerun finds the same company;
- the company and each staff user are created only if absent;
- every entity command carries an idempotency key built from the world's
  seed and scale, the command and the entity's key, so a command that has
  already run returns its stored result and changes nothing.

The loader never reads an id back from id-map.json except the company's. A
rerun issues every command again and rebuilds the same map from the results.
Events are not loaded.
"""

import itertools
import json
import os
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

from django.db import connection, transaction

from accounts.bootstrap import BootstrapError, create_company, create_staff
from accounts.models import Company, StaffUser
from actions.actor import Actor
from actions.execute import execute
from tenancy.context import set_company
from world.generator import LOADER_FILES, WORLD_FILE, dump_line

Json = dict[str, Any]

ID_MAP_FILE, LOAD_REPORT_FILE = LOADER_FILES
DEFAULT_BATCH_SIZE = 500

# The world.json array each command is issued for, in the order the loader
# issues them: every row a later command names exists by the time it runs.
ENTITY_ARRAYS = (
    ("associations", "create_association"),
    ("units", "create_unit"),
    ("persons", "create_person"),
    ("ownerships", "set_ownership"),
    ("residencies", "set_residency"),
    ("board_seats", "set_board_seat"),
    ("vendors", "create_vendor"),
    ("staff_assignments", "assign_staff"),
)

# Where each command's ids go in id-map.json: the section, and the field of
# the command's result that holds them. assign_staff returns no id and is
# not recorded.
RECORDED = {
    "create_association": ("associations", "association_id"),
    "create_unit": ("units", "unit_id"),
    "create_person": ("persons", "person_id"),
    "set_ownership": ("ownerships", "ownership_ids"),
    "set_residency": ("residencies", "residency_ids"),
    "set_board_seat": ("board_seats", "board_seat_id"),
    "create_vendor": ("vendors", "vendor_id"),
}


class LoadError(Exception):
    """The load stopped for a reason the caller prints. `exit_code` is what
    `manage.py load_world` exits with."""

    def __init__(self, reason: str, exit_code: int = 1) -> None:
        super().__init__(reason)
        self.reason = reason
        self.exit_code = exit_code


# Files


def read_world(folder: Path) -> Json:
    """world.json as the generator wrote it."""
    path = folder / WORLD_FILE
    if not path.exists():
        raise LoadError(f"{path} does not exist; run generate_world first")
    world = _parse(path)
    if not isinstance(world, dict):
        raise LoadError(f"{path} does not parse: it is not a JSON object")
    return world


def read_id_map(folder: Path) -> Json | None:
    """id-map.json, or None when there is no such file. A file that is not a
    JSON object holding the company id raises LoadError naming its path."""
    path = folder / ID_MAP_FILE
    if not path.exists():
        return None
    id_map = _parse(path)
    if not isinstance(id_map, dict) or not _is_uuid(id_map.get("company")):
        raise LoadError(f"{path} does not parse: it holds no company id")
    return id_map


def read_report(folder: Path) -> list[Json]:
    """The runs recorded in load-report.json, oldest first; none when there
    is no such file. A file that is not a JSON array of objects raises
    LoadError naming its path."""
    path = folder / LOAD_REPORT_FILE
    if not path.exists():
        return []
    report = _parse(path)
    if not isinstance(report, list) or not all(
        isinstance(entry, dict) for entry in report
    ):
        raise LoadError(f"{path} does not parse: it is not a JSON array of runs")
    return report


def write_json(path: Path, value: Any) -> None:
    """Write `value` to a `.tmp` sibling and move it into place, so a crash
    leaves either the old file or the new one, never part of one."""
    partial = path.with_name(f"{path.name}.tmp")
    partial.write_text(dump_line(value), encoding="ascii", newline="\n")
    os.replace(partial, path)


def _parse(path: Path) -> Any:
    try:
        return json.loads(path.read_bytes())
    except ValueError as exc:
        raise LoadError(f"{path} does not parse: {exc}") from exc


def _is_uuid(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        UUID(value)
    except ValueError:
        return False
    return True


# The entity commands


@dataclass(frozen=True)
class Step:
    """One entity command: which command, for which object of world.json."""

    command: str
    # The entity part of the idempotency key, and the key in id-map.json.
    entity_key: str
    entity: Json


def entity_key(command: str, entity: Json) -> str:
    """The key that names `entity` in its command's idempotency key."""
    if command == "set_ownership":
        return f"own:{entity['unit']}"
    if command == "set_residency":
        return f"res:{entity['unit']}"
    if command == "set_board_seat":
        return f"seat:{entity['association']}:{entity['person']}"
    if command == "assign_staff":
        return f"assign:{entity['association']}:{entity['staff']}"
    key: str = entity["key"]
    return key


def entity_steps(world: Json) -> list[Step]:
    """Every entity command of `world`, in the order the loader issues them."""
    return [
        Step(command, entity_key(command, entity), entity)
        for array, command in ENTITY_ARRAYS
        for entity in world[array]
    ]


def idempotency_key(world: Json, step: Step) -> str:
    """`world:<seed>:<scale>:<command>:<entity key>`. The same world gives the
    same key on every run, which is what makes a rerun a replay."""
    return f"world:{world['seed']}:{world['scale']}:{step.command}:{step.entity_key}"


def payload_for(step: Step, ids: Json, associations: dict[str, Json]) -> Json:
    """The command payload for `step`, with every key of world.json replaced
    by the id an earlier command returned.

    Only the fields the command's `Payload` declares are sent: an unknown
    field is refused, so an association's assessment fields stay behind.
    """
    entity = step.entity
    if step.command == "create_association":
        return {
            "name": entity["name"],
            "kind": entity["kind"],
            "state": entity["state"],
            "fiscal_year_start_month": entity["fiscal_year_start_month"],
        }
    if step.command == "create_unit":
        # City and postal code belong to the association and are shared by
        # its units.
        association = associations[entity["association"]]
        return {
            "association_id": ids["associations"][entity["association"]],
            "label": entity["label"],
            "street": entity["street"],
            "city": association["city"],
            "postal_code": association["postal_code"],
        }
    if step.command == "create_person":
        # A missing email or phone is sent as null: an empty string is refused.
        return {
            "full_name": entity["full_name"],
            "email": entity["email"] or None,
            "phone": entity["phone"] or None,
        }
    if step.command in ("set_ownership", "set_residency"):
        return {
            "unit_id": ids["units"][entity["unit"]],
            "person_ids": [ids["persons"][person] for person in entity["persons"]],
            "start_date": entity["start_date"],
        }
    if step.command == "set_board_seat":
        return {
            "association_id": ids["associations"][entity["association"]],
            "person_id": ids["persons"][entity["person"]],
            "title": entity["title"],
            "start_date": entity["start_date"],
        }
    if step.command == "create_vendor":
        return {
            "name": entity["name"],
            "trade": entity["trade"],
            "email": entity["email"] or None,
            "phone": entity["phone"] or None,
        }
    if step.command == "assign_staff":
        return {
            "association_id": ids["associations"][entity["association"]],
            "staff_user_id": ids["staff"][entity["staff"]],
            "assigned": True,
        }
    raise ValueError(f"the loader issues no {step.command!r} command")


# The load


def load(folder: Path, password: str, batch_size: int = DEFAULT_BATCH_SIZE) -> Json:
    """Create the company that `folder`/world.json describes, or finish
    creating it. Returns the entry this run added to load-report.json.

    Raises LoadError when the load cannot go on; nothing of the step that
    failed is kept.
    """
    if batch_size < 1:
        raise LoadError("the batch size must be at least 1")
    # Read all three files before anything changes: one that does not parse
    # stops the load here.
    world = read_world(folder)
    id_map = read_id_map(folder)
    report = read_report(folder)

    if id_map is None:
        # 1. A first run must not write into a database that already uses
        # this world's staff emails: they would belong to another company.
        emails = [_normal_email(staff["email"]) for staff in world["staff"]]
        if staff_emails_taken(emails) > 0:
            raise LoadError(
                "a staff email of this world is already in use, so it is "
                "loaded already or its emails belong to another company; "
                f"there is no {folder / ID_MAP_FILE} to continue from",
                exit_code=2,
            )
        # 2. The company id is on disk before the first insert.
        company_id = mint_company_id()
        write_json(folder / ID_MAP_FILE, {"company": str(company_id)})
    else:
        company_id = UUID(id_map["company"])

    # 3. The company and its staff, in one transaction.
    try:
        with transaction.atomic():
            staff_ids = _company_and_staff(world, company_id, password)
    except BootstrapError as exc:
        raise LoadError(exc.reason) from exc

    # 4. The entity commands, one batch per transaction.
    ids: Json = {
        "company": str(company_id),
        "staff": staff_ids,
        **{section: {} for section, _ in RECORDED.values()},
    }
    started = monotonic()
    issued, replayed = _run_steps(world, ids, company_id, batch_size)
    elapsed = monotonic() - started

    # 5. The whole id map, then this run's line in the report.
    write_json(folder / ID_MAP_FILE, ids)
    entry = {
        "run": len(report) + 1,
        "commands_issued": issued,
        "commands_executed": issued - replayed,
        "commands_replayed": replayed,
        "elapsed_seconds": round(elapsed, 3),
    }
    write_json(folder / LOAD_REPORT_FILE, [*report, entry])
    return entry


def staff_emails_taken(emails: list[str]) -> int:
    """How many of `emails` a staff user of any company holds. Asked through
    the owner-owned function, because no company is set yet."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT staff_emails_taken(%s::text[])", [emails])
        (count,) = cursor.fetchone()
    return int(count)


def mint_company_id() -> UUID:
    """A new company id, minted by the database as it mints every other id."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT uuidv7()")
        (company_id,) = cursor.fetchone()
    minted: UUID = company_id
    return minted


def _normal_email(email: str) -> str:
    """An email as the bootstrap functions store it."""
    return email.strip().lower()


def _company_and_staff(world: Json, company_id: UUID, password: str) -> dict[str, str]:
    """Create the company, its admin and its other staff, whichever are
    absent, and return every staff user's id by staff key."""
    set_company(company_id)
    staff = [(entry["key"], _normal_email(entry["email"])) for entry in world["staff"]]
    roles = {_normal_email(entry["email"]): entry["role"] for entry in world["staff"]}
    if not Company.objects.filter(pk=company_id).exists():
        admin = next((email for email in roles if roles[email] == "admin"), None)
        if admin is None:
            raise LoadError("the world has no staff user with the admin role")
        create_company(world["company"]["name"], admin, password, company_id=company_id)
    present = list(StaffUser.objects.values_list("email", flat=True))
    for _, email in staff:
        if email not in present:
            create_staff(company_id, email, roles[email], password)
    # Through the fence: only this company's staff are visible.
    by_email = dict(StaffUser.objects.values_list("email", "id"))
    return {key: str(by_email[email]) for key, email in staff}


def _run_steps(
    world: Json, ids: Json, company_id: UUID, batch_size: int
) -> tuple[int, int]:
    """Issue every entity command, one batch per transaction, filling `ids`
    from the results. Returns how many `execute()` calls were made and how
    many of them were replays.

    A command that ends with anything but `executed` raises, which rolls
    back its batch; the batches before it stay.
    """
    actor = Actor.system(company_id)
    associations = {entry["key"]: entry for entry in world["associations"]}
    issued = replayed = 0
    for batch in itertools.batched(entity_steps(world), batch_size):
        with transaction.atomic():
            set_company(company_id)
            for step in batch:
                outcome = execute(
                    step.command,
                    payload_for(step, ids, associations),
                    idempotency_key(world, step),
                    actor,
                )
                issued += 1
                if outcome.outcome != "executed" or outcome.result is None:
                    code = f" ({outcome.error_code})" if outcome.error_code else ""
                    raise LoadError(
                        f"{step.entity_key}: {step.command} "
                        f"ended {outcome.outcome}{code}"
                    )
                if outcome.replayed:
                    replayed += 1
                if step.command in RECORDED:
                    section, field = RECORDED[step.command]
                    ids[section][step.entity_key] = outcome.result[field]
    return issued, replayed

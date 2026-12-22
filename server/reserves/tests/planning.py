"""What the tests of a reserve plan's arithmetic share: the demo's plan as
the spec works it out by hand, and small ways to change it."""

import copy
import json
from pathlib import Path
from typing import Any, cast

from reserves.projection import Bill, Component, Inputs, Plan, Start

EXAMPLE_PATH = Path(__file__).parent / "plan_example.json"


def example() -> dict[str, Any]:
    """The whole answer of `GET /api/reserve-plans/{id}` for the demo's
    plan. The browser's tests keep a copy of the same file."""
    return cast(dict[str, Any], json.loads(EXAMPLE_PATH.read_text(encoding="utf-8")))


def example_plan() -> Plan:
    return cast(Plan, example()["plan"])


def example_inputs(**changes: Any) -> Inputs:
    return cast(Inputs, {**copy.deepcopy(example_plan()["inputs"]), **changes})


def example_start(**changes: Any) -> Start:
    return cast(Start, {**copy.deepcopy(example_plan()["start"]), **changes})


def thing(name: str, cost_cents: int, due_year: int, **changes: Any) -> Component:
    """A thing to be replaced, its cost in dollars of 2026 and from no
    source."""
    return cast(
        Component,
        {
            "name": name,
            "cost_cents": cost_cents,
            "cost_year": 2026,
            "due_year": due_year,
            "every_years": None,
            "document_id": None,
            "section_number": None,
            "source_gives_cost_year": None,
            **changes,
        },
    )


def billed(*groups: tuple[int, int]) -> dict[str, Any]:
    """The part of a start that says how many homes were billed what."""
    bills: list[Bill] = [
        {"homes": homes, "assessment_cents": cents, "reserve_cents": 0}
        for homes, cents in groups
    ]
    return {"bills": bills, "homes": sum(homes for homes, _ in groups)}


def cents(text: str) -> int:
    """An amount as the spec writes it: `1,171.81`, or `(4,503.56)` below
    zero."""
    digits = text.strip("()").replace(",", "").replace(".", "")
    return -int(digits) if text.startswith("(") else int(digits)

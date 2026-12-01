"""A withdrawn photograph is in no reading (criterion 11 of
docs/specs/m4-7-1-inspections.md, the readings' half).

After a withdrawal the photograph is in no list and no count: the list of
its round under its own state and under none, the round's `counts`, the
rounds' `photographs` and `with_finding`, and a violation's
`later_photographs`. Its own reading and its image answer 404. And the
entry of the Audit log that added it still names its home and its day,
and no target: it links nowhere.

Each reading is asked before the withdrawal and after it, so that what is
gone was there. What the command refuses is its own tests'. Every test is
rolled back.
"""

import json
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import ROLES, World
from conftest import ApiClient
from inspections.tests.reading import NOT_FOUND, home, read, withdraw
from inspections.tests.support import (
    LAWN,
    add_photograph,
    added,
    png,
    record_finding,
    record_rule,
    sha256,
    start_round,
    system,
)
from tenancy.context import set_company

FEBRUARY, MARCH = "2025-02-10", "2025-03-10"
FILE = png(tail=b"A made-up file.")
OTHER_FILE = png(tail=b"Another made-up file.")


def _thing(client: ApiClient, audit_id: Any) -> dict[str, Any]:
    """What the Audit log says an entry's command touched: the `thing` of
    the entry with that id, as `GET /api/audit` sends it."""
    listed = read(
        client,
        "/api/audit",
        {"command_name": "add_inspection_photograph", "limit": 200},
    )
    (entry,) = [item for item in listed["items"] if item["id"] == str(audit_id)]
    thing: dict[str, Any] = entry["thing"]
    return thing


def _named(target: dict[str, Any] | None) -> dict[str, Any] | None:
    """A target's names that hold a value."""
    if target is None:
        return None
    return {name: value for name, value in target.items() if value is not None}


@pytest.mark.django_db
def test_a_withdrawn_photograph_is_in_no_list_no_count_and_no_link(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 11 and inspection rule 1: a photograph added by
    mistake is shown to nobody and usable for nothing from the moment it
    is withdrawn, and the log that says it was added leads nowhere;
    fails_when=after the withdrawal the photograph is still in the list
    of its round, under no state or under its own, or in the round's
    `counts`, which must go from 2 in all and 2 not read to 1 and 1; the
    rounds' `photographs` does not go from 2 to 1 for its round, or another
    round's numbers move; it is still among the later photographs of the
    home's open violation; its own reading or its image is answered
    anything but 404 `not found`, for one of the four roles, its tag
    named or not; its id stands anywhere in one of the five readings
    that held it; the entry of the Audit log that added it does not name
    the home `101` and the day of its round, or still has a target; or
    the other photograph of the round loses its place, its reading, its
    image or its entry's target;
    no_claim=one photograph with no finding, withdrawn by the admin; one
    that holds a finding or that a notice or a closing names cannot be
    withdrawn at all, which is the command's own test's.
    """
    unit_id = world.company.unit_ids[0]
    other_home = home(world, "102", "102 Alder Way")
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    sighting = added(system(world), february, unit_id, FILE)
    added(system(world), february, other_home, FILE)
    violation_id = UUID(record_finding(world, sighting)["violation_id"])
    # March: two photographs of the home, of which the first is the one
    # added by mistake.
    mistake = add_photograph(system(world), march, unit_id, FILE)
    kept = add_photograph(system(world), march, unit_id, OTHER_FILE)
    assert mistake.result is not None and kept.result is not None
    gone, stays = mistake.result["photograph_id"], kept.result["photograph_id"]
    set_company(world.company.id)
    client = clients["read_only"]

    inspections = f"/api/associations/{world.association_id}/inspections"
    photographs = f"/api/inspection-rounds/{march}/photographs"
    violation = f"/api/violations/{violation_id}"
    reading = f"/api/inspection-photographs/{gone}"
    image = f"{reading}/image"

    def rounds() -> list[tuple[str, int, int]]:
        return [
            (walked["walked_on"], walked["photographs"], walked["with_finding"])
            for walked in read(client, inspections)["rounds"]
        ]

    def listed(state: str | None = None) -> list[str]:
        query = {} if state is None else {"state": state}
        return [item["id"] for item in read(client, photographs, query)["items"]]

    def later() -> list[str]:
        return sorted(
            photograph["id"]
            for photograph in read(client, violation)["later_photographs"]
        )

    # Before: it is in every one of them.
    assert rounds() == [(MARCH, 2, 0), (FEBRUARY, 2, 1)]
    assert listed() == listed("not_read") == [gone, stays]
    assert listed("finding_recorded") == []
    assert read(client, photographs)["counts"] == {
        "all": 2,
        "finding_proposed": 0,
        "finding_recorded": 0,
        "needs_person": 0,
        "nothing_found": 0,
        "not_read": 2,
    }
    assert later() == sorted([gone, stays])
    assert read(client, reading)["may_withdraw"] is True
    assert client.get(image).content == FILE
    named = client.client.get(image, headers={"If-None-Match": f'"{sha256(FILE)}"'})
    assert named.status_code == 304
    target = {
        "page": "inspections",
        "association_id": str(world.association_id),
        "round_id": str(march),
    }
    before = _thing(client, mistake.audit_id)
    assert (before["kind"], before["home"], before["day"]) == (
        "inspection_photograph",
        "101",
        MARCH,
    )
    assert _named(before["target"]) == {**target, "photograph_id": gone}

    withdraw(world, gone)
    set_company(world.company.id)

    # After: in no list and no count.
    assert rounds() == [(MARCH, 1, 0), (FEBRUARY, 2, 1)]
    assert listed() == listed("not_read") == [stays]
    assert listed("finding_recorded") == []
    assert read(client, photographs)["counts"] == {
        "all": 1,
        "finding_proposed": 0,
        "finding_recorded": 0,
        "needs_person": 0,
        "nothing_found": 0,
        "not_read": 1,
    }
    assert later() == [stays]
    for url in (inspections, photographs, violation):
        assert gone not in json.dumps(read(client, url)), url
    assert gone not in json.dumps(
        read(client, f"/api/associations/{world.association_id}/violations")
    )
    # Its own reading and its image answer 404, to every role, also to a
    # browser that holds the picture and names its tag.
    tag = f'"{sha256(FILE)}"'
    for role in ROLES:
        answers = [
            clients[role].get(reading),
            clients[role].get(image),
            clients[role].client.get(image, headers={"If-None-Match": tag}),
        ]
        for response in answers:
            assert response.status_code == 404, role
            assert response.json() == NOT_FOUND, role
            assert FILE not in response.content, role
    # The entry that added it names its home and its day, and no target.
    after = _thing(client, mistake.audit_id)
    assert (after["kind"], after["home"], after["day"], after["target"]) == (
        "inspection_photograph",
        "101",
        MARCH,
        None,
    )
    # The photograph that stayed is where it was.
    other = _thing(client, kept.audit_id)
    assert (other["home"], other["day"]) == ("101", MARCH)
    assert _named(other["target"]) == {**target, "photograph_id": stays}
    assert read(client, f"/api/inspection-photographs/{stays}")["id"] == stays
    assert client.get(f"/api/inspection-photographs/{stays}/image").content == (
        OTHER_FILE
    )

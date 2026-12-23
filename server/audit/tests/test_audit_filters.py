"""The Audit log by actor and by day, the log's actors, and an entry's
actor's address (N1-14 and N1-21 to N1-26 of
docs/specs/n1-names-and-records.md): the four parameters `GET /api/audit`
gains, the one name an item gains, `actor_email`, and
`GET /api/audit/actors`.

A day is a day of UTC, and the reading reads no clock. The audit table
refuses a changed time, so an entry that needs a time of its own is
inserted with it, by raw SQL as the app role inside the company's fence,
and none is updated. The fixture gives nobody a name: a test that needs
one sets it by the command. Every test here is rolled back, and none
writes a number of the fixture's commands or entries: what the fixture
left is read from the log itself.
"""

import json
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext

from accounts.api import staff_members
from accounts.bootstrap import create_company
from actions.tests.world import ROLES, World, table_counts, table_rows
from audit import api as audit_api
from audit.models import AuditEntry
from conftest import (
    PASSWORD,
    ApiClient,
    TwoCompanies,
    add_staff,
    agent_actor,
    executed,
    run_command,
    staff_actor,
)
from homeagent.api import api
from tenancy.context import set_company

AUDIT = "/api/audit"
ACTORS = "/api/audit/actors"
STAFF = "/api/staff"
RUNS = "/api/agent-runs"
CHANGING = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
# The sixteen names of an item of the log, in the order the reading sends
# them.
ITEM_NAMES = [
    "id",
    "occurred_at",
    "association_id",
    "association_name",
    "actor_type",
    "actor_id",
    "actor_label",
    "actor_email",
    "command_name",
    "payload",
    "outcome",
    "proposal_id",
    "error_code",
    "error_detail",
    "thing",
    "withheld",
]


def _page(client: ApiClient, **query: Any) -> dict[str, Any]:
    """One page of the log, which must answer 200."""
    response = client.get(AUDIT, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    return body


def _items(client: ApiClient, **query: Any) -> list[dict[str, Any]]:
    """Every entry the filters select, which must fit one page of 200."""
    body = _page(client, **{"limit": 200, **query})
    assert body["next_cursor"] is None, query
    return list(body["items"])


def _ids(items: list[dict[str, Any]]) -> list[str]:
    return [item["id"] for item in items]


def _pages(client: ApiClient, limit: int, **query: Any) -> list[list[dict[str, Any]]]:
    """Every page the filters select, read with the cursor, each request
    under the filters the cursor was given under."""
    pages: list[list[dict[str, Any]]] = []
    cursor = None
    while True:
        asked = {"limit": limit, **query}
        if cursor is not None:
            asked["cursor"] = cursor
        body = _page(client, **asked)
        pages.append(list(body["items"]))
        cursor = body["next_cursor"]
        if cursor is None:
            return pages
        assert len(pages) < 100, "the cursor does not end"


def _statements(client: ApiClient, path: str, **query: Any) -> list[str]:
    """The statements one request runs."""
    with CaptureQueriesContext(connection) as captured:
        response = client.get(path, query)
    assert response.status_code == 200, response.content
    return [entry["sql"] for entry in captured.captured_queries]


def _write(
    company_id: UUID,
    actor_type: str,
    actor_id: UUID | None,
    at: str | None = None,
    *,
    command_name: str = "create_person",
    payload: dict[str, Any] | None = None,
    outcome: str = "executed",
    association_id: UUID | None = None,
) -> str:
    """An entry the test writes itself, by raw SQL as the app role, with
    its time where one is given and the database's own where none is. The
    company must be set. Returns the entry's id."""
    row: dict[str, Any] = {
        "company_id": company_id,
        "association_id": association_id,
        "actor_type": actor_type,
        "actor_id": actor_id,
        "command_name": command_name,
        "payload": json.dumps(payload or {"full_name": "Written Person"}),
        "outcome": outcome,
        "request_id": uuid4(),
    }
    marks = {name: "%s::jsonb" if name == "payload" else "%s" for name in row}
    if at is not None:
        row["occurred_at"] = at
        marks["occurred_at"] = "%s::timestamptz"
    with connection.cursor() as cursor:
        cursor.execute(
            f"INSERT INTO audit_entry ({', '.join(row)}) "
            f"VALUES ({', '.join(marks.values())}) RETURNING id",
            list(row.values()),
        )
        return str(cursor.fetchone()[0])


def _name(world: World, who: str, name: str | None) -> None:
    """Give a staff member of the world a name, or take it away, by the
    command, as the admin."""
    executed(
        "set_staff_name",
        {"staff_user_id": str(world.staff_ids[who]), "name": name},
        world.admin,
    )


def _newest_first(items: list[dict[str, Any]]) -> bool:
    """Whether these entries stand newest first, by time and then id."""
    keys = [(item["occurred_at"], item["id"]) for item in items]
    return keys == sorted(keys, reverse=True)


# --- N1-21 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_log_by_actor(world: World, two_companies: TwoCompanies) -> None:
    """protects=N1-21 and audit log rule 2: the log can be asked what one
    actor did, and what the actors of one type did;
    fails_when=`actor_type=staff` with a staff member's id gives another
    set of entries than that person's, `actor_type=agent` with an agent's
    id another than that agent's, `actor_type=system` another than the
    system's, or `actor_type` alone another than every entry of that
    type; an id is compared whatever the type, so that an agent's id
    given as a staff member's, or a staff member's given as an agent's,
    finds entries; `actor_id` alone, or with `actor_type=system`, answers
    anything but 422; an id of another company's staff member finds an
    entry; or an entry under a filter holds another thing, or another
    value of any name, than it holds in the whole log;
    no_claim=one company's log, read whole in one page of 200: the
    fixture's entries, three staff members' calls, two agents' and the
    system's, and one entry the test writes with the type `agent` and a
    staff member's id; what is expected under a filter is worked out
    from the whole log's own items.
    """
    company, b = world.company, two_companies.b
    manager, accountant = world.staff_ids["manager"], world.staff_ids["accountant"]
    second_agent = UUID(
        executed("create_agent", {"name": "Larch Agent"}, world.admin)["agent_id"]
    )
    # Calls of two staff members, each of which names a thing, and one
    # that was denied.
    vendor = executed(
        "create_vendor",
        {"name": "Filtered Vendor", "trade": "plumbing"},
        world.actors["manager"],
    )
    executed(
        "update_vendor",
        {"vendor_id": vendor["vendor_id"], "phone": "555-0199"},
        world.actors["accountant"],
    )
    denied = run_command(
        "create_agent", {"name": "Denied Agent"}, world.actors["manager"]
    )
    assert denied.outcome == "denied_permission"
    # A call of each of two agents, which is proposed.
    world.propose("create_vendor", world.valid_payload("create_vendor"))
    proposed = run_command(
        "create_person", {"full_name": "Filtered Person"}, agent_actor(second_agent)
    )
    assert proposed.outcome == "proposed"
    client = world.client("read_only")
    everything = _items(client)
    assert all(list(item) == ITEM_NAMES for item in everything)

    def matching(**fields: Any) -> list[dict[str, Any]]:
        return [
            item
            for item in everything
            if all(item[name] == value for name, value in fields.items())
        ]

    # One actor: exactly that actor's entries, each whole, with its thing.
    staff = {"admin": company.admin_id, "manager": manager, "accountant": accountant}
    for who, staff_id in staff.items():
        found = _items(client, actor_type="staff", actor_id=str(staff_id))
        assert found == matching(actor_type="staff", actor_id=str(staff_id)), who
        assert 0 < len(found) < len(everything), who
    for agent_id in (company.agent_id, second_agent):
        found = _items(client, actor_type="agent", actor_id=str(agent_id))
        assert found == matching(actor_type="agent", actor_id=str(agent_id))
        assert 0 < len(found) < len(everything)
    of_the_manager = _items(client, actor_type="staff", actor_id=str(manager))
    assert [entry["command_name"] for entry in of_the_manager] == [
        "create_agent",
        "create_vendor",
    ]
    made = of_the_manager[1]["thing"]
    assert (made["kind"], made["name"]) == ("named", "Filtered Vendor")
    assert made["target"]["vendor_id"] == vendor["vendor_id"]
    (changed,) = _items(client, actor_type="staff", actor_id=str(accountant))
    assert changed["command_name"] == "update_vendor"
    assert changed["thing"]["name"] == "Filtered Vendor"

    # One type: every entry of it, and no other.
    by_type = {
        actor_type: _items(client, actor_type=actor_type)
        for actor_type in ("staff", "agent", "system")
    }
    for actor_type, found in by_type.items():
        assert found == matching(actor_type=actor_type), actor_type
        assert 0 < len(found) < len(everything), actor_type
    assert {UUID(entry["actor_id"]) for entry in by_type["staff"]} == set(
        staff.values()
    )
    assert {entry["actor_id"] for entry in by_type["system"]} == {None}
    assert {
        entry["command_name"]
        for entry in by_type["system"]
        if entry["command_name"] in ("bootstrap_company", "create_staff")
    } == {"bootstrap_company", "create_staff"}
    # The three types part the log.
    assert sorted(_ids([*by_type["staff"], *by_type["agent"], *by_type["system"]])) == (
        sorted(_ids(everything))
    )

    # An id is one actor's of the type it is asked with: an agent's id
    # given as a staff member's finds nothing, and a staff member's given
    # as an agent's nothing either.
    assert _items(client, actor_type="staff", actor_id=str(company.agent_id)) == []
    assert _items(client, actor_type="staff", actor_id=str(second_agent)) == []
    assert _items(client, actor_type="agent", actor_id=str(manager)) == []
    assert _items(client, actor_type="agent", actor_id=str(accountant)) == []
    assert _items(client, actor_type="staff", actor_id=str(uuid4())) == []
    # With an entry the test writes itself, whose type is `agent` and
    # whose id is the manager's: the agent's filter finds that one and
    # none of the person's own, and the person's filter does not find it.
    set_company(company.id)
    stray = _write(company.id, "agent", manager)
    assert _ids(_items(client, actor_type="agent", actor_id=str(manager))) == [stray]
    assert _items(client, actor_type="staff", actor_id=str(manager)) == of_the_manager

    # The new filters join the three that were there.
    assert _items(
        client,
        actor_type="staff",
        actor_id=str(manager),
        outcome="denied_permission",
    ) == matching(
        actor_type="staff", actor_id=str(manager), outcome="denied_permission"
    )
    assert _ids(
        _items(client, actor_type="staff", actor_id=str(manager), outcome="executed")
    ) == [of_the_manager[1]["id"]]

    # An id with no type, with the system's type, and what is no type and
    # no id: 422, in Ninja's own body.
    for bad, place in (
        (f"actor_id={manager}", ["query", "actor_id"]),
        (f"actor_type=system&actor_id={manager}", ["query", "actor_id"]),
        ("actor_type=owner", ["query", "actor_type"]),
        ("actor_type=", ["query", "actor_type"]),
        ("actor_type=staff&actor_id=not-an-id", ["query", "actor_id"]),
        ("actor_type=staff&actor_id=", ["query", "actor_id"]),
    ):
        response = client.client.get(f"{AUDIT}?{bad}")
        assert response.status_code == 422, bad
        detail = response.json()["detail"]
        assert isinstance(detail, list) and detail[0]["loc"] == place, bad

    # Another company's staff member has no entry here, whatever they did
    # in their own company; and this company's manager has none there.
    assert _items(client, actor_type="staff", actor_id=str(b.admin_id)) == []
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    theirs = _items(as_b, actor_type="staff", actor_id=str(b.admin_id))
    assert theirs and not set(_ids(theirs)) & set(_ids(everything))
    assert _items(as_b, actor_type="staff", actor_id=str(manager)) == []
    assert _items(as_b, actor_type="agent", actor_id=str(company.agent_id)) == []


# --- N1-22 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_log_by_day(world: World) -> None:
    """protects=N1-22 and audit log rule 2: the log can be asked what
    happened on a day, and a day is a day of UTC, from its first moment
    to its last, whatever the reader's zone and whatever the clock says;
    fails_when=`from_day` keeps an entry before the day's first moment or
    drops one at it, `to_day` drops an entry at the day's last moment,
    23:59:59.999999, or keeps one at the next day's first, as when
    `to_day` is read as the day's first moment or a day is added to;
    `from_day` after `to_day` answers anything but 200 with no entry;
    `to_day=9999-12-31` or `from_day=0001-01-01` answers anything but
    200; a text that is no day, `2026-02-31`, `2026-2-3` and `today`
    among them, answers anything but 422; an entry whose time was written
    in another zone is listed under another day than its day of UTC; or
    a statement the reading sends holds `CURRENT_DATE`, `now(` or
    `clock_timestamp`, as when a day is worked out in the server's own
    zone;
    no_claim=six entries inserted by raw SQL with their times, beside the
    fixture's, which are of the day the test runs and so later than all
    six; the audit table refuses a changed time, which its own tests
    hold, so no entry is updated here.
    """
    company = world.company
    manager = world.staff_ids["manager"]
    first, second = "2024-02-29", "2024-03-01"
    set_company(company.id)
    long_before = _write(company.id, "system", None, "2019-07-04 08:00:00+00")
    noon_of_the_first = _write(company.id, "staff", manager, f"{first} 12:00:00+00")
    last_of_the_first = _write(
        company.id, "staff", manager, f"{first} 23:59:59.999999+00"
    )
    first_of_the_second = _write(
        company.id, "staff", manager, f"{second} 00:00:00.000000+00"
    )
    noon_of_the_second = _write(company.id, "staff", manager, f"{second} 12:00:00+00")
    # A time written in another zone: four in the morning of 11 June at
    # five and a half hours east is half past ten at night of 10 June.
    shifted = _write(company.id, "system", None, "2024-06-11 04:00:00+05:30")
    client = world.client("read_only")
    everything = _items(client)
    times = {item["id"]: item["occurred_at"] for item in everything}
    assert [
        times[entry]
        for entry in (
            long_before,
            noon_of_the_first,
            last_of_the_first,
            first_of_the_second,
            noon_of_the_second,
            shifted,
        )
    ] == [
        "2019-07-04T08:00:00.000000Z",
        "2024-02-29T12:00:00.000000Z",
        "2024-02-29T23:59:59.999999Z",
        "2024-03-01T00:00:00.000000Z",
        "2024-03-01T12:00:00.000000Z",
        "2024-06-10T22:30:00.000000Z",
    ]

    def on(**query: Any) -> list[str]:
        found = _items(client, **query)
        assert _newest_first(found), query
        return _ids(found)

    # Each day's two, the newer first: the last moment of a day is that
    # day's, and the first moment of the next is the next day's.
    assert on(from_day=first, to_day=first) == [last_of_the_first, noon_of_the_first]
    assert on(from_day=second, to_day=second) == [
        noon_of_the_second,
        first_of_the_second,
    ]
    assert on(from_day=first, to_day=second) == [
        noon_of_the_second,
        first_of_the_second,
        last_of_the_first,
        noon_of_the_first,
    ]
    # A first day alone: the entries from that day on, the fixture's
    # among them, which are of the day the test runs.
    from_the_second = on(from_day=second)
    assert from_the_second == [
        item["id"]
        for item in everything
        if item["occurred_at"] >= "2024-03-01T00:00:00.000000Z"
    ]
    assert from_the_second[-2:] == [noon_of_the_second, first_of_the_second]
    assert shifted in from_the_second and len(from_the_second) > 3
    assert not {long_before, noon_of_the_first, last_of_the_first} & set(
        from_the_second
    )
    # A last day alone: the entries up to that day's last moment.
    assert on(to_day=first) == [last_of_the_first, noon_of_the_first, long_before]
    assert on(to_day="2024-02-28") == [long_before]
    # A day is a day of UTC, however the time was written.
    assert on(from_day="2024-06-10", to_day="2024-06-10") == [shifted]
    assert on(from_day="2024-06-11", to_day="2024-06-11") == []

    # A first day after the last: 200, and no entry.
    assert _page(client, from_day=second, to_day=first) == {
        "items": [],
        "next_cursor": None,
    }
    # The two ends of the calendar answer: no day is added to.
    assert on(to_day="9999-12-31") == _ids(everything)
    assert on(from_day="0001-01-01") == _ids(everything)
    assert on(from_day="0001-01-01", to_day="9999-12-31") == _ids(everything)
    assert on(from_day="9999-12-31") == []
    assert on(to_day="0001-01-01") == []

    # What is no day: 422, in Ninja's own body.
    for name in ("from_day", "to_day"):
        for bad in (
            "2026-02-31",
            "2026-2-3",
            "today",
            "",
            "20260203",
            "1772150400",
            "2026-02-03T00:00:00Z",
        ):
            response = client.client.get(f"{AUDIT}?{name}={bad}")
            assert response.status_code == 422, (name, bad)
            detail = response.json()["detail"]
            assert isinstance(detail, list), (name, bad)
            assert detail[0]["loc"] == ["query", name], (name, bad)

    # The reading reads no clock: the two moments of the days are values
    # of the one statement that reads the entries.
    statements = _statements(client, AUDIT, from_day=first, to_day=second)
    (of_the_log,) = [sql for sql in statements if '"audit_entry"' in sql]
    assert "2024-02-29" in of_the_log and "00:00:00" in of_the_log
    assert "2024-03-01" in of_the_log and "23:59:59.999999" in of_the_log
    for sql in statements:
        lowered = sql.lower()
        for clock in ("current_date", "now(", "clock_timestamp", "current_time"):
            assert clock not in lowered, sql


# --- N1-23 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_filters_join_and_page(world: World) -> None:
    """protects=N1-23 and audit log rule 2: the log's filters join by
    "and", the order under any filter is the log's own, and the cursor
    pages a filtered log as it pages the whole one, which is what a file
    of the log is made from;
    fails_when=with an actor, two days, an outcome, a command and an
    association set at once the entries are not exactly those that pass
    all of them; the entries under a filter are not newest first, by time
    and then id; a log of 430 entries of one actor, read with `limit=200`
    and the cursor, gives an entry twice, leaves one out, gives another
    actor's, or gives them in another order than `limit=50` does; or a
    page that has a cursor holds fewer entries than the limit, as when a
    filter is applied after the page is cut;
    no_claim=144 entries written by raw SQL, one of each combination of
    four actors, three days, two outcomes, two commands and two
    associations or none, at two times of each day, so that many hold
    one time; and 430 of one more staff member at 62 moments of five
    days, seven at each but the last, with 186 of other actors at the
    same moments. What is expected is worked out from the whole log's
    own items.
    """
    company = world.company
    set_company(company.id)
    days = ("2024-02-28", "2024-02-29", "2024-03-01")
    actors: tuple[tuple[str, UUID | None], ...] = (
        ("staff", world.staff_ids["manager"]),
        ("staff", world.staff_ids["accountant"]),
        ("agent", company.agent_id),
        ("system", None),
    )
    outcomes = ("executed", "denied_permission")
    commands = ("create_person", "create_vendor")
    associations = (*company.association_ids, None)
    number = 0
    for day in days:
        for actor_type, actor_id in actors:
            for outcome in outcomes:
                for command_name in commands:
                    for association_id in associations:
                        number += 1
                        _write(
                            company.id,
                            actor_type,
                            actor_id,
                            f"{day} {6 + 12 * (number % 2):02d}:00:00+00",
                            command_name=command_name,
                            payload={"full_name": f"Joined {number}"}
                            if command_name == "create_person"
                            else {"name": f"Joined {number}", "trade": "pool"},
                            outcome=outcome,
                            association_id=association_id,
                        )
    assert number == 144
    client = world.client("accountant")
    everything = [item for page in _pages(client, 200) for item in page]
    assert _newest_first(everything)
    assert len({item["id"] for item in everything}) == len(everything) > 144

    def passing(query: dict[str, str]) -> list[dict[str, Any]]:
        """The entries of the whole log that pass every filter of a
        query, worked out here from the items themselves."""
        found = []
        for item in everything:
            day = item["occurred_at"][:10]
            if (
                item["actor_type"] == query["actor_type"]
                and item["actor_id"] == query.get("actor_id")
                and query["from_day"] <= day <= query["to_day"]
                and item["outcome"] == query["outcome"]
                and item["command_name"] == query["command_name"]
                and item["association_id"] == query["association_id"]
            ):
                found.append(item)
        return found

    sizes = set()
    for actor_type, actor_id in actors:
        for from_day, to_day in ((days[0], days[0]), (days[0], days[1]), days[1:]):
            for outcome in outcomes:
                for command_name in commands:
                    for association_id in company.association_ids:
                        query = {
                            "actor_type": actor_type,
                            "from_day": from_day,
                            "to_day": to_day,
                            "outcome": outcome,
                            "command_name": command_name,
                            "association_id": str(association_id),
                        }
                        if actor_id is not None:
                            query["actor_id"] = str(actor_id)
                        found = _items(client, **query)
                        assert found == passing(query), query
                        assert _newest_first(found), query
                        sizes.add(len(found))
    # One day's or two days' entries of one combination, and never none.
    assert sizes == {1, 2}
    # With four of the five and no association, the entries of the two
    # associations and of none, some of them at one time.
    joined = _items(
        client,
        actor_type="system",
        from_day=days[0],
        to_day=days[2],
        outcome="executed",
        command_name="create_vendor",
    )
    assert len(joined) == 9 and _newest_first(joined)
    assert len({item["occurred_at"] for item in joined}) < len(joined)

    # --- 430 entries of one actor, by pages ---------------------------------
    set_company(company.id)
    pager, _ = add_staff(company.id, "manager")
    other, _ = add_staff(company.id, "accountant")
    # The entry's id, and the day of the moment it was written with. Seven
    # entries hold each moment, so that a page of 50 and a page of 200
    # each end inside one.
    written: dict[str, str] = {}
    for index in range(62):
        moment = f"2024-05-{1 + index % 5:02d} {index // 5:02d}:15:00+00"
        for _ in range(min(7, 430 - len(written))):
            written[_write(company.id, "staff", pager, moment)] = moment[:10]
        # Other actors' entries at the same moment.
        _write(company.id, "system", None, moment)
        _write(company.id, "system", None, moment)
        _write(company.id, "staff", other, moment)
    assert len(written) == 430
    of_the_pager = {"actor_type": "staff", "actor_id": str(pager)}

    by_200 = _pages(client, 200, **of_the_pager)
    by_50 = _pages(client, 50, **of_the_pager)
    assert [len(page) for page in by_200] == [200, 200, 30]
    assert [len(page) for page in by_50] == [50] * 8 + [30]
    in_200 = [item for page in by_200 for item in page]
    in_50 = [item for page in by_50 for item in page]
    # Each of the actor's entries once, and no other's, in one order.
    assert _ids(in_200) == _ids(in_50)
    assert in_200 == in_50
    assert len(set(_ids(in_200))) == 430 and set(_ids(in_200)) == set(written)
    assert {item["actor_id"] for item in in_200} == {str(pager)}
    assert _newest_first(in_200)
    # A page ends inside a moment, where the id decides.
    assert by_50[0][-1]["occurred_at"] == by_50[1][0]["occurred_at"]
    assert by_200[0][-1]["occurred_at"] == by_200[1][0]["occurred_at"]

    # With a day beside the actor, a page that has a cursor is full: the
    # day is a condition of the statement, and no page is cut first.
    on_the_third = {entry for entry, day in written.items() if day == "2024-05-03"}
    assert 50 < len(on_the_third) < 100
    by_day = _pages(
        client, 50, from_day="2024-05-03", to_day="2024-05-03", **of_the_pager
    )
    assert [len(page) for page in by_day] == [50, len(on_the_third) - 50]
    of_the_day = _ids([item for page in by_day for item in page])
    assert of_the_day == [
        item["id"] for item in in_50 if item["occurred_at"][:10] == "2024-05-03"
    ]
    assert set(of_the_day) == on_the_third
    # And by pages of 200 with the two days around it.
    around_it = {
        entry for entry, day in written.items() if "2024-05-02" <= day <= "2024-05-04"
    }
    assert 200 < len(around_it) < 400
    around = _pages(
        client, 200, from_day="2024-05-02", to_day="2024-05-04", **of_the_pager
    )
    assert [len(page) for page in around] == [200, len(around_it) - 200]
    of_the_three = _ids([item for page in around for item in page])
    assert of_the_three == [
        item["id"]
        for item in in_50
        if "2024-05-02" <= item["occurred_at"][:10] <= "2024-05-04"
    ]
    assert set(of_the_three) == around_it


# --- N1-24 -------------------------------------------------------------------------


def _actors(client: ApiClient) -> list[dict[str, Any]]:
    """The log's actors, which must answer 200 with its one key."""
    response = client.get(ACTORS)
    assert response.status_code == 200, response.content
    body = response.json()
    assert set(body) == {"items"}
    items: list[dict[str, Any]] = body["items"]
    assert all(list(item) == ["type", "id", "label"] for item in items)
    return items


@pytest.mark.django_db
def test_the_logs_actors(
    world: World, two_companies: TwoCompanies, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=N1-24, audit log rule 2 and work rule 6: the filter Actor
    of the Audit log offers the actors the log holds an entry of, each
    once, by the label the log's column gives them, so that every choice
    shows a row;
    fails_when=`GET /api/audit/actors` gives an actor twice, leaves one
    with an entry out, holds a staff member or an agent with no entry, as
    when the actors are read from the staff's table and not from the
    log, or an actor of another company's log; the staff do not stand
    first, by label in lower case and then by id, then the agents, by
    name in lower case and then by id, then the system; a staff member
    with a name is not listed by it, or one whose row is gone not by the
    type; an item holds another name than `type`, `id` and `label`, or an
    address beside a label; an actor of the answer shows no entry when
    the list is filtered by it; or the reading sends another number of
    statements than three, or another number for a log of a thousand
    entries than for a log of ten;
    no_claim=two companies, and a third made here for the count; the
    names are set by the command; the labels the fixture's actors hold
    are read from the answer and from the rule, and no number of the
    fixture's entries is written.
    """
    company, b = world.company, two_companies.b
    ids, emails = dict(world.staff_ids), dict(world.emails)
    set_company(company.id)
    # Three staff members with an entry: one named in small letters, one
    # in capitals and one with no name. The admin has the fixture's.
    for who in ("manager", "accountant", "read_only"):
        run_command("create_person", {"full_name": f"By {who}"}, world.actors[who])
    _name(world, "manager", "abel Marrow")
    _name(world, "accountant", "Zora Finchley")
    # A staff member with a name and no entry, and one with neither.
    ids["idle"], emails["idle"] = add_staff(company.id, "manager")
    executed(
        "set_staff_name",
        {"staff_user_id": str(ids["idle"]), "name": "Bram Okonjo"},
        world.admin,
    )
    add_staff(company.id, "read_only")
    # Two agents more with an entry each, and one with none.
    agents = {"Alder Agent": company.agent_id}
    for name in ("Zinnia Agent", "birch agent", "Cedar Agent"):
        agents[name] = UUID(
            executed("create_agent", {"name": name}, world.admin)["agent_id"]
        )
    world.propose("create_vendor", world.valid_payload("create_vendor"))
    for name in ("Zinnia Agent", "birch agent"):
        outcome = run_command(
            "create_person", {"full_name": f"By {name}"}, agent_actor(agents[name])
        )
        assert outcome.outcome == "proposed"
    # An entry of a staff member and one of an agent whose rows are gone.
    staff_gone, agent_gone = uuid4(), uuid4()
    _write(company.id, "staff", staff_gone)
    _write(company.id, "agent", agent_gone)
    client = world.client("read_only")

    items = _actors(client)

    labels = {
        "admin": emails["admin"],
        "manager": "abel Marrow",
        "accountant": "Zora Finchley",
        "read_only": emails["read_only"],
    }
    staff = sorted(
        [
            *(
                {"type": "staff", "id": str(ids[who]), "label": label}
                for who, label in labels.items()
            ),
            {"type": "staff", "id": str(staff_gone), "label": "staff"},
        ],
        key=lambda item: (item["label"].lower(), item["id"]),
    )
    of_agents = sorted(
        [
            *(
                {"type": "agent", "id": str(agents[name]), "label": name}
                for name in ("Alder Agent", "Zinnia Agent", "birch agent")
            ),
            {"type": "agent", "id": str(agent_gone), "label": "agent"},
        ],
        key=lambda item: (item["label"].lower(), item["id"]),
    )
    assert items == [
        *staff,
        *of_agents,
        {"type": "system", "id": None, "label": "system"},
    ]
    # By label in lower case: a name in small letters stands before the
    # addresses and a name in capitals after them, and "birch agent"
    # between two names in capitals.
    staff_labels = [item["label"] for item in staff]
    assert (staff_labels[0], staff_labels[-1]) == ("abel Marrow", "Zora Finchley")
    assert sorted(staff_labels) != staff_labels
    assert [item["label"] for item in of_agents] == [
        "agent",
        "Alder Agent",
        "birch agent",
        "Zinnia Agent",
    ]
    # Each actor once; the two with no entry, and the address of a person
    # who has a name, are not in the answer.
    assert len({(item["type"], item["id"]) for item in items}) == len(items)
    text = json.dumps(items)
    for absent in (
        str(ids["idle"]),
        "Bram Okonjo",
        emails["idle"],
        str(agents["Cedar Agent"]),
        "Cedar Agent",
        emails["manager"],
        emails["accountant"],
    ):
        assert absent not in text, absent

    # Every choice shows a row: the list under each actor's filter holds
    # an entry, and each entry it holds is that actor's, by the label.
    for item in items:
        query = {"actor_type": item["type"], "limit": 200}
        if item["id"] is not None:
            query["actor_id"] = item["id"]
        found = _page(client, **query)["items"]
        assert found, item
        assert {entry["actor_label"] for entry in found} == {item["label"]}, item
        assert {entry["actor_id"] for entry in found} == {item["id"]}, item

    # Company B's actors are its own.
    as_b = ApiClient()
    assert as_b.login(b.admin_email).status_code == 200
    theirs = _actors(as_b)
    assert [(item["type"], item["label"]) for item in theirs] == [
        ("staff", b.admin_email),
        ("agent", "Birch Agent"),
        ("system", "system"),
    ]
    assert not {item["id"] for item in theirs if item["id"]} & {
        item["id"] for item in items
    }
    assert str(b.admin_id) not in text and "Birch Agent" not in text

    # Two staff members of one label, which only a rule put in the place
    # of the one rule gives: they stand by id.
    monkeypatch.setattr(audit_api, "staff_label", lambda name, email: "somebody")
    alike = [item for item in _actors(client) if item["type"] == "staff"]
    assert [item["id"] for item in alike] == sorted(
        [str(ids[who]) for who in labels] + [str(staff_gone)],
        key=lambda value: ("somebody" if value != str(staff_gone) else "staff", value),
    )
    monkeypatch.undo()

    # --- Three statements, for a log of ten entries and of a thousand -----------
    with transaction.atomic():
        company_id, admin_id = create_company(
            "Juniper Management", "admin@juniper.example.com", PASSWORD
        )
        staff_ids = {"admin": admin_id}
        logins = {"admin": "admin@juniper.example.com"}
        for role in ROLES[1:]:
            staff_ids[role], logins[role] = add_staff(company_id, role)
        set_company(company_id)
        agent_id = UUID(
            executed(
                "create_agent",
                {"name": "Juniper Agent"},
                staff_actor(staff_ids["admin"]),
            )["agent_id"]
        )
        # The bootstrap, the three staff members and the agent are five
        # entries; five more, of two staff members and of the agent.
        for actor_type, actor_id in (
            ("staff", staff_ids["manager"]),
            ("staff", staff_ids["manager"]),
            ("staff", staff_ids["accountant"]),
            ("agent", agent_id),
            ("agent", agent_id),
        ):
            _write(company_id, actor_type, actor_id)
        assert AuditEntry.objects.count() == 10
    reader = ApiClient()
    assert reader.login(logins["read_only"]).status_code == 200

    def asked() -> tuple[list[str], list[str]]:
        """The statements of the reading itself, and of one request."""
        set_company(company_id)
        with CaptureQueriesContext(connection) as captured:
            audit_api.logged_actors()
        of_the_reading = [entry["sql"] for entry in captured.captured_queries]
        return of_the_reading, _statements(reader, ACTORS)

    of_ten, request_of_ten = asked()
    assert [(item["type"], item["label"]) for item in _actors(reader)] == [
        ("staff", logins["accountant"]),
        ("staff", logins["admin"]),
        ("staff", logins["manager"]),
        ("agent", "Juniper Agent"),
        ("system", "system"),
    ]
    set_company(company_id)
    AuditEntry.objects.bulk_create(
        [
            AuditEntry(
                company_id=company_id,
                actor_type=actor_type,
                actor_id=actor_id,
                command_name="create_person",
                payload={"full_name": "One of a thousand"},
                outcome="executed",
                request_id=uuid4(),
            )
            for actor_type, actor_id, count in (
                ("staff", staff_ids["admin"], 400),
                ("agent", agent_id, 300),
                ("system", None, 289),
                # One actor the log did not hold.
                ("staff", staff_ids["read_only"], 1),
            )
            for _ in range(count)
        ]
    )
    assert AuditEntry.objects.count() == 1_000
    of_a_thousand, request_of_a_thousand = asked()

    assert len(_actors(reader)) == 6
    # Three statements: the distinct actors of the log, the staff and the
    # agents; the first is the same text for a thousand entries as for ten.
    for statements in (of_ten, of_a_thousand):
        assert len(statements) == 3
        assert '"audit_entry"' in statements[0] and "DISTINCT" in statements[0]
        assert '"actor_type"' in statements[0] and '"actor_id"' in statements[0]
        assert '"staff_user"' in statements[1]
        assert '"agent"' in statements[2]
    assert of_a_thousand[0] == of_ten[0]
    assert len(request_of_a_thousand) == len(request_of_ten)
    for statements in (request_of_ten, request_of_a_thousand):
        assert len([sql for sql in statements if '"audit_entry"' in sql]) == 1


# --- N1-25 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_an_entry_holds_its_actors_address(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=N1-25 and name rule 4: the log never rests on a name: an
    entry of a staff member holds the person's email address beside the
    label, read beside the label and not through it;
    fails_when=an entry of a staff member with a name holds anything but
    the name as `actor_label` and the address as `actor_email`; an entry
    of a staff member with no name does not hold the address under both,
    as when the address is sent only for a person who has a name; an
    entry of an agent, of the system, of a staff member whose row is gone
    or one whose type is `agent` and whose id is a staff member's holds
    an address; a name set after an entry was written does not change
    that entry's label, or changes its address; the address follows a
    function put in the place of `actor_labels` or of `staff_label`; an
    item holds other names than the sixteen written out here, or in
    another order; the schema the server exports requires `actor_email`
    of an item; or the list's four new parameters do not stand after
    `outcome` and before `cursor`;
    no_claim=one company; the staff member whose row is gone is one the
    test made and took away by raw SQL; the schema is the one the server
    exports when it is asked here, which the gate holds the committed
    `web/openapi.json` to.
    """
    company = world.company
    ids, emails = world.staff_ids, world.emails
    set_company(company.id)
    _name(world, "manager", "Dana Whitcombe")
    by_named = run_command(
        "create_vendor", world.valid_payload("create_vendor"), world.actors["manager"]
    )
    by_unnamed = run_command(
        "create_vendor",
        world.valid_payload("create_vendor"),
        world.actors["accountant"],
    )
    by_agent = run_command(
        "create_vendor", world.valid_payload("create_vendor"), world.agent
    )
    assert (by_named.outcome, by_unnamed.outcome, by_agent.outcome) == (
        "executed",
        "executed",
        "proposed",
    )
    # A staff member who called a command, and whose row is then gone.
    leaver, leaver_email = add_staff(company.id, "manager")
    by_leaver = run_command(
        "create_vendor", world.valid_payload("create_vendor"), staff_actor(leaver)
    )
    assert by_leaver.outcome == "executed"
    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM staff_user WHERE id = %s", [leaver])
        assert cursor.rowcount == 1
    # An entry whose type is `agent` and whose id is the manager's.
    stray = _write(company.id, "agent", ids["manager"])
    client = world.client("read_only")

    def read() -> dict[str, dict[str, Any]]:
        items = _items(client)
        assert all(list(item) == ITEM_NAMES for item in items)
        return {item["id"]: item for item in items}

    def who(item: dict[str, Any]) -> tuple[str, str | None]:
        return item["actor_label"], item["actor_email"]

    assert len(ITEM_NAMES) == len(set(ITEM_NAMES)) == 16
    items = read()
    named = str(by_named.audit_id)
    unnamed = str(by_unnamed.audit_id)
    assert who(items[named]) == ("Dana Whitcombe", emails["manager"])
    # A person with no name: the address is the label, and is sent as the
    # address too.
    assert who(items[unnamed]) == (emails["accountant"], emails["accountant"])
    assert who(items[str(by_agent.audit_id)]) == ("Alder Agent", None)
    assert who(items[str(by_leaver.audit_id)]) == ("staff", None)
    assert items[stray]["actor_email"] is None
    of_the_system = [item for item in items.values() if item["actor_type"] == "system"]
    assert of_the_system
    assert {who(item) for item in of_the_system} == {("system", None)}
    # Every entry of a staff member whose row is found holds the person's
    # address, and no entry of another actor holds one.
    address = {str(staff_id): emails[role] for role, staff_id in ids.items()}
    for item in items.values():
        if item["actor_type"] == "staff" and item["actor_id"] != str(leaver):
            assert item["actor_email"] == address[item["actor_id"]], item["id"]
        else:
            assert item["actor_email"] is None, item["id"]
    assert leaver_email not in {item["actor_email"] for item in items.values()}

    # A name set after an entry was written: the entry reads by the name
    # of today, and its address is what it was.
    set_company(company.id)
    _name(world, "accountant", "Rafael Ibarrola")
    renamed = read()
    assert who(renamed[unnamed]) == ("Rafael Ibarrola", emails["accountant"])
    assert who(renamed[named]) == who(items[named])
    assert {
        name: value for name, value in renamed[unnamed].items() if name != "actor_label"
    } == {
        name: value for name, value in items[unnamed].items() if name != "actor_label"
    }
    # And a name taken away: the address again, under both.
    set_company(company.id)
    _name(world, "manager", None)
    assert who(read()[named]) == (emails["manager"], emails["manager"])
    set_company(company.id)
    _name(world, "manager", "Dana Whitcombe")
    before = {entry: item["actor_email"] for entry, item in read().items()}
    assert who(read()[named]) == ("Dana Whitcombe", emails["manager"])

    # The address is read beside the label and not through it: with
    # another function in the place of `actor_labels`, and then of
    # `staff_label`, every label is that function's and every address is
    # what it was.
    with monkeypatch.context() as patch:
        patch.setattr(
            audit_api,
            "actor_labels",
            lambda entries: {entry.id: "somebody" for entry in entries},
        )
        replaced = read()
    assert {item["actor_label"] for item in replaced.values()} == {"somebody"}
    assert {entry: item["actor_email"] for entry, item in replaced.items()} == before
    with monkeypatch.context() as patch:
        patch.setattr(audit_api, "staff_label", lambda name, email: "somebody")
        replaced = read()
    assert who(replaced[named]) == ("somebody", emails["manager"])
    assert who(replaced[unnamed]) == ("somebody", emails["accountant"])
    assert {entry: item["actor_email"] for entry, item in replaced.items()} == before

    # The schema the server exports: an item's sixteen names in their
    # order, of which `actor_email` alone is not required; and the four
    # new parameters between `outcome` and `cursor`.
    schema = api.get_openapi_schema()
    entry = schema["components"]["schemas"]["AuditEntryOut"]
    assert list(entry["properties"]) == ITEM_NAMES
    assert set(entry["required"]) == set(ITEM_NAMES) - {"actor_email"}
    assert list(audit_api.AuditListParams.model_fields) == [
        "association_id",
        "command_name",
        "outcome",
        "actor_type",
        "actor_id",
        "from_day",
        "to_day",
        "cursor",
        "limit",
    ]
    asked = schema["paths"]["/api/audit"]["get"]["parameters"]
    assert {(item["name"], item["required"]) for item in asked} == {
        (name, False) for name in audit_api.AuditListParams.model_fields
    }


# --- N1-14 -------------------------------------------------------------------------


def _unit(association_id: UUID, number: int) -> dict[str, Any]:
    """The payload of an entry that added a home, which names its
    association."""
    return {
        "association_id": str(association_id),
        "label": f"C{number}",
        "street": f"{number} Counted Way",
        "city": "Springfield",
        "postal_code": "00000",
    }


def _naming(statements: list[str], table: str) -> list[str]:
    """The statements that name a table."""
    return [sql for sql in statements if f'"{table}"' in sql]


@pytest.mark.django_db
def test_the_number_of_statements_does_not_grow(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=N1-14 and work rule 6: the Audit log's list asks the
    database the same number of times whatever the page holds and
    whatever it is filtered by, one statement more than before this
    piece, for the addresses of a page's staff; and no reading puts its
    rows in order by a name in a statement;
    fails_when=the list sends another number of statements for a page of
    two entries than of fifty, for entries of one association than of
    thirty, by one actor than by twenty, with the new filters than
    without, or with a name set for every staff member of the page than
    for none, as when a label, an address or an association's name is
    read once for each entry; that number is not one more than the list
    sends with `actor_emails` put aside, or the one more does not name
    `staff_user`; a page whose things name twenty staff members sends
    another number than one whose things name two, as when the reader of
    the staff in `audit/things.py` asks once for each row; the runs' list
    sends another number with names than
    without; `GET /api/staff` reads `staff_user` with more than one
    statement of its own; a statement of the staff's reading or of the
    log's actors holds an `ORDER BY`; or either answer keeps its order
    when `staff_label` is replaced by a function that turns the labels
    round, as when a statement sorts by the stored name;
    no_claim=one company with thirty associations and twenty staff
    members; the entries are written by raw SQL, all of one command,
    which adds a home and reads no table for its thing, so that the
    pages compared hold the same kinds of rows, but for the twenty
    entries of `set_staff_name` the test's own calls leave, whose things
    name a staff member each; every count is made
    inside this test and compared with another made here. The runs are
    the fixture's. The packets' list is held in the packets' own test.
    """
    company, admin = world.company, world.admin
    manager = world.staff_ids["manager"]
    client = world.client("read_only")
    # The runs' list while nobody has a name. The fixture's admin
    # finalized a questionnaire, so a run's detail holds a person.
    runs_with_no_name = _statements(client, RUNS)
    assert world.emails["admin"] in json.dumps(client.get(RUNS).json())
    set_company(company.id)
    associations = [*company.association_ids]
    for number in range(28):
        made = executed(
            "create_association",
            {"name": f"Counted Association {number}", "kind": "hoa", "state": "TX"},
            admin,
        )
        associations.append(UUID(made["association_id"]))
    staff = [*world.staff_ids.values()]
    staff += [add_staff(company.id, "manager")[0] for _ in range(16)]
    assert len(associations) == 30 and len(staff) == 20
    # The newest fifty entries of the log: twenty actors, thirty
    # associations.
    for index in range(50):
        _write(
            company.id,
            "staff",
            staff[index % 20],
            f"2100-01-01 00:00:{index:02d}+00",
            command_name="create_unit",
            payload=_unit(associations[index % 30], index),
            association_id=associations[index % 30],
        )
    # Three days: one actor and one association; one actor and thirty
    # associations; twenty actors and one association.
    for index in range(30):
        for day, association_id in (
            ("2090-01-01", associations[0]),
            ("2090-01-02", associations[index]),
        ):
            _write(
                company.id,
                "staff",
                manager,
                f"{day} 00:00:{index:02d}+00",
                command_name="create_unit",
                payload=_unit(association_id, index),
                association_id=association_id,
            )
    for index in range(20):
        _write(
            company.id,
            "staff",
            staff[index],
            f"2090-01-03 00:00:{index:02d}+00",
            command_name="create_unit",
            payload=_unit(associations[0], index),
            association_id=associations[0],
        )
    queries: dict[str, dict[str, Any]] = {
        "two": {"limit": 2},
        "fifty": {"limit": 50},
        "one association": {"from_day": "2090-01-01", "to_day": "2090-01-01"},
        "thirty associations": {"from_day": "2090-01-02", "to_day": "2090-01-02"},
        "twenty actors": {"from_day": "2090-01-03", "to_day": "2090-01-03"},
        "one actor by days": {
            "actor_type": "staff",
            "actor_id": str(manager),
            "from_day": "2090-01-01",
            "to_day": "2090-01-02",
        },
        "one type": {"actor_type": "staff", "limit": 50},
    }
    # What each page holds: its entries, their actors and their
    # associations.
    held = {}
    for name, query in queries.items():
        items = _page(client, **query)["items"]
        assert {item["command_name"] for item in items} == {"create_unit"}, name
        assert all(item["thing"]["home"] for item in items), name
        held[name] = (
            len(items),
            len({item["actor_id"] for item in items}),
            len({item["association_id"] for item in items}),
        )
    assert held["two"][0] == 2
    assert held["fifty"] == held["one type"] == (50, 20, 30)
    assert held["one association"] == (30, 1, 1)
    assert held["thirty associations"] == (30, 1, 30)
    assert held["twenty actors"] == (20, 20, 1)
    assert held["one actor by days"][:2] == (50, 1)

    def counted() -> dict[str, list[str]]:
        return {
            name: _statements(client, AUDIT, **query) for name, query in queries.items()
        }

    def labels_of(name: str) -> set[tuple[str, str]]:
        items = _page(client, **queries[name])["items"]
        return {(item["actor_label"], item["actor_email"]) for item in items}

    # With no name set: every label is the address.
    with_no_name = counted()
    number = len(with_no_name["fifty"])
    assert {name: len(statements) for name, statements in with_no_name.items()} == (
        dict.fromkeys(queries, number)
    )
    assert all(label == email for label, email in labels_of("twenty actors"))
    # With a name set for every staff member: every label is a name, and
    # the number is what it was.
    set_company(company.id)
    for index, staff_id in enumerate(staff, start=1):
        executed(
            "set_staff_name",
            {"staff_user_id": str(staff_id), "name": f"Counted Member {index:02d}"},
            admin,
        )
    with_names = counted()
    assert {name: len(statements) for name, statements in with_names.items()} == (
        dict.fromkeys(queries, number)
    )
    named = labels_of("twenty actors")
    assert len(named) == 20
    assert all(
        label.startswith("Counted Member ") and "@" in email for label, email in named
    )
    # The entries, the associations' names, the labels and the addresses
    # are each one statement, for one and for many.
    for statements in (*with_no_name.values(), *with_names.values()):
        assert len(_naming(statements, "audit_entry")) == 1
        assert len(_naming(statements, "association")) == 1
        assert len(_naming(statements, "staff_user")) == len(
            _naming(with_names["fifty"], "staff_user")
        )

    # A page whose things name staff members: the twenty entries that set
    # the names, each of which names its staff member by the address. The
    # reader of the staff in `audit/things.py` asks once for a page, for
    # two staff members as for twenty.
    naming = {"command_name": "set_staff_name"}
    naming_two = _statements(client, AUDIT, limit=2, **naming)
    naming_twenty = _statements(client, AUDIT, limit=50, **naming)
    of_names = _page(client, limit=50, **naming)["items"]
    assert len(of_names) == 20
    assert len({item["thing"]["name"] for item in of_names}) == 20
    assert all("@" in item["thing"]["name"] for item in of_names)
    assert {item["thing"]["name_set"] for item in of_names} == {
        label for label, _ in named
    }
    assert len(naming_twenty) == len(naming_two)
    assert len(_naming(naming_twenty, "staff_user")) == len(
        _naming(naming_two, "staff_user")
    )

    # One more than the list sent before this piece, and the one more
    # names `staff_user`: the same page with `actor_emails` put aside.
    with monkeypatch.context() as patch:
        patch.setattr(audit_api, "actor_emails", lambda entries: {})
        without = _statements(client, AUDIT, limit=50)
    assert len(without) == number - 1
    assert len(_naming(without, "staff_user")) == (
        len(_naming(with_names["fifty"], "staff_user")) - 1
    )
    for table in ("audit_entry", "association"):
        assert len(_naming(without, table)) == 1, table

    # The runs' list sends the number it sent, with names and without.
    assert len(_statements(client, RUNS)) == len(runs_with_no_name)

    # The staff's reading is one statement, and neither it nor a statement
    # of the log's actors puts its rows in order.
    set_company(company.id)
    with CaptureQueriesContext(connection) as captured:
        members = staff_members()
    (of_the_staff,) = [entry["sql"] for entry in captured.captured_queries]
    assert len(members) == 20 and '"staff_user"' in of_the_staff
    assert "ORDER BY" not in of_the_staff.upper()
    with CaptureQueriesContext(connection) as captured:
        logged = audit_api.logged_actors()
    of_the_actors = [entry["sql"] for entry in captured.captured_queries]
    assert len(of_the_actors) == 3
    assert not any("ORDER BY" in sql.upper() for sql in of_the_actors)
    assert len([actor for actor in logged if actor["type"] == "staff"]) == 20

    # Both answers stand in the order of the labels, worked out after the
    # labels are: with a function that turns the labels round in the
    # place of the rule, both follow the new order.
    def staff_of_the_log() -> list[dict[str, Any]]:
        return [item for item in _actors(client) if item["type"] == "staff"]

    listed = client.get(STAFF).json()["items"]
    in_the_log = staff_of_the_log()
    assert [item["label"] for item in listed] == [
        f"Counted Member {index:02d}" for index in range(1, 21)
    ]
    assert [item["label"] for item in in_the_log] == [item["label"] for item in listed]
    monkeypatch.setattr(
        audit_api,
        "staff_label",
        lambda name, email: (email if name is None else name)[::-1],
    )
    turned = client.get(STAFF).json()["items"]
    turned_in_the_log = staff_of_the_log()
    assert {item["id"]: item["label"] for item in turned} == {
        item["id"]: item["label"][::-1] for item in listed
    }
    assert [item["id"] for item in turned] == [
        item["id"]
        for item in sorted(
            listed, key=lambda item: (item["label"][::-1].lower(), item["email"])
        )
    ]
    assert [item["id"] for item in turned] != [item["id"] for item in listed]
    assert [item["id"] for item in turned_in_the_log] == [
        item["id"]
        for item in sorted(
            in_the_log, key=lambda item: (item["label"][::-1].lower(), item["id"])
        )
    ]
    assert [item["id"] for item in turned_in_the_log] != [
        item["id"] for item in in_the_log
    ]


# --- N1-26 -------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_logs_readings_read(world: World, api_client: ApiClient) -> None:
    """protects=N1-26, audit log rule 5 and work rule 1: the log's list
    with its new parameters and the log's actors read: neither writes a
    row or an audit entry or takes a lock, and every staff role may read
    both, signed in;
    fails_when=either answers anything but 401 with no session or
    anything but 200 to one of the four roles, either accepts a POST, a
    request runs a statement that changes a row other than the session's
    or takes a lock, or a fenced table holds another row, or the log
    another entry, afterwards;
    no_claim=one company whose log holds entries of staff members, of
    agents and of the system; an owner's session is refused by the test
    that walks every operation of the committed schema.
    """
    company = world.company
    manager = world.staff_ids["manager"]
    set_company(company.id)
    _name(world, "manager", "Dana Whitcombe")
    run_command(
        "create_vendor", world.valid_payload("create_vendor"), world.actors["manager"]
    )
    world.propose("create_vendor", world.valid_payload("create_vendor"))
    queries: tuple[dict[str, Any], ...] = (
        {"actor_type": "staff"},
        {"actor_type": "staff", "actor_id": str(manager)},
        {"actor_type": "agent", "actor_id": str(company.agent_id)},
        {"actor_type": "system", "limit": 200},
        {"from_day": "2020-01-01"},
        {"to_day": "2100-01-01"},
        {
            "actor_type": "staff",
            "actor_id": str(manager),
            "from_day": "2020-01-01",
            "to_day": "2100-01-01",
            "outcome": "executed",
            "command_name": "create_vendor",
        },
    )
    for path, query in ((AUDIT, queries[-1]), (ACTORS, {})):
        response = api_client.get(path, query)
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Unauthorized"}
    clients = {role: world.client(role) for role in ROLES}
    set_company(company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    statements: list[str] = []
    for role, client in clients.items():
        for query in queries:
            asked = _statements(client, AUDIT, **query)
            statements += asked
            assert len(_naming(asked, "audit_entry")) == 1, (role, query)
        assert _page(client, **queries[-1])["items"], role
        statements += _statements(client, ACTORS)
        assert len(_actors(client)) >= 3, role
        assert client.post(AUDIT, {}).status_code == 405, role
        assert client.post(ACTORS, {}).status_code == 405, role

    written = [sql for sql in statements if sql.lstrip().upper().startswith(CHANGING)]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    assert not any("FOR UPDATE" in sql or "FOR NO KEY" in sql for sql in statements)
    assert not any("LOCK TABLE" in sql.upper() for sql in statements)
    set_company(company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries

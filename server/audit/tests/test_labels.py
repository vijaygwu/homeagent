"""The one rule of a person's label (N1-10 of
docs/specs/n1-names-and-records.md): `staff_label`, `staff_labels`,
`actor_labels` and `actor_emails` of audit/api.py.

A staff member is called by the name where one is set and by the email
where none is. The Audit log alone also reads an actor's address, beside
the label and not through it. The fixture gives nobody a name: the test
sets the names it needs by the command. It is rolled back.
"""

from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Agent
from actions.tests.world import World
from audit import api as audit_api
from audit.models import AuditEntry
from conftest import add_staff, executed
from tenancy.context import set_company


def _entry(
    company_id: UUID, actor_type: str, actor_id: UUID | None, number: int
) -> AuditEntry:
    """An entry the test writes itself, as a command that was carried out
    leaves one, for an actor of that type and id."""
    return AuditEntry.objects.create(
        company_id=company_id,
        actor_type=actor_type,
        actor_id=actor_id,
        command_name="create_person",
        payload={"full_name": f"Label Person {number}"},
        outcome="executed",
        request_id=uuid4(),
    )


def _statements_of(captured: CaptureQueriesContext) -> list[str]:
    return [entry["sql"] for entry in captured.captured_queries]


@pytest.mark.django_db
def test_the_one_rule_of_a_label(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """protects=N1-10, name rule 2 and work rule 2: a person's label has
    one rule, the name where one is set and the email where none is, which
    is read for many people with one statement; and the log reads an
    actor's address beside the label, for a staff member alone;
    fails_when=`staff_label` gives the email where a name is set, or
    anything but the email where none is; `staff_labels` gives another
    label than the rule's, a label for an id that names no staff member of
    the company, more than one statement for five staff members or for
    one, as when it reads one row at a time, or any statement for no id;
    `actor_labels` gives a staff member anything but the label, an agent
    anything but its name, the system anything but `system`, or an actor
    whose row is gone anything but its type, or reads the staff otherwise
    than through `staff_labels`; `actor_emails` gives a staff member with
    a name or without one anything but the address, gives one to an
    agent's entry, to the system's or to a staff member's whose row is
    gone, sends more than one statement for five entries or any for
    entries of no staff member, or gives an address to an entry whose
    type is `agent` and whose id is a staff member's, as when an id is
    looked up whatever the actor's type;
    no_claim=six staff members of one company, three of them named by the
    command, two agents and entries the test writes itself; the statements
    are counted on this connection.
    """
    company = world.company
    set_company(company.id)
    ids, emails = dict(world.staff_ids), dict(world.emails)
    ids["second manager"], emails["second manager"] = add_staff(company.id, "manager")
    ids["second reader"], emails["second reader"] = add_staff(company.id, "read_only")
    names = {
        "admin": "Morgan Ellery",
        "manager": "Dana Whitcombe",
        "second reader": "Tessa Lindgren",
    }
    for who, name in names.items():
        executed(
            "set_staff_name",
            {"staff_user_id": str(ids[who]), "name": name},
            world.admin,
        )
    # What each of the six is called: three by name, three by email.
    called = {who: names.get(who, emails[who]) for who in ids}
    assert len(set(called.values())) == 6

    # --- staff_label -----------------------------------------------------------
    assert audit_api.staff_label("Dana Whitcombe", "manager1@example.com") == (
        "Dana Whitcombe"
    )
    assert audit_api.staff_label(None, "manager1@example.com") == (
        "manager1@example.com"
    )

    # --- staff_labels ----------------------------------------------------------
    five = [ids[who] for who in list(ids)[:5]]
    with CaptureQueriesContext(connection) as captured:
        of_five = audit_api.staff_labels(five)
    assert of_five == {ids[who]: called[who] for who in list(ids)[:5]}
    assert len(_statements_of(captured)) == 1
    assert '"staff_user"' in _statements_of(captured)[0]
    with CaptureQueriesContext(connection) as captured:
        of_one = audit_api.staff_labels([ids["manager"]])
    assert of_one == {ids["manager"]: "Dana Whitcombe"}
    assert len(_statements_of(captured)) == 1
    with CaptureQueriesContext(connection) as captured:
        assert audit_api.staff_labels([]) == {}
        assert audit_api.staff_labels(iter(())) == {}
    assert _statements_of(captured) == []
    # An id that names no staff member of the company has no label: one
    # of nothing, an agent's, and a staff member's of the other company.
    gone = uuid4()
    with CaptureQueriesContext(connection) as captured:
        some = audit_api.staff_labels([gone, company.agent_id, ids["admin"]])
    assert some == {ids["admin"]: "Morgan Ellery"}
    assert len(_statements_of(captured)) == 1

    # --- actor_labels ----------------------------------------------------------
    second_agent = UUID(
        executed("create_agent", {"name": "Label Agent"}, world.admin)["agent_id"]
    )
    agent_names = dict(Agent.objects.values_list("id", "name"))
    assert agent_names[company.agent_id] == "Alder Agent"
    entries = {
        "named": _entry(company.id, "staff", ids["manager"], 1),
        "unnamed": _entry(company.id, "staff", ids["accountant"], 2),
        "named again": _entry(company.id, "staff", ids["manager"], 3),
        "agent": _entry(company.id, "agent", company.agent_id, 4),
        "second agent": _entry(company.id, "agent", second_agent, 5),
        "system": _entry(company.id, "system", None, 6),
        "staff gone": _entry(company.id, "staff", gone, 7),
        "agent gone": _entry(company.id, "agent", uuid4(), 8),
    }
    with CaptureQueriesContext(connection) as captured:
        labels = audit_api.actor_labels(entries.values())
    assert {key: labels[entry.id] for key, entry in entries.items()} == {
        "named": "Dana Whitcombe",
        "unnamed": emails["accountant"],
        "named again": "Dana Whitcombe",
        "agent": "Alder Agent",
        "second agent": "Label Agent",
        "system": "system",
        "staff gone": "staff",
        "agent gone": "agent",
    }
    # One statement for the staff and one for the agents.
    assert len(_statements_of(captured)) == 2
    # The system's entries alone ask nothing.
    with CaptureQueriesContext(connection) as captured:
        assert audit_api.actor_labels([entries["system"]]) == {
            entries["system"].id: "system"
        }
    assert _statements_of(captured) == []

    # --- actor_emails ----------------------------------------------------------
    # An entry whose type is `agent` and whose id is a staff member's: an
    # agent's id is never looked up as a staff member's, also where the
    # same person's own entry is on the page beside it.
    stray = _entry(company.id, "agent", ids["manager"], 9)
    page = [*entries.values(), stray]
    with CaptureQueriesContext(connection) as captured:
        addresses = audit_api.actor_emails(page)
    assert addresses == {
        entries["named"].id: emails["manager"],
        entries["unnamed"].id: emails["accountant"],
        entries["named again"].id: emails["manager"],
    }
    assert len(_statements_of(captured)) == 1
    assert '"staff_user"' in _statements_of(captured)[0]
    assert stray.id not in addresses
    assert audit_api.actor_emails([stray]) == {}
    # Five entries of five staff members: one statement.
    of_five_staff = [
        _entry(company.id, "staff", staff_id, 10 + index)
        for index, staff_id in enumerate(five)
    ]
    with CaptureQueriesContext(connection) as captured:
        five_addresses = audit_api.actor_emails(of_five_staff)
    assert five_addresses == {
        entry.id: emails[who]
        for entry, who in zip(of_five_staff, list(ids)[:5], strict=True)
    }
    assert len(_statements_of(captured)) == 1
    # Entries of no staff member ask nothing.
    with CaptureQueriesContext(connection) as captured:
        none = audit_api.actor_emails(
            [entries["agent"], entries["system"], entries["agent gone"], stray]
        )
        assert audit_api.actor_emails([]) == {}
    assert none == {}
    assert _statements_of(captured) == []

    # --- Read when it is asked ---------------------------------------------------
    # With another function in the rule's place, the labels are that
    # function's, and the addresses are as they were.
    monkeypatch.setattr(audit_api, "staff_label", lambda name, email: "somebody")
    assert set(audit_api.staff_labels(five).values()) == {"somebody"}
    replaced = audit_api.actor_labels(page)
    assert {key: replaced[entry.id] for key, entry in entries.items()} == {
        "named": "somebody",
        "unnamed": "somebody",
        "named again": "somebody",
        "agent": "Alder Agent",
        "second agent": "Label Agent",
        "system": "system",
        "staff gone": "staff",
        "agent gone": "agent",
    }
    assert audit_api.actor_emails(page) == addresses
    # And `actor_labels` reads its staff through `staff_labels`.
    monkeypatch.setattr(audit_api, "staff_labels", lambda staff_ids: {})
    through = audit_api.actor_labels([entries["named"], entries["agent"]])
    assert through == {entries["named"].id: "staff", entries["agent"].id: "Alder Agent"}

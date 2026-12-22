"""`save_reserve_plan`, and the reading that works the same plan out and
saves nothing (criteria 14, 18 to 21 and 24 of
docs/specs/f1-reserve-fund-planner.md)."""

from typing import Any
from uuid import UUID

import pytest

from actions.models import AutonomySetting, Proposal
from actions.registry import CONTROL_COMMANDS, registered_commands
from actions.tests.world import ROLES, World, post_command, table_rows
from conftest import ApiClient, TwoCompanies, executed, run_command
from documents.tests.support import record, section
from ledger.tests.books import new_association, run_sql
from ledger.tests.budgeting import adopt, equal_months
from reserves.models import ReservePlan
from reserves.projection import work_out as arithmetic
from reserves.tests.support import (
    OPTIONS,
    SAVE,
    as_text,
    closed_books,
    component,
    february,
    homes,
    in_key_order,
    nowhere,
    plan_rows,
    plans_url,
    read_plan,
    read_start,
    save,
    save_payload,
    sourced,
    work_out,
    work_out_body,
    work_out_url,
)
from tenancy.context import set_company

pytestmark = pytest.mark.django_db


# --- Who may --------------------------------------------------------------------------


def test_who_saves_a_plan_and_who_reads_one(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a plan is saved by an admin, a manager or an accountant and
    read by all of the staff (criterion 18);
    fails_when=a read-only member saves one, another role is refused, or any
    role is refused a reading;
    no_claim=the portals, whose people have no staff session.
    """
    books, _ = closed_books(world)
    payload = save_payload(books.association_id)
    for role in ROLES:
        response = post_command(clients[role], SAVE, payload)
        if role == "read_only":
            assert response.status_code == 403
            assert response.json()["outcome"] == "denied_permission"
        else:
            assert response.status_code == 200, response.content
    set_company(world.company.id)
    saved = list(ReservePlan.objects.order_by("version"))
    assert [(plan.version, plan.made_by_type, plan.made_by_id) for plan in saved] == [
        (number, "staff", world.staff_ids[role])
        for number, role in enumerate(ROLES[:3], start=1)
    ]
    for role in ROLES:
        client = clients[role]
        read_start(client, books.association_id)
        work_out(client, books.association_id)
        assert client.get(plans_url(books.association_id)).status_code == 200
        read_plan(client, saved[0].id)
    signed_out = ApiClient()
    for url in (plans_url(books.association_id), f"/api/reserve-plans/{saved[0].id}"):
        assert signed_out.get(url).status_code == 401


def test_an_agent_may_only_propose(world: World) -> None:
    """protects=what goes before a board is a person's (criterion 18);
    fails_when=an agent's call saves a plan at any level, or `auto` can be
    set for the command;
    no_claim=no agent of the product proposes one yet.
    """
    command = registered_commands()[SAVE]
    assert command.agent_may_execute is False and command.moves_money is False
    assert SAVE not in CONTROL_COMMANDS
    books, _ = closed_books(world)
    payload = save_payload(books.association_id)
    assert run_command(SAVE, payload, world.agent).outcome == "proposed"
    refused = run_command(
        "set_autonomy_level", {"command_name": SAVE, "level": "auto"}, world.admin
    )
    assert (refused.outcome, refused.error_code, refused.detail) == (
        "rejected_invalid",
        "validation_error",
        "payload: level_not_allowed",
    )
    # A row that says `auto`, written around the command, carries nothing out.
    executed(
        "set_autonomy_level", {"command_name": SAVE, "level": "suggest"}, world.admin
    )
    AutonomySetting.objects.filter(command_name=SAVE).update(level="auto")
    proposed = run_command(SAVE, payload, world.agent)
    assert proposed.outcome == "proposed" and proposed.result is not None
    assert plan_rows() == []
    # A person who approves it saves it, under that person's name.
    proposal = Proposal.objects.get(pk=proposed.result["proposal_id"])
    executed(
        "approve_proposal",
        {"proposal_id": str(proposal.id)},
        world.actors["manager"],
    )
    plan = ReservePlan.objects.get()
    assert (plan.made_by_type, plan.made_by_id) == (
        "staff",
        world.staff_ids["manager"],
    )


# --- What is saved -----------------------------------------------------------------------


def test_the_reading_and_the_command_give_one_plan(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=what a person looked at is what is saved, and what is saved
    can be worked out again (criterion 20);
    fails_when=the plan saved differs from the one read before it, though a
    later month was posted to and closed and a budget adopted between them,
    or a home added between them changes more than the homes and their
    parts, or the stored inputs and start do not give the stored plan
    again, byte for byte;
    no_claim=a change of the arithmetic, which needs a new content_version.
    """
    books, unit_ids = closed_books(world)
    client = clients["manager"]
    typed: dict[str, Any] = {
        **OPTIONS,
        "components": [
            component(),
            component("Paint", 90_000, 2026, every_years=3),
            component("Gate", 40_000, 2040),
        ],
    }
    read = work_out(client, books.association_id, **typed)["plan"]
    assert read["inputs"] == {
        name: value
        for name, value in work_out_body(**typed).items()
        if name != "period"
    }
    set_company(world.company.id)
    february(world, books, unit_ids)
    adopt(world.admin, books, "2025-01", reserve_assessment_revenue=equal_months(9_000))
    plan = save(world.admin, books.association_id, **typed)
    assert (plan.version, plan.name, plan.content_version) == (1, "A made-up plan", 1)
    assert plan.period_id == books.periods["2025-01"].id
    assert as_text(read_plan(client, plan.id)["plan"]) == as_text(read)
    set_company(world.company.id)

    # Only a home added between the two can change it.
    homes(books.association_id, 1)
    later = save(world.admin, books.association_id, **typed)
    assert later.version == 2
    start = later.content["start"]
    assert (start["homes"], start["bills"]) == (3, None)
    assert {**start, "homes": 2, "bills": plan.content["start"]["bills"]} == (
        plan.content["start"]
    )
    assert later.content["as_it_is"] == plan.content["as_it_is"]
    assert later.content["wait"] == plan.content["wait"]

    # Without an option too, and with a rate of nothing.
    save(
        world.admin,
        books.association_id,
        floor_cents=None,
        interest_bps=0,
        contribution_change_bps=0,
        cost_change_bps=0,
    )
    for stored in ReservePlan.objects.all():
        content = stored.content
        again = arithmetic(content["inputs"], content["start"])
        assert in_key_order(again) == in_key_order(content)
    assert ReservePlan.objects.count() == 3


def _counts() -> dict[str, int]:
    """The rows of every table the application can read."""
    return {
        table: int(run_sql(f'SELECT count(*) FROM "{table}"')[0][0])
        for (table,) in run_sql(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
            "AND has_table_privilege("
            "format('%%I.%%I', table_schema, table_name), 'SELECT') "
            "ORDER BY table_name"
        )
    }


def test_working_a_plan_out_changes_no_row(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the POST that is a reading writes nothing (criterion 21);
    fails_when=it adds a row to any table, changes one of a company's, or
    adds an audit entry, whether it answers or refuses;
    no_claim=what the session keeps of a person's last request is not
    looked at but for its count of rows.
    """
    books, _ = closed_books(world)
    client = clients["accountant"]
    client.csrf_token()
    set_company(world.company.id)
    counts, rows = _counts(), table_rows()
    assert "audit_entry" in rows and "django_session" in counts
    work_out(client, books.association_id, **OPTIONS)
    url = work_out_url(books.association_id)
    for body, status in (
        (work_out_body(last_year=2026), 422),
        (work_out_body(interest_bps=None), 422),
        (work_out_body(components=[sourced(nowhere())]), 404),
    ):
        assert client.post(url, body).status_code == status
    set_company(world.company.id)
    assert _counts() == counts and table_rows() == rows


# --- What is refused ---------------------------------------------------------------------


def _alike(
    world: World,
    client: ApiClient,
    association_id: UUID,
    code: str,
    about: str | None,
    **changes: Any,
) -> None:
    """The command and the reading both refuse this with that code."""
    outcome = run_command(SAVE, save_payload(association_id, **changes), world.admin)
    assert (outcome.outcome, outcome.error_code) == ("rejected_invalid", code), changes
    response = client.post(work_out_url(association_id), work_out_body(**changes))
    assert (response.status_code, response.json()) == (
        422,
        {"detail": code, "about": about},
    ), changes
    set_company(world.company.id)


def _special(**changes: Any) -> dict[str, Any]:
    return {**OPTIONS["special_assessment"], **changes}


def test_each_refusal_by_the_command_and_by_the_reading(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a plan that cannot be right is refused the same way before
    and at saving (criteria 14 and 19);
    fails_when=a case of the spec's table is given another code, or another
    code by one of the two, names another part of the form, or leaves a
    plan;
    no_claim=the edge of each rule of the numbers is in test_projection.py.
    """
    books, _ = closed_books(world)
    own = books.association_id
    client = clients["manager"]
    _alike(world, client, new_association(world.admin), "not_set_up", None)
    for period, code in (("2024-12", "no_period"), ("2025-02", "period_open")):
        _alike(world, client, own, code, None, period=period)
    numbers: list[tuple[str, str | None, dict[str, Any]]] = [
        ("year_out_of_range", None, {"last_year": 2028}),
        ("year_out_of_range", None, {"last_year": 2055}),
        ("contribution_below_billed", None, {"contribution_yearly_cents": 11_999}),
        (
            "component_before_start",
            "components.1",
            {"components": [component(), component("Gate", due_year=2024)]},
        ),
        (
            "cost_year_out_of_range",
            "components.0",
            {"components": [component(cost_year=2026)]},
        ),
        ("question_out_of_range", None, {"question": 1}),
        (
            "question_out_of_range",
            "components.0",
            {"components": [component(due_year=2033)]},
        ),
        (
            "option_year_out_of_range",
            "raise_dues",
            {"raise_dues": {"from_year": 2025, "yearly_cents": 1}},
        ),
        (
            "option_year_out_of_range",
            "special_assessment",
            {"special_assessment": _special(year=2033)},
        ),
        ("wait_out_of_range", "wait", {"wait": {"until_year": 2028, "added_cents": 0}}),
    ]
    for code, about, changes in numbers:
        _alike(world, client, own, code, about, **changes)

    study = record(
        world.admin,
        own,
        kind="reserve_study",
        sections=[section("1"), section("2"), section("3")],
    )
    record(world.admin, own, kind="amendment", amends=study, sections=[section("3")])
    elsewhere = world.company.document_id
    replaced = sourced(study, "3")
    unknown = sourced(study, "9", name="Gate")
    sources: list[tuple[str, str, dict[str, Any]]] = [
        ("unknown_source", "components.0", {"components": [sourced(study, "9")]}),
        ("unknown_source", "components.0", {"components": [sourced(elsewhere, "1")]}),
        (
            "unknown_source",
            "special_assessment",
            {
                "special_assessment": _special(
                    document_id=str(study), section_number="9"
                )
            },
        ),
        ("replaced_source", "components.0", {"components": [replaced]}),
        # One that is unknown is told before one that was replaced.
        ("unknown_source", "components.1", {"components": [replaced, unknown]}),
        (
            "replaced_source",
            "special_assessment",
            {
                "special_assessment": _special(
                    document_id=str(study), section_number="3"
                )
            },
        ),
    ]
    for code, about, changes in sources:
        _alike(world, client, own, code, about, **changes)

    # Forty things of the largest cost, each done again every year.
    _alike(
        world,
        client,
        own,
        "figure_too_large",
        None,
        last_year=2054,
        cost_change_bps=2_000,
        components=[
            component(f"Thing {number}", 10**12, 2025, every_years=1)
            for number in range(40)
        ],
    )
    assert plan_rows() == []
    # And the same payload with nothing wrong is saved.
    save(world.admin, own, components=[sourced(study, "2")])


LEFT_OUT = object()


@pytest.mark.parametrize(
    "changes",
    [
        *(
            {name: LEFT_OUT}
            for name in (
                "last_year",
                "floor_cents",
                "contribution_yearly_cents",
                "contribution_change_bps",
                "interest_bps",
                "cost_change_bps",
                "components",
                "question",
                "raise_dues",
                "special_assessment",
                "wait",
            )
        ),
        *(
            {name: value}
            for name in ("contribution_change_bps", "interest_bps", "cost_change_bps")
            for value in (None, -1, 2_001, 1.5, "150")
        ),
        {"last_year": 1999},
        {"last_year": 2151},
        {"floor_cents": -1},
        {"contribution_yearly_cents": 10**12 + 1},
        {"question": True},
        {"components": []},
        {"components": [component(f"Thing {number}") for number in range(41)]},
        {"components": [component("Roof"), component("ROOF")]},
        {"components": [component("")]},
        {"components": [component("x" * 81)]},
        {"components": [component(cost_cents=0)]},
        {"components": [component(every_years=0)]},
        {"components": [component(every_years=51)]},
        {"components": [component(section_number="2", source_gives_cost_year=True)]},
        # A source with neither choice, and either choice with no source.
        {"components": [sourced(nowhere(), source_gives_cost_year=None)]},
        {"components": [component(source_gives_cost_year=True)]},
        {"components": [component(source_gives_cost_year=False)]},
        {"special_assessment": _special(section_number="2")},
        {"wait": {"until_year": 2030}},
        {"start": {}},
    ],
    ids=lambda changes: next(iter(changes)),
)
def test_a_body_that_breaks_a_rule_is_422(
    world: World, clients: dict[str, ApiClient], changes: dict[str, Any]
) -> None:
    """protects=no rate is taken for granted, and a cost with a source says
    whether the source gives its year (criteria 19 and 33);
    fails_when=a field that is missing, out of range or of another kind is
    taken by the command or by the reading, or either takes a figure of the
    fund from its caller;
    no_claim=the words beside each field are the page's.
    """
    association_id = world.company.association_ids[1]

    def sent(body: dict[str, Any]) -> dict[str, Any]:
        return {name: value for name, value in body.items() if value is not LEFT_OUT}

    response = clients["admin"].post(
        work_out_url(association_id), sent(work_out_body(**changes))
    )
    assert response.status_code == 422, response.content
    assert isinstance(response.json()["detail"], list)
    set_company(world.company.id)
    outcome = run_command(
        SAVE, sent(save_payload(association_id, **changes)), world.admin
    )
    assert (outcome.outcome, outcome.error_code) == (
        "rejected_invalid",
        "validation_error",
    )
    assert plan_rows() == []


def test_the_name_is_the_commands_alone(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a plan is worked out without a name and saved with one
    (criterion 19);
    fails_when=the reading takes a name or an association, or the command
    takes a call without a name, or with one that is empty or too long;
    no_claim=two plans may have one name.
    """
    association_id = world.company.association_ids[1]
    url = work_out_url(association_id)
    for extra in ({"name": "A plan"}, {"association_id": str(association_id)}):
        response = clients["admin"].post(url, {**work_out_body(), **extra})
        assert response.status_code == 422, extra
    set_company(world.company.id)
    payload = save_payload(association_id)
    del payload["name"]
    for wrong in (payload, *({**payload, "name": n} for n in ("", "  ", "x" * 101))):
        outcome = run_command(SAVE, wrong, world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "validation_error",
        )
    save(world.admin, association_id, name="x" * 100)


def test_what_is_another_companys_is_not_found(
    world: World, two_companies: TwoCompanies, clients: dict[str, ApiClient]
) -> None:
    """protects=no answer tells that another company's row exists
    (criterion 24);
    fails_when=another company's association or document gives any other
    answer than one that does not exist;
    no_claim=the plans' own reading is in test_readings.py.
    """
    b = two_companies.b
    own = world.company.association_ids[1]
    client = clients["admin"]
    for association_id in (b.association_ids[1], nowhere()):
        outcome = run_command(SAVE, save_payload(association_id), world.admin)
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "not_found",
        )
        response = client.post(work_out_url(association_id), work_out_body())
        assert (response.status_code, response.json()) == (404, {"detail": "not_found"})
        set_company(world.company.id)
    for document_id in (b.document_id, nowhere()):
        for changes in (
            {"components": [sourced(document_id, "1")]},
            {
                "special_assessment": _special(
                    document_id=str(document_id), section_number="1"
                )
            },
        ):
            outcome = run_command(SAVE, save_payload(own, **changes), world.admin)
            assert (outcome.outcome, outcome.error_code) == (
                "rejected_invalid",
                "not_found",
            )
            response = client.post(work_out_url(own), work_out_body(**changes))
            assert (response.status_code, response.json()) == (
                404,
                {"detail": "not_found"},
            )
            set_company(world.company.id)
    assert plan_rows() == []

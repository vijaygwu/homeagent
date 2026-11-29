"""The close desk's endpoint (CD-7): every field, for a month in each
readiness and with no open month; a preparation's state in each row of its
table; who reads it; and that reading writes nothing."""

import dataclasses
import datetime
from typing import Any
from uuid import UUID

import pytest

from actions.tests.world import ROLES, World, table_rows
from agents import close_api
from agents.close_sheet import After, close_sheet, close_steps
from agents.tests.close_support import (
    AFTER_JANUARY,
    JANUARY,
    LAST_OF_JANUARY,
    OPERATING_CLOSING,
    OPERATING_OPENING,
    RESERVE_CLOSING,
    RESERVE_OPENING,
    SEVEN,
    Desk,
    approve_steps,
    build_desk,
    preparations,
    proposals_of,
    reject_pending,
)
from conftest import ApiClient, TwoCompanies, executed
from ledger.tests.banking import match_statement, reconcile, record_item
from ledger.tests.books import new_association, new_books
from ledger.tests.closing import close
from ledger.tests.documents import pay
from ledger.tests.payments import new_bill
from tenancy.context import set_company

PERIOD = {"label": JANUARY, "first_day": "2025-01-01", "last_day": "2025-01-31"}
FEBRUARY = {"label": "2025-02", "first_day": "2025-02-01", "last_day": "2025-02-28"}
HOLD = [
    {
        "code": "earlier_period_open",
        "holds": True,
        "detail": None,
        "bank_account": None,
    },
    {"code": "prior_year_open", "holds": True, "detail": None, "bank_account": None},
    {"code": "not_tied", "holds": True, "detail": None, "bank_account": None},
]
NO_LINES = {"matched": 0, "by_rule": 0, "to_record": 0, "unplaced": 0}


def _path(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/close-desk"


def _read(world: World, association_id: UUID, role: str = "admin") -> dict[str, Any]:
    """The desk of an association, as a member with that role reads it.
    The company is set again afterwards."""
    response = world.client(role).get(_path(association_id))
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"association", "month", "preparations"}
    set_company(world.company.id)
    return body


def _states(world: World, desk: Desk) -> list[tuple[int, str, list[str]]]:
    """Each preparation of a desk as the endpoint gives it: its number, its
    state and the status of each step."""
    return [
        (one["number"], one["state"], [step["status"] for step in one["steps"]])
        for one in _read(world, desk.association_id)["preparations"]
    ]


def _not_reconciled(desk: Desk, holds: bool = False) -> list[dict[str, Any]]:
    return [
        {
            "code": "not_reconciled",
            "holds": holds,
            "detail": name,
            "bank_account": {"id": str(account_id), "name": name},
        }
        for account_id, name in (
            (desk.operating_account, "Operating account"),
            (desk.reserve_account, "Reserve account"),
        )
    ]


# --- Every field -----------------------------------------------------------------


@pytest.mark.django_db
def test_the_desk_of_a_month_that_is_prepared(world: World) -> None:
    """protects=a person sees the month that is next to close, what its
    close checks, what the bank's lines come to and the figures the
    prepared steps will leave, and each prepared step with where its
    proposal stands;
    fails_when=a field is missing or wrong, the conditions or the steps are
    in another order, or a figure is not the one the steps will store;
    no_claim=the desk's books, with every amount written out here.
    """
    desk = build_desk(world)
    desk.prepare()
    (preparation,) = preparations(desk.association_id)
    proposals = proposals_of(preparation)
    body = _read(world, desk.association_id)

    name = desk.books.accounts["operating_cash"].association.name
    assert body["association"] == {"id": str(desk.association_id), "name": name}
    operating = {"id": str(desk.operating_account), "name": "Operating account"}
    reserve = {"id": str(desk.reserve_account), "name": "Reserve account"}
    assert body["month"] == {
        "period": PERIOD,
        "readiness": "ready",
        "entries": 9,
        "conditions": [*HOLD, *_not_reconciled(desk)],
        "accounts": [
            {
                "bank_account": operating,
                "statement": {
                    "opening_balance_cents": OPERATING_OPENING,
                    "closing_balance_cents": OPERATING_CLOSING,
                    "line_count": 4,
                },
                "lines": {"matched": 0, "by_rule": 3, "to_record": 1, "unplaced": 0},
                "to_record": [
                    {
                        "line_no": 4,
                        "posted_date": "2025-01-31",
                        "kind": "fee",
                        "direction": "out",
                        "amount_cents": 1_500,
                        "reference": "FEE-2025-01",
                        "description": "fee FEE-2025-01",
                        "matched": False,
                    }
                ],
                "unplaced": [],
                "after": {
                    "ledger_balance_cents": 119_000,
                    "deposits_in_transit_cents": 20_000,
                    "outstanding_payments_cents": 7_000,
                    "difference_cents": 0,
                },
            },
            {
                "bank_account": reserve,
                "statement": {
                    "opening_balance_cents": RESERVE_OPENING,
                    "closing_balance_cents": RESERVE_CLOSING,
                    "line_count": 2,
                },
                "lines": {"matched": 0, "by_rule": 1, "to_record": 1, "unplaced": 0},
                "to_record": [
                    {
                        "line_no": 2,
                        "posted_date": "2025-01-31",
                        "kind": "interest",
                        "direction": "in",
                        "amount_cents": 300,
                        "reference": "INT-2025-01",
                        "description": "interest INT-2025-01",
                        "matched": False,
                    }
                ],
                "unplaced": [],
                "after": {
                    "ledger_balance_cents": 60_300,
                    "deposits_in_transit_cents": 0,
                    "outstanding_payments_cents": 0,
                    "difference_cents": 0,
                },
            },
        ],
    }

    (shown,) = body["preparations"]
    assert set(shown) == {
        "id",
        "number",
        "period",
        "outcome",
        "reason",
        "prepared_at",
        "state",
        "steps",
    }
    prepared_at = shown.pop("prepared_at")
    assert datetime.datetime.fromisoformat(prepared_at).utcoffset() == (
        datetime.timedelta(0)
    )
    fee = {"line_no": 4, "kind": "fee", "amount_cents": 1_500}
    interest = {"line_no": 2, "kind": "interest", "amount_cents": 300}
    accounts_and_lines = [
        (operating, None),
        (operating, fee),
        (operating, None),
        (reserve, None),
        (reserve, interest),
        (reserve, None),
        (None, None),
    ]
    assert shown == {
        "id": str(preparation.id),
        "number": 1,
        "period": PERIOD,
        "outcome": "prepared",
        "reason": None,
        "state": "waiting",
        "steps": [
            {
                "number": number,
                "command": command,
                "proposal_id": str(proposal.id),
                "status": "pending",
                "bank_account": account,
                "line": line,
            }
            for number, (command, proposal, (account, line)) in enumerate(
                zip(SEVEN, proposals, accounts_and_lines, strict=True), start=1
            )
        ],
    }


@pytest.mark.django_db
def test_the_month_in_each_readiness(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the desk says of every month why it waits or what a person
    must look at, with the statements, the lines and the conditions that
    go with it;
    fails_when=a month in one of the seven kinds of readiness, or an
    association with no open month, is given another, or its fields are
    not the month's;
    no_claim=`not_ended` is read with the day handed to the endpoint in
    place of the database's, and `out_of_balance` from a sheet whose
    figures the test moved: clean books cannot be brought to it.
    """
    admin = world.admin

    def month(association_id: UUID) -> Any:
        return _read(world, association_id)["month"]

    # Not ended: the month's last day is the day the endpoint reads.
    desk = build_desk(world)
    with monkeypatch.context() as patch:
        patch.setattr(close_api, "database_date", lambda: LAST_OF_JANUARY)
        early = month(desk.association_id)
    assert (early["readiness"], early["period"]) == ("not_ended", PERIOD)
    assert month(desk.association_id)["readiness"] == "ready"

    # No statement: no figures and no line.
    waiting = build_desk(world, statements=False)
    found = month(waiting.association_id)
    assert found["readiness"] == "no_statement"
    assert found["conditions"] == [*HOLD, *_not_reconciled(waiting)]
    assert [
        (account["statement"], account["after"], account["lines"])
        for account in found["accounts"]
    ] == [(None, None, NO_LINES)] * 2
    assert [account["bank_account"]["name"] for account in found["accounts"]] == [
        "Operating account",
        "Reserve account",
    ]

    # The year before is open: the first month of a fiscal year from
    # February, with no bank account.
    association_id = UUID(
        executed(
            "create_association",
            {
                "name": f"Desk From February {world.number()}",
                "kind": "hoa",
                "state": "TX",
                "fiscal_year_start_month": 2,
            },
            admin,
        )["association_id"]
    )
    executed(
        "set_up_ledger",
        {
            "association_id": str(association_id),
            "first_period": JANUARY,
            "opening_operating_cash_cents": 0,
            "opening_reserve_cash_cents": 0,
        },
        admin,
    )
    close(admin, association_id, JANUARY)
    found = month(association_id)
    assert (found["readiness"], found["period"], found["entries"]) == (
        "prior_year_open",
        FEBRUARY,
        0,
    )
    assert found["conditions"] == [
        HOLD[0],
        {**HOLD[1], "holds": False},
        HOLD[2],
    ]
    assert found["accounts"] == []

    # The books do not tie: a reconciliation that went stale.
    stale = build_desk(world)
    match_statement(admin, stale.operating_statement)
    record_item(admin, stale.line(stale.operating_statement, 4))
    reconcile(admin, stale.operating_statement)
    pay(admin, stale.unit_id, "2025-01-25", 1_000)
    found = month(stale.association_id)
    assert found["readiness"] == "not_tied"
    not_tied = found["conditions"][2]
    assert (not_tied["code"], not_tied["holds"]) == ("not_tied", False)
    assert not_tied["detail"].startswith("bank account Operating account, 2025-01: ")
    assert "no longer agrees with the books" in not_tied["detail"]
    assert len(not_tied["detail"]) <= 200
    # The operating account's own condition holds: it has a reconciliation.
    assert [condition["holds"] for condition in found["conditions"][3:]] == [
        True,
        False,
    ]
    assert found["accounts"][0]["lines"] == {**NO_LINES, "matched": 4}

    # A line no rule places.
    odd = build_desk(world, operating_extra=[("2025-01-28", "check", 900, "9999")])
    found = month(odd.association_id)
    assert found["readiness"] == "unplaced_line"
    assert found["accounts"][0]["lines"] == {
        "matched": 0,
        "by_rule": 3,
        "to_record": 1,
        "unplaced": 1,
    }
    assert found["accounts"][0]["unplaced"] == [
        {
            "line_no": 5,
            "posted_date": "2025-01-28",
            "kind": "check",
            "direction": "out",
            "amount_cents": 900,
            "reference": "9999",
            "description": "check 9999",
            "matched": False,
        }
    ]
    assert found["accounts"][1]["unplaced"] == []
    # The bank would be 9.00 short of the books: the line is not in them.
    assert found["accounts"][0]["after"]["difference_cents"] == -900

    # The bank and the books would not agree: a sheet whose figures the
    # test moved by 25 cents.
    real = close_sheet(desk.association_id, AFTER_JANUARY)
    first = real.accounts[0]
    assert first.after is not None
    moved = dataclasses.replace(
        first,
        after=After(
            first.after.statement_closing_cents,
            first.after.ledger_balance_cents + 25,
            first.after.deposits_in_transit_cents,
            first.after.outstanding_payments_cents,
        ),
    )
    off = dataclasses.replace(
        real, accounts=(moved, real.accounts[1]), readiness="out_of_balance"
    )
    with monkeypatch.context() as patch:
        patch.setattr(close_api, "close_sheet", lambda *args: off)
        found = month(desk.association_id)
    assert found["readiness"] == "out_of_balance"
    assert found["accounts"][0]["after"] == {
        "ledger_balance_cents": 119_025,
        "deposits_in_transit_cents": 20_000,
        "outstanding_payments_cents": 7_000,
        "difference_cents": -25,
    }

    # No open month: every month of the ledger is closed.
    books = new_books(admin)
    for number in range(1, 13):
        close(admin, books.association_id, f"2025-{number:02d}")
    body = _read(world, books.association_id)
    assert (body["month"], body["preparations"]) == (None, [])


# --- The state of a preparation --------------------------------------------------


@pytest.mark.django_db
def test_the_state_of_a_preparation(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=a card on the desk says what its preparation has come to,
    and offers an approval only while what is left of it is what the
    runner would prepare now;
    fails_when=a row of the state's table gives another answer: a
    preparation is `waiting` after the month closed another way, while the
    month is not ready, after the books changed, or after a person did one
    of its steps by hand; or it is not `waiting` after its first three
    steps were approved; or a rejected step with others pending is not
    `not_used`;
    no_claim=the day the endpoint reads is handed to it for the month
    that is "not ready".
    """
    admin, accountant = world.admin, world.actors["accountant"]

    # Needs a person.
    odd = build_desk(world, operating_extra=[("2025-01-28", "check", 900, "9999")])
    odd.prepare()
    (shown,) = _read(world, odd.association_id)["preparations"]
    assert (shown["state"], shown["outcome"], shown["reason"], shown["steps"]) == (
        "needs_person",
        "needs_person",
        "unplaced_line",
        [],
    )

    # Waiting, and still waiting after the first three steps are approved.
    desk = build_desk(world)
    desk.prepare()
    (preparation,) = preparations(desk.association_id)
    assert _states(world, desk) == [(1, "waiting", ["pending"] * 7)]
    approve_steps(accountant, preparation, 3)
    assert _states(world, desk) == [(1, "waiting", ["approved"] * 3 + ["pending"] * 4)]
    # Changed, since the month is not ready: it has not ended, by the day
    # the endpoint is handed. Nothing else of it moved.
    with monkeypatch.context() as patch:
        patch.setattr(close_api, "database_date", lambda: LAST_OF_JANUARY)
        assert _states(world, desk)[0][1] == "changed"
    # Closed, once every step is approved; the desk's month is then the
    # next one, which waits for its statements.
    approve_steps(accountant, preparation, 4)
    assert _states(world, desk) == [(1, "closed", ["approved"] * 7)]
    body = _read(world, desk.association_id)
    assert (body["month"]["period"], body["month"]["readiness"]) == (
        FEBRUARY,
        "no_statement",
    )

    # Not used, with steps still pending: one step is rejected.
    unused = build_desk(world)
    unused.prepare()
    (kept,) = preparations(unused.association_id)
    executed(
        "reject_proposal",
        {"proposal_id": str(proposals_of(kept)[6].id), "reason": "not yet"},
        world.actors["manager"],
    )
    assert _states(world, unused) == [(1, "not_used", ["pending"] * 6 + ["rejected"])]
    # And with every step rejected; the month prepared again waits beside
    # it, the newest first.
    reject_pending(admin, kept)
    unused.prepare()
    assert _states(world, unused) == [
        (2, "waiting", ["pending"] * 7),
        (1, "not_used", ["rejected"] * 7),
    ]

    # Changed, by the hash: a bill is recorded in the month. The month is
    # still ready and its steps are the same.
    by_hash = build_desk(world)
    by_hash.prepare()
    new_bill(admin, by_hash.books, world.company.vendor_id, 2_000, "2025-01-28")
    assert _read(world, by_hash.association_id)["month"]["readiness"] == "ready"
    assert _states(world, by_hash) == [(1, "changed", ["pending"] * 7)]

    # Changed, by the steps: a person records the fee by hand. The hash is
    # the stored one and the month is ready.
    by_steps = build_desk(world)
    by_steps.prepare()
    (stored,) = preparations(by_steps.association_id)
    record_item(admin, by_steps.line(by_steps.operating_statement, 4))
    assert by_steps.sheet().figures_sha256 == stored.figures_sha256
    assert by_steps.sheet().readiness == "ready"
    assert _states(world, by_steps) == [(1, "changed", ["pending"] * 7)]

    # Changed, since the month is no longer the earliest open one: it was
    # closed by the commands themselves, and no step was approved.
    closed = build_desk(world)
    closed.prepare()
    for statement_id, item in (
        (closed.operating_statement, 4),
        (closed.reserve_statement, 2),
    ):
        match_statement(accountant, statement_id)
        record_item(accountant, closed.line(statement_id, item))
        reconcile(accountant, statement_id)
    close(accountant, closed.association_id, JANUARY)
    assert _states(world, closed) == [(1, "changed", ["pending"] * 7)]


# --- Who reads it, and that it reads --------------------------------------------


@pytest.mark.django_db
def test_who_reads_the_desk(world: World, two_companies: TwoCompanies) -> None:
    """protects=the desk is read by the staff of the company and by nobody
    else, and reading writes nothing;
    fails_when=a request with no session is answered, another company's
    association or one with no ledger is, a role is turned away, or a read
    writes a row or an audit entry;
    no_claim=an owner's session is covered by the test that takes the
    staff endpoints from the exported schema.
    """
    desk = build_desk(world)
    desk.prepare()
    path = _path(desk.association_id)

    assert ApiClient().get(path).status_code == 401
    # Every role reads it, a read-only member included, and gets the same.
    answers = []
    for role in ROLES:
        response = world.client(role).get(path)
        assert response.status_code == 200, role
        answers.append(response.json())
    assert all(answer == answers[0] for answer in answers)
    assert answers[0]["preparations"][0]["state"] == "waiting"

    # 404 for another company's association, for one with no ledger, and
    # for an unknown one.
    set_company(world.company.id)
    no_ledger = new_association(world.admin)
    client = world.client("admin")
    for association_id in (
        two_companies.b.association_ids[1],
        no_ledger,
        "01960000-0000-7000-8000-00000000cafe",
    ):
        response = client.get(f"/api/associations/{association_id}/close-desk")
        assert response.status_code == 404, association_id
        assert response.json() == {"detail": "not found"}
    # The fixture's own preparation, for its second association, whose
    # February waits for a statement.
    fixture = client.get(_path(world.company.association_ids[1])).json()
    assert fixture["association"]["name"] == "Alder Association 2"
    assert fixture["month"]["period"] == FEBRUARY
    assert fixture["month"]["readiness"] == "no_statement"
    assert [
        (one["number"], one["outcome"], one["reason"], one["state"], one["steps"])
        for one in fixture["preparations"]
    ] == [(1, "needs_person", "not_tied", "needs_person", [])]

    # Reading writes nothing: no row and no audit entry, also while a
    # waiting preparation's sheet and steps are worked out again.
    set_company(world.company.id)
    before = table_rows()
    assert client.get(path).status_code == 200
    set_company(world.company.id)
    assert table_rows() == before


@pytest.mark.django_db
def test_a_figure_a_browser_cannot_read_is_not_sent(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the desk never shows an amount a browser has rounded: as
    the bank's endpoint, it sends no figure above what a browser reads
    exactly;
    fails_when=a figure of the month above 9,007,199,254,740,991 is sent,
    or the answer is anything but 500 with the one line;
    no_claim=the figure is put into a sheet by the test: no books of the
    made-up company come near it.
    """
    desk = build_desk(world)
    real = close_sheet(desk.association_id, AFTER_JANUARY)
    first = real.accounts[0]
    huge = dataclasses.replace(first, after=After(OPERATING_CLOSING, 2**53, 0, 0))
    monkeypatch.setattr(
        close_api,
        "close_sheet",
        lambda *args: dataclasses.replace(real, accounts=(huge, real.accounts[1])),
    )
    response = world.client().get(_path(desk.association_id))
    assert response.status_code == 500
    assert response.json() == {"detail": "figure too large"}


@pytest.mark.django_db
def test_each_cause_of_out_of_date_alone(world: World) -> None:
    """protects=a card is out of date for each of the four causes the rule
    names, also when the other three do not hold;
    fails_when=`preparation_state` gives `waiting` for a month that is not
    the sheet's, for a sheet that is not ready, for another hash, or for
    other pending steps, each with everything else as it was prepared;
    no_claim=the rule is called with a sheet the test changed in one
    place; a sheet that is not ready gives no step, so that cause is never
    alone in the product, and is held here with the steps differing too.
    """
    desk = build_desk(world)
    desk.prepare()
    (preparation,) = preparations(desk.association_id)
    sheet = desk.sheet()
    steps = [
        (proposal.command_name, proposal.payload, proposal.status)
        for proposal in proposals_of(preparation)
    ]

    def state(**changed: Any) -> str:
        given: dict[str, Any] = {
            "period_id": preparation.period_id,
            "figures_sha256": preparation.figures_sha256,
            "steps": steps,
            "sheet": sheet,
            **changed,
        }
        return close_api.preparation_state("prepared", **given)

    assert state() == "waiting"

    # The month is no longer the sheet's: January of another association
    # has the same name, so the hash and the steps are as they were.
    january_elsewhere = build_desk(world).period()
    assert january_elsewhere.id != preparation.period_id
    moved = dataclasses.replace(sheet, period=january_elsewhere)
    assert moved.figures_sha256 == preparation.figures_sha256
    assert close_steps(moved) == close_steps(sheet)
    assert state(sheet=moved) == "changed"
    assert state(sheet=dataclasses.replace(sheet, period=None)) == "changed"

    # The sheet is not ready, with the hash as it was.
    not_ready = dataclasses.replace(sheet, readiness="not_ended")
    assert not_ready.figures_sha256 == preparation.figures_sha256
    assert state(sheet=not_ready) == "changed"

    # Another hash, with the month ready and the steps as they were.
    assert state(figures_sha256="0" * 64) == "changed"

    # Other pending steps, with the hash as it was: one step fewer, one
    # with another payload, and two in the other order.
    assert state(steps=steps[1:]) == "changed"
    other_line = (steps[1][0], {"bank_line_id": str(UUID(int=9))}, "pending")
    assert state(steps=[steps[0], other_line, *steps[2:]]) == "changed"
    assert state(steps=[steps[1], steps[0], *steps[2:]]) == "changed"
    # A step that is approved is not among those compared.
    approved = [(steps[0][0], steps[0][1], "approved"), *steps[1:]]
    assert state(steps=approved) == "changed"

    # The three states that come before: a month that needs a person,
    # every step approved, and a step rejected, whatever the sheet says.
    assert (
        close_api.preparation_state(
            "needs_person", preparation.period_id, None, [], moved
        )
        == "needs_person"
    )
    closed = [(command, payload, "approved") for command, payload, _ in steps]
    assert state(steps=closed, sheet=moved) == "closed"
    rejected = [*steps[:-1], (steps[-1][0], steps[-1][1], "rejected")]
    assert state(steps=rejected, sheet=moved) == "not_used"

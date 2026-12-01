"""What the demo shows of its three agents (C1-13 of
docs/specs/c1-agents-in-view-and-small-repairs.md): its six runs on the
Agents page, and where the work of its two associations leads a person for
each proposal that waits.

The demo is loaded by its own steps, with real commands, on the world of
seed 1 at the small scale, as server/agents/tests/test_report_demo.py loads
it: `DEMO_STEPS` of the command's module is put in place with `--scale
small` in its first step. Nothing is stubbed, and the two endpoints are
asked over HTTP, signed in as the world's admin. One load.
"""

import dataclasses
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from conftest import PASSWORD, ApiClient
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import read_id_map, read_world, run

# The association with two closed months, the invoice that waits, the
# drafted questionnaire and the drafted report of January, and the one with
# the closed year and the drafted report of December. Written out here, not
# taken from the code.
FIRST = "assoc-001"
SECOND = "assoc-002"
# The association whose January waits at the close desk.
THIRD = "assoc-003"
LENDER = "Larkmoor Home Loans"
# The demo's steps: the 55 through the two drafted reports, the four of
# the month at the close desk after them, whose agent has no run here, the
# two of the vendors' records after those, which no agent runs, the one
# of the questionnaire with a return-by day, which nothing drafts and so
# leaves no run, the two of the staff's names after it, which no agent
# runs either, the two of who checked and what was sent after those,
# which a person's commands carry out and no agent runs, and the two of
# the inspections last, which the system actor's commands carry out and
# no agent runs.
ALL = 68
RUNS = "/api/agent-runs"
QUEUE = "/api/work/queue"


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first: step 1 then
    generates the world of seed 1 at the small scale. The staff password is
    set as the loader reads it."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.command == "generate_world"
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


def _get(client: ApiClient, path: str, **query: Any) -> Any:
    response = client.get(path, query)
    assert response.status_code == 200, response.content
    return response.json()


def _proposals(client: ApiClient, association_id: str) -> list[dict[str, Any]]:
    """The proposals to decide of one association's work, with their
    count held to the items shown."""
    body = _get(client, QUEUE, association_id=association_id)
    (kind,) = [entry for entry in body["kinds"] if entry["kind"] == "proposal"]
    items: list[dict[str, Any]] = kind["items"]
    assert kind["count"] == len(items)
    return items


def _trail(run: dict[str, Any]) -> list[tuple[str, str, str]]:
    return [
        (entry["actor_label"], entry["command_name"], entry["outcome"])
        for entry in run["trail"]
    ]


@pytest.mark.django_db
def test_the_demo_shows_six_runs_and_leads_each_draft_to_its_page(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=C1-13: a visitor of the hosted demo finds the work of all
    three agents on the Agents page, and from the work of an association
    reaches the page where each draft that waits is decided;
    fails_when=the demo's list of runs is not the two drafted reports, the
    questionnaire's draft and the three codings, newest first, with the
    outcomes pending, pending, drafted, and one proposed and two that need
    a person; a run made by the demo's own steps lacks its proposal or its
    logging in its trail; or the three proposals of `assoc-001` do not
    lead, in order, to the inbox on the email that waits, to the
    questionnaire and to the drafted reports at January 2025, or the one
    of `assoc-002` to the drafted reports at December 2025, or a step of
    the prepared close of `assoc-003` leads anywhere but to the close desk
    of that association (U4-11 of docs/specs/u4-what-waits-first.md);
    no_claim=seed 1 at the small scale, in one process; the full world in
    the image a host runs is scripts/check_prod.sh's, which does not read
    these two endpoints; the pages are not opened here.
    """
    folder = tmp_path / "world"
    ran = run("load_demo", folder)
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: all {ALL} steps ran; the company gained "
    )
    assert len(demo.DEMO_STEPS) == ALL
    world, ids = read_world(folder), read_id_map(folder)
    names = {
        ids["associations"][row["key"]]: row["name"] for row in world["associations"]
    }
    first, second = ids["associations"][FIRST], ids["associations"][SECOND]
    (admin_email,) = [row["email"] for row in world["staff"] if row["role"] == "admin"]
    client = ApiClient()
    assert client.login(admin_email).status_code == 200

    # The six runs, newest first: the 54th and 55th steps' reports, the 53rd
    # step's draft, and the three codings of the inbox.
    listed = _get(client, RUNS)
    assert listed["next_cursor"] is None
    runs = listed["items"]
    assert [(run["kind"], run["outcome"]) for run in runs[:3]] == [
        ("board_report_draft", "pending"),
        ("board_report_draft", "pending"),
        ("questionnaire_draft", "drafted"),
    ]
    assert [run["kind"] for run in runs[3:]] == ["invoice_coding"] * 3
    assert sorted(run["outcome"] for run in runs[3:]) == [
        "needs_person",
        "needs_person",
        "proposed",
    ]
    assert [run["subject"] for run in runs[:3]] == [
        [names[second], "2025-12"],
        [names[first], "2025-01"],
        [LENDER, names[first]],
    ]
    assert [run["agent"]["name"] for run in runs] == [
        "Board report agent",
        "Board report agent",
        "Lender questionnaire agent",
        "Invoice agent",
        "Invoice agent",
        "Invoice agent",
    ]
    started = [run["started_at"] for run in runs]
    assert started == sorted(started, reverse=True)
    for run_, form in zip(
        runs,
        ["board-report-draft:"] * 2
        + ["questionnaire-draft:"]
        + ["invoice-coding:"] * 3,
        strict=True,
    ):
        assert run_["id"].startswith(form)
        UUID(run_["id"].partition(":")[2])
    # Paged, the six come each once and in that order, a run or two to a
    # page. The demo's oldest runs are all of one kind, so near the end one
    # table alone holds what is left: the cursor is there while it does.
    everything = [run["id"] for run in runs]
    for size, pages in ((1, 6), (2, 3), (4, 2)):
        seen: list[str] = []
        cursors: list[str | None] = []
        cursor = None
        while len(cursors) < 8:
            query: dict[str, Any] = {"limit": size}
            if cursor is not None:
                query["cursor"] = cursor
            page = _get(client, RUNS, **query)
            seen += [run["id"] for run in page["items"]]
            cursor = page["next_cursor"]
            cursors.append(cursor)
            if cursor is None:
                break
        assert seen == everything, size
        assert len(cursors) == pages, size
        assert cursors[-1] is None and None not in cursors[:-1], size

    # The questionnaire's draft, as the demo's own step made it: it waits,
    # and its trail holds the proposal and the logging.
    answers = _get(client, f"{RUNS}/{runs[2]['id']}")
    assert answers["trigger"]["kind"] == "lender_questionnaire"
    assert answers["trigger"]["lender_name"] == LENDER
    assert answers["trigger"]["association"] == {"id": first, "name": names[first]}
    assert [(step["task"], step["state"]) for step in answers["steps"]] == [
        ("read_questions", "done"),
        ("read_figures", "done"),
        ("draft_answers", "done"),
        ("propose_answers", "waiting"),
    ]
    assert [step["result"] for step in answers["steps"]] == [
        5,
        "2025-02",
        [3, 1, 1, 0],
        None,
    ]
    assert _trail(answers) == [
        ("Lender questionnaire agent", "finalize_lender_questionnaire", "proposed"),
        ("system", "log_questionnaire_draft", "executed"),
    ]
    questionnaire_id = _get(client, "/api/lender-questionnaires", status="drafted")[
        "items"
    ][0]["id"]

    # The two drafted reports, each of its own month, each waiting.
    for run_, association_id, month in (
        (runs[0], second, "2025-12"),
        (runs[1], first, "2025-01"),
    ):
        report = _get(client, f"{RUNS}/{run_['id']}")
        assert report["trigger"] == {
            "kind": "closed_month",
            "association": {"id": association_id, "name": names[association_id]},
            "period": month,
        }
        tasks = [(step["task"], step["state"]) for step in report["steps"]]
        assert tasks == [
            ("read_figures", "done"),
            ("write_report", "done"),
            ("propose_packet", "waiting"),
        ]
        kinds = report["steps"][1]["result"]
        assert kinds[:2] == ["cash", "result"] and "owners" in kinds
        assert _trail(report) == [
            ("Board report agent", "make_board_packet", "proposed"),
            ("system", "log_board_report_draft", "executed"),
        ]

    # The work of the first association: three proposals, oldest first,
    # each leading to where it is decided.
    of_first = _proposals(client, first)
    assert [item["title"] for item in of_first] == [
        "record_vendor_invoice",
        "finalize_lender_questionnaire",
        "make_board_packet",
    ]
    # The inbox opens on the one email whose coding waits to be decided.
    (proposed_email,) = _get(client, "/api/invoice-emails", status="proposed")["items"]
    assert [item["target"] for item in of_first] == [
        {
            "page": "invoices",
            "association_id": None,
            "period": None,
            "bank_account_id": None,
            "status": None,
            "questionnaire_id": None,
            "email_id": proposed_email["id"],
        },
        {
            "page": "questionnaire",
            "association_id": None,
            "period": None,
            "bank_account_id": None,
            "status": None,
            "questionnaire_id": questionnaire_id,
            "email_id": None,
        },
        {
            "page": "board-reports",
            "association_id": first,
            "period": "2025-01",
            "bank_account_id": None,
            "status": None,
            "questionnaire_id": None,
            "email_id": None,
        },
    ]
    assert [item["association"] for item in of_first] == [
        {"id": first, "name": names[first]}
    ] * 3
    # The second association's one: its drafted report.
    (of_second,) = _proposals(client, second)
    assert of_second["title"] == "make_board_packet"
    assert of_second["target"] == {
        "page": "board-reports",
        "association_id": second,
        "period": "2025-12",
        "bank_account_id": None,
        "status": None,
        "questionnaire_id": None,
        "email_id": None,
    }
    # U4-11. The third association's month waits at the close desk: every
    # proposal of it that waits is a step of its prepared close, and leads
    # to the desk of that association and names nothing else.
    third = ids["associations"][THIRD]
    of_third = _proposals(client, third)
    assert len(of_third) >= 1
    for step in of_third:
        assert step["target"] == {
            "page": "close",
            "association_id": third,
            "period": None,
            "bank_account_id": None,
            "status": None,
            "questionnaire_id": None,
            "email_id": None,
        }, step
        assert step["period"] is None and step["count"] == 1

    # U5-2 of docs/specs/u5-rows-that-name-the-thing.md. Each proposal of
    # the demo says what it is about, held to the world's own files. The
    # bill the invoice agent would record: the world's first vendor in key
    # order, the demo's invoice number and 1,250.00.
    first_vendor = min(world["vendors"], key=lambda row: row["key"])
    # The first home of the first association, in key order.
    first_home = min(
        (row for row in world["units"] if row["key"].startswith("unit-001-")),
        key=lambda row: row["key"],
    )

    def named(kind: str, **values: Any) -> dict[str, Any]:
        """A thing as the queue sends one: null for what it has not."""
        return {
            "kind": kind,
            "command_name": None,
            "name": None,
            "name_set": None,
            "home": None,
            "invoice_number": None,
            "amount_cents": None,
            "day": None,
            "period": None,
            "version": None,
            "rule_kind": None,
            "target": None,
            **values,
        }

    assert [item["thing"] for item in of_first] == [
        named(
            "bill",
            name=first_vendor["name"],
            invoice_number="DEMO-0001",
            amount_cents=125_000,
        ),
        named(
            "questionnaire",
            name="Larkmoor Home Loans",
            home=first_home["label"],
            # The questionnaire itself, on its own page.
            target={
                "page": "questionnaire",
                "association_id": None,
                "period": None,
                "bank_account_id": None,
                "packet_id": None,
                "questionnaire_id": questionnaire_id,
                "email_id": None,
                "vendor_id": None,
                "document_id": None,
                "round_id": None,
                "photograph_id": None,
                "violation_id": None,
            },
        ),
        # A packet that is not made has no version and no page.
        named("packet", period="2025-01"),
    ]
    assert of_second["thing"] == named("packet", period="2025-12")
    # Every step of the third association's close that waits names a bank
    # account's month, a line of a statement or the month, of January 2025,
    # and leads to the Bank page of that association or to its trial
    # balance.
    assert {step["thing"]["kind"] for step in of_third} == {
        "bank_month",
        "bank_line",
        "month",
    }
    for step in of_third:
        about = step["thing"]
        assert about["target"]["association_id"] == third, step
        assert about["target"]["period"] == "2025-01", step
        if about["kind"] == "bank_month":
            assert step["title"] in ("match_bank_statement", "reconcile_bank_account")
            assert about["period"] == "2025-01" and about["name"], step
            assert about["target"]["page"] == "bank", step
        elif about["kind"] == "bank_line":
            assert step["title"] == "record_bank_item", step
            assert about["day"].startswith("2025-01-"), step
            assert about["name"] and about["amount_cents"] > 0, step
            assert about["target"]["page"] == "bank", step
        else:
            assert step["title"] == "close_period", step
            assert about["period"] == "2025-01", step
            assert about["target"]["page"] == "trial-balance", step

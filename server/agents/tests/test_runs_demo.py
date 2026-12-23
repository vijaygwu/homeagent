"""What the demo shows of its agents (C1-13 of
docs/specs/c1-agents-in-view-and-small-repairs.md): its sixteen runs on the
Agents page, the ten photographs the Inspection agent did not pass as clean
(docs/specs/m4-7-2-photograph-reading.md) before the six of the three
agents, and where the work of its associations leads a person for each
proposal that waits.

The demo is loaded by its own steps, with real commands, on the world of
seed 1 at the small scale, as server/agents/tests/test_report_demo.py loads
it: `DEMO_STEPS` of the command's module is put in place with `--scale
small` in its first step. Nothing is stubbed, and the two endpoints are
asked over HTTP, signed in as the world's admin. One load.

The load stops at the list's 72nd step, with `--steps 72`. The four steps
after it, of three more kinds (docs/specs/m4-7-3-three-more-kinds.md),
have the Inspection agent read one more round: seven more runs and six
more proposals, of other homes and of other kinds. Every list here is of
the sixteen runs and the seventeen proposals the demo held before them,
and is held as it was; what the two endpoints show of that round is held
by server/world/tests/test_more_kinds_demo.py.
"""

import dataclasses
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from conftest import PASSWORD, ApiClient
from world import demo
from world.management.commands import load_demo as command
from world.tests.inspecting import left, read_folder
from world.tests.loading import read_id_map, read_json, read_world, run

# The association with two closed months, the invoice that waits, the
# drafted questionnaire and the drafted report of January, whose homes the
# two rounds of the inspections walked, and the one with the closed year
# and the drafted report of December. Written out here, not taken from the
# code.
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
# which a person's commands carry out and no agent runs, the two of the
# inspections after those, which the system actor's commands carry out and
# no agent runs, the one of the agent that reads the photographs after
# those: of its 98 readings the ten that did not pass a photograph as
# clean are runs here; the two of the owners' emails after it, which the
# system actor's and a person's commands carry out and no agent runs; and
# the one of the second budget, which the system actor's command carries
# out, the last that is loaded here. The list holds four steps more, of
# three more kinds, which this load stops before.
LOADED = 72
ALL = 82
# The file the 68th step writes beside the world: the id of every row its
# lines made, by the line's key.
INSPECTIONS_REPORT = "inspections-report.json"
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
def test_the_demo_shows_sixteen_runs_and_leads_each_draft_to_its_page(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=C1-13: a visitor of the hosted demo finds the work of the
    agents on the Agents page, and from the work of an association reaches
    the page where each draft that waits is decided;
    fails_when=the demo's list of runs is not the ten photographs of round
    2 that the Inspection agent did not pass as clean, seven with a finding
    proposed and three that need a person, against the order of their
    homes' labels, and then the two drafted reports, the questionnaire's
    draft and the three codings, newest first, with the outcomes pending,
    pending, drafted, and one proposed and two that need a person; a run
    made by the demo's own steps lacks its proposal or its logging in its
    trail; or the sixteen proposals of `assoc-001` do not lead, in order,
    to the inbox on the email that waits, to the questionnaire, to the
    drafted reports at January 2025, the seven proposed findings each to
    its photograph in its round and the six proposed closings each to its
    violation, or the one of `assoc-002` to the drafted reports at
    December 2025, or a step of the prepared close of `assoc-003` leads
    anywhere but to the close desk of that association (U4-11 of
    docs/specs/u4-what-waits-first.md);
    no_claim=the demo as its first 72 steps load it: the four steps after
    them, whose last has the Inspection agent read one more round, are
    not loaded here, and what the two endpoints show of that round is
    world/tests/test_more_kinds_demo.py's; seed 1 at the small scale, in
    one process; the full world in
    the image a host runs is scripts/check_prod.sh's, which does not read
    these two endpoints; the pages are not opened here.
    """
    folder = tmp_path / "world"
    ran = run("load_demo", folder, "--steps", str(LOADED))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {LOADED} of {ALL} steps ran; the company gained "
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

    # The sixteen runs, newest first: the ten photographs of the 69th step
    # that were not passed as clean, and then the six: the 54th and 55th
    # steps' reports, the 53rd step's draft, and the three codings of the
    # inbox.
    listed = _get(client, RUNS)
    assert listed["next_cursor"] is None
    assert len(listed["items"]) == 16
    read, runs = listed["items"][:10], listed["items"][10:]

    # The ten, held to the world's files: of the homes of round 2, the four
    # whose condition is still there and that hold no finding of that
    # round and the three with a new condition, each with a finding
    # proposed, and the two that are covered and the one that shows
    # another home's number, each for a person. The seed reads a round by
    # its homes' labels, so newest first they stand against that order.
    walked = read_folder("the demo", folder)
    after = left(walked)
    assert (len(after.unrecorded), len(after.new)) == (4, 3)
    found = dict([*after.unrecorded, *after.new])
    homes = [unit["key"] for unit in walked.homes]
    covered = [unit for unit in homes if walked.photograph(2, unit)["scene"]["covered"]]
    other_number = [
        unit
        for unit in homes
        if walked.photograph(2, unit)["scene"]["number"]
        != walked.photograph(1, unit)["scene"]["number"]
    ]
    assert (len(found), len(covered), len(other_number)) == (7, 2, 1)
    came_to = {
        **dict.fromkeys(found, "finding_proposed"),
        **dict.fromkeys([*covered, *other_number], "needs_person"),
    }
    assert len(came_to) == 10
    label = {unit["key"]: unit["label"] for unit in walked.homes}
    by_label = sorted(came_to, key=lambda unit: label[unit])
    walked_on = walked.day(2).isoformat()
    assert [(run["kind"], run["subject"], run["outcome"]) for run in read] == [
        ("photograph_reading", [names[first], label[unit], walked_on], came_to[unit])
        for unit in reversed(by_label)
    ]
    assert [run["agent"]["name"] for run in read] == ["Inspection agent"] * 10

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
    started = [run["started_at"] for run in listed["items"]]
    assert started == sorted(started, reverse=True)
    for run_, form in zip(
        listed["items"],
        ["photograph-reading:"] * 10
        + ["board-report-draft:"] * 2
        + ["questionnaire-draft:"]
        + ["invoice-coding:"] * 3,
        strict=True,
    ):
        assert run_["id"].startswith(form)
        UUID(run_["id"].partition(":")[2])
    # Paged, the sixteen come each once and in that order, a run, two or
    # four to a page. The demo's oldest runs are all of one kind, so near
    # the end one table alone holds what is left: the cursor is there while
    # it does.
    everything = [run["id"] for run in listed["items"]]
    for size, pages in ((1, 16), (2, 8), (4, 4)):
        seen: list[str] = []
        cursors: list[str | None] = []
        cursor = None
        while len(cursors) < 18:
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

    # One photograph the agent read, as the demo's own step left it: the
    # first by label with a finding proposed. It names its home and its
    # round, its proposal waits, and its trail holds the proposal and the
    # logging.
    made = read_json(folder / INSPECTIONS_REPORT)
    round_id = made["rows"][f"{FIRST}:round:2"]
    of_home = dict(zip(reversed(by_label), read, strict=True))
    proposing = [unit for unit in by_label if unit in found]
    reading = _get(client, f"{RUNS}/{of_home[proposing[0]]['id']}")
    assert reading["trigger"] == {
        "kind": "inspection_photograph",
        "association": {"id": first, "name": names[first]},
        "unit": {"id": ids["units"][proposing[0]], "label": label[proposing[0]]},
        "walked_on": walked_on,
        "round_id": round_id,
        "photograph_id": made["rows"][f"{FIRST}:round:2:{proposing[0]}"],
    }
    assert [
        (step["task"], step["state"], step["result"]) for step in reading["steps"]
    ] == [
        ("read_photograph", "done", [found[proposing[0]]]),
        ("propose_finding", "waiting", found[proposing[0]]),
    ]
    assert _trail(reading) == [
        ("Inspection agent", "record_inspection_finding", "proposed"),
        ("system", "log_photograph_reading", "executed"),
    ]
    # The one that shows another home's number: nothing is proposed, and
    # the one step holds why it went to a person and the digits read.
    (stray,) = other_number
    handed = _get(client, f"{RUNS}/{of_home[stray]['id']}")
    assert [
        (step["task"], step["state"], step["result"]) for step in handed["steps"]
    ] == [
        (
            "read_photograph",
            "flagged",
            [
                "The number read in the picture is not this home's.",
                walked.photograph(2, stray)["scene"]["number"],
            ],
        )
    ]
    assert _trail(handed) == [("system", "log_photograph_reading", "executed")]

    # The work of the first association: sixteen proposals, oldest first,
    # each leading to where it is decided. After the three, the seven
    # findings the agent proposed, in the order of their homes' labels, and
    # then the six closings, in the order their violations were opened,
    # which is the order of the file's findings of round 1.
    of_first = _proposals(client, first)
    opened = [
        line["violation"]
        for line in walked.of("finding")
        if line["photograph"].startswith(f"{FIRST}:round:1:")
    ]
    closing = [
        key for key in opened if tuple(key.split(":")[:2]) in set(after.gone_open)
    ]
    assert (len(proposing), len(closing)) == (7, 6)
    assert [item["title"] for item in of_first] == [
        "record_vendor_invoice",
        "finalize_lender_questionnaire",
        "make_board_packet",
        *["record_inspection_finding"] * 7,
        *["close_violation"] * 6,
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
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
        },
        {
            "page": "questionnaire",
            "association_id": None,
            "period": None,
            "bank_account_id": None,
            "status": None,
            "questionnaire_id": questionnaire_id,
            "email_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
        },
        {
            "page": "board-reports",
            "association_id": first,
            "period": "2025-01",
            "bank_account_id": None,
            "status": None,
            "questionnaire_id": None,
            "email_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
        },
        # A proposed finding is decided on its photograph, in its round.
        *[
            {
                "page": "inspections",
                "association_id": first,
                "period": None,
                "bank_account_id": None,
                "status": None,
                "questionnaire_id": None,
                "email_id": None,
                "round_id": round_id,
                "photograph_id": made["rows"][f"{FIRST}:round:2:{unit}"],
                "violation_id": None,
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
            }
            for unit in proposing
        ],
        # A proposed closing is decided on its violation.
        *[
            {
                "page": "inspections",
                "association_id": first,
                "period": None,
                "bank_account_id": None,
                "status": None,
                "questionnaire_id": None,
                "email_id": None,
                "round_id": None,
                "photograph_id": None,
                "violation_id": made["violations"][key],
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
            }
            for key in closing
        ],
    ]
    assert [item["association"] for item in of_first] == [
        {"id": first, "name": names[first]}
    ] * 16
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
        "round_id": None,
        "photograph_id": None,
        "violation_id": None,
        "question_id": None,
        "submission_id": None,
        "architectural_request_id": None,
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
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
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

    def inspections(**ids_named: Any) -> dict[str, Any]:
        """A thing's own place on the Inspections page of the first
        association, as the queue sends one: null for what it has not."""
        return {
            "page": "inspections",
            "association_id": first,
            "period": None,
            "bank_account_id": None,
            "packet_id": None,
            "questionnaire_id": None,
            "email_id": None,
            "vendor_id": None,
            "document_id": None,
            "round_id": None,
            "photograph_id": None,
            "violation_id": None,
            "question_id": None,
            "submission_id": None,
            "architectural_request_id": None,
            "reserve_plan_id": None,
            **ids_named,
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
                "question_id": None,
                "submission_id": None,
                "architectural_request_id": None,
                "reserve_plan_id": None,
            },
        ),
        # A packet that is not made has no version and no page.
        named("packet", period="2025-01"),
        # A proposed finding names its kind, its home and the day its
        # round was walked, and leads to the photograph in its round.
        *[
            named(
                "violation",
                rule_kind=found[unit],
                home=label[unit],
                day=walked_on,
                target=inspections(
                    round_id=round_id,
                    photograph_id=made["rows"][f"{FIRST}:round:2:{unit}"],
                ),
            )
            for unit in proposing
        ],
        # A proposed closing names its violation's kind and home, and
        # leads to the violation.
        *[
            named(
                "violation",
                rule_kind=key.split(":")[1],
                home=label[key.split(":")[0]],
                target=inspections(violation_id=made["violations"][key]),
            )
            for key in closing
        ],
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

"""The two endpoints for the runs of an agent (W-6, W-7 of
docs/specs/m2-2-work-in-view.md): the list, newest first and paged; one
run with its steps and its trail; who may read them, and that reading
writes nothing.

A run is read from what the agent's own tables hold. The runs here are
made by the runner with the stand-in model, as `make check` makes them,
but for the fixture's one coding, which the fixture logs itself.
"""

import datetime
from typing import Any, get_args
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.models import Agent, Proposal
from actions.tests.world import ROLES, table_counts, table_rows
from agents.api import RUN_KINDS, RunKind
from agents.invoice import AGENT_NAME, code_emails
from agents.model import StandInInvoiceModel
from agents.models import InvoiceCoding
from agents.tests.owner_reply_runs_support import build_reply_desk
from agents.tests.support import DESCRIPTION, Inbox
from agents.tests.test_inbox_by_hand import record_by_hand, set_email_aside
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed, run_command
from inspections.tests.readings_support import log_reading, read_with_findings
from inspections.tests.support import LAWN, added, png, record_rule, start_round, system
from ledger.tests.books import run_sql
from tenancy.context import set_company

LIST = "/api/agent-runs"


def _two_readings(inbox: Inbox) -> tuple[str, str]:
    """Two runs of the fourth kind, a photograph's reading
    (docs/specs/m4-7-2-photograph-reading.md), logged as the runner logs
    them: first one that handed its photograph to a person, then one that
    proposed a finding. Returns the two runs' ids, in that order."""
    world = inbox.world
    record_rule(world, LAWN)
    walked = start_round(world, "2025-03-12")
    first = added(system(world), walked, world.fresh_unit(), png(tail=b"first"))
    second = added(system(world), walked, world.fresh_unit(), png(tail=b"second"))
    handed = log_reading(world, first, "declined")
    proposed, _ = read_with_findings(world, second)
    return f"photograph-reading:{handed}", f"photograph-reading:{proposed}"


def _two_drafted_replies(inbox: Inbox) -> tuple[str, str]:
    """Two runs of the fifth kind, a drafted reply to an owner's email
    (docs/specs/m4-2-2-owner-reply-agent.md), logged as the runner logs
    them: first one that needs a person, then one whose draft waits as a
    proposal. Returns the two runs' ids, in that order."""
    desk = build_reply_desk(inbox.world)
    return desk.stopped().run_id, desk.drafted().run_id


def _runs_in_every_state(inbox: Inbox) -> dict[str, UUID]:
    """An email coded into each state a coding can come to, by the runner
    and the stand-in model: a pending proposal, a coding that needs a
    person, an approved proposal and a rejected one. Returns the email of
    each, by state."""
    emails = {
        "proposed": inbox.take_in(number="GW-P"),
        "needs_person": inbox.take_in(number="GW-H", bill_to="Property Manager"),
        "approved": inbox.take_in(number="GW-A"),
        "rejected": inbox.take_in(number="GW-R"),
    }
    code_emails(inbox.company_id, list(emails.values()), StandInInvoiceModel())
    proposals = dict(InvoiceCoding.objects.values_list("email_id", "proposal_id"))
    executed(
        "approve_proposal",
        {"proposal_id": str(proposals[emails["approved"]])},
        inbox.world.actors["accountant"],
    )
    executed(
        "reject_proposal",
        {"proposal_id": str(proposals[emails["rejected"]])},
        inbox.world.actors["manager"],
    )
    return emails


def _coding(email_id: UUID) -> InvoiceCoding:
    return InvoiceCoding.objects.get(email_id=email_id)


def _proposal_id(email_id: UUID) -> UUID:
    """The proposal of an email's coding, which must have one."""
    proposal_id = _coding(email_id).proposal_id
    assert proposal_id is not None
    return proposal_id


def _run_id(email_id: UUID) -> str:
    return f"invoice-coding:{_coding(email_id).id}"


def _listed(client: ApiClient, **query: Any) -> dict[str, Any]:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {"items", "next_cursor"}
    return body


def _run(client: ApiClient, run_id: str) -> dict[str, Any]:
    response = client.get(f"{LIST}/{run_id}")
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    assert set(body) == {
        "id",
        "kind",
        "agent",
        "outcome",
        "trigger",
        "model",
        "prompt_version",
        "started_at",
        "steps",
        "trail",
    }
    return body


def _decided_on(email_id: UUID) -> str:
    """The day the proposal of an email's coding was decided, in UTC."""
    decided_at = Proposal.objects.values_list("decided_at", flat=True).get(
        pk=_proposal_id(email_id)
    )
    assert decided_at is not None
    return str(decided_at.astimezone(datetime.UTC).date())


@pytest.mark.django_db
def test_the_list_gives_the_runs_newest_first_and_paged(inbox: Inbox) -> None:
    """protects=W-6: the agents page lists every run of the company's
    agents, newest first, each with its agent, the subject of the email it
    worked on, what came of it and when it ran, a page at a time;
    fails_when=a run is missing or listed twice, the order is not newest
    first, an outcome is not the email's status, an email with no subject
    has one, a page holds more than its limit, or a cursor skips or
    repeats a run;
    no_claim=eleven runs: four codings made by the runner with the stand-in
    model, two readings of photographs and two drafted replies to owners'
    emails logged as their runners log them, and the fixture's three, one
    of each of the three older kinds; the runs of the newer kinds are held
    by test_runs_kinds.py, test_inspection_runs.py and
    test_owner_reply_runs.py.
    """
    # The two readings first and the two drafted replies after them, so
    # that they are older than the four codings and newer than the
    # fixture's three.
    handed_over, with_a_finding = _two_readings(inbox)
    stopped_reply, drafted_reply = _two_drafted_replies(inbox)
    emails = _runs_in_every_state(inbox)
    company = inbox.world.company
    invoice_agent = Agent.objects.get(name=AGENT_NAME)
    # The fixture's two other runs: its board report draft, which needs a
    # person, and its questionnaire's draft, which the admin finalized.
    fixture_report = f"board-report-draft:{company.board_report_draft_id}"
    fixture_answers = f"questionnaire-draft:{company.questionnaire_draft_id}"
    client = inbox.world.client("read_only")

    body = _listed(client)

    # Newest first: the four in the opposite of the order they were coded
    # in, then the two drafted replies, the one that waits before the one
    # that needs a person, then the two readings, the one that proposed
    # before the one that was handed over, then the fixture's three, which
    # are older than all of them: its board report draft, its
    # questionnaire's draft and its coding.
    order = ["rejected", "approved", "needs_person", "proposed"]
    assert [item["id"] for item in body["items"]] == [
        _run_id(emails[state]) for state in order
    ] + [
        drafted_reply,
        stopped_reply,
        with_a_finding,
        handed_over,
        fixture_report,
        fixture_answers,
        _run_id(company.email_id),
    ]
    assert [item["outcome"] for item in body["items"]] == [
        *order,
        "drafted",
        "needs_person",
        "finding_proposed",
        "needs_person",
        "needs_person",
        "finalized",
        "needs_person",
    ]
    assert body["next_cursor"] is None
    proposed = _coding(emails["proposed"])
    assert body["items"][3] == {
        "id": f"invoice-coding:{proposed.id}",
        "kind": "invoice_coding",
        "agent": {"id": str(invoice_agent.id), "name": "Invoice agent"},
        "subject": "Invoice GW-P",
        "outcome": "proposed",
        "started_at": iso_utc(proposed.created_at),
        # What waits in it: the invoice's number, its day and its amount,
        # as that email gave them.
        "detail": {
            "task": "read_invoice",
            "result": ["GW-P", "2025-03-10", 125_000],
            "state": "done",
        },
    }
    # The fixture's coding was logged for the fixture's own agent.
    assert body["items"][10] == {
        "id": _run_id(company.email_id),
        "kind": "invoice_coding",
        "agent": {"id": str(company.agent_id), "name": "Alder Agent"},
        "subject": "Invoice Alder-0002",
        "outcome": "needs_person",
        "started_at": iso_utc(_coding(company.email_id).created_at),
        # Why it stopped: the fixture's reason.
        "detail": {
            "task": "code_invoice",
            "result": "no association is named",
            "state": "flagged",
        },
    }
    # The kinds the list can hold are the kinds the code names, and this
    # world holds a run of each but the last three: a question the Homeowner
    # assistant read, held by test_assistant_runs.py, a request to change a
    # home, held by test_architectural_runs.py, and an association's
    # documents, held by test_sheet_runs.py.
    assert {item["kind"] for item in body["items"]} == set(RUN_KINDS[:5])
    assert set(RUN_KINDS) == set(get_args(RunKind))

    # An email with no subject: null, and not an empty text.
    bare = inbox.take_in(number="GW-0", subject="")
    code_emails(inbox.company_id, [bare], StandInInvoiceModel())
    newest = _listed(client)["items"][0]
    assert (newest["id"], newest["subject"]) == (_run_id(bare), None)

    # Paged: twelve runs, two to a page, each once and in the same order.
    everything = [item["id"] for item in _listed(client)["items"]]
    assert len(everything) == 12
    seen: list[str] = []
    cursor = None
    pages = 0
    while pages < 7:
        query: dict[str, Any] = {"limit": 2}
        if cursor is not None:
            query["cursor"] = cursor
        page = _listed(client, **query)
        assert len(page["items"]) == 2
        seen += [item["id"] for item in page["items"]]
        pages += 1
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert (seen, pages) == (everything, 6)
    assert len(_listed(client, limit=5)["items"]) == 5
    assert _listed(client, limit=200)["next_cursor"] is None
    for refused in ({"limit": 0}, {"limit": 201}, {"cursor": "not-a-cursor"}):
        assert client.get(LIST, refused).status_code == 422, refused


def _step(task: str, result: Any, state: str) -> dict[str, Any]:
    return {"task": task, "result": result, "state": state}


@pytest.mark.django_db
def test_a_run_shows_what_the_record_says_was_established(inbox: Inbox) -> None:
    """protects=W-6 and rule 6: a run's page says what the agent read,
    found and proposed and what a person then decided, each step with its
    state, from the record alone;
    fails_when=a step is missing, added or out of order, a result is not
    what the email, the proposal or the coding holds, a pending proposal
    is shown as done, a rejected one as done or as waiting, or a coding
    that needs a person shows a proposal's steps;
    no_claim=the stand-in model; the steps are worked out from the record
    and are not a log of what a model did, which is not stored.
    """
    emails = _runs_in_every_state(inbox)
    world = inbox.world
    invoice_agent = Agent.objects.get(name=AGENT_NAME)
    client = world.client("manager")

    def found(number: str) -> list[dict[str, Any]]:
        """The five steps a proposal's run begins with."""
        return [
            _step("read_email", f"Invoice {number}", "done"),
            _step("find_association", "Alder Association 1", "done"),
            _step("find_vendor", "Greenway Lawn Care", "done"),
            _step("choose_account", ["6100", "Landscaping", "Operating fund"], "done"),
            _step("read_invoice", [number, "2025-03-10", 125_000], "done"),
        ]

    pending = _run(client, _run_id(emails["proposed"]))
    coding = _coding(emails["proposed"])
    assert {name: pending[name] for name in pending if name != "trail"} == {
        "id": f"invoice-coding:{coding.id}",
        "kind": "invoice_coding",
        "agent": {"id": str(invoice_agent.id), "name": "Invoice agent"},
        "outcome": "proposed",
        "trigger": {
            "kind": "invoice_email",
            "from_address": inbox.sender,
            "subject": "Invoice GW-P",
            "received_date": "2025-03-10",
        },
        "model": "stand-in",
        "prompt_version": coding.prompt_version,
        "started_at": iso_utc(coding.created_at),
        "steps": [*found("GW-P"), _step("propose_bill", None, "waiting")],
    }
    assert coding.prompt_version

    approved = _run(client, _run_id(emails["approved"]))
    assert approved["outcome"] == "approved"
    assert approved["steps"] == [
        *found("GW-A"),
        _step(
            "propose_bill",
            [world.emails["accountant"], _decided_on(emails["approved"])],
            "done",
        ),
    ]

    rejected = _run(client, _run_id(emails["rejected"]))
    assert rejected["outcome"] == "rejected"
    assert rejected["steps"] == [
        *found("GW-R"),
        _step(
            "propose_bill",
            [world.emails["manager"], _decided_on(emails["rejected"])],
            "flagged",
        ),
    ]

    handed = _run(client, _run_id(emails["needs_person"]))
    assert handed["outcome"] == "needs_person"
    assert handed["steps"] == [
        _step("read_email", "Invoice GW-H", "done"),
        _step(
            "code_invoice",
            "no association has the name on the Bill to line",
            "flagged",
        ),
    ]
    # An email with no subject: the step's result and the trigger's subject
    # are null.
    bare = inbox.take_in(number="GW-0", subject="", bill_to="Property Manager")
    code_emails(inbox.company_id, [bare], StandInInvoiceModel())
    shown = _run(client, _run_id(bare))
    assert shown["trigger"]["subject"] is None
    assert shown["steps"][0] == _step("read_email", None, "done")
    # The description the agent read is no step: the spec's table has none
    # for it.
    assert DESCRIPTION not in str(approved["steps"])


def _trail(client: ApiClient, run_id: str) -> list[tuple[str, str, str]]:
    """A run's trail as (who, command, outcome), in the order given."""
    trail = _run(client, run_id)["trail"]
    for entry in trail:
        assert set(entry) == {"occurred_at", "actor_label", "command_name", "outcome"}
    return [
        (entry["actor_label"], entry["command_name"], entry["outcome"])
        for entry in trail
    ]


@pytest.mark.django_db
def test_a_runs_trail_holds_its_audit_entries_oldest_first(inbox: Inbox) -> None:
    """protects=W-6: under a run a person reads every command that was
    part of it, oldest first, each once, with who called it: the agent's
    proposal, the logging of the coding, and what was done with the
    proposal;
    fails_when=the logging's entry is missing from a run the runner made,
    an entry is listed twice, an entry of another run is listed, the order
    is not by time and then id, a refused approval is left out, or an
    actor has another label than the audit log gives it;
    no_claim=the stand-in model; one entry is written by raw SQL with an
    older time, to tell the order by time from the order by id; the
    fixture's coding was logged under a key of its own, so its trail holds
    no entry.
    """
    emails = _runs_in_every_state(inbox)
    world = inbox.world
    client = world.client("accountant")
    proposal = ("Invoice agent", "record_vendor_invoice", "proposed")
    logging = ("system", "log_invoice_coding", "executed")
    accountant, manager = world.emails["accountant"], world.emails["manager"]

    # Every run the runner made holds the entry that logged the coding.
    assert _trail(client, _run_id(emails["proposed"])) == [proposal, logging]
    assert _trail(client, _run_id(emails["needs_person"])) == [logging]
    # Approved: the proposal, the logging, the bill's recording by the
    # staff member who approved, and the approval. Four entries, each once:
    # the first is found both by its key and by the proposal it names.
    assert _trail(client, _run_id(emails["approved"])) == [
        proposal,
        logging,
        (accountant, "record_vendor_invoice", "executed"),
        (accountant, "approve_proposal", "executed"),
    ]
    assert _trail(client, _run_id(emails["rejected"])) == [
        proposal,
        logging,
        (manager, "reject_proposal", "executed"),
    ]
    # The fixture logs its one coding under a random key, as the system
    # actor and around the runner: that run's trail holds no entry.
    assert _trail(client, _run_id(world.company.email_id)) == []

    # A refused approval names the proposal, and is in the trail: the
    # vendor already has an invoice of that number, so approving ends
    # `duplicate` and the proposal stays pending.
    pending = _proposal_id(emails["proposed"])
    executed(
        "record_vendor_invoice",
        Proposal.objects.values_list("payload", flat=True).get(pk=pending),
        world.admin,
    )
    refused = run_command(
        "approve_proposal", {"proposal_id": str(pending)}, world.admin
    )
    assert (refused.outcome, refused.error_code) == ("rejected_invalid", "duplicate")
    assert _trail(client, _run_id(emails["proposed"])) == [
        proposal,
        logging,
        (world.emails["admin"], "approve_proposal", "rejected_invalid"),
    ]

    # The order is by time and then by id. Inside one test every entry has
    # the same time, so an entry is written here with an older time and,
    # being the last written, the newest id: it comes first.
    run_sql(
        "INSERT INTO audit_entry (company_id, occurred_at, actor_type, actor_id, "
        "command_name, payload, outcome, proposal_id, request_id) "
        "VALUES (%s, '2020-01-01T00:00:00Z', 'staff', %s, 'reject_proposal', "
        "'{}'::jsonb, 'denied_permission', %s, %s)",
        [world.company.id, world.staff_ids["read_only"], pending, uuid4()],
    )
    trail = _run(client, _run_id(emails["proposed"]))["trail"]
    assert [entry["command_name"] for entry in trail] == [
        "reject_proposal",
        "record_vendor_invoice",
        "log_invoice_coding",
        "approve_proposal",
    ]
    assert trail[0] == {
        "occurred_at": "2020-01-01T00:00:00.000000Z",
        "actor_label": world.emails["read_only"],
        "command_name": "reject_proposal",
        "outcome": "denied_permission",
    }
    assert [entry["occurred_at"] for entry in trail] == sorted(
        entry["occurred_at"] for entry in trail
    )
    # The labels are the audit log's own, for the same entries: the three
    # of the trail that name the proposal, as the audit log lists them.
    audit = client.get("/api/audit", {"limit": 200}).json()["items"]
    in_audit_log = sorted(
        (entry["occurred_at"], entry["command_name"], entry["actor_label"])
        for entry in audit
        if entry["proposal_id"] == str(pending)
    )
    assert in_audit_log == sorted(
        (entry["occurred_at"], entry["command_name"], entry["actor_label"])
        for entry in trail
        if entry["command_name"] != "log_invoice_coding"
    )
    assert [label for _, _, label in in_audit_log] == [
        world.emails["read_only"],
        "Invoice agent",
        world.emails["admin"],
    ]
    # Another run's trail is as it was.
    assert _trail(client, _run_id(emails["rejected"])) == [
        proposal,
        logging,
        (manager, "reject_proposal", "executed"),
    ]


@pytest.mark.django_db
def test_who_may_read_the_runs_and_what_is_not_one(
    inbox: Inbox, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=W-6 and W-7: nobody reads a run without signing in, every
    staff role may, and a run of another company or an id that is no run's
    is not found;
    fails_when=either endpoint answers anything but 401 with no session or
    anything but 200 to one of the four roles, another company's run is
    answered or listed, or an id of another shape answers anything but
    404;
    no_claim=the ids of another shape that are tried are the eight below.
    """
    emails = _runs_in_every_state(inbox)
    run_id = _run_id(emails["approved"])
    coding_id = _coding(emails["approved"]).id
    assert api_client.get(LIST).status_code == 401
    assert api_client.get(f"{LIST}/{run_id}").status_code == 401
    assert api_client.get(LIST).json() == {"detail": "Unauthorized"}

    for role in ROLES:
        client = inbox.world.client(role)
        assert len(_listed(client)["items"]) == 7, role
        assert _run(client, run_id)["outcome"] == "approved", role

    client = inbox.world.client("read_only")
    # Another company's run: its fixture's coding.
    set_company(two_companies.b.id)
    other = InvoiceCoding.objects.get(email_id=two_companies.b.email_id).id
    set_company(two_companies.a.id)
    not_runs = [
        f"invoice-coding:{other}",
        # An id of nothing.
        f"invoice-coding:{uuid4()}",
        # The id of a row that is not a coding.
        f"invoice-coding:{emails['approved']}",
        # Another shape: no kind, another kind, the kind as the schema
        # writes it, another case, and no id at all.
        str(coding_id),
        f"lender-questionnaire:{coding_id}",
        f"invoice_coding:{coding_id}",
        f"invoice-coding:{str(coding_id).upper()}",
        "invoice-coding:not-an-id",
        "invoice-coding:",
    ]
    for not_run in not_runs:
        response = client.get(f"{LIST}/{not_run}")
        assert response.status_code == 404, not_run
        assert response.json() == {"detail": "not found"}
    # And the list holds no run of the other company.
    assert f"invoice-coding:{other}" not in [
        item["id"] for item in _listed(client)["items"]
    ]
    as_b = ApiClient()
    assert as_b.login(two_companies.b.admin_email).status_code == 200
    assert [item["id"] for item in _listed(as_b)["items"]] == [
        f"board-report-draft:{two_companies.b.board_report_draft_id}",
        f"questionnaire-draft:{two_companies.b.questionnaire_draft_id}",
        f"invoice-coding:{other}",
    ]
    assert as_b.get(f"{LIST}/{run_id}").status_code == 404


@pytest.mark.django_db
def test_reading_the_runs_changes_nothing(inbox: Inbox) -> None:
    """protects=W-7 and rule 1: the two endpoints read; no row and no
    audit entry is written by either;
    fails_when=a request to either endpoint runs a statement that changes
    a row other than the session's, or a fenced table holds another row
    afterwards;
    no_claim=four runs; the session's own row is the one thing a read may
    touch.
    """
    emails = _runs_in_every_state(inbox)
    client = inbox.world.client("admin")
    run_ids = [_run_id(email_id) for email_id in emails.values()]
    set_company(inbox.company_id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    with CaptureQueriesContext(connection) as captured:
        _listed(client)
        _listed(client, limit=1)
        for run_id in run_ids:
            _run(client, run_id)
        assert client.get(f"{LIST}/invoice-coding:{uuid4()}").status_code == 404
    statements = [query["sql"] for query in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    assert all("django_session" in sql for sql in written), written
    set_company(inbox.company_id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries
    assert client.post(LIST, {}).status_code == 405
    assert client.post(f"{LIST}/{run_ids[0]}", {}).status_code == 405


# --- docs/specs/i2-a-next-step-in-the-inbox.md -----------------------------------


def _handled_on(email_id: UUID) -> str:
    """The day a person finished an email, in UTC, from the email's row of
    `email_handling`."""
    ((created_at,),) = run_sql(
        "SELECT created_at FROM email_handling WHERE email_id = %s", [email_id]
    )
    return str(created_at.astimezone(datetime.UTC).date())


@pytest.mark.django_db
def test_a_run_reads_as_its_email_once_a_person_finished_it(inbox: Inbox) -> None:
    """protects=I2-19 and work rule 5: a run of a coding reads as its email
    does once a person finished the email, and its last step says who did
    and on which day, from the email's row of `email_handling` and nothing
    else;
    fails_when=the run of a coding whose email a person set aside does not
    come to `set_aside`, or one whose email's bill a person recorded to
    `recorded_by_hand`, in the list or in its own reading; its steps do
    not end with the one step, with the person's email and the UTC day of
    the handling, in the state `done`; the step `code_invoice` before it
    is not as it was; the list's `detail` is not that step; a run whose
    email no person finished has such a step; the trail of a run is not
    what it was before the email was finished; or the list asks the
    database more often for twelve finished runs than for three;
    no_claim=codings made by the runner with the stand-in model; a manager
    and an accountant finish the emails; the two counts are made inside
    this test and compared with each other.
    """
    world = inbox.world
    manager, accountant = world.actors["manager"], world.actors["accountant"]
    emails = _runs_in_every_state(inbox)
    by_hand = inbox.take_in(number="GW-H2", bill_to="Property Manager")
    code_emails(inbox.company_id, [by_hand], StandInInvoiceModel())
    client = world.client("read_only")
    reason = "no association has the name on the Bill to line"
    aside_run, hand_run, decided_run = (
        _run_id(emails["needs_person"]),
        _run_id(by_hand),
        _run_id(emails["proposed"]),
    )
    trails = {run: _trail(client, run) for run in (aside_run, hand_run, decided_run)}
    before = {item["id"]: item for item in _listed(client)["items"]}
    assert before[aside_run]["outcome"] == before[hand_run]["outcome"] == "needs_person"

    # A person sets one aside, records the bill of the second, and records
    # the bill of a third whose proposal still waits.
    set_email_aside(emails["needs_person"], manager, "duplicate")
    record_by_hand(inbox, by_hand, accountant, "GW-H2")
    record_by_hand(inbox, emails["proposed"], manager, "GW-P-HAND")

    after = {item["id"]: item for item in _listed(client)["items"]}
    set_aside_step = _step(
        "set_email_aside",
        [world.emails["manager"], _handled_on(emails["needs_person"])],
        "done",
    )
    by_hand_step = _step(
        "record_by_hand", [world.emails["accountant"], _handled_on(by_hand)], "done"
    )
    decided_step = _step(
        "record_by_hand",
        [world.emails["manager"], _handled_on(emails["proposed"])],
        "done",
    )
    for run, outcome, last, number in (
        (aside_run, "set_aside", set_aside_step, "GW-H"),
        (hand_run, "recorded_by_hand", by_hand_step, "GW-H2"),
    ):
        # The list: the outcome, and the new step as its detail. Nothing
        # else of the row has moved.
        assert after[run] == {**before[run], "outcome": outcome, "detail": last}
        shown = _run(client, run)
        assert shown["outcome"] == outcome
        # The steps: what the email was and why the agent stopped, as they
        # were, and then what a person did.
        assert shown["steps"] == [
            _step("read_email", f"Invoice {number}", "done"),
            _step("code_invoice", reason, "flagged"),
            last,
        ]
    # A coding whose proposal still waits, and whose email a person
    # finished: the proposal's step waits as it did, and the new step is
    # the last.
    assert after[decided_run] == {
        **before[decided_run],
        "outcome": "recorded_by_hand",
        "detail": decided_step,
    }
    shown = _run(client, decided_run)
    assert shown["outcome"] == "recorded_by_hand"
    assert shown["steps"][-2:] == [_step("propose_bill", None, "waiting"), decided_step]
    assert [step["task"] for step in shown["steps"]] == [
        "read_email",
        "find_association",
        "find_vendor",
        "choose_account",
        "read_invoice",
        "propose_bill",
        "record_by_hand",
    ]
    # A run whose email no person finished has neither step, and reads as
    # it read.
    for state in ("approved", "rejected"):
        run = _run_id(emails[state])
        assert after[run] == before[run], state
        assert not {step["task"] for step in _run(client, run)["steps"]} & {
            "record_by_hand",
            "set_email_aside",
        }
    assert (
        after[_run_id(world.company.email_id)]
        == before[_run_id(world.company.email_id)]
    )
    # The trail is as it was: it holds the runner's calls and the entries
    # of the run's proposal, and not the person's commands.
    for run, trail in trails.items():
        assert _trail(client, run) == trail, run

    # The list asks as often for twelve finished runs as for three.
    def asked() -> tuple[int, int]:
        """How many finished runs the list holds, and how many statements
        it ran."""
        with CaptureQueriesContext(connection) as captured:
            items = _listed(client, limit=200)["items"]
        finished = [
            item
            for item in items
            if item["outcome"] in ("set_aside", "recorded_by_hand")
        ]
        assert all(
            item["detail"]["task"] in ("set_email_aside", "record_by_hand")
            for item in finished
        )
        return len(finished), len(captured.captured_queries)

    finished, of_three = asked()
    assert finished == 3
    more = [
        inbox.take_in(number=f"GW-M{number}", bill_to="Property Manager")
        for number in range(9)
    ]
    code_emails(inbox.company_id, more, StandInInvoiceModel())
    for position, email_id in enumerate(more):
        if position % 2:
            set_email_aside(email_id, accountant, "not_invoice")
        else:
            record_by_hand(inbox, email_id, world.admin, f"GW-M{position}")
    finished, of_twelve = asked()
    assert finished == 12
    assert of_three == of_twelve

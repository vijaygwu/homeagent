"""The endpoint that lists what the board report agent made of an
association's closed months (BR-8)."""

from typing import Any

import pytest

from actions.tests.world import ROLES, World, table_rows
from agents.report import draft_reports
from agents.report_model import StandInReportModel
from agents.tests.report_support import (
    Office,
    ScriptedReportModel,
    build_office,
    no_draft,
)
from conftest import ApiClient, TwoCompanies, executed
from ledger.tests.books import new_association
from ledger.tests.closing import close
from tenancy.context import set_company

JANUARY, FEBRUARY = "2025-01", "2025-02"
ITEM_KEYS = {
    "id",
    "period",
    "outcome",
    "disposition",
    "reason",
    "drafted_at",
    "model",
    "prompt_version",
    "note",
    "statements",
    "proposal_id",
    "status",
    "packet_made",
    "figures_changed",
}


def _path(office: Office) -> str:
    return f"/api/associations/{office.association_id}/board-report-drafts"


def _items(world: World, office: Office, role: str = "admin") -> list[dict[str, Any]]:
    response = world.client(role).get(_path(office))
    assert response.status_code == 200, response.content
    body = response.json()
    assert set(body) == {"association", "items"}
    assert body["association"]["id"] == str(office.association_id)
    items: list[dict[str, Any]] = body["items"]
    set_company(world.company.id)
    return items


def _draft(office: Office, month: str, model: Any = None) -> Any:
    (drafted,) = draft_reports(
        office.company_id,
        [(office.association_id, month)],
        model or StandInReportModel(),
    )
    return drafted


@pytest.mark.django_db
def test_the_drafts_of_an_association(world: World) -> None:
    """protects=a person sees what the agent made of each month, newest
    first, with the statements, what they rest on, and where the draft's
    proposal stands;
    fails_when=a field is missing or wrong, the order is another, or the
    status does not follow the proposal;
    no_claim=the stand-in model and a scripted refusal; one association.
    """
    office = build_office(world)
    assert _items(world, office) == []

    january = _draft(office, JANUARY)
    close(office.admin, office.association_id, FEBRUARY)
    february = _draft(office, FEBRUARY, ScriptedReportModel(no_draft("refused")))

    newest, older = _items(world, office)
    assert set(newest) == set(older) == ITEM_KEYS
    assert (newest["id"], older["id"]) == (
        str(february.draft_id),
        str(january.draft_id),
    )
    assert newest["period"] == {"label": FEBRUARY, "first_day": "2025-02-01"}
    assert older["period"] == {"label": JANUARY, "first_day": "2025-01-01"}

    # A month that needs a person: its reason, and nothing to decide.
    assert newest["outcome"] == "needs_person"
    assert newest["disposition"] == "refused"
    assert newest["reason"] == "The model refused to write this month's report."
    assert (newest["note"], newest["statements"], newest["proposal_id"]) == (
        None,
        [],
        None,
    )
    assert (newest["status"], newest["packet_made"], newest["figures_changed"]) == (
        None,
        False,
        False,
    )
    assert (newest["model"], newest["prompt_version"]) == ("scripted", "v-test")

    # A drafted month, as it was logged.
    stored = office.draft_of(JANUARY)
    assert stored is not None
    assert older["outcome"] == "drafted"
    assert (older["disposition"], older["reason"]) == (None, None)
    assert (older["model"], older["prompt_version"]) == ("stand-in", "stand-in")
    assert older["note"] == stored.note
    assert older["statements"] == stored.statements
    assert [one["kind"] for one in older["statements"]] == [
        "cash",
        "result",
        "over_budget",
        "over_budget",
        "owners",
        "bills_waiting",
    ]
    assert older["statements"][0]["figures"][0] == {
        "name": "cash.operating",
        "text": "Cash of the Operating fund at the month's end",
        "value": "4,900.00",
    }
    assert older["statements"][5]["bills"][0]["invoice_number"] == "R-1"
    assert older["statements"][5]["bills"][0]["invoice_date"] == "2025-01-15"
    assert older["proposal_id"] == str(january.proposal_id)
    # ISO 8601 in UTC with six microsecond digits.
    assert older["drafted_at"].endswith("Z") or older["drafted_at"].endswith("+00:00")
    assert len(older["drafted_at"].split(".")[1].rstrip("Z").split("+")[0]) == 6
    assert (older["status"], older["packet_made"], older["figures_changed"]) == (
        "pending",
        False,
        False,
    )

    # The status follows the proposal, and a packet of the month is seen.
    executed("approve_proposal", {"proposal_id": older["proposal_id"]}, office.admin)
    _, approved = _items(world, office)
    assert (approved["status"], approved["packet_made"]) == ("approved", True)
    assert approved["figures_changed"] is False


@pytest.mark.django_db
def test_a_rejected_draft_and_a_packet_made_by_hand(world: World) -> None:
    """`status` is `rejected` once the proposal is rejected; `packet_made`
    becomes true when a packet of the month is made by hand, while the
    draft still waits, and is false for another month's packet."""
    office = build_office(world)
    _draft(office, JANUARY)
    (item,) = _items(world, office)
    assert (item["status"], item["packet_made"]) == ("pending", False)

    close(office.admin, office.association_id, FEBRUARY)
    office.make_packet(FEBRUARY)
    (item,) = _items(world, office)
    assert item["packet_made"] is False
    office.make_packet(JANUARY, note="By hand.")
    (item,) = _items(world, office)
    assert (item["status"], item["packet_made"]) == ("pending", True)

    executed("reject_proposal", {"proposal_id": item["proposal_id"]}, office.admin)
    (item,) = _items(world, office)
    assert (item["status"], item["packet_made"]) == ("rejected", True)


@pytest.mark.django_db
def test_figures_changed(world: World) -> None:
    """protects=a person is told when the month's figures are no longer the
    ones a waiting draft was written from;
    fails_when=`figures_changed` stays false when a budget is adopted after
    a draft made without one, or is true for a draft that is not pending;
    no_claim=the two changes tried here: a budget adopted, a vendor
    renamed.
    """
    waiting = build_office(world, budget=False)
    decided = build_office(world, budget=False)
    for office in (waiting, decided):
        _draft(office, JANUARY)
        (item,) = _items(world, office)
        assert (item["status"], item["figures_changed"]) == ("pending", False)
    (proposal,) = decided.proposals()
    executed("reject_proposal", {"proposal_id": str(proposal.id)}, decided.admin)

    # A budget is adopted after the drafts.
    waiting.adopt_budget()
    decided.adopt_budget()
    (item,) = _items(world, waiting)
    assert (item["status"], item["figures_changed"]) == ("pending", True)
    # False for a draft that is not pending, whatever has changed.
    (item,) = _items(world, decided)
    assert (item["status"], item["figures_changed"]) == ("rejected", False)

    # A vendor of one of the month's bills renamed after a draft.
    renamed = build_office(world)
    _draft(renamed, JANUARY)
    executed(
        "update_vendor",
        {
            "vendor_id": str(next(iter(renamed.vendors.values()))),
            "name": "Renamed Vendor",
        },
        renamed.admin,
    )
    (item,) = _items(world, renamed)
    assert item["figures_changed"] is True


@pytest.mark.django_db
def test_who_reads_the_drafts(world: World, two_companies: TwoCompanies) -> None:
    """protects=the drafts are read by the staff of the company and by
    nobody else, and reading writes nothing;
    fails_when=a request with no session is answered, another company's
    association or one with no ledger is, a role is turned away, or a read
    changes a row;
    no_claim=an owner's session is covered by the test that takes the
    staff endpoints from the exported schema.
    """
    office = build_office(world)
    _draft(office, JANUARY)
    path = _path(office)

    assert ApiClient().get(path).status_code == 401
    # Every role reads it, a read-only member included, and gets the same.
    answers = []
    for role in ROLES:
        response = world.client(role).get(path)
        assert response.status_code == 200, role
        answers.append(response.json())
    assert all(answer == answers[0] for answer in answers)
    assert len(answers[0]["items"]) == 1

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
        response = client.get(f"/api/associations/{association_id}/board-report-drafts")
        assert response.status_code == 404, association_id
        assert response.json() == {"detail": "not found"}
    # The fixture's own draft, for its second association.
    fixture = client.get(
        f"/api/associations/{world.company.association_ids[1]}/board-report-drafts"
    ).json()
    assert [item["id"] for item in fixture["items"]] == [
        str(world.company.board_report_draft_id)
    ]
    assert fixture["association"]["name"] == "Alder Association 2"

    # Reading writes nothing, also when a waiting draft's sheet is built
    # again to see whether the figures changed.
    set_company(world.company.id)
    before = table_rows()
    assert client.get(path).status_code == 200
    set_company(world.company.id)
    assert table_rows() == before

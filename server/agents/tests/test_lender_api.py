"""The three read endpoints of the lender questionnaires (A6-17)."""

from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts, table_rows
from agents.api import questionnaire_status
from agents.questionnaire import draft_questionnaires
from agents.questionnaire_model import StandInQuestionnaireModel
from agents.tests.lender_support import (
    FINALIZE,
    LENDER,
    Desk,
    ScriptedQuestionnaireModel,
    answer,
    build_desk,
    drafted,
    figure_of,
    figure_source,
    found,
    no_draft,
    not_found,
    nothing,
    section_of,
    section_source,
)
from audit.api import iso_utc
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies, executed
from documents.tests.support import record, section
from ledger.tests.actors import system_actor
from ledger.tests.books import new_association
from tenancy.context import set_company
from world.questions import KINDS_BY_CODE

Json = dict[str, Any]

LIST = "/api/lender-questionnaires"
STATUSES = ("new", "drafted", "needs_person", "finalized")
RESERVE_CASH = KINDS_BY_CODE["F01"].wordings[0]


@pytest.fixture
def desk(world: World) -> Desk:
    return build_desk(world)


def listed(client: ApiClient, **query: Any) -> Any:
    response = client.get(LIST, query)
    assert response.status_code == 200, response.content
    return response.json()


def detail(client: ApiClient, questionnaire_id: UUID) -> Any:
    response = client.get(f"{LIST}/{questionnaire_id}")
    assert response.status_code == 200, response.content
    return response.json()


def one_of_each(desk: Desk) -> dict[str, UUID]:
    """A questionnaire in each state, taken in in this order, so that the
    last is the newest: new; drafted, with a pending proposal; one whose
    draft needs a person; one whose proposal was rejected; and one that is
    finalized. The fixture's own questionnaire, which is finalized, is
    older than all of them."""
    new = desk.take_in(["New?"])
    drafted_one = desk.take_in([RESERVE_CASH, "Drafted?"])
    handed = desk.take_in(["Handed over?"])
    rejected = desk.take_in([RESERVE_CASH, "Rejected?"])
    finalized = desk.take_in(["Finalized?"])
    draft_questionnaires(
        desk.company_id, [drafted_one, rejected], StandInQuestionnaireModel()
    )
    draft_questionnaires(
        desk.company_id, [handed], ScriptedQuestionnaireModel(no_draft("refused"))
    )
    proposal = desk.proposal_of(rejected)
    assert proposal is not None
    executed(
        "reject_proposal",
        {"proposal_id": str(proposal.id), "reason": "finalized with changes"},
        desk.world.actors["manager"],
    )
    assert desk.finalize(finalized, [not_found(1)]).outcome == "executed"
    return {
        "new": new,
        "drafted": drafted_one,
        "handed": handed,
        "rejected": rejected,
        "finalized": finalized,
    }


@pytest.mark.django_db
def test_the_list_filters_by_status_and_pages(desk: Desk) -> None:
    """The list returns the questionnaires newest first, each with its
    lender, its association, its home, how many questions it has and its
    status; filters by each of the four statuses; answers 422 to any other;
    and pages. The status is `drafted` for a pending proposal and
    `needs_person` for a rejected one."""
    ids = one_of_each(desk)
    client = desk.world.client("read_only")
    everything = listed(client)
    assert everything["next_cursor"] is None
    fixture = str(desk.world.company.questionnaire_id)
    assert [(item["id"], item["status"]) for item in everything["items"]] == [
        (str(ids["finalized"]), "finalized"),
        (str(ids["rejected"]), "needs_person"),
        (str(ids["handed"]), "needs_person"),
        (str(ids["drafted"]), "drafted"),
        (str(ids["new"]), "new"),
        (fixture, "finalized"),
    ]
    assert everything["items"][3] == {
        "id": str(ids["drafted"]),
        "received_date": "2025-02-10",
        # It came with no return-by day.
        "return_by": None,
        "lender_name": LENDER,
        "association": {
            "id": str(desk.association_id),
            "name": everything["items"][3]["association"]["name"],
        },
        "unit": {"id": str(desk.unit_ids[0]), "label": "101"},
        "question_count": 2,
        "status": "drafted",
    }
    assert everything["items"][3]["association"]["name"].startswith(
        "Ledger Association "
    )
    assert everything["items"][5]["unit"] == {
        "id": str(desk.world.company.unit_ids[1]),
        "label": "201",
    }

    # Each of the four statuses.
    by_status = {
        status: [item["id"] for item in listed(client, status=status)["items"]]
        for status in STATUSES
    }
    assert by_status == {
        "new": [str(ids["new"])],
        "drafted": [str(ids["drafted"])],
        "needs_person": [str(ids["rejected"]), str(ids["handed"])],
        "finalized": [str(ids["finalized"]), fixture],
    }
    for status in STATUSES:
        assert all(
            item["status"] == status for item in listed(client, status=status)["items"]
        )
    # Any other status, a limit out of bounds and a cursor that is none.
    for query in (
        {"status": "proposed"},
        {"status": "approved"},
        {"status": ""},
        {"limit": 0},
        {"limit": 201},
        {"cursor": "not-a-cursor"},
    ):
        assert client.get(LIST, query).status_code == 422, query

    # Pages of two, newest first, each following the cursor of the one
    # before.
    pages, cursor = [], None
    for _ in range(3):
        query = {"limit": 2} if cursor is None else {"limit": 2, "cursor": cursor}
        page = listed(client, **query)
        pages.append([item["id"] for item in page["items"]])
        cursor = page["next_cursor"]
    assert pages == [
        [str(ids["finalized"]), str(ids["rejected"])],
        [str(ids["handed"]), str(ids["drafted"])],
        [str(ids["new"]), fixture],
    ]
    assert cursor is None
    filtered = listed(client, status="needs_person", limit=1)
    assert [item["id"] for item in filtered["items"]] == [str(ids["rejected"])]
    again = listed(
        client, status="needs_person", limit=1, cursor=filtered["next_cursor"]
    )
    assert [item["id"] for item in again["items"]] == [str(ids["handed"])]
    assert again["next_cursor"] is None


@pytest.mark.django_db
def test_a_questionnaire_finalized_past_its_pending_proposal_is_finalized_only(
    desk: Desk,
) -> None:
    """A questionnaire that a person finalized directly while its draft's
    proposal still waits is listed under `finalized` and under no other
    status, and reads `finalized` in the list and on its own. A proposal
    can be left pending this way when the second call of "Finalize with
    changes" fails."""
    questionnaire_id = desk.take_in([RESERVE_CASH])
    draft_questionnaires(
        desk.company_id, [questionnaire_id], StandInQuestionnaireModel()
    )
    proposal = desk.proposal_of(questionnaire_id)
    assert proposal is not None
    client = desk.world.client("accountant")
    mine = str(questionnaire_id)

    def listed_under() -> dict[str, bool]:
        return {
            status: mine
            in [
                item["id"] for item in listed(client, status=status, limit=200)["items"]
            ]
            for status in STATUSES
        }

    # While the proposal waits and nothing is finalized: drafted.
    assert listed_under() == {
        "new": False,
        "drafted": True,
        "needs_person": False,
        "finalized": False,
    }
    assert desk.finalize(questionnaire_id, [not_found(1)]).outcome == "executed"
    proposal.refresh_from_db()
    assert proposal.status == "pending"
    # Finalized, and nothing else, with the proposal still pending.
    assert listed_under() == {
        "new": False,
        "drafted": False,
        "needs_person": False,
        "finalized": True,
    }
    for status in STATUSES:
        assert all(
            item["status"] == status
            for item in listed(client, status=status, limit=200)["items"]
        ), status
    everything = {item["id"]: item["status"] for item in listed(client)["items"]}
    assert everything[mine] == "finalized"
    shown = detail(client, questionnaire_id)
    assert shown["status"] == "finalized"
    assert shown["draft"]["proposal"]["status"] == "pending"


@pytest.mark.django_db
def test_a_drafted_questionnaire_with_its_sources(desk: Desk) -> None:
    """One questionnaire is returned with its questions, its status and its
    draft: the outcome, the month, the answers that were set aside, and the
    proposal's answers, each source turned into what a person can follow: a
    section with its document's title, its number and its heading and
    whether it is replaced now, a figure with its text, the value the
    answer was drafted from and whether the figure has changed.
    `documents_recorded_since` is false for a draft and true once a
    document of that association is recorded after it."""
    questions = ["Homes?", "Leasing?", "Rented?", "Litigation?", "Fee?"]
    questionnaire_id = desk.take_in(questions, unit_id=str(desk.unit_ids[1]))
    reply = drafted(
        answer(1, "3", section_source("D1", "2.2"), figure_source("units_total")),
        answer(2, "10", section_source("D3", "6.2")),
        answer(3, "1", figure_source("units_rented")),
        nothing(4),
        answer(5, "12"),
    )
    (done,) = draft_questionnaires(
        desk.company_id, [questionnaire_id], ScriptedQuestionnaireModel(reply)
    )
    client = desk.world.client("accountant")
    body = detail(client, questionnaire_id)
    draft = desk.draft_of(questionnaire_id)
    assert draft is not None and done.proposal_id is not None
    declaration = "Declaration of Desk Association"
    assert body == {
        "id": str(questionnaire_id),
        "received_date": "2025-02-10",
        # It came with no return-by day and no contact: the contact is
        # there all the same, with three nulls.
        "return_by": None,
        "contact": {"name": None, "email": None, "phone": None},
        "lender_name": LENDER,
        "association": body["association"],
        "unit": {"id": str(desk.unit_ids[1]), "label": "102"},
        "questions": questions,
        "status": "drafted",
        "draft": {
            "outcome": "proposed",
            "disposition": "drafted",
            "reason": None,
            "unusable": [{"question": 5, "rule": "uncited_value"}],
            "model": "scripted",
            "drafted_at": iso_utc(draft.created_at),
            "as_of": {"label": "2025-01", "last_day": "2025-01-31"},
            "documents_recorded_since": False,
            "proposal": {
                "id": str(done.proposal_id),
                "status": "pending",
                "answers": [
                    {
                        "question": 1,
                        "label": "supported",
                        "answer": "Answer 1.",
                        "value": "3",
                        "sources": [
                            {
                                "kind": "section",
                                "document_id": str(desk.declaration_id),
                                "title": declaration,
                                "number": "2.2",
                                "heading": "The Property: Homes",
                                "replaced": False,
                            },
                            {
                                "kind": "figure",
                                "figure": "units_total",
                                "text": "Homes in the association",
                                "value": "3",
                                "changed": False,
                            },
                        ],
                    },
                    {
                        "question": 2,
                        "label": "supported",
                        "answer": "Answer 2.",
                        "value": "10",
                        "sources": [
                            {
                                "kind": "section",
                                "document_id": str(desk.amendment_id),
                                "title": f"First Amendment to {declaration}",
                                "number": "6.2",
                                "heading": "Use Restrictions: Leasing",
                                "replaced": False,
                            }
                        ],
                    },
                    {
                        "question": 3,
                        "label": "needs_confirmation",
                        "answer": "Answer 3.",
                        "value": "1",
                        "sources": [
                            {
                                "kind": "figure",
                                "figure": "units_rented",
                                "text": "Homes lived in by someone who is not an owner",
                                "value": "1",
                                "changed": False,
                            }
                        ],
                    },
                    {
                        "question": 4,
                        "label": "not_found",
                        "answer": "Nothing given answers this question.",
                        "value": None,
                        "sources": [],
                    },
                    {
                        "question": 5,
                        "label": "not_found",
                        "answer": "No usable answer was drafted for this question.",
                        "value": None,
                        "sources": [],
                    },
                ],
            },
        },
        "answer_sheet": None,
    }
    assert body["association"] == {
        "id": str(desk.association_id),
        "name": body["association"]["name"],
    }

    # A document of another association recorded after the draft says
    # nothing about this one.
    record(desk.admin, desk.world.company.association_ids[0], kind="rules")
    assert (
        detail(client, questionnaire_id)["draft"]["documents_recorded_since"] is False
    )
    # A second amendment to the declaration, recorded after the draft,
    # replaces the first one's section; and a unit is added.
    record(
        desk.admin,
        desk.association_id,
        kind="amendment",
        title="Second Amendment to Declaration of Desk Association",
        effective_date="2024-01-01",
        amends=desk.declaration_id,
        sections=[section("6.2", "Use Restrictions: Leasing", "No home is leased.")],
    )
    desk.world.fresh_unit(desk.association_id)
    after = detail(client, questionnaire_id)
    assert after["draft"]["documents_recorded_since"] is True
    answers = after["draft"]["proposal"]["answers"]
    assert [source["replaced"] for source in answers[1]["sources"]] == [True]
    assert answers[0]["sources"][0]["replaced"] is False
    # The value is still the one the answer was drafted from, and the
    # figure is marked as changed; one that did not change is not.
    assert answers[0]["sources"][1] == {
        "kind": "figure",
        "figure": "units_total",
        "text": "Homes in the association",
        "value": "3",
        "changed": True,
    }
    assert answers[2]["sources"][0]["changed"] is False
    assert after["status"] == "drafted"
    # Everything else of the draft is as it was.
    assert {**after["draft"], "proposal": None, "documents_recorded_since": False} == {
        **body["draft"],
        "proposal": None,
    }


@pytest.mark.django_db
def test_a_finalized_sheet_reads_the_same_afterwards(desk: Desk) -> None:
    """An answer sheet is returned with who finalized it and its month, a
    section with its document's title and its heading and no `replaced`,
    and a figure with the text and the value stored when the sheet was
    finalized: it keeps that value after a unit record it counts is
    changed. The staff member's id and email are null for the system
    actor."""
    questionnaire_id = desk.take_in(["Homes?", "Rented?", "Quorum?"])
    manager = desk.world.actors["manager"]
    outcome = desk.finalize(
        questionnaire_id,
        [
            found(1, "3", figure_of("units_total", "3")),
            found(2, "1", figure_of("units_rented", "1"), label="needs_confirmation"),
            found(3, "25", section_of(desk.bylaws_id, "2.3")),
        ],
        manager,
    )
    assert outcome.outcome == "executed" and outcome.result is not None
    client = desk.world.client("manager")
    body = detail(client, questionnaire_id)
    sheet = desk.sheet_of(questionnaire_id)
    assert sheet is not None
    expected = {
        "id": outcome.result["answer_sheet_id"],
        "finalized_at": iso_utc(sheet.created_at),
        "finalized_by": {
            "type": "staff",
            "id": str(manager.id),
            "label": desk.world.emails["manager"],
        },
        "as_of": {"label": "2025-01", "last_day": "2025-01-31"},
        "answers": [
            {
                "question": 1,
                "label": "supported",
                "answer": "An answer.",
                "value": "3",
                "sources": [
                    {
                        "kind": "figure",
                        "figure": "units_total",
                        "text": "Homes in the association",
                        "value": "3",
                    }
                ],
            },
            {
                "question": 2,
                "label": "needs_confirmation",
                "answer": "An answer.",
                "value": "1",
                "sources": [
                    {
                        "kind": "figure",
                        "figure": "units_rented",
                        "text": "Homes lived in by someone who is not an owner",
                        "value": "1",
                    }
                ],
            },
            {
                "question": 3,
                "label": "supported",
                "answer": "An answer.",
                "value": "25",
                "sources": [
                    {
                        "kind": "section",
                        "document_id": str(desk.bylaws_id),
                        "title": "Bylaws of Desk Association",
                        "number": "2.3",
                        "heading": "Meetings of Owners: Quorum",
                    }
                ],
            },
        ],
        "company_name": desk.world.company.name,
        "deliveries": [],
    }
    assert body["answer_sheet"] == expected
    assert (body["status"], body["draft"]) == ("finalized", None)

    # Afterwards: a unit is added, the tenant of 102 moves out, and an
    # amendment replaces the section on the quorum. The sheet reads the
    # same.
    desk.world.fresh_unit(desk.association_id)
    executed(
        "set_residency",
        {
            "unit_id": str(desk.unit_ids[1]),
            "person_ids": [],
            "start_date": "2024-06-01",
        },
        desk.admin,
    )
    record(
        desk.admin,
        desk.association_id,
        kind="amendment",
        title="First Amendment to Bylaws of Desk Association",
        effective_date="2021-01-01",
        amends=desk.bylaws_id,
        sections=[section("2.3", "Meetings of Owners: Quorum", "A quorum of 30.")],
    )
    assert detail(client, questionnaire_id)["answer_sheet"] == expected

    # A sheet the system actor finalized has no staff member to name.
    by_system = desk.take_in(["One?"])
    assert (
        desk.finalize(by_system, [not_found(1)], system_actor(desk.company_id)).outcome
        == "executed"
    )
    assert detail(client, by_system)["answer_sheet"]["finalized_by"] == {
        "type": "system",
        "id": None,
        "label": None,
    }
    # The fixture's questionnaire: a draft that needs a person, and the
    # sheet the admin finalized, side by side.
    fixture = detail(client, desk.world.company.questionnaire_id)
    assert fixture["status"] == "finalized"
    assert (
        fixture["draft"]["outcome"],
        fixture["draft"]["disposition"],
        fixture["draft"]["reason"],
        fixture["draft"]["proposal"],
    ) == ("needs_person", "refused", "the model declined to answer", None)
    assert fixture["answer_sheet"]["finalized_by"]["label"] == (
        desk.world.company.admin_email
    )
    assert [one["label"] for one in fixture["answer_sheet"]["answers"]] == [
        "not_found",
        "not_found",
    ]


@pytest.mark.django_db
def test_a_questionnaire_that_needs_a_person(desk: Desk) -> None:
    """A questionnaire with no draft is `new`; one whose draft needs a
    person is `needs_person` with the draft's reason and no proposal; and
    one whose proposal was rejected is `needs_person` with the rejected
    proposal's answers to start from."""
    ids = one_of_each(desk)
    client = desk.world.client()
    new = detail(client, ids["new"])
    assert (new["status"], new["draft"], new["answer_sheet"]) == ("new", None, None)
    assert new["questions"] == ["New?"]

    handed = detail(client, ids["handed"])
    assert handed["status"] == "needs_person"
    assert (
        handed["draft"]["outcome"],
        handed["draft"]["disposition"],
        handed["draft"]["reason"],
        handed["draft"]["proposal"],
        handed["draft"]["unusable"],
    ) == (
        "needs_person",
        "refused",
        "The model refused to answer for this questionnaire.",
        None,
        [],
    )

    rejected = detail(client, ids["rejected"])
    assert rejected["status"] == "needs_person"
    assert rejected["draft"]["outcome"] == "proposed"
    assert rejected["draft"]["proposal"]["status"] == "rejected"
    assert [
        (one["label"], one["value"]) for one in rejected["draft"]["proposal"]["answers"]
    ] == [("supported", "9000.00"), ("not_found", None)]
    drafted_one = detail(client, ids["drafted"])
    assert drafted_one["draft"]["proposal"]["status"] == "pending"
    assert drafted_one["draft"]["model"] == "stand-in"


@pytest.mark.django_db
def test_the_endpoints_answer_staff_of_the_company_only(
    desk: Desk, two_companies: TwoCompanies
) -> None:
    """Each endpoint answers 401 without a session, 404 for another
    company's questionnaire or association and for an unknown one, and 200
    to each of the four roles."""
    questionnaire_id = desk.take_in()
    other = two_companies.b
    paths = [
        LIST,
        f"{LIST}/{questionnaire_id}",
        f"/api/associations/{desk.association_id}/questionnaire-options",
    ]
    anonymous = ApiClient()
    for path in paths:
        assert anonymous.get(path).status_code == 401, path
    for role in ROLES:
        client = desk.world.client(role)
        for path in paths:
            assert client.get(path).status_code == 200, (role, path)
    client = desk.world.client("manager")
    for path in (
        f"{LIST}/{other.questionnaire_id}",
        f"{LIST}/{uuid4()}",
        f"/api/associations/{other.association_ids[1]}/questionnaire-options",
        f"/api/associations/{uuid4()}/questionnaire-options",
    ):
        assert client.get(path).status_code == 404, path
    assert client.get(f"{LIST}/not-an-id").status_code == 422
    # The other company's own staff reads its own.
    set_company(other.id)
    theirs = ApiClient()
    assert theirs.login(other.admin_email).status_code == 200
    assert [item["id"] for item in listed(theirs)["items"]] == [
        str(other.questionnaire_id)
    ]
    assert theirs.get(f"{LIST}/{questionnaire_id}").status_code == 404
    set_company(desk.company_id)


@pytest.mark.django_db
def test_questionnaire_options(desk: Desk) -> None:
    """The options endpoint returns the association, every unit of it by
    label by code point and then by id, and its closed months, newest
    first; and an empty list of months for an association with no
    ledger."""
    client = desk.world.client("read_only")
    path = f"/api/associations/{desk.association_id}/questionnaire-options"
    first = client.get(path).json()
    assert first["closed_months"] == [{"label": "2025-01", "last_day": "2025-01-31"}]
    assert [unit["label"] for unit in first["units"]] == ["101", "102", "103"]
    assert first["association"]["id"] == str(desk.association_id)

    # Labels in code point order: digits, capitals, small letters.
    for label in ("b", "B", "9", "1000"):
        executed(
            "create_unit",
            {
                "association_id": str(desk.association_id),
                "label": label,
                "street": f"{label} Desk Way",
                "city": "Springfield",
                "postal_code": "00000",
            },
            desk.admin,
        )
    desk.close("2025-02")
    desk.close("2025-03")
    body = client.get(path).json()
    assert [unit["label"] for unit in body["units"]] == [
        "1000",
        "101",
        "102",
        "103",
        "9",
        "B",
        "b",
    ]
    assert body["units"][1] == {"id": str(desk.unit_ids[0]), "label": "101"}
    assert body["closed_months"] == [
        {"label": "2025-03", "last_day": "2025-03-31"},
        {"label": "2025-02", "last_day": "2025-02-28"},
        {"label": "2025-01", "last_day": "2025-01-31"},
    ]
    assert sorted(body) == ["association", "closed_months", "units"]

    # An association with no ledger, and with no unit.
    bare = new_association(desk.admin)
    empty = client.get(f"/api/associations/{bare}/questionnaire-options").json()
    assert (empty["association"]["id"], empty["units"], empty["closed_months"]) == (
        str(bare),
        [],
        [],
    )
    # The fixture's first association has a ledger and no closed month.
    open_books = desk.world.company.association_ids[0]
    assert (
        client.get(f"/api/associations/{open_books}/questionnaire-options").json()[
            "closed_months"
        ]
        == []
    )


def test_the_status_rule() -> None:
    """A questionnaire is `finalized` with an answer sheet, whatever its
    draft; otherwise `new` with no draft, `drafted` while its draft's
    proposal is pending, and `needs_person` in every other case."""
    for outcome in (None, "proposed", "needs_person"):
        for proposal in (None, "pending", "approved", "rejected"):
            assert questionnaire_status(True, outcome, proposal) == "finalized"
    assert questionnaire_status(False, None, None) == "new"
    assert questionnaire_status(False, "proposed", "pending") == "drafted"
    assert questionnaire_status(False, "proposed", "rejected") == "needs_person"
    assert questionnaire_status(False, "proposed", "approved") == "needs_person"
    assert questionnaire_status(False, "needs_person", None) == "needs_person"
    assert FINALIZE == "finalize_lender_questionnaire"


def _paged(client: ApiClient, **query: Any) -> list[str]:
    """The ids of every page of the list, one questionnaire to a page,
    following each cursor."""
    seen: list[str] = []
    cursor = None
    for _ in range(100):
        asked = dict(query, limit=1)
        if cursor is not None:
            asked["cursor"] = cursor
        page = listed(client, **asked)
        assert len(page["items"]) <= 1
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    return seen


@pytest.mark.django_db
def test_waiting_lists_the_questionnaires_that_are_not_finished(desk: Desk) -> None:
    """protects=U4-9: the lender questionnaires open on those that are not
    finished, the new ones, those to decide and those that need a person,
    and a finalized one is behind the choice;
    fails_when=`status=waiting` leaves out a questionnaire that is new,
    one whose draft waits, one whose draft needs a person or one whose
    draft's proposal was rejected; lists a finalized one, also one that was
    finalized while its draft's proposal still waits; an item reads another
    status than the endpoint of one questionnaire gives it, as `waiting`;
    a questionnaire is under both `waiting` and `finalized` or under
    neither; or a page of one loses a questionnaire or gives one twice;
    no_claim=seven questionnaires: one in each state of `one_of_each`, one
    finalized past its pending proposal, and the fixture's, which is
    finalized.
    """
    ids = one_of_each(desk)
    # Finalized by a person while its draft's proposal still waits.
    past = desk.take_in([RESERVE_CASH, "Past its proposal?"])
    draft_questionnaires(desk.company_id, [past], StandInQuestionnaireModel())
    proposal = desk.proposal_of(past)
    assert proposal is not None
    assert desk.finalize(past, [not_found(1), not_found(2)]).outcome == "executed"
    proposal.refresh_from_db()
    assert proposal.status == "pending"
    client = desk.world.client("read_only")

    waiting = listed(client, status="waiting")

    assert waiting["next_cursor"] is None
    # Newest first: the four that are not finished, each with its own
    # status and none with `waiting`.
    assert [(item["id"], item["status"]) for item in waiting["items"]] == [
        (str(ids["rejected"]), "needs_person"),
        (str(ids["handed"]), "needs_person"),
        (str(ids["drafted"]), "drafted"),
        (str(ids["new"]), "new"),
    ]
    for item in waiting["items"]:
        assert item["status"] == detail(client, UUID(item["id"]))["status"], item
    # Every questionnaire is under `waiting` or under `finalized`, and not
    # under both.
    everything = [item["id"] for item in listed(client)["items"]]
    assert len(everything) == 7
    finalized = [item["id"] for item in listed(client, status="finalized")["items"]]
    assert finalized == [
        str(past),
        str(ids["finalized"]),
        str(desk.world.company.questionnaire_id),
    ]
    not_finished = [item["id"] for item in waiting["items"]]
    assert set(not_finished) | set(finalized) == set(everything)
    assert not set(not_finished) & set(finalized)
    # Exactly the questionnaires the three statuses list.
    of_three = {
        item["id"]
        for status in ("new", "drafted", "needs_person")
        for item in listed(client, status=status)["items"]
    }
    assert of_three == set(not_finished)
    # With one questionnaire to a page the cursor gives each once, in that
    # order.
    assert _paged(client, status="waiting") == not_finished
    assert _paged(client) == everything
    # The value is `waiting` and no other spelling of it.
    for query in ({"status": "Waiting"}, {"status": "open"}, {"status": "all"}):
        assert client.get(LIST, query).status_code == 422, query


@pytest.mark.django_db
def test_the_list_under_waiting_reads_and_shows_one_company(
    desk: Desk, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=U4-10 and work rules 1, 6 and 7: the list of the
    questionnaires that are not finished reads, every staff role may read
    it, it shows nothing of another company, and it asks the database as
    often for a page of two as for a page of fifty;
    fails_when=`status=waiting` answers anything but 401 with no session or
    anything but 200 to one of the four roles, a request writes a row or an
    audit entry, a questionnaire of another company is listed, or a page of
    fifty runs more statements than a page of two;
    no_claim=company A with 54 questionnaires that are not finished, all
    of one association, and company B with none: its one is finalized; the
    two counts are made inside this test and compared with each other.
    """
    world = desk.world
    one_of_each(desk)
    for number in range(50):
        desk.take_in([f"Question {number}?"])
    assert api_client.get(LIST, {"status": "waiting"}).status_code == 401
    for role in ROLES:
        page = listed(world.client(role), status="waiting")
        assert len(page["items"]) == 50, role
        assert page["next_cursor"] is not None, role

    client = world.client("accountant")
    set_company(world.company.id)
    counts = table_counts()
    rows = table_rows()
    entries = AuditEntry.objects.count()

    def asked(limit: int) -> list[str]:
        """The statements one page of that size runs."""
        with CaptureQueriesContext(connection) as captured:
            page = listed(client, status="waiting", limit=limit)
        assert len(page["items"]) == limit
        return [entry["sql"] for entry in captured.captured_queries]

    of_two, of_fifty = asked(2), asked(50)
    assert len(of_two) == len(of_fifty)
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [
        sql for sql in (*of_two, *of_fifty) if sql.lstrip().upper().startswith(changing)
    ]
    # The session is the only thing a read may touch.
    assert all("django_session" in sql for sql in written), written
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows
    assert AuditEntry.objects.count() == entries

    # Company B holds one questionnaire, which is finalized: nothing of it
    # waits, and nothing of company A is shown to it.
    theirs = ApiClient()
    assert theirs.login(two_companies.b.admin_email).status_code == 200
    assert listed(theirs, status="waiting")["items"] == []
    assert [item["id"] for item in listed(theirs)["items"]] == [
        str(two_companies.b.questionnaire_id)
    ]
    assert len(_paged(client, status="waiting")) == 54

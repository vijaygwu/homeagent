"""The three read endpoints (D1-15, D1-16): the list of an association's
documents, one document with its sections and which amendment replaces
each, and the search over the sections.

Every document here is recorded in the test through `record_document`, on
an association of its own.
"""

import re
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World
from audit.api import iso_utc
from conftest import ApiClient, TwoCompanies
from documents import api
from documents.models import Document
from documents.tests.support import new_association, record, section, state
from tenancy.context import set_company
from tenancy.models import Association

MISSING = "01960000-0000-7000-8000-00000000dead"
NOT_FOUND = {"detail": "not found"}
ITEM_KEYS = {
    "id",
    "kind",
    "title",
    "effective_date",
    "amends_document_id",
    "amended_by",
    "section_count",
    "recorded_at",
}
HIT_KEYS = {"document_id", "title", "kind", "number", "heading", "snippet", "replaced"}


def list_path(association_id: UUID | str) -> str:
    return f"/api/associations/{association_id}/documents"


def search_path(association_id: UUID | str) -> str:
    return f"/api/associations/{association_id}/document-search"


def search(client: ApiClient, association_id: UUID, q: str) -> list[dict[str, Any]]:
    """The hits of a search that must answer 200."""
    response = client.get(search_path(association_id), {"q": q})
    assert response.status_code == 200, (q, response.content)
    assert set(response.json()) == {"items"}
    items: list[dict[str, Any]] = response.json()["items"]
    assert all(set(item) == HIT_KEYS for item in items)
    return items


def places(hits: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Where each hit is: the document's title and the section's number."""
    return [(hit["title"], hit["number"]) for hit in hits]


# --- D1-15: the list ------------------------------------------------------------


@pytest.mark.django_db
def test_the_list_holds_an_associations_documents_in_order(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """The list endpoint returns the association and its documents by the
    kind's place among the six, then date, then title by code point, each
    with its amendments in order, its number of sections and when it was
    recorded; and an empty list for an association with none."""
    admin, client = world.admin, clients["read_only"]
    association_id = new_association(admin)
    name = Association.objects.get(pk=association_id).name
    empty = client.get(list_path(association_id))
    assert empty.status_code == 200
    assert empty.json() == {
        "association": {"id": str(association_id), "name": name},
        "items": [],
    }

    # Recorded out of order. Two sets of rules of one day, whose titles
    # begin `a` and `B`: `B` comes first, by code point. Two declarations,
    # the older first. Three amendments of the first declaration: one of an
    # earlier day, and two of one day whose titles begin `a` and `B`.
    ids: dict[str, UUID] = {}

    def add(label: str, kind: str, day: str, sections: int = 1, **fields: Any) -> None:
        ids[label] = record(
            admin,
            association_id,
            kind=kind,
            title=fields.pop("title", f"{label} of Paper Lake"),
            effective_date=day,
            sections=[section(str(number)) for number in range(1, sections + 1)],
            **fields,
        )

    add("Reserve Study", "reserve_study", "2024-07-01")
    add("a set of rules", "rules", "2021-01-01", title="a set of rules")
    add("Second Declaration", "declaration", "2020-06-01")
    add("Declaration", "declaration", "2020-01-01", sections=3)
    add("B rules", "rules", "2021-01-01", title="B rules")
    add("Insurance", "insurance_summary", "2026-03-01", sections=2)
    add("Bylaws", "bylaws", "2020-01-01")
    declaration = ids["Declaration"]
    add("a later", "amendment", "2023-01-01", amends=declaration, title="a later one")
    add("Older", "amendment", "2022-01-01", amends=declaration)
    add("B first", "amendment", "2023-01-01", amends=declaration, title="B first")
    add("Of the bylaws", "amendment", "2021-05-05", amends=ids["Bylaws"])

    response = client.get(list_path(association_id))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"association", "items"}
    assert body["association"] == {"id": str(association_id), "name": name}
    items = body["items"]
    assert all(set(item) == ITEM_KEYS for item in items)
    assert [item["id"] for item in items] == [
        str(ids[label])
        for label in (
            "Declaration",
            "Second Declaration",
            "Bylaws",
            "B rules",
            "a set of rules",
            "Insurance",
            "Reserve Study",
            "Of the bylaws",
            "Older",
            "B first",
            "a later",
        )
    ]
    by_id = {item["id"]: item for item in items}
    first = by_id[str(declaration)]
    assert first == {
        "id": str(declaration),
        "kind": "declaration",
        "title": "Declaration of Paper Lake",
        "effective_date": "2020-01-01",
        "amends_document_id": None,
        # By date and then title, by code point: `B` before `a`.
        "amended_by": [str(ids[label]) for label in ("Older", "B first", "a later")],
        "section_count": 3,
        "recorded_at": first["recorded_at"],
    }
    # In UTC with six digits of microseconds, as the other endpoints write a
    # time: the row's own `created_at`.
    assert re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z", first["recorded_at"]
    )
    assert first["recorded_at"] == iso_utc(
        Document.objects.get(pk=declaration).created_at
    )
    assert by_id[str(ids["Bylaws"])]["amended_by"] == [str(ids["Of the bylaws"])]
    assert by_id[str(ids["Insurance"])]["section_count"] == 2
    for label in ("Second Declaration", "B rules", "Insurance", "Older", "a later"):
        assert by_id[str(ids[label])]["amended_by"] == [], label
    assert {
        label: by_id[str(ids[label])]["amends_document_id"]
        for label in ("Older", "B first", "a later", "Of the bylaws", "Bylaws")
    } == {
        "Older": str(declaration),
        "B first": str(declaration),
        "a later": str(declaration),
        "Of the bylaws": str(ids["Bylaws"]),
        "Bylaws": None,
    }
    assert [item["kind"] for item in items] == [
        "declaration",
        "declaration",
        "bylaws",
        "rules",
        "rules",
        "insurance_summary",
        "reserve_study",
        "amendment",
        "amendment",
        "amendment",
        "amendment",
    ]
    # The fixture's association has its own two, and none of these.
    fixture = client.get(list_path(world.company.association_ids[0])).json()["items"]
    assert [item["id"] for item in fixture] == [
        str(world.company.document_id),
        str(world.company.amendment_id),
    ]
    assert fixture[0]["amended_by"] == [str(world.company.amendment_id)]


# --- D1-15: one document, and what replaces a section -----------------------------


def replaced_by(client: ApiClient, document_id: UUID) -> dict[str, Any]:
    """Each section's `replaced_by`, by number, in the order returned."""
    response = client.get(f"/api/documents/{document_id}")
    assert response.status_code == 200, response.content
    return {
        entry["number"]: entry["replaced_by"] for entry in response.json()["sections"]
    }


@pytest.mark.django_db
def test_a_section_is_replaced_by_the_last_amendment_of_its_number(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """For a declaration with a section 4.3 and two amendments that each
    have a 4.3, the declaration's and the earlier amendment's both point to
    the later amendment, the later amendment's is null, and so is that of
    every section with another number. With the two amendments dated the
    same day and their titles beginning `a` and `B`, the one that begins
    `a` is the later one, which replaces. A search hit in a replaced
    section has `replaced` true and one in the later amendment false."""
    admin, client = world.admin, clients["accountant"]
    association_id = new_association(admin)
    declaration = record(
        admin,
        association_id,
        title="Declaration of Paper Lake",
        effective_date="2020-01-01",
        sections=[
            section("1.1", "Definitions: Terms", "What the words mean."),
            section("4.3", "Assessments: Late Fees", "A late fee of a small sum."),
            section("4.4", "Assessments: Interest", "No interest is charged."),
            section("9.1", "Enforcement: Fines", "Fines follow the rules."),
        ],
    )
    earlier = record(
        admin,
        association_id,
        kind="amendment",
        amends=declaration,
        title="First Amendment to Declaration of Paper Lake",
        effective_date="2021-06-01",
        sections=[
            section("4.3", "Assessments: Late Fees", "A late fee of a larger sum."),
            # A section the amendment adds, under a number the declaration
            # does not use: it replaces nothing.
            section("12.1", "Solar Panels", "Panels may be placed on a roof."),
        ],
    )
    later = record(
        admin,
        association_id,
        kind="amendment",
        amends=declaration,
        title="Second Amendment to Declaration of Paper Lake",
        effective_date="2022-06-01",
        sections=[
            section("9.1", "Enforcement: Fines", "Fines are set by the board."),
            section("4.3", "Assessments: Late Fees", "A late fee of the largest sum."),
        ],
    )
    # Another document of the association with a 4.3, and an amendment of
    # it with a 1.1: neither touches the declaration.
    bylaws = record(
        admin,
        association_id,
        kind="bylaws",
        title="Bylaws of Paper Lake",
        sections=[
            section("4.3", "Officers: Treasurer", "The treasurer keeps the funds.")
        ],
    )
    of_bylaws = record(
        admin,
        association_id,
        kind="amendment",
        amends=bylaws,
        title="First Amendment to Bylaws of Paper Lake",
        effective_date="2023-01-01",
        sections=[section("1.1", "Name", "The name is unchanged.")],
    )
    second = {
        "document_id": str(later),
        "title": "Second Amendment to Declaration of Paper Lake",
    }

    response = client.get(f"/api/documents/{declaration}")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == ITEM_KEYS | {"association_id", "sections"}
    assert body["association_id"] == str(association_id)
    assert (body["id"], body["kind"], body["section_count"]) == (
        str(declaration),
        "declaration",
        4,
    )
    assert body["amended_by"] == [str(earlier), str(later)]
    # The sections in position order, each with exactly these keys.
    assert all(
        set(entry) == {"number", "heading", "body", "replaced_by"}
        for entry in body["sections"]
    )
    assert [
        (entry["number"], entry["heading"], entry["body"]) for entry in body["sections"]
    ] == [
        ("1.1", "Definitions: Terms", "What the words mean."),
        ("4.3", "Assessments: Late Fees", "A late fee of a small sum."),
        ("4.4", "Assessments: Interest", "No interest is charged."),
        ("9.1", "Enforcement: Fines", "Fines follow the rules."),
    ]
    assert replaced_by(client, declaration) == {
        "1.1": None,
        "4.3": second,
        "4.4": None,
        "9.1": second,
    }
    # The earlier amendment's 4.3 is replaced by the later one; the section
    # it added is not. The later amendment's sections stand.
    assert replaced_by(client, earlier) == {"4.3": second, "12.1": None}
    assert replaced_by(client, later) == {"9.1": None, "4.3": None}
    assert client.get(f"/api/documents/{earlier}").json()["amended_by"] == []
    assert client.get(f"/api/documents/{earlier}").json()["amends_document_id"] == str(
        declaration
    )
    # The bylaws' 4.3 is not the declaration's.
    assert replaced_by(client, bylaws) == {"4.3": None}
    assert replaced_by(client, of_bylaws) == {"1.1": None}

    # A search hit in a replaced section says so, and one in the later
    # amendment does not.
    hits = {
        (hit["document_id"], hit["number"]): hit["replaced"]
        for hit in search(client, association_id, "late fee")
    }
    assert hits == {
        (str(declaration), "4.3"): True,
        (str(earlier), "4.3"): True,
        (str(later), "4.3"): False,
    }
    assert [hit["replaced"] for hit in search(client, association_id, "treasurer")] == [
        False
    ]
    assert [hit["replaced"] for hit in search(client, association_id, "panels")] == [
        False
    ]

    # Two more amendments, dated the same day, whose titles begin `a` and
    # `B`: by code point `B` comes first, so the one that begins `a` is the
    # later one, and it replaces.
    upper = record(
        admin,
        association_id,
        kind="amendment",
        amends=declaration,
        title="B amendment of the interest",
        effective_date="2024-01-01",
        sections=[section("4.4", "Assessments: Interest", "Interest at a low rate.")],
    )
    lower = record(
        admin,
        association_id,
        kind="amendment",
        amends=declaration,
        title="a amendment of the interest",
        effective_date="2024-01-01",
        sections=[section("4.4", "Assessments: Interest", "Interest at a high rate.")],
    )
    listed = client.get(list_path(association_id)).json()["items"]
    assert [item["id"] for item in listed if item["kind"] == "amendment"] == [
        str(earlier),
        str(later),
        str(of_bylaws),
        str(upper),
        str(lower),
    ]
    assert listed[0]["amended_by"] == [str(earlier), str(later), str(upper), str(lower)]
    by_lower = {"document_id": str(lower), "title": "a amendment of the interest"}
    assert replaced_by(client, declaration)["4.4"] == by_lower
    assert replaced_by(client, upper) == {"4.4": by_lower}
    assert replaced_by(client, lower) == {"4.4": None}
    assert {
        (hit["document_id"], hit["replaced"])
        for hit in search(client, association_id, "interest")
    } == {(str(declaration), True), (str(upper), True), (str(lower), False)}


@pytest.mark.django_db
def test_the_endpoints_answer_staff_of_the_company_only(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """Each endpoint answers 401 without a session, 404 for another
    company's association or document and for an unknown one, 422 for an id
    that is not one, and 200 to each of the four roles."""
    company, other = world.company, two_companies.b
    association_id, document_id = company.association_ids[0], company.document_id
    paths = [
        (list_path(association_id), None),
        (f"/api/documents/{document_id}", None),
        (search_path(association_id), {"q": "leash"}),
    ]
    signed_out = ApiClient()
    for path, query in paths:
        assert signed_out.get(path, query).status_code == 401, path
        for role in ROLES:
            assert clients[role].get(path, query).status_code == 200, (role, path)
    for path, query in (
        (list_path(other.association_ids[0]), None),
        (list_path(MISSING), None),
        (f"/api/documents/{other.document_id}", None),
        (f"/api/documents/{MISSING}", None),
        (search_path(other.association_ids[0]), {"q": "leash"}),
        (search_path(MISSING), {"q": "leash"}),
    ):
        response = clients["admin"].get(path, query)
        assert response.status_code == 404, path
        assert response.json() == NOT_FOUND
    for path, query in (
        (list_path("not-an-id"), None),
        ("/api/documents/not-an-id", None),
        (search_path("not-an-id"), {"q": "leash"}),
    ):
        assert clients["admin"].get(path, query).status_code == 422, path
    # None of them takes a POST.
    for path, _ in paths:
        assert clients["admin"].post(path, {}).status_code == 405, path


# --- D1-16: search ----------------------------------------------------------------


@pytest.mark.django_db
def test_search_finds_and_ranks(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=a person finds the section that speaks of what they typed;
    fails_when=a match is missed, another association's text is found, or
    the order is unstable;
    no_claim=English only; small documents.
    """
    admin, client = world.admin, clients["manager"]
    association_id = new_association(admin)
    rules = record(
        admin,
        association_id,
        kind="rules",
        title="Rules of Paper Lake",
        sections=[
            section("1", "Pets", "Residents may keep pets. Dogs stay on a leash."),
            section("2", "Small Animals", "Cats and other small pets stay indoors."),
            section("3", "Parking", "Each home has a marked space for one vehicle."),
            section("4", "Trash", "Bins go out the evening before collection."),
            section(
                "5",
                "Gate",
                "The gate closes at night. The gate code is changed by the "
                "manager, and the gate is never propped open.",
            ),
            section("6", "Guests", "A guest enters through the gate with a resident."),
            section("7", "Vehicles", "A space marked for visitors is for visitors."),
            section("8", "Bicycles", "Racks stand beside the mail room."),
        ],
    )
    title = "Rules of Paper Lake"

    # A word of one section's body finds that section, whatever its form.
    assert places(search(client, association_id, "collection")) == [(title, "4")]
    assert places(search(client, association_id, "COLLECTIONS")) == [(title, "4")]
    assert places(search(client, association_id, "  leash \n")) == [(title, "1")]
    # A word of a heading finds it; the snippet is of the body and, since
    # the body holds no matched word, has no marker.
    (hit,) = search(client, association_id, "bicycles")
    assert hit == {
        "document_id": str(rules),
        "title": title,
        "kind": "rules",
        "number": "8",
        "heading": "Bicycles",
        "snippet": "Racks stand beside the mail room.",
        "replaced": False,
    }
    # A hit's snippet holds a word of the body that matched between the
    # markers, in the form the body writes it.
    (hit,) = search(client, association_id, "leash")
    assert "[[leash]]" in hit["snippet"]
    assert hit["snippet"].replace("[[", "").replace("]]", "") in (
        "Residents may keep pets. Dogs stay on a leash."
    )
    (hit,) = search(client, association_id, "dog")
    assert "[[Dogs]]" in hit["snippet"]

    # Both words: only the sections with both. `pets -dogs` leaves out the
    # section with both words.
    assert places(search(client, association_id, "pets")) == [
        (title, "1"),
        (title, "2"),
    ]
    assert places(search(client, association_id, "pets dogs")) == [(title, "1")]
    assert places(search(client, association_id, "pets -dogs")) == [(title, "2")]
    assert places(search(client, association_id, "dogs or cats")) == [
        (title, "1"),
        (title, "2"),
    ]
    # A quoted phrase finds only the section with those words side by side:
    # sections 3 and 7 both hold `marked` and `space`.
    assert places(search(client, association_id, "marked space")) == [
        (title, "3"),
        (title, "7"),
    ]
    assert places(search(client, association_id, '"marked space"')) == [(title, "3")]
    assert places(search(client, association_id, '"space marked"')) == [(title, "7")]
    # The best match comes first. Here that is also the order of the
    # document: the section that says `gate` three times stands before the
    # one that says it once.
    assert places(search(client, association_id, "gate")) == [
        (title, "5"),
        (title, "6"),
    ]
    # With a declaration, which the list puts before the rules: its second
    # section says `gate` most often and comes first of all, before its own
    # first section; the rules' fifth section is next; and the two sections
    # that say it once, whose ranks are equal, come in the list's order.
    record(
        admin,
        association_id,
        kind="declaration",
        title="Declaration of Paper Lake",
        sections=[
            section("1.1", "Entrance", "Visitors use the gate."),
            section(
                "1.2",
                "Gate",
                "The gate, the gate house and the gate arm belong to the gate.",
            ),
        ],
    )
    assert places(search(client, association_id, "gate")) == [
        ("Declaration of Paper Lake", "1.2"),
        (title, "5"),
        ("Declaration of Paper Lake", "1.1"),
        (title, "6"),
    ]
    # Nothing is found for a word no section holds.
    assert search(client, association_id, "zeppelin") == []

    # A section of another association of the same company, and one of
    # another company, is never found: the fixture's sections hold `leash`
    # and `cat`, and this association's search returns only its own.
    for q in ("leash", "cat", "community"):
        for hit in search(client, association_id, q):
            assert hit["title"] in (title, "Declaration of Paper Lake"), (q, hit)
    assert places(search(client, world.company.association_ids[0], "leash")) == [
        ("Declaration of Alder Association 1", "2")
    ]
    assert search(client, world.company.association_ids[1], "leash") == []


@pytest.mark.django_db
def test_equal_ranks_come_in_the_lists_order_and_twenty_at_most(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """Equal ranks come in the list's order of documents, which is kind,
    date and title by code point, and then by position: two amendments of
    one day come by title. 21 matching sections return 20."""
    admin, client = world.admin, clients["admin"]
    association_id = new_association(admin)
    same = section("1", "Storage", "Bicycles are kept in the rack.")

    def add(title: str, kind: str, day: str, **fields: Any) -> UUID:
        return record(
            admin,
            association_id,
            kind=kind,
            title=title,
            effective_date=day,
            sections=fields.pop(
                "sections", [same, section("2"), {**same, "number": "3"}]
            ),
            **fields,
        )

    # Recorded in an order that is none of the orders below.
    add("Rules, newer", "rules", "2022-01-01")
    declaration = add("Declaration", "declaration", "2020-01-01")
    add("a amendment", "amendment", "2023-01-01", amends=declaration)
    add("Rules, older", "rules", "2021-01-01")
    add("B amendment", "amendment", "2023-01-01", amends=declaration)
    add("Bylaws", "bylaws", "2024-01-01")
    add("Earlier amendment", "amendment", "2022-06-01", amends=declaration)
    hits = search(client, association_id, "bicycle rack")
    assert places(hits) == [
        (title, number)
        for title in (
            "Declaration",
            "Bylaws",
            "Rules, older",
            "Rules, newer",
            "Earlier amendment",
            "B amendment",
            "a amendment",
        )
        for number in ("1", "3")
    ]
    # Asked again, the order is the same.
    assert search(client, association_id, "bicycle rack") == hits

    # 21 sections that match return 20: the first twenty of the order.
    crowded = new_association(admin)
    record(
        admin,
        crowded,
        title="Twenty-one",
        sections=[
            section(str(number), "Storage", "Bicycles are kept in the rack.")
            for number in range(1, 22)
        ],
    )
    hits = search(client, crowded, "bicycles")
    assert [hit["number"] for hit in hits] == [str(number) for number in range(1, 21)]


@pytest.mark.django_db
def test_search_query_rules(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """`q` empty, missing, of spaces only, of 201 characters or holding a
    NUL character answers 422, for an unknown association as well. For a
    `q` that passes those checks the association is settled first: `the`
    answers 404 for an unknown association and for another company's. A
    `q` that asks for no word answers 200 with no items."""
    admin, client = world.admin, clients["admin"]
    association_id = new_association(admin)
    record(
        admin,
        association_id,
        title="Rules of Paper Lake",
        kind="rules",
        sections=[
            section("1", "Pets", "Dogs and cats are welcome."),
            section("2", "Birds", "The birds sing, and no cats may chase them."),
            section("3", "Fish", "A pond is kept for the fish."),
        ],
    )
    other = two_companies.b.association_ids[0]
    for target in (association_id, UUID(MISSING), other):
        for query in (
            {},
            {"q": ""},
            {"q": "   "},
            {"q": " \t\n "},
            {"q": "x" * 201},
            {"q": "pets\x00"},
            {"q": "\x00"},
        ):
            response = client.get(search_path(target), query)
            assert response.status_code == 422, (target, query)
    # 200 characters are taken, and so are 200 with white space around.
    assert search(client, association_id, "x" * 200) == []
    assert search(client, association_id, f"  {'x' * 200}  ") == []
    # The association is settled before anything is answered.
    for target in (UUID(MISSING), other):
        for q in ("the", "-dogs", "pets", "x" * 200):
            response = client.get(search_path(target), {"q": q})
            assert response.status_code == 404, (target, q)
            assert response.json() == NOT_FOUND

    # A `q` that asks for no word answers no items: a stop word, a word
    # that is only ruled out, which would otherwise match every section
    # without it, and the two together.
    for q in ("the", "-dogs", "the -dogs", "-dogs or cats", "and or the", "-", "!!"):
        assert search(client, association_id, q) == [], q
    # With a word to look for, ruling one out works.
    assert [hit["number"] for hit in search(client, association_id, "cats -dogs")] == [
        "2"
    ]
    assert [hit["number"] for hit in search(client, association_id, "cats")] == [
        "1",
        "2",
    ]


HOSTILE = (
    "'; DROP TABLE document; --",
    '"',
    "pets'); DELETE FROM document_section; SELECT ('",
    "%s %(q)s {0} \\ $1 :* <-> & | ! ( )",
    "<script>alert(1)</script>",
    "]] [[ pets",
)


@pytest.mark.django_db
def test_search_takes_any_text(world: World, clients: dict[str, ApiClient]) -> None:
    """protects=any typed text is only ever a search;
    fails_when=a query string changes a row or breaks the endpoint;
    no_claim=three hostile strings.
    """
    admin, client = world.admin, clients["read_only"]
    association_id = new_association(admin)
    record(
        admin,
        association_id,
        kind="rules",
        title="Rules of Paper Lake",
        sections=[
            section("1", "Pets", "Pets are welcome. DROP by the office to register."),
            section("2", "Tables", "A picnic table stands by the pond."),
        ],
    )
    before = state()
    for q in HOSTILE:
        hits = search(client, association_id, q)
        # No items, or plain hits of this association's own sections.
        assert all(hit["title"] == "Rules of Paper Lake" for hit in hits), q
        assert all(hit["number"] in ("1", "2") for hit in hits), q
        set_company(world.company.id)
        assert state() == before, q
    # The first of them does find the section that holds its words.
    assert places(search(client, association_id, HOSTILE[0])) == []
    assert places(search(client, association_id, "drop table")) == []
    assert places(search(client, association_id, "drop office")) == [
        ("Rules of Paper Lake", "1")
    ]
    assert search(client, association_id, '"') == []


@pytest.mark.django_db
def test_search_reads_the_sections_with_one_statement(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """Exactly one SQL statement reads `document_section` in a search, with
    `q` passed as a parameter and never written into the statement."""
    client = clients["admin"]
    association_id = world.company.association_ids[0]
    marker = f"needle{uuid4().hex}"
    for q, hits in (("leash", 1), (marker, 0), ("the", 0)):
        with CaptureQueriesContext(connection) as captured:
            assert len(search(client, association_id, q)) == hits
        reading = [
            query["sql"]
            for query in captured.captured_queries
            if "document_section" in query["sql"]
        ]
        assert len(reading) == 1, reading
        # Whether the association exists is asked by a statement before it.
        asked = [query["sql"] for query in captured.captured_queries]
        assert any(
            'FROM "association"' in sql for sql in asked[: asked.index(reading[0])]
        )
    # The text asked for is a parameter of the statement, not a part of it.
    assert api._SEARCH_SQL.count("%s") == 4
    assert "websearch_to_tsquery('english', %s)" in api._SEARCH_SQL
    assert "StartSel=[[, StopSel=]]" in api._SEARCH_SQL


def test_the_search_orders_titles_by_code_point_whatever_the_database() -> None:
    """Everywhere the search statement orders or compares by a title, it
    names the collation "C". The test database's own collation already
    orders by code point, so no row can show the difference there and the
    statement is read instead: a deliberate break that dropped the
    collation from the order was caught by no other test."""
    sql = api._SEARCH_SQL
    ordered = sql.split("ORDER BY", 1)[1]
    assert 'document.title COLLATE "C",\n         section.position' in ordered
    compared = sql.split("EXISTS (", 1)[1].split("FROM document_section section")[0]
    assert '(amendment.effective_date, amendment.title COLLATE "C")' in compared
    assert '(document.effective_date, document.title COLLATE "C")' in compared
    # The one other mention of a title is the column the statement returns.
    assert len(re.findall(r"\btitle\b", sql)) == 4
    assert len(re.findall(r'\btitle COLLATE "C"', sql)) == 3

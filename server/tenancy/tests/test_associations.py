"""GET /api/associations: scoped to the company, paged by cursor."""

import pytest
from django.db import transaction

from accounts.bootstrap import create_company, create_staff
from conftest import PASSWORD, ApiClient, TwoCompanies
from tenancy.api import encode_cursor
from tenancy.context import set_company
from tenancy.models import Association, Unit


@pytest.mark.django_db
def test_associations_scoped_to_company(two_companies: TwoCompanies) -> None:
    """A staff user gets their own company's two associations and no others."""
    for company in (two_companies.a, two_companies.b):
        client = ApiClient()
        assert client.login(company.admin_email).status_code == 200

        me = client.get("/api/me")
        assert me.status_code == 200
        assert me.json()["company"] == {"id": str(company.id), "name": company.name}

        response = client.get("/api/associations")
        assert response.status_code == 200
        body = response.json()
        assert body["next_cursor"] is None
        assert {item["id"] for item in body["items"]} == {
            str(association_id) for association_id in company.association_ids
        }


@pytest.mark.django_db
def test_association_items_carry_unit_count(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """Each item is {id, name, kind, state, unit_count}, counting its own units."""
    a = two_companies.a
    set_company(a.id)
    for label in ("102", "103"):
        Unit.objects.create(
            company_id=a.id,
            association_id=a.association_ids[0],
            label=label,
            street=f"{label} Alder Way",
            city="Springfield",
            postal_code="00000",
        )
    assert api_client.login(a.admin_email).status_code == 200

    assert api_client.get("/api/associations").json() == {
        "items": [
            {
                "id": str(a.association_ids[0]),
                "name": "Alder Association 1",
                "kind": "hoa",
                "state": "TX",
                "unit_count": 3,
            },
            {
                "id": str(a.association_ids[1]),
                "name": "Alder Association 2",
                "kind": "condo",
                "state": "FL",
                "unit_count": 1,
            },
        ],
        "next_cursor": None,
    }


@pytest.mark.django_db
def test_associations_requires_session(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """Without a session the list answers 401 with Ninja's default body."""
    response = api_client.get("/api/associations")
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}


@pytest.mark.django_db
def test_every_role_can_read(two_companies: TwoCompanies) -> None:
    """All four staff roles may call every GET."""
    a = two_companies.a
    emails = {"admin": a.admin_email}
    for role in ("manager", "accountant", "read_only"):
        emails[role] = f"{role}@alder.example.com"
        create_staff(a.id, emails[role], role, PASSWORD)
    set_company(None)

    for role, email in emails.items():
        client = ApiClient()
        login = client.login(email)
        assert login.status_code == 200, role
        assert login.json()["role"] == role
        assert client.get("/api/me").status_code == 200, role
        listing = client.get("/api/associations")
        assert listing.status_code == 200, role
        assert len(listing.json()["items"]) == 2, role


def _company_with_associations(count: int) -> tuple[str, list[str]]:
    """A new company with `count` associations, inserted out of name order."""
    email = "admin@paging.example.com"
    with transaction.atomic():
        company_id, _ = create_company("Paging Management", email, PASSWORD)
        names = [f"Paging Association {number:03d}" for number in range(count)]
        # 37 is coprime with 120, so this visits every index once, shuffled.
        for step in range(count):
            Association.objects.create(
                company_id=company_id,
                name=names[(step * 37) % count],
                kind="hoa",
                state="TX",
            )
    set_company(None)
    return email, names


@pytest.mark.django_db
def test_association_paging(two_companies: TwoCompanies, api_client: ApiClient) -> None:
    """protects=paging returns every row once, in order;
    fails_when=a row repeats or is skipped, or the last cursor is not null;
    no_claim=120 rows only.
    """
    email, names = _company_with_associations(120)
    assert len(set(names)) == 120
    assert api_client.login(email).status_code == 200

    pages = []
    query: dict[str, object] = {"limit": 50}
    for _ in range(3):
        response = api_client.get("/api/associations", query)
        assert response.status_code == 200
        pages.append(response.json())
        query = {"limit": 50, "cursor": pages[-1]["next_cursor"]}

    assert [len(page["items"]) for page in pages] == [50, 50, 20]
    assert pages[0]["next_cursor"] is not None
    assert pages[1]["next_cursor"] is not None
    assert pages[2]["next_cursor"] is None

    seen = [item for page in pages for item in page["items"]]
    assert [item["name"] for item in seen] == names
    assert len({item["id"] for item in seen}) == 120

    # The cursor is the documented encoding of the last row returned.
    last = pages[0]["items"][-1]
    assert pages[0]["next_cursor"] == encode_cursor(last["name"], last["id"])


@pytest.mark.django_db
def test_default_limit_is_fifty_and_empty_cursor_is_absent(
    two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """No limit means 50 rows; `cursor=` with no value means the first page."""
    email, names = _company_with_associations(60)
    assert api_client.login(email).status_code == 200

    default = api_client.get("/api/associations").json()
    assert [item["name"] for item in default["items"]] == names[:50]
    assert default["next_cursor"] is not None

    empty_cursor = api_client.get("/api/associations", {"cursor": ""})
    assert empty_cursor.status_code == 200
    assert empty_cursor.json() == default

    everything = api_client.get("/api/associations", {"limit": 200}).json()
    assert len(everything["items"]) == 60
    assert everything["next_cursor"] is None


@pytest.mark.django_db
@pytest.mark.parametrize(
    "query_string",
    [
        "limit=0",
        "limit=201",
        "limit=abc",
        "cursor=%%%",
        "cursor=bm90IGpzb24",
        "cursor=WyJvbmx5LW9uZSJd",
    ],
)
def test_bad_limit_or_cursor_is_422(
    two_companies: TwoCompanies, api_client: ApiClient, query_string: str
) -> None:
    """A limit outside 1 to 200, or a cursor that does not decode, is 422."""
    assert api_client.login(two_companies.a.admin_email).status_code == 200
    response = api_client.client.get(f"/api/associations?{query_string}")
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)

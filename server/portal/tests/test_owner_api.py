"""What an owner sees (P1-14 to P1-17): the units they own today, what each
owes, and each unit's charges and payments from the day their ownership
began; and what staff see of the owners of an association (P1-19)."""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.tests.world import ROLES, World
from audit.api import iso_utc
from conftest import PASSWORD, ApiClient, TwoCompanies, executed
from ledger.models import Fund
from ledger.tests.books import Books, new_association, new_books, set_up_payload
from ledger.tests.documents import bill, day, pay, payment_payload
from portal import api as portal_api
from portal.balances import ActivityItem, UnitFigures, unit_activity, unit_figures
from portal.models import PortalInvite
from portal.ownership import units_owned_today
from portal.tests.support import (
    LONG_AGO,
    NOT_FOUND,
    OTHER_PASSWORD,
    UNAUTHORIZED,
    Owner,
    activate,
    insert_invite,
    invite,
    new_email,
    new_owner,
    new_person,
    read_today,
    set_access,
    set_owners,
    signed_in,
    signed_up,
    token_of,
)
from tenancy.context import set_company
from tenancy.models import Association, Person, Unit

Json = dict[str, Any]


def _units(client: ApiClient) -> Json:
    response = client.get("/api/portal/units")
    assert response.status_code == 200, response.content
    body: Json = response.json()
    assert set(body) == {"as_of", "items"}
    return body


def _by_unit(client: ApiClient) -> dict[str, Json]:
    return {item["unit"]["id"]: item for item in _units(client)["items"]}


def _activity(client: ApiClient, unit_id: UUID, limit: int | None = None) -> list[Json]:
    """Every item of a unit's activity, following the cursor from page to
    page. With `limit`, every page but the last holds exactly that many."""
    items: list[Json] = []
    cursor = None
    for _ in range(200):
        query: Json = {}
        if limit is not None:
            query["limit"] = limit
        if cursor is not None:
            query["cursor"] = cursor
        response = client.get(f"/api/portal/units/{unit_id}/activity", query)
        assert response.status_code == 200, response.content
        body = response.json()
        assert set(body) == {"items", "next_cursor"}
        for item in body["items"]:
            assert set(item) == {"date", "kind", "description", "amount_cents"}
            assert item["amount_cents"] > 0
        items += body["items"]
        cursor = body["next_cursor"]
        if cursor is None:
            return items
        assert limit is not None and len(body["items"]) == limit
    raise AssertionError("the activity never ended")


def _assert_adds_up(client: ApiClient) -> None:
    """For every unit the owner sees: the balance brought forward, plus the
    charges listed on all pages, less the payments listed, is the balance."""
    for item in _units(client)["items"]:
        listed = _activity(client, UUID(item["unit"]["id"]), limit=3)
        charges = sum(i["amount_cents"] for i in listed if i["kind"] == "charge")
        payments = sum(i["amount_cents"] for i in listed if i["kind"] == "payment")
        assert (
            item["brought_forward_cents"] + charges - payments == item["balance_cents"]
        ), item
        # And listed as the page reads them: newest first.
        assert [i["date"] for i in listed] == sorted(
            (i["date"] for i in listed), reverse=True
        )


def _owner_of(world: World, unit_ids: list[UUID], email: str | None = None) -> Owner:
    """A new person who owns every unit of `unit_ids`, alone, since LONG_AGO,
    with a login. The company is left set to the world's."""
    email = email or new_email()
    person_id = new_person(world.admin, email)
    for unit_id in unit_ids:
        set_owners(world.admin, unit_id, [person_id])
    owner = Owner(person_id, email, unit_ids[0], world.company.id)
    signed_up(world, owner)
    set_company(world.company.id)
    return owner


def _pay(world: World, unit_id: UUID, received: str, cents: int, method: str) -> None:
    executed(
        "record_owner_payment",
        payment_payload(unit_id, received, cents, method=method),
        world.admin,
    )


# --- P1-14: the units an owner sees --------------------------------------------------


@pytest.mark.django_db
def test_owner_sees_only_homes_owned_today(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=an owner sees the homes they own today and no other;
    fails_when=a former, future, rented or foreign unit is listed, or a 404
    differs by reason;
    no_claim=four kinds of unit that must not show.
    """
    admin = world.admin
    today = read_today()
    first, second = world.company.association_ids
    person_id = new_person(admin, new_email("seer"))
    partner = new_person(admin, new_email("partner"))
    stranger = new_person(admin)

    # Owned today: alone, together with someone else, and in a second
    # association.
    alone = world.fresh_unit(first)
    shared = world.fresh_unit(first)
    elsewhere = world.fresh_unit(second)
    set_owners(admin, alone, [person_id])
    set_owners(admin, shared, [partner, person_id])
    set_owners(admin, elsewhere, [person_id], "2025-05-01")

    # Not owned today: sold today, sold earlier, bought from tomorrow on,
    # only lived in, and never had anything to do with.
    sold_today = world.fresh_unit(first)
    set_owners(admin, sold_today, [person_id])
    set_owners(admin, sold_today, [stranger], today.iso)
    sold_earlier = world.fresh_unit(second)
    set_owners(admin, sold_earlier, [person_id])
    set_owners(admin, sold_earlier, [stranger], "2025-06-01")
    bought_tomorrow = world.fresh_unit(first)
    set_owners(admin, bought_tomorrow, [stranger])
    set_owners(admin, bought_tomorrow, [person_id], today.plus(1))
    rented = world.fresh_unit(first)
    set_owners(admin, rented, [stranger])
    executed(
        "set_residency",
        {
            "unit_id": str(rented),
            "person_ids": [str(person_id)],
            "start_date": LONG_AGO,
        },
        admin,
    )
    someone_elses = world.fresh_unit(first)
    set_owners(admin, someone_elses, [stranger])
    not_shown = {
        "sold today": sold_today,
        "sold earlier": sold_earlier,
        "bought from tomorrow": bought_tomorrow,
        "rented": rented,
        "another owner's": someone_elses,
        "another company's, with a ledger": two_companies.b.unit_ids[0],
        "another company's": two_companies.b.unit_ids[1],
        "the fixture's": world.company.unit_ids[0],
        "nothing": uuid4(),
    }

    owner = Owner(
        person_id, Person.objects.get(pk=person_id).email or "", alone, world.company.id
    )
    client = signed_up(world, owner)
    set_company(world.company.id)

    body = _units(client)
    assert body["as_of"] == today.iso
    names = dict(Association.objects.values_list("id", "name"))
    units = {unit.id: unit for unit in Unit.objects.all()}
    expected = sorted(
        (alone, shared, elsewhere),
        key=lambda unit_id: (
            names[units[unit_id].association_id],
            units[unit_id].label,
            unit_id,
        ),
    )
    assert [item["unit"]["id"] for item in body["items"]] == [
        str(unit_id) for unit_id in expected
    ]
    for item, unit_id in zip(body["items"], expected, strict=True):
        unit = units[unit_id]
        assert set(item) == {
            "unit",
            "association",
            "owned_since",
            "has_ledger",
            "balance_cents",
            "brought_forward_cents",
        }
        assert item["unit"] == {
            "id": str(unit.id),
            "label": unit.label,
            "street": unit.street,
            "city": unit.city,
            "postal_code": unit.postal_code,
        }
        assert item["association"] == {
            "id": str(unit.association_id),
            "name": names[unit.association_id],
        }
        assert item["owned_since"] == (
            "2025-05-01" if unit_id == elsewhere else LONG_AGO
        )
        # Each of the three opens its activity.
        assert client.get(f"/api/portal/units/{unit_id}/activity").status_code == 200

    # No unit of another company is listed, whatever is asked.
    theirs = {str(unit_id) for unit_id in two_companies.b.unit_ids}
    assert not theirs & {item["unit"]["id"] for item in body["items"]}

    # A unit that is not the owner's today answers 404, with one body
    # whatever the reason.
    answers = set()
    for reason, unit_id in not_shown.items():
        response = client.get(f"/api/portal/units/{unit_id}/activity")
        assert response.status_code == 404, reason
        assert response.json() == NOT_FOUND, reason
        answers.add(response.content)
    assert len(answers) == 1

    # The partner sees the unit the two own together, and no other.
    partner_client = signed_up(
        world,
        Owner(
            partner,
            Person.objects.get(pk=partner).email or "",
            shared,
            world.company.id,
        ),
    )
    set_company(world.company.id)
    assert list(_by_unit(partner_client)) == [str(shared)]
    assert partner_client.get(f"/api/portal/units/{alone}/activity").status_code == 404
    # A person who owns nothing today, signed in, sees an empty list.
    set_company(world.company.id)
    set_owners(admin, shared, [person_id], today.iso)
    assert _units(partner_client) == {"as_of": today.iso, "items": []}
    assert partner_client.get(f"/api/portal/units/{shared}/activity").status_code == 404
    assert list(_by_unit(client)) == [str(unit_id) for unit_id in expected]


@pytest.mark.django_db
def test_units_are_listed_by_association_then_label(world: World) -> None:
    """The units are in association name order by code point, then unit
    label, then id: a capital sorts before a small letter, and `B10` before
    `B2`."""
    admin = world.admin
    zeta = new_association(admin, f"Zeta Estates {uuid4().hex[:6]}")
    alpha = new_association(admin, f"alpha estates {uuid4().hex[:6]}")
    labels = {zeta: ("a1", "B2", "B10"), alpha: ("9", "10")}
    unit_ids: dict[tuple[UUID, str], UUID] = {}
    for association_id, wanted in labels.items():
        for label in wanted:
            unit_ids[(association_id, label)] = UUID(
                executed(
                    "create_unit",
                    {
                        "association_id": str(association_id),
                        "label": label,
                        "street": f"{label} Order Way",
                        "city": "Springfield",
                        "postal_code": "00000",
                    },
                    admin,
                )["unit_id"]
            )
    owner = _owner_of(world, list(unit_ids.values()))
    client = signed_in(owner.company_id, owner.email)
    listed = [
        (item["association"]["name"][:4], item["unit"]["label"])
        for item in _units(client)["items"]
    ]
    assert listed == [
        ("Zeta", "B10"),
        ("Zeta", "B2"),
        ("Zeta", "a1"),
        ("alph", "10"),
        ("alph", "9"),
    ]


# --- P1-15: the balance ----------------------------------------------------------------


@pytest.mark.django_db
def test_owner_balance_is_the_books(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the balance an owner reads is what the books say for that
    home on that day;
    fails_when=the figure differs from the unit's lines, counts a later
    entry, or the history does not add up to it;
    no_claim=hand-built books.
    """
    admin = world.admin
    books: Books = new_books(admin)
    unpaid, partly, ahead, settled = (
        world.fresh_unit(books.association_id) for _ in range(4)
    )
    no_ledger = world.fresh_unit(new_association(admin))
    for unit_id in (unpaid, partly, ahead, settled):
        bill(admin, unit_id, "2025-01", "2025-01-01", 30_000, 6_000)
    pay(admin, partly, "2025-01-10", 10_000)
    # Two months paid when one is billed: a month ahead.
    pay(admin, ahead, "2025-01-05", 60_000)
    pay(admin, settled, "2025-01-31", 30_000)
    owner = _owner_of(world, [unpaid, partly, ahead, settled, no_ledger])
    client = signed_in(owner.company_id, owner.email)

    seen = _by_unit(client)
    figures = {
        unit_id: (
            seen[str(unit_id)]["has_ledger"],
            seen[str(unit_id)]["balance_cents"],
            seen[str(unit_id)]["brought_forward_cents"],
        )
        for unit_id in (unpaid, partly, ahead, settled, no_ledger)
    }
    assert figures == {
        unpaid: (True, 30_000, 0),
        partly: (True, 20_000, 0),
        ahead: (True, -30_000, 0),
        settled: (True, 0, 0),
        no_ledger: (False, 0, 0),
    }
    assert _activity(client, no_ledger) == []
    _assert_adds_up(client)

    # The same figures from the unit's own lines on the two accounts.
    set_company(world.company.id)
    since = day(LONG_AGO)

    def as_of(text: str) -> dict[UUID, int]:
        return {
            unit_id: unit_figures(unit_id, since, day(text)).balance_cents
            for unit_id in figures
        }

    # An entry dated the day after the date asked for is not counted.
    assert as_of("2024-12-31") == dict.fromkeys(figures, 0)
    assert as_of("2025-01-01") == {
        unpaid: 30_000,
        partly: 30_000,
        ahead: 30_000,
        settled: 30_000,
        no_ledger: 0,
    }
    assert as_of("2025-01-04")[ahead] == 30_000
    assert as_of("2025-01-05")[ahead] == -30_000
    assert as_of("2025-01-09")[partly] == 30_000
    assert as_of("2025-01-10")[partly] == 20_000
    assert as_of("2025-01-30")[settled] == 30_000
    assert as_of("2025-01-31")[settled] == 0
    # The next month's charge falls due and uses up the credit.
    bill(admin, ahead, "2025-02", "2025-02-01", 30_000, 6_000)
    assert as_of("2025-01-31")[ahead] == -30_000
    assert as_of("2025-02-01")[ahead] == 0
    nothing = UnitFigures(has_ledger=False, balance_cents=0, brought_forward_cents=0)
    assert unit_figures(no_ledger, since, day("2025-02-01")) == nothing
    # A unit that is not there has no books either.
    assert unit_figures(uuid4(), since, day("2025-02-01")) == nothing
    # An association has a ledger when it has an account. A fund alone,
    # written around the commands, is no ledger.
    fund_only = new_association(admin)
    Fund.objects.create(
        company_id=world.company.id,
        association_id=fund_only,
        code="operating",
        name="Operating",
    )
    assert unit_figures(world.fresh_unit(fund_only), since, day("2025-02-01")) == (
        nothing
    )
    set_company(world.company.id)
    # The first day given moves what is brought forward and never the
    # balance; with none given, nothing is brought forward.
    for first_day, brought in (
        (None, 0),
        (day("2025-01-01"), 0),
        (day("2025-01-02"), 30_000),
        (day("2025-01-10"), 30_000),
        (day("2025-01-11"), 20_000),
        (day("2026-01-01"), 20_000),
    ):
        assert unit_figures(partly, first_day, day("2025-12-31")) == UnitFigures(
            has_ledger=True, balance_cents=20_000, brought_forward_cents=brought
        ), first_day
    # Nothing dated after the day asked for is brought forward either.
    assert unit_figures(partly, day("2026-01-01"), day("2025-01-09")) == UnitFigures(
        has_ledger=True, balance_cents=30_000, brought_forward_cents=30_000
    )

    # A figure a browser would not read exactly is not sent.
    monkeypatch.setattr(portal_api, "MAX_SAFE_CENTS", 30_000)
    assert client.get("/api/portal/units").status_code == 200
    monkeypatch.setattr(portal_api, "MAX_SAFE_CENTS", 29_999)
    too_large = client.get("/api/portal/units")
    assert too_large.status_code == 500
    assert too_large.json() == {"detail": "figure too large"}


@pytest.mark.django_db
def test_an_entry_dated_after_today_is_not_counted(world: World) -> None:
    """The portal reads the books as of the database's date: a charge due
    today counts and is listed, and a charge and a payment dated tomorrow
    are neither counted nor listed until their day."""
    admin = world.admin
    today = read_today()
    this_month = today.iso[:7]
    association_id = new_association(admin)
    executed("set_up_ledger", set_up_payload(association_id, this_month), admin)
    unit_id = world.fresh_unit(association_id)
    tomorrow = today.plus(1)
    bill(admin, unit_id, this_month, today.iso, 10_000)
    bill(admin, unit_id, this_month[:4], tomorrow, 5_000)
    pay(admin, unit_id, tomorrow, 700)
    owner = _owner_of(world, [unit_id])
    client = signed_in(owner.company_id, owner.email)

    body = _units(client)
    assert body["as_of"] == today.iso
    (item,) = body["items"]
    assert (item["balance_cents"], item["brought_forward_cents"]) == (10_000, 0)
    assert _activity(client, unit_id) == [
        {
            "date": today.iso,
            "kind": "charge",
            "description": f"Assessment {this_month}",
            "amount_cents": 10_000,
        }
    ]
    # Asked for tomorrow, the books say what the page will say tomorrow.
    set_company(world.company.id)
    later = unit_figures(unit_id, day(LONG_AGO), day(tomorrow))
    assert later.balance_cents == 14_300
    # With no first day given, nothing is brought forward.
    assert unit_figures(unit_id, None, day(tomorrow)) == later


# --- P1-16: the history ------------------------------------------------------------------


@pytest.mark.django_db
def test_activity_is_newest_first_and_pages(world: World) -> None:
    """A unit's charges and payments are listed newest first, a payment
    before a charge of the same day, with what each is, and page by page."""
    admin = world.admin
    books = new_books(admin)
    unit_id = world.fresh_unit(books.association_id)
    bill(admin, unit_id, "2025-01", "2025-01-01", 30_000)
    bill(admin, unit_id, "2025-Q1", "2025-01-15", 4_500)
    bill(admin, unit_id, "2025-02", "2025-02-01", 30_000)
    _pay(world, unit_id, "2025-01-15", 34_500, "check")
    _pay(world, unit_id, "2025-01-15", 100, "card")
    _pay(world, unit_id, "2025-02-01", 20_000, "ach")
    owner = _owner_of(world, [unit_id])
    client = signed_in(owner.company_id, owner.email)

    expected = [
        ("2025-02-01", "payment", "Payment by bank transfer", 20_000),
        ("2025-02-01", "charge", "Assessment 2025-02", 30_000),
        # Two payments of one day: the later recorded first.
        ("2025-01-15", "payment", "Payment by card", 100),
        ("2025-01-15", "payment", "Payment by check", 34_500),
        ("2025-01-15", "charge", "Assessment 2025-Q1", 4_500),
        ("2025-01-01", "charge", "Assessment 2025-01", 30_000),
    ]
    for limit in (None, 1, 2, 4, 6, 200):
        listed = _activity(client, unit_id, limit)
        assert [
            (i["date"], i["kind"], i["description"], i["amount_cents"]) for i in listed
        ] == expected, limit
    # The default page holds everything here, with no cursor.
    whole = client.get(f"/api/portal/units/{unit_id}/activity").json()
    assert len(whole["items"]) == 6 and whole["next_cursor"] is None
    first = client.get(f"/api/portal/units/{unit_id}/activity", {"limit": 6}).json()
    assert first["next_cursor"] is None
    (item,) = _units(client)["items"]
    assert item["balance_cents"] == 30_000 + 4_500 + 30_000 - 34_500 - 100 - 20_000
    _assert_adds_up(client)

    # A page size outside 1 to 200, and a cursor this list did not make.
    path = f"/api/portal/units/{unit_id}/activity"
    for query in ({"limit": 0}, {"limit": 201}, {"cursor": "%%%"}, {"cursor": "WzFd"}):
        assert client.get(path, query).status_code == 422, query
    # A cursor of the owners list is not one of this list's.
    foreign = portal_api.encode_cursor("101", str(unit_id), str(owner.person_id))
    assert client.get(path, {"cursor": foreign}).status_code == 422
    # A cursor of this list's shape that names no day, no kind or no id.
    for parts in (
        ("2025-02-30", 1, str(unit_id)),
        ("2025-02-01", 2, str(unit_id)),
        ("2025-02-01", 1, "not-an-id"),
    ):
        malformed = portal_api.encode_cursor(*parts)
        assert client.get(path, {"cursor": malformed}).status_code == 422, parts
    # A unit's id that is no id.
    assert client.get("/api/portal/units/not-an-id/activity").status_code == 422


def _listed(
    unit_id: UUID,
    owned_since: datetime.date | None,
    as_of: datetime.date,
    limit: int,
) -> list[ActivityItem]:
    """Every item the activity function gives for a unit, a first day and a
    day asked for, following the place of each page's last item to the next
    page. Every page but the last holds exactly `limit` items."""
    items: list[ActivityItem] = []
    after = None
    for _ in range(200):
        page, after = unit_activity(unit_id, owned_since, as_of, after, limit)
        assert len(page) <= limit
        items += page
        if after is None:
            return items
        assert len(page) == limit and after == page[-1].place
    raise AssertionError("the activity never ended")


@pytest.mark.django_db
def test_the_activity_function_lists_from_the_first_day_to_the_day_asked_for(
    world: World, two_companies: TwoCompanies
) -> None:
    """The activity function lists the unit's charges and payments dated
    from the first day given to the day asked for, both included, newest
    first, page by page; and for every pair of days, what `unit_figures`
    brings forward, plus the charges listed, less the payments listed, is
    the balance of that day."""
    admin = world.admin
    books = new_books(admin)
    unit_id = world.fresh_unit(books.association_id)
    other_unit = world.fresh_unit(books.association_id)
    bill(admin, unit_id, "2025-01", "2025-01-01", 30_000)
    bill(admin, unit_id, "2025-Q1", "2025-01-15", 4_500)
    bill(admin, unit_id, "2025-02", "2025-02-01", 30_000)
    bill(admin, unit_id, "2025-03", "2025-03-01", 30_000)
    _pay(world, unit_id, "2025-01-15", 34_500, "check")
    _pay(world, unit_id, "2025-01-15", 100, "card")
    _pay(world, unit_id, "2025-02-01", 20_000, "ach")
    _pay(world, unit_id, "2025-03-20", 45_000, "check")
    # Another unit's documents are never listed.
    bill(admin, other_unit, "2025-01", "2025-01-15", 9_900)
    _pay(world, other_unit, "2025-01-15", 9_900, "check")
    set_company(world.company.id)

    # Newest first: by date, a payment before a charge of the same day, and
    # of two payments of one day the later recorded first.
    everything = [
        ("2025-03-20", "payment", "Payment by check", 45_000),
        ("2025-03-01", "charge", "Assessment 2025-03", 30_000),
        ("2025-02-01", "payment", "Payment by bank transfer", 20_000),
        ("2025-02-01", "charge", "Assessment 2025-02", 30_000),
        ("2025-01-15", "payment", "Payment by card", 100),
        ("2025-01-15", "payment", "Payment by check", 34_500),
        ("2025-01-15", "charge", "Assessment 2025-Q1", 4_500),
        ("2025-01-01", "charge", "Assessment 2025-01", 30_000),
    ]
    days = [
        "2024-12-31",
        "2025-01-01",
        "2025-01-14",
        "2025-01-15",
        "2025-01-16",
        "2025-02-01",
        "2025-03-01",
        "2025-03-19",
        "2025-03-20",
        "2026-01-01",
    ]
    for since_text in (None, *days):
        for as_of_text in days:
            since = None if since_text is None else day(since_text)
            expected = [
                item
                for item in everything
                if (since_text is None or item[0] >= since_text)
                and item[0] <= as_of_text
            ]
            case = (since_text, as_of_text)
            for limit in (1, 2, 3, 200):
                listed = _listed(unit_id, since, day(as_of_text), limit)
                assert [
                    (i.date.isoformat(), i.kind, i.description, i.amount_cents)
                    for i in listed
                ] == expected, (case, limit)
            # A page that holds exactly what there is has no next page.
            if expected:
                page, after = unit_activity(
                    unit_id, since, day(as_of_text), None, len(expected)
                )
                assert (len(page), after) == (len(expected), None), case
            # It adds up to the balance of that day.
            figures = unit_figures(unit_id, since, day(as_of_text))
            charges = sum(i[3] for i in expected if i[1] == "charge")
            payments = sum(i[3] for i in expected if i[1] == "payment")
            assert (
                figures.brought_forward_cents + charges - payments
                == figures.balance_cents
            ), case
            documents = [i for i in everything if i[0] <= as_of_text]
            assert figures.balance_cents == sum(
                i[3] if i[1] == "charge" else -i[3] for i in documents
            ), case

    # A place is one item's own: asked for what follows the last item, the
    # function gives nothing, and what follows the first is the rest.
    whole = _listed(unit_id, None, day("2026-01-01"), 200)
    assert len({item.place for item in whole}) == len(whole) == len(everything)
    assert unit_activity(unit_id, None, day("2026-01-01"), whole[-1].place, 5) == (
        [],
        None,
    )
    rest, more = unit_activity(unit_id, None, day("2026-01-01"), whole[0].place, 200)
    assert (rest, more) == (whole[1:], None)

    # A unit the set company cannot see, and one that is not there, have
    # nothing to list.
    assert _listed(uuid4(), None, day("2026-01-01"), 200) == []
    set_company(two_companies.b.id)
    assert _listed(unit_id, None, day("2026-01-01"), 200) == []
    assert unit_figures(unit_id, None, day("2026-01-01")) == UnitFigures(
        has_ledger=False, balance_cents=0, brought_forward_cents=0
    )
    set_company(world.company.id)


@pytest.mark.django_db
def test_new_owner_does_not_see_old_payments(world: World) -> None:
    """protects=a new owner sees one brought-forward figure and none of the
    former owner's items, and an owner who stays keeps their history;
    fails_when=an earlier charge or payment is listed, the figure is wrong,
    or a staying owner's date moves;
    no_claim=one change of owner and one added co-owner.
    """
    admin = world.admin
    books = new_books(admin)

    # One change of owner, on March 1.
    sold = world.fresh_unit(books.association_id)
    seller = new_person(admin, new_email("seller"))
    buyer = new_person(admin, new_email("buyer"))
    set_owners(admin, sold, [seller], "2025-01-01")
    bill(admin, sold, "2025-01", "2025-01-01", 30_000)
    bill(admin, sold, "2025-02", "2025-02-01", 30_000)
    _pay(world, sold, "2025-01-10", 25_000, "check")
    # The seller's last payment, on the last day before the sale.
    _pay(world, sold, "2025-02-28", 1_000, "ach")
    set_owners(admin, sold, [buyer], "2025-03-01")
    # The buyer's first charge falls due on the day of the sale.
    bill(admin, sold, "2025-03", "2025-03-01", 30_000)
    _pay(world, sold, "2025-03-05", 70_000, "card")

    buyer_client = signed_up(
        world,
        Owner(buyer, Person.objects.get(pk=buyer).email or "", sold, world.company.id),
    )
    (item,) = _units(buyer_client)["items"]
    assert item["owned_since"] == "2025-03-01"
    # Charges before the sale less payments before it.
    assert item["brought_forward_cents"] == 60_000 - 26_000
    assert item["balance_cents"] == 90_000 - 96_000
    listed = _activity(buyer_client, sold, limit=1)
    assert [(i["date"], i["kind"], i["amount_cents"]) for i in listed] == [
        ("2025-03-05", "payment", 70_000),
        ("2025-03-01", "charge", 30_000),
    ]
    _assert_adds_up(buyer_client)
    # The seller, who was invited while still the owner, sees nothing now.
    set_company(world.company.id)
    assert units_owned_today(seller) == {}

    # An owner who stays when a co-owner is added, on April 1.
    kept = world.fresh_unit(books.association_id)
    stayer = new_person(admin, new_email("stayer"))
    joiner = new_person(admin, new_email("joiner"))
    set_owners(admin, kept, [stayer], "2025-01-01")
    bill(admin, kept, "2025-01", "2025-01-01", 30_000)
    _pay(world, kept, "2025-03-31", 10_000, "check")
    set_owners(admin, kept, [stayer, joiner], "2025-04-01")
    bill(admin, kept, "2025-04", "2025-04-01", 30_000)
    _pay(world, kept, "2025-04-02", 5_000, "check")
    # And a third time, with the same two: still one unbroken ownership each.
    set_owners(admin, kept, [joiner, stayer], "2025-07-01")

    stayer_client = signed_up(
        world,
        Owner(
            stayer, Person.objects.get(pk=stayer).email or "", kept, world.company.id
        ),
    )
    joiner_client = signed_up(
        world,
        Owner(
            joiner, Person.objects.get(pk=joiner).email or "", kept, world.company.id
        ),
    )
    (stays,) = _units(stayer_client)["items"]
    (joins,) = _units(joiner_client)["items"]
    assert (stays["owned_since"], stays["brought_forward_cents"]) == ("2025-01-01", 0)
    assert (joins["owned_since"], joins["brought_forward_cents"]) == (
        "2025-04-01",
        30_000 - 10_000,
    )
    # One unit, one balance, whoever reads it.
    assert stays["balance_cents"] == joins["balance_cents"] == 60_000 - 15_000
    assert [i["date"] for i in _activity(stayer_client, kept)] == [
        "2025-04-02",
        "2025-04-01",
        "2025-03-31",
        "2025-01-01",
    ]
    assert [i["date"] for i in _activity(joiner_client, kept)] == [
        "2025-04-02",
        "2025-04-01",
    ]
    _assert_adds_up(stayer_client)
    _assert_adds_up(joiner_client)

    # A gap breaks the chain: sold on May 1 and bought back on June 1, the
    # owner is a new owner from June 1.
    back = world.fresh_unit(books.association_id)
    returner = new_person(admin, new_email("returner"))
    set_owners(admin, back, [returner], "2025-01-01")
    bill(admin, back, "2025-01", "2025-01-01", 30_000)
    set_owners(admin, back, [seller], "2025-05-01")
    bill(admin, back, "2025-05", "2025-05-01", 30_000)
    set_owners(admin, back, [returner], "2025-06-01")
    returner_client = signed_up(
        world,
        Owner(
            returner,
            Person.objects.get(pk=returner).email or "",
            back,
            world.company.id,
        ),
    )
    (returned,) = _units(returner_client)["items"]
    assert (returned["owned_since"], returned["brought_forward_cents"]) == (
        "2025-06-01",
        60_000,
    )
    assert returned["balance_cents"] == 60_000
    assert _activity(returner_client, back) == []
    _assert_adds_up(returner_client)
    # The seller owns that unit no longer either, and never sees the first.
    set_company(world.company.id)
    assert units_owned_today(seller) == {}
    assert units_owned_today(returner) == {back: day("2025-06-01")}


# --- P1-17: a unit that is not the owner's -----------------------------------------------


@pytest.mark.django_db
def test_activity_of_a_unit_not_owned_is_one_404(
    world: World, two_companies: TwoCompanies
) -> None:
    """The activity answers 404 with one and the same body for a unit of
    another owner in the same association, a unit of another company, a
    unit the person used to own, and an id that names nothing."""
    admin = world.admin
    books = new_books(admin)
    mine = world.fresh_unit(books.association_id)
    neighbours = world.fresh_unit(books.association_id)
    former = world.fresh_unit(books.association_id)
    for unit_id in (mine, neighbours, former):
        bill(admin, unit_id, "2025-01", "2025-01-01", 30_000)
    neighbour = new_owner(world)
    set_owners(admin, neighbours, [neighbour.person_id])
    owner = _owner_of(world, [mine, former])
    set_owners(admin, former, [neighbour.person_id], "2025-09-01")
    client = signed_in(owner.company_id, owner.email)
    assert len(_activity(client, mine)) == 1

    cases = {
        "another owner's, same association": neighbours,
        "another company's": two_companies.b.unit_ids[0],
        "one the person used to own": former,
        "an id that names nothing": uuid4(),
    }
    answers = set()
    for reason, unit_id in cases.items():
        for query in ({}, {"limit": 1}):
            response = client.get(f"/api/portal/units/{unit_id}/activity", query)
            assert response.status_code == 404, reason
            assert response.json() == NOT_FOUND, reason
            answers.add((response.content, response.headers["Content-Type"]))
    assert len(answers) == 1
    assert [item["unit"]["id"] for item in _units(client)["items"]] == [str(mine)]
    # The other company's owner, with their own session, does see theirs.
    theirs = signed_in(two_companies.b.id, two_companies.b.owner_email, PASSWORD)
    their_unit = two_companies.b.unit_ids[0]
    assert list(_by_unit(theirs)) == [str(their_unit)]
    assert len(_activity(theirs, their_unit)) == 2
    # The fixture billed that unit 30,000 and took 45,000 for it.
    assert _by_unit(theirs)[str(their_unit)]["balance_cents"] == -15_000
    assert theirs.get(f"/api/portal/units/{mine}/activity").status_code == 404
    _assert_adds_up(theirs)


# --- P1-19: the owners of an association, for staff ----------------------------------------


def _owners(
    client: ApiClient, association_id: UUID, limit: int | None = None
) -> list[Json]:
    """Every item of an association's owners list, following the cursor."""
    items: list[Json] = []
    cursor = None
    for _ in range(200):
        query: Json = {}
        if limit is not None:
            query["limit"] = limit
        if cursor is not None:
            query["cursor"] = cursor
        response = client.get(f"/api/associations/{association_id}/owners", query)
        assert response.status_code == 200, response.content
        body = response.json()
        assert set(body) == {"items", "next_cursor"}
        items += body["items"]
        cursor = body["next_cursor"]
        if cursor is None:
            return items
        assert limit is not None and len(body["items"]) == limit
    raise AssertionError("the owners list never ended")


@pytest.mark.django_db
def test_owners_list_follows_a_person_through_every_state(world: World) -> None:
    """The owners list gives each pair of a unit and an owner of today with
    the right one of the four states, the right invite and the right newest
    invite, through an invite, its use, a reset invite, a disabling and an
    enabling."""
    admin = world.admin
    association_id = new_association(admin)
    unit_id = world.fresh_unit(association_id)
    owner = new_owner(world, association_id=association_id)
    # The second unit is the owner's; the first has nobody yet.
    client = world.client("read_only")
    set_company(world.company.id)
    full_name = Person.objects.get(pk=owner.person_id).full_name
    label = Unit.objects.get(pk=owner.unit_id).label

    def row() -> Json:
        (item,) = _owners(client, association_id)
        set_company(world.company.id)
        assert set(item) == {
            "unit",
            "person",
            "portal",
            "access_changed_at",
            "last_invite_id",
            "invite",
        }
        assert item["unit"] == {"id": str(owner.unit_id), "label": label}
        assert item["person"] == {
            "id": str(owner.person_id),
            "full_name": full_name,
            "email": owner.email,
        }
        return item

    def state() -> tuple[str, str | None, str | None, str | None]:
        """(state, usable invite, its kind, newest invite)."""
        item = row()
        invite_out = item["invite"]
        if invite_out is not None:
            assert set(invite_out) == {"id", "expires_at", "kind"}
        return (
            item["portal"],
            None if invite_out is None else invite_out["id"],
            None if invite_out is None else invite_out["kind"],
            item["last_invite_id"],
        )

    assert state() == ("none", None, None, None)
    assert row()["access_changed_at"] is None

    first = invite(admin, owner.person_id)
    assert state() == ("invited", str(first), "new", str(first))
    assert row()["invite"]["expires_at"] == iso_utc(
        PortalInvite.objects.get(pk=first).expires_at
    )
    # A newer invite takes its place.
    second = invite(admin, owner.person_id)
    assert state() == ("invited", str(second), "new", str(second))

    # Used: no invite is usable, and the newest is still the one that was.
    assert activate(ApiClient(), token_of(second)).status_code == 200
    assert state() == ("active", None, None, str(second))
    assert row()["access_changed_at"] is None

    reset = invite(admin, owner.person_id)
    assert state() == ("active", str(reset), "reset", str(reset))

    set_access(admin, owner.person_id, False)
    assert state() == ("disabled", None, None, str(reset))
    shut_at = row()["access_changed_at"]
    assert shut_at is not None

    set_access(admin, owner.person_id, True)
    assert state() == ("none", None, None, str(reset))
    opened_at = row()["access_changed_at"]
    assert opened_at is not None and opened_at > shut_at

    again = invite(admin, owner.person_id)
    assert state() == ("invited", str(again), "new", str(again))
    assert activate(ApiClient(), token_of(again), OTHER_PASSWORD).status_code == 200
    assert state() == ("active", None, None, str(again))
    assert row()["access_changed_at"] == opened_at

    # Shut before any password: disabled, and no invite is offered.
    newcomer = new_person(admin, new_email("newcomer"))
    set_owners(admin, unit_id, [newcomer])
    newcomers_invite = invite(admin, newcomer)
    set_access(admin, newcomer, False)
    by_person = {item["person"]["id"]: item for item in _owners(client, association_id)}
    assert (
        by_person[str(newcomer)]["portal"],
        by_person[str(newcomer)]["invite"],
        by_person[str(newcomer)]["last_invite_id"],
    ) == ("disabled", None, str(newcomers_invite))
    assert by_person[str(owner.person_id)]["last_invite_id"] == str(again)
    assert by_person[str(owner.person_id)]["portal"] == "active"
    # Nothing of a login's secrets is in the list.
    assert "password" not in str(by_person)


@pytest.mark.django_db
def test_owners_list_holds_the_owners_of_today_in_order(
    world: World, two_companies: TwoCompanies
) -> None:
    """One item for each pair of a unit of the association and a person who
    owns it today, by unit label by code point, then unit, then person; a
    former owner, a future owner, a resident and a unit of another
    association are not in it. It pages, answers every staff role, answers
    401 without a session and 404 for another company's association."""
    admin = world.admin
    today = read_today()
    association_id = new_association(admin)
    admin_id = world.staff_ids["admin"]

    def unit(label: str) -> UUID:
        return UUID(
            executed(
                "create_unit",
                {
                    "association_id": str(association_id),
                    "label": label,
                    "street": f"{label} Owners Way",
                    "city": "Springfield",
                    "postal_code": "00000",
                },
                admin,
            )["unit_id"]
        )

    people = {
        name: new_person(admin, email, f"Owner {name}")
        for name, email in (
            ("ann", new_email("ann")),
            ("bob", ""),
            ("cyd", new_email("cyd")),
            ("dee", new_email("dee")),
            ("eve", new_email("eve")),
        )
    }
    # `B10` before `B2` before `a1`: by code point, not by number or by
    # the alphabet.
    b10, b2, a1 = unit("B10"), unit("B2"), unit("a1")
    empty = unit("Z9")
    set_owners(admin, b2, [people["ann"], people["bob"]])
    set_owners(admin, b10, [people["cyd"]])
    # dee sold a1 to ann today; eve buys it tomorrow; cyd only lives there.
    set_owners(admin, a1, [people["dee"]])
    set_owners(admin, a1, [people["ann"]], today.iso)
    set_owners(admin, a1, [people["eve"]], today.plus(1))
    executed(
        "set_residency",
        {
            "unit_id": str(a1),
            "person_ids": [str(people["cyd"])],
            "start_date": LONG_AGO,
        },
        admin,
    )
    # ann also owns a unit of another association, which is not this list's.
    set_owners(admin, world.fresh_unit(world.association_id), [people["ann"]])
    # cyd's only invite has expired: no login and no invite to show, and it
    # is still their newest invite.
    expired = insert_invite(
        world.company.id,
        people["cyd"],
        Person.objects.get(pk=people["cyd"]).email or "",
        admin_id,
        datetime.timedelta(days=8),
    )

    pairs = [
        (b10, people["cyd"]),
        *sorted([(b2, people["ann"]), (b2, people["bob"])], key=lambda p: p[1]),
        (a1, people["ann"]),
    ]
    expected = [(str(unit_id), str(person_id)) for unit_id, person_id in pairs]

    for role in ROLES:
        client = world.client(role)
        for limit in (None, 1, 2, 3, 4, 200):
            listed = _owners(client, association_id, limit)
            assert [
                (item["unit"]["id"], item["person"]["id"]) for item in listed
            ] == expected, (role, limit)
    client = world.client("accountant")
    listed = _owners(client, association_id)
    assert [item["unit"]["label"] for item in listed] == ["B10", "B2", "B2", "a1"]
    assert {item["portal"] for item in listed} == {"none"}
    assert {item["invite"] for item in listed} == {None}
    assert [item["last_invite_id"] for item in listed] == [
        str(expired),
        None,
        None,
        None,
    ]
    emails = {item["person"]["full_name"]: item["person"]["email"] for item in listed}
    assert emails["Owner bob"] is None and emails["Owner ann"] is not None
    assert str(empty) not in {item["unit"]["id"] for item in listed}

    path = f"/api/associations/{association_id}/owners"
    # The default page holds 50, and a page size is from 1 to 200.
    for query in ({"limit": 0}, {"limit": 201}, {"cursor": "%%%"}, {"cursor": "WzFd"}):
        assert client.get(path, query).status_code == 422, query
    # A cursor of the activity list is not one of this list's.
    foreign = portal_api.encode_cursor("2025-01-01", 1, str(a1))
    assert client.get(path, {"cursor": foreign}).status_code == 422
    # A cursor of this list's shape whose ids are no ids.
    for parts in (("101", "not-an-id", str(a1)), ("101", str(a1), "not-an-id")):
        malformed = portal_api.encode_cursor(*parts)
        assert client.get(path, {"cursor": malformed}).status_code == 422, parts
    # An association's id that is no id.
    assert client.get("/api/associations/not-an-id/owners").status_code == 422

    # No session; another company's association; one that does not exist.
    nobody = ApiClient().get(path)
    assert nobody.status_code == 401
    assert nobody.json() == UNAUTHORIZED
    for missing in (two_companies.b.association_ids[0], uuid4()):
        response = client.get(f"/api/associations/{missing}/owners")
        assert response.status_code == 404
        assert response.json() == NOT_FOUND
    # An association with nobody in it is found, and empty.
    assert _owners(client, new_association(admin)) == []
    # The fixture's association lists its one owner, who has a login.
    (fixture_row,) = _owners(client, world.association_id)[:1]
    assert fixture_row["person"]["email"] == world.company.owner_email
    assert fixture_row["portal"] == "active"

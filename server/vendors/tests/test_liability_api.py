"""GET /api/liability-requirement (criterion 14 of
docs/specs/v3-insurance-required.md): the requirement that stands with who
set it and when, and the four counts of the active vendors."""

import datetime
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World
from audit.api import iso_utc, staff_labels
from conftest import ApiClient, TwoCompanies, executed
from ledger.tests.actors import system_actor
from tenancy.context import set_company
from tenancy.models import Vendor
from vendors.api import liability_counts
from vendors.models import LiabilityRequirement
from vendors.tests.support import (
    ENDED,
    LEAST_EACH,
    LEAST_TOTAL,
    compensation_payload,
    cover_payload,
    hold_to,
    new_vendor,
    record_certificate,
    record_insurance,
    record_license,
    record_tax_form,
)

URL = "/api/liability-requirement"


def _read(client: ApiClient) -> dict[str, Any]:
    response = client.get(URL)
    assert response.status_code == 200, response.content
    body: dict[str, Any] = response.json()
    return body


def _only(world: World, *vendor_ids: UUID) -> None:
    """The company's active vendors are these from here on."""
    for vendor_id in Vendor.objects.filter(is_active=True).values_list("id", flat=True):
        if vendor_id not in vendor_ids:
            _stop_using(world, vendor_id)


def _stop_using(world: World, vendor_id: UUID) -> None:
    executed(
        "update_vendor",
        {"vendor_id": str(vendor_id), "is_active": False},
        world.admin,
    )


@pytest.mark.django_db
def test_the_requirement_that_stands_is_read_by_every_member(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=every member of the staff reads what is required, who set it
    and when, and nobody else does;
    fails_when=a role is refused, a call with no session is answered, an
    earlier requirement or another company's is given, or the counts stand
    where no certificate is required;
    no_claim=one requirement after another, by an admin and by the system.
    """
    assert ApiClient().get(URL).status_code == 401
    # Another company's is not this one's.
    set_company(two_companies.b.id)
    hold_to(system_actor(two_companies.b.id))
    for role in ROLES:
        assert _read(clients[role]) == {"requirement": None, "counts": None}

    set_company(world.company.id)
    admin_id = world.staff_ids["admin"]
    executed(
        "set_staff_name",
        {"staff_user_id": str(admin_id), "name": "Avery Example"},
        world.admin,
    )
    label = staff_labels([admin_id])[admin_id]
    assert label == "Avery Example"
    hold_to(world.admin, least_each_cents=1, least_total_cents=1)
    hold_to(world.admin, least_total_cents=None)
    newest = LiabilityRequirement.objects.order_by("-id").first()
    assert newest is not None
    bodies = [_read(clients[role]) for role in ROLES]
    assert all(body == bodies[0] for body in bodies)
    requirement = dict(bodies[0]["requirement"])
    set_by = requirement.pop("set_by")
    assert requirement == {
        "certificate_required": True,
        "least_each_cents": LEAST_EACH,
        "least_total_cents": None,
        "set_at": iso_utc(newest.created_at),
    }
    assert set_by == {"type": "staff", "id": str(admin_id), "label": label}
    assert bodies[0]["counts"] is not None

    # One that is taken back is a requirement that asks for nothing.
    set_company(world.company.id)
    hold_to(
        system_actor(world.company.id),
        certificate_required=False,
        least_each_cents=None,
        least_total_cents=None,
    )
    body = _read(clients["read_only"])
    assert body["counts"] is None
    assert body["requirement"]["certificate_required"] is False
    assert body["requirement"]["set_by"] == {
        "type": "system",
        "id": None,
        "label": None,
    }


@pytest.mark.django_db
def test_the_four_counts_make_up_the_active_vendors(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 14: each active vendor is in one of the four, by
    its general liability certificate that stands and by nothing else;
    fails_when=a vendor is in none or in two, a mark of another kind
    (no tax form, an expired license, cover that ended) moves one, workers'
    compensation is taken for general liability, an inactive vendor is
    counted, an amount nobody asked for is missed, or another company's
    vendor is counted;
    no_claim=vendors made by commands; the made-up company is in
    world/tests/test_vendor_records_load.py.
    """
    admin = world.admin
    expected: dict[UUID, str] = {}

    def vendor(where: str, *covers: dict[str, Any], form: bool = True) -> UUID:
        vendor_id = new_vendor(admin)
        if form:
            record_tax_form(admin, vendor_id)
        for cover in covers:
            record_certificate(admin, vendor_id, cover)
        expected[vendor_id] = where
        return vendor_id

    low = cover_payload(each_occurrence_cents=LEAST_EACH - 1)
    vendor("enough", cover_payload())
    # Cover that ended is counted by its amounts: these are facts and not
    # standings.
    vendor("enough", cover_payload(expires_on=ENDED))
    vendor("enough", low, cover_payload())
    vendor("below", low)
    vendor("below", cover_payload(total_cents=LEAST_TOTAL - 1))
    # One below and the other not recorded is below.
    vendor("below", cover_payload(each_occurrence_cents=1, total_cents=None))
    vendor("below", low, form=False)
    lapsed = vendor("below", low)
    record_license(admin, lapsed, expires_on=ENDED)
    vendor("none_on_file")
    vendor("none_on_file", form=False)
    vendor("none_on_file", compensation_payload())
    vendor("not_recorded", cover_payload(each_occurrence_cents=None, total_cents=None))
    # One recorded and enough, and the other not recorded.
    vendor("not_recorded", cover_payload(total_cents=None))
    vendor("not_recorded", cover_payload(each_occurrence_cents=None))
    record_insurance(admin, vendor("not_recorded"))
    record_insurance(admin, vendor("not_recorded", low))
    _only(world, *expected)
    # Three that are in none: they are used no more.
    for covers in ((), (low,), (cover_payload(),)):
        unused = vendor("nowhere", *covers)
        del expected[unused]
        _stop_using(world, unused)

    client = world.client("accountant")

    def counts() -> dict[str, int]:
        with CaptureQueriesContext(connection) as captured:
            found: dict[str, int] = _read(client)["counts"]
        set_company(world.company.id)
        # The requirement by one statement and the counts by one.
        assert (
            sum(
                "liability_requirement" in query["sql"]
                for query in captured.captured_queries
            )
            == 1
        )
        assert sum("vendor" in query["sql"] for query in captured.captured_queries) == 1
        assert found["active"] == len(expected)
        assert sum(found.values()) == 2 * found["active"]
        return found

    hold_to(admin)
    wheres = list(expected.values())
    assert counts() == {
        "active": 16,
        **{
            where: wheres.count(where)
            for where in ("enough", "below", "none_on_file", "not_recorded")
        },
    }
    # A vendor of another company with too low an amount moves nothing here.
    other = two_companies.b.id
    assert other != world.company.id
    ours = counts()
    set_company(other)
    theirs = new_vendor(system_actor(other))
    record_certificate(system_actor(other), theirs, low)
    assert liability_counts(LEAST_EACH, LEAST_TOTAL)["below"] == 1
    set_company(world.company.id)
    assert counts() == ours
    # With no amount asked, those with a certificate are enough.
    hold_to(admin, least_each_cents=None, least_total_cents=None)
    assert counts() == {
        "active": 16,
        "enough": 13,
        "below": 0,
        "none_on_file": 3,
        "not_recorded": 0,
    }
    # With one asked, the other is missed by nobody. Not recorded for each
    # occurrence: no amounts, the total alone, and the two recorded with
    # their days alone.
    hold_to(admin, least_total_cents=None)
    assert counts() == {
        "active": 16,
        "enough": 5,
        "below": 4,
        "none_on_file": 3,
        "not_recorded": 4,
    }


@pytest.mark.django_db
def test_a_vendor_with_one_amount_not_recorded_is_counted_and_not_marked(
    world: World,
) -> None:
    """protects=criterion 14: a vendor with one amount that is enough and
    the other not recorded is counted as not recorded and carries no mark,
    and its page names the one that is missing and not the other;
    fails_when=it is marked, or the page gives the missing amount as
    anything but null;
    no_claim=the words of the page are the web part's.
    """
    vendor_id = new_vendor(world.admin)
    record_tax_form(world.admin, vendor_id)
    record_certificate(world.admin, vendor_id, cover_payload(total_cents=None))
    _only(world, vendor_id)
    hold_to(world.admin)
    client = world.client("read_only")
    assert _read(client)["counts"] == {
        "active": 1,
        "enough": 0,
        "below": 0,
        "none_on_file": 0,
        "not_recorded": 1,
    }
    on = datetime.date(2026, 12, 15).isoformat()
    response = client.get(f"/api/vendors/{vendor_id}?on={on}")
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["standing"]["state"] == "good"
    (certificate,) = body["insurance"]
    assert certificate["each_occurrence_cents"] == LEAST_EACH
    assert certificate["total_cents"] is None

"""A command over HTTP with real commits: the fence and the audit entry hold
when every request runs in its own transaction, as it does in production."""

import secrets
from typing import Any
from uuid import uuid4

from django.db import connection, transaction

from accounts.bootstrap import create_company
from conftest import PASSWORD, ApiClient
from tenancy.context import set_company
from tenancy.models import Vendor


def _company_setting() -> str | None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('app.company_id', true)")
        (value,) = cursor.fetchone()
    assert value is None or isinstance(value, str)
    return value


def test_real_commit_command(django_db_blocker: Any) -> None:
    """protects=the fence and the audit entry hold with real commits;
    fails_when=the second company sees the vendor or the entry, or the
    first does not;
    no_claim=one command only; the vendor is checked by query because M0
    has no endpoint that lists vendors.
    """
    with django_db_blocker.unblock():
        # No wrapping test transaction: every block below really commits.
        assert not connection.in_atomic_block
        companies = []
        for label in ("A", "B"):
            email = f"commit-{secrets.token_hex(8)}@example.com"
            with transaction.atomic():
                company_id, _ = create_company(
                    f"Commit {label} Management", email, PASSWORD
                )
            companies.append((company_id, email))
        (company_a, email_a), (company_b, email_b) = companies

        client_a = ApiClient()
        assert client_a.login(email_a).status_code == 200
        vendor_name = f"Commit Vendor {secrets.token_hex(4)}"
        response = client_a.post(
            "/api/commands/create_vendor",
            {
                "idempotency_key": uuid4().hex,
                "payload": {"name": vendor_name, "trade": "landscaping"},
            },
        )
        assert response.status_code == 200, response.content
        body = response.json()
        assert body["outcome"] == "executed"
        # The request's company setting ended with the request's transaction.
        assert _company_setting() in (None, "")
        assert not connection.in_atomic_block

        # The first company's admin sees the entry, in a later request.
        listing = client_a.get("/api/audit", {"command_name": "create_vendor"})
        assert listing.status_code == 200
        entries = listing.json()["items"]
        assert [entry["id"] for entry in entries] == [body["audit_id"]]
        assert entries[0]["outcome"] == "executed"
        assert entries[0]["actor_label"] == email_a
        assert entries[0]["payload"]["name"] == vendor_name
        assert _company_setting() in (None, "")

        # And a query with that company set finds the vendor.
        with transaction.atomic():
            set_company(company_a)
            vendor = Vendor.objects.get(name=vendor_name)
            assert str(vendor.id) == body["result"]["vendor_id"]
            assert vendor.company_id == company_a

        # The second company's user gets no such entry...
        client_b = ApiClient()
        assert client_b.login(email_b).status_code == 200
        other = client_b.get("/api/audit")
        assert other.status_code == 200
        other_entries = other.json()["items"]
        assert body["audit_id"] not in [entry["id"] for entry in other_entries]
        assert [entry["command_name"] for entry in other_entries] == [
            "bootstrap_company"
        ]
        assert not client_b.get("/api/audit", {"command_name": "create_vendor"}).json()[
            "items"
        ]

        # ...and a query with the second company set finds no such vendor.
        with transaction.atomic():
            set_company(company_b)
            assert not Vendor.objects.filter(name=vendor_name).exists()
            assert Vendor.objects.count() == 0

        # With no company set, the committed rows are invisible.
        assert Vendor.objects.count() == 0
        assert not connection.in_atomic_block

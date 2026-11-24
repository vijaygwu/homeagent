"""The one test that commits, because only real commits show a fence set too late."""

import secrets
from typing import Any

from django.db import connection, transaction

from accounts.bootstrap import create_company
from conftest import PASSWORD, ApiClient
from tenancy.models import Association


def _company_setting() -> str | None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_setting('app.company_id', true)")
        (value,) = cursor.fetchone()
    assert value is None or isinstance(value, str)
    return value


def _assert_setting_empty(when: str) -> None:
    assert _company_setting() in (None, ""), when


def test_real_commit_flow(django_db_blocker: Any) -> None:
    """protects=the fence is set inside each request's own transaction;
    fails_when=a signed-in request returns another company's rows or none of
    its own, or the setting is non-empty between requests;
    no_claim=one happy path per company; not every endpoint.
    """
    companies = []
    with django_db_blocker.unblock():
        # No wrapping test transaction: every block below really commits, and
        # every request runs in its own transaction as it does in production.
        assert not connection.in_atomic_block
        for label in ("A", "B"):
            email = f"commit-{secrets.token_hex(8)}@example.com"
            with transaction.atomic():
                company_id, _ = create_company(
                    f"Commit {label} Management", email, PASSWORD
                )
                association = Association.objects.create(
                    company_id=company_id,
                    name=f"Commit {label} Association",
                    kind="hoa",
                    state="TX",
                )
            companies.append((company_id, email, association.id))
        assert not connection.in_atomic_block
        _assert_setting_empty("before the first request")

        anonymous = ApiClient()
        assert anonymous.get("/api/associations").status_code == 401
        _assert_setting_empty("after a request with no session")
        assert anonymous.get("/api/me").status_code == 401
        _assert_setting_empty("after a second request with no session")

        for company_id, email, association_id in companies:
            client = ApiClient()
            login = client.login(email)
            assert login.status_code == 200
            assert login.json()["company"]["id"] == str(company_id)
            _assert_setting_empty("after login")

            listing = client.get("/api/associations")
            assert listing.status_code == 200
            assert [item["id"] for item in listing.json()["items"]] == [
                str(association_id)
            ]
            _assert_setting_empty("after listing associations")

            me = client.get("/api/me")
            assert me.status_code == 200
            assert me.json()["company"]["id"] == str(company_id)
            _assert_setting_empty("after /me")

        # Read with no company set, the committed rows are invisible.
        assert Association.objects.count() == 0

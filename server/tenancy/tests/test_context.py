"""set_company: the one way the company setting is made."""

from uuid import UUID

import pytest
from django.db import connection, connections

from tenancy.context import set_company

COMPANY = UUID("01960000-0000-7000-8000-000000000001")


def current_setting(using: str = "default") -> str | None:
    with connections[using].cursor() as cursor:
        cursor.execute("SELECT current_setting('app.company_id', true)")
        (value,) = cursor.fetchone()
    assert value is None or isinstance(value, str)
    return value


def test_set_company_requires_transaction() -> None:
    """Outside a transaction the setting would be lost at once, so it raises."""
    assert not connection.in_atomic_block
    with pytest.raises(RuntimeError, match="inside a transaction"):
        set_company(COMPANY)


@pytest.mark.django_db
def test_set_company_sets_and_clears() -> None:
    """A company id is stored as text; None stores the empty string."""
    assert current_setting() in (None, "")
    set_company(COMPANY)
    assert current_setting() == str(COMPANY)
    set_company(None)
    assert current_setting() == ""


@pytest.mark.django_db
def test_set_company_accepts_text_id() -> None:
    """The session stores the company id as text; that form works too."""
    set_company(str(COMPANY))
    assert current_setting() == str(COMPANY)


@pytest.mark.django_db(databases=["default", "owner"])
def test_set_company_targets_named_alias() -> None:
    """The setting is made on the alias asked for and on no other."""
    set_company(COMPANY, using="owner")
    assert current_setting("owner") == str(COMPANY)
    assert current_setting("default") in (None, "")

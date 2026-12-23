"""The draw of the blind checks (docs/specs/a1-agent-track-record.md,
criterion 2). No test here needs a database."""

import hashlib
import hmac
from uuid import UUID

import pytest
from pytest_django.fixtures import Settings

from actions.draw import ONE_IN, drawn

COMPANIES = (
    UUID("019c0000-0000-7000-8000-00000000000a"),
    UUID("019c0000-0000-7000-8000-00000000000b"),
)
SECRET = "a fixed secret of this test, and of nothing else"
OTHER_SECRET = "another fixed secret of this test"
KEYS = [f"invoice-agent:019c0000-0000-7000-8000-{n:012d}" for n in range(20)]


def by_hand(secret: str, company_id: UUID, key: str) -> bool:
    """The draw worked out with Python alone: Django's salted HMAC is an
    HMAC whose key is the SHA-256 of the salt and the secret."""
    derived = hashlib.sha256(b"actions.draw" + secret.encode()).digest()
    mac = hmac.new(derived, f"{company_id}:{key}".encode(), hashlib.sha256)
    return int.from_bytes(mac.digest()[:8], "big") % 5 == 0


def test_the_draw_worked_out_by_hand(settings: Settings) -> None:
    """protects=what is picked rests on the company, the key and the secret,
    and is the same each time; fails_when=one of 20 keys of two companies
    under two secrets is drawn another way than Python's own HMAC gives, or
    the company or the secret makes no difference; no_claim=that the secret
    is kept."""
    found = {}
    for secret in (SECRET, OTHER_SECRET):
        settings.SECRET_KEY = secret
        for company_id in COMPANIES:
            answers = [drawn(company_id, key) for key in KEYS]
            assert answers == [by_hand(secret, company_id, key) for key in KEYS]
            assert answers == [drawn(company_id, key) for key in KEYS]
            found[secret, company_id] = answers
    assert ONE_IN == 5
    # Both answers are there, so the lists can tell a constant from a draw.
    assert set(found[SECRET, COMPANIES[0]]) == {True, False}
    assert found[SECRET, COMPANIES[0]] != found[SECRET, COMPANIES[1]]
    assert found[SECRET, COMPANIES[0]] != found[OTHER_SECRET, COMPANIES[0]]


@pytest.mark.parametrize("company_id", COMPANIES)
def test_one_in_five(settings: Settings, company_id: UUID) -> None:
    """protects=the page's "one in five" is true; fails_when=of 10,000 fixed
    keys fewer than 1,850 or more than 2,150 are drawn; no_claim=an exact
    fifth of any one month's bills."""
    settings.SECRET_KEY = SECRET
    picked = sum(drawn(company_id, f"invoice-agent:{n}") for n in range(10_000))
    assert 1_850 <= picked <= 2_150

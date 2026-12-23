"""Which of an agent's proposals are picked for a blind check
(docs/specs/a1-agent-track-record.md, "The draw").

One in `ONE_IN` is picked by chance, from the company, the idempotency key
of the agent's own call and the server's secret, and from nothing else. So
the same call always gets the same answer, and a run that failed and is
tried again cannot draw again; and whoever does not hold the secret, the
agent and the sender of an email among them, cannot tell which are picked.

It reads no row and no clock, and what an agent said is no part of it.
"""

from uuid import UUID

from django.utils.crypto import salted_hmac

# One proposal in this many is picked, for ever.
ONE_IN = 5


def drawn(company_id: UUID, idempotency_key: str) -> bool:
    """Whether the proposal an agent made under this key is picked."""
    mac = salted_hmac(
        "actions.draw", f"{company_id}:{idempotency_key}", algorithm="sha256"
    )
    return int.from_bytes(mac.digest()[:8], "big") % ONE_IN == 0

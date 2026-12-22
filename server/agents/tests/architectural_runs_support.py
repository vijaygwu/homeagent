"""What the tests of the Architectural request agent's card and of its runs
share: a desk where an owner's request is stored and read, in each way a
reading can end (docs/specs/m4-8-architectural-request-agent.md).

A request is written as a row, since five a day is the most a login sends. A
reading is logged by the command its runner uses, for the fixture's agent.
Not a test module. Every name and text is made up.
"""

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from actions.tests.world import World
from architectural.tests.reading_support import (
    ASKED,
    DAYS,
    LIMIT,
    SILENCE,
    UPKEEP,
    approve,
    day_after,
    log,
    record_rules,
    reject,
    source,
    the_reading,
)
from architectural.tests.support import DAY, Asker, new_asker, stored
from tenancy.context import set_company

KIND = "architectural_reading"
AGENT = "Architectural request agent"
# The text every request of this desk holds.
REQUEST_TEXT = "A hutch for my wombat."
# The words no run and no record may hold: of the request, and the sentences
# of the rules.
NOT_IN_A_STEP = ("wombat", LIMIT, SILENCE, ASKED, UPKEEP)
ALL_PARTS = ["limit", "silence", "asked", "given", "upkeep"]


@dataclass(frozen=True)
class Read:
    """A request that was read, the row the reading is, and its day."""

    request_id: UUID
    reading_id: UUID
    day: str | None
    proposal_id: UUID | None = None

    @property
    def run_id(self) -> str:
        return f"architectural-reading:{self.reading_id}"


@dataclass
class ArchitecturalDesk:
    world: World
    asker: Asker
    rules: UUID

    def request(self) -> UUID:
        """A request nothing has read."""
        return stored(self.world, self.asker, text=REQUEST_TEXT).id

    def _logged(self, request_id: UUID, **fields: Any) -> Read:
        outcome = log(self.world, request_id, **fields)
        assert outcome.outcome == "executed", outcome
        reading = the_reading(request_id)
        day = None if reading.day is None else reading.day.isoformat()
        return Read(request_id, reading.id, day, reading.proposal_id)

    def stopped(self, **changed: Any) -> Read:
        """A request that was not read: it needs a person."""
        return self._logged(self.request(), **changed)

    def _found(self) -> dict[str, Any]:
        return {
            "outcome": "read",
            "disposition": "usable",
            "silence": {"source": source(self.rules, "7.2"), "means": "approved"},
            "asked": [{"source": source(self.rules, "9"), "things": ["colors"]}],
            "given_read": True,
            "missing": ["colors"],
            "upkeep": {"source": source(self.rules, "8.4"), "who": "owner"},
        }

    def without_a_day(self, **changed: Any) -> Read:
        """A request that was read, with no limit found."""
        return self._logged(self.request(), **{**self._found(), **changed})

    def with_a_day(self, proposed: bool = True, **changed: Any) -> Read:
        """A request that was read, with its day proposed unless a person
        had recorded one."""
        request = stored(self.world, self.asker, text=REQUEST_TEXT)
        due = day_after(request.sent_on)
        payload = {"request_id": str(request.id), "day": due, "none_recorded": True}
        proposal_id = self.world.propose(DAY, payload) if proposed else None
        fields = {
            **self._found(),
            "limit": {
                "source": source(self.rules, "7.1"),
                "days": DAYS,
                "withheld": None,
            },
            "day": due,
            "proposal_id": None if proposal_id is None else str(proposal_id),
            **changed,
        }
        return self._logged(request.id, **fields)

    def approve(self, read: Read) -> Read:
        outcome = approve(self.world, read.proposal_id)
        assert outcome.outcome == "executed", outcome
        return read

    def reject(self, read: Read) -> Read:
        outcome = reject(self.world, read.proposal_id)
        assert outcome.outcome == "executed", outcome
        return read


def build_architectural_desk(world: World) -> ArchitecturalDesk:
    """A desk of the world's company, which is left set."""
    set_company(world.company.id)
    return ArchitecturalDesk(world, new_asker(world), record_rules(world))

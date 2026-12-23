"""`log_architectural_reading` holds a quotation beside a title or in a list by
the agent's own rule
(docs/specs/m4-8-architectural-request-agent.md, "Titles and lists"). Every
text is made up, and every test is rolled back.
"""

from typing import Any

import pytest

from actions.tests.world import World
from architectural.tests.reading_support import day_after, log, record_rules, source
from architectural.tests.support import Asker, ended, stored

pytestmark = pytest.mark.django_db

DECIDES = "The panel decides each request within 30 days"
SILENT = "A request not answered in that time is deemed approved"
KEEPS = "The owner maintains the fence of the lot"
BODY = f"Rules on Fences\n{KEEPS}. {DECIDES}. {SILENT}."
HOLDS = "A request must include: (a) plans (b) samples"
LISTED = "A request must include:\n(a) plans\n(b) samples"


def test_the_command_holds_a_quotation_by_the_same_rule(
    world: World, asker: Asker
) -> None:
    """protects=who maintains a part is stored from below a title and what is
    asked for from a plain list, and a time and a meaning of silence never are, nor
    one of the first two by the words of the other;
    fails_when=the command and the agent differ on one of them;
    no_claim=what an edge is is agents/tests/test_list_edges.py's.
    """
    rules = record_rules(world, s7_1=BODY, s7_2=LISTED)

    def ends(number: str = "7.1", **parts: Any) -> tuple[str, str | None]:
        """What storing one part comes to, given as its quotation and codes."""
        request = stored(world, asker)
        fields: dict[str, Any] = {"outcome": "read", "disposition": "usable"}
        for name, (quotation, codes) in parts.items():
            part = {"source": source(rules, number, quotation), **codes}
            fields[name] = [part] if name == "asked" else part
        if "limit" in parts:
            fields["day"] = day_after(request.sent_on, 30)
        return ended(log(world, request.id, **fields))

    refused = ("rejected_invalid", "false_quotation")
    upkeep, asked = (f"{KEEPS}.", {"who": "owner"}), (HOLDS, {"things": ["plans"]})
    assert ends(upkeep=upkeep) == ends("7.2", asked=asked) == ("executed", None)
    listed = (HOLDS, {"who": "owner"})
    assert ends("7.2", upkeep=listed) == refused
    timed = (f"{KEEPS}. {DECIDES}.", {"days": 30, "withheld": None})
    assert ends(limit=timed) == refused
    means = {"means": "approved", "unconfirmed": True}
    assert ends(silence=(f"{KEEPS}. {DECIDES}. {SILENT}.", means)) == refused

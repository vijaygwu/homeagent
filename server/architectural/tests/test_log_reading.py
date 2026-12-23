"""`log_architectural_reading`, and the one field the day's command gained
(criteria 1, 2, 9, 10 and 12 of
docs/specs/m4-8-architectural-request-agent.md). Every test is rolled back.
"""

import hashlib
import json
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.actor import Actor
from actions.execute import execute
from actions.models import CommandResult
from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import World
from architectural.commands.record_architectural_decide_by_day import LATER_FIELDS
from architectural.models import ArchitecturalDecideBy, ArchitecturalReading
from architectural.tests.reading_support import (
    ASKED,
    DAYS,
    LIMIT,
    LOG,
    SILENCE,
    UPKEEP,
    approve,
    day_after,
    log,
    record_rules,
    reject,
    source,
)
from architectural.tests.support import (
    DAY,
    DECIDE,
    MISSING,
    Asker,
    day,
    decided,
    ended,
    new_asker,
    record_day,
    stored,
)
from conftest import TwoCompanies, executed, run_command

pytestmark = pytest.mark.django_db


def _read(rules: UUID, sent_on: Any, **changed: Any) -> dict[str, Any]:
    """The fields of a request for which every part was found."""
    return {
        "outcome": "read",
        "disposition": "usable",
        "limit": {"source": source(rules, "7.1"), "days": DAYS, "withheld": None},
        "day": day_after(sent_on),
        "silence": {"source": source(rules, "7.2"), "means": "approved"},
        "asked": [
            {"source": source(rules, "9"), "things": ["plans", "colors", "materials"]}
        ],
        "given_read": True,
        "missing": ["materials"],
        "upkeep": {"source": source(rules, "8.4"), "who": "owner"},
        "dropped": [],
        **changed,
    }


def test_a_reading_is_stored_as_it_was_checked(world: World, asker: Asker) -> None:
    """protects="The table, the command and the readings": every part is
    stored with its source, its code and its number, and the reading is the
    request's and its association's;
    fails_when=a column holds another value than was sent, or why there is
    no day is not worked out from the limit;
    no_claim=what the checks of a reply do is the agent's own tests.
    """
    rules = record_rules(world)
    request = stored(world, asker)
    assert ended(log(world, request.id, **_read(rules, request.sent_on))) == (
        "executed",
        None,
    )
    row = ArchitecturalReading.objects.get(request_id=request.id)
    assert (row.association_id, row.agent_id) == (
        world.association_id,
        world.company.agent_id,
    )
    assert (row.limit_source, row.limit_days, row.no_day) == (
        source(rules, "7.1", LIMIT),
        DAYS,
        None,
    )
    assert str(row.day) == day_after(request.sent_on)
    assert (row.silence_source, row.silence_means) == (
        source(rules, "7.2", SILENCE),
        "approved",
    )
    assert row.asked == [
        {
            "source": source(rules, "9", ASKED),
            "things": ["plans", "colors", "materials"],
        }
    ]
    assert (row.given_read, row.missing) == (True, ["materials"])
    assert (row.upkeep_source, row.upkeep_who) == (
        source(rules, "8.4", UPKEEP),
        "owner",
    )
    # Without a limit, and with a sentence that gives no day.
    none = stored(world, asker)
    fields = _read(rules, none.sent_on, limit=None, day=None)
    assert log(world, none.id, **fields).outcome == "executed"
    withheld = {
        "source": source(rules, "7.1"),
        "days": None,
        "withheld": "no_plain_days",
    }
    held = stored(world, asker)
    fields = _read(rules, held.sent_on, limit=withheld, day=None)
    assert log(world, held.id, **fields).outcome == "executed"
    for request_id, why in ((none.id, "no_limit"), (held.id, "no_plain_days")):
        kept = ArchitecturalReading.objects.get(request_id=request_id)
        assert (kept.day, kept.no_day) == (None, why)


def test_a_source_is_held_to_the_association_and_its_words(
    world: World, asker: Asker, two_companies: TwoCompanies
) -> None:
    """protects=criterion 1: a reading names a section of its own
    association's documents, and quotes it;
    fails_when=a source of another association, of another company or of a
    section that is not there is stored, or a quotation that does not stand
    in its section is;
    no_claim=what stands in a section is agents/tests/test_quoting.py's.
    """
    request = stored(world, asker)
    rules = record_rules(world)
    theirs = record_rules(world, world.company.association_ids[1])

    def tried(of: dict[str, Any]) -> tuple[str, str | None]:
        silence = {"source": of, "means": "approved"}
        return ended(
            log(world, request.id, **_read(rules, request.sent_on, silence=silence))
        )

    refused = "rejected_invalid"
    assert tried(source(theirs, "7.2")) == (refused, "unknown_source")
    assert tried({**source(rules, "7.2"), "section_number": "77"}) == (
        refused,
        "unknown_source",
    )
    assert tried(source(rules, "7.2", "Silence is golden.")) == (
        refused,
        "false_quotation",
    )
    assert tried(source(two_companies.b.document_id, "1", "Name"))[1] == "not_found"
    assert not ArchitecturalReading.objects.exists()


def test_a_meaning_is_logged_with_the_mark_it_has(world: World, asker: Asker) -> None:
    """protects=the log and its audit entry say of a meaning that it is
    unconfirmed exactly where the strict rule cannot tell;
    fails_when=one is stored unmarked, a confirmed one or `other` is stored
    marked, or one the rule is against is stored at all; or a call with no
    mark is stored with the field, which would change an earlier call's hash;
    no_claim=the table holds the meaning alone.
    """
    odd = "An application the panel sits on past the month counts as approved."
    plain, strange = record_rules(world), record_rules(world, s7_2=odd)
    request = stored(world, asker)

    def tried(of: dict[str, Any], means: str, **mark: Any) -> tuple[str, str | None]:
        silence = {"source": of, "means": means, **mark}
        read: dict[str, Any] = {"outcome": "read", "disposition": "usable"}
        return ended(log(world, request.id, **read, silence=silence))

    known, unknown = source(plain, "7.2"), source(strange, "7.2", odd)
    not_held = ("rejected_invalid", "meaning_not_held")
    assert tried(unknown, "approved") == not_held
    assert tried(unknown, "other", unconfirmed=True) == not_held
    assert tried(unknown, "denied", unconfirmed=True) == not_held
    assert tried(known, "approved", unconfirmed=True) == not_held
    assert tried(known, "denied") == not_held
    assert tried(known, "denied", unconfirmed=True) == not_held
    assert tried(unknown, "denied", unconfirmed=False)[1] == "validation_error"
    assert not ArchitecturalReading.objects.exists()
    assert tried(unknown, "approved", unconfirmed=True) == ("executed", None)
    assert ArchitecturalReading.objects.get().silence_means == "approved"
    payload = get_command(LOG).Payload.model_validate(
        {
            "request_id": str(request.id),
            "agent_id": str(world.company.agent_id),
            **_read(plain, request.sent_on),
            "sections_sent": 1,
            "model": "m",
            "prompt_version": "p",
            **dict.fromkeys(
                (
                    "input_tokens",
                    "output_tokens",
                    "cache_read_tokens",
                    "cache_write_tokens",
                ),
                0,
            ),
        }
    )
    assert set(payload.model_dump(mode="json")["silence"]) == {"source", "means"}


def test_a_request_is_read_once_and_a_proposal_is_its_own(
    world: World, asker: Asker
) -> None:
    """protects=criterion 1 and "The table": a second reading is
    `already_read`, and a proposal is taken only where it waits, is that
    agent's, is of the day's command, and is of that request and that day;
    fails_when=another is stored, or a right one is refused;
    no_claim=that the runner sends the right one is its own test.
    """
    rules = record_rules(world)
    request, other = stored(world, asker), stored(world, asker)
    due = day_after(request.sent_on)

    def proposal(of: UUID, on: str) -> UUID:
        payload = {"request_id": str(of), "day": on, "none_recorded": True}
        return world.propose(DAY, payload)

    right = proposal(request.id, due)
    dismissed = proposal(request.id, due)
    assert reject(world, dismissed).outcome == "executed"
    another_agent = executed("create_agent", {"name": "Another agent"}, world.admin)
    for proposal_id, changed in (
        (proposal(other.id, due), {}),
        (proposal(request.id, day(99)), {}),
        (world.pending_proposal(), {}),
        (dismissed, {}),
        (right, {"agent_id": another_agent["agent_id"]}),
    ):
        fields = _read(rules, request.sent_on, proposal_id=str(proposal_id), **changed)
        assert ended(log(world, request.id, **fields)) == (
            "rejected_invalid",
            "proposal_mismatch",
        )
    fields = _read(rules, request.sent_on, proposal_id=str(right))
    assert log(world, request.id, **fields).outcome == "executed"
    assert ended(log(world, request.id)) == ("rejected_invalid", "already_read")
    assert ArchitecturalReading.objects.get().proposal_id == right
    assert log(world, MISSING).error_code == "not_found"


@pytest.mark.parametrize(
    "changed",
    [
        {"disposition": "too_large"},
        {"outcome": "needs_person"},
        {"day": None},
        {"limit": None},
        {"missing": ["colors", "materials", "colors"]},
        {"missing": ["materials", "colors"]},
        {"given_read": False},
        {"asked": []},
        {"dropped": [{"part": "limit", "rule": "bored"}]},
        {"note": "The board should approve it."},
    ],
)
def test_fields_that_do_not_go_together_are_refused(
    world: World, asker: Asker, changed: dict[str, Any]
) -> None:
    """protects="The table, the command and the readings": a reading holds
    codes that agree with each other, and has no field for a sentence;
    fails_when=one of these is stored;
    no_claim=each is changed alone.
    """
    rules = record_rules(world)
    request = stored(world, asker)
    outcome = log(world, request.id, **_read(rules, request.sent_on, **changed))
    assert outcome.outcome == "rejected_invalid"
    assert not ArchitecturalReading.objects.exists()


def test_only_the_system_logs_a_reading(world: World, asker: Asker) -> None:
    """protects=criterion 12 and "The table": the system alone records what
    was read;
    fails_when=a person of any role or an agent may;
    no_claim=that no level opens it for an agent is
    actions/tests/test_agents.py's.
    """
    request = stored(world, asker)
    assert LOG in CONTROL_COMMANDS and not get_command(LOG).agent_may_execute
    for actor in (*world.actors.values(), world.agent):
        assert log(world, request.id, actor).outcome == "denied_permission"
    assert log(world, request.id, Actor.system(world.company.id)).outcome == "executed"


# --- The day's command -----------------------------------------------------------------


def test_an_earlier_call_of_the_day_keeps_its_hash(world: World, asker: Asker) -> None:
    """protects=criterion 10 and due day rule 3: a call stored before the
    field came is the same call, and sent again it answers as it did;
    fails_when=what is hashed of a call without the field holds another
    name than the two it had, so that the stored key is refused as used for
    another payload;
    no_claim=the earlier payload is written out here, as it was stored.
    """
    assert LATER_FIELDS == ("none_recorded",)
    request = stored(world, asker)
    payload = {"request_id": str(request.id), "day": day(30)}
    key = f"day:{uuid4().hex}"
    manager = world.actors["manager"]
    first = execute(DAY, payload, key, manager)
    earlier = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    assert (
        CommandResult.objects.get(idempotency_key=key).payload_sha256
        == hashlib.sha256(earlier.encode()).hexdigest()
    )
    # A null is the same as leaving it out.
    again = execute(DAY, {**payload, "none_recorded": None}, key, manager)
    assert first.outcome == again.outcome == "executed"
    assert again.result == first.result
    other = execute(DAY, {**payload, "none_recorded": True}, key, manager)
    assert other.error_code == "key_reuse_mismatch"


def test_a_proposed_day_takes_the_place_of_no_persons_day(
    world: World, asker: Asker
) -> None:
    """protects=criterion 9: a day a person recorded while the proposal
    waited is not replaced by approving it;
    fails_when=the approval is carried out, or is refused with another
    code; a request that was decided answers another code than
    `already_decided`; or a person's own day after another is refused;
    no_claim=two at one moment are test_reading_commit.py's.
    """
    request, free, ended_so = (stored(world, asker) for _ in range(3))

    def proposal(of: UUID) -> UUID:
        payload = {"request_id": str(of), "day": day(30), "none_recorded": True}
        return world.propose(DAY, payload)

    late, right, needless = map(proposal, (request.id, free.id, ended_so.id))
    assert record_day(world, request.id, day(20)).outcome == "executed"
    assert approve(world, late).error_code == "day_recorded_meanwhile"
    decided(world, ended_so.id)
    assert approve(world, needless).error_code == "already_decided"
    assert approve(world, right).outcome == "executed"
    assert record_day(world, request.id, day(25)).outcome == "executed"
    days = ArchitecturalDecideBy.objects.order_by("id")
    assert [(row.request_id, str(row.day)) for row in days] == [
        (request.id, day(20)),
        (free.id, day(30)),
        (request.id, day(25)),
    ]
    # Each of the two is still there to be dismissed.
    for left in (late, needless):
        assert reject(world, left).outcome == "executed"


def test_who_may_record_and_dismiss_a_proposed_day(world: World) -> None:
    """protects=criteria 2 and 12: the server refuses a reader every call and
    an accountant the approval and the day; an accountant's rejection is
    allowed by the action layer; and no level lets the agent record a day
    or a decision;
    fails_when=one of them may do more or less;
    no_claim=what is drawn for each is the page's test.
    """
    asker = new_asker(world)
    request = stored(world, asker)

    def proposal() -> UUID:
        payload = {
            "request_id": str(request.id),
            "day": day(30),
            "none_recorded": True,
        }
        return world.propose(DAY, payload)

    waits = proposal()
    denied = "denied_permission"
    for role in ("read_only", "accountant"):
        assert approve(world, waits, role).outcome == denied
        assert (
            record_day(world, request.id, day(9), world.actors[role]).outcome == denied
        )
    assert reject(world, waits, "read_only").outcome == denied
    assert reject(world, waits, "accountant").outcome == "executed"
    for name in (DAY, DECIDE):
        assert not get_command(name).agent_may_execute
        for association in (None, str(world.association_id)):
            refused = run_command(
                "set_autonomy_level",
                {"association_id": association, "command_name": name, "level": "auto"},
                world.admin,
            )
            assert refused.outcome == "rejected_invalid"
    assert not ArchitecturalDecideBy.objects.exists()

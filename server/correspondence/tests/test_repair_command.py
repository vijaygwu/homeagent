"""The three fields `log_owner_reply_draft` gained for the answers that
were asked for again, and what an email's reading sends of them (criteria
11 and 13 of docs/specs/m4-2-3-owner-reply-repair.md, and its sections
"The table and its command" and "The reading and the page").

`repair_calls`, `repaired` and `repair_version` are optional, 0, 0 and
none where not given, and are left out of what is stored and hashed while
they are at those defaults: a call stored before this piece, and every
call of a run that asks for no answer again, has the hash it had (due day
rule 3). The payload holds what the table holds and two things more, and
the handler writes the three. The reading sends the two counts and not
the version.

No model is asked and no runner is run: a draft is recorded through the
action layer, as the runner records one. Every test here is rolled back.
The command's other rules are test_log_draft.py's, and the database's own
checks test_repair_table.py's.
"""

import hashlib
from typing import Any
from uuid import UUID

import pytest

from actions.execute import payload_sha256
from actions.models import CommandResult
from actions.tests.world import ROLES, World, audit_entry_of, table_counts
from audit.models import AuditEntry
from conftest import ApiClient, run_command
from correspondence.commands.log_owner_reply_draft import (
    LATER_FIELDS,
    REPAIRABLE_DISPOSITIONS,
    LogOwnerReplyDraftPayload,
)
from correspondence.models import OwnerReplyDraft
from correspondence.tests.commands_support import Desk, ended, refused
from correspondence.tests.drafts_support import (
    DISPOSITIONS,
    LOG,
    REASONS,
    a_draft_that_needs_a_person,
    a_draft_that_waits,
    log_payload,
    propose_reply,
    quoting_body,
    reject,
    reply_agent,
    unusable,
    waits_as,
)
from correspondence.tests.readings_support import one_email
from correspondence.tests.support import receive
from ledger.tests.actors import system_actor
from tenancy.context import set_company

# The seventeen names the payload had before this piece, in the payload's
# own order, and the three it gained, written out here and not read from
# the code.
SEVENTEEN = (
    "email_id",
    "agent_id",
    "association_id",
    "unit_id",
    "sections_sent",
    "outcome",
    "disposition",
    "proposal_id",
    "reason",
    "unusable",
    "left_open",
    "model",
    "prompt_version",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
)
THREE = ("repair_calls", "repaired", "repair_version")
NOT_GIVEN = {"repair_calls": 0, "repaired": 0, "repair_version": None}

# The name of a repair's fixed text, made up: the spec's first is `r1`.
VERSION = "r1"
BLOCKED_REASON = "the proposal was not taken: letter_too_long"


@pytest.fixture
def desk(world: World) -> Desk:
    return Desk(world)


def _body(desk: Desk) -> dict[str, Any]:
    company = desk.company
    return quoting_body(company.association_ids[0], company.document_id)


def _needs_person(
    desk: Desk, email_id: UUID | None = None, **fields: Any
) -> dict[str, Any]:
    """A payload of a draft of the fixture's first association that needs
    a person, for an email of its own or for that one."""
    return log_payload(
        email_id or desk.email(),
        reply_agent(desk.company.id),
        desk.company.association_ids[0],
        **fields,
    )


def _nothing_usable(desk: Desk, **fields: Any) -> dict[str, Any]:
    """The same, of a reply that was a draft whose one part broke a rule:
    a draft an answer of which can have been asked for again."""
    return _needs_person(
        desk,
        **{
            "disposition": "nothing_usable",
            "reason": REASONS["nothing_usable"],
            "sections_sent": 1,
            "unusable": [unusable(1, "no_source", "A made-up point")],
            **fields,
        },
    )


def _waits(desk: Desk, **fields: Any) -> dict[str, Any]:
    """The same, of the other outcome: a draft that waits as a proposal
    the agent made just now for an email of its own."""
    email_id = desk.email()
    agent = reply_agent(desk.company.id)
    proposal_id = propose_reply(agent, email_id, _body(desk))
    return log_payload(
        email_id,
        agent,
        desk.company.association_ids[0],
        **{"sections_sent": 1, **waits_as(proposal_id), **fields},
    )


def _the_three(draft_id: Any) -> tuple[int, int, str | None]:
    """What a draft's row holds in the three columns."""
    row = OwnerReplyDraft.objects.get(pk=draft_id)
    return (row.repair_calls, row.repaired, row.repair_version)


def _dumped(payload: dict[str, Any]) -> dict[str, Any]:
    """What is stored and hashed of a payload."""
    dumped: dict[str, Any] = LogOwnerReplyDraftPayload.model_validate(
        payload
    ).model_dump(mode="json")
    return dumped


# --- An earlier call's stored hash (criterion 11) ---------------------------------


@pytest.mark.django_db
def test_a_call_stored_before_the_three_fields_has_the_hash_it_had(desk: Desk) -> None:
    """protects=criterion 11 and due day rule 3: a call of the command
    that names none of the three is stored and hashed as it was before the
    payload gained them, so a draft logged before this piece, and every
    draft of the stand-in, still replays under its key;
    fails_when=the dump of a seventeen-name payload holds an eighteenth
    name, or its hash is not the SHA-256 of the text written out here, for
    a draft of the stand-in and for one of a model with a part left out;
    the three sent as 0, 0 and null are another call than the three left
    out; a field that is given is not in the dump, or one at its default
    beside it is; the same seventeen under a key are not a replay, or
    write an audit entry or a row; a call with an answer asked again under
    that key is carried out; or the stored hash moves;
    no_claim=two payloads written out as `main` dumped them, with ids of
    this test's own rows. Only the schema a request is read by is held for
    such a payload: the schema of what it writes out is a bare object, as
    the two payloads before it that gained a field.
    """
    company = desk.company
    first, home = company.association_ids[0], company.unit_ids[0]
    system = system_actor(company.id)
    agent = reply_agent(company.id)

    assert LATER_FIELDS == THREE
    assert tuple(LogOwnerReplyDraftPayload.model_fields) == (*SEVENTEEN, *THREE)

    # 1. A draft of the stand-in that needs a person, as the seed logs
    # one, and the text it hashes to, written out by hand in the order the
    # hash sorts the names.
    plain_email = desk.email()
    plain = log_payload(plain_email, agent, first)
    assert tuple(plain) == SEVENTEEN
    plain_text = (
        f'{{"agent_id":"{agent.id}",'
        f'"association_id":"{first}",'
        '"cache_read_tokens":0,'
        '"cache_write_tokens":0,'
        '"disposition":"nothing_to_cite",'
        f'"email_id":"{plain_email}",'
        '"input_tokens":0,'
        '"left_open":[],'
        '"model":"stand-in",'
        '"outcome":"needs_person",'
        '"output_tokens":0,'
        '"prompt_version":"stand-in",'
        '"proposal_id":null,'
        '"reason":"the reply held no answer",'
        '"sections_sent":0,'
        '"unit_id":null,'
        '"unusable":[]}'
    )
    # 2. A draft of a model, with a home, two parts left out, an open
    # point and its tokens.
    rich_email = desk.email()
    rich = log_payload(
        rich_email,
        agent,
        first,
        unit_id=str(home),
        sections_sent=2,
        disposition="nothing_usable",
        reason=REASONS["nothing_usable"],
        unusable=[
            unusable(1, "false_quotation", "Who repairs a roof"),
            unusable(2, "stray_digit"),
        ],
        left_open=["A broken light"],
        model="made-up-model-1",
        prompt_version="v2",
        input_tokens=1_200,
        output_tokens=340,
        cache_read_tokens=900,
        cache_write_tokens=50,
    )
    assert tuple(rich) == SEVENTEEN
    rich_text = (
        f'{{"agent_id":"{agent.id}",'
        f'"association_id":"{first}",'
        '"cache_read_tokens":900,'
        '"cache_write_tokens":50,'
        '"disposition":"nothing_usable",'
        f'"email_id":"{rich_email}",'
        '"input_tokens":1200,'
        '"left_open":["A broken light"],'
        '"model":"made-up-model-1",'
        '"outcome":"needs_person",'
        '"output_tokens":340,'
        '"prompt_version":"v2",'
        '"proposal_id":null,'
        '"reason":"no answer of the reply could be used",'
        '"sections_sent":2,'
        f'"unit_id":"{home}",'
        '"unusable":[{"part":1,"point":"Who repairs a roof",'
        '"rule":"false_quotation"},'
        '{"part":2,"point":null,"rule":"stray_digit"}]}'
    )

    for label, email_id, earlier, text in (
        ("plain", plain_email, plain, plain_text),
        ("rich", rich_email, rich, rich_text),
    ):
        expected = hashlib.sha256(text.encode()).hexdigest()
        dumped = _dumped(earlier)
        # Exactly the seventeen names, and the hash they had.
        assert tuple(dumped) == SEVENTEEN, label
        assert payload_sha256(dumped) == expected, label
        # The three sent as 0, 0 and null are the same call as the three
        # left out.
        assert _dumped({**earlier, **NOT_GIVEN}) == dumped, label

        # A call under the runner's own key, as one made before this
        # piece.
        key = f"owner-reply-agent:log:{email_id}"
        made = run_command(LOG, earlier, system, key)
        assert ended(made) == ("executed", None, None), (label, made)
        assert made.replayed is False and made.result is not None
        stored = CommandResult.objects.get(idempotency_key=key)
        assert stored.payload_sha256 == expected, label
        assert audit_entry_of(made).payload == dumped, label
        assert _the_three(made.result["draft_id"]) == (0, 0, None), label
        entries = AuditEntry.objects.count()
        drafts = OwnerReplyDraft.objects.count()
        # Made again with the same seventeen, and with the three sent at
        # their defaults: a replay each time, which writes nothing.
        for again in (earlier, {**earlier, **NOT_GIVEN}):
            replay = run_command(LOG, again, system, key)
            assert (replay.outcome, replay.replayed) == ("executed", True), label
            assert replay.result == made.result, label
            assert replay.audit_id == made.audit_id, label
        assert AuditEntry.objects.count() == entries
        assert OwnerReplyDraft.objects.count() == drafts
        assert CommandResult.objects.get(idempotency_key=key).payload_sha256 == expected

    # A field that is given is in the dump, after the seventeen, and one
    # that stays at its default beside it is not.
    dumped = _dumped(rich)
    asked = {**rich, "repair_calls": 2, "repair_version": VERSION}
    assert _dumped(asked) == {**dumped, "repair_calls": 2, "repair_version": VERSION}
    assert payload_sha256(_dumped(asked)) != payload_sha256(dumped)
    # With an answer asked again it is another call, and the key holds the
    # first.
    key = f"owner-reply-agent:log:{rich_email}"
    before = CommandResult.objects.get(idempotency_key=key).payload_sha256
    other = run_command(LOG, asked, system, key)
    assert (other.outcome, other.error_code) == (
        "rejected_invalid",
        "key_reuse_mismatch",
    )
    assert CommandResult.objects.get(idempotency_key=key).payload_sha256 == before
    assert OwnerReplyDraft.objects.count() == 2


# --- What it stores (criterion 11) ------------------------------------------------


@pytest.mark.django_db
def test_a_call_with_the_three_fields_stores_them(desk: Desk) -> None:
    """protects=criterion 11 and the spec's table of the three columns: a
    payload that names the three is carried out and its row holds them,
    for a draft that waits, for one no answer of which could be used, and
    for one whose proposal was not taken; the version is stored trimmed,
    as the payload trims every text; and what is stored of the call holds
    each of the three that is given;
    fails_when=the call ends anything but `executed`; a column of the row
    is not the payload's, as when the handler writes none of the three, or
    one of them, and the column's default stands; the audit entry's stored
    payload lacks a field that was given or holds one that was not; the
    call stores anything beyond the row, its result and its audit entry;
    or the payload at its limits, three asked and three passed with a
    version of 200 characters, is refused;
    no_claim=six drafts, each of an email of its own, recorded by the
    system actor as the runner records one; what the runner itself counts
    is the runner's own test.
    """
    system = system_actor(desk.company.id)
    cases: list[tuple[str, dict[str, Any], tuple[int, int, str], set[str]]] = [
        (
            "waits",
            _waits(desk, repair_calls=2, repaired=1, repair_version=VERSION),
            (2, 1, VERSION),
            {"repair_calls", "repaired", "repair_version"},
        ),
        (
            "waits, one asked and passed",
            _waits(desk, repair_calls=1, repaired=1, repair_version=f"  {VERSION}  "),
            (1, 1, VERSION),
            {"repair_calls", "repaired", "repair_version"},
        ),
        (
            "waits, none passed",
            _waits(desk, repair_calls=3, repaired=0, repair_version=VERSION),
            (3, 0, VERSION),
            {"repair_calls", "repair_version"},
        ),
        (
            "nothing usable",
            _nothing_usable(desk, repair_calls=3, repair_version=VERSION),
            (3, 0, VERSION),
            {"repair_calls", "repair_version"},
        ),
        (
            "blocked",
            _nothing_usable(
                desk,
                disposition="blocked",
                reason=BLOCKED_REASON,
                repair_calls=1,
                repaired=1,
                repair_version=VERSION,
            ),
            (1, 1, VERSION),
            {"repair_calls", "repaired", "repair_version"},
        ),
        (
            "at the limits",
            _waits(desk, repair_calls=3, repaired=3, repair_version="v" * 200),
            (3, 3, "v" * 200),
            {"repair_calls", "repaired", "repair_version"},
        ),
    ]
    for label, payload, held, given in cases:
        before = table_counts()
        outcome = run_command(LOG, payload, system)
        assert ended(outcome) == ("executed", None, None), (label, outcome)
        assert outcome.result is not None
        draft_id = outcome.result["draft_id"]
        assert _the_three(draft_id) == held, label
        assert table_counts() == {
            **before,
            "owner_reply_draft": before["owner_reply_draft"] + 1,
            "command_result": before["command_result"] + 1,
            "audit_entry": before["audit_entry"] + 1,
        }, label
        stored = audit_entry_of(outcome).payload
        assert set(stored) == set(SEVENTEEN) | given, label
        assert tuple(stored.get(name, NOT_GIVEN[name]) for name in THREE) == held
        # Every other column is the payload's, as before.
        row = OwnerReplyDraft.objects.get(pk=draft_id)
        assert (row.disposition, row.outcome, row.sections_sent) == (
            payload["disposition"],
            payload["outcome"],
            payload["sections_sent"],
        ), label
    assert OwnerReplyDraft.objects.count() == 6


# --- The three fields' own rules (criterion 11) -----------------------------------


@pytest.mark.django_db
def test_the_three_fields_are_held_to_their_rules(desk: Desk) -> None:
    """protects=criterion 11 and the spec's words on the payload: it
    holds what the table holds, a count of 0 to 3, no more passed than
    were asked, and a version of 1 to 200 characters exactly when an
    answer was asked for again; and two things more: `repair_calls` is
    over 0 only where the disposition is `drafted`, `nothing_usable` or
    `blocked`, and `repaired` is 0 where it is `nothing_usable`;
    fails_when=a payload that breaks one of these ends anything but
    `rejected_invalid` with `validation_error` and the detail written out
    here, or stores a draft: `repair_calls` over 0 with `tag_in_text` or
    with one of the six other dispositions of a reply that left no part
    out; `repaired` over `repair_calls`; `repaired` over 0 with
    `nothing_usable`; a version with no call, or a call with no version; a
    count of 4, of -1, or one that is no integer; a version of no
    character, of white space alone or of 201; or the same payload with
    that one thing put right is not carried out;
    no_claim=one call for each rule, each wrong in that one thing. The
    codes of a detail are this command's own words for a payload that is
    not valid; the database's checks are test_repair_table.py's.
    """
    system = system_actor(desk.company.id)
    asked: dict[str, Any] = {"repair_calls": 1, "repair_version": VERSION}

    # The dispositions of the spec, and which of them an answer can have
    # been asked again for, written out.
    repairable = ("drafted", "nothing_usable", "blocked")
    assert REPAIRABLE_DISPOSITIONS == repairable
    others = [name for name in DISPOSITIONS if name not in repairable]
    assert others == [
        "nothing_to_cite",
        "invalid_answer",
        "refused",
        "truncated",
        "unparsed",
        "too_large",
        "tag_in_text",
    ]

    # --- An answer is asked again only of a draft with a part left out ------------
    for disposition in others:
        of_it: dict[str, Any] = {
            "disposition": disposition,
            "reason": REASONS[disposition],
        }
        for calls in (1, 3):
            refused(
                LOG,
                _needs_person(
                    desk, **of_it, repair_calls=calls, repair_version=VERSION
                ),
                system,
                "validation_error",
                "payload: repair_not_of_disposition",
            )
        # With none asked again the same draft is recorded.
        made = run_command(LOG, _needs_person(desk, **of_it), system)
        assert ended(made) == ("executed", None, None), (disposition, made)

    # --- Where no answer could be used, none that was asked again passed ----------
    for calls, passed in ((1, 1), (3, 1), (3, 3)):
        refused(
            LOG,
            _nothing_usable(
                desk, repair_calls=calls, repaired=passed, repair_version=VERSION
            ),
            system,
            "validation_error",
            "payload: repaired_with_nothing_usable",
        )
    # A draft whose proposal was not taken can hold one that passed: its
    # reply had a usable answer.
    blocked = _nothing_usable(
        desk, disposition="blocked", reason=BLOCKED_REASON, repaired=1, **asked
    )
    assert run_command(LOG, blocked, system).outcome == "executed"

    # --- What the table holds ------------------------------------------------------
    cases: list[tuple[dict[str, Any], str]] = [
        # No more passed than were asked.
        ({**asked, "repaired": 2}, "payload: repaired_over_repair_calls"),
        ({"repaired": 1}, "payload: repaired_over_repair_calls"),
        (
            {"repair_calls": 2, "repaired": 3, "repair_version": VERSION},
            "payload: repaired_over_repair_calls",
        ),
        # A version exactly where an answer was asked for again.
        ({"repair_version": VERSION}, "payload: repair_version_not_of_repair_calls"),
        (
            {"repair_calls": 0, "repair_version": VERSION},
            "payload: repair_version_not_of_repair_calls",
        ),
        ({"repair_calls": 1}, "payload: repair_version_not_of_repair_calls"),
        (
            {"repair_calls": 3, "repair_version": None},
            "payload: repair_version_not_of_repair_calls",
        ),
        # 0 to 3, and an integer.
        ({**asked, "repair_calls": 4}, "payload.repair_calls: less_than_equal"),
        ({"repair_calls": -1}, "payload.repair_calls: greater_than_equal"),
        ({**asked, "repair_calls": "1"}, "payload.repair_calls: int_type"),
        ({**asked, "repair_calls": 1.0}, "payload.repair_calls: int_type"),
        ({"repair_calls": None}, "payload.repair_calls: int_type"),
        (
            {"repair_calls": 3, "repaired": 4, "repair_version": VERSION},
            "payload.repaired: less_than_equal",
        ),
        ({"repaired": -1}, "payload.repaired: greater_than_equal"),
        ({**asked, "repaired": "1"}, "payload.repaired: int_type"),
        ({"repaired": None}, "payload.repaired: int_type"),
        # 1 to 200 characters, after the white space at its ends is
        # removed.
        ({**asked, "repair_version": ""}, "payload.repair_version: string_too_short"),
        (
            {**asked, "repair_version": "   "},
            "payload.repair_version: string_too_short",
        ),
        (
            {**asked, "repair_version": "v" * 201},
            "payload.repair_version: string_too_long",
        ),
        ({**asked, "repair_version": 1}, "payload.repair_version: string_type"),
    ]
    for fields, detail in cases:
        refused(LOG, _waits(desk, **fields), system, "validation_error", detail)
    before = OwnerReplyDraft.objects.count()

    # The same draft with each thing put right is carried out.
    for fields in (
        {},
        NOT_GIVEN,
        asked,
        {**asked, "repaired": 1},
        {"repair_calls": 3, "repaired": 3, "repair_version": "v" * 200},
    ):
        made = run_command(LOG, _waits(desk, **fields), system)
        assert ended(made) == ("executed", None, None), (fields, made)
    assert OwnerReplyDraft.objects.count() == before + 5


# --- What the reading sends (criterion 13) ----------------------------------------


@pytest.mark.django_db
def test_the_reading_sends_how_many_answers_were_asked_again_and_how_many_passed(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 13 and the section "The reading and the page":
    an email's reading sends, with its draft, for how many answers the
    agent asked again and how many then passed the checks, as the row
    holds them, for a draft that waits, for one that needs a person and
    for one whose proposal a person rejected; both are 0 for a draft no
    answer of which was asked for again; and the repair's version is not
    sent;
    fails_when=the draft of a reading lacks `repair_calls` or `repaired`,
    or holds `repair_version`; a count is not the row's, as when the
    reading sends 0 for every draft or the one count in the place of the
    other; a draft recorded with none of the three reads anything but 0
    and 0; or the answer is not the same for each of the four staff
    roles;
    no_claim=four drafts recorded through the action layer, with the
    counts a payload may hold; what the page draws of the two counts is
    the page's own test.
    """
    company = world.company
    manager = world.actors["manager"]
    first = company.association_ids[0]
    set_company(company.id)
    body = quoting_body(first, company.document_id)

    waits = receive(manager, company.owner_email, subject="Two asked, one passed")
    a_draft_that_waits(
        company.id, waits, body, repair_calls=2, repaired=1, repair_version=VERSION
    )
    needs = receive(manager, company.owner_email, subject="Three asked, none passed")
    a_draft_that_needs_a_person(
        company.id,
        needs,
        first,
        disposition="nothing_usable",
        reason=REASONS["nothing_usable"],
        sections_sent=1,
        unusable=[unusable(place, "no_source") for place in (1, 2, 3)],
        repair_calls=3,
        repaired=0,
        repair_version=VERSION,
    )
    rejected = receive(manager, company.owner_email, subject="Rejected")
    of_rejected = a_draft_that_waits(
        company.id, rejected, body, repair_calls=3, repaired=3, repair_version=VERSION
    )
    reject(manager, of_rejected.its_proposal, "A made-up reason")
    plain = receive(manager, company.owner_email, subject="None asked again")
    a_draft_that_waits(company.id, plain, body)

    expected = {
        waits: ("drafted", 2, 1),
        needs: ("needs_person", 3, 0),
        rejected: ("needs_person", 3, 3),
        plain: ("drafted", 0, 0),
    }
    for email_id, (status, calls, passed) in expected.items():
        shown = one_email(clients["read_only"], email_id)
        draft = shown["draft"]
        counts = (draft["repair_calls"], draft["repaired"])
        assert (shown["status"], *counts) == (status, calls, passed)
        # Each count is an integer of its own, and the version is not sent.
        assert all(type(count) is int for count in counts)
        assert "repair_version" not in draft
        for role in ROLES:
            assert one_email(clients[role], email_id) == shown, role
    # The rows hold the version the reading leaves out.
    set_company(company.id)
    assert sorted(
        OwnerReplyDraft.objects.values_list(
            "repair_calls", "repaired", "repair_version"
        )
    ) == [(0, 0, None), (2, 1, VERSION), (3, 0, VERSION), (3, 3, VERSION)]

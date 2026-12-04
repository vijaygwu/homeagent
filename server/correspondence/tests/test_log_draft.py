"""`log_owner_reply_draft` (criterion 2 of
docs/specs/m4-2-2-owner-reply-agent.md, and its section "The table and its
command"): only the system actor records what the Owner reply agent made
of an email; the row it stores is the payload's; it refuses, in order, an
email that is finished, an email that has a draft, a home of another
association and a proposal that is not this draft's; a row of another
company is not found; the payload is held to its rules; and the entry of
the Audit log names the email and holds nothing a draft says.

That the proposal made in the runner's transaction is gone when the log
is refused there is the runner's own test. Two calls that overlap are in
test_log_draft_real_commit.py. Every test here is rolled back.
"""

import json
from typing import Any
from uuid import UUID

import pytest

from actions.actor import Actor
from actions.execute import autonomy_level
from actions.models import AutonomySetting, Proposal
from actions.registry import CONTROL_COMMANDS, get_command
from actions.tests.world import ROLES, World, audit_entry_of, table_counts
from conftest import ApiClient, TwoCompanies, executed, run_command
from correspondence.models import OwnerEmailHandling, OwnerReplyDraft
from correspondence.tests.commands_support import (
    SET_ASIDE,
    Desk,
    denied,
    ended,
    refused,
    text_of,
)
from correspondence.tests.drafts_support import (
    FINALIZE,
    LOG,
    REASONS,
    log_payload,
    propose_reply,
    quoting_body,
    reject,
    reply_agent,
    unusable,
    waits_as,
)
from correspondence.tests.readings_support import (
    MISSING,
    email_thing,
    entries_of,
    their_email,
)
from correspondence.tests.support import (
    finalize,
    part,
    receive,
    reply_body,
    run_sql,
    set_aside,
)
from ledger.tests.actors import system_actor
from tenancy.context import set_company

# The four refusals of the handler, in the order of the spec, written out
# here and not read from the code.
REFUSALS_IN_ORDER = (
    "already_finished",
    "already_drafted",
    "wrong_association",
    "proposal_mismatch",
)

# Texts that each stand in one place of a call and nowhere else.
POINT_MARKER = "POINT-MARKER-3d81"
OPEN_MARKER = "OPEN-MARKER-9c27"
REASON_MARKER = "REASON-MARKER-51fa"
SUBJECT = "A made-up question about a hedge"


@pytest.fixture
def desk(world: World) -> Desk:
    return Desk(world)


def _system(desk: Desk) -> Actor:
    return system_actor(desk.company.id)


def _body(desk: Desk) -> dict[str, Any]:
    """A reply of one part that quotes a section of the fixture's first
    association, for no home."""
    company = desk.company
    return quoting_body(company.association_ids[0], company.document_id)


def _needs_person(
    desk: Desk, email_id: UUID | None = None, **fields: Any
) -> dict[str, Any]:
    """A payload the system's call is carried out with: a draft of the
    fixture's first association that needs a person, for an email of its
    own or for that one."""
    return log_payload(
        email_id or desk.email(),
        reply_agent(desk.company.id),
        desk.company.association_ids[0],
        **fields,
    )


def _waits(desk: Desk, email_id: UUID | None = None, **fields: Any) -> dict[str, Any]:
    """The same, of the other outcome: a draft that waits as a proposal
    the agent made just now for that email."""
    email_id = email_id or desk.email()
    agent = reply_agent(desk.company.id)
    proposal_id = propose_reply(agent, email_id, _body(desk))
    return log_payload(
        email_id,
        agent,
        desk.company.association_ids[0],
        **{"sections_sent": 1, **waits_as(proposal_id), **fields},
    )


def _stored(draft_id: Any) -> dict[str, Any]:
    """A draft's row, every column but its id and the time it was
    written."""
    row: dict[str, Any] = dict(OwnerReplyDraft.objects.values().get(pk=draft_id))
    del row["id"], row["created_at"]
    return row


# --- Who may call it (criterion 2) ------------------------------------------------


@pytest.mark.django_db
def test_no_staff_member_and_no_agent_records_a_draft(desk: Desk) -> None:
    """protects=criterion 2 and rule 1 of the piece: only the system
    records what the agent made of an email: `log_owner_reply_draft` ends
    `denied_permission` for a staff member of every role and for an agent
    at every level, the agent that drafts among them, and `executed` for
    the system actor;
    fails_when=the command is not among the control commands, or has a
    staff role; a call by the admin, the manager, the accountant or the
    read-only staff member, or by an agent with the command at `suggest`,
    at a stored `auto` or at `off`, for the company or for the draft's
    association, ends anything but `denied_permission` with `forbidden`,
    stores a draft, a stored result or anything but its audit entry; or
    the system actor's call with the same payload is not carried out;
    no_claim=two agents, the fixture's and the one named as the runner
    names its own; the level's rows are written around
    `set_autonomy_level`, which takes no control command, as
    actions/tests/test_agents.py writes them.
    """
    company = desk.company
    first = company.association_ids[0]
    command = get_command(LOG)
    assert LOG in CONTROL_COMMANDS
    assert command.permission_roles == frozenset()
    payload = _needs_person(desk)

    for role in ROLES:
        denied(LOG, payload, desk.world.actors[role])

    agents = (desk.world.agent, reply_agent(company.id))
    assert agents[0].id != agents[1].id
    # With no level set, which reads as `suggest`.
    assert autonomy_level(first, LOG) == "suggest"
    for agent in agents:
        denied(LOG, payload, agent)
    # At each level, for the company and then for the association too.
    for_company = AutonomySetting.objects.create(
        company_id=company.id, command_name=LOG, level="suggest"
    )
    for_association = AutonomySetting.objects.create(
        company_id=company.id, association_id=first, command_name=LOG, level="suggest"
    )
    for setting in (for_company, for_association):
        for level in ("suggest", "auto", "off"):
            # A stored `auto` is written by raw SQL, around every command.
            run_sql(
                "UPDATE autonomy_setting SET level = %s WHERE id = %s",
                [level, setting.id],
            )
            if setting is for_association:
                assert autonomy_level(first, LOG) == level
            for agent in agents:
                denied(LOG, payload, agent)
    assert not OwnerReplyDraft.objects.exists()

    # The system actor's call with the same payload is carried out,
    # whatever the level says of agents.
    assert autonomy_level(first, LOG) == "off"
    outcome = run_command(LOG, payload, _system(desk))
    assert ended(outcome) == ("executed", None, None), outcome
    assert OwnerReplyDraft.objects.count() == 1


# --- What it stores (criterion 2) -------------------------------------------------


@pytest.mark.django_db
def test_the_system_records_a_draft_that_waits_as_its_proposal(desk: Desk) -> None:
    """protects=criterion 2 and the spec's table of the columns: the
    system's call is carried out and stores one row that holds what the
    payload held: the email, the agent, the association, the home whose
    sheet was sent, how many sections were sent, the proposal the draft
    waits as, the parts that were left out, each with its place, its rule
    and its point or none, the open points, the model, the version and
    the four counts of tokens; and the proposal is left as it was;
    fails_when=the call ends anything but `executed`; its result is not
    the id of the one row; a column of the row is not the payload's; a
    text is not stored trimmed, as the payload trims it; the call stores
    anything beyond the row, its result and its audit entry; the entry is
    not the system's, or not of the payload's association; or the
    proposal's row is changed;
    no_claim=one draft with a home, two parts left out and two points
    left open. That a proposal's home is none while the row names one is
    read in test_draft_reading.py.
    """
    company = desk.company
    first, home = company.association_ids[0], company.unit_ids[0]
    email_id = desk.email()
    agent = reply_agent(company.id)
    proposal_id = propose_reply(agent, email_id, _body(desk))
    proposal_before = Proposal.objects.values().get(pk=proposal_id)
    payload = log_payload(
        email_id,
        agent,
        first,
        **waits_as(proposal_id),
        unit_id=str(home),
        sections_sent=2,
        unusable=[
            unusable(2, "false_quotation", "  Who repairs a roof  "),
            unusable(4, "stray_digit"),
        ],
        left_open=["  A broken light  ", "Thanks for a repair"],
        model="made-up-model-1",
        prompt_version="v1",
        input_tokens=1_200,
        output_tokens=340,
        cache_read_tokens=900,
        cache_write_tokens=50,
    )
    before = table_counts()

    outcome = run_command(LOG, payload, _system(desk))

    assert ended(outcome) == ("executed", None, None), outcome
    (draft_id,) = OwnerReplyDraft.objects.values_list("id", flat=True)
    assert outcome.result == {"draft_id": str(draft_id)}
    assert _stored(draft_id) == {
        "company_id": company.id,
        "email_id": email_id,
        "agent_id": agent.id,
        "association_id": first,
        "unit_id": home,
        "sections_sent": 2,
        "outcome": "proposed",
        "disposition": "drafted",
        "proposal_id": proposal_id,
        "reason": None,
        "unusable": [
            {"part": 2, "rule": "false_quotation", "point": "Who repairs a roof"},
            {"part": 4, "rule": "stray_digit", "point": None},
        ],
        "left_open": ["A broken light", "Thanks for a repair"],
        "model": "made-up-model-1",
        "prompt_version": "v1",
        "input_tokens": 1_200,
        "output_tokens": 340,
        "cache_read_tokens": 900,
        "cache_write_tokens": 50,
        "repair_calls": 0,
        "repaired": 0,
        "repair_version": None,
    }
    assert table_counts() == {
        **before,
        "owner_reply_draft": before["owner_reply_draft"] + 1,
        "command_result": before["command_result"] + 1,
        "audit_entry": before["audit_entry"] + 1,
    }
    entry = audit_entry_of(outcome)
    assert (
        entry.command_name,
        entry.outcome,
        entry.actor_type,
        entry.actor_id,
        entry.association_id,
    ) == (LOG, "executed", "system", None, first)
    assert Proposal.objects.values().get(pk=proposal_id) == proposal_before
    assert proposal_before["status"] == "pending"


@pytest.mark.django_db
def test_the_system_records_a_draft_that_needs_a_person(desk: Desk) -> None:
    """protects=criterion 2 and "What becomes of a reply": a draft that
    needs a person is recorded with its disposition and its reason, with
    no proposal, for each of the nine things such a draft can come to;
    one that was not sent holds no home, no section and four zeros, and
    one whose reply was a draft keeps the parts that were left out and
    the points left open;
    fails_when=the call for one of the nine dispositions ends anything
    but `executed`, or its row is not the payload's; a row of a draft
    that needs a person names a proposal; or a draft whose parts all
    broke a rule cannot keep those parts;
    no_claim=the reasons are the words the spec's table gives each
    disposition, written out in the tests' support; what the runner
    writes for each is the runner's own test.
    """
    company = desk.company
    first, home = company.association_ids[0], company.unit_ids[0]
    system = _system(desk)
    reasons = {**REASONS, "blocked": "the proposal was not taken: letter_too_long"}
    assert len(reasons) == 9
    for disposition, reason in reasons.items():
        # One that was sent names the home whose sheet was sent, and what
        # the reply left out; one that was not sent names neither.
        sent = disposition not in ("tag_in_text", "too_large")
        was_a_draft = disposition in ("nothing_usable", "blocked")
        fields: dict[str, Any] = {
            "disposition": disposition,
            "reason": reason,
            "unit_id": str(home) if sent else None,
            "sections_sent": 3 if sent else 0,
            "unusable": [unusable(1, "no_source", "A made-up point")]
            if was_a_draft
            else [],
            "left_open": ["A made-up open point"] if was_a_draft else [],
            "input_tokens": 700 if sent else 0,
            "output_tokens": 80 if sent else 0,
        }
        payload = _needs_person(desk, **fields)
        result = executed(LOG, payload, system)
        assert _stored(result["draft_id"]) == {
            "company_id": company.id,
            "email_id": UUID(payload["email_id"]),
            "agent_id": UUID(payload["agent_id"]),
            "association_id": first,
            "unit_id": home if sent else None,
            "sections_sent": 3 if sent else 0,
            "outcome": "needs_person",
            "disposition": disposition,
            "proposal_id": None,
            "reason": reason,
            "unusable": [{"part": 1, "rule": "no_source", "point": "A made-up point"}]
            if was_a_draft
            else [],
            "left_open": ["A made-up open point"] if was_a_draft else [],
            "model": "stand-in",
            "prompt_version": "stand-in",
            "input_tokens": 700 if sent else 0,
            "output_tokens": 80 if sent else 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "repair_calls": 0,
            "repaired": 0,
            "repair_version": None,
        }, disposition
    assert OwnerReplyDraft.objects.count() == 9
    assert not OwnerReplyDraft.objects.filter(proposal__isnull=False).exists()


# --- The four refusals (criterion 2) ----------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("finished_by", ["reply", "set_aside"])
def test_a_finished_email_is_not_drafted(desk: Desk, finished_by: str) -> None:
    """protects=criterion 2, the first refusal: an email that has a
    handling, a reply's or a setting aside's, is not drafted;
    fails_when=the system's call for an email a person replied to, or set
    aside, ends anything but `rejected_invalid` with `already_finished`,
    or stores a draft; or the same call before the email was finished is
    not carried out;
    no_claim=one email for each kind of handling; a draft of each
    outcome is tried.
    """
    company = desk.company
    system = _system(desk)
    # The same payload, for another email nobody has finished, is carried
    # out: what stops the call below is the handling alone.
    executed(LOG, _needs_person(desk), system)

    email_id = desk.email()
    waits = _waits(desk, email_id)
    if finished_by == "reply":
        finalize(
            desk.client,
            desk.manager,
            email_id,
            reply_body(company, [part("Thank you for writing.")]),
        )
        set_company(company.id)
    else:
        assert set_aside(desk.manager, email_id).outcome == "executed"
    assert OwnerEmailHandling.objects.filter(email_id=email_id).exists()

    refused(LOG, _needs_person(desk, email_id), system, "already_finished")
    refused(LOG, waits, system, "already_finished")
    assert not OwnerReplyDraft.objects.filter(email_id=email_id).exists()


@pytest.mark.django_db
def test_an_email_is_drafted_once(desk: Desk) -> None:
    """protects=criterion 2, the second refusal, and rule 7 of the piece:
    an email is drafted once;
    fails_when=a second call for an email that has a draft, of either
    outcome and under another key, ends anything but `rejected_invalid`
    with `already_drafted`, or stores a second draft; or the first call
    sent again under its own key is not a replay of the first;
    no_claim=two emails, one whose first draft needs a person and one
    whose first draft waits; two calls that overlap are the test that
    commits.
    """
    system = _system(desk)
    for first_of in (_needs_person, _waits):
        email_id = desk.email()
        payload = first_of(desk, email_id)
        first = run_command(LOG, payload, system, f"log-once:{email_id}")
        assert ended(first) == ("executed", None, None), first
        refused(LOG, payload, system, "already_drafted")
        refused(LOG, _needs_person(desk, email_id), system, "already_drafted")
        refused(LOG, _waits(desk, email_id), system, "already_drafted")
        # Under the first call's own key the stored result is given back.
        again = run_command(LOG, payload, system, f"log-once:{email_id}")
        assert (again.outcome, again.replayed, again.result) == (
            "executed",
            True,
            first.result,
        )
        assert OwnerReplyDraft.objects.filter(email_id=email_id).count() == 1


@pytest.mark.django_db
def test_a_home_of_another_association_is_refused(desk: Desk) -> None:
    """protects=criterion 2, the third refusal: the home a draft names is
    a home of the association it names, which the database holds as well,
    and the command refuses first, with a code of its own;
    fails_when=the system's call that names an association of the company
    and a home of another association of the same company, either way
    round, ends anything but `rejected_invalid` with `wrong_association`,
    as `failed` would where the database's key alone stopped it, or
    stores a draft; or the same call with the home's own association, or
    with no home, is not carried out;
    no_claim=the fixture's two associations, with a home each.
    """
    company = desk.company
    first, second = company.association_ids
    of_the_first, of_the_second = company.unit_ids
    system = _system(desk)
    for association_id, unit_id in ((first, of_the_second), (second, of_the_first)):
        refused(
            LOG,
            _needs_person(
                desk, association_id=str(association_id), unit_id=str(unit_id)
            ),
            system,
            "wrong_association",
        )
    assert not OwnerReplyDraft.objects.exists()
    taken: list[tuple[UUID, UUID | None]] = [
        (first, of_the_first),
        (second, of_the_second),
        (second, None),
    ]
    for association_id, home in taken:
        executed(
            LOG,
            _needs_person(
                desk,
                association_id=str(association_id),
                unit_id=None if home is None else str(home),
            ),
            system,
        )
    assert OwnerReplyDraft.objects.count() == 3


@pytest.mark.django_db
@pytest.mark.parametrize(
    "wrong", ["another_command", "another_agent", "decided", "another_email"]
)
def test_a_proposal_that_is_not_this_drafts_is_refused(desk: Desk, wrong: str) -> None:
    """protects=criterion 2, the fourth refusal: the proposal a draft
    names is a pending proposal of `finalize_owner_reply`, by the draft's
    agent, whose stored payload names the draft's email;
    fails_when=the system's call that names a proposal of another
    command for the same email, a proposal of `finalize_owner_reply` for
    the same email by another agent, one a person has rejected, or one
    whose payload names another email, ends anything but
    `rejected_invalid` with `proposal_mismatch`, or stores a draft; or
    the same call with the agent's own pending proposal for that email is
    not carried out;
    no_claim=each case is wrong in that one thing: the other proposal is
    of the same agent and email where the command is another, of the same
    command and email where the agent is another, and so on. An approved
    proposal is not tried here: its email is finished, which the first
    refusal stops.
    """
    company = desk.company
    system = _system(desk)
    agent = reply_agent(company.id)
    email_id = desk.email()
    body = _body(desk)
    if wrong == "another_command":
        # The agent's own proposal, for this email, of the other command
        # an agent may propose.
        made = run_command(
            SET_ASIDE,
            {"email_id": str(email_id), "reason": "no_reply_needed", "note": None},
            agent,
        )
        assert made.outcome == "proposed" and made.result is not None, made
        proposal_id = UUID(made.result["proposal_id"])
    elif wrong == "another_agent":
        proposal_id = propose_reply(desk.world.agent, email_id, body)
    elif wrong == "decided":
        proposal_id = propose_reply(agent, email_id, body)
        reject(desk.manager, proposal_id, "A made-up reason")
    else:
        proposal_id = propose_reply(agent, desk.email(), body)
    proposal = Proposal.objects.get(pk=proposal_id)
    assert (
        proposal.status != "pending",
        proposal.command_name != FINALIZE,
        proposal.proposed_by_agent_id != agent.id,
        proposal.payload.get("email_id") != str(email_id),
    ) == (
        wrong == "decided",
        wrong == "another_command",
        wrong == "another_agent",
        wrong == "another_email",
    )
    payload = log_payload(
        email_id, agent, company.association_ids[0], **waits_as(proposal_id)
    )

    refused(LOG, payload, system, "proposal_mismatch")

    assert not OwnerReplyDraft.objects.exists()
    # With the agent's own pending proposal for this email, the same call
    # is carried out.
    executed(LOG, {**payload, **waits_as(propose_reply(agent, email_id, body))}, system)
    assert OwnerReplyDraft.objects.count() == 1


@pytest.mark.django_db
def test_with_two_things_wrong_the_earlier_refusal_is_given(desk: Desk) -> None:
    """protects=criterion 2: the four refusals are tried in the spec's
    order, `already_finished`, `already_drafted`, `wrong_association`,
    `proposal_mismatch`, and a call that breaks two gets the earlier;
    fails_when=for one of the six pairs of the four a call that is wrong
    in both ends with the later code, as when the proposal is looked at
    before the email's handling;
    no_claim=one call for each pair, each wrong in exactly those two
    things: an email that was drafted and then set aside holds both a
    handling and a draft.
    """
    company = desk.company
    first, second = company.association_ids
    system = _system(desk)
    agent = reply_agent(company.id)
    of_another = str(company.unit_ids[1])
    # A proposal that is not the draft's: it names another email.
    stray = propose_reply(agent, desk.email(), _body(desk))

    def drafted() -> UUID:
        email_id = desk.email()
        executed(LOG, _needs_person(desk, email_id), system)
        return email_id

    def finished(email_id: UUID | None = None) -> UUID:
        email_id = email_id or desk.email()
        assert set_aside(desk.manager, email_id).outcome == "executed"
        return email_id

    def wrong_in(first_wrong: str, second_wrong: str) -> dict[str, Any]:
        """A payload that is wrong in those two things and in no other."""
        wrongs = {first_wrong, second_wrong}
        email_id = desk.email()
        if "already_drafted" in wrongs:
            email_id = drafted()
        if "already_finished" in wrongs:
            email_id = finished(email_id)
        fields: dict[str, Any] = {}
        if "wrong_association" in wrongs:
            fields["unit_id"] = of_another
        if "proposal_mismatch" in wrongs:
            fields |= waits_as(stray)
        return log_payload(email_id, agent, first, **fields)

    assert second != first
    pairs = [
        (earlier, later)
        for place, earlier in enumerate(REFUSALS_IN_ORDER)
        for later in REFUSALS_IN_ORDER[place + 1 :]
    ]
    assert len(pairs) == 6
    for earlier, later in pairs:
        refused(LOG, wrong_in(earlier, later), system, earlier)
    # And each alone is given by its own name.
    for code in REFUSALS_IN_ORDER:
        refused(LOG, wrong_in(code, code), system, code)


# --- Rows of another company (criterion 2) ----------------------------------------


@pytest.mark.django_db
def test_a_row_of_another_company_is_not_found(
    desk: Desk, two_companies: TwoCompanies
) -> None:
    """protects=design rule 1's fence at the command: the email, the
    agent, the association, the home and the proposal a draft names are
    rows of the company, and a call that names another company's, or a
    row that does not exist, ends `not_found` before the handler is
    asked;
    fails_when=the system's call that names company B's email, agent,
    association, home or proposal, or an id that is no row's, in any of
    the five places, ends anything but `rejected_invalid` with
    `not_found`, or stores a draft;
    no_claim=company B's email is taken in here, and its agent, its first
    association, that association's home and its proposal are the
    fixture's.
    """
    company, b = desk.company, two_companies.b
    system = _system(desk)
    theirs = {
        "email_id": their_email(two_companies),
        "agent_id": b.agent_id,
        "association_id": b.association_ids[0],
        "unit_id": b.unit_ids[0],
        "proposal_id": b.proposal_id,
    }
    set_company(company.id)
    for name, their_id in theirs.items():
        for row_id in (their_id, MISSING):
            fields: dict[str, Any] = {name: str(row_id)}
            if name == "proposal_id":
                fields = waits_as(row_id)
            refused(
                LOG, _needs_person(desk, **fields), system, "not_found", "not found"
            )
    assert not OwnerReplyDraft.objects.exists()
    set_company(b.id)
    assert not OwnerReplyDraft.objects.exists()
    set_company(company.id)


# --- The payload's own rules ------------------------------------------------------


@pytest.mark.django_db
def test_the_payload_is_held_to_its_rules(desk: Desk) -> None:
    """protects=the spec's words on the payload: the outcome is
    `proposed` exactly when the disposition is `drafted`, a proposal is
    named exactly when the outcome is `proposed`, a reason of 1 to 500
    characters is given exactly when it is `needs_person`; `unusable` is
    at most 12 of `{part, rule, point}`, in the order of the parts, each
    rule one of the ten and each point a text of 1 to 200 characters or
    null; `left_open` is at most 5 texts of 1 to 200; the model and the
    version are 1 to 200 characters; and no count is below zero;
    fails_when=a payload that breaks one of these ends anything but
    `rejected_invalid` with `validation_error` and the detail written out
    here, which names the place and the kind of the fault and nothing the
    payload held, or stores a draft; a part's entry can hold a name
    beyond its three, as an answer's text would be; or the same payload
    at each limit is not carried out;
    no_claim=one call for each rule, each wrong in that one thing; the
    database's own checks are test_draft_tables.py's.
    """
    system = _system(desk)
    email_id = desk.email()
    agent = reply_agent(desk.company.id)
    proposal_id = str(propose_reply(agent, email_id, _body(desk)))
    thirteen = [unusable(place, "no_source") for place in range(1, 13)]
    thirteen.append(unusable(12, "no_source"))
    cases: list[tuple[dict[str, Any], str]] = [
        # What goes with the outcome.
        ({"disposition": "drafted"}, "payload: disposition_not_of_outcome"),
        (
            {**waits_as(proposal_id), "disposition": "blocked"},
            "payload: disposition_not_of_outcome",
        ),
        (
            {**waits_as(proposal_id), "proposal_id": None},
            "payload: proposal_not_of_outcome",
        ),
        ({"proposal_id": proposal_id}, "payload: proposal_not_of_outcome"),
        ({"reason": None}, "payload: reason_not_of_outcome"),
        (
            {**waits_as(proposal_id), "reason": "A made-up reason"},
            "payload: reason_not_of_outcome",
        ),
        ({"reason": ""}, "payload.reason: string_too_short"),
        ({"reason": "r" * 501}, "payload.reason: string_too_long"),
        ({"outcome": "executed"}, "payload.outcome: literal_error"),
        ({"disposition": "declined"}, "payload.disposition: literal_error"),
        # The parts that were left out.
        (
            {"unusable": [unusable(2, "no_source"), unusable(1, "no_source")]},
            "payload: unusable_out_of_order",
        ),
        (
            {"unusable": [unusable(1, "no_source"), unusable(1, "stray_digit")]},
            "payload: unusable_out_of_order",
        ),
        ({"unusable": thirteen}, "payload.unusable: too_long"),
        (
            {"unusable": [unusable(13, "no_source")]},
            "payload.unusable.0.part: less_than_equal",
        ),
        (
            {"unusable": [unusable(0, "no_source")]},
            "payload.unusable.0.part: greater_than_equal",
        ),
        (
            {"unusable": [unusable(1, "missing_answer")]},
            "payload.unusable.0.rule: literal_error",
        ),
        (
            {"unusable": [unusable(1, "no_source", "p" * 201)]},
            "payload.unusable.0.point: string_too_long",
        ),
        (
            {"unusable": [unusable(1, "no_source", "   ")]},
            "payload.unusable.0.point: string_too_short",
        ),
        (
            {"unusable": [{**unusable(1, "no_source"), "answer": "A made-up answer."}]},
            "payload.unusable.0.answer: extra_forbidden",
        ),
        # The points that were left open.
        ({"left_open": ["A point"] * 6}, "payload.left_open: too_long"),
        ({"left_open": ["p" * 201]}, "payload.left_open.0: string_too_long"),
        ({"left_open": ["A point", " "]}, "payload.left_open.1: string_too_short"),
        # The model, the version and the counts.
        ({"model": ""}, "payload.model: string_too_short"),
        ({"prompt_version": "v" * 201}, "payload.prompt_version: string_too_long"),
        ({"input_tokens": -1}, "payload.input_tokens: greater_than_equal"),
        ({"cache_write_tokens": "3"}, "payload.cache_write_tokens: int_type"),
        ({"sections_sent": -1}, "payload.sections_sent: greater_than_equal"),
        ({"sections_sent": 32_768}, "payload.sections_sent: less_than_equal"),
        # A name the payload does not have, as an answer's or a letter's
        # would be.
        ({"parts": []}, "payload.parts: extra_forbidden"),
    ]
    for fields, detail in cases:
        refused(
            LOG,
            _needs_person(desk, email_id, **fields),
            system,
            "validation_error",
            detail,
        )
    missing = _needs_person(desk, email_id)
    del missing["model"]
    refused(LOG, missing, system, "validation_error", "payload.model: missing")
    assert not OwnerReplyDraft.objects.exists()

    # At each limit the payload is taken: twelve parts in order, five
    # open points and a point of 200 characters, a reason of 500, a model
    # of 200.
    at_the_limits = _needs_person(
        desk,
        email_id,
        disposition="nothing_usable",
        reason=text_of("no answer of the reply could be used", 500),
        unusable=[
            unusable(place, "no_source", text_of("A made-up point", 200))
            for place in range(1, 13)
        ],
        left_open=[text_of(f"Open point {number}", 200) for number in range(1, 6)],
        model="m" * 200,
        prompt_version="v" * 200,
        sections_sent=32_767,
    )
    result = executed(LOG, at_the_limits, system)
    stored = _stored(result["draft_id"])
    assert len(stored["unusable"]) == 12 and len(stored["left_open"]) == 5
    assert len(stored["reason"]) == 500


# --- What the Audit log names -----------------------------------------------------


def _outside_the_payload(entry: dict[str, Any]) -> str:
    """Everything an entry of the list sends but its payload, as text."""
    return json.dumps(
        {name: value for name, value in entry.items() if name != "payload"}
    )


@pytest.mark.django_db
def test_the_logs_entry_names_the_email_and_nothing_a_draft_says(
    desk: Desk, clients: dict[str, ApiClient]
) -> None:
    """protects=the section "Status, readings, Work and what the log
    names" and owner email rule 7: an entry of `log_owner_reply_draft`
    names its owner's email, by its subject and its received day, with
    the email's own address as its target, and holds no character of a
    point, of an open point or of a reason; the entry's stored payload
    holds what its call was sent, and nothing else an entry sends does;
    fails_when=the thing of an entry of the command, carried out or
    refused, is not the email's, or anything the entry sends beside its
    payload holds the marker of the point, of the open point or of the
    reason, as when a thing's name is taken from a point; the entry is
    not of the draft's association; or the stored payload does not hold
    the three, which the spec says it does;
    no_claim=one draft carried out and one call refused as
    `already_drafted`, each text with a marker that stands nowhere else.
    The subject holds no marker: it is what a thing shows. The same
    command among a call of every command is work/tests/test_things.py's.
    """
    company = desk.company
    first = company.association_ids[0]
    email_id = receive(
        desk.manager, desk.owner_line, subject=SUBJECT, received_date="2025-03-07"
    )
    payload = _needs_person(
        desk,
        email_id,
        disposition="nothing_usable",
        reason=f"no answer of the reply could be used {REASON_MARKER}",
        unusable=[unusable(1, "no_source", f"A point {POINT_MARKER}")],
        left_open=[f"An open point {OPEN_MARKER}"],
    )
    carried_out = run_command(LOG, payload, _system(desk))
    assert carried_out.outcome == "executed", carried_out
    turned_away = refused(LOG, payload, _system(desk), "already_drafted")

    entries = entries_of(clients["read_only"])
    set_company(company.id)
    for outcome in (carried_out, turned_away):
        entry = entries[str(outcome.audit_id)]
        assert entry["command_name"] == LOG
        assert entry["association_id"] == str(first)
        assert entry["thing"] == email_thing(email_id, SUBJECT, "2025-03-07")
        outside = _outside_the_payload(entry)
        for marker in (POINT_MARKER, OPEN_MARKER, REASON_MARKER):
            assert marker not in outside, marker
        # The stored payload holds what the call was sent, as every
        # command's does, and no page shows one.
        stored = json.dumps(entry["payload"])
        for marker in (POINT_MARKER, OPEN_MARKER, REASON_MARKER):
            assert marker in stored, marker

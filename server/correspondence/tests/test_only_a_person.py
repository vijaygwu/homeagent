"""Only a person finalizes a reply or sets an email aside (criterion 9 of
docs/specs/m4-2-1-owner-emails.md, owner email rule 2): an agent may
propose either and no more, whatever level is set, the system actor is
refused as not allowed, a read-only staff member is refused, and a row
names the staff member who carried the command out. Every test here is
rolled back.
"""

import datetime
from typing import Any
from uuid import UUID, uuid4

import pytest

from actions.actor import Actor, CommandContext
from actions.execute import autonomy_level
from actions.models import AutonomySetting, Proposal
from actions.registry import CONTROL_COMMANDS, CommandDenied, get_command
from actions.tests.world import ROLES, World, audit_entry_of, table_counts
from conftest import executed, run_command
from correspondence.commands import person
from correspondence.models import OwnerEmailHandling, OwnerReply
from correspondence.tests.commands_support import (
    ANOTHER_DIGEST,
    DECLARATION,
    FINALIZE,
    PERSON_ONLY,
    SET_ASIDE,
    THE_THREE_ROLES,
    Desk,
    denied,
    digest,
    ended,
    figure_line,
    refused,
    section_line,
    state,
)
from correspondence.tests.support import (
    correspondence_rows,
    database_day,
    figure,
    finalize_payload,
    part,
    reply_body,
    run_sql,
    section,
    set_aside,
)
from ledger.tests.actors import system_actor

ANSWER = "The community's name is set in the declaration."
LETTER = f"{ANSWER}\n{section_line(DECLARATION, '1', 'Name')}"


@pytest.fixture
def desk(world: World) -> Desk:
    return Desk(world)


def _ready(desk: Desk, command: str, email_id: UUID | None = None) -> dict[str, Any]:
    """A payload a person's call of the command is carried out with, for
    an email of its own or for that one: a reply of the fixture's first
    association that cites a section, or a setting aside."""
    email_id = email_id or desk.email()
    if command == SET_ASIDE:
        return {"email_id": str(email_id), "reason": "no_reply_needed", "note": None}
    company = desk.company
    body = reply_body(company, [part(ANSWER, section(company.document_id, "1"))])
    return finalize_payload(email_id, body, digest(LETTER))


def _who(email_id: Any) -> tuple[UUID | None, UUID | None]:
    """The person of an email's reply, and of its handling."""
    return (
        OwnerReply.objects.filter(email_id=email_id)
        .values_list("staff_user_id", flat=True)
        .first(),
        OwnerEmailHandling.objects.filter(email_id=email_id)
        .values_list("staff_user_id", flat=True)
        .first(),
    )


def _proposed(desk: Desk, command: str, payload: dict[str, Any]) -> Proposal:
    """An agent's call that must end as a proposal and store nothing of
    the three tables: the proposal."""
    rows, counts = state()
    outcome = run_command(command, payload, desk.world.agent)
    assert ended(outcome) == ("proposed", None, None), outcome
    assert outcome.result is not None and set(outcome.result) == {"proposal_id"}
    assert state() == (
        rows,
        {
            **counts,
            "proposal": counts["proposal"] + 1,
            "command_result": counts["command_result"] + 1,
            "audit_entry": counts["audit_entry"] + 1,
        },
    )
    return Proposal.objects.get(pk=outcome.result["proposal_id"])


def _blocked(desk: Desk, command: str, payload: dict[str, Any]) -> None:
    """An agent's call that must end `blocked_off` and store nothing but
    its audit entry."""
    rows, counts = state()
    outcome = run_command(command, payload, desk.world.agent)
    assert (*ended(outcome), outcome.result) == (
        "blocked_off",
        "blocked_off",
        "blocked_off",
        None,
    ), outcome
    assert state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 1})


def _set_level(desk: Desk, command: str, level: str, scope: UUID | None) -> None:
    """Set a level with `set_autonomy_level`, for the company or for one
    association."""
    payload: dict[str, Any] = {"command_name": command, "level": level}
    if scope is not None:
        payload["association_id"] = str(scope)
    executed("set_autonomy_level", payload, desk.world.admin)


def test_person_gives_a_staff_member_and_refuses_every_other_caller() -> None:
    """protects=owner email rule 2: the one function the two handlers
    call first gives the staff member who calls, and refuses an agent and
    the system actor, so that a handler an agent were ever let through to
    would still write no row for one;
    fails_when=`person` gives an id for an agent, for the system actor or
    for a staff actor with no id, refuses them another way than
    `CommandDenied`, or refuses a staff member;
    no_claim=the function alone, with actors made here; an agent's call
    reaches no handler while `agent_may_execute` is false, which the
    tests below hold.
    """
    company_id, staff_id = uuid4(), uuid4()

    def asked_by(actor: Actor) -> CommandContext:
        return CommandContext(actor=actor, company_id=company_id, request_id=uuid4())

    staff = Actor(type="staff", id=staff_id, company_id=company_id)
    assert person(asked_by(staff)) == staff_id
    for actor in (
        Actor(type="agent", id=uuid4(), company_id=company_id),
        Actor.system(company_id),
        Actor(type="staff", id=None, company_id=company_id),
    ):
        with pytest.raises(CommandDenied):
            person(asked_by(actor))


@pytest.mark.django_db
@pytest.mark.parametrize("command", PERSON_ONLY)
def test_a_person_of_three_roles_carries_it_out_and_no_other_actor(
    desk: Desk, command: str
) -> None:
    """protects=criterion 9 and owner email rule 2: an admin, a manager
    and an accountant each finalize a reply and set an email aside, a
    read-only staff member is refused, and the system actor is refused as
    not allowed;
    fails_when=one of the three roles is refused, or the reply's or the
    handling's `staff_user_id` is not the caller's; a read-only member's
    call is carried out or ends as anything but `denied_permission` with
    `forbidden`; the system actor's call is carried out, ends as anything
    but `denied_permission` with `forbidden`, as `failed` where the
    handler went on with no person, or stores anything but its audit
    entry; `agent_may_execute` is true, the command is a control command,
    it moves money, or its roles are not the three; or the audit entry of
    a reply names no association and that of a setting aside names one;
    no_claim=one person of each role, and an email of its own for each
    call.
    """
    registered = get_command(command)
    assert registered.agent_may_execute is False
    assert registered.moves_money is False
    assert command not in CONTROL_COMMANDS
    assert registered.permission_roles == THE_THREE_ROLES
    world = desk.world
    association_id = desk.company.association_ids[0] if command == FINALIZE else None

    for role in ROLES:
        payload = _ready(desk, command)
        if role == "read_only":
            denied(command, payload, world.actors[role])
            assert _who(payload["email_id"]) == (None, None)
            continue
        outcome = run_command(command, payload, world.actors[role])
        assert ended(outcome) == ("executed", None, None), (role, outcome)
        person = world.staff_ids[role]
        assert _who(payload["email_id"]) == (
            person if command == FINALIZE else None,
            person,
        ), role
        entry = audit_entry_of(outcome)
        assert (entry.actor_type, entry.actor_id, entry.association_id) == (
            "staff",
            person,
            association_id,
        )

    # The system actor passes the permission step and is refused by the
    # handler: a row's person is always a person.
    payload = _ready(desk, command)
    by_system = denied(command, payload, system_actor(desk.company.id))
    assert _who(payload["email_id"]) == (None, None)
    entry = audit_entry_of(by_system)
    assert (entry.actor_type, entry.actor_id, entry.association_id) == (
        "system",
        None,
        association_id,
    )
    # A person then carries the very same payload out.
    assert run_command(command, payload, desk.manager).outcome == "executed"


@pytest.mark.django_db
@pytest.mark.parametrize("command", PERSON_ONLY)
def test_the_system_actor_is_refused_before_anything_is_read(
    desk: Desk, command: str
) -> None:
    """protects=owner email rule 2 and "Commands": each of the two
    handlers calls `person` first, before it reads the email, so the
    system actor's call always ends as not allowed and never by a code
    that says something of the email;
    fails_when=the system actor's call of a payload a person is refused
    with ends as that person's does, `rejected_invalid` with the
    handler's own code, or is carried out, as when the handler looks at
    the email before it looks at the caller;
    no_claim=an email that is finished, which a person's call is refused
    for with `already_finished`, and for a reply a digest of another
    letter and a source that is none.
    """
    company = desk.company
    finished = desk.email()
    assert set_aside(desk.manager, finished).outcome == "executed"
    cases: list[tuple[dict[str, Any], str, str | None]] = [
        (_ready(desk, command, finished), "already_finished", None)
    ]
    if command == FINALIZE:
        waiting = desk.email()
        cases += [
            (
                {**_ready(desk, FINALIZE, waiting), "letter_sha256": ANOTHER_DIGEST},
                "another_letter",
                None,
            ),
            (
                finalize_payload(
                    waiting,
                    reply_body(
                        company, [part(ANSWER, section(company.document_id, "9"))]
                    ),
                    digest(LETTER),
                ),
                "unknown_source",
                "part 1, source 1",
            ),
        ]
    for payload, code, detail in cases:
        refused(command, payload, desk.manager, code, detail)
        denied(command, payload, system_actor(company.id))


@pytest.mark.django_db
@pytest.mark.parametrize("command", PERSON_ONLY)
def test_an_agent_proposes_and_no_more_whatever_level_is_set(
    desk: Desk, command: str
) -> None:
    """protects=criterion 9, owner email rule 2 and design rule 2: an
    agent's call of `finalize_owner_reply` and of `set_owner_email_aside`
    is a proposal with no level set, at `suggest` and at a stored `auto`,
    and refused at `off`, and stores no reply and no handling; a reply is
    held to the level of its own association and a setting aside to the
    company's;
    fails_when=an agent's call is carried out at any level, is not
    proposed with no level set, at `suggest` or at a stored `auto`, is
    not `blocked_off` at `off`, or writes a row of the three tables;
    `auto` can be set for the command, for the company or for an
    association; a reply's proposal names no association, or another, or
    a setting aside's names one; a reply is blocked by `off` set for
    another association, or a setting aside by `off` set for an
    association and not for the company;
    no_claim=one agent; `suggest` and `off` are set with
    `set_autonomy_level`, and the stored row of `auto`, which that
    command refuses, is written by raw SQL around it.
    """
    company = desk.company
    first, second = company.association_ids
    # The scope the command's level is read for: a reply's association,
    # and the company for a setting aside, which names none.
    scope = first if command == FINALIZE else None
    payload = _ready(desk, command)
    email_id = payload["email_id"]

    # With no level set: a proposal.
    assert not AutonomySetting.objects.filter(command_name=command).exists()
    assert autonomy_level(scope, command) == "suggest"
    proposal = _proposed(desk, command, payload)
    assert (
        proposal.command_name,
        proposal.reason,
        proposal.status,
        proposal.association_id,
        proposal.proposed_by_agent_id,
        proposal.payload,
    ) == (command, "suggest", "pending", scope, company.agent_id, payload)

    # `auto` cannot be set, for the company or for an association.
    for where in ({}, {"association_id": str(first)}):
        refused(
            "set_autonomy_level",
            {**where, "command_name": command, "level": "auto"},
            desk.world.admin,
            "validation_error",
            "payload: level_not_allowed",
        )
    assert not AutonomySetting.objects.filter(command_name=command).exists()

    # At `suggest`, set with the command: a proposal.
    _set_level(desk, command, "suggest", scope)
    assert autonomy_level(scope, command) == "suggest"
    _proposed(desk, command, payload)

    # At a stored `auto`, written around the command: still a proposal.
    run_sql(
        "UPDATE autonomy_setting SET level = 'auto' WHERE command_name = %s", [command]
    )
    assert autonomy_level(scope, command) == "auto"
    _proposed(desk, command, payload)

    # `off` set where the command's level is not read blocks nothing: for
    # another association than the reply's, and for an association where
    # the command names none.
    _set_level(desk, command, "off", second if command == FINALIZE else first)
    _proposed(desk, command, payload)

    # At `off`: blocked, and no proposal.
    _set_level(desk, command, "off", scope)
    assert autonomy_level(scope, command) == "off"
    _blocked(desk, command, payload)
    assert _who(email_id) == (None, None)
    assert not OwnerEmailHandling.objects.filter(email_id=email_id).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("command", PERSON_ONLY)
def test_a_proposal_a_staff_member_approves_is_carried_out_as_that_person(
    desk: Desk, command: str
) -> None:
    """protects=criterion 9 and owner email rule 2: what an agent
    proposed is carried out by the staff member who approves it, and the
    reply and the handling name that person;
    fails_when=a read-only member or the system actor approves a proposal
    of either command; the approval of an accountant is refused; the row
    it writes names the agent, another person or nobody; the approval's
    result does not hold the command's own; the proposal is not approved
    by that person; or a second approval of the same proposal, or the
    approval of another proposal for the same email, is carried out;
    no_claim=two proposals of one agent for one email, approved by an
    accountant, with the level at `off` by then: an approval is a
    person's call and is held to no level.
    """
    world, company = desk.world, desk.company
    payload = _ready(desk, command)
    email_id = payload["email_id"]
    proposal = _proposed(desk, command, payload)
    twin = _proposed(desk, command, payload)
    _set_level(desk, command, "off", None)

    for actor in (world.actors["read_only"], system_actor(company.id)):
        denied("approve_proposal", {"proposal_id": str(proposal.id)}, actor)
    proposal.refresh_from_db()
    assert proposal.status == "pending"
    assert _who(email_id) == (None, None)

    accountant = world.actors["accountant"]
    rows, counts = correspondence_rows(), table_counts()
    approved = executed(
        "approve_proposal", {"proposal_id": str(proposal.id)}, accountant
    )
    assert approved["status"] == "approved"
    person = world.staff_ids["accountant"]
    assert _who(email_id) == (person if command == FINALIZE else None, person)
    handling = OwnerEmailHandling.objects.get(email_id=email_id)
    if command == FINALIZE:
        reply = OwnerReply.objects.get(email_id=email_id)
        assert approved["result"] == {
            "reply_id": str(reply.id),
            "letter_sha256": digest(LETTER),
        }
        assert (reply.letter, handling.kind, handling.reply_id) == (
            LETTER,
            "replied",
            reply.id,
        )
    else:
        assert approved["result"] == {"handling_id": str(handling.id)}
        assert (handling.kind, handling.reason) == ("set_aside", "no_reply_needed")
    after = correspondence_rows()
    assert after["owner_email"] == rows["owner_email"]
    assert table_counts() == {
        **counts,
        "owner_reply": counts["owner_reply"] + (1 if command == FINALIZE else 0),
        "owner_email_handling": counts["owner_email_handling"] + 1,
        "command_result": counts["command_result"] + 1,
        # The approval's entry, and the entry of the command it carried
        # out.
        "audit_entry": counts["audit_entry"] + 2,
    }
    proposal.refresh_from_db()
    assert (proposal.status, proposal.decided_by_staff_id) == ("approved", person)

    # The email is finished: neither the same proposal nor its twin is
    # carried out a second time.
    refused(
        "approve_proposal",
        {"proposal_id": str(proposal.id)},
        accountant,
        "proposal_not_pending",
    )
    refused(
        "approve_proposal",
        {"proposal_id": str(twin.id)},
        desk.manager,
        "already_finished",
    )
    twin.refresh_from_db()
    assert twin.status == "pending"


@pytest.mark.django_db
def test_an_approval_whose_letter_has_changed_since_is_refused(desk: Desk) -> None:
    """protects=criterion 9 and "The letter": an approval makes the
    letter its proposal holds the digest of or is refused
    `another_letter`, and what stops a person's reply stops an approval
    of one;
    fails_when=a proposal whose digest is of the letter as it read the
    day before, with that day in its figure's line, is approved, or its
    approval ends as anything but `rejected_invalid` with
    `another_letter`, stores a reply or a handling, or leaves the
    proposal anything but pending; a proposal whose figure has changed
    since is approved, or its approval ends as anything but
    `figure_changed`; or a proposal with the digest of the letter of
    today is refused, or its reply names another person than the
    approver;
    no_claim=no test sets a clock: the letter of the day before is
    written out here with the day before the database's date, as a
    proposal made late on that day would hold it; the fixture's home
    `101`, 15,000 cents ahead until a payment of 5,000 is recorded here.
    """
    company, world = desk.company, desk.world
    today = database_day()
    home = company.unit_ids[0]
    body = reply_body(
        company,
        [part("You are paid ahead.", figure("paid_ahead", "$150.00"))],
        unit_id=home,
    )

    def letter(day: datetime.date) -> str:
        return (
            f"You are paid ahead.\n{figure_line('101', day, 'paid_ahead', '$150.00')}"
        )

    def approving(proposal: Proposal, code: str) -> None:
        rows = correspondence_rows()
        outcome = refused(
            "approve_proposal", {"proposal_id": str(proposal.id)}, desk.manager, code
        )
        entry = audit_entry_of(outcome)
        assert (entry.proposal_id, entry.association_id) == (
            proposal.id,
            company.association_ids[0],
        )
        proposal.refresh_from_db()
        assert (proposal.status, proposal.decided_by_staff_id) == ("pending", None)
        assert correspondence_rows() == rows

    yesterday = today - datetime.timedelta(days=1)
    email_id = desk.email()
    stale = _proposed(
        desk, FINALIZE, finalize_payload(email_id, body, digest(letter(yesterday)))
    )
    current = _proposed(
        desk, FINALIZE, finalize_payload(email_id, body, digest(letter(today)))
    )
    other_email = desk.email()
    overtaken = _proposed(
        desk, FINALIZE, finalize_payload(other_email, body, digest(letter(today)))
    )

    # The letter of the day before is another letter today.
    approving(stale, "another_letter")
    # The proposal that holds the digest of today's letter is carried
    # out, as the manager.
    approved = executed(
        "approve_proposal", {"proposal_id": str(current.id)}, desk.manager
    )
    reply = OwnerReply.objects.get(email_id=email_id)
    assert approved["result"]["reply_id"] == str(reply.id)
    assert (reply.letter, reply.as_of, reply.staff_user_id) == (
        letter(today),
        today,
        world.staff_ids["manager"],
    )

    # A payment recorded since the other proposal: its figure has
    # changed, and the approval says so.
    executed(
        "record_owner_payment",
        {
            "unit_id": str(home),
            "received_date": "2025-03-05",
            "amount_cents": 5_000,
            "method": "check",
            "reference": "Made-up check 9",
        },
        world.admin,
    )
    approving(overtaken, "figure_changed")

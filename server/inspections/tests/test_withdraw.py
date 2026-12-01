"""`withdraw_inspection_photograph` (docs/specs/m4-7-1-inspections.md,
"Commands", the command's half of acceptance criterion 11 and of
criterion 8): a photograph added by mistake is withdrawn, once, with a
reason. It is then usable for nothing, and its row and its bytes stay.

The refusals, in the order the spec gives them: `uploads_off`,
`already_withdrawn`, and `in_use` when the photograph holds a finding,
taken back or not, or a notice or a closing names it, or, since the agent
reads the photographs (docs/specs/m4-7-2-photograph-reading.md), a
proposal that names it waits. That a withdrawn
photograph is in no list and no count, and what the Audit log says of it,
is another part's; who may call the command is in test_only_a_person.py.
"""

import re
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from pytest_django.fixtures import Settings

from actions.actor import Actor, CommandContext
from actions.execute import CommandOutcome
from actions.registry import registered_commands
from actions.tests.world import World, audit_entry_of, table_counts
from conftest import TwoCompanies, run_command, staff_actor
from inspections.models import (
    InspectionFinding,
    InspectionPhotograph,
    InspectionPhotographImage,
    InspectionPhotographWithdrawal,
    ViolationClosing,
    ViolationNotice,
)
from inspections.rules import photograph_in_use
from inspections.tests import files
from inspections.tests.reading import read
from inspections.tests.readings_support import (
    approved,
    log_reading,
    look,
    propose_closing,
    propose_finding,
    rejected,
    second_agent,
)
from inspections.tests.support import (
    CLOSE,
    FINDING,
    LAWN,
    VEHICLES,
    WITHDRAW,
    add_photograph,
    added,
    close_as_cured,
    close_as_withdrawn,
    inspection_rows,
    make_notice,
    record_finding,
    record_rule,
    sha256,
    start_round,
    system,
)
from ledger.tests.actors import system_actor
from tenancy.context import set_company

WHY = "Added to the wrong home."
FEBRUARY = "2025-02-12"
MARCH = "2025-03-12"
# The id of no row.
MISSING = "01960000-0000-7000-8000-00000000dead"
# What a statement that locks a row ends with.
LOCK = re.compile(r"\bFOR (NO KEY )?UPDATE\b")
# The tables the handler reads to decide: whether the photograph is
# withdrawn, and whether a finding, a notice or a closing uses it.
DECIDING = (
    "inspection_photograph_withdrawal",
    "inspection_finding",
    "violation_notice",
    "violation_closing",
)


def _file(name: str) -> bytes:
    """A PNG of 8 by 6 that is a file of its own: `name` stands after its
    last chunk."""
    return files.PNG_8_BY_6 + name.encode()


def _withdraw(
    actor: Actor, photograph_id: UUID | str, why: Any = WHY
) -> CommandOutcome:
    return run_command(
        WITHDRAW, {"photograph_id": str(photograph_id), "why": why}, actor
    )


def _state() -> tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]]:
    """Every row of the ten tables, and the row count of every table."""
    return inspection_rows(), table_counts()


def _is_refused(
    outcome: CommandOutcome,
    code: str,
    before: tuple[dict[str, list[tuple[Any, ...]]], dict[str, int]],
) -> None:
    """The call ended `rejected_invalid` with `code`, and stored nothing
    but its audit entry."""
    assert (outcome.outcome, outcome.error_code, outcome.result) == (
        "rejected_invalid",
        code,
        None,
    ), outcome
    rows, counts = before
    assert _state() == (rows, {**counts, "audit_entry": counts["audit_entry"] + 1})


def _withdrawn(photograph_id: UUID) -> bool:
    return InspectionPhotographWithdrawal.objects.filter(
        photograph_id=photograph_id
    ).exists()


@pytest.mark.django_db
def test_a_photograph_is_withdrawn_and_its_row_and_its_bytes_stay(world: World) -> None:
    """protects=criterion 11 and inspection rule 1: a photograph added by
    mistake is taken back by a row of its own, and nothing is changed or
    deleted for it;
    fails_when=the admin's call is not carried out; its result holds
    anything but the withdrawal's id; it stores more or less than one row
    of `inspection_photograph_withdrawal`, or that row does not hold the
    photograph, the reason as it was given and the admin as the one who
    withdrew it; or a row of the nine other tables, the photograph's own
    or the row of its bytes among them, is changed or gone;
    no_claim=the photograph is one the system actor added, with no
    finding; what the readings then show is another part's.
    """
    content = _file("one")
    round_id = start_round(world, FEBRUARY)
    photograph_id = added(system(world), round_id, world.company.unit_ids[0], content)
    rows, counts = _state()

    outcome = _withdraw(world.admin, photograph_id)
    assert (outcome.outcome, outcome.error_code) == ("executed", None), outcome
    assert outcome.result is not None
    assert set(outcome.result) == {"withdrawal_id"}
    withdrawal = InspectionPhotographWithdrawal.objects.get(
        pk=outcome.result["withdrawal_id"]
    )
    assert (
        withdrawal.company_id,
        withdrawal.photograph_id,
        withdrawal.why,
        withdrawal.withdrawn_by_type,
        withdrawal.withdrawn_by_id,
    ) == (world.company.id, photograph_id, WHY, "staff", world.admin.id)

    after = inspection_rows()
    table = "inspection_photograph_withdrawal"
    assert len(after[table]) == len(rows[table]) + 1
    assert {name: found for name, found in after.items() if name != table} == {
        name: found for name, found in rows.items() if name != table
    }
    assert table_counts() == {
        **counts,
        table: counts[table] + 1,
        "command_result": counts["command_result"] + 1,
        "audit_entry": counts["audit_entry"] + 1,
    }
    image = InspectionPhotographImage.objects.get(photograph_id=photograph_id)
    assert (bytes(image.content), image.sha256) == (content, sha256(content))
    entry = audit_entry_of(outcome)
    assert (entry.command_name, entry.outcome, entry.association_id, entry.payload) == (
        WITHDRAW,
        "executed",
        world.association_id,
        {"photograph_id": str(photograph_id), "why": WHY},
    )


@pytest.mark.django_db
def test_a_photograph_is_withdrawn_once(world: World) -> None:
    """protects=criterion 11: a photograph is withdrawn once: a second
    withdrawal is refused with `already_withdrawn`, whoever asks;
    fails_when=a second call for a withdrawn photograph, by the person who
    withdrew it, by another person or by the system actor, with the same
    reason or another, ends as anything but `rejected_invalid` with
    `already_withdrawn`, or stores anything but its audit entry; or
    another photograph of the same home and round can then not be
    withdrawn;
    no_claim=each call is under a key of its own.
    """
    home = world.company.unit_ids[0]
    round_id = start_round(world, FEBRUARY)
    photograph_id = added(system(world), round_id, home, _file("one"))
    twin = added(system(world), round_id, home, _file("two"))
    assert _withdraw(world.admin, photograph_id).outcome == "executed"
    for actor, why in (
        (world.admin, WHY),
        (world.actors["manager"], "It shows the house next door."),
        (system(world), WHY),
    ):
        before = _state()
        _is_refused(_withdraw(actor, photograph_id, why), "already_withdrawn", before)
    assert InspectionPhotographWithdrawal.objects.count() == 1
    assert _withdraw(world.actors["manager"], twin).outcome == "executed"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "use",
    [
        "a finding that stands",
        "a finding that was taken back",
        "a notice that names it",
        "a closing that names it",
    ],
)
def test_a_photograph_that_is_in_use_stays(world: World, use: str) -> None:
    """protects=criterion 11: evidence is not taken away: a photograph
    that holds a finding, taken back or not, or that a notice or a closing
    names, is refused with `in_use` and stays, shown as it was;
    fails_when=the withdrawal of a photograph that holds a finding of an
    open violation, of one whose violation was closed as withdrawn, of
    one a notice names, or of one a closing names as showing the violation
    put right ends as anything but `rejected_invalid` with `in_use`, for
    a person or for the system actor, or stores anything but its audit
    entry; or a photograph of the same home that nothing uses can then
    not be withdrawn;
    no_claim=a notice names the photograph of its violation's latest
    sighting, which holds a finding too: that a notice alone keeps a
    photograph is the next test's. The closing's photograph holds no
    finding and no notice names it.
    """
    home = world.company.unit_ids[0]
    record_rule(world, LAWN)
    first_round = start_round(world, FEBRUARY)
    later_round = start_round(world, MARCH)
    seen = added(system(world), first_round, home, _file("seen"))
    later = added(system(world), later_round, home, _file("later"))
    unused = added(system(world), later_round, home, _file("unused"))
    violation_id = record_finding(world, seen)["violation_id"]

    in_use = seen
    if use == "a finding that was taken back":
        close_as_withdrawn(world, violation_id)
    elif use == "a notice that names it":
        notice = make_notice(world, violation_id, "2025-02-14", "2025-02-28")
        named = ViolationNotice.objects.get(pk=notice["notice_id"]).photograph_id
        assert named == seen
    elif use == "a closing that names it":
        closing_id = close_as_cured(world, violation_id, later)
        assert ViolationClosing.objects.get(pk=closing_id).photograph_id == later
        assert not InspectionFinding.objects.filter(photograph_id=later).exists()
        assert not ViolationNotice.objects.filter(photograph_id=later).exists()
        in_use = later

    for actor in (world.admin, world.actors["manager"], system(world)):
        before = _state()
        _is_refused(_withdraw(actor, in_use), "in_use", before)
    assert not _withdrawn(in_use)
    assert _withdraw(world.admin, unused).outcome == "executed"


@pytest.mark.django_db
def test_a_notice_alone_keeps_the_photograph_it_names(world: World) -> None:
    """protects=criterion 11: a letter's photograph is never taken away:
    the withdrawal asks whether a notice names the photograph, and does
    not rest on the photograph holding a finding as well;
    fails_when=the withdrawal of a photograph that a notice names, and
    that holds no finding and is named by no closing, ends as anything but
    `rejected_invalid` with `in_use`, or stores anything but its audit
    entry;
    no_claim=the notice is stored by the test, around the command, for a
    photograph of the home that holds no finding: `make_violation_notice`
    names the photograph of the latest sighting, which always holds one,
    so no call of the commands leaves such a row. Whether one ever could
    is not shown.
    """
    home = world.company.unit_ids[0]
    rule_id = record_rule(world, LAWN)
    round_id = start_round(world, FEBRUARY)
    seen = added(system(world), round_id, home, _file("seen"))
    beside_it = added(system(world), round_id, home, _file("beside it"))
    violation_id = record_finding(world, seen)["violation_id"]
    ViolationNotice.objects.create(
        company_id=world.company.id,
        violation_id=violation_id,
        number=1,
        notice_date="2025-02-14",
        cure_by="2025-02-28",
        rule_id=rule_id,
        letter="A letter stored by the test.",
        photograph_id=beside_it,
        made_by_type="system",
        made_by_id=None,
    )
    assert not InspectionFinding.objects.filter(photograph_id=beside_it).exists()
    assert not ViolationClosing.objects.filter(photograph_id=beside_it).exists()
    before = _state()
    _is_refused(_withdraw(world.admin, beside_it), "in_use", before)
    assert not _withdrawn(beside_it)


@pytest.mark.django_db
def test_a_photograph_that_a_waiting_proposal_names_stays(world: World) -> None:
    """protects=criterion 8 of docs/specs/m4-7-2-photograph-reading.md: a
    photograph that a waiting proposal names cannot be withdrawn, so that
    no proposal waits for good on a photograph nobody can open, and the
    photograph's reading says so by the same rule as the command;
    fails_when=the withdrawal of a photograph on which a proposed finding
    waits, the runner's or another agent's, or from which a proposed
    closing waits, ends as anything but `rejected_invalid` with `in_use`,
    or stores anything but its audit entry; the withdrawal is still
    refused once that proposal was rejected, and nothing else uses the
    photograph; a proposal that names another photograph, a reading or a
    person's look keeps a photograph; a photograph whose proposed finding
    was approved, which then holds the finding, or whose proposed closing
    was approved, which the closing then names, can be withdrawn; or, in
    any of these, the reading's `may_withdraw` or `photograph_in_use`
    says another thing than the command does;
    no_claim=photographs of homes of their own, withdrawn by the admin
    on a copy that takes one in; the words of `in_use` are the page's.
    """
    record_rule(world, LAWN)
    february = start_round(world, FEBRUARY)
    march = start_round(world, MARCH)
    client = world.client("read_only")
    set_company(world.company.id)

    def photograph(round_id: UUID = february, home: UUID | None = None) -> UUID:
        content = _file(f"photograph {world.number()}")
        return added(system(world), round_id, home or world.fresh_unit(), content)

    def stays(photograph_id: UUID) -> None:
        """The command refuses, and the reading says so beforehand."""
        assert photograph_in_use(photograph_id) is True
        shown = read(client, f"/api/inspection-photographs/{photograph_id}")
        assert shown["may_withdraw"] is False
        set_company(world.company.id)
        before = _state()
        _is_refused(_withdraw(world.admin, photograph_id), "in_use", before)
        assert not _withdrawn(photograph_id)

    def goes(photograph_id: UUID) -> None:
        """The reading says it may be withdrawn, and the command does."""
        assert photograph_in_use(photograph_id) is False
        shown = read(client, f"/api/inspection-photographs/{photograph_id}")
        assert shown["may_withdraw"] is True
        set_company(world.company.id)
        assert _withdraw(world.admin, photograph_id).outcome == "executed"
        assert _withdrawn(photograph_id)

    # A proposed finding that waits, the fixture's agent's or another's;
    # once it was rejected nothing keeps the photograph.
    for agent in (world.agent, second_agent(world)):
        on_it = photograph()
        proposal_id = propose_finding(world, on_it, agent=agent)
        stays(on_it)
        rejected(world, proposal_id)
        goes(on_it)
    # Approved, the finding itself keeps it.
    on_it = photograph()
    approved(world, propose_finding(world, on_it))
    assert InspectionFinding.objects.filter(photograph_id=on_it).exists()
    stays(on_it)

    # A proposed closing that waits from it, with the field the runner
    # sets and without; once rejected nothing keeps it, and once approved
    # the closing names it.
    for from_readings, decide in ((True, "reject"), (False, "reject"), (True, "ok")):
        home = world.fresh_unit()
        violation_id = record_finding(world, photograph(february, home))["violation_id"]
        later = photograph(march, home)
        log_reading(world, later)
        proposal_id = propose_closing(world, violation_id, later, from_readings)
        # A photograph of the same round that the proposal does not name.
        beside_it = photograph(march, home)
        stays(later)
        if decide == "reject":
            rejected(world, proposal_id)
            goes(later)
            goes(beside_it)
        else:
            goes(beside_it)
            approved(world, proposal_id)
            assert ViolationClosing.objects.filter(photograph_id=later).exists()
            stays(later)

    # A reading and a person's look keep nothing, and neither does a
    # proposal that names another photograph.
    read_clean, handed_over, looked_at, other = (photograph() for _ in range(4))
    log_reading(world, read_clean)
    log_reading(world, handed_over, "declined")
    look(world, looked_at)
    propose_finding(world, other)
    for photograph_id in (read_clean, handed_over, looked_at):
        goes(photograph_id)
    stays(other)


@pytest.mark.django_db
def test_a_withdrawn_photograph_holds_no_finding_and_closes_no_violation(
    world: World,
) -> None:
    """protects=criterion 11: a withdrawn photograph is usable for
    nothing: no finding is recorded on it and no violation is closed by
    it, each refused with `withdrawn`;
    fails_when=after a photograph's withdrawal a finding on it, of a kind
    whose rule is in force, ends as anything but `rejected_invalid` with
    `withdrawn`; a closing of the home's open violation as put right that
    names it ends as anything but `rejected_invalid` with `withdrawn`;
    either stores anything but its audit entry; or the same finding and
    the same closing are not taken for a photograph of the same home and
    round that was not withdrawn, so that something else had stopped
    them;
    no_claim=the finding tried is of vehicles and the violation is of the
    lawn, so that the twin photograph can take the one and then close the
    other; what else stops a finding or a closing is another part's.
    """
    home = world.company.unit_ids[0]
    record_rule(world, LAWN)
    record_rule(world, VEHICLES)
    first_round = start_round(world, FEBRUARY)
    later_round = start_round(world, MARCH)
    seen = added(system(world), first_round, home, _file("seen"))
    mistaken = added(system(world), later_round, home, _file("mistaken"))
    twin = added(system(world), later_round, home, _file("twin"))
    violation_id = record_finding(world, seen)["violation_id"]
    assert _withdraw(world.admin, mistaken).outcome == "executed"

    def find(photograph_id: UUID) -> CommandOutcome:
        return run_command(
            FINDING,
            {
                "photograph_id": str(photograph_id),
                "kind": VEHICLES,
                "observation": "A trailer stands on the driveway.",
            },
            world.admin,
        )

    def close(photograph_id: UUID) -> CommandOutcome:
        return run_command(
            CLOSE,
            {
                "violation_id": str(violation_id),
                "reason": "cured",
                "photograph_id": str(photograph_id),
                "note": "",
            },
            world.admin,
        )

    before = _state()
    _is_refused(find(mistaken), "withdrawn", before)
    before = _state()
    _is_refused(close(mistaken), "withdrawn", before)
    # The twin, which was not withdrawn, takes both.
    assert find(twin).outcome == "executed"
    assert close(twin).outcome == "executed"
    assert not InspectionFinding.objects.filter(photograph_id=mistaken).exists()
    assert not ViolationClosing.objects.filter(photograph_id=mistaken).exists()


@pytest.mark.django_db
def test_the_same_file_is_taken_again_once_the_first_was_withdrawn(
    world: World,
) -> None:
    """protects=criterion 11: a person who added a picture to the wrong
    home, or by mistake, withdraws it and adds the same file again, to the
    same home in the same round;
    fails_when=a staff member's second call with a file for a home and a
    round is not refused with `duplicate` while the first photograph
    stands; is not carried out once the first was withdrawn; gives the
    first photograph's id; or leaves the first photograph not withdrawn
    or the second withdrawn;
    no_claim=the file is one the system actor added to another round, as
    a person can add no other; the second call is under a key of its own,
    as the page makes one when the form opens anew.
    """
    content = _file("the world's")
    home = world.company.unit_ids[0]
    added(system(world), start_round(world, FEBRUARY), home, content)
    round_id = start_round(world, "2025-04-07")
    first = added(world.admin, round_id, home, content)
    refused = add_photograph(world.admin, round_id, home, content)
    assert (refused.outcome, refused.error_code) == ("rejected_invalid", "duplicate")

    assert _withdraw(world.admin, first).outcome == "executed"
    second = added(world.admin, round_id, home, content)
    assert second != first
    assert (_withdrawn(first), _withdrawn(second)) == (True, False)
    assert list(
        InspectionPhotograph.objects.filter(round_id=round_id)
        .order_by("id")
        .values_list("id", "unit_id", "sha256")
    ) == [(first, home, sha256(content)), (second, home, sha256(content))]


@pytest.mark.django_db
def test_a_copy_that_takes_in_none_refuses_a_persons_withdrawal(
    world: World, settings: Settings
) -> None:
    """protects=criterion 8: a visitor of a hosted copy cannot hide the
    demo's pictures for good: with `PHOTOGRAPH_UPLOADS` false a staff
    member's withdrawal ends `uploads_off`, before anything of the
    photograph is looked at, and the system actor's is carried out;
    fails_when=with the setting false an admin's or a manager's call
    ends as anything but `rejected_invalid` with `uploads_off`, or stores
    anything but its audit entry, for a photograph that could be
    withdrawn, for one that holds a finding, which must not end `in_use`,
    and for one that is withdrawn already, which must not end
    `already_withdrawn`; the system actor's call is not carried out; or,
    with the setting true again, the three calls do not end as carried
    out, `in_use` and `already_withdrawn`;
    no_claim=the setting is set in the test; `already_withdrawn` and
    `in_use` cannot both be met by one photograph, so their order is not
    shown.
    """
    home = world.company.unit_ids[0]
    record_rule(world, LAWN)
    round_id = start_round(world, FEBRUARY)
    free = added(system(world), round_id, home, _file("free"))
    used = added(system(world), round_id, home, _file("used"))
    gone = added(system(world), round_id, home, _file("gone"))
    by_system = added(system(world), round_id, home, _file("by the system"))
    record_finding(world, used)
    assert _withdraw(world.admin, gone).outcome == "executed"

    settings.PHOTOGRAPH_UPLOADS = False
    for photograph_id in (free, used, gone):
        for role in ("admin", "manager"):
            before = _state()
            outcome = _withdraw(world.actors[role], photograph_id)
            _is_refused(outcome, "uploads_off", before)
    carried_out = _withdraw(system(world), by_system)
    assert (carried_out.outcome, carried_out.error_code) == ("executed", None)
    assert _withdrawn(by_system) and not _withdrawn(free)

    settings.PHOTOGRAPH_UPLOADS = True
    assert _withdraw(world.admin, free).outcome == "executed"
    before = _state()
    _is_refused(_withdraw(world.admin, used), "in_use", before)
    before = _state()
    _is_refused(_withdraw(world.admin, gone), "already_withdrawn", before)


@pytest.mark.django_db
def test_the_homes_lock_is_taken_before_anything_is_decided(world: World) -> None:
    """protects=a withdrawal and a finding on the same photograph run one
    after the other, so that a photograph is never withdrawn while a
    finding is being recorded on it: the handler takes the home's lock
    before it asks whether the photograph is withdrawn or in use;
    fails_when=the handler sends no statement that reads the home's row
    for an update, locks more than that one row, or reads a withdrawal, a
    finding, a notice or a closing before it holds the lock;
    no_claim=the handler is run by itself, outside the action layer, in
    one transaction; the photograph's own row is read before the lock,
    since it names the home. Two calls at the same moment need two
    connections and a test that commits, and are not shown here.
    """
    command = registered_commands()[WITHDRAW]
    round_id = start_round(world, FEBRUARY)
    photograph_id = added(
        system(world), round_id, world.company.unit_ids[0], _file("one")
    )
    valid = command.Payload.model_validate(
        {"photograph_id": str(photograph_id), "why": WHY}
    )
    ctx = CommandContext(
        actor=world.admin, company_id=world.company.id, request_id=uuid4()
    )
    with CaptureQueriesContext(connection) as captured:
        command.handle(valid, ctx)
    statements = [query["sql"] for query in captured.captured_queries]
    locking = [index for index, sql in enumerate(statements) if LOCK.search(sql)]
    assert len(locking) == 1, statements
    assert 'FROM "unit"' in statements[locking[0]]
    deciding = [
        index
        for index, sql in enumerate(statements)
        if any(f'"{table}"' in sql for table in DECIDING)
    ]
    assert len(deciding) >= len(DECIDING), statements
    assert locking[0] < min(deciding), statements


@pytest.mark.django_db
@pytest.mark.parametrize(
    "why",
    ["", "   ", "x" * 301, None, 7],
    ids=["no character", "spaces alone", "301 characters", "nothing", "a number"],
)
def test_a_withdrawal_says_why_in_1_to_300_characters(world: World, why: Any) -> None:
    """protects=a withdrawal always says why, in words a person can read
    in the log: a reason of no character, of spaces alone, of 301
    characters, or that is no text withdraws nothing;
    fails_when=such a call ends as anything but `rejected_invalid` with
    `validation_error`, or stores anything but its audit entry; or a
    reason of exactly 300 characters, or of one, is not carried out or is
    stored as other words;
    no_claim=the refusal's text is not held.
    """
    home = world.company.unit_ids[0]
    round_id = start_round(world, FEBRUARY)
    photograph_id = added(system(world), round_id, home, _file("one"))
    twin = added(system(world), round_id, home, _file("two"))
    before = _state()
    _is_refused(_withdraw(world.admin, photograph_id, why), "validation_error", before)
    for taken, words in ((photograph_id, "y" * 300), (twin, "z")):
        outcome = _withdraw(world.admin, taken, words)
        assert outcome.outcome == "executed", outcome
        stored = InspectionPhotographWithdrawal.objects.get(photograph_id=taken)
        assert stored.why == words


@pytest.mark.django_db
def test_a_withdrawal_names_no_photograph_of_another_company(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=no withdrawal reaches across companies: another company's
    photograph is as one that does not exist, and so is an id of no row;
    fails_when=the withdrawal of another company's photograph, or of an id
    no photograph has, ends as anything but `rejected_invalid` with
    `not_found`, or stores anything but its audit entry; or the other
    company's photograph is withdrawn;
    no_claim=the fence itself is another part's.
    """
    theirs = two_companies.b
    set_company(theirs.id)
    their_round = run_command(
        "start_inspection_round",
        {"association_id": str(theirs.association_ids[0]), "walked_on": FEBRUARY},
        staff_actor(theirs.admin_id),
    )
    assert their_round.result is not None
    their_photograph = added(
        system_actor(theirs.id),
        their_round.result["round_id"],
        theirs.unit_ids[0],
        _file("theirs"),
    )
    set_company(world.company.id)
    for photograph_id in (their_photograph, MISSING):
        before = _state()
        _is_refused(_withdraw(world.admin, photograph_id), "not_found", before)
    set_company(theirs.id)
    assert not _withdrawn(their_photograph)
    set_company(world.company.id)

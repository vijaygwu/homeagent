"""The demo's step of the three bills to check, with real commands, on the
world of seed 1 at the small scale (docs/specs/a1-agent-track-record.md,
"The demo, and the gate", criterion 24; hosting rule 4 of CLAUDE.md).

A hosted copy holds what the first 81 steps loaded. Its next release runs
the whole list on that database: the 81 are found there, and the 82nd step
executes. Every release after that runs it again, on a database that
visitors have used, and it must then end well and execute nothing: a release
that fails is a deploy that fails.

Nothing is stubbed. The one thing that differs from a host is the scale, as
in server/world/tests/test_owner_questions_demo.py. What the full world then
holds, 52 proposals that wait, is held by scripts/check_prod.sh. Every test
here is rolled back.
"""

import dataclasses
import shutil
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import get_commands

from accounts.models import StaffUser
from actions.models import AutonomySetting, Proposal
from agents import checks
from agents.invoice import RunStopped
from agents.management.commands import seed_invoice_checks as seeding
from agents.models import InboundEmail, InvoiceCheck, InvoiceCoding
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD, ApiClient, executed
from tenancy.context import set_company
from tenancy.models import Vendor
from world import demo
from world.management.commands import load_demo as command
from world.tests.loading import Json, read_id_map, run
from world.tests.owner_mailing import MANAGER, person
from world.tests.test_load_demo import expected_steps

# The steps a hosted copy had run before this piece, and the list's length
# with its one.
BEFORE = 81
ALL = 82
SEED = "seed_invoice_checks"
KEYS = ["check:1", "check:2", "check:3"]
# The matchings of the fourteen reconciled months, once more at a second
# load.
MATCHING = "match_bank_statement"
MATCHINGS = 28
# What the step leaves, an entry for each call. The agent is there, made by
# the step of the inbox's first emails.
BY_COMMAND = {
    "receive_invoice_email": 3,
    "record_vendor_invoice proposed": 3,
    "log_invoice_coding": 3,
}


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


def entries(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def queue(client: ApiClient, company_id: UUID) -> dict[str, Json]:
    """Each kind of the whole company's work, by its name."""
    response = client.get("/api/work/queue", {"scope": "all"})
    assert response.status_code == 200, response.content
    set_company(company_id)
    return {kind["kind"]: kind for kind in response.json()["kinds"]}


def test_the_step_is_the_demos_82nd() -> None:
    """protects=hosting rule 4: `load_demo` holds its new step after every
    step a hosted copy holds, and no step that exists is changed;
    fails_when=the list holds another number of steps than 82; the step is
    missing, stands twice or anywhere but at the end; it is given anything
    but the folder, writes a report or is handed `--expect-replay`; one of
    the 81 before it is changed or moved; or the help of `load_demo` does
    not name `--steps 81`;
    no_claim=the list alone: the test below runs it.
    """
    folder = Path("/repo/var/world/seed-1-full")
    assert len(demo.DEMO_STEPS) == ALL
    lines = [
        (one.command, one.command_line(folder, expect_replay=True))
        for one in demo.DEMO_STEPS
    ]
    assert lines[BEFORE] == lines[-1] == (SEED, ["--dir", str(folder)])
    assert demo.DEMO_STEPS[BEFORE].report is None
    assert [name for name, _ in lines].count(SEED) == 1
    assert [
        (one.command, one.command_line(folder, expect_replay=False))
        for one in demo.DEMO_STEPS[:BEFORE]
    ] == expected_steps(folder)[:BEFORE]
    assert get_commands()[SEED] == "agents"
    assert "--steps 81" in " ".join(command.Command.help.split())


@pytest.mark.django_db
def test_the_next_release_gains_three_bills_to_check_and_a_later_one_nothing(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=criterion 24 and hosting rule 4: the demo has three bills to
    check, one of them read wrong, and a release after a visitor checked
    them changes nothing;
    fails_when=the whole list on a copy that holds the first 81 steps gains
    other entries than the 28 matchings and the 9 of this step; the three
    are not three proposals that wait, all picked, each of 125000 cents, the
    third from an email that says it is 1,050.00; `DEMO-0001` is picked; a
    check is made; Work shows anything but one line of 3 for them, or
    counts one as a proposal; or, after a visitor checked one, approved it
    and rejected another, the list exits other than 0 or gains an entry;
    no_claim=seed 1 at the small scale, in one process; the full world and
    a new process are scripts/check_prod.sh's.
    """
    folder = tmp_path / "world"
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    set_company(company_id)
    manager = person(ids, MANAGER)
    assert manager.id is not None
    client = ApiClient()
    email = StaffUser.objects.values_list("email", flat=True).get(pk=manager.id)
    assert client.login(email).status_code == 200
    before = entries(company_id)
    waited = queue(client, company_id)
    assert waited["bill_to_check"]["count"] == 0
    pending = Proposal.objects.filter(status="pending").count()
    assert waited["proposal"]["count"] == pending
    (first_reading,) = InvoiceCoding.objects.filter(
        proposal__payload__invoice_number="DEMO-0001"
    )
    assert not first_reading.drawn

    ran = run("load_demo", folder, "--expect-replay")
    assert ran.exit_code == 0, ran.output
    total = MATCHINGS + sum(BY_COMMAND.values())
    assert total == 37
    assert ran.output.splitlines()[-1] == (
        f"load_demo: all {ALL} steps ran; the company gained {total} audit entries"
    )
    assert entries(company_id) - before == Counter({MATCHING: MATCHINGS} | BY_COMMAND)

    emails = list(
        InboundEmail.objects.filter(source_key__startswith="check:").order_by(
            "source_key"
        )
    )
    assert [one.source_key for one in emails] == KEYS
    codings = {
        coding.email_id: coding
        for coding in InvoiceCoding.objects.filter(
            email_id__in=[one.id for one in emails]
        ).select_related("proposal")
    }
    for place, one in enumerate(emails, start=1):
        coding = codings[one.id]
        assert coding.drawn and coding.model == "stand-in"
        assert coding.proposal is not None and coding.proposal.status == "pending"
        payload = coding.proposal.payload
        assert (payload["invoice_number"], payload["amount_cents"]) == (
            f"CHECK-{place:04d}",
            125_000,
        )
        assert payload["association_id"] == ids["associations"]["assoc-001"]
        assert payload["vendor_id"] == ids["vendors"]["vendor-002"]
    corrected = "the amount due is $1,050.00, not $1,250.00."
    assert [corrected in one.body for one in emails] == [False, False, True]
    assert emails[2].subject == "Corrected invoice CHECK-0003"
    assert not InvoiceCheck.objects.exists()

    assert checks.covered_count() == {company_id: 3}
    assert Proposal.objects.filter(status="pending").count() == pending + 3
    found = queue(client, company_id)
    assert found["proposal"]["count"] == pending
    assert found["bill_to_check"]["count"] == 3
    (line,) = found["bill_to_check"]["items"]
    assert (line["count"], line["association"]) == (3, None)

    # A visitor checks the first, approves it, and rejects the second.
    first, second = (codings[one.id].proposal for one in emails[:2])
    assert first is not None and second is not None
    bill = {
        name: value for name, value in first.payload.items() if name != "description"
    }
    executed(
        "check_invoice_coding",
        {"email_id": str(emails[0].id), "not_a_bill": False, "bill": bill},
        manager,
    )
    executed("approve_proposal", {"proposal_id": str(first.id)}, manager)
    executed("reject_proposal", {"proposal_id": str(second.id)}, manager)
    again = run("load_demo", folder, "--expect-replay", "--expect-entries", "0")
    assert again.exit_code == 0, again.output
    set_company(company_id)
    assert InvoiceCheck.objects.count() == 1
    assert checks.covered_count() == {company_id: 1}
    assert InboundEmail.objects.filter(source_key__in=KEYS).count() == 3


# What a visitor of a hosted copy did before the step first ran there: the
# command and its payload, with the vendor's id where the step's vendor is
# meant; the disposition of the three codings; and what the refused calls of
# the agent left, by command.
NOBODY = "needs_person, needs_person, needs_person"
VISITORS: dict[str, tuple[str, Json, str, dict[str, int]]] = {
    "the vendor is inactive": (
        "update_vendor",
        {"is_active": False},
        "declined",
        {},
    ),
    "the vendor's address changed": (
        "update_vendor",
        {"email": "a.new.address@example.com"},
        "declined",
        {},
    ),
    "the command is off for agents": (
        "set_autonomy_level",
        {"command_name": "record_vendor_invoice", "level": "off"},
        "blocked",
        {"record_vendor_invoice blocked_off": 3},
    ),
}


def left_so(output: str) -> list[str]:
    """The lines in which the step says that it did not get its bills."""
    return [line for line in output.splitlines() if line.startswith("invoice checks:")]


def printed(capsys: pytest.CaptureFixture[str], folder: Path, *flags: str) -> str:
    """Run the whole list, which must end well, and return what its steps
    printed: each prints where the process does, not where the list does."""
    capsys.readouterr()
    ran = run("load_demo", folder, *flags)
    said = capsys.readouterr().out
    assert ran.exit_code == 0, ran.output
    return said


@pytest.mark.django_db
def test_the_release_ends_well_where_a_visitor_stood_first(
    tmp_path: Path, small_demo: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=hosting rule 4: a release that carries this step to a copy
    whose visitor marked `vendor-002` inactive, changed its address or
    turned `record_vendor_invoice` off for agents ends well, and so does
    every release after it;
    fails_when=after one of the three, done between the 81st step and the
    82nd, the whole list exits other than 0, does not say in one line that
    the emails came to no proposals, or leaves other entries than the
    matchings and the step's own; an email is picked for a check or waits as
    a proposal; the next run of the list exits other than 0, says that line
    again or gains an entry; or the same copy with no such visitor does not
    get its three bills, or is told that it did not;
    no_claim=seed 1 at the small scale; each visitor begins from the same
    copy, and what the one before did is taken back.
    """
    world = tmp_path / "world"
    ran = run("load_demo", world, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    ids = read_id_map(world)
    company_id = UUID(ids["company"])
    set_company(company_id)
    vendor_id = ids["vendors"]["vendor-002"]
    admin = person(ids, "staff-admin")
    assert Vendor.objects.get(pk=vendor_id).is_active
    pending = Proposal.objects.filter(status="pending").count()

    def emails_coded() -> list[tuple[str, str, str, Any, Any]]:
        set_company(company_id)
        return list(
            InvoiceCoding.objects.filter(email__source_key__in=KEYS)
            .order_by("email__source_key")
            .values_list(
                "email__source_key", "outcome", "disposition", "drawn", "proposal_id"
            )
        )

    for place, (who, did) in enumerate(VISITORS.items()):
        command_name, payload, disposition, refused = did
        # The list writes in its folder, so each visitor has a copy of it.
        folder = tmp_path / f"visitor-{place}"
        shutil.copytree(world, folder)
        with rolled_back(company_id):
            of_the_vendor = {"vendor_id": vendor_id}
            executed(
                command_name,
                payload | (of_the_vendor if command_name == "update_vendor" else {}),
                admin,
            )
            before = entries(company_id)
            said = printed(capsys, folder, "--expect-replay")
            assert left_so(said) == [
                (
                    f"invoice checks: the three emails came to {NOBODY}, not to three "
                    "proposals; they were left so"
                )
            ], who
            assert entries(company_id) - before == Counter(
                {
                    MATCHING: MATCHINGS,
                    "receive_invoice_email": 3,
                    "log_invoice_coding": 3,
                }
                | refused
            ), who
            coded = emails_coded()
            assert coded == [
                (key, "needs_person", disposition, None, None) for key in KEYS
            ], who
            assert checks.covered_count() == {}, who
            assert Proposal.objects.filter(status="pending").count() == pending, who

            said = printed(capsys, folder, "--expect-replay", "--expect-entries", "0")
            assert left_so(said) == [], who
            assert emails_coded() == coded, who

    # The copy no such visitor used.
    set_company(company_id)
    assert emails_coded() == []
    said = printed(capsys, world, "--expect-replay")
    assert left_so(said) == []
    assert [row[:4] for row in emails_coded()] == [
        (key, "proposed", "coded", True) for key in KEYS
    ]
    assert checks.covered_count() == {company_id: 3}
    assert Proposal.objects.filter(status="pending").count() == pending + 3


@pytest.mark.django_db
def test_the_step_says_another_amount_and_still_fails_on_a_fault(
    tmp_path: Path, small_demo: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the step ends well where its bills came out otherwise, and
    hides no fault behind that;
    fails_when=a third bill of another amount makes the step exit other than
    0, or is not said in one line at the run that read it or is said again
    at the next; a run that was stopped exits 0; or an error of the program
    is caught;
    no_claim=no visitor is known to change the amount, so what the step
    reads back is put in its place here, and so are the two faults.
    """
    folder = tmp_path / "world"
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    company_id = UUID(read_id_map(folder)["company"])
    set_company(company_id)

    def stopped(*args: Any, **options: Any) -> Any:
        raise RunStopped("stopped for the test")

    def broken(*args: Any, **options: Any) -> Any:
        raise RuntimeError("a fault of the program")

    with rolled_back(company_id), monkeypatch.context() as patch:
        patch.setattr(seeding, "code_emails", stopped)
        ran = run(SEED, folder)
        assert (ran.exit_code, ran.output) == (1, "stopped for the test")
        patch.setattr(seeding, "code_emails", broken)
        with pytest.raises(RuntimeError, match="a fault of the program"):
            run(SEED, folder)

    with rolled_back(company_id), monkeypatch.context() as patch:
        patch.setattr(seeding, "proposed_amount", lambda *_: 105_000)
        ran = run(SEED, folder)
        assert ran.exit_code == 0, ran.output
        assert left_so(ran.output) == [
            (
                "invoice checks: the corrected invoice was read as 105000 cents, not "
                "125000; it was left so"
            )
        ]
        again = run(SEED, folder)
        assert (again.exit_code, left_so(again.output)) == (0, [])


@pytest.mark.django_db
def test_the_release_ends_well_at_auto(
    tmp_path: Path, small_demo: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """protects=hosting rule 4: a visitor who set `record_vendor_invoice` to
    `auto`, before this step first ran or after everything, fails no later
    release, and under `auto` the agent reads nothing;
    fails_when=with the level at `auto` after the 81st step the whole list
    exits other than 0, once or a second time, does not say in one line that
    this step was held back, takes in or codes an email, proposes a bill or
    gains another entry than the matchings; the level is changed; the
    release after the level is back does not get the three bills; or with the
    level at `auto` after everything the list exits other than 0, once or a
    second time, says that a step was held back, codes an email or gains an
    entry;
    no_claim=seed 1 at the small scale; the level is the company's.
    """
    folder = tmp_path / "world"
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    set_company(company_id)
    admin = person(ids, "staff-admin")

    def set_level(level: str) -> None:
        executed(
            "set_autonomy_level",
            {"command_name": "record_vendor_invoice", "level": level},
            admin,
        )

    def held() -> tuple[int, int, int, list[str]]:
        """The emails, the codings, the bills proposed and the level."""
        set_company(company_id)
        return (
            InboundEmail.objects.count(),
            InvoiceCoding.objects.count(),
            Proposal.objects.filter(command_name="record_vendor_invoice").count(),
            list(
                AutonomySetting.objects.filter(
                    command_name="record_vendor_invoice"
                ).values_list("level", flat=True)
            ),
        )

    def held_back(output: str) -> list[str]:
        return [line for line in output.splitlines() if "no email was taken" in line]

    # Before the step first ran.
    set_level("auto")
    at_auto, before = held(), entries(company_id)
    assert at_auto[3] == ["auto"]
    for flags, gained in (
        (["--expect-replay"], Counter({MATCHING: MATCHINGS})),
        (["--expect-replay", "--expect-entries", "0"], Counter[str]()),
    ):
        said = printed(capsys, folder, *flags)
        assert held_back(said) == [
            (
                "invoice checks: the level of record_vendor_invoice is auto, for the "
                "company or for an association; no email was taken in or read"
            )
        ]
        assert held() == at_auto
        assert entries(company_id) - before == gained
        before = entries(company_id)
    assert not InboundEmail.objects.filter(source_key__in=KEYS).exists()

    # The visitor sets it back, and the next release gets the three.
    set_level("suggest")
    before = entries(company_id)
    said = printed(capsys, folder, "--expect-replay")
    assert held_back(said) == []
    set_company(company_id)
    assert checks.covered_count() == {company_id: 3}
    assert entries(company_id) - before == Counter(BY_COMMAND)

    # After everything.
    set_level("auto")
    at_auto = held()
    assert at_auto[3] == ["auto"]
    for _ in range(2):
        said = printed(capsys, folder, "--expect-replay", "--expect-entries", "0")
        assert held_back(said) == left_so(said) == []
        assert held() == at_auto

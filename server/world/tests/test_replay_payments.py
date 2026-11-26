"""Approvals and payments of vendor bills in the replay and in the check
against the oracle, at small scale (L6-17 and L6-18 of
docs/specs/m1-6-vendor-payments.md), and the ways the replay stops on one
it cannot place."""

import datetime
from collections.abc import Callable
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from django.db.models import Sum

from accounts.models import StaffUser
from actions.tests.world import table_counts, table_rows
from ledger.models import (
    JournalEntry,
    JournalLine,
    VendorBill,
    VendorBillApproval,
    VendorPayment,
)
from tenancy.context import set_company
from world import oracle
from world.loader import ID_MAP_FILE, write_json
from world.tests.conftest import Written
from world.tests.loading import Json, read_id_map
from world.tests.replaying import (
    REPLAY_REPORT_FILE,
    close_month,
    copy_dir,
    failed_checks,
    loaded_dir,
    money_events,
    read_events,
    replay,
    verify_ledger,
    write_events,
)

# The three associations of seed 1 at small scale: billed monthly, yearly
# and quarterly.
MONTHLY, ANNUAL, QUARTERLY = "assoc-001", "assoc-002", "assoc-003"
ASSOCIATIONS = (MONTHLY, ANNUAL, QUARTERLY)
JANUARY = datetime.date(2025, 1, 31)
FEBRUARY = "2025-02-28"
# Every check verify_ledger prints without a flag.
CHECKS_PRINTED = 42
CASH_AND_PAYABLE = (
    "operating_cash",
    "reserve_cash",
    "operating_payable",
    "reserve_payable",
)


@pytest.fixture
def folder(tmp_path: Path, small_world: Written, staff_password: str) -> Path:
    """A folder of its own holding seed 1's small world and its events,
    loaded into a company of its own."""
    world_dir = tmp_path / "world"
    world_dir.mkdir()
    return loaded_dir(world_dir, small_world)


def _company(folder: Path) -> UUID:
    return UUID(read_id_map(folder)["company"])


def _of_type(events: list[Json], kind: str) -> list[Json]:
    return [event for event in events if event["type"] == kind]


def _closed_and_verified(folder: Path, key: str) -> None:
    """Replay January for one association, close it and verify it."""
    ran = replay(folder, key)
    assert ran.exit_code == 0, ran.output
    closed = close_month(folder, key)
    assert closed.exit_code == 0, closed.output
    checked = verify_ledger(folder, key)
    assert checked.exit_code == 0, checked.output


# --- L6-17: three associations approve, pay, close and agree -------------------


@pytest.mark.django_db
def test_small_world_payments_agree(folder: Path, small_world: Written) -> None:
    """protects=approvals and payments replayed for a month agree with an
    independent calculation, bill by bill and vendor by vendor, with the
    right person recorded;
    fails_when=any document, balance or staff member differs from the
    oracle;
    no_claim=seed 1, small scale, January 2025 only.
    """
    world, events = small_world.world, small_world.events
    ids = read_id_map(folder)
    role_of = {entry["key"]: entry["role"] for entry in world["staff"]}
    manager_of = {
        entry["association"]: entry["staff"] for entry in world["staff_assignments"]
    }
    methods: set[str] = set()

    for key in ASSOCIATIONS:
        ran = replay(folder, key)
        assert ran.exit_code == 0, ran.output
        closed = close_month(folder, key)
        assert closed.exit_code == 0, closed.output
        checked = verify_ledger(folder, key, "--max-seconds", "30")
        assert checked.exit_code == 0, checked.output

        want = oracle.expected(world, events, key, JANUARY)
        # The month holds bills in each state: open, approved, and paid.
        assert 0 < len(want.vendor_payments) < len(want.approvals) < len(want.bills)
        printed = checked.output.splitlines()
        assert f"ok      approvals: {len(want.approvals)} rows" in printed
        assert f"ok      vendor payments: {len(want.vendor_payments)} rows" in printed

        set_company(_company(folder))
        scope = {"association_id": UUID(ids["associations"][key])}

        # Bill by bill: each approval on its event's date, by the staff
        # member the event names, who manages this association.
        assert sorted(
            VendorBillApproval.objects.filter(**scope).values_list(
                "bill__vendor_id",
                "bill__invoice_number",
                "approved_on",
                "approved_by_type",
                "approved_by_id",
            )
        ) == sorted(
            (
                UUID(ids["vendors"][vendor]),
                number,
                datetime.date.fromisoformat(dated),
                "staff",
                UUID(ids["staff"][approved_by]),
            )
            for vendor, number, dated, approved_by in want.approvals
        )
        approver_of = {
            (vendor, number): approved_by
            for vendor, number, _, approved_by in want.approvals
        }
        assert set(approver_of.values()) == {manager_of[key]}
        assert role_of[manager_of[key]] == "manager"

        # Bill by bill: each payment on its event's date, for the bill's
        # amount, by its method, out of its account, by the staff member the
        # event names, who did not approve the bill and whose role may pay.
        assert sorted(
            VendorPayment.objects.filter(**scope).values_list(
                "vendor_id",
                "bill__invoice_number",
                "paid_date",
                "amount_cents",
                "method",
                "check_number",
                "reference",
                "cash_account__role",
                "paid_by_type",
                "paid_by_id",
                "bill__vendor_id",
                "bill__amount_cents",
            )
        ) == sorted(
            (
                UUID(ids["vendors"][vendor]),
                number,
                datetime.date.fromisoformat(dated),
                cents,
                method,
                check_number,
                reference,
                f"{account}_cash",
                "staff",
                UUID(ids["staff"][paid_by]),
                UUID(ids["vendors"][vendor]),
                cents,
            )
            for (
                vendor,
                number,
                dated,
                cents,
                method,
                check_number,
                reference,
                account,
                paid_by,
            ) in want.vendor_payments
        )
        for vendor, number, *_, paid_by in want.vendor_payments:
            assert paid_by != approver_of[vendor, number]
            assert role_of[paid_by] in ("accountant", "admin")
            staff = StaffUser.objects.get(pk=ids["staff"][paid_by])
            assert staff.role == role_of[paid_by]
        methods |= {row[4] for row in want.vendor_payments}

        # Each payment is one entry of two lines on its date: the amount off
        # what the fund owes that vendor, and out of that fund's cash.
        assert sorted(
            JournalLine.objects.filter(
                entry__kind="vendor_payment", **scope
            ).values_list(
                "entry__vendorpayment__bill__invoice_number",
                "entry__entry_date",
                "account__role",
                "amount_cents",
                "vendor_id",
            )
        ) == sorted(
            line
            for vendor, number, dated, cents, *_, account, _ in want.vendor_payments
            for line in (
                (
                    number,
                    datetime.date.fromisoformat(dated),
                    f"{account}_cash",
                    -cents,
                    None,
                ),
                (
                    number,
                    datetime.date.fromisoformat(dated),
                    f"{account}_payable",
                    cents,
                    UUID(ids["vendors"][vendor]),
                ),
            )
        )
        assert JournalEntry.objects.filter(
            kind="vendor_payment", **scope
        ).count() == len(want.vendor_payments)

        # Vendor by vendor: what the journal says each is owed, the paid
        # ones at nothing.
        owed = {
            vendor_id: -int(total)
            for vendor_id, total in JournalLine.objects.filter(
                account__role__in=("operating_payable", "reserve_payable"), **scope
            )
            .values_list("vendor_id")
            .annotate(total=Sum("amount_cents"))
        }
        assert owed == {
            UUID(ids["vendors"][vendor]): cents
            for vendor, cents in want.vendor_payables.items()
        }
        assert 0 in owed.values() and max(owed.values()) > 0

        # The cash and the payables of both funds.
        balances = dict.fromkeys(CASH_AND_PAYABLE, 0)
        for role, total in (
            JournalLine.objects.filter(account__role__in=CASH_AND_PAYABLE, **scope)
            .values_list("account__role")
            .annotate(total=Sum("amount_cents"))
        ):
            balances[role] = int(total)
        assert balances == {role: want.balances[role] for role in CASH_AND_PAYABLE}
        # The payments are in those figures: the cash is the opening cash
        # and the owners' payments less what was paid out.
        association = next(
            entry for entry in world["associations"] if entry["key"] == key
        )
        paid_out = sum(row[3] for row in want.vendor_payments)
        assert paid_out > 0
        assert balances["operating_cash"] + balances["reserve_cash"] == (
            association["opening_operating_cash_cents"]
            + association["opening_reserve_cash_cents"]
            + sum(cents for _, _, cents, _ in want.payments)
            - paid_out
        )

    # Both ways of paying a vendor were replayed.
    assert methods == {"check", "ach"}


@pytest.mark.django_db
def test_a_second_replay_of_payments_executes_nothing_and_february_leaves_january(
    folder: Path, small_world: Written
) -> None:
    """For each of the three associations a second replay of January
    executes nothing and changes no row. After February is replayed as
    well, with approvals and payments of January's bills among its
    commands, `verify_ledger` for January still exits 0, and February
    closes and verifies too."""
    events = small_world.events
    for key in ASSOCIATIONS:
        _closed_and_verified(folder, key)
    set_company(_company(folder))
    counts, rows = table_counts(), table_rows()

    for number, key in enumerate(ASSOCIATIONS, start=1):
        issued = 1 + len(money_events(events, key))
        second = replay(folder, key)
        assert second.exit_code == 0, second.output
        assert (
            f"run {3 + number} for {key} through 2025-01-31 issued {issued} "
            f"commands, executed 0, replayed {issued}"
        ) in second.output
        replayed = verify_ledger(folder, key, "--expect-replay")
        assert replayed.exit_code == 0, replayed.output
        assert f"all {CHECKS_PRINTED + 3} checks hold" in replayed.output
    set_company(_company(folder))
    assert table_counts() == counts
    assert table_rows() == rows

    for key in ASSOCIATIONS:
        january = money_events(events, key)
        both = money_events(events, key, through=FEBRUARY)
        later = replay(folder, key, through=FEBRUARY)
        assert later.exit_code == 0, later.output
        assert (
            f"through {FEBRUARY} issued {1 + len(both)} commands, executed "
            f"{len(both) - len(january)}, replayed {1 + len(january)}"
        ) in later.output
        in_february = both[len(january) :]
        assert _of_type(in_february, "vendor_bill_approved")
        assert _of_type(in_february, "vendor_payment_issued")

    # February approved and paid bills that January invoiced, and paid
    # bills that January approved.
    set_company(_company(folder))
    after = {"approved_on__gt": JANUARY, "bill__invoice_date__lte": JANUARY}
    assert VendorBillApproval.objects.filter(**after).count() > 2
    paid_after = VendorPayment.objects.filter(paid_date__gt=JANUARY)
    assert paid_after.filter(bill__invoice_date__lte=JANUARY).count() > 2
    assert (
        paid_after.filter(bill__vendorbillapproval__approved_on__lte=JANUARY).count()
        > 2
    )

    for key in ASSOCIATIONS:
        checked = verify_ledger(folder, key)
        assert checked.exit_code == 0, checked.output
        assert "FAILED" not in checked.output
        assert f"{key} 2025-01: all {CHECKS_PRINTED} checks hold" in checked.output

        closed = close_month(folder, key, "2025-02")
        assert closed.exit_code == 0, closed.output
        february = verify_ledger(folder, key, period="2025-02")
        assert february.exit_code == 0, february.output


# --- L6-18: the check can fail on a payment ------------------------------------


def _account_changed(
    folder: Path, tmp_path: Path, small_world: Written
) -> tuple[Path, set[str]]:
    """One payment's `account` is changed from `operating` to `reserve` in a
    copy of events.jsonl, after the replay and the close."""
    _closed_and_verified(folder, MONTHLY)
    changed = copy_dir(folder, tmp_path / "changed")
    events = read_events(changed)
    payment = _of_type(money_events(events, MONTHLY), "vendor_payment_issued")[0]
    assert payment["account"] == "operating"
    payment["account"] = "reserve"
    write_events(changed, events)
    return changed, {
        "1000 operating_cash",
        "1500 reserve_cash",
        "2000 operating_payable",
        "2500 reserve_payable",
        "vendor payments",
    }


def _vendors_exchanged(
    folder: Path, tmp_path: Path, small_world: Written
) -> tuple[Path, set[str]]:
    """The replay is run with two vendors' ids exchanged in a copy of
    id-map.json, and `verify_ledger` is then run with the true one."""
    want = oracle.expected(small_world.world, small_world.events, MONTHLY, JANUARY)
    paid = {row[0] for row in want.vendor_payments}
    approved = {row[0] for row in want.approvals}
    # A vendor that was paid in January, and one with an approved bill that
    # was not: their bills, approvals, payments and what each is owed all
    # differ.
    first = min(paid)
    second = min(approved - paid)
    assert want.vendor_payables[first] != want.vendor_payables[second]
    exchanged = copy_dir(folder, tmp_path / "exchanged")
    ids = read_id_map(exchanged)
    ids["vendors"][first], ids["vendors"][second] = (
        ids["vendors"][second],
        ids["vendors"][first],
    )
    write_json(exchanged / ID_MAP_FILE, ids)
    assert replay(exchanged, MONTHLY).exit_code == 0
    closed = close_month(exchanged, MONTHLY)
    assert closed.exit_code == 0, closed.output
    # With the map the replay used, everything agrees.
    assert verify_ledger(exchanged, MONTHLY).exit_code == 0
    return folder, {"bills", "approvals", "vendor payments", "payable by vendor"}


@pytest.mark.django_db
@pytest.mark.parametrize("difference", [_account_changed, _vendors_exchanged])
def test_verify_ledger_can_fail_on_payments(
    difference: Callable[[Path, Path, Written], tuple[Path, set[str]]],
    folder: Path,
    tmp_path: Path,
    small_world: Written,
) -> None:
    """`verify_ledger` exits 1 when a payment's `account` is changed in a
    copy of events.jsonl after the replay, and when two vendors' ids are
    exchanged in a copy of id-map.json before the replay and the true file
    is used to verify. Exactly the checks that the difference touches fail:
    with the vendors exchanged every account total is right, and the lists
    and the comparison vendor by vendor fail."""
    checked_dir, must_fail = difference(folder, tmp_path, small_world)

    checked = verify_ledger(checked_dir, MONTHLY)

    assert checked.exit_code == 1, checked.output
    assert set(failed_checks(checked.output)) == must_fail, checked.output
    assert f"{len(must_fail)} of {CHECKS_PRINTED} checks failed" in checked.output
    ok = [line for line in checked.output.splitlines() if line.startswith("ok ")]
    assert len(ok) == CHECKS_PRINTED - len(must_fail)


@pytest.mark.django_db
def test_verify_ledger_fails_on_each_part_of_an_approval_and_a_payment(
    folder: Path, tmp_path: Path
) -> None:
    """Each thing an approval or a payment holds is compared on its own: a
    changed approver or approval date fails the approvals and nothing else;
    a changed payer, payment date, method, check number or reference fails
    the vendor payments and nothing else; a changed amount fails them, the
    cash, the payable and that vendor's balance; and an approval or a
    payment moved out of the month fails its list."""
    _closed_and_verified(folder, MONTHLY)

    def failed_with(change: Callable[[list[Json]], None]) -> set[str]:
        changed = copy_dir(
            folder, tmp_path / f"changed-{len(list(tmp_path.iterdir()))}"
        )
        events = read_events(changed)
        change(money_events(events, MONTHLY))
        write_events(changed, events)
        checked = verify_ledger(changed, MONTHLY)
        assert checked.exit_code == 1, checked.output
        return set(failed_checks(checked.output))

    def approval(events: list[Json]) -> Json:
        return _of_type(events, "vendor_bill_approved")[0]

    def payment(events: list[Json], method: str = "check") -> Json:
        return next(
            event
            for event in _of_type(events, "vendor_payment_issued")
            if event["method"] == method
        )

    def approver(events: list[Json]) -> None:
        approval(events)["approved_by"] = "staff-admin"

    def approval_date(events: list[Json]) -> None:
        approval(events)["date"] = "2025-01-31"

    def approval_next_month(events: list[Json]) -> None:
        approval(events)["date"] = "2025-02-01"

    def payer(events: list[Json]) -> None:
        payment(events)["paid_by"] = "staff-manager-1"

    def payment_date(events: list[Json]) -> None:
        payment(events)["date"] = "2025-01-31"

    def check_number(events: list[Json]) -> None:
        payment(events)["check_number"] += 1

    def reference(events: list[Json]) -> None:
        payment(events, "ach")["reference"] += "-X"

    def method(events: list[Json]) -> None:
        paid = payment(events)
        paid["method"], paid["reference"] = "ach", f"CHECK-{paid['check_number']}"
        paid["check_number"] = None

    def amount(events: list[Json]) -> None:
        payment(events)["amount_cents"] += 1

    def payment_next_month(events: list[Json]) -> None:
        payment(events)["date"] = "2025-02-01"

    for change in (approver, approval_date, approval_next_month):
        assert failed_with(change) == {"approvals"}, change.__name__
    for change in (payer, payment_date, check_number, reference, method):
        assert failed_with(change) == {"vendor payments"}, change.__name__
    money = {
        "1000 operating_cash",
        "2000 operating_payable",
        "vendor payments",
        "payable by vendor",
    }
    assert failed_with(amount) == money
    assert failed_with(payment_next_month) == money

    # A staff key of the events that the loader never made ends with exit 1
    # and names the key.
    unknown = copy_dir(folder, tmp_path / "unknown")
    events = read_events(unknown)
    approval(money_events(events, MONTHLY))["approved_by"] = "staff-manager-9"
    write_events(unknown, events)
    ran = verify_ledger(unknown, MONTHLY)
    assert ran.exit_code == 1
    assert ran.output == (
        f"staff-manager-9 is not in {unknown / ID_MAP_FILE}; run load_world"
    )


# --- The replay stops on an approval or a payment it cannot place --------------


def _no_such_bill(events: list[Json], ids: Json) -> str:
    """An approval of an invoice number no bill has."""
    event = _nth(events, "vendor_bill_approved")
    event["invoice_number"] += "-X"
    return (
        f"vendor_bill_approved {event['seq']}: {MONTHLY} has no bill "
        f"{event['invoice_number']} from {event['vendor']}"
    )


def _no_such_vendor(events: list[Json], ids: Json) -> str:
    """A payment to a vendor key that is not in the id map."""
    event = _nth(events, "vendor_payment_issued")
    event["vendor"] = "vendor-999"
    return (
        f"vendor_payment_issued {event['seq']}: {MONTHLY} has no bill "
        f"{event['invoice_number']} from vendor-999"
    )


def _bill_of_another_vendor(events: list[Json], ids: Json) -> str:
    """An approval that names the right invoice number and another vendor
    of the same association, which holds no bill under that number."""
    event = _nth(events, "vendor_bill_approved")
    other = next(
        invoice["vendor"]
        for invoice in _of_type(
            money_events(events, MONTHLY), "vendor_invoice_received"
        )
        if invoice["vendor"] != event["vendor"]
    )
    event["vendor"] = other
    return (
        f"vendor_bill_approved {event['seq']}: {MONTHLY} has no bill "
        f"{event['invoice_number']} from {other}"
    )


def _bill_of_another_association(events: list[Json], ids: Json) -> str:
    """An approval that names a bill of another association, which the
    replay of that association has recorded."""
    other = _of_type(money_events(events, QUARTERLY), "vendor_invoice_received")[0]
    event = _nth(events, "vendor_bill_approved")
    event["vendor"], event["invoice_number"] = other["vendor"], other["invoice_number"]
    return (
        f"vendor_bill_approved {event['seq']}: {MONTHLY} has no bill "
        f"{other['invoice_number']} from {other['vendor']}"
    )


def _no_such_approver(events: list[Json], ids: Json) -> str:
    """An approval by a staff key that is not in the id map."""
    event = _nth(events, "vendor_bill_approved")
    event["approved_by"] = "staff-manager-9"
    return (
        f"vendor_bill_approved {event['seq']}: the staff key staff-manager-9 "
        "is not in id-map.json"
    )


def _no_such_payer(events: list[Json], ids: Json) -> str:
    """A payment by a staff key that is not in the id map."""
    event = _nth(events, "vendor_payment_issued")
    event["paid_by"] = "staff-accountant-9"
    return (
        f"vendor_payment_issued {event['seq']}: the staff key "
        "staff-accountant-9 is not in id-map.json"
    )


def _payer_is_no_one(events: list[Json], ids: Json) -> str:
    """A payment by a staff key whose id in the id map is no staff
    member's."""
    event = _nth(events, "vendor_payment_issued")
    event["paid_by"] = "staff-accountant-9"
    ids["staff"]["staff-accountant-9"] = str(uuid4())
    return (
        f"vendor_payment_issued {event['seq']}: id-map.json gives "
        "staff-accountant-9 an id that is no staff member's"
    )


def _payer_approved_it(events: list[Json], ids: Json) -> str:
    """A payment whose bill the payer approved: the command refuses it."""
    event = _nth(events, "vendor_payment_issued")
    approval = next(
        approved
        for approved in _of_type(events, "vendor_bill_approved")
        if (approved["vendor"], approved["invoice_number"])
        == (event["vendor"], event["invoice_number"])
    )
    approval["approved_by"] = event["paid_by"]
    return (
        f"vendor_payment_issued {event['seq']}: pay_vendor_bill ended "
        "rejected_invalid (same_person)"
    )


def _manager_pays(events: list[Json], ids: Json) -> str:
    """A payment by a manager, whose role may not pay."""
    event = _nth(events, "vendor_payment_issued")
    event["paid_by"] = "staff-manager-1"
    return (
        f"vendor_payment_issued {event['seq']}: pay_vendor_bill ended "
        "denied_permission (forbidden)"
    )


def _nth(events: list[Json], kind: str) -> Json:
    """An event of the month of `kind` that is neither in the first three
    batches of 50 nor the first of its batch, so that commands of its own
    batch run before it."""
    money = money_events(events, MONTHLY)
    return next(
        event
        for index, event in enumerate(money)
        if event["type"] == kind and index >= 150 and index % 50 != 0
    )


@pytest.mark.django_db
@pytest.mark.parametrize(
    "damage",
    [
        _no_such_bill,
        _no_such_vendor,
        _bill_of_another_vendor,
        _bill_of_another_association,
        _no_such_approver,
        _no_such_payer,
        _payer_is_no_one,
        _payer_approved_it,
        _manager_pays,
    ],
)
def test_replay_stops_on_an_approval_or_a_payment_it_cannot_place(
    damage: Callable[[list[Json], Json], str], folder: Path
) -> None:
    """With `--batch-size 50`: a bill that cannot be found, a staff key that
    is not in the id map or names no staff member, and a payment the command
    refuses each make `replay_events` exit 1 with exactly one line that
    names the event type and its `seq`. No command of the batch that held
    the event is kept, every batch before it is, and no report is
    written."""
    # The other association's bills are in the database, under its own id.
    assert replay(folder, QUARTERLY).exit_code == 0
    (folder / REPLAY_REPORT_FILE).unlink()
    events = read_events(folder)
    ids = read_id_map(folder)
    message = damage(events, ids)
    write_events(folder, events)
    write_json(folder / ID_MAP_FILE, ids)
    money = money_events(events, MONTHLY)
    seq = int(message.split(":")[0].split()[1])
    kind = message.split()[0]
    position = next(
        index
        for index, event in enumerate(money)
        if (event["type"], event["seq"]) == (kind, seq)
    )
    kept = 50 * (position // 50)
    assert kept >= 150 and position > kept
    set_company(_company(folder))
    before = table_counts()

    ran = replay(folder, MONTHLY, "--batch-size", "50")

    assert ran.exit_code == 1
    assert ran.output == message
    # The set-up and every batch before the event's; nothing of its own.
    set_company(_company(folder))
    after = table_counts()
    assert after["command_result"] == before["command_result"] + 1 + kept
    assert after["audit_entry"] == before["audit_entry"] + 1 + kept
    recorded = {
        kind: len(_of_type(money[:kept], kind))
        for kind in ("vendor_bill_approved", "vendor_payment_issued")
    }
    scope = {"association_id": UUID(ids["associations"][MONTHLY])}
    assert (
        VendorBillApproval.objects.filter(**scope).count()
        == (recorded["vendor_bill_approved"])
    )
    assert (
        VendorPayment.objects.filter(**scope).count()
        == (recorded["vendor_payment_issued"])
    )
    assert VendorBill.objects.filter(**scope).count() == len(
        _of_type(money[:kept], "vendor_invoice_received")
    )
    assert not (folder / REPLAY_REPORT_FILE).exists()

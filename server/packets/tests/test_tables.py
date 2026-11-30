"""The board packet table in the database itself (P2-7): it is append-only
for every role, it is fenced, a packet is made only for a closed month of
its own association, a month has one packet of each version, and its
columns keep a row well formed. Checked with rows written by raw SQL,
around the command, and through the two read endpoints.
"""

import json
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import (
    DatabaseError,
    IntegrityError,
    NotSupportedError,
    ProgrammingError,
    models,
    transaction,
)

from actions.tests.world import World
from conftest import ApiClient, TwoCompanies
from ledger.models import Period
from ledger.tests.books import Books, books_of, new_books, run_sql
from packets.models import BoardPacket
from packets.tests.support import cash_only_books, insert_packet, packet_rows
from tenancy.context import set_company

# Rows the owner-role test makes for itself: the owner alias cannot see what
# the default connection has not committed.
OWNER_COMPANY = UUID("01960000-0000-7000-8000-0000000000e2")
NEEDS_A_CLOSED_PERIOD = "board_packet needs a closed period"


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _current_user(using: str = "default") -> str:
    ((user,),) = run_sql("SELECT current_user", using=using)
    return str(user)


def _refused(constraint: str, *arguments: Any, **columns: Any) -> None:
    """The insert of a packet is refused by the constraint with that name,
    and leaves the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_packet(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


def _closed(world: World) -> Books:
    """The books of the fixture's second association, whose January is
    closed and holds the fixture's packet, version 1."""
    books = books_of(world.company.association_ids[1])
    assert books.periods["2025-01"].status == "closed"
    assert books.periods["2025-02"].status == "open"
    return books


# --- Append-only, and rows outside the rules -----------------------------------


@pytest.mark.django_db
def test_packet_table_refuses_changes(world: World) -> None:
    """protects=a saved packet cannot be changed or damaged through the
    database;
    fails_when=an update, a delete, a truncate or a row outside the rules
    is accepted;
    no_claim=the owner role can still drop a trigger.
    """
    assert _current_user() == "homeagent_app"
    stored = packet_rows()
    # The fixture's packet: one row.
    assert len(stored) == 1
    attempts = [
        "UPDATE board_packet SET note = 'Rewritten'",
        "UPDATE board_packet SET content = '{}'::jsonb",
        "UPDATE board_packet SET version = 2",
        "UPDATE board_packet SET created_at = now()",
        "DELETE FROM board_packet",
        "DELETE FROM board_packet WHERE version = 1",
        "TRUNCATE board_packet",
        "TRUNCATE board_packet CASCADE",
    ]
    for sql in attempts:
        with (
            pytest.raises(ProgrammingError, match="permission denied"),
            transaction.atomic(),
        ):
            run_sql(sql)
    with pytest.raises(ProgrammingError), transaction.atomic():
        BoardPacket.objects.update(note="Rewritten")
    # The fixture's records that the packet was given and ratified reference
    # the fixture's packet
    # (docs/specs/r1-who-checked-and-what-was-sent.md), so the ORM refuses
    # the delete before the database is asked.
    with pytest.raises(models.ProtectedError), transaction.atomic():
        BoardPacket.objects.all().delete()
    assert packet_rows() == stored

    # Rows outside the rules. Each insert differs from one that is accepted
    # in the one thing that is wrong with it.
    books = _closed(world)
    other = cash_only_books(world, operating=1_000, reserve=0)
    assert other.periods["2025-01"].status != "closed"  # read before the close
    other = books_of(other.association_id)
    assert other.periods["2025-01"].status == "closed"
    # A second row with one association, period and version, whatever else
    # it holds; the next version is accepted.
    _refused(
        "board_packet_association_period_version_uniq",
        books,
        "2025-01",
        1,
        note="Another",
        made_by_type="staff",
        made_by_id=world.staff_ids["admin"],
    )
    insert_packet(books, "2025-01", 2)
    # A version of 0, and one below it.
    for version in (0, -1):
        _refused("board_packet_version_check", books, "2025-01", version)
    # A period of another association of the same company, closed as well.
    assert other.association_id != books.association_id
    _refused(
        "board_packet_period_id_same_association",
        books,
        "2025-01",
        3,
        period_id=other.periods["2025-01"].id,
    )
    # A packet for a period that is open: the association's own February,
    # and a period that does not exist.
    for period_id in (books.periods["2025-02"].id, uuid4()):
        with (
            pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
            transaction.atomic(),
        ):
            insert_packet(books, "2025-01", 3, period_id=period_id)
    # A note of no character and one of 5,001; one character and 5,000 are
    # accepted, and so is no note.
    for note in ("", "x" * 5_001):
        _refused("board_packet_note_check", books, "2025-01", 3, note=note)
    insert_packet(books, "2025-01", 3, note="x")
    insert_packet(books, "2025-01", 4, note="x" * 5_000)
    # A maker that is not a kind of actor; the system with an id; and a
    # staff member and an agent with none.
    admin_id = world.staff_ids["admin"]
    _refused(
        "board_packet_made_by_type_check",
        books,
        "2025-01",
        5,
        made_by_type="board",
        made_by_id=admin_id,
    )
    _refused("board_packet_made_by_id_check", books, "2025-01", 5, made_by_id=admin_id)
    for kind in ("staff", "agent"):
        _refused(
            "board_packet_made_by_id_check", books, "2025-01", 5, made_by_type=kind
        )
    insert_packet(books, "2025-01", 5, made_by_type="staff", made_by_id=admin_id)
    insert_packet(
        books, "2025-01", 6, made_by_type="agent", made_by_id=world.company.agent_id
    )
    # A content version other than 1.
    for content_version in (2, 0):
        _refused(
            "board_packet_content_version_check",
            books,
            "2025-01",
            7,
            content_version=content_version,
        )
    # A content that is a JSON array, a JSON string, a number or a JSON
    # null; any JSON object is accepted.
    for content in ("[]", '[{"summary": {}}]', '"text"', "5", "null"):
        _refused("board_packet_content_check", books, "2025-01", 7, content=content)
    insert_packet(books, "2025-01", 7, content=json.dumps({"summary": {"funds": []}}))
    assert [row[5] for row in packet_rows(books.association_id)] == [
        1,
        2,
        3,
        4,
        5,
        6,
        7,
    ]


def _owner_packet() -> UUID:
    """A company with one association, one closed period and one packet,
    written through the owner alias. Returns the packet's id."""
    set_company(OWNER_COMPANY, using="owner")

    def one(sql: str, params: list[Any]) -> UUID:
        ((value,),) = run_sql(sql, params, using="owner")
        assert isinstance(value, UUID)
        return value

    run_sql(
        "INSERT INTO company (id, name) VALUES (%s, 'Owner Packet Management')",
        [OWNER_COMPANY],
        using="owner",
    )
    association_id = one(
        "INSERT INTO association (company_id, name, kind, state) "
        "VALUES (%s, 'Owner Packet Association', 'hoa', 'TX') RETURNING id",
        [OWNER_COMPANY],
    )
    periods = {
        label: one(
            "INSERT INTO ledger_period (company_id, association_id, first_day, "
            "last_day, status) VALUES (%s, %s, %s, %s, %s) RETURNING id",
            [OWNER_COMPANY, association_id, first_day, last_day, status],
        )
        for label, first_day, last_day, status in (
            ("2025-01", "2025-01-01", "2025-01-31", "closed"),
            ("2025-02", "2025-02-01", "2025-02-28", "open"),
        )
    }
    # The same shape the raw-SQL helper takes for the default connection.
    books = Books(
        OWNER_COMPANY,
        association_id,
        {},
        {label: Period(id=period_id) for label, period_id in periods.items()},
    )
    # The owner role, too, is refused a packet for the open month.
    with (
        pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
        transaction.atomic(using="owner"),
    ):
        insert_packet(books, "2025-02", using="owner")
    return insert_packet(books, "2025-01", using="owner", note="The owner's.")


@pytest.mark.django_db(databases=["default", "owner"])
def test_packet_rows_cannot_be_changed_by_the_owner_role() -> None:
    """The owner role, which holds every privilege, is refused an `UPDATE`
    and a `DELETE` of a packet by the table's trigger, and a packet for a
    month that is open by the other."""
    packet_id = _owner_packet()
    assert _current_user("owner") == "homeagent_owner"
    stored = run_sql("SELECT * FROM board_packet ORDER BY id", using="owner")
    assert len(stored) == 1
    for sql in (
        "UPDATE board_packet SET note = 'Rewritten' WHERE id = %s",
        "UPDATE board_packet SET content = '{\"a\": 1}'::jsonb WHERE id = %s",
        "UPDATE board_packet SET association_id = association_id WHERE id = %s",
        "DELETE FROM board_packet WHERE id = %s",
    ):
        with (
            pytest.raises(ProgrammingError, match="board_packet is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, [packet_id], using="owner")
    # The statements did find a row: with nothing to touch they pass,
    # because a row-level trigger fires once per row.
    assert run_sql("DELETE FROM board_packet WHERE id = %s", [uuid4()], "owner") == []
    with (
        pytest.raises(ProgrammingError, match="board_packet is append-only"),
        transaction.atomic(using="owner"),
    ):
        run_sql("UPDATE board_packet SET version = version + 1", using="owner")
    assert run_sql("SELECT * FROM board_packet ORDER BY id", using="owner") == stored


@pytest.mark.django_db(databases=["default", "owner"])
def test_owner_role_cannot_truncate_the_packet_table() -> None:
    """The owner role is refused a `TRUNCATE` of the table by its own
    trigger, with the two tables that reference a packet named after it and
    with `CASCADE`, and a `TRUNCATE` of the periods that reaches it. The
    packets alone are refused before any trigger is asked: a record that a
    packet was given and one that its review was ratified reference a
    packet (docs/specs/r1-who-checked-and-what-was-sent.md)."""
    # No fixture and no insert in this test, for the reason given in
    # test_owner_role_cannot_truncate_the_journal.
    assert _current_user("owner") == "homeagent_owner"
    for sql in (
        "TRUNCATE board_packet, packet_delivery, packet_ratification",
        "TRUNCATE board_packet CASCADE",
        "TRUNCATE board_packet, packet_delivery, packet_ratification RESTART IDENTITY",
    ):
        with (
            pytest.raises(ProgrammingError, match="board_packet is append-only"),
            transaction.atomic(using="owner"),
        ):
            run_sql(sql, using="owner")
    # A packet is referenced by its deliveries and its ratifications, so
    # PostgreSQL refuses to truncate the packets alone before it asks any
    # trigger.
    with (
        pytest.raises(NotSupportedError, match="foreign key"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE board_packet", using="owner")
    # With CASCADE a truncate of the periods reaches the packets and every
    # other table that references a period, and is refused by a trigger.
    with (
        pytest.raises(ProgrammingError, match="is append-only"),
        transaction.atomic(using="owner"),
    ):
        run_sql("TRUNCATE ledger_period CASCADE", using="owner")
    # The periods on their own, and beside the packets alone, are refused
    # before any trigger is asked: other tables reference them as well.
    for sql in ("TRUNCATE ledger_period", "TRUNCATE board_packet, ledger_period"):
        with pytest.raises(DatabaseError) as error, transaction.atomic(using="owner"):
            run_sql(sql, using="owner")
        assert "append-only" not in str(error.value)


@pytest.mark.django_db
def test_packet_triggers_and_privileges_exist() -> None:
    """The table has its two append-only triggers and the trigger that
    asks for a closed period, each enabled, and the app role holds SELECT
    and INSERT on it and nothing else."""
    triggers = run_sql(
        "SELECT tgname, tgenabled, p.proname FROM pg_trigger t "
        "JOIN pg_proc p ON p.oid = t.tgfoid "
        "WHERE tgrelid = 'board_packet'::regclass AND NOT tgisinternal ORDER BY 1"
    )
    assert triggers == [
        ("board_packet_immutable", "O", "ledger_append_only"),
        ("board_packet_no_truncate", "O", "ledger_append_only"),
        ("board_packet_period_closed", "O", "board_packet_period_closed"),
    ]
    grants = [
        privilege
        for (privilege,) in run_sql(
            "SELECT privilege_type FROM information_schema.role_table_grants "
            "WHERE table_name = 'board_packet' AND grantee = 'homeagent_app' "
            "ORDER BY 1"
        )
    ]
    assert grants == ["INSERT", "SELECT"]
    # Its two unique keys: the one every fenced table has, which a
    # same-company reference to a packet would point at, and its own.
    keys = [
        name
        for (name,) in run_sql(
            "SELECT conname FROM pg_constraint "
            "WHERE conrelid = 'board_packet'::regclass AND contype = 'u' ORDER BY 1"
        )
    ]
    assert keys == [
        "board_packet_association_period_version_uniq",
        "board_packet_company_id_uniq",
    ]
    # Every reference of the model is PROTECT.
    for name in ("company", "association", "period"):
        field = BoardPacket._meta.get_field(name)
        assert isinstance(field, models.ForeignKey), name
        assert field.remote_field.on_delete is models.PROTECT, name


# --- The fence ----------------------------------------------------------------


@pytest.mark.django_db
def test_packets_are_fenced(
    world: World, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=a company reads only its own packets;
    fails_when=another company's packet is returned by either endpoint or
    by SQL;
    no_claim=two companies from the fixture.
    """
    a, b = world.company, two_companies.b
    packets = {a.id: a.board_packet_id, b.id: b.board_packet_id}
    assert a.board_packet_id != b.board_packet_id

    # By raw SQL: each company sees its one packet and nothing of the other.
    for company, other in ((a, b), (b, a)):
        set_company(company.id)
        assert run_sql("SELECT id, company_id FROM board_packet") == [
            (packets[company.id], company.id)
        ]
        assert (
            run_sql("SELECT 1 FROM board_packet WHERE company_id = %s", [other.id])
            == []
        )
        assert (
            run_sql("SELECT 1 FROM board_packet WHERE id = %s", [packets[other.id]])
            == []
        )
        assert not BoardPacket.objects.filter(pk=packets[other.id]).exists()
        assert BoardPacket.objects.get().association_id == company.association_ids[1]
    set_company(None)
    assert run_sql("SELECT 1 FROM board_packet") == []

    # Through both endpoints: each company's admin reads its own list and
    # its own packet, and gets 404 for the other's.
    clients = {a.id: world.client("admin"), b.id: api_client}
    assert api_client.login(b.admin_email).status_code == 200
    for company, other in ((a, b), (b, a)):
        client = clients[company.id]
        listed = client.get(
            f"/api/associations/{company.association_ids[1]}/board-packets"
        )
        assert listed.status_code == 200, listed.content
        assert [item["id"] for item in listed.json()["items"]] == [
            str(packets[company.id])
        ]
        assert listed.json()["association"]["id"] == str(company.association_ids[1])
        own = client.get(f"/api/board-packets/{packets[company.id]}")
        assert own.status_code == 200, own.content
        assert own.json()["id"] == str(packets[company.id])
        assert own.json()["association"]["id"] == str(company.association_ids[1])
        for url in (
            f"/api/associations/{other.association_ids[1]}/board-packets",
            f"/api/board-packets/{packets[other.id]}",
        ):
            refused = client.get(url)
            assert refused.status_code == 404, url
            assert refused.json() == {"detail": "not found"}

    # Under B's company id, with A's own closed month, which the trigger
    # can see: the fence refuses the insert.
    set_company(b.id)
    theirs = books_of(b.association_ids[1])
    set_company(a.id)
    mine = books_of(a.association_ids[1])
    with (
        pytest.raises(ProgrammingError, match="row-level security"),
        transaction.atomic(),
    ):
        insert_packet(mine, "2025-01", 2, company_id=b.id)
    # Under B's company id, with B's own closed month: with A set that
    # month is not visible, so the row is refused before the fence is asked.
    with (
        pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
        transaction.atomic(),
    ):
        insert_packet(theirs, "2025-01", 2)
    # Under A's company id, naming B's closed month: the month is not
    # visible through the fence, so it is not a closed period.
    with (
        pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
        transaction.atomic(),
    ):
        insert_packet(mine, "2025-01", 2, period_id=theirs.periods["2025-01"].id)
    # Under A's company id, naming B's association with A's own closed
    # month: the composite reference refuses it, though a plain foreign key
    # would not.
    _refused(
        "board_packet_association_id_same_company",
        mine,
        "2025-01",
        2,
        association_id=b.association_ids[1],
    )
    # The same row with A's own association is accepted, so each refusal
    # above is the one reference to B and nothing else.
    insert_packet(mine, "2025-01", 2)
    set_company(b.id)
    assert run_sql("SELECT id FROM board_packet") == [(b.board_packet_id,)]


@pytest.mark.django_db
def test_a_packet_waits_for_its_month_to_close(world: World) -> None:
    """The same row the database refuses while its month is open is
    accepted once the month is closed: the refusal is the open month and
    nothing else."""
    books = new_books(world.admin, operating=5_000)
    for _ in range(2):
        with (
            pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
            transaction.atomic(),
        ):
            insert_packet(books, "2025-01")
    assert not BoardPacket.objects.filter(association_id=books.association_id).exists()
    run_sql(
        "UPDATE ledger_period SET status = 'closed' WHERE id = %s",
        [books.periods["2025-01"].id],
    )
    packet_id = insert_packet(books, "2025-01")
    assert BoardPacket.objects.get(pk=packet_id).version == 1
    # The month after it is still open.
    with (
        pytest.raises(ProgrammingError, match=NEEDS_A_CLOSED_PERIOD),
        transaction.atomic(),
    ):
        insert_packet(books, "2025-02")

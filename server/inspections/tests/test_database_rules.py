"""What the database itself holds of a photograph's bytes and of a home's
one open violation (criteria 3 and 4 of docs/specs/m4-7-1-inspections.md):
the stored bytes have the SHA-256 their row names and are a photograph's,
and a home has at most one violation of a kind that is not closed. Checked
with rows written by raw SQL, around the commands. Every test here is
rolled back.

Two transactions that each open a home's first violation at the same
moment are in test_two_violations.py, which uses two connections.
"""

import hashlib
from typing import Any
from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, transaction

from actions.tests.world import World
from inspections.models import InspectionPhotographImage, Violation
from inspections.tests.raw_rows import (
    Ground,
    insert_closing,
    insert_image,
    insert_violation,
)
from inspections.tests.support import png, run_sql

# The check that holds a photograph's bytes to the SHA-256 their row names,
# and the reference that holds the row to a photograph and its SHA-256.
BYTES_CHECK = "inspection_photograph_image_content_sha256_check"
BYTES_REFERENCE = "inspection_photograph_image_photograph_sha256_fk"
# The key that gives a home one violation of a kind for each closing it can
# follow, and one that follows none; the reference that holds a violation
# to a closing of its own home and kind; the key that closes a violation
# once; and the reference that holds a closing to its violation's home and
# kind.
ONE_FOR_A_CLOSING = "violation_unit_kind_previous_closing_uniq"
A_CLOSING_OF_ITS_OWN = "violation_previous_closing_unit_kind_fk"
CLOSED_ONCE = "violation_closing_violation_uniq"
ITS_VIOLATIONS_OWN = "violation_closing_violation_unit_kind_fk"


def _constraint(error: BaseException) -> str | None:
    diag = getattr(error.__cause__, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return None if name is None else str(name)


def _refused(constraint: str, insert_row: Any, *arguments: Any, **columns: Any) -> None:
    """The insert is refused by the constraint with that name, and leaves
    the transaction usable."""
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_row(*arguments, **columns)
    assert _constraint(error.value) == constraint, (constraint, arguments, columns)


def _ground(world: World) -> Ground:
    """The fixture's first association, its one home and its declaration,
    with one rule line for the lawn and one round."""
    company = world.company
    return Ground(
        company.id, world.association_id, company.unit_ids[0], company.document_id
    )


def _digest(content: bytes) -> str:
    """The SHA-256 of some bytes as a row holds it, worked out here."""
    return hashlib.sha256(content).hexdigest()


def _a_photograph_of(
    ground: Ground, content: bytes, unit_id: UUID | None = None
) -> UUID:
    """A photograph whose row names these bytes, with no row of bytes."""
    columns: dict[str, Any] = {"sha256": _digest(content), "byte_count": len(content)}
    if unit_id is not None:
        columns["unit_id"] = unit_id
    return ground.row("inspection_photograph", **columns)


def _bytes_of(photograph_id: UUID) -> list[tuple[Any, ...]]:
    return run_sql(
        "SELECT sha256, content FROM inspection_photograph_image "
        "WHERE photograph_id = %s",
        [photograph_id],
    )


def _open_violations() -> dict[tuple[UUID, str], int]:
    """How many violations that are not closed each home has of each kind,
    for the homes that have one: worked out here, from the two tables."""
    return {
        (unit_id, kind): count
        for unit_id, kind, count in run_sql(
            "SELECT v.unit_id, v.kind, count(*) FROM violation v "
            "WHERE NOT EXISTS (SELECT 1 FROM violation_closing c "
            "WHERE c.violation_id = v.id) GROUP BY v.unit_id, v.kind"
        )
    }


# --- A photograph's bytes (criterion 3) -------------------------------------------


@pytest.mark.django_db
def test_the_bytes_have_the_sha256_their_row_names(world: World) -> None:
    """protects=criterion 3 and inspection rule 3: the bytes the database
    stores for a photograph are the ones its row names, whoever writes
    them, so that a picture shown as a finding's evidence is the file that
    was taken in;
    fails_when=a row of `inspection_photograph_image` whose bytes are
    another file's, differ in one bit, hold one byte more or one fewer, or
    stand under their digest written in upper case, is accepted, by raw
    SQL or through the ORM, or is refused by anything but the check on the
    bytes' SHA-256; or the bytes the row does name are refused or read back
    changed;
    no_claim=the SHA-256 is worked out by PostgreSQL's own `sha256` and
    held here to Python's; the bytes are a few dozen, written out by `png`.
    """
    ground = _ground(world)
    company_id = ground.company_id
    content = png(tail=b"what was seen")
    another_file = png(tail=b"what was not")
    named = _digest(content)
    assert named != _digest(another_file)
    photograph_id = _a_photograph_of(ground, content)

    one_bit_changed = content[:-1] + bytes([content[-1] ^ 1])
    for wrong in (
        another_file,
        one_bit_changed,
        content + b"\x00",
        content[:-1],
        content[1:],
        b"\x00",
    ):
        assert wrong != content
        # The row names the photograph's own SHA-256, so that the reference
        # to the photograph holds and the bytes alone are wrong.
        _refused(
            BYTES_CHECK, insert_image, company_id, photograph_id, wrong, sha256=named
        )
    # The right bytes under their digest in upper case: PostgreSQL writes a
    # digest in lower case, and the check compares the text.
    _refused(
        BYTES_CHECK,
        insert_image,
        company_id,
        photograph_id,
        content,
        sha256=named.upper(),
    )
    # Through the ORM as by raw SQL.
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        InspectionPhotographImage.objects.create(
            company_id=company_id,
            photograph_id=photograph_id,
            sha256=named,
            content=another_file,
        )
    assert _constraint(error.value) == BYTES_CHECK
    assert _bytes_of(photograph_id) == []

    # The bytes the row names are stored, and read back as they went in.
    image_id = insert_image(company_id, photograph_id, content)
    ((stored, digest, worked_out),) = run_sql(
        "SELECT content, sha256, encode(sha256(content), 'hex') "
        "FROM inspection_photograph_image WHERE id = %s",
        [image_id],
    )
    assert (bytes(stored), digest, worked_out) == (content, named, named)
    assert _digest(bytes(stored)) == named
    through_the_orm = InspectionPhotographImage.objects.get(photograph_id=photograph_id)
    assert (bytes(through_the_orm.content), through_the_orm.sha256) == (content, named)


@pytest.mark.django_db
def test_the_bytes_are_a_photographs(world: World) -> None:
    """protects=criterion 3: a row of bytes belongs to a photograph and
    holds that photograph's own file, so that no file can be stored under
    a photograph whose row names another;
    fails_when=a row of `inspection_photograph_image` that names a
    photograph with the SHA-256 of another file, another photograph's
    among them, is accepted although the bytes do have the SHA-256 the row
    names, or is refused by anything but the reference to the photograph
    and its SHA-256; a row that names a photograph that does not exist is
    accepted; or a photograph is refused its own file;
    no_claim=the reference is to `inspection_photograph (id, sha256)`; that
    a photograph's own SHA-256 is the one of the file that came beside the
    call is the command's.
    """
    ground = _ground(world)
    company_id = ground.company_id
    first_file = png(tail=b"the first home's front")
    second_file = png(tail=b"the second home's front")
    a_third_file = png(tail=b"no photograph's file")
    first = _a_photograph_of(ground, first_file)
    second = _a_photograph_of(ground, second_file, ground.home())

    # Each file is whole, under its own SHA-256: the check on the bytes is
    # met, and the row is of no photograph.
    for photograph_id, content in (
        (first, second_file),
        (second, first_file),
        (first, a_third_file),
        (second, a_third_file),
    ):
        _refused(BYTES_REFERENCE, insert_image, company_id, photograph_id, content)
        with pytest.raises(IntegrityError) as error, transaction.atomic():
            InspectionPhotographImage.objects.create(
                company_id=company_id,
                photograph_id=photograph_id,
                sha256=_digest(content),
                content=content,
            )
        assert _constraint(error.value) == BYTES_REFERENCE
    # A photograph that does not exist: one of the two references to a
    # photograph refuses it, the one to a row of the same company first.
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        insert_image(company_id, uuid4(), first_file)
    assert _constraint(error.value) in (
        "inspection_photograph_image_photograph_id_same_company",
        BYTES_REFERENCE,
    )
    assert _bytes_of(first) == _bytes_of(second) == []

    # Each photograph takes its own file, and a third photograph, of
    # another home, that names the first one's file takes that file too.
    insert_image(company_id, first, first_file)
    insert_image(company_id, second, second_file)
    third = _a_photograph_of(ground, first_file, ground.home())
    insert_image(company_id, third, first_file)
    for photograph_id, content in (
        (first, first_file),
        (second, second_file),
        (third, first_file),
    ):
        ((digest, stored),) = _bytes_of(photograph_id)
        assert (digest, bytes(stored)) == (_digest(content), content)


# --- One open violation of a home and a kind (criterion 4) ------------------------


@pytest.mark.django_db
def test_the_database_refuses_a_second_open_violation(world: World) -> None:
    """protects=criterion 4 and inspection rule 7: a home has at most one
    violation of a kind that is not closed, held by the database whoever
    writes the row, so that a finding is added to the one violation and a
    notice is written about the one;
    fails_when=while a home has a violation of a kind that is not closed,
    the database accepts a second one of that home and kind: one that
    names no closing, one that names a closing another violation names,
    one that names a closing of another home, or one that names a closing
    of another kind; or one of the four is refused by anything but the key
    on a home, a kind and the closing before, for the first two, and the
    reference to a closing of the same home and kind, for the last two; or
    the database refuses the one violation that may follow a closing, or
    a first violation of another home or another kind;
    no_claim=one transaction and rows written one statement at a time; two
    transactions at once are in test_two_violations.py. A violation and
    its closing written in one statement are the next test's.
    """
    ground = _ground(world)
    company_id, association_id = ground.company_id, ground.association_id
    home, another_home = ground.home(), ground.home()
    scope = (company_id, association_id, home)

    # The home's first violation for the lawn, which names no closing.
    first = insert_violation(*scope)
    assert _open_violations() == {(home, "lawn"): 1}
    # A second one with no closing named.
    _refused(ONE_FOR_A_CLOSING, insert_violation, *scope)
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        Violation.objects.create(
            company_id=company_id,
            association_id=association_id,
            unit_id=home,
            kind="lawn",
        )
    assert _constraint(error.value) == ONE_FOR_A_CLOSING

    # Two closings that no violation names: one of another home, for the
    # lawn, and one of this home, for vehicles.
    elsewhere = insert_violation(company_id, association_id, another_home)
    of_another_home = insert_closing(company_id, elsewhere, another_home)
    vehicles = insert_violation(*scope, kind="vehicles")
    of_another_kind = insert_closing(company_id, vehicles, home, kind="vehicles")
    assert _open_violations() == {(home, "lawn"): 1}
    # While the first is open, neither can be named for this home's lawn.
    for closing_id in (of_another_home, of_another_kind):
        _refused(
            A_CLOSING_OF_ITS_OWN,
            insert_violation,
            *scope,
            previous_closing_id=closing_id,
        )

    # The first is closed. No second violation can name no closing, now or
    # ever: the first holds that place.
    first_closing = insert_closing(company_id, first, home)
    assert _open_violations() == {}
    _refused(ONE_FOR_A_CLOSING, insert_violation, *scope)
    # The one that follows names the first one's closing, and is open.
    second = insert_violation(*scope, previous_closing_id=first_closing)
    assert _open_violations() == {(home, "lawn"): 1}

    # While the second is open, the four of criterion 4.
    # One with no closing named.
    _refused(ONE_FOR_A_CLOSING, insert_violation, *scope)
    # One that names a closing another violation names.
    _refused(
        ONE_FOR_A_CLOSING, insert_violation, *scope, previous_closing_id=first_closing
    )
    # One that names a closing of another home.
    _refused(
        A_CLOSING_OF_ITS_OWN,
        insert_violation,
        *scope,
        previous_closing_id=of_another_home,
    )
    # One that names a closing of another kind.
    _refused(
        A_CLOSING_OF_ITS_OWN,
        insert_violation,
        *scope,
        previous_closing_id=of_another_kind,
    )
    # And one that names a closing that does not exist.
    with pytest.raises(IntegrityError), transaction.atomic():
        insert_violation(*scope, previous_closing_id=uuid4())
    assert _open_violations() == {(home, "lawn"): 1}

    # The second is put right. The third names that closing; no other
    # closing of the home's lawn, and none at all, can be named again.
    second_closing = insert_closing(
        company_id,
        second,
        home,
        reason="cured",
        photograph_id=ground.row("inspection_photograph"),
        note="",
    )
    third = insert_violation(*scope, previous_closing_id=second_closing)
    for taken in (None, first_closing, second_closing):
        _refused(ONE_FOR_A_CLOSING, insert_violation, *scope, previous_closing_id=taken)
    assert _open_violations() == {(home, "lawn"): 1}

    # The home's lawn holds nothing of another home or another kind: each
    # takes the violation that follows its own closing, and a kind with no
    # violation yet its first.
    insert_violation(
        company_id, association_id, another_home, previous_closing_id=of_another_home
    )
    insert_violation(*scope, kind="vehicles", previous_closing_id=of_another_kind)
    insert_violation(*scope, kind="trash_containers")
    assert _open_violations() == {
        (home, "lawn"): 1,
        (another_home, "lawn"): 1,
        (home, "vehicles"): 1,
        (home, "trash_containers"): 1,
    }
    # The home's violations for the lawn, in the order they were written:
    # each but the first names the closing of the one before it.
    assert run_sql(
        "SELECT id, previous_closing_id FROM violation "
        "WHERE unit_id = %s AND kind = 'lawn' ORDER BY id",
        [home],
    ) == [(first, None), (second, first_closing), (third, second_closing)]


@pytest.mark.django_db
def test_no_closing_is_left_to_name_while_a_violation_is_open(world: World) -> None:
    """protects=criterion 4, by what its four refusals rest on: a closing
    is of one violation and carries that violation's home and kind, so
    that while a home's violation of a kind is open every closing of that
    home and kind is named already, and a second open one has nothing to
    name;
    fails_when=a violation can be closed a second time, which would leave
    a closing of the home and kind that no violation names; a closing can
    be written for a violation of another home or another kind under this
    home and this kind; or a violation written in one statement with a
    closing of itself, which it also names as the closing before it, adds
    to the home's open violations;
    no_claim=the last is one statement of raw SQL that no command writes:
    the database takes it, and it is shown here only to leave the home's
    count of open violations as it was.
    """
    ground = _ground(world)
    company_id, association_id = ground.company_id, ground.association_id
    home, another_home = ground.home(), ground.home()
    scope = (company_id, association_id, home)

    first = insert_violation(*scope)
    first_closing = insert_closing(company_id, first, home)
    second = insert_violation(*scope, previous_closing_id=first_closing)
    elsewhere = insert_violation(company_id, association_id, another_home)
    vehicles = insert_violation(*scope, kind="vehicles")
    assert _open_violations() == {
        (home, "lawn"): 1,
        (another_home, "lawn"): 1,
        (home, "vehicles"): 1,
    }

    # A violation is closed once: the first cannot gain a second closing
    # that nobody names.
    _refused(CLOSED_ONCE, insert_closing, company_id, first, home, note="Once more.")
    # A closing carries its violation's home and kind: the open violation
    # of another home, and of another kind, cannot be closed under this
    # home and the lawn.
    _refused(ITS_VIOLATIONS_OWN, insert_closing, company_id, elsewhere, home)
    _refused(ITS_VIOLATIONS_OWN, insert_closing, company_id, vehicles, home)
    with pytest.raises(IntegrityError), transaction.atomic():
        insert_closing(company_id, uuid4(), home)
    # So the home's lawn has one closing, which the second violation names.
    assert run_sql(
        "SELECT id FROM violation_closing WHERE unit_id = %s AND kind = 'lawn'",
        [home],
    ) == [(first_closing,)]
    assert run_sql(
        "SELECT id FROM violation WHERE previous_closing_id = %s", [first_closing]
    ) == [(second,)]

    # A violation and its own closing in one statement: each reference is
    # asked when the statement ends, and finds the other row. The violation
    # is closed from the start, so the home still has one that is open.
    violation_id, closing_id = uuid4(), uuid4()
    run_sql(
        "WITH made AS (INSERT INTO violation (id, company_id, association_id, "
        "unit_id, kind, previous_closing_id) VALUES (%s, %s, %s, %s, 'lawn', %s)) "
        "INSERT INTO violation_closing (id, company_id, violation_id, unit_id, "
        "kind, reason, note, closed_by_type) "
        "VALUES (%s, %s, %s, %s, 'lawn', 'withdrawn', 'Recorded by mistake.', "
        "'system')",
        [
            violation_id,
            company_id,
            association_id,
            home,
            closing_id,
            closing_id,
            company_id,
            violation_id,
            home,
        ],
    )
    assert _open_violations() == {
        (home, "lawn"): 1,
        (another_home, "lawn"): 1,
        (home, "vehicles"): 1,
    }
    # And its closing is named: by itself.
    _refused(
        ONE_FOR_A_CLOSING, insert_violation, *scope, previous_closing_id=closing_id
    )
    _refused(ONE_FOR_A_CLOSING, insert_violation, *scope)

"""The three readings that say who checked and what was sent, together
(R1-18 of docs/specs/r1-who-checked-and-what-was-sent.md): the Bank
reading's `review`, the two lists of an item of the packets' list, and the
company's name and the deliveries of an answer sheet.

Each reads and writes nothing, needs a staff session and no role, and
sends a person by the one rule of a person's label, `staff_label` of
`audit/api.py`, reached through that module when the reading is asked.
Nothing this piece adds to an answer holds an email address under a name
of its own, and the modules that build what the readings add name no
clock.

One company, the fixture's first, with a staff member in every role. The
fixture's statement is reconciled again by the accountant and that
reconciliation reviewed by the manager, the fixture's packet is given and
ratified once more, and a questionnaire that came with a contact is
finalized and recorded as sent twice: so each reading shows a person this
piece sends, and three people stand in them. Every test is rolled back.
"""

import ast
import datetime
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.tests.world import ROLES, World, table_counts, table_rows
from audit import api as audit_api
from conftest import ApiClient, TwoCompanies, executed
from signoffs import reading, standing
from signoffs.tests.support import (
    GIVEN,
    RATIFIED,
    SENT,
    SIGNOFF_TABLES,
    given_payload,
    ratified_payload,
    review,
    sent_payload,
)
from tenancy.context import set_company

MONTH = "2025-01"
# The names two of the three people are given: made up, the world's own.
ADMIN_NAME = "Morgan Ellery"
MANAGER_NAME = "Dana Whitcombe"
# What the replaced rule answers, whatever it is handed.
SOMEBODY = "somebody"
# The lender's contact the test's questionnaire comes with: made up, with
# an address at example.com.
CONTACT = {
    "name": "Marlow Quince",
    "email": "marlow.quince@example.com",
    "phone": "555-0147",
}
# What a person typed for whom a thing was given or sent to. None holds an
# address of a staff member.
GIVEN_TO = "The five directors"
SENT_TO = "Tessway Mortgage, by its own portal"
MISSING = UUID("01960000-0000-7000-8000-00000000dead")
# The nine names the Bank reading had before this piece, and the one it
# gained.
BANK_NAMES = {
    "bank_account",
    "association",
    "period",
    "statement",
    "ledger_balance_cents",
    "deposits_in_transit",
    "outstanding_payments",
    "difference_cents",
    "reconciliation",
}


@dataclass(frozen=True)
class Shown:
    """Where the three readings find the records the test made."""

    bank_account_id: UUID
    # The association whose January is closed, and its packet.
    association_id: UUID
    packet_id: UUID
    # The questionnaire that came with a contact, and its sheet.
    questionnaire_id: UUID
    sheet_id: UUID
    # The reconciliation the accountant made, which the manager reviewed.
    reconciliation_id: UUID


def _record(world: World) -> Shown:
    """Records for each of the three readings to show, by three people.

    The accountant reconciles the fixture's statement again and the
    manager reviews that reconciliation; the manager records the fixture's
    packet as given, after the admin's record, and the accountant as
    ratified; and a questionnaire with a contact is taken in and finalized
    by the admin, and recorded as sent by the admin and then by the
    manager. The company is left set."""
    company = world.company
    admin, manager, accountant = (
        world.actors["admin"],
        world.actors["manager"],
        world.actors["accountant"],
    )
    reconciliation_id = UUID(
        executed(
            "reconcile_bank_account",
            {"statement_id": str(company.bank_statement_id)},
            accountant,
        )["reconciliation_id"]
    )
    review(manager, reconciliation_id)
    executed(
        GIVEN,
        given_payload(company.board_packet_id, method="meeting", given_to=GIVEN_TO),
        manager,
    )
    executed(RATIFIED, ratified_payload(company.board_packet_id), accountant)
    closed_id = company.association_ids[1]
    questionnaire_id = executed(
        "receive_lender_questionnaire",
        {
            "association_id": str(closed_id),
            "unit_id": str(company.unit_ids[1]),
            "lender_name": "Tessway Mortgage",
            "received_date": "2025-02-12",
            "questions": ["How many units are in the project?"],
            "return_by": "2025-02-26",
            "contact_name": CONTACT["name"],
            "contact_email": CONTACT["email"],
            "contact_phone": CONTACT["phone"],
        },
        admin,
    )["questionnaire_id"]
    sheet_id = executed(
        "finalize_lender_questionnaire",
        {
            "questionnaire_id": questionnaire_id,
            "as_of": MONTH,
            "answers": [
                {
                    "question": 1,
                    "label": "not_found",
                    "answer": "Nothing on file answers this question.",
                    "value": None,
                    "sources": [],
                }
            ],
        },
        admin,
    )["answer_sheet_id"]
    executed(
        SENT, sent_payload(sheet_id, method="fax", sent_to="Tessway Mortgage"), admin
    )
    executed(
        SENT, sent_payload(sheet_id, method="lender_portal", sent_to=SENT_TO), manager
    )
    return Shown(
        bank_account_id=company.bank_account_id,
        association_id=closed_id,
        packet_id=company.board_packet_id,
        questionnaire_id=UUID(questionnaire_id),
        sheet_id=UUID(sheet_id),
        reconciliation_id=reconciliation_id,
    )


def _bank_url(bank_account_id: UUID) -> str:
    return f"/api/bank-accounts/{bank_account_id}/reconciliation"


def _packets_url(association_id: UUID) -> str:
    return f"/api/associations/{association_id}/board-packets"


def _questionnaire_url(questionnaire_id: UUID) -> str:
    return f"/api/lender-questionnaires/{questionnaire_id}"


def _asked(shown: Shown) -> list[tuple[str, dict[str, Any]]]:
    """The three readings, each as a path and its query."""
    return [
        (_bank_url(shown.bank_account_id), {"period": MONTH}),
        (_packets_url(shown.association_id), {}),
        (_questionnaire_url(shown.questionnaire_id), {}),
    ]


def _answers(client: ApiClient, shown: Shown) -> dict[str, Any]:
    """The three readings as the server sends them now, each answering
    200: `bank`, `packets` and `questionnaire`."""
    answers: dict[str, Any] = {}
    for name, (path, query) in zip(
        ("bank", "packets", "questionnaire"), _asked(shown), strict=True
    ):
        response = client.get(path, query)
        assert response.status_code == 200, (path, response.content)
        answers[name] = response.json()
    return answers


def _item(answers: dict[str, Any], shown: Shown) -> dict[str, Any]:
    """The item of the fixture's packet in the packets' list."""
    (item,) = [
        item
        for item in answers["packets"]["items"]
        if item["id"] == str(shown.packet_id)
    ]
    found: dict[str, Any] = item
    return found


def _added(answers: dict[str, Any], shown: Shown) -> dict[str, Any]:
    """What this piece adds to the three answers, by where it stands: the
    Bank reading's `review`, the two lists of every item of the packets'
    list, and the sheet's `company_name` and `deliveries`."""
    added: dict[str, Any] = {"review": answers["bank"]["review"]}
    for item in answers["packets"]["items"]:
        added[f"deliveries of packet {item['id']}"] = item["deliveries"]
        added[f"ratifications of packet {item['id']}"] = item["ratifications"]
    sheet = answers["questionnaire"]["answer_sheet"]
    added["company_name"] = sheet["company_name"]
    added["deliveries of the sheet"] = sheet["deliveries"]
    return added


def _people(answers: dict[str, Any], shown: Shown) -> dict[str, dict[str, Any]]:
    """Every person this piece sends, by where the person stands: who
    reconciled and who reviewed, and who recorded each entry of the
    fixture's packet and of the sheet, the one that stands first."""
    review_ = answers["bank"]["review"]
    people = {
        "review.reconciled_by": review_["reconciled_by"],
        "review.reviewed_by": review_["reviewed_by"],
    }
    item = _item(answers, shown)
    sheet = answers["questionnaire"]["answer_sheet"]
    for name, entries in (
        ("a packet's deliveries", item["deliveries"]),
        ("a packet's ratifications", item["ratifications"]),
        ("a sheet's deliveries", sheet["deliveries"]),
    ):
        for place, entry in enumerate(entries):
            people[f"{name}[{place}].recorded_by"] = entry["recorded_by"]
    return people


def _names_held(value: Any) -> Iterator[str]:
    """Every name an answer holds, at any depth."""
    if isinstance(value, dict):
        for name, held in value.items():
            yield name
            yield from _names_held(held)
    elif isinstance(value, list):
        for held in value:
            yield from _names_held(held)


def _staff_held(value: Any) -> Iterator[dict[str, Any]]:
    """Every staff member an answer sends as a person, at any depth: an
    object of `type`, `id` and `label` whose type is `staff`. Those this
    piece adds are among them, and so are a packet's maker and a sheet's
    finalizer, which were there before."""
    if isinstance(value, dict):
        if set(value) == {"type", "id", "label"} and value["type"] == "staff":
            yield value
        for held in value.values():
            yield from _staff_held(held)
    elif isinstance(value, list):
        for held in value:
            yield from _staff_held(held)


@pytest.mark.django_db
def test_the_three_readings_write_nothing(
    world: World, two_companies: TwoCompanies, api_client: ApiClient
) -> None:
    """protects=R1-18: each of the three readings, with a record of this
    piece to show, reads: it leaves every row of every table as it was,
    takes no POST, needs a staff session and no role, and answers nothing
    of another company;
    fails_when=a reading writes, changes or deletes a row of any fenced
    table, or sends a statement that changes a row of anything but the
    session; one of the three answers a POST with anything but 405;
    answers anything but 401 with no session; refuses one of the four
    roles, or shows one role another record than the next; or answers
    another company's bank account, association or questionnaire with
    anything but 404;
    no_claim=the rows are compared for the company that is set, which is
    the one the records are in; the other company's rows are held by the
    fence's own test. What each reading holds is in the tests of the three
    readings, and who a person reads as in the test below.
    """
    shown = _record(world)
    other = two_companies.b
    asked = _asked(shown)

    # No session: 401 for each of the three.
    for path, query in asked:
        response = api_client.get(path, query)
        assert response.status_code == 401, path
        assert response.json() == {"detail": "Unauthorized"}

    # Each of the four roles reads each, and reads the same records.
    seen = {}
    for role in ROLES:
        answers = _answers(world.client(role), shown)
        seen[role] = _added(answers, shown)
    assert all(seen[role] == seen["admin"] for role in ROLES)
    # And there is something of this piece in each of the three.
    of_admin = seen["admin"]
    assert of_admin["review"]["reviewed_by"] is not None
    assert len(of_admin[f"deliveries of packet {shown.packet_id}"]) == 2
    assert len(of_admin[f"ratifications of packet {shown.packet_id}"]) == 2
    assert len(of_admin["deliveries of the sheet"]) == 2

    # Reading writes nothing: no row of any table differs, and the only
    # statements that change a row are the session's.
    client = world.client("read_only")
    set_company(world.company.id)
    counts, rows = table_counts(), table_rows()
    assert all(counts[table] >= 1 for table in SIGNOFF_TABLES)
    with CaptureQueriesContext(connection) as captured:
        _answers(client, shown)
    statements = [query["sql"] for query in captured.captured_queries]
    changing = ("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    written = [sql for sql in statements if sql.lstrip().upper().startswith(changing)]
    assert all("django_session" in sql for sql in written), written
    # The tables of this piece are read, and only read.
    for table in SIGNOFF_TABLES:
        naming = [sql for sql in statements if f'"{table}"' in sql]
        assert naming, table
        assert all(sql.lstrip().upper().startswith("SELECT") for sql in naming), table
    set_company(world.company.id)
    assert table_counts() == counts
    assert table_rows() == rows

    # None takes a POST.
    for path, _ in asked:
        assert client.post(path, {}).status_code == 405, path

    # Another company's rows, and rows that do not exist, answer 404.
    for bank_account_id in (other.bank_account_id, MISSING):
        response = client.get(_bank_url(bank_account_id), {"period": MONTH})
        assert response.status_code == 404, bank_account_id
    for association_id in (other.association_ids[1], MISSING):
        assert client.get(_packets_url(association_id)).status_code == 404
    for questionnaire_id in (other.questionnaire_id, MISSING):
        assert client.get(_questionnaire_url(questionnaire_id)).status_code == 404


@pytest.mark.django_db
def test_a_person_of_the_readings_is_the_one_rules(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=R1-18 and work rule 2: every person this piece sends, who
    reconciled, who reviewed and who recorded a delivery or a ratification,
    is sent by the one rule of a person's label: the email where no name
    is set and the name where one is, reached through `audit.api` at the
    time the reading is asked; and nothing this piece adds holds an email
    address under a name of its own;
    fails_when=one of the eight people of the three readings is another
    staff member than the one who did the thing, or holds another name
    than `type`, `id` and `label`; a person with no name reads as anything
    but their email, or a person named by `set_staff_name` as anything but
    that name, in any of the three, as when a reading keeps its own
    statement of emails; with `staff_label` replaced by a function that
    answers "somebody", one label of the three readings is anything else,
    as when a reading binds the rule when its file is loaded or works a
    label out by itself; what this piece adds holds the name `email` at
    any depth, or, with the rule replaced, a staff member's address
    anywhere; or a reconciliation's `by` or the questionnaire's `contact`
    lose their `email`;
    no_claim=three people, an admin, a manager and an accountant, of whom
    two are given a name; the system and an agent as the one who
    reconciled are the Bank reading's own test's; of the labels the
    readings held before this piece, the maker of the fixture's packet and
    the finalizer of the sheet are read beside the eight, and `n1`'s own
    test holds them on books of its own.
    """
    shown = _record(world)
    ids = {
        role: str(world.staff_ids[role]) for role in ("admin", "manager", "accountant")
    }
    emails = {role: world.emails[role] for role in ids}
    # Who stands where: the row recorded last first in each list.
    who = {
        "review.reconciled_by": "accountant",
        "review.reviewed_by": "manager",
        "a packet's deliveries[0].recorded_by": "manager",
        "a packet's deliveries[1].recorded_by": "admin",
        "a packet's ratifications[0].recorded_by": "accountant",
        "a packet's ratifications[1].recorded_by": "admin",
        "a sheet's deliveries[0].recorded_by": "manager",
        "a sheet's deliveries[1].recorded_by": "admin",
    }
    client = world.client("read_only")

    def labels() -> tuple[dict[str, str | None], dict[str, Any]]:
        """The label of each of the eight people, by where the person
        stands, and the answers they were read from. Each person is a
        staff member with the three names of an `ActorOut`, and the one
        who did the thing."""
        answers = _answers(client, shown)
        set_company(world.company.id)
        people = _people(answers, shown)
        assert set(people) == set(who)
        for where, person in people.items():
            assert set(person) == {"type", "id", "label"}, where
            assert (person["type"], person["id"]) == ("staff", ids[who[where]]), where
        return {where: person["label"] for where, person in people.items()}, answers

    def as_they_were(answers: dict[str, Any]) -> None:
        """The names the three readings held before this piece are as they
        are: the Bank reading's nine, a reconciliation's `by` with its
        `email`, and the questionnaire's `contact` with its own."""
        bank = answers["bank"]
        assert set(bank) == BANK_NAMES | {"review"}
        assert set(bank["reconciliation"]) == {"reconciled_at", "by", "current"}
        assert bank["reconciliation"]["by"] == {
            "type": "staff",
            "id": ids["accountant"],
            "email": emails["accountant"],
        }
        assert answers["questionnaire"]["contact"] == CONTACT

    def no_name_email(answers: dict[str, Any]) -> dict[str, Any]:
        """What this piece adds, which holds the name `email` nowhere."""
        added = _added(answers, shown)
        for where, part in added.items():
            assert not [name for name in _names_held(part) if "email" in name], where
        return added

    def every_label(answers: dict[str, Any]) -> dict[str, set[Any]]:
        """Every label the three readings send for a staff member, by the
        staff member's role here: the eight this piece adds, and the maker
        of the fixture's packet and the finalizer of the sheet, which the
        readings held before."""
        role_of = {staff_id: role for role, staff_id in ids.items()}
        held = list(_staff_held(answers))
        assert len(held) == 10
        by_role: dict[str, set[Any]] = {}
        for person in held:
            by_role.setdefault(role_of[person["id"]], set()).add(person["label"])
        return by_role

    # 1. Nobody has a name: each of the eight reads as their email.
    found, answers = labels()
    assert found == {where: emails[role] for where, role in who.items()}
    assert every_label(answers) == {role: {emails[role]} for role in ids}
    as_they_were(answers)
    no_name_email(answers)

    # 2. The admin and the manager are given a name by the command, and
    # the accountant none: the two read as their names in all three
    # readings, and the accountant still as the email.
    for role, name in (("admin", ADMIN_NAME), ("manager", MANAGER_NAME)):
        executed(
            "set_staff_name", {"staff_user_id": ids[role], "name": name}, world.admin
        )
    called = {
        "admin": ADMIN_NAME,
        "manager": MANAGER_NAME,
        "accountant": emails["accountant"],
    }
    found, answers = labels()
    assert found == {where: called[role] for where, role in who.items()}
    assert every_label(answers) == {role: {called[role]} for role in ids}
    as_they_were(answers)
    added = no_name_email(answers)
    # Neither of the two who have a name is sent by an address in what
    # this piece adds.
    for role in ("admin", "manager"):
        assert emails[role] not in json.dumps(added), role

    # 3. With another function in the place of the one rule, every label
    # of the three readings is what it answers, and no staff member's
    # address stands anywhere in what this piece adds.
    monkeypatch.setattr(audit_api, "staff_label", lambda name, email: SOMEBODY)
    found, answers = labels()
    assert found == dict.fromkeys(who, SOMEBODY)
    assert every_label(answers) == {role: {SOMEBODY} for role in ids}
    as_they_were(answers)
    added = no_name_email(answers)
    for role, email in emails.items():
        assert email not in json.dumps(added), role
    # What a person typed is sent as it was typed.
    item = _item(answers, shown)
    assert [entry["given_to"] for entry in item["deliveries"]] == [
        GIVEN_TO,
        "The board",
    ]
    sheet = answers["questionnaire"]["answer_sheet"]
    assert [entry["sent_to"] for entry in sheet["deliveries"]] == [
        SENT_TO,
        "Tessway Mortgage",
    ]
    assert sheet["company_name"] == world.company.name


# What a module would name to read a clock, as an attribute of a module or
# of a class, and what it would import to do so.
CLOCK_ATTRIBUTES = frozenset({"today", "now", "utcnow", "localtime", "localdate"})
CLOCK_MODULES = frozenset({"time", "django.utils.timezone"})
CLOCK_NAMES = frozenset({"Now", "timezone", "now", "today", "utcnow", "TransactionNow"})
# What a statement would hold to read the database's clock.
CLOCK_SQL = (
    "current_date",
    "current_time",
    "now(",
    "clock_timestamp",
    "statement_timestamp",
    "transaction_timestamp",
    "localtimestamp",
)


def _clock_words(source: str) -> list[str]:
    """What a module's source names that reads a clock, read on its syntax
    tree: an attribute such as `date.today` or `timezone.now`, a module
    that gives the time, or one of the names a clock is imported by."""
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Attribute) and node.attr in CLOCK_ATTRIBUTES:
            found.append(f"attribute {node.attr}")
        elif isinstance(node, ast.Import):
            found += [
                f"import {alias.name}"
                for alias in node.names
                if alias.name in CLOCK_MODULES
            ]
        elif isinstance(node, ast.ImportFrom):
            if node.module in CLOCK_MODULES:
                found.append(f"from {node.module}")
            found += [
                f"from {node.module} import {alias.name}"
                for alias in node.names
                if alias.name in CLOCK_NAMES
            ]
        elif isinstance(node, ast.Name) and node.id in CLOCK_NAMES:
            found.append(f"name {node.id}")
    return found


@pytest.mark.django_db
def test_the_readings_read_no_clock(world: World) -> None:
    """protects=R1-18 and the spec's part 4: the two modules that build
    what the three readings add read no clock, so that a reading answers
    the same on any day for the same rows;
    fails_when=`signoffs/reading.py` or `signoffs/standing.py` names
    `date.today`, `datetime.now`, `timezone.now` or the like, imports
    `time`, `django.utils.timezone`, `Now` or `timezone`; or a statement
    one of the three functions of `reading.py` sends holds `CURRENT_DATE`,
    `now(`, `clock_timestamp` or the like, changes a row, or is one of
    more than three;
    no_claim=the two modules are read on their syntax trees, so a clock
    reached through another module would not be seen; the statements are
    those of the three functions called here, for one reconciliation with
    a review, two packets and one sheet; the commands' own source is held
    by the test of the days.
    """
    for module in (reading, standing):
        assert module.__file__ is not None
        path = Path(module.__file__)
        assert path.parent.name == "signoffs"
        assert _clock_words(path.read_text(encoding="utf-8")) == [], path.name
    # The reader of the source finds a clock where one is named.
    with_a_clock = (
        "import datetime\n"
        "from django.utils import timezone\n"
        "day = datetime.date.today()\n"
        "moment = timezone.now()\n"
    )
    assert set(_clock_words(with_a_clock)) == {
        "from django.utils import timezone",
        "attribute today",
        "name timezone",
        "attribute now",
    }

    shown = _record(world)
    company = world.company
    set_company(company.id)
    with CaptureQueriesContext(connection) as of_review:
        answered = reading.reconciliation_review(
            shown.reconciliation_id,
            "staff",
            world.staff_ids["accountant"],
            shown.association_id,
            datetime.date(2025, 1, 1),
            datetime.date(2025, 1, 31),
        )
    assert answered["reviewed_by"] is not None
    with CaptureQueriesContext(connection) as of_packets:
        records = reading.packet_records([shown.packet_id])
    assert len(records[shown.packet_id]["deliveries"]) == 2
    with CaptureQueriesContext(connection) as of_sheet:
        sent = reading.sheet_records(shown.sheet_id, company.id)
    assert len(sent["deliveries"]) == 2
    for name, captured in (
        ("review", of_review),
        ("packets", of_packets),
        ("sheet", of_sheet),
    ):
        statements = [query["sql"] for query in captured.captured_queries]
        # One for the rows, one for the labels, and for a review one for
        # the count, for a sheet one for the company's name.
        assert 1 <= len(statements) <= 3, (name, statements)
        for sql in statements:
            assert sql.lstrip().upper().startswith("SELECT"), (name, sql)
            lowered = sql.lower()
            for word in CLOCK_SQL:
                assert word not in lowered, (name, word, sql)
            assert "journal_" not in lowered, (name, sql)

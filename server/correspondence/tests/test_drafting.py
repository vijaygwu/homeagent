"""What stands in the way of a draft, `why_no_draft` of
`correspondence/drafting.py` (docs/specs/m4-2-2-owner-reply-agent.md,
"Which emails it drafts"): the first four rows of the spec's table, in
their order, and the association and the home code reads from the sender.

The function is asked here by itself, as the runner asks it; what the
email's reading makes of it is test_draft_reading.py's, and what the
runner does with each answer the runner's own tests'. Every test is
rolled back.
"""

from typing import Any
from uuid import UUID

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from actions.execute import autonomy_level
from actions.models import AutonomySetting
from actions.tests.world import World
from conftest import ApiClient, executed
from correspondence import drafting
from correspondence.models import OwnerEmail
from correspondence.sender import sender_of
from correspondence.tests.drafts_support import (
    FINALIZE,
    a_draft_that_needs_a_person,
    a_draft_that_waits,
    quoting_body,
    reject,
)
from correspondence.tests.readings_support import a_home, a_person, sold
from correspondence.tests.support import (
    finalize,
    part,
    receive,
    reply_body,
    set_aside,
)
from tenancy.context import set_company

# The four things that stand in the way, in the order the spec's table
# asks them, written out here and not read from the code.
IN_ORDER = ("gone", "no_association", "several_associations", "level_off")


def _asked(email_id: UUID) -> str | None:
    """What stands in the way of a draft of an email today, by the one
    function, asked as the runner asks it: with the sender the one rule
    finds."""
    email = OwnerEmail.objects.get(pk=email_id)
    return drafting.why_no_draft(email, sender_of(email.from_address))


def _level(world: World, value: str, association_id: UUID | None) -> None:
    payload: dict[str, Any] = {"command_name": FINALIZE, "level": value}
    if association_id is not None:
        payload["association_id"] = str(association_id)
    executed("set_autonomy_level", payload, world.admin)


@pytest.mark.django_db
def test_the_four_things_that_stand_in_the_way_are_asked_in_their_order(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criteria 7 and 9, as far as they are of this function, and
    rule 2 of the piece: the agent drafts only for a sender whose homes
    are of one association; `why_no_draft` gives `gone` for an email that
    has a handling or a draft, `no_association` for an address on no
    record and for one on the record of someone who owns no home today,
    `several_associations` where the sender's homes are of more than one
    association, `level_off` where `finalize_owner_reply` is at `off` for
    that association, the first of them that holds, and nothing where
    none does;
    fails_when=an email a person replied to or set aside, or one that has
    a draft, of either outcome and whatever became of its proposal, is
    not `gone`; an email of an address on no record, of a person who
    owns no home, or of one who sold their one home, is not
    `no_association`; one of an owner of a home in each of two
    associations is not `several_associations`; one of an owner of one
    home, or of two homes of one association, is anything but nothing
    while the level is not `off`, or anything but `level_off` while it
    is, set for the association or, with no row of the association's own,
    for the company; `off` set for another association alone stands in
    the way; or an email that breaks two of the four is given the later
    of the table: a finished email of an address on no record, an address
    on no record while the level is `off`, or homes of two associations
    while the level is `off` for both;
    no_claim=the fixture's owner of one home, an owner of two homes of
    the first association, an owner of a home in each association, a
    person who sold their home, a person with no home and an address on
    no record. That no model is called and nothing is written for an
    email that is passed over is the runner's own test.
    """
    assert drafting.NO_DRAFT_REASONS == IN_ORDER
    assert (
        drafting.GONE,
        drafting.NO_ASSOCIATION,
        drafting.SEVERAL_ASSOCIATIONS,
        drafting.LEVEL_OFF,
    ) == IN_ORDER
    company = world.company
    manager = world.actors["manager"]
    first, second = company.association_ids
    set_company(company.id)
    lines = {
        "owner of one": company.owner_email,
        "owner of two of one": "two-of-one@owners.example.com",
        "owner in two": "in-two@owners.example.com",
        "sold": "sold@owners.example.com",
        "owns none": "owns-none@owners.example.com",
        "on no record": "nobody-on-record@example.com",
    }
    of_one = a_person(world, "A Made-up Owner of Two", lines["owner of two of one"])
    a_home(world, "201", [of_one])
    a_home(world, "202", [of_one])
    in_two = a_person(world, "A Made-up Owner in Two", lines["owner in two"])
    a_home(world, "203", [in_two])
    a_home(world, "301", [in_two], association_id=second)
    seller = a_person(world, "A Made-up Seller", lines["sold"])
    sold(world, a_home(world, "204", [seller]))
    a_person(world, "A Made-up Person with No Home", lines["owns none"])

    new = {name: receive(manager, line, subject=name) for name, line in lines.items()}
    stands = {
        "owner of one": None,
        "owner of two of one": None,
        "owner in two": "several_associations",
        "sold": "no_association",
        "owns none": "no_association",
        "on no record": "no_association",
    }
    assert {name: _asked(email_id) for name, email_id in new.items()} == stands

    # `gone`: an email that has a handling or a draft, whoever sent it.
    body = quoting_body(first, company.document_id)
    gone: dict[str, UUID] = {}
    gone["replied"] = receive(manager, lines["owner of one"], subject="Replied")
    finalize(
        clients["manager"],
        manager,
        gone["replied"],
        reply_body(company, [part("It is noted.")]),
    )
    set_company(company.id)
    gone["set aside"] = receive(manager, lines["on no record"], subject="Set aside")
    assert set_aside(manager, gone["set aside"]).outcome == "executed"
    gone["drafted"] = receive(manager, lines["owner of one"], subject="Drafted")
    a_draft_that_waits(company.id, gone["drafted"], body)
    gone["needs a person"] = receive(manager, lines["owner in two"], subject="Needs")
    a_draft_that_needs_a_person(company.id, gone["needs a person"], first)
    gone["rejected"] = receive(manager, lines["owner of one"], subject="Rejected")
    reject(manager, a_draft_that_waits(company.id, gone["rejected"], body).its_proposal)
    assert {name: _asked(email_id) for name, email_id in gone.items()} == {
        name: "gone" for name in gone
    }

    # `off` for another association alone stands in nobody's way.
    _level(world, "off", second)
    assert {name: _asked(email_id) for name, email_id in new.items()} == stands
    # `off` for the association of the sender's homes. What comes before
    # it in the table is still what is said.
    _level(world, "off", first)
    assert autonomy_level(first, FINALIZE) == autonomy_level(second, FINALIZE) == "off"
    assert {name: _asked(email_id) for name, email_id in new.items()} == {
        "owner of one": "level_off",
        "owner of two of one": "level_off",
        "owner in two": "several_associations",
        "sold": "no_association",
        "owns none": "no_association",
        "on no record": "no_association",
    }
    assert {name: _asked(email_id) for name, email_id in gone.items()} == {
        name: "gone" for name in gone
    }
    # Back at `suggest`, the runner would take the emails up again.
    _level(world, "suggest", first)
    assert {name: _asked(email_id) for name, email_id in new.items()} == stands
    # With no row of the association's own, the company's is read.
    AutonomySetting.objects.filter(
        command_name=FINALIZE, association_id__isnull=False
    ).delete()
    _level(world, "off", None)
    assert _asked(new["owner of one"]) == "level_off"
    _level(world, "suggest", None)
    assert _asked(new["owner of one"]) is None


@pytest.mark.django_db
def test_code_reads_the_association_and_the_home_from_the_sender(
    world: World,
) -> None:
    """protects=what must hold whatever else, and rule 2 of the piece:
    code says which association and which home an email is about, from
    the sender the one rule gives: the one association of the sender's
    homes, and the sender's one home where the sender owns exactly one;
    fails_when=`association_of` gives an association where the sender's
    homes are of two, or none where they are of one, be they one home or
    two; gives one for an address on no record or for a person who owns
    no home; `home_of` gives a home to an owner of two homes, of one
    association or of two, or none to an owner of exactly one; or the
    home it gives is another than the sender's, without the first day of
    the owner's ownership, which the sheet is read from;
    no_claim=four senders of the fixture's company, asked of the two
    functions with what `sender_of` finds for each address today.
    """
    company = world.company
    first, second = company.association_ids
    set_company(company.id)
    of_one = a_person(world, "A Made-up Owner of Two", "two-of-one@owners.example.com")
    a_home(world, "201", [of_one])
    a_home(world, "202", [of_one])
    in_two = a_person(world, "A Made-up Owner in Two", "in-two@owners.example.com")
    a_home(world, "203", [in_two])
    a_home(world, "301", [in_two], association_id=second)
    a_person(world, "A Made-up Person with No Home", "owns-none@owners.example.com")

    def read(address: str) -> tuple[UUID | None, UUID | None]:
        found = sender_of(address)
        home = drafting.home_of(found)
        return drafting.association_of(found), None if home is None else home.unit_id

    assert read(f"A Made-up Owner <{company.owner_email}>") == (
        first,
        company.unit_ids[0],
    )
    assert read("two-of-one@owners.example.com") == (first, None)
    assert read("in-two@owners.example.com") == (None, None)
    assert read("owns-none@owners.example.com") == (None, None)
    assert read("nobody-on-record@example.com") == (None, None)
    # The home is the sender's own, with the first day of the owner's
    # ownership, which the home's sheet is read from.
    home = drafting.home_of(sender_of(company.owner_email))
    assert home is not None
    assert (home.label, home.association_id) == ("101", first)
    assert home.owned_since is not None


@pytest.mark.django_db
def test_the_function_reads_the_handling_the_draft_and_the_level_and_nothing_else(
    world: World,
) -> None:
    """protects=the spec's words on `why_no_draft`: it reads the email's
    handling and draft, the sender's homes and the level and nothing
    else, so that the email's reading can ask it too; and owner email
    rule 7: no statement of it reads an email's text;
    fails_when=asked for an email of an owner of one home, the function
    sends a statement that reads another table than the handlings', the
    drafts' and the levels', as one that reads the email, a document or
    an account would; sends more than four statements; or writes a row
    or takes a lock;
    no_claim=the statements the function itself sends, with the email
    and its sender read before it is asked: who sent an email is the one
    rule's own reading, and is not counted here.
    """
    company = world.company
    set_company(company.id)
    email_id = receive(world.actors["manager"], company.owner_email)
    email = OwnerEmail.objects.get(pk=email_id)
    found = sender_of(email.from_address)

    with CaptureQueriesContext(connection) as captured:
        assert drafting.why_no_draft(email, found) is None
    sent = [entry["sql"] for entry in captured.captured_queries]

    tables = [sql.split(" FROM ", 1)[1].split()[0].strip('"') for sql in sent]
    assert tables == [
        "owner_email_handling",
        "owner_reply_draft",
        "autonomy_setting",
        "autonomy_setting",
    ]
    for sql in sent:
        assert sql.startswith("SELECT"), sql
        assert "FOR UPDATE" not in sql and '"owner_email"."body"' not in sql, sql

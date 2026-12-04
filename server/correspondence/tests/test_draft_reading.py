"""What an email's reading shows of the Owner reply agent
(docs/specs/m4-2-2-owner-reply-agent.md, "Status, readings, Work and what
the log names"): `draft`, what the agent made of the email, with the
proposal it waits as, read from that proposal's stored payload; and
`agent_drafts`, what stands in the way of a draft today, for an email
whose status is `new` and for no other.

The email is read over HTTP, as the page reads it. No model is asked: a
draft is made through the action layer, as the runner makes one. Every
test is rolled back.
"""

from typing import Any
from uuid import UUID

import pytest

from actions.execute import autonomy_level
from actions.models import AutonomySetting, Proposal
from actions.tests.world import ROLES, World
from audit.api import iso_utc
from conftest import ApiClient, TwoCompanies, executed
from correspondence import api as correspondence_api
from correspondence import drafting
from correspondence.models import OwnerReplyDraft
from correspondence.sheet import FIGURE_TEXTS
from correspondence.tests.commands_support import SHEET_OF_101
from correspondence.tests.drafts_support import (
    FINALIZE,
    QUOTED,
    REASONS,
    a_draft_that_needs_a_person,
    a_draft_that_waits,
    quoting_body,
    reject,
    unusable,
)
from correspondence.tests.readings_support import (
    LIST,
    NOT_FOUND,
    UNAUTHORIZED,
    a_home,
    a_person,
    one_email,
    owner_session,
    staff_session,
    statements,
    writes,
)
from correspondence.tests.support import (
    counts,
    figure,
    finalize,
    part,
    receive,
    reply_body,
    section,
    set_aside,
)
from tenancy.context import set_company

# Texts that each stand in one place of a draft and nowhere else.
ANSWER_MARKER = "ANSWER-MARKER-64be"
POINT_MARKER = "POINT-MARKER-0c5d"
OPEN_MARKER = "OPEN-MARKER-a917"

# The names of a draft, of its proposal and of a part that was left out,
# as the reading sends them, written out from the spec.
DRAFT_NAMES = {
    "outcome",
    "disposition",
    "reason",
    "unusable",
    "left_open",
    "model",
    "drafted_at",
    "association_id",
    "association_name",
    "unit_id",
    "unit_label",
    "sections_sent",
    "documents_recorded_since",
    # For how many answers the agent asked again, and how many then
    # passed (docs/specs/m4-2-3-owner-reply-repair.md).
    "repair_calls",
    "repaired",
    "proposal",
}
PROPOSAL_NAMES = {"id", "status", "unit_id", "parts", "letter_sha256"}


def _two_parts(company: Any) -> dict[str, Any]:
    """The body of a reply of two parts for the fixture's home `101`: one
    that quotes section 1 of the declaration, and one that states a
    figure of the home's account under its own name."""
    return {
        "association_id": str(company.association_ids[0]),
        "unit_id": str(company.unit_ids[0]),
        "parts": [
            part(
                f"{QUOTED} {ANSWER_MARKER}",
                section(company.document_id, "1"),
                point=f"What it is called {POINT_MARKER}",
            ),
            part(
                f"Amount paid ahead: {SHEET_OF_101['paid_ahead']}.",
                figure("paid_ahead", SHEET_OF_101["paid_ahead"]),
                point="What is owed",
            ),
        ],
    }


@pytest.mark.django_db
def test_a_drafted_email_is_read_with_its_draft_and_its_proposal(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the email's reading: a drafted email is read with what
    the agent made of it: the outcome and the disposition, the parts that
    were left out, the open points, the model, the time, the association
    and the home of the draft's row by their names, how many sections
    were sent, and the proposal it waits as, from that proposal's stored
    payload, each section source with its document's title and its
    section's heading, read when asked, and each figure source with the
    text the home's sheet has for its name;
    fails_when=the draft holds another name than its sixteen, or the
    proposal than its five; a value is not the stored row's or the stored
    payload's; a section source has no title or heading, or the stored
    payload holds them; a figure source has no text, or another than
    `FIGURE_TEXTS` gives its name, or the stored payload holds one; the
    status is not `drafted`; `agent_drafts` is not null for an email that
    has a draft; `reply` or `handling` is not null; or the answer is not
    the same for each of the four staff roles;
    no_claim=one draft of two parts for the fixture's home, whose account
    is 15,000 cents ahead, with one part left out and one point left
    open; the letter's digest is the one `reply_draft` gives for the
    database's own day.
    """
    company = world.company
    manager = world.actors["manager"]
    first, home = company.association_ids[0], company.unit_ids[0]
    set_company(company.id)
    email_id = receive(manager, company.owner_email, subject="Two questions")
    body = _two_parts(company)
    made = a_draft_that_waits(
        company.id,
        email_id,
        body,
        unit_id=str(home),
        sections_sent=2,
        unusable=[unusable(3, "stray_digit", "When the meeting is")],
        left_open=[f"A broken light {OPEN_MARKER}"],
        model="made-up-model-1",
        prompt_version="v1",
        input_tokens=1_200,
        output_tokens=340,
    )
    row = made.row
    stored = made.proposal.payload

    shown = one_email(clients["read_only"], email_id)

    assert (shown["status"], shown["reply"], shown["handling"]) == (
        "drafted",
        None,
        None,
    )
    assert shown["agent_drafts"] is None
    draft = shown["draft"]
    assert set(draft) == DRAFT_NAMES
    assert set(draft["proposal"]) == PROPOSAL_NAMES
    assert draft == {
        "outcome": "proposed",
        "disposition": "drafted",
        "reason": None,
        "unusable": [
            {"part": 3, "rule": "stray_digit", "point": "When the meeting is"}
        ],
        "left_open": [f"A broken light {OPEN_MARKER}"],
        "model": "made-up-model-1",
        "drafted_at": iso_utc(row.created_at),
        "association_id": str(first),
        "association_name": "Alder Association 1",
        "unit_id": str(home),
        "unit_label": "101",
        "sections_sent": 2,
        "documents_recorded_since": False,
        "repair_calls": 0,
        "repaired": 0,
        "proposal": {
            "id": str(made.proposal_id),
            "status": "pending",
            "unit_id": str(home),
            "parts": [
                {
                    "point": f"What it is called {POINT_MARKER}",
                    "answer": f"{QUOTED} {ANSWER_MARKER}",
                    "sources": [
                        {
                            "kind": "section",
                            "document_id": str(company.document_id),
                            "section": "1",
                            "title": "Declaration of Alder Association 1",
                            "heading": "Name",
                        }
                    ],
                },
                {
                    "point": "What is owed",
                    "answer": "Amount paid ahead: $150.00.",
                    "sources": [
                        {
                            "kind": "figure",
                            "figure": "paid_ahead",
                            "text": "Amount paid ahead",
                            "value": "$150.00",
                        }
                    ],
                },
            ],
            "letter_sha256": stored["letter_sha256"],
        },
    }
    assert FIGURE_TEXTS["paid_ahead"] == "Amount paid ahead"
    # A title, a heading and a figure's text are read when the email is:
    # the stored payload holds the document's id and the section's
    # number, and the figure's name and the value the agent was sent.
    assert [part["sources"] for part in stored["parts"]] == [
        [{"kind": "section", "document_id": str(company.document_id), "section": "1"}],
        [{"kind": "figure", "figure": "paid_ahead", "value": "$150.00"}],
    ]
    assert stored["email_id"] == str(email_id)
    # The model's name, the version and the tokens of the row: the
    # reading sends the model and neither of the others.
    assert (row.prompt_version, row.input_tokens, row.output_tokens) == (
        "v1",
        1_200,
        340,
    )
    # Every staff role reads the same, the read-only one among them.
    for role in ROLES:
        assert one_email(clients[role], email_id) == shown, role


@pytest.mark.django_db
def test_a_draft_that_cites_sections_alone_proposes_no_home(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the email's reading and the runner's rule of a proposal's
    home: the proposal names the home only where a usable part cites a
    figure, so a draft that cites sections alone reads with no home in
    its proposal, whatever home the draft's row names: the reply's form
    then opens with "No home";
    fails_when=the proposal's `unit_id` is the row's home where the
    stored payload names none; the draft's own `unit_id` and
    `unit_label` are not the row's; or a draft whose row names no home
    reads with one;
    no_claim=two drafts of one part that quotes a section: one whose row
    names the fixture's home, whose sheet was sent, and one whose row
    names none.
    """
    company = world.company
    manager = world.actors["manager"]
    first, home = company.association_ids[0], company.unit_ids[0]
    set_company(company.id)
    body = quoting_body(first, company.document_id)
    with_a_home = receive(manager, company.owner_email, subject="With a sheet sent")
    a_draft_that_waits(company.id, with_a_home, body, unit_id=str(home))
    with_none = receive(manager, company.owner_email, subject="With no sheet sent")
    a_draft_that_waits(company.id, with_none, body)
    client = clients["manager"]

    shown = one_email(client, with_a_home)["draft"]
    assert (shown["unit_id"], shown["unit_label"]) == (str(home), "101")
    assert shown["proposal"]["unit_id"] is None
    bare = one_email(client, with_none)["draft"]
    assert (bare["unit_id"], bare["unit_label"]) == (None, None)
    assert bare["proposal"]["unit_id"] is None
    set_company(company.id)
    assert set(
        Proposal.objects.filter(command_name=FINALIZE).values_list(
            "payload__unit_id", flat=True
        )
    ) == {None}


@pytest.mark.django_db
def test_a_draft_that_needs_a_person_is_read_with_its_reason(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the email's reading: a draft that needs a person is read
    with its disposition, its stored reason, the parts that were left
    out and the open points, and with no proposal;
    fails_when=the email's status is not `needs_person`; the draft's
    reason, disposition, parts left out or open points are not the
    row's; its proposal is not null; a part that was left out holds
    another name than its three; or `agent_drafts` is not null;
    no_claim=two drafts: one whose reply held parts that all broke a
    rule, and one that was never sent since the email's own text holds a
    tag, which names no home and no section.
    """
    company = world.company
    manager = world.actors["manager"]
    first, home = company.association_ids[0], company.unit_ids[0]
    set_company(company.id)
    nothing_usable = receive(manager, company.owner_email, subject="Nothing usable")
    a_draft_that_needs_a_person(
        company.id,
        nothing_usable,
        first,
        disposition="nothing_usable",
        reason=REASONS["nothing_usable"],
        unit_id=str(home),
        sections_sent=3,
        unusable=[
            unusable(1, "false_quotation", f"A point {POINT_MARKER}"),
            unusable(2, "unusable_text"),
        ],
        left_open=[f"An open point {OPEN_MARKER}"],
    )
    not_sent = receive(manager, company.owner_email, subject="Never sent")
    a_draft_that_needs_a_person(
        company.id,
        not_sent,
        first,
        disposition="tag_in_text",
        reason=REASONS["tag_in_text"],
    )
    client = clients["accountant"]

    shown = one_email(client, nothing_usable)
    assert (shown["status"], shown["agent_drafts"]) == ("needs_person", None)
    draft = shown["draft"]
    assert set(draft) == DRAFT_NAMES
    assert {
        name: draft[name]
        for name in DRAFT_NAMES - {"drafted_at", "association_id", "unit_id"}
    } == {
        "outcome": "needs_person",
        "disposition": "nothing_usable",
        "reason": "no answer of the reply could be used",
        "unusable": [
            {"part": 1, "rule": "false_quotation", "point": f"A point {POINT_MARKER}"},
            {"part": 2, "rule": "unusable_text", "point": None},
        ],
        "left_open": [f"An open point {OPEN_MARKER}"],
        "model": "stand-in",
        "association_name": "Alder Association 1",
        "unit_label": "101",
        "sections_sent": 3,
        "documents_recorded_since": False,
        "repair_calls": 0,
        "repaired": 0,
        "proposal": None,
    }
    bare = one_email(client, not_sent)
    assert bare["status"] == "needs_person"
    assert {
        name: bare["draft"][name]
        for name in ("disposition", "reason", "unit_id", "unit_label", "sections_sent")
    } == {
        "disposition": "tag_in_text",
        "reason": "the email holds a line that is never sent",
        "unit_id": None,
        "unit_label": None,
        "sections_sent": 0,
    }
    assert (bare["draft"]["unusable"], bare["draft"]["left_open"]) == ([], [])
    assert bare["draft"]["proposal"] is None


@pytest.mark.django_db
def test_a_decided_proposal_is_read_with_its_state(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the email's reading and the one rule of the status: a
    draft whose proposal a person rejected is read with that proposal,
    `rejected`, and its parts, so that the page can open the form holding
    them, and the email needs a person; one whose proposal a person
    approved is read with it, `approved`, beside the reply, and the email
    is `replied`; and one a person finished while its proposal still
    waits is read with the proposal `pending`, so that the page can offer
    its rejection;
    fails_when=a rejected proposal reads as pending or is not sent, or
    its parts are gone; the email of a rejected proposal reads `drafted`
    or `new`; an approved one does not read `replied` with its reply, or
    its draft is gone once the email is finished; or a proposal that
    waits beside a finished email is not read as `pending`;
    no_claim=three drafts of one part that quotes a section, decided by
    the manager.
    """
    company = world.company
    manager = world.actors["manager"]
    first = company.association_ids[0]
    client = clients["manager"]
    set_company(company.id)
    body = quoting_body(first, company.document_id)

    def drafted(subject: str) -> tuple[UUID, UUID]:
        email_id = receive(manager, company.owner_email, subject=subject)
        made = a_draft_that_waits(company.id, email_id, body)
        assert made.proposal_id is not None
        return email_id, made.proposal_id

    rejected, rejected_proposal = drafted("Rejected")
    approved, approved_proposal = drafted("Approved")
    beside, waiting_proposal = drafted("Finished beside its draft")
    before = one_email(client, rejected)["draft"]["proposal"]
    set_company(company.id)
    reject(manager, rejected_proposal, "A made-up reason")
    approval = executed(
        "approve_proposal", {"proposal_id": str(approved_proposal)}, manager
    )
    assert set_aside(manager, beside).outcome == "executed"

    shown = one_email(client, rejected)
    assert (shown["status"], shown["agent_drafts"]) == ("needs_person", None)
    assert shown["draft"]["outcome"] == "proposed"
    assert shown["draft"]["proposal"] == {**before, "status": "rejected"}
    assert shown["draft"]["proposal"]["parts"][0]["answer"] == QUOTED

    shown = one_email(client, approved)
    assert shown["status"] == "replied"
    assert shown["draft"]["proposal"]["status"] == "approved"
    assert shown["draft"]["proposal"]["id"] == str(approved_proposal)
    assert shown["reply"]["id"] == approval["result"]["reply_id"]
    assert (
        shown["reply"]["letter_sha256"]
        == shown["draft"]["proposal"]["letter_sha256"]
        == approval["result"]["letter_sha256"]
    )
    assert shown["agent_drafts"] is None

    shown = one_email(client, beside)
    assert (shown["status"], shown["reply"]) == ("set_aside", None)
    assert shown["draft"]["proposal"]["status"] == "pending"
    assert shown["draft"]["proposal"]["id"] == str(waiting_proposal)
    assert shown["agent_drafts"] is None


@pytest.mark.django_db
def test_the_reading_says_when_a_document_was_recorded_after_the_draft(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=the email's reading: `documents_recorded_since` says
    whether a document of the draft's association was recorded after the
    draft, as the lender's reading says it, so that the page can ask a
    person to check that the answers still stand;
    fails_when=it holds before any document is recorded after the draft,
    though the association's own documents were recorded before it; it
    holds after a document of another association is recorded; or it
    does not hold after a document of the draft's association is
    recorded, whether or not that document replaces a section;
    no_claim=one draft of the fixture's first association; the documents
    are a set of rules of the second association and one of the first,
    which replaces no section.
    """
    company = world.company
    manager = world.actors["manager"]
    first, second = company.association_ids
    set_company(company.id)
    email_id = receive(manager, company.owner_email)
    a_draft_that_waits(company.id, email_id, quoting_body(first, company.document_id))
    client = clients["read_only"]

    def since() -> bool:
        answer: bool = one_email(client, email_id)["draft"]["documents_recorded_since"]
        set_company(company.id)
        return answer

    def record(association_id: UUID, title: str) -> None:
        executed(
            "record_document",
            {
                "association_id": str(association_id),
                "kind": "rules",
                "title": title,
                "effective_date": "2021-06-01",
                "sections": [
                    {"number": "1", "heading": "Quiet", "body": "A made-up rule."}
                ],
            },
            world.admin,
        )

    assert since() is False
    record(second, "Made-up Rules of Another Association")
    assert since() is False
    record(first, "Made-up Rules of the Draft's Association")
    assert since() is True


@pytest.mark.django_db
def test_what_stands_in_the_way_of_a_draft_is_said_of_a_new_email_alone(
    world: World, clients: dict[str, ApiClient], monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the email's reading and "Which emails it drafts":
    `agent_drafts` is what `why_no_draft` gives for an email whose status
    is `new`: `no_association` for an address on no record and for one
    on the record of someone who owns no home today,
    `several_associations` where the sender's homes are of more than one
    association, `level_off` where `finalize_owner_reply` is switched
    off for the association, and null where the runner would take the
    email up; and it is null for every email that is not new, whatever
    its sender;
    fails_when=a new email of an owner of one home, or of two homes of
    one association, reads anything but null; one of an address on no
    record, or of a person who owns none, anything but `no_association`;
    one of an owner of homes of two associations anything but
    `several_associations`; one whose association has the command at
    `off`, set for the association or for the company, anything but
    `level_off`, or `level_off` where `off` is set for another
    association alone; a sender with no association reads `level_off`
    and not `no_association` while the level is off; a drafted email, one
    that needs a person, a replied one or one set aside reads anything
    but null while the level is off or its sender has no association;
    the reading says `gone`; or the reading does not follow when the
    name it reads for the rule is replaced;
    no_claim=the fixture's owner of one home, an owner of two homes of
    the first association, an owner of a home in each association, a
    person with an address and no home, and an address on no record.
    """
    company = world.company
    manager = world.actors["manager"]
    admin = world.admin
    first, second = company.association_ids
    client = clients["read_only"]
    set_company(company.id)
    lines = {
        "owner of one": company.owner_email,
        "owner of two of one": "two-of-one@owners.example.com",
        "owner in two": "in-two@owners.example.com",
        "owns none": "owns-none@owners.example.com",
        "on no record": "nobody-on-record@example.com",
    }
    of_one = a_person(world, "A Made-up Owner of Two", lines["owner of two of one"])
    a_home(world, "201", [of_one])
    a_home(world, "202", [of_one])
    in_two = a_person(world, "A Made-up Owner in Two", lines["owner in two"])
    a_home(world, "203", [in_two])
    a_home(world, "301", [in_two], association_id=second)
    a_person(world, "A Made-up Person with No Home", lines["owns none"])

    def says(email_id: UUID) -> Any:
        shown = one_email(client, email_id)
        set_company(company.id)
        return shown["agent_drafts"]

    def level(value: str, association_id: UUID | None) -> None:
        payload: dict[str, Any] = {"command_name": FINALIZE, "level": value}
        if association_id is not None:
            payload["association_id"] = str(association_id)
        executed("set_autonomy_level", payload, admin)

    new = {name: receive(manager, line, subject=name) for name, line in lines.items()}
    expected = {
        "owner of one": None,
        "owner of two of one": None,
        "owner in two": "several_associations",
        "owns none": "no_association",
        "on no record": "no_association",
    }
    assert {name: says(email_id) for name, email_id in new.items()} == expected
    standings = {
        name: one_email(client, email_id)["sender"]["standing"]
        for name, email_id in new.items()
    }
    set_company(company.id)
    assert standings == {
        "owner of one": "owner_of_one",
        "owner of two of one": "owner_of_several",
        "owner in two": "owner_of_several",
        "owns none": "owns_no_home",
        "on no record": "unknown",
    }

    # Emails that are not new, of senders the runner would take up and of
    # one it would pass over.
    body = quoting_body(first, company.document_id)
    others: dict[str, UUID] = {}
    others["drafted"] = receive(manager, lines["owner of one"], subject="Drafted")
    a_draft_that_waits(company.id, others["drafted"], body)
    others["needs a person"] = receive(manager, lines["on no record"], subject="Needs")
    a_draft_that_needs_a_person(company.id, others["needs a person"], first)
    others["replied"] = receive(manager, lines["on no record"], subject="Replied")
    finalize(
        clients["manager"],
        manager,
        others["replied"],
        reply_body(company, [part("It is noted.")]),
    )
    set_company(company.id)
    others["set aside"] = receive(manager, lines["owner in two"], subject="Aside")
    assert set_aside(manager, others["set aside"]).outcome == "executed"
    assert {name: says(email_id) for name, email_id in others.items()} == {
        name: None for name in others
    }

    # Switched off for another association alone: nothing moves.
    level("off", second)
    assert {name: says(email_id) for name, email_id in new.items()} == expected
    # Switched off for the association of the sender's homes. A sender
    # with no one association is still said to have none: that is asked
    # first.
    level("off", first)
    off = {
        "owner of one": "level_off",
        "owner of two of one": "level_off",
        "owner in two": "several_associations",
        "owns none": "no_association",
        "on no record": "no_association",
    }
    assert {name: says(email_id) for name, email_id in new.items()} == off
    # And an email that is not new says nothing, whatever the level.
    assert {name: says(email_id) for name, email_id in others.items()} == {
        name: None for name in others
    }
    # Back at `suggest` for the association: the runner would take the
    # emails up again.
    level("suggest", first)
    assert {name: says(email_id) for name, email_id in new.items()} == expected
    # Off for the company, with the association's own row at `suggest`:
    # the association's row is read first, and nothing is switched off
    # for it.
    level("off", None)
    assert autonomy_level(first, FINALIZE) == "suggest"
    assert {name: says(email_id) for name, email_id in new.items()} == expected
    # With no row of the association's own, the company's is read.
    AutonomySetting.objects.filter(
        command_name=FINALIZE, association_id__isnull=False
    ).delete()
    assert autonomy_level(first, FINALIZE) == "off"
    assert {name: says(email_id) for name, email_id in new.items()} == off
    level("suggest", None)
    assert {name: says(email_id) for name, email_id in new.items()} == expected

    # The reading asks the rule by its name when it is asked.
    assert getattr(correspondence_api, "drafting") is drafting  # noqa: B009
    monkeypatch.setattr(drafting, "why_no_draft", lambda email, found: "level_off")
    assert {name: says(email_id) for name, email_id in new.items()} == {
        name: "level_off" for name in new
    }
    assert {name: says(email_id) for name, email_id in others.items()} == {
        name: None for name in others
    }


@pytest.mark.django_db
def test_only_the_companys_staff_read_a_draft_and_the_reading_writes_nothing(
    world: World, clients: dict[str, ApiClient], two_companies: TwoCompanies
) -> None:
    """protects=the fence and portal rule 2 for what the reading gained,
    and work rule 1: a staff member of another company and an owner's
    session read nothing of a draft, and the reading of a drafted email
    reads: it writes no row and no audit entry and takes no lock;
    fails_when=the reading of a drafted email answers company B's staff
    member anything but 404 with the one body, or the fixture's owner,
    signed in to the portal, anything but 401; such an answer holds a
    word of the draft; a request for a drafted email sends a statement
    that changes a row other than the session's or takes a lock; or a
    table of the app, the log or the stored results hold another row
    afterwards;
    no_claim=one drafted email of company A, of the owner whose session
    asks, and one that needs a person; company B's admin.
    """
    company = world.company
    manager = world.actors["manager"]
    first, home = company.association_ids[0], company.unit_ids[0]
    set_company(company.id)
    email_id = receive(manager, company.owner_email, subject="Two questions")
    a_draft_that_waits(
        company.id,
        email_id,
        _two_parts(company),
        unit_id=str(home),
        left_open=[f"An open point {OPEN_MARKER}"],
    )
    for_a_person = receive(manager, company.owner_email, subject="For a person")
    a_draft_that_needs_a_person(
        company.id,
        for_a_person,
        first,
        unusable=[unusable(1, "no_source", f"A point {POINT_MARKER}")],
        disposition="nothing_usable",
        reason=REASONS["nothing_usable"],
    )
    before = counts()
    assert before["owner_reply_draft"] == 2

    as_b = staff_session(two_companies.b)
    owner = owner_session(company)
    for email in (email_id, for_a_person):
        theirs = as_b.get(f"{LIST}/{email}")
        assert (theirs.status_code, theirs.json()) == (404, NOT_FOUND)
        for client in (owner, ApiClient()):
            refused = client.get(f"{LIST}/{email}")
            assert (refused.status_code, refused.json()) == (401, UNAUTHORIZED)
            for marker in (ANSWER_MARKER, POINT_MARKER, OPEN_MARKER, "150.00"):
                assert marker.encode() not in refused.content, marker
    # Company B's list holds nothing of company A's.
    assert as_b.get(LIST, {"status": "drafted"}).json()["items"] == []
    assert as_b.get(LIST, {"status": "needs_person"}).json()["items"] == []

    sent: list[str] = []
    for role in ROLES:
        for email in (email_id, for_a_person):
            sent += statements(clients[role], f"{LIST}/{email}")
    assert writes(sent) == []
    set_company(company.id)
    assert counts() == before
    assert OwnerReplyDraft.objects.count() == 2

"""`manage.py seed_owner_reply_drafts`: the stand-in and the seed
(criterion 18 and "The stand-in" of docs/specs/m4-2-2-owner-reply-agent.md),
with real commands, on the world of seed 1.

The command by itself, as `load_demo` calls it for the list's 77th step,
on a copy that holds the first 76 steps of the demo at the small scale:
the Owner reply agent drafts a reply to the world's own owners' emails
that are not finished, with a stand-in for the model that knows what each
email of the world's file asks and what the world's answer key gives it.
What the whole list does, the step among its 80, is
server/world/tests/test_owner_reply_demo.py's.

A small world has no `assoc-004`, so its file holds sixteen emails where
the full world's holds seventeen: the one question on a fact from an
owner of a home of that association is missing. Of the sixteen the steps
before leave eleven not finished, where the full world leaves twelve; the
step drafts nine of them, seven proposed and two that need a person, and
passes two over, where the full world's numbers are ten, eight, two and
two. Its first run leaves 17 audit entries, one for the agent, seven for
the proposals and nine for the drafts, where the full world's leaves 19.
scripts/check_owner_reply_drafts.sh and scripts/check_prod.sh hold the
full world's counts.

What the stand-in knows of the full world's file is held with no
database, on the files themselves.

One loaded demo serves several copies: what a visitor does and the runs
after it are inside a savepoint that is rolled back. Every test here is
rolled back.
"""

import dataclasses
import json
from collections import Counter
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from django.core.management import call_command, get_commands
from django.db import connection

from actions.models import Agent, Proposal
from agents import papers
from agents.management.commands.seed_owner_reply_drafts import (
    SeedError,
    known_emails,
)
from agents.owner_reply_model import KnownAsk, email_sha256
from agents.tests.close_world import rolled_back
from audit.models import AuditEntry
from conftest import PASSWORD, executed
from correspondence import sender, sheet
from correspondence.commands.finalize_owner_reply import ReplyPartPayload
from correspondence.models import OwnerEmail, OwnerEmailHandling, OwnerReplyDraft
from correspondence.rules import Refusal, reply_draft
from correspondence.status import owner_email_status, owner_emails_with_status
from portal import ownership
from tenancy.context import set_company
from world import demo
from world.generator import write_world
from world.management.commands import load_demo as command
from world.tests.conftest import Written, read_written
from world.tests.loading import Ran, read_id_map, read_world, run
from world.tests.owner_mailing import (
    ADMIN,
    a_reply,
    amend,
    document_ids,
    documents,
    letter_by_hand,
    person,
    prepared,
    sha256,
    table_rows,
    visitors_part,
    written,
)

Json = dict[str, Any]

# The steps a copy holds before this piece's, and the list's length with
# it. Written out here, not taken from the code.
BEFORE = 76
ALL = 80
SEED = "seed_owner_reply_drafts"
AGENT = "Owner reply agent"
STAND_IN = "stand-in"
FINALIZE = "finalize_owner_reply"
LOG = "log_owner_reply_draft"
# The emails of the small world's file, by what the step makes of each on
# a copy nobody has used, written out: the four the world replied to and
# the thanks it set aside are finished; the two questions on a fact of
# `assoc-001` the world left, the two of `assoc-002`, the question on what
# is owed, the question on a payment and the email of the owner of two
# homes are drafted and proposed; the broken light and the complaint need
# a person; and the email of the person who lives in a home and owns none
# and the one of the address on no record are passed over.
FINISHED = ("owner-mail-001", "owner-mail-002", "owner-mail-003", "owner-mail-004")
SET_ASIDE = "owner-mail-014"
FACTS = ("owner-mail-005", "owner-mail-006", "owner-mail-007", "owner-mail-008")
OWED = "owner-mail-009"
PAYMENT = "owner-mail-010"
TWO_HOMES = "owner-mail-011"
PROPOSED = (*FACTS, OWED, PAYMENT, TWO_HOMES)
NEED_A_PERSON = ("owner-mail-012", "owner-mail-013")
PASSED_OVER = ("owner-mail-015", "owner-mail-016")
# What the step leaves on a copy that holds the first 76 steps, an audit
# entry for each of its calls: the agent is made, seven replies are
# proposed, which are calls that were not carried out and stand under
# their command and their outcome, and nine drafts are recorded.
BY_COMMAND = {
    "create_agent": 1,
    f"{FINALIZE} proposed": 7,
    LOG: 9,
}
SEEDED = 1 + 7 + 9
# The points and the words the stand-in writes.
FACT_POINT = "A question on the documents"
OWED_POINT = "What is owed"
OWED_OPEN = "What is owed on the account"
PAYMENT_POINT = "Whether a payment arrived"
NO_ANSWER = "the reply held no answer"


@pytest.fixture
def small_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    """The demo's own steps, with the small scale in the first: step 1 then
    generates the world of seed 1 at the small scale. The staff password is
    set as the loader reads it."""
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    first = demo.DEMO_STEPS[0]
    assert first.command == "generate_world"
    assert first.arguments == ("--seed", "1", "--scale", "full", "--out", demo.FOLDER)
    small = dataclasses.replace(
        first, arguments=("--seed", "1", "--scale", "small", "--out", demo.FOLDER)
    )
    monkeypatch.setattr(command, "DEMO_STEPS", (small, *demo.DEMO_STEPS[1:]))


@dataclasses.dataclass(frozen=True)
class Copy:
    """A copy that holds the first 76 steps of the demo, with the ids its
    loads gave their rows. The company is set."""

    folder: Path
    world: Json
    ids: Json
    company_id: UUID

    def email(self, key: str) -> OwnerEmail:
        """The email taken in under a key of the world's file."""
        return OwnerEmail.objects.get(source_key=key)

    def draft(self, key: str) -> OwnerReplyDraft:
        """The draft of the email of a key, with its proposal."""
        return OwnerReplyDraft.objects.select_related("proposal").get(
            email__source_key=key
        )

    def status(self, key: str) -> str:
        """The status of the email of a key, by the one rule."""
        (found,) = [
            status
            for status in ("new", "drafted", "needs_person", "replied", "set_aside")
            if OwnerEmail.objects.filter(
                owner_emails_with_status(status), source_key=key
            ).exists()
        ]
        return found


def hosted_copy(folder: Path) -> Copy:
    """A copy that holds the first 76 steps of the demo and nothing more:
    no agent of this piece's, no draft and no proposal of a reply. The
    company is left set."""
    ran = run("load_demo", folder, "--steps", str(BEFORE))
    assert ran.exit_code == 0, ran.output
    assert ran.output.splitlines()[-1].startswith(
        f"load_demo: the first {BEFORE} of {ALL} steps ran; "
    )
    world, ids = read_world(folder), read_id_map(folder)
    assert (world["seed"], world["scale"]) == (1, "small")
    company_id = UUID(ids["company"])
    set_company(company_id)
    assert not Agent.objects.filter(name=AGENT).exists()
    assert not OwnerReplyDraft.objects.exists()
    assert not Proposal.objects.filter(command_name=FINALIZE).exists()
    return Copy(folder=folder, world=world, ids=ids, company_id=company_id)


def seed(copy: Copy) -> Ran:
    """The command by itself, as `load_demo` calls it. The company is set
    again afterwards."""
    ran = run(SEED, copy.folder)
    set_company(copy.company_id)
    return ran


def entries_by_command(company_id: UUID) -> Counter[str]:
    """How many audit entries the company holds of each command that was
    carried out, and of each that was not, under `<command> <outcome>`."""
    set_company(company_id)
    return Counter(
        name if outcome == "executed" else f"{name} {outcome}"
        for name, outcome in AuditEntry.objects.values_list("command_name", "outcome")
    )


def draft_rows() -> list[tuple[Any, ...]]:
    """Every row of `owner_reply_draft` that the company that is set
    holds, by id."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM owner_reply_draft ORDER BY id")
        return list(cursor.fetchall())


def proposals() -> list[tuple[Any, ...]]:
    """Every proposal of a reply of the company that is set: its id, its
    status and what it holds, by id."""
    return list(
        Proposal.objects.filter(command_name=FINALIZE)
        .order_by("id")
        .values_list("id", "status", "payload", "proposed_by_agent_id")
    )


def line_of(lines: list[Json], key: str) -> Json:
    (found,) = [line for line in lines if line.get("key") == key]
    return found


def facts_of(folder: Path, association: str) -> Json:
    """The association's facts in the answer key beside the world."""
    (found,) = [
        json.loads(line)
        for line in (folder / "document-facts.jsonl").read_bytes().splitlines()
        if json.loads(line)["association"] == association
    ]
    facts: Json = found["facts"]
    return facts


def association_of_sender(copy: Copy, line: Json) -> str:
    """The one association of the homes the line's sender owns, by
    world.json."""
    of_unit: dict[str, str] = {
        unit["key"]: unit["association"] for unit in copy.world["units"]
    }
    (association,) = {of_unit[home] for home in line["homes"]}
    return association


def sections_in_force(association_id: str) -> int:
    """How many sections in force the documents of an association hold,
    as the documents piece reads them."""
    return sum(
        1
        for document in papers.documents_of(UUID(association_id))
        for section in document.sections
        if not section.is_replaced
    )


def quoted_sentence(answer: str, kind: str) -> str:
    """The one quotation of a stand-in's answer on a fact, which is the
    whole answer after its opening words."""
    opening = f'In the {kind.replace("_", " ")}: "'
    assert answer.startswith(opening) and answer.endswith('"'), answer
    quoted = answer[len(opening) : -1]
    assert '"' not in quoted
    return quoted


def is_a_whole_sentence(quoted: str, body: str) -> bool:
    """Whether a text is one whole sentence of a body: it stands there,
    begins at the body's start, after a full stop and a space or after a
    colon and a space, ends in a full stop that the body's end or a space
    follows, and holds no end of a sentence inside. Written out here apart
    from the checks' own rule."""
    at = body.find(quoted)
    if at < 0 or not quoted.endswith(".") or ". " in quoted:
        return False
    before, after = body[:at], body[at + len(quoted) :]
    begins = before == "" or before.endswith((". ", ": "))
    ends = after == "" or after.startswith(" ")
    return begins and ends


def held_to_the_key(copy: Copy, lines: list[Json], key: str) -> None:
    """The draft of a question on a fact is the world's key's: one part,
    whose answer quotes one whole sentence of the section the answer key
    names first for that fact, the sentence that holds the fact's clause,
    with that section as its one source; and the proposal's letter is the
    letter written out by hand from them."""
    line = line_of(lines, key)
    association = association_of_sender(copy, line)
    (fact,) = [ask["fact"] for ask in line["asks"] if "fact" in ask]
    source = facts_of(copy.folder, association)[fact]["sources"][0]
    document = documents(copy.folder)[source["document"]]
    (section,) = [
        one for one in document["sections"] if one["number"] == source["section"]
    ]
    draft = copy.draft(key)
    assert draft.proposal is not None
    payload = draft.proposal.payload
    (part,) = payload["parts"]
    assert part["point"] == FACT_POINT
    quoted = quoted_sentence(part["answer"], document["kind"])
    assert source["text"] in quoted
    assert is_a_whole_sentence(quoted, section["body"]), (quoted, section["body"])
    assert part["sources"] == [
        {
            "kind": "section",
            "document_id": document_ids(copy.folder)[source["document"]],
            "section": source["section"],
        }
    ]
    by_hand = letter_by_hand(
        copy.folder,
        [
            {
                "answer": part["answer"],
                "sources": [
                    {"document": source["document"], "section": source["section"]}
                ],
            }
        ],
    )
    assert payload["letter_sha256"] == sha256(by_hand)
    # A proposal that cites sections alone names no home, and its
    # association is the one of the sender's homes.
    assert payload["unit_id"] is None
    assert payload["association_id"] == copy.ids["associations"][association]
    assert payload["email_id"] == str(copy.email(key).id)


def the_one_home(copy: Copy, key: str) -> sender.SenderHome:
    """The one home the sender of the email of a key owns today."""
    (home,) = sender.sender_of(copy.email(key).from_address).homes
    return home


def figures_of(home: sender.SenderHome) -> dict[str, sheet.Figure]:
    """The six figures of a home today, by the first piece's own sheet."""
    figures = sheet.home_sheet(
        home.unit_id, home.owned_since, ownership.database_date()
    )
    assert figures is not None
    return {figure.name: figure for figure in figures}


def letter_digest(copy: Copy, key: str, payload: Json) -> str:
    """The digest of the letter the command would make of a proposal's
    parts today, by the one function that stops a reply."""
    drafted = reply_draft(
        copy.email(key),
        UUID(payload["association_id"]),
        None if payload["unit_id"] is None else UUID(payload["unit_id"]),
        [ReplyPartPayload.model_validate(part) for part in payload["parts"]],
    )
    assert not isinstance(drafted, Refusal), drafted
    return drafted.letter_sha256


def payload_of(draft: OwnerReplyDraft) -> Json:
    """The stored payload of the proposal a draft waits as."""
    assert draft.proposal is not None
    payload: Json = draft.proposal.payload
    return payload


def status_of_proposal(draft: OwnerReplyDraft) -> str:
    """The status of the proposal a draft names."""
    assert draft.proposal is not None
    status: str = draft.proposal.status
    return status


@pytest.mark.django_db
def test_the_seed_drafts_the_worlds_emails_and_leaves_them_to_a_person(
    tmp_path: Path, small_demo: None
) -> None:
    """protects=criterion 18 and what must hold whatever else: on the
    world loaded as the demo loads it, the seed leaves its drafts, each
    held to the world's key; the agent proposes and no more; code, and
    never a model or an email's text, says which association and which
    home an email is about; a figure is sent only for the one home of an
    owner of exactly one; run again the seed executes nothing; and it
    ends well on a copy a visitor has used;
    fails_when=on a copy that holds the first 76 steps the seed exits
    other than 0; leaves other audit entries than 17, the agent's, seven
    replies that end `proposed` and nine drafts recorded as the system
    actor; drafts an email the world replied to or set aside, the email of
    the person who lives in a home and owns none or the one of the address
    on no record; a question on a fact is not proposed with one part whose
    answer is `In the {kind}: "{sentence}"`, the one whole sentence of the
    answer key's first section for that fact that holds its clause, with
    that section as its one source and no home; the question on what is
    owed is not proposed with `Amount owed: {value}.`, the home sheet's
    own value, that figure as its source and the sender's home; the
    question on a payment not with its two figures; the email of the owner
    of two homes not with its fact answered, what is owed left open and no
    home on the proposal or on the draft; the broken light or the
    complaint is anything but `needs_person` with `nothing_to_cite`; a
    proposal is not pending and by the agent `Owner reply agent`, or its
    digest is not the letter's; a draft is not by the stand-in with no
    tokens; a reply or a handling is of the step; the command does not
    print what it drafted, passed over and gained; a second run gains an
    entry or changes a row; a run after a visitor replied to a drafted
    email, or rejected a proposal, gains an entry, drafts that email
    again or changes a row; or, where a visitor recorded an amendment
    that replaced the section a question's clause stood in before the
    step first ran, the seed exits other than 0, answers that question,
    or does not leave it open for a person with the email needing one;
    no_claim=seed 1 at the small scale, in one process: sixteen emails
    and nine drafts where the full world has seventeen and ten, which
    scripts/check_owner_reply_drafts.sh and scripts/check_prod.sh hold;
    the stand-in is no model, and what a model makes of an email is the
    eval's; the figures' values are held to the first piece's own sheet
    and the figures' letters to the one function that stops a reply,
    each read when the test asks; the visitor is the world's admin, and
    the commands are called as the page calls them, not through a
    browser; each visit is undone before the next.
    """
    folder = tmp_path / "world"
    copy = hosted_copy(folder)
    company_id = copy.company_id
    lines = written(folder)
    emails = [line for line in lines if line["type"] == "email"]
    assert [line["key"] for line in emails] == [
        f"owner-mail-{number:03d}" for number in range(1, 17)
    ]
    before = entries_by_command(company_id)
    three_tables = table_rows()

    # What the file's own lines say of each email, held to the lists
    # written out above: who has a home, and what each asks.
    with_a_home = [line["key"] for line in emails if line["sender"] and line["homes"]]
    assert [key for key in with_a_home if key not in (*FINISHED, SET_ASIDE)] == [
        *PROPOSED,
        *NEED_A_PERSON,
    ]
    assert [line["key"] for line in emails if not line["homes"]] == list(PASSED_OVER)
    for key in FACTS:
        assert [list(ask) for ask in line_of(lines, key)["asks"]] == [["fact"]]
    assert line_of(lines, OWED)["asks"] == [{"figure": "owed"}]
    assert line_of(lines, PAYMENT)["asks"] == [{"figure": "latest_payment"}]
    assert [list(ask) for ask in line_of(lines, TWO_HOMES)["asks"]] == [
        ["fact"],
        ["figure"],
    ]
    assert len(line_of(lines, TWO_HOMES)["homes"]) >= 2
    for key in NEED_A_PERSON:
        assert line_of(lines, key)["asks"] == [{"nothing": True}]

    # 1. A copy where a visitor recorded an amendment before the step
    # first ran: the section the first question the world left cites is
    # replaced. The seed ends well, leaves that question open, and the
    # email, which rests on nothing else, needs a person.
    def source_of(key: str) -> tuple[str, str]:
        """The document and the section the answer key names first for
        the fact an email of `assoc-001` asks."""
        (fact,) = [ask["fact"] for ask in line_of(lines, key)["asks"] if "fact" in ask]
        first = facts_of(folder, "assoc-001")[fact]["sources"][0]
        return first["document"], first["section"]

    cited = source_of(FACTS[0])
    # The questions of `assoc-001` that rest on that section: the first,
    # and any other whose fact stands in the same section.
    of_the_first = (FACTS[0], FACTS[1], TWO_HOMES)
    resting = [key for key in of_the_first if source_of(key) == cited]
    assert resting[0] == FACTS[0]
    with rolled_back(company_id):
        amend(folder, copy.ids, *cited)
        amended = entries_by_command(company_id)
        ran = seed(copy)
        assert ran.exit_code == 0, ran.output
        assert entries_by_command(company_id) - amended == Counter(
            {"create_agent": 1, f"{FINALIZE} proposed": 7 - len(resting), LOG: 9}
        )
        left = copy.draft(FACTS[0])
        assert (left.outcome, left.disposition, left.reason) == (
            "needs_person",
            "nothing_to_cite",
            NO_ANSWER,
        )
        assert (left.proposal_id, left.unusable, left.left_open) == (
            None,
            [],
            [FACT_POINT],
        )
        assert copy.status(FACTS[0]) == "needs_person"
        # Every email that does not rest on that section is drafted as on
        # a copy nobody has used.
        assert Counter(
            OwnerReplyDraft.objects.values_list("outcome", flat=True)
        ) == Counter({"proposed": 7 - len(resting), "needs_person": 2 + len(resting)})
    assert not OwnerReplyDraft.objects.exists()
    assert not Agent.objects.filter(name=AGENT).exists()

    # 2. The step on a copy nobody has used.
    ran = seed(copy)
    assert ran.exit_code == 0, ran.output
    assert sum(BY_COMMAND.values()) == SEEDED == 17
    assert entries_by_command(company_id) - before == Counter(BY_COMMAND)
    said = ran.output.splitlines()
    assert said[-1] == (
        "the company gained 17 audit entries, one for each call of this run"
    )
    assert said[-2] == (
        "16 emails of owner-emails.jsonl, 16 of them in the database: 16 emails: "
        "7 drafted, 2 need a person (nothing_to_cite 2), 7 passed over (gone 5, "
        "no_association 2), 0 left with no draft, 0 with nothing kept, 0 skipped"
    )
    # One line for each email of the file, in the file's order, each
    # under its key.
    assert [line.split(": ")[0] for line in said[:-2]] == [
        line["key"] for line in emails
    ]
    for key in (*FINISHED, SET_ASIDE):
        (line,) = [line for line in said if line.startswith(f"{key}: ")]
        assert line.endswith("passed over: it is finished or has a draft already")
    for key in PASSED_OVER:
        (line,) = [line for line in said if line.startswith(f"{key}: ")]
        assert "passed over: its sender's address is on no record" in line

    # The agent, and what it was allowed: every reply was proposed by it
    # and none was carried out; every draft was recorded by the system.
    agent = Agent.objects.get(name=AGENT)
    assert set(
        AuditEntry.objects.filter(
            command_name=FINALIZE, actor_type="agent"
        ).values_list("actor_id", "outcome")
    ) == {(agent.id, "proposed")}
    assert set(
        AuditEntry.objects.filter(command_name=LOG).values_list(
            "actor_type", "actor_id", "outcome"
        )
    ) == {("system", None, "executed")}
    # Nothing of the three tables of the first piece moved: no reply and
    # no handling is of the step.
    assert table_rows() == three_tables

    # The rows: nine drafts, seven proposed and two that need a person,
    # each by the stand-in, with no tokens.
    drafts = {
        draft.email.source_key: draft
        for draft in OwnerReplyDraft.objects.select_related("email", "proposal")
    }
    assert sorted(drafts) == sorted((*PROPOSED, *NEED_A_PERSON))
    for draft in drafts.values():
        assert (draft.model, draft.prompt_version) == (STAND_IN, STAND_IN)
        assert (
            draft.input_tokens,
            draft.output_tokens,
            draft.cache_read_tokens,
            draft.cache_write_tokens,
        ) == (0, 0, 0, 0)
        assert draft.agent_id == agent.id and draft.unusable == []
    for key in PROPOSED:
        draft = drafts[key]
        assert (draft.outcome, draft.disposition, draft.reason) == (
            "proposed",
            "drafted",
            None,
        )
        assert draft.proposal is not None
        assert (
            draft.proposal.status,
            draft.proposal.command_name,
            draft.proposal.proposed_by_agent_id,
        ) == ("pending", FINALIZE, agent.id)
        assert copy.status(key) == "drafted"
        association = association_of_sender(copy, line_of(lines, key))
        association_id = copy.ids["associations"][association]
        assert str(draft.association_id) == association_id
        assert draft.sections_sent == sections_in_force(association_id) > 0
    for key in NEED_A_PERSON:
        draft = drafts[key]
        assert (draft.outcome, draft.disposition, draft.reason) == (
            "needs_person",
            "nothing_to_cite",
            NO_ANSWER,
        )
        assert (draft.proposal_id, draft.left_open) == (None, [])
        assert copy.status(key) == "needs_person"
    for key in PASSED_OVER:
        assert copy.status(key) == "new"

    # The questions on a fact, each held to the world's key. Its sender
    # owns exactly one home, whose sheet was sent where its association
    # has books, and the proposal names no home.
    for key in FACTS:
        held_to_the_key(copy, lines, key)
        assert drafts[key].left_open == []
        home = the_one_home(copy, key)
        assert drafts[key].unit_id == home.unit_id

    # What is owed: the figure of the sender's one home, stated under its
    # own name, with that figure as the source and that home.
    home = the_one_home(copy, OWED)
    owed = figures_of(home)["owed"]
    payload = payload_of(drafts[OWED])
    assert owed.text == "Amount owed" and owed.value.startswith("$")
    assert payload["parts"] == [
        {
            "point": OWED_POINT,
            "answer": f"Amount owed: {owed.value}.",
            "sources": [{"kind": "figure", "figure": "owed", "value": owed.value}],
        }
    ]
    assert payload["unit_id"] == str(home.unit_id) == str(drafts[OWED].unit_id)
    assert payload["letter_sha256"] == letter_digest(copy, OWED, payload)
    assert drafts[OWED].left_open == []

    # Whether a payment arrived: the latest payment and its day.
    home = the_one_home(copy, PAYMENT)
    figures = figures_of(home)
    paid, day = figures["latest_payment"], figures["latest_payment_day"]
    payload = payload_of(drafts[PAYMENT])
    assert (paid.text, day.text) == (
        "Latest payment received",
        "Day of the latest payment",
    )
    assert payload["parts"] == [
        {
            "point": PAYMENT_POINT,
            "answer": f"{paid.text}: {paid.value}. {day.text}: {day.value}.",
            "sources": [
                {"kind": "figure", "figure": "latest_payment", "value": paid.value},
                {
                    "kind": "figure",
                    "figure": "latest_payment_day",
                    "value": day.value,
                },
            ],
        }
    ]
    assert payload["unit_id"] == str(home.unit_id) == str(drafts[PAYMENT].unit_id)
    assert payload["letter_sha256"] == letter_digest(copy, PAYMENT, payload)

    # The owner of two homes: the fact is answered from the documents,
    # what is owed is left open, and no home is on the proposal or on the
    # draft, since no sheet was sent.
    held_to_the_key(copy, lines, TWO_HOMES)
    assert drafts[TWO_HOMES].unit_id is None
    assert drafts[TWO_HOMES].left_open == [OWED_OPEN]
    assert len(sender.sender_of(copy.email(TWO_HOMES).from_address).homes) >= 2

    as_drafted, as_proposed = draft_rows(), proposals()
    entries = entries_by_command(company_id)
    assert (len(as_drafted), len(as_proposed)) == (9, 7)

    def executes_nothing() -> list[str]:
        """The seed once more, on the copy as it stands: it ends well,
        gains no audit entry and changes no draft and no proposal.
        Returns what it printed."""
        audits, rows, waiting = (
            entries_by_command(company_id),
            draft_rows(),
            proposals(),
        )
        again = seed(copy)
        assert again.exit_code == 0, again.output
        assert entries_by_command(company_id) == audits
        assert draft_rows() == rows and proposals() == waiting
        lines_said = again.output.splitlines()
        assert lines_said[-1] == (
            "the company gained 0 audit entries, one for each call of this run"
        )
        return lines_said

    # 3. Run again it executes nothing: every email of the file is passed
    # over, the nine with a draft among them.
    again = executes_nothing()
    assert again[-2].endswith(
        "16 emails: 0 drafted, 0 need a person, 16 passed over (gone 14, "
        "no_association 2), 0 left with no draft, 0 with nothing kept, 0 skipped"
    )
    assert draft_rows() == as_drafted and proposals() == as_proposed

    # 4. A visitor replied to a drafted email by hand. The seed ends
    # well and drafts nothing for it: the email is finished, its draft
    # stands as it was, and its proposal still waits beside it.
    with rolled_back(company_id):
        email_id = copy.email(FACTS[0]).id
        a_reply(
            folder, copy.ids, str(email_id), [visitors_part("assoc-001:bylaws", "2.1")]
        )
        assert copy.status(FACTS[0]) == "replied"
        executes_nothing()
        (handling,) = OwnerEmailHandling.objects.filter(email_id=email_id)
        assert handling.kind == "replied"
        assert status_of_proposal(copy.draft(FACTS[0])) == "pending"
    assert copy.status(FACTS[0]) == "drafted"

    # 5. A visitor rejected a proposal. The seed ends well and drafts
    # nothing in its place: an email is drafted once, and the email now
    # needs a person.
    with rolled_back(company_id):
        proposal_id = drafts[FACTS[1]].proposal_id
        executed(
            "reject_proposal",
            {"proposal_id": str(proposal_id), "reason": "not used"},
            person(copy.ids, ADMIN),
        )
        assert copy.status(FACTS[1]) == "needs_person"
        executes_nothing()
        assert status_of_proposal(copy.draft(FACTS[1])) == "rejected"
        assert OwnerReplyDraft.objects.count() == 9
        assert owner_email_status(None, "proposed", "rejected") == "needs_person"

    # Nothing of the visits is left.
    assert draft_rows() == as_drafted and proposals() == as_proposed
    assert entries_by_command(company_id) == entries
    assert get_commands()[SEED] == "agents"


@pytest.fixture
def small_world(tmp_path_factory: pytest.TempPathFactory) -> Written:
    """Seed 1 at the small scale, written by the generator."""
    folder = tmp_path_factory.mktemp("owner-reply-seed-small")
    write_world(folder, 1, "small")
    return read_written(folder)


@pytest.mark.django_db
def test_an_email_a_person_took_in_under_a_key_of_the_worlds_is_drafted_by_nobody(
    tmp_path: Path, small_world: Written, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the stand-in drafts through the seed alone and knows the
    world's own emails alone: a draft is for good, so an email a person
    took in under a source key of the world's, which the stand-in would
    answer with no part, gets no draft (owner email rule 16; "The
    stand-in");
    fails_when=on a copy where a visitor took an email in under
    `owner-mail-005` from the address of an owner of one home before the
    world's emails were loaded, the seed exits other than 0, hands that
    email to the runner, records a draft or a proposal for it, or does not
    say that the key holds no email of the world's own; or another email
    of the file with a home is left without a draft;
    no_claim=seed 1 at the small scale with the world and its documents
    loaded and no books: the questions on the account are then left open,
    which this test does not hold. The visitor is the world's admin.
    """
    monkeypatch.setenv("HA_STAFF_PASSWORD", PASSWORD)
    folder = prepared(tmp_path, small_world)
    ids = read_id_map(folder)
    company_id = UUID(ids["company"])
    lines = written(folder)
    theirs = line_of(lines, FACTS[0])
    # A visitor adds an email under the world's key, from the address of
    # the owner the world's own line names: code places it in one
    # association.
    taken = executed(
        "receive_owner_email",
        {
            "source_key": FACTS[0],
            "received_date": "2025-03-17",
            "from_address": theirs["from_address"],
            "subject": "A made-up question",
            "body": "Is the pool open in May?\n\nA visitor",
        },
        person(ids, ADMIN),
    )
    set_company(company_id)
    loaded = run("load_owner_emails", folder)
    assert loaded.exit_code == 0, loaded.output
    set_company(company_id)
    (email,) = OwnerEmail.objects.filter(source_key=FACTS[0])
    assert (str(email.id), email.received_by_type) == (taken["email_id"], "staff")
    assert sender.sender_of(email.from_address).standing == "owner_of_one"

    ran = run(SEED, folder)
    set_company(company_id)
    assert ran.exit_code == 0, ran.output
    said = ran.output.splitlines()
    assert said[0] == (
        f"{FACTS[0]}: not in the database as the world's own email: no reply is drafted"
    )
    assert "16 emails of owner-emails.jsonl, 15 of them in the database: " in said[-2]
    assert not OwnerReplyDraft.objects.filter(email_id=email.id).exists()
    assert not Proposal.objects.filter(
        command_name=FINALIZE, payload__email_id=str(email.id)
    ).exists()
    assert not [line for line in said[1:] if line.startswith(f"{FACTS[0]}: ")]
    # The other emails of the file with a home that nothing finished are
    # drafted.
    drafted = set(OwnerReplyDraft.objects.values_list("email__source_key", flat=True))
    assert drafted == {*PROPOSED[1:], *NEED_A_PERSON}


@pytest.fixture(scope="module")
def full_files(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The world of seed 1 at the full scale with its documents, their
    answer key and its owners' emails, written by the commands that write
    them, which read no database."""
    folder = tmp_path_factory.mktemp("owner-reply-seed-full")
    call_command(
        "generate_world", "--seed", "1", "--scale", "full", "--out", str(folder)
    )
    call_command("build_documents", "--dir", str(folder))
    call_command("build_owner_emails", "--dir", str(folder))
    return folder


def read_lines(path: Path) -> list[Json]:
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def test_the_stand_in_knows_fifteen_of_the_seventeen_emails_by_the_answer_key(
    full_files: Path,
) -> None:
    """protects=criterion 18 and "The stand-in": `known_emails` builds
    what the stand-in knows from the world's four files and from nothing
    else: the emails of the file whose line names a sender with a home,
    each under the SHA-256 of its subject, a line feed and its body, each
    ask with what the world's key gives it;
    fails_when=for seed 1 at the full scale the file holds other than
    seventeen emails or other than fifteen are known; one of the two
    whose line names no sender with a home is known; an email is known
    under another key than that digest; a fact's ask does not hold the
    title of the document, the section's number and the clause of the
    first source the answer key gives that fact in the association of the
    sender's homes, or holds another source of a fact that has several;
    the clause does not stand in that section's body;
    what is owed, a payment or an email that asks nothing is known as
    anything else; an ask is missing or out of its line's order; or files
    that are not of one world are taken;
    no_claim=the files alone, with no database: what the seed then does
    with them is the test above. Seed 1 at the full scale, whose files
    are the pinned ones.
    """
    world = json.loads((full_files / "world.json").read_bytes())
    lines = read_lines(full_files / "owner-emails.jsonl")
    documents_lines = read_lines(full_files / "documents.jsonl")
    facts = read_lines(full_files / "document-facts.jsonl")
    known = known_emails(lines, world, documents_lines, facts)

    emails = [line for line in lines if line["type"] == "email"]
    assert len(emails) == 17
    with_a_home = [line for line in emails if line["sender"] and line["homes"]]
    without = [line for line in emails if line not in with_a_home]
    assert (len(with_a_home), len(without)) == (15, 2)
    assert [line["key"] for line in without] == ["owner-mail-016", "owner-mail-017"]
    assert len(known) == 15
    assert sorted(known) == sorted(
        email_sha256(line["subject"], line["body"]) for line in with_a_home
    )
    for line in without:
        assert email_sha256(line["subject"], line["body"]) not in known

    of_unit = {unit["key"]: unit["association"] for unit in world["units"]}
    by_key = {document["key"]: document for document in documents_lines}
    facts_by = {line["association"]: line["facts"] for line in facts}
    asked_facts = 0
    for line in with_a_home:
        (association,) = {of_unit[home] for home in line["homes"]}
        expected = []
        for ask in line["asks"]:
            if "fact" in ask:
                source = facts_by[association][ask["fact"]]["sources"][0]
                document = by_key[source["document"]]
                (section,) = [
                    one
                    for one in document["sections"]
                    if one["number"] == source["section"]
                ]
                assert source["text"] in section["body"]
                expected.append(
                    KnownAsk(
                        "fact", document["title"], source["section"], source["text"]
                    )
                )
                asked_facts += 1
            elif ask == {"figure": "owed"}:
                expected.append(KnownAsk("owed"))
            elif ask == {"figure": "latest_payment"}:
                expected.append(KnownAsk("latest_payment"))
            else:
                assert ask == {"nothing": True}
                expected.append(KnownAsk("nothing"))
        assert known[email_sha256(line["subject"], line["body"])] == tuple(expected)
    # Nine questions on a fact from an owner of one home, and the one of
    # the owner of two homes.
    assert asked_facts == 10
    assert Counter(ask.about for asks in known.values() for ask in asks) == Counter(
        {"fact": 10, "owed": 2, "latest_payment": 1, "nothing": 3}
    )

    # The first source and no other: an answer key in which every fact
    # holds a second source after its own tells the stand-in the same.
    with_a_second = [
        {
            **line,
            "facts": {
                name: {
                    **fact,
                    "sources": [
                        *fact["sources"],
                        *(
                            {**first, "section": "99.9", "text": "a second source"}
                            for first in fact["sources"][:1]
                        ),
                    ],
                }
                for name, fact in line["facts"].items()
            },
        }
        for line in facts
    ]
    assert any(
        len(fact["sources"]) > 1
        for line in with_a_second
        for fact in line["facts"].values()
    )
    assert known_emails(lines, world, documents_lines, with_a_second) == known

    # Files that are not of one world are refused, and say what is
    # missing: the answer key of another association alone.
    others = [line for line in facts if line["association"] != "assoc-001"]
    with pytest.raises(SeedError) as refused:
        known_emails(lines, world, documents_lines, others)
    assert "assoc-001" in refused.value.reason


def test_the_seed_exits_1_where_a_file_of_the_world_is_missing(
    full_files: Path, tmp_path: Path
) -> None:
    """protects="What `make check` and the demo run": a release whose
    folder does not hold the world's files fails at this step and names
    the file, and does not end well with nothing drafted;
    fails_when=the seed exits other than 1, or does not name the file and
    the command that writes it, on a folder that holds no id-map.json, or
    that holds one and lacks owner-emails.jsonl, documents.jsonl or
    document-facts.jsonl; it reads the database before it has read the
    files; or it exits other than 1 on files that are not of one world;
    no_claim=the folder alone: the test may read no database, and the
    company the made-up id-map names is in none. A run that stops before
    its end is the runner's to raise and is not shown here.
    """
    # The files as the commands wrote them hold no id-map.json: nothing
    # was loaded.
    ran = run(SEED, full_files)
    assert ran.exit_code == 1
    assert ran.output == f"{full_files} holds no id-map.json; run load_world first"

    names = ("world.json", "owner-emails.jsonl", "documents.jsonl")
    facts_file = "document-facts.jsonl"
    made_by = {
        "owner-emails.jsonl": "build_owner_emails",
        "documents.jsonl": "build_documents",
        facts_file: "build_documents",
    }
    for missing, command_name in made_by.items():
        folder = tmp_path / missing.removesuffix(".jsonl")
        folder.mkdir()
        (folder / "id-map.json").write_text(
            json.dumps({"company": "00000000-0000-4000-8000-000000000001"}),
            encoding="ascii",
        )
        for name in (*names, facts_file):
            if name != missing:
                (folder / name).write_bytes((full_files / name).read_bytes())
        ran = run(SEED, folder)
        assert ran.exit_code == 1, missing
        assert ran.output == (
            f"{folder / missing} does not exist; run {command_name} first"
        )

    # Files that are not of one world: the answer key of another
    # association alone.
    folder = tmp_path / "another-world"
    folder.mkdir()
    (folder / "id-map.json").write_text(
        json.dumps({"company": "00000000-0000-4000-8000-000000000001"}),
        encoding="ascii",
    )
    for name in names:
        (folder / name).write_bytes((full_files / name).read_bytes())
    kept = [
        line
        for line in (full_files / facts_file).read_bytes().splitlines()
        if json.loads(line)["association"] != "assoc-001"
    ]
    (folder / facts_file).write_bytes(b"\n".join(kept) + b"\n")
    ran = run(SEED, folder)
    assert ran.exit_code == 1
    assert "assoc-001" in ran.output

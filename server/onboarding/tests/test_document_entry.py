"""Who may put a document in, and the readings behind the form Add a document
(criteria 5 and 6 of docs/specs/m5-1-association-onboarding.md). How a text
splits is `test_splitting.py`'s. Every test is rolled back; every text is
made up.
"""

from typing import Any, get_args
from uuid import UUID, uuid4

import pytest

from actions.actor import Actor
from actions.tests.world import World, build_world, post_command, table_counts
from agents import papers
from conftest import ApiClient, TwoCompanies, executed, run_command
from documents.models import Document, DocumentSection
from onboarding.api import OutsideOut
from onboarding.splitting import ARTICLE, BEFORE, CONTENTS
from tenancy.context import set_company

pytestmark = pytest.mark.django_db

TEXT = (
    "Rules of the Made-up Pond\n"
    "1. Boats\n"
    "A boat is painted green.\n"
    "2. Ducks\n"
    "A duck is fed on Mondays.\n"
)


def _payload(association_id: UUID, body: str = "A made-up sentence.") -> dict[str, Any]:
    return {
        "association_id": str(association_id),
        "kind": "rules",
        "title": f"Pond rules {uuid4().hex[:8]}",
        "effective_date": "2024-01-01",
        "amends_document_id": None,
        "sections": [{"number": "1", "heading": "Boats", "body": body}],
    }


def record_document_of(world: World, association_id: UUID, body: str) -> UUID:
    result = executed("record_document", _payload(association_id, body), world.admin)
    return UUID(result["document_id"])


def _split(
    client: ApiClient, association_id: UUID, **changed: Any
) -> tuple[int, dict[str, Any]]:
    response = client.post(
        f"/api/associations/{association_id}/document-sections",
        {"text": TEXT, "amends_document_id": None, **changed},
    )
    return response.status_code, response.json()


def test_a_copy_that_is_off_refuses_a_persons_document_in_the_command(
    world: World, settings: Any
) -> None:
    """protects=criterion 6 and work rule 7: on a copy that takes in no
    document, as a hosted one, the command itself refuses every person,
    whatever page or program sent the call;
    fails_when=a person of any role that records documents gets one in; it is
    read or stored first; an agent's proposal of one, made before the switch
    or after it, is approved into the documents; or the system's own load is
    refused;
    no_claim=what is kept of a call that comes over the network is
    `homeagent/tests/test_document_refused_unread.py`'s. A call or a proposal
    made inside the process keeps its payload, as for every command.
    """
    association_id = world.association_id
    waits = world.propose("record_document", _payload(association_id))
    settings.DOCUMENT_ENTRY = False
    before = Document.objects.count()
    for role in ("admin", "manager"):
        outcome = run_command(
            "record_document", _payload(association_id), world.actors[role]
        )
        assert (outcome.outcome, outcome.error_code) == (
            "rejected_invalid",
            "document_entry_off",
        ), role
        response = post_command(
            world.client(role), "record_document", _payload(association_id)
        )
        set_company(world.company.id)
        assert response.status_code == 409, response.content
        assert "document_entry_off" in response.content.decode()
    for role in ("accountant", "read_only"):
        outcome = run_command(
            "record_document", _payload(association_id), world.actors[role]
        )
        assert outcome.outcome == "denied_permission", role
    later = world.propose("record_document", _payload(association_id))
    for proposal_id in (waits, later):
        approved = run_command(
            "approve_proposal", {"proposal_id": str(proposal_id)}, world.admin
        )
        assert approved.outcome != "executed"
        assert approved.error_code == "document_entry_off"
    assert Document.objects.count() == before

    loaded = run_command(
        "record_document", _payload(association_id), Actor.system(world.company.id)
    )
    assert loaded.outcome == "executed", loaded
    settings.DOCUMENT_ENTRY = True
    recorded = run_command("record_document", _payload(association_id), world.admin)
    assert recorded.outcome == "executed", recorded
    assert Document.objects.count() == before + 2


def test_the_readings_refuse_who_adds_no_document_and_store_nothing(
    world: World, two_companies: TwoCompanies, settings: Any
) -> None:
    """protects=criterion 5: a pasted text is split for those who may record
    it, on a copy that takes it in, and nothing of it is kept;
    fails_when=a reader, an accountant, another company's admin or nobody
    gets a split; a copy that is off is handed one; or a row of any table,
    an audit entry among them, is left behind;
    no_claim=that a server logs no request's body is not looked at.
    """
    association_id = world.association_id
    clients = {
        role: world.client(role)
        for role in ("admin", "manager", "accountant", "read_only")
    }
    theirs = build_world(two_companies.b).client("admin")
    set_company(world.company.id)
    before = table_counts()
    for role in ("admin", "manager"):
        code, body = _split(clients[role], association_id)
        assert code == 200, body
        assert [(one["number"], one["heading"]) for one in body["sections"]] == [
            ("1", "Boats"),
            ("2", "Ducks"),
        ]
        assert [one["amends"] for one in body["sections"]] == [None, None]
        assert [one["text"] for one in body["outside"]] == ["Rules of the Made-up Pond"]
        assert body["question"] is None
    for role in ("accountant", "read_only"):
        assert _split(clients[role], association_id) == (403, {"detail": "forbidden"})
    assert _split(theirs, association_id)[0] == 404
    assert _split(ApiClient(), association_id)[0] == 401
    assert _split(clients["admin"], uuid4())[0] == 404

    entry = f"/api/associations/{association_id}/document-entry"
    assert clients["read_only"].get(entry).json() == {"open": True}
    assert theirs.get(entry).status_code == 404
    settings.DOCUMENT_ENTRY = False
    assert clients["read_only"].get(entry).json() == {"open": False}
    assert _split(clients["admin"], association_id) == (
        403,
        {"detail": "document_entry_off"},
    )
    set_company(world.company.id)
    assert table_counts() == before


def test_a_split_takes_at_most_what_a_document_may_hold(world: World) -> None:
    """protects=criterion 5: the endpoint takes at most what
    `record_document` takes, 500,000 bytes as UTF-8;
    fails_when=a text of one byte more is split, one of exactly as many is
    not, bytes are counted as characters, or an empty text, a NUL or a name
    the shape does not know is taken;
    no_claim=how long the largest text takes to split.
    """
    client = world.client("manager")
    association_id = world.association_id
    head = "1. Boats\n"
    most = head + "a" * (500_000 - len(head))
    assert _split(client, association_id, text=most)[0] == 200
    assert _split(client, association_id, text=most + "a")[0] == 422
    # Two bytes each.
    assert _split(client, association_id, text=head + "\u00e9" * 249_996)[0] == 422
    assert _split(client, association_id, text="")[0] == 422
    assert _split(client, association_id, text="1. Boats\nA\x00")[0] == 422
    assert _split(client, association_id, kind="rules")[0] == 422


def test_an_amendments_sections_say_what_they_replace(
    world: World, two_companies: TwoCompanies
) -> None:
    """protects=criterion 4: each section of an amendment says which section
    of the amended document it replaces, by its number, with that section's
    text, and which its own text names, with the sentence;
    fails_when=a section that replaces one is said to replace none, or the
    other way; the heading or the text is not the replaced one's, or an
    amendment that replaced it already is not named; or a document of another
    association or company, an amendment or an unknown id is taken as the
    amended one and its text handed out;
    no_claim=the words the numbers are found by are `test_splitting.py`'s.
    """
    client = world.client("manager")
    first, second = world.company.association_ids
    amended = Document.objects.get(pk=world.company.document_id)
    amendment = Document.objects.get(amends_id=amended.id)
    path = f"/api/associations/{first}/amendment-sections"
    sent = {
        "amends_document_id": str(amended.id),
        "sections": [
            {"number": "1", "body": "Section 1 of the Declaration is replaced: Tea."},
            {"number": "1", "body": "Boats are green."},
            {"number": "77", "body": "Tea. Section 77(b) is replaced by this."},
            {"number": "2", "body": "Pets are green."},
        ],
    }
    response = client.post(path, sent)
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["document"] == {"id": str(amended.id), "title": amended.title}
    named, silent, adds, again = body["items"]
    (first_section, pets) = DocumentSection.objects.filter(
        document_id=amended.id
    ).order_by("position")
    replaced = {
        "number": "1",
        "heading": first_section.heading,
        "body": first_section.body,
        "replaced_by": None,
    }
    assert named == {
        "replaces": replaced,
        "names": [
            {
                "number": "1",
                "sentence": "Section 1 of the Declaration is replaced: Tea.",
            }
        ],
    }
    assert silent == {"replaces": replaced, "names": []}
    assert adds == {
        "replaces": None,
        "names": [{"number": "77", "sentence": "Section 77(b) is replaced by this."}],
    }
    # The fixture's amendment stands in this one's place already.
    assert again["replaces"]["body"] == pets.body
    assert again["replaces"]["replaced_by"] == amendment.title

    # One of the other association and one of another company: neither is
    # found, and no word of either is in the answer.
    theirs = record_document_of(world, second, "A word of the second association.")
    for document_id in (
        *(amendment.id, uuid4(), theirs),
        two_companies.b.document_id,
    ):
        changed = {**sent, "amends_document_id": str(document_id)}
        refused = client.post(path, changed)
        assert (refused.status_code, refused.json()) == (404, {"detail": "not found"})
        assert _split(client, first, amends_document_id=str(document_id))[0] == 404
    other = f"/api/associations/{second}/amendment-sections"
    assert client.post(other, sent).status_code == 404
    split = _split(client, first, amends_document_id=str(amended.id))[1]
    assert split["sections"][0]["amends"]["replaces"]["number"] == "1"


def test_a_change_of_a_part_leaves_the_old_section_in_force(world: World) -> None:
    """protects=what the page promises of a part: a section of an amendment
    whose number the amended document does not have replaces nothing, and both
    stand;
    fails_when=a number such as 4.3.b is refused, or the old section is marked
    as replaced or is no longer among those in force;
    no_claim=the direct call here is what the page sends.
    """
    client = world.client("manager")
    first, _ = world.company.association_ids
    whole = record_document_of(world, first, "The late fee is $25.00.")
    part = {
        **_payload(first, "Section 1(b) is replaced: The late fee is $50.00."),
        "kind": "amendment",
        "amends_document_id": str(whole),
    }
    part["sections"][0]["number"] = "1.b"
    assert post_command(client, "record_document", part).status_code == 200
    (old,) = client.get(f"/api/documents/{whole}").json()["sections"]
    assert (old["number"], old["replaced_by"]) == ("1", None)
    set_company(world.company.id)
    standing = [
        (one.title, section.number)
        for one in papers.documents_of(first)
        for section in one.sections
        if (one.id == whole or one.title == part["title"]) and not section.is_replaced
    ]
    assert [number for _, number in standing] == ["1", "1.b"]


def test_the_schema_names_why_a_text_stands_outside() -> None:
    """protects=the exported schema names each reason the splitter gives, so
    the form's type check finds one that has no words;
    fails_when=the splitter gains or renames a reason and the schema does not;
    no_claim=when each is given is `test_splitting.py`'s.
    """
    assert get_args(OutsideOut.model_fields["reason"].annotation) == (
        *(BEFORE, ARTICLE, CONTENTS),
    )


def test_a_question_brings_all_the_lines_that_wait_for_its_answer(
    world: World,
) -> None:
    """protects=the page can show each line that waits before one press answers
    them all, and that answer leaves no question;
    fails_when=a line that waits is not in the answer, or the asked one is in it
    twice;
    no_claim=nothing beyond this.
    """
    client = world.client("admin")
    path = f"/api/associations/{world.association_id}/document-sections"
    given: dict[str, Any] = {
        "text": "1 Each boat on the\n2 Ducks on the\n3 Lamps on the\n4 Hats",
        "amends_document_id": None,
    }
    question = client.post(path, given).json()["question"]
    assert (question["kind"], question["line"], question["above"]) == (
        *("wrapped", 2),
        "1 Each boat on the",
    )
    assert [(one["line"], one["heading"]) for one in question["rest"]] == [
        (3, "Lamps on the"),
        (4, "Hats"),
    ]
    assert question["rest_count"] == 2
    given["wrapped"] = [{"line": line, "begins": True} for line in (2, 3, 4)]
    answered = client.post(path, given).json()
    assert answered["question"] is None
    assert [one["number"] for one in answered["sections"]] == ["1", "2", "3", "4"]


def test_the_lines_that_wait_are_given_up_to_a_number(world: World) -> None:
    """protects=a text that asks of thousands of lines brings no answer as long
    as itself: 200 are given, and the count is of all;
    fails_when=each is given, or the count is of those given;
    no_claim=nothing beyond this.
    """
    text = "\n".join(f"{one} Boats on the" for one in range(1, 100)) + "\n"
    text += "\n".join(f"99.{one} Boats on the" for one in range(1, 100)) + "\n"
    text += "\n".join(f"99.99.{one} Boats on the" for one in range(1, 100))
    code, body = _split(world.client("admin"), world.association_id, text=text)
    assert code == 200
    question = body["question"]
    assert len(question["rest"]) == 200
    # 297 lines, but for the first, which has none above it, and the one asked.
    assert question["rest_count"] == 295

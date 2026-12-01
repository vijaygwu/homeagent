"""The endpoint that takes a file, `POST /api/inspection-photographs`
(docs/specs/m4-7-1-inspections.md, "Where the bytes travel", and its
criteria 6 and 7).

The page sends `{idempotency_key, round_id, unit_id, image_base64}` and
nothing else. The endpoint decodes the text strictly, works the digest and
the count out itself, and runs `add_inspection_photograph` with the bytes
beside the call. Its answer is the command's own, as
`/api/commands/add_inspection_photograph` gives one, and the audit entry
it leaves is the command's. No entry, no proposal and no stored result of a
call made through it holds a character of a file, whatever the body was.

A staff member can add only a file the company already holds from the
system actor, so each test first adds its file as the system actor and
then sends the same bytes for another round or another home. Every test
is rolled back.
"""

import hashlib
from typing import Any
from uuid import UUID

import pytest
from pytest_django.fixtures import Settings

from actions.tests.world import World, build_world, post_command, table_counts
from audit.models import AuditEntry
from conftest import ApiClient, TwoCompanies
from inspections.models import InspectionPhotograph, InspectionPhotographImage
from inspections.tests.reading import (
    GENERIC,
    MISSING,
    STORED_TABLES,
    UNAUTHORIZED,
    UPLOAD,
    home,
    owner_client,
    stored_text,
    text_of,
    upload,
    upload_body,
)
from inspections.tests.support import (
    ADD,
    add_payload,
    add_photograph,
    added,
    png,
    start_round,
    system,
)
from tenancy.context import set_company
from world.management.commands.draw_picture_samples import PLAIN
from world.pictures import draw

# The names of an answer that was carried out, and of one that was not.
DONE_NAMES = {"outcome", "result", "audit_id"}
REFUSED_NAMES = {"outcome", "error_code", "detail", "audit_id"}
# What a body that is not valid is answered, but for its detail and its
# entry's id.
NOT_VALID = {"outcome": "rejected_invalid", "error_code": "validation_error"}

# A file with enough bytes after its end chunk for a text of more than a
# hundred characters, and a second one: two files the company holds.
HELD = png(tail=b"A made-up file of the world, written out for a test. " * 2)
ALSO_HELD = png(tail=b"A second made-up file of the world, written out. " * 2)
# A valid PNG the company does not hold from the system actor.
NOT_HELD = png(tail=b"A file nobody drew, which no test adds as the system. " * 2)
# The first bytes of a JPEG, and a few more: no PNG.
JPEG = bytes.fromhex("ffd8ffe000104a46494600010100000100010000") + b"made-up " * 12


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _entry(audit_id: Any) -> AuditEntry:
    return AuditEntry.objects.get(pk=audit_id)


def _trace(entry: AuditEntry) -> tuple[Any, ...]:
    """What an entry says of its call, but for its id, its key and its
    time."""
    return (
        entry.command_name,
        entry.outcome,
        entry.error_code,
        entry.error_detail,
        entry.actor_type,
        entry.actor_id,
        entry.association_id,
        entry.payload,
    )


def _but_the_entry(body: dict[str, Any]) -> dict[str, Any]:
    """An answer without the id of its audit entry."""
    return {name: value for name, value in body.items() if name != "audit_id"}


def _grown(before: dict[str, int]) -> dict[str, int]:
    """The tables that hold more rows than `before`, each with how many
    more."""
    now = table_counts()
    return {
        table: now[table] - before[table]
        for table in now
        if now[table] != before[table]
    }


@pytest.mark.django_db
def test_a_file_a_person_sends_is_stored_and_answered_as_the_command_answers(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 7, a call that is carried out: a file sent
    through the endpoint is stored whole, with the digest, the count, the
    type, the width and the height its own bytes give, and the answer and
    the audit entry are the command's own;
    fails_when=the answer is not 200 with the three names of a command's
    success and the result `{photograph_id, content_type, width, height}`;
    the stored bytes are not the bytes sent; the entry is not one of
    `add_inspection_photograph`, `executed`, by the person who sent the
    file, for the round's association, under the body's key, with the
    payload `{round_id, unit_id, sha256, byte_count}` and no name more; a
    table gains a row beyond the photograph, its bytes, the stored result
    and the entry; or the command called in process, with the same bytes
    beside it, answers with other names or another type, width or height;
    no_claim=one drawn picture of 800 by 600, sent by a manager for a
    round the company already holds it in for another day; compared with
    the command in process and not with the generic endpoint, which has no
    bytes beside its call and cannot carry one out.
    """
    picture = draw(PLAIN)
    unit_id = world.company.unit_ids[0]
    other_home = home(world, "102", "102 Alder Way")
    first = start_round(world, "2025-02-12")
    second = start_round(world, "2025-03-12")
    added(system(world), first, unit_id, picture)
    manager = world.actors["manager"]
    before = table_counts()

    response = upload(clients["manager"], second, unit_id, picture, key="upload-1")

    assert response.status_code == 200, response.content
    body = response.json()
    assert set(body) == DONE_NAMES
    assert body["outcome"] == "executed"
    assert set(body["result"]) == {"photograph_id", "content_type", "width", "height"}
    assert _but_the_entry(body)["result"] == {
        "photograph_id": body["result"]["photograph_id"],
        "content_type": "image/png",
        "width": 800,
        "height": 600,
    }
    set_company(world.company.id)
    assert _grown(before) == {
        "inspection_photograph": 1,
        "inspection_photograph_image": 1,
        "command_result": 1,
        "audit_entry": 1,
    }
    photograph = InspectionPhotograph.objects.get(pk=body["result"]["photograph_id"])
    assert (
        photograph.round_id,
        photograph.unit_id,
        photograph.sha256,
        photograph.byte_count,
        photograph.content_type,
        photograph.width,
        photograph.height,
        photograph.added_by_type,
        photograph.added_by_id,
    ) == (
        second,
        unit_id,
        _sha256(picture),
        len(picture),
        "image/png",
        800,
        600,
        "staff",
        manager.id,
    )
    image = InspectionPhotographImage.objects.get(photograph_id=photograph.id)
    assert (bytes(image.content), image.sha256) == (picture, _sha256(picture))
    # The entry is the command's: the payload names the bytes by the
    # digest and the count the endpoint worked out, and holds none.
    named = {
        "round_id": str(second),
        "unit_id": str(unit_id),
        "sha256": _sha256(picture),
        "byte_count": len(picture),
    }
    entry = _entry(body["audit_id"])
    assert _trace(entry) == (
        "add_inspection_photograph",
        "executed",
        None,
        None,
        "staff",
        manager.id,
        world.association_id,
        named,
    )
    assert entry.idempotency_key == "upload-1"

    # The command in process, with the same bytes beside it, for another
    # home of the round: the same names, the same type and the same size,
    # and an entry that differs by the home alone.
    in_process = add_photograph(manager, second, other_home, picture)
    assert (in_process.outcome, in_process.error_code) == ("executed", None)
    assert in_process.result is not None
    assert set(in_process.result) == set(body["result"])
    assert {
        name: value
        for name, value in in_process.result.items()
        if name != "photograph_id"
    } == {
        name: value for name, value in body["result"].items() if name != "photograph_id"
    }
    assert in_process.result["photograph_id"] != body["result"]["photograph_id"]
    assert _trace(_entry(in_process.audit_id)) == (
        *_trace(entry)[:-1],
        {**named, "unit_id": str(other_home)},
    )


@pytest.mark.django_db
def test_a_refusal_reads_the_same_through_both_endpoints(
    world: World,
    clients: dict[str, ApiClient],
    two_companies: TwoCompanies,
    settings: Settings,
) -> None:
    """protects=criterion 7, a call that is refused: the endpoint adds no
    refusal of its own and hides none. Where the command refuses before it
    asks for the bytes, the endpoint and `/api/commands/<name>` answer
    with the same status and the same body, and leave entries that differ
    by their ids alone;
    fails_when=for a role that may not add, a round or a home that does
    not exist, a round of another company, or a copy that takes in no
    photograph from a person, the two endpoints differ in status, outcome,
    code or detail, or their entries in command, outcome, code, actor,
    association or payload; a status is not 403, 404 or 409 as written
    here; or a refused call writes a row beyond its entry;
    no_claim=the refusals both endpoints can reach, which are those the
    command meets before the bytes: the generic endpoint has none beside
    its call. A failure of the handler, which answers 500, is not caused.
    """
    unit_id = world.company.unit_ids[0]
    first = start_round(world, "2025-02-12")
    second = start_round(world, "2025-03-12")
    added(system(world), first, unit_id, HELD)
    other = build_world(two_companies.b)
    theirs = start_round(other, "2025-03-12")
    set_company(world.company.id)

    # Who sends it, to which round and for which home, whether the copy
    # takes in a photograph from a person, and what both answer.
    cases: list[tuple[str, str, UUID, UUID, bool, int, dict[str, str], UUID | None]] = [
        (
            "a read-only member",
            "read_only",
            second,
            unit_id,
            True,
            403,
            {
                "outcome": "denied_permission",
                "error_code": "forbidden",
                "detail": "forbidden",
            },
            world.association_id,
        ),
        (
            "an accountant",
            "accountant",
            second,
            unit_id,
            True,
            403,
            {
                "outcome": "denied_permission",
                "error_code": "forbidden",
                "detail": "forbidden",
            },
            world.association_id,
        ),
        (
            "a round that does not exist",
            "manager",
            MISSING,
            unit_id,
            True,
            404,
            {
                "outcome": "rejected_invalid",
                "error_code": "not_found",
                "detail": "not found",
            },
            None,
        ),
        (
            "a home that does not exist",
            "manager",
            second,
            MISSING,
            True,
            404,
            {
                "outcome": "rejected_invalid",
                "error_code": "not_found",
                "detail": "not found",
            },
            None,
        ),
        (
            "a round of another company",
            "admin",
            theirs,
            unit_id,
            True,
            404,
            {
                "outcome": "rejected_invalid",
                "error_code": "not_found",
                "detail": "not found",
            },
            None,
        ),
        (
            "a copy that takes in no photograph from a person",
            "manager",
            second,
            unit_id,
            False,
            409,
            {
                "outcome": "rejected_invalid",
                "error_code": "uploads_off",
                "detail": "uploads_off",
            },
            world.association_id,
        ),
    ]
    for name, role, round_id, home_id, uploads, status, answer, association in cases:
        settings.PHOTOGRAPH_UPLOADS = uploads
        set_company(world.company.id)
        before = table_counts()
        named = add_payload(round_id, home_id, HELD)

        sent = upload(clients[role], round_id, home_id, HELD)
        generic = post_command(clients[role], ADD, named)

        assert (sent.status_code, generic.status_code) == (status, status), name
        assert set(sent.json()) == set(generic.json()) == REFUSED_NAMES, name
        assert _but_the_entry(sent.json()) == answer, name
        assert _but_the_entry(generic.json()) == answer, name
        set_company(world.company.id)
        assert _grown(before) == {"audit_entry": 2}, name
        expected = (
            "add_inspection_photograph",
            answer["outcome"],
            answer["error_code"],
            answer["detail"],
            "staff",
            world.staff_ids[role],
            association,
            named,
        )
        assert _trace(_entry(sent.json()["audit_id"])) == expected, name
        assert _trace(_entry(generic.json()["audit_id"])) == expected, name
    settings.PHOTOGRAPH_UPLOADS = True


@pytest.mark.django_db
def test_what_the_bytes_are_refused_for_is_answered_as_the_command_says_it(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 7, a call the handler refuses once it holds the
    bytes: the endpoint answers 409 with the command's own code, in the
    body every command's refusal has, and leaves the command's own entry;
    fails_when=a file that is no PNG, a PNG wider than 4,096 pixels, a PNG
    the company does not hold from the system actor, a home of another
    association or a file the home already holds in the round is answered
    with another status than 409, another code than the command gives in
    process for the same bytes, or a body with other names than the
    generic endpoint's refusal has; the generic endpoint answers anything
    but 409 `bytes_missing`; or a refused file leaves a row beyond its
    entry;
    no_claim=five of the command's refusals, to show that each passes
    through as it is; that the command refuses rightly, and in which
    order, is the commands' own tests'.
    """
    unit_id = world.company.unit_ids[0]
    elsewhere = world.company.unit_ids[1]
    first = start_round(world, "2025-02-12")
    second = start_round(world, "2025-03-12")
    added(system(world), first, unit_id, HELD)
    manager = world.actors["manager"]
    client = clients["manager"]

    # The generic endpoint has no bytes beside its call.
    generic = post_command(client, ADD, add_payload(second, unit_id, HELD))
    assert generic.status_code == 409
    assert _but_the_entry(generic.json()) == {
        "outcome": "rejected_invalid",
        "error_code": "bytes_missing",
        "detail": "bytes_missing",
    }
    set_company(world.company.id)
    assert not InspectionPhotograph.objects.filter(round_id=second).exists()

    refused: list[tuple[str, UUID, UUID, bytes]] = [
        ("not_an_image", second, unit_id, JPEG),
        ("image_too_large", second, unit_id, png(width=4097)),
        ("not_a_world_picture", second, unit_id, NOT_HELD),
        ("wrong_association", second, elsewhere, HELD),
        # The home holds the file in the first round.
        ("duplicate", first, unit_id, HELD),
    ]
    for code, round_id, home_id, content in refused:
        set_company(world.company.id)
        before = table_counts()

        sent = upload(client, round_id, home_id, content)

        assert sent.status_code == 409, (code, sent.content)
        assert set(sent.json()) == set(generic.json()), code
        assert _but_the_entry(sent.json()) == {
            "outcome": "rejected_invalid",
            "error_code": code,
            "detail": code,
        }, code
        set_company(world.company.id)
        assert _grown(before) == {"audit_entry": 1}, code
        # The command in process, as the same person with the same bytes
        # beside it, ends the same way and leaves the same entry.
        in_process = add_photograph(manager, round_id, home_id, content)
        assert (in_process.outcome, in_process.error_code, in_process.detail) == (
            "rejected_invalid",
            code,
            code,
        ), code
        assert _trace(_entry(sent.json()["audit_id"])) == _trace(
            _entry(in_process.audit_id)
        ), code
        assert _trace(_entry(sent.json()["audit_id"]))[:3] == (
            "add_inspection_photograph",
            "rejected_invalid",
            code,
        )


@pytest.mark.django_db
def test_a_replay_and_a_key_used_for_another_payload(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 7, a call that is replayed and one made under a
    key used for another payload: a press sent twice is one photograph,
    and a key stands for one home, one round, one file and one person;
    fails_when=the same body sent again under its key is not answered 200
    with the first answer, to the id of its entry, or writes a row; the
    generic endpoint, sent the payload the endpoint built under that key,
    does not answer with that same body; or another home, another file or
    another person under the key is not answered 409 `key_reuse_mismatch`
    by both endpoints, with entries that differ by their ids alone;
    no_claim=one key, a manager's; two requests one after the other and
    not side by side.
    """
    unit_id = world.company.unit_ids[0]
    other_home = home(world, "102", "102 Alder Way")
    first = start_round(world, "2025-02-12")
    second = start_round(world, "2025-03-12")
    added(system(world), first, unit_id, HELD)
    added(system(world), first, other_home, ALSO_HELD)
    client = clients["manager"]
    named = add_payload(second, unit_id, HELD)

    carried_out = upload(client, second, unit_id, HELD, key="one-press")
    assert carried_out.status_code == 200, carried_out.content
    set_company(world.company.id)
    before = table_counts()

    # A replay, through the endpoint and through the generic one.
    again = upload(client, second, unit_id, HELD, key="one-press")
    generic = post_command(client, ADD, named, "one-press")
    assert (again.status_code, generic.status_code) == (200, 200)
    assert again.json() == carried_out.json()
    assert generic.json() == carried_out.json()
    set_company(world.company.id)
    assert _grown(before) == {}
    assert (
        InspectionPhotograph.objects.filter(round_id=second, unit_id=unit_id).count()
        == 1
    )

    # The key, for another home, for another file, and from another
    # person: each is another call.
    mismatch = {
        "outcome": "rejected_invalid",
        "error_code": "key_reuse_mismatch",
        "detail": "key_reuse_mismatch",
    }
    others: list[tuple[str, str, UUID, bytes]] = [
        ("another home", "manager", other_home, HELD),
        ("another file", "manager", unit_id, ALSO_HELD),
        ("another person", "admin", unit_id, HELD),
    ]
    for name, role, home_id, content in others:
        set_company(world.company.id)
        before = table_counts()
        payload = add_payload(second, home_id, content)

        sent = upload(clients[role], second, home_id, content, key="one-press")
        generic = post_command(clients[role], ADD, payload, "one-press")

        assert (sent.status_code, generic.status_code) == (409, 409), name
        assert _but_the_entry(sent.json()) == mismatch, name
        assert _but_the_entry(generic.json()) == mismatch, name
        set_company(world.company.id)
        assert _grown(before) == {"audit_entry": 2}, name
        expected = (
            "add_inspection_photograph",
            "rejected_invalid",
            "key_reuse_mismatch",
            "key_reuse_mismatch",
            "staff",
            world.staff_ids[role],
            None,
            payload,
        )
        assert _trace(_entry(sent.json()["audit_id"])) == expected, name
        assert _trace(_entry(generic.json()["audit_id"])) == expected, name
    assert InspectionPhotograph.objects.filter(round_id=second).count() == 1


def _not_base64(text: str) -> dict[str, str]:
    """Texts that are not standard base64, each made of a text that is:
    a lenient reading of any of them would give a file."""
    assert len(text) % 4 == 0 and len(text) > 100
    return {
        "a mark at its end": text + "!",
        "a mark at its start": "!" + text,
        "a line break inside it": text[:60] + "\n" + text[60:],
        "a space inside it": text[:60] + " " + text[60:],
        "the letters of the other alphabet": text[:60] + "-_-_" + text[64:],
        "a letter outside ASCII": text[:60] + "é" + text[61:],
        "a character short": text[:-1],
        "the head of a data address": "data:image/png;base64," + text,
    }


@pytest.mark.django_db
def test_a_body_that_is_not_valid_is_answered_422_and_audited_with_nothing_of_it(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 7, a body that is not valid: it is answered 422
    in the body every command's refusal has, and leaves one entry of
    `add_inspection_photograph` with the outcome `rejected_invalid`, the
    code `validation_error`, the body's idempotency key and the payload
    `{}`, whatever names the body held;
    fails_when=a body with no `image_base64`, with an empty one, with a
    `round_id` or a `unit_id` that is no id, with one more name, with a
    `payload` object written into it by hand, with no key or a key of 201
    characters, a body that is a list, or a text that is not standard
    base64 (a mark, a line break, a space, the letters of the URL-safe
    alphabet, a letter outside ASCII, a character short, the head of a
    data address) is answered anything but 422; its entry holds another
    payload than `{}`, another key than the body's usable one, or names an
    association; a photograph is stored; or a row beyond the entry is
    written;
    no_claim=the bodies listed here, sent by a manager; a body over the
    size the server takes is `test_upload_limits.py`'s.
    """
    unit_id = world.company.unit_ids[0]
    first = start_round(world, "2025-02-12")
    second = start_round(world, "2025-03-12")
    added(system(world), first, unit_id, HELD)
    whole = upload_body("a-key", second, unit_id, HELD)
    text = whole["image_base64"]

    def without(name: str) -> dict[str, Any]:
        return {held: value for held, value in whole.items() if held != name}

    # Each body with the key its entry must hold: the body's, where that
    # is a text of 1 to 200 characters, and none otherwise.
    bodies: dict[str, tuple[Any, str | None]] = {
        "no image_base64": (without("image_base64"), "a-key"),
        "an empty image_base64": ({**whole, "image_base64": ""}, "a-key"),
        "an image_base64 that is a list": ({**whole, "image_base64": [text]}, "a-key"),
        "a round_id that is no id": ({**whole, "round_id": "not-an-id"}, "a-key"),
        "a unit_id that is no id": ({**whole, "unit_id": "101"}, "a-key"),
        "one more name": ({**whole, "image_copy": text}, "a-key"),
        "a payload object": (
            {**whole, "payload": {**without("idempotency_key"), "copy": text}},
            "a-key",
        ),
        "a payload object and no text": (
            {**without("image_base64"), "payload": {"image_base64": text}},
            "a-key",
        ),
        "no key": (without("idempotency_key"), None),
        "a key of 201 characters": ({**whole, "idempotency_key": "k" * 201}, None),
        "a list": ([whole], None),
    }
    for name, broken in _not_base64(text).items():
        bodies[f"a text with {name}"] = ({**whole, "image_base64": broken}, "a-key")

    client = clients["manager"]
    for name, (body, key) in bodies.items():
        set_company(world.company.id)
        before = table_counts()

        response = client.post(UPLOAD, body)

        assert response.status_code == 422, (name, response.content)
        answer = response.json()
        assert set(answer) == REFUSED_NAMES, name
        assert {
            held: answer[held] for held in ("outcome", "error_code")
        } == NOT_VALID, name
        assert isinstance(answer["detail"], str) and answer["detail"], name
        set_company(world.company.id)
        assert _grown(before) == {"audit_entry": 1}, name
        entry = _entry(answer["audit_id"])
        assert (
            entry.command_name,
            entry.outcome,
            entry.error_code,
            entry.payload,
            entry.idempotency_key,
            entry.actor_type,
            entry.actor_id,
            entry.association_id,
        ) == (
            "add_inspection_photograph",
            "rejected_invalid",
            "validation_error",
            {},
            key,
            "staff",
            world.staff_ids["manager"],
            None,
        ), name
        # What the entry says went wrong is the answer's own word, and
        # neither holds a piece of the text.
        assert entry.error_detail == answer["detail"], name
        assert text[:24].encode() not in response.content, name
    assert not InspectionPhotograph.objects.filter(round_id=second).exists()
    # The whole body, as it is, is taken: each of the bodies above was
    # refused for what was changed in it.
    assert client.post(UPLOAD, whole).status_code == 200


@pytest.mark.django_db
def test_no_stored_row_holds_a_character_of_a_file(
    world: World, clients: dict[str, ApiClient], settings: Settings
) -> None:
    """protects=criterion 6 and inspection rule 3: a photograph is kept
    once, as its bytes, and is never copied into the audit log, where it
    would be sent with every page of the log;
    fails_when=after a call that was carried out, one the command
    refused (a file the company does not hold, a file the home has, a
    role that may not, a round that does not exist, a copy that takes in
    none), one with a `round_id` that is no id, one with no
    `image_base64`, one whose text is not base64, or one whose body holds
    the text a second time under a name of its own or in a `payload`
    object, the first hundred characters of a text that was sent, its
    last hundred or the twenty-four every PNG's text begins with stand
    anywhere in a row of `audit_entry`, `proposal` or `command_result` of
    the company; or one of the calls leaves no entry to search;
    no_claim=the calls made here, by staff of one company; every column
    of every row of the three tables is searched, as JSON, and no other
    table: the bytes themselves stand in `inspection_photograph_image`,
    where they belong. A file a caller writes into the `payload` of the
    generic endpoint by hand is kept as any text is, a known limit of the
    spec.
    """
    picture = draw(PLAIN)
    unit_id = world.company.unit_ids[0]
    other_home = home(world, "102", "102 Alder Way")
    first = start_round(world, "2025-02-12")
    second = start_round(world, "2025-03-12")
    added(system(world), first, unit_id, picture)
    added(system(world), first, unit_id, HELD)
    manager = clients["manager"]
    set_company(world.company.id)
    entries_before = AuditEntry.objects.filter(command_name=ADD).count()
    sent: list[str] = []
    calls = 0

    def searched(what: str) -> None:
        """No row of the three tables holds a piece of a text sent so
        far."""
        held = stored_text(world.company.id)
        for text in sent:
            for needle in (text[:100], text[-100:], text[:24]):
                for table in STORED_TABLES:
                    assert needle not in held[table], (what, table, needle)

    def post(what: str, client: ApiClient, body: dict[str, Any], status: int) -> None:
        nonlocal calls
        for value in body.values():
            for text in (value, *(value.values() if isinstance(value, dict) else ())):
                if isinstance(text, str) and len(text) >= 100:
                    sent.append(text)
        response = client.post(UPLOAD, body)
        assert response.status_code == status, (what, response.content)
        calls += 1
        searched(what)

    drawn = upload_body("drawn", second, unit_id, picture)
    held = upload_body("held", second, other_home, HELD)
    text = held["image_base64"]
    assert len(text) > 100 and len(drawn["image_base64"]) > 1_000

    post("carried out", manager, drawn, 200)
    post("carried out, a second file", manager, held, 200)
    post("replayed", manager, drawn, 200)
    post("refused: the home has it", manager, {**drawn, "idempotency_key": "b"}, 409)
    post(
        "refused: not the world's",
        manager,
        upload_body("c", second, unit_id, NOT_HELD),
        409,
    )
    post("refused: another payload", manager, {**held, "idempotency_key": "drawn"}, 409)
    post("refused: a role", clients["read_only"], {**held, "idempotency_key": "d"}, 403)
    post(
        "refused: no such round",
        manager,
        upload_body("e", MISSING, unit_id, picture),
        404,
    )
    settings.PHOTOGRAPH_UPLOADS = False
    post("refused: uploads off", manager, {**held, "idempotency_key": "f"}, 409)
    settings.PHOTOGRAPH_UPLOADS = True
    post("a round_id that is no id", manager, {**drawn, "round_id": "no-id"}, 422)
    post(
        "no image_base64",
        manager,
        {name: value for name, value in held.items() if name != "image_base64"},
        422,
    )
    post("not base64", manager, {**held, "image_base64": text + "!"}, 422)
    post(
        "not base64, from its first letter",
        manager,
        {**drawn, "image_base64": "!" + drawn["image_base64"]},
        422,
    )
    post("a second time, by a name", manager, {**held, "image": text}, 422)
    post(
        "a second time, in a payload object",
        manager,
        {**held, "payload": {"image_base64": text, "image": text}},
        422,
    )
    post(
        "in a payload object alone",
        manager,
        {"idempotency_key": "g", "payload": {"image_base64": drawn["image_base64"]}},
        422,
    )

    # Every call but the replay left an entry of the command, so the
    # search had each to read. And it reads what a payload holds: the
    # digests the entries name are found where the texts are not.
    set_company(world.company.id)
    assert calls == 16
    assert (
        AuditEntry.objects.filter(command_name=ADD).count()
        == entries_before + calls - 1
    )
    log = stored_text(world.company.id)["audit_entry"]
    assert _sha256(picture) in log and _sha256(HELD) in log
    assert text_of(picture) not in log and len(sent) >= calls - 1


@pytest.mark.django_db
def test_the_endpoint_takes_a_file_from_a_staff_session_alone(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=a file is taken from a signed-in staff member and from
    nobody else: an owner's session of the portal and no session at all
    open neither the endpoint nor the command's own;
    fails_when=a whole, valid body sent with no session or with the
    session of the owner of the very home is answered anything but 401
    `Unauthorized`, by either endpoint; a staff member's body sent
    without the CSRF token is answered anything but 403; or one of them
    writes a row, an audit entry among them;
    no_claim=one owner, the fixture's, who owns the home the file is of;
    the manager's own call, last, shows the body was one that is taken.
    """
    unit_id = world.company.unit_ids[0]
    first = start_round(world, "2025-02-12")
    second = start_round(world, "2025-03-12")
    added(system(world), first, unit_id, HELD)
    body = upload_body("a-key", second, unit_id, HELD)
    generic = {
        "idempotency_key": "a-key",
        "payload": add_payload(second, unit_id, HELD),
    }
    owner = owner_client(world)
    before = table_counts()

    for who, client in (("nobody", ApiClient()), ("an owner", owner)):
        for url, sent in ((UPLOAD, body), (GENERIC, generic)):
            response = client.post(url, sent)
            assert response.status_code == 401, (who, url)
            assert response.json() == UNAUTHORIZED, (who, url)
    unsigned = clients["manager"].post(UPLOAD, body, csrf=False)
    assert unsigned.status_code == 403

    set_company(world.company.id)
    assert _grown(before) == {}
    assert clients["manager"].post(UPLOAD, body).status_code == 200

"""The letter of a reply (criterion 6 of
docs/specs/m4-2-1-owner-emails.md): `reply_letter` is the one place that
writes one, a finalized reply holds that letter byte for byte, and the
letter's reading gives the letter and the digest the command then stores.
Every test here is rolled back.
"""

import datetime
import hashlib
from typing import Any

import pytest

from actions.tests.world import World
from conftest import ApiClient, run_command
from correspondence.letter import (
    Cited,
    letter_sha256,
    reply_letter,
    section_key,
    with_plain_line_ends,
)
from correspondence.models import OwnerEmailHandling, OwnerReply
from correspondence.tests.support import (
    database_day,
    figure,
    finalize,
    finalize_payload,
    part,
    read_letter,
    receive,
    reply_body,
    section,
)
from inspections.letter import day_in_words

DOCUMENT = "01960000-0000-7000-8000-00000000d0c1"


def test_a_letter_is_its_answers_and_their_sources_and_nothing_else() -> None:
    """protects=owner email rule 5: a letter holds answers and their
    sources and nothing else, in the parts' order, a blank line between two
    parts, a line for each source, and no point;
    fails_when=`reply_letter` writes another character than the ones
    written out here for a reply of two parts with a section and a figure
    and a third part with no source: a greeting, a point, another word of
    a source's line, another separator, or a day in another form;
    no_claim=the function alone, with parts written out here; that the
    command stores this letter is the next test's.
    """
    parts: list[dict[str, Any]] = [
        {
            "point": "Whether a second cat is allowed",
            "answer": "Yes. A home may keep two cats.",
            "sources": [
                {"kind": "section", "document_id": DOCUMENT, "section": "4.2"},
            ],
        },
        {
            "point": None,
            "answer": "Your account is paid ahead.\nNothing is due.",
            "sources": [
                {
                    "kind": "figure",
                    "figure": "paid_ahead",
                    "text": "Amount paid ahead",
                    "value": "$150.00",
                },
                {
                    "kind": "figure",
                    "figure": "latest_payment_day",
                    "text": "Day of the latest payment",
                    "value": "January 10, 2025",
                },
            ],
        },
        {"point": None, "answer": "Thank you for writing.", "sources": []},
    ]
    sections = {
        section_key(DOCUMENT, "4.2"): Cited(
            title="Rules of a Made-up Association", heading="Pets"
        )
    }
    letter = reply_letter(parts, sections, "101", datetime.date(2026, 12, 1))
    assert letter == (
        "Yes. A home may keep two cats.\n"
        "Source: Rules of a Made-up Association, section 4.2, Pets.\n"
        "\n"
        "Your account is paid ahead.\n"
        "Nothing is due.\n"
        "Source: your account for home 101, as of December 1, 2026. "
        "Amount paid ahead: $150.00.\n"
        "Source: your account for home 101, as of December 1, 2026. "
        "Day of the latest payment: January 10, 2025.\n"
        "\n"
        "Thank you for writing."
    )
    assert "Whether a second cat" not in letter
    assert letter_sha256(letter) == hashlib.sha256(letter.encode("utf-8")).hexdigest()


def test_line_ends_become_plain_and_nothing_else_of_an_answer_changes() -> None:
    """protects=the letter's line ends: in an answer `\\r\\n` and a `\\r`
    alone each become `\\n`, and nothing else of an answer is changed;
    fails_when=a `\\r` is left in a letter, a `\\r\\n` becomes two line
    ends, or a tab, a run of spaces, an empty line or a character outside
    ASCII of an answer is changed;
    no_claim=the function alone.
    """
    answer = "One\r\nTwo\rThree\n\nFour\twith  two spaces, café and —."
    plain = "One\nTwo\nThree\n\nFour\twith  two spaces, café and —."
    assert with_plain_line_ends(answer) == plain
    letter = reply_letter(
        [{"point": None, "answer": answer, "sources": []}],
        {},
        None,
        datetime.date(2026, 12, 1),
    )
    assert letter == plain
    assert "\r" not in letter


@pytest.mark.django_db
def test_a_finalized_reply_holds_the_letter_its_reading_gave(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 6 and owner email rule 5: a finalized reply holds
    the letter `reply_letter` gives for its parts, byte for byte, and the
    reading of the letter gives the same letter and digest the command
    then stores;
    fails_when=the stored letter of a reply of two parts with a section, a
    figure and a part with no source is not the text written out here; the
    letter or the digest of the reading is not the stored one; the stored
    parts are not the payload's, each figure with the text the sheet gave
    it; the stored day is not the database's; or the reply's handling is
    not `replied` by the person who finalized;
    no_claim=the fixture's home, whose account is 15,000 cents ahead; the
    day in the letter is the database's own, worked out here in words.
    """
    company = world.company
    email_id = receive(world.actors["manager"], f"Made Up <{company.owner_email}>")
    today = database_day()
    parts = [
        part(
            "The community's name is set in the declaration.",
            section(company.document_id, "1"),
            point="What the community is called",
        ),
        part("Your account is paid ahead.", figure("paid_ahead", "$150.00")),
        part("Thank you for writing."),
    ]
    body = reply_body(company, parts, unit_id=company.unit_ids[0])
    expected = (
        "The community's name is set in the declaration.\n"
        f"Source: Declaration of {company.name.split()[0]} Association 1, "
        "section 1, Name.\n"
        "\n"
        "Your account is paid ahead.\n"
        f"Source: your account for home 101, as of {day_in_words(today)}. "
        "Amount paid ahead: $150.00.\n"
        "\n"
        "Thank you for writing."
    )
    read = read_letter(clients["manager"], email_id, body)
    assert read.status_code == 200, read.content
    assert read.json() == {
        "letter": expected,
        "letter_sha256": hashlib.sha256(expected.encode("utf-8")).hexdigest(),
        "as_of": today.isoformat(),
    }
    result = finalize(clients["manager"], world.actors["manager"], email_id, body)
    reply = OwnerReply.objects.get()
    assert str(reply.id) == result["reply_id"]
    assert reply.letter == expected
    assert reply.letter.encode("utf-8") == expected.encode("utf-8")
    assert (
        reply.letter_sha256 == result["letter_sha256"] == read.json()["letter_sha256"]
    )
    assert reply.as_of == today
    assert (reply.email_id, reply.association_id, reply.unit_id) == (
        email_id,
        company.association_ids[0],
        company.unit_ids[0],
    )
    assert reply.staff_user_id == world.staff_ids["manager"]
    assert reply.parts == [
        {
            "point": "What the community is called",
            "answer": "The community's name is set in the declaration.",
            "sources": [
                {
                    "kind": "section",
                    "document_id": str(company.document_id),
                    "section": "1",
                }
            ],
        },
        {
            "point": None,
            "answer": "Your account is paid ahead.",
            "sources": [
                {
                    "kind": "figure",
                    "figure": "paid_ahead",
                    "text": "Amount paid ahead",
                    "value": "$150.00",
                }
            ],
        },
        {"point": None, "answer": "Thank you for writing.", "sources": []},
    ]
    handling = OwnerEmailHandling.objects.get()
    assert (
        handling.email_id,
        handling.kind,
        handling.reply_id,
        handling.reason,
        handling.note,
        handling.staff_user_id,
    ) == (email_id, "replied", reply.id, None, None, world.staff_ids["manager"])


@pytest.mark.django_db
def test_an_answer_that_ends_in_a_line_end_is_trimmed_alike(
    world: World, clients: dict[str, ApiClient]
) -> None:
    """protects=criterion 6: the reading and the command trim an answer
    alike, so the two never make two letters of one answer;
    fails_when=for an answer sent with white space and line ends at its two
    ends, the letter of the reading holds any of them, the command refuses
    the reading's digest as another letter, or the stored letter is not
    the reading's;
    no_claim=one answer with no source; line ends inside an answer are the
    second test's.
    """
    company = world.company
    email_id = receive(world.actors["manager"], company.owner_email)
    body = reply_body(company, [part("  \r\n\tThank you.\r\nIt is noted.\r\n\r\n ")])
    read = read_letter(clients["manager"], email_id, body)
    assert read.status_code == 200, read.content
    assert read.json()["letter"] == "Thank you.\nIt is noted."
    outcome = run_command(
        "finalize_owner_reply",
        finalize_payload(email_id, body, read.json()["letter_sha256"]),
        world.actors["manager"],
    )
    assert (outcome.outcome, outcome.error_code) == ("executed", None)
    reply = OwnerReply.objects.get()
    assert reply.letter == "Thank you.\nIt is noted."
    # The stored part is the answer as the payload held it, trimmed at its
    # two ends, with its own line end inside.
    assert reply.parts == [
        {"point": None, "answer": "Thank you.\r\nIt is noted.", "sources": []}
    ]

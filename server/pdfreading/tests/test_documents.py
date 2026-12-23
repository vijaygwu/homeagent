"""Whole documents of the made-up world, as PDFs, and back to their sections
(docs/specs/m5-2-a-pdf-that-holds-text.md, test 11).

No test here has a database.
"""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from django.core.management import call_command

from agents.quoting import one_spaced
from onboarding.splitting import split_sections
from pdfreading import child
from pdfreading.report import Reading, ReadSaid, reading_of
from pdfreading.tests import pdfs
from pdfreading.tests.support import was_read
from world.quillmere import documents as quillmere

Json = dict[str, Any]


# In this one the name of an association ends in "2", and the number falls at
# the start of a printed line: "2. The study lists ...". The person is asked,
# as with any number that comes twice.
ASKED = frozenset({"assoc-027:reserve_study"})


def text_of(reading: Reading) -> str:
    """The text as the page makes it where a person changes nothing of what is
    proposed: without the lines that repeat."""
    return "\n".join(
        line.text for page in reading.pages for line in page.lines if not line.repeated
    )


def holds_to(document: Json, reading: Reading) -> None:
    """The text splits back to the document's own sections, word for word, and
    asks nothing that the document itself does not."""
    assert all(page.state != "failed" and page.doubts == () for page in reading.pages)
    split = split_sections(
        text_of(reading), is_amendment=document["kind"] == "amendment"
    )
    if document["key"] in ASKED:
        assert split.question is not None
        return
    assert split.question is None, document["key"]
    found = [(one.number, one.heading, one_spaced(one.body)) for one in split.sections]
    assert found == [
        (one["number"], one["heading"], one_spaced(one["body"]))
        for one in document["sections"]
    ], document["key"]
    assert [one.titles_in_text for one in split.sections] == [()] * len(found)


def _printed(document: Json) -> bytes:
    sections: Sequence[dict[str, str]] = document["sections"]
    return pdfs.printed(document["title"], sections)


@pytest.mark.parametrize("document", quillmere(), ids=lambda one: str(one["key"]))
def test_a_document_goes_the_whole_way_and_back(document: Json) -> None:
    """protects=test 11 of the spec: each of the six documents of one made-up
    association, printed over several pages with a header and page numbers,
    read by the locked child, splits back to its sections;
    fails_when=a section, a heading or a word of one is another, or a line is
    asked about that is no title;
    no_claim=the PDFs are written by this project: how those of Word or of a
    county read is not known. A document of one or two pages is printed with
    no header and no number, since none is proposed to be left out there.
    """
    holds_to(document, was_read(_printed(document)))


def test_all_the_worlds_documents_do(tmp_path: Path) -> None:
    """protects=the same of the 303 documents of the world, by the child's own
    reading and the parent's report, with no process between;
    fails_when=one does not split back to its sections;
    no_claim=as above, and one of them, ASKED, where a line's end makes a number
    look like a section's: it is asked about and does not split by itself.
    """
    call_command(
        "generate_world", "--seed", "1", "--scale", "full", "--out", str(tmp_path)
    )
    for command in ("build_documents", "build_inspections", "build_upkeep"):
        call_command(command, "--dir", str(tmp_path))
    documents = [
        json.loads(line)
        for name in ("documents.jsonl", "documents-2.jsonl")
        for line in (tmp_path / name).read_bytes().splitlines()
    ]
    assert len(documents) == 303
    with_a_header = 0
    for document in documents:
        found = reading_of(ReadSaid.model_validate(child.read(_printed(document))))
        assert isinstance(found, Reading), (document["key"], found)
        holds_to(document, found)
        with_a_header += any(line.repeated for line in found.pages[0].lines)
    assert with_a_header >= 50

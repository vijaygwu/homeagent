"""What a quotation is, and where a sentence of a section begins and ends
(docs/specs/m4-3-homeowner-assistant.md, "What code checks").

The one rule, for every agent that quotes a section and for the command
that posts an answer: `stands_in` holds a quotation to a section's body,
in whole sentences, letter for letter. The functions stood in
`agents/owner_reply_model.py`, which hands them on.

This module imports no model client and nothing that does, so that a
command can ask it. It reads no database.
"""

# The marks a sentence ends in.
SENTENCE_MARKS = (".", "?", "!")


def one_spaced(text: str) -> str:
    """A text with each run of white space made one space and the white
    space at its two ends removed: how a quotation and a body are compared."""
    return " ".join(text.split())


def sentence_bounds(body: str) -> tuple[frozenset[int], frozenset[int]]:
    """Where the sentences of a one-spaced body begin, and where they end.

    A sentence begins at the body's start, after a full stop, a question
    mark or an exclamation mark that a space follows, and after a colon
    and a space that an upper-case letter follows, as the text of an
    amendment begins after "As amended, it reads:". It ends at a full
    stop, a question mark or an exclamation mark that a space or the
    body's end follows; an end is given as the place after that mark."""
    starts: set[int] = {0} if body else set()
    ends: set[int] = set()
    for place, character in enumerate(body):
        after = body[place + 1 : place + 2]
        # A one-spaced body never ends in a space, so a letter stands
        # after every space of it.
        then = body[place + 2 : place + 3]
        if character in SENTENCE_MARKS:
            if not after:
                ends.add(place + 1)
            elif after == " ":
                ends.add(place + 1)
                if then:
                    starts.add(place + 2)
        elif character == ":" and after == " " and then.isupper():
            starts.add(place + 2)
    return frozenset(starts), frozenset(ends)


def sentences_of(body: str) -> list[str]:
    """Every text of a body that reaches from where a sentence begins to
    the first end after it, each with its last mark, in the order they
    begin. The body is read one-spaced. A text after a colon that begins
    with an upper-case letter is taken as a sentence, and so is the
    sentence that holds it."""
    text = one_spaced(body)
    starts, ends = sentence_bounds(text)
    sentences = []
    for start in sorted(starts):
        end = min((end for end in ends if end > start), default=None)
        if end is not None:
            sentences.append(text[start:end])
    return sentences


def stands_in(quotation: str, body: str) -> bool:
    """Whether a quotation stands in a section's body: with each run of
    white space made one space and the ends stripped, it is found, letter
    for letter, in the body treated the same way, beginning where a
    sentence begins and ending where a sentence ends, with or without that
    sentence's last mark. So a quotation is one whole sentence or several
    that follow each other, and never a piece of one. A heading is no part
    of a body."""
    quoted = one_spaced(quotation)
    text = one_spaced(body)
    if not quoted:
        return False
    starts, ends = sentence_bounds(text)
    place = text.find(quoted)
    while place != -1:
        end = place + len(quoted)
        if place in starts and (end in ends or end + 1 in ends):
            return True
        place = text.find(quoted, place + 1)
    return False

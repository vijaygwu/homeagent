"""What a model says silence means, held to the sentence it quotes and to the
section that sentence stands in
(docs/specs/m4-8-architectural-request-agent.md, "What code checks").

Two rules are asked. `meaning_by_words` of `agents/silence_words.py` reads words
and not sense, and no meaning stands that it does not bear. `silence_meaning` of
`agents/silence.py` is the strict one: it reads plain sentences in the wordings
it knows and calls every other one `other`. Where both agree with the model, the
meaning is confirmed. Where the strict one cannot tell and the words bear it, the
model's meaning is unconfirmed: the staff see it marked, beside its sentence, and
nothing takes it as settled. Everything else is `other`, and a person reads the
sentence.

A sentence that says that approval is not needed where nobody decided in time is
borne by a step of its own, `approval_not_needed`, asked only where the words bear
no meaning or the next step takes theirs back. It is an approval, always
unconfirmed.

Where the words bear an approval and the sentence speaks of what is required,
needed or to be obtained, with no word of result, `speaks_of_need` takes the
approval back: "approval shall be required" is none. It stands only if
`approval_not_needed` bears the sentence. The step is of the looser rule alone:
an approval that the strict rule reads in the quotation and its section stays
confirmed, as in "if the committee does not respond within the required time, the
request is approved". The step can only withhold: a denial, and a sentence that
the words call `other`, are not asked.

So nothing else is shown that the words alone would not have shown. What remains
is a sentence that both the words and the model read backwards: it is shown,
marked.

This is the one place that says so. The check of a reply and the command that
stores it ask it, and so does whatever reads a stored meaning back: the mark
is no column, and is worked out from the stored quotation and its section,
neither of which ever changes. So a later change of either rule can change the
mark of an earlier reading.

The onboarding agent does not ask this. What it records rests on the strict
rule alone.
"""

from typing import NamedTuple

from agents.quoting import one_spaced, sentence_bounds
from agents.silence import (
    Meaning,
    _may_go_on,
    silence_meaning,
    silence_meaning_in,
)
from agents.silence_words import (
    approval_not_needed,
    meaning_by_words,
    speaks_of_need,
)

_OTHER_SIDE: dict[str, Meaning] = {"approved": "denied", "denied": "approved"}


class HeldMeaning(NamedTuple):
    """`unconfirmed` is never true of `other`, which states nothing."""

    means: Meaning
    unconfirmed: bool


def _may_be_cut(quotation: str, body: str) -> bool:
    """Whether a quotation ends at a stop in its section that may not end the
    sentence, wherever it stands there: "deemed approved by Hale Inc.", where
    the section goes on "only if the owner asks again"."""
    quoted, text = one_spaced(quotation), one_spaced(body)
    starts, ends = sentence_bounds(text)
    for start in starts:
        if quoted and text.startswith(quoted, start):
            end = start + len(quoted)
            # The last mark may be left out of a quotation.
            stop = end if end in ends else end + 1
            if stop in ends and _may_go_on(text, stop):
                return True
    return False


def held_meaning(said: str, quotation: str, body: str) -> HeldMeaning:
    """What is made of a meaning, `said`, of a quotation in a section with
    this body.

    The strict rule names the other side where the quotation says it by
    itself, or where the whole section does: a sentence it cannot read, in a
    section that plainly says the opposite, is for a person. So is a quotation
    that may be cut short, since what takes it back may stand right after it."""
    against = _OTHER_SIDE.get(said)
    words = meaning_by_words(quotation)
    if (
        words == "approved"
        and speaks_of_need(quotation)
        and silence_meaning_in(quotation, body) != "approved"
    ):
        words = "other"
    not_needed = words == "other" and approval_not_needed(quotation)
    if (
        against is None
        or ("approved" if not_needed else words) != said
        or _may_be_cut(quotation, body)
    ):
        return HeldMeaning("other", False)
    side = _OTHER_SIDE[against]
    if not not_needed and silence_meaning_in(quotation, body) == side:
        return HeldMeaning(side, False)
    if against in (silence_meaning(quotation), silence_meaning(body)):
        return HeldMeaning("other", False)
    return HeldMeaning(side, True)

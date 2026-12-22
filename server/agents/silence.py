"""What a sentence of an association's documents says of silence: whether a
request that nobody answers in time counts as approved, or as denied
(docs/specs/m4-8-architectural-request-agent.md, "What code checks").

`silence_meaning` is the one rule, for every agent that reads such a
sentence. It reads words and not sense, and a doubt says nothing: whatever
it cannot tell is `other`, and nothing is then said of what silence does.

This module imports no model client and nothing that does. It reads no
database.
"""

import re
from typing import Literal

from agents.quoting import one_spaced, sentence_bounds

Meaning = Literal["approved", "denied", "other"]

# The words of result: what a request comes to is said after one of them.
RESULTS = (("treated", "as"), ("deemed",), ("considered",), ("counts", "as"))

# The words of each side. Those of denial are written out, since "dense" and
# "density" begin as "denied" does.
APPROVED_BEGINNINGS = ("approv", "grant")
APPROVED_WORDS = frozenset({"consent"})
DENIED_WORDS = frozenset(
    {
        *("deny", "denies", "denied", "denying", "denial", "denials"),
        *("disapprove", "disapproves", "disapproved", "disapproving"),
        *("disapproval", "disapprovals"),
        *("refuse", "refuses", "refused", "refusing", "refusal", "refusals"),
        *("reject", "rejects", "rejected", "rejecting", "rejection", "rejections"),
    }
)

# How many words before a word, or after it, a "not" is looked for in.
REACH = 3
# The spec names the first three. The others say the same, and each of them
# can only make a meaning `other`.
NOT_WORDS = frozenset({"not", "no", "never", "cannot", "nor", "neither", "nothing"})
# What takes a side back where it stands just before it: "deemed to have
# withheld consent", "deemed made without approval".
WITHHELD_WORDS = frozenset({"withhold", "withholds", "withheld", "withholding"})
LACKING_WORDS = WITHHELD_WORDS | {"without", "lack", "lacks", "lacked", "lacking"}
FAILING_WORDS = frozenset({"fail", "fails", "failed", "failing", "failure"})
# What a sentence says of all of them when "no" stands before one: "No
# request shall be deemed approved". "No answer" and "no decision" are not
# among them, since they say that nobody answered.
NONE_OF_THEM = frozenset(
    {
        *("request", "requests", "application", "applications", "submission"),
        *("plan", "plans", "proposal", "change", "failure", "silence"),
        *("inaction", "delay", "lapse"),
    }
)
# What binds or takes back a side after its word: "deemed approved only when
# the committee so states", "deemed approved in no case".
BINDING_WORDS = frozenset({"only", "unless", "except"})
# The same for a condition that is said after the side, in its sentence:
# "deemed approved, provided the owner has given a second notice". One that
# comes first, as in "if nobody answers, it is deemed approved", binds
# nothing here.
CONDITION_WORDS = frozenset({"if", "provided", "providing", "subject"})
# What says, before a side, that it is still to come: "resubmitted for
# approval", "pending until the Board grants approval".
STILL_TO_COME = frozenset(
    {
        *("for", "pending", "until", "till", "subject"),
        *("require", "requires", "required", "requiring", "need", "needs"),
        *("await", "awaits", "awaiting"),
    }
)
# What follows "pending" where it says how the request stands, and not what
# it waits for: "a request that is still pending has the consent of the Board".
AFTER_A_STATE = frozenset({"has", "have", "is", "are", "shall", "will"})
NO_OCCASIONS = frozenset(
    {"case", "cases", "event", "events", "circumstance", "circumstances"}
)
MODALS = frozenset(
    {"shall", "will", "may", "must", "can", "could", "should", "would", "cannot"}
)

# A word, with what an apostrophe or a hyphen joins to it: "non-approval" is
# one word, and no word of approval.
_WORD = re.compile(r"\w+(?:['’\-\u2010\u2011]\w+)*")
_CLAUSE_MARKS = re.compile(r"[,;:]")


def _is_not(word: str) -> bool:
    return word in NOT_WORDS or word.replace("’", "'").endswith("n't")


def _side(word: str) -> Meaning | None:
    """The side a word is of, or None."""
    if word in DENIED_WORDS:
        return "denied"
    if word in APPROVED_WORDS or word.startswith(APPROVED_BEGINNINGS):
        return "approved"
    return None


class _Quotation:
    """A quotation as its words in lower case, each with the place of its
    sentence and of its clause."""

    def __init__(self, quotation: str) -> None:
        text = one_spaced(quotation)
        ends = sorted(sentence_bounds(text)[1])
        found = list(_WORD.finditer(text))
        self.words = [word.group().lower() for word in found]
        self.sentences = [sum(end <= word.start() for end in ends) for word in found]
        marks = [mark.start() for mark in _CLAUSE_MARKS.finditer(text)]
        self.clauses = [sum(mark < word.start() for mark in marks) for word in found]

    def results(self) -> list[int]:
        """The place after each word of result."""
        return [
            place + len(result)
            for place in range(len(self.words))
            for result in RESULTS
            if tuple(self.words[place : place + len(result)]) == result
        ]

    def sentence_end(self, place: int) -> int:
        """The place after the last word of the sentence that holds the word
        before `place`."""
        sentence = self.sentences[place - 1]
        return place + sum(one == sentence for one in self.sentences[place:])

    def is_denied_before(self, place: int) -> bool:
        """Whether what stands before a word takes it back: a "not" within
        the three words before it; "shall not, by itself, be deemed" and "in
        no event shall silence be deemed", where the word that rules the
        "be" is further away; or "no request shall be deemed"."""
        if any(map(_is_not, self.words[max(0, place - REACH) : place])):
            return True
        sentence, clause = self.sentences[place], self.clauses[place]
        before = [at for at in range(place) if self.sentences[at] == sentence]
        for at in before:
            if (
                self.words[at] == "no"
                and self.clauses[at] == clause
                and self.words[at + 1] in NONE_OF_THEM
            ):
                return True
        if "be" not in self.words[max(0, place - 2) : place]:
            return False
        ruling = next((at for at in reversed(before) if self.words[at] in MODALS), None)
        if ruling is None:
            return False
        return (
            self.words[ruling] == "cannot"
            or _is_not(self.words[ruling + 1])
            or (ruling - 2 in before and self.words[ruling - 2] == "no")
        )

    def is_bound_after(self, place: int, end: int) -> bool:
        """Whether a word that follows, up to `end`, binds or takes back the
        word at `place`."""
        for at in range(place + 1, end):
            if self.words[at] in BINDING_WORDS or self.is_condition(at, place):
                return True
            if self.words[at] != "no":
                continue
            if self.words[at - 1] == "under":
                return True
            if self.words[at - 1] == "in" and not NO_OCCASIONS.isdisjoint(
                self.words[at + 1 : at + 2]
            ):
                return True
        return False

    def is_condition(self, at: int, place: int) -> bool:
        """Whether the word at `at` begins a condition of the side at
        `place`. "As provided in this article", "as if" and "if any" are
        none."""
        return (
            self.words[at] in CONDITION_WORDS
            and self.sentences[at] == self.sentences[place]
            and self.words[at - 1] != "as"
            and self.words[at : at + 2] != ["if", "any"]
        )

    def is_to_come(self, start: int, place: int) -> bool:
        """Whether a word from `start` on says that the side at `place` is
        still to come."""
        return any(
            self.words[at] in STILL_TO_COME
            and not (
                self.words[at] == "pending" and self.words[at + 1] in AFTER_A_STATE
            )
            for at in range(start, place)
        )

    def meaning(self, start: int, end: int, *, after_result: bool) -> Meaning | None:
        """What the words from `start` to `end` say, or None where no word
        of either side stands among them."""
        sides: set[Meaning] = set()
        doubt = False
        for place in range(start, end):
            side = _side(self.words[place])
            if side is None:
                continue
            sides.add(side)
            near = self.words[max(start, place - REACH) : place]
            doubt |= self.is_denied_before(place) or self.is_bound_after(place, end)
            doubt |= any(word in LACKING_WORDS for word in near)
            # After a word of result all of what comes before the side is
            # looked at. With none the words before may be the silence
            # itself: "if nobody answers for 45 days, it is approved".
            leading = start if after_result else max(start, place - REACH)
            doubt |= self.is_to_come(leading, place)
            # "Fails to approve".
            doubt |= near[-1:] == ["to"] and not FAILING_WORDS.isdisjoint(near[-2:-1])
            if not after_result:
                then = self.words[place + 1 : place + 1 + REACH]
                doubt |= any(_is_not(word) or word in WITHHELD_WORDS for word in then)
        if not sides:
            return None
        return "other" if doubt or len(sides) > 1 else sides.pop()


def silence_meaning(quotation: str) -> Meaning:
    """What a quotation says becomes of a request nobody answers in time.

    Where it holds a word of result ("treated as", "deemed", "considered",
    "counts as"), only the words from there to the end of that sentence are
    looked at, and otherwise all of it. Of several words of result each is
    read; one that no word of either side follows is passed over, and two
    that differ make it `other`. A side is taken only where those words hold
    a word of it and none of the other, and no "not" stands within the three
    words before that word or before the word of result, or, with no word of
    result, within the three after it. The words "no request", a "not"
    further away that rules the "be", and "withheld", "without" and "fails
    to" just before a side make it `other` as well, and so do "only",
    "unless", "except", "in no case" and "under no" anywhere after it, and
    "if", "provided" and "subject to" after it in its sentence. So do words
    before it that say it is still to come: "for", "pending", "until",
    "require", "await".

    A true sentence whose condition comes last is lost too: "deemed approved
    if nobody answers". No word tells it from "deemed approved if the owner
    gives a second notice".

    Two kinds of true sentence are lost to the three words before the word
    of result, and give `other` though they say what silence does: "a request
    it does not decide is deemed approved" and "a request left with no answer
    is deemed approved". A person then reads the sentence. The rule is kept,
    since a wrong meaning costs more than a missing one."""
    read = _Quotation(quotation)
    results = read.results()
    if not results:
        return read.meaning(0, len(read.words), after_result=False) or "other"
    meanings: set[Meaning] = set()
    for start in results:
        made = read.meaning(start, read.sentence_end(start), after_result=True)
        if made is None:
            continue
        # The word of result itself: one word, or two with "as".
        first = start - (2 if read.words[start - 1] == "as" else 1)
        meanings.add("other" if read.is_denied_before(first) else made)
    return meanings.pop() if len(meanings) == 1 else "other"

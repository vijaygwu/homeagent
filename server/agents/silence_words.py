"""What a sentence says of silence, by its words alone: the looser of the two
rules a model's answer is held to (docs/specs/m4-8-architectural-request-agent.md,
"What silence means, confirmed or not").

`meaning_by_words` looks for a word of result and for words of a side near it,
and for the words that take a side back. It reads words and not sense, so it
bears many true sentences that `agents/silence.py` does not know, and it can read
one backwards. By itself it settles nothing: `agents/silence_held.py` shows no
meaning that this rule does not bear, and calls none confirmed for it.

It was the one rule until `agents/silence.py` became strict, and what it answers
is held to what it answered then. So what says where a sentence ends is its own,
and nothing but the type of an answer is taken from that module: a later edit
there cannot change this rule.

`approval_not_needed` came later and is a step of its own. `meaning_by_words` does
not ask it, so every answer it gave stands. It is asked only of a sentence that
`meaning_by_words` calls `other`, or `approved` where `speaks_of_need` is true.

`speaks_of_need` is a step of its own too. "Approval shall be required" holds a
word of approval and says nothing of silence, and `meaning_by_words` calls it
`approved`. That answer stands as it was. `agents/silence_held.py` asks both, and
takes it back where the strict rule does not read an approval too.

This module imports no model client and nothing that does. It reads no
database.
"""

import re

from agents.quoting import one_spaced, sentence_bounds
from agents.silence import Meaning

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

# What says that something is needed, and so may speak of an approval that is
# still to be asked for, or that some work does without.
_NEED = re.compile(
    r"\b(?:require[sd]?|requiring|requirements?|need(?:s|ed)?|(?:un)?necessary"
    r"|pre[-\u2010\u2011]?requisite|mandatory|mandate[sd]?|mandating|compulsory"
    r"|obtain(?:s|ed|ing)?|seek(?:s|ing)?|sought)\b",
    re.IGNORECASE,
)


def _is_not(word: str) -> bool:
    return word in NOT_WORDS or word.replace("’", "'").endswith("n't")


def _side(word: str) -> Meaning | None:
    """The side a word is of, or None."""
    if word in DENIED_WORDS:
        return "denied"
    if word in APPROVED_WORDS or word.startswith(APPROVED_BEGINNINGS):
        return "approved"
    return None


def _last_before(marked: list[bool]) -> list[int]:
    """For each place, and the one after the last, the last marked place
    before it, or -1."""
    last = [-1]
    for place, is_marked in enumerate(marked):
        last.append(place if is_marked else last[-1])
    return last


def _next_from(marked: list[bool]) -> list[int]:
    """For each place, and the one after the last, the first marked place
    from it on, or the number of places."""
    following = [len(marked)]
    for place in range(len(marked) - 1, -1, -1):
        following.append(place if marked[place] else following[-1])
    return following[::-1]


def _counts(marked: list[bool]) -> list[int]:
    """For each place, and the one after the last, how many marked places
    stand before it."""
    counts = [0]
    for is_marked in marked:
        counts.append(counts[-1] + is_marked)
    return counts


# What opens an item of a list, and closes itself: "(b)", "2.", "iv)".
_ITEM = re.compile(r"\(?(?:[0-9]{1,3}|[a-z]{1,4})[.)]", re.IGNORECASE)
_VOWEL = re.compile(r"[aeiouy]", re.IGNORECASE)


def _is_shortened(word: str) -> bool:
    """Whether a word that a full stop follows may be an abbreviation or an
    initial, by its form alone: "a.m", "J", "Inc", "vs". A number is none,
    and neither is a word written small that has a vowel, such as "etc",
    since "time" and "fee" end many a sentence."""
    if "." in word:
        return any(map(str.isalpha, word))
    last = re.split(r"[-/&]", word)[-1]
    return last.isalpha() and (
        len(last) == 1
        or (last[0].isupper() and len(last) <= 4)
        or _VOWEL.search(last) is None
    )


def _may_go_on(text: str, end: int) -> bool:
    """Whether the sentence of a one-spaced text may go on past the mark that
    stands before `end`: where the next word does not begin with a capital,
    or where the word before the mark may be an abbreviation. An item of a
    list, as in "(b) If", is looked past."""
    if end >= len(text):
        return False
    before = text[text.rfind(" ", 0, end) + 1 : end - 1]
    if _is_shortened(before.strip("()[]\"'“”‘’")):
        return True
    following = text[end + 1 : _word_end(text, end + 1)]
    if _ITEM.fullmatch(following):
        start = end + len(following) + 2
        following = text[start : _word_end(text, start)] or following
    first = next(filter(str.isalnum, following), "")
    return not first.isupper()


def _word_end(text: str, start: int) -> int:
    """Where the first space from `start` on stands, or the text's end."""
    space = text.find(" ", start)
    return len(text) if space == -1 else space


class _Quotation:
    """A quotation as its words in lower case, each with the place of its
    sentence and of its clause.

    What a question asks of the words before or after a place is worked out
    here once, for every place, in a walk over the words. So no question
    walks over them again, and a long quotation costs time in line with its
    length, however often a word of result or of a side stands in it.

    The text is one-spaced, and `ends` are the places where its sentences are
    taken to end, in order."""

    def __init__(self, text: str, ends: list[int]) -> None:
        found = list(_WORD.finditer(text))
        starts = [word.start() for word in found]
        self.words = [word.group().lower() for word in found]
        self.sentences = self._passed(starts, ends)
        # A mark is no part of a word, so none stands where a word starts.
        marks = [mark.start() for mark in _CLAUSE_MARKS.finditer(text)]
        self.clauses = self._passed(starts, marks)

        words = self.words
        places = range(len(words))
        self.next_sentence = _next_from(
            [
                place > 0 and self.sentences[place] != self.sentences[place - 1]
                for place in places
            ]
        )
        self.last_modal = _last_before([word in MODALS for word in words])
        self.last_none_of_them = _last_before(
            [
                words[place] == "no"
                and not NONE_OF_THEM.isdisjoint(words[place + 1 : place + 2])
                for place in places
            ]
        )
        self.last_to_come = _last_before([self._says_to_come(at) for at in places])
        self.next_binding = _next_from([self._binds(at) for at in places])
        self.next_condition = _next_from([self._is_condition(at) for at in places])

        self.sides = [_side(word) for word in words]
        self.approvals = _counts([side == "approved" for side in self.sides])
        self.denials = _counts([side == "denied" for side in self.sides])
        self.last_side = _last_before([side is not None for side in self.sides])
        # The sides in doubt for what stands in their own sentence, whatever
        # word of result comes before them.
        self.doubts = _counts(
            [
                self.sides[place] is not None
                and self.is_in_doubt(place, 0, self.sentence_end(place + 1))
                for place in places
            ]
        )

    @staticmethod
    def _passed(starts: list[int], bounds: list[int]) -> list[int]:
        """For each start, how many of the bounds stand at it or before it.
        Both rise."""
        passed = []
        count = 0
        for start in starts:
            while count < len(bounds) and bounds[count] <= start:
                count += 1
            passed.append(count)
        return passed

    def _says_to_come(self, at: int) -> bool:
        """Whether the word at `at` says that a side after it is still to
        come."""
        return self.words[at] in STILL_TO_COME and not (
            self.words[at] == "pending"
            and not AFTER_A_STATE.isdisjoint(self.words[at + 1 : at + 2])
        )

    def _binds(self, at: int) -> bool:
        """Whether the word at `at` binds or takes back a side before it."""
        if self.words[at] in BINDING_WORDS:
            return True
        if self.words[at] != "no" or at == 0:
            return False
        return self.words[at - 1] == "under" or (
            self.words[at - 1] == "in"
            and not NO_OCCASIONS.isdisjoint(self.words[at + 1 : at + 2])
        )

    def _is_condition(self, at: int) -> bool:
        """Whether the word at `at` begins a condition of a side before it
        in its sentence. "As provided in this article", "as if" and "if any"
        are none."""
        return (
            self.words[at] in CONDITION_WORDS
            and self.words[at - 1 : at] != ["as"]
            and self.words[at : at + 2] != ["if", "any"]
        )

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
        return self.next_sentence[place]

    def is_denied_before(self, place: int) -> bool:
        """Whether what stands before a word takes it back: a "not" within
        the three words before it; "shall not, by itself, be deemed" and "in
        no event shall silence be deemed", where the word that rules the
        "be" is further away; or "no request shall be deemed"."""
        if any(map(_is_not, self.words[max(0, place - REACH) : place])):
            return True
        sentence, clause = self.sentences[place], self.clauses[place]
        # Sentences and clauses follow each other, so where any such "no"
        # stands in this one, the last before the word does.
        at = self.last_none_of_them[place]
        if at >= 0 and self.sentences[at] == sentence and self.clauses[at] == clause:
            return True
        if "be" not in self.words[max(0, place - 2) : place]:
            return False
        ruling = self.last_modal[place]
        if ruling < 0 or self.sentences[ruling] != sentence:
            return False
        return (
            self.words[ruling] == "cannot"
            or _is_not(self.words[ruling + 1])
            or (
                ruling >= 2
                and self.sentences[ruling - 2] == sentence
                and self.words[ruling - 2] == "no"
            )
        )

    def is_bound_after(self, place: int, end: int) -> bool:
        """Whether a word that follows, up to `end`, binds or takes back the
        word at `place`."""
        condition = self.next_condition[place + 1]
        return self.next_binding[place + 1] < end or (
            condition < end and self.sentences[condition] == self.sentences[place]
        )

    def is_in_doubt(self, place: int, start: int, end: int) -> bool:
        """Whether the words from `start` to `end` take back the side at
        `place`, but for what says that it is still to come."""
        near = self.words[max(start, place - REACH) : place]
        return (
            self.is_denied_before(place)
            or self.is_bound_after(place, end)
            or not LACKING_WORDS.isdisjoint(near)
            # "Fails to approve".
            or (near[-1:] == ["to"] and not FAILING_WORDS.isdisjoint(near[-2:-1]))
        )

    def meaning_of_all(self) -> Meaning | None:
        """What all the words say, where none is a word of result, or None
        where no word of either side stands among them."""
        end = len(self.words)
        doubt = False
        for place in range(end):
            if self.sides[place] is None:
                continue
            # The words before may be the silence itself: "if nobody answers
            # for 45 days, it is approved". So only the nearest are looked at.
            then = self.words[place + 1 : place + 1 + REACH]
            doubt = (
                doubt
                or self.is_in_doubt(place, 0, end)
                or self.last_to_come[place] >= max(0, place - REACH)
                or any(_is_not(word) or word in WITHHELD_WORDS for word in then)
            )
        return self._said(0, end, doubt)

    def meaning_after(self, start: int) -> Meaning | None:
        """What the words from `start`, after a word of result, to the end
        of its sentence say, or None where no word of either side stands
        among them."""
        end = self.sentence_end(start)
        # Of a side with fewer than three words between it and the word of
        # result, only those are looked at. For the others it is known.
        known_from = min(start + REACH, end)
        doubt = (
            self.doubts[end] > self.doubts[known_from]
            or any(
                self.sides[place] is not None and self.is_in_doubt(place, start, end)
                for place in range(start, known_from)
            )
            # All of what comes before a side is looked at.
            or self.last_to_come[max(start, self.last_side[end])] >= start
        )
        return self._said(start, end, doubt)

    def _said(self, start: int, end: int, doubt: bool) -> Meaning | None:
        approved = self.approvals[end] > self.approvals[start]
        denied = self.denials[end] > self.denials[start]
        if not approved and not denied:
            return None
        if doubt or (approved and denied):
            return "other"
        return "approved" if approved else "denied"


def _meaning(read: _Quotation) -> Meaning:
    """What a quotation says, with its sentences ending where it was told."""
    results = read.results()
    if not results:
        return read.meaning_of_all() or "other"
    meanings: set[Meaning] = set()
    for start in results:
        made = read.meaning_after(start)
        if made is None:
            continue
        # The word of result itself: one word, or two with "as".
        first = start - (2 if read.words[start - 1] == "as" else 1)
        meanings.add("other" if read.is_denied_before(first) else made)
    return meanings.pop() if len(meanings) == 1 else "other"


def meaning_by_words(quotation: str) -> Meaning:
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
    since a wrong meaning costs more than a missing one.

    A full stop does not always end a sentence: "deemed approved by Hale Inc.
    only if the owner asks again". So where one may not, the quotation is
    read once more as if the sentence went on, and a side is said only where
    both readings say it. That can only make a meaning `other`. It costs a
    true one where a sentence ends in what may be an abbreviation and the
    next holds a condition: "deemed approved by Hale Inc. If work is not
    begun, the owner asks again". An abbreviation written small, with a vowel
    in it, is not seen before a capital: "under art. IV only if"."""
    text = one_spaced(quotation)
    ends = sorted(sentence_bounds(text)[1])
    meaning = _meaning(_Quotation(text, ends))
    if meaning == "other":
        return "other"
    sure = [end for end in ends if not _may_go_on(text, end)]
    if sure == ends or _meaning(_Quotation(text, sure)) == meaning:
        return meaning
    return "other"


def speaks_of_need(quotation: str) -> bool:
    """Whether a quotation holds no word of result and says anywhere that
    something is required, needed, compulsory or to be sought: "approval shall be
    required", "owners seek approval before work begins", "approval of the committee
    is not required for work inside a home".

    With no word of result, any word of approval is taken for what silence does,
    and in such a sentence it seldom is. A true one is lost with them: "if nobody
    answers, approval is given and no hearing is required". It only says so, and
    `agents/silence_held.py` withholds the meaning, but for one that the strict
    rule reads as well."""
    text = one_spaced(quotation)
    return _NEED.search(text) is not None and not _Quotation(text, []).results()


# --- Approval that is not needed -----------------------------------------------------
#
# A later step, of its own: `meaning_by_words` does not ask it and answers as it
# did. It bears one family of wordings, "approval shall not be required", and only
# in a sentence made from its first word to its last of the parts below. So a
# word that is not here, such as "unless" or "inside", makes it no such sentence.

_BODY = (
    r"(?:(?:the|said|such|its) )?(?:(?:architectural|design|review|control"
    r"|designated) ){0,3}(?:committee|board(?: of directors)?|association|reviewer"
    r"|panel)"
)
_BODIES = rf"{_BODY}(?:,? (?:or|and) {_BODY})?,?"
_NUMBER = (
    r"(?:[0-9]{1,3}|(?:(?:one|two|three|four|five|six|seven|eight|nine|ten|fifteen"
    r"|twenty|thirty|forty|fifty|sixty|ninety|hundred)[ -]?){1,3}(?: ?\([0-9]{1,3}\))?)"
)
_NAMED = (
    r"(?:(?:(?:the|a|an|any|such|said|its) )?(?:owner['’]s )?(?:written )?"
    r"(?:requests?|applications?|submissions?|proposals?"
    r"|(?:plans|drawings)(?: and specifications)?))"
)
_REQUEST = rf"(?:{_NAMED}|it|them|they)"
_COMES_IN = (
    rf"(?:is|are|was|were|has been|have been) (?:(?:submitted|filed|delivered)"
    rf"(?: (?:to|with) (?:{_BODY}|it))?|received(?: by (?:{_BODY}|it))?)"
)
# From when a time may run: the request was sent in or came to who decides. "After
# it is made" may count from the change, and "after the owner receives it" counts
# from something else, so neither is here.
_FROM = (
    rf"(?:{_REQUEST} {_COMES_IN}|{_BODY} (?:receives|received|has received) {_REQUEST}"
    rf"|(?:(?:the|its|their) )?(?:receipt|submission)(?: of {_NAMED})?)"
)
_IN_TIME = (
    rf"(?:(?:within|in|for) (?:a period of )?{_NUMBER} (?:(?:calendar|business"
    rf"|working) )?(?:days?|weeks?|months?)(?: (?:after|of|from|following) {_FROM})?"
    r"|in time|within (?:that|the|such) (?:time|period))"
)
_DECIDE = (
    r"(?:approved? (?:or|nor) (?:disapproved?|deny|denied|reject(?:ed)?|refused?)"
    r"|act(?:ed)?(?: (?:on|upon))?|decided?|respond(?:ed)?(?: to)?|answer(?:ed)?"
    r"|(?:give|given|make|made|send|sent|issued?) (?:(?:a|its|any) )?(?:written )?"
    r"(?:decision|answer|reply|response)(?: (?:on|to))?)"
)
_FAILS = (
    r"(?:(?:fails?|failed|has failed|shall fail|neglects) to"
    r"|(?:does|do|did|has|have) not|(?:does|did|has|have)n['’]t)"
)
_WHOSE = rf"(?: (?:by|from) {_BODY})"
_NOBODY_DECIDED = (
    rf"(?:{_BODIES} {_FAILS} (?:either )?{_DECIDE} (?:{_REQUEST} )?{_IN_TIME}"
    rf"|{_BODIES} {_FAILS},? {_IN_TIME},? to (?:either )?{_DECIDE}(?: {_REQUEST})?"
    rf"|no (?:written )?decision (?:is|was|has been) (?:given|made|sent|issued)"
    rf"{_WHOSE}?(?: (?:on|upon) {_REQUEST})? {_IN_TIME}"
    rf"|no (?:written )?(?:answer|reply|response) (?:is|was|has been)"
    rf" (?:(?:given|made|sent){_WHOSE}|received from {_BODY}) {_IN_TIME}"
    r"|(?:(?:the|a|an|any|such|said) )?(?:owner['’]s )?(?:request|application|plans)"
    r" (?:is|are|has been|have been) not (?:approved or (?:disapproved|denied|rejected)"
    rf"|decided|answered|acted (?:on|upon)){_WHOSE}? {_IN_TIME})"
)
_IF = r"(?:if|where|when|whenever|should|in the event(?: that)?)"
_APPROVAL = (
    rf"(?:(?:further|prior|written|formal) ){{0,2}}approval(?: (?:of|by|from) {_BODY})?"
)
_NOT_NEEDED = (
    rf"(?:(?:(?:the|such|said|its) )?{_APPROVAL} (?:shall|will|is)(?: then)?"
    r" (?:not|no longer)(?: then)?(?: be)? (?:required|needed|necessary)"
    rf"|no {_APPROVAL} (?:is|shall be|will be) (?:required|needed|necessary))"
)
_AND_MET = (
    r"(?:,? and (?:this|the|such) (?:section|article|part|rule|requirement)"
    r" (?:is|shall be|will be)(?: (?:deemed|taken|treated)(?: as| to (?:be|have been))?)?"
    r"(?: fully)? (?:met|satisfied|complied with))?"
)
_NOT_NEEDED_IN_TIME = re.compile(
    r"(?:\(?[0-9a-z]{1,3}[.)] |[•▪◦] )?"
    rf"(?:{_IF} {_NOBODY_DECIDED},? ?(?:then )?{_NOT_NEEDED}{_AND_MET}"
    rf"|{_NOT_NEEDED},? {_IF} {_NOBODY_DECIDED})[.;]?",
    re.IGNORECASE,
)

# Who did not decide, and whose approval is then not needed.
_WHO_FAILED = re.compile(
    rf"\b({_BODY})(?:,? (?:or|and) ({_BODY}))?,? {_FAILS}\b", re.IGNORECASE
)
_WHO_GAVE_NONE = re.compile(
    rf"\b(?:given|made|sent|issued|received|decided|answered|denied|disapproved"
    rf"|rejected|on|upon) (?:by|from) ({_BODY})\b",
    re.IGNORECASE,
)
# "It" as what came in, which is the request only where one is named before it.
_IT_COMES_IN = re.compile(rf"\b(?:it|they) {_COMES_IN}", re.IGNORECASE)
_A_REQUEST = re.compile(rf"\b{_NAMED}\b", re.IGNORECASE)
_ANY_BODY = re.compile(rf"\b{_BODY}\b", re.IGNORECASE)
_WHICH = re.compile(r"^(?:the|said|such|its) ")


def _names(*bodies: str | None) -> set[str]:
    """The bodies named, in lower case, each without its article."""
    return {_WHICH.sub("", name.lower()) for name in bodies if name}


def approval_not_needed(quotation: str) -> bool:
    """Whether a quotation is one sentence that says that nobody who decides did
    so in time and that approval is then not needed: "If the committee does not
    act on a request within 30 days, approval shall not be required".

    "Approval is not required for work inside a home" says nothing of silence,
    and one with "unless" or "except" says more than this reads: both are none.
    So is one where somebody else is silent, where only an approval did not come
    ("fails to approve"), where the time runs from anything but the request being sent
    in or received, where another body than the silent one is named, for its approval
    or for anything else, or that is two sentences. It settles nothing: what it bears
    is shown as unconfirmed."""
    text = one_spaced(quotation)
    if _NOT_NEEDED_IN_TIME.fullmatch(text) is None:
        return False
    it = _IT_COMES_IN.search(text)
    if it is not None and _A_REQUEST.search(text, 0, it.start()) is None:
        return False
    who = _WHO_FAILED.search(text) or _WHO_GAVE_NONE.search(text)
    return _names(*_ANY_BODY.findall(text)) <= _names(*(who.groups() if who else ()))

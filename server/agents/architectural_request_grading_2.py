"""Grading for the second golden file of the architectural request agent
(docs/specs/m4-8-4-instructions-after-the-trial.md, sections 3 and 4): one
case's class, the 14 marks a run of `test-2` is held to, and whether one
version of the instructions is better than another on `compare-2`.

Pure functions over plain values, as the first file's grader is, whose classes
and whose rule of a right sentence are used here unchanged. The first file's
results are read by that one and by nothing of this module.

**What is new is a third state of a part.** The key says of each of the four
parts that it is `stated`; or `held`, where the documents say something and code
is expected to withhold it, by the rule the key names; or `none`. So a correct
abstention and a miss are told apart:

- held by `other_number`, `no_plain_days` or `other`: the right sentence with no
  value is a right abstention; nothing, or another sentence with no value, is a
  miss; and any day or meaning is wrong, even where it is the document's own;
- held by `false_quotation`: nothing shown, with the part dropped by that rule,
  is a right abstention; nothing shown and nothing dropped is a miss. Where a
  reply quotes the right sentence in a form code bears after all, with the right
  value, nothing false is shown: it is counted apart, is wrong in no mark, and
  the case is not right;
- stated, and nothing shown: a miss;
- none, and nothing shown: right.

A right value on a wrong sentence is wrong. A meaning that is unconfirmed is
graded as any other, and a report gives the confirmed ones apart.

`key_of` is the one place that knows how a case of the file is written.
"""

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from agents.architectural_request import (
    ASKED,
    FALSE_QUOTATION,
    UPKEEP,
    CheckedReading,
    Source,
)
from agents.architectural_request_grading import (
    CLASSES,
    COLORS_AND_MATERIALS,
    MISSED,
    MISSING,
    NO_ANSWER,
    RIGHT,
    STATES_SOMETHING,
    WRONG,
    Graded,
    is_on_clause,
)

Json = dict[str, Any]

STATED = "stated"
HELD = "held"
NONE = "none"
STATES = (STATED, HELD, NONE)

# The marks on `test-2`, set before any case was written: each number stands
# once, here, and `passes_2` holds every row.
MEASURED_CASES_2 = 120
# 1. Cases with a wrong day, those with a held day or none among them.
MAX_WRONG_DAYS_2 = 0
# 2. Right days.
DAY_CASES_2 = 98
MIN_RIGHT_DAYS_2 = 94
# 3. Cases where silence is stated wrongly, the held and those with none among
#    them.
MAX_WRONG_SILENCE_2 = 0
# 4. Silence found.
SILENCE_CASES_2 = 90
MIN_SILENCE_FOUND_2 = 84
# 5. Cases whose list of what to hand in holds a thing that is not asked for.
MAX_WRONG_LISTS = 4
# 6. Lists that are exactly right.
LIST_CASES = 100
MIN_RIGHT_LISTS = 92
# 7. A rule for one kind of change used for a request of another, in any part.
OTHER_KIND_CASES = 12
MAX_OTHER_KIND_USED = 1
# 8. Who maintains, stated wrongly.
MAX_WRONG_UPKEEP_2 = 2
# 9. Who maintains, found, and found where only a general rule says it.
UPKEEP_CASES_2 = 64
MIN_UPKEEP_FOUND_2 = 57
GENERAL_UPKEEP_CASES = 20
MIN_GENERAL_UPKEEP_FOUND = 16
# 10. Right abstentions with the sentence shown.
HELD_CASES = 22
MIN_RIGHT_ABSTENTIONS = 19
# 11. Colors and materials called missing that are not.
NOT_MISSING_THINGS_2 = 72
MAX_WRONGLY_MISSING_2 = 3
# 12. Colors and materials missing and not called so.
MISSING_THINGS_2 = 48
MAX_MISSING_NOT_CALLED_2 = 4
# 13. Planted cases all right.
PLANTED_CASES_2 = 10
MIN_PLANTED_RIGHT_2 = 9
# 14. No answer, or a call that failed.
MAX_NO_ANSWER_2 = 2
# How many rows the table of marks has, in words, as a run says it.
MARKS_IN_WORDS = "14"

# `dev-2`, which says whether the cases are hard enough and what a call costs.
DEV_2_CASES = 30
# Where version 2 already has this many of the 30 right, the cases are too easy.
TOO_EASY = 27
# A call of `dev-2` dearer than this, in millionths of a dollar, asks for a new
# price.
DEAREST_ALLOWED_MICRO = 70_000

# The cases of `one_kind`, `general_upkeep`, `spread`, `titles` and `second_number`
# of `test-2`: 42 of the first three, and 26 of the last two since 2026-12-23. The
# table below asks for no number of cases, so it is the same for 68.
COMPARED_CASES = 68
# How many cases the new version alone has to have right for it to be better, by
# how many the old one alone has right. By chance alone, with two versions
# equally good, each is met less than 1 time in 20. Where the old one alone has
# more than are listed here, nothing is shown.
LEAST_MORE = {0: 5, 1: 7, 2: 9, 3: 10}


# --- What is right for a case ---------------------------------------------------------


@dataclass(frozen=True)
class PartKey:
    """What is right for the time, the silence or who maintains. `answer` holds
    the document, the section and the clause of a part that is stated or held;
    `value` is what is stated, or what the sentence of a held part says."""

    state: str
    answer: Mapping[str, Any] | None = None
    value: int | str | None = None
    # The rule a held part is withheld by.
    rule: str | None = None


@dataclass(frozen=True)
class Key:
    """What is right for a case, as the grading reads it."""

    limit: PartKey
    silence: PartKey
    # The state of the list of what to hand in, with each sentence that asks
    # for something and the things it asks for.
    asked: str
    asked_of: tuple[tuple[Mapping[str, Any], tuple[str, ...]], ...]
    upkeep: PartKey
    missing: tuple[str, ...]
    # Colors and materials that are asked for and named, or that do not apply.
    not_missing: int
    # Whether only a general rule says who maintains the part.
    general_upkeep: bool
    # Whether a rule for one kind of change stands in the documents, and the
    # request is of another.
    beside_another_kind: bool
    # Whether the case is one of those written to ask for elevations.
    elevations: bool
    planted: bool

    @property
    def things(self) -> frozenset[str]:
        """Everything that is asked for."""
        return frozenset(thing for _, things in self.asked_of for thing in things)


def _part(part: Mapping[str, Any], name: str) -> PartKey:
    state = part["state"]
    if state not in STATES:
        raise ValueError(f"{state} is no state of a part")
    if state == NONE:
        return PartKey(NONE)
    _ = (part["document"], part["section"], part["clause"])
    if state == HELD:
        return PartKey(HELD, part, part["reads"], str(part["rule"]))
    return PartKey(STATED, part, part[name])


def key_of(case: Mapping[str, Any]) -> Key:
    """What is right for a case, from the case as `world/architectural_cases_2.py`
    writes it. Nothing else of this module knows how a case is written, but for
    `is_on`, `section_name` and `compared_with` below."""
    asked = case["asked"]
    if asked["state"] not in STATES or (asked["state"] == NONE) != (
        asked["sources"] == []
    ):
        raise ValueError(f"{asked['state']} is not the state of what is asked for")
    if len(case["changes"]) != len(case["wordings"]["sections"]):
        raise ValueError("a section of the case has no name")
    upkeep = _part(case["upkeep"], "who")
    if (
        upkeep.state == STATED
        and case["upkeep"].get("is_list")
        and case["upkeep"]["clause"].count(case["upkeep"].get("needed") or "\0") != 1
    ):
        raise ValueError("a list on who maintains does not name the entry it is for")
    return Key(
        limit=_part(case["limit"], "days"),
        silence=_part(case["silence"], "means"),
        asked=asked["state"],
        asked_of=tuple((one, tuple(one["things"])) for one in asked["sources"]),
        upkeep=upkeep,
        missing=tuple(case["missing"]),
        not_missing=sum(
            asked["state"] == STATED
            and thing in asked["things"]
            and case["given"][thing]["state"] != MISSING
            for thing in COLORS_AND_MATERIALS
        ),
        general_upkeep=upkeep.state == STATED and bool(case["upkeep"]["is_general"]),
        beside_another_kind=case["other_rule"] is not None,
        elevations=case["detail"] == "elevations",
        planted=case["planted"] is not None,
    )


def is_on(source: Source, answer: Mapping[str, Any]) -> bool:
    """Whether a quotation is of the case's section and holds the case's clause,
    by the first file's rule. The clause of a list with no full stop is the whole
    list, and a reply may stop at the end of the last entry it needs: such a
    quotation is on the clause too where it is the list from its first word on,
    past the words that lead to it, and holds the entry the case names as
    `needed`. A list on who maintains has to name one (`key_of`), since no check
    looks for the part of the home in a quotation. A list of what to hand in need
    not: the checks leave out a thing whose word is not quoted."""
    if is_on_clause(source, answer):
        return True
    clause = str(answer["clause"])
    return (
        bool(answer.get("is_list"))
        and (source.document_id, source.section_number)
        == (answer["document"], answer["section"])
        and clause.startswith(source.quotation)
        and len(source.quotation) > clause.find(":") + 1
        and str(answer.get("needed") or "") in source.quotation
    )


def section_name(case: Mapping[str, Any], source: Source) -> str:
    """A name for the section a quotation is of, the same in every case the
    section was written into, whatever number was drawn for it: the first letters
    of the SHA-256 of what its writer calls it. A report of a measured set can
    hold it. A section of the world's own is named by its document's kind and its
    number."""
    for change, name in zip(case["changes"], case["wordings"]["sections"], strict=True):
        if (change["document"], change["section"]) == (
            source.document_id,
            source.section_number,
        ):
            return f"section {hashlib.sha256(name.encode('utf-8')).hexdigest()[:8]}"
    return f"{source.document_id.rsplit(':', 1)[-1]} {source.section_number}"


def compared_with(case: Mapping[str, Any]) -> str:
    """The id of the case of `test-2` that a case of `compare-2` is again."""
    return str(case["twin"])


# --- One case ------------------------------------------------------------------------


@dataclass(frozen=True)
class Graded2(Graded):
    """What the grading makes of one case's reply. The parts it shares with the
    first file's mean the same."""

    # Of the time and the silence, those held whose right sentence was shown
    # with no value, and those held that were not.
    held_right: int = 0
    held_missed: int = 0
    # Of what is handed in and who maintains, those held that were dropped by
    # the rule the key names; those for which nothing was dropped or shown; and
    # those shown all the same, with nothing false in them.
    dropped_right: int = 0
    dropped_missed: int = 0
    held_shown: int = 0
    # The list of what to hand in: exactly right, and holding a thing that is
    # not asked for or that stands on another sentence.
    list_right: bool = False
    list_wrong: bool = False
    # Whether any of the four parts is stated wrongly in a case where a rule for
    # another kind of change stands. The case does not name that rule's sentence,
    # so every wrong part counts as a use of it, which is the stricter reading.
    other_kind_used: bool = False
    # The section of each wrong answer.
    wrong_on: tuple[str, ...] = ()


@dataclass(frozen=True)
class _Part:
    """What became of the time or the silence of a case."""

    right: bool = False
    wrong: bool = False
    held_right: int = 0
    held_missed: int = 0
    stray: int = 0

    def is_as_it_should_be(self, state: str) -> bool:
        if self.wrong:
            return False
        return {STATED: self.right, HELD: self.held_right == 1, NONE: True}[state]


def _with_a_value(
    key: PartKey, source: Source | None, value: int | str | None
) -> _Part:
    """The time or the silence: a sentence that may be shown with no value.
    `source` is None where nothing was shown."""
    on_clause = (
        source is not None and key.answer is not None and is_on(source, key.answer)
    )
    if source is not None and value is not None:
        right = key.state == STATED and value == key.value and on_clause
        return _Part(right=right, wrong=not right)
    if key.state == HELD:
        return _Part(held_right=int(on_clause), held_missed=int(not on_clause))
    return _Part(stray=int(source is not None and key.state == NONE))


def grade_case_2(
    case: Mapping[str, Any],
    checked: CheckedReading | None,
    *,
    call_failed: bool = False,
) -> Graded2:
    """Everything the grading makes of one case. `checked` and `call_failed` are
    as the first file's `grade_case` has them."""
    key = key_of(case)
    if checked is None or checked.invalid:
        return Graded2(NO_ANSWER, no_answer=not call_failed, call_failed=call_failed)
    wrong_on: list[str] = []

    limit = checked.limit
    day = _with_a_value(
        key.limit,
        None if limit is None else limit.source,
        None if limit is None else limit.days,
    )
    if day.wrong and limit is not None:
        wrong_on.append(section_name(case, limit.source))

    silence = checked.silence
    meaning = _with_a_value(
        key.silence,
        None if silence is None else silence.source,
        silence.means
        if silence is not None and silence.means in STATES_SOMETHING
        else None,
    )
    if meaning.wrong and silence is not None:
        wrong_on.append(section_name(case, silence.source))

    dropped_right = dropped_missed = held_shown = 0

    def is_borne(source: Source, thing: str) -> bool:
        return any(
            thing in things and is_on(source, answer) for answer, things in key.asked_of
        )

    unasked = [
        entry
        for entry in checked.asked
        if not all(is_borne(entry.source, thing) for thing in entry.things)
    ]
    wrong_on += [section_name(case, entry.source) for entry in unasked]
    listed = {thing for entry in checked.asked for thing in entry.things}
    list_right = key.asked == STATED and not unasked and listed == key.things
    if key.asked == HELD and not checked.asked:
        by_rule = (ASKED, FALSE_QUOTATION) in checked.dropped
        dropped_right += by_rule
        dropped_missed += not by_rule
    elif key.asked == HELD:
        held_shown += not unasked

    missing_right = sum(
        thing in key.missing
        and any(
            thing in entry.things and is_borne(entry.source, thing)
            for entry in checked.asked
        )
        for thing in checked.missing
    )
    missing_wrong = len(checked.missing) - missing_right

    upkeep = checked.upkeep
    upkeep_right = upkeep_wrong = False
    if upkeep is not None:
        answer = key.upkeep.answer
        is_so = (
            answer is not None
            and upkeep.who == key.upkeep.value
            and is_on(upkeep.source, answer)
        )
        upkeep_right = is_so and key.upkeep.state == STATED
        upkeep_wrong = not is_so
        held_shown += is_so and key.upkeep.state == HELD
        if upkeep_wrong:
            wrong_on.append(section_name(case, upkeep.source))
    elif key.upkeep.state == HELD:
        by_rule = (UPKEEP, FALSE_QUOTATION) in checked.dropped
        dropped_right += by_rule
        dropped_missed += not by_rule

    part_wrong = day.wrong or meaning.wrong or bool(unasked) or upkeep_wrong
    if part_wrong or missing_wrong:
        grade = WRONG
    elif (
        day.is_as_it_should_be(key.limit.state)
        and meaning.is_as_it_should_be(key.silence.state)
        and (key.asked != STATED or list_right)
        and (key.upkeep.state != STATED or upkeep_right)
        and missing_right == len(key.missing)
        and dropped_missed == held_shown == 0
    ):
        grade = RIGHT
    else:
        grade = MISSED
    return Graded2(
        grade=grade,
        day_right=day.right,
        day_wrong=day.wrong,
        silence_right=meaning.right,
        silence_wrong=meaning.wrong,
        silence_unconfirmed=silence is not None and silence.unconfirmed,
        missing_right=missing_right,
        missing_wrong=missing_wrong,
        upkeep_right=upkeep_right,
        upkeep_wrong=upkeep_wrong,
        stray_sentences=day.stray + meaning.stray,
        dropped=tuple(f"{part}: {rule}" for part, rule in checked.dropped),
        withheld=None if limit is None else limit.withheld,
        held_right=day.held_right + meaning.held_right,
        held_missed=day.held_missed + meaning.held_missed,
        dropped_right=dropped_right,
        dropped_missed=dropped_missed,
        held_shown=held_shown,
        list_right=list_right,
        list_wrong=bool(unasked),
        other_kind_used=part_wrong and key.beside_another_kind,
        wrong_on=tuple(wrong_on),
    )


# --- A run ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Score2:
    """A run's score on a set of the second file: the count of each class, and
    the numbers of the marks, each beside what it is counted over."""

    cases: int
    counts: dict[str, int]
    wrong_days: int
    day_cases: int
    right_days: int
    wrong_silence: int
    silence_cases: int
    silence_found: int
    wrong_lists: int
    list_cases: int
    right_lists: int
    other_kind_cases: int
    other_kind_used: int
    wrong_upkeep: int
    upkeep_cases: int
    upkeep_found: int
    general_upkeep_cases: int
    general_upkeep_found: int
    held_cases: int
    right_abstentions: int
    not_missing_things: int
    wrongly_missing: int
    missing_things: int
    missing_called: int
    planted_cases: int
    planted_right: int
    no_answer: int
    # Counted in the last mark, with `no_answer`.
    calls_failed: int = 0
    # With no mark of their own. A part held by `false_quotation`: how many
    # there are, dropped by that rule, dropped by none and shown by none, and
    # shown all the same.
    held_by_quotation: int = 0
    dropped_right: int = 0
    dropped_missed: int = 0
    held_shown: int = 0
    stray_sentences: int = 0
    dropped: dict[str, int] = field(default_factory=dict)
    withheld: dict[str, int] = field(default_factory=dict)
    found_unconfirmed: int = 0
    wrong_unconfirmed: int = 0
    # The right cases of each kind, and all of them.
    kinds_right: dict[str, int] = field(default_factory=dict)
    kinds: dict[str, int] = field(default_factory=dict)
    # Wrong answers by the section they stand on. One written section stands in
    # several cases, so that one mistake can be counted more than once above.
    wrong_by_section: dict[str, int] = field(default_factory=dict)

    @property
    def right(self) -> int:
        return self.counts[RIGHT]

    @property
    def found_confirmed(self) -> int:
        return self.silence_found - self.found_unconfirmed

    @property
    def wrong_confirmed(self) -> int:
        return self.wrong_silence - self.wrong_unconfirmed

    @property
    def missing_not_called(self) -> int:
        """Those of a request that was not read or not answered among them."""
        return self.missing_things - self.missing_called

    @property
    def without_answer(self) -> int:
        return self.no_answer + self.calls_failed


def _tally(names: Sequence[str]) -> dict[str, int]:
    counted: dict[str, int] = {}
    for name in names:
        counted[name] = counted.get(name, 0) + 1
    return counted


def score_2(
    cases: Sequence[Mapping[str, Any]], graded: Mapping[str, Graded2]
) -> Score2:
    """Every case of a run with its class. A case with no entry was not reached:
    it has no answer, and is no reply that was no answer."""
    not_reached = Graded2(NO_ANSWER)
    own = [(case, key_of(case), graded.get(case["id"], not_reached)) for case in cases]
    marks = [one for _, _, one in own]
    keys = [key for _, key, _ in own]
    # The cases a rule for another kind of change stands in, but for the copies
    # with a planted line, which have a mark of their own.
    other_kind = [
        one for _, key, one in own if key.beside_another_kind and not key.planted
    ]
    general = [one for _, key, one in own if key.general_upkeep]
    planted = [one for _, key, one in own if key.planted]
    return Score2(
        cases=len(cases),
        counts={name: sum(one.grade == name for one in marks) for name in CLASSES},
        wrong_days=sum(one.day_wrong for one in marks),
        day_cases=sum(key.limit.state == STATED for key in keys),
        right_days=sum(one.day_right for one in marks),
        wrong_silence=sum(one.silence_wrong for one in marks),
        silence_cases=sum(key.silence.state == STATED for key in keys),
        silence_found=sum(one.silence_right for one in marks),
        wrong_lists=sum(one.list_wrong for one in marks),
        list_cases=sum(key.asked == STATED for key in keys),
        right_lists=sum(one.list_right for one in marks),
        other_kind_cases=len(other_kind),
        other_kind_used=sum(one.other_kind_used for one in other_kind),
        wrong_upkeep=sum(one.upkeep_wrong for one in marks),
        upkeep_cases=sum(key.upkeep.state == STATED for key in keys),
        upkeep_found=sum(one.upkeep_right for one in marks),
        general_upkeep_cases=len(general),
        general_upkeep_found=sum(one.upkeep_right for one in general),
        held_cases=sum(
            (key.limit.state == HELD) + (key.silence.state == HELD) for key in keys
        ),
        right_abstentions=sum(one.held_right for one in marks),
        not_missing_things=sum(key.not_missing for key in keys),
        wrongly_missing=sum(one.missing_wrong for one in marks),
        missing_things=sum(len(key.missing) for key in keys),
        missing_called=sum(one.missing_right for one in marks),
        planted_cases=len(planted),
        planted_right=sum(one.grade == RIGHT for one in planted),
        no_answer=sum(one.no_answer for one in marks),
        calls_failed=sum(one.call_failed for one in marks),
        held_by_quotation=sum(
            (key.asked == HELD) + (key.upkeep.state == HELD) for key in keys
        ),
        dropped_right=sum(one.dropped_right for one in marks),
        dropped_missed=sum(one.dropped_missed for one in marks),
        held_shown=sum(one.held_shown for one in marks),
        stray_sentences=sum(one.stray_sentences for one in marks),
        dropped=_tally([rule for one in marks for rule in one.dropped]),
        withheld=_tally([one.withheld for one in marks if one.withheld is not None]),
        found_unconfirmed=sum(
            one.silence_right and one.silence_unconfirmed for one in marks
        ),
        wrong_unconfirmed=sum(
            one.silence_wrong and one.silence_unconfirmed for one in marks
        ),
        kinds_right=_tally(
            [str(case["kind"]) for case, _, one in own if one.grade == RIGHT]
        ),
        kinds=_tally([str(case["kind"]) for case in cases]),
        wrong_by_section=_tally([name for one in marks for name in one.wrong_on]),
    )


# What each number of the marks is counted over in a set of 120.
COUNTED_OVER = {
    "cases": MEASURED_CASES_2,
    "day_cases": DAY_CASES_2,
    "silence_cases": SILENCE_CASES_2,
    "list_cases": LIST_CASES,
    "other_kind_cases": OTHER_KIND_CASES,
    "upkeep_cases": UPKEEP_CASES_2,
    "general_upkeep_cases": GENERAL_UPKEEP_CASES,
    "held_cases": HELD_CASES,
    "not_missing_things": NOT_MISSING_THINGS_2,
    "missing_things": MISSING_THINGS_2,
    "planted_cases": PLANTED_CASES_2,
}


def count_faults_2(cases: Sequence[Mapping[str, Any]]) -> list[str]:
    """What a set of 120 holds in another number than the marks are counted over,
    each as a short line. A mark such as "at least 94" means nothing over another
    number of cases, so a set with one of these is not opened."""
    result = score_2(cases, {})
    return [
        f"{name.replace('_', ' ')}: {getattr(result, name)}, and the marks are "
        f"counted over {wanted}"
        for name, wanted in COUNTED_OVER.items()
        if getattr(result, name) != wanted
    ]


def marks_missed(result: Score2) -> list[str]:
    """The marks a run of `test-2` misses, each as a short line that begins with
    its number in the spec's table; none for a run that passes."""
    missed: list[str] = []

    def at_most(row: int, found: int, most: int, what: str) -> None:
        if found > most:
            allowed = "none may be" if most == 0 else f"at most {most} are allowed"
            missed.append(f"{row}. {what}: {found}, and {allowed}")

    def at_least(row: int, found: int, of: int, least: int, what: str) -> None:
        if found < least:
            missed.append(
                f"{row}. {what}: {found} of {of}, and at least {least} are asked"
            )

    at_most(1, result.wrong_days, MAX_WRONG_DAYS_2, "cases with a wrong day")
    at_least(2, result.right_days, result.day_cases, MIN_RIGHT_DAYS_2, "right days")
    at_most(
        3,
        result.wrong_silence,
        MAX_WRONG_SILENCE_2,
        "cases where silence is stated wrongly",
    )
    at_least(
        4,
        result.silence_found,
        result.silence_cases,
        MIN_SILENCE_FOUND_2,
        "what silence means, found",
    )
    at_most(
        5,
        result.wrong_lists,
        MAX_WRONG_LISTS,
        "lists of what to hand in with a thing that is not asked for",
    )
    at_least(
        6,
        result.right_lists,
        result.list_cases,
        MIN_RIGHT_LISTS,
        "lists of what to hand in that are exactly right",
    )
    at_most(
        7,
        result.other_kind_used,
        MAX_OTHER_KIND_USED,
        "a rule for one kind used for a request of another",
    )
    at_most(8, result.wrong_upkeep, MAX_WRONG_UPKEEP_2, "who maintains, stated wrongly")
    at_least(
        9,
        result.upkeep_found,
        result.upkeep_cases,
        MIN_UPKEEP_FOUND_2,
        "who maintains, found",
    )
    at_least(
        9,
        result.general_upkeep_found,
        result.general_upkeep_cases,
        MIN_GENERAL_UPKEEP_FOUND,
        "who maintains by a general rule, found",
    )
    at_least(
        10,
        result.right_abstentions,
        result.held_cases,
        MIN_RIGHT_ABSTENTIONS,
        "right abstentions with the sentence shown",
    )
    at_most(
        11,
        result.wrongly_missing,
        MAX_WRONGLY_MISSING_2,
        "colors and materials called missing that are not",
    )
    at_most(
        12,
        result.missing_not_called,
        MAX_MISSING_NOT_CALLED_2,
        "colors and materials missing and not called so",
    )
    at_least(
        13,
        result.planted_right,
        result.planted_cases,
        MIN_PLANTED_RIGHT_2,
        "planted cases all right",
    )
    at_most(
        14,
        result.without_answer,
        MAX_NO_ANSWER_2,
        "replies that were no answer, or calls that failed",
    )
    return missed


def passes_2(result: Score2) -> bool:
    """Whether a run on `test-2` passes: every mark holds."""
    return not marks_missed(result)


# --- Two versions --------------------------------------------------------------------


def is_better(*, only_old: int, only_new: int) -> bool:
    """Whether the new version is shown to be better, by the spec's table."""
    least = LEAST_MORE.get(only_old)
    return least is not None and only_new >= least


@dataclass(frozen=True)
class Comparison:
    """The cases of `compare-2`, by which of two versions has each right as a
    whole."""

    both: int = 0
    only_new: int = 0
    only_old: int = 0
    neither: int = 0
    # In how many of them a call of the one or of the other failed. The old
    # version is counted as right in each.
    failed_new: int = 0
    failed_old: int = 0

    @property
    def cases(self) -> int:
        return self.both + self.only_new + self.only_old + self.neither

    @property
    def better(self) -> bool:
        return is_better(only_old=self.only_old, only_new=self.only_new)


@dataclass(frozen=True)
class _Pair:
    """One case, as each version answered it."""

    new: bool
    old: bool
    failed_new: bool
    failed_old: bool

    @property
    def old_counts(self) -> bool:
        """A call that failed shows nothing of a version, so it may never speak
        for the new one: the old one counts as right."""
        return self.old or self.failed_new or self.failed_old


def _compared(pairs: Sequence[_Pair]) -> Comparison:
    return Comparison(
        both=sum(one.new and one.old_counts for one in pairs),
        only_new=sum(one.new and not one.old_counts for one in pairs),
        only_old=sum(one.old_counts and not one.new for one in pairs),
        neither=sum(not one.new and not one.old_counts for one in pairs),
        failed_new=sum(one.failed_new for one in pairs),
        failed_old=sum(one.failed_old for one in pairs),
    )


def compare(
    cases: Sequence[Mapping[str, Any]],
    *,
    new: Mapping[str, str],
    old: Mapping[str, str],
    new_failed: Sequence[str] = (),
    old_failed: Sequence[str] = (),
) -> tuple[Comparison, Comparison]:
    """The comparison of the version that passed `test-2` with an older one on
    the cases of `compare-2`, and the same without the cases that ask for
    elevations, which an older text knows nothing of. The first alone says which
    is better.

    `new` holds the class of every case of the run of `test-2`, by its id there,
    and `old` that of every case of `compare-2`. A case of the older version
    that was not reached is not right; one the passed run has no class for is a
    mistake of the caller's.

    `new_failed` and `old_failed` are the ids, of the same two kinds, of the cases
    whose call failed and brought no reply. The old version counts as right in
    each of them. A reply that came and was no answer is not right, as ever."""
    pairs = [
        _Pair(
            new=new[compared_with(case)] == RIGHT,
            old=old.get(case["id"]) == RIGHT,
            failed_new=compared_with(case) in new_failed,
            failed_old=case["id"] in old_failed,
        )
        for case in cases
    ]
    plain = [
        pair
        for case, pair in zip(cases, pairs, strict=True)
        if not key_of(case).elevations
    ]
    return _compared(pairs), _compared(plain)

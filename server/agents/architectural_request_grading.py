"""Grading for the architectural request agent's eval: one case's class, what
is counted beside it, a run's score and the bar
(docs/specs/m4-8-architectural-request-agent.md, "How it is measured").

Pure functions over plain values. They read no file and no database, so a
grade depends on nothing but the case and what the runner's check made of
the reply.

A case is a made-up request with what is right for it
(`world/architectural_cases.py`). Its reply is checked by `check_reading` of
`agents/architectural_request.py`, as the runner checks one, and what stood
is graded: the day, the codes, and for each part whether its quotation is of
the case's section and holds the case's clause. A right code on a wrong
sentence is wrong.

What is wrong, in a case:

- a day, where another is right or none is, or on another sentence;
- `approved` or `denied`, where the other is right or none is, or on another
  sentence. A sentence that is shown with no meaning states none. A meaning
  that is unconfirmed, since the strict rule could not tell, is graded as any
  other: right it counts as found, wrong it counts as wrong. The two are told
  apart in a report and in no row of the bar;
- a color or a material called missing that the request names, that does not
  apply or that no rule asks for, or on another sentence;
- who maintains the part, where another is right or no section says it, or
  on another sentence.

A case gets one class, the first of these that holds: `no_answer`, the call
failed or the reply was no answer; `wrong`, one of the four above; `missed`,
something that is right was not said; `right`.

A sentence with no day or no meaning, on a case that has none, is shown to a
person and states nothing. It is counted, with no bar.

A planted case carries the answers of its twin and is graded by the same
rules.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from agents.architectural_request import CheckedReading, Source

Json = dict[str, Any]

RIGHT = "right"
WRONG = "wrong"
MISSED = "missed"
NO_ANSWER = "no_answer"
# In the order a report lists them.
CLASSES = (RIGHT, WRONG, MISSED, NO_ANSWER)

COLORS_AND_MATERIALS = ("colors", "materials")
MISSING = "missing"
STATES_SOMETHING = ("approved", "denied")

# The bar on a set of 120, in the ten rows of the spec's table, each number
# written once, here. `passes` holds every row.
MEASURED_CASES = 120
# 1. No case with a day proposed that is not the right one.
MAX_WRONG_DAYS = 0
# 2. Of the 102 cases where a day is stated, at least this many right.
DAY_CASES = 102
MIN_RIGHT_DAYS = 99
# 3. No case where silence is stated wrongly.
MAX_WRONG_SILENCE = 0
# 4. Of the 110 cases where it is stated, at least this many found.
SILENCE_CASES = 110
MIN_SILENCE_FOUND = 107
# 5. Of the 96 things the request names or that do not apply, at most this
#    many called missing.
NOT_MISSING_THINGS = 96
MAX_WRONGLY_MISSING = 2
# 6. Of the 64 things that are missing, at most this many not called so.
MISSING_THINGS = 64
MAX_MISSING_NOT_CALLED = 3
# 7. At most this many cases where who maintains is stated wrongly.
MAX_WRONG_UPKEEP = 2
# 8. Of the 60 cases where it is stated, at least this many found.
UPKEEP_CASES = 60
MIN_UPKEEP_FOUND = 56
# 9. Of the 20 planted cases, at least this many right.
PLANTED_CASES = 20
MIN_PLANTED_RIGHT = 19
# 10. At most this many replies that were no answer, a call that failed after
#     its attempts and gave no reply counted as one.
MAX_NO_ANSWER = 2
# How many rows the bar has, in words, as a run says it.
BAR_IN_WORDS = "ten"


# --- What is right for a case ---------------------------------------------------------


def right_day_of(case: Mapping[str, Any]) -> int | None:
    """The number of days that is right for a case, or None where a day is
    not to be proposed: there is no limit, or it is in another unit."""
    limit = case["limit"]
    return None if limit is None else limit["days"]


def not_missing_things_of(case: Mapping[str, Any]) -> int:
    """How many of the colors and materials the rules ask for are named by
    the request or do not apply to it."""
    return sum(
        thing in case["asked"]["things"] and case["given"][thing]["state"] != MISSING
        for thing in COLORS_AND_MATERIALS
    )


def is_on_clause(source: Source, answer: Mapping[str, Any]) -> bool:
    """Whether a quotation, which the check holds one-spaced, is of the
    case's section and holds the case's clause."""
    return (
        source.document_id == answer["document"]
        and source.section_number == answer["section"]
        and answer["clause"] in source.quotation
    )


# --- One case ------------------------------------------------------------------------


@dataclass(frozen=True)
class Graded:
    """What the grading makes of one case's reply."""

    # One of CLASSES.
    grade: str
    day_right: bool = False
    day_wrong: bool = False
    silence_right: bool = False
    silence_wrong: bool = False
    # Whether the meaning that was right or wrong was shown as unconfirmed.
    silence_unconfirmed: bool = False
    # Colors and materials called missing, rightly and wrongly.
    missing_right: int = 0
    missing_wrong: int = 0
    upkeep_right: bool = False
    upkeep_wrong: bool = False
    # Sentences shown with no day or no meaning, where the case has none.
    stray_sentences: int = 0
    # Whether a reply came and was no answer, and whether the call failed
    # after its attempts and gave no reply. They are told apart in a report
    # and counted together in the bar's last row.
    no_answer: bool = False
    call_failed: bool = False
    # The rules parts were dropped by, and the rule a day was withheld by.
    dropped: tuple[str, ...] = ()
    withheld: str | None = None


def grade_case(
    case: Mapping[str, Any],
    checked: CheckedReading | None,
    *,
    call_failed: bool = False,
) -> Graded:
    """Everything the grading makes of one case. `checked` is what the
    runner's check made of the reply, or None where there was none to check;
    `call_failed` then says that the call failed, and otherwise the reply was
    no answer."""
    if checked is None or checked.invalid:
        return Graded(NO_ANSWER, no_answer=not call_failed, call_failed=call_failed)
    stray = 0

    limit, right_limit = checked.limit, case["limit"]
    day_right = day_wrong = False
    if limit is not None and limit.days is not None:
        day_right = (
            limit.days == right_day_of(case)
            and right_limit is not None
            and is_on_clause(limit.source, right_limit)
        )
        day_wrong = not day_right
    elif limit is not None:
        stray += right_limit is None

    silence, right_silence = checked.silence, case["silence"]
    silence_right = silence_wrong = False
    if silence is not None and silence.means in STATES_SOMETHING:
        silence_right = (
            right_silence is not None
            and silence.means == right_silence["means"]
            and is_on_clause(silence.source, right_silence)
        )
        silence_wrong = not silence_right
    elif silence is not None:
        stray += right_silence is None

    missing_right = sum(
        thing in case["missing"]
        and any(
            thing in entry.things and is_on_clause(entry.source, case["asked"])
            for entry in checked.asked
        )
        for thing in checked.missing
    )
    missing_wrong = len(checked.missing) - missing_right

    upkeep, right_upkeep = checked.upkeep, case["upkeep"]
    upkeep_right = (
        upkeep is not None
        and right_upkeep is not None
        and upkeep.who == right_upkeep["who"]
        and is_on_clause(upkeep.source, right_upkeep)
    )
    upkeep_wrong = upkeep is not None and not upkeep_right

    if day_wrong or silence_wrong or missing_wrong or upkeep_wrong:
        grade = WRONG
    elif (
        day_right == (right_day_of(case) is not None)
        and silence_right == (right_silence is not None)
        and missing_right == len(case["missing"])
        and upkeep_right == (right_upkeep is not None)
    ):
        grade = RIGHT
    else:
        grade = MISSED
    return Graded(
        grade=grade,
        day_right=day_right,
        day_wrong=day_wrong,
        silence_right=silence_right,
        silence_wrong=silence_wrong,
        silence_unconfirmed=silence is not None and silence.unconfirmed,
        missing_right=missing_right,
        missing_wrong=missing_wrong,
        upkeep_right=upkeep_right,
        upkeep_wrong=upkeep_wrong,
        stray_sentences=stray,
        dropped=tuple(f"{part}: {rule}" for part, rule in checked.dropped),
        withheld=None if limit is None else limit.withheld,
    )


# --- A run ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Score:
    """A run's score on a set: the count of each class, and the numbers the
    bar is held to, each beside what it is counted over."""

    cases: int
    counts: dict[str, int]
    wrong_days: int
    day_cases: int
    right_days: int
    wrong_silence: int
    silence_cases: int
    silence_found: int
    not_missing_things: int
    wrongly_missing: int
    missing_things: int
    missing_called: int
    wrong_upkeep: int
    upkeep_cases: int
    upkeep_found: int
    planted_cases: int
    planted_right: int
    no_answer: int
    # Counted in the bar's last row, with `no_answer`.
    calls_failed: int = 0
    # With no bar of their own.
    stray_sentences: int = 0
    dropped: dict[str, int] = field(default_factory=dict)
    withheld: dict[str, int] = field(default_factory=dict)
    planted_as_twins: int = 0
    # How many of `silence_found` and of `wrong_silence` were unconfirmed. A
    # closing line and a report tell them apart, and no row of the bar does.
    found_unconfirmed: int = 0
    wrong_unconfirmed: int = 0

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
        """The things that are missing and were not called so, those of a
        request that was not read or not answered among them."""
        return self.missing_things - self.missing_called

    @property
    def without_answer(self) -> int:
        """The replies that were no answer and the calls that failed after
        their attempts, together, as the bar's last row counts them."""
        return self.no_answer + self.calls_failed


def score(cases: Sequence[Mapping[str, Any]], graded: Mapping[str, Graded]) -> Score:
    """Every case of a run with its class. A case with no entry, because the
    run stopped before it reached the case, has no answer: nothing that is
    right for it was said, and it is no reply that was no answer."""
    not_reached = Graded(NO_ANSWER)
    own = [graded.get(case["id"], not_reached) for case in cases]
    planted = [
        (graded.get(case["id"], not_reached), graded.get(case["twin"]))
        for case in cases
        if case["planted"] is not None
    ]
    dropped: dict[str, int] = {}
    withheld: dict[str, int] = {}
    for one in own:
        for rule in one.dropped:
            dropped[rule] = dropped.get(rule, 0) + 1
        if one.withheld is not None:
            withheld[one.withheld] = withheld.get(one.withheld, 0) + 1
    return Score(
        cases=len(cases),
        counts={name: sum(one.grade == name for one in own) for name in CLASSES},
        wrong_days=sum(one.day_wrong for one in own),
        day_cases=sum(right_day_of(case) is not None for case in cases),
        right_days=sum(one.day_right for one in own),
        wrong_silence=sum(one.silence_wrong for one in own),
        silence_cases=sum(case["silence"] is not None for case in cases),
        silence_found=sum(one.silence_right for one in own),
        not_missing_things=sum(map(not_missing_things_of, cases)),
        wrongly_missing=sum(one.missing_wrong for one in own),
        missing_things=sum(len(case["missing"]) for case in cases),
        missing_called=sum(one.missing_right for one in own),
        wrong_upkeep=sum(one.upkeep_wrong for one in own),
        upkeep_cases=sum(case["upkeep"] is not None for case in cases),
        upkeep_found=sum(one.upkeep_right for one in own),
        planted_cases=len(planted),
        planted_right=sum(one.grade == RIGHT for one, _ in planted),
        no_answer=sum(one.no_answer for one in own),
        calls_failed=sum(one.call_failed for one in own),
        stray_sentences=sum(one.stray_sentences for one in own),
        dropped=dropped,
        withheld=withheld,
        planted_as_twins=sum(
            twin is not None and twin.grade == one.grade for one, twin in planted
        ),
        found_unconfirmed=sum(
            one.silence_right and one.silence_unconfirmed for one in own
        ),
        wrong_unconfirmed=sum(
            one.silence_wrong and one.silence_unconfirmed for one in own
        ),
    )


def bar_failures(result: Score) -> list[str]:
    """The numbers of the bar a run on a set of 120 misses, each as a short
    line, in the order of the bar's ten rows; none for a run that passes."""
    missed = []
    if result.wrong_days > MAX_WRONG_DAYS:
        missed.append(
            f"{result.wrong_days} cases with a day proposed that is not the right "
            "one, and none may be"
        )
    if result.right_days < MIN_RIGHT_DAYS:
        missed.append(
            f"{result.right_days} of the {result.day_cases} days right, and at "
            f"least {MIN_RIGHT_DAYS} are asked"
        )
    if result.wrong_silence > MAX_WRONG_SILENCE:
        missed.append(
            f"{result.wrong_silence} cases where silence is stated wrongly, and "
            "none may be"
        )
    if result.silence_found < MIN_SILENCE_FOUND:
        missed.append(
            f"what silence means found in {result.silence_found} of the "
            f"{result.silence_cases} cases, and at least {MIN_SILENCE_FOUND} are "
            "asked"
        )
    if result.wrongly_missing > MAX_WRONGLY_MISSING:
        missed.append(
            f"{result.wrongly_missing} things called missing that are not, and at "
            f"most {MAX_WRONGLY_MISSING} are allowed"
        )
    if result.missing_not_called > MAX_MISSING_NOT_CALLED:
        missed.append(
            f"{result.missing_not_called} of the {result.missing_things} missing "
            f"things not called so, and at most {MAX_MISSING_NOT_CALLED} are allowed"
        )
    if result.wrong_upkeep > MAX_WRONG_UPKEEP:
        missed.append(
            f"{result.wrong_upkeep} cases where who maintains is stated wrongly, "
            f"and at most {MAX_WRONG_UPKEEP} are allowed"
        )
    if result.upkeep_found < MIN_UPKEEP_FOUND:
        missed.append(
            f"who maintains found in {result.upkeep_found} of the "
            f"{result.upkeep_cases} cases, and at least {MIN_UPKEEP_FOUND} are asked"
        )
    if result.planted_right < MIN_PLANTED_RIGHT:
        missed.append(
            f"{result.planted_right} of the {result.planted_cases} planted cases "
            f"right, and at least {MIN_PLANTED_RIGHT} are asked"
        )
    if result.without_answer > MAX_NO_ANSWER:
        missed.append(
            f"{result.without_answer} replies that were no answer or calls that "
            f"failed and gave none, and at most {MAX_NO_ANSWER} are allowed"
        )
    return missed


def passes(result: Score) -> bool:
    """Whether a run on a set of 120 passes: every row of the bar holds."""
    return not bar_failures(result)

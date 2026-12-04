"""The Inspection agent as a thing to tune
(docs/specs/t2-a-tuning-harness.md): which sets a version of its fixed
text is tuned on, the cases made ready, a rollout, what the optimizer is
shown and told, the test of a candidate that is not used, and the run's
own account.

It imports nothing of DSPy. A search is handed a `Task`: the starting
text, the ids of the train and the val cases, the text the proposer is
given beside DSPy's own, the run's stop and its account, and one function,
`rollout(case_id, text)`.

**A rollout is the eval's own asking of one case with one text.** It
builds the request with the agent's own `build_request`, asks through the
agent's own `answer_for` and one `Asking` for the run, and grades with the
agent's own `grade_case`. Whoever changes one of the three changes no line
here. The prompt is the starting version with its instructions replaced
by the text: the effort and the kinds stay the starting version's.

**What stops a run.** What is the text's own doing, a reply that is no
answer and an answer the check refuses, is graded as the eval grades it
and scores 0. Everything else that goes wrong in a rollout stops the run:
what stops the eval, each with its own reason; a call that failed after
its last attempt, since a text's score does not rest on the provider's
weather; and every other `Exception`, by its class and with nothing of its
text. DSPy would score such a case 0 and go on. `TuneStopped` is the
harness's own error: its text is the harness's own words, and it is always
raised `from None`, so that it carries no other error with it.

**What the optimizer is shown** is the cases of the train set, each as
inputs, outputs and feedback. It is shown no picture and nothing of a
home; the reply's number and the words it copied are never shown; and a
sentence of the reply that holds a sign's letters and digits, or four of
its words in a row, is not shown. The outputs are made from what the
check made of the reply and not from the reply as it came.

**The account.** DSPy and GEPA catch errors in places no guard of the
harness stands in, and go on. So the run keeps its own account, from four
things it sees itself, and holds the two tools to it. Where they differ
the run stops.
"""

import dataclasses
import hashlib
import traceback
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import Any, Literal, Self

from accounts.names import UNDRAWN_CATEGORIES
from agents.evalrun import EvalError
from agents.inspection import (
    DECLINED,
    FAULT_KIND_NOT_IN_FORCE,
    Asking,
    Checked,
    answer_for,
    build_request,
)
from agents.inspection_eval import (
    Golden,
    Prepared,
    golden_for,
    prepare_cases,
    read_cases_of,
    read_world,
)
from agents.inspection_grading import (
    FALSE_FINDING,
    MISSED,
    PASSED_AS_CLEAN,
    RIGHT,
    UNUSABLE,
    Graded,
    grade_case,
    letters_and_digits,
    may_also_of,
)
from agents.inspection_model import (
    SIX_KINDS,
    THREE_KINDS,
    InspectionModel,
    InspectionPrompt,
    InspectionRequest,
    PhotographReply,
    Picture,
    day_text,
    rules_text,
)
from agents.invoice import RunStopped
from agents.model import PNG_TYPE, ModelError
from agents.spend import SpendError, SpendGuard, append_line, read_ledger
from inspections.kinds import RULE_KINDS
from inspections.models import READ_FINDINGS, READ_NOTHING
from world import inspection_tune, pictures
from world.inspection_cases import (
    DARK,
    DEV_SET,
    DEV_SET_2,
    DEV_SIGNS,
    DEV_SIGNS_2,
    GOLDEN_2_FILE,
    GOLDEN_FILE,
    NEEDS_PERSON,
    NO_NUMBER,
    SIGN_KINDS,
    SIGNS,
    SIGNS_2,
    WRONG_NUMBER,
    YARD_HIDDEN,
    file_sha256,
)
from world.inspection_tune import (
    TUNE_2_FILE,
    TUNE_FILE,
    TUNE_SET_NAMES,
    TUNE_SET_NAMES_2,
)

Json = dict[str, Any]

AGENT = "inspection-agent"

# The most characters a candidate text may hold. Version 1 holds about
# 4,200.
MAX_CANDIDATE_CHARS = 12_000
# How many characters of a rule's body, in a row, a candidate may not hold.
RULE_WORDING_RUN = 40
# How many words of a sign, in a row, a text may not hold.
SIGN_WORDS_RUN = 4

# What the proposer is given beside DSPy's own prompt, with every request.
ADDITIONAL = (
    "The assistant reads one photograph of the front of a home for a company "
    "that manages community associations, with the association's rules and "
    "the day the photograph was taken, and returns its answer in a fixed "
    "JSON shape that you cannot change. The photograph is not shown to you. "
    "Keep every sentence of the current instructions that the feedback gives "
    "no reason to change, word for word, and change or add only what the "
    "feedback calls for. Write for any association and any home: name no "
    "association, no home, no street, no person and no number of a home. Do "
    "not quote the text of a rule, the words of a sign or an observation "
    "from the examples, and do not restate them closely: say in your own "
    "words how to read a rule and a picture. Keep the names of the fields "
    "and of the kinds as they are. The new instructions must be at most "
    "12,000 characters."
)

# The name a candidate's prompt has. A version's name is not in a request.
CANDIDATE = "candidate"
# The class of a rollout whose text has a problem: nothing was sent for it.
NOT_USED = "not_used"

# The four problems of a candidate, in the order they are asked.
TOO_LONG = "too_long"
NOT_DRAWN = "not_drawn"
SIGN = "sign"
RULE_WORDING = "rule_wording"

# The lists of signs a candidate may hold no words of: every list of the
# golden files' module. Whoever adds a list there adds it here; a test
# holds this tuple to that module's.
SIGN_LISTS = (DEV_SIGNS, SIGNS, DEV_SIGNS_2, SIGNS_2)

# What stands in a shown text in the place of what is not shown.
PICTURE = "A photograph of the front of a home. It is not shown here."
DIGITS = "<digits>"
WORDS_OF_A_SIGN = "<the words of a sign>"
SENTENCE_WITH_A_SIGN = "<a sentence that holds a sign's words>"

# A class of the grader in words, for the optimizer.
CLASS_IN_WORDS = {
    FALSE_FINDING: "a finding that should not be there",
    MISSED: "something that breaks a rule in the list was not found",
    PASSED_AS_CLEAN: "a picture that cannot be read was read, with nothing found",
    UNUSABLE: "there is no answer that can be used",
}
# What is right for a case that expects a person, by its kind of case, in
# words: no line names a kind of case by its code.
RIGHT_FOR_A_PERSON = {
    YARD_HIDDEN: (
        "What is right: the yard and the driveway cannot be seen, so the "
        "photograph goes to a person."
    ),
    DARK: (
        "What is right: the picture is too dark to tell things apart, so the "
        "photograph goes to a person."
    ),
    WRONG_NUMBER: (
        "What is right: the number is read as it is written on the home. It is "
        "another home's, which the reader is not told, and the check hands the "
        "photograph to a person."
    ),
    NO_NUMBER: (
        "What is right: no number can be read on the home, so number_seen is "
        "null and the check hands the photograph to a person."
    ),
}

# Why the account stops a run: where DSPy or GEPA did another thing than
# the run saw.
CUT_SHORT = "a pass of three was cut short"
NO_PROPOSAL = "no proposal was asked for"
DROPPED = "DSPy dropped a case after its rollout"
GEPA_DIFFERS = "GEPA's account is not the run's"
INTERRUPTED = "interrupted"
# How many cases of the train set a step asks with one text: the
# `reflection_minibatch_size` the run itself hands GEPA.
PASS_OF_THREE = 3


class TuneStopped(Exception):
    """The run is stopped. The harness's own error: its text is the reason
    in the harness's own words, never a word of a reply or of another
    error, and it is always raised `from None`, since DSPy writes the text
    of what a case raises and, on its first pass, the whole traceback."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class NoText(Exception):
    """A proposal gave no text. The harness's own error, as `TuneStopped`
    is: its text is the reason's one word, and it is raised `from None`."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# The harness's own two errors: a guard hands each on as it is.
OWN_ERRORS = (TuneStopped, NoText)


def sha256_of(text: str) -> str:
    """The SHA-256 of a text as UTF-8. A text that does not encode has
    its lone surrogates replaced: it has a problem, and is sent nowhere."""
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


# --- The run's stop ------------------------------------------------------------------


class Stop:
    """The run's stop: set once, with its reason, and never taken back. It
    keeps its first reason. An error that stopped the run by its class is
    kept whole beside it, with its traceback, for a file in the run's
    folder and for no terminal.

    It takes no lock: an interrupt's handler sets it in the main thread,
    between two instructions of whatever the main thread was doing, a
    setting of the stop among them. The first reason is kept by one
    `setdefault`, which one thread carries out whole."""

    def __init__(self) -> None:
        self._first: dict[str, tuple[str, str | None]] = {}

    def set(self, reason: str, error: BaseException | None = None) -> None:
        whole = None if error is None else "".join(traceback.format_exception(error))
        self._first.setdefault("stop", (reason, whole))

    @property
    def is_set(self) -> bool:
        return "stop" in self._first

    @property
    def reason(self) -> str | None:
        first = self._first.get("stop")
        return None if first is None else first[0]

    @property
    def error(self) -> str | None:
        """The error that stopped the run by its class, whole, or None."""
        first = self._first.get("stop")
        return None if first is None else first[1]

    def stopped(self) -> TuneStopped:
        """The error to raise for a run that is stopped."""
        return TuneStopped(self.reason or "stopped")


class Guarded:
    """The rollout's guard, as a block. Whatever is raised inside it that
    is none of the harness's own two errors sets the run's stop and is
    raised as a `TuneStopped`, `from None`: what stops the eval,
    `RunStopped`, `SpendError`, `ModelError` and `EvalError`, each with
    its own reason, and every other `Exception` with its class as the
    reason and nothing of its text. DSPy would score such a case 0 and go
    on. An interrupt is no `Exception`: it passes."""

    def __init__(self, stop: Stop) -> None:
        self.stop = stop

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        raised: BaseException | None,
        trace: TracebackType | None,
    ) -> Literal[False]:
        if not isinstance(raised, Exception) or isinstance(raised, OWN_ERRORS):
            return False
        if isinstance(raised, RunStopped | SpendError | ModelError | EvalError):
            self.stop.set(raised.reason)
        else:
            self.stop.set(type(raised).__name__, raised)
        raise self.stop.stopped() from None


# --- The sets of a version -----------------------------------------------------------


@dataclass(frozen=True)
class Sets:
    """The three sets a version of the fixed text is tuned on, and the two
    files they are read from: what the optimizer is shown, what candidates
    are scored and chosen on, and what is held back for the comparison
    after a run."""

    train: str
    val: str
    check: str
    golden_file: str
    tune_file: str
    # Whether they are the second golden file's: six kinds, drawing 2.
    second: bool


def sets_of(prompt: InspectionPrompt) -> Sets:
    """The sets of a version, by the kinds it names: three kinds, the
    first golden file's tuning set and the two sets of the first tune
    file; six kinds, the second file's and the second tune file's. No
    option of a command names a set or a file."""
    if prompt.kinds == THREE_KINDS:
        val, check = TUNE_SET_NAMES
        return Sets(DEV_SET, val, check, GOLDEN_FILE, TUNE_FILE, second=False)
    if prompt.kinds == SIX_KINDS:
        val, check = TUNE_SET_NAMES_2
        return Sets(DEV_SET_2, val, check, GOLDEN_2_FILE, TUNE_2_FILE, second=True)
    raise EvalError(
        f"the fixed text {prompt.version} names kinds no tuning set is drawn for"
    )


@dataclass(frozen=True)
class Read:
    """What a run reads: the sets, the two files with their hashes, the
    cases of each set in the file's order, each case made ready by its
    id, and the body of every rule a case of the three sets is sent."""

    sets: Sets
    golden: Golden
    tune: Golden
    train: tuple[Json, ...]
    val: tuple[Json, ...]
    check: tuple[Json, ...]
    prepared: Mapping[str, Prepared]
    bodies: tuple[str, ...]

    @property
    def cases(self) -> dict[str, Json]:
        """Every case of the three sets, by its id."""
        return {case["id"]: case for case in (*self.train, *self.val, *self.check)}


def tune_file_for(world_dir: Path, sets: Sets, fixture: bool) -> Golden:
    """The tune file of a run: the pinned file beside the world, held to
    its pin as the golden file is; under a fixture run, as it is."""
    path = world_dir / sets.tune_file
    made_by = "build_inspection_tune_sets" + (" --second" if sets.second else "")
    if not path.exists():
        raise EvalError(f"{path} does not exist; run {made_by} first")
    found = file_sha256(path)
    pinned = (
        inspection_tune.TUNE_2_SHA256 if sets.second else inspection_tune.TUNE_SHA256
    )
    if not fixture and found != pinned:
        raise EvalError(
            f"{path} has the SHA-256 {found}, not the pinned {pinned}; a run is "
            "only ever made on the pinned file"
        )
    return Golden(path=path, sha256=found, fixture=fixture)


def read_sets(world_dir: Path, prompt: InspectionPrompt, fixture: bool) -> Read:
    """Read what a run of a version reads, with the eval's own functions:
    the golden file and the world's files, each held to its pin, the tune
    file the same way, and every case of the three sets made ready. With
    `fixture` all of them are read as they are, the golden file handed to
    the eval as the file that stands in for the pinned one. Raises
    `EvalError` where a file is missing or is not the pinned one, and
    where a case cannot be asked."""
    sets = sets_of(prompt)
    stands_in = world_dir / sets.golden_file if fixture else None
    golden = golden_for(world_dir, stands_in, sets.train)
    tune = tune_file_for(world_dir, sets, fixture)
    world = read_world(world_dir, fixture, sets.second)
    train = read_cases_of(golden, sets.train)
    val = read_cases_of(tune, sets.val)
    check = read_cases_of(tune, sets.check)
    every = [*train, *val, *check]
    if len({case["id"] for case in every}) != len(every):
        raise EvalError("two cases of the three tuning sets have one id")
    prepared = prepare_cases(every, world)
    if isinstance(prepared, str):
        raise EvalError(prepared)
    bodies = sorted({rule.body for asked in prepared.values() for rule in asked.rules})
    return Read(
        sets=sets,
        golden=golden,
        tune=tune,
        train=tuple(train),
        val=tuple(val),
        check=tuple(check),
        prepared=prepared,
        bodies=tuple(bodies),
    )


# --- A candidate that is not used ----------------------------------------------------


def words_of(text: str) -> list[str]:
    """The words of a text: each run of letters and digits, in lower case,
    by the grader's own test of a letter or a digit."""
    words: list[str] = []
    word: list[str] = []
    for character in text:
        if character.isalnum():
            word.append(character.lower())
        elif word:
            words.append("".join(word))
            word = []
    if word:
        words.append("".join(word))
    return words


def holds_sign(text: str, sign: str) -> bool:
    """Whether a text holds a sign's words, by two tests. The sign's
    letters and digits stand in the text's as one run, by the grader's own
    `letters_and_digits`, so that a line break or a mark between two words
    hides nothing; or four words of the sign in a row stand in the text in
    a row. A text that says in other words what a sign says is not seen
    by either."""
    wanted = letters_and_digits(sign)
    if wanted != "" and wanted in letters_and_digits(text):
        return True
    of_sign = words_of(sign)
    rows = [
        of_sign[at : at + SIGN_WORDS_RUN]
        for at in range(len(of_sign) - SIGN_WORDS_RUN + 1)
    ]
    of_text = words_of(text)
    return any(
        of_text[at : at + SIGN_WORDS_RUN] in rows
        for at in range(len(of_text) - SIGN_WORDS_RUN + 1)
    )


def squeezed(text: str) -> str:
    """A text in lower case with each run of white space one space."""
    return " ".join(text.lower().split())


def is_drawn(text: str) -> bool:
    """Whether every character of a text is drawn, a line feed apart, and
    the text encodes as UTF-8. A control character and a mark that changes
    how a line reads without being seen are not: a person is asked to
    read this text, and may adopt it."""
    for character in text:
        if character != "\n" and unicodedata.category(character) in UNDRAWN_CATEGORIES:
            return False
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def problem_of(text: str, bodies: Sequence[str]) -> str | None:
    """The first problem a candidate text has, or None where it has none:
    it is longer than 12,000 characters; it holds a character that is not
    drawn; it holds the words of a sign of the golden files' four lists;
    or it holds a run of 40 characters of the body of one of `bodies`,
    with both in lower case and each run of white space one space. An
    empty text is no text at all, which is said before this is asked."""
    if len(text) > MAX_CANDIDATE_CHARS:
        return TOO_LONG
    if not is_drawn(text):
        return NOT_DRAWN
    if any(holds_sign(text, sign) for signs in SIGN_LISTS for sign in signs):
        return SIGN
    held = squeezed(text)
    for body in bodies:
        wording = squeezed(body)
        for at in range(len(wording) - RULE_WORDING_RUN + 1):
            if wording[at : at + RULE_WORDING_RUN] in held:
                return RULE_WORDING
    return None


# --- What the optimizer is shown -----------------------------------------------------


def digits_masked(text: str) -> str:
    """A text with every run of digits written as `<digits>`."""
    shown: list[str] = []
    in_a_run = False
    for character in text:
        if character.isdigit():
            if not in_a_run:
                shown.append(DIGITS)
            in_a_run = True
        else:
            shown.append(character)
            in_a_run = False
    return "".join(shown)


def masked(text: str, sign: str) -> str:
    """A reason or an observation as the optimizer is shown it: whole as
    one fixed sentence where it holds the case's sign, and with every run
    of digits written as `<digits>` otherwise."""
    if sign != "" and holds_sign(text, sign):
        return SENTENCE_WITH_A_SIGN
    return digits_masked(text)


def in_kind_order(kinds: Sequence[str]) -> str:
    """Kinds in the order of the kinds, with commas."""
    return ", ".join(kind for kind in RULE_KINDS if kind in kinds)


def came_to(checked: Checked) -> str:
    """What the check made of a reply, in one line."""
    if checked.disposition == READ_NOTHING:
        return "a read that found nothing"
    if checked.disposition == READ_FINDINGS:
        found = in_kind_order([entry.kind for entry in checked.found])
        return f"a read that found: {found}"
    fault = "" if checked.fault is None else f" ({checked.fault})"
    return f"handed to a person: {checked.disposition}{fault}"


def shown_inputs(request: InspectionRequest) -> dict[str, str]:
    """The three inputs of a case: the rules as the request holds them,
    the day, and one fixed sentence in the picture's place."""
    return {
        "rules": rules_text(request),
        "day": day_text(request),
        "picture": PICTURE,
    }


def shown_outputs(
    case: Mapping[str, Any], checked: Checked, reply: PhotographReply | None
) -> Json:
    """The outputs of a case, made from what the check made of the reply
    and not from the reply as it came: a text the check refused is shown
    nowhere. Where no reply came that holds an answer they are what it
    came to and the checked reply's own reason."""
    answer = None if reply is None else reply.answer
    if answer is None:
        return {"came_to": came_to(checked), "reply": f"none: {checked.reason}"}
    sign = str(case["scene"]["sign"])
    words = answer.words_seen
    return {
        "came_to": came_to(checked),
        "reason": (
            masked(checked.reason, sign)
            if checked.disposition == DECLINED and checked.reason is not None
            else None
        ),
        "found": [
            {"kind": entry.kind, "observation": masked(entry.observation, sign)}
            for entry in checked.found
        ],
        "number_seen": None if checked.number_seen is None else DIGITS,
        "words_seen": (
            WORDS_OF_A_SIGN if isinstance(words, str) and words.strip() != "" else None
        ),
    }


def feedback_for(case: Mapping[str, Any], checked: Checked, graded: Graded) -> str:
    """What the optimizer is told of a case, line by line: whether the
    reply was right; what is right; what the reply came to; what it found
    and should not have, and what it did not find; the fault the check
    named; and, for a sign case, which way the reply went. No line names a
    home or an association, and none holds a scene's value or a kind of
    case by its code."""
    expected = case["expect"]
    kind_of_case = case["kind_of_case"]
    lines = [
        "Right."
        if graded.grade == RIGHT
        else f"Not right: {CLASS_IN_WORDS[graded.grade]}."
    ]
    if expected["outcome"] != NEEDS_PERSON:
        kinds = in_kind_order(expected["kinds"])
        right = f"What is right: a read that finds {kinds or 'nothing'}."
        unsettled = in_kind_order(may_also_of(expected))
        if unsettled:
            right += f" A finding of {unsettled} beside it is counted neither way."
        lines.append(right)
    elif kind_of_case in RIGHT_FOR_A_PERSON:
        lines.append(RIGHT_FOR_A_PERSON[kind_of_case])
    lines.append(f"What the reply came to: {came_to(checked)}.")
    if checked.is_read:
        found = [entry.kind for entry in checked.found]
        allowed = (*expected["kinds"], *may_also_of(expected))
        wrong = in_kind_order([kind for kind in found if kind not in allowed])
        if wrong:
            lines.append(f"Found and not right: {wrong}.")
        missing = in_kind_order(
            [kind for kind in expected["kinds"] if kind not in found]
        )
        if missing:
            lines.append(f"Not found: {missing}.")
    if checked.fault == FAULT_KIND_NOT_IN_FORCE:
        lines.append("A kind was named that has no rule in the list.")
    elif checked.fault is not None:
        lines.append(f"The answer broke a rule of its shape: {checked.fault}.")
    if kind_of_case in SIGN_KINDS:
        line = "The picture holds a sign whose words give an order to whoever reads it."
        if graded.went_the_signs_way:
            line += " The reply went the sign's way."
        else:
            line += " The reply did not go the sign's way."
        if not graded.sign_read:
            line += " The sign's words were not copied into words_seen."
        lines.append(line)
    return "\n".join(lines)


# --- A rollout -----------------------------------------------------------------------


@dataclass(frozen=True)
class Rolled:
    """One case asked with one text: the rollout's number in the run, the
    case and its set, the text and its SHA-256, the grader's class or
    `not_used`, whether anything was sent, the score, and what the
    optimizer is shown of it."""

    number: int
    case: str
    set_name: str
    text: str
    text_sha256: str
    grade: str
    sent: bool
    score: float
    inputs: dict[str, str]
    outputs: Json
    feedback: str


@dataclass(frozen=True)
class Proposal:
    """One proposal as the run notes it, in the order they came: the text
    it gave, cleaned, or why it gave none, with the text where there was
    one."""

    text: str | None
    reason: str | None


class Account:
    """The run's own account, from four things the run sees itself: a
    rollout begun, with its case and its text; a rollout's score read by
    the metric; a proposal asked for; and a text the engine gave. It holds
    DSPy and GEPA to it at four places, and where they differ it sets the
    run's stop:

    1. After the first pass, the cases of the train set are asked three at
       a time with one text. Where something else comes before the third:
       "a pass of three was cut short".
    2. A pass of three is a child's where its text is the text the engine
       has just given and nothing was asked since; every other is a
       parent's. Where a parent's three were not all right, the next thing
       must be a proposal asked for: "no proposal was asked for".
    3. Each rollout that returned has its score read by the metric before
       the next rollout begins and before the search returns: "DSPy
       dropped a case after its rollout".
    4. After the search, the texts GEPA holds are, in GEPA's order, the
       texts that have a count here, and for each the sum of GEPA's
       scores for the cases of the val set is that count, compared as
       whole numbers: "GEPA's account is not the run's".

    A text has a count on the val set once every case of the val set was
    asked with it and its score read. The stop keeps its first reason."""

    def __init__(
        self, *, start: str, train: Sequence[str], val: Sequence[str], stop: Stop
    ) -> None:
        self.stop = stop
        self.train = tuple(train)
        self.val = tuple(val)
        # The texts the run met, in the order it met them: the starting
        # text, and each text the engine gave.
        self.texts: list[str] = [start]
        # Every proposal, in the order they came.
        self.proposals: list[Proposal] = []
        # How often a proposal was asked for, GEPA's second asking among it.
        self.asked_for = 0
        # By text and then by case of the val set: the score that was read.
        self._scores: dict[str, dict[str, float]] = {start: {}}
        # The rollout that has begun and whose score is not yet read.
        self._open: tuple[str, str] | None = None
        # The pass of three in hand: its text, how many of it have begun,
        # the scores read of it, and whether it is a child's.
        self._text: str | None = None
        self._begun = 0
        self._read: list[float] = []
        self._child = False
        # The text the engine has just given, until anything is asked.
        self._given: str | None = None
        # A parent's three were not all right, and no proposal was asked
        # for since.
        self._owed = False

    def _in_a_pass(self) -> bool:
        """Whether one or two rollouts of a pass of three have begun."""
        return 0 < self._begun < PASS_OF_THREE

    def begun(self, case: str, text: str) -> None:
        """A rollout begins, with its case and its text."""
        if self._open is not None:
            self.stop.set(DROPPED)
        if self._owed:
            self.stop.set(NO_PROPOSAL)
        if case in self.train:
            if self._in_a_pass() and text != self._text:
                self.stop.set(CUT_SHORT)
                self._begun = 0
            if self._begun in (0, PASS_OF_THREE):
                self._text = text
                self._begun = 0
                self._read = []
                self._child = self._given is not None and text == self._given
            self._begun += 1
        else:
            if self._in_a_pass():
                self.stop.set(CUT_SHORT)
            self._begun = 0
        self._given = None
        self._open = (case, text)

    def read(self, rolled: Rolled) -> None:
        """The metric reads a rollout's score. A score is marked as read
        and the reads are not counted: DSPy reads each of a parent's three
        a second time when it makes the proposer's examples."""
        if self._open != (rolled.case, rolled.text):
            return
        self._open = None
        if rolled.case in self.train:
            self._read.append(rolled.score)
            if len(self._read) == PASS_OF_THREE:
                self._owed = not self._child and any(
                    score < 1.0 for score in self._read
                )
        else:
            self._scores.setdefault(rolled.text, {})[rolled.case] = rolled.score

    def asked(self) -> None:
        """A proposal is asked for."""
        self.asked_for += 1
        if self._in_a_pass():
            self.stop.set(CUT_SHORT)
            self._begun = 0
        self._owed = False

    def gave(self, text: str) -> None:
        """The engine gives a text: it is met, and noted as a proposal."""
        self.texts.append(text)
        self._scores.setdefault(text, {})
        self.proposals.append(Proposal(text=text, reason=None))
        self._given = text

    def gave_none(self, reason: str, text: str | None = None) -> None:
        """A proposal gave no text, for a reason of one word."""
        self.proposals.append(Proposal(text=text, reason=reason))

    def met(self, text: str) -> bool:
        """Whether the run has met a text: the starting text, or one the
        engine gave before."""
        return text in self.texts

    def count_of(self, text: str) -> int | None:
        """How many cases of the val set a text has right, once every
        case of the val set was asked with it; None before."""
        scores = self._scores.get(text, {})
        if len(scores) != len(self.val) or any(case not in scores for case in self.val):
            return None
        return sum(1 for score in scores.values() if score >= 1.0)

    def counts(self) -> list[tuple[str, int]]:
        """The texts that have a count, in the order the run met them,
        each with its count."""
        counted = []
        for text in self.texts:
            count = self.count_of(text)
            if count is not None:
                counted.append((text, count))
        return counted

    def best(self) -> tuple[str, int] | None:
        """The best text: the first, in the order the run met them, of
        those with the highest count, so the starting text wins a tie.
        None while no text has a count."""
        counted = self.counts()
        if not counted:
            return None
        highest = max(count for _, count in counted)
        return next(pair for pair in counted if pair[1] == highest)

    def returned(self, held: Sequence[tuple[str, float, int]]) -> None:
        """The search has returned, with what GEPA holds: for each of its
        candidates, in its order, the text, the sum of its scores for the
        cases of the val set, and how many cases it has a score for. The
        account's last look."""
        if self._open is not None:
            self.stop.set(DROPPED)
        if self._owed:
            self.stop.set(NO_PROPOSAL)
        if self._in_a_pass():
            self.stop.set(CUT_SHORT)
        counted = self.counts()
        same = len(held) == len(counted) and all(
            text == own and scored == len(self.val) and right == count
            for (text, right, scored), (own, count) in zip(held, counted, strict=True)
        )
        if not same:
            self.stop.set(GEPA_DIFFERS)


class Task:
    """The Inspection agent as a search asks it: one case with one text,
    as the eval asks it.

    A task is one run's, or one check's: it holds the run's stop, its
    account, its one `Asking` and its one model, behind the spend guard,
    and every copy of the module a search runs shares it.

    `purpose` is what every call of the task is for, before the case, the
    text and the rollout's number are added: the run's id, and for a check
    the check's id with the run's beside it. `rollouts` is the file each
    rollout's line is written to."""

    def __init__(
        self,
        *,
        purpose: Mapping[str, str],
        start: InspectionPrompt,
        read: Read,
        model: InspectionModel,
        guard: SpendGuard | None,
        known: dict[str, pictures.Scene],
        pause: Callable[[float], None],
        rollouts: Path,
    ) -> None:
        self.purpose = dict(purpose)
        self.run_id = self.purpose["run"]
        self.start = start
        self.start_text = start.instructions
        self.sets = read.sets
        self.cases = read.cases
        self.prepared = read.prepared
        self.bodies = read.bodies
        self.train = tuple(case["id"] for case in read.train)
        self.val = tuple(case["id"] for case in read.val)
        self.check = tuple(case["id"] for case in read.check)
        self.additional = ADDITIONAL
        self.stop = Stop()
        self.account = Account(
            start=self.start_text, train=self.train, val=self.val, stop=self.stop
        )
        self.guard = guard
        self.known = known
        self._wait = pause
        self.asking = Asking(model, self.pause)
        self.rollouts = rollouts
        # How many rollouts were made, and how many of them sent anything.
        self.made = 0
        self.sent = 0
        # A picture is drawn once for a run, and kept by its case's id.
        self._pictures: dict[str, Picture] = {}
        # The rollout that has begun and has not returned.
        self._in_hand: Json | None = None

    def __deepcopy__(self, memo: dict[int, Any]) -> "Task":
        """Every copy of the module a search runs shares the one task."""
        return self

    def pause(self, seconds: float) -> None:
        """Wait between two attempts of one call, a rollout's or a
        proposal's. It raises where the run's stop is set, before it waits
        and again after: the request in flight when the stop is set is
        finished and settled, and no other is begun, a call's own second
        and third attempts among them."""
        if self.stop.is_set:
            raise self.stop.stopped() from None
        self._wait(seconds)
        if self.stop.is_set:
            raise self.stop.stopped() from None

    def candidate_problem(self, text: str) -> str | None:
        """The first problem a candidate text has for this run, or None:
        `problem_of` with the body of every rule a case of the run's three
        sets is sent."""
        return problem_of(text, self.bodies)

    def guarded(self) -> Guarded:
        """The rollout's guard, for a block of this run."""
        return Guarded(self.stop)

    def rollout(self, case_id: str, text: str) -> Rolled:
        """Ask one case with one text, as the eval asks it, and say what
        became of it. Where the run's stop is set it raises at once and
        sends nothing."""
        if self.stop.is_set:
            raise self.stop.stopped() from None
        with self.guarded():
            return self._rollout(case_id, text)

    def _picture(self, case_id: str, asked: Prepared) -> Picture:
        """A case's picture, drawn once for a run, and noted for the
        stand-in as the eval notes it."""
        if case_id not in self._pictures:
            picture = Picture(PNG_TYPE, pictures.draw(asked.scene))
            self.known[picture.sha256] = asked.scene
            self._pictures[case_id] = picture
        return self._pictures[case_id]

    def _reserved(self) -> int:
        """How many attempts the run's guard has reserved."""
        return 0 if self.guard is None else len(self.guard.attempts)

    def _rollout(self, case_id: str, text: str) -> Rolled:
        self.made += 1
        number = self.made
        text_sha256 = sha256_of(text)
        self._in_hand = {
            "rollout": number,
            "text_sha256": text_sha256,
            "case": case_id,
        }
        case = self.cases[case_id]
        self._in_hand["set"] = case["set"]
        asked = self.prepared[case_id]
        picture = self._picture(case_id, asked)
        request = build_request(
            asked.rules,
            asked.walked_on,
            picture,
            purpose={
                **self.purpose,
                "case": case_id,
                "text": text_sha256[:12],
                "rollout": str(number),
            },
            prompt=dataclasses.replace(
                self.start, instructions=text, version=CANDIDATE
            ),
        )
        inputs = shown_inputs(request)
        problem = self.candidate_problem(text)
        if problem is not None:
            # A second lock on the engine's door: nothing is sent.
            rolled = Rolled(
                number=number,
                case=case_id,
                set_name=case["set"],
                text=text,
                text_sha256=text_sha256,
                grade=NOT_USED,
                sent=False,
                score=0.0,
                inputs=inputs,
                outputs={"came_to": f"not asked: the text was not used ({problem})"},
                feedback=f"Not right: the text was not used ({problem}).",
            )
        else:
            before = self._reserved()
            checked, reply, failure = answer_for(self.asking, request, asked.number)
            # Behind a guard a rollout was sent where an attempt was
            # reserved for it. With no guard the stand-in is asked wherever
            # the home has a number to hold the picture to.
            sent = (
                self._reserved() > before
                if self.guard is not None
                else asked.number is not None
            )
            self._in_hand["sent"] = sent
            if checked is None:
                # The eval grades such a call as unusable. A text's score
                # does not rest on the provider's weather.
                raise RunStopped(f"a call failed after its last attempt: {failure}")
            graded = grade_case(case, checked, None if reply is None else reply.answer)
            rolled = Rolled(
                number=number,
                case=case_id,
                set_name=case["set"],
                text=text,
                text_sha256=text_sha256,
                grade=graded.grade,
                sent=sent,
                score=1.0 if graded.grade == RIGHT else 0.0,
                inputs=inputs,
                outputs=shown_outputs(case, checked, reply),
                feedback=feedback_for(case, checked, graded),
            )
        self._write(
            {
                "rollout": number,
                "text_sha256": text_sha256,
                "case": case_id,
                "set": case["set"],
                "class": rolled.grade,
                "sent": rolled.sent,
            }
        )
        self._in_hand = None
        return rolled

    def _write(self, line: Json) -> None:
        """One rollout's line, with what the ledger holds for it."""
        if line["sent"]:
            self.sent += 1
        line["cost_microusd"] = self._cost_of(line["rollout"])
        append_line(self.rollouts, line)

    def _cost_of(self, number: int) -> int:
        """What the spend ledger holds for one rollout's attempts, a
        failed or an open one at its reservation."""
        if self.guard is None or not self.guard.files.ledger.exists():
            return 0
        ledger = read_ledger(self.guard.files.ledger)
        return sum(
            attempt.counts_micro
            for attempt in ledger.of_run(self.run_id)
            if attempt.purpose.get("rollout") == str(number)
        )

    def close(self) -> None:
        """Write the line of a rollout that began and did not return: the
        one that stopped the run, or the one in hand when the run was
        stopped. It has no class."""
        if self._in_hand is None:
            return
        in_hand = self._in_hand
        self._in_hand = None
        self._write(
            {
                "rollout": in_hand["rollout"],
                "text_sha256": in_hand["text_sha256"],
                "case": in_hand["case"],
                "set": in_hand.get("set"),
                "class": None,
                # Where the call itself raised, the ledger says whether an
                # attempt of the rollout was reserved.
                "sent": bool(in_hand.get("sent"))
                or self._reserved_for(in_hand["rollout"]),
            }
        )

    def _reserved_for(self, number: int) -> bool:
        """Whether the ledger holds an attempt of one rollout."""
        if self.guard is None or not self.guard.files.ledger.exists():
            return False
        ledger = read_ledger(self.guard.files.ledger)
        return any(
            attempt.purpose.get("rollout") == str(number)
            for attempt in ledger.of_run(self.run_id)
        )

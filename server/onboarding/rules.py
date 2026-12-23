"""The rule sheet's one table: the 32 rules an association's documents are
read for, the two more that are read and never recorded, and what a sentence
must hold for a value of each to pass
(docs/specs/m5-1-association-onboarding.md, "The sheet: one table").

`why_not_held` is the one rule, for the check of a reading, for the command
that records a sheet and for the eval. It reads words and not sense. A doubt
says no: a value it cannot tell from another shape does not pass, and a
person then reads the sentence.

What it does not hold: that a sentence is about the rule it is given for and
not about a near one, as the second fine given for the first.

This module imports no model client and nothing of Django. It reads no
database and no clock.
"""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from typing import Literal, get_args

from agents.quoting import one_spaced, sentence_bounds
from agents.silence import silence_meaning_in

Kind = Literal[
    "cents",
    "percent",
    "days",
    "months",
    "years",
    "month",
    "count",
    "pounds",
    "choice",
    "no_rule",
    "other",
]
KINDS: tuple[str, ...] = get_args(Kind)

CENTS = "cents"
PERCENT = "percent"
DAYS = "days"
MONTHS = "months"
YEARS = "years"
MONTH = "month"
COUNT = "count"
POUNDS = "pounds"
CHOICE = "choice"
NO_RULE = "no_rule"
OTHER = "other"
# A person's own value where no kind fits. No reading gives one.
TEXT = "text"
MAX_TEXT = 200
# The greatest number a value holds, which a column of the database takes.
MAX_NUMBER = 2_000_000_000

# No bylaw's figure has more digits, and no value is read from one that has.
MAX_DIGITS = 12
# A longer sentence is given up: a value of it is dropped, and a person reads
# it. It also bounds the work, since some of it grows with the square of a
# sentence's length.
MAX_SENTENCE = 2_000

# The three rules a value fails by, in the order they are tried.
WRONG_KIND = "wrong_kind"
VALUE_NOT_QUOTED = "value_not_quoted"
DENIAL_NOT_QUOTED = "denial_not_quoted"


# --- The table -----------------------------------------------------------------------


@dataclass(frozen=True)
class Group:
    """Rules that one press confirms together."""

    name: str
    label: str


@dataclass(frozen=True)
class Rule:
    """One row of the table. `group` is None for a rule that is read, held to
    what the product has, and never recorded. `asks` is what a model is told
    the name stands for."""

    name: str
    label: str
    asks: str
    group: str | None
    kinds: tuple[str, ...]
    choices: tuple[str, ...] = ()
    may_be_none: bool = False


GROUPS = (
    Group("money", "Money owed"),
    Group("meetings", "Meetings and the board"),
    Group("pets_and_leasing", "Pets and leasing"),
    Group("fines_and_approvals", "Fines and approvals"),
    Group("upkeep", "Who looks after what"),
)

FREQUENCIES = ("monthly", "quarterly", "annual")
SHORT_TERM = ("allowed", "prohibited")
SILENCE = ("approved", "denied")
ASSOCIATION = "association"
OWNER = "owner"
SHARED = "shared"
PARTIES = (ASSOCIATION, OWNER, SHARED)

LEASE_RULE = "minimum_lease_months"
SHORT_TERM_RULE = "short_term_rentals"

STATE_NAMES = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "DC": "District of Columbia",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
}

MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _upkeep(name: str, label: str, what: str) -> Rule:
    return Rule(
        name=f"maintenance_{name}",
        label=label,
        asks=f"Who maintains {what}: the association, the owner, or both.",
        group="upkeep",
        kinds=(CHOICE,),
        choices=PARTIES,
    )


SHEET_RULES: tuple[Rule, ...] = (
    Rule(
        "assessment_frequency",
        "How often assessments are due",
        "How often the regular assessments are due.",
        "money",
        (CHOICE,),
        FREQUENCIES,
    ),
    Rule(
        "late_fee",
        "Late fee",
        (
            "The fee added to an assessment that is paid late: an amount, or a "
            "percent of what is overdue. No late fee is an amount of 0."
        ),
        "money",
        (CENTS, PERCENT),
    ),
    Rule(
        "late_fee_grace_days",
        "Grace period",
        "How many days after the due date an assessment can be paid with no fee.",
        "money",
        (DAYS,),
    ),
    Rule(
        "overdue_interest_percent",
        "Interest on what is overdue",
        (
            "The yearly interest on an overdue assessment. No interest is 0 "
            "percent, and not a rule that is not set."
        ),
        "money",
        (PERCENT,),
    ),
    Rule(
        "special_assessment_board_limit_percent",
        "The board's limit on special assessments",
        (
            "The largest special assessment the board can levy without a vote of "
            "the owners, as a percent of the budget."
        ),
        "money",
        (PERCENT,),
    ),
    Rule(
        "annual_meeting_month",
        "Annual meeting",
        "The month the annual meeting of the owners is held in.",
        "meetings",
        (MONTH,),
    ),
    Rule(
        "fiscal_year_start_month",
        "First month of the fiscal year",
        "The month the fiscal year begins in.",
        "meetings",
        (MONTH,),
    ),
    Rule(
        "meeting_notice_days",
        "Notice of a meeting",
        "How many days before a meeting of the owners its notice is given at least.",
        "meetings",
        (DAYS,),
    ),
    Rule(
        "quorum_percent",
        "Quorum",
        "The percent of the owners that is a quorum at a meeting of the owners.",
        "meetings",
        (PERCENT,),
    ),
    Rule(
        "amendment_vote_percent",
        "Vote to amend the declaration",
        "The percent of the owners that must approve a change to the declaration.",
        "meetings",
        (PERCENT,),
    ),
    Rule(
        "board_size",
        "Number of directors",
        "How many directors the board has.",
        "meetings",
        (COUNT,),
    ),
    Rule(
        "board_term_years",
        "Length of a term",
        "How many years a director's term lasts.",
        "meetings",
        (YEARS,),
    ),
    Rule(
        "pet_limit",
        "Number of pets",
        "The most pets that can be kept in one home.",
        "pets_and_leasing",
        (COUNT,),
        may_be_none=True,
    ),
    Rule(
        "pet_weight_limit_lbs",
        "Weight of a pet",
        "The most a pet can weigh, in pounds.",
        "pets_and_leasing",
        (POUNDS,),
        may_be_none=True,
    ),
    Rule(
        "rental_cap_percent",
        "Share of homes leased",
        "The most homes that can be leased at one time, as a percent of all homes.",
        "pets_and_leasing",
        (PERCENT,),
        may_be_none=True,
    ),
    Rule(
        LEASE_RULE,
        "Shortest lease",
        "The shortest term a home can be leased for, in months.",
        "pets_and_leasing",
        (MONTHS,),
        may_be_none=True,
    ),
    Rule(
        SHORT_TERM_RULE,
        "Short-term rentals",
        "Whether short-term rentals are allowed or prohibited.",
        "pets_and_leasing",
        (CHOICE,),
        SHORT_TERM,
        may_be_none=True,
    ),
    Rule(
        "fine_first_cents",
        "First fine",
        "The fine for a first violation of the rules.",
        "fines_and_approvals",
        (CENTS,),
    ),
    Rule(
        "fine_second_cents",
        "Second fine",
        "The fine for a second violation.",
        "fines_and_approvals",
        (CENTS,),
    ),
    Rule(
        "fine_later_cents",
        "Later fine",
        "The fine for each violation after the second.",
        "fines_and_approvals",
        (CENTS,),
    ),
    Rule(
        "hearing_notice_days",
        "Notice of a hearing",
        "How many days before a hearing on a fine its notice is given at least.",
        "fines_and_approvals",
        (DAYS,),
    ),
    Rule(
        "architectural_response_days",
        "Days to decide an architectural request",
        (
            "How many days the association has to decide a request to change the "
            "outside of a home."
        ),
        "fines_and_approvals",
        (DAYS,),
    ),
    Rule(
        "architectural_no_response",
        "What silence on a request means",
        "What a request to change a home counts as when nobody answers it in time.",
        "fines_and_approvals",
        (CHOICE,),
        SILENCE,
    ),
    _upkeep("roofs", "Roofs", "the roofs"),
    _upkeep("exterior_walls", "Outside walls", "the outside walls"),
    _upkeep("windows_and_doors", "Windows and doors", "the windows and doors"),
    _upkeep("balconies_and_patios", "Balconies and patios", "balconies and patios"),
    _upkeep(
        "plumbing_within_a_home",
        "Plumbing in a home",
        "the plumbing that serves one home",
    ),
    _upkeep(
        "plumbing_serving_several_homes",
        "Plumbing that serves several homes",
        "the plumbing that serves several homes",
    ),
    _upkeep("heating_and_cooling", "Heating and cooling", "heating and cooling"),
    _upkeep("lot_landscaping", "A lot's landscaping", "the landscaping of a lot"),
    _upkeep("common_areas", "Common areas", "the common areas"),
)

# Read, held to what the product has, and never recorded.
READ_ONLY: tuple[Rule, ...] = (
    Rule(
        "unit_count",
        "Number of homes",
        "How many homes, units or lots the association has in all.",
        None,
        (COUNT,),
    ),
    Rule(
        "state",
        "State",
        "The state the property lies in, by its two letters.",
        None,
        (CHOICE,),
        tuple(STATE_NAMES),
    ),
)
RULES = (*SHEET_RULES, *READ_ONLY)
SHEET_RULE_NAMES = tuple(rule.name for rule in SHEET_RULES)
RULE_NAMES = tuple(rule.name for rule in RULES)

_BY_NAME = {rule.name: rule for rule in RULES}


def rule_of(name: object) -> Rule | None:
    """The rule of that name, or None."""
    return _BY_NAME.get(name) if isinstance(name, str) else None


def rules_of(group: str) -> tuple[Rule, ...]:
    """The rules of a group, in the sheet's order."""
    return tuple(rule for rule in SHEET_RULES if rule.group == group)


# --- A value -------------------------------------------------------------------------


@dataclass(frozen=True)
class Value:
    """What a rule is said to be: a number with its kind, a choice, no rule,
    or a person's own text."""

    kind: str
    number: int | None = None
    choice: str | None = None
    text: str | None = None


def same_value(one: Value, other: Value) -> bool:
    """Whether two values say the same: the kind, and the number or the
    choice. A text is never the same as another kind."""
    return one == other


def kind_fits(rule: Rule, value: Value) -> bool:
    """Whether a value has a form this rule can have: a kind of its row, with
    a whole number or one of its choices and nothing beside it. A text is no
    kind of a row."""
    if value.text is not None:
        return False
    if value.kind == NO_RULE:
        return rule.may_be_none and value.number is None and value.choice is None
    if value.kind not in rule.kinds:
        return False
    if value.kind == CHOICE:
        return value.number is None and value.choice in rule.choices
    number = value.number
    if value.choice is not None or type(number) is not int:
        return False
    if value.kind == MONTH:
        return 1 <= number <= len(MONTH_NAMES)
    return 0 <= number <= MAX_NUMBER


# --- The text ------------------------------------------------------------------------

_DASHES = "-\u2010\u2011\u2012\u2013\u2014\u2212"
_JOINED_WORDS = re.compile(rf"(?<=[^\W\d_])[{_DASHES}](?=[^\W\d_])")
# A comma or a colon inside a figure, as in "$1,250.00", ends no clause.
_CLAUSE_END = re.compile(r"[,;:](?![0-9])|(?<![0-9])[,;:]")


def _sentences(quotation: str) -> list[str]:
    """The sentences of a quotation, one after another and none twice. The
    last can lack its mark."""
    text = one_spaced(quotation)
    pieces = []
    start = 0
    for end in sorted({*sentence_bounds(text)[1], len(text)}):
        if piece := text[start:end].strip():
            pieces.append(piece)
        start = end
    return pieces


def _spaced(text: str) -> str:
    """A text in lower case in which a hyphen between two words is a space
    and an apostrophe is the straight one."""
    return _JOINED_WORDS.sub(" ", text.lower().replace("\u2019", "'"))


def _words(text: str) -> list[str]:
    return re.findall(r"[\w']+", text)


def _clauses(sentence: str) -> list[str]:
    return [piece.strip() for piece in _CLAUSE_END.split(sentence)]


# --- The numbers of a sentence -------------------------------------------------------

_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
_UNITS |= {"six": 6, "seven": 7, "eight": 8, "nine": 9}
_TEENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14}
_TEENS |= {"fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18}
_TEENS |= {"nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60}
_TENS |= {"seventy": 70, "eighty": 80, "ninety": 90}
_SCALES = ("hundred", "thousand")
_NUMBER_WORDS = frozenset({*_UNITS, *_TEENS, *_TENS, *_SCALES})

_TOKEN = re.compile(
    r"[0-9]+(?:st|nd|rd|th)\b|\.?[0-9](?:[0-9.,/]*[0-9])?|[^\W\d_]+|\S",
    re.IGNORECASE,
)
_FIGURES = re.compile(r"0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+")
_AMOUNT = re.compile(r"(0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+)(?:\.([0-9]{2}))?")

# The words of each unit, and which units are of one family: a number that
# is joined to another of its family, as in "$25.00 or 5 percent" and "30
# days or one month", is no plain value.
_UNIT_WORDS: dict[str, tuple[str, ...]] = {
    PERCENT: ("percent", "%"),
    DAYS: ("day", "days"),
    "weeks": ("week", "weeks"),
    MONTHS: ("month", "months"),
    YEARS: ("year", "years"),
    # "A 25-pound limit", as "a 30-day notice" stands in the spec.
    POUNDS: ("pounds", "pound", "lb", "lbs"),
}
_UNIT_OF = {word: unit for unit, words in _UNIT_WORDS.items() for word in words}
_CHARGE = "charge"
_TIME = "time"
_FAMILY = {
    CENTS: _CHARGE,
    PERCENT: _CHARGE,
    DAYS: _TIME,
    "weeks": _TIME,
    MONTHS: _TIME,
    YEARS: _TIME,
    POUNDS: POUNDS,
}
_COUNTED = {
    "board_size": ("directors", "members", "persons"),
    "unit_count": ("homes", "units", "lots"),
}
# What stands after a bare number that counts something else than pets.
_NO_PETS = frozenset(
    {*_UNIT_OF, "dollar", "dollars", "foot", "feet", "inch", "inches", "hour"}
    | {"hours", "minutes", "homes", "units", "lots", "owners", "members"}
    | {"am", "pm", "o"}
    # "No more than 2 may be kept" counts pets.
    | {name.lower() for name in MONTH_NAMES if name != "May"}
)
_MONTH_WORDS = frozenset(name.lower() for name in MONTH_NAMES)
_BUSINESS = frozenset({"business", "working", "work", "banking", "court", "week"})

# What makes a number before which it stands a place and no quantity.
_PLACES = frozenset(
    {"section", "sections", "article", "articles", "paragraph", "paragraphs"}
    | {"subsection", "rule", "rules", "clause", "exhibit", "schedule", "chapter"}
    | {"page", "part", "lot", "unit", "resolution", "\u00a7"}
)
# What makes a number after which it stands another number.
_TIMES_OVER = frozenset({"twice", "thrice", "double", "triple", "times", "half"})
_PART_OF = frozenset({"half", "halves", "quarter", "quarters"})
_PART_OF |= {
    part + ending
    for part in ("third", "fourth", "fifth", "sixth", "seventh", "eighth", "ninth")
    + ("tenth", "twelfth", "twentieth", "hundredth")
    for ending in ("", "s")
}
_CURRENCIES = frozenset("$\u20ac\u00a3")
_OPEN, _CLOSE = frozenset("(["), frozenset(")]")


def _whole(figure: str) -> int | None:
    """The whole number a figure writes, or None: "1,204" is one, and "1.5",
    ".75" and a figure longer than any bylaw's are none."""
    digits = figure.replace(",", "")
    if len(digits) > MAX_DIGITS or _FIGURES.fullmatch(figure) is None:
        return None
    return int(digits)


def _is_fraction(token: str) -> bool:
    """Whether a token writes a part of one: "1/2", "\u00bd", "eighths"."""
    return (
        token in _PART_OF
        or "/" in token[1:]
        or (len(token) == 1 and token.isnumeric() and not token.isdigit())
    )


def number_in_words(words: Sequence[str]) -> int | None:
    """The whole number some English words write, or None: "forty five", "one
    hundred and twenty", "one thousand two hundred"."""
    rest = list(words)
    if "thousand" in rest:
        at = rest.index("thousand")
        many = _below_thousand(rest[:at])
        after = rest[at + 1 :]
        if after[:1] == ["and"]:
            after = after[1:] or ["and"]
        less = _below_thousand(after) if after else 0
        return None if not many or less is None else 1000 * many + less
    return _below_thousand(rest)


def _below_thousand(words: list[str]) -> int | None:
    total = 0
    if "hundred" in words:
        if len(words) < 2 or words[1] != "hundred" or not _UNITS.get(words[0]):
            return None
        total = 100 * _UNITS[words[0]]
        words = words[2:]
        if not words:
            return total
        if words[0] == "and":
            words = words[1:]
    match words:
        case [one] if one in _UNITS or one in _TEENS or one in _TENS:
            return total + (_UNITS | _TEENS | _TENS)[one]
        case [tens, unit] if tens in _TENS and _UNITS.get(unit):
            return total + _TENS[tens] + _UNITS[unit]
    return None


@dataclass(frozen=True)
class _Quantity:
    """A number of a sentence with the unit that stands right after it.
    `value` is None where it is no whole number, or, for an amount, no whole
    number of cents. `unit` is None where the next word is no unit's, and
    `next_word` is that word. `start` and `end` are places among the tokens,
    and `begins` and `ends` among the characters, a dollar sign included."""

    start: int
    end: int
    begins: int
    ends: int
    value: int | None
    unit: str | None
    next_word: str
    clause: int


class _Numbers:
    """The numbers of one sentence, each with what makes it plain or not."""

    def __init__(self, sentence: str) -> None:
        text = sentence.lower()
        marks = [mark.start() for mark in _CLAUSE_END.finditer(text)]
        self.text = text
        self.tokens: list[str] = []
        self.spans: list[tuple[int, int]] = []
        self.clauses: list[int] = []
        passed = 0
        for token in _TOKEN.finditer(text):
            while passed < len(marks) and marks[passed] < token.start():
                passed += 1
            self.tokens.append(token.group())
            self.spans.append(token.span())
            self.clauses.append(passed)
        self.quantities = list(self._read())

    def at(self, place: int) -> str:
        return self.tokens[place] if 0 <= place < len(self.tokens) else ""

    def _number_from(self, start: int) -> tuple[int, int | None] | None:
        """The place after the number that begins at `start`, and its value;
        or None where none begins there. A run of number words is taken
        whole, so that "one hundred and twenty" is never read as twenty."""
        token = self.at(start)
        if re.match(r"\.?[0-9]", token):
            return start + 1, _whole(token)
        if token not in _NUMBER_WORDS:
            return None
        words = [token]
        end = start + 1
        while True:
            step = end
            joins = self.at(step) == "and" and words[-1] in _SCALES
            if joins or (self.at(step) and self.at(step) in _DASHES):
                step += 1
            if self.at(step) not in _NUMBER_WORDS:
                break
            words += (["and"] if self.at(end) == "and" else []) + [self.at(step)]
            end = step + 1
        return end, number_in_words(words)

    def _read(self) -> Iterator[_Quantity]:
        place = 0
        while place < len(self.tokens):
            number = self._number_from(place)
            if number is None:
                place += 1
                continue
            start, (end, value) = place, number
            is_amount = self.at(start - 1) in _CURRENCIES and start > 0
            if is_amount:
                value = self._cents(start)
            elif self.at(end) in _OPEN and self.at(end):
                # "Forty-five (45)": one number written twice, or no number
                # where the two differ.
                again = self._number_from(end + 1)
                if again is not None and self.at(again[0]) in _CLOSE:
                    value = value if value == again[1] else None
                    end = again[0] + 1
            yield self._with_unit(start, end, value, is_amount)
            place = end

    def _cents(self, start: int) -> int | None:
        """The cents of the figure after a dollar sign. A number in words
        beside it, as "fifty dollars ($50.00)" and "$50.00 (fifty dollars)",
        must be the same."""
        amount = _AMOUNT.fullmatch(self.at(start))
        whole = None if amount is None else _whole(amount[1])
        after = self.at(start + 1)
        if (
            amount is None
            or whole is None
            or self.at(start - 1) != "$"
            or after in {"million", "billion", *_SCALES}
            or (after not in _PART_OF and _is_fraction(after))
        ):
            return None
        cents = 100 * whole + int(amount[2] or 0)
        before = start - 2
        if before > 0 and self.at(before) in _OPEN:
            before -= 1
            if self.at(before) in ("dollar", "dollars"):
                before -= 1
            words: list[str] = []
            while self.at(before) in _NUMBER_WORDS or (
                words and self.at(before) in (*_DASHES, "and")
            ):
                if self.at(before) not in _DASHES:
                    words.insert(0, self.at(before))
                before -= 1
            if words and words[0] == "and":
                words.pop(0)
            if words and number_in_words(words) != cents // 100:
                return None
        if after in _OPEN and after:
            again = self._number_from(start + 2)
            if (
                again is not None
                and self.at(again[0]) in ("dollar", "dollars", "and", *_CLOSE)
                and again[1] != cents // 100
            ):
                return None
        return cents

    def _with_unit(
        self, start: int, end: int, value: int | None, is_amount: bool
    ) -> _Quantity:
        clause = self.clauses[start]
        begins, ends = self.spans[start - is_amount][0], self.spans[end - 1][1]
        if is_amount:
            return _Quantity(start, end, begins, ends, value, CENTS, "", clause)
        after = end
        while self.at(after) and self.at(after) in (*_DASHES, "calendar"):
            after += 1
        word = self.at(after)
        unit = _UNIT_OF.get(word)
        return _Quantity(start, end, begins, ends, value, unit, word, clause)

    # What makes a number no plain one.

    def _is_changed(self, one: _Quantity) -> bool:
        """Whether what stands before the number makes it a place in a
        document or another number: "Section 5", "twice 30", "one half (1/2)
        of one"."""
        before = one.start - (2 if one.unit == CENTS else 1)
        if self.at(before) == "not" or self.at(before) in _PLACES | _TIMES_OVER:
            return True
        # "Rule No. 7", and the day in "on May 1".
        if self.at(before) == "." and self.at(before - 1) in ("no", "nos"):
            return True
        if one.unit is None and self.at(before) in _MONTH_WORDS:
            return True
        if self.at(before) in ("a", "an"):
            before -= 1
        part = before - 1
        if self.at(part) and self.at(part) in _CLOSE:
            part -= 1
        return self.at(before) == "of" and _is_fraction(self.at(part))

    def _is_joined(self, one: _Quantity, two: _Quantity) -> bool:
        """Whether two numbers that follow each other are one range or a
        choice of two: "10 to 14 days", "$25.00 or $50.00", "between 5 and 10
        percent", "three nor more than seven directors"."""
        family = _FAMILY.get(two.unit or "")
        # The second of "$25-50" and "5 percent to 10" lacks its sign.
        is_bare = two.unit is None
        if one.unit is not None and not is_bare and _FAMILY.get(one.unit) != family:
            return False
        between = [
            token
            for token in self.tokens[one.end : two.start]
            if token not in {*_CURRENCIES, *_OPEN, *_CLOSE, "calendar", *_BUSINESS}
        ]
        if one.unit is not None and between and between[0] in _UNIT_OF:
            between.pop(0)
        elif between and between[0] == two.next_word and two.next_word:
            # "3 directors or 5 directors".
            between.pop(0)
        if not between:
            return False
        if between in (["to"], ["or"], ["through"], ["up", "to"], ["or", "up", "to"]):
            return True
        if len(between) == 1 and between[0] in _DASHES:
            return True
        if between == ["and"]:
            return "between" in self.tokens[max(0, one.start - 4) : one.start]
        if between[-1] != "than" or not _COMPARED.fullmatch(" ".join(between)):
            return False
        # "At least 10 days and not more than 60 days before it" states a
        # least number and a most one, each whole. Of a number of days or of
        # months a rule asks for the least, and which is meant the person
        # reads; of anything else it is a range.
        return one.unit is None or one.unit not in (DAYS, MONTHS)

    def is_least_of_two(self, place: int) -> bool:
        """Whether a number is the 10 of "not less than ten (10) nor more than
        sixty (60) days": a least, whose unit stands after the most alone."""
        if place + 1 >= len(self.quantities):
            return False
        one, two = self.quantities[place], self.quantities[place + 1]
        return (
            one.unit is None
            and one.value is not None
            and two.unit in (DAYS, MONTHS, YEARS)
            and _NOT_LESS.search(self.before(one)) is not None
            and _NOR_MORE.fullmatch(self.text[one.ends : two.begins]) is not None
        )

    def is_plain(self, place: int) -> bool:
        """Whether the number at that place among the quantities is a plain
        one: neither changed nor half of a range, and nor is the one it
        writes once more. It looks back at one number and no further, so that
        a long chain of them costs no more than its length."""
        return self._is_plain_itself(place) and (
            not self._echoes(place) or self._is_plain_itself(place - 1)
        )

    def _is_plain_itself(self, place: int) -> bool:
        one = self.quantities[place]
        if one.value is None or self._is_changed(one):
            return False
        if place and self._is_joined(self.quantities[place - 1], one):
            return False
        return not (
            place + 1 < len(self.quantities)
            and self._is_joined(one, self.quantities[place + 1])
        )

    def _echoes(self, place: int) -> bool:
        """Whether a number is the one before it once more in brackets, as
        the 1 of "one percent (1%)"."""
        if place == 0:
            return False
        one, two = self.quantities[place - 1], self.quantities[place]
        return (
            one.unit == two.unit == PERCENT
            and two.start == one.end + 2
            and self.at(two.start - 1) in _OPEN
        )

    def counts_pets(self, one: _Quantity) -> bool:
        """Whether a bare number can be one of pets: nothing else that is
        known to be counted stands after it, and it is no hour of a day."""
        after = self.tokens[one.end : one.end + 3]
        return (
            one.unit is None
            and one.next_word not in _NO_PETS
            and after not in (["a", ".", "m"], ["p", ".", "m"])
            and not (after[:1] == [":"] and after[1:2] and after[1].isdigit())
            # A sentence ends at "Rule No.", and the next begins with the "7".
            and not (
                one.start == 0
                and self.at(0).isdigit()
                and one.next_word not in ("pet", "pets", "animals", "dogs", "cats")
            )
            # "40 or fewer pounds".
            and not (after[:1] == ["or"] and after[-1] in _NO_PETS)
        )

    def is_at_most(self, place: int) -> bool:
        """Whether a number is worded as the most of something: "up to 5",
        "may not exceed 5", "5 or less"."""
        return self._is_bound(place, _MOST_BEFORE, _OR_LESS)

    def is_at_least(self, place: int) -> bool:
        """Whether a number is worded as the least of something: "at least
        5", "a minimum of 5", "5 or more"."""
        return self._is_bound(place, _LEAST_BEFORE, _OR_MORE)

    def _is_bound(
        self, place: int, before: re.Pattern[str], after: re.Pattern[str]
    ) -> bool:
        places = [place, place - 1] if self._echoes(place) else [place]
        return any(
            before.search(self.before(self.quantities[one]))
            or after.match(self.after(self.quantities[one]))
            for one in places
        )

    def before(self, one: _Quantity) -> str:
        """The 80 characters before a number."""
        return self.text[max(0, one.begins - 80) : one.begins]

    def after(self, one: _Quantity) -> str:
        """The 80 characters after a number."""
        return self.text[one.ends : one.ends + 80]

    def is_yearly(self, place: int) -> bool:
        """Whether a percent is said to be one of a year, and nothing up to
        the next percent says that it comes again within the year: "18
        percent per annum (1.5 percent per month)"."""
        one = self.quantities[place]
        if not (
            _A_YEAR_BEFORE.search(self.before(one))
            or _A_YEAR_AFTER.match(self.after(one))
        ):
            return False
        then = place + 1
        while then < len(self.quantities) and (
            self.quantities[then].unit != PERCENT or self._echoes(then)
        ):
            then += 1
        end = self.quantities[then].begins if then < len(self.quantities) else None
        said = _COMPOUNDED.sub("", _spaced(self.text[one.ends : end]))
        return _RECURS.search(said) is None

    def recurs(self, one: _Quantity) -> bool:
        """Whether an amount or a percent is said to come again within the
        year: "1 percent a month", "one percent (1%) monthly", "$25.00
        weekly"."""
        after = one.end + (1 if one.unit == PERCENT else 0)
        if self.at(after) and self.at(after) in _OPEN:
            closes = [
                place
                for place in range(after, after + 6)
                if self.at(place) and self.at(place) in _CLOSE
            ]
            after = closes[0] if closes else after
        while self.at(after) and self.at(after) in _CLOSE:
            after += 1
        if self.at(after) in ("daily", "weekly", "monthly", "quarterly"):
            return True
        return self.at(after) in ("a", "per", "each", "every", "/") and self.at(
            after + 1
        ) in ("day", "week", "month", "quarter")

    def counts_some_days(self, one: _Quantity) -> bool:
        """Whether a number of days is one of business days, or leaves some
        days out."""
        clause = [
            token
            for token, at in zip(self.tokens, self.clauses, strict=True)
            if at == one.clause
        ]
        for place, token in enumerate(clause):
            if token in ("weekday", "weekdays", "workday", "workdays"):
                return True
            if token in _BUSINESS and clause[place + 1 : place + 2] in (
                ["day"],
                ["days"],
            ):
                return True
        return _DAYS_LEFT_OUT.search(self.text) is not None


_COMPARED = re.compile(
    r"(?:, )?(?:(?:and|nor|or|but) )?(?:in no event )?(?:not |no )?"
    r"(?:more|less|fewer|greater|later|sooner) than"
)
# What before or after a number makes it the most or the least of something.
_WORDS_ON = r"\b(?: [a-z']+){0,3}\W{0,3}$"
_MOST_BEFORE = re.compile(
    r"\b(?:(?:more|greater|longer|later|earlier|higher|larger) than"
    r"|exceed(?:s|ed|ing)?"
    rf"|in excess of|at most|maximum|up to){_WORDS_ON}"
    r"|\b(?:within|over|beyond|above)\W{1,3}$"
)
_LEAST_BEFORE = re.compile(
    r"\b(?:(?:less|fewer|lower|smaller|shorter|sooner) than|at least|minimum"
    rf"|(?:start|starts|starting|begin|begins|beginning) (?:at|with)){_WORDS_ON}"
    r"|\b(?:under|below|range from|ranging from)\W{1,3}$"
)
_OR_THEN = r"\W{0,3}(?:[a-z%]+\W{1,3}){0,2}?(?:or|and)(?: [a-z]+){0,2} "
_OR_LESS = re.compile(rf"{_OR_THEN}(?:less|fewer|lower|shorter|smaller|under|below)\b")
_OR_MORE = re.compile(
    rf"{_OR_THEN}(?:more|greater|higher|larger|longer|over|above|up)\b"
)
_LESS_THAN = re.compile(rf"\b(?:less|fewer|shorter) than{_WORDS_ON}")
# "Not less than 10 nor more than 60 days".
_NOT_LESS = re.compile(
    r"\b(?:(?:not|no|nor) (?:less|fewer) than|at least|a minimum of) $"
)
_NOR_MORE = re.compile(
    r" (?:nor|or|(?:and|but) (?:not|no)) (?:more|greater|longer) than "
)
# "Not later than ten days before the meeting" is a least, and "no sooner
# than" a most.
_NOT_LATER = re.compile(r"\b(?:no|not|never) later than\W{1,3}$")
_SOONER = re.compile(r"\bsooner than\W{1,3}$")
_BEFORE_THAT = re.compile(
    r"\W{0,3}(?:calendar )?days?,? (?:before|prior to|in advance|ahead of)\b"
)
# A margin over another rate is no rate.
_OVER_ANOTHER = re.compile(
    r" ?(?:percent|%)(?: ?\([0-9]+ ?(?:percent|%)\))?(?: (?:simple|interest|points?"
    r"|(?:a|per) (?:year|annum))){0,3}"
    r" (?:above|over|below|under|higher|lower|more|less|greater|in excess)\b"
)
_A_YEAR_BEFORE = re.compile(
    r"(?<!\bsemi[- ])(?<!\bbi[- ])(?<!\bhalf[- ])\b(?:annual|yearly)"
    r"(?: [a-z]+){0,3}\W{0,3}$"
)
_A_YEAR_AFTER = re.compile(
    r" ?(?:percent|%)(?: ?\([0-9]+ ?(?:percent|%)\))?(?: simple)?(?: interest)?"
    r" (?:(?:a|per|each|every) (?:year|annum)|annually|yearly)\b"
)
_DAYS_LEFT_OUT = re.compile(
    r"\b(?:exclud\w*|exclusive of|not (?:counting|including)|except(?:ing)?|other than)"
    r"\b[^.;]*\b(?:weekends?|holidays?|saturdays?|sundays?)\b"
    r"|\b(?:weekends?|holidays?|saturdays?|sundays?)\b[^.;]*"
    r"\b(?:excluded|excepted|not (?:be )?(?:count|counted|included))\b"
    r"|\b(?:in|means?|meaning|being|are) (?:business|working|banking|court)[ -]days\b"
)


# --- What is no plain amount and no plain percent ------------------------------------

# What can stand between "each" and "day": "for each and every additional day",
# "every thirty days".
_SUCH = (
    r"(?:(?:and|every|such|calendar|additional|further|other|successive|consecutive"
    r"|subsequent|following|later|full|whole|partial|business|[0-9]+|\([0-9]+\)"
    rf"|{'|'.join(sorted(_NUMBER_WORDS))}) ){{0,3}}"
)
_COMPOUND = re.compile(
    r"\b(?:greater|greatest|lesser|least|higher|highest|lower|lowest|larger|largest"
    r"|smaller|smallest) of\b"
    r"|\bwhichever\b|\bif (?:it is |that is )?(?:greater|higher|more|less|lower)\b"
    r"|\b(?:double|twice|triple|multiplied)\b|\bplus\b|\bprime\b|\bdiscount rate\b"
)
# What makes a figure come again.
_RECURS = re.compile(
    r"\bper diem\b|\bdaily\b|\b(?:per|each|every) day\b|/ ?day\b"
    rf"|(?<!\bof )\b(?:per|each|every) {_SUCH}(?:days?|weeks?|months?|quarters?)\b"
    rf"|\b(?:per|each|every) {_SUCH}(?:[0-9]+[- ]?|twenty four )hours?\b"
    r"|\bby the (?:day|week|month|quarter)\b"
    # "5 percent of the monthly assessment" comes once.
    r"|\b(?:weekly|monthly|quarterly)\b"
    r"(?! (?:assessments?|dues|instal?lments?|payments?|charges?|fees?)\b)"
)
# What makes a fee, a fine or a rate one that grows.
_GROWS = re.compile(
    r"\b(?:ris(?:e|es|ing)|increas\w*|escalat\w*|doubl(?:es|ed|ing)|tripl(?:es|ed|ing))\b"
)
# "Compounded monthly" says how a yearly rate is worked out.
_COMPOUNDED = re.compile(r"\bcompounded (?:daily|weekly|monthly|quarterly|annually)\b")
# What makes a rate of interest one of a month or of some days, where it is
# not said to be yearly.
_WITHIN_A_YEAR = re.compile(
    r"\b(?:hours?|days?|daily|diem|weeks?|weekly|months?|monthly|quarters?|quarterly"
    r"|(?:semi|bi|half) ?(?:annual(?:ly)?|years?|yearly|weekly|monthly))\b"
    # "12 percent on each overdue installment" is of a year.
    r"|(?<!\bon )(?<!\bof )(?<!\bto )\b(?:per|each|every) (?:[a-z]+ ){0,2}"
    r"(?:periods?|instal?lments?)\b"
)
# "5 percent, but not less than $25.00" is the greater of the two in other
# words, and "$25.00 together with 5 percent" is both. So an amount and a
# percent in one sentence are no plain figure, but for a fee beside a rate of
# interest with no such bound.
_BOUND = re.compile(
    r"\b(?:less than|more than|at least|at most|exceed(?:s|ing)?|minimum|maximum"
    r"|up to|but|capped|cap)\b"
)
# What makes "no late fee" the fee of some cases and not of all.
_CONDITION = re.compile(
    r"\b(?:until|till|unless|before|except|excepting|if|when|where|while|within"
    r"|during|provided|exceeds?|exceeding|excess|more than|greater than|other than"
    r"|over|above|first|waive\w*|refund\w*|notice|deposits?|prepaid|paid"
    r"|payable (?:by|to))\b"
)
# What says that something is charged, or that there is no such thing.
_CHARGING = re.compile(
    r"\b(?:charge[sd]?|add(?:s|ed)?|owe[sd]?|due|lev(?:y|ies|ied)|impose[sd]?"
    r"|assesse[sd]|collect(?:s|ed)?|accrues?|runs?|bears?|there (?:is|are|shall be)"
    r"|payable)\b"
)
# The words of a plain sentence on it, and those that a fee has beside them: an
# owner who is owed no interest, and none on a late fee, are other matters. So
# is what is done "by the Association". Any other word can make it one of some
# payments, of one owner or of a share in the land, so then it is no 0.
_NONE_CHARGED_WORDS = frozenset(
    _words(
        "no late interest there it is are be shall will may the a an any each all on of"
        " for and or that charge charges charged add adds added owe owed due levy levies"
        " levied impose imposes imposed assessed assesses collect collects collected"
        " accrue accrues run runs bear bears payable association declaration overdue"
        " unpaid assessment assessments amount amounts payment payments balance such"
    )
)
_WORDS_OF_NONE_CHARGED = {
    "late fees?": _NONE_CHARGED_WORDS | {"fee", "fees", "owner", "owners", "owes"},
    "interest": _NONE_CHARGED_WORDS,
}

# "Charge" is a word of charging and of what is charged: no interest on a late
# charge says nothing of an overdue assessment.
_ON_A_CHARGE = re.compile(r"\b(?:on (?:[a-z]+ ){0,3}|late )charges?\b")


def _is_compound(quotation: str, rule: Rule | None = None) -> bool:
    """Whether a quotation words an amount or a percent as more than one
    plain figure. Of a rate of interest what recurs is asked of each percent
    by itself (`is_yearly`), since "18 percent per annum (1.5 percent per
    month)" is its usual wording."""
    text = _COMPOUNDED.sub("", _spaced(quotation))
    if _COMPOUND.search(text) or (
        (rule is None or rule.name != _INTEREST) and _RECURS.search(text)
    ):
        return True
    if rule is not None and rule.name in _EXACT and _GROWS.search(text):
        return True
    for sentence in _sentences(quotation):
        units = {one.unit for one in _Numbers(sentence).quantities}
        text = _spaced(sentence)
        if {CENTS, PERCENT} <= units and (
            _BOUND.search(text) or re.search(r"\binterest\b", text) is None
        ):
            return True
    return False


def _holds_none_charged(sentence: str, what: str) -> bool:
    """Whether a sentence says "no late fee" or "no interest" of every case:
    each word of its clause is one of a plain sentence on that. "No interest
    of a member may be assigned" is another interest."""
    text = _spaced(sentence)
    return _CONDITION.search(text) is None and any(
        re.search(rf"\bno {what}\b", clause) is not None
        and _CHARGING.search(clause) is not None
        and _WORDS_OF_NONE_CHARGED[what].issuperset(_words(clause))
        and _ON_A_CHARGE.search(clause) is None
        for clause in _clauses(text)
    )


# What says that nothing is charged, which is an amount or a percent of 0.
_NONE_CHARGED = {
    ("late_fee", CENTS): "late fees?",
    ("overdue_interest_percent", PERCENT): "interest",
}

# A share of the Board, of the directors, of those who came or of the lenders
# is none of the owners.
_OF_OTHERS = (
    r"(?: (?:votes?|approval|consent))? of (?:(?:[\w']+ ){0,5}?(?:board|directors?"
    r"|trustees|committee|mortgagees|lenders)|(?:the|a) quorum"
    r"|(?:all |the )?(?:of )?those (?:present|voting|attending))\b"
)
_SHARE_OF_OTHERS = re.compile(rf" ?(?:percent|%)\)?(?: ?\([^()]*\))?{_OF_OTHERS}")
_QUORUM_OF_OTHERS = re.compile(
    r"\bquorum (?:of|for) (?:[\w']+ ){0,4}?(?:board|directors?|trustees|committee)\b"
)
_FRACTIONS = {
    67: re.compile(
        r"\btwo thirds\b(?! of (?:(?:one|1|a) percent|a majority)\b)"
        rf"(?!{_OF_OTHERS})"
    ),
    75: re.compile(
        r"\bthree quarters\b(?! of (?:(?:one|1|a) percent|a majority)\b)"
        rf"(?!{_OF_OTHERS})"
    ),
    51: re.compile(
        r"(?<!\bless than )(?<!\bnot )(?<!\bnot be )(?<!thirds of )(?<!quarters of )"
        rf"\ba majority\b(?!{_OF_OTHERS})"
    ),
}
_VOTES = ("quorum_percent", "amendment_vote_percent")

_INTEREST = "overdue_interest_percent"
# Of these the number itself is asked for: neither the most nor the least of
# something is it, as "up to $25.00" is no late fee of $25.00. A limit on
# special assessments, on pets and on the homes leased is a most by its
# sense.
_EXACT = frozenset(
    {"late_fee", _INTEREST, "fine_first_cents", "fine_second_cents"}
    | {"fine_later_cents", "board_size", "board_term_years", "unit_count"}
)
# Of these the least is asked for, and a most is another number.
_LEAST = frozenset({LEASE_RULE, "meeting_notice_days", "hearing_notice_days"})
# How long a home was owned or lived in, and a renewal, is no lease's term.
_NO_LEASE = re.compile(
    r"\b(?:own(?:s|ed|ing|ership)?|occup\w*|renew\w*|acqui\w*|purchas\w*)\b"
)
_OF_A_TERM = re.compile(
    r"\b(?:terms?|serv(?:e|es|ed|ing)|(?:re)?elect(?:s|ed)?|(?:in|of|holds?|take) office)\b"
)
_SOME_NOT = re.compile(r"\b(?:no|not|nor|never|neither|cannot|prohibit\w*|forbid\w*)\b")


def _is_another_bound(rule: Rule, numbers: _Numbers, place: int) -> bool:
    """Whether a number is a most or a least where the rule asks for
    another."""
    if rule.name in _EXACT:
        return numbers.is_at_most(place) or numbers.is_at_least(place)
    if rule.name == "pet_limit":
        # "Three or more pets are prohibited."
        return numbers.is_at_least(place)
    if rule.name not in _LEAST:
        return False
    one = numbers.quantities[place]
    before = numbers.before(one)
    if one.unit == DAYS and _BEFORE_THAT.match(numbers.after(one)):
        if _NOT_LATER.search(before):
            return False
        if _SOONER.search(before):
            return True
    return numbers.is_at_most(place) or (
        # "Not less than 6 months" is a least, and "less than 6 months" none.
        _LESS_THAN.search(before) is not None and _SOME_NOT.search(numbers.text) is None
    )


def _is_of_another(rule: Rule, numbers: _Numbers, one: _Quantity) -> bool:
    """Whether what stands beside a number makes it one of another matter
    than the rule's."""
    if rule.name == LEASE_RULE:
        clause = " ".join(
            token
            for token, at in zip(numbers.tokens, numbers.clauses, strict=True)
            if at == one.clause
        )
        return (
            _NO_LEASE.search(clause) is not None
            or re.search(r"\bfirst\W+$", numbers.before(one)) is not None
        )
    if rule.name in _VOTES:
        return _SHARE_OF_OTHERS.match(_spaced(numbers.after(one))) is not None
    if rule.name == _INTEREST:
        return _OVER_ANOTHER.match(numbers.after(one)) is not None
    return False


def _number_held(
    rule: Rule, value: Value, sentence: str, is_by_the_month: bool
) -> bool:
    """Whether one sentence holds a number with its unit, as the table's row
    says. `is_by_the_month` says that the quotation speaks of months, weeks
    or days, so that a rate of interest must be said to be yearly."""
    number, kind = value.number, value.kind
    assert number is not None
    if number == 0 and (rule.name, kind) in _NONE_CHARGED:
        what = _NONE_CHARGED[rule.name, kind]
        if _holds_none_charged(sentence, what):
            return True
    if rule.name in _VOTES and _QUORUM_OF_OTHERS.search(_spaced(sentence)):
        return False
    if rule.name == "board_term_years" and not _OF_A_TERM.search(_spaced(sentence)):
        return False
    fraction = _FRACTIONS.get(number) if rule.name in _VOTES else None
    if fraction is not None and fraction.search(_spaced(sentence)):
        return True
    numbers = _Numbers(sentence)
    for place, quantity in enumerate(numbers.quantities):
        one = quantity
        if rule.name in _LEAST and numbers.is_least_of_two(place):
            one = replace(one, unit=numbers.quantities[place + 1].unit)
        elif not numbers.is_plain(place) or _is_another_bound(rule, numbers, place):
            continue
        if _is_of_another(rule, numbers, one):
            continue
        if rule.name == _INTEREST and is_by_the_month and not numbers.is_yearly(place):
            continue
        years = one.value if one.unit == YEARS else None
        if kind == MONTHS and years is not None and 12 * years == number:
            return True
        if one.value != number:
            continue
        if kind == COUNT:
            if rule.name in _COUNTED:
                if one.next_word in _COUNTED[rule.name] and one.unit is None:
                    return True
            elif numbers.counts_pets(one):
                return True
        elif (
            one.unit == kind
            and not (kind in (CENTS, PERCENT) and numbers.recurs(one))
            and not (kind == DAYS and numbers.counts_some_days(one))
        ):
            return True
    return False


# --- The words of a sentence ---------------------------------------------------------

# How often something comes. What is none of the three choices is tried first,
# so that "semi-annual" and "twice each year" are never annual.
_EACH = r"(?:each|every) (?:calendar |fiscal )?"
_FREQUENCY = re.compile(
    r"(?<!\bnot )(?<!\bnever )\b(?:"
    r"(?P<other>(?:semi|bi|half) ?(?:annual|year|month|week)(?:ly)?|weekly|daily"
    r"|(?:twice|thrice|[\w']+ (?:times|(?:[\w']+ )?instal?lments)) (?:a|per|in a|each|every)"
    r" (?:calendar |fiscal )?(?:year|quarter|month)"
    r"|every (?:other|second|third|fourth|sixth|[0-9]+|two|three|four|six)"
    r" (?:months?|quarters?|years?|weeks?))"
    rf"|(?P<monthly>monthly|{_EACH}month)"
    rf"|(?P<quarterly>quarterly|{_EACH}quarter)"
    # An annual meeting or budget says nothing of how often one pays.
    r"|(?P<annual>annual(?! (?:meetings?|budgets?|reports?|audits?|elections?)\b)"
    rf"|annually|yearly|{_EACH}year))\b"
)
# What ties a frequency to a payment: "payable on the first day of each
# month", "in monthly installments".
_IS_PAID = re.compile(
    r"\b(?:payable|paid|due|instal?lments?)(?: (?!(?:and|or|but|nor)\b)[\w']+){0,8}? $"
)
_IN_PARTS = re.compile(r" (?:[\w']+ )?(?:instal?lments?|payments?)\b")
_JOINED_TO = re.compile(r",? ?(?:(?:and|or|to)(?: (?:in|on|at))? ?)?")


def _frequency_held(choice: str, sentence: str) -> bool:
    """Whether a sentence says of a payment that it comes so often. Where it
    names two frequencies, or installments, only the one that is tied to
    "payable", "due" or "installments" is it; and none is where two are
    joined, as in "monthly or annually", or where that is unclear."""
    text = _spaced(sentence)
    found = list(_FREQUENCY.finditer(text))
    named = {one.lastgroup for one in found}
    if len(named) < 2 and re.search(r"\binstal?lments?\b", text) is None:
        return named == {choice}
    for then, one in zip(found[1:], found[:-1], strict=True):
        between = text[one.end() : then.start()]
        if one.lastgroup != then.lastgroup and _JOINED_TO.fullmatch(between):
            # "Annual monthly assessments", and "monthly or annually".
            return False
    tied = set()
    start = 0
    for one in found:
        if _IS_PAID.search(text[start : one.start()]) or _IN_PARTS.match(
            text[one.end() :]
        ):
            tied.add(one.lastgroup)
        start = one.end()
    return tied == {choice}


def _months_named(number: int, sentence: str) -> Iterator[re.Match[str]]:
    """Each place where the month's name stands. "May" and "march" in lower
    case are a month's only after a word that a month follows: "the owners
    may meet" names none."""
    name = MONTH_NAMES[number - 1]
    if name not in ("May", "March"):
        yield from re.finditer(rf"\b(?P<name>{name})\b", sentence, re.IGNORECASE)
        return
    yield from re.finditer(rf"\b(?P<name>{name})\b", sentence)
    before = r"\b(?:in|of|on|each|every|during|by) "
    yield from re.finditer(rf"{before}(?P<name>{name})\b", sentence, re.IGNORECASE)


_ANY_MONTH = rf"(?:{'|'.join(MONTH_NAMES).lower()})"
_IN_THE = r"(?: (?:in|on|of|the))*"
_ITS_DAY = r"(?: [0-9]{1,2}(?:st|nd|rd|th)?)?"
_MONTH_BEFORE_IT = re.compile(rf"\b{_ANY_MONTH}{_ITS_DAY},? (?:or|and){_IN_THE} $")
_MONTH_AFTER_IT = re.compile(rf"{_ITS_DAY},? (?:or|and){_IN_THE} {_ANY_MONTH}\b")
_YEAR_BEGINS = re.compile(
    r".*\b(?:begin(?:s|ning)?|start(?:s|ing)?|commenc(?:e|es|ing)|from)\b(?P<then>.*)"
)
# What between "begins" and the month makes it another month's.
_YEAR_ENDS = re.compile(
    r"\b(?:end(?:s|ed|ing)?|clos(?:e|es|ing)|to|through|thru|until|till|before|after"
    r"|following|follows|preceding|precedes|prior|next|and|or|meetings?)\b"
)
# The month the very first year began in can be another than each year's.
_FIRST_YEAR = re.compile(r"\b(?:first|initial) (?:fiscal )?year\b")
_NO_MEETING_THEN = re.compile(
    r"\b(?:before|after|following|follows|preceding|precedes|prior|next|until"
    r"|notices?|mail(?:s|ed|ing)?|sent|sends|deliver(?:s|ed|y)?|ballots?|prox(?:y|ies)"
    r"|nominat\w*|budgets?|between|since|from|to|through|(?:later|earlier) than"
    r"|within|fiscal|begin(?:s|ning)?|commenc(?:es?|ing)|first (?:annual )?meeting"
    r"|first annual)\b|\bby (?:the )?(?:(?:first|last|[0-9]+[a-z]*) )?(?:day )?"
    r"(?:of )?$"
)


def _month_held(rule: Rule, number: int, sentence: str) -> bool:
    """Whether the month's name stands there as the rule asks for it: for the
    fiscal year after "begins", "starts", "commences" or "from" in its clause
    with no end between, and for the annual meeting with no "not", "before"
    or "after" before it."""
    for found in _months_named(number, sentence):
        before = _spaced(sentence[: found.start("name")])
        after = _spaced(sentence[found.end("name") :])
        if _MONTH_BEFORE_IT.search(before) or _MONTH_AFTER_IT.match(after):
            continue
        if any(map(_is_not, re.findall(r"[\w']+", before))):
            continue
        clause = _CLAUSE_END.split(before)[-1]
        if rule.name == "fiscal_year_start_month":
            begins = _YEAR_BEGINS.fullmatch(clause)
            if (
                begins is not None
                and _YEAR_ENDS.search(begins["then"]) is None
                and _FIRST_YEAR.search(clause) is None
            ):
                return True
        elif _NO_MEETING_THEN.search(clause) is None:
            return True
    return False


def _state_held(choice: str, sentence: str) -> bool:
    """Whether the state's name stands there, or its two letters: in capitals
    and after a comma, "of" or "in", since "in", "or" and "me" are words."""
    name = re.escape(STATE_NAMES[choice])
    not_west = r"(?<!\bwest )" if choice == "VA" else ""
    if re.search(rf"{not_west}\b{name}\b", sentence, re.IGNORECASE):
        return True
    return re.search(rf"(?:,|\b[Oo]f|\b[Ii]n) {choice}\b", sentence) is not None


_NOT = frozenset({"no", "not", "never", "nor", "neither", "cannot"})
_REACH = 3
# A sentence with more commas is given up.
_MAX_PIECES = 12
_SHORT_TERM_SUBJECT = r"\bshort term (?:rentals?|leases?|leasing)\b"
_NONE_OF_THEM = re.compile(rf"\bno (?:[\w']+ )?{_SHORT_TERM_SUBJECT[2:]}")


def _is_not(word: str) -> bool:
    return word in _NOT or word.endswith("n't")


# What makes a word on short-term rentals one of some cases, a power of the
# board, or another thing than it seems.
_NO_PLAIN_WORD = re.compile(
    r"\b(?:only|unless|without|except\w*|until|provided|if|when|nothing|neither|nor"
    r"|forbid\w*|violat\w*|unlawful|illegal)\b"
    # Some time, or some case.
    r"|\b(?:after|before|during|while|where|once|upon|(?:so|as) long as|pursuant"
    r"|(?:in )?accordance|licen[sc]\w*|winter|summer|spring|autumn|seasons?|weekends?)\b"
    # What was once so, and what somebody could still do.
    r"|\b(?:was|were|had|former\w*|previous\w*|votes?|voting|propos\w*|powers?"
    r"|authority|authoriz\w*|to (?:allow|permit|prohibit))\b"
    r"|\b(?:in no event|under no|at no time|no circumstances?)\b"
    r"|\bwho (?:allow|permit)"
    r"|\b(?:board|association|committee)\b.*\bmay\b"
    r"|\bmay\b.*\b(?:board|association|committee)\b"
    r"|(?<!\bnot )(?<!\bnot be )\bsubject to\b"
    r"|\bwith (?:[\w']+ ){0,5}(?:consent|approval|permission)\b|\bapproved by\b"
)
_ALLOWS = frozenset({"allow", "allows", "allowed", "allowing"})
_ALLOWS |= {"permit", "permits", "permitted", "permitting"}
_PROHIBITS = frozenset({"prohibit", "prohibits", "prohibited", "prohibiting"})
# "A City permit" and "rental permits" are things.
_BEFORE_PERMIT = frozenset({"shall", "may", "will", "must", "to", "not", "cannot"})
_BEFORE_PERMIT |= {"can", "would", "do", "does", "should", "never", "and", "or"}
_NO_PERMITS = frozenset({"rental", "rentals", "leasing", "city", "county", "town"})
_NO_PERMITS |= {"require", "requires", "no", "the", "such", "these", "of", "for"}
# "Guests of short-term rentals" and "pets in short-term rentals" are the
# subject, and not the rentals.
_DETERMINERS = frozenset({"any", "the", "a", "an", "such", "all", "these", "every"})
_ABOUT_THEM = frozenset({"of", "in", "during", "by", "from", "at", "on", "about", "to"})
_ABOUT_THEM |= {"with", "within", "advertise", "advertises", "advertising"}
_USED_FOR = re.compile(r"\b(?:us(?:e|es|ed|ing)|homes?|units?|lots?|dwellings?)\b")


def _is_of_something_else(text: str) -> bool:
    """Whether short-term rentals stand in a text only beside what it speaks
    of."""
    for found in re.finditer(_SHORT_TERM_SUBJECT, text):
        words = re.findall(r"[\w']+", text[: found.start()])
        while words and words[-1] in _DETERMINERS:
            words.pop()
        if words and words[-1] in _ABOUT_THEM:
            return True
        if words[-1:] == ["for"] and (
            words[-2:-1] in ([], *([one] for one in _ALLOWS | _PROHIBITS))
            or _USED_FOR.search(text[: found.start()]) is None
        ):
            return True
    return False


def _says_of_short_stays(text: str) -> set[str]:
    """What one clause, or a sentence with a pair of commas left out, says of
    short-term rentals: "allowed", "prohibited", and "neither" for a
    prohibition that is taken back, and for all that is no plain word."""
    if not re.search(_SHORT_TERM_SUBJECT, text):
        return set()
    if _is_of_something_else(text):
        return {"neither"}
    none_of_them = _NONE_OF_THEM.search(text) is not None
    words = re.findall(r"[\w']+", text)
    says = set()
    for place, word in enumerate(words):
        denied = none_of_them or any(
            map(_is_not, words[max(0, place - _REACH) : place])
        )
        if not word.startswith(("allow", "permit", "prohibit")):
            continue
        is_a_thing = (
            word not in _ALLOWS | _PROHIBITS
            or (word == "permit" and words[place - 1] not in _BEFORE_PERMIT)
            or (word == "permits" and words[place - 1] in _NO_PERMITS)
        )
        # "No owner or tenant shall permit": what a "no" further off denies
        # is for a person to read.
        far = not none_of_them and any(map(_is_not, words[: max(0, place - _REACH)]))
        if is_a_thing or far:
            says.add("neither")
        elif word in _ALLOWS:
            says.add("prohibited" if denied else "allowed")
        else:
            says.add("neither" if denied else "prohibited")
    return says


def _short_stays_held(choice: str, quotation: str) -> bool:
    says: set[str] = set()
    for sentence in map(_spaced, _sentences(quotation)):
        if not re.search(_SHORT_TERM_SUBJECT, sentence):
            continue
        if _NO_PLAIN_WORD.search(sentence):
            return False
        for clause in _clauses(sentence):
            says |= _says_of_short_stays(clause)
        # The sentence once more, with what a pair of commas holds left out.
        # Of three commas or more, each pair that follow each other is tried.
        pieces = re.split(r",(?![0-9])", sentence)
        if len(pieces) > _MAX_PIECES:
            return False
        for place in range(1, len(pieces) - 1):
            rest = [*pieces[:place], *pieces[place + 1 :]]
            says |= _says_of_short_stays(one_spaced(" ".join(rest)))
        if len(pieces) < 3:
            says |= _says_of_short_stays(sentence)
    return says == {choice}


_NO_OTHER_NOT = (
    r"\b(?:not(?! only\b)|never|nor|neither|no|none|nothing|cannot|\w+n't)\b"
)
# "Shall maintain insurance" and "shall keep records" are no upkeep, and
# neither is "responsible for the cost of", while "shall maintain the roofs at
# the expense of the owner" is.
_NO_UPKEEP = (
    r"(?!(?: [\w']+){0,4}? (?:insurance|policy|policies|coverage|records?|lists?|books"
    r"|registers?|rosters?|accounts?|minutes|cop(?:y|ies)|files?|funds?|reserves?"
    r"|offices?|pets?|animals?|vehicles?|nothing|none|no|but|damages?|rights?|access"
    r"|inspecting|inspections?|insuring|liabilit(?:y|ies)|control|supervising"
    r"|supervision)\b)"
    r"(?!(?: (?!at\b)[\w']+){0,4}? (?:costs?|expenses?)\b)"
)
_DUTY = (
    r" (?:(?:shall|must|will) (?:maintain|repair|replace|keep|care for)"
    r"|(?:is|are|shall be|must be|will be) responsible for)\b"
    rf"{_NO_UPKEEP}"
)
# What is done "by the Association" must be the upkeep itself: "a manner
# approved by the Association" gives it nothing. Only words of the upkeep
# stand between.
_CARED_FOR = r"(?:maintained|repaired|replaced|kept|cared for)"
_DONE = (
    rf"\b(?:{_CARED_FOR}(?: (?:and|or|both|in|good|repair|order|condition|clean|safe"
    r"|properly|solely|only|exclusively|at|all|times|cleaned|painted|insured"
    rf"|{_CARED_FOR}))*"
    r"|(?:upkeep|maintenance|repair|replacement|care)\b[^,;:]*?\b(?:carried out|performed)) "
)
# A sentence on what follows where somebody does not do it, or on some of it
# or some time, gives nobody the upkeep plainly.
_NO_PLAIN_DUTY = re.compile(
    r"\b(?:fails?|failed|failure to|neglects?|unless|until|except(?:ing)?"
    r"|(?:rather|other) than)\b|^(?:under|in|at|on) no\b"
)
_ASSOCIATION_WORDS = r"the association"
# "The owner of the home", as the made-up documents say it. "Shared by all
# owners" and "used by the owners" give nobody a duty. "The Owners
# Association" is no owner.
_OWNER_WORDS = (
    r"(?:the owner|each owner|every owner|an owner|owners)"
    r"(?! association\b)(?: of (?:the|a|an|each|every|that|such) (?:home|unit|lot))?"
)


def _party_named(words: str, sentence: str) -> bool:
    """Whether a sentence gives the upkeep to a party: "maintained by the
    Association", or the party and then its duty, with no "not" or "no"
    before it in its clause."""
    text = _spaced(sentence)
    if _NO_PLAIN_DUTY.search(text):
        return False
    for clause in _clauses(text):
        for named in re.finditer(rf"{_DONE}by {words}\b|\b{words}{_DUTY}", clause):
            before = re.sub(r"\bwhether or not\b", "", clause[: named.start()])
            if re.search(_NO_OTHER_NOT, before) is None:
                return True
    return False


def _party_held(choice: str, quotation: str) -> bool:
    sentences = _sentences(quotation)
    association = any(_party_named(_ASSOCIATION_WORDS, one) for one in sentences)
    owner = any(_party_named(_OWNER_WORDS, one) for one in sentences)
    # A sentence in which both stand passes for either too: which part is
    # whose, the person reads.
    return {
        ASSOCIATION: association,
        OWNER: owner,
        SHARED: association and owner,
    }[choice]


def _choice_held(rule: Rule, choice: str, quotation: str, body: str) -> bool:
    if rule.name == SHORT_TERM_RULE:
        return _short_stays_held(choice, quotation)
    if rule.name == "architectural_no_response":
        return silence_meaning_in(quotation, body) == choice
    if rule.group == "upkeep":
        return _party_held(choice, quotation)
    held = _state_held if rule.name == "state" else _frequency_held
    return any(held(choice, sentence) for sentence in _sentences(quotation))


# --- No rule -------------------------------------------------------------------------

_NO_RULE = r"\bno (?:rules?|limits?|restrictions?)\b"
_NOT_LIMITED = r"\bnot (?:limited|restricted)\b(?! to\b)"
# "No limit unless the Board sets one" is a rule of some kind.
_DENIAL_BOUND = re.compile(
    r"\b(?:unless|except|excepting|until|other than|provided|so long as|as long as"
    r"|but|however|although|though|limited to|if|when|where|while|once|nothing"
    r"|neither|never|former\w*|previous\w*|was|were|had|consent|approv\w*|permission|agrees?)\b"
)
_HOMES = r"(?:homes|units|lots)"
_LEASED = r"(?:leased|rented)"
_SUBJECTS = {
    "pet_limit": re.compile(r"\bnumber of pets\b|\bhow many pets\b"),
    "pet_weight_limit_lbs": re.compile(r"\bweight\b"),
    "rental_cap_percent": re.compile(
        rf"\b(?:number|share|percentage|portion) of (?:the |all )?{_HOMES}\b"
        rf".*\b{_LEASED}\b"
        rf"|\b{_HOMES} (?:that|which) (?:(?:may|can|could|will) be|are) {_LEASED}\b"
    ),
    LEASE_RULE: re.compile(
        r"\b(?:shortest )?(?:term|length|duration) of (?:a |an |any |each |every |the )?leases?\b"
        r"|\blease terms?\b|\bshortest lease\b"
    ),
    SHORT_TERM_RULE: re.compile(_SHORT_TERM_SUBJECT),
}


_ITS = r"(?:(?:the|a|an|any|each|every|all|its|their|such) |[a-z]+'s ){0,3}"
_IS_SET = (
    r"(?: (?:is|are|shall be|will be|has been|have been)"
    r"(?: (?:set|placed|made|imposed|put))?| appl(?:y|ies)| exists?)?"
)
# The denial and then its subject, or the subject and then its denial.
_NONE_ON = {
    name: re.compile(
        rf"{_NO_RULE}{_IS_SET} (?:on|to|as to|for|about|regarding|concerning) {_ITS}"
        rf"(?:{subject.pattern})"
        rf"|^(?:and |but |that )?{_ITS}(?:{subject.pattern})"
        rf"(?:(?!\b(?:and|but)\b).)*?(?:{_NO_RULE}|{_NOT_LIMITED})"
    )
    for name, subject in _SUBJECTS.items()
}
_ONE_HOME = re.compile(r"\b(?:at|in) (?:any )?one (?:time|home|unit|lot)\b")
# The words of a plain denial, and those that each rule's has beside them. Any
# other word can make it a denial of some cases, as "kept indoors", of another
# time, or of another limit than the rule's.
_DENIAL_WORDS = frozenset(
    _words(
        "no not rule rules limit limits limited restriction restrictions restricted subject"
        " set sets place placed places make makes made impose imposes imposed put is are"
        " shall will be has have been apply applies exist exists there on to as for about"
        " regarding concerning of in at the a an any each every all its their his her our"
        " this these that which such it they and but or declaration bylaws association board"
        " community property home homes unit units lot lots how many much number"
    )
)
# "Leased as short-term rentals" is another matter than leasing.
_LEASED_WORDS = frozenset(_words("may can could leased rented leasing"))
_LEASE_WORDS = frozenset(
    _words("lease leases leasing term terms length duration shortest")
)
_PET_WORDS = frozenset(
    _words(
        "pet pets pet's animal animals weight kept keep keeps allowed may can owner owners"
    )
)
_WORDS_OF_DENIAL = {
    "pet_limit": _DENIAL_WORDS | _PET_WORDS,
    "pet_weight_limit_lbs": _DENIAL_WORDS | _PET_WORDS,
    "rental_cap_percent": (
        _DENIAL_WORDS | _LEASED_WORDS | {"share", "percentage", "portion"}
    ),
    LEASE_RULE: _DENIAL_WORDS | _LEASED_WORDS | _LEASE_WORDS,
    SHORT_TERM_RULE: _DENIAL_WORDS | _LEASE_WORDS | {"short", "rental", "rentals"},
}


def _denial_held(rule: Rule, sentence: str) -> bool:
    """Whether one clause of a sentence says that no rule is set on the
    rule's own subject, in no other words than a plain denial has, and
    nothing in the sentence takes it back."""
    text = _spaced(sentence)
    return _DENIAL_BOUND.search(text) is None and any(
        _NONE_ON[rule.name].search(clause)
        and _WORDS_OF_DENIAL[rule.name].issuperset(_words(_ONE_HOME.sub("", clause)))
        for clause in _clauses(text)
    )


# --- The one rule --------------------------------------------------------------------


def _held(rule: Rule, value: Value, quotation: str, body: str) -> bool:
    sentences = _sentences(quotation)
    if any(len(sentence) > MAX_SENTENCE for sentence in sentences):
        return False
    if value.kind == NO_RULE:
        return any(_denial_held(rule, one) for one in sentences)
    if value.kind == CHOICE:
        assert value.choice is not None
        return _choice_held(rule, value.choice, quotation, body)
    number = value.number
    assert number is not None
    if value.kind == MONTH:
        return any(_month_held(rule, number, one) for one in sentences)
    # A person reads what is more than one plain figure, wherever in the
    # quotation it stands.
    if value.kind in (CENTS, PERCENT) and _is_compound(quotation, rule):
        return False
    is_by_the_month = rule.name == _INTEREST and (
        _WITHIN_A_YEAR.search(_COMPOUNDED.sub("", _spaced(quotation))) is not None
    )
    return any(_number_held(rule, value, one, is_by_the_month) for one in sentences)


def why_not_held(rule: Rule, value: Value, quotation: str, body: str) -> str | None:
    """Why a value does not pass for a rule on a quotation, or None where it
    does: `wrong_kind`, then `value_not_quoted`, or `denial_not_quoted` for
    no rule. `body` is that of the section the quotation stands in: what silence
    means is read with the whole of it, which can limit what the quotation says. No other rule reads it."""
    if not kind_fits(rule, value):
        return WRONG_KIND
    if _held(rule, value, quotation, body):
        return None
    return DENIAL_NOT_QUOTED if value.kind == NO_RULE else VALUE_NOT_QUOTED


def split_quotation(quotation: str) -> tuple[str, ...]:
    """The sentences of a quotation, each once and in order."""
    return tuple(_sentences(quotation))


def sentences_held(rule: Rule, value: Value, quotation: str) -> tuple[str, ...]:
    """The sentences of a quotation that a value which passed rests on: each
    that bears it alone, or all of them where none does. The value was held to the
    section before, so each sentence is read with the quotation alone."""
    sentences = split_quotation(quotation)
    alone = tuple(one for one in sentences if _held(rule, value, one, quotation))
    return alone or sentences

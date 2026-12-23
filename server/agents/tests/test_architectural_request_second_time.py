"""A sentence of the time to decide that holds a second time too, beside the check
that takes a day from it (docs/specs/m4-8-4-instructions-after-the-trial.md,
section 1a).

Version 4 of the instructions asks for such a sentence to be quoted, where the
versions before it let the model leave it out. So whatever number is given with
it, no day may be shown but the one for the decision. The sentences are those of
the tuning set `dev-2` and some written here; none is of `test-2`.

No test of this file asks for a database, and none calls a model.
"""

import pytest

from agents.architectural_request import (
    OTHER_NUMBER,
    CheckedReading,
    LimitRead,
    RequestReading,
    RequestSent,
    build_request,
    check_reading,
)
from agents.owner_reply import DocumentGiven, SectionGiven
from agents.quoting import sentences_of
from world import architectural_wordings_dev_2 as dev_2
from world.architectural_cases_2 import write_section

EVERY_DAY = (None, *range(1, 366))
WITH_TWO_TIMES = [one.name for one in dev_2.SECTIONS if one.limit_rule == OTHER_NUMBER]
# Written here. The first number is for the decision.
OWN = {
    "an appeal": "The Panel rules within 21 days, and hears an appeal within 14 days.",
    "in words": (
        "The Panel rules within twenty-one (21) days, and an Owner who was refused "
        "may write again after ninety (90) days."
    ),
    "the other first": (
        "Having told the Owner within 5 days that the papers are there, the Panel "
        "rules within 21 days."
    ),
    "one unit for both": "The Panel rules within 21 days on a shed and 35 on a roof.",
    "months for the work": (
        "The Panel rules within 21 days, and the work is finished within six months."
    ),
    "months for the decision": (
        "The Panel rules within two months, and the work begins within 45 days."
    ),
    "business days for the decision": (
        "The Panel rules within 10 business days, and the work begins within 45 days."
    ),
    "the same number of another unit": (
        "The Panel rules within 30 days, and the work is finished within 30 weeks."
    ),
}


def checked(sentence: str, body: str, days: int | None) -> CheckedReading:
    request = build_request(
        RequestSent("fence", "A fence."),
        (
            DocumentGiven(
                "made-up", "declaration", "A Text", (SectionGiven("7.1", "Time", body),)
            ),
        ),
        purpose=None,
    )
    limit = LimitRead(document="D1", section="7.1", quotation=sentence, days=days)
    reading = RequestReading(limit=limit, silence=None, asked=[], given=[], upkeep=None)
    return check_reading(reading, request)


def days_shown(sentence: str, body: str) -> set[int | None]:
    """Every day the check lets through for a sentence, whatever number the reply
    gives with it. The sentence itself has to stand each time."""
    shown = set()
    for days in EVERY_DAY:
        limit = checked(sentence, body, days).limit
        assert limit is not None and limit.source.quotation == sentence
        assert (limit.days is None) == (limit.withheld is not None)
        shown.add(limit.days)
    return shown


@pytest.mark.parametrize("name", WITH_TWO_TIMES)
def test_a_sentence_of_dev_2_with_two_times_is_shown_with_no_day(name: str) -> None:
    """protects=each sentence of `dev-2` in which a second time stands is borne as a
    quotation, and no number a reply can give with it becomes a day;
    fails_when=the sentence is dropped, so that nobody sees it, or a day is let
    through;
    no_claim=whether a model quotes it is the eval's to show.
    """
    (section,) = [one for one in dev_2.SECTIONS if one.name == name]
    for days, second in ((40, 45), (45, 40), (14, 90)):
        written = write_section(section, days, second)
        (sentence,) = [
            one for one in sentences_of(written.body) if written.clauses["L"] in one
        ]
        assert days_shown(sentence, written.body) == {None}
        limit = checked(sentence, written.body, days).limit
        assert limit is not None and limit.withheld == OTHER_NUMBER


@pytest.mark.parametrize("name", list(OWN))
def test_a_second_time_of_any_form_withholds_the_day(name: str) -> None:
    """protects=a second time in the sentence withholds the day in each form it was
    written in here: before the first, in words, with no unit of its own, in
    months, or beside a time for the decision that is no plain number of days;
    fails_when=one form lets a day through, the other thing's day least of all;
    no_claim=a time that is written with no number, as "a season", is no second
    number, so the day beside it is shown. It is the one for the decision only where
    the other thing's time is the one with no number. Where the decision's own time
    is ("within a fortnight", "promptly"), the check does not see it, and only the
    instructions hold the other thing's day back.
    """
    sentence = OWN[name]
    body = f"The Panel has five members. {sentence} It meets in the hall."
    assert days_shown(sentence, body) == {None}


def test_two_times_of_one_length_give_that_length() -> None:
    """protects=where both times are of the same number of days, the day that is
    shown is right for the decision too, and no other is let through;
    fails_when=another day is shown;
    no_claim=where a sentence gives the decision no number at all and another thing
    one, code cannot tell whose it is. There the instructions alone hold the day
    back: such a time is not one, and "days" is never the other number.
    """
    sentence = "The Panel rules within 30 days, and the work begins within 30 days."
    assert days_shown(sentence, sentence) == {None, 30}


def test_dev_2_holds_such_sentences() -> None:
    """protects=the test over `dev-2` above is over something;
    fails_when=no section of `dev-2` has two times;
    no_claim=none.
    """
    assert len(WITH_TWO_TIMES) >= 2

"""What of a reply to an owner's question is usable (criteria 5, 6 and 7 of
docs/specs/m4-3-homeowner-assistant.md): `check_reply` of
agents/homeowner_assistant.py, on replies written out here.

No test here has a database, and none calls a model.
"""

import datetime
import json
from typing import Any

import pytest

from agents import homeowner_assistant
from agents.files import AgentFiles
from agents.homeowner_assistant import (
    Checked,
    FiguresPick,
    SectionPick,
    build_request,
    check_reply,
)
from agents.homeowner_assistant_model import (
    AnthropicHomeownerModel,
    AssistantReply,
    HomeownerRequest,
    Pick,
    QuestionSent,
)
from agents.tests.owner_reply_support import (
    AMENDED_TEXT,
    AMENDMENT_ID,
    DECLARATION_ID,
    DOCUMENTS,
    PETS_FIRST,
    PETS_SECOND,
    PETS_THIRD,
    ROOFS_FIRST,
    ROOFS_SECOND,
    RULES_ID,
    SHEET,
)
from agents.tests.support import CannedTransport, held, message
from assistant.commands.post_assistant_answer import PostAssistantAnswerPayload
from assistant.models import (
    MAX_CODES,
    MAX_PICKS,
    MAX_QUOTATION_LENGTH,
    PICK_RULES,
    READING_DISPOSITIONS,
)

QUESTION = QuestionSent(datetime.date(2025, 3, 5), "Who repairs the roof?")
AN_ID = "01960000-0000-7000-8000-0000000000e1"


def request(figures: Any = SHEET) -> HomeownerRequest:
    return build_request(QUESTION, DOCUMENTS, figures)


def section(
    document: Any = "D1",
    number: Any = "5.1",
    quotation: Any = ROOFS_FIRST,
    group: Any = None,
) -> Pick:
    """A pick of a section. It is built with no validation, so that a reply
    written out in a test can hold what the schema would not."""
    return Pick.model_construct(
        kind="section",
        document=document,
        section=number,
        quotation=quotation,
        group=group,
    )


def figures(group: Any = "balance", **other: Any) -> Pick:
    fields = {"document": None, "section": None, "quotation": None, **other}
    return Pick.model_construct(kind="figures", group=group, **fields)


def reply(*picks: Any, codes: Any = ()) -> AssistantReply:
    return AssistantReply.model_construct(answers=list(picks), for_a_person=list(codes))


BALANCE = FiguresPick("balance", ("$245.00", "$0.00"))
ROOFS = SectionPick(DECLARATION_ID, "5.1", ROOFS_FIRST)


def left_out_by(pick: Any, figures_sent: Any = SHEET) -> str | None:
    """The rule a pick is left out by, or None where it stays. A usable pick
    stands beside it, which must stay whatever becomes of the first; and
    where the first is left out a person is needed for the rest."""
    beside = section("D2", "2", PETS_FIRST)
    made = check_reply(reply(pick, beside), request(figures_sent))
    assert made.usable[-1] == SectionPick(RULES_ID, "2", PETS_FIRST)
    assert (made.disposition, made.codes, made.invalid) == ("usable", (), False)
    if len(made.usable) == 2:
        assert made.left_out == () and not made.needs_person
        return None
    ((place, rule),) = made.left_out
    assert place == 1 and made.needs_person
    return rule


# --- What stays -----------------------------------------------------------------------


def test_usable_picks_are_what_the_command_takes() -> None:
    """protects=a pick that names what was sent and quotes it word for word
    reaches the command, with the real document's id and the values that
    were sent;
    fails_when=such a pick is left out, its order moves, a quotation keeps
    the reply's own white space, an id or a value is another than was sent,
    or `post_assistant_answer` cannot read the picks;
    no_claim=that the sentence answers the question is the eval's.
    """
    made = check_reply(
        reply(
            figures(),
            section(" D1 ", " 5.1 ", f"  {ROOFS_FIRST}\n {ROOFS_SECOND} "),
            section("D3", "4.3", AMENDED_TEXT),
            figures("latest_payment"),
        ),
        request(),
    )
    assert made == Checked(
        usable=(
            BALANCE,
            SectionPick(DECLARATION_ID, "5.1", f"{ROOFS_FIRST} {ROOFS_SECOND}"),
            SectionPick(AMENDMENT_ID, "4.3", AMENDED_TEXT),
            FiguresPick("latest_payment", ("$50.00", "March 5, 2025")),
        )
    )
    assert made.disposition == "usable" and not made.needs_person
    picks = [pick.as_payload() for pick in made.usable]
    assert picks[:2] == [
        {"kind": "figures", "group": "balance", "values": ["$245.00", "$0.00"]},
        {
            "kind": "section",
            "document_id": DECLARATION_ID,
            "section_number": "5.1",
            "quotation": f"{ROOFS_FIRST} {ROOFS_SECOND}",
        },
    ]
    payload = PostAssistantAnswerPayload.model_validate(
        {
            "question_id": AN_ID,
            "unit_id": AN_ID,
            "association_id": AN_ID,
            "picks": picks,
        }
    )
    assert payload.model_dump(mode="json")["picks"] == picks


# --- The four rules, a test each (criterion 5) ----------------------------------------


def test_a_malformed_pick_is_left_out() -> None:
    """protects=a pick that is not whole, or that is of both kinds, is left
    out as `malformed`, and the usable pick beside it is kept;
    fails_when=a section with no document, number or quotation, figures
    with no group, a pick with fields of both kinds or of no kind, or a
    quotation of more than 2,000 characters stays or is named otherwise;
    no_claim=a field that holds white space alone is taken as not given.
    """
    for nothing in (None, "", "  ", 7):
        assert left_out_by(section(document=nothing)) == "malformed"
        assert left_out_by(section(number=nothing)) == "malformed"
        assert left_out_by(section(quotation=nothing)) == "malformed"
        assert left_out_by(figures(nothing)) == "malformed"
    assert left_out_by(section(group="balance")) == "malformed"
    for name in ("document", "section", "quotation"):
        assert left_out_by(figures(**{name: "D1"})) == "malformed"
    assert left_out_by(Pick.model_construct(kind="advice")) == "malformed"
    assert left_out_by(None) == "malformed"
    # The length is held before the source is looked for.
    longest = "x" * MAX_QUOTATION_LENGTH
    assert MAX_QUOTATION_LENGTH == 2_000
    assert left_out_by(section(quotation=longest)) == "false_quotation"
    assert left_out_by(section("D9", quotation=longest + "x")) == "malformed"


def test_a_source_that_was_not_sent_is_left_out() -> None:
    """protects=an answer rests on what was sent and on nothing else;
    fails_when=a document, a section or a group that was not sent stays, a
    section an amendment replaced among them, or a group where no sheet was
    sent; or it is named otherwise;
    no_claim=a real section under another document's reference is not sent
    under that reference, and is left out too.
    """
    assert left_out_by(section("D9")) == "unknown_source"
    assert left_out_by(section("d1")) == "unknown_source"
    assert left_out_by(section(DECLARATION_ID)) == "unknown_source"
    assert left_out_by(section("D1", "5.2")) == "unknown_source"
    assert left_out_by(section("D2", "5.1")) == "unknown_source"
    assert left_out_by(section("D1", "4.3")) == "unknown_source"
    assert left_out_by(figures("owed")) == "unknown_source"
    assert left_out_by(figures("reserves")) == "unknown_source"
    assert left_out_by(figures(), None) == "unknown_source"
    assert left_out_by(figures()) is None


def test_a_quotation_that_does_not_stand_in_its_section_is_left_out() -> None:
    """protects=an owner reads a section's own sentences and no words of a
    model;
    fails_when=a quotation that is altered by a letter, is a piece of a
    sentence, joins two sentences that do not follow each other, or stands
    in another section than the one named stays, or is named otherwise;
    no_claim=that no other section limits the sentence is checked nowhere.
    """
    for false in (
        ROOFS_FIRST.replace("Association", "Associations"),
        ROOFS_FIRST.lower(),
        ROOFS_FIRST.removeprefix("Under this Declaration, "),
        f"{ROOFS_FIRST} You may ask us.",
        PETS_FIRST,
    ):
        assert left_out_by(section(quotation=false)) == "false_quotation", false
    apart = f"{PETS_FIRST} {PETS_THIRD}"
    assert left_out_by(section("D2", "2", apart)) == "false_quotation"
    assert left_out_by(section("D2", "2", f"{PETS_FIRST} {PETS_SECOND}")) is None


def test_the_same_pick_twice_is_kept_once() -> None:
    """protects=an owner reads each source once, and the command, which
    refuses a pick given twice, is never handed one;
    fails_when=a second pick of one group, or of one quotation of one
    section, however it is spaced, stays or is named otherwise; or two
    sentences of one section are taken for one pick;
    no_claim=a pick that broke another rule is named by that rule each
    time: only a usable pick is repeated.
    """
    made = check_reply(
        reply(
            section(),
            figures(),
            section(" D1", "5.1 ", ROOFS_FIRST.replace(" ", "  ")),
            figures(),
            section(quotation=ROOFS_SECOND),
            section("D9"),
        ),
        request(),
    )
    assert made.usable == (
        ROOFS,
        BALANCE,
        SectionPick(DECLARATION_ID, "5.1", ROOFS_SECOND),
    )
    assert made.left_out == ((3, "repeated"), (4, "repeated"), (6, "unknown_source"))
    assert made.needs_person
    twice = check_reply(reply(section("D9"), section("D9")), request())
    assert twice.left_out == ((1, "unknown_source"), (2, "unknown_source"))


# --- The reply as a whole -------------------------------------------------------------


def test_what_is_left_open_is_worked_out_by_code() -> None:
    """protects=a question goes to a person whenever something of it is
    left, whatever the model says: with no pick and no code (criterion 6),
    with a code beside an answer, and with no pick that is usable;
    fails_when=one of these needs no person, or its disposition is another
    than the table's; a code is kept twice; or an entry that is none of
    the five codes is kept as it is written;
    no_claim=what a page says of each is the page's.
    """
    nothing = check_reply(reply(), request())
    assert nothing == Checked()
    assert (nothing.disposition, nothing.needs_person) == ("nothing_picked", True)
    coded = check_reply(reply(codes=["report", "request", "report"]), request())
    assert coded.codes == ("report", "request")
    assert (coded.disposition, coded.needs_person) == ("nothing_picked", True)
    both = check_reply(reply(section(), codes=["not_answered"]), request())
    assert both.usable == (ROOFS,)
    assert (both.disposition, both.needs_person) == ("usable", True)
    broken = check_reply(reply(section("D9")), request())
    assert (broken.disposition, broken.needs_person) == ("nothing_usable", True)
    whole = check_reply(reply(section()), request())
    assert (whole.disposition, whole.needs_person) == ("usable", False)
    own_words = check_reply(reply(codes=["You may.", None]), request())
    assert own_words.codes == ("other",)


def test_a_reply_of_more_than_it_may_hold_is_no_answer() -> None:
    """protects=a reply with more than six picks or more than five codes is
    no answer at all, and nothing of it is kept;
    fails_when=seven picks or six codes leave a usable pick, a list of what
    was left out or a code, or six picks and five codes are refused;
    no_claim=the six are counted before any is checked, those that repeat
    another among them.
    """
    assert (MAX_PICKS, MAX_CODES) == (6, 5)
    for over in (
        reply(*[section()] * 7),
        reply(section(), codes=["other"] * 6),
    ):
        made = check_reply(over, request())
        assert made == Checked(invalid=True)
        assert (made.disposition, made.needs_person) == ("invalid_answer", True)
    most = check_reply(reply(*[section()] * 6, codes=["other"] * 5), request())
    assert most.usable == (ROOFS,) and len(most.left_out) == 5
    assert most.codes == ("other",) and not most.invalid


def test_the_names_are_the_tables() -> None:
    """protects=a rule and a disposition are stored under the names the
    table and its command take;
    fails_when=a rule's name or its order, or a disposition's name, is
    another than in `assistant/models.py`, or one is missing here;
    no_claim=which the runner gives when is the runner's.
    """
    module = homeowner_assistant
    assert [
        module.MALFORMED,
        module.UNKNOWN_SOURCE,
        module.FALSE_QUOTATION,
        module.REPEATED,
    ] == PICK_RULES
    named = [
        module.USABLE,
        module.LEVEL_OFF,
        module.NOTHING_TO_SEND,
        module.TAG_IN_TEXT,
        module.TOO_LARGE,
        module.NOT_THE_ASKERS_HOME,
        module.NOT_CLEARED,
        module.CALL_FAILED,
        module.REFUSED,
        module.TRUNCATED,
        module.UNPARSED,
        module.INVALID_ANSWER,
        module.NOTHING_USABLE,
        module.NOTHING_PICKED,
        module.BLOCKED,
    ]
    assert sorted(named) == sorted(READING_DISPOSITIONS)
    assert set(module.NO_REPLY) <= set(named)
    assert module.AGENT_NAME == "Homeowner assistant"


# --- A model's own words (criterion 7, as far as it needs no database) ----------------


@pytest.mark.usefixtures("marker_key")
def test_no_word_of_a_models_own_outlives_the_check(
    files: AgentFiles,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """protects=where a model puts a sentence of its own into every text
    field the schema has, no character of it is in what the check gives,
    in the log, in the output or in the spend ledger;
    fails_when=the sentence stands in one of them, or a reply that puts it
    where the schema takes no text is taken for a reply;
    no_claim=what is stored, what the server answers and what the worker
    prints is the runner's test.
    """
    own = "Yes, you may keep three llamas."
    whole = {
        "kind": "section",
        "document": own,
        "section": own,
        "quotation": own,
        "group": None,
    }
    answers = [
        whole,
        {**whole, "document": "D1"},
        {**whole, "document": "D1", "section": "5.1"},
        {**whole, "kind": "figures", "group": "balance"},
    ]
    transport = CannedTransport(
        message({"answers": answers, "for_a_person": [], "note": own}),
        message({"answers": [{**whole, "group": own}], "for_a_person": [own]}),
        message(own),
    )
    guard = held(files)
    model = AnthropicHomeownerModel("claude-opus-5-5", guard, transport)
    with caplog.at_level(0):
        first, second, third = [model.answer(request()) for _ in range(3)]
        assert first.reply is not None
        made = check_reply(first.reply, request())
    guard.unlock()
    assert made.usable == () and made.needs_person
    assert [rule for _, rule in made.left_out] == [
        "unknown_source",
        "unknown_source",
        "false_quotation",
        "malformed",
    ]
    assert (second.reply, second.no_reply) == (None, "unparsed")
    assert (third.reply, third.no_reply) == (None, "unparsed")
    printed = capsys.readouterr()
    for text in (
        repr(made),
        json.dumps([list(entry) for entry in made.left_out]),
        repr((second, third)),
        caplog.text,
        printed.out,
        printed.err,
        files.spend_ledger.read_text(),
    ):
        assert "llama" not in text

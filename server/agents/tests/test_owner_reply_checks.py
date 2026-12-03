"""What of a reply to an owner's email is usable (criteria 3, 4 and 5 of
docs/specs/m4-2-2-owner-reply-agent.md): `check_reply` of
agents/owner_reply.py, on replies written out here.

No test here has a database, and none calls a model. The sections' bodies
are the first wordings of the world's own templates, with a fact's clause
written in, so that what a quotation is held to is a body of the world.
"""

import dataclasses
import itertools
from typing import Any

import pytest

from agents import owner_reply
from agents.owner_reply import (
    Checked,
    CheckedPart,
    CheckedSource,
    SectionGiven,
    Unusable,
    broken_rule,
    build_request,
    check_draft,
    check_reply,
    is_digit,
    usable_answer,
    usable_point,
    usable_text,
)
from agents.owner_reply_model import (
    QUOTATION_MARKS,
    DraftPart,
    OwnerReply,
    OwnerReplyDraft,
    SourceRef,
    one_spaced,
    outside_quotations,
    quotations_of,
    sentence_bounds,
    sentences_of,
    split_at_marks,
    stands_in,
)
from agents.tests.owner_reply_support import (
    AMENDED,
    AMENDED_FIRST,
    AMENDED_TEXT,
    DECLARATION_ID,
    DOCUMENTS,
    EMAIL,
    GOOD,
    GRACE,
    GRACE_FIRST,
    GRACE_SECOND,
    GUILLEMETS,
    LATE,
    LATE_SECOND,
    LEFT,
    NO_BREAK_SPACE,
    NO_PAYMENT,
    PETS,
    PETS_FIRST,
    PETS_SECOND,
    PETS_THIRD,
    POINT,
    RIGHT,
    ROOFS,
    ROOFS_FIRST,
    ROOFS_HEADING,
    ROOFS_SECOND,
    ROOFS_SOURCE,
    SHEET,
    STRAIGHT,
    figure,
    good_at,
    part,
    quoted,
    reply,
    request,
    section,
)
from correspondence.commands.finalize_owner_reply import ReplyPartPayload
from correspondence.models import (
    DRAFT_DISPOSITIONS,
    MAX_ANSWER_LENGTH,
    MAX_LEFT_OPEN,
    MAX_OPEN_POINT_LENGTH,
    MAX_PARTS,
    MAX_POINT_LENGTH,
    MAX_SOURCES,
    UNUSABLE_PART_RULES,
)
from correspondence.sheet import FIGURE_TEXTS, Figure


def rule_of(
    broken: DraftPart, figures: tuple[Figure, ...] | None = SHEET
) -> str | None:
    """The rule `check_reply` leaves a part out by, or None where the part
    stays. The part stands first and a usable part beside it, which must
    stay whatever becomes of the first."""
    made = check_reply(reply(broken, GOOD), request(figures))
    assert made.disposition == "drafted" and made.reason is None
    assert made.outcome == "proposed" and made.is_draft
    assert made.parts[-1] == good_at(2), made
    assert made.left_open == ()
    if len(made.parts) == 2:
        assert made.unusable == ()
        assert broken_rule(broken, request(figures)) is None
        return None
    assert len(made.parts) == 1
    (left_out,) = made.unusable
    assert left_out.part == 1
    assert broken_rule(broken, request(figures)) == left_out.rule
    return left_out.rule


# --- The names and the limits ---------------------------------------------------------


def test_the_rules_and_the_dispositions_are_the_tables() -> None:
    """protects=the names the check gives a part and a reply are the ones
    the table and the command hold, in the order they are tried;
    fails_when=a rule's or a disposition's name differs from the list of
    `correspondence/models.py`, the order of the ten rules moves, or a
    limit is not the first piece's;
    no_claim=the names alone; each rule has a test of its own below.
    """
    assert [
        owner_reply.UNUSABLE_TEXT,
        owner_reply.NO_SOURCE,
        owner_reply.MALFORMED_SOURCE,
        owner_reply.UNKNOWN_SOURCE,
        owner_reply.UNPAIRED_QUOTATION,
        owner_reply.FALSE_QUOTATION,
        owner_reply.UNQUOTED_SECTION,
        owner_reply.FIGURE_NOT_STATED,
        owner_reply.UNCITED_FIGURE,
        owner_reply.STRAY_DIGIT,
    ] == UNUSABLE_PART_RULES
    assert len(UNUSABLE_PART_RULES) == 10
    # The dispositions the check and the runner give, with what is stored
    # for each that needs a person. `blocked` is the runner's, and its
    # reason ends in how the call ended.
    assert sorted([owner_reply.DRAFTED, owner_reply.BLOCKED, *owner_reply.REASONS]) == (
        sorted(DRAFT_DISPOSITIONS)
    )
    assert owner_reply.REASONS == {
        "nothing_to_cite": "the reply held no answer",
        "nothing_usable": "no answer of the reply could be used",
        "invalid_answer": "the reply held more than a draft may",
        "refused": "the model declined to answer",
        "truncated": "the reply was cut short",
        "unparsed": "the reply could not be read",
        "too_large": "the request was too large to send",
        "tag_in_text": "the email holds a line that is never sent",
    }
    assert owner_reply.BLOCKED_REASON == "the proposal was not taken: "
    assert owner_reply.AGENT_NAME == "Owner reply agent"
    assert (MAX_PARTS, MAX_SOURCES, MAX_LEFT_OPEN) == (12, 5, 5)
    assert (MAX_POINT_LENGTH, MAX_ANSWER_LENGTH, MAX_OPEN_POINT_LENGTH) == (
        200,
        4_000,
        200,
    )
    assert QUOTATION_MARKS == (chr(0x22), chr(0x201C), chr(0x201D))
    # The bodies are the world's own wordings, as this file reads them.
    assert ROOFS == f"{ROOFS_FIRST} {ROOFS_SECOND}"
    assert GRACE == f"{GRACE_FIRST} {GRACE_SECOND}"
    assert AMENDED == f"{AMENDED_FIRST} As amended, it reads: {AMENDED_TEXT}"
    assert PETS == f"{PETS_FIRST} {PETS_SECOND} {PETS_THIRD}"


# --- A usable part, and what it becomes -----------------------------------------------


def test_a_part_that_quotes_its_section_and_states_its_figure_is_usable() -> None:
    """protects=an answer that cites what was sent, quotes its section in a
    whole sentence and states its figure under the figure's own name
    reaches a person, as the parts `finalize_owner_reply` takes;
    fails_when=such a part is left out, its texts keep the white space at
    their ends, a source is not the one that was sent, or the command's
    payload refuses what the checked part gives;
    no_claim=that the quoted sentence answers the question is a person's
    reading and the eval's.
    """
    both = part(
        f"  {quoted(ROOFS_FIRST)} Amount owed: $245.00.  ",
        section(" D1 ", " 5.1 "),
        figure(" owed "),
        point="  The roof, and what is open  ",
    )
    made = check_reply(reply(both, left_open=["  A broken light  "]), request())
    owed = CheckedSource(
        kind="figure", figure="owed", text="Amount owed", value="$245.00"
    )
    assert made == Checked(
        disposition="drafted",
        reason=None,
        parts=(
            CheckedPart(
                place=1,
                point="The roof, and what is open",
                answer=f"{quoted(ROOFS_FIRST)} Amount owed: $245.00.",
                sources=(ROOFS_SOURCE, owed),
            ),
        ),
        unusable=(),
        left_open=("A broken light",),
    )
    assert (made.outcome, made.is_draft, made.cites_a_figure) == (
        "proposed",
        True,
        True,
    )
    (usable,) = made.parts
    assert usable.quotations == [ROOFS_FIRST]
    assert usable.quotations_in(ROOFS_SOURCE) == [ROOFS_FIRST]
    assert usable.quotations_in(owed) == []
    assert owed.statement == "Amount owed: $245.00"
    # As the command takes it: a section by its document's id and its
    # number, a figure by its name with the value the sheet gave.
    payload = usable.as_payload()
    assert payload == {
        "point": "The roof, and what is open",
        "answer": f"{quoted(ROOFS_FIRST)} Amount owed: $245.00.",
        "sources": [
            {"kind": "section", "document_id": DECLARATION_ID, "section": "5.1"},
            {"kind": "figure", "figure": "owed", "value": "$245.00"},
        ],
    }
    taken = ReplyPartPayload.model_validate(payload)
    assert taken.model_dump(mode="json") == payload
    # A part that cites sections alone cites no figure.
    sections_alone = check_reply(reply(GOOD), request())
    assert sections_alone.parts == (good_at(1),)
    assert not sections_alone.cites_a_figure
    assert rule_of(GOOD) is None


# --- The ten rules of a part, each alone ----------------------------------------------


def test_a_part_whose_answer_is_no_usable_text_is_left_out() -> None:
    """protects=rule 1, `unusable_text`: an answer that cannot stand as
    one paragraph of a letter reaches no person;
    fails_when=a part whose answer is empty is kept, is left out under
    another rule, or takes the usable part beside it with it;
    no_claim=the other ways a text is unusable are held one by one below.
    """
    made = check_reply(reply(part("   ", section()), GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "unusable_text", POINT),)
    assert made.unusable[0].as_payload() == {
        "part": 1,
        "rule": "unusable_text",
        "point": POINT,
    }
    assert rule_of(part("   ", section())) == "unusable_text"


def test_a_part_with_no_source_is_left_out() -> None:
    """protects=rule 2, `no_source`: an answer that rests on nothing that
    was sent reaches no person;
    fails_when=a part with no source, or with something that is no list in
    the place of its sources, is kept or left out under another rule;
    no_claim=words alone; the answer here holds no quotation and no digit.
    """
    bare = part("The Association repairs the roofs.")
    made = check_reply(reply(bare, GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "no_source", POINT),)
    not_a_list = DraftPart.model_construct(
        point=POINT, answer="The Association repairs the roofs.", sources=None
    )
    assert rule_of(not_a_list) == "no_source"


def test_a_part_with_a_malformed_source_is_left_out() -> None:
    """protects=rule 3, `malformed_source`: a source says what it cites,
    once, and a part cites five at most;
    fails_when=a section source without a document or without a section, a
    figure source without a figure, a kind that is neither, six sources,
    or one source twice is kept or left out under another rule;
    no_claim=a field of the other kind that a source also holds is not
    looked at, as the lender's check ignores one.
    """
    answer = quoted(ROOFS_FIRST)
    made = check_reply(reply(part(answer, section("D1", None)), GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "malformed_source", POINT),)
    neither = SourceRef.model_construct(
        kind="page", document="D1", section="5.1", figure=None
    )
    for sources in (
        [section(None, "5.1")],
        [section("  ", "5.1")],
        [section("D1", "")],
        [section("D1", "5.1"), figure(None)],
        [section("D1", "5.1"), figure(" ")],
        [neither],
        [section("D1", "5.1"), neither],
        [section("D1", "5.1"), "D1 5.1"],
        # One source twice, also where one is written with white space.
        [section("D1", "5.1"), section("D1", "5.1")],
        [section("D1", "5.1"), section(" D1", "5.1 ")],
    ):
        assert rule_of(part(answer, *sources)) == "malformed_source", sources
    # Five sources are a part's most: a sixth breaks the rule, though each
    # is one that was sent and is stated or quoted.
    five = [
        section("D1", "5.1"),
        figure("owed"),
        figure("paid_ahead"),
        figure("latest_payment"),
        figure("latest_charge"),
    ]
    stated = (
        f"{answer} Amount owed: $245.00. Amount paid ahead: $0.00. Latest payment "
        "received: $50.00. Latest charge: $295.00."
    )
    assert rule_of(part(stated, *five)) is None
    six = [*five, figure("latest_charge_day")]
    with_six = f"{stated} Day the latest charge was due: March 1, 2025."
    assert rule_of(part(with_six, *six)) == "malformed_source"
    # Twice the same figure.
    assert (
        rule_of(part("Amount owed: $245.00.", figure("owed"), figure("owed")))
        == "malformed_source"
    )
    # A figure's name that a section source also holds is not looked at.
    extra = SourceRef.model_construct(
        kind="section", document="D1", section="5.1", figure="owed"
    )
    assert rule_of(part(answer, extra)) is None


def test_a_part_that_cites_what_was_not_sent_is_left_out() -> None:
    """protects=rule 4, `unknown_source`: an answer cites only what the
    model was sent;
    fails_when=a document that was not sent, a section its document was
    not sent with, a replaced section, a figure that is not on the sheet,
    or any figure where no sheet was sent, is kept or left out under
    another rule;
    no_claim=a reference and a number are held letter for letter once the
    white space at their ends is removed, as the lender's are.
    """
    answer = quoted(ROOFS_FIRST)
    made = check_reply(reply(part(answer, section("D9", "5.1")), GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "unknown_source", POINT),)
    for unknown in (
        section("D4", "5.1"),
        section("d1", "5.1"),
        section(DECLARATION_ID, "5.1"),
        section("D1", "5.2"),
        section("D1", "5.10"),
        # Section 5.1 is the declaration's, not the rules'.
        section("D2", "5.1"),
    ):
        assert rule_of(part(answer, unknown)) == "unknown_source", unknown
    # The declaration's own section 4.3 is replaced, and was not sent: the
    # amendment's stands in its place, under the amendment's reference.
    assert LATE_SECOND in LATE
    assert rule_of(part(quoted(LATE_SECOND), section("D1", "4.3"))) == "unknown_source"
    assert rule_of(part(quoted(AMENDED_TEXT), section("D3", "4.3"))) is None
    # A figure that is not on the sheet, and every figure where no sheet
    # was sent.
    assert rule_of(part("Reserve cash: $9.00.", figure("reserve_cash"))) == (
        "unknown_source"
    )
    assert rule_of(part("Amount owed: $245.00.", figure("Owed"))) == "unknown_source"
    assert rule_of(part("Amount owed: $245.00.", figure("owed"))) is None
    assert rule_of(part("Amount owed: $245.00.", figure("owed")), None) == (
        "unknown_source"
    )


def test_a_part_whose_quotation_marks_do_not_pair_is_left_out() -> None:
    """protects=rule 5, `unpaired_quotation`: what is quoted and what is
    not can be told apart;
    fails_when=an answer with one or three quotation marks, of any of the
    three kinds, is kept or left out under another rule;
    no_claim=only the three double marks are held.
    """
    odd = part(f"{STRAIGHT}{ROOFS_FIRST}", section())
    made = check_reply(reply(odd, GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "unpaired_quotation", POINT),)
    for answer in (
        f"{LEFT}{ROOFS_FIRST}",
        f"{ROOFS_FIRST}{RIGHT}",
        f"{quoted(ROOFS_FIRST)} and {STRAIGHT}more",
        f"{LEFT}{ROOFS_FIRST}{RIGHT}{RIGHT}",
    ):
        assert rule_of(part(answer, section())) == "unpaired_quotation", answer
    # Single marks and guillemets are plain words.
    plain = f"{quoted(ROOFS_FIRST)} It is the owner's 'own' {GUILLEMETS}."
    assert rule_of(part(plain, section())) is None


def test_a_part_with_a_false_quotation_is_left_out() -> None:
    """protects=rule 6, `false_quotation`: every quotation of an answer
    is a whole sentence of a section the part cites;
    fails_when=a quotation that stands in no cited section is kept, one
    that stands in a section the part does not cite is kept, or a
    quotation beside a figure alone is kept;
    no_claim=criterion 4's cases are held one by one further down.
    """
    made_up = part(quoted("The Association repairs every roof at once."), section())
    made = check_reply(reply(made_up, GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "false_quotation", POINT),)
    # A whole sentence of a section that was sent and is not cited.
    assert rule_of(part(quoted(PETS_FIRST), section("D1", "5.1"))) == (
        "false_quotation"
    )
    # A true one beside it does not mend it.
    both = f"{quoted(ROOFS_FIRST)} {quoted(PETS_FIRST)}"
    assert rule_of(part(both, section("D1", "5.1"))) == "false_quotation"
    assert rule_of(part(both, section("D1", "5.1"), section("D2", "2"))) is None
    # A part that cites figures alone holds no quotation.
    assert rule_of(part(f"Amount owed: $245.00. {quoted('Paid')}", figure("owed"))) == (
        "false_quotation"
    )
    # Nothing between a pair of marks stands nowhere.
    assert rule_of(part(f"{quoted(ROOFS_FIRST)} {quoted('')}", section())) == (
        "false_quotation"
    )


def test_a_part_that_does_not_quote_a_section_it_cites_is_left_out() -> None:
    """protects=rule 7, `unquoted_section`: a section stands under an
    answer as its source only where the answer quotes it;
    fails_when=a part that cites a section and quotes nothing, or cites
    two and quotes one, is kept or left out under another rule;
    no_claim=that the sentence quoted is the one that answers is not held.
    """
    said = part("The Association repairs the roofs.", section())
    made = check_reply(reply(said, GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "unquoted_section", POINT),)
    one_of_two = part(quoted(ROOFS_FIRST), section("D1", "5.1"), section("D2", "2"))
    assert rule_of(one_of_two) == "unquoted_section"
    # A figure beside it is stated and not quoted.
    with_figure = part("Amount owed: $245.00.", section(), figure("owed"))
    assert rule_of(with_figure) == "unquoted_section"


def test_a_part_that_does_not_state_a_figure_it_cites_is_left_out() -> None:
    """protects=rule 8, `figure_not_stated`: a figure an answer cites is
    stated as the sheet states it, its text, a colon, one space and its
    value, letter for letter, outside the quotations;
    fails_when=a part that cites a figure and states it otherwise, a value
    with no text and colon before it, or a value under another figure's
    text, is kept or left out under another rule;
    no_claim=what else the answer says of the figure is a person's reading.
    """
    in_words = part("Nothing is open on the account.", figure("owed"))
    made = check_reply(reply(in_words, GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "figure_not_stated", POINT),)
    for answer in (
        # The value with no text and colon before it.
        "$245.00",
        "You owe $245.00.",
        # Under another figure's text.
        "Amount paid ahead: $245.00.",
        "Latest charge: $245.00.",
        # Not letter for letter.
        "amount owed: $245.00.",
        "Amount owed:  $245.00.",
        "Amount owed:$245.00.",
        "Amount owed - $245.00.",
        "Amount owed: 245.00.",
        "Amount owed: $245.",
    ):
        assert rule_of(part(answer, figure("owed"))) == "figure_not_stated", answer
    assert rule_of(part("Amount owed: $245.00.", figure("owed"))) is None
    # One of two that are cited.
    one = "Latest payment received: $50.00."
    two = f"{one} Day of the latest payment: March 5, 2025."
    cited = (figure("latest_payment"), figure("latest_payment_day"))
    assert rule_of(part(one, *cited)) == "figure_not_stated"
    assert rule_of(part(two, *cited)) is None
    # `none` is a value as any other.
    none = "Latest payment received: none. Day of the latest payment: none."
    assert rule_of(part(none, *cited), NO_PAYMENT) is None
    assert rule_of(part(two, *cited), NO_PAYMENT) == "figure_not_stated"
    # Each stretch between quotations is read by itself: a statement that
    # a quotation cuts in two is none.
    cut = f"Amount owed: {quoted(ROOFS_FIRST)} $245.00"
    assert rule_of(part(cut, section(), figure("owed"))) == "figure_not_stated"
    # Nor is one that would read whole with the quotation taken out.
    closed_up = f"Amount owed:{quoted(ROOFS_FIRST)} $245.00"
    assert closed_up.replace(quoted(ROOFS_FIRST), "") == "Amount owed: $245.00"
    assert rule_of(part(closed_up, section(), figure("owed"))) == "figure_not_stated"
    # Nor one whose two halves a quotation stands between with no space.
    wedged = f"Amount owed:{quoted(ROOFS_FIRST)}$245.00"
    assert rule_of(part(wedged, section(), figure("owed"))) == "figure_not_stated"


def test_a_part_that_states_a_figure_it_does_not_cite_is_left_out() -> None:
    """protects=rule 9, `uncited_figure`: a figure of the account stands
    in an answer under its own name only where the part cites it, so that
    the letter names the account and its day under it;
    fails_when=an answer that holds "Amount owed: none." and cites no
    figure is kept, with a sheet or without one, or a second figure stated
    beside a cited one is kept;
    no_claim=the six texts are held letter for letter with a colon after
    them; a figure named in other words is a person's reading.
    """
    uncited = part(f"{quoted(ROOFS_FIRST)} Amount owed: none.", section())
    for figures in (SHEET, NO_PAYMENT, None):
        made = check_reply(reply(uncited, GOOD), request(figures))
        assert made.parts == (good_at(2),)
        assert made.unusable == (Unusable(1, "uncited_figure", POINT),)
    # Each of the six texts, with a colon.
    for name, text in FIGURE_TEXTS.items():
        answer = f"{quoted(ROOFS_FIRST)} {text}: none."
        assert rule_of(part(answer, section())) == "uncited_figure", name
        assert rule_of(part(answer, section()), None) == "uncited_figure", name
    assert len(FIGURE_TEXTS) == 6
    # A second figure beside one that is cited and stated.
    two = "Amount owed: $245.00. Latest charge: none."
    assert rule_of(part(two, figure("owed"))) == "uncited_figure"
    # The text without a colon is words.
    words = f"{quoted(ROOFS_FIRST)} The Amount owed is not stated here."
    assert rule_of(part(words, section())) is None


def test_a_part_with_a_stray_digit_is_left_out() -> None:
    """protects=rule 10, `stray_digit`: every digit of a usable answer is
    quoted, a cited figure's value or a cited section's number;
    fails_when=an answer with a number outside its quotations is kept or
    left out under another rule;
    no_claim=criterion 5's cases are held one by one further down; a
    number written in letters is no digit.
    """
    stray = part(f"{quoted(ROOFS_FIRST)} That is 100 percent.", section())
    made = check_reply(reply(stray, GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "stray_digit", POINT),)
    in_letters = part(f"{quoted(ROOFS_FIRST)} That is all of it, not two.", section())
    assert rule_of(in_letters) is None


# --- Two rules broken: the earlier of the table ---------------------------------------

# A part for each pair of rules that one part can break together, each
# with the two it breaks. Where two neighbours of the table cannot both be
# broken, a part with no source and a source that is malformed, the pairs
# around them stand in their place.
ROOF_QUOTED = quoted(ROOFS_FIRST)
TWO_BROKEN: tuple[tuple[str, str, DraftPart], ...] = (
    ("unusable_text", "no_source", part("  ")),
    ("unusable_text", "no_source", part("Fine.", point="Roof 5")),
    ("unusable_text", "malformed_source", part("", section("D1", None))),
    ("unusable_text", "unknown_source", part("", section("D9", "1"))),
    ("unusable_text", "stray_digit", part("5", section(), point=None)),
    ("no_source", "unpaired_quotation", part(f"{STRAIGHT}Roofs.")),
    ("no_source", "false_quotation", part(quoted("Roofs."))),
    ("no_source", "uncited_figure", part("Amount owed: none.")),
    ("no_source", "stray_digit", part("It is 5.")),
    (
        "malformed_source",
        "unknown_source",
        part(ROOF_QUOTED, section("D1", None), section("D9", "1")),
    ),
    (
        "malformed_source",
        "unpaired_quotation",
        part(f"{STRAIGHT}Roofs.", section("D1", "5.1"), section("D1", "5.1")),
    ),
    ("malformed_source", "stray_digit", part("It is 5.", figure(None))),
    (
        "unknown_source",
        "unpaired_quotation",
        part(f"{STRAIGHT}Roofs.", section("D9", "1")),
    ),
    ("unknown_source", "false_quotation", part(quoted("Roofs."), section("D9", "1"))),
    ("unknown_source", "stray_digit", part("It is 5.", figure("reserve_cash"))),
    (
        "unpaired_quotation",
        "false_quotation",
        part(f"{quoted('Roofs.')} {STRAIGHT}more", section()),
    ),
    ("unpaired_quotation", "unquoted_section", part(f"{STRAIGHT}Roofs", section())),
    (
        "unpaired_quotation",
        "figure_not_stated",
        part(f"{STRAIGHT}Open", figure("owed")),
    ),
    ("unpaired_quotation", "stray_digit", part(f"{STRAIGHT}It is 5.", section())),
    (
        "false_quotation",
        "unquoted_section",
        part(quoted("the roofs are maintained"), section()),
    ),
    (
        "false_quotation",
        "figure_not_stated",
        part(quoted("Roofs."), section(), figure("owed")),
    ),
    ("false_quotation", "stray_digit", part(f"{quoted('Roofs.')} It is 5.", section())),
    (
        "unquoted_section",
        "figure_not_stated",
        part("Nothing is open.", section(), figure("owed")),
    ),
    (
        "unquoted_section",
        "uncited_figure",
        part("Amount owed: none.", section()),
    ),
    ("unquoted_section", "stray_digit", part("It is 5.", section())),
    (
        "figure_not_stated",
        "uncited_figure",
        part("Amount paid ahead: $0.00.", figure("owed")),
    ),
    ("figure_not_stated", "stray_digit", part("It is $245.00.", figure("owed"))),
    (
        "uncited_figure",
        "stray_digit",
        part(f"{ROOF_QUOTED} Amount owed: $245.00.", section()),
    ),
)


@pytest.mark.parametrize(
    ("earlier", "later", "broken"),
    TWO_BROKEN,
    ids=[
        f"{earlier}-before-{later}-{at}"
        for at, (earlier, later, _) in enumerate(TWO_BROKEN)
    ],
)
def test_a_part_that_breaks_two_rules_gets_the_earlier_of_the_table(
    earlier: str, later: str, broken: DraftPart
) -> None:
    """protects=a part gets the first rule it breaks, in the table's
    order, so that the record names one rule and always the same one;
    fails_when=a part that breaks two rules is left out under the later,
    or mended of the earlier it is not left out under the later;
    no_claim=a part with no source cannot also hold a malformed one, so
    those two neighbours are held by the pairs around them.
    """
    assert UNUSABLE_PART_RULES.index(earlier) < UNUSABLE_PART_RULES.index(later)
    assert rule_of(broken) == earlier


def test_every_pair_of_neighbours_that_can_be_broken_together_is_held() -> None:
    """protects=the table above holds the order between every rule and
    the next, but for the one pair no part can break together;
    fails_when=a pair of neighbours is missing from the table of parts;
    no_claim=the pairs further apart are a sample.
    """
    held = {(earlier, later) for earlier, later, _ in TWO_BROKEN}
    neighbours = set(itertools.pairwise(UNUSABLE_PART_RULES))
    assert neighbours - held == {("no_source", "malformed_source")}
    # Each part does break its later rule once the earlier is mended.
    mended = {
        ("uncited_figure", "stray_digit"): part(f"{ROOF_QUOTED} It is 5.", section()),
        ("figure_not_stated", "uncited_figure"): part(
            "Amount owed: $245.00. Amount paid ahead: $0.00.", figure("owed")
        ),
        ("unquoted_section", "figure_not_stated"): part(
            f"{ROOF_QUOTED} Nothing is open.", section(), figure("owed")
        ),
        ("false_quotation", "unquoted_section"): part(
            "The roofs are maintained.", section()
        ),
        ("unpaired_quotation", "false_quotation"): part(quoted("Roofs."), section()),
        ("unknown_source", "unpaired_quotation"): part(f"{STRAIGHT}Roofs.", section()),
        ("malformed_source", "unknown_source"): part(ROOF_QUOTED, section("D9", "1")),
        ("unusable_text", "no_source"): part("Fine."),
    }
    for (_, later), one in mended.items():
        assert rule_of(one) == later


# --- The reply as a whole -------------------------------------------------------------


def test_a_reply_that_holds_more_than_a_draft_may_is_no_draft() -> None:
    """protects=a reply with more than 12 parts or more than 5 points left
    open is no draft, and nothing of it is kept;
    fails_when=a thirteenth part or a sixth open point is taken, twelve
    and five are not, or the row of such a reply would hold a part, a
    point or a character of the reply;
    no_claim=the entries are counted as the reply holds them, usable or
    not.
    """
    twelve = [GOOD] * 12
    five = ["A broken light"] * 5
    made = check_reply(reply(*twelve, left_open=five), request())
    assert made.disposition == "drafted"
    assert [one.place for one in made.parts] == list(range(1, 13))
    assert made.left_open == tuple(five)
    too_many_parts = check_reply(reply(*twelve, GOOD), request())
    too_many_open = check_reply(reply(GOOD, left_open=[*five, "A lost bin"]), request())
    # Six entries are six, also where none of them is a usable text.
    unusable_six = check_reply(reply(GOOD, left_open=[""] * 6), request())
    for one in (too_many_parts, too_many_open, unusable_six):
        assert one == Checked(
            disposition="invalid_answer",
            reason="the reply held more than a draft may",
        )
        assert (one.outcome, one.is_draft) == ("needs_person", False)
        assert (one.parts, one.unusable, one.left_open) == ((), (), ())


def test_a_draft_with_no_part_has_nothing_to_cite() -> None:
    """protects=an email nothing sent answers goes to a person with what
    the reply left open, and no proposal;
    fails_when=a draft with no part is `drafted`, is `nothing_usable`, or
    loses its usable open points;
    no_claim=the reason is the system's and quotes nothing.
    """
    made = check_reply(reply(left_open=["A broken light", "Roof 5"]), request())
    assert made == Checked(
        disposition="nothing_to_cite",
        reason="the reply held no answer",
        left_open=("A broken light",),
    )
    assert (made.outcome, made.is_draft, made.cites_a_figure) == (
        "needs_person",
        True,
        False,
    )
    assert check_reply(reply(), request()).disposition == "nothing_to_cite"
    assert check_draft(OwnerReplyDraft(parts=[], left_open=[]), request()) == Checked(
        "nothing_to_cite", "the reply held no answer"
    )


def test_a_draft_whose_parts_all_broke_a_rule_has_nothing_usable() -> None:
    """protects=a draft none of whose answers can be used goes to a
    person, with the parts that were left out and the points left open;
    fails_when=such a draft is `drafted` or `nothing_to_cite`, or its row
    would not hold the parts that were left out;
    no_claim=the reason is the system's and quotes nothing.
    """
    made = check_reply(
        reply(
            part("The Association repairs the roofs.", point="The roof"),
            part(f"{ROOF_QUOTED} That is 100 percent.", section(), point="Roof 5"),
            left_open=["A broken light"],
        ),
        request(),
    )
    assert made == Checked(
        disposition="nothing_usable",
        reason="no answer of the reply could be used",
        parts=(),
        unusable=(
            Unusable(1, "no_source", "The roof"),
            # A point that is no usable text is not kept with its part.
            Unusable(2, "unusable_text", None),
        ),
        left_open=("A broken light",),
    )
    assert (made.outcome, made.is_draft) == ("needs_person", True)


@pytest.mark.parametrize(
    ("no_draft", "reason"),
    [
        ("refused", "the model declined to answer"),
        ("truncated", "the reply was cut short"),
        ("unparsed", "the reply could not be read"),
        ("too_large", "the request was too large to send"),
        (None, "the reply could not be read"),
    ],
)
def test_a_reply_that_is_no_draft_goes_to_a_person(no_draft: Any, reason: str) -> None:
    """protects=a refusal, a reply cut short, a reply that could not be
    read and a request too large to send each hand the email to a person
    under their own name, with a reason the system writes;
    fails_when=one of the four is taken for a draft, is named as another,
    or a reply with neither a draft nor a reason for none is taken;
    no_claim=the replies are written out; how a call ends is the model
    module's test.
    """
    none = OwnerReply(
        draft=None, no_draft=no_draft, model="scripted", prompt_version="v1"
    )
    made = check_reply(none, request())
    assert made == Checked(disposition=no_draft or "unparsed", reason=reason)
    assert (made.outcome, made.is_draft) == ("needs_person", False)


# --- A text ---------------------------------------------------------------------------

ZERO_WIDTH_SPACE = chr(0x200B)
SOFT_HYPHEN = chr(0xAD)
LINE_SEPARATOR = chr(0x2028)
PARAGRAPH_SEPARATOR = chr(0x2029)
LONE_SURROGATE = chr(0xD800)
SUPERSCRIPT_TWO = chr(0xB2)
VULGAR_HALF = chr(0xBD)
ROMAN_EIGHT = chr(0x2167)
ARABIC_FIVE = chr(0x665)

UNUSABLE_ANSWERS = {
    "a line feed": f"{ROOF_QUOTED}\nThe Association does.",
    "a carriage return": f"{ROOF_QUOTED}\rThe Association does.",
    "a tab": f"{ROOF_QUOTED}\tThe Association does.",
    "a NUL": f"{ROOF_QUOTED}\x00",
    "U+2028": f"{ROOF_QUOTED}{LINE_SEPARATOR}The Association does.",
    "U+2029": f"{ROOF_QUOTED}{PARAGRAPH_SEPARATOR}The Association does.",
    "a zero width space": f"{ROOF_QUOTED} The Associ{ZERO_WIDTH_SPACE}ation does.",
    "a soft hyphen": f"{ROOF_QUOTED} The Associ{SOFT_HYPHEN}ation does.",
    "half a surrogate pair": f"{ROOF_QUOTED} {LONE_SURROGATE}",
    "begins source:": f"source: {ROOF_QUOTED}",
    "Source: after its quotation": f"{ROOF_QUOTED} Source: the declaration.",
    "SOURCE: in capitals": f"{ROOF_QUOTED} SOURCE: the declaration.",
    "source: inside a longer word": f"{ROOF_QUOTED} Our resource: the declaration.",
    "empty": "",
    "white space alone": " \n ",
    "one character too long": f"{ROOF_QUOTED} " + "a" * (4_000 - len(ROOF_QUOTED)),
    "no text at all": None,
    "a number": 5,
}


@pytest.mark.parametrize("answer", UNUSABLE_ANSWERS.values(), ids=UNUSABLE_ANSWERS)
def test_an_answer_that_is_no_usable_text_leaves_its_part_out(answer: Any) -> None:
    """protects=an answer is one paragraph of 1 to 4,000 characters, with
    no line break of any kind, no character that is not drawn or cannot be
    stored, and nowhere the word "Source" and a colon, which is how code
    begins the line it writes under an answer;
    fails_when=an answer with a line feed, with U+2028, with a character
    of `Cc`, `Cf`, `Cs`, `Zl` or `Zp`, one that begins "source:" or holds
    "Source:" after its quotation, an empty one or one of 4,001 characters
    is kept, or is left out under another rule;
    no_claim=the answer is judged with the white space at its ends
    removed, as a command's payload removes it.
    """
    assert rule_of(part(answer, section())) == "unusable_text"
    assert usable_answer(answer) is None


def test_an_answer_at_its_limit_and_with_white_space_at_its_ends_is_usable() -> None:
    """protects=the rule of a text refuses what it names and nothing more;
    fails_when=an answer of exactly 4,000 characters, one that ends in a
    line feed that the stripping removes, or one that holds the word
    source with no colon, is left out;
    no_claim=the limit is counted in characters after stripping.
    """
    at_the_limit = f"{ROOF_QUOTED} " + "a" * (4_000 - len(ROOF_QUOTED) - 1)
    assert len(at_the_limit) == 4_000
    assert rule_of(part(at_the_limit, section())) is None
    assert rule_of(part(f"\n {ROOF_QUOTED}\n", section())) is None
    assert usable_answer(f"\n {ROOF_QUOTED}\n") == ROOF_QUOTED
    assert rule_of(part(f"{ROOF_QUOTED} That is its source.", section())) is None
    # The rule of a text itself, on its limit.
    assert usable_text("  abc  ", 3) == "abc"
    assert usable_text("abcd", 3) is None
    assert usable_text(" ", 3) is None and usable_text(None, 3) is None


UNUSABLE_POINTS = {
    "none": None,
    "empty": "",
    "white space alone": "   ",
    "one character too long": "a" * 201,
    "a digit": "Roof 5",
    "an Arabic-Indic digit": f"Roof {ARABIC_FIVE}",
    "a letter number": f"Roof {ROMAN_EIGHT}",
    "a superscript two": f"Roof{SUPERSCRIPT_TWO}",
    "a vulgar half": f"Roof {VULGAR_HALF}",
    "a straight quotation mark": f"The {STRAIGHT}roof{STRAIGHT}",
    "a left quotation mark": f"The {LEFT}roof",
    "a right quotation mark": f"The roof{RIGHT}",
    "a line feed": "The\nroof",
    "U+2028": f"The{LINE_SEPARATOR}roof",
    "a zero width space": f"The{ZERO_WIDTH_SPACE}roof",
    "no text at all": 7,
}


@pytest.mark.parametrize("point", UNUSABLE_POINTS.values(), ids=UNUSABLE_POINTS)
def test_a_point_that_is_no_usable_text_leaves_its_part_out(point: Any) -> None:
    """protects=a part needs a point, and a point is a model's words shown
    to the staff beside the form: it is held more closely than an answer;
    fails_when=a part whose point is none, empty, over 200 characters, or
    holds a digit, a quotation mark or a line break, is kept, or its point
    is kept in the record of what was left out;
    no_claim=a point is not in the letter.
    """
    broken = part(ROOF_QUOTED, section(), point=point)
    made = check_reply(reply(broken, GOOD), request())
    assert made.parts == (good_at(2),)
    assert made.unusable == (Unusable(1, "unusable_text", None),)
    assert usable_point(point) is None


def test_a_point_at_its_limit_is_usable() -> None:
    """protects=the rule of a point refuses what it names and no more;
    fails_when=a point of exactly 200 characters, one with white space at
    its ends, or one with a single quotation mark or a number in letters,
    leaves its part out;
    no_claim=only the three double marks and Unicode's digits are held.
    """
    assert rule_of(part(ROOF_QUOTED, section(), point="a" * 200)) is None
    assert usable_point("  The owner's two dogs  ") == "The owner's two dogs"
    assert rule_of(part(ROOF_QUOTED, section(), point="The owner's two dogs")) is None


def test_an_open_point_that_is_no_usable_text_is_left_out_alone() -> None:
    """protects=what a reply leaves for a person is shown as the model
    wrote it only where it is a usable text with no digit and no quotation
    mark, and one that is not costs nothing else of the reply;
    fails_when=an unusable entry is kept, a usable one is lost, their
    order moves, or a part is left out for an entry's sake;
    no_claim=the draft does not say that an entry was left out.
    """
    made = check_reply(
        reply(
            GOOD,
            left_open=[
                "  A broken light by the gate  ",
                "",
                "Call me at 5",
                f"The {STRAIGHT}pool{STRAIGHT} hours",
                "a" * 201,
                None,
                "A complaint about noise",
            ][:5],
        ),
        request(),
    )
    assert made.parts == (good_at(1),)
    assert made.unusable == ()
    assert made.left_open == ("A broken light by the gate",)
    kept = check_reply(
        reply(
            GOOD,
            left_open=[None, "A complaint about noise", "x\ny", "a" * 200, "Roof 5"],
        ),
        request(),
    )
    assert kept.left_open == ("A complaint about noise", "a" * 200)
    assert kept.parts == (good_at(1),)


# --- Criterion 4: a quotation is held to its section ----------------------------------


def test_a_sentence_begins_and_ends_where_the_spec_says() -> None:
    """protects=the one rule of where a sentence of a body begins and
    ends, which the check and the stand-in both ask;
    fails_when=a sentence does not begin at the body's start, after a
    full stop, a question mark or an exclamation mark that a space
    follows, or after a colon and a space that an upper-case letter
    follows; or does not end at such a mark that a space or the body's
    end follows;
    no_claim=an abbreviation that ends in a full stop reads as a
    sentence's end, which lets a shorter quotation pass.
    """
    body = "One two. Is it so? Yes! As amended, it reads: The fee is $35.00 a month."
    assert sentences_of(body) == [
        "One two.",
        "Is it so?",
        "Yes!",
        "As amended, it reads: The fee is $35.00 a month.",
        "The fee is $35.00 a month.",
    ]
    starts, ends = sentence_bounds(body)
    assert sorted(starts) == [0, 9, 19, 24, 46]
    assert body[46:] == "The fee is $35.00 a month."
    assert sorted(ends) == [8, 18, 23, len(body)]
    # A colon that a lower-case letter or a digit follows begins nothing,
    # and neither does a mark that no space follows: an amount, a number.
    plain = "It reads: the fee is $35.00. See 4.3: 15 days."
    assert sentences_of(plain) == ["It reads: the fee is $35.00.", "See 4.3: 15 days."]
    # A body whose last sentence has no closing mark cannot be quoted to
    # its end.
    assert sentences_of("One. Two") == ["One."]
    assert sentences_of("") == [] and sentences_of("   ") == []
    assert sentence_bounds("") == (frozenset(), frozenset())
    # Runs of white space are one space, and the ends are stripped.
    assert one_spaced("  One \n\t two.  ") == "One two."
    assert sentences_of("  One \n two.   Three.\n") == ["One two.", "Three."]
    # The world's bodies, as the tests below quote them.
    assert sentences_of(ROOFS) == [ROOFS_FIRST, ROOFS_SECOND]
    assert sentences_of(GRACE) == [GRACE_FIRST, GRACE_SECOND]
    assert sentences_of(PETS) == [PETS_FIRST, PETS_SECOND, PETS_THIRD]
    assert sentences_of(AMENDED) == [
        AMENDED_FIRST,
        f"As amended, it reads: {AMENDED_TEXT}",
        AMENDED_TEXT,
    ]


def test_the_quotation_marks_pair_in_the_order_they_stand() -> None:
    """protects=a quotation is the text between a pair of marks, the first
    with the second and the third with the fourth, whatever kind each is;
    fails_when=marks of different kinds do not pair, a curved mark pairs
    only with its own kind, or an odd number of marks gives quotations;
    no_claim=single marks and guillemets are no marks.
    """
    answer = f"a {STRAIGHT}b{RIGHT} c {LEFT}d{STRAIGHT} e"
    assert split_at_marks(answer) == ["a ", "b", " c ", "d", " e"]
    assert quotations_of(answer) == ["b", "d"]
    assert outside_quotations(answer) == ["a ", " c ", " e"]
    assert quotations_of("no marks") == []
    assert outside_quotations("no marks") == ["no marks"]
    assert quotations_of(f"{STRAIGHT}{STRAIGHT}") == [""]
    for odd in (STRAIGHT, f"a {LEFT}b", f"{STRAIGHT}a{STRAIGHT} {RIGHT}"):
        assert quotations_of(odd) is None and outside_quotations(odd) is None
    assert quotations_of(f"an owner's 'own' {GUILLEMETS}") == []


FALSE_QUOTATIONS = {
    "one letter differs": ROOFS_FIRST.replace("maintained", "maintainad"),
    "a letter is missing": ROOFS_FIRST.replace("roofs", "roof"),
    "the letter case differs": ROOFS_FIRST.replace("Association", "association"),
    "a word differs": ROOFS_FIRST.replace("the Association", "the owner"),
    "a comma is left out": ROOFS_FIRST.replace("Declaration,", "Declaration"),
    "another last mark": ROOFS_FIRST.replace("Association.", "Association!"),
}


@pytest.mark.parametrize("quotation", FALSE_QUOTATIONS.values(), ids=FALSE_QUOTATIONS)
def test_a_quotation_that_differs_from_the_body_is_false(quotation: str) -> None:
    """protects=a quotation is its section's sentence letter for letter:
    a person reads it as the documents' own words;
    fails_when=a quotation that differs from the body by one letter, by
    letter case, by a word or by a mark inside it is taken;
    no_claim=an apostrophe or a dash of another kind differs too.
    """
    assert quotation != ROOFS_FIRST
    assert not stands_in(quotation, ROOFS)
    assert rule_of(part(quoted(quotation), section())) == "false_quotation"


def test_a_quotation_that_joins_two_sentences_the_body_holds_apart_is_false() -> None:
    """protects=a quotation is one whole sentence or several that follow
    each other, as the body has them;
    fails_when=the first and the third sentence of a body, written as one
    quotation, are taken, or two sentences in the other order are;
    no_claim=each of the two alone is a true quotation, and is taken.
    """
    joined = f"{PETS_FIRST} {PETS_THIRD}"
    assert not stands_in(joined, PETS)
    assert rule_of(part(quoted(joined), section("D2", "2"))) == "false_quotation"
    turned = f"{ROOFS_SECOND} {ROOFS_FIRST}"
    assert rule_of(part(quoted(turned), section())) == "false_quotation"
    apart = f"{quoted(PETS_FIRST)} {quoted(PETS_THIRD)}"
    assert rule_of(part(apart, section("D2", "2"))) is None


PIECES = {
    "the end of a sentence": "the roofs are maintained by the Association.",
    "the start of a sentence": "Under this Declaration, the roofs are maintained",
    "the middle of a sentence": "the roofs are maintained",
    "a sentence and a piece of the next": f"{ROOFS_FIRST} That duty covers repair",
    "a piece and the next sentence": f"by the Association. {ROOFS_SECOND}",
    "one word": "Association",
    "the last mark alone": ".",
}


@pytest.mark.parametrize("piece", PIECES.values(), ids=PIECES)
def test_a_piece_of_a_sentence_is_no_quotation(piece: str) -> None:
    """protects=a quotation is never a piece of a sentence: a clause cut
    from its sentence can say what the sentence does not;
    fails_when=a piece of a sentence is taken, beside a whole sentence of
    the same section or alone;
    no_claim=the text after a colon that begins with an upper-case letter
    is taken as a sentence, which another test holds.
    """
    assert piece in ROOFS and not stands_in(piece, ROOFS)
    beside = f"{quoted(ROOFS_SECOND)} {quoted(piece)}"
    assert rule_of(part(beside, section())) == "false_quotation"
    assert rule_of(part(quoted(piece), section())) == "false_quotation"


def test_a_piece_of_a_number_and_an_amount_alone_are_no_quotations() -> None:
    """protects=a digit of a usable answer stands in a whole sentence of
    a cited section, and nowhere else between quotation marks: a model
    cannot quote a number into an answer by its digits;
    fails_when=the first digit of a count of days, the count, an amount
    alone, or a clause that holds one, is taken as a quotation beside a
    whole sentence of the same section;
    no_claim=the whole sentence that holds the number is taken.
    """
    whole = quoted(GRACE_SECOND)
    for piece in ("1", "15", "15 days", "a grace period of 15 days"):
        assert piece in GRACE and not stands_in(piece, GRACE)
        answer = f"{whole} It is {quoted(piece)}."
        assert rule_of(part(answer, section("D1", "4.2"))) == "false_quotation", piece
    for piece in ("$35.00", "35", "$", "a late fee of $35.00"):
        assert piece in AMENDED and not stands_in(piece, AMENDED)
        answer = f"{quoted(AMENDED_TEXT)} It is {quoted(piece)}."
        assert rule_of(part(answer, section("D3", "4.3"))) == "false_quotation", piece
    assert rule_of(part(quoted(GRACE_FIRST), section("D1", "4.2"))) is None


def test_a_quotation_is_taken_whatever_its_white_space_and_its_marks() -> None:
    """protects=a whole sentence is taken as a quotation whatever runs of
    white space a model wrote in it, whichever of the three kinds of mark
    stand around it, and with or without the sentence's last mark;
    fails_when=a quotation that differs from its sentence only in runs of
    white space, in the kind of its quotation marks or in leaving out the
    sentence's last mark is `false_quotation`;
    no_claim=white space is what Python calls white space; a letter that
    differs is another test's.
    """
    spaced = ROOFS_FIRST.replace(" ", "   ").replace(
        ",   the", f", {NO_BREAK_SPACE}the"
    )
    assert spaced != ROOFS_FIRST and one_spaced(spaced) == ROOFS_FIRST
    without_mark = ROOFS_FIRST.removesuffix(".")
    for answer in (
        f"{STRAIGHT}{spaced}{STRAIGHT}",
        f"{STRAIGHT}  {ROOFS_FIRST}  {STRAIGHT}",
        f"{LEFT}{ROOFS_FIRST}{RIGHT}",
        f"{LEFT}{ROOFS_FIRST}{STRAIGHT}",
        f"{RIGHT}{ROOFS_FIRST}{LEFT}",
        f"{STRAIGHT}{without_mark}{STRAIGHT}.",
        f"{LEFT}{without_mark}{RIGHT}, the declaration says.",
        f"{STRAIGHT}{ROOFS_SECOND.removesuffix('.')}{STRAIGHT}",
    ):
        assert rule_of(part(answer, section())) is None, answer
    assert stands_in(without_mark, ROOFS) and stands_in(spaced, ROOFS)
    # A body is read the same way: one whose own white space runs.
    assert stands_in("One two.", "One \n two.  Three.")
    # Leaving out more than the last mark is a piece.
    assert not stands_in(without_mark.removesuffix("n"), ROOFS)


def test_two_sentences_that_follow_each_other_are_one_quotation() -> None:
    """protects=sentences that follow each other may be quoted together;
    fails_when=two or three sentences of a body in their order, with or
    without the last one's mark, are `false_quotation`;
    no_claim=the white space between them is one space or a run.
    """
    both = f"{ROOFS_FIRST} {ROOFS_SECOND}"
    assert both == ROOFS
    assert rule_of(part(quoted(both), section())) is None
    assert rule_of(part(quoted(both.removesuffix(".")), section())) is None
    assert rule_of(part(quoted(f"{ROOFS_FIRST}   {ROOFS_SECOND}"), section())) is None
    last_two = f"{PETS_SECOND} {PETS_THIRD}"
    assert rule_of(part(quoted(last_two), section("D2", "2"))) is None
    assert rule_of(part(quoted(PETS), section("D2", "2"))) is None


def test_the_text_of_an_amendment_is_taken_on_a_body_of_the_world() -> None:
    """protects=the text an amendment gives a section, which stands after
    "As amended, it reads:" in the world's own wording, can be quoted by
    itself: it is what the section now says;
    fails_when=the text after the colon is `false_quotation`, with or
    without its last mark; or a piece of it, or the words before the colon
    cut off at it, are taken;
    no_claim=the body is the first wording of the world's template of an
    amended late fee, with the clause the world's documents write.
    """
    assert AMENDED == (
        "Section 4.3 of the Declaration is replaced in full. As amended, it "
        "reads: The Association adds a late fee of $35.00 to each assessment "
        "that is still unpaid when the grace period ends."
    )
    cited = section("D3", "4.3")
    assert rule_of(part(quoted(AMENDED_TEXT), cited)) is None
    assert rule_of(part(quoted(AMENDED_TEXT.removesuffix(".")), cited)) is None
    # The sentence that holds it, and the whole body, are taken too.
    assert rule_of(part(quoted(f"As amended, it reads: {AMENDED_TEXT}"), cited)) is None
    assert rule_of(part(quoted(AMENDED), cited)) is None
    assert rule_of(part(quoted(AMENDED_FIRST), cited)) is None
    after_the_colon = AMENDED_TEXT.removeprefix("The Association adds ")
    assert after_the_colon != AMENDED_TEXT
    for piece in (
        "As amended, it reads:",
        "As amended, it reads",
        f"it reads: {AMENDED_TEXT}",
        "The Association adds a late fee of $35.00",
        after_the_colon,
    ):
        assert piece in AMENDED
        assert rule_of(part(quoted(piece), cited)) == "false_quotation", piece
    # The amendment's text is no sentence of the section it replaced, and
    # that section was not sent.
    assert rule_of(part(quoted(AMENDED_TEXT), section("D1", "4.2"))) == (
        "false_quotation"
    )


def test_a_quotation_of_a_heading_is_false() -> None:
    """protects=the heading is no part of a body: what a section is
    called says what it is about, and not what it says;
    fails_when=a section's heading, or its number, between quotation
    marks is taken as a quotation of that section;
    no_claim=a heading whose words also stand as a whole sentence of the
    body would be taken, as that sentence; none of the world's does.
    """
    assert ROOFS_HEADING not in ROOFS
    for heading in (ROOFS_HEADING, "Maintenance", "Roofs", "5.1", "Pets"):
        answer = f"{quoted(heading)} {quoted(ROOFS_FIRST)}"
        assert rule_of(part(answer, section())) == "false_quotation", heading
        assert rule_of(part(quoted(heading), section())) == "false_quotation"
    assert not stands_in(ROOFS_HEADING, ROOFS)


# --- Criterion 5: every digit is accounted for ----------------------------------------

GRACE_CITED = section("D1", "4.2")
AMENDED_CITED = section("D3", "4.3")


def test_a_number_outside_a_quotation_is_a_stray_digit() -> None:
    """protects=an answer holds no number of the model's own: not the
    section's number restated, not a sum, not a date;
    fails_when=an answer with a number outside its quotations is taken,
    also where the same number stands inside its quotation;
    no_claim=a number written in letters is no digit.
    """
    for said in (
        "That is 15 days.",
        "So you have until the 20th.",
        "In 2025 that was different.",
        "Two weeks, or 14 days.",
        "It is $35.00.",
        "Call 555 0100.",
    ):
        answer = f"{quoted(GRACE_FIRST)} {said}"
        assert rule_of(part(answer, GRACE_CITED)) == "stray_digit", said
    in_letters = f"{quoted(GRACE_FIRST)} That is fifteen days."
    assert rule_of(part(in_letters, GRACE_CITED)) is None


def test_the_same_number_inside_a_quotation_of_a_cited_section_is_taken() -> None:
    """protects=a digit that stands in a whole sentence quoted from a
    cited section is accounted for;
    fails_when=the count of days, or the amount, inside the quotation of
    its own sentence leaves the part out;
    no_claim=that the sentence is the one that answers is not held.
    """
    assert "15" in GRACE_FIRST and "$35.00" in AMENDED_TEXT
    assert rule_of(part(quoted(GRACE_FIRST), GRACE_CITED)) is None
    assert rule_of(part(f"You have: {quoted(GRACE_FIRST)}", GRACE_CITED)) is None
    assert rule_of(part(quoted(AMENDED_TEXT), AMENDED_CITED)) is None
    assert rule_of(part(quoted(PETS_FIRST), section("D2", "2"))) is None


def test_a_cited_figures_value_is_taken_where_it_stands() -> None:
    """protects=a digit that is a cited figure's value, written after that
    figure's own text, a colon and a space, is accounted for, and no other
    digit is for its sake;
    fails_when=a cited figure stated as the sheet states it leaves the
    part out, or a digit beside the value, before the text, or the value
    a second time with no text before it, is taken;
    no_claim=a day's value holds digits and letters, and is held whole.
    """
    owed = figure("owed")
    assert rule_of(part("Amount owed: $245.00.", owed)) is None
    assert rule_of(part("Amount owed: $245.00", owed)) is None
    assert rule_of(part("Here it is. Amount owed: $245.00. That is all.", owed)) is None
    day = (figure("latest_payment"), figure("latest_payment_day"))
    stated = (
        "Latest payment received: $50.00. Day of the latest payment: March 5, 2025."
    )
    assert rule_of(part(stated, *day)) is None
    # Stated twice is stated.
    twice = "Amount owed: $245.00. Again, Amount owed: $245.00."
    assert rule_of(part(twice, owed)) is None
    for answer in (
        # A digit beside the value.
        "Amount owed: $245.007.",
        "Amount owed: $245.00 0.",
        "Amount owed: $245.00, or 245 dollars.",
        "Amount owed: $245.00 as of March 5.",
        # A digit before the text.
        "1. Amount owed: $245.00.",
        # The value a second time, with no text before it.
        "Amount owed: $245.00. So $245.00 is open.",
        # Another figure's value, which is not cited.
        "Amount owed: $245.00. The last charge was $295.00.",
    ):
        assert rule_of(part(answer, owed)) == "stray_digit", answer
    # A longer number that holds the value is not the value: the figure
    # is then not stated at all.
    assert rule_of(part("Amount owed: $1,245.00.", owed)) == "figure_not_stated"
    # A cited section's number is no cover for a figure's digits, and a
    # figure's value none for a section's.
    mixed = f"{quoted(GRACE_FIRST)} Amount owed: $245.00. See section 4.2."
    assert rule_of(part(mixed, GRACE_CITED, owed)) is None
    assert rule_of(part(f"{mixed} It is 4.2.", GRACE_CITED, owed)) == "stray_digit"


TAKEN_AS_A_NUMBER = (
    "See section 4.3.",
    "Section 4.3 says so.",
    "SECTION 4.3 says so.",
    "It is in section 4.3, as amended.",
    "(section 4.3)",
    "By section 4.3: it is so.",
    "section 4.3",
    "Section 4.3 and again section 4.3.",
)
NOT_TAKEN_AS_A_NUMBER = (
    # Another number.
    "See section 14.3.",
    "See section 4.35.",
    "See section 4.3.1.",
    "See section 4.30.",
    "See section 4.",
    "See section 3.",
    # No such word before it.
    "See 4.3.",
    "It is 4.3 of the declaration.",
    "See article 4.3.",
    "See sections 4.3.",
    "See subsection 4.3.",
    "See section  4.3.",
    f"See section{NO_BREAK_SPACE}4.3.",
    "See section-4.3.",
    "See section no. 4.3.",
    # A second number beside it.
    "See section 4.3 and 4.2.",
    f"See section 4.3{chr(0xB2)}.",
)


@pytest.mark.parametrize("said", TAKEN_AS_A_NUMBER)
def test_the_number_of_a_cited_section_is_taken_after_the_word_section(
    said: str,
) -> None:
    """protects=an answer may name a section it cites as the word
    "section" and its number, in any letter case, since code names each
    source under the answer the same way;
    fails_when=the number of a cited section, directly after the word
    "section" and one space, leaves the part out;
    no_claim=the word stands by itself and the number as it was sent.
    """
    assert rule_of(part(f"{quoted(AMENDED_TEXT)} {said}", AMENDED_CITED)) is None


@pytest.mark.parametrize("said", NOT_TAKEN_AS_A_NUMBER)
def test_another_number_is_not_taken_for_a_cited_sections(said: str) -> None:
    """protects=only the cited section's own number is taken, and only
    where it stands as one: `14.3`, `4.35` and `4.3.1` are other numbers,
    and `4.3` with no such word before it is a number of the model's own;
    fails_when=one of them is taken for the cited section `4.3`, or the
    number is taken after another word, after two spaces, or after a
    longer word that ends in "section";
    no_claim=the last three, a word that only ends in "section", a space
    that is no plain space and a plural, are this build's reading of "the
    word section and one space".
    """
    assert rule_of(part(f"{quoted(AMENDED_TEXT)} {said}", AMENDED_CITED)) == (
        "stray_digit"
    )


def test_where_a_sections_number_stands_as_one() -> None:
    """protects=each clause of where a cited section's number is taken,
    by itself: after the word "section", in any letter case, and one
    space, where the character after the number is no digit and is no
    point that a digit follows;
    fails_when=the place of the number is not the one given, or the
    number is taken inside `4.35`, `4.3.1` or `14.3`, after a longer
    word, or with no such word;
    no_claim=a digit that follows the number is a stray digit by itself,
    so a whole answer would be left out without these two clauses too:
    they are held here on the function alone.
    """
    places = owner_reply._section_number_places
    assert places("See section 4.3.", "4.3") == [12]
    assert places("Section 4.3, and SECTION 4.3", "4.3") == [8, 25]
    assert places("See section 4.3", "4.3") == [12]
    assert places("See section 4.3. Next", "4.3") == [12]
    for other in (
        "See section 4.35.",
        "See section 4.3.1.",
        "See section 14.3.",
        f"See section 4.3{chr(0xB2)}",
        f"See section 4.3.{chr(0xBD)}",
        "See subsection 4.3.",
        "See 4.3.",
        "See section  4.3.",
    ):
        assert places(other, "4.3") == [], other
    # A number that is the start of another is told from it.
    assert places("See section 4.3.", "4") == []
    assert places("See section 4. Then", "4") == [12]
    # A number is held as it was sent, with every character of it.
    assert places("See section A.1(b).", "A.1(b)") == [12]
    assert places("See section a.1(b).", "A.1(b)") == []


def test_the_number_of_a_section_the_part_does_not_cite_is_a_stray_digit() -> None:
    """protects=a section's number is accounted for only where the part
    cites that section;
    fails_when=the number of a section that was sent and is not cited, or
    of the section a document of another reference holds, is taken;
    no_claim=two documents can hold one number; the number is the cited
    one's, whichever document it is of.
    """
    answer = f"{quoted(AMENDED_TEXT)} See section 4.2."
    assert rule_of(part(answer, AMENDED_CITED)) == "stray_digit"
    both = f"{quoted(AMENDED_TEXT)} {quoted(GRACE_FIRST)} See section 4.2."
    assert rule_of(part(both, AMENDED_CITED, GRACE_CITED)) is None
    # A number that holds no digit is still named as one.
    lettered = dataclasses.replace(
        DOCUMENTS[1], sections=(SectionGiven("A", "Pets", PETS),)
    )
    asked = build_request(EMAIL, (DOCUMENTS[0], lettered), SHEET)
    named = part(f"{quoted(PETS_FIRST)} See section A.", section("D2", "A"))
    assert broken_rule(named, asked) is None


@pytest.mark.parametrize(
    "character",
    [SUPERSCRIPT_TWO, VULGAR_HALF, ROMAN_EIGHT, ARABIC_FIVE, chr(0x2460), "7"],
    ids=[
        "superscript-two",
        "vulgar-half",
        "roman-eight",
        "arabic-five",
        "circled-one",
        "seven",
    ],
)
def test_a_superscript_two_and_a_vulgar_half_are_digits(character: str) -> None:
    """protects=a digit is any character of Unicode's categories `Nd`,
    `Nl` and `No`: a number cannot be written into an answer in another
    script or as a fraction's sign;
    fails_when=a superscript two, a vulgar half, a letter number or a
    digit of another script outside a quotation is taken;
    no_claim=a number written in letters is no digit.
    """
    assert is_digit(character)
    answer = f"{quoted(ROOFS_FIRST)} That is{character} so."
    assert rule_of(part(answer, section())) == "stray_digit"
    assert not is_digit("a") and not is_digit("$") and not is_digit(".")


def test_nothing_joins_across_a_quotation() -> None:
    """protects=each stretch of an answer between quotations is read by
    itself: a figure or a section's number is named in the answer's own
    words, on one side of a quotation;
    fails_when=the word "section" before a quotation and the number after
    it are taken together, or a digit inside a quotation is held against
    what stands outside;
    no_claim=this is the build's reading of "outside the quotations".
    """
    cut = f"See section {quoted(AMENDED_TEXT)} 4.3."
    assert rule_of(part(cut, AMENDED_CITED)) == "stray_digit"
    # Also where the two would read as one with the quotation taken out.
    closed_up = f"See section{quoted(AMENDED_TEXT)} 4.3."
    assert closed_up.replace(quoted(AMENDED_TEXT), "") == "See section 4.3."
    assert rule_of(part(closed_up, AMENDED_CITED)) == "stray_digit"
    # A figure's text on one side of a quotation and its colon on the
    # other are not the text and a colon.
    apart = f"Amount owed{quoted(AMENDED_TEXT)}: none."
    assert apart.replace(quoted(AMENDED_TEXT), "") == "Amount owed: none."
    assert rule_of(part(apart, AMENDED_CITED)) is None
    together = f"{quoted(AMENDED_TEXT)} Amount owed: none."
    assert rule_of(part(together, AMENDED_CITED)) == "uncited_figure"
    # What a quotation holds is not read as the answer's own words: the
    # section's own sentence names a section and an amount.
    assert "Section 4.3" in AMENDED_FIRST
    assert rule_of(part(quoted(AMENDED_FIRST), AMENDED_CITED)) is None

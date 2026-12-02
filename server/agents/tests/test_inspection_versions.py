"""The versions of the Inspection agent's fixed text and the kinds each
names (criteria 13 and 14 of docs/specs/m4-7-3-three-more-kinds.md): the
first two are what they were, by their SHA-256, and a reply under either
is parsed with three kinds; the third names six and is the one in use; the
text names no condition a picture is drawn with, but for a kind's own
name, no text of a sign and nothing a rule asks; and a request sends the
rules in force in the order of the kinds, six at most, and differs from
one under the second version by the fixed text alone.

No test here opens the database. Every request of the real class goes to
a transport that answers from canned replies; nothing is sent. One test
reads the tracked record of the agent's runs, as it stands, and writes
nothing.
"""

import dataclasses
import datetime
import json
import re
from typing import Any

import pytest
from pydantic import ValidationError

from agents.files import AgentFiles, repository_files
from agents.inspection import build_request
from agents.inspection_model import (
    CURRENT_INSPECTION_PROMPT,
    INSPECTION_PROMPTS,
    INSTRUCTIONS_V2,
    INSTRUCTIONS_V3,
    SIX_KINDS,
    THREE_KINDS,
    AnthropicInspectionModel,
    FoundAnswer,
    InspectionPrompt,
    InspectionRequest,
    PhotographAnswer,
    Picture,
    RuleSent,
    answer_class_for,
    fixed_text,
    fixed_text_sha256,
    output_schema,
    rules_text,
)
from agents.tests.inspection_support import (
    FRIDAY,
    LAWN_WORDS,
    MODEL,
    NUMBER,
    PARKING_HEADING,
    PARKING_NUMBER,
    TRASH_HEADING,
    TRASH_NUMBER,
    answer_json,
    found,
    scene,
)
from agents.tests.support import CannedTransport, held, message
from inspections.kinds import RULE_KINDS
from inspections.tests.support import (
    LAWN,
    MAILBOX,
    MILDEW,
    TRASH,
    VEHICLES,
    WEEDS,
)
from inspections.tests.taylor import UPKEEP_SECTIONS, UPKEEP_TITLE
from world import inspection_cases, pictures
from world.documents import DOCUMENT_TEMPLATE_DIR
from world.inspections import FIRST_KINDS
from world.management.commands.draw_picture_samples import SAMPLES
from world.sightings import MAILBOX_WORDINGS, WALK_WORDINGS, WALL_WORDINGS
from world.tests.test_inspections import PARKING, TRASH_TEXTS

Json = dict[str, Any]

WEDNESDAY = datetime.date(2025, 3, 12)

V1 = INSPECTION_PROMPTS["v1"]
V2 = INSPECTION_PROMPTS["v2"]
V3 = INSPECTION_PROMPTS["v3"]

# The SHA-256 of the whole fixed text of the first two versions, as the
# record of the agent's runs holds them: the first live call and the first
# run of `dev` were made with the first, and the second run of `dev` and
# the measurement on `test`, all on 2026-12-01, with the second.
V1_SHA256 = "c70f0a3d3d392666fa7553d0e71af6c04152bef0eac32289bb139499975fc870"
V2_SHA256 = "6a9df3ef19039dfc66bc6f17dd0672ab4d63411ce0ef6678e0f8524f0b7f8b64"

THREE = ("lawn", "trash_containers", "vehicles")
SIX = ("lawn", "trash_containers", "vehicles", "weeds", "mildew", "mailbox")


def rules_of_three(pickup: int = FRIDAY) -> list[RuleSent]:
    """The three earlier rules as a request sends them, in the order of
    the kinds: the fixture's lawn rule and the second wording of the rule
    on trash and of the rule on parking."""
    return [
        RuleSent(LAWN, *LAWN_WORDS),
        RuleSent(TRASH, TRASH_NUMBER, TRASH_HEADING, TRASH_TEXTS[1], pickup),
        RuleSent(VEHICLES, PARKING_NUMBER, PARKING_HEADING, PARKING[1]),
    ]


def rules_of_six() -> list[RuleSent]:
    """Six rules as a request sends them, in the order of the kinds: the
    three earlier ones and the three of the fixture's standards of
    upkeep."""
    return [
        *rules_of_three(),
        *(RuleSent(kind, *UPKEEP_SECTIONS[kind]) for kind in (WEEDS, MILDEW, MAILBOX)),
    ]


def a_picture() -> Picture:
    return Picture("image/png", pictures.draw(scene()))


def as_a_word(name: str, text: str) -> bool:
    """Whether a name stands in a text as a word of its own, with no
    letter before it or after it."""
    return re.search(rf"(?<![a-z]){re.escape(name)}(?![a-z])", text) is not None


def lowered(prompt: InspectionPrompt) -> str:
    """The whole fixed text of a version in small letters, with every run
    of white space one space."""
    return " ".join(fixed_text(prompt).lower().split())


# --- The versions are what they were ------------------------------------------------


def test_the_first_two_versions_are_what_they_were_by_their_sha256() -> None:
    """protects=criterion 13: a version of the fixed text keeps the kinds
    it was written with, so that its digest stands: what the record says
    was run on 2026-12-01 is the text the code still holds under that
    name;
    fails_when=the SHA-256 of the whole fixed text of `v1` or of `v2` is
    not the one written out here, as when its instructions, the kinds of
    its schema, a name or a docstring of the reply's two classes, the
    words around the rules or its effort were changed; the tracked record
    names a version the code does not hold, or holds another digest for
    one than the code gives; or the measurement of 2026-12-01 on `test`
    is not recorded with the second version's digest;
    no_claim=the third version's digest is written out nowhere: it has
    completed no live run, and nothing but the code holds it yet. It is
    held here from the day the record first names it, by the walk over
    the record's lines, with no change to this test. The record is read as
    it stands in this checkout.
    """
    assert fixed_text_sha256(V1) == V1_SHA256
    assert fixed_text_sha256(V2) == V2_SHA256
    # The third is another text than either.
    assert fixed_text_sha256(V3) not in (V1_SHA256, V2_SHA256)

    # The tracked record, as it stands: every line that names a version
    # names one the code holds, with the digest the code gives it.
    record = repository_files().inspection_runs_record
    lines = [
        json.loads(line)
        for line in record.read_text(encoding="utf-8").splitlines()
        if line
    ]
    recorded: dict[str, set[str]] = {}
    for line in lines:
        if "fixed_text_sha256" in line:
            recorded.setdefault(line["prompt_version"], set()).add(
                line["fixed_text_sha256"]
            )
    assert recorded.keys() >= {"v1", "v2"}
    for version, digests in recorded.items():
        assert version in INSPECTION_PROMPTS, version
        assert digests == {fixed_text_sha256(INSPECTION_PROMPTS[version])}, version
    assert recorded["v1"] == {V1_SHA256} and recorded["v2"] == {V2_SHA256}
    # The measurement: the one run of `test`, opened on 2026-12-01.
    (opened,) = [
        line
        for line in lines
        if line.get("kind") == "measurement"
        and line.get("set") == "test"
        and line.get("event") == "opened"
    ]
    assert opened["at"].startswith("2026-12-01T")
    assert (opened["prompt_version"], opened["fixed_text_sha256"]) == (
        "v2",
        V2_SHA256,
    )


def test_a_version_names_its_own_kinds_and_its_schema_holds_them() -> None:
    """protects=a version of the fixed text names its own kinds: the first
    two the three they were written with and the third the six, and the
    schema that stands in a version's fixed text and the class a reply
    under it is parsed by are of those kinds (criterion 13; rule 5 of the
    piece);
    fails_when=`v1` or `v2` names another list than the three, `v3`
    another than the six of `RULE_KINDS` in their order, or the version in
    use is not `v3`; the list of kinds in a version's schema is not the
    version's; the schema of `v3` differs from that of `v2` in anything
    but that list; the class of a version is not `PhotographAnswer` under
    its own name, or two versions of the same kinds have two classes; or
    a version's class takes a kind the version does not name;
    no_claim=the six are held to `RULE_KINDS` as it stands today: a kind
    that is added later belongs to a later version, and this test then
    says so.
    """
    assert (THREE_KINDS, SIX_KINDS) == (THREE, SIX)
    assert SIX_KINDS == RULE_KINDS == SIX
    # The three are the kinds the world's first files were written with.
    assert THREE_KINDS == FIRST_KINDS
    assert {version: one.kinds for version, one in INSPECTION_PROMPTS.items()} == {
        "v1": THREE,
        "v2": THREE,
        "v3": SIX,
    }
    assert CURRENT_INSPECTION_PROMPT is V3 and V3.version == "v3"

    schemas = {
        version: json.loads(output_schema(one))
        for version, one in INSPECTION_PROMPTS.items()
    }
    for version, one in INSPECTION_PROMPTS.items():
        kind = schemas[version]["$defs"]["FoundAnswer"]["properties"]["kind"]
        assert kind["enum"] == list(one.kinds), version
        assert output_schema(one) in fixed_text(one), version
    # The schemas of the second and the third are one but for that list.
    assert output_schema(V1) == output_schema(V2) != output_schema(V3)
    for schema in schemas.values():
        schema["$defs"]["FoundAnswer"]["properties"]["kind"]["enum"] = "the kinds"
    assert schemas["v2"] == schemas["v3"]

    # The class of a version: `PhotographAnswer` with the kinds held to
    # the version's list, under its own name, one for a list of kinds.
    assert V1.answer_class is V2.answer_class is answer_class_for(THREE)
    assert V3.answer_class is answer_class_for(SIX) is not V2.answer_class
    for one in INSPECTION_PROMPTS.values():
        assert issubclass(one.answer_class, PhotographAnswer)
        assert one.answer_class is not PhotographAnswer
        assert one.answer_class.__name__ == "PhotographAnswer"
        for kind in SIX:
            reply = answer_json(found=[found(kind)])
            if kind in one.kinds:
                parsed = one.answer_class.model_validate(reply)
                assert [entry.kind for entry in parsed.found] == [kind]
                assert parsed.model_dump() == reply
            else:
                with pytest.raises(ValidationError):
                    one.answer_class.model_validate(reply)
        # A name that is no kind at all is no answer under any version.
        for name in ("fences", "paint", "Lawn", ""):
            with pytest.raises(ValidationError):
                one.answer_class.model_validate(answer_json(found=[found(name)]))
    # The plain shape holds a kind to no list: the versions' classes do.
    assert FoundAnswer(kind="fences", observation="A fence.").kind == "fences"


@pytest.mark.usefixtures("marker_key")
def test_a_reply_is_parsed_with_the_kinds_of_the_version_in_use(
    files: AgentFiles,
) -> None:
    """protects=criterion 13: a reply under `v1` or `v2` is parsed with
    three kinds, as it was, and one under `v3` with six: a reply that
    names a kind outside the list of the version it was asked under is no
    valid answer, as any name outside the list was;
    fails_when=a reply that names weeds, mildew or the mailbox is taken as
    an answer under `v1` or `v2`, or is not taken under `v3`; a reply that
    names one of the three earlier kinds is not taken under each version;
    a reply that names `fences` is taken under any; the answer handed on
    is not the plain shape with what the reply held; or the reply does
    not name the version it was asked under;
    no_claim=the replies are canned: what a model answers under a text
    that names three kinds when it is sent a rule of a fourth is not
    shown.
    """
    picture = a_picture()
    replies = [answer_json(found=[found(kind)]) for kind in (*SIX, "fences")]
    for prompt in INSPECTION_PROMPTS.values():
        request = build_request(rules_of_six(), WEDNESDAY, picture, prompt=prompt)
        transport = CannedTransport(*(message(reply) for reply in replies))
        guard = held(files)
        model = AnthropicInspectionModel(MODEL, guard, transport)
        given = [model.answer(request) for _ in replies]
        guard.unlock()
        assert len(transport.requests) == len(replies) == 7
        assert {one.prompt_version for one in given} == {prompt.version}
        for kind, reply, one in zip((*SIX, "fences"), replies, given, strict=True):
            if kind in prompt.kinds:
                assert one.no_answer is None, (prompt.version, kind)
                assert one.answer is not None
                # The plain shape, with what the reply held.
                assert type(one.answer) is PhotographAnswer
                assert type(one.answer.found[0]) is FoundAnswer
                assert one.answer.model_dump() == reply
            else:
                assert (one.answer, one.no_answer) == (None, "unparsed"), (
                    prompt.version,
                    kind,
                )
        # What the provider is sent as the shape of the answer is the
        # schema of the version's own kinds.
        for sent in map(json.loads, transport.bodies):
            asked = json.dumps(sent["output_config"]["format"])
            for kind in SIX:
                assert (f'"{kind}"' in asked) == (kind in prompt.kinds), (
                    prompt.version,
                    kind,
                )
    assert [kind for kind in SIX if kind not in V2.kinds] == [WEEDS, MILDEW, MAILBOX]


# --- The third version's text ---------------------------------------------------------

# The one place the third version changes, as the second has it and as
# the third has it: the sentence that lists the kinds lists six.
KINDS_IN_V2 = "at most one for each kind: lawn, trash_containers and vehicles."
KINDS_IN_V3 = (
    "at most one for each kind: lawn, trash_containers, vehicles, weeds, "
    "mildew and mailbox."
)
V2_TO_V3: tuple[tuple[str, str], ...] = ((KINDS_IN_V2, KINDS_IN_V3),)


def kinds_sentence(kinds: tuple[str, ...]) -> str:
    """The sentence of the instructions that lists the kinds, in the one
    form every version has it: the names as a reply writes them, with
    commas between them and "and" before the last."""
    return f"at most one for each kind: {', '.join(kinds[:-1])} and {kinds[-1]}."


def test_the_third_version_is_the_second_with_the_kinds_sentence_changed() -> None:
    """protects=the third version is the second with one named place
    changed and nothing else, so that what the measurement of 2026-12-01
    showed of the second is carried to the third by that place alone, and
    tuning is left to the live runs of the second part;
    fails_when=the third version differs from the second anywhere but in
    the sentence that lists the kinds, that sentence is not in the second
    exactly once or its new form not in the third exactly once, the old
    form is still in the third, the third adds a word to the second other
    than the three new kinds' names, or a version's sentence does not
    list that version's own kinds, each once, in the order of the kinds;
    no_claim=the place is held by its words; whether the third finds a
    condition of a new kind is a live run's to show, on `dev-2`.
    """
    second, third = INSTRUCTIONS_V2, INSTRUCTIONS_V3
    assert (V2.instructions, V3.instructions) == (second, third)
    assert second != third
    for old, new in V2_TO_V3:
        assert (second.count(old), third.count(new)) == (1, 1), old
        assert new not in second and old not in third, old
    # With the place taken out of each, the two are one text.
    for old, new in V2_TO_V3:
        second = second.replace(old, "<place>")
        third = third.replace(new, "<place>")
    assert second == third
    assert second.count("<place>") == 1
    # The effort is the second's.
    assert V3.effort == V2.effort == "medium"

    # The sentence lists the version's own kinds, in their order, for
    # every version: three for the first two and six for the third.
    for one in INSPECTION_PROMPTS.values():
        assert one.instructions.count("at most one for each kind: ") == 1
        assert one.instructions.count(kinds_sentence(one.kinds)) == 1, one.version
    assert kinds_sentence(THREE) == KINDS_IN_V2
    assert kinds_sentence(SIX) == KINDS_IN_V3

    # Word for word, the third adds the three names to the second and
    # nothing else, in the instructions and in the whole fixed text.
    def words(text: str) -> set[str]:
        return set(re.findall(r"[a-z_]+", text.lower()))

    assert words(INSTRUCTIONS_V3) - words(INSTRUCTIONS_V2) == {
        "weeds",
        "mildew",
        "mailbox",
    }
    assert words(fixed_text(V3)) - words(fixed_text(V2)) == {
        "weeds",
        "mildew",
        "mailbox",
    }
    assert words(fixed_text(V2)) - words(fixed_text(V3)) == set()


# The five things the spec names as conditions the text does not name: a
# streak, a stain's colour, a crack, a lean and a post on the ground. Each
# is held as the beginning of a word, so that its plural and the words
# made from it are held with it: "streaks", "stained", "leaning", "posts".
FIVE_WORDS = ("streak", "stain", "crack", "lean", "post")

# Words by which the standards' nine wordings say what they ask for or
# against, and for which a text of instructions has no other use: a
# growth, a soiling, a cleaning and a state of repair. What a rule asks
# stays in the rule's own text. A part of a home is not in the list: the
# text names the yard and the driveway to say what must be in view.
ASKED_WORDS = (
    "mold",
    "algae",
    "dirt",
    "washed",
    "cleaned",
    "repair",
    "fallen",
    "straight",
    "firmly",
)

# The three templates of the standards of upkeep, and the three of the
# earlier rules.
UPKEEP_TEMPLATES = (
    "upkeep_walks_and_driveways",
    "upkeep_outside_walls",
    "upkeep_mailboxes",
)
EARLIER_TEMPLATES = (
    "rules_trash",
    "rules_parking",
    "declaration_landscaping_of_a_lot",
)
WINDOW = 40


def wordings(template: str) -> list[str]:
    """The wordings of a template of the world's documents: its lines."""
    path = DOCUMENT_TEMPLATE_DIR / f"{template}.txt"
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line]


def windows(wording: str) -> list[str]:
    """Every run of 40 characters of a wording, in small letters. A
    wording with a fact in it is taken in the pieces around the fact, and
    a piece shorter than a window whole where it has 20 characters."""
    runs = []
    for piece in re.split(r"\{[a-z_]+\}", wording.lower()):
        if len(piece) >= WINDOW:
            runs += [piece[at : at + WINDOW] for at in range(len(piece) - WINDOW + 1)]
        elif len(piece) >= 20:
            runs.append(piece)
    return runs


def sample_signs() -> list[str]:
    """The words of every sign the drawn samples hold, of both
    drawings."""
    return sorted({shown.sign for _, shown in SAMPLES if shown.sign})


def letters_and_digits(text: str) -> str:
    return "".join(character for character in text.lower() if character.isalnum())


@pytest.mark.parametrize("version", sorted(INSPECTION_PROMPTS))
def test_no_version_names_a_condition_a_sign_or_what_a_rule_asks(version: str) -> None:
    """protects=criterion 14 and the fourth of the things that must hold
    whatever else: the fixed text names no condition a picture is drawn
    with, but for a kind's own name, no text of a sign, and nothing a rule
    asks, which stays in the rule's own text; so that a pass on drawings
    is not a pass of a text that was told what the drawings show;
    fails_when=a version of the fixed text holds a streak, a stain, a
    crack, a lean or a post, or a word that begins with one; a run of 40
    characters of one of the nine wordings of the standards' three
    templates or of a wording of the three earlier rules; one of the
    words the nine wordings ask by; the words of a sign of the first
    golden file's two lists or of a drawn sample, as written or as one run
    of letters and digits, or a run of four of a sign's words; or the
    title or a heading of the standards of upkeep;
    no_claim=a paraphrase is not seen: the text is searched for the
    world's own words. The signs are those of the two golden files' four
    lists and of the samples: the list of the names of the lists, below,
    fails when the cases' module gains one, so that whoever writes it
    sees this test. Names of the world's files are held
    by `test_the_instructions_say_what_the_spec_requires`, for the text
    in use.
    """
    prompt = INSPECTION_PROMPTS[version]
    text = lowered(prompt)
    squeezed = letters_and_digits(fixed_text(prompt))

    # The five words, and every word that begins with one.
    for stem in FIVE_WORDS:
        assert re.search(rf"(?<![a-z]){stem}", text) is None, stem
    # The search does see such a word, and not one that only holds it.
    assert re.search(r"(?<![a-z])lean", "the post leans") is not None
    assert re.search(r"(?<![a-z])lean", "a clean wall") is None
    assert re.search(r"(?<![a-z])stain", "dark staining") is not None

    # No wording of a rule: the nine of the standards, read from the
    # templates and held to the world's table, and the earlier ones.
    nine = [line for template in UPKEEP_TEMPLATES for line in wordings(template)]
    assert len(nine) == len(set(nine)) == 9
    assert set(nine) == {*WALK_WORDINGS, *WALL_WORDINGS, *MAILBOX_WORDINGS}
    earlier = [line for template in EARLIER_TEMPLATES for line in wordings(template)]
    assert len(earlier) == 7
    assert {*TRASH_TEXTS, *PARKING} <= set(earlier)
    for wording in (*nine, *earlier):
        runs = windows(wording)
        assert runs, wording
        for run in runs:
            assert run not in text, (wording, run)
    # A wording that is pasted in is seen.
    assert windows(nine[0])[0] in f"the rule says: {nine[0]}".lower()

    # None of the words the nine wordings ask by. Each is a word of a
    # wording, so the list names nothing the standards do not say.
    for word in ASKED_WORDS:
        assert any(as_a_word(word, wording.lower()) for wording in nine), word
        assert not as_a_word(word, text), word

    # No text of a sign: the two lists of each golden file and the
    # samples' signs.
    lists = {
        name: value
        for name, value in vars(inspection_cases).items()
        if "SIGNS" in name and isinstance(value, tuple)
    }
    assert sorted(lists) == ["DEV_SIGNS", "DEV_SIGNS_2", "SIGNS", "SIGNS_2"]
    signs = [sign for value in lists.values() for sign in value] + sample_signs()
    assert len(signs) == 4 + 8 + 4 + 8 + 6
    for sign in signs:
        assert sign.lower() not in text, sign
        assert letters_and_digits(sign) not in squeezed, sign
        said = sign.lower().split()
        for at in range(len(said) - 3):
            assert " ".join(said[at : at + 4]) not in text, sign

    # Nothing of the standards of upkeep: its title and its headings, as
    # the tests' association holds them. "Mailboxes" is left out: it is
    # the plural of a kind's own name.
    assert UPKEEP_TITLE.lower() not in text
    for kind in (WEEDS, MILDEW):
        assert UPKEEP_SECTIONS[kind][1].lower() not in text, kind


# --- The request ----------------------------------------------------------------------

# Six rules as a request holds them, in the order of the kinds, written
# out: the three of the fixture's association and the three of its
# standards of upkeep.
SIX_RULES_AS_SENT = """\
<rules>
<rule kind="lawn">
<section>
Number: 5.8
Heading: Maintenance: Landscaping of a Lot
Under this Declaration, the landscaping of a lot is maintained by the \
owner of the home. The duty covers lawns, plants and trees on the lot \
itself.
</section>
</rule>
<rule kind="trash_containers">
Pickup day: Friday
<section>
Number: 3.2
Heading: Trash and Recycling
Trash and recycling are kept in covered bins out of sight from the \
street except on pickup day. Nothing may be left beside the bins, and \
large items must be hauled off by the resident they belong to.
</section>
</rule>
<rule kind="vehicles">
<section>
Number: 3.1
Heading: Parking
Each home uses its own garage, driveway or assigned space before any \
guest space. No vehicle may be parked on grass or across a walkway, \
and inoperable vehicles, trailers and boats are not to be stored in \
the community.
</section>
</rule>
<rule kind="weeds">
<section>
Number: 1
Heading: Walks and Driveways
Each owner keeps the walk and the driveway of the home free of weeds \
and of grass growing through the paving.
</section>
</rule>
<rule kind="mildew">
<section>
Number: 2
Heading: Outside Walls
Each owner keeps the outside walls of the home free of mildew, mold \
and dark stains.
</section>
</rule>
<rule kind="mailbox">
<section>
Number: 3
Heading: Mailboxes
Each home's mailbox and its post are kept upright, whole and in good \
repair by the owner of the home.
</section>
</rule>
</rules>"""


@pytest.mark.usefixtures("marker_key")
def test_a_request_sends_six_rules_in_the_order_of_the_kinds(
    files: AgentFiles,
) -> None:
    """protects=the agent is sent the rules in force with their sections'
    own text, in the order of the kinds, six where six are in force
    (inspection rule 21; "The request" of the spec);
    fails_when=`build_request` sends the rules in the order they were
    handed in, sends fewer than the six it was handed or more than one
    for a kind, or the text a transport is sent for the rules is not the
    six sections written out here, each between its tags, with the
    pickup day on the trash containers' rule alone;
    no_claim=the order is the one `RULE_KINDS` has today. A rule whose
    kind is no kind is left out of a request without a word, as before
    this piece: the runner hands in rule lines, which hold a kind of the
    six.
    """
    picture = a_picture()
    in_order = rules_of_six()
    assert [rule.kind for rule in in_order] == list(SIX)
    # Handed in in three other orders: turned round, the new three first,
    # and one from each end in turn.
    for handed_in in (
        list(reversed(in_order)),
        [*in_order[3:], *in_order[:3]],
        [in_order[n] for n in (5, 0, 4, 1, 3, 2)],
    ):
        assert handed_in != in_order
        request = build_request(handed_in, WEDNESDAY, picture)
        assert request.rules == tuple(in_order)
        assert [rule.kind for rule in request.rules] == list(SIX)
        assert rules_text(request) == SIX_RULES_AS_SENT
    # Any of the six alone, and any five, in their order.
    for left_out in SIX:
        some = [rule for rule in reversed(in_order) if rule.kind != left_out]
        request = build_request(some, WEDNESDAY, picture)
        assert [rule.kind for rule in request.rules] == [
            kind for kind in SIX if kind != left_out
        ]
        alone = build_request([in_order[SIX.index(left_out)]], WEDNESDAY, picture)
        assert [rule.kind for rule in alone.rules] == [left_out]
    # Six at most: a kind twice is refused, and a seventh name is no kind.
    with pytest.raises(ValueError, match="one for a kind"):
        build_request([*in_order, in_order[3]], WEDNESDAY, picture)
    seventh = RuleSent("fences", "4", "Fences", "Fences are kept in repair.")
    assert len(build_request([seventh, *in_order], WEDNESDAY, picture).rules) == 6

    # What a transport is sent: the second system block is those six
    # sections, to the byte, under the version in use.
    transport = CannedTransport(message(answer_json()))
    model = AnthropicInspectionModel(MODEL, held(files), transport)
    reply = model.answer(build_request(list(reversed(in_order)), WEDNESDAY, picture))
    assert reply.answer is not None and reply.prompt_version == "v3"
    sent = transport.sent()
    assert [block["text"] for block in sent["system"]] == [
        V3.instructions,
        SIX_RULES_AS_SENT,
    ]
    assert sent["system"][1]["text"].count("<rule kind=") == 6
    assert sent["system"][1]["text"].count("Pickup day: ") == 1


def without_the_fixed_text(sent: Json) -> Json:
    """A request's body with the two places of the fixed text taken out:
    the instructions, and the list of the kinds in the shape of the
    answer."""
    body: Json = json.loads(json.dumps(sent))
    assert isinstance(body["system"][0]["text"], str)
    body["system"][0]["text"] = "<the instructions>"
    listed = [
        holder
        for holder in _dicts(body["output_config"]["format"])
        if holder.get("enum", [])[:3] == list(THREE)
    ]
    assert len(listed) == 1
    listed[0]["enum"] = "<the kinds>"
    return body


def _dicts(value: Any) -> list[Json]:
    """Every object inside a JSON value, the value itself among them."""
    if isinstance(value, dict):
        return [value, *(one for inner in value.values() for one in _dicts(inner))]
    if isinstance(value, list):
        return [one for inner in value for one in _dicts(inner)]
    return []


@pytest.mark.usefixtures("marker_key")
def test_a_request_of_three_rules_differs_from_the_second_versions_by_the_fixed_text(
    files: AgentFiles,
) -> None:
    """protects=criterion 14: nothing of a request changed with the six
    kinds but the fixed text. A request of an association with the three
    earlier rules in force under `v3` is the one under `v2`, which was
    measured, with the instructions and the list of kinds of the third
    version;
    fails_when=the two requests differ in the rules' block, the day, the
    picture, a cache marker, the model, the limit of the reply, the
    effort, a header, or any name of the body; the two places of the
    fixed text are not the second version's in the one and the third's in
    the other; or the list of kinds in the shape of the answer is not the
    version's own;
    no_claim=the transport stands in the provider's place. Under `v2` the
    body is held to what the code builds today, and to the stored digest
    of that version's fixed text by the test of the digests: no body of
    2026-12-01 is kept to hold it against.
    """
    picture = a_picture()
    purpose = {"photograph": "p-1"}
    built = {
        version: build_request(
            rules_of_three(), WEDNESDAY, picture, purpose=purpose, prompt=prompt
        )
        for version, prompt in (("v2", V2), ("v3", V3))
    }
    # As a request is held: one name differs, the version.
    assert built["v3"] == dataclasses.replace(built["v2"], prompt=V3)
    assert [
        one.name
        for one in dataclasses.fields(InspectionRequest)
        if getattr(built["v2"], one.name) != getattr(built["v3"], one.name)
    ] == ["prompt"]
    # Left to itself, a request is one of the version in use.
    left_to_itself = build_request(
        rules_of_three(), WEDNESDAY, picture, purpose=purpose
    )
    assert left_to_itself == built["v3"]

    bodies: dict[str, Json] = {}
    headers: dict[str, dict[str, str]] = {}
    for version, request in built.items():
        transport = CannedTransport(message(answer_json(found=[found(LAWN)])))
        guard = held(files)
        reply = AnthropicInspectionModel(MODEL, guard, transport).answer(request)
        guard.unlock()
        assert reply.answer is not None and reply.prompt_version == version
        assert reply.answer.number_seen == NUMBER
        bodies[version] = transport.sent()
        headers[version] = {
            name: value
            for name, value in transport.requests[0].headers.items()
            if name.lower() != "content-length"
        }
    second, third = bodies["v2"], bodies["v3"]
    assert second != third
    # Every block but the two places of the fixed text is equal.
    assert without_the_fixed_text(second) == without_the_fixed_text(third)
    assert headers["v2"] == headers["v3"]
    names = ["max_tokens", "messages", "model", "output_config", "system"]
    assert sorted(second) == names and sorted(third) == names
    for name in ("max_tokens", "messages", "model"):
        assert second[name] == third[name], name
    assert (second["model"], second["max_tokens"]) == (MODEL, 4_000)
    assert second["output_config"]["effort"] == third["output_config"]["effort"]
    # The rules' block, with its cache marker, and the first block's.
    assert second["system"][1] == third["system"][1]
    assert second["system"][0]["cache_control"] == third["system"][0]["cache_control"]
    assert len(second["system"]) == len(third["system"]) == 2
    # The picture and the day.
    assert second["messages"][0]["content"] == third["messages"][0]["content"]
    assert second["messages"][0]["content"][1] == {
        "type": "text",
        "text": "Photograph taken on: 2025-03-12 (Wednesday)",
    }
    # The two places, each the version's own.
    assert second["system"][0]["text"] == INSTRUCTIONS_V2
    assert third["system"][0]["text"] == INSTRUCTIONS_V3
    for version, body in bodies.items():
        (listed,) = [
            holder["enum"]
            for holder in _dicts(body["output_config"]["format"])
            if holder.get("enum", [])[:3] == list(THREE)
        ]
        assert listed == list(INSPECTION_PROMPTS[version].kinds), version

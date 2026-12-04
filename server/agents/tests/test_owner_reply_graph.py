"""The graph of one draft's steps: its routes, what it makes of each
ending of a repair, which answers it never asks again, what fails, and
what it is compiled with (docs/specs/m4-2-3-owner-reply-repair.md, "The
graph"; criteria 3, 4, 5, 7, 9 and 16).

Every run here is `owner_reply_graph.run` on a request built in memory,
with a model of the test that answers what the test tells it to and keeps
what it was asked. No test reaches a database: what the runner writes of
a run is `test_owner_reply_repair_runner.py`'s.
"""

import dataclasses
import threading
from typing import Any

import pytest

from agents.invoice import RunStopped
from agents.model import ModelNoAnswer, ModelRejected, ModelRetryable, ModelUnavailable
from agents.owner_reply import (
    Checked,
    CheckedPart,
    Unusable,
    broken_rule,
    build_request,
    check_draft,
    check_reply,
)
from agents.owner_reply_graph import RECURSION_LIMIT, compiled, run
from agents.owner_reply_model import (
    OWNER_REPLY_PROMPTS,
    OwnerReply,
    OwnerReplyRequest,
)
from agents.owner_reply_repair import (
    RULES,
    Ended,
    Repair,
    RepairMade,
    RepairRequest,
)
from agents.spend import SpendError
from agents.tests.owner_reply_repair_support import (
    BROKEN,
    GRACE_PART,
    OWED_PART,
    PETS_PART,
    R1,
    ROOFS_PART,
    SECOND_ROOFS_PART,
    came,
    draft,
    left_out,
    no_parts,
    scripted,
)
from agents.tests.owner_reply_runner_support import (
    REPAIR_TOKENS,
    ScriptedOwnerReplyModel,
    no_pause,
)
from agents.tests.owner_reply_support import (
    DOCUMENTS,
    EMAIL,
    GOOD,
    ROOFS_FIRST,
    ROOFS_SOURCE,
    SHEET,
    figure,
    good_at,
    part,
    quoted,
    request,
    section,
)


def ended(
    model: ScriptedOwnerReplyModel, asked: OwnerReplyRequest | None = None
) -> Ended:
    return run(model, asked or request(), R1, no_pause)


def the_checked(done: Ended) -> Checked:
    assert done.checked is not None, done
    return done.checked


# --- The routes (criterion 3) ---------------------------------------------------------


def test_a_reply_that_leaves_no_part_out_makes_one_call() -> None:
    """protects=with the loop on, an email whose first reply leaves no
    answer out gets the one call it gets today and the draft it gets
    today (criterion 3);
    fails_when=a run whose first reply's parts all pass makes a repair
    call, does not end with the `Checked` that `check_reply` gives that
    reply, holds a repair, or does not hold the reply as the model
    returned it;
    no_claim=the model is scripted and the request built in memory; that
    the runner then writes the row it wrote is the runner's tests under
    both parameters.
    """
    model = scripted(draft(ROOFS_PART, OWED_PART, left_open=["A broken light"]))
    asked = request()
    done = run(model, asked, R1, no_pause)
    assert (len(model.requests), model.asked_again) == (1, [])
    assert model.requests == [asked]
    assert done.reply is not None
    assert done.checked == check_reply(done.reply, asked)
    assert the_checked(done).disposition == "drafted"
    assert [one.place for one in the_checked(done).parts] == [1, 2]
    assert the_checked(done).left_open == ("A broken light",)
    assert (done.left, done.repairs, done.stopped) == (None, (), None)
    assert (done.repair_calls, done.repaired) == (0, 0)


def test_a_part_left_out_and_mended_stands_at_its_own_place() -> None:
    """protects=an answer code left out is asked for once more, with the
    email's own request, that answer and the rule it broke, and where what
    comes back passes the checks it takes the left-out answer's place in
    the draft that stands (criterion 3; owner reply rule 17 as the merge
    words it);
    fails_when=one part left out and mended does not make two calls; the
    repair is not asked with the email's own request, the place, the part
    as the model returned it, the rule it broke and the repair; the
    mended part does not stand at the left-out part's place, between the
    parts before and after it; `unusable` is not empty; the open points
    are not the first reply's; or the first reply is not kept as it came;
    no_claim=the model is scripted; that the proposal's payload holds the
    mended part at that place is the runner's test.
    """
    broken = left_out("unpaired_quotation", point="The roof")
    first = draft(GRACE_PART, broken, PETS_PART, left_open=["A broken light"])
    model = scripted(first, ROOFS_PART)
    asked = request()
    done = run(model, asked, R1, no_pause)

    # Two calls: the draft's and one repair's.
    assert (len(model.requests), len(model.asked_again)) == (1, 1)
    assert model.asked_again == [
        RepairRequest(asked, 2, broken, "unpaired_quotation", R1)
    ]
    assert model.asked_again[0].request is asked
    assert model.asked_again[0].part is broken

    checked = the_checked(done)
    assert checked.disposition == "drafted" and checked.unusable == ()
    assert [(one.place, one.point) for one in checked.parts] == [
        (1, "The grace period"),
        (2, "The roof"),
        (3, "Pets"),
    ]
    assert checked.parts[1] == CheckedPart(
        place=2, point="The roof", answer=quoted(ROOFS_FIRST), sources=(ROOFS_SOURCE,)
    )
    assert checked.left_open == ("A broken light",)
    assert done.repairs == (
        RepairMade(2, "unpaired_quotation", "mended", (ROOFS_PART,), REPAIR_TOKENS),
    )
    assert (done.repair_calls, done.repaired, done.stopped) == (1, 1, None)
    # The first reply is as the model returned it: the left-out part is
    # still its second.
    assert done.reply is not None and done.reply.draft is first
    assert first.parts[1] is broken


@pytest.mark.parametrize(
    ("returned", "ending", "kept"),
    [
        # A part that breaks a rule, another than the first reply's.
        (BROKEN["stray_digit"], "not_usable", 1),
        # Two parts, each of which would pass alone.
        (came(ROOFS_PART, SECOND_ROOFS_PART), "not_usable", 2),
        # No part.
        (came(), "no_part", 0),
        (no_parts("refused"), "refused", 0),
        (no_parts("truncated"), "truncated", 0),
        (no_parts("unparsed"), "unparsed", 0),
    ],
    ids=["breaks-a-rule", "two-parts", "no-part", "refused", "truncated", "unparsed"],
)
def test_a_repair_that_fails_leaves_the_first_answer_as_it_was_listed(
    returned: Any, ending: str, kept: int
) -> None:
    """protects=a repair that fails changes nothing: the first answer
    stays left out, with the rule it broke in the first reply, and the
    draft is the one the one-call agent would have proposed (criterion 3;
    owner reply rule 17 as the merge words it);
    fails_when=a returned part that breaks a rule, a reply of two parts,
    a reply of none, or a reply that was refused, cut short or could not
    be read is used, changes a usable part, is not named by its ending, or
    leaves the first part listed with another rule than the one it broke
    in the first reply, with another place or another point; the repair
    is not counted as one that was sent; or the draft's call is made a
    second time after a repair that failed;
    no_claim=the model is scripted; that nothing of such a repair is
    stored is the runner's test.
    """
    broken = left_out("unpaired_quotation", point="The roof")
    model = scripted(draft(GRACE_PART, broken), returned)
    asked = request()
    done = run(model, asked, R1, no_pause)

    assert model.places == [2]
    # One draft call, whatever the repair came to: the scripted model
    # would give its one answer again and say nothing.
    assert len(model.requests) == 1
    checked = the_checked(done)
    assert done.reply is not None
    assert checked == check_reply(done.reply, asked)
    assert checked.disposition == "drafted"
    assert [one.place for one in checked.parts] == [1]
    assert checked.unusable == (Unusable(2, "unpaired_quotation", "The roof"),)
    (made,) = done.repairs
    assert (made.place, made.rule, made.ending) == (2, "unpaired_quotation", ending)
    assert len(made.parts) == kept
    assert made.tokens == REPAIR_TOKENS
    assert (done.repair_calls, done.repaired, done.stopped) == (1, 0, None)


def test_five_parts_left_out_are_asked_for_three_times_in_the_order_of_the_parts() -> (
    None
):
    """protects=an email costs at most four calls: the draft's and three
    repairs, one for an answer, in the order of the parts (criterion 3;
    owner reply rule 18 as the merge words it);
    fails_when=five parts left out make more or fewer than three repair
    calls, the calls are not for the first three left-out parts in the
    order of the parts, each with its own rule, the last two do not stay
    listed, or a mended part and a failed one are not each at its place;
    no_claim=the model is scripted, and the cap is `r1`'s three.
    """
    rules = ["no_source", "stray_digit", "unknown_source", "false_quotation"]
    first = draft(
        left_out(rules[0], point="First"),
        GRACE_PART,
        left_out(rules[1], point="Second"),
        left_out(rules[2], point="Third"),
        left_out(rules[3], point="Fourth"),
        left_out(rules[0], point="Fifth"),
    )
    # The first is mended, the second comes back broken, the third mended.
    model = scripted(first, ROOFS_PART, BROKEN["no_source"], PETS_PART)
    done = ended(model)

    assert len(model.requests) == 1
    assert model.places == [1, 3, 4]
    assert [asked.rule for asked in model.asked_again] == rules[:3]
    checked = the_checked(done)
    assert [(one.place, one.point) for one in checked.parts] == [
        (1, "The roof"),
        (2, "The grace period"),
        (4, "Pets"),
    ]
    assert checked.unusable == (
        Unusable(3, "stray_digit", "Second"),
        Unusable(5, "false_quotation", "Fourth"),
        Unusable(6, "no_source", "Fifth"),
    )
    assert [(made.place, made.ending) for made in done.repairs] == [
        (1, "mended"),
        (3, "not_usable"),
        (4, "mended"),
    ]
    assert (done.repair_calls, done.repaired) == (3, 2)


@pytest.mark.parametrize(
    "first",
    [
        OwnerReply(
            draft=None, no_draft="refused", model="scripted", prompt_version="v2"
        ),
        OwnerReply(
            draft=None, no_draft="truncated", model="scripted", prompt_version="v2"
        ),
        OwnerReply(
            draft=None, no_draft="unparsed", model="scripted", prompt_version="v2"
        ),
        OwnerReply(
            draft=None, no_draft="too_large", model="scripted", prompt_version="v2"
        ),
        # More parts than a draft may hold, each of which breaks a rule.
        draft(*[left_out("no_source") for _ in range(13)]),
        # A draft with no part.
        draft(left_open=["A broken light"]),
    ],
    ids=["refused", "truncated", "unparsed", "too-large", "invalid", "no-part"],
)
def test_a_reply_that_is_no_draft_and_a_draft_with_no_part_are_not_asked_again(
    first: Any,
) -> None:
    """protects=a reply that is no draft is not asked for again, and
    neither is a draft that holds no part: this piece adds no second call
    for a whole reply (criterion 3; owner reply rule 18 as the merge words
    it);
    fails_when=a reply that was refused, cut short, could not be read or
    was too large to send, one that holds more than a draft may, or a
    draft with no part makes a repair call, or does not end with the
    `Checked` that `check_reply` gives it;
    no_claim=the model is scripted.
    """
    model = scripted(first)
    asked = request()
    done = run(model, asked, R1, no_pause)
    assert (len(model.requests), model.asked_again) == (1, [])
    assert done.reply is not None
    assert done.checked == check_reply(done.reply, asked)
    assert the_checked(done).disposition != "drafted"
    assert (done.repairs, done.stopped) == ((), None)


def test_a_draft_whose_parts_all_broke_a_rule_is_drafted_once_one_is_mended() -> None:
    """protects=the loop can make a draft of a reply that had nothing
    usable: where one of its answers is mended, the email is proposed with
    that answer, and the others stay listed (criterion 3);
    fails_when=a draft whose two parts each broke a rule, the first of
    which is mended, does not end `drafted` with the mended part at the
    first place and the second part listed; or the same draft with no
    repair mended does not end `nothing_usable` with both listed;
    no_claim=the model is scripted.
    """
    first = draft(
        left_out("no_source", point="First"), left_out("stray_digit", point="Second")
    )
    asked = request()
    assert check_draft(first, asked).disposition == "nothing_usable"

    mended = ended(scripted(first, ROOFS_PART, came()))
    checked = the_checked(mended)
    assert checked.disposition == "drafted" and checked.reason is None
    assert checked.parts == (
        CheckedPart(1, "The roof", quoted(ROOFS_FIRST), (ROOFS_SOURCE,)),
    )
    assert checked.unusable == (Unusable(2, "stray_digit", "Second"),)
    assert (mended.repair_calls, mended.repaired) == (2, 1)

    none = ended(scripted(first, came(), came()))
    assert the_checked(none) == check_draft(first, asked)
    assert the_checked(none).disposition == "nothing_usable"
    assert (none.repair_calls, none.repaired) == (2, 0)


# --- Every answer a repair returns is held by the checks (criterion 4) ---------------


@pytest.mark.parametrize("rule", RULES)
def test_a_returned_part_that_breaks_a_rule_is_not_used(rule: str) -> None:
    """protects=what of a reply is usable has one place: an answer that
    was asked for again reaches a person only where `check_draft` passes
    it, as every answer does (criterion 4; owner reply rule 17 as the
    merge words it);
    fails_when=for one of the ten rules, a part a repair returns that
    breaks that rule is used: it stands among the usable parts, the first
    part is no longer listed with the rule it broke, or the repair is
    called `mended`;
    no_claim=one part for each rule, written out; the rules themselves
    are held by the checks' own tests.
    """
    returned = BROKEN[rule]
    asked = request()
    assert broken_rule(returned, asked) == rule
    first_rule = "no_source" if rule != "no_source" else "stray_digit"
    broken = left_out(first_rule, point="The roof")
    model = scripted(draft(broken), returned)
    done = run(model, asked, R1, no_pause)

    assert model.places == [1]
    checked = the_checked(done)
    assert checked.parts == ()
    assert checked.unusable == (Unusable(1, first_rule, "The roof"),)
    assert checked.disposition == "nothing_usable"
    assert [made.ending for made in done.repairs] == ["not_usable"]
    assert done.repaired == 0
    # The same part where it breaks no rule is used: the search can fail.
    assert broken_rule(GOOD, asked) is None
    assert the_checked(ended(scripted(draft(broken), GOOD))).parts == (good_at(1),)


def test_a_returned_part_that_states_another_value_than_the_sheets_is_not_used() -> (
    None
):
    """protects=a figure reaches a person only as the sheet states it: a
    part a repair returns that cites a figure and states another value
    than the sheet's is left out as every such part is (criterion 4). The
    repair file's own first replies hold such a sentence, `$0.00` beside
    a sheet that says another amount, so a model that is asked again may
    well hand one back;
    fails_when=a returned part that cites the amount owed and states
    `$999.00`, or `$0.00`, where the sheet says `$245.00` stands among the
    usable parts, alone or beside a true sentence of the same answer, or
    its repair is called `mended`;
    no_claim=the amount owed alone, of the sheet's six figures; and a
    value that is the sheet's but for another home's account cannot be
    told from the right one by any check.
    """
    asked = request()
    assert {one.name: one.value for one in SHEET}["owed"] == "$245.00"
    broken = part("$245.00.", figure("owed"), point="What is owed")
    assert broken_rule(broken, asked) == "figure_not_stated"
    for answer, rule in (
        ("Amount owed: $999.00.", "figure_not_stated"),
        ("Amount owed: $0.00.", "figure_not_stated"),
        # The sheet's own statement, and then another value: the second
        # amount is a digit no cited figure accounts for.
        ("Amount owed: $245.00. Amount owed: $0.00.", "stray_digit"),
    ):
        returned = part(answer, figure("owed"), point="What is owed")
        assert broken_rule(returned, asked) == rule, answer
        model = scripted(draft(broken), returned)
        done = run(model, asked, R1, no_pause)

        assert model.places == [1], answer
        checked = the_checked(done)
        assert checked.parts == (), answer
        assert checked.unusable == (
            Unusable(1, "figure_not_stated", "What is owed"),
        ), answer
        assert [made.ending for made in done.repairs] == ["not_usable"], answer
        assert done.repaired == 0, answer
    # The sheet's own statement is used: the search can fail.
    done = ended(scripted(draft(broken), OWED_PART))
    assert [made.ending for made in done.repairs] == ["mended"]
    assert len(the_checked(done).parts) == 1


# --- What fails (criterion 5) ---------------------------------------------------------


def test_a_draft_call_that_is_left_ends_the_graph_with_no_repair() -> None:
    """protects=a draft's call that fails after its last attempt leaves
    the email for a later run, as today: nothing is checked and no answer
    is asked for again (criterion 5);
    fails_when=a draft's call that fails with `ModelRetryable` three
    times does not end the graph with its reason, makes more than three
    calls, makes a repair call, or holds a reply or anything checked;
    no_claim=the model is scripted; that the runner calls such an email
    `left` is the runner's test under both parameters.
    """
    waits: list[float] = []
    model = scripted(ModelRetryable("overloaded"))
    done = run(model, request(), R1, waits.append)
    assert done == Ended(left="overloaded", reply=None, checked=None)
    assert (len(model.requests), model.asked_again) == (3, [])
    assert waits == [5.0, 30.0]


@pytest.mark.parametrize(
    "error",
    [RunStopped("no answer came"), SpendError("the limit is reached")],
    ids=["run-stopped", "the-guard"],
)
def test_an_error_out_of_the_drafts_call_leaves_the_run_as_itself(
    error: BaseException,
) -> None:
    """protects=`RunStopped` and the guard's error out of the draft's
    call stop the run with nothing written for that email, as today
    (criterion 5);
    fails_when=an error the draft's call raises is caught, wrapped or
    turned into an ending: it does not leave `run` as the same object;
    no_claim=the model is scripted; `ModelNoAnswer` and `ModelRejected`
    are turned into `RunStopped` by `ask_model`, whose own test holds
    that.
    """
    model = scripted(error)
    with pytest.raises(type(error)) as raised:
        ended(model)
    assert raised.value is error
    assert model.asked_again == []


def test_a_repair_call_that_keeps_failing_leaves_its_part_listed_and_is_counted() -> (
    None
):
    """protects=a repair's call that fails after its last attempt is one
    more repair that failed: its part stays listed, the run goes on to
    the next answer, and the request that was sent is counted
    (criterion 5);
    fails_when=a repair call that fails with `ModelRetryable` three times
    is tried more or less than three times, stops the run, is not named
    `left`, is not counted in `repair_calls`, states tokens, or keeps the
    next left-out part from being asked;
    no_claim=the model is scripted.
    """
    failing = ModelRetryable("overloaded")
    first = draft(
        left_out("no_source", point="First"), left_out("stray_digit", point="Second")
    )
    model = scripted(first, failing, failing, failing, ROOFS_PART)
    waits: list[float] = []
    done = run(model, request(), R1, waits.append)
    assert model.places == [1, 1, 1, 2]
    assert waits == [5.0, 30.0]
    assert done.repairs == (
        RepairMade(1, "no_source", "left"),
        RepairMade(2, "stray_digit", "mended", (ROOFS_PART,), REPAIR_TOKENS),
    )
    assert the_checked(done).unusable == (Unusable(1, "no_source", "First"),)
    assert (done.repair_calls, done.repaired, done.stopped) == (2, 1, None)


@pytest.mark.parametrize(
    "error",
    [
        ModelNoAnswer("no answer came"),
        ModelRejected("the request was refused", 400),
        SpendError("the limit is reached"),
        RunStopped("stopped by hand"),
        ModelUnavailable("the model cannot be called"),
    ],
    ids=["no-answer", "rejected", "the-guard", "run-stopped", "unavailable"],
)
def test_a_repair_call_that_stops_the_run_is_kept_with_the_draft_as_it_stood(
    error: BaseException,
) -> None:
    """protects=where a repair's call stops the run, the email in hand
    is recorded first, with the draft as it stood: the graph ends with the
    error kept, an earlier repair of the same email kept, and that repair
    counted nowhere (criterion 5; owner reply rule 18 as the merge words
    it);
    fails_when=`ModelNoAnswer`, `ModelRejected`, the guard's refusal,
    `RunStopped` or another error of the model's out of a repair's call
    leaves `run` as an error; the error kept is not the one that would
    have stopped the run; the earlier mended repair is lost; the repair
    that stopped is among the repairs or counted; the part it was asked
    for is not listed with the rule it broke; or a later left-out part is
    asked for all the same;
    no_claim=the model is scripted; that the runner writes the email and
    then raises the error is the runner's test.
    """
    first = draft(
        left_out("no_source", point="First"),
        left_out("stray_digit", point="Second"),
        left_out("unknown_source", point="Third"),
    )
    model = scripted(first, ROOFS_PART, error)
    done = ended(model)

    assert model.places == [1, 2]
    assert done.stopped is not None
    if isinstance(error, (ModelNoAnswer, ModelRejected)):
        # `ask_repair` hands these on as a stop of the run, with their reason.
        assert isinstance(done.stopped, RunStopped)
        assert done.stopped.reason == error.reason
    else:
        assert done.stopped is error
    assert done.repairs == (
        RepairMade(1, "no_source", "mended", (ROOFS_PART,), REPAIR_TOKENS),
    )
    assert (done.repair_calls, done.repaired) == (1, 1)
    checked = the_checked(done)
    assert [one.place for one in checked.parts] == [1]
    assert checked.unusable == (
        Unusable(2, "stray_digit", "Second"),
        Unusable(3, "unknown_source", "Third"),
    )


def test_an_error_out_of_a_repair_that_is_no_stop_leaves_the_run_as_itself() -> None:
    """protects=an error out of a repair that is no stop of a run is a
    fault of the code, and is not hidden: it ends the run as any such
    error does (criterion 5, and the spec's known limits);
    fails_when=an error out of a repair's call that is none of
    `RunStopped`, the guard's error and the model's errors is caught and
    kept, or turned into an ending;
    no_claim=the model is scripted.
    """
    fault = KeyError("a fault of the code")
    model = scripted(draft(left_out()), fault)
    with pytest.raises(KeyError) as raised:
        ended(model)
    assert raised.value is fault


def test_a_route_that_does_not_end_raises_and_the_run_stops() -> None:
    """protects=a route that fails to end raises, and the run stops:
    the graph is invoked with a limit of steps of its own, 16, under
    which no run of a repair of one to three calls can fail to end
    (criterion 5);
    fails_when=a repair that is made to hold a hundred calls, as a build
    with the cap taken away would, runs to an end on a draft of twelve
    left-out parts none of which is mended, or raises anything but
    `RunStopped`; the limit is another than 16; or a run of three repairs
    does not end under it;
    no_claim=the repair of a hundred calls is forced past the class's own
    refusal, by the test alone: no code makes one.
    """
    assert RECURSION_LIMIT == 16
    endless = dataclasses.replace(R1)
    object.__setattr__(endless, "calls", 100)
    twelve = draft(*[left_out("no_source", point="Left out") for _ in range(12)])
    model = scripted(twelve, *[came() for _ in range(12)])
    with pytest.raises(RunStopped, match="did not end within 16"):
        run(model, request(), endless, no_pause)
    # It was stopped by the limit of steps, on its way to a seventh
    # repair: a run of k repairs needs 2k + 3 steps.
    assert 1 <= len(model.asked_again) <= 7

    # The same draft under `r1` ends after three.
    again = scripted(twelve, came(), came(), came())
    done = run(again, request(), R1, no_pause)
    assert again.places == [1, 2, 3] and done.repair_calls == 3


# --- The pass-overs (criterion 7) ------------------------------------------------------


@pytest.mark.parametrize(
    "where", ["subject", "body", "title", "number", "heading", "section-body"]
)
def test_an_email_or_a_document_that_holds_a_repair_tag_gets_no_repair_call(
    where: str,
) -> None:
    """protects=a left-out answer is never sent between tags the email
    or a document of its association already holds: no answer of such an
    email is asked for again, and its draft is the one-call agent's
    (criterion 7);
    fails_when=an email whose subject or body holds a repair tag, or one
    a title, a section's number, heading or body among whose documents
    holds one, gets a repair call, or does not end with the `Checked`
    that `check_reply` gives its first reply; or the same reply with no
    tag anywhere gets none;
    no_claim=the model is scripted; the four tags are held by the repair
    module's own test.
    """
    tag = "a line that holds <rule_broken> as written"
    email, documents = EMAIL, DOCUMENTS
    changes: dict[str, Any]
    if where in ("subject", "body"):
        changes = {where: tag}
        email = dataclasses.replace(EMAIL, **changes)
    elif where == "title":
        documents = (dataclasses.replace(DOCUMENTS[0], title=tag), *DOCUMENTS[1:])
    else:
        changes = {"body" if where == "section-body" else where: tag}
        # The declaration's first section, which no part here cites.
        changed = dataclasses.replace(DOCUMENTS[0].sections[0], **changes)
        documents = (
            dataclasses.replace(
                DOCUMENTS[0], sections=(changed, *DOCUMENTS[0].sections[1:])
            ),
            *DOCUMENTS[1:],
        )
    asked = build_request(email, documents, SHEET)
    first = draft(ROOFS_PART, left_out("stray_digit"))
    model = scripted(first)
    done = run(model, asked, R1, no_pause)
    assert (len(model.requests), model.asked_again) == (1, [])
    assert done.reply is not None
    assert done.checked == check_reply(done.reply, asked)
    assert [entry.rule for entry in the_checked(done).unusable] == ["stray_digit"]
    assert done.repairs == ()
    # With no tag the same reply is asked for again.
    assert ended(scripted(first, came())).repair_calls == 1


def test_a_part_that_is_passed_over_stays_left_out_and_the_next_is_asked() -> None:
    """protects=an answer that cannot be marked as data is never sent:
    it stays left out with the rule it broke, makes no call and does not
    count toward the three, and the next left-out answer is asked
    (criterion 7);
    fails_when=a part one of whose own texts holds one of the fourteen
    tags, a source's document among them, a part one of whose texts ends
    `<document reference=`, or a part with half of a surrogate pair is
    asked for again, counts toward the three, or keeps the next left-out
    part from being asked; or such a part is no longer listed;
    no_claim=the model is scripted; the parts are built with no
    validation.
    """
    passed_over = [
        part("An answer <untrusted_email> here.", point="A tag of the draft's"),
        part("An answer </left_out_answer> here.", point="A tag of the repair's"),
        part("An answer.", section("</document>", "5.1"), point="A source's document"),
        part("An answer <document reference=", point="The line's own mark"),
        part(f"An answer {chr(0xD83D)}", section(), point="Half a pair"),
    ]
    asked = request()
    rules = [broken_rule(one, asked) for one in passed_over]
    assert None not in rules
    # Five parts that are passed over, and then four that are not.
    first = draft(
        *passed_over,
        left_out("no_source", point="Sixth"),
        left_out("stray_digit", point="Seventh"),
        left_out("unknown_source", point="Eighth"),
        left_out("no_source", point="Ninth"),
    )
    model = scripted(first, came(), came(), came())
    done = run(model, asked, R1, no_pause)
    assert model.places == [6, 7, 8]
    assert [made.place for made in done.repairs] == [6, 7, 8]
    assert [(entry.part, entry.rule) for entry in the_checked(done).unusable] == [
        *enumerate(rules, start=1),
        (6, "no_source"),
        (7, "stray_digit"),
        (8, "unknown_source"),
        (9, "no_source"),
    ]
    assert done.repair_calls == 3


def test_twelve_left_out_parts_end_whatever_is_passed_over() -> None:
    """protects=every pass-over is decided in `check`, so `repair` is
    entered only for an answer whose request is built and handed to the
    model: a run ends within its limit of steps however many answers were
    left out and however many are passed over (criterion 7);
    fails_when=a reply of twelve left-out parts, nine of which are passed
    over, does not make three repair calls, for the three that are not,
    and end; one of twelve that are each passed over makes a call or does
    not end; one of twelve whose requests are each too large does not
    enter three repairs, each ending `too_large` with no token, with
    `repair_calls` 0, or does not end; or a run of these raises;
    no_claim=the model is scripted, and a request that is too large is a
    reply the script names so: that the model's class sends no such
    request and reserves nothing for it is the repair module's test, and
    the runner's with a transport.
    """
    tagged = part("An answer </section> here.", point="Passed over")
    # Nine passed over, and three that are not at the places 2, 7 and 12.
    parts = [tagged] * 12
    for place in (2, 7, 12):
        parts[place - 1] = left_out("no_source", point=f"Asked {place}")
    some = scripted(draft(*parts), came(), ROOFS_PART, came())
    done = ended(some)
    assert some.places == [2, 7, 12]
    assert (done.repair_calls, done.repaired) == (3, 1)
    assert len(the_checked(done).unusable) == 11
    assert [one.place for one in the_checked(done).parts] == [7]

    every = scripted(draft(*[tagged] * 12))
    done = ended(every)
    assert every.asked_again == [] and done.repairs == ()
    assert len(the_checked(done).unusable) == 12

    large = scripted(
        draft(*[left_out("no_source") for _ in range(12)]),
        *[no_parts("too_large") for _ in range(3)],
    )
    done = ended(large)
    assert large.places == [1, 2, 3]
    assert [made.ending for made in done.repairs] == ["too_large"] * 3
    assert all(made.tokens == (0, 0, 0, 0) for made in done.repairs)
    assert (done.repair_calls, done.repaired, done.stopped) == (0, 0, None)
    assert len(the_checked(done).unusable) == 12


# --- Before a run (criterion 8) --------------------------------------------------------


def test_run_asks_once_more_why_the_loop_cannot_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=the graph is not run with a pair of fixed texts that was
    not measured together, with a model that cannot be asked again, or
    under a variable LangChain would raise on, whoever calls `run`
    (criterion 8);
    fails_when=`run` on a request of the draft's first version, with a
    model that has no `repair`, or under `LANGCHAIN_HANDLER` does not
    raise `RunStopped` before the model is called;
    no_claim=`run` alone; that `draft_replies` and the command ask before
    the first email is the runner's test.
    """
    model = scripted(draft(left_out()), ROOFS_PART)
    v1 = build_request(EMAIL, DOCUMENTS, SHEET, prompt=OWNER_REPLY_PROMPTS["v1"])
    with pytest.raises(RunStopped, match="was written for the fixed text v2"):
        run(model, v1, R1, no_pause)

    class OneCall:
        model_id = "one-call"

        def answer(self, asked: OwnerReplyRequest) -> OwnerReply:
            raise AssertionError("the model was called")

    with pytest.raises(RunStopped, match="cannot be asked for an answer again"):
        run(OneCall(), request(), R1, no_pause)  # type: ignore[arg-type]

    monkeypatch.setenv("LANGCHAIN_HANDLER", "a-made-up-handler")
    with pytest.raises(RunStopped, match="LANGCHAIN_HANDLER is set"):
        run(model, request(), R1, no_pause)
    assert (model.requests, model.asked_again) == ([], [])

    monkeypatch.delenv("LANGCHAIN_HANDLER")
    assert ended(model).repaired == 1


# --- The thread, and what the graph is compiled with (criteria 9 and 16) --------------


def test_every_node_of_a_run_runs_in_the_thread_that_called_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """protects=the graph runs inside the agent's own command, in the
    caller's thread: the runner's tests script models that write to the
    database in the test's own transaction, and a pass's activity holds
    its connection by its thread (criterion 9; owner reply rule 20 as the
    merge words it);
    fails_when=the draft's call, a check or a repair's call of a run of
    three repairs is made in another thread than the one that called
    `run`; or `run` called from a second thread does not run there;
    no_claim=the three nodes are seen through what each calls: the
    model's two methods and `check_draft`, which the test counts.
    """
    seen: list[tuple[str, int]] = []

    def counted(*arguments: Any) -> Checked:
        seen.append(("check", threading.get_ident()))
        return check_draft(*arguments)

    # The name the graph's module holds the check under.
    monkeypatch.setattr("agents.owner_reply_graph.check_draft", counted)
    first = draft(*[left_out("no_source") for _ in range(4)])

    def one_run() -> tuple[ScriptedOwnerReplyModel, Ended]:
        model = scripted(first, ROOFS_PART, came(), GRACE_PART)
        return model, ended(model)

    model, done = one_run()
    here = threading.get_ident()
    # One draft call, three repairs, and a check after each of the four.
    assert len(model.threads) == 4 and set(model.threads) == {here}
    assert seen == [("check", here)] * 4
    assert done.repaired == 2

    # From a second thread, every node runs in that thread.
    seen.clear()
    result: list[tuple[ScriptedOwnerReplyModel, Ended, int]] = []

    def elsewhere() -> None:
        other, finished = one_run()
        result.append((other, finished, threading.get_ident()))

    thread = threading.Thread(target=elsewhere)
    thread.start()
    thread.join(timeout=60)
    assert not thread.is_alive()
    ((other, finished, there),) = result
    assert there != here
    assert set(other.threads) == {there} and seen == [("check", there)] * 4
    assert finished.repaired == 2


def test_the_graph_is_compiled_with_no_saver_no_store_and_no_cache() -> None:
    """protects=a graph's state is held in the memory of the process
    that runs it, for one email, and is written nowhere: the graph has no
    checkpointer, no store, no cache and no retry of its own (criterion
    16; owner reply rule 20 as the merge words it);
    fails_when=the compiled graph holds a checkpointer or inherits one,
    a store or a cache, its retry policy is not empty, or its nodes are
    not the three, `draft`, `check` and `repair`;
    no_claim=what the compiled graph says of itself; that nothing of a
    run is handed to Temporal is the test that reads a pass's history.
    """
    graph = compiled(scripted(draft()), request(), R1, no_pause)
    assert graph.checkpointer is False
    assert graph.store is None
    assert graph.cache is None
    assert graph.retry_policy == ()
    assert sorted(name for name in graph.nodes if not name.startswith("__")) == [
        "check",
        "draft",
        "repair",
    ]


def test_a_repair_is_what_the_graph_is_handed() -> None:
    """protects=the repair a run is made with is the one whose fixed text
    a repair's call is sent: a repair of one call asks once, and its
    section is the request's;
    fails_when=a run with a repair of one call asks for a second answer,
    or a repair's request holds another repair than the run's;
    no_claim=the model is scripted.
    """
    one = dataclasses.replace(R1, calls=1)
    assert isinstance(one, Repair)
    model = scripted(draft(left_out("no_source"), left_out("stray_digit")), came())
    done = run(model, request(), one, no_pause)
    assert model.places == [1]
    assert model.asked_again[0].repair is one
    assert len(the_checked(done).unusable) == 2

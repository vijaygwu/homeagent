"""The steps of one draft of the Owner reply agent as a graph of
LangGraph's: draft, check, ask again, check again
(docs/specs/m4-2-3-owner-reply-repair.md, "The graph").

`run(model, request, repair, pause)` is the one entry point. It builds a
graph of three nodes, compiles it with no checkpointer, no store and no
cache, and invokes it once, for one email. The state holds the email's
request and the model's replies in this process's memory for that one
`invoke`, and is written nowhere. The graph runs inside the agent's own
command, in the thread that called `run`, and nothing of it is handed to
Temporal.

- `draft` makes the draft's call, by `ask_model` of the runner.
- `check` makes the draft that stands, the first reply's draft with each
  mended answer at the place of the answer it mends, has `check_draft`
  hold it, and names the next answer to ask again, or none. Every
  pass-over is decided there.
- `repair` asks once for that answer, by `ask_repair`, and holds a part
  that came by `broken_rule`.

So a run makes one draft call and enters at most three repairs, one at a
time, and every answer that reaches the `Checked` it ends with was passed
by `check_draft` on the draft that stands.

This is the one file of the repository outside a tests' folder that
imports `langgraph` or `langsmith`, and of `langsmith` it imports one name,
`tracing_context`, to switch LangChain's tracing off for the run. The
runner imports this module inside the one function that calls it, and only
where a run has a repair; the repair eval imports it too. It imports
nothing of Django's database, of Temporal or of the action layer.
"""

import os
from collections.abc import Callable
from typing import Any, TypedDict

from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langsmith import tracing_context

from agents.invoice import RunStopped
from agents.model import ModelError
from agents.owner_reply import Checked, ask_model, broken_rule, check_draft, check_reply
from agents.owner_reply_model import (
    DraftPart,
    OwnerReply,
    OwnerReplyDraft,
    OwnerReplyRequest,
)
from agents.owner_reply_repair import (
    LEFT,
    MENDED,
    NO_PART,
    NOT_USABLE,
    UNPARSED,
    Ended,
    OwnerRepairModel,
    Repair,
    RepairMade,
    RepairReply,
    RepairRequest,
    ask_repair,
    is_passed_over,
    request_holds_a_repair_tag,
    why_the_loop_cannot_run,
)
from agents.spend import SpendError

# The most steps one `invoke` may take. A run that enters k repairs ends
# where the limit is at least 2k + 3, so three repairs need 9, and no run
# enters more: a route that fails to end raises, and `run` hands that on as
# a stop of the run.
RECURSION_LIMIT = 16

DRAFT = "draft"
CHECK = "check"
REPAIR = "repair"

# The errors out of a repair's call that would stop the run. One of them is
# kept in the state, so that the email is recorded with the draft as it
# stood before the run stops; any other error leaves `run` as itself.
STOPS = (RunStopped, SpendError, ModelError)


class State(TypedDict, total=False):
    """What one run holds, in memory, for one email."""

    # Why the draft's call was left after its last attempt, or None.
    left: str | None
    # The first reply, as the model returned it.
    reply: OwnerReply | None
    # What `check` made of the draft that stands.
    checked: Checked | None
    # The answer `check` named to be asked again, or None.
    asked_again: RepairRequest | None
    # The places a repair was entered for, in order, one that stopped the
    # run among them.
    entered: tuple[int, ...]
    # The repairs that were entered and ended, in order.
    repairs: tuple[RepairMade, ...]
    # The mended parts, by the place of the part each one mends.
    mended: dict[int, DraftPart]
    # The error a repair's call stopped the run with, or None.
    stopped: BaseException | None


def standing_draft(reply: OwnerReply, mended: dict[int, DraftPart]) -> OwnerReplyDraft:
    """The draft that stands: the first reply's draft with, at the place
    of each answer a repair mended, the mended answer. With nothing mended
    it is the first reply's draft itself."""
    draft = reply.draft
    if draft is None:
        raise ValueError("a reply that is no draft has no draft that stands")
    if not mended:
        return draft
    parts = [mended.get(place, part) for place, part in enumerate(draft.parts, start=1)]
    return OwnerReplyDraft.model_construct(parts=parts, left_open=draft.left_open)


def made_of(
    asked: RepairReply | str, target: RepairRequest, request: OwnerReplyRequest
) -> RepairMade:
    """What came of one repair that was entered: how it ended, the parts
    its reply held and the tokens of its call. One part that came is held
    by `broken_rule`, against the email's own request, and is `mended`
    only where it breaks no rule."""
    if isinstance(asked, str):
        return RepairMade(target.place, target.rule, LEFT)
    if asked.parts is None:
        none: str = asked.no_parts or UNPARSED
        return RepairMade(target.place, target.rule, none, (), asked.tokens)
    parts = tuple(asked.parts)
    if not parts:
        ending = NO_PART
    elif len(parts) == 1 and broken_rule(parts[0], request) is None:
        ending = MENDED
    else:
        ending = NOT_USABLE
    return RepairMade(target.place, target.rule, ending, parts, asked.tokens)


def compiled(
    model: OwnerRepairModel,
    request: OwnerReplyRequest,
    repair: Repair,
    pause: Callable[[float], None],
) -> CompiledStateGraph[State, None, State, State]:
    """The graph of one email's draft, compiled with no checkpointer, no
    store and no cache: its state is held in memory for one `invoke`."""
    # Whether the email or a document that was sent holds a repair tag is
    # one answer for the whole run.
    no_answer_is_asked_again = request_holds_a_repair_tag(request)

    def draft(state: State) -> State:
        asked = ask_model(model, request, pause)
        if isinstance(asked, str):
            return {"left": asked}
        return {"left": None, "reply": asked}

    def check(state: State) -> State:
        reply = state.get("reply")
        if reply is None:
            raise ValueError("there is no reply to check")
        if reply.draft is None:
            # A reply that is no draft: nothing of it is asked again.
            return {"checked": check_reply(reply, request), "asked_again": None}
        standing = standing_draft(reply, state.get("mended", {}))
        checked = check_draft(standing, request)
        return {
            "checked": checked,
            "asked_again": _next(standing, checked, state),
        }

    def _next(
        standing: OwnerReplyDraft, checked: Checked, state: State
    ) -> RepairRequest | None:
        """The next answer to ask again: the first of the parts left out,
        in the order of the parts, that no repair was entered for and that
        is not passed over, while fewer repairs were entered than the
        repair allows and no repair has stopped the run."""
        entered = state.get("entered", ())
        if (
            no_answer_is_asked_again
            or state.get("stopped") is not None
            or len(entered) >= repair.calls
        ):
            return None
        for unusable in checked.unusable:
            if unusable.part in entered:
                continue
            part = standing.parts[unusable.part - 1]
            if is_passed_over(part):
                continue
            return RepairRequest(request, unusable.part, part, unusable.rule, repair)
        return None

    def ask_again(state: State) -> State:
        target = state.get("asked_again")
        if target is None:
            raise ValueError("no answer was named to be asked again")
        entered = (*state.get("entered", ()), target.place)
        try:
            asked = ask_repair(model, target, pause)
        except STOPS as exc:
            # The run stops, and the email in hand is recorded first:
            # nothing is kept of this repair but the error.
            return {"entered": entered, "stopped": exc, "asked_again": None}
        made = made_of(asked, target, request)
        mended = dict(state.get("mended", {}))
        if made.ending == MENDED:
            mended[target.place] = made.parts[0]
        return {
            "entered": entered,
            "repairs": (*state.get("repairs", ()), made),
            "mended": mended,
            "asked_again": None,
        }

    def after_draft(state: State) -> str:
        return END if state.get("left") is not None else CHECK

    def after_check(state: State) -> str:
        return REPAIR if state.get("asked_again") is not None else END

    graph = StateGraph(State)
    graph.add_node(DRAFT, draft)
    graph.add_node(CHECK, check)
    graph.add_node(REPAIR, ask_again)
    graph.add_edge(START, DRAFT)
    graph.add_conditional_edges(DRAFT, after_draft, {CHECK: CHECK, END: END})
    graph.add_conditional_edges(CHECK, after_check, {REPAIR: REPAIR, END: END})
    graph.add_edge(REPAIR, CHECK)
    return graph.compile(checkpointer=False)


def run(
    model: OwnerRepairModel,
    request: OwnerReplyRequest,
    repair: Repair,
    pause: Callable[[float], None],
) -> Ended:
    """Draft a reply to one email and ask again for the answers code left
    out, and say what the run ended with. It makes one draft call and
    enters at most `repair.calls` repairs, one at a time, in the thread
    that called it.

    Raises RunStopped where the loop cannot run, and where a route fails
    to end. An error out of the draft's call leaves here as itself, as it
    leaves `ask_model`: nothing was to be written. An error out of a
    repair's call that would stop the run is kept in what is returned, so
    that the runner records the email first. Should LangChain itself
    refuse to run, its error is not caught: it comes before any node, so
    no model was called for the email."""
    reason = why_the_loop_cannot_run(repair, request.prompt, model, os.environ)
    if reason is not None:
        raise RunStopped(reason)
    graph = compiled(model, request, repair, pause)
    try:
        # LangChain's tracing is off for the run, whatever the names that
        # switch it on hold: nothing of a run is sent to LangSmith.
        with tracing_context(enabled=False):
            ended: dict[str, Any] = graph.invoke(
                {}, config={"recursion_limit": RECURSION_LIMIT}
            )
    except GraphRecursionError:
        raise RunStopped(
            f"the steps of a draft did not end within {RECURSION_LIMIT}"
        ) from None
    left = ended.get("left")
    if left is not None:
        return Ended(left=left, reply=None, checked=None)
    return Ended(
        left=None,
        reply=ended.get("reply"),
        checked=ended.get("checked"),
        repairs=ended.get("repairs", ()),
        stopped=ended.get("stopped"),
    )

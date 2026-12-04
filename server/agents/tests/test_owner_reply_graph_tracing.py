"""Nothing of a run is sent to LangSmith
(docs/specs/m4-2-3-owner-reply-repair.md, "No tracing of LangChain's";
criterion 15).

LangGraph brings LangChain's tracing with it: where one of four names of
the environment switches it on, a run of a graph makes a tracer and a
client of LangSmith's, which would send the run's state, an email's text
and a model's reply among it, to a service that is not the model's
provider. `owner_reply_graph.run` invokes its graph inside
`tracing_context(enabled=False)`, which keeps a run from being traced
whatever the names hold; and the runner does not start while one of the
two names is set under which LangChain itself would raise.

This is the one test file that may import `langsmith` and `langchain_core`;
`test_owner_reply_graph_images.py` holds that no other does. Its tests put
back what they change, and clear the cache `langsmith` keeps of what it
read in the environment before and after.
"""

from collections.abc import Callable, Iterator
from typing import Any, TypedDict

import langsmith.run_trees
import langsmith.utils
import pytest
from langchain_core.tracers.langchain import LangChainTracer
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from actions.tests.world import World
from agents.invoice import RunStopped
from agents.owner_reply_graph import run
from agents.tests.owner_reply_repair_support import (
    R1,
    ROOFS_PART,
    draft,
    left_out,
    scripted,
)
from agents.tests.owner_reply_runner_support import (
    Post,
    ScriptedOwnerReplyModel,
    drafted,
    name_part,
    no_pause,
    nothing_of,
)
from agents.tests.owner_reply_support import request


def forget_what_was_read() -> None:
    """Clear the cache `langsmith` keeps of what it read in the
    environment: `get_env_var` remembers a name's value once it was
    asked."""
    clear: Callable[[], None] = langsmith.utils.get_env_var.cache_clear  # type: ignore[attr-defined]
    clear()


# The four names that switch LangChain's tracing on, the first three of
# which are tried here; the fourth, LANGCHAIN_TRACING, is one of the two
# under which LangChain raises, and the runner refuses to start.
SWITCHES = ("LANGSMITH_TRACING_V2", "LANGCHAIN_TRACING_V2", "LANGSMITH_TRACING")
EVERY_NAME = (*SWITCHES, "LANGCHAIN_TRACING", "LANGCHAIN_HANDLER")

# A key that is no key, and an address on this machine that nothing
# listens on: port 9 of the loopback address.
MADE_UP_KEY = "lsv2-made-up-and-never-a-real-key"
NOWHERE = "http://127.0.0.1:9"


class Counts:
    """How often a client of LangSmith's and a tracer of LangChain's were
    made."""

    def __init__(self) -> None:
        self.clients = 0
        self.tracers = 0


@pytest.fixture
def counts(monkeypatch: pytest.MonkeyPatch) -> Iterator[Counts]:
    """An environment with none of the five names, a made-up key and an
    endpoint nothing listens on; no client kept from an earlier run; in
    the place of LangSmith's client a class that counts its makings and
    raises; and a tracer whose making is counted. The cache of what
    `langsmith` read in the environment is cleared before and after."""
    counted = Counts()
    for name in EVERY_NAME:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LANGSMITH_API_KEY", MADE_UP_KEY)
    monkeypatch.setenv("LANGCHAIN_API_KEY", MADE_UP_KEY)
    monkeypatch.setenv("LANGSMITH_ENDPOINT", NOWHERE)
    monkeypatch.setenv("LANGCHAIN_ENDPOINT", NOWHERE)

    class NoClient:
        def __init__(self, *arguments: Any, **options: Any) -> None:
            counted.clients += 1
            raise RuntimeError("no client of LangSmith's is made in a test")

    monkeypatch.setattr(langsmith.run_trees, "_CLIENT", None)
    monkeypatch.setattr(langsmith.run_trees, "Client", NoClient)
    made = LangChainTracer.__init__

    def counting(self: LangChainTracer, *arguments: Any, **options: Any) -> None:
        counted.tracers += 1
        made(self, *arguments, **options)

    monkeypatch.setattr(LangChainTracer, "__init__", counting)
    forget_what_was_read()
    try:
        yield counted
    finally:
        forget_what_was_read()


class _Own(TypedDict, total=False):
    ran: bool


def a_graph_of_the_tests_own(ran: list[str]) -> Any:
    """A compiled graph of one node, which says that it ran."""

    def node(state: _Own) -> _Own:
        ran.append("ran")
        return {"ran": True}

    graph = StateGraph(_Own)
    graph.add_node("node", node)
    graph.add_edge(START, "node")
    graph.add_edge("node", END)
    return graph.compile(checkpointer=False)


@pytest.mark.parametrize("switch", SWITCHES)
def test_a_run_makes_no_tracer_and_no_client_whatever_switches_tracing_on(
    switch: str, counts: Counts, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=nothing of an email, of a reply or of an answer is sent
    to any service but the model's provider: a run of the graph is not
    traced, whichever name of the environment would switch LangChain's
    tracing on (criterion 15; owner reply rule 20 as the merge words it);
    fails_when=with `LANGSMITH_TRACING_V2`, `LANGCHAIN_TRACING_V2` or
    `LANGSMITH_TRACING` set to `true`, a run with a repair makes a tracer
    of LangChain's or a client of LangSmith's, or does not end with its
    repair mended; or the control, a compiled graph of the test's own
    invoked outside the context under the same variable, makes neither,
    which would mean that the counts cannot rise;
    no_claim=the client's class is replaced by one that raises, so
    nothing is sent either way: the test counts what is made, and does
    not listen on a port. The fourth name, `LANGCHAIN_TRACING`, is the
    next test's.
    """
    monkeypatch.setenv(switch, "true")
    forget_what_was_read()

    model = scripted(draft(left_out()), ROOFS_PART)
    done = run(model, request(), R1, no_pause)
    assert [made.ending for made in done.repairs] == ["mended"]
    assert done.checked is not None and done.checked.disposition == "drafted"
    assert (counts.tracers, counts.clients) == (0, 0)

    # The control: outside the context the same variable makes a tracer,
    # which asks for a client. The error of making it is LangChain's to
    # log, and the graph runs to its end all the same.
    ran: list[str] = []
    a_graph_of_the_tests_own(ran).invoke({})
    assert ran == ["ran"]
    assert counts.tracers >= 1 and counts.clients >= 1

    # Inside the context the same graph makes neither.
    before = (counts.tracers, counts.clients)
    with tracing_context(enabled=False):
        a_graph_of_the_tests_own(ran).invoke({})
    assert ran == ["ran", "ran"]
    assert (counts.tracers, counts.clients) == before


@pytest.mark.django_db
@pytest.mark.parametrize("variable", ["LANGCHAIN_TRACING", "LANGCHAIN_HANDLER"])
def test_no_run_is_made_under_the_two_names_langchain_raises_on(
    variable: str, world: World, counts: Counts, monkeypatch: pytest.MonkeyPatch
) -> None:
    """protects=the fourth name that switches tracing on, and the name of
    a handler, are read a second time by LangChain itself, which raises
    on its first step where either is set and the run is not traced: the
    runner refuses such a run before its first email, in its own words,
    so that no email is left half done (criterion 15);
    fails_when=with `LANGCHAIN_TRACING` set to `true`, or with
    `LANGCHAIN_HANDLER` set, `draft_replies` with a repair does not raise
    `RunStopped` before its first email, the model of the test was
    called, or a row was written; or a compiled graph of the test's own,
    invoked inside the context with the variable set, does not raise
    `RuntimeError` before its node runs, which is what the library does
    at the pinned version and what the refusal rests on;
    no_claim=the second half pins the library: where a later version no
    longer raises, this test fails and the refusal is read again. No
    tracer and no client is made either way, which the fixture counts.
    """
    post = Post(world, repair=R1)
    email_id = post.email()
    monkeypatch.setenv(variable, "true")
    forget_what_was_read()

    model = ScriptedOwnerReplyModel(drafted(name_part()))
    with pytest.raises(RunStopped, match=f"{variable} is set in the environment"):
        post.run(model, email_id)
    assert (model.requests, model.asked_again) == ([], [])
    assert nothing_of(email_id)

    # What the library does: inside the context, with the variable set,
    # `invoke` raises before any node runs.
    ran: list[str] = []
    refused = pytest.raises(RuntimeError, match="LangChainTracerV1 is no longer")
    with refused, tracing_context(enabled=False):
        a_graph_of_the_tests_own(ran).invoke({})
    assert ran == []
    assert (counts.tracers, counts.clients) == (0, 0)

    # With the variable gone the run is made.
    monkeypatch.delenv(variable)
    forget_what_was_read()
    (done,) = post.run(model, email_id)
    assert done.state == "recorded" and len(model.requests) == 1

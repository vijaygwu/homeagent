"""The graph of a draft's steps inside a pass's activity
(docs/specs/m4-2-3-owner-reply-repair.md, "Temporal"; criterion 14).

Nothing of the worker changed with the repair loop: a pass's step calls
the agent's own command as it did, and the graph runs inside that call, in
the activity's thread. The one thing that is new there is that a graph of
LangGraph's runs to its end in such a thread, and this file's one test
shows it: a worker of the test's own runs one pass on a Temporal server of
the file's own, and the call that stands in the command's place runs
`owner_reply_graph.run` on a request built in memory.

The test also searches the pass's history for five made-up words the run
held. It is no proof of what Temporal is handed, which this piece does not
touch and the worker's own tests hold: it would fail where the graph's
state, which holds an email's text and a model's replies, came to be
written into a history, as a node run as an activity would write it.

No test here asks for a database. The server is started once for this
file, from the image's own binary, and the worker the test starts is told
to stop and waited for before the event loop is closed (worker rule 12).
"""

import asyncio
import dataclasses
import json
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from temporalio.client import Client

from agents.owner_reply import build_request
from agents.owner_reply_graph import run
from agents.owner_reply_repair import Ended
from agents.tests.follow_support import texts_of
from agents.tests.owner_reply_repair_support import R1, draft, scripted
from agents.tests.owner_reply_runner_support import (
    ScriptedOwnerReplyModel,
    no_pause,
)
from agents.tests.owner_reply_support import (
    DOCUMENTS,
    EMAIL,
    ROOFS_FIRST,
    SHEET,
    figure,
    part,
    quoted,
    section,
)
from agents.tests.work_support import LIMIT, a_server
from agents.work import Work
from agents.work_temporal import Carrier

# Five made-up words, one for each thing a run holds that Temporal is
# never handed. What of a history changes from one run to the next is a
# time, a number or an id: a time is digits with `T`, `Z`, hyphens, colons
# and a point between them, a number is digits, and an id is hexadecimal
# digits and hyphens. Each word below holds two letters after `f` side by
# side, `qu`, `br`, `mb`, `pl` and `nd`, so none can stand in a time, a
# number or an id by chance (worker rule 7).
EMAIL_WORD = "quillwort"
FIRST_REPLY_WORD = "zebrawood"
LEFT_OUT_WORD = "wombatish"
REPAIR_WORD = "plumeriad"
FIGURE_WORD = "jacarandic"
WORDS = (EMAIL_WORD, FIRST_REPLY_WORD, LEFT_OUT_WORD, REPAIR_WORD, FIGURE_WORD)

# The request of the run: the made-up association's documents, an email
# whose text holds the first word, and a sheet whose first figure's value
# is the fifth.
ASKED = build_request(
    dataclasses.replace(EMAIL, body=f"Who repairs my {EMAIL_WORD} roof?\n\nA resident"),
    DOCUMENTS,
    (dataclasses.replace(SHEET[0], value=FIGURE_WORD), *SHEET[1:]),
    purpose={"email": "an-email"},
)
# The first reply: a part that passes, whose point holds the second word
# and whose answer states the figure, and a part that is left out, with no
# source, whose answer holds the third.
STATED = part(
    f"Amount owed: {FIGURE_WORD}.", figure("owed"), point=f"A {FIRST_REPLY_WORD} matter"
)
LEFT_OUT = part(f"A {LEFT_OUT_WORD} line with no source.", point="The roof")
# The repair's answer, which passes the checks: the roof's sentence,
# quoted and cited, after words that hold the fourth word.
MENDED = part(
    f"A {REPAIR_WORD} note: {quoted(ROOFS_FIRST)}", section(), point="The roof"
)


@pytest.fixture(scope="module")
def server() -> Iterator[str]:
    """A Temporal server for this file's test, started once from the
    image's own binary, with no download: its address."""
    yield from a_server()


def test_the_graph_runs_to_its_end_inside_a_passes_activity(server: str) -> None:
    """protects=the steps of a run are a graph that runs inside the
    agent's command, which a pass's step calls: the graph runs to its end
    in the activity's thread, and nothing of it is handed to Temporal
    (criterion 14; worker rule 7 and owner reply rule 20 as the merge
    words it);
    fails_when=a pass whose one step's call runs `owner_reply_graph.run`,
    with a model whose email, first reply, left-out answer, repair's
    answer and figure each hold a made-up word, does not end `returned`;
    the graph raises in the activity's thread, or does not end with its
    one repair mended; the worker's output does not hold the line the
    call wrote of how the graph ended; or the pass's history, searched as
    text, as bytes and as the texts its payloads decode to, holds one of
    the five words;
    no_claim=the call stands in the command's place, as in the worker's
    own test of a history: no command of the product is run and no
    database is reached. It is no proof of what Temporal is handed, which
    this piece does not touch: the worker's tests hold a history to names,
    codes and one number whatever a command does.
    """
    ran: list[tuple[ScriptedOwnerReplyModel, Ended]] = []

    def a_command(command: str, **options: Any) -> None:
        """In the place of `call_command`: one run of the graph, and one
        line of how it ended."""
        model = scripted(draft(STATED, LEFT_OUT), MENDED)
        done = run(model, ASKED, R1, no_pause)
        ran.append((model, done))
        options["stdout"].write(
            f"the graph ended: {done.repaired} of {done.repair_calls} mended\n"
        )

    async def scene() -> None:
        lines: list[str] = []
        stop = asyncio.Event()
        work = Work(
            uuid4(),
            ("invoice",),
            stand_in=True,
            write=lines.append,
            call=a_command,
            close_connections=lambda: None,
        )
        carrier = Carrier(work, server, None, stop)
        running = asyncio.ensure_future(carrier.run())
        try:
            await asyncio.wait({running}, timeout=LIMIT)
            assert running.done(), "the pass did not end within its limit"
            # What the worker raised, where it raised: a pass whose step
            # met trouble ends with an error.
            running.result()

            # The graph ran once, to its end, with its one repair mended.
            ((model, done),) = ran
            assert (len(model.requests), model.places) == (1, [2])
            assert [made.ending for made in done.repairs] == ["mended"]
            assert done.checked is not None and done.stopped is None
            assert [one.place for one in done.checked.parts] == [1, 2]
            # The five words were in the run: the email, the first reply,
            # the left-out answer, the repair's answer and the figure.
            assert EMAIL_WORD in model.requests[0].email.body
            assert FIGURE_WORD in str(model.requests[0].figures)
            assert FIRST_REPLY_WORD in done.checked.parts[0].point
            assert LEFT_OUT_WORD in model.asked_again[0].part.answer
            assert REPAIR_WORD in done.checked.parts[1].answer

            # The worker's output holds the call's line, and the pass
            # ended `returned`.
            assert lines == [
                "work: invoice: the graph ended: 1 of 1 mended",
                "work: stopped after 1 passes",
            ]
            client = await Client.connect(server)
            history = await client.get_workflow_handle(carrier.once_id).fetch_history()
            text = history.to_json()
            as_json = json.loads(text)
            raw = b"".join(event.SerializeToString() for event in history.events)
            texts = texts_of(as_json)
            for word in WORDS:
                assert word not in text, word
                assert word.encode() not in raw, word
                assert not any(word in one for one in texts), word
            # The search does see what the history holds: the agent's name
            # and the code its step ended with.
            assert any("invoice" in one for one in texts)
            assert any("returned" in one for one in texts)
            assert "mended" not in text
        finally:
            # The worker is told to stop and waited for before the loop is
            # closed, however the test ended.
            stop.set()
            if not running.done():
                await asyncio.wait({running}, timeout=LIMIT)
            if not running.done():
                running.cancel()
            elif not running.cancelled():
                running.exception()

    asyncio.run(scene())

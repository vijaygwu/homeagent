# 0054: Choices made while building the tracing of the evals' `dev` runs

Date: 2026-11-28
Decided by: the implementing agent, inside the room `docs/specs/t1-model-call-traces.md` leaves. Nothing here was put to the founder item by item. Items 1, 2, 9 and 10 are the ones to look at first: what two fields of an event hold, a step added to the making of a refusal's text, and how the code swallows an error where the spec says it is swallowed.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. The piece is built to the spec as it stood on `main` at `2a9592b`. No item changes what an acceptance criterion requires. No model was called and nothing was sent to Braintrust.

### The event

1. **`metadata.attempt` is the spend ledger's attempt id.** The table lists `attempt` among the metadata and says no more. It is the same value as the event's three ids: the ids say which row and which trace, and the field says, in words a reader of the metadata understands, which line of `var/model-spend.jsonl` the call is. `_parse` does not know which attempt of a runner a call is, so the word cannot mean that.
2. **`error` is one string.** For a call that raised it is the error's class name, and after it a colon, a space and the error's `reason` where the error is a `ModelError` or a `SpendError`: `ModelRetryable: the API answered 429 (rate limit)`. For any other error it is the class name alone, as for a call interrupted from the keyboard: `KeyboardInterrupt`. An object with two keys would have said the same; a string is what a person reads in a list.
3. **The tokens of an event are the ones the hooks read from the reply**, which are the ones the ledger's `settled` line holds. A call that raised after its reply was settled, a reply billed above its reservation, keeps its tokens. A call with no reply has zeros.
4. **`created` is written with six microsecond digits and `+00:00`**, as the project writes a timestamp in JSON (`docs/specs/m0-foundations.md`).
5. **A request's body is JSON in ASCII.** A character outside ASCII is written as an escape, so the bytes of a body are counted as the length of its text, and no text can fail to encode.
6. **The parsed output is turned into JSON when the call is noted**, inside the guard, and not when the run is sent. An output that could not be written as JSON would be a call that could not be noted, counted by `missed`, and not a send that failed.

### The lines

7. **The two calls are named `the project call` and `the insert call`.** A run of several inserts names no insert by number: the count before the reason says how many calls were sent, which says how far the send got.
8. **No colon follows a status when nothing of the body is left to print**: for 401 and 403, by the spec, and for a refusal whose body is empty or holds nothing printable. The line then ends with the call's name.
9. **The key is taken out of a refusal's text twice.** The spec's order stands: the key out of the whole body, then only printable characters, then the first 200. Between the second step and the third the key is taken out once more. A body that held the key with a control character inside it would otherwise show the whole key once that character is dropped. A test holds it.
10. **A run in which a tracer was on and no call was reserved prints `tracing: 0 calls sent to Braintrust`.** The spec gives that line for a run where calls could not be noted. With none of those either, the line is the same without its ending: a run that was refused before its first call still says that tracing was on.
11. **The lines have no singular**: `1 calls sent`, `1 calls could not be noted`, as the spec writes them and as the lender's report writes `1 questionnaires`.
12. **The limit in `not sent within <the limit> seconds` is written as short as it can be**: `30`, and `0.2` in the test.
13. **Any name that is not `dev` is told that it is never traced**, when a run on `dev` would have been traced: a measured set, and a name that is no set's. An eval refuses a name that is no set's before it asks for a tracer, so only a test meets the second.
14. **A thread that cannot be started is said as `the project call failed (RuntimeError)`**, and an error while the events are being written out, after the project call, as `the insert call failed (<class>)`. Neither is expected. Both stay within the four reasons the spec lists.

### The code

15. **Where the spec says an error is swallowed, the code swallows every `Exception` and no `BaseException`.** A Ctrl-C that arrives while a call is being noted, or while `close` waits, is the person's and goes on. A call interrupted from the keyboard is itself noted, with its class name, before the interrupt goes on.
16. **The three guards are written without an `except Exception`.** The project's ruff rules include `BLE001`, which refuses a handler that catches every exception and neither raises nor logs it, and the brief allows no rule to be disabled and no pragma. Logging is no way out: a traceback on standard error is a second line, and a message of the HTTP client can hold a header's value. So the noting in `_parse` and the printing of a line are inside `contextlib.suppress(Exception)`, and the sending thread's work is inside `_Swallowed` of `agents/tracing.py`, which is that with the error's class name kept. What they swallow is what the spec says is swallowed. The founder may prefer three handlers with a pragma each; the behaviour would be the same.
17. **`missed` is guarded as well.** A tracer whose `record` raises and whose `missed` raises too still does not break a call.
18. **A `BraintrustTracer` that may not be built raises `RuntimeError`**, as `agent_files()` does under testing. Only a test that sets `settings.TESTING` to false can meet it.
19. **`traced`, the function `_parse` is handed, is a required keyword.** Every caller hands one, and mypy holds a new caller to it. With no tracer it is never called, and `_parse` reads no clock.
20. **Each agent's name in a trace is a constant of its model's module**, `AGENT_NAME`, beside `SENDER`.

### The tests

21. **The test that reads the source holds more than the spec asks.** Besides the three names, no Python file outside the tests but the tracing module, the three models' modules and the three eval modules may hold the word `tracer` at all. A product command that handed its builder a tracer under any name would be caught.
22. **The limit handed in for the test of several inserts is some two thousand bytes**, not a few hundred. One event of the table's fields is some nine hundred bytes, so a limit of a few hundred would send every event by itself, and the test would never see two events share a request.
23. **The evals' tests of this piece use the three evals' own fixtures**, by importing the helpers of `test_eval.py`, `test_lender_eval.py` and `test_report_eval.py`. Each measured set is run after a run of `dev`, in the order the sets open in, and each fails its bar, which is what lets the next one open.
24. **No header was found that the `anthropic` SDK varies by itself.** T1-3 asks for such a header to be named and left out. Two untraced requests of one model were equal in every header, so the test names an empty set and fails with the header's name if the SDK starts to vary one.
25. **Compose's files are read as text.** The image holds no YAML reader and none is added. The test splits `docker-compose.yml` into its services by their indentation.
26. **The last step of `tracer_for_eval` is seen with a stand-in for the class.** A tracer that could send is never built in a test, by the spec. That the step builds a tracer for the project the setting names, with nothing else handed to it, is shown by putting a recording stand-in in the class's place; that it is refused in a test is shown with the class itself.

## Alternatives considered

- **`error` as an object** with `class` and `reason`. Easier to filter by, harder to read (item 2).
- **Saying nothing when no call was kept and none was missed.** A run refused before its first call would then look like a run with tracing off (item 10).
- **Leaving the second removal of the key out.** The spec's three steps to the letter. A line could then hold the key (item 9).
- **`except Exception` with a pragma.** The plainest code, and against the brief (item 16).
- **A narrower catch in the sending thread**, the HTTP client's errors and a few others. Anything else would then reach Python's own hook for a thread's error, which prints a traceback with the error's message (item 16).

## Reasoning

The choices keep the piece's promises where the spec's words leave a gap: a line never holds the key, a failure is said once and in one of the forms the spec lists, and nothing of the tracing reaches a call or a run. Where the words of a line or the shape of a field were open, the plainest form a person reads was taken.

## Consequences

- **A reader of Braintrust joins a row to the ledger by its id or by `metadata.attempt`**, and joins the calls of a case or a run by `metadata.purpose`.
- **The shape of `error` and of the metadata is first seen in Braintrust at the live run.** If it reads badly there, it is corrected by a change of its own with its test, as the spec says.
- **A `dev` run that makes no call still prints one line** when a key and a project are set.

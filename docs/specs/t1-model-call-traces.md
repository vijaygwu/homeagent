# Tracing piece 1: the evals' `dev` runs, traced in Braintrust

Each model call of a live run of an eval on `dev` can be written as one event to Braintrust (braintrust.dev), a hosted service for reading LLM calls. It is off unless a Braintrust key is in the checkout's `.env`, never on a host, never in a test, and never on for any set but `dev`. The piece adds one module and a few lines around the one place where the model is called. It adds no dependency, screen, migration or command, and changes nothing that is sent to a model.

Shared conventions: `docs/specs/m1-ledger.md`, `docs/specs/m0-foundations.md` and `docs/specs/m4-1-invoice-agent.md`. Branch: `t1-model-call-traces`, cut from the commit of `main` that holds this spec, decision log `0052` and the lender agent's second piece (`docs/specs/m4-6-2-lender-second-reply.md`), after that piece's measurement on `holdout-a` is made. The founder's session makes the worktree and its `.env`, with a Compose project and ports of its own and no key. Do not change them, and run no Compose command against another project but the worktree's own `-prod` project. Three sibling pieces are built at the same time (`c1`, `g1`, the close desk). This piece meets none of them in any file.

## Context

The founder chose tracing added by hand over Braintrust's setup wizard (`docs/decision-logs/0052-model-calls-traced-by-hand.md`). A first design used Braintrust's Python package. A review read the package: it registers a pytest plugin, its uploads run on threads that can hold a process at exit, and its `flush()` does not say when a send failed. So this piece uses no package and sends to Braintrust's HTTP API itself. It also traces less than first planned: `dev` runs of the three evals, and no product command.

Eight promises stand. Tracing is off unless a key is set, and with none every model call is byte for byte today's. The key is never printed, stored in the repository or in a test's output. It is never on a host and never in a test. The request is not changed, nor the fixed texts, the schemas, the recorded hashes, the guard or its ledger. A trace never breaks or slows a model call, and a failure is said once. Held-out sets do not leave the laptop: only a set named `dev` is traced. There is one event for each model call. And one paid run shows it working, made by the founder's session and by no build.

## Current State

Read on `main` at `beb450b`. Where the code differs, the code wins and the builder reports it. The lender's second piece will have moved the lines of `lender_eval.py`.

- **One place calls the model.** All three agents call through `AnthropicStructuredModel._parse` (`server/agents/model.py:626-708`): one call of `messages.parse` (`:644-651`), which returns the output or why there is none, and four token counts (`:564-575`). The guard's hooks reserve before a request and settle or fail after it (`:443-521`). After a call `hooks.exchange` holds the ledger's attempt id, the stop reason and the counts (`:381-394`). It is `None` when nothing was reserved: the guard refused, or the request was too large to send (`:446`, `:464-466`). No error raised there carries the SDK's message (`:582-584`).
- **Three models and builders.** `_parse` is called by `answer` of the invoice model (`model.py:744-770`) and of the lender model (`questionnaire_model.py:610-632`) and by `write` of the report model (`report_model.py:586-608`). They are built by `build_model` (`model.py:894-902`), `build_questionnaire_model` (`questionnaire_model.py:698-710`) and `build_report_model` (`report_model.py:674-684`).
- **The evals.** Each `run_eval` is given `set_name`, takes the guard's lock, finds the ledger ready and then builds its model (`evalrun.py:497-501`, `lender_eval.py:695-699`, `report_eval.py:627-631`), and lets go of the lock in a `finally` (`:614`, `:862`, `:788`). A call's purpose is the run and the case (`evalrun.py:583-586`). Every attempt of a runner goes through `_parse`. Each golden file has `dev` and three measured sets (`world/mail.py:42-44`, `world/questions.py:61-64`, `world/reports.py:70-72`).
- **Where an eval runs.** The three `make eval-…-agent` targets run in the service `server` (`Makefile:75`, `:84`, `:105`), which is handed the model key (`docker-compose.yml:37`). `make test` runs in `tools`.
- **The settings.** `TESTING` is `HA_TESTING == "1"` (`server/homeagent/settings.py:24`). Under `HA_HTTPS=1` they refuse a model key, by name and without repeating it (`:70-88`).
- **An HTTP client is at hand.** `agents/model.py:41` imports `httpx2`, which the lock holds at 2.16.2 as a dependency of `anthropic` (`server/uv.lock:21`, `:345-346`). The tests' `CannedTransport` stands in for a server and keeps every request (`server/agents/tests/support.py:301-325`).

## Proposed Change

A new module, `server/agents/tracing.py`, holds all of it. A traced run **keeps** each call in memory while it works and **sends** them once, when its work is done. Until then no connection is opened. A tracer has three methods: `record` keeps a call, `missed` counts a call that could not be noted, and `close` sends what was kept.

### Where a call is noted

- `_parse` keeps today's body, under another name and unchanged, and calls it. With no tracer it does nothing else. With one, it notes the call when it was reserved, which is when `hooks.exchange` is not `None`, and then returns or raises as the body did. So there is one event for each `reserved` line of the ledger, and none for a call the guard refused or a request too large to send.
- **The two times.** The start is the wall clock's, `time.time()`, read before the call. The length is the monotonic clock's. The end is the start plus the length.
- **Noting never raises into a call.** What `_parse` does for the tracer after the call, building what is kept and handing it over, is inside one guard. Whatever it raises is swallowed, and `_parse` calls `missed`, which counts one call that could not be noted.
- `AnthropicStructuredModel.__init__`, the three models and the three builders take one more keyword, `tracer`, `None` by default. The product commands pass none.
- Each of the three methods hands `_parse` a function of no argument that gives the agent's name (`invoice-agent`, `lender-agent`, `report-agent`), the fixed text's version and its hash, as the agent's record holds it. `_parse` calls it only when it notes a call. For the invoice agent the hash is `instructions_sha256`, which moves from `evalrun.py` to `model.py` unchanged.

What is kept for a call is what the table of "The event" needs, as plain values copied when the call ends: nothing of the SDK's objects, and nothing that changes later.

### Which run is traced

`tracer_for_eval(set_name: str) -> Tracer | None` decides, and a model gets a tracer by no other path. Each `run_eval` calls it once, for a real model only, after the guard's lock is held and the ledger is ready and directly before it builds its model. It closes the tracer in its `finally`, after the lock is let go.

1. Its first test is the set's name. A set that is not `dev` gives `None`, and nothing after that test can change it. The test names the one traced set, so a set added later is not traced.
2. Under `HA_TESTING`, as the settings read it, it gives `testing_tracer`, a variable of the module that a test may set, as `model.testing_transport` is (`model.py:886`).
3. Otherwise, with `BRAINTRUST_API_KEY` unset or empty, it gives `None`.
4. Otherwise, with no project named, it gives `None` and says so.
5. Otherwise it gives a `BraintrustTracer` for the project.

For a measured set it says that the run is never traced, when steps 2 to 5 would have given a tracer.

### The event

One event for each kept call, each a trace of its own:

| Field | Value |
|---|---|
| `id`, `span_id`, `root_span_id` | the ledger's attempt id, in all three |
| `created` | the call's start, in UTC, as ISO 8601 |
| `span_attributes` | `name`: the agent's name; `type`: `llm` |
| `input` | a list of messages: one of role `system` for each system text, in order, then one of role `user`, with the texts as they were handed to the SDK |
| `output` | the parsed output as JSON, or null |
| `error` | when the call raised: the error's class name, with its `reason` when it is a `ModelError` or a `SpendError`. Left out otherwise |
| `metadata` | `model`, `agent`, `prompt_version`, `fixed_text_sha256`, `max_tokens`, `effort`, `purpose`, `attempt`, `stop_reason`, `no_output` |
| `metrics` | `start` and `end`, in seconds since the epoch; `prompt_tokens`: the input, cache-read and cache-write tokens together; `completion_tokens`; `tokens`: both; `prompt_cached_tokens`; `prompt_cache_creation_tokens` |

Nothing else is sent: no `context`, no tags, no cost. Everything in an event is made-up data (design rule 4). The tracer reads two variables of the environment and puts neither into an event.

### Sending

`BraintrustTracer.close` starts one daemon thread and waits for it at most `SEND_SECONDS`, 30 seconds. That is the piece's one time limit: it is also the socket time limit of every request, and a test hands in a shorter one. The thread is a daemon, so nothing of this piece can hold the process at exit. Once `close` has given up, the thread starts no further request. The request in flight may still land, so the line's count of what was sent can be lower than what Braintrust holds. With no call kept, `close` sends nothing. A second `close` does nothing, and `close` never raises.

The thread sends with `httpx2`. Its client is built for this alone: to `https://api.braintrust.dev`, with the key in the header `Authorization: Bearer`, with `trust_env=False` so that no variable shapes it, and following no redirect, so that the key goes to no other address. The key is read from the environment when the thread starts and kept nowhere else.

1. `POST /v1/project` with `{"name": <the project>}`. The reply must be 200 with an `id` that holds letters, digits and hyphens alone. Any other `id` is a reply that is not the one expected: it goes into no path, and nothing more is sent.
2. `POST /v1/project_logs/<id>/insert` with `{"events": [...]}`, in the order of the calls. A request holds the events that fit in 4,000,000 bytes of body, and at least one. The reply must be 200 with as many `row_ids` as events.

Each request is made once, and the first that fails ends the send.

With `HA_TESTING=1` in the process's environment a `BraintrustTracer` is built only with a transport handed to it. It reads the variable itself and not the setting, so that no test, whatever it sets, can build a tracer that could send.

Every line begins `tracing:` and goes to standard error. A run prints at most one:

- `tracing: a run on <set> is never traced`;
- `tracing: BRAINTRUST_API_KEY is set and HA_BRAINTRUST_PROJECT is not; this run is not traced`;
- `tracing: N calls sent to Braintrust`;
- `tracing: K of N calls sent to Braintrust; <why>`. The reason is one of: `it answered <status> to <the call>`, with `: <text>` after it unless the status is 401 or 403; `its reply to <the call> was not the one expected`; `<the call> failed (<class>)`, with the exception's class name and never its message; `not sent within <the limit> seconds`.

For a reply of 401 or 403 the line gives the status alone and nothing of the body. For any other refusal the text is made in this order: the key's value is taken out of the whole body, then only printable characters are kept, then the first 200 are taken. A line never holds the key, or a part of it.

Each of the last two lines ends with `; M calls could not be noted` when M is above zero. So a run in which no call was kept and M could not be noted prints `tracing: 0 calls sent to Braintrust; M calls could not be noted`: a total failure of noting is not silent.

### The variables and the settings

- `BRAINTRUST_API_KEY` and `HA_BRAINTRUST_PROJECT`, the name of the founder's project, join `.env.example`, both empty, under a comment that says what a key switches on and that only `dev` is traced. No id of a project or an organization is in the repository, and there is no default name.
- `docker-compose.yml` hands both to `server`, written as the model key is, and to no other service: the eval targets run there, and `tools`, where the tests run, never sees them.
- `settings.py` reads `BRAINTRUST_PROJECT` from `HA_BRAINTRUST_PROJECT`, and `_refuse_on_a_host` refuses a `BRAINTRUST_API_KEY` that is set and not empty, in the model key's words.
- `scripts/check_prod.sh` is not changed. Two tests hold what its lines would: the refusal, beside the model key's test, and that `docker-compose.prod.yml` names no Braintrust variable. The model key's refusal has no line in the script either, and the script is the close desk's meeting place. `make check-prod` is run once, as it stands, because `settings.py` changes.

### Braintrust's HTTP API, as read

Read on 2026-11-28 in Braintrust's OpenAPI document, `docs.braintrust.dev/openapi.yaml`, in the review's whole copy and through a tool that returns extracts of the page, which agreed; and in five pages of its documentation.

- **Address and key.** `servers` names `https://api.braintrust.dev`. The key is sent "as a header `Authorization: Bearer [api_key]`".
- **`POST /v1/project`.** The one required field is `name`. "If there is an existing project with the same name as the one specified in the request, will return the existing project unmodified". 200 returns the project, with its `id`.
- **`POST /v1/project_logs/{project_id}/insert`.** The body is `{"events": [...]}`. 200 returns `row_ids`, "aligning one-to-one with the rows provided as input".
- **An event.** No field is required. `input`, `output` and `error` are any JSON. `metadata` is an object and names `model`. `metrics` names `start` and `end`, each "A unix timestamp", and the integers `prompt_tokens`, `completion_tokens` and `tokens`; any other metric is a number. `span_attributes` has `name` and `type`, and `llm` is a type. Braintrust makes an `id` when none is given, and a row with an existing row's id replaces it. `created` is a date and time. `span_id` is "the row's place in the trace" and `root_span_id` "a unique identifier for the whole trace".
- **Refusals**, for both calls: 400, "The request was unacceptable"; 401, "No valid API key provided"; 403; 429, with a `Retry-After` header; 500. A body is plain text or JSON of no stated shape.
- **The pages.** `instrument/advanced-tracing`: an LLM span's `input` is the provider's messages; its token metrics are the five of the table, with cached tokens inside `prompt_tokens`; its example span has times in seconds and one parent, which is its `root_span_id`; Braintrust adds the id of the key that wrote a row and estimates a cost from `metadata.model`. `observe/filter`: `root_span_id` identifies a trace, and some ways in set `span_id` to `id`. `instrument`: data is durable once the API has answered with success. `plans-and-limits`: a span may be 20 MB. `integrations/ai-providers/anthropic`: the EU's address is `https://api-eu.braintrust.dev`.
- **The client.** Read by the second review in the locked wheel of `httpx2` 2.16.2: its client takes `timeout`, `transport` and `trust_env`, follows no redirect unless asked, and neither it nor `httpcore2` starts a thread or registers an exit hook.

Not confirmed. The build sends nothing, so these are first tried by the live run:

1. Any limit on a request's size or rows. The documentation gives none for this call. The package's default is 6 MiB (`logger.py:141` in the review's copy of its 0.50.0 wheel), and this piece stays under it.
2. That a row whose three ids are equal is shown as a trace of one span.
3. How the page shows several `system` messages, an `output` that is an object, and a `created` in the past.
4. The shape of a refusal's body.
5. That the founder's organization is served by `api.braintrust.dev`.

### The live run

Made by the founder's session, with the founder's word at that time, after the build is done and checked: this session's permission check refuses a paid command made by a build. It is one run of the board report agent's `dev` set, `make eval-report-agent SET=dev MAX_USD=2`, in the checkout that holds the model key, on a commit that holds this piece, with the two variables in its `.env`. That set has 12 pairs, its run of 2026-11-28 took 45 seconds, and its dearest pair cost 0.021768 dollars, so the run costs about 0.25 dollars.

The run needs that eval's books. `make prepare-report-eval` makes them and discards that checkout's development database. The founder's session chooses the moment, after the lender's measurement is closed.

What the founder's session looks for. The run prints what a run of `dev` prints, and then `tracing: N calls sent to Braintrust`, where N is the number of `reserved` lines the run added to the ledger. The project holds N new rows, in the order of the calls. One row, opened, shows the system text and the user text, the reply, the model, the tokens of its `settled` line, a length that is the call's own and the metadata of the table, and holds no key and no host name. The `bytes` of each case's `reserved` line equal those of run `20261128T191754617096Z`, made without tracing with the same model and fixed text.

If the rows are refused, the line gives the status and, unless it was the key that was refused, the start of Braintrust's reply. The run stands as a run of `dev`, and nothing is sent again. The event is corrected by a change of its own with its test, and a second paid run is made only with the founder's word. The same holds if the rows are taken and shown badly.

## Acceptance Criteria

Each is a test that runs in `make check`, unless it says "by command" or "live". The stand-in tracer keeps what it is handed and counts its closings. `CannedTransport` stands in for Braintrust.

- **T1-1. Off.** With `settings.TESTING` set false and a project named: a key unset, and empty, each give `None` from `tracer_for_eval("dev")` and print nothing; a key with no project gives `None` and the one line; a key and a project reach step 5, where the building is refused, because the test process's own environment holds `HA_TESTING`. With the setting as the tests have it and both variables set, it gives `None`, or the stand-in when one is handed in. A `BraintrustTracer` with no transport handed to it cannot be built in a test, whatever the setting is set to.
- **T1-2. Only `dev`.** For each of the three evals, on its fixture with a scripted transport and the stand-in handed in: a run on each measured set leaves the stand-in with no call and never closed, and prints the line for a measured set; a run on `dev` leaves it with one call for each request the transport got, closed once. `tracer_for_eval` gives `None` for every other name of the three `SET_NAMES`, and for a name that is no set's. A test reads the Python files under `server/` outside the `tests/` folders: `tracer_for_eval` is called once in each eval module and nowhere else, and `BraintrustTracer` and `testing_tracer` are named in `agents/tracing.py` alone.
- **T1-3. The request is not changed.** For each of the three models, on `CannedTransport` with a fixed clock, the same request is answered twice with no tracer and once with the stand-in. The two untraced requests are compared first: a header the `anthropic` SDK varies by itself is named in the test and left out of what follows. Then what the transport got with the stand-in equals the untraced byte for byte, method, address, headers and body; the replies are equal; and the ledgers are equal but for the attempt's id. For each eval, a run of `dev` with the stand-in sends the bodies a run without it sends. The report agent's `v1` hashes to `203aeb5e53dd2d31ad63f749dde8877a20936c977a1a34b469abda52083a7f7d`, as its record holds; tests that exist pin the other two.
- **T1-4. One event for each call that was reserved.** A parsed reply gives the stand-in one call with every field kept, its attempt id a line of the ledger, its end not before its start. `refused`, `truncated` and `unparsed` each give one with `no_output`. A 429, a timeout and a 400 each give one, with the class names `ModelRetryable`, `ModelNoAnswer` and `ModelRejected`. A call the guard refuses and a request too large to send give none. A runner's three attempts give three.
- **T1-5. Noting never raises into a call.** With a function for the agent's name that raises, and with a stand-in whose `record` raises: the model's reply and its ledger are those of T1-3, and `missed` is called once. With a `BraintrustTracer` and two calls that could both not be noted: `close` makes no request and prints `tracing: 0 calls sent to Braintrust; 2 calls could not be noted`.
- **T1-6. The two requests.** A `BraintrustTracer` with two kept calls, one parsed and one that raised, and canned replies of success. The transport gets a `POST` to `https://api.braintrust.dev/v1/project` whose body is the project's name alone, then one to `/v1/project_logs/<id>/insert` with the canned id, both with `Authorization: Bearer` and the marker key. Each event has the table's fields and no other, its three ids are its attempt id, and its times are the call's. No body holds the marker key, a marker `HA_SECRET_KEY` or the machine's host name. The line says two calls were sent.
- **T1-7. When and where it sends.** After three calls are recorded the transport has no request. `close` with no call kept sends none. Every request is made on a daemon thread that is not the caller's. With a limit of a few hundred bytes handed in, five calls go out in several inserts, in order, each within the limit or holding one event.
- **T1-8. A failure is said once and stays there.** For each of: the project call raises a connection error; it is answered 401 with a body that repeats the key, and the line holds the status and nothing of the body; 200 with no `id`; 200 with an `id` that holds a slash; 307 to another address; an insert is answered 400, with a body that holds control characters and the key across its 200th character; 200 with too few `row_ids`; the second of two inserts 429; the project call waits on an event the test holds, with a limit of 0.2 seconds. Each time `close` returns and raises nothing, standard error holds exactly the one line for that case, with the right counts and with no part of the marker key, no further request is made, and a second `close` prints nothing. In the last case the test then lets the event go, and the transport still gets no further request.
- **T1-9. The settings and Compose.** Under `HA_HTTPS=1` a `BRAINTRUST_API_KEY` that is set and not empty stops the settings with a message that names the variable and not the value; an empty one is no key; without `HA_HTTPS` it is accepted. `docker-compose.yml` hands the two variables to `server` alone, `docker-compose.prod.yml` names neither, and `.env.example` holds both, empty.
- **T1-10. The gates and the scope.** `make check` passes from a clean state, and `make check-prod` as it stands on `main`. By command: `git diff --stat <base>` names only the paths of "Shared files this piece may change".
- **T1-11. Live**, by the founder's session, as "The live run" says. The build reports it as not run.

## Testing Plan

The tests go in a new file, `server/agents/tests/test_tracing.py`, with the stand-in tracer in `server/agents/tests/tracing_support.py`. The settings' test goes beside the model key's (`server/homeagent/tests/test_settings.py:313`). Every test states its card. No test asserts that a thread is still blocked after a time: the one wait is on an event the test holds.

The fixture that takes the model key away from every agents' test (`server/agents/tests/conftest.py:15-22`) also takes away the two variables and any stand-in tracer, and the fixture `hosted` (`server/homeagent/tests/test_settings.py:97-107`) takes the Braintrust key away too. No other existing test is changed, but for an import of `instructions_sha256` from its new place. Each edit is listed in the progress file.

Deliberate breaks, one at a time, each restored, with what caught it. A break nothing catches gets a check:

- the guard on building a `BraintrustTracer` made to read the setting (T1-1); `tracer_for_eval` gives a tracer for `test`; a product command hands its builder a tracer (T1-2);
- `_parse` adds a block to the system texts before the call (T1-3); `_parse` notes a call the guard refused (T1-4); the guard around the noting taken out (T1-5);
- the key put into an event's metadata (T1-6); `record` opens the client; the thread made not a daemon (T1-7);
- the wait taken out of `close`, which then fails when the transport's own wait of 20 seconds ends; the thread goes on to the insert after `close` gave up; the body cut to 200 characters before the key is taken out; a 401's body printed; an `id` with a slash put into the path; the client told to follow redirects (T1-8);
- the refusal taken out of the settings; the two variables handed to `tools` (T1-9).

## Shared files this piece may change

| File | What changes |
|---|---|
| `server/agents/tracing.py` | new |
| `server/agents/model.py` | `tracer` in `AnthropicStructuredModel`, `AnthropicInvoiceModel` and `build_model`; `_parse` as "Where a call is noted" says; `instructions_sha256`, moved here; the module's docstring |
| `server/agents/questionnaire_model.py`, `server/agents/report_model.py` | `tracer` in the model and the builder, and the function handed to `_parse` |
| `server/agents/evalrun.py`, `lender_eval.py`, `report_eval.py` | in `run_eval`: the tracer asked for, handed to the builder, and closed. `evalrun.py` imports `instructions_sha256` |
| `server/homeagent/settings.py`, `docker-compose.yml`, `.env.example` | the refusal, `BRAINTRUST_PROJECT`, and the two variables |
| `server/agents/tests/`, `server/homeagent/tests/test_settings.py` | the tests of this piece, and the edits "Testing Plan" allows |
| `docs/progress/t1-traces.md`, `docs/decision-logs/0054-t1-choices.md` | new, the build's own |

Not changed: `server/pyproject.toml`, `server/uv.lock`, both Dockerfiles, `docker-compose.prod.yml`, `scripts/`, the `Makefile`, `server/agents/spend.py`, the three runners, the three product commands, everything under `server/actions/`, every migration, `web/`, `docs/evals/`, every spec and `CLAUDE.md`. If one seems to need a change, the build stops and asks.

## Rules for this piece

1. No model is called by the build, and nothing is sent to Braintrust by the build: no request, to any address of it, with any key. Every command of the build runs with `ANTHROPIC_API_KEY` and `BRAINTRUST_API_KEY` exported empty in its shell. The build puts no real key anywhere and prints none.
2. No dependency is added, and no package of Braintrust's is installed anywhere.
3. Only a set named `dev` is traced. No argument, variable or setting switches that off, and no product command is handed a tracer.
4. The fixed texts, the schemas, the request, the model's client, the guard's hooks and its ledger are not changed.
5. The live run is the founder's session's. The build reports T1-11 as not run.
6. An existing test is changed only where "Testing Plan" says.
7. `CLAUDE.md` is the founder's. The build proposes, in its progress file, text for the paragraph on `.env`, for hosting rule 1, for the rows of the three eval targets, and for questionnaire rule 7 and report rule 7, where a trace is a way of reading.
8. Choices this spec leaves open go in `docs/decision-logs/0054-t1-choices.md`. Progress goes in `docs/progress/t1-traces.md`, with each edit to a test and the breaks.

## Known limits accepted for this piece

- A product run with a real model is not traced. On the books an eval prepares, `draft_board_reports` drafts each association's latest closed month, and 150 of the 300 months those books close are pairs of a measured set (`world/reports.py:72-78`). So about half of what it drafts is a held-out pair, sent through the eval's own request. Tracing a product run waits for a piece that can tell a held-out item from any other.
- Nothing is seen in Braintrust while a run is going. A run that stops with an error still sends. Ctrl-C, which reaches Python as `KeyboardInterrupt`, runs the `finally` and so sends, and a second one ends the wait. A SIGTERM or a SIGKILL ends the process with nothing sent.
- Each request is made once. A send that fails or takes more than 30 seconds is given up, and what was not sent is lost. A `dev` run of the lender agent holds about 18 MB, which is several inserts. On a slow line thirty seconds will not do, and the line then says how many of the calls were sent.
- The event's shape is first seen in Braintrust at the live run.
- The address is fixed: an organization in the EU or in its own environment is not provided for, nor a key that reaches several organizations. A project name Braintrust does not know makes a new project.
- An event holds the texts as handed to the SDK and the parsed output, not the bytes on the wire or the reply's text. The calls of a case or a run are joined by their metadata alone.
- A user message that was sent as blocks is kept as blocks, by `kept_user` of `server/agents/tracing.py`: a text as it is, and of a picture the SHA-256 of its bytes and the id of the case the call was made for, in the place of its data. No picture's bytes are kept, so none is sent (amended 2026-12-01 by `docs/specs/m4-7-2-photograph-reading.md`).
- Braintrust adds which key wrote a row and may show a cost of its own. The client's own headers name `httpx2` and its version. What Braintrust keeps, and how long, is the plan's.
- Compose hands the key to the running `server` too, which never traces.

## Rollback Plan

To switch it off, empty `BRAINTRUST_API_KEY` in `.env`. To take it out, revert the merge. No data, lock or image changes. What Braintrust holds stays there until the founder deletes it there.

## Effort Estimate

About a day. The code is about 250 lines, some 170 of them the module, and the tests about 550. That is six to seven hours of work with the seventeen breaks, and about an hour of the laptop for one `make check` and one `make check-prod`. No paid call by the build. The live run costs about 0.25 dollars, and preparing its books takes that checkout's database.

## Out of Scope

- Braintrust's package, wizard and wrappers, OpenTelemetry, and its evals, datasets, scorers, prompts and proxy.
- A trace of a product run with a real model, which waits for a piece that can tell a held-out item from any other; and of a measured set, in any form.
- Tracing on a host, in a test, or of the stand-in; a run's scores; a screen; an event for anything but a model call.
- The reply's text, the bytes on the wire, and the cost.
- Sending while a run works or again after a failure, keeping unsent calls on disk, and any other address.

## Related

- `docs/decision-logs/0052-model-calls-traced-by-hand.md`
- `CLAUDE.md`: design rule 4, hosting rule 1, questionnaire rule 7, report rule 7
- `docs/specs/m4-1-invoice-agent.md`, `docs/specs/m4-6-lender-questionnaire.md`, `docs/specs/m4-6-2-lender-second-reply.md`, `docs/specs/m4-4-board-report-agent.md`

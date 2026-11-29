# Tracing piece 1: the evals' `dev` runs, traced in Braintrust, progress

Spec: `docs/specs/t1-model-call-traces.md`. Decision: `docs/decision-logs/0052-model-calls-traced-by-hand.md`. Branch: `t1-model-call-traces`, cut from `main` at `2a9592b`. Built in its own worktree and Compose project (`homeagent-t1`). Choices the spec left open are in `docs/decision-logs/0054-t1-choices.md`.

The build called no model and sent nothing to Braintrust. The worktree's `.env` holds no model key and no Braintrust variable, it was not opened or changed, and every command ran with `ANTHROPIC_API_KEY` and `BRAINTRUST_API_KEY` exported empty in its shell. T1-11, the one live run, is the founder's session's and is reported here as not run.

## Steps

- 2026-11-28: Read the brief, `CLAUDE.md`, the spec twice, decision log `0052`, rules 1 to 6 and the conventions of `docs/specs/m0-foundations.md`, the rules for the implementing agent of `docs/specs/m1-ledger.md`, and the code the spec cites: `server/agents/model.py`, `questionnaire_model.py`, `report_model.py`, `spend.py`, `files.py`, `evalrun.py`, `lender_eval.py`, `report_eval.py`, the runner's calls in `questionnaire.py`, the three eval commands, the tests' support modules and the three evals' test modules, `server/homeagent/settings.py` with its tests, the two Compose files, `.env.example` and the `Makefile`.
- 2026-11-28: The settings: `BRAINTRUST_PROJECT`, read from `HA_BRAINTRUST_PROJECT`, and the refusal of a `BRAINTRUST_API_KEY` under `HA_HTTPS=1`, in the model key's words. `docker-compose.yml` hands the two variables to `server` alone. `.env.example` holds both, empty, under a comment. Commit `92b082e`.
- 2026-11-28: `server/agents/tracing.py`: what is kept for a call, the event, the tracer that sends once at `close` on a daemon thread, and `tracer_for_eval`. `_parse` keeps its body as `_call` and notes a reserved call when a tracer was handed in; the three models and builders take `tracer`; `instructions_sha256` moved to `model.py`; each `run_eval` asks for the tracer once and closes it in its `finally`. The tests of T1-1 to T1-9 in `server/agents/tests/test_tracing.py`, with `tracing_support.py`. Commit `843925f`.

## Edits to existing tests

Each is one the spec's "Testing Plan" allows.

- `server/agents/tests/conftest.py:10`: one more import, `from agents import tracing`, which the next edit needs.
- `server/agents/tests/conftest.py:19-21` and `:26-28`, the fixture `no_real_key`: its docstring gains two lines, and it also takes `BRAINTRUST_API_KEY` and `HA_BRAINTRUST_PROJECT` out of the environment and sets `tracing.testing_tracer` to `None`. Reason: the spec, "the fixture that takes the model key away from every agents' test also takes away the two variables and any stand-in tracer".
- `server/homeagent/tests/test_settings.py:101-102` and `:107`, the fixture `hosted`: its docstring names the Braintrust key, and it also takes `BRAINTRUST_API_KEY` out of the environment. Reason: the spec, "the fixture `hosted` takes the Braintrust key away too".
- `server/homeagent/tests/test_settings.py:340-386`: a new test, `test_hosted_copy_refuses_a_braintrust_key`, added after the model key's. No existing test's body changed.

No existing test imported `instructions_sha256`, so the one further edit the spec allows, an import from its new place, was not needed. No test was weakened, skipped or deleted, and no timeout, tolerance or suppression was changed or added.

## Deviations

None from what an acceptance criterion requires. Four things are other than a reader of the spec might expect, and each is an item of `0054`:

1. **The making of a refusal's text has one step more** (0054, item 9). The spec's three steps are made in the spec's order, and the key is taken out once more between the second and the third.
2. **The three places where an error is swallowed hold no `except Exception`** (0054, item 16). ruff's `BLE001` is among this project's rules, and no rule may be disabled and no pragma added. They are written with `contextlib.suppress(Exception)` and with a small class of the module's own that keeps the error's class name.
3. **The test of several inserts hands in a limit of some two thousand bytes**, where T1-7 says a few hundred (0054, item 22): one event is some nine hundred bytes.
4. **The piece is larger than the spec's estimate.** The spec guessed about 250 lines of code, some 170 of them the module, and about 550 of tests. The module is 513 lines, 299 of them code and the rest comments, docstrings and empty lines. The tests are 1,936 lines, 1,427 of them code, with a docstring that states each test's card.

## Where the code differed from the spec's "Current State"

The spec was read at `beb450b`, before the lender agent's second piece was merged. On `2a9592b`:

- `server/agents/lender_eval.py`: `run_eval` takes the lock and builds its model at lines 868 to 872, not 695 to 699, and lets go of the lock at 1040 to 1042, not 862. The spec said these lines would have moved.
- `server/agents/questionnaire_model.py`: `answer` is at lines 613 to 635, not 610 to 632, and `build_questionnaire_model` at 701 to 713, not 698 to 710.
- No existing test imports `instructions_sha256`, so the edit the spec allows for it was not needed. `evalrun.py` imports it from `model.py`, and `record.py` and the tests name it only as a field of a line.
- `docker-compose.yml` hands the model key to `tools` as well as to `server`. The two tracing variables go to `server` alone, as the spec says.
- The runner of the lender agent makes up to three calls for one questionnaire (`REPLY_CALLS`). Each goes through `_parse`, so each is one event: a test holds it.
- Everything else the section cites was where it says, and reads as it says.

Nothing in these changed what was built.

## Text proposed for `CLAUDE.md`

`CLAUDE.md` is the founder's and is not changed by this build. Five places, as the spec's rule 7 names them, and one more line.

**The paragraph on `.env`**, in "Stack", after the sentence that ends "and with it empty nothing can call a model.":

> `BRAINTRUST_API_KEY` and `HA_BRAINTRUST_PROJECT` stay empty too unless the model calls of an eval's run on `dev` are to be read in Braintrust (`docs/specs/t1-model-call-traces.md`). With both set, each model call of such a run is sent there once, when the run ends, and one line that begins `tracing:` says how many were sent; with either empty nothing is sent. Only a run on `dev` is traced: never a run on `test`, `holdout-a` or `holdout-b`, never a product command, never a test and never a hosted copy. Compose hands the two to `server` alone.

**The same paragraph**, in its list of specs, after the sentence on the hosted demo's second piece:

> A second piece outside the milestones, the tracing of the evals' `dev` runs in Braintrust, is `docs/specs/t1-model-call-traces.md`.

**Hosting rule 1**, its second sentence:

> It holds the made-up company and nothing real, and no API key: under `HA_HTTPS=1`, which the production image sets, the settings refuse a model key, a Braintrust key, a development secret and the testing switch.

**The rows of `make eval-invoice-agent`, `make eval-lender-agent` and `make eval-report-agent`**, one sentence at the end of each:

> A run on `dev` is traced in Braintrust when `BRAINTRUST_API_KEY` and `HA_BRAINTRUST_PROJECT` are set in `.env`: its model calls are sent when the run ends, which can take up to thirty seconds more, and a line that begins `tracing:` says how many were sent. A run on any other set is never traced, and says so.

**Questionnaire rule 7**, one sentence at its end:

> A trace is a way of reading: a run on `dev` may be traced, and a run on a set of 50 never is.

**Report rule 7**, one sentence at its end:

> A trace is a way of reading: a run on `dev` may be traced, and a run on a set of 50 never is.

## The live run, for the founder's session

T1-11 is not run by the build. The steps, in order, in the checkout that holds the model key, on a commit that holds this piece:

1. Make sure the Braintrust organization is served by `https://api.braintrust.dev`. An organization in the EU, or in an environment of its own, is not provided for.
2. Put two lines into that checkout's `.env`, beside the model key that is there: `BRAINTRUST_API_KEY=<the key>` and `HA_BRAINTRUST_PROJECT=<the project's name>`. A name Braintrust does not know makes a new project.
3. Have the books the board report agent's eval needs: `make prepare-report-eval`. It discards that checkout's development database. It calls no model and sends nothing. This build did not run it.
4. Note how many lines `var/model-spend.jsonl` holds, then run `make eval-report-agent SET=dev MAX_USD=2`. It is a paid run of 12 pairs, about 0.25 dollars.
5. Read the run's last line on standard error. It should be `tracing: N calls sent to Braintrust`, where N is the number of `reserved` lines the run added to `var/model-spend.jsonl`: 12 when no call was made twice. The run's own report stands above it, as for any run of `dev`.
6. In Braintrust, open the project's logs. Look for N new rows, in the order of the calls, each named `report-agent`. Open one and look for: one `system` message that is the fixed text and one `user` message that is the month's items; the reply as an object with its `statements`; the model; the tokens of the call's `settled` line; a length that is the call's own; the ten fields of the metadata, `model`, `agent`, `prompt_version`, `fixed_text_sha256`, `max_tokens`, `effort`, `purpose`, `attempt`, `stop_reason` and `no_output`; and no key and no host name anywhere. The row's id is the `attempt` of a `reserved` line of the ledger.
7. Hold the request's size to the run made without tracing: the `bytes` of each case's `reserved` line should equal those of run `20261128T191754617096Z`, made with the same model and fixed text.
8. If the line is `tracing: K of N calls sent to Braintrust; <why>`, the run still stands as a run of `dev`, and nothing is sent again. The reason gives the status and, unless the key was refused, the start of Braintrust's reply. The event is then corrected by a change of its own, with its test, and a second paid run is made only with the founder's word.
9. To switch tracing off again, empty `BRAINTRUST_API_KEY` in `.env`.

What the live run is the first to show is listed under "What was not verified".

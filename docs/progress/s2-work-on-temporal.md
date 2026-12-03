# Progress: work that starts by itself, on Temporal (`s2`)

Spec: `docs/specs/s2-work-on-temporal.md`. Branch `s2-work-on-temporal`, cut from `main` at `9a19349`, in the worktree `homeagent-s2`, with its own Compose project (`homeagent-s2`). The builder's choices are in `docs/decision-logs/0079-s2-choices.md`. This file is kept as the build goes.

## Where it stands

**Not done.** The first hand-back was made on 2026-12-03 with all six things as the spec says, and the build went on.

- **Committed**: the dependency, the lock, the binary's line in `server/Dockerfile`, the services `temporal` and `worker` with their volume, and `HA_TEMPORAL_UI_PORT` in `.env.example` (`9a14f3d`).
- **Built and not committed yet**: `--max-usd` for three commands and `--dir` for the Inspection agent's, with the one function both it and the seed call; `server/agents/work.py` with its tests, 26 passing; `server/agents/work_pass.py`; `server/agents/work_temporal.py`; `server/agents/management/commands/work.py`; `TEMPORAL_ADDRESS` in the settings; the first half of criterion 12, five tests that commit.
- **Not built yet**: the tests with a Temporal server (criteria 2, 3, 7, 8, 14, 16 to 19 and 22); the recorded history; the command's own tests; criterion 12's second half, 13 and 15; the Makefile, `scripts/check_work.sh` and the production check's line with their tests (criteria 20 and 21); the words that are no longer so; the look at Temporal's UI; the whole runs and the gates.

## Stops, first

Nothing holds up a gate. One stop was met and is settled by the founder's session; the spec is not changed by the builder, and the founder's session brings the answer into it at the merge.

1. **The order of a stop. Settled by the founder's session on 2026-12-03: the worker is shut down first, and the schedule paused after.**

   **What the spec said.** A worker that is told to stop does four things in order (step 5 of "What the worker does with Temporal"): where the schedule still names its queue it pauses it; it shuts its worker down; it reads the schedule again and, where it still names its queue, terminates each pass the description names as running and deletes it; and it terminates every workflow the list names on its own queue. Criterion 8 and "Stopping" say that it "finishes the command it is in, calls no other". The two do not both hold: between the sign and the shutdown stand the pause's two calls to the server, and a command that ends in that time lets the pass's next step start.

   **What was seen**, with the spec's order built, in a scratch run, `var/s2/show/window_at_stop.py`, on a test server, with one worker of three agents whose steps are scripted and whose first step is held, 60 tries each:

   | The command is let go | Tries in which a further step was called, in the spec's order | In the order decided |
   |---|---|---|
   | at the moment of the sign | 22 of 60, never more than one further step | 0 of 60 |
   | 5 milliseconds after the sign | 0 of 60 | 0 of 60 |
   | 50 milliseconds after the sign | 0 of 60 | 0 of 60 |

   The builder chose none of three ways and told the founder's session, which decided as the spec's writer.

   **The order of a stop, as decided, in the place of step 5's four things:**
   1. It shuts its worker down, which asks for no other task from that moment and waits for the command in hand, with no limit of its own.
   2. It reads the schedule. Where the schedule's action names this worker's own task queue, it pauses it, terminates each pass its description names as running, and deletes it. Where none is there, or it names another queue, it leaves both alone.
   3. It terminates every workflow the list names on its own task queue. A pass that has ended by then is no error.
   4. It prints its last line and exits 0.

   With `--once`, told to stop: it shuts its worker down and then terminates its one pass by its id.

   Why it holds what the spec promises, in the founder's session's words: while a command is in hand its pass is open, so `SKIP` starts no other; once the worker asks for no task, the open pass cannot reach its next step; and a pass the schedule starts between the shutdown and the pause, which can only be when no pass was open, is named by the paused schedule's description and ended there.

   **As built** (`Carrier._scheduled_passes` and `_one_pass` of `server/agents/work_temporal.py`). The schedule is read once for whose it is. Where it is this worker's, it is paused and then described again, and the passes that description names as running are the ones ended: a pass the schedule started between the reading and the pause is in the paused schedule's description and could be missing from the reading before (decision log, 20).

   **Criterion 8 is now shown for a command that ends at the moment of the sign as well**: `test_work_temporal.py::test_a_command_that_ends_at_the_moment_of_the_sign_is_followed_by_no_step` tells a worker of three agents to stop at the same moment as its first step is let go, twenty times, and holds that the second step is never called. With the spec's first order that test would pass one time in ten thousand (0.63 to the twentieth).

   **The one case that stays, and whether it could be made to happen: yes.** A step whose task the worker had already been handed when the sign came is carried out and finished. A second scratch, `var/s2/show/handed_before_the_sign.py`, lets the first command go a little before the sign, so that the pass's next step is on its way when the sign comes, with four agents and 60 tries each, in the order decided:

   | The sign comes | Tries in which a step began after the sign | Steps called in a try |
   |---|---|---|
   | 0.5 milliseconds after the command's end | 0 of 60 | one in all 60 |
   | 2 milliseconds after | 0 of 60 | one in all 60 |
   | 4 milliseconds after | 10 of 60, one step each, the latest 1.01 milliseconds after the sign | one in 50, two in 10 |

   So the next step's task takes some milliseconds to reach the worker; a sign that comes in the moment in which it has just been handed does not take it back, and that one command is called and finished. No try called a second further step. No test of the suite holds this case: it is a matter of a millisecond, and a test of it would pass or fail by chance.

   **Two sentences of "Known limits" change with the order, proposed here for the founder's session to bring into the spec:**
   - In the place of "A worker that is killed in that wait leaves its schedule paused and its pass open: the next worker of the company ends both, and where none is started the paused schedule stays until `make reset`": "A worker that is killed in that wait leaves its schedule running, not paused, and its pass open: the next worker of the company ends both. Where none is started, the server starts no other pass while that one is open, and each time one ends by its timeout, after a day, the schedule starts another that no worker carries out, until `make reset`."
   - In the place of "A worker that is started in the milliseconds between a stopping worker's last reading of the schedule and its deletion can lose its new schedule to that stop": "A worker that is started in the milliseconds between a stopping worker's reading of the schedule and its delete can lose its new schedule to that stop: the stopping worker has read that the schedule names its own queue, and then pauses it, ends the passes it names and deletes it. The new worker then runs with nothing to do and prints nothing; starting it again cures it."

   **Criterion 22's third case, held against the order decided**: a second worker started while the first, told to stop, still waits for its command. The first has not touched the schedule; the second pauses it, ends the first one's pass, deletes it and makes its own. When the first one's command ends, its reading finds a schedule that names another queue and leaves it alone, and its list finds its own pass ended already, which is no error. Worker rule 10 and criterion 22 stand as written.

## Where the code or Temporal was not what the spec said

1. **The SDK's converter does not take every type hint for a workflow's argument.** The spec has the pass take "the activities' timeout in seconds" and "a value that is no positive number is taken as `ACTIVITY_TIMEOUT`". With the hint `object` the SDK at 1.37.0 fails the workflow's task (`TypeError: Unserializable type during conversion: <class 'object'>`, then `RuntimeError: Failed decoding arguments`), and the server tries the task again until the pass's timeout. Seen in a scratch run under `var/s2/show/`, which hung until it was stopped. Built with `Any`, which hands the value in as it came (decision log, 12). What Temporal is handed does not change.
2. **The invoice runner takes no lock and does not look again inside the transaction that writes.** "Current State" says that each runner "looks again inside the transaction that writes, under a row lock or a unique key". A second run of `code_invoice_emails` is stopped by the email's two idempotency keys: it waits where the action layer claims the first (`_claim_key` of `server/actions/execute.py`), and `invoice_coding_email_uniq` is reached only by a call under another key. The thing is handled once all the same, which is what criterion 12 asks.
3. **The lender questionnaire runner looks again only for an answer sheet, and not for a draft.** A second run is stopped by the questionnaire's two keys, after the association's lock; `questionnaire_draft_questionnaire_uniq` is not reached either.
4. **The tests of the management commands do not stand where the spec's testing plan would lead one to look.** `code_invoice_emails` is tested in `test_inbox_commands.py` and `test_spend.py`, `draft_lender_questionnaires` in `test_lender_runner.py` and `draft_board_reports` in `test_report_runner.py`; `test_commands.py`, `test_lender_commands.py` and `test_report_commands.py` hold the action layer's commands. The new tests of the arguments go where the commands are tested.
5. **The lock gains three packages beside `temporalio`**, which are its own needs: `nexus-rpc` 1.5.0, `protobuf` 7.36.2 and `types-protobuf` 7.35.1.20261122. No other package's version moved.
6. **What `--max-usd` holds a run to is the guard's own count, which is not the sum of its reservations.** Criterion 6 says a run "stops at the reservation that would pass it … and reserve[s] nothing past it". The guard (`server/agents/spend.py`, read and not changed) counts a settled call at its cost and refuses a reservation where the run's cost so far and the next reservation together pass the limit. A settled call costs a small part of its reservation with the tests' canned replies, about a fiftieth, so under a limit of two reservations a third call is let through and the `reserved` amounts of the run add up to more than `--max-usd`, while what the ledger counts for the run does not. The tests of the three commands show the refusal with a limit of one reservation, and `test_work.py::test_the_guard_refuses_what_would_pass_what_was_left_of_the_day` holds the day's total, as the ledger counts it, to the limit.
7. **A run that its limit stops has already made ready.** With a real model and `--max-usd 0`, each of the three commands has taken the spend lock, made an empty ledger file where none was and added its `inbox` line to its tracked record before the guard refuses the first reservation. Nothing is reserved and no call is made, as criterion 6 says; the record's line is there all the same, and the tests of `--max-usd 0` hold it.

## Findings that are not this piece's

Nothing is changed for these here.

1. **With one reply twice, the loser of two runs at one moment prints the first run's line.** Found by the tests of criterion 12. Where the second run's reply is the first one's again, as the stand-in's always is, its two calls are replays of the first run's under the same idempotency keys, and it is handed what the first run stored:
   - `code_invoice_emails` prints `<email id>: proposed, proposal <the first run's proposal id>` and `1 emails: 1 proposed, 0 need a person, 0 left uncoded, 0 already coded`;
   - `draft_lender_questionnaires` prints `<questionnaire id>: drafted, proposal <the first run's proposal id>` and `1 questionnaires: 1 drafted, 0 need a person, 0 left with no draft, 0 passed over`.

   So two workers' outputs would each say "proposed", or "drafted", for the one proposal, and each count it in its own totals. One row and one proposal are written, and nothing of the second run is kept. With another reply, as two replies of a model that is called are, the loser says `<id>: already coded` and `<id>: skipped: it has a draft already`. `read_inspection_photographs` says `passed over: it was withdrawn, or has a reading, a look or a finding already` whatever the reply.

## The first hand-back (2026-12-03, on `9a14f3d`)

The scratch scripts are under `var/s2/show/`, which git ignores. All six were as the spec says.

1. **The image under Compose.** `docker compose --profile work up -d --wait temporal` was healthy by its check in 3.5 seconds, on linux/arm64. The user is `temporal`, id 1000; `/home/temporal/temporal.db` was made in the named volume; `temporal operator cluster health --address 127.0.0.1:7233` printed `SERVING`; the binary is version 1.10.1 with server 1.32.2; the namespace `default` keeps a closed workflow for 24 hours; the server used 87 MiB; the UI answered 200 on a port bound to `127.0.0.1` alone, and no other port is published.
2. **The binary in `tools`.** With the container's network cut (`network_mode: none`, the one interface that is up is `lo`, and a connection outward failed with "Network is unreachable"), `WorkflowEnvironment.start_local(dev_server_existing_path="/usr/local/bin/temporal", dev_server_startup_timeout=60s)` started in 0.11 seconds and a workflow ran to its result.
3. **The schedule**, on the Compose server: an interval of 2 seconds, `SKIP` and a catch-up window of a minute, read back as made. With the pass held open for 7 seconds: 1 action and 3 skipped for overlap; the list by `WorkflowType = … AND ExecutionStatus = 'Running'` and the list by `TaskQueue = … AND ExecutionStatus = 'Running'` each named that one pass, whose id is the action's with the time after it; paused, `describe()` still named it in `info.running_actions`; after the terminate and `delete()` both lists were empty at once and stayed so five seconds on, with the activity called once; made again under the same id, a pass started 1.9 seconds later and three completed in five seconds. A second create while one is there raised `ScheduleAlreadyRunningError`.
4. **An activity that is a plain function**, in the one thread of `ThreadPoolExecutor(max_workers=1)` and not in the main thread, in the `worker` service's container on the development database: it read, wrote, read back and deleted a row through the ORM. The first call then broke its own connection, and the second, after `close_old_connections`, read and wrote on a new backend. A call with no `close_old_connections` after a broken connection failed with `OperationalError`.
5. **Shutdown while such an activity runs**, a sleep of 25 seconds with `no_thread_cancel_exception=True` and `graceful_shutdown_timeout` at its default of zero: told at 2.1 seconds, `shutdown()` returned at 25.1, when the activity ended. Its result was recorded; the pass's next activity was never called, then or ten seconds later; the workflow stayed `RUNNING` with a task scheduled until it was terminated. The SDK's `wait_all_completed` gathers the running tasks with no timeout; 23 seconds were seen and no longer wait was tried.
6. **The stop.** With a probe in the place of `manage.py work`, by an override of the service's command, `uv run` was process 1 and the probe its child. `docker compose --profile work stop worker` reached the probe, which caught `SIGTERM` in its event loop, finished its three seconds and ended: exit 0, the stop took 3 seconds, and the container's `StopTimeout` is 600.

Every name of the SDK that the spec's fifth item lists is there at 1.37.0 under that name. `temporalio.client` and `temporalio.workflow` are packages at that version, and the imports are as the spec writes them.

Also seen then: when an activity ends after its pass was terminated, the SDK's core writes a line of its own at WARN, "Activity not found on completion", with a task token, to the worker's output.

## Read of the SDK at 1.37.0, beyond the six

- `Client.connect` to an address where nothing answers raises a plain `RuntimeError` ("Failed client connect: …") within a tenth of a second, for a name that does not resolve and for a refused connection alike.
- `describe()`, `pause()` and `delete()` of a schedule that is not there, and `terminate()` of a workflow that is not there, each raise `RPCError` with the status `NOT_FOUND`.
- A call of a client whose server has gone is tried again by the SDK's core for some ten seconds, which writes a line at WARN for each try, and then raises `RPCError` with the status `UNAVAILABLE`.
- A server started with `start_local` in one event loop is used, and shut down, from other event loops, each made by `asyncio.run`: one pass with `--once` took 0.24 seconds, a schedule of one second ran four passes in 4.5 seconds, and its stop took 0.02 seconds and left no schedule.

## The acceptance criteria, each with its test

Filled as the tests are written. A criterion with no test named here is not shown yet.

| # | Shown by | State |
|---|---|---|
| 1 | The step's part: `test_work.py::test_the_table_holds_the_six_agents_in_the_order_a_pass_calls_them`, `::test_a_step_hands_its_command_what_the_table_and_the_model_say`. The workflow's order and the command's refusals: not written | Part |
| 4 | `test_work.py::test_a_command_that_stops_rests_its_agent_longer_each_time`, `::test_a_change_of_the_day_of_utc_ends_every_rest`, `::test_an_exception_of_another_class_is_printed_by_its_class_and_rests`, `::test_every_line_is_one_line_of_at_most_300_characters`, `::test_a_commands_lines_are_printed_only_where_they_differ_from_its_call_before` | Shown |
| 5 | `test_work.py::test_a_worker_that_could_not_hold_its_rules_is_not_built`, `::test_the_days_figure_counts_what_the_ledger_counts_for_today`, `::test_with_less_than_a_cent_left_no_model_is_called_and_nobody_rests`, `::test_the_guard_refuses_what_would_pass_what_was_left_of_the_day`, `::test_a_call_that_failed_rests_the_agent_though_its_command_returned`, `::test_an_attempt_left_open_rests_the_agent`, `::test_a_command_that_made_ready_and_called_nothing_rests_its_agent`, `::test_a_ledger_that_cannot_be_read_rests_the_agent`, `::test_where_two_endings_hold_the_first_gives_the_code_and_the_agent_rests_once`. The command's refusal with no `--max-usd-a-day`: not written | Part |
| 12 | The three runners: `test_work_real_commit.py::test_two_runs_at_one_moment_code_an_email_once`, `::test_two_runs_at_one_moment_draft_a_questionnaire_once`, each with the same reply and with another, and `::test_two_runs_at_one_moment_read_a_photograph_once`. Two workers' steps: not written | Part |
| 14 | The database error inside a command: `test_work.py::test_a_database_error_inside_a_command_is_that_commands_ending`. The rest: not written | Part |
| 2, 3, 6 to 11, 13, 15 to 23 | Not written, or a part's work not yet read and run again by the builder | Not shown |

## Edits to existing tests

### 1. A count or an exact list

| File | Line | What moved | Why |
|---|---|---|---|
| `server/agents/tests/test_tracing.py` | 2054 | The list of the Compose file's services, from five names to seven, `temporal` and `worker` after `tools` | The piece adds two services to the development stack |

### 2. Edits that go beyond a count or a list

None.

## Deliberate breaks

Each was made in a copy under `var/s2/breaks/`, never in the tree, and the copy put back.

### Two runs at one moment (criterion 12, the three runners)

Made by the part that wrote `test_work_real_commit.py`, in `var/s2/breaks/b/`. The builder read the file, ran it three times on `homeagent_test` (5 passed each time, in 6.0 to 6.5 seconds), and made two of the breaks again himself, the two marked so: each failed as the part's report says, with the other tests of the file passing, and the copy was the tree's again afterwards. The others stand on the part's report.

| Break, in the copy | Caught by | How it failed |
|---|---|---|
| Invoice: the handling of the key's refusal taken away | `…code_an_email_once[another reply]` | The second run exits 1, `log_invoice_coding: … rejected_invalid (key_reuse_mismatch)`. The case with the same reply does not catch it, which is why the second case is there |
| Invoice: the handling returns "skipped" without rolling back | `[another reply]` | One audit entry more |
| Invoice: the keys not the email's own | Both cases | At first only the case with the same reply failed. **A break no test caught in full at first**: the test was given the check of where the second run waits, and both then fail, the second waiting in `INSERT INTO "invoice_coding"` |
| Invoice: the keys and the rollback both taken away | Both cases | Two proposals |
| Lender: the same four | As the invoice's | As the invoice's |
| Lender: the association's lock taken away. **Made again by the builder** | Both lender cases | **No test caught it at first**: the second run waited at the key and the thing was still handled once. With the check of where the second waits, both fail: it waits in `INSERT INTO command_result` and not in `SELECT "association".` |
| Inspection: the second look taken away. **Made again by the builder** | `…read_a_photograph_once` | The loser prints the first run's `read, 1 finding proposed: …` where it must say `passed over` |
| Inspection: the home's lock taken away | The same | The second run waits at the key |
| Inspection: the look and the keys taken away | The same | `passed over: another run read it meanwhile` |
| Inspection: the look, the keys and the rollback taken away | The same | Two proposals |

## Deviations from the spec and from the job's rules

1. **One of the builder's own containers was stopped by hand.** A scratch run under `var/s2/show/` hung on the first finding above, and its `tools` container outlived the shell that started it. The builder read with `docker top` that it ran that script and stopped that one container by its name. A second `tools` container that ran at that moment was a part's test run and was left alone.

## Not verified

Kept as the build goes. So far:

- That a worker waits for a command longer than 23 seconds at a shutdown: the SDK's source sets no limit, and no longer wait was tried.
- Two processes, and not two threads, for the three runners' two runs at one moment; a real model's two replies, which the tests stand in for with a reply that differs by one output token.
- The three unique keys of the agents' tables, which neither the invoice nor the lender runner reaches: taking one away needs a migration, which this piece does not have.

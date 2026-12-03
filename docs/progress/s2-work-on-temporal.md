# Progress: work that starts by itself, on Temporal (`s2`)

Spec: `docs/specs/s2-work-on-temporal.md`. Branch `s2-work-on-temporal`, cut from `main` at `9a19349`, in the worktree `homeagent-s2`, with its own Compose project (`homeagent-s2`). The builder's choices are in `docs/decision-logs/0079-s2-choices.md`. This file is kept as the build goes.

## Where it stands

The first hand-back was made on 2026-12-03 with all six things as the spec says, and the build went on. One stop was met, on the order of a stop, and settled by the founder's session the same day ("Stops", 1).

**Everything of the piece is built and committed**, in the order the parts follow from one another:

- the dependency, the lock, the binary's line in `server/Dockerfile`, the services `temporal` and `worker` with their volume, and `HA_TEMPORAL_UI_PORT` in `.env.example` (`9a14f3d`);
- `--max-usd` for three commands and `--dir` for the Inspection agent's, with the one function both it and the seed call, and their tests (`06f7088`);
- `server/agents/work.py`, the step of a pass, with its tests (`ea36b66`);
- two runs at one moment of the three runners that had no such test (`5cea6fd`);
- `server/agents/work_pass.py`, the workflow, with its first recorded history (`775a6b0`);
- `server/agents/work_temporal.py`, `server/agents/management/commands/work.py` and `TEMPORAL_ADDRESS`, with their tests (`ebc5f0e`, `1da6908`);
- the Makefile, `scripts/check_work.sh`, the production check's line, the hosting's sentence, and their tests (`f34a0e1`);
- the words that are no longer so (`97fea38`);
- what an idle pass sends, what a pass stores, two workers at one moment, and a pass with the real commands on a server (`dc54593`).

**Done.** Every acceptance criterion is shown by a test this file names; a deliberate break was made and seen caught for each criterion that states a refusal, a count, an order or a policy; and from a clean state `make check` and `make check-prod` exited 0 on `9f54bde` on 2026-12-03, at their first start ("The gates"). No model was called, in the build or in a gate.

**A round before the merge** followed, the same day, asked for by the founder's session after two fresh readers, its own reading and its own 30 breaks: seven places where a criterion's test passed with the code broken (A1 to A7) and four small faults of the code (B1 to B4). Nothing of it changes what a pass calls, what Temporal is handed, or the order of a start or a stop. Each item, with its test and the break it now catches, is under "The round before the merge"; the gates were run again after it, and their results stand there too.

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
8. **Django refuses a reading in the thread of a running event loop.** The spec has the command catch its signals in its event loop and read the company's row "as the worker starts", asking again every `--interval` seconds. Read in that loop's thread, the row raises `SynchronousOnlyOperation`. The reading is made in a thread of its own, whose connection is closed after it (decision log, 22). A rolled-back test's rows are not seen from that thread, so the command's tests hand in a reading, and the tests that commit show the real one.
9. **A schedule's times stand at whole multiples of its interval from 1970**, seen on the tests' server by the part that wrote the tests with the real commands: a schedule of an hour is due at the top of every hour, whenever it was made, and one of fifteen seconds at :00, :15, :30 and :45. So "every `--interval` seconds" is from the clock and not from the worker's start, and the first pass comes up to an interval after the start. A test whose worker is to start no pass by itself gives it an interval of a hundred years (`NEVER_DUE` of `agents/tests/work_support.py`), next due in 2070: with an hour, a test that ran across the top of an hour was handed a pass in its middle.
10. **A workflow's task that fails is tried again without end, and a pass made with `--once` then waits up to its day.** Seen twice in the build: with a hint the converter refuses (1 above), and in a deliberate break that handed the pass a third argument. Nothing of this piece hands a pass what its workflow does not take; where a later change does, the worker with `--once` does not end by itself before the pass's timeout.
11. **A worker whose run is cancelled, and not stopped, can leave the SDK's shutdown half done, and the process then does not end.** Found by a deliberate break: a test that failed inside its event loop while a worker ran beside it hung, where it should have failed, since the loop's end cancelled the worker's `run()` while a step was held. Two cures, both made: `Carrier.run` shuts the SDK's worker down however its passes ended, a fault of its own code among it; and a test with a server ends every worker it started, lets every held step go and waits with a limit, before its loop is closed (`play` of `test_work_temporal.py`). Every wait of those tests has a limit. The break was made again and failed in seconds.
12. **The step's thread keeps the database session of its last command, idle and in no transaction, until its next step.** The spec asks for the closing of old connections before each command, which is built so; it asks for none after the last command of a pass. Seen by the part that wrote the tests with the real commands, as one idle session in `pg_stat_activity` after a worker's run.
13. **This laptop's make (GNU Make 3.81) does not put `SCALE` given on its command line into a recipe's environment with this Makefile**, which sets `SCALE` for single targets: `make work SCALE=small` started the worker on `seed-1-full`. `make work` hands `SEED` and `SCALE` to Compose on its line (decision log, 23).
14. **With the stand-in and `--dir`, a photograph that waits and is passed over makes the Inspection agent's command read the folder's two files at every pass**, since the files are read where a photograph is to be read and such a photograph stays to be read. A folder with no `inspections.jsonl` then ends that step `stopped` at every call, and the agent rests. Seen by the part that measured the idle pass.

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

The tests stand in `server/agents/tests/`. `work` is `test_work.py` (rolled back, no server), `command` is `test_work_command.py` (rolled back, no server), `stack` is `test_work_stack.py` (files read as text), `temporal` is `test_work_temporal.py` (a server of the tests' own, no database), `commit` is `test_work_real_commit.py` (commits, no server, every test `serial`) and `temporal-commit` is `test_work_temporal_commit.py` (commits, with a server).

| # | Shown by |
|---|---|
| 1 | The table and what a step hands its command: `work::test_the_table_holds_the_six_agents_in_the_order_a_pass_calls_them`, `::test_a_step_hands_its_command_what_the_table_and_the_model_say`, `::test_the_close_agent_needs_neither_a_model_nor_money`. The workflow's order and what it returns: `temporal::test_one_pass_calls_the_steps_of_its_agents_in_order_and_makes_no_schedule`. `--agents` and every refusal: `command::test_an_argument_that_is_not_as_the_command_takes_it_is_refused_with_one_line` (52 cases), `::test_a_text_too_long_for_its_number_is_refused_before_it_is_read_as_one`, `::test_what_is_asked_for_is_what_the_arguments_say`, `::test_a_folder_with_no_id_map_is_refused_with_the_line_the_seeds_give`, `::test_a_folder_whose_id_map_cannot_be_read_is_refused_with_one_line`, `::test_a_company_that_is_not_there_is_refused_and_one_that_is_starts_the_worker`, `::test_the_command_takes_every_value_as_text` |
| 2 | `temporal-commit::test_one_pass_handles_each_thing_and_the_passes_after_it_store_nothing`; the third pass's silence also `work::test_a_commands_lines_are_printed_only_where_they_differ_from_its_call_before` |
| 3 | `temporal-commit::test_an_email_that_arrives_between_two_passes_is_coded_by_the_second` |
| 4 | `work::test_a_command_that_stops_rests_its_agent_longer_each_time`, `::test_a_change_of_the_day_of_utc_ends_every_rest`, `::test_an_exception_of_another_class_is_printed_by_its_class_and_rests`, `::test_a_keyboard_interrupt_and_a_system_exit_are_not_caught`, `::test_every_line_is_one_line_of_at_most_300_characters` |
| 5 | The refusal with no `--max-usd-a-day`: `command::test_a_real_model_needs_a_limit_for_the_day_its_own_setting_and_a_key`, and `work::test_a_worker_that_could_not_hold_its_rules_is_not_built`. How an amount is written: `command::test_an_amount_for_the_day_is_read_where_it_is_written_as_one` and 23 cases of the refusals' test. The rest before the day's figure: `work::test_whether_an_agent_rests_is_asked_before_the_days_figure` (2 cases). The rest: `work::test_the_days_figure_counts_what_the_ledger_counts_for_today`, `::test_with_less_than_a_cent_left_no_model_is_called_and_nobody_rests`, `::test_a_step_hands_its_command_what_the_table_and_the_model_say`, `::test_the_guard_refuses_what_would_pass_what_was_left_of_the_day`, `::test_a_call_that_failed_rests_the_agent_though_its_command_returned`, `::test_an_attempt_left_open_rests_the_agent`, `::test_a_command_that_made_ready_and_called_nothing_rests_its_agent`, `::test_a_ledger_that_cannot_be_read_rests_the_agent`, `::test_where_two_endings_hold_the_first_gives_the_code_and_the_agent_rests_once` |
| 6 | In each of `test_inbox_commands.py`, `test_lender_runner.py` and `test_report_runner.py`: `test_max_usd_stops_the_run_at_the_reservation_that_would_pass_it`, `test_without_max_usd_a_run_has_no_limit_of_its_own`, `test_an_amount_that_is_none_is_refused_before_anything_is_looked_for`, `test_max_usd_0_reserves_nothing_and_makes_no_call`, `test_max_usd_changes_nothing_with_the_stand_in`. Shown with a limit of one reservation ("Where the code … was not what the spec said", 6) |
| 7 | `temporal::test_one_pass_calls_the_steps_of_its_agents_in_order_and_makes_no_schedule`, `::test_one_pass_ends_with_an_error_where_a_step_met_trouble` (3 cases), `::test_one_pass_ends_well_where_no_step_met_trouble` (4 cases); with no key, `command::test_a_real_model_needs_a_limit_for_the_day_its_own_setting_and_a_key`; the command itself, `temporal-commit::test_the_command_makes_one_pass_on_a_server_and_codes_an_email` |
| 8 | In the order of a stop the founder's session decided: `temporal::test_told_to_stop_between_two_passes_the_worker_ends_at_once`, `::test_told_to_stop_while_a_command_runs_the_worker_finishes_it_and_ends_well`, `::test_a_command_that_ends_at_the_moment_of_the_sign_is_followed_by_no_step` (twenty tries), `::test_a_worker_ends_what_an_earlier_worker_of_its_company_left`; and `scripts/check_work.sh` |
| 9 | `command::test_a_hosted_copy_runs_no_work_by_itself` (4 cases), `::test_a_hosted_copy_and_the_app_import_nothing_of_temporalio`; `scripts/check_prod.sh`, held in its place by `stack::test_a_hosted_copy_is_told_and_checked_that_it_runs_no_worker` |
| 10 | In `test_inspection_command.py`: `test_dir_reads_a_picture_of_either_file_of_the_world_as_the_seed_reads_it`, `test_a_picture_of_the_world_goes_to_a_person_without_dir_and_is_read_with_it`, `test_dir_is_refused_with_any_model_but_the_stand_in`, `test_the_seed_and_the_command_build_the_stand_in_by_one_function`, `test_a_folder_with_no_inspections_file_is_one_line_where_a_photograph_waits`; without `--dir`, the existing `test_the_stand_in_is_handed_no_picture_and_hands_every_photograph_to_a_person` |
| 11 | `command::test_what_is_asked_for_is_what_the_arguments_say`, `::test_an_argument_that_is_not_as_the_command_takes_it_is_refused_with_one_line` (its two cases of `work: no agent is left to run`), `::test_a_company_that_is_not_there_is_refused_and_one_that_is_starts_the_worker`, `::test_with_a_real_model_the_owner_reply_agent_is_run_with_the_days_limit`; `work::test_a_worker_that_could_not_hold_its_rules_is_not_built` |
| 12 | The three runners: `commit::test_two_runs_at_one_moment_code_an_email_once` and `::test_two_runs_at_one_moment_draft_a_questionnaire_once`, each with the same reply and with another, and `::test_two_runs_at_one_moment_read_a_photograph_once`. Two workers' steps: `commit::test_two_workers_at_one_moment_handle_each_thing_once`, let go once and let go at every step |
| 13 | `commit::test_a_pass_stores_nothing_but_the_inspection_agents_three_rows_once`, `::test_no_migration_is_left_to_make`; no row at a second pass also `temporal-commit::test_one_pass_handles_each_thing_and_the_passes_after_it_store_nothing`. That no file of a `migrations/` folder was added is read with git (`git diff --stat 9a19349 -- '*/migrations/*'` names nothing) |
| 14 | The company's row: `command::test_a_database_that_gives_no_answer_is_asked_again_and_said_once`, `::test_the_companys_row_is_read_inside_its_fence`, `::test_a_company_that_is_not_there_is_refused_and_one_that_is_starts_the_worker`. A database error inside a command: `work::test_a_database_error_inside_a_command_is_that_commands_ending`. Temporal: `temporal::test_a_server_that_gives_no_answer_is_asked_again_and_said_once`, `::test_a_worker_told_to_stop_while_no_server_answers_ends_at_once`, `::test_with_once_a_server_that_gives_no_answer_is_a_refusal`, `::test_a_look_for_what_was_left_that_reaches_no_server_ends_with_the_last_line`, `::test_a_worker_whose_run_raises_calls_no_command_and_ends_with_its_line` (with a schedule and with `--once`), `::test_a_stop_whose_calls_cannot_reach_the_server_ends_with_its_line` |
| 15 | `work::test_an_idle_pass_sends_54_statements_more_for_each_association_with_a_ledger` (the stand-in and a real model), `::test_an_idle_pass_sends_the_same_number_more_for_each_violation_not_closed` (4 cases), `::test_a_photograph_that_is_passed_over_adds_eleven_statements_to_a_pass`, `::test_a_questionnaire_that_waits_adds_one_statement_for_its_association`, `::test_an_owners_email_that_is_passed_over_is_taken_up_at_each_call`, `::test_the_day_can_move_the_close_agents_line_and_never_its_statements`. The numbers are under "What an idle pass sends" |
| 16 | `temporal::test_the_schedule_is_what_the_spec_says_and_starts_no_pass_while_one_runs` |
| 17 | `temporal::test_a_history_holds_names_and_codes_and_no_word_of_a_command`, `::test_a_schedule_and_a_pass_it_started_hold_names_codes_and_the_number_alone`, `::test_a_step_that_returns_no_code_is_lost_and_what_it_returned_goes_nowhere`, a terminate's details in the five tests that end a pass (`ended_by_a_worker`), `::test_a_step_that_raises_what_it_should_have_caught_is_lost_and_not_failed`, `::test_an_activity_that_times_out_is_lost_tried_once_and_the_pass_goes_on` |
| 18 | `temporal::test_a_step_that_raises_what_it_should_have_caught_is_lost_and_not_failed`, `::test_an_activity_that_times_out_is_lost_tried_once_and_the_pass_goes_on`, `::test_a_name_a_worker_does_not_run_calls_no_command_whoever_hands_it`; the step alone, `work::test_a_name_the_worker_does_not_run_calls_nothing` |
| 19 | `temporal::test_the_workflows_file_imports_temporalio_and_the_standard_library_alone`, `::test_every_recorded_history_replays_against_the_workflow`, `::test_a_pass_that_leaves_an_agent_out_or_exchanges_two_does_not_replay` (2 cases, with changed copies of the workflow in `work_pass_changed.py`), `::test_a_changed_argument_or_timeout_still_replays`, `::test_a_value_that_is_no_positive_number_is_taken_as_the_two_hours`; and the two deliberate breaks of the real file, below |
| 20 | `command::test_a_hosted_copy_and_the_app_import_nothing_of_temporalio`, `stack::test_the_versions_are_pinned_and_the_two_tags_are_one`, `::test_every_server_a_test_starts_comes_from_the_images_own_binary` |
| 21 | `stack::test_every_recipe_that_touches_the_database_stops_a_worker_first`, `::test_only_work_and_work_server_start_the_two_services`, `::test_the_compose_file_holds_the_two_services_under_their_profile`, `::test_the_gates_script_of_the_worker_stands_after_the_worlds_load`, `::test_the_gates_script_stops_what_it_started_where_it_fails`; the script's own run is the gate's, and its failing path a run by hand ("The round before the merge", B1) |
| 22 | `temporal::test_a_second_worker_takes_the_schedule_and_the_first_ones_stop_leaves_it` (told to stop after the second was started, and before it), `::test_a_second_worker_started_in_the_same_moment_ends_with_its_line`, `::test_one_pass_beside_a_running_worker_leaves_that_workers_schedule_and_pass` |
| 23 | The gates, under "The gates" |

## What an idle pass sends (criterion 15)

Counted by the part that wrote the tests, with the real commands and nothing in their place, as the statements of one pass on a test's own connection (`CaptureQueriesContext`, as `statements` of `server/inspections/tests/reading.py` counts). A test runs in one transaction, so a command's own `BEGIN` and `COMMIT` are savepoints there: of the 147 statements of the smallest pass, 8 are savepoints, 8 their releases and 8 set the company's fence. An idle pass is one call of the step for each agent the worker runs, on a company where nothing waits: every code is `returned`, the lines are each command's for nothing to do, and no row is written.

| Associations with a ledger, no round, no violation | 2 | 6 | 10 | Each one more |
|---|---|---|---|---|
| With the stand-in and a world's folder (five agents) | 147 | 363 | 579 | 54 |
| With a real model (six agents) | 151 | 367 | 583 | 54 |
| Of them, `prepare_closes` | 122 | 334 | 546 | 53 |
| `draft_board_reports` | 8 | 12 | 16 | 1 |
| `code_invoice_emails`, `draft_lender_questionnaires`, each | 4 | 4 | 4 | none |
| `read_inspection_photographs` | 9 | 9 | 9 | none |
| `draft_owner_replies`, with a real model alone | 4 | 4 | 4 | none |

| Violations that are not closed, on two associations with a round | 0 | 6 | 12 | Each one more |
|---|---|---|---|---|
| The violation's photograph in a round before the latest: the stand-in, a real model | 148, 152 | 208, 212 | 268, 272 | 10 |
| The violation's photograph in the latest round: the stand-in, a real model | 148, 152 | 220, 224 | 292, 296 | 12 |

So the two steps are 54 statements for an association with a ledger and 10 for a violation that is not closed, 12 where its photograph stands in the latest round, since two more find that the photograph holds a finding. The step is the same from 2 to 6 as from 6 to 10, and from 0 to 6 as from 6 to 12.

**What else an idle pass grows with**, measured and held where a test is named; no bound is claimed:
- **A photograph that is not read and is passed over**, since no rule is in force: 11 statements each (`test_a_photograph_that_is_passed_over_adds_eleven_statements_to_a_pass`). With a real model such a photograph makes the pass no idle one: the command adds a line to its record, calls nothing, and the agent rests (`nothing_called`).
- **A questionnaire that waits and cannot be drafted**, since its association has no closed month: 1 statement for its association, and none for a second questionnaire of that association (`test_a_questionnaire_that_waits_adds_one_statement_for_its_association`).
- **An owner's email that is new and is passed over**, with a real model: not idle. The step sends 21 statements at its first call, where it makes the agent's row, and then 12, 20 and 28 for one, two and three such emails, 8 each; each call adds a line to the agent's record, and the agent rests (`test_an_owners_email_that_is_passed_over_is_taken_up_at_each_call`).
- **A bank account more with no statement in**: 4 statements. **An association with a ledger and no bank account** is prepared at its first pass, and costs 52 statements a pass while that preparation waits. Both from a scratch measurement, held by no test.
- Read in the code and not measured: a preparation that waits and whose statements are in is read line by line; and with a real model the spend ledger's file is read whole twice a pass for each agent that calls a model.

**The day plays no part in the numbers.** `prepare_closes` asks the database's date once for each association and is handed no day. Every association of these tests has a ledger whose earliest open month is of 2025 and a bank account with no statement in, so it is passed over on every day after February 2025. `test_the_day_can_move_the_close_agents_line_and_never_its_statements` calls the runner with a day of its own, 2025-01-31, 2025-03-01 and 2099-12-31: 120 statements each, the 122 less the two readings of the date, and "the month has not ended" on the first day alone.

**The lines of an idle pass**, for two associations, the last with a real model alone:

```
work: close: <association> 2025-01: not prepared: a bank statement of the month is not in
work: close: <association> 2025-02: not prepared: a bank statement of the month is not in
work: close: 2 associations: 0 months prepared, 0 logged as needing a person, 2 passed over
work: invoice: no email to code
work: lender: no questionnaire to draft
work: report: <association>: not drafted: it has no closed month yet
work: report: no month to draft
work: inspection: no photograph to read
work: inspection: 0 violations not closed: 0 closings proposed, 0 passed over
work: owner_reply: no email to draft
```

## What a pass stores (criterion 13)

`test_a_pass_stores_nothing_but_the_inspection_agents_three_rows_once` reads all 89 tables of the database's `public` schema through the owner's connection, in a transaction with the company set, as a count and a digest of the rows of each, so that a changed row is seen as well as a new one. `table_counts` of `server/actions/tests/world.py` was not used: it counts the tables with a company's column and leaves ten out. On a company with no Inspection agent the first pass adds one row to each of `agent`, `command_result` and `audit_entry`: the Inspection agent, its call's stored result under `inspection-agent:create_agent`, and its one audit entry, by the system actor. The second pass changes no table and prints nothing.

## Edits to existing tests

### 1. A count or an exact list

| File | Line | What moved | Why |
|---|---|---|---|
| `server/agents/tests/test_tracing.py` | 2054 | The list of the Compose file's services, from five names to seven, `temporal` and `worker` after `tools` | The piece adds two services to the development stack |

It is the only one. The whole run of the server's tests on `dc54593` passed with no other existing test brought: no test of `main` counts the management commands, the make targets, the gate's scripts, the dependencies, the settings or the lines of `.env.example` in a way this piece moves. The six tests of the screens that hold the gate's last lines pass as they are, since the new script stands before the lines they hold.

### 2. Edits that go beyond a count or a list

None. No assertion of an existing test was taken out or made looser, and no existing test or helper was changed. Tests were added at the end of four existing files, `test_inbox_commands.py`, `test_lender_runner.py`, `test_report_runner.py` and `test_inspection_command.py`, and five of their import lines were widened for them ("Deviations", 5).

## Whole runs before the gates

**The server's part of `make test`, by hand**, on `dc54593`, on 2026-12-03, after `scripts/test_db.sh 4`: ruff, the format check and mypy over the whole server, then `scripts/test_server.sh 4`. Exit 0 at its first try: `server tests: 4728 collected, 4678 passed side by side, 50 passed one after another`; side by side in 1,824 seconds as pytest timed it; `test_server: 1913 seconds`. No test failed, so none was run again.

**`make test`, whole, with its containers' network cut** (criterion 23), on `dfa80ee`, which differs from `dc54593` in the two documents alone. The project's own network was made with no way out, by an override under `var/` that sets `internal: true` for it, handed to Compose by `COMPOSE_FILE`, with nothing of the tree changed. From a `tools` container on it, before the run: 1.1.1.1 "Network is unreachable", `pypi.org` and `github.com` no name resolved, and the database reached. The screens' dependencies had been put into their volume before, with the network on. Then `make test`: exit 0 after 1,806 seconds, at its first try. `server tests: 4728 collected, 4678 passed side by side, 50 passed one after another`, side by side in 1,673 seconds, `test_server: 1749 seconds`; Vitest 1,492 tests in 98 files. So the three files that start a Temporal server started theirs from the image's own binary, with no download, and every other test passed with no network as well. The network was taken down after it.

**`docker compose down -v` and the profile.** With the three volumes of the project there, a plain `docker compose down -v` removed `dbdata` and `web_node_modules` and left `homeagent-s2_temporal_data`; `docker compose --profile work down -v` then removed it. So `make reset` names the profile, as the spec says it must where the volume is left.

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

### The four commands' arguments (criteria 6 and 10)

Made by the part that wrote the tests, in `var/s2/breaks/a/`. The builder ran the four files again (104 passed, and `test_spend.py`'s 11) and made two of the breaks again himself, the two marked so. Every break was caught.

| Break, in the copy | Caught by |
|---|---|
| The guard not handed the run's limit (`SpendGuard(files.spend)`), in each of the three commands. **Made again by the builder** in `code_invoice_emails` | Tests 1 and 4 of the command's file: the run goes through, exit 0 |
| The amount not checked, in each of the three | Test 3 |
| The amount read after the look for what waits, in each of the three | Test 3, its half with nothing waiting |
| Nothing taken as no limit (`max_micro or None`), in each of the three | Test 4 |
| No argument taken as a limit of nothing (`max_micro or 0`), in each of the three | Test 2, and four existing tests |
| The stand-in with `--max-usd` builds a guard, in each of the three | Test 5: a lock and a ledger are written |
| `--dir` not refused with a real model. **Made again by the builder** | `test_dir_is_refused_with_any_model_but_the_stand_in` |
| The second file's pictures not handed; the first file's not handed | The first, fourth and fifth tests of `--dir`; all five |
| The files read though nothing waits; `InspectionsError` no longer a `CommandError` | The fifth |
| The seed builds the stand-in itself; the command builds it by a copy of the function's body; the command hands the runner another model than the function's; a function of the command's own under the seed's name | The fourth |

**Weak at first**: three of these first failed at an unpacking before any assertion. The part put its assertions in another order, and each now fails at an assertion that shows the reading or the output.

### What an idle pass sends (criterion 15)

Made by the part that wrote the tests, in `var/s2/breaks/a/`; the first **made again by the builder** in `var/s2/breaks/c/`, where 24 tests of the file failed, the nine that count a pass among them.

| Break, in the copy | Caught by |
|---|---|
| A command called a second time, its output thrown away | All nine cases that count a pass: every step's number doubled |
| A seventh thing at each step, the company's row asked | The same nine, each step one more |
| The Inspection agent's step handed a limit | No number of an idle pass moves; the test of a photograph that is passed over, the table's test and the test of what a step is handed catch it |
| One reading more for each association, in `close.py`; one more for each violation, in `inspection.py` | All nine; the four cases of the violations |

### Two workers, what a pass stores, and a pass with the real commands (criteria 2, 3, 12 and 13)

Made by the part that wrote the tests, in `var/s2/breaks/b/`; the first **made again by the builder** in `var/s2/breaks/c/`, where it failed the tests the part names and two of `test_work.py`.

| Break, in the copy | Caught by |
|---|---|
| The comparison with the lines of the call before taken out of the step | The test of what a pass stores, the three passes' test and the test of the email between two passes: lines printed again |
| No command called for `report`, then for `invoice`; `invoice` called at a worker's first pass alone | All six tests with a worker; the email's test and the three passes' test |
| The step writes a row of its own; only when idle; a row changed and none added | The test of what a pass stores, with the table named; the three passes' test at its second pass |
| A column added to a model | `test_no_migration_is_left_to_make`, status 1 |
| The close runner's look for an open preparation taken away; its lock taken away | Both cases of the two workers' test |
| The folder not handed on | The two workers' test and the three passes' test: four proposals |
| The invoice runner's keys and rollback taken away, so that an email is proposed twice | **No test caught it at first**: the two workers let go once did not, in six runs. The part added the case that lets the two go at every step, which caught it six times of six |

### The step, the workflow, the worker, the command and the stack (the builder's own)

Made by the builder in `var/s2/breaks/c/`, a copy of `server/` with the top folder's files a test reads beside it, one at a time; after each the copy was the tree's again, by `cmp`. Every break was caught.

| # | Break, in the copy | Criterion | Caught by |
|---|---|---|---|
| 1 | The Inspection agent's row hands a limit | 1 | `work`: the table's test and the test of what a step is handed |
| 2 | Two rows of the table exchanged | 1 | Both of those, `temporal::test_every_recorded_history_replays_against_the_workflow` and the schedule's test |
| 3 | Each further rest three times the one before | 4 | Four tests of `work`, `test_a_command_that_stops_rests_its_agent_longer_each_time` among them |
| 4 | A change of the day ends no rest | 4 | `work::test_a_change_of_the_day_of_utc_ends_every_rest` |
| 5 | A line cut at 301 characters | 4 | `work::test_every_line_is_one_line_of_at_most_300_characters` |
| 6 | The day's figure counts a failed and an open attempt at nothing | 5 | Four tests of `work`, `test_the_days_figure_counts_what_the_ledger_counts_for_today` among them |
| 7 | A command is called while something under a cent is left | 5 | `work::test_with_less_than_a_cent_left_no_model_is_called_and_nobody_rests` |
| 8 | Where two endings hold, the last gives the code | 5 | `work::test_where_two_endings_hold_the_first_gives_the_code_and_the_agent_rests_once`, alone |
| 9 | What is left of the day rounded up to a cent | 5 | Three tests of `work` |
| 10 | The real workflow leaves its first agent out | 19 | The replay's test and the one pass's test |
| 11 | The real workflow exchanges its first two agents | 19 | The same two |
| 12 | An activity is tried twice | 18 | `temporal::test_an_activity_that_times_out_is_lost_tried_once_and_the_pass_goes_on` |
| 13 | The spec's first order of a stop: the schedule paused before the worker is shut down | 8 | `temporal::test_a_command_that_ends_at_the_moment_of_the_sign_is_followed_by_no_step` and `::test_told_to_stop_while_a_command_runs_the_worker_finishes_it_and_ends_well` |
| 14 | A stopping worker ends the schedule whichever queue it names | 22 | Both cases of `temporal::test_a_second_worker_takes_the_schedule_and_the_first_ones_stop_leaves_it` |
| 15 | A stopping worker does not delete its schedule | 8 | Five tests of `temporal`, each at `nothing_is_left` |
| 16 | The schedule keeps one pass waiting where it should skip | 16 | The schedule's test |
| 17 | An exception of the step's function leaves the activity | 17, 18 | `temporal::test_a_step_that_raises_what_it_should_have_caught_is_lost_and_not_failed` |
| 18 | A pass is started with the worker's batch as a third argument | 17 | The one pass's test, the schedule's test and the history's test |
| 19 | A starting worker leaves a scheduled pass that a deleted schedule left | 8 | `temporal::test_a_worker_ends_what_an_earlier_worker_of_its_company_left` |
| 20 | The one pass of `--once` started with no execution timeout | 7 | The one pass's test |
| 21 | A lost step is no trouble for the ending of `--once` | 7 | Three tests of `temporal` |
| 22 | The worker says at every asking that Temporal gives no answer | 14 | `temporal::test_a_server_that_gives_no_answer_is_asked_again_and_said_once` |
| 23 | A hosted copy is refused only after its arguments | 9 | Three cases of `command::test_a_hosted_copy_runs_no_work_by_itself` and the test of the imports |
| 24 | A real model is taken with no limit for the day | 5 | `command::test_a_real_model_needs_a_limit_for_the_day_its_own_setting_and_a_key` |
| 25 | With the stand-in no agent is left out | 11 | Four tests of `command` |
| 26 | A database that gives no answer is not asked again | 14 | `command::test_a_database_that_gives_no_answer_is_asked_again_and_said_once` |
| 27 | A batch of up to five hundred is taken | 1 | The five cases of `--batch` |
| 28 | One recipe stops the server before the worker | 21 | `stack::test_every_recipe_that_touches_the_database_stops_a_worker_first` |
| 29 | The gate's script stands one line later | 21 | `stack::test_the_gates_script_of_the_worker_stands_after_the_worlds_load` |
| 30 | `make up` starts Temporal's server | 21 | `stack::test_only_work_and_work_server_start_the_two_services` |
| 31 | The worker's service is started again by itself | 21 | `stack::test_the_compose_file_holds_the_two_services_under_their_profile` |
| 32 | Temporal's gRPC port is published | 21 | The same |
| 33 | The Compose file runs another tag than the image's binary | 20 | The same, and `stack::test_the_versions_are_pinned_and_the_two_tags_are_one` |

**What the breaks found beside what they were made for.** The second, as first made, did not fail: the run hung, since a test that failed while a worker ran beside it never ended ("Where the code … was not what the spec said", 11). Break 18 hung the same way where a test waited for a pass with no limit. Both were made again once the tests ended their workers and waited with a limit: the second failed in 8 seconds, the eighteenth in 91, three tests each at their limit of thirty.

## The gates

**Passed, on `9f54bde`**, started on 2026-12-03 at 03:07 of the laptop's clock, from a clean state, with `ANTHROPIC_API_KEY` exported empty and nothing else exported, the tree committed and no part running, by a script of the builder's under `var/s2/` that runs the seven steps one after another and stops at the first that fails. Each step ended 0, at its first start: no gate was started before this one.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 4 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 59 |
| `make up` | 0 | 21 |
| `make check` | 0 | 2,626 |
| `make check-prod` | 0 | 231 |
| `make down` | 0 | 4 |

| | This branch | `main` |
|---|---|---|
| The server's tests | `server tests: 4728 collected, 4678 passed side by side, 50 passed one after another` | 4,570 collected, 4,529 and 41 |
| Side by side, as pytest timed it | 1,586.13 seconds, in 4 workers; the 50 after them in 67.17; `test_server: 1677 seconds` | 1,714.89; 60.86; `test_server: 1818 seconds` |
| Vitest | 1,492 tests in 98 files, in 18.30 seconds | 1,492 in 98 |
| The browser files, the gate's first run | 113 passed, in 2.8 minutes | 113 |
| The close desk's own file | 1 passed, in 3.1 seconds | 1 |
| The Inspection agent's own file | 9 passed, in 13.9 seconds | 9 |
| The owners' emails' own file | 7 passed, in 8.4 seconds | 7 |
| Three more kinds' own file | 7 passed, in 10.8 seconds | 7 |
| The Owner reply agent's own file | 11 passed, in 10.0 seconds | 11 |
| The inbox's own file | 1 passed, in 3.6 seconds | 1 |
| Photographs in `var/look/` | 118 | 118 |
| `scripts/check_work.sh` | "the worker carried out 1 passes with nothing to do, stopped with exit 0 and left no schedule, no workflow, no container and no audit entry" | none |
| `make check-prod`, the three loads | "all 77 steps ran", gaining 27,271, 28 and 0 audit entries; the refusal of `manage.py work` held; the browser's 2 tests passed | 77 steps, 27,271, 28 and 0 |

`main`'s counts are the job's own; its seconds are the ones the progress file of the piece before records for its gate on `59cad40`. `main` was not run here. The 158 tests more are the piece's: 149 side by side and 9 one after another.

No test failed in the gate, so none was run again. After it `git status` named nothing, the head was `9f54bde`, and no container of the project was left, a worker's, a Temporal server's and the `-prod` stack's among them. The three volumes of the project stay, Temporal's among them, until `make reset`. The two commits after the gates hold this file and change nothing else.

**Criterion 23's other half**, the network cut for `make test`'s containers, was shown before the gates, on `dfa80ee`, whose code is the gate's: "Whole runs before the gates".

### Seconds gained, and the images

On the founder's laptop, each figure once. Two runs of one tree differ here by minutes: the same server tests side by side took 1,824 seconds in the builder's whole run by hand, 1,673 with the network cut and 1,586 in the gate, so a whole of this branch cannot be held against a whole of `main` of another day. What the piece adds is told from its own parts.

| | `main` | This branch | Gained |
|---|---|---|---|
| `make check`, whole | 2,803 | 2,626 | none that the wholes can tell: the gate was 177 seconds shorter than `main`'s |
| `make test`, its server's part, by `test_server`'s own line | 1,818 | 1,677 in the gate; 1,749 with the network cut; 1,913 by hand | none that the wholes can tell |
| The 149 new tests side by side, by the gate's own record of each test | none | 90.8 seconds of tests, in four workers: `test_work_temporal.py` 45.0, `test_work.py` 20.2, the four commands' new tests 17.5, `test_work_command.py` 4.2, `test_work_temporal_commit.py` 3.5, `test_work_stack.py` 0.4 | about 25 to 45 seconds of the wall clock, the first if the files are spread evenly and the second since one file runs in one worker |
| The tests one after another | 60.86, for 41 | 67.17, for 50 | about 6, of which the 9 new tests are 7.3 |
| Vitest, by its own line | 19.27 | 18.30 | none: no test of the screens was added |
| `scripts/check_work.sh` | none | 35 by hand on the full world | about 35 |
| The three lines that stop a worker, at the head of each recipe the gate runs | none | not timed apart | a few seconds in all: each is a Compose command that finds nothing to stop |
| `make check-prod`, whole | 232 | 231 | none that can be told: one container more, for the refusal's line |

So `make test` gained under a minute, `make check` about a minute and a quarter with its new script, and `make check-prod` nothing that two runs do not differ by. The two servers the tests start, one for each of two files, each started in about a tenth of a second.

| Image | Before, on `9a19349` | After, on `9f54bde` | Gained |
|---|---|---|---|
| `server`, of which `tools` and `worker` are builds of the same file | 914,150,113 bytes (914 MB) | 1,211,216,144 bytes (1.21 GB) | 297 MB: the CLI's binary is 117 MB of it, and the SDK with the three packages it needs the rest |
| The production image | 606,052,730 bytes (606 MB) | 759,023,834 bytes (759 MB) | 153 MB: the SDK with its three packages, installed and never imported; the binary is not in it |

## The gate's script, by hand, and the worker on the loaded world

On `dfa80ee`, after `scripts/check_full_world.sh` had loaded the full world (exit 0 in 121 seconds):

- **`scripts/check_work.sh`**: exit 0 in 35 seconds, at its first try on the full world. Its last line: "check_work: the worker carried out 1 passes with nothing to do, stopped with exit 0 and left no schedule, no workflow, no container and no audit entry". Before that, on the small world, a first try had failed and shown two things, both put right before the script was committed: `make work SCALE=small` started the worker on the full world's folder ("Where the code … was not what the spec said", 13), and the script waited out its two minutes though the worker had ended at once with its refusal (decision log, 26).
- **`make work`**, with nothing after it: the stand-in on the loaded world. The worker's lines, whole:

  ```
  work: owner_reply is not run: its command refuses the stand-in
  work: company <id>; agents close, invoice, lender, report, inspection; model stand-in; every 15 seconds
  work: close: 0 associations: 0 months prepared, 0 logged as needing a person, 0 passed over
  work: invoice: no email to code
  work: lender: no questionnaire to draft
  work: report: no month to draft
  work: inspection: no photograph to read
  work: inspection: 0 violations not closed: 0 closings proposed, 0 passed over
  ```

  and nothing more for the two minutes it ran: the world as that script leaves it has no ledger yet. Then the first line of `make work-stop`: the container ended with 0, its last line `work: stopped after 8 passes`, Temporal's CLI listed no schedule and counted no running workflow, and `make work-stop` removed both containers. Temporal's volume stayed, as it should until `make reset`.

No thing was taken in while that worker ran: that a thing which arrives is handled by the next pass is shown by the tests that commit, and was not tried by hand in a browser.

## The look at Temporal's UI

Looked at once, on 2026-12-03, with that worker running on the loaded full world. The UI was photographed from a container of the `e2e` service, with Playwright's own `screenshot` command pointed at `http://temporal:8233` inside the Compose network, into `var/s2/ui/`, which git ignores; the builder read the four pictures. Nothing of the project ran on the host.

- **Schedules**: one schedule, `work-<the company's id>`, marked RUNNING, of the workflow type `AgentsPass`, with its recent runs fifteen seconds apart and its next five times at :45, :00, :15, :30 and :45 of the clock, and "Every 15 second(s)".
- **The schedule's own page**: its workflow input, the list `"close", "invoice", "lender", "report", "inspection"` and the number 7200, and nothing else; Overlap Policy "Skip"; Catchup Window Policy "1 minute"; Pause on Failure "False"; Notes "None"; "Every 15 second(s) offset by 0 second(s)"; its runs each COMPLETED.
- **Workflows**: three passes, each COMPLETED, each `work-<the company's id>-pass-<its time>`. The oldest, of 11:04:45, was the pass of the worker the gate's script had run just before, which the server's volume kept; the two after it, of 11:05:15 and 11:05:30, were this worker's.
- **One pass's page**, that of 11:05:15: COMPLETED in 180 milliseconds, "Workflow Timeout 1 day", "Scheduled By" the schedule, SDK "Python 1.37.0"; its input the five names and 7200, its result the five names each with `returned`; and 35 events: for each agent an activity of the type `call_agent`, scheduled, started with "Attempt 1" and completed with the result `"returned"`. The worker's identity stands there as its process's number and its container's host name. No line of a command stands anywhere on it.

The UI asked for no sign-in, and offers "Start Workflow", "Create Schedule", "Pause" and "Reset" to whoever reaches it, as the spec's known limits say.

## The round before the merge

Asked for by the founder's session on 2026-12-03, on `e747872`, after two fresh readers, its own reading of the four modules and its own 30 breaks, of which 26 were caught: seven places where a criterion's test passed with the code broken (A1 to A7), and four small faults of the code (B1 to B4). Nine things it had seen were to stay as they are and are its to record as known limits at the merge. The commits are `dc23206`, `9be1fd6`, `7f7a082`, `25a4ff2`, `26653c5` and `35fbb24`. The builder's choices in it are items 34 to 42 of the decision log.

Until the stack was the builder's, nothing was run: the tests and the changes were written with the file tools while the founder's session ran its own breaks on the project's test database. Each break below was then made in a copy of the tree under `var/s2/breaks/d/`, one file at a time, and the copy was the tree's again afterwards, by `diff` over the whole of it.

### The tests (A1 to A7)

| | What the test did not hold | What holds it now | The break, in the copy, and how it failed |
|---|---|---|---|
| A1 | Criterion 22: that the first one's stop leaves the second one's pass. No pass of the second was open when the first stopped | `temporal::test_a_second_worker_takes_the_schedule_and_the_first_ones_stop_leaves_it`, both cases: a step of the second is held open across the first one's stop; the server then says of that pass that it runs, its history holds no event that ends it, its step still waits, and, let go, it is carried out to its result | The stop ends the passes the schedule's description names, whichever queue the schedule names: both cases fail, `TERMINATED == RUNNING`, and no other test of the file does. The stop lists by `WorkflowType = 'AgentsPass'` in the place of its own queue: both cases fail the same way, beside the test of what an earlier worker left, which caught it before |
| A2 | Criterion 21: a line `$(MAKE) work` at a line's start or after a space, a prerequisite, `up -d temporal` with no profile, and a target whose name is not of lower-case letters, digits and hyphens | `stack::test_only_work_and_work_server_start_the_two_services`, on a reading of the Makefile that takes every rule, whatever its target's name, and fails on a line it does not know: no recipe but the two calls make for `work` or `work-server`; no target but `work` is made after either; no line but `work-stop`'s three names `worker` or `temporal`; a recipe names only the profiles it named; the first target is `build` | `$(MAKE) work` at the end of `up`: fails at the goals of that line. `up: build work`: fails at what `up` is made after. `$(COMPOSE) up -d temporal` in `up`: fails at the word. A target `Up_and.work` that brings the worker up: fails at its line. And a fifth the builder found: a recipe's line after a comment, `$(MAKE) work-server` in `up`, which the reading before took no notice of, since it ended a recipe at a comment where make does not: fails at the goals of that line |
| A3 | Criterion 8: "before its own first pass". The later worker's schedule was never due, so that no step had been called held whatever the order | `temporal::test_a_worker_ends_what_an_earlier_worker_of_its_company_left`: the later worker's schedule is due every second and its first step is held; its `create_schedule` is the test's, which makes the schedule and returns only once the test has looked. At the call of that step the earlier schedule's open pass and the pass a deleted schedule left are terminated, with the one reason, and the schedule the server holds is for the later worker's queue, with that step's pass as its one running pass | The list-and-terminate of the passes a deleted schedule left, moved to after `create_schedule`: fails at the call of the first step, the left pass `RUNNING == TERMINATED` |
| A4 | Criterion 17 and worker rule 7: only three passes made with `--once` were searched | (a) and (b) `temporal::test_a_schedule_and_a_pass_it_started_hold_names_codes_and_the_number_alone`: the schedule as the server describes it, read whole, holds two payloads, the action's two arguments, no memo, no search attribute and no note; the history of a pass that schedule started holds no memo, no header, the server's own two search attributes by their names, `TemporalScheduledById` with the schedule's id and `TemporalScheduledStartTime`, and no payload that is no name, code or number. (c) `ended_by_a_worker`, in the five tests that end a pass: the terminated event holds the one reason and no details | `memo={"batch": self.work.batch}` on the schedule's action: fails at the schedule's payloads, three where two are held; with that one assertion taken out of the copy's test, it fails at the pass's memo, so each half holds it by itself. `terminate("a line of a command", reason=ENDED_BY_A_WORKER)`: five tests fail, each at the details, which hold the line |
| A5 | "Whether an agent rests is asked before the day's figure": no test had a resting agent whose ledger could not be read, or with less than a cent left | `work::test_whether_an_agent_rests_is_asked_before_the_days_figure`, two cases: the code is `resting` three times, nothing is printed, the rest is the same, the day's limit is not noted as said and no command is called; once the rest is over the same ledger gives its own code and line | The rest's check moved below the reading of the day's figure: `ledger_unreadable == resting` and `day_limit == resting`, and the 36 tests that were there pass |
| A6 | Tests that could fail or hang by chance | `nothing_is_left` waits, with the limit, for the server's own description to say that the schedule is not there, and every other asking of a schedule goes to its description (`has_a_schedule`); the schedule's test takes its one pass from the description and waits for the list. The test of the command on a server puts a limit of a minute around what the command carries out. The two child processes of the command's tests end at two minutes. The SDK worker that raises is held to one worker, shut down. The timeout's test no longer claims a search for a name nothing prints | A pass that never ends, by a third argument: the test of the command fails with `TimeoutError` after 61 seconds, where it waited up to a day before |
| A7 | That the company's row is read inside its fence: the rolled-back test's own transaction was fenced to that company already | `command::test_the_companys_row_is_read_inside_its_fence`: the test fences its transaction to no company and to another, holds that the row is then not seen, and that the reading finds it all the same. And the test of the command on a server asserts the worker's first lines and its last before it reads what the pass did | `set_company(company_id)` taken out of `company_is_there`: the first fails at the reading, `False is True`; the second at the worker's lines, with `work: no company <id> in this database` in the place of the two it starts with |

### The code (B1 to B4)

| | The fault | The change | Its test, and the break |
|---|---|---|---|
| B1 | `scripts/check_work.sh` left the worker and Temporal's server running where it failed after `make work`, and read the empty output of a listing that failed as "none" | A trap for the script's exit, set before `make work`, with an interrupt and a termination led to it: where the exit is not 0 and the services were started, it shows the worker's log and tries each of the three lines of `make work-stop`, and exits with the status the check ended with. What `containers` lists is taken in an assignment whose failure ends the check | `stack::test_the_gates_script_stops_what_it_started_where_it_fails`, which reads the script. The trap's line taken out: fails. The failing path itself, by hand, below |
| B2 | Four refusals of `manage.py work` were tracebacks, and `--max-usd-a-day` took whatever `Decimal` takes | `whole_number` refuses a text longer than the digits of its largest value; `--max-usd-a-day` is checked as text, one to seven ASCII digits and then, where there are cents, a point and one or two, before `dollars_to_micro` reads it; an `OSError` of `--dir` is `work: --dir: <folder>/id-map.json cannot be read (<the error's class>)`; and the `--max-usd` of `code_invoice_emails`, `draft_lender_questionnaires` and `draft_board_reports` refuses an overflow as `--max-usd: '<text>' is not an amount in dollars`. `read_inspection_photographs` is as it was | `command::test_a_text_too_long_for_its_number_is_refused_before_it_is_read_as_one`, 15 more cases of the refusals' test, `::test_an_amount_for_the_day_is_read_where_it_is_written_as_one`, `::test_a_folder_whose_id_map_cannot_be_read_is_refused_with_one_line`, and `1e1000000` in the three commands' tests of an amount that is none. Each change taken back: `ValueError` of 4,301 digits; 14 amounts taken where they must be refused; `IsADirectoryError`; `decimal.Overflow` in each of the three |
| B3 | An `RPCError` in the look for what an earlier worker left ended without the worker's last line | `work: stopped after 0 passes` is printed there, before the `CommandError` | `temporal::test_a_look_for_what_was_left_that_reaches_no_server_ends_with_the_last_line`. The line taken out: fails, no line where one is held |
| B4 | Worker rule 7 held by what `call_agent` returns today, and not by the activity | The activity returns what its step returned only where that is one of the ten codes; for anything else it prints `work: <name>: lost: the step returned no code`, which does not hold what was returned, and returns `lost` | `temporal::test_a_step_that_returns_no_code_is_lost_and_what_it_returned_goes_nowhere`: a text that holds the made-up name, a value that is no text, and nothing. The check taken out: fails at the history, which holds the text. A value that is no text, handed on, fails the workflow's task, and such a test by its limit: so the text is returned in a pass of its own, whose history is read first |

**B2, before anything was changed.** The founder's session asked for each to be run before the change. The stack was not the builder's then, so each was run afterwards on a copy of the tree at `e747872`, under `var/s2/before/`, by a scratch script that calls `manage.py` as a child process, and then on the working tree. On `e747872` all four were as the founder's session wrote: `--interval` and `--batch` of 4,301 digits a `ValueError` ("Exceeds the limit (4300 digits) for integer string conversion"), `--max-usd-a-day 1e1000000` a `decimal.Overflow`, `--dir` whose `id-map.json` is a folder an `IsADirectoryError`, and `1e1`, ` 5`, a full-width five, `1_0`, `+5`, `12345678` and `5.000` each taken, as far as the line that the key is not set. The three commands' `--max-usd 1e1000000` was a `decimal.Overflow`. On the working tree each is one line of a `CommandError`.

**B1, the failing path by hand.** Two scratch copies of the script under `var/s2/`, each with the tree as its folder, in the builder's own project, on the world the founder's session's gate had loaded. The first is made to fail, with `exit 7`, once the worker has said its two lines: it printed its line, then "check_work: failed with exit 7: the worker's log follows, and both services are stopped", the worker's two lines, stopped the worker and then the server, removed both, and exited 7; no container of either service was left, and `db`, `server` and `web` ran on. The second lists the containers with a Compose file that is not there: "check_work: the containers of worker and of temporal could not be listed", exit 1, before anything was started. Also seen: `docker compose ps -aq` of the two services exits 0 with nothing where neither has a container, so the check's first step passes as before, and it exits 0 with nothing for a service the file does not hold as well.

### What was not as the founder's session wrote it, and what was seen beside

1. **A1's first break** is caught by the two workers' test as well, in both cases, and not only by the test of what an earlier worker left.
2. **A4 (c)**: the builder's break failed five tests at the details, and none with "schedule not found".
3. **A2 has a fifth hole**, closed with the four: the reading of the Makefile ended a recipe at a comment and at a blank line, where make does not, so a recipe's line after one was read by no test.
4. **A6, one more**: the schedule's test asserted at once that the server's list named one pass on the queue. It takes the pass from the schedule's description now, and waits for the list.
5. **B4**: `lost` is among the codes a step's function may return, since the tests' own steps script it; a step's function of the product returns the nine.
6. **Seen in B2's runs, and not changed**: a `--max-usd` of some thousands of digits with no exponent is read by `dollars_to_micro`, which rounds it, and is taken by the three commands as a limit, with no refusal and no traceback; and `read_inspection_photographs --company` for a company that is not there ends in the traceback of a foreign key, with any amount. Neither is the worker's: it writes `--max-usd` itself, with two decimals, and reads its company's row before it calls a command.

### What could not be done as written

One thing: B2's "check each by running it before you change anything". The changes were written while nothing could be run; the check was made afterwards on a copy of `e747872`, as above.

### Counts

The round adds 24 tests to the server's: 18 in `test_work_command.py` (15 cases and 3 tests), 3 in `test_work_temporal.py`, 2 in `test_work.py` and 1 in `test_work_stack.py`. No test was taken away, and no test of `main` was touched. The breaks of the round are 22: A1 two, A2 five, A3 one, A4 two, A5 one, A6 one, A7 one, B1 one, B2 six, in two runs, B3 one; and B4 one, made twice, since its first run failed the test by its limit and not by the history, which is why the text is now returned in a pass of its own.

### The server's whole suite, once, before the gates

On `35fbb24`, by hand, after `scripts/test_db.sh 4`: ruff, the format check and mypy over the whole server, then `scripts/test_server.sh 4`. Exit 0 at its first try: `server tests: 4752 collected, 4702 passed side by side, 50 passed one after another`, side by side in 1,622 seconds as pytest timed it, the 50 after them in 66, `test_server: 1698 seconds`. No test failed, so none was run again. Before it, `test_work_temporal.py` was run three times in a row by itself, to see the new tests' timing hold: 36 passed each time, in 49.5 to 49.8 seconds.

### The gates, again

**Passed, on `2e6b80b`**, started on 2026-12-03 at 05:54 of the laptop's clock, from a clean state, exactly as the brief has them and by the same script as the first time, with `ANTHROPIC_API_KEY` exported empty, the tree committed and the stack as the founder's session left it. Each step ended 0, at its first start.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 4 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 31 |
| `make up` | 0 | 21 |
| `make check` | 0 | 2,617 |
| `make check-prod` | 0 | 230 |
| `make down` | 0 | 4 |

| | This gate | The first gate, on `9f54bde` |
|---|---|---|
| The server's tests | `server tests: 4752 collected, 4702 passed side by side, 50 passed one after another` | 4,728, 4,678 and 50 |
| Side by side, as pytest timed it | 1,571.08 seconds, in 4 workers; the 50 after them in 66.50; `test_server: 1661 seconds` | 1,586.13; 67.17; 1,677 |
| Vitest | 1,492 tests in 98 files | the same |
| The seven browser runs | 113, 1, 9, 7, 7, 11 and 1 passed | the same |
| Photographs in `var/look/` | 118 | 118 |
| `scripts/check_work.sh` | "the worker carried out 1 passes with nothing to do, stopped with exit 0 and left no schedule, no workflow, no container and no audit entry" | the same |
| `make check-prod`, the three loads | "all 77 steps ran", gaining 27,271, 28 and 0 audit entries; the refusal of `manage.py work` held; the browser's 2 tests passed | the same |

No test failed in the gate, so none was run again. **One warning stood in the side-by-side run, and is no failure**: in `test_a_command_that_ends_at_the_moment_of_the_sign_is_followed_by_no_step`, which this round did not change, the SDK's own `UserWarning: Cannot find activity to cancel for token …`, from `temporalio/worker/_activity.py`. A pass was terminated at the moment its activity ended, and the server's word that the activity is cancelled reached a worker that no longer held it. It was in neither the first gate nor the whole run by hand: it comes by the moment. It is of a kind with the line the SDK's core writes where an activity ends after its pass was terminated ("The first hand-back").

After the gate `git status` named nothing, the head was `2e6b80b`, and no container of the project or of its `-prod` one was left, a worker's and a Temporal server's among them. The three volumes stay. The commit after this gate holds this file and changes nothing else.

## Proposed text

The builder changes neither `CLAUDE.md` nor a spec. What follows is for the founder's session, fitted to `CLAUDE.md` as this branch has it.

### For the spec, at the merge

1. **The order of a stop**, in the place of step 5 of "What the worker does with Temporal", as the founder's session decided it ("Stops", 1), with the two sentences of "Known limits" proposed there.
2. **`make work`** hands Compose `SEED` and `SCALE` on its line beside `WORK_ARGS`.
3. **Criterion 6** holds a run to what the guard counts, a settled call at its cost, and not to the sum of its reservations ("Where the code … was not what the spec said", 6).
4. **The company's row** is read in a thread of its own (the same, 8).
5. **"Every `--interval` seconds"** is by the clock, at whole multiples of the interval from 1970, and the first pass comes up to an interval after the worker starts (the same, 9).
6. **Known limits, three more**: a workflow's task that fails is tried again without end, so a pass that is handed what its workflow does not take stays open up to its day (10); the step's thread keeps its last command's database session, idle, between two passes (12); and with the stand-in a photograph that waits and is passed over has the Inspection agent's command read the world's two files at every pass (14).
7. **One case stays at a stop**: a step whose task the worker had been handed when the sign came is carried out and finished ("Stops", 1).
8. **From the round before the merge**: how `--max-usd-a-day`, `--interval` and `--batch` are written, the line of a `--dir` whose file cannot be read, and the three commands' line for a `--max-usd` too large (B2); the worker's last line where its look for what was left reaches no server (B3); that an activity hands on a code of the ten and nothing else, by its own check (B4); and that the gate's script stops what it started where it fails (B1).

### For `CLAUDE.md`: the sentences that change

1. **Stack**, a fifth line after "Hosted demo": "- Work that starts by itself, on the laptop alone: Temporal's server for development, the image `temporalio/temporal:1.10.1`, and one worker, `manage.py work`, on the SDK `temporalio` 1.37.0, as the Compose services `temporal` and `worker` under the profile `work`. The hosted demo runs neither."
2. "There is no job queue. Do not add one inside a task." becomes, as the spec has it: "Work that starts by itself is a Temporal schedule and one worker, on the laptop alone, and nothing is stored about work to do (`docs/specs/s2-work-on-temporal.md`). Do not add another queue inside a task."
3. In the paragraph of the specs, after the sentence on `docs/specs/c1-agents-in-view-and-small-repairs.md`: "Work that starts by itself is `docs/specs/s2-work-on-temporal.md`: a Temporal schedule starts a pass every few seconds, a short workflow whose steps call each agent's own command, and one command, `manage.py work`, runs the worker that carries the passes out. Nothing is stored about work to do, no runner and no page changed, and every agent still proposes and no more. `docs/specs/s1-work-that-starts-by-itself.md`, which it takes the place of, was not built."
4. "A second worktree changes `COMPOSE_PROJECT_NAME` and the four ports, `HA_PROD_PORT` among them." becomes "… and the five ports, `HA_PROD_PORT` and `HA_TEMPORAL_UI_PORT` among them. Compose stops without `HA_TEMPORAL_UI_PORT`: a checkout whose `.env` was copied before this piece gains the line."
5. "`ANTHROPIC_API_KEY` stays empty in `.env` unless the eval of one of the five agents is to be run; nothing else needs it, and with it empty nothing can call a model." becomes "… unless the eval of one of the five agents is to be run, or a worker is to run with each agent's own model (`make work WORK_ARGS=\"--max-usd-a-day 5\"`); nothing else needs it, and with it empty nothing can call a model."
6. In the row of `make eval-invoice-agent`, "Only this target, `make eval-lender-agent`, `make eval-report-agent`, `make eval-inspection-agent` and `make eval-owner-reply-agent` call a model." gains: "`make work` calls one only where `WORK_ARGS` names a limit for the day and not the stand-in."

### For `CLAUDE.md`: the rows of the table

- `make build`: "Builds the `server`, `tools`, `worker` and `web` images."
- `make up`: "Stops a worker and its Temporal server, if either runs, and removes their containers. Then starts `db`, applies migrations as the owner role, then starts `server` and `web` and waits until all three are healthy. It starts no worker."
- `make down`: "Stops a worker and its Temporal server first, then stops the containers and keeps the database volume and Temporal's."
- `make reset`: "Stops a worker and its Temporal server first, then stops the containers and discards the database, `node_modules` and Temporal's volumes."
- `make check`, at its head: "The merge gate: stops a worker and its Temporal server, then `make types`, …, then `scripts/check_full_world.sh`, then `scripts/check_work.sh`, then `scripts/check_month_close.sh`, …". And one sentence after the one on `scripts/check_vendor_records.sh`: "`scripts/check_work.sh` runs after the first script and before the second, and is given no number either, so that the ordinals of this row and the first four scripts of hosting rule 4 stay what they were: it starts Temporal's server for development and the worker with `make work`, with the stand-in and the invoice agent alone, on a company that holds no email; reads the line the worker starts with and the invoice agent's line for nothing to do; reads with Temporal's own CLI that the company's schedule is there and that a pass has completed; stops the worker, whose container must end with 0 and whose last line says after how many passes it stopped; reads that no schedule and no running workflow is left; stops the server and removes both containers; and reads that the company's audit entries are as many as before. Where it fails once it has started the two, it shows the worker's log and stops and removes both." And at the row's end, after "two were approved, three rejected and two wait": "No worker and no Temporal server is left running."
- `make check-prod`: after "and reads that they take in no photograph from a person;" one clause: "reads that `manage.py work` exits 1 there with the line that a hosted copy runs no work by itself, in a container with no database and no Temporal server;".
- Three new rows, after `make reset`:
  - `make work WORK_ARGS="--max-usd-a-day 5"`: "Runs `make build`, starts Temporal's server for development and waits until it is healthy, and then starts the worker, `manage.py work`, on the world `make load-world` loaded (`SEED` and `SCALE` name its folder, 1 and full unless given). Without `WORK_ARGS` the worker runs with the stand-in, which calls nothing: the Owner reply agent is then not run. With `WORK_ARGS=\"--max-usd-a-day N\"` each agent's own command calls its own model and spends money, up to N dollars a day of UTC by the spend ledger: it needs `ANTHROPIC_API_KEY` in `.env`, and its commands append to their agents' tracked records, so it is for a checkout that is not gated. `docker compose logs -f worker` shows what each pass did; Temporal's own UI, on the laptop's own address at the port `HA_TEMPORAL_UI_PORT` names, shows the schedule and each pass with its steps, and asks for no sign-in."
  - `make work-server`: "Starts Temporal's server for development alone and waits until it is healthy. It is what `manage.py work --once`, run by hand, needs."
  - `make work-stop`: "Stops the worker, which finishes the command in hand, ends its schedule and its pass and exits 0; then stops Temporal's server; then removes both containers. Temporal's volume is kept until `make reset`."

**How the two sentences then read.** The ordinals of the row of `make check` stand: "The first script wipes the development database …", "The second replays …" and so on to the eighth, since `scripts/check_work.sh` is given no number, as `scripts/check_vendor_records.sh` was given none. Hosting rule 4 stands word for word: "the commands that leave data in the first four scripts of `make check`" are still those of `check_full_world.sh`, `check_month_close.sh`, `check_invoice_inbox.sh` and `check_documents.sh`, and `scripts/check_work.sh`, which stands second among the gate's lines, leaves no data and adds no step to the demo.

### For `CLAUDE.md`: "Worker rules", after "Work rules"

The eleven of the spec, fitted to what was built. Rules 1 to 4, 7, 8 and 11 are the spec's own words. Three gain something from the build: rule 5 its clause on the command's own import, rule 6 the place that holds the list of the targets, and rule 9 its last sentence, on a workflow's argument. Rule 10 stands as written, by the founder's session's word, with the order of a stop said in a sentence after it. A twelfth is the builder's, for whoever adds a test with a server.

1. Work that starts by itself is a Temporal schedule that starts a pass, and one command, `manage.py work`, that runs the worker which carries a pass out by calling each agent's own command. Nothing is stored about work to do, in the product's tables or in Temporal: what waits is what each agent's rule says when it is asked.
2. The worker changes no rule of a run. A new agent's runs start by themselves once its command is one more row of `AGENTS` of `server/agents/work.py`, and by nothing else. A command the worker calls with a real model takes `--max-usd`.
3. The worker starts runs and carries nothing out. Every agent proposes and no more, as before.
4. A real model is called by the worker only with `--max-usd-a-day`. The day's figure is the spend ledger's, by the day of UTC, and what is left of it is each command's own limit, which the guard holds. A failed call keeps its reservation, and an agent whose command met trouble rests. Its commands write to their agents' tracked records, so it runs in a checkout that is not gated.
5. A hosted copy runs no worker and no Temporal server, and the command refuses to start under `HA_HTTPS=1`. The app imports nothing of `temporalio`, and neither does the command before it has refused. Whoever wants either there settles first how a pass and a release are kept apart.
6. `make up`, `make down`, `make reset` and `make check` stop a worker and its server first, and so does every make target that writes to the development database: `server/agents/tests/test_work_stack.py` holds the list, and whoever adds such a target adds it there. A person stops them before a command that writes to that database, or a browser file, is run by hand. One script of the gate, right after the world is loaded, starts both with a worker that has nothing to do, reads its lines and the schedule, and stops them, also where it fails.
7. Temporal is handed names, codes and the number of a timeout, and nothing else: the names of `AGENTS` and the codes of an ending. A command's lines and an error's text go to the worker's output alone, and an activity raises nothing and returns nothing but a code: where its step's function failed, or returned anything that is no code, it returns `lost`, by the activity's own check. Whoever adds a workflow keeps it so, ids and codes and never a text, a figure or a person's name, and a test searches a whole history as text. A step calls a command only for an agent its own worker runs, whatever name it is handed.
8. An activity is tried once and nothing is thrown into one that runs. What is tried again is tried by a later pass, after its agent's rest.
9. A workflow's file imports `temporalio` and the standard library alone. Its steps are changed only behind `workflow.patched` or with a new recorded history beside the old, and a test replays every recorded history. A replay holds which activities a workflow calls, by type and id, and in which order, and nothing of their arguments or timeouts: an activity's id is the name of what it is called for. A workflow's argument that may be of any kind is typed `Any`: the SDK fails the workflow's task on a value its hint does not take, and the server tries that task again without end.
10. A worker's task queue is its process's own, so no pass is carried on by another worker. A worker that starts ends what an earlier worker of its company left, and a worker that is told to stop ends its own pass and, where the schedule still names its queue, the schedule. At a stop the worker is shut down first, so that no step is taken after the sign, and the schedule is read, paused and deleted after.
11. The versions are pinned: `temporalio` in the lock, and the dev server by one tag, which stands in `server/Dockerfile` and in `docker-compose.yml`. The dev server makes its file's schema only for a new file: a new tag is followed by `make reset`.
12. A test that needs a Temporal server starts one for its file with `a_server` of `server/agents/tests/work_support.py`, from the image's own binary, and reaches no other. It ends every worker it started before its event loop is closed, by `play` of `test_work_temporal.py` or in the same way: a worker that is cancelled with its loop, and not stopped, can hang the run where a test should fail. It waits for nothing without a limit, and a worker that is to start no pass by itself is given the interval `NEVER_DUE`, since a schedule's times stand at whole multiples of its interval from 1970. Whether a schedule is there it asks the server's description of it, and never the server's list of the schedules, which can lag behind one that was just made or deleted.

## How the build was made

The builder wrote the four modules, the commands' arguments, the Makefile, the two scripts' parts and the tests `test_work.py` (its first 26), `test_work_command.py`, `test_work_stack.py` and `test_work_temporal.py`. Two parts, each an agent of the builder's with these rules, a copy of the test database of its own and no right to commit, wrote tests the builder then read, ran again and committed: one the tests of the four commands' arguments and the tests of an idle pass; the other `test_work_real_commit.py` and `test_work_temporal_commit.py`. Each made its own deliberate breaks in a copy of its own, and the builder made a sample of them again.

## Deviations from the spec and from the job's rules

1. **Three of the builder's own containers were stopped by hand.** A scratch run and two runs of a deliberate break hung ("Where the code … was not what the spec said", 1, 10 and 11), and each one's `tools` container outlived the shell that started it. Each time the builder read with `docker top` that the container ran his own command and stopped that one container by its name; a part's container that ran beside it was left alone.
2. **One block of tests was added to a tracked file by a shell's here-document**, and not by the file tools: the four tests of what Temporal holds, at the end of `test_work_temporal.py`. The block was the builder's own text; it was then linted, run and read as the file's other tests were, and every edit of a tracked file since was made with the file tools.
3. **One recorded file of the tree was written by a scratch script**: `server/agents/tests/histories/agents-pass-v1.json`, the history of one pass of the six agents, as `var/s2/show/record_history.py` fetched it from a test server. It is a recording and cannot be written by hand; the company's id, the queue's twelve digits and the worker's identity in it are made up.
4. **The criterion's tests of the workflow's file and of the replay stand in the file that starts a server**, as the testing plan has it, though they need none; and the tests of an idle pass stand in `test_work.py`. The server's start is in one support module, `work_support.py`, which the two files with a server call.
5. **Existing import lines were widened**, beside the tests added: one in each of `test_inbox_commands.py`, `test_lender_runner.py` and `test_report_runner.py`, two in `test_inspection_command.py`. No existing test and no existing helper was changed.
6. **`make work` hands `SEED` and `SCALE` on its line**, beside the `WORK_ARGS` the spec names (decision log, 23).
7. **The main's seconds are not from a run of `main` here**: they are the ones the progress file of the piece before records for its gate, on this laptop.
8. **One shell command that rewrites a file was typed, and changed nothing**: a `sed -i` whose file was `/dev/null`, by a slip, while a scratch file under `var/` was meant. No file of the tree was touched by it, and none was ever rewritten by a shell command but the block of item 2.
9. **The production image was built once by hand, before the gates**, under the builder's own `-prod` project and with that name on every call, to read its size and to try the refusal's line of `scripts/check_prod.sh` before the script was committed. What it left was removed with the command the script's own comment gives, `down -v` under that project's name. No other project was touched.
10. **One part was first asked to put its tests into the wrong files**, the tests of the four commands' arguments into the files of the action layer's commands. The builder corrected it by a message before a test was written there ("Where the code … was not what the spec said", 4).
11. **The gates were run by a script of the builder's**, `var/s2/gates.sh`, which runs the brief's seven steps as they are written, one after another, and keeps each one's exit and seconds. It adds no step and takes none out.
12. **In the round before the merge, B2's refusals were run on the tree before the change only after the change was written**, on a copy of `e747872`, since nothing could be run while they were written ("The round before the merge").
13. **In that round, six breaks were made three at a time**, and not one at a time: the three of the command's own file together, and the one of each of the three commands together. Each has a test of its own, and each failed by its own test.

## Not verified

- That a worker waits for a command longer than 23 seconds at a shutdown, or the ten minutes of the container's grace: the SDK's source sets no limit, and no longer wait was tried.
- Two processes, and not two threads, for two runs at one moment and for two workers; a real model's two replies, which the tests stand in for with a reply that differs by one output token; how far the two threads' steps overlap.
- The three unique keys of the agents' tables, which neither the invoice nor the lender runner reaches: taking one away needs a migration, which this piece does not have.
- A real model: nothing here called one. With a real model the tests answer from canned replies, and no worker was run with a key. What a day's limit does to a provider's real bill is not shown.
- A worker that is killed, and not stopped: the tests stand in for what it leaves, a schedule and an open pass on a queue nobody asks, and no process was killed.
- The numbers of an idle pass outside a test's one transaction, and for any shape of association but those named.
- The step whose task the worker had been handed at the sign: seen in a scratch run, held by no test.
- Of the four things that must hold whatever else, each has its test: nothing carried out that was not before (every agent's own command and runner, unchanged, and the pass's tests read proposals alone); no model without a key and no reservation past what was left (`command` and `work`); a hosted copy (`command`, `scripts/check_prod.sh`); the product's tables (`commit`); and what Temporal is handed (`temporal`). None is without a test.

## Merged

The piece was merged into `main` on 2026-12-03, as `8dbb9d8`, by the founder's session, on the founder's own word of that day. Before it, the founder's session's checks: its own gate from a clean state on the head `ec3b2f8`, each step exit 0; deliberate breaks of its own, 30 on `e747872` and 47 on the head, the second every one caught; two fresh readings, one of the code for what must hold whatever else and one of the tests against the criteria; its own reading of the four modules, of every edit to an existing test and of the round's whole diff; the changed files held to the spec's table; and a look at a live worker on the loaded world with Temporal's own CLI.

What the founder's session settled is in the section "Settled at the merge" of the spec: the order of a stop, the two known limits that read otherwise with it, where the spec was not what could be built, how criterion 6 reads, where "Current State" was not so, the known limits the build, the readings and the runs found, the round before the merge, and the text taken into `CLAUDE.md`.

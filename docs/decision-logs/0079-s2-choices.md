# 0079: the builder's choices in S2, work that starts by itself on Temporal

Date: 2026-12-03
Decided by: the builder of `docs/specs/s2-work-on-temporal.md`, for every choice the spec left open. Each is the builder's and can be changed by the founder's session. None changes what a pass calls, what Temporal is handed, what a worker ends as it starts and stops, what a day may cost, or a file outside the spec's list: where a choice would have, it is a stop in the progress file and not an item here.

The list is kept as the build goes. Items are added at the end and never renumbered.

## The four commands

1. **The one function that builds the stand-in from a world takes lines, not a folder.** `stand_in_knowing(*files)` of `seed_photograph_readings.py` is handed the lines of one or more of a world's files of inspections. The seed has read the lines of the file it is named before it builds the model, to find its round, so a function that took a folder would read that file twice. `read_inspection_photographs` reads the folder's files with `lines_of_the_world` and hands them on. Both commands call the one function, and a test holds that they do.
2. **With `--dir`, the world's files are read only where a photograph is to be read.** The command builds its model only once it has found a photograph, as it did before this piece, so a pass with nothing to read opens no file. A folder with no `inspections.jsonl` is therefore refused when a photograph waits and not before. The other way, reading at every call, would have a worker with nothing to do read two files every fifteen seconds, and would rest the Inspection agent for up to an hour in a checkout whose world was loaded without its inspections.
3. **An amount that is none is refused whichever model was asked for**, in the three commands that gain `--max-usd`, before anything is looked for, as `read_inspection_photographs` refuses its own. With the stand-in a good amount changes nothing.

## The step

4. **The 300 characters are of the whole line the worker prints**, with `work:` and the agent's name, since the spec says "every line the worker prints is one line of at most 300 characters".
5. **Every character that is not printable is written as a space**, and not the control characters alone: a line separator and a mark that turns the reading order would break "one line" in a terminal as a control character does. The control characters are among them, so the spec's sentence holds.
6. **The lines a command printed before it failed are printed, as those of one that stopped are.** The spec says so for a `CommandError` and is silent for another exception. They say what the command did before it failed.
7. **A worker's own lines, `stopped:`, `failed:`, `rests:` and `lost:`, are printed at every call.** Only a command's lines are held to the lines of its call before.
8. **The two amounts of the line of a day's limit are rounded down to a cent**, as the `--max-usd` that is handed on is. So the line can read `4.99 of 5.00` where less than a cent is left.
9. **An attempt counts as reserved after a command was called where its time is at or after the worker's clock at the call.** With a real clock the two are never equal; with a test's clock that stands still they are, for every attempt of the command.
10. **`Work` refuses to be built where it could not hold what must hold whatever else**: with a real model, an agent that calls one and no limit for the day; with the stand-in and an agent whose command does not take it; with a name the table does not hold, a name twice, or the names out of the table's order. The command refuses each first, with its line; the state refuses again, so that no other caller can build such a worker.
11. **A blind `except` is not written, and no check is silenced.** ruff refuses `except Exception` where the handler neither raises nor logs, and the tree holds no `noqa` outside tests. The step keeps what a command raised in a small context manager, `_Ending`, and the activity in `_Lost`, as `contextlib.suppress(Exception)` is used in `agents/tracing.py` and `agents/model.py`.

## The workflow

12. **The pass's timeout is typed `Any`.** The SDK's converter refuses the hint `object` and holds a value to a narrower one: a value of another kind then fails the workflow's task, which the server tries again until the pass's own timeout of a day. With `Any` whatever the pass was started with reaches `timeout_of`, which takes a value that is no positive number as `ACTIVITY_TIMEOUT`, as the spec has it.

## The command and the worker

13. **Every "prints X and exits 1" of the spec is a `CommandError` whose one line is X**, as every refusal of an argument is. `manage.py` prints it and exits 1.
14. **The worker's last line, `work: stopped after <n> passes`, is printed whenever the worker had been started**, also before an ending with exit 1, and where the worker was told to stop before the database or Temporal gave an answer, with 0.
15. **With `--once` and a database that gives no answer the line is `work: the database gives no answer: run make up`.** The spec says that it is a refusal and gives no line; Temporal's is `work: Temporal gives no answer at <address>: run make work-server`.
16. **The lines of what is not run with the stand-in are printed before the line the worker starts with**, and both after the company's row is found, so that a start that is refused prints its one line and no other.
17. **The command imports `agents/work_temporal.py` only once it has refused a hosted copy.** So `manage.py work` on a hosted copy imports nothing of `temporalio` either, and not only the app.
18. **The words of each argument's refusal.** The spec gives their form, a line that begins `work:`, names the argument and says what is wrong with it, and the builder wrote each: they stand in `agents/management/commands/work.py` and a test holds each.
19. **`--agents` takes the names in any order and with spaces after its commas**; the pass calls them in the table's order.

## The stop, in the order the founder's session decided on 2026-12-03

The order itself is not the builder's: the worker is shut down first, and the schedule read, paused and deleted after (the progress file, "Stops", 1). Within it:

20. **The schedule is described again once it is paused, and the passes that description names as running are the ones ended.** The schedule is read once for whose it is. A pass it starts between that reading and the pause is on this worker's own queue, where no worker asks any more, and is named by the paused schedule's description, which lags behind nothing; the reading before the pause could miss it, and the list of step 3 can lag.
21. **With `--once`, a worker that is told to stop ends its one pass by its id and asks the list nothing.** Its queue never held another pass.

## The company's row

22. **The company's row is read in a thread of its own, and that thread's connection is closed after the reading.** The command catches its signals in an event loop, and Django refuses a reading in the thread of a running event loop (`SynchronousOnlyOperation`). So `read_the_company` is run with `asyncio.to_thread`, and closes the connection it opened, whatever came of the reading: the worker holds no connection of its own between two commands. A rolled-back test cannot be seen from another thread's connection, so the tests of the command hand in a reading of their own, the real reading is asked in a test's own thread, and the tests that commit show the two together.

## The Makefile, the gate's script and the production check

23. **`make work` hands `SEED` and `SCALE` to Compose on the line that starts the worker, beside `WORK_ARGS`.** The Compose file names the world's folder by `${SEED:-1}` and `${SCALE:-full}`, and every other target of the Makefile takes the two on make's command line. Seen on this laptop: `make work SCALE=small` started the worker on `seed-1-full`, since this make (GNU Make 3.81) does not put the variable into the recipe's environment with this Makefile, which sets `SCALE` for single targets. Handed on empty, Compose takes 1 and full.
24. **The recipes repeat the three lines of `work-stop`, written out**, and do not call a variable or the target: the spec says that each recipe begins with those three lines, and a test reads them as text.
25. **`reset` names the profile `work` at its `down -v`**, since the volume of a service whose profile is not named is left. The other profiles' services have no volume of their own.
26. **The gate's script stops at once where the worker's container has ended before it printed its two lines**, with the worker's log, and does not wait out its two minutes.
27. **The production check's one line is a comparison of the command's whole output and exit** with the refusal's line and `exit 1`, the command itself kept in a variable above it, and the container is run with `-T`, so that a person's terminal adds nothing to the output.
28. **`.env.example` says what the UI's port is for and that Compose stops without the line**, in three lines of comment above it.

## The tests

29. **A test with a server ends every worker it started before its event loop is closed, and waits for nothing without a limit.** `play` of `test_work_temporal.py` runs a test's coroutine and then, however it ended, lets every held step go, gives every worker the sign to stop and waits thirty seconds for it. Found by a deliberate break: a test that failed while a worker ran beside it hung, where it should have failed. `Carrier.run` was given the same care: it shuts the SDK's worker down however its passes ended.
30. **A worker of a test that is to start no pass by itself is given an interval of a hundred years**, `NEVER_DUE` of `work_support.py`. A schedule's times stand at whole multiples of its interval from 1970, so an interval of an hour is due at the top of every hour, which a test can cross.
31. **The replay is held three ways**: the recorded history replays against the real workflow; two changed copies of the workflow, in `work_pass_changed.py`, do not; and a third, which changes an activity's argument and its timeout, does, so that what a replay does not hold is shown too. The same two changes were also made to the real file in a copy, as the spec asks.
32. **The made-up person's name of the history's tests is `Quillon Ashgrove-Tarn`**, written for this project.
33. **The server's start for the tests is in one support module**, `work_support.py`, and each file that needs a server makes its own fixture of it: the test that every `start_local` names the image's binary then reads one call.

## The round before the merge (2026-12-03)

What the round was to do is the founder's session's, and so are three decisions in it: how `--max-usd-a-day` is written, that `whole_number` refuses a text longer than the digits of its largest value, and that `read_inspection_photographs` stays as it was. Within it:

34. **The line of a folder whose `id-map.json` cannot be read is `work: --dir: <folder>/id-map.json cannot be read (<the error's class>)`.** It names the file and not the error's own text, which holds the path a second time. Every `OSError` of the reading is taken so, a folder in the file's place and a file this process may not open among them.
35. **The three commands refuse a `--max-usd` they cannot reckon with in `dollars_to_micro`'s own words**, `--max-usd: '<text>' is not an amount in dollars`, and for every `ArithmeticError` of that reading, of which the overflow is one. `dollars_to_micro` is not changed: it is another piece's.
36. **`lost` is among the codes an activity hands on as its step returned them**, with the nine of `ENDINGS`: the tests' own steps script it. For anything else the worker's line is `work: <name>: lost: the step returned no code`, and does not hold what was returned, which may be what must not be printed either.
37. **The gate's script leads an interrupt and a termination to its exit trap**, with 130 and 143, so that a gate that is stopped by hand leaves no worker either. It notes that it has started the services on the line before `make work`, so that a `make work` that failed half-way is stopped too. A container that was there before the check is not the check's own, and is left. The places that fail no longer show the worker's log themselves: the trap shows it once.
38. **The stack's test reads every rule of the Makefile and fails on a line it does not know**, an `include` and a condition among them. A blank line and a comment end no recipe, as they end none for make. Beside the four things the round names it holds that a recipe names only the profiles it named, `tools` and `work` where it builds, `work` where it discards the volumes and `e2e` elsewhere, that no recipe sets `COMPOSE_PROFILES`, that the file's first target is `build`, and that it names no other default.
39. **A test asks the server's description of a schedule, and never its list of the schedules, for whether one is there** (`has_a_schedule`), and waits with the limit where it holds that none is left.
40. **The limit of the test that calls the command on a server is put around what the command carries out**, by the test, at twice the tests' limit, and nothing else stands in the command's place. A limit by a signal was not taken: the command catches its signals itself while it runs.
41. **`test_the_companys_row_is_read_inside_its_fence` is written anew under its name**, and no second test stands beside one that held nothing: it fences its own transaction to no company and to another before each asking.
42. **In the test of a step that returns no code, the text is returned in a pass of its own, whose history is read before anything else is held.** A value that is no text, handed on by an activity, fails the workflow's task without end, and would fail the test by its limit and not by what the history holds.

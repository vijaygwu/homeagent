# S3: a violation followed from its notice to its closing

One Temporal workflow for each violation that has a notice and is not closed. It waits to the day after the notice's day to put it right, and then has the worker look at the violation once a day, by the product's own rules. Where the condition was seen again after that day, on the home's latest round, code proposes the next notice, as the Inspection agent, and a person reads its letter in the violation's pane and approves or rejects it. The workflow ends when the violation is closed. It decides nothing: every look asks the product's tables anew. A hosted copy runs none of it, no model is called, and no table is added.

It is the second piece of `docs/plans/2026-12-02-dspy-temporal-langgraph.md`. Beside what a person gains, it shows three things later pieces rest on, on the product's own commands: a timer of days, a wait for a person's decision, and a change to the code of a workflow that is running.

## For the builder, before anything else

1. This spec was written on 2026-12-03 against `main` at `5434d09`. It stands on `docs/specs/s2-work-on-temporal.md` with its "Settled at the merge", and on the three specs of the inspections, `m4-7-1`, `m4-7-2` and `m4-7-3`. The rules of `CLAUDE.md` bind here but where "Rules for this piece" changes one by its name.
2. The piece is thin on purpose. What a look gives and whether a notice is proposed are plain functions of one new module, `server/agents/follow.py`, which imports nothing of Temporal and reads no clock. The workflow calls them through two activities and waits. No runner, no command of the action layer, no model class, no table and no migration is changed, and `server/agents/inspection.py` is not touched. The code of S2 is changed in the places "The worker" names and nowhere else. Where you find that something cannot be built without one of those, that is a stop.
3. What must hold whatever else. A notice is never made for an agent: the worker proposes, and a person makes the letter they read. Temporal is handed a violation's id, codes and numbers of seconds, and the SDK writes the patch's own id beside them; no word of a letter, no home, no person's name, and no day but what the length of a wait tells of one. A hosted copy runs no workflow, and the app imports nothing of `temporalio`. No model is called and no dollar is reserved. Nothing is proposed twice for the same findings. And S2's passes are as they were: `AgentsPass` is not changed, its recorded history replays, and a worker on a company that has no violation to follow prints exactly what it did.
4. The workflow is built in two stages, each committed, and the order is part of the piece. First the workflow that looks and waits and proposes nothing, with a history recorded from a run of it. Then the proposing, behind `workflow.patched`, with a second recorded history. The first stage's workflow is kept as a test's own file. "The workflow" says why.
5. Stops, beside those of point 2: an existing test that must change and is not named in "Files this piece changes"; a line of the worker that an S2 test or `scripts/check_work.sh` reads and that would change; anything in the world's files that is not as "Current State" says of the violation of home `0032`; the SDK's `workflow.patched` not behaving as "The workflow" says; and the inbox's browser file or `scripts/check_return_by.sh`, which run after this piece's two lines of the gate, failing on what those lines leave.
6. Your choices go to `docs/decision-logs/0080-s3-choices.md`, and what you did and showed to `docs/progress/s3-a-violation-followed.md`.

## Context

Today a violation's notice names a day to put the condition right by, and nothing happens on that day or after it unless a person looks. The pieces are all there: a later round's photographs are read by the Inspection agent, a closing is proposed by code where the readings show the condition gone, and a finding is proposed where they show it still there. What is missing is the step after the day: where the condition was recorded again after it, the owner is owed a second letter, and today a person has to notice that by reading the list.

The plan's second piece asks for that step as a workflow of its own for each violation, so that the project has, on a real process of the product, a timer that lasts days, a wait for a person, and a workflow whose code changes while it runs.

## Current State

All of it was read in the code at `5434d09`.

**A notice.** `ViolationNotice` (`server/inspections/models.py`) holds `number`, `notice_date`, `cure_by`, `rule`, `letter` and `photograph`. `make_violation_notice` (`server/inspections/commands/make_violation_notice.py`) takes `violation_id`, `notice_date`, `cure_by` and `letter_sha256`, has `permission_roles = ADMIN_MANAGER` and `agent_may_execute = False`, takes the home's lock with `lock_unit`, and refuses by `why_no_notice` of `server/inspections/rules.py`, whose codes are `closed`, `no_rule`, `before_last_seen`, `before_last_notice` and `letter_too_long`. It then holds the digest: a call that is not the system actor's and whose `letter_sha256` is not that of `notice_draft(violation, notice_date, cure_by)` as it stands is refused `draft_changed`. A second notice is refused by nothing that asks whether the first one's day has passed. `notice_draft` gives `number`, `letter`, `letter_sha256`, `photograph_id`, `rule_id` and `finding_ids`; the photograph is that of the violation's latest sighting.

**A violation's status** is `to_notice`, `noticed`, `cured` or `withdrawn`, worked out when read (`server/inspections/status.py`). In `server/inspections/rules.py`, `sightings_of(violation.id)` gives its findings in the order of their rounds' days and then of their ids; `latest_later_round(violation, last_seen)` the home's photographs that are not withdrawn of the latest round walked after `last_seen` that holds one; and `closing_of` its closing. No reading and no command of the inspections reads a clock (inspection rule 10).

**Proposals.** `execute(name, payload, idempotency_key, actor)` of `server/actions/execute.py` must be called inside a transaction. For an agent it reads the level after the key is claimed: `off` ends `blocked_off` with one audit entry and no proposal; otherwise, since `agent_may_execute` is false, the call ends `proposed` with `{"proposal_id": …}` and the handler has not run, so neither `why_no_notice` nor the digest is asked when a notice is proposed. The same key with the same command, payload and actor replays the stored result, whatever became of the proposal; the same key with another payload ends `rejected_invalid` with `key_reuse_mismatch` and one audit entry. A result is stored under its key in `CommandResult` (`server/actions/models.py`) for the outcomes `executed`, `proposed` and `held_over_cap` alone: every other outcome frees the key. `bills_under_keys` of `server/agents/handling.py` reads that table by a key. A `Proposal` has a `payload` and a `status` of `pending`, `approved` or `rejected`; nothing takes a proposal back. `approve_proposal` runs the stored command's handler with the stored payload as the approver, who must be allowed that command; where the handler refuses, the approval ends with that code, HTTP 409, and the proposal stays pending. `reject_proposal` runs nothing and takes its own roles, an accountant among them.

**Who proposes what today.** `propose_closings(company_id)` of `server/agents/inspection.py` is called by every run of `read_inspection_photographs` (line 249 of the command) and of `seed_photograph_readings`, for every violation that is not closed, each in a transaction of its own under its home's lock. Its key is `inspection-agent:close:<violation id>:<photograph id>`, its actor `Actor.for_agent(agent)` of the agent named `AGENT_NAME`, "Inspection agent", whose row the runner's private `_agent` makes at its first run. It asks whether a closing waits and not whether a notice does. So a worker that runs the Inspection agent already proposes a closing within a pass of the readings that allow one. No code proposes a notice.

**What waits.** `waiting_proposals(command, *, photograph_id=None, violation_id=None, kind=None)` of `status.py` gives the proposals of a command that wait and whose stored payload names what is given; it is asked for `FINDING_COMMAND` and `CLOSING_COMMAND` alone, and would give those of `make_violation_notice` by `violation_id` as it is written.

**The pane.** `GET /api/violations/{violation_id}` gives `ViolationOut` (`server/inspections/api.py`, near line 1458): `id`, `association_id`, `unit`, `kind`, `status`, `rule`, `sightings`, `notices`, `closing`, `later_photographs`, `closing_proposals` and `finding_waits_on`. `closing_proposals` holds a `ProposedClosingOut` for each closing that waits while the violation is not closed. `GET /api/violations/{violation_id}/notice-draft` gives the draft for two days, or 409 with a code of `why_no_notice`. In `web/src/pages/inspections/ViolationPane.tsx` the component `ProposedClosingOf` draws each proposed closing under the heading "Proposed closing" with `Decide` of `Decide.tsx`, whose props are `userId`, `proposalId`, `mayApprove`, `readAgain` and `onDecided`, and which names no stored command: after an approval the stored command refused it shows the refusal's words, `NO_LONGER`, and **Reject** alone. `refusals.ts` already has words for `draft_changed`, `before_last_seen`, `before_last_notice`, `closed`, `no_rule` and `letter_too_long`. `LetterText.tsx` draws a letter as text. No reading and no page shows a proposal of a notice, and the list of the violations marks no row for a proposal of any kind.

**Work.** `server/work/items.py` counts every pending proposal as an item of the kind `proposal`, exactly, and lists the twenty oldest of a scope (`QUEUE_LIMIT`). Its page is `inspections` only for the two commands of `_INSPECTION_COMMANDS = (FINDING_COMMAND, CLOSING_COMMAND)`; a proposal of `make_violation_notice` would fall through to `audit`, for which `web/src/pages/Work.tsx` draws no link. `server/audit/things.py` already names a call of `make_violation_notice` as the violation with its kind, its home and the notice's day, with the violation's pane as its target.

**The worker** is S2's. `Carrier.run` of `server/agents/work_temporal.py` connects, ends what was left, starts one SDK worker on the process's own task queue with `max_concurrent_activities=1` and, in `_scheduled_passes`, makes the schedule; told to stop it shuts that worker down, ends the schedule and the passes that are its own, and prints its last line through `_says_it_stopped`; its `finally` shuts the SDK worker down on every way out. `Work` of `server/agents/work.py` holds what a worker was started with and the clocks and functions handed in for the tests. `manage.py work` takes `--company`, `--dir`, `--once`, `--interval`, `--agents`, `--batch`, `--model` and `--max-usd-a-day`. `scripts/check_work.sh` runs a worker with `--agents invoice` before any inspection is loaded.

**The gate** (`Makefile`, target `check`) runs its scripts on one development database, each on what the one before left, and its first script begins with `make reset`, which discards Temporal's volume with the database's. Its last four lines are the script and the browser run of the Owner reply agent, the inbox's browser run and `scripts/check_return_by.sh`. Seven browser runs stand in it, and 118 photographs are written in all.

**Tests that hold what this piece moves.** `server/agents/tests/test_work_temporal.py` replays every `*.json` of `server/agents/tests/histories/` as a pass. `server/agents/tests/test_work_command.py`, near line 816, holds the names of what the command hands the `Carrier`. `test_no_other_code_of_the_piece_reads_a_stored_result` of `server/agents/tests/test_inbox_by_hand.py` holds `agents/handling.py` as the one file of the agents' app that names `CommandResult`. `server/inspections/tests/test_statements.py` holds the statements of a violation's reading at 15. Six tests of the screens write lines of the gate out, `closeDeskFiles.test.ts`, `inspectionFiles.test.ts`, `inboxFiles.test.ts`, `kindsFiles.test.ts`, `ownerEmailFiles.test.ts` and `ownerReplyFiles.test.ts` of `web/src/`; the last holds the photographs `116` to `118` to its piece's file and leaves `119` to a later piece. The inbox's browser file asks Work only that it holds no card of invoice emails.

**The world.** After the full world is loaded, `assoc-001` alone holds rounds, photographs and violations: 14 violations, 12 of them open, each with a notice. Every day of them is in 2025: fourteen notices of 2025-02-12 to put right by 2025-02-26, and one of 2025-03-12 by 2025-03-26. Two violations were recorded again in the round of 2025-03-10 by the world's own file: `unit-001-0087:lawn:1`, which has that second notice, and `unit-001-0032:vehicles:1`, which has none. Once the stand-in has read the round of March, six of the twelve have a closing that waits and four a proposed finding on a photograph of that round. No browser file of the gate names the home `0032` as a row it changes (`web/e2e/inspections-rows.ts`).

**The SDK.** In `temporalio` 1.37.0, `workflow.patched(id)` keeps for a run the answer of its first call: true where that call is not a replay, and a marker is written; false where it is a replay of a history that holds no marker of that id. Read in `temporalio/worker/_workflow_instance.py` of the image. `Client.start_workflow` takes `id_conflict_policy`, and `WorkflowIDConflictPolicy.USE_EXISTING` starts nothing where a workflow of that id runs.

## Decisions

1. **One workflow for each violation that has a notice and is not closed**, of the type `ViolationCourse`, under the id `violation-<violation id>`, on a task queue of the company's, `work-<company id>-violations`, which is not a process's own: a course lasts longer than a worker, and the next worker of the company carries it on.
2. **The worker starts the courses and the product's tables say which.** Every ten minutes, and when it starts, a worker asks for the violations to follow and starts a course for each, which starts nothing where one runs. Nothing is kept about which run: a course that is lost, with Temporal's volume or by a person's hand in its UI, is started again from the tables. A course knows a violation's id and nothing else of it.
3. **Every worker that runs on a schedule follows its company's violations**, whatever agents it runs, and a worker with `--once` follows none. The notices it proposes are the Inspection agent's, whose row that agent's runner made: a company with no such agent is proposed nothing. No new agent, no new name, no card, and no argument that turns the following off: a level of `off` does.
4. **A closing is not proposed by a course.** The plan had "code proposes a closing or a second notice". The runner proposes the closing within a pass of the readings, as it does today, and a course reads that one waits.
5. **A notice is proposed only on what the tables hold**: the latest notice's day to put it right has passed; the violation's latest sighting is on a round walked after that day; no later round holds a photograph of the home, where a closing or a finding would come first; no closing and no notice waits; and no notice was proposed for these findings before. The last is held by the action layer's own key, which names the violation and the last of its findings to be recorded: a person who rejects a proposed notice is not asked again until the condition is recorded once more.
6. **The day is the worker's, of UTC, as S2's day of the money is, and a look is made at 15:00 UTC**, an hour at which the day of UTC is the day in each of the fifty states. A notice carries the day it was proposed, so none is proposed outside the hours 10:00 to 24:00 UTC, when the day of UTC is tomorrow or yesterday in some of them. The product has no zone of a company; one is out of scope.
7. **The next notice gives as many days as the last one gave**: its day to put right is its own day plus the days between the last notice's two days.
8. **An activity is tried once and returns codes**, as S2's is (worker rules 7 and 8): a look that is lost is made again an hour later by the workflow's own loop. No signal is sent: the app imports nothing of Temporal, so nothing could send one when a person decides, and the next look reads what the person did.
9. **A person decides in the violation's pane, beside the letter.** The reading drafts the letter anew for the proposal's two days, and **Approve** is offered only where that draft's digest is the proposal's. So a person approves the letter they read, and a letter that would now be another can only be rejected, as the command would refuse it.
10. **No step of the demo.** A hosted copy runs no worker, so it shows no proposed notice: the hosted demo is as it was, and `scripts/check_prod.sh` is not changed.
11. **The change of a running workflow is made for real, inside the piece**: the proposing is the change. It costs one stage of the build and is what the plan asks to be shown.

## Proposed Change

### The look

`server/agents/follow.py`, new, imports Django and the product's modules and nothing of `temporalio`. It reads no clock.

`to_follow(company_id)` gives, in a transaction of its own with the company set, the ids of the company's violations that have a notice and no closing, in the order of their ids.

`look(company_id, violation_id, today)` gives one code for a violation on a day, and with `before_day` the day to put right by. `violation_id` is whatever a course was handed; `today` a date. It runs in a transaction of its own with the company set, reads, and writes nothing. The first that holds, in this order:

| Code | What holds |
|---|---|
| `not_found` | What was handed is no text of an id, or the company has no violation of that id. |
| `closed` | The violation has a closing. |
| `no_notice` | It has no notice. |
| `before_day` | `today` is not after `cure_by` of the notice with the greatest number, called the latest notice below. |
| `closing_waits` | `waiting_proposals(CLOSING_COMMAND, violation_id=…)` gives one. |
| `notice_waits` | `waiting_proposals(NOTICE_COMMAND, violation_id=…)` gives one. |
| `later_round` | `latest_later_round(violation, day)` gives a photograph, `day` being the day of the round of the last of `sightings_of`: a later round holds the home, and what it shows comes first. |
| `not_seen_since` | That day is not after the latest notice's `cure_by`. |
| `proposed_before` | `CommandResult` holds a result under the key of "The proposing" for this violation as it stands, whatever its command: a key is a text a caller chooses, and a call a person sent under it must not be met by `execute` at every look. |
| `seen_again` | None of the above. |

The first three end a course. `NOTICE_COMMAND = "make_violation_notice"` is added to `server/inspections/status.py` beside the two commands there, and the docstring of `waiting_proposals` names it; nothing else of that file changes.

### The proposing

The key of a proposed notice is `inspection-agent:notice:<violation id>:<finding id>`, the finding being the one with the greatest id among the violation's findings, which is the last to be recorded. One function of the module gives it, for the look and for the proposing.

`propose_notice(company_id, violation_id, today)` of the same module proposes the next notice of one violation, or says why not, and gives a code and one line for the worker to print. In one transaction with the company set: it reads the violation's home, and gives `not_found` where there is no such violation; takes the home's lock with `lock_unit` before anything else of the violation is read; asks `look` again, under the lock, and where its code is not `seen_again` gives that code, no line, and proposes nothing. Then, the first that holds, with no line for the first two:

1. `level_off`: `autonomy_level(violation.association_id, NOTICE_COMMAND)` is `off`. `execute` is not called, so no audit entry is written each day.
2. `no_agent`: the company has no active agent named `AGENT_NAME` of `server/agents/inspection.py`. None is made here.
3. `stopped`: `why_no_notice(violation, notice_date, cure_by)` gives a code, where `notice_date` is `today` and `cure_by` is `today` plus the days from the latest notice's `notice_date` to its `cure_by`. The line names the code.
4. Otherwise `execute(NOTICE_COMMAND, payload, key, Actor.for_agent(agent))` with the violation's id, the two days and the `letter_sha256` of `notice_draft` for them. The outcome `proposed` gives the code `proposed` and the line `notice <number> proposed for <notice_date>, to put right by <cure_by>, proposal <proposal id>`; where it is a replay, the code is `proposed_before` and there is no line. The outcome `executed` raises, which rolls the transaction back: the code is then the activity's `lost`. Any other outcome gives `stopped` with the outcome's own code in the line.

Under the lock the key cannot be met twice with two payloads: once a result is stored under it, the look gives `notice_waits` or `proposed_before` before `execute` is reached.

### When a look is made

`seconds_to_wait(code, cure_by, now, look_every)` of the same module gives a whole number of seconds from 1 to `LONGEST_WAIT`, 604,800, seven days. A look moment is 15:00 UTC of a day. For `before_day` it is the seconds from `now` to the first look moment that is after `now` and on a day after `cure_by`; for every other code that waits, to the first look moment after `now`; each rounded up and cut to `LONGEST_WAIT`. A course whose notice's day is far off so looks once a week, and learns of a later notice or a closing within one. Where `look_every` is given, every wait is that number. For a code that ends a course it gives 1, which nothing waits.

`may_propose(now, look_every)` is true from 10:00 to 24:00 UTC, and at every hour where `look_every` is given.

### The workflow

`server/agents/violation_course.py`, new, imports `temporalio` and the standard library alone (worker rule 9). The workflow `ViolationCourse` takes three values, each typed `Any` as S2's pass types its timeout: the violation's id; the activities' timeout in seconds, `LOOK_TIMEOUT`, 300; and the wait after a lost look, `LOST_WAIT`, 3,600. A timeout that is not a number from 1 to 3,600, and a wait after a lost look that is not a whole number from 1 to `LONGEST_WAIT`, is read as its default. The id is handed on as it came. The workflow returns the code it ended with.

It loops. It executes the activity `look_at_violation` with the id, under the activity id `look`, with that start-to-close timeout and `RetryPolicy(maximum_attempts=1)`. The result is a list of a code and a number of seconds. An `ActivityError`, and a result that is not a list of a text and a whole number from 1 to `LONGEST_WAIT`, is the code `lost`. A code of the three that end returns it. For `seen_again`, where `workflow.patched("proposes-a-notice")` is true, it executes the activity `propose_violation_notice` with the id, under the activity id `propose`, in the same way, whose result is a code and whose `ActivityError` is `lost`; the result decides nothing. Then `workflow.sleep`: for the code `lost`, however it came, of the wait after a lost look, and for every other code of the look's seconds. Then the loop again.

The workflow's file names the codes it acts on, the three that end, `seen_again` and `lost`, and `LONGEST_WAIT` itself, since it may import nothing of the project; a test holds them to those of `follow.py`.

**The two stages.** The first stage is this workflow without the sentence on `seen_again`: it is committed with a history recorded from one run of it on a test's server, in which a look gives `seen_again`, then `closed`. The second stage adds the proposing behind the patch and a second recorded history, in which a look gives `seen_again`, a notice is proposed, and a later look gives `closed`. The two are `violation-course-v1.json` and `violation-course-v2.json` of a folder of their own, `server/agents/tests/histories/courses/`, since S2's test replays every file of `histories/` itself as a pass. The first stage's workflow stays as `server/agents/tests/violation_course_first.py`, under the same type name, so that a test can run a worker of the code before the change.

The workflow calls `patched` only where a look gives `seen_again`. By the SDK's rule in "Current State", a run whose first `seen_again` was answered by the first stage's code, with the wait after it in its history, keeps that code's steps to its end: its first call of `patched` is a replay. Every other run proposes: one that starts under the second stage's code, and one that began under the first and met no `seen_again` there. That is what a change behind a patch gives, and the tests show exactly that.

A course is not continued as new. A look and its wait add about eleven events to a history, which the server limits to 51,200.

### The worker

`server/agents/follow_temporal.py`, new, imports `temporalio`, `agents.follow` and `agents.violation_course`. It holds:

- The two activities, each a plain function with `no_thread_cancel_exception=True`, made for one worker as S2's `step_activity` is, each taking what the course was handed, typed `Any`. `look_at_violation` closes the old connections, takes `work.utc_now()`, calls `look` with the worker's company and the day of UTC of that moment, and returns the code with `seconds_to_wait`. `propose_violation_notice` takes `work.utc_now()` the same way, returns `not_now` where `may_propose` is false, and otherwise calls `propose_notice` with the day of UTC of that moment and prints its line. Each returns a code of this spec and, for the look, a whole number of seconds in range, whatever its function returned or raised. Where the function raised, the activity returns `lost`, with 1 beside it for the look, and the line `work: violation <id>: lost: <the error's class and text>` goes to the worker's output alone. Where it returned anything that is no code, the activity returns `lost` and the line is `work: violation <id>: lost: the step returned no code`, which holds nothing of what was returned (worker rule 7).
- What the worker prints, through `work.say`: `work: violation <id>: <code>` where a look's code is another than the last this process printed for that violation; `work: violation <id>: <the line of the proposing>` where `propose_notice` gave a line, and `work: violation <id>: <the code of the proposing>` where it gave none and the code is `level_off`, `no_agent` or `not_now`, each only where it is another than the last this process printed of that violation's proposing; and `work: violations: following <n>` where the number `to_follow` gave is another than the last it printed, the first time only where it is not 0. An id is printed only where it is the text of an id, and as `?` otherwise.
- `Follower`, a dataclass that holds the worker's `Work`, `look_every`, the seconds between two rounds of starting, 600, and, handed in for the tests, what builds the SDK's worker, the function that gives the violations to follow and the two functions the activities call. `begin(client)` starts an SDK worker on the company's queue with the workflow `ViolationCourse`, the two activities, `max_concurrent_activities=1` and a `ThreadPoolExecutor(max_workers=1)` of its own, and a task that makes a round of starting at once and then every 600 seconds. A round reads the violations to follow in a thread whose connection is closed after it, as the command reads the company's row, and calls `client.start_workflow` for each id with the arguments `[<id>, LOOK_TIMEOUT, LOST_WAIT]`, the id `violation-<id>`, the company's queue, `id_conflict_policy=USE_EXISTING`, no memo, no search attribute and no timeout of the execution. Whatever a round raises, of the database or of Temporal, is the line `work: violations: a round of starting failed: <the error's class>`, said once until a round ends well, and the next round tries again. `end()` cancels that task and shuts the SDK worker down, which finishes the look in hand; it ends no course, and a second call of it does nothing. Where that SDK worker's `run()` ends by itself, the follower says `work: violations: the courses' worker stopped; no violation is followed until this worker is started again` once, and the passes go on.

`Carrier` gains one field, `follower: Follower | None = None`, and its calls: `begin` in `_scheduled_passes` once the schedule is made; `end` at each of the two places there where the passes' SDK worker has been shut down and before `_says_it_stopped`, so that the worker's last line stays its last; and `end` in the `finally` of `Carrier.run`, beside the shutdown there, for every other way out. A `Carrier` with no follower is S2's in every line. A `begin` that raises has ended what it started before it raises. Its error ends the worker as the passes' SDK worker ending by itself does: that worker is shut down, the last line is printed, the command ends with the line of `STOPPING`, and the schedule is left for the next worker.

`Work` gains nothing. `manage.py work` gains `--look-every`, a whole number of seconds from 1 to 86,400 read by `whole_number`, for a demonstration and for the gate. The command builds a `Follower` where the worker has an interval, and hands it to the `Carrier` as `follower`. `--look-every` is refused with `--once`, with one line that begins `work: --look-every:`. `Asked` gains `look_every`, a field with the default None. The line the worker starts with is not changed.

`docker-compose.yml`, the `Makefile`'s targets of the worker and `scripts/check_work.sh` are not changed.

### What a person sees

`ViolationOut` gains `notice_proposals`, a list of `ProposedNoticeOut`, one for each proposal `waiting_proposals(NOTICE_COMMAND, violation_id=…)` gives, the earliest first, whether the violation is closed or not: a proposal that waits must be decided somewhere. Each holds `proposal_id`, `notice_date` and `cure_by` as the stored payload has them, `proposed_by` and `proposed_at` as a proposed closing has them, and `number`, `letter`, `photograph`, a picture as `finding_waits_on` gives one, and `refusal`. Where `why_no_notice` gives a code for the two days, `refusal` is that code and the three others are null. Otherwise they are the draft's as it stands, with the picture of the draft's photograph, and `refusal` is `draft_changed` where the stored `letter_sha256` is not the draft's, a payload with none among them, and null where it is. `web/openapi.json` and `web/src/api/schema.d.ts` are made again by `make types`.

In `ViolationPane.tsx` a component `ProposedNoticeOf` draws each, also where the violation is closed, after the proposed closings and above the pane's own buttons, under the heading "Proposed notice": the sentence "Proposed by {proposed_by}: notice {number}, dated {notice date}, to put right by {cure by}.", with the days as the page writes days, and "a notice" in the place of "notice {number}" where the number is null; the letter by `LetterText` under "The letter"; the picture under "Last seen"; where `refusal` is not null, the refusal's words of `refusals.ts` and then `NO_LONGER`; and, for a person who may act, `Decide` with `mayApprove` false where `refusal` is not null. It sets no HTML and reads no clock. The class names follow the proposed closing's. Who may act is as it is for a proposed closing: an admin and a manager see the buttons; an accountant sees none, though the command would let one reject; a board member and a read-only member read the letter and decide nothing.

`_INSPECTION_COMMANDS` of `server/work/items.py` gains `NOTICE_COMMAND`, so that the item of a proposed notice on Work leads to the violation's pane.

### The gate

`make check` gains two lines directly after the Owner reply agent's browser run and before the inbox's, so that the inbox's file stays the last browser file with one script after it. What the two lines leave is read by nothing after them: the inbox's file asks Work only for a card of invoice emails, and `scripts/check_return_by.sh` reads a questionnaire.

`scripts/check_violation_follow.sh`, with the trap and the listing of containers of `scripts/check_work.sh`: it reads from the database, by one call of `manage.py shell` that asks `to_follow` and `look` for the day of UTC as that call's own clock has it, how many violations are to follow, which of them a look gives `seen_again`, and how many proposals of a notice wait; holds that at least one is `seen_again` and that the violation of the home `0032` of `assoc-001` of the kind `vehicles` is among them; starts both services with `make work WORK_ARGS="--model stand-in --agents invoice --look-every 5"`, the invoice agent alone as in `scripts/check_work.sh`, so that no agent's command has anything to do; waits, with a limit, for the line `work: violations: following <n>` with that number, for a line of a proposed notice for each of those violations and for a later line `notice_waits` for each; reads with Temporal's own CLI that as many workflows of the type `ViolationCourse` run on the company's queue as there are violations to follow; reads from the database that as many proposals of a notice wait as before and one more for each of those violations, and no other; stops the worker, whose container must end with 0 and whose last line is S2's; reads with the CLI that the courses still run; ends each of them with the CLI, giving the reason `check_violation_follow: the gate's end`, and reads that none runs; stops the server, removes both containers and reads that none is left.

Then an eighth browser run, the seventh in the gate's order, `npx playwright test --config playwright.violations.config.ts`, of one file, `web/e2e-violations/proposed-notice.spec.ts`: a manager opens the violations of `assoc-001`, opens the violation of the home `0032` of the kind `vehicles` from the list, and reads the heading "Proposed notice"; the sentence, whose two days are fourteen days apart, the days between the world's first notice's two days, the first of them the day of UTC when the test reads it, by the test's own clock, or the day before; and in the letter both sightings' observations as the world's file has them. The file writes photograph `119` of that pane at 1440 by 960. The manager approves, and the pane then shows notice 2 among the notices, with the proposal's two days, and no proposed notice. `web/e2e/inspections-rows.ts` gains a function that names that violation from the world's files and says that this file changes it (inspection rule 16).

`web/src/violationFiles.test.ts`, new, holds the two lines to their place in the gate, the browser file to its folder and its configuration, and the photograph `119` to that file, as `web/src/ownerReplyFiles.test.ts` holds its own.

## Acceptance Criteria

Each is shown by a test the progress file names. Where a criterion names Temporal, the test starts a server of its own, as S2's testing plan has it.

1. `look` gives each of its ten codes for a violation built to it, and the earlier where two hold: a test for each row of the table, and, for each two rows that can both hold, a violation for which they do. It writes nothing: the count of every table's rows is the same after it.
2. On a world as the demo's steps load it, with the round of March read by the stand-in, at the scale the demo's tests use, `look` for a day of 2026 gives `seen_again` for one violation alone, the one the world's file records again in its second round and gives no second notice; `not_seen_since` for the one it gives a second notice; `closing_waits` for each whose closing waits; and `later_round` for every other open one, on whose home's photograph of March a proposed finding waits. For the day the first notices name it gives `before_day` for every open one, with its day. The test names the violations from the world's file and not from the product. At the full scale of seed 1 they are `unit-001-0032:vehicles:1`, `unit-001-0087:lawn:1`, six and four.
3. `propose_notice` for the violation that is `seen_again` there, on a day, leaves one pending proposal of `make_violation_notice` by the Inspection agent whose payload holds the violation, that day, the day as many days after it as the first notice gave, and the digest of `notice_draft` for them, and one audit entry; a manager's approval of it makes notice 2 with the letter of that draft. A second call on that day, and one on the next, propose nothing and give `notice_waits`.
4. Nothing is proposed twice for the same findings: after a rejection `look` gives `proposed_before` on that day and on every later day, and `propose_notice` writes nothing, no audit entry among it; after a finding of the violation is then recorded on a later round, on the day of the rejection too, and nothing else holds the home in a round after it, `look` gives `seen_again` and a second proposal is made, under the key of that finding.
5. Each refusal of the proposing gives its code and proposes nothing, with no audit entry for `level_off`, `no_agent` and a look that is not `seen_again`: a level of `off`; no agent, and an agent that is not active; and each code of `why_no_notice` that can hold after `seen_again`. Of two calls at one moment for one violation, in two threads of a test that commits, one proposes and the other gives `notice_waits`.
6. `seconds_to_wait` and `may_propose` give what "When a look is made" says, at the edges: a moment before, at and after 15:00 UTC; the day of `cure_by`, the day after it before and after 15:00; a `cure_by` a year off; `look_every`; 09:59, 10:00 and 23:59 UTC.
7. A timer of days: a course on a test's server, with the real activities and a clock of the test's that stands still at a moment before the notice's day to put right, makes one look, `before_day`, and the timer its history then holds is of the seconds from that moment to 15:00 UTC of the day after that day. The test ends the course.
8. The whole of a course, with the real activities and `look_every` of one second: a look `seen_again` and the activity `propose_violation_notice` leave one proposal; the looks after it give `notice_waits`, and while the proposal waits through three looks the history holds no second `propose_violation_notice`; after a manager's approval a look gives `before_day`; and once the violation is closed the course completes with `closed`.
9. What Temporal holds: the history of a course that proposed, read from the server, holds as payloads the violation's id, the two numbers, the codes and numbers of seconds, and the patch's marker as the SDK writes it, with the patch's id, which the builder reads in a run and records, and nothing else; no memo and no header; no search attribute but the one the SDK itself writes for a patch, with the patch's id, where it writes one, which the builder reads in a run and records; and none of the words of the letter, the home's label and street, and the two days, as text or as bytes. An activity whose function raises ends `lost` with the error's text in the worker's output and not in the history; one whose function returns a text that is no code ends `lost`, and that text is in neither.
10. The change of a running workflow. Both recorded histories replay against the workflow as merged. With the patch's condition taken out, in a copy, the replay of the first fails as nondeterministic. A course that a worker of the first stage's code started, that made a look `seen_again` and whose wait after it is in its history, is carried on by a worker of the merged code after the first is stopped, with no failure of a workflow's task: its later looks give `seen_again` and it proposes nothing, to `closed`. A course that the first stage's worker started and whose looks there gave another code proposes at its first `seen_again` under the merged code, and so does a course started under the merged code.
11. A worker that follows: started on a company with three violations to follow and one that is closed, it starts three courses, under their ids and on the company's queue, and prints `work: violations: following 3`; a fourth notice made while it runs has its course after the next round; a course that the test terminates is started again by the next round; a round whose reading raises is said once and the next round starts what it missed; a second worker of the company beside the first starts none anew, and each look is made once.
12. A stop leaves the courses: told to stop, the worker ends well with S2's last line as its last, a look in hand is finished, and the courses run on; a worker started after it makes their next looks.
13. What was S2's is as it was: with `--once` no SDK worker is built for the company's queue, no course is started and `--look-every` is refused with its line; a scheduled worker on a company with no violation to follow starts no course and prints no line of this piece; `scripts/check_work.sh` passes as it is; and every test of S2 passes unchanged but the one that holds what the command hands the `Carrier`, which gains `follower`.
14. A hosted copy: `manage.py work` refuses as before, and neither the app nor the command before its refusal imports `agents.follow_temporal` or `agents.violation_course`.
15. The reading: `notice_proposals` holds a proposal that waits with its draft and a null `refusal`; `draft_changed` after a finding is recorded; the code of `why_no_notice` with the three others null; one whose payload holds no digest; and one on a closed violation. It holds none that was approved or rejected.
16. The pane: for a manager and an admin it shows the heading, the sentence, the letter, the picture and **Approve** and **Reject**; for the other roles no button; with a `refusal` its words, `NO_LONGER` and **Reject** alone; an approval sends `approve_proposal` under its key and the pane is read again; and the component sets no HTML and reads no clock.
17. Work: a proposed notice is an item of the kind `proposal` whose page is `inspections` with the violation's id, and the row links to the pane.
18. The gate's script and the browser file pass as "The gate" has them; the inbox's browser file and `scripts/check_return_by.sh` pass after them as they are; `web/src/violationFiles.test.ts` holds the two lines, the file and the photograph; and the gate ends with no worker, no Temporal server and no course running.

## Testing Plan

Server tests in `server/agents/tests/`:

- `test_follow.py`, rolled back, for criteria 1, 3, 4, 6 and the refusals of 5, on violations the tests build; `test_follow_commit.py`, which commits, for the two calls at one moment of criterion 5; and `test_follow_world.py` for criterion 2 on the loaded world, as the tests of the demo's steps load it.
- `test_follow_temporal.py`, which starts a server with `a_server` of `work_support.py` and uses scripted functions in the place of the activities' two and of the one that gives the violations to follow, and commits nothing: criteria 10 to 13, the replay, and the stage-one worker. `test_follow_temporal_commit.py` for criteria 7 to 9 and the stop of 12 with the real activities.
- The tests of the command's arguments in `test_work_command.py`, added; criterion 14 beside S2's test of the same.
- `server/inspections/tests/` for criterion 15 and `server/work/tests/` for criterion 17, beside the tests of a proposed closing there.

Web: `ProposedNotice.test.tsx` beside `ProposedClosing.test.tsx`, with the fixtures of `web/src/test/inspectionViolations.tsx`, whose `violation()` gains an empty `notice_proposals`; and `web/src/violationFiles.test.ts`.

No test sleeps but for a wait on its own server with a limit (worker rule 12). A clock of a test is a function that gives a moment the test set plus the time that has passed. The deliberate breaks, each in a copy: the patch's condition out; the order of two rows of the look's table changed; the home's lock out of the proposing; the hours' rule out; the day put into the key in the place of the finding; the digest left out of the proposal's payload; a course started with a memo; `end` called after the last line; `Approve` offered with a `refusal`.

## Files this piece changes

| Path | Change |
|---|---|
| `server/agents/follow.py` | New: `to_follow`, `look`, the key, `propose_notice`, `seconds_to_wait`, `may_propose`. |
| `server/agents/violation_course.py` | New: the workflow. |
| `server/agents/follow_temporal.py` | New: the activities, what the worker prints, `Follower`. |
| `server/agents/work_temporal.py` | `Carrier.follower` and its calls. |
| `server/agents/management/commands/work.py` | `--look-every`, `Asked.look_every`, the follower built and handed on. |
| `server/inspections/status.py` | `NOTICE_COMMAND`, one sentence of a docstring. |
| `server/inspections/api.py` | `ProposedNoticeOut`, `ViolationOut.notice_proposals`. |
| `server/work/items.py` | `_INSPECTION_COMMANDS`. |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Made again. |
| `web/src/pages/inspections/ViolationPane.tsx`, its stylesheet | `ProposedNoticeOf`. |
| `web/src/test/inspectionViolations.tsx` | `notice_proposals` in `violation()`. |
| `web/e2e-violations/proposed-notice.spec.ts`, `web/playwright.violations.config.ts`, `web/e2e/inspections-rows.ts` | New file and configuration; one function. |
| `scripts/check_violation_follow.sh`, `Makefile` | New script; two lines of `check`. |
| Tests | The new files of the testing plan, `server/agents/tests/violation_course_first.py` and the two histories in `server/agents/tests/histories/courses/`. |
| Existing tests | The test of `test_work_command.py` that holds what the command hands the `Carrier`. The test of `test_inbox_by_hand.py` that holds which files of the agents' app name `CommandResult`, whose list gains `agents/follow.py`. The count of `test_statements.py` for one violation, 15 to 16, for the proposed notices that wait. The six tests of the screens that write lines of the gate out, and any other that does, each for the two new lines and the eighth configuration alone. Those that hold the fields of `ViolationOut` or build one for a page. Those that hold the number of photographs, 118, or their list. Each is brought to this piece and named in the progress file with its reason. |
| `docs/specs/d1-look-of-the-screens.md` | One sentence on photograph `119`. |
| `docs/decision-logs/0080-s3-choices.md`, `docs/progress/s3-a-violation-followed.md` | New. |

## Rules for this piece, proposed for `CLAUDE.md`

In "Worker rules":

- Rule 1 gains: a violation's course is the one thing Temporal holds about work to do, and it holds a violation's id alone. It decides nothing: every look asks the product's tables, and a course that is lost is started again from them.
- Rule 3 gains: a course's activity proposes a notice through the action layer, as the Inspection agent, and carries nothing out.
- Rule 6 gains: a second script of the gate, after the Owner reply agent's browser run, starts both with a worker that follows the violations of the loaded world, reads what it proposed, stops it and ends its courses.
- Rule 7 gains: a course is handed a row's id beside names, codes and numbers, and its activities return codes and a number of seconds; the SDK writes a patch's id into a history. A course's activities call no agent's command: they look, and propose as the Inspection agent whatever agents the worker runs.
- Rule 8 gains: a look that is lost is made again by its course's own loop, after an hour, and not by a later pass.
- Rule 10 gains: a company's courses have one task queue of the company's, which the next worker of the company asks, and no worker ends a course: a course ends when its violation is closed.
- New: what a look gives and what is proposed are plain functions of `server/agents/follow.py`, which reads no clock and imports nothing of Temporal; the day is handed in, and is the worker's day of UTC.
- New: a workflow's step is added behind `workflow.patched`, with a recorded history of the code before it and one after it, and the workflow of the code before stays as a test's file while a history of it is replayed. A run keeps the answer of its first call of a patch: one whose history passed the patch's place under the old code keeps the old steps.
- New: a notice is proposed from 10:00 to 24:00 UTC alone, since it carries the day it was proposed.

In "Inspection rules": rule 10 gains that a proposed notice's two days are the worker's day of UTC and a count of days from it, stated by no person until one approves the letter that holds them. And a new rule: a notice is proposed by code, as a closing is, and no model is asked. It rests on a sighting on a round walked after the latest notice's day to put right, with no later round of the home, and is proposed once for the findings that stand, under a key that names the last of them. A proposed notice is shown with the letter as it would be made now, and can be approved only while that letter is the one that was proposed.

In "Hosting rules", rule 4 gains: the violations' script of `make check` leaves proposed notices and one notice more, and the demo gains no step for them, since a hosted copy runs no worker.

In "Look rules", rule 10 gains the violations' own browser file among those that write photographs, and that `web/src/violationFiles.test.ts` holds photograph `119` to it.

The rows of `make check` and of what the stack is left with gain the two lines and what they leave: one notice more of `assoc-001`, and a proposed notice for every other violation the look gave `seen_again` there.

## Known limits accepted for this piece

- The hosted demo shows nothing of this piece.
- The day is of UTC. A worker started with `--look-every` proposes at any hour, so a letter proposed in an evening of the United States carries the next day; it is for a demonstration and the gate. Outside the fifty states the hours do not hold.
- A proposed notice carries the day it was proposed. A person who decides it days later approves a letter of that day or rejects it and makes one with the form, and the pane does not mark a proposed day to put right that has passed.
- A proposed notice that can no longer be approved, since a rule line or an amendment changed its letter, is rejected, and none is proposed again until the condition is recorded once more: a person makes that notice with the form.
- A proposed notice is found from Work, which lists the twenty oldest proposals of a scope and counts the rest, or by opening its violation: the list of the violations marks none, as it marks no proposed closing. The Inspection agent's card and its line on the Agents page say nothing of notices.
- A run whose first `seen_again` was answered by the code before a patch keeps that code's steps to its end. None exists outside the tests today.
- A course is not continued as new: with a look a day its history reaches the server's limit after more than twelve years, and with `--look-every 5` after about six and a half hours, when the server ends it and the next round starts it again.
- A round of starting is one call to Temporal for each violation to follow, every ten minutes.
- The key rests on a finding's id being greater than those recorded before it. After the database's clock is set back a new finding can have a smaller id, the key stays as it was, and no notice is proposed for it: a person makes that notice with the form.
- Where the database's volume is removed by hand while Temporal's is kept, courses of a company that is gone stay open on a queue nobody asks, until `make reset`.
- The runner proposes a closing whether a notice waits or not, so both can wait for one violation: a person decides both, and the command refuses a notice of a closed violation.
- A person can make a notice by the form while a proposed one waits; the proposed one is then refused at its approval and can only be rejected.
- Two workers of one company started with different `--look-every` each give the looks they carry their own wait.
- Temporal's UI can start a workflow for any value: one that names no violation of the worker's company ends `not_found`; one that names a violation is looked at as any other; and a run of another type started there under a course's id keeps that violation from being followed until it ends.

## Rollback Plan

A revert of the merge. No migration, no step of the demo and no change to a hosted copy. Before the revert each proposed notice that waits is rejected in its pane; one that is left has no page after it and is rejected by a call of `reject_proposal`. Courses that run stay in Temporal's volume until `make reset`, and no worker asks their queue.

## Effort Estimate

About three to four days of build and half a day of the founder's session's checks. The plan had two to three: the block of the pane, its tests and the browser file are what it did not count. No model dollars. `make check` gains about a minute and a half.

## Out of Scope

- A zone of a company, and a day by it.
- A closing proposed by a course, and anything a course would do before a notice.
- A step of the demo, and a worker on a hosted copy.
- A signal or an update sent to a workflow, and the app as a client of Temporal.
- Continuing a course as new, and moving a running course to new steps.
- A mark for a proposed notice on the list of the violations, a count of them on the Agents page, and a mark for a proposed day that has passed.
- Sending a letter. The product sends nothing.

## Related

`docs/plans/2026-12-02-dspy-temporal-langgraph.md`, `docs/specs/s2-work-on-temporal.md`, `docs/specs/m4-7-1-inspections.md`, `docs/specs/m4-7-2-photograph-reading.md`, `docs/specs/m4-7-3-three-more-kinds.md`, `docs/specs/m4-2-2-owner-reply-agent.md`, `docs/specs/d1-look-of-the-screens.md`, `docs/decision-logs/0078`.

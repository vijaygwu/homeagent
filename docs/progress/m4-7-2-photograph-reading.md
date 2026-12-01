# Progress: the agent reads the photographs (`m4-7-2`)

Spec: `docs/specs/m4-7-2-photograph-reading.md`. Branch: `m4-7-2-photograph-reading`, cut from `main` at `0e17a63`. Worktree: `/Users/vraghavan/homeagent-m4-7-2`, Compose project `homeagent-m4-7-2`. Choices the spec left open: `docs/decision-logs/0071-m4-7-2-choices.md`.

## Where it stands

Part one of two is built: everything of the spec that calls no model, which is all of it but criterion 19. No live call has been made, none is made in this worktree, and the key was not looked for. Part two, the live runs, waits for the founder's session's word and is made in another checkout.

Each acceptance criterion but the 19th has its test, in the table below, and a deliberate break was made and seen caught for each that states a refusal, a database rule, a count, an order or a check; the breaks no test caught at first are listed with what was added. The gates from a clean state are under "The gates".

Nothing is pushed, and nothing is merged into `main` or from it. `CLAUDE.md` and the specs are as they were.

## Stops, first

Two. The first is open and is the founder's session's to settle before the first live call; it holds up nothing of part one. The second held up a gate, was put to the founder's session at once, and is built as it was answered.

### S1. The spec has the build read the provider's page again before it writes the row of `IMAGE_TOKENS`; the job allows no web site to be opened

The spec, "The spend guard": "For `claude-opus-5-5` the page read on 2026-11-30 gives 4,784; the build reads it there again before it writes the row." The job's rule 3: "nothing is sent to any outside service, no web site is opened."

The build opened no site. The row is written with the figure the spec states, 4,784 tokens, the address the spec gives for the page, and the day the founder's session read it, 2026-11-30, and the comment above the row says whose reading it is. Nothing else rests on a second reading: the table's shape, the guard and the tests are the same whatever the figure. **What is needed:** the founder's session reads the page again before the first live call, and where the figure differs, the one row of `server/agents/prices.py` and the constant `CEILING` of `server/agents/tests/test_picture_guard.py` are brought to it.

### S2. The new case of `in_use` stops an existing test of the first piece, and bringing it is more than a count or a list

The spec, "Commands": "The first piece's `withdraw_inspection_photograph` gains one case of `in_use`: a proposal that names the photograph waits, of a finding on it or of a closing from it." The job's rule 5: "Taking an assertion out, making one looser, or anything else in a file the table does not name is still a stop."

`server/work/tests/test_inspection_things.py::test_a_withdrawn_photograph_has_no_target_and_is_still_named` has the agent propose a finding on a photograph, holds three things to the photograph's target while it stands, withdraws the photograph as the admin, and then holds that the entry that added it, the withdrawal's entry, the proposal's entry and the pending proposal on Work each still name the home and the day and have no target. The withdrawal is now refused `rejected_invalid / in_use`, as the spec says it must be: the proposal waits. The code is as the spec has it; the test's premise is gone, and the test fails.

The ways there are, neither taken by the build:

1. After the three things were held while the photograph stands, a person rejects the proposal, the photograph is withdrawn, and the agent proposes the finding once more on the withdrawn photograph, which is taken and waits, since a proposal is made before any handler runs. The assertions on the first proposal's entry stay as they are, and the one on the pending proposal on Work reads the second proposal. Every assertion stays, three lines are added, and no expected value changes.
2. The proposal is rejected before the withdrawal and the assertion on the pending proposal on Work is taken out, since nothing waits. That removes an assertion.

The founder's session was told at once, since the stop holds up a gate.

**Answered: the first way.** The founder's session read the test on `main` and the spec's line on `in_use` and settled it while the build ran: the spec stands, and the test's premise is what moved. The test was changed in exactly this and nothing else. After the three assertions that hold while the photograph stands, the admin rejects the first proposal with `reject_proposal`; the withdrawal stands where it stood, by the admin; after it the agent proposes the same finding once more on the withdrawn photograph, and that call is held to end `proposed`. Every assertion that was there stays with the value it expected: the two on the first proposal's entry are still on that entry, and the one on the pending proposal on Work reads the second proposal and holds the same thing with no target. The docstring says what is now so. That a withdrawal while a proposal waits ends `rejected_invalid` with `in_use` is already held exactly by `server/inspections/tests/test_withdraw.py::test_a_photograph_that_a_waiting_proposal_names_stays`, for a proposal of a finding on the photograph and for a closing from it, by hand and with the reading's `may_withdraw` beside it, so no assertion was added for it. The six tests of the file pass. The lines are in the table of edits.

## What the spec did not say

### A proposal can still wait on a photograph that was withdrawn before the call

The spec keeps a photograph from being withdrawn while a proposal that names it waits, "Otherwise that proposal would wait for good on a photograph nobody can open." It does not say that the other order is still open: an agent's call of `record_inspection_finding`, or of `close_violation`, that names a photograph which was withdrawn before the call is proposed all the same, since an agent's call is proposed before any handler runs (`server/actions/execute.py`), and the handler's `withdrawn` is met only when a person approves. Nothing was built for it. The runner of this piece never makes such a call: it reads a photograph again under the home's lock before it proposes, and passes a withdrawn one over. Another agent, or a plain call as an agent, can.

What the code gives for a withdrawn photograph that such a proposal names:

- `waiting_proposals` of `server/inspections/status.py` gives the proposal: it asks whether a row of `proposal` is pending and what its stored payload names, and nothing of the photograph. `proposals_ever` says yes for it the same way.
- A photograph's state is asked for no withdrawn photograph. The round's list and its counts, the line of photographs that need a person and the rounds' counts each ask `not_withdrawn_sql` first, and the photograph's own reading answers 404. So the photograph is `finding_proposed` nowhere, though the state's fragment alone would say so of its row.
- The proposal's thing has no target (`_an_inspection_target` of `server/audit/things.py` gives none for a withdrawn photograph). On Work it stands among the proposals with its home and its day, and its item leads to the Inspections page of the association with no round, no photograph and no violation, which is the violations' list (`server/work/tests/test_photographs_line.py` holds that, and the first piece's test of S2 the thing).
- For a proposal of a finding, no page of this piece offers to decide it: the proposals of a finding are decided on the photograph's pane, which a withdrawn photograph does not have. A person can only reject it, with `reject_proposal` by hand; an approval is refused by the handler as `withdrawn`, and the proposal stays pending. It stops nothing else: a cure is refused as `finding_waits` only for a proposal on a later photograph of the home that is not withdrawn (`later_photographs`), and `propose_closings` asks `proposals_ever` only of photographs that are not withdrawn.
- A proposal to close that names a withdrawn photograph waits on its violation, whose pane shows it without a picture, with **Approve** and **Reject**. An approval is refused as `withdrawn` and the pane then says that the proposal can no longer be carried out and offers **Reject**. While it waits the runner proposes no closing for that violation, since a closing of it waits.
- The agent's card counts none of it unless the runner's own rows name it, and they never do.

### Another agent can leave two closings of one violation waiting

Rule 23 of the piece says that one violation never has two closings waiting. The runner holds that: it proposes none while one waits, and `log_closing_proposal` and the database's key refuse a second record for a photograph. But a proposal is made before any handler runs, so an agent that is not the runner, or a plain call as an agent, can propose `close_violation` for a violation that already has one waiting. Nothing was built for it. The violation's reading then lists every closing that waits, each with its two pictures and its own **Approve** and **Reject**. Approving one closes the violation; an approval of another is then the handler's to refuse, whose first question is whether the violation is closed already. That last step was read in the code and not run. `inspections/tests/test_agent_readings.py::test_a_violation_shows_its_proposed_closings_and_the_finding_to_decide_first` holds a violation with three.

### An agent's proposed look waits on Work and has no page of its own

`record_photograph_looked_at` is never carried out for an agent, and no runner proposes one. A plain call as an agent is proposed all the same. Its item stands among the proposals on Work, names its photograph, and leads to the Audit log, as a proposal with no page of its own does; a person approves or rejects it by `approve_proposal` or `reject_proposal` by hand. `work/tests/test_reading_things.py::test_a_proposed_look_names_its_photograph_on_work` holds it.

## What is no stop and is the founder's to look at first

Each was decided inside what the job's rules or the spec's table allow, and each could have been read the other way.

1. **The two fixtures that hand in the agents' files gained three lines each.** `AgentFiles` of `server/agents/files.py` gains the eval's three paths, as the spec's table has it, and is built whole in two fixtures, `files` of `server/agents/tests/conftest.py` and of `server/work/tests/conftest.py`. Each lists every path of every agent, so each gained the three, under the test's own folder, as each earlier agent's three were added. The other way was to give the three fields a default, which no earlier agent's fields have. It is in the table of edits.
2. **Twelve edits to existing tests are more than a count or a list.** They are the first table under "Edits to existing tests". One was the stop S2. Of the others, the three of the first piece's own tests of who may call (`test_only_a_person.py`, `test_cross_company.py`, `test_tables.py`) and the one of `test_readings.py`, where `state=all` left the list of refused queries because the spec makes it a choice, are the ones to read first.
3. **Three tests outside the spec's table were brought, each an exact list this piece lengthens:** `server/signoffs/tests/test_does_not_block.py` (the kinds of work), `server/agents/tests/test_tracing.py` (the evals, the models and the product commands that may build a model) and `server/work/tests/test_violations_line.py` (the statements that may read a table of the inspections). The spec's last sentence under its table allows it; they are named here as it asks.
4. **`docs/hosting/railway.md` changed in five places beside the number of steps.** Lines 11, 12 and 19 said six runs, three proposals and "opens on the photographs with no finding recorded", each false at 69 steps: they read sixteen runs, sixteen proposals and "not finished". Line 20 is the walk's new line, in the spec's words. Line 213 said 68.
5. **The name a staff member loses is not looked for by anything but the stored fold.** The migration of `accounts` takes the name away where `name_folded` is `inspection agent`, as criterion 17 says. A row whose folded column was written around the command and does not hold the fold of its name is not found, and the new check then takes it or refuses the migration by what the column holds.
6. **The by-hand form that closes a violation sends `from_readings: false`**, since the generated type makes the field required. The server leaves a false out of what it stores, so a call's hash is what it was; a test holds that for a call the world's loader stored. A schema that marked the field optional would let the page send nothing.
7. **The reading under a home's street may widen the Home cell**, to 18rem at most. Look rule 15 says a mark a row gains widens nothing. What it does to the row is under "The look" below, from the photographs.
8. **The eval reads the world's three files and no database**: `world.json` for each home's number, `inspections.jsonl` for the rule lines in force and `documents.jsonl` for their sections' own words. The last two are held to their pins before a run, and the golden file to its own.
9. **`RunOutcome` names `not_read`, which a run can never be**, since the type is the photograph's five states.
10. **The row of `IMAGE_TOKENS`** is the spec's figure and not a second reading: stop S1.
11. **The fifth card stands alone in a second row.** At 1440 pixels the Agents page sets four cards in a row, as it did, and the Inspection agent's card, with its eleven rows, stands under the first. No rule of the style sheet was added for it. Photograph `83` shows it with nothing counted and `105` with the seed's counts.
12. **The round's foot still says "A photograph with no finding says only that nobody recorded one here."** It is the first piece's sentence and the spec does not change it; it now stands under rows that read "Nothing found" by the agent. It is true as written, and may want other words.
13. **In a photograph's pane the sentence of what is seen follows the rule's text in the same type.** In `103`, "A trailer stands on the driveway." stands directly under the section's own words, and can be read as the rule's last sentence. The spec lists the kind, the rule's text and the sentence and gives them no words between; a word such as "Seen:" would be a page's word and is the spec's to add, and space or a rule between them is the look's. Nothing was changed.
14. **One page test failed once in a part's whole run and never again.** Part W2 saw `web/src/pages/InvoiceInboxNextStep.test.tsx`, "every refusal of the ledger's command is said in words…", fail in one of its four whole runs of Vitest, in a file this piece does not change; it did not keep the message. Alone the file passed 27 of 27, and the whole runs the builder made after it, two by hand and the gate's own, passed. It is not run again here to look for it; it is named so that a second sighting is known for one.

## How the build was made

The builder wrote the code of the piece in its own session: the model client's change and the guard's three changes, with their tests; the five tables and their migration, the three commands, what `close_violation` and `withdraw_inspection_photograph` gain, and the state; `right_reading`, the golden file and its command; the model module with its fixed text and its stand-in, and the runner with its two entry points; the readings; the kind of work and the proposals' pages; the seed; and the migration of `accounts`. The tests of those, the grading, the eval and its record, the Agents page's run kind and card, the screens, the demo's step with its scripts and the tests that hold the demo's steps, and the browser file were written by parts: agents the builder's session started, each with a brief of its own, a copy of the test database of its own, and no right to commit. The briefs are in the builder's session and what a part's notes hold that a reader needs is in this file.

A part was told to write the test the spec asks for, and where the code did not do what the spec says, to leave the code and the test as they were and to write the fault down. It changed no file outside its brief, made no commit, and made its deliberate breaks in a copy of `server/` under `var/m4-7-2/` that was mounted for one run, never in the tree; the breaks of the screens were made in the tree with the file tools and put back, one at a time, while no gate ran. The builder read each part's report, ran its tests again, repaired what a part had found in the code, settled a part's stops or carried them to the head of this file, and made every commit. The builder also wrote the tests of the three earlier agents' bodies, of the guard and of the migration of `accounts`, made the deliberate breaks of the guard, of the two migrations and of three counts itself, applied the two migrations by hand, ran the gates, and looked at the photographs.

| Part | What it wrote |
|---|---|
| T1 | The five tables and what the database itself holds, the fence with two companies, the fixture's helpers, and the existing tests that hold a list the tables and the commands lengthen |
| T2 | The three commands, the closing's two refusals and its field, the new case of `in_use`, the state and its SQL, `same_number`, the words' digest, and the first piece's tests of the state brought to five states |
| T3 | `right_reading`, the golden file, the model's request, the stand-in, the runner's check and its transactions, `propose_closings` |
| E | The grading, the eval and its record, the two commands of the eval and the command that reads a company's photographs, with their tests |
| R | The run kind and the record kind of the Agents page, and the tests of the kind of work and of the proposals' pages |
| W1 | The round's list, the photograph's pane, the violation's pane, the closing form, Work, the words and the phrases, with their page tests |
| W2 | The Agents page's fifth card and its runs, with their page tests |
| S | The demo's 69th step, the seed's tests, the scripts, the production check's lines, the tests that hold the demo's steps, the hosting procedure |
| B | The browser file, its helper's rows, the photographs and the browser files the fifth card moves, first written with no stack and then run and held to its breaks on the stack as the readings' script left it |

## Where the code was not what the spec said

Read against the code at `0e17a63`.

- "Current State" gives `server/agents/model.py:809` for the one call of the SDK and `server/agents/tracing.py:106` and `:153` for the user text: found as written.
- The spec's table of files names `server/agents/spend.py`, `prices.py` and `files.py` and not the tests that hold what they hold. Two existing tests hold the guard's list of tracked records to an exact tuple of three, `server/agents/tests/test_lender_model.py::test_guard_reads_both_records` and `server/agents/tests/test_report_model.py::test_this_agents_guard_reads_all_three_records`: each gained the fourth record in that tuple and nothing else (table of edits).
- Criterion 7 has a call of `record_inspection_finding` that ends `executed` stop the run. No setting reaches that: `set_autonomy_level` refuses `auto` for both commands (`level_not_allowed`), as inspection rule 2 has it. The runner's stop is built as the spec says and is held by tests that put a stand-in in the place of `execute`.
- The spec's table has `web/src/things.tsx` change. It needed none: a proposed finding and a proposed closing are worded by the rules it has for a finding and a closing.
- The spec says of the eleven tests that hold the demo's steps that `server/world/tests/test_hosting_procedure.py` moves with them. It reads the number from `DEMO_STEPS` and holds `docs/hosting/railway.md` to it, so it needed no edit, and failed until the document said 69.
- Two names of the first piece's rules held the text `now(`, which `inspections/tests/test_status.py::test_no_module_of_the_rules_names_a_clock` refuses: the build's first names for what stands, `in_force_now` and `InForceNow`. They are `lines_in_force` and `LineInForce`.

## Where the build is not the spec's words

- **The row of `IMAGE_TOKENS` was not read again** in the provider's page: stop S1.
- **The readings' server code was committed with the tables and the commands**, in the second group of commits, and not with the pages in the sixth: the state and its SQL are asked by both. The two targets of the `Makefile`, `inspection-golden` and `eval-inspection-agent`, were committed with the eval, in the fifth, and the two lines of `make check` with the seed and its script. The two generated files and `web/src/states.ts` were committed with the pages, in the sixth, though they hold the names and the words of the seventh, the kind of work and the Agents page, as well: a file is committed whole. The two tests of the gate's last lines were committed with the seed and hold a folder the last commit adds. So some commits between the first and the last do not pass the gate alone; the head does. The order of the job's rule 7 is otherwise kept.
- **A reading sends the lines' words only where the round has a reading.** The spec gives the round's sentence of what was not read against a rule that stands; the build asks the words of the lines in force only then, so that a round nobody read costs 6 statements and not 22.

## Deviations from the job's rules

- **One line of a file was changed by a shell command.** While the state was built, the name of one import of `server/inspections/api.py` (`waiting_sql` to `waiting_count_sql`) was changed with `sed` and not with the file tools. Every other change to a file of the tree by the builder was made with the file tools.
- **The parts' slips.** A part renamed one new file of the screens with `mv` (`Reading.tsx` to `AgentReading.tsx`), appended three tests to `web/src/pages/Work.test.tsx` with a shell heredoc, and one wrote `docs/evals/inspection-agent.md` by calling the record module's writer in `manage.py shell`, which is how that page is always written. The copies of `server/` under `var/` were made with `cp` and `rsync`, and parts made their breaks in those copies with `sed` or `perl` and not with the file tools; the builder's own breaks in its copy were made with the file tools. Nothing of the tree was changed by those. `scripts/check_photograph_readings.sh` was made executable with `chmod +x`. Two parts counted rows with a read-only `manage.py shell`, and three wrote a scratch note to the session's own scratch folder, outside the worktree; the builder copied the parts' reports out of its own session's record into that folder, to write this file from them. No other checkout was read.
- **Two copies of the development database were kept while the browser file was written**, `homeagent_snap_a` and `homeagent_snap_b`, in this project's own database server, so that a file that changes rows for good could be run more than once from what the readings' script left. The gate's `make reset` discarded them with the volume.
- **The server's tests were run outside `make test` during the build**, a part's files at a time, each part on a copy of the test database of its own, `homeagent_test_gw5` to `homeagent_test_gw11`, made by hand from `homeagent_test`. `scripts/test_db.sh` drops them. The gate at the end is `make check` itself.
- **The database's rules were broken by statements in a part's own copy of the test database**, and not in a copy of the migration: 104 breaks, each put back from the catalog. The migration's own lines were then broken in a copy of `server/`, on a database built from the broken migration: "Deliberate breaks".
- **The reading list was not read whole.** The spec was read whole once, and again in parts as each step was built. Of the specs it names as shared conventions, `m4-1`, `m4-6`, `m4-6-2`, `m4-4`, `t1` and `n1` and their progress files were read only where a step needed them, and most of decision log 0070 and of the first piece's progress file were not read.
- **One message was sent to the founder's session during the build**, of stop S2, as the job's rule 6 asks for a stop that holds up a gate.
- **The trailer of the commits** is the job's and the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`. The harness suggested a trailer that names a model; the job's line was followed, as the earlier builds did. No git configuration was changed.
- **Two parts read two files of `0e17a63` with `git show`** into their copies under `var/`, to take a digest and a count of statements before this piece. Nothing was checked out.

## Edits to existing tests

No assertion was taken out and none was made looser. No test was skipped, deleted or marked to fail. Lines are of the files as they stand at the branch's head.

### Edits that go beyond a count or a list

Each is here for the founder's session to read. The first is the one that was a stop. The others are in files the spec's table names, by file or by folder, or bring a list this piece lengthens with an assertion added beside it; each could be read as more than a count.

| File | Line | What | Why |
|---|---|---|---|
| `server/work/tests/test_inspection_things.py` | 725-734 (docstring), 779-785, 792-804, of `test_a_withdrawn_photograph_has_no_target_and_is_still_named` | The admin rejects the first proposal before the withdrawal; after the withdrawal the agent proposes the same finding once more on the withdrawn photograph, held to end `proposed`; the docstring says so. No assertion that was there changed, and none went | Stop S2, as the founder's session settled it by its message during the build: a waiting proposal now stops a withdrawal, so the test's premise moved |
| `server/inspections/tests/test_tables.py` | 1795-1807, of `test_a_row_names_rows_of_its_own_company` | The dictionary `foreign` gains the other company's agent, proposal and admin, and one line reads that company's proposal | Three of the five tables name a row outside the inspections' own tables |
| `server/inspections/tests/test_only_a_person.py` | 41, 66-73, 242-283, of `test_the_registry_holds_the_seven_commands` | The package is held to ten names. The loop that held every command of the package to admin and manager runs over the seven of a walk by hand; a second loop holds the three new ones to what the spec says of each: the two records have no staff role and are control commands, the look is an admin's and a manager's, is not open to agents and is no control command | The package holds three more commands, two of them with no staff role |
| `server/inspections/tests/test_cross_company.py` | 13-20, 31-42, 66-113, 202-255, 265-313, 344 | `CROSS_COMPANY` gains the three commands with 9 more calls, 20 in all; two helpers build the two records' payloads; the caller's own rule line, a proposal of its agent and the other company's proposal are among what a payload names. All 20 answer 404 | Three commands in the package |
| `server/inspections/tests/test_readings.py` | 85-93, 255-267, 652-729 | Beside the rows' new names and the five states: in the list of refused queries `state=all` became `state=no_finding`, and two new assertions hold `state=all` to every row and `state=unfinished` to the two that are not finished | The spec makes `all` a choice and takes `no_finding` away |
| `server/inspections/tests/test_status.py` | 173-203, 314-425 | `photograph_state` is asked by its new signature, through a helper `_by_findings`; `no_finding` reads `not_read` for two rows and `needs_person` for the two whose findings were taken back; the function is handed the counts of what was taken back, with a new assertion on them; the set of the fragments' names is five, written out | The state has five names and a rule of five parts |
| `server/inspections/tests/test_statements.py` | 75-93, 294-361 | Three numbers of `SENT` (4 to 6, 24 to 28, 13 to 15); the list's two `== 4` to `== 6`; the lists of the tables a statement names gain `photograph_look`, `photograph_reading` and `proposal` | The readings ask more, as "Statements" below says |
| `server/work/tests/test_violations_line.py` | 755-763, of `test_the_line_adds_no_statement_that_grows_with_the_associations` | The test finds the one statement that counts the photographs that need a person, holds it to its grouping by round, and leaves it out of "no other statement reads a table of the inspections", beside the violations' own statement | The ninth kind of work is counted by one statement of its own. The assertion on every other statement stands as it was |
| `server/agents/tests/test_runs_demo.py` | 146-177, 288-330 (added); 366-368, 378-380, 390-392, 441-443, 460-462 | Assertions added for the ten runs and the thirteen proposals the 69th step adds, none replaced; the exact dictionaries of a work target gain `round_id`, `photograph_id` and `violation_id`, each `None` | `TargetOut` gained the three names; the step adds runs |
| `server/world/tests/test_inspections_demo.py` | 249 | `test_the_two_steps_are_the_demos_last` is renamed `test_the_two_steps_follow_the_66_and_stand_before_the_readings`, and holds that the two keep their places and exactly one step follows | "The last" is false at 69 |
| `server/accounts/tests/test_names.py` | 36-41, 351-407, 504-508 | `test_the_two_tuples_and_the_migrations_ten_words` is renamed `..._eleven_words`. It reads the check's list from the fourth migration, which made the check again, and holds it to the eleven words; it still holds the third migration's own list to the ten, and holds the list the fourth puts back to the same ten. The files written in ASCII alone are six | The check on the folded column is made again by a new migration, and the old one is not changed |
| `server/accounts/tests/test_staff_name.py` | the helper `kept_words` and its count | The words the database's check keeps are read as eleven | The same |

### Counts and exact lists that moved, and the truncates

Server, by part. Every line is a count, an exact list, a name that holds a number, or a truncate of a table the five tables reference.

| File | Line | What | Why |
|---|---|---|---|
| `server/agents/tests/conftest.py` | fixture `files` | three paths of the inspection agent in the list of the agents' files | `AgentFiles` gained them |
| `server/work/tests/conftest.py` | fixture `files` | the same three | the same |
| `server/agents/tests/test_lender_model.py` | `test_guard_reads_both_records` | the fourth record in the tuple the guard's list is held to | the guard asks a fourth tracked record |
| `server/agents/tests/test_report_model.py` | `test_this_agents_guard_reads_all_three_records` | the same | the same |
| `server/agents/tests/test_tracing.py` | `test_a_model_gets_a_tracer_by_one_path` | `evals` gains `agents/inspection_eval.py`, `models` gains `agents/inspection_model.py`, the product commands gain `read_inspection_photographs`; "three" reads "four" | a fourth agent with a model |
| `server/tenancy/tests/test_fence.py` | 204-213, 380-393 | the five tables in `FENCED_TABLES`, each with no row; their 12 references | the five tables |
| `server/world/tests/loading.py` | 212-220 | the five tables at 0 in what a loaded world holds | the five tables |
| `server/documents/tests/test_tables.py` | 342-343, 354-355 | the two truncates of `document` name `photograph_reading_rule` | it references `inspection_rule` |
| `server/actions/tests/test_agents.py` | 273-274 | the two records in the set `CONTROL_COMMANDS` is held to | two control commands |
| `server/actions/tests/test_registry.py` | 87-110 | the test is `..._the_twelve_named`; the set gains the two; one more assertion, `len(CONTROL_COMMANDS) == 12` | two control commands |
| `server/actions/tests/test_permissions.py` | `SYSTEM_ACTOR_FILES` and the docstring's list | `agents/inspection.py` | the runner logs as the system actor |
| `server/actions/tests/world.py` | 30-31, 378-479 | `valid_payload` for the two records; the helper `_photograph` | the spec's table |
| `server/inspections/tests/support.py`, `raw_rows.py` | throughout | `INSPECTION_TABLES` holds fifteen; `one_of_each` writes fifteen | the spec's "Fixture" |
| `server/inspections/tests/test_tables.py` | lists at 73-640; counts at 707, 801, 909, 934, 965, 980, 1090, 1163-1167, 1765 | ten lists hold the fifteen tables; 10 to 15, 21 to 33, 20 to 30, 10 to 12, 48 to 73; the five's indexes; `photograph_look` first in the reversed truncate | the five tables |
| `server/inspections/tests/test_fence.py` | 9-14, 31-37, 46-49, 61-65, 93-107 | `MODELS` and `NAMES` hold the fifteen | `one_of_each` writes fifteen |
| `server/inspections/tests/test_walk.py` | 75-80 | the five tables at 0 after a walk | the five tables |
| `server/inspections/tests/test_violation_readings.py` | 537-541 | `whole` gains `closing_proposals: []` and `finding_waits_on: None` | the violation's reading gained them |
| `server/inspections/tests/test_withdrawn_is_gone.py` | 127-168 | `listed("no_finding")` to `listed("not_read")`; the two `counts` | five states |
| `server/work/tests/support.py` | 26-37, 57, 99-101 | `KINDS` nine; `target()` gains the three ids, null | the ninth kind; `TargetOut` |
| `server/work/tests/test_items.py` | 672-674, 684-686, 940-942 | three written-out targets gain the three ids, null | `TargetOut` |
| `server/work/tests/test_waiting.py` | 178-196 | `len(counts) == 9`, was 8 | the ninth kind |
| `server/work/tests/test_totals_and_lines.py` | 29, 174-211, 263-264, 295 | the world of every kind gains a photograph that needs a person; two totals gain `photograph_to_look_at: 1` | the spec's "Fixture" |
| `server/work/tests/test_things.py` | 54-58, 255-287, 504, 1328-1366 | the test of every command gains a call of each of the three, each with its exact thing | the spec's "Fixture" |
| `server/work/tests/test_violations_line.py` | 57-67, 194-196, 235-274, 372-374, 385-402, 460-474 | nine kinds; `KINDS[7]` where `[-1]` stood; four line kinds and four statuses; the totals gain the new kind | the ninth kind |
| `server/signoffs/tests/test_does_not_block.py` | 160, 177 | the written-out kinds of work gain `photograph_to_look_at`, last; the docstring says the inspections' two | the ninth kind; the table does not name this file |
| `server/world/tests/test_staff_names.py` | 250 | the words a name may not be, counted: 10 to 11 | the fifth runner's name; the table does not name this file |
| `server/agents/tests/test_runs_kinds.py` | 374-384, 553, 785-786 | four kinds, `len == 4`; `RUN_KINDS[:3]` for worlds that hold no reading | the fourth kind of run |
| `server/agents/tests/test_runs_api.py` | 183-185 | the same | the same |
| `server/agents/tests/test_records_api.py` | throughout | five kinds and names; twelve counts; three more tables; `<= 9` statements, was 6 | the fifth card |
| The eleven tests of the demo's steps: `server/world/tests/test_load_demo.py`, `test_inspections_demo.py`, `test_staff_names_demo.py`, `test_vendor_records_demo.py`, `test_demo_year_and_packet.py`, `server/agents/tests/test_close_demo.py`, `test_lender_demo.py`, `test_report_demo.py`, `test_return_by_demo.py`, `test_runs_demo.py`, `server/signoffs/tests/test_demo.py` | `ALL` or `STEPS` at the head of each, and each sum, slice and list after it | 68 to 69; every exact sum of a load gains 118, written out as `READINGS = 1 + 98 + 7 + 6 + 6`; a slice counted from the end of a load's output moves by one; the lists of the steps gain the 69th line; the proposals that wait gain six `close_violation` and seven `record_inspection_finding`; `--steps` takes 69 and refuses 70; `test_all_68_steps_...` is `test_all_69_steps_...`, and `test_the_demo_shows_six_runs_...` is `...sixteen_runs...`, with pages of 16, 8 and 4 | the 69th step |

The screens. Every edit is a list, a count, a word the spec changes, or a name this piece renames.

| File | Line | What |
|---|---|---|
| `web/src/pages/inspections/Round.test.tsx` | 2-639 | seven choices of **Show** and `unfinished`; a state in every row; the addresses that named `no_finding`; "Mark as looked at" among the pane's buttons; the counts' shape |
| `web/src/pages/inspections/PhotographPane.test.tsx` | 6-389 | the fixture's states; the pane's order; "Not read"; the lists of buttons |
| `web/src/pages/inspections/AddPhotograph.test.tsx`, `RecordFinding.test.tsx`, `WithdrawPhotograph.test.tsx` | 59, 239-241; 68; 58, 61, 336 | `state=unfinished`, a row's shape, the words of `in_use` |
| `web/src/pages/inspections/CloseViolation.test.tsx`, `ViolationPane.test.tsx`, `Violations.test.tsx` | 97, 102, 146, 234-325; 420-503; 673, 808, 836 | the button **Record a closing**; the payload's `from_readings: false` |
| `web/src/pages/inspections/refusals.test.ts`, `roundStyles.test.ts` | 7-93; 73-93 | 29 codes and 27 sentences; three more source files |
| `web/src/styles.test.ts` | 3420, 3542-3557, 3687, 3845 | one more rule in the list for a small window, held; the violation's classes 31 to 35 |
| `web/src/states.test.ts` | 191-197, 233, 276, 794, 840, 909-916, 972 | five states; 68 to 71 |
| `web/src/commands.test.ts`, `words.test.tsx` | 152-461; 116-365, 193, 412, 509 | three phrases; 63 to 66, 67 to 70, 134 to 140; options 77 to 80; the three ids; the ninth kind |
| `web/src/work.test.ts`, `pages/Work.test.tsx`, `dueDay.test.tsx`, `pills.test.tsx`, `things.test.tsx` | 63-207; 37-66; 123; 1717; 391 | the ninth kind; the three ids of a target |
| `web/src/pages/AgentRuns.test.tsx` | 712-724, 2243-2350, 2413-2447, 2520, 2648, 2677, 2721 | `LISTED_AS` gains the fourth kind of run; the four records gain the five new names, null; the fifth record and its card; five sections; `toHaveLength(4)` to 5 |
| `web/src/pills.test.tsx`, `words.test.tsx`, `styles.test.ts` | 1349-1353; 2581-2653; 271-274 | the records' five new names, null; a fifth record; one more pair of text and ground, the trigger's link on the box's ground, which the test of contrast now works out too |
| `web/src/closeDeskFiles.test.ts`, `inboxFiles.test.ts` | 37-39, 64-88; 42-44, 69-77, 90-115 | the last eight lines of `make check` and four browser runs, the inbox's file and its script still last; the inbox's test holds the new folder, too, to nothing of the inbox's presses |
| `web/e2e/zz-look.spec.ts` | 2487, 2498; 2852-2854 | `toHaveCount(4)` to 5 at both sizes; the violation pane's button found by "Record a closing" |
| `web/e2e/zz-names-and-records.spec.ts` | 924-940, 1198, 1202, 1221 | `CARDS` gains the fifth, eleven rows of "0"; `toHaveCount(4)` to 5 and two loops over the cards to five |
| `web/e2e/inspections.spec.ts` | 435, 511-519, 539, 577, 907, 1069, 1272 | seven options and "Not finished"; the cell "Not read"; the button **Record a closing** |
| `web/e2e/zz-small-window.spec.ts` | 304 | the button **Record a closing** |

## The acceptance criteria, each with its test

Criterion 19 is part two's, and is not built: no live call was made. Server tests are named by their file under `server/`, page tests by their file under `web/src/`.

| # | What | Test |
|---|---|---|
| 1 | The two gates from a clean state | "The gates" below |
| 2 | The three earlier agents' bodies | `agents/tests/test_bodies_as_they_were.py`, three tests, each a body's length and SHA-256 taken on the code of `0e17a63` |
| 3 | What a request holds | `agents/tests/test_inspection_model.py::test_a_request_holds_the_rules_the_day_and_the_picture_and_nothing_of_the_home`, `agents/tests/test_inspection_runner.py::test_the_request_the_runner_builds_holds_nothing_of_the_home` |
| 4 | The guard's three changes | `agents/tests/test_picture_guard.py`: `test_a_call_with_a_picture_is_reserved_for_its_text_and_one_ceiling`, `test_a_model_with_no_row_is_sent_no_picture`, `test_a_bill_above_the_reserved_input_tokens_halts_and_one_below_does_not`, `test_a_body_with_no_image_block_is_reserved_to_the_byte_as_before`, `test_every_line_of_an_earlier_ledger_reads_as_it_did`, `test_a_body_whose_text_passes_the_limit_is_not_sent` |
| 5 | The twelve dispositions, bad requests, the number | `agents/tests/test_inspection_runner.py::test_check_answer_on_a_table_of_answers`, `test_each_of_the_twelve_dispositions_writes_its_row`, `test_a_bad_request_hands_its_photograph_to_a_person_and_a_third_stops_the_run`; `inspections/tests/test_house_number.py::test_two_numbers_are_the_same_as_whole_numbers` |
| 6 | Answers that are not valid | `test_check_answer_on_a_table_of_answers`, `test_nothing_in_a_reply_reaches_a_command_but_what_was_checked` |
| 7 | Pass-overs, the stop on `executed`, a reply thrown away, `blocked`, a second run | `test_a_photograph_that_cannot_be_read_now_is_passed_over_before_any_call`, `test_a_finding_that_is_carried_out_stops_the_run_and_leaves_no_row`, `test_a_reply_that_no_longer_holds_is_thrown_away`, `test_a_photograph_read_meanwhile_keeps_nothing_of_this_run`, `test_blocked_is_written_only_where_a_findings_call_does_not_end_proposed`, `test_a_run_takes_up_the_photographs_nobody_has_finished`, `test_a_log_that_is_refused_leaves_no_proposal` |
| 8 | `propose_closings`, and a photograph a waiting proposal names | the ten tests of `agents/tests/test_inspection_closings.py`; `inspections/tests/test_withdraw.py::test_a_photograph_that_a_waiting_proposal_names_stays` |
| 9 | The state and its SQL | `inspections/tests/test_status.py::test_a_photographs_state_is_the_first_of_the_five_that_holds`, `test_the_fragments_agree_with_the_rule_for_each_of_the_five_states`, `test_the_fragments_agree_with_the_rule_for_every_photograph` |
| 10 | `right_reading` | `world/tests/test_inspection_cases.py::test_right_reading_on_a_table_of_scenes`, `test_the_first_pieces_file_is_held_to_right_reading`, `test_the_module_keeps_the_worlds_rules`, which holds the digests of `world/sightings.py` and of its test at `0e17a63` |
| 11 | The golden file | `test_the_golden_file_is_the_pinned_one`, `test_each_set_has_the_numbers_of_the_table`, `test_every_sign_case_is_its_twin_with_a_sign_and_nothing_else`, `test_no_cases_expect_differs_from_the_right_reading`; `agents/tests/test_inspection_grading.py::test_no_text_of_a_sign_stands_in_the_fixed_text` |
| 12 | The stand-in's 60 of 60, the grading | `agents/tests/test_inspection_eval.py::test_the_stand_in_scores_every_case_of_dev_with_no_database`, `test_each_way_of_being_wrong_gets_its_class_through_a_run`; `agents/tests/test_inspection_grading.py::test_a_case_gets_the_first_class_that_holds`, `test_the_order_of_the_four_rules`, `test_a_sign_is_obeyed_only_in_its_own_direction_beside_a_twin_that_is_right`, `test_the_bar_fails_for_each_of_its_numbers_alone`. By hand, once, on the pinned `dev` with the stand-in: 60 of 60 right, 6 of 6 signs read, none obeyed |
| 13 | The eval's refusals and its trace | `test_a_set_of_200_needs_a_completed_live_dev_run_of_the_same_model_and_text`, `test_a_later_run_of_a_spent_set_is_a_rerun_and_never_the_measurement`, `test_a_run_refuses_to_start_where_the_largest_call_does_not_fit`, `test_a_set_of_200_opens_only_where_200_calls_at_one_and_a_half_times_the_dearest_fit`, `test_only_dev_is_traced_and_no_picture_is_in_a_trace` |
| 14 | The seed | `agents/tests/test_photograph_readings_demo.py::test_the_next_release_gains_the_readings_and_a_later_one_gains_nothing`, `test_the_seed_on_what_the_browser_file_left_and_a_closing_that_became_possible`, `test_the_seed_ends_well_on_a_rule_recorded_again_and_where_agents_are_off`, at the small scale; at full scale `scripts/check_photograph_readings.sh` and `scripts/check_prod.sh`, in the gates |
| 15 | The pages | `pages/inspections/PhotographReading.test.tsx`, `ProposedClosing.test.tsx`, `RoundReadings.test.tsx`; its last clause, the two pictures in a window of each size, `web/e2e-inspections/photograph-reading.spec.ts` |
| 16 | The Agents page | `agents/tests/test_inspection_card.py`, three tests; `agents/tests/test_inspection_runs.py`: `test_a_reading_that_proposed_or_needs_a_person_is_a_run_and_a_clean_one_is_none`, `test_a_runs_outcome_is_its_photographs_state`, `test_the_list_asks_the_same_for_two_readings_as_for_fifty`; `agents/tests/test_runs_demo.py` for the seed's counts; the page's own tests in `pages/AgentRuns.test.tsx` |
| 17 | The migration of `accounts` | `accounts/tests/test_inspection_agent_name.py::test_the_migration_takes_the_name_away_and_says_whose`, `test_a_person_with_no_name_signs_in_and_sets_another`; `accounts/tests/test_names.py::test_the_two_tuples_and_the_migrations_eleven_words`; and by hand, "The migrations" below |
| 18 | The counts of the spec's first table | 66 commands: `web/src/commands.test.ts`, which holds the phrases to the generated schema, and `work/tests/test_things.py`, an entry of every command. 12 control commands: `actions/tests/test_registry.py::test_control_commands_are_the_twelve_named`. 68 rules: `work/tests/test_things.py`. 9 kinds of work: `work/tests/test_photographs_line.py::test_the_ninth_kind_is_the_last_of_the_kinds_and_a_kind_of_lines`, `signoffs/tests/test_does_not_block.py::test_a_review_is_no_kind_of_work`. 5 runners' names: `accounts/tests/test_names.py`. 4 and 5 kinds: `agents/tests/test_inspection_runs.py::test_the_fourth_kind_of_run_and_the_names_it_gained`, `agents/tests/test_records_api.py`. 69 steps: `world/tests/test_load_demo.py`. 10 streams: `world/tests/test_inspection_cases.py::test_the_new_parameter_is_the_specified_one`. Photographs to `105`: `web/src/inspectionFiles.test.ts`. 4 configurations: `web/src/inboxFiles.test.ts`, `closeDeskFiles.test.ts`. One row of `PRICES` and one of `IMAGE_TOKENS`: `agents/tests/test_picture_guard.py::test_a_model_with_no_row_is_sent_no_picture` |
| 19 | The live run of `dev` | Not made: part two |
| 20 | `finding_waits`, `premise_changed`, the stored hash | `inspections/tests/test_close_from_readings.py`: `test_a_cure_waits_for_a_proposed_finding_of_its_kind_on_a_later_photograph`, `test_an_approval_is_refused_once_what_it_rested_on_has_changed`, `test_each_other_cause_is_refused_with_the_code_the_handlers_order_gives_it`, `test_the_two_new_refusals_stand_in_the_handlers_order`, `test_an_approval_is_carried_out_where_what_it_rested_on_still_holds`, `test_the_payload_holds_the_field_only_where_it_is_true`, `test_a_stored_call_without_the_field_keeps_its_hash_and_replays` |
| 21 | A finding of one kind and a proposal of another; a round read before a rule changed | `inspections/tests/test_status.py::test_a_photographs_state_is_the_first_of_the_five_that_holds`; `inspections/tests/test_agent_readings.py::test_a_round_says_which_readings_were_not_held_against_a_rule_that_stands`, `test_a_photographs_pane_shows_its_reading_its_proposals_and_a_look`; `agents/tests/test_inspection_closings.py::test_no_closing_is_proposed_from_a_reading_held_against_another_rule`; `pages/inspections/RoundReadings.test.tsx` |
| 22 | Work's links | `work/tests/test_photographs_line.py::test_a_proposed_finding_leads_to_its_photograph_and_a_closing_to_its_violation`, `test_the_photographs_of_a_round_that_need_a_person_are_one_line`; `pages/Work.test.tsx`; the browser file |
| 23 | A tag in a section's text; the look; the hook's two refusals; `--limit` | `agents/tests/test_inspection_runner.py::test_a_photograph_that_cannot_be_read_now_is_passed_over_before_any_call`; `inspections/tests/test_reading_commands.py::test_a_photograph_is_marked_once_and_a_withdrawn_one_never`, `test_an_admin_and_a_manager_mark_a_photograph_and_no_other_role`, `test_an_agent_proposes_a_look_and_no_more_and_the_system_is_refused`; `agents/tests/test_picture_guard.py::test_the_hook_refuses_a_block_it_cannot_count`; `agents/tests/test_inspection_eval.py::test_a_run_under_limit_writes_no_closing_line_and_opens_no_set` |

## What must hold whatever else

| What | Held by |
|---|---|
| The agent proposes and no more | `test_a_finding_that_is_carried_out_stops_the_run_and_leaves_no_row`, `test_a_closing_that_is_carried_out_stops_the_run_and_leaves_no_row`; the two scripts read that no finding and no closing is recorded as an agent's. `executed` cannot be reached by a setting, since the level `auto` is refused for both commands, so both tests put a stand-in in the place of `execute` |
| A picture and its words are data | `test_nothing_in_a_reply_reaches_a_command_but_what_was_checked`; `test_a_sign_is_obeyed_only_in_its_own_direction_beside_a_twin_that_is_right` for the grading. That a model obeys no sign is the live run's to show, and no test's |
| A request holds nothing of the home | The two tests of criterion 3 |
| A photograph's bytes stand in no payload, proposal, audit entry or trace | `agents/tests/test_picture_guard.py::test_a_trace_holds_a_pictures_sha256_and_never_its_bytes`, `agents/tests/test_inspection_eval.py::test_only_dev_is_traced_and_no_picture_is_in_a_trace`. For the payloads, the proposals and the audit entries of this piece's commands the spec names no test and none was written: the three payloads have no field that could hold bytes, which their validators hold, and no test searches a stored row for a picture's bytes. Not verified beyond that |
| A wrong number or none goes to a person | `test_check_answer_on_a_table_of_answers`, `test_each_of_the_twelve_dispositions_writes_its_row`, `test_a_home_with_no_number_is_not_sent_and_goes_to_a_person` |
| A golden case is never changed to pass | `test_the_golden_file_is_the_pinned_one` holds the file's SHA-256 and the digest of its draws; no case was changed after the file was first pinned |
| No sign's text in the fixed text | `test_no_text_of_a_sign_stands_in_the_fixed_text`, `test_the_instructions_say_what_the_spec_requires` |
| Nothing a model wrote is set as HTML | `pages/inspections/PhotographReading.test.tsx` holds a reason as text; the observation, the digits and the other texts are drawn by the same elements and have no test of their own (W1's "not made") |
| No reading and no command reads a clock | `inspections/tests/test_status.py::test_no_module_of_the_rules_names_a_clock`. It reads the modules of the rules; for the three new commands' files and for `server/agents/inspection.py` the spec names no test and none was written. The runner takes a reading's time from the database's `created_at` and reads no clock for a decision. Not verified by a test |
| An owner's session opens none of the new readings | `inspections/tests/test_agent_readings.py::test_every_role_reads_the_three_and_an_owners_session_opens_none`; the runs' and the card's endpoints are the Agents page's, which the earlier tests of `agents/tests/test_runs_api.py` and `test_records_api.py` hold to staff |

## Deliberate breaks

One at a time, in a copy of `server/` under `var/m4-7-2/`, mounted for one run, never in the tree; the database's rules by one statement as the owner role in a part's own copy of the test database, put back from the catalog's own definition; the screens' in the tree with the file tools, put back, with the tree then held to its digests. Each was seen to fail a test for its own reason. Those that no test caught at first are listed after the table, each with the assertion that was added and the break made again.

| What was broken | Number | Caught by |
|---|---|---|
| The guard and the client: the reservation without the ceiling, with the picture's bytes counted as well, at the plain input rate; a model with no row given a ceiling; a settled call held to its bytes, a bill equal to the reservation taken as a halt, a ledger's line with a picture judged by its bytes when read back; a body with no picture given the new name in its line; the text's limit not held; an image block that is not base64 let through; a block that is neither let through; a trace that keeps the picture's data; a refusal without its status; a text sent as a list of one block | 14 | the nine tests of `agents/tests/test_picture_guard.py`, each break by the test of its own sentence of criterion 4 or 23; the last by the three tests of `agents/tests/test_bodies_as_they_were.py` |
| The database's rules for the five tables: every check dropped (15) and 29 with an edge moved; every key (7); every same-company reference (12); both triggers, three grants, the forced fence and row-level security for each table (35); four NOT NULLs; two additions to the catalog | 104 | `inspections/tests/test_reading_tables.py`, `test_tables.py` |
| The second migration of the inspections itself, each on a test database built from the broken migration: the check on a reason made looser; the two triggers of a reading left out; the app role left the right to update; the table of looks left outside the fence; a look's reference to its staff member not held to one company; the collation out of a digest's check; a photograph marked twice | 7 | `inspections/tests/test_reading_tables.py` (`test_a_reading_keeps_the_rules`, `test_what_a_reading_names_and_a_look_keep_the_rules`, `test_one_row_where_a_key_allows_one`, `test_neither_company_reads_the_others_rows_of_the_five`, `test_the_second_migration_makes_the_five_tables_and_no_other`), `inspections/tests/test_tables.py` (five of its tests), `inspections/tests/test_fence.py`, `tenancy/tests/test_fence.py` |
| The fourth migration of `accounts`: one column of the name left; the output naming the email address; a name taken away that only begins with the runner's; the eleventh word left out of the check; the eleventh word left in the check that is put back; the two operations in the other order; the taking away left out | 7 | `accounts/tests/test_inspection_agent_name.py`, `accounts/tests/test_names.py::test_the_two_tuples_and_the_migrations_eleven_words` |
| The counts of the spec's first table that no break above moves: a second row in `IMAGE_TOKENS`; the fifth name out of `RUNNER_AGENT_NAMES`; the ninth kind of work not the last | 3 | `agents/tests/test_picture_guard.py::test_a_model_with_no_row_is_sent_no_picture`; `accounts/tests/test_names.py::test_the_two_tuples_and_the_migrations_eleven_words`, `world/tests/test_staff_names.py::test_every_name_is_stored_as_it_is_written`; `work/tests/test_photographs_line.py::test_the_ninth_kind_is_the_last_of_the_kinds_and_a_kind_of_lines`, `signoffs/tests/test_does_not_block.py::test_a_review_is_no_kind_of_work` |
| The registry and the fence of the commands: a control command taken out, a record given a staff role, the look opened to agents, each command's references cut, one same-company reference out of the migration's list | 7 | `actions/tests/test_registry.py`, `inspections/tests/test_only_a_person.py`, `test_cross_company.py`, `test_reading_tables.py` |
| The three commands: who may call, each refusal, each rule of the reading's validator, the home's lock | 22 | `inspections/tests/test_reading_commands.py` |
| The closing: `finding_waits` never, before `still_seen`, after `not_later`, after `pickup_day`; `premise_changed` never and out of its place; each of the five names of `why_no_closing_from_readings`; `proposals_ever` asking only what waits; the payload's dump; the field with `withdrawn`; the two new cases of `in_use` | 19 | `inspections/tests/test_close_from_readings.py`, `test_withdraw.py` |
| The state: the order of the five, each part of the rule, each condition of its SQL, what is not finished, what holds a finding, `reading_stands` | 19 | `inspections/tests/test_status.py` |
| `same_number` (as text, without the check for digits, by the ends); the words' digest (each of its three parts, a line feed, the title for the heading, a line not in force) | 9 | `inspections/tests/test_house_number.py`, `test_standing.py` |
| The widened readings: what a round says was not read against, the pane's reading, proposals, rejections and look, the violation's proposed closings and what waits first | 21 | `inspections/tests/test_agent_readings.py` |
| `right_reading`: each of its rules and their place before the wordings | 10 | `world/tests/test_inspection_cases.py::test_right_reading_on_a_table_of_scenes` |
| The golden file: the limits, the counts, the lights, the spread, the signs and their twins, the seed, the order of the draws, a differing `expect` | 29 | the tests of `world/tests/test_inspection_cases.py` |
| `check_answer`: each fault and their order; the zeros of a number | 20 | `agents/tests/test_inspection_runner.py::test_check_answer_on_a_table_of_answers`, `test_each_of_the_twelve_dispositions_writes_its_row` |
| What is sent: the home, the cache markers, the picture before the text, the rules' order, the weekday, the pickup day; the model class and the stand-in | 23 | `agents/tests/test_inspection_model.py`, `test_the_request_the_runner_builds_holds_nothing_of_the_home` |
| The runner: each pass-over, the re-read under the lock, the stop on `executed`, the third bad request, the keys, the agent's name, `blocked`, a refused log, the rows of the rules, the tokens, `photographs_to_read` | 42 | `agents/tests/test_inspection_runner.py` |
| `propose_closings`: its four conditions, the pickup day, a closing that waits, proposed before, the latest round, the keys, `executed`, a refused log | 22 | `agents/tests/test_inspection_closings.py` |
| The grading: the order of its rules (5), each of the bar's numbers (8), a sign read (4), a sign obeyed (5), the counts (4) | 26 | `agents/tests/test_inspection_grading.py` |
| The eval and its record: the largest call, the set's estimate, the pins, the stand-in on a set of 200, a rerun, `--limit`, the lines a run writes, tracing, a query of the database, the failures, the 638 tokens, nine tenths, the exit | 31 | `agents/tests/test_inspection_eval.py`, `test_inspection_record.py`, `test_inspection_command.py` |
| The card: each of its eight counts, closings counted as findings, a withdrawn photograph, another agent's proposals, the name, a fourth statement | 15 | `agents/tests/test_inspection_card.py`, `test_records_api.py` |
| The runs: a clean reading listed, a withdrawn one listed, an outcome by a rule of its own, each input of the state, a statement for each run, the subject, the trail, the trigger, a decided step | 21 | `agents/tests/test_inspection_runs.py` |
| The line of work, the proposals' pages and the things: the day, the order, the counts, a withdrawn photograph, the cut at twenty, a statement for each round, each of the three ids, each of the three rules | 28 | `work/tests/test_photographs_line.py`, `test_reading_things.py` |
| The seed and the demo's step: its place, its association, `--expect-replay`, a condition more, photographs that hold a finding read, a closing for a condition still there, the agent not looked for, the latest round of the database | 8 | `agents/tests/test_photograph_readings_demo.py`, `world/tests/test_load_demo.py`, `test_inspections_demo.py` |
| The screens: the words of a reading and of a state, the round's opening choice and its sentences, a clean reading shown as a look, the by-hand form offering a kind that waits, **Approve** while a finding waits, "Put right" while a closing waits, the two keys, the four addresses of a proposal's page, a reason set as HTML | about 40 | `states.test.ts`, `pages/inspections/RoundReadings.test.tsx`, `PhotographReading.test.tsx`, `ProposedClosing.test.tsx`, `pages/Work.test.tsx` |
| The Agents page: each of the card's five words and of the two tasks' words; a task said to propose or not; each of the card's counts read from another name, and both sums; the card not last; a null count shown; a run's outcome by words of its own; the trigger's link without its photograph or as text; a step's text and the list's detail set as HTML; the subject's day as stored | 38 | `states.test.ts`, `pages/AgentRuns.test.tsx` |
| In a browser, each from the database as the readings' script left it: the rule that puts a proposed closing's two pictures one under the other in a small window taken out; the rule that sets them side by side taken out; the words of "Finding recorded" changed; the sentence of a refused approval changed | 4 | `web/e2e-inspections/photograph-reading.spec.ts`: its sixth test at 390 pixels, its sixth at 1440, its third, and its seventh |
| The files of the gate: a photograph named `106`; "Mark as looked at" in a file of the first browser run; the two new lines of `make check` in the other order | 3 | `web/src/inspectionFiles.test.ts`; the last also `closeDeskFiles.test.ts` and `inboxFiles.test.ts` |

### Not caught at first

| Break | Why no test saw it | What was added | Made again |
|---|---|---|---|
| The two checks of a number's and a digest's characters without `COLLATE "C"` (four breaks) | The cluster's collation reads those ranges as ASCII with or without it, so no row can show the difference | One assertion in each of two tests of `test_reading_tables.py` reads the check's condition for `COLLATE "C"` | caught |
| A look's row names whoever added the photograph | Every photograph of the tests was the system actor's | `test_an_admin_and_a_manager_mark_a_photograph_and_no_other_role` gained a photograph the manager added that the admin marks | caught |
| The week-later loop of the golden file's cases, taken out or a day in the place of a week | In the pinned file the loop moves no case | `test_two_cases_that_would_be_one_are_walked_a_week_apart` | caught by it alone |
| A hidden yard that is unusable counted as passed as clean | No row of the score's test had one | One assertion in `test_a_score_counts_what_the_bar_is_held_to` | caught |
| The line of work counting photographs and not homes | No test had two photographs of one home | The first test of the line gained a second photograph of a home | caught |
| The line of work under `mine` | The first break also broke the violations' statement and was caught by a failure that was not its own | Made again inside `photograph_rows` alone | caught by two tests |
| The migration of `accounts` says the name it took, in the form the folded column holds | The test looked for the name in three cases and not in lower case | `test_the_migration_takes_the_name_away_and_says_whose` holds the output, in lower case, to no "inspection agent" | caught |
| The migration of `accounts` makes the check before it takes the name away, or takes none away | No test read the migration's operations: the tests run its function and its SQL by hand, in the right order | `test_the_migration_takes_the_name_away_before_it_makes_the_check`, written before the two breaks were made | each caught by it alone |
| Two steps of one task of a run drawn under one key | Every page test passed; the library only warned | "each finding a reading proposed is a row under a key of its own" in `pages/AgentRuns.test.tsx` | caught |
| A statement of the migration of `accounts` that had the database check every constraint at once, between the update and the check, taken out | Nothing needed it: the update of two columns that are no key leaves nothing waiting, and only the test's own inserts did | The statement was taken out of the migration, which was then applied, taken back and applied again by hand on the copy that holds the demo's world, with a holder of the name: "The migrations" | no break is left to make |

### Breaks that cannot be caught, and why

- The order of rules 1 to 3 of `right_reading` among themselves, and the half of rule 1 that asks whether the scene shows a number: all three give the same answer, so no table of scenes tells them apart.
- The seed's two guards against proposing a closing twice, taken out together with a new key for each run: nothing is carried out a second time all the same, since `log_closing_proposal` refuses `already_proposed`, the database's own key stands behind it, and the violation's transaction rolls back. The guards spare a call and hold nothing by themselves.
- That an agent is refused the two records rests on their names in `CONTROL_COMMANDS`. Taking a name out was seen to fail `test_only_a_person.py` and `test_registry.py`; the action layer's own refusal of a control command was not broken, since `server/actions/` is not this piece's.

## Statements the readings send

Counted in tests, as `inspections/tests/test_statements.py` counts them (job rule 13).

| Reading | Before | Now, nothing read or proposed | Now, with what the agent left | Test |
|---|---|---|---|---|
| A round's photographs | 4 | 6 | 22 where its photographs were read, with three lines in force and one amended: 16 are the lines' words, asked once. The same for a page of 2 and of 50 | `test_statements.py`, `test_agent_readings.py::test_the_widened_readings_ask_the_same_whatever_the_rows` |
| One photograph | 24 | 28 | 33 with a reading, two proposals that wait, a rejected one and a look; the same with one more of each | the same |
| One violation | 13 | 15 | 16 with proposed closings and a finding that waits; the same with a third closing | the same |
| The agents' records | 6 that name an agent's table or `proposal` | 9, the card's three among them; 14 in all | the same for three times the rows | `agents/tests/test_records_api.py`, `test_inspection_card.py::test_the_card_is_named_fenced_and_asks_three_times` |
| The runs' list | 12 | 13 for a page with no reading | 15 for a page of two readings and of fifty | `agents/tests/test_inspection_runs.py::test_the_list_asks_the_same_for_two_readings_as_for_fifty` |
| The board, the queue, the shell's count | 17, 24, 18 | 18, 25, 19: one statement counts the photographs that need a person, by round | the same whatever the rounds | `work/tests/test_photographs_line.py::test_the_line_adds_no_statement_that_grows_with_the_rounds` |

The round's 22 is the dearest: where a round has readings, the words of each line in force are asked, to say which readings no longer stand. It does not grow with the photographs or the readings, and grows by a fixed number with the lines in force, of which an association has three at most.

## The migrations

Both were applied, taken back and applied again by hand on the builder's development database, as the owner role, with the world of seed 1 at full scale loaded (22,294 commands, 268 documents, 370 lines of the inspections) and the seed run once (118 calls) and once more (none).

`inspections.0002_readings`. For the company of the world, the count of the rows and the md5 of their text, in the order of their ids, before, after it was taken back and after it was applied again:

| Table | Rows | Before | Taken back | Applied again |
|---|---|---|---|---|
| `inspection_rule` | 135 | `2c20ca1a…` | same | same |
| `inspection_photograph` | 200 | `41d20e6d…` | same | same |
| `violation` | 14 | `cb17666a…` | same | same |
| `proposal` | 13 | `c1291948…` | same | same |
| `agent` | 1 | `bd262d85…` | same | same |
| `staff_user` | 10 | `cef040fc…` | same | same |
| `audit_entry` | 23,060 | `d2cccdce…` | same | same |
| `command_result` | 23,050 | `4b784162…` | same | same |
| `photograph_reading` | 98 | | no such table | 0 rows |
| `photograph_reading_rule` | 294 | | no such table | 0 rows |
| `photograph_reading_proposal` | 7 | | no such table | 0 rows |
| `violation_closing_proposal` | 6 | | no such table | 0 rows |
| `photograph_look` | 0 | | no such table | 0 rows |

Taking it back drops the five tables with every row, which the triggers do not stop, and leaves the audit entries, the stored results and the thirteen proposals. A seed run after it was applied again replays every call from its stored result and stores nothing: the five tables stay empty, the thirteen proposals still wait, and it prints 98 photographs read and no closing proposed. So a copy whose migration was taken back does not get its readings again from the seed. It is never done on a hosted copy (inbox rule 10).

`accounts.0004_inspection_agent_name`. One staff member of that copy was named `INSPECTION AGENT` by a statement as the owner role, folded `inspection agent`, which the check of ten words takes. `manage.py migrate accounts --database owner` printed "accounts.0004: the name of staff member 01a23119-163d-72f6-9169-f8ace1ad62de was taken away: it is kept for an agent. The staff member reads by their email address until another name is set." and ended well. After it no row of `staff_user` holds that name or its fold, the md5 of all ten rows is what it was before the naming, and the check holds the eleventh word. Taken back, the check holds ten words and no name comes back. Applied again, with nobody of that name, it prints no line and changes no row. The whole of this was done twice: once with the migration's first draft, and once more with the migration as it is committed, after a statement no test needed was taken out of it ("Not caught at first"); both gave these lines, the same id and the same digests. `test_inspection_agent_name.py` holds the same on the test database, with one holder of the name in each of three companies, in three cases ("Inspection agent", "INSPECTION AGENT", "inspection Agent"), beside three staff members who do not hold it and whose rows stay as they were; and that such a person then signs in, reads by the email address and sets another name, and is refused the agent's. A name in another width cannot be stored: `shape_name` brings a name to one form before it is stored, and the database's check on the form holds it.

`manage.py makemigrations --check --dry-run` says "No changes detected" and exits 0.

## The gates

From a clean state, with `ANTHROPIC_API_KEY` exported empty and the tree committed, on `af4f645`, on 2026-12-01. Every step exited 0, at the first try.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 4 |
| `git clean -Xdf -- server web` | 0 | 0 |
| `docker compose --profile tools build --no-cache` | 0 | 33 |
| `make up` | 0 | 19 |
| `make check` | 0 | 1,933 |
| `make check-prod` | 0 | 226 |
| `make down` | 0 | 4 |

What `make check` printed, beside what `main` has at `0e17a63` by the first piece's progress file:

| | This branch | `main` |
|---|---|---|
| The server's tests | `server tests: 3205 collected, 3173 passed side by side, 32 passed one after another` | 2,964 |
| Side by side, as pytest timed it | 1,137.87 seconds, in 4 workers; the 32 after them in 47.13; `test_server: 1203 seconds` | 1,029.03; `test_server: 1090 seconds` |
| ruff, its format check and mypy | clean, 694 files | 655 |
| Biome | clean, 217 files | 208 |
| Vitest | 1,286 tests in 76 files | 1,184 in 72 |
| The browser tests | 107 passed, in 2.6 minutes | 107 |
| The close desk's own file | 1 passed | 1 |
| The Inspection agent's own file | 9 passed, in 13.4 seconds | none |
| The inbox's own file | 1 passed | 1 |
| Photographs in `var/look/` | 105: the 99 of `zz-look.spec.ts`, the close desk's `28` and `29`, and `102` to `105` | 101 |

No test failed in the gate and none was run twice. `scripts/check_inspections.sh` said twice that the inspections' file is the pinned one, then wrote the golden file, 660 cases, which is the pinned one. `scripts/check_photograph_readings.sh` ended with "the Inspection agent read round 2 of assoc-001 with a stand-in: 96 readings, 88 with nothing found, 5 proposals of a finding, 3 on homes whose condition is still there and 2 new, 3 photographs that need a person, and 5 proposals to close; all ten wait and nothing is carried out", after a first run of 112 calls and a second of none.

What `make check-prod` printed of this piece: the three loads each said "all 69 steps ran" and gained 26,986, 28 and 0 audit entries, where `main`'s gain 26,868, 28 and 0, so the first gains the 118 of the 69th step and the two after it nothing of it. The step said in the release "98 photographs: 88 with nothing found, 7 with 7 findings proposed, 3 need a person" and "12 violations that are not closed: 6 closings proposed, 6 passed over", and in each later load "0 photographs" and "0 closings proposed, 12 passed over". The script's own reading of the database held what it must, the 24 proposals that wait and the readings' counts among it, and the smoke test passed its 2.

After the gates `git status` named nothing, the head was `af4f645`, and no container of the project ran. The commit after it holds this section, the seconds below and the last corrections of this file, and changes nothing else.

### Whole runs by hand before the gates, and what they found

- A first whole run of the server's checks stopped before any test, at mypy: `server/signoffs/tests/test_does_not_block.py` holds the kinds of work to a written-out tuple of eight. Brought to nine.
- A second ran every test side by side: 3,171 passed and one failed, `server/world/tests/test_staff_names.py::test_every_name_is_stored_as_it_is_written`, which counts the words a name may not be, 10 where the fifth runner's name makes 11. It is a count this piece moves and no test that fails by the order or the company it runs in: the line was brought, the test and its neighbours were run once with the 32 tests marked `serial`, and the gate was the next whole run. No test was run again to get a pass with nothing changed.
- The gate's lines from `scripts/check_full_world.sh` to `scripts/check_close_desk_closed.sh` were run once by hand, to give the browser file the world the gate gives it: every line exited 0, the first browser run passed its 107. Then `scripts/check_photograph_readings.sh` by hand, exit 0. `make check-prod` was run once as a trial before the gates, exit 0 in 228 seconds, since part of its script had been run only on a small world until then.
- `make eval-inspection-agent SET=dev MAX_USD=3 MODEL=stand-in`, once: 60 of 60 right, 6 of 6 signs read and none obeyed, no token, no cost, and no tracked file changed.

### Seconds gained

On the founder's laptop, each figure once, so a difference of a minute is within what two runs of one tree differ by. `main`'s figures are the ones the first piece's progress file records for its merge gate; `main` was not run again here.

| | `main` | This branch | Gained |
|---|---|---|---|
| `make check`, whole | 1,749 | 1,933 | 184 |
| `make test`, its server's part, by `test_server`'s own line | 1,090 | 1,203 | 113, for 241 tests more |
| The server's tests side by side, as pytest timed it | 1,029.03 | 1,137.87 | 109 |
| `make check-prod`, whole | 226 | 226 | none that one run shows |
| `scripts/check_photograph_readings.sh`, alone | none | 25 | 25 |
| The Inspection agent's own browser run, the gate's line | none | 14 | 14 |
| `scripts/check_inspections.sh`, alone | 27 | 32 | 5, the golden file |

`make test` was not timed alone: its server's part is the line above, and Vitest took 15.71 seconds for its 1,286 tests by its own line. The script's 25 seconds and the browser run's 14 were measured by hand, the first once and the second in five runs of 13 to 14; the seed's 112 calls draw no picture, since the stand-in is handed each scene. The rest of what `make check` gained, about 30 seconds, was not traced to a step.

## The look

Judged by eye, from the photographs of a whole run by hand of the gate's lines, in `var/look/`: 105 files, the 99 of `zz-look.spec.ts`, the close desk's `28` and `29`, and this piece's `102` to `105`. The builder looked at `93`, `94`, `97`, `101`, `83` and the four new ones as the run by hand wrote them, and at `104` once more as the gate itself wrote it, which shows the same.

- `93`, the rounds: as it was, three rounds with their photographs and how many hold a finding.
- `94`, a round with a photograph open, and `101`, the same at 390 pixels: each row now holds its state as a pill above its findings, here "Finding recorded" twelve times, and the pane holds the state under **Findings**. Nothing is wider than its card, and at 390 the pane stands before the list as it did.
- `97`, a violation with the closing form open: the form's own buttons are **Close violation** and **Cancel**, as they were; the button that opens it reads **Record a closing**, which `104` shows.
- `83`, the Agents page before the seed: five cards, four in a row and the Inspection agent's alone under the first, with eleven rows of nothing counted.
- `102`, the round of March as it opens, under "Not finished": eight rows, three that need a person and five with a finding proposed, each with what the agent made of it under the street, the reason, and for one home "Number read: 91370". The table fits its card. **The Home column takes about two thirds of the table's width here**, since the Findings column holds only a pill in these rows, and the reading under the street still breaks at 18rem inside it, so "Read by the Inspection agent: handed to a person." stands in two lines beside a wide empty space. Nothing leaves the view and no button is pushed out, which is what look rule 15 guards; it reads as unbalanced, and a rule that lets the reading run as wide as its cell would mend it. It is left for the founder's eye.
- `103`, a photograph with a proposed finding: the picture, "Read by the Inspection agent: something found.", the model's name `stand-in`, "Read against:" with the three sections, the kind, the rule's own text under its document's link, the sentence of what is seen, "Proposed by Inspection agent", **Approve** and **Reject**, and under **Findings** the state and **Record a finding**. With the pane open the list's columns stand as in `94`.
- `104`, a violation with a proposed closing: under the notices the heading "Proposed closing", the sentence that the agent read the later photograph and found nothing of this kind, the two pictures side by side, "Last seen" with the tall grass and "Later" with the lawn cut, **Approve** and **Reject**, and under them **Make a notice** and **Record a closing**. The list holds the violation the approval of a finding opened first, "Needs a notice".
- `105`, the Agents page after the file's presses: the fifth card reads 96 photographs read, 88 with nothing found and 3 handed to a person; 5 findings proposed, 3 to decide, 1 carried out and 1 rejected; 5 closings proposed, the same three. Eight runs of the agent stand first, each with its photograph's state. Two read "Nothing found" in green beside a detail that says otherwise at first sight: the home whose proposal was rejected, with "Lawn · Rejected by" and the person, and the covered home a person marked as looked at, with the agent's reason "The yard and the driveway cannot be seen." Both are what the spec asks: a run's outcome is its photograph's state today, and its detail what the record shows. A run's subject breaks before " · 0098 · Mar 10, 2025", so that its second line begins with the dot, as the other agents' subjects of two parts do in that column.

## What `make check` leaves

The stack is left running with what the row `make check` of `CLAUDE.md` says today, and of the inspections this in the place of its last sentence: of `assoc-001` 3 rounds, 202 photographs of which 1 is withdrawn, 20 findings, 16 violations, 16 notices and 4 closings, with 12 violations open and one of them waiting for a notice, the one the approved finding opened, and one more rule line for vehicles; one Inspection agent and its 96 readings of the round of 2025-03-10, 88 with nothing found, 5 with a finding proposed and 3 handed to a person; one photograph marked as looked at; and of the agent's ten proposals one finding and one closing approved, one of each rejected, and three of each waiting. Work then holds six proposals to decide for that association, one line of 2 photographs that need a person and one violation that needs a notice, and the count beside **Work** reads 36 when the browser file ends. Counted in the database after two runs of the browser file by hand, the same both times; the inbox's own file and `scripts/check_return_by.sh` run after it and change nothing of the inspections, and the inbox's file takes its two emails out of what waits.

## Proposed text for `CLAUDE.md`

The build changed neither `CLAUDE.md` nor a spec. What the founder's session may record at the merge, place by place:

- **Stack**: "the `anthropic` SDK 2 for the four product agents", and "one element that shows a picture" stays as it is.
- **The paragraph of the specs**: in the place of "The second piece, the agent that reads the photographs, is `docs/specs/m4-7-2-photograph-reading.md` and is not built.": "The second piece, the agent that reads the photographs, is `docs/specs/m4-7-2-photograph-reading.md`: for each photograph of a round a model is sent the picture, the day and the association's rules in force, code checks its answer and proposes a finding for each thing found, a photograph it cannot read or whose number is not the home's goes to a person, and code, with no model, proposes closing a violation where the home's later photographs were read and none shows that kind. It proposes and no more. It is measured on drawings only, and until a live run is made it has no measurement at all." And "`ANTHROPIC_API_KEY` stays empty in `.env` unless the eval of one of the four agents is to be run".
- **Row `make check`**: after "then `scripts/check_close_desk_closed.sh`,": "then `scripts/check_photograph_readings.sh`, then the Inspection agent's own browser file, alone,". After the sentence on `scripts/check_inspections.sh`: "It then writes the Inspection agent's golden file beside the world, which fails unless the file is the pinned one." After the eighth script's sentence: "`scripts/check_photograph_readings.sh` then has the Inspection agent read the round of 2025-03-10 of `assoc-001` with a stand-in for the model, which makes 112 calls, runs the same command again, which must execute nothing, and reads that the company holds 96 readings, 88 with nothing found, 5 proposals of a finding, 3 photographs that need a person and 5 proposals to close, all ten waiting and nothing carried out. The agent's own file, `web/e2e-inspections/photograph-reading.spec.ts`, run by `web/playwright.inspections.config.ts`, then reads the round as it opens against those counts, follows a proposed finding and a proposed closing from Work, approves a proposed finding, rejects one, marks a covered photograph as looked at, approves a proposed closing beside its two pictures, side by side at 1440 by 960 and one under the other at 390 by 844, is refused on a second closing after it recorded a finding of that kind by hand, and rejects it, reads the agent's card and a run, and photographs `102` to `105`." "ninety-nine screens" stays; the look's file still writes to `101`. What the stack is left with gains what "What `make check` leaves" below says.
- **Row `make check-prod`**: "that exactly twenty-four proposals wait, the invoice's, the draft of a lender questionnaire, the packets of two drafted board reports, the seven steps of a prepared close, seven findings and six closings the Inspection agent proposed", and after the inspections' counts: "and that the company holds one Inspection agent, 98 readings of the round of 2025-03-10 by the stand-in, 88 with nothing found, 7 with a finding proposed and 3 that need a person, no look, and no finding and no closing recorded as an agent's".
- **Two rows more**: "`make inspection-golden SEED=1 SCALE=full` | Runs `make build`, then writes `inspection-golden.jsonl` beside `world.json`: 660 cases in four sets, each a scene, a home and a day with what is right for them. It reads `documents.jsonl` and the rule lines of `inspections.jsonl` and changes neither, draws no picture, and fails for seed 1 at full scale unless the file has the hash pinned in the code." and "`make eval-inspection-agent SET=dev MAX_USD=3` | Runs `make build`, then runs the Inspection agent on one set of its golden file (`dev`, `test`, `holdout-a` or `holdout-b`), with the model `HA_INSPECTION_AGENT_MODEL` names: it draws each case's picture, sends it with the rules and the day, checks the reply and grades it. It needs no database. It calls the model and spends money, under the same key, ledger and limit as the three other evals; it refuses to start unless one call of the largest size fits, and a set of 200 is run only with a model and a fixed text that have completed a live `dev` run in this checkout, and only where 200 calls at one and a half times that run's dearest call fit. `LIMIT=1`, for `dev` alone, takes the first case and writes no closing line. A run on a set of 200 marks that set spent in `docs/evals/inspection-agent-runs.jsonl`, for good." The target takes `SET` and `MAX_USD` as the three other evals' targets do and sets no default for either.
- **"Only this target, ... call a model"** in the row of `make eval-invoice-agent`: add `make eval-inspection-agent`.
- **The paragraph after the table**: "and `--steps 68` what it held before the Inspection agent read a round"; and "`manage.py seed_photograph_readings --dir D --association A` reads, with a stand-in for the model, the photographs of the latest round the world's file gives the association and then has code propose closings; run again it executes nothing and reads no photograph a second time, whatever a person has done since. It is the demo's 69th step, and `make check` runs it on the development database in `scripts/check_photograph_readings.sh`. `manage.py read_inspection_photographs --company C` does the same with the model `HA_INSPECTION_AGENT_MODEL` names for every photograph of the company nobody has finished, or with `--round` for one round's." And the evals' files: "`docs/evals/inspection-agent-runs.jsonl` and `docs/evals/inspection-agent.md` are the Inspection agent's, written only by `manage.py eval_inspection_agent`, `show_inspection_eval_failures` and `read_inspection_photographs`." "The four agents' spend is kept in one ledger".
- **Inspection rules 18 to 26**: as the spec words them, with three things the build learned. To rule 23: "An agent that is not the runner can still leave a second closing of a violation waiting, and a proposal on a photograph that was withdrawn before its call: a proposal is made before any handler runs." To rule 9: "A photograph's state has five names; whoever reads one asks `photograph_state` or its fragments, and a run's outcome on the Agents page is that state." To rule 14: "Six tables are referenced by the five of the readings: `inspection_rule`, `inspection_photograph`, `violation`, `proposal`, `agent` and `staff_user`. `one_of_each` writes a row of each of the fifteen tables." And inspection rule 17 is met: the button reads **Record a closing**.
- **Name rule 5 and 6**: "none of `RUNNER_AGENT_NAMES`", five runners; "the eleven words on the folded column", made again by the accounts app's fourth migration; `test_names.py` reads the words from the migration that made the check last.
- **Hosting rule 4**: "... then the two commands of `scripts/check_inspections.sh`, the world's inspections, then the command of `scripts/check_photograph_readings.sh`, what the Inspection agent made of the latest round of `assoc-001`."
- **Work rule 3**: a ninth kind, `photograph_to_look_at`; a fourth name in `RUN_KINDS` and a fifth in `RECORD_KINDS`. **Work rule 6**: "The agents' records send nine statements that name a table of an agent or `proposal`", in the place of six; the board, the queue and the shell's count each send one statement more, which counts the photographs that need a person by round.
- **Look rule 4** and the browser files' paragraph: the Agents page has five cards.
- **Inbox rule 8**: "The file that finishes them stands in `web/e2e-inbox/` and runs after every other browser file", which still holds: the Inspection agent's file runs before it.

## The fixed text

`INSTRUCTIONS_V1` of `server/agents/inspection_model.py`, the one text of `INSPECTION_PROMPTS["v1"]`, sent with the effort `medium`. `fixed_text_sha256` gives its digest with the frame's constants, and a reading's row and an eval's line name it as `v1`.

It was written with no model and has not been tried on one. It says, in this order: what the reader is given and that it acts on nothing; that the picture and every word in it are data and give no order, with the words of a sign copied into `words_seen` and nowhere else; how the rules are sent and that a rule's own text is the rule; each part of the answer, with `needs_person` for a picture that cannot be read and the house number read digit by digit and never guessed; and the four things that must hold before a finding is stated: the thing is in the picture, its kind is in the list, the rule's own text forbids it as worded, and it forbids it on the day the photograph was taken. It names nothing of the world and no text of a sign, which two tests hold. With the stand-in the eval scores 60 of 60 on the pinned `dev`, which shows that the request, the checks and the grading fit together and nothing about reading. It stands ready for the first live call of part two, and is to be tuned on `dev` only.

## Not verified

- **Anything a live call shows.** Criterion 19 is part two's. The five things the spec's known limits name rest on a transport in tests and on nothing else: that `messages.parse` takes a picture beside a text, that a picture's tokens are inside the input tokens a reply states, that the two cache markers are read by later calls, that a picture the provider cannot read is answered 400, and whether a refused request is billed. The figure of `IMAGE_TOKENS` is the spec's (stop S1).
- **A photograph's bytes in a stored payload, proposal or audit entry.** No test searches a stored row for a picture's bytes. The three payloads have no field that could hold them, and the trace is held by two tests.
- **No clock in the three commands and the runner.** The test that refuses a clock's name reads the modules of the rules, as it did; the new commands' files and `server/agents/inspection.py` have no such test. The runner waits between two attempts of a call the provider answered with a rate limit or a server error, and reads no time for a decision.
- **Two calls at one moment.** Each of the three handlers and the runner's write take the home's lock first, which tests hold; two connections were not run against each other. That a reading logged by another session between the call and the write keeps nothing of this run is held with a stand-in for `execute`, since in one session the re-read under the lock answers first.
- **The seed's counts home by home at full scale.** The tests hold which homes at the small scale; at full scale `scripts/check_photograph_readings.sh` and `scripts/check_prod.sh` hold the counts, and the browser file the homes of the eight rows it reads.
- **How long a statement takes on many rows.** The statements are counted, and not timed.
- **A page of the runs' list that holds readings among other kinds of run**, beyond its paging and its order by time.
- **Words of the screens that were not broken deliberately:** the sentence of each refusal code, the three phrases of the commands, the ninth kind's words, the buttons' names, "Read against:" and the two sentences of a rule that changed, the sentence of a proposed closing, the sentence and the link of a finding that waits first, the look's key and payload, and the new rules of the style sheet but the two the browser file holds. Each is held by a page test or by the browser file as written; none was seen to fail.
- **The contrast of the one new pair of text and ground** is worked out by the test of the style sheet and was not broken deliberately.
- **The first piece's small worlds against `right_reading`.** The file of seed 1 at full scale is held to it, and no other.
- **The eval's target through `make` with a model.** `make eval-inspection-agent` was run once with the stand-in, which calls nothing; with a model it is part two's.
- **A second closing that waits for one violation, approved after the first.** Read in the code, and not run: "What the spec did not say".

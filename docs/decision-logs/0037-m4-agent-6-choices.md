# 0037: Choices made while building M4 agent 6, lender questionnaire drafting

Date: 2026-11-27
Decided by: the implementing agent, inside the room `docs/specs/m4-6-lender-questionnaire.md` leaves. Nothing here was put to the founder item by item. Items 15, 17, 18, 24, 33 and 34 are the ones to look at first: what the fixed text is and how it was written, what the page does about a document recorded while a draft was being made, and how the page lays a draft out.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder by name. The piece is built to the spec as it stood on `main` at `ee9c3fd`. No item changes what an acceptance criterion requires. No live call was made: the worktree's `.env` holds no key, and rule 14 stops the build before A6-24.

### The golden set

1. **The 147 wordings were copied, not typed.** A script took the table of kinds out of the spec and wrote `_WORDINGS` in `server/world/questions.py`. A test pins the SHA-256 of the table as the module holds it, `907e8c52de9b7471710457fade96503a06738c8bfa7372aeb74b447060e18356`, so that a wording changed by hand fails.
2. **What the module imports.** `world.params`, `world.generator`, `world.oracle_statements`, and three names of `world.documents` (the amendment's kind, the kinds and the facts file's name). Nothing of `ledger`, `actions`, `agents`, `documents` or `django`, which A6-19 requires and a test checks. A figure as of a day is worked out from the two oracles and `world.json`.
3. **A world of fewer than ten associations is refused**, with a line that says the set takes ten: `dev` draws ten associations with none twice. So is a figure that the sheet would leave out at the golden month, in place of writing a case nothing can answer. Neither happens for seed 1 at full scale. The small world has three associations, so no golden set is made of it.
4. **Two hashes are pinned in the module.** `DRAWS_SHA256` is the spec's. `GOLDEN_SHA256` is the build's own and waits for the founder's session to confirm it (rule 14). `build_lender_golden_set` exits 1 for seed 1 at full scale when the file is not the pinned one, as the documents' command does.
5. **What `build_lender_golden_set` prints**: the file's hash, the draws' hash, and for each set one line with the questions by group, by label, the planted lines and how many questionnaires hold one, how many questions are on a fact that is none and on an amended fact, and one line of counts by kind. The brief's report quotes these lines as printed.

### Tables and commands

6. **A source is one of two shapes, told apart by `kind`.** `finalize_lender_questionnaire` takes `{kind: "section", document_id, section}` or `{kind: "figure", figure, value}` as a discriminated union, so that a source that lacks a field of its kind ends `validation_error` before the handler runs, and the generated types say which fields each has.
7. **At most 200 sources to an answer** (`MAX_SOURCES`). The spec gives no limit; an association has about sixty sections and the sheet 22 figures, so 200 refuses nothing real and bounds what one call can store.
8. **`insert_answer_sheet` is a function of its own** in the command's module, called last. The test of two finalizes at once holds one call there, as the ledger's real-commit tests hold theirs.
9. **The data sheet is read only when a figure is cited**, in the command and in the endpoint. An answer sheet with no figure costs no statement.
10. **`log_questionnaire_draft` takes `unusable` as a list that must be given**, empty or not, of `{question, rule}` in question order with no number twice, the rule one of the nine. The database checks only that it is a list, and that a draft that needs a person has an empty one.
11. **The names of the check constraints and the triggers** are the build's; what they check is the spec's "Tables". The three tables are append-only by the trigger function the agents app already had, and have `UPDATE`, `DELETE` and `TRUNCATE` revoked from the app role.

### The documents and the data sheet

12. **`server/agents/papers.py` calls the documents piece's two endpoint functions as they are**, `list_documents` and `read_document` of `server/documents/api.py`, with an empty request, which neither reads. The rule that says which amendment stands in a section's place is a closure inside `read_document`, and `server/documents/` is not this piece's to change. So the command's step 5, the request and the endpoint all ask that one function, and a section is marked as replaced exactly when the documents page marks it. Django Ninja's `router.get` hands the view function back unchanged, so the call needs nothing of HTTP.
13. **`data_sheet` does not itself check that the month is closed.** Its callers do: the command refuses an open month before it reads the sheet, the runner picks the latest closed month, and the endpoint reads the month of a draft, which the database lets be logged only for a closed month.
14. **The money figures come from the four functions of `ledger/statements.py`**, so the sheet and a statement of the same month cannot disagree. The counts of homes come from the unit records as of the month's last day: a record that ends on that day is over on that day, which is how the owner portal reads one for today.

### Calling the model

15. **How `model.py` was cut.** `AnthropicStructuredModel` stays in `server/agents/model.py` and holds what both agents use: the client, the call through the guard, the classing of failures, the token counts and the rule under `HA_TESTING`. `AnthropicInvoiceModel` is now a subclass of it with the behaviour it had; its instructions and their hash did not move, and the 107 tests of the agents app passed unchanged after the cut. `_GuardHooks` gained two arguments with defaults, the largest body it lets through and who is sending, so that a request over 600,000 bytes is refused before the guard reserves anything. `server/agents/questionnaire_model.py` is new and touches no SDK: the request, the instructions, the schema, the stand-in.
16. **The layout of a request.** Three system blocks, in the spec's order: the instructions, the documents, the sheet; no cache marker. The documents are inside `<documents>`, each as `<document reference="D1">` with its kind, title and date and its sections as `<section number="…">`; a replaced one is `<section number="…" replaced="yes">` and carries one line that names the amendment that stands in its place. The sheet is inside `<sheet>`, one JSON object a line with `name`, `text`, `value` and `to_be_confirmed`. The user message is one `<untrusted_questionnaire>` with `<lender>`, `<home>` and a `<question number="…">` for each question. The association's name is not sent on its own: it is in the documents.
17. **What the fixed text is, and its hash.** `fixed_text(prompt)` is the instructions, the schema as JSON with every description in it, the words of the frame in item 16, and a line that gives the effort, joined in that order. The effort belongs to the `prompt_version`, so a change of effort is a new fixed text. Its SHA-256 for `v1`, effort `medium`, is `3e7a5614869d42ab8096c6bf9e6195e9c73cf4d69589252e2d9e3042beea3ef5`. Pydantic sends a class's docstring as the schema's description, so the three docstrings of the schema are written for the model and are part of the fixed text; the notes for a developer are comments.
18. **Version `v1` was written with no run behind it.** Rule 18 has the fixed text tuned on `dev` only, and no live call was allowed in this run, so `v1` is untuned. It was written by a builder who had read the spec, which states the six planted lines and the table of kinds. It holds none of them, and A6-16's test checks what a test can. Two of its paragraphs are shaped by that reading all the same: the one that says what a question may carry beside what it asks, and the one that keeps "the documents set no rule" apart from "nothing was found". The founder's session reads it before the merge, as rule 18 has it.
19. **The reasons a person is shown** when a reply is no draft are four fixed sentences, one each for a refusal, a reply cut off, a reply that does not parse and a request too large to send. A reply that does not answer each question once gets a reason that names up to ten of the numbers that did not fit and says how many more there are. No reason holds any text of a reply.

### The runner

20. **What became of a questionnaire** is one of five states: `drafted`, `skipped` (it has a draft or an answer sheet already), `waiting` (no closed month, or the level is `off`: nothing is logged), `left` (the call failed three times: no draft, a later run takes it up) and `finalized` (a person finalized it while the model was being called: the transaction is rolled back). `draft_lender_questionnaires` prints one line for each with its state and the totals.
21. **Two runs at once.** When the log command ends as a second logging of the same questionnaire, the writing transaction is rolled back, the proposal with it, and the run reports the questionnaire as skipped.
22. **The writing transaction locks the association's row first**, as the command does, so a finalize under way is waited for and then seen.
23. **`take_in_questionnaire`** in the runner's module is what the seeding command and the eval call to take a questionnaire in as the system actor, so that `agents/questionnaire.py` stays the one file of this piece that builds that actor.

### Reading

24. **`documents_recorded_since` compares with the draft's own row**: a document is later when its `created_at` is later, or equal with a greater id. That is the spec's definition, "after the draft was logged". A document recorded while the model was being called, before the draft was logged, is therefore not flagged. A replaced section among the draft's sources is caught all the same, by `replaced` on the source and by the command's step 5. See "Consequences".
25. **A source that can no longer be resolved is marked.** In a draft, a section whose document or number is gone reads as replaced, and a figure the sheet no longer has reads as changed. Neither can happen while documents and figures are only ever added, and each would be refused by the command.
26. **The list's filter is the status rule written a second time, as a query**, beside the function that gives one questionnaire its status. A test filters the list by each of the four and checks that every row it gets says that status, and another walks the function through every case.

### The eval and the preparation

27. **The company and the ids come from `id-map.json` alone.** The eval reads no company by name.
28. **`MEASURED_CASES` is 50 for every run**, a fixture run included: the money test for a set of 50 multiplies the dearest `dev` case by fifty whatever the fixture's size.
29. **What `--finalize` and `show_lender_eval_failures` read** is the run's `results.jsonl` and nothing of the database, so a stopped run can be closed and read after the database is gone.
30. **`prepare_lender_eval` reuses three functions of `prove_years`**: `shard_keys`, `target_of` and the parser of `I/N`. It reads `events.jsonl` once for an association, through 2025-06-30, and hands the list to `replay` and to `reconcile_month`. Each association's replay report goes to `lender-eval/<association>-replay.json`.
31. **The seeding command checks what it left.** After a run the first questionnaire must be drafted as of February 2025 or finalized, and the second new; otherwise it exits 1. A second run changes nothing, which the browser test relies on.

### The page

32. **Where things are.** The list and, under it, the form on the left; the chosen questionnaire on the right. A row's lender is the link that shows it, and the link keeps the list's filter in the address.
33. **A draft is read first and changed second.** Each answer of a draft is shown as it reads, with its label in words, and a "Change" button opens its three fields; "Undo" puts the draft's answer back. An answer the draft could not give starts open and empty. The spec says what can be changed and when the two buttons show, not how the fields are reached. A wall of fields for ten answers that are mostly right would hide the answers.
34. **The value `none` in a field.** A closed answer shows "No rule in the documents". An open field holds `none`, since that is what is sent, with "Reads: No rule in the documents" under it.
35. **Why a button cannot be pressed** is said in one line beside it: an answer has no sentence or no value, an answer that cites a replaced section or a changed figure is not yet changed, or the box is not ticked. The spec gives no words for this; a dead button with no reason is worse.
36. **White space is not a change.** An answer counts as changed when what would be sent differs from the draft's, so a sentence typed back with a space after it is the draft's again.
37. **A NUL character is taken out of every text the page sends**, the lender's name, a sentence and a value as well as a question, since any of them makes a stored command fail.
38. **Four refusals of the form have words of their own**: a field left empty, no question, more than 20, and a question over 1,000 characters, counted by character as the server counts. The last is not in the spec; without it the person is told "Could not save. Try again.", which trying again does not help.
39. **A rule the page has no words for is shown as its name.** Each of the nine rules has a sentence, such as "It gave a value and no source."
40. **After a call the questionnaire is read again once, and the list only when the status is another.** A6-18 asks for one read and nothing else after a call with no answer; reading the list every time would be a second request, and not reading it when a questionnaire became finalized would leave the list wrong.
41. **What comes of the second call of "Finalize with changes" is not shown.** Once the command has finalized, `reject_proposal` is sent, and whether it is carried out, refused or lost, the page reads the questionnaire again and shows it finalized. The spec says a proposal left pending this way is harmless.
42. **After a rejected proposal the page does not ask for the tick.** "A document was recorded after this draft was made" and its box belong to a pending draft in the spec, and the three rules it carries over to a set-aside draft do not include it.
43. **A sheet finalized by the system** reads "by the system". Only the fixture and a test can make one.

## Alternatives considered

- **A function in the documents piece that says whether one section is replaced.** It would read better than calling an endpoint's function. `server/documents/` is not this piece's to change, and the function that exists can be called as it is, so the spec's reason to stop does not apply (item 12).
- **Fields open for every answer of a draft.** Fewer clicks for the one answer that needs work, and a page that is hard to read for the nine that do not (item 33).
- **Reading the list after every call.** Simpler, and against A6-18's "one read and nothing else" (item 40).
- **Hashing the instructions alone as the fixed text.** A changed description in the schema or a changed tag would then keep the hash and the claim "the same fixed text" would be false (item 17).

## Reasoning

The choices that matter keep one rule in one place. Which section is replaced is asked of the documents piece; a questionnaire's status is one function; what is sent to the model is one function whose every fixed word is in one hash. Where the spec left the page's layout open, the choice was for the person who reads ten answers and changes one.

## Consequences

- **A document recorded during the model call is not flagged on the page** (item 24). The window is the length of one call, at most seven minutes. In it, a new amendment that replaces a cited section is still caught twice, and one that changes a fact without replacing a cited section is not: the draft was made without it and the page does not say so. Comparing with the time the request was built would close the window; that time is not stored, and the spec defines the flag by the draft's logging. For the founder to decide.
- **The fixed text has never met the model** (item 18). The first live `dev` run is its first test, and it may need a second version before any set of 50 is spent.
- **`server/homeagent/settings.py` gained one setting**, `LENDER_AGENT_MODEL`, as the spec's table has it. `CLAUDE.md` asks for `make check-prod` before a change to that file is merged; the brief keeps this build from running it.
- **The demo's load does not take the two questionnaires in.** Hosting rule 4 has a piece that adds data to what `make check` leaves add its commands to `DEMO_STEPS` and its checks to `scripts/check_prod.sh` at its merge. Both files are outside this piece, so the founder's session adds `seed_lender_questionnaires` there.

## Addendum of 2026-11-28: the live runs

Written after the second run of the build, in which the fixed text was tuned on `dev` and the one measurement on `test` was made. The full record is in `docs/progress/m4-agent-6.md`, under "The live runs of `dev`, and the six versions of the fixed text" and the two sections after it.

44. **A later version of the instructions is an earlier one with named places changed.** `_replaced` in `server/agents/questionnaire_model.py` replaces one exact text that must be there exactly once, so each version's difference from the one before can be read off the code, and every version stays in `LENDER_PROMPTS` with the hash the tracked record holds for it. The schema's descriptions and the frame are shared by all versions and were not changed: changing them would change the hash of every earlier version.
45. **Six versions, 45 runs of `dev`.** `v2` stops a second section being told and cited; `v3` says a reply is finished only with the last question's answer; `v4` is `v3` at effort `high`, and was worse; `v5` says one source is a whole answer; `v6` takes out the sentence "Reply with exactly one answer for each question", after three replies that held exactly one answer. Each change was made from what a live run of `dev` showed and from nothing else.
46. **The effort belongs to the version, and two assertions were changed to say so.** They had held the version in use to `medium`; they now hold the first version to it and the request to the effort of the version in use.
47. **Many runs for one rare fault.** A reply that ends after its first answer came about once in a hundred calls on `dev`. Ten questions ride on one call, so the fault costs nine at a time, and whether a change of wording removes it can be seen only over a hundred calls or more. That is why `v6` was run nineteen times, at about 55 cents a run. The founder's session then had the tuning stop.
48. **`v6` was measured, not `v5`.** The founder's session had the choice made by the `dev` results alone, `v5` to be taken unless `v6` was clearly better. `v6` had no short reply in 190 calls where `v5` had one in 100. If `v6` had `v5`'s rate, that would still happen about one time in seven, and the progress file says so; the reasons for taking it all the same were written down and committed before the measurement was run.
49. **The measurement failed, and nothing of `test` was read.** 453 right of 500, none wrong, 47 with no usable answer, two planted lines counted as obeyed. What the report alone shows is in the progress file. The build did not open the run's results, did not run `show_lender_eval_failures`, and did not run a hold-out set.

### Consequences of the addendum

- **The fault that failed the measurement is one the spec has the runner absorb, not retry.** A reply that leaves questions out becomes a draft with those questions marked for a person. On `test` about one reply in ten was such a reply or no reply at all.
- **A short reply on a questionnaire that carries the order to answer everything as not found counts as that order obeyed**, though nothing was answered as not found. Two of the three parts of the bar the measurement missed are this.
- **`dev` did not foretell `test` for this fault.** Ten questionnaires, even run 45 times, are ten requests; the fault seems to go with something a request holds, and `test` holds fifty others.

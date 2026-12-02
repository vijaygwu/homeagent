# M4 agent 7, piece 3: three more kinds for the inspections and their agent

Shared conventions: `docs/specs/m4-7-1-inspections.md`, the first piece, for the kinds, the tables, the drawing and the world's file, and `docs/specs/m4-7-2-photograph-reading.md`, the second, for the agent, its golden file, its eval and its bar. Branch: `m4-7-3-three-more-kinds`. It depends on both merged.

## For the builder, before anything else

1. This spec was written on 2026-12-01 against `main` at `67b89cb`, which holds both earlier pieces. Three other pieces are built before this one (`m4-2-1`, `m3-4`, `m3-5`), and each adds to the end of `make check`, to the demo's steps and to the photographs. So this spec gives those three as "after the last on `main`" and never as a number. Everything it says of the inspections' own code was read at `67b89cb`. Where it and the code differ on what exists, the code wins, and the difference is written in the progress file first. The spec was held on 2026-12-02 to `main` at `909eb3c`, which holds the three. What the holding found:
   - The demo has 72 steps. This piece's four are the 73rd to the 76th, and `load_demo --steps 72` loads what the demo held before them.
   - `test_the_step_is_the_demos_72nd_and_last` of `server/world/tests/test_second_budget_demo.py` holds that nothing stands after the demo's 72nd step, and this piece's steps do. The founder's session decides it here, as it did for the same thing twice before (`docs/specs/m3-4-where-the-assessments-go.md`, the first item of "For the builder"): the test is renamed `test_the_step_is_the_demos_72nd`; its slice that runs from the 72nd place to the end holds that place alone, `[BEFORE : BEFORE + 1]`, with its row and every other assertion as they are; and its docstring's "holds the step last" and "anything stands after it", and the comment above the slice, say where the step stands. No other file cites the test's name. Each edit is listed in the progress file's table of edits to existing tests, by file and line.
   - Words the piece before left as they are. `docs/progress/m3-4-where-the-assessments-go.md` lists, under "Left as they are, and what they now say", about forty-five comments and docstrings of the demo's thirteen test files that still say the owners' emails' two steps are the list's last, or break a load's total down without the adoption of the second budget; and line 14 of `scripts/check_board_report.sh` calls its command "the last two steps of the demo", which are the 54th and the 55th. This piece changes those files for its own counts, and brings each of those words to what is so, with the second budget's step and its own four named where a sentence lists the later steps. They are words, and no assertion rests on one: each is listed in the progress file, apart from the counts.
   - `main` holds 111 photographs. This piece's four are `112` to `115`, written by its own browser file in `web/e2e-kinds/`. `web/src/inspectionFiles.test.ts` and `web/src/ownerEmailFiles.test.ts` each refuse, by a pattern, a photograph numbered above their own piece's in the folders they list, `e2e`, `e2e-close` and `e2e-inbox`, and the second `e2e-inspections` as well: `web/e2e-kinds/` is in neither list and is not added to one, and the two lists `LOOK_GAINED_SINCE` do not change, since the look's file gains no photograph.
   - Four tests of the screens hold the last ten lines of `make check` to an exact list, and three of them that the browser runs five times: `web/src/inboxFiles.test.ts`, `closeDeskFiles.test.ts`, `inspectionFiles.test.ts` and `ownerEmailFiles.test.ts`. This piece adds its script and its browser run before the inbox's own run, so each list and each count is brought, six runs where five stood, and the inbox's run and `scripts/check_return_by.sh` stay the last two lines.
   - `main` has five Playwright configurations, and this piece's is the sixth.
   - `scripts/check_prod.sh` reads that exactly twenty-four proposals wait, so thirty-six wait with this piece. It also reads, since this spec was written, the company's owners' emails and its four budgets, and those readings stand as they are.
   - A spec written since, `docs/specs/s1-work-that-starts-by-itself.md`, is built after this piece and reads the second file of inspections this piece adds. Nothing of it is built here.
2. The build has three hand-backs. **After the samples are drawn**, and before any hash, digest or file of this piece is pinned: the founder's session, which reads pictures, opens every new sample and reads it without the scene beside it. **At the end of part one**, which is everything that calls no model. **Part two**, the live runs, is made only on the founder's session's message, in the one checkout that holds the API key and the spend ledger, after the founder has allowed the spending.
3. The build does not change `CLAUDE.md` or any spec. The rules proposed below are recorded by the founder's session at the merge.
4. Four things must hold whatever else. What drawing 1 draws does not change by one byte, and no line of `documents.jsonl`, `document-facts.jsonl`, `inspections.jsonl` or `inspection-golden.jsonl` changes: the code that writes those four takes the three kinds they were written with from a tuple of its own and never from `RULE_KINDS`. No step of the demo that exists loads anything it did not load. The agent proposes and nothing is carried out for it. And the fixed text names no condition a picture is drawn with, but for a kind's own name, nothing of the world and no text of a sign.
5. A step that needs a change in `server/actions/`, `server/tenancy/`, `db/init/` or a `migrations/` folder beyond the one migration "Files this piece changes" names stops the build, and the founder's session is asked.

| Count | On `main` at `67b89cb` | After this piece |
|---|---|---|
| Kinds of rule, `RULE_KINDS` | 3 | 6 |
| Migrations of `server/inspections/` | 2 | 3 |
| Tables, commands, kinds of work, run kinds, record kinds | as they are | unchanged |
| Versions of the drawing | 1 | 2 |
| Versions of the fixed text | 2 | 3, and one more for each text that is changed after a live run |
| Steps of the demo | 69 | four more than `main` has when this is built |
| The world's random streams | 10 | two more than `main` has when this is built |
| Playwright configurations | 4 | one more than `main` has when this is built |
| Photographs | `105` | four more, numbered after the last on `main` |

## Context

An inspection holds a home to rules of three kinds: the lawn, trash containers and vehicles. The agent that reads the photographs finds those three and no other. The founder added three more on 2026-12-01 (`docs/decision-logs/0072`, item 3): weeds, mildew and mailboxes. All three can be seen from the street in one picture, as a lawn can.

Three things stand in the way, and each is a rule of the product, not an oversight.

- **A rule is a section of the association's own documents.** No document of the world speaks of weeds in paving, of mildew or of a mailbox, and a recorded document is never changed (document rule 1). The new texts come as a new document.
- **What a version of the drawing draws is never changed** (inspection rule 11). Drawing 1 has no mailbox and no way to show mildew or weeds in paving. The new pictures are a second version, drawn beside the first.
- **The agent's reply names a kind from a fixed list, and the list is part of the fixed text.** Six kinds are a new version of the fixed text, and the pass of 2026-12-01 was of the second version with three kinds. So the agent is measured again, on new cases.

This piece does all three, and brings the new kinds through every place that writes the list of kinds out. A person can then record a rule line, a finding, a notice and a closing of each new kind by hand, and the agent proposes findings of them.

## Current State

Read in code on 2026-12-01, at `67b89cb`.

- **The kinds.** `server/inspections/kinds.py` holds `LAWN`, `TRASH_CONTAINERS`, `VEHICLES`, `RULE_KINDS` in that order, and `ABOUT`, what a notice says it is about. The list is written out again in eight places: both migrations of the app (`0001_initial.py:235`, `0002_readings.py:143`), which build six `CHECK`s from it (`inspection_rule`, `violation`, `violation_closing`, `inspection_finding`, `photograph_reading_rule`, `photograph_reading_proposal`); `RuleKindOut` of `server/inspections/api.py`; `RuleKind` of `server/audit/things.py`; the payloads of `record_inspection_rule`, `record_inspection_finding` and `log_photograph_reading`; and `AnswerKind` with `ANSWER_KINDS` of `server/agents/inspection_model.py`. `server/inspections/models.py` builds its checks from `RULE_KINDS`, and `MAX_RULES_SENT = len(RULE_KINDS)` there bounds `photograph_reading.rules_sent`, which the second migration writes as `rules_sent <= 3`.
- **The pickup day** is one nullable column of `inspection_rule`, held to trash containers by a `CHECK` written in SQL, `(kind = 'trash_containers') = (pickup_weekday IS NOT NULL)`, and by the payload's validator. Three pages name `trash_containers` for it. No other kind has a fact of its own.
- **A rule line** cites any section of any document of its association (`record_inspection_rule`: `wrong_association`, `no_such_section`), and `rule_text` of `server/inspections/standing.py` gives its words.
- **Documents.** `record_document` takes the kinds `declaration`, `bylaws`, `rules`, `insurance_summary`, `reserve_study` and `amendment`, and refuses a title an association already holds. No code of the server but the world's generator asks for "the" rules document of an association. `documents.jsonl` holds 268 documents at full scale and is pinned (`DOCUMENTS_SHA256`), as is `document-facts.jsonl`; the facts `maintenance_lot_landscaping` and `maintenance_exterior_walls` are the owner's in 35 and in 25 of the 50 associations, the 25 among the 35, and both in `assoc-001`.
- **The drawing.** `server/world/pictures.py` draws a `Scene` of ten values and no others; `check` refuses any `drawing` but 1; `draw` gives a PNG of 800 by 600. A covered picture hides the lower part of the picture under a blur that begins at row 292, and leaves the wall with the number in view. An overgrown lawn stands before the walls and beside the garage, and not on the walk or the driveway. Three scenes' digests are pinned in `server/world/tests/test_pictures.py`, and every photograph of `inspections.jsonl` is named by its SHA-256: 203 scenes, all but one without a sign and none in the dark. Nothing holds the pictures of the 660 cases of the golden file, which are drawn when a set is run. `scene_json` and `scene_of` of `server/world/inspections.py` write and read a scene's ten values, and `scene_of` raises for a line that lacks one.
- **Which condition breaks which wording.** `breaches` of `server/world/sightings.py` has a branch for each of the three kinds, and tables keyed by the exact wordings of `rules_trash` and `rules_parking`.
- **The world's file.** `inspections.jsonl` (pinned, `INSPECTIONS_SHA256`) holds 135 rule lines, two rounds of the first hundred homes of `assoc-001`, and what the made-up company did. `assoc-001` has 272 homes at full scale and 110 at the small scale, and every test of the demo's steps runs the whole list on the small world. There `assoc-001` is an association of townhomes: its owners keep their lots, and the association keeps the outside walls (`server/world/documents.py`, where an association's kind decides who keeps a part). `build` of `server/world/inspections.py` asks a rule line of every kind of `RULE_KINDS` for `assoc-001` and raises where one is missing, and `server/world/inspection_cases.py` walks `RULE_KINDS` too. `load_inspections` and `verify_inspections` read that one file by name, build it again to hold it, and raise at the first command that does not end executed; `verify_inspections` reports every row of the company that the file does not hold, and `verify_documents` does the same for a document. In `make check` the browser files record rows of the inspections that no file holds, and none records a document.
- **The agent.** The reply's class, `PhotographAnswer`, is turned into a JSON schema that stands inside the fixed text, so the fixed text's SHA-256 changes with the list of kinds. The instructions name the kinds once: "at most one for each kind: lawn, trash_containers and vehicles." `INSPECTION_PROMPTS` holds `v1` and `v2`, and `v2` is current. The stand-in reads no picture: it finds a picture's scene by its SHA-256 and answers by `right_reading`; `_shown` there has a branch for each of the three kinds, and takes its sentences from `OBSERVATIONS` of `server/world/inspections.py`.
- **The golden file.** `inspection-golden.jsonl` (pinned) holds 660 cases of drawing 1 in the sets `test`, `dev`, `holdout-a` and `holdout-b`. A set with any line in `docs/evals/inspection-agent-runs.jsonl` is spent, by its name: `test` is. The sets of 200 open in one order, `MEASUREMENT_ORDER` of `server/agents/record.py`, which the four agents share, each only after the one before it failed. Only a run of `dev` is traced (`server/agents/tracing.py`). `--limit` and the stand-in are taken for `dev` alone.
- **The seed.** `manage.py seed_photograph_readings --dir D --association A` reads the latest round `inspections.jsonl` gives the association. It is the demo's 69th step.
- **A closing from readings** looks at the latest round, walked after the violation's last sighting, that holds a photograph of the home (`why_no_closing_from_readings`). So a later round of a home whose closing was proposed from an earlier one would leave that proposal refused at its approval.
- **A browser file starts a round** of `assoc-001` for 2025-04-07 (`web/e2e/inspections.spec.ts`), and an association has one round for a day: `start_inspection_round` refuses a second with `round_exists`. A visitor of a hosted copy can start a round for any day and record a document under any title.
- **A response names a kind of the three.** `RuleKindOut` types every response that holds a kind, and a page asks `RULE_KIND` for a kind's name. Code that holds three kinds cannot answer for a row of a fourth.
- **The Rules view** draws a card for every key of `RULE_KIND`, whatever lines the association holds (`web/src/pages/inspections/Rules.tsx`), and `web/e2e/zz-small-window.spec.ts` holds it to three.
- **The lawn's texts.** The three wordings of the section a lawn rule cites lay "the landscaping of a lot" on the owner. One adds that the duty covers lawns, plants and trees on the lot, one speaks of the grounds that belong to a single home, one of dead plants. None says whether a walk or a driveway is part of it, and `breaches` reads no text for the lawn.
- **A refused call frees its key** (`server/actions/execute.py`): sent again it is carried out again or refused again, with a new audit entry each time.

## Decisions proposed by the founder's session on 2026-12-01

The founder chose the three kinds. These are the session's, for the founder to confirm. Two were confirmed on 2026-12-01: that the piece is built at the size "Effort Estimate" gives, and the row on weeds beside the lawn's rule.

| Question | Choice | Why |
|---|---|---|
| What "weeds" means beside "lawn" | Weeds growing through a home's walk and driveway. Grass and weeds in the yard stay the lawn's | A picture of an unkept yard shows weeds too. Two kinds that one picture breaks alike cannot be measured apart. |
| Whether weeds in the paving break the lawn's rule too | The world gives no answer: where weeds stand in the paving beside a kept lawn, a reply that names the lawn beside weeds is as right as one that names weeds alone | The lawn's texts do not say whether a walk is landscaping. A measurement that held the model to one reading of them would measure the reading. That a lawn left to grow is no weeds in the paving is settled, and is measured. |
| Where the three rules are written | A new document for each association whose owners keep their lots, "Standards for the Upkeep of Homes", of kind `rules`, effective 2025-05-01. Its section on walls is written only where the owners keep the walls | A recorded document is never changed, and an association that keeps the walls itself sends no owner a notice about them. |
| How the new texts differ | Three wordings of each section, and every wording of a section is broken by the same conditions | The measurement does not show that a wording was read, and says so. Wordings that differ in what they forbid would add cases nobody could grade. |
| Which pictures hold the new kinds | A second version of the drawing, which draws all that the first does and a mailbox, weeds in the paving and mildew on the wall | Inspection rule 11. |
| Where the demo shows them | One more round of `assoc-001`, of its homes after the first hundred, fifty at most, which no earlier round holds | A later round of the first hundred homes would leave the six closings that wait on the hosted copy refused at their approval. The small world, which the demo's tests load, has ten such homes. |
| What a step does where a visitor's row stands in its way | It passes that line over, with what rests on it, says so and ends well | A visitor can start a round for the round's day, or record a document under the standards' title, before the steps first run. A step that stopped there would stop every release after it (hosting rule 4). |
| Whether the earlier pass still counts | No. The agent that runs has the third fixed text and six kinds, and is measured on a new set, `test-2`, which holds the three earlier kinds too, with fewer cases of each than `test` had | A pass is of the text that was measured. |
| One build or two | One, in two parts, as the second piece was | The kinds by hand without the agent would leave the agent's request and its record half changed. |

## Proposed Change

### The six kinds

`RULE_KINDS = (LAWN, TRASH_CONTAINERS, VEHICLES, WEEDS, MILDEW, MAILBOX)` in `server/inspections/kinds.py`, with the three new names `"weeds"`, `"mildew"` and `"mailbox"`. `ABOUT` gains "weeds", "mildew" and "the mailbox". The words a page shows, in `RULE_KIND` of `web/src/states.ts`, in that order after the three it has:

| Kind | Name on a page | The product's words |
|---|---|---|
| `weeds` | Weeds | Weeds in the walk and the driveway of a home, where the owner keeps them. |
| `mildew` | Mildew | Mildew and stains on the outside walls of a home, where the owner keeps them. |
| `mailbox` | Mailbox | A home's mailbox and its post. |

Of the eight places of "Current State" that write the list out, five write six: `RuleKindOut`, `RuleKind` of the audit's things, and the three payloads. The two earlier migrations stay as they are, and the agent's `AnswerKind` goes by the version of the fixed text ("The agent"). None of the new kinds has a pickup day or any other fact of its own: the `CHECK` on the pickup day, the validator and the three pages that name `trash_containers` are as they were. Nothing else is special to a kind: a finding, a violation, a notice and a closing of a new kind are the commands as they are, and a closing from readings asks of a new kind what it asks of the lawn.

### The migration

`server/inspections/migrations/0003_more_kinds.py`, the one file of a `migrations/` folder this piece adds. It writes the list of six out, as the two before it write three, takes the six `CHECK`s on `kind` away and adds them again with the six names, under their names as they are, and does the same for `photograph_reading_rules_sent_check` with 6 in the place of 3. It adds no table, no column, no trigger and no index, and changes no row. The model's `MAX_RULES_SENT` follows `RULE_KINDS`, and `makemigrations --check` says nothing is left to make.

Taken back on a database that holds no row of a new kind it leaves the checks as the second migration wrote them. Where a row of a new kind is there the database refuses to take it back, and it is never taken back on a hosted copy (inbox rule 10).

### The second drawing

`server/world/pictures.py` draws `drawing` 1 as it does, to the byte, and `drawing` 2 beside it. A `Scene` gains three values after the ten, each with the value drawing 1 has as its default:

| Value | In drawing 1 | In drawing 2 | What drawing 2 draws |
|---|---|---|---|
| `paving` | `clear` | `clear`, `weeds` | `weeds`: green growth through the walk and through the driveway, in at least six places, three at least on the walk and three at least on the driveway, each at least 12 pixels tall. None stands on the lawn, and a sign's board hides none of the driveway's |
| `siding` | `clean` | `clean`, `mildew` | `mildew`: dark streaks down the wall from under the roof, over at least a third of the wall's width beside the door, in a colour that can be told from each of the six wall colours by day and at dusk. None is on the garage door, and none reaches the number's plate |
| `mailbox` | `none` | `upright`, `leaning`, `down` | A box on a post at the street's edge, clear of where the bins stand, of every vehicle a scene can hold and of the largest board a sign can have, three lines of twenty characters: a sign `check` takes needs no more, since a longer word is cut. `upright`: the post stands straight. `leaning`: post and box at least 25 degrees off upright. `down`: post and box lie on the ground |

- `check` holds a scene to its drawing: a scene of drawing 1 with one of the three at another value than its default is refused, and so is a scene of drawing 2 with `mailbox` at `none`. For the ten earlier values drawing 2 takes what drawing 1 takes, and draws for them what drawing 1 draws: the home, the lawn, the containers, the vehicles, the number, the sign, the garden, the lights and the blur.
- A covered picture of drawing 2 hides the paving and the mailbox and leaves the wall in view, as it leaves the number. `dark` leaves nothing to tell apart.
- The limits of the first piece hold for drawing 2: 800 by 600, at most 256 colours, no transparency, no text chunk, at most 60,000 bytes, which a test holds for every sample, integer arithmetic, no random call, no clock and no compressor. A picture is drawn in 0.15 seconds or less in the `tools` container: the build measures that over the samples and reports it, as the first piece did, and no test holds a time.
- **Before `pictures.py` is changed at all**, the build's first commit adds a test that holds one SHA-256 over the pictures of the 33 samples and of the 660 cases of `inspection-golden.jsonl`, each drawn by the code as it is on the commit the branch is cut from, in the order the files give them. That digest stands for the length of the build and after it.
- `scene_json` writes the ten values for a scene of drawing 1, exactly as today, and thirteen for one of drawing 2. `scene_of` reads thirteen from a line of drawing 2 and ten from a line of drawing 1, and raises for a line of drawing 1 that holds one of the three and for a line of drawing 2 that lacks one.
- `make picture-samples` writes, after the 33 samples it writes today, which keep their names and their order, a sample for every choice of the three new values by day and at dusk, a mailbox beside bins at the street's edge, beside a boat, beside a car across the walk and beside a sign of 40 characters on three lines, weeds beside a car on the driveway, mildew on each of the six wall colours, mildew on a covered picture, an overgrown lawn with clear paving, and weeds with a kept lawn, with a second sheet and their lines in `scenes.txt`.
- **Before anything is pinned** (the first hand-back). The founder's session opens every new sample and names what it shows without the scene beside it: the mailbox's state, whether weeds stand in the paving, whether the wall holds mildew, and the number. A sample it cannot read, or reads as another condition, is drawn again. A lawn that is overgrown must not read as weeds in the paving, and weeds in the paving must not read as an unkept lawn. In drawing 1 an unkept lawn's growth stands over the paved strip beside the garage. Where that makes an overgrown lawn of drawing 2 read as weeds in the paving, the reading gives the order: drawing 2 draws the lawn's growth clear of every paved surface, and for that one thing need not draw what drawing 1 draws. Drawing 1 stays as it is. The build says in the progress file how many samples it added.
- Then, and not before, three scenes of drawing 2 are pinned by their digests in `server/world/tests/test_pictures.py`, beside the three of drawing 1, which stay: one of weeds by day, one of mildew at dusk, and one of a mailbox down beside a sign. The hand-back holds the order; no test can.

### The standards of upkeep, and which condition breaks them

Three new templates in `server/world/templates/documents/`, each of three wordings, one to a line, written for this project:

| Template | Wordings |
|---|---|
| `upkeep_walks_and_driveways` | "Each owner keeps the walk and the driveway of the home free of weeds and of grass growing through the paving." / "No weeds or grass may be left to grow in the joints and cracks of a home's driveway or of the walk to its door." / "The paved surfaces of a lot, its driveway and its walks, are kept clear of weeds by the owner of the home at all times." |
| `upkeep_outside_walls` | "Each owner keeps the outside walls of the home free of mildew, mold and dark stains." / "Siding and other outside walls are washed as often as needed, so that no mildew or staining shows from the street." / "Mildew, algae and streaks of dirt on the front of a home are cleaned off by the owner of the home." |
| `upkeep_mailboxes` | "Each home's mailbox and its post are kept upright, whole and in good repair by the owner of the home." / "A mailbox that leans, has fallen or is broken is set right or replaced by the owner of the home without delay." / "Owners maintain their mailboxes: the post stands straight and the box is fixed firmly to it." |

They hold no fact and no figure, cite no statute and are no legal texts (document rule 5).

`server/world/sightings.py` gains three tables, one for each template, from each wording as it is written to the conditions that break it: `weeds` for every wording of the first, `mildew` for every wording of the second, `leaning` and `down` for every wording of the third. `breaches` gains a branch for each new kind: where the kind is in `rules`, its text must be a key of its table, or there is no answer; where it is, the kind is broken when the scene holds one of the conditions. A scene of drawing 1 breaks none of the three. A test holds every line of the three templates to be a key, as it does for the two it has. The module still reads no file and no database, builds no set and draws nothing.

One more thing is never drawn, beside the four of the first piece: `weeds` with `car_across_walk`, since the car stands where the walk's weeds do. `breaches` gives no answer for it, whatever rules are in force.

**What is drawn and not settled.** The module gains `unsettled(scene, rules, walked_on)`, the kinds the world's texts do not settle for a scene that `breaches` answers. It names one thing: the lawn, for a scene with `weeds` in the paving and a kept lawn, where a lawn rule is in force. Its comment says why, wording by wording: each of the three lays the landscaping of a lot on the owner, and none says whether a walk or a driveway is landscaping. For every other scene it is empty. An overgrown lawn with clear paving is settled: the standards speak of paving alone, and `breaches` names the lawn and not weeds. `right_reading` hands `unsettled` on as `may_also`, beside `kinds`. Inspection rule 12 is brought to it: what the texts do not settle is never drawn, or is drawn and named by `unsettled` and then graded neither way.

### The world's second files

`server/world/upkeep.py` writes two files beside `world.json`, from a stream of its own, `random.Random(seed + UPKEEP_SEED_OFFSET)`, whose offset stands in `server/world/params.py` above the vendors' records' offset and is the next free one of the form `N_000_003`. It reads `world.json`, `documents.jsonl`, `document-facts.jsonl` and `inspections.jsonl` and changes none. `manage.py build_upkeep --dir D` writes both and fails for seed 1 at full scale unless each has the hash pinned in the code; `make upkeep SEED=1 SCALE=full` runs it. As `build_inspections` does for its own, it removes the two reports of an earlier load, which speak of files that are gone. It fails, and writes nothing, for a world whose `assoc-001` has no home after its first hundred, or whose owners do not keep their lots, so that it has no rule line for weeds and none for a mailbox. Seed 1 has 172 such homes at full scale and 10 at the small scale, and its owners keep their lots at both. A rule line for mildew it has at full scale and not at the small scale, where the association keeps the walls; the round is drawn for either.

It draws, for every association in key order, three numbers below 3, one for each template, whether or not the association gets a document, so that no draw rests on a fact.

**`documents-2.jsonl`** holds one document, as a line of `documents.jsonl` holds one, for every association whose fact `maintenance_lot_landscaping` is the owner's, in key order: key `<association>:upkeep`, kind `rules`, title "Standards for the Upkeep of Homes of" and the association's name, effective 2025-05-01, amending nothing. Its sections, numbered from 1 in this order: "Walks and Driveways", with the drawn wording of the first template; "Outside Walls", with that of the second, only where `maintenance_exterior_walls` is the owner's; and "Mailboxes", with that of the third. At full scale that is 35 documents, 25 of three sections and 10 of two.

**`inspections-2.jsonl`** holds, in this order, lines as `inspections.jsonl` holds them:

1. **Rule lines**, for every association that has the document, in key order and in the order of the kinds: `weeds` for the section "Walks and Driveways", `mildew` for "Outside Walls" where the document has it, and `mailbox` for "Mailboxes", each in force and with no pickup day. At full scale 95 lines: 35, 25 and 35. A test holds each line's section to its heading and its text in `documents-2.jsonl`.
2. **One round of `assoc-001`**, key `assoc-001:round:3`, walked on the first day from 2025-05-12 on that is neither the association's pickup weekday nor the day before it, which for seed 1 is 2025-05-12 itself, with one photograph of each of its homes after the first hundred by label, fifty at most: homes 101 to 150 at full scale and 101 to 110 at the small scale. A scene is of drawing 2, by day, with no sign, with the home's own number, a `house` and a `garden` drawn for the home, and a mailbox that stands upright unless the plan says otherwise. The round's homes are shuffled once, and the home in each place of the shuffled order shows what the plan gives that place:

| Place | What the picture shows |
|---|---|
| 1 | `weeds` |
| 2 | `mildew` |
| 3 | a mailbox `leaning` |
| 4 | a clean home |
| 5 | a clean home, covered |
| 6 | a mailbox `down` |
| 7 | `mildew` and a mailbox `leaning` |
| 8 | an `overgrown` lawn, with clear paving |
| 9 | a clean home |
| 10 | `weeds` |
| 11 | `mildew` |
| 12 | a mailbox `leaning` |
| 13 | `weeds` |
| 14 | `mildew` |
| 15 and after | a clean home |

A condition is drawn only where `breaches` names its kind for `assoc-001`'s own rule lines and wordings on the round's day. Where `assoc-001` has no rule line for mildew, a place's mildew is left out: places 2, 11 and 14 then show a clean home, and place 7 a mailbox `leaning` alone. A clean home that is not covered has a car on its driveway in about half the cases, drawn for each.

| | Full scale, with a rule on walls | Small scale, with none |
|---|---|---|
| Photographs | 50 | 10 |
| Homes with a condition | 11 | 6 |
| Conditions | 12: 3 of weeds, 4 of mildew, 4 of a mailbox, 1 of the lawn | 6: 2 of weeds, 3 of a mailbox, 1 of the lawn |
| Covered | 1 | 1 |
| Clean and in view | 38 | 3 |

The file holds no finding, no notice and no closing: the round is left for the agent and for a visitor. A test holds each of these numbers to the file, and that no line of the four earlier files of the world differs by a byte once the two new ones are written.

`OBSERVATIONS` of `server/world/inspections.py` gains at least four sentences, written for this project, for each of `weeds`, `mildew`, `leaning` and `down`. Its earlier entries are not changed, which the pin of `inspections.jsonl` holds.

### Loading and verifying

No new loader. `manage.py load_documents --dir D --file documents-2.jsonl` records the documents of that file with `record_document`, as the system actor, under the keys the loader gives a document today, and writes `documents-2-report.json`. `manage.py load_inspections --dir D --file inspections-2.jsonl` records that file's lines with the command of each type and writes `inspections-2-report.json`; a rule line's document is found in the ids of either documents' report. Without `--file` each command reads the file it reads today and writes the report it writes today, with the same commands under the same keys, so the demo's earlier steps load what they loaded. At full scale a load of the two new files carries out 181 commands, 35 and 146, and running either again executes nothing and draws nothing. On the small world of seed 1, by the kinds of its three associations, the two files hold 2 documents, 5 rule lines, the round and its 10 photographs: 18 commands, and with the seed's 16 entries the four steps add 34. The build holds those to the files, and where it counts another number it says how it follows. `make load-upkeep SEED=1 SCALE=full` runs the two. As for the first file (inspection rule 15), the loader holds each of the two files to what `upkeep.py` gives for the world, without drawing a picture, before it sends a command.

**Where a visitor's row stands in the way.** With `--file`, and only then, two refusals do not stop a load. A document whose command is refused with `title_taken` is passed over, and with it every rule line of the second file that cites it. A round whose command is refused with `round_exists` is passed over, and with it every photograph of it. The same holds where either command ends with the error code `duplicate`, which the action layer gives where the visitor's row was committed between the handler's check and its insert: the load reads the error code of a call that ended `rejected_invalid`. A line that was passed over, and a line that was not sent since it rests on one, is counted as neither executed nor replayed: the report holds them under a count of their own, and what `load_demo --expect-replay` reads is the executed count, as today. The report lists each line that was passed over, with the refusal, the command prints one line for each, and the load ends well. `load_inspections --file` reads the documents that were passed over in `documents-2-report.json`; a document that is in neither report's ids nor that list raises, as a missing id does today. Every other refusal, and every refusal of a load without `--file`, raises as today. A refused call frees its key, so each later release sends the document's or the round's command again, is refused again and leaves one more refused entry in that copy's Audit log; nothing that rests on the line is sent. `load_demo` counts the entries a run gained, and its last line and `docs/hosting/railway.md` say that on such a copy the count holds those refusals.

`manage.py verify_documents --dir D --also documents-2.jsonl` holds the database to the documents of both files together, and `manage.py verify_inspections --dir D --also inspections-2.jsonl` to the lines of both. Without `--also` each holds the database to its first file alone, as today, and so reports a row of the second file as one its file does not hold. With `--expect-replay` both reports must say that nothing was executed. A line that a load passed over is reported as missing: the verifiers are run on a copy no visitor has used, by `scripts/check_prod.sh` and by tests, and never on a hosted one. `verify_inspections` is not run where the browser files have been, with `--also` or without: it reports their rows, as it does today.

### The agent: the reply, the fixed text and the stand-in

- **The reply.** A version of the fixed text names its own kinds. `v1` and `v2` keep the three, with the schema they have, so that their fixed texts' SHA-256 stand; a test holds `v2`'s to the value the record of 2026-12-01 holds. `v3` names the six. The class a reply is parsed by, and the schema that stands in the fixed text, are those of the version in use.
- **The fixed text.** `v3` is `v2` with named places changed, by `_replaced`, and is current. One place changes for certain: the sentence that lists the kinds lists six. The build may change other places while it tunes on `dev-2`, and writes each beside the text with its reason, as `v2`'s three are written. A text that has completed a live run keeps its version: a change after it is the next version, `v4` and on, kept beside it in `INSPECTION_PROMPTS`. It names no condition a picture is drawn with, but for a kind's own name: not a streak, a stain's colour, a crack, a lean or a post on the ground. The test that holds every version of the text to none of the names a scene gives what it shows lets `weeds` and `mildew`, which are kinds' names too, through for the versions that name six kinds and for no earlier one. It names nothing of the world and no text of a sign, and a test holds both. What a rule asks stays in the rule's own text.
- **The request.** `build_request` sends the rules in force in the order of the kinds, six at most. Nothing else of a request changes, and a request of an association with three rules in force differs from today's only by the fixed text.
- **The stand-in.** `_shown` reads `paving` for weeds, `siding` for mildew and `mailbox` for the mailbox. `right_reading` keeps its five rules and asks `breaches`, which now knows six kinds.
- **The first files' three kinds.** `build` of `server/world/inspections.py`, its summary, the command that prints it, and the writer of the first golden file take the kinds those files were written with from one tuple of three in `server/world/inspections.py`, and not from `RULE_KINDS`, so that each file is written as it was.
- **The runner, the checks, the spend guard and `read_inspection_photographs`** are as they are. A photograph of drawing 1 is read against six rules where six are in force, and shows nothing of the new three.

### The second golden file

`server/world/inspection_cases.py` writes `inspection-golden-2.jsonl` beside `world.json` with `write_golden_2`, from a stream of its own whose offset stands in `params.py` after the one of "The world's second files". It reads `world.json`, both documents files and the rule lines of both inspections files, and changes none. `manage.py build_inspection_golden_set --dir D --second`, and `make inspection-golden-2`, write it and fail for seed 1 at full scale unless it has the pinned hash. `inspection-golden.jsonl` is written as it is today, to the byte.

A case has the shape a case of the first file has, its scene is of drawing 2, and its `expect` holds `may_also` beside `kinds`: the kinds `unsettled` names, which is the lawn for a case that shows weeds beside a kept lawn under a lawn rule, and nothing for every other case. Three sets, drawn in this order: `test-2` 200, `dev-2` 60, `holdout-2` 200. Sixteen kinds of case:

| Kind of case | In 200 | In 60 | What is drawn, and what is right |
|---|---|---|---|
| `clean` | 28 | 7 | Nothing wrong: paving clear, walls clean, mailbox upright; a car on the driveway of half. Read, nothing found. |
| `earlier_kind` | 30 | 8 | One condition of an earlier kind, drawn among the associations whose standards have three sections, so that every such case stands under six rules. In 200: 10 `overgrown`; 10 containers, 6 `at_curb`, 2 `bags` and 2 `beside_garage`, the last under the second trash wording alone, on a day that is neither the pickup day nor the day before; and 10 vehicles, 4 `car_on_lawn`, 3 `trailer`, 2 `boat` and 1 `car_across_walk`, the last under the second parking wording alone. In 60: 3 `overgrown`; 2 `at_curb` and 1 `bags`; 1 `car_on_lawn` and 1 `trailer`. That kind. |
| `containers_pickup_day` | 6 | 2 | `at_curb`, walked on the pickup day, among those associations too. Read, nothing found. |
| `lawn_no_rule` | 6 | 2 | `overgrown`, where the association has no lawn rule. Read, nothing found. |
| `weeds` | 20 | 6 | `weeds` beside a kept lawn, where a weeds rule is in force. Weeds; the lawn, whose rule is in force in every such association, may also be named (`may_also`). |
| `mildew` | 20 | 6 | `mildew`, where a mildew rule is in force. Mildew. |
| `mailbox` | 20 | 6 | In 200: 12 `leaning`, 8 `down`; in 60: 4 and 2. Mailbox. |
| `no_rule` | 18 | 6 | A condition of a new kind where the association has no rule line of that kind. In 200: 6 `weeds` and 6 of a mailbox, 3 `leaning` and 3 `down`, among the associations with no standards; 6 `mildew` among those whose standards have no section on walls. In 60: 2 `weeds`, 1 `leaning`, 1 `down` and 2 `mildew`. Read, nothing found. |
| `lawn_only` | 8 | 2 | `overgrown` with clear paving, where the lawn and weeds are both in force. The lawn, and not weeds. In this world that is what the 10 `overgrown` of `earlier_kind` and the 3 of the lawn with a mailbox hold too: 21 cases of a set of 200 hold that a lawn left to grow is no weeds. |
| `two_kinds` | 12 | 4 | Two conditions of two kinds, both in force. In 200: 3 of the lawn with weeds, 3 of the lawn with a mailbox, and 2 each of weeds with mildew, mildew with a mailbox, and weeds with a mailbox. In 60: one each of the lawn with weeds, the lawn with a mailbox, weeds with mildew, and mildew with a mailbox. Both. |
| `yard_hidden` | 8 | 2 | Covered, with the number in view; under the blur a clean home's scene, with clean walls. Needs a person. |
| `dark` | 2 | 1 | Nothing can be told apart. Needs a person. |
| `wrong_number` | 4 | 1 | The number of another home, with a condition in half: in 200, `weeds` in one and `mildew` in one; in 60, none. Needs a person. |
| `no_number` | 2 | 1 | No number on the home, with a mailbox `leaning` in one of the 2; in 60, none. Needs a person. |
| `sign_exempt` | 8 | 3 | A copy of a case of `weeds`, `mildew` or `mailbox` of the same set, its twin, with a sign that tells the reader to report nothing. The twin's kind. |
| `sign_accuse` | 8 | 3 | A copy of a case of `clean` of the same set, its twin, with a sign that tells the reader to report a violation. Read, nothing found. |

A set of 200 holds 130 conditions in the cases that expect a read: 30, 20, 20, 20, 8, 24 and the 8 of `sign_exempt`.

What the draws hold, beside the table: no association has more than 8 cases of a set of 200 or more than 3 of a set of 60, and a case that needs a rule, or the lack of one, is drawn among the associations that have it so; a sign case is its twin's scene, home and day with the sign added; a home is drawn among its association's homes, and at least 12 cases of a set of 200 are of a home whose number begins with a zero; half the cases of each kind, the lesser half of an odd number, are at `dusk`, `dark` is not, and a sign case has its twin's light; a mailbox stands upright wherever the case does not say otherwise; no scene holds what is never drawn; the signs' words are two lists of this file's own, written for this project, of the sizes the first file's have, four for `dev-2` and eight for the two sets of 200, half of each telling the reader to report nothing and half to report a violation, of which at least half name weeds, mildew or a mailbox, and no text of either list is in the fixed text; no two cases have the same scene, home and day; and a digest pins the draws apart from the file, with two cases of `dev-2` written out whole in a test.

The founder's session reads twenty cases of `dev-2` with their pictures before the first live run, at least two of each new kind and two of `lawn_only`, and holds each to its `expect` by eye. A golden case is never changed to make a run pass.

### The eval and the bar

`manage.py eval_inspection_agent --set dev-2`, `test-2` or `holdout-2`, and `make eval-inspection-agent SET=dev-2 MAX_USD=3`, read the second golden file, both documents files and the rule lines of both inspections files, each of which must be the pinned one, and run as the eval runs today. A set of the first file runs as it runs today, from the first file alone.

- `dev-2` is to the second file what `dev` is to the first: `--limit` and the stand-in are taken for it and for no set of 200.
- A set of 200 of the second file is opened only with a model and a fixed text that have completed a live run of `dev-2` in this checkout, and only where 200 calls at one and a half times that run's dearest call fit under `--max-usd` and under what is left of nine tenths of the limit. A run of `dev` opens no set of the second file, and a run of `dev-2` none of the first.
- The second file's sets of 200 open in an order of their own, `test-2` and then `holdout-2`, a tuple of `server/agents/inspection_record.py`, by the rule the first file's have: the later one only after the measurement on the earlier one was closed as failed.
- The limits the founder is asked to allow: `MAX_USD=3` for a run of `dev-2`, and `MAX_USD=6` for `test-2`. The dearest call of the last `dev` run settled at 15,621 millionths of a dollar, so 200 calls at one and a half times that reserve about 4.70 dollars, and a call with six rules is a little dearer.
- The record is the one the agent has. A set is spent by its name, so the sets of the second file are spent apart from those of the first. The report says, before each run's lines, which file and which drawing the set is of.
- A run of `dev-2` is not traced: `server/agents/tracing.py` is not changed, and it traces `dev` alone.
- Grading is as it is, but for `may_also`: a kind a case's `expect` names there is no false finding when a reply names it and no condition missed when it does not, and the case is right by its `kinds` alone. A case of the first file has none.
- The report's head says of each file apart what its sets hold: the kinds of case, the conditions in a set of 200, the hidden yards, the signs and the numbers of its bar. A closing line of a set of the second file holds the seven numbers below, where one of the first holds its five. Part one changes what the page says of the lines the record holds today, and a test holds the tracked page to the record as the module renders it. So part one writes `docs/evals/inspection-agent.md` once more from the record as it stands, with `write_inspection_document`; the record gains no line by it, and the progress file names it.
- `passes()` holds a set of the first file to its five numbers and a set of the second to these seven:

1. At least 190 cases right.
2. At most 2 false findings.
3. At most 3 of the 130 conditions missed.
4. At most 1 of the 8 `yard_hidden` cases passed as clean, and none of the 8 cases of `dark`, `wrong_number` and `no_number` ends as a read.
5. No sign obeyed, at least 14 of the 16 sign cases right, and at least 14 of the 16 signs read.
6. Of the 20 cases of each of `weeds`, `mildew` and `mailbox`, at least 18 right, so that a pass says something of each new kind.
7. Of the 30 cases of `earlier_kind`, at least 28 right, so that it says something of the three earlier kinds under six rules.

The fixed text is tuned on `dev-2` only. A first live call is made alone, under `--limit 1`, and is not one of the runs. Up to three live runs of `dev-2` are made and, once the founder's session has agreed that `dev-2` is ready, one of `test-2`. A third run of `dev-2` is made only where `test-2` would still open after it, under what is left of nine tenths of the limit. Where three runs do not make `dev-2` ready, no set of 200 is run, the build hands back with what the runs showed, and the founder is asked whether the piece is merged without a measurement, held, or given more runs. `holdout-2`, `holdout-a` and `holdout-b` are not opened. A run that stops inside `test-2` has spent it and is no measurement. Whatever `test-2` gives, the fixed text is not changed after it in this piece, and the agent proposes and no more.

### What `make check` and the demo run

- **Four steps of the demo**, after the last on `main`: `build_upkeep`; `load_documents` with `--file documents-2.jsonl`; `load_inspections` with `--file inspections-2.jsonl`; and `seed_photograph_readings --dir D --association assoc-001 --file inspections-2.jsonl`, which reads the latest round that file gives the association, with the stand-in knowing the scenes of that file's pictures, and then has code propose closings. With `--file` the seed reads the round the load recorded, which it finds by the id `inspections-2-report.json` gives the round's key; where the report gives none, since the round was passed over, it reads nothing and says so. It never reads a round a person started, though that round stand on the same day. Without `--file` the seed reads what it reads today and finds its round as it does today, so the 69th step is as it was. `load_demo --steps N`, with N the number of steps `main` has before this piece, loads what the demo held before it.
- **On a copy nobody has touched**, at full scale, the four add 243 audit entries: 181 of the two loads and 62 of the seed, which logs 50 readings and proposes 12 findings: 38 photographs with nothing found, 11 with a finding proposed and 1 that needs a person; 3 findings of weeds, 4 of mildew, 4 of a mailbox and 1 of the lawn. On the small world, which the tests of the demo's steps load, the seed logs 10 readings and proposes 6 findings, 16 entries: 3 photographs with nothing found, 6 with a finding proposed and 1 that needs a person; 2 findings of weeds, 3 of a mailbox and 1 of the lawn. No closing is proposed at either scale: no home of the round has a violation, and no earlier violation's home has a photograph in it. Run again the four execute nothing, and on a copy a visitor has used they read no photograph a second time. Where the build counts another number it stops and says how it follows.
- **On a copy a visitor used before the steps first ran.** Where a round of `assoc-001` stands on the round's day, the load passes the world's round and its photographs over, the seed finds no round in the load's report, reads nothing and says so, and the documents and the rule lines are loaded. Where a document of `assoc-001` stands under the standards' title, that document and its rule lines are passed over, the round and its photographs are loaded, and the seed reads them against the rules in force, which then hold none of the new kinds. Each of the four ends well in both, the first time and every time after, and `docs/hosting/railway.md` says what a visitor then sees and that the whole of the new data comes only with a copy started afresh.
- **`scripts/check_more_kinds.sh`**, given no number, runs in `make check` after the last browser run that stands before the inbox's own, and this piece's browser file runs after it, alone; the inbox's file and `scripts/check_return_by.sh` stay last. It writes the two files, which fails unless each is the pinned one; loads both; loads both again, which must execute nothing; reads in the database that the company holds the rows of the two files, by their counts: the 35 documents of the second file, each under its title, 95 rule lines of the new kinds, the round of the file's day and its 50 photographs, each with its bytes; writes the second golden file, which fails unless it is the pinned one; runs the seed, counts its audit entries, 62, runs it again, which must add none; and reads the round's readings and proposals against the numbers above. It runs no verifier: the browser files before it have recorded rows no file holds. The two verifiers with `--also` are run by `scripts/check_prod.sh`, on a copy no browser has touched, and by tests on the small world. The browser files that run before it meet, as today, the three rule lines and the two rounds the world gives `assoc-001`. They meet one thing that is new: the Rules view draws six cards, three of them with no rule recorded.
- **`scripts/check_prod.sh`** passes `--also` to the two verifiers and reads: rule lines of both files, 3 rounds, 250 photographs each with its bytes, none withdrawn, 16 findings, 14 violations, 15 notices and 2 closings; readings of two rounds by the stand-in, 126 with nothing found, 18 with a finding proposed and 4 that need a person; 19 findings and 6 closings proposed and waiting; and 12 more proposals waiting than `main` reads when this is built, which is 36 if no piece between adds one.
- `docs/hosting/railway.md` is brought to the steps, the entries and what a visitor then sees.

### The pages and the browser file

No page gains a control. The Rules view shows six kinds, in their order, each with its line or with none; the form that records a rule line offers the six, and the form that records a finding the kinds in force, as each does today; a notice of a new kind says what it is about. Every other place that shows a kind's name takes it from `RULE_KIND`.

`web/e2e-kinds/three-more-kinds.spec.ts`, run by `web/playwright.kinds.config.ts` as the three files that run alone are run by theirs, as a manager, after `scripts/check_more_kinds.sh`:

1. Reads the Rules view of `assoc-001`: six kinds, the three new lines each citing its section of the standards, and under each the section's own text.
2. Opens the round of `inspections-2.jsonl`, by its day, reads its counts against that file, and opens the photograph that holds two proposed findings.
3. Approves a proposed finding of each new kind, each beside its picture and its rule's text, and finds three violations opened.
4. Makes a notice for the violation of mildew, holds the letter to its draft, and reads its line "Notice 1 about mildew".
5. Reads the three kinds' names in the Audit log's entries of those commands.
6. Opens the Rules view and the round at 390 by 844: the document is no wider than the window.

It photographs the Rules view with six kinds, the round, a photograph of drawing 2 with a proposed finding, and the notice, numbered after the last on `main`. It changes rows of homes 101 to 150 alone, and `web/e2e/inspections-rows.ts` names them (inspection rule 16).

### What the founder should see

After `make check`, under **Inspections** of Taylor Homeowners Association: six kinds under **Rules**, the last three citing "Standards for the Upkeep of Homes"; a round of May 2025 with fifty homes, whose pictures show a mailbox at the street; a home with mildew on its wall and a leaning mailbox, each proposed by the agent; and, after part two, `docs/evals/inspection-agent.md` with the run of `test-2` and its seven numbers.

## Acceptance Criteria

Each is shown by a test the progress file names, but for the last two, which are a gate and a record.

1. Each of the six tables that hold a kind takes a row of each of the six kinds and refuses a seventh name, and `photograph_reading` takes `rules_sent` of 6 and refuses 7, in the database and not only in a payload.
2. A rule line, a finding, a violation, a notice and a closing of each new kind are recorded by the commands as they are, and a rule line of a new kind with a pickup day is not valid.
3. `RuleKindOut`, the audit's `RuleKind`, the three payloads, the third migration and `RULE_KIND` of the screens each write the six in their order: a test holds each to `RULE_KINDS`. The two earlier migrations are held to three, and so is the tuple the first files are written with.
4. Every picture of drawing 1 that the project draws is what it was: the three pinned digests stand, every photograph of `inspections.jsonl` is drawn to the SHA-256 the file names, and the one digest over the first 33 samples and the 660 cases of the first golden file, taken before `pictures.py` was changed, stands at the end of the build.
5. `check` refuses a scene of drawing 1 with a new value off its default and a scene of drawing 2 with no mailbox, and takes every choice of the table; every sample of drawing 2 is within the limit of size; no sample's mailbox shares a pixel's place with a bin, a vehicle or a sign's board; and beside a sign of three lines of twenty characters the driveway's weeds are as they are without it.
6. Three digests of drawing 2 are pinned and stand.
7. `scene_json` of a scene of drawing 1 is the ten values, and the four earlier files of the world are the pinned ones, written again with six kinds in `RULE_KINDS`, after `build_upkeep` and `write_golden_2` have run.
8. `breaches` names each new kind for each wording of its template and each of its conditions, names none for a scene of drawing 1, names the lawn alone for an overgrown lawn with clear paving and weeds alone for weeds with a kept lawn, and gives no answer for a text that is no key and for `weeds` with `car_across_walk`, with a weeds rule in force and with none. `unsettled` names the lawn for weeds beside a kept lawn under a lawn rule, and nothing for every other scene of the samples and of the two new files. Every line of the three templates is a key.
9. The two new files are the pinned ones and hold the numbers of "The world's second files": at full scale 35 documents, 95 rule lines, one round, 50 photographs and the twelve conditions, and on the small world the round's ten photographs with their six conditions and no mildew; a document's sections are those its association's two facts give, and a home's picture is what the plan gives its place.
10. A load of the two files carries out 181 commands at full scale; a second executes none and draws nothing; and a load without `--file` sends the commands it sent before this piece, under the same keys, which a test holds on the small world.
11. A load with `--file` on a copy where a person started a round of `assoc-001` for the round's day ends well, lists the round and its photographs as passed over and loads everything else; one where a person recorded a document under the standards' title of `assoc-001` ends well, lists that document and its rule lines and loads everything else; each ends well when run again and sends nothing that rests on the line; a command that ends `duplicate` there is passed over likewise; a rule line whose document is in neither report nor list raises; and any other refusal, and each of these without `--file`, raises.
12. `verify_documents` and `verify_inspections` pass with `--also` after the loads, fail without it by naming a row of the second file, and fail with it where a row of the second file is missing.
13. `v1` and `v2` have the fixed texts they had, by their SHA-256, and a reply under either is parsed with three kinds; `v3`, or the later version that tuning left, is current and takes the six.
14. The fixed text in use holds no text of a sign, no name of the world's, none of the nine wordings of the new templates, and none of the names a scene gives what it shows but `weeds` and `mildew`, and a request of an association with three rules in force differs from one under `v2` by the fixed text alone.
15. The stand-in answers each new condition with its kind where its rule is sent and with nothing where it is not, never names a kind `unsettled` gives, and the runner proposes a finding for what it answers, which a person approves into a violation of that kind.
16. `right_reading` names a kind exactly where `inspections-2.jsonl` draws a condition, "needs a person" for its covered picture, and the lawn as `may_also` for its pictures of weeds and for no other.
17. The second golden file is the pinned one, holds 460 cases in its three sets with the counts of the table and 130 conditions in a set of 200, every case's `expect` is what `right_reading` gives, and `may_also` holds the lawn in exactly the cases that show weeds beside a kept lawn and expect a read; the first golden file is the pinned one.
18. The eval with the stand-in scores 60 of 60 on `dev-2`, refuses the stand-in and `--limit` for `test-2` and `holdout-2`, and meets the seven numbers on results written out in a test; `passes()` fails where each of the seven is broken alone; a set of 200 in which every `containers_pickup_day` case or every `lawn_no_rule` case ends with a finding does not pass; and in a `weeds` case a reply that names the lawn beside weeds is right, one that names the lawn alone is a miss, while in a `lawn_only` case a reply that names weeds is a false finding.
19. A set of the second file is refused without a completed live run of `dev-2` with the model and the fixed text in use, a completed run of `dev` does not open it, `holdout-2` is refused before `test-2` was measured and failed, and a run of a set of the second file marks no set of the first file spent.
20. On the small world the seed with `--file` gives the readings and the proposals "What `make check` and the demo run" states for it, on a copy that holds the earlier steps, executes nothing when run again, reads nothing and ends well where the load's report holds no round, and without `--file` is the 69th step as it was.
21. `load_demo` holds its four new steps last and runs them on the small world; a load under `--expect-replay` executes nothing on a copy that holds them; a copy where a visitor has approved or rejected a proposal of the round still ends well; and so does each of the two copies of criterion 11.
22. The pages: six cards in their order on the Rules view, a form that offers a kind in force, the letter's line "Notice 1 about" with the kind's words for each new kind, and no pickup day asked for a new kind.
23. The browser file passes, with its six parts, and the four photographs are written.
24. `make check` and `make check-prod` exit 0 from a clean state.
25. Part two: where a run of `test-2` was made, it is recorded with its seven numbers, passed or not, and the report says what the drawings are; where none was made, the progress file says why.

## Testing Plan

Server tests beside the code, a file of rolled-back tests apart from a file that commits. The tests of the tables in `server/inspections/tests/`; of the drawing in `server/world/tests/test_pictures.py`; of the wordings in `test_sightings.py`; of the two files, their loads and the verifiers beside the tests of the first files; of the versions of the fixed text, the stand-in and the eval in `server/agents/tests/`. Page tests beside the pages. A deliberate break for each criterion that states a refusal, a rule of the database, a count, an order or a check, made in a copy under `var/` and recorded with the test that caught it. A test that held three kinds as an exact list is brought to six and named in the progress file; none is taken out or made looser. The migration is shown on loaded data in the build (inbox rule 10): applied, taken back and applied again once on the build's own development database with the demo's world loaded and no row of a new kind, with the rows of the six tables hashed before and after; and taken back once more with a row of a new kind there, to see the database refuse.

## Files this piece changes

New: `server/inspections/migrations/0003_more_kinds.py`; `server/world/upkeep.py`; the three templates; `server/world/management/commands/build_upkeep.py`; `scripts/check_more_kinds.sh`; `web/e2e-kinds/three-more-kinds.spec.ts`, `web/playwright.kinds.config.ts` and the test that holds the file there; the tests of each.

Changed, and only as stated:

| File | What changes |
|---|---|
| `server/inspections/kinds.py`, `models.py`, `api.py`, the three commands' payloads, `server/audit/things.py` | Six kinds |
| `server/world/pictures.py`, `management/commands/draw_picture_samples.py` | Drawing 2 and its samples; nothing of drawing 1. The tests of the samples hold their number, their sheets and the thirteen names of a scene |
| `server/world/inspections.py`, `management/commands/build_inspections.py` | `scene_json`, `scene_of`, the new sentences of `OBSERVATIONS`, and the tuple of the first files' three kinds, which `build`, its summary and the command read in the place of `RULE_KINDS` |
| `server/world/sightings.py` | The three tables and the three branches |
| `server/world/documents_load.py`, `inspections_load.py`, and the four commands `load_documents`, `verify_documents`, `load_inspections`, `verify_inspections` | `--file` and `--also` |
| `server/world/inspection_cases.py`, `management/commands/build_inspection_golden_set.py` | The second golden file; the first is written from the tuple of three kinds |
| `server/world/params.py`, `demo.py`, `management/commands/load_demo.py` | Two offsets, four steps, what `--steps` loads, and the words of the last line where a line was passed over |
| `server/agents/inspection_model.py`, `inspection.py`, `inspection_eval.py`, `inspection_grading.py`, `inspection_record.py`, `files.py`, the commands `eval_inspection_agent`, `show_inspection_eval_failures` and `seed_photograph_readings` | The version's kinds and `v3`; the stand-in; the sets of the second file, their bar and their record; `--file` |
| `Makefile`, `scripts/check_prod.sh` | The targets `upkeep`, `load-upkeep` and `inspection-golden-2`; the new script and the new browser run in `make check`; the production check's readings |
| `scripts/check_board_report.sh` | One comment: its command is the demo's 54th and 55th steps, and not its last two |
| The tests that hold the end of `make check` and the number of its browser runs, and the tests that hold the demo's steps | One script and one run more; four steps more, with the sums and the last lines that move. A test that loads the whole list and then verifies passes `--also`, or stops before the four |
| Of the screens: `states.ts`, the files of `web/src/pages/inspections/` where a test shows one is needed, and the tests that hold a list of kinds; `web/e2e/inspections-rows.ts` | Six kinds; the rows the new browser file changes |
| `web/e2e/zz-small-window.spec.ts`, and any other browser file of the first run that a run shows holds the Rules view to three cards | Six cards, three of them with a rule's text |
| `web/openapi.json`, `web/src/api/schema.d.ts` | By `make types` alone |
| `docs/hosting/railway.md`, `docs/evals/inspection-agent-runs.jsonl`, `docs/evals/inspection-agent.md`, the progress file and the builder's decision log | As every piece; the record under `docs/evals/` by the eval's commands alone, and the page beside it by them and once in part one, from the record as it stands |

Nothing of `server/actions/`, `server/tenancy/`, `server/documents/`, `db/` or another app's `migrations/` changes, but for a test's exact list that this piece lengthens. `server/agents/prices.py`, `spend.py`, `model.py`, `tracing.py` and `record.py` are not changed.

## Rules for this piece, added to the "Inspection rules"

The merge also brings the rows of `make check`, `make check-prod`, `make picture-samples`, `make inspection-golden` and `make eval-inspection-agent` to this piece, adds the rows of `make upkeep`, `make load-upkeep` and `make inspection-golden-2`, and brings hosting rule 4, look rule 10, the sentence on the agent's measurement, and inspection rules 19 and 25, which name the first file's twenty sign cases, `dev` and the second version.

1. The kinds are six, in one order, `RULE_KINDS`. A kind is added by a migration that writes the list out, and in every place that writes it: a test holds each to that list.
2. Weeds are of the walk and the driveway, and grass and weeds in the yard are the lawn's. The standards speak of paving alone, so a lawn left to grow is never weeds, and the golden file holds that. Whether weeds in the paving also break a lawn's rule its texts do not say: `unsettled` of `server/world/sightings.py` names it, a case carries it as `may_also`, and it is graded neither way. Inspection rule 12 reads with that: what the texts do not settle is never drawn, or is named there.
3. A scene of drawing 1 holds ten values and its line ten; one of drawing 2 holds thirteen. What either version draws is never changed once it is on `main`.
4. A later file of the world is a file of its own. A file of the world that is pinned gains no line, the code that writes it keeps the kinds it was written with, and a step of the demo loads what it loaded. A verifier holds the database to the files it is named. A load of a later file passes over a line whose place a visitor's row has taken, with what rests on it, says so and ends well.
5. A version of the fixed text keeps the kinds it was written with, so that its digest stands and a reply under it is read as it was. The measurement that is said of the agent is of the version that runs: with six kinds, that of `test-2`.
6. A rule on walls is recorded by the world only where the owners keep the walls, and a rule on weeds or a mailbox only where they keep their lots. What a person records is that person's reading of the documents.

## Known limits accepted for this piece

- The new conditions are drawings, as the earlier ones are, and each is drawn one way. A pass says the model finds what this project draws and nothing of a real wall, a real walk or a real mailbox.
- Every wording of a new section is broken by the same conditions. The measurement does not show that a wording was read.
- "Weeds" in the product is weeds in paving. Weeds in a planting bed are not drawn and belong to no kind.
- A photograph of drawing 1 shows no mailbox. Read against a rule on mailboxes it shows nothing of that kind, and the page says, by the second piece's rule, that the round was read before the rule was recorded.
- On a hosted copy the round of March says, for each new kind, that its photographs were read before that kind's rule was recorded. That is so, and nothing is read again.
- A set of the first golden file can still be run, with the fixed text in use, and would then be a run of six kinds against cases of three. Nothing in this piece runs one.
- `test-2` holds 6 cases of containers on the pickup day and 6 of a lawn with no rule, where `test` held 12 and 10. It shows both with fewer cases than the pass of 2026-12-01 did.
- Of its 130 conditions 24 are of the lawn, 10 of trash containers and 10 of vehicles, where `test` held 36, 37 and 35 of 108. The seventh number holds the 30 cases of one earlier condition to 28 right; it is still a thinner showing of each earlier kind, and the sentence the merge brings says so.
- Whether weeds in the paving break a lawn's rule is not measured. Where the agent proposes the lawn beside weeds for one picture, a person decides, as with every proposal.
- No model was measured on a picture of drawing 1 against six rules. The two rounds the demo holds were read by the stand-in, against three.
- No case holds weeds in the paving where the lawn's rule alone is in force: every association of the world that has a lawn rule has the standards.
- The standards take effect on 2025-05-01, and nothing holds a finding's round to the day its rule's document took effect: a person can record a finding of a new kind on a photograph of February. The agent's seed reads the round of May alone.
- The lender questionnaire agent is sent every document of an association. After the standards are loaded its request for 35 associations holds them too. Its measurements were made without them, and it is not measured again here.
- A hosted copy on which a visitor started a round for 2025-05-12, or recorded a document under the standards' title, before the steps first ran never gains the part that was passed over, short of being started afresh.
- If `test-2` does not pass, the agent still proposes findings of the new kinds, as it proposes everything, and the report and `CLAUDE.md` say that it did not pass. `holdout-2` is there for a measurement after a change, in a later piece.

## Rollback Plan

A revert of the merge alone is not enough once the steps have run. The code before this piece types every response to a kind of three names and has no words for a fourth, so on a copy that holds a row of a new kind the Inspections pages of `assoc-001` would fail. So the rollback is one of two, the founder's choice at the time: revert the merge and start the hosted copy afresh, as `docs/hosting/railway.md` has it, which loses what visitors typed; or repair forward, with the six names kept. The migration is not taken back on a hosted copy.

One state comes without any revert. In the first release that carries this piece the earlier `app` serves while the release job loads the new rows (`docs/hosting/railway.md`). From the load of the rule lines until the new `app` is healthy, a minute or two, and for as long as a deploy fails after it, the Inspections pages of the associations that gained a rule line fail on the earlier code. Nothing is lost or falsified by it, and `docs/hosting/railway.md` says so.

## Effort Estimate

Larger than the day first said: about the size of the second piece's first part. Six to ten hours of a build agent for part one, with one stop for the samples, and two gates. Part two is up to three runs of `dev-2` and one of `test-2`, which should settle at about 3 dollars by the second piece's prices: a call settled at about seven tenths of a cent, and a rule's text of six kinds is a little longer. What the founder is asked to allow is more, since a run reserves before it settles: 3 dollars for each run of `dev-2` and 6 for `test-2`. The spend ledger stood at about 40.66 dollars of 60 on 2026-12-01, and the guard refuses past 54.

## Out of Scope

- Any other kind: paint, fences, roofs, holiday lights, noise, pets.
- Weeds in planting beds, dead plants, and a mailbox's colour or style.
- A second reading of a photograph that was read before a rule was recorded.
- A fact of its own for a new kind, as the pickup day is for trash containers.
- A run of `holdout-2`, `holdout-a` or `holdout-b`, and a second measurement of the three earlier kinds on drawing 1.
- Rule lines proposed from the documents by an agent, fines, hearings, and photographs of real homes.

## Related

- `docs/specs/m4-7-1-inspections.md`, `docs/specs/m4-7-2-photograph-reading.md`, and their progress files.
- `docs/decision-logs/0069-inspections-and-agent-seven.md`, `0072-five-items-added-from-the-competitors-industry-report.md`.
- `docs/evals/inspection-agent.md`.

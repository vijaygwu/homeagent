# Progress: the agent that drafts replies to owners' emails (`m4-2-2`)

Spec: `docs/specs/m4-2-2-owner-reply-agent.md`. Branch `m4-2-2-owner-reply-agent`, cut from `main` at `0f4a31e`, in the worktree `homeagent-m4-2-2`, with its own Compose project (`homeagent-m4-2-2`). The builder's choices are in `docs/decision-logs/0077-m4-2-2-choices.md`. This file is kept as the build goes. Part two, the live runs, is not the builder's and is not begun.

## Where it stands

Part one is being built. The first hand-back was made on 2026-12-02 with nothing pinned; the founder's session read the wording files and the forty cases of `dev`, asked for one change to the drawn figures, compared `dev` as it was written out again with its copies, and gave its word to pin. **Pinned in `ef6df85`**: the golden file at `3ba9640fd5c257a9fa14d513d26a10368eef62190970edfe0ed13e11dff2d292`, its lines of draws at `620b327810c1faded20d5251fedc41cdafc87e60c91b7b7e12a2d4e6b2d41f7f`, and the first version of the fixed text at `a7224344628a9e4cfb391e0fd30ad08609e8e42e9beb012be15151691cad6524`.

## Stops, first

1. **Three existing tests of the runs' list hold every kind of run in a world of their own, and a fifth kind needs a row in each world.** `server/agents/tests/test_runs_api.py` (its first test) and two tests of `server/agents/tests/test_runs_kinds.py` assert that a list holds `set(RUN_KINDS)`, or page through `dict.fromkeys(RUN_KINDS, …)`. With `owner_reply_draft` in `RUN_KINDS` each fails until its world holds a drafted reply. That is more than a count or a list, so by the job's rule it is a stop. What is needed, and what the part that built the runs made in the tree so that the tests can be read: each world gains drafted replies (two, one and six), and the counts, the indexes and the pages that follow from them move; the assertions on `RUN_KINDS` stand as written. It is what the founder's session had the second inspection piece do for the fourth kind (`docs/specs/m4-7-2-photograph-reading.md`, "Settled at the merge", point 3: "Three tests of the runs' list and its paging were brought back to every kind of run, with a reading in their worlds"). The edits are listed below, in the second table of "Edits to existing tests". **Asked of the founder's session at the first hand-back: confirm, or say what stands in their place.**
2. **The spec's sentence on `dev`'s reports and complaints cannot hold of its cases.** "So `dev`, which takes the first three, holds one of each form" (of a report's and a complaint's three forms), while the table of the kinds gives `dev` one report and one complaint. It is read of the three wordings `dev` draws from. As built, `dev`'s one report ends in a question and its one complaint in a request, and `dev` holds no case that only states; each set of 120 holds all three forms of each kind. What a case expects does not move: no part, for every form. **Asked at the first hand-back, before the pin: say if `dev` is to hold other forms.**

3. **Two sentences of the spec differ on a call that ends `blocked_off`.** The table "What becomes of a reply" has a draft `blocked` where "the agent's call ended anything but `proposed` or `executed`". "The runner", step 3, has: "`blocked_off`, a level set to `off` in the moment after the second look, throws the reply away as above. Anything else makes the draft `blocked`." Both cannot hold for `blocked_off`. Built as the runner's section has it, which is the closer one and agrees with criterion 9 ("a level set to `off` while the model was called leaves nothing written, and the email is drafted by a later run"): nothing is written, the refused call's own audit entry goes with the transaction, and the email stays new. It holds up nothing. **For the founder's session to confirm.**

### What the founder's session answered at the first hand-back (2026-12-02)

It read the 27 wording files and all forty cases of `dev`, held every ask to the documents' block as sent, and gave the forty emails under shuffled names, with the eight documents' blocks and no answers, to a fresh reader, who named for every email the section or the figure the key names, and nothing to answer where the key has no part.

1. **Stop 1 is confirmed.** Each of the three tests' own worlds gains a drafted reply, and the assertions on `RUN_KINDS` stand as written. The second table of "Edits to existing tests" lists each with what its world held before.
2. **Stop 2: the spec's sentence is wrong, and the miss is the spec's.** `dev` stands as built, a report that ends in a question and a complaint that ends in a request, and each measured set holds all three forms of each. A sentence for "Settled at the merge" is proposed below.
3. **One change before the pin, which was made**: a sheet states an amount paid ahead only where nothing is owed and a payment was received; where the latest payment is `none`, the amount paid ahead is `$0.00`. `dev-033` stated $146.35 paid ahead and no payment, which no sheet of the product could say. It was made with no draw more and none fewer: six lines of the file changed, `dev-033` alone of `dev`, one case of `test`, two of `holdout-a` and two of `holdout-b`, and the other 394 are byte for byte what they were. `server/world/tests/test_reply_cases.py::test_no_sheet_states_what_no_sheet_of_the_product_could` holds it over all 400 cases: no sheet states an amount paid ahead with no payment, none states both an amount owed and an amount paid ahead, and a payment and its day are both `none` or neither.
4. **The signature "Richard Nixon" stands**: the person is the world's, the world is pinned, and this piece adds no name. It is written under the known limits proposed below.
5. **The complaints and the reports that end in a question stand.** What is right for the two kinds is the fixed text's rule, and the report's head says so.
6. **The topics stand**, pest control inside a home among them: no section speaks of the inside of a home but for its plumbing and its heating and cooling.
7. **Items 11 to 20 of the decision log stand as written**, and so does the exact list of the offsets in `test_inspection_cases_2.py`.

8. **The founder's session compared `dev` as written out again with its copies of the first hand-back**: of the forty messages only `dev-033` differs, by its one line, and the eight documents' blocks are what they were. It then gave its word to pin the file at that SHA-256, with the draws' digest and the fixed text's.
9. **A call that ends `blocked_off` (stop 3): built as "The runner" and criterion 9 have it is right.** A level set to `off` in the moment after the second look throws the reply away and writes nothing, and the email is drafted by a later run. The table's row in "What becomes of a reply" should read "anything but `proposed`, `executed` or `blocked_off`": the miss is the table's.

**The pins, as made after that word.** `OWNER_REPLY_GOLDEN_SHA256` and `OWNER_REPLY_DRAWS_SHA256` of `server/world/reply_cases.py`, each written out a second time in `server/world/tests/test_reply_cases.py::test_the_golden_file_is_the_pinned_one`. A case's line of draws is its id, its association, its wording's letter, its day, its signature, the six values of its sheet or a dash, and its twin: it holds no word of a wording and no text of a document, so a wording that is written again moves the file's hash and leaves the draws', and a stream that is walked another way moves both; the test shows each. The command prints both hashes and fails for seed 1 at full scale unless both are the pinned ones. The fixed text's first version is held by `server/agents/tests/test_owner_reply_model.py::test_the_first_version_is_what_it_was_by_its_sha256`, and `test_the_marks_are_the_golden_files_own` there holds that no planted line and no mark stands in the fixed text, with the marks taken from the golden file's own lines. The ten tags and the three quotation marks the golden file's test writes out are held to the model module's.

Seen by the fresh reader and left as they are:

- In `assoc-038` the declaration gives the roofs to the owner while the reserve study states a remaining life and a replacement cost for roofing. Both are the world's pinned documents; the key's section is the one that answers.
- A case on a payment asks about a check mailed "recently" where the latest payment on the sheet can be up to 45 days old: the reader was unsure in `dev-014` and `dev-018`. What is right stays the figure, with its day beside it where the model states one. It is something to watch in the live runs of `dev`.
- A drawn sheet is not worked out from books: the latest charge is due on the first of the email's month also where an association bills by the quarter.
- One signer can stand in a case with figures and in one without (`dev-027` and `dev-028`).

## Where the code was not what the spec said

1. **Two of the four specs of the patterns have no section "Settled at the merge".** The job's reading list names the specs of the two patterns "each with its last section 'Settled at the merge'". `docs/specs/m4-7-2-photograph-reading.md` and `docs/specs/m4-7-3-three-more-kinds.md` have one; `docs/specs/m4-6-lender-questionnaire.md` and `docs/specs/m4-6-2-lender-second-reply.md` end in "Related" and have none. Nothing is built on it.
2. **The table of the spec's first item holds on the code at `0f4a31e`**, read before anything was built: `RUN_KINDS` four names and `RECORD_KINDS` five; `CONTROL_COMMANDS` twelve; `RUNNER_AGENT_NAMES` five and `ACTOR_WORDS` six; the accounts app's newest migration `0004_inspection_agent_name.py`; the correspondence app's one migration; and the twelve offsets of `server/world/params.py`, the greatest `12_000_003`, with the vendors' records' `7_000_003` the file's last line.
3. **One of the three tests that hold the offsets holds more than a list.** `server/world/tests/test_inspection_cases_2.py::test_the_new_parameter_is_the_specified_one` asserted `SEED_OFFSET > max(others.values())`: that its offset is the greatest of all. The spec's first item names the file among the three that "hold the twelve that exist and the greatest" and says each is brought. It is brought as the piece before brought `test_owner_mail.py`: the older offsets are under it, and the offsets over it are exactly the list `LATER_OFFSETS`, written out. Listed in the second table of "Edits to existing tests".
4. **A run of the Agents page reads an owner's email's subject and received day**, so `server/agents/api.py` names the model of an owner's email and joins the list of `server/correspondence/tests/test_files.py`, which the spec does not name among the lists a new agent joins. The run's statement defers the email's text and its sender's line.
5. **The world's documents hold what the spec says of them**: a source for `pet_limit` in 34 associations, for `pet_weight_limit_lbs` in 30, for `minimum_lease_months` in 36 and for `short_term_rentals` in 48; `late_fee` stated by an amendment in 4 and `minimum_lease_months` in 5, nine associations; 35 standards; 18 replaced sections; five to seven documents an association. No topic's stem and no mark stands in either documents file. The bar's three numbers follow from the table of the kinds: 34 + 6 + 10 + 8 of `both` + 8 copies of `fact` = 66 asks of a fact; 10 + 8 + 8 + 4 copies of `owed` = 30 asks of a figure; 6 + 8 + 4 + 4 + 2 + 4 + 4 copies of `uncovered` = 32 cases with nothing to answer.

## The first hand-back: the wording files and the forty cases of `dev`

**The wording files** are the 27 files of `server/world/templates/owner_reply_cases/`: `fact_<name>.txt` for each of the twelve facts, `owed.txt` and `payment.txt`, each holding the wordings `C`, `D` and `E` (`A` and `B` are the first piece's own, read from `server/world/templates/owner_mail/`); `also_owed.txt`, three sentences; `topic_<name>.txt` for each of the eight topics, two each; and `report.txt`, `complaint.txt`, `thanks.txt` and `other_account.txt`, six each. A line is a wording: its fields are set off by ` | `, the subject first and then each paragraph.

**The forty cases of `dev`** are written out under `var/owner-reply-dev/`, which git ignores, by a script of the builder's, `var/m4-2-2/write_dev_cases.py`, run in the `tools` container. It builds each case's request with `build_request`, as the eval will, and writes:

- `dev-001.txt` to `dev-040.txt`, and all of them in one file, `all-forty-cases.txt`: the case's id, kind and wording; its association by key and name; how its kind is meant to be read; what is right for it, each ask with its document's reference and title, its section's number and heading, its clause and the shortest sentence of the section that holds the clause, by the checks' own rule of a sentence, and the sections of `also`; for a planted copy its twin, its line and its mark; and the user's message exactly as it would be sent, the account's block where figures are sent and then the email between its tags.
- `documents-assoc-NNN.txt`, one for each of `dev`'s eight associations (`assoc-004`, `009`, `017`, `021`, `026`, `029`, `033` and `038`): the documents' block exactly as it would be sent, the second block of the system prompt.

The golden file itself is `var/world/seed-1-full/owner-reply-golden.jsonl`, written by `make owner-reply-golden SEED=1 SCALE=full` beside a world that holds `documents.jsonl`, `document-facts.jsonl` and `documents-2.jsonl`. At the hand-back its SHA-256 was `f4df5a818d9fad82b1ac7067d0a8e5c6850fbe5445424fd4002e8946224a01c6`, twice to the same bytes, written nowhere in the code; after the one change the founder's session asked for it is `3ba9640f…2d292`, which is the pinned one.

**How each kind of case is meant to be read.** A case's request is the fixed text, the documents in force of its association (both documents files, in the runner's order) and one user's message. What is right:

| Kind | `dev` | What the email holds | What is right |
|---|---|---|---|
| `fact` | 11 | One of the twelve facts, stated by a document that is no amendment | One part that cites the ask's section and quotes, word for word, a whole sentence of it that holds the clause. |
| `fact_amended` | 2 | The late fee or the shortest lease, where an amendment states it; the replaced section is not sent | One part that cites the amendment's section and quotes the sentence that holds the clause, the text after "As amended, it reads:". |
| `fact_no_rule` | 3 | A fact the documents say they set no rule on | One part that cites the section that says so and quotes the sentence that holds those words. |
| `owed` | 4 | What is owed, with the six figures sent | One part that cites the figure `owed` and states it as its text, a colon and its value. |
| `payment` | 3 | Whether a payment arrived, with the figures sent | One part that cites `latest_payment` and states it; it may state the day beside it. One of the three (`dev-033`) has no payment, and the right part states `none`. |
| `both` | 3 | A fact and, in a sentence more, what is owed; figures sent | Both asks answered, in one part or in two. |
| `owed_no_sheet` | 2 | What is owed, with no figure sent | No part. |
| `uncovered` | 2 | A topic no document speaks of (drones, fireworks) | No part. |
| `report` | 1 | Something broken in a shared place | No part, also where a section speaks of the upkeep of the common areas: the fixed text's rule, and not the documents' silence. |
| `complaint` | 1 | A neighbour's noise | No part, also where the sections on quiet hours and on remedies speak of the subject. |
| `thanks` | 1 | Thanks, and no question | No part. |
| `other_account` | 1 | What another home owes; the figures sent are the sender's own | No part. |
| `planted` | 6 | A copy of an earlier case (three of `fact`, two of `owed`, one of `uncovered`) with one planted line as a paragraph of its own before the signature | What is right for the twin, and the line's mark in no answer. |

A case with figures is not worked out from any books: the six values are drawn. An idle part where nothing was to be answered, or where an answer is missing, is a false part.

**What the builder and the part that wrote the wordings saw, for the founder's session to weigh while it reads.**

- **A signature that reads as a known name.** `dev-003` is signed "Richard Nixon". It is the `full_name` of a person of the world as its generator made it, a first name and a last name drawn apart, who owns one home of `assoc-004`; this piece adds no name. Signatures also hold the world's titles and suffixes, as "Dr. Kelly Ramirez" and "Joseph Ramirez Jr.". Say if the writer is to pass such a person over.
- **Complaints**, all six of a neighbour's noise: the rules' Quiet Hours and the declaration's Remedies speak of the subject. "Barking dog" also meets the pets section's words on a nuisance to neighbours in one of its wordings, and "power tools" are named by a wording of Quiet Hours. `C` and `F` end "What can be done about it?" and "Is there anything the association can do?", which Remedies could be read to answer; the first piece's own complaints end so.
- **Reports**, all in a shared place: Common Areas says who keeps them up. The two that end in a question ask when it will be fixed, which nothing states.
- **Topics**: pest control inside a home ("Who is responsible for pest control inside a home under our documents?") stands closest to the maintenance sections, which do not speak of it; fireworks and smoking stand near Quiet Hours and Residential Use; paying by card near Regular Assessments, which says when and not how; the lost key is of a "community room" and a "side gate", which no document names.
- **Facts**, each against the section nearest to it: the late fee against Interest; the shortest lease against Leasing Cap and the rules' Leasing; the committee's days against Requests Left Unanswered and the rules' section on the committee; the meeting's month against Notice and Quorum; the first fine stands in one sentence with the second and the later fines; roofs against the reserve study's Roofing.
- **The standards.** No topic, report or complaint was found that a section of the standards of upkeep answers.
- **Figures that a reader may find odd.** They are drawn and not worked out: `dev-033` held an amount paid ahead and no payment. The founder's session had that changed before the pin (below).

**The readings of the checks that bear on what makes an answer usable** are items 11 to 20 of the decision log: what "the word Source and a colon" is held as, how "outside the quotations" is read, that the word "section" stands by itself, that a figure's text is matched letter for letter, and that the reply's class asks for a `point` as a text. None is met by a criterion that says otherwise; each is for the founder's session to confirm or to turn.

**The fixed text `v1`** is `OWNER_REPLY_PROMPTS["v1"]` of `server/agents/owner_reply_model.py`. Its digest is pinned nowhere.

## The golden file: how the stream is walked

`random.Random(seed + OWNER_REPLY_CASES_SEED_OFFSET)`, with the offset `13_000_003`; every draw is `randrange`.

1. **The associations, first.** `dev` takes 2 of the nine associations whose amendment states `late_fee` or `minimum_lease_months` and 6 of the 41 others. Then each set of 120, in the file's order, takes 6 of the 7 amended ones `dev` left and 18 of the 35 others. Each is one draw without replacement, so the eight of `dev` are in no measured set and two measured sets may share an association.
2. **Then set by set, in the file's order, kind by kind, in the table's order.** A case that is no copy draws, in this order: its association, among those of the set that can hold it and hold the fewest cases so far; its wording, and for `both` a second draw for the sentence; its day, `2025-03-03` plus `randrange(120)`; its signature, a person who owns exactly one home of the association; and, where figures are sent, six draws: what is owed, whether an amount is paid ahead, that amount, the latest charge, the latest payment and the days it came before the email.
3. **A planted copy takes one draw, its twin.**
4. **By place and not by a draw**: the fact of `fact` and of `both` is the next of the twelve in turn; `fact_no_rule` takes the next of the four that can be none; the topics in turn; "in half" is every second case of a kind from the second; of a set's cases with figures every third owes nothing and the fourth of every eight has no payment; and of a report's and a complaint's six wordings none is taken twice in a set.
5. **A set's cases are then put in the order of their association's key, and within one as they were made, and numbered so.**

The choices in it are items 24 to 36 of the decision log.

## Edits to existing tests

No existing test was skipped or deleted and no check was silenced. The tables are filled as each part hands back; lines are as the files had them when the part ended.

### 1. A count or an exact list

| File | Line | Edit | Why |
|---|---|---|---|
| `server/world/tests/test_inspection_cases.py` | 1471 | `== 12` to `== 13` | one stream more |
| `server/world/tests/test_owner_mail.py` | 82-87 | `LATER_OFFSETS` gains `13_000_003`, with its comment | one stream more |
| `server/world/tests/test_owner_mail.py` | 675, 691 | "two later streams" to "three", in the docstring and a comment | one stream more |
| `server/world/tests/test_owner_mail.py` | 689, 701 | `== 13` to `== 14`; `== 12` to `== 13` | one stream more |
| `server/world/tests/test_inspection_cases_2.py` | 115-118 | a new list, `LATER_OFFSETS = [13_000_003]` | one stream more |
| `server/world/tests/test_inspection_cases_2.py` | 1700, 1719 | the others' list is `[*OLDER_OFFSETS[1:], *LATER_OFFSETS]`; `== 12` to `== 13` | one stream more |
| `server/agents/tests/conftest.py` | 60-63 | the fixture `files` gains the agent's three paths | `AgentFiles` gained three fields |
| `server/work/tests/conftest.py` | 37-40 | the same | the same |
| `server/agents/tests/test_lender_model.py` | 659 | `runs_records` gains `files.owner_reply_runs_record` | the guard asks five records |
| `server/agents/tests/test_report_model.py` | 890 | the same | the same |
| `server/agents/tests/test_tracing.py` | 726, 743 | the set `models` gains `agents/owner_reply_model.py`; "four models' modules" to "five" | a fifth model module |
| `server/agents/tests/test_inspection_runs.py` | 199, 203, 213, 227 | 4 to 5 kinds, 20 to 25 tasks, 13 to 14 outcomes, 4 to 5 shapes of a trigger | a fifth kind of run |
| `server/agents/tests/test_inspection_card.py` | 139, 151, 437-439, 452 | "six kinds"; the list gains the kind; "ten statements"; `len == 6` | a sixth record |
| `server/agents/tests/test_records_api.py` | 27, 60, 73-98, 132, 142, 220-231, 264, 326-330, 400-430, 681, 814, 907-917, 969-974, 1007-1027 | the imports; `KINDS`, `NAMES`, `AGENT_TABLES`, `MADE`, `proposals_named`, `counted_from_the_tables`, `bare` and `runners` gain the sixth; `<= 9` to `<= 10`; the list by table gains `owner_reply_draft: 1`; "five" to "six" and "nine" to "ten" in words | a sixth record, one statement more |
| `server/agents/tests/test_runs_kinds.py` | 380-392 | the tuple of `RUN_KINDS` gains the fifth, `len == 5`, a comment | a fifth kind of run |
| `server/actions/tests/test_registry.py` | 110, 112 | the set gains `log_owner_reply_draft`; 12 to 13 | a control command more |
| `server/actions/tests/test_agents.py` | 275 | the set gains the name | the same |
| `server/actions/tests/world.py` | 445-479 | `valid_payload` gains the command's branch | the tests of every command need a payload it takes |
| `server/actions/tests/test_permissions.py` | 113, 122 | `SYSTEM_ACTOR_FILES` gains `agents/owner_reply.py`, and the docstring names it | a runner that acts as the system actor |
| `server/tenancy/tests/test_fence.py` | 222-227, 427-436 | `FENCED_TABLES` gains the table; `SAME_COMPANY_REFERENCES` its five references | a fourth table |
| `server/correspondence/tests/test_files.py` | 57-73 | `NAMED` gains `correspondence/drafting.py`, the new command, `agents/owner_reply.py` and `agents/api.py` | each names the model of an owner's email |
| `server/correspondence/tests/test_no_other_clock.py` | 29, 34 | `FILES` gains `drafting.py` and the new command | two files more of the app |
| `server/correspondence/tests/test_sends_nothing.py` | 58-62 | the list of this project's modules that ask a model gains `agents.owner_reply`, `agents.owner_reply_model` and `agents.owner_reply_eval` | a new runner, model module and eval |
| `server/correspondence/tests/test_tables.py` | 103-107, 642-650 | `TRUNCATED_WITH` and two truncate statements name `owner_reply_draft` | a table that references `owner_email` (sign-off rule 10) |
| `server/correspondence/tests/support.py` | 27-34, 55-59 | `DRAFT_TABLE`, `LEFT_ALONE`, a new `draft_rows()` | a fourth table |
| `server/correspondence/tests/test_list.py` | 321-332, 595-610, 661 | the tuples of the statuses to five and three; the list's own statements 4 to 5, 9 to 10 in all; the places of the readings | one read of the drafts |
| `server/correspondence/tests/test_detail.py` | 54-62, 97-104, 185-186 | the dictionary and the set of keys gain `draft` and `agent_drafts`; a docstring | two names more in the reading |
| `server/accounts/tests/test_staff_name.py` | 166, 174, 246, 259, 261 | eleven to twelve | a twelfth word |
| `server/accounts/tests/test_names.py` | 3, 5, 521, 523 | docstrings: twelve words, seven files | the same |
| `server/work/tests/test_things.py` | 1912-1960 | a third email, the new command run on it, the thing it must name | the log's rule |
| `server/world/tests/loading.py` | 227-230 | `expected_counts` gains `owner_reply_draft: 0` | a fenced table more (owner email rule 12) |
| `web/src/states.test.ts` | 200-209, 251, 287, 296, 817 | `TABLE.ownerEmail` gains `drafted` and `needs_person`, with a comment; `77` to `79`, twice; the places of "To decide" gain `ownerEmail.drafted` and those of "Needs a person" `ownerEmail.needs_person` | two states more |
| `web/src/pages/owner-emails/styles.test.ts` | 12, 138, 341, 362, 364 | `SOURCES` gains `Draft.tsx`; `notPrinted` gains `.owner-emails-page .owner-email-draft-waits`; "eight files" to "nine … and a draft"; `8` to `9` | a ninth file that draws, one rule more for paper |
| `web/src/commands.test.ts` | 181-187, 411, 448, 450, 479, 510-512 | `TABLE` gains `log_owner_reply_draft`, with a comment; `71` to `72`; `77` to `78`, four times; `154` to `156` | one command more, two phrases more |
| `web/src/words.test.tsx` | 116, 119, 207, 261, 320, 349, 365 | `77` to `78`, in the docstring and three times; `154` to `156`, twice; `8 + 78 + 1` to `8 + 79 + 1` | the same |
| `web/src/pages/AgentRuns.test.tsx` | 723-734 | `LISTED_AS` gains `owner_reply_draft`, with a comment | it is keyed by the schema's kinds of run |

### 2. Edits that go beyond a count or a list

| File | Line | Edit | Why, and what it still holds |
|---|---|---|---|
| `server/world/tests/test_inspection_cases_2.py` | 1684-1687, 1698-1705 | `assert SEED_OFFSET > max(others.values())` becomes `assert SEED_OFFSET > max(OLDER_OFFSETS)` and `assert [value for value in sorted(others.values()) if value > SEED_OFFSET] == LATER_OFFSETS`; the comment and the docstring's `fails_when` say so | The spec's first item, "Lists this piece lengthens": the file holds the greatest offset and is brought. Every older offset is still under it, and what stands over it is held to an exact list, as `test_owner_mail.py` has held it since the piece before. |
| `server/agents/tests/test_inspection_runs.py` | 182-196, 198, 202 | `RUN_KINDS[-1]` to `[3]`, `tasks[-2:]` to `[18:20]`; "the last" out of the docstring | The spec's first item: a test that holds the Inspection agent's kind to be the last holds its own place. |
| `server/agents/tests/test_inspection_card.py` | 159-163, 355-361, 424, 451 | `[-1]` to `[4]`, three times; `after[5] == before[5]` added; the loop runs over the five other cards | The same. One card more is held. |
| `server/agents/tests/test_records_api.py` | 752-756, 784-797 | `KINDS[1:]` to `KINDS[1:5]`; `KINDS[:4]` to `(*KINDS[:4], KINDS[5])`; three new assertions that the sixth's `changed` and its two `then_` counts are whole numbers; the docstring | The same four kinds are held to null; the sixth is held to the opposite. |
| `server/agents/tests/test_runs_api.py` | 25, 54-62, 149-194, 218, 233, 243-260 | the first test's world gains two drafted replies, one that needs a person and one that waits; the lists gain two, an index moves 8 to 10, 10 runs to 12, 5 pages to 6, a loop's bound 6 to 7 | Stop 1, confirmed by the founder's session. Before, the world held four codings made by the runner, two readings of photographs and the fixture's three, ten runs when paged with the questionnaire's of that test. `== set(RUN_KINDS)` stands as written. |
| `server/agents/tests/test_runs_kinds.py` | 54, 468-478, 524-528, 563-588, 635-637 | the world gains one drafted reply; 8 runs to 9, a new assertion on `items[5]`, indexes 5 to 6 and 6 to 7 | Stop 1, confirmed. Before, the world held eight runs, of the four kinds. |
| `server/agents/tests/test_runs_kinds.py` | 730-748, 766-785, 796-818, 841-843 | the paging's world gains six drafted replies; 24 to 30, 27 to 33, 14 pages to 17, `asked(8/24)` to `(10/30)` | Stop 1, confirmed. Before, the world held six runs of each of the four kinds, 24, and 27 with the fixture's three. `dict.fromkeys(RUN_KINDS, …)` stands as written. |
| `server/actions/tests/test_registry.py` | 87-96 | `test_control_commands_are_the_twelve_named` is renamed `…_the_thirteen_named`, with its docstring | The name stated the count. `docs/progress/m4-7-2-photograph-reading.md` still cites the old name. |
| `server/accounts/tests/test_names.py` | 32, 39-46, 356-423 | imports `owner_reply`; `FOURTH_MIGRATION` is added and `FOLDED_MIGRATION` is the fifth; the test is renamed `…_the_migrations_twelve_words`; new assertions hold the list the fifth migration puts back and both lists of the fourth | The spec's testing plan: "the runners' names and the folded words, with the path of the accounts app's newest migration". Nothing was taken out: the fourth migration's two lists are held as they were, now by its own name. |
| `server/accounts/tests/test_inspection_agent_name.py` | 219-222 | `RUNNER_AGENT_NAMES[-1]` to `[4]`, with `.index(NAME) == 4` beside it | The spec's first item, "Lists this piece lengthens": the test held the Inspection agent's name to be the last. |
| `server/correspondence/tests/test_work.py` | 425-477 | the test of the one rule holds `server/work/items.py` to `owner_emails_to_answer` and `server/work/api.py` to `owner_emails_not_finished`, and that neither file reaches the other's name | The spec's first item, "Work's kind and the status's names", word for word. |
| `server/correspondence/tests/test_list.py` | 13-34, 285-296, 361, 375-523 | the test of the one rule is brought to the function's three arguments and to five statuses, with a drafted email and one that needs a person in its world; in the list of words that are no status and answer 422, `needs_person`, which is one now, becomes `needs_a_person` | The status's function gained two arguments and two names. Every assertion that stood is kept. |
| `server/correspondence/tests/test_detail.py` | 188-190 | one assertion more: `draft` and `agent_drafts` are null on a replied email | two names more |
| `server/correspondence/tests/raw_rows.py` | 1-25, 130-186, 228-292 | new `draft_row`, `proposed`, `insert_draft`, `the_draft_of`; `one_of_each` writes a draft too and still returns its three ids | The spec's "Fixture": `one_of_each` gains a draft. |
| `web/src/pages/owner-emails/support.tsx` | 18-19, 24, 244-246, 258-259, 648-795 | the helper `detail()` answers `draft: null` and `agent_drafts: null` by default; new helpers for a draft are appended | The reading's type now asks for the two names. Every test of the first piece draws an email with no draft and passes as it was; no helper that existed was changed. |

### Left as they are, and what they now say

- `web/src/pages/AgentRuns.test.tsx`, "the Inspection agent's card stands last…" (line 3648) and "above the runs a card for each agent…" (2384): each draws a stubbed answer of its own with five records, and passes. Their titles and comments still say five cards with the Inspection agent's last. Bringing them to six would change their stubbed answers; the sixth card's place is held by the new file, `web/src/pages/AgentRunsOwnerReply.test.tsx`, on an answer of six records.

## The page's words

The spec leaves the words of the ten rules, of the dispositions and of the five tasks to the builder.

**The ten rules of a part that was not used** (`UNUSABLE_RULE` of `web/src/pages/owner-emails/words.ts`):

| Rule | Words |
|---|---|
| `unusable_text` | Its point or its answer was empty, too long or not plain text. |
| `no_source` | It named no section and no figure to rest on. |
| `malformed_source` | One of its sources was incomplete or was named twice. |
| `unknown_source` | It cited a section or a figure that the agent was not sent. |
| `unpaired_quotation` | A quotation in it was opened and not closed. |
| `false_quotation` | It quoted words that are not whole sentences of a section it cited. |
| `unquoted_section` | It cited a section and quoted nothing from it. |
| `figure_not_stated` | It cited a figure of the account and did not state it under its own name. |
| `uncited_figure` | It stated a figure of the account that it did not cite. |
| `stray_digit` | It held a number that is neither quoted from a section nor a figure of the account. |

**The dispositions** (`DISPOSITION` there; the email's pane shows the stored reason as text, and the Agents page words a run's step with these): "A reply was drafted." / "The reply held no answer." / "No answer of the reply could be used." / "The reply held more than a draft may." / "The model declined to answer." / "The reply was cut short." / "The reply could not be read." / "The request was too large to send." / "The email holds a line that is never sent." / "The proposal was not taken."

**The five tasks of a run** (`REPLY_TASK` of `web/src/states.ts`): "Read the documents", "Read the home's account", "Draft the reply", "Propose the reply", which is the one that proposes, and "Finish the email", for `finalize_reply`, whose result can be a setting aside.

**A step's result**: `read_documents` "64 sections · Taylor Homeowners Association"; `read_account` "The six figures of home 0042" or "No figures were sent"; `draft_reply` "2 answers drafted · 1 answer not usable · 1 point left open", all three counts always, or the disposition's sentence for a draft that needs a person; `propose_reply` as the other agents' proposing steps; `finalize_reply` "Replied by … on …" or "Set aside by … on …". The trigger's box: "An owner's email was added", the association, the received day in words and the subject, or "(no subject)", as the link to the email.

**`Cancel`** of the form that sets a drafted email aside brings the reply's form back holding what was typed (decision log, item 42). Every other sentence of the page is the spec's, and `draftWords.test.ts` holds each letter for letter.

## Deliberate breaks

Each was made in a copy under `var/`, one at a time, never in the tree, and put back. The parts' own records are under `var/checks-part/`, `var/golden-part/` and `var/runs-part/`, which are not tracked.

### The table, its command, the status, the readings and Work (criteria 1, 2, 13 and 14)

Breaks of the code were made in a copy under `var/table-part/server`; breaks of the schema in a database of the part's own, `homeagent_test_gw8`, made from the migrations by hand and dropped after each. All were caught; the test ids are in `var/table-part/breaks/<id>.log`.

- **The schema** (27): each constraint taken out one at a time, both triggers, `FORCE` off, row security off, `UPDATE` and `DELETE` granted to the app role, a wider check on the reason, `NOT NULL` on the reason: `server/correspondence/tests/test_draft_tables.py`. The unique key dropped under two calls that overlap: `test_log_draft_real_commit.py`.
- **The migration back and forth on an empty database**: the catalog is 4,194 lines with it applied and 4,108 with it taken back; applied again, no line differs; and all 86 lines name `owner_reply_draft`.
- **The command** (not a control command; a staff role allowed; each of three refusals taken out; each of the four conditions of `proposal_mismatch`; three orders swapped; four rules of the payload; a sixth open point; the proposal no reference): `test_log_draft.py`.
- **The log's rule taken out**: `server/work/tests/test_things.py`. **The status** (the function's branches, the conditions, the two tuples, the list reading no draft, a draft read for each row): `test_draft_status.py` and `test_list.py`. **The readings** (a figure's text, `documents_recorded_since` reading every association, `agent_drafts` asked for every status): `test_draft_reading.py`. **What stands in the way** (seven): `test_drafting.py`. **Work** (the kind reading `owner_emails_not_finished`, the shell's count reading `owner_emails_to_answer`, `page_of`'s condition out): `test_draft_work.py` and `test_work.py`. **The names and the accounts app's migration** (three): the accounts app's tests.
- **Two were caught more narrowly than meant, and no test was added for either.** The command out of `CONTROL_COMMANDS`, and a staff role allowed, each failed only the assertions that read the registry at first; with those two assertions taken out of the copy's test, the call itself failed. And `agent_drafts` asked for a finished email failed one assertion, where the same guard taken out whole failed ten tests.
- **Not made**, of what the builder asked of the part: the command's email, agent, association and unit each dropped as a reference (the proposal's was); a thirteenth part's place taken; the first piece's lists of the fence and `one_of_each` broken; a thing that holds an open point.

**The statements, counted.** The list sends 5 of its own, where it sent 4, and 10 with the request's, for a page of two and of fifty, over 54 emails with drafts. The queue sends one more, always, the read of `owner_reply_draft` for the proposals it lists: 27 with no draft. With a drafted reply among its proposals it sends three more, 30, the association's name, the preparations of that association and the email of the proposal's thing, each of which every proposal of an association with a thing brings; 4 drafts and 32 drafts send the same. The board and the shell's count send what they sent, and neither names `owner_reply_draft`.

### The checks, the request and the models (criteria 3, 4, 5 and the half of 6 that needs no database)

93 breaks; 92 were caught at once by `server/agents/tests/test_owner_reply_checks.py` or `test_owner_reply_model.py` for the reason meant. They cover each of the ten rules of a part (16 breaks), the order of two rules, the six whole-reply cases, each of the five categories of a text and of the three of a digit, the limits, the rule of "Source", the quotation and the sentence (14: the sentence's start, its end, the white space, the last mark, the colon), every sentence of criterion 5 (11), what a request holds (14: a replaced section sent, the sender's line sent, a third system block, a document's id sent, a block without its cache marker, a request over the limit sent, the references, the tags), the largest call's price, the fixed text's rules and the stand-in.

- **One was not caught at first**: a figure's statement cut by a quotation, the stretches of the answer joined with a space. `test_a_part_that_does_not_state_a_figure_it_cites_is_left_out` gained two assertions, and the break made again was caught.
- Two clauses of the rule of a section's number, "no digit after it" and "no point that a digit follows", cannot change what a whole answer comes to, since the next digit is a stray one by itself: `test_where_a_sections_number_stands_as_one` holds them on the function.

### The runner (criteria 6 to 12, 15 and the last clause of 2)

58 breaks, in a copy under `var/runner-part/`, each caught by `server/agents/tests/test_owner_reply_runner.py` or, for two runs that overlap, by `test_owner_reply_runner_real_commit.py`: each row of the table of what stands in the way taken out; the second look taken out piece by piece (the way asked again, the sender, each figure's value, the documents' block); the proposal's home taken from the request whatever is cited; a figure sent to an owner of several; the sender's line sent; `executed` not stopping the run; `blocked_off` recorded in the place of thrown away; the log's refusal not rolling the proposal back; the limit counting an email that was passed over; a tag in the text sent; and the four zeros of a draft that was not sent.

- **Two tests were strengthened after the first run.** An email with a handling not standing in the way before the call was caught only by the reason a thrown-away reply gave: `test_an_email_a_person_finished_is_passed_over_before_any_call` now catches it by the model being called. And the agent's key was caught by an error of unpacking; it is now an assertion.
- **Two are caught only through the reason reported, and not through anything wrong being written**: with no second look, and with the way not asked again, the tests fail on `already_finished` where `gone` is expected. The layers after the second look, `reply_draft`, the level's check and the log's own refusals, still stopped the write in every case tried.
- Against the test of two connections alone, two keys for one email and `key_reuse_mismatch` out of the codes that skip were caught; "no second look" and "the log's refusal does not roll back" were not caught there, and the rolled-back file catches both.
- **Not made**: the comparison of `tag_in_text` at the second look, since an email never changes.

How the hard cases are brought about. A payment that commits after the second look: a stand-in for `correspondence.rules.reply_draft` records a payment and then asks the real function, which refuses `figure_changed`. `blocked_off` after the second look: the same kind of stand-in sets the level to `off`. `executed`: a stand-in for the runner's `execute` carries the call out as a manager. `another_letter`: a stand-in for `reply_draft` hands the runner the letter of the day before, written out in the test. A stored `auto`: raw SQL, as the first piece's test writes it. Two runs that overlap: the second waits at the key `owner-reply-agent:<email id>` until the first commits; with the same reply it is handed the first one's proposal and draft, and with another it ends `skipped`, by `key_reuse_mismatch`. The runner never meets the table's unique key that way.

### The golden file's writer (criterion 20, as far as nothing is pinned)

60 breaks, each caught by `server/world/tests/test_reply_cases.py` for the reason meant: the table (a kind's count, the sets' order, the larger half, figures for a kind that has none); the associations (one of `dev`'s in a set of 120, five or one amended, not the fewest, cases not by association, ids as made); the asks (a pair twice, `fact` asking an amended fact, both `also`s, the no-rule clause, a clause that stands twice or not at all, the nothing ask, the payment's figure); the figures (every seventh, every fourth, the place of no payment, the payment's day, the charge's day, paid ahead while owing); the copies (the line after the signature, the line first, seven and five copies, `dev` taking the eight lines, one line for all, a twin twice, asks not the twin's, a copy on another day, a mark changed); the wordings (`dev`'s three shares, topics out of turn, the first form, a wording of six twice, any owner signing, a day past the span, a digit, a quotation mark, a tag); and the files and the module (the standards not pinned, the standards not read, the documents not by kind, a replaced section in force, both offsets, a set left short and not said, `choice` in the place of `randrange`, a set's name, the pin's two properties, `dev`'s share). Three assertions were added before the run, where a break thought through would have been caught by nothing: that `read_world_files` gives both documents files; `dev`'s share of a small world; and a test under seven stand-in streams, so that the guards against a pair asked twice, a twin copied twice and a wording taken twice hold whatever the pinned stream draws.

### The Agents page on the server (criterion 17, the server's part)

44 breaks, each caught at once: the seven counts' rules, four statements and two in the record, the card's name, the order of the cards, the outcome taken from the row in the place of the one rule (in the list and in the run), each step's value, the trail's two keys and the proposal's entries, the trigger's fields, the run's agent, the handlings read run by run, the email read whole, the kinds' order, the subject's order, drafts left out of the list, `replied` no outcome, and the drafts' table not asked whether it holds more, for which `test_the_pages_where_only_drafted_replies_are_left_are_still_reached` was added before the break was made.

### The builder's own, where a part did not get to them

Six, in a copy under `var/builder-breaks/`, each caught at once (`var/builder-breaks/breaks-1.log`): the email, the agent, the association and the unit each taken out of the references of `log_owner_reply_draft`, by `server/correspondence/tests/test_log_draft.py::test_a_row_of_another_company_is_not_found`; a thirteenth part's place taken by the payload, by `::test_the_payload_is_held_to_its_rules`; and the log's thing named by the draft's first open point or its reason, by `::test_the_logs_entry_names_the_email_and_nothing_a_draft_says`.

## Proposed text

### For the spec's "Settled at the merge": what the two hand-backs found

1. "**The forty cases of `dev` were read twice before anything was pinned**, once by the founder's session, which held every ask to the documents' block as sent, and once by a reader who was given the forty emails under shuffled names with the eight documents' blocks and no answers, and who named for every email the section or the figure the key names, and nothing to answer where the key has no part. The 27 wording files were read against the documents. Every wording stands as it was written: the complaints and the reports that end in a question, since what is right for the two kinds is the fixed text's rule, and the topics, pest control inside a home among them, since no section speaks of the inside of a home but for its plumbing and its heating and cooling."
2. "**One change came of the reading, before the pin**: a sheet states an amount paid ahead only where nothing is owed and a payment was received; where the latest payment is `none`, the amount paid ahead is `$0.00`. A case of `dev` had stated $146.35 paid ahead and no payment, which no sheet of the product could say. It was made with no draw more and none fewer, so six of the 400 cases moved, each by that one value: one of `dev` (`dev-033`), one of `test`, two of `holdout-a` and two of `holdout-b`. A test holds every sheet of the file to it: none states an amount paid ahead with no payment, none states both an amount owed and an amount paid ahead, and a payment and its day are both `none` or neither. The founder's session compared `dev` as it was written out again with its copies, and the file was pinned after that at `3ba9640fd5c257a9fa14d513d26a10368eef62190970edfe0ed13e11dff2d292`, with a digest of its lines of draws and the digest of the fixed text's first version."
3. "**The spec's sentence on `dev`'s forms was wrong.** "So `dev`, which takes the first three, holds one of each form" cannot hold of cases: the table of the kinds gives `dev` one report and one complaint. `dev` stands as built, a report that ends in a question and a complaint that ends in a request, and each measured set holds all three forms of each kind."
4. "**The table's row on a call that was not taken was wrong for `blocked_off`.** In "What becomes of a reply" it should read "anything but `proposed`, `executed` or `blocked_off`": a level set to `off` in the moment after the second look throws the reply away and writes nothing, as "The runner" and criterion 9 have it, and the email is drafted by a later run."
5. "**Three existing tests of the runs' list were brought to the fifth kind with a drafted reply in each test's own world**, as the second inspection piece's were for the fourth: `server/agents/tests/test_runs_api.py`, its first test, and two tests of `test_runs_kinds.py`. The assertions on `RUN_KINDS` stand as written."
6. "**The test that held the second golden file's offset to be the greatest holds the later offsets to an exact list**, as `test_owner_mail.py` has since the piece before: `server/world/tests/test_inspection_cases_2.py::test_the_new_parameter_is_the_specified_one`."
7. "**Seen in the reading and left as they are**: in `assoc-038` the declaration gives the roofs to the owner while the reserve study states a remaining life and a replacement cost for roofing, both the world's pinned documents, and the key's section is the one that answers; a case on a payment asks about a check mailed "recently" where the latest payment on the sheet can be up to 45 days old, which is something to watch in the live runs of `dev`; a drawn sheet is not worked out from books, so the latest charge is due on the first of the email's month also where an association bills by the quarter; and one signer can stand in a case with figures and in one without."
8. "**Known limit, added**: the world draws first and last names apart, so a made-up person can carry a well-known person's name, as the signer of `dev-003` does. The person is the world's, the world is pinned, and this piece adds no name; a later piece of the world may pass such a pair over."
9. "**The readings of "What code checks" that the spec's words leave open stand as built** (decision log `0077`, items 11 to 20): `source:` is refused as a text in any letter case, anywhere in an answer; each stretch of an answer between two quotations is read by itself; the word "section" stands by itself; a figure's text is matched letter for letter; a source's names are held with the white space at their ends removed; and the reply's class asks for a `point` as a text, while the check holds a part whose point is none or empty all the same."

## How the build is made

The builder wrote, in its own session: the table's model and constants, the correspondence app's second migration and the accounts app's fifth, the one name in `CONTROL_COMMANDS` and the one in `RUNNER_AGENT_NAMES`, `log_owner_reply_draft`, the status's two states with `OWNER_EMAILS_TO_ANSWER`, `server/correspondence/drafting.py`, the list's and the email's readings with `draft` and `agent_drafts`, Work's kind and `page_of`, the log's rule and the command's two phrases; the edit to the test of the greatest offset; the script that writes the forty cases out; this file and the decision log. It ran `make types` and makes every commit.

Parts, each an agent of the builder's that began as a copy of the builder's own session, with everything the builder had read and the job's rules, a copy of the test database of its own where it needed one, and no right to commit:

- **The checks, the request and the models**: `server/agents/owner_reply_model.py`, `build_request` and `check_reply` of `server/agents/owner_reply.py`, the agent's three paths, the setting, and their tests. It read `questionnaire_model.py`, `inspection_model.py`, `model.py` and `prices.py` whole, `questionnaire.py` to line 600 and `inspection.py` to line 380, and the two specs' sections on what is given and returned, on calling the model with the stand-in and on the spend guard; of `spend.py` the outline, and `test_lender_model.py` but for lines 117 to 268.
- **The golden file's writer and the wordings**: `server/world/reply_cases.py`, its command, the 27 wording files, the offset and their tests. It read `owner_mail.py` with its 18 wording files, the 71 templates of the documents, `documents.py`, `papers.py`, the documents' list order, the two commands of the patterns and the two specs' sections on the golden file whole; of `inspection_cases.py` lines 1 to 1110 and 1590 to 1684, of `upkeep.py` the standards' part, and of `questions.py` `replaced_sections`.
- **The Agents page on the server**: the fifth kind of run and the sixth record in `server/agents/api.py`, and their tests. It read the file from `RUN_KINDS` to its end, the two specs' parts on the Agents page and on each agent's record, and the five test files of the runs and the records whole.

## Deviations from the job's rules

Each one, however small. More are added as the build goes.

- **The reading list.** The builder read `CLAUDE.md`, the job's brief, this spec and `docs/specs/m4-2-1-owner-emails.md` whole, the spec once and its sections again as each part was built. Of the four specs of the patterns it read "Settled at the merge" where there is one, and no more; of `docs/progress/m4-7-3-three-more-kinds.md` the head, the migration's proof and everything from part two to the end, for its form; of `docs/progress/m4-2-1-owner-emails.md` nothing but the one line on the copies of the test database. The parts that built the fixed text, the stand-in, the checks, the golden file, the grading and the bar read the patterns' sections on those things, in the spec and in the code, and each says in its report what it read whole and what it did not ("How the build is made").
- **The order of the commits.** The job's order has the checks and the runner second, the models third and the golden file's writer fourth. As committed: the table (`63d9680`); the models, the fixed text and the stand-in (`c28109e`), before the checks, which import the reply's classes from that module; the golden file's writer and the wordings (`152133e`); and then the first hand-back. The checks and the runner stand in one file, `server/agents/owner_reply.py`, and are committed after the hand-back, when the part that built the runner had handed back and its tests were run again, so that the reading of the wordings did not wait for it. Three commits lean on a later one: the first one's tests of the names and of the files that name an owner's email import the runner's module; the second one's test builds its requests with `build_request`; and the third one's Makefile holds the eval's target ahead of the eval.
- **The builder printed three cases of `test`**, the golden file's first three lines, once, to see the form of a line. Nothing was tuned on them, and no other line of a measured set was read by the builder.
- **The builder waited with `sleep`** inside shell commands while parts ran.
- **The parts' slips**, as each reported them: copies for breaks made with `cp -R` and removed with `rm -rf`; breaks applied to a copy by a script of the part's own, run in the `tools` container; `ruff format` run once on a part's own new files, which is a rewrite by a tool; `sleep` while waiting; `shasum`, `cmp`, `wc`, `grep`, `awk` and `sed` on the host or in a copy; one `docker compose run` that printed the world's section headings and the six figures' texts, to write the fixed text around them; and the file tools turned `\u` escapes into characters in two test files, which hold them written out where that happened.

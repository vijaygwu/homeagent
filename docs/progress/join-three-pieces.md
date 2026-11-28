# The join of three pieces, progress

Branch: `join-three-pieces`, cut from `main` at `e62d4a3`. Worktree `homeagent-join`, with its own two Compose projects, `homeagent-join` and `homeagent-join-prod`. Worked on in one run by one agent, on 2026-11-28. No other checkout was read or run in, no website was opened, and nothing calls a model.

Three pieces that were built and gated apart are joined here, in this order:

1. `m4-6-lender-questionnaire` (`docs/specs/m4-6-lender-questionnaire.md`, `docs/progress/m4-agent-6.md`), at `2366448`.
2. `m3-3-vendor-page` (`docs/specs/m3-3-vendor-page.md`, `docs/progress/m3-3-vendor-page.md`), at `de9ed30`.
3. `m2-2-work-in-view` (`docs/specs/m2-2-work-in-view.md`, `docs/progress/m2-2-work.md`), at `f8bba76`.

The join adds no feature, no word on a page and no dependency, and changes no migration, command, fixed text, eval record, pinned hash or script. It adds one declaration to the style sheet that no piece had, by the founder's session's decision.

**The join stopped once, and went on after the founder's session decided.** With the three merges and the four commits after them made, everything `make check` runs passed on the joined branch but one check of `web/e2e/zz-small-window.spec.ts`: at 390 by 844, when the last of the eight links was brought into view in the bar's row, 0.375 of a pixel of it stayed cut off. Making it pass meant changing the three screens' rule for the bar or the way their test brings a link into view, and the brief keeps both as they are, so the join stopped there and reported, as the brief says. The founder's session chose the one declaration, which is `9131147`, and had the join finished. See "The one thing the join added that no piece had".

**The join is done.** Both gates were run from a clean state on `3e8c902`, with a clean working tree: `make check` exit 0 in 2,005 seconds, with 1,942 pytest tests, 333 Vitest tests, 27 Playwright tests and twenty-two photographs, and `make check-prod` exit 0 in 181 seconds. The two commits after `3e8c902` change this file alone: they add the record of the gates. See "The two gates".

## What the joined product holds

- **The side navigation has eight links**, in this order: Today (`/today`), Work (`/work`), Associations, Vendors (`/vendors`), Invoice inbox, Lender questionnaires (`/questionnaires`), Agents (`/agents`), Audit log. Each has the icon its piece drew and is marked by its piece's rule: on its own address and on every address under it.
- **Below 900px the eight links scroll sideways in the bar's own row.** That is the three screens' rule for the bar, and the only one left. The other two pieces were built when four links stood in two rows.
- **A link that is brought into view in that row stops inside the row's 4px of room.** This is the join's own: one declaration, `scroll-padding-inline: 4px`, which no piece had.
- **`make check` photographs twenty-two screens**, `01` to `22` in number order.
- **A bill's state has one rule in one place**, `server/ledger/status.py`. The bills endpoint, the vendors' endpoints and the work items read it there.
- **The server answers 84 paths**: the 80 this branch held with the first two pieces, and the four of the work in view.

## The merges

Three merge commits, each made with `git merge --no-ff`. A merge commit holds the resolution of its conflicts and nothing else.

### 1. `5fe4456`, the lender questionnaire piece

No conflict: the piece holds `main`'s tip already. It is taken whole.

### 2. `ee53118`, the vendor page piece

Six files in conflict, each resolved by taking both sides. At this commit the navigation holds five links.

| File | Resolution |
|---|---|
| `web/src/shell/Shell.tsx` | Both icons imported. The comment above `PLACES` keeps both pieces' sentences. The list merged by itself. |
| `web/src/shell/Shell.test.tsx` | Both constants for an id, and both pieces' rows of `ROUTES`, the lender's first. The counts in the comments, and the count of drawings, for five links. |
| `web/src/App.tsx` | The two routes of each piece, the lender's first. |
| `web/e2e/zz-small-window.spec.ts` | The list of links in order, and the counts in its two comments. |
| `web/e2e/zz-look.spec.ts` | `NAMES` holds `19` and `20`, then `21` and `22`. Git had run the two photographing tests into one: each stands whole, the lender's first. The last test keeps the lender piece's name and comment, which hold no count. |
| `web/src/styles.css` | The two lists of cards, on a screen and on paper, hold both pieces' selectors. The two comments that count the links. |

### 3. `2ceda7a`, the three screens of the work in view

Twelve files in conflict.

| File | Resolution |
|---|---|
| `web/src/shell/Shell.tsx` | The eight places in order. The icons imported in the linter's order. The comment says eight and keeps each piece's sentence. |
| `web/src/shell/marks.tsx` | The lender's icon and the agents' icon stood in the same place: both are kept, the lender's first. The head comment says eight. |
| `web/src/shell/Shell.test.tsx` | `MAIN_LINKS` holds the eight. Nine drawings. The comments say eight. `ROUTES` keeps its sixteen rows: this piece added none. |
| `web/e2e/zz-navigation.spec.ts` | `PLACES` holds the eight. The comment is this piece's, with eight. |
| `web/e2e/zz-small-window.spec.ts` | The list holds the eight. This piece's way is kept: a link is brought into view in the bar's row before it is held to be wholly in the window. The comments are this piece's, with eight. |
| `web/e2e/zz-look.spec.ts` | `NAMES` holds the twenty-two in number order. The three photographing tests stand whole, in the order of their numbers: the work in view, the lender questionnaires, the vendors. The last test is as the second merge left it. The head comment is this piece's, with twenty-two. |
| `web/src/App.tsx` | The imports of the three pieces in the linter's order. The routes merged by themselves. |
| `web/src/styles.css` | The lender's section and this piece's section were written in the same place: both stand whole, the lender's first. This piece's rule for the bar below 900px merged by itself and is the one kept; its two comments are kept, with eight for six. |
| `server/agents/api.py` | The lender's endpoints and this piece's endpoints for runs were added in the same place: both stand whole, the lender's first, with both sides' imports. `RUN_KINDS` is as this piece built it. |
| `server/ledger/api.py` | This piece's side: the module reads `bill_status` and `BILL_STATUS_SQL` from `server/ledger/status.py`, and the copy the vendor piece put here is gone. The file is this piece's, byte for byte. |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Not merged by hand. This branch's copies were kept as they were; `make types` wrote both in `4a5e566`. |

`server/homeagent/api.py` and `server/homeagent/settings.py`, which were expected to conflict, merged by themselves: each holds every piece's lines.

**At `2ceda7a` the server does not start**, since `server/ledger/vendors_api.py` still imports two names from `server/ledger/api.py` that the merge removed. The next commit joins it. That file was not in conflict, so its change is not in the merge.

## The commits after the merges

Each joins one thing that was not in conflict.

1. `643be61`, **the bill's state.** `server/ledger/vendors_api.py` imports `BILL_STATUS_SQL` and `bill_status` from `server/ledger/status.py`, where it imported `_BILL_STATUS_SQL` and `bill_status` from `server/ledger/api.py`. The docstring of `server/ledger/status.py` names the vendors' endpoints among its readers. See "A bill's state" below.
2. `0212df7`, **the work's test fixture.** `server/work/tests/conftest.py` hands in the lender agent's three paths. See "Where two pieces disagreed", item 3.
3. `4a5e566`, **the generated files.** What `make types` wrote: 84 paths and 333 schemas. Compared key by key with each side's committed copy, by a script run in the `web` service: no path and no schema either side had is missing or changed, and the file holds none that neither side had.
4. `9efb949`, **the links in the three screens' own tests.** Eight for six, in four files. See the list below.
5. `9131147`, **the row's room when a link is brought into view.** One declaration in `web/src/styles.css`. It joins nothing two pieces had: it is the one thing the join added, after it had stopped and the founder's session had decided. See "The one thing the join added that no piece had".

`6f71435` and `93a8550`, between the fourth and the fifth, change this file alone: they recorded the join as it stood when it stopped.

### A bill's state

The two functions mean the same thing for every row. Each takes two truths, whether the bill has an approval and whether it has a payment, so there are four cases, and both answer `paid` with a payment whatever else there is, `approved` with an approval and no payment, and `open` with neither. The three fragments for a statement are the same three texts. The vendor module's statements name the approval `a` and the payment `p`, as the fragments need.

The one difference is the type the function is said to return: `str` in `server/ledger/status.py`, the three words in the vendor piece's copy. mypy passes with the first.

Both pieces' tests are unchanged. The three screens' test of agreement, `server/work/tests/test_one_rule.py`, replaces `bill_status` and `BILL_STATUS_SQL` in `server/ledger/api.py`, where that module still reads them by those names. The vendor piece's VP-3 holds its endpoint to the state the bills endpoint gives the same bill.

## Edits to tests

Every edit to a test beyond taking one side of a conflict whole, with the line in the file as it is now. Each joins a list or a count of the links or of the photographs, but for the last, which is a fixture. No assertion was removed or made weaker, no test was skipped or deleted, and no timeout, threshold or suppression was touched.

`web/src/shell/Shell.test.tsx`:

1. Lines 14 and 15: both constants are kept, `QUESTIONNAIRE_ID` and `VENDOR_ID`. Each piece added one in the same place.
2. Line 18: the comment says "eight links". It said four in two pieces and six in the third.
3. Lines 19 to 28: `MAIN_LINKS` holds the eight in order.
4. Line 41: the comment says "sixteen routes". It said fourteen in two pieces, each of which added two rows.
5. Lines 69 to 78: `ROUTES` holds the lender's two rows and then the vendor's two.
6. Line 123: the test's `protects` line says "its eight links".
7. Line 184: the drawings in the header are 9, the mark and eight icons. The pieces had 5, 5 and 7.

`web/e2e/zz-navigation.spec.ts`:

8. Lines 27 and 28: the three screens' comment, with "eight links".
9. Lines 29 to 38: `PLACES` holds the eight in order.

`web/e2e/zz-small-window.spec.ts`:

10. Line 28: the three screens' `fails_when` line, with "one of the eight links cannot be brought into view in the bar's own row".
11. Lines 45 to 47: the three screens' comment, with eight.
12. Lines 53 to 62: the list holds the eight in order. Line 65, which brings a link into view first, is the three screens' and is kept.

`web/e2e/zz-look.spec.ts`:

13. Lines 12 to 14: the three screens' head comment, which names both specs, with "twenty-two screens".
14. Lines 22 and 23: the comment above `NAMES` holds no count: "The photographs, in the order they are taken, which is the order of their numbers."
15. Lines 24 to 47: `NAMES` holds the twenty-two in number order.
16. Lines 185 to 298: the three pieces' photographing tests, each whole and unchanged, in the order of their numbers. Git had run them into one another.
17. Lines 300 and 303: the last test's `protects` line and name are the lender piece's, "every photograph of the list". The other two pieces had "sixteen" and "eighteen" there.

The three screens' own tests, which were not in conflict:

18. `web/src/pages/Today.test.tsx`, lines 377 and 379: two comments say eight.
19. `web/src/pages/Today.test.tsx`, lines 395 and 397: the list of the links' words gains "Vendors" and "Lender questionnaires", in their places.
20. `web/src/pages/Work.test.tsx`, line 595: a comment says eight. Line 611: the count of the links is 8.
21. `web/src/pages/AgentRuns.test.tsx`, line 553: a comment says eight. Line 576: the count of the links is 8.
22. `web/e2e/zz-work.spec.ts`, lines 274, 275 and 297: three comments say eight. Line 277: the test's name says "the eight links scroll in their own row". Line 299: the count of the links in the bar is 8.

A fixture:

23. `server/work/tests/conftest.py`, lines 25 to 28: the fixture hands in the lender agent's three paths, under the test's own folder, with one comment line. No assertion changes.

**Looked at and not changed.** `web/src/pages/Questionnaires.test.tsx`, `web/src/pages/Vendors.test.tsx` and `web/src/pages/Vendor.test.tsx` hold neither the list of the links nor a count of it: each reads which link is marked, and passes as it is. `web/e2e/zz-vendors.spec.ts` at 390 by 844 holds the document to the window's width and reads nothing of the rows of the bar. The lender piece has no test at 390 by 844: it looked at photographs. So no check of either piece rested on the two rows.

**The numbers that count what waits.** No expectation changed. The lender piece's script leaves one proposal that waits, the draft of the questionnaire of `assoc-001`. The lender piece's own browser file, `lender-questionnaire.spec.ts`, runs before every file named `zz-…`: it finalizes that questionnaire with a change and rejects the draft's proposal, posting `finalize_lender_questionnaire` and then `reject_proposal`, and the third questionnaire it takes in has no draft. So when `zz-work.spec.ts` reads the board no proposal waits, and Taylor's square says "25 waiting", one bill to approve and 24 to pay, with two items that belong to no association, as the three screens' spec has it. The server's tests of the work run on the fixture, whose three lender commands finalize a questionnaire directly and leave no proposal. Both were run on the joined branch and pass as written: see "What was run before the join stopped" and "The two gates".

Where the draft's proposal does wait, it is a work item. That is between the fifth script and the lender's browser file, and in the demo, which no test of the work reads. `finalize_lender_questionnaire` gives the proposal the questionnaire's association, and `server/work/items.py` sends a proposal that is no invoice coding's to the audit log. So in the demo the square of `assoc-001` will count 27 where `docs/progress/m2-2-work.md` counted 26, and the work page will list the draft under "Proposals to decide" with a link to the audit log, not to the questionnaire. This is read from the code and was not run. See "For the founder to decide".

## Where two pieces disagreed

1. **How the links stand below 900px.** The lender piece and the vendor piece left the bar's rule as it was, with the links wrapping into rows. The three screens have them scroll sideways in one row. The brief keeps the three screens' rule, and it merged by itself. The comments that said the links stand in two rows are gone.
2. **Where a bill's state is worked out.** Told above. The brief keeps `server/ledger/status.py`.
3. **`AgentFiles`.** The lender piece gave it three paths more, with no default. The three screens' tests build one in a fixture of their own, written before that. The fixture was joined, in the words of the lender piece's own fixture. The other way, a default for the three paths, would change the lender piece's code, and with it what happens when a path is not handed in.
4. **The name of the last photographing test.** The lender piece named it without a count. The other two counted. The brief keeps the name with no count.
5. **`ROUTES` of `Shell.test.tsx`.** The lender piece and the vendor piece each added their two routes. The three screens added none of their four, and hold them in their pages' own tests (`docs/progress/m2-2-work.md`, "For the founder to decide", item 8). Every row any piece added is kept, and no row was added. So the comment above the list, which says it holds every route of `App.tsx` that draws a page, is not true of `/today`, `/work`, `/agents` and a run, as it was not on the three screens' branch.
6. **The same id twice.** `QUESTIONNAIRE_ID` and `VENDOR_ID` of `Shell.test.tsx` hold the same made-up id. Each is used in one address of its own, so nothing rests on their being different, and both are as their pieces wrote them.
7. **Two sections in one place.** In `web/src/styles.css` and in `server/agents/api.py` two pieces each added a section after the same line. The lender's stands first in both, since it was merged first. No selector has a rule from two pieces: the list of selectors that are written more than once is the same in the joined sheet as in this branch before the third merge.

## Text proposed for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. This is one text that joins what the three progress files propose, written against the file as it is on `main` at `e62d4a3`, in the order of the file. Where the pieces' proposals differ, the join is named.

**1. Under "Stack", the first line's end**, "and the `anthropic` SDK 2 for the one product agent", becomes:

> and the `anthropic` SDK 2 for the two product agents

**2. The paragraph that begins "The current specs are".** Its first five sentences become:

> The current specs are `docs/specs/m1-ledger.md`, with nine child specs beside it, and `docs/specs/m4-1-invoice-agent.md`, the first product agent. The second is `docs/specs/m4-6-lender-questionnaire.md`, which drafts answers to a lender's questionnaire for a person to finalize. Its measurement failed on 2026-11-28 (`docs/evals/lender-agent.md`), and it is merged as a drafting aid. The first piece of M3, the owner portal, is `docs/specs/m3-1-owner-portal.md`. Its second piece, the board packet, is `docs/specs/m3-2-board-packet.md`. Its third piece, the vendors and a vendor's page for staff, is `docs/specs/m3-3-vendor-page.md`. The first piece of M2, governing documents, is `docs/specs/m2-1-governing-documents.md`. Its second piece, the work in view, is `docs/specs/m2-2-work-in-view.md`.

and its sentence about the key becomes:

> `ANTHROPIC_API_KEY` stays empty in `.env` unless the eval of one of the two agents is to be run; nothing else needs it, and with it empty nothing can call a model.

**3. The row of `make check`.**

- "then `scripts/check_documents.sh`, then the Playwright tests" becomes "then `scripts/check_documents.sh`, then `scripts/check_lender_questionnaire.sh`, then the Playwright tests".
- After the sentence that starts "The fourth writes the governing documents", one more:

  > The fifth writes the lender questionnaire agent's golden set beside the world, which fails unless the file is the pinned one, takes in two questionnaires dated 2025-03-10, for the first home of `assoc-001` and of `assoc-002`, and drafts the first with a stand-in for the model: it becomes a draft as of February 2025 that waits for a person, and the second stays new.

- After "And they open and search the documents of two associations as a manager.", one more:

  > As a manager they also read that draft, change one answer, finalize it, check that the sheet prints without the list, the form, the links and the button, and take in a third questionnaire.

- The sentence that begins "Last, four files named" becomes the one below. It joins the vendor piece's sentence and the three screens', each of which said five files, six links or none, and sixteen or eighteen photographs:

  > Last, six files named `zz-…`, which issue no command: as the admin they follow the eight links of the side navigation and the tabs of that association, read a packet under print media, open three screens at 390 by 844, photograph twenty-two screens into `var/look/`, which git ignores, find a vendor in the list of the vendors, hold its page to figures worked out from the world's files, and open the list and that page at 390 by 844 and under print media, and read the board of every association, the work of that association and the three runs of the invoice agent, on a wide window and at 390 by 844.

- The last sentence gains its end: "…and three board packets for February 2025 of `assoc-001`, versions 1 to 3, the first two with a note, and three lender questionnaires, one finalized and two new."

**4. The row of `make check-prod`.** "that March 2025 of `assoc-001` is open, and that exactly one proposal waits" becomes:

> that March 2025 of `assoc-001` is open, that exactly two proposals wait, the invoice's and the draft of a lender questionnaire, and that the company holds the two lender questionnaires of the demo's last step and no answer sheet: the one of `assoc-001` with one draft, by the stand-in, as of February 2025, and the one of `assoc-002` with none

The numbers of that row, 28 audit entries and then none, stay.

**5. The row of `make eval-invoice-agent`.** "(30 dollars unless set)" becomes "(60 dollars unless set)", and "No other target calls a model." becomes "Only this target and `make eval-lender-agent` call a model."

**6. Two rows after it:**

> | `make prepare-lender-eval JOBS=4` | Prepares the books for the lender questionnaire agent's eval. It is not part of `make check`. Runs `scripts/prepare_lender_eval.sh`, which discards the development database, generates and loads the world for seed 1 at full scale, writes and records every association's documents, takes every association through June 2025 with `manage.py prepare_lender_eval`, `JOBS` shards side by side (its events replayed through 2025-06-30, the budget for 2025 adopted, and each month from January to June reconciled and closed), and writes the golden set beside the world, which fails unless the file is the pinned one. It checks only that each command ended executed: `make check-years` is what proves the months. The stack is left running with January to June 2025 of every association closed. It calls no model and needs no API key. |
> | `make eval-lender-agent SET=dev MAX_USD=4` | Runs `make build`, then runs the lender questionnaire agent on one set of its golden file (`dev`, `test`, `holdout-a` or `holdout-b`) against the books `make prepare-lender-eval` left, with the model `HA_LENDER_AGENT_MODEL` names, and prints the score. It calls the model and spends money: it needs `ANTHROPIC_API_KEY` in `.env` and a spend limit on the key's workspace at the provider, it refuses to start unless one call of the largest size, 3.24 dollars, fits under `MAX_USD` and under what is left of nine tenths of `HA_MODEL_SPEND_LIMIT_USD` (60 dollars unless set), and a set of 50 is run only with a model and a fixed text that have completed a live `dev` run in this checkout. A run on a set of 50 marks that set spent in `docs/evals/lender-agent-runs.jsonl`, for good: `test` is spent. |

**7. The paragraph under the table.**

- "The invoice agent's spend is kept in `var/model-spend.jsonl`" becomes "The two agents' spend is kept in one ledger, `var/model-spend.jsonl`", and after the sentence about the invoice agent's two tracked files, one more:

  > `docs/evals/lender-agent-runs.jsonl` and `docs/evals/lender-agent.md` are the lender questionnaire agent's, written only by `manage.py eval_lender_agent`, `show_lender_eval_failures` and `draft_lender_questionnaires`.

- After "`manage.py load_demo --steps 12` loads what the demo held before it gained its closed year and its packet, and no more", before "; without `--steps` every step runs":

  > , and `--steps 52` what it held before it gained its lender questionnaires

- At the paragraph's end, one more:

  > `manage.py seed_lender_questionnaires --dir D` takes in the demo's two lender questionnaires and drafts the first with a stand-in for the model; run again it executes nothing, whatever a person has done with the two. It is the demo's last step, and `make check` runs it on the development database in `scripts/check_lender_questionnaire.sh`.

**8. Two new sections after "Packet rules".** The lender piece and the vendor piece each proposed one in that place; they stand in the order of the merges. Rule 2 of the second is reworded for the join: the vendor piece wrote it when the rule stood in `server/ledger/api.py`, under the name `_BILL_STATUS_SQL`.

> ## Questionnaire rules
>
> 1. A lender's questions are stored as they came, for one home, and are never changed or deleted. So are the record of a draft and an answer sheet.
> 2. An agent drafts and a person finalizes. `finalize_lender_questionnaire` is never carried out for an agent, whatever level is set, and a questionnaire is finalized once, for a closed month.
> 3. Code gives an answer its label from what it cites; a reply sets none. An answer that cites what was not sent, cites a replaced section, or has a value with no source is set aside alone, and a person answers that question.
> 4. Which section an amendment has replaced is asked of the documents piece and never worked out a second time. A replaced section and a figure whose value has changed since the draft are refused as sources when a questionnaire is finalized.
> 5. The figures an agent is given are the data sheet's and no others, and no person's name is on it. An answer sheet keeps the text and the value of each figure it was finalized with.
> 6. A question, a lender's name and a section's text are data. Nothing in a question reaches a command except through the checked fields of an answer, and outside the stand-in no code reads a question's text for anything but to store it, send it and show it. A question, an answer, a value and a reason are shown as text and never set as HTML.
> 7. The fixed text is tuned on the `dev` set only and names nothing of the world. A set of 50 is spent by its first run or by anyone reading its failures, and a golden question is never changed to make a run pass.
>
> ## Vendor page rules
>
> 1. The endpoints of `server/ledger/vendors_api.py` read and write nothing. They read no `created_at`, no audit entry and no date of today: every figure is worked out from the stored days and amounts, so a replayed world reads the same on any day.
> 2. A bill's state has one rule, in `server/ledger/status.py`: the fragments of `BILL_STATUS_SQL` for a statement and `bill_status` for a row. Whoever reads bills anew uses both, and a test holds the new reader to the state the bills endpoint gives the same bill.
> 3. Days to pay are worked out from sums, `days_to_pay(sum of the days, number of paid bills)`, a half going up, for an association and for a vendor alike. A vendor's figure is never an average of its associations' figures.
> 4. A vendor's totals are sums of the rows of the one statement that gives its table by association, so the two are one reading.
> 5. The browser test of a vendor's page opens a vendor whose bills no earlier browser file changes: `web/e2e/zz-vendor-choice.ts` chooses it and names the two that are changed today. Whoever adds a browser file that changes another vendor's bills names that vendor there.

**9. Hosting rule 4** becomes:

> 4. The demo is what `DEMO_STEPS` of `server/world/demo.py` loads: the commands that leave data in the first four scripts of `make check`, then the fiscal year 2025 of a second association and one board packet, then the command that leaves data in the fifth script, two lender questionnaires. A piece that adds data to what `make check` leaves adds its commands there and its checks to `scripts/check_prod.sh`, at its merge. A step is added after those that exist, so that a copy that holds the demo gains it at its next release. A step ends well on a copy that holds it, and on one where a visitor has finalized, changed or rejected what it left; a test shows that.

The vendor piece and the three screens add no data and no step.

**10. Look rule 4** gains a sentence, the three screens':

> Below 900px the links of **Main** scroll sideways in the bar's own row.

No sentence is proposed for the join's own declaration. `web/e2e/zz-small-window.spec.ts` holds it: with eight links and without it, that file's first test fails.

**11. Look rule 7** gains a sentence, the vendor piece's:

> A card that does not scroll is named in the block for paper as well, and a test holds it there: the test of the style sheet reads the cards that scroll, and no others.

**12. A new section after "Look rules"**, the three screens':

> ## Work rules
>
> 1. A work item is worked out when it is read and is stored nowhere: it is there while its rows say so. The board, the queue and the two endpoints for runs read. None writes a row or an audit entry.
> 2. One rule, one place. A vendor bill's status and whether a reconciliation is current are in `server/ledger/status.py`, an email's status is in `server/agents/api.py`, and the label of an audit entry's actor is in `server/audit/api.py`. Whoever shows or counts one calls it there. `server/ledger/checks.py` works the first two out again, on purpose, and is left as it is.
> 3. A new kind of work is one more name in `KINDS` of `server/work/items.py`, with its words in `web/src/pages/Work.tsx` and a test that holds it to its rows. A new agent's runs are one more name in `RUN_KINDS` of `server/agents/api.py`.
> 4. An item, a target and a step carry names and values, and no sentence. The page words them, with the words the other pages have.
> 5. A run's steps say what the record shows was established. Nothing is made up about what a model did, and the page says so.
> 6. The board and the queue ask the database a number of times that does not grow with the associations. Whether a reconciliation is current is worked out for a reconciled statement of an open month, and for no other.
> 7. Every query of the work runs inside the company's fence and filters by nothing of its own to keep companies apart.

Nothing is proposed for "Design rules", "Ledger rules", "Portal rules", "Document rules" or "Packet rules". Look rule 8's "five pages" stays: none of the new pages is one of them. Vendor page rule 2 and work rule 2 both say where a bill's state stands; they agree, and one could point at the other.

## The one thing the join added that no piece had

One declaration, in `web/src/styles.css`, on the three screens' rule for the row of links in the block for windows under 900px, `.app-header.side nav` (`9131147`):

```
scroll-padding-inline: 4px;
```

No test is changed by it, no colour is named and no word is added. What follows tells why it was needed, where the join stopped, and what was decided.

**What failed.** `web/e2e/zz-small-window.spec.ts`, "at 390 by 844 the staff's sign-in and the associations fit the window", at line 66, for the last link, "Audit log":

```
Error: expect(locator).toBeInViewport() failed
Expected: in viewport
Received: viewport ratio 0.9958369731903076
```

The other 26 browser tests passed, among them `zz-work.spec.ts` at 390 by 844, which brings the same link into view straight from the start of the row.

**Why.** The test is the three screens': it takes the links in order, brings each into view with `scrollIntoViewIfNeeded` and holds it to be wholly in the window. A link that is partly in view is brought in by the nearest edge: the browser moves the row until the link's edge stands on the row's edge. Chromium moves a row by whole pixels. Measured with a scratch test, in the gate's own browser:

| | The row's place | The link's right edge | The row's right edge |
|---|---|---|---|
| After "Agents" is brought into view | 383 | | 378 |
| After "Audit log" is brought into view from there | 461, where 461.375 was needed | 378.375 | 378 |
| Brought into view straight from the start, or the row moved to its end | 465, its end | 374.375 | 378 |

So 0.375 of a pixel of a link 90 pixels wide was cut off, which is the ratio the test read. The three screens met the same thing with six links and gave the row 4px of room at its ends (`docs/progress/m2-2-work.md`, "What the photographs changed"). That room is used when the row is at its end. It is not used when a link is brought in by its nearest edge, and with eight links of these widths the last one is reached that way, a part of a pixel short. With six it was not.

**For a person.** Moving the row to its end by hand showed the last link whole, with 3.6 pixels beside it. What was cut was a part of one pixel, and only after a link was brought into view by a script or by the keyboard from where "Agents" left the row.

**Why the join stopped.** The brief keeps the three screens' rule and style sheet for the bar, keeps their test's way of bringing each link into view, and forbids weakening a test. Each way of making the check pass changes one of those. That is a decision the brief does not make, and a change to what a piece does. The join was committed as it stood (`6f71435`, `93a8550`) and reported with three choices: the declaration; another way for the test to bring the last link in; another list of links.

**What was tried before the report, and put back.** The declaration, in the working tree alone. With it a link is brought into view to the inside of the row's 4px of room, not to the row's edge. The five browser files that read the bar were then run, `zz-navigation`, `zz-small-window`, `zz-vendors`, `zz-work` and the scratch test that measures: `10 passed (9.9s)`, and the last link stood at 374.375, 3.6 pixels inside the row, however it was reached. The style sheet was then put back with `git checkout`.

**What was decided.** On 2026-11-28 the founder's session took the first choice: the declaration, in a commit of its own that says why, with no test changed, and then the finishing steps of the brief as they are. Before `9131147` was made, Biome, `tsc --noEmit` and all of Vitest were run with the line in place: no finding, and 333 passed in 27 files. The gates then ran on the joined branch with it: see "The two gates".

## What was run before the join stopped

Not the gates. Each part of `make check` was run by itself, in this worktree's own Compose project, on the code of `9efb949`, to find what the join breaks. The stack was built once with `make up`, not from a clean state and not with `--no-cache`. `ANTHROPIC_API_KEY` was exported empty in the shell for every command; `.env` was not changed.

| What | Result |
|---|---|
| `make up` | exit 0, in 22 seconds |
| ruff, ruff format, mypy, in `tools` | `All checks passed!`, `406 files already formatted`, `Success: no issues found in 406 source files` |
| `make types` | exit 0; what it wrote is committed as `4a5e566`, and no later commit changes the server |
| `scripts/test_db.sh`, then pytest, in `tools` | `1942 passed in 1860.30s (0:31:00)`: the 1,901 of the lender piece's gate, the vendor piece's 16 and the three screens' 25. No expectation was changed |
| Biome, `tsc --noEmit`, in `web` | `Checked 93 files`, no fix applied, no warning; no finding |
| Vitest, in `web` | 333 passed in 27 files: the lender branch's 280, the vendor piece's 24 and the three screens' 29. Before `9efb949` eight failed, each on the six links |
| `scripts/check_full_world.sh` | exit 0; all 12 checks hold, and the second load executed none of its 22,294 commands |
| `scripts/check_month_close.sh` | exit 0; all 55 and all 36 checks hold for February 2025 in the last pass |
| `scripts/check_invoice_inbox.sh` | exit 0; the file is the pinned one |
| `scripts/check_documents.sh` | exit 0; both files are the pinned ones; 268 commands executed, then 268 replayed |
| `scripts/check_lender_questionnaire.sh` | exit 0; the file is the pinned one; one questionnaire `drafted` with its proposal, the other `not drafted: it is left for a person` |
| The Playwright tests, in `e2e` | exit 1: `26 passed (33.5s)`, `1 failed`, the check told above. 27 tests in 16 files |
| The photographs | twenty-two in `var/look/`, `01` to `22`, each written by that run |

**`make check-prod`** was run once then, on `6f71435`, the commit that first holds this file, with a clean working tree, under `homeagent-join-prod`: exit 0, in 181 seconds. It was not the gate of a finished join: it was run for what it shows of the production image with the three pieces together.

- The three loads gained 25,115, 28 and 0 audit entries, each ending `load_demo: all 53 steps ran`.
- `verify_ledger` held all 55 checks and `verify_statements` all 36 for January and February 2025 of `assoc-001` and for December 2025 of `assoc-002`; `verify_year_end` held all 6 for 2025 of `assoc-002`; 268 documents and 3,083 sections were in the database as written; the packet made once more was a replay.
- The database held what the script asks: the one packet, March 2025 of `assoc-001` open, two proposals that wait, the two lender questionnaires, the one draft and no answer sheet.
- The probe's five lines each said `probe: ok`, and `web/e2e/smoke.spec.ts` signed in through Chromium against the production image's built screens: `1 passed (956ms)`.
- Afterwards no container and no volume of `homeagent-join-prod` was left, the development project's three containers were running, and the working tree was clean.

**Not run then:** `make down`, `git clean -Xdf -- server web`, `docker compose --profile tools build --no-cache` and `make check` as one command, from a clean state. A gate that was known to fail at one check, and that had to be run again after the founder decided, was not started on a machine where other gates were running.

## The two gates

Both were run once, from a clean state, on `3e8c902`, which holds the declaration and everything of this file but this section. The working tree was clean before the first step, after `make check` and after `make check-prod`. `ANTHROPIC_API_KEY` was exported empty in the shell for every command, and a command run in the `server` service after `make up` printed that the key was unset or empty there; `.env` was not changed or printed. The two commits after `3e8c902` change this file alone.

**`make check`, from a clean state**, in this worktree's own Compose project, `homeagent-join`, in this order and without `make reset`:

| Step | Result |
|---|---|
| `make down` | exit 0, in 4 seconds |
| `git clean -Xdf -- server web` | exit 0, in under a second |
| `docker compose --profile tools build --no-cache` | exit 0, in 31 seconds |
| `make up` | exit 0, in 18 seconds |
| `make check` | exit 0, in 2,005 seconds, which is 33 minutes 25 seconds |

What `make check` ran and counted:

- `make types` wrote `web/openapi.json` and `web/src/api/schema.d.ts`, and neither differed from its committed copy.
- ruff: `All checks passed!`, `406 files already formatted`. mypy: `Success: no issues found in 406 source files`.
- pytest: `1942 passed in 1731.17s (0:28:51)`: the 1,901 of the lender piece's gate, the vendor piece's 16 and the three screens' 25.
- Biome: `Checked 93 files in 84ms. No fixes applied.`, with no warning. `tsc --noEmit`: no finding. Vitest: 333 passed in 27 files.
- `scripts/check_full_world.sh`: 22,294 commands loaded in 52.74 seconds and replayed in 10.327 on the second load; all 12 checks hold after each.
- `scripts/check_month_close.sh`: all 55 and all 37 checks hold for January and for February 2025, and in the last pass, which executed none of its 1,507 commands, all 55 and all 36 for each.
- `scripts/check_invoice_inbox.sh`: the file is the pinned one.
- `scripts/check_documents.sh`: both files are the pinned ones; 268 documents and 3,083 sections are in the database as written, both times.
- `scripts/check_lender_questionnaire.sh`: the file is the pinned one; one questionnaire `drafted` with its proposal, the other `not drafted: it is left for a person`.
- Playwright: `27 passed (28.3s)`, in 16 files: the ten that run first, the lender's among them, and the six named `zz-…`. The check that had failed passes. No timing check failed, so none was run a second time.
- The run left twenty-two photographs in `var/look/`, `01` to `22`, each written at its end.

**`make check-prod`**, from the same commit and a clean working tree, under `homeagent-join-prod`: exit 0, in 181 seconds.

- The three loads gained 25,115, 28 and 0 audit entries, each ending `load_demo: all 53 steps ran`.
- `verify_ledger` held all 55 checks and `verify_statements` all 36 for January and February 2025 of `assoc-001` and for December 2025 of `assoc-002`; `verify_year_end` held all 6 for 2025 of `assoc-002`; 268 documents and 3,083 sections were in the database as written; the packet made once more was a replay.
- The database held what the script asks, line for line: the one packet, March 2025 of `assoc-001` open, two proposals that wait, the two lender questionnaires, the one draft and no answer sheet.
- The probe's lines each said `probe: ok`, and `web/e2e/smoke.spec.ts` signed in through Chromium against the production image's built screens: `1 passed (1.0s)`.
- Afterwards no container and no volume of `homeagent-join-prod` was left, the development project's three containers were running, and the working tree was clean.

**The row, measured once more** after the gates, with the scratch test, on the stack the gate left: after "Agents" is brought into view the row stands at its end, 465, and "Audit log" stands at 374.375, 3.6 pixels inside the row, whether it is brought in after "Agents", straight from the start, or with the row moved to its end by hand.

Then `make down`.

## The photographs, and the bar of eight links

`02-associations`, `15-today`, `19-questionnaires` and `21-vendors` of the gate's own run were looked at. A scratch test took nine photographs at 390 by 844, 899, 901 and 1440 wide, once before the join stopped and once more after the gates, and printed what it measured of the bar. Before the stop, four of the nine were looked at: the associations at 390 by 844 with the row at its start and at its end, and the lender questionnaires and the vendors at 390 by 844. The scratch photographs at 899, 901 and 1440 wide, of the board and of an open questionnaire were not looked at: what is said below of 899 and 901 wide is from the measurements, and of 1440 wide from the gate's four photographs. After the gates the two of the associations at 390 by 844 were looked at again, and the measurements were the same as before on every page. The declaration changes where a link stops when it is brought into view, and nothing a person sees with the row at its start or at its end. The scratch test issued no command and was removed from `web/e2e/`; its photographs are in `var/scratch/join/`, which git ignores, and are those of the second time.

**Wide, 1440 by 960.** The side navigation is a column 252 pixels wide down the left of the window: the mark and "homeagent", then the eight links one above the other, each with its icon before its words, then the email and Sign out at the foot. The icons are a leaf of a calendar, a ticked list, four tiles, a toolbox, a tray, a clipboard with a question mark, a spark and a sheet. The eight take the column from 72 to about 440 pixels of its 960, so there is room under them. In each photograph one link is filled, the page's own: Associations in `02`, Today in `15`, Lender questionnaires in `19`, Vendors in `21`. At 901 by 700 the column is the same, and the eight still fit.

**Narrow, 390 by 844.** The navigation is a bar across the top, 96 pixels tall and as wide as the window. Its first row holds the mark, "homeagent", the email and Sign out. Its second row holds the eight links side by side in one line, each with its icon, 831 pixels of them in a row 366 wide that scrolls sideways; the page under it does not: the document is 390 wide in a window of 390 on the associations, the board, the vendors, the lender questionnaires and an open questionnaire. Where the row starts, four links show whole, Today, Work, Associations and Vendors, and the fifth begins at the row's edge, where nothing of it is seen. With the row at its end, the tail of "Invoice inbox" shows, then Lender questionnaires, Agents and Audit log, whole.

Two things a person will meet on a telephone, both of the kept rule and not changed here:

- **Nothing shows that the row goes on.** It has no scrollbar, by the three screens' rule, and with these eight the fourth link ends six pixels before the row's edge and only the first two pixels of the fifth, which are empty, are inside it, so no link is seen cut in two.
- **The marked link can be out of sight.** A page that is loaded afresh has the row at its start. On the invoice inbox, the lender questionnaires, the agents and the audit log, the link that is marked is the fifth to the eighth, so the four links that show are all unmarked until the row is moved. `390-questionnaires.png` shows it for the lender questionnaires; the other three were not photographed, and a page reached by the row's own link was not tried.

**At 899 wide**, just under the line, the eight need 915 pixels and have 875: the last link, Audit log, is cut at the row's edge until the row is moved by 40 pixels.

## Deviations

- **One Python command was run on the host**, against the brief: `python3` with an empty script on its standard input, typed by mistake at the start of a command. It read no file and did nothing. Every other Python and Node command ran in a Compose service.
- **One line of `.env` was printed, and the number of its lines**: the line that names the Compose project, `homeagent-join`, which the brief states, to make sure every command would act on this project. The brief says to print no part of the file. Nothing else of it was read or printed.
- **The names of the services were printed** with `docker compose config --services`. No other output of that command was read or printed. The `e2e` service's lines of `docker-compose.yml` were read with the staff password's line masked.
- **One run of the server's tests was stopped.** It had been started with a flag that ends at the first failure, was stopped after a few seconds, and its container, this project's own, was stopped and removed by name. The suite was then run whole.
- **The development database and the test database were built outside a gate**, by the five check scripts and by `scripts/test_db.sh`, as told under "What was run".
- **Scratch files** are in `var/scratch/` of this worktree, which git ignores: logs, the script that compared the schemas, two scratch browser tests and their photographs, and the patch that was tried.
- **Two temporary files were written under `web/e2e/` and removed, never committed**: `zz-scratch-measure.spec.ts` and `zz-scratch-join.spec.ts`. Each signed in as the admin, which writes a session, and issued no command.
- **The style sheet was changed once in the working tree and put back**, for the trial told above, before the join stopped. The same line was committed after the founder's session decided.
- **The harness changed the agent's working directory to another checkout** between the report of the stop and the second part of the run, `homeagent-m2-2`, with a note to run every command there. Every command of the second part was run in this worktree, by its full path, as the brief says, but for two at the very end, against the brief: `git log -1` and `git status --short` were run on that checkout, to see that it was as it had been. They showed `f8bba76` and a clean tree. Nothing else was run or read there, and nothing was changed.
- **Commands run on the host.** git, docker, make and a shell, and `grep`, `sed`, `awk`, `diff`, `cut`, `sort`, `uniq`, `wc`, `head`, `tail`, `cat`, `ls`, `cp`, `rm`, `mkdir`, `date` and `timeout`, to read files and command output, to put the two sides of a conflict together, and to wait.
- **The trailer of the commits** is the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`, as the brief says. The harness the agent ran in suggested a trailer that names a model; the brief was followed.

## Not verified

- **The gates on the commit that records them.** Both gates ran on `3e8c902`. The two commits after it change this file alone and were not gated.
- **`make check-years`.** Not run. The join changes one module that reads, `server/ledger/vendors_api.py`, in what it imports.
- **The demo's board.** That the square of `assoc-001` counts 27 on a hosted copy, and that the draft's proposal is listed with a link to the audit log, is read from the code and was not run.
- **The hosted demo.** Nothing was pushed and the host was not touched.
- **Paper, and another browser than Chromium.** No page was looked at under print media beyond what the browser tests check.
- **The pages between 390 and 899 wide**, but for one photograph at 899.
- **The other eighteen photographs of the gate's run** were not looked at: `01`, `03` to `14`, `16` to `18`, `20` and `22`. Each shows the eight links only if its page draws the shell, which the browser tests hold.
- **The keyboard.** A link brought into view by the Tab key was not tried, before the declaration or after it. A browser brings a focused link in by its nearest edge as a script does, so with the declaration it should stop inside the row's room, with its outline whole; that is read from how the declaration works and was not seen.

## For the founder to decide

Item 1 is decided. Items 2 to 7 were reported with it; the founder's session has noted them, takes them up after the merge, and had them left as they are here. None was changed.

1. **How the last link comes wholly into view with eight links.** Decided on 2026-11-28 by the founder's session: the first of the three choices, the declaration `scroll-padding-inline: 4px` on the row, which is `9131147`. The other two were to change the test's way of bringing the last link in, which the brief keeps, and to change the list of links, which is no join.
2. **On a telephone nothing shows that the row of links goes on, and the marked link can be out of sight**, as told under "The photographs". Both come with eight links in a row that scrolls with no scrollbar. Whether the row should open at the marked link, or show that it goes on, is a change to the look.
3. **The lender's draft as work.** While it waits, the draft is a work item of the kind "Proposals to decide", and its link leads to the audit log, where it cannot be decided: it is decided on the questionnaire's page. In the demo it waits. The three screens' progress file names the same for any proposal that is no invoice coding's (its items 2 and 13). Sending it to `/questionnaires/<id>` is a change to `server/work/items.py` and to the target's six addresses, and belongs with the lender agent's runs in `RUN_KINDS`, which the brief leaves for a later piece.
4. **`ROUTES` of `Shell.test.tsx` does not hold the three screens' four routes**, and its comment says it holds every route. Four rows, if the founder would have them there (`docs/progress/m2-2-work.md`, item 8).
5. **Vendor page rule 2 and work rule 2** of the proposed text both say where a bill's state stands. One could be cut down to point at the other.
6. **The private name `_AFTER_CURSOR_SQL`** is still imported by the vendor module from `server/ledger/api.py`. The vendor piece left its renaming for the merge (`docs/progress/m3-3-vendor-page.md`, item 2); the brief does not ask for it, and it was not done.
7. **`docs/hosting/railway.md`** is behind in three places since the lender piece (`docs/progress/m4-agent-6.md`, item 9). Not this join's.
8. **The text for `CLAUDE.md`** above.

## Merged

- 2026-11-28: merged to `main` as `49e9a67`, by the founder's choice the same day. With it the vendors and a vendor's page for staff (`docs/specs/m3-3-vendor-page.md`) and the three screens of the work in view (`docs/specs/m2-2-work-in-view.md`) are on `main`; the lender questionnaire piece was there since `5fe4456`. Before the merge the founder's session ran its own gate on this branch at `711f412` from a clean state (1,942 server tests, 333 screen tests in 27 files, 27 browser tests, 22 photographs) and `make check-prod` (53 steps; 25,115, 28 and 0 audit entries). `main` differed from this branch in four files of text only, and the merge had no conflict. `CLAUDE.md` takes the rest of the text proposed above: the two specs, the six `zz-…` files and the twenty-two photographs, five vendor page rules, two sentences of the look rules and seven work rules.
- Left for later pieces, as they stand under "For the founder to decide": items 2 to 7. The side navigation has eight links, and on a telephone its row scrolls sideways with nothing to show that it goes on.

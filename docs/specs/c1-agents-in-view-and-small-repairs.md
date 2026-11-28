# Clean-up piece 1: the three agents in view, and small repairs

Six small repairs to what is on `main`. The Agents page shows the runs of all three agents. A draft that waits leads from a person's work to the page where it is decided. On a telephone the row of links opens at the marked link and shows that it goes on. Three smaller things are put right with them. The piece reads: it adds no table, no command and no migration.

Shared conventions: `docs/specs/m1-ledger.md`, `docs/specs/m0-foundations.md` and `docs/specs/m2-2-work-in-view.md`, which this piece extends in the places named here and nowhere else. Branch: `c1-agents-in-view-and-small-repairs`, cut from the commit of `main` that holds this spec, decision log `0047` and the board report agent (`docs/specs/m4-4-board-report-agent.md`). The work rules, the look rules, the questionnaire rules and the hosting rules of `CLAUDE.md` bind this piece. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

A sibling piece, `docs/specs/m4-6-2-lender-second-reply.md`, is built at the same time on its own branch. "Shared files this piece may change" says what this piece leaves alone for it.

## Context

On 2026-11-28 the founder chose what is built once the board report agent is merged: two pieces side by side, of which this is the second, "a round of small repairs to what is on `main`" (`docs/decision-logs/0047`). It holds what the three screens of the work in view left open and what two agents' merges left behind: items 2, 3, 4, 6 and 7 of "For the founder to decide" in `docs/progress/join-three-pieces.md`, and item 10 of the same list in `docs/progress/m2-2-work.md`, which now covers the board report agent as well.

What a person meets today. Three agents have worked in the demo, and the Agents page lists one. A draft of a lender's answers and a drafted board report each wait as a proposal, and the Work page sends a person to the audit log for them, where nothing can be decided. On a telephone the eight links stand in one row with no scrollbar, nothing shows that the row goes on, and on four of the eight places the marked link is out of sight.

## Current State

Read on `main` at `2f429c4`, and on the branch `m4-4-board-report-agent` at `c38326f` for what the board report agent adds; that branch holds `main`, and it is merged since. Line numbers are of `main` at `2f429c4` unless a line says "branch". The merge moved lines: `server/agents/api.py` down by nine from line 17 on, `server/agents/models.py` by five, `web/src/App.tsx` by six and `web/src/styles.css` by 134, and it added rows to `Shell.test.tsx` and `zz-look.spec.ts`. The builder finds each place by what it holds. Where the code differs, the code wins and the builder reports the difference.

- **One kind of run.** `RUN_KINDS = ("invoice_coding",)` (`server/agents/api.py:785`), with `RunKind`, `RunOutcome` and `RunTask` beside it (`:787-798`). `_run_id` writes a run's id as the kind with hyphens, a colon and the row's id (`:868`); `_row_of_run` reads one back and answers only that form (`:872`).
- **The list reads one table.** `list_agent_runs` (`server/agents/api.py:887-927`) pages `InvoiceCoding` with `page_newest_first`, newest first by `created_at` and then `id`, with a cursor that is the pair `[created_at, id]` (`server/audit/api.py:60`, `:36`). In `server/agents/api.py` again, `get_agent_run` (`:1030-1074`) reads a coding whatever the kind (`:1039-1043`), the steps are `_invoice_coding_steps` (`:946`), who decided a proposal is `_decision` (`:930`), and the trail is `_trail` (`:1004`): the entries whose key is `invoice-agent:log:<email id>` or `invoice-agent:<email id>` (`server/agents/invoice.py:484`, `:531`) or whose `proposal_id` is the coding's, labelled by `actor_labels` (`server/audit/api.py:128`).
- **The lender agent's record.** `QuestionnaireDraft` (`server/agents/models.py:222`, table `questionnaire_draft`), one for a questionnaire: `questionnaire`, `agent`, `as_of_period`, `outcome` (`proposed` or `needs_person`), `disposition`, `proposal` (set exactly when proposed), `reason` (set exactly when a person is needed), `unusable` (a list of `{question, rule}`), `model`, `prompt_version`. The proposal's payload holds one answer for each question, each with `question` and `label`; an answer that was set aside stands there as `not_found` with a fixed sentence (`server/agents/questionnaire.py:366-375`). `QuestionnaireAnswerSheet` (`models.py:277`) holds `finalized_by_type` and `finalized_by_id`. A questionnaire's status has one rule, `questionnaire_status` (`server/agents/api.py:440`): `finalized`, `new`, `drafted` or `needs_person`.
- **The lender runner's keys** (`server/agents/questionnaire.py`): the agent is "Lender questionnaire agent" (`:80`); the agent's call of `finalize_lender_questionnaire` has the key `lender-agent:<questionnaire id>` (`:791`), and the system's `log_questionnaire_draft` has `lender-agent:log:<questionnaire id>` (`:754`).
- **The board report agent's record** (branch). `BoardReportDraft` (`server/agents/models.py:343`, table `board_report_draft`), one for an association and a month: `association`, `period`, `outcome` (`drafted` or `needs_person`), `disposition` and `reason` (set for `needs_person`), `proposal` and `note` (set for `drafted`), `statements` (each with its `kind`, one of `cash`, `result`, `over_budget`, `owners`, `bills_waiting`), `figures_sha256`, `model`, `prompt_version`. **It has no `agent` column.** The runner finds its agent by name: `Agent.objects.filter(name=AGENT_NAME)`, with `AGENT_NAME = "Board report agent"` (`server/agents/report.py:75`, `:229`), and an agent's name is unique in a company (`server/actions/models.py`, `agent_company_name_uniq`).
- **The board report runner's keys** (branch, `server/agents/report.py`): the agent's call of `make_board_packet` has the key `report-agent:<association id>:<YYYY-MM>` (`:490`), and the system's `log_board_report_draft` has `report-agent:log:<association id>:<YYYY-MM>` (`:455`).
- **What each agent's own page calls a state.** The lender questionnaires: New, Drafted, Needs a person, Finalized, with the pills blue, blue, amber, green (`web/src/pages/Questionnaires.tsx:44-66`); an answer's label is Supported, Needs confirmation or Not found (`:51-55`). The drafted reports (branch, `web/src/pages/BoardReports.tsx:38-49`): Waiting (amber), Made as drafted (green), Not used (grey), Needs a person (amber); a statement's kind is Cash, Result, Over budget, Owners or Bills waiting (`:28`). None of these constants is exported. `reportsPath` is (`:66`).
- **The Agents page** (`web/src/pages/AgentRuns.tsx`) takes an outcome's words and pill from the invoice inbox (`:12`), words the seven tasks (`:26-34`) and their results (`:86-115`), draws the agent's name, the tinted box "An invoice came by email" and the outcome's pill (`:162-172`), and in the list the agent's name and the subject as the link (`:274-289`).
- **Where a proposal's item leads.** `_first_proposals` (`server/work/items.py:181-209`) gives a pending proposal the page `invoices` when an `InvoiceCoding` names it and `audit` otherwise (`:205`). A target is `{page, association_id, period, bank_account_id, status}` (`server/work/api.py:85-94`), `page` one of six (`:35-37`), and it names its association only for a page of an association (`:39`, `:200-209`). `addressOf` turns it into one of six addresses (`web/src/pages/Work.tsx:32-48`), and the link is named by the item's association (`:96-101`). Both drafts' proposals carry their association: `association_of` of `finalize_lender_questionnaire` and of `make_board_packet`. The board (`web/src/pages/Today.tsx`) counts items and links a square to the work of its association; it shows no item's own link.
- **Where each draft is decided.** A questionnaire at `/questionnaires/<questionnaire id>`. A drafted report at `/associations/<association id>/board-packets/reports` (branch, `web/src/App.tsx:101`).
- **The row of links.** `Shell` draws `nav.places` named **Main** from `PLACES`, eight links (`web/src/shell/Shell.tsx:27-40`, `:100-113`). Below 900px the row scrolls sideways with `scrollbar-width: none` and `scroll-padding-inline: 4px`, with 4px of room around its links (`web/src/styles.css:2092-2103`). The header's ground is `--surface` (`:227`). Measured by the join at 390 by 844: the row is 366px wide and its links 831px; at its start four links show whole and the fifth begins at the edge; a page loaded afresh has the row at its start (`docs/progress/join-three-pieces.md`, "The photographs, and the bar of eight links").
- **`ROUTES`** (`web/src/shell/Shell.test.tsx:46`) holds sixteen rows, seventeen on the branch, under a comment that says it holds every route of `App.tsx` that draws a page in the shell (`:41`). It lacks `/today`, `/work`, `/agents` and `/agents/:runId` (`web/src/App.tsx:123-126`). Each of those four pages draws its heading of level 1 when its request fails.
- **A private name crosses modules.** `_AFTER_CURSOR_SQL` is defined and used in `server/ledger/api.py` (`:385`, `:470`) and imported and used by `server/ledger/vendors_api.py` (`:24`, `:558`). No test names it.
- **The demo** (branch, `server/world/demo.py`): `DEMO_STEPS` holds 55 steps: the 52 through the board packet, `seed_lender_questionnaires`, and `seed_board_report` twice, for January 2025 of `assoc-001` and December 2025 of `assoc-002`. The first load gained 25,110 audit entries with 52 steps, 25,115 with 53 and 25,120 with 55 (`docs/progress/m2-2-work.md`, `docs/progress/m4-agent-6.md`, and `docs/progress/m4-agent-4.md` on the branch). After a load four proposals wait: the invoice's, the questionnaire's and the two packets'.
- **`docs/hosting/railway.md` is behind in six places**: section 1 names nothing after the board packet (`:11`) and says only the invoice inbox shows a stand-in's work (`:14`); section 6 quotes `all 52 steps ran` (`:147`) and points at figures measured for 52 steps as the ones to go by (`:150`); section 7 ends with its eighth line (`:169-180`); section 8 tells of one release, with forty new steps and a log that ends `all 52 steps ran` (`:197`). The line of section 4 that quotes `all 12 steps ran` is a finding of 2026-11-27 and is not behind. No test reads the file.
- **What `make check` leaves before the files named `zz-…`**, by its scripts and browser files: three invoice codings, one approved and two that need a person; one questionnaire draft, of the first home of `assoc-001`, whose questionnaire `manager1@example.com` finalized with a change, so its proposal is rejected; and one board report draft, of January 2025 of `assoc-001`, whose packet the same manager made with a changed report, so its proposal is rejected. No proposal waits.
- **The tests' fixture** (branch, `server/conftest.py`) gives each company one invoice coding that needs a person, one questionnaire draft that needs a person, whose questionnaire the admin then finalized, and one board report draft that needs a person. The company has no agent named "Board report agent".

## Proposed Change

### 1. The runs of the two newer agents

`RUN_KINDS` holds three names, and `RunKind` the same three.

| Kind | A run is | Its id |
|---|---|---|
| `invoice_coding` | one `InvoiceCoding` | `invoice-coding:<id>` |
| `questionnaire_draft` | one `QuestionnaireDraft` | `questionnaire-draft:<id>` |
| `board_report_draft` | one `BoardReportDraft` | `board-report-draft:<id>` |

An `invoice_coding` answers the values it answers today. Only types are wider: `agent` may be null, `subject` may be a list, a step's `result` may also be a whole number, and `kind`, `outcome`, `task` and `trigger` have more values.

**The agent.** For a coding and a questionnaire draft, the row's `agent`. A board report draft keeps none, so: the agent of its proposal; for a draft with no proposal, the company's agent whose name is `AGENT_NAME` of `server/agents/report.py`, which is how the runner finds the agent it drafts as; and null where the company has none. `agent` is `{id, name}` or null, in the list and in a run. The lookup reads; it never calls the runner's `_agent`, which can write. `api.py` imports the name from `server/agents/report.py` and repeats no text.

**The list, `GET /api/agent-runs`.** The runs of all three kinds together, newest first by the row's `created_at` and then its `id`, across the three tables. The cursor is still the pair of the page's last run, so a page boundary can fall between two kinds. `next_cursor` is null exactly when no run is left, and a cursor that does not decode answers 422, as today. The endpoint may ask each table for its `limit` newest rows after the cursor with `page_newest_first` and merge them; `server/audit/api.py` is not changed. It asks the database a number of times that does not grow with the runs.

A row is `{id, kind, agent, subject, outcome, started_at}`, with `started_at` the row's `created_at`. `subject` is null, one value, or values in the order fixed for the kind:

| Kind | `subject` |
|---|---|
| `invoice_coding` | the email's subject, or null, as today |
| `questionnaire_draft` | two values: the lender's name, the association's name |
| `board_report_draft` | two values: the association's name, the month written `YYYY-MM` |

**The outcome.** Each kind's outcome is what its agent's own endpoint calls the state, by one rule in one place:

| Kind | `outcome` | When |
|---|---|---|
| `invoice_coding` | `proposed`, `needs_person`, `approved`, `rejected` | `email_status`, as today |
| `questionnaire_draft` | `drafted`, `needs_person`, `finalized` | `questionnaire_status` of the draft's questionnaire. `new` cannot be: a run has a draft |
| `board_report_draft` | `needs_person` | the draft's outcome is `needs_person` |
| `board_report_draft` | `pending`, `approved`, `rejected` | otherwise, the status of the draft's proposal |

The rule for a report is one function in the runs' section of `server/agents/api.py`. The drafted reports' endpoint is not changed and keeps its own lines, and its page has `stateOf`: C1-7 holds them to one answer.

**One run, `GET /api/agent-runs/{id}`.** The fields it has today. `trigger` is one of three shapes, told apart by `kind`:

| `kind` | Fields |
|---|---|
| `invoice_email` | `from_address`, `subject`, `received_date`, as today |
| `lender_questionnaire` | `lender_name`, `received_date`, `association: {id, name}`, `unit: {id, label}` |
| `closed_month` | `association: {id, name}`, `period` written `YYYY-MM` |

`model`, `prompt_version` and `started_at` are the row's. An id of another shape, a row of another kind's table, another company's row and an id of nothing answer 404.

**The steps of a `questionnaire_draft`**, in this order:

| When | `task` | `result` | `state` |
|---|---|---|---|
| always | `read_questions` | the number of questions, a whole number | `done` |
| always | `read_figures` | the month of the draft's `as_of_period`, `YYYY-MM` | `done` |
| the draft has a proposal | `draft_answers` | four whole numbers: of the answers that were not set aside, those labelled `supported`, `needs_confirmation` and `not_found`; then the number set aside, the length of `unusable` | `done` when none was set aside, otherwise `flagged` |
| the proposal is pending | `propose_answers` | null | `waiting` |
| the proposal is approved | `propose_answers` | who decided and the day, as `_decision` gives them | `done` |
| the proposal is rejected | `propose_answers` | the same two values | `flagged` |
| the draft needs a person | `draft_questionnaire` | the draft's reason | `flagged` |
| the questionnaire has an answer sheet | `finalize_answers` | two values: the email of the staff member who finalized, or the actor's type when no staff member did; and the UTC day of the sheet's `created_at` | `done` |

The labels are counted from the proposal's stored answers, leaving out each question that `unusable` names. No step holds the text of a question, an answer, a value or a source (questionnaire rule 6).

**The steps of a `board_report_draft`**, in this order:

| When | `task` | `result` | `state` |
|---|---|---|---|
| always | `read_figures` | the draft's month, `YYYY-MM` | `done` |
| the draft's outcome is `drafted` | `write_report` | the kinds of its statements, in the report's order: a list as long as the report | `done` |
| the proposal is pending | `propose_packet` | null | `waiting` |
| the proposal is approved | `propose_packet` | who decided and the day | `done` |
| the proposal is rejected | `propose_packet` | the same two values | `flagged` |
| the draft needs a person | `draft_report` | the draft's reason | `flagged` |

A step says what the record shows was established. `read_questions` and `read_figures` name what the draft was made from, the questionnaire and the month the row names, as `read_email` names the email. No step says that a check passed, how long a call took or what a model read: the record does not hold that.

**The trail** of a run is every audit entry whose `idempotency_key` is one of its runner's two keys, or whose `proposal_id` is the row's proposal, oldest first by `occurred_at` and then `id`, each once, labelled by `actor_labels`:

| Kind | The two keys |
|---|---|
| `invoice_coding` | `invoice-agent:log:<email id>`, `invoice-agent:<email id>` |
| `questionnaire_draft` | `lender-agent:log:<questionnaire id>`, `lender-agent:<questionnaire id>` |
| `board_report_draft` | `report-agent:log:<association id>:<YYYY-MM>`, `report-agent:<association id>:<YYYY-MM>` |

A key is matched whole, never by its beginning.

**The page** (`web/src/pages/AgentRuns.tsx`). The headings of both tables, "Worked out from what the agent recorded." and "Trail" stay. Nothing the server sends is set as HTML.

A month is written as the server sends it, `2025-01`, in the list, in the box and in a step.

- The list. **Agent**: the agent's name, or an empty cell for none. **Subject**, still the link to the run: for a questionnaire draft the lender's name and the association's name, for a board report draft the association's name and the month, with " · " between the two. **Outcome**: the words and the pill of the table below.
- A run. The agent's name as the second heading, or no second heading for none. The tinted box: for a questionnaire, "A lender's questionnaire was taken in", then "From", the lender's name, " · " and the day it was received, then the association's name, " · " and the home's label; for a report, "A month was closed", then the association's name, " · " and the month. Then the outcome's pill, as today.

| Kind | `outcome` | Words | Pill |
|---|---|---|---|
| `invoice_coding` | as today | as today | as today |
| `questionnaire_draft` | `drafted` | Drafted | blue |
| `questionnaire_draft` | `needs_person` | Needs a person | amber |
| `questionnaire_draft` | `finalized` | Finalized | green |
| `board_report_draft` | `pending` | Waiting | amber |
| `board_report_draft` | `approved` | Made as drafted | green |
| `board_report_draft` | `rejected` | Not used | grey |
| `board_report_draft` | `needs_person` | Needs a person | amber |

The words and the pills are taken from one place: `STATUS_TEXT`, `STATUS_PILL` and `LABEL_TEXT` of `Questionnaires.tsx` and `STATE_TEXT`, `STATE_PILL` and `KIND_TEXT` of `BoardReports.tsx` are exported, unchanged, as the invoice inbox's are.

| `task` | Words | Its result in words |
|---|---|---|
| `read_questions` | Read the questions | "N questions", or "1 question" |
| `read_figures` | Read the month's figures | the month |
| `draft_answers` | Draft the answers | "N Supported · N Needs confirmation · N Not found", and after it " · N with no usable answer" when the fourth number is above zero |
| `propose_answers`, `propose_packet` | Propose the answers, Propose the packet | as `propose_bill`: "Waiting for a person", "Approved by … on …", "Rejected by … on …" |
| `draft_questionnaire`, `draft_report` | Draft the questionnaire, Draft the report | the reason |
| `finalize_answers` | Finalize the answers | "Finalized by … on …", with "the system" for `system` and "an agent" for `agent`, as the questionnaire's page says them |
| `write_report` | Write the report | each kind in the drafted reports' words, with " · " between |

### 2. Where a waiting draft leads

A pending proposal stays one item of the kind `proposal`, with the title, the agent and the date it has. Its target changes for two cases. No kind is added (work rule 3).

| The proposal is named by | `page` | The target also holds | Address |
|---|---|---|---|
| an `InvoiceCoding` | `invoices` | nothing, as today | `/invoices` |
| a `QuestionnaireDraft` | `questionnaire` | `questionnaire_id` | `/questionnaires/<questionnaire_id>` |
| a `BoardReportDraft` | `board-reports` | `association_id` | `/associations/<association_id>/board-packets/reports` |
| no such row | `audit` | nothing, as today | `/audit` |

A target's `page` is one of eight, and a target gains the field `questionnaire_id`, null for what has none. `board-reports` is a page of an association; `questionnaire` is a page of the company, as `invoices` is. The link's words do not change: both drafts' proposals have an association, and the link is named by it. The Work page gains no word, and the board is not changed. The queue asks the database two times more, whatever the number of associations.

### 3. The row of links below 900px

Two things, and no word, image or colour of its own. The row's rules of today stay: one row, no scrollbar, 4px of room.

**The row opens with the marked link in view.** When the shell is first drawn and whenever the address's path changes, the shell looks at the link of **Main** that has `aria-current="page"`. Where the row scrolls and that link is not wholly inside the row with 4px of room on each side, the shell sets the row's own `scrollLeft` to the nearest position that puts it there. It moves nothing else: it calls no `scrollIntoView` and no `focus`, so the window and the keyboard's place are as they were. Where the row does not scroll, as above 900px, it sets nothing.

The rule is one exported function of `web/src/shell/Shell.tsx`, so that a test can hold it with no layout: `rowPositionFor(left, width, start, end, room)`, where `left` is the row's `scrollLeft`, `width` its `clientWidth`, and `start` and `end` the link's two edges measured from the start of what the row scrolls. It returns `start - room`, never below 0 and rounded down, when that is less than `left`; otherwise `end + room - width`, rounded up, when `end + room` is more than `left + width`; otherwise `left`. The comparisons are made with the values as given, before any rounding.

**The row shows that it goes on.** Below 900px the row has four backgrounds, drawn behind its links: at each edge a shade 12px wide, from `--faint` at the edge to `transparent`, which stays at the edge (`background-attachment: scroll`); and over each shade a cover of `--surface`, 12px wide, written as a gradient of that one value, which moves with the links (`background-attachment: local`). The covers are listed first, so they are drawn on top. Each of the four is as tall as the row and is not repeated. At the row's start the left cover hides the left shade, at its end the right cover hides the right one, and between them both shades show. The style sheet alone does this. A link's words can stand over a shade, so `--text` on `--faint` joins the pairs the style sheet's test holds to 4.5 to 1; it is 4.56.

### 4. `ROUTES` holds every route

`ROUTES` gains `/today`, `/work`, `/agents` and `/agents/<a run's id>`, each with its own link marked, no tabs, and the headings "Today", "Work", "Agents" and "Agents". With the board report agent's row it holds twenty-one. A test then holds the comment true: it reads `App.tsx` as text and finds that every `<Route>` drawn by `signedInPage` matches a row's address, each `:name` part of a path standing for any one part, and that every row matches a route.

### 5. A public name

`_AFTER_CURSOR_SQL` becomes `AFTER_CURSOR_SQL` in its four places. It stays in `server/ledger/api.py`. Nothing else in the two modules changes.

### 6. The hosting procedure

`docs/hosting/railway.md` is brought up to the demo of 55 steps, in the six places "Current State" names. The text below is proposed; the build may fit it to the file's own words.

1. Section 1, after "and one board packet, of February 2025 of the first.": "Then two lender questionnaires (`docs/specs/m4-6-lender-questionnaire.md`): one for a home of the first association, drafted by a stand-in for the model and waiting for a person, and one for a home of the second, not drafted. Then two drafted board reports (`docs/specs/m4-4-board-report-agent.md`): the manager's report of January 2025 of the first association and of December 2025 of the second, each written by a stand-in for the model, each waiting with its board packet proposed."
2. Section 1: "The invoice inbox shows what the stand-in drafted, not a model." becomes "The invoice inbox, the lender questionnaire's draft and the two drafted reports show what a stand-in wrote, not a model."
3. Section 6: `all 52 steps ran` becomes `all 55 steps ran`.
4. Section 6, "What each service needs", one sentence more: "The demo has since gained three steps, its lender questionnaires and its two drafted reports, which add ten commands to the first load (`docs/progress/m4-agent-6.md`, `docs/progress/m4-agent-4.md`); no file records the memory or the megabytes with them."
5. Section 7, four lines more, and after them: "Lines 9 to 12 came with the two newer agents and with the Agents and Work pages, and are to be checked after the first release that carries them."
   - "9. **Lender questionnaires** in the side navigation lists two from Larkmoor Home Loans. The one for Taylor Homeowners Association is Drafted, or what a visitor has since made of it, and opens with five answers and figures as of 2025-02-28. The one for Boone Townhomes is New."
   - "10. Under **Packets** of Taylor Homeowners Association and of Boone Townhomes, **Drafted reports** shows one draft that waits, or what a visitor has since made of it."
   - "11. **Agents** lists six runs: two of the board report agent, one of the lender questionnaire agent and three of the invoice agent."
   - "12. **Work**, opened from the square of Taylor Homeowners Association on **Today**, lists three proposals to decide, or fewer where a visitor has decided one. Their links lead to the invoice inbox, to the questionnaire and to the drafted reports."
6. Section 8, the paragraph that begins "One release is not like the others", so that it holds whichever releases a copy has run: "One release is not like the others: the first one that carries steps the copy does not hold. The demo began with twelve steps. It gained forty with its closed year and its packet (`docs/specs/h2-demo-year-and-packet.md`): the year 2025 of Boone Townhomes, month by month, and the packet of Taylor Homeowners Association. It gained one with its lender questionnaires and two with its drafted board reports, five commands each time. Such a release finds the steps the copy holds and executes the others, once. Its log ends `load_demo: all 55 steps ran`, with the audit entries the company gained, and `release: done`." The paragraph's other sentences stay.

The file says nothing new about the host (hosting rule 6). A sentence that begins "Found on" is not changed.

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file.

- "Small windows and print": in the first bullet "the same three links" becomes "the same links", and a bullet after it: "Below 900px the links of **Main** stand in one row that scrolls sideways and shows no scrollbar. The row opens with the marked link wholly in view and moves to it when the address changes; only the row moves, never the page. Where the row goes on past one of its edges, a shade stands at that edge behind the links: `--faint` at the edge, fading to nothing over 12px. At an end of the row there is no shade."
- "The values": `--faint` is also used for "the shade at an edge of the row of links", and `--text` on `--faint` joins the pairs.
- The table of pills gains these rows, before its last:

| Where | The state's text | Pill |
|---|---|---|
| Lender questionnaires | New, Drafted | blue |
| Lender questionnaires | Needs a person | amber |
| Lender questionnaires | Finalized | green |
| Drafted reports | Waiting, Needs a person | amber |
| Drafted reports | Made as drafted | green |
| Drafted reports | Not used | grey |
| Lender questionnaires | an answer's label: Supported | green |
| Lender questionnaires | an answer's label: Needs confirmation | amber |
| Lender questionnaires | an answer's label: Not found | grey |
| Agents | a run's outcome | the pill its agent's own page gives that state |

### What the founder should see

After `make check`, signed in as the admin:

- **Agents** lists five runs, newest first: the board report agent's, "Taylor Homeowners Association · 2025-01", Not used; the lender questionnaire agent's, "Larkmoor Home Loans · Taylor Homeowners Association", Finalized; and the invoice agent's three, one Approved and two that need a person.
- The questionnaire's run: "A lender's questionnaire was taken in"; five steps, of which "Draft the answers" says "3 Supported · 1 Needs confirmation · 1 Not found", "Propose the answers" says "Rejected by manager1@example.com on" a day, and "Finalize the answers" says who finalized; and a trail of three entries: the proposal, the logging and the rejection.
- The report's run: "A month was closed"; three steps, of which "Write the report" begins with Cash and ends with Bills waiting; and a trail of three entries.
- At 390 by 844 on the audit log: the row of links stands at its end, **Audit log** is filled and whole, and a shade stands at the row's left edge. Photographs `24` to `27` in `var/look/` show the two runs and the row at its start and at its end.

On the hosted demo, after the first release that carries this piece: **Agents** lists six runs, of which the two reports are Waiting and the questionnaire Drafted. The work of Taylor Homeowners Association shows "Proposals to decide" with three, whose links lead to the invoice inbox, to the questionnaire and to the drafted reports.

## Acceptance Criteria

Each is a test that runs in `make check`. No test calls a model.

- **C1-1.** `RUN_KINDS` holds the three kinds, the values of `RunKind` are the same three, and each kind's run has the id of the table above. `GET /api/agent-runs/{id}` answers 404 for: a draft of another company, for both new kinds; an id of nothing; the id of a row of another kind's table under each kind; a kind written with an underscore; an id in upper case; and a kind with no id.
- **C1-2.** The list holds the runs of all three kinds, newest first by `created_at` and then `id` across the tables, each with the `agent`, the `subject` and the `outcome` this spec gives its kind. A board report draft with a proposal has that proposal's agent; one with no proposal has the company's "Board report agent" once the runner has made it, and null in a company that has none.
- **C1-3.** The list is paged with one cursor: runs of all three kinds, made in turn so that the kinds alternate, come at `limit` 2 in pages with no run twice or missing and in the order of the unpaged list; `next_cursor` is null on the last page and on no other. The list asks the database the same number of times for a page that holds two runs of each kind as for one that holds six of each.
- **C1-4.** A questionnaire draft's run has the trigger and the steps of this spec for a draft: whose proposal is pending; whose proposal was approved; whose proposal was rejected with nothing finalized; that a person finalized with changes; that needs a person; that needed a person and was finalized by a person; that a person finalized while its proposal still waits; and that holds one answer set aside, which is counted as set aside and not as not found. Who finalized, in `finalize_answers`, is who `GET /api/lender-questionnaires/{id}` says finalized. No step's result holds a word of a question or of an answer.
- **C1-5.** A board report draft's run has the trigger and the steps of this spec for a draft whose proposal is pending, approved and rejected, and for one that needs a person. The kinds of `write_report` are the stored statements' kinds, in their order.
- **C1-6.** The trail of a run of each new kind that its runner made holds the agent's proposal, then the logging, then what was done with the proposal, oldest first, each once, with the labels the audit log gives the same entries; the trail of one that needs a person because its request was too large to send holds the logging alone; a second questionnaire's and a second month's entries are in neither; and an entry whose key only begins with a run's key is not in it.
- **C1-7.** One rule, one place. For drafts in every state of C1-4 and C1-5, the run's `outcome` equals the `status` that `GET /api/lender-questionnaires/{id}` gives the questionnaire, and for a report the `status` of `GET /api/associations/{id}/board-report-drafts`, or `needs_person` where that is null.
- **C1-8.** Both endpoints answer 401 with no session and 200 to each of the four roles for runs of the new kinds, and write nothing: every table's rows and the audit entries are as they were. The existing tests of the invoice agent's runs pass with the edits rule 4 lists and no other.
- **C1-9.** The list page, with stubbed answers: for each kind the agent's name, the subject in this spec's words as the link to `/agents/<id>`, and for each of the eleven pairs of a kind and an outcome its words and its pill; an empty cell for no agent; and each new outcome's words and pill class equal to the constant its agent's own page exports.
- **C1-10.** A run's page, with stubbed answers: the tinted box of each new trigger; no second heading for no agent; every row of the two tables of steps with its task's words, its result's words and its state's word, "1 question" among them, and a count set aside shown only above zero; "the system" for `system`; and a lender's name and a reason that hold `<b>` shown as those characters.
- **C1-11.** `GET /api/work/queue`: a pending proposal that a questionnaire draft names has the target `questionnaire` with that questionnaire's id and a null `association_id`; one that a board report draft names has `board-reports` with its association's id; an invoice coding's has `invoices` and any other `audit`, each with a null `questionnaire_id`; a decided one is no item. The drafts are made by each agent's runner. The existing test of the number of queries passes unchanged.
- **C1-12.** The Work page: `addressOf` gives the eight addresses, the two new ones as the table writes them; an item of each new target is a row whose link has that address and is named by its association; and the text of the page for the answers the existing tests draw is as it was.
- **C1-13.** The demo, loaded by its own steps at the small scale as `server/agents/tests/test_report_demo.py` loads it. The list of runs holds six: the report of `assoc-002`, the report of `assoc-001`, the questionnaire's draft, then three codings; with the outcomes `pending`, `pending`, `drafted`, and one `proposed` and two `needs_person`. The queue of `assoc-001` holds three proposals whose targets are, in order, `invoices`, `questionnaire` and `board-reports`, and the queue of `assoc-002` one, `board-reports`.
- **C1-14.** `rowPositionFor`, with room 4 and a row 366 wide: a link from 96 to 200 with the row at 0 gives 0; from 380 to 470 at 0 gives 108; from 741 to 831.375 at 0 gives 470; from 4 to 70 at 465 gives 0; from 2 to 60 at 0 gives 0; from 150 to 250 at 100 gives 100. With `<App />` drawn at `/audit` and then led to `/agents` by its link, neither `scrollIntoView` nor `window.scrollTo` is called, and the source of `Shell.tsx` names neither `scrollIntoView` nor `focus`.
- **C1-15.** In the browser at 390 by 844, signed in as the admin: after each of `/invoices`, `/questionnaires`, `/agents` and `/audit` is loaded afresh, the marked link is wholly in the window with nothing brought into view by the test, the window's `scrollY` is 0 and the document is no wider than the window; at `/audit` the first link of the row is not in the window, nor is **Associations**; when the page's own link **Associations** is then followed, the row's link **Associations** is marked and wholly in the window; after the browser's Back, **Audit log** is again; and at `/today` the row's `scrollLeft` is 0. At 1440 by 960 on `/audit` the row's `scrollLeft` is 0. The test sends nothing but the sign-in.
- **C1-16.** The shade. The style sheet's test finds the row's backgrounds only inside the block for windows under 900px, naming `--surface` and `--faint` and no other named value, and holds `--text` on `--faint` to 4.5 to 1. In the browser at 390 by 844 the row's computed `background-attachment` is `local, local, scroll, scroll` and its `background-image` holds four gradients; at 1440 by 960 its `background-image` is `none`.
- **C1-17.** `ROUTES` holds the four routes, each drawn in the shell with its link marked, and the test of part 4 holds the list to the routes of `App.tsx` both ways.
- **C1-18.** `server/ledger/vendors_api.py` imports no name that begins with an underscore from another module: a test reads its imports. `ledger.api.AFTER_CURSOR_SQL` is the text it was, and the tests of the bills and of the vendors pass unchanged.
- **C1-19.** A test reads `docs/hosting/railway.md`: on every line that does not hold "Found on", each `all N steps ran` has the number of steps `DEMO_STEPS` holds, and at least two lines quote it.
- **C1-20.** `web/e2e/zz-work.spec.ts`, in the world as `make check` leaves it: the list holds the five runs with the agents' names in order and one each of Not used and Finalized beside the three it read; the questionnaire's run and the report's run show the box, the steps and the trail that "What the founder should see" says; and at 390 by 844 the list and both runs are no wider than the window. It issues no command.
- **C1-21.** `web/e2e/zz-look.spec.ts` photographs four screens more, in a test of its own before its last: `24-agent-run-questionnaire` and `25-agent-run-report`, each the whole page at 1440 wide, and `26-links-start` and `27-links-end`, the window at 390 by 844 on `/today` and on `/audit`.
- **C1-22.** `make check` exits 0 from a clean state, with `web/openapi.json` and `web/src/api/schema.d.ts` the generated ones, and `make check-prod` exits 0 from the same commit with the lines it has after the board report agent's merge.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

- Server. C1-1 to C1-8 in a new file `server/agents/tests/test_runs_kinds.py`; C1-11 in `server/work/tests/test_items.py`; C1-13 in a new file `server/agents/tests/test_runs_demo.py`, with one load; C1-18 beside the vendors' tests; C1-19 in a new file `server/world/tests/test_hosting_procedure.py`.
- How a draft is made in a test. By its agent's runner, with the stand-in or the scripted model of `server/agents/tests/lender_support.py` and `report_support.py`, which this piece uses and does not change. The sibling piece has the lender runner ask again, up to three times, for a reply that is not whole, and gives `log_questionnaire_draft` one field more. So that these tests pass before and after it: no test of this piece calls `log_questionnaire_draft` itself; an answer is set aside by a value with no source, never by leaving the answer out; and a questionnaire draft that needs a person is the fixture's own or one whose scripted reply is `too_large`, which is never asked for again.
- Screens, Vitest: C1-9 and C1-10 in `AgentRuns.test.tsx`, C1-12 in `Work.test.tsx`, C1-14 and C1-17 in `Shell.test.tsx`, C1-16 in `styles.test.ts`.
- Browser: C1-15 and C1-16 as new tests in `web/e2e/zz-small-window.spec.ts`; C1-20 and C1-21.
- After the tests pass, at least fourteen deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them: a kind left out of the list; the list in order inside each kind and not across them; a run lost at a page boundary between two kinds; a questionnaire's outcome taken from the draft alone; an answer set aside counted as not found; a rejected proposal shown as done; a key matched by its beginning; another company's draft answered; a report with no proposal given no agent where the company has one; a questionnaire's proposal led to the audit log; a target with no `questionnaire_id`; the row moved with `scrollIntoView`; the row not moved when the address changes; the shade drawn above 900px; a route taken out of `ROUTES`; the hosting file quoting 53.

Estimate: 16 server tests, 14 Vitest tests, 3 new browser tests and the edits to two.

## Shared files this piece may change

| Path | What changes |
|---|---|
| `server/agents/api.py` | the comment above `RUN_KINDS`, and from `RUN_KINDS` to the end of the runs' two endpoints: the kinds, the schemas, the list, a run, the trail, the rule of a report's outcome; and the imports they need. Nothing above `RUN_KINDS` and nothing of the drafted reports' endpoint |
| `server/work/items.py`, `server/work/api.py` | the two targets and `questionnaire_id` |
| `server/ledger/api.py`, `server/ledger/vendors_api.py` | the one name, in four places |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/pages/AgentRuns.tsx`, `web/src/pages/Work.tsx` | as parts 1 and 2 say |
| `web/src/pages/Questionnaires.tsx`, `web/src/pages/BoardReports.tsx` | six constants exported, unchanged. Each page's text is as it was |
| `web/src/shell/Shell.tsx` | the row's position |
| `web/src/styles.css` | the row's backgrounds, in the block for windows under 900px; rules for the two new boxes of a run if one is needed, with no colour |
| the existing tests rule 4 names | as rule 4 says |
| the test files "Testing Plan" names | new tests |
| `docs/hosting/railway.md` | the six places |
| `docs/progress/c1-repairs.md`, `docs/decision-logs/0049-c1-choices.md` | new, the build's own |

New: the test files of "Testing Plan".

Not changed, for the sibling piece: `server/agents/questionnaire.py`, `server/agents/questionnaire_model.py`, `server/agents/models.py`, every migration, `server/agents/commands/`, `server/agents/management/`, `server/agents/lender_*.py`, the lender agent's tests and `lender_support.py` under `server/agents/tests/`, `server/conftest.py`, everything under `docs/evals/`, `docs/progress/m4-agent-6.md`. This piece uses no field of `QuestionnaireDraft` that `main` lacks at `2f429c4`. Both pieces have `make types` write `web/openapi.json` and `web/src/api/schema.d.ts`: this piece commits them alone, and whoever merges second runs `make types` again.

Not changed either: `server/agents/report*.py`, `server/audit/`, `server/actions/`, `server/tenancy/`, `db/`, `scripts/`, the `Makefile`, a Compose file, a `Dockerfile`, `server/world/` but for its one new test, `web/src/pages/Today.tsx`, `web/src/pages/InvoiceInbox.tsx`, `web/src/look.test.tsx`, `web/package.json`, every spec, `CLAUDE.md`. The text the build proposes for `CLAUDE.md` goes in the progress file: the sentence of `make check` on the runs and the photographs, and a sentence for look rule 4.

## Rules for this piece, on top of the parent's

1. The piece reads. It adds no table, no column, no migration, no command, no audit entry and no write of any kind. If it seems to need one, or a change to a file "Shared files" keeps for the sibling piece, stop and report.
2. No model is called and nothing a model is asked changes. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
3. A step says only what the record shows. Nothing is made up about what a model did, and no step holds a question's or an answer's text.
4. An existing test is changed only in these places, each change listed with its file, line and reason; any other change to an existing test is a reason to stop and report. Lines are of `main` at `2f429c4`.
   - `server/agents/tests/test_runs_api.py`, where it pins a company's whole list of runs or their number (lines 125 to 126, 133 to 137, 149 to 156, 164 to 186, 433 and 466 to 468): the fixture's questionnaire draft and board report draft are runs now, two more for each company. And the card and the comment that say there is one kind (lines 121 to 122 and 131 to 132).
   - `server/work/tests/support.py:86` and `web/src/pages/Work.test.tsx:39`: the helper `target` writes `questionnaire_id` as null. `Work.test.tsx:563-566`: the test's card and name say eight, and it gains the two addresses.
   - `web/src/shell/Shell.test.tsx:41` and `:46`: the count in the comment, four rows more and a made-up run's id.
   - `web/e2e/zz-work.spec.ts:44-46`, `:180-195` and `:329`: five runs for three, the list of the agents' names, and the card's and the comment's words. What it reads of the invoice agent's runs is as it was. What C1-20 asks of the two new runs is a new test in that file.
   - `web/e2e/zz-look.spec.ts`: four names more in `NAMES`, the count in its head comment, and the new test before its last.
   - `web/src/styles.test.ts`: one pair more in `PAIRS`, and the count of the pairs in its card (line 276).
   - A stub of `AgentRuns.test.tsx`, only if `tsc` refuses it for a field whose type is wider now.
5. The look rules bind. No word is added to a page but the Agents page's, by this spec. No colour is written outside the first block, no value is added to it, and no image, font or icon file is added.
6. Every query runs inside the company's fence and filters by nothing of its own to keep companies apart.
7. `docs/hosting/railway.md` gains nothing about the host.
8. Made-up data only, addresses at `example.com` only, and nothing copied from another product.
9. Choices this spec leaves open go in `docs/decision-logs/0049-c1-choices.md`. Progress goes in `docs/progress/c1-repairs.md`: the edits to existing tests, the paths changed, the lines of `railway.md` that changed, the deliberate breaks, what was looked at in the four photographs, the text proposed for `CLAUDE.md`, and what was not verified.

## Known limits accepted for this piece

- A board report draft keeps no agent. A run of one that needs a person names the company's agent called "Board report agent", by the runner's own rule, and none where the company has none. A column would be a migration.
- A questionnaire's run takes its outcome from the questionnaire, so it reads Finalized also where a person's answers are not the draft's. The steps say which: "Propose the answers" is then rejected.
- A person's own finalizing of a questionnaire, and a packet a person made with a changed report, are commands of their own. They name neither a runner's key nor the proposal, so they are not in the trail. The step "Finalize the answers" shows the first from the answer sheet; a report's run does not show the second.
- A report's state is worked out in three places: the drafted reports' endpoint, its page's `stateOf` and the runs' new function. Joining them would change the drafted reports' endpoint, which this piece leaves alone; C1-7 holds them equal.
- Two runs of different tables with the same `created_at` to the microsecond are ordered by their ids. No test makes such a pair: the database gives each statement its own time.
- A run's page has no link to the page where its draft is decided. The work item has.
- A proposal that still waits after a person finalized the questionnaire by hand leads to the questionnaire's page, where nothing is left to decide. It led to the audit log before.
- The trail is read from the audit entries by two keys and a proposal's id, with no index, as an invoice coding's is. Nothing was measured on a large audit log.
- No browser test follows the two new links of a work item: after `make check` both drafts are decided. Vitest holds the addresses and C1-13 the targets.
- The row is moved when the shell is drawn and when the path changes, not when the window is resized. The shade stands behind the links and is 12px wide. How it looks is judged from two photographs, in Chromium only.
- The hosting procedure says what the demo holds and what the product prints. Which steps the hosted copy has run is read in its own log.

## Rollback Plan

Revert the merge. The piece adds no data and no migration. The Agents page lists the invoice agent alone again, and a draft's work item leads to the audit log.

## Effort Estimate

About one day. The runs of the two kinds with their page and tests are about half of it; the targets, the row of links, the three small parts and the two gates are the rest. No paid call.

## Out of Scope

- Any change to what a model is asked, or to an agent's fixed text.
- The board report's sentence on a budget difference of a few cents.
- A question or a bill that holds the closing tag of its untrusted block.
- Showing that a questionnaire was asked more than once. The sibling piece adds a column `calls`; this piece neither reads it nor depends on it.
- A way to ask for a draft again.
- `CLAUDE.md`, which is the founder's.
- An `agent` column on `board_report_draft`, an index on the audit log, a filter on the Agents page, a link from a run to its draft's page, and a person's own commands in a trail.
- The order of the squares on the board, column headings on a kind's card, and the audit log's list of commands.

## Related

- `docs/decision-logs/0047`
- `docs/specs/m2-2-work-in-view.md`, `docs/progress/m2-2-work.md`, `docs/progress/join-three-pieces.md`
- `docs/specs/m4-6-lender-questionnaire.md`, `docs/specs/m4-6-2-lender-second-reply.md`, `docs/progress/m4-agent-6.md`
- `docs/specs/m4-4-board-report-agent.md`, and `docs/progress/m4-agent-4.md` on its branch
- `docs/specs/d1-look-of-the-screens.md`, `docs/specs/h1-demo-hosting.md`, `docs/hosting/railway.md`

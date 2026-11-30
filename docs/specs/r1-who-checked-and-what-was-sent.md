# Who checked and what was sent

The Bank reconciliation page says who reconciled an account, and a second person can record that they reviewed it. A board packet gets a record that a version was given to the board, and a record that the board's review of it was ratified. A finalized answer sheet gets a record that it was sent to the lender, and ends in a block that names who prepared it. The product still sends nothing: a person gives the packet and sends the sheet, and records here that they did. The piece adds one app, `signoffs`, with four tables, four commands for a person only and one migration, widens three readings, and adds no endpoint. It blocks nothing: no command of the ledger changes, and a review is no condition of a close and no kind of work.

Shared conventions: `docs/specs/m1-ledger.md`, `docs/specs/m0-foundations.md`, `docs/specs/d1-look-of-the-screens.md` and `docs/specs/v2-vendor-records.md`, whose form this spec takes. Branch: `r1-who-checked-and-what-was-sent`, cut from the commit of `main` that holds this spec and the merges of `i2`, `w1` and `n1`. The design rules, the ledger rules, the packet rules, the questionnaire rules, the close rules, the money page rules, the monthly list rules, the hosting rules, the look rules, the work rules and the clean-room rule of `CLAUDE.md` bind this piece.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own and no API key. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

## For the builder, before anything else

**Which commit the lines are of.** Every `file:line` and every number of this spec is of `main` at `fe54147`, which holds `u4`, what waits comes first; `v2`, the vendors' records; `u5`, rows that name the thing; `b1`, the board's monthly list; and the spec of `i2`. Each line was read there on 2026-11-29.

**What is built before this piece.** Three pieces, in this order, none of them built when this spec was written. Each spec was read as what `main` will hold when this branch is cut:

- `i2`, a next step in the inbox: `docs/specs/i2-a-next-step-in-the-inbox.md`, final. Two tables, three commands of the agents' app, `agents/0006_inbox_next_step`, three commands more in the tests' fixture, a browser file of its own in `web/e2e-inbox/`, the photographs `68` to `71`.
- `w1`, when it is due: `w1-when-it-is-due.md`, final. A questionnaire holds a return-by day and the lender's contact, a name, an email address and a phone number, sent by one questionnaire's reading as `return_by` and `contact`, an object of `name`, `email` and `phone`. The opened questionnaire shows both in `dl.questionnaire-return`, outside the head and the sheet and on no paper. One command, one step of the demo, the 62nd, the browser file `zz-due.spec.ts`, the photographs `72` to `79`.
- `n1`, names and records: `n1-names-and-records.md`, final. A staff member may have a name. One rule gives a person's label, `staff_label` of `server/audit/api.py`, with `staff_labels` for several and the type `ActorOut` (`type`, `id`, `label`) for a reading. The world's staff are named before the browser files run. One command, `set_staff_name`, in a package of its own, `accounts.commands.`, and the migration `accounts/0003_staff_name`. Two steps of the demo, the 63rd and the 64th, the browser file `zz-names-and-records.spec.ts`, the photographs `80` to `85`, a ninth link of the side navigation. It leaves the tests' fixture as it is, and its new tests write out no number of the fixture's commands, entries or emails.

**Every line this spec names in a file one of the three changes is found by what it holds, and its number is a help.** Those files, of the ones this piece changes: `server/conftest.py`, `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py`, `server/ledger/tests/test_registry.py`, `server/audit/things.py`, `server/work/tests/test_things.py`, `server/packets/api.py`, `server/agents/api.py` and the tests of the two readings, `server/world/demo.py` with `load_demo.py` and the seven demo tests, `scripts/check_prod.sh`, `docs/hosting/railway.md`, `web/src/commands.ts`, `web/src/states.ts`, `web/src/api/commands.typecheck.ts` and the tests of the three, `web/src/pages/AuditLog.test.tsx`, `web/src/words.test.tsx`, `web/src/look.test.tsx`, `web/src/pills.test.tsx`, `web/src/pages/BoardPackets.tsx` and `Questionnaires.tsx` with their tests, `web/src/styles.css` with its test, `web/e2e/zz-look.spec.ts`, `web/e2e/lender-questionnaire.spec.ts` and `web/e2e/board-report.spec.ts`.

**This piece is built last and alone.** No piece is built beside it, and nothing is joined at its merge.

**The order of the build.** The piece is three small parts that share an app and a pattern and little else. It stays one piece, by the founder's decision. Build and commit it in this order, each part with its tests: the review, with the trigger, the Bank reading, the Bank page and the fixture's review; then a packet's two records, with the list's reading and the Board packets page; then the sheet's record, with the block; then the demo's two steps, the browser file and the photographs.

**The counts this spec starts from**, each read on that commit, with what the three specs add.

| Count | On `main` at `fe54147` | With `i2`, `w1` and `n1` | With this piece |
|---|---|---|---|
| Registered commands, and names in the table of phrases | 47 and 51 | 52 and 56 | 56 and 60: this piece's are the 53rd to the 56th |
| Command packages | seven | eight: `n1` adds `accounts.commands.` | nine |
| Commands the fixture runs for a company, audit entries it leaves, and staff members | 49, 51 and 1 | 53, 55 and 1 | 57, 59 and 1: the fixture gains no staff member |
| Steps of the demo | 61 | 64 | 66: the 65th and the 66th |
| Files named `zz-….spec.ts` under `web/e2e/` | 14 | 16 | 16: this piece's browser file is not so named |
| Photographs `zz-look.spec.ts` writes | 65, `01` to `27` and `30` to `67` | 83, through `85` | 90, `86` to `92` |
| Decision logs | through `0064` | `0065`, `0066`, `0067` | `0068` |

**Where the code differs from this spec, the code wins**, and the builder reports the difference in the progress file. A count another piece moved is brought to what `main` then holds, plus what this piece adds. Where one of the three was built otherwise than its spec says, in a place this spec leans on, the builder stops and reports.

## Context

The research on the staff's screens ranks this as piece 9, "A record of who checked and what was sent" (`Homeagent staff screens improvements`, the table of pieces, the paragraph on piece 9, and the rows **Bank reconciliation**, **Board packets** and **Lender questionnaires** of the screen tables). This spec is the second half of that piece. The first half, names, the Audit log as a file and each agent's record, is `n1` (`docs/decision-logs/0058`).

What a person meets today. The Bank page says "Reconciled" and a day, and names nobody. The Board packets page lists versions and does not say which one the board has. A finalized answer sheet says who finalized it in one line, has no block for the preparer, and nothing says whether it went out.

What the sources say, as the research notes give it (`domain_expectations.md`, sections 1, 4 and 5):

- A professional body's guide on financial operations asks that bank statements are reconciled each month and that the person who reviews them "should not be responsible for payment of bills and/or signing checks". The notes rate it medium. Their source is the CAI Foundation's Best Practices: Financial Operations, page 4.
- One state's statute lets a board review the month's financials outside a meeting "so long as the review is ratified at the board meeting subsequent to the review", with the ratification in the minutes. The notes rate it firm, read on an unofficial mirror. Their source is Cal. Civ. Code 5501.
- The lenders' published form ends in a block for the preparer: a name, a title, the preparer's company, a phone number, an email address, the company's address and the date completed. The notes rate it firm. Their source is Form 1076/476 of December 2021, section VII.
- A record of delivery, sent when, by what means and to which contact, is rated firm by analogy only: the notes take it from a statute on another kind of certificate.

The product cites none of these on a page. It states facts: who, on which day, how, to whom. It gives no advice and says nothing of a duty.

Who it is for: a board member or an auditor who asks who checked a reconciliation; a manager who must say which version of a packet the board holds and when its review was ratified; and the person who answers a lender and is asked later when the answers went out and who prepared them.

What was decided. The founder's brief set the first nine. The founder settled the rest on 2026-11-29, each as this spec's first draft recommended it, but the app's name. Four were settled after the first review of this spec: how a caller that is no person is refused, what the fixture gains, that the pages say a record is a person's word, and that the piece stays one piece with the ratification in it.

| Decision | Choice |
|---|---|
| Who reconciled | Read from the reconciliation's own row, where the books hold it. Nothing new is stored for it |
| A review | A command of its own, for a person only, open to `admin`, `manager` and `accountant`. It refuses the person who reconciled. It does not refuse a person who paid bills: the page states how many payments of that association dated in that month the reviewer made |
| What a review belongs to | One reconciliation. An account that is reconciled again has a reconciliation that is not reviewed |
| Nothing blocks | `close_conditions`, every command of the ledger and the close desk are as they are. "Not reviewed" is plain words and no kind of work |
| A packet given and ratified | Two records of their own, each a row never changed or deleted, put right by a later row. The packet's content is not touched, and neither record is printed with the packet |
| An answer sheet sent | A record of its own. The sheet's page and its print gain the preparer's block from what is stored. The stored sheet is not changed. No legal wording is written |
| The days | As the ledger's commands treat a day a person gives. No reading reads a clock |
| Only a person | No agent carries one of the four commands out, whatever level is set |
| No model, no dependency | None is called and none is added. Nothing is sent to anyone |
| The app | A new app, `signoffs`, with its first migration. It is not named `records`, so that it is not taken for the vendors' records. Its migration's number follows no other, and it depends only on migrations that are on `main` |
| One review | A reconciliation has at most one review. A second call ends `already_reviewed` |
| What a review may name | The statement's latest reconciliation, and only while its figures are the books'. Another ends `superseded` or `not_current` |
| Who is stored | A staff member's id, and nothing else. The system actor is refused as not allowed, as `approve_proposal` and `i2`'s commands refuse it, and the tables cannot hold it. No code is added for it |
| A record is a person's word | The Board packets page and the answer sheet's record each say, in one plain sentence, that what stands there is what the person named recorded and that the product sent nothing. Each entry shows the day it was recorded |
| The reviewer in the database | A trigger refuses a review by the person who reconciled, beside the command |
| The review's day | The UTC day of the time the review was recorded, as the day of a reconciliation is. A person types no day for a review |
| A day a person gives | A day in the future is accepted, as `approve_vendor_bill` accepts one. A day before the packet was made, or before the sheet was finalized, is refused |
| Which row stands | The row recorded last, by its id, as the vendors' records have it. The earlier rows are still shown |
| Where a packet's records stand | On the Board packets page, in two columns and one form. A packet's own page is not changed |
| Pills | None. Every state of this piece is plain words, each for a stated reason (part 9) |
| A person | Shown by the label of `n1`'s one rule, wherever this piece shows one |
| The readings | Three that exist are widened. No endpoint is added, and no file gains a record |
| The fixture | The fixture's one statement is reconciled by the system actor, and the fixture's one staff member reviews it. The fixture gains no staff member (part 5 says why this is the smaller way) |
| The demo | Two steps after the 64 that then exist. The packet of February 2025 of `assoc-001` is given and ratified, and the operating account's reconciliation of that month is reviewed, each as the manager the world assigns that association. A step sends nothing where a row is there |
| `make check` | A browser file, `web/e2e/who-checked.spec.ts`, records each of the three through the page. It runs after `trial-balance.spec.ts` and before every file named `zz-…`. It reviews January, so that February is as every later file reads it |
| The names | The branch, the prefix `R1-`, the app `signoffs`, the four tables, the four commands, the two seeds. The photographs are `86` to `92`, and the build's log of choices is `docs/decision-logs/0068-r1-choices.md` |

## Current State

Read on `main` at `fe54147`.

- **What a reconciliation stores.** `BankReconciliation` (`server/ledger/models.py:676-707`, table `bank_reconciliation`): `id`, `created_at`, `company`, `association`, `statement`, the four figures of ledger rule 9 (`:691-694`), and who reconciled it, `reconciled_by_type` and `reconciled_by_id` (`:695-698`), the id being null exactly when the type is `system`. A statement may be reconciled more than once, and the latest row by `id` counts (`:680-681`). The table is append-only for every role (`server/ledger/migrations/0005_bank.py:110-124`), the app role holds `SELECT` and `INSERT` (`:134-137`), it has the key `(company_id, id)` (`:519`) and it is fenced (`:539`).
- **Who reconciles.** `reconcile_bank_account` allows `admin` and `accountant` (`server/ledger/commands/reconcile_bank_account.py:40`; `server/ledger/commands/__init__.py:6`) and stores the caller as the one who reconciled (`:104-105`). It has no check that the month is open: a statement of a closed month can be reconciled again, with the same figures. At the close desk a step is carried out by the person who approved it (close rule 5): `approve_proposal` runs the stored command's handler with the approver's context (`server/actions/commands/approve_proposal.py:116`), so the approver is the one who reconciled. The replayed world reconciles as the system actor (`server/world/replay.py:657`, `:808-813`).
- **How the books say who posted.** A journal entry holds `actor_type`, `actor_id`, `command_name`, `posted_at` and `request_id` (`server/ledger/models.py:187`, `:195-199`; ledger rule 7).
- **How the books say who paid.** `VendorPayment` holds `paid_date` (`server/ledger/models.py:500`) and `paid_by_type` and `paid_by_id` (`:509-512`), set from the caller (`server/ledger/commands/pay_vendor_bill.py:188-189`). `pay_vendor_bill` allows `admin` and `accountant` (`:89`) and refuses the person who approved the bill, with `same_person` (`:128-134`). The bills reading joins the payer's email (`server/ledger/api.py:523-524`). A packet lists a month's payments by `p.paid_date BETWEEN` the month's two days (`server/packets/content.py:180`).
- **Whether a reconciliation is current** has one rule, `reconciliation_is_current` of `server/ledger/status.py:55-71`: the four stored figures are the four figures now, which `figures` of `server/ledger/bank.py:344` works out for the cash account as of the month's last day. The Bank reading calls it (`server/ledger/api.py:936`) and so does the work (`server/work/items.py:499`).
- **The Bank reading.** `GET /api/bank-accounts/{bank_account_id}/reconciliation` (`server/ledger/api.py:1057-1089`) answers `ReconciliationOut` (`:845-858`). Its `reconciliation` is `ReconciliationStateOut` (`:837-842`): `reconciled_at`, `by`, a `BillActorOut` of `type`, `id` and `email` (`:452-457`), and `current`. `reconciliation_view` (`:978-1054`) reads the latest reconciliation by `-id` (`:1011`) and the staff member's email into `StoredReconciliation` (`:861-871`), which holds no id. `reconciliation_body` (`:908-951`) builds the answer, with nine names, and a board packet stores that same body for each bank account (`server/packets/content.py:131`, `:162`), typed by the same `ReconciliationStateOut` (`server/packets/api.py:116`). So a name added to `reconciliation_body` or to `ReconciliationStateOut` would change what a new packet holds. By its spec `n1` leaves `BillActorOut` and a reconciliation's `by` whole, for that reason, and says that whoever comes to show a person from that reading sends the label under a type of its own. Tests: `server/ledger/tests/test_bank_api.py` holds the answer's nine keys (`:63-73`), a whole answer (`:155-228`), the three keys of `reconciliation` (`:263`), builds a `StoredReconciliation` by place with five values (`:438-444`), and holds that the reading writes nothing and sends one statement that names `journal_line` (`:615-640`). A second file holds that answer whole: `server/packets/tests/test_commands.py` builds what a packet's `bank_accounts` must be from the endpoint's answer for the month less three keys, `association`, `period` and the statement's `lines` (`_reconciliations`, `:120-138`, the three taken out at `:136`), and holds two packets' content equal to it (`:217-219`, `:339-341`). Every reconciliation whose `by` a test of the server reads is one the test made on books of its own: none reads who made the fixture's.
- **The Bank page** (`web/src/pages/Bank.tsx`). It asks the bank accounts, the periods and the reconciliation (`:483-538`) and reads no session. Under the sum, in `div.sum-verdict` (`:219-222`), `ReconciliationState` (`:120-149`) draws one of three states from `RECONCILIATION` of `web/src/states.ts:148-152`: "Not reconciled" and "Needs reconciling again" as amber pills on the paragraph, and "Reconciled" as a green pill with a second span, `reconciled-on`, "on" and the UTC day in words (`:140-147`). It names nobody. It opens on the latest closed month (`web/src/pages/TrialBalance.tsx`, `choosePeriod`). The page sends no command. `b1` left this page as it was: the six tabs and the row `div.table-tools` are the Statements page's and the Trial balance's.
- **Tests and browser files that write out the Bank page's words.** `web/src/pages/Bank.test.tsx`: its answer (`:100-143`), its `renderPage`, which gives the page no session (`:148-155`), "Reconciled" and "on Dec 1, 2026" (`:258-259`), and the element after "Reconciled" (`:878`). `web/src/look.test.tsx`: the page's whole text, with the lines "Reconciled", " ", "on Dec 1, 2026", "In balance" (`:1183-1186`), from an answer reconciled by the signed-in admin (`:1112-1116`). `web/src/pills.test.tsx:343-367`, `:397-416`, with the admin signed in and the system as the one who reconciled. `web/src/words.test.tsx:849-915`, `:1616-1636`. `web/src/times.test.tsx:290-293` holds that `Bank.tsx` contains `utcDay(reconciliation.reconciled_at)`. `web/src/styles.test.ts` lists the fifteen classes of the money pages twice (`:1141-1157`, `:1915-1931`) and holds four digests (`:1095-1120`). Browser files: `web/e2e/bank.spec.ts:104-105`, `:130-131`; `web/e2e/zz-money-pages.spec.ts`, which for both accounts of `assoc-001` for February 2025 holds one pill in `.sum-card .reconciliation-state` (`:450-453`), the text of `.sum-card .reconciled-on` to "on" and the day (`:463-465`), and at 390 by 844 a sum card that does not scroll (`:970-975`); `web/e2e/zz-monthly-list.spec.ts:1036-1052`, which follows the list's links to the Bank page and holds the one field the label "Month" finds there; `web/e2e/zz-look.spec.ts:190-194`, `:1168-1173`, `:1245-1249`, and its made-up month for `43` (`:1043-1153`); and `web/e2e-close/close-desk.spec.ts:321-322`.
- **A packet and its versions.** `BoardPacket` (`server/packets/models.py:27-72`, table `board_packet`): the month, `version` from 1, `note`, `content_version`, `content`, and `made_by_type` and `made_by_id`. `make_board_packet` allows `admin`, `manager` and `accountant` (`server/packets/commands/make_board_packet.py:54`) and gives the month's next version (`:93-97`). The table is append-only (`server/packets/migrations/0001_initial.py:71-76`), has the key `(company_id, id)` (`:171`) and is fenced (`:181`). The demo's packet is made by `manage.py make_packet` as the staff member the world assigns the association (`server/packets/management/commands/make_packet.py:37-81`).
- **The packets' readings** (`server/packets/api.py`). The list, `GET /api/associations/{association_id}/board-packets` (`:237-317`), answers `BoardPacketList` (`:73-80`): the association, the items and `drafts_to_decide`. An item is `BoardPacketItemOut` (`:60-70`): `id`, `period`, `version`, `has_note`, `made_at`, `made_by`. One packet, `GET /api/board-packets/{board_packet_id}` (`:320-376`), answers `BoardPacketOut` (`:189-204`). Tests: `server/packets/tests/test_api.py` holds the keys of a packet and of an item, in their order (`:44-57`, `:72`, `:80-82`), that the readings write nothing and read no journal (`:523-547`), and that the list sends as many statements with four drafts as with one (`:866-882`).
- **The Board packets page** (`web/src/pages/BoardPackets.tsx`). From the top (`:519-593`): the title; the line of links, "Drafted reports"; a line `p.waiting-note` for each month of `drafts_to_decide`; for the three roles the button "Make a packet" or, in its place, the form (`:596-623`); the table (`:138-211`), with a row for every closed month and "No packet yet" across four cells for a month with none (`:176-187`); and last, where a month is closed, the list of what boards commonly review, `BoardList` (`:584-590`). The table has five columns, Month, Version, Made, By and Note (`:164-170`). The form's heading, "Make a packet", is of level 2 (`:329`), and its field is labelled "Month" (`:330-331`). By monthly list rule 6 no other element of the page has a name that holds that word, since the browser tests find the field by its label: a name is a `label`'s text, an `aria-label` or a text an `aria-labelledby` points at, which is what `b1`'s own scan gathers, for the list's section alone (`web/src/pages/BoardPackets.test.tsx:1847-1886`). The first column's header, "Month", is a header and no label: it has its words for a name, as any header has, and a query by a label does not find it. The packet's form has "The result is not known." and a button "Try again" for a call with no answer (`:45`, `:367`). After a packet is made the page invalidates `WAITING_KEY` (`:285`). A packet's own page, `web/src/pages/BoardPacket.tsx`, draws its cover with "Prepared on" the UTC day and the maker (`:71`), the company's name from the session (`:73`, `:382`), "Reconciled on" a day "by" the one who reconciled, from the packet's own content (`:215-216`), and the button "Print" (`:374-377`). Under print media the links, the button and the newer-version line of a packet are not printed (`web/src/styles.css:3656`).
- **Tests and browser files that write out the packets' words.** `web/src/pages/BoardPackets.test.tsx`: an item (`:109-130`); the routes of the list's two reads, `listRoutes` (`:173-184`); the five columns (`:354`) and the rows (`:355-365`, `:1616-1627`); the cell "No packet yet" across four (`:1634-1637`); the buttons while a result is not known (`:920-926`); every button of the page with the form shut (`:1212`, `:1237`, `:2441-2443`); no button for a read-only member (`:688`, `:1255`, `:1581`); and that making a packet says that what waits has changed (`:1740-1793`). `web/src/words.test.tsx:1325-1360`. `web/src/pages/BoardPacket.test.tsx` and `web/src/pages/board-packet-v1.sample.json` hold one packet's page (packet rule 2). Browser files: `web/e2e/board-packet.spec.ts:387-396`, which reads four cells of each row by their place; `web/e2e/board-report.spec.ts:215-221`, which holds every cell of January's row; `zz-rows.spec.ts:298-308`, four rows and their first two cells, and `:664-675`; `zz-monthly-list.spec.ts:962-983`, `:1064-1082`, the list last on the page, the first row's second cell and its one link, and the label "Month"; `zz-waits-first.spec.ts:361-387`, the headings of level 2 and the one button "Cancel"; `zz-association-in-view.spec.ts:349-354`, `:554-559`, `zz-print.spec.ts:65-70`, `zz-navigation.spec.ts:176-181` and `zz-look.spec.ts:202-220`, which find the table by its name and press the first row's link; and `zz-look.spec.ts:1686-1711`, the made-up packets of `59`.
- **What finalizing stores.** `QuestionnaireAnswerSheet` (`server/agents/models.py:302-333`, table `questionnaire_answer_sheet`): the questionnaire, the month, `answers`, and `finalized_by_type` and `finalized_by_id` (`:320-321`); `created_at` is when it was finalized. `finalize_lender_questionnaire` allows `admin` and `manager` (`server/agents/commands/finalize_lender_questionnaire.py:133`), is closed to agents (`:136`) and finalizes a questionnaire once (`:161-165`). The table is append-only (`server/agents/migrations/0002_lender_questionnaire.py:85-94`), has the key `(company_id, id)` (`:351`) and is fenced (`:369`). The product sends nothing (`docs/specs/m4-6-lender-questionnaire.md:11`).
- **The sheet's reading and page.** `GET /api/lender-questionnaires/{questionnaire_id}` (`server/agents/api.py:738-858`) answers `answer_sheet` as `QuestionnaireSheetOut` (`:514-519`): `id`, `finalized_at`, `finalized_by` (`FinalizedByOut`, `:507-511`), `as_of` and `answers`, built at `:814-839`. The page (`web/src/pages/Questionnaires.tsx`) draws a finalized questionnaire as `div.answer-sheet` (`:982-1001`): the head, the line "Finalized", the UTC day in words, "by" and the person (`:986-992`), "Figures as of" (`:993-995`) and the answers; and after it the button "Print" (`:1002-1008`). An admin and a manager may finalize (`:85`). The pane stands only while the address names a questionnaire, and begins with the link "Close" (`:1473-1482`). A command that leaves the status as it was does not ask the list again (`:843-853`), and so does not invalidate `WAITING_KEY`, which the list's refresh does (`:1418-1423`). The page has its own words for a call with no answer, with the questionnaire fetched again and with that reading failing too, `UNKNOWN` and `UNKNOWN_NOT_FETCHED` (`:106-109`), and for a 403 and any other refusal, `NOT_ALLOWED` and `NOT_SAVED` (`:113-114`). The pane's heading, the lender's name, is of level 2 (`:953`). What prints: the filters, the list, the form, the link "Close" and the button are not printed, and the head, the two lines and the answers are (`web/src/styles.css:3705-3725`).
- **Tests and browser files that write out the sheet's words.** `web/src/pages/Questionnaires.test.tsx`: a sheet (`:205-220`); the buttons of a finalized questionnaire, "Print" alone, by role (`:483`, `:490`), for a manager (`:584`), for an admin (`:1274`, `:1507`, `:2002`) and for every role (`:1762`); the sheet's four `dd` (`:1740-1744`); and no button inside the sheet (`:1763`). `web/src/words.test.tsx:543-560`. Browser files: `web/e2e/lender-questionnaire.spec.ts`, which holds the buttons beside the sheet to "Print" alone (`:198`) and the four things that are not printed (`:58-66`); `zz-waits-first.spec.ts:290-312`, `:490-520`, the rows and their states and one questionnaire open on a telephone; and `zz-look.spec.ts:351-361`, which opens the questionnaire whose cell reads "Finalized".
- **Only a person.** A command that sets `agent_may_execute = False` (`server/actions/registry.py:81`) is never carried out for an agent: `execute` reads a stored `auto` as `suggest` (`server/actions/execute.py:141-152`), so an agent's call ends `proposed`, and `set_autonomy_level` refuses `auto` for it (`server/actions/commands/set_autonomy_level.py:63-64`). The system actor passes the permission step (`execute.py:290-291`). A handler that must have a person refuses any other caller by raising `CommandDenied`, which ends the call `denied_permission` with `forbidden` (`server/actions/registry.py:58-59`, `execute.py:171-172`): `approve_proposal` and `reject_proposal` do, through `deciding_staff_id` (`server/actions/commands/approve_proposal.py:46-51`), the portal's two commands do, through `staff_member_id` (`server/portal/commands/__init__.py:10-18`), and by its spec `i2`'s three do (I2-7). A replay of a stored result returns before anything else is checked and writes no audit entry (`:117-120`, `:264-286`).
- **How a command treats a day a person gives.** No command of the ledger refuses a day because it is in the future: `approve_vendor_bill` takes any `approved_on` that is not before the bill's own day (`server/ledger/commands/approve_vendor_bill.py:81-83`), and reads the database's date only when no day is given (`:43-49`). A day before the thing existed is refused by a comparison with a stored day: `approved_before_invoice` (`:82-83`) and `paid_before_approval` (`server/ledger/commands/pay_vendor_bill.py:141-142`). A day is an `IsoDate` (`server/actions/registry.py:208-225`).
- **What a call names** (`server/audit/things.py`; work rules 2 and 10). `RULES` gives each command one function (`:748-797`), asked twice, first for the rows it wants and then with the rows found; `_TABLES` gives each of thirteen tables one reader and one statement (`:365-379`); a decision's rule is its proposal's command's (`:742`); `NO_THING` lists `test_spend` alone (`:802`). A statement names a `bank_month`, the bank account's name and the month, with the target `bank` (`_a_statement`, `:461-479`); a packet a `packet`, its month and version, with the target `board-packet` (`_make_board_packet`, `:546-561`, which takes the month from the payload, since `_read_packets` reads the association and the version alone, `:346-352`); a questionnaire a `questionnaire`, the lender's name and the home, with the target `questionnaire` (`_a_questionnaire`, `:600-613`). An entry names nothing only where it ended `rejected_invalid` with `validation_error` (`server/audit/api.py:259-260`): an entry a handler refused with a code of its own, and one that was denied, name their thing. `server/work/tests/test_things.py` holds the table to every registered command and the four names written outside the action layer (`:152-178`), and holds an entry of every command of the table to its thing (`:801-1440`), made on books of its own: a reconciliation by the admin (`:1184`), a packet (`:1245`) and a finalized questionnaire (`:1330-1343`) among them.
- **The shell** (`web/src/shell/Shell.tsx`; look rule 4) asks two things: an association's header, and once `GET /api/work/waiting`, for the counts beside three links. A page whose command changes what waits invalidates `WAITING_KEY` of `web/src/shell/waiting.ts:20`. `stubFetch` of `web/src/test/helpers.tsx:69` leaves that request out of `seen()` and gives it in `seenAll()` (`:99-110`).
- **A page that reads who is signed in and asks nothing.** A vendor's page takes the person from the session the app holds, by `getQueryData` of `SESSION_KEY`, so that a test that draws it without a session meets no request more and no button (`web/src/pages/Vendor.tsx:1138-1142`; vendor record rule 10).
- **One table of states and one of phrases.** `web/src/states.ts`: a state is its words and its colour (`:22`), `STATES` names the tables (`:256-276`), and a word that is no state of one thing is a constant with no pill, as `UNPAID` (`:42`), `NOT_FINISHED` (`:50`), `IN_GOOD_STANDING` (`:207`) and `VENDOR_RECORD_WORDS` (`:218`) are. `web/src/states.test.ts` holds 59 states (`:209`) and scans the pages for a pill's class and for the table's words (`:362`, `:380`). `web/src/commands.ts` holds two phrases for every command, in the order of the names (`:46-218`). `web/src/commands.test.ts` holds 47 registered commands (`:276`), 51 names (`:312`, `:340`) and 51, 51 and 102 phrases (`:371-373`). `web/src/pages/AuditLog.test.tsx` writes out every command's proposed phrase, A to Z (`:103-155`), and holds 52 choices where the log's commands are answered with every name (`:276`). `web/src/words.test.tsx` holds 51 (`:110`, `:158`, `:198`), 102 (`:241`, `:254`) and 8 and 52 options (`:257`). `web/e2e/zz-words.spec.ts` holds every phrase of the log's first fifty entries to letters, apostrophes, spaces and hyphens (`:193-196`).
- **Days and times.** A day is written by `dayInWords` of `web/src/dates.ts`, a month by `monthInWords`, and the UTC day of a stored time is taken by `utcDay` of `web/src/pages/packetText.ts:45-47`. One file builds a calendar object, `web/src/times.tsx`. The reader's own day is `today()` of `web/src/today.ts` (look rule 12).
- **The latest migration of each app this piece meets.** `accounts/0002_staff_emails_taken`, which follows the one that gives `staff_user` the key `(company_id, id)` (`server/accounts/migrations/0001_initial.py:112`); `ledger/0007_year_end`; `packets/0001_initial`; `agents/0005_close_desk`; `vendors/0001_initial`. The apps are listed at `server/homeagent/settings.py:141-159`, `"vendors"` at `:156`. By their specs `i2` adds `agents/0006_inbox_next_step`, `w1` adds `agents/0007_questionnaire_return_by` and `ledger/0008_bill_due_day`, and `n1` adds `accounts/0003_staff_name`. This piece's migration depends on none of the four.
- **The fixture and the tests that list things one by one.** `build_company` of `server/conftest.py:239-805` makes one staff member, the admin, who reconciles (`:498`, a call whose result is not kept), makes the packet (`:589-597`) and finalizes the sheet (`:685-702`); its last commands are the vendors' three (`:742-775`). Five of its commands run as the system actor (`:431`, `:554`, `:683`, `:724`, `:740`), by `system_actor` of `server/ledger/tests/actors.py`, which the file imports (`:43`). The fixture's reconciliation is of the second association's one statement, of January 2025, and is still current after that association's year is closed (`server/work/tests/test_one_rule.py:347-354`). `server/accounts/tests/test_bootstrap.py` counts the companies and the staff a company's session sees (`_rows_for`, `:26-29`) and holds each of the fixture's two companies to one and one (`:174`, `:197`, `:198`). `server/tenancy/tests/test_fence.py` lists the fenced tables with the fixture's rows (`:23-156`), `staff_user` at 1 (`:25`), `command_result` at 49 and `audit_entry` at 51 (`:63-64`), and the references (`:159-271`), and holds every table that has a `company_id` to the list (`:443`). `server/world/tests/loading.py:115-186` lists what a load leaves. `server/ledger/tests/test_registry.py:131-144` lists the seven command packages.
- **Tests that truncate or delete from a table this piece's tables reference.** PostgreSQL refuses to truncate a table that another table references, before it asks any trigger, unless the other is named with it or `CASCADE` is given; and Django's ORM refuses to delete a row that a `PROTECT` reference names, before it asks the database. Three tests name one of the three parents so, each as the owner role or through the ORM: `server/ledger/tests/test_bank_tables.py`, the ORM's delete of the reconciliations (`:141-144`) and three truncates (`:249`, `:251`, `:252`); `server/agents/tests/test_lender_tables.py`, the ORM's delete of the sheets (`:181-186`) and two truncates (`:319`, `:320-326`); `server/packets/tests/test_tables.py`, the ORM's delete of the packets (`:96-98`) and two truncates (`:278`, `:280`). The same statements as the app role end "permission denied" before a reference is looked at (`test_bank_tables.py:128-130`, `test_lender_tables.py:162-167`, `test_tables.py:85-86`), and a truncate with `CASCADE` asks the named table's trigger first. No test of the server truncates or deletes from `staff_user`.
- **The demo.** `DEMO_STEPS` holds 61 steps (`server/world/demo.py:198-243`): the two months of `assoc-001` are reconciled at steps 5 and 8 (`:205`, `:208`), its packet is made at step 52 (`:217`), and the last two are the vendors' records (`:241-242`). Tests that count the steps: `server/world/tests/test_load_demo.py:56`, `test_demo_year_and_packet.py:69`, `test_vendor_records_demo.py:41`, `server/agents/tests/test_lender_demo.py:61`, `test_report_demo.py:51`, `test_runs_demo.py:37` and `test_close_demo.py:60`. `docs/hosting/railway.md:147` and `:207` quote 61, and its walk has fourteen lines (`:171-184`). `scripts/check_prod.sh` loads three times, the second load adding 28 audit entries and the third none (`:196-197`), and reads in the database one packet, eleven proposals that wait and no answer sheet (`:210-281`). For seed 1 at full scale the world assigns `assoc-001` the manager `staff-manager-1`, and every payment of that association dated in January and February 2025 is made by `staff-accountant-1`: 21 in January and 38 in February (`world.json`, `events.jsonl`). By `n1`'s spec those two are named "Dana Whitcombe" and "Rafael Ibarrola", and the admin "Morgan Ellery".
- **`make check` and the browser files.** The files of `web/e2e/` run one at a time in the order of their names (`web/playwright.config.ts:7-15`; `Makefile:54`). After the eleven that are not named `zz-…`, three packets of February 2025 and one of January 2025 of `assoc-001` exist, made by the first manager, and one questionnaire is finalized by that manager. Fourteen files named `zz-…` follow, and they issue no command. `zz-look.spec.ts` writes the photographs of `NAMES` (`:50-116`), in order, and its last test holds them (`:1869`). `web/src/closeDeskFiles.test.ts:44-49` fails a file of `web/e2e/` whose name holds "close" or whose text holds `close-desk`, `Approve and close` or `e2e-close`.
- **The gate's rules for a test** (`server/homeagent/tests/test_gate.py`): a marker `serial` stands under a comment that begins `# serial:`, and no file holds both a test that is rolled back and one that commits. A skipped test fails the gate by its count.

**Already built, and so not asked for here.** The first draft of this spec asked for five things the four pieces have since built.

- A page reads who is signed in from the session the app holds and asks nothing (`v2`), so the Bank page's test helper is not changed.
- A form stands behind a button and opens in place (`u4`; look rule 14).
- The filter **Action** holds the commands the log holds and the browser file counts its choices from that reading (`u5`; `web/e2e/zz-words.spec.ts:216-227`), so that file is not changed.
- The Board packets page lists every closed month and says when a draft waits (`u5`), and ends in the list of what boards commonly review (`b1`).
- Words that are no state of one thing stand in `web/src/states.ts` as constants with no pill (`u4`, `v2`).

## Proposed Change

### 1. Tables

A new app, `server/signoffs/`, added to `INSTALLED_APPS` after `"vendors"` (`server/homeagent/settings.py:156`). It holds four tables and `server/signoffs/migrations/0001_initial.py`, the app's first migration, so its number follows no other. The founder allows this one migration, as written here.

Each table has `id` (uuid, by `UUID7`), `created_at` and `company_id`, as `board_packet` has them. Every reference is `PROTECT`. A row names the person who recorded it by a reference to `staff_user`, which is never null: only a person records one of these, so no column holds an actor's type.

**`reconciliation_review`** (`ReconciliationReview`): a person reviewed a reconciliation.

| Column | Type | Rule |
|---|---|---|
| `reconciliation_id` | uuid | same-company reference to `bank_reconciliation`. One review for a reconciliation |
| `reviewed_by_id` | uuid | same-company reference to `staff_user`. Not the person who reconciled |

It holds no day and no text. Its day is the UTC day of `created_at`. Its association is its reconciliation's.

**`packet_delivery`** (`PacketDelivery`): a version of a packet was given to the board.

| Column | Type | Rule |
|---|---|---|
| `packet_id` | uuid | same-company reference to `board_packet` |
| `given_on` | date | the day it was given |
| `method` | text | one of `email`, `meeting`, `portal`, `paper` |
| `given_to` | text | 1 to 200 characters |
| `recorded_by_id` | uuid | same-company reference to `staff_user` |

**`packet_ratification`** (`PacketRatification`): the board's review of a version was ratified.

| Column | Type | Rule |
|---|---|---|
| `packet_id` | uuid | same-company reference to `board_packet` |
| `ratified_on` | date | the day of the meeting |
| `recorded_by_id` | uuid | same-company reference to `staff_user` |

**`answer_sheet_delivery`** (`AnswerSheetDelivery`): an answer sheet was sent to the lender.

| Column | Type | Rule |
|---|---|---|
| `answer_sheet_id` | uuid | same-company reference to `questionnaire_answer_sheet` |
| `sent_on` | date | the day it was sent |
| `method` | text | one of `email`, `lender_portal`, `fax`, `mail` |
| `sent_to` | text | 1 to 200 characters |
| `recorded_by_id` | uuid | same-company reference to `staff_user` |

No table has a unique key beyond its own but the review's: a later row of a packet or of a sheet is a new row. No index is added beyond the one Django gives each reference. No table of another app gains a column, and no row that exists is changed.

**The migration, in full.** It depends on four migrations that are on `main`, which between them give each parent its table and its key `(company_id, id)`, and on nothing `i2`, `w1` or `n1` adds.

```python
"""The four records of who checked and what was sent
(docs/specs/r1-who-checked-and-what-was-sent.md)."""

import django.db.models.deletion
import django.db.models.functions.datetime
import django.db.models.functions.uuid
from django.db import migrations, models

from tenancy.rls import company_unique, enable_rls, same_company_fk

SIGNOFF_TABLES = (
    "reconciliation_review",
    "packet_delivery",
    "packet_ratification",
    "answer_sheet_delivery",
)

# Checks Django's constraint classes do not express plainly: the text that
# says whom something was given or sent to is 1 to 200 characters.
CHECKS_SQL = """
ALTER TABLE packet_delivery ADD CONSTRAINT packet_delivery_given_to_check
  CHECK (char_length(given_to) BETWEEN 1 AND 200);
ALTER TABLE answer_sheet_delivery
  ADD CONSTRAINT answer_sheet_delivery_sent_to_check
  CHECK (char_length(sent_to) BETWEEN 1 AND 200);
"""
CHECKS_REVERSE_SQL = """
ALTER TABLE answer_sheet_delivery
  DROP CONSTRAINT answer_sheet_delivery_sent_to_check;
ALTER TABLE packet_delivery DROP CONSTRAINT packet_delivery_given_to_check;
"""

# The reviewer is not the person who reconciled. The rule is the
# database's as well as the command's. The reconciliation is read through
# the fence, and with no lock: a reconciliation is never changed.
NOT_THE_RECONCILER_SQL = """
CREATE FUNCTION reconciliation_review_not_the_reconciler() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
  IF EXISTS (
    SELECT 1 FROM bank_reconciliation
    WHERE id = NEW.reconciliation_id
      AND reconciled_by_type = 'staff'
      AND reconciled_by_id = NEW.reviewed_by_id
  ) THEN
    RAISE EXCEPTION
      'reconciliation_review needs a reviewer who did not reconcile';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER reconciliation_review_not_the_reconciler
  BEFORE INSERT ON reconciliation_review
  FOR EACH ROW EXECUTE FUNCTION reconciliation_review_not_the_reconciler();
"""
NOT_THE_RECONCILER_REVERSE_SQL = """
DROP TRIGGER reconciliation_review_not_the_reconciler ON reconciliation_review;
DROP FUNCTION reconciliation_review_not_the_reconciler();
"""

# All four tables are append-only, for every role, the owner role included,
# by a function of this migration's own, as the vendors' records' is.
APPEND_ONLY_SQL = """
CREATE FUNCTION signoffs_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
""" + "".join(
    f"""
CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table}
  FOR EACH ROW EXECUTE FUNCTION signoffs_append_only();
CREATE TRIGGER {table}_no_truncate BEFORE TRUNCATE ON {table}
  FOR EACH STATEMENT EXECUTE FUNCTION signoffs_append_only();
"""
    for table in SIGNOFF_TABLES
)
APPEND_ONLY_REVERSE_SQL = (
    "".join(
        f"""
DROP TRIGGER {table}_no_truncate ON {table};
DROP TRIGGER {table}_immutable ON {table};
"""
        for table in reversed(SIGNOFF_TABLES)
    )
    + """
DROP FUNCTION signoffs_append_only();
"""
)

# db/privileges.sql gives the app role SELECT, INSERT, UPDATE and DELETE on
# every new table. What is left after this: SELECT and INSERT on all four.
GRANTS_SQL = f"""
REVOKE UPDATE, DELETE, TRUNCATE ON {", ".join(SIGNOFF_TABLES)} FROM homeagent_app;
"""
GRANTS_REVERSE_SQL = f"""
GRANT UPDATE, DELETE ON {", ".join(SIGNOFF_TABLES)} TO homeagent_app;
"""

PROTECT = django.db.models.deletion.PROTECT


def _id() -> models.UUIDField:
    return models.UUIDField(
        db_default=django.db.models.functions.uuid.UUID7(),
        primary_key=True,
        serialize=False,
    )


def _created_at() -> models.DateTimeField:
    return models.DateTimeField(db_default=django.db.models.functions.datetime.Now())


class Migration(migrations.Migration):
    initial = True

    dependencies = (
        ("accounts", "0002_staff_emails_taken"),
        ("agents", "0002_lender_questionnaire"),
        ("ledger", "0005_bank"),
        ("packets", "0001_initial"),
    )

    operations = (
        migrations.CreateModel(
            name="ReconciliationReview",
            fields=[
                ("id", _id()),
                ("created_at", _created_at()),
                ("company", models.ForeignKey(on_delete=PROTECT, to="accounts.company")),
                (
                    "reconciliation",
                    models.ForeignKey(on_delete=PROTECT, to="ledger.bankreconciliation"),
                ),
                (
                    "reviewed_by",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={
                "db_table": "reconciliation_review",
                "constraints": [
                    models.UniqueConstraint(
                        fields=("company", "reconciliation"),
                        name="reconciliation_review_reconciliation_uniq",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PacketDelivery",
            fields=[
                ("id", _id()),
                ("created_at", _created_at()),
                ("given_on", models.DateField()),
                ("method", models.TextField()),
                ("given_to", models.TextField()),
                ("company", models.ForeignKey(on_delete=PROTECT, to="accounts.company")),
                ("packet", models.ForeignKey(on_delete=PROTECT, to="packets.boardpacket")),
                (
                    "recorded_by",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={
                "db_table": "packet_delivery",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("method__in", ["email", "meeting", "portal", "paper"])
                        ),
                        name="packet_delivery_method_check",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PacketRatification",
            fields=[
                ("id", _id()),
                ("created_at", _created_at()),
                ("ratified_on", models.DateField()),
                ("company", models.ForeignKey(on_delete=PROTECT, to="accounts.company")),
                ("packet", models.ForeignKey(on_delete=PROTECT, to="packets.boardpacket")),
                (
                    "recorded_by",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={"db_table": "packet_ratification"},
        ),
        migrations.CreateModel(
            name="AnswerSheetDelivery",
            fields=[
                ("id", _id()),
                ("created_at", _created_at()),
                ("sent_on", models.DateField()),
                ("method", models.TextField()),
                ("sent_to", models.TextField()),
                (
                    "answer_sheet",
                    models.ForeignKey(
                        on_delete=PROTECT, to="agents.questionnaireanswersheet"
                    ),
                ),
                ("company", models.ForeignKey(on_delete=PROTECT, to="accounts.company")),
                (
                    "recorded_by",
                    models.ForeignKey(on_delete=PROTECT, to="accounts.staffuser"),
                ),
            ],
            options={
                "db_table": "answer_sheet_delivery",
                "constraints": [
                    models.CheckConstraint(
                        condition=models.Q(
                            ("method__in", ["email", "lender_portal", "fax", "mail"])
                        ),
                        name="answer_sheet_delivery_method_check",
                    ),
                ],
            },
        ),
        *(op for table in SIGNOFF_TABLES for op in company_unique(table)),
        *same_company_fk(
            "reconciliation_review", "reconciliation_id", "bank_reconciliation"
        ),
        *same_company_fk("reconciliation_review", "reviewed_by_id", "staff_user"),
        *same_company_fk("packet_delivery", "packet_id", "board_packet"),
        *same_company_fk("packet_delivery", "recorded_by_id", "staff_user"),
        *same_company_fk("packet_ratification", "packet_id", "board_packet"),
        *same_company_fk("packet_ratification", "recorded_by_id", "staff_user"),
        *same_company_fk(
            "answer_sheet_delivery", "answer_sheet_id", "questionnaire_answer_sheet"
        ),
        *same_company_fk("answer_sheet_delivery", "recorded_by_id", "staff_user"),
        migrations.RunSQL(sql=CHECKS_SQL, reverse_sql=CHECKS_REVERSE_SQL),
        migrations.RunSQL(
            sql=NOT_THE_RECONCILER_SQL, reverse_sql=NOT_THE_RECONCILER_REVERSE_SQL
        ),
        migrations.RunSQL(sql=APPEND_ONLY_SQL, reverse_sql=APPEND_ONLY_REVERSE_SQL),
        migrations.RunSQL(sql=GRANTS_SQL, reverse_sql=GRANTS_REVERSE_SQL),
        *(op for table in SIGNOFF_TABLES for op in enable_rls(table)),
    )
```

Each of the four parents has the key the references point at: `bank_reconciliation` (`server/ledger/migrations/0005_bank.py:519`), `board_packet` (`server/packets/migrations/0001_initial.py:171`), `questionnaire_answer_sheet` (`server/agents/migrations/0002_lender_questionnaire.py:351`) and `staff_user` (`server/accounts/migrations/0001_initial.py:112`). The order of a model's fields, and whether the two small functions are written out, is Django's and the formatter's to settle: the build runs `makemigrations --check`, which must find nothing to add, and applies the migration, reverses it and applies it again on a test database built from nothing. What the migration does is as written here: the four tables, the two checks of Django, the review's unique key, the four keys `(company_id, id)`, the eight same-company references, the two checks of the database, the trigger that refuses the reconciler, the append-only triggers, the grants and the forced fence. If the build finds it needs anything else in that file, it stops and reports.

**What the references do to three tests that exist.** From this migration on, `bank_reconciliation`, `board_packet` and `questionnaire_answer_sheet` are each referenced by a table of this piece. So the owner role's plain `TRUNCATE` of one of them is refused by PostgreSQL before any trigger is asked, and the ORM's delete of the fixture's row of one is refused by Django before the database is asked. "Rules for this piece", 4, gives the edits to the three tests that hold either.

### 2. Commands

Four commands, in `server/signoffs/commands/`, registered when the app is ready, as the packets' one is (`server/packets/apps.py:11-13`). None sets `moves_money`.

**Only a person: how the registry holds it.** Each of the four sets `agent_may_execute = False`. So an agent's call ends `proposed` whatever level is set, a stored `auto` is read as `suggest`, and `set_autonomy_level` refuses `auto` for it. `server/actions/registry.py` and `server/actions/execute.py` are not changed. The system actor passes the permission step for every command, so each handler refuses a caller that is no staff member before it reads anything, as `main` and `i2` refuse one: it raises `CommandDenied`, and the call ends `denied_permission` with `forbidden`. One function of `server/signoffs/commands/__init__.py` gives the caller's id or raises, as `staff_member_id` of `server/portal/commands/__init__.py:10-18` does, and the four handlers call it first. No error code is added for it. When a staff member approves an agent's proposal of one of the four, the handler runs with that member as the caller, and the row names that member.

| Command | Who may call | Payload | Result |
|---|---|---|---|
| `review_bank_reconciliation` | `admin`, `manager`, `accountant` | `reconciliation_id` | `review_id` |
| `record_packet_given` | `admin`, `manager`, `accountant`, as `make_board_packet` | `board_packet_id`, `given_on` (`IsoDate`), `method` (one of the four), `given_to` (`Text`) | `delivery_id` |
| `record_packet_ratified` | the same three | `board_packet_id`, `ratified_on` (`IsoDate`) | `ratification_id` |
| `record_answer_sheet_sent` | `admin`, `manager`, as `finalize_lender_questionnaire` | `answer_sheet_id`, `sent_on` (`IsoDate`), `method` (one of the four), `sent_to` (`Text`) | `delivery_id` |

Each names its one row in `references`, so another company's row and a row that does not exist end `not_found`. `association_of` gives the association of the reconciliation, of the packet, or of the sheet's questionnaire.

**`review_bank_reconciliation`.** The handler, in this order:

1. A caller that is no staff member: `CommandDenied`, so the call ends `denied_permission`.
2. It locks the association, with the no-key lock every command that matches takes (`server/ledger/commands/reconcile_bank_account.py:62-64`), so that no reconciliation is added while it reads.
3. The reconciliation is not the latest of its statement, by `id`: `superseded`.
4. Its four stored figures are not the books' now: `not_current`. The handler asks `reconciliation_is_current` of `server/ledger/status.py` with what `figures` of `server/ledger/bank.py` gives for the statement's cash account as of the month's last day, as the Bank reading does, and works nothing out a second time (work rule 2).
5. The caller is the person who reconciled, which is so when the reconciliation's `reconciled_by_type` is `staff` and its `reconciled_by_id` is the caller's id: `same_person`, the code `pay_vendor_bill` has for the same thing. Both are compared, here and in the trigger: `bank_reconciliation` holds an agent's id under the type `agent` and checks only that the system has none (`server/ledger/migrations/0005_bank.py:98-100`), so an id alone does not say that a person reconciled.
6. The reconciliation has a review: `already_reviewed`.
7. It inserts the review, with the caller as `reviewed_by`.

A reconciliation the system or an agent made has no person to refuse, so any person of the three roles may review it. Whether the caller paid a bill is not looked at. The command reads the books and writes one row of its own table: it posts nothing, and no table of the ledger changes.

**`record_packet_given`** and **`record_packet_ratified`.** The handler refuses a caller that is no staff member, as above, and a day before the packet was made (`given_before_made`, `ratified_before_made`), and inserts the row. The day a packet was made is the UTC day of its `created_at`, the day the Board packets page shows under **Made**. Any version may be named, the latest or an earlier one: a board may hold an earlier version. Nothing is locked, and neither command reads the other's table.

**`record_answer_sheet_sent`.** The handler refuses a caller that is no staff member, as above, and a day before the sheet was finalized (`sent_before_finalized`), the UTC day of the sheet's `created_at`, and inserts the row. A questionnaire that is not finalized has no sheet to name.

**The days.** The three commands do as the ledger's commands do with a day a person gives. A day that is no day ends `validation_error`. A day before the thing existed is refused, by a comparison with a stored day, as `approved_before_invoice` and `paid_before_approval` are. A day in the future is accepted, as `approve_vendor_bill` accepts one. No handler reads a clock, not the database's either.

Error codes added: `superseded`, `not_current`, `already_reviewed`, `given_before_made`, `ratified_before_made` and `sent_before_finalized`. `same_person` and `forbidden` exist. `web/openapi.json`, `web/src/api/schema.d.ts` and `web/src/api/commands.typecheck.ts` gain the four commands.

**The phrases** (look rule 11). Four rows in `web/src/commands.ts`, in the order of the names: `record_answer_sheet_sent` before `record_bank_item`, `record_packet_given` and `record_packet_ratified` after `record_owner_payment`, and `review_bank_reconciliation` after `reverse_journal_entry`.

| Name | Proposed | Done |
|---|---|---|
| `record_answer_sheet_sent` | Record an answer sheet sent | Recorded an answer sheet sent |
| `record_packet_given` | Record a packet given to the board | Recorded a packet given to the board |
| `record_packet_ratified` | Record a board's ratification | Recorded a board's ratification |
| `review_bank_reconciliation` | Review a bank reconciliation | Reviewed a bank reconciliation |

Each holds letters, spaces and an apostrophe and nothing else, as `web/e2e/zz-words.spec.ts:194` asks of every phrase the log shows.

**What a call names** (work rules 2 and 10). Every command needs its rule in `server/audit/things.py`, and a test holds the table to the registry. The four get three rules, each one function that is asked twice and reads no row for itself:

| Command | Kind | Values, and where they are read | Target, and where it leads |
|---|---|---|---|
| `review_bank_reconciliation` | `bank_month` | the reconciliation of `reconciliation_id`, read: its statement's bank account's `name`, and its statement's month as `period` | `bank`: the reconciliation's association, that bank account and that month. The Bank page of that account and month |
| `record_packet_given`, `record_packet_ratified` | `packet` | the packet of `board_packet_id`, read: its month as `period` and its `version` | `board-packet`: the packet's association and the packet. The packet's own page |
| `record_answer_sheet_sent` | `questionnaire` | the answer sheet of `answer_sheet_id`, read: its questionnaire's lender as `name` and that questionnaire's home as `home` | `questionnaire`: the sheet's questionnaire. The opened questionnaire |

- `_TABLES` gains two readers, each one statement for any number of calls, with what they need read by a join: the reconciliations, with the bank account's name and id, the association and the month's first day; and the answer sheets, with the questionnaire's id, its lender's name and its home's label. `_read_packets` reads the month's first day beside the association and the version, and `_make_board_packet`, which takes its month from the payload, is as it is but for the row it unpacks. The module's docstring names the two tables more.
- A reconciliation, a packet or a sheet that is not found inside the fence leaves the thing with its kind alone, which is then not sent, and a target holds only ids of rows that were read (work rule 7).
- No kind and no page is added, so `ThingOut`, `web/src/things.tsx`, `addressOf` of `web/src/pages/Work.tsx` and the names of a work item are as they are. An entry of the log then reads "Reviewed a bank reconciliation" and "Operating account · January 2025", a link to that month of that account, as the entry of the reconciliation itself reads. Two entries of one thing read alike (work rule 10), and are told apart by their phrase.
- A proposal of one of the four, which no agent of the product makes, reads on Work as its entries read in the log.

**A file.** None of these records goes into one of the seven files of `b1`: each of those is a table of the books, and `web/src/pages/reportCsv.ts` is not changed. The Audit log's file of `n1` holds an entry of one of the four as it holds any entry, and nothing is added to it.

### 3. Which row stands: one rule

`server/signoffs/standing.py` is the one place. Of the deliveries of one packet, of the ratifications of one packet and of the deliveries of one answer sheet, the row recorded last stands. The row recorded last is the one with the greatest `id`: an id is time-ordered, and no `created_at` is read for it. So a wrong row is put right by recording the right one after it, which then stands, whatever the two days are. The earlier rows are still shown, each marked as an earlier record.

The module gives one function for rows in a list and the same order for a statement, `ORDER BY id DESC`. Every reading of part 4 asks it there. A review needs no such rule: a reconciliation has one review or none.

### 4. The readings

Three readings are widened. Each still needs a staff session and no role, runs inside the company's fence, writes nothing and reads no clock: not `date.today`, not `timezone.now`, not `CURRENT_DATE`, not `now()`. What each adds is built in `server/signoffs/reading.py`, which the three API modules call.

**A person is sent by the label of `n1`'s one rule.** Each person of this piece is an `ActorOut` of `server/audit/api.py`: `type`, `id` and `label`. The label is what `staff_labels` gives the staff member's id, which is `staff_label`: the name where one is set, and the email where none is. The reading reaches the rule through that module at the time it is asked, as `n1` asks of every reading, so that a test can put a function in the place of `staff_label` and see every label follow it. Nothing this piece adds to a reading holds an email address or a name `email`, and no page works a label out. What the three readings held before is as it was: a reconciliation's `by` keeps its `email`, and so does `w1`'s `contact`. Of `n1`'s list of the answers that carry a label, these are this piece's, each new:

| Answer | The person |
|---|---|
| the Bank reading's `review.reconciled_by` | who reconciled: a staff member with a label, an agent or the system with none |
| the Bank reading's `review.reviewed_by` | who reviewed: always a staff member |
| `recorded_by` of a packet's delivery and of its ratification | who recorded it: always a staff member |
| `recorded_by` of an answer sheet's delivery | who recorded it: always a staff member |

The preparer of a sheet is `answer_sheet.finalized_by`, which `n1` has made an `ActorOut`. A reconciliation's `by` and a packet's saved content keep the email, as `n1` leaves them.

**`GET /api/bank-accounts/{bank_account_id}/reconciliation`** gains one name beside the nine it has, `review`:

| Value | When |
|---|---|
| null | the statement has no reconciliation, or the month has no statement |
| `{reconciliation_id, reconciled_by, reviewed_at, reviewed_by, reviewer_payments}` | otherwise |

- `reconciliation_id` is the id of the statement's latest reconciliation: what a review names.
- `reconciled_by` is the one who made that reconciliation, read from its row.
- `reviewed_at` is the time the review was recorded, written as `reconciled_at` is, and `reviewed_by` the person. Both are null where that reconciliation has no review.
- `reviewer_payments` is how many payments of the account's association, dated in the month, the reviewer made: the rows of `vendor_payment` of that association whose `paid_date` is from the month's first day to its last, whose `paid_by_type` is `staff` and whose `paid_by_id` is the reviewer's. It counts every payment of the association, from either cash account. It is worked out when the reading is asked and stored nowhere. Null where there is no review.

The name is set by the endpoint, after `build_reconciliation`. `reconciliation_body` and `ReconciliationStateOut` are not changed, so a packet made after this piece holds, for each bank account, exactly what a packet holds today (packet rules 1 and 2). `StoredReconciliation` gains the reconciliation's `id` as a last name with a default, so that the existing test that builds one by place is not changed. The reading sends at most three statements more: one for the review, one for the labels, one for the count. None names `journal_line`.

**`GET /api/associations/{association_id}/board-packets`**. Each item gains two lists after its six names, each with the row recorded last first, so that the first one stands:

| Name | An entry |
|---|---|
| `deliveries` | `id`, `given_on`, `method`, `given_to`, `recorded_by`, `recorded_at` |
| `ratifications` | `id`, `ratified_on`, `recorded_by`, `recorded_at` |

`recorded_at` is the time the row was stored, its `created_at`, written as the item's `made_at` is. It is sent so that the page can say on which day a record was typed: a record typed months after the day it names does not read like one typed that day. No order comes from it: which row stands is by the id (part 3).

The list sends at most three statements more, the same number for one packet and for thirty. `drafts_to_decide` is as it is. `GET /api/board-packets/{board_packet_id}` is not changed: one packet is answered as it was saved, and holds neither list.

**`GET /api/lender-questionnaires/{questionnaire_id}`**. `answer_sheet`, where there is one, gains:

| Name | What it is |
|---|---|
| `company_name` | the management company's name, read when the sheet is opened |
| `deliveries` | the row recorded last first: `id`, `sent_on`, `method`, `sent_to`, `recorded_by`, `recorded_at`, the last as a packet's entry has it |

The stored sheet is read and not changed. A questionnaire with no sheet is answered as today, and `w1`'s `return_by` and `contact` are as they are. The list of the questionnaires is not changed.

### 5. The fixture

`build_company` of `server/conftest.py` changes in one call it has and gains four commands, after the commands it then ends with, which by their specs are `w1`'s one after `i2`'s three. It gains no staff member.

- **The one call that changes.** The fixture's statement is reconciled by the system actor: the call of `reconcile_bank_account` (`:498`) is handed `system_actor(company_id)` where it is handed the admin, and keeps its result, the reconciliation's id. The fixture runs five commands so already, and the replayed world reconciles so. The reconciliation's row then holds the type `system` and no id.
- `review_bank_reconciliation`, as the admin, for that reconciliation: where the system reconciled, any person of the three roles may review.
- `record_packet_given`, as the admin, for the fixture's packet: given on the UTC day the packet was made, read from its row, by `email`, to "The board".
- `record_packet_ratified`, as the admin, for that packet, on the same day.
- `record_answer_sheet_sent`, as the admin, for the fixture's sheet: sent on the UTC day it was finalized, read from its row, by `email`, to "Larkmoor Home Loans".

`CompanyData` gains `reconciliation_id`, `review_id`, `packet_delivery_id`, `packet_ratification_id` and `sheet_delivery_id`. So each fenced table holds a row for each company, which `server/actions/tests/test_api.py:169-170` asks of every fenced table: the fixture then runs 57 commands that leave 59 audit entries, and holds one staff member, as before. The counts the fixture's tests hold rise as "Rules for this piece", 4, lists.

**Why this way, and not a second staff member.** A review needs a reviewer who did not reconcile, and the fixture has one person. The other way gives the fixture a second staff member, as this spec's earlier draft did. It was weighed against every test of the server, searched for a count or a list of the fixture's staff, of its commands and of its audit entries.

| | The system reconciles, the admin reviews | A second staff member reviews |
|---|---|---|
| The fixture | one word of one call, and four commands | a staff member, with its password's hash for each company in every test that uses the fixture, and four commands |
| Tests that count the fixture's staff | none changes | `server/accounts/tests/test_bootstrap.py:174`, `:197`, `:198`, and `server/tenancy/tests/test_fence.py:25` |
| The fixture's audit entries | four more | five more, one of them `create_staff`'s, and a new actor in the fixture's log |
| `n1`'s tests of `GET /api/staff` and of `GET /api/audit/actors` (N1-7, N1-11, N1-24) | meet the staff and the actors they were written for | meet one staff member and one actor more in each company |
| What depends on who made the fixture's reconciliation | nothing on `main` at `fe54147`, and rule 4 says what is done where a test `n1` adds does: no test reads its `by` or its row's actor. `test_bank_api.py:574-586` and `server/work/tests/test_one_rule.py:346-354` read its figures and whether it is current, the fixture's packet is read for its summary, its version and its note (`server/packets/tests/test_commands.py:409-414`, `test_api.py:273-276`, `:372-378`, `:407-421`), and the test that holds an entry naming the fixture's statement to its thing reads the bank account's name and the month (`server/work/tests/test_things.py:667-674`) | nothing |

So the first is the smaller: it changes no existing test for the staff, and leaves the fixture's people and its log's actors as every piece before this one met them. What it costs is stated in "Known limits": the fixture's packet then holds a reconciliation by the system, and a test that wants a person's reconciliation makes one on books of its own, as every such test does today.

### 6. The Bank page

`web/src/pages/Bank.tsx`. The page asks what it asks today and nothing more. It reads who is signed in from the session the app holds, by `getQueryData` of `SESSION_KEY`, as a vendor's page does (`web/src/pages/Vendor.tsx:1138-1142`): a page drawn without a session offers no button, and its tests need none. Nothing the server sends is set as HTML. Every word of the part is written by the money page rules: a day by `dayInWords`, the UTC day of a time by `utcDay`, a month by `monthInWords`, and no time of day (rule 5). The count of the reviewer's payments is a count and no amount, so neither `tableCents` nor `figureCents` writes it.

**Who reconciled.** Where the month is "Reconciled", the paragraph gains a third span after the day, `reconciled-by`: "by" and what `makerText` of `web/src/pages/packetText.ts` gives `review.reconciled_by`, the label, "The system" or "An agent", as `n1` has that function. The pill and the span `reconciled-on` are as they are, and `Bank.tsx` keeps the words `utcDay(reconciliation.reconciled_at)`. The two other states, "Not reconciled" and "Needs reconciling again", name nobody and show nothing of a review: such a reconciliation does not count.

**The review.** Under `div.sum-verdict`, inside the sum's card, stands `div.review`, drawn only where the month is "Reconciled":

| Part | What it shows |
|---|---|
| The line, `p.review-line` | "Not reviewed", as plain words. Or "Reviewed by", the reviewer's label, "on" and the UTC day of `reviewed_at` in words |
| The reviewer's payments, `p.review-payments`, where there is a review | "The reviewer made 21 payments of this association dated in January 2025." With one: "1 payment". With none: "The reviewer made no payment of this association dated in January 2025." The number is `reviewer_payments` |
| For the person who reconciled, where there is no review | "You reconciled this account. Another person records the review." |
| For an admin, a manager or an accountant who did not reconcile, where there is no review | a button, "Record my review" |

A read-only member sees the lines and no button. The person who reconciled is the signed-in person where `review.reconciled_by` is a staff member with that person's id.

The last two rows, the confirmation and the line that follows an answer stand in one element, `div.review-action`, the last child of `div.review`. It speaks to the person who is signed in, so nothing of it is printed (part 12). It is not drawn where it would hold nothing: for a read-only member, for nobody signed in, and where a review is there and no answer has just come.

**Recording.** Nothing is recorded by one press, since a review cannot be taken back. The button opens a confirmation in its place, `div.review-confirm` (look rule 14): "Record that you reviewed this reconciliation? A review cannot be changed or taken back.", with "Record review" and "Cancel". The keyboard's place goes to "Record review" when it opens and back to the button when it is cancelled. Cancel sends nothing. "Record review" sends `review_bank_reconciliation` with the answer's `reconciliation_id`, under `keyFor` for the user, the command and that id. While it sends, both buttons are disabled. When it is carried out the reconciliation is read again and a line says "Review recorded." When it is not, the confirmation closes and one line says why, as an alert:

| Answer | Words |
|---|---|
| 403 | Your role cannot do this. |
| `same_person` | You reconciled this account. Another person records the review. |
| `already_reviewed` | This reconciliation is already reviewed. |
| `superseded`, `not_current` | The account was reconciled again, or the books have moved. The page has been read again. |
| any other refusal | Could not record the review. Try again. |
| no answer | The result is not known. The page has been read again. |

Where the reading after no answer fails too, the page shows its own failure in the place of its content, "Could not load the reconciliation." with its button "Try again", as it does on `main` for any reading in error (`web/src/pages/Bank.tsx:568-570`, `:650-658`), and no line of this piece is drawn there: this piece does not change how the page treats a reading in error.

After every answer but a 403 the reconciliation is read again. The server decides; the page only chooses who is offered the button.

**Nothing that waits changes.** A review is no kind of work, so the page does not invalidate `WAITING_KEY`, and the count beside the side links is not asked again. No month is closed or opened, so the header's key is not invalidated either.

### 7. The Board packets page

`web/src/pages/BoardPackets.tsx`. The page asks what it asks today. A packet's own page, `BoardPacket.tsx`, is not changed and shows neither record, on a screen or on paper.

**The page's order is as it is** (monthly list rule 6): the title, the line of links, a line for each drafted report that waits, the button "Make a packet" or its form, the table with a row for every closed month, and the list of what boards commonly review, last. Everything this piece adds stands in the table's own card.

**Two columns.** The table gains **Given to the board** and **Ratified** after **Note**, for every reader.

| Cell | With a record | With none |
|---|---|---|
| Given to the board | three lines, each a block of its own: the day in words; how and to whom, "By email, to The five directors"; and "Recorded by", the label, "on" and the UTC day of `recorded_at` in words, taken with `utcDay` as the day under **Made** is | "Not given" |
| Ratified | two lines: the day of the meeting in words; and "Recorded by", the label, "on" and the UTC day of `recorded_at` | "Not ratified" |

The record shown is the one that stands. Under it, each earlier row of that packet is one quiet line: "Earlier record:" and the same facts in one sentence, the day it was recorded among them. The text of **to whom** is shown as text. The row of a closed month with no packet keeps its two cells, and "No packet yet" spans six where it spanned four.

**The page says that a record is a person's word.** In the table's card, under the table and above an open form, stands one line, `p.signoff-note`, for every reader: "What stands under Given to the board and under Ratified is what the person named recorded here. The product sent nothing to the board." It is plain words in the quiet colour of the list's own note, no pill and no alert, and it is a constant of the page. It is drawn wherever the table is.

**A column widens nothing** (look rule 15). The two cells wrap their words, and nothing in them is held on one line. At 1440 by 960 the table is no wider than its card, also with a **to whom** of 200 characters that stands and with the same text under it as an earlier record, and a row's buttons stay in view. The browser file holds exactly that (part 11, test 2); a label of 100 characters is not tried in a browser.

**The buttons.** For an admin, a manager and an accountant each of a packet's two cells holds, under its record, a button: "Record given" and "Record ratified". Each stands on `--surface` with a border and words in `--primary` (look rule 5). Every row's buttons read alike, so each is named for its packet by an `aria-label`, as a bill's box is named for its bill (`web/src/pages/Bills.tsx:1028`): its words, a comma and the packet as the form names it, "Record given, February 2025, version 3". A read-only member has none.

**The form** (look rule 14). A button opens its form in place: in the table's card, under the table and its line, `form.signoff-form`. The keyboard's place goes to its first field when it opens and back to the row's button when it closes. One form of the page is open at a time. While the form "Make a packet" is open the rows' buttons are not drawn. While a form of a record is open the button "Make a packet" stays where it is and is disabled, so that the table does not move under the person's hand, and every row's button is disabled.

| Form | Heading of level 2, as "Make a packet" is, and the line under it | Fields | Buttons |
|---|---|---|---|
| Given | "Given to the board", and the packet, "February 2025, version 3" | **Given on** (a day, required), **How** (the four), **Given to** (200 characters, required) | Record, Cancel |
| Ratified | "Ratified by the board", and the packet | **Day of the meeting** (a day, required) | Record, Cancel |

The first form's heading has the words of its column's header, "Given to the board". So a test finds the heading by its role and its level, and the header by its role as a column's header, and neither by its words alone, which find two while that form is open.

**Nothing this piece adds is named with the word "month"** (monthly list rule 6). The table's first column is headed "Month", as it was, and the packet form's field is labelled "Month", as it was: neither is this piece's. Of what this piece adds, no header of a column, no button's words or `aria-label`, no heading, no field's label and no sentence of its own holds the word, in any case. So the label "Month" still finds nothing while the forms are shut and while a form of a record is open, and that one field once the packet's form is open. The line that names a packet is text and names no element. The fields that stand in one row have one height (look rule 15).

A day starts empty. The reader's own day is not put there: a packet's day is a UTC day, and the reader's day can be the day before it. Cancel sends nothing and closes the form. "Record" sends the one command with the payload of part 2, a NUL character taken out of the text, under `keyFor` for the user, the command and the packet. While it sends, both buttons are disabled. When it is carried out the form closes, the list alone is read again, no packet with it, and a line in the card says "Recorded." When it is not, the form stays: "Your role cannot do this." for a 403; "That day is before the packet was made." for `given_before_made` and `ratified_before_made`; "Could not save. Try again." for any other refusal; and with no answer the list is read again and the line reads "The result is not known. The list has been read again." Where that reading fails too, the page shows its own failure in the place of its content, "Could not load the packets." with its button "Read again", as it does on `main` for a reading in error (`web/src/pages/BoardPackets.tsx:538-553`), and neither the form nor a line of this piece is drawn there: this piece does not change how the page treats a reading in error.

**Nothing that waits changes.** Neither record is a kind of work, so the page does not invalidate `WAITING_KEY` after either command, as it does after a packet is made.

**The list's two reads** (monthly list rule 7). A test of this piece that draws the page with a closed month answers the bank accounts and the latest packet with `listRoutes`, and a test that holds what the page asks holds the page's two readings, then the list's reads, then the command, then the list's reading once more.

### 8. The answer sheet

`web/src/pages/Questionnaires.tsx`. The list is not changed.

**The preparer's block.** Inside `div.answer-sheet`, after the answers, stands `div.preparer`: a heading of level 3, "Prepared by", and three lines, each a `p`: what `makerText` gives `finalized_by`, the label of the person who finalized; the management company's name, `company_name`; and "Completed on" and the UTC day the sheet was finalized, in words. For a sheet the system finalized the first line reads "The system". The block holds no title, no phone number, no address and no statement of any kind. It is printed with the sheet, and is kept whole where it fits (`break-inside: avoid`). The line "Finalized", the day and the person stays where it is.

**Sent to the lender.** After the button "Print", outside the sheet, stands `div.sheet-sent`: a heading of level 3, "Sent to the lender", under the pane's heading of level 2; then one line for every reader, `p.signoff-note`, "What stands here is what the person named recorded. The product sent nothing to the lender.", plain words in a quiet colour, no pill, a constant of the page; and then the record that stands, in three lines as a packet's: the day in words; how and to whom; "Recorded by", the label, "on" and the UTC day of `recorded_at` in words, taken as the page takes the day a sheet was finalized. With no record: "Not sent". Each earlier row is one quiet line, "Earlier record:" and its facts. The text of **to whom** is shown as text. For an admin and a manager a button, "Record that it was sent", opens a form in its place (look rule 14): **Sent on** (a day, required), **How** (the four), **Sent to** (200 characters, required), "Record" and "Cancel". **Sent to** starts as the lender's contact where `w1`'s `contact` holds one: the parts that are set, the name, the email address and the phone number, joined by a comma and a space and cut to 200 characters; with all three null it starts empty. The form sends `record_answer_sheet_sent` under `keyFor` for the user, the command and the sheet, and behaves as the packet's forms do, with the words this page has: `NOT_ALLOWED` for a 403; "That day is before the sheet was finalized." for `sent_before_finalized`; `NOT_SAVED` for any other refusal; and with no answer the questionnaire is fetched again and the line is `UNKNOWN`, or `UNKNOWN_NOT_FETCHED` where that reading fails too, which this page can draw, since it looks at the answer it holds (`:899`). Nothing of `div.sheet-sent` is printed: the sheet is printed to be sent.

So a finalized questionnaire holds, from the top of its pane: the link "Close"; `w1`'s `dl.questionnaire-return`, with the return-by day and the contact; the sheet, which ends in the block; the button "Print"; and `div.sheet-sent`. On paper it is the sheet alone, with the block.

**Nothing that waits changes.** The record leaves the questionnaire's status as it was, so the page reads the questionnaire again and not the list, and does not invalidate `WAITING_KEY`.

### 9. The words

Every word of this piece comes from the four files that hold the screens' words.

- **`web/src/commands.ts`**: the eight phrases of part 2.
- **`web/src/dates.ts`**: a day by `dayInWords` and a month by `monthInWords`. The UTC day of a stored time is taken by `utcDay`. No page of this piece builds a calendar object or reads the reader's day, and `web/src/times.tsx` and `web/src/today.ts` are not changed: the piece shows no time of day.
- **`web/src/states.ts`** gains three constants of words with no pill, beside `VENDOR_RECORD_WORDS`:

| Constant | What it holds |
|---|---|
| `SIGNOFF_WORDS` | "Not reviewed", "Not given", "Not ratified", "Not sent" and "Earlier record" |
| `GIVEN_HOW` | `email` "By email", `meeting` "At a meeting", `portal` "Through the portal", `paper` "On paper" |
| `SENT_HOW` | `email` "By email", `lender_portal` "Through the lender's portal", `fax` "By fax", `mail` "By mail" |

The three pages read them there and write none of them. `STATES` gains nothing, and the count of the states is as it then is. The two sentences that say a record is a person's word (parts 7 and 8) are sentences and no words of a state: each is a constant of its page, as the note of the list of what boards commonly review is the list's own (`web/src/pages/BoardList.tsx:197-205`).

**No state of this piece is a pill.** A state is a pill only where a person must act or where the table gives it a colour.

| State | Shown as | Why no pill |
|---|---|---|
| Not reviewed | plain words | the founder's decision: it is no kind of work and blocks nothing, so no colour may say that someone must act |
| Reviewed | a sentence with the person and the day | a state inside a sentence is no pill (look rule 5) |
| Not given, Not ratified, Not sent | plain words | the product does not know that a person must act: a board may have been given a packet by a way nobody recorded, and no rule of the product waits for either. None is a kind of work |
| Given, ratified, sent | a day and its facts | each is a fact with its day, and no state of the table |
| Earlier record | plain words at the head of a quiet line | it marks a row and asks nothing of anyone |

A questionnaire's own state stays "Finalized", green, as today, and `w1`'s "Overdue" is as it is.

### 10. The demo

`DEMO_STEPS` gains two steps after the 64 it then holds, as the 65th and the 66th. No step is changed, moved or renumbered. Both are commands of `server/signoffs/management/commands/`, each given `--dir`, `--association assoc-001` and `--period 2025-02`. Each runs as the staff member the world assigns the association, read as `make_packet` reads it (`server/packets/management/commands/make_packet.py:37-60`), and never as the system actor. Neither reads a clock, writes a report or calls a model.

- **`seed_packet_signoffs`.** The packet is version 1 of that month, the one the demo's 52nd step made. It exits 1 with one line where the month has no packet. Where that packet has no delivery, it runs `record_packet_given`: given on the UTC day the packet was made, read from its row, by `email`, to "The board of directors", under the key `world:<seed>:<scale>:record_packet_given:<association>:<period>`. Where it has no ratification, it runs `record_packet_ratified` for the same day, under the key of that command. Where a row is there, its own or a visitor's, it sends nothing for that record and says so in one line.
- **`seed_reconciliation_review`.** The reconciliation is the earliest, by `id`, of the operating account's statement of that month: the one the demo's own load made. It exits 1 with one line where there is none. It sends nothing, says why in one line and exits 0 where that reconciliation has a review, where it is no longer the statement's latest, or where its figures are no longer the books'. Otherwise it runs `review_bank_reconciliation`, under the key `world:<seed>:<scale>:review_bank_reconciliation:<association>:operating:<period>`. The reserve account's reconciliation is left with no review, so that the demo shows both.

Each command exits 1 when a call it sends ends in anything but `executed`.

- **On a copy that holds the 64**, the next release runs the two: three commands are executed, once. A release after that executes nothing: every row is there. The 63rd and the 64th steps have named the staff by then, so the records read "Dana Whitcombe".
- **On a copy where a visitor has recorded their own**, a delivery or a ratification of that packet or a review of that reconciliation, the step sends nothing for it and ends well, and the visitor's row stands. Where a visitor has reconciled the account again, the review step sends nothing and ends well. Where a visitor has made version 2 of the packet, the step still records for version 1.
- **`scripts/check_prod.sh`** reads four things more in the database, in its one reading (`:210-281`): exactly one delivery, of the demo's packet, by `email`, to "The board of directors", on the UTC day that packet was made, recorded by the manager the world assigns; exactly one ratification, of that packet, on that day, by that manager; exactly one review, of the earliest reconciliation of the operating account's statement of February 2025 of `assoc-001`, by that manager; and no delivery of an answer sheet. The second load still adds 28 audit entries and the third none (`:196-197`): the two steps send nothing on a copy that holds their rows. Its head comment says what the two steps leave.
- **`docs/hosting/railway.md`**: the number of steps it quotes; one sentence on what the two steps add to the first load; and one line more in the walk, after those it then has: under **Board packets** of Taylor Homeowners Association, version 1 of February 2025 reads a day under **Given to the board** and under **Ratified**, and its Bank page for February 2025 reads "Reviewed by" for the operating account and "Not reviewed" for the reserve account, or what a visitor has since made of them.
- `load_demo`'s docstring and `help` name what the two steps record.

### 11. The browser file of `make check`

`web/e2e/who-checked.spec.ts`, new, with its helper `web/e2e/who-checked-file.ts`. A file named `zz-…` issues no command, and this one issues six, one of which is refused, so it is not so named. By its name it runs after `trial-balance.spec.ts` and before every file named `zz-…`: after the files that make the packets and finalize the questionnaire, and before the files that read. The helper reads `world.json` and `events.jsonl`, and gives a staff member's label as `n1`'s helper `web/e2e/zz-names-file.ts` gives it. Each person signs in by an email, with the staff password the other browser files use. Neither file's name nor its text holds anything of the close desk, as `web/src/closeDeskFiles.test.ts:44-49` asks of every file under `web/e2e/`. It has four tests, and the fourth sends nothing.

1. **A review.** As `accountant1@example.com` it opens the Bank page of `assoc-001` for January 2025, the operating account. It reads "Reconciled", the day, "by The system" and "Not reviewed". It presses "Record my review", cancels, and holds that nothing was sent. It presses again and confirms. It reads "Reviewed by", that person's label, which is a name, and the UTC day of the time the reading sends, and "The reviewer made 21 payments of this association dated in January 2025.", where the number is worked out by the helper from `events.jsonl`: the `vendor_payment_issued` events of `assoc-001` dated in January 2025 whose `paid_by` is that staff member's key. The reserve account of January, and both accounts of February, read "Not reviewed". One command was sent, and `GET /api/work/waiting` was asked once, when the shell was drawn.
2. **A packet given and ratified.** As `manager1@example.com`, at 1440 by 960, it opens the Board packets page of `assoc-001`. Every packet's row reads "Not given" and "Not ratified", and under the table stands the line that says what a record is and that the product sent nothing to the board. For version 3 of February 2025 it records that the packet was given, on the day the list's answer gives as the UTC day it was made, by email, to a made-up text of 200 characters; holds that the table is no wider than its card and that the row's two buttons are in view; then records again, at a meeting, to "The five directors"; and holds that the cell shows the second, with "Recorded by", the manager's label, "on" and the UTC day of the time the reading sends, and marks the first as an earlier record, and that the table is still no wider than its card with the text of 200 characters under it. It tries a day before the packet was made and reads the refusal. It records the ratification on the same day. The rows of versions 2 and 1 and of January are as they were, the table still has four rows, the list of what boards commonly review is still last, and the label "Month" finds nothing while the forms are shut and while the form "Given to the board" is open. It opens version 3 and holds, on a screen and under print media, that the packet's own page holds none of "Given to the board", "Ratified by the board" and "The five directors". Three commands were carried out and one was refused.
3. **An answer sheet sent.** As that manager it opens the finalized questionnaire. The sheet ends in the block: "Prepared by", the manager's label, the company's name as `world.json` gives it, and "Completed on" the UTC day the reading sends. Under it: the line that says what a record is and that the product sent nothing to the lender, and "Not sent". The form's **Sent to** starts empty, since that questionnaire came with no contact. It records that the sheet was sent on that day, by email, to "Larkmoor Home Loans, lending@example.com", and reads the record. Under print media the block is visible, inside the sheet, and `div.sheet-sent` and its button are not. One command was sent.
4. **On a telephone, with a form open.** As that manager, at 390 by 844, it opens each of the three pages as the three tests left them, and holds each time that the document is no wider than the window, as `zz-money-pages.spec.ts:946-977` holds it for the Bank page with nothing open. On the Bank page of the operating account for February 2025, which is not reviewed and which the system reconciled, it presses "Record my review", holds the document with the confirmation open and that the sum's card does not scroll, and cancels. On the Board packets page it opens the form "Given to the board" for version 2, holds the document with the form open, holds the form's own box to the window, its left edge at or after 0 and its right edge at or before 390, and cancels: the form stands in a card that scrolls sideways (`web/src/styles.css:661-665`), so a form that is too wide would not widen the document. On the finalized questionnaire it opens the form "Record that it was sent", holds the document with the form open, and cancels. The test sends nothing but the sign-in: no command, and February stays not reviewed.

**What the later files meet, and why none is disturbed.** Every file that runs after this one was read: the fourteen named `zz-…` on `main`, `web/e2e-close/close-desk.spec.ts`, and, by their specs, `w1`'s `zz-due.spec.ts`, `n1`'s `zz-names-and-records.spec.ts` and `i2`'s `web/e2e-inbox/inbox-by-hand.spec.ts`. So was every check of `scripts/check_prod.sh`, and `w1`'s `scripts/check_return_by.sh`.

| What a later file reads | Why it holds |
|---|---|
| The Bank page of `assoc-001` for February 2025, both accounts: `zz-money-pages.spec.ts:358-561`, `:946-977`; `zz-monthly-list.spec.ts:1036-1052`; `zz-look.spec.ts:190-194`, `:1168-1173`, `:1245-1249` | the review is recorded for January, so February reads "Not reviewed" for both accounts, as it would with no review anywhere. One pill stands in `.reconciliation-state`, `.reconciled-on` holds its day alone, no alert is drawn, no label holds the word "month", and the sum's card wraps its new lines at 390 by 844 |
| The Bank page of `assoc-003` after its close: `close-desk.spec.ts:321-322` | "Reconciled" and "In balance" are found by their exact words, which no new line equals |
| The table of the packets: its four rows and their first two cells, `zz-rows.spec.ts:298-308`, `:664-675`; its first row's one link and second cell, `zz-monthly-list.spec.ts:975-983`, `zz-association-in-view.spec.ts:349-354`, `:554-559`, `zz-print.spec.ts:65-70`, `zz-navigation.spec.ts:176-181`, `zz-look.spec.ts:202-220` | the table keeps its name and its rows, no row of this piece is a row of the table, a row's first two cells and its one link are as they were, and a packet's own page is not changed |
| The Board packets page with its forms shut and with "Make a packet" open: `zz-waits-first.spec.ts:361-387`, `:529-537`; `zz-monthly-list.spec.ts:962-974`, `:1064-1082`, `:1300-1306` | with no form open the page's headings of level 2 are the list's alone, and the list is the last child of the page; with the packet's form open the rows' buttons are not drawn, so one "Cancel" stands; nothing but that form's field answers to the label "Month" |
| The questionnaires: `zz-waits-first.spec.ts:290-312`, `:490-520`; `zz-look.spec.ts:351-361`; `w1`'s `zz-due.spec.ts` | the list is not changed, no status changes, and the sheet still holds its answers |
| The Audit log: `zz-words.spec.ts:166-264`; `zz-rows.spec.ts:316-500`; `n1`'s file | the six new entries read as phrases of letters, spaces and an apostrophe; the filter's choices are counted from the log's own reading, and each of the four, chosen, shows its entries; the entries of `make_board_packet` are as many as they were; and `n1`'s file reads the entries of an actor and of a day from the reading itself |
| Today, Work, the runs and the counts beside three links: `zz-work.spec.ts`, `zz-words.spec.ts:350-624`, `zz-rows.spec.ts:502-581`, `zz-association-in-view.spec.ts` | the piece adds no kind of work, no proposal and no run, so every count is as it was |
| `scripts/check_prod.sh`, `scripts/check_return_by.sh`, `i2`'s browser file | the browser file does not run in the first. The second reads one questionnaire the system took in, which this piece does not touch. The third reads the inbox and the bills |

Lines that do change, in files "Rules for this piece", 4, names: in `zz-look.spec.ts`, the photographs and two made-up answers; and two files that run before this one and hold what the pages now add, `lender-questionnaire.spec.ts:198` and `board-report.spec.ts:215-221`.

### 12. Small windows, paper and photographs

- **390 by 844.** The Bank page, the Board packets page and a finalized questionnaire have a document no wider than the window, also with a form or the confirmation open. The table of the packets scrolls inside its card. The sum's card does not scroll. The fourth test of the browser file holds it, with each form and the confirmation open (part 11): the files that exist open these pages with nothing open.
- **1440 by 960.** The table of the packets is no wider than its card (part 7).
- **Paper.** A packet prints as it did. An answer sheet prints with the preparer's block; `div.sheet-sent`, with its line, its button and its form, is not printed, by a rule that names it as closely as its rule for a screen (look rule 7). On the Bank page `div.review-action` is not printed, and with it the sentence for the person who reconciled, the button, the confirmation and the line that follows an answer; who reconciled, the review and the reviewer's payments are. A test of the style sheet reads both rules. The Board packets list on paper is not designed.
- **The style sheet.** Every rule for the Bank page begins with `.bank-page`, stands outside the blocks for a small window, and names no class a packet or the close desk is drawn by (money page rule 8). The six classes `reconciled-by`, `review`, `review-line`, `review-payments`, `review-action` and `review-confirm` join the list of the money pages' classes in `web/src/styles.test.ts`, in both places that hold it. No class of this piece begins `packet-`, so that none meets the digest of a packet's own page. No rule of this piece writes a colour or adds a value, none names a class the four digests hold, and none changes a rule every page shares. No new selector scrolls sideways.
- **Photographs.** `zz-look.spec.ts` takes seven, `86` to `92`, in a test of its own after `n1`'s and before its last, signed in as the admin, in the zone that file sets, sending nothing but the sign-in:
  - `86-bank-reviewed`: the Bank page of the operating account of `assoc-001` for January 2025, with who reconciled, the review and the reviewer's payments;
  - `87-bank-review-confirm`: the same page for February 2025, not reviewed, with the confirmation open; the test then cancels;
  - `88-packets-given-ratified`: the Board packets page of `assoc-001`, with the two columns and an earlier record;
  - `89-packet-given-form`: that page with the form "Given to the board" open on version 2; the test then cancels;
  - `90-answer-sheet-preparer`: the finalized questionnaire, with the block and the record that it was sent;
  - `91-answer-sheet-paper`: the same under print media;
  - `92-bank-reviewed-small`: the page of `86` at 390 by 844.

  The file then writes ninety photographs. `05`, `07`, `20`, `42`, `46`, `54`, `59`, `65` and `67` show the changes: `54-packet-form-version` is the Board packets page with the packet's form open, so it shows the two columns and no row's button.

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file.

1. The table of pills. Before the row "| Anywhere | any other state | grey |" (`:200`) add the rows:
   - "| Bank reconciliation | a reconciliation's review: Not reviewed, or Reviewed by a person on a day | none: plain words and a sentence |"
   - "| Board packets | a version given to the board or not, ratified or not: a day with its facts, Not given, Not ratified | none: plain words |"
   - "| Lender questionnaires | an answer sheet sent or not: a day with its facts, Not sent | none: plain words |"
   - "| Board packets, Lender questionnaires | Earlier record | none: plain words at the head of a quiet line |"
2. "Small windows and print" (`:204`). Add a bullet: "At 390 by 844 the Bank page with its confirmation open, the Board packets page with a form of a record open and a finalized questionnaire with the form of its record open have a document no wider than the window, which a browser test holds, and at 1440 by 960 the table of the packets is no wider than its card. An answer sheet prints with its preparer's block and without the record that it was sent, and a packet prints as it did (amended by `docs/specs/r1-who-checked-and-what-was-sent.md`)."
3. "Photographs of the look". At the end of the paragraph that begins "More photographs came with later pieces." (`:232`), after the sentence `n1` adds there, add: " Who checked and what was sent has `zz-look.spec.ts` write `86` to `92`, and `05`, `07`, `20`, `42`, `46`, `54`, `59`, `65` and `67` show its changes (amended by `docs/specs/r1-who-checked-and-what-was-sent.md`)."

No value is added to the first block of the style sheet and no pair to the pairs.

### Text proposed for `CLAUDE.md`

The build does not change `CLAUDE.md`. It records this text in its progress file, brought up to what was built.

**A section, "Sign-off rules":**

1. A review of a reconciliation, a packet's delivery, a packet's ratification and an answer sheet's delivery are each recorded once and never changed or deleted. A wrong row is put right by a later one: of a packet's deliveries, of its ratifications and of a sheet's deliveries the row recorded last stands, by `server/signoffs/standing.py`, and the earlier rows are still shown.
2. Only a person records one. An agent may propose one and no more, whatever level is set, and the system actor is refused as not allowed, by `CommandDenied`, as `approve_proposal` refuses it. A row names a staff member and nothing else.
3. A review belongs to one reconciliation, and a reconciliation has one review or none. The person who reconciled is refused, by the command and by the database, each of which compares the type with the id: an agent's id is no person's. A person who paid bills is not: the Bank reading states how many payments of that association dated in that month the reviewer made, worked out from the books when it is read.
4. A review names the statement's latest reconciliation, and only while `reconciliation_is_current` of `server/ledger/status.py` says its figures are the books'. An account that is reconciled again has a reconciliation that is not reviewed.
5. Nothing of these records blocks or waits. `close_conditions` and every command of the ledger are as they were, no file under `server/ledger/commands/` reads a record, "Not reviewed" is plain words and no kind of work, and no page invalidates `WAITING_KEY` after one of the four commands.
6. The product sends nothing. A record says that a person gave a packet or sent a sheet, on the day, by the way and to whom that person states: it is that person's word, and the Board packets page and the sheet's record each say so in a sentence, with the day each entry was recorded. A day before the packet was made or the sheet was finalized is refused; a day in the future is not. No reading and no command of this piece reads a clock.
7. A packet's own page and what a packet prints hold neither record (packet rule 1). The records stand on the Board packets page, in the table's own card.
8. An answer sheet ends in the preparer's block: the label of the person who finalized, the management company's name and the day it was finalized, each read when the sheet is opened. The stored sheet is not changed, and the block holds no title and no statement of any kind. Whoever adds a way to rename a company keeps the old name for a sheet, as packet rule 3 has it for a packet.
9. The three readings set what they add outside what a packet stores: `reconciliation_body` and `ReconciliationStateOut` of `server/ledger/api.py` are a packet's too, and a name added there changes what a new packet holds.
10. Three tables are referenced by this piece's: `bank_reconciliation`, `board_packet` and `questionnaire_answer_sheet`. The owner role's truncate of one names the table that references it, or is refused before a trigger is asked; and the ORM's delete of a row that is referenced is refused before the database is asked. Whoever adds a table that references another's rows searches the tests for a truncate or a delete of the table referenced.
11. The tests' fixture reconciles its one statement as the system actor, so that its one staff member can review it. Whoever makes the fixture's reconciliation a person's gives the fixture a second person, and brings every test that counts the fixture's staff to it.

**Money page rule 5**, after "the Bank page shows no time of day": "The day a reconciliation was reviewed is taken the same way."

**Monthly list rule 6**, after "the table with a row for every closed month": ", whose card holds a line on what a record is and, while one is open, the form of a record,".

**Work rule 2**, after "and a vendor's standing is in `server/vendors/standing.py`": ", and which of a packet's or a sheet's records stands is in `server/signoffs/standing.py`".

**Hosting rule 4**, at the end of its list of what the demo loads, after what `w1` and `n1` add there: ", then two commands that record, as the manager the world assigns, that the demo's packet was given and ratified and that one reconciliation was reviewed".

**In the row `make check`**: one sentence on the browser file, after the sentence on the manager's packets and questionnaires: "As an accountant they record a review of January's reconciliation of the operating account, and as that manager that the latest packet of February was given and ratified and that the answer sheet was sent, each through its page, and open each of the three pages at 390 by 844 with its form or its confirmation open, which they cancel." The count of the photographs rises by seven, from what the row then holds. To what the stack is left with add: "one reconciliation reviewed, one packet given twice and ratified, and one answer sheet sent".

**In the row `make check-prod`**: after the sentence on the one packet add: "that this packet holds one delivery and one ratification, each recorded by that manager, that the operating account's reconciliation of February 2025 of `assoc-001` holds one review, by that manager, and that no answer sheet's delivery is recorded".

**The paragraph of the current specs**: "Who checked and what was sent is `docs/specs/r1-who-checked-and-what-was-sent.md`: who reconciled a bank account and who reviewed that, when and how a board packet was given to the board and when its review was ratified, and when and how an answer sheet went out, with the preparer's block at the sheet's end."

**The table of targets**: after the last `--steps` it then names add ", and `--steps 64` what it held before it gained its records of who checked and what was sent". Two sentences on the two seeds, as the sentences on `make_packet`: what each records, as whom, that run again it sends nothing, and that it is a step of the demo and is not run on the development database by `make check`.

### Where this piece meets the others

This piece is built last and alone, on a `main` that holds the seven. Nothing is joined at its merge.

- **`u4`, what waits comes first.** Its rule for a form holds for this piece's three forms and its confirmation (look rule 14). Its lists under "Not finished" are as they are: a finalized questionnaire that is not sent is finished there.
- **`v2`, the vendors' records.** This piece takes its pattern for commands for a person only, its rule for which row stands, and its way of reading who is signed in. Its tables and its standing are not touched.
- **`u5`, rows that name the thing.** The four commands get their rules in `server/audit/things.py` (part 2), and the filter **Action** holds them once each has an entry. The shell's count is not moved. The table of every closed month gains two columns, and its line of a draft that waits is as it is.
- **`b1`, the board's monthly list.** The list stays last on the Board packets page and reads what it reads; this piece puts nothing after it and names nothing with the word "month". No file gains a record, and the Statements page is not touched.
- **`i2`, a next step in the inbox.** Nothing of the inbox is touched. Its fixture's commands stand before this piece's, and its browser file runs after every file under `web/e2e/` and reads none of this piece's pages.
- **`w1`, when it is due.** The form's **Sent to** starts from its `contact`. Its element of the return-by day and the contact stands before the sheet, and this piece's record after the button "Print". This piece shows no due day and adds none.
- **`n1`, names and records.** Every person of this piece is an `ActorOut` with the label of its one rule, and the Audit log shows the person who recorded with the address under the label, as it shows any actor. Its file of the log holds this piece's entries as it holds any. Its spec leaves a reconciliation's `by` whole and says that this piece is where a person of that reading is sent another way: `review.reconciled_by` is that way. A packet's saved content is not changed by this piece either, so a packet's own line of who reconciled still shows the address the packet saved.
- **`m4-5-1`, the close desk.** It is not touched. A month closed at the desk is reconciled by the person who approved it (close rule 5), so on the Bank page that person reads "You reconciled this account. Another person records the review." and has no button. `close_conditions` does not look at a review, and a month closes with none.
- **`m3-2`, `m4-4` and `m4-6`.** `server/packets/content.py`, `server/packets/models.py`, `make_board_packet`, `BoardPacket.tsx`, `statementTables.tsx`, the sample, `finalize_lender_questionnaire`, the sheet's table and the two runners are not changed. A packet and a sheet are read and never changed.
- **`m1-6` and `m1-7`.** `pay_vendor_bill`, `reconcile_bank_account` and every other command of the ledger are as they are. The review reads who reconciled and who paid where those commands stored it.
- **`g1`.** The new server tests commit nothing, start no thread and carry no `serial` mark ("Testing Plan").

### What the founder should see

After `make check`, in the development stack, where `n1` has named the world's staff:

- As any staff member, **Bank** of Taylor Homeowners Association for January 2025, the operating account: "Reconciled" on its day "by The system"; "Reviewed by Rafael Ibarrola" on the day of the run; and "The reviewer made 21 payments of this association dated in January 2025." The reserve account of January, and both accounts of February: "Not reviewed".
- As the admin, on a month that is not reviewed: the button "Record my review" and, after a press, the confirmation. Cancel sends nothing. Do not confirm on a database that is to be kept as `make check` left it.
- **Board packets** of that association: version 3 of February 2025 reads the day, "At a meeting, to The five directors" and "Recorded by Dana Whitcombe on" the day of the run under **Given to the board**, with one earlier record under it, and the day under **Ratified**. The other rows read "Not given" and "Not ratified". Under the table: "What stands under Given to the board and under Ratified is what the person named recorded here. The product sent nothing to the board." Version 3 itself, opened and printed, says nothing of either. The list of what boards commonly review is still last.
- **Lender questionnaires**, under "All", the finalized one: the sheet ends "Prepared by", Dana Whitcombe, the company's name and "Completed on" the day; under the button "Print", "Sent to the lender", the line "What stands here is what the person named recorded. The product sent nothing to the lender.", the day, "By email, to Larkmoor Home Loans, lending@example.com" and "Recorded by Dana Whitcombe on" the day of the run. Printed, the sheet holds the block and not the record.
- The **Audit log** names the five entries "Reviewed a bank reconciliation", "Recorded a packet given to the board" twice, "Recorded a board's ratification" and "Recorded an answer sheet sent", with one refused "Record a packet given to the board". Under **What** each of the six is a link: to that month of the operating account, to version 3, to the questionnaire. The refused one is a link too: the handler refused its day, and only an entry refused with `validation_error` names nothing. Under **Actor** each reads the person's name with the address under it.
- The counts beside **Work**, **Invoice inbox** and **Lender questionnaires** are as they were.
- Photographs `86` to `92` are in `var/look/`.

On the hosted demo, after the first release that carries this piece: under **Board packets** of Taylor Homeowners Association, version 1 of February 2025 is given "By email, to The board of directors" and ratified, both on the day that copy made the packet, recorded by Dana Whitcombe. Its **Bank** page for February 2025 reads, for the operating account, "Reviewed by Dana Whitcombe" and "The reviewer made no payment of this association dated in February 2025.", and for the reserve account "Not reviewed". The demo holds no answer sheet, so a sheet's block is seen there only once a visitor finalizes a questionnaire that waits.

## Acceptance Criteria

Each is a test that runs in `make check`, but for R1-23, which is the other gate, and for three clauses that say so themselves, in R1-28, R1-36 and R1-37: that a file is as it was is read from the branch's diff, and by no test. No test calls a model. No test reads a clock to choose a day: a day a test gives is a fixed day, or the UTC day of a time the database stored, read back from the row.

The tables and the commands.

- **R1-1.** A review is stored. On books built by commands, where the admin reconciled an account, an accountant's call of `review_bank_reconciliation` ends `executed` and stores one row with that reconciliation and that accountant. Test: `server/signoffs/tests/test_review.py::test_a_review_is_stored`.
- **R1-2.** The person who reconciled is refused, and anyone else of the three roles is not. The admin's review of a reconciliation the admin made ends `same_person` and stores nothing. On three reconciliations an accountant made, an admin, a manager and a second accountant each end `executed`. A read-only member ends `denied_permission`. Where the system reconciled, each of the three roles ends `executed`, each on a reconciliation of its own. Where a reconciliation was carried out by approving an agent's proposal, the approver is the one who reconciled and is refused. An agent's proposal of a review, approved by the person who reconciled, ends `same_person` and leaves the proposal pending. A person who paid three bills of that association in that month, and did not reconcile, ends `executed`. That the type is compared with the id is R1-38. Test: `test_review.py::test_the_one_who_reconciled_is_refused_and_no_one_else`.
- **R1-3.** A review belongs to one reconciliation. A second review of one reconciliation ends `already_reviewed`, whoever calls. After a late entry in an open month the review of the reconciliation that went stale ends `not_current`. After the account is reconciled again, a review of the earlier reconciliation ends `superseded`, the earlier review is still in its table, the reading's `review` names the new reconciliation with no review, and the new one can be reviewed, also by the person who reviewed the earlier one. Test: `test_review.py::test_a_review_belongs_to_one_reconciliation`.
- **R1-4.** The reviewer's payments, against rows a test stores. On books of two associations, with payments made through `pay_vendor_bill`: five by the reviewer in the month of the first association, one of them dated the month's first day and one its last, from both funds; two by the reviewer in the month after; three by another person in the month; one by the reviewer in the second association in the same month. `reviewer_payments` is 5. Before the review it is null. After one more payment by the reviewer dated in the month, which is still open, the same reading answers 6: the count is worked out when it is read. Test: `server/ledger/tests/test_bank_review_api.py::test_the_reviewers_payments_are_counted_from_the_books`.
- **R1-5.** Nothing blocks. `close_conditions` yields the same for a month whose reconciliations are reviewed and for one whose are not, and `close_period` closes a month with no review. No module under `server/ledger/commands/`, and none of `server/agents/close.py`, `close_api.py` and `close_sheet.py`, imports `signoffs`, read by a test as `server/vendors/tests/test_does_not_block.py:120` reads them for the vendors. The existing tests of the close, of the close desk and of the work pass unchanged, and `KINDS` of `server/work/items.py` is as it was. Test: `server/signoffs/tests/test_does_not_block.py`.
- **R1-6.** A packet given and ratified. `record_packet_given` and `record_packet_ratified`, by an admin, a manager and an accountant, each end `executed` and store their row with its fields and the caller; a text given with a space before and after is stored without them. A read-only member ends `denied_permission`. Each of these ends `validation_error` and stores nothing but the one audit entry: a `method` outside the four; an empty `given_to` and one of 201 characters; a day that is no day; a field that is not the command's. Another company's packet and one that does not exist end `not_found`. An earlier version of a month is recorded as the latest is. Test: `server/signoffs/tests/test_packet_signoffs.py`.
- **R1-7.** An answer sheet sent. `record_answer_sheet_sent`, by an admin and a manager, ends `executed` and stores its row. An accountant and a read-only member end `denied_permission`. The payload rules are those of R1-6, with the four ways of a sheet. A questionnaire that is not finalized has no sheet, and an id that is no sheet's ends `not_found`. Test: `server/signoffs/tests/test_sheet_sent.py`.
- **R1-8.** The days. For a packet and for a sheet, with `made` the UTC day of the stored time, read from the row: the day before `made` ends `given_before_made`, `ratified_before_made` or `sent_before_finalized` and stores nothing; `made` itself ends `executed`; 9999-12-31 ends `executed`. The source of every module under `server/signoffs/` but its tests names none of `date.today`, `datetime.now` and `timezone.now`, read on the syntax tree, and no statement a handler sends holds `CURRENT_DATE`, `now(` or `clock_timestamp`. Test: `server/signoffs/tests/test_days.py`.
- **R1-9.** Only a person. For each of the four: an agent's call ends `proposed` at the default level and nothing is stored; `set_autonomy_level` with `auto` ends `validation_error`; with a stored row of `auto` written by raw SQL the agent's call still ends `proposed`; when a staff member approves the proposal the row names that member. The system actor's call ends `denied_permission` with `forbidden`, as `approve_proposal`'s does, and stores nothing but its audit entry. The registry holds exactly these four from the package `signoffs.commands.`, each closed to agents, none moving money, none a control command, each with the roles of part 2. Tests: `server/signoffs/tests/test_only_a_person.py`, `test_registry.py`.
- **R1-10.** The tables refuse. Each of the four refuses `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role; the owner role's `TRUNCATE` is tried in a test with no fixture and no insert, as `server/vendors/tests/test_tables.py:315-340` does. Each of these, inserted by raw SQL as the app role with the company set, is refused by the database: a `method` outside its four; an empty text and one of 201 characters; a row with no recorder; a second review of one reconciliation; a review by the person who reconciled; a parent of another company; a recorder of another company. What the trigger compares is R1-38. And the three tests that truncate or delete from a table this piece's tables reference pass with the edits rule 4 names: the owner role's truncate of a parent alone is refused before any trigger, its truncate of a parent with the tables that reference it is refused by the parent's trigger, and the ORM's delete of the fixture's reconciliation, packet and sheet is refused before the database is asked. Tests: `server/signoffs/tests/test_tables.py`, `server/ledger/tests/test_bank_tables.py`, `server/agents/tests/test_lender_tables.py`, `server/packets/tests/test_tables.py`.
- **R1-11.** The fence. With two companies that each hold a row of each table: each reads only its own, by raw SQL and through the three readings, and a command that names the other company's reconciliation, packet or sheet ends `not_found` and changes no row of either. The fence test knows the four tables and their eight references. Tests: `test_tables.py::test_the_tables_are_fenced`, `server/tenancy/tests/test_fence.py`.
- **R1-12.** The later row stands. For a packet's deliveries, a packet's ratifications and a sheet's deliveries: with a first row dated later and a second row dated earlier, the reading lists the second first, so the row recorded last stands whatever the days; the first is still listed after it; and a third row, by another person, then stands. `server/signoffs/standing.py` reads no `created_at`. Test: `server/signoffs/tests/test_standing.py`.
- **R1-13.** Nothing stored changes. Before and after each of the four commands, read back by raw SQL and through the endpoints: the packet's row, its `content`, `note`, `version`, maker and time, is equal, and one packet's answer is equal byte for byte; the answer sheet's row, its `answers`, month, finalizer and time, is equal; the reconciliation's row is equal; and the row counts of every table differ only by one row of the command's own table, one stored result and one audit entry. The test that stores `board-packet-v1.sample.json` and reads it back passes with no line changed. Test: `server/signoffs/tests/test_nothing_changes.py`.

The readings.

- **R1-14.** The Bank reading. `review` is null for a month with no statement and for a statement with no reconciliation. With a reconciliation it holds the id of the latest one, who made it, and three nulls. After a review it holds the time of the review's row, written as `reconciled_at` is, the reviewer, and the count. `reconciled_by` is a staff member with a label, the system with none, and an agent with none. The answer's other nine names are as they were. Two counts made inside the test show at most three statements more than a reading with no reconciliation sends, and none more that names `journal_line`. A figure too large still answers 500. Test: `server/ledger/tests/test_bank_review_api.py::test_the_reading_says_who_reviewed`.
- **R1-15.** A packet stores what it stored. A packet made after a review holds, for each bank account, exactly the keys a packet held before this piece, and its `reconciliation` holds `reconciled_at`, `by` and `current` and no other name. `reconciliation_body` answers nine names. And the test that was there holds it too: `server/packets/tests/test_commands.py`, with the one edit rule 4 names, holds two packets' `bank_accounts` equal to the endpoint's answer less `review` and the three keys it left out before. Tests: `server/packets/tests/test_signoffs_api.py::test_a_new_packet_holds_no_review`, `server/packets/tests/test_commands.py`.
- **R1-16.** The packets' list. Each item holds `deliveries` and `ratifications` after its six names, each list with the row recorded last first and its fields as part 4 gives them, `recorded_at` the time of the entry's own row, written as `made_at` is, and empty for a packet with none. `drafts_to_decide` is as it was. One packet's answer holds the names it held and neither list. Two counts made inside the test show the same number of statements for a list of one packet and of five, each with records, and no statement names a journal table. Test: `test_signoffs_api.py::test_the_list_says_what_was_given_and_ratified`.
- **R1-17.** The questionnaire's reading. A finalized questionnaire's `answer_sheet` holds `company_name`, the company's name, and `deliveries`, the row recorded last first, each with the time its row was stored as `recorded_at`. Its other names are as they were, and its `answers` equal the stored ones. A questionnaire with no sheet answers as before. Test: `server/agents/tests/test_sheet_signoffs_api.py`.
- **R1-18.** The readings write nothing, and a person is the one rule's. Each of the three, with a record to show, leaves every table's row count as it was and sends no statement that changes a row but the session's; none accepts a POST. Each answers 401 with no session, and each of the four roles reads it. A person with no name reads as their email, and one given a name by `set_staff_name` reads as the name, in all three. With `staff_label` replaced in the test by a function that answers one fixed text, every label of the three readings is that text. Nothing this piece adds to an answer holds the name `email`, at any depth: not `review`, not an item's `deliveries` and `ratifications`, not a sheet's `company_name` and `deliveries`. The names that were there are as they are, a reconciliation's `by.email` and `w1`'s `contact.email` among them. The modules that build what the readings add name no clock, by R1-8's reading of the source. Test: `server/signoffs/tests/test_readings.py`.
- **R1-19.** What a call names. `RULES` holds the four commands, and the test that holds the table to the registry passes with no line changed. An entry of each of the four, made in the test of every command's thing, names what part 2 states: the bank account and the month of the reconciliation's statement, with the target `bank`; the packet's month and version, with the target `board-packet`; the lender and the home of the sheet's questionnaire, with the target `questionnaire`. An entry whose payload names a row of another company, or no row, names nothing and holds no target. A page of the log that holds twenty entries of `review_bank_reconciliation` for ten reconciliations, ten carried out and ten refused with `already_reviewed`, each of which names its reconciliation, reads the reconciliations with one statement. Tests: `server/work/tests/test_things.py`, as rule 4 edits it, and `server/signoffs/tests/test_things.py`.
- **R1-20.** The lists that name things one by one, and the fixture. The fixture holds a row of each of the four tables for each company, and one staff member, as before: its reconciliation is the system's and its review the admin's. The fence test, the loader's expected counts and the registry's nine packages each know the piece's tables and commands. `server/accounts/tests/test_bootstrap.py` passes with no line changed, and the fence test's `staff_user` is as it was. Tests: `server/tenancy/tests/test_fence.py`, `server/world/tests/loading.py`, `server/ledger/tests/test_registry.py`, `server/accounts/tests/test_bootstrap.py`.

The demo.

- **R1-21.** The steps. `DEMO_STEPS` holds 66, the last two the two of part 10, and the 64 before them are as they were. The tests that count the steps hold 66, and `docs/hosting/railway.md` quotes it. On the small world, by the demo's own steps: a database that holds the first 64 gains three rows at its next load, which executes three commands for the two steps, each as the manager the world assigns `assoc-001`; the load after it executes none. Tests: `server/signoffs/tests/test_demo.py`, `server/world/tests/test_load_demo.py`, `server/world/tests/test_hosting_procedure.py`.
- **R1-22.** The seeds end well where a visitor was first. On a database that holds the first 64, where a visitor has recorded a delivery of the demo's packet, a ratification of it and a review of the operating account's reconciliation: a whole load ends well, sends nothing for the three, and the visitor's rows are the only ones. Where a visitor has reconciled that account again: the load ends well and no review is stored. Where a visitor has made version 2 of the packet: the records are version 1's. Test: `test_demo.py::test_the_seeds_leave_a_visitors_records`.
- **R1-23.** `make check-prod` exits 0 with the two steps and its four new readings, from the same commit as R1-37. The entries each of the three loads gains are recorded in the progress file.

The screens.

- **R1-24.** The Bank page says who reconciled and who reviewed, with stubbed answers. "by" and the person stand in a span of their own after the day, for a staff member's label, the system and an agent; the label is shown as it came, shown with a label that is no email. With no review: "Not reviewed", in a `p` with no pill's class. With one: "Reviewed by", the label and the UTC day in words, shown with a time late in the UTC day; and the sentence of the payments with 21, with 1 and with none. For "Not reconciled" and "Needs reconciling again" nothing of a review is drawn. For a month with no statement the page is as it was. The page asks the three things it asked, and a page drawn with no session asks no fourth and offers no button. Test: `web/src/pages/Bank.test.tsx`.
- **R1-25.** Recording a review from the page. The button is drawn for an admin, a manager and an accountant who did not reconcile, and not for a read-only member, for nobody signed in, or where a review is there. The person who reconciled sees the sentence and no button. One press sends nothing and opens the confirmation with the keyboard's place on "Record review"; Cancel sends nothing and puts the keyboard's place back; "Record review" sends the one command with the answer's `reconciliation_id` and nothing else; while it sends both buttons are disabled; when it is carried out the reconciliation is asked again and "Review recorded." is shown; each of the six answers of part 6 shows its words; and where the reading after no answer fails too, the page shows its own failure, "Could not load the reconciliation." with "Try again", as it did, and nothing of the review. The sentence for the person who reconciled, the button, the confirmation and the line after an answer stand in `div.review-action`, the last child of `div.review`, and that element is not drawn for a read-only member, for nobody signed in, or beside a review nobody has just recorded. Test: `Bank.test.tsx`.
- **R1-26.** The Board packets page says what was given and ratified, in its order. With stubbed answers, the list's two reads among them: the seven columns, for every role; "Not given" and "Not ratified"; a record's lines with its day in words, its way in the words of `GIVEN_HOW`, to whom and who recorded; the record that stands first and each earlier one in a quiet line that begins "Earlier record:"; a `given_to` that holds `<b>` is shown as text; no pill in either column; a closed month with no packet in two cells, the second across six. A row's one link is its packet. The page holds, from the top, its title, its line of links, the lines of the drafts that wait, the button or the form, the table's card and the list, and the list is the last. The word "month", in any case: the table's seven headers are "Month", "Version", "Made", "By", "Note", "Given to the board" and "Ratified", so the first holds it, as it did, and neither new one does. No button's words and no heading of the page hold it, with the forms shut and with each of the three open. And of every name the page gives an element outside the list's section, each `label`'s text, each `aria-label` and each text an `aria-labelledby` points at, gathered as `namesIn` of that file gathers them, none holds it with the forms shut or with a form of a record open, and one does with the packet's form open, that form's field. Test: `web/src/pages/BoardPackets.test.tsx`.
- **R1-27.** Recording from the Board packets page. No form is open at first. The two buttons of a row are drawn for an admin, a manager and an accountant and not for a read-only member. Each is named for its packet, "Record given, February 2025, version 3", so that no two buttons of the table have one name, and its words are the two it shows. Each opens its form in the table's card, under the table and its line, with a heading of level 2 and the keyboard's place in the first field, and names the packet; when it closes the keyboard's place is on the row's button. While a form of a record is open "Make a packet" is drawn where it was and is disabled, as every row's button is, and the table's place on the page is as it was; while the packet's form is open no row's button is drawn. Each form sends its one command with the payload of part 2 and nothing else; Cancel sends nothing; a second press of an unchanged form sends the same key and a changed one a new key; while it sends both buttons are disabled; when it is carried out the form closes, the list's reading alone is asked again, after the page's two readings and the list's two reads, and the line is shown; a 403, `given_before_made`, another refusal and no answer with the list read again each show their words, and the form stays; where the reading after no answer fails too, the page shows its own failure, "Could not load the packets." with "Read again", as it did, and no form. A required field left empty sends nothing. Test: `BoardPackets.test.tsx`.
- **R1-28.** Nothing is printed with a packet. `BoardPacket.test.tsx` passes as `n1` left it. That `web/src/pages/BoardPacket.tsx`, that test and `board-packet-v1.sample.json` hold no line of this piece is no test: the founder's session reads it from the branch's diff. One packet's reading holds neither list (R1-16). In the browser, the packet whose delivery and ratification were just recorded holds none of their words, on a screen and under print media (R1-34).
- **R1-29.** The preparer's block. With stubbed answers the sheet ends in `div.preparer`, inside `div.answer-sheet` and after the last answer: the heading "Prepared by", the label as it came, the company's name as the reading sent it, and "Completed on" with the UTC day in words. Its whole text is those four lines and nothing else. A sheet the system finalized reads "The system". The style sheet prints the block and keeps it whole, read by a test of the style sheet, and the browser file finds it visible under print media. Tests: `web/src/pages/Questionnaires.test.tsx`, `web/src/styles.test.ts`.
- **R1-30.** The sheet sent. "Not sent", or the record that stands and its earlier ones; a `sent_to` that holds `<b>` is shown as text; the button for an admin and a manager, and none for an accountant and a read-only member; the form's three fields; **Sent to** starting as the contact's parts that are set, joined, for a contact of three, of one and of none; the command's payload; the words for a 403, for `sent_before_finalized`, for another refusal, and for no answer with the questionnaire fetched again and with that reading failing, all but the second being constants the page has; `div.sheet-sent` after the button "Print", with a heading of level 3, and `dl.questionnaire-return` before the sheet; and `div.sheet-sent` not displayed on paper, read by a test of the style sheet. Tests: `Questionnaires.test.tsx`, `styles.test.ts`.
- **R1-31.** Nothing that waits changes. After a review, after a delivery and a ratification of a packet, and after a sheet's delivery, each carried out from its page with the shell's count held by the test: `WAITING_KEY` is not invalidated, and `seenAll()` holds no request of `/api/work/waiting` after the first. The header's reading is not asked again either. Tests: `Bank.test.tsx`, `BoardPackets.test.tsx`, `Questionnaires.test.tsx`.
- **R1-32.** The words. `states.test.ts`: the three constants hold the words of part 9, `STATES` is as it was, and the scan finds no page that writes "Not reviewed", "Not given", "Not ratified", "Not sent" or "Earlier record" as a text of its own. `commands.test.ts`: the table holds 56 registered commands and 60 names, with the eight phrases of part 2 in their places. `AuditLog.test.tsx` and `words.test.tsx`: the counts they hold rise by four and by eight, and a proposal, a trail entry and an audit entry of each of the four read as phrases. The Bank page, the Board packets page and a finalized questionnaire, each with a record, read the same for a reader in Los Angeles and for one in Kolkata, with no day left as stored. Test: those four files.
- **R1-33.** The look. `look.test.tsx` holds the Bank page's text with who reconciled, "Not reviewed" and the sentence for the person who reconciled. `pills.test.tsx`: "Not reviewed", "Not given", "Not ratified", "Not sent" and "Earlier record" are no pills, the pill "Reconciled" is alone in its paragraph, and a row's button of the packets has no pill's class. `styles.test.ts`: the six new classes of the Bank page are in the list of the money pages' classes, in both places, and each has a rule that begins with `.bank-page`; on paper `.bank-page .review-action` is not displayed, so that the sentence for the person who reconciled, the button "Record my review", the confirmation and "Review recorded." are not printed, read from the style sheet as R1-30 reads `div.sheet-sent`; the four digests are as they were; no colour is written outside the first block; the selectors that scroll sideways are as they were. Test: those three files.
- **R1-34.** In the world as the browser files of `web/e2e/` meet it, `web/e2e/who-checked.spec.ts` passes: the four tests of part 11, each holding what it sent. The second holds at 1440 by 960 that the table of the packets is no wider than its card with a text of 200 characters in it, as the record that stands and then as an earlier record. The fourth holds at 390 by 844 that the document is no wider than the window on each of the three pages, with the Bank page's confirmation open, with the form "Given to the board" open and with the form of the sheet's record open, that the box of the form "Given to the board" itself stands inside the window, and that it sent no command.
- **R1-35.** The other browser files. `zz-look.spec.ts` takes the seven photographs of part 12, in order after those it then takes, and its last test holds them; its test presses "Record my review" on February's page and cancels, which holds that February is not reviewed. `lender-questionnaire.spec.ts` and `board-report.spec.ts` hold the button and the cells the pages gained. Every other browser file passes with no line of this piece changed.
- **R1-36.** Nothing is sent, nothing is added, and no file gains a record. No module under `server/signoffs/` imports `smtplib`, `email`, `socket`, `urllib`, `http`, `requests` or `httpx`, or calls `send_mail`, read by a test. Test: `server/signoffs/tests/test_sends_nothing.py`. One clause more is no test: that `web/src/csv.ts`, `web/src/download.ts`, `web/src/pages/reportCsv.ts`, `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` are as they were. The founder's session reads it from the branch's diff.

Two that the first review asked for. They keep the numbers they were given, so that no other criterion's number moved.

- **R1-38.** The type is compared with the id, by the command and by the trigger. On books built by commands, one statement the system reconciled. Three reconciliations more of that statement are written by raw SQL, one after another, with `insert_reconciliation` of `server/ledger/tests/banking.py:499-526`, each with the first one's four figures and, as its `reconciled_by_id`, the id of an accountant of the test's world, so that each in its turn is the statement's latest and its figures are the books'. The first has the type `agent`, which `bank_reconciliation` takes with any `reconciled_by_id` (`server/ledger/migrations/0005_bank.py:98-100`): that accountant's call of `review_bank_reconciliation` for it ends `executed`, since an agent's id is no person's, whatever it equals. The second has the type `agent` too: a review of it inserted by raw SQL as the app role, with that accountant as the reviewer, is stored, since the trigger compares the type. The third has the type `staff`: the accountant's call ends `same_person`, and the raw insert is refused by the trigger. Tests: `server/signoffs/tests/test_review.py::test_an_agents_id_is_no_persons`, `server/signoffs/tests/test_tables.py::test_the_trigger_compares_the_type`.
- **R1-39.** The pages say that a record is a person's word. With stubbed answers: the Board packets page holds, in the table's card and under the table, one `p` with the sentence of part 7, for each of the four roles, with records and with none, and it stands above an open form; `div.sheet-sent` holds the sentence of part 8 under its heading, for each of the four roles, with a record and with "Not sent". Neither has a pill's class or the role of an alert, and neither holds the word "month". Each entry that is shown, the one that stands and each earlier one, on both pages, reads "Recorded by", the label, "on" and the UTC day of its `recorded_at` in words, shown with a time late in the UTC day and a day given that is another day. In the browser, both sentences are read on their pages (R1-34). Tests: `BoardPackets.test.tsx`, `Questionnaires.test.tsx`.

All of it.

- **R1-37.** `make check` exits 0 from a clean state, with `web/openapi.json` and `web/src/api/schema.d.ts` the generated ones. No file under `server/ledger/commands/`, under `server/actions/`, under `server/accounts/`, under `server/packets/` other than `api.py`, the three tests rule 4 names, `tests/test_api.py`, `tests/test_tables.py` and `tests/test_commands.py`, and the one new test file, or under `server/tenancy/` other than the one test, is changed: the founder's session reads that from the branch's diff.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

- **The gate's rules for the server's tests** (the row `make test` of `CLAUDE.md`). Every new server test is rolled back: it commits nothing, the tests of the demo among them, as `server/agents/tests/test_close_demo.py` is. So no file of this piece holds both a test that is rolled back and one that commits, and `server/homeagent/tests/test_gate.py` passes as it is. No test starts a thread, so none asserts that a thread is still blocked and none is marked `serial`; if the build finds it needs such a test, the test is marked `@pytest.mark.serial` directly under a comment that begins `# serial:` with its reason. No marker is added. No test is skipped, and no `skip` or `xfail` is written: a skipped test fails the side-by-side gate by its count. A test that counts statements compares two counts made inside itself, so that it holds on any worker. A test that fails side by side is a finding: it is made safe in its own file and the founder's session is told, and it is never run again to get a pass. A test is debugged with `make test JOBS=1`. `make check` leaves no `homeagent_test`, so `scripts/test_db.sh` builds it again before a test is run by hand.
- Server, the app: R1-1 to R1-3 and the command's half of R1-38 in `server/signoffs/tests/test_review.py`, the trigger's half in `test_tables.py`; R1-5 in `test_does_not_block.py`; R1-6 in `test_packet_signoffs.py`; R1-7 in `test_sheet_sent.py`; R1-8 in `test_days.py`; R1-9 in `test_only_a_person.py` and `test_registry.py`; R1-10 and R1-11 in `test_tables.py`; R1-12 in `test_standing.py`; R1-13 in `test_nothing_changes.py`; R1-18 in `test_readings.py`; R1-19 in `test_things.py`; R1-36 in `test_sends_nothing.py`. The books are built with the helpers of `server/ledger/tests/`, `server/packets/tests/support.py` and `server/agents/tests/lender_support.py`, and the two companies of `server/conftest.py`.
- Server, the readings: R1-4 and R1-14 in a new file `server/ledger/tests/test_bank_review_api.py`; R1-15 and R1-16 in a new file `server/packets/tests/test_signoffs_api.py`; R1-17 in a new file `server/agents/tests/test_sheet_signoffs_api.py`.
- Server, the demo: R1-21 and R1-22 in `server/signoffs/tests/test_demo.py`, as `test_close_demo.py` loads the demo on the small world.
- Screens, Vitest: R1-24, R1-25 and its part of R1-31 in `Bank.test.tsx`; R1-26, R1-27 and its parts of R1-31 and R1-39 in `BoardPackets.test.tsx`, each with `listRoutes`; R1-29, R1-30 and its parts of R1-31 and R1-39 in `Questionnaires.test.tsx`; R1-32 in `states.test.ts`, `commands.test.ts`, `AuditLog.test.tsx` and `words.test.tsx`; R1-33 in `look.test.tsx`, `pills.test.tsx` and `styles.test.ts`. The tests run in the zone `web/vite.config.ts` names, and a test that needs another sets it with `zoneForThisTest`. A test of a form that presses a key where the page must not hear it puts the keyboard where the page listens first (Bills page rule 9).
- Browser: R1-34 and R1-35.
- `make check-years` is not asked for: the piece changes nothing of the books, the replay, an oracle or `prove_years`. `make check-prod` is, since `server/homeagent/settings.py` and `server/world/demo.py` change.
- After the tests pass, at least thirty deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them, each with its criterion:
  1. the handler's check for the person who reconciled left out, so that the call fails in the database and does not end `same_person` (R1-2);
  2. the person who reconciled found by the id alone, with the type not compared, in the handler (R1-38: the review of a reconciliation of the type `agent` that holds the reviewer's id then ends `same_person`);
  3. a person who paid a bill of the month refused (R1-2);
  4. `read_only` added to the review's roles (R1-2);
  5. the review's unique key and the handler's check for a second review both left out (R1-3, R1-10);
  6. a review accepted for a reconciliation that is not the statement's latest (R1-3);
  7. a review accepted for a reconciliation whose figures are no longer the books' (R1-3);
  8. the reading showing the review of an earlier reconciliation of the statement (R1-3, R1-14);
  9. the count taken over the company, with the association not compared (R1-4);
  10. the month's last day left out of the count, by `<` for `<=` (R1-4);
  11. every payment of the month counted, whoever made it (R1-4);
  12. the count stored with the review, so that a later payment does not show (R1-4);
  13. `close_conditions` made to ask for a review (R1-5);
  14. `accountant` added to the roles of `record_answer_sheet_sent` (R1-7);
  15. a day before the packet was made accepted (R1-8);
  16. the packet's time compared as a time and not as its UTC day, so that the day it was made is refused (R1-8);
  17. a day in the future refused (R1-8);
  18. `CURRENT_DATE` taken where `given_on` is left out (R1-8);
  19. `agent_may_execute` left at its default on one command (R1-9);
  20. the refusal of a caller that is no staff member left out (R1-9);
  21. the trigger that refuses the one who reconciled left out of the migration (R1-10);
  22. the trigger that refuses an update left off one table (R1-10);
  23. `reconciliation_review` left out of one truncate of `test_bank_tables.py`, so that the owner role's truncate is refused for the reference and not by the trigger (R1-10);
  24. the same-company reference to `staff_user` left off one table (R1-10, R1-11);
  25. the fence not forced on one table (R1-11);
  26. the row with the latest day made to stand, and not the row recorded last (R1-12);
  27. an earlier row left out of a reading (R1-12);
  28. `review` set inside `reconciliation_body`, so that a new packet holds it (R1-15, by the new test and by `server/packets/tests/test_commands.py`);
  29. the two lists added to one packet's reading (R1-16, R1-28);
  30. a packet's records read by one statement for each packet (R1-16);
  31. the company's name left out of the reading and taken from the page's session (R1-17, R1-29);
  32. a recorder's label read from the email and not through `staff_label` (R1-18);
  33. one command left out of `RULES`, and listed in `NO_THING` in its place (R1-19);
  34. a target built from the payload's id for a packet that was not read (R1-19);
  35. the reconciliations read once for each entry of a page (R1-19);
  36. the two steps put before `n1`'s two (R1-21);
  37. the review's seed run as the system actor (R1-21);
  38. a seed sending its command where a visitor's row is there (R1-22);
  39. the label worked out in the page from an email (R1-24);
  40. "Not reviewed" drawn as an amber pill (R1-24, R1-33);
  41. the Bank page asking who is signed in with a request of its own (R1-24);
  42. the button offered to the person who reconciled (R1-25);
  43. a review sent by one press, with no confirmation (R1-25);
  44. `given_to` set as HTML (R1-26);
  45. a column headed "Given this month" (R1-26, by the seven headers);
  46. the form of a record drawn above the table, or after the list (R1-26, R1-27);
  47. a form open when the Board packets page opens (R1-27);
  48. the rows' buttons drawn while the packet's form is open (R1-27, and R1-35 by `zz-waits-first.spec.ts`);
  49. the block drawn outside `div.answer-sheet`, and the block not displayed on paper (R1-29);
  50. a sentence added to the block (R1-29);
  51. `div.sheet-sent` printed (R1-30);
  52. `WAITING_KEY` invalidated after a packet is recorded as given (R1-31);
  53. "Not given" written as a text of `BoardPackets.tsx` and not taken from the table (R1-32);
  54. the done phrase of one command written as its proposed phrase, and a phrase written with a comma (R1-32, and R1-35 by `zz-words.spec.ts`);
  55. a rule of the Bank page's new classes written without `.bank-page` (R1-33);
  56. the cell of **to whom** held on one line, so that the table is wider than its card (R1-34);
  57. the browser file's review recorded for February and not for January (R1-35, by the photograph's test, and R1-34 by the fourth test);
  58. the type not compared in the trigger, so that a review of a reconciliation of the type `agent` that holds the reviewer's id is refused by the database (R1-38);
  59. a caller that is no staff member refused by a `CommandError` with a code of its own, so that the system actor's call ends `rejected_invalid` (R1-9);
  60. the fixture's review made by a second staff member the fixture gains (R1-20, by `server/accounts/tests/test_bootstrap.py` and the fence test's `staff_user`);
  61. the helper of `server/packets/tests/test_commands.py` left as it is, with `review` in the answer it builds from (R1-15: the test fails, which shows that it reads the whole answer);
  62. a row's button given an `aria-label` that holds "this month's packet" (R1-26, and R1-34 by the label "Month");
  63. the sentence that the product sent nothing left off the Board packets page, and the one of the sheet drawn as an alert (R1-39);
  64. the day a record was recorded taken from the day the person gave (R1-39);
  65. "Make a packet" not drawn while a form of a record is open, so that the table moves (R1-27);
  66. the form of a record on the Board packets page given a width of its own, so that its right edge is past the window at 390 by 844 (R1-34, the fourth test, by the form's own box: the document does not widen, since the table's card scrolls);
  67. `div.review-action` displayed on paper (R1-33);
  68. on the sheet's form, `UNKNOWN` shown where the questionnaire could not be fetched again, so that the page says it was fetched when it was not (R1-30). The Bank page and the Board packets page have no such words: each shows its own failure there, which R1-25 and R1-27 hold.

Estimate: about 70 server tests, about 55 Vitest tests, one new browser file of four tests, one new test of photographs, and the edits rule 4 lists.

## Shared files this piece may change

This list is closed.

| Path | What changes |
|---|---|
| `server/signoffs/migrations/0001_initial.py` | new: the one migration, as part 1 writes it. The founder's folder, allowed here for that |
| `server/homeagent/settings.py` | `"signoffs"` added to `INSTALLED_APPS`, after `"vendors"`. Nothing else |
| `server/ledger/api.py` | the reconciliation's reading alone: `review` in `ReconciliationOut`, the id as a last name of `StoredReconciliation` and in `reconciliation_view`, and the call of the reading in the endpoint. Nothing of `reconciliation_body`, `ReconciliationStateOut`, `BillActorOut`, `build_reconciliation`, the bills, the cash, the trial balance, the entries, the check register or the general ledger |
| `server/packets/api.py` | the list alone: two names in `BoardPacketItemOut`, and the call of the reading. Nothing of one packet's reading |
| `server/agents/api.py` | one questionnaire's reading alone: two names in `QuestionnaireSheetOut`, and the call of the reading. Nothing of the lists, the runs or the drafted reports |
| `server/audit/things.py` | three rules and four rows of `RULES`, two readers in `_TABLES`, the month in `_read_packets` with the row `_make_board_packet` unpacks, and the docstring's list of the tables. No kind, no page and no name of `ThingOut` |
| `server/work/tests/test_things.py` | the edits rule 4 lists |
| `server/conftest.py` | in `build_company`, the actor of the one call that reconciles (`:498`), which becomes the system actor, and its result, which is kept; the four commands at its end; the five names of `CompanyData` with their comment; and the docstring of `two_companies`, which says what the fixture holds. No staff member is added |
| `server/tenancy/tests/test_fence.py` | the edits rule 4 lists. The founder's folder, allowed here for that |
| `server/world/tests/loading.py` | `expected_counts` gains the four tables with 0 |
| `server/ledger/tests/test_registry.py` | the tuple of command packages gains `"signoffs.commands."`, and the comment its number, nine |
| `server/ledger/tests/test_bank_api.py`, `test_bank_tables.py`, `server/packets/tests/test_api.py`, `test_tables.py`, `test_commands.py`, `server/agents/tests/test_lender_api.py`, `test_lender_tables.py` | the edits rule 4 lists |
| `server/world/demo.py`, `server/world/management/commands/load_demo.py` | the two steps and the docstring; the docstring and the `help` |
| `server/world/tests/test_load_demo.py`, `test_demo_year_and_packet.py`, `test_vendor_records_demo.py`, `server/agents/tests/test_lender_demo.py`, `test_report_demo.py`, `test_runs_demo.py`, `test_close_demo.py`, and the demo tests `w1` and `n1` add | the count of steps, the commands a whole load executes, and the lines a load ends with, as rule 4 lists |
| `scripts/check_prod.sh` | the four readings of part 10 in the database, and its head comment |
| `docs/hosting/railway.md` | the number of steps it quotes, what the demo gained, and one line of the walk |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/api/commands.typecheck.ts` | two calls for each of the four commands, after the last call that is there |
| `web/src/pages/Bank.tsx`, `BoardPackets.tsx`, `Questionnaires.tsx` | as parts 6, 7 and 8 say |
| `web/src/states.ts`, `web/src/states.test.ts` | the three constants of words, and the edits rule 4 lists. No state, colour or function changes |
| `web/src/commands.ts`, `web/src/commands.test.ts` | four rows |
| `web/src/pages/AuditLog.test.tsx`, `web/src/words.test.tsx` | the edits rule 4 lists |
| `web/src/styles.css`, `web/src/styles.test.ts` | rules for the new parts and for paper, with no colour and no value added; the six classes in the two lists of the money pages' classes; new tests |
| `web/src/pages/Bank.test.tsx`, `BoardPackets.test.tsx`, `Questionnaires.test.tsx`, `web/src/pills.test.tsx`, `web/src/look.test.tsx` | the new tests, and the edits rule 4 lists |
| `web/e2e/lender-questionnaire.spec.ts`, `board-report.spec.ts`, `zz-look.spec.ts` | the edits rule 4 lists |
| `docs/progress/r1-who-checked-and-what-was-sent.md`, `docs/decision-logs/0068-r1-choices.md` | new, the build's own |

New: `server/signoffs/` (`__init__.py`, `apps.py`, `models.py`, `standing.py`, `reading.py`, `commands/` with its four commands, `management/commands/seed_packet_signoffs.py` and `seed_reconciliation_review.py`, `migrations/`, `tests/`); `server/ledger/tests/test_bank_review_api.py`; `server/packets/tests/test_signoffs_api.py`; `server/agents/tests/test_sheet_signoffs_api.py`; `web/e2e/who-checked.spec.ts` and its helper `web/e2e/who-checked-file.ts`. No two files of a folder of the screens differ only in the case of their names (monthly list rule 8).

Not changed, and this list is closed too: every migration that exists; `server/actions/`, its tests among them: the four commands are refused to the system actor by `CommandDenied`, which is there, and no command or seed of this piece runs as the system actor; `server/tenancy/` but for the one test; every file under `server/ledger/commands/`; `server/ledger/models.py`, `status.py`, `bank.py`, `cash.py`, `posting.py`, `balances.py`, `statements.py`, `statements_api.py`, `vendors_api.py`, `checks.py`, and `w1`'s `due.py`; `server/packets/models.py`, `content.py`, `commands/` and `management/`; `server/agents/` but for `api.py` and the tests named; `server/work/` but for the one test; `server/accounts/`, `server/audit/api.py`, `server/portal/`, `server/documents/`, `server/vendors/`; `server/world/` but for `demo.py`, `load_demo.py` and the tests named; `server/homeagent/api.py`, `urls.py`, `screens.py`; `db/`; the `Makefile`; `scripts/` but for `check_prod.sh`; a Compose file, a `Dockerfile`; `web/src/shell/`, `web/src/App.tsx`, `web/src/session.ts`, `web/src/dates.ts`, `web/src/times.tsx`, `web/src/today.ts`, `web/src/money.ts`, `web/src/idempotency.ts`, `web/src/things.tsx`, `web/src/work.ts`, `web/src/csv.ts`, `web/src/download.ts`, with their tests; `web/src/pages/BoardPacket.tsx`, `BoardPacket.test.tsx`, `board-packet-v1.sample.json`, `statementTables.tsx`, `packetText.ts`, `packetHolds.ts`, `BoardList.tsx`, `reportCsv.ts`, `CloseDesk.tsx`, `MonthControl.tsx`, `Statements.tsx`, `Work.tsx`, `AuditLog.tsx`, `n1`'s `Staff.tsx` and every other page but the three; `n1`'s `web/src/names.test.ts`; `web/src/closeDeskFiles.test.ts` and `i2`'s `web/src/inboxFiles.test.ts`; `web/vite.config.ts`, `web/src/test/`; `web/e2e/bank.spec.ts`, `board-packet.spec.ts`, `bills.spec.ts`, `zz-money-pages.spec.ts`, `zz-monthly-list.spec.ts`, `zz-rows.spec.ts`, `zz-waits-first.spec.ts`, `zz-words.spec.ts`, `zz-print.spec.ts`, `zz-navigation.spec.ts`, `zz-association-in-view.spec.ts`, `zz-small-window.spec.ts`, `zz-work.spec.ts`, `zz-vendors.spec.ts`, `zz-vendor-records.spec.ts`, `zz-bills-trial-balance.spec.ts`, `w1`'s `zz-due.spec.ts`, `n1`'s `zz-names-and-records.spec.ts` and `zz-names-file.ts`, and every other browser file but the three named and the new one; `web/playwright.config.ts`, `web/playwright.close.config.ts`, `web/e2e-close/` and `i2`'s `web/e2e-inbox/`; every spec; `CLAUDE.md`.

## Rules for this piece, on top of the parent's

1. Four tables, one migration, four commands, and no more. No table of another app gains a column, and no index, no dependency, no job, no endpoint and no kind of work is added. If the piece seems to need one, stop and report.
2. Nothing is sent to anyone, by email or otherwise, and no file is kept with a record or made of one. No code of this piece opens a connection to anything but the database.
3. The ledger rules bind, and no test of a ledger rule is weakened. No command of the ledger changes, none reads a record of this piece, and `close_conditions` is as it is. The close desk's files are not changed.
4. An existing test is changed only in these places, each change listed in the progress file with its file, line and reason; any other change to an existing test is a reason to stop and report. No test is weakened, skipped or deleted. Every line named here was read on `main` at `fe54147`, at the lines named; `r1-notes.md` says which tests were read whole and which around those lines, and the build reads each whole before it changes it. A line in a file `i2`, `w1` or `n1` changes is found by what it holds.
   - `server/ledger/tests/test_bank_api.py`: `:63-73`, the set of the answer's names gains `review`; `:155-228`, the whole answer gains `"review": None` after `:227`; `:296-329`, the answer compared without its `reconciliation` is compared without its `review` as well, and a line holds `review` to the id of February's reconciliation, the system as the one who reconciled, and three nulls. Reason: the reading is widened. `:438-444` is not changed: the id is a last name with a default.
   - `server/ledger/tests/test_bank_tables.py`. `:141-144`: `BankReconciliation` leaves the tuple of the tables the ORM's delete reaches the database for, and its comment says so; a line holds that the ORM's delete of the fixture's reconciliation raises `ProtectedError`, since the fixture's review references it. `:249`, `:251` and `:252`: each of the three truncates that names `bank_reconciliation` names `reconciliation_review` after it, so that the owner role is refused by the trigger, as that test holds; and one statement more, `TRUNCATE bank_reconciliation` alone, is held to `NotSupportedError` with "foreign key", as `server/agents/tests/test_lender_tables.py:336-342` holds of a questionnaire. Reason: a review references a reconciliation. The app role's statements (`:128-130`) are not changed: they end "permission denied" first.
   - `server/agents/tests/test_lender_tables.py`. `:181-186`: the ORM's delete of the sheets is held to `ProtectedError`, and the draft's stays as it is, with the comment brought to that. `:319`: the truncate of the sheets names `answer_sheet_delivery` after them. `:320-326`: the truncate of the three names it too. One statement more, the sheets alone, is held to `NotSupportedError` with "foreign key". Reason: a delivery references a sheet. `:162-167`, the app role's, and `:327`, with `CASCADE`, are not changed.
   - `server/packets/tests/test_tables.py`. `:96-98`: the ORM's delete of the packets is held to `ProtectedError`, and the comment no longer says that nothing references a packet. `:278` and `:280`: the two truncates with no `CASCADE` name `packet_delivery` and `packet_ratification` after `board_packet`; `:279` stays. One statement more, the packets alone, is held to `NotSupportedError` with "foreign key". The docstring (`:270-272`) says so. Reason: a delivery and a ratification reference a packet. `:85-86`, the app role's, and `:292-299` are not changed.
   - `server/packets/tests/test_api.py:57`: `ITEM_KEYS` gains `deliveries` and `ratifications` at its end. Reason: an item is widened. `PACKET_KEYS` (`:44-56`) and the list's three names (`:80`) are not changed.
   - `server/packets/tests/test_commands.py:120-138`, the helper `_reconciliations`: the statement that takes the three keys out of the endpoint's answer (`:136`) takes `review` out as well, and the docstring (`:123-126`) says four keys. Reason: a review is no part of what a packet saves (packet rule 1), so the helper leaves `review` out as it leaves the three. The two comparisons that use it (`:217-219`, `:339-341`) are not changed, and neither is `:836`, which holds `reconciliation_body` to `build_reconciliation`: `review` is set outside both.
   - `server/agents/tests/test_lender_api.py:434-488`: the expected sheet gains `company_name` and `"deliveries": []`. Reason: the sheet's answer is widened.
   - `server/work/tests/test_things.py`, in `test_an_entry_of_every_command_names_what_the_table_states` alone. `:1184`: the call that reconciles keeps its result, the reconciliation's id, which it discards today. After `:1190`: a review of that reconciliation, by a staff member of the test's world who is not the admin, handed to `did` as its third argument, with the thing that reconciliation's own entry is held to. After `:1256`: `record_packet_given` and `record_packet_ratified` for the packet of `:1245`, on the UTC day its row holds, each with the packet's thing. `:1330`: the call that finalizes keeps its result; after `:1356`: `record_answer_sheet_sent` for that sheet, with the questionnaire's thing. Reason: `:1440` holds every command of `RULES` to an entry made there. No other test of that file changes.
   - `server/ledger/tests/test_registry.py:131-142`: one package more, `"signoffs.commands."`, after the one `n1` adds, and the comment's number, which is then nine.
   - `server/tenancy/tests/test_fence.py`: the comment at `:34-58` gains its lines; `:63-64`, `command_result` and `audit_entry` each rise by four, from what they then hold; four rows after `:155`; eight references after `:270`. Reason: the fixture runs four commands more. `:25`, `staff_user`, is not changed: the fixture gains no staff member.
   - Not changed, though they count the fixture's staff: `server/accounts/tests/test_bootstrap.py:174`, `:197` and `:198`. The fixture's company holds one staff member, as before.
   - A test `i2`, `w1` or `n1` adds, which was not there to be read. Where one holds a number or a list of the fixture's commands or of its audit entries, the line is brought to the four commands and the four entries this piece adds, and is listed in the progress file with its file, its line and this reason. By their specs none should: `n1` has its new tests count what the fixture holds from the fixture, and its tests of `GET /api/staff` and of `GET /api/audit/actors` (N1-7, N1-11, N1-24) meet the staff and the actors they were written for, since this piece gives the fixture no staff member and no actor. One case more is foreseen: `n1`'s N1-11 and N1-13 want a reconciliation a staff member made, and a test of them may take the fixture's, which this piece hands to the system actor. A test on `main` that holds the fixture's reconciliation to a staff member is brought to make that reconciliation itself: it reconciles the fixture's statement again as that person, an admin or an accountant, with `reconcile_bank_account`, before the lines that read it, and changes on those lines and no others; each such test is listed in the progress file with its file and its lines. The command carries a second reconciliation of a reconciled statement out, with no check that the statement has one or that its month is open (`server/ledger/commands/reconcile_bank_account.py:67-106`); the reading shows the latest row by its id, with that person as `by` (`server/ledger/api.py:1009-1029`); and `server/ledger/tests/test_bank_api.py:371-376` holds both on books of its own. The fixture's review stays with the system's reconciliation, and a packet such a test needs is made after the second one. The founder's session names the exact tests when it confirms this spec's lines again, after `n1` is on `main`. If a test of the three fails for anything but these, stop and report.
   - `server/world/tests/loading.py:185`: four tables with 0 after it. Reason: the loader records none.
   - `server/world/tests/test_load_demo.py`: `:50-56`, the comment and the number of steps; the docstring of `expected_steps` (`:71-78`) and its two lines more after the last it then has (`:151` on `main`); `:803-816`, the names of the last steps gain the two; `:839`, `:842`, `:885`, `:887`, `:889`, `:901`, `:913`, `:914`, `:951`, `:988` and `:1039`, the number in a quoted line; `:895`, the tuple gains the new number; `:907`, the first number refused; `:994`, the list gains the two, with its docstring. Neither step writes a report, so `REPORTING` (`:66`) is not changed. Reason: the demo has two steps more.
   - `server/world/tests/test_demo_year_and_packet.py`: `:61-69`, the comment and the number; `:248-263`, the comment and the sum, which gains three. `server/agents/tests/test_lender_demo.py`: `:53-61`; `:286-292`, the comment and the sum; `:293-311`, the places of the lines counted from the end, with the two new lines last. `test_report_demo.py`: `:45-51`; `:244-249` and `:400-405`, the comments and the sums; `:250-275`, the places. `test_close_demo.py`: `:56-60`; `:170-176`, the comment and the sum; `:177-190`, the places. `test_runs_demo.py:35-37`. `server/world/tests/test_vendor_records_demo.py`: `:39-41`; `:166`, the sum; `:167-171`, the places. `w1`'s and `n1`'s demo tests: the number of steps, the sum and the places, where each holds them. Reason for all: a whole load runs two steps more and executes three commands for them.
   - `web/src/pages/Bank.test.tsx:100-143`: the answer gains `review`, with the id of its reconciliation, the admin as the one who reconciled and three nulls. Reason: the reading is widened. `renderPage` (`:148-155`) and every assertion of that file are not changed: the page asks no session.
   - `web/src/look.test.tsx`: `:1112-1116`, the answer gains `review`; `:1183-1186`, after "on Dec 1, 2026" the lines " ", "by" with the admin's label, then "In balance", "Not reviewed" and "You reconciled this account. Another person records the review.", since the answer's admin reconciled and is signed in. Reason: look rule 8, which has a page's words change by a spec and that test with them.
   - `web/src/pills.test.tsx:343-367`: the answer gains `review` where the generated type asks for it, with the system as the one who reconciled.
   - `web/src/words.test.tsx`: `:107`, the comment's number; `:110`, `:158`, `:198`, four more; `:241`, `:254`, eight more; `:257`, four more in the second number; `:543-560`, the sheet gains `company_name` and `deliveries`; `:849-915`, the answer gains `review`, with a review whose time is the early one of that file, and the words of that page (`:1624-1634`) gain its day; `:1330-1352`, each item gains its two lists, one of them with a record whose free text holds no digit. Reason: the test draws one of each command and these three pages.
   - `web/src/pages/BoardPackets.test.tsx`: `:109-130`, an item gains two empty lists; `:354`, the columns gain "Given to the board" and "Ratified"; `:355-365` and `:1616-1627`, each packet's row gains its two cells, "Not given" and "Not ratified" with the words of the cell's button after them for the person of that test; `:1634-1637`, the cell "No packet yet" spans six, with the comment above it; `:1212`, the page's buttons are "Make a packet" and then the rows' six; `:1237`, with no month closed the page has no button but the rows' six, and "Make a packet" is not among them; `:2441-2443`, the rows' six stand between the two buttons it names. Reason: the table is widened, and a packet's row offers two buttons to the three roles. `:920-926` is not changed: while the packet's form is open no row's button is drawn. `:688`, `:1255` and `:1581`, a read-only member's, are not changed.
   - `web/src/pages/Questionnaires.test.tsx`: `:205-220`, a sheet gains `company_name` and an empty `deliveries`; `:483` and `:490`, the buttons of a finalized questionnaire are "Print" and, for an admin and a manager, "Record that it was sent"; `:584`, `:1274`, `:1507` and `:2002`, the same two for the manager and the admin of those tests; `:1762`, the same by role. Reason: the sheet's page gains one button for two roles. `:1740-1744` and `:1763-1764` are not changed: the block holds no `dd`, and the button stands outside the sheet.
   - `web/src/states.test.ts:380`: the words the scan looks for gain the five of `SIGNOFF_WORDS`. `:209` is not changed.
   - `web/src/commands.test.ts`: the table written out gains `record_answer_sheet_sent` before `record_bank_item` (`:191`), the two of a packet after `record_owner_payment` (`:201`), and `review_bank_reconciliation` after `reverse_journal_entry` (`:223`); `:276`, four more; `:310`, the comment; `:312` and `:340`, four more; `:371-373`, four, four and eight more.
   - `web/src/pages/AuditLog.test.tsx`: `:103-155`, the list gains "Record a board's ratification" after "Record a bill" (`:140`), "Record a packet given to the board" after "Record a governing document" (`:143`), "Record an answer sheet sent" before "Record an owner's payment" (`:148`), and "Review a bank reconciliation" after "Reverse a journal entry" (`:151`), each where A to Z puts it among the phrases the list then holds; `:276`, four more; `:477`, the comment's number.
   - `web/src/styles.test.ts`: `:1141-1157` and `:1915-1931`, the two lists gain the six classes of part 12. No other line it holds changes, and it gains tests.
   - `web/e2e/lender-questionnaire.spec.ts:198`: the buttons beside the sheet are "Print" and "Record that it was sent". Reason: the manager of that test may record. `web/e2e/board-report.spec.ts:215-221`: the cells of January's row gain two, "Not given" and "Not ratified", each with the words of its button. Reason: the row is widened.
   - `web/e2e/zz-look.spec.ts`: seven names more in `NAMES` (`:50-116`), the counts in its head comment (`:14-33`), and the new test before its last (`:1869`); `:1043-1153`, the made-up month of `43` gains `review: null`; `:1686-1697`, a made-up packet of `59` gains two empty lists. Reason: the two made-up answers are of readings this piece widens, and the page reads an item's lists.
   - Not changed, though they read these pages: `web/src/times.test.tsx:290-293`; `web/src/pages/BoardPacket.test.tsx`; `web/e2e/bank.spec.ts`, `board-packet.spec.ts:387-396`, `zz-money-pages.spec.ts`, `zz-monthly-list.spec.ts`, `zz-rows.spec.ts`, `zz-waits-first.spec.ts`, `zz-words.spec.ts`, `zz-print.spec.ts`, `zz-navigation.spec.ts`, `zz-association-in-view.spec.ts`, `zz-small-window.spec.ts`, `zz-work.spec.ts` and `web/e2e-close/close-desk.spec.ts`.
5. The packet rules bind. Nothing a packet holds changes, nothing is added to a packet's page or to what it prints, and `reconciliation_body`, `ReconciliationStateOut` and `BillActorOut` are not changed. The questionnaire rules bind: a sheet is read and never changed, and a text a person typed is shown as text.
6. Each rule of this piece has one place: which row stands in `server/signoffs/standing.py`; whether a reconciliation is current in `server/ledger/status.py`, where the review's command asks it; a person's label in `server/audit/api.py`, asked through that module when a reading is asked; and what a call names in `server/audit/things.py`. The readings read and write nothing, read no clock, and run inside the company's fence. The founder's session reads the code for this at the merge.
7. The look rules bind. No colour is written outside the first block and no value is added to it; no image, font or icon file; nothing the server sends is set as HTML; no state of this piece is a pill; a table stands in a card that scrolls sideways; a form stands behind a button and opens in place; a column widens nothing; and every rule for the Bank page begins with `.bank-page`.
8. The monthly list rules bind. The Board packets page keeps its order, nothing on it but the packet form's field is named with the word "month", and a test that draws the page with a closed month answers the list's two reads.
9. The existing browser files meet the world they expect. The browser file records its review for January, so that February is as every later file reads it, and no file but the three named is changed.
10. No model is called. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
11. Made-up data only: made-up names of people, addresses at `example.com` only, and nothing copied from another product. The clean-room rule of `CLAUDE.md` holds: do not open the site of a maker of software for associations, for property management or for accounting. The block's words are this spec's own, and no page quotes a form or a statute.
12. Choices this spec leaves open go in `docs/decision-logs/0068-r1-choices.md`. Progress goes in `docs/progress/r1-who-checked-and-what-was-sent.md`: each line that was found by what it holds, with where it stood; the edits to existing tests, those to a test `i2`, `w1` or `n1` added among them; the paths changed; how long `make test` took on the branch's first commit and on its last, since the fixture runs four commands more for each company in every test that uses it; the Bank page's text in `look.test.tsx` line by line against the text before; the entries each load of `make check-prod` gains; the deliberate breaks; what was looked at in `86` to `92` and in `05`, `07`, `20`, `42`, `46`, `54`, `59`, `65` and `67`; what was not verified; and the text proposed for `CLAUDE.md`. The build does not change `CLAUDE.md`.

## Known limits accepted for this piece

- A review says that a person recorded one. The product does not show that the person read the bank's statement, and keeps no file of it.
- A reconciliation has one review, and a review cannot be taken back. A review recorded by mistake stays until the account is reconciled again, which leaves a reconciliation that is not reviewed. A statement of a closed month can be reconciled again, as it could before this piece.
- The reviewer may be a person who paid bills, or who approved them: the page states the payments and says nothing of approvals. The count is of the association's payments dated in the month, from either cash account, whichever account the page shows. A payment the system recorded counts for nobody.
- The count is of that one month and of nothing else. The source speaks of a responsibility, and the page states a month's fact: a person who pays this association's bills in every month but this one reads "made no payment", and so does a manager, whose role cannot pay at all. The sentence does not say that the reviewer has nothing to do with payments.
- The rule holds logins apart, and not people. One person with two logins is two people to the product, and can reconcile under one and review under the other.
- "Not reviewed" is seen only by a person who opens that account and that month. Nothing lists the reconciliations that are not reviewed, and nothing counts them.
- A reconciliation the system or an agent made has no person to refuse, so anyone of the three roles may review it. In the demo and in the replayed world every reconciliation is the system's.
- A day in the future is accepted. The day a packet was made and the day a sheet was finalized are UTC days, the days the pages show, so a person west of UTC who types their own evening's day can be refused. A ratification's day is not held against the day the packet was given. A day's field starts empty.
- The later row stands, so the product cannot tell a correction from a second sending: a packet given by email and then on paper reads as given on paper, with the email as an earlier record. Which row was recorded last is read from the ids, which rise with time: two rows recorded within the same thousandth of a second may stand in either order. The same person recording the same values again at once sends a replay and adds no row.
- **To whom** is a text a person types. Nothing stops a real name or address from being typed there. The product holds no board's members and no minutes, and does not know who was at a meeting.
- The preparer's block shows the person's label and the company's name as they are when the sheet is opened. A staff member who is given a name later is shown by it on every sheet. The block holds no title, no phone number and no address: the product holds none for a person.
- A packet's own page still names the one who reconciled by the email address the packet saved, as `n1` leaves it: a packet's content is not changed by this piece, and a packet says nothing of a review.
- A finalized questionnaire that is not sent is finished on the list and is no kind of work. The list of the questionnaires does not say which sheets went out.
- "Not given" does not say that a board was not given a packet: it says that nobody recorded it here. A record is a person's word and nothing proves it: the page says so in one sentence, and shows the day each entry was recorded, which is a UTC day.
- While the form "Make a packet" is open, a row's two buttons are not drawn. While a form of a record is open, "Make a packet" and every row's button are disabled.
- The line on what a record is and the form of a record stand inside the table's card. On a small window, where the table scrolls sideways inside that card, they scroll with it.
- An agent's call of one of the four commands ends as a proposal. No agent of the product makes one.
- On the hosted demo the days of the records are days of the copy's own load, in 2026, beside a month of 2025: the packet was made on that day.
- A seed leaves a visitor's record standing, and adds none of its own beside it.
- The tests' fixture reconciles its one statement as the system actor from this piece on, so the fixture's packet holds a reconciliation by the system. A test that wants a person's reconciliation makes one on books of its own, as every such test does today.
- The Board packets list is not designed for paper. How the new parts look is judged from seven photographs, in Chromium only.

## Rollback Plan

Revert the merge commit. The three pages and the three readings are then as they were, and the three table tests hold what they held. The migration has reverse SQL; until it is run backward the four tables and their rows stay, and nothing reads them, but the owner role's plain truncate of a table they reference is still refused for the reference. On a hosted copy the two steps are gone from the list at the next release, the rows they recorded stay, and no step that remains needs them. No books change in either direction, and no packet and no sheet was changed going forward.

## Effort Estimate

About seven days, as one piece. It is three small pieces' worth of work under one name, the review, a packet's two records and the sheet's record with its block, which share an app and a pattern; the founder's session keeps them together. The review, with its table, its trigger, its command, the Bank reading, the Bank page with its confirmation, the fixture's review and their tests, is two days. A packet's two records, with their tables, their commands, the rule of which row stands, the list's reading, the two columns, the two forms and their tests, are a day and three quarters. The sheet's record and the block, with the reading and the page, are a day. The rules of what a call names, the demo's two steps and the readings of `scripts/check_prod.sh` are three quarters of a day. The edits to existing tests, about 130 places in some 40 files, are three quarters. The browser file of four tests, the photographs, the sixty-eight deliberate breaks and the two gates are the rest. No paid call. These are estimates, not measurements: the earlier draft's five days did not count the edits to existing tests, the breaks or the gates at their length.

## Out of Scope

- Sending anything, by email or otherwise, and any reminder.
- A file attached to a record: a bank's statement, a packet as it was sent, a sheet as it went out. And a record in one of the files the screens make.
- A board's members as data, and minutes.
- A review as a condition of closing a month, and as a kind of work.
- A rule on who may review beyond the one this piece has: no rule on who paid, who approved or who posted.
- A fee for a questionnaire.
- A statement of good faith, and any other legal wording.
- A staff member's title, phone number or address.
- Flags on stale outstanding items.
- The Audit log's file and each agent's record, which are `n1`'s.
- Taking a review back, and a second reviewer.
- A change to what a packet holds, the one who reconciled among it.
- `CLAUDE.md`, which is the founder's.

## Related

- The research: `Homeagent staff screens improvements` (the paragraph on piece 9, and the rows **Bank reconciliation**, **Board packets** and **Lender questionnaires**), and `domain_expectations.md` (sections 1, 4 and 5), with their sources.
- `docs/decision-logs/0058`, which orders the nine pieces: this is the second half of piece 9.
- `docs/specs/v2-vendor-records.md` (the form of this spec, commands for a person only, and which row stands), `docs/specs/m1-7-bank-reconciliation.md` (what a reconciliation stores), `docs/specs/u6-money-pages.md` (the Bank page), `docs/specs/m3-2-board-packet.md` (a packet, its versions and what prints), `docs/specs/m4-6-lender-questionnaire.md` (finalizing, the answer sheet and what prints), `docs/specs/m4-5-1-close-desk.md` (who reconciles at the desk), `docs/specs/m1-6-vendor-payments.md` (who pays a bill), `docs/specs/m0-2-actions-audit.md` (commands, keys, who may call), `docs/specs/h1-demo-hosting.md` and `h2-demo-year-and-packet.md` (the demo), `docs/specs/g1-server-tests-side-by-side.md` (the gate's rules for a test), `docs/specs/d1-look-of-the-screens.md` (the look).
- The seven pieces before this one: `docs/specs/u4-what-waits-first.md`, `v2-vendor-records.md`, `u5-rows-that-name-the-thing.md`, `b1-the-boards-monthly-list.md` and `i2-a-next-step-in-the-inbox.md`, with the progress files of the first four; and `w1-when-it-is-due.md` and `n1-names-and-records.md`, on `main` at their merges.
- The notes beside this spec, `r1-notes.md`: the answer to each finding of the first review, `r1-review-1.md`, what is still not verified, and what is the founder's to decide.

## What `main` held when the branch was cut

Added by the founder's session on 2026-11-30, when `i2`, `w1` and `n1` were on `main`. The text above stands as it was written, on `main` at `fe54147`; where it differs, this stands.

1. **The three were built as this spec took them**, in the places it leans on: the counts of its table "The counts this spec starts from" under "With `i2`, `w1` and `n1`" are what `main` holds, 52 registered commands and 56 names, 53 commands and 55 audit entries of the fixture with one staff member, 64 steps of the demo, 16 files named `zz-….spec.ts`, 83 photographs by `zz-look.spec.ts` through `85`, and the decision logs through `0067`. Where each build left its spec is in its progress file and in the last section of its spec.
2. **`scripts/check_prod.sh` has no step that takes an app's migration back and forward.** `i2` gave it one and it was taken out with `w1`: taking one migration of an app back takes every later one back with it (inbox rule 10 of `CLAUDE.md`). This piece adds none. Its migration is shown on loaded data in its own build, on the builder's development database, with the rows of the tables beside it hashed before and after.
3. **A heading whose words stand inside another's is found by its exact name** (look rule 9): `web/e2e/portal.spec.ts` was brought to that. A browser file of this piece does the same.
4. **The browser files take a staff member's label from `web/e2e/zz-names-file.ts`** and write no name of the world themselves (name rule 10). The walk of `docs/hosting/railway.md` has seventeen lines, and this piece's stands after them.
5. **The case rule 4 foresees is there.** `test_every_reading_names_a_person_by_the_one_label` of `server/work/tests/test_labels.py`, which `n1` added, holds the fixture's reconciliation and the content of the packets it makes of the fixture's closed month to the first admin. With the fixture's reconciliation handed to the system actor it is brought as rule 4 says: it reconciles the fixture's statement again as that person, before the lines that read it. This is the founder's session's reading of the test and not a run. `test_a_makers_label_is_read_when_the_packet_is_opened` of `server/packets/tests/test_api.py` makes books of its own.

## Settled at the merge

Settled by the founder's session on 2026-11-30, when the piece was merged. The text above stands as it was written; where it differs, this stands.

1. **Built last and alone.** Nothing was joined at the merge: the branch was cut from `main` at `e8156e8` and `main` did not move while it was built. With this piece `main` holds 56 registered commands and 60 names in the table of phrases, nine command packages, 57 commands and 59 audit entries of the fixture for each company with one staff member, 66 steps of the demo, and 90 photographs by `zz-look.spec.ts`, `86` to `92` this piece's.
2. **A file outside both lists was changed, on the founder's session's word, given while the build ran.** `web/src/pages/BoardReports.test.tsx` draws the Board packets page and holds its words to an exact list, and rule 4 did not name it. It was brought to the two headings and the sentence under the table that part 7 adds, and to nothing else. Two more exact lists of a page's words stand in files rule 4 does name, at places it does not reach, and were brought the same way: the sheet's buttons in a test `w1` added to `web/src/pages/Questionnaires.test.tsx`, and the words of two pages in `web/src/words.test.tsx`. No assertion was taken out or made looser, and each stands. Look rule 8 of `CLAUDE.md` now says where to search.
3. **Rule 4, the two slices of the demo's tests.** `server/world/tests/test_vendor_records_demo.py` and `n1`'s `server/world/tests/test_staff_names_demo.py` each held every step after its own to take the folder alone. This piece's two steps are given an association and a month, as part 10 asks, so each loop now stops at the steps that stood there on `main`: the same five and the same two are held as before, and `server/signoffs/tests/test_demo.py` holds what this piece's two are given. That stands. One test of `n1` is renamed, since its two steps are no longer the demo's last.
4. **The case rule 4 foresaw was there, as the last section above says.** `test_every_reading_names_a_person_by_the_one_label` of `server/work/tests/test_labels.py` reconciles the fixture's statement again as the first admin and reads a packet that admin makes after it. Two sentences of that test still say that the fixture's admin made a packet before the test began, which is true and is no longer what the test reads; they are left as found.
5. **Where this spec says more than the code.** "Current State" and the proposed rule 9 say that a name added to `reconciliation_body` changes what a new packet holds. `server/packets/content.py` stores the body's `reconciliation` whole and copies the other names one by one, so that holds for `ReconciliationStateOut` and not for a name at the top of the body. Sign-off rule 9 of `CLAUDE.md` is worded as the code has it. And part 7 says that the packet's own form sends under `keyFor`: it sends each press under a key of its own and pins the call for "Try again", as it did. The records use `keyFor`, as part 7 asks.
6. **The migration** differs from part 1's text by the formatter's line breaks and by the two small functions, which are written out in each model, as that part left to Django and the formatter. It was applied, taken back and applied again once on the build's loaded development database, with nine tables beside it hashed the same at the three points. `scripts/check_prod.sh` has no step for it.
7. **Left as found, each known.** On the Bank page, where the page read again after `not_current` says "Needs reconciling again", nothing of the review is drawn, the refusal's line among it: the amber state is what the person reads, and this follows part 6's letter. The sentence for the person who reconciled and the alert for `same_person` have one wording. A record's day on either page is not bold. After a sheet's record that was carried out, if the reading that follows fails, "Recorded." stands over the answer the page held.
8. **The commits.** The three parts were built side by side and committed afterwards, in this spec's order, so the commits from `35d694d` to `6d89423` are each one part's own and no whole tree; the branch is whole from `b34c1a9`. The merge is one commit of `main`, and the gates ran on the branch's head.
9. **The amendments to the look spec** were made on 2026-11-30 and carry that day.
10. **Text for `CLAUDE.md` beyond what this spec proposed.** A twelfth sign-off rule, on where the words and the classes of a record stand; the ends of rules 2, 4, 9 and 11, which name `recording_staff_id`, `why_not_to_review`, what `server/packets/content.py` stores, and how a test makes a person's reconciliation of the fixture's statement; and a sentence at the end of look rule 8, on a test of one page that holds another page's words.
11. **Two tests of this piece gained an assertion, by the founder's session** (`1d74052`). Part 6 and part 7 have the review and a packet's records sent under `keyFor` for the user, the command and the row. A key made for the user and the command alone passed every test of the two pages: each held that a key is a text and that an unchanged form keeps it. Each now holds the key that was sent to the one `keyFor` gives that row, as the sheet's test held it for a sheet. Nothing of the product changed.

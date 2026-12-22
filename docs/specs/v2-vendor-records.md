# Vendor records: what is on file for a vendor, and a vendor's standing

Each vendor gets a tax form on file, insurance certificates and licenses with their expiry days, and, for a calendar year, what each association paid it, held against the tax reporting threshold. From those records one rule works out a vendor's standing, and three screens show it: the list of the vendors, a vendor's page and a bill's row. The made-up records of the world's vendors are written to a file beside the world and recorded through three new commands. The piece adds three tables, three commands and one migration, widens three readings, and adds no endpoint. It warns and never blocks: no command of the ledger changes.

Shared conventions: `docs/specs/m1-ledger.md`, `docs/specs/m0-foundations.md` and `docs/specs/d1-look-of-the-screens.md`. For the pattern of made-up records beside the world: `docs/specs/m2-1-governing-documents.md`. Branch: `v2-vendor-records`, cut from the commit of `main` that holds this spec. `main` holds the two screens pieces this one builds on: `u3`, one shared set of words, and `u6`, the money pages. The design rules, the ledger rules, the document rules, the packet rules, the vendor page rules, the Bills page rules, the money page rules, the close rules, the hosting rules, the look rules and the work rules of `CLAUDE.md` bind this piece. One piece is built beside it and may be merged before it or after it: what waits comes first (`docs/specs/u4-what-waits-first.md`). "Where this piece meets the others" says what each leaves alone and what the second to merge joins. This piece needs nothing from that branch.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own and no API key. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

## Context

The research on the staff's screens ranks this as piece 8, "Vendor tax and insurance records" (`Homeagent staff screens improvements`, the table of pieces and the row **Vendors** of the screen tables). What a person meets today: every row of the list of the vendors shows a green "Active", which says nothing about whether the vendor is fit to be paid. The columns "Billed" and "Paid" state no period, so they cannot be held against a threshold of a year.

What the sources say, as the research notes give it (`domain_expectations.md`, key question 3):

- A payer reports what it paid a vendor in a calendar year when that reaches a threshold. The notes give the threshold as $2,000 for tax years beginning after 2025, and say it may be adjusted for inflation from calendar year 2027. Their source is "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026)". The notes rate it firm.
- A payer asks a vendor for a Form W-9, on which the vendor gives its taxpayer number and its tax classification. Their source is the IRS's instructions for the requester of Form W-9, of March 2024. Firm.
- A professional body's maintenance guide asks a manager to hold a contractor's certificates of insurance and to see that its license stays active through the job. Their source is the CAI Foundation's Best Practices: Community Association Maintenance (2023), page 41. The notes rate it medium, and found no statute that requires a management company to hold the certificates.

The thresholds, the tax classifications and the number of days that count as "soon" are settings of this piece, each written once in the code with where it was read. The founder's session read all three in the IRS's own text on 2026-11-29: the 2,000 dollars on irs.gov, in "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026)"; the 600 dollars on page 7 of "IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025)"; and the seven boxes on the form itself, "IRS, Form W-9 (Rev. March 2024), line 3a". So the build does not check them, and a test pins them (V2-19). The page that shows a threshold names the instructions it was read in and says that it is a setting to check against the IRS's own text. This piece gives no tax advice.

Who it is for: the person who approves and pays a bill, who should see before paying that the vendor has no tax form on file or that its insurance has run out; and the owner of the firm, who asks which vendors need a paper chased.

What was decided. The founder's brief of 2026-11-28 set the first eight; the founder's session settled the rest on 2026-11-29, from the choices the draft of this spec laid out.

| Decision | Choice |
|---|---|
| The world's files | `world.json`, `events.jsonl` and every pinned file stay byte for byte. The records are a new file beside the world, from `world.json` alone, with a pinned hash for seed 1 at full scale |
| No taxpayer number | None is generated, stored or shown, not even in part. A tax form's record holds that a form is on file, the day it was received and the classification the vendor gave |
| Tables and commands | Three tables, fenced, never changed or deleted. Three commands, for a person only |
| Loading | Through those commands as the system actor, run again it executes nothing, with a report and a verify command; a script of `make check`; steps of the demo after the 59 that exist |
| Standing | One rule, in one place, from the records and a day handed in. Five states that are not good, in a fixed order, and "in good standing" |
| The screens | The list, a vendor's page and a bill's row. A bill's mark warns and does not block |
| No model, no dependency | None is called and none is added |
| No blocking | `pay_vendor_bill` and every other command of the ledger stay as they are |
| The day | A parameter, `on`, handed in by the page. The server reads no clock. The Bills page takes today's day only |
| The thresholds | 60,000 cents for payments made in 2025 and 200,000 cents for payments made in 2026, each a row of one constant in the code, with the name of the IRS instructions it was read in. A year with no row has no threshold, and no year after 2026 has a row. The founder's session read both in the IRS's own text on 2026-11-29 |
| Who is held to the threshold | Each association, since each is a payer of its own. The company's total is a plain sum with no verdict |
| The few of the world | Five stated vendors, with stated days. Every other vendor's cover runs to 2031: accepted for made-up data |
| Nothing on file | A vendor with a tax form and no certificate or license is in good standing |
| Who records | `admin`, `manager` and `accountant`, for all three commands |
| The app | A new app, `vendors`, with its first migration |
| "Active" | Gives way to the standing. "Inactive" stays, as a grey pill |
| The readings | Three that exist are widened. No endpoint is added |
| The classifications | Seven, as a setting, from "IRS, Form W-9 (Rev. March 2024), line 3a". The founder's session read them on the form itself on 2026-11-29 |
| Spelling | "License", as the United States writes it: in the page's words, the command, the table, the files and this spec |
| One piece | The records with their standing and the year's payments are built as one piece |
| Soon | Thirty days |
| Which row stands | The row recorded last, of a kind of cover, of a license number and of a vendor's tax forms |
| The look's test | The mark's words are held in `web/src/look.test.tsx` too |
| The names | The branch `v2-vendor-records`, the prefix `V2-`, the app `vendors`, the three commands, the files `vendor-records.jsonl` and `vendor-records-report.json`, and the offset `7_000_003` stand. The photographs are `48` to `50`, and the build's log of choices is `docs/decision-logs/0062-v2-choices.md` |

## Current State

Read on `main` at `34f5358`, which holds the close desk, `u1`, `u2`, the tracing piece, `u3` (one shared set of words) and `u6` (the money pages). Every file and line below was confirmed there on 2026-11-29, the server's at `d0a9767` first and again at `34f5358`, where no line of the server had moved. Where the code differs, the code wins and the builder reports the difference.

- **A vendor.** `Vendor` (`server/tenancy/models.py:181-202`, table `vendor`): `id`, `company`, `name`, `trade` (one of twelve, `VENDOR_TRADES`, `:17-30`), `email` and `phone` (each text or null), `is_active`. A vendor belongs to the company and to no association. `create_vendor` and `update_vendor` allow `admin`, `manager` and `accountant` (`server/actions/commands/create_vendor.py:51`, `update_vendor.py:51`). The table is fenced (`server/tenancy/migrations/0001_initial.py:475`), and its key `(company_id, id)` is added by the ledger's first migration (`server/ledger/migrations/0001_initial.py:677`). `server/tenancy/` is the founder's and is not changed.
- **The vendors' readings** (`server/ledger/vendors_api.py`). `GET /api/vendors` (`:174-214`): by `name` then `id`, with `q`, `cursor` and `limit` (`VendorListParams`, `:73-87`), an item `VendorListOut` (`:90-101`), one statement (`_VENDORS_SQL`, `:127-146`, run by `vendor_list_rows`, `:153-171`). `GET /api/vendors/{vendor_id}` (`:439-460`): `VendorDetailOut` (`:261-273`) with `totals`, `by_association` and `by_month`. One statement gives a row for each association the vendor has a bill in (`_BY_ASSOCIATION_SQL`, `:316-335`, a row being `VendorAssociationRow`, `:277-293`), and `build_vendor_figures` (`:380-436`) makes the totals as sums of those rows. A second gives the months (`_BY_MONTH_SQL`, `:340-355`), a payment in the month of its `paid_date`. `GET /api/vendors/{vendor_id}/bills` (`:536-571`). None reads a date of today (vendor page rule 1), and none takes a day.
- **How their tests count.** `server/ledger/tests/test_vendors_api.py` counts the statements of a request whose text holds `vendor` (`:743-748`): one for the list (`:768`, `:1205`), at most four for a vendor (`:1210`). It holds the list's whole answer (`:580-615`) and the keys of a vendor's answer (`:356-366`), builds a `VendorListRow` by its eight names (`:1030-1040`) and a `VendorAssociationRow` by its eleven (`:1043-1057`, `:1150-1153`), and puts a function in the place of `vendor_list_rows`, one that takes what it is handed by place alone (`:1075`), and one in the place of `vendor_figure_rows`, which takes the vendor's id alone (`:1096`). A vendor's reading sends three such statements today: one finds the vendor, one gives the rows by association and one the months.
- **A payment.** `VendorPayment` (`server/ledger/models.py:486-543`): `vendor`, `paid_date`, `amount_cents`, `method`, one of `check` and `ach` (`VENDOR_PAYMENT_METHODS`, `:51`). A bill has at most one, for its whole amount. Never changed or deleted.
- **A bill's state** has one rule, `bill_status`, `BILL_STATUS_JOINS`, `BILL_STATUS_SQL` and `BILL_WAITING_SQL` (`server/ledger/status.py:20`, `:37`, `:41`, `:50`).
- **The bills reading** (`server/ledger/api.py`): `GET /api/associations/{association_id}/bills` (`:566-606`) takes `AssociationBillListParams` (`:398-404`) and answers `BillOut` (`:440-453`), whose `vendor` is `BillVendorOut {id, name}` (`:407-409`), used nowhere else. One statement names `vendor_bill` (`_BILLS_SQL`, `:469-488`), and `server/ledger/tests/test_bills_api.py:433-434` counts it. The expected item is written out at `:78-96`.
- **The pages.** `web/src/pages/Vendors.tsx`: the search (`:59-81`), a row (`:83-103`) whose third cell is a pill "Active" or "Inactive" (`:92-96`), worded and coloured by `activeText` and `activePill` (`:36-43`), which read `VENDOR` of `web/src/states.ts`; the columns, "Status" the third and the table's word `UNPAID` the last (`:175-189`); one request (`:109-130`); and a search that replaces the whole address (`:133-135`). `web/src/pages/Vendor.tsx`: the heading, the line of links, the line and the pill (`:371-376`), which takes the same two functions from `Vendors.tsx` (`:17`); the four figures (`:64-95`); three tables each in a `div.table-card` (`:97-174`, `:229-234`), drawn only for a vendor that has a bill (`:378-386`); one request for the vendor (`:311-327`); and a filter that replaces the whole address (`:212-218`). A day and a month are in words (`:165`, `:286`, `:298-299`).
- **The Bills page** (`web/src/pages/Bills.tsx`). The list and the summary are one load (`:1062-1101`), and the list's request is at `:1069-1078`. A row (`BillRow`, `:966-1023`) shows the vendor as a link in its third cell, after the tick and the invoice date (`:991-995`), and the status as a pill of the table (`:1003-1007`). The confirmation holds, in order, the heading (`:724-726`), the fields, a table in a card (`:805-870`) whose first cell is the vendor's name as text (`:827`) and whose last row is "Total" (`:859-868`), the cards of the cash (`:871-902`), the message (`:908-917`) and the two buttons (`:918`). A refusal's words are at `:75-76`.
- **One table of states** (`web/src/states.ts`). A state is its words and its colour (`State`, `:22`), a table holds the states of one thing by the value the server sends, and `STATES` names every such table (`:204-222`): 56 states. `pillClass` gives a state's class (`:230-232`). A word that is no state of one thing is a constant with no pill, as `UNPAID` is (`:42`). A vendor has two states there, "Active" green and "Inactive" grey (`VENDOR`, `:170-173`), under a comment that says a later piece takes the first away. `web/src/states.test.ts` writes the whole table out (`:52-164`), holds it to 56 states (`:197`), and reads the sources: no page and nothing of the shell writes the class of a pill of a colour (`:347-349`) or one of the table's words that it lists (`:364-366`). A verdict is no state: "In balance" and "Agrees with the books" are written by their own pages (money page rule 10).
- **One table of phrases** (`web/src/commands.ts`). `COMMAND_PHRASES` holds two phrases for every command (`:46-206`), in the order of the names, and its type is keyed by the generated paths, so `tsc` refuses a table that lacks a command. `web/src/commands.test.ts` holds it to the 44 registered commands (`:261`) and to 48 names in all (`:297`), and to a table it writes out, in order (`:317-325`). `web/src/pages/AuditLog.test.tsx` writes out the choices of the filter **Action**, every proposed phrase from A to Z (`:60-109`), and holds them to 49 with "All" (`:208`). `web/src/words.test.tsx` draws a proposal, a trail entry and an audit entry of every command (`:109`, `:155`, `:195`), and draws the vendors, a vendor's page and Bills among 24 pages in two zones, where everything but a time of day must read the same (`:561-566`, `:575-609`, `:1279-1304`, `:1326-1328`, `:1461`). `web/src/phrases.typecheck.ts` makes its tables from `COMMAND_PHRASES` itself. `web/e2e/zz-words.spec.ts` holds the filter to 49 choices in the world (`:213`) and the list of the vendors to a column "Status" (`:573`).
- **Days and the clock.** A day is written by `dayInWords` of `web/src/dates.ts` (`:23-33`), which reads text, takes any text of a day's shape, and builds no calendar object; `web/src/dates.test.ts:51-53` holds it to that. One file of the screens builds one, `web/src/times.tsx`, which writes a time of day in the reader's zone, and `web/src/times.test.tsx:266-277` holds every other file under `web/src/`, the tests apart, to no `new Date`, no `Date.now` and no `Intl.DateTimeFormat`, comments among them. The tests of the screens run in the zone of Los Angeles (`web/vite.config.ts:15`), and a test that needs another sets it with `zoneForThisTest` of `web/src/test/helpers.tsx` (`:105`). No page reads the clock today.
- **The style sheet's tests** (`web/src/styles.test.ts`). The selectors that scroll sideways are five and are written out (`:521-527`): `.table-card` is one. Four digests hold every rule that names a class of a statement, the verdict's class, a class of a packet's own page or a class the close desk shares with the Bank page (`:1088-1113`, packet rule 2). Fifteen classes are the money pages' own (`:1134-1150`).
- **The pattern: made-up records beside the world.** `server/world/documents.py` reads `world.json`, draws from a stream of its own (`DOCUMENTS_SEED_OFFSET`, `server/world/params.py:276`; the latest offset is `REPORTS_SEED_OFFSET = 6_000_003`, `:303`), writes its files (`write_documents`, `:1470-1493`) and pins their hashes for seed 1 at full scale (`:43-46`). `manage.py build_documents` writes them, removes the stale report and exits 1 unless the hashes are the pinned ones (`server/world/management/commands/build_documents.py:43-62`). `server/world/documents_load.py` records each line with `record_document` as the system actor (`:161`), under the key `world:<seed>:<scale>:record_document:<key>` (`:114-118`), each command in a transaction of its own (`:178-180`), refuses a file that is not what `world.json` gives (`:139-148`), stops at the first command that does not end `executed` (`:183-189`) and writes `documents-report.json` (`:194-200`). `verify_documents` holds the database to the file and the report (`:207-320`), with `--expect-replay`. `scripts/check_documents.sh:21-25` runs build, load, verify, load and verify. The Makefile has the targets `documents` and `load-documents` (`Makefile:133-139`).
- **The made-up insurers.** `INSURER_NAMES`, `INSURER_KINDS` and `INSURER_SUFFIX` of `server/world/documents.py:169-180` make 48 names such as "Fenwright Assurance Mutual". `m2-1` had the build say whether it knew a real insurer of one of them.
- **Only a person.** A command that sets `agent_may_execute = False` (`server/actions/registry.py:81`, as `record_document` does, `server/documents/commands/record_document.py:117-121`) is never carried out for an agent: `execute` reads a stored `auto` as `suggest` (`server/actions/execute.py:141-152`), so an agent's call ends `proposed`, and `set_autonomy_level` refuses `auto` for it (`server/actions/commands/set_autonomy_level.py:64`). The system actor is always permitted (`execute.py:290-291`). A command with no association reads the company's level (`:222-226`).
- **Tests that list things one by one.** The command packages (`server/ledger/tests/test_registry.py:131-144`, six of them); the files that may build the system actor (`server/actions/tests/test_permissions.py:79-96`); the fenced tables with the rows of the fixture and the references between them (`server/tenancy/tests/test_fence.py:23-146`, `:149-256`, with `command_result` at 46 and `audit_entry` at 48, `:59-60`, and every table that has a `company_id` held to the list, `:428`); what `load_world` leaves in every table (`server/world/tests/loading.py:115-181`). The fixture is `build_company` of `server/conftest.py:232-760`, whose last command is the close desk's (`:724`).
- **The latest migration of each app.** `accounts/0002_staff_emails_taken`, `tenancy/0002_unit_association_key`, `actions/0002_proposal_company_key`, `audit/0001_initial`, `ledger/0007_year_end`, `portal/0001_initial`, `packets/0001_initial`, `documents/0001_initial` and `agents/0005_close_desk`. The apps are listed at `server/homeagent/settings.py:141-158`.
- **`make check`** runs six scripts, then the browser files of `web/e2e/` one at a time in the order of their names, then the close desk's script, its own browser file and its second script (`Makefile:42-56`). `CLAUDE.md` numbers the close desk's two scripts the seventh and the eighth, and close rule 9 has the browser files under `web/e2e/` meet a world in which `assoc-001` alone has books.
- **The demo.** `DEMO_STEPS` holds 59 steps (`server/world/demo.py:190-229`): `build_documents` and `load_documents` are the 11th and the 12th (`:203-204`), and the last four are the close desk's (`:225-228`). `load_demo` reads a step's report only under `--expect-replay`, and holds it to no command executed (`server/world/management/commands/load_demo.py:115-123`). Tests that count the steps: `server/world/tests/test_load_demo.py:54` and its lines that quote 59, `test_demo_year_and_packet.py:68`, `server/agents/tests/test_lender_demo.py:59`, `test_report_demo.py:49`, `test_runs_demo.py:34` and `test_close_demo.py:57`. Four of them also hold how many audit entries a whole load gains and which steps its last lines name. `docs/hosting/railway.md:147` and `:206` quote "all 59 steps ran", and `server/world/tests/test_hosting_procedure.py:30-40` holds every such line that is no finding of a day to the length of `DEMO_STEPS`. `scripts/check_prod.sh:183-265` runs the loads and reads the database.
- **The world.** For seed 1 at full scale `world.json` holds 122 vendors, each with `key`, `name`, `trade`, `email` and `phone`, and the small world holds 24. `events.jsonl` holds a `vendor_payment_issued` event for each payment, with its `date`, `association`, `vendor` and `amount_cents`. Every day of the world is in 2025 or 2026.
- **What `make check` leaves, and what the earlier browser files read.** When the browser files of `web/e2e/` run, only `assoc-001`, Taylor Homeowners Association, has books, through 2025-02-28: 84 bills of 61 vendors. `web/e2e/bills.spec.ts` approves and pays the open bill of `vendor-059`; `invoice-inbox.spec.ts` records `DEMO-0001` for `vendor-001`; `zz-vendors.spec.ts` opens `vendor-005`, which `web/e2e/zz-vendor-choice.ts` chooses, holds its row to "Active" (`:118`), its page to three cards (`:337`, `:343`), and a vendor's link to an address with nothing after the id (`:68`, `:127`); `zz-look.spec.ts` and `zz-bills-trial-balance.spec.ts` tick the two newest approved bills, of `vendor-019` and `vendor-020`; and `zz-words.spec.ts` counts 24 bills "To pay" and one "To approve" by pills of exactly those words (`:536-554`). `zz-look.spec.ts` writes the photographs `01` to `27` and `30` to `47` (`NAMES`, `:36-82`), in the zone of Los Angeles (`:87-90`), the money pages' six in a test of its own before the last (`:984-1086`, `:1091-1096`); the close desk's own file writes `28` and `29`. Ten browser files are named `zz-…`. After the browser files, the close desk's script gives `assoc-003` its January 2025.
- **The gate's rules for a test** (`server/homeagent/tests/test_gate.py`): a marker `serial` stands under a comment that begins `# serial:` (`:391`), and no file holds both a test that is rolled back and one that commits (`:517`). A skipped test fails the gate by its count.

## Proposed Change

### 1. The world's vendor records

`server/world/vendor_records.py`, with `VENDOR_RECORDS_SEED_OFFSET = 7_000_003` added at the end of `server/world/params.py`. It keeps the world's rules: integer arithmetic only, no random call but `randrange`, no set, no clock, and one stream, `random.Random(seed + VENDOR_RECORDS_SEED_OFFSET)`. It reads `world.json` and nothing else. It imports nothing from `ledger`, `actions`, `vendors` or `django`; from `world.generator` only `dump_line` and `WORLD_FILE`; and from `world.documents` only the three names of the made-up insurers.

**The draws.** For each vendor of `world.json`, in key order, eleven draws in this order. Every draw is taken for every vendor, whether or not its result is used.

| # | Draw | Drawn as | What it gives |
|---|---|---|---|
| 1 | `tax_form_month` | `randrange(12)` | the month of the day the tax form was received, the draw plus one |
| 2 | `tax_form_day` | `randrange(28)` | the day of that month, the draw plus one. The year is 2024 |
| 3 | `classification` | `randrange(8)` | the draw's place in `c_corporation`, `c_corporation`, `s_corporation`, `s_corporation`, `limited_liability_company`, `limited_liability_company`, `partnership`, `individual` |
| 4 | `carrier_name` | `randrange(8)` | the draw's place in `INSURER_NAMES` |
| 5 | `carrier_kind` | `randrange(6)` | the draw's place in `INSURER_KINDS`. The carrier is the name, the kind and "Mutual" |
| 6 | `liability_policy` | `randrange(1_000_000)` | the policy number `DEMO-GL-` and six digits |
| 7 | `compensation_policy` | `randrange(1_000_000)` | the policy number `DEMO-WC-` and six digits |
| 8 | `cover_month` | `randrange(12)` | the month in which both kinds of cover end, the draw plus one |
| 9 | `compensation` | `randrange(5)` | the vendor has workers' compensation when the draw is below 4 |
| 10 | `license_number` | `randrange(1_000_000)` | the license number `DEMO-LIC-` and six digits |
| 11 | `license_month` | `randrange(12)` | the month in which the license ends, the draw plus one |

**The rows.** For each vendor, in key order, in this order:

1. One tax form: `received_on` and `tax_classification` from draws 1 to 3.
2. General liability, two rows with the carrier and the policy number of draws 4 to 6: an earlier one that expires on the first day of `cover_month` in 2026, and the one in force, which expires on the first day of that month in 2031.
3. Workers' compensation, when draw 9 says so: two rows, as general liability, with the number of draw 7.
4. A license, when the vendor's trade is one of `roofing`, `plumbing`, `electrical`, `hvac`, `pest_control` and `pool`: two rows with the number of draw 10, issued by "Demo licensing board", the earlier one expiring on the first day of `license_month` in 2026 and the later one on the first day of that month in 2031.

**The few.** Five vendors differ, each in one thing. With `N` vendors, the vendor at place `1 + (k * N) // 12` in key order, counted from 1:

| `k` | The vendor | What differs |
|---|---|---|
| 4 | has no tax form | no tax form row is written |
| 6 | has expired insurance | its general liability is one row, which expires on 2026-06-30 |
| 8 | has an expired license | it has a license whatever its trade, and that is one row, which expires on 2026-09-30 |
| 10 | has insurance that expires soon | its later general liability row expires on 2027-01-09 |
| 11 | has a license that expires soon | it has a license whatever its trade, and the later row expires on 2027-01-04 |

The five days are told against one stated day, 2026-12-15: on it the five vendors stand in the five states that are not good, one each, and every other vendor is in good standing. The module raises when two of the five places are one, which cannot happen with twelve vendors or more.

The years 2026 and 2031 and the five days are constants of the module. The later rows end in 2031 on purpose: a real policy runs a year, and these run longer so that nothing in the demo or in a browser test goes stale before December 2030.

**The file.** `write_vendor_records(folder)` reads `world.json` there and writes `vendor-records.jsonl` beside it, ASCII, one JSON object a line, keys sorted, as `dump_line` writes. No other file is touched. A line holds `key`, `vendor` (the vendor's key), `record` and the fields of its kind:

| `record` | `key` | Fields |
|---|---|---|
| `tax_form` | `vendor-041:tax-form:1` | `received_on`, `tax_classification` |
| `insurance` | `vendor-041:insurance:general_liability:2` | `kind` (`general_liability` or `workers_compensation`), `carrier`, `policy_number`, `expires_on` |
| `license` | `vendor-041:license:2` | `license_number`, `issued_by`, `expires_on` |

The last part of a key counts the rows of that kind for that vendor from 1, the earlier row first, so that the row in force is recorded last. A day is written `YYYY-MM-DD`. The file holds no taxpayer number, no part of one and no field for one.

The module pins the SHA-256 of the file for seed 1 at full scale, as `documents.py` pins its two. `manage.py build_vendor_records --dir D` writes the file, removes `vendor-records-report.json`, prints the counts and the hash, and exits 1 when the folder holds seed 1 at full scale and the hash differs. With no `world.json` in the folder it exits 1 with one line that names it, and writes nothing. The builder writes the hash into the module once the criteria below hold, and reports it. `make vendor-records SEED=1 SCALE=full` runs `make build` and then that command.

### 2. Tables

A new app, `server/vendors/`, added to `INSTALLED_APPS` after `"documents"`, with `server/vendors/migrations/0001_initial.py`. It is the app's first migration, so its number follows no other. It depends on `("accounts", "0002_staff_emails_taken")`, `("tenancy", "0002_unit_association_key")` and `("ledger", "0001_initial")`, the last because that migration gives `vendor` the key `(company_id, id)`. It depends on no migration of `agents`. The founder allows this one migration, as written here.

Each table has the base columns the documents' tables have: `id` (uuid, by `UUID7`), `created_at`, `company_id`, and `recorded_by_type` and `recorded_by_id` as `document` has them. Every reference is `PROTECT`.

**`vendor_tax_form`** (`VendorTaxForm`): a tax form a vendor gave.

| Column | Type | Rule |
|---|---|---|
| `vendor_id` | uuid | same-company reference to `vendor` |
| `received_on` | date | the day the form was received |
| `tax_classification` | text | one of `individual`, `c_corporation`, `s_corporation`, `partnership`, `trust_or_estate`, `limited_liability_company`, `other` |

It has no other column: nothing in it can hold a number.

**`vendor_insurance_certificate`** (`VendorInsuranceCertificate`): a certificate of insurance.

| Column | Type | Rule |
|---|---|---|
| `vendor_id` | uuid | same-company reference to `vendor` |
| `kind` | text | `general_liability` or `workers_compensation` |
| `carrier` | text | 1 to 200 characters |
| `policy_number` | text | 1 to 40 characters: ASCII letters and digits, and after the first also a space, a dot, a slash and a hyphen |
| `expires_on` | date | the last day of the cover |

**`vendor_license`** (`VendorLicense`): a license.

| Column | Type | Rule |
|---|---|---|
| `vendor_id` | uuid | same-company reference to `vendor` |
| `license_number` | text | as `policy_number` |
| `issued_by` | text | 1 to 200 characters |
| `expires_on` | date | the last day of the license |

What the migration holds, in this order:

1. The three models, with these constraints of Django: `vendor_tax_form_classification_check`, `vendor_insurance_certificate_kind_check`, and for each table `<table>_recorded_by_type_check` (one of `staff`, `agent`, `system`).
2. `company_unique(table)` for each of the three, and `same_company_fk(table, "vendor_id", "vendor")` for each, from `server/tenancy/rls.py`.
3. Checks of the database, with reverse SQL:

```sql
ALTER TABLE vendor_tax_form ADD CONSTRAINT vendor_tax_form_recorded_by_id_check
  CHECK ((recorded_by_type = 'system') = (recorded_by_id IS NULL));
ALTER TABLE vendor_insurance_certificate ADD CONSTRAINT vendor_insurance_certificate_recorded_by_id_check
  CHECK ((recorded_by_type = 'system') = (recorded_by_id IS NULL));
ALTER TABLE vendor_insurance_certificate ADD CONSTRAINT vendor_insurance_certificate_carrier_check
  CHECK (char_length(carrier) BETWEEN 1 AND 200);
ALTER TABLE vendor_insurance_certificate ADD CONSTRAINT vendor_insurance_certificate_policy_number_check
  CHECK (policy_number COLLATE "C" ~ '^[A-Za-z0-9][A-Za-z0-9 ./-]{0,39}$');
ALTER TABLE vendor_license ADD CONSTRAINT vendor_license_recorded_by_id_check
  CHECK ((recorded_by_type = 'system') = (recorded_by_id IS NULL));
ALTER TABLE vendor_license ADD CONSTRAINT vendor_license_license_number_check
  CHECK (license_number COLLATE "C" ~ '^[A-Za-z0-9][A-Za-z0-9 ./-]{0,39}$');
ALTER TABLE vendor_license ADD CONSTRAINT vendor_license_issued_by_check
  CHECK (char_length(issued_by) BETWEEN 1 AND 200);
```

4. Append-only, for every role, the owner role included, by a function of this migration's own, as the documents' and the portal's are:

```sql
CREATE FUNCTION vendor_record_append_only() RETURNS trigger LANGUAGE plpgsql AS
$$ BEGIN
  RAISE EXCEPTION '% is append-only: % is not allowed', TG_TABLE_NAME, TG_OP;
END $$;
-- and for each of the three tables:
CREATE TRIGGER <table>_immutable BEFORE UPDATE OR DELETE ON <table>
  FOR EACH ROW EXECUTE FUNCTION vendor_record_append_only();
CREATE TRIGGER <table>_no_truncate BEFORE TRUNCATE ON <table>
  FOR EACH STATEMENT EXECUTE FUNCTION vendor_record_append_only();
```

5. `REVOKE UPDATE, DELETE, TRUNCATE ON vendor_tax_form, vendor_insurance_certificate, vendor_license FROM homeagent_app;`, so the app role is left with `SELECT` and `INSERT`.
6. `enable_rls(table)` for each of the three, with `FORCE`.

No unique constraint beyond the key is added: a newer form, certificate or license is a new row, and nothing a person records can collide with what the world's load records. No index is added beyond the one Django gives each reference.

**The settings** are one module, `server/vendors/settings.py`: the thresholds of part 5, the seven classifications with the name of what they were read in, and `SOON_DAYS = 30`. Each is a constant of that module, and no table of the database holds one. The seven are the boxes of "IRS, Form W-9 (Rev. March 2024), line 3a", which the founder's session read on the form itself on 2026-11-29:

| The form's box | Stored |
|---|---|
| Individual/sole proprietor | `individual` |
| C corporation | `c_corporation` |
| S corporation | `s_corporation` |
| Partnership | `partnership` |
| Trust/estate | `trust_or_estate` |
| LLC | `limited_liability_company` |
| Other | `other` |

The database's check lists the same seven, so a change to them is a migration.

### 3. Commands

Three commands, in `server/vendors/commands/`, registered when the app is ready, as the documents' one is. Each allows `admin`, `manager` and `accountant`. None sets `moves_money`. Each sets `agent_may_execute = False`: so an agent's call ends `proposed` whatever level is set, a stored `auto` is read as `suggest`, and `set_autonomy_level` refuses `auto`. That is how the registry holds "only a person records", and `server/actions/registry.py` is not changed for it. Each names the vendor in `references`, and `association_of` gives none: a vendor is the company's.

| Command | Payload | Result |
|---|---|---|
| `record_vendor_tax_form` | `vendor_id`, `received_on` (`IsoDate`), `tax_classification` (one of the seven) | `tax_form_id` |
| `record_vendor_insurance` | `vendor_id`, `kind` (one of the two), `carrier` (`Text`), `policy_number`, `expires_on` (`IsoDate`) | `certificate_id` |
| `record_vendor_license` | `vendor_id`, `license_number`, `issued_by` (`Text`), `expires_on` (`IsoDate`) | `license_id` |

A handler inserts one row, with the caller as `recorded_by`. It takes no lock and refuses nothing of its own: a call ends `executed`, or `validation_error` for a payload outside its rules, `not_found` for a vendor that is not the company's, or `denied_permission`. No error code is added. The payload of a tax form has no text field, so no number can be typed into it. `web/openapi.json`, `web/src/api/schema.d.ts` and `web/src/api/commands.typecheck.ts` gain the three.

**The phrases.** Every command is named to a person by two phrases in `web/src/commands.ts`, and the type of that table refuses a command with none (look rule 11). So this piece adds three rows there, and these are their words:

| Name | Proposed | Done |
|---|---|---|
| `record_vendor_tax_form` | Record a vendor's tax form | Recorded a vendor's tax form |
| `record_vendor_insurance` | Record a vendor's insurance certificate | Recorded a vendor's insurance certificate |
| `record_vendor_license` | Record a vendor's license | Recorded a vendor's license |

They are what the Audit log shows for an entry of one of the three, what its filter **Action** lists, and what Work shows for a proposal of one. One word names one thing: what the second command records is a certificate, in its phrases and on a vendor's page alike, where the button reads "Record a certificate" because the vendor and the card already say whose and of what.

### 4. A vendor's standing: one rule

`server/vendors/standing.py` is the one place. It imports nothing from `ledger`.

**Which row stands.** Of a vendor's certificates of one kind of cover, of its licenses of one number and of its tax forms, the row recorded last stands. The row recorded last is the one with the greatest `id`: an id is time-ordered, and no `created_at` is read. So a newer row stands in the place of an older one whatever the two days are, which is also how a wrong row is put right: the right one is recorded after it.

**The three facts** of a vendor, from the rows that stand:

| Fact | What it is |
|---|---|
| `tax_form_on_file` | whether the vendor has a tax form row |
| `insured_through` | of the `expires_on` of the certificate that stands for each kind of cover, the earliest. Null with no certificate |
| `licensed_through` | of the `expires_on` of the license that stands for each license number, the earliest. Null with no license |

A vendor with two kinds of cover is insured through the day the first of them ends.

**The rule**, `vendor_standing(facts, on)`, with `SOON_DAYS` of the settings. The first that applies:

| State | When |
|---|---|
| `no_tax_form` | `tax_form_on_file` is false |
| `insurance_expired` | `insured_through` is before `on` |
| `license_expired` | `licensed_through` is before `on` |
| `insurance_expiring` | the days from `on` to `insured_through` are `SOON_DAYS` or fewer |
| `license_expiring` | the days from `on` to `licensed_through` are `SOON_DAYS` or fewer |
| `good` | otherwise |

A certificate still counts on its last day. A null day is in neither case. The rule takes one day from the other and never adds days to a day, in Python and in SQL alike, so that it answers for every day a date can hold, 9999-12-31 among them. The brief's fourth state, "insurance or license expires within a stated number of days", is two here, insurance first, so that the words can say which.

**A row's state**, `record_state(expires_on, stands, on)`, for a certificate and a license: `replaced` when a row of the same kind or number was recorded after it; otherwise `expired`, `expiring` or `in_force`, by the same two comparisons. A tax form is `on_file` when it stands, and `replaced` otherwise.

**For a statement.** The module also gives the three facts as a fragment of SQL for a statement that names the vendor `v`, and the condition "not in good standing" for a day, made of those facts. A test holds the condition to `vendor_standing` for vendors in every state, as `server/work/tests/test_one_rule.py` holds `BILL_STATUS_SQL` to `bill_status`. And it gives `standing_facts(vendor_ids)`, one statement that reads the facts of a set of vendors.

**No clock.** No function of the module reads a date of today: not `date.today`, not `timezone.now`, not `CURRENT_DATE`, not `now()`. A caller hands the day in, and every test hands in a fixed day.

### 5. A year's payments, by association, and the threshold

Each association is a payer of its own, so the threshold is held for each association and never for the company.

**The figures.** For a vendor and a calendar year: for each association that paid the vendor in that year, the sum of its payments whose `paid_date` is in the year; and the company's total, which is the sum of those rows. Integer cents; nothing is divided or rounded.

**One reading with the table by association** (vendor page rule 4). The one statement that gives a vendor's table by association gives its rows by association and by the calendar year of the day of payment, a bill that has no payment standing in a row with no year. `VendorAssociationRow` gains that year as a last name with a default, so that the existing tests that build one are not changed. An association's row of the table by association is the sum of its rows, days to pay included, which are worked out from the two sums as they are today. The totals are the sum of all the rows, and a year's table is the rows of that year. No statement is added.

**The thresholds** are a setting, `REPORTING_THRESHOLDS` of `server/vendors/settings.py`: for the calendar year a payment is made in, the amount in cents and the name of the IRS instructions it was read in. It is a constant of the module and no table of the database. The module says above it that each row is a setting to be checked against the IRS's own text.

| Payments made in | Threshold | Read in |
|---|---|---|
| 2025 | 60,000 cents | IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. April 2025) |
| 2026 | 200,000 cents | IRS, Instructions for Forms 1099-MISC and 1099-NEC (Rev. December 2026) |

The founder's session read both rows in the IRS's own text on 2026-11-29: the 2,000 dollars on irs.gov, in the instructions of December 2026, and the 600 dollars on page 7 of the instructions of April 2025. Each name is written exactly so wherever it stands: in the setting, on the page and in the test that pins it. A year with no row has no threshold, and the page says so. The instructions of December 2026 say that the amount may be adjusted for inflation beginning in calendar year 2027, so no year after 2026 has a row until a person has read its figure.

**The verdict.** `reached` is true for an association when what it paid in the year is the year's threshold or more. It is a comparison of two numbers and says nothing of a duty. The company's total carries no verdict.

### 6. The readings

Three readings are widened. Each still needs a staff session and no role, runs inside the company's fence, and writes nothing. None reads a `created_at`, an audit entry or a date of today. A new parameter stands after those a request has today.

**`GET /api/vendors`** gains two parameters.

- `on` (a day, optional). With it, each item gains `standing: {state, soon_days}`. Without it `standing` is null.
- `attention` (optional). `attention=true` keeps the vendors whose state on that day is not `good`, active or not, and needs `on`: without `on` the answer is 422. `attention=false` is as if it were left out.
- The order, the cursor, `q` and `limit` are as they are, also under `attention`. The page is still read by one statement, with `on` and without. A day that is no day answers 422.

**`GET /api/vendors/{vendor_id}`** gains one parameter, `on` (a day, optional), and five names:

| Name | What it is |
|---|---|
| `standing` | with `on`: `{state, soon_days, on, tax_form_on_file, insured_through, licensed_through}`. Null without it |
| `tax_forms` | the one recorded last first: `id`, `received_on`, `tax_classification`, `state` |
| `insurance` | general liability first, then workers' compensation; in a kind, the row recorded last first: `id`, `kind`, `carrier`, `policy_number`, `expires_on`, `state` |
| `licenses` | by `license_number`, and in a number the row recorded last first: `id`, `license_number`, `issued_by`, `expires_on`, `state` |
| `by_year` | newest first, a row for each calendar year in which a payment to the vendor is dated: `year`; `threshold`, `{cents, read_in}` or null; `associations`, by the association's name and then id, each `{association: {id, name}, paid_cents, reached}`, with `reached` null where there is no threshold; and `paid_cents`, the sum of those rows |

A row's `state` of a certificate and of a license is null without `on`. The three lists of records are read by one statement, the reading's fourth, and `by_year` comes from the statement by association, so the reading still sends at most four, the same number for a vendor with one bill and for one with many. The standing here is worked out from the rows of the records; a test holds it to the one the list gives the same vendor on the same day. A figure of `by_year` above `MAX_SAFE_CENTS` answers 500 with `{"detail": "figure too large"}`, as the other figures do.

**`GET /api/associations/{association_id}/bills`** gains one parameter, `on` (a day, optional). With it, each item's `vendor` gains `standing: {state, soon_days}`; without it `standing` is null. One statement still names `vendor_bill`; the facts of the page's vendors are read by that statement or by `standing_facts`, once for the page. `GET /api/vendors/{vendor_id}/bills` is not changed.

`VendorListRow` gains its facts as a last name with a default, so that the existing test that builds one is not changed. Two functions keep the way they are called, since an existing test puts a function in the place of each: `vendor_list_rows` is handed what it needs by place and never by name, and `vendor_figure_rows` is handed the vendor's id alone. The records are read by a function of their own.

Each reading reads `vendor_standing` and the fragments from their module at the time it is asked, as `_status_condition` of `server/ledger/api.py:554-563` reads a bill's rule, so that a change to the rule reaches all three and a test can put a function in its place.

### 7. Loading and verifying

`server/world/vendor_records_load.py`, with two management commands, built as the documents' two are.

- `manage.py load_vendor_records --dir D` reads `world.json`, `vendor-records.jsonl` and `id-map.json` in the folder, and exits 1 with one line naming the first of them, in that order, that is missing. It exits 1, before any command, unless the file is, byte for byte, what `world.json` gives when the records are worked out again. It executes one command for each line, in file order, as the system actor, under the key `world:<seed>:<scale>:<command>:<key>`, each in a transaction of its own. It exits 1 at the first command that ends in anything but `executed`, with the rows before it recorded and no report written. It writes `vendor-records-report.json`: `commands_issued`, `commands_executed`, `commands_replayed`, and `records`, which maps each line's `key` to its row's id. Running it again executes nothing. `make load-vendor-records SEED=1 SCALE=full` runs `make build` and then that command.
- `manage.py verify_vendor_records --dir D [--expect-replay]` exits 1 naming the first of `world.json`, `vendor-records.jsonl`, `id-map.json` and `vendor-records-report.json` that is missing. Otherwise it exits 0 when the database holds, for the vendors of the world, exactly the rows of the file, each with its fields and its vendor, and no other row of the three tables for those vendors; and when the report names exactly those rows by their ids. With `--expect-replay` it also requires that the last load executed no command.

`scripts/check_vendor_records.sh`, with the comment block the other check scripts have:

```sh
make vendor-records SEED=1 SCALE=full
make load-vendor-records SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_vendor_records --dir /repo/var/world/seed-1-full
make load-vendor-records SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_vendor_records --dir /repo/var/world/seed-1-full --expect-replay
```

**Where it runs in `make check`: after `scripts/check_board_report.sh` and before the browser files.** One line is added to the `Makefile` there, and no line it has is changed. The reason is what the earlier browser files would otherwise meet. With no record loaded, no vendor has a tax form, so every vendor reads "No tax form on file": every row of the list and every bill's row would carry a mark that no earlier file expects. With the records loaded, every vendor an earlier browser file reads is in good standing on every day until December 2030, and its row is as it is today. The five that are not are none of those vendors, and the new browser file holds that. The script needs no books and gives none, so the browser files still meet a world in which `assoc-001` alone has books (close rule 9). It stands after the six scripts that run before the browser files, so that they run as they run today, and the close desk's two keep their places after the browser files.

### 8. The fixture

`build_company` of `server/conftest.py` gains three commands as the admin, after the close desk's, for the company's one vendor: a tax form received 2024-03-01, classified `limited_liability_company`; a general liability certificate of "Alderwick Casualty Mutual", `DEMO-GL-000001`, that expires 2025-12-31; and a license `DEMO-LIC-000001`, issued by "Demo licensing board", that expires 2025-12-31. `CompanyData` gains `tax_form_id`, `certificate_id` and `license_id`. So each fenced table holds a row for each company. The fixture's vendor is then not in good standing on any day from 2025-12-01 on, and a test that counts the vendors that need attention counts it. The counts and the references the fixture's tests hold rise by those three ("Rules for this piece", 4).

### 9. The day

`web/src/today.ts`, new, is the one place where these pages get the day.

- `today()` gives the day of the person's own clock, written `YYYY-MM-DD`. It builds no calendar object: one file of the screens does, `web/src/times.tsx`, and a test holds every other file to that, comments among them (look rule 12). So `times.tsx` gains one function, `readersDay()`: the day of the browser's clock in the browser's zone, read from the parts its own formatter gives, as `timeInWords` reads the day of a time (`:96-121`). `today()` asks it. That is how the reader's day reaches a page, and no page and no other file reads a clock.
- `isDay(text)` says whether a text is a day of the calendar, with a year from 0001 to 9999: "2026-02-31" is none. It reads the text and works the month's length out by arithmetic. `web/src/dates.ts` takes any text of a day's shape and is not changed.
- `dayAsked(searchParams)` gives the `on` of an address when it is a day, and `today()` otherwise.

The list and a vendor's page ask with `dayAsked`. The Bills page asks with `today()` and reads no `on` from its address. A page test puts a fixed day in the place of `today`. A day the page shows in words is one the server sent, never one the page read from the clock: the words test draws these pages for a reader in Los Angeles and for one in Kolkata and holds their text to be the same.

### 10. The Vendors list

`web/src/pages/Vendors.tsx`. Nothing the server sends is set as HTML.

- Under the search, a row of two fields (`div.filters`). **Show**, with "All vendors" and "Needs attention", kept in the address as `?show=attention`. **As of**, a day, which starts at the day asked; changing it puts `?on=` in the address, and emptying it takes `on` out, which is today. A search keeps `show` and `on`, and each of the two keeps `q`.
- The request carries `on` always, and `attention=true` under "Needs attention".
- The column **Status** becomes **Standing**. Its cell holds, for a vendor that is not active, the grey pill "Inactive"; then, for a state that is not `good`, an amber pill with the state's words; and nothing else. A vendor that is active and in good standing has an empty cell. "Active" is no longer written. With a null `standing` the cell holds no standing.
- The name's link carries `?on=` when the address has one, and nothing after the id when it has none.
- Under "Needs attention" with no vendor: "No vendor needs attention.". The other words of the page are as they are, the column "Unpaid" among them.

The words of a standing, the same on every screen. The number is `soon_days` as the server sent it, and is written nowhere in the page:

| State | Words | Where it is a pill |
|---|---|---|
| `no_tax_form` | No tax form on file | amber, everywhere |
| `insurance_expired` | Insurance expired | amber, everywhere |
| `license_expired` | License expired | amber, everywhere |
| `insurance_expiring` | Insurance expires within 30 days | amber, everywhere |
| `license_expiring` | License expires within 30 days | amber, everywhere |
| `good` | In good standing | never: plain words on a vendor's page, nothing on the list and on a bill's row |

**In the one table.** `web/src/states.ts` holds every word and every class of this piece's states, and the three pages ask it for both (look rule 5):

| In `states.ts` | What it holds |
|---|---|
| `VENDOR` | loses `active`, as its comment foresaw. `inactive` stays: "Inactive", grey |
| `VENDOR_STANDING`, in `STATES` as `vendorStanding` | the three standings whose words are fixed: `no_tax_form`, `insurance_expired` and `license_expired`, each amber |
| `VENDOR_RECORD`, in `STATES` as `vendorRecord` | `expired`: "Expired", amber |
| `standingState(standing)` | the state of a standing: the table's for those three; for `insurance_expiring` and `license_expiring` the words above with the answer's `soon_days` in the place of the number, amber; and none for `good` |
| `recordState(state, soonDays)` | the state of a row: the table's for `expired`; "Expires within", the number and "days" for `expiring`, amber; and none for the three that are no pill |
| `IN_GOOD_STANDING`, beside `UNPAID` | "In good standing": words with no pill |
| `VENDOR_RECORD_WORDS` | "In force", "Replaced" and "On file": words with no pill |

So `STATES` holds 59 states where it held 56. A state whose words carry the server's number stands in no table, since a table's words are fixed: a function gives it, as `runState` gives a state its words (`:248-252`). Amber says that a person must act, which is so for all seven. "Reached" and "Not reached" are no states: they are a verdict, which the page writes itself in plain words, as the money pages write their own (money page rule 10). `activeText` and `activePill` of `Vendors.tsx` go with "Active", and both pages take "Inactive" from the table. No page of this piece writes a state's words or the class of a pill.

### 11. A vendor's page

`web/src/pages/Vendor.tsx`, in this order: the name, the line of links, the line under it, the standing, the four figures, the records, the payments by year, and then what it has today: the three tables, or "No bills yet." for a vendor with no bill. The four new cards stand for every vendor, with a bill or without. A day is written by `dayInWords`, and an amount as the page writes its other amounts.

- **The standing**, where the pill "Active" stands today. For a vendor that is not active, the grey pill "Inactive" stays. Then, where the answer holds a standing, one element with it: an amber pill with the state's words, or the plain words "In good standing". Then a quiet line: "Standing as of" and the day in words, which is the answer's own `on` and no day the page worked out. The link "Vendors" carries `?on=` when the address has one.
- **Tax form**, a card with a table: **Received**, **Classification**, **State**. The state reads "On file" or "Replaced". With no row: "No tax form on file.".
- **Insurance**, a card with a table: **Cover**, **Carrier**, **Policy number**, **Expires**, **State**. With no row: "No certificate on file.".
- **Licenses**, a card with a table: **License number**, **Issued by**, **Expires**, **State**. With no row: "No license on file.".
- **Payments by year**, a card with a table. A field **Year**, above the card as the bills' filter stands above its card, lists the years of `by_year`, newest first, and is kept in the address as `?year=`; with none in the address the newest is shown. In the card, in this order:

| Part | What it shows |
|---|---|
| The threshold | "Reporting threshold for payments made in" and the year, a colon, the amount, and "for each association that pays." Under it: "Read in" and the name of the instructions, and "A setting: check it against the IRS's own text." With no threshold, in the place of both: "No threshold is set for" and the year |
| The table | **Association**, **Paid in** and the year, **Against the threshold**. A row for each association that paid the vendor in the year: its name, what it paid, and "Reached" or "Not reached" as plain words, or an empty cell with no threshold. A last row, "All associations", with the sum and an empty last cell |
| The tax form | "Tax form:" and "On file, received" with the day, or "No tax form on file" |
| The limits | Three sentences, word for word: The amounts are the books' own, by the day each payment was made. "Reached" compares the two amounts and says nothing of whether a payment is to be reported. This page gives no tax advice and files nothing. |

  A vendor with no row in `by_year` reads "No payment yet." in the card, and has no field **Year**.
- Each of the four cards is a `div.table-card` whether it holds a table or its one line. So the page of a vendor with bills holds seven such cards, and of one with none, four.
- The filter of the bills and the field **Year** each keep the other's part of the address, and `on`.

The words of a classification, a cover and a row's state:

| Stored | Shown |
|---|---|
| `individual` | Individual or sole proprietor |
| `c_corporation`, `s_corporation` | C corporation, S corporation |
| `partnership`, `trust_or_estate`, `other` | Partnership, Trust or estate, Other |
| `limited_liability_company` | Limited liability company |
| `general_liability`, `workers_compensation` | General liability, Workers' compensation |
| `in_force`, `replaced`, `on_file` | In force, Replaced, On file: plain words |
| `expired` | Expired: an amber pill |
| `expiring` | Expires within 30 days: an amber pill |

**Recording.** Each of the first three cards has a button, drawn for an admin, a manager and an accountant and not for a read-only member: "Record a tax form", "Record a certificate", "Record a license". Pressing it opens a form in the card, under its table. No form is open when the page opens.

| Form | Fields | Its own button |
|---|---|---|
| Tax form | **Received on** (a day, required), **Tax classification** (the seven, required) | Record tax form |
| Certificate | **Cover** (the two), **Carrier** (200 characters), **Policy number** (40 characters), **Expires on** (a day), all required | Record certificate |
| License | **License number** (40 characters), **Issued by** (200 characters), **Expires on** (a day), all required | Record license |

Each form has "Cancel", which sends nothing and closes it. Its own button sends the one command through the action layer, under `keyFor` for the user, the command and the vendor, so that a second press of an unchanged form replays. While it sends, both buttons are disabled. When the command is carried out the form closes, the vendor is read again, and a line says "Tax form recorded.", "Certificate recorded." or "License recorded.". When it is not, the form stays: "Your role cannot do this." for a 403, "Could not save. Try again." for any other refusal, and "The result is not known. The page has been read again." with no answer, after which the vendor is read again. The server decides; the page only chooses who is offered a button.

### 12. The Bills page

`web/src/pages/Bills.tsx`. The request of the list carries `on`, the day of `today()`. Nothing else it asks changes, and the summary and the cash are as they are.

- **A row.** Where the bill's vendor has a state that is not `good`, the vendor's cell holds, after the link, the same amber pill with the same words, which `standingState` of `web/src/states.ts` gives. Otherwise, with a null standing or with none in the answer at all, the cell is as it is.
- **The confirmation**, for approving and for paying: the first cell of a row holds the vendor's name and, after it, the same pill.
- **Before paying**, when at least one bill in the confirmation carries a mark, one line stands after the table and before the cards of the cash: "1 bill here is for a vendor that is not in good standing. The payment is not refused." or, for several, "N bills here are for vendors that are not in good standing. The payments are not refused."
- **It warns and does not block.** The buttons are enabled and disabled as they are, the payloads are those of today, and the page sends what it sends, one command at a time, as Bills page rule 1 has it. `pay_vendor_bill`, `approve_vendor_bill` and every other command of the ledger are as they are, and no file under `server/ledger/commands/` reads a vendor's record.

### 13. The demo

`DEMO_STEPS` gains two steps after the 59, as the 60th and the 61st: `build_vendor_records` and `load_vendor_records`, each with `--dir` and the folder, the second with its report. No step is changed, moved or renumbered.

- **On a copy that holds the 59**, the next release runs the two: the file is written, which fails the release unless it is the pinned one, and every line is recorded. A release after that executes nothing.
- **On a copy where a visitor has recorded something**, a tax form for the vendor that had none, a newer certificate, a license, or has made a vendor inactive: the load ends well and executes nothing, since each of its commands is a replay under its key, and the visitor's rows stay. `verify_vendor_records` would then fail, by design: it is no step of the demo.
- **`scripts/check_prod.sh`** runs `verify_vendor_records --dir $W --expect-replay` after `verify_documents` (`:190`), and reads in the database that the company holds, of the three tables, as many rows as the file has lines of each kind. The second load still adds 28 audit entries and the third none (`:184-185`). The eleven proposals that wait are as they are (`:247`). Two of its comments call the close desk's steps the demo's last, "the demo's last seven steps" at `:54` and "the demo's last four steps" at `:178`: each now says which steps it means. So does the comment of `scripts/check_close_desk.sh` at `:20-21`, "the last four steps of the demo".
- **`docs/hosting/railway.md`**: `:147` and `:206` quote 61; the paragraph at `:156` says what these two steps add to the first load; the walk gains a line 14 after `:183`, for the three vendors that are marked on any day, with their words, and for the mark on a bill of Taylor Homeowners Association; and the paragraph at `:185` says that line 14 came with this piece. Line 14 names neither of the two vendors whose words change with the calendar.
- `load_demo`'s docstring and `help` name what the two steps load.

### 14. Small windows, paper and photographs

- **390 by 844.** The list and a vendor's page have a document no wider than the window, also with a form open. The new tables scroll inside their cards.
- **Paper.** The four new cards are cards that scroll, and so are no cards on paper by the rule that exists. The buttons that open a form and an open form are not printed. The two fields of the list are left as they print: the day says which day the standing is of.
- **The style sheet.** Every rule this piece adds writes no colour and adds no value. None begins with `.bank-page` or `.statements-page`. None names a class the four digests of `web/src/styles.test.ts` hold or one of the money pages' fifteen classes, and none joins a rule that does. None changes a rule every page shares: a packet is drawn by those, and packet rule 2 asks for a packet's photographs before and after such a change, so this piece makes none. No new selector scrolls sideways: the new cards are `div.table-card`.
- **Photographs.** `web/e2e/zz-look.spec.ts` takes three more, in a test of its own after the test of the money pages (`:984`) and before its last (`:1091`), in the zone that file sets, signed in as the admin, sending nothing but the sign-in: `48-vendors-attention`, the list under "Needs attention" as of 2026-12-15; `49-vendor-records`, the page of the vendor with expired insurance as of that day; and `50-bills-standing`, the bills of `assoc-001` with the row that carries a mark. The first two ask for their day in the address, and the mark of the third is the same on any day, so none depends on the day or the zone the file runs in. `04-bills`, `21-vendors` and `22-vendor` show the changes.

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file. Each quoted fragment stands once in the file on `main` at `34f5358`. Where `u4` amends the same paragraph, the two amendments stand side by side.

1. The table of pills (`:143-189`). Before the row "| Anywhere | any other state | grey |" (`:189`) add the rows:
   - "| Vendors, a vendor's page, Bills | a vendor's standing: No tax form on file, Insurance expired, License expired, Insurance expires within 30 days, License expires within 30 days | amber |"
   - "| A vendor's page | In good standing | none: plain words |"
   - "| A vendor's page | a certificate or a license: Expired, Expires within 30 days | amber |"
   - "| A vendor's page | a certificate, a license or a tax form: In force, Replaced, On file | none: plain words |"
   - "| A vendor's page | a year's payments of an association: Reached, Not reached | none: a verdict in plain words, and no state |"
   - "| Vendors, a vendor's page | Inactive | grey |"
2. "Small windows and print" (`:193`). After the bullet that begins "At 390 by 844 the Bank page and the Statements page have a document no wider than the window." (`:200`) add a bullet: "At 390 by 844 the list of the vendors and a vendor's page have a document no wider than the window, also with a form open, and the tables of a vendor's records scroll inside their cards (amended 2026-11-29 by `docs/specs/v2-vendor-records.md`)."
3. "Photographs of the look". At the end of the paragraph that begins "More photographs came with later pieces." (`:216`), after "and `05`, `06`, `32` and `33` show their changes." add: " The vendor records have `zz-look.spec.ts` write `48` to `50`, and `04`, `21` and `22` show their changes (amended 2026-11-29 by `docs/specs/v2-vendor-records.md`)."

No value is added to the first block of the style sheet and no pair to the pairs: `--amber-ink` on `--amber-tint` is held already.

### Text proposed for `CLAUDE.md`

The build does not change `CLAUDE.md`. It records this text in its progress file, brought up to what was built.

**A section, "Vendor record rules":**

1. A tax form, an insurance certificate and a license of a vendor are each recorded once and never changed or deleted. A newer one is a new row, and of a kind of cover, of a license number and of a vendor's tax forms the row recorded last stands.
2. Only a person records one. An agent may propose one and no more, whatever level is set.
3. No taxpayer number is generated, stored or shown, not even in part. A tax form's record holds that a form is on file, the day it was received and the classification the vendor gave, and has no field for text.
4. A vendor's standing has one rule, in `server/vendors/standing.py`: `vendor_standing` for a vendor, `record_state` for a row, and the fragments for a statement. It is worked out from the records and a day handed in. Nothing there reads a date of today, and every test hands in a fixed day. Whoever shows or counts a standing calls it there.
5. The day comes from the page: the address's `on`, or the day of the person's own clock, which `today()` of `web/src/today.ts` gives, from `readersDay` of `web/src/times.tsx`. No page reads a clock for itself, and a day a page shows in words is one the server sent.
6. A standing warns and never blocks. No command of the ledger reads a vendor's record.
7. A threshold is held for each association, which is a payer of its own, by the day each payment was made. The company's total is a plain sum and carries no verdict. The page states what was paid, the threshold and whether a form is on file, and gives no advice.
8. The thresholds, the tax classifications and the days that count as soon are settings, in `server/vendors/settings.py`, each written once with the name of what it was read in. The founder's session read the two thresholds and the seven classifications in the IRS's own text on 2026-11-29. Whoever changes one, or adds a year, holds it against that text first, and a year nobody has read has no row.
9. The world's vendor records are made up, written for this project. Every policy and license number begins `DEMO-`, and every carrier is one of the world's made-up insurers.

**Vendor page rule 1**, in the place of its two sentences: "The endpoints of `server/ledger/vendors_api.py` read and write nothing. They read no `created_at`, no audit entry and no date of today: every figure is worked out from the stored days and amounts, and a standing from the stored days and the day a request hands in, so a replayed world reads the same on any day for the same request."

**Vendor page rule 4**, after its sentence: "The rows of that statement stand by association and by the year of the day of payment, so what each association paid a vendor in a year is of the same reading."

**Two rows of the table of targets:**

| Target | What it does |
|---|---|
| `make vendor-records SEED=1 SCALE=full` | Runs `make build`, then writes `vendor-records.jsonl` beside `world.json`: a tax form, insurance certificates and licenses for the world's vendors, with five vendors that are not in good standing on 2026-12-15. It reads `world.json` and does not change it, and fails for seed 1 at full scale unless the file has the hash pinned in the code. |
| `make load-vendor-records SEED=1 SCALE=full` | Runs `make build`, then records every line of `vendor-records.jsonl` in the development database with `record_vendor_tax_form`, `record_vendor_insurance` or `record_vendor_license`, as the system actor, for the company `make load-world` made, and writes `vendor-records-report.json` beside it. Running it again executes nothing. A changed rule of the file needs `make reset` and a fresh load: a recorded row is never changed. |

**In the row `make check`:** after "then `scripts/check_board_report.sh`," add "then `scripts/check_vendor_records.sh`,". After the sentence on the sixth script add: "`scripts/check_vendor_records.sh` runs after it and before the browser tests, and is given no number, so that the seventh and the eighth stay the close desk's: it writes the vendors' records beside the world, which fails unless the file is the pinned one, records each through the action layer, and verifies them in the database after a first and a second load, which must execute no command." The count of the files named `zz-…` rises by one and the count of the photographs by three, from what the row then holds, which is ten and forty-five on `main` today, and to what those files do add: "read the vendors that need attention on a stated day, one vendor's records and what `assoc-001` paid it in 2025 against figures worked out from the world's files, and the mark on a bill's row". To what the stack is left with add: "and every vendor's records".

**In the row `make check-prod`:** after "and the documents with `verify_documents`" add ", and the vendors' records with `verify_vendor_records`". For "holds the one preparation of the demo's last step" read "holds the one preparation of the demo's 59th step": two steps follow it now. The same row's "the two drafted reports of the demo's last two steps" was stale before this piece, since the close desk's four steps follow them; the words that are true are "of the demo's 54th and 55th steps".

**Hosting rule 4**, after "a month of a third association that waits at the close desk": ", then the two commands of `scripts/check_vendor_records.sh`, the vendors' records".

**Work rule 2**, after "the label of an audit entry's actor is in `server/audit/api.py`": ", and a vendor's standing is in `server/vendors/standing.py`".

**Look rule 12**, after its first sentence: "The reader's own day is read there too, by `readersDay`, and reaches a page through `today()` of `web/src/today.ts`."

**The paragraph of the current specs**, after the sentence on `docs/specs/u3-one-set-of-words.md`: "The vendors' records are `docs/specs/v2-vendor-records.md`: a tax form on file, insurance certificates and licenses with their expiry days, one rule for a vendor's standing, shown on the list of the vendors, on a vendor's page and on a bill's row, and a year's payments held against the reporting threshold for each association."

**Two sentences of the table of targets that the two new steps make stale.** After "and `--steps 55` what it held before it gained its month at the close desk" add ", and `--steps 59` what it held before it gained its vendors' records". For "It is the demo's last step, and `make check` runs it" read "It is the demo's 59th step, and `make check` runs it".

### Where this piece meets the others

- **`u3`, one shared set of words, is on `main`.** This piece takes from it, as it was built:
  - **The table of states**, `web/src/states.ts`. Part 10 says what this piece adds there and what it takes out, and `web/src/states.test.ts`, which writes the table out, gains the same (rule 4).
  - **The table of phrases**, `web/src/commands.ts`. Once `make types` has run with the three new commands, `tsc` fails until the table holds them. This piece adds the three rows of part 3 in the order of the names, which a test holds: `record_vendor_insurance` before `record_vendor_invoice`, and `record_vendor_license` and `record_vendor_tax_form` after it. `commands.test.ts`, `AuditLog.test.tsx`, `words.test.tsx` and `zz-words.spec.ts` each hold the number of the commands, and each moves by three (rule 4). `web/src/phrases.typecheck.ts` is left as it is, and no edit is forced: it makes its tables from `COMMAND_PHRASES` itself, so each still raises its one expected error.
  - **The clock**, `web/src/times.tsx`. The reader's day is one function more there (part 9), with its test in `web/src/times.test.tsx`. No test that file holds is changed, and the test that one file builds a calendar object passes as it is.
  - **The words that stay.** A bill's "To approve", "To pay" and "Paid"; "Unpaid" on Bills, on the list of the vendors and on a vendor's page; days and months in words. The mark of this piece stands beside them and changes none.
  - **What this piece changes of it.** The column "Status" of the list becomes "Standing" and "Active" is no longer written, as `u3`'s spec foresaw. So `VENDOR` loses `active`, `zz-words.spec.ts` looks for "Standing", and the words test's answers of the vendors, of a vendor's page and of Bills gain this piece's names, with no digit in a free text, as that test asks of every answer.
- **`u6`, the money pages, is on `main`.** It changed neither vendor page nor the Bills page. This piece keeps to what it left in the shared files: the digests and the list of the money pages' classes in `styles.test.ts` (part 14), its two tests at the end of `look.test.tsx`, and its photographs `42` to `47`.
- **`u4`, what waits comes first, is built beside this one** (`docs/specs/u4-what-waits-first.md`, decision log 0058) and may be merged before it or after it. It changes Today, Work, the Invoice inbox, the Lender questionnaires and the Board packets page, and the board's and the queue's readings. It changes nothing of `Vendors.tsx`, `Vendor.tsx` and `Bills.tsx`, nothing under `server/vendors/` or `server/ledger/`, and no test of those pages. This piece changes nothing of its pages, of `server/work/`, of `web/src/App.tsx` or of the shell, and adds no kind of work. Its three forms are behind buttons, as that piece asks of a form.
  - **What the second of the two to merge joins.**
    - `make types` again, for `web/openapi.json` and `web/src/api/schema.d.ts`.
    - `web/src/states.ts` with `web/src/states.test.ts`: this piece changes the states of a vendor and the count of the states, and that one adds one constant, `NOT_FINISHED`.
    - `web/src/words.test.tsx`: this piece changes the count of the commands and the answers of the vendors, of a vendor's page and of Bills, and that one those of Today, Work and the inbox.
    - `web/e2e/zz-words.spec.ts`: this piece changes two lines (`:213`, `:573`), and that one four places of its own.
    - `web/src/look.test.tsx`: this piece changes the text of Bills, and that one the text of the inbox.
    - `web/src/pills.test.tsx`: each adds or changes tests of its own.
    - `web/src/styles.css` with `web/src/styles.test.ts`: each adds rules for its own pages.
    - `web/e2e/zz-look.spec.ts`: the list `NAMES`, the count in the head comment and the tests. This piece has `48` to `50` and that one `51` to `55`, each in a test of its own before the last, this piece's first, so that the numbers are taken in order.
    - `server/agents/tests/test_runs_demo.py`: this piece changes the number of steps, and that one the targets.
    - `docs/hosting/railway.md`: this piece changes the number of steps and the paragraph on what the demo gained and adds line 14 of the walk, and that one changes lines 9 and 12.
    - The amendments to the look spec, which stand side by side.
    - In `CLAUDE.md`, the row of `make check`: the number of the files named `zz-…`, the number of the photographs and what the files do, where each piece adds its own to what the row then holds.
- **Piece 3 of the research** (rows that name the thing) may put more into a row of Bills and of Work. The mark of this piece stands in the vendor's cell, after the name, and nowhere else.
- **`u2`.** The Bills page is its page, and the Bills page rules hold: one command at a time, a confirmation in the page, the cash shown before a payment. This piece adds one parameter to its list's request, a pill in two cells and one line in the confirmation.
- **`u1`.** A vendor's page is no page of an association and keeps its line of links. The header of an association and the shell are not touched.
- **`m4-5-1`, the close desk.** Its steps of the demo stay the 56th to the 59th. Its scripts and its browser file run after the browser files of `web/e2e/`, as they do. Once its script has given `assoc-003` its January, a vendor that association paid in January 2025 has a second row in its table of 2025; the new browser file runs before that and reads one.
- **`m3-3`.** Vendor page rule 5 holds: the new browser file issues no command and changes no bill, so `web/e2e/zz-vendor-choice.ts` is not changed.
- **`g1`.** The new server tests commit nothing, start no thread and carry no `serial` mark ("Testing Plan").
- **The generated files.** Whoever merges second runs `make types` again for `web/openapi.json` and `web/src/api/schema.d.ts`.

### What the founder should see

The draws, the counts and the five vendors below were worked out on 2026-11-28 by a script of the spec's writer that follows the table of draws and reads only `world.json` for seed 1 at full scale; the three amounts come from `events.jsonl`. The first cold review worked them out again, apart from that script, and found each right. The build works them out once more (V2-3, V2-31) and stops and reports if one differs. Every other figure is the build's to work out, as said where it stands.

The draws. Write each vendor's eleven draws on a line of its own, joined by commas, the lines in key order and each ended by a line feed: the SHA-256 of that text is `876e565f55cd3e0c57184f78e5b9761ef7430caf8d5b1964a8544b4ada7f63e1`. The draws of `vendor-001` are 6, 18, 0, 2, 5, 222869, 277802, 5, 4, 119833, 0. The file has 695 lines: 121 tax forms, 243 general liability certificates, 196 workers' compensation certificates and 135 licenses.

The five:

| Place | Vendor | What it has | State on 2026-12-15 |
|---|---|---|---|
| 41 | `vendor-041`, Benjamin, Tucker and Moore, pest control | no tax form; cover and a license in force | No tax form on file |
| 62 | `vendor-062`, Collins, Johnson and Bryant, plumbing | a form received 2024-10-11, `individual`; general liability of Fenwright Surety Mutual, `DEMO-GL-458311`, expired 2026-06-30 | Insurance expired |
| 82 | `vendor-082`, Chan-Mitchell, landscaping | a form received 2024-10-02; license `DEMO-LIC-023373`, expired 2026-09-30 | License expired |
| 102 | `vendor-102`, Robinson Group 2, pool | general liability of Elmhollow General Mutual, `DEMO-GL-324798`, expires 2027-01-09 | Insurance expires within 30 days |
| 112 | `vendor-112`, Reid, Scott and Cunningham, tree service | license `DEMO-LIC-106503`, expires 2027-01-04 | License expires within 30 days |

After `make check`, signed in as any staff member:

- **Vendors**, with **As of** set to Dec 15, 2026 and **Show** to "Needs attention": those five rows, in the order of their names, each with its amber pill. With **Show** at "All vendors": 122 vendors, 50 at a time, and an empty cell under **Standing** for the other 117. On the day the page is opened, with **As of** left alone: the vendors at places 41, 62 and 82 until 2026-12-04, with the one at place 112 from 2026-12-05 and the one at place 102 from 2026-12-10; from 2027-01-05 the one at place 112 reads "License expired", and from 2027-01-10 the one at place 102 "Insurance expired".
- **The page of Collins, Johnson and Bryant**: "Insurance expired" as an amber pill, "Standing as of Dec 15, 2026"; its tax form, "Received Oct 11, 2024", "Individual or sole proprietor", "On file"; its one certificate with "Expires Jun 30, 2026" and the amber pill "Expired"; its license, in force, and an earlier one, "Replaced". Under **Payments by year**, for 2025: the threshold of 600.00 for each association that pays, with the name of the instructions of Rev. April 2025 and the words that it is a setting; the row of Taylor Homeowners Association, 2,373.80, "Reached"; and "All associations" with the sum and no verdict. A second row stands there if Gallagher Townhomes paid the vendor in January 2025, which the build works out from `events.jsonl`.
- **The page of Salazar and Sons**, `vendor-005`: "In good standing" as plain words, and for 2025 the row of Taylor Homeowners Association, 1,665.95, "Reached".
- **Bills** of Taylor Homeowners Association: the bill `INV-vendor-041-00001` of Feb 24, 2025, 891.65, carries "No tax form on file" after the vendor's name, on any day. For the admin or an accountant, "Pay" on that row opens the confirmation with the same mark and the line that the payment is not refused. Cancel sends nothing.
- As an admin, on the page of Benjamin, Tucker and Moore, "Record a tax form" opens a form; recorded, the page says "Tax form recorded." and the standing reads "In good standing". The Audit log names the entry "Recorded a vendor's tax form", and its filter **Action** lists the three new phrases among 52 choices. Do this on a copy to be thrown away: `verify_vendor_records` then fails on that database, as it should.
- Photographs `48` to `50` are in `var/look/`.

On the hosted demo, after the first release that carries this piece: the same list and marks, and under **Payments by year** a row for each association of the demo that paid the vendor in 2025, Taylor Homeowners Association through February, Boone Townhomes through December and Gallagher Townhomes in January. The build works those rows out from `events.jsonl` for the vendors it photographs and writes them in its progress file.

## Acceptance Criteria

Each is a test that runs in `make check`, but for V2-24, which is the other gate. No test calls a model. Every day a test hands in, sets or asserts is a fixed day. The tests that draw one of the three pages for another purpose, `look.test.tsx`, `pills.test.tsx`, the shell's tests and the words piece's `words.test.tsx`, let the page read the clock, and assert nothing that depends on the day.

The world's file.

- **V2-1.** Deterministic, and alone. `write_vendor_records` on a folder written by `generate_world` writes its one file and changes no other file there. Run twice, it writes the same bytes. `world.json`, `events.jsonl` and every pinned hash that exists are unchanged, and the tests of the parameters pass unchanged. Test: `server/world/tests/test_vendor_records.py::test_vendor_records_are_deterministic`.
- **V2-2.** The rows follow the draws and the rules. For seeds 1 to 5 at small scale and seed 1 at full scale: every vendor's rows are those the table of draws and the four rules give, worked out in the test from `world.json` and the draws and not by the module; the five vendors are at their places and differ as the table of the few says; the lines are in key order, each key counts from 1 and the earlier row comes first; and every line passes the payload rules of its command. Test: `test_rows_follow_the_draws_and_the_rules`.
- **V2-3.** The draws. With a stub in the place of the stream: for each vendor in key order, eleven draws with the bounds of the table, in its order, whatever the vendor's trade or place. For seed 1 at full scale: the hash of the draws, the draws of `vendor-001`, the four counts and the five vendors of "What the founder should see". On 2026-12-15 the five stand one in each state and the other 117 are `good`; on 2026-11-28 and on 2030-12-01 the vendors that are not among the five are `good`. Tests: `test_draw_order`, `test_the_five_are_what_the_founder_should_see`.
- **V2-4.** Nothing real, and no taxpayer number. No line holds a name outside those of "The file". No text of the file holds nine digits in a row, or digits written as three, two and four or as two and seven with hyphens between. Every policy and license number begins `DEMO-`. Every carrier is one of the 48 the two lists make, and every license is issued by "Demo licensing board", a name no agency has. The file holds no email address and no street address. Test: `test_nothing_real_in_vendor_records`.
- **V2-5.** The pin and the module. `build_vendor_records` exits 0 for seed 1 at full scale with the pinned hash, exits 1 when the constant is changed in the test, and exits 0 for another seed. It removes a report that is in the folder. With no `world.json` it exits 1, names it and writes nothing. The module's imports are those part 1 allows, read by a test; on its syntax tree it draws with `randrange` alone, builds no set and imports neither `time` nor `datetime`; and `float_faults` of `server/world/tests/test_money.py` finds nothing in it. Tests: `test_build_vendor_records_checks_the_pinned_hash`, `test_the_module_imports_nothing_of_the_application`, `test_the_module_keeps_the_worlds_rules`.

The tables and the commands.

- **V2-6.** Each command stores its row. For each of the three, a call by an admin ends `executed` and stores the row with its fields and the caller; a text given with a space before and after is stored without them. A second certificate of the same kind and a second license of the same number each end `executed` and add a row. Test: `server/vendors/tests/test_commands.py::test_each_command_stores_its_row`.
- **V2-7.** Payload rules. Each of these ends `validation_error` and stores nothing but the one audit entry: a classification outside the seven; a kind outside the two; an empty carrier and one of 201 characters; a policy number that is empty, of 41 characters, that begins with a hyphen, or that holds an underscore or a letter outside ASCII; the same for a license number; an empty issuer; a day that is no day; a field that is not the command's, `taxpayer_number` among them. A vendor of another company and one that does not exist end `not_found`. Test: `test_payload_rules`.
- **V2-8.** Only a person records. For each of the three: `admin`, `manager` and `accountant` get `executed`; `read_only` gets `denied_permission`. An agent's call ends `proposed` at the default level and nothing is stored; `set_autonomy_level` with `auto` ends `validation_error`; with a stored row of `auto` written by raw SQL the agent's call still ends `proposed`. When a staff member approves the proposal the row is stored with that member as `recorded_by`. The system actor's call ends `executed`. The registry holds exactly these three from the package `vendors.commands.`, each closed to agents, none moving money, none a control command. Tests: `test_only_a_person_records`, `server/vendors/tests/test_registry.py::test_registry_holds_the_three_commands`.
- **V2-9.** The tables refuse. Each refuses `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role. Each of these, inserted by raw SQL, is refused by the database: a classification outside the seven; a kind outside the two; an empty carrier and issuer, and one of 201 characters; a policy number and a license number outside the pattern; a `recorded_by_type` outside the three; a system row with an id and a staff row with none; a vendor of another company. The owner role's `TRUNCATE` is tried in a test with no fixture and no insert, as `server/documents/tests/test_tables.py:330-336` does and says why. Test: `server/vendors/tests/test_tables.py`.
- **V2-10.** The fence. With two companies that each hold a row of each table: each reads only its own, by raw SQL and through the three readings; a command that names the other company's vendor ends `not_found` and changes no row of either. The fence test knows the three tables and their three references, and the fixture holds a row of each. Tests: `server/vendors/tests/test_tables.py::test_the_tables_are_fenced`, `server/tenancy/tests/test_fence.py`.

The rule.

- **V2-11.** The one rule, each state alone and their order. `vendor_standing` on facts written in the test, with `on` 2026-12-15: no tax form is `no_tax_form` whatever the days; a form and cover through 2026-12-14 is `insurance_expired`, and through 2026-12-15 `insurance_expiring`; a license through 2026-12-14 is `license_expired`; cover through 2027-01-14 is `insurance_expiring` and through 2027-01-15 `good`; the same two days for a license; a form and no certificate and no license is `good`. Two that apply give the first of the table: every pair of the five is tried. `record_state` gives `expired`, `expiring` and `in_force` on the same days for a row that stands, and `replaced` for one that does not, whatever its day. Test: `server/vendors/tests/test_standing.py::test_each_state_and_their_order`.
- **V2-12.** One rule, one place. On vendors made by commands, one in each of the six states, one with two kinds of cover of which one ended, one with a newer certificate after an expired one, and one whose newer certificate ends earlier than the older one and has run out, so that the newer one decides: for a fixed day, the state the list gives, the state a vendor's reading gives, the state a bill's item gives and `vendor_standing` of `standing_facts` are one; `attention=true` lists exactly those whose state is not `good`, and with them the fixture's own vendor on any day from 2025-12-01 on, since its cover and its license end on 2025-12-31; and each row's `state` is what `record_state` gives. With `vendor_standing` replaced in the test by a function that answers one fixed state of the six whatever the facts, all three readings answer that state for every vendor. Test: `server/ledger/tests/test_vendor_standing_api.py::test_the_three_readings_give_one_standing`.
- **V2-13.** No clock. The source of `server/vendors/standing.py`, of `server/ledger/vendors_api.py` and of the part of `server/ledger/api.py` that lists bills names none of `date.today`, `datetime.now`, `timezone.now`, read on the syntax tree; and no statement any of the three readings sends holds `CURRENT_DATE`, `now(` or `clock_timestamp`. Test: `test_no_reading_reads_a_date_of_today`.

The readings.

- **V2-14.** The list. Without `on` every item's `standing` is null and the answer is otherwise what it is today. With `on` each item carries its state and `soon_days` 30. `attention=true` without `on`, an `on` of `2026-02-31` and an `on` that is no day answer 422. With `on` 2026-12-15 and 120 vendors made in the test, a tax form recorded for two of every three, `attention=true` at `limit` 15 pages forty-one vendors with none twice and none missing: the forty without a tax form and the fixture's own vendor, whose cover ended on 2025-12-31. With `q` it pages those of them the search keeps. `attention=false` answers as with `attention` left out. The page is read by one statement with `on`, with `attention` and without either, for 3 vendors and for 120 more. The existing tests of the list pass with the edits rule 4 names. Test: `test_the_list_gives_each_vendor_its_standing`.
- **V2-15.** A vendor's records and years. The three lists of records come in the stated order with their fields and states; `standing` holds the three facts; without `on` it is null and the rows of the certificates and the licenses have a null `state`. On books of two associations whose next year is opened by the command, with bills of one vendor in both: `by_year` lists exactly the years in which a payment is dated, newest first; a bill dated in December 2025 and paid on 2026-01-01 counts in 2026, and one paid on 2025-12-31 in 2025; each year's rows are the associations that paid in it, by name; each year's `paid_cents` is the sum of its rows and equals the sum of that year's `paid_cents` of `by_month`; and for each association the sum of its rows over the years is the `paid_cents` of its row in `by_association`. With a table of thresholds put in place by the test, whose two years hold different amounts so that a year held to the other's amount shows: an association one cent below reads `reached` false, at the threshold and one cent above true; two associations that are each below and together above both read false; and a year with no row has a null `threshold` and a null `reached` in every row. The reading sends at most four statements that name a vendor table, for a vendor with no record and no bill and for one with nine records and bills in two associations and two years. A total above `MAX_SAFE_CENTS` answers 500, shown by replacing the function that reads the rows. The existing tests of the vendor's figures pass with the one edit rule 4 names. Test: `test_a_vendors_records_and_years`.
- **V2-16.** A year's payments against the world's files. On the small world for seed 1, with two associations replayed through two different fixed days of 2025: for every vendor, the rows of 2025 give, for each association, the sum of the `amount_cents` of that vendor's `vendor_payment_issued` events of that association dated on or before its day, worked out in the test from `events.jsonl` and from nothing the product answers; an association that paid the vendor nothing has no row, and a vendor with no payment has no year. Test: `server/world/tests/test_vendor_year_payments.py`.
- **V2-17.** A bill's row. With `on`, each item's `vendor` carries the standing of that vendor on that day; without it, null. One statement names `vendor_bill`, with `on` and without. An `on` that is no day answers 422. The vendor's bills reading answers as it did. Test: `test_a_bills_vendor_carries_its_standing`.
- **V2-18.** It warns and does not block. For a vendor in each of the five states that are not `good`, on books built by commands: `approve_vendor_bill` and `pay_vendor_bill` for its bill each end `executed`, as they do for a vendor in good standing. No module under `server/ledger/commands/` imports `vendors`, read by a test. The existing tests of the two commands pass unchanged. Test: `server/vendors/tests/test_does_not_block.py`.
- **V2-19.** Nothing is written, the fences and the settings. Each of the three readings, with its new parameters, leaves every table's row count as it was and sends no statement that changes a row but the session's; none accepts a POST. Each answers 401 with no session; each of the four roles reads them. A test holds the shipped settings to this spec: the two rows of the thresholds with their years, their cents and their names letter for letter, no row for a year after 2026, the seven classifications with the name of the form's line, and thirty days. The test writes them out and takes none from the code. Tests: `test_the_readings_change_nothing`, `server/vendors/tests/test_settings.py`.

Loading.

- **V2-20.** Load and verify. At small scale, on a freshly loaded folder: `build_vendor_records`, `load_vendor_records` and `verify_vendor_records` exit 0; the rows stored are the lines of the file; the report maps every key to the id its row has. A second load executes nothing and `verify_vendor_records --expect-replay` exits 0; on a fresh folder the first `--expect-replay` exits 1. With `id-map.json` taken away the load exits 1 and names it; with the file of another seed, and with its own file after one day of one line was changed, it exits 1 and records nothing. `load_world`'s own counts and report are unchanged. Test: `server/world/tests/test_vendor_records_load.py::test_world_vendor_records_load_and_verify`.
- **V2-21.** Verify sees each difference. `verify_vendor_records` exits 1 in each of these: one field changed in a copy of the file after the load; one line removed from such a copy; one more certificate recorded in the database for a vendor of the world; two ids swapped in a copy of the report; the report taken away. Test: `test_verify_vendor_records_sees_each_difference`.
- **V2-22.** `scripts/check_vendor_records.sh` exits 0 inside `make check` for seed 1 at full scale, before the browser files. The time the two loads take is written in the progress file; if the first takes more than 60 seconds, stop and report.

The demo.

- **V2-23.** The steps. `DEMO_STEPS` holds 61, the last two these two, and the 59 before them are as they were. The tests that count the steps hold 61, and `docs/hosting/railway.md` quotes it. On the small world, by the demo's own steps: a database that holds the first 59 gains the records at its next load, which executes as many commands for the two steps as the file has lines; the load after it executes none; and a whole load ends well and executes none where a visitor has recorded a tax form for the vendor that had none, a newer certificate and a license, and has made one vendor inactive, after which the visitor's rows are there. Tests: `server/world/tests/test_vendor_records_demo.py`, `server/world/tests/test_load_demo.py`, `server/world/tests/test_hosting_procedure.py`.
- **V2-24.** `make check-prod` exits 0 with the two steps and its new checks, from the same commit as V2-37. The entries each of the three loads gains are recorded in the progress file.

The screens.

- **V2-25.** The day. With the clock set by the test to the last second of 2026-12-15 and to the first of 2026-12-16 in the zone of the tests, Los Angeles, `readersDay()` and `today()` give those two days; at that last second, under `zoneForThisTest("Asia/Kolkata")`, they give 2026-12-16. `isDay` takes "2026-12-15", "2028-02-29", "0001-01-01" and "9999-12-31" and refuses "2026-02-31", "2026-02-29", "0000-01-01", "2026-2-3", "" and "today". `dayAsked` gives the address's `on` when it is a day and `today()` otherwise. The source of `today.ts`, `Vendors.tsx`, `Vendor.tsx` and `Bills.tsx` names no `Date`, read by the test as `web/src/dates.test.ts` reads `dates.ts`, and the test that one file builds a calendar object (`web/src/times.test.tsx:266`) passes unchanged. Tests: `web/src/today.test.ts`, and a new test in `web/src/times.test.tsx`.
- **V2-26.** The list, with stubbed answers. The columns, **Standing** the third; an empty cell for a vendor in good standing and for a null standing, the grey pill "Inactive" for one that is not active, an amber pill with each of the five states' words, and both pills for an inactive vendor without a tax form; the number in "within 30 days" is the answer's, shown with an answer of 45; the request carries `on`, and `attention=true` under "Needs attention"; **Show** and **As of** are kept in the address, a search keeps them, and they keep the search; an `on` in the address that is no day is ignored; emptying **As of** asks with today; the name's link carries `on` only when the address has it; "No vendor needs attention."; a name that holds `<b>` is shown as text. Test: `web/src/pages/Vendors.test.tsx`.
- **V2-27.** A vendor's page, with stubbed answers. The standing in its place, as an amber pill for each of the five and as plain words for `good`, with the grey pill before it for an inactive vendor, the line of the day, and nothing for a null standing; the four cards, each a `div.table-card`, with their columns, their days in words, their states as words or pills by the table, and their one line when empty. The card of the year: the field **Year** kept in the address, the bills' filter keeping it; for a year with a threshold, its two lines with the name of the instructions and the words that it is a setting, a row for each association with "Reached" or "Not reached", and the last row with the sum and an empty last cell, shown for two associations that are each below the threshold and together above it; for a year with none, "No threshold is set for" and the year, and an empty last cell in every row; the line of the tax form, on file and not; the three sentences of the limits word for word, the one that says what "Reached" does not say among them; "No payment yet." and no field. The line "Standing as of" shows the answer's `on`, shown with an answer whose day is not the day asked. A carrier that holds `<b>` is shown as text. Test: `web/src/pages/Vendor.test.tsx`.
- **V2-28.** Recording from the page. No form is open at first. Each button is drawn for an admin, a manager and an accountant, and none for a read-only member. Each form sends its one command with the payload of part 3 and nothing else; Cancel sends nothing; a second press of an unchanged form sends the same key and a changed one a new key; while it sends, both buttons are disabled; when it is carried out the form closes, the vendor is asked again and the line is shown; a 403, a 422 and no answer each show their words, and the form stays. A required field left empty sends nothing. Test: `web/src/pages/Vendor.test.tsx`.
- **V2-29.** The Bills page, with stubbed answers. The list is asked with `on`, the day of `today`, and its other requests are as they were. A bill whose vendor has a state that is not `good` shows the pill after the vendor's link, and one in good standing or with a null standing shows the cell as today. The confirmation shows the pill in the first cell, for approving and for paying; the line stands before the cards of the cash when paying, in its singular and its plural, and not when approving and not when no bill carries a mark. "Record payment" is enabled exactly when it is today, and the command sent holds today's payload and no field more. Test: `web/src/pages/Bills.test.tsx`.
- **V2-30.** The words and the look. `states.test.ts`: the table written out holds `vendor` with `inactive` alone, `vendorStanding` with its three and `vendorRecord` with its one, 59 states in all; `standingState` gives the three of the table, the two that expire soon with the number handed in, shown with 30 and with 45, each amber, and none for `good`; `recordState` gives "Expired", "Expires within 45 days" and none for the three that are no pill; `IN_GOOD_STANDING` and the three words of `VENDOR_RECORD_WORDS` are the spec's; and the scan of the pages' sources finds no page that writes "No tax form on file", "Insurance expired", "License expired" or "In good standing" as a text of its own, or the class of a pill of a colour. `pills.test.tsx`: the standing's pill is `pill amber` on the list, on a vendor's page and on a bill's row; "Inactive" is `pill grey`; "In good standing", a row's "In force", "Replaced" and "On file", and a year's "Reached" and "Not reached" are no pills. `look.test.tsx` holds the Bills page's text with one bill that carries a mark, in its row and in the confirmation to pay, with the line before the cash. `styles.test.ts`: the buttons that open a form and a form are not displayed on paper; no colour is written outside the first block and no value added to it; the four digests and the list of the selectors that scroll sideways are as they were; and no rule of this piece names a class of the money pages. `commands.test.ts`: the table holds 47 registered commands and 51 names, with the six phrases of part 3 in their places, "Record a vendor's insurance certificate" and "Recorded a vendor's insurance certificate" among them. `AuditLog.test.tsx`: the filter **Action** holds 52 choices, the three proposed phrases in their places from A to Z, after "Record a prepared close". `words.test.tsx`: a proposal, a trail entry and an audit entry of each of the 51 commands read as phrases, and the vendors, a vendor's page with records and a year's table, and Bills with a mark read the same for a reader in Los Angeles and for one in Kolkata, with no day left as stored. Test: those seven files.
- **V2-31.** In the world as the browser files of `web/e2e/` meet it, `web/e2e/zz-vendor-records.spec.ts`, which issues no command, as the admin. A helper, `web/e2e/zz-vendor-records-file.ts`, reads `vendor-records.jsonl`, `world.json`, `events.jsonl` and `replay-report.json`, works each vendor's standing out for a day by the rule of part 4, written out there again, and works out what `assoc-001` paid a vendor in 2025 by the day its replay went through. The test holds that every vendor that has a bill of `assoc-001` waiting at that day is in good standing on 2026-11-28 and on 2030-12-01, but for one, which has no tax form; and that the vendor `zz-vendor-choice.ts` chooses and the two it names as changed by earlier files are in good standing on both days. It holds that the vendor with expired insurance is neither of those two, since a payment an earlier file makes would be in the page's sum and not in the helper's. It opens the list at `?on=2026-12-15&show=attention` and finds exactly the vendors the helper finds, in name order, each with its words. It opens the page of the vendor with expired insurance at that day and finds its standing, its rows with their days in words and their states, and under the year 2025 one row, of `assoc-001`, with the helper's sum and "Reached" or "Not reached" by 60,000 cents, and the last row with the same sum and no verdict; and the page of the vendor `zz-vendor-choice.ts` chooses, with "In good standing" and its row of 2025, which reads "Reached". The helper holds that this vendor's sum of 2025 is 60,000 cents or more and below 200,000, so that a threshold of the wrong year would show. It opens the bills of `assoc-001`, finds the mark on the row of the vendor with no tax form and none on the first row, presses "Pay" on the marked row, finds the mark and the line in the confirmation, and presses Cancel. At 390 by 844 the list and a vendor's page are no wider than the window. Under print media the four new cards are no cards. The page sent nothing but the sign-in.
- **V2-32.** `zz-look.spec.ts` takes the three photographs of part 14, in order after those it takes, and its last test holds them. `zz-words.spec.ts` finds 52 choices in the filter **Action** in the world and the column "Standing" on the list of the vendors, and `zz-vendors.spec.ts` an empty cell under it for the vendor it chooses and seven cards on that vendor's page.

Four edges, each with a test of its own.

- **V2-33.** "Needs attention" keeps a vendor that is not active. With a vendor that is not active and has no tax form, and one that is not active and in good standing: `attention=true` lists the first and not the second, and with `on` each carries its standing as an active vendor does. Test: `server/ledger/tests/test_vendor_standing_api.py::test_attention_keeps_a_vendor_that_is_not_active`.
- **V2-34.** The end of the calendar. `vendor_standing` and `record_state` answer for `on` 9999-12-31 and for a record that ends on that day, and raise nothing: cover through 9999-12-31 is `insurance_expiring` with `on` 9999-12-31, and `good` with `on` 9999-11-30 and with `on` 0001-01-01. For a vendor whose cover ends on 9999-12-31, each of the three readings answers 200 with `on=9999-12-31`, the list also under `attention=true`, and gives the state the rule gives. Tests: `server/vendors/tests/test_standing.py::test_the_rule_answers_at_the_end_of_the_calendar`, `server/ledger/tests/test_vendor_standing_api.py::test_the_readings_answer_for_the_last_day`.
- **V2-35.** The load records as the system actor. After `load_vendor_records` on the small world, every row of the three tables has `recorded_by_type` `system` and no `recorded_by_id`, and the audit entry of each of its commands has the system as its actor and no staff member. Test: `server/world/tests/test_vendor_records_load.py::test_the_load_records_as_the_system_actor`.
- **V2-36.** The Bills page takes no day from its address. With `?on=2030-01-01` in the page's own address, alone and beside `status=paid`, the list is asked with today's day and with no other. Test: `web/src/pages/Bills.test.tsx`.

All of it.

- **V2-37.** `make check` exits 0 from a clean state, with `web/openapi.json` and `web/src/api/schema.d.ts` the generated ones. `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` are as they were. No file under `server/ledger/commands/`, under `server/actions/` other than the one test rule 4 names, or under `server/tenancy/` other than the one test, is changed: the founder's session reads that from the branch's diff.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

- **The gate's rules for the server's tests** (the row `make test` of `CLAUDE.md`). No test of this piece starts a thread, so none asserts that a thread is still blocked and none is marked `serial`; if the build finds it needs such a test, the test is marked `@pytest.mark.serial` directly under a comment that begins `# serial:` with its reason. No test file mixes tests that are rolled back and tests that commit: every test of this piece is rolled back, the tests of the load and of the demo among them, as `server/world/tests/test_documents_load.py` and `server/agents/tests/test_close_demo.py` are. No test is skipped, and no `skip` or `xfail` is written. A test that fails side by side is a finding: it is made safe in its own file and the founder's session is told.
- Server, world: V2-1 to V2-5 in `server/world/tests/test_vendor_records.py`, with no database; V2-16 in `test_vendor_year_payments.py`, with the helpers of `server/world/tests/replaying.py`; V2-20, V2-21 and V2-35 in `test_vendor_records_load.py`; V2-23 in `test_vendor_records_demo.py`, as `test_close_demo.py` loads the demo.
- Server, the app: V2-6 to V2-8 in `server/vendors/tests/test_commands.py` and `test_registry.py`; V2-9 and V2-10 in `test_tables.py`; V2-11 and the rule's half of V2-34 in `test_standing.py`; V2-18 in `test_does_not_block.py`; the settings in `test_settings.py`.
- Server, the readings: V2-12 to V2-15, V2-17, V2-19, V2-33 and the readings' half of V2-34 in a new file `server/ledger/tests/test_vendor_standing_api.py`, on books built with the helpers of `server/ledger/tests/`, `year_end.py` among them for the next year, and the two companies of `server/conftest.py`.
- Screens, Vitest: V2-25 in `web/src/today.test.ts` and, for the one function of `times.tsx`, in `web/src/times.test.tsx`; V2-26 in `Vendors.test.tsx`; V2-27 and V2-28 in `Vendor.test.tsx`; V2-29 and V2-36 in `Bills.test.tsx`; V2-30 in `states.test.ts`, `pills.test.tsx`, `look.test.tsx`, `styles.test.ts`, `commands.test.ts`, `AuditLog.test.tsx` and `words.test.tsx`. The tests run in the zone `web/vite.config.ts` names, and a test that needs another sets it with `zoneForThisTest` (look rule 12). A test of a form that presses a key where the page must not hear it puts the keyboard where the page listens first (Bills page rule 9).
- Browser: V2-31 and V2-32.
- `make check-years` is not asked for: the piece changes nothing of the books, the replay, an oracle or `prove_years`. `make check-prod` is, since `server/homeagent/settings.py` and `server/world/demo.py` change.
- After the tests pass, at least thirty deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them, each with its criterion:
  1. a draw skipped for a vendor whose trade has no license (V2-3);
  2. the vendor with no tax form given one (V2-2);
  3. a policy number written without `DEMO-` (V2-4);
  4. a field `taxpayer_number` added to a line of the file (V2-4);
  5. `random.random` used for one draw (V2-5);
  6. the pinned hash left as it was after a rule of the file changed (V2-5);
  7. `agent_may_execute` left at its default on one command (V2-8);
  8. `read_only` added to a command's roles (V2-8);
  9. the trigger that refuses an update left off one table (V2-9);
  10. the same-company reference left off one table (V2-9, V2-10);
  11. the fence not forced on one table (V2-10);
  12. license expired put before insurance expired (V2-11);
  13. a certificate taken as expired on its last day (V2-11);
  14. "soon" taken as fewer than thirty days, by `<` for `<=` (V2-11);
  15. the row with the latest day made to stand, and not the row recorded last (V2-12);
  16. the condition of "not in good standing" written out again in the list's statement, with the two expiring states left out (V2-12);
  17. `CURRENT_DATE` used where `on` is left out (V2-13);
  18. `attention` applied after the page is cut, so that a page comes short (V2-14);
  19. a second statement for the standing of the list (V2-14);
  20. a payment counted in the year of its invoice's day (V2-15, V2-16);
  21. `reached` by "more than" (V2-15);
  22. the verdict worked out from the company's total and given to every row (V2-15, V2-27);
  23. one association's payments counted in another's row (V2-15, V2-16);
  24. the threshold of 2026 held against the payments of 2025 (V2-15, whose table gives its two years different amounts, and V2-31, by the chosen vendor's row);
  25. a fifth statement for the years (V2-15);
  26. `pay_vendor_bill` made to refuse a vendor with no tax form (V2-18);
  27. the load's key built with a number of the run in it, so that a second load executes every command again (V2-20);
  28. `verify_vendor_records` that does not look for a row the file does not hold (V2-21);
  29. the new script put after the browser files (V2-22, by the earlier browser files);
  30. the two steps put before the close desk's (V2-23);
  31. a `new Date` written in `Vendors.tsx` in the place of `today()` (V2-25);
  32. "Active" written again for a vendor in good standing (V2-26);
  33. a verdict written in the row "All associations" (V2-27);
  34. a form open when the page opens (V2-28);
  35. "Record payment" disabled for a bill that carries a mark (V2-29);
  36. the mark drawn green, by a class written in the page (V2-30);
  37. `attention` made to leave out a vendor that is not active (V2-33);
  38. the Bills page taking `on` from its own address (V2-36);
  39. the load recording as the company's admin and not as the system actor (V2-35);
  40. thirty days added to `on` in the rule, where one day is taken from the other (V2-34);
  41. the done phrase of one command written as its proposed phrase, the word "certificate" dropped from the two phrases of `record_vendor_insurance`, and one command left out of the table (V2-30, the last by `tsc`);
  42. the sentence on what "Reached" does not say dropped from the card (V2-27);
  43. "Insurance expired" written as a text of `Bills.tsx` and not taken from the table (V2-30, by the scan of the sources);
  44. the line "Standing as of" given the page's own day and not the answer's (V2-27).

Estimate: about 65 server tests, about 45 Vitest tests, one new browser file of four tests, one new test of photographs, and the edits to three browser files.

## Shared files this piece may change

This list is closed. A file a sibling also changes is joined by whoever merges second.

| Path | What changes |
|---|---|
| `server/vendors/migrations/0001_initial.py` | new: the one migration, as part 2 writes it. The founder's folder, allowed here for that |
| `server/homeagent/settings.py` | `"vendors"` added to `INSTALLED_APPS`, after `"documents"`. Nothing else |
| `server/world/params.py` | `VENDOR_RECORDS_SEED_OFFSET` and its comment, added at the end |
| `server/ledger/vendors_api.py` | the list's two parameters, its item's `standing` and its statement; a vendor's `on`, its five new names, the one statement of its records, and the statement by association, whose rows stand by year as well. The vendor's bills reading is as it is |
| `server/ledger/api.py` | the bills list alone: `on` in `AssociationBillListParams`, `standing` in `BillVendorOut`, and the reading of the facts. Nothing of the summary, the cash, the trial balance, the entries or the bank |
| `server/conftest.py` | the three commands at the end of `build_company`, the three names of `CompanyData`, and the docstring of `two_companies` |
| `server/tenancy/tests/test_fence.py` | the three tables with one row each, the three references, 46 and 48 to 49 and 51, and the comments above them. The founder's folder, allowed here for that |
| `server/world/tests/loading.py` | `expected_counts` gains the three tables with 0 |
| `server/actions/tests/test_permissions.py` | `SYSTEM_ACTOR_FILES` gains `world/vendor_records_load.py`, and the docstring that lists the files. The founder's folder, allowed here for that |
| `server/ledger/tests/test_registry.py` | the tuple of command packages gains `"vendors.commands."`, and the comment says seven |
| `server/ledger/tests/test_vendors_api.py`, `test_bills_api.py` | the edits rule 4 lists |
| `server/world/tests/test_money.py` | one new test that applies `float_faults` to `vendor_records.py`. No test it has changes |
| `Makefile` | the targets `vendor-records` and `load-vendor-records`, and one line in `check`, `scripts/check_vendor_records.sh`, after `scripts/check_board_report.sh`. No line it has is changed |
| `scripts/check_prod.sh` | the verify line, the count of the three tables, its head comment, and the comments at `:54` and `:178` that call the close desk's steps the demo's last |
| `scripts/check_close_desk.sh` | the comment at `:20-21` that calls its four commands the last four steps of the demo. No command of it changes |
| `server/world/demo.py`, `server/world/management/commands/load_demo.py` | the two steps and the docstring; the docstring and the `help` |
| `server/world/tests/test_load_demo.py`, `test_demo_year_and_packet.py`, `server/agents/tests/test_lender_demo.py`, `test_report_demo.py`, `test_runs_demo.py`, `test_close_demo.py` | the count of steps, the commands a whole load executes, and the lines a load ends with, as rule 4 lists |
| `docs/hosting/railway.md` | the number of steps it quotes, what the demo gained, and one line of the walk |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/api/commands.typecheck.ts` | two calls for each of the three commands, after the last call that is there, and its head comment |
| `web/src/pages/Vendors.tsx`, `Vendor.tsx`, `Bills.tsx` | as parts 10, 11 and 12 say |
| `web/src/states.ts`, `web/src/states.test.ts` | what part 10 lists: two tables, two functions and two constants of words, and `active` taken out of `VENDOR`. No other state, colour or function changes |
| `web/src/times.tsx`, `web/src/times.test.tsx` | one function, the reader's day, and its test. Nothing they hold is changed |
| `web/src/commands.ts`, `web/src/commands.test.ts` | three rows: the three commands with their two phrases, in the table and in the table the test writes out |
| `web/src/pages/AuditLog.test.tsx` | the count and the list of the choices of the filter **Action**, three more |
| `web/src/words.test.tsx` | the count of the commands, and the stubbed answers of the vendors, of a vendor's page and of Bills, which gain this piece's names |
| `web/src/styles.css`, `web/src/styles.test.ts` | rules for the new parts and for paper, with no colour and no value added |
| `web/src/pages/Vendors.test.tsx`, `Vendor.test.tsx`, `Bills.test.tsx`, `web/src/pills.test.tsx`, `web/src/look.test.tsx` | the new tests, and the edits rule 4 lists |
| `web/e2e/zz-vendors.spec.ts`, `web/e2e/zz-look.spec.ts`, `web/e2e/zz-words.spec.ts` | the edits rule 4 lists |
| `docs/progress/v2-vendor-records.md`, `docs/decision-logs/0062-v2-choices.md` | new, the build's own |

New: `server/vendors/` (`__init__.py`, `apps.py`, `models.py`, `settings.py`, `standing.py`, `commands/` with its three commands, `migrations/`, `tests/`); `server/world/vendor_records.py`, `vendor_records_load.py` and the three management commands `build_vendor_records`, `load_vendor_records` and `verify_vendor_records`; the four new test files under `server/world/tests/` and `server/ledger/tests/test_vendor_standing_api.py`; `scripts/check_vendor_records.sh`; `web/src/today.ts`, `web/src/today.test.ts`; `web/e2e/zz-vendor-records.spec.ts` and `web/e2e/zz-vendor-records-file.ts`.

Not changed, and this list is closed too: `world.json`, `events.jsonl` and every pinned hash that exists; `server/world/generator.py`, `documents.py`, `documents_load.py`, `mail.py`, `questions.py`, `reports.py`, `replay.py`, `loader.py` and the two oracles; every file under `server/ledger/commands/`; `server/ledger/models.py`, every migration that exists, `status.py`, `cash.py`, `balances.py`, `statements.py`, `statements_api.py`, `bank.py`, `checks.py`; `server/tenancy/` but for the one test; `server/actions/` but for the one test; `server/accounts/`, `server/audit/`, `server/agents/` but for the four demo tests, `server/packets/`, `server/portal/`, `server/documents/`, `server/work/`; `server/homeagent/api.py`, `urls.py`, `screens.py`; `db/`; `scripts/` but for the three named; a Compose file, a `Dockerfile`; `web/src/shell/`, `web/src/App.tsx`, `web/src/dates.ts`, `web/src/money.ts`, `web/src/idempotency.ts`; `web/src/phrases.typecheck.ts`, `web/vite.config.ts`, `web/src/test/`; every page but the three; `web/e2e/zz-vendor-choice.ts`, `bills.spec.ts`, `invoice-inbox.spec.ts`, `zz-bills-trial-balance.spec.ts`, `zz-work.spec.ts`, `zz-money-pages.spec.ts` and every other browser file but the three named; `web/playwright.config.ts`, `web/playwright.close.config.ts` and `web/e2e-close/`; every spec; `CLAUDE.md`.

## Rules for this piece, on top of the parent's

1. Three tables, one migration, three commands, and no more. No model of another app is changed, and no index, no dependency, no job and no endpoint is added. If the piece seems to need one, stop and report.
2. No taxpayer number, and no part of one, is generated, stored, shown, logged or written in a test. The tax form's table and payload hold no text field. No test's made-up data is shaped like one.
3. The ledger rules bind, and no test of a ledger rule is weakened. No command of the ledger changes, and none reads a vendor's record. Money is integer cents: a year's figure is a sum, and nothing is divided or rounded.
4. An existing test is changed only in these places, each change listed in the progress file with its file, line and reason; any other change to an existing test is a reason to stop and report. No test is weakened, skipped or deleted. Every line named here was confirmed on `main` at `34f5358`, and the test that holds it was read. Where `u4` is merged first and has moved a line of a file both pieces change, the build finds the place by what it holds and says so in the progress file.
   - `server/ledger/tests/test_vendors_api.py:356-366`: the keys of a vendor's answer gain `standing`, `tax_forms`, `insurance`, `licenses` and `by_year`. `:582-612`: each of the three expected items gains `"standing": None`. Reason: the readings are widened, and without `on` the standing is null.
   - `server/ledger/tests/test_bills_api.py:80`: the expected item's `vendor` gains `"standing": None`. The same reason.
   - `server/ledger/tests/test_registry.py:131-141`: the seventh package, and the word in the comment.
   - `server/tenancy/tests/test_fence.py`: the comment at `:34-54`, which counts the fixture's commands, says 49 at `:34` and gains its lines after `:54`; `:59-60`, 46 to 49 and 48 to 51; three rows after `:145`; three references after `:255`. Reason: the fixture runs three commands more.
   - `server/world/tests/loading.py:180`: three tables with 0 after it. Reason: the loader records none.
   - `server/actions/tests/test_permissions.py:79-96`, `:100-103`: the one file more, and its name in the docstring.
   - `server/world/tests/test_load_demo.py`. `:48`, a name for the new report beside the documents'. `:49-54`, the comment and `STEPS = 61`, with 59 kept under a name of its own. `:59-62`, `REPORTING` gains 61, and its comment the words for it. `:68-73`, a clause in the docstring of `expected_steps`, and its two lines more after `:143`. `:198-234`, `write_reports` has the stub of the 61st step write its report, as the 12th writes the documents'. `:306` and `:399`, the report joins those taken away after a whole run. `:432-433`, the report is taken away for the 61st step as the documents' is for the 12th. `:772-790`, the names of the last steps gain the two, and the four of the close desk are counted up to them. `:810`, `:813`, `:856`, `:858`, `:860`, `:872`, `:884`, `:885`, `:922`, `:959` and `:1008`, 59 to 61 in a quoted line. `:866`, the tuple gains 61. `:878`, 60 to 62 among the numbers refused. `:965`, the list gains 60 and 61, and the docstring at `:970-974` names the two. Reason: the demo has two steps more, and the second writes a report.
   - `server/world/tests/test_demo_year_and_packet.py`: `:61-68`, the comment and `ALL = 61`; `:238-251`, the comment and the sum, which gains the commands of the two steps, counted in the test from the file's lines.
   - `server/agents/tests/test_lender_demo.py`: `:52-59`; `:283-286`, the comment; `:289` and `:304-305`, the sum; `:290-302`, the places of the lines counted from the end, with the two new lines after the close desk's. `test_report_demo.py`: `:44-49`; `:240-242` and `:391-393`, the comments; `:245`, `:266-267` and `:395`, the sum; `:246-264`, the places. `test_close_demo.py`: `:54-57`; `:135`, the words of the docstring that call the four the last four; `:167-168`, the comment; `:171` and `:179-180`, the sum; `:173-177`, the places. `test_runs_demo.py`: `:32-34`. Reason for all four: a whole load runs two steps more and executes their commands.
   - `web/src/pages/Vendors.test.tsx`: a line at its head that puts a fixed day in the place of `today`; `:12-13`, the two names that go leave the import; `:24-36`, the vendor of the tests gains `standing` where the generated type asks for it; `:113-115` and `:183-185`, the comments; `:128`, "Standing" for "Status"; `:133` and `:144`, an empty cell for "Active"; `:140`, the row of the inactive vendor stays as it is; `:168-176`, the cell of a vendor in good standing holds no element and that of an inactive one the grey pill; `:180`, `:270-273`, `:291`, `:331-332`, `:384-386` and `:442`, each request gains `on` after what it holds; `:216-223`, the two assertions on `activeText` and `activePill` go with the functions, and the grey pill "Inactive" is held by the list's own test. Reason: the column is the standing, and the list asks with a day.
   - `web/src/pages/Vendor.test.tsx`: a line at its head for `today`; `:22-23`, a name for the request as it is sent, with `on`, beside the route's; `:259`, `:419`, `:547`, `:607`, `:669` and `:805`, that name in each list of requests; `:39-84`, the vendor's answer gains the five new names where the generated type asks for them; `:262-264`, the comment; `:318-324`, no pill "Active", the grey pill for an inactive vendor, and the count of pills; `:449`, seven cards for three; `:706-709`, the bill's vendor gains `standing` where the type asks for it; `:803`, the bills' request gains `on`. Reason: the page shows the standing and the records, and asks with a day.
   - `web/src/pages/Bills.test.tsx`: a line at its head for `today`; `:31`, `:695`, `:697`, `:704`, `:723-726`, `:1217`, `:1220`, `:2896` and `:2898-2901`, each request of the list gains `on` after what it holds; `:59-62` and `:563-566`, the bill's vendor gains `standing` where the type asks for it. Reason: the list asks with a day. No other line of that file changes.
   - `web/src/pills.test.tsx:86`, `:130`: the bill's vendor gains `standing` where the type asks for it.
   - `web/src/look.test.tsx`: `:424-463`, the second bill's vendor carries a standing that is not good, and the other two bills' vendors `good`; `:465-467`, the comment; `:538-548`, its row gains the mark's words after the vendor's name; `:618-633`, the confirmation to pay gains them after the name, and the line after the total. The confirmation to approve the first bill (`:585-592`) is as it is. Reason: look rule 8, which has a page's words change by a spec and that test with them.
   - `web/src/states.test.ts`: `:149-153`, `vendor` holds `inactive` alone, under a comment that says so, and the two new tables follow it in the table written out (`:52-164`); `:176-178`, the three lines of comment, for what the table now holds; `:197`, 59 for 56; `:364-365`, the words the scan looks for gain "No tax form on file", "Insurance expired", "License expired" and "In good standing". The two functions and the two constants of words are held by new lines. Reason: the table is this piece's place for its states.
   - `web/src/commands.test.ts`: the table written out gains `record_vendor_insurance` before `record_vendor_invoice` (`:205`) and the other two after it; `:261`, 47 for 44; `:295`, the comment; `:297` and `:325`, 51 for 48; `:356-358`, 51, 51 and 102 for 48, 48 and 96. Reason: three commands more, each with two phrases.
   - `web/src/pages/AuditLog.test.tsx`: `:60-109`, the list gains the three proposed phrases with their names after "Record a prepared close" (`:102`); `:208`, 52 for 49; `:402`, the comment's 48. Reason: the filter holds every command of the table.
   - `web/src/words.test.tsx`: `:106`, the comment's 48; `:109`, `:155` and `:195`, 51 for 48; `:235` and `:248`, 102 for 96, two audit entries for each command, and `:251`, `8 + 52` for `8 + 49`, the choices of the filter (the three added on 2026-11-29 by the founder's session, on the build's stop); `:561-566`, the bill's vendor carries a standing that is not good; `:575-609`, the vendor's answer gains the five names, with records and a year whose free texts hold no digit; `:1279-1293`, the list's item gains `standing`; and the `words` of the entry of a vendor's page (`:1307-1313`) gain the new days as the page writes them. Reason: the test draws one of each command and these three pages.
   - `web/e2e/zz-vendors.spec.ts`: `:118`, an empty text for "Active"; `:330`, the comment; `:337` and `:343`, seven cards for three. Reason: the chosen vendor is in good standing, and its page has four cards more.
   - `web/e2e/zz-words.spec.ts`: `:213`, 52 choices for 49; `:573`, "Standing" for "Status". Reason: three commands more, and the column's new name. After `:569`, one line that waits for the table's seven columns before they are read: a repair of a test of `main`, which the build found and measured and which `main` took with `u4` (added on 2026-11-29 by the founder's session).
   - `web/e2e/zz-look.spec.ts`: three names more in `NAMES` (`:36-82`), the counts in its head comment (`:12-31`), and the new test before its last (`:1091`).
   - `web/src/styles.test.ts` and `web/src/times.test.tsx`: no line they hold changes. Each gains a test.
5. The standing has one rule and one place, and every reader calls it there. The readings read and write nothing, read no clock, and run inside the company's fence. The founder's session reads the code for this at the merge.
6. The look rules bind. No colour is written outside the first block and no value is added to it; no image, font or icon file; nothing the server sends is set as HTML; a state is a pill only where an element holds the state and nothing else, with its class from `web/src/states.ts`; a table stands in a card that scrolls sideways.
7. The existing browser files meet the world they expect: `assoc-001` alone has books, every vendor they read is in good standing, and no file but the three named is changed.
8. No model is called. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
9. Made-up data only, addresses at `example.com` only, and nothing copied from another product: the clean-room rule of `CLAUDE.md` holds. Do not open the site of a maker of software for associations, for property management or for accounting. If you know of a real insurer with one of the 48 names, or of a real body called "Demo licensing board", say so in the progress file.
10. The settings are those this spec writes. The founder's session read the two thresholds and the seven classifications in the IRS's own text on 2026-11-29, so the build does not check them and opens no site for them. Their strings are pinned, the two names of the instructions letter for letter. If one seems wrong, stop and report; do not look for another. No page and no test quotes the tax instructions: the page names the instructions a threshold was read in.
11. Choices this spec leaves open go in `docs/decision-logs/0062-v2-choices.md`. Progress goes in `docs/progress/v2-vendor-records.md`: the edits to existing tests, the paths changed, the pinned hash, the draws' hash as the build found it, the time of the two loads, the entries each load of `make check-prod` gains, the rows of the demo's vendors by association, the deliberate breaks, what was looked at in the photographs, what was not verified, and the text proposed for `CLAUDE.md`. The build does not change `CLAUDE.md`.

## Known limits accepted for this piece

`docs/specs/v3-insurance-required.md` ended two of these: a company can say what general liability cover every vendor must have, and a certificate holds its first day and its amounts. What license a vendor needs, and a certificate's file, are still not held.

- An association's payments of a year are held to the threshold whatever their method and whatever the vendor's classification. The ledger pays by check and by bank transfer only. Which payments the tax instructions count is not worked out, and the card says in plain words that "Reached" says nothing of whether a payment is to be reported.
- The page states facts and no duty. It files nothing, withholds nothing and sends nothing to a vendor. The company's total has no verdict, and no list says which vendors reached a threshold across the company.
- A threshold exists only for a year the settings hold: 2025 and 2026. A change to a setting is a change to the code, and a change to the seven classifications is a migration as well.
- The rule looks at what is on file. A vendor with a tax form and no certificate or license on file is in good standing: which vendors need a license, and what cover, is not held. No public source read gives required limits for a vendor's cover.
- A certificate has no first day and no amount, a license no class, and neither says which association it names. A certificate's file is not kept.
- Nothing stops a person from typing a real number into a carrier, a policy number, a license number or an issuer. The tax form has no such field.
- A record cannot be changed: a wrong row is followed by a right one, which then stands, and the wrong one is still shown, as "Replaced". A license recorded under a wrong number is put right only by a row of that same number. A person who records an old certificate after a newer one makes the old one stand. Which row was recorded last is read from the ids, which rise with time: two rows of one kind recorded for one vendor by two people within the same thousandth of a second may stand in either order.
- The day is the person's own clock's, so two people in two zones can read two standings around midnight. The Bills page takes no `on` from its address.
- The world's records end on fixed days. On the hosted copy the two vendors that "expire soon" do so only from early December 2026 to early January 2027, and read "expired" after. **As of** shows any day. The cover of a vendor in good standing ends in 2031, longer than a real policy runs, so that nothing goes stale before December 2030; from then the demo and the earlier browser files would read marks.
- A vendor that is not active is still given a standing and still marked on a bill's row.
- No kind of work is made for a vendor that needs attention, and Today and Work do not count one.
- An agent's call of one of the three commands ends as a proposal with no association. No agent of the product makes one, and such a proposal leads to the audit log on the Work page.
- The list's filter and a vendor's records were not measured on more than the world's 122 vendors and 695 rows.
- After a person records something for a vendor of the world on the development database, `verify_vendor_records` fails there until `make reset`.
- How the new parts look is judged from three photographs, in Chromium only.

## Rollback Plan

Revert the merge commit. The list, a vendor's page and the Bills page are then as they were, and the three readings answer as before. The migration has reverse SQL; until it is run backward the three tables and their rows stay, and nothing reads them. On a hosted copy the two steps are gone from the list at the next release, the rows they recorded stay, and no step that remains needs them. The file is under `var/`, which git ignores. No books change in either direction.

## Effort Estimate

Four to five days. The world's file, the loader and the demo about a quarter; the tables, the commands and the rule a quarter; the three readings and their tests a fifth; the three pages, the forms and their tests the rest, with the two gates. No paid call. These are estimates, not measurements.

## Out of Scope

- Blocking, holding or delaying a payment for a vendor's standing, and any change to a command of the ledger.
- Backup withholding, in any form.
- Producing, filling or filing any tax form, and any statement of who must file.
- A taxpayer number, its status, and matching it with the tax authority.
- Contracts, bids and their renewal.
- Uploads of a file or a picture of a form, a certificate or a license.
- Emails or any message to a vendor, and reminders.
- Anything an agent proposes about a vendor, and an agent that reads these records.
- A kind of work for a vendor that needs attention, and a count on Today.
- A year's payments by method or by classification, a list of the vendors that reached a threshold, and an export.
- Whether an association is named on a certificate, limits of cover, a license's class, and a check with a licensing body.
- Correcting or withdrawing a record.
- `CLAUDE.md`, which is the founder's.

## Related

- The research: `Homeagent staff screens improvements` (piece 8 and the row **Vendors**), and `domain_expectations.md` (key question 3), with their sources.
- `docs/specs/m3-3-vendor-page.md` (the vendors and a vendor's page), `docs/specs/m2-1-governing-documents.md` (the pattern of records beside the world), `docs/specs/u2-bills-and-trial-balance.md` (the Bills page), `docs/specs/m4-5-1-close-desk.md` (the demo's last four steps), `docs/specs/h1-demo-hosting.md` and `h2-demo-year-and-packet.md` (the demo), `docs/specs/g1-server-tests-side-by-side.md` (the gate's rules for a test), `docs/specs/d1-look-of-the-screens.md` (the look).
- The two screens pieces this one builds on, both on `main`: `docs/specs/u3-one-set-of-words.md` and `docs/specs/u6-money-pages.md`, with `docs/progress/u3-one-set-of-words.md` and `docs/progress/u6-money-pages.md`. The piece built beside it: `docs/specs/u4-what-waits-first.md`. Decision log `0058`, which orders the nine pieces.
- The notes beside this spec, `v2-notes.md`: what is still not verified.

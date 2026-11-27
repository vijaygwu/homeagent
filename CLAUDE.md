# homeagent

Agent-first management software for US community associations (HOAs and condos), sold to management companies. It covers fund accounting, workflows and portals, and is designed so that AI agents do the work inside it.

The approved plan is `docs/plans/2026-11-23-agent-first-hoa-platform.md`. Read it before starting any milestone. Decisions and their reasons are in `docs/decision-logs/`.

## Stack

- Server: Python 3.13 managed by uv, Django 6.1, Django Ninja 1.8, psycopg 3, and the `anthropic` SDK 2 for the one product agent
- Screens: React 19, Vite 8, TypeScript 5.9, as a single-page app
- Database: Postgres 18 in Docker Compose

There is no job queue and no hosting yet. Do not add either inside a task. See `docs/decision-logs/0003` through `0005` for the reasons behind these choices.

The current specs are `docs/specs/m1-ledger.md`, with nine child specs beside it, and `docs/specs/m4-1-invoice-agent.md`, the first product agent. The first piece of M3, the owner portal, is `docs/specs/m3-1-owner-portal.md`. Its second piece, the board packet, is `docs/specs/m3-2-board-packet.md`. The first piece of M2, governing documents, is `docs/specs/m2-1-governing-documents.md`. The one before it, `docs/specs/m0-foundations.md`, is built, and its conventions still apply. Build, test and run commands are the Makefile targets below. Every Python and Node command runs in a Compose service, never on the host. Copy `.env.example` to `.env` first, and have Docker running. `ANTHROPIC_API_KEY` stays empty in `.env` unless the invoice agent's eval is to be run; nothing else needs it, and with it empty nothing can call a model.

| Target | What it does |
|---|---|
| `make build` | Builds the `server`, `tools` and `web` images. |
| `make up` | Starts `db`, applies migrations as the owner role, then starts `server` and `web` and waits until all three are healthy. |
| `make down` | Stops the containers and keeps the database volume. |
| `make reset` | Stops the containers and discards the database and `node_modules` volumes. |
| `make types` | Exports the OpenAPI schema to `web/openapi.json` and regenerates `web/src/api/schema.d.ts`. Both files are committed. |
| `make test` | Rebuilds the `homeagent_test` database, with autovacuum off for its tables (`docs/decision-logs/0034`), then runs ruff, mypy and pytest in `tools`, and Biome, `tsc --noEmit` and Vitest in `web`. |
| `make check` | The merge gate: `make types`, fails if either generated file is untracked or differs from its committed copy, then `make test`, then `scripts/check_full_world.sh`, then `scripts/check_month_close.sh`, then `scripts/check_invoice_inbox.sh`, then `scripts/check_documents.sh`, then the Playwright tests in the `e2e` service. It calls no model and needs no API key. The first script wipes the development database, generates and loads the full world for seed 1, and verifies it after a first and a second load. The second replays the events of `assoc-001` through January 2025 through the ledger's commands, adopts the world's budget for 2025, reconciles its two bank accounts for that month, closes the month, checks the books and the bank's side against an independent calculation, and checks the month's four statements against a second one; does the same for February 2025 on top of January; and then runs all of it again, which must execute no command of the replay, find the adoption of the budget a replay, and change nothing in the books. The third writes the invoice agent's golden set beside the world, which fails unless the file is the pinned one, and takes in three hand-written invoice emails and codes them with a stand-in for the model. The fourth writes the governing documents of every association and their answer key beside the world, which fails unless both files are the pinned ones, records every document through the action layer, and verifies them in the database after a first and a second load, which must execute no command. The browser tests, one file at a time, then open the trial balance, the bank reconciliation and the four statements of February, approve and pay one more bill of that association, dated in March, and approve the agent's coding of one email in the invoice inbox. As a manager they make three board packets for February 2025 of that association, read the first against figures worked out from the world's files apart from the product, and check that it prints without its header, its links and its Print button, with each section but the note on a page of its own. They also invite two owners of that association as a manager, and as each owner set a password, read the home's balance, sign out and sign in again. And they open and search the documents of two associations as a manager. The stack is left running with that world loaded, the budget for 2025 adopted, those two months closed, that bill paid, one more bill of `assoc-001` open, the one recorded from the inbox, every association's documents recorded, those two owners holding a login, and three board packets for February 2025 of `assoc-001`, versions 1 to 3, the first two with a note. |
| `make check-years SCALE=full JOBS=4` | The proof that the whole made-up company closes all 24 months. It is not part of `make check`. Runs `scripts/check_all_months.sh`, which discards the development database, generates and loads the world for seed 1 at that scale (`full` or `small`), and takes every association through both years of its events with `manage.py prove_years`, `JOBS` shards side by side: 2025 is replayed and its budget adopted, and each of its months is reconciled, closed and checked against the two independent calculations; 2026 is opened, its budget adopted and its events replayed; 2025 is closed and its year end checked; each month of 2026 is reconciled, closed and checked; and 2027 is opened and 2026 closed and checked. A summary then holds what the shards wrote against `world.json`, `events.jsonl` and the database, and `assoc-002` is run a second time, which must change nothing in the books. The stack is left running with every month of every association of that world closed. It calls no model and needs no API key. Run the small one, which takes about three minutes, whenever `server/world/replay.py`, an oracle, a verify command or `prove_years` changes, and the full one, which took 21 to 27 minutes with four shards on the founder's laptop, before anything that touches the books is merged. |
| `make world SEED=1 SCALE=full` | Runs `make build`, then writes the synthetic company and its events for that seed and scale (`full` or `small`) to `var/world/seed-1-full/`, which git ignores. |
| `make load-world SEED=1 SCALE=full` | Runs `make build`, then creates the company written by `make world` in the development database, through the action layer, and writes `id-map.json` and `load-report.json` beside `world.json`. Running it again finishes a crashed load, or changes nothing. |
| `make documents SEED=1 SCALE=full` | Runs `make build`, then writes `documents.jsonl` and `document-facts.jsonl` beside `world.json`: five governing documents for every association and an amendment for some, and the answer key that says where each fact is written. It reads `world.json` and does not change it, and fails for seed 1 at full scale unless both files have the hashes pinned in the code. |
| `make load-documents SEED=1 SCALE=full` | Runs `make build`, then records every document of `documents.jsonl` in the development database with `record_document`, as the system actor, for the company `make load-world` made, and writes `documents-report.json` beside it. Running it again executes nothing. A changed template needs `make reset` and a fresh load: a recorded document is never changed. |
| `make replay ASSOC=assoc-001 THROUGH=2025-01-31 SEED=1 SCALE=full` | Runs `make build`, then sets up the ledger of that association of the loaded world, opens a bank account behind each of its two cash accounts, and records its assessments, owner payments and vendor invoices, the approvals and payments of its vendor bills, and its transfers to the reserve account, dated on or before that day, through the action layer, and adds one run to `replay-report.json` beside `world.json`. An approval, a payment and a transfer run as the staff member the event names; everything else runs as the system actor. Running it again finishes a crashed replay, or changes nothing; a later day is replayed on top of an earlier one. |
| `make eval-invoice-agent SET=dev MAX_USD=4` | Runs `make build`, then runs the invoice agent on one set of its golden set (`dev`, `test`, `holdout-a` or `holdout-b`) against the loaded world for seed 1, with the model `HA_INVOICE_AGENT_MODEL` names, and prints the score. It calls the model and spends money: it needs `ANTHROPIC_API_KEY` in `.env` and a spend limit on the key's workspace at the provider, and it stops before `MAX_USD` for the run and before nine tenths of `HA_MODEL_SPEND_LIMIT_USD` (30 dollars unless set) for everything. A run on a set of 500 marks that set spent in `docs/evals/invoice-agent-runs.jsonl`, for good. No other target calls a model. |

`make up`, `make types` and `make test` run `make build` first. For a one-off command use `docker compose run --rm tools uv run manage.py <command>`; `tools` is the only service that holds the owner role's password. A replayed month is reconciled, closed and checked with `docker compose run --rm server uv run manage.py reconcile_month --dir /repo/var/world/seed-1-full --association assoc-001 --period 2025-01`, and then `close_month` and `verify_ledger` with the same three arguments, in that order: a month does not close until both bank accounts are reconciled. The world's budget for a year is adopted with `docker compose run --rm server uv run manage.py adopt_world_budget --dir /repo/var/world/seed-1-full --association assoc-001 --year 2025`, which posts nothing to the books. A month's balance sheet, income statement against that budget, owners' balances by age and vendors' bills by age are checked with `verify_statements` and the three arguments of `verify_ledger`, once the month is replayed and reconciled and the budget adopted; the month may be open or closed. Both oracles take every fiscal year that ended before the day asked about to be closed, so for a month of 2026 `verify_ledger` and `verify_statements` expect 2025 to be closed: `verify_statements`, which also checks an open month, fails for a month of 2026 until it is. A ledger's next twelve months are opened with `docker compose run --rm server uv run manage.py open_year --dir /repo/var/world/seed-1-full --association assoc-001 --first-period 2026-01`; a fiscal year is closed with `close_year` and `--year 2025` in place of `--first-period 2026-01`, once its twelve months are closed and the months of the next year are open; and its year end is checked with `verify_year_end` and the arguments of `close_year`. The first month of a fiscal year does not close until the year before it is closed. The world's documents in the database are checked against the file they came from with `docker compose run --rm server uv run manage.py verify_documents --dir /repo/var/world/seed-1-full`. The invoice agent's spend is kept in `var/model-spend.jsonl`, which is not tracked and is never edited or deleted; `docs/evals/invoice-agent-runs.jsonl` and `docs/evals/invoice-agent.md` are tracked, are written only by `manage.py eval_invoice_agent`, `show_invoice_eval_failures` and `code_invoice_emails`, and say which sets of 500 are spent.

gstack's `/build-check` runs the merge gate and nothing else. The next line declares it:

gstack:verify: make check

## Design rules

1. **One action layer.** Every change to data is a typed, permissioned, audited command. Screens, API and product agents all call the same commands. Nothing writes to the database around them.
2. **Autonomy levels.** Each command is Off, Suggest or Auto per association. Any command that moves money starts at Suggest. Spend caps are enforced in the action layer, never in a prompt.
3. **Evals before autonomy.** A product agent moves to Auto only after it clears its pass bar on its golden set.
4. **Synthetic world only.** There is no real customer data. All tests, evals and demos run on the generated management company. Never add real names, addresses or account numbers.
5. **Never hold funds.** Payments go through a processor.

## Ledger rules

These were checked against published statements of real associations on 2026-11-24, during `/spec` for M1. All nine held, and rules 2, 3 and 9 were reworded (`docs/decision-logs/0010`). Any later change is recorded in a decision log.

1. Every journal entry balances: total debits equal total credits.
2. Each fund balances on its own. An amount one fund owes another and has not yet settled in cash sits in due-to and due-from accounts, and those accounts net to zero across the association. The number of funds is not fixed at two.
3. For every unit, the amount owed sums to the receivables control account and any credit sums to the prepaid-assessments account. Vendor balances sum to the payables control accounts.
4. Posted entries are never edited or deleted. A correction is a reversing entry.
5. Nothing posts into a closed period.
6. Money is stored as integer cents. No floating point.
7. Every entry records who or what posted it, through which command, and when.
8. An entry never touches another association's accounts, and no query crosses management companies.
9. Each reconciled bank account's balance equals that account's ledger cash balance after outstanding items.

A test that fails on any of these blocks the merge. Do not weaken or skip such a test to get a change through.

## Portal rules

1. An owner's login belongs to one management company. Sign-in is given the company first, at `/portal/signin/<company id>`, and looks only at that company's logins. No function reads `portal_user` or `portal_invite` across companies, and both are fenced with `FORCE`.
2. A staff session opens no owner endpoint and an owner's session opens no staff endpoint. The lockout counts an owner's sign-in under `portal:<company id>:<email>`, apart from staff and apart for each company.
3. A sign-up link is stored nowhere. It is signed when a staff member takes it, each taking is in the audit log, and the invite's row decides whether it still works.
4. Only `server/portal/logins.py` creates or changes an owner's login. A password, a token or a link is never in a command's payload or result, a log or a test's output.
5. An owner sees the homes they own today, by the database's date, and the charges and payments since their own first day. What came before is one figure.

## Document rules

1. A document is recorded once, whole, as numbered sections of plain text, and is never changed or deleted. A change to the rules is an amendment, which names the document it amends.
2. Only a person records a document. An agent may propose one and no more, whatever level is set.
3. Which amendment stands in a section's place is read from equal section numbers and nothing else. A replaced section is still shown, and always marked as replaced.
4. Nothing the server sends for a document is ever set as HTML in a page.
5. The world's documents are made up, written for this project, cite no statute and are not legal texts. A template holds no figure outside a fact's clause, and the answer key says where each fact is written.

## Packet rules

1. A board packet is what a board was given for a closed month. It is made only by `make_board_packet`, it holds the figures themselves and not a pointer to the month, and it is never changed or deleted: making the month again adds a version. The database refuses a packet for a month that is not closed.
2. A packet of `content_version` 1 holds what the four functions of `server/ledger/statements.py` return today, and its page draws them with the tables of `web/src/pages/statementTables.tsx`. Whoever changes the shape a statement function returns, or one of those components, keeps today's for packets of version 1, by a copy chosen by `content_version`. `web/src/pages/board-packet-v1.sample.json` holds that to account: a server test stores its content and reads it back equal through the endpoint, and a page test draws it and compares every line with text written out in the test.
3. The association's name on a packet's cover is the one saved in its content. The management company's name and the maker's email are read when the packet is opened. Whoever adds a way to rename a company or to change a staff member's email saves the old one with the packet.
4. A packet's note, like everything else the server sends, is shown as text and never set as HTML.

## How work is split

- One job per agent, stated in one sentence, with one proof of done.
- Each agent edits only the folders named in its task.
- `server/actions/`, `server/tenancy/`, `db/init/` and every `migrations/` folder are shared and owned by the founder. If a task needs a change there, stop and ask. The one exception is M0, where the agent building the foundations creates them because nothing exists yet.
- Each agent works in its own git worktree with its own database. Keep worktrees outside `/tmp`.
- Long tasks keep a progress file in the repo and update it as they go.
- A non-obvious choice gets a short entry in `docs/decision-logs/`, in the same change as the code.

## Clean-room rule

Build from public descriptions of what this kind of software does. Do not copy any competitor's code, screens, text, help content or name, and do not use anyone's login to study a competitor's product.

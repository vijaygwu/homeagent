# homeagent

homeagent is management software for US community associations: homeowners' associations (HOAs) and condominiums. It is built for the management companies that run many associations at once, and it covers their accounting, their recurring workflows, and portals for owners and vendors.

"Agent-first" has a narrow meaning here. Software agents do the routine work, but an agent never writes to the database directly. Today it proposes a command, a staff member approves or rejects it, and every write, from a screen or from an agent, goes through one action layer that checks permission and records what happened.

## Status

homeagent is private and pre-release. It runs as a laptop stack under Docker Compose ([`docker-compose.yml`](docker-compose.yml)) and as a hosted demo built from one production image and a database image ([`Dockerfile`](Dockerfile), [`docs/hosting/railway.md`](docs/hosting/railway.md)). Everything runs on a synthetic management company that [`server/world`](server/world) generates. There is no real customer data anywhere in the project ([`CLAUDE.md`](CLAUDE.md), design rule 4).

Last checked against commit `148caae`.

The hosted demo calls no model. It shows drafts made by the stand-in, which is code that answers in place of a model ([`docs/specs/h1-demo-hosting.md`](docs/specs/h1-demo-hosting.md)).

## The idea in one picture

An agent reads an invoice that a vendor sent by email and works out what it is: which association, which vendor, what amount, which expense account. It does not record the invoice. It proposes the command `record_vendor_invoice`, and the proposal waits for a person. When a staff member approves, the action layer runs the command, which posts a journal entry to the ledger. Each step leaves an entry in the audit log: the proposal, the approval, and the command that ran.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/01-propose-approve.dark.svg">
  <img src="docs/images/01-propose-approve.light.svg" alt="An agent reads an invoice email and proposes a command. A staff member approves it. The action layer runs the command, and the ledger and the audit log change." width="100%">
</picture>

<details>
<summary><b>Where this is in the code</b></summary>

- The agent's runner is [`server/agents/invoice.py`](server/agents/invoice.py). It treats the model's answer as untrusted and checks seven fields before it proposes anything.
- The action layer is `execute()` in [`server/actions/execute.py`](server/actions/execute.py). A waiting command is a row of `Proposal` in [`server/actions/models.py`](server/actions/models.py).
- A person approves with the command `approve_proposal` ([`server/actions/commands/approve_proposal.py`](server/actions/commands/approve_proposal.py)).
- The invoice command is [`server/ledger/commands/record_vendor_invoice.py`](server/ledger/commands/record_vendor_invoice.py). It records an expense and a payable. It pays nobody.

</details>

## Tour of the product

One React app serves three audiences, each with its own sign-in: staff of the management company, owners, and vendors ([`web/src/Root.tsx`](web/src/Root.tsx)). Staff do the work and approve what agents propose. Owners and vendors see only what concerns them.

<details>
<summary><b>The staff app</b></summary>

The side navigation has twelve places ([`web/src/shell/Shell.tsx`](web/src/shell/Shell.tsx)):

| Place | What it shows |
| --- | --- |
| Today | What waits, by kind, and every association with its work |
| Work | The items that wait for a person |
| Associations | Every association, and the way into one |
| Vendors | Every vendor, with what was billed, paid and is still owed |
| Invoice inbox | Invoice emails and what the agent made of each |
| Lender questionnaires | Questionnaires with their drafts and answer sheets |
| Owner emails | Owners' emails and their replies |
| Owner questions | What owners asked in the portal, and the staff's replies |
| Architectural requests | What owners asked to change about the outside of their homes, the day to decide by, and what the association decided |
| Agents | The runs of the agents |
| Audit log | Every command call that reached the action layer |
| Staff | The people who sign in, with name, email and role |

Inside an association there are ten tabs: Trial balance, Bills, Bank, Close, Statements, Board packets, Owners, Documents, Rule sheet and Inspections.

</details>

<details>
<summary><b>The owner portal and the vendor portal</b></summary>

An owner signs in under `/portal` ([`web/src/portal`](web/src/portal)) and sees the homes they own today, what each owes, a home's charges and payments, and where the association's assessments go (an assessment is the regular amount an association bills each home). An owner can also ask a question about a home, or ask to change the outside of it, and read the answer or the decision there. A vendor signs in under `/vendor-portal` ([`web/src/vendor-portal`](web/src/vendor-portal)) and sees where each of its own invoices stands, and sends new ones, which a person of the staff records or returns. Both get in through an invite link that staff issue.

</details>

<details>
<summary><b>The main workflows</b></summary>

The agents are the seven rows of `AGENTS` in [`server/agents/work.py`](server/agents/work.py), and two that no worker runs yet, the Architectural request agent and the Onboarding agent: code reads a request to change a home as it is stored, and an association's documents when a person asks.

| Workflow | What a person does | What an agent does |
| --- | --- | --- |
| Invoices | Approves or rejects the proposed invoice, then approves and pays the bill | The Invoice agent reads the email and proposes `record_vendor_invoice` |
| Month close | Approves the steps in order at the close desk (the Month close page), or rejects them | The Close agent works out the steps that close the earliest open month and proposes each one. It is code and calls no model |
| Board reports | Decides on the proposed board packet | The Board report agent drafts the manager's report of a closed month and proposes the packet with that report as its note |
| Lender questionnaires | Finalizes the answer sheet the lender is told | The Lender questionnaire agent drafts an answer to each question, citing the association's documents |
| Inspections and violations | Starts a round, decides on findings, notices and closings | The Inspection agent reads each photograph against the association's rules, and proposes findings, later notices and closings |
| Owner email | Finalizes the reply the owner is told, or sets the email aside | The Owner reply agent drafts a reply |
| Owner questions | Approves the drafted answer, replies, or closes the question | The Homeowner assistant proposes an answer where a section of the documents or a figure of the home's account states it. Otherwise a person replies |
| Architectural requests | Records the day to decide by, and what the association's committee or board decided, on a section of its documents | The Architectural request agent shows what the association's documents say of the request, each part with its sentence, and proposes the day to decide by. It is code that knows the made-up documents' wording alone, and calls no model. No agent may decide a request, and no day that passes decides one |
| Rule sheet | Adds an association and its documents, asks for them to be read, and confirms, changes or settles each of 32 rules | The Onboarding agent proposes the value of each rule with the sentence it rests on. It is code that knows the made-up documents' wording alone, and calls no model. Where two sections differ or nothing was found, a person says |

No agent can carry out the commands that finalize a lender's answers or an owner's reply, at any setting. A person signs those.

</details>

## The things the product knows about

A management company manages many associations. Each association has homes, owners, and books of its own. The books use fund accounting: an association keeps its money in separate funds (here, operating and reserve), and each fund must balance on its own.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/02-domain-model.dark.svg">
  <img src="docs/images/02-domain-model.light.svg" alt="A company manages associations and hires vendors. An association has homes with owners, and a ledger of funds, accounts, monthly periods and journal entries." width="100%">
</picture>

<details>
<summary><b>Glossary, with the code's model names</b></summary>

| Term | Model | Meaning |
| --- | --- | --- |
| Company | `Company` | A management company. Every other row belongs to one company and is visible only to it |
| Association | `Association` | A community association the company manages: an HOA, a condo or a townhome community |
| Home | `Unit` | A home or lot inside an association |
| Owner | `Person` + `Ownership` | A person, and the span of dates in which they own a home. The same `Person` can also be a resident or hold a board seat |
| Vendor | `Vendor` | A contractor the company hires. A vendor belongs to the company, not to one association |
| Fund | `Fund` | A pool of money an association keeps apart: `operating` or `reserve` |
| Account | `Account` | One account of an association's chart of accounts. It belongs to exactly one fund |
| Period | `Period` | One calendar month of one association's books. It is open or closed, and it only goes from open to closed |
| Journal entry | `JournalEntry`, `JournalLine` | One posted entry and its debits and credits, in whole cents. It is never edited or deleted. A mistake in a general entry is corrected by a reversing entry |

The models are in [`server/accounts/models.py`](server/accounts/models.py), [`server/tenancy/models.py`](server/tenancy/models.py) and [`server/ledger/models.py`](server/ledger/models.py).

</details>

## Architecture

One React app with three sign-ins (staff, owner, vendor) talks to one Django server. Every write, from a screen or from an agent, goes through the action layer into Postgres, where each company sees only its own rows. On the laptop only, a schedule in Temporal (a service that starts work on a schedule and keeps timers) starts each pass, and one worker process carries it out. The worker has seven agents, six of which call the model API through a spend guard, which reserves each call's cost before the call is sent.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/03-system-overview.dark.svg">
  <img src="docs/images/03-system-overview.light.svg" alt="One React app with three sign-ins talks to a Django server. Every write, from a screen or an agent, goes through one action layer into Postgres. On the laptop only, Temporal starts each pass of a worker whose seven agents reach the model API through a spend guard." width="100%">
</picture>

<details>
<summary><b>The stack, with versions</b></summary>

From [`server/uv.lock`](server/uv.lock), [`web/package-lock.json`](web/package-lock.json) and the image tags.

| Part | Version | Notes |
| --- | --- | --- |
| Python | 3.13 | Image `python:3.13-slim` |
| Django | 6.1.3 | |
| Django Ninja | 1.8.0 | The HTTP API |
| psycopg | 3.3.9 | The Postgres driver |
| anthropic SDK | 2.14.0 | The model API client |
| Temporal Python SDK (`temporalio`) | 1.37.0 | Pinned exactly |
| Temporal server | image `temporalio/temporal:1.10.1` | Development server, laptop only |
| LangGraph | 1.2.25 | Used by one agent's repair loop. Installed in the development image only |
| Postgres | 18 | Image `postgres:18-alpine` |
| React | 19.3.1 | |
| Vite | 8.3.8 | |
| TypeScript | 5.9.3 | |
| Node | 24 | Image `node:24-slim` |

</details>

<details>
<summary><b>Repository map</b></summary>

```text
.
├── CLAUDE.md                 rules for coding agents
├── Makefile                  every command a developer runs
├── docker-compose.yml        the laptop stack
├── docker-compose.prod.yml   the production stack, run locally
├── Dockerfile                the production image
├── db/                       database roles and privileges
├── docs/                     plans, specs, decision logs, evals
├── scripts/                  check scripts that `make check` runs before a merge
├── server/                   the Django project
│   ├── homeagent/            settings, URLs, the API instance
│   ├── accounts/             companies, staff users, sign-in
│   ├── tenancy/              associations, homes, people, vendors
│   ├── actions/              the action layer: execute()
│   ├── audit/                the append-only audit log
│   ├── ledger/               funds, journal, bills, bank
│   ├── agents/               the nine agents and worker
│   ├── packets/              board packets
│   ├── documents/            association documents, in sections
│   ├── vendors/              vendor tax, insurance, license records
│   ├── signoffs/             who checked, what was sent
│   ├── inspections/          rounds, photographs, violations, notices
│   ├── correspondence/       owner emails and replies
│   ├── assistant/            owners' questions, answers and replies
│   ├── architectural/        requests to change a home, readings, decisions
│   ├── onboarding/           an association's rule sheet, readings, rules
│   ├── work/                 what waits for a person
│   ├── portal/               owner logins and endpoints
│   ├── vendorportal/         vendor logins and endpoints
│   ├── world/                the synthetic company generator
│   └── tuning/               prompt tuning harness
└── web/                      the React app
    ├── src/pages/            staff screens
    ├── src/shell/            staff navigation and tabs
    ├── src/portal/           owner portal
    ├── src/vendor-portal/    vendor portal
    └── e2e*/                 Playwright browser tests
```

</details>

## Every write is a command

No screen and no agent writes to the database directly. Every change to data is a *command*: a named class with a typed payload, a list of staff roles that may run it, and one handler ([design rule 1](CLAUDE.md#design-rules)). All commands go through one function, `execute()` in [`server/actions/execute.py`](server/actions/execute.py), which checks the call, runs it, and writes one audit entry that says how it ended. The screens reach it over HTTP at `POST /api/commands/{name}` ([`server/actions/api.py`](server/actions/api.py)); the agents call `execute()` in process and have no HTTP path.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/04-command-pipeline.dark.svg">
  <img src="docs/images/04-command-pipeline.light.svg" alt="The numbered steps of execute(): company fence, validate, replay check, references exist, permission, claim the key, autonomy level and spend cap for agents only, and run the handler. Each refusal has a named outcome, and step 10 writes one audit entry for every ending but a replay." width="100%">
</picture>

<details>
<summary><b>The steps of <code>execute()</code></b></summary>

The caller is an `Actor` of type `staff`, `agent` or `system` ([`server/actions/actor.py`](server/actions/actor.py)), and `execute()` raises unless it runs inside a transaction. The step numbers are the code's own, and the diagram's.

| Step | What it does | How a call can end there |
|---|---|---|
| 1 | Calls `set_company` with the actor's company (see [Keeping companies apart](#keeping-companies-apart)) | |
| 2 | Validates the payload against the command's `Payload` model | `rejected_invalid` / `validation_error` |
| 3 | Looks for a stored result under the idempotency key | The stored result, marked `replayed`, or `rejected_invalid` / `key_reuse_mismatch` |
| 4 | Checks that every row the payload names exists in the actor's company | `rejected_invalid` / `not_found` |
| 5 | Checks permission. Staff: an active user whose role is in the command's `permission_roles`. Agent: an active agent, and not a control command. System: always passes | `denied_permission` / `forbidden` |
| 6 | Claims the key by inserting a `command_result` row | As step 3, if another transaction claimed the key first |
| 7 | Agents only: reads the autonomy level | `blocked_off`, or `proposed` |
| 8 | Agents only, for a command that moves money: compares the amount with the spend cap | `held_over_cap` |
| 9 | Runs the handler in a nested transaction, so its rows roll back if it fails | `executed`; `rejected_invalid` with the handler's own code, or `duplicate` on a unique-key violation; `denied_permission`; `failed` / `internal_error` |
| 10 | Writes one `audit_entry` row in the outer transaction | Every outcome above |
| 11 | Keeps the result against the key, or frees the key | |

Over HTTP, `executed` is a 200 and `denied_permission` a 403. `rejected_invalid` is a 422 for `validation_error`, a 404 for `not_found` and a 409 for any other code. `failed` is a 500 whose body says only `internal error`.

</details>

<details>
<summary><b>Idempotency keys</b></summary>

An *idempotency key* is a string the caller makes up, 1 to 200 characters and required on every call, so that sending a call twice has the effect of sending it once. The `command_result` table holds one row per company and key, with the command, the SHA-256 of the validated payload, the actor and, once the call ends, its outcome.

- **Replay.** The same key, command, payload and actor gets the stored result back. Nothing runs and no audit entry is written.
- **Mismatch.** The same key with anything else different ends `rejected_invalid` / `key_reuse_mismatch`.
- **Retry.** Only `executed`, `proposed` and `held_over_cap` are kept. Any other outcome frees the key.

</details>

<details>
<summary><b>The audit log and sign-offs</b></summary>

The `audit_entry` table ([`server/audit/models.py`](server/audit/models.py)) gets one row for every call that reaches the action layer: actor, command, payload, outcome and error code. A body the API refuses before `execute()` runs is audited too, by `record_rejected()`, and a `failed` call keeps only the exception's class name. The migration [`server/audit/migrations/0001_initial.py`](server/audit/migrations/0001_initial.py) revokes `UPDATE`, `DELETE` and `TRUNCATE` from the server's role, and triggers raise on all three for every role.

*Sign-offs* ([`server/signoffs/`](server/signoffs/models.py)) are four tables protected the same way: a reconciliation reviewed, a packet given to the board, a packet's review ratified, and an answer sheet sent to a lender. A trigger refuses a review by the person who reconciled.

</details>

## From proposal to decision

An agent's call does not have to run. Staff set, for each command, how far agents may go, and the default is that an agent's call becomes a *proposal*: a stored command and payload that a person approves or rejects. The limits live in the action layer, at steps 7 and 8 of `execute()`, and not in any prompt ([design rule 2](CLAUDE.md#design-rules)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/05-proposal-lifecycle.dark.svg">
  <img src="docs/images/05-proposal-lifecycle.light.svg" alt="An agent's call is blocked, held as a proposal or run, depending on the autonomy level and spend cap; a proposal waits until a staff user with the right role approves or rejects it" width="100%">
</picture>

<details>
<summary><b>Autonomy levels and spend caps</b></summary>

| Level | What happens to an agent's call | Outcome |
|---|---|---|
| `off` | Refused | `blocked_off` |
| `suggest` | Stored as a proposal | `proposed` |
| `auto` | Runs, subject to the spend cap | `executed`, or `held_over_cap` |

A level is set per command, for one association or the whole company; `autonomy_level()` reads the association's row, then the company's, and falls back to `suggest`. A *spend cap* is the most an agent may move in one call, in cents, looked up the same way and falling back to zero. It applies to the commands marked `moves_money`, today `pay_vendor_bill` and `transfer_between_funds`; a call over it becomes a proposal with the reason `over_cap`. Only an `admin` can run `set_autonomy_level` and `set_spend_cap`.

</details>

<details>
<summary><b>What an agent may never do</b></summary>

Two lists in the code limit agents whatever level is set.

- **Propose only.** A command with `agent_may_execute = False` is treated as `suggest` even if a stored row says `auto`, and `set_autonomy_level` refuses to store `auto` for it. 48 commands carry the flag, among them `post_journal_entry`, `adopt_budget` and `close_fiscal_year`.
- **Never.** The 21 names in `CONTROL_COMMANDS` ([`server/actions/registry.py`](server/actions/registry.py)) fail the permission step for every agent. They set agents' limits, create agents, decide proposals or record what an agent did, plus `add_inspection_photograph`, whose picture a proposal cannot hold, and the ones by which the system speaks for a signed-in owner or vendor, `ask_owner_question`, `submit_architectural_request` and `submit_vendor_invoice` among them.

</details>

<details>
<summary><b>Approving and rejecting</b></summary>

`approve_proposal` and `reject_proposal` are commands themselves, open to the roles `admin`, `manager` and `accountant`. Approval ([`server/actions/commands/approve_proposal.py`](server/actions/commands/approve_proposal.py)) does four things in order:

1. Locks the proposal row. If it is no longer pending, the call ends `proposal_not_pending`, so of two decisions made at once only the first counts.
2. Checks that the approver's role is one the stored command allows. A person cannot approve what they could not run themselves.
3. Validates the stored payload again and checks again that the rows it names exist, because the data may have changed since the agent proposed it.
4. Runs the stored command's handler, writes a second audit entry for that command with the approver as actor, and marks the proposal `approved`.

If a step fails, the proposal stays pending. Rejecting runs nothing, so it needs only the rejecting command's own roles.

</details>

## Keeping companies apart

The product is *multi-tenant*: many management companies share one database. What keeps them apart is Postgres *row-level security*, a database feature that attaches a filter to a table so that a query sees and writes only the rows the filter allows. A query that forgets to filter by company returns nothing instead of another company's rows ([decision log 0004](docs/decision-logs/0004-company-fence.md)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/06-company-fence.dark.svg">
  <img src="docs/images/06-company-fence.light.svg" alt="Each request sets its company at the start of its transaction, and the database then shows that request only its own company's rows" width="100%">
</picture>

<details>
<summary><b>How the fence is built</b></summary>

- **A setting for each transaction.** `set_company()` ([`server/tenancy/context.py`](server/tenancy/context.py)) stores the company's id in the Postgres setting `app.company_id`, for the current transaction only. Every request runs in one transaction, and the auth class calls `set_company` at its start. `execute()` calls it again as its first step.
- **A policy on every table.** Each table with a `company_id` column, and the `company` table, has a policy named `tenant_isolation` that compares the row's company with the setting, for reads and for writes ([`server/tenancy/rls.py`](server/tenancy/rls.py)). With no company set, no row matches.
- **Forced.** Postgres exempts a table's owner from its policies unless row-level security is *forced*. It is forced on every fenced table but `staff_user`, which sign-in must search by email before the company is known. A test lists the tables and fails if one lacks the policy.
- **Roles that cannot bypass it.** [`db/init/00-roles.sh`](db/init/00-roles.sh) creates two roles, both `NOSUPERUSER NOBYPASSRLS`. `homeagent_owner` runs migrations. `homeagent_app` is the role the server connects as.
- **Company-matching foreign keys.** Postgres does not apply row-level security to foreign-key checks, so a plain key could point at another company's row. `same_company_fk()` adds a second key on `(company_id, id)` beside the plain one, so a row can only reference rows of its own company.

</details>

<details>
<summary><b>Three kinds of session</b></summary>

The three kinds share one session cookie, and each auth class accepts only its own kind, so no session opens another kind's endpoints.

| Session | Auth class | What it may see |
|---|---|---|
| Staff | `StaffSessionAuth` | The company's data, through the staff endpoints and commands, limited by role |
| Owner | `PortalSessionAuth` | Eleven endpoints: who they are, their homes, one home's account, where the assessments go, and sign-out ([`server/portal/api.py`](server/portal/api.py)); and their questions, one of them, asking one, and asking for a person after an answer ([`server/assistant/api.py`](server/assistant/api.py)); and their requests to change a home, and sending one ([`server/architectural/api.py`](server/architectural/api.py)) |
| Vendor | `VendorSessionAuth` | Six endpoints: who it is, its own invoices, what the form that sends one offers, what it sent, the sending of one, and sign-out ([`server/vendorportal/api.py`](server/vendorportal/api.py)) |

The fence limits every session to its company. The portals' own queries narrow an owner to their homes and a vendor to its invoices.

</details>

## The ledger

An association's books use *fund accounting*: its money is kept in separate funds, here an operating fund for day-to-day costs and a reserve fund for large repairs. Each fund has its own accounts and its books must balance on their own. The ledger ([`server/ledger/`](server/ledger/posting.py)) enforces its rules twice, in the command and again in the database, and a month is locked only after the bank statement agrees with the books.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/07-ledger-month-close.dark.svg">
  <img src="docs/images/07-ledger-month-close.light.svg" alt="A month's bank statement is imported and reconciled against the journal, and then the month is closed and takes no more entries" width="100%">
</picture>

<details>
<summary><b>Entries: whole cents, balanced in every fund</b></summary>

Money is an integer number of cents. The `Cents` type in [`server/actions/registry.py`](server/actions/registry.py) refuses strings, floats and booleans. A journal line stores one signed amount: positive is a debit, negative a credit.

An entry must sum to zero inside each fund it touches. `check_lines()` in [`server/ledger/posting.py`](server/ledger/posting.py) checks this before anything is written, so the call ends cleanly as `unbalanced`. A constraint trigger, `journal_line_balanced` in [`server/ledger/migrations/0001_initial.py`](server/ledger/migrations/0001_initial.py), checks it again in the database.

Example: `transfer_between_funds` moves $500.00 of cash that the operating fund owes the reserve fund.

| Fund | Account | Debit (cents) | Credit (cents) |
|---|---|---:|---:|
| Operating | Due to (from) reserve fund | 50,000 | |
| Operating | Operating cash | | 50,000 |
| Reserve | Reserve cash | 50,000 | |
| Reserve | Due from (to) operating fund | | 50,000 |

Each fund's two lines cancel. An entry that only credited operating cash and debited reserve cash would balance in total and still be refused.

</details>

<details>
<summary><b>Rows that are never changed</b></summary>

`post_entry()` is the only function that inserts journal rows. The same migration revokes `UPDATE`, `DELETE` and `TRUNCATE` on `journal_entry` and `journal_line` from the server's role, and triggers raise on all three for every role. A mistake in a general entry is corrected with `reverse_journal_entry`, which posts a new entry with the opposite lines. An entry can be reversed once, and the reversal may be dated in a later month if the original's month is closed.

</details>

<details>
<summary><b>The month: statement, reconcile, close</b></summary>

1. **Import.** `import_bank_statement` stores one month of one bank account as the bank reports it and posts nothing. Statements arrive in order, each must open at the balance the last one closed at, and the lines must add up to the closing balance.
2. **Match and reconcile.** `match_bank_statement` matches statement lines to journal lines by rule, and `match_bank_line` lets a person match what the rules could not. `reconcile_bank_account` then refuses if a line is unmatched or if the statement's closing balance differs from the ledger's cash balance after deposits and payments still in transit.
3. **Close.** `close_period` ([`server/ledger/commands/close_period.py`](server/ledger/commands/close_period.py)) refuses with the first condition that fails: `earlier_period_open`, `prior_year_open`, `not_tied` (a fund does not balance, or the owners' or vendors' detail does not add up to its ledger account) or `not_reconciled`. Otherwise it stores every account's balances for the month and marks the month closed.

Months close in order, and a closed month does not reopen: one trigger lets a period's status go only from `open` to `closed`, and another refuses any entry dated in a closed period.

</details>

## The agents

The agents are scheduled background jobs, not chat assistants. Each is a Django management command. In a run, code picks the work, the model answers in a fixed shape (one call for each item, though two agents may ask again, below), code checks the answer, and the result is a request to `execute()` that, in this version, a person always approves. The model has no tools and writes nothing itself.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/08-agent-run.dark.svg">
  <img src="docs/images/08-agent-run.light.svg" alt="One agent run: code picks the work, the model makes one call with a fixed answer shape, code checks the answer, and execute() stores a proposal for a person to approve" width="100%">
</picture>

The table `AGENTS` in [`server/agents/work.py`](server/agents/work.py) lists seven, in the order a worker calls them.

| Agent | Command | Calls the model? | What it produces |
|---|---|---|---|
| `homeowner_assistant` | `answer_owner_questions` | Yes | An answer to a question an owner asked in the portal, made of quotations and figures that code checks, as `post_assistant_answer`. By default, and on the hosted demo, code answers six suggested questions inside the request and no model is called |
| `close` | `prepare_closes` | No | The steps of a month's close, each proposed: `match_bank_statement`, `record_bank_item`, `reconcile_bank_account`, `close_period` |
| `invoice` | `code_invoice_emails` | Yes | A coded vendor bill from an email, as `record_vendor_invoice` |
| `lender` | `draft_lender_questionnaires` | Yes | Draft answers to a lender's questionnaire, as `finalize_lender_questionnaire` |
| `report` | `draft_board_reports` | Yes | The manager's report for a closed month, as the note of `make_board_packet` |
| `inspection` | `read_inspection_photographs` | Yes | A proposed finding for each condition a photograph shows (a photograph it cannot read goes to a person), and a proposal to close a violation that a later round shows put right |
| `owner_reply` | `draft_owner_replies` | Yes | A draft reply to an owner's email, as `finalize_owner_reply` |

An eighth piece of work, the violation follower in [`server/agents/follow.py`](server/agents/follow.py), is plain code. It calls no model and proposes the next notice under the Inspection agent's name.

The Architectural request agent, in [`server/agents/architectural_request.py`](server/agents/architectural_request.py), has no row there yet. While `HA_ARCHITECTURAL_STAND_IN` is 1, as it is by default and on the hosted demo, code reads each request to change a home inside the request that stores it, and proposes `record_architectural_decide_by_day`. A model is its second build ([`docs/specs/m4-8-architectural-request-agent.md`](docs/specs/m4-8-architectural-request-agent.md)).

The Onboarding agent, in [`server/agents/onboarding.py`](server/agents/onboarding.py), has no row there either. While `HA_ONBOARDING_STAND_IN` is 1, as it is by default and on the hosted demo, code reads an association's documents inside the request that asks for it, and proposes `record_association_rules`, one call for each group of rules. A model is a later build ([`docs/specs/m5-1-association-onboarding.md`](docs/specs/m5-1-association-onboarding.md)).

<details>
<summary><b>Identity and memory: database rows, and nothing else</b></summary>

An agent is one row of `Agent` in [`server/actions/models.py`](server/actions/models.py): a company, a name and an `is_active` flag, with no password and no token. A run builds `Actor.for_agent(agent)` and calls the same `execute()` a screen does.

An agent keeps nothing between runs. Each call is a system prompt and one user message, sent with the SDK's `messages.parse` and a Pydantic class as `output_format`, and passes no tools ([`server/agents/model.py`](server/agents/model.py)). What an agent "remembers" is what the tables say: [`server/agents/models.py`](server/agents/models.py) records, for example, that an email was coded (`InvoiceCoding`), and an [idempotency key](#every-write-is-a-command) such as `invoice-agent:` plus the email's id does the rest. Two agents may call more than once for one item: the lender agent asks again, up to three calls, when a reply is not whole, and the owner-reply agent has the repair loop described below.

</details>

<details>
<summary><b>Untrusted text, and the checks on every answer</b></summary>

Text written outside the company goes to the model inside named tags: `<untrusted_email>`, `<untrusted_questionnaire>`, `<untrusted_bill>`. The instructions tell the model to treat it as data.

The code does not rely on that. `check_answer` in [`server/agents/invoice.py`](server/agents/invoice.py) accepts an answer only if its association and vendor ids are among those that were sent, its account is one of the listed accounts, its date is a real day, its amount is within bounds and its texts are within their lengths. An answer that breaks a rule goes to a person, with a reason the code writes. The other agents have their own checks: `check_reply`, `check_draft` and `broken_rule`.

</details>

<details>
<summary><b>Evals before autonomy</b></summary>

Design rule 3 in [`CLAUDE.md`](CLAUDE.md) says an agent moves to Auto only after it clears its pass bar on a golden set (see [Testing and evals](#testing-and-evals)). No agent has moved: the invoice, close and report runners stop if their command is set to `auto`, and what the other three propose can never run without a person.

</details>

## What a model call costs, and the guard in front of it

Every model call is reserved before it is sent and settled when it is answered. The record is one file that is only ever appended to. The guard is a best effort: its own docstring says the hard limit is the one set on the API key's workspace at the provider.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/09-spend-guard.dark.svg">
  <img src="docs/images/09-spend-guard.light.svg" alt="The spend guard: a call is reserved at its worst-case cost before it is sent, then settled at its real cost; a failed call keeps its reservation as spent, and a call with no answer blocks every call for 15 minutes" width="100%">
</picture>

<details>
<summary><b>The ledger file and its rules</b></summary>

[`server/agents/spend.py`](server/agents/spend.py) keeps the ledger at `var/model-spend.jsonl`, which git ignores: one JSON line per event (`reserved`, `settled`, `failed`, `cleared`, `opening`), in millionths of a dollar.

- **Reserve, then send.** `reserve()` works out the worst case from the request's size and `max_tokens`, and refuses if it would pass nine tenths of the limit or the run's own `--max-usd`.
- **Settle or fail.** A reply settles at its real cost. An error from the API leaves the reservation counted as spent.
- **Open attempt.** A reservation with no end may still be running at the provider, and stops every further call for 15 minutes.
- **Halt.** A reply billed more input tokens than were reserved stops all calls until a person runs `clear_model_spend_halt`.
- **One at a time, no hidden retries.** A command holds an exclusive file lock, and the client is built with `max_retries=0` ([`server/agents/model.py`](server/agents/model.py)).

</details>

<details>
<summary><b>Limits, model ids and prices</b></summary>

The limit for everything is `HA_MODEL_SPEND_LIMIT_USD`, 60 dollars unless set. A worker with a real model also needs `--max-usd-a-day`: [`server/agents/work.py`](server/agents/work.py) totals the ledger for the UTC day and hands each command what is left as its `--max-usd`. Each agent's model id is a setting in [`server/homeagent/settings.py`](server/homeagent/settings.py), and a model with no row in [`server/agents/prices.py`](server/agents/prices.py) cannot be called.

</details>

## Work that starts by itself

Temporal is an open-source server that runs long-lived work and remembers how far it got. A *workflow* is the ordered list of steps; Temporal records each step in a history and replays that history to resume, so workflow code must be deterministic. An *activity* is a step's real work, such as a database query, and a *durable timer* is a wait that survives a restart.

homeagent uses Temporal to decide when the agents run. It is a development feature: the hosted demo runs none of it, and `manage.py work` refuses to start there.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/10-temporal.dark.svg">
  <img src="docs/images/10-temporal.light.svg" alt="Temporal starts a pass on a schedule; the pass calls each agent's command once as an activity; a separate workflow per violation looks, proposes a notice when one is due and waits, until the violation is closed or gone" width="100%">
</picture>

<details>
<summary><b>The schedule, the worker and the pass</b></summary>

`make work` starts the Compose profile `work`: Temporal's development server and a worker, `manage.py work`, which serves one company. By default the worker uses the stand-in, which calls nothing, and then skips the Owner reply agent and the Homeowner assistant, so it runs five of the seven. It creates a schedule that starts a pass every 15 seconds by default, and skips a pass while one runs ([`server/agents/management/commands/work.py`](server/agents/management/commands/work.py)).

A pass is the workflow `AgentsPass` in [`server/agents/work_pass.py`](server/agents/work_pass.py). It runs one activity per agent, in order. Each activity calls that agent's command, is tried once, and has a two-hour timeout. If the activity fails or times out, the agent's code for that pass is `lost` and the pass moves on. An agent whose command met trouble rests: 60 seconds, then twice as long each time, up to an hour.

</details>

<details>
<summary><b>A violation's course</b></summary>

A violation that has a notice and is not closed gets its own workflow, `ViolationCourse` ([`server/agents/violation_course.py`](server/agents/violation_course.py)). It looks once a day (an hour after a look that was lost), proposes the next notice if the condition was seen again, and waits, never more than seven days, until a look finds the violation closed, gone or without a notice. The look and the proposing are plain functions in [`server/agents/follow.py`](server/agents/follow.py), wrapped as activities by [`server/agents/follow_temporal.py`](server/agents/follow_temporal.py).

</details>

<details>
<summary><b>Two design points</b></summary>

- **The facts live in Postgres.** Temporal is handed agent names, a violation's id, codes and numbers of seconds. Its history holds no email text, no amount and no person's name.
- **Changes to a workflow are guarded.** A course can outlive the code that started it, so a new step goes behind `workflow.patched`, and tests replay the recorded histories under [`server/agents/tests/histories/`](server/agents/tests/histories/) against the current code.

</details>

## The owner-reply repair loop

The project uses LangGraph, a library for writing steps as a graph, in one file: [`server/agents/owner_reply_graph.py`](server/agents/owner_reply_graph.py). It is the only file outside a tests folder that imports `langgraph` or `langsmith`, and no such file imports a `langchain` package. The graph orders the steps for one email: draft, check, and ask again for the answers the check left out.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/11-owner-reply-repair.dark.svg">
  <img src="docs/images/11-owner-reply-repair.light.svg" alt="The owner-reply graph: draft once, check in code, repair one answer at a time for at most three repairs, then end with a proposal a person finalizes" width="100%">
</picture>

The founder chose this agent as LangGraph's first use; [decision log 0078](docs/decision-logs/0078-temporal-langgraph-and-dspy-join-the-plan.md) gives the reasons.

<details>
<summary><b>How the loop works, and what it leaves out</b></summary>

- **Three nodes.** `draft` makes the first model call. `check` runs the code checks and names the next answer to ask again, or none. `repair` asks once for that answer. A run enters at most three repairs, so an email costs at most four calls.
- **No stored state.** The graph is compiled with no checkpointer, no store and no cache. Its state lives in memory for one email and is written nowhere.
- **No tracing.** The run is wrapped in `tracing_context(enabled=False)`, so nothing is sent to LangSmith.
- **Same client, same guard.** Every model call still goes through the project's own model class and the spend guard.
- **Same ending.** The result is a proposal of `finalize_owner_reply` that a person finalizes.


| Layer | Tool | What it does here |
|---|---|---|
| When work runs | Temporal | Starts a pass on a schedule; follows a violation over days |
| The steps inside one email | LangGraph | Draft, check, repair, in memory |
| The record and the rules | Postgres and `execute()` | Store every fact; check every write |

</details>

## Laptop and hosted demo

The project runs in two places. On a laptop, Docker Compose runs the whole stack, and it is the only place where agents run. The hosted demo is a smaller copy that shows the product with made-up data: it holds no model API key and runs no worker, so nothing there calls a model or starts work by itself.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/12-laptop-vs-hosted.dark.svg">
  <img src="docs/images/12-laptop-vs-hosted.light.svg" alt="The laptop runs the database, server, screens, Temporal and the worker; the hosted demo runs only the database and one image that serves both the API and the screens, with no model key and no worker" width="100%">
</picture>

<details>
<summary><b>What each place runs</b></summary>

**Laptop.** [`docker-compose.yml`](docker-compose.yml) defines seven services. Three start with `make up`; the rest sit behind Compose profiles and start only when a command names them.

| Service | Profile | What it is |
|---|---|---|
| `db` | always | Postgres 18 |
| `server` | always | The Django server under gunicorn, with reload |
| `web` | always | The Vite dev server for the screens |
| `tools` | `tools` | The server image plus the `tune` dependency group; runs migrations, tests and the tuning harness, and is the only application service given the database owner's password |
| `temporal` | `work` | Temporal's development server |
| `worker` | `work` | `manage.py work`, the process that runs the agents |
| `e2e` | `e2e` | Playwright, for the browser tests |

**Hosted demo** ([`docs/hosting/railway.md`](docs/hosting/railway.md)). Two images make three services: `db` from [`db/Dockerfile`](db/Dockerfile), and `app` and a `release` job from the top-level [`Dockerfile`](Dockerfile), whose server also hands out the built screens. The release job migrates and loads the demo, and the app waits for it.

</details>

<details>
<summary><b>What a hosted copy refuses</b></summary>

The production image sets `HA_HTTPS=1`. Under it, [`server/homeagent/settings.py`](server/homeagent/settings.py) stops at start-up with `ImproperlyConfigured` if it finds any of these:

- any of the four secrets the server reads, if it begins `dev-only-` as the values in `.env.example` do;
- `ANTHROPIC_API_KEY`, the model key, or `BRAINTRUST_API_KEY`, the tracing key;
- `HA_TESTING=1`, the switch that is for tests alone;
- `HA_PHOTOGRAPH_UPLOADS=1`, the switch that lets staff add an inspection photograph;
- `HA_DOCUMENT_ENTRY=1`, the switch that lets staff add a document;
- `HA_ASSISTANT_STAND_IN=0`, `HA_ARCHITECTURAL_STAND_IN=0` or `HA_ONBOARDING_STAND_IN=0`, which leave an owner's question or request, or an association's documents, for a model to read.

[`manage.py work`](server/agents/management/commands/work.py) also exits there, with "a hosted copy runs no work by itself", and the production image leaves out the `graph` (LangGraph) and `tune` dependency groups.

</details>

## Getting started

You need Docker with Compose, `make`, `git` and a POSIX shell. Every Python and Node command runs inside a container, so the host needs neither. Nothing calls a model until you put a key in `.env` and ask for it by name.

```sh
cp .env.example .env
make up
make world SEED=1 SCALE=full
make load-world SEED=1 SCALE=full
```

`make up` starts an empty database. The last two commands write the synthetic management company to `var/world/` and load it. Then open the screens and sign in as `admin@example.com` with the `HA_STAFF_PASSWORD` from `.env`.

Run `make load-world` again and it finishes a load that crashed, or changes nothing. But `make world` deletes the loader's `id-map.json`, so on a database that already holds the world the load then stops with "a staff email of this world is already in use". Start again with `make reset` and `make up` first.

| What | Address (ports from `.env`) |
|---|---|
| Screens | http://localhost:5173 |
| API: its endpoints are under `/api/`, such as `/api/me`; the bare address and `/api/` itself answer 404 | http://localhost:8000 |
| Postgres | 127.0.0.1:5432 |
| Temporal's UI, while `make work` runs; it asks for no sign-in | http://localhost:8233 |

Every port is published on 127.0.0.1 only. A second worktree changes `COMPOSE_PROJECT_NAME` and the ports in its own `.env`.

<details>
<summary><b>The commands, and which ones spend money</b></summary>

| Command | What it does | Model calls and cost |
|---|---|---|
| `make up` | Builds the images, starts `db`, migrates as the owner role, starts `server` and `web` | None |
| `make down` | Stops the containers and keeps the volumes | None |
| `make reset` | Stops the containers and discards the database, `node_modules` and Temporal volumes | None |
| `make test` | Ruff, mypy and pytest for the server; Biome, `tsc` and Vitest for the screens. It uses a test database of its own and leaves the development database alone | None |
| `make check` | The merge gate: regenerates the API types, runs `make test`, the `scripts/check_*.sh` gates and the browser tests. **It wipes the development database**: its first script begins with `make reset` | None. `.env.example` says "`make check` never calls a model" |
| `make work` | Starts Temporal and the worker with the stand-in, a fake model that calls nothing. A pass runs every 15 seconds and skips the Owner reply agent. The worker's log shows the first pass; Temporal's UI shows them all. On a world loaded only by `make load-world`, every agent finds nothing to do | None |
| `make work WORK_ARGS="--max-usd-a-day 5"` | The same, with each agent's own model | **Spends money**, up to that many dollars a day. Needs `ANTHROPIC_API_KEY` in `.env` |
| `make work-stop` | Stops the worker, then Temporal | None |
| `make types` | Exports the OpenAPI schema and regenerates the screens' types | None |
| `make check-years` | Proves every association closes 24 months. Wipes the development database | None |
| `make check-prod` | Builds and proves the production image in a Compose project of its own | None |
| `make eval-*-agent`, `make eval-owner-reply-repair`, `make tune-inspection-agent`, `make tune-check-inspection-agent` | Run an agent's eval or a tuning run | **Spend money**, capped by `MAX_USD`. Free only with `MODEL=stand-in`, where a target supports it |

Measured on one laptop on 2026-12-21, with the images already built: `make up`, `make world` and `make load-world` took 8, 6 and 42 seconds; `make test` 23 minutes, `make check` 39 and `make check-prod` 4. Expect yours to differ, but `make test` and `make check` take tens of minutes.

Set the key in one checkout only, after a spend limit is set on the key's workspace at the provider, as `.env.example` says.

</details>

## Testing and evals

Tests come in layers, and `make check` runs all but the last two. None of the layers in `make check` calls a model. The agents' quality is measured apart, by evals that do call the model and are run by hand.

<details>
<summary><b>The layers, with counts</b></summary>

| Layer | Tool | Size (counted 2026-12-22) |
|---|---|---|
| Server lint and types | ruff, mypy | whole of `server/` |
| Server tests | pytest, in `JOBS` workers side by side (4 by default, 1 to 8), each on its own copy of the test database | 477 `test_*.py` files in 20 `tests/` folders, holding 3,855 `def test_` functions |
| Screens lint and types | Biome, `tsc --noEmit` | whole of `web/` |
| Screens tests | Vitest | 142 `*.test.ts(x)` files under `web/src` |
| Browser tests | Playwright, 13 configs: one main (`web/e2e`) and twelve that each run one folder alone | 42 `*.spec.ts` files, 30 of them in `web/e2e` |
| End-to-end gates | `scripts/check_*.sh`: each proves one part of the product on the running stack | 23 scripts; `make check` runs 21 |
| Production image | `scripts/check_prod.sh`, by `make check-prod` | 1 script, outside `make check` |
| All 24 months | `scripts/check_all_months.sh`, by `make check-years` | 1 script, outside `make check` |

The side-by-side run is described in [`docs/specs/g1-server-tests-side-by-side.md`](docs/specs/g1-server-tests-side-by-side.md).

</details>

<details>
<summary><b>Evals and the tuning harness</b></summary>

An eval runs an agent on a golden file, made-up cases with the right answer for each, and grades the replies. The six agents that call a model each have one, and the owner-reply repair loop has its own: seven `eval_*` commands in [`server/agents/management/commands/`](server/agents/management/commands/), each under a `--max-usd` cap. Each eval's bar, write-up and `*-runs.jsonl` record are in [`docs/evals/`](docs/evals/).

The tuning harness in [`server/tuning/`](server/tuning/) uses DSPy's GEPA optimizer to search for a better fixed prompt for the Inspection agent. It runs only in the `tools` image, writes a candidate to `var/tune/` for a person to read, and changes nothing the product runs.

</details>

## Where to read next

- [`docs/plans/2026-11-23-agent-first-hoa-platform.md`](docs/plans/2026-11-23-agent-first-hoa-platform.md): the approved plan for the whole product.
- [`docs/specs/`](docs/specs/): 61 specs, one for nearly every piece (one, `s1`, was replaced before it was built).
- [`docs/decision-logs/`](docs/decision-logs/): 89 numbered entries, each a choice and its reasons.
- [`CLAUDE.md`](CLAUDE.md): the working rules, written for coding agents; long, so search it.

Four files to start with:

| File | Why |
|---|---|
| [`server/actions/execute.py`](server/actions/execute.py) | `execute()`, the one path every write takes |
| [`server/agents/invoice.py`](server/agents/invoice.py) | The first agent, and the pattern the others follow: build a request, call the model, check the answer, propose |
| [`server/agents/model.py`](server/agents/model.py) | The one place a model is called, and the stand-in that replaces it |
| [`server/agents/spend.py`](server/agents/spend.py) | The spend ledger that reserves money before each call |

## Known limitations

A code review on 2026-12-21 left these open. Each was checked against the code on that day.

- A bank statement's opening and closing balances cannot be negative, so an overdrawn month cannot be imported and month close stops there.
- Staff requests and agents share one idempotency-key space per company, so a staff call can take a key an agent needs.
- The invoice agent does not screen the model's text for characters the database cannot store, as the inspection, lender questionnaire and owner reply agents do.
- A rejected command's payload is stored as sent, with no size limit, in the audit log, and the audit table has no index beyond its primary key and its company.
- The staff app's sign-out does not check the server's answer before it shows the sign-in page.
- Sign-in lockout counts failures by email alone.
- There is no command to record an owner payment that the bank returned.
- The hosted copy sets no HSTS header.

The review found no way for one company to read another's data.

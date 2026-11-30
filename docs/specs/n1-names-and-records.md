# Names, the log as a file, and each agent's record

A staff member gets a name, and every screen that shows a staff member's email address today shows the name where one is set. The Audit log can be read by actor and by day, says that an entry is never changed or deleted, and can be taken away as a file. Above the runs, the Agents page shows for each of the four agents what became of its proposals in this company. The piece adds two columns of one table, one command, one migration, three readings and one page, widens the Audit log's reading, gives a thing one value more, and changes the shape of three answers. It calls no model and adds no dependency.

Shared conventions: `docs/specs/m0-foundations.md` with `m0-1-skeleton-signin-tenancy.md` (a staff member) and `m0-2-actions-audit.md` (a command, an audit entry), `docs/specs/d1-look-of-the-screens.md`, `docs/specs/u3-one-set-of-words.md`, `docs/specs/m2-2-work-in-view.md` and `docs/specs/c1-agents-in-view-and-small-repairs.md` (the Agents page), `docs/specs/m3-2-board-packet.md` (a packet's maker), `docs/specs/u5-rows-that-name-the-thing.md` (an entry's thing, the log's commands, the shell's counts), `docs/specs/b1-the-boards-monthly-list.md` (a file), and `docs/specs/v2-vendor-records.md` for the pattern of made-up records beside the world. Branch: `n1-names-and-records`, cut from the commit of `main` that holds this spec and the merge of `i2`. The design rules, the portal rules, the packet rules, the questionnaire rules, the report rules, the close rules, the monthly list rules, the hosting rules, the look rules, the work rules and the clean-room rule of `CLAUDE.md` bind this piece.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own and no API key. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

## For the builder, before anything else

**Which commit the lines are of.** Every `file:line` and every number of this spec is of `main` at `fe54147`, which holds `u4`, what waits comes first; `v2`, the vendors' records; `u5`, rows that name the thing; `b1`, the board's monthly list; and the spec of `i2`. Its code is that of `6b99d30`, where each line was read on 2026-11-29: the commit after it added `i2`'s spec and no line of code.

**What is built before this piece.** `i2`, a next step in the inbox, is built alone, before this piece, and this piece's branch is cut from a `main` that holds it. Its spec, `docs/specs/i2-a-next-step-in-the-inbox.md`, is final and was read as what `main` will then hold: its two tables, its three commands, its two states of an email, what it adds to the tests' fixture and its browser run stand. It was not built when this spec was written. So every line of a file `i2` changes is found by what it holds, and its line here is a help. Those files, of the ones this piece changes: `server/agents/api.py`, `server/audit/things.py`, `server/work/tests/test_things.py`, `web/src/pages/AgentRuns.tsx` and its test, `web/src/states.ts`, `web/src/commands.ts`, `web/src/api/commands.typecheck.ts` and the tests of the three, `web/src/words.test.tsx`, `web/src/pages/AuditLog.test.tsx`, `web/src/styles.css` and its test, `web/e2e/zz-look.spec.ts`, the `Makefile`, `scripts/check_prod.sh`, `docs/hosting/railway.md` and the two generated files; and one file `i2` adds, `web/e2e-inbox/inbox-by-hand.spec.ts`. What this spec says of `i2`'s tables, states and steps rests on its spec, and each such place says so.

**What is built beside this piece.** `w1`, when it is due, is built from the same `main`, and may be merged before this piece or after it. "Where this piece meets the others" says what each leaves alone and what the second to merge joins, file by file.

**The counts this spec starts from**, each read on that commit, and what the two pieces move.

| Count | On `main` at `fe54147` | With `i2` | With `w1` | With this piece |
|---|---|---|---|---|
| Registered commands, and names in the table of phrases | 47 and 51 | 50 and 54 | one more of each | one more of each |
| Steps of the demo | 61 | 61 | the 62nd | the 63rd and the 64th |
| Links of **Main**, and routes drawn in the shell | 8 and 23 | 8 and 23 | 8 and 23 | 9 and 24 |
| Files named `zz-….spec.ts` under `web/e2e/` | 14 | 14 | as its spec says | one more |
| Photographs `zz-look.spec.ts` writes | 65, `01` to `27` and `30` to `67` | 69, through `71` | `72` to `79` | `80` to `85` |
| Latest migration of the accounts' app | `0002_staff_emails_taken` | the same | the same | `0003_staff_name` |
| Decision logs | through `0064` | `0065` | `0066` | `0067` |

**Where the code differs from this spec, the code wins**, and the builder reports the difference in the progress file. A count another piece moved is brought to what `main` then holds, plus what this piece adds.

## Context

This is the first half of piece 9 of the nine the founder chose on 2026-11-28 (`docs/decision-logs/0058`), "A record of who checked and what was sent: a preparer and a reviewer, delivery, an export of the log, each agent's own record", with the names that piece 1 left for later: "Staff stay shown by their email address: the product holds no name for them, and a name is a piece of its own" (the same log, on `u3`). The second half, a preparer and a reviewer of a reconciliation, how a packet and an answer sheet went out, and ratification, is the next spec.

What a person meets today. The foot of the side navigation reads `admin@example.com`. A packet's cover reads "Prepared on 2025-03-05 by manager1@example.com". The Audit log has two filters, by outcome and by action: it cannot be asked what one person did, or what happened on one day, and nothing of it can be handed to an auditor. The Agents page is a list of runs: it does not say how often a person approved an agent's proposal as it stood.

What the sources say, as the research gives it (`Homeagent staff screens improvements`, the paragraphs on pieces 1 and 9 and the rows **Audit log** and **The frame of every page**; `ai_review_queues.md`; `screen_walkthrough.md`):

- People should appear by name where an email address now stands. The report says of this that "the server may have to send names". It has to: the product stores none.
- Public guidance on audit logs asks that a log can be filtered by person, action and date and exported without changing its content, and sets one rule above the rest: data in an audit log should never change. The report rates the log's contents firm. Its sources are a public checklist for such logs and the audit controls of NIST SP 800-53, which is a security standard and not an accounting one.
- A review of research on over-reliance recommends measuring reliance from use: how many recommendations were accepted with no edit, how many were edited and how many were turned down. The same review warns that a high score shown without its conditions raises reliance. So the cards hold counts of what people decided, and no rate, no percentage, no score and no result of an eval.

Who it is for: every staff member, who is named; the admin or the auditor who reads the log and takes it away; and the owner of the firm, who asks what the agents' proposals have come to.

What was decided. The founder's brief set the first six rows. The founder decided the others on 2026-11-29.

| Decision | Choice |
|---|---|
| A name | One text on a staff member, or none, stored in one form. Set by a command of its own, `set_staff_name`, which an admin may call for anyone of the company and each person for themself, and audited. A person with no name is shown by their email address, as today |
| One rule | One function on the server gives a person's label, the name where one is set and the email where none is, beside the rule for the label of an audit entry's actor. Every reading that sends a staff member to a page sends that label, and no page works one out |
| No command gains a field | The staff are still made as they are made. The world's staff get their names in steps of the demo after those that then exist, from a made-up file beside the world, by a command that run again executes nothing |
| The Audit log | Filters by actor and by two days of UTC; one line that an entry is never changed or deleted, under the filters; a file of every entry the filters select, made the way `b1` makes its files. No payload in a file. Taking a file writes nothing |
| Each agent's record | A card for each of the four agents, counted from stored rows alone, by one rule beside `RUN_KINDS`. A count the record cannot establish is not shown. No rate, percentage or score |
| No model, no dependency | None is called and none is added |
| The log never rests on a name | In the Audit log and in its file an entry of a staff member shows the label and the email address: on the page the address stands on a quiet second line under the label, and in the file in a column of its own. The system and an agent have none. Everywhere else the label stands alone |
| Where the command lives | In the accounts app, `server/accounts/commands/`, with a new `server/accounts/apps.py`. `server/actions/` and its tests are not changed, but for one file's name added to one test |
| Where a person sets a name | A new page, **Staff**, at `/staff`, with a ninth link in the side navigation. It lists the people who sign in, with their email addresses and roles: the product has no page for logins, and this is the place the brief calls "where an admin manages logins" |
| Who may name themself | Every role, `read_only` among them |
| A name in one form, and what it cannot be | A name is stored after it is brought to one form: Unicode's compatibility form (NFKC), no white space at its ends, each run of white space inside it one space. It holds no `@` and no character that is not drawn. Beside it the row holds the same name folded for comparing, in a column of its own, unique among the company's staff. The folded name is none of the words the pages say of an actor, not the name of an agent of the company, and none of the four runners' own names for their agents. The command refuses each with a code of its own, and the migration holds what a constraint can hold. So the rules stop a name that reads as another actor by case, by width, by white space, by a character that is not drawn, by the pages' own words and by the runners' names. A look-alike letter of another script is not stopped. In the Audit log and its file the address stands with the label, so the log does not rest on a name; where the label stands alone, a look-alike can still be read as another person, which is a known limit |
| An entry of the command | It names the person by the email address and shows the name that call set, from its payload, so that the log shows every name a person has had |
| A press that sets a name | It is its own call. Its key holds the person, the name sent and the name the page held as current, so that a name sent again after another change is carried out and not replayed. Where the server's answer is a replay all the same, the page says so |
| An agent | Never carries the command out, whatever level is set (`agent_may_execute` is false), as `i2` holds its three commands |
| The shape of an answer | A packet's `made_by` and an answer sheet's `finalized_by` hold `label` in the place of `email`. The bills' and the reconciliation's `by` are left as they are: no page shows them, and a packet saves that shape |
| A packet | Its maker's label is read when the packet is opened. What its content saved of a reconciliation is shown as saved, the reconciler's email address among it |
| The world's names | Nine made-up names for the ten staff of the full world. The read-only member is left with none, so that the demo shows a person with no name |
| Where the names are loaded | Before the browser files of `web/e2e/`, so that every browser file reads names, and those that write out an email address as a label are edited |
| The file's words | The button reads "Download CSV", as `b1`'s does. The filter reads **Actor**, as the column is named |
| The file's limit | At most 10,000 entries, held by the page. Past that the page says so and hands nothing over |
| The report agent's changed drafts | "Carried out after a change" is not shown for the board report agent: a changed report is a rejected proposal in the record, and the card says so |
| The lender questionnaire agent's changed drafts | Shown, by comparing what was drafted with what was finalized for the same questionnaire |
| The cards' words | Five labels, the same on every card |
| A thing in a file | The file holds an entry's thing as data, a column for each of its values: `b1`'s rule for a file asks for an amount in cents and a day as stored, so the page's own sentence for a thing is not written into a cell |
| The invoice agent's card, with `i2` | Two rows more, for the emails the agent stopped on: how many a person then recorded by hand, and how many a person then set aside. They rest on `i2`'s table `email_handling` |
| The names | The branch `n1-names-and-records`, the prefix `N1-`, the files `staff-names.jsonl` and `staff-names-report.json`, the migration `accounts/0003_staff_name`. The photographs are `80` to `85`, and the build's log of choices is `docs/decision-logs/0067-n1-choices.md` |

## Current State

Read on `main` at `fe54147`. Where the code differs, the code wins and the builder reports the difference.

- **A staff member.** `StaffUser` (`server/accounts/models.py:22-52`, table `staff_user`) of the app `accounts`: `id`, `created_at`, `company`, `email` (lower case, unique across all companies, `:32-33`, `:45-48`), `password`, `role` (one of four, `STAFF_ROLES`, `:8`, `:49-51`), `is_active` (`:36`), and `last_login` from the base class (`server/accounts/migrations/0001_initial.py:54-59`). It holds no name. A person signs in by the email (`USERNAME_FIELD`, `:40`). The table has the company's policy, not forced, the only table so (`server/tenancy/rls.py:9-11`; `0001_initial.py:111`), so that the owner's function `staff_lookup` can find a person by email before the company is known (`:13-19`). It has the key `(company_id, id)` (`:112`). The app's latest migration is `0002_staff_emails_taken`.
- **How one is created.** By no command of the action layer. `server/accounts/bootstrap.py` is "the only code that creates companies and staff users" (`:1`): `create_company` (`:34-51`) and `create_staff(company_id, email, role, password)` (`:54-62`). Each writes its own audit entry as the system, with the names `bootstrap_company` and `create_staff` and the payloads `{name, admin_email}` and `{email, role}` (`:50`, `:61`, `:65-79`). They are called by two management commands (`management/commands/bootstrap_company.py:24-36`, `create_staff.py:25-34`), by the tests' fixtures (`server/conftest.py:174-177`, `:246`) and by the world's loader. No command changes a staff member: `docs/specs/m0-foundations.md:133` left "commands that change a staff user's role or active flag" out, and tests change both through the ORM. The fixture's admin is made by `create_company` (`server/conftest.py:246`), so the log holds an entry of `bootstrap_company` for that login and none of `create_staff`. With `i2`, by its spec (part 6), each of the fixture's companies also holds a second email, which its admin set aside, and the fixture runs 52 commands where it runs 49; `w1` adds one more.
- **How they are listed.** By no reading. `server/accounts/api.py` holds the CSRF cookie, sign-in, sign-out and `GET /api/me` (`:49-90`). `StaffUserOut` is `id`, `email`, `role` and `company` (`:29-33`, `:40-46`). No page lists the staff, and no page manages a login.
- **The world's staff.** `world.json` holds for each staff member `key`, `email` and `role` and nothing else (`server/world/generator.py:635-637`), from the scale's own list: ten at full scale, an admin, six managers, two accountants and one read-only member, and two at small scale, the admin and the first manager (`server/world/params.py:30-31`, `:45-57`, `:66-70`). The loader makes the company and its staff in one transaction with the two bootstrap functions (`server/world/loader.py:288-293`, `:341-358`) and keeps each one's id by key in `id-map.json` (`:296-299`, `:306`). So the world's files hold no names.
- **The rule for an actor's label** is `actor_labels` of `server/audit/api.py:159-184`: for anything that holds an id and an actor (`HasActor`, `:145-156`), a staff member's email, an agent's name, `system` for the system actor, and the actor's type for one whose row is gone. It reads the staff with one statement and the agents with one (`:173-178`). Four readings call it: the Audit log (`:201`), an account's entries (`server/ledger/api.py:1311`), the general ledger (`:1749`) and the trail of a run (`server/agents/api.py:1494`). `server/work/tests/test_one_rule.py:371-377` puts a function in its place and holds the Audit log to it. `server/ledger/api.py` and `server/agents/api.py` take `actor_labels` by its name when they are loaded (`:28`, `:51`), so that test reaches the Audit log alone.
- **Every reading that sends a staff member's email.**
  1. `POST /api/auth/login` and `GET /api/me`: `StaffUserOut.email` (`server/accounts/api.py:29-33`, `:40-46`, `:77`, `:90`).
  2. `GET /api/audit`: `actor_label` (`server/audit/api.py:122`, `:201`, `:218`); and, since `u5`, the `name` of the thing of an entry of `assign_staff`, the staff member's email, read by `_read_staff` (`server/audit/things.py:322-326`, `:703-705`; `ThingOut`, `:111-114`). The thing of an entry of `create_staff` holds the email of its payload (`:708-709`). Each entry is also sent with its whole `payload`, as stored (`server/audit/api.py:124`, `:220`): the payload of `bootstrap_company` holds `admin_email` and that of `create_staff` holds `email` (`server/accounts/bootstrap.py:50`, `:61`). No page shows a payload.
  3. `GET /api/work/queue`: a proposal's `thing`, by the same rule, for a proposal of `assign_staff` (work rule 4). No runner of the product proposes one.
  4. `GET /api/associations/{id}/accounts/{code}/entries`: `posted_by`, the actor's label (`server/ledger/api.py:1194-1196`, `:1311`, `:1324`).
  5. `GET /api/associations/{id}/general-ledger`, since `b1`: each line's `posted_by`, the same label (`:1749`, `:1766`).
  6. `GET /api/agent-runs/{run_id}`: the trail's `actor_label` (`server/agents/api.py:1020`, `:1485-1503`); the result of a step that proposes, `[email, day]` (`_decision`, `:1253-1264`); and the result of `finalize_answers`, the email or the actor's type, and the day (`_finalized_by`, `:1351-1362`).
  7. `GET /api/agent-runs`, since `u5`: each run's `detail`, the last of its steps that holds a result, so the same two results (`:977-980`, `:1232-1239`). The staff of a page are read with one statement (`:1187-1201`), and `_staff_email` gives one by id (`:1245-1250`).
  8. `GET /api/lender-questionnaires/{id}`: `answer_sheet.finalized_by`, `{type, id, email}` (`FinalizedByOut`, `:507-511`, `:821-836`).
  9. `GET /api/associations/{id}/board-packets`: each item's `made_by`, `{type, id, email}` (`server/packets/api.py:68-70`, `:210-226`, `:272-282`).
  10. `GET /api/board-packets/{id}`: `made_by`, read when the packet is opened (`:203`, `:352`, `:373`); and, inside the saved `content`, each bank account's `reconciliation.by` with the email the reconciler had when the packet was made (`server/packets/content.py:131-134`, `:162`).
  11. `GET /api/associations/{id}/bills`: `approval.by` and `payment.by`, `{type, id, email}` (`BillActorOut`, `server/ledger/api.py:452-457`, `:512-514`, `:521-524`, `:563-567`, `:576`).
  12. `GET /api/associations/{id}/bank-accounts/{id}/reconciliation`: `reconciliation.by`, the same shape (`:837-842`, `:926-932`, `:1015-1029`).
  13. With `i2`, by its spec: the reading of one email sends `handling.by`, "the email address of the staff member of the handling"; a run of a finished email ends with the step `record_by_hand` or `set_email_aside`, whose result is `[who, day]`; and that step is the run's `detail` in the list.
- **One type, three uses.** `BillActorOut` types a bill's approver and payer, a reconciliation's `by` (`ReconciliationStateOut`, `server/ledger/api.py:837-842`), a packet's `made_by` (`server/packets/api.py:30`, `:70`, `:203`) and, through `PacketBankAccountOut.reconciliation` (`:116`), what a packet's saved content holds. A packet is answered through that type: a key the type has and the content lacks fails the answer, and a key the content has and the type lacks is dropped (`:7-10`; `server/packets/tests/test_api.py:143-193`). So a name added to `BillActorOut` would change what every saved packet answers.
- **Every page that shows a staff member**, one by one, as the code stands. `u3` listed nine of them and left each as it was (`docs/specs/u3-one-set-of-words.md:260`); `u5` and `b1` added four.
  1. The side navigation, `span.who`: the signed-in person's email (`web/src/shell/Shell.tsx:155-161`, `:275`; `web/src/App.tsx:66`).
  2. The Audit log, the column **Actor** (`web/src/pages/AuditLog.tsx:173`, `:187`).
  3. The Audit log, the column **What**, for an entry of `assign_staff`: the thing's name, the staff member's email (`:50-65`, `:199-201`; `web/src/things.tsx:44-49`).
  4. Work, a proposal's link, which holds the words of its thing (`web/src/pages/Work.tsx:111`): the same, for a proposal of `assign_staff`.
  5. A run's trail, the column **Who** (`web/src/pages/AgentRuns.tsx:346`, `:358`).
  6. A run's step that proposes: "Approved by", the email, "on" and the day, or "Rejected by" (`:156-169`).
  7. A run's step `finalize_answers`: "Finalized by" (`:187-195`). The page reads the value `system` as "the system" and `agent` as "an agent" (`:192-193`).
  8. The list of the runs, the column **Detail**, which words the same two steps (`:419`, `:441`).
  9. An answer sheet: "Finalized", the day, "by" and the email (`web/src/pages/Questionnaires.tsx:986-992`).
  10. The Board packets page, the column **By** (`web/src/pages/BoardPackets.tsx:169`, `:202`).
  11. A packet's cover: "Prepared on", the day, "by" and the email (`web/src/pages/BoardPacket.tsx:70-72`).
  12. A packet's bank accounts: "Reconciled on", the day, "by" and the email the content saved (`:214-217`). `u3`'s list does not name this line.
  13. A trial balance's entries, the column **Posted by** (`web/src/pages/TrialBalance.tsx:149`, `:159`).
  14. The general ledger, the column **Posted by** (`web/src/pages/ledgerSheets.tsx:265`, `:300`), and its file's column of that name (`web/src/pages/reportCsv.ts:365`, `:413`).
  15. With `i2`, by its spec: an opened email that a person finished, "Recorded by hand by" or "Set aside by" and the person's email; and the new last step of its run, on the run's page and under **Detail**.
- **Where an email is typed, and two pages that are sent one and show none.** A person signs in with the field **Email** (`web/src/pages/SignIn.tsx:50-58`). The Bills page reads the approver's id alone, to know whether the signed-in person approved a bill (`web/src/pages/Bills.tsx:247-248`). The Bank page shows the day a month was reconciled and no person (`web/src/pages/Bank.tsx:144-145`).
- **One function words a maker.** `makerText` of `web/src/pages/packetText.ts:57-70` gives a staff member's email, "A staff member" where there is none, "An agent" and "The system". Its type is `BillActorOut` (`:11`). It words a packet's maker and the reconciler of the saved content alike.
- **The words a page or the log says of an actor that is no named person.** `system`, and `staff` or `agent` for an actor whose row is gone (`server/audit/api.py:159-184`); "the system" and "an agent" (`web/src/pages/AgentRuns.tsx:192-193`, `web/src/pages/Questionnaires.tsx:988-991`); "The system", "An agent" and "A staff member" (`web/src/pages/packetText.ts:62-69`). And an agent is shown by its name: each runner makes its agent, when it first runs in a company, with `create_agent` under its own name (`server/agents/invoice.py:306-320`), and that command looks at the company's agents and at nothing else (`server/actions/commands/create_agent.py:28-31`; `agent_company_name_uniq`, `server/actions/models.py:31-34`).
- **What a payload does to a text.** Every payload strips the white space at a text's two ends and nothing else (`CommandPayload`, `server/actions/registry.py:193-197`). The app role may update a row of `staff_user` (`db/privileges.sql:4-5`), so what the command refuses and the database does not is open to a row written around the command.
- **A key, and a replay.** `keyFor(scope, payload)` of `web/src/idempotency.ts:70-79` gives the key of the last submission in a scope where the payload is the same, and a new key for any other; what it remembers lives as long as the page is open (`:18-21`). A call under a stored key is answered with the stored result before anything else is looked at (`server/actions/execute.py:117-120`, `:264-286`). The answer holds the outcome, the result and the `audit_id` of the first call, and nothing that says it is a replay (`server/actions/api.py:63-76`).
- **The session.** The app holds the signed-in person under `SESSION_KEY` of `web/src/session.ts`, filled when the app starts and at sign-in (`:4`, `:25-32`; `web/src/App.tsx:45-48`). A page reads it there and asks nothing.
- **An audit entry** (`server/audit/models.py:25-43`): the time, the company, the association or none, the actor's type and id, the command's name, the payload, the outcome, the proposal, the idempotency key, a request id, and an error's code and detail. It is written in one place (`server/actions/execute.py:373-393`), and for an approved proposal a second one for the stored command (`server/actions/commands/approve_proposal.py:118-130`). The table is append-only for every role: the app role holds no `UPDATE`, `DELETE` or `TRUNCATE`, and triggers refuse all three (`server/audit/migrations/0001_initial.py:12-20`). It has its key and the company's index and no other (`:35-98`).
- **The Audit log's reading** is `GET /api/audit` (`server/audit/api.py:187-229`). Its filters are `association_id`, `command_name` and `outcome` (`AuditListParams`, `:107-112`). Its order is newest first, by `occurred_at` and then `id` (`page_newest_first`, `:68-93`). Its cursor is the time, with all six digits of microseconds, and the id of the page's last row (`:44-65`). A page holds 1 to 200 entries, 50 unless asked (`:112`). An item holds fourteen names, the whole `payload` and the entry's `thing` among them (`AuditEntryOut`, `:115-131`). A thing is a kind and a few values, each null where it has none: `command_name`, `name`, `home`, `invoice_number`, `amount_cents`, `day`, `period`, `version` and a `target` (`server/audit/things.py:103-127`). A page is read with the entries, the staff, the agents, the associations' names, the stored results, and at most one statement for each table the things name (`:197-207`, `:232-250`; work rules 6 and 10).
- **The log's commands** are `GET /api/audit/commands` (`:266-273`): the distinct `command_name` of the company's entries, one statement and one pass over them.
- **What names a command's thing.** `RULES` of `server/audit/things.py:748-798` holds a rule for 49 names, `DECISIONS` the two decisions and `NO_THING` `test_spend` alone (`:742`, `:802`); `server/work/tests/test_things.py:152-178` holds the three to the registry and to the four names written outside the action layer, and `:1439-1440` holds one entry of every command with a rule to what the table states. A rule reads no row for itself: it is asked twice, and `_Rows` reads each table once (`:382-407`). `server/audit/api.py` imports `things.py` at its head (`:27`).
- **The Audit log's page** (`web/src/pages/AuditLog.tsx`) keeps its two filters, **Outcome** and **Action**, in the page's state and not in the address (`:69-70`, `:114-143`). It asks the log's commands once, when it is drawn, for the choices of **Action** (`:76-86`), and the list 50 at a time (`:26`, `:88-109`), with the parameters in the order `limit`, `outcome`, `command_name`, `cursor`. It draws six columns, Time, Actor, Action, What, Outcome and Association (`:172-177`), "Company" for an entry of no association (`:207`) and **Load more** (`:213-222`). A time is written by `Time` of `web/src/times.tsx`, with its seconds (`:185`), and `utcTitle` of that file gives the exact UTC value, "2026-12-01 17:03:11 UTC" (`web/src/times.tsx:75-78`).
- **A file**, since `b1`. `csvBytes(columns, rows)` of `web/src/csv.ts:113-127` writes every file. A cell is a text, an amount in cents, a day as stored or nothing (`:12-34`). A text that begins with `=`, `+`, `-`, `@`, a tab or a carriage return gets one apostrophe before it, and a field that holds a comma, a double quote or a line break is quoted (`:47-67`). `csvName` names a file by an association, one of seven reports and a month (`:37-44`, `:137-147`). `saveFile(name, bytes)` of `web/src/download.ts:18-35` hands a file over, and no other file of the screens names a `Blob` (`web/src/csv.test.ts:262-290`). A table's rows are made in `web/src/pages/reportCsv.ts`, each function giving a `CsvTable` (`:44`), and that file names none of the functions that write money or a day for a person (`csv.test.ts:275-300`). The button is `DownloadCsv` of `web/src/pages/DownloadCsv.tsx:16-50`: "Download CSV" in `div.table-tools`, with "Could not make the file." under it. Its press makes the file at once from the answer the page holds: `table` is a function that returns the rows, and it asks the server nothing. The row has one rule on a screen and one on paper, which does not display it, and the style sheet's test holds that no other rule names it (`web/src/styles.css:560`, `:3680`; `web/src/styles.test.ts:1884-1909`). The two reports' limit is the server's, `MAX_REPORT_LINES`, 10,000 (`server/ledger/api.py:1350`).
- **The Agents page** (`web/src/pages/AgentRuns.tsx`) is the list of runs at `/agents` and one run at `/agents/:runId` (`:465-477`). The list has five columns, Agent, Subject, Status, Detail and When (`:415-420`), and nothing above it. A run's page ends its steps with the line "Worked out from what the agent recorded." (`:339`).
- **Its two readings** are `GET /api/agent-runs` and `GET /api/agent-runs/{run_id}` (`server/agents/api.py:1081-1242`, `:1625-1658`). `RUN_KINDS` names three kinds of run, one for each agent that calls a model: `invoice_coding`, `questionnaire_draft` and `board_report_draft` (`:904`). The close agent has no kind there: its work is shown on the close desk (`server/agents/close_api.py:432-461`). Each of the four runners finds or makes its agent by a name of its own: "Invoice agent", "Lender questionnaire agent", "Board report agent" and "Close agent" (`server/agents/invoice.py:60`, `questionnaire.py:90`, `report.py:75`, `close.py:77`).
- **What a proposal stores, and what a decision leaves.** A row of `proposal` holds the command's name, the payload, the association, the agent, a status, and who decided it and when (`server/actions/models.py:92-116`). `approve_proposal` validates the stored payload again, runs the stored command's handler with it as the approver, and only then marks the proposal `approved`; a refusal leaves it pending (`server/actions/commands/approve_proposal.py:91-138`). So an approved proposal was carried out as it was proposed, by a person. `reject_proposal` marks it `rejected` and runs nothing; its reason is "kept nowhere but the audit entry's payload" (`reject_proposal.py:27-28`, `:58-69`).
- **What each agent's rows hold, and what a person can do with its proposal.**
  - *The invoice agent.* One `invoice_coding` for an email, once: an outcome, `proposed` with its proposal of `record_vendor_invoice` or `needs_person` with a reason (`server/agents/models.py:100-146`). A person approves or rejects (`web/src/pages/InvoiceInbox.tsx:105-135`). Nothing lets a person change a coding. With `i2`, by its spec: a person records the bill of an email that is new or needs a person by hand, or sets it aside, and `email_handling` then holds one row for that email, with its `kind`, `recorded_by_hand` or `set_aside`, and the person. An email whose proposal was approved or rejected is offered neither, but for **Finish this email** where a bill a person recorded stands under the email's key and no handling names it, which writes a handling of the kind `recorded_by_hand` (`i2`'s spec, part 1 and part 8).
  - *The lender questionnaire agent.* One `questionnaire_draft` for a questionnaire, once: `proposed` with its proposal of `finalize_lender_questionnaire`, whose payload holds the drafted answers, or `needs_person` (`models.py:236-299`). A person presses "Finalize as drafted", which approves the proposal, or "Finalize with changes", which sends `finalize_lender_questionnaire` with the person's own answers and then rejects the proposal (`web/src/pages/Questionnaires.tsx:504-506`, `:598-628`, `:761`, `:770`, `:927-943`). The second button is also the one the page offers where nothing was changed but a document was recorded since the draft, or an answer was set aside (`:565-573`). An answer counts as changed on that page when its label, its sentence or its value is not the draft's (`:548-554`). The sheet a person finalized is one row for the questionnaire, with its answers (`models.py:302-334`), so a draft and what was finalized for the same questionnaire are both stored. A questionnaire can hold a sheet beside a proposal that still waits (`server/agents/tests/test_lender_api.py:187-195`). The page offers no rejection by itself: it rejects a draft only after it has finalized with changes (`web/src/pages/Questionnaires.tsx:927-948`), so a rejected draft with no sheet comes of a call that is not the page's.
  - *The board report agent.* One `board_report_draft` for a month, once: `drafted` with its proposal of `make_board_packet`, or `needs_person` (`models.py:363-430`). A manager makes the packet as drafted, which approves the proposal (`web/src/pages/BoardReports.tsx:283-302`); or changes the report, which sends `make_board_packet` with the changed note and then rejects the proposal with the reason "made with changes" (`:28`, `:304-347`); or rejects (`:349`). A packet names its month and no draft (`server/packets/models.py`), so a draft that was changed and one that was turned down are both a rejected proposal.
  - *The close agent.* One `close_preparation` for a month and a number: `prepared`, with its steps as a list of `{command, proposal_id}`, or `needs_person` with a reason (`models.py:445-505`). The steps name their proposals in that list and by no key of the database. An accountant or an admin approves the steps as they are, and a manager may reject (`web/src/pages/CloseDesk.tsx:165-190`; close rule 5). Nothing lets a person change a step.
- **What waits, by the product's own rule.** A proposal is a work item while its status is `pending`, whatever else is true of it (`server/work/items.py:6`, `:195-204`).
- **One table of states and one of phrases.** `web/src/states.ts` holds every state's words and colour, and "To decide" and "Needs a person" once each (`:27-28`). A word that is no state of one thing is a constant with no pill, as `UNPAID` and `NOT_FINISHED` are (`:42`, `:50`). `STATES` holds 59 states (`web/src/states.test.ts:209`), and that test's scan lists the words no page may write (`:379-381`). `web/src/commands.ts` holds two phrases for every command, in the order of the names (`:46-218`), `set_spend_cap` at `:192-195` and `set_up_ledger` at `:196`. `web/src/commands.test.ts` holds the table to 47 registered commands (`:276`) and 51 names (`:312`, `:340`), writes it out (`:244-245` for those two), holds two calls of `_audit` in each of the two files that write an entry outside the action layer (`:284-290`), and holds every one of the 102 phrases to be unlike every other (`:371-373`). `web/src/api/commands.typecheck.ts` calls each command once with a valid body and once with a wrong one, and `tsc --noEmit` alone reads it (`:1-14`): no test names that file, and a command with no pair of calls there fails nothing.
- **The shell** (`web/src/shell/Shell.tsx`) asks two things: an association's header, and once, when it is drawn, `GET /api/work/waiting`, for the counts beside three links (look rule 4). It holds the eight places of the side navigation, three of them with a count (`PLACES`, `:42-66`), and after them `span.who` and **Sign out** (`:275-278`). A count is the link's description and no part of its name. `web/src/shell/Shell.test.tsx` draws every route of `App.tsx` in the shell with exactly one link of **Main** marked (`:59-69`, `:83-135`, `:184-250`), holds `span.who` to the admin's email (`:213-214`, `:1109`), holds the list of routes to 23 (`:479`), and lays a row of eight links out by hand, the Audit log's link the last (`:567-643`, `:1266`). The positions it holds there come of each link's own start and end (`rowPositionFor`, `web/src/shell/Shell.tsx:119-133`), and not of the row's whole width. Two browser files hold the Audit log's link to be the row's last in the real row: `web/e2e/zz-small-window.spec.ts:229-232` holds the row to stand at its end on `/audit`, and `web/e2e/zz-work.spec.ts:338-340` brings that link into view as the last. `web/e2e/zz-look.spec.ts:467-479` photographs the row there as `27-links-end`.
- **The stubbed fetch** of the screens' tests fails a test for a request no route was named for, but for the shell's count, which it answers by itself and leaves out of `seen()` (`web/src/test/helpers.tsx:58-106`). The tests' admin is `ADMIN` (`:12-20`). The Audit log's test names the route of the log's commands in each of its sixteen stubs, and sets that request aside from the list's with a helper, `asked` (`web/src/pages/AuditLog.test.tsx:160-172`).
- **A packet's sample.** `web/src/pages/board-packet-v1.sample.json` is a whole answer of a packet of content version 1. Its `made_by` holds `email` (`:19-23`), outside `content`. One server test reads its top-level keys, its note and its `content` (`server/packets/tests/test_api.py:143-175`), and page tests draw it.
- **The pattern: made-up records beside the world.** `server/world/vendor_records_load.py` records each line of a file beside `world.json` as the system actor (`:191`), under the key `world:<seed>:<scale>:<command>:<key>` (`:146`), each command in a transaction of its own (`:201`). It refuses a file that is not what `world.json` gives (`:179`), stops at the first command that does not end `executed` (`:208`) and writes a report (`:225`). `scripts/check_vendor_records.sh` runs build, load, verify, load and verify, as `scripts/check_documents.sh:21-25` does.
- **`make check`** runs seven scripts, then the browser files of `web/e2e/` in the order of their names, then the close desk's script, its own browser file and its second script (`Makefile:42-57`). `scripts/check_vendor_records.sh` is the seventh, at `:53`, and the first run of the browser at `:54`. `web/src/closeDeskFiles.test.ts:72-80` holds the last four lines of that target. With `i2`, by its spec, one line follows them: the inbox's own browser file, alone, in which a manager sets one email aside and records the bill of another by hand.
- **The demo.** `DEMO_STEPS` holds 61 steps (`server/world/demo.py:198-243`), the last two the vendors' records (`:241-242`). `load_demo` reads a step's report only under `--expect-replay` (`server/world/management/commands/load_demo.py:118-126`). A call that replays under a stored key writes no audit entry (`server/actions/execute.py:117-120`, `:264-286`), which is why the second load of `scripts/check_prod.sh` adds 28 entries and the third none (`scripts/check_prod.sh:196-197`). Six tests count the steps and the commands a whole load executes: `server/world/tests/test_load_demo.py:56`, `test_demo_year_and_packet.py:69`, `test_vendor_records_demo.py:41`, `server/agents/tests/test_lender_demo.py:61`, `test_report_demo.py:51`, `test_close_demo.py:60`, and `test_runs_demo.py:37` the steps alone. `docs/hosting/railway.md:147` and `:207` quote the number, and its walk signs in as `admin@example.com` (`:172`) and has fourteen lines (`:171-184`).
- **Tests that write out an email this piece turns into a label, or a shape it changes.**
  - Server: `server/accounts/tests/test_signin.py:14-21` (the whole answer of `GET /api/me`); `server/packets/tests/test_api.py:130-134`, `:187`, `:244-250`, `:281-283`, `:300-321`, `:328-329`, `:340-344` (a packet's `made_by`); `server/agents/tests/test_lender_api.py:437-441`, `:522-526`, `:537-539` (a sheet's `finalized_by`); `server/agents/tests/test_runs_kinds.py:892-895` (a run's step against the sheet).
  - Server tests that hold an email as a label and pass as they are, since no fixture sets a name: `server/audit/tests/test_audit_api.py:162`, `server/agents/tests/test_runs_api.py:272`, `:283`, `:402`, `server/agents/tests/test_runs_kinds.py:845`, `server/ledger/tests/test_entries_api.py:757`, `server/actions/tests/test_real_commit_command.py:67`, `server/work/tests/test_things.py:869`. Three hold a saved `by` of a packet's content, which does not change: `server/packets/tests/test_commands.py:270-274`, `:974-978` and `test_world_packet.py:257-261`.
  - Screens: `web/src/shell/Shell.test.tsx:214`, `:1109`; `web/src/pages/BoardPacket.test.tsx:577-581`, `:612`, `:1138-1154`; `web/src/pages/BoardPackets.test.tsx:97-107`; `web/src/pages/Questionnaires.test.tsx:207-211`, `:1225-1229`, `:1782`; `web/src/words.test.tsx:546`, `:1336`, `:1348`; `web/src/pages/board-packet-v1.sample.json:22`.
  - Browser, in the world: `web/e2e/zz-navigation.spec.ts:101`; `zz-small-window.spec.ts:71`; `zz-work.spec.ts:250`, `:262-263`, `:456`, `:459`, `:473`, `:516`, `:522`; `zz-words.spec.ts:539`; `zz-rows.spec.ts:31`, `:288`; `board-packet.spec.ts:237`, `:392-394`; `lender-questionnaire.spec.ts:176`; `board-report.spec.ts:193`, `:219`. One answer written in a browser file holds a maker with an email: `zz-look.spec.ts:1681-1685`, for the photograph `59-packets-months`.
  - **Every helper of the screens' tests that makes a staff member from `ADMIN`**, by spreading it. There are eight, and two tests that spread once more. No other test makes a signed-in person: every other answer of `GET /api/me` is `ADMIN` itself or a 401. Each takes what `ADMIN` gains, so each would carry the admin's label under another person's email.

    | Helper | What it sets | Which assertion follows |
    |---|---|---|
    | `Bills.test.tsx:49-56`, `staff(role, number)` | `id`, `email`, `role` | `:1361` draws the whole app as `staff("manager")`, and `:1396` holds a text of the page to that person's email. The text is the shell's `span.who` |
    | `Owners.test.tsx:47-54`, `staff(role, number)` | `id`, `email`, `role` | `:828` and `:851` draw the whole app as `staff("read_only")`. No line holds the shell's text, which would read the admin's label |
    | `InvoiceInbox.test.tsx:31-38`, `staff(role, number)` | `id`, `email`, `role` | the page is drawn by itself with the person handed in; the whole app is drawn twice (`:782`, `:824`), neither time as a person of the helper. No line holds an email of a person |
    | `Questionnaires.test.tsx:136-143`, `staff(role, number)` | `id`, `email`, `role` | the page is drawn by itself; the email is written into a sheet's `finalized_by` (`:207-211`) and held in the sheet's line (`:550`, `:1510`, `:1747`), which is the answer's and not the session's |
    | `Vendor.test.tsx:851-853`, `staff(role)` | `role`, `email` | the page is drawn by itself, and the whole app as `ADMIN` (`:768`, `:786`); no line holds the email |
    | `CloseDesk.test.tsx:211-213`, `staff(role)` | `role`, `email` | the page is drawn by itself; no line holds the email |
    | `BoardPackets.test.tsx:75-77`, `staff(role)` | `role`, `email` | the page is drawn by itself; `:1137` holds the shell to `ADMIN.email`, with the app drawn as `ADMIN` |
    | `BoardReports.test.tsx:194-196`, `staff(role)` | `role`, `email` | the page is drawn by itself; the whole app is drawn as `ADMIN` (`:1418`, `:1896`) |
    | `BoardPacket.test.tsx:592-595`, a test's own person | `company` alone | the cover's company name. The person is `ADMIN`, so the label is right as it is |
    | `Owners.test.tsx:241-244`, a test's own person | `company`, over `staff("read_only")` | the address owners sign in at. It takes its label from the helper |
  - **What follows the Audit log's title.** `web/e2e/zz-waits-first.spec.ts:568-574` holds, for `/audit`, `/invoices` and `/questionnaires`, that the element after the page's `h1` has the class `filters`, and the style sheet sets the filters off from the title by that neighbourhood (`web/src/styles.css:548-553`). `i2` changes that file at other lines.
  - **An item of the log and a thing, written out.** `server/audit/tests/test_audit_api.py` holds the fourteen names of an item (`ITEM_KEYS`, `:39-54`) and one item whole, with its thing (`:155-183`). A whole thing is also written out in `server/work/tests/support.py:138-153` (the helper `thing`), in `server/work/tests/test_things.py:407-428` and `:429-450`, and in `server/agents/tests/test_runs_demo.py:312-326`.
  - **A comment and a docstring that this piece makes false.** `server/ledger/api.py:1194-1195` says of `posted_by`: "a staff member's email". `server/audit/things.py:33-34` says: "It imports models and nothing of an API".
  - **What no file under `web/e2e/` may hold.** `web/src/closeDeskFiles.test.ts:44-49` fails a file of that folder whose name holds "close", and one whose text holds `close-desk`, `Approve and close` or `e2e-close`.
- **The gate's rules for a test** (`server/homeagent/tests/test_gate.py`): a marker `serial` stands under a comment that begins `# serial:` (`:391`), and no file holds both a test that is rolled back and one that commits (`:517`). A skipped test fails the gate by its count.
- **What the draft of this spec asked for and is built.** Each is taken out of this piece.
  - The line "Associations" under the Audit log's title is gone, with `u4`, and a browser file holds what follows the title to be the row of the filters: this piece puts nothing between the two.
  - `isDay` of `web/src/today.ts:37` is there, with `v2`: the day fields ask it, and this piece writes none.
  - The row of the button "Download CSV" is not printed, by `b1`'s one rule for `div.table-tools`: this piece adds no rule for paper there.
  - The filter **Action** holds what the log holds, by `u5`'s reading, and the browser file counts its choices from that reading (`web/e2e/zz-words.spec.ts:221`): this piece's command needs no edit there.
  - A test of the screens that draws the whole app is answered the shell's count by `stubFetch`: the ninth link, which has no count, asks nothing.
  - Work rule 6 already holds the Audit log's list to one number of statements for a page of two and of fifty.

## Proposed Change

### 1. A staff member's name: two columns and one migration

`StaffUser` of `server/accounts/models.py` gains two fields, each `models.TextField(null=True)`, under comments that say what they are: `name`, what the person is called, as it is shown, or null where none is set; and `name_folded`, the same name folded for comparing, null exactly where `name` is. Nothing else of the model changes: a person still signs in by the email, and `staff_lookup` and `staff_emails_taken` are as they are.

**The rules of a name stand in one new module**, `server/accounts/names.py`, which imports the standard library's `unicodedata` and nothing of the project:

- `MAX_STAFF_NAME_LENGTH = 100`.
- `ACTOR_WORDS = ("system", "the system", "agent", "an agent", "staff", "a staff member")`: the words a page or the log says of an actor that is no named person ("Current State"), each as `fold_name` folds it.
- `RUNNER_AGENT_NAMES = ("Invoice agent", "Lender questionnaire agent", "Board report agent", "Close agent")`: the four runners' own names for their agents. The accounts app does not import the runners; a test holds the tuple to their four constants (`AGENT_NAME` of `server/agents/invoice.py:60`, `questionnaire.py:90`, `report.py:75` and `close.py:77`).
- `UNDRAWN_OTHERS`: the characters that are drawn as nothing though their category is none of the five below, written out by their numbers: U+034F, U+115F, U+1160, U+17B4, U+17B5, U+180B to U+180D, U+180F, U+2800, U+FE00 to U+FE0F, U+16FE4, U+1D159 and U+E0100 to U+E01EF.
- `never_stored(character)`, the one test of a character that both `shape_name` and the test of the migration's class ask: true for white space but the space U+0020, which `shape_name` makes a space, and for a character of the five categories or of `UNDRAWN_OTHERS`, which it refuses.

The module, the migration and the tests of both are written in ASCII alone: a character one of them needs is written as an escape, `\uXXXX` or `\UXXXXXXXX`, so that every character can be seen and typed. A test reads their bytes for that (N1-2).
- `shape_name(text)`, which brings a name to its one form, or raises with the name of the rule that refused it.
- `fold_name(name)`, which folds a shaped name for comparing.

**One form.** `shape_name` does three things, in this order, and what it gives is what is stored and shown:

1. It brings the text to Unicode's compatibility form, NFKC. So a no-break space is a space, a full-width letter is the letter, and a ligature is its letters.
2. It makes each run of white space one space, U+0020, and takes the white space off both ends. White space is every character Python's `str.isspace` says is one: a tab and a line break among them, so a name is one line.
3. It refuses what is left where it is empty; where it is longer than 100 characters; where it holds `@`, so that a name is never an email address; and where it holds a character that is not drawn. Those are the characters of Unicode's categories of control, format, surrogate, private-use and unassigned characters (`Cc`, `Cf`, `Cs`, `Co`, `Cn`, by `unicodedata.category`), and those of `UNDRAWN_OTHERS`.

**Folded.** `fold_name` folds the case of a shaped name with `str.casefold` and brings the result to NFKC again, and does both once more, since a fold can undo a form. A test holds that folding a folded name changes nothing, for every name it tries. So "DANA WHITCOMBE", "Dana Whitcombe" and a "Dana Whitcombe" in full-width letters fold to one text. Two names are the same name when they fold alike.

**A name, as it is stored, and who holds each rule:**

| Rule | The payload | The handler | The database |
|---|---|---|---|
| null, or 1 to 100 characters after shaping | yes | | yes |
| in NFKC | shapes it | | yes: `name IS NFKC NORMALIZED` |
| no white space at an end, and no two spaces together | shapes it | | yes |
| no `@` | refuses | | yes |
| no character that is not drawn | refuses, by the five categories and `UNDRAWN_OTHERS` | | yes, by one class of characters, written in escapes: every character of the categories of control, format and private-use characters, every one of `UNDRAWN_OTHERS`, and the white space NFKC leaves, which is U+1680, U+2028 and U+2029 beside the controls. Not the surrogates, which a text of the database cannot hold, and not the unassigned characters, but for those a range of the class runs over |
| `name_folded` is the fold of `name` | | sets both | only that one is null where the other is |
| folded, it is none of `ACTOR_WORDS` | | refuses: `name_reserved` | yes, on the folded column |
| folded, it is none of `RUNNER_AGENT_NAMES` | | refuses: `name_kept_for_agent` | yes, the same way |
| folded, it is not the name of an agent of the company | | refuses: `name_of_agent` | no: it is another table |
| folded, no other staff member of the company has it | | refuses: `name_taken` | yes: a unique index, which also parts two calls at once |

**The migration**, `server/accounts/migrations/0003_staff_name.py`, numbered after the latest of the accounts' app on `main`, `0002_staff_emails_taken`. No piece on `main` has added one to that app, and neither `i2` nor `w1` does: `i2`'s is `agents/0006`, and `w1`'s are `agents/0007` and `ledger/0008`. The database is Postgres 18, which has the test `IS NFKC NORMALIZED` and reads `\uXXXX` and `\UXXXXXXXX` in a regular expression. The founder allows this one migration, as written here:

```python
"""A staff member's name (docs/specs/n1-names-and-records.md): two columns,
both null where no name is set. `name` is the name as it is shown, and
`name_folded` the same name folded for comparing. It is the accounts app's
third migration and depends on its second."""

from django.db import migrations, models

# What a stored name may be, for every role and for a row written around
# the command: 1 to 100 characters, in Unicode's compatibility form, no
# space at either end and no two together, no `@`, and none of the
# characters of the class below.
#
# The class is written in escapes alone, four hexadecimal digits after a
# small u and eight after a capital U, and holds no character as itself:
# most of them are not drawn, and one turns a line round. The text is raw,
# so that the database reads the escapes and Python does not. In its order,
# by code point:
#   U+0001 to U+001F and U+007F to U+009F   the controls
#   U+00AD                                  the soft hyphen
#   U+034F                                  the combining grapheme joiner
#   U+0600 to U+0605, U+061C, U+06DD,
#   U+070F, U+0890, U+0891, U+08E2          the Arabic and Syriac format marks
#   U+115F, U+1160                          the two Hangul fillers
#   U+1680                                  the Ogham space mark, the one
#                                           space the compatibility form leaves
#   U+17B4, U+17B5                          the two Khmer inherent vowels
#   U+180B to U+180F                        the Mongolian variation selectors
#                                           and vowel separator
#   U+200B to U+200F                        the zero-width space, the two
#                                           joiners and the two marks of direction
#   U+2028 to U+202E                        the separators of lines and of
#                                           paragraphs, and the embeddings and
#                                           overrides of direction
#   U+2060 to U+206F                        the word joiner, the invisible
#                                           operators and the isolates of direction
#   U+2800                                  the blank braille pattern
#   U+E000 to U+F8FF                        the private-use characters
#   U+FE00 to U+FE0F                        the variation selectors
#   U+FEFF                                  the zero-width no-break space
#   U+FFF0 to U+FFFB                        the specials before the replacement
#                                           characters, the interlinear marks
#                                           among them
#   U+110BD, U+110CD                        the two Kaithi number signs
#   U+13430 to U+1343F                      the format controls of the
#                                           Egyptian hieroglyphs
#   U+16FE4                                 the Khitan small script filler
#   U+1BCA0 to U+1BCA3                      the format controls of shorthand
#   U+1D159                                 the musical null notehead
#   U+1D173 to U+1D17A                      the musical format controls
#   U+E0000 to U+E0FFF                      the tags and the variation
#                                           selectors of the supplement
#   U+F0000 to U+10FFFF                     the two private-use planes
# It is every character of Unicode's categories of control, format and
# private-use characters, every character of UNDRAWN_OTHERS in
# server/accounts/names.py, and the white space the compatibility form
# leaves, with the unassigned characters the ranges run over. A test holds
# it to that module, character by character.
NAME_CHECK_SQL = r"""
ALTER TABLE staff_user ADD CONSTRAINT staff_user_name_check CHECK (
  name IS NULL
  OR (
    char_length(name) BETWEEN 1 AND 100
    AND name IS NFKC NORMALIZED
    AND name = btrim(name)
    AND position('  ' in name) = 0
    AND position('@' in name) = 0
    AND name !~ '[\u0001-\u001F\u007F-\u009F\u00AD\u034F\u0600-\u0605\u061C\u06DD\u070F\u0890-\u0891\u08E2\u115F-\u1160\u1680\u17B4-\u17B5\u180B-\u180F\u200B-\u200F\u2028-\u202E\u2060-\u206F\u2800\uE000-\uF8FF\uFE00-\uFE0F\uFEFF\uFFF0-\uFFFB\U000110BD\U000110CD\U00013430-\U0001343F\U00016FE4\U0001BCA0-\U0001BCA3\U0001D159\U0001D173-\U0001D17A\U000E0000-\U000E0FFF\U000F0000-\U0010FFFF]'
  )
);
"""
NAME_CHECK_REVERSE_SQL = """
ALTER TABLE staff_user DROP CONSTRAINT staff_user_name_check;
"""

# The folded name stands exactly where a name does, and is none of the ten
# words: the six a page or the log says of an actor that is no named
# person, and the four runners' names for their agents, each folded.
FOLDED_CHECK_SQL = """
ALTER TABLE staff_user ADD CONSTRAINT staff_user_name_folded_check CHECK (
  (name IS NULL) = (name_folded IS NULL)
  AND (
    name_folded IS NULL
    OR (
      char_length(name_folded) >= 1
      AND name_folded NOT IN (
        'system', 'the system', 'agent', 'an agent', 'staff', 'a staff member',
        'invoice agent', 'lender questionnaire agent', 'board report agent',
        'close agent'
      )
    )
  )
);
"""
FOLDED_CHECK_REVERSE_SQL = """
ALTER TABLE staff_user DROP CONSTRAINT staff_user_name_folded_check;
"""

# Within a company a folded name names one person. Two calls that set one
# name at once are parted here.
NAME_UNIQUE_SQL = """
CREATE UNIQUE INDEX staff_user_company_name_folded_uniq
  ON staff_user (company_id, name_folded)
  WHERE name_folded IS NOT NULL;
"""
NAME_UNIQUE_REVERSE_SQL = """
DROP INDEX staff_user_company_name_folded_uniq;
"""


class Migration(migrations.Migration):
    dependencies = (("accounts", "0002_staff_emails_taken"),)

    operations = (
        migrations.AddField(
            model_name="staffuser",
            name="name",
            field=models.TextField(null=True),
        ),
        migrations.AddField(
            model_name="staffuser",
            name="name_folded",
            field=models.TextField(null=True),
        ),
        migrations.RunSQL(sql=NAME_CHECK_SQL, reverse_sql=NAME_CHECK_REVERSE_SQL),
        migrations.RunSQL(sql=FOLDED_CHECK_SQL, reverse_sql=FOLDED_CHECK_REVERSE_SQL),
        migrations.RunSQL(sql=NAME_UNIQUE_SQL, reverse_sql=NAME_UNIQUE_REVERSE_SQL),
    )
```

The checks and the index are written in SQL, as the checks of the other apps are, so the model holds the two fields and no constraint, and `makemigrations --check` must find nothing to add. The build runs it, and applies the migration, reverses it to `0002` and applies it again on a test database built from nothing. If the migration as written does not apply, stop and report: do not rewrite it.

**The class and the code are held together.** A test reads the class from the migration's text, which it can since the class is escapes and hyphens alone, and holds two things. Every character of every range of the class is one `never_stored` says is never stored, tried one by one. And every character of Unicode, from U+0001 on, whose category is control, format or private use, or which is in `UNDRAWN_OTHERS`, or which is white space NFKC leaves as it is, but for U+0020, is in the class. So the two refuse the same characters, but for the surrogates and for the unassigned characters outside the class's ranges, which only the code refuses. The test runs on the Unicode of the Python the server runs: where a later Python knows a format character the class lacks, the test fails, and whoever raises the version adds the character in a new migration.

The check holds no word of an actor on `name` itself. A check there in lower case would be Postgres's own lowering, which is not the fold: a name the command had let through, as a runner's name written with a dotted capital I, which folds to another text, could then be thrown back by the database, and the call would fail where the command had not refused it. The ten words are held on the folded column, which the command writes.

**What the database does not hold**, and so only the command does: that `name_folded` is the fold of `name`; a character that is not drawn and is not in the check's list, as an unassigned one; and the clash with an agent's name. A row written around the command, which the app role's rights allow, can hold any of the three. No code of the product writes a name but the command, and a test reads the server's sources for that.

No table is added, so the list of the fenced tables and the fixture's counts are as they are. The table is not append-only: a name is a value of the row, and the log holds each change.

### 2. The command: `set_staff_name`

`server/accounts/commands/__init__.py` and `server/accounts/commands/set_staff_name.py`, new, registered when the app is ready by a new `server/accounts/apps.py`, as `server/packets/apps.py` registers the packets' command. `INSTALLED_APPS` lists `"accounts"` as it does. `server/actions/` is not changed: the command is the accounts app's, as a staff member is.

| | |
|---|---|
| Payload | `staff_user_id` (uuid) and `name` (a text, or null). Both keys are required: a call says what it means. A text is shaped by `shape_name` when the payload is validated, so the payload that is stored, hashed and written to the log holds the name in its one form |
| Result | `staff_user_id` and `name`, as stored |
| Roles | every role: `admin`, `manager`, `accountant` and `read_only`. The set is written in the command's own module; `server/actions/registry.py` has no name for it and is not changed |
| Agents | `agent_may_execute = False`: an agent's call ends `proposed` whatever level is set, a stored `auto` is read as `suggest`, and `set_autonomy_level` refuses `auto`. It is no control command. It moves no money |
| References | the staff member, so an id of another company or of nothing ends `not_found` |
| Association | none: a staff member is the company's |

**The handler**, in this order:

1. Who may. Where the caller is a staff member and names another person, the caller's role is read from the row, as the permission step reads it, and the call ends `denied_permission` unless the role is `admin` (`CommandDenied`). A staff member who names themself passes, whatever the role. The system actor passes, for anyone. An agent's call never reaches the handler. A proposal of this command is carried out by whoever approves it, as that person, so the same check holds for the approver.
2. The name is free. Where the name is not null it is folded by `fold_name`, and the call ends with the first of these that holds, each a code of its own:
   - `name_reserved`: the folded name is one of `ACTOR_WORDS`;
   - `name_kept_for_agent`: it is the fold of one of `RUNNER_AGENT_NAMES`, whether or not that agent has run in the company;
   - `name_of_agent`: an agent of the company has a name that folds to it, once that name is brought to NFKC and its runs of white space are made one space, as a staff member's is. The agents' names are read with one statement inside the fence;
   - `name_taken`: another staff member of the company holds it in `name_folded`. The person's own name, sent again in any case or form, is not another's.
3. The row's `name` and `name_folded` are set together, both null for a removal. A call that matches what is stored ends `executed` and changes nothing.

A payload `shape_name` refuses ends `validation_error` (422), with the field and the error's type and no value: the type is `name_empty`, `name_too_long`, `name_has_at` or `name_not_drawn`. The four codes of the handler answer 409, as every refusal of a handler does. Two calls that set one name for two people at the same moment are parted by the index: the second ends `duplicate` (409). No other error code is added.

**Its two phrases** (look rule 11), in `web/src/commands.ts`, between `set_spend_cap` (`:192-195`) and `set_up_ledger` (`:196`):

| Name | Proposed | Done |
|---|---|---|
| `set_staff_name` | Change a staff member's name | Changed a staff member's name |

"Set a staff member's name" would read the same in both forms, and the table's test holds every phrase to be unlike every other.

**What it names** (work rules 2 and 10). `RULES` of `server/audit/things.py` gains `set_staff_name`, with a rule of its own. The kind is `named`. Its `name` is the email address of the staff member of the payload's `staff_user_id`, read inside the fence: the address is what a login is known by and no command changes it, so the entry names the person the same way on any day. And the thing holds the name that call set, from its payload, in a value a thing gains for this: `name_set`. A call that removed the name has none there. It has no target: a staff member is one row among many on the Staff page. `NO_THING` gains nothing.

**A thing's one value more.** `ThingOut` and the rules' own `Thing` gain `name_set`, a text or null, after `name`: the name a call gave a staff member. It is null for every other thing. The type gives it the default null, so the generated type does not ask it of a thing a test of the screens writes out. `web/src/things.tsx` writes it after the thing's `name`, as a value of its own, joined as the others are. So an entry reads "Changed a staff member's name" and, under **What**, "manager1@example.com · Dana Whitcombe"; an entry that removed the name reads the address alone. A proposal of the command on Work reads the same way.

**What does not change.** `server/accounts/bootstrap.py`, its two functions, their arguments and the two audit entries they write are as they are. No command that exists gains a field, so the payload stored under every key that exists is what it was, and a second load of a world that was loaded before this piece replays as it did.

**In the log.** Each call writes its entry, as every command does: who called, the staff member's id and the name, and how it ended. The Audit log shows each such entry with the person's address and the name that call set, and its file holds both. So a person who opens the log, with **Action** on "Change a staff member's name", reads every name a person has had and when, and who gave it.

### 3. One rule for a person's label

`server/audit/api.py`, beside `actor_labels` (work rule 2):

- `staff_label(name, email)` gives what a staff member is called: the name where one is set, and the email where none is. It is the rule.
- `staff_labels(staff_ids)` gives the label of each of those staff members, by id, with one statement for any number of them, and none for no id. It reads `name` and `email` and calls `staff_label`. An id that names no staff member of the company has no label.
- `actor_labels` reads its staff through `staff_labels`. An agent is still called by its name, the system `system`, and an actor whose row is gone by its type.
- `actor_emails(entries)` gives, for each entry whose actor is a staff member whose row is found, that person's email address, with one statement for any number of entries. Only the Audit log's list calls it (part 8).
- `ActorOut`, a type for a reading: `type` (one of `staff`, `agent`, `system`), `id` (null for the system) and `label` (a staff member's label; null for an agent, for the system and for a staff member whose row is gone).

**Read when it is asked.** Every reading reaches the rule through that module at the time it is asked, and never by a name bound when a file was loaded, so that a test can put a function in the place of `staff_label` and see every reading follow it. A reading that calls `actor_labels` does so already, whichever way it took that name: `actor_labels` finds `staff_labels`, and `staff_labels` finds `staff_label`, in their own module each time they run. A reading that needs a staff member's label by itself calls `audit_api.staff_labels`. `server/audit/things.py` cannot import `server/audit/api.py` at its head, which imports it (`:27`): its reader of the staff imports that module inside the function, and the sentence of its docstring that says it imports nothing of an API (`:33-34`) is brought to that.

**The readings, one by one:**

| Reading | Today | With this piece |
|---|---|---|
| `POST /api/auth/login`, `GET /api/me` | `id`, `email`, `role`, `company` | the same, and `name` (null where none) and `label`. The email stays: it is what the person signs in with |
| `GET /api/staff` | none | new, part 4: `email`, `name`, `label`, `role` |
| `GET /api/audit` | `actor_label`, an email for a staff member | `actor_label`, the label; and a new name of an item, `actor_email`, the staff member's address, null for an agent, for the system and for a staff member whose row is gone (part 8) |
| `GET /api/audit`, and Work's queue: a thing's `name` for `assign_staff` | the staff member's email, read by `_read_staff` | the staff member's label: `_read_staff` reads each row's name with its email, still with one statement for a page, and gives the row its label by `staff_label`. A row of the reader then holds the id, the email and the label: the rule of `assign_staff` takes the label, and the rule of `set_staff_name` the email. The thing of `create_staff` keeps the email of its payload: it names the login that was made |
| the same two: the thing of `set_staff_name` | none | the staff member's email as its `name`, and the name the call set as its `name_set` (part 2) |
| `GET /api/audit/actors` | none | new, part 8: each actor's `label` |
| an account's entries, and the general ledger | `posted_by`, an email | `posted_by`, the label. No line of `server/ledger/api.py` changes |
| a run's trail | `actor_label`, an email | the label. No line changes |
| a run's step that proposes | `[email, day]` | `[label, day]` |
| a run's step `finalize_answers` | `[email or the actor's type, day]` | `[label or the actor's type, day]`. A name is never one of the three types (part 1), so the page still tells them apart |
| the runs' list, `detail` | one of those two steps, with the staff of the page read by one statement | the same step with the label, and the staff of the page read by one statement of `staff_labels` |
| a questionnaire's `answer_sheet.finalized_by` | `{type, id, email}` | `ActorOut`: `{type, id, label}` |
| a packet's and a list item's `made_by` | `{type, id, email}` | `ActorOut`: `{type, id, label}` |
| a packet's `content` | as saved | as saved, to the byte: `reconciliation.by` keeps `email` |
| a bill's `approval.by` and `payment.by`; a reconciliation's `by` | `{type, id, email}` | not changed |

**What rests on `i2`'s spec.** Its reading of one email sends `handling.by`, a text, and its new last step of a run sends `[who, day]`. With this piece both hold the label of the staff member of the handling, read through `staff_labels`: in the list, by the one statement that reads the staff of the page. The build finds the two places by what they hold.

**Where an email address is still sent, and under which names.** After this piece an answer gives a person by a label under the names of the table above. A staff member's address is sent under these names and no other:

- `email` of sign-in, of `GET /api/me` and of `GET /api/staff`, where a login is the subject;
- `actor_email` of an entry of the Audit log, so that the log never rests on a name;
- a thing's `name` for an entry or a proposal of `create_staff` and of `set_staff_name`, where a login is what was made or named;
- an entry's `payload`, which the Audit log's reading sends as it was stored and no page shows: the payload of `bootstrap_company` holds `admin_email` and that of `create_staff` holds `email`;
- `reconciliation.by.email` inside a packet's saved `content`;
- `by.email` of a bill's approval and payment and of a reconciliation, which no page shows: `BillActorOut` types what a packet saved (see "Current State"), so it is left whole, and "a preparer and a reviewer of a reconciliation" is the next spec's. Whoever comes to show a person from either reading sends the label by this rule, under a type of its own.

**A packet (packet rule 3).** A packet shows its maker's label as it is on the day the packet is opened, as it shows the maker's email today: the maker is read from the staff member's row, and the packet's own row holds the maker's id and nothing of what the maker was called. Packet rule 3 has asked one thing of whoever makes a value of the cover changeable: "Whoever adds a way to rename a company or to change a staff member's email saves the old one with the packet." This piece adds a way to change what a packet's cover says of its maker, and so the rule speaks to it. What it asks, and what this piece does:

- It does not save a label with a packet. A packet's row is never changed, a packet of content version 1 has no place for one, and `make_board_packet` gains no field. A name is what a person is called, and the person is the same: a packet made by `manager1@example.com` reads "by Dana Whitcombe" once that person has the name, and the id it stored is the proof of who it was.
- A packet still shows its maker's label of today, and the reason holds on a screen: the Audit log shows each entry of `set_staff_name` with the person's address and the name that call set, so what a cover read on the day the packet was made is the last such entry of that person before the packet's time, and the log is never changed.
- So the rule's sentence on a maker reads, from this piece on: the maker's label is read when the packet is opened, and whoever adds a way to change a staff member's email still saves the old one with the packet. "Text proposed for `CLAUDE.md`" writes it.
- The reconciler's line of a packet is another matter. The content saved the reconciler's email, as a figure of the month, and the page shows what the content saved (packet rules 1 and 2). It is not changed, so one line of one page still shows an email address: "Reconciled on" and the day, "by" and the address as it was. A packet made after this piece saves the email too, since `reconciliation_body` is not changed. The next spec, on who prepared and who reviewed a reconciliation, does not change a packet's content either: a packet's page keeps the address its content saved, and a later content version is where a packet would come to hold a person another way.

### 4. The Staff page, its reading, and the shell

**`GET /api/staff`**, new, on the accounts' router: 200 `{items}`, the staff members of the company who can sign in (`is_active`), each `{id, email, name, label, role}`. The rows are read with one statement inside the company's fence, each is given its label by `staff_label`, and the list is then put in order by the label in lower case and then by the email: the order comes of the labels the rule gave, and no statement sorts by a name. It needs a staff session and no role, as `GET /api/me` does, and writes nothing. It is not paged: a company has tens of staff.

**The page**, `web/src/pages/Staff.tsx`, at `/staff`, drawn in the shell. Nothing the server sends is set as HTML.

- The title, **Staff**, and under it one line: "A person is shown by name wherever the product names them, and by email address where no name is set. The email address is what a person signs in with."
- One table in a `div.table-card`: **Name**, **Email**, **Role**, and a last column whose heading is hidden from sight and reads "Change". A row for each staff member of the reading, in its order. The name's cell holds the name, or the plain words "No name set". The role's cell holds "Admin", "Manager", "Accountant" or "Read only".
- A button in the last cell, drawn for an admin on every row and for every other person on their own row alone: "Set a name" where the person has none, "Change the name" where one is set. It stands on `--surface` with a border and words in `--primary`, as every button a row offers does (look rule 5).
- Pressing it opens a form in the card, under the table (look rule 14). No form is open when the page opens, and one form is open at most. The form has the heading "Name for" and the person's email; the field **Name**, of at most 100 characters, which starts with the name as it is and takes the keyboard's place when the form opens; and the buttons "Save the name", "Remove the name" where the person has a name, and "Cancel". When the form closes, the keyboard's place goes back to the row's button.
- "Save the name" sends `set_staff_name` with the field's text, trimmed. An empty field sends nothing, and the button is disabled for it. "Remove the name" sends the command with `name` null. "Cancel" sends nothing and closes the form. While a command is out, the form's buttons are disabled.
- **A press is its own call.** The command goes out under the key `keyFor` gives a scope and a payload. The payload holds the name sent. The scope's `rowId` holds three things: the staff member's id; the name the page holds for them as current, as the list last showed it, or nothing; and how many replays the page has met for that person (below), none at first. It is the text `JSON.stringify` gives the list of the three, so that no name can be read as another person's count. So a name sent a second time while the list still shows the name it showed, as after a press that had no answer, goes out under the same key, and the server carries it out once. A name sent again after the list showed another name goes out under a new key and is carried out: an admin who names a person "Pat", sees the person change it, and sends "Pat" again does set it.
- When the command is carried out the form closes, the list is read again, and a line says "Name saved." or "Name removed.". Where the person named is the one signed in, the page asks `GET /api/me` and puts the answer in the session the app holds (`SESSION_KEY`), so that the side navigation shows the new label; the page works no label out. Every reading the browser holds, but the session and the shell's count (`WAITING_KEY`), is marked stale by one call, so that a page opened next asks again. The count beside the side links is not asked again: a name changes nothing that waits (look rule 4).
- **Where the answer is a replay.** One case is left in which the key is an earlier call's: the page sent this name for this person before, from the same current name, and another person changed the name back in between. The server then answers with the stored result of the first call and sets nothing. The answer does not say so, but it holds the first call's `audit_id`. The page keeps the `audit_id` of every answer it has had, and its count of replays for each person, outside its component, in the module, as `keyFor` keeps what it remembers (`web/src/idempotency.ts:18-21`): both live as long as the document is open and are no state of React. So a person who leaves the Staff page and comes back finds the key and what the page knows of it together, and a replay is known after the page was drawn anew. An answer that holds an `audit_id` the page has had is a replay. The page then says neither "Name saved." nor "Name removed.". It reads the list again, leaves the form open, and says: "Nothing was changed. This page sent the same name for this person before, and the server answered from its record. Press Save the name again to send it anew." For a removal the last sentence names "Remove the name". The page's count of replays for that person goes up by one, so the next press goes out under a new key. An answer to a first press whose own answer was lost holds an `audit_id` the page has not had: the name was set by that press, and the page says "Name saved.".
- When it is not carried out: "Your role cannot do this." for a 403; "Another person of this company already has that name." for `name_taken` and for `duplicate`; "An agent of this company has that name." for `name_of_agent`; "That name is kept for one of the product's agents." for `name_kept_for_agent`; "That is a word the product uses for the system, an agent or a staff member, and cannot be a name." for `name_reserved`; "A name is 1 to 100 characters, and holds no @ and no character that is not drawn." for a 422; "No such staff member." for a 404; "Could not save. Try again." for any other refusal; and "The result is not known. The page has been read again." with no answer, after which the list is read again. The form stays for each of them but the last.
- While the list loads: "Loading the staff…". When it fails: "Could not load the staff." and **Try again**.

The server decides; the page only chooses who is offered a button.

**The shell** (`web/src/shell/Shell.tsx`; look rule 4).

- `Shell` takes the signed-in person's `label` where it took the `email` (`:155-161`), and `span.who` holds it (`:275`). `App.tsx` hands it `user.label` (`:66`). The element, its class and its place are as they are.
- `PLACES` (`:42-66`) gains a ninth place, after **Audit log**: **Staff**, to `/staff`, with an icon drawn in SVG in `web/src/shell/marks.tsx`, hidden from assistive technology, with no text in it (look rule 3). It names no count, so the shell still asks its two things and no other, and the three counts are as they are. Its label stands in `span.place-label`, as every place's does. It is marked on `/staff`.
- Below 900px it is the last link of the row that scrolls. The row still opens with the marked link wholly in view, by `rowPositionFor`, and nothing of that function or of the effect that calls it changes: a ninth link is one more child of the row. So the row stands at its end on `/staff`, and no longer on `/audit`, where the Audit log's link is wholly in view and **Staff** follows it.
- `App.tsx` gains the route `/staff`, drawn by `signedInPage`, so it holds 24 routes that draw a page in the shell.

### 5. The pages that show a person

Each of the places of "Current State" shows what its reading sends. No page but the Audit log reads a staff member's address to show a person, and none puts a name together.

| Place | What changes in the page |
|---|---|
| 1. The side navigation | `span.who` holds the label (part 4) |
| 2. The Audit log, **Actor** | the cell shows `actor_label`, and under it, for a staff member who has a name, `actor_email` on a quiet second line (part 9). No other page shows an address beside a label |
| 3. The Audit log, **What**, and 4. Work, a proposal's link | nothing in the two pages: `web/src/things.tsx` writes a thing's `name` as it came, and after it the thing's `name_set` where it has one (part 2) |
| 5. A run's trail, **Who** | nothing |
| 6. A run's step that proposes | nothing but the name of a value in the code: the page writes the first value as it came |
| 7. A run's step `finalize_answers` | nothing: `system` and `agent` are still read as "the system" and "an agent", and any other value is written as it came |
| 8. The runs' list, **Detail** | nothing: it words the step the list sent, by the function the run's page uses |
| 9. An answer sheet | the line reads `finalized_by.label`, and "the system" or "an agent" where there is none, as today |
| 10. Board packets, **By**, and 11. a packet's cover | `makerText` takes an `ActorOut` and gives the label, "A staff member" where a staff member has none, "An agent" and "The system" |
| 12. A packet's reconciler | drawn by a second function of `web/src/pages/packetText.ts`, `savedActorText`, which is today's `makerText` to the letter, for the shape the content saved. The line reads as it reads today |
| 13. A trial balance's entries and 14. the general ledger, **Posted by**, with the ledger's file | nothing |
| 15. With `i2`: a finished email, and its run's last step | nothing in the pages: each writes the text the reading sent |

`web/src/pages/board-packet-v1.sample.json` is a whole answer of a packet, so its `made_by` (`:19-23`) holds `label` where it held `email`, with the value it has. Not one character of its `content` changes, and a test holds that (N1-13).

A test reads the sources of the screens, `web/src/names.test.ts`: outside the tests, the name `email` of a person stands in `SignIn.tsx`, in `Staff.tsx`, in `packetText.ts` for the saved shape, in `Owners.tsx` and the portal's files for an owner, in `Vendor.tsx` for a vendor, and in the inbox's files for an email that came in, and in no other page; and `actor_email` stands in `AuditLog.tsx` and `reportCsv.ts` alone (N1-42). The test's list of files is written out in it. Where `w1` is on `main`, `Questionnaires.tsx` is in that list too, for the address of a lender's contact, who is no staff member: the second of the two pieces to merge adds it. The same test reads `server/accounts/names.py` as text, as `web/src/commands.test.ts` reads the server's files, and holds each of the words the pages write for an actor, in lower case, to stand in `ACTOR_WORDS`.

### 6. The world's staff get names

The world's files hold no name ("Current State"), and they stay byte for byte. The names are a new file beside the world, made from `world.json` and a table in the code, with no draw: the staff's keys are fixed by the scale, so no stream and no offset is added, and `server/world/params.py` is not changed.

`server/world/staff_names.py`, new. It keeps the world's rules: no clock, no set, no random call. It imports nothing from `accounts`, `actions`, `audit` or `django`; from `world.generator` only `dump_line` and `WORLD_FILE`.

**The table**, `STAFF_NAMES`, by staff key. The names are made up, written for this project:

| Key | Email in `world.json` | Name |
|---|---|---|
| `staff-admin` | `admin@example.com` | Morgan Ellery |
| `staff-manager-1` | `manager1@example.com` | Dana Whitcombe |
| `staff-manager-2` | `manager2@example.com` | Tomas Villaseca |
| `staff-manager-3` | `manager3@example.com` | Priya Venkat |
| `staff-manager-4` | `manager4@example.com` | Owen Halvorsen |
| `staff-manager-5` | `manager5@example.com` | Grace Okonkwo |
| `staff-manager-6` | `manager6@example.com` | Tessa Lindgren |
| `staff-accountant-1` | `accountant1@example.com` | Rafael Ibarrola |
| `staff-accountant-2` | `accountant2@example.com` | Mei-Ling Zhao |
| `staff-readonly` | `readonly@example.com` | none |

Each name is written in the form `shape_name` gives it, in letters of ASCII and one hyphen, so the file's text is what the command stores, and no two fold alike. None of the nine is known to this spec's writer as the name of a person in public life, and nothing was looked up. The founder's session reads the nine once more before the hash is pinned: a name is cheaper to change here than after the build.

The read-only member is in the table with no name, on purpose: the demo then shows one person by their email address, and the browser test holds that case in the real world. The module raises for a staff key of `world.json` that the table does not hold, so a scale that adds a staff member names them here or says that they have none.

**The file.** `write_staff_names(folder)` reads `world.json` there and writes `staff-names.jsonl` beside it, ASCII, one JSON object a line, keys sorted, as `dump_line` writes: `{"key": ..., "name": ...}` for each staff member of `world.json` that the table gives a name, in the order of `world.json`. A staff member with no name has no line. The full world's file has nine lines and the small world's two. No other file is touched. The file holds no email address.

The module pins the SHA-256 of the file for the full scale, as `server/world/documents.py` pins its two. `manage.py build_staff_names --dir D` writes the file, removes `staff-names-report.json`, prints the count and the hash, and exits 1 when the folder holds the full scale and the hash differs. With no `world.json` in the folder it exits 1 with one line that names it, and writes nothing. The builder writes the hash into the module once the criteria below hold, and reports it. `make staff-names SEED=1 SCALE=full` runs `make build` and then that command.

**Loading and verifying.** `server/world/staff_names_load.py`, with two management commands, built as the vendor records' two are.

- `manage.py load_staff_names --dir D` reads `world.json`, `staff-names.jsonl` and `id-map.json` in the folder, and exits 1 with one line naming the first of them, in that order, that is missing. It exits 1, before any command, unless the file is, byte for byte, what `world.json` gives when the names are worked out again. It executes `set_staff_name` once for each line, in file order, as the system actor, for the staff member `id-map.json` gives the line's key, under the key `world:<seed>:<scale>:set_staff_name:<staff key>`, each in a transaction of its own. It exits 1 at the first command that ends in anything but `executed`, with the names before it set and no report written. It writes `staff-names-report.json`: `commands_issued`, `commands_executed`, `commands_replayed`, and `staff`, which maps each line's key to the staff member's id. Running it again executes nothing. `make load-staff-names SEED=1 SCALE=full` runs `make build` and then that command.
- `manage.py verify_staff_names --dir D [--expect-replay]` exits 1 naming the first of `world.json`, `staff-names.jsonl`, `id-map.json` and `staff-names-report.json` that is missing. Otherwise it exits 0 when each staff member of the world has, in the database, exactly the name the file gives its key, and none where the file gives none; and when the report names exactly the staff members of the file's lines by their ids. With `--expect-replay` it also requires that the last load executed no command.

`scripts/check_staff_names.sh`, with the comment block the other check scripts have:

```sh
make staff-names SEED=1 SCALE=full
make load-staff-names SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_staff_names --dir /repo/var/world/seed-1-full
make load-staff-names SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_staff_names --dir /repo/var/world/seed-1-full --expect-replay
```

**Where it runs in `make check`: after `scripts/check_vendor_records.sh` (`Makefile:53`) and before the first run of the browser (`:54`).** One line is added to the `Makefile` there, and no line it has is changed, so the last lines of the target are as `web/src/closeDeskFiles.test.ts:72-80` holds them, and as `i2`'s test of its own file holds them once `i2` is built. Every browser file then reads the world with its names: the packets of Taylor Homeowners Association read "Dana Whitcombe", and the files that wrote out `manager1@example.com` or `admin@example.com` as a label are edited to the name (rule 4). The other way was weighed: to load the names after the last browser file and give this piece a browser run of its own, as the close desk has and as `i2` gives its file. It would leave every file that exists unchanged. It was not taken: the photographs would then show email addresses while the hosted demo shows names, and the browser files that are there are the proof that the name reaches each page of the real world. The script needs no books and gives none, so the browser files still meet a world in which `assoc-001` alone has books (close rule 9).

The tests' fixture is not changed: `build_company` of `server/conftest.py` runs no command more, its staff have no name, and every test that holds an email as a label holds what the rule gives a person with no name. A test that needs a name sets one itself.

### 7. The demo

`DEMO_STEPS` gains two steps after those it then holds, `build_staff_names` and `load_staff_names`, each with `--dir` and the folder, the second with its report. `main` holds 61, `i2` adds none and `w1` adds the 62nd, so with `w1` merged first these two are the 63rd and the 64th. "Where this piece meets the others" says what stands where this piece is merged first. No step is changed, moved or renumbered.

- **On a copy that holds the earlier steps**, the next release migrates, which adds the two columns while the earlier app still serves and reads no name, and then runs the two steps: the file is written, which fails the release unless it is the pinned one, and nine names are set. A release after that executes nothing.
- **On a copy where a visitor has changed a name, removed one, or named the read-only member**: the load ends well and executes nothing, since each of its commands is a replay under its key, and the visitor's names stay. `verify_staff_names` would then fail, by design: it is no step of the demo.
- A visitor cannot be ahead of the first load: the command does not exist on a copy before the release that carries this piece, and the release job loads before the new app serves.
- One thing a visitor can have done before it: made an agent with one of the nine names, as the admin, through `create_agent`, which no page offers. The first release with this piece then stops at that name with `name_of_agent`, and fails. The remedy is another name in the table and a new pinned hash. It is unlikely, and it is not guarded against.
- **`scripts/check_prod.sh`** runs `verify_staff_names --dir $W --expect-replay` after `verify_vendor_records` (`:203`), and reads in the database, in its one reading (`:210-264`), that nine staff members of the company hold a name and that the read-only member holds none. The second load still adds 28 audit entries and the third none (`:196-197`): a replay writes no entry. Its head comment says what the two steps leave.
- **`docs/hosting/railway.md`**: `:147` and `:207` quote the number of steps as it then is; the paragraph that says what the demo gained names these two; and the walk gains one line after those it then has, fourteen on `main` (`:171-184`): the side navigation reads "Morgan Ellery", **Staff** lists ten people, nine by name and `readonly@example.com` with "No name set", and the packet of Taylor Homeowners Association reads "by Dana Whitcombe". Line 2 of the walk is as it is: a person signs in as `admin@example.com`. Line 7, on that packet, is as it is: it names no person.
- `load_demo`'s docstring and `help` name what the two steps load.

### 8. The Audit log by actor and by day: the reading

`GET /api/audit` gains four parameters, which stand after `outcome` and before `cursor` in `AuditListParams` (`server/audit/api.py:107-112`), and an item gains one name, `actor_email`. Everything else of the reading is as it is: its three filters, its order, its cursor, its page of 1 to 200, and the fourteen names an item has.

**`actor_email`**, in `AuditEntryOut` after `actor_label`: the email address of the entry's actor where that is a staff member whose row is found, and null for an agent, for the system and for a staff member whose row is gone. It is what `actor_emails` gives the page's entries (part 3). It is sent for a person with no name too, whose label is that address. The type gives it the default null, so the generated type does not ask it of an entry a test of the screens writes out; the reading always sends it.

| Parameter | What it keeps |
|---|---|
| `actor_type` | one of `staff`, `agent` and `system`: the entries of actors of that type |
| `actor_id` | with `actor_type` `staff` or `agent`: the entries of that one actor |
| `from_day` | a day: the entries at or after the first moment of that day in UTC |
| `to_day` | a day: the entries at or before the last moment of that day in UTC, 23:59:59.999999. A stored time has six digits of microseconds, so nothing lies between that and the next day |

- `actor_id` with no `actor_type`, and `actor_id` with `actor_type=system`, answer 422. A day that is no day, `2026-02-31` among them, answers 422.
- `actor_type` of `staff` or `agent` with no `actor_id` keeps every entry of that type.
- `from_day` after `to_day` answers 200 with no entry.
- The filters join by "and", with each other and with the three that exist. A cursor is used with the filters it was given under, as today.
- A day is a day of UTC, whatever the reader's zone, and the reading reads no clock. No day is added to: the last moment of `to_day` is that day with a time of day, so `9999-12-31` answers.

The list asks the database as often with these filters as without, and as often for a page of two as for a page of fifty (work rule 6): a filter is one more condition of the statement that reads the entries. It asks once more than it does on `main`, for the addresses of a page's staff: `actor_labels` stays the one place a label comes from, called as it is called today, so the addresses are read beside it and not through it.

**`GET /api/audit/actors`**, new, on the audit's router, beside `GET /api/audit/commands`: 200 `{items}`, each actor that has an entry in the company's log, once, as `{type, id, label}`. The staff come first, by label in lower case and then by id; then the agents, by name in lower case and then by id; then the system, where the log holds an entry of it. A label is what `actor_labels` gives that actor, so a staff member reads here as in the column, and one whose row is gone reads `staff`. The order is worked out after the labels are: no statement sorts by a name. An item holds no address: the filter lists a person by the label, which one person of the company holds at a time, and each row the choice then shows holds the address. It needs a staff session and no role, as the log does, and it reads.

It sends three statements: the distinct pairs of `actor_type` and `actor_id` of the company's entries, the staff and the agents. The number is the same for a log of ten entries and of ten thousand. Its work is one pass over the company's entries, as the reading of the log's commands is: the table has no index on the actor. This piece adds none ("Known limits").

Both readings run inside the company's fence and filter by nothing of their own to keep companies apart (work rule 7). Neither writes a row or an audit entry.

### 9. The Audit log's page, and the log as a file

`web/src/pages/AuditLog.tsx`. Nothing the server sends is set as HTML.

**From its top the page holds** its title; the row of the filters, directly after the title, as today; two lines; the row of the button "Download CSV"; and the table in its card. Nothing stands between the title and the filters: a browser file holds that (`web/e2e/zz-waits-first.spec.ts:568-574`), and the style sheet sets the filters off from the title by it. That file is not changed.

**Two lines**, each a paragraph of the class `log-note`, under the filters and above everything else, in this order. They are drawn with the page, also while the list loads, when it failed and with no entry.

- "Every call of a command is kept here. An entry is never changed or deleted."
- "From and To are days in UTC. A time in the table is in your own time zone, and a file holds it in UTC."

**An actor's address.** The cell **Actor** holds the entry's `actor_label`. Where the entry holds an `actor_email` that is not the label itself, the address stands under the label on a line of its own, small and quiet, in a `span.actor-email`, as a command's name as stored stands under its phrase: the rule is a new one with the declarations of `.command-name` (`web/src/styles.css:2997`), and it writes no colour of its own. A person with no name is shown by the address once. An agent and the system have no second line. So a reader of the log tells a person by the address, whatever the person is called, and a name that looks like another's reads apart by the line under it.

**Three filters more**, after **Outcome** and **Action**, in the same row, kept in the page's state as those two are.

- **Actor**, a list: "All", and then the actors `GET /api/audit/actors` sent, each by its label, in the reading's order. The page asks that reading once, when it is drawn, beside the log's commands, and not again when a filter changes or more is loaded. A choice sends `actor_type` and, for a staff member or an agent, `actor_id`. While the reading is on its way, and when it fails, the filter holds "All" alone and the log works without it: no alert is shown for it. That is how **Action** behaves, and the filter is named as the column is.
- **From** and **To**, each a day. A day sends `from_day` or `to_day`; an empty field sends nothing. What a field holds is sent only when it is a day, by `isDay` of `web/src/today.ts`. The fields have the height of the two lists beside them (look rule 15).
- The list is asked with the parameters in this order: `limit`, `outcome`, `command_name`, `actor_type`, `actor_id`, `from_day`, `to_day`, `cursor`. So a request with none of the new filters is the request of today, to the letter.
- With no entry under the filters the page says what it says today, "No activity yet", and the filters stay.

**The file: what is `b1`'s, used as it is.** `csvBytes` of `web/src/csv.ts` writes the bytes, with its four kinds of cell and its makers `text`, `amount`, `day` and `NOTHING`. `saveFile` of `web/src/download.ts` hands them over. The rows are made in `web/src/pages/reportCsv.ts`, as a `CsvTable`. The row of the button is `div.table-tools`, with `b1`'s two rules for it and no rule more, and the button reads "Download CSV". No endpoint makes a file (monthly list rule 4). None of `csv.ts`, `download.ts` and `DownloadCsv.tsx` is changed.

**What is not `b1`'s.** `DownloadCsv` makes a file at once, from the answer its page holds, and asks the server nothing. A page of the log holds fifty entries, and a file holds every entry the filters select, so the log's button asks for them first. It is drawn by a small component of the Audit log's own file, with the same row, the same class and the same words, and a test holds the words to `DownloadCsv`'s. The file's name is not `csvName`'s, which names an association, a report and a month: the log is the company's.

- The row stands under the two lines and above the table's card. It is there when the list is drawn with at least one entry. It is not there while the page loads, when it failed, and with no entry.
- A press asks the list's own reading, `GET /api/audit`, with the filters as they stand and `limit=200`, page after page by the cursor, each request sent when the one before is answered, until a page comes with no cursor. So the file holds every entry the filters select and not only those the page has loaded, in the log's order, newest first.
- **A file holds at most 10,000 entries.** The number is `MAX_LOG_FILE_ENTRIES` of `web/src/pages/reportCsv.ts`, fifty requests of 200, and it is the page's to hold: the log's reading is paged and holds a request to 200 entries (`server/audit/api.py:112`), and it is not changed. `b1`'s limit is another kind, the server's own on one statement, `MAX_REPORT_LINES`, which is the same number. Where the fiftieth page still has a cursor, no file is made, and a line stands in the row: "These filters select more than 10,000 entries, and a file holds no more. Choose an actor or days, and download again." A part of the log is never handed over as if it were whole.
- While the entries are asked for, the button is disabled and a line reads "Making the file…". Where a request fails, the writer refuses a cell, or an entry holds a time that is no time, the line reads "Could not make the file.", `b1`'s words, and nothing is handed over.
- A press changes nothing else on the page: the list, the filters and what was loaded stay.
- Nothing is sent after the page is left: where a person goes to another page while the entries are asked for, the request that is out is the last, and no file is handed over (N1-32).

**What a file holds.** One row for each entry, under a header row. The rows are made by `auditLogCsv(entries)` of `web/src/pages/reportCsv.ts`, from the answers and from nothing drawn. A file is data (monthly list rule 4): an amount goes in as cents and a day as stored, and no cell holds a sentence a page wrote for a person. So an entry's thing is not written as the page words it, "Record a bill · Gonzalez, King and Dodson · DEMO-0001 · 1,250.00": the file holds the thing `u5` gives an entry, each of its values in a column of its own.

| Column | The cell |
|---|---|
| Time (UTC) | a text: the time to the second, as `utcTitle` of `web/src/times.tsx` writes it, `2026-12-01 17:03:11 UTC`. It is the text the page shows over a time |
| Actor | a text: `actor_label` |
| Actor email | a text: `actor_email`, also where it is the label itself; nothing for an agent and for the system |
| Action | a text: the phrase the page shows, by `entryPhrase` |
| Command | a text: the command's name as stored |
| Outcome | a text: the outcome's words, by `OUTCOME` of `web/src/states.ts` |
| Association | a text: the association's name, or "Company", the page's word for an entry of none |
| What | a text: the words the page has for the thing's `command_name`, `name`, `name_set` and `home`, joined as the page joins them. Nothing where the thing has none of the four, and for an entry with no thing |
| Invoice number | a text: the thing's `invoice_number`, or nothing |
| Amount | an amount: the thing's `amount_cents`, or nothing. `1250.00`, with no separator |
| Day | a day: the thing's `day`, as stored, or nothing |
| Month | a text: the thing's `period`, as stored, `2025-02`, or nothing |
| Version | a text: the thing's `version`, or nothing |

- The words of **What** come from one new function of `web/src/things.tsx`, `thingNames(thing)`, which gives the parts of what `thingText` gives that are names, the first four, and is made of the same parts, so that "Home 12" and "(no subject)" are written once. `thingText`, `ThingWords` and `thingAddress` are as they are, but for the one value part 2 adds to what the first two write.
- A text that begins with `=`, `+`, `-`, `@`, a tab or a carriage return is written with one apostrophe before it, as `csvBytes` writes every text, and a sheet does not run a name, a subject or a memo as a formula. A cell that is an amount or a day is written by the writer's own rule and can hold none.
- The file holds no payload, no id, no proposal, no key, no target and no error's detail.
- It has no first column **Row**: `b1`'s files mark their totals with it, and this file holds entries alone.
- Its name is `audit-log.csv`; with a first day, `audit-log-from-2026-11-01.csv`; with a last day, `audit-log-to-2026-11-30.csv`; with both, `audit-log-2026-11-01-to-2026-11-30.csv`. `auditLogCsvName` of `reportCsv.ts` gives it. The name holds no day of today, and what this piece adds to that file reads no clock and builds no calendar object, as `web/src/csv.test.ts:275-300` asks of the whole file.

**Taking a file reads.** It sends requests the page could send and nothing else. No row is written and no audit entry of its own: the log does not say who took a file ("Known limits").

### 10. Each agent's record: one rule

`server/agents/api.py`, beside `RUN_KINDS` (`:904`; work rule 3):

- `RECORD_KINDS = (*RUN_KINDS, "close_preparation")`: the kinds of record, one for each agent, in the order of the cards. The first three are the kinds of run. The fourth is the close agent's, which has no run on the Agents page.
- `agent_records()` gives, for each kind, the name its runner gives its agent and what became of its proposals in the company, counted from the stored rows and from nothing else. It reads no audit entry, no time and no clock.

**The five counts.** A proposal is counted once, under the first of the four that applies; the fifth counts rows that have no proposal.

| Count | What it counts |
|---|---|
| `waiting` | proposals whose status is `pending`: they wait for a person. It is the product's own rule of what waits (`server/work/items.py:195-204`) |
| `as_proposed` | proposals a person carried out as they stood: status `approved`; and, for the lender questionnaire agent alone, a rejected proposal whose questionnaire was finalized with the draft's own answers (below) |
| `changed` | proposals a person carried out after a change. Null where the record cannot tell this from a rejection |
| `rejected` | proposals a person rejected: status `rejected`, and not counted under `changed` or `as_proposed` |
| `needs_person` | rows of the agent's own table whose outcome is `needs_person`: the times the agent stopped and a person was needed. Such a row has no proposal |

**What each agent's rows can tell apart.** The table is the finding the brief asked for.

| Kind | Its rows | `waiting`, `as_proposed`, `rejected`, `needs_person` | `changed` |
|---|---|---|---|
| `invoice_coding` | `invoice_coding`, each with its proposal of `record_vendor_invoice` | yes, each | **null.** A person approves a coding or rejects it. Nothing changes one |
| `questionnaire_draft` | `questionnaire_draft`, each with its proposal of `finalize_lender_questionnaire`; and the answer sheet of the same questionnaire | yes, each | **yes.** See below |
| `board_report_draft` | `board_report_draft`, each with its proposal of `make_board_packet` | yes, each | **null.** A manager who changes the report makes the packet with a call of their own and rejects the proposal. A packet names its month and no draft, so the record holds a rejected proposal either way. `rejected` holds both |
| `close_preparation` | `close_preparation`, each with the proposals its steps name | yes, each | **null.** A step is approved as it stands or rejected. Nothing changes one |

**The lender questionnaire agent, where a change is on record.** A questionnaire has one draft and at most one answer sheet, so what was drafted and what was finalized for the same questionnaire are both stored. For a draft whose proposal is `rejected`:

- with no answer sheet for its questionnaire, the proposal is `rejected`;
- with a sheet in which, for at least one question, the label, the sentence or the value is not the draft's, or which holds a question the draft lacks or lacks one it holds, the proposal is `changed`. That is the rule by which the questionnaire's own page calls an answer changed (`web/src/pages/Questionnaires.tsx:548-554`);
- with a sheet whose every answer is the draft's in those three, the proposal is `as_proposed`: what the person finalized is what was drafted. The page sends such a sheet through its second button when a document was recorded since the draft.

A sheet's sources are not compared: the command stores a figure's text with it, so they differ in form by design. A proposal that is `approved` is `as_proposed` with no comparison: the sheet came of the proposal's own payload. A proposal that is still `pending` is `waiting`, also where a sheet stands beside it.

The comparison is one function, `answers_changed(drafted, finalized)`, in that file. It reads the two lists and nothing else, and no text of an answer leaves it.

**The invoice agent, and what a person did after it stopped. This rests on `i2`'s spec.** `i2` stores, in `email_handling`, one row for an email a person finished, with its `kind`, `recorded_by_hand` or `set_aside`. So for the invoice agent, and for no other, the record holds two counts more, each of the codings whose outcome is `needs_person`:

| Count | What it counts |
|---|---|
| `then_by_hand` | those whose email has a row of `email_handling` of the kind `recorded_by_hand`: a person recorded the bill by hand |
| `then_set_aside` | those whose email has a row of the kind `set_aside`: a person set the email aside |

Both are null for the other three kinds. What is left of `needs_person` after the two still waits for a person. An email a person finished that the agent never coded has no coding and is in no count. A coding that was proposed is counted by its proposal, whatever a person did with its email beside. `i2` gives a rejected or an approved email no next step but **Finish this email**, which is offered where a bill a person recorded stands under the email's key, and which names that bill and changes nothing of the coding. Such an email then has a handling beside a proposed coding, and is in neither of the two counts. So `changed` stays null for this agent. No reason of a set-aside, no bill and no person is read: the two are counts of rows by their kind.

**The statements.** At most six name a table of an agent or `proposal`: one for the codings, by outcome, their proposal's status and their email's handling; two for the questionnaires' drafts, the counts and then the drafted and the finalized answers of those whose proposal is rejected and whose questionnaire has a sheet; one for the drafted reports; and two for the close, the proposals its steps name, by status, read from the steps' list inside one statement, and the preparations that need a person. The number is the same for one association and for thirty, and for three rows and for three hundred. The second of the questionnaires' reads rows that grow with the questionnaires finalized past a rejected draft ("Known limits").

**`GET /api/agent-records`**, new, on the agents' router: 200 `{items}`, four items in the order of `RECORD_KINDS`, each `{kind, name, waiting, as_proposed, changed, rejected, needs_person, then_by_hand, then_set_aside}`. `changed`, `then_by_hand` and `then_set_aside` are each a whole number or null; the other four are whole numbers. `name` is the runner's own name for its agent, so a card is named before its agent has run. It needs a staff session and no role, runs inside the company's fence, and writes no row and no audit entry (work rules 1 and 7).

**What the rule does not say.** It counts decisions people made. It says nothing of what a model read or did, nothing of whether a decision was right, and holds no figure of an eval (work rule 5). A proposal that no row of the four tables names, as one a test's own agent made, is in no card.

### 11. The Agents page: a card for each agent

`web/src/pages/AgentRuns.tsx`, on the list at `/agents` and not on a run's page. The page asks `GET /api/agent-records` once, after it asks the runs: the query of the records stands in the component that draws the list, under that component's query of the runs, and in no component drawn above it, so that the runs' request goes out first. Above the runs it draws:

- a heading of level 2, "What became of each agent's proposals";
- four cards side by side where there is room and one under another where there is not, in the reading's order. Each is a `section.agent-card`: the agent's name as a heading of level 3; one line on what the agent does and that a person decides; and a list of counts, each a label and a whole number;
- under the cards one line: "Counted from what this company's records hold today. A count says what people decided. It does not say how well an agent works.";
- a heading of level 2, "Runs", above the table of the runs, which is as it is, its column **Detail** among it.

**A card's line**, by its kind:

| Kind | The line |
|---|---|
| `invoice_coding` | Reads a vendor's invoice that came by email and proposes the bill. A person approves or rejects it. |
| `questionnaire_draft` | Drafts answers to a lender's questionnaire and proposes them. A person finalizes them, as drafted or with changes. |
| `board_report_draft` | Drafts the manager's report of a closed month and proposes the month's board packet with it. A manager makes the packet or rejects the draft. |
| `close_preparation` | Works out the steps that close a month and proposes each one. It is code and calls no model. An accountant or an admin approves the steps. |

**A card's counts**, in this order, with the words of `AGENT_RECORD` of `web/src/states.ts` (part 12):

| Count | Words |
|---|---|
| `waiting` | To decide |
| `as_proposed` | Carried out as proposed |
| `changed` | Carried out after a change |
| `rejected` | Rejected |
| `needs_person` | Stopped: a person was needed |
| `then_by_hand` | Then recorded by hand |
| `then_set_aside` | Then set aside |

- A count that is null has no row. The card of the invoice agent has six rows, the card of the lender questionnaire agent five, and the cards of the board report agent and of the close agent four.
- The last two rows stand under the fifth, set in from it, since they count a part of what it counts.
- A count of nothing is written `0`.
- The card of the board report agent holds one line more, under its counts: "A draft that a manager changed before making the packet is counted under Rejected. The record does not tie a packet to a draft."
- The card of the close agent holds one line more, under its counts: "The first three rows count steps, and the close of one month is several steps. The last row counts months." Its first three counts are of proposals, each a step, and its last of preparations, so that seven steps carried out beside one month that stopped are not read as seven to one.
- The card of the lender questionnaire agent can show a count under **Rejected**, though its page offers no rejection by itself: a rejected draft with no sheet comes of a call that is not the page's.
- A count is no pill: its label is plain words and its number a number. No card holds a rate, a percentage, a score, a bar, a colour of its own or a figure of an eval, and the page says nothing of what a model did.
- A kind the page does not know is drawn with its name and its counts and no line.

While the records are on their way the page draws nothing in their place. When they fail, a line stands there, "Could not load the agents' records." with **Try again**, and the runs are drawn as they are. With no item in the answer, neither heading, no card and no line is drawn, and the page reads as it reads today.

### 12. The words

Every word of this piece that names a state, a count, a role or a command stands in the one place for it.

| In | What it gains |
|---|---|
| `web/src/commands.ts` | the row `set_staff_name`, with its two phrases (part 2) |
| `web/src/states.ts` | `AGENT_RECORD`, beside `UNPAID` and `NOT_FINISHED`: the seven labels of part 11, by the names of the counts. "To decide" is taken from the table's own constant, so it is written once. They are words of a count and no state of one thing: none is in `STATES`, and none has a pill (look rule 5) |
| `web/src/states.ts` | `STAFF_ROLE`: "Admin", "Manager", "Accountant" and "Read only", by the role as stored; and `NO_NAME`, "No name set". Words with no pill |
| `web/src/things.tsx` | the thing's value `name_set`, written after its `name` (part 2); and `thingNames`, the words of a thing's names for a file (part 9) |
| `web/src/times.tsx` | nothing: the file's time is `utcTitle`, which is there |

No page of this piece writes one of those words itself. The page's other words, a heading, a line, a button, a refusal, are written in the page, as every page writes its own.

### 13. Small windows, paper and photographs

- **390 by 844.** The Staff page, also with its form open, the Audit log with its five filters, its two lines and the row of its button, and the Agents page with its cards have a document no wider than the window. The cards stand one under another. The filters wrap. Each table scrolls inside its card. The row of the side navigation holds nine links and still opens with the marked link wholly in view, with the counts drawn.
- **Paper.** The Staff page's table is in a card that scrolls, and so is no card on paper by the rule that exists. Its buttons and its form are not printed. An agent's card does not scroll, so it is named in the block for paper, with no ground, border, corners or shadow there (look rule 7). The row of the button "Download CSV" is not printed, by the rule it has.
- **The style sheet.** Every rule this piece adds writes no colour and adds no value to the first block. None begins with `.bank-page` or `.statements-page`, none names a class the four digests of `web/src/styles.test.ts` hold, none names `.table-tools` or another class of the monthly list (`:1878-1909`), and none changes a rule every page shares. No new selector scrolls sideways.
- **Photographs.** `web/e2e/zz-look.spec.ts` takes six more, `80` to `85`, in a test of its own after the tests of the pieces before it and before its last (`:1869`), in the zone that file sets, signed in as the admin, sending nothing but the sign-in. `i2` has `68` to `71` and `w1` keeps `72` to `79`:
  - `80-staff`: the Staff page of the world;
  - `81-staff-name-form`: the same, with the form open on the row of `readonly@example.com`;
  - `82-audit-log-actor`: the Audit log of the world with **Actor** on "Dana Whitcombe";
  - `83-agents-records`: the Agents page of the world, the four cards above the runs;
  - `84-agents-records-small`: the same at 390 by 844;
  - `85-staff-small`: the Staff page at 390 by 844.

  Every earlier photograph of a staff page shows the changes too: the name at the foot of the side navigation and the ninth link. `27-links-end` keeps its name and its place, the Audit log at 390 by 844: the row there now stands one link short of its end, and goes on both ways. The row at its end, with nothing more to the right, is in `85-staff-small`.

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file. Each quoted fragment stands once in the file on `main` at `fe54147`. Where `i2` or `w1` adds after the same sentence, the amendments stand side by side.

1. "The shell of the staff's screens", item 1 (`:111`). After "The other two have no `aria-current`." add: " `span.who` holds the signed-in person's label, the name where one is set and the email where none is, and the side navigation has a ninth link, **Staff**, to `/staff`, after **Audit log**, with no count (amended 2026-11-29 by `docs/specs/n1-names-and-records.md`)."
2. The table of parts. Before the row that begins "| The tabs of the statements |" (`:129`) add the row: "| A card of counts | the head is a name; under it one line and a list of counts, each a label in `--muted` and a whole number in `--ink`. It holds no pill, no rate and no colour of its own (amended 2026-11-29 by `docs/specs/n1-names-and-records.md`) |" and the row: "| An address under a label | in the Audit log's column **Actor** alone: the staff member's label, and under it the email address on one line, 12px in `--muted`, as a command's name stands under its phrase. A person with no name is shown by the address once. No other page shows an address beside a label (amended 2026-11-29 by `docs/specs/n1-names-and-records.md`) |"
3. The table of pills. Before the row "| Anywhere | any other state | grey |" (`:200`) add the rows:
   - "| Agents, an agent's card | a count's label: To decide, Carried out as proposed, Carried out after a change, Rejected, Stopped: a person was needed, Then recorded by hand, Then set aside | none: the words of a count, and no state of one thing |"
   - "| Staff | a role: Admin, Manager, Accountant, Read only; and No name set | none: plain words |"
4. "Small windows and print". After the bullet that begins "At 390 by 844 the check register, the general ledger and the Board packets page with its list" (`:215`) add a bullet: "At 390 by 844 the Staff page, also with its form open, the Audit log with its five filters and the Agents page with its cards, which stand one under another, have a document no wider than the window, and the row of the side links holds nine links (amended 2026-11-29 by `docs/specs/n1-names-and-records.md`)."
5. "Photographs of the look". At the end of the paragraph that begins "More photographs came with later pieces." (`:232`), after "and `03`, `06` and `07` show its changes (amended by `docs/specs/b1-the-boards-monthly-list.md`)." add: " Names and records has `zz-look.spec.ts` write `80` to `85`, and every photograph of a staff page shows the person's name in the side navigation and the link **Staff** (amended 2026-11-29 by `docs/specs/n1-names-and-records.md`)."

No value is added to the first block of the style sheet and no pair to the pairs.

### Text proposed for `CLAUDE.md`

The build does not change `CLAUDE.md`. It records this text in its progress file, brought up to what was built.

**A section, "Name rules":**

1. A staff member has one name or none, on the staff member's own row. Only `set_staff_name` sets it: an admin for anyone of the company, and each person for themself. `server/accounts/bootstrap.py` still makes a staff member with no name.
2. A person's label has one rule, `staff_label` of `server/audit/api.py`: the name where one is set, and the email where none is. `staff_labels` reads it for many people with one statement, and `actor_labels` calls it. Whoever sends a staff member to a page sends that label, reached through the module when the reading is asked. No page works a label out, and an order by label is worked out after the labels are.
3. A staff member's email is sent where a login is the subject: by sign-in, `GET /api/me` and `GET /api/staff`, as the thing of an entry of `create_staff` and of `set_staff_name`, and as `actor_email` of an entry of the Audit log. An entry's `payload` holds what was stored, an address among it for `bootstrap_company` and `create_staff`, and no page shows a payload. A bill's and a reconciliation's `by` still hold an address, in the shape a packet saved, and no page shows it. `BillActorOut` gains no name: it types what a saved packet answers.
4. The log never rests on a name. In the Audit log and in its file an entry of a staff member shows the label and the email address. Everywhere else the label stands alone.
5. The rules of a name have one place, `server/accounts/names.py`. A name is stored in one form, by `shape_name`: NFKC, no white space at its ends, each run of white space inside it one space, no `@` and no character that is not drawn. Beside it the row holds the name folded by `fold_name`, unique among the company's staff. The folded name is none of `ACTOR_WORDS`, the words a page or the log says of an actor, none of `RUNNER_AGENT_NAMES`, and not the name of an agent of the company. Whoever adds a word a page says of an actor, or a runner with an agent of its own, adds it there and in a migration's check; tests hold the two tuples to the pages and to the runners.
6. The database holds what a constraint can: the form, one class of characters that are never stored, the ten words on the folded column and the uniqueness. The class is written in escapes alone, and so are `server/accounts/names.py` and the tests of both; a test holds the class to that module, character by character, and whoever adds a character to one adds it to the other, in a new migration. That the folded column is the fold of the name, and the clash with an agent's name, are the command's alone. Nothing but the command writes a name.
7. The rules stop a name that reads as another actor by case, by width, by white space, by a character that is not drawn, by the pages' own words and by the runners' names. A look-alike letter of another script is not stopped. Where a label stands alone, as under **Posted by**, in the general ledger's file and in a run's trail, a look-alike can still be read as another person.
8. An entry of `set_staff_name` names the person by the email address and shows the name that call set, in a thing's `name_set`. So the log shows every name a person has had. A page shows a person by the label of the day it is read, on every entry, old or new.
9. A press that sets a name is its own call: its key holds the person, the name sent, the name the page held as current and the replays the page has met. An answer that holds an `audit_id` the page has had is a replay, and the page says that nothing was changed. What the page knows of answers and replays lives outside its component, beside the memory of `keyFor`, for as long as the document is open.
10. The world's names are made up, written for this project, in `server/world/staff_names.py`. One staff member of the world has none, on purpose.

**Packet rule 3**, in the place of its second and third sentences: "The management company's name and the maker's label, the name where one is set and the email where none is, are read when the packet is opened: a maker who is given a name reads by it on every packet they made, and the Audit log shows what they were called before. Whoever adds a way to rename a company or to change a staff member's email saves the old one with the packet. What a packet's content saved of a person, the reconciler's email among it, is shown as it was saved."

**A section, "Audit log rules":**

1. An entry is never changed or deleted, and the page says so, in a line under its filters. Nothing stands between the page's title and the row of its filters.
2. The log is filtered by outcome, by action, by actor and by day. A day is a day of UTC, from its first moment to its last, and the page says so. The reading reads no clock. The actors the filter offers are those the log holds, as its commands are.
3. A file of the log is made in the page, from the list's own reading asked again with the filters as they stand. It holds, for each entry, the time in UTC, the actor's label and email address, the phrase, the command's name, the outcome, the association and the thing, each value of the thing in a column of its own, and no payload.
4. A file holds at most 10,000 entries, a number the page holds. Past that the page says so and hands nothing over: a part of the log is never given as the whole.
5. Taking a file reads. It writes no row and no audit entry.

**Monthly list rule 4**, for "A table's rows for a file are made in `web/src/pages/reportCsv.ts` from the answer the page holds.": "A table's rows for a file are made in `web/src/pages/reportCsv.ts`, from the answer the page holds, and for the Audit log from the answers the page asks for when the button is pressed, since a page of the log is not the log."

**Work rule 2**, after "and the label of an audit entry's actor is in `server/audit/api.py`": ", with the label of a staff member, `staff_label`, beside it".

**Work rule 3**, a sentence more: "An agent's record on the Agents page is one more name in `RECORD_KINDS` of `server/agents/api.py`, with the rule of its counts there, its line in `web/src/pages/AgentRuns.tsx` and its words taken from `web/src/states.ts`. A count the stored rows cannot tell apart is null and is not shown."

**Work rule 5**, a sentence more: "An agent's card counts what people decided, from stored rows alone. It holds no rate, no percentage, no score and no figure of an eval."

**Work rule 4**, a sentence more, after "which the page words in `web/src/things.tsx`": "A thing holds `name_set`, the name a call gave a staff member, for that one command, and null for every other."

**Work rule 6**, three sentences more: "The log's actors are three statements, and one pass over the company's entries until the log has an index on the actor. The log's list reads the addresses of a page's staff with one statement of its own. The agents' records ask the same number of times whatever the associations and the rows."

**Look rule 4**, for "beside **Work**, **Invoice inbox** and **Lender questionnaires**. Both read.": the same, and after it: "The side navigation has nine places. The ninth is **Staff**, which has no count, and the foot of the navigation shows the signed-in person's label."

**Hosting rule 4**, after the commands of the pieces before it: ", then the two commands of `scripts/check_staff_names.sh`, the staff's names".

**Two rows of the table of targets:**

| Target | What it does |
|---|---|
| `make staff-names SEED=1 SCALE=full` | Runs `make build`, then writes `staff-names.jsonl` beside `world.json`: a made-up name for each staff member of the world but one. It reads `world.json` and does not change it, and fails at full scale unless the file has the hash pinned in the code. |
| `make load-staff-names SEED=1 SCALE=full` | Runs `make build`, then sets each name of `staff-names.jsonl` in the development database with `set_staff_name`, as the system actor, for the company `make load-world` made, and writes `staff-names-report.json` beside it. Running it again executes nothing. |

**In the row `make check`:** after "then `scripts/check_vendor_records.sh`," add "then `scripts/check_staff_names.sh`,". After the sentence on `scripts/check_vendor_records.sh` add: "`scripts/check_staff_names.sh` runs after it and before the browser tests, and is given no number either: it writes the staff's names beside the world, which fails unless the file is the pinned one, sets each through the action layer, and verifies them in the database after a first and a second load, which must execute no command." For "follow the eight links of the side navigation": nine. The count of the files named `zz-…` rises by one and the count of the photographs by six, from what the row then holds, and to what those files do add: "read the staff of the world by their names and one by an email address, the Audit log by one actor and by a day, take the log away as a file and hold its bytes, and read the four agents' records against what the earlier files did". To what the stack is left with add: "and nine of the ten staff named".

**In the row `make check-prod`:** after ", and the vendors' records with `verify_vendor_records`" add ", and the staff's names with `verify_staff_names`", and to what it reads in the database "that nine staff members hold a name and the read-only member none".

**The paragraph of the current specs**, after the sentence on `docs/specs/b1-the-boards-monthly-list.md`, or after the last sentence a piece before this one added: "Names, the log as a file and each agent's record are `docs/specs/n1-names-and-records.md`: a staff member's name, shown wherever an email address stood; the Audit log by actor and by day, and as a file; and on the Agents page what became of each agent's proposals."

**The sentence on `load_demo --steps`**, one clause more, with the number the demo then has before this piece's two: "and `--steps 62` what it held before it gained its staff's names".

### Where this piece meets the others

- **`i2`, a next step in the inbox, is built before this piece.** This piece takes from its spec, and from nothing built:
  - its table `email_handling` and the two kinds of a row, for the two counts of the invoice agent's card (part 10);
  - the person of a handling, whom its reading of one email and its run's last step send by email: with this piece both send the label (part 3), and its page and the Agents page write what they are sent;
  - its three commands, which stand in the table of phrases and in `RULES` before this piece's one;
  - its own browser run, the last line of `make check`, which a manager makes: its file `web/e2e-inbox/inbox-by-hand.spec.ts` holds a finished email, a posted entry and three entries of the log to the manager, and with this piece to the manager's name, with the address under it in the log (rule 4);
  - what it adds to the tests' fixture: a second email in each company, which the admin set aside. That email has no coding, so it is in no count of the invoice agent's card, and the fixture's admin has a handling before a test of this piece makes one. A new test counts what the fixture holds from the fixture and writes no number of its commands or entries, since `i2` moves them and `w1` moves them again.

  Two sentences of this spec lean on `i2`'s **Finish this email** (its parts 1 and 8): an approved or a rejected email is offered that button where a bill a person recorded stands under its key, and a press writes a handling of `recorded_by_hand`. Part 10 counts a proposed coding by its proposal, so the cards' counts are as written.

  This piece changes none of `i2`'s tables, commands, states or rules, and nothing of the inbox's page. If `i2` is built otherwise than its spec says in one of the four, the builder stops at that place and reports. Its spec does not say in which file the person of a handling is read. This spec takes it to be `server/agents/api.py`, where the reading of an email and the steps of a run stand. If it is `server/agents/handling.py`, which this piece's list leaves alone, the builder stops and reports before changing it.
- **`w1`, when it is due, is built beside this piece**, from the same `main`, and may be merged before it or after it.
  - **What this piece leaves alone.** A bill's due day and everything under `server/ledger/` but one test and the words of one comment; the four fields of a questionnaire, the element that shows two of them on an opened questionnaire, `dl.questionnaire-return`, the head of a questionnaire, its readings' order and the form that takes one in; the Bills page, Work and the inbox's form; `server/conftest.py`; `web/src/dates.ts`.
  - **What `w1` leaves alone.** `server/accounts/`, `server/audit/api.py`, `server/packets/`; the shell and `web/src/App.tsx`; the Audit log's page, the Agents page, the Staff page, the packets' pages; `web/src/pages/reportCsv.ts` and `web/src/things.tsx`. Its lender's contact is a lender's person and no staff member, and takes no label. The entries of its command read by the actor's label with no line of its own.
  - **What the second of the two to merge joins, file by file.**
    - `web/openapi.json`, `web/src/api/schema.d.ts`: `make types` again.
    - `server/agents/api.py`: `w1` changes the questionnaires' two readings, their order and the answer of `GET /api/bill-options`; this piece changes who finalized, who decided, and adds the records. No line is both's.
    - `server/audit/things.py`, `server/work/tests/test_things.py`: one rule each in `RULES`, and one entry each in the test of every command. This piece also changes the reader of the staff, gives a thing one value, and changes one comment and one sentence of the docstring.
    - `server/world/demo.py`, `load_demo.py`, and the seven tests that count the demo's steps: `w1`'s one step and then this piece's two, so 64 in all; each test's number, its sum of the commands a whole load executes and its lines of the last steps hold both. Where this piece is merged first its two are the 62nd and the 63rd, `w1`'s is the 64th, and `w1` brings its numbers to that: a step that a hosted copy has run is not moved.
    - `Makefile`: `w1` adds a line at the end of `check`, and this piece one before the first run of the browser. Both stand, and neither moves the other's: `web/src/closeDeskFiles.test.ts` and `i2`'s `web/src/inboxFiles.test.ts` hold the end of the recipe, with `w1`'s line, and this piece's line stands before what they hold.
    - `scripts/check_prod.sh`: `w1` widens the reading of the questionnaires, and this piece adds a verify line and the count of the names.
    - `docs/hosting/railway.md`: the number of steps, the paragraph on what the demo gained, and a line of the walk each.
    - `web/src/commands.ts`, `commands.test.ts`, `web/src/api/commands.typecheck.ts`, and the counts of commands in `web/src/words.test.tsx` and `web/src/pages/AuditLog.test.tsx`: one command each, and each count holds both. The counts of `words.test.tsx` (`:110`, `:158`, `:198`, `:241`, `:254`, `:257`) are the same lines in both pieces.
    - `web/src/states.ts`, `states.test.ts`: `w1` adds one state in a table of `STATES` and one function, and this piece three constants of words outside the table. The count of the states is `w1`'s to move. The words the scan looks for (`states.test.ts:379-381`) are the same lines in both: they gain `w1`'s "Overdue" and this piece's seven.
    - `web/src/pages/Questionnaires.tsx` and its test: `w1` changes the list's first cell and the form, and adds an element of its own beside the head of an opened questionnaire, `dl.questionnaire-return`, which stands outside the head and outside the answer sheet and is on no paper. The head and the sheet are as they are. This piece changes the one line of an answer sheet that says who finalized, and in the test the helper's label and the sheets' `by`. No line is both's.
    - `server/ledger/api.py`: `w1` changes the bills' list and its types; this piece the words of one comment, on `posted_by` (`:1194-1195`), and no code.
    - `server/work/tests/support.py`: `w1` gives the helper `item` a `due` (`:99-119`); this piece gives the helper `thing` a `name_set` (`:138-153`). No line is both's.
    - The Audit log's file, which this piece adds to `web/src/pages/reportCsv.ts`: with both pieces merged, an entry of `w1`'s command `record_vendor_bill_due_day` goes into it with the thing its rule gives, the vendor's name under **What**, the invoice number, the amount, and the due day under **Day**. That is this file's wording and no claim of `w1`'s; `w1` changes nothing of it.
    - `web/src/names.test.ts`, this piece's: `w1` has `Questionnaires.tsx` read the address of a lender's contact, so that file joins the list of the files that may read `.email` of a person. Whoever merges second adds it.
    - `server/agents/tests/test_lender_api.py`: `w1` adds names to an item and to a questionnaire it writes out; this piece changes the key of `finalized_by` at other lines.
    - `web/src/pages/Bills.test.tsx`: `w1` changes the summary's request, the bills it draws from and the other lines its rule 4 names; this piece gives the helper `staff` a label. `web/src/pills.test.tsx`: `w1` adds the lines that fix the day and the names of a bill and of a summary; this piece adds a route. `web/src/pages/Work.test.tsx`: `w1` gives `item` a `due` and the file a fixed day; this piece changes a count of links (`:766`, `:782`).
    - `web/e2e/lender-questionnaire.spec.ts`: `w1` adds a person's presses, what is read after them and one thing more that is not printed; this piece changes one line (`:176`). `web/e2e/zz-work.spec.ts`, `zz-rows.spec.ts` and `zz-words.spec.ts`: `w1` changes the third cell of a line of bills and the figures of Bills (`zz-work.spec.ts:155-160`, `zz-rows.spec.ts:193-198`, `zz-words.spec.ts:393-404`, `:565-569`); this piece a manager's label and the links of the side navigation, on other lines.
    - `i2`'s `web/e2e-inbox/inbox-by-hand.spec.ts`: `w1` fills **Due** and holds its command and the bill's row; this piece holds the manager by name.
    - The tests' fixture: `w1` adds a command to `build_company`, after `i2`'s three. This piece's new tests write no number of the fixture's commands or entries.
    - `server/ledger/tests/test_registry.py`: `w1` adds a command to the ledger's tables; this piece a package to the list at its end.
    - `web/src/styles.css`, `web/src/styles.test.ts` and `web/src/pills.test.tsx`: each adds rules and tests for its own pages. `web/src/look.test.tsx` is `w1`'s alone: this piece changes no line of it.
    - `web/e2e/zz-look.spec.ts`: `w1` has `72` to `79` and this piece `80` to `85`, each in a test of its own before the last, `w1`'s first, so that `NAMES` runs in order.
    - `docs/specs/d1-look-of-the-screens.md` and `CLAUDE.md`: the amendments and the proposed text stand side by side.
- **`u3`, one shared set of words.** It left every person as an email address and said that a name is a piece of its own. This piece takes its tables as they are: a command's phrase, a state's words, a time in the reader's zone with the UTC value over it.
- **`u4`, what waits comes first.** It left the Agents page to this piece: "Piece 9 owns an overview of each agent." Its rule that a form stands behind a button (look rule 14) is how the Staff page's form opens.
- **`u5`, rows that name the thing.** Its thing, its column **What**, its reading of the log's commands and the shell's counts are as they are. This piece adds to each and redoes none: a rule, a reader's value and one value of a thing, `name_set`, in `things.py`; that value written and one function in `things.tsx`; one name of an item, `actor_email`; three filters beside its **Action**, a second small reading asked once beside its one, the thing's values as columns of the file, and a ninth link that has no count. The tests that write a whole thing or a whole item out, five places in four files, gain the new name (rule 4). Its reading of the log's commands and this piece's of the log's actors are alike on purpose: each is one pass over the log, asked once.
- **`b1`, the board's monthly list.** `web/src/csv.ts`, `web/src/download.ts` and `web/src/pages/DownloadCsv.tsx` are used or left as they are (part 9). `web/src/pages/reportCsv.ts` gains one function for the log's rows, one for its name and one constant, and no line it has changes. Its general ledger and that ledger's file show **Posted by** as `actor_labels` gives it, and so show names with no change.
- **`v2`, vendor records.** It gives the pattern of this piece's file beside the world. Its script stands before this piece's in `make check`, its two steps before this piece's two, and its line of `scripts/check_prod.sh` before this piece's. `isDay` of its `web/src/today.ts` is what the day fields ask.
- **`m3-2`, the board packet.** Packet rule 2 holds: no content changes, no shape of a statement, no table of `statementTables.tsx`. Packet rule 3 is read as part 3 says. `BoardPacket.tsx` changes in two calls, the maker's and the reconciler's.
- **`m2-2` and `c1`.** A run, its steps and its trail are as they are. A step still carries values and no sentence (work rule 4), and the page still words it.
- **`m4-5-1`, the close desk.** Its browser file runs after this piece's script and reads no label. Its seven steps are seven proposals of the close agent's card: they wait before its file runs and are carried out as proposed after it.
- **`m3-1`, the portal.** An owner is no staff member. Nothing under `server/portal/` or `web/src/portal/` changes, an owner's page shows an owner's name as it does, and the three new readings need a staff session, so an owner's session opens none of them (portal rule 2).
- **`g1`.** The new server tests commit nothing, start no thread and carry no `serial` mark ("Testing Plan").
- **`h1` and `h2`.** The demo gains two steps at its end. On the hosted copy every visitor signs in as one of the made-up staff, so a visitor can change a name every other visitor sees ("Known limits").

### What the founder should see

The names are those of the table of part 6. The counts of the cards follow from what the scripts and the browser files of `make check` do, read in their sources and in `i2`'s spec, and were not run: the build finds them (N1-43) and stops and reports if one differs.

After `make check`, signed in as `admin@example.com`:

- **The side navigation** reads "Morgan Ellery" at its foot, and has a ninth link, **Staff**, with no count.
- **Staff**: ten rows, in this order: Dana Whitcombe, Grace Okonkwo, Mei-Ling Zhao, Morgan Ellery, Owen Halvorsen, Priya Venkat, Rafael Ibarrola, then "No name set" with `readonly@example.com`, then Tessa Lindgren and Tomas Villaseca. Each row has its email and its role. As the admin, every row has a button. "Set a name" on the row of `readonly@example.com` opens the form; "Cancel" sends nothing. Signed in as `manager1@example.com`, the one button is on the row of Dana Whitcombe.
- **Board packets** of Taylor Homeowners Association: three packets of February 2025, each **By** "Dana Whitcombe". A packet's cover reads "Prepared on", the day, "by Dana Whitcombe". Its bank accounts read "Reconciled on", the day, "by The system", as today.
- **Lender questionnaires**: the finalized one reads "Finalized", the day, "by Dana Whitcombe".
- **Agents**, the list: under **Detail**, "Approved by Dana Whitcombe on" a day, "Finalized by Dana Whitcombe on" a day and "Rejected by Dana Whitcombe on" a day. The run of the email "Invoice DEMO-0001" holds the same words in its step, and in its trail "Dana Whitcombe" twice, "Invoice agent" and "system". The two emails `i2`'s file finished read "Set aside by Dana Whitcombe on" a day and "Recorded by hand by Dana Whitcombe on" a day, and so does each of them, opened in the inbox.
- **Audit log**: the title, then the five filters, and under them the line that an entry is never changed or deleted and the line on days and times. A row of a staff member holds, under **Actor**, the name and under it the address, small and quiet; a row of an agent or of the system holds one line. **Actor**, the filter, lists the staff who have an entry, by name, then the agents, then "system". With "Dana Whitcombe" chosen, every row's **Actor** is that name with `manager1@example.com` under it. With **Action** on "Change a staff member's name", nine rows of the system, each with an address and the name it was given under **What**, as "manager1@example.com · Dana Whitcombe". With **From** and **To** on a day of 2020, "No activity yet". "Download CSV" with "Dana Whitcombe" chosen saves `audit-log.csv`: a header row of thirteen columns and one row for each entry the page lists when everything is loaded, with times such as `2026-12-01 17:03:11 UTC`, `manager1@example.com` under **Actor email**, the bill `DEMO-0001` with `1250.00` under **Amount**, and a packet's month as `2025-02`.
- **Agents**, above the runs, four cards:

  | Card | To decide | Carried out as proposed | Carried out after a change | Rejected | Stopped: a person was needed | Then recorded by hand | Then set aside |
  |---|---|---|---|---|---|---|---|
  | Invoice agent | 0 | 1 | no row | 0 | 2 | 1 | 1 |
  | Lender questionnaire agent | 0 | 0 | 1 | 0 | 0 | no row | no row |
  | Board report agent | 0 | 0 | no row | 1 | 0 | no row | no row |
  | Close agent | 0 | 7 | no row | 0 | 0 | no row | no row |

  The manager approved the coding of one email. Two emails needed a person, and in `i2`'s own file the manager set one aside and recorded the bill of the other by hand. The manager changed one answer and finalized, so the questionnaire's draft was carried out after a change. The manager changed January's report and made the packet, which the record holds as a rejected draft: the card's own line says so. The accountant approved the seven steps of the close. When the browser files of `web/e2e/` run, before the close desk's script and before `i2`'s file, the close agent's card holds four zeros and the invoice agent's last two rows two zeros.
- As an admin, on a copy to be thrown away: "Change the name" on a row, a new name, "Save the name". The page says "Name saved.", and the Audit log's first row reads "Changed a staff member's name", with the person's address and the new name under **What**. A name another person has, in any case and with two spaces in it, is refused in words; so are "The System" and "Invoice agent". `verify_staff_names` then fails on that database, as it should.
- Photographs `80` to `85` are in `var/look/`.

On the hosted demo, after the first release that carries this piece: the same names, and the cards read, until a visitor decides something, Invoice agent 1 to decide and 2 stopped, with 0 and 0 under them; Lender questionnaire agent 1 to decide; Board report agent 2 to decide; Close agent 7 to decide. They are the eleven proposals `make check-prod` counts.

## Acceptance Criteria

Each is a test that runs in `make check`, but for N1-20, which is the other gate, and for the last clause of N1-46, which is read and not tested. No test calls a model. Every name a test sets is made up, and every address is at `example.com`. A test that needs a person with a name sets it by the command: the fixture gives nobody one.

The name and its command.

- **N1-1.** The two columns, and what the database refuses. A staff member made by `create_staff` has no name and no folded name. By raw SQL as the app role, inside the company's fence, with the folded column set to what `fold_name` gives, each of these is refused: an empty name; one of 101 characters; one with a space at an end; one with two spaces together; one that holds `@`; one that is not in NFKC, as a name with a no-break space and one in full-width letters; one that holds a character of the migration's class, tried for every character the class lists alone and for the two ends of each of its ranges, each in a name of its own, U+0009, U+00AD, U+1680, U+200B, U+202E, U+FE0F, U+FEFF, U+E000, U+16FE4 and U+E0001 among them; `System`, `the system`, `An Agent`, `STAFF`, `A staff member` and `Invoice agent`, each refused by the check on the folded column; a name with no folded name, and a folded name with no name; a folded name that is one of the ten words under a name that is not; and a second staff member of one company given the folded name another holds. Two companies may each hold a person of one name. A name of 100 characters is stored, and so is a name with an accent, a hyphen and an apostrophe. Test: `server/accounts/tests/test_staff_name.py::test_what_the_database_holds_of_a_name`.
- **N1-2.** One form, and one fold. `shape_name` gives "Dana Whitcombe" for that name with a tab before it, three spaces, a no-break space or a line break between its words, and a space after it; it gives the letters for a name in full-width letters. It raises, with the rule's own name, for a text of spaces alone, for 101 characters after shaping and not for 101 before it that shape to 100, for `@` and for the full-width at sign, U+FF20, and for a name that holds any one character of each of the five categories and of `UNDRAWN_OTHERS`, tried one by one. `fold_name` is handed each text as typed, not shaped first, and gives one text for a name in capitals, in small letters and in full-width letters; folding a folded name changes nothing, for every name the test tries, a name with a sharp s, U+00DF, and one in Greek among them. `RUNNER_AGENT_NAMES` is the four runners' `AGENT_NAME`, read from their modules by the test. Every word of `ACTOR_WORDS` is its own fold. The migration's list of ten words is `ACTOR_WORDS` and the folds of `RUNNER_AGENT_NAMES`, read from the migration's text. The module imports nothing of the project. **The class and the code.** The test reads the class of the check from the migration's text, as escapes and hyphens and nothing else, and holds that every character of every one of its ranges, tried one by one, is a character `never_stored` says is never stored; and that every character from U+0001 to U+10FFFF whose category is control, format or private use, or which is in `UNDRAWN_OTHERS`, or which is white space NFKC leaves, but for U+0020, is in the class. U+16FE4 is in both. **ASCII alone.** Read as bytes, `server/accounts/migrations/0003_staff_name.py`, `server/accounts/names.py` and the three test files `test_names.py`, `test_staff_name.py` and `test_name_guards.py` hold no byte above 127: a character one of them needs is written as an escape. Test: `server/accounts/tests/test_names.py`.
- **N1-3.** The command sets, changes and removes a name. For a staff member with none: a call by the admin ends `executed`, and the row holds the name and its fold; a second name replaces both; `name` null removes both; a call that matches what is stored ends `executed` and changes nothing; a name given with a space before and after and two between its words is stored, answered and written to the log in its one form. Each call writes one audit entry with the staff member's id and the shaped name in its payload, and no other row of any table changes. The same call under the same key is a replay and writes nothing. A scan of the server's sources finds `name_folded` set in the command's module alone: the model names the field, and no other file of the server outside the tests and the migration names it. Test: `test_the_command_sets_changes_and_removes_a_name`.
- **N1-4.** Who may set a name. The admin sets a name for each of the four roles' members: `executed`. A manager, an accountant and a read-only member each set their own: `executed`. Each of those three, naming another person, ends `denied_permission` with `forbidden`, and no name changes. A staff member who is not active ends `denied_permission`. The system actor ends `executed` for anyone. An agent's call ends `proposed` at the default level and no name changes; `set_autonomy_level` with `auto` ends `validation_error`; with a stored row of `auto` written by raw SQL the agent's call still ends `proposed`. The admin approves the proposal and the name is set. A manager approves a proposal that names another person: the approval ends `denied_permission`, the proposal stays pending and no name changes. Test: `test_who_may_set_a_name`.
- **N1-5.** Payload rules, and the handler's four codes. Each of these ends `validation_error`, with the field and the rule's type and no value, and stores nothing but the one audit entry: an empty name and one of spaces alone (`name_empty`); one of 101 characters (`name_too_long`); one that holds `@` (`name_has_at`); one that holds U+007F, U+200B or U+FE0F (`name_not_drawn`); a payload with no `name`; a field that is not the command's. A name with a tab or a line break inside it is carried out, with one space there. Each of these ends with its own code and changes no name: the name another staff member holds (`name_taken`); the name of an agent of the company (`name_of_agent`); a runner's name whose agent the company does not hold yet (`name_kept_for_agent`); a word of `ACTOR_WORDS` (`name_reserved`). A person's own name sent again, in another case, ends `executed`. With the handler's check put aside in the test, a clash of two staff members ends `duplicate` and no name changes: the index parts them. Over HTTP the first group answers 422 and each code of the handler 409. Test: `test_payload_rules_and_the_handlers_codes`.
- **N1-6.** A name in one form, and what it cannot be. On a company whose manager is named "Dana Whitcombe" and which holds an agent "Alder Agent", the admin tries to give another person each of these, and each is refused with the code written beside it and sets nothing. Four ways a name can read as another actor, and a look-alike of each:
  - two spaces inside, "Dana  Whitcombe": `name_taken`. Its look-alikes, a no-break space and an em space between the words, and the name in capitals: `name_taken`;
  - a character that is not drawn, `sys` + U+200B + `tem` and "Dana" + U+2060 + " Whitcombe", and each with U+202E and with U+FEFF: `validation_error`. Their look-alikes, a soft hyphen U+00AD, a variation selector U+FE0F and the filler U+16FE4 in the same places: `validation_error`;
  - a word a page says of an actor, "the system", "an agent", "The system", "An agent", "A staff member", "system", "agent" and "staff": `name_reserved`. Their look-alikes, "THE SYSTEM", "the  system" and "system" in full-width letters: `name_reserved`;
  - a runner's name before that agent has run in the company, each of the four: `name_kept_for_agent`. Their look-alikes, "invoice agent", "INVOICE  AGENT" and "Invoice agent" in full-width letters: `name_kept_for_agent`. After the invoice agent has run in the company, "Invoice agent" is still refused, with the same code. "Alder Agent", "alder agent" and "ALDER  AGENT": `name_of_agent`.

  Then the same names are tried by raw SQL as the app role, with the folded column as `fold_name` gives it: the database refuses each but "Alder Agent" and "alder agent", which only the command refuses, and the test says so; "ALDER  AGENT" it refuses for its two spaces. One look-alike is carried out, and the test holds it so that the limit is on record: "Dana Whitcombe" with the Cyrillic letter U+0430 in the place of its first "a" is another name, and the entries of that person read apart by the address under the name. Test: `server/accounts/tests/test_name_guards.py`.
- **N1-7.** The fence. With two companies: the admin of A names a staff member of B and gets `not_found`, and no row of B changes; a name held in B is free in A, and so is the name of an agent of B; `GET /api/staff` of each lists its own staff alone, by raw SQL and through the reading. Test: `test_a_name_stays_in_its_company`.
- **N1-8.** The registry, and what the command names. `set_staff_name` is registered from `accounts.commands.`, the one command of that package, under its name, for the four roles, closed to agents, moving no money and no control command; a fresh process registers it when Django starts, with and without `TESTING`; and the commands of `server/actions/commands/` are the fourteen they were. It has a rule in `RULES` and is not in `NO_THING`. An entry of it names the kind `named`, the staff member's email address as `name` and the name the call set as `name_set`, with no target. Three entries of one person, who was given a name, then another, then none, read apart: the address with the first name, the address with the second, and the address alone; and each still reads so after the person is named again. A proposal of the command on Work holds the same thing. An entry that was denied holds the address and the name it would have set, and one refused as not valid names nothing. Every other thing holds `name_set` as null. Tests: `server/accounts/tests/test_registry.py`; `server/ledger/tests/test_registry.py` and `server/work/tests/test_things.py`, each with the edits rule 4 names.
- **N1-9.** No stored key's payload changes, and the world's load is a replay. On the small world, loaded: the hash of the payload of every stored command is noted; the names are built and loaded; `load_world` run again executes no command and leaves `id-map.json` byte for byte; every hash noted is what it was; and the two audit entries of the bootstrap hold the payloads they held. Test: `server/world/tests/test_staff_names_load.py::test_the_worlds_load_is_a_replay_after_the_names`.

The label.

- **N1-10.** The one rule. `staff_label` gives the name where one is set and the email where none is. `staff_labels` gives each of five staff members' labels with one statement, the same number as for one, and no statement for no id. `actor_labels` gives a staff member's label, an agent's name, `system` for the system, and the type for an actor whose row is gone. `actor_emails` gives the address of each entry's staff member, with a name and without, nothing for an agent's entry, for the system's and for a staff member whose row is gone, and sends one statement for five entries and none for entries of no staff member. An entry the test writes itself, whose actor's type is `agent` and whose `actor_id` is a staff member's id, has no address: an agent's id is never looked up as a staff member's, as `server/packets/tests/test_api.py:328-344` holds for a maker. Test: `server/audit/tests/test_labels.py::test_the_one_rule_of_a_label`.
- **N1-11.** Every reading names a person by the one label. The criterion is about the names by which an answer gives a person, and not about what an entry stored. On a company with two admins, the fixture's and one the test adds with `create_staff`, the first given a name by the command and the second none, with a packet each of them made, a questionnaire each finalized, a proposal each decided, an entry each posted, an association each was assigned to, and commands each called. Under each of these names an answer gives the first one's name and the second one's email: `label` of sign-in, of `GET /api/me`, of `GET /api/staff` and of the log's actors; `actor_label` of an entry of the Audit log and of a run's trail; a thing's `name` for an entry of `assign_staff`; `posted_by` of an account's entries and of the general ledger; the first value of a run's step that proposes and of `finalize_answers`, and the same in the runs' list's `detail`; `finalized_by.label` of a questionnaire's sheet; `made_by.label` in the packets' list and in a packet; and, with `i2`, `handling.by` of an email each of them finished and the first value of its run's last step. Then the test takes out of each answer what is sent under the names part 3 lists for an address: `email` of sign-in, of `GET /api/me` and of `GET /api/staff`; `actor_email` of an entry; the thing of an entry of `create_staff` and of `set_staff_name`; every entry's `payload`; a packet's `content`; and `by` of a bill and of a reconciliation. In the text of what is left the first admin's address stands nowhere. In what was taken out it stands where part 3 says: the payload of the entry of `bootstrap_company` among it, which made that login, since the fixture's admin has no entry of `create_staff`. Last, with `staff_label` replaced in the test by a function that answers "somebody" whatever it is handed, every one of the names of the first list answers "somebody" for both, and `actor_email` still answers each one's address. An admin is used so that one person's role allows all of it. The fixture's admin has set an email aside before the test begins, with `i2`: the test finishes emails of its own and counts nothing of the fixture by number. Test: `server/work/tests/test_labels.py::test_every_reading_names_a_person_by_the_one_label`.
- **N1-12.** With no name, as today. Every existing test that holds an email as a label passes with no line changed, but for those rule 4 lists. The tests the progress file names by this criterion are those "Current State" lists and every other the build finds.
- **N1-13.** A packet. A packet made by a manager with no name answers `made_by` with the email as its label. The manager is given a name: the same packet answers the name, in the list and by itself. The packet's row is what it was, compared by its content's text, its `made_by_type` and `made_by_id`, its note and its `created_at`. A packet whose account a staff member reconciled answers that `by` inside `content` as it was saved, `{type, id, email}`, before the name and after it, and `content` is answered equal to what is stored. The bills' reading and the reconciliation's answer as they did: their tests pass with no line changed. The sample file's `content` is what it is on `main`: a test holds the SHA-256 of `content` written out again as JSON, which the build works out on `main` before it changes line 22. Tests: `server/packets/tests/test_api.py::test_a_makers_label_is_read_when_the_packet_is_opened`, and `web/src/pages/BoardPacket.test.tsx`.
- **N1-14.** The statements do not grow. The Audit log's list sends the same number of statements for a page of two entries and of fifty, for entries of one association and of thirty, by one actor and by twenty, with the new filters and without, and with a name set for every staff member of the page and for none. That number is one more than the list sends on `main`, and the one more names `staff_user`: the test counts both on one page of entries, with `actor_emails` put aside and with it. The runs' list sends the number it sent, with names and without (`server/agents/tests/test_runs_kinds.py` passes unchanged there). The packets' list sends the same number for one maker and for five. `GET /api/staff` sends one statement that names `staff_user`, and neither it nor a statement of the log's actors puts its rows in order by a name: with `staff_label` replaced by a function that turns the labels round, both answers follow the new order. Test: `server/audit/tests/test_audit_filters.py::test_the_number_of_statements_does_not_grow`, and `server/packets/tests/test_api.py`.

The world's names.

- **N1-15.** The file. `write_staff_names` on a folder written by `generate_world` writes its one file and changes no other file there; run twice it writes the same bytes; `world.json`, `events.jsonl` and every pinned hash that exists are unchanged. At full scale the file holds the nine lines of the table of part 6, in the order of `world.json`, and no line for `staff-readonly`; at small scale two. Every name is what `shape_name` gives it, so the file's text is what is stored; no two fold alike; none folds to a word of `ACTOR_WORDS` or to a runner's name; and the file holds no `@`. A staff key the table lacks raises. `build_staff_names` exits 0 at full scale with the pinned hash, exits 1 when the constant is changed in the test, removes a report that is in the folder, and with no `world.json` exits 1, names it and writes nothing. The module's imports are those part 6 allows, read by a test, and it names no `random`, `time` or `datetime`. Tests: `server/world/tests/test_staff_names.py`.
- **N1-16.** Load and verify. At small scale, on a freshly loaded folder: `build_staff_names`, `load_staff_names` and `verify_staff_names` exit 0; each staff member of the file has its name; the report maps each key to the staff member's id. A second load executes nothing and `verify_staff_names --expect-replay` exits 0; on a fresh folder the first `--expect-replay` exits 1. With `id-map.json` taken away the load exits 1 and names it; with a file whose one name was changed it exits 1 and sets nothing. Every entry the load wrote has the system as its actor. Test: `server/world/tests/test_staff_names_load.py::test_the_names_load_and_verify`.
- **N1-17.** Verify sees each difference. `verify_staff_names` exits 1 in each of these: one name changed in the database by the command; a name set for the staff member the file gives none; one name removed; two ids swapped in a copy of the report; the report taken away. Test: `test_verify_staff_names_sees_each_difference`.
- **N1-18.** `scripts/check_staff_names.sh` exits 0 inside `make check` for seed 1 at full scale, after the vendor records' script and before the browser files.
- **N1-19.** The steps. `DEMO_STEPS` ends with these two, and every step before them is as it was. The tests that count the steps hold the new number, and `docs/hosting/railway.md` quotes it. On the small world, by the demo's own steps: a database that holds every earlier step gains the names at its next load, which executes as many commands for the two steps as the file has lines; the load after it executes none; and a whole load ends well and executes none where a visitor has changed one name, removed one and named the member who had none, after which the visitor's three are there. Tests: `server/world/tests/test_staff_names_demo.py`, `server/world/tests/test_load_demo.py`, `server/world/tests/test_hosting_procedure.py`.
- **N1-20.** `make check-prod` exits 0 with the two steps and its new checks, from the same commit as N1-46. The entries each of the three loads gains are recorded in the progress file. It is the other gate, and no test of `make check`.

The Audit log's readings.

- **N1-21.** By actor. On a log that holds entries of two staff members, two agents and the system: `actor_type=staff` with one's id gives exactly that person's entries; `actor_type=agent` with an id that agent's; `actor_type=system` the system's; `actor_type=staff` alone both staff members' and no other. `actor_id` alone, and `actor_id` with `actor_type=system`, answer 422. An id of another company's staff member gives no entry. Each entry still holds its thing. Test: `server/audit/tests/test_audit_filters.py::test_the_log_by_actor`.
- **N1-22.** By day. With entries inserted by raw SQL with their times, at 23:59:59.999999 of one UTC day, at 00:00:00.000000 of the next and at noon of each: `from_day` and `to_day` on the first day give its two; on the second its two; `from_day` alone the entries from that day on; `to_day` alone those up to that day's last moment. `from_day` after `to_day` answers 200 with none. `to_day=9999-12-31` and `from_day=0001-01-01` answer 200. `2026-02-31`, `2026-2-3` and `today` answer 422. The statement the reading sends holds no `CURRENT_DATE`, no `now(` and no `clock_timestamp`. The audit table refuses a changed time, so the test's entries are inserted with their times and none is updated. Test: `test_the_log_by_day`.
- **N1-23.** Together, in order, by pages. With actor, days, outcome, action and association set at once, the entries are exactly those that pass all of them. Under any filter the order is newest first, by time and then id. A log of 430 entries under one actor's filter, read with `limit=200` and the cursor, gives each of that actor's entries once, in the order `limit=50` gives them. Test: `test_the_filters_join_and_page`.
- **N1-24.** The actors. `GET /api/audit/actors` gives each actor that has an entry once, the staff by label in lower case, then the agents by name, then the system; a staff member with a name by the name; a staff member and an agent with no entry are not in it; company B's actors are not in company A's answer. An item holds a type, an id and a label, and no address. For each actor of the answer the list under that actor's filter holds at least one entry. It sends three statements, for a log of ten entries and of a thousand. Test: `test_the_logs_actors`.
- **N1-25.** The address of an entry's actor. In the list, an entry of a staff member with a name holds the name as `actor_label` and the address as `actor_email`; an entry of a staff member with no name holds the address under both; an entry of an agent and one of the system hold `actor_email` null, and so do an entry of a staff member whose row the test has taken away and an entry the test writes with the type `agent` and a staff member's id. A name set after an entry was written changes that entry's `actor_label` and leaves its `actor_email`. With `actor_labels` replaced by a function that answers "somebody", `actor_email` is as it was. An item holds fifteen names, written out, and the generated schema does not require `actor_email` of an item. Test: `server/audit/tests/test_audit_filters.py::test_an_entry_holds_its_actors_address`, and `server/audit/tests/test_audit_api.py` with the edits rule 4 names.
- **N1-26.** They read. The list with its new parameters, the actors, `GET /api/staff` and `GET /api/agent-records` leave every table's row count and the audit entries as they were, send no statement that changes a row but the session's, and take no lock; each answers 401 with no session and 200 to each of the four roles; none accepts a POST. Tests: in the files of N1-7, N1-21 and N1-34.

The Audit log's page.

- **N1-27.** The filters, with stubbed answers. The row holds Outcome, Action, Actor, From and To, in that order. **Actor** holds "All" and then the actors sent, in their order, by their labels; a choice asks the list with `actor_type` and `actor_id`, and "system" with `actor_type` alone. The actors are asked once, and not again when a filter changes or more is loaded. With that reading answered 500 the filter holds "All" alone, no alert is shown, and the list is drawn. A day in **From** asks with `from_day`, one in **To** with `to_day`, and an emptied field asks with neither. The parameters stand in the order of part 9, shown by the request with all five filters set, and a request with none of the three new filters is the request `main` sends. Test: `web/src/pages/AuditLog.test.tsx`.
- **N1-28.** The two lines, and what follows the title. The element after the page's `h1` is the row of the filters, as on `main`. The two lines stand after that row, in the order and word for word as part 9 writes them, on a log with entries, on an empty one, while the list loads and when it failed; on a log with entries the row of the button follows them and the table's card follows that. `web/e2e/zz-waits-first.spec.ts` passes with no line changed. Test: `AuditLog.test.tsx`.
- **N1-29.** An actor's address on the page, with stubbed answers. A row whose entry holds a label and another text as `actor_email` shows the label and, under it, the address in a `span.actor-email`. A row whose label is the address shows it once, with no such element. A row of an agent, of the system, and of an entry that holds no `actor_email` at all, as every entry a test wrote before this piece, shows the label alone and reads as it read. Two rows whose labels are alike to the eye, one with a letter of another script, read apart by their addresses. An address that holds `<b>` is shown as text. No other page of the screens draws an address beside a label: the scan of N1-42 holds that. Test: `AuditLog.test.tsx`.
- **N1-30.** The file equals the list. With a log of five entries answered two, two and one by the cursor: the page, with everything loaded, lists five rows. A press on "Download CSV" asks the list three times with `limit=200` and the filters as they stand, each request after the one before was answered, and hands `saveFile` one file. Its header is the thirteen columns. Its five rows are, entry for entry and in order, the page's rows: the time is the title of the row's `time` element; the actor, the phrase, the name as stored, the outcome's words and the association are the texts of the row's cells, the actor's address the text under the label, or the label itself for a person with no name; and the thing's columns hold the values of the thing the row's **What** is drawn from. A second test does the same with **Actor** and both days set, and holds each of the three requests to those parameters. Tests: `AuditLog.test.tsx`, `web/src/pages/reportCsv.test.tsx`.
- **N1-31.** A file is data, and the cells a spreadsheet would run. For an entry whose thing holds 125,000 cents, the day 2025-03-10 and the month 2025-02: the fields are `1250.00`, `2025-03-10` and `2025-02`, with no separator and no word of a month. A thing of no cents is `0.00`, and one with no amount an empty field. Entries whose actor's label is `=HYPERLINK("x")`, whose association is `+1 Elm`, and whose thing's name begins with `-` and with `@`: each of those fields is written with one apostrophe before it, and no other is. A label that holds a comma and a double quote is one field, quoted, with the quote written twice. An entry of an agent holds an empty field under **Actor email**, and an entry of `set_staff_name` holds under **What** the address and the name the call set. `thingNames` gives a thing's phrase, name, `name_set` and home as `thingText` gives them, and nothing of its number, amount, day, month and version; `thingText` writes `name_set` after the name, and a thing with none reads as it read. Tests: `reportCsv.test.tsx`, `web/src/things.test.tsx`.
- **N1-32.** The limit, a failure, and a page that is left. `MAX_LOG_FILE_ENTRIES` is 10,000 and a whole number of pages of 200. With a stub that always answers 200 entries and a cursor: the page asks fifty times and no more, hands nothing over, and shows the line of part 9 with "10,000" in it. With the fiftieth answer holding no cursor, a file of 10,000 rows is handed over. With the second request answered 500: "Could not make the file.", and nothing is handed over. With an entry whose time is no time: the same. While the requests are out, the button is disabled and "Making the file…" stands; after each of the four ends, the button can be pressed again. With the page taken away while the second request is out, and that request then answered with a cursor: no third request is sent, and nothing is handed over. Test: `AuditLog.test.tsx`.
- **N1-33.** What a file is not, and whose way it goes. The file's text holds no key of a payload and no id: shown with an entry whose payload holds the word `quokka`, which is not in the bytes. The row is `div.table-tools`, between the two lines and the table's card, its button reads what `DownloadCsv`'s reads, and it is not drawn while the page loads, when it failed and with no entry. A press sends no request that is no GET of the list. The name is `audit-log.csv`, and with the days the three forms of part 9. `web/src/csv.test.ts` passes with no line changed: `download.ts` alone names a `Blob`, and `reportCsv.ts` reads no clock and names no function that writes money or a day for a person. Tests: `AuditLog.test.tsx`, `reportCsv.test.tsx`, `csv.test.ts`.

Each agent's record.

- **N1-34.** The counts, against rows a test stores. For each kind, with the agent's own fixtures, a company is given rows in every state: for the invoice agent, a coding whose proposal waits, one approved, one rejected, and four that need a person, of which a person recorded one by hand and set one aside, with `i2`'s commands, beside an email with no coding that a person set aside; for the lender questionnaire agent, a draft whose proposal waits, one approved, one rejected with no sheet, one rejected with a sheet in which one value differs, one rejected with a sheet whose answers are the draft's, one that needs a person, and one whose proposal waits beside a sheet; for the board report agent, a draft whose proposal waits, one approved, one rejected with no packet, one rejected after a packet was made with a changed note, and one that needs a person; for the close agent, a preparation whose seven steps wait, one with all seven approved, one with two approved, one rejected and four still waiting, and one that needs a person. One more email of the invoice agent has an approved coding and a handling of `recorded_by_hand`, as `i2`'s **Finish this email** leaves one: it is under `as_proposed` and under neither of the two last counts. `GET /api/agent-records` gives, for each kind, exactly the counts the test works out from the rows the company holds. It reads what the fixture left from the tables, the fixture's own coding that needs a person and its email that was set aside with no coding among them, and adds the rows it made, which are written out in the test: of those, for the invoice agent, 4 need a person, 1 was then recorded by hand and 1 then set aside. Test: `server/agents/tests/test_records_api.py::test_the_counts_are_the_rows`.
- **N1-35.** A count the record cannot establish is null. `changed` is null for the invoice agent, the board report agent and the close agent, in a company with rows and in one with none, and a whole number for the lender questionnaire agent. `then_by_hand` and `then_set_aside` are whole numbers for the invoice agent and null for the other three. The two rejected drafts of the board report agent of N1-34 are both under `rejected`. `answers_changed` is true for a label, a sentence and a value that differ, each alone, and for a question more or fewer, and false for two lists alike in those three whose sources differ. Test: `test_a_count_the_record_cannot_establish_is_null`.
- **N1-36.** The sums, the names, the fence and the statements. For each kind, `waiting`, `as_proposed`, `changed` where it is a number and `rejected` add up to the proposals its rows name, and the four `waiting` add up to the pending proposals those rows name. For the invoice agent `then_by_hand` and `then_set_aside` together are no more than `needs_person`. The four names are the runners' own and those of `RUNNER_AGENT_NAMES`, in the order of the cards, also in a company the test makes with `create_company` alone, which holds no row of an agent and whose counts are all zero. Company B's rows are in none of company A's counts. The reading sends at most six statements that name a table of an agent or `proposal`, the same number for one association and for thirty and for the rows of N1-34 and three times as many. Test: `test_the_records_sums_names_fence_and_statements`.
- **N1-37.** The cards, with stubbed answers. On `/agents`, above the runs: the heading, four cards in the reading's order, each with its name, its line word for word, and its rows in the order of part 11 with their words and numbers; a null count has no row, so the four cards hold six, five, four and four rows; the last two rows of the invoice agent's card stand set in under its fifth; a zero is written `0`; the board report agent's card and the close agent's card each hold their second line, word for word, and the other two hold none; the line under the cards; and the heading "Runs", with the runs' five columns under it. The text of the cards holds no `%`, no "rate", no "score" and no "accuracy". With the reading answered 500: the line and **Try again**, and the runs as they are. With no item: neither heading and no card. On a run's page: no card, and the records are not asked. The records are asked once, and their request stands after the runs' in what the page sent, also where the test answers the runs late. A name that holds `<b>` is shown as text. Test: `web/src/pages/AgentRuns.test.tsx`.
- **N1-38.** The words and the look. `states.test.ts`: `AGENT_RECORD` holds the seven labels of part 11, its first the text of "To decide" of the table itself; `STAFF_ROLE` the four roles and `NO_NAME` its words; `STATES` holds the states it held; and the scan of the pages' sources finds no page that writes "Carried out as proposed", "Carried out after a change", "Stopped: a person was needed", "Then recorded by hand", "Then set aside", "Read only" or "No name set" as a text of its own. `commands.test.ts`: the table holds one command more, with the two phrases of part 2 in their place, unlike each other and every other. `pills.test.tsx`: no element of a card and none of the Staff page's table is a pill. `styles.test.ts`: `.agent-card` has the ground, border, corners and shadow of a card on a screen and none of them on paper; the Staff page's buttons and form are not displayed on paper; no colour is written outside the first block and no value added to it; the four digests, the list of the selectors that scroll sideways and the two rules of `.table-tools` are as they were; `.actor-email` declares what `.command-name` declares and no more; and `h1 + .filters` still holds for the Audit log. `words.test.tsx`: a proposal, a trail entry and an audit entry of the new command read as phrases, and the Staff page, the Audit log with its filters and the Agents page with its cards read the same for a reader in Los Angeles and for one in Kolkata, but for a time of day. Test: those five files.

The Staff page, the shell and the pages.

- **N1-39.** The Staff page, with stubbed answers. The title, the line, the four headings, a row for each member in the reading's order, a name or "No name set", the email, the role in words. For an admin a button on every row, "Set a name" or "Change the name" by whether a name is set; for a manager, an accountant and a read-only member one button, on their own row. No form is open at first. "Loading the staff…", and the failure with **Try again**. A name that holds `<b>` is shown as text. Test: `web/src/pages/Staff.test.tsx`.
- **N1-40.** Setting a name from the page. The form's heading holds the person's email, its field starts with the name and takes the keyboard's place, and the row's button takes it back when the form closes. "Save the name" sends `set_staff_name` with the staff member's id and the trimmed text and nothing else; an empty field sends nothing; "Remove the name" is drawn only where a name is set and sends null; "Cancel" sends nothing. While it sends, the buttons are disabled. When it is carried out: the form closes, the list is asked again, the line is shown, where the person is the one signed in `GET /api/me` is asked again and the side navigation shows the label that answer holds, a reading another page had asked for is asked again when that page is next drawn, and the shell's count is not asked again, read with `seenAll`. **The key.** A press with no answer, sent again while the list shows what it showed, goes out under the same key. A changed name goes out under a new key. A name sent again after another change: the page sends "Pat" for a person with no name and is answered; the list then shows "Pat"; the test changes the name behind the page's back; the page, which still shows "Pat", sends "Pat" again, under a key that is not the first one. **A replay.** The page sends "Pat" for a person with no name and is answered; the list, asked again, is answered with no name; the page sends "Pat" once more, under the first key, and the stub answers with the first answer's `audit_id`: the page shows the words of part 4 for a replay and neither "Name saved." nor "Name removed.", leaves the form open and asks the list again; the next press goes out under a new key, and its answer, with an `audit_id` of its own, shows "Name saved.". **The page left and drawn again.** The same replay, with the Staff page taken away after the first answer and drawn again before the second press, as when a person goes to another page and comes back: the second press still goes out under the first key, the replay is still known, and the page shows the same words and not "Name saved.". Each of these tests names a staff member no other test of the file names, since what the page knows lives in the module and not in the component. A 403, a 409 with each of `name_taken`, `duplicate`, `name_of_agent`, `name_kept_for_agent` and `name_reserved`, a 422, a 404, another refusal and no answer each show their words. Test: `Staff.test.tsx`.
- **N1-41.** The shell. `span.who` holds the signed-in person's label: the name for a person with one, shown with a session whose label is not its email, and the email for one with none. The side navigation holds nine links in order, each found by its name, the ninth **Staff** to `/staff`, marked on `/staff` and nowhere else; its label stands in `span.place-label`, it has no count and no description whatever the counts are, and its icon is SVG, hidden, with no text. `/staff` is a route drawn in the shell, and the list of routes holds 24. The shell asks its two things and no other, read with `seenAll`. In a row that scrolls, laid out for nine links, the row opens at `/staff` with that link wholly in view. Tests: `web/src/shell/Shell.test.tsx`, `web/src/App.test.tsx`.
- **N1-42.** The pages show the label. With stubbed answers that hold a name: the packets' **By**, a packet's cover, an answer sheet's line, a run's two steps and its trail, the runs' **Detail**, the Audit log's **Actor** and its **What** for a thing whose name is a person's, an account's **Posted by** and the general ledger's show the name. With a label of null for a staff member the packets show "A staff member". A packet's reconciler shows the email its content holds, and "The system" and "An agent" as today: the five assertions on `makerText` hold for the label, and the same five for `savedActorText` and the email. `web/src/names.test.ts`, new, reads the sources: `.email` of a person is read in the files part 5 names and in no other page, the list written out in the test; `actor_email` is named in `AuditLog.tsx` and `reportCsv.ts` and in no other file of the screens outside the tests and the generated type; and each word the pages write for an actor, "the system", "an agent", "The system", "An agent" and "A staff member", found in the three files that write them, stands in lower case in `ACTOR_WORDS` of `server/accounts/names.py`, read as text. Tests: `BoardPacket.test.tsx`, `BoardPackets.test.tsx`, `Questionnaires.test.tsx`, `AgentRuns.test.tsx`, `AuditLog.test.tsx`, `TrialBalance.test.tsx`, `ledgerSheets.test.tsx`, and `names.test.ts`.

In the world, and all of it.

- **N1-43.** In the world as the browser files of `web/e2e/` meet it, `web/e2e/zz-names-and-records.spec.ts`, new, which issues no command, as the admin. Neither that file nor its helper holds `close-desk`, `Approve and close` or `e2e-close` in its text, and neither has "close" in its name: `web/src/closeDeskFiles.test.ts:44-49` fails a file of `web/e2e/` that does. The card is named by its agent, "Close agent". A helper, `web/e2e/zz-names-file.ts`, reads `world.json` and `staff-names.jsonl` and gives each staff member's label by the rule of part 3, written out there again. The test holds: the foot of the side navigation to the admin's label; the ninth link, with no count; the Staff page to ten rows in the helper's order, nine with a name and the read-only member with "No name set" and their email, a button on every row, and a form that opens and is cancelled; and, as `manager1@example.com`, one button. On the Audit log: what follows the title is the row of the filters, and the two lines follow it. **Actor** holds the staff who have an entry, each once, by the label the helper gives, then the agents and "system": the test reads who they are from `GET /api/audit/actors` itself and writes no number of them. With the first manager chosen every row's **Actor** holds that label and, under it, `manager1@example.com`, and the rows are those the test reads from `GET /api/audit` itself under the same parameters; with **Action** on "Change a staff member's name" the rows are as many as `staff-names.jsonl` has lines, each of the system with one line under **Actor**, and each **What** an address and the name the file gives that staff member; with **From** and **To** on the UTC day of the newest entry, taken from its `datetime`, the rows are that day's; with both on 2020-01-01, "No activity yet". A press on "Download CSV" under the manager's filter raises one download named `audit-log.csv` and no request that is no GET of the list; the saved bytes are those the test writes itself, with a writer of its own, from what it read. On the Agents page: the four cards hold the counts of "What the founder should see" as the earlier files of `web/e2e/` leave them: the close agent's four zeros, the invoice agent's 1 carried out as proposed and 2 stopped with 0 and 0 under them, the lender questionnaire agent's 1 carried out after a change, and the board report agent's 1 rejected with its line. The page sent nothing but the sign-ins.
- **N1-44.** The browser files that were there. Each passes with the edits rule 4 names and no other: where it wrote `manager1@example.com` or `admin@example.com` as a label it holds the label the helper gives; where it counted or named eight links it holds nine; and where it held the Audit log's link to be the last of the row, it holds **Staff** to be, with the row at its end on `/staff` and the Audit log's link still wholly in view on `/audit`. Every file still signs in by an email. `web/e2e-close/close-desk.spec.ts`, `web/e2e/smoke.spec.ts` and `web/e2e/zz-waits-first.spec.ts` pass with no line changed. `i2`'s own file, `web/e2e-inbox/inbox-by-hand.spec.ts`, holds the manager's label where its spec has it hold the manager, and in the Audit log the label with the address under it. `zz-look.spec.ts` takes the six photographs of part 13, in order after those it takes, and its last test holds them.
- **N1-45.** Small windows and paper, in the same new file. At 390 by 844 the Staff page with its form open, the Audit log and the Agents page are no wider than the window, the cards stand one under another, the Staff page's table scrolls inside its card, and on `/staff` the ninth link is wholly in the row. Under print media the cards are no cards, and the Staff page's buttons and the row of "Download CSV" are not visible.
- **N1-46.** `make check` exits 0 from a clean state, with `web/openapi.json` and `web/src/api/schema.d.ts` the generated ones. `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` are as they were. No file under `server/actions/` or `server/tenancy/` is changed but the one test rule 4 names; no file under `server/ledger/` but `tests/test_registry.py` and the words of one comment of `api.py`; no line of `web/src/csv.ts`, `web/src/download.ts`, `web/src/pages/DownloadCsv.tsx` or `web/e2e/zz-waits-first.spec.ts`; and no migration but the one of part 1. One clause more is no test: that no command that existed has a field more or fewer in the generated schema, and that `web/src/api/commands.typecheck.ts` holds the two calls of `set_staff_name`, which no test asks for. The founder's session reads both from the branch's diff at the merge.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

- **The gate's rules for the server's tests** (the row `make test` of `CLAUDE.md`). The server's tests run side by side, a file's tests in one worker. No test of this piece starts a thread, so none asserts that a thread is still blocked and none is marked `serial`; if the build finds it needs such a test, the test is marked `@pytest.mark.serial` directly under a comment that begins `# serial:` with its reason. No marker that is not registered is written. No test file mixes tests that are rolled back and tests that commit: every test of this piece is rolled back, the tests of the load and of the demo among them, as `server/world/tests/test_vendor_records_load.py` and `test_vendor_records_demo.py` are, and each new test goes in a new file or in a file whose tests are all rolled back. N1-5's clash that the index parts is shown in one transaction, with the handler's check put aside, and needs no second connection. N1-8's fresh process is started as `server/actions/tests/test_registry.py:54-74` starts one, and reads no database. A new test counts what the fixture holds from the fixture, and writes out no number of its commands, its entries or its emails: `i2` moves them and `w1` moves them again. No test is skipped, and no `skip` or `xfail` is written: a skipped test fails the gate by its count. A test that fails side by side is a finding: it is made safe in its own file and the founder's session is told. It is never run again to get a pass.
- Server, the name: N1-1, N1-3 to N1-5 and N1-7 in `server/accounts/tests/test_staff_name.py`; N1-2 in `server/accounts/tests/test_names.py`, with no database; N1-6 in `server/accounts/tests/test_name_guards.py`; N1-8 in `server/accounts/tests/test_registry.py`. The clients and the staff of four roles come from `server/actions/tests/world.py`, which is used and not changed.
- Server, the label: N1-10 in `server/audit/tests/test_labels.py`; N1-11 in `server/work/tests/test_labels.py`, since that folder has the fixtures for the inbox, the lender's desk, the report's office, the packets and the books; N1-13 as new tests in `server/packets/tests/test_api.py`.
- Server, the log: N1-14 and N1-21 to N1-26 in a new file, `server/audit/tests/test_audit_filters.py`.
- Server, the records: N1-34 to N1-36 in a new file, `server/agents/tests/test_records_api.py`, with `Inbox` of `support.py`, `Desk` of `lender_support.py`, `Office` of `report_support.py` and `build_desk` of `close_support.py`, which are used and not changed, and with `i2`'s commands for the emails a person finishes.
- Server, the world: N1-15 in `server/world/tests/test_staff_names.py`, with no database; N1-9, N1-16 and N1-17 in `test_staff_names_load.py`; N1-19 in `test_staff_names_demo.py`, as `test_vendor_records_demo.py` loads the demo.
- Screens, Vitest: N1-27 to N1-33 in `AuditLog.test.tsx`, `reportCsv.test.tsx` and `things.test.tsx`; N1-37 in `AgentRuns.test.tsx`; N1-38 in `states.test.ts`, `commands.test.ts`, `pills.test.tsx`, `styles.test.ts` and `words.test.tsx`; N1-39 and N1-40 in the new `Staff.test.tsx`; N1-41 in `Shell.test.tsx` and `App.test.tsx`; N1-42 in the seven page files and the new `names.test.ts`. `saveFile` is replaced by a test's own function, as `b1`'s page tests replace it. A test that draws the whole app is answered the shell's count by `stubFetch` and holds what a page asks with `seen()`. The tests run in the zone `web/vite.config.ts` names, and a test that needs another sets it with `zoneForThisTest` (look rule 12).
- Browser: N1-43 to N1-45.
- `make check-years` is not asked for: the piece changes nothing of the books, the replay, an oracle or `prove_years`. `make check-prod` is, since `server/world/demo.py` changes.
- After the tests pass, at least thirty deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them, each with its criterion:
  1. the check on `@` left out of the migration (N1-1);
  2. the unique index made on `name` and not on the folded column, so that two cases of one name pass (N1-1, N1-6);
  3. the index made without the company, so that two companies cannot hold one name (N1-1, N1-7);
  4. `IS NFKC NORMALIZED` left out of the check, so that a name with a no-break space is stored around the command (N1-1);
  5. U+200B left out of the check's list of characters (N1-1);
  6. the ten words left out of the check on the folded column (N1-1);
  7. `shape_name` leaving two spaces inside a name (N1-2, N1-6);
  8. `shape_name` looking for `@` before it brings the text to NFKC, so that the full-width at sign, U+FF20, is stored as `@` (N1-2);
  9. the category of format characters left out of what `shape_name` refuses (N1-2, N1-6);
  10. `fold_name` folding with `lower` and no NFKC, so that a text in full-width letters, handed to it as typed, folds to another text (N1-2);
  11. a runner's name changed in its module and not in `RUNNER_AGENT_NAMES` (N1-2);
  12. `name` null refused by the payload (N1-3);
  13. the handler setting `name` and leaving `name_folded` as it was (N1-3);
  14. a non-admin allowed to name another person (N1-4);
  15. `read_only` left out of the command's roles (N1-4);
  16. `agent_may_execute` left at its default (N1-4);
  17. the handler's check skipped for an approver, so that a manager's approval names another person (N1-4);
  18. "the system" left out of `ACTOR_WORDS` (N1-6, and N1-42 by the scan of the pages' words);
  19. the runners' names looked for among the company's agents alone, so that "Invoice agent" is free before that agent has run (N1-6);
  20. the clash with an agent's name not looked for (N1-5, N1-6);
  21. the reserved words compared with the name as it was typed and not with its fold (N1-6);
  22. a person's own name counted as another's, so that sending it again is refused (N1-5);
  23. the staff member left out of the command's references, so that an id of another company reaches the handler (N1-7);
  24. the command listed in `NO_THING` and given no rule (N1-8);
  25. the thing of `set_staff_name` given the person's label of today and no `name_set`, so that two changes of one person read alike (N1-8);
  26. `name_set` read from the staff member's row and not from the entry's payload (N1-8);
  27. a field `name` added to `create_staff`'s audit payload (N1-9);
  28. the loader's key built with a number of the run in it, so that a second load executes every command again (N1-9, N1-16);
  29. `staff_label` giving the email where a name is set (N1-10);
  30. `staff_labels` reading one row at a time (N1-10, N1-14);
  31. `actor_emails` looking a staff member up by an entry's `actor_id` whatever the actor's type, so that an entry of the type `agent` that holds a staff member's id is given an address (N1-10, N1-25);
  32. the packets' list keeping its own reading of the email (N1-11);
  33. a run's step sending the email (N1-11);
  34. the runs' list keeping its own statement of emails, so that **Detail** names a person by email (N1-11);
  35. the thing of `assign_staff` left with the email (N1-11);
  36. the reader of the staff in `things.py` asking once for each row (N1-14);
  37. a reading that binds `staff_label` when its file is loaded, so that the function put in its place is not called (N1-11);
  38. `GET /api/staff` put in order by the stored name in its statement, so that a person with no name stands apart from where the label puts them (N1-14);
  39. `label` added to `BillActorOut`, so that a saved packet answers a key it did not save (N1-13);
  40. the maker's label saved into a packet's content when it is made (N1-13);
  41. the name given to `staff-readonly` in the table (N1-15);
  42. the load setting names as the admin and not as the system actor (N1-16);
  43. `verify_staff_names` that does not look at the member who should have no name (N1-17);
  44. the script put after the browser files (N1-18, by the earlier browser files);
  45. the two steps put before the vendor records' (N1-19);
  46. the actor's filter comparing the id alone, so that an agent's id given as a staff member's finds entries (N1-21);
  47. `to_day` read as the day's first moment (N1-22);
  48. the days read in the server's own zone by `CURRENT_DATE` arithmetic (N1-22);
  49. the days' filter applied after the page is cut, so that a page comes short (N1-23);
  50. the actors read from the staff table and not from the log, so that a person with no entry is offered (N1-24);
  51. `actor_email` sent only for a staff member who has a name (N1-25);
  52. `actor_email` taken from what `actor_labels` gives, so that it reads "somebody" with that function replaced (N1-25);
  53. the page sending a filter's label and not its id (N1-27);
  54. the line that an entry is never changed or deleted put between the title and the filters (N1-28, and `zz-waits-first.spec.ts`);
  55. that line dropped (N1-28);
  56. the address drawn a second time under the label of a person with no name (N1-29);
  57. the address left out of the cell **Actor** (N1-29, N1-43);
  58. the file made from the rows the page has loaded, and not from every entry the filters select (N1-30);
  59. the file's rows sorted by the actor (N1-30);
  60. the file's requests sent without the filters (N1-30);
  61. the column **Actor email** left out of the file (N1-30);
  62. the thing written into one cell as the page words it, with `1,250.00` in it (N1-31);
  63. a thing's day written in words (N1-31);
  64. a text written as it came, with no apostrophe (N1-31);
  65. a file of the first 10,000 handed over when more are selected (N1-32);
  66. the requests going on after the page is left (N1-32);
  67. the payload written into a column of the file (N1-33);
  68. a rule for the Audit log's row that names `.table-tools` (N1-38, by the style sheet's test of that row);
  69. a `Blob` made in the Audit log's page (N1-33, by `csv.test.ts`);
  70. a draft changed and finalized counted under `rejected` for the lender questionnaire agent (N1-34);
  71. a pending proposal beside a sheet counted as carried out (N1-34);
  72. an email with no coding that a person set aside counted under `then_set_aside` (N1-34);
  73. an approved coding whose email a person then finished counted under `then_by_hand` (N1-34);
  74. `changed` sent as `0` for the board report agent (N1-35);
  75. `then_by_hand` sent as `0` for the close agent (N1-35);
  76. the sources compared in `answers_changed` (N1-35);
  77. one statement for each association in the records (N1-36);
  78. a row "Carried out after a change" drawn with a dash where the count is null (N1-37);
  79. a percentage of approvals written on a card (N1-37);
  80. the query of the records put in a component drawn above the list, so that it is asked before the runs (N1-37, and `AgentRuns.test.tsx:175-179`);
  81. both phrases of the command written "Set a staff member's name" (N1-38);
  82. "Read only" written as a text of `Staff.tsx` and not taken from the table (N1-38, by the scan of the sources);
  83. a button drawn on every row for a manager (N1-39);
  84. the key made for the person alone, so that a name sent again after another change replays (N1-40);
  85. a replay answered with "Name saved." (N1-40);
  86. the shell's count marked stale with the other readings (N1-40);
  87. the side navigation showing the email of a person who has a name (N1-41);
  88. the ninth link given a count, so that the shell asks a third thing (N1-41);
  89. the packets' list reading `email` where the answer holds `label` (N1-42);
  90. an address drawn beside a label on the Board packets page (N1-42, by the scan of the sources);
  91. the reconciler's line of a packet drawn by the maker's function (N1-42, N1-13);
  92. one character of the migration's class written as itself and not as an escape (N1-2, by the test of the bytes);
  93. U+16FE4 taken out of `UNDRAWN_OTHERS` and left in the class, and then taken out of the class and left in the code (N1-2, by the test that holds the two together);
  94. what the Staff page knows of answers and replays kept in the component's own state, so that a replay after the page was left and drawn again reads "Name saved." (N1-40).

Estimate: about 100 server tests, about 80 Vitest tests, one new browser file of five tests, one new test of photographs, and the edits rule 4 lists.

## Shared files this piece may change

This list is closed. A file `w1` also changes is joined by the second of the two to merge, as "Where this piece meets the others" says.

| Path | What changes |
|---|---|
| `server/accounts/migrations/0003_staff_name.py` | new: the one migration, as part 1 writes it. The founder's folder, allowed here for that |
| `server/accounts/models.py` | the two fields, `name` and `name_folded`, and their comments. Nothing else |
| `server/accounts/api.py` | `name` and `label` in `StaffUserOut` and `_staff_user_out`; `GET /api/staff` with its two types |
| `server/audit/api.py` | `staff_label`, `staff_labels`, `actor_emails` and `ActorOut`; `actor_labels` reads its staff through the second; four parameters of the list and one name of an item, `actor_email`; `GET /api/audit/actors`. Nothing of the cursor, of `page_newest_first`, of the fourteen names an item has or of the log's commands |
| `server/audit/things.py` | the reader of the staff reads a name with the email and gives a label; `name_set` in `ThingOut` and in `Thing`; one name more in `RULES`, with its rule; the word in the comment of `ThingOut`'s `name`; and the sentence of the docstring on what the module imports (`:33-34`). Nothing else |
| `server/ledger/api.py` | the words of one comment, on `posted_by` (`:1194-1195`): "a staff member's label". No code, and nothing the schema holds |
| `server/agents/api.py` | `FinalizedByOut` gives way to `ActorOut`; the staff of a page of runs, `_staff_email`, `_decision` and `_finalized_by` read the label; `RECORD_KINDS`, `agent_records`, `answers_changed` and `GET /api/agent-records`, beside `RUN_KINDS`; and the person of an email's handling and of its run's last step by the label, which `i2` adds. Nothing of a run's kinds, its outcome or its trail, and nothing of an email's status |
| `server/packets/api.py` | `made_by` is an `ActorOut`, in the list and in a packet; `_staff_emails` gives way to the rule. `content`, the drafts that wait and the closed months are answered as they are |
| `server/world/demo.py`, `server/world/management/commands/load_demo.py` | the two steps and the docstring; the docstring and the `help` |
| `server/ledger/tests/test_registry.py` | the tuple of command packages gains `"accounts.commands."`, and the comment its number |
| `server/actions/tests/test_permissions.py` | `SYSTEM_ACTOR_FILES` gains `world/staff_names_load.py`, and the docstring that lists the files. The founder's folder, allowed here for that |
| the other existing server tests | the edits rule 4 lists, and the new tests in `server/packets/tests/test_api.py` |
| `Makefile` | the targets `staff-names` and `load-staff-names`, and one line in `check`, `scripts/check_staff_names.sh`, between `:53` and `:54`. No line it has is changed |
| `scripts/check_prod.sh` | the verify line, the count of the staff with a name, and its head comment |
| `docs/hosting/railway.md` | the number of steps it quotes, what the demo gained, and one line of the walk |
| `web/openapi.json`, `web/src/api/schema.d.ts` | generated by `make types` |
| `web/src/api/commands.typecheck.ts` | two calls for `set_staff_name`, and its head comment |
| `web/src/App.tsx` | the route `/staff`, and `label` handed to the shell |
| `web/src/shell/Shell.tsx`, `web/src/shell/marks.tsx` | the ninth place and its icon; the prop `label`. Nothing of the counts, of the row's position or of the tabs |
| `web/src/pages/AuditLog.tsx` | as part 9 says |
| `web/src/pages/reportCsv.ts` | `auditLogCsv`, `auditLogCsvName` and `MAX_LOG_FILE_ENTRIES`, and a line of its head comment. No function it has changes |
| `web/src/things.tsx` | one value more among those it writes, `name_set`, after `name`; and `thingNames`. Nothing else of what it has changes |
| `web/src/pages/AgentRuns.tsx` | the cards of part 11; the name of one value in the code of a step |
| `web/src/pages/packetText.ts`, `BoardPacket.tsx`, `BoardPackets.tsx`, `Questionnaires.tsx` | as part 5 says: `makerText` for an `ActorOut`, `savedActorText`, two calls in a packet, one line of an answer sheet |
| `web/src/pages/board-packet-v1.sample.json` | line 22: the key `email` of `made_by` becomes `label`. Nothing of `content` |
| `web/src/commands.ts`, `web/src/states.ts` | one row; three constants of words |
| `web/src/styles.css`, `web/src/styles.test.ts` | rules for the Staff page, the cards, the two lines of the Audit log, the address under an actor's label and for paper, with no colour and no value added; one new test |
| `web/src/test/helpers.tsx` | `ADMIN` gains `name` and `label`. Nothing of `stubFetch` |
| the other existing tests of the screens and the browser files | the edits rule 4 lists, and the new tests |
| `docs/progress/n1-names-and-records.md`, `docs/decision-logs/0067-n1-choices.md` | new, the build's own |

New: `server/accounts/apps.py`, `server/accounts/names.py`, `server/accounts/commands/__init__.py` and `set_staff_name.py`; `server/accounts/tests/test_staff_name.py`, `test_names.py`, `test_name_guards.py` and `test_registry.py`; `server/audit/tests/test_labels.py` and `test_audit_filters.py`; `server/work/tests/test_labels.py`; `server/agents/tests/test_records_api.py`; `server/world/staff_names.py`, `staff_names_load.py` and the three management commands `build_staff_names`, `load_staff_names` and `verify_staff_names`; the three new test files under `server/world/tests/`; `scripts/check_staff_names.sh`; `web/src/pages/Staff.tsx` and `Staff.test.tsx`; `web/src/names.test.ts`; `web/e2e/zz-names-and-records.spec.ts` and `web/e2e/zz-names-file.ts`. No file of a folder of the screens differs from another only in the case of its name (monthly list rule 8): `Staff.tsx` stands beside no `staff.ts`, and the helper of the browser test is `zz-names-file.ts`.

Not changed, and this list is closed too: `world.json`, `events.jsonl` and every pinned hash that exists; `server/world/generator.py`, `params.py`, `loader.py`, `replay.py`, `documents.py`, `documents_load.py`, `vendor_records.py`, `vendor_records_load.py`, `mail.py`, `questions.py`, `reports.py` and the two oracles; `server/accounts/bootstrap.py`, `auth.py`, `backends.py`, `views.py`, its two management commands and its two migrations that exist; `server/actions/` but for the one test, `registry.py`, `execute.py` and every command there among it; `server/tenancy/`; `server/audit/models.py` and its migration; `server/ledger/` but for the one test and the words of one comment, so every line of code of `api.py`, with `BillActorOut`, the bills' reading, `reconciliation_body`, an account's entries, the check register and the general ledger, every command and every model; `server/packets/content.py`, `models.py`, its command and its migration; `server/agents/models.py`, every migration, every command, every runner, `close_api.py`, `i2`'s `handling.py` and `duplicates.py`, and everything of an agent's model, grading, eval and spend; `server/portal/`, `server/documents/`, `server/vendors/`; `server/work/` but for the one new test file and the edits rule 4 names in `tests/test_things.py` and `tests/support.py`; `server/conftest.py`; `server/tenancy/tests/test_fence.py`; `server/world/tests/loading.py`; `server/homeagent/settings.py`, `api.py`, `urls.py`, `screens.py`; `db/`; `scripts/` but for the two named; a Compose file, a `Dockerfile`; `web/src/csv.ts`, `web/src/download.ts`, `web/src/pages/DownloadCsv.tsx`, `web/src/csv.test.ts`, `web/src/today.ts`, `web/src/shell/waiting.ts`, `web/src/work.ts`; `web/src/times.tsx`, `web/src/dates.ts`, `web/src/money.ts`, `web/src/idempotency.ts`, `web/src/session.ts`; `web/src/pages/statementTables.tsx`, `statementSheets.tsx`, `ledgerSheets.tsx`, `SignIn.tsx`, `Bills.tsx`, `Bank.tsx`, `TrialBalance.tsx`, `Work.tsx`, `InvoiceInbox.tsx` and every page part 5 does not name; `web/src/portal/`; `web/vite.config.ts`, every Playwright config, `web/e2e-close/` and `web/src/closeDeskFiles.test.ts`; `web/e2e/smoke.spec.ts`, `web/e2e/zz-waits-first.spec.ts`, `zz-vendor-choice.ts` and every browser file rule 4 does not name; every spec; `CLAUDE.md`.

## Rules for this piece, on top of the parent's

1. Two columns of one table, one migration, one command, three new readings, one name more of an entry of the log, one value more of a thing and one page, and no more. No table, no index but the one of part 1, no dependency, no job and no model call. No command that exists gains a field, and `server/accounts/bootstrap.py` is not changed. If the piece seems to need one of these, stop and report.
2. One rule, one place (work rule 2). A person's label is `staff_label` of `server/audit/api.py`, and every reading reaches it there, at the time it is asked. What a name may be, its one form and its fold are `server/accounts/names.py`, and only the command writes a name. An agent's record is `agent_records` of `server/agents/api.py`. What a command names is `server/audit/things.py`. No page works a label or a count out, and only the Audit log shows an address beside a label. The founder's session reads the code for this at the merge.
3. `BillActorOut`, `reconciliation_body`, `server/packets/content.py` and every packet's stored row are as they were. A packet of content version 1 answers what it saved (packet rules 1 and 2). If a test of a packet fails, stop and report: do not change the test.
4. An existing test is changed only in these places, each change listed in the progress file with its file, line and reason; any other change to an existing test is a reason to stop and report. No test is weakened, skipped or deleted. Every line named here is of `main` at `fe54147`, and was read there at the lines named. Where `i2` has moved a line of a file both pieces change, the build finds the place by what it holds and says so in the progress file. The reasons are five: (a) an answer's shape, `label` where `email` stood, or a signed-in person who now has a label; (b) a route for one of this piece's two readings that a page now asks; (c) one command, one link, one route or two steps more; (d) a label of the world, which is now a name; (e) one name more of an entry of the log or of a thing, where a test writes one out whole.
   - `server/accounts/tests/test_signin.py:14-21`: `_expected_user` gains `"name": None` and `"label"`, the admin's email (a).
   - `server/packets/tests/test_api.py:130-134`, `:244-250`, `:300-321`, `:340-344`: in each `made_by` written out the key `email` is `label`, with the value it has; `:187`, the key read; `:281-283` and `:328-329`, the docstring's and the comment's word (a).
   - `server/agents/tests/test_lender_api.py:437-441`, `:522-526`: the key; `:537-539`, the key read (a).
   - `server/agents/tests/test_runs_kinds.py:892-895`: `by["label"]` for `by["email"]` (a).
   - `server/work/tests/test_things.py`: after `:869`, one call of `set_staff_name`, for the world's manager, and its expected thing, `named` with the manager's email as its `name` and the name given as its `name_set`, so that `:1439-1440` holds an entry of the new command. `:869` is as it is: the staff member it names has no name (c). `:407-428` and `:429-450`: each of the two things written out whole gains `"name_set": None` (e).
   - `server/work/tests/support.py:138-153`: the helper `thing` gains `"name_set": None` among the values a thing has not (e). `server/agents/tests/test_runs_demo.py:312-326`: its helper `named` gains the same (e).
   - `server/audit/tests/test_audit_api.py`: `:39-54`, `ITEM_KEYS` gains `"actor_email"`; `:155-183`, the item written out gains `"actor_email"`, the read-only member's address, and its thing `"name_set": None` (e).
   - `server/ledger/tests/test_registry.py:131-142`: one package more, and the comment's number, eight (c).
   - `server/actions/tests/test_permissions.py`: after `:98`, one file more in `SYSTEM_ACTOR_FILES` (`:79-99`), with its comment; `:103-106`, its name in the docstring (c).
   - The tests that count the demo's steps, each for two steps more, the second of which writes a report (c). `server/world/tests/test_load_demo.py`: `:49`, a name for the new report; `:56`, the number; `:62-66`, `REPORTING` gains the second step's number, and its comment the words; `:150-151`, the two steps after those; `:239-252`, a stub writes the names' report as one writes the vendor records'; `:324` and `:421`, the report joins those taken away; `:457-458`, it is taken away for its step; `:814-815`, the names of the last steps; `:839`, `:842`, `:885`, `:887`, `:889`, `:901`, `:913-914`, `:951`, `:988` and `:1039`, the number in a quoted line; `:895` and `:994`, the lists of numbers; `:1000-1005`, the docstring. `test_demo_year_and_packet.py:65-69` and the sums at `:250-256`. `test_vendor_records_demo.py:41` and the sums and last lines that follow from it. `server/agents/tests/test_lender_demo.py:56-61`, `:288-311`. `test_report_demo.py:46-51`, `:245-274`, `:401`. `test_close_demo.py:54-60`, `:172-189`. `test_runs_demo.py:34-37`. Each sum gains the commands of the two steps, counted in the test from the file's lines, as `vendor_record_commands` counts the vendor records' (`test_demo_year_and_packet.py:186-192`).
   - `web/src/test/helpers.tsx:12-20`: `ADMIN` gains `name: null` and `label`, its email, as the generated type asks (a).
   - `web/src/shell/Shell.test.tsx`: `:59-69`, nine links, the ninth `["Staff", "/staff"]`; `:83-87`, the comment's number; `:88-135`, one row, `["/staff", "Staff", null, "Staff"]`; `:181`, `:963` and `:1114`, the comments' "eight"; `:214` and `:1109`, `ADMIN.label`; `:479`, 24; `:977`, nine links; `:978-987` and `:1068-1077`, `["Staff", null]` after the Audit log's pair; `:1044-1051`, **Staff** among the links that are described by nothing, six and no longer five; `:1142-1151`, `["Staff", "", "", "Staff"]` after the Audit log's row; `:567`, `:581`, `:607` and `:1266`, the row that is laid out by hand holds nine links, so its whole width is 940 and the Audit log's link is the eighth and no longer the last. No position that test asserts moves: each comes of a link's own start and end (c).
   - The eight helpers that make a staff member from `ADMIN` ("Current State"): each gains one line, `label` set to the email it makes, so that a person with no name is labelled by their own address, as the rule labels one (a). They are `Bills.test.tsx:49-56`, `Owners.test.tsx:47-54`, `InvoiceInbox.test.tsx:31-38`, `Questionnaires.test.tsx:136-143`, `Vendor.test.tsx:851-853`, `CloseDesk.test.tsx:211-213`, `BoardPackets.test.tsx:75-77` and `BoardReports.test.tsx:194-196`. With it `Bills.test.tsx:1396` holds as it stands: the shell shows the manager's label, which is the manager's email. The two tests that spread once more, `BoardPacket.test.tsx:592-595` and `Owners.test.tsx:241-244`, change no line: the first is `ADMIN` in another company, and the second takes its label from the helper. `BoardPackets.test.tsx:1137` holds as it stands, since `ADMIN`'s label is its email.
   - `web/src/pages/AgentRuns.test.tsx`: each of the eight `stubFetch` under which the list at `/agents` is drawn (`:144`, `:253`, `:581`, `:612`, `:717`, `:1659`, `:1700`, `:1981`) gains the route `GET /api/agent-records`, answered with no item, so that the page reads as it read (b); `:175-179`, the request stands fourth in the list; `:233` and `:622`, the place 3 is 4 (b); `:575` and `:598`, nine links (c).
   - `web/src/pages/Work.test.tsx:766`, `:782`: nine links, in the comment and in the count. `web/src/pages/Today.test.tsx:418`, `:420`: the comments' number; `:432-441`, "Staff" after "Audit log" in the list of the links (c).
   - `web/src/pages/AuditLog.test.tsx`: `:160-172`, a second route beside `HELD_ROUTE`, for the log's actors, answered with no item, and `asked` sets that request aside from the list's and counts it, as it does the log's commands; each of the sixteen `stubFetch` (`:198`, `:219`, `:232`, `:247`, `:285`, `:330`, `:428`, `:480`, `:550`, `:705`, `:828`, `:890`, `:955`, `:976`, `:1009`, `:1039`) names it (b). So no list of requests and no count of them changes. `:103-155`, "Change a staff member's name" between `:119` and `:120`, and `:276`, one choice more (c). `:244-246`, the comment and the test's name say five filters (c).
   - `web/src/App.test.tsx:109-116` and `web/src/pills.test.tsx:547-565`: the route of the actors, answered with no item (b).
   - `web/src/words.test.tsx`: `:110`, `:158` and `:198`, one command more, and `:241` and `:254`, two rows more (c); `:233-237` and `:1163`, the route of the actors, and `:1174`, the route of the records, each answered with no item (b); `:257`, the choices counted, with one command more and **Actor**'s "All" (b, c); `:546`, `:1336` and `:1348`, `label` for `email` (a).
   - `web/src/commands.test.ts`: one row between `:244` and `:245`; `:276`, `:312`, `:340` and `:371-373`, one command more and two phrases more (c).
   - `web/src/pages/BoardPacket.test.tsx`: `:577-581` and `:612`, `label` for `email` (a); `:13` and `:1138-1154`, the five assertions on `makerText` are made with `label`, and the same five are written for `savedActorText` with `email`, so that none is lost (a).
   - `web/src/pages/BoardPackets.test.tsx:97-107`: `label` for `email` in the three makers (a). `web/src/pages/Questionnaires.test.tsx`: `label` for `email` in the three places that file writes who finalized a sheet, `:207-211`, `:1225-1229` and `:1782`, each with the value it has (a). The lines that hold the sheet's sentence (`:550`, `:1265`, `:1510`, `:1747`) are as they are.
   - `web/src/states.test.ts:379-381`: the words the scan looks for gain the seven of N1-38 (c). The new constants are held by new lines.
   - `web/e2e/zz-navigation.spec.ts`: `:28-39`, nine links; `:101`, the admin's label (c, d).
   - `web/e2e/zz-small-window.spec.ts`: `:28` and `:46`, the comments' number; `:53-62`, "Staff" after "Audit log" in the list of the links that are brought into view; `:71`, the admin's label; `:181` and `:193-201`, a fifth place loaded afresh, `["/staff", "Staff", "Staff"]`, after the Audit log's, so that the Audit log's link is still held wholly in view with its room; `:229-232`, the row stands at its end on the Staff page, the last place of that list, and no longer on the Audit log, in the comment and in the name of the value. The two lines after it, on **Today** and **Associations** out of the window, are as they are; `:320`, the comment names `85-staff-small` beside `27-links-end` for how the row's end looks (c, d).
   - `web/e2e/zz-work.spec.ts`: `:9` and `:373`, the comments; `:250`, `:262-263`, `:456`, `:459`, `:473`, `:516` and `:522`, the first manager's label (d); `:302-305`, `:325` and `:327`, nine links; `:338`, the last link is **Staff** (c).
   - `web/e2e/zz-rows.spec.ts`: `:31`, the constant holds the first manager's label, which `:288` writes (d); `:517-527` and `:533-539`, **Staff** among the links and among those with no count (c).
   - `web/e2e/zz-words.spec.ts:539`: the first manager's label (d).
   - `web/e2e/board-packet.spec.ts:237`, `:392-394`; `web/e2e/lender-questionnaire.spec.ts:176`; `web/e2e/board-report.spec.ts:193`, `:219`: the first manager's label where the email stood as a label; the constant each file signs in with is as it is (d).
   - `web/e2e/zz-look.spec.ts`: six names more in `NAMES` (`:50-116`), the counts in its head comment (`:12-48`), and the new test before its last (`:1869`) (c); `:467-469`, the comment on `27-links-end`, which says the row stands at its end there (c); `:1684`, the key `email` of the maker written for `59-packets-months` is `label`, with the value it has (a); and after `:960`, one line more, which answers the log's actors with no item, so that the photograph `38`, of entries made up in that file, holds no name of the world in its filter (b).
   - `i2`'s tests, found by what they hold: in `server/agents/tests/test_runs_api.py` and its new server tests, nothing for a label, since their staff have no name; but where one of them writes a thing or an item of the log out whole, that gains `"name_set": None` or `"actor_email"` as the five places above do (e); in `web/e2e-inbox/inbox-by-hand.spec.ts`, the first manager's label where its steps 5 and 8 hold the manager on a finished email, on a posted entry and on three entries of the log, where the cell **Actor** now holds the label and the address under it (d).
   - `web/src/styles.test.ts`, `web/src/pills.test.tsx` beyond the one route, `web/src/times.test.tsx`, `web/src/look.test.tsx`, `web/src/csv.test.ts`, `web/src/work.test.ts`, `web/src/closeDeskFiles.test.ts` and `web/e2e/zz-monthly-list.spec.ts`: no line they hold changes.
5. The Audit log is read and never written by this piece's readings. The file is made in the page, by `csvBytes` and `saveFile` as they are, and no endpoint makes a file (monthly list rule 4). A file is data: an amount goes in as cents and a day as stored. A file holds no payload.
6. An agent's card says what the stored rows establish and nothing else (work rule 5): no rate, no percentage, no score, no figure of an eval, and no word on what a model did. A count the rows cannot tell apart is null.
7. The portal rules bind. An owner is no staff member, nothing of the portal changes, and each new reading needs a staff session.
8. The look rules bind. No colour is written outside the first block and no value is added to it; no image, font or icon file; nothing the server sends is set as HTML; a count's label and a role are plain words from `web/src/states.ts`; a table stands in a card that scrolls sideways; a button a row offers stands on `--surface`; a form stands behind a button; the shell asks two things and no other.
9. No model is called. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
10. Made-up data only, addresses at `example.com` only, and nothing copied from another product: the clean-room rule of `CLAUDE.md` holds. Do not open the site of a maker of software for associations, for property management or for accounting. If you know of a person in public life by one of the nine names, say so in the progress file; do not look one up.
11. Choices this spec leaves open go in `docs/decision-logs/0067-n1-choices.md`. Progress goes in `docs/progress/n1-names-and-records.md`: the edits to existing tests with their lines, the places of `i2`'s files as they were found, the paths changed, the pinned hash, the migration applied, reversed and applied again, the counts of the four cards in the world as the build found them, the entries each load of `make check-prod` gains, the number of statements each of the three new readings and the Audit log's list ran, the time of one read of the log's actors on the full world, the time and the bytes received of one export of the system's entries there, which is the case that ends at the limit, the deliberate breaks, what was looked at in the photographs, what was not verified, and the text proposed for `CLAUDE.md`. The build does not change `CLAUDE.md`.

## Known limits accepted for this piece

- **Taking a file leaves no trace.** The export reads and writes nothing, an audit entry of its own included. The log does not say who took a file of it, or when.
- **A file is asked afresh.** It can hold an entry that was made after the page was drawn. It holds at most 10,000 entries; a log with more is taken in parts, by actor or by days. It is made in the browser with up to fifty requests, each of which carries the entries' payloads and their things' targets, which the file then leaves out. The limit is the page's, and no reading holds it. A person whose filters select more than the limit waits for all fifty requests before the page says so. Every request is a pass over the company's entries, since the log has no index but its key and the company's; how long one export takes was not measured, and the build measures it.
- **A thing stands in six columns of a file**, most of them empty for most entries, and a thing's kind and its target are not among them.
- **Days are days of UTC.** An entry made in the evening in Los Angeles stands under the next day. The page says so, and shows times in the reader's zone; the file holds them in UTC.
- **Today's label on every entry.** The Audit log, a trail, a run, a thing of `assign_staff` and a packet show a person by the label they have on the day the page is read. What a person was called on an entry's own day is shown by the entries of `set_staff_name`, each with the address and the name it set, and by nothing beside the entry itself. An entry that removed a name shows the address alone. Before and after values in the log are out of scope.
- **A label can pass from one person to another.** A name a person gave up can be taken by another, and every old entry of the first then reads by whatever that first person is called today, never by the name's new holder: an entry holds a person's id. In the Audit log and its file the address under the label says who it is. A packet's cover, a run and a sheet show the label alone.
- **Where an address still shows with no label.** A packet's "Reconciled on … by" shows what the packet's content saved, a packet made after this piece too. The entry that made a login names it by its email. A bill's and a reconciliation's `by` still send an email, which no page shows, and an entry's payload is sent as it was stored.
- **A name is one text, in one form.** It has no first and last part, no title and no form of address, and is sorted as it is written. What a person typed is not kept where the form changes it: a no-break space becomes a space and a ligature its letters. Two people of one company cannot hold names that fold alike: the second adds something to theirs.
- **What the check refuses of real names.** A name holds no character that is not drawn, and three kinds of real names are written with one. A name written with a joiner, U+200C or U+200D, as names in Persian, in Sinhala and in other scripts that use one are. A name written with a variation selector, which some Japanese names carry to choose a form of a character. And a Hebrew or an Arabic name to which a keyboard has added a mark of direction. The command refuses each, with the page's words for a name that holds a character that is not drawn, and the person types the name again without that character; the name then reads a little otherwise than its owner writes it, or cannot be set as they write it. This is accepted for this piece. An apostrophe, a hyphen, a dot, a letter with a mark, and names in Greek, Cyrillic, Arabic, Hebrew, Devanagari, Thai, Chinese, Japanese and Korean letters are stored.
- **What the rules stop, and what they do not.** The rules stop a name that reads as another actor by case, by width, by white space, by a character that is not drawn, by the pages' own words and by the runners' names. A look-alike letter of another script is not stopped: "Dana" with the Cyrillic letter U+0430 in the place of an "a" is another name, a runner's name with one such letter is free, and a test holds that such a name is carried out. Nor is a look-alike mark: another hyphen, U+2010 or U+2013, or another apostrophe, U+2019. In the Audit log and its file the address stands with the label, so the log does not rest on a name: a person has two lines there, and the system and an agent have one. Where the label stands alone, a look-alike can still be read as another person, or as the system or an agent: under **Posted by** on a trial balance's entries and in the general ledger, in the general ledger's file, in a run's trail, in a run's steps and under **Detail**, on an answer sheet, under **By** on the Board packets page and on a packet's cover, and, with `i2`, on a finished email. **Posted by** is where it matters most, since most entries of the books are the system's.
- **Two words of the pages a name can still be.** "All", the first choice of the filter **Actor**, and "No name set" on the Staff page. Neither names an actor. A person so named reads oddly in those two places, and in the log by the address.
- **What else the guards do not hold.** An agent made later with a staff member's name, through `create_agent`, is not looked at: that command is an admin's and is not changed. The fold is that of the Python the server runs, and the fold stored with a name is what is compared, so a later version of Unicode could fold a new name otherwise than an old one. The form is Python's and the check on it is the database's: where the two know different versions of Unicode and differ on a character, the command lets a name through and the database throws it back, and the call ends as failed and not as refused. The database does not hold the folded column to be the fold of the name, nor the clash with an agent, nor an unassigned character outside the ranges of its class: a row written around the command can hold each.
- **One replay the page cannot see.** A press whose answer was lost, and which is sent again while the list shows what it showed, is answered from the first press's record. Where another person changed the name between the two, the page says "Name saved." and the list, read again, shows the other name.
- **The filter Actor lists a person by the label alone.** Two people of a company cannot hold one label at one time, and each row the choice shows holds the address.
- **Anyone who signs in may name themself**, a read-only member too, and an admin anyone. On the hosted demo every visitor signs in as one of the made-up staff, so a visitor can change a name that every other visitor then reads, until it is changed again.
- **A staff member who cannot sign in is not on the Staff page.** No command makes one inactive today. The command can still name one, and the log's **Actor** still lists one who has an entry.
- **The Staff page manages no login.** It shows an email and a role and changes neither. A staff member is still made by `manage.py create_staff`.
- **The log's actors are one pass over the log**, as its commands are. The audit table has no index on the actor or on the time beyond its key. Nothing was measured on a log of years; the build measures one read on the full world. An index is a later migration.
- **A card counts decisions and nothing else.** It does not say whether a decision was right, how long it took, or how much was changed. Its counts are totals since the company's first day, with no day beside them: a card does not say whether the use of an agent is changing. The close agent's card counts steps in three rows and months in one, and says so. For the board report agent a changed report is counted as a rejected draft, and the card says so. For the lender questionnaire agent a change is a label, a sentence or a value that differs; a sheet with fewer sources is not counted as changed.
- **A pending proposal beside a finalized sheet is counted as waiting**, as Work counts it, until a person rejects it. So is a coding's proposal whose email a person finished in the same seconds, which `i2` names as the end of a race.
- **What a person did after an agent stopped is counted for the invoice agent alone**, since `i2` stores it for an email. A questionnaire a person finalized after its draft needed a person, and a packet a person made of a month whose report needed one, are not counted on their cards. Why an email was set aside is not on the card.
- **The records read every stored row of their kind each time the page is opened**, in a fixed number of statements. The answers of the questionnaires finalized past a rejected draft are read whole. Nothing was measured on more than the world holds.
- **A proposal no agent's table names is on no card.**
- **The world's names are fixed.** After a person changes a name of the world on the development database, `verify_staff_names` fails there until `make reset`.
- **The Staff page's form was not tried in a browser against the real server**: the browser file issues no command. The command over HTTP is the server tests', and the form with stubbed answers the page tests'.
- How the new parts look is judged from six photographs, in Chromium only.

## Rollback Plan

Revert the merge commit. The pages show email addresses again, the Audit log has its two filters and no file, the Agents page is the list of runs, and the readings answer as before. The migration has reverse SQL; until it is run backward the two columns and the names stay, and nothing reads them. On a hosted copy the two steps are gone from the list at the next release and the names they set stay in the columns. The entries of `set_staff_name` stay in the log, named by the rule for a name the table of phrases does not hold, and their things read nothing. The file is under `var/`, which git ignores. No books change in either direction.

## Effort Estimate

About six and a half days, as one piece. The two columns, the rules of a name with their two files of tests, and the command are a day and a half. The rule of a label and the readings that send one, with the address of an entry's actor, are a day. The Audit log's filters, its actors, the address on the page and the file with their tests are a day and a quarter. The agents' records, the rule for a changed questionnaire and the cards are most of a day. The Staff page with its key and its replay, the shell's ninth link and the world's names with the loader and the demo are a day and a quarter. The edits to existing tests, about 190 places in some 40 files, most of them a key, a route, a number or one more name in a list, with the two gates and the ninety-four breaks, are the rest. No paid call. These are estimates, not measurements.

## Out of Scope

- A preparer and a reviewer of a reconciliation; how a packet and an answer sheet went out, to whom and when; and ratification. They are the second half of piece 9, the next spec.
- Before and after values in the log, and the amount of an entry.
- How long entries are kept, and any way to archive or remove one.
- A staff member's title, photograph or phone, and a role's name beside the person in the side navigation.
- Changing an email, a role or a password, making a staff member inactive, and inviting one: the Staff page manages no login.
- Names for owners, who have a full name already, for a lender's contact, and anything of the portal.
- A search across the product.
- An agent's measured accuracy, any figure of an eval, a rate, a trend over time, and a count by association or by person.
- What a person did after the lender questionnaire agent, the board report agent or the close agent stopped, why an email was set aside, and how long a proposal waited.
- An audit entry for taking a file, a file of the payloads, a file made by the server, and a file of another page than the Audit log's.
- An index on the audit log.
- An address beside a label anywhere but in the Audit log and its file, and a former name shown beside an entry.
- An admin's hand on a person's own change of name, and a guard against letters of other scripts that look alike.
- A change to `create_agent`, so that an agent cannot be given a staff member's name.
- Folding like rows of the log, which `u5` left to a later piece.
- A record of who read a page.
- `CLAUDE.md`, which is the founder's.

## Related

- The research: `Homeagent staff screens improvements` (the paragraphs on pieces 1 and 9, the rows **Audit log** and **The frame of every page**), `ai_review_queues.md` (a record of approvals, edits and rejections as the measure of over-reliance, and the warning against a bare score) and `screen_walkthrough.md` (the findings on the Audit log and the Agents page), with their sources.
- `docs/decision-logs/0058-nine-pieces-from-the-screens-research.md`, which orders the nine pieces and leaves names to a piece of their own.
- `docs/specs/m0-1-skeleton-signin-tenancy.md` (a staff member, the two bootstrap functions), `docs/specs/m0-2-actions-audit.md` (a command, an audit entry, the Audit log's first page), `docs/specs/m0-3-synthetic-world.md` (the world's staff), `docs/specs/m2-2-work-in-view.md` and `docs/specs/c1-agents-in-view-and-small-repairs.md` (a run, its steps, its trail, an actor's label), `docs/specs/m3-2-board-packet.md` (a packet's maker and its sample), `docs/specs/m4-1-invoice-agent.md`, `m4-6-lender-questionnaire.md`, `m4-4-board-report-agent.md` and `m4-5-1-close-desk.md` (what each agent's proposal stores and what a person does with it), `docs/specs/u3-one-set-of-words.md` (the phrases, the states, a time of day), `docs/specs/u4-what-waits-first.md` (a form behind a button), `docs/specs/u5-rows-that-name-the-thing.md` (a thing, the log's commands, the shell's counts), `docs/specs/b1-the-boards-monthly-list.md` (a file), `docs/specs/v2-vendor-records.md` (records beside the world), `docs/specs/g1-server-tests-side-by-side.md` (the gate's rules for a test), `docs/specs/h1-demo-hosting.md` (the demo), `docs/specs/d1-look-of-the-screens.md` (the look).
- The piece built before this one, `docs/specs/i2-a-next-step-in-the-inbox.md`, which is on `main`, and the piece built beside it, `w1-when-it-is-due.md`, kept beside this spec until it is on `main`.
- The notes beside this spec, `n1-notes.md`: what was done with each finding of the first review, what is still not verified, and what is the founder's to decide.

## Settled at the merge

Settled by the founder's session on 2026-11-30, when the piece was merged. The text above stands as it was written; where it differs, this stands.

1. **The second of the two to merge.** When it is due (`docs/specs/w1-when-it-is-due.md`) was merged first, so this piece was joined on it by the list "What the second of the two to merge joins, file by file": the demo holds 64 steps, `w1`'s the 62nd and this piece's the 63rd and the 64th; `load_demo --steps 62` loads what the demo held before its staff's names; the photographs `80` to `85` stand after `w1`'s `72` to `79`; and this piece's line of the walk in `docs/hosting/railway.md` is the 17th. The join is the section "The join" of `docs/progress/n1-names-and-records.md`.
2. **Two things `main` held that this spec did not know.** `scripts/check_prod.sh` has no step that takes an app's migration back: it was taken out with `w1` (inbox rule 10 of `CLAUDE.md`), and this piece adds none; the build showed the migration `accounts.0003` on loaded data on its own development database, with the staff's rows hashed. And `web/e2e/portal.spec.ts` finds the heading "Owners" by its exact name, which this build's finding of the same test bears out. As the list of the join says, `web/src/names.test.ts` now lists ten files that may read `email` of a person: `web/src/pages/Questionnaires.tsx` reads a lender's contact's, who is no staff member, and the test holds that page to that one reading.
3. **Rule 4.** The lines the build changed outside its places are the table "Lines outside rule 4's places" of the progress file, with the lines the join moved in its section "The join": counts, lists of the last steps and comments. No assertion was taken out or made looser, and each stands. One test of `w1` is renamed, since its step is no longer the demo's last.
4. **The amendments to the look spec** were made on 2026-11-30 and carry that day. The fourth stands after `w1`'s bullet on the Bills table, since both pieces add after the same sentence.
5. **Text for `CLAUDE.md` beyond what this spec proposed.** Four sentences of the build's were taken: at the end of name rule 6, how a file that is written in escapes alone is written; at the end of name rule 10, that the browser files take a staff member's label from `web/e2e/zz-names-file.ts`; at the end of look rule 6, that hidden words of a table's heading are held by their own cell; and at the end of look rule 9, that a card of an agent is a region named by its agent.
6. **Left as found.** `actor_labels` keeps the staff and the agents it read in one dictionary by id, as before this piece: an agent's id and a staff member's are never one in the product. Two comments of `web/src/names.test.ts` still say "nine files" where the list holds ten.

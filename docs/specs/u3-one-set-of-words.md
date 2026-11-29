# Screens piece 3: one shared set of words

Every staff screen says a thing the same way. A command is named by a plain phrase and never by its name in the code. A state has one name and one colour on every page, and the colour says who must act. A day, a month and a time of day are written in words. A count carries its noun. Five small repairs of words are made. The piece changes the screens only: it adds no endpoint, no command, no table, no column, no migration and no dependency, and it changes no file of the server.

Shared conventions: `docs/specs/d1-look-of-the-screens.md`, `docs/specs/m2-2-work-in-view.md`, `docs/specs/u1-the-association-in-view.md` and `docs/specs/u2-bills-and-trial-balance.md`. Branch: `u3-one-set-of-words`, cut from the commit of `main` that holds this spec. The look rules, the work rules, the packet rules, the questionnaire rules, the report rules, the close rules and the Bills page rules of `CLAUDE.md` bind this piece. It needs nothing from a branch that is being built.

The founder's session makes the worktree and its `.env`, with a Compose project name and ports of its own and no API key. Do not change them, and never run a Compose command against another project, but for the worktree's own `-prod` project, which `scripts/check_prod.sh` makes and removes.

A sibling piece, `docs/specs/u6-money-pages.md`, is built at the same time on its own branch. It owns `web/src/pages/Bank.tsx`, `web/src/pages/Statements.tsx`, `web/src/pages/statementTables.tsx` and `web/src/money.ts`, and it alone adds to `web/src/dates.ts`. "Where this piece meets the others" says what each leaves alone and what the second of the two to merge joins.

## Context

On 2026-11-28 a walk-through of fifteen pictures of the hosted demo found 101 problems on the staff screens and sorted the repairs into nine pieces (`homeagent-research/reports/Homeagent staff screens improvements.md`, kept outside the repository). The founder chose all nine (`docs/decision-logs/0058`). This is the first. Decision `0055` had already said that the pages beyond `u1` and `u2` get their days and months in words "in one later piece, once the pieces in flight are on `main`": this is that piece too.

What a person meets today. The first card of the Work page lists `record_vendor_invoice`, `finalize_lender_questionnaire` and `make_board_packet`, and the whole Command column of the Audit log reads so. One state, "an agent proposed this and a person decides", is "Proposed" in blue in the invoice inbox, "Drafted" in blue on the lender questionnaires, "Waiting" in amber on the drafted reports and "proposed" in grey in the Audit log. "Approved" is blue and means "still to pay" on a bill, and green and means "done" on an email. "Waiting" is a draft on one page, dollars on another and a count of associations on a third. A time reads `2026-11-28 21:54:19 UTC`, a day `2025-03-10` and a month `2025-02` on most pages, beside "Mar 10, 2025" on the two pages `u2` rebuilt.

Who it is for: every staff member, and first the manager who opens Work, the Agents page and the Audit log to see what the agents did and what waits. The design comes from what these screens lack and from public guidance on plain words, and from nothing of another product (the clean-room rule).

## Current State

Read on `main` at `d0a9767`, which holds the four pieces that were in flight: the traces of model calls (`t1`, which touches no screen), the close desk (`m4-5-1`), `u1` and `u2`. Every line below is of that commit. Where the code differs, the code wins and the builder reports the difference.

- **What lists every command.** A command registers itself under its name (`server/actions/registry.py:112-133`), and `add_command_operations` adds `POST /api/commands/<name>` for every registered command (`server/actions/api.py:102-111`). So the paths of `web/openapi.json` that begin `/api/commands/`, and the same keys of `paths` in `web/src/api/schema.d.ts`, are the registry: 44 in each file. `test_spend` is registered only where `HA_TESTING` is 1 (`server/actions/commands/__init__.py:39-43`) and is in neither file. `web/src/api/commands.typecheck.ts` is written by hand (`:1-13`) and holds 41 of the 44, so it is no list of them.
- **Four names are written outside the action layer**, each with its own audit entry, by two functions named `_audit`: `bootstrap_company` and `create_staff` (`server/accounts/bootstrap.py:50`, `:61`, defined at `:65`), `take_portal_link` and `activate_portal_login` (`server/portal/logins.py:199-204`, `:287-292`, defined at `:364`). Beside `server/actions/execute.py:374` and the approval's second entry (`server/actions/commands/approve_proposal.py:120`), no other `.py` file under `server/`, outside its tests, creates an audit entry.
- **What the `web` service can read.** It mounts the whole repository at `/repo` and works in `/repo/web` (`docker-compose.yml:90`, `:94-95`), and `make test` runs Vitest in it (`Makefile:7`, `:40`). A test of the screens already reads `../Makefile` and `../docker-compose.yml` from the disk (`web/src/closeDeskFiles.test.ts:66`, `:82`).
- **Where a command's name is printed.** A proposal's work item carries the command's name as its `title` (`server/work/items.py:236`) and the Work page prints it as it comes (`web/src/pages/Work.tsx:57-65`, `:134-136`). The Audit log prints `command_name` in its Command column (`web/src/pages/AuditLog.tsx:152`) and offers a fixed list of sixteen names in its Command filter (`:22-41`, `:104-108`): fourteen commands and the two names of the bootstrap. The other thirty commands and the two names of the portal cannot be chosen. The trail of a run prints it too (`web/src/pages/AgentRuns.tsx:348`). Two places already word a command themselves: the tasks of a run (`AgentRuns.tsx:64-81`) and the steps of a close (`web/src/pages/CloseDesk.tsx:127-140`).
- **How a call ends.** An audit entry's `outcome` is one of seven (`server/audit/models.py:14-22`, `server/audit/api.py:88-96`). `proposed` is an agent's call at the level Suggest and `held_over_cap` one over its spend cap: both make a proposal (`server/actions/execute.py:152`, `:157`). `blocked_off` is a call at the level Off (`:150`). `denied_permission` is a role that may not (`:130`, `:172`), and also an agent on a command it can never call or an agent that is not active (`:294-297`). `rejected_invalid` is a call the command's own checks refused, and `failed` an error inside (`:356`). The Audit log and a run's trail print the stored word in a grey pill (`AuditLog.tsx:154`, `AgentRuns.tsx:350`) and the Outcome filter offers the seven as stored (`AuditLog.tsx:12-20`, `:90-94`).
- **States, page by page.** Each page holds its own table of words and colours.

  | Page | Where | What it holds today |
  |---|---|---|
  | Bills | `Bills.tsx:27-37`, `:48-54`, `:249-252` | Open and Approved blue, Paid green; a filter "Needs a person, Open, Approved, Paid, All"; figures "Needs a person", "To approve", "To pay" |
  | A vendor's page | `Vendor.tsx:27-37`, `:82`, `:85-89` | the same three pills; "N paid"; a figure "Waiting" with "N open, M approved" |
  | Vendors | `Vendors.tsx:35-42`, `:187` | Active green, Inactive grey, under **Status**; a column "Waiting" that holds dollars |
  | Invoice inbox | `InvoiceInbox.tsx:27-42` | New and Proposed blue, Needs a person amber, Approved green, Rejected grey |
  | Lender questionnaires | `Questionnaires.tsx:44-73`, `:316`, `:332` | New and Drafted blue, Needs a person amber, Finalized green; an answer's label Supported green, Needs confirmation amber, Not found grey; a source marked Replaced or Changed since the draft, amber |
  | Drafted reports | `BoardReports.tsx:38-49` | Waiting and Needs a person amber, Made as drafted green, Not used grey |
  | Close desk | `CloseDesk.tsx:54-79`, `:437-441` | a preparation: Waiting, Out of date and Needs a person amber, Closed green, Not used grey; a step: Proposed blue, Approved green, Rejected grey; a condition: Holds green, Stops the close amber |
  | Agents | `AgentRuns.tsx:41-61`, `:84-88`, `:162-168`; `styles.css:2647-2670` | a run's outcome in the words and the pill of its agent's own page; a step's state for a screen reader: Done, Waiting, Needs a person; "Waiting for a person", "Approved by", "Rejected by" in a step's result; and that result on a tint: green, blue for a step that waits, amber for one that is flagged |
  | Trial balance | `TrialBalance.tsx:451-460` | a month: Open blue, Closed green. Bank and Statements hold the same, written in the page (`Bank.tsx:362-370`, `Statements.tsx:179-186`) |
  | Work | `Work.tsx:88-90` | Not reconciled and Needs reconciling again, amber, from `RECONCILIATION_TEXT` of `Bank.tsx:44-47` |
  | Today | `Today.tsx:51-59`, `:119-128` | three pills of counts, amber, green and grey |
  | Owners | `Owners.tsx:56-76` | Active green, Disabled and No login grey, and the sentence that begins "Invited" |
  | Documents | `Documents.tsx:330` | Replaced, grey |
  | Associations, the header | `Associations.tsx:335`, `:363-364`, `AssociationHeader.tsx:34-44`, `:116` | the kind, and No books yet, No month closed, No month open, grey |

  The verdicts "In balance" and "Agrees with the books" are green by the style sheet on `p.in-balance`, with no class of a pill (`TrialBalance.tsx:319`, `CloseDesk.tsx:347`, `BoardPacket.tsx:213`, and the sibling's `statementTables.tsx`). A step of a run whose proposal was rejected is sent as `flagged` (`server/agents/api.py:1126-1136`), and the page then says "Needs a person" to a screen reader beside "Rejected by", on the amber tint (`AgentRuns.tsx:84-88`). A questionnaire whose draft's proposal was rejected is `needs_person` by the server's rule (`server/agents/api.py:459-473`). An email that is `new` is listed on Work among those that wait for a person (`server/work/items.py:83`).
- **Failed and refused are shown today, in grey.** The Audit log and a run's trail show `blocked_off`, `denied_permission`, `rejected_invalid` and `failed` in the grey pill of every outcome. The first block of the style sheet names `--red` and `--red-tint` for an error (`web/src/styles.css:28-29`), and the test of contrast holds `--red` on `--red-tint` to 4.5 to 1 (`web/src/styles.test.ts:260`). By the two values it is about 4.7 to 1.
- **Days, months and times as stored.** `web/src/dates.ts` gives `dayInWords` ("Feb 26, 2025", `:22`) and `monthInWords` ("February 2025", `:12`), reads text and builds no calendar object, and its test holds that (`web/src/dates.test.ts:51-59`). The places that still print what is stored, outside the sibling's three files:

  | Page | A time of day | A day | A month |
  |---|---|---|---|
  | Audit log | `AuditLog.tsx:43-46`, `:150` | | |
  | Agents | `AgentRuns.tsx:90-94`, `:346`, `:421` | `:157`, `:168`, `:194`, `:218`, `:232` | `:99-104` for a report's run, `:203-204` for the task `read_figures`, `:248` |
  | Today | | | `Today.tsx:149` |
  | Work | | `Work.tsx:140` | `:59`, `:87` |
  | Invoice inbox | | `InvoiceInbox.tsx:291`, `:361`, `:498` | |
  | Lender questionnaires | | `Questionnaires.tsx:627`, `:635`, `:940`, `:965`, `:971`, `:1032`, `:1449` | |
  | Board packets | | `BoardPackets.tsx:141` | |
  | Owners | | `Owners.tsx:58`, `:358-359` | |
  | Documents | | `Documents.tsx:381` | |
  | A vendor's page | | `Vendor.tsx:290`, `:302-303` | `:169` |
  | Close desk | | `CloseDesk.tsx:284`, `:301` | |
  | A board packet | | `BoardPacket.tsx:71`, `:215`, `:272` | |

  A proposal's day on Work is the UTC day it was made (`server/work/items.py:233`), and the day of a decision and of a finalizing in a run's steps is a UTC day (`server/agents/api.py:1110-1123`, `:1188-1201`): the server sends each as a day and not as a time. The days of a packet, an answer sheet and an owner's link are the first ten characters of a time the page is sent (`packetText.ts:45`, `Questionnaires.tsx:965`, `Owners.tsx:52-54`).
- **No page and no test reads the machine's time zone.** No file under `web/src/`, test or not, builds a `Date`, reads a zone or sets the clock, and no test, config or browser file sets a zone or a language. The Vitest tests are set up in the `test` block of `web/vite.config.ts:13-17` and in `web/src/test/setup.ts`.
- **Counts.** On Today the amber pill counts associations and reads "2 waiting" (`Today.tsx:120-122`), and a square counts items and reads "10 waiting" (`:58`). A vendor's page says "59 paid" and "1 open, 24 approved" (`Vendor.tsx:82`, `:88`).
- **Words.** The button of the form "New questionnaire" reads "Take in" (`Questionnaires.tsx:1295`). The tab reads "Packets" (`Shell.tsx:61`) and its page "Board packets"; a packet's one link back reads "Packets" (`BoardPacket.tsx:331`); and the list of associations takes the tab's label into its sentence (`Associations.tsx:260`). "Waiting" heads dollars on Vendors and on a vendor's page (`Vendors.tsx:187`, `Vendor.tsx:85`, `:119`). The procedure for the hosted demo says what a person sees in four of these words and one stored day (`docs/hosting/railway.md:179`, `:180`, `:183`).
- **Reasons.** The reason an agent stopped is a text in its record (`server/agents/models.py:114`, `:252`, `:383`). The stand-in writes fragments such as "no association has the name on the Bill to line" (`server/agents/model.py:1005`, `:1016`); the system writes whole sentences (`server/agents/invoice.py:97-105`); a model's own reason is stored as it came (`:170-176`). The inbox and a questionnaire show it after "Needs a person:" (`InvoiceInbox.tsx:373-375`, `Questionnaires.tsx:1006-1011`), the questionnaire in an element of its own; the Work page prints it alone in a cell (`Work.tsx:73`). A preparation of a close is the exception: its reason is one of four codes (`server/agents/models.py:442`, `:471`), and the close desk words it (`CloseDesk.tsx:42-51`, `:590-592`).
- **A staff member has no name.** `StaffUser` holds an email, a password, a role and whether it is active (`server/accounts/models.py:22-36`), the world gives a staff member a key, an email and a role (`server/world/generator.py:635-637`), and an actor's label is the email (`server/audit/api.py:142-167`).
- **What the tests hold.** `web/src/look.test.tsx` holds the whole text of five pages: the associations (`:48-150`), a trial balance (`:270-416`), the bills (`:462-658`), the invoice inbox (`:727-836`) and the owner's home (`:871-974`). `web/src/pills.test.tsx` holds a pill's class page by page. `web/src/shell/Shell.test.tsx` holds the 22 routes in `ROUTES` (`:85-132`, counted at `:470`), three of which name the tab "Packets" (`:94`, `:99`, `:105`). `web/e2e/zz-work.spec.ts` holds four orders by sorting shown text: the days of the bills on Work (`:134-137`) and the times of two trails and of the list of runs (`:244-245`, `:385-386`, `:443-444`).
- **The photographs.** `zz-look.spec.ts` lists 35 names, `01` to `27` and `30` to `37` (`:30-66`), counts them in its head comment (`:14-15`), sets one viewport and no zone (`:71`), and its last test holds the list (`:562-567`). The close desk's own file writes `28` and `29` (`web/e2e-close/close-desk.spec.ts:24-25`).
- **What `make check` leaves when the `zz-` files run.** No proposal waits: the cards of Work are bills and emails (`web/e2e/zz-work.spec.ts:118-121`, `:164-168`). Five runs of three agents are listed: Not used, Finalized, Approved and two that need a person (`:366-384`). The hosted demo holds proposals that wait.

## Proposed Change

### 1. A plain phrase for every command

`web/src/commands.ts`, new, is the one table. For each name it holds two phrases: one for a thing proposed or asked for, and one for a thing done. Its type is keyed by the names the generated `paths` hold under `/api/commands/` and by the four names written outside the action layer, so that `tsc` refuses a table with a command missing or with a name no command has.

| Name | Proposed | Done |
|---|---|---|
| `adopt_budget` | Adopt a budget | Adopted a budget |
| `approve_proposal` | Approve a proposal | Approved a proposal |
| `approve_vendor_bill` | Approve a bill | Approved a bill |
| `assign_staff` | Assign a staff member to an association | Assigned a staff member to an association |
| `bill_assessment` | Bill an assessment | Billed an assessment |
| `close_fiscal_year` | Close a fiscal year | Closed a fiscal year |
| `close_period` | Close a month | Closed a month |
| `create_agent` | Add an agent | Added an agent |
| `create_association` | Add an association | Added an association |
| `create_person` | Add a person | Added a person |
| `create_unit` | Add a unit | Added a unit |
| `create_vendor` | Add a vendor | Added a vendor |
| `finalize_lender_questionnaire` | Finalize a lender questionnaire | Finalized a lender questionnaire |
| `import_bank_statement` | Import a bank statement | Imported a bank statement |
| `invite_owner` | Invite an owner to the portal | Invited an owner to the portal |
| `log_board_report_draft` | Record a drafted board report | Recorded a drafted board report |
| `log_close_preparation` | Record a prepared close | Recorded a prepared close |
| `log_invoice_coding` | Record the coding of an invoice email | Recorded the coding of an invoice email |
| `log_questionnaire_draft` | Record a drafted questionnaire | Recorded a drafted questionnaire |
| `make_board_packet` | Make a board packet | Made a board packet |
| `match_bank_line` | Match a bank statement line | Matched a bank statement line |
| `match_bank_statement` | Match a bank statement by rule | Matched a bank statement by rule |
| `open_bank_account` | Add a bank account | Added a bank account |
| `open_next_year` | Open the next year's months | Opened the next year's months |
| `pay_vendor_bill` | Pay a bill | Paid a bill |
| `post_journal_entry` | Post a journal entry | Posted a journal entry |
| `receive_invoice_email` | Receive an invoice email | Received an invoice email |
| `receive_lender_questionnaire` | Add a lender questionnaire | Added a lender questionnaire |
| `reconcile_bank_account` | Reconcile a bank account | Reconciled a bank account |
| `record_bank_item` | Record a bank fee or interest | Recorded a bank fee or interest |
| `record_document` | Record a governing document | Recorded a governing document |
| `record_owner_payment` | Record an owner's payment | Recorded an owner's payment |
| `record_vendor_invoice` | Record a bill | Recorded a bill |
| `reject_proposal` | Reject a proposal | Rejected a proposal |
| `reverse_journal_entry` | Reverse a journal entry | Reversed a journal entry |
| `set_autonomy_level` | Change what an agent may do | Changed what an agent may do |
| `set_board_seat` | Change a board seat | Changed a board seat |
| `set_ownership` | Change who owns a unit | Changed who owns a unit |
| `set_portal_access` | Change an owner's portal access | Changed an owner's portal access |
| `set_residency` | Change who lives in a unit | Changed who lives in a unit |
| `set_spend_cap` | Change a spend cap | Changed a spend cap |
| `set_up_ledger` | Start the books | Started the books |
| `transfer_between_funds` | Transfer between funds | Transferred between funds |
| `update_vendor` | Change a vendor | Changed a vendor |
| `bootstrap_company` | Start the company | Started the company |
| `create_staff` | Add a staff member | Added a staff member |
| `take_portal_link` | Make a sign-up link for an owner | Made a sign-up link for an owner |
| `activate_portal_login` | Activate an owner's login | Activated an owner's login |

A phrase begins with a capital letter, ends with no full stop, holds no underscore, and names no object: "Make a board packet", not which month. The two phrases of a command differ, and no two commands share one. One function gives a name's phrase in one of the two forms. For a name the table does not hold it writes the name with a space for each underscore and a capital first letter, so that a page never fails and never prints a name as stored; the tests below hold that no command of the product reaches it.

**Work.** A proposal's row begins with the proposed phrase of its command: "Make a board packet". The rest of the row is as it is.

**Audit log.** The column and the filter are named **Action**. A cell of the column holds two lines. The first is the phrase: the done form where the entry's outcome is `executed`, and the proposed form for every other outcome, since nothing was done. The second is the command's name as stored, in a `span.command-name`, small and in `--muted`, which is not broken over two lines: a person who knows the name can still read it, find it with the browser's search and copy it. It is the one place a screen shows a name as stored. The filter lists "All" and then every command of the table by its proposed phrase, A to Z; a choice's value is the name as stored, so the request is the one of today.

**A run's trail.** Its third column is named **Action** and holds the phrase alone, by the same rule of the two forms.

### 2. One name and one colour for each state

`web/src/states.ts`, new, holds every state's words and its colour. A page asks it for both and writes neither. The colour says who must act:

- **Amber**: a person must act. Nothing a person has already decided is amber.
- **Blue**: nothing is for a person yet. An agent or the system is at work, or the thing is new or in progress.
- **Green**: done, or in good order.
- **Grey**: neutral. Nothing to do. A proposal a person rejected is grey: the person has decided, and nothing went wrong.
- **Red**: something went wrong: a call failed or was refused. This is the fifth colour: such outcomes are shown today, in grey. Its class is `pill red`, with `--red` on `--red-tint`, the two values an error has. No value is added to the first block of the style sheet and no pair to the pairs.

Two states wait for a person, by name, on every page: **To decide**, where an agent proposed and a person decides, and **Needs a person**, where an agent could not go on. Both are amber.

The stored values, the answers of the server and the requests of the pages do not change. A filter sends the value it sends today.

| Thing | Stored | Reads today | Will read |
|---|---|---|---|
| A bill (Bills, a vendor's page) | `open` | Open, blue | **To approve**, amber |
| | `approved` | Approved, blue | **To pay**, amber |
| | `paid` | Paid, green | Paid, green |
| The bills that are open or approved (Bills: a figure and a choice of **Status**) | `waiting` | Needs a person | **Unpaid**, no pill |
| An invoice email (inbox, Agents) | `new` | New, blue | New, blue |
| | `proposed` | Proposed, blue | **To decide**, amber |
| | `needs_person` | Needs a person, amber | Needs a person, amber |
| | `approved` | Approved, green | Approved, green |
| | `rejected` | Rejected, grey | Rejected, grey |
| A lender questionnaire (its page, Agents) | `new` | New, blue | New, blue |
| | `drafted` | Drafted, blue | **To decide**, amber |
| | `needs_person` | Needs a person, amber | Needs a person, amber |
| | `finalized` | Finalized, green | Finalized, green |
| An answer's label | three | Supported green, Needs confirmation amber, Not found grey | as today |
| A source of an answer that a person must change | | Replaced, amber; Changed since the draft, amber | **Source replaced**, amber; Changed since the draft, amber |
| A drafted report (its page, Agents) | `pending` | Waiting, amber | **To decide**, amber |
| | `approved` | Made as drafted, green | as today |
| | `rejected` | Not used, grey | as today |
| | `needs_person` | Needs a person, amber | as today |
| A preparation of a close | `waiting` | Waiting, amber | **To decide**, amber |
| | `changed` | Out of date, amber | as today: a person must reject it |
| | `closed`, `not_used`, `needs_person` | Closed green, Not used grey, Needs a person amber | as today |
| A step of a preparation | `pending` | Proposed, blue | **To decide**, amber |
| | `approved` | Approved, green | Approved, green |
| | `rejected` | Rejected, grey | Rejected, grey |
| A condition of a close | | Holds green, Stops the close amber | as today |
| A step of a run: its word for a screen reader and the tint of its result | `done` | Done, green | Done, green |
| | `waiting` | Waiting, blue; the result "Waiting for a person" | **To decide**, **amber**; the result "To decide" |
| | `flagged`, on a step that proposes | Needs a person, amber | **Rejected**, **grey** |
| | `flagged`, on any other step | Needs a person, amber | Needs a person, amber |
| A month (Trial balance) | `open`, `closed` | Open blue, Closed green | as today |
| A reconciliation (Work) | `none`, `stale` | Not reconciled, Needs reconciling again, amber | as today |
| The books of an association (list, header) | | No books yet, No month closed, No month open, grey | as today |
| An owner's access | | Active green, Disabled and No login grey | as today |
| A section of a document | | Replaced, grey | as today: nothing to do |
| The counts of Today | | amber, green, grey | as today, with the words of part 4 |

**A step of a run reads and looks as its state does everywhere.** It takes its word and its tint from the one table, as a pill does. Its row has the class `step` and one of `done`, `waiting`, `flagged` and `rejected`, its sign the same word, and the style sheet gives each the pair of the table's colour: green for `done`, amber for `waiting` and `flagged`, and for `rejected` the quiet pair, `--muted` on `--line-soft`. The sign of a rejected step is a cross, drawn in the code like the other three, hidden from assistive technology, with no text in it (look rule 3). The steps that propose are `propose_bill`, `propose_answers` and `propose_packet`: the page keeps them in a record keyed by the schema's `Task`, which says of every task whether it proposes, so that `tsc` refuses a task left out.

**A vendor's Status is left as it is**: "Active" in green and "Inactive" in grey, under the heading it has, on the list and on a vendor's page. Its class comes through the one table and nothing of it changes. `activeText` and `activePill` of `Vendors.tsx` stay, and read the table.

**A verdict is no state of this table.** "In balance" and "Agrees with the books" stay green by the style sheet on `p.in-balance`, in their pages, with no class of a pill. A board packet shows no other state, and none is added.

The kind of an association keeps its quiet pill, and its class is named in `states.ts` too.

**How a call ended** is not the state of a thing: an entry of the log says what came of a call on the day it was made, and does not say whether a proposal still waits. So an entry is never "To decide". The Audit log and a run's trail read:

| Stored | Reads today | Will read |
|---|---|---|
| `executed` | executed, grey | Done, grey |
| `proposed` | proposed, grey | Proposed, grey |
| `held_over_cap` | held_over_cap, grey | Held: over the spend cap, grey |
| `blocked_off` | blocked_off, grey | Refused: turned off for agents, **red** |
| `denied_permission` | denied_permission, grey | Refused: not allowed, **red** |
| `rejected_invalid` | rejected_invalid, grey | Refused: not valid, **red** |
| `failed` | failed, grey | Failed, **red** |

"Refused: not allowed" is true of a role, of an agent and of the system alike. The choices of the filter **Outcome** read the same words, and each choice's value is the stored one.

**One place.** These exports go, and the Agents page and the tests take the table of `states.ts` in their place: `STATUS_TEXT` and `STATUS_PILL` of `InvoiceInbox.tsx`; `STATUS_TEXT`, `STATUS_PILL` and `LABEL_TEXT` of `Questionnaires.tsx`; `STATE_TEXT` and `STATE_PILL` of `BoardReports.tsx`. `KIND_TEXT` of `BoardReports.tsx` stays where it is: it words the kinds of a report's statements, which are no states. No file under `web/src/pages/` or `web/src/shell/`, but for the sibling's `Bank.tsx` and `Statements.tsx`, writes `pill blue`, `pill green`, `pill amber`, `pill grey` or `pill red`. The Work page takes the words of a reconciliation from `states.ts` and no longer from `Bank.tsx`. While `Bank.tsx` and `Statements.tsx` keep their own copies, a test holds `RECONCILIATION_TEXT` to the table, and the month's words, which those two pages write in place, are held by the tests `pills.test.tsx` has of them.

On the Agents page the column of a run's state is headed **Status**, since "To decide" is no outcome.

### 3. Days, months and times in words

**A day and a month** are written by `web/src/dates.ts`: "Mar 10, 2025" and "February 2025". Lists, tables and sentences keep that short day of `u2`, and this piece introduces no other form. This piece does not edit that file or its test: the sibling alone adds to them. Every day and every month of the table under "Current State" is written by one of the two functions, but for the three lines of a board packet, which stay as they are.

- A day the server sends as a day is written as that day.
- A day the page takes from a time it is sent stays the UTC day, as today: the day a packet was made, the day an answer sheet was finalized, the day an owner's link expires. The page takes it with `utcDay` of `packetText.ts`, which is imported and not changed, and no page cuts a stored time itself. None of those three pages shows a time of day, so a document reads the same for every reader.
- The subject of a board report's run is the association and the month: the month is written in words, for a run of the kind `board_report_draft` and no other. The result of the task `read_figures` is a month and is written in words.
- The choices of **Figures as of** on a questionnaire read the day in words and keep their values.
- What the server stores or sends as text is shown as it came: an email's subject and body, a reason, a report's sentences, an answer's value, a bank line's description, an entry's memo, the detail of a condition of a close.

**A time of day** is written by `web/src/times.tsx`, new: the one place for it, and the one file of the screens that builds a calendar object.

- The text is the day as `dayInWords` writes it, a comma and a space, the hour from 1 to 12, a colon and the minutes, a colon and the seconds where asked for, a space, AM or PM, a space, and the zone's short name: "Dec 1, 2026, 9:03:11 AM PST". The page builds it from the parts `Intl` gives and writes the spaces itself: every space of the text is a plain space (U+0020), also where `Intl` would write a narrow one before AM and PM.
- The day and the hour are the reader's own: the zone is the browser's, read each time a time is written and not when the file is loaded. The words are those of `en-US` whatever the browser's language. The zone's name is what `Intl.DateTimeFormat` gives for that moment in that zone: "PST" in winter and "PDT" in summer in Los Angeles, and an offset such as "GMT+5:30" where the zone has no short name.
- It stands in a `time` element whose `datetime` is the value the server sent and whose `title` is the exact UTC value, written as the pages write it today: "2026-12-01 17:03:11 UTC". The title is worked out from the text alone.
- A text that is not a time written as ISO 8601 in UTC is shown as it is.
- The Audit log and a run's trail show the seconds: many entries share a minute, and their order matters. The list of runs shows the minute: "Dec 1, 2026, 9:03 AM PST".
- No page writes a time as "3 hours ago" or "yesterday".

**A day beside a time.** One page shows a day the server cut from a time in UTC beside times in the reader's zone: the page of a run, where a step says "Approved by", "Rejected by" or "Finalized by" a person "on" a day, above a trail of times. The server sends that day and not the time, so the page writes the day it is sent. No page that shows a time in the reader's zone is sent the time behind a day it shows; a page that is, writes the day from the time, in the reader's zone.

**The zone in the tests of the screens.** One line fixes it for every Vitest test: `env: { TZ: "America/Los_Angeles" }` in the `test` block of `web/vite.config.ts`. No page and no existing test reads the machine's zone today, so that line changes no existing test, and no existing test gains an import or a call for it. A test that needs another zone sets it for its own length with one function that `web/src/test/helpers.tsx` gains. `times.test.tsx` holds that the run's zone is the one the config names. If that line does not move the zone in this Vitest, stop and report: the other place for it is `web/src/test/setup.ts`. A test that held an order of times by their shown text holds it by their `datetime` values.

### 4. Counts with their noun

- **Today.** The three pills read "2 associations with work waiting", "0 associations with nothing waiting" and "48 associations with no books yet", with "1 association" for one. A square reads "10 items waiting", with "1 item waiting" for one. "Nothing waiting", "No books yet" and the line of the items that belong to no association are as they are. The order of the page, what is a link and the count of zero are not changed.
- **A vendor's page.** Under **Paid**: "59 bills", with "1 bill" for one, as under **Billed**. Under **Unpaid**: "1 bill to approve, 24 bills to pay".
- Looked at and left, since the noun stands beside the number: a card's heading on Work ("Bills to pay 24"), the columns **Bills** and **Questions**, the lines of a close's statement, "Step 2 of 7", the figures of a packet's summary, and a run's "3 Supported · 1 Needs confirmation · 1 Not found" under the task "Draft the answers". "and 4 more" on Work is left to the piece that gives that card its link.

### 5. Small repairs of words

- **"Take in".** The button of the form reads **Add questionnaire**. The box of a questionnaire's run reads "A lender's questionnaire was added".
- **"Packets".** The tab reads **Board packets**, as its page does, and so does a packet's link back to its list. The sentence of the list of associations follows the tab: "Choose an association to open its Board packets page."
- **"Waiting" for dollars.** The column on Vendors, the figure on a vendor's page and the column of its table by association read **Unpaid**. "Waiting" is left for work: the column of the list of associations, the squares of Today and the kind "Bills waiting" of a drafted report.
- **A reason.** On Work the reason of an invoice email reads "Needs a person: " and then the stored text, as the inbox and a questionnaire write it. The stored text stands in an element of its own and is shown character for character: no code changes its case, its end or its words. "Not coded yet" is as it is.
- **Two headings.** **Action** in the Audit log and in a trail (part 1), and **Status** on the Agents page (part 2).
- **The hosted demo's procedure.** `docs/hosting/railway.md` is brought to the same words where it says what a person sees, and in nothing else: at `:179` "is Drafted" and "figures as of 2025-02-28", at `:180` "**Packets**", and at `:183` "is Waiting, with seven steps Proposed".

### 6. People

Nothing changes. The product holds no name for a staff member, so every place that shows an email address keeps it: the foot of the side navigation, **Actor** in the Audit log, **Who** in a trail, "Approved by" and "Finalized by" in a run's steps and on an answer sheet, **By** on the packets, a packet's cover and **Posted by** in a trial balance's entries. A name needs a column, which is not this piece's.

### 7. The words, page by page

`web/src/look.test.tsx` is brought to the words of Bills and of the invoice inbox in the same change (look rule 8). The build writes the two texts out and lists in its progress file each line that differs from today's.

| Page | Words that go | Words that come |
|---|---|---|
| Today | "N waiting", "N with nothing waiting", "N with no books yet" in the pills; "N waiting" in a square; a month as stored | the words of part 4; "Closed through February 2025" |
| Work | a command's name; a day and a month as stored; a reason alone | a phrase; a day and a month in words; "Needs a person: " before a reason |
| Audit log | "Command"; a name alone in a cell; the seven outcomes as stored; a time in UTC | "Action"; a phrase above the name; the seven outcomes in words; a time in the reader's zone; every command in the filter |
| Agents | "Outcome" over the list; "Proposed", "Drafted", "Waiting" | "Status"; "To decide"; a time to the minute; a report's month in words |
| A run | "Command"; a name; the outcomes as stored; "Waiting for a person"; "Needs a person" on a rejected step; "was taken in"; days, a month and times as stored | "Action"; a phrase; the outcomes in words; "To decide"; "Rejected"; "was added"; days, a month and times in words |
| Invoice inbox | "Proposed"; days as stored | "To decide"; days in words |
| Lender questionnaires | "Drafted"; "Take in"; "Replaced" on a source; days as stored | "To decide"; "Add questionnaire"; "Source replaced"; days in words |
| Board packets | the day under **Made** as stored | that day in words |
| Drafted reports | "Waiting" | "To decide" |
| Close desk | "Waiting"; "Proposed"; a bank line's day as stored | "To decide"; the day in words |
| Bills | "Needs a person" as a figure and a choice; "Open", "Approved" | "Unpaid"; "To approve", "To pay" |
| Vendors | "Waiting" | "Unpaid" |
| A vendor's page | "Waiting"; "N paid"; "N open, M approved"; "Open", "Approved"; days and a month as stored | "Unpaid"; "N bills"; "N bills to approve, M bills to pay"; "To approve", "To pay"; days and a month in words |
| Owners | a day as stored in the two sentences of a link | the day in words |
| Documents | a document's day as stored | the day in words |
| Every page of an association | "Packets" on the tab | "Board packets" |
| A packet | "Packets" as its link | "Board packets" |
| Associations | "Packets" in the sentence for that tab | "Board packets" |

Every other word of every page is as it is. One name is for assistive technology and for the pointer only: the `title` of a time.

In `look.test.tsx` the lines that change are, for Bills, `:505` and `:517` ("Needs a person"), `:518` and `:561` ("Open"), `:519` and `:540` ("Approved"); and for the invoice inbox, `:744`, `:759` and `:792` ("Proposed") and the eight days at `:752`, `:756`, `:760`, `:764`, `:768`, `:790`, `:804` and `:828`. The texts of the associations, the trial balance and the owner's home are not changed.

### 8. Small windows, paper and photographs

- **390 by 844.** The Audit log, the Agents page and Today have a document no wider than the window. The Audit log's table scrolls inside its card, and a command's name under its phrase stays on one line.
- **Paper.** An answer sheet prints "Finalized" with its day in words and "Figures as of" with its day in words. Nothing else of paper changes, and no rule for paper is added.
- **Photographs.** `zz-look.spec.ts` sets the browser's zone to `America/Los_Angeles`, so that a photograph shows what a reader there sees. `04`, `07`, `09` to `13` and `15` to `25` show the changes, and every photograph of a page of an association the tab's new name; the close desk's own file's `28` and `29` show them too. Four are added, `38` to `41`, in a test of its own before the last, signed in as the admin, sending nothing but the sign-in. The sibling takes `42` to `47`, in the same zone.
  - `38-audit-log-outcomes`: the Audit log with its one request answered by the test itself (`page.route`), seven entries with made-up values, one of each outcome, so that every outcome's words and pill show, the red ones among them;
  - `39-work-proposals`: the Work page with its one request answered by the test itself, items of all seven kinds, three proposals among them;
  - `40-inbox-states`: the invoice inbox with its list answered by the test itself, one email of each of the five states;
  - `41-audit-log-small`: the Audit log of the world, the window at 390 by 844.

### 9. Decisions made by the founder's session on 2026-11-29

Nothing was found that needs a change to the server: every phrase and every state can be had on the pages. These were settled before the build:

1. A bill reads "To approve", "To pay" and "Paid". The figure and the choice on Bills, and the dollars on Vendors and on a vendor's page, read "Unpaid".
2. A board packet's own days are left as stored. Its statements are drawn by the sibling's `statementTables.tsx` under packet rule 2, and a packet with two forms of a day would be worse than one. Neither this piece nor the sibling changes them, on purpose.
3. Red is for what went wrong: "Failed" and "Refused" only, on `--red` and `--red-tint` as they are. "Rejected" is grey, like "Not used": a person who rejects a proposal has decided, and nothing went wrong.
4. `denied_permission` reads "Refused: not allowed".
5. A questionnaire's source that was replaced reads "Source replaced", so that "Replaced" is a section's own state and has one colour.
6. A step of a run takes its tint from the one table.
7. The stand-in's reasons are left to a later piece of the server. The page frames a reason and changes nothing of it.
8. Names of staff are not in this piece.
9. The Audit log keeps a command's name as a second line; an entry that was proposed reads "Proposed" in grey; the Audit log and a trail show seconds and the list of runs minutes; the button reads "Add questionnaire"; the headings read "Action" and "Status"; the filter **Action** lists every command; no page writes a pill's class.
10. The photographs are taken in the zone of Los Angeles, and the Vitest tests run in it.
11. The phrases stand as the table of part 1 gives them. The two intakes keep two verbs: an email is received, and a questionnaire is added.
12. Today's count of zero is left to the piece that owns that page's order.
13. The decision of the round is `docs/decision-logs/0058`. This piece's log of build choices is `docs/decision-logs/0059-u3-choices.md`, and the sibling's is `0060`.

### Amendments to the look spec

The founder's session makes these in `docs/specs/d1-look-of-the-screens.md`, in the commit that holds this spec. The build does not change that file. Each quoted fragment stands once in the file as it is on `main` at `d0a9767`.

1. "The values". For "| `--red` | `#bf3a33` | an error's text |" read "| `--red` | `#bf3a33` | an error's text, and the words of a red pill |". For "| `--red-tint` | `#fdecea` | an error's ground |" read "| `--red-tint` | `#fdecea` | an error's ground, and the ground of a red pill |".
2. "The shell of the staff's screens". For "**Packets** (`board-packets`)" read "**Board packets** (`board-packets`)". For "with **Packets** on `board-packets/:packetId`" read "with **Board packets** on `board-packets/:packetId`".
3. The table of parts, row "Title". For "and a packet for its one link back to **Packets**" read "and a packet for its one link back to **Board packets**". "Known limits": for "A packet keeps its link back to **Packets**," read "A packet keeps its link back to **Board packets**,".
4. The same table, row "A state". After "A state inside a sentence gets no pill" add: ". The colour says who must act: amber where a person must act, blue where nothing is for a person yet, green where a thing is done or in good order, grey where there is nothing to do, a proposal a person rejected among them, and red where a call failed or was refused. A state's words and its class are in `web/src/states.ts` and in no page. A step of a run is no pill: its result stands on the tint of its state's colour, by the same table (amended 2026-11-29 by `docs/specs/u3-one-set-of-words.md`)".
5. The table of pills.
   - For "| Bills | Open, Approved | blue |" read "| Bills, a vendor's page | To approve, To pay | amber |".
   - For "| Invoice inbox | New, Proposed | blue |" read "| Invoice inbox | New | blue |" and, under it, "| Invoice inbox | To decide | amber |".
   - For "| Lender questionnaires | New, Drafted | blue |" read "| Lender questionnaires | New | blue |" and, under it, "| Lender questionnaires | To decide | amber |".
   - For "| Drafted reports | Waiting, Needs a person | amber |" read "| Drafted reports | To decide, Needs a person | amber |".
   - For "| Agents | a run's outcome | the pill its agent's own page gives that state |" read "| Agents | a run's state | the pill the table of states gives it |".
   - For "| Close desk | Waiting, Out of date, Needs a person | amber |" read "| Close desk | To decide, Out of date, Needs a person | amber |".
   - For "| Close desk | a step: Proposed | blue |" read "| Close desk | a step: To decide | amber |".
   - Before the row "| Anywhere | any other state | grey |" add the rows: "| Audit log, a run's trail | Done, Proposed, Held: over the spend cap | grey |", "| Audit log, a run's trail | Refused: turned off for agents, Refused: not allowed, Refused: not valid, Failed | red |", "| Today | associations with work waiting | amber |", "| Today | associations with nothing waiting | green |", "| Today | associations with no books yet | grey |", "| Work | Not reconciled, Needs reconciling again | amber |", "| Lender questionnaires | a source: Source replaced, Changed since the draft | amber |" and "| Documents | Replaced | grey |".
   - For "grey `--muted` on `--line-soft`. Where a page shows" read "grey `--muted` on `--line-soft`, red `--red` on `--red-tint`. Where a page shows".
   - The rows "| Invoice inbox | Rejected | grey |" and "| Close desk | a step: Rejected | grey |" stay as they are.
6. "Small windows and print". After the bullet that ends "and their tables scroll inside their cards (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`)." add a bullet: "At 390 by 844 the Audit log, the Agents page and Today have a document no wider than the window, and the Audit log's table scrolls inside its card."
7. "Photographs of the look". After "and `03`, `04` and `09` show its changes (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`)." add: " The shared words piece has `zz-look.spec.ts` write `38` to `41` and take its photographs in the zone of Los Angeles, and `04`, `07`, `09` to `13` and `15` to `25` show its changes."
8. D1-12. After "The words of `TrialBalance` and `Bills` are since those `docs/specs/u2-bills-and-trial-balance.md` gives them (amended 2026-11-28 by `docs/specs/u2-bills-and-trial-balance.md`)." add: " The words of `Bills` and `InvoiceInbox` are since those `docs/specs/u3-one-set-of-words.md` gives them."

No value is added to the first block and no pair to the pairs: `--red` on `--red-tint` and `--muted` on `--line-soft` are held already. The table of pills says nothing of a vendor's Status today, and this piece adds nothing of it. The sibling may add after the same sentences as 6 and 7. Both additions stand; the founder's session joins them. `docs/design/look.html` is a drawing and is not changed.

### Text proposed for `CLAUDE.md`

The build does not change `CLAUDE.md`. It proposes, in its progress file, text for the commit that records the merge. This spec expects at least:

- Look rule 4, for "but for a packet's link back to **Packets**": "but for a packet's link back to **Board packets**".
- Look rule 5, for "the classes `pill` and `blue`, `green`, `amber` or `grey`, by the table of the spec": "the classes `pill` and `blue`, `green`, `amber`, `grey` or `red`, by the table of the spec, which `web/src/states.ts` holds for the pages. The colour says who must act, and red is for a call that failed or was refused. No page writes a state's words or its class."
- A new look rule: "A command is named to a person by its phrase in `web/src/commands.ts`, and by its name as stored only under that phrase in the Audit log. Whoever adds a command adds its two phrases; a test holds the table to the generated schema and to the names written outside the action layer."
- A new look rule: "A time of day is written by `web/src/times.tsx`, in the reader's zone, with the UTC value in its `title`. No page cuts a stored time, and no other file of the screens builds a calendar object. The tests of the screens run in one zone, which `web/vite.config.ts` names."
- Bills page rule 8, for "on the pages that write them so": "on every staff page but a board packet's".
- Work rule 3, for "its words on the Agents page taken from the agent's own page": "its words on the Agents page taken from `web/src/states.ts`, and each of its tasks said to propose or not in the record of tasks of `web/src/pages/AgentRuns.tsx`".
- The sentences of `make check` on the browser files and on the photographs.

### Where this piece meets the others

- **`u6`, the money pages, the sibling** (`docs/specs/u6-money-pages.md`). This piece changes nothing of `web/src/pages/Bank.tsx`, `Statements.tsx`, `statementTables.tsx` or `web/src/money.ts`, no browser file of those two pages (`bank.spec.ts`, `statements.spec.ts`), and none of the sibling's new files. It calls `formatCents` and `amountText` where the pages call them today.
  - **`web/src/dates.ts` and its test are the sibling's to add to.** It adds `dayInFull`, "February 28, 2025", for one use, the date line under a statement's heading and under a reconciliation, and `daysBetween`. Neither builds a calendar object, so the rule that `times.tsx` alone builds one holds. This piece calls `dayInWords` and `monthInWords` and edits neither file.
  - **What the second of the two to merge joins.**
    - `Bank.tsx` and `Statements.tsx` take the words and the class of a month's state and of a reconciliation from `web/src/states.ts`. The two files then leave the list of exceptions of U3-9, and the test that held `RECONCILIATION_TEXT` to the table goes with the copy. If the sibling renames one of those states, the table is where it does so.
    - The Bank page and the Statements page join the pages `words.test.tsx` draws for U3-19.
    - If either piece changes what `formatCents` or `amountText` writes, the amounts written out in this piece's tests follow. The sibling says it changes neither.
    - `web/src/look.test.tsx`, `web/src/pills.test.tsx` (this piece leaves its tests of a month's state, of the Bank page and of the Statements page, `:294-436`, as they are), `web/src/styles.css` with `web/src/styles.test.ts`, the amendments to the look spec, and the list `NAMES`, the head comment and the one `test.use` of `web/e2e/zz-look.spec.ts`: this piece has `38` to `41` and the sibling `42` to `47`, all in the zone of Los Angeles. In `e2e-close/close-desk.spec.ts`, `board-packet.spec.ts` and `zz-association-in-view.spec.ts` each piece changes lines of its own.
    - The tab **Bank** and the title "Bank reconciliation" are two names for one place. The title is the sibling's and stays; the tab is in `Shell.tsx`, which the sibling does not change. They are left as two.
  - **A board packet.** Neither piece changes the days of a packet's own lines. The three lines of `BoardPacket.tsx` are left by both, on purpose, for the piece that gives a packet a second version of its content.
- **A later piece, the vendors' records** (piece 8 of the research), takes "Active" away from a vendor's **Status** and puts a vendor's standing there. This piece leaves that column, its heading and its two words as they are, and only reads their class from the one table.
- **`u2`.** This piece replaces three words of its Bills page: the figure and the choice "Needs a person" are "Unpaid", and "Open" and "Approved" are "To approve" and "To pay". The requests, the address `?status=`, the confirmation and its sentences are as `u2` built them. Where `u2`'s spec gives a word this spec changes, this spec holds.
- **`u1`.** The header and the list already write a month in words. They take their pills' classes from `states.ts`, and their words do not change, but for the list's sentence for the tab **Board packets**. `TABS` keeps its eight segments; one label changes, and `ROUTES` of `Shell.test.tsx` with it.
- **`m4-5-1`, the close desk.** Its page takes its states from `states.ts`, and its own browser file reads the new words (`web/e2e-close/close-desk.spec.ts:216`, `:269`). Its steps keep the words they have ("Match the statement by rule"): they say more than a command's phrase does. The new browser file of this piece stands in `web/e2e/`, meets the world in which `assoc-001` alone has books, and names nothing of the close desk: `web/src/closeDeskFiles.test.ts` reads every file of that folder for it (close rule 9).
- **Piece 2 of the research** (what waits comes first) owns the order of Today, which squares are links, its count of zero, what Work lists and in which order, what a link on Work opens, an address for an invoice email and a form behind a button. This piece changes the words inside a pill, a square and a row, and the name of one button, wherever that button then stands.
- **Piece 3 of the research** (rows that name the thing) owns the amount, the vendor, the lender and the month in a row, the reason beside "Needs a person" in a row, ages, the thing an audit entry touched, and counts on the side navigation. A phrase of this piece names no object, so that piece 3 puts the object after it. Until then two proposals to make a packet read alike. The filter **Action** lists every command of the product; a list of what the log holds needs the server and is piece 3's.
- **`g1`** owns `server/conftest.py`, the `Makefile` and `scripts/`. This piece changes none of them and adds no server test.
- **The demo.** This piece adds no data and no step to `DEMO_STEPS`. `web/e2e/smoke.spec.ts`, which `make check-prod` runs, looks for the Audit log's column by its name (`:42`) and changes with it. Every push to `main` deploys, so the hosted screens change with the merge, and the three lines of `docs/hosting/railway.md` with them.

### What the founder should see

After `make check`, signed in as the admin, for a reader in the zone of Los Angeles:

- **Today**: each of the three pills names what it counts, as in "1 association with work waiting". Taylor's square reads its items, as in "25 items waiting", and "Closed through February 2025".
- **Work**, Taylor: the bill to approve reads "DEMO-0001 · 1,250.00" and "Mar 10, 2025". Under All, each email reads "Needs a person: " and its reason.
- **Bills**: the first figure is "Unpaid", and the pills read "To approve" and "To pay" in amber.
- **Audit log**: a row reads "Made a board packet" with `make_board_packet` small under it, "Done", and a time such as "Nov 28, 2026, 1:54:19 PM PST". Resting the pointer on the time shows "2026-11-28 21:54:19 UTC". The filter **Action** holds every command in words.
- **Agents**: five runs under Agent, Subject, Status and When: "Not used", "Finalized", "Approved" and two "Needs a person". The report's run reads "Taylor Homeowners Association · January 2025". A run's trail reads "Record a bill", "Proposed" and then "Recorded a bill", "Done". On the run of the questionnaire, the step "Propose the answers" reads "Rejected by" the manager, on a quiet ground with a cross.
- **Invoice inbox**: three emails received "Mar 10, 2025". **Lender questionnaires**: the button "Add questionnaire". **Vendors**: the column "Unpaid", beside **Status** as it was. The tab **Board packets**.
- Photographs `38` to `41` are in `var/look/`. `38` shows the seven outcomes, four of them red.

On the hosted demo, after the first release that carries this piece, the card "Proposals to decide" on Work reads in words, "Record a bill", "Finalize a lender questionnaire" and "Make a board packet" among them, and on the Agents page the runs that wait read "To decide" in amber. Nothing is added to the demo's data.

## Acceptance Criteria

Each is a test that runs in `make check`, but for the second half of U3-26. No test calls a model.

- **U3-1. The table holds every command.** `web/src/commands.test.ts` reads `web/openapi.json` from the disk: the names of the table are exactly the names of its paths `/api/commands/<name>` and the four names written outside the action layer, with none missing and none more. It reads `server/accounts/bootstrap.py` and `server/portal/logins.py` as text: each holds one definition of `_audit` and exactly two calls of it, and the four calls name the four names, each a name of the table. It lists the `.py` files under `server/`, outside every `tests` and `migrations` folder, that hold `AuditEntry.objects.create`: they are the four of "Current State" and no other. So a fifth name cannot be written unseen, in those two files or in another. This is a test of the screens and not of the server, because the `web` service has the whole repository and a test of the screens reads outside `web/` already; so the piece adds no file under `server/`.
- **U3-2. The type holds it too.** `web/src/phrases.typecheck.ts`, new and never run, holds a table with one command left out under `@ts-expect-error`, and one with a name no command has under another. `tsc --noEmit` passes.
- **U3-3. The phrases.** The table equals the table of part 1, written out in the test. Each phrase begins with a capital letter, ends with no full stop, holds no underscore and is at most 60 characters; the two of a command differ; no two commands share a proposed phrase or a done phrase. The function gives each form, and for `some_new_thing` it gives "Some new thing".
- **U3-4. Work.** `Work.test.tsx`: a proposal of `record_vendor_invoice`, of `create_vendor`, of `finalize_lender_questionnaire` and of `make_board_packet` each begins its row with its proposed phrase; the row's other cells and its link are as they were.
- **U3-5. The Audit log's Action.** `AuditLog.test.tsx`: the headings are Time, Actor, Action, Outcome, Association; an entry that ended `executed` shows the done phrase and one of each other outcome the proposed phrase; under each phrase stands the name as stored in `span.command-name`; the filter **Action** holds 49 choices, "All" and the 48 proposed phrases A to Z; choosing "Add a unit" asks with `command_name=create_unit`; the requests are those the test lists today.
- **U3-6. A run's trail.** `AgentRuns.test.tsx`: the headings are When, Who, Action, Outcome; each row holds the phrase by the rule of the two forms and no name as stored.
- **U3-7. No name as stored.** `web/src/words.test.tsx`, new: Work with a proposal of every command of the table, a run with a trail entry of every command, and the Audit log with an entry of every command are drawn. Outside `span.command-name`, the text of `main` holds no name of the table and no underscore.
- **U3-8. The table of states.** `web/src/states.test.ts`: the table equals the two tables of part 2, written out in the test, each state with its words and its colour. Every state whose words are "To decide" or "Needs a person" is amber; "Rejected" and "Not used" are grey wherever they stand; red is the colour of the four outcomes that begin "Refused" or read "Failed", and of nothing else. A colour is one of five. Every state whose words the table fixes begins with a capital letter; a count of Today and the kind of an association are not such words.
- **U3-9. One place.** The same file reads the sources: no file under `web/src/pages/` or `web/src/shell/` that is not a test, but for `Bank.tsx` and `Statements.tsx`, holds `pill blue`, `pill green`, `pill amber`, `pill grey` or `pill red`. `InvoiceInbox.tsx`, `Questionnaires.tsx` and `BoardReports.tsx` export none of `STATUS_TEXT`, `STATUS_PILL`, `STATE_TEXT`, `STATE_PILL` and `LABEL_TEXT`, and `BoardReports.tsx` still exports `KIND_TEXT`. `RECONCILIATION_TEXT` of `Bank.tsx` equals the table's words for a reconciliation. The month's words of the Bank and Statements pages are written in those pages and are held to "Closed" on green and "Open" on blue by `pills.test.tsx:294-436`, as today.
- **U3-10. Each page's states.** In the pages' own files and in `pills.test.tsx`, with stubbed answers: a bill To approve and To pay amber and Paid green, on Bills and on a vendor's page; the five states of an email, in the list and beside it, "Rejected" grey among them; the four of a questionnaire, and a source marked "Source replaced" in amber; the four of a drafted report; the five of a preparation and the three of a step, a card's pill found in its head and a step's in its row, since both can read "To decide"; the eleven pairs of a run's kind and state on the Agents page, each equal to the table's; and every state the table leaves as today, a vendor's Active and Inactive among them, with the words and the class it has today. `Vendors.test.tsx:216-223` passes unchanged.
- **U3-11. The filters send what they sent.** The choices of **Status** on Bills read Unpaid, To approve, To pay, Paid, All and ask with `status=waiting`, `open`, `approved`, `paid` and with none; `?status=open` in the address still shows the bills to approve. The choices on a vendor's page, in the inbox and on the questionnaires read the table's words and send the stored values. The choices of **Outcome** in the Audit log read the seven of part 2, and "Failed" asks with `outcome=failed`.
- **U3-12. A run's steps.** A step that waits says "To decide" to a screen reader and in its result, and its row is `step waiting`. A step that proposes and is `flagged` says "Rejected" and "Rejected by" the person "on" the day in words; its row is `step rejected` and its sign `step-sign rejected`, a cross that is hidden from assistive technology and holds no text. Any other `flagged` step says "Needs a person" and is `step flagged`. The record of tasks is keyed by the schema's `Task`: a line under `@ts-expect-error` in `phrases.typecheck.ts` holds a record with one task left out. The box of a questionnaire's run reads "A lender's questionnaire was added".
- **U3-13. How a call ended.** In the Audit log and in a trail, an entry of each of the seven outcomes shows the words and the class of part 2: three grey and four red.
- **U3-14. The style sheet.** `styles.test.ts`: `.pill.red` declares `var(--red-tint)` for its ground and `var(--red)` for its words, and no border. For each of the four states of a step, the rule of its result declares the ground and the words of the colour `states.ts` gives that state, read from that file by the test: the green pair for `done`, the amber pair for `waiting` and for `flagged`, and `var(--line-soft)` and `var(--muted)` for `rejected`; and `.step-sign.waiting` declares `var(--amber-ink)` and `.step-sign.rejected` `var(--muted)`. `.command-name` declares `var(--muted)` and `white-space: nowrap`. The test of the first block's values and the test that nothing after it writes a colour pass unchanged, and the pairs `--red` on `--red-tint` and `--muted` on `--line-soft` are held at 4.5 to 1 as they are.
- **U3-15. A time in words.** `web/src/times.test.tsx`, new. For `2026-12-01T17:03:11.482913Z`: "Dec 1, 2026, 9:03:11 AM PST" in `America/Los_Angeles`, "Dec 1, 2026, 12:03:11 PM EST" in `America/New_York`, "Dec 1, 2026, 5:03:11 PM UTC" in `UTC` and "Dec 1, 2026, 10:33:11 PM GMT+5:30" in `Asia/Kolkata`; without seconds, "Dec 1, 2026, 9:03 AM PST". Each is held character for character, with a plain space before AM and PM, and no text the function writes holds a character outside those from U+0020 to U+007E. For `2026-07-01T03:30:00.000000Z` in `America/Los_Angeles`: "Jun 30, 2026, 8:30:00 PM PDT", the day before. Midnight reads "12:00:00 AM" and noon "12:00:00 PM". For each of the twelve months the day's part equals what `dayInWords` writes for the reader's day. The title of each is its UTC value as "2026-12-01 17:03:11 UTC". "yesterday", "" and "2026-12-01" come back as they are, with no title. With the browser's language stubbed to `de-DE`, each text is the same.
- **U3-16. One file builds a calendar object, and no page cuts a time.** No file under `web/src/`, outside `web/src/test/` and the files named `.test.`, but for `times.tsx`, holds `new Date`, `Date.now` or `Intl.DateTimeFormat`. No file under `web/src/pages/` that is not a test holds `.slice(0, 10)` or `.slice(11, 19)`: a day is taken from a time by `utcDay` of `packetText.ts`, which is as it was. This piece changes neither `web/src/dates.ts` nor `web/src/dates.test.ts`, and that test passes.
- **U3-17. Times on the pages.** `times.test.tsx` holds that the zone of the run is `America/Los_Angeles`. The Audit log's time and a trail's are `time` elements whose `datetime` is the value sent, whose `title` is the UTC value and whose text has the seconds and the zone; the list of runs has the minute. One test of each of the two pages draws it again under `UTC`, set for that test by the helper, and holds the other text and the same title.
- **U3-18. Days and months on the pages.** Each place of the table under "Current State", but for a packet's three, shows its day or its month in words: in `Today.test.tsx`, `Work.test.tsx`, `AgentRuns.test.tsx`, `InvoiceInbox.test.tsx`, `Questionnaires.test.tsx`, `BoardPackets.test.tsx`, `Owners.test.tsx`, `Documents.test.tsx`, `Vendor.test.tsx` and `CloseDesk.test.tsx`. A questionnaire's choices of **Figures as of** read "Feb 28, 2025" and "Jan 31, 2025" and send `2025-02` and `2025-01`. A subject of two values is written with a month in words for a report's run, and as it came for a questionnaire's run whose lender is named "2025-02".
- **U3-19. No day moves, and none is left.** `words.test.tsx` draws Today, Work, the Audit log, the list of runs, a run of each of the three kinds, the inbox with an email open, the questionnaires with a draft open and with a sheet open, the packets, the drafted reports, the owners, the documents, the vendors, a vendor's page, the close desk, Bills and a trial balance, with answers in which every free text holds no digit. In the zone of the run and again under `Asia/Kolkata`, the text of `main` holds no text of the shape of a stored day, month or time, none of the shape "N hours ago" or "N days ago" and no "yesterday", and each day the server sent as a day, and each day `utcDay` took from a time, reads the same in both zones.
- **U3-20. Counts.** `Today.test.tsx`: the three pills and a square with their nouns, "1 association" and "1 item" among them; each count is of its own state, as today. `Vendor.test.tsx`: "3 bills" under Paid and "2 bills to approve, 2 bills to pay" under Unpaid, with "1 bill" for one.
- **U3-21. The small repairs.** The button "Add questionnaire" sends the command it sent. The tab and a packet's link read "Board packets", and the list's sentence follows. Vendors and a vendor's page read "Unpaid" in three places. On Work a reason follows "Needs a person: " in an element of its own: one that is `<script>alert(1)</script>` is shown as those characters and found by them, as `Work.test.tsx:561` finds it today, and "no association is named" is shown with its first letter small.
- **U3-22. The words.** `look.test.tsx` holds Bills and the invoice inbox to the words of part 7, and the other three pages' texts are as they were.
- **U3-23. In the world.** `web/e2e/zz-words.spec.ts`, new, which issues no command, as the admin, in the world as `make check` leaves it, with the browser's zone `America/Los_Angeles`. In the Audit log no first line of a cell of **Action** holds an underscore, and every second line holds a name of lower-case letters and underscores. With **Action** set to "Make a board packet" every row's name is `make_board_packet` and at least three rows show. The first row's time has the form of part 3 and ends "PST" or "PDT"; its `title` has the UTC form; and the two name one moment, worked out by the test from the `datetime`. In a second context with the language `de-DE` and the same zone, that row's time is the same text. In a third with the zone `Asia/Kolkata`, it has the same `title` and a text that ends "GMT+5:30". The page sent nothing but the sign-in.
- **U3-24. The states in the world.** The same file: Today's pills each hold the word "associations" or "association", and Taylor's square "items waiting" and "Closed through February 2025"; the days of Taylor's bills to pay on Work are in words, are of January or February 2025 and stand oldest first, read back from their words by the test; the inbox holds one "Approved" and two "Needs a person"; the five runs read as "What the founder should see" says, newest first by their `datetime` values, and the approved run's trail holds "Record a bill", "Recorded a bill" and "Approved a proposal"; on the questionnaire's run the step "Propose the answers" reads "Rejected" and stands on the quiet ground; a bill to pay on the Bills page is an amber pill that reads "To pay"; the Vendors page has a column "Unpaid" and none "Waiting"; the tabs of Taylor hold "Board packets" and not "Packets". At 390 by 844 the Audit log, the Agents page and Today are no wider than the window, the Audit log's table scrolls inside its card, and each command's name stands on one line.
- **U3-25. Photographs.** `zz-look.spec.ts` takes the four of part 8, in order after those it takes, in the zone of Los Angeles, and its last test holds the 39 names.
- **U3-26. The gates.** `make check` exits 0 from a clean state, with the existing browser files as rule 4 edits them, and with `web/openapi.json` and `web/src/api/schema.d.ts` as they were: `make types` changes neither. `make check-prod` exits 0 from the same commit, since its browser file changes. Nothing under `server/`, `db/` or `scripts/` is changed, of `docs/hosting/` only the words of part 5, and `web/package.json`, `web/package-lock.json`, `server/pyproject.toml` and `server/uv.lock` are as they were.

## Testing Plan

Each new test carries `protects=`, `fails_when=` and `no_claim=`.

- Screens, Vitest, new files: U3-1 and U3-3 in `web/src/commands.test.ts`; U3-2 in `web/src/phrases.typecheck.ts`; U3-8 and U3-9 in `web/src/states.test.ts`; U3-15, U3-16 and the first sentence of U3-17 in `web/src/times.test.tsx`; U3-7 and U3-19 in `web/src/words.test.tsx`.
- Screens, Vitest, existing files with the edits rule 4 lists: U3-4 in `Work.test.tsx`; U3-5, U3-11, U3-13 and U3-17 in `AuditLog.test.tsx`; U3-6, U3-12, U3-13 and U3-17 in `AgentRuns.test.tsx`; U3-10 and U3-18 in the pages' own files and `pills.test.tsx`; U3-14 in `styles.test.ts`; U3-20 in `Today.test.tsx` and `Vendor.test.tsx`; U3-21 in `Questionnaires.test.tsx`, `Shell.test.tsx`, `Vendors.test.tsx` and `Work.test.tsx`; U3-22 in `look.test.tsx`.
- Browser: U3-23 and U3-24 in the new file, U3-25 in `zz-look.spec.ts`, and the edits of rule 4.
- After the tests pass, at least eighteen deliberate breaks, one at a time, each restored, with the test that caught it; a break no test catches gets a test. Among them, each with the criterion that must catch it:
  1. a command left out of the table (U3-1, U3-2);
  2. a name in the table that no command has (U3-1, U3-2);
  3. `take_portal_link` left out (U3-1);
  4. a third call of `_audit` added to `server/accounts/bootstrap.py`, with a name the table lacks: the one break made outside `web/`, restored like the others (U3-1);
  5. a done phrase the same as its proposed phrase (U3-3);
  6. Work printing a proposal's title as it came (U3-4, U3-7);
  7. the done phrase shown for a call that was refused (U3-5);
  8. the name as stored taken off the Audit log (U3-5);
  9. the filter **Action** sending a phrase (U3-5);
  10. a trail printing the name as stored (U3-6, U3-7);
  11. "To decide" drawn blue in the inbox (U3-8, U3-10);
  12. "Rejected" drawn red in the inbox (U3-8, U3-10);
  13. `pill blue` written in `Questionnaires.tsx` again (U3-9);
  14. a drafted report that waits left "Waiting" (U3-10);
  15. the choice "To pay" asking with `status=paid` (U3-11);
  16. a rejected step read out as "Needs a person" (U3-12);
  17. a step that waits left on the blue tint (U3-14);
  18. "Failed" drawn grey (U3-13);
  19. a colour written in the rule of `.pill.red` (U3-14, by the test that nothing after the first block writes one);
  20. a time written in UTC on its face (U3-15, U3-17);
  21. the zone's name left off (U3-15);
  22. the space `Intl` writes before PM left in the text (U3-15);
  23. the language left to the browser (U3-15, U3-23);
  24. the `title` holding the reader's time (U3-17);
  25. the seconds dropped from the Audit log (U3-17);
  26. a day on Work written through a `Date`, so that a reader west of UTC sees the day before (U3-16, U3-19);
  27. a month left as stored on Today (U3-18, U3-19);
  28. a lender named "2025-02" written as a month (U3-18);
  29. the amber pill of Today counting items (U3-20);
  30. "1 associations" (U3-20);
  31. the button left "Take in" (U3-21);
  32. a reason given a capital letter by the page (U3-21);
  33. a word added to the invoice inbox (U3-22).

Estimate: about 32 new Vitest tests in five new files, the edits to 20 existing Vitest files, one new browser file of four tests, one new test of photographs, and the edits to 14 browser files.

## Shared files this piece may change

| Path | What changes |
|---|---|
| `web/src/pages/Today.tsx` | the words of the three pills and of a square; the month in words |
| `web/src/pages/Work.tsx` | a proposal's phrase; days and months in words; the frame of a reason; the reconciliation's words from `states.ts` |
| `web/src/pages/AuditLog.tsx` | the column and the filter **Action**; the outcomes' words and classes; the time |
| `web/src/pages/AgentRuns.tsx` | a run's state from `states.ts`; **Status**; the trail's **Action** and outcomes; the steps' words, classes and the fourth sign; the record of tasks; days, months and times |
| `web/src/pages/InvoiceInbox.tsx`, `Questionnaires.tsx`, `BoardReports.tsx`, `CloseDesk.tsx` | states from `states.ts`, and the exports part 2 names; days in words; on the questionnaires the button's name and "Source replaced" |
| `web/src/pages/Bills.tsx`, `Vendor.tsx`, `Vendors.tsx` | a bill's states; "Unpaid"; the two notes of a vendor's figures; days and a month in words on a vendor's page. A vendor's **Status** keeps its words and its heading |
| `web/src/pages/BoardPackets.tsx`, `Owners.tsx`, `Documents.tsx` | a day in words; on the last two, a state's class from `states.ts` |
| `web/src/pages/BoardPacket.tsx` | the words of its one link, and nothing else |
| `web/src/pages/TrialBalance.tsx`, `Associations.tsx`, `web/src/shell/AssociationHeader.tsx` | a state's words and class from `states.ts`. No word changes |
| `web/src/shell/Shell.tsx` | the label of one tab (`:61`) |
| `web/src/styles.css`, `web/src/styles.test.ts` | `.pill.red`, `.command-name`, and the rules of a step's sign and result (`styles.css:2647-2670`), with no colour written and no value added |
| `web/vite.config.ts` | one line in its `test` block (`:13-17`): `env: { TZ: "America/Los_Angeles" }`. Nothing else |
| `web/src/test/helpers.tsx` | may gain one function that sets another zone for the length of a test. Nothing it has changes |
| `docs/hosting/railway.md` | the words of part 5 at `:179`, `:180` and `:183`, and nothing else in that file |
| the existing tests rule 4 names | as rule 4 says |
| `docs/progress/u3-one-set-of-words.md`, `docs/decision-logs/0059-u3-choices.md` | new, the build's own |

New: `web/src/commands.ts`, `web/src/commands.test.ts`, `web/src/phrases.typecheck.ts`, `web/src/states.ts`, `web/src/states.test.ts`, `web/src/times.tsx`, `web/src/times.test.tsx`, `web/src/words.test.tsx`, `web/e2e/zz-words.spec.ts`.

Not changed: everything under `server/`, `db/` and `scripts/`; the `Makefile`, a Compose file, a `Dockerfile`; `docs/design/look.html`; `web/openapi.json` and the four files of `web/src/api/`; `web/src/dates.ts` and `web/src/dates.test.ts`; `web/src/money.ts`, `web/src/idempotency.ts`, `web/src/App.tsx`, `web/src/test/setup.ts`, `web/playwright.config.ts`, `web/playwright.close.config.ts`; `web/src/pages/Bank.tsx`, `Statements.tsx`, `statementTables.tsx`, `packetText.ts`, `SignIn.tsx` and `board-packet-v1.sample.json`; everything under `web/src/portal/`; `web/src/App.test.tsx`, `web/src/closeDeskFiles.test.ts`, `web/src/shell/AssociationHeader.test.tsx`, `web/src/pages/Bank.test.tsx`, `Statements.test.tsx` and `TrialBalance.test.tsx`; `web/e2e/bank.spec.ts`, `statements.spec.ts`, `trial-balance.spec.ts`, `documents.spec.ts`, `zz-print.spec.ts`, `zz-small-window.spec.ts`, `zz-staff.ts`, `zz-vendor-choice.ts` and `zz-portal-mock.ts`; `web/package.json` and its lock file; every spec; `CLAUDE.md`.

## Rules for this piece, on top of the parent's

1. The screens only. No endpoint, no command, no table, no column, no migration, no index and no dependency is added, and no file under `server/`, `db/` or `scripts/` is changed. If a phrase or a state cannot be had without one, stop and report.
2. What is stored and what is sent stay. Every request a page sends, every value a filter sends and every address a page reads is the one of today. Only words and classes change.
3. Stored text is shown as stored. A reason, a subject, a description, a sentence of a report and an answer's value are shown character for character, as text, and never set as HTML. No code reads one for anything but to show it.
4. An existing test is changed only in the places below, each change listed in the progress file with its file, line and reason; any other change to an assertion, a query or a stub of an existing test is a reason to stop and report. No test is weakened, skipped or deleted. A test that held an order by the text of stored days or times holds the same order by the days or by the `datetime` values. A test that held that a word is absent looks for the word that word became, so that it still proves something. A comment or a test's title that names a changed word may be brought to it, in a file this list names, and needs no line here. The zone is fixed by the config, so no existing test gains an import or a call for it; an import changes only where reason (g) says so. Lines are of `main` at `d0a9767`. The reasons: **(a)** a command is written as its phrase; **(b)** a state has its one name and its one colour; **(c)** a day or a month is in words; **(d)** a time is in the reader's zone; **(e)** a count has its noun; **(f)** one of the repairs of part 5; **(g)** a page's table of states is gone, and the test imports the table of `states.ts`.
   - `web/src/pages/AuditLog.test.tsx`: `:41-54` (a, b, d); `:94`, `:132`, `:178`, `:184`, `:214`, `:219` (a: a row is found by its phrase); `:135`, `:151`, `:186` (f); `:141-150` (b); `:152` (a: the filter holds 49 choices); `:154-155` (a: the filter's choices and their order).
   - `web/src/pages/AgentRuns.test.tsx`: `:11-23`, `:764-774` (g); `:188`, `:718` (f); `:194`, `:200`, `:724` (d); `:284-325` and `:371-377` (a, b, c, d, f); `:340` (c); `:412-414`, `:419-420`, `:656`, `:660`, `:663`, `:1051-1053`, `:1057-1058` (b); `:437-441`, `:963`, `:1213-1216` (b, c: "Rejected", `step rejected` and its sign); `:688`, `:1287`, `:1328` (c); `:909-944`, `:953-954`, `:977-1006` (a, b, c, d, f); `:1043`, `:1081`, `:1124`, `:1157`, `:1183`, `:1210`, `:1237`, `:1291` (c: a month); `:1091`, `:1097`, `:1134`, `:1161`, `:1188` (c: a day); `:1296`, `:1327` (f).
   - `web/src/pages/Today.test.tsx`: `:100-102`, `:130-132`, `:151-152`, `:159`, `:219-223`, `:227-231`, `:281`, `:292` (c, e).
   - `web/src/pages/Work.test.tsx`: `:255`, `:264`, `:641`, `:650`, `:659`, `:676`, `:680` (a); `:257`, `:266`, `:280`, `:289`, `:303`, `:317`, `:326`, `:340-341`, `:349-350`, `:362`, `:364`, `:376`, `:378`, `:450`, `:506`, `:652`, `:661`, `:678`, `:682` (c); `:279` (f). `:561` is not changed.
   - `web/src/pages/InvoiceInbox.test.tsx`: `:291-293` (b, c); `:301`, `:312`, `:366` (b); `:365`, `:371` (c).
   - `web/src/pages/Questionnaires.test.tsx`: `:491`, `:722`, `:838` (f); `:540`, `:1227`, `:1472`, `:1709`, `:1750` (c); `:627-628`, `:911`, `:913`, `:1706` (b, c); `:638`, `:648`, `:1858`, `:1872` (b); `:941`, `:1063`, `:1386`, `:1882` (b: "Source replaced"); `:915`, `:1546`, `:1605-1606`, `:1630`, `:1712` (c).
   - `web/src/pages/BoardReports.test.tsx`: `:466`, `:496`, `:535`, `:773`, `:1032`, `:1061`, `:1113`, `:1343` (b); `:323`, `:1355`, `:1358`, `:1359` (f).
   - `web/src/pages/BoardPackets.test.tsx`: `:268`, `:272`, `:276` (c); `:855`, `:916`, `:922`, `:980` (f). `web/src/pages/BoardPacket.test.tsx`: `:150`, `:961`, `:1072` (f), and no other line.
   - `web/src/pages/CloseDesk.test.tsx`: `:449-450`, `:760`, `:768` (c); `:462`, `:467-473`, `:479`, `:849`, `:873-875`, `:1228`, `:1237`, `:1272` (b).
   - `web/src/pages/Owners.test.tsx`: `:197`, `:282`, `:289`, `:607`, `:660` (c). `web/src/pages/Documents.test.tsx`: `:438`, `:484`, `:503` (c).
   - `web/src/pages/Vendors.test.tsx`: `:128` (f), and no other line. `web/src/pages/Vendor.test.tsx`: `:337-338`, `:354-355`, `:374-375`, `:384-385` (e, f); `:456` (f); `:476-478`, `:495`, `:506`, `:513`, `:517`, `:524-525` (c); `:501`, `:512`, `:538`, `:545`, `:575`, `:588` (b).
   - `web/src/pages/Bills.test.tsx`: `:442-444`, `:610`, `:621`, `:667-669`, `:682`, `:708`, `:888`, `:1420`, `:1432`, `:1441`, `:1492`, `:1507`, `:2228` (b).
   - `web/src/pages/Associations.test.tsx`: `:388`, `:722` (f). `web/src/shell/Shell.test.tsx`: `:75`, `:94`, `:99`, `:105`, `:295`, `:297`, `:790` (f).
   - `web/src/look.test.tsx`: `:505`, `:517-519`, `:540`, `:561`, `:744`, `:759`, `:792` (b); `:752`, `:756`, `:760`, `:764`, `:768`, `:790`, `:804`, `:828` (c).
   - `web/src/pills.test.tsx`: `:116-119`, `:183`, `:192` (b: a bill); `:244` (b: an email); `:484` (c); `:545` (b: "Done"); `:802`, `:808`, `:815`, `:819-820`, `:823` (b: a card's pill is found in its head and a step's in its row, and a pill that stands in no cell is not asked for its cell).
   - `web/src/styles.test.ts`: `:332` (the comment counts five pills) and `:589-596` (the list of a pill's selectors that have no border gains `.pill.red`).
   - Browser: `web/e2e/bills.spec.ts:178`, `:200`, `:219`, `:230` (b); `invoice-inbox.spec.ts:82`, `:88`, `:103`, `:114`, `:148` (b); `lender-questionnaire.spec.ts:104`, `:112`, `:125`, `:196` (b), `:124`, `:132`, `:172`, `:191` (c) and `:246` (f); `board-report.spec.ts:130` (b), `:109`, `:205` (f) and `:218` (c); `board-packet.spec.ts:158`, `:282`, `:296`, `:312` (f); `portal.spec.ts:266` (c); `smoke.spec.ts:42` (f); `zz-navigation.spec.ts:23`, `:168`, `:179` and `zz-association-in-view.spec.ts:32` (f); `zz-bills-trial-balance.spec.ts:142`, `:232`, `:244`, `:255` (b); `zz-vendors.spec.ts:143`, `:149` (e) and `:145`, `:148` (f); `e2e-close/close-desk.spec.ts:216`, `:269` (b).
   - `web/e2e/zz-work.spec.ts`: `:80`, `:85-87` (e); `:82`, `:127`, `:174`, `:227`, `:229`, `:356`, `:366`, `:409`, `:424`, `:454`, `:463` (c); `:134-137` (c: the days are read back from their words, and are still held to their order and to January or February 2025); `:244-245`, `:385-386`, `:443-444` (d: the order is held by the `datetime` values); `:239-242`, `:264`, `:439-441`, `:484-486` (a, b); `:408` (f); `:419`, `:461` (b: "Rejected").
   - `web/e2e/zz-look.spec.ts`: `:496` (b); the count in its head comment (`:14-15`); four names more in `NAMES` (`:30-66`); the zone beside the viewport (`:71`); and the new test before its last (`:562-567`).
5. The look rules bind. No colour is written outside the first block and no value is added to it; no image, font or icon file; a state is a pill by the table of the look spec; a table stands in a card that scrolls sideways; a test finds a link by its name in `main` or in a `nav` by its name. The words change by part 7 and no other word of any page changes.
6. One place for each. No page writes a state's words or its class, cuts a stored time, or prints a command's name but under its phrase in the Audit log.
7. `web/src/pages/statementTables.tsx`, `packetText.ts` and the days of a packet's page are not changed, so a packet of version 1 reads as it did, but for the name of its link (packet rule 2).
8. The new browser file stands in `web/e2e/`, issues no command and names nothing of the close desk (close rule 9).
9. No model is called. Every command of the build runs with `ANTHROPIC_API_KEY` exported empty in its shell.
10. Made-up data only, addresses at `example.com` only, and nothing copied from another product.
11. Choices this spec leaves open go in `docs/decision-logs/0059-u3-choices.md`. Progress goes in `docs/progress/u3-one-set-of-words.md`: the edits made to existing tests with their lines, the comments and titles brought to the new words, the paths changed, the two texts of `look.test.tsx` line by line against today's, the deliberate breaks, what was looked at in the photographs, what was not verified, and the text proposed for `CLAUDE.md`.

## Known limits accepted for this piece

- A staff member is still an email address everywhere. The product holds no name.
- A reason is the stored text. The stand-in's reasons stay fragments after "Needs a person:", and a model's own reason reads as the model wrote it.
- Text the server stores or sends as a sentence keeps the days and months written in it: an email's subject and body, a report's sentences, an answer's value, a bank line's description, an entry's memo, and the detail of a condition of a close, which names a month as stored.
- **One proposal a person turned down, three readings.** An email and a step read "Rejected" in grey. A drafted report and a preparation of a close read "Not used" in grey, because the same stored state is also a draft that a person replaced by a changed one. A questionnaire whose draft was rejected reads "Needs a person" in amber: that is the server's rule for a questionnaire's state, and it is right by the colour, since a person must still answer it. Nothing on the questionnaire says that a draft was rejected; the reason beside "Needs a person" is piece 3's.
- **An email that is "New" is blue and is listed on Work among those that wait for a person**, with "Not coded yet". What Work lists is the server's and piece 2's.
- **A day and a time of one event can differ on one page.** On the page of a run a step names the UTC day of a decision or of a finalizing, which is all the server sends, above a trail in the reader's zone: for a reader in Los Angeles after four in the afternoon the step can name the day after. The same holds between Work, which shows a proposal's UTC day, and the Audit log. The repair needs the server to send the time and is not this piece's.
- A day the page takes from a time is the UTC day, as today: the day a packet was made, the day a sheet was finalized, the day a link expires. A reader west of UTC can see the day after their own.
- A board packet's own days stay as stored, and neither this piece nor the sibling owns them. The Bank page and the Statements page are the sibling's. The owner portal keeps its own.
- A time is in the browser's zone, with no setting for it. Outside the zones `en-US` has a short name for, the name is an offset. The UTC value is in a `title`, which a keyboard and a touch screen do not show; it is also in the element's `datetime`.
- No relative time. A row does not say how long a thing has waited.
- A phrase names no object. Two proposals to make a packet read alike on Work, and runs of like rows in the Audit log still read alike, until piece 3.
- The filter **Action** holds 48 commands, whether or not the log holds an entry of each.
- A row of the Audit log is two lines tall.
- "Proposed" in the Audit log says that a proposal was made, not that it still waits.
- A preparation of a close that waits shows an amber pill for itself and one for each of its steps, all reading "To decide". The default view of Bills is amber on every row.
- On a vendor's page "To pay" stands beside "Approved" as the heading of the day of approval. Both are right; they are close.
- A vendor's "Active" is green and says nothing of whether the vendor is fit to be paid. A later piece takes it away.
- A unit is "a unit" in a phrase and "Home" on the lender questionnaires. An email is "received" and a questionnaire "added".
- The Audit log still says "system" and "Company", the tab still says "Bank" over "Bank reconciliation", and Today still shows a count of zero.
- While `Bank.tsx` and `Statements.tsx` are the sibling's, the words of a month's state and of a reconciliation stand in two places, held together by tests.
- The red pill has the colours of an error. Its contrast is 4.7 to 1 by the two values, and the test holds 4.5.
- `docs/design/look.html`, the drawing of the look, keeps five lines of the old words. It is a drawing and no page.
- The tests of the screens run in one zone. A test that would pass only there is caught by the browser file, which runs in two.
- How the pages look is judged from the photographs, in Chromium only, in one zone.

## Rollback Plan

Revert the merge. The piece adds no data and no migration, and changes nothing the server stores or sends. The pages read as before.

## Effort Estimate

About three days. The three tables and their tests are half a day. The seventeen pages, the header and the shell, with their own tests, are a day and a half: most of it is bringing the existing tests to the new words. The browser files, the photographs and the two gates are a day. No paid call.

## Out of Scope

- The order of Today, which squares are links, its count of zero, what Work lists, what a link on Work opens, an address for an invoice email, and a form behind a button (piece 2).
- An amount, a vendor, a lender or a month in a row, a reason in a row, ages, the thing an audit entry touched, a filter built from what the log holds, and counts on the side navigation (piece 3).
- How money is written, the Bank and Statements pages with their dates, and a day in full (`u6`, the sibling).
- A vendor's **Status** and what stands there (the vendors' records).
- The days of a board packet's own lines.
- A name for a staff member, which needs a column and a migration.
- Whole sentences for the stand-in's reasons, and the time behind a decision's day, which are the server's.
- Relative time, a setting for the time zone, and a label on a day that has none (the days of Work, a document's day).
- The owner portal.
- Any endpoint, any command, and `CLAUDE.md`, which is the founder's.

## Related

- `docs/decision-logs/0058` (the nine pieces of the research), `docs/decision-logs/0055-the-screens-a-person-meets-first.md` (the other pages follow in one later piece)
- `docs/specs/u1-the-association-in-view.md`, `docs/specs/u2-bills-and-trial-balance.md` (`dates.ts`), `docs/specs/u6-money-pages.md` (the sibling)
- `docs/specs/d1-look-of-the-screens.md` (the pills, the values, the photographs)
- `docs/specs/m2-2-work-in-view.md` (an item carries names and values, and the page words it), `docs/specs/c1-agents-in-view-and-small-repairs.md` (the runs)
- `docs/specs/m0-2-actions-audit.md` (the commands, the seven outcomes)
- `docs/specs/m4-1-invoice-agent.md`, `docs/specs/m4-6-lender-questionnaire.md`, `docs/specs/m4-4-board-report-agent.md`, `docs/specs/m4-5-1-close-desk.md` (the states of each agent's page)
- The research of 2026-11-28, outside the repository: `homeagent-research/reports/Homeagent staff screens improvements.md` and the notes it rests on

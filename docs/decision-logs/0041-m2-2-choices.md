# 0041: Choices made while building the work in view

Date: 2026-11-28
Decided by: the implementing agent, inside the room `docs/specs/m2-2-work-in-view.md` leaves. Nothing here was put to the founder item by item. Items 6, 23, 25, 33 and 41 are the ones to look at first: what a target holds for a page that has no association, the words a page says while it loads and when it fails, which the spec does not give, a kind's card as a table with no column headings, the joining words of a step's result, and that the four new photographs are of the whole page.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The three rules, each in one place

1. **A bill's status and whether a reconciliation is current are in `server/ledger/status.py`**, the "module of `server/ledger/` beside" `api.py`: `bill_status(approved, paid)`, the same rule as a condition of a statement, `BILL_STATUS_SQL`, which moved there from `api.py`, and `reconciliation_is_current(stored, statement_closing_cents, books)`. `_bill_out`, `list_bills` and `reconciliation_body` call them.
2. **`BILL_STATUS_JOINS` stands beside the condition.** The condition names a bill's approval `a` and its payment `p`. The bills endpoint's own statement joins them itself, as it did, because it also reads their columns; the two statements of the work items take the joins from the constant. The rule is in one place; the two joins are written twice.
3. **An email's status stays in `server/agents/api.py`**, which is the one file of that app the spec's table names: `email_status`, which was `_status`, and `emails_with_status`, which is `_codings_of_status` with the list endpoint's inline filter for `new` taken into it, so that the query knows all five statuses. It gives a `Q`, so that two statuses can be joined with `|`.
4. **The actor's label is `actor_labels(entries)` in `server/audit/api.py`**: it gives each entry's label by the entry's id, and holds both the reading of the names and the rule, which was inline. The audit log and a run's trail call it.
5. **"The latest reconciliation of a statement" is not lifted**, since the spec names three rules. `server/work/items.py` takes the latest by id, as `reconciliation_view` does. `test_the_work_items_and_the_bank_page_agree_on_every_reconciliation` holds the two together for a statement with a stale reconciliation after a current one and the other way round.

### The work items and the two endpoints

6. **A target names an association only when its page is a page of an association.** For `bills`, `bank`, `trial-balance` and `board-packets` the target holds `association_id`; for `invoices` and `audit` it is null, also when the item has an association, as a proposal of an invoice coding has. `period` is in the target for `bank` and `trial-balance`, the two addresses that hold one; a packet's item has its `period` and its target has none. The item's own `association` is what the page names the link by.
7. **An item carries no id**, as the spec's example has none. Its place in its kind is by its date and then by the id of the row it is: the proposal, the email, the bill, the statement, the month.
8. **A proposal's date is the day of `created_at` in UTC**, and an email's `title` is null when its subject is empty.
9. **`unplaced` on the board is the number of items of no association in both scopes**, since `mine` and `all` both hold them.
10. **Asked for `mine`, a staff member with no association gets no association and the items of none.** Only with no scope asked for is the answer `all` for them.
11. **A scope that is not one answers 422 with an association as well**: the request is refused before the association is looked at.
12. **An id that is no association of the company answers 404 whatever it is the id of**, a vendor's among them.
13. **`work` has no `apps.py`**: it has no model and registers no command.
14. **Bills are counted and listed by two statements of SQL**, as the bills endpoint lists them; proposals and emails through the ORM; statements, months and packets are read whole for the scope and worked out in Python, since whether a reconciliation is current cannot be asked of the database.
15. **A query whose list of ids is empty is not sent.** So the number of queries is the same for 3 and for 30 associations without books, and differs by a fixed few between a company with no statement of an open month and one with some.

### The runs

16. **A run's id is its kind written with hyphens, a colon and the row's id**: `invoice-coding:<coding id>`. `RUN_KINDS` is a tuple of the kinds, and an id is answered only when it begins with a kind of it. Only the form the list gives is answered: an id in upper case, with no kind, or with the kind written `invoice_coding` answers 404.
17. **The path's parameter is `run_id`**, as the other endpoints name theirs; the spec writes `{id}`.
18. **A run's `outcome` is typed as the four statuses of a coded email**; `new` cannot be one.
19. **The four steps of a proposal and `propose_bill` are given when the coding has a proposal, and `code_invoice` when its outcome is `needs_person`.** The database holds the two to each other.
20. **Who decided and when is null where the record does not say.** The two commands always store both, so this is not reached today.
21. **The trail's two idempotency keys are written in `server/agents/api.py` again**, since `server/agents/invoice.py`, which makes them, is not a path the spec's table names. `test_a_runs_trail_holds_its_audit_entries_oldest_first` makes its runs with the runner, and fails if the runner's keys change.
22. **The list reads a page's emails, agents and proposals by id**, as the inbox's list does, and joins nothing.

### The three pages

23. **A page says what the others say while it loads and when it fails**: "Loading the board…", "Could not load the board." with **Try again**, and the same for the work, the runs and a run. The spec gives no words for either state.
24. **Mine and All are two links in a paragraph**, `p.scope-links`, drawn as a pair of which one is filled, and not a `nav`: a `nav` would need a name, which is a word. A scope in the address that is not one is not passed on.
25. **A kind's card is a table with a caption and no column headings.** The caption is the kind's name and its count, and is the head of the card; the four parts of a row have no heading, since the spec gives no words for them. The first cell is the row's heading.
26. **On the board the three counts are pills in the colours of the squares**: amber, green and grey. A square's own state is text in the square, not a pill: a pill of the tint's own colour would not show on it.
27. **A square's text is in the ink of its tint**: `--amber-ink`, `--green-ink`, and `--muted` on `--line-soft`. Those are three of the sixteen pairs the style sheet's test holds to 4.5 to 1, so no pair and no value is added. A step's result is on its tint in the same way, and the box of a run is `--primary-ink` on `--primary-tint`.
28. **The rule around a square that is the asker's is a border of 2px in `--primary`.** Every square has a border of that width, so that none is a different size.
29. **A bill's detail is its number, " · " and its amount; a bank account's is the month and the state as an amber pill**, with the words of the bank page, which that page now takes from the same place.
30. **`/agents` and `/agents/:runId` are one component**, as the documents' two routes are. Its title is "Agents" on both; the agent's name is the second heading of a run.
31. **The box of a run is three lines**: "An invoice came by email"; "From", the address, " · " and the day; and the subject. It is the drawing's own box for what an agent did: the primary tint with a rule at its left.
32. **A step's sign is SVG in the page's own file**: a tick, a clock, a warning sign, in `--green`, `--primary` and `--amber-ink` by the style sheet.
33. **The joining words of a result**: an account as the inbox shows one; an invoice as its number, " · ", its date, " · " and its amount; "Approved by" or "Rejected by", the email, "on" and the day, as the bank page writes "on" before a day.
34. **The trail is drawn as the audit log's table is**, with its class and its quiet pill. The audit log's way of writing a time is written again in the page: `AuditLog.tsx` is not a path the spec's table names.
35. **A run's address holds its id as it is**: `/agents/invoice-coding:<id>`.
36. **The three icons**: a leaf of a calendar for Today, a list with ticks for Work, a spark for Agents. **Every link of Main is marked on its own address and on every address under it**, as the three were. The spec asks that of Agents; for Today and Work there is no address under their own.
37. **Below 900px the row of links hides its scroll bar and the filled link casts no shadow**, since a row that scrolls would cut the shadow off. The row keeps 4px of room around its links, so that the last comes wholly into view and the keyboard's outline is not cut off.
38. **A kind's table has one fixed layout**, so that the four parts of a row stand in the same places in every card, and a least width of 46rem, so that in a narrow window it scrolls inside its card and a bill's number is not broken at its hyphens. A long name in the first cell wraps. The runs' table has a least width of 40rem for the same reason.
39. **Below 900px the board's squares are narrower**, at least 150px where they are at least 196px on a wide window, so that two stand side by side on a telephone.

### The tests

40. **The new routes are held in the new pages' own tests.** Each draws the app at its address and reads the side navigation. `web/src/shell/Shell.test.tsx` is changed for the six links alone; its list of twelve routes is as it was.
41. **The four photographs are `15-today`, `16-work`, `17-agents` and `18-agent-run`**, taken in a test of their own after the owner's home, so that the fourteen keep their names. **Each is of the whole page**, where the fourteen are of the window: the board is in the order of the names, so the one square that waits after `make check` is below the foot of a window of 1440 by 960, and an association's work is longer than the window too.
42. **`web/e2e/zz-work.spec.ts` signs in as the admin**, who is assigned no association, so that the board with no scope asked for is All.
43. **Each page's source is read by a test** for an inline style, a colour, another origin and HTML set from text (W-12, rule 5).
44. **In a small window a link of Main is brought into view before it is held to be wholly in the window.** Six links do not fit 390px side by side, and the spec has them scroll in the bar's own row. `web/e2e/zz-small-window.spec.ts` gains that one step for each link; `web/e2e/zz-work.spec.ts` holds that the row scrolls, that the six stand in one row and that the page does not move.

## Why

The spec is the authority; where it is silent the existing code was followed: the inbox's list for paging, the bills endpoint for counting bills, the documents' page for two routes in one component, the bank page for its words.

## Tradeoffs accepted

- Item 6: a proposal of an invoice coding belongs to an association and leads to the inbox, which is a page of the company; its target names no association.
- Item 25: a table with no column headings says less to a screen reader than one with them.
- Item 21: the two keys are in two files.

## Revisit

When the lender agent's piece and this one are both on `main`: `RUN_KINDS` gains its kind, the list then holds runs from two tables, and the trail's keys want one home.

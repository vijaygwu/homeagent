# 0053: Choices made while building M4 agent 5, first piece: the close desk

Date: 2026-11-28
Decided by: the implementing agent, inside the room `docs/specs/m4-5-1-close-desk.md` leaves. Nothing here was put to the founder item by item. Items 9, 14, 16, 19 and 24 are the ones to look at first: a router that takes two lines where the spec says one, what the fixture gained and did not, the page's sentences for a step that was not carried out, where the page says who approves, and how the proof of CD-8 compares two ways of closing one month.

## Decision

Each item is a place where the spec is silent, leaves the choice to the builder, or met code the spec did not know. The piece is built to the spec as it stood on `main` at `beb450b`. No item changes what an acceptance criterion requires. No model is called anywhere in the piece.

### The close's conditions

1. **`close_conditions` is a generator.** It yields one `CloseCondition` for each check and reads nothing for a condition until the one before it has been taken, which is how "a condition is worked out only when it is asked for" is kept. The handler loops over it and raises at the first that does not hold; the sheet takes all of it into a tuple.
2. **What a condition carries.** `code`, `holds`, `detail`, and for `not_reconciled` the bank account's id and name as two plain fields, so that the sheet and the endpoint need no second read. `detail` is the first problem, cut to 200 characters, for a `not_tied` that does not hold, and null when it holds; for `not_reconciled` it is the account's name, cut the same way, whether or not it holds; for the other two it is null, and the refusal's detail is then its code, as it was.

### The sheet

3. **Lines taken in this reading.** A line is `by_rule` when `journal_lines_for` gives lines that `accounts_for` accepts and none of them is in the set of journal lines an earlier `by_rule` line of the same statement took. That set stands in for the matches `match_bank_statement` inserts as it goes; CD-2 holds the two to each other.
4. **A fee or an interest line that is not `to_record` is `unplaced`**, never `by_rule`: a fee on the reserve account, interest on the operating account, and either in a ledger that lacks the other account. `record_bank_item` would refuse each as `no_account_for_item`.
5. **What is hashed, in so many words.** `{"month": "YYYY-MM", "entries": n, "accounts": [...]}`, each account `{"bank_account_id", "statement_id", "closing_balance_cents", "line_count", "items": [{"line_no", "kind", "amount_cents"}], "ledger_balance_cents", "deposits_in_transit_cents", "outstanding_payments_cents"}`, ids as text. `figures_sha256` is the SHA-256 of that as one line of the world's canonical JSON, with its line feed (`world.generator.dump_line`), as the board report's sheet is hashed. An association with no bank account has an empty list of accounts and a hash.
6. **The figures after the steps take a `by_rule` line's journal lines out by their ids**: each line of `figures`' two lists that a `by_rule` line takes is subtracted from its total. A rule finds no line of the opening entry, so every taken line is in one of the two lists.
7. **`readiness_of` is a function of its own**, of the month's last day, the day handed over, the conditions and the accounts. It is what CD-3 hands made-up figures to for `out_of_balance`, which clean books cannot be brought to by commands: with every line soundly matched, rule 9's equation is an identity.
8. **The database's date** is read with `database_date` of `ledger/commands/approve_vendor_bill.py`, which the ledger already has.

### The table and the command

9. **The router takes two lines in `server/homeagent/api.py`**: its import and its `add_router`, as every other router there has. The spec's table says "one line for the new router". Ninja would take the router by its dotted name in one line; that would be the only router added so.
10. **A row that needs a person keeps an empty list of steps, and null for the sheet and the hash.** The database holds each: `steps` is an array in every row, empty exactly when the outcome is `needs_person`; `sheet` and `figures_sha256` are null exactly then.
11. **`number` is one more than the month's highest number**, for a prepared month and for one that needs a person alike. The database holds a number to 1 or more and to one row for an association, a month and a number.
12. **A preparation has at most 1,005 steps**, in the payload and in the database: an association has at most two bank accounts, a statement at most 500 lines, and each account one matching and one reconciliation; then the close.
13. **What `log_close_preparation` checks, and what it leaves to others.** Its four refusals are the spec's. `proposal_mismatch` also covers a proposal named by two steps. A step whose proposal does not exist ends `not_found`, by the action layer's own check of references, before the handler. A number that is taken ends `duplicate`, by the table's key. The command does not ask whether the month is the association's earliest open month: the spec does not, and only the runner calls it.
14. **The fixture gained the one command and nothing else.** `build_company` logs the row as its last command. `CompanyData` has no new field and the fixture's long docstring is as it was, at the brief's word ("the one row in `build_company` that the spec allows and nothing else"): the tests that need the row read it from the table.

### The runner and the commands

15. **The agent is made only for a month that is proposed**, inside that month's transaction, as the board report's runner makes its own (0046, item 25). A run that prepares nothing executes nothing, not even `create_agent`; and when a call ends anything but `proposed`, the agent made in that transaction goes with it.
16. **Two places look at `auto`** (as 0046, item 26). `prepare_closes` stops before it lists the associations. `prepare_month`, handed one association, looks again once it holds the lock: for the runner it stops the run, and for the seed it writes nothing and says why, so that a release never fails for it.
17. **Associations are ordered by name as Python compares text**, by code point, and then by id (as 0046, item 27).
18. **What a run prints.** One line for each association looked at: `<name> <month>: prepared as number N, K steps proposed`; `<name> <month>: needs a person (<reason>), logged as number N`; or `<name> <month>: not prepared: <why>`, where the reasons are fixed sentences of `server/agents/close.py`. An association at `off` has no month in its line: its sheet is not read. `prepare_closes` ends with a line of three counts.
19. **`seed_close_desk` exits 1 for a `--period` that is not a month**, as well as for an association the world does not have and a month its ledger does not have. A month that needs a person is logged by it, with exit 0.
20. **`import_statements` is a function beside `reconcile_month`, which is not touched.** It builds the same payload with `_statement_payload` and the same key with `idempotency_key`; the key's last part, `<association key>:<account>:<period>`, is written out a second time. CD-11 holds the two to each other: `reconcile_month` run after it must find both imports as replays. The command exits 1 unless both imports end `executed`, as `reconcile_month` exits 1 unless every command does.

### The endpoint

21. **The preparations are listed by month, the newest first, and within a month by number, the highest first.** Months are prepared in order and numbers rise, so this is "the newest first", and it does not rest on a time: every row of one transaction has one `created_at`.
22. **`after` holds the four figures of the spec's table**: the books' balance, the deposits in transit, the outstanding payments and the difference. The statement's closing balance is in `statement`. A line of `to_record` and `unplaced` is a `BankLineOut` of the bank's endpoint, with `matched` false.
23. **A figure a browser cannot read exactly is not sent**: above 9,007,199,254,740,991 the endpoint answers 500 `figure too large`, as the bank's endpoint does, with that module's own function.
24. **One sheet for a read.** The sheet is built once and serves the month that is shown and the state of every preparation. The proposals, the statements and the bank lines the steps name are read once each for all the preparations together.

### The page

25. **A card's heading is its month and its number**: "January 2025, preparation 1". Two cards of one month then have two names, for a person and for a screen reader.
26. **Words the spec does not give.** The steps' table has the column headings "Step", "What it does", "Account", "Amount" and "Status". "To record" has "Date", "Kind", "Description" and "Amount"; "Lines that match no rule" has the bank page's six. The rejection's form has "Cancel", as the drafted reports' has.
27. **Three sentences for a step that was not carried out**, the spec's three alternatives each alone: `Step 4 was not carried out: <code>` for a refusal; `Your role cannot do this.` for a 403; `The result is not known.` when no answer came, or an answer of 500 or more with no code. A refusal with no code reads `Step 4 was not carried out.` A rejection that is refused reads `The steps could not be rejected: <code>`, or one of the other two.
28. **"An accountant or an admin approves a close." stands on a card that waits**, for a member who is not offered the approval. A card that is out of date offers the approval to nobody and says why itself.
29. **The month's sentence gives way to a card of that month only**: it is left out while a preparation of the month that waits is `waiting` or `changed`.
30. **A reason for a rejection is optional**, as on the drafted reports: left empty, none is sent.
31. **The look.** The account's figures stand in the bank page's own card, `.reconciliation-summary`, under an `h5`; every table stands in `div.table-card`; a condition's words are a `.row-heading`. A preparation is a card of its own, `.close-preparation`, which does not scroll: the table of its steps stands in a `div.table-card` inside it that is drawn as a part of the card and still scrolls. The rule for paper names it as closely. No colour, no file and no word outside the spec's but those of items 25 to 27.

### The browser file, the scripts and the demo

32. **The desk's browser file photographs the whole page**, takes an older run's file away first, and holds that each file is not empty and was written after the test began.
33. **`scripts/check_close_desk_closed.sh` also reads who reconciled and who recorded the two bank's items**, beside who closed and who approved.
34. **The demo's constants** are `CLOSE_ASSOCIATION`, `CLOSE_PERIOD` and `CLOSE_THROUGH` in `server/world/demo.py`. `scripts/check_prod.sh` also holds that nothing of the close was carried out: no match, no reconciliation and no bank's item for `assoc-003`.

### The tests

35. **The proof of CD-8 compares two ways of closing one month in one test.** The month is first reconciled and closed by the two management commands, the association's books are read into a form that leaves out who, when and under which id, both oracles are run, and all of it is undone; then the month is prepared and approved through the desk, and the same reading and the same oracles' output must be equal. The small world can be loaded once into a database, so the first way is rolled back and not kept in a second company.
36. **CD-10 writes its own small world.** The fixtures that share one are in `server/world/tests/`, and the spec places CD-10 in `server/agents/tests/`.
37. **Two listing tests were renamed for their new counts**, as the board report's piece renamed them: `test_control_commands_are_the_nine_named` and `test_registry_holds_exactly_the_seven_agent_commands`.

### After the deliberate breaks and the photographs

38. **`preparation_state` makes three comparisons for the spec's four causes of "out of date"**: the month, the hash and the pending steps. A sheet that is not `ready` gives no step, and a card that is looked at here has at least one step pending, so the comparison of the steps already makes it `changed`. A comparison of the readiness by itself was written first; taking it out changed no answer, so no test could hold it, and it was removed. `test_each_cause_of_out_of_date_alone` hands the rule each cause alone, a sheet that is not ready among them.
39. **A screen test holds where the desk's browser file stands**: `web/src/closeDeskFiles.test.ts` reads that no file under `web/e2e/` names the close desk's address, that `web/e2e-close/` holds the one file, that `web/playwright.close.config.ts` changes `testDir` and nothing else, and that `make check` runs the first script, the desk's file and the second script in that order after the first run of the browser files. CD-14 asks that the first run reads nothing of the desk; the gate shows it once, and this test fails when someone moves the file.
40. **Three things the photographs showed.** A step's number is a cell of its own class, `.close-step-number`, as wide as its number and aligned left. A condition's words wrap, so that its pill is in view at 390px. And the desk's browser file scrolls to the page's top before it photographs the whole page, since the press is at the page's foot and the shell's navigation stays where the window is.

### The join with `main`

41. **`0005_close_desk` depends on `0004_questionnaire_draft_calls`.** The lender piece's migration reached `main` first, so this one was made to depend on it, by the spec's rule for whoever merges second, and its opening comment was brought up to date in the same change. A database that applied `0005` before `0004` is refused by `migrate`; only this branch's own development database was one.
42. **Two counts in `c1`'s tests were raised and nothing was added to them**: the routes drawn in the shell are 22, and the demo has 59 steps. `c1`'s test of the demo still holds six runs and the proposals of the first two associations; that the third's seven lead to the audit log is not held there, since this piece's table forbids the file that would lead them to the close desk.
43. **The test of two runs at once is marked `serial`** with the reason `main` gives the board report agent's, word for word, so that a reader finds one reason for one kind of test.
44. **The hosting procedure says what was tried and where.** Its thirteenth line of what a person sees is marked as tried on a laptop, on the image a host runs, and to be checked after the first release that carries it.

## Alternatives considered

- **One helper for the bank commands' key, used by `reconcile_month` and `import_statements`** (item 20). One place for the key, and one line of `reconcile_month` changed; the spec allows this piece "the function of `import_statements`" and says `reconcile_month` issues what it issues today. The test holds what a helper would.
- **A field on `CompanyData` and a paragraph in the fixture's docstring** (item 14), as the board report's piece added. The brief names the one row and nothing else.
- **The card itself scrolling sideways** (item 31). The buttons and the rejection's form would then scroll with a wide table.
- **A second company for the reference month of CD-8** (item 35). The loader stops when the world's staff emails are in use.
- **Keeping the fourth comparison in `preparation_state`** (item 38), as the spec words the rule. A line that no test can hold is a line a later change gets wrong unseen; the docstring says why three are enough.

## Reasoning

The choices that matter keep one rule in one place. What stops a close is `close_conditions` and nothing else works it out. A line's rule is `ledger/bank.py`'s two functions, asked in the order the matching asks them. What a preparation has come to is one function of the endpoint's module. Where the spec's words met a file it could not see, the smaller change was made and written down.

## Consequences

- **A read of the desk costs what a close's checks cost**, once, whatever the number of preparations (item 24).
- **The key of a statement's import is written in two places** (item 20). A change to one that is not made to the other fails CD-11.
- **The second piece** finds the sheet's `unplaced` lines, a list of steps and a stored sheet of named values, and the three places the spec says do not fit it without change.

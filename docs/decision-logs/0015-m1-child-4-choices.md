# 0015: Choices made while building M1 child 4, replay and close

Date: 2026-11-25
Decided by: the implementing agent, inside the room `docs/specs/m1-4-replay-close.md` leaves. The founder accepted them as they stand on 2026-11-25, on the session's summary and without going through each item.

## Decision

Each item is a place where the spec is silent, or where the spec and the existing code did not fit, and the intent was clear enough to choose. Items 1 to 4 and item 36 are the ones a reviewer should look at first. Items 1 and 36 are not choices: they are the two points the agent stopped on.

### Where the spec and the existing code did not fit

1. **One test of child 2 fails with the fixture the spec asks for, and no allowance covers the edit it needs. It is left as it is.** `test_funds_and_accounts_do_not_change_under_posted_lines` in `server/ledger/tests/test_database_rules.py` ends with `assert Fund.objects.count() == 2`: the funds of the whole test company. The spec gives each test company's second association a ledger, so the company now has four. Decision log 0017, item 4, lets this child change a test that used the second association as "the one with no ledger" in two ways only: so that it makes its own association without a ledger, or in a comment. Neither can make a count of the company's funds come out at 2. The parent's general allowance is for a test that names the fenced tables one by one, which this is not. The line that would fix it is `assert Fund.objects.count() == 4`, which asserts as much as before; it was not made, because any other change to an existing test stops the agent. Everything else was built. `make test` therefore fails on this one test until the founder's session decides.
2. **The fixture's second ledger has no opening cash.** The spec fixes the two commands `build_company` runs on the second association (`set_up_ledger`, then `close_period` for its first month) and not the opening amounts. With amounts above zero there would be a second `opening` entry in each test company, and `test_cross_company_ledger_commands` reads the company's one opening entry with `JournalEntry.objects.get(kind="opening")`. With both amounts zero no entry is posted, the journal counts in `FENCED_TABLES` stay as they were, and the 24 stored balances are all zero. Balances with figures in them are covered by the tests in `server/ledger/tests/`, which build their own books.
3. **Edits to tests of children 2 and 3, under decision log 0017, item 4.** `test_owner_commands_need_a_ledger_and_a_unit_of_the_company` used the fixture's second association as a second one with no ledger; it now makes that association itself, and asserts the same things of it. `test_cross_company_ledger_commands` has two builders that take company B's second association and its unit as "the one that has none"; the test now makes an association without a ledger, and a unit in it, for company B and hands the builders those in place of the fixture's. In `test_the_fixtures_books_tie` one comment changed: the second association now has a ledger with no entry, and the assertion under it, that the four checks report nothing for it, is unchanged and still holds.
4. **`closed_at` is the time of the closing statement, not of the transaction.** The spec says "the database's `now()`". The command writes Django's `Now()`, as every other time column of this project does, and on PostgreSQL Django compiles that to `STATEMENT_TIMESTAMP()`. Inside one command the two differ by milliseconds. The test requires `closed_at` to lie between two readings of the database's clock taken before and after the call.

### The close

5. **Checks on `period_balance` that the spec's column rules imply:** `debit_cents` and `credit_cents` are zero or more, and `closing_cents` equals `opening_cents + debit_cents - credit_cents`. Names: `period_balance_period_account_uniq`, `period_balance_debit_credit_check`, `period_balance_closing_cents_check`, the wider references `period_balance_period_id_same_association` and `period_balance_account_id_same_association`, and the triggers `period_balance_immutable` and `period_balance_no_truncate`, both calling child 2's `ledger_append_only()`.
6. **The database does not require a stored balance to belong to a closed period,** or a closed period to have 24 of them. `close_period` is the only code that writes the table, and `verify_ledger` and the tests compare what it wrote with the lines.
7. **An association with no ledger ends `no_period`,** like any month it has no period for. The spec's step 1 gives no other code.
8. **The order of the checks, and the detail when a fund is out of balance.** The close looks at the fund totals first, operating before reserve, then runs `owner_ledger_problems`, `vendor_ledger_problems`, `interfund_problems` and `document_link_problems` in that order, and reports the first problem it meets. A fund that does not sum to zero is reported as "the <code> fund is off by <n> cents as of <date>". The database refuses an entry that would cause it, so the test stands in for the totals.
9. **The figures the close stores are computed in `close_period.py`,** by `period_figures`, with one grouped query. `server/ledger/balances.py` is child 2's and is not changed. The trial balance endpoint computes the same figures a second time, in SQL, and `verify_ledger` a third time, line by line, so that the three can be compared and none takes another's word.
10. **The close takes no lock but the period's.** Two closes of one month at once: the second waits for the first, then finds the month closed.
11. **`closed_by_id` is null for the system actor,** as `actor_id` is on a journal entry.

### Tests of the close

12. **Test support that is not in the spec's file list:** `server/ledger/tests/closing.py` (the command as a test calls it, what a close stored, stored balances written by raw SQL, the January books several tests share, and threads held at a chosen point).
13. **`test_close_refuses_an_untied_ledger` runs once per kind of damage,** nine times, with the builders of child 3's `DAMAGE`. All nine are dated in March, so each run first closes January and February, which is L4-4a for nine more cases, and then requires March to be refused with the first problem the four checks report, cut to 200 characters.
14. **The pauses of L4-5b.** The reversal is held just before `post_entry`, which is the first thing it does after locking the association. The close is held just before `first_problem`, which is the first thing it runs after locking the period and looking at the earlier months. While the close is held, a third connection asks for the period row `FOR KEY SHARE`, as the foreign-key check of an insert that references the period would, and must not be made to wait: that is what tells `select_for_update(no_key=True)` from a plain `select_for_update()`, which the two racing calls alone cannot. It was added after a deliberate break of that lock passed every test.

### Reading

15. **One statement answers the whole trial balance,** the association's name included. No row then means one of three things, which the spec answers alike with 404: the association is not the company's, it has no ledger, or its ledger has no period for that month. The periods endpoint answers 404 when the association has no period, which covers the first two.
16. **A `period` that is not a `Month` is refused by Ninja before the view runs,** with its default 422 body. So is a request with no `period`, and an association id that is not a UUID.
17. **`closed_at` is written as the audit log writes a time:** ISO 8601 in UTC with six microsecond digits. `first_day` and `last_day` are `YYYY-MM-DD`.
18. **The limit of 9,007,199,254,740,991 applies to every integer of the response,** the fund totals and the grand totals included, so a response whose rows are all within it can still be refused for a total.
19. **`trial_balance_rows` is a function of its own in `server/ledger/api.py`,** so that the test of L4-7b can wrap it and have another connection close the month just before the statement runs.
20. **The second test of L4-7b also posts.** The other connection posts an entry into the month and closes it in one transaction, so the response must show the month closed and the entry in its figures, both or neither.

### Replay, oracle and `verify_ledger`

21. **The replay reads its files with the loader's own readers** (`read_world`, `read_id_map`, `write_json` of `server/world/loader.py`, which is not changed), so a missing or unparseable file is reported in the loader's words. `events.jsonl` is looked for in step 1 as well, before the set-up, so that a folder without it changes nothing.
22. **A line of `events.jsonl` is parsed only if it holds the association's key as text.** At full scale that is a few thousand lines of 209,245. Every line is still read, to the end of the file: the replay does not rely on the file's date order to stop early. A line that names the association and does not parse stops the replay where it is met, naming the file and the line.
23. **`events_skipped` counts the association's events dated on or before `--through` that are not one of the three money types.** They take no place in a batch.
24. **The accounts are read once,** in the set-up's transaction, straight after `set_up_ledger`. The account of an invoice is the one with the role `expense_<trade>`, and its fund's code is what the event's `fund` is compared with.
25. **`through` is written to the report as `YYYY-MM-DD`,** and the two flags of `verify_ledger` look only at the runs of that association whose `through` is the last day of the month being verified.
26. **`close_month` leaves the period to the command.** A `--period` that is not a `Month` ends `rejected_invalid (validation_error)` and exits 1, like any other refusal, with the outcome, the code and the detail printed.
27. **The oracle is given the parsed world, the events and a date,** and has its own reader of `events.jsonl`, which parses every line. It writes out the twelve trades itself. It is not asked about an association that is not in the world: `verify_ledger` has refused that before it calls the oracle.
28. **`verify_ledger` lives in its management command's file,** as `verify_world` does, and prints its checks in `verify_world`'s form by using its `Check`. For the books' side it calls `ledger.balances` and `ledger.checks`; the expected side is the oracle's alone. The stored balances are compared with figures it works out itself, line by line.
29. **A list or a set of amounts is one check, not one per row.** The 24 accounts are 24 lines of output, because those are the figures a person reads. The charges, the payments, the bills, the receivable and the prepaid balance by unit and the payable by vendor are one line each, and a failure shows the first row that differs. Without a flag `verify_ledger` prints 40 checks, one of which requires the association's account roles to be the oracle's 24.
30. **`SIDE_FILES` holds the report's name, and `world/replay.py` takes it from there.** The help text of `manage.py generate_world` still names the loader's two files only: that file is not in the spec's list.
31. **`make replay` gives `ASSOC` and `THROUGH` no default,** as `make world` gives `SEED` and `SCALE` none.

### Tests of the replay

32. **Test support that is not in the spec's file list:** `server/world/tests/replaying.py` (the three commands as `manage.py` runs them, a folder with a loaded small world and its events, and the event file read and rewritten).
33. **`test_small_world_months_close_and_agree` loads the small world once and closes the three associations in turn.** It also requires that a month that is still open does not verify.
34. **The repeated invoice of L4-12** is the association's last invoice of January given the vendor, number, trade and fund of its first.
35. **`test_verify_ledger_can_fail` runs three times,** once per kind of difference. For the exchanged units it takes one unit that ends the month owing and one that ends it in credit, and requires every one of the 24 account checks to pass and exactly three checks to fail: the payments, the receivable by unit and the prepaid balance by unit. The choice of units was tightened after a deliberate break, the prepaid comparison left out, passed every test. Two more tests show each list and each comparison failing on its own, and the stored balances failing when the close stored a figure the lines do not give.

### The page

36. **One test of the associations page fails with the link the spec asks for, and no allowance covers the edit it needs. It is left as it is.** The spec gives each row of the associations page a link "Trial balance". `renders the loaded rows and appends the next page on Load more` in `web/src/pages/Associations.test.tsx` lists the text of every cell of every row, four to a row, so a link in a cell of its own, or inside one of the four, changes what it sees. The edit that would fix it adds `"Trial balance"` as a fifth text to the three rows it expects, in two assertions, and takes nothing away. It was not made, for the reason given in item 1. The only ways to add the link without touching that test hide the link's cell from the accessibility tree or make it a row header, and both are worse for a person using a screen reader than a failing test is for a day. The link is built as the spec says, in a fifth column headed "Ledger", and has a test of its own in `TrialBalance.test.tsx`.
37. **What the page shows beyond the spec's list:** a heading "Trial balance", the association's name under it, a link back to the associations page, and, when a request fails with anything but the 404 the spec names, "Could not load the trial balance." with a "Try again" button, as the other two pages do. An option of the "Month" select reads as the period's label, `2025-01`.
38. **Choosing a month puts it in `?period=`,** so the address of the page is the month on screen, and the back button returns to the month before.
39. **`formatCents` takes the digits from the integer's own decimal form** and inserts the commas and the point by slicing the string. It divides nothing. Zero is the empty string. A number that is not a whole number of cents, or is above 2^53 - 1, raises `RangeError`: it would not be shown exactly. A negative amount keeps its sign, though the page never has one to show: the amount by which the books are out of balance is shown without a sign.
40. **Files not in the spec's list:** `web/src/money.test.ts`, the unit tests of `formatCents`, kept beside it.
41. **The browser test also requires the month shown first to be `2025-01`,** which is the latest closed month, and that the two closing totals of the operating fund are the same formatted amount. It does not pin the amount: the oracle and `verify_ledger` have done that in the step before.

## Alternatives considered

- Item 1: making the edit and reporting it. The brief for this child says that any change to an existing test outside the two allowances stops the agent, and the count of funds is outside both.
- Item 2: opening cash in the fixture's second ledger, and changing `test_cross_company_ledger_commands` to pick the opening entry of the first association. That is a change to an assertion's subject that no allowance covers.
- Item 4: raw SQL with `now()` for the closing update. It would be the one time column of the project written differently from the rest, for a difference no reader of the books can see.
- Item 9: a function added to `balances.py`. The brief keeps child 2's modules as they are.
- Item 15: looking the association up first, to tell "no such association" from "no ledger". The spec answers both alike, and a second statement is one more thing that could read a different moment.

## Tradeoffs accepted

- Items 1 and 36: `make test` is red on two tests, one of pytest and one of Vitest, until the founder's session allows the two edits.
- Item 2: the fixture's stored balances are all zero.
- Item 6: a stored balance written around the command would not be caught by the database.
- Item 18: a legitimate ledger whose totals pass 90 trillion dollars cannot be shown. No balance in the synthetic world comes within a factor of a million of it.

## Revisit

When the founder reviews child 4. Items 1 and 36 at once.

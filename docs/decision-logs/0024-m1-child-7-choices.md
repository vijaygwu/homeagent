# 0024: Choices made while building M1 child 7, bank accounts and reconciliation

Date: 2026-11-26
Decided by: the implementing agent, inside the room `docs/specs/m1-7-bank-reconciliation.md` leaves. The founder has not reviewed any of it yet. Items 1 to 4 are the ones to look at first: each changes an existing test in a way the spec's tables do not name, or names a place where the spec and the merged code did not fit.

## Decision

Each item is a place where the spec is silent, or where the spec and the code as merged did not fit, and the intent was clear enough to choose. No item changes a figure of the spec's two tables under "What the founder should see": the oracle gave every one of them on its first run, and the ledger agreed with the oracle on its first full-scale replay.

### Where the spec and the existing code did not fit

1. **Seven exact expectations of existing tests changed outside the spec's tables.** The brief for this child allows such an edit when the spec forces it and nothing is removed or loosened, and asks for each to be listed. They are listed in `docs/progress/m1.md` under "Edits beyond the tables (child 7)", each with the sentence of the spec that forces it. In short: the order of the close's checks in `test_close.py` gains `bank_problems` and the test that asserts it is renamed from four to five; the number of zero accounts in a closed January rises from 13 to 15; a count of stored balances that was 24 plus 1 becomes 26 plus 1; the two charts written out by hand in `test_commands.py` and `test_api.py` gain the two new rows; the test that the expense accounts are the vendor trades expects bank fees as well, 13 accounts in place of 12; and the test that codes one invoice to every expense account expects ten operating invoices in place of nine.
2. **Two existing tests gained `bank_match` in a `TRUNCATE` statement.** PostgreSQL refuses a `TRUNCATE` of a table that another table references before it asks any trigger, and `bank_match` now references `journal_line`. So the statements of `test_owner_role_cannot_truncate_the_journal` (child 2) and `test_owner_role_cannot_truncate_the_stored_balances` (child 4) that truncate `journal_line` could no longer reach the trigger they were written for. Each such statement now names `bank_match` as well, and the statement as it was is kept in the same test, in the group that is refused before a trigger is asked. Every statement is still tried and still refused. This is the parent's allowance for a test that names tables one by one, used the way children 3 and 6 used it (0014 item 2, 0023 item 3).
3. **`CompanyData` gained four ids:** the second association's bank account, its statement, the statement's line and the journal line that line is matched to. The cross-company test of `test_registry.py` requires a builder for every ledger command that takes an id, which all seven new commands do, and the builders are handed a `CompanyData`. Child 6 added `bill_id` for the same reason (0023 item 6).
4. **`bank_problems` joined the four checks in `server/ledger/tests/documents.py`, not in `test_checks.py`.** The spec's table puts "`bank_problems` beside the four checks wherever a test runs every check" in the row of `test_checks.py`. The one place where the tests run every check is the `CHECKS` table of the support module `documents.py`, which `problems()`, `no_problems()` and `assert_ties()` read, so that is where it was added. Every existing test that ran the four checks now runs five, with no other edit.

### Tables

5. **Names.** Unique keys: `bank_account_cash_account_uniq`, `bank_statement_bank_account_period_uniq`, `bank_line_statement_line_no_uniq`, `bank_match_journal_line_uniq`. Wider keys: `<table>_company_association_id_uniq` on `journal_line`, `bank_account`, `bank_statement` and `bank_line`, the form child 2 gave such keys. References that include the association: `<child>_<column>_same_association`. Triggers: `<table>_immutable` and `<table>_no_truncate`, both calling child 2's `ledger_append_only()`.
6. **Checks the spec's column rules imply.** A bank account's name of 1 to 100 characters and opening balance of zero or more; a statement's two balances and line count of zero or more; a line's number from 1, kind, direction, amount above zero, reference of 1 to 100 characters and description of 1 to 200; a reconciliation's actor type, and its actor id null exactly when the type is `system`.
7. **What the database does not enforce, on purpose.** That a statement adds up, continues from the one before and has the lines it counts; that a line is dated in its statement's month and goes the way of its kind; that a bank account stands behind a cash account and opened with the opening entry's cash; that a match is sound; and that a reconciliation's four figures are true or agree with each other, or that they are not negative. L7-13 needs rows that break most of these to be accepted, so that `bank_problems` can be shown to catch them, and the parent's known limits say the same of documents.
8. **Every reference of the five tables is `PROTECT`,** like the ledger's others. Child 6 chose `DO_NOTHING` for the two references to a bill because an existing test deletes a bill through the ORM and requires the database to refuse (0023 item 2). No existing test deletes, through the ORM, a row that a bank row points at: the one test that deletes a journal line deletes a line no match names, and the ORM then asks the database, which refuses.
9. **`line_no` is unique within the statement by the two columns `(statement_id, line_no)`,** as `journal_line` has `(entry_id, line_number)`.
10. **`REVOKE ... TRUNCATE` is written out,** as in the earlier migrations, though `db/privileges.sql` never grants it.

### Commands

11. **What `match_bank_statement` returns.** `matched` is the number of the statement's lines this call matched; `unmatched` is the number of the statement's lines that have no match after it. A second call with nothing changed therefore returns `matched: 0` and the same `unmatched`.
12. **The details of four refusals are the bare figure or name the spec names.** `unmatched_lines` carries the number of lines as decimal digits, `bad_match` the number of the first unsound line, `out_of_balance` the statement's closing balance less what rule 9 gives, signed, and `not_reconciled` the bank account's name, cut to 200 characters like every detail of a refused close.
13. **Order inside the handlers.** Each follows the spec's order, and the entry's month is decided last, by `post_entry`. So a transfer that exceeds what is owed and is dated in a closed month reports `exceeds_owed`, and a fee on the reserve account dated in a closed month reports `no_account_for_item`.
14. **`open_bank_account` decides `not_set_up` by the absence of a period.** The ledger's first period is the association's earliest. `account_role` is one of the two cash roles and anything else ends `validation_error`.
15. **`import_bank_statement`: "the month before" is the calendar month before.** A statement may have no line. The payload's reference and description are stripped of surrounding whitespace before their lengths are checked, as every command's strings are.
16. **The rule for a deposit.** The reference must be `DEP-`, one of the three owner payment methods, `-` and a date; anything else matches nothing. "The cash lines of the entries" are those entries' lines on either cash account; they are then held to the rule that every one is on this bank account's cash account. A check's reference is 1 to 9 digits.
17. **The rule for a transfer counts candidates among lines that have no match.** With exactly one it is matched.
18. **`record_bank_item` also ends `no_account_for_item` on a ledger that lacks the account for the other side,** which the spec says under "The chart". The entry's memo is the bank line's description.
19. **`owes_at_least` lives in `transfer_between_funds.py`.** It is `can_spare` for a credit balance: what is owed on the transfer's date and as of every later date on which `due_to_reserve` has a line. `server/ledger/cash.py` is as child 6 left it.
20. **`reconcile_bank_account` step 1 looks at every statement of the account for an earlier month,** whether or not the months are consecutive.
21. **The three figures of the books are read by one statement** (`ledger/bank.py`), so that a line posted while they are read is in all of them or in none: owner payments and general entries do not take the association lock. A line counts as accounted for when its entry's kind is `opening` or a bank line posted on or before the day is matched to it. The lines in transit and outstanding are listed oldest first, by entry date, entry id and line number.

### Checks and the close

22. **`bank_problems` shares two things with the commands, and writes the rest again.** Whether a match is sound, and the figures of rule 9, come from `ledger/bank.py`, as the spec's Files Reference says. What a statement must open with and add up to, and what the opening entry gave a cash account, are written out again in `checks.py`.
23. **The words of the problems.** Each starts with `bank account <name>` and, for a statement, `, <YYYY-MM>`, so that both survive the 200 characters a refused close keeps. A stale reconciliation reads "its reconciliation no longer agrees with the books", followed by the four figures stored and the four the books give now.
24. **"The statement before" is the account's previous statement in month order.** The rule that an account opened with the opening entry's cash is asked of every bank account, whatever `as_of`: an account opens on the ledger's first day.
25. **The two new kinds of entry are not document kinds.** `DOCUMENT_KINDS` stays the five kinds a document command posts, and `BANK_KINDS` holds `interfund_transfer` and `bank_item`. "No document points at it" is asked of a transfer, as the spec writes it; a document that points at a bank item is already reported by the rule that a document points at an entry of its own kind.
26. **The close names the first unreconciled bank account in the order of the cash accounts' codes,** operating before reserve.

### Reading

27. **The reconciliation endpoint reads in several statements.** The three figures of the books are one moment, by item 21. The statement, its lines and the latest reconciliation are read beside them, so a match or a reconciliation that commits while the response is built can be in one part and not in another. The page is read-only and a reload shows the settled state. The trial balance is one statement because a close stores what it shows; nothing stores this response.
28. **404 for the list of bank accounts is decided by whether the association has a fund,** as the bills endpoint does it. `by.email` is the staff member's email and null for an agent or the system actor, as on a bill.

### Replay, `reconcile_month`, oracle and `verify_ledger`

29. **`reconcile_month` leaves an account at its first command that does not end `executed`, and still tries the other account.** It exits 1 if any command of either did not end `executed`. A statement that someone imported under another key ends `already_imported` and is such a command: the spec passes over a fee or interest already recorded, and says nothing of a statement already imported.
30. **What it prints:** one line per command, `<association> <period> <account>: <command> ended <outcome>`, with `(replayed)` for a stored result, the detail of a refusal, the number of lines imported, matched and left unmatched, and after a reconciliation the four figures as they were read just before the call, also when the call was refused. Then one line with the number of commands, or the error.
31. **It stops with an error and exit 1, before any command of that account, when the association has no bank account behind a cash account or the file has no `bank_statement` of that account for the month.**
32. **The oracle's statement is the `bank_statement` event of the month of the day asked for.** For a day that is not the last of its month the three statement fields are null. A fee and interest are taken from the bank lines by kind. The kind of an outstanding payment is `check` or `ach`.
33. **`verify_ledger` prints 52 checks without a flag, 55 with either flag and 58 with both:** 26 accounts, five checks, one more list (`transfers`), and three for each bank account: `<account> statement of <month>`, `<account> reconciliation of <month>` and `<account> outstanding payments`. A journal line that is outstanding and is not a vendor payment is listed under its entry's kind and id, which no row of the oracle's equals.
34. **`--max-seconds` when the first run through the month went further than the month's last day:** the count it must have issued is the oracle's through the day that run went through, which is computed then. `--expect-replay` prints `latest replay through` in place of `latest replay commands_issued`, so each flag still adds three checks.
35. **The replay's set-up is one transaction of three commands,** and a bank account that does not open stops the replay as the ledger does: `open_bank_account: <association> <role> ended <outcome>`.

### The page

36. **What the page shows beyond the spec's list:** a heading "Bank reconciliation", links to the associations page, the association's trial balance and its bills, the association's name, the word Closed or Open for the month, "This association has no ledger yet." on a 404, "Loading the reconciliation…", and "Could not load the reconciliation." with "Try again" when a request fails.
37. **The account and the month are in the address,** as `?account=<id>&period=YYYY-MM`. With no `account` the page shows the first one in the order of the cash accounts' codes, which is the operating account. An `account` or a `period` that the association does not have is ignored, as the trial balance ignores such a `period`.
38. **With no statement the page shows the two selects, the month's state and "No statement for this month.", and no figure.** The endpoint still returns the books' balance and what is in transit and outstanding; the page waits for a statement to hold them against.
39. **In the summary a zero is written `0.00`,** where the tables leave a zero cell empty, and a difference is shown as a positive amount. "Reconciled" is followed by "on" and the date of the latest reconciliation in UTC.
40. **The two tables.** The statement: Date, Kind, Reference, Description, Money in, Money out, Matched. The kind `ach` reads "Bank transfer", as on the bills page. What is in transit and what is outstanding are each under a third-level heading, as a table of Date, Entry and Amount with a total, or the word "None." when there is nothing.
41. **`choosePeriod` is exported from `TrialBalance.tsx`,** so the two pages choose their month by one rule. A row of the two lists has no id of its own, so its key is what it says followed by how many rows before it said the same.

### Tests

42. **Where the tests are.** Test support in `server/ledger/tests/banking.py`. New files: `test_bank_commands.py` (L7-1 to L7-9, L7-11, L7-11b and the roles), `test_bank_reconcile.py` (L7-10), `test_bank_close.py` (L7-12), `test_bank_tables.py` (L7-14), `test_bank_properties.py`, `test_bank_real_commit.py` (L7-11a) and `test_bank_api.py` (L7-15) under `server/ledger/tests/`; `server/world/tests/test_replay_bank.py` (L7-17 to L7-19c); `web/src/pages/Bank.test.tsx` (L7-16) and `web/e2e/bank.spec.ts` (L7-21). The eight kinds of damage of L7-13 are a third table, `BANK_DAMAGE`, in `test_checks.py`, beside the nine and the seven, for the reason 0023 item 1 gives.
43. **Every test of `test_bank_commands.py` ends with the five checks on every date,** by an autouse fixture, as child 6's command tests do with four. The tests that write unsound rows by raw SQL are therefore in files of their own.
44. **`test_concurrent_bank_commands` has four cases, not three:** the opening and the close of the first month are raced in both orders. The transfer and the vendor payment that share the cash are raced in both orders as well.
45. **The property test draws more than the spec's row names:** an optional fee and optional interest, and where each line reaches the bank. It holds the three figures of the books against figures it works out itself from what the statement leaves out, and then closes the month.
46. **In the test of L7-19c the admin records the fee.** The small world has no accountant. The statement is there because a `reconcile_month` was stopped straight after its first command: a statement taken in by a person under another key would end `already_imported` (item 29).
47. **The test of L7-19b rewrites the small world's events:** the monthly association's January transfer becomes two of half its amount on the same day, the bank shows one of them that day and the other on February 3, on February's statement, and the four statements' balances follow.
48. **L7-18's third case, "`reconcile_month` was not run", requires a set of checks to be among those that fail, not an exact set.** Whether the reserve account's outstanding payments differ from the oracle's when nothing is matched depends on whether any of its payments has reached the bank.
49. **`test_the_oracle_gives_the_january_figures_of_the_spec` now holds this spec's January column,** with the transfer, the fee and the interest, and 842 commands; `test_the_oracle_gives_both_tables_of_the_spec` holds both tables in full for both months. Without them nothing but a person reading the script's output holds L7-20's "with the tables above".
52. **A statement's matches are read one table at a time.** `unsound_lines`, which `reconcile_bank_account` and `bank_problems` ask of every statement, first read the matches with their bank lines, journal lines and entries in one join of four tables. Every table is fenced, and until a table has been analyzed the planner takes the fence's condition on `company_id` to leave about one row of it. Inside a test, where nothing is analyzed, it therefore started that join from `journal_entry`, and the time of one call grew with the whole journal times the statement's matches: `test_small_world_two_months_reconcile_and_agree` took 12 minutes 23 seconds, 685 seconds of them in 84 calls of this function. It now reads the statement's lines, their matches, the journal lines matched and the dates of their entries by id, with no join, and `cash_lines` does the same. The same test takes 43 seconds. What the two functions return is unchanged. This was measured in the tests only; a database that autovacuum has analyzed plans the join well, and the full-scale run by hand before this change was not slow.

## Alternatives considered

- Item 4: a second table of five checks in `test_checks.py`, with the four left in `documents.py`. Every test that calls `problems()` would then still run four, which is not "wherever a test runs every check".
- Item 8: `DO_NOTHING`, as child 6. Nothing needs it, and `PROTECT` is what the ledger's references say.
- Item 12: a sentence as the detail. The spec names the figure, and the page and `reconcile_month` put words around it.
- Item 21: the ORM, with one query for the balance and one for the lines no bank line accounts for. A payment that commits between the two would be in one figure and not the other, and a reconciliation would be refused, or stored stale, for no fault of the books.
- Item 27: one statement that returns the whole response as JSON. More machinery than a read-only page needs.
- Item 29: taking a statement that is already there as finished work, as a recorded fee is. It could not be told whether that statement is the file's.

## Tradeoffs accepted

- Item 1: seven expectations of tests of earlier children changed without the founder seeing them first. Each is exact before and after.
- Item 7: the bank's rules hold because commands apply them and the close checks them, not because the database does.
- Item 21: every reconciliation, every bank check of a statement and every reading of the page runs one statement over the cash account's lines dated by the month's last day.
- Item 27: the page can show one inconsistent moment while a command commits.
- Item 29: a statement imported by hand cannot be reconciled by `reconcile_month`; the person reconciles it through the commands.

## Revisit

When the founder reviews child 7. Item 7 in the corrections child, with undoing a match. Items 16 and 17 when real bank formats arrive with bank feeds, in M5.

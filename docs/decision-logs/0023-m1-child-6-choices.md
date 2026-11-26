# 0023: Choices made while building M1 child 6, vendor payments (the ledger half)

Date: 2026-11-25
Decided by: the implementing agent, inside the room `docs/specs/m1-6-vendor-payments.md` leaves. The founder has not reviewed these yet.

## Scope of this log

Child 6 was built in two passes, because its replay, oracle and browser test read world events that child 5 adds, and child 5 was still being built on another branch. This log covers the first pass: the tables, the two commands, the rule for agents and general entries, the checks, the bills endpoint, the page and the fixture, with criteria L6-1 to L6-16 and L6-21. Nothing of the spec's section "Replay, oracle and `verify_ledger`" is built, stubbed or started, and no file of `server/world/` other than `tests/loading.py` is changed. The second pass adds its own items to this log.

## Decision

Each item is a place where the spec is silent, or where the spec and the existing code did not fit, and the intent was clear enough to choose. Items 1 to 6 are the ones a reviewer should look at first. Item 5 is not a choice: it is a finding that was reported and not worked around.

### Where the spec and the existing code did not fit

1. **The seven kinds of damage of L6-11 are a second table, `PAYMENT_DAMAGE`, beside the nine of `DAMAGE`.** The spec's table of shared files lets `DAMAGE` and its count in `server/ledger/tests/test_checks.py` gain the seven. `server/ledger/tests/test_close.py` imports `DAMAGE` and asserts `len(DAMAGE) == 9`, and it is not in that table; and the cards of `test_checks_catch_a_broken_ledger` and `test_close_refuses_an_untied_ledger` say "nine kinds of damage only". With one table of sixteen, an assertion of an unlisted file and two cards would have had to change. So the nine stay as they are and are run by the tests that ran them, the seven have their own table in the same file, `test_checks_catch_broken_payments` runs the checks over the seven, and `test_close_refuses_broken_payments`, in the new file `test_vendor_payment_close.py`, closes a month over each of the seven (L6-14). Every criterion is covered and no existing assertion or card changed. One table of sixteen is one line in `test_close.py` and two cards away, if the founder prefers it.
2. **The two references to `vendor_bill` are `DO_NOTHING` in the models, where every other reference of the ledger is `PROTECT`.** `test_documents_cannot_be_changed_by_the_app_role` (child 3) deletes every bill through the ORM and requires the database to refuse it, under the comment "Nothing references these two, so the ORM gets as far as the database". With the fixture's bill approved and paid, as the spec's Fixture section asks, a `PROTECT` reference makes Django refuse first, with `ProtectedError`, and that test fails; no allowance covers an edit to it. The database is the same either way: Django writes no `ON DELETE` clause for either, the foreign keys are plain, and the bill is append-only for every role. With `DO_NOTHING` the ORM asks the database, the database refuses, and the test passes as it was written. The cost is two references that read differently from their neighbours, each with a comment that says why.
3. **Two existing tests gained the new tables' names in `TRUNCATE` statements.** PostgreSQL refuses a `TRUNCATE` of a table that another table references before it asks any trigger. `vendor_bill` and `journal_entry` are now referenced by the two new tables, so the statements of `test_owner_role_cannot_truncate_the_journal` (child 2) and `test_owner_role_cannot_truncate_the_documents` (child 3) that name them could no longer reach the trigger they were written for. Each such statement now names `vendor_bill_approval` and `vendor_payment` as well, and the statement as it was is kept in the same test, in the group that is refused before a trigger is asked. Every statement is still tried and still refused. This is the parent's allowance for an existing test that names tables one by one, used the way child 3 used it (decision log 0014, item 2), and each edit is reported under rule 3.
4. **The fixture gets its system actor from `server/ledger/tests/actors.py`.** The spec has `build_company` approve the bill as the system actor. `test_system_actor_is_built_only_by_the_loader_and_tests` allows `Actor.system(` in the loader, the replay and files under a `tests` folder, and `server/conftest.py` is under none, so the call cannot be written there, and that test is not in the list of files this child may change. A helper of five lines in a tests folder builds the actor and the fixture imports it. The fixture is test code, which is what that test means to allow.
5. **`crypto.randomUUID` does not exist on the origin the browser test runs on. Reported, not worked around.** The spec has `keyFor` make its key with `crypto.randomUUID()`, and `web/src/idempotency.ts` does exactly that. A browser offers that function only to a secure context: HTTPS, or `localhost`. The `e2e` service opens the page at `http://web:5173`, which is neither. Measured in that service on 2026-11-25 with a throwaway Playwright test: `window.isSecureContext` is `false`, `typeof crypto.randomUUID` is `"undefined"` and `typeof crypto.getRandomValues` is `"function"`. So on that origin "Record approval" and "Record payment" throw before any request is sent. Nothing in this pass's scope fails: the Vitest tests run under Node, where the function exists, and a person using the page at `http://localhost:<port>` has it. The second pass's `web/e2e/bills.spec.ts` (L6-20) will fail until the founder chooses one of: a fallback in `keyFor` that builds a version 4 UUID from `crypto.getRandomValues()` when `randomUUID` is missing; a secure origin for the `e2e` service; or another source for the key. The fallback is written out in `docs/progress/m1.md`, under "For the founder (child 6)".
6. **`CompanyData` gained `bill_id`.** The two new commands take a bill, and the builders of `CROSS_COMPANY` in `test_registry.py` are handed company B as a `CompanyData`, which held no bill. The fixture already has the id.

### Tables

7. **Names.** The unique keys are `vendor_bill_approval_bill_uniq`, `vendor_payment_bill_uniq`, `vendor_payment_cash_account_check_number_uniq` and `vendor_payment_cash_account_reference_uniq`. The wider key on `vendor_bill` is `vendor_bill_company_association_id_uniq`, the form child 2 gave such keys. References that include the association are `<child>_<column>_same_association`. The triggers are `<table>_immutable` and `<table>_no_truncate`, both calling child 2's `ledger_append_only()`.
8. **Checks the spec's column rules imply.** `vendor_payment_amount_cents_check`, `vendor_payment_method_check`, the two `_by_type_check` constraints, the two `_by_id_check` constraints (the actor's id is null exactly when the type is `system`), and `vendor_payment_method_fields_check`, which holds the rule for a check and for a bank transfer in one constraint. That constraint says `IS NOT NULL` in so many words on each side: a comparison with a null is null, and a check that comes out null passes, so `check_number BETWEEN 1 AND 999999999` alone would have let a check with no number in.
9. **What the database does not enforce, on purpose.** That an approval is not dated before its invoice; that a payment is not dated before its approval, has an approval at all, or is paid by someone other than the approver; that a payment names its bill's vendor and amount, and the cash account of its bill's fund; and the kind, date and lines of the entry a payment points at. L6-11 needs rows that break each of the first to be accepted, so that the checks can be shown to catch them, and the parent's known limits say the same of documents.
10. **A payment's `entry_id` carries the wider reference to `journal_entry`,** as every document's does since child 3, and its `cash_account_id` the one the spec writes out.
11. **Indexes.** Django's default index on every foreign key, and the unique keys. The commands and the endpoint read both tables by `bill_id`, which has one.
12. **`REVOKE ... TRUNCATE` is written out,** as in the earlier migrations, though `db/privileges.sql` never grants it.

### Commands

13. **`check_number` and `reference` may be left out as well as sent as null.** The spec writes them as `int | None` and `Text | None`. Both mean "not this method's field", as for the optional fields of M0 and child 3. The four ways the method and its field can disagree report custom error types at `payload`: `check_number_required`, `reference_not_allowed`, `reference_required`, `check_number_not_allowed`. A check number is a strict integer, like money: a string, a float and a boolean are refused.
14. **`level_not_allowed` is reported at `payload`,** by a validator of the whole `set_autonomy_level` payload, since it depends on two fields. The detail reads `payload: level_not_allowed`.
15. **"The database's current date" is `SELECT CURRENT_DATE`,** in the connection's time zone, which is UTC. No clock of the server is read. It is held to the same rule as a date given: a bill dated after today cannot be approved with no date.
16. **Order inside the handlers.** `approve_vendor_bill`: read the bill, lock its association, `already_approved`, work out the date, `approved_before_invoice`, insert. `pay_vendor_bill`: the eight steps in the spec's order. So a payment that is both short of cash and dated in a closed month reports `insufficient_cash`, and one whose check number is already used and whose month is closed reports `period_closed`: the unique key decides last, as for an invoice number in child 3.
17. **`can_spare` reads the account's lines in one statement,** grouped by date. An amount is spared when the balance over the lines dated on or before the date holds it, and the balance as of every later date that has a line holds it too. `CASH_ROLES`, the cash account of each fund, lives beside it in `server/ledger/cash.py`, for child 7.
18. **`association_of_bill` and `database_date` live in `approve_vendor_bill.py`.** `pay_vendor_bill.py` imports the first, and `PAYABLE_ROLES` from `record_vendor_invoice.py`, which is not changed.
19. **An agent that approves is compared like a person.** At Auto an agent's approval records the agent, and the same agent's payment of that bill ends `same_person`.
20. **`autonomy_level()` still returns what is stored.** The reading of `auto` as `suggest` is in `execute`, for an agent and a command whose `agent_may_execute` is false, and nowhere else.

### Checks

21. **A payment counts in the fund of the cash account it names.** `vendor_ledger_problems` adds a vendor's payments to the payable account of that fund, whatever the payment's bill says. A bill of the operating fund paid from reserve cash by an entry that stays inside the reserve fund therefore leaves every total in agreement, and it is `document_link_problems` that reports it, which is what L6-11 asks.
22. **The words of a vendor problem.** Where a vendor has a payment in scope on that account the problem ends "its bills and payments give <n>"; where it has none, the words are the ones child 3 wrote, "its bills give <n>", which its tests check.
23. **What the link check follows out of the scope.** The bill of an approval or a payment in scope, and the approval of a paid bill, whatever their dates: only to compare. So an approval dated the day before its invoice is reported from the approval's date, before the bill itself is in scope.
24. **The rule for a `prepaid_application` entry is as it was.** A payment of a bill that points at one is reported by the payment's own rule.
25. **`CASH_ROLES` is written a second time in `checks.py`.** Nothing there shares code with the commands (decision log 0014, item 21).
26. **The wording of the problems is part of what the tests check,** as before.

### Reading

27. **One statement lists the bills with their approvals and payments,** so that each row is one moment of the database. The status is worked out from the row: paid if it has a payment, approved if it has an approval and no payment, open with neither. A bill with a payment and no approval, which only raw SQL can make, is listed as paid.
28. **404 is decided by whether the association has a fund,** read through the fence, in a statement of its own. A ledger with no bill answers 200 with no item.
29. **The cursor is `[invoice_date, id]`,** made and read by `encode_cursor` and `decode_cursor` of `server/tenancy/api.py`, which is not changed. A cursor of the right form is a place in the list whether or not a bill is there.
30. **No limit on the size of a figure.** The trial balance refuses a figure above 2^53 - 1. A bill's amount is a payload's `PositiveCents`, at most 10^12, so the endpoint does not check.
31. **An unknown `status`, a `limit` outside 1 to 200 and an id that is not one are refused by Ninja before the view runs,** with its default 422 body.

### The page

32. **What the page shows beyond the spec's list:** a heading "Bills", links to the associations page and to the association's trial balance, "No bills to show." with the Status select still there, "This association has no ledger yet." on a 404, and "Could not load the bills." with "Try again" when the first request fails. The last column is headed "Action". The fund is shown as "Operating" or "Reserve". "Cancel" is on the approval form as well as the pay form.
33. **A row keeps its own state.** The open form, its values, its message and whether it is busy live in the row, which React keeps by the bill's id, so they are not lost when the list is fetched again, and two rows can have a form open at once.
34. **When the list cannot be fetched after a lost answer,** the row says "The result is not known. The list could not be refreshed." and shows a button "Refresh the list". Its submit button stays disabled until that button's fetch has worked; a fetch started elsewhere on the page does not release the row. The spec says the list is fetched again before anything else can be submitted for that row and does not say what happens when that fetch fails. While a command is on its way the row's buttons are disabled as well, and a form submitted again in either state sends nothing.
35. **A failed refresh keeps the rows.** The page shows "Could not refresh the bills." above the table instead of replacing it, so open forms are not thrown away.
36. **`keyFor` remembers one submission per scope:** the last payload, as JSON with its keys in sorted order, and its key. Going back to values submitted before the last ones is a new submission.
37. **A 409 whose code is not in the spec's table,** `amount_mismatch` for one, shows "Could not save. Try again.", as "anything else" does.
38. **`useSession()` returns the query itself,** and `App.tsx` reads `isPending`, `isError` and `data` from it as before. `SESSION_KEY` moved to `web/src/session.ts` with it.
39. **Files not in the spec's list:** `web/src/idempotency.test.ts`, the unit tests of `keyFor`, kept beside it; and `web/src/styles.css`, which gained the page's styles and is not a shared path (decision log 0019, item 5).

### Tests

40. **Test support that is not in the spec's file list:** `server/ledger/tests/payments.py` (payload builders, the two commands as a test calls them, what is stored, and approvals and payments written by raw SQL) and `server/ledger/tests/actors.py` (item 4).
41. **L6-10 is an autouse fixture in `test_vendor_payments.py`.** After every test of that module it runs the four checks and the fund totals for every date from the earliest entry to the latest, and once more as of 2099-12-31, so that an approval the database dated today is in scope.
42. **The rules the seven kinds do not single out have a test of their own,** `test_each_rule_about_payments_reports_on_its_own`, for the reason decision log 0014, item 31 gives.
43. **The races hold the first call at the first thing its handler does after its checks:** `database_date` for an approval that leaves the date out, and `post_entry` for a payment. A third connection inserts a unit of the same association while the first call is held, and must not be made to wait: that is what tells `select_for_update(no_key=True)` from a plain `select_for_update()`.
44. **The property test draws check numbers, references, invoice numbers and period labels from small pools,** and most dates from seven days, so that calls often collide. Calls drawn one by one seldom line up into a payment that is made, so a third of what it draws are chains: an invoice, the approval of that bill and its payment, dated in that order. Over six runs the generated sequences paid between 8 and 36 bills. It has one explicit sequence that ends in each of the ten ways a call can end, requires that set of endings exactly, so no call may end `failed`, and also requires that no cash account goes below zero and no vendor is paid more than it is owed, as of every date.
45. **`test_agent_cannot_post_general_entries` is in a file of its own,** `test_agent_general_entries.py`, with the commit that makes the rule.
46. **The list of ledger commands an agent may not carry out is in `test_registry.py`,** as `LEDGER_AGENT_MAY_NOT_EXECUTE`, with one more assertion in `test_registry_holds_exactly_the_ledger_commands`. Child 6's table of shared files names two changes to that file and not this one. Child 7's table says "where child 6 listed which ledger commands an agent may carry out, `record_bank_item` joins the two that it may not", in that file, so the list is put where child 7 will look for it. It adds an assertion and takes none away.
47. **No new test counts the chart's accounts, lists every kind of entry, or lists every command that moves money.** Child 7 adds two accounts, two kinds and one command that moves money, and its table lets it change those figures only where they stand today. The test of the twelve trades names the trades, the test of the entry kinds requires the eight kinds to be among those allowed, and the full list of commands that move money stays in `server/actions/tests/test_payloads.py`.

## Alternatives considered

- Item 1: one table of sixteen. Needs an edit to `test_close.py` and to two cards that no table allows.
- Item 2: `PROTECT`, and the child 3 test left failing for the founder's session to decide, as child 4 left two. The schema is the same, the property that test protects still holds, and a reference that lets the database do the refusing is what the test says in so many words.
- Item 4: `Actor(type="system", id=None, company_id=...)` written out in `conftest.py`. It would pass the scan and defeat what the scan is for.
- Item 5: adding the fallback. A library that does not behave as the spec states is reported, not worked around (M0 rule 6), and which of the three ways out to take is the founder's.
- Item 13: no default for the two fields, so that each must be sent. The page would then send `reference: null` with every check.
- Item 27: the ORM, with one query for the bills and one each for approvals and payments. A bill could then be listed as open beside an approval that committed between two statements.

## Tradeoffs accepted

- Item 1: two tables of damage in one file, and two tests of the close that differ only in which table they run.
- Item 2: an ORM delete of a bill reaches the database. It is refused there, for every role.
- Item 5: the page cannot submit on a plain HTTP origin other than `localhost` until the founder decides.
- Item 16: a wrong date can hide a duplicate check number behind `period_closed`.
- Item 36: a person who goes back and forth between two sets of values gets a new key each time.
- Item 41: every test of `test_vendor_payments.py` pays for a few hundred queries at teardown.

## Revisit

When the founder reviews child 6. Items 1, 2 and 5 before the second pass starts. Item 9 in the corrections child, with decision log 0011's "document-to-line enforcement in the database".

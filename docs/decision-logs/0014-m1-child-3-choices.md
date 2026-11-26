# 0014: Choices made while building M1 child 3, the owner and vendor ledgers

Date: 2026-11-24
Decided by: the implementing agent, inside the room `docs/specs/m1-3-owner-vendor-ledgers.md` leaves. The founder accepted them as they stand on 2026-11-25, on the session's summary and without going through each item.

## Decision

Each item is a place where the spec is silent, or where the spec and the existing code did not fit, and the intent was clear enough to choose. Items 1 to 3 are the ones a reviewer should look at first.

### Where the spec and the existing code did not fit

1. **The fixture's assessment has no reserve share, and its invoice is coded to tree service.** The spec's Fixture section asks for one `bill_assessment`, one larger `record_owner_payment` and one `record_vendor_invoice` on each test company's first association, and fixes neither a reserve share nor an account. Two of child 2's tests read that association's balances as the fixture left them: `test_post_journal_entry_may_repeat_an_account_and_move_both_interfund_accounts` expects `due_to_reserve` to hold only what the test posts, and `test_reverse_journal_entry_posts_the_negated_lines` expects `expense_landscaping` to hold only what the test posts. With a reserve share of 6,000 the first failed, and with the invoice coded to landscaping the second failed. The fixture now bills 30,000 cents with `reserve_cents` of 0 due 2025-01-01, takes 45,000 on 2025-01-10, and records 12,500 to `expense_tree_service` on 2025-01-20. Neither child 2 test was changed. The reserve split is covered by the tests in `server/ledger/tests/`, which build their own books.
2. **One statement of a child 2 test can no longer reach the trigger it was written for.** `test_owner_role_cannot_truncate_the_journal` expected `TRUNCATE journal_entry, journal_line`, as the owner role, to be refused by the append-only trigger. The four new tables reference `journal_entry`, and PostgreSQL refuses a `TRUNCATE` of a referenced table before it asks any trigger, with "cannot truncate a table referenced in a foreign key constraint". The statement in the trigger list now names the four document tables as well, so that it is again the trigger that refuses it; the bare statement is kept in the test, in the group that is refused before a trigger is asked, beside `TRUNCATE journal_entry`. Nothing is asserted less: every statement the test tried is still tried and still refused. This uses the parent's allowance for an existing test that names tables one by one, and is reported under rule 3.
3. **`server/ledger/owner.py` is not in the spec's Files Reference.** `bill_assessment` and `record_owner_payment` share the lock on the unit, the reading of what is open and unapplied, the posting of `prepaid_application` entries and the insertion of application rows. `applications.py` stays the pure function the spec describes, with no import from Django, so those shared steps have a module of their own.

### Tables

4. **Names.** Keys that include the unit are `<table>_company_association_unit_id_uniq`. References that include the association are `<child>_<column>_same_association`, as in child 2; an application's references to its charge and its payment are `owner_application_charge_id_same_unit` and `owner_application_payment_id_same_unit`. The unique keys are `owner_charge_unit_kind_period_label_uniq` and `vendor_bill_vendor_invoice_number_uniq`. The triggers are `<table>_immutable` and `<table>_no_truncate`, both calling child 2's `ledger_append_only()`.
5. **Every `entry_id` carries the wider reference `(company_id, association_id, entry_id)` to `journal_entry`.** The spec writes it out for `owner_charge` and says "the receipt entry", "the entry whose lines record it" and "the entry" for the other three. A document that could point at another association's entry would break ledger rule 8.
6. **`owner_application` has the wider reference to `unit` as well,** which the spec's "as above" asks for, beside the two four-column references to its charge and its payment.
7. **Checks the spec's column rules imply:** the charge kind, the form of the period label, every amount above zero, the reserve share from 0 to the amount, the payment method, a reference that is null or 1 to 200 characters, an invoice number of 1 to 100 characters and a description of 1 to 200. The period label's pattern is written once, as `PERIOD_LABEL_PATTERN` in `server/ledger/models.py`, and used by the database check and by the payload type.
8. **What the database does not enforce, on purpose.** An application's `effective_date`, the kind and date of the entry a document points at, one document per entry, and an application staying within what is open: L3-14 needs rows that break each of these to be accepted, so that the checks can be shown to catch them. The parent's known limits say the same.
9. **Indexes.** Django's default index on every foreign key, and nothing more. The commands read by `unit_id`, which has one.
10. **`REVOKE ... TRUNCATE` is written out,** as in child 2 and the audit migration, though `db/privileges.sql` never grants it.

### Commands

11. **`reserve_cents` above `amount_cents` reports `reserve_exceeds_amount` at `payload`,** a custom error type on a validator of the whole payload, like the ones in decision log 0007, item 10 and 0013, item 20. It ends `validation_error`, 422 over HTTP.
12. **`reference` may be left out as well as sent as null.** Both mean no reference, as for the optional fields of M0.
13. **`PeriodLabel` lives in `bill_assessment.py`, `PaymentMethod` in `record_owner_payment.py` and `InvoiceNumber` in `record_vendor_invoice.py`.** `server/ledger/types.py` is child 2's and is not changed.
14. **Order inside a handler.** For the two owner commands: lock the unit, `not_set_up`, plan, post the command's own entry, post the `prepaid_application` entries oldest date first, insert the document, insert the application rows in the order they were planned. For `record_vendor_invoice`: `wrong_association`, `not_expense_account`, `vendor_inactive`, post, insert the bill. A repeated period label or invoice number is found only at the insert, as the spec says, so a repeat that is also dated in a closed month or outside every period reports `period_closed` or `no_period`, not `duplicate`.
15. **`record_vendor_invoice` takes no lock.** Of two calls with the same vendor and invoice number at the same time, the unique key lets one in.
16. **The payable account is found by role:** `operating_payable` or `reserve_payable`, by the code of the expense account's fund.
17. **A vendor's trade is not compared with the expense account.** The spec does not ask for it; the replay of child 4 chooses the account by trade itself.
18. **`association_of` uses `association_of_unit`,** imported from `actions/commands/set_ownership.py`, which is not changed.
19. **Lines.** The command's own entry carries its lines in the order of the spec's tables, then the prepaid pair. A charge whose whole amount is the reserve share has four lines: the operating revenue line is the one "omitted when zero". `applied_cents` in both results counts every application the call made, whenever it takes effect.
20. **`plan_applications` passes over a charge with nothing open and a payment with nothing unapplied,** so it never plans an application of zero, which the database would refuse.

### Checks

21. **Nothing in `checks.py` shares code with the commands.** The lines an entry should have are written out a second time there, from the documents alone, for the reason decision log 0011 gives for the oracle.
22. **An association with no ledger has no problem.** Each check returns an empty list for it: it can have no document and no line.
23. **One rule added to `document_link_problems`: an application's entry is dated the day the application takes effect.** The three rules for an entry each require it of the applications that point at that entry; stated for the application, it also covers an entry that is dated after `as_of` and so is not rebuilt yet.
24. **"Points at it" counts documents in scope.** A charge due after `as_of` that points at an entry dated on or before it is not read, so the entry is reported in its own month as having no charge; the charge is reported from its due date on, for pointing at an entry of another date.
25. **`owner_ledger_problems` covers every unit that has a charge, a payment, an application or a receivable or prepaid line in scope.** Applications beyond a charge's or a payment's amount are reported for the charges and payments in scope.
26. **`vendor_ledger_problems` compares each vendor with each of the two payable accounts on its own.** A bill's fund is the fund of its expense account.
27. **The wording of the problems is part of what the tests check,** as the trigger messages are in child 2.

### Tests

28. **Test support that is not in the spec's file list:** `server/ledger/tests/documents.py` (payload builders, the commands as a test calls them, a unit's balances on a date, the four checks run together, and documents written by raw SQL).
29. **L3-12 is an autouse fixture in `test_documents.py`.** After every test of that module it runs the four checks, and the fund totals, for every date from the earliest entry to the latest, in every association of the company that has a ledger. A scenario cannot forget it.
30. **`test_checks_catch_a_broken_ledger` runs once per kind of damage,** nine times. Each run first proves the books tie with everything the damage will be done to already in place, then requires the guarding check to report from the date the damage is dated and not the day before, and, where L3-14 says every total still agrees, requires the other three checks to report nothing.
31. **The rules the nine kinds do not single out have tests of their own,** `test_each_rule_of_the_link_check_reports_on_its_own` and `test_owner_and_vendor_checks_report_each_thing_they_guard`. Without them, a rule of a check could be removed and the nine kinds of damage would still be caught by another rule. The two rules about an application that points at an entry of another charge or another payment were added to the first after a deliberate break of one of them passed every test.
32. **The third call of the two race tests is a direct insert of a `residency` row,** not a command. No command writes a row that references a unit without locking the unit `FOR UPDATE` itself, which would wait for either kind of lock.
33. **`test_concurrent_bills_one_payment` is a second race,** two bills over one prepaid payment. The spec asks for the payments' race only; each owner command takes the lock in its own handler, and each needs it.
34. **The property test draws period labels and invoice numbers from small pools,** so that some calls repeat one, and requires that every call ends `executed` or `duplicate` and no other way. It has one explicit example that holds the out-of-order sequence of L3-9a.
35. **Equal dates are tested with ids written by the test:** the row with the larger id is written first, so the order of ids is not the order of creation.
36. **`test_cross_company_ledger_commands` gained a second table of builders,** `CROSS_COMPANY_DOCUMENTS`, because the new commands also need a unit or a vendor of the caller's own company, which the existing builders are not given. Its assertions are unchanged and its count of calls rose from 8 to 16.

## Alternatives considered

- Item 1: a reserve share in the fixture, and changing the two child 2 tests to subtract it. The task forbids changing child 2's tests beyond what is listed, and the fixture does not need the share.
- Item 2: stopping the build on it. The refusal still happens, the trigger is still shown to be what refuses a `TRUNCATE` of the journal with everything that depends on it, and the parent's allowance names this kind of edit.
- Item 3: putting the shared steps in `applications.py`. It would then import the models, and the unit tests of the walk would no longer be tests of a pure function.
- Item 8: a trigger that checks `effective_date`. L3-14 inserts a row that breaks it and expects the check, not the database, to object.
- Item 14: looking for a duplicate before posting. The spec says the unique key decides, and a look-up first would race with another call.
- Item 23: leaving the date to the per-entry rules. An application that points at an entry dated after `as_of` would then be reported by `owner_ledger_problems` only.

## Tradeoffs accepted

- Item 1: the fixture's books never move the interfund accounts.
- Item 14: a caller's wrong date can hide a duplicate behind `period_closed`.
- Item 29: every test of `test_documents.py` pays for a few hundred queries at teardown.
- Item 32: a test writes a row around the commands, as the raw-SQL tests do.

## Revisit

When the founder reviews child 3. Item 9 after child 4's replay is timed. Item 8 in the corrections child, with decision log 0011's "document-to-line enforcement in the database".

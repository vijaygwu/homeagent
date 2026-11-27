# 0032: Choices made while building M3 piece 2, the board packet

Date: 2026-11-27
Decided by: the implementing agent, inside the room `docs/specs/m3-2-board-packet.md` leaves. The items were not put to the founder one by one; the ones the founder may want to look at first are under "For the founder to look at".

## Decision

Each item is a place where the spec is silent and the intent was clear enough to choose. No item changes a figure of the spec's section "What the founder should see".

The spec was amended on `main` at `637913f` while this piece was being built, after the table, the command, the content and the two endpoints were written and before any page was. The amended text was taken into the branch as a file copy (`e674b9d`), and it is the text these items refer to. Nothing that had been built differed from it.

### The confirmation "The content" asks for

1. **No amount a part of a packet reads can change for a closed month, other than the budget's.** Read from the code of this branch, part by part:
   - *The four statements* sum journal lines by their entry's date, charges by their due date, applications by their effective date, payments by the day they were received or paid, and bills by their invoice date, each up to the month's last day. Every command that adds one of these posts an entry dated that same day (`bill_assessment` on the due date, `record_owner_payment` on the day received, `record_vendor_invoice` on the invoice date, `pay_vendor_bill` on the day paid, `transfer_between_funds`, `record_bank_item`, `post_journal_entry` and `reverse_journal_entry` on the date given), and the journal's own trigger refuses an entry whose month is closed. Months close in order, so every earlier month is closed too. An application takes effect on the later of its charge's due date and its payment's day (`ledger/applications.py`), so one made after the close is effective after the month. Every one of these tables is append-only, and so are the chart's accounts and funds, whose names and codes the statements show.
   - *The budget* is the stated exception: `adopt_budget` may adopt the year's budget after the month is closed, when none was adopted before. Once adopted it cannot change.
   - *The bank accounts.* `open_bank_account` refuses once the ledger's first month is closed, so the list of accounts is fixed. A closed month has a statement for each, which cannot be taken in again. Every line of every statement up to that month is matched, since a reconciliation needs that and the close needs a reconciliation; a bank line that has a match takes no other, and a journal line is matched once. A match made later is to a bank line of a later month, and `figures` counts a match only when its bank line was posted by the month's last day. So the books' balance, what is in transit and what is outstanding as of that day cannot move, and neither can the difference, which stays zero, nor `current`, which compares four figures that cannot move.
   - *The payments* of the month are rows of `vendor_payment` dated in it: `pay_vendor_bill` posts into the month of the day paid, which is closed.
   - *The cash accounts* are rows of the chart.
2. **Three things that are not amounts can differ in a later version,** and they are the three the spec names: the budget, when none was adopted before; who reconciled a bank account and when, since `reconcile_bank_account` does not look at the month's state and the latest reconciliation is the one shown; and a vendor's name, through `update_vendor`, and with it the order of the vendors' rows under a fund and of the payments made on one day. `test_versions_keep_the_old_packet` shows all three and that every amount of the two versions is equal.
3. **No other difference was found.** No command of this branch renames an association, a unit, a bank account, a fund or an account, changes an association's first fiscal month, or changes a staff member's email. A closed period's row can no longer be updated, so `closed_at` stays. If one of those commands is ever added, what it changes is saved in packets already made and read afresh in new ones.

### The table

4. **The model is `BoardPacket`,** in `server/packets/models.py`, on the table `board_packet`. Names: the unique key `board_packet_association_period_version_uniq`; the checks `board_packet_version_check`, `board_packet_content_version_check`, `board_packet_made_by_type_check`, `board_packet_made_by_id_check`, `board_packet_note_check` and `board_packet_content_check`; the reference that includes the association, `board_packet_period_id_same_association`; the triggers `board_packet_immutable` and `board_packet_no_truncate`, which call the ledger's `ledger_append_only()`, and `board_packet_period_closed`, which calls a function of the same name.
5. **The trigger that asks for a closed period takes no lock.** The journal's trigger reads its period `FOR SHARE`, because a post and a close must wait for each other. Here there is nothing to wait for: a period only goes from open to closed, so a month found closed stays closed, and a month found open is refused whatever happens next. The period is read through the fence, so a period of another company is not visible and is refused with the same text.
6. **That trigger runs before the fence's own check and before the references are looked at.** So a row under another company's id that names that company's month is refused as "needs a closed period", not by the fence; the fence itself refuses a row under another company's id that names a month the caller can see. `test_packets_are_fenced` shows both.
7. **`board_packet_association_id_same_company` can never be the only thing that refuses a row.** A row whose association is another company's also breaks the wider reference to its period. The two-column constraint is there because `test_same_company_fk_everywhere` requires one for every reference between fenced tables.
8. **The note's length is checked in the database with `char_length`,** which counts characters as the payload does. `REVOKE ... TRUNCATE` is written out, as in the earlier migrations.

### The command and the content

9. **A refusal of the content is a `PacketContentError`,** a plain subclass of `Exception` in `server/packets/content.py`. It is not a `CommandError`, so the call ends `failed` with `internal_error`, as the spec asks, and the audit entry's detail names the class.
10. **`summarize` is a function of the other seven keys.** It reads nothing else, which a test holds to by giving it parts changed by hand. It raises for a fund of the balance sheet that `cash_accounts` does not name and for a cash account that is not among the fund's assets; `cash_accounts` itself raises for a fund `CASH_ROLES` has no role for.
11. **The content is turned into plain JSON by this module, not by an encoder:** an id as lowercase text and a date as `YYYY-MM-DD`. Anything else that is not text, a whole number, a boolean, null, a list or an object is refused, a float among them. A time is already text in every body, written with `iso_utc`.
12. **A bank account's item is built key by key,** with the nine keys the spec lists and the statement's two, and not by taking keys out of the reconciliation's body. A key the reconciliation endpoint gains later is then not saved in a packet of version 1 by accident.
13. **A null difference or a null reconciliation is refused as a null statement is.** The spec's list of what the builder refuses names the statement, the difference of a cent and the reconciliation that is not current; the item's type requires all three, so each null is refused.
14. **The command's steps are in the spec's order,** so an association with no ledger ends `not_set_up` whatever month is asked for. `insert_packet` is a function of its own so that the test of two calls at once can hold the first just before it writes.
15. **The summary's check of size is `largest_magnitude` over the whole content,** which also looks at a check's number and at the counts. Both are far below the limit.

### Reading

16. **A packet whose saved content is not of the shape its `content_version` names answers 500,** the server's own error, and never part of a packet. Only a row written around the command can be one. A key that the shape of version 1 does not have is dropped by the endpoint's types; `test_saved_packet_reads_back_equal` requires the answer to equal what was saved, so such a change to a statement's type fails there.
17. **`closed_at` of a packet's period may be null in the schema.** The close always sets it. Tests of earlier pieces close a month by an update of its status alone, and such a month is closed for the database.
18. **`content_version` is typed as a whole number,** not as the constant 1, so that a second shape can be added to the same field.
19. **The list reads no note and no content.** `has_note` is worked out by the database.

### The sample file

20. **`web/src/pages/board-packet-v1.sample.json` was written from a packet the command made** for the books of `packet_books` with three payments, read through the endpoint, and then changed by hand: every id, name, email and time was replaced by a made-up one, the units were given the labels 101 and 102, and the reserve account was given the system actor as its reconciler, so that the page test reads a staff member and the system. Its figures were not touched, so its balance sheets are in balance, its aging statements agree with the books, and its summary follows its parts, which the server test checks with `summarize`. It is version 1 of 2, so that the cover's line about a newer version is in the text the page test compares.
21. **Its times are chosen to fail if a page ever builds a calendar object from them:** made one microsecond before midnight UTC and reconciled at midnight UTC.

### The pages

22. **A staff member with no email reads "A staff member".** The command always stores a staff member the server can find; the text is for a row written around it.
23. **A count is written as its digits,** in the summary and in the lines under the payments, as the statements page writes "Units that owe: 5." The note's "5,000 characters left" has a separator, as the spec words it.
24. **The month and the note are disabled while a call is on its way,** as well as while its result is not known. The spec says the button cannot be pressed then; the card of `test_packet_form_keys` says the month or the note must not be changeable before an answer.
25. **How an answer is read.** An answer of 403 reads "Your role cannot do this." whatever its body holds. Any other answer whose body is an object with a text `error_code` shows that code. An answer with none is a refusal from 400 to 499 and not known otherwise; a body that is not JSON has no code.
26. **The cached answers of one association's packets share one key.** The list is kept under `["board-packets", <association>]` and a packet under that and its id, so one removal makes both be read afresh. The months are kept under the key the statements page uses.
27. **The packet page puts its links and the Print button above the cover,** as the spec orders them, and in its three states with no packet the heading "Board packet" above the links, as the statements page has them.
28. **Each bank account is a region named by its `<h3>`,** drawn by the statements page's own `FundSection`, which moved with the four tables.
29. **A row of a table with a label has the label as its row heading** (`th scope="row"`), in the two summary tables and the bank tables.
30. **A payment's row is keyed by its vendor's id and its invoice number,** which a vendor uses once. The saved content holds no id of a payment.
31. **On paper the sections that start a new page are told by a class:** every section has `packet-section` and the note's has `packet-note-section` as well, and the rule is for the first without the second.

### For the founder to look at

32. **A test reads the words of one SQL statement.** `COLLATE "C"` cannot be shown by an order of rows on this project's database image, whose own order of text is by code point, as child 8 found. `test_payments_are_in_the_order_the_packet_states` holds the `ORDER BY` of the payments as text, beside the order of three payments of one day.
33. **`ledger/api.py` changed more lines than it changed code.** The view's body moved into `reconciliation_view` above it, and git shows the view as removed and added. Nothing in it was reworded.
34. **The fixture's comment on the budget still says it is the last command.** The spec asks for lines to be added and none reworded in files the other branches touch; the line added under it says the packet is now the last.

### What the deliberate breaks showed

35. **Seven places where one break could not be seen were found while the list of breaks was written, before any was made,** and each got a test or a simpler line:
    - the `(company_id, id)` key of the table was asserted nowhere: `test_packet_triggers_and_privileges_exist` now names the table's two unique keys;
    - what `plain` refuses was asserted nowhere: `test_content_is_plain_json`;
    - a statement function that returns nothing was never tried: a case of `test_a_packet_needs_a_cash_account_for_every_fund_and_figures_that_fit`;
    - that `reconciliation_body` makes no check of size was asserted nowhere: `test_the_reconciliation_body_has_no_check_of_its_size`;
    - the two endpoints looked at the maker's kind before they looked a staff member's email up, and `_maker` looked at it again, so neither alone could be shown to matter: the kind is now looked at in `_maker` only, and `test_packet_makers_are_named` holds it with an agent's packet that carries a staff member's id;
    - no command opens a bank account after a ledger's first day, so the filter on `opened_on` could not be shown through commands: `test_a_bank_account_opened_after_the_month_is_not_in_its_packet` writes one by raw SQL;
    - `cash_accounts` and `summarize` both refuse a fund with no cash account, so the first alone could not be shown: the test of `CASH_ROLES` now calls `cash_accounts` on its own as well.
36. **Two breaks of the pages were caught by no test when first made.** That the list page waits for the months as well as the list: the test asserted the loading text one tick after the list's answer, before the page was drawn again, and now waits until it is. That the line about what was paid ahead stays out of the statements page: no test of that page would have seen it there, and `Statements.test.tsx` may not gain one, so a test in `BoardPacket.test.tsx` draws the shared component without the packet's setting and compares its whole text.
37. **The browser test's breaks were run on one database,** with the packets of the run before deleted by the database's superuser between runs, in this project's own `db` container (progress file, "Deviations"). The alternative was to rebuild the full world eleven times.

## Why

A packet is what a board was given. Each choice keeps it that: what is saved is checked before it is saved, what is read is what was saved, and where the database can hold a rule it does.

## Revisit

- When a command can rename an association, a unit or a bank account, or change a staff member's email or an association's first fiscal month: item 3.
- When a statement's shape next changes: items 12, 16 and 20.
- When board members can sign in: who reads a packet, and items 22 and 25.

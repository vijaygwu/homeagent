# 0086: the builder's choices in the invoices a vendor sends

Date: 2026-12-21
Decided by: the builder of `docs/specs/m3-6-a-vendor-sends-an-invoice.md`, for every choice the spec left open. The spec's ten decisions and the changes in shared folders its "Files" names were approved by the founder on 2026-12-21. Each choice below is the builder's and can be changed by the founder's session.

1. **The text after no answer on the vendor's page** is "We could not confirm that your invoice was sent. It may or may not have been. Try again without changing it: it will not be sent twice." The spec gives its sense and no words. It follows the owner's page.
2. **A press keeps its id after any answer that proves nothing**, a 500, a 502 and a 403 among them, and not only after no answer. The page still says "Could not send. Try again." A 200, a 409 and a 422 end the press.
3. **The field a typed association is written in is named "Name of the association"**, and the list's empty choice reads "Choose an association". A vendor with no bill finds "Another association" chosen and its field open.
4. **The vendor's list does not show what an invoice was for.** The spec's line for the list names the number, the association, the day, the amount and the state, though the answer holds the text.
5. **Lines of the vendor's page the spec does not word**: the link back is "Back to your invoices", and an empty list says "No invoice here.", as the vendor's first page does.
6. **A bill of another vendor under a submission's key counts for nothing, and neither does one the system recorded there**, in the statement and for the row that was read. No page sends either.
7. **A submission's item on Work carries the amount as `total_cents`**, the name a line of bills has, so that an item gains one name, `submission_id`, and no second one for money.
8. **The function that keeps the two tables append-only is `vendor_submission_append_only`**, since a test holds the database to one function whose name holds `portal`.
9. **The browser file works its vendor out from the world's files** and stops with a sentence where it is one of the three `web/e2e/zz-vendor-choice.ts` names or is no plumber.
10. **The vendor portal's app imports one table of the agents, `InvoiceCoding`, in `api.py` alone.** The spec has the staff's page name the email of a waiting proposal of the same invoice, and that table says which email it is. `server/vendorportal/tests/test_sends_nothing.py` forbade every import of the agents; it now allows this one name in this one file and still refuses every other. A table is read: nothing is sent and no model is asked.

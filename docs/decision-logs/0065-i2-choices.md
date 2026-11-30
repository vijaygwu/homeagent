# 0065: Choices made while building a next step in the inbox

Date: 2026-11-29
Decided by: the implementing agent, inside the room `docs/specs/i2-a-next-step-in-the-inbox.md` leaves. Nothing here was put to the founder item by item. Items 2, 3, 9, 13, 19 and 25 are the ones to look at first: how the database's first reading for possible duplicates is kept from being narrower than the rule; what counts as a line of an email's body; that `unlinked_bill` is sent whenever no handling names the bill under the key; that the form's fields are `required` and an empty one sends nothing and says nothing; that a bill a person recorded and the email does not name is shown to every reader; and that the test of the agent's requests makes a company of its own.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires. The one finding that needed the founder's session, a count in `server/work/tests/test_waiting.py`, is no choice of mine and is said first in the progress file.

### The rule of the mark

1. **`is_pair` works on what `names` gave each email, worked out once for an email.** `names(from_address, body)` gives the sender's address in lower case and the number the body names, or nothing where either is missing, and `is_pair(first, second)` compares two such values. So the list works the rule out once for each email of a page and each candidate, and not once for each pair.
2. **The database's first reading is made so that it can only be wider than the rule.** It asks for the emails whose body contains one of the page's numbers, by `LIKE` on the exact characters, and whose sender matches one of the page's addresses by a regular expression that has a class for every ASCII letter: the letter, its capital, and for `k` the Kelvin sign, which lower-cases to `k`. The rule lower-cases with Python and the database would with its own collation, and the two differ outside ASCII; a class per letter depends on neither. An address that holds a character outside printable ASCII gets no pattern, and when any address of the page has none the reading does not narrow by sender at all. A test walks every code point and holds `same_letter` to Python's own lower-casing, and another holds the first reading to the rule on senders and numbers written oddly.
3. **A line of a body is what stands between two line feeds.** The body is split on `"\n"` and on nothing else, and a line counts when it starts with `Invoice number:` at its first character. A carriage return stays at a line's end and is trimmed with the number's other spaces. `str.splitlines` would also break a line at a form feed and at eight other characters, and a number could then be read out of the middle of what a person sees as one line.
4. **The readings ask the rule with two statements at most**: the candidates, and the rows of `different_invoices` among the page's emails and the candidates. A page with no email that names a number asks neither.
5. **`possible_duplicates` orders the others by the time they were taken in and then by id**, as the list itself is ordered, so that the two readings agree on which stands first.

### The three commands

6. **Who may carry one out is one function, `person(ctx)` of `server/agents/handling.py`**, which raises `CommandDenied` for an actor that is not a staff member. Each handler calls it first. `agent_may_execute = False` already holds an agent to a proposal; the function is what refuses the system actor, which the action layer would otherwise let through.
7. **The order of the refusals.** `mark_email_recorded`: `already_finished`, then `no_bill`. `mark_email_set_aside`: `already_finished`, then `not_waiting`, then `bill_recorded`. `mark_emails_different`: the payload refuses two equal ids as not valid, then `already_different`, then `not_a_pair`. The spec names the refusals and not their order; what a person can do about a refusal comes first.
8. **`bill_of_email` reads an approved proposal's bill only where the proposal is of `record_vendor_invoice`**, by the vendor and the invoice number of its payload. A proposal of another command under a coding names no bill.
9. **`unlinked_bill` is sent whenever a staff member's bill stands under the email's key and no handling names it**, whatever the email's status: for a new email, one that needs a person, one to decide, a rejected one and one that was set aside. The page decides what to offer from it.
10. **`mark_email_recorded.association_of` gives the bill's association**, read from the bill under the key, and none where no bill stands there, so that the refusal `no_bill` is an entry of the company.
11. **The rule of what the three commands name is `_an_email` of `server/audit/things.py`**, the renamed `_log_invoice_coding`: the four commands name their email the same way, and one function says so. `mark_emails_different` names the email of its payload's `email_id`, the one that was open.

### The readings

12. **A fund with no expense account is not among the form's choices**, and an association whose every fund is so has none. The statement reads expense accounts and builds the funds from them; a fund a person could choose and then find no account under would be a dead end.
13. **The list reads the names of associations and vendors only for its own page's emails**, in the statements it already had, widened; the bills of the handlings are one statement more, asked only when a handling of the page names a bill.
14. **`_handling_step` names the person by the staff member's email and falls back to `staff`** where the row of the staff member cannot be read, as the trail's other steps do.
15. **`GET /api/bill-options` takes `on` as an optional day** and gives every vendor a standing of `null` without it, as the bills' list does. The page always sends it.

### The page

16. **The form's fields are `required`, and a press with an empty field sends nothing and writes nothing of its own**: the browser says which field is empty. The amount alone has words of the page's, since the browser cannot say what an amount is.
17. **An amount's ends are trimmed, and its dollars hold at most ten digits.** `centsOf` joins the digits of the dollars and the two of the cents and reads them as a whole number; ten digits of dollars and two of cents is a number every browser holds exactly.
18. **The form of a setting aside holds exactly the four reasons, with the first chosen.** There is no empty choice: a reason is always sent.
19. **The words for the refusals of "Finish this email" that the spec's table does not hold**: a 403 reads as the page's sentence for a person who is not allowed, `already_finished` asks the email again and shows what it now holds, and anything else reads "Could not save. Try again."
20. **Where an email cannot be asked again after a call with no answer**, the page says so with a button, "Fetch the email again", and keeps the form: nothing is sent again by the page itself.
21. **A bill that stands under an email's key and that the email does not name is shown to every reader**, with its sentence; the button "Finish this email" is drawn for the three roles alone.
22. **The notice "The bill was recorded. The email does not name it yet." is shown only where the email, asked again, holds no handling.** Where the second command failed and the email reads finished all the same, another person finished it, and the page shows that.
23. **The key of `mark_emails_different` is `keyFor` with the row `<email id>:<other id>`**, so that two pairs of one email have two keys. The keys of the two other commands of the page are `keyFor` with the email's id.
24. **`accountLine` stands in `InvoiceInboxNextStep.tsx` and `InvoiceInbox.tsx` hands it on**, so that the code of a proposal's account and of a recorded bill's is one function and the importers of the old place are as they were.
25. **`EmailView` is no longer keyed by the email.** Its state is set back when the address names another email, and its parts are keyed. Keyed as before, the pane's own element was made anew for each email, and two existing tests hold it to one element.

### The look

26. **Three classes more than the spec names: `bill-fields`, `possible-duplicates` and `handled`.** The first is the grid of the form's fields, its alert and its buttons; the second holds the marks of an opened email; the third what stands under "What a person did". The form has no class of its own: `record-form` and `record-fields` are classes of the vendors' records, and a rule for one would have reached the other. All are in the list of the test of the style sheet.
27. **`.quiet` declares `background: none`** as well as the muted ink, so that a finished email's mark stands on the row's own ground and the pair of the look's test is the row's.
28. **Photograph `40` shows a pair**: the stubbed emails of that photograph hold `possible_duplicates`, the one to decide and the rejected one naming each other, so that the list's two kinds of mark are both in a picture.

### The tests

29. **The test of the agent's requests makes a third company**, with the bootstrap's own function, since the shared fixture now sets an email aside in each of its two and the criterion asks for a company where nobody has finished one.
30. **`test_runs_api.py` and `test_inbox_commands.py` gain import lines and no line they held changes.** Where a new test needed a model that the file's own import line does not name, it reads by a plain statement, so that the import line stays as it was.
31. **The new helper of `server/work/tests/support.py`, `emails_a_person_finished`, needs two import lines there**, `execute` and `bill_key`. The spec names the helper and not the lines.
32. **The statements of the list are counted inside one test, for a page of two and a page of fifty**, and the numbers before and after this piece are in the progress file. The test compares two counts made inside itself, so that it holds on any worker.
33. **The step of `scripts/check_prod.sh` compares the two readings as text**, each the three tables' columns and rows as JSON, held in the container's shell. It also fails unless the reading holds three emails, three codings and at least eleven proposals, so that two empty readings cannot pass as equal.
34. **A test holds the ledger's command to its digest**: `test_the_ledgers_command_is_as_it_was` pins the SHA-256 of `server/ledger/commands/record_vendor_invoice.py` as this piece met it, and the seven fields of its payload. The spec shows that the command did not change by the branch's diff; the founder's session asked that a test hold it. A later piece that changes the command by its own spec brings the digest to the change and says so, as the digests of the style sheet are brought.
35. **The browser files find a field of the form by its role and its name**, `combobox` or `textbox`, and not by its label's text: the text of a label that holds a list of choices holds the choices too, so an exact match on the label's words finds nothing, and a loose one could find a second field through a vendor's name.

## Consequences

- A sender written with a character outside printable ASCII makes the page's first reading wider and never narrower. On a company with very many emails that name one of the page's numbers this is one statement that reads more rows; the page's own emails bound it by their numbers.
- Whoever gives the form a field keeps it `required` or gives it words of its own.
- Whoever adds a command of the inbox calls `person(ctx)` first and gives it a place in `_an_email` or a rule of its own.

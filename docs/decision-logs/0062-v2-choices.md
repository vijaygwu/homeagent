# 0062: Choices made while building the vendors' records

Date: 2026-11-29
Decided by: the implementing agent, inside the room `docs/specs/v2-vendor-records.md` leaves. Nothing here was put to the founder item by item, but for item 44, which the founder's session allowed on that day. Items 16, 17, 18, 27, 30, 32, 33, 37 and 49 are the ones to look at first: that the list always reads the facts, how the bills' reading reads them, where the standing's shape for an answer is written, how a test puts a fixed day in the place of today, how a vendor's page learns who is signed in, what an empty list says, the space between a name and its mark, two full stops the spec does not write, and that a bill's mark stands under the vendor's name.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### The world's file

1. **The file holds no draw.** `build` gives the lines and every vendor's eleven draws side by side, `Built.lines` and `Built.draws`; the hash of the draws is worked out by the test from the second. The documents' answer key held its draws in its file; this piece has one file, and a line of it is what a command records.
2. **A vendor's workers' compensation has the carrier of its general liability**, the name and the kind of draws 4 and 5, and ends on the same two days, the first of `cover_month` in 2026 and in 2031. The spec says "two rows, as general liability, with the number of draw 7" and gives no carrier of its own.
3. **One of the five differs in one thing and keeps the rest of what its draws give.** The vendor with no tax form keeps its cover and its license; the one with expired insurance keeps its workers' compensation, when its draw gives it one, with its two rows; the two that have a license whatever their trade take its number and its month from draws 10 and 11.
4. **The five days are five constants**, `STATED_DAY` and the four days on which the four that have a day end, and the two years are `EARLIER_YEAR` and `LATER_YEAR`. A day is written by a function of the module from three whole numbers: the module imports neither `time` nor `datetime`.
5. **Two of the five places that are one raise `VendorRecordsError`**, which the command prints in one line, as a `world.json` that lacks its vendors does.
6. **`build_vendor_records` prints two lines**, the counts and the hash, and then whether the file is the pinned one. No line of the file is printed.

### The tables and the commands

7. **The migration holds the models in the order of the spec's part 2**, the tax form, the certificate and the license, with Django's constraints inside each model's options, as Django 6.1.3 generated them. `makemigrations --check` finds nothing to add, and the migration runs backward and forward.
8. **A policy number and a license number are held three times**: by a pattern of the payload, by a length of the payload, and by the database's check. The pattern and the two limits stand once, in `vendors/models.py`.
9. **The seven classifications are written in three places**, the settings, the payload's type and the migration, since a migration cannot read a setting that may change after it. `test_registry.py` holds the first two to each other and `test_tables.py` the database's check to the settings. The two kinds of cover are the model's, the payload's and the answer's, held the same way.
10. **A handler is one insert.** It reads nothing, locks nothing and raises nothing of its own, so no error code is added.

### The rule

11. **The three facts are a small frozen class**, `StandingFacts`, in the order the statement gives them.
12. **Which row stands is two functions of the rule's module**, `standing_rows` and `facts_of_rows`, for a vendor's reading, which works from the rows it lists. The statement's fragments say the same with `DISTINCT ON … ORDER BY …, id DESC`. `test_the_condition_is_the_rule` and V2-12's test hold the two ways to each other.
13. **In a statement the facts are one lateral join, `facts`, and the day one cross join, `asked`**, which takes the day as its one parameter. So the day is handed to a statement once however often the condition names it, and the condition is plain text with no parameter of its own.
14. **The condition "not in good standing" is five terms, one for each state, in the rule's order**, and is a function, `not_good_sql()`, so that it reads `SOON_DAYS` when it is asked, as the rule in Python does. A term for an expired record is implied by the term for one that expires soon; it is written all the same, so that the condition reads as the rule does.
15. **A row's state for a tax form has a function of its own**, `tax_form_state`, and needs no day.

### The readings

16. **The list's statement always reads the facts**, with `on` and without, so that it has one shape and a row always has eleven columns. Without `on` the answer's `standing` is null. The cost is three small subqueries for each vendor of a page whose request names no day; the pages of this piece always name one.
17. **The bills' reading reads the facts with `standing_facts`, once for its page**, and only when the request names a day. So `_BILLS_SQL` is as it was, one statement names `vendor_bill`, and a request with `on` sends one statement more, whatever the number of bills or vendors. The spec allows either way.
18. **The shape of a standing in an answer, `VendorStandingOut`, and the function that fills it, `standing_out`, stand in `server/ledger/api.py`**, with the bills list, and `vendors_api.py` takes both from there: that file already imports from `api.py`, and the other direction would be a circle. The ledger's two reading modules import `vendors.standing` and `vendors.settings`; no command of the ledger does.
19. **`attention=true` without `on` answers 422** with the type `missing` at `query.on`, raised in the view as a bad cursor is.
20. **A vendor's records are put in order in Python**, by their ids, which rise with time: a license number is ASCII, so the order of the numbers is the order of their characters.
21. **A year's row of an association is the sum of the amounts of its bills paid in that year**, as the row by association sums them. A bill has at most one payment, for its whole amount, so it is the sum of the payments too, and a test holds each year to the months' payments.
22. **A tax form's `state` is given with a day and without one**: `on_file` or `replaced` turns on no day.
23. **`vendor_list_rows` takes the day as a fourth value by place**, and only under `attention`; `vendor_figure_rows` is as it was, and the records are read by `vendor_record_rows`.

### Loading and the demo

24. **The report's map is named `records`**, and `verify_vendor_records` prints how many tax forms, certificates and licenses it found as written.
25. **The vendors of the world are those of `id-map.json`.** A row recorded for a vendor a person made by hand is no difference to `verify_vendor_records`; a row more for a vendor of the world is one.
26. **The three agents' demo tests count the commands of the two steps with one helper**, `vendor_record_commands` of `server/vendors/tests/support.py`, which counts the lines of the file the first step wrote. `test_demo_year_and_packet.py` counts them itself.

### The day

27. **A page test puts a fixed day in the place of today by replacing `readersDay` of `web/src/times.tsx`**, which `today()` asks: one statement at the head of `Vendors.test.tsx`, `Vendor.test.tsx` and `Bills.test.tsx`. `dayAsked` calls `today()` inside its own file, and a replacement of `today` alone would not reach that call.
28. **`readersDay` writes a year of four digits**, padded, and takes the month and the day from the formatter's two-digit parts.
29. **A day's field takes the days from 0001-01-01 to 9999-12-31**, by its `min` and `max`, and a text that is no day changes nothing. `onOf` of `Vendors.tsx` gives the `on` of an address when it is a day; a vendor's page takes it from there.

### The pages

30. **A vendor's page reads who is signed in from the session the app already holds**, with `getQueryData`, and asks nothing. The app fills that session before any page is drawn. `useSession` would ask for it where it is not there, and the page's existing tests, whose lists of requests the spec does not let change, draw the page without one. A page drawn with no session offers no button.
31. **The address holds `q`, `show` and `on` in that order**, each only where it is there. The choice is `show=attention`.
32. **What an empty list says**: with a search, "No vendor matches."; else under "Needs attention", "No vendor needs attention."; else "No vendors yet.".
33. **A space stands between a vendor's name and its mark, and between the grey pill and the amber one.** A page's text then reads "Evergreen Landscaping No tax form on file" and not the two run together, for a person who copies it and for one who has it read out. The look's test holds the space.
34. **A vendor's standing is two paragraphs**, `p.vendor-status` with the pills or the plain words and `p.vendor-standing-day` with the day. An active vendor whose answer holds no standing has neither.
35. **Each of the four cards is `div.table-card vendor-record`** with its heading in an `h2.vendor-heading`, as the card of a vendor's bills is, and its table is named by that heading.
36. **The sum of a year's rows is the last row of the table's body**, of the class `year-total`, drawn as a row of totals is. It is no `tfoot`: Chromium repeats a table's foot on each printed page.
37. **Two full stops the spec does not write**: "No threshold is set for 2024." and "Read in" with the name of the instructions, a full stop, and "A setting: check it against the IRS's own text."
38. **The field of the classification starts at an empty choice, "Choose a classification"**, so that no classification is recorded because nobody looked. The field of the cover starts at general liability.
39. **A form checks its required fields itself before it sends**, with the ends of a text trimmed, and sends a text trimmed. A browser's own hint for an empty required field is left to the browser.
40. **After a command is carried out the form is closed and emptied**; after a refusal and after no answer it stays as it was, so that the same press sends the same key. The key's scope is the user, the command and the vendor.
41. **The line that says a record was made is `p.record-message` with the role `status`**, at the card's foot; a refusal is `p.error` with the role `alert`, as on the other pages.
42. **An address whose `year` the vendor has no payment in shows the newest year.**
43. **The mark on a bill's row is a small component of `Bills.tsx`**, `StandingMark`, used in the row and in the confirmation, and the line before the cash is `p.standing-note`.

### The tests

44. **Three counts of `web/src/words.test.tsx` outside the list of rule 4 were brought to their new numbers**: `:235` and `:248`, 96 to 102, and `:251`, `8 + 49` to `8 + 52`. Each moves only because there are three commands more. The founder's session allowed the first by name and the like of it on 2026-11-29.
45. **A new test takes what it needs of a module by `await import`** where that module is already named in an import line of the file: `readersDay` in `times.test.tsx`, the standing's functions in `states.test.ts`, `fireEvent` in `Vendors.test.tsx` and `Vendor.test.tsx`. So no import line a file held is changed.
46. **Every pair of the five states is tried but two**: "insurance expired" with "insurance expires soon", and the same of a license. One day is either before the day asked or within thirty days of it, so no facts make both apply.
47. **The stubbed answers of the words test hold no digit in a free text**: the policy number is `DEMO-GL-A` there and the name of the instructions "The instructions of the test".
48. **The photographs `49` and `50` are taken whole**, and `48` as the window shows it.

### After the first whole gate, the photographs and the breaks

49. **On the list of the bills a vendor's mark stands under the vendor's name**, a block of its own, and beside the name in the confirmation. Beside the name on the list it made the table 108px wider than its card at 1440px, for a role that is offered the ticks, whose vendor's cell does not wrap, and the row's button went out of view. Under the name the table is as wide as it is with no mark. A browser test holds the mark under the name and the button inside the card.
50. **The fields that stand in one row have one height, 38px, by the class `vendor-field`**: the two above the list of the vendors and those of the three forms. A day's field is taller than a choice's and a text's by itself, and the labels stood on three lines. The confirmation of the Bills page does the same for its own fields.
51. **The test of a year's payments takes the small world's third association over the year's end**, through 2026-01-15 with the months of 2026 opened, beside the two that V2-16 names. Without it a payment counted in the year of its invoice's day passed that test: in 2025 every payment the test replayed paid an invoice of 2025.
52. **The test that a standing does not block pays five bills more, of vendors that are not in good standing on the day of the payment itself.** Its bills are of March 2025 and the day its nine vendors' states are told against is 2026-12-15, so a command that told a standing against its own day would have refused nothing.
53. **In the list's test the vendor whose license ends soon is one that is in good standing on the day asked**, with a license to 2027-02-10, so that `attention=true` pages the spec's forty-one vendors and no more. That the day is the request's is held by the same vendor on 2027-01-10 and 2027-01-11.

### At the join with `main`, which held what waits first

54. **The line of a form's two buttons is laid out by `main`'s one rule, `.form-buttons`.** Both pieces had named that line `form-buttons`. This piece's own rule for it went, and with it the class's place in this piece's list in `styles.test.ts`: one class, one rule. The gap between the two buttons is 8px, where this piece had 10px.
55. **The three forms of a vendor's page follow look rule 14**, which came to `main` with what waits first: the keyboard's place goes into a form's first field when it opens and back to the button that opened it when it closes, on Cancel and once a command is carried out. The spec of this piece asks for forms behind buttons and says nothing of the keyboard; the rule binds every page of the joined tree.

## Consequences

- A request of the list with no `on` costs a little more than it did. No page sends one.
- The ledger's reading modules depend on the vendors' app. The dependency runs one way, and `test_does_not_block.py` holds every command of the ledger to no import of it.
- A person who records the same certificate twice from one open page sends the same key and records it once.

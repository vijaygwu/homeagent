# 0058: nine pieces from a study of the screens

Date: 2026-11-28 and 2026-11-29
Decided by: the founder, in the session, in one answer ("4") to a report on twenty pictures of the hosted demo; and the founder's session, where the founder left the choice to it ("yes on all your recommendation for the next 8 hours", 2026-11-28, 23:22).

## Decision

| Question | Founder's choice | The session had recommended |
|---|---|---|
| Which of nine pieces the study of the screens proposed are specified and built | All nine, in the order of their rank | The first four |
| Whether each is merged as it passes the session's own checks, without asking again | Yes | (asked, not recommended) |

The study: five researchers and a writer read fifteen pictures of the hosted demo against public guidance on usability, on people who review an AI's proposals, on how a community association's accounts are presented, and on what managers, boards, lenders and auditors need. The report and its notes are kept outside the repository, on the founder's laptop. It names no vendor of such software, and none was looked at (clean-room rule).

The nine, as they were put to the founder:

1. One shared set of words: a plain phrase for every command, one name and one colour for each state, days and months in words, counts with their noun.
2. What waits comes first and opens in one press: Today in the order of the work, the item itself as the link, an address for each invoice email, forms behind a button.
3. Rows that name the thing: the amount, the vendor, the reason and the age in each row; the waiting draft on Board packets; the object in the Audit log; counts beside the side links.
4. A next step where an agent stops: in the Invoice inbox a person records the bill by hand or sets the email aside; likely duplicates stand as a pair.
5. The money pages in the accountant's layout: the reconciliation as a sum, what explains a difference first, the statements as tabs, the funds side by side.
6. Due dates: a return-by day and a lender's contact on a questionnaire, terms and a due day on a bill.
7. The board's monthly list: a check register, a general ledger that prints, a list of what a packet holds, export.
8. Vendor records: a tax form on file, the year's payments against the reporting threshold, insurance and licences with their expiry.
9. A record of who checked and what was sent: a preparer and a reviewer, delivery, an export of the log, each agent's own record.

Left to the founder's session, and chosen by it:

- **Two at a time where the files do not meet**, each cut from `main` as it then stands: 1 beside 5, then 2 beside 8, then 3 beside 7, then 4, then 6, then 9. So that 1 and 5 can be built side by side, the days and the money of the Bank and Statements pages are 5's, and 1 does not touch those two pages.
- **The specs:** `docs/specs/u3-one-set-of-words.md` (1), `docs/specs/u6-money-pages.md` (5), `docs/specs/v2-vendor-records.md` (8), and the others as they are written.
- **Words (1).** A bill reads "To approve", "To pay" or "Paid", and the bills that are not paid are "Unpaid" on Bills and on Vendors. What an agent proposed and a person decides reads "To decide" on every page; "Needs a person" is kept for what an agent could not finish. Refused and failed are red, on the two colours the look already has; rejected is grey, since a person who rejects a proposal has decided and nothing went wrong. The Audit log leads with the phrase and keeps the stored name on a second, quiet line. Staff stay shown by their email address: the product holds no name for them, and a name is a piece of its own.
- **Money pages (5).** One line, "Amounts in US dollars", and no sign in a cell. The day is written in full on the date line of a statement and of a reconciliation and nowhere else. The statement's own proof stands on the Bank page: the opening balance, plus the money in, less the money out, is the closing balance. Under the balance sheet one line says that the total column adds the funds and sets nothing off between them. Board packets of version 1 are not touched (packet rule 2).
- **Vendor records (8).** The made-up records are written to a file beside the world, which itself does not change. No taxpayer number is generated, stored or shown, not even in part. The reporting threshold is held for each association, since each is a payer of its own, and the company's total is a plain sum; the figure for a year is a setting with the name of the tax instructions it was read in. A vendor's standing warns on a bill and blocks no payment: no command of the ledger changes.
- **No piece of the nine calls a model.**

## Why

- The screens hold the right facts and make a person translate them: the main queue's first rows are command names, one state has four names on six pages, and a machine's date stands on thirteen of the fifteen pictures.
- What needs a person is under what does not: on Today the second association with work is below forty-eight that have none.
- One page is a dead end: in the Invoice inbox "Needs a person" gives that person nothing to press, and no screen records a bill by hand. The session checked this in the code before the report was given.
- The firmest sources (statutes, the lenders' published form, the tax instructions) stand behind the pieces that add something new; the pieces that change words and order rest on long-established guidance, applied by one reviewer to still pictures.

## Tradeoffs accepted

- Nine pieces are about five days of building, and each changes tests the pieces before it wrote.
- Nobody was watched using the screens: the ranks of the first four pieces are one reviewer's.
- For a time the words and the days differ between the pages a piece has reached and those it has not.
- The threshold and the classifications of a tax form are settings a person must hold against the tax authority's own text before a release; the product states facts and gives no advice.

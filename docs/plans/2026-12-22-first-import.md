# A first import: documents, homes and vendors from files a company can export

Status: approved by the founder on 2026-12-22, all six questions as recommended, to be built with made-up files alone. Order: the ARC agent's fixes, the track record, this, then the past-due letters. Taking in real data is not approved.

## In one page

homeagent is meant to work alongside the software a management company already has. Today nothing connects: documents are pasted as text, and there is no screen to add homes, owners or vendors.

**What I propose:** a person takes a file out of the software they use today and gives it to homeagent. The page shows what it read, what is wrong and what it would add. Nothing is written before the person confirms. No password of the other system, no permission from its maker, and nothing written back to it.

**Documents first.** The ARC agent, the one to show first, needs only an association and its documents. So the shortest way to a first real use is a PDF, and not a list of homes.

| Build | What a person can do after it | New risk |
|---|---|---|
| **1. A PDF that holds text** | Add a declaration, bylaws or rules without pasting | The server opens a file from outside |
| **2. Homes and owners, from a CSV file** | Have every home and its owners, so that questions, emails and the portal work | Personal data of owners |
| **3. Vendors, from a CSV file** | Have the vendor list, for bills, W-9s and insurance | Little |

**It is built and tested on made-up files only.** Taking in a real company's file is a separate yes, and needs the things under "Before any real data".

## What companies can export today

Read on the makers' and one company's own pages on 2026-12-22. I have not seen a real export.

| Software | What the pages say |
|---|---|
| **Vantaca** | The homeowner list goes to Excel, and to CSV by saving it again. All documents of an association can be exported together |
| **CINC** | The homeowner list and custom reports go to Excel, with prior owners in them unless they are filtered out. An API exists; its full description is behind the customer's sign-in |
| **PayHOA** | An owner directory as CSV, one row for each owner of each home, so co-owners and owners of several homes repeat. A vendor directory, with no trade among its columns |
| **AppFolio, Buildium** | I found no page of theirs that lists the columns |

So column names differ, and a file for one home can have one row or several. The import cannot rest on one maker's format: **the person says which column is what**, with a first guess by the column's name.

## Build 1: a PDF that holds text

1. The person chooses the association, the kind of document and a PDF.
2. The server takes the text out, and the page shows it beside its page numbers, split into numbered sections by the code that splits pasted text today.
3. The person fixes the split, says of each doubtful heading what it is, and saves. It is recorded by the command there is, `record_document`.

- **A scan is refused in plain words**, since it holds no text. Reading scans is a later decision. Many old declarations are scans, so this leaves a real gap.
- **What the trial taught:** a title left inside a section made the ARC agent lose right answers. So a line that looks like a title is shown for the person to decide.
- **The file is not kept**, only its text. The page says so, and that the PDF stays the record.
- **A PDF is untrusted.** It is read in a process of its own with limits on time, memory, size and pages, and with no network. A new library is needed, and an independent security review before it goes live.
- Limits today: 200 sections, 20,000 characters in one, 500,000 bytes in all. A longer document is refused and named.

## Build 2: homes and owners

1. The person chooses the association and a CSV file. The browser reads it, so no file reaches the server. An Excel file is first saved as CSV.
2. They say which column is the home, its address, the owner's name, email and phone, and whether a home has one row or one for each owner.
3. The page shows three lists: **ready**, **needs you**, and **already here**. "Needs you" holds a home with no address, one home with two addresses, more than four owners, an email that is none, and a row that looks like a prior owner.
4. They confirm. Each row goes through the commands there are: `create_unit`, `create_person`, `set_ownership`. If it stops half-way, the same file goes on from there and adds nothing twice.

- **Two people of one name are never made one by the name alone.** Name and email together have to match, and the person confirms it.
- **The first day of an ownership.** Lists often lack it. An owner in the portal sees charges from their own first day, so a guess would show too much or too little. The person gives a column, or one day for all rows, and the page says what that means.
- **What would be lost:** homeagent has no place for a mailing address, a second email or an account number. The page lists every column it does not take in. I would add the account number first, since it is what ties a home to the other system, and it needs a change of the database.
- **A second import of the same association adds only what is new.** What differs is listed and not changed. A person decides.

## Build 3: vendors

As build 2, by `create_vendor`. **Each vendor needs a trade**, one of twelve, and there is none for an insurer, a lawyer or a utility. The person chooses for each, or we add "other", which changes a shared command.

## Left out

Balances and the books, bank accounts, open violations, tenants, writing anything back, a link that updates by itself, and scans. Opening balances are the hardest of these: a wrong one makes every later figure wrong.

**An API link comes later, if at all.** It would keep the two in step, but it needs a customer who asks for it and the maker's terms.

## Before any real data

None of this is built, and each needs the founder:

1. A written agreement with the company whose data it is.
2. A copy of homeagent for that company alone. The public demo refuses every file, before reading it.
3. A way to delete a company's data on request. Today nothing recorded is ever deleted.
4. Knowing what goes to the model's maker, under which terms. For the ARC agent that is the documents and the request.
5. An outside security check.

## Questions for the founder (all answered yes on 2026-12-22)

1. Documents first, then homes, then vendors? I recommend yes.
2. A PDF library and a process of its own to read files from outside, with a security review? I recommend yes; without it, build 1 cannot be done.
3. Refuse scans for now? I recommend yes, and to say so on the page.
4. A place for the account number, with a change of the database that only adds? I recommend yes.
5. "Other" as a trade, in the shared command? I recommend yes.
6. When? I recommend after the ARC agent's fixes and before the past-due letters: both readers named the missing PDFs and the missing connection among what costs most.

**What would help most and costs nothing:** the header row alone of one real export, with no owner's data under it.

It calls no model, so it costs nothing of the 60 dollars. Before building, each build gets a spec of its own.

## Where this was read

- Vantaca: [offboarding an association](https://support.vantaca.com/hc/en-us/articles/360039925812-Offboarding-an-Association), [mailing addresses](https://support.vantaca.com/hc/en-us/articles/360030015392-Generate-homeowner-mailing-addresses)
- CINC: [a management company's guide](https://www.barkanco.com/wp-content/uploads/2026/08/CINC-Quick-Reference-Guide.pdf), [the API's pages](https://cincapidocumentation.netlify.app)
- PayHOA: [the directories](https://intercom.help/payhoa/en/articles/18450895)

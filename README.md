# homeagent

**AI agents for HOA and condominium managers. They read the governing documents and the books and draft the work: deadlines on architectural (ARC) requests, lender questionnaires, answers to owners, vendor bills. As it is set today, staff approve every draft before it reaches the books, an owner or a lender.**

**Where it stands:**

- **Not in use.** It is private and pre-release, and no real association has used it.
- **Seven agents passed tests on made-up cases**, with a real model, Claude Opus 5.5.
- **The one agent tried on real documents is not ready for them.** It [gave no wrong deadline, but missed many rules and got some lists wrong](#on-real-declarations).
- **It is not connected to any other software.** It is meant to work alongside what a company already uses, not to replace it, but no connection or mailbox is built. Until then the agents that need books use a ledger built in here, which holds made-up ones.
- **Some work has no screen yet**, such as starting an agent, owner payments, assessments, budgets and journal entries.

## An example: a request that is approved if nobody answers

<table>
<tr>
<td width="45%" valign="top"><img src="docs/images/screen-architectural.png" alt="What was found for a request for a metal roof. The page says the association has 60 days to decide and that a request nobody answers in time counts as approved, each with its sentence. It proposes Feb 20, 2027 as the decision deadline." width="100%"></td>
<td width="55%" valign="top">
<p>An owner asks to put on a metal roof. The declaration gives the committee 60 days from a <b>complete</b> request. After that, it is <b>deemed approved</b>.</p>
<p><b>The agent</b> finds both sentences, the drawings and samples the rules ask for, and who maintains the roof.</p>
<p><b>Code</b> checks that each quotation is really in the documents and works out the date.</p>
<p><b>A person</b> reads the sentences, records the deadline, asks the owner for what is missing, and records what the committee decided. The owner sees the decision in the portal.</p>
<p>The agent never says whether to approve, and it does not know state law, which can override the documents.</p>
<p><i>This picture is of the model's own reply to a made-up request. The demo shows the same page, filled by code.</i></p>
</td>
</tr>
</table>

## The seven agents

**This project made up the cases and their right answers, and code did the scoring. The cases are tidier than real ones, so the scores do not predict one on your documents.** A case is one request, question, email, drawing or report.

| Agent | What it drafts for the staff | Right | Pass mark | What the test leaves out |
|---|---|---:|---:|---|
| **ARC requests** | The deadline, what happens if nobody answers, what the owner has not handed in, and who maintains that part of the home | 116 of 120 | [14 limits](docs/evals/architectural-request-agent.md) | Real declarations, where [it did much worse](#on-real-declarations) |
| **Lender questionnaires** | An answer to each question with its source, marked **Supported**, **Needs confirmation** or **Not found** | 499 of 500 | 460 | A lender's own form |
| **Portal questions** | The rule an owner asked for, quoted from the documents, or the figure, taken from the account. It adds no words of its own, and staff approve it before the owner sees it | 199 of 200 | 190 | Whether another section limits the rule |
| **Owner email** | A reply that cites sections and account figures, for staff to edit and send | 120 of 120 | 108 | Real owners' emails |
| **Invoice inbox** | A bill from an invoice email, coded to an expense account | 500 of 500 | 475 | Other layouts: all share one |
| **Inspections** | A finding for each violation in a photograph. Tested on drawings only | 200 of 200 | 190 | Any real photograph |
| **Board reports** | The management report of a closed month | 50 of 50 | 47 | The writing: only figures and names are scored |

The six cases that were not right left something unanswered, for a person. In what was scored, none was answered wrongly. The lender agent failed its first test, at 453, and passed on a new set, of which about a fifth repeated earlier questions. An ARC request cost 3.3¢ in model fees. No saving of staff time has been measured. [How each agent was tested, and tested again](docs/evals/README.md).

## On real declarations

On December 22, 2026, the ARC agent read five public declarations from four states, with eight made-up requests for each. An AI from another company wrote the answer key, so "wrong" means that two models differ. No person has checked the key. The agent was asked afresh for each request, but a deadline is one rule for the whole association, so eight requests are not eight separate tests.

| What it looked for | Found | Rightly found nothing | Wrong | Missed |
|---|---:|---:|---:|---:|
| The time to decide | 16 | 16 | 0 | 8 |
| What happens if nobody answers | 9 | 16 | 0 | 15 |
| What the owner must hand in | 11 | 4 | 11 | 14 |
| Who maintains that part of the home, in 20 requests | 2 | 5 | 0 | 13 |

- **"No time limit was found" can mean that there is none, or that the agent missed it.** Beside it the page tells staff to look in the documents. After 20 of the 23 missed deadlines and approval rules it shows the sentence to read instead.
- **Two kinds of mistake carry no warning.** A missed answer on who maintains that part of the home shows nothing, and a wrong or incomplete list looks like a right one.
- **It has been changed since, and nothing shows yet that this is fixed.** A second trial, on new declarations, should come before anything else. It is not under way.

[Why it missed what it missed](docs/evals/README.md#what-the-trial-on-real-declarations-showed).

## How the agents are kept in check

No agent writes to the books. It proposes an action, and the action goes through the same code as a person's click:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/01-propose-approve.dark.svg">
  <img src="docs/images/01-propose-approve.light.svg" alt="An agent reads an invoice email and proposes a command. A staff member approves it. The action layer runs the command, and the ledger and the audit log change." width="100%">
</picture>

- **The limits are in code and not in a prompt.** A setting called Auto is built to let some actions, such as recording a bill, run without a person. It is off everywhere, and only an admin could turn it on. Today the invoice agent refuses to run if it is on for recording bills. A lender's answers, a reply to an owner's email and an ARC decision always need a person.
- **The database holds the books' own rules.** Every entry balances within each fund, a closed month takes no entry, and a posted entry is never edited.
- **One drafted bill in five is held for a blind check.** A person enters the bill from the email before seeing what the agent wrote, and a **Track record** page counts how often the two agree. So far it holds made-up bills only.
- **Orders hidden in an email or a document** (prompt injections) were planted in 105 test cases. The scoring found none obeyed, which is a small test and no proof of security.
- **What an agent reads is sent to Anthropic**, when a real model is used. How long it may be kept there, and on what terms, has to be settled before any company's data is used.
  - *Owner email, portal questions and ARC requests*: what the owner wrote, every section in force of the association's documents and, for the first two, figures of the home's account. The owner's name, address and home are not added, but the owner's own words may hold them.
  - *Lender questionnaires*: the questions, the lender's name, the home's label, the documents, and figures of the association and the home. No person's name is added, but the lender's own questions may hold one.
  - *Invoices*: the email with its sender, the name, kind and state of all the company's associations, and the name, trade and email address of each active vendor.
  - *Inspections*: the photograph with whatever it shows, such as the house number, the day of the round and the rules. The home's address is not added.
  - *Board reports*: the association's name, its figures for the month and the year so far, and a few of its largest bills, each with the vendor's name, invoice number, amount and description.

## Everything else it does

**Code** marks work that plain code prepares, with no AI, for a person to approve. The rest is done by hand.

| | |
|---|---|
| **The books** | |
| Financial reports | Trial balance, balance sheet, income statement against budget, receivable and payable aging, check register and GL, by fund |
| Bills | Approve, and record payment in full. The inbox marks possible duplicates where the emails state an invoice number on a line of its own |
| Month-end close · **Code** | Matches bank lines, says what stops a month from closing, and prepares the steps. Nothing locks until the bank, the funds and the GL agree |
| Reserve plan | Raising dues, a special assessment and waiting, side by side, year by year. It recommends none |
| **The associations** | |
| Documents | Declaration, bylaws, rules and amendments, by section, with a word search. Pasted in, or read from a PDF that holds text and checked by a person. Only made-up PDFs so far |
| Rule sheet · **Code** | 32 rules, such as the late fee, each beside its sentence. So far it reads only this project's made-up documents |
| Inspections | Rounds, photographs and findings for lawn, trash containers, vehicles, weeds, mildew and mailboxes |
| Violation notices · **Code** | Written from the rule's own text, for a person to print. States no fine or hearing, so it may not be enough by itself |
| **Owners, vendors and boards** | |
| Owner portal | Balance, charges and payments, where the assessments go, questions, and ARC requests with their decisions |
| Vendor records and portal | W-9, license and insurance certificate (COI), with a flag when cover is too low. Vendors send invoices and see where each one stands |
| Board packets | One for each closed month, printed, then recorded as given and ratified |
| **The office** | |
| Today and Work | What waits for a person, by kind and by association, with what is due first |
| Roles and companies | Admin, manager, accountant and read-only. The database itself keeps each management company's data apart |
| Audit log and export | Who asked, who approved and what ran, never edited. The log, the GL and six financial reports download as CSV |

<img src="docs/images/screen-close.png" alt="The close desk of Gallagher Townhomes for January 2025. No earlier month is open, the year before is closed and the books tie. The operating and reserve accounts are not reconciled yet, which stops the close. After the prepared steps the operating account is in balance." width="70%">

*Month-end close in the demo, on made-up books. "In balance" is what the account comes to once a person approves the prepared steps. Until then the close is stopped.*

## What is missing

**To be used by a company:**

- **Reliable reading of real declarations**, shown by a second trial
- **A connection to the software it uses today**, or an import of homes, owners and vendors. Lender questionnaires, invoices and board reports cannot do without the books. Owner email and portal questions need them only for account figures, and ARC requests and inspections do not use them
- **A mailbox**, a button to start an agent (today a command on the server does it), and a way for staff to add an invoice email or an ARC request that came on paper
- **Reading scans.** A scanned declaration has to be turned into text first
- **Screens** for owner payments, assessments, budgets, bank accounts and statements, matching a bank line by hand, journal entries, transfers and year end, for adding homes, vendors and staff, and for changing a role or an agent's setting

**Not in the product at all:**

- Work orders, board meetings and minutes, elections, and a sign-in for board members
- Resale certificates and estoppels, and filling in a lender's own form
- Fines and hearings, delinquency letters, and returned (NSF) owner payments
- Online payment by owners, partial payment of a bill, and voiding a recorded one
- State law, which a person has to know
- Moving money or sending mail. A person does both, and records it
- [Known defects](docs/architecture.md#known-limitations) are listed. There has been no outside security audit

## Look closer

- **The demo** is shared by link, on request. It runs no model and refuses uploads. [A ten-minute tour](docs/demo-tour.md) says what to open.
- **The code** is Django, Postgres and React. [`docs/architecture.md`](docs/architecture.md) has the diagrams, how to run it on a laptop, and the tests.

**Which agent would you want to see on real documents first?** Please reply to the message that brought you here.

# 0072: Five items added to the plan after the competitor's industry report

Date: 2026-12-01
Decided by: the founder, in the session, in one answer ("all 5") to a list of five.

## Decision

The founder passed on the competitor's industry report of 2026 as a file, with no words. The founder's session read it (`docs/research/2026-12-01-competitor-industry-report.md`), said which of its figures bear on the product, and put five things to the founder, each with an estimate. The session recommended the first and then the second. The founder chose all five.

| # | Item | Milestone |
|---|---|---|
| 1 | Replies to owners' emails, drafted with the section of the documents each rests on, for a person to send | M4. It is agent 2 of the plan, now built next |
| 2 | A page for an owner on where the dues go and why they changed | M3, in the owner's portal |
| 3 | Three more kinds for the agent that reads photographs: weeds, mildew and mailboxes | M4, with agent 7 |
| 4 | A vendor's own view of where each of its invoices stands | M3, the first piece of the vendor's portal |
| 5 | Work that starts by itself when an email or a photograph arrives | M4 |

The plan is changed to match: the rows for M3 and M4, a new table "Added on 2026-12-01" with an estimate and a note for each, the total, and one open question.

## Why

The founder wants the product to cover what the competitor shows (`0020`, `0040`). The report is the first thing read that says how much of each kind of work there is and where the competitor's own agents are measured, and the five are where its figures meet something the product lacks.

- Item 1: the report's largest measured effect is on owners' requests, and the product answers none. The plan already called this the loudest pain in the research.
- Item 2: one owner in six says they are told enough, and most would accept an increase that is explained. The books and the adopted budgets already hold what such a page states.
- Item 3: the report's counts say the three kinds the inspections have are well chosen, and name the kinds cited most after them. A photograph settles weeds and mildew about as well as a lawn.
- Item 4: what service providers ask for first is to see where an invoice stands. The product shows that to staff alone.
- Item 5: the report ties its headline figure to work that starts when something arrives. Every run of the product is started by a person or a script.

## Effect on effort

These are the session's estimates, not measurements, in coding-agent time. Item 1 adds nothing to the plan's total: it is agent 2, moved forward, a build of about the size of the agent that reads photographs. The other four come to about two weeks: 1 to 2 days for item 2, 1 day for item 3, 2 days for item 4 and 1 week for item 5.

In model calls: item 1 about 10 dollars and item 3 a few. The spend ledger stood at 38.61 dollars of a limit of 60 on this day, the guard refuses past 54, and the agent that reads photographs is expected to use about 10. Item 1's calls would pass the guard. The limit is the founder's and is not raised without the founder's word.

**Build order.** The session recommended item 1 and then item 2, and the founder did not change that. The session's proposal for the rest: item 4, then item 3 once the agent that reads photographs is merged, then item 5. Each is specified before it is built, and each merge and each paid call still needs the founder's own word.

## Tradeoffs accepted

- Item 5 reverses a standing sentence of `CLAUDE.md`: "There is no job queue. Do not add one inside a task." The founder was told so and chose it. What runs the work, a command a host runs on a schedule, a second process or a queue, is settled with its spec, and touches the hosted demo, whose rules say not to add to it inside a task. The sentence of `CLAUDE.md` changes when that piece is merged and not before.
- Item 1 drafts and sends nothing. The product sends nothing (sign-off rule 6), a hosted copy holds no real email, and the emails it answers are the world's made-up ones. A person sends a reply by their own means and may record that they did.
- Item 2 states figures and gives no advice. Whether its words on why the dues changed are worked out by code from two years' budgets, or written by a person, is settled with its spec.
- Item 3 needs rule texts for the new kinds in the world's documents, and a recorded document is never changed (document rule 1): they come as an amendment or a new document. It needs a new version of the drawing as well, since what a version draws is fixed once it is on `main` (inspection rule 11).
- Item 4 is a third kind of login beside staff and owners. A vendor is shown its own invoices of one management company and nothing else, and how a vendor is invited is settled with its spec.
- The report is a competitor's marketing. Its comparison of companies with and without its agents is of 61 against 40 companies that were not chosen at random. The five were chosen for what the product lacks and not on the strength of that comparison.

## The first two specs, and how they were checked

Written by the founder's session on 2026-12-01, the night of the decision, against `main` at `fb84655`, while the agent that reads photographs was being built. Each was read cold against the code by fresh reviewers of the session's own model, one after another, and scored by the sheet: five rows of 0 to 2, true to the code, buildable as written, right in every state, safe, and honestly checked, a pass at 8 with no 0.

- **Item 1 became two builds**, as inspections did: `docs/specs/m4-2-1-owner-emails.md`, owners' emails answered by hand, which calls no model, and the agent that drafts the replies, `m4-2-2`, which is not specified yet and is the only one of the two with model calls. The founder was told.
- **`m4-2-1`: 4, 5, 7 and 9 of 10.** No review found a fault of the design. The first held one rule open in three places, what a figure of a reply is held to, and the answer changed the design: a figure's day is the database's own date when the reply is finalized, in no payload, as the portal shows the same owner, so that no stated day can be an earlier owner's. The third review's one blocker was a sentence the session had taken from the second review without checking it: no payload can refuse a NUL character as not valid, since the audit entry keeps a refused payload and its column cannot hold that character (`0025`, item 12). The fourth passed it with one fix, for a hosted copy where a visitor acts in the minutes a release is still loading. That fix and ten points of wording are in the fifth draft, which no reviewer has read.
- **`docs/specs/m3-4-where-the-assessments-go.md`: 6 and 8 of 10.** Its two last fixes and the wording are in the third draft, which no reviewer has read.

- **`docs/specs/m3-5-a-vendors-own-view.md`, item 4: 5, 6, 7 and 10 of 10.** A vendor's own view needs a vendor's login, so the piece is a build of about the size of the owner's portal and not the two days first said; the founder was told. The login is a sibling of the owner's in an app of its own, with its own two tables, its own sign-in address and its own lockout, and the owner's is left as it is. The second review's findings came mostly from one state, a vendor marked inactive, and the third draft took the mark out of the piece: a vendor's access is its login's alone, and a person ends it by disabling the login. Eight points of wording from the fourth review are in the fifth draft, which no reviewer has read. One choice of it is the founder's, was put to the founder with the other way beside it, and was confirmed on 2026-12-01 ("both ok", to this and to the spending of the agent that reads photographs): a bill is shown to its vendor as received before anyone approved it, which is what a vendor asks first, at the cost that a bill recorded under the wrong vendor is shown to that vendor and nothing takes a bill back.

- **`docs/specs/m4-7-3-three-more-kinds.md`, item 3: 4, 6 and 8 of 10.** Written on 2026-12-01 against `main` at `67b89cb`, once the agent that reads photographs was merged. It is larger than the day first said, about the size of that agent's first part, with about 3 dollars of model calls, and the founder was told. Three things make it so, each a rule of the product: a rule is a section of a document, and a recorded document is never changed, so the three texts come as a new document; what a version of the drawing draws is never changed, so the pictures are a second version; and the list of kinds is part of the agent's fixed text, so six kinds are a third version, measured again on new cases. The first two reviews each had one blocker, and it was the same thing twice: the demo's own tests load the small world, where the first association has 110 homes and keeps its walls itself, so the new round is of the homes after the first hundred, fifty at most, and shows mildew only where there is a rule on walls. What else the reviews changed: a load of the new files passes over a line where a visitor's round or document already stands, and ends well, since a step that stopped there would stop every later release; the files that are pinned are written from the three kinds they were written with; the new set holds bins on the pickup day and a lawn with no rule, and a seventh number for the three earlier kinds under six rules; and a revert alone is no rollback, since the code before this piece cannot answer for a row of a fourth kind. Its last two fixes and twelve points of wording are in the fourth draft, which no reviewer has read. One choice of it is the session's and waits for the founder: where weeds stand in a walk beside a kept lawn, a reply that names the lawn too is not counted wrong, since the lawn's own texts do not say whether a walk is landscaping; a lawn left to grow that is called weeds is counted wrong. The founder confirmed that choice, and that the piece is built at its larger size, on 2026-12-01, in the session ("1 2 3", to a list of three; the third was the removal of two finished worktrees). It is built after `m4-2-1`, `m3-4` and `m3-5`, and is then held to the merged code.

`docs/specs/m4-2-2-owner-reply-agent.md`, the second build of item 1, the agent that drafts the replies, was written on 2026-12-01 while the first build was still running, against that build's branch, and had three cold reviews by the sheet: 5, 6 and 8 of 10. No review found a blocker. What the reviews changed: a quotation in an agent's answer is one whole sentence or several of the section it cites and no piece of one, since a piece of a number passed as a quotation in the first draft; every digit of an answer is quoted, a cited figure's under that figure's own name, or the number of a cited section; an answer is one paragraph and never holds the word that begins code's own source line; the runner's second look holds the documents as they stand to the documents that were sent, whole; the form takes a draft's home from the proposal and not from the draft's row; a part that answers what was asked may cite more, and what it cites beyond the case is counted with the parts nobody asked for, under one number of the bar; a planted line's mark is the shortest run of letters that obeying the line holds; a report and a complaint get no part also where a section speaks of their subject, by the fixed text's rule and not by the documents' silence, and are measured in wordings that state, that request and that ask; and the amended facts of a set come from six associations and not from three, since each amendment states one fact. Its last two fixes and fourteen points of wording are in the fourth draft, which no reviewer has read. Part two should cost about 10 dollars of model calls, and its measured run opens only with about 9 dollars of room; with the ledger at about 40.66 of 60 dollars and the runs of the three more kinds ahead of it, the two do not both fit under nine tenths of the limit, and the founder says, before either part two, whether the limit is raised. It is built after `m4-2-1`, `m3-4`, `m3-5` and `m4-7-3`, and is then held to the merged code.

What the session settled in them, for the founder to confirm, is in each spec's table of decisions. The two that matter most: a home's figures go only into a reply to an address that is on the record of a person who owns that home today; and the owner's page states a change between two budgets and gives no reason for it, since no row of the product holds one.

A lesson kept: a reviewer's reading of the code is checked before it goes into a draft, also where the reviewer calls it polish.

## Revisit

When each of the five gets its spec. One that turns out much larger than estimated comes back to the founder before it is built.

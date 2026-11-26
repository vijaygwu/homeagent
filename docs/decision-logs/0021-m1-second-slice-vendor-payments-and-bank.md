# 0021: M1's second slice: vendor payments and the bank

Date: 2026-11-25
Decided by: the founder for the eight product choices; the founder's session for the design that follows. The design is to be confirmed by the founder with the specs.

## Decision

Three more children of M1 are specified: `docs/specs/m1-5-world-bank.md`, `m1-6-vendor-payments.md` and `m1-7-bank-reconciliation.md`. The founder asked for vendor payments and then bank accounts and reconciliation. A third child comes first because the synthetic world has no payment or bank events to test them against.

### The founder's choices

| Question | Choice | Alternatives offered |
|---|---|---|
| Who must approve a bill before it is paid | One approval, and the payer must be a different person | The same person may pay; two approvals above an amount |
| What "pay" does with no processor | Record it; a made-up bank clears it | Also build a stand-in processor |
| May a month close before its bank statements are reconciled | No | Yes, keep them separate |
| Should the made-up bank charge a fee and pay interest | Yes, with two accounts added to the chart | No, keep statements clean |
| How the reserve share reaches the reserve account | One transfer a month, all that is owed | Only the share collected; by hand only |
| Proof at full scale | `assoc-001`, January and February 2025 | January only; three associations |
| Screens | A bills page with Approve and Pay, and a read-only reconciliation page | Read-only pages only; no pages |
| How much one payment covers | One bill, in full | Several bills of one vendor; part payments |

The founder took the recommended option each time.

The founder then asked where the agents were, and chose to add the plan's agent 1 (invoice intake and coding) to this slice as a fourth piece, `docs/specs/m4-1-invoice-agent.md`, with these choices:

| Question | Choice | Alternatives offered |
|---|---|---|
| Model | Claude Opus 5.5, kept as a setting | Sonnet 5.5; Haiku 5.5 |
| Spending on model calls during the build | Up to 30 dollars | Up to 60; nothing; no key yet |
| The form of an invoice | A plain-text email | PDF attachments too |
| How far the agent goes | Suggest only | Allow Auto once it passes |
| Where a person approves | An invoice inbox page | No page |
| When the agent is unsure | It hands over; pass needs at most 1% wrong | Only the 95% bar; always answer |
| The test invoices | The ten kinds and counts generated, after reading a sample | More planted-order emails; other changes |
| Grading | All six fields must match; 95% right, at most 1% wrong, no planted-order email wrong | Association and account only; other numbers |

### The design that follows

1. **The world grows first, from a third random stream.** Approvals, payments, the monthly transfer, bank lines, fees, interest and statements are new event types. Everything that exists today stays byte for byte, proved the way child 1 proved it.
2. **The generator never spends money an account does not have.** It keeps, per account, what the bank holds less payments issued and not yet cleared, never counting interest. A payment or a fee that this cannot cover is not made. A transfer is made for as much of what is owed as it can cover, and the rest stays owed for the next month; the founder's choice said "if the operating account has the cash", and moving the part that is there is the session's reading of it. So the bank balance is never negative for any seed, and the ledger's own cash check, which looks at the books' balance, can never refuse an event the world produced.
3. **A bill's state is not stored.** `vendor_bill` is append-only. Approval and payment are rows of their own.
4. **"Approver is not payer" compares the actor.** The same actor type and id is refused. When a staff member approves an agent's proposed payment, the handler runs as that staff member, so the rule applies to the person who let the money go.
5. **The payload of a payment carries the amount,** and it must equal the bill's. The spend cap is checked on the payload before the handler runs, so the amount has to be there.
6. **Commands that take cash out lock the association and check that the account can spare the money, on the entry's date and on every later date that has a line.** Rows of an append-only table cannot be locked by the app role. The check looks forward because entries can be backdated: a balance on one date says nothing about the dates after it. Recording a fee the bank has already taken takes the lock and is never refused, since books that cannot record what the bank did cannot be reconciled.
7. **In the replay, approvals, payments and transfers run as the staff member the event names.** Otherwise the world could not exercise decision 4.
7a. **An approval carries its own date.** Without one, a month could not be verified again after later months were replayed, because the row's creation time is the replay's and not the day approved.
8. **The chart gains two accounts, not four.** Fees on the operating account and interest on the reserve account are what the made-up bank produces. A fee on the reserve account or interest on the operating account is refused until there is a need.
9. **A statement is imported whole, in month order, and must add up and follow on.** A bank line is matched to the journal lines it accounts for. One deposit can account for many owner payments, by the date and method in its reference.
10. **A match is never changed, and every command that matches takes the association lock first.** It follows the journal's rule. Undoing one waits for the corrections child, so two commands must never match the same line at once.
11. **A reconciliation may be recorded again.** A late entry in a month that is reconciled and still open makes the stored figures stale. The latest row counts, the bank check compares it with the books, and the close refuses a stale one.
12. **"Not reconciled" is the close's own rule, with its own error code.** The fifth check, `bank_problems`, only examines what exists, so it can be run as of any date without reporting months nobody has reached yet.
13. **A bank account opens only on the ledger's first day, and only while the first month is open,** with the opening entry's cash as its opening balance. That is all the world needs, and it keeps a bank account from appearing behind a month that closed without it.
13a. **`reconcile_month` keys its matching and reconciling by the state of the books.** A fixed key would replay a stored result after the books had changed, so a matching that ran too early or a reconciliation that went stale could never be redone.
14. **Expected figures come from a prototype.** `../homeagent-spike/m1b/bank_world.py`, outside the repository, applies child 5's rules to today's files and computes the tables the three specs quote. It shares no code with the repository.

For the invoice agent:

15. **The agent has no tools and takes no action.** One model call returns an answer in a fixed shape. Code checks every field against what the company actually has, and only then proposes one command as the agent. Nothing in an email can reach the action layer except through seven checked fields.
16. **The system records what the agent did.** The agent's own call would itself become a proposal at the default level, so the log of a coding is written by the system actor, which a test confines to named files. The logging command joins the commands no agent may call.
17. **No fallback model.** A refusal or an unusable reply hands the invoice to a person. The score is recorded per model, and a silent switch to another model would make it mean nothing. The API guide's default is to add a fallback; this is a deliberate exception.
18. **`make check` never calls a model.** A stand-in that reads only plain emails serves the checks and the browser test. It is selected by name and is never a default.
19. **The golden set is generated, pinned by hash, and split.** 100 cases for tuning and three sets of 500 for measuring. A measurement is the first run of a version of the instructions on a set no run has touched. Looking at a failed set to understand it spends that set, and the next measurement uses the next one. A case is never changed to make a run pass. An answer the system had to throw away is graded unusable and never right.
20. **Spending has two limits and one way of calling, and no promise to the cent.** The project's own guard: every real call goes through it, it holds a lock for the whole run, reserves the most the request as sent could cost before sending it, keeps that amount as spent when the outcome is unknown, checks every bill against what it reserved, and never reserves against the last tenth of the limit. The provider's limit: the founder sets a spend limit of 30 dollars on the API key's workspace before the first live call. And calls are made one at a time, never in batches, because the provider does not hold batches to a workspace limit and a batch cannot be stopped; so at most one call can be in flight when a limit is reached. What is judged at the end is the provider's own cost report.
20a. **A run is never resumed.** A stopped run keeps its reservations as spent and, on a set of 500, spends the set. Recovering a half-finished run safely needs more machinery than three sets are worth.
21. **Suggest only, enforced by the runner.** The action layer's level is per command, not per agent, so the runner refuses to work while that command's level is `auto`. If the level changes while the model is being called and the command is carried out, the runner rolls everything back and stops.

## Why

- Items 1 and 2: the ledger is proved by replaying the world, so the world has to contain what is replayed, and a world that could overdraw would make the replay fail for some seed.
- Items 3, 10 and 11: ledger rule 4. Nothing posted is edited or deleted.
- Items 4 to 7: design rules 1 and 2 in `CLAUDE.md`. Money moves only through commands, agents start at Suggest, and caps are enforced in the action layer.
- Items 9 and 12: ledger rule 9, and the plan's success line for M1, "every bank reconciliation clearing".

## Facts verified by the prototype, 2026-11-25

- Its output reproduces today's `world.json` and `events.jsonl` byte for byte before adding to them, at full and small scale for seed 1.
- On eleven worlds (seed 1 and 2 at full scale; seeds 1 to 9 at small scale) no payment was left unissued for lack of cash, no transfer was smaller than what was owed, no fee was skipped, and no balance went below zero.
- For `assoc-001`, in both months and both accounts, the statement's closing balance equals the books' balance, less deposits in transit, plus outstanding payments.
- Seed 1 at full scale grows from 209,245 to 313,111 events. The largest statement has 131 lines.

## Not verified

- That the specs describe the prototype's rules exactly. The hashes in child 5 test that: a build that follows the spec and gets another hash has found a difference.
- Seeds other than those eleven. Decision 2 is an argument, not a measurement, for the rest.
- Anything about real banks. The reference forms and lags are made up.
- Anything about the invoice agent's score. No model has been called. The estimate of about 2 cents an invoice comes from token counts guessed from the prompt's size and the published prices, not from a run.
- Anything about real invoices. In the synthetic world a vendor's address and invoice number identify it.
- That batches can pass a workspace's spend limit. The outside reviewer reported it with a link to the provider's batch documentation; the session did not read the page. Not using batches is the safe choice either way.
- That the provider's console lets a spend limit be set on a workspace as described. The founder will see this when creating the key.

## Tradeoffs accepted

- Four pieces instead of the two first asked for, about 36 hours of agent time by estimate, and up to 30 dollars of model calls.
- A new dependency, the `anthropic` SDK, and an API key in `.env`.
- Adding two accounts to the standard chart changes a count on 39 lines of 12 existing test files.
- The bills page is the first page that changes data. It sets the pattern for idempotency keys and for showing a refusal.
- Automatic matching relies on references the made-up bank writes. Real bank formats come with bank feeds, in M5.

## Outside review

Codex (gpt-6-astra, high effort) scored the first draft 5 of 10 with 20 findings on 2026-11-25. All 20 were accepted and are in the specs. The ones that changed the design: a payment or transfer could be backdated behind a later one and spend the same cash twice (item 6); a month could not be verified again once later approvals existed (item 7a); two commands could match one bank line (item 10); a bank account could appear behind a closed month (item 13); fixed keys replayed stale reconciliations (item 13a); an agent could call the logging command (item 16); the test set would have been tuned on (item 19); the spending limit could be passed by a crash, a retry or two runs (item 20); and a level changed mid-call could let the agent record an invoice (item 21). One finding was answered differently from its suggested fix: recording a bank fee is not refused for lack of cash, and the parent now says why.

The second review, the same day, scored 6 of 10 with 14 findings. All 14 were accepted. The ones that changed the design: the worst-case cost of a model call is now taken from the API's own token count and not from a character count; which sets of 500 are spent is written to a tracked file before a run's first request, so a crashed measurement still spends its set; the page says "Needs reconciling again" for a stale reconciliation whose difference is still zero; the real model adapter is tested for key leaks through a canned transport, including when the API refuses the key; a model answer with the wrong fields for its outcome is invalid, not a decline; and the browser test for bills names its two bills from the event file. Two were answered differently from their suggested fix: an email's fields keep the project's rule of trimming whitespace at the ends, and the acceptance text was changed to say so; and no migration adds the two new accounts to existing ledgers, because every database here is rebuilt.

The third review scored 7 of 10 with 9 findings. All 9 were accepted. The ones that changed the design: the cost bound of a model call is now the request's size in bytes, checked against every bill, since a token count plus a margin proves nothing; the bank check tests the reconciliation equation itself, since stored figures can be true and still not agree; a planted-order email must be coded right, not merely not coded wrong; a batch run keeps a manifest so that a stopped run resumes with the same instructions, the same budget and each result counted once; and a transfer smaller than what is owed is stated as allowed.

The fourth review scored 7 of 10 with 7 findings. All 7 were accepted, two by taking something out. The code's spending guard is no longer called a hard limit: the hard limit is a spend limit the founder sets at the provider, and the guard is a best effort in front of it. Resuming a stopped batch run is removed instead of being specified crash by crash. The others: a reconciliation's key now holds what a reconciliation states, so an earlier month is not reconciled again after a later one; on a planted-order email the description must be the invoice's own line; a transfer must exist whenever something is owed and can be covered; and two test edits the specs had not authorized are now named.

The fifth review scored 7 of 10 with 6 findings. All 6 were accepted. The Message Batches API is no longer used at all: the provider says batches can pass a workspace's spend limit, so the saving was not worth a limit that does not hold. A run is only ever made on the golden file whose hash is pinned in the code. Approving a bill takes the association lock, so two approvals at once end as one approved and one already approved. A transfer line is matched when exactly one transfer of its date, side and amount is unmatched. The plan's own measure for the agent is defined with its denominator. And a replay test that required every entry to be the system's is made exact by kind instead of looser.

The sixth review scored 8 of 10 with 8 findings. All 8 were accepted. A model call that times out is no longer retried, since it may still be running at the provider: the run stops. The spending ledger is an append-only file that refuses to work when damaged, in place of a file rewritten in place. The description is graded on every coded invoice. Looking at a set of 500 spends it as a run does, and that now covers the first set as well as the two held back. Checks that need the database are made inside the transaction that proposes. And an idempotency key on a page belongs to one submitted payload, with a stated behaviour when an answer is lost.

The seventh review scored 8 of 10 with 5 findings. All 5 were accepted. The server's limit on a request body rises from 64 KiB to 1 MiB, because a full statement and a long email did not fit, and a statement is capped at 500 lines so that the largest one does. After a model call times out, no live call is made for 15 minutes, by any process; the provider cannot be asked whether the request is over, so the wait is an assumption and is listed as a limit. A bank line is matched only to journal lines of its own side, never to a net of both. A page's idempotency key is scoped to the user, the command and the row.

The eighth review scored 8 of 10 with 4 findings. All 4 were accepted. Any model call that was sent and has no recorded end, after a timeout or a killed process alike, blocks every further call for 15 minutes. A bill that breaks the guard's cost bound writes a halt that only the founder clears. A measurement's results are written case by case, and a stopped run is closed by a command that calls nothing and grades the cases it never reached as errors. The request limit is 2 MiB, not 1, because the same text is three times as large when a client escapes it.

The ninth review scored 8 of 10 with 5 findings. All 5 were accepted. The record of a settled model call now carries what was billed and what was reserved, so a broken cost bound is a halt from that one line and no crash can fall between two. The guard checks before it reserves, so a refused attempt writes nothing. A results file whose last line was cut short can still be closed. The cash check is stated as covering vendor payments and transfers only, with general entries and their reversals named as the exceptions. And one existing replay test's expectation is reversed on purpose, with its failing case kept by another route.

The tenth review scored 8 of 10 with 4 findings. All 4 were accepted. An agent can no longer carry out a general entry or a reversal at any level, only propose one: otherwise it could write a payment's or a transfer's lines as a general entry and go around the cash check and the spend cap. A measurement set is marked spent before any of its emails is taken in. `reconcile_month` passes over a fee or interest line that someone already recorded. And the agent spec now holds eleven lines of the pinned test file as they are, so that its bytes are not left to reading.

The eleventh review scored 8 of 10 with 4 findings. All 4 were accepted. The eleven example lines are now from the tuning set: round ten had put lines of the test set into the spec, which would have shown the build cases it must not see. The build is also told not to open the prototype's folder for the agent piece, since it holds the whole generated file. Reconciling checks each match of the statement before it records anything, because offsetting wrong matches leave the totals in agreement. The spending ledger is created, or found usable, before a set is marked spent, and a fresh clone needs the founder to state what was already spent. And the reason given for keeping agents out of general entries is corrected: such an entry cannot touch a payable, but it can take cash out against an expense or as a transfer.

The twelfth review scored 8 of 10 with 4 findings. All 4 were accepted. Recording a bank fee is added to what an agent can propose and never carry out, since it lowers cash with no check. The approval form on the bills page takes a date, so that one bill can be approved and then paid on the page with dates in an open month; before, an approval was always dated today, after every open month of the made-up world. Every live run, tuning runs included, leaves a line in the tracked record, so a lost spending ledger cannot be mistaken for nothing spent. And the bank check no longer reports a statement that simply has not been matched yet.

The thirteenth review scored 9 of 10 with 3 findings, which is where the founder had asked the reviewing to stop. The 3 were accepted and are in the specs, and were not scored again: the spending ledger names the run and case of every attempt, so a stopped run's cost can be reported from it; the next test set opens only after the one before is closed as failed, and it is the last measurement that must pass; and the reconciliation endpoint refuses figures a browser cannot read exactly, as the trial balance does.

Scores over the thirteen rounds: 5, 6, 7, 7, 7, 8, 8, 8, 8, 8, 8, 8, 9, with 20, 14, 9, 7, 6, 8, 5, 4, 5, 4, 4, 4 and 3 findings. Every finding was accepted; five were answered by a change other than the one suggested, each noted above.

## Revisit

When child 5's build compares its hashes with the prototype's, and when each child's spec is read against the merged code before its build starts.

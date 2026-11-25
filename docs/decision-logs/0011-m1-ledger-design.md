# 0011: How the M1 ledger is built

Date: 2026-11-24
Decided by: founder, on the recommendation made during `/spec` for M1

## Decision

The founder chose, on 2026-11-24:

1. One parent spec for M1, with detailed child specs only for the 2026-12-06 goal.
2. Closing a month means billing assessments, applying owner payments including prepayments, recording vendor invoices, a trial balance and a locked month. Vendor payments, bank reconciliation and late fees come later.
3. The synthetic world's money is fixed in the generator before the ledger is built on it.
4. Reserve assessments are billed straight into the reserve fund and counted as revenue when billed.
5. One read-only page shows the trial balance by fund.

The design that follows, recommended during `/spec`:

6. **A new app, `server/ledger/`, with its own commands.** `server/actions/` stays the machinery every command shares. Ledger commands register from their own package.
7. **One signed amount per line.** Positive is a debit, negative a credit. Balance checks are then a sum that must be zero, in the database and in code. Payloads and responses show a side and a positive amount.
8. **An account belongs to one fund, and an entry balances inside each fund.** The database checks it at commit with a deferred constraint trigger. A command checks it earlier so the call ends cleanly.
9. **Owner and vendor balances are journal lines.** A receivable or prepaid line names a unit and a payable line names a vendor, enforced by the database. Balances are sums of those lines, so they cannot drift from the control accounts. Charges, payments, applications and bills are kept as documents, and a second check ties documents to lines.
10. **The owner ledger is per unit.** Ownership is recorded elsewhere and changes over time.
11. **An application takes effect on the later of the charge's due date and the payment's date.** Until then the money is a prepaid liability.
12. **Payments settle the oldest due date first.**
13. **Months are calendar months, several may be open, and they close in order.** A closed month does not reopen in this slice.
14. **Closing stores each account's balances.** Later reports read the stored figures and can prove they still agree with the journal.
15. **The month-close proof is an independent calculation.** A separate module computes expected balances from the event file alone and shares no code with the commands.
16. **The generator's new money draws use a second random stream.** Everything already generated stays byte-identical apart from invoice amounts.

## Why

- 6: `CLAUDE.md` makes `server/actions/` a shared path owned by the founder. Keeping ledger commands out of it lets a ledger agent work without touching it.
- 7 and 8: a prototype showed the deferred trigger refuses a one-cent imbalance and a cross-fund imbalance at commit, runs correctly through the company fence, and costs 0.39 ms per five-line entry (`../homeagent-spike/m1/`).
- 9: the plan's design rule 3 asks for owner and vendor ledgers that tie to the general ledger, "enforced in the database and in tests". Making the balance a sum of lines enforces half of it by construction.
- 11: every published statement read for decision log 0010 carries owners' early payments as a liability. Without this rule a receivable would go below zero whenever an owner pays before the due date, which most units in the test association do: 206 February payments arrive in January 2025, and 198 of 272 units end that month in credit.
- 12: no published source states an order. Oldest first is the common default and is the least surprising to an owner.
- 15: a check that reuses the code it checks proves nothing. The same reason the loader has its own `verify_world`.
- 16: adding draws to the one existing stream would change every name, address and payment in the world, and with them every count the M0 tests and documents record.

## Alternatives rejected

- Separate debit and credit columns: two columns that must never both be set, and two sums to compare.
- Owner balances kept in their own table and reconciled to the journal: the reconciliation is exactly the thing that fails in practice.
- Netting a unit's credit against the receivable instead of a prepaid account: contradicts every statement read, and hides money the association owes back.
- Posting applications on the day the command runs: the ledger would depend on a clock, and a replay would give different books on different days.
- Leaving the world's money as it is: the ledger would be correct, every association would show a deficit, and every expected number would change when the world was fixed later.

## Tradeoffs accepted

- The tie between documents and journal lines is checked by commands, by the close and by tests, not by a database constraint.
- A wrong charge, payment or bill cannot be undone until the corrections child.
- The pinned world hashes are re-recorded once.
- Reserve assessments follow one of the three treatments seen in practice. The majority view among accountants since ASC 606 is a different one, and it arrives as a setting later.

## Revisit

- Reserve treatment: before the first real association is onboarded.
- Document-to-line enforcement in the database: if a check ever finds a difference that the commands allowed.

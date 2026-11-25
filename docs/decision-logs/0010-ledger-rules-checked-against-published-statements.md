# 0010: The ledger rules, checked against published statements

Date: 2026-11-24
Decided by: founder, on the recommendation made during `/spec` for M1

## Decision

The nine ledger rules in `CLAUDE.md` stand. Three are reworded:

- **Rule 2**: each fund balances on its own. An amount one fund owes another and has not yet settled in cash sits in due-to and due-from accounts, and those accounts net to zero across the association. The number of funds is not fixed at two.
- **Rule 3**: for every unit, the amount owed sums to the receivables control account and any credit sums to the prepaid-assessments account. Vendor balances sum to the payables control accounts.
- **Rule 9**: each reconciled bank account's balance equals that account's ledger cash balance after outstanding items.

## What was checked

`CLAUDE.md` requires the rules to be checked against a real association's published statements during `/spec`. A research agent read five public documents and nine guidance articles. The founder's session then downloaded three of the documents and confirmed 15 cited figures and labels in their text. The other two documents and the articles were not re-checked.

| Source | Document | Checked again |
|---|---|---|
| S1 | Harbor Town I Condominium Association (NY), audited, year ended 2023-12-31. https://ht1-hoa-site.pages.dev/documents/HT-1%20YE%202023%20Audit.pdf | yes |
| S2 | The South Bay Community Association (WA), audited, year ended 2024-06-30. https://irp.cdn-website.com/3052ae44/files/uploaded/06.30.2024+FINAL+-+AUDIT+-+THE+SOUTH+BAY+COMMUNITY+ASSOCIATION.pdf | yes |
| S3 | Riverstone Homeowners Association (TX), audited, year ended 2023-12-31. https://www.riverstone.com/uploads/files/Resource_Center/RIVERSTONE_HOA_-_2023_Audited_Financials.pdf | no |
| S4 | Parkfairfax Condominium (VA), monthly management package, January 2024. https://parkfairfax.org/wp-content/uploads/2024/03/Tab-17-January-2024-Financials.pdf | yes |
| S5 | Rancho San Juan HOA (NV), monthly packages April to June 2023, amounts redacted. https://red.nv.gov/uploadedFiles/rednvgov/Content/Meetings/CIC/2024/Supporting_Materials/June/Rancho-San-Juan-HOA_2021-161_2023-Financials-Quarter-2.pdf | no |

These are public financial statements of associations, not any software vendor's material. The full report, with the guidance articles, is kept outside the repository at `~/.gstack/projects/homeagent/research-20261124-hoa-published-statements.md`.

## Why each rewording

- **Rule 2.** S1 shows one "Interfund balances" line of 58,260 and (58,260); S2 a "Due from (to) fund" of 1,547 and (1,547); S4 two accounts of 841 and (841). In each case it is what one fund owes the other at the balance sheet date, not a record of every transfer. S3 has three funds and shows a permanent transfer as a movement of fund balance, with no due-to or due-from at all.
- **Rule 3.** Every statement carries owners' credits as a separate liability: "Assessments received in advance" 10,057 (S1), "Prepaid assessments" 34,380 (S2), "Prepaid Assessment" 203,061 (S4). S5 prints resident receivable balances and resident prepaid balances as two reports. A rule that ties owner balances to receivables alone would be wrong for every owner who has paid ahead.
- **Rule 9.** S4 has one operating bank account and several reserve accounts, including certificates of deposit, and S5's package reconciles each bank account separately.

## What the statements show that the rules do not cover

None of these is needed to close one month. Each is named in the M1 parent spec as a later child:

- Reserve assessments are recorded three ways in three financial statements, two audited and one a monthly management package: as revenue of the reserve fund when billed (S1), as a liability until the money is spent (S2), and as operating income followed by a transfer (S4). M1 starts with the first, by the founder's choice, and the others become a setting per association.
- Allowance for doubtful accounts, and write-offs approved by the board.
- Month-end accruals that reverse the next month, and prepaid expenses.
- Interest income, allocated between funds three different ways.
- Year-end closing into fund balances, prior-period adjustments, and fiscal years that do not start in January (S2 ends June 30).
- Budgets by month: every package compares actual to budget.
- Deposits held, income taxes payable, refunds owed to owners, and amounts owed between related associations.

## Not found

- No source states the order in which a partial payment is applied. M1 applies it to the oldest due date first.
- No source prints journal entries. The entries in the M1 specs are derived from the accounts and schedules the statements show.
- The text of FASB ASC 972 and the AICPA guide is behind a paywall. Only the citations inside S2 and S3 were seen.

## Revisit

When the founder has read one association's statements in person, as the plan's assignment asks, and before the first real association's books are loaded.

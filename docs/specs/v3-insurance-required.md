# V3: the insurance a vendor must carry, and the amounts on its certificate

Status: approved by the founder on 2026-12-22, with its ten decisions and its two rows in shared folders. How far it is built stands in `docs/progress/v3-insurance-required.md`.

## In one page, for the founder

A management company asks its vendors for a certificate of liability insurance, for at least a certain amount. Today the product records that a certificate exists and when it ends. It does not hold how much it covers, so a vendor insured for a tenth of what you ask reads "In good standing".

**What the staff do.**

1. **An admin says once what is required**: a certificate of general liability from every vendor or not, and the least amount for each occurrence and in total. The product suggests no amounts: that is your company's to say.
2. **Record a certificate with what stands on it**: the first and last day, the two amounts, the name that is insured, and who else is named as insured. One form takes both kinds of cover where one certificate holds both.
3. **Read what is short.** The vendor's page says "$500,000.00 for each occurrence. $1,000,000.00 is required." The vendor carries **Insurance below what is required** on the list of the vendors, on its page, on its bills and wherever its standing is shown.

**The moment to show.** Set $1,000,000 as required. Open a vendor in good standing that has a bill waiting, and record a certificate for $500,000. Go to the Bills page: its bill carries the mark, before anyone pays it. This takes about two minutes by hand, and nothing is prepared for it in the demo.

**What it does not do.** It blocks no bill and no payment. It reads no file: a person types what the certificate says. It asks no insurer whether a policy is real. It gives no advice on how much to require. It holds every vendor to one requirement, whichever association it works for.

**Nothing changes on the day it goes live.** Until an admin sets a requirement no vendor is marked. After one is set, the certificates recorded before hold no amounts and are not marked either. The page says how many those are, so that "in good standing" is not read as "checked": in the demo, "Of 122 active vendors: 0 with enough, 0 below, 0 with none on file, 122 with an amount not recorded."

**Why this first.** An agent that reads a certificate from its picture comes after it, as `m4-9`. It needs these fields and this check to have anything to say, and this piece is useful without it.

**What others have.** Certificate checking is sold by other companies, some of them partners of Vantaca by its public pages. This is a gap to close and not something nobody has.

**What it costs.** Two tables, two commands, one form changed and one added. No model is called and no money is spent. **Time**, by my estimate: under an hour for the agents here to write it and test it piece by piece, and then about 40 minutes for each full run of the two checks before the merge, as they took on 2026-12-22. One run is the least, and two are likely.

## Decisions for the founder

| # | Question | Proposed | Why, and what it costs |
|---|---|---|---|
| 1 | Who sets what is required | An admin, once for the whole company | One rule for every vendor is what a standing can hold: a vendor here works for 11 to 50 associations. The cost: an association that asks for more is not held to it |
| 2 | Which cover can be required | General liability alone | A vendor with no employees may need no workers' compensation, and the product does not know who has any. In the demo 24 of 122 vendors have none on file. The cost: that is shown on the vendor's page and marks nobody |
| 3 | Whether a missing certificate marks a vendor | Yes, where the admin asks for a certificate from every vendor. Today a vendor with none is in good standing | You asked for one and it is not there. In the demo all 122 have one, so none is marked |
| 4 | Whether an amount that is too low marks a vendor | Yes | It is the point of the piece |
| 5 | What shows where several things are wrong | One mark a vendor, the most serious, as today. The rest stand on its page | The cost: a vendor with too low an amount whose cover also ends in five days carries only "below" on its bills, and one with an expired license carries that and not "below" |
| 6 | Whether an amount nobody recorded marks a vendor | No. It is counted, and shown on the vendor's page | It would mark every vendor on the first day and hide the ones that matter |
| 7 | Whether any of it blocks a bill | No | Vendor record rule 6: a standing warns and never blocks |
| 8 | A certificate whose cover has not begun | The page does not record it before its first day, and says so | The certificate recorded last is the one that counts, so next year's would hide that nothing covers today. The cost: a renewal that comes early is kept aside until it begins |
| 9 | A name on the certificate that is not the vendor's | Shown as a line, with no mark | A trading name is often not the legal one, and only a person knows |
| 10 | Whether it checks that your company or the association is named as insured | No. The names are stored and shown | A certificate can name one association of the many a vendor works for, and nothing in the product says which it should |

## Current state

Read in the code on 2026-12-22, on the branch `m2-3-architectural-requests`.

- `record_vendor_insurance` (`server/vendors/commands/`) takes a vendor, a kind (`general_liability` or `workers_compensation`), a carrier, a policy number and the last day. The world's loader sends it, so it may gain no field (due day rule 3).
- `server/vendors/standing.py` is the one rule. `StandingFacts` holds three facts, `vendor_standing` gives one of six states, `not_good_sql()` is the same as a condition, and `FACTS_JOIN_SQL` gives the facts in a statement. Nothing in it reads a clock or imports the ledger.
- Five readings ask it: the list of the vendors and a vendor's page (`server/ledger/vendors_api.py`), the bills (`server/ledger/api.py`), the vendors' submissions (`server/vendorportal/api.py`) and the form of a bill recorded by hand (`server/agents/api.py`). The list builds its facts by their place in a row, and groups by them.
- On the screens `standingState` of `web/src/states.ts` gives a state's words, and **shows nothing for a state it does not know**.
- The world has 439 certificates for 122 vendors: every vendor has general liability, 98 have workers' compensation, none has an amount. All 122 are active.
- `verify_vendor_records` holds the database to exactly the file's rows, and `scripts/check_prod.sh` runs it. So neither the demo nor the gate may record one more certificate before those run.

## What is stored

Two tables of the app `vendors`, in its second migration, each fenced with `FORCE`, append-only for every role with `vendor_record_append_only()`, with `company_unique` and composite references, and `recorded_by_type` and `recorded_by_id` as the three tables beside them.

**`liability_requirement`**: what the company requires. The greatest id stands.

| Column | Rule |
|---|---|
| `certificate_required` | true or false |
| `least_each_cents`, `least_total_cents` | null, or 1 to 100,000,000,000. Both null where `certificate_required` is false. Where both stand, the total is not below the first |

**`vendor_insurance_detail`**: what stands on a certificate beside what `vendor_insurance_certificate` holds. At most one for a certificate.

| Column | Rule |
|---|---|
| `certificate_id` | same-company reference, unique |
| `begins_on` | a day, not after the certificate's last day, which the command holds |
| `each_occurrence_cents`, `total_cents` | null, or 1 to 100,000,000,000. Always null for workers' compensation, which the command holds |
| `insured_name` | 1 to 200 characters, as written |
| `also_insured` | `text[]`, not null, 0 to 10 names of 1 to 200 characters, as written. The database holds the number with `cardinality`, and that no name is null or empty; the command holds each name's length |

Workers' compensation has no amounts here: a certificate usually shows it as the limits the state sets, and nothing in this piece holds a vendor to them.

## Two commands

| | `set_liability_requirement` | `record_insurance_certificate` |
|---|---|---|
| Who | Admin alone. `agent_may_execute` False | Admin, manager and accountant. `agent_may_execute` False |
| Payload | `certificate_required`, `least_each_cents`, `least_total_cents` | `vendor_id`, `insured_name`, `also_insured`, and `covers`: one or two, each `kind`, `carrier`, `policy_number`, `begins_on`, `expires_on`, `each_occurrence_cents`, `total_cents` |
| Refused with 422, before the handler | An amount with `certificate_required` false; a total below the amount for each occurrence | Two covers of one kind; an amount on workers' compensation; a first day after the last |
| Refused by the handler | `unchanged`, where the row that stands says the same | Nothing |
| Writes | One row | A `vendor_insurance_certificate` and a `vendor_insurance_detail` for each cover, in one transaction |
| Result | `requirement_id` | `certificate_ids`, in the order of `covers` |

- A certificate whose total is below its amount for each occurrence is recorded as it is, since it is what the paper says. The form shows "The total is less than the amount for each occurrence. Is that what it says?" and takes it.
- The handler of the first locks the company's row `FOR NO KEY UPDATE`, which no command does today and which stops no other command's insert, so two admins at once leave the two rows in an order and an `unchanged` is told rightly.
- `record_vendor_insurance` stays as it is: the loader sends it, and earlier calls keep their hash. The form stops sending it.
- Neither is a control command. Neither moves money.

## The rule

`StandingFacts` gains two facts at its end, and `vendor_standing` two states:

| State | When | Words |
|---|---|---|
| `insurance_missing` | The requirement that stands asks for a certificate, and the vendor has no general liability certificate | "No liability insurance on file" |
| `insurance_below` | The general liability certificate that stands has a detail, and one of its amounts is recorded and is below the one required | "Insurance below what is required" |

The order of `STANDINGS`, the first that applies: `no_tax_form`, `insurance_missing`, `insurance_expired`, `license_expired`, `insurance_below`, `insurance_expiring`, `license_expiring`, `good`. What is not there or has ended comes before what is too low, and that before what will end. Both are amber.

- An amount that is null on either side is not compared. A certificate of exactly the least amount is enough.
- Only the certificate that stands counts: a newer one with no amounts takes the mark away, and is counted as having none recorded.
- The requirement is the one that stands now, whatever day `on` asks about. Neither new state depends on the day.
- `INSURANCE_MISSING_SQL` and `INSURANCE_BELOW_SQL` stand beside the three expressions that exist, inside `FACTS_JOIN_SQL`. Each is `true` or `false` and never null. `not_good_sql()` gains their two terms. The requirement is found by the fence, as every row of the company is.
- `facts_of_rows` takes the requirement and the certificates with their amounts, so that a vendor's page tells its standing from the rows it shows.

**No reading sends a statement more.** The list stays at one, the vendor's page at four and the bills at two: the requirement and the details are read inside the statements there are. `_RECORDS_SQL` gains the detail's columns by a left join, and one part more for the requirement.

### What the readings gain

| Answer | Fields |
|---|---|
| `GET /api/liability-requirement`, for every staff member, no parameter | `requirement`: null, or `certificate_required` (bool), `least_each_cents`, `least_total_cents` (int or null), `set_by` (`ActorOut` of `server/audit/api.py`, whose `label` is the name, or the email where none is set), `set_at` (a time). `counts`: null where no requirement stands or none is required, or `active`, `enough`, `below`, `none_on_file`, `not_recorded` (each an int) |
| `VendorInsuranceOut` | `begins_on` (a day or null), `each_occurrence_cents`, `total_cents` (int or null), `insured_name` (text or null), `also_insured` (a list, empty with no detail), `name_differs` (bool, false with no detail). All are null or empty for a certificate that has no detail |
| `VendorStandingDetailOut` | `insurance_missing`, `insurance_below` (bool): the five facts the state follows from |
| `VendorDetailOut` | `requirement`: the first three fields above, or null |
| `StandingState` | the two names |

`_RECORDS_SQL` is a `UNION ALL` of parts of six columns. Every part gains the detail's columns, null where it has none, and the requirement is a fourth part.

**The name.** `same_name(a, b)` in `server/vendors/names.py` compares two names with the letter case, dots, commas and apostrophes passed over, "&" as "and", a hyphen as a space, and one ending left off: LLC, Inc, Incorporated, Ltd, Limited, PLC, Corp, Corporation, Co, Company, LLP, LP. A number is never left off. It was tried on the world's 122 vendors on 2026-12-22: no two become the same.

## The screens

**What is required** is a card on the page of the vendors, above the table, for every staff member. It is asked of `GET /api/liability-requirement`, in a new `server/vendors/api.py`, which gives the counts by one statement. The card is a `section` of the class `insurance-required`, and no `table-card`: `zz-vendors.spec.ts` holds that the page has one of those. On paper the card is left out, by a line in the style sheet's block for paper. The search stays there and only loses its frame.

| State | What stands |
|---|---|
| None set | "No insurance requirement is set. No vendor is held to an amount." For an admin, the button **Set what is required** |
| A certificate from every vendor | "Every vendor must have general liability insurance of at least $1,000,000.00 for each occurrence and $2,000,000.00 in total." An amount that is null is left out of the sentence, and with neither it ends after "insurance". "Set by {label} on {day}." For an admin, **Change** |
| None required | "No certificate is required." with who and when |
| Under a requirement that asks for a certificate | "Of {n} active vendors: {d} with enough, {a} below, {b} with none on file, {c} with an amount not recorded." and "This counts amounts alone, and not whether the cover is in force." No number is a link |
| It could not be read | "What is required could not be loaded." The table under it stands |

**The four numbers** are of facts and not of standings: each active vendor is counted once, by its general liability certificate that stands, whatever else is wrong with it. So the four always make {n}. The first that applies:

| Counted as | When |
|---|---|
| None on file | It has no general liability certificate, also where it has workers' compensation |
| Below | An amount is recorded and is below the one asked, whether or not the other is recorded |
| An amount not recorded | One that is asked is not recorded, whether or not the other is recorded and enough |
| Enough | Everything else: each amount asked is recorded and is reached, or no amount is asked |

A vendor with no tax form or an expired license and too low an amount is so counted as below, though its mark says the other thing.

The card is read again after a requirement is set on it, and each time the page is opened: a certificate is recorded on another page.

The form asks for the choice, "A certificate from every vendor" or "No certificate is required", and with the first the two amounts, each optional. It says: "The product suggests no amounts. Ask whoever advises you on insurance." A refusal `unchanged` reads "That is what is required now."

**A vendor's page**, the card **Insurance**. The form **Record a certificate** asks for the insured name, which starts empty, the names of others insured, one a line, and then for each kind of cover a box to tick with its fields under it. At least one must be ticked. Where the first day of a cover is after **today**, by `today()` of `web/src/today.ts` and never by the day an address names, the form says "This cover begins on {day}. Record it on or after that day: the certificate recorded last is the one that counts.", and the button is off. A last day before the first and a number that is no amount are said beside their field.

The table gains the first day and the amounts. Under a row that stands, in this order and only where it applies:

| When | Words |
|---|---|
| An amount is below | "$500,000.00 for each occurrence. $1,000,000.00 is required." and the same for the total |
| An amount the requirement asks for is not recorded | "The amount for each occurrence is not recorded. $1,000,000.00 is required.", and "The amount in total is not recorded. $2,000,000.00 is required.", each for its own |
| The names differ, by `same_name` | "The certificate names Bright Roofs LLC. This vendor is Harris Group." |
| Others are named | "Also insured: {names}." |

Where a requirement asks for a certificate and there is none: "No general liability certificate is on file. One is required." Where there is no workers' compensation certificate: "No workers' compensation certificate is on file.", in plain grey words and with no mark. With no certificate of either kind and none required, the card says "No certificate on file." as today and neither of these lines; with one required, the two lines stand in its place. A name is shown as text and never set as HTML. A read-only member sees the card with no button.

The sentences of this piece carry the dollar sign, by one function `requiredMoney` beside `formatCents` in `web/src/money.ts`; the table's amounts are written as the page writes every other, without one.

**Everywhere else** the two states appear by `standingState` as the others do. Each of the five readings is held by a test to show them.

**Work and the Audit log.** The phrases: "Set what insurance is required" and "Recorded an insurance certificate". The log names the vendor for the second, as it does for the command before it. For the first it names no thing, by the set `NO_THING` of `server/audit/things.py`, since the phrase says enough: a new kind of thing would move four files for one word. Neither command is ever proposed by anything in this piece.

## The demo and the gate

**No step is added to the demo, and no figure of `scripts/check_prod.sh` moves.** The demo has no requirement set, and a visitor who is an admin can set one. A certificate a visitor records makes `verify_vendor_records` fail on that copy, as today: `load_demo` does not run it.

One browser file, `web/e2e-insurance/insurance-required.spec.ts`, with `web/playwright.insurance.config.ts`. It runs in `make check` directly before the inbox's own file, after every file that counts vendors. As an admin it sets a requirement and reads the sentence and the counts; opens a vendor; records a certificate for half the amount; reads the vendor's page, the list and the mark on the bill; and records a second one for the full amount, which began on or before today and ends in 2031, after which the mark is gone. So it leaves every vendor's standing as it was.

The vendor is the first by name, read from the Bills page of `assoc-001` at that moment, that has a waiting bill there and is in good standing today, and is neither the world's first vendor by key nor the one with no tax form: the inbox's file, which runs next, reads those two. The requirement stays set. It marks nobody, since the certificates of the world hold no amounts, so the inbox's file and `scripts/check_return_by.sh` meet what they meet today. It runs at 1440 by 960 and the two forms at 390 by 844, and takes two photographs, with the next free numbers.

### What moves

| What | Moves to |
|---|---|
| `STANDINGS` and its order | Eight for six |
| `server/vendors/tests/test_standing.py`, `support.py` (`vendors_in_every_state`), `test_does_not_block.py`, `server/ledger/tests/test_vendor_standing_api.py`, `server/agents/tests/test_inbox_next_step_api.py`, `server/agents/tests/test_inbox_by_hand.py`, `server/world/tests/test_vendor_records.py`, `server/vendorportal/tests/test_submission_readings.py` | Every count of the helper's vendors moves by two, as five that are not good to seven, and each count of their bills moves with them, as 18 to 22 where each has two. `facts_of` of the world's test gives the two new facts as false: they have no default, so that no reading can forget one. The last file holds the fifth reading to both states. Vendors in the two new states, and `StandingFacts` with five values. `vendors_in_every_state` sets a requirement of a certificate and an amount, for the whole company. So its vendor `good`, which has a tax form and nothing else, and every vendor there and in `ON_THE_DAY_OF_PAYMENT` that is to stand in a license's state gain a general liability certificate that is in force and has no amounts. That a tax form alone is good is held by a test of its own, with no requirement |
| `server/actions/tests/test_api.py`, `server/ledger/tests/test_registry.py`, `server/inspections/tests/test_cross_company.py`, `server/packets/tests/test_commands.py`, each of which asks for a row in every fenced table | Each gives its company a row of the two tables with `one_of_each` of a new `server/vendors/tests/raw_rows.py`. The fixture `build_company` gains nothing |
| `server/vendors/tests/test_registry.py` | Five commands, one of them for an admin alone |
| `server/vendors/tests/test_tables.py`, `server/world/tests/loading.py`, `server/tenancy/tests/test_fence.py` | Two tables. Each statement of a test that truncates or deletes a certificate names `vendor_insurance_detail` too |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Written again |
| `web/src/states.ts`, `commands.ts` and their tests, `commands.typecheck.ts`, `server/audit/things.py`, `server/work/tests/test_things.py` | Two states and two commands |
| `Vendor.test.tsx`, `Vendors.test.tsx`, `pills.test.tsx` | The form's new fields and command; the card's reading, which every test that draws the list of the vendors answers |
| `Bills.test.tsx`, `InvoiceInboxNextStep.test.tsx`, `AuditLog.test.tsx`, `words.test.tsx`, `states.test.ts` (its scan for words written in a page) | The two states and the two phrases |
| `web/e2e/zz-vendor-records-file.ts` | The rule's second copy gains the two states, which no vendor of the world is in |
| `web/e2e/zz-vendors.spec.ts`, `zz-vendor-records.spec.ts`, `zz-look.spec.ts` | What they read of the list and the vendor's page, with "No insurance requirement is set." above the table. The paper test of the first holds that the card is left out. The 695 rows, the 117 vendors in good standing and the five that are not stay |
| `Makefile` and the ten `web/src/*Files.test.ts` that hold the gate's last lines | One line more, and `web/src/insuranceFiles.test.ts` beside them, as each browser run has one |
| The README's counts, `CLAUDE.md` | As every spec moves them |

No golden file, no pinned file of the world and no eval changes.

## Acceptance criteria

1. Both tables are fenced and append-only for every role. A detail names a certificate of its own company. Each check of the database refuses what the table above says, tried as the owner role.
2. `set_liability_requirement` is an admin's alone: a manager, an accountant and a read-only member are denied, and an agent's call is only ever a proposal.
3. Setting what stands already is refused `unchanged`. Of two admins who set the same at once, one row is stored.
4. `record_insurance_certificate` with two covers writes four rows or none: with the second detail made to fail, no row stands.
5. Each payload the table of the commands refuses gives 422 and writes nothing. A total below the amount for each occurrence is recorded.
6. `record_vendor_insurance` is unchanged: its payload's fields, and the hash of an earlier call, are held by a test. Loading the world's records twice executes nothing the second time.
7. With no requirement no vendor is `insurance_missing` or `insurance_below`, whatever its certificates hold.
8. A certificate one cent below on either amount is `insurance_below`, and one of exactly the amount is not. A null amount on either side is not compared. A vendor with one amount below and the other not recorded is below.
9. Only the certificate that stands is held: a newer one that is enough takes the mark away, and so does a newer one with no amounts.
10. A requirement that asks for a certificate marks a vendor with none, and one with workers' compensation alone. One that is taken back unmarks both.
11. `vendor_standing` and `not_good_sql()` agree for a vendor in each of the eight states and for each pair of facts that can apply at once, and the first of the order is given. `insurance_missing` with `insurance_below` cannot. `insurance_missing` with `insurance_expired` can, through workers' compensation.
12. Each of the five readings gives both new states, and `standingState` has words for every name but `good`. A server test holds `StandingState` to `STANDINGS`, and a web test reads the names of `StandingState` from `web/openapi.json` and asks `standingState` for each. So a state added later cannot be shown as nothing.
13. The list sends one statement, the vendor's page four and the bills two, with and without a requirement and details.
14. The four counts add up to the active vendors, for a company with a vendor in each row of their table, one with no tax form and too low an amount, one with an expired license and too low an amount, one with workers' compensation alone, and an inactive one, which is in none. A vendor with one amount recorded and enough and the other not recorded is counted as not recorded, carries no mark, and its page names the one that is missing and not the other. With a certificate required and no amount, those with one are enough. With none required no line of counts stands. For the made-up company with $1,000,000 required they are 0, 0, 0 and 122.
15. `same_name` leaves off one ending, keeps every number, and makes no two of the world's vendors the same. "Robinson Group" and "Robinson Group 2" differ.
16. The card shows each of its states in its words, and only an admin is offered a button. The table under it stands while the card loads and where it fails.
17. The form of a certificate sends one call for both kinds. It does not send while a cover has not begun by the reader's own day, set in the test, and does on its first day. An address with `?on=2030-01-01` or a day long past changes neither. What was typed is kept through a refusal and a failure.
18. Each line under a certificate is shown where its condition holds and not otherwise. A name that holds markup is shown as text.
19. A bill of a vendor in either new state is approved and paid as any other, and no file under `server/ledger/commands/` reads either table.
20. The Audit log and Work show the two phrases. The log names the vendor for a certificate, and no thing for a requirement.
21. The browser file passes and leaves every standing as it found it. `make check` and `make check-prod` pass, the second with no line of its script changed.

## Files

| Path | Change |
|---|---|
| `server/vendors/migrations/0002_…` | **Shared folder**: the two tables |
| `server/tenancy/tests/test_fence.py` | **Shared folder**: the two tables in its lists |
| `server/vendors/`: `models.py`, `standing.py`, `names.py`, `api.py`, `commands/set_liability_requirement.py`, `commands/record_insurance_certificate.py`, tests | The rule, the reading and the commands |
| `server/homeagent/api.py` | The new router |
| `server/ledger/vendors_api.py`, `server/ledger/api.py` | The facts' two values, the vendor's page's fields, the two states in `StandingState` |
| `server/audit/things.py` | The two commands, the first in `NO_THING` |
| `web/src/money.ts`, `money.test.ts` | `requiredMoney` |
| `web/src/pages/Vendor.tsx`, `Vendors.tsx`, a new `InsuranceRequired.tsx`, `states.ts`, `commands.ts`, `styles.css` | The card, the form, the lines and the words |
| `web/e2e-insurance/`, `web/playwright.insurance.config.ts`, `Makefile` | The browser file |
| `docs/specs/v2-vendor-records.md` | A line at its known limits that says which of them this piece ended |

The founder's yes is a yes to the two shared rows and to no other. Permissions, company separation and the audit log work as they do.

## Rules for `CLAUDE.md`

Vendor record rule 1 gains: "What stands on a certificate beside its days is a row of `vendor_insurance_detail`, one a certificate, written in the same call." Rule 4 gains the two states, their order, and: "Whoever adds a state adds its words in `standingState`, which a test holds." And one rule is added:

11. What a vendor must carry is one requirement of the company, set by an admin, for general liability alone. The product suggests no amount and gives no advice. An amount that is not recorded marks nobody and is counted on the card. A certificate whose cover has not begun is not recorded by the page before its first day, told by the reader's own day and not by the day of an address.

## Known limits

- A forged certificate, or one of a policy that was cancelled, reads as good.
- What a policy leaves out stands in the policy and not on its certificate.
- The amounts are typed by a person, and nothing holds them to the paper.
- A requirement is of every vendor and every association alike. A roofer and a gardener are held to one amount.
- A direct call can record a cover that has not begun. The vendor's page then says when it begins, and its standing counts it.
- The amounts of certificates recorded before are not asked for one by one: the card's count says how many are left, and a person records a certificate again to add them.
- On the hosted demo a requirement one visitor sets stays for the next, until somebody changes it.
- A requirement that is changed changes what every earlier day would have read, since a standing is held to the one that stands now.

## Out of scope

A picture or a file of a certificate; the agent that reads one (`m4-9`); a requirement for an association, a trade or a contract; workers' compensation as a requirement; vehicles, umbrella and other cover; asking an insurer; writing to a vendor; blocking a bill; any change to licenses and tax forms.

## Rollback

Revert the code. The two tables stay and nothing reads them. Certificates recorded with the new command stay, as rows the earlier code reads with their days alone. A vendor that carried one of the two marks is again told by the six states there were.

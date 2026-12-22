# Progress: the insurance a vendor must carry

Spec: `docs/specs/v3-insurance-required.md`, approved by the founder on 2026-12-22 with its ten decisions and its two rows in shared folders, `server/vendors/migrations/0002_…` and `server/tenancy/tests/test_fence.py`.

The screens, the browser file and the documents were written apart from the server, against a schema made by hand from the spec. They were joined on the branch `v3-insurance-required` on 2026-12-22 with no conflict, and the screens compile against the exported schema. The two gates were run on `ffaee3c` before the merge, and both passed.

## What it does

An admin says once what general liability insurance every vendor must carry, on a card above the list of the vendors. A certificate is recorded with its first and last day, its two amounts, the name that is insured and who else is named, both kinds of cover in one form. A vendor with no certificate, or with too low an amount, carries a mark wherever its standing is shown. The mark blocks no bill. No model is called and no money is spent.

## The criteria, and what shows each

Page tests are under `web/src/`, and the server's under `server/` as named.

| Criterion | Shown by |
|---|---|
| 1 | `vendors/tests/test_insurance_tables.py`, `tenancy/tests/test_fence.py` |
| 2 to 6 | `vendors/tests/test_insurance_commands.py`; two admins at once in `test_insurance_real_commit.py`; a second load in `world/tests/test_vendor_records_load.py` |
| 7 to 11 | `vendors/tests/test_standing.py` |
| 12 the server's half, 13 | `ledger/tests/test_vendor_standing_api.py`, `vendorportal/tests/test_submission_readings.py` |
| 14 | `vendors/tests/test_liability_api.py`; the made-up company in `world/tests/test_vendor_records_load.py` and in the browser file |
| 15 | `vendors/tests/test_names.py` |
| 19 | `vendors/tests/test_does_not_block.py` |
| 20, the server's half | `work/tests/test_things.py` |
| 12, the web's half | `states.test.ts`: `every standing of the schema but good has words of its own`; `Vendors.test.tsx`, `Vendor.test.tsx`, `Bills.test.tsx`, `InvoiceInboxNextStep.test.tsx` and `VendorSubmissions.test.tsx`, one for each of the five readings; `pills.test.tsx` |
| 16 | `Vendors.test.tsx`: `the card says what is required`, `the button of what is required`, `the table stands while the card loads and where it fails`, and the tests of its form |
| 17 | `VendorInsurance.test.tsx`: `one call records both kinds of cover`, `a cover is recorded from its first day by the reader's own day`, `what was typed is kept through a refusal and a failure` |
| 18 | `VendorInsurance.test.tsx`: `the lines under a certificate`, `what is not on file`, `a name that holds markup is shown as text`; `Vendor.test.tsx`: `the buttons that open a form` |
| 20, the web's half | `commands.test.ts`, `words.test.tsx`; `AuditLog.test.tsx`: `the two commands of a vendor's insurance read as their phrases` |
| 21 | `web/e2e-insurance/insurance-required.spec.ts`, and "The gates" below |

## The gates

| Gate | Result |
|---|---|
| `make check` | Passed on `ffaee3c`: 6,334 server tests, 6,252 side by side and 82 one after another; 1,888 web tests; 116 tests of the main browser run, and each smaller browser file |
| `make check-prod` | Passed on `ffaee3c` |

## What moved from the spec

- A person's call that was refused reads "Change what insurance is required" in the Audit log, and one that was carried out "Set what insurance is required". The spec gives the second alone, and a test holds that the two forms of a command differ.
- An admin is offered **Change** also where no certificate is required.
- The vendor's page keeps what it shows when a later reading of it fails, with the failure said above it. Before, the page went away, and with it what was typed in an open form.
- After a requirement is set the list under the card is read again with it, since its standings follow from it.
- The words the spec does not give are the builder's: the card's heading "What is required", the names of the fields, "Loading what is required…", and what is said beside a field that is wrong.
- `server/vendors/fields.py` holds a small field for a list of texts: Django's own needs `django.contrib.postgres` installed, which the project does not have.
- `not_good_sql()` is wrapped in `COALESCE(…, false)`, so that it is true or false and never null.
- `server/ledger/tests/test_vendors_api.py` and `server/world/tests/test_vendor_records_load.py` changed too, which the spec's list of what moves does not name.
- A name's comma is read as a space, so "1,000 Roofs" and "1000 Roofs" are two names.

## Counts

| What | Count |
|---|---|
| Server tests | 6,334 collected, in 458 files |
| Web tests | 1,888 in 133 files |
| Browser tests | 2 in the insurance file, beside 116 in `web/e2e` |

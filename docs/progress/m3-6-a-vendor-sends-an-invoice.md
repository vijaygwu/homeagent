# Progress: a vendor sends an invoice

Spec: `docs/specs/m3-6-a-vendor-sends-an-invoice.md`, approved by the founder with its ten decisions and its changes in shared folders on 2026-12-21. Branch `m3-6-vendor-sends-an-invoice`, cut from `1006f9c`, which holds part 1a of the homeowner assistant. The builder's choices are in `docs/decision-logs/0086-m3-6-choices.md`.

## What it does

A signed-in vendor opens **Send an invoice**, fills in five fields and sends them. The staff find the invoice under **From vendors** of the invoice inbox and on Work, and a person records its bill with the ledger's own command, or returns it with a reason. The vendor reads which. No model is called, no file is taken in and nothing is emailed.

## The criteria, and what shows each

Server tests are under `server/vendorportal/tests/`, page tests under `web/src/`.

| Criterion | Shown by |
|---|---|
| 1 | `test_submission_tables.py` |
| 2 | `test_submit.py`: `test_no_other_session_opens_either_sides_endpoints`, `test_a_field_that_cannot_be_used_is_refused`, `test_neither_staff_nor_an_agent_sends_for_a_vendor` |
| 3 | `test_submit.py`: `test_the_form_offers_the_associations_it_has_a_bill_of`, `test_a_name_outside_the_list_is_refused_alike` |
| 4 | `test_submit.py`: one test for each of the seven, and `test_the_refusals_stand_in_their_order`; `vendor-portal/VendorSend.test.tsx` |
| 5 | `test_submit.py`: `test_the_same_press_sent_twice_sends_one`; `test_submission_commit.py`: `test_two_of_one_number_at_once_leave_one`, `test_two_at_once_cannot_both_be_the_twentieth` |
| 6 | `test_submission_finish.py`, "The status" |
| 7 | `test_submit.py`: `test_a_vendor_sends_an_invoice`; `test_submission_finish.py`: `test_one_submission_leads_to_one_bill`; `test_submission_commit.py`: `test_two_who_record_at_once_leave_one_bill`; the inbox's own test of the command's digest |
| 8 | `test_submission_finish.py`, "A return"; `test_submission_commit.py`: `test_two_returns_at_once_leave_one`; `pages/vendor-submissions/SubmissionView.test.tsx` |
| 9 | `pages/vendor-submissions/RecordBill.test.tsx` |
| 10 | `test_submission_readings.py`: `test_a_waiting_proposal_of_the_same_invoice_is_named`; `SubmissionView.test.tsx` |
| 11 | `test_submission_work_and_log.py`; `shell/Shell.test.tsx` |
| 12 | `test_submission_readings.py`: `test_the_vendors_answers_hold_nothing_of_the_staff` |
| 13 | `VendorSend.test.tsx`, `SubmissionView.test.tsx`, `VendorSubmissions.test.tsx`, `RecordBill.test.tsx` |
| 14 | `test_submission_readings.py`: `test_the_lists_send_as_many_statements_for_fifty_as_for_two`, `test_the_vendors_list_holds_the_last_hundred` |
| 15 | `test_submission_finish.py`: `test_a_returned_one_leaves_the_vendors_list_once_it_was_sent_again`; `SubmissionView.test.tsx` |
| 16 | `test_submit.py`: `test_an_inactive_vendor_reads_and_sends_nothing`; `VendorSend.test.tsx` |
| 17 | `web/e2e-vendor-submissions/vendor-submissions.spec.ts`, and "The gates" below |

## The gates

Both ran on `66ed6f4`, on 2026-12-21, on the founder's laptop. The commit after it changes this file alone.

| Gate | Result |
|---|---|
| `make check JOBS=8` | Exit 0 in 29m36s: 5,488 server tests, 5,423 side by side and 65 one after another; 1,686 web tests in 118 files; 116 browser tests and the nine later browser files |
| `make check-prod`, alone | Exit 0 in 3m00s |

The first run of `make check`, on `a2bb5b8`, stopped at one browser test, which held that the filters follow the inbox's title. The spec puts the two tabs between them; the test was brought to that and the gate was run again from its start.

## For the founder to look at

- The builder's ten choices, in `docs/decision-logs/0086-m3-6-choices.md`, most of them words the spec did not give. The tenth lets `server/vendorportal/api.py` import one table of the agents, which a test forbade.
- The photographs `122` and `123` in `var/look/`.

# Progress: a next step in the inbox (`i2`)

Spec: `docs/specs/i2-a-next-step-in-the-inbox.md`. Branch: `i2-a-next-step-in-the-inbox`, cut from `main` at `fe54147`. Worktree: `/Users/vraghavan/homeagent-i2`, Compose project `homeagent-i2`. Choices the spec left open: `docs/decision-logs/0065-i2-choices.md`.

## Where it stands

Built, on 2026-11-29. Every acceptance criterion I2-1 to I2-44 is shown by the test it names, the eighty-three deliberate breaks were made and seen caught, and from a clean state `make check` and `make check-prod` exit 0 on `38deaa5`; the commits after it change this file alone. Nothing is pushed and nothing is merged. One stop, which the founder's session decided, is said first below.

## Stops, first

1. **A count in a file the spec lists as not changed.** `server/work/tests/test_waiting.py::test_each_count_is_the_number_its_page_counts` held the company's finished emails to two, `((EMAILS, 2), (QUESTIONNAIRES, 2))`. The spec's fixture gives each company one more finished email, the one set aside, so the count is three. The spec lists every test under `server/work/tests/` but `test_one_rule.py` and `test_things.py` as closed. I stopped, did not make the change and told the founder's session. It allowed the one edit on 2026-11-29: `(EMAILS, 3)` for `(EMAILS, 2)`, at the line that now stands at `:259`, and nothing else in that file. The emails that wait stay four and their statuses are as that test writes them. It is the one row of the table "Lines outside rule 4's places" below.

Nothing else stopped the build.

## Steps

Each is a commit of the branch, oldest first.

| Commit | What |
|---|---|
| `dcb8113` | the two models and the migration `0006_inbox_next_step`, `server/agents/handling.py`, `server/agents/duplicates.py` and the three commands |
| `4ed37bb` | `email_status` with what a person did first, `emails_with_status`, the list's and the one email's new names, `GET /api/bill-options`, the runs' two outcomes and the one step, `uncoded_email_ids`, the three rules of `server/audit/things.py` |
| `7ae0342` | the fixture's second email and its three commands, and the existing server tests rule 4 names |
| `8bb8109` | five new server test files |
| `31688b5` | `web/openapi.json` and `web/src/api/schema.d.ts`, by `make types` |
| `fbbc045` | the tests of the status, the counts, the runs, the seed and the agent's requests |
| `ac90332` | `web/src/states.ts`, `web/src/commands.ts`, the Agents page's two tasks, and their tests |
| `160641e` | the page: `InvoiceInboxNextStep.tsx`, `amounts.ts`, `InvoiceInbox.tsx`, and their tests |
| `7d35e15` | the style sheet's rules and their test |
| `a7d90e9` | the `Makefile`'s line, `web/playwright.inbox.config.ts`, `web/e2e-inbox/inbox-by-hand.spec.ts`, the four photographs, `inboxFiles.test.ts` and `closeDeskFiles.test.ts`, and the browser files rule 4 names |
| `5f2eb3f` | the four readings and the one step of `scripts/check_prod.sh`, and the line of `docs/hosting/railway.md` |
| `7ffe8ae` | two places of the inbox's browser file, read as the pages draw them |

| `385672d` | the browser files find a field of the form by its role and its name |
| `ba5e0a2` | `test_the_ledgers_command_is_as_it_was` |
| `db7cddf` | the page test strengthened after break 47 |
| `ef54db3` | the server's tests strengthened after breaks 8 and 5 |
| `f63b5b3` | this file and the decision log |
| `6b1d686` | the new test of the photographs waits for the side links' counts |
| `38deaa5` and after | this file |

## The acceptance criteria

Each is shown by the test named. The server's tests are under `server/`, the screens' under `web/src/`.

| Criterion | Result | Test |
|---|---|---|
| I2-1 | pass | `agents/tests/test_inbox_by_hand.py::test_a_bill_recorded_by_hand_is_the_ledgers_own` |
| I2-2 | pass | `…::test_one_email_cannot_lead_to_two_bills` |
| I2-3 | pass | `agents/tests/test_inbox_real_commit.py::test_two_bills_at_once_from_one_email_leave_one` (marked `serial`), `::test_one_email_set_aside_twice_at_once_is_finished_once` (marked `serial`, since the file names `STILL_BLOCKED_AFTER`) |
| I2-4 | pass | `agents/tests/test_inbox_by_hand.py::test_every_refusal_of_the_ledgers_command_is_one_the_form_words` |
| I2-5 | pass | `…::test_mark_email_recorded_names_the_bill_whatever_the_emails_status` |
| I2-6 | pass | `…::test_mark_email_set_aside`, `::test_no_command_module_depends_on_an_api_module_or_a_vendors_record` |
| I2-7 | pass | `…::test_only_a_person_carries_a_command_of_the_inbox_out` (one case for each of the three commands) |
| I2-8 | pass | `agents/tests/test_inbox_tables.py`: `test_neither_table_can_be_changed_by_the_app_role`, `test_the_app_role_holds_select_and_insert_alone`, `test_owner_role_cannot_update_or_delete_a_handling_or_a_pair`, `test_owner_role_cannot_truncate_a_handling_or_a_pair`, `test_both_tables_have_their_append_only_triggers`, `test_the_database_refuses_a_handling_that_is_not_well_formed`, `test_the_database_refuses_a_pair_that_is_not_in_its_one_form` |
| I2-9 | pass | `agents/tests/test_inbox_tables.py::test_both_tables_stay_inside_their_company`; `tenancy/tests/test_fence.py` with the two tables and the six references |
| I2-10 | pass | `agents/tests/test_inbox_by_hand.py::test_nothing_stored_is_changed` |
| I2-11 | pass | `work/tests/test_one_rule.py::test_what_a_person_did_comes_first_in_an_emails_status`, `::test_the_work_items_and_the_inbox_agree_on_every_email` |
| I2-12 | pass | `agents/tests/test_inbox_by_hand.py::test_the_runner_takes_up_the_emails_the_one_rule_calls_new` |
| I2-13 | pass | `agents/tests/test_inbox_duplicates.py`: `test_the_number_an_email_names`, `test_two_emails_are_a_pair_by_the_senders_address_and_the_number`, `test_the_databases_first_reading_is_never_narrower_than_the_rule`, `test_the_readings_give_the_pairs_the_rule_gives`, `test_the_first_reading_finds_senders_and_numbers_written_oddly`, `test_the_rule_reads_no_proposal` |
| I2-14 | pass | `…::test_two_emails_called_different_name_each_other_no_more`, `::test_the_mark_refuses_nothing`, `::test_one_command_asks_the_rule_and_no_other`, `::test_no_other_command_imports_the_rule` |
| I2-15 | pass | `agents/tests/test_inbox_next_step_api.py::test_what_the_inboxs_readings_send`, `::test_who_may_read_the_inbox_and_whose`, `::test_the_list_asks_as_often_for_fifty_as_for_two` |
| I2-16 | pass | `…::test_the_forms_choices` |
| I2-17 | pass | `…::test_the_readings_read` |
| I2-18 | pass | `work/tests/test_one_rule.py::test_work_and_the_shell_count_an_email_until_a_person_finished_it` |
| I2-19 | pass | `agents/tests/test_runs_api.py::test_a_run_reads_as_its_email_once_a_person_finished_it` |
| I2-20 | pass | `agents/tests/test_inbox_commands.py::test_seed_invoice_inbox_ends_well_after_a_person_finished_two_of_its_emails` |
| I2-21 | pass | `agents/tests/test_commands.py::test_registry_holds_exactly_the_ten_agent_commands`, with the table of roles and the list of names; `agents/tests/test_tables.py`; `world/tests/loading.py` |
| I2-22 | pass | `states.test.ts`, `work.test.ts` |
| I2-23 | pass | `commands.test.ts`, `pages/AuditLog.test.tsx`, `words.test.tsx` |
| I2-24 | pass | `pages/InvoiceInboxNextStep.test.tsx`: "an opened email offers what its status and the person's role allow", "an email with a bill recorded by hand offers no Approve, and its proposal can be rejected" |
| I2-25 | pass | `…`: "the form opens in the place of the list, beside the email, with every field empty", "Record bill sends the ledger's command under the email's key, then the one that names the bill", "the amount is sent as whole cents, and a text that is no amount is not sent" |
| I2-26 | pass | `…`: "every refusal of the ledger's command is said in words, and the form stays as it was filled", "after no answer and after a key that holds another call, the email is asked again", "when the second request fails the bill stands, and Finish this email sends the second alone" |
| I2-27 | pass | `…`: "Set aside asks for one of four reasons, and sends a note for Other alone", "each refusal of a setting aside is said in words, and the email is asked again" |
| I2-28 | pass | `…`: "a row of the list names its email's possible duplicates, in words that say what matched", "an opened email names the other and its bill, and calling two different asks before it sends", "each answer to the command that calls two emails different", "the form shows the mark and the other's bill under its heading, and is not held back by it" |
| I2-29 | pass | `…`: "a finished email says what a person did, and no longer reads as one that waits" |
| I2-30 | pass | `pages/AgentRuns.test.tsx`: "a finished email's run ends with what a person did, in the table's words", and the thirteen pairs and six rows of the tests that were there |
| I2-31 | pass | `look.test.tsx`, `pills.test.tsx`, `words.test.tsx` (the new page "the inbox with a finished email open") |
| I2-32 | pass | `styles.test.ts`: "the form's card, the marks of a possible duplicate and a recorded bill are drawn on pairs the look holds" |
| I2-33 | pass | `amounts.test.ts`, both tests |
| I2-34 | pass | `web/e2e-inbox/inbox-by-hand.spec.ts`: "a manager sets one email aside and records another's bill by hand" |
| I2-35 | pass | `web/e2e/zz-look.spec.ts`: "photographs a next step in the inbox" and "leaves every photograph of the list in var/look"; `web/e2e/invoice-inbox.spec.ts`, `zz-rows.spec.ts` and `zz-waits-first.spec.ts` pass with the lines rule 4 names |
| I2-36 | pass | `inboxFiles.test.ts`, `closeDeskFiles.test.ts` |
| I2-37 | pass | `make check-prod`, with the four readings and the step of `scripts/check_prod.sh` |
| I2-38 | pass | `make check` from a clean state; the evidence of what did not change is under "Nothing else changed" below |
| I2-39 | pass | `agents/tests/test_inbox_agent_as_it_was.py::test_the_agent_is_sent_what_it_was_sent` |
| I2-40 | pass | `work/tests/test_things.py::test_an_entry_of_the_inboxs_three_commands_names_its_email`, and the three entries in `::test_an_entry_of_every_command_names_what_the_table_states` |
| I2-41 | pass | server: `agents/tests/test_inbox_next_step_api.py::test_a_vendors_standing_in_the_forms_choices`, `agents/tests/test_inbox_by_hand.py::test_a_standing_refuses_nothing_in_the_inbox`; page: "the form shows the chosen vendor's standing as a mark, which warns and blocks nothing" |
| I2-42 | pass | `pages/InvoiceInboxNextStep.test.tsx`: "the page says that what waits has changed after a run that may have changed it, and at no other time"; its sentence on a refusal is held by "every refusal of the ledger's command is said in words, and the form stays as it was filled" |
| I2-43 | pass | `agents/tests/test_inbox_by_hand.py::test_what_the_runner_and_the_form_do_not_let_through`; page: "an email with a bill recorded by hand offers no Approve, and its proposal can be rejected" |
| I2-44 | pass | `agents/tests/test_inbox_by_hand.py::test_the_bill_under_a_key_has_one_reading`, `::test_no_other_code_of_the_piece_reads_a_stored_result` |

## The money path

Every way two bills could come of one email that the spec says is closed, and the test that shows it closed:

- **The same press twice, or a page sent twice.** The same call under the email's key is a replay with the same bill and writes no row (`test_one_email_cannot_lead_to_two_bills`).
- **A second form with another amount, or another person's form.** The same key with another payload, and the same call by another person, each end `key_reuse_mismatch` and leave one bill (same test).
- **Two people at the same moment.** Two real connections, two amounts: the second is still blocked after one second while the first holds the key, then ends `key_reuse_mismatch`; one bill and one entry (`test_two_bills_at_once_from_one_email_leave_one`).
- **The email named a second time.** `email_handling` holds an email once and a bill once, by the database; a second `mark_email_recorded` ends `already_finished` (`test_mark_email_recorded_names_the_bill_whatever_the_emails_status`, `test_the_database_refuses_a_handling_that_is_not_well_formed`).
- **A bill taken from the page.** `mark_email_recorded` takes no bill's id: its payload has no such field, and it names the bill under the key, not the vendor's newest (`test_one_email_cannot_lead_to_two_bills`, `test_mark_email_recorded_names_the_bill_whatever_the_emails_status`).
- **A bill the system actor or an agent recorded under the key's text.** It is no bill of the email: `bills_under_keys` reads a staff member's carried-out call alone (`test_the_bill_under_a_key_has_one_reading`).
- **The runner after a person.** It passes over an email a person finished, and a new one with a bill under its key that it does not name yet (`test_the_runner_takes_up_the_emails_the_one_rule_calls_new`, `test_what_the_runner_and_the_form_do_not_let_through`).
- **Approve on a page drawn after the bill.** An email that is To decide and holds an `unlinked_bill`, or that a person finished, offers **Reject** and no **Approve** ("an email with a bill recorded by hand offers no Approve, and its proposal can be rejected").
- **The form on an email that holds a bill.** It is not offered while a bill stands under the key; **Finish this email** sends the second command alone and never the ledger's again ("when the second request fails the bill stands, and Finish this email sends the second alone").
- **A refusal taken for a bill.** After each refusal of the ledger's command no `mark_email_recorded` is sent, and on the server it would end `no_bill` (`test_every_refusal_of_the_ledgers_command_is_one_the_form_words`, "every refusal of the ledger's command is said in words…").

**The ledger's command is not changed by one character.** `git diff fe54147 HEAD -- server/ledger/commands/ server/ledger/posting.py server/ledger/models.py server/actions/` prints nothing. `test_the_ledgers_command_is_as_it_was` holds the file `server/ledger/commands/record_vendor_invoice.py` to the SHA-256 it had on `fe54147` and its payload to its seven fields, and `test_a_bill_recorded_by_hand_is_the_ledgers_own` holds a bill recorded from an email to one recorded through the command alone, field for field. Only a person carries out one of the three commands (`test_only_a_person_carries_a_command_of_the_inbox_out`). Nothing of an email, a vendor or a reason is set as HTML: the page test draws a note that holds markup and finds it as text, with no element made of it, and holds the source of `InvoiceInbox.tsx` and `InvoiceInboxNextStep.tsx` to no `dangerouslySetInnerHTML` and no `innerHTML`. No code reads an email's text but the one rule of the mark: `test_one_command_asks_the_rule_and_no_other` and `test_no_other_command_imports_the_rule` hold who asks the rule, `test_the_rule_reads_no_proposal` that it reads the stored email alone, and the page test opens the form on an email whose body holds every labelled line and finds every field empty.

**The two orders the spec's Known limits leave open** are under "Not verified".

## Edits to existing tests

Lines are the files' as they stand on this branch. The reasons are rule 4's letters: (a) an answer holds a name more; (b) an email has two states more; (c) the fixture holds a second email, three commands more and two tables more; (d) the agents' app has three commands more; (e) `email_status` takes what a person did as its first value; (f) a row of the inbox can hold a second link; (g) `make check` has one line more; (h) an email that waits offers its next step.

| File | Lines | Reason |
|---|---|---|
| `server/tenancy/tests/test_fence.py` | `:34`, `:59-63` (the comment: 52 commands, the 50th to the 52nd), `:68-69` (52 and 54), `:113-115` (`inbound_email` holds 2), `:162-166` (the two tables, one row each), `:282-291` (the six references) | c |
| `server/world/tests/loading.py` | `:186-189` (the two tables, with no row) | c |
| `server/agents/tests/test_commands.py` | `:41-45` (three rows of the table of roles), `:57-58`, `:61-64`, `:78-83` (ten commands; no control command; `agent_may_execute` false), `:113-115` (the three names), `:538` (company B holds 2 emails) | d, c |
| `server/agents/tests/test_tables.py` | `:100-105` (company A's two emails and one coding), `:203-209` (the statement names the two tables), `:218-220` (the comment) | c |
| `server/ledger/tests/test_document_tables.py` | `:273-277`, `:280-281`, `:284` (two statements name `email_handling`, with their comments) | c |
| `server/ledger/tests/test_database_rules.py` | `:346-348`, `:352` (the statement of ten tables names `email_handling`, with its comment) | c |
| `server/agents/tests/test_api.py` | `:82-83`, `:87`, `:94` (the second email first; `set_aside`), `:109-110`, `:132`, `:134-135` (`possible_duplicates`, empty; the paged order), `:187-193` (`bill_key`, `handling`, `unlinked_bill`, `duplicate_details`), `:270` (7 for 6), `:289-292` (the two ids of company A), `:330-332`, `:336`, `:359`, `:369-370`, `:372`, `:375-381`, `:385-387`, `:393-394`, `:401-402` (the test of `status=waiting`: seven emails, the five groups, the fixture's two), `:512-513`, `:541` (eight emails), `:599` (three values) | a, b, c, e |
| `server/work/tests/test_one_rule.py` | `:57-65` (seven statuses), `:191-193`, `:195`, `:200` (nine emails, the new helper, 9 for 6), `:221-222`, `:238-239`, `:244-246` (the handling's kind), `:383` (three values); and the import lines `:18-20`, `:22-27`, `:29`, `:46-48` for the two new tests at `:471-657` | b, c, e |
| `server/work/tests/support.py` | no line changed; the new helper `emails_a_person_finished` at `:200-234`, with two import lines, `:11` and `:14` | b |
| `server/work/tests/test_things.py` | `:1438-1496` (an entry of each of the three commands, in the test of every command), the import at `:31`, and the new test at `:1799-1933` | d |
| `server/agents/tests/test_runs_api.py` | no line changed; the import at `:26` and the new test at `:533-687` | new |
| `server/agents/tests/test_inbox_commands.py` | no line changed; imports at `:11`, `:15`, `:17` and the new test at `:240-283` | new |
| `web/src/states.test.ts` | `:67-68`, `:211` (61), `:304`, `:317-318` (thirteen pairs), `:384` ("Recorded by hand") | b |
| `web/src/work.test.ts` | `:216-217`, `:229-231`, `:239-240` | b |
| `web/src/commands.test.ts` | `:157-171` (the three rows), `:291` (50), `:325`, `:327`, `:355`, `:386-388` (54 and 108, and the comment) | d |
| `web/src/pages/AuditLog.test.tsx` | `:132-134` (the three phrases), `:279` (55), `:480` (the comment) | d |
| `web/src/words.test.tsx` | `:107`, `:110`, `:158`, `:198` (54), `:241`, `:254` (108), `:257` (`8 + 55`), `:1256`, `:1268-1271` (the new names), `:1301-1382` (the page "the inbox with a finished email open"), `:1862` (its name in the list), `:1886` (12 times of day) | d, a |
| `web/src/pages/InvoiceInbox.test.tsx` | `:51` (`possible_duplicates`), `:88-90`, `:92`, `:94-97` (the four names), `:380-381`, `:866-867`, `:1052-1053` (two choices more), `:1031`, `:1044`, `:1066` (the comments' "seven" and "six") | a, b |
| `web/src/look.test.tsx` | `:699-713` (a helper, `opened`, that gives the email's answer its four names), `:736`, `:766` (`protects=`), `:777`, `:779`, `:802-803` (two choices more), `:905-907` (the two buttons) | a, b, h |
| `web/src/pills.test.tsx` | `:206-207`, `:219`, `:227-228`, `:230-263`, `:280-292`, `:314-315` (seven states, the two new ones with a handling in their answers) | a, b |
| `web/src/pages/AgentRuns.test.tsx` | `:660-663`, `:669-670` (thirteen pairs), `:748` (six rows); the import at `:19` and the new test at `:2060-2208` | b |
| `web/src/api/commands.typecheck.ts` | `:12` (the head comment), `:1155-1203`, `:1240-1243` (two calls for each of the three commands) | d |
| `web/src/styles.test.ts` | the new test at `:2014-2219`, and nothing that was there | new |
| `web/src/closeDeskFiles.test.ts` | `:38`, `:65-66` (the comments), `:73`, `:78`, `:81` (the last five lines; three runs) | g |
| `web/e2e/invoice-inbox.spec.ts` | `:91-94` (`a.row-link`) | f |
| `web/e2e/zz-rows.spec.ts` | `:242-243`, `:245` | f |
| `web/e2e/zz-waits-first.spec.ts` | `:213-216` | f |
| `web/e2e/zz-look.spec.ts` | `:15-17`, `:31`, `:33-38` (the head comment), `:122-125` (four names), `:268-270` (`a.row-link`), `:910`, `:912-916`, `:931-961`, `:1041`, `:1046-1047`, `:1056-1057`, `:1059-1064` (the emails of `40`: seven states, `possible_duplicates`, seven pills and two marks), and the new test at `:1913-2112` | f, a, b |

### Lines outside rule 4's places

| File | Line | What was counted, and why it moved |
|---|---|---|
| `server/work/tests/test_waiting.py` | `:259` | the company's finished invoice emails, `(EMAILS, 3)` for `(EMAILS, 2)`: the fixture sets one email aside. Allowed by the founder's session on 2026-11-29, after a stop. |

No other test that counts the shared fixture's emails, handlings or commands moved, and no test's list of statuses, order or text changed outside rule 4's places.

## Where the spec's lines were found otherwise

1. **The migration's text does not pass the gate as the spec gives it.** `ruff format --check` wants `models.DateTimeField(db_default=django.db.models.functions.datetime.Now()),` on one line, and mypy wants the dictionary of the helper `same_company` annotated: `named: dict[str, Any] = ({} if related_name is None else {"related_name": related_name})`. Both were made; nothing the migration does changed.
2. **`note` is optional in the generated schema.** The spec's part 6 says the payload of `mark_email_set_aside` always holds `note`; the schema Ninja writes for `str | None = None` gives `note?`. The page sends it every time, as null but for `other`.
3. **`server/work/tests/test_waiting.py` counts the fixture's emails**, which the spec did not see: the stop above.
4. **"By name and then id" cannot be shown for associations**: a company's associations have unique names, by the database. The test of the form's choices holds the order by name, and the statement orders by the id after it.
5. **The page asks the email before the list when an email is opened at its own address.** The spec's part 8 names the two readings without an order; the new page test holds what is asked, in the order the page asks.

## Deviations, each one

1. **The migration file was made by a shell command.** Its text was copied out of the spec's lines with `awk`, before I remembered rule 2, which asks for the file tools. The two lines of item 1 above were then changed with the file tools.
2. **Formatters were run on new files.** `uv run ruff format` and `npx biome format --write` were run in their Compose services on files this piece adds, and on no file that existed. Existing files were brought to the formatter's form by hand.
3. **Import lines in existing tests that the spec does not name**: `server/work/tests/support.py:11`, `:14`; `server/agents/tests/test_runs_api.py:26`; `server/agents/tests/test_inbox_commands.py:11`, `:15`, `:17`; `server/work/tests/test_things.py:31`; `server/work/tests/test_one_rule.py:18-29`, `:46-48`; `web/src/pages/AgentRuns.test.tsx:19`. Each serves a new test of that file.
4. **A helper in `web/src/look.test.tsx`**, `opened(item)`, gives the answer for one email its four new names, where the spec lists the lines of each answer.
5. **Three classes the spec does not name**, `bill-fields`, `possible-duplicates` and `handled` (decision log, item 26).
6. **`server/work/tests/test_waiting.py:259`**, with the founder's session's leave. The spec gives the line as `:258`.
7. **Two helper scripts and a copy of the development database** were used while the browser file was written: `var/i2_by_hand.sh` ran the lines of `make check` in its order with a copy of the database, `homeagent_snap`, made before the inbox's browser file, so that the file, which passes once for a database, could be run again. `var/` is not tracked. The gates at the end are `make check` and `make check-prod` themselves.

8. **The statements "before" were counted on the old code in this worktree**: `git checkout fe54147 -- server`, one run of a throwaway test, and `git checkout HEAD -- server`, with the tree committed first. No other checkout was read or run.
9. **The deliberate breaks were made by copies of this session**, as said under "Deliberate breaks". Each restored its break with the file tools or with `git checkout -- <the one file>`.
10. **Break 34 changed a file of `server/actions/` for its length.** Nothing in this piece's own code can refuse an approval, so the break was made in `server/actions/commands/approve_proposal.py` and taken back with `git checkout`; the branch's diff holds no line of that folder.
11. **Breaks 6, 7, 15, 20 and 21 changed the migration for their length**, and the test database was built again for each and again after each was restored.
12. **One more test than the spec lists**, `test_the_ledgers_command_is_as_it_was`, which holds the ledger's command to its digest (decision log, item 34).
13. **After `make check-prod` failed for break 81 its `-prod` stack stayed up**, as the script says it does when it fails. I removed it with the command the script's own comment gives, `docker compose -p homeagent-i2-prod -f docker-compose.prod.yml --profile release --profile e2e down -v`.
14. **`docker compose stop server web`** was run on this worktree's own project while the breaks were made, so that the live server did not load broken code. The gates start from `make down`.

## Statements of the readings

**What holds them in the gate.** `test_the_list_asks_as_often_for_fifty_as_for_two` makes twenty-five pairs of emails, the older of each coded and the newer recorded by hand for a second vendor, and holds a page of two and a page of fifty to the same number of statements, with `association`, `vendor`, `different_invoices`, `email_handling` and `vendor_bill` each read once. `test_a_run_reads_as_its_email_once_a_person_finished_it` holds the runs' list to one statement for the handlings of a page, whatever the number of runs. Both compare two counts made inside themselves.

**The numbers, before and after.** Counted once by a throwaway test, which is not committed: one request through the test client as the accountant, every statement the connection ran, the session's and the fence's own among them. The emails are those `emails_in_every_state` makes, one in each of the five states the agent and two deciders make, beside the fixture's. "Before" is the same test on the server's files of `fe54147`, put in the place of this branch's with `git checkout fe54147 -- server` and taken back with `git checkout HEAD -- server`; "after" is this branch on the same emails, where the fixture holds its second email, set aside; "with what a person did" adds an email recorded by hand, one set aside, a third set aside after it was coded, and a second email of the proposed one's sender and number.

| Reading | Before | After, same emails | After, with what a person did |
|---|---|---|---|
| the list, a page of 2 | 10 | 12 | 11 |
| the list, a page of 50 | 10 | 13 | 14 |
| the list under `status=waiting`, a page of 50 | 10 | 13 | 13 |
| one email, new | 7 | 10 | 10 |
| one email, needing a person | 7 | 10 | 10 |
| one email, to decide | 13 | 16 | 21, with one possible duplicate |
| one email, approved or rejected | 13 | 16 | 16 |
| one email, recorded by hand | | | 11 |
| one email, set aside | | | 10 |
| the runs' list, a page of 2 | 11 | 12 | 12 |
| the runs' list, a page of 50 | 13 | 14 | 14 |
| one run, approved or rejected | 18 | 19 | 19 |
| one run, to decide | 16 | 17 | 17 |
| one run, needing a person | 9 | 10 | 10 |
| one run, set aside | | | 11 |
| one run of the lender questionnaire agent | 12 | 12 | 12 |
| `GET /api/bill-options`, no day | | | 7 |
| `GET /api/bill-options?on=` | | | 8 |

So the list asks at most four statements more than it did, whatever the page's size: the handlings of the page's emails, the candidates for a possible duplicate, the pairs called different, and the bills the handlings name, the last only where a handling of the page names a bill. A page of two and a page of fifty differ in the table only because they hold other emails; on pages that hold the same kinds the test holds them equal. The reading of one email asks three more, and for each possible duplicate about five more, to find the other's status and the bill it led to; the spec's Known limits say that no test bounds that. The runs' list asks one more, for the handlings, and one run one more. The form's choices are three statements of their own, and a fourth for the standings when a day is handed in; the rest are the session's and the fence's.

**They read and write nothing, read no clock, and run inside the fence.** `test_the_readings_read` holds every table's rows and the audit entries as they were after each reading, for emails in every state, and that no reading takes a lock; `test_who_may_read_the_inbox_and_whose` holds each reading to its own company; `test_a_vendors_standing_in_the_forms_choices` hands in a fixed day and holds that the server's own date changes nothing.

## The migration, applied, taken back and applied again

Once, on this worktree's development database, as the owner role (`--database owner`), in the `tools` service, on 2026-11-29. The database held the world `make check` leaves before the inbox's own browser file: three emails, three codings and ten proposals, and no row in either new table.

1. **As it stood**, `0006_inbox_next_step` applied: both tables with row security on and forced, the policy `tenant_isolation` on each, the triggers `…_immutable` and `…_no_truncate` on each, `SELECT` and `INSERT` for `homeagent_app` and nothing else, and their constraints, the unique keys on a handling's email and bill and on a pair, and the checks of kind, reason, note and order among them.
2. **Taken back**, `manage.py migrate agents 0005_close_desk --database owner`: "Unapplying agents.0006_inbox_next_step... OK". Neither table, no policy, no trigger, no grant and no constraint of theirs was left, and the applied migrations of the app ended at `0005_close_desk`.
3. **Applied again**, `manage.py migrate agents --database owner`: "Applying agents.0006_inbox_next_step... OK". The tables, the policies, the triggers, the grants and the constraints read exactly as in step 1, line for line.
4. **The rows beside them.** Every row and column of `inbound_email` (3 rows, 8 columns), `invoice_coding` (3 rows, 15 columns) and `proposal` (10 rows, 11 columns), read as the app role with the company set, had one SHA-256 at all three points.

`manage.py makemigrations --check --dry-run` says "No changes detected".

Taking the migration back drops both tables with every row they hold: it was done here because both were empty. `scripts/check_prod.sh` does the same on the loaded demo, in its own throwaway stack, and compares the three tables' rows value for value (I2-37).

## Nothing else changed (I2-38)

By the branch's own diff against `fe54147`:

- `git diff --stat fe54147 HEAD -- server/actions server/tenancy server/ledger server/vendors server/work/items.py server/work/api.py db server/pyproject.toml server/uv.lock web/package.json web/package-lock.json` names three files and no other: `server/ledger/tests/test_database_rules.py` (6 lines), `server/ledger/tests/test_document_tables.py` (11 lines) and `server/tenancy/tests/test_fence.py` (31 lines), each at the places rule 4 names.
- Of every `migrations/` folder the diff holds one file, new: `server/agents/migrations/0006_inbox_next_step.py`.
- The diff holds no line of `server/agents/model.py`, `grading.py`, `evalrun.py`, `prices.py`, `spend.py`, `record.py`, `files.py`, `tracing.py`, `commands/receive_invoice_email.py`, `commands/log_invoice_coding.py`, `close_api.py` or `tests/support.py`; none of `docs/evals/`, `docs/design/`, `docs/specs/` or `CLAUDE.md`; none of `web/src/App.tsx`, `web/src/shell/`, `idempotency.ts`, `times.tsx`, `today.ts`, `dates.ts`, `money.ts`, `work.ts`, `things.tsx`, `web/src/test/` or `web/vite.config.ts`; and none of a Compose file, a `Dockerfile` or `db/`.
- `server/ledger/commands/record_vendor_invoice.py` has the SHA-256 it had, which `test_the_ledgers_command_is_as_it_was` holds with the seven fields of its payload.

**The lines of the agent's runner that differ**, which the last sentence of I2-39 asks for. `server/agents/invoice.py`: the import of `handling` and of `EmailHandling`; and in `uncoded_email_ids` its docstring, one condition more, `~Exists(EmailHandling.objects.filter(email_id=OuterRef("pk")))`, and its last three lines, which drop the emails `handling.bills_under_keys` names before the limit cuts. `server/agents/management/commands/code_invoice_emails.py`: one sentence of its docstring and one of its `help`. `code_emails`, `build_request`, the checks on an answer, the stand-in and the model client hold no changed line.

The pinned hash of the golden file and every existing test of the agent's model, grading, eval and spend guard passed unchanged in the gate's run of the server's tests.

## Deliberate breaks

All eighty-three of the spec's list were made, one at a time, in the worktree, each seen caught and each restored. Where a break has a server's half and a page's half, both were made, apart. Eighty-one were caught at once by a test their criterion names. Two were not, each in one of its halves, 8 and 47, and one, 5, was caught by the test of one of its two criteria and not of the other; all three got a stronger test, in a new test only, and were made again. Break 81 is caught by `make check-prod` and by no test of `make check`, as the spec says. Breaks 80 and 81 I made myself; the others were made by four copies of this session, two for the server and two for the screens, one of each at a time, so that no two breaks stood in one tree of code at once: the server's tests read nothing a screen's break changes, and the screens' nothing a server's break changes. Each copy kept its table under `var/`, which is not tracked; what follows is those tables, shortened.

**Breaks no test caught at first**, each with what was strengthened, in a new test only:

- **8, the server's half.** With `mark_email_recorded` carried out although no bill stands under the key, I2-4's test passed: it never sent `mark_email_recorded` after a refusal. `test_every_refusal_of_the_ledgers_command_is_one_the_form_words` now sends it as the manager after each refusal and holds `no_bill` and no row of `email_handling`. Broken again, it fails where the call ends `executed`.
- **5, by one of its two criteria.** A bill's id taken from the payload was caught by I2-2's test and not by I2-5's. `test_mark_email_recorded_names_the_bill_whatever_the_emails_status` now holds the payload's fields to `["email_id"]`, and for an email in each state that a call carrying a bill's id is refused as not valid and writes no row. Broken again, it fails.
- **47, the opened email.** With every status taken for one that waits, the row's mark was caught and the opened email's was not, although the test's `fails_when` names it. "an opened email names the other and its bill, and calling two different asks before it sends" now opens an approved, a rejected, a set-aside and a recorded-by-hand email, each with a possible duplicate, and holds each mark to `duplicate-note quiet`. Broken again, it fails.

**Breaks that could not be made as worded**, with the nearest one that was:

- **22**, a handler that reads an email with the fence set aside. Row security is forced on every table a handler could read an email from, and a handler holds no other company's id to set. The nearest break, `references` of `mark_email_set_aside` naming nothing, so that the email is not looked for inside the fence first, was caught: given company B's email the command ends `failed` where `not_found` is held, and the database's same-company key refused the row, so nothing of B changed.
- **16**, a setting aside that writes a row of a ledger table. An update is refused by the app role's grants before any test could see it; made as an insert of a `ledger_account` under a free code, it was caught twice.

**Where the test that caught a break is not the one the criterion's sentence suggests:**

- **65** (`WAITING_KEY` invalidated after a refusal) is caught by "every refusal of the ledger's command is said in words, and the form stays as it was filled", which holds that sentence of I2-42; the test titled for I2-42 makes no refusal and says so in its `no_claim`.
- **50** (a note set as HTML) is caught by "a finished email says what a person did…" and by the source check, not by the test of the form of a setting aside, which does not draw the finished email.
- **8, the page's half**, in its plainest form fails with a TypeError, since the form's card is gone once the page goes on; with `mark_email_recorded` sent and the form left open it fails on the assertion itself.
- **44** with `parseFloat` alone still gives every value right, and is caught by the source test of `amounts.ts`, which is why that test exists; with dollars sent it is caught by the values.
- **18** fails at the test's first line, `agent_may_execute is False`, before the test shows what an agent's call ends as.

No break changed no answer.

The tests are named by their file and their name; `by_hand` is `agents/tests/test_inbox_by_hand.py`, `tables` is `test_inbox_tables.py`, `dup` is `test_inbox_duplicates.py`, `api` is `test_inbox_next_step_api.py`, and `page` is `web/src/pages/InvoiceInboxNextStep.test.tsx`.

| # | The break, as made | Caught by |
|---|---|---|
| 1 | the form's command sent under a key `keyFor` makes | page: "Record bill sends the ledger's command under the email's key…": the key was a UUID |
| 2 | `bill_key` made of the email's source key | by_hand `test_one_email_cannot_lead_to_two_bills` |
| 3 | `mark_email_recorded` names the newest bill of the vendor | the same: the result named the later bill |
| 4 | `bills_under_keys` takes the system actor's call | the same: `executed` where `no_bill` is held |
| 5 | the payload gains `bill_id` | the same; and, once strengthened, `test_mark_email_recorded_names_the_bill_whatever_the_emails_status` |
| 6 | the unique key on a handling's email taken out, model and migration, the test database built again | tables `test_the_database_refuses_a_handling_that_is_not_well_formed`; `test_inbox_real_commit.py::test_one_email_set_aside_twice_at_once_is_finished_once` |
| 7 | the unique key on a handling's bill taken out | tables, the same test |
| 8 | server: an email marked recorded with no bill under its key. Page: `mark_email_recorded` sent after a refusal | by_hand `test_every_refusal_of_the_ledgers_command_is_one_the_form_words`, once strengthened; page: "every refusal of the ledger's command is said in words…" |
| 9 | `not_expense_account` falls to "Could not save. Try again." | page, the same test |
| 10 | `mark_email_recorded` posted before the ledger's command is answered | page: "Record bill sends the ledger's command…" |
| 11 | **Finish this email** sends the ledger's command again | page: "when the second request fails the bill stands…": a second `record_vendor_invoice` |
| 12 | the two buttons left while a bill stands under the key | page: "an opened email offers what its status and the person's role allow" |
| 13 | `not_waiting` switched off | by_hand `test_mark_email_set_aside` |
| 14 | `bill_recorded` switched off | the same |
| 15 | a note with any reason: (a) in the payload's rule, (b) in the database's check | (a) the same; (b) tables `test_the_database_refuses_a_handling_that_is_not_well_formed` |
| 16 | the handler inserts a row of `ledger_account` | by_hand `test_mark_email_set_aside` and `test_nothing_stored_is_changed` |
| 17 | `person(ctx)` not called in a handler | by_hand `test_only_a_person_carries_a_command_of_the_inbox_out`: the system actor's call ended `executed` |
| 18 | `agent_may_execute = True` | the same; `test_commands.py::test_registry_holds_exactly_the_ten_agent_commands` |
| 19 | server: `read_only` among the roles. Page: the buttons drawn for any signed-in person | the same two; page: "an opened email offers…" |
| 20 | `UPDATE` not revoked on `email_handling` | tables `test_the_app_role_holds_select_and_insert_alone`, `test_neither_table_can_be_changed_by_the_app_role` |
| 21 | row security left off `different_invoices` | tables `test_both_tables_stay_inside_their_company`; `tenancy/tests/test_fence.py::test_rls_every_fenced_table`, `::test_cross_company_raw_sql` |
| 22 | `references` names nothing (see above) | tables `test_both_tables_stay_inside_their_company` |
| 23 | `email_status` gives `needs_person` to an email set aside | `work/tests/test_one_rule.py::test_what_a_person_did_comes_first_in_an_emails_status` |
| 24 | `emails_with_status("needs_person")` without "no handling" | the same; `::test_work_and_the_shell_count_an_email_until_a_person_finished_it` |
| 25 | `recorded_by_hand` asked as `approved` | `::test_what_a_person_did_comes_first_in_an_emails_status` |
| 26 | the runner takes up an email set aside | by_hand `test_the_runner_takes_up_the_emails_the_one_rule_calls_new` |
| 27 | the rule compares the sender as written | dup `test_two_emails_are_a_pair_by_the_senders_address_and_the_number`, and two more |
| 28 | the number read from the coding's proposal | dup `test_the_rule_reads_no_proposal` |
| 29 | the label found anywhere in a line | dup `test_the_number_an_email_names`: "Our Invoice number: 7" gave `7` |
| 30 | the numbers compared and not the senders | dup `test_two_emails_are_a_pair_by_the_senders_address_and_the_number`, and two more |
| 31 | `sender_pattern` with each letter for itself alone | dup `test_the_databases_first_reading_is_never_narrower_than_the_rule`, and two more |
| 32 | a pair called different looked up as written | dup `test_two_emails_called_different_name_each_other_no_more`: read from the other email, it was marked again |
| 33 | `not_a_pair` taken out | the same; dup `test_one_command_asks_the_rule_and_no_other` |
| 34 | `approve_proposal` made to refuse an email with a possible duplicate, in `server/actions/commands/approve_proposal.py` for the length of the break only | dup `test_the_mark_refuses_nothing`; `test_one_command_asks_the_rule_and_no_other` |
| 35 | the bill of an approved email read as its vendor's newest | api `test_what_the_inboxs_readings_send` |
| 36 | server: every row sent with no `possible_duplicates`. Page: `RowMarks` taken out of the row | api, the same test; page: "a row of the list names its email's possible duplicates…" |
| 37 | (a) inactive vendors, (b) associations with no ledger, among the choices | api `test_the_forms_choices`, both |
| 38 | the list writes an audit entry | api `test_the_readings_read` |
| 39 | server: the runs' list, then one run, asks the status with no handling. Page: the run drawn as "Needs a person" | `agents/tests/test_runs_api.py::test_a_run_reads_as_its_email_once_a_person_finished_it`; `pages/AgentRuns.test.tsx` "a finished email's run ends with what a person did…" and the list's test |
| 40 | "Recorded by hand" amber, then "Set aside" red | `states.test.ts`, two tests, each half |
| 41 | `mark_emails_different` taken out of the table of phrases | `commands.test.ts`, `words.test.tsx`, `pages/AuditLog.test.tsx` |
| 42 | the form's choices asked when an email is opened | page: three tests, "an opened email offers…" among them |
| 43 | the email's body not drawn while the form is open | page: "the form opens in the place of the list…" |
| 44 | `parseFloat`, then dollars sent | `amounts.test.ts`, the source test, then the values; page: "the amount is sent as whole cents…" |
| 45 | the accounts of every fund offered | page: "the form opens in the place of the list…" |
| 46 | **Record bill** disabled by a possible duplicate | page: "the form shows the mark and the other's bill under its heading…" |
| 47 | a finished email's mark left amber, in the page and then in the style sheet | page: "a row of the list names…", and "an opened email names the other…" once strengthened; `styles.test.ts` |
| 48 | "Needs a person:" left on a finished email | page: "a finished email says what a person did…" |
| 49 | the handling's time cut from its stored text | the same; `words.test.tsx` "the inbox with a finished email open…" |
| 50 | a note set as HTML | the same test of the page, and its source check |
| 51 | the inbox's browser file moved under `web/e2e/` | `inboxFiles.test.ts` |
| 52 | a field started from the body's line, then from the coding's reason | page: "the form opens in the place of the list…", both |
| 53 | a finished run's words written in the page | `pages/AgentRuns.test.tsx`; `states.test.ts` "no page writes a pill's class or a state's words…" |
| 54 | `build_request` gains a line for each email a person finished | `agents/tests/test_inbox_agent_as_it_was.py::test_the_agent_is_sent_what_it_was_sent` |
| 55 | the runner passes over an email nobody has finished | by_hand `test_the_runner_takes_up_the_emails_the_one_rule_calls_new` |
| 56 | `mark_email_set_aside` taken out of `RULES` | `work/tests/test_things.py::test_the_rule_holds_every_command`, and two more |
| 57 | an email that was not read sent on with its target | `work/tests/test_things.py::test_an_entry_of_the_inboxs_three_commands_names_its_email`: a link to company B's email |
| 58 | `mark_emails_different` names the other email | the same; `::test_an_entry_of_every_command_names_what_the_table_states` |
| 59 | the standing told against the server's own date | api `test_a_vendors_standing_in_the_forms_choices` |
| 60 | the standing by a rule of the reading's own | the same |
| 61 | **Record bill** disabled by the vendor's mark, then `vendor_standing` added to the payload | page: "the form shows the chosen vendor's standing as a mark…", both |
| 62 | the choices asked with no day, then with the page's own clock | the same, both |
| 63 | `mark_email_recorded` refuses a vendor not in good standing | by_hand `test_a_standing_refuses_nothing_in_the_inbox`, `test_no_command_module_depends_on_an_api_module_or_a_vendors_record` |
| 64 | `WAITING_KEY` not invalidated after a setting aside | page: "the page says that what waits has changed…" |
| 65 | `WAITING_KEY` invalidated after a refusal | page: "every refusal of the ledger's command is said in words…" |
| 66 | the count still counts an email set aside | `work/tests/test_one_rule.py::test_work_and_the_shell_count_an_email_until_a_person_finished_it`: 6 where 4 is held |
| 67 | the bills' vendors read with a statement of their own | api `test_the_list_asks_as_often_for_fifty_as_for_two`: `vendor` read twice |
| 68 | (a) the reason left on a finished email's row, (b) the bill's amount left off | api `test_what_the_inboxs_readings_send`, both |
| 69 | the mark's link given `row-link`, then the mark put before the subject | page: "a row of the list names…", both |
| 70 | the keyboard's place not set when the form closes | page: "the form opens in the place of the list…", and three more |
| 71 | a run's handling read with one statement for each run | `agents/tests/test_runs_api.py::test_a_run_reads_as_its_email_once_a_person_finished_it`: 20 statements for three runs, 29 for twelve |
| 72 | the runner takes up an email with a bill under its key | by_hand `test_the_runner_takes_up_the_emails_the_one_rule_calls_new`, `test_what_the_runner_and_the_form_do_not_let_through` |
| 73 | **Approve** offered on an email to decide that holds an `unlinked_bill` | page: "an opened email offers…", "an email with a bill recorded by hand offers no Approve…" |
| 74 | `mark_email_set_aside` reads the stored result for itself | by_hand `test_the_bill_under_a_key_has_one_reading`, `test_no_other_code_of_the_piece_reads_a_stored_result` |
| 75 | `unlinked_bill` sent for the system actor's call | the same two |
| 76 | the form left open after `key_reuse_mismatch` on an email that then holds a bill | page: "after no answer and after a key that holds another call…" |
| 77 | `mark_emails_different` sent on the first press | page: "an opened email names the other and its bill…" |
| 78 | the mark says "Likely the same invoice as" | page: three tests of the mark's words |
| 79 | `waits_for_a_person` says yes for an email to decide | by_hand `test_mark_email_set_aside` |
| 80 | `recorded_by_hand` and `set_aside` put before `rejected` in `EmailStatus`, and `make types` run | `work.test.ts` "the generated schema holds the shapes this piece sends": the statuses of `InvoiceEmailOut` were not in the order written out. Before `make types` nothing fails, as the spec says; the gate's own `git diff --exit-code` on the two generated files would stop it as well |
| 81 | `0006` gives `invoice_coding` a column with a default | `make check-prod`, exit 2: the four readings passed, then the step read 15 columns of `invoice_coding` after the migration was taken back and 16 after it was applied again, and the two readings differed. No test of `make check` catches it, as the spec says |
| 82 | a setting aside as a duplicate asks the rule of the mark | dup `test_one_command_asks_the_rule_and_no_other`, `test_no_other_command_imports_the_rule`; by_hand `test_mark_email_set_aside` |
| 83 | server: `mark_email_recorded` refuses an email that is not new or needing a person. Page: **Finish this email** left off a rejected email with an `unlinked_bill` | by_hand `test_mark_email_recorded_names_the_bill_whatever_the_emails_status`; page: "an opened email offers…" |

## The gates

### The gates, on `38deaa5`

From a clean state, with `ANTHROPIC_API_KEY` exported empty and the tree committed (`git status --short` printed nothing), on 2026-11-29, by `var/i2_gates.sh`, which runs the seven lines in order and stops at the first that fails. The commits after `38deaa5` change this file alone.

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | under 1 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 48 |
| `make up` | 0 | 22 |
| `make check` | 0 | 1,469 |
| `make check-prod` | 0 | 216 |
| `make down` | 0 | 4 |

- `server tests: 2374 collected, 2343 passed side by side, 31 passed one after another`, with 4 workers. `main` has 2,326: this piece adds 48. No test failed side by side, and none was run again.
- Vitest: 799 passed in 48 files. `main` has 775 in 45: this piece adds 24 tests and three files.
- Playwright: 77 passed in `web/e2e/` (`main`: 76), 1 in `web/e2e-close/`, 1 in `web/e2e-inbox/`.
- Seventy-one photographs in `var/look/`: sixty-nine by `zz-look.spec.ts` (`main`: sixty-five) and the close desk's two.
- `make check-prod`: the reading of the database printed the inbox as wanted, `[('demo:1', 'proposed'), ('demo:2', 'needs_person'), ('demo:3', 'needs_person')]`, the one pair `[('demo:1', 'demo:2')]`, and 0 and 0 for the two tables; "Unapplying agents.0006_inbox_next_step... OK"; the three tables read as 3 rows of 8 columns, 3 of 15 and 11 of 11; "Applying agents.0006_inbox_next_step... OK"; the same again; "check_prod: the emails, the codings and the proposals read the same before and after the migration"; then the probe, and the browser's sign-in, 1 passed.
- Ruff did not fail on its cache after `git clean`, and no container was killed.
- After the last line the stack is down: `docker ps -a` lists no container of `homeagent-i2` or `homeagent-i2-prod`. The tree is clean.

In these gates' photographs `70` holds the three counts beside the side links, as `68`, `69` and `71` do.

### The first gates, on `f63b5b3`

From a clean state, with `ANTHROPIC_API_KEY` exported empty and the tree committed, on 2026-11-29, by `var/i2_gates.sh`, which runs the seven lines in order and stops at the first that fails:

| Step | Exit | Seconds |
|---|---|---|
| `make down` | 0 | 1 |
| `git clean -Xdf -- server web` | 0 | under 1 |
| `docker compose --profile tools build --no-cache` | 0 | 47 |
| `make up` | 0 | 19 |
| `make check` | 0 | 1,432 |
| `make check-prod` | 0 | 216 |
| `make down` | 0 | 4 |

`server tests: 2374 collected, 2343 passed side by side, 31 passed one after another`. Vitest: 799 passed in 48 files. Playwright: 77 passed in `web/e2e/`, 1 in `web/e2e-close/`, 1 in `web/e2e-inbox/`. Seventy-one photographs in `var/look/`. `make check-prod` printed the four readings as wanted, took the agents' app back and forward, read `{'inbound_email': (3, 8), 'invoice_coding': (3, 15), 'proposal': (11, 11)}` both times and said "the emails, the codings and the proposals read the same before and after the migration". Ruff did not fail on its cache.

**What these gates showed that the run before them had not.** Photograph `70` was taken before the three counts beside the side links had arrived, so its side navigation held no count, where the same photograph of the run before held all three. Nothing failed: no test compares pictures. The other photographs of `zz-look.spec.ts` that show the counts wait for them, and the new test did not. It now does, before each of its four photographs (`6b1d686`), and the gates were run again from the first.

**Before the gates**, while the browser file was written, the lines of `make check` were run by hand in its order (`var/i2_by_hand.sh`), on `7ffe8ae`: `server tests: 2373 collected, 2342 passed side by side, 31 passed one after another`; Vitest 799 passed in 48 files; of the 77 browser tests of `web/e2e/` 75 passed and two failed, the new test of the photographs and the last test, which counts them. The new test looked for a field of the form by its label's exact text, which holds the choices of a list as well; nothing of the product was at fault. With the field found by its role and its name (`385672d`) the file passed, 18 of 18, and then the close desk's file and the inbox's own file passed, each on its first run.

## The photographs

Seventy-one files in `var/look/`: sixty-nine by `web/e2e/zz-look.spec.ts`, `01` to `27` and `30` to `71`, thirteen of them on a telephone, and `28` and `29` by the close desk's file. I looked at `68` to `71` and at the five whose first sight changed, `13`, `40`, `52`, `55` and `57`. What follows is what I saw in the photographs of the run before the gates; I looked at `68` and `70` again after the first gates and at `69` and `70` after the last, and they show the same, but for the side counts of `70`, which "The gates" tells.

- **`68-inbox-record-form`.** The email stands left in its card, the form right in a card of its own, the list gone. The pane holds the amber mark, "Possible duplicate. Same sender and same invoice number as Invoice DEMO-0001, received Mar 10, 2025, Approved. It led to a bill: Gonzalez, King and Dodson · DEMO-0001 · 1,250.00, Taylor Homeowners Association.", and the button "These are different invoices"; the form holds the same mark under its heading. All eight fields are empty, the keyboard's ring is on **Association**, and **Record bill** and **Cancel** stand at the foot, the first cut by the window's lower edge at 960px.
- **`69-inbox-set-aside`.** The third email, with no mark. Under "Needs a person: the sender is not a vendor on file" the form of a setting aside stands where the two buttons stood: **Reason** with "Not an invoice" chosen and the ring on it, then **Set this email aside** and **Cancel**. The list beside it holds the mark of the other email, on amber, in the subject's column; the list's card is as wide as it was.
- **`70-inbox-finished`.** Seven rows, one of each state. The email recorded by hand is open: the green pill "Recorded by hand", the heading "What a person did", "Recorded by hand by manager1@example.com · Mar 16, 2025, 11:20 AM PDT", the bill's seven names and values in a plain list with no ticks, and the link "Bills of Alder Homeowners Association". In the list the mark of the email to decide is on amber and the mark of the rejected one is quiet, grey words on the row's own ground.
- **`71-inbox-record-small`.** At 390 by 844 the form fills the width under its email, nothing is wider than the window, and "No tax form on file" stands on the amber pill under the vendor chosen, Benjamin, Tucker and Moore. The fields have one height.
- **`13-invoice-inbox`.** The approved email open. Its mark is quiet, with "These are different invoices" under it, and the two rows of `DEMO-0001` each hold their mark, the waiting one on amber.
- **`40-inbox-states`.** Seven pills: New blue, To decide and Needs a person amber, Approved and Recorded by hand green, Rejected and Set aside grey. The row recorded by hand holds its association, vendor and amount. Two marks, one amber and one quiet. The table stays inside its card.
- **`52-inbox-list-alone`** and **`57-inbox-rows`.** The mark stands under the subject and the reason and widens nothing: the column **Status** is in view at 1440px.
- **`55-inbox-email-small`.** The email on a telephone is as it was to the fold; the two buttons stand below it.

One thing I would look at again by eye: in `13` and `69` the list beside an open pane is narrow, so a mark there breaks over six lines. Nothing is cut and nothing widens; the same column held the reason alone before.

## Not verified

**The two orders in which one email can still lead to two bills**, which the spec's Known limits leave open. No test closes either, and nothing in this piece refuses them but the ledger's key on a vendor's invoice number:

1. **An approval sent around the page, after a bill was recorded by hand.** The agent's proposal of the email waits, and a person records the email's bill by hand. An approval of that proposal is then sent through the API, or from a page that was drawn before the bill was recorded and still shows **Approve**. `approve_proposal` is the action layer's, is not changed, and is carried out.
2. **A form drawn while the email was new, sent after the email was approved.** A person opens the form on a new email. The agent then codes the email and another person approves that coding, which records a bill. The first person's form is still open and sends: `record_vendor_invoice` is carried out under the email's key, which is free, and `mark_email_recorded` after it, which asks nothing of the email's status.

In both, a second bill of the same vendor and the same number ends `duplicate`; where the agent's vendor or number is not what the person typed, both bills are recorded.

Also not verified:

- **No model was called, and no set of the golden file was run.** The agent is held to a fixture set with canned replies (I2-39). That the three sets of 500 would be sent the same follows from the code that builds a request, which is not changed, and was not measured.
- **No hosted copy was touched.** Line 15 of the walk in `docs/hosting/railway.md` was written from the page's tests and from `make check-prod` on this laptop, and is to be checked after the first release that carries this piece. That a release adds two empty tables and changes no row is shown on the script's own stack alone.
- **`make check-years` was not run.** No file of `server/world/`, no oracle, no verify command and no command of the ledger changed.
- **`make check JOBS=1` was not run.** The gate ran with its default of 4 workers.
- **The look was judged by me, from the photographs, in Chromium, at two sizes of window.** No other browser was opened, and the inbox is not designed for paper: no test opens the form under print media.
- **The statements of one email grow with its possible duplicates**, about five for each. No test bounds that, as the spec says, and nothing was measured on a company with a mailbox of years: the first reading for a page is one statement, whose cost on many thousands of emails of one sender was not measured.
- **The first reading's regular expression was held against PostgreSQL 18 as the gate builds it**, in the test database's collation. Another collation or version was not tried; the rule itself does not depend on either.
- **`key_reuse_mismatch` where the key holds a call that is no bill** is shown in the page test with a stubbed answer; no browser test makes such a call.
- **A second person finishing an email at the same moment as the first** is shown for two settings aside (I2-3). One setting aside and one recording at once, which the Known limits accept, was not run in two real connections.

## Proposed text for `CLAUDE.md`

The build did not change `CLAUDE.md`. For the commit that records the merge, fitted to the file as `main` has it at `fe54147`:

**The paragraph of the specs**, a sentence more, after the one on the board's monthly list: "A next step in the inbox is `docs/specs/i2-a-next-step-in-the-inbox.md`: a person records the bill of an email by hand, through the ledger's own command, or sets the email aside, two emails of one sender and one invoice number are marked as possible duplicates until a person calls them different, and the form shows the chosen vendor's standing."

**A new section, "Inbox rules"**, after "Monthly list rules":

1. A bill a person records from an email is the ledger's own command, `record_vendor_invoice`, as it is, as that person, under the key `bill_key` of `server/agents/handling.py` gives that email, which the email's reading sends to the page. One key holds one bill, so one email leads to at most one bill by hand. Whoever changes the key's form changes it there and nowhere else. The command gains no field for the inbox: a payload is hashed with every field, so a new one would change the hash of every earlier call. A test holds the command's file to its digest; whoever changes the command by a later spec brings the digest to the change and says so.
2. What a person did with an email is a row of `email_handling`, written by `mark_email_recorded` or `mark_email_set_aside` and never changed or deleted. An email is finished once. `mark_email_recorded` names the bill that stands under the email's key and takes none from a page. The bill under an email's key has one reading, `bills_under_keys` of `server/agents/handling.py`: a call of `record_vendor_invoice` that a staff member carried out, and no other. Whoever needs that bill asks there. An email that holds such a bill and no handling offers **Finish this email**, whatever its status, so that a bill a person recorded can always be named by its email.
3. Only a person finishes an email or calls two emails different. The three commands set `agent_may_execute` to false and take a staff member alone, by `person` of `server/agents/handling.py`, which each handler calls first: an agent may propose one and no more, whatever level is set, the system actor is refused, and no runner proposes one.
4. The mark of a possible duplicate has one rule, `server/agents/duplicates.py`, which is code and exact: the stored sender's address and the stored body's line "Invoice number:", and nothing a model said. The mark warns and links and refuses nothing, and its words say what matched and never that two emails are one invoice. One command asks the rule, `mark_emails_different`, to refuse a pair the rule does not mark; no other command reads it, and the ledger's command never does: the ledger's key on a vendor's invoice number is the only thing that refuses a second bill. A pair a person called different is never marked again, and the page asks before it sends that. The statement that finds the candidates for a page may read more emails than the rule marks and never fewer: whoever changes it keeps it so, and a test holds it on senders and numbers written oddly.
5. An email's text is data. It is stored and shown as text, and beside the stand-in the one rule of the mark is the only code that reads it. What that rule reads is stored nowhere else and sent on to nothing: it gives the marks of the readings and a yes or a no to `mark_emails_different`. Nothing else of an email's text reaches a command but what a person typed into the form.
6. The runner takes up the emails the one rule calls new, and passes over an email a person finished and one whose bill a person recorded by hand. A page that is drawn after a bill was recorded by hand offers no **Approve** on that email. One email can still lead to two bills where the agent coded it while a person's form or page stood open, and only the ledger's key on a vendor's invoice number then refuses: the spec's known limits say both orders. Nothing else of the agent came with the inbox's next step: what it is sent and what it proposes for an email nobody has finished are as they were, and a test holds the requests of a run to that. The form that records a bill starts empty: no code fills a field from an email's text or from a coding.
7. The form shows the chosen vendor's standing as a mark beside the vendor, by the one rule of `server/vendors/standing.py`, on the day the page hands in with `on`. It warns and blocks nothing: no button is disabled for it, the payload holds no field for it, and no command of the inbox reads a vendor's record.
8. The browser files under `web/e2e/` meet an inbox whose two emails need a person. The file that finishes them stands in `web/e2e-inbox/` and runs after every other; a test holds it there. A browser file finds a field of the form by its role and its name: the text of a label holds the choices of its list as well.
9. A table that references an email or a bill is named in every statement of a test that truncates that email or that bill as the owner to reach a trigger, in `server/agents/tests/test_tables.py`, `server/ledger/tests/test_document_tables.py` and `server/ledger/tests/test_database_rules.py`: PostgreSQL refuses a referenced table before it asks a trigger.
10. Taking the inbox's migration back drops both of its tables with every row they hold, which the triggers do not stop. It is done on the throwaway stack of `scripts/check_prod.sh` alone, as the owner, and never on a hosted copy: a copy is rolled back by reverting the code, and keeps the tables.

**Work rule 2**, a sentence more: "An email's status puts what a person did with it first: `recorded_by_hand` or `set_aside`, by its row of `email_handling`. Whether an email led to a bill is `bill_of_email` of `server/agents/handling.py`."

**Look rule 13**, a sentence more: "A row of the inbox whose email a person recorded by hand holds that bill's association, vendor and amount."

**The row `make check`**: in its first sentence, after "then `scripts/check_close_desk_closed.sh`", ", then the inbox's own browser file, alone"; "photograph sixty-nine screens" for "photograph sixty-five screens", with the fourteen files named `zz-…` as they are; after the sentence on the eighth script, "Last, the inbox's own file, `web/e2e-inbox/inbox-by-hand.spec.ts`, run by `web/playwright.inbox.config.ts`: as a manager it reads the two emails of one sender and one invoice number marked as possible duplicates of each other, sets the one that needs a person aside, records the bill of the third by hand on a form that starts empty beside the email's text and shows the chosen vendor's standing, and finds the email finished, the bill in the books once and the three commands in the Audit log."; and in "The stack is left running with", after "the one recorded from the inbox", ", one more that a manager recorded by hand from the inbox, whose three emails are finished: one approved, one recorded by hand and one set aside".

**The row `make check-prod`**: after the sentence on the proposals that wait, "and that the inbox holds its three emails, one proposed and two that need a person, the first two marked as possible duplicates of each other, with nothing a person did to them"; and after the sentence on what the database is read for, "and last, as the owner, takes the agents' app back to `0005_close_desk` and forward again on the loaded demo, whose emails, codings and proposals must read the same before and after; taking it back drops the inbox's two tables with their rows, so this is done on the script's own stack and never on a hosted copy".

**Hosting rule 4**, a sentence more: "A piece whose new data is made only by a person's presses in a browser file adds no step: the demo leaves those presses to its visitors."

**The row `make test`**, where it says how many tests there are, if `main` then states a number: this branch's gate counted the numbers under "The gates".

## Merged

Merged into `main` on 2026-11-29 as the merge of `d28097b`, by the founder's session, on the user's word that each new piece is merged as it passes the founder's session's checks. `d28097b` stands on `main` at `fe54147`, which held this piece's spec and nothing after it: the merge adds nothing to it.

**Settled by the founder's session, of what the build left to decide:** the one line outside rule 4's places, `server/work/tests/test_waiting.py:259`, stands, and the spec's rule 4 now names it; the one test more than the spec lists, which holds the ledger's command to its digest, stands, and inbox rule 1 says who brings the digest to a later change; the three classes the spec does not name stand; `note` is optional in the generated schema and the page sends it every time; the wait for the side links' counts before each of the four new photographs stands. Two things the build did are not to be done again, and the briefs of the pieces after this one say so: a file of `server/actions/` was changed for the length of a deliberate break and restored, and the migration was first written by a shell command. The branch's diff holds no line of `server/actions/`, and the migration is the spec's but for the two lines the formatter and the type checker asked for.

**The founder's session's own checks, on `d28097b`:**

- Fifty-two breaks, one at a time, each restored. Fifty-one were caught. One changed nothing a person can see or send, and no test caught it: an account left chosen in the page's memory when the association changes. The fund is emptied then, so the list of accounts is empty and the field shows nothing, choosing a fund empties the account, and a required field that shows nothing sends nothing. The spec asks that Fund hold the chosen association's funds and narrow Account, and the break made in its place, the funds of every association offered, was caught. Twenty-eight through the server's tests: a bill the system recorded under an email's key counted as recorded by hand; the key of an email's bill given another form; an email whose proposal waits set aside; an agent allowed to set an email aside; a finished email not refused as finished; an email with a bill under its key set aside; a note taken with a reason that is not "other"; any two emails called different; a pair stored in the order it was named; the label of the number read in any letters; the sender compared as written; two senders with one number taken for a pair; a pair called different still marked; the possible duplicates newest first; the first reading missing a sender written in capitals; a coded email a person finished keeping the coding's status; a finished email with no coding listed as new; a finished email's row keeping the agent's reason; a bill the email names sent as not named too; a possible duplicate's bill not sent; the runner taking up an email a person finished, and one with a bill under its key; the runner's limit counting the emails it drops; a run's last step naming the other thing a person did; the form offering an inactive vendor, and an account that is no expense; a command of the piece with no rule for its thing; an approved email said to have led to no bill. Two through the migration, the test database made again for each: a pair taken in either order, and the app role keeping `UPDATE` and `DELETE` on the two tables. Twenty-one through the screens' tests: an amount of nothing read; an amount larger than a bill may be read; whole dollars read as a tenth; the bill sent under a key the page made; a refused bill followed by the second command; the funds of every association offered; "These are different invoices" sent on the first press; the mark saying "Duplicate"; a finished row's mark not quiet; a bill the email does not name closing the form as recorded; a reader who may not offered the button; a held key not fetching the email again; the few words of "Other" not shown; a reason with other words; the form opening with a field filled from the email; the form left open over a bill under the key; Approve offered beside a bill recorded by hand; an email to decide offered the next step; the list left standing while the form is open; "Recorded by hand" on amber; and a person's step of a run said to propose.
- The gate from a clean state, with `ANTHROPIC_API_KEY` exported empty: `make check` exit 0 in 1407 seconds. `server tests: 2374 collected, 2343 passed side by side, 31 passed one after another`; 799 Vitest in 48 files; 77 Playwright, then 1 for the close desk and 1 for the inbox; 71 photographs; the tree unchanged after it.
- `make check-prod`: exit 0 in 211 seconds on the branch, with the four readings of the inbox and the step that takes the agents' migration back and applies it again, and again on `main` after the merge, before the push.
- The diff was read against the spec's closed lists. Under `server/actions/`, `server/tenancy/`, `server/ledger/`, `server/vendors/`, `server/packets/`, `server/portal/`, `server/documents/` and `db/` three files are changed and no other, each a test at the places rule 4 names: `server/tenancy/tests/test_fence.py`, `server/ledger/tests/test_database_rules.py` and `server/ledger/tests/test_document_tables.py`. One migration is new, `server/agents/migrations/0006_inbox_next_step.py`, and none is changed. No line of a package file, a Compose file, a `Dockerfile`, the shell, `App.tsx`, a spec, `docs/evals/` or `CLAUDE.md` is changed. No test is skipped, none is taken out, one is renamed for its count, and no check is silenced. The lines the build took out of existing tests were read one by one: each is a count, a list or a comment brought to what the piece adds, and none loosens what was held.
- The server's code was read whole: the three commands, `handling.py`, `duplicates.py`, the migration, the runner's one function, and what the readings gained. `record_vendor_invoice` is not in the diff.
- The photographs were looked at; what was seen is said below.

**The photographs `68` to `71`, as the founder's session saw them in its own gate's run.** `68`: the email in its card on the left with its amber mark and the button "These are different invoices", the form in a card of its own on the right with the same mark under its heading, eight empty fields, the keyboard's ring on **Association**, and the list gone; at 960px of height **Record bill** stands at the window's lower edge. `69`: the list beside the email, the mark of the other email on amber under its subject and its reason, the table no wider than its card, and in the pane the form of a setting aside, **Reason** at "Not an invoice" with the ring on it, where the two buttons stood; the three counts stand beside their side links. `70`: seven rows, the email recorded by hand open with its green pill, "What a person did", who and when in the reader's zone, the bill's seven values in a plain list and the link to the association's bills; a waiting email's mark is on amber and a finished one's is quiet. `71`: at 390 wide the form stands alone to the window's width, "No tax form on file" on amber under the vendor chosen, and nothing is wider than the window.

**Recorded with this merge:** `CLAUDE.md` takes the proposed text: the spec's sentence, a section "Inbox rules" of ten, a sentence more in work rule 2, in look rule 13 and in hosting rule 4, and in the rows of `make check` and `make check-prod` the inbox's own browser file, sixty-nine photographs, what the stack is left with, the four readings and the migration's step. The look spec takes the five amendments of this piece's spec, at seven places, and the spec's rule 4 the line of `test_waiting.py`.

**What stays open:** the two orders in which one email can still lead to two bills, which the spec's known limits accept and "Not verified" above writes out; the statements of one email grow with its possible duplicates and nothing bounds them; nothing was measured on a large mailbox; line 15 of the walk in `docs/hosting/railway.md` is to be read on the hosted copy after its first release with this piece; and beside an open pane the list is narrow, so a mark there breaks over several lines.

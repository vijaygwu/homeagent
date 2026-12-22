# 0025: Choices made while building M4 agent 1, invoice intake and coding

Date: 2026-11-26
Decided by: the implementing agent, inside the room `docs/specs/m4-1-invoice-agent.md` leaves. The founder's session checked the branch on its own on 2026-11-26 (the record is in `docs/progress/m1.md`), and the founder had it merged that day with items 8 and 11 and the appended styles accepted as they stand; the other items were not put to the founder one by one. Items 1 to 12 are the ones to look at first: each is a place where the spec, the merged code or the installed SDK did not fit, or a change to something an earlier piece built.

## Decision

Each item is a place where the spec is silent, or where the spec and what it is built on did not fit, and the intent was clear enough to choose. No item changes an expected value of the golden set: the file for seed 1 at full scale had both hashes and every count of the spec on its first build.

### Where the spec, the merged code and the SDK did not fit

1. **The SDK is `anthropic` 2.14.0, pinned as `anthropic>=2,<3`.** On 2026-11-26 the package index named 2.14.0 as the newest release, uploaded 2026-11-24. It sends API version `2026-10-21` and is built on `httpx2`. The lock file gained twelve packages, all its own dependencies, and changed no existing one. Every SDK call was written from the installed package's source: `messages.parse` with a Pydantic model as `output_format`, `output_config` for the effort, the client's `timeout`, `max_retries` and `http_client`, the typed errors, and the event hooks of the `httpx2` client.
2. **`httpx2` is imported directly and is not declared.** The adapter needs it for the type of a transport and of a request, and the tests for a transport that answers from canned replies. It is the SDK's own HTTP library and is locked with it. Declaring it in `pyproject.toml` would be a second dependency, which the spec rules out. `pydantic` has been imported the same way since M0, undeclared, as a dependency of Django Ninja. If the founder prefers a declared `httpx2>=2,<3`, it is one line.
3. **The key goes out as `Authorization: Bearer`,** which is how this SDK major sends `ANTHROPIC_API_KEY`, not as `x-api-key`. A1-11's test asserts that every request carried the marker there, so the marker really was in play.
4. **A request is reserved in an `httpx2` request hook and settled in a response hook.** The spec asks for "the number of bytes of the request body exactly as it will be sent". The request hook is the last point before the wire, and it holds exactly those bytes. A hook that raises sends nothing. The SDK raises its connection error `from` whatever a hook raised, so the adapter looks for the guard's own error behind it and raises that. The hooks refuse anything but a POST to `/v1/messages` that names its model and its `max_tokens`, which is also what keeps a batch call from ever getting out.
5. **The usage and the stop reason are read from the reply's own JSON, in the hook.** The SDK's parse helper raises a Pydantic validation error when the reply's text is not an answer of the schema, and the message, with its usage and its stop reason, is lost with it. So the hook reads both before the SDK does. That is how a reply cut off for length is told from a refusal and from a reply that does not parse, and how every reply is settled, parsed or not.
6. **A reply that arrived and whose usage cannot be read is recorded as `failed`,** so its reservation stays as spent, and the email is coded `unparsed`. The spec names two endings of an attempt and does not name this one. The bill is unknown, which is what `failed` means.
7. **A reply billed above its reservation stops the run at once, and that email is left uncoded.** The `settled` line is written first and is itself the halt; then the guard raises. The spec says the guard makes no further call and the command exits 1. Raising there is what makes the command exit 1 also when the reply was the run's last. One paid answer is thrown away, in a state only the founder can clear.
8. **Playwright runs with one worker.** `web/e2e/bills.spec.ts` requires an exact number of bills of `assoc-001` to offer Approve, and A1-20 has the inbox test approve a coding, which records one more open bill of `assoc-001`. Run side by side, as Playwright runs files by default, the count would depend on which got there first. With `workers: 1` in `web/playwright.config.ts` the files run in the order of their names, so the bills test is done before the inbox test starts. No existing test changed. The alternative was to loosen the bills test's count, which the brief forbids.
9. **Under `HA_TESTING` the agent's files are handed in, and a fixture run writes its record lines there.** A1-15a has runs on a fixture golden file write `measurement`, `rerun` and `inspected` lines; A1-17a has a fixture run write no line to `docs/evals/invoice-agent-runs.jsonl`. Both hold when "the tracked record" means the file in the repository: `agents/files.py` names the five files, and under `HA_TESTING` they cannot be reached at all unless a test hands in its own with `use_files`. A1-17a's test compares the repository's file before and after a fixture run on `test`.
10. **`--finalize` and `show_invoice_eval_failures` take `--dir`.** Both read the golden file, and the spec's examples give them a run id alone. `--dir` defaults to `var/world/seed-1-full`, the world `make check` builds and the only one the pinned file belongs to. Under `HA_TESTING` both also take `--golden`.
11. **Tests of existing code that changed, beyond what the spec's table names word for word.** `CompanyData` gained `email_id`, as children 6 and 7 added their ids. `actions/tests/world.py` gained a valid payload for `log_invoice_coding`, because `test_agent_cannot_call_control_commands` asks one of every control command. `test_control_commands_are_the_five_named` is now `..._six_named`, since its name held the count. Each is listed in `docs/progress/m1.md`.
12. **A NUL character in an email makes `execute()` raise.** Found while testing, not changed: the audit entry of every call keeps the payload as JSON, and PostgreSQL's `jsonb` cannot hold `\u0000`. This is so for every command of the project, and over HTTP it is a 500 with nothing recorded. `server/actions/` is not this piece's to change. A validator on the email's fields would not help, because the refused payload is itself written to the audit log. **Mended on 2026-12-22:** such a call is refused as `rejected_invalid`, `validation_error`, with one audit entry (`docs/decision-logs/0089-a-nul-character-is-refused.md`).

### Tables and commands

13. **Names.** Unique keys `inbound_email_company_source_key_uniq` and `invoice_coding_email_uniq`; checks `<table>_<column>_check`, with `invoice_coding_proposal_check`, `invoice_coding_reason_check` and `invoice_coding_coded_check` for the three rules of A1-7; triggers `<table>_immutable` and `<table>_no_truncate` on a function of this app's own, `agents_append_only()`.
14. **Checks the column rules imply,** written in SQL as the ledger writes its own: each length in characters, a reason of 1 to 500 characters, the four token counts zero or more, and a model id and a prompt version of 1 to 200 characters.
15. **Every reference is `PROTECT`.** No existing test deletes an agent, a proposal or an email through the ORM.
16. **`log_invoice_coding` checks its own fields too.** A payload whose proposal, reason and disposition do not go with its outcome ends `validation_error`, with `disposition_not_of_outcome`, `proposal_not_of_outcome` or `reason_not_of_outcome` at `payload`. The database refuses the same rows for anyone who writes around the command.
17. **A second coding of one email ends `already_coded`,** decided by a read. Two codings that overlap are stopped by the unique key, and the second ends `duplicate`. The runner treats both as "another run coded it meanwhile", rolls back its own proposal and passes the email over.
18. **`log_invoice_coding` has an HTTP operation,** as every registered command has. Every staff role gets 403 from it.

### The model, the request and the stand-in

19. **The shape of the prompt.** Four system blocks: the instructions, then each list between a pair of tags, one JSON object per line with its keys in a fixed order. The user message is the email between `<untrusted_email>` tags, with `From:`, `Subject:` and `Received:` lines above the body.
20. **The instructions say which account an invoice goes to: `expense_` and the vendor's trade.** It is the company's own rule, the one the replay codes every invoice by, and the instructions say so in so many words. The alternative, letting the model choose an account from the description, would be graded against that same rule.
21. **The five-minute cache, and never the one-hour one.** A write to the one-hour cache costs 8 dollars a million tokens, above the 5 the guard prices every byte at. The price table's comment says so.
22. **No fallback model, no thinking parameter, effort `medium`.** Decision 17 of log 0021 rules out a fallback. Thinking is left out of the request, which on this model means adaptive.
23. **Waiting between two attempts.** 5 seconds before the second attempt and 30 before the third, or as long as the API's `retry-after` header asks, up to 90. The spec gives no wait. With none, three rate limits in a row would leave an email uncoded within a second, and six such emails fail a measurement.
24. **Every 4xx answer but 429 stops the run,** not only a bad request and an authentication error: a permission error, a model that is not found and a request that is too large would all end the same way for the next email.
25. **The stand-in reads the plain form and nothing else:** ten lines, the three labelled lines, a blank line, the description, a blank line, the amount, a blank line and two closing lines. An email with one line more, such as a planted order, needs a person.
26. **A test hands a transport to a command through `agents.model.testing_transport`,** which is read only under `HA_TESTING`. With none set there, building the real model fails.

### The runner

27. **The reason of a blocked proposal** is the outcome, with the error code in brackets when it says more: `blocked_off`, `denied_permission (forbidden)`.
28. **"The level is `auto`"** means any `autonomy_setting` row of `record_vendor_invoice` at `auto`, the company's or any association's, whichever association the email turns out to be for.
29. **Order for one email:** the agent, the level, the email, and then whether it already has a coding. A run over emails that are all coded still stops while the level is `auto`.
30. **Idempotency keys:** `invoice-agent:<email id>` for the proposal, as the spec says; `invoice-agent:log:<email id>` for the log; `invoice-agent:create_agent` for the agent.
31. **`code_emails` takes four more arguments, by keyword:** what a call is for in the spend ledger, a function to call as each email is done, the wait between attempts, and the instructions.

### The spend guard

32. **The ledger's lines.** `reserved` holds the attempt, the amount, the time, the model, the bytes, `max_tokens` and what the call is for; `settled` the cost, the four counts and the reserved bytes; `failed` the HTTP status; `cleared` the reason; `opening` the amount already spent. An attempt's id is a random UUID.
33. **What counts as damage.** A file that does not end with a line feed, a line that is not JSON, and a line that does not follow from the lines before it: a kind that is none of the five, a settlement of an attempt that was never reserved or has ended already, a count below zero.
34. **A command checks for a halt and for an open attempt before it marks anything,** as well as before every attempt. Otherwise a run on a set of 500 started within 15 minutes of a timeout would spend the set and then make no call.
35. **An attempt that takes what is spent and reserved to exactly nine tenths of the limit is made.** "Would pass" is read as "would be more than".
36. **A run's own limit counts each of its attempts at its cost once settled,** and at its reservation until then.

### The eval

37. **A run's id is its start in UTC to the microsecond,** `YYYYMMDDTHHMMSSffffffZ`.
38. **The record's lines.** An opening line has `event: opened` and also the golden file's hash; a closing line `event: closed`, the counts, `passed`, the tokens, the cost and whether `--finalize` wrote it; a `tuning` line also names its run. `docs/evals/invoice-agent.md` is written again from the record each time a line is added, so the two cannot drift.
39. **A run that stops does not close itself.** A timeout, a refused attempt or a halt ends the command with exit 1 and a line that names `--finalize`. Only a run that reached the end of its set writes its own closing line.
40. **The rule for opening `holdout-a` and `holdout-b` is asked of every live run on them,** a rerun included. A rerun can only follow a measurement, which the rule already let through.
41. **`show_invoice_eval_failures` on a run that wrote an opening line needs that run closed as failed.** A run on `dev` is shown with no line added. Each case is printed as one JSON line, the case and what the run made of it.
42. **A result's `answer` is read back from the proposal,** with world keys in place of ids and the role in place of the account: what a person would be asked to approve, not what the model said.
43. **The plan's own measure** is stored with each result, so `--finalize` reports it without the database.
44. **`build_invoice_golden_set` always holds the file to the pinned hashes,** so it exits 1 for every world but seed 1 at full scale. It prints both hashes and the counts first.
45. **A date in words has no leading zero on the day:** `March 8, 2026` and `8 Mar 2026`. The spec's examples do not show a one-digit day. The hashes settled it.
46. **`make eval-invoice-agent` takes an optional `MODEL=`.**

### Reading and the page

47. **The list reads the emails, then their codings, then those codings' proposals, each by id.** A filter is an `EXISTS` on the coding. No join of three fenced tables is asked for (0024, item 52).
48. **What the page shows beyond the spec's list:** a heading, a link back to the associations, "Choose an email to see it here.", "Not coded yet." for an email with no coding, "(no subject)", the account as its code, its name and its fund, "Loading" and "Could not load" states with "Try again", and for a lost answer "The result is not known. The email has been fetched again." or "...could not be fetched again." with a button "Fetch the email again".
49. **A row is chosen with a button in its Subject cell,** and which row is chosen is the page's own state, not part of the address. The Status filter is in the address, as on the bills page.
50. **After any refusal the email is fetched again,** so that a proposal someone else decided meanwhile is shown as it is. `proposal_not_pending` reads "Could not save. Try again.", the spec's "anything else".

### Tests

51. **Where the tests are.** Support in `server/agents/tests/support.py`. `test_checks.py`, `test_grading.py` (unit); `test_commands.py`, `test_tables.py`, `test_runner.py` (A1-1 to A1-9); `test_model_client.py` (A1-10, A1-11); `test_api.py` (A1-12); `test_spend.py` (A1-17 and the money half of A1-5); `test_eval.py` (A1-15a, A1-15b, A1-17a); `server/world/tests/test_mail.py` (the renderer, A1-14, A1-15); `web/src/pages/InvoiceInbox.test.tsx` (A1-13); `web/e2e/invoice-inbox.spec.ts` (A1-20).
52. **"A scripted model" is two things.** The runner's tests script the interface, with a model that returns what a test tells it to. The tests of the guard and of the eval script the API instead: the real adapter behind a transport that answers from canned replies, so that the hooks, the ledger and the SDK's own parsing are all in the test.
53. **One test runs 500 fixture cases,** because the pass rule is in absolute numbers and "after the first passed" needs a run that passes. It sits at the edge of the bar: 490 right, 5 wrong, 5 unusable.
54. **The lines of three of the four sets are never shown by a test.** Where a check on them could fail, the test collects case ids and asserts on those. Only `dev` lines are compared whole, the spec's eleven among them.
55. **The card of the recorded measurement** is in the head of `docs/evals/invoice-agent.md`, the page that holds it.

### Added after the first full run of the tests

56. **`seed_invoice_inbox` checks what the three emails came to, and exits 1 unless it is one proposal and two that need a person.** The spec says what the command does and not what it does when that does not happen. Without the check `scripts/check_invoice_inbox.sh` would pass on an inbox the browser test is not written for, and the failure would show up later as a browser test that cannot find a row. The outcomes are read back from the codings, so a second run, which codes nothing, is held to the same rule.
57. **The two inbox commands have tests of their own,** `server/agents/tests/test_inbox_commands.py`, which the Testing Plan does not count: `code_invoice_emails` with the stand-in (oldest first, `--limit`, the lines it prints, exit 1 when the run stops) and `seed_invoice_inbox` on a folder that stands in for a loaded world. Before them the first was tested only with a real model's transport, in `test_spend.py`, and the second only by the script.

### Found by the deliberate breaks

58. **An email coded while its model call was under way is known by three endings of the log, not two.** This corrects item 17. The runner logs under one key for each email, so when another run of the runner got there first the action layer answers `key_reuse_mismatch` before the command is reached. `already_coded` is what a coding logged under another key gives, and `duplicate` an overlap at the unique key. Until a deliberate break led to a test of it, the first of these stopped the run with an error. Now all three roll back this run's own proposal and pass the email over.
59. **A reply whose usage cannot be read is not used, whatever its answer.** This completes item 6, which said that such an email is coded `unparsed`. That held for a reply that is not JSON at all. It did not hold for a reply the SDK could read whose usage held something that is not a count: its reservation stayed as spent, as it should, and its answer was used, with zero tokens on the coding. The adapter now keeps whether the attempt was settled, and an answer whose attempt was not settled is `unparsed`. The API has never been seen to send such a reply; the rule is there so that a coding never rests on a call whose cost is not known.
60. **One line of the page did nothing and was removed.** After a request that ended with no answer the page set its "stale" flag and then fetched the email again, which sets the flag once more from how the fetch went. The page is busy for the whole of that time, and busy blocks every button, so the first setting changed nothing a person or a test could see. A deliberate break of it failed no test, and no test can be written that would.
61. **Tests added or strengthened because a deliberate break failed none.** Of 235 breaks in the first list, 22 failed no test. Two of them, in the price arithmetic, had tests all along, in `test_grading.py`, and the list had named another file. One is item 60. For the other 19, and for two more found in the lists that followed, both in the page: `test_a_coded_answer_needs_each_of_its_seven_fields` (a coding with its description left out passed as the word None); `test_a_coding_keeps_what_the_reply_reported` (the version and the token counts could be stored in each other's columns); `test_an_email_coded_meanwhile_is_passed_over`, which led to item 58; three requests to other paths with a body the Messages API would take, in `test_only_one_call_to_the_messages_api_gets_out`; a reply with a count that is not a count, in `test_a_reply_that_is_no_answer_is_named_by_how_it_stopped`, which led to item 59; `test_the_adapter_passes_on_the_wait_the_api_asks_for`; `test_the_stand_in_knows_a_sender_whatever_its_capitals`; `test_the_checkouts_own_files_are_out_of_reach_of_a_test`; a float and a truth value equal to the amount, in `test_grading_and_pass_rule`; a second coding by another agent and a second email that differs in everything but its source key, in the two tests of the tables' checks; `test_the_page_shows_each_run_in_full`; a refusal to show the cases of a run that passed, in `test_a_measurement_that_passes_ends_the_measuring`; `test_an_attempt_with_no_settled_bill_counts_at_its_reservation`; the replay's key for a ledger the eval sets up, and no line for looking at a run of `dev`, in `test_a_tuning_run_says_so_before_its_first_request`; `test_a_ledger_that_cannot_be_used_is_what_a_command_reports_first`; the two hashes of an opening line, in `test_sets_are_spent_in_order`; and, for the page, "a decision that is on its way cannot be sent twice" and "a form submitted again while its request is on its way sends nothing". Each of those breaks was made again afterwards and failed a test.

### Tuning on `dev`

62. **The second version of the instructions says more about ids.** The first live run of `dev`, with v1 at medium effort, gave 99 right and 1 unusable of 100: a coded answer whose association id was in no list, a 36-character id miscopied. The answer was thrown away, as it must be. At that rate a set of 500 would have about five such answers, and five unusable or error together is all the bar allows. v2 adds two things to v1 and changes nothing else: a sentence that says ids are long, begin alike and make an answer unusable when miscopied, and a last paragraph that asks for both ids to be compared with their lines of the lists before answering. The effort stays medium. The tests of the instructions now hold every version to what the spec requires, and name the version in use and not `v1`.
63. **v2 was run on `dev` four times before it was measured.** A fault that shows once in a hundred cases cannot be seen to be gone in one run of a hundred. Four runs gave 400 right of 400, which bounds the rate of an unusable answer at about three quarters of a percent with 95% confidence, and leaves the expected number in 500 under the five the bar allows. Each run cost about 70 cents. The four runs say how steady the model is on those hundred cases and nothing about other invoices; no case of `dev` was changed and nothing but the instructions was tuned.
64. **The effort stayed at medium, and `low` was not tried.** The spec allows trying `low` to save output tokens. At medium the model already answers most emails without thinking, in about 160 output tokens, and a call costs about two thirds of a cent, of which the lists read from cache are 40 percent. There was little left to save, and the one fault seen was of the kind that less care makes more likely.

## Alternatives considered

- Item 4: a transport that wraps the real one. It would see the same bytes, and would replace the SDK's default transport with its socket options and proxies. A middleware of the SDK sees the request before it is serialized, not its bytes.
- Item 7: letting the reply through and stopping before the next call. A halt on a run's last reply would then end with exit 0.
- Item 8: a second Playwright project that depends on the first. More machinery for the same order.
- Item 9: a `--record` flag on the commands. A flag that redirects the record is a way to hide a run.
- Item 20: no rule, and the account left to the model's reading of the description.
- Item 39: closing a stopped run with its own failing line. The spec gives `--finalize` that job, and a line written at once would count calls as unreached that a retry of the write could still record.

## Tradeoffs accepted

- Items 2 and 4: the adapter depends on the HTTP library under the SDK, and on the SDK raising a hook's error as the cause of its own.
- Item 7: one answer that was paid for is not used.
- Item 8: the browser tests run one file at a time. They took under three seconds before.
- Item 12: an email with a NUL character cannot be taken in, and fails loudly. **Mended on 2026-12-22:** such a call is refused as `rejected_invalid`, `validation_error`, with one audit entry (`docs/decision-logs/0089-a-nul-character-is-refused.md`).
- Item 20: the agent's account is right by construction wherever the vendor is right. The eval measures the vendor, not a reading of the description.
- Item 23: a run can wait up to three minutes on one email.
- Item 53: one test takes about twenty seconds.

## Revisit

Items 2 and 8 when the founder reviews this piece. Item 12 with the next change to `server/actions/`. Item 20 when invoices arrive whose vendor does more than one kind of work. Items 21 to 23 after the first live run, when token counts and rate limits are measured and no longer estimated.

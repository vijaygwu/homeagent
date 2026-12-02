# Progress: a vendor's own view of its invoices (`m3-5`)

Spec: `docs/specs/m3-5-a-vendors-own-view.md`. Branch `m3-5-a-vendors-own-view`, cut from `main` at `f288583`, in the worktree `homeagent-m3-5`, with its own Compose project (`homeagent-m3-5`). The builder's choices are in `docs/decision-logs/0075-m3-5-choices.md`. No line here holds a password, a token or a link.

## Where it stands

BEING BUILT: the browser files, the whole runs and the gates are to come, and the sections that wait for them say so.

Committed in the job's order: the app with its two tables, the migration, `logins.py`, the tests' helpers and the tests of the tables (`0c7ed92`); the two commands, the backend, the session's check, the sign-in and the endpoints with their tests (`e0bd4dd`); the invoices' reading with its tests and the two generated files (`3bfd458`); the audit's words and things (`630fa97`); the card on the staff's vendor page (`0b23f4b`); the vendor's screens (`33b1984`). A commit is not a gate, and three of them lean on a later one: the tests of the tables use the commands and the endpoints of the second commit, some tests of the second ask the invoices' reading of the third, and the card's commit holds the style sheet and its test whole, with the rules of the vendor's screens that the commit after it adds.

## Stops, first

None holds up a gate. Each is a place where two sentences of the spec cannot both hold; the builder wrote both down, built the reading that changes nothing of who may read what, of a login or of a figure, and went on.

1. **When the card reads again.** Met on 2026-12-01 by the part that built the card. The spec, "The staff's side of the screens": the card "asks `GET /api/vendors/{vendor_id}/portal` when it is drawn and again after each press", and "A press that got no answer is handled as the Owners page handles one." The Owners page reads nothing again after a press that got no answer: it keeps what it holds, so that the same button sends the same key and the server answers the replay. A card that read again after such a press could be handed a state in which that button is gone. As built: the card reads again after every press that was answered, carried out or refused, and not after a press that got no answer. That differs from the Owners page in one more place, which follows from the first sentence: a refused press reads the card again whatever the refusal, where the Owners page reads its list again only for `no_access`. The other way, if the founder wants it, is `refuse()` of the card in `web/src/pages/Vendor.tsx`, and three tests of `web/src/pages/VendorPortalAccess.test.tsx` then move ("each refusal says what the Owners page says for the like, and the card is read again", "a shown link goes away when the access changes, and a failed reading takes nothing away", "on paper the card prints its heading, its lines and its state, and no button, no link and no message").
2. **Which buttons a vendor with no email is offered.** The spec: the card holds "the buttons **Invite**, **New link**, **Reset link**, **Disable** and **Enable**, each where the Owners page offers it for that state", and "A vendor with no email reads "This vendor has no email on file.", as the Owners page says of a person, and is offered no invite." The Owners page offers a person with no email no button at all. As built, by the second sentence: no **Invite**, **New link** or **Reset link**; **Disable** and **Enable** stay, since the spec has a person end a vendor's access by disabling the login. No vendor can reach a login without an address through the product: `invite_vendor` refuses `no_email`, and `update_vendor` cannot clear an address. So the two readings differ only for rows written around the commands.

## Where the code was not what the spec said

1. **The names written outside the action layer are held by three tests that read the server's files, not two lists.** The spec has `OUTSIDE_THE_ACTION_LAYER` gain two names and "tests hold both lists". On `main`, `server/work/tests/test_things.py` and `web/src/commands.test.ts` each read `server/accounts/bootstrap.py` and `server/portal/logins.py` as text, hold each to two names and fail when another file writes an entry of its own. Both now read `server/vendorportal/logins.py` as a third file and hold six names. `test_an_entry_of_every_command_names_what_the_table_states` of the first carries every command of the table out and holds what the log says of it, so it gained the four calls and their four expectations. These go beyond a count: "Edits to existing tests", table 2.
2. **The staff's vendor page is drawn by five test files, not one.** The card's reading is one request more of that page. `web/src/pages/Vendor.test.tsx` (19 stubs) and `web/src/pills.test.tsx` (2) gained a route for it that never answers, so that their lists of buttons and pills stay as they were and only their exact lists of requests gained the reading; `web/src/words.test.tsx` answers it, and gained one line of the page's words. Table 2.
3. **`COLLATE "C"` changes no order in this database.** The cluster's collation is named `en_US.utf8` on a musl image and orders text by bytes anyway, so a test of the order of the page passes with the collation taken out. The words of the statement are held by a test of their own (`test_the_page_is_ordered_and_compared_by_code_point_in_the_sql`), as the piece before found for its own order.
4. **The owner's portal has no test of its log lines.** The spec's criterion 4 has "none of the three is in a log line"; the job's parts were told to capture logging "as the owner's test does", and no file under `server/portal/tests/` does. The vendor's test was written from the one use of `caplog` in the tree, `server/agents/tests/test_model_client.py`.
5. **A name an item's schema lacks never leaves the server.** Ninja drops what `VendorPortalInvoiceOut` does not hold, so an item that gained a description in `invoices.py` would not reach a vendor; the test of an item's names therefore also calls `invoices.invoices()` itself.
6. **Nothing else was found.** The owner's five endpoints, `OWNER_ENDPOINTS`, the four tests of "Fixture" with their two helpers, `expected_counts`, the 109 photographs and the two `LOOK_GAINED_SINCE` lists were as the spec's first item says. No test truncates or deletes a row of `vendor`, `staff_user` or `company` as the owner role: the part searched every `TRUNCATE`, every `DELETE FROM` and every `.delete()` of the server's tests, and found two raw deletes as the app role (`server/tenancy/tests/test_fence.py`, `DELETE FROM vendor` through another company's fence, and `server/audit/tests/test_audit_filters.py`, `DELETE FROM staff_user`), which pass as they are.

## What the spec did not say

Every choice is in `docs/decision-logs/0075-m3-5-choices.md`, numbered. The ones a reader of the screens meets: where "waiting for approval" stands under **Received** (item 12); the choice as three links in a `nav` named **Show** (13); the words of the card's wait and failure (17); the three sentences of the activation and the sign-in that named "your management company" (below).

**The sentences brought to a vendor.** No sentence of the owner's activation or sign-in names an owner. Three name "your management company", and each now says "the management company", since the page that opens a link does not know the company's name:

| The owner's | The vendor's | File |
|---|---|---|
| "This link has expired or has already been used. Ask your management company for a new one." | "This link has expired or has already been used. Ask the management company for a new one." | `VendorActivate.tsx` |
| "This email already has a login. Ask your management company for help." | "This email already has a login. Ask the management company for help." | `VendorActivate.tsx` |
| "Use the sign-in address your management company gave you." | "Use the sign-in address the management company gave you." | `VendorSignIn.tsx` |

Unchanged, word for word: "Set a password for {email}", "Password", "Repeat password", "Set password", "The two passwords are not the same.", "Could not set the password. Reload the page and try again.", "Loading…", "Sign in", "Email", "Email or password is wrong", "Too many attempts. Try again in 15 minutes.", "Sign-in failed. Reload the page and try again.", and "Could not load. Reload the page to try again."

## The migration, shown on loaded data

On the builder's own development database (`homeagent`, of the Compose project `homeagent-m3-5`), with the world of seed 1 at full scale loaded by `make world SEED=1 SCALE=full` and `make load-world SEED=1 SCALE=full` (22,294 commands executed, none replayed): 86 tables and 69,922 rows before the migration, 122 vendors, 10 staff members and one company among them. No bill was in the books: the world was loaded and not replayed.

What was run, in the `tools` container, by a script of the builder's under `var/m3-5/` that is not tracked: every table of `public` hashed (the md5 of its rows as text, read fenced to each company and once with none, since the owner role does not pass a forced fence), and the catalog written out line by line (every column with its type, default and nullability, every constraint, index, trigger and policy, whether each table is fenced and forced, every grant, every function and view); then `manage.py migrate --database owner vendorportal 0001`; the same again; `manage.py migrate --database owner vendorportal zero`; the same again; `manage.py migrate --database owner vendorportal 0001`; and the same a fourth time. The migration was taken back on this development database and on nothing else.

What it showed:

- **The rows of the tables it references are the same before and after**, at all four moments: `vendor` 122 rows, `staff_user` 10, `company` 1, each with the hash it had before.
- **Every earlier app's tables are as they were.** Of the 86 tables' rows, three tables' moved when the migration was applied, all three Django's own bookkeeping and none an app's: `django_migrations` gained its one row (57 to 58), `django_content_type` two (84 to 86, the two models), and `auth_permission` eight (336 to 344, four for each model). The catalog of the 86 earlier tables, 3,924 lines, was the same to the character before and after: no column, constraint, index, trigger, policy, grant, function or view of a table that existed was changed.
- **What it added**: two tables, each with no row, and 86 lines of the catalog that name them or the function `vendor_invite_append_only`.
- **Taken back**, the catalog was the 3,924 lines again and held no line of the two tables or the function. `django_migrations` was back at 57 rows. The two rows of `django_content_type` and the eight of `auth_permission` stayed, as Django leaves them for any app's migration that is taken back.
- **Applied again**, the catalog was as after the first time.

`test_the_migration_adds_the_two_tables_and_changes_no_other` holds the same on the migration as it is written: its operations are the two models, their four constraints and statements of known forms that alter, fence, revoke on or give a trigger to the two tables alone, and its dependencies are the owner's portal's and the ledger's first.

## How the build was made

The builder wrote the server's production code in its own session: the app `server/vendorportal/` whole (the models, the migration, `logins.py`, the backend, the session's check, the two commands, the eight endpoints and `invoices.py`), its lines in the settings and the router, the two refusals in `server/accounts/`, the four names in `server/audit/things.py`, and the tests' shared helpers (`tests/conftest.py`, `support.py`, `raw_rows.py`). It ran `make types` on it.

Seven parts, each an agent of the builder's with a brief that carried the job's rules, a copy of the test database of its own where it needed one, and no right to commit: the tests of the tables and the commands with the lists of the fenced tables (`gw1`); the tests of a link and of setting a password (`gw2`); the tests of the sign-in and the sessions (`gw3`); the tests of the invoices' reading, of the staff's reading and of the two modules (`gw5`); the card on the staff's vendor page with the audit's phrases and their tests; the vendor's screens with their tests; and the browser files. The card and the vendor's screens are production code a part wrote: the builder read `VendorHome.tsx` whole and the card's presses and its rule for a shown link, and moved the vendors' sign-in address into one place, `signInAddress` of `web/src/vendor-portal/company.ts`, which the card had written a second time.

The builder read each part's report whole, read every line a part changed in an existing test in the diff, ran each part's tests again, and made every commit. It wrote itself: the edits to `server/work/tests/test_things.py`; `must_be` of the tests' helpers, after two parts found that pytest prints the arguments of the function an assertion fails in, so that no helper that is handed a password asserts; and the proof of the migration.

## Deviations from the job's rules

Each one, however small.

- **The reading list.** `CLAUDE.md` and the spec were read whole, the spec once and its sections again as they were built. Of `docs/specs/m3-1-owner-portal.md` the builder read "Commands", "Links and setting a password" and "Signing in, and the two kinds of session"; of `docs/progress/m3.md` its first sixty lines; of `docs/specs/m3-4-where-the-assessments-go.md` "Settled at the merge"; of `docs/progress/m3-4-where-the-assessments-go.md` its first 27 lines, lines 91 to 120 and 208 to 327; and of `docs/specs/m3-3-vendor-page.md` nothing. The code was read instead: of `server/portal/`, `models.py`, `logins.py`, the migration, the backend, the session's check, the two commands, `api.py` and `tests/support.py` whole, and its other tests by the parts that wrote their siblings; of `web/src/portal/`, by the part that wrote the vendor's screens.
- **The parts' test files were not read whole by the builder.** They are about 9,500 lines of server tests and 4,000 of the screens'. The builder read each report, the names of every test, every line changed in an existing test, and `test_sessions_do_not_cross` and the assertions that name a token, a password or a link; and ran every file again.
- **Two empty files were made by the shell**, `server/vendorportal/migrations/__init__.py` and `server/vendorportal/tests/__init__.py`, with the folders. Every other file of the tree was written with the file tools.
- **Three commits were staged from scratch copies under `var/m3-5/stage/`**, so that the tree itself never held a half-built file while parts ran their tests on it: `apps.py` without its `ready` and the settings with the app alone in the first commit, and `api.py` without the invoices' reading in the second, each handed to git's index by `git hash-object -w` and `git update-index --cacheinfo`. The scratch copies of the settings and of `api.py` were made by `git show … >` and `head -n … >`, shell redirects into `var/`, and then changed with the file tools. Each of the three files is whole in the commit after.
- **Files outside the worktree.** The builder opened none but the brief.
- **The server's tests were run outside `make test` during the build**: each part on a copy of the test database of its own, of a `scripts/test_db.sh 8` run by hand, the builder on `gw4` and later on `gw1`; whole, one after another, once; and whole, side by side, once before the gates: "Whole runs before the gates".
- **The development database was loaded outside the gate**, by `make world`, `make load-world` and the gate's scripts from `check_month_close.sh` to `check_inspections.sh`, run by hand, for the migration's proof and for the browser files; and **a copy of it, `homeagent_snap`, was kept** in this project's own database server while the browser files were written, made and put back by a script of the builder's under `var/m3-5/`, with the server stopped. The builder dropped the copy before the gates.
- **The builder waited with `sleep` inside shell commands** while parts ran, under three minutes at a time.
- **The parts' slips**, as each reported them. The copies for the breaks were of `server/` or of `web/` whole under `var/<part>/`, made with `rsync`; three parts also copied `web/openapi.json` into theirs. The part of the tables ran `audit/tests/test_audit_filters.py`, two short tests of the world's loader and a probe of its own under `var/`, and changed three lines of its copy's tests to see a second assertion. The part of the links had two `print` lines of counts in its own test file while it wrote it, wrote pytest's output to a file in the container's own `/tmp` to count lines that held a secret, and left about twenty companies of committed rows in `gw2`. The part of the sign-in ran one read-only Python line in the `tools` container to list the schema's operations. The part of the reading had a temporary test that printed statements with every literal masked. The part of the card ran the whole of Vitest twice. The part of the vendor's screens formatted its own new folder with `npx biome check --write` and ran one test file of another page alone, to see why it had timed out under load. Four parts read lines of `CLAUDE.md` beyond the ranges their brief named, since the harness had put the file's head in their context.
- **A made-up password and a part of a made-up token were printed twice, in a part's own terminal and nowhere else.** One failing run of a break, in a copy, printed the tests' constant password as an argument of the helper `signed_up`, before that helper was changed; and one failing run of a break printed the first characters of a token signed for two random ids that name no invite. Neither is in a file, in a commit, in a report or here. The brief the builder gave the parts had an example of an assertion that prints both its sides; the part of the tables found it, and the assertions were written so that none holds a secret: "Not verified" says what that does not cover.
- **The trailer of the commits** is the job's and the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`. The harness suggested a trailer that names a model; the job's line was followed. No git configuration was changed, nothing was pushed, and nothing was merged.
- **One test file is new and in a folder the spec's table names no new file in**: `web/src/pages/VendorPortalAccess.test.tsx`, the card's own tests beside the page, as the spec's Testing Plan has page tests beside the screens. Decision log, item 16.
- No other checkout was read or run in, and nothing under `docs/research/` was opened.

## Edits to existing tests

No existing test was skipped or deleted, no assertion was taken out or made looser, and no check was silenced. The builder read every line the parts removed or replaced in an existing test, in the diff, before it was committed. Lines are as the files had them when each part ended.

### 1. A count or an exact list

| File | Line | Edit | Why |
|---|---|---|---|
| `server/tenancy/tests/test_fence.py` | 222-227 | `FENCED_TABLES` gains `vendor_portal_invite` and `vendor_portal_user`, each `("company_id", 0)`, under a comment | two fenced tables, no row in the fixture |
| `server/tenancy/tests/test_fence.py` | 421-427 | `SAME_COMPANY_REFERENCES` gains the four references of the two tables, under a comment | the test asks for every such reference |
| `server/world/tests/loading.py` | 227-230 | `expected_counts` gains the two tables with 0, under a comment | a line for every fenced table |
| `server/ledger/tests/test_registry.py` | 138, 153 | comment "eleven command packages" to "twelve"; the list of packages gains `"vendorportal.commands."` | a package of commands |
| `server/accounts/tests/test_settings.py` | 86 | the expected `AUTHENTICATION_BACKENDS` gains `"vendorportal.backends.VendorBackend"`, last | a backend of the settings |
| `server/work/tests/test_things.py` | 182 | `assert len(outside) == 4` to `== 6` | a writer outside the action layer |
| `web/src/commands.test.ts` | 150-157, 348-352, 381-391 | the table's rows of the four phrases | a phrase |
| `web/src/commands.test.ts` | 404, 443, 472, 503-505 | `toHaveLength(69)` to `71`; `73` to `77` three times; `146` to `154` | two commands and two writers |
| `web/src/commands.test.ts` | 415, 431-432, 457 | `"../server/vendorportal/logins.py"` in the files read and in the writers; the two names | a writer outside the action layer |
| `web/src/commands.test.ts` | 394, 395, 409, 437, 441, 446 | six comments, "four" to "six", "two files" to "three files", "a fifth" to "a seventh" | the counts in words |
| `web/src/words.test.tsx` | 116, 119, 207, 261, 320, 349, 365 | comment "73 commands" to "77"; `73` to `77` three times; `146` to `154` twice; `8 + 74 + 1` to `8 + 78 + 1` | four phrases |
| `web/src/words.test.tsx` | 1909-1910 | the page's words gain "Invited, link expires Nov 27, 2026", under a comment | the words of the vendor's page for staff |
| `web/src/pages/Vendor.test.tsx` | 287, 457, 588, 647, 650, 714, 857, 1482, 1673, 1751, 1831 | each exact list of the page's requests gains the card's reading; `toHaveLength(6)` to `7` | a request the staff's vendor page sends |
| `web/src/states.test.ts` | 207-214, 322, 661 | the table gains `vendorInvoice` with its three states; the places of "Approved" gain `vendorInvoice.approved`; the kinds gain `vendorInvoice` | a state of the table of states |
| `web/src/states.test.ts` | 248, 812 | `toHaveLength(74)` to `77`, twice | three states |
| `web/src/names.test.ts` | 92-94, 97, 104 | `WHOSE_EMAIL` gains `VendorActivate.tsx` and `VendorSignIn.tsx`; two comments, "ten" to "twelve" | a file of the screens that reads `email` |

The two lists of photographs' names are in the section of the browser files.

### 2. Edits that go beyond a count or a list

Each adds lines to an existing test and takes none out. They are of the kinds the spec's table names, a writer outside the action layer, a command and a request the staff's vendor page sends, but each is more than a number or a name in a list.

| File | Line | Edit | Why |
|---|---|---|---|
| `server/work/tests/test_things.py` | 156, 162-166 | `_names_written_outside_the_action_layer` reads `vendorportal/logins.py` as a third file, holds it to two names, and returns the six; its docstring says "three files" | the helper holds each file that writes an entry of its own to two names |
| `server/work/tests/test_things.py` | 174, 179 | the test's docstring, "four names" to "six", "two files" to "three" | words |
| `server/work/tests/test_things.py` | 75, 1014-1021, 1057-1067, 1073-1076 | `test_an_entry_of_every_command_names_what_the_table_states`: the vendor it makes is given an address; it invites that vendor, takes the link and sets a password through `vendorportal/logins.py`, and turns the access off; the four names join the vendor's four in the loop of what the log must say | the test carries every name of `RULES` out and holds its set to the table's, so four names more need four calls |
| `server/portal/tests/test_signin.py` | 632-633 | `if not path.startswith("/api/portal/") and …` to `if not path.startswith(("/api/portal/", "/api/vendor-portal/"))` and the rest on a line of its own | the spec's own edit: the staff's side without the paths under `/api/vendor-portal/` |
| `server/actions/tests/test_api.py` | 23, 178-181 | imports `one_of_each` of `vendorportal/tests/raw_rows.py` as `one_of_each_of_vendor_portal` and calls it for company B | "Fixture": a row of every fenced table |
| `server/ledger/tests/test_registry.py` | 31, 514-517 | the same | the same |
| `server/packets/tests/test_commands.py` | 68, 1440-1443 | the same, for the world's company | the same |
| `server/inspections/tests/test_cross_company.py` | 56, 320-323 | the same | the same |
| `web/src/pages/Vendor.test.tsx` | 35-43; 268, 325, 431, 472, 597, 667, 733, 806, 1052, 1103, 1223, 1255, 1318, 1417, 1446, 1498, 1644, 1778, 1912 | a comment and two constants; `[PORTAL]: portalWaits` in 19 stubs: a route for the card's reading that never answers | without a route the stub refuses the page's new request; with an answer the page's lists of buttons and pills would move with timing |
| `web/src/pills.test.tsx` | 1100-1106, 1188-1189 | the same route in two stubs, with its comment | the same |
| `web/src/words.test.tsx` | 1895-1904 | an answer for the card's reading, `invited` | that test's helper takes answers only |

### Left as they are, and what they now say

- `web/src/names.test.ts`, line 95 of its card, said "nine files" where the list held ten before this piece and holds twelve now. The part left it: the card's later lines say twelve.

## The acceptance criteria, each with its test

Server tests are in `server/vendorportal/tests/`; page tests are named by their file.

| | Criterion | Shown by |
|---|---|---|
| 1 | the two tables | `test_tables.py`: `test_vendor_portal_tables_rules` (forced, append-only for both roles, no delete of a login, the two unique keys by name, the composite keys, the checks, no definer and no view), `test_owner_role_cannot_truncate_invites`, `test_vendor_portal_triggers_privileges_and_keys_exist`, `test_the_app_role_changes_a_login_and_nothing_of_an_invite`, `test_a_login_names_a_vendor_and_an_invite_of_its_own_company`, `test_the_fence_hides_another_companys_logins_and_invites`, `test_an_invite_expires_exactly_seven_days_after_it_was_made`, `test_the_migration_adds_the_two_tables_and_changes_no_other` |
| 2 | the two commands | `test_commands.py`: `test_invite_vendor_rules` (the three codes and their order with two broken), `test_refusals_answer_409_over_http`, `test_roles`, `test_the_system_actor_is_refused`, `test_an_agent_may_only_propose`, `test_no_access_and_the_present_state`, `test_email_in_use_is_asked_among_this_companys_vendor_logins_alone`, `test_a_vendor_marked_inactive_can_be_invited`, `test_an_invite_stores_and_answers_no_link_no_token_and_no_password`, and eleven more |
| 3 | a link | `test_links.py`: `test_invite_works_once` (ten kinds of a spent invite, sixteen tampered tokens), `test_a_spent_invite_has_no_link`, `test_an_invite_lasts_seven_days_and_the_newest_wins`, `test_a_token_has_no_age_of_its_own`, `test_a_link_signed_for_one_portal_opens_nothing_of_the_other`, `test_a_link_made_before_the_address_was_changed_opens_nothing`, `test_a_vendor_marked_inactive_can_still_use_its_link`; `test_real_commit.py::test_concurrent_activation` |
| 4 | the two audit entries, and no secret anywhere | `test_links.py`: `test_taking_a_link_is_recorded`, `test_activation_is_audited_without_secrets`, `test_link_is_stored_nowhere`, `test_no_token_link_or_password_is_in_a_log_line` |
| 5 | sign-in | `test_signin.py`: `test_vendor_login_opens_a_session`, `test_vendor_login_normalizes_the_email`, `test_bad_vendor_credentials_are_one_401`, `test_a_login_that_is_off_does_not_sign_in_with_its_password`, `test_vendor_lockout_is_apart_from_staff_and_from_owners`, `test_failures_with_the_id_in_capitals_count_under_the_same_name`, `test_each_backend_answers_only_for_its_own_kind_of_name`, `test_the_three_open_endpoints_require_csrf`, `test_vendor_logout_ends_the_session`; `test_two_companies.py`, both |
| 6 | sessions do not cross | `test_signin.py`: `test_sessions_do_not_cross` (135 operations of the staff's and 5 of the owner's each 401 to a vendor's session; the vendor's three each 401 to an admin, a read-only member and an owner), `test_signing_in_on_one_side_ends_the_session_of_the_other_two`, `test_a_vendors_session_is_tied_to_its_company_and_its_login`, `test_the_session_class_holds_each_of_its_rules_on_its_own`; and `server/portal/tests/test_signin.py::test_sessions_do_not_cross` |
| 7 | a session ends | `test_signin.py`: `test_a_session_ends_once_the_login_is_turned_off_and_stays_ended`, `test_a_vendor_marked_inactive_signs_in_and_reads_as_before`; `test_links.py::test_a_password_set_by_a_newer_invite_ends_a_session` |
| 8 | not to be stored | `test_signin.py::test_every_vendor_portal_answer_is_marked_not_to_be_stored` (200, 204, 400, 401, 403, 404, 422, 500); the lockout's 403 in the lockout's test; the link's endpoint in `test_links.py::test_taking_a_link_is_recorded` |
| 9 | only the session's vendor's bills | `test_invoices.py::test_each_vendor_reads_its_own_bills_and_no_others` (two vendors of one company and one of another, fifteen bills; five parameters that name another are each answered with the session's own rows) |
| 10 | the states and the sums are the staff's | `test_invoices.py`: `test_every_state_and_sum_is_the_one_the_staff_read`, `test_an_item_holds_exactly_the_names_the_spec_lists`, `test_an_answer_holds_nothing_else_of_the_company` |
| 11 | the statements, the pages, the cursor, `me` | `test_invoices.py`: `test_a_page_of_fifty_sends_the_statements_of_a_page_of_two`, `test_the_reading_reads_no_created_at_and_no_clock`, `test_a_second_page_begins_where_the_first_ended`, `test_the_page_is_ordered_and_compared_by_code_point_in_the_sql`, `test_a_cursor_holds_a_day_and_a_number_and_no_id`, `test_a_cursor_that_is_not_valid_is_refused`, `test_the_sums_are_the_same_under_each_status_and_on_every_page`, `test_me_holds_exactly_the_names_the_spec_lists`, `test_an_amount_too_large_is_not_sent`, `test_the_reading_writes_nothing` |
| 12 | the card | `web/src/pages/VendorPortalAccess.test.tsx`, 24 tests: "the four states, their words, their lines and their buttons, for %s" (six kinds of session), "a shown link stays while the reading holds its invite, and is taken off once it holds none or another", "the sign-in address is the company's of whoever is signed in, and the login's address is the login's", "on paper the card prints its heading, its lines and its state, and no button, no link and no message", "a vendor with no email reads the sentence and is offered no invite", and the rest; `web/src/styles.test.ts`, "a vendor's portal access is a card on a screen and none on paper, where no button, no link and no message is printed" |
| 13 | the staff's reading | `test_access_api.py`: `test_the_reading_follows_a_vendor_through_every_state`, `test_a_login_that_is_off_reads_disabled_whatever_else_it_holds`, `test_an_invite_spent_by_a_change_of_address_reads_none`, `test_the_address_given_is_the_logins_and_not_the_records`, `test_every_staff_role_reads_the_access`, `test_a_vendor_of_another_company_is_not_found`, `test_the_reading_needs_a_staff_session`, `test_the_answer_holds_exactly_the_five_names`, `test_the_reading_changes_nothing`, and two more |
| 14 | the vendor's page | `web/src/vendor-portal/VendorHome.test.tsx`, 12 tests: "the vendor's page draws a received, an approved and a paid bill, a check and a bank transfer, each in its words", "a payment is read by its own way: a check shows its number and a transfer its reference", "no invoice at all, and none under a choice, are each said in their words", "a wait and a failure are said in the portal's two texts, and a 500 is drawn as the failure", "a 401 from the reading leaves for the vendor's own sign-in, and is never drawn as a failure", and the rest |
| 15 | the style sheet and the three apps | `web/src/styles.test.ts`, "every rule of the vendor's screens begins with .vendor-portal, writes no colour, and the figures' card is no card on paper"; `web/src/vendor-portal/VendorPortalApp.test.tsx`, "Root mounts the vendor's app for /vendor-portal and under it, the owner's for /portal and under it, and the staff's for everything else" (21 addresses) |
| 16 | the browser file, the photographs, the gates | TO COME |

The two modules of logins are held to each other by `test_modules.py::test_the_two_modules_of_logins_hold_the_same_public_functions`; the same file holds that neither portal imports the other, that each of the sixteen schema classes and the two commands' classes has a name of its own, and that nothing of the app reads whether a vendor is marked active.

## What must hold whatever else

| What | Shown by |
|---|---|
| a vendor's session reads the bills of its own vendor in its own company, by the session's vendor and by no parameter | `test_each_vendor_reads_its_own_bills_and_no_others` |
| no figure of an association's books, no description, fund, account or due day, no staff member's name or address, no owner | `test_an_answer_holds_nothing_else_of_the_company`, `test_an_item_holds_exactly_the_names_the_spec_lists` |
| a vendor's session opens no staff endpoint and no owner's, and neither of those a vendor's | `test_sessions_do_not_cross`, both files |
| the owner's login and the staff's sign-in work as they did, but for `vendor:` | the owner's and the accounts' tests, unchanged but for the two edits listed; `test_vendor_lockout_is_apart_from_staff_and_from_owners`, `test_each_backend_answers_only_for_its_own_kind_of_name` |
| a password, a token and a link are in no payload, stored result, audit entry or log | `test_link_is_stored_nowhere`, `test_activation_is_audited_without_secrets`, `test_taking_a_link_is_recorded`, `test_no_token_link_or_password_is_in_a_log_line`, `test_an_invite_stores_and_answers_no_link_no_token_and_no_password` |
| none in a test's output | no test shows it: "Not verified" |
| every answer under `/api/vendor-portal/` and of the link's endpoint is marked not to be stored | `test_every_vendor_portal_answer_is_marked_not_to_be_stored`, `test_taking_a_link_is_recorded`; not the link's endpoint's 500, and not an error raised inside a view: "Not verified" |
| both tables are fenced with `FORCE` and no reading crosses companies | `test_vendor_portal_tables_rules`, `test_the_fence_hides_another_companys_logins_and_invites`, `tenancy/tests/test_fence.py` |
| the migration adds the two tables and changes no table that exists | `test_the_migration_adds_the_two_tables_and_changes_no_other`, and the proof above |
| nothing the server sends is set as HTML | "what the server sends is drawn as text and never set as HTML" (`VendorHome.test.tsx`), "a login address and a link that hold markup are shown as text" (`VendorPortalAccess.test.tsx`) |
| the product sends nothing | the spec names no test and none shows it. The app imports nothing that sends: the builder read its imports. "Not verified" |

## Deliberate breaks

Each in a copy of the tree under `var/`, one at a time, the copy put back after each; never in the tree.

**The tables and the commands** (criteria 1 and 2): `FORCE` taken off one table in the migration (`test_the_migration_adds_the_two_tables_and_changes_no_other`; the catalog's own assertion was shown by pointing it at `staff_user`, the one unforced table); `email_in_use` asked before `login_disabled`, and `no_email` after it (`test_invite_vendor_rules`, each); `login_disabled` taken out (three tests); the `.exclude` of the vendor itself dropped (six); `agent_may_execute = True` (`test_an_agent_may_only_propose`); the accountant added to the roles (`test_roles`); the system actor no longer refused (`test_the_system_actor_is_refused`, both); `no_access` taken out (two); and on the migration's test a `REVOKE` on `vendor`, a `RunPython` and a dependency on the owner's portal, each caught. The rules that live in the applied migration, the triggers, the grants and the keys, were not broken in a database: each is read in the live catalog by a named assertion, and the part said what each would read with the rule gone.

**A link** (criteria 3 and 4), in `logins.py` and `api.py`: each of the five conditions of a usable invite taken out (`test_invite_works_once`, by the kind of spent invite it names, and for the address `test_a_link_made_before_the_address_was_changed_opens_nothing`); the salt set to the owner's (`test_a_link_signed_for_one_portal_opens_nothing_of_the_other`); the entry of a taken link not written, and its payload given the link's path (`test_taking_a_link_is_recorded`, `test_link_is_stored_nowhere`); the check under the lock taken out (`test_invite_works_once`); `lock_vendor` without its lock (`test_concurrent_activation`, with no hang); `never_cache` taken off the link's endpoint, and its role check moved after the lookup and taken out (`test_taking_a_link_is_recorded`, each); the activation's payload given the password; the link's endpoint made to log the path; a reset that stores no password. Each caught, and no failing run's output held a link, a token or a password.

**Sign-in and the sessions** (criteria 5 to 8): the hashing on a refusal taken out; the prefix set to `portal:` (eight tests); `isinstance` replaced by `is_authenticated` in the session's check; `and user.is_active` taken out of it; each of the two refusals of `vendor:` in `server/accounts/` taken out; `never_cache` taken off the sign-in (eleven tests) and off the reading; `csrf_protect` taken off the sign-in; `get_username` giving the bare address (a vendor's success then unlocked the staff member of that address); the trim and the lower case taken out of the sign-in; the sign-out handed to the staff's session. Each caught.

**The readings** (criteria 9 to 11 and 13), in `invoices.py` and `api.py`: the vendor's condition made always true, in the page's statement and in the sums'; `approved` worded as received; `waiting` made of the open fragment alone; the second key ascending; `<` made `<=` in the cursor's comparison ("the pages did not end"); each of the three checks of a cursor's number taken out; an id put in the cursor; the sums made to follow the choice; a statement more for each row ("(9, 57) == (7, 7)"); a floor in the place of a half going up; a parameter that names a vendor; the check of `MAX_SAFE_CENTS` taken out; `login_email` sent whatever the state; the invite joined on the newest and not on the usable; the staff's reading with no session check; and seven more of the part's own, a reading of `vendor.is_active` in the command and in the statement and an import of the owner's portal among them. Each caught.

**The card** (criterion 12): a button for an accountant; a button with no session; **Invite** for a vendor with no email; the link kept after a reading with no usable invite, and with another; the three lines in another order; the link taken before the invite; no reading after an invite, and after **Disable**; the card's rules for paper taken out; the card made a `div.table-card` (eleven tests); a state's words written in the page; the link shown without the page's origin. Each caught.

**The vendor's screens** (criteria 14 and 15): the owner's path asked first with a test that takes `/portal-x`; the vendor's test without its slash, so that `/vendor-portals` mounts it; a rule that begins with another class; a colour written as a number; **Not paid** asking no status; **Paid** asking `waiting`; the choice kept out of the address; the page opening on **All**; "1 days"; the days line drawn where none is paid; "invoices" for one; **Load more** replacing the rows; the first page's sums kept; `formatCents` in the place of `amountText`; a 401 drawn as a failure; the association's name set as HTML; an import of the owner's portal; the owner's key for the remembered address. Each caught.

**The browser files**: TO COME.

### Not caught at first

- **`l.is_active` taken out of the fourth condition of a usable invite alone**: all 26 tests of the links passed, since no command can make an invite while a login is off. `_spent` of `test_links.py` gained a tenth kind, an invite written around the command for a login that is off, after the command is seen to refuse it; the break made again, `test_invite_works_once` failed at "spent: made while shut". The owner's portal has the same hole, and nothing of it was changed.
- **`is_active=True` taken out of the backend's lookup**: caught only by the count of the hasher's work. `test_a_login_that_is_off_does_not_sign_in_with_its_password` was added, with a login turned off around the command and its password in place; the break made again, it failed with 200 where 401 is due.
- **The check's number drawn for a transfer** (`check_number ?? reference`): only the test of text and HTML failed, by chance. "a payment is read by its own way: a check shows its number and a transfer its reference" was added, with answers that hold both and neither; the break made again, it failed.
- **"Signs in as" drawn for a state that is not active**: the test of the four states would have passed, since its readings held an address only where active. An assertion with an address beside each other state was added before the break was run, and caught it.
- **`COLLATE "C"` taken out of the order and of the cursor's comparison**: the test of the order passed, by point 3 of "Where the code was not what the spec said"; the test of the statement's words failed, and had been written for it.
- **`disabled` asked after `active` in the staff's reading**, and **an item that gains a description**: each is caught by one test alone, which reaches what the commands and the HTTP answer cannot: a login turned off by raw SQL with its password in place, and `invoices.invoices()` called by itself.

### Not broken, and why

- The append-only trigger, the grants and the keys of the two tables, in a database: they live in the migration as applied, and breaking one needs a database of its own. The assertions that read each in the live catalog are named in the part's report and in `test_tables.py`.

## Statements the reading sends

Counted in `test_a_page_of_fifty_sends_the_statements_of_a_page_of_two`, with the numbers written out: **7** for a page of two and **7** for a page of fifty. The reading's own are two, the three sums and the page. The other five are the request's savepoint and its release, the session's row, the fence and the login. A status and a cursor add none. A refused cursor sends 5, and `GET /api/vendor-portal/me` 7. The staff's reading of a vendor's access sends 6 whatever the state, one of them its own.

Two statements of every request are Django's and outside `invoices.py`: the session's, which compares its expiry with the server's clock, and the one that loads the login, which selects every column of `vendor_portal_user`, `created_at` among them. The owner's portal does the same. `test_the_reading_reads_no_created_at_and_no_clock` holds the statements that name `vendor_bill` and the code of `invoices.py` and of the endpoint.

## The browser files

TO COME.

## The look

TO COME.

## The gates

TO COME.

### Seconds gained

TO COME.

## Whole runs before the gates

TO COME.

## Proposed text for `CLAUDE.md`

TO COME.

## Not verified

TO COME.

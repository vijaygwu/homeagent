# Progress: owners' emails, answered by hand (`m4-2-1`)

Spec: `docs/specs/m4-2-1-owner-emails.md`. Branch `m4-2-1-owner-emails`, cut from `main` at `e417002`, in the worktree `homeagent-m4-2-1`. The builder's choices are in `docs/decision-logs/0073-m4-2-1-choices.md`.

## Where it stands

Being built. This file is kept as the build goes; the sections below are filled as each step lands.

Committed so far, in the job's order: the app with its three tables and its migration, with the fence and the checks (`0a910a3`); `sender.py` and `sheet.py` (`2002ecd`); `rules.py`, `letter.py`, `status.py` and the three commands (`25a01ba`); the four readings (`482f94b`). The tests of the first two steps are in their commits. The tests of the commands and of the readings are being written by parts and are committed after their code, each named by its step. `server/correspondence/tests/test_tables.py`, of the first commit, reads a `Literal` of the command `set_owner_email_aside`, which the third commit adds: the first two commits do not pass alone, the head does.

## Found while the build went

1. **Criterion 1 says "as the owner role", and the part's tests showed its three refusals as the app role.** The part that wrote the tables' tests showed that a handling with the other kind's columns, a second handling of an email and a reply whose digest is not its letter's are refused by the database, with rows written as the app role; only the tests of what is append-only acted as the owner role. A check and a key hold every role, so nothing was wrong in the database. The criterion's own words were not yet shown. The builder added `test_the_owner_role_is_held_to_the_checks_and_the_keys_too` to `server/correspondence/tests/test_tables.py`, which writes the same rows through the owner alias, and broke three rules for it in its own copy of the test database, one at a time: the key `owner_email_handling_email_uniq` dropped, the check `owner_reply_letter_sha256_check` dropped, the check `owner_email_handling_reply_of_kind_check` dropped. Each time the new test failed with "DID NOT RAISE IntegrityError"; each rule was put back from the migration's own definition, and the file's test of the catalog then passed.

## Stops, first

None so far that holds up a gate. One thing is the founder's to decide before the merge and is no stop, since the spec's table can be built as written: see "Where the code was not what the spec said", item 1.

## Where the code was not what the spec said

1. **`unit` does have a key of the company, the association and the id.** The spec's section "Tables" says: "The database does not hold that `unit_id` is a home of `association_id`: `unit` has no key of the two together and this piece changes no table of `server/tenancy/`. The command holds it." The code: `server/tenancy/migrations/0002_unit_association_key.py` gives `unit` the key `unit_company_association_id_uniq UNIQUE (company_id, association_id, id)`, which the ledger's journal lines already reference. So the reason the spec gives is not so, and the database could hold the rule with one more constraint in this piece's own migration, `FOREIGN KEY (company_id, association_id, unit_id) REFERENCES unit (company_id, association_id, id)`, which a reply with no home passes (a foreign key with a null column is not checked). The build did not add it: the spec's table says the database does not hold it and the command does, and the job's rule 6 has the builder choose nothing that changes a table. The command holds it, as written (`wrong_association`, the second refusal), and a test holds the command. It is the founder's to say whether the constraint is added before the merge; it is one line of the migration and one test.

2. **That a figure's day is the database's was held by one count of a statement, and that the home sheet's day is the database's by nothing.** The part that wrote the commands' tests said so itself: with the reply's day taken from `datetime.date.today()`, its one test that failed is the one that counts the statement `SELECT CURRENT_DATE`. No test sets a clock, so on a day when a server's clock and the database's date agree a reply reads the same whichever was asked. The builder added `server/correspondence/tests/test_no_other_clock.py`, which reads the app's own files on their syntax tree: none names a clock of the server's, none writes the database's words for a clock by hand, the database's date is asked in `rules.py` and in `api.py`, once each, through `server/portal/ownership.py`, and `sender.py` reaches the portal's condition of today and its `units_owned_today` on that module. Three breaks in a copy, one at a time: the reply's day from the server's clock failed that test and the count; the home sheet's day from the server's clock failed that test alone, and all six tests of the home sheet's reading passed; the condition of today written a second time in the sender's own statement failed that test alone, and all seventeen tests of the sender passed. So two of the three were held by no test before it.

3. **The spec names no test for "sent to no model and to no other service", nor for "the product sends nothing" on the server's side.** The page's sentence is held by a page test. For the server the builder added `server/correspondence/tests/test_sends_nothing.py`, which reads the imports of every file of the app that is no test and no migration: none imports a module that sends something out of the process or asks a model, of a list written out there (`anthropic`, `smtplib`, `requests`, `django.core.mail`, the agents' runners and their model modules among them), and the one thing taken from the model client's module is `sender_address`, in `sender.py` alone. Two breaks in a copy, one at a time, each caught: `import smtplib` in `letter.py`, and `sender_address` imported by `rules.py` as well. Its limit is its own to say: it reads imports and follows none, so a helper of another app that came to send would not be seen, and a library that is not on its list is not held. The loader of the world's file is not a file of the app and is not read by that test. The builder read its imports: the standard library, Django's transaction, the staff's model, the action layer's actor and `execute`, `agents/papers.py`, the app's models and its letter, the fence's `set_company` and the world's own modules, and nothing that sends.

## Where a brief could not be done as written, and what stands in its place

These are the builder's briefs to its parts, not the spec.

1. **Two neighbours of the table of refusals cannot both be broken.** `not_the_senders_home`, the third, needs a home named, and `figure_without_home`, the fourth, needs none; and with no home named no sheet is asked, so `no_books`, the fifth, cannot be broken beside the fourth. The test of two things broken together holds the third with the fifth and the fourth with the sixth in their place, the seven other neighbours, and thirteen pairs further apart, twenty-two cases (`test_with_two_things_broken_the_earlier_of_the_table_is_refused` of `server/correspondence/tests/test_refusals.py`).
2. **`auto` cannot be set for the two person-only commands with `set_autonomy_level`**, which ends `validation_error` for them, and a test holds that. `suggest` and `off` are set with the command, and the stored `auto` is a row written by raw SQL, as the lender's and the inbox's tests write theirs: the action layer reads such a row as `suggest`.
3. **A reply with a home that is not the sender's is refused with or without a figure**, by the table's third row. So "the same reply without the figure is carried out" holds once no home is named either, and the test shows both: still refused with the home, carried out with a section and no home.
4. **An approval of a proposal whose letter has changed.** With no clock set, a figure that changed ends `figure_changed`. The test proposes with the digest of the letter as it read the day before, written out with yesterday's day, and holds `another_letter`; and holds `figure_changed` for a proposal a payment overtook. `approve_proposal` ends with the inner code and leaves the proposal waiting.
5. **The unique keys were not dropped under the test that commits.** Two committed handlings of one email could never be deleted, so the key could not be put back. The keys were dropped in the rolled-back tests of the tables, and each was caught there.
6. **The builder told the part that wrote the loader that the development database was migrated, and it was not.** `make up` had run at the start of the build, before the app existed, so the development database held the migrations of `main` and not this piece's; the migration had been applied to the test databases alone. The part found `[ ] 0001_initial` there, did not migrate a database that was not its own to migrate, ran the full file on copies of its own that it migrated, and said so first. The builder then ran `make up`, which applied `correspondence.0001_initial` to the development database with the world and its documents loaded, and ran the real targets itself: "The world's file", below.
7. **The development server had stopped, and the builder did not see it for two hours.** Its worker restarted at the moment `server/homeagent/settings.py` first named the new app, failed with "No module named 'correspondence'" and took the server down with it (exit 3). The builder had written the app's folder before it changed the settings, so the likely cause is that the container did not yet see the new folder through the laptop's file sharing; the builder saw the log's line and not the cause. Nothing of the build asked the running server in that time: the tests and the make targets run in containers of their own. `make up` started it again from the tree as it stands, and it is healthy.

## What the spec did not say

1. **The letter's reading answers the read-only role as it answers any staff member.** The spec says the read-only role "sees the list and an email and is offered no button", and says nothing of the fourth reading. As built it stands behind a staff session and nothing more: a read-only staff member who sends it by hand is answered 200 with the letter, its digest and its day, or 409 with the code and the detail, and nothing is stored. It is a reading. The figures it can hold are the home's sheet's, which the third reading gives the read-only role as well; a test holds that every staff role opens the three other readings alike. `test_the_letters_reading_answers_every_staff_role_the_read_only_one_too` of `server/correspondence/tests/test_who_reads.py` holds what is built; if the founder wants the fourth reading kept to the three roles that may reply, that one test goes and the reading gains a check of the role.
2. **An agent's proposal of one of the two person-only commands leads from Work to the Audit log's page, as every proposal with no page of its own does.** Its thing names the email and links to it. Where such a proposal is decided is the second piece's, with its agent (work rule 3), and this piece adds no page for it.

3. **On a copy where a visitor took an email in under a key of the world's, every later release adds one refused entry to the Audit log.** The spec has the loader look first at the email "for a reply's line and a setting aside's line", and take an email in "under the line's `key` as its `source_key`", with a call that ends `duplicate` no failure of the load. Built so, the loader sends that email's line again at every load, the call is refused again as `duplicate`, and its entry is written again: such a load executes nothing, ends well and names the email's lines as passed over, as criterion 17 asks, and adds one `rejected_invalid` entry each time. A test pins it. The spec says of a second load that it executes nothing, and gives its count of audit entries for a copy no person has used. Looking first for an email's line too, by its source key, would spare the entry and is not what the spec's words say; it is the founder's to say.
4. **An amendment recorded in the moment between the loader's look and its call fails that release once.** The loader passes a reply's line over where its section is replaced when it looks. Where a person records the amendment after the look and before the call, the command refuses `replaced_source`, which is none of the three codes the spec names as no failure, and the load exits 1; the next release passes the line over and ends well. Built as the spec's words have it, and not tested: it cannot be brought about without a second thread between the two.
5. **`verify_owner_emails` does not hold a reply's `as_of`**, for which the file has no value, and takes the titles and the headings of a letter from `documents.jsonl` and not from the database, so that a stored letter is held to what the world's files give.

## Where the build read the spec's words one way

1. **"Each of another home" is read of the first row of the table alone, where the spec writes it.** The six senders of the first row are owners of six different homes. The rows after it take "the first people, by key, who fit the row and are not yet a sender in the file", a co-owner of an earlier sender's home among them. So at seed 1 the file holds three pairs of co-owners: `owner-mail-007` and `008` (`person-000415` and `000416`, both of `unit-002-0001`), `005` and `010` (`person-000006` and `000007`, of `unit-001-0005`), and `013` and `014` (`person-000010` and `000011`, of `unit-001-0008`). Each of them owns exactly one home and reads `owner_of_one`. Read the other way, with every row of single-home owners held to homes no earlier sender owns, emails `008`, `010`, `011`, `013`, `014` and `015` would be from `person-000417`, `000009`, `000010`, `000012`, `000014` and `000015`, and the file's hash would be `150ccb78e800c5a499562f95d84eef67fd77248100457e333924c1771d75d719`; that file was worked out in a scratch run and is not pinned. The file is one for every copy once it is on `main`, so the founder may want to say which is meant before the merge: the change is one flag of `ROWS` in `server/world/owner_mail.py`, the test's own rule, and the two pins.
2. **"Exactly one home" is one home in the whole world, and that home of the row's association**, since the product's rule of a sender reads every home a person owns and gives `owner_of_one` only then. "Owns none" is read the same way. At seed 1 nobody owns homes of two associations, so both readings give the same file; a world changed by hand in a test holds the choice.

## The world's file

`owner-emails.jsonl` for seed 1 at full scale is pinned at `fc8a14a0aafd7086501497211a1ddca47b8cf019a5e174995f628edf0b3025e0` (`OWNER_EMAILS_SHA256` of `server/world/owner_mail.py`): 17 emails, 4 replies and 1 setting aside, 22 lines. The builder held the file on disk to that hash and read its lines against the table below. The part that wrote the generator says it ran `make owner-emails SEED=1 SCALE=full` three times with the same bytes each time and the three files it reads unchanged; the builder ran the part's tests again, which write the file twice and hold the three files' bytes, and did not run the target three times itself.

| Key | About | Sender | Association | Fact | Day | Wording |
|---|---|---|---|---|---|---|
| 001 | fact | `person-000001` | `assoc-001` | `maintenance_windows_and_doors` | 2025-03-06 | 2 |
| 002 | fact | `person-000002` | `assoc-001` | `annual_meeting_month` | 2025-03-10 | 1 |
| 003 | fact | `person-000004` | `assoc-001` | `late_fee` | 2025-03-10 | 1 |
| 004 | fact | `person-000005` | `assoc-001` | `maintenance_plumbing_within_a_home` | 2025-03-05 | 1 |
| 005 | fact | `person-000006` | `assoc-001` | `architectural_response_days` | 2025-03-03 | 2 |
| 006 | fact | `person-000008` | `assoc-001` | `late_fee_grace_days` | 2025-03-09 | 2 |
| 007 | fact | `person-000415` | `assoc-002` | `maintenance_roofs` | 2025-03-07 | 1 |
| 008 | fact | `person-000416` | `assoc-002` | `short_term_rentals` | 2025-03-10 | 1 |
| 009 | fact | `person-000739` | `assoc-004` | `annual_meeting_month` | 2025-03-09 | 1 |
| 010 | what is owed | `person-000007`, of `unit-001-0005` | `assoc-001` | | 2025-03-08 | 1 |
| 011 | a payment | `person-000009` | `assoc-001` | | 2025-03-14 | 2 |
| 012 | a fact and what is owed | `person-000003`, of `unit-001-0002` and `unit-001-0017` | `assoc-001` | `minimum_lease_months` | 2025-03-08 | 1, sentence 2 |
| 013 | a broken light | `person-000010` | `assoc-001` | | 2025-03-06 | 1 |
| 014 | a complaint | `person-000011` | `assoc-001` | | 2025-03-06 | 2 |
| 015 | thanks | `person-000012` | `assoc-001` | | 2025-03-14 | 1 |
| 016 | fact | `person-000040`, who lives in `unit-001-0033` and owns none | `assoc-001` | `maintenance_roofs` | 2025-03-06 | 2 |
| 017 | fact | none: `resident-not-on-record@example.com` | drawn as for `assoc-001` | `short_term_rentals` | 2025-03-03 | 1 |

The replies are to 001 to 004, by `staff-manager-1`, each one part that quotes the answer key's text, as `In the declaration: "a late fee of $35.00"` citing section 4.3 of `assoc-001:declaration`. The setting aside is of 015, `no_reply_needed`, by `staff-manager-1`.

**The loader and the verifier on the development database**, run by the builder with the world and its documents loaded and the migration applied. `make load-owner-emails SEED=1 SCALE=full` printed "22 lines: issued 22 commands, executed 22, replayed 0, refused 0; held 0 lines and passed over 0, in 0.140 seconds". `verify_owner_emails` printed "17 emails, 4 replies and 1 set aside are in the database as written, and 0 lines were passed over", and with `--expect-replay` it failed, as it must after a first load: "the last load_owner_emails executed 22 commands: it was to execute none". The second load printed "22 lines: issued 17 commands, executed 0, replayed 17, refused 0; held 5 lines and passed over 0, in 0.104 seconds", and the verifier then exited 0 with and without `--expect-replay`. The company then held 17 emails, 4 replied, 1 set aside and 12 not finished, 4 replies and 5 handlings, and of the three commands 17, 4 and 1 audit entries, each `executed`, the first as the system actor and the others as a staff member: 22 in all after both loads, so the second added none.

**How a line of a wording file is laid out.** A kind's file under `server/world/templates/owner_mail/` holds exactly two lines, one wording each. A line is its fields with ` | ` between them: the subject first, then one field for each paragraph of the body; the paragraphs are joined by a blank line. `also_owed.txt` holds two lines, each one sentence with no separator. The files are ASCII and hold no digit: the reader refuses one, and a test reads the files itself. `load_wordings` of `server/world/documents.py` could not serve, since it names its files from the documents' sections and checks their placeholders, so the reader is a sibling of the same name in `server/world/owner_mail.py`, which names its eighteen files from a tuple and never lists the folder.

**The spec held to the world.** The first three figures are asserted by `test_owner_mail.py`, which the builder ran; the rest of this paragraph is the part's account of what it counted, which the builder did not count again. At seed 1 at full scale: 7,183 people, each with an address, no two alike; 128 own two homes or more; 734 homes are lived in by people who do not own them; no ownership has an end; `DEMO_STEPS` replays `assoc-001`, `assoc-002` and `assoc-003` and names no other association, so `assoc-004` is the first that no step gives books; eleven, eleven and ten of the twelve facts have a source in `assoc-001`, `assoc-002` and `assoc-004`, where nine, two and one are asked; and the twelve names of `OWNER_FACTS` are the answer key's. Each is as the spec says. No fact of the twelve has two sources in a generated world and none is cited from a kind of two words, so "the first source" and "its underscores as spaces" are held only on an answer key changed by hand in a test. The world's other modules draw with `randrange` alone; this one draws three things with `choice`, as the spec names it, and a test says so in so many words.

**What the spec left open and the part chose.** At another seed or scale an email is left out one at a time, so a row can be partly filled; an email that is left out takes no draw and no key and its would-be sender stays free; a reply to an email that is left out, and the setting aside of a thanks that is left out, are left out and said. The part reports that small worlds of seeds 1 to 5 leave out the row of `assoc-004`, which they do not have; the builder did not generate them.

## The page

`web/src/pages/owner-emails/`: `OwnerEmails.tsx` (the list, the choice, the button), `EmailPane.tsx` (the seven items of an open email), `AddEmail.tsx`, `ReplyForm.tsx`, `AddSection.tsx`, `AddFigure.tsx`, `SetAside.tsx`, `notice.tsx`, `calls.ts`, `reading.ts` and `words.ts`, which holds the table of the codes' words and every sentence the spec gives. The builder read `words.ts` against the spec's section "The page" sentence by sentence: the two lines that say the product sends nothing, the sentence above the form's fields, the seven sentences of whose record an address is on, the two an open email adds, and the words of the ten codes are the spec's, to the letter. No file of the folder sets HTML. Biome, `tsc --noEmit` and the whole of Vitest pass on the builder's own run: 85 files, 1,358 tests, where `main` has 76 and 1,286. By the part's count 65 of the 72 new tests are the folder's, one is new in the shell's test, and six come of the two new rows of that test's table of routes.

**The words the spec left to the builder.**

- The question before the association is changed: "Change the association? Every source added to this reply will be removed.", with the buttons "Change the association" and "Cancel". Before the home is changed: "Change the home? Every figure of the account added to this reply will be removed.", with "Change the home" and "Cancel". Each is asked only where there is something to remove.
- The name of a section source's link under a letter, and of a section in an answer's list: "{title}, section {number}, {heading}", the parts of the letter's own line of a source in its order. A figure in a list reads "{text}: {value}".
- The choice of the list is labelled "Status". Each part of the reply's form is a group named "Answer {n}" with a heading "Sources". **Home** lists the homes and then "No home".
- The search of the documents: "Search the documents", "Search", "Add this section", "Close the search", "Searching…", "Nothing found." The figures: "Figures as of {day}", "Add this figure", "Close the figures", "Loading the figures…", "Could not load the figures."
- The form to add an email has no heading, and its own button repeats "Add an owner's email"; the button that opens it is not drawn while it is open.
- The pane: "Received" and "From"; "Finalized by {label} · {time}"; "Set aside by {label} · {time}"; "Loading the email…", "Could not load the email.", "No such email." The list: "Loading the emails…", "Could not load the emails.", "No emails to show.", and "No email waits. Show all emails".

**The tenth place's mark** is an envelope whose lower right corner is open, with an arrow that comes back out of it to the left: a reply. It is SVG in the code, hidden from assistive technology, with no text in it, and a test holds that. It has not been seen drawn yet: the browser file's photographs show it.

**One sentence of the spec could not be taken to the letter.** "For what the table does not list, a body the payload would not take, a 403, a 500 and a call that got no answer, the page takes the words the questionnaires' page has for each." That page has two sentences for a call with no answer, and the one it says of an open thing is "The questionnaire has been fetched again", which cannot be said of an email. The page takes the other pair, the list's, for all three of its forms: "The result is not known. The list has been refreshed." and "The result is not known. The list could not be refreshed.", with the button "Refresh the list", and makes them true by asking the list again together with the open email. The words for a 403, "Your role cannot do this.", and for a body the payload would not take and a 500, "Could not save. Try again.", are that page's as they are. A test of `web/src/pages/owner-emails/ReplyLetter.test.tsx` reads `web/src/pages/Questionnaires.tsx` as text and holds the four sentences to it. The other choice would be the inbox's own sentence, "The email has been fetched again."; it is three constants of `words.ts`.

**What the page does that the spec does not spell out.** The table of the codes holds eleven keys, since `duplicate` shares the first row's words. A reason of a setting aside that is none of the five is shown as it came. A thing of the kind `owner_email` shows its day after its subject, as every thing's day stands: "A second dog · Mar 5, 2025". **Add a section** with no association chosen puts the keyboard in **Association**. At twelve answers and at five sources the buttons that add are not drawn. A source that an answer holds is not added to it twice. **Note** is drawn for "Other" alone.

**Seen while the page was built, and not this piece's.** `web/src/pages/InvoiceInboxNextStep.test.tsx`, "every refusal of the ledger's command…", ran past Vitest's 5,000 ms in three of the part's whole runs while five other parts shared Docker, and took 4,933 ms on the untouched tree in the part's first run. It passed in the part's last two runs and in the builder's own. It is near its limit on this laptop under load; the gate runs alone.

## How the build was made

The builder wrote the production code of the server in its own session: the app, its models and its migration, `sender.py`, `sheet.py`, `status.py`, `letter.py`, `rules.py`, the three commands, the four readings, the kind of work, the shell's count and what the audit log names. Parts, each an agent of the builder's with a brief that carried the job's rules, a copy of the test database of its own and no right to commit, wrote the tests of each step, the world's file with its loader and its verifier, and the page. The builder read each part's work, ran its tests again and made every commit.

## Deviations from the job's rules

(Filled as the build goes.)

## Edits to existing tests

(Filled as the build goes.)

## The acceptance criteria, each with its test

(Filled as the build goes.)

## Deliberate breaks

(Filled as the build goes.)

## Statements the readings send

Counted in tests, with every statement a request sends, as the invoice emails' test counts. Five of them are every signed-in request's: the savepoint and its release, the session's row, the company's setting and the signed-in person's row.

- **The list, `GET /api/owner-emails`**: 9 for a page of two and 9 for a page of fifty, 4 of its own: the page, its handlings, the people of all its addresses and their homes of today. The same under `waiting`, under `new`, under `replied` and for a last page that is not full (`test_a_page_of_fifty_sends_as_many_statements_as_a_page_of_two` of `server/correspondence/tests/test_list.py`). The page's statement names no `body`: the part that wrote the readings' tests saw that it read every column, the text among them, for rows that send none, and the builder made the list defer it and added `test_the_list_reads_no_text_of_an_email`, which failed in a copy with the change taken back.
- **`senders_of`**: two statements for one line and for fifty, none for no line (`server/correspondence/tests/test_sender.py`).
- **The board, the queue and the shell's count**, measured twice, by two parts apart, on the fixture's company, once against `server/work/items.py` and `server/work/api.py` as `main` has them and once with the kind's two functions put out of use: the queue 24 to 26 under `all` and under `mine` and 16 to 16 under `association_id`; the board 18 to 19; the shell's count 19 to 21. So the queue gained 2, the kind's count and its first items, where the scope holds the items of no association, and none under an association; the board gained 1; and the shell's count gained 2, the board's one and the count of its own list. With 30 owners' emails the three numbers are what they are with none (`server/correspondence/tests/test_work.py`). No existing test pinned one of the three numbers; `server/work/tests/test_waiting.py` holds the shell's count to the board's, and its `- 1 + 2` became `- 1 + 3`.
- **The Audit log's list with its things**: the same number for two entries of the three commands as for fifty (`server/correspondence/tests/test_things.py`).
- **The home's sheet**: not fixed, and one home's: one statement for the balance and one for each page of twenty charges and payments until the newest of each kind is found or the list ends. Two where both stand on the first page, four where the newest charge stands on the third (`server/correspondence/tests/test_sheet.py`).

## The migration

`makemigrations --check --dry-run` says "No changes detected" of the tree with the app's models and its one migration.

## The gates

(Filled at the end.)

## The look

(Filled at the end.)

## Proposed text for `CLAUDE.md`

(Filled at the end.)

## Not verified

(Filled at the end.)

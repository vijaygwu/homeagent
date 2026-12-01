# Progress: owners' emails, answered by hand (`m4-2-1`)

Spec: `docs/specs/m4-2-1-owner-emails.md`. Branch `m4-2-1-owner-emails`, cut from `main` at `e417002`, in the worktree `homeagent-m4-2-1`. The builder's choices are in `docs/decision-logs/0073-m4-2-1-choices.md`.

## Where it stands

Being built. This file is kept as the build goes; the sections below are filled as each step lands.

Committed so far, in the job's order: the app with its three tables and its migration, with the fence and the checks (`0a910a3`); `sender.py` and `sheet.py` (`2002ecd`); `rules.py`, `letter.py`, `status.py` and the three commands (`25a01ba`); the four readings (`482f94b`). The tests of the first two steps are in their commits. The tests of the commands and of the readings are being written by parts and are committed after their code, each named by its step. `server/correspondence/tests/test_tables.py`, of the first commit, reads a `Literal` of the command `set_owner_email_aside`, which the third commit adds: the first two commits do not pass alone, the head does.

## Found while the build went

1. **Criterion 1 says "as the owner role", and the part's tests showed its three refusals as the app role.** The part that wrote the tables' tests showed that a handling with the other kind's columns, a second handling of an email and a reply whose digest is not its letter's are refused by the database, with rows written as the app role; only the tests of what is append-only acted as the owner role. A check and a key hold every role, so nothing was wrong in the database. The criterion's own words were not yet shown. The builder added `test_the_owner_role_is_held_to_the_checks_and_the_keys_too` to `server/correspondence/tests/test_tables.py`, which writes the same rows through the owner alias, and broke three rules for it in its own copy of the test database, one at a time: the key `owner_email_handling_email_uniq` dropped, the check `owner_reply_letter_sha256_check` dropped, the check `owner_email_handling_reply_of_kind_check` dropped. Each time the new test failed with "DID NOT RAISE IntegrityError"; each rule was put back from the migration's own definition, and the file's test of the catalog then passed.

## Decided by the founder's session on 2026-12-01

The founder's session read this file at `045fbc7` and decided its open points while the build went on. Each decision is as it was sent; what the builder then did stands under it.

1. **The database holds that a reply's home is its association's. Add it.** The key `unit_company_association_id_uniq UNIQUE (company_id, association_id, id)` is on `main`, and `server/ledger/migrations/0005_bank.py` is the house pattern for referencing such a key, so the spec's sentence in "Tables" gave a reason that is not so. `owner_reply` gains, in this piece's one migration, the constraint `FOREIGN KEY (company_id, association_id, unit_id) REFERENCES unit (company_id, association_id, id)`, named in the manner of the migration's other constraints, with its reverse; the docstring of `OwnerReply` is brought to it; the command keeps `wrong_association` as its second refusal and its test stays as it is, so the command and the database both hold the rule. Tests in the tables' file: a reply that names a home of another association of the same company is refused by the database, as the app role and as the owner role, and a reply with no home is taken. One deliberate break in the builder's copy of the test database. Then the migration's back, forth and hashes with the constraint in it, and what `makemigrations --check` says.
2. **"Each of another home": as built stands.** The words are the first row's alone, and the rule "the first people, by key, who fit the row and are not yet a sender in the file" decides every other row. The three pairs of co-owners stay, the pin `fc8a14a0…` stays, and `ROWS` is not changed.
3. **The letter's reading answers the read-only role: as built stands.** It is a reading, stores nothing, and holds no figure the home sheet's reading does not give that role. The test is kept.
4. **The loader's one refused entry at each release, where a visitor took an email in under a key of the world's: as built stands.** The test that pins it is kept, and it is written among the known limits of the proposed text.
5. **`replaced_source` becomes a fourth code that is no failure of the load.** Where a reply's call ends `rejected_invalid` with `replaced_source`, the loader names the line as passed over and leaves the email not finished, exactly as it does where it saw the section replaced when it looked, and the load ends well: a release must still end well where a person recorded an amendment. A test in which the loader's look is replaced by a stand-in that says the section stands while an amendment has replaced it, so that the call is sent and refused: the load exits well, the report names the line as passed over, the email holds no handling, and a second load sends nothing for that line. One deliberate break, the code taken out of the list.
6. **The two stops are lifted.** In `scripts/check_photograph_readings.sh`, line 35, "the last step of the demo" becomes "the 69th step of the demo", and nothing else in that script. In `server/agents/tests/test_photograph_readings_demo.py`, `test_the_step_is_the_demos_last` is renamed `test_the_step_is_the_demos_69th`, a name that stays true when later pieces add steps after it, with no assertion changed, and the five docstrings that cite the old name are brought to the new one and nothing else in their files. Each of the seven edits is in the table of edits to existing tests, by file and line.

What the builder did for each is under "What was built for the founder's decisions", next.

## What was built for the founder's decisions

1. **The key is in.** `owner_reply` holds `owner_reply_unit_id_same_association`, `FOREIGN KEY (company_id, association_id, unit_id) REFERENCES unit (company_id, association_id, id)`, named as the ledger names its own (`owner_charge_unit_id_same_association`), in `server/correspondence/migrations/0001_initial.py`, with its reverse, beside the two-column key of the same company, which stays. The docstrings of `OwnerReply` and of the models' module say so, and so do the comment at the second refusal in `server/correspondence/rules.py` and the docstring of `one_of_each` in `server/correspondence/tests/raw_rows.py`. The command's second refusal and its test in `server/correspondence/tests/test_refusals.py` are as they were, to the character. New in `server/correspondence/tests/test_tables.py`: `test_the_database_holds_a_replys_home_to_its_association`, in which the database refuses, by that key's name, a reply that names an association and a home of another association of the same company, either way round as the app role and once as the owner role in a company of the test's own, and takes a reply with a home of its own association and a reply with no home under either association; the test of the catalog holds the key by its name and its definition, and its count of the keys and checks of `owner_reply` went from 14 to 15. The break: the key dropped by one statement as the owner role in the builder's copy of the test database; the new test failed with "DID NOT RAISE IntegrityError" and the test of the catalog on the names; the key was put back from the migration's own definition and the two files then passed, 13 tests. On a database rebuilt from the migration the app's tests, but the one file that commits, and the five files that ask a row of every fenced table passed, 340, with one failure that was the catalog's own count as that run had collected it, 14 where the list holds 15, which was then brought. No truncate and no delete of a test moved. `makemigrations --check --dry-run` says "No changes detected" with the key in the migration. The migration taken back and applied again with the key in it is under "The migration". Committed as `3709547`.
2. **As built stands.** `ROWS` and the pin are as they were.
3. **As built stands.** The test is kept.
4. **As built stands.** The test that pins it is kept, and it stands among the known limits of the proposed text.
5. **The fourth code is in.** `NO_FAILURE` of `server/world/owner_mail_load.py` holds `replaced_source` after the three, and the module's head and the help of `manage.py load_owner_emails` say so. The line of such a call reads in the report as a line the load saw replaced when it looked, by the same reason, and its email holds no handling. As with the three other codes, the email is then one whose later lines are passed over; no later line of the world's file names the email of a reply, so no branch was written to tell the two apart and none could be tested. `test_an_amendment_between_the_look_and_the_call_is_no_failure_of_the_load` of `server/world/tests/test_owner_mail_copies.py` puts a stand-in in the place of the load's look, which reads the sections as the load does and says that none is replaced, while an amendment has replaced the section the first reply cites: the call is sent and the command refuses it with `replaced_source` and "part 1, source 1"; the load exits 0 and says "issued 21 commands, executed 20, replayed 0, refused 1; held 0 lines and passed over 1"; the report names line 17 as passed over; the email holds no handling; the check passes; and a second load, with the load's own look, says "issued 16 commands, executed 0, replayed 16, refused 0; held 4 lines and passed over 1", writes no audit entry and names the line again. Two breaks in a copy, one at a time. The code taken out of the list: that test failed, and it alone, on the load's exit, with "finalize_owner_reply ended rejected_invalid (replaced_source), at line 17 of 21". The look left out, to see that a look that is missed is still caught now that it no longer fails a load: that test and `test_an_amendment_before_the_first_load_leaves_its_email_not_finished` both failed, each on a call that was sent and refused where none is to be sent. Committed as `e2e521e`.
6. **Both are done**, each one line: the comment of `scripts/check_photograph_readings.sh` at line 35, the test's name at line 546 of `server/agents/tests/test_photograph_readings_demo.py`, and the five docstrings, at `server/world/tests/test_vendor_records_demo.py:131`, `test_staff_names_demo.py:141`, `test_inspections_demo.py:277`, `server/agents/tests/test_return_by_demo.py:171` and `server/signoffs/tests/test_demo.py:312`. The old name stands nowhere in the server, the scripts or the screens; the progress files of three earlier pieces cite it as it then was and were left. The renamed test passes. Committed as `6f23fb9`.

## Stops, first

None holds up a gate, and the two the builder had named were lifted by the founder's session (decision 6, above).

One place is left that says what is no longer so, and the builder did not change it, since the founder's first decision has the command's test stay as it is: the docstring of `test_a_home_of_another_association_is_refused` in `server/correspondence/tests/test_refusals.py`, line 145, says of the rule "which the database does not hold and the command does". The database now holds it as well. What it needs: "which the database holds as well, and the command refuses first". No assertion of the test rests on the clause.

## Where the code was not what the spec said

1. **`unit` does have a key of the company, the association and the id.** The spec's section "Tables" says: "The database does not hold that `unit_id` is a home of `association_id`: `unit` has no key of the two together and this piece changes no table of `server/tenancy/`. The command holds it." The code: `server/tenancy/migrations/0002_unit_association_key.py` gives `unit` the key `unit_company_association_id_uniq UNIQUE (company_id, association_id, id)`, which the ledger's journal lines already reference. So the reason the spec gives is not so, and the database could hold the rule with one more constraint in this piece's own migration, `FOREIGN KEY (company_id, association_id, unit_id) REFERENCES unit (company_id, association_id, id)`, which a reply with no home passes (a foreign key with a null column is not checked). The build did not add it at first: the spec's table says the database does not hold it and the command does, and the job's rule 6 has the builder choose nothing that changes a table. The builder wrote the difference here and built the command's refusal as written. The founder's session then decided that the database holds it too (decision 1, above), and the key is in the migration.

2. **That a figure's day is the database's was held by one count of a statement, and that the home sheet's day is the database's by nothing.** The part that wrote the commands' tests said so itself: with the reply's day taken from `datetime.date.today()`, its one test that failed is the one that counts the statement `SELECT CURRENT_DATE`. No test sets a clock, so on a day when a server's clock and the database's date agree a reply reads the same whichever was asked. The builder added `server/correspondence/tests/test_no_other_clock.py`, which reads the app's own files on their syntax tree: none names a clock of the server's, none writes the database's words for a clock by hand, the database's date is asked in `rules.py` and in `api.py`, once each, through `server/portal/ownership.py`, and `sender.py` reaches the portal's condition of today and its `units_owned_today` on that module. Three breaks in a copy, one at a time: the reply's day from the server's clock failed that test and the count; the home sheet's day from the server's clock failed that test alone, and all six tests of the home sheet's reading passed; the condition of today written a second time in the sender's own statement failed that test alone, and all seventeen tests of the sender passed. So two of the three were held by no test before it.

3. **The spec names no test for "sent to no model and to no other service", nor for "the product sends nothing" on the server's side.** The page's sentence is held by a page test. For the server the builder added `server/correspondence/tests/test_sends_nothing.py`, which reads the imports of every file of the app that is no test and no migration: none imports a module that sends something out of the process or asks a model, of a list written out there (`anthropic`, `smtplib`, `requests`, `django.core.mail`, the agents' runners and their model modules among them), and the one thing taken from the model client's module is `sender_address`, in `sender.py` alone. Two breaks in a copy, one at a time, each caught: `import smtplib` in `letter.py`, and `sender_address` imported by `rules.py` as well. Its limit is its own to say: it reads imports and follows none, so a helper of another app that came to send would not be seen, and a library that is not on its list is not held. The loader of the world's file is not a file of the app and is not read by that test. The builder read its imports: the standard library, Django's transaction, the staff's model, the action layer's actor and `execute`, `agents/papers.py`, the app's models and its letter, the fence's `set_company` and the world's own modules, and nothing that sends.

4. **The builder changed a reading's docstring and did not write the generated files again; the gate's own check said so.** When the list stopped reading an email's text (`f96105c`), a sentence was added to the docstring of `list_owner_emails`. An endpoint's docstring is its operation's description in `web/openapi.json` and in `web/src/api/schema.d.ts`, and the two had been written by `make types` before that sentence. The first run of `make check` in its own order ended in 7 seconds at its second step, `git diff --exit-code` of the two files, with exit 2: one description differed in each, and no type. `make types` had written both as the gate's first step; the builder committed what it wrote (`4ac4767`) and started the gate again. The job's rule 17 says to run `make types` and commit what it wrote before a gate; the builder had run it, and then changed the docstring. Nothing else of the schema had moved: the founder's decisions changed a migration, a loader, comments and tests, and none of them a reading or a payload.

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

## The five browser files brought to ten links

`web/e2e/zz-work.spec.ts`, `zz-navigation.spec.ts`, `zz-rows.spec.ts`, `zz-names-and-records.spec.ts` and `zz-small-window.spec.ts` hold ten links where they held nine: a count of nine is ten, Staff is the tenth and the Audit log the ninth where a file places them, "nine" is "ten" in the comments and in one test's title, and three lists of the links' names gain **Owner emails** in the seventh place, the list of `zz-navigation.spec.ts` as a row of the label, the address and the page's title, which the file's walk then follows as it follows the other nine. Nothing else of them changed, as the spec has it.

The part that brought them made two edits more, said so first, and the builder took both back, since the spec says of these files "Nothing else of them changes" and each test passes without them:

- `zz-rows.spec.ts` holds a second list, of the links that show no count, and **Owner emails** had been added to it. It is as it was: Today, Associations, Vendors, Agents, Audit log and Staff. So the tenth link stands in neither of that test's two groups. It shows no count when these files run, since the company holds no owner's email then; no browser file under `web/e2e/` says so, and this piece's own browser file reads the count where there is one.
- `zz-small-window.spec.ts` loads afresh, at 390 by 844, "each of the five places whose link stands past the row's first four", and `/owner-emails` had been added as a sixth. It is five again. The seventh link stands past the first four as well and is not loaded there; this piece's own browser file opens its page at that size.

No other browser file holds the links as a list, a count or an index, by the part's search of the four folders. The positions the five files hold are measured from the layout and none is written out from a link's place. The files were not run when they were brought: the gate's own run of them is in "The gates". `tsc --noEmit` does not read `web/e2e/`, since `web/tsconfig.json` names `src` and `vite.config.ts` alone, so only Biome and the run itself hold them.

Six comments elsewhere in the screens still said "the nine links", and the builder brought each to ten: `web/src/App.test.tsx:172`, `web/src/pages/Today.test.tsx:418` and `420`, `web/src/pages/AgentRuns.test.tsx:585`, `web/src/pages/Work.test.tsx:787` and `web/src/styles.css:5290`.

## How the build was made

The builder wrote the production code of the server in its own session: the app, its models and its migration, `sender.py`, `sheet.py`, `status.py`, `letter.py`, `rules.py`, the three commands, the four readings, the kind of work, the shell's count and what the audit log names. Parts, each an agent of the builder's with a brief that carried the job's rules, a copy of the test database of its own and no right to commit, wrote the tests of each step, the world's file with its loader and its verifier, and the page. The builder read each part's work, ran its tests again and made every commit.

## Deviations from the job's rules

(Filled as the build goes.)

## Edits to existing tests

No existing test was skipped or deleted, no assertion was taken out or made looser, and no check was silenced. The builder read every line the parts removed or replaced in an existing test, in the diff, before it was committed. Lines are as the files have them at the head: they are the parts' own, written as each part ended, and the builder held 23 of them, across the tables, to the files at the head, where each stood as written; it did not hold every one. The first table holds counts and exact lists that moved only because of what this piece adds. The second holds every edit that goes beyond a count or a list, each with why nothing is lost. The third holds the seven edits the founder's session asked for.

### 1. A count or an exact list

| File | Lines | Was, and is | Why |
|---|---|---|---|
| `server/tenancy/tests/test_fence.py` | 214-221 | `FENCED_TABLES` gains `owner_email`, `owner_reply` and `owner_email_handling`, each `("company_id", 0)` | three tables; the fixture gains no row |
| `server/tenancy/tests/test_fence.py` | 402-414 | `SAME_COMPANY_REFERENCES` gains the seven references of the two tables that name a row | three tables |
| `server/ledger/tests/test_registry.py` | 137, 151 | "the ten command packages" is "eleven"; the tuple gains `"correspondence.commands."` | the app's commands |
| `server/signoffs/tests/test_things.py` | 100-101, 115-116, 226-227 | `KINDS` and `PAGES` each gain `"owner_email"` last, and the docstring's words say so | a thing's kind and its page |
| `server/signoffs/tests/test_does_not_block.py` | 160-161, 179 | the kinds of work written out gain `"owner_email"` last, and the docstring's words say so | a kind of work |
| `server/world/tests/test_inspection_cases.py` | 1463 | `len(offsets) == 9` is `== 10` | one more stream's offset in `server/world/params.py` |
| `server/work/tests/support.py` | 26, 38, 58 | `KINDS` gains `"owner_email"` last; "nine" is "ten" in a comment and a docstring | a kind of work; 47 tests read this list |
| `server/work/tests/test_due_first.py` | 400, 450, 461-466 | the set of the shell's keys gains `"owner_emails"`; "three counts" is "four" in a docstring and a comment | the shell's fourth count |
| `server/work/tests/test_photographs_line.py` | 91, 102, 331 | `NINE_KINDS` gains `"owner_email"` last, under its old name; `len(get_args(work_api.TargetPage)) == 10` is `== 11`; "nine" is "ten" in a comment | a kind of work; a target's page |
| `server/work/tests/test_things.py` | 518, 1899, 1920 | the set of a thing's kinds gains `"owner_email"`; "eight" is "nine" and "nineteen" is "twenty" in two comments | a kind of work; a thing's kind |
| `server/work/tests/test_totals_and_lines.py` | 279-280, 284, 288, 312, 314, 324 | three written-out totals gain `"owner_email": 1`; `of_none` gains it; `unplaced` is 5 where it was 4, twice | the one owner's email the test now makes (second table) |
| `server/work/tests/test_violations_line.py` | 57, 68, 241, 270 | `NINE_KINDS` gains `"owner_email"` last; the tuple held against `TargetPage` gains `"owner_email"`; "nine" is "ten" in a comment and a docstring | a kind of work; a target's page |
| `server/work/tests/test_waiting.py` | 1, 4, 58, 62, 178-179, 182, 198, 208, 229-234, 238-243, 247-252, 281-286, 312-317, 328-333, 339-344, 402, 445, 448, 478, 481 | the set of keys gains `"owner_emails"`; seven written-out answers gain `"owner_emails": 0`; `len(counts) == 9` is `== 10`; `- 1 + 2` is `- 1 + 3`, twice; "three" is "four", "nine" is "ten" and "two lists" is "three" in docstrings and comments | the shell's fourth count; a kind of work; the count asks one list more |
| `server/world/tests/test_load_demo.py` | 65, 103, 215-216, 428, 529, 943-944, 974, 977, 1020, 1022, 1024, 1034, 1040, 1046, 1052-1053, 1090, 1127, 1159-1160, 1213 | `STEPS = 69` is 71; the lists of the steps, of those that write a report, of the reports removed between runs and of the steps' names gain the two; "of 69" is "of 71" in the lines `load_demo` prints; the values of `--steps` gain 71, the refused one is 72 where it was 70, and the steps a failure is tried at gain 70 and 71 | two steps of the demo |
| `server/world/tests/test_vendor_records_demo.py` | 50, 153, 230-239, 242, 253, 256-257 | `ALL = 69` is 71; 8 lines after the piece's own are 10; the sum of entries gains `OWNER_EMAILS`; a slice from the end moves by two; the list of printed lines gains the two steps | two steps of the demo |
| `server/world/tests/test_staff_names_demo.py` | 51, 157, 237-239, 241 | the same: 71, 5 is 7, the sum, the slice | two steps of the demo |
| `server/world/tests/test_demo_year_and_packet.py` | 78, 315 | 71; the sum gains `OWNER_EMAILS` | two steps of the demo |
| `server/world/tests/test_inspections_demo.py` | 76, 126, 138, 165, 293, 397-410, 415, 421-426, 674 | 71, also in a pattern; the reports and the steps that executed nothing gain the load's; 1 is 3; the printed lines and the counter of commands gain the two steps; `len(EXECUTED_NOTHING) == 20` is 21 | two steps of the demo |
| `server/agents/tests/test_lender_demo.py` | 70, 383, 394, 397, 413-415 | 71; the sum; two slices move by two; the printed lines gain the two steps | two steps of the demo |
| `server/agents/tests/test_return_by_demo.py` | 60, 184, 266-268, 270, 273-274 | 71; 7 is 9; the sum, twice; a place from the end moves by two | two steps of the demo |
| `server/agents/tests/test_report_demo.py` | 60, 297, 308, 318, 332-334, 491 | 71; the sum, twice; two slices move by two; the printed lines gain the two steps | two steps of the demo |
| `server/agents/tests/test_close_demo.py` | 69, 218-228, 231, 237, 248, 251-252 | 71; the sum; two slices move by two; the printed lines gain the two steps | two steps of the demo |
| `server/agents/tests/test_runs_demo.py` | 50 | 71 | two steps of the demo |
| `server/agents/tests/test_photograph_readings_demo.py` | 83, 571-575, 666-677, 680, 770 | 71; the steps after the 68 gain the two; `MATCHINGS + READINGS == 146` and `gained(ran) == 146` are `MATCHINGS + READINGS + OWNER_EMAILS == 167` and `== 167`, with `READINGS == 118` as it was; the last printed lines are four where they were two; two counters of commands gain the piece's | two steps of the demo |
| `server/signoffs/tests/test_demo.py` | 63, 329, 413, 416, 422, 567, 593, 627 | 71; 3 is 5; the sum, five times; a slice moves by two | two steps of the demo |
| `web/src/inboxFiles.test.ts` | 104-115, 119 | the last eight lines of `make check` are ten, with the script and this piece's browser run before the inbox's; four runs are five | the end of the gate |
| `web/src/closeDeskFiles.test.ts` | 79-90, 92 | the same | the end of the gate |
| `web/src/inspectionFiles.test.ts` | 135-146, 151 | the same; the file's own run is still the third | the end of the gate |
| `web/src/commands.test.ts` | 132-139, 232, 317-321, 380, 416, 444, 475-477 | the table gains the three commands' rows; 66 is 69; 70 is 73, four times; 140 is 146 | three commands and their six phrases |
| `web/src/work.test.ts` | 71-78, 84, 228 | the table gains `owner_email`; "nine" is "ten" in a title; the pages gain `owner_email` | a kind of work; a target's page |
| `web/src/states.test.ts` | 200-206, 240, 651, 802 | the table gains `ownerEmail`; 71 is 74, twice; the keys gain `ownerEmail` | three states |
| `web/src/words.test.tsx` | 119, 207, 261, 320, 349, 365, 523-531 | 70 is 73, three times; 140 is 146, twice; `8 + 71 + 1` is `8 + 74 + 1`; the record of work gains `owner_email` | three commands, three states, a kind of work |
| `web/src/stubFetch.test.tsx` | 18, 26, 35 | two exact answers gain `owner_emails: 0`; "three zeros" is "four" in a title | the shell's fourth count |
| `web/src/test/helpers.tsx` | 85-90 | the count `stubFetch` answers gains `owner_emails: 0` | the shell's fourth count |
| `web/src/pages/Work.test.tsx` | 584, 655, 668, 787, 803 | two lists gain `owner_email`; 9 is 10; "ten/nine" is "eleven/ten" in a title; "nine links" is "ten" in a comment | a kind of work; a place of the navigation |
| `web/src/pages/Today.test.tsx` | 418, 420, 439 | the links gain "Owner emails"; "nine links" is "ten" in two comments | a place of the navigation |
| `web/src/pages/AgentRuns.test.tsx` | 585, 609 | 9 is 10; "nine links" is "ten" in a comment | a place of the navigation |
| `web/src/App.test.tsx` | 172 | "nine links" is "ten" in a comment | a place of the navigation |
| `web/src/shell/Shell.test.tsx` | 72, 167-170, 284, 521, 1019, 1027, 1120, 1193, 1558-1608 | the links gain the seventh; the routes gain two; 10 drawings are 11; 30 routes are 32; 9 links are 10; two lists of counts and a loop of places gain Owner emails; Staff is `links[9]` where it was `links[8]`, and "the other eight places" are nine; "ninth" is "tenth" in a title | a place of the navigation; two routes |
| `web/e2e/zz-work.spec.ts` | 310, 311, 313, 333, 335 | `toHaveCount(9)` is 10; "nine" is "ten" in comments and in the test's title | a place of the navigation |
| `web/e2e/zz-navigation.spec.ts` | 30 | "nine" is "ten" in a comment | a place of the navigation |
| `web/e2e/zz-rows.spec.ts` | 540, 548 | the links' names gain "Owner emails"; "nine" is "ten" in a comment | a place of the navigation |
| `web/e2e/zz-names-and-records.spec.ts` | 335, 336, 371, 372, 374, 375, 378, 1077, 1078, 1095 | `toHaveCount(9)` is 10; Staff is `nth(9)` and the Audit log `nth(8)`; "ninth" is "tenth" in comments | a place of the navigation |
| `web/e2e/zz-small-window.spec.ts` | 30, 48, 62 | the names written out gain "Owner emails"; "nine" is "ten" in comments | a place of the navigation |

`web/src/styles.css`, line 5290, is no test: its comment's "nine links" is "ten".

### 2. Edits that go beyond a count or a list

| File | Lines | What | Why nothing is lost |
|---|---|---|---|
| `server/actions/tests/test_api.py`; `server/ledger/tests/test_registry.py`; `server/packets/tests/test_commands.py`; `server/inspections/tests/test_cross_company.py` | 19 and 176; 18 and 511; 33 and 1434; 31 and 318 | each imports this app's `one_of_each` and calls it once, beside the inspections' own, for the company the test asks a row of every fenced table of | the spec's row "Existing tests" names it: "A test that asks a row of every fenced table gains this app's `one_of_each`". The spec's section "Fixture" names one such test; the code has four |
| `server/work/tests/test_photographs_line.py` | 318, with the docstring at 304-309 | `KINDS[-1] == KIND` is `KINDS[8] == KIND` | the kind is still held to its place, the ninth, and to its constant; the line before holds the whole list of ten, and `LINE_KINDS[-1] == KIND` is as it was. The piece before did the same for `violation_to_notice` |
| `server/work/tests/test_inspection_things.py` | 304, 305, with the docstring at 281-285 | `ThingKind[-4:]` is `[15:19]` and `ThingPage[-1]` is `[9]` | the four kinds and the page are held to the places they had and have; a kind put before or among them still fails |
| `server/work/tests/test_violations_line.py` | 237-239 | words of a docstring: "and the owners' emails" came after it too | no assertion there is about the last place |
| `server/work/tests/test_totals_and_lines.py` | 213-225, with the docstring at 162-166 | `_work_of_every_kind` takes one owner's email in, as the admin | four tests hold that every kind has an item; the spec's section "Work" has the test of the board's totals gain the kind. The piece before added its photograph there the same way |
| `server/work/tests/test_things.py` | 289-301, with the comment at 256-259 | the set-up of `test_a_proposal_says_what_it_is_about` takes one owner's email in | the test asserts that every kind but `proposal` has an item with no thing |
| `server/work/tests/test_things.py` | 1825-1887 | an entry of each of the three commands in `test_an_entry_of_every_command_names_what_the_table_states`, with its row of the table | the test holds that every command of `RULES` has an entry; the reply's digest is read from the letter's reading, and the setting aside has an email of its own, since an email is finished once |
| `server/work/tests/test_waiting.py` | 51, 187 | `_of_the_pages` reads the fourth count from the list under `status=waiting`, as it reads its two neighbours | the test compares whole dictionaries; the count is read from its page and not written as a 0 |
| `server/world/tests/test_load_demo.py` | 52, 76, 333-340, 349, 571-572 | the stub of the 71st step writes its report, as the stubs of the 61st, 64th and 68th do, and the older report is removed for it in the test of an older run | the 71st step writes a report that `load_demo` reads under `--expect-replay`; without the stub every test under that flag would stop at it |
| `server/world/tests/test_load_demo.py` | 953-954 | `len(lines[INSPECTION_STEPS:]) == 1` is two assertions: one step from the inspections' to the readings', and two after it | the one step is still held to one |
| `server/agents/tests/test_photograph_readings_demo.py` | 589-598 | `last = demo.DEMO_STEPS[-1]` is `the_step = demo.DEMO_STEPS[BEFORE]`, with one assertion more, that it is the seed, and the three assertions that were there | the step is held where it stands, with all that was held of it |
| `server/world/tests/test_inspections_demo.py` | 599 | the test's name holds 71 where it held 69 | the number is the count of the steps; the piece before moved it from 68 |
| `server/world/tests/test_inspections_demo.py`; `server/agents/tests/test_photograph_readings_demo.py` | 112-121, 393-394, 428; 102-111, 683 | constants `OWNER_EMAILS_BY_COMMAND` and `OWNER_EMAILS`, and assertions that hold them to each other and to the sums written out | what the counters and the sums above gain, written out |
| eight files of the demo's tests | `test_vendor_records_demo.py` 67-71; `test_staff_names_demo.py` 65-69; `test_demo_year_and_packet.py` 100-104; `test_lender_demo.py` 103-107; `test_return_by_demo.py` 90-94; `test_report_demo.py` 82-86; `test_close_demo.py` 93-97; `signoffs/tests/test_demo.py` 97-101 | a constant `OWNER_EMAILS = 16 + 4 + 1` | what the sums above gain, as `INSPECTIONS` and `READINGS` are written |
| `web/src/shell/Shell.test.tsx` | 623-687, 1656-1726 | fourteen positions in a row laid out by the test, of links 100 wide with 4 between them: the row is 1,044 wide where it was 940, and opens at 574 on the Audit log and at 678 on Staff where it opened at 470 and 574; two titles and the comments say ten | each moved by 104, one link with its room, where its link stands after the seventh place; the position of a link before it, 262, is as it was. The builder worked each out again |
| `web/src/shell/Shell.test.tsx` | 1729 on | a new test: the seventh link, its address, its mark and its count | new |
| `web/e2e/zz-navigation.spec.ts` | 39 | the list of the places gains a row, the label, the address and the page's title of Owner emails | the list of the ten labels fails without it; the file's walk then follows the link as it follows the other nine |

Comments and docstrings of the demo's twelve test files that list the steps or count them were brought with their numbers: "the list's last step" is "the list's 69th step" where the agent's reading is meant, "another number of steps than 69" is 71, and "the twenty steps that write a report" are twenty-one.

Two edits a part made were taken back by the builder and are in no table: "The five browser files brought to ten links".

### 3. By the founder's sixth decision

| File | Line | Was | Is |
|---|---|---|---|
| `scripts/check_photograph_readings.sh` | 35 | "The same command is the last step" | "The same command is the 69th step" |
| `server/agents/tests/test_photograph_readings_demo.py` | 546 | `def test_the_step_is_the_demos_last` | `def test_the_step_is_the_demos_69th` |
| `server/world/tests/test_vendor_records_demo.py` | 131 | the old name, cited | the new name |
| `server/world/tests/test_staff_names_demo.py` | 141 | the old name, cited | the new name |
| `server/world/tests/test_inspections_demo.py` | 277 | the old name, cited | the new name |
| `server/agents/tests/test_return_by_demo.py` | 171 | the old name, cited | the new name |
| `server/signoffs/tests/test_demo.py` | 312 | the old name, cited | the new name |

### Left as they are, and what they now say

- `server/correspondence/tests/test_refusals.py`, line 145: "Stops, first".
- `server/agents/tests/test_lender_demo.py`, lines 214, 239 and 509, say "the list's last step" of the demo's 62nd, the questionnaire with a return-by day. It was not the last before this piece either.
- `server/work/tests/test_waiting.py`, lines 4-8 and 195-197: the docstrings say four numbers and name three of the links. `server/work/tests/test_photographs_line.py`, line 329: the comment "no page is added" stands above `== 11`; it is true of the photographs' kind.
- The constant's name `NINE_KINDS`, in two files of `server/work/tests/`, holds ten names.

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

`makemigrations --check --dry-run` says "No changes detected" of the tree with the app's models and its one migration, also with the key of a reply's home to its association in it (decision 1 of the founder's session).

**Applied, taken back and applied again, once, as the owner role, on the builder's development database with the demo loaded**, and with that key in the migration. The database was started from nothing (`make reset`, `make up`, which applied the migration), and `manage.py load_demo` loaded the whole demo: "all 71 steps ran; the company gained 27008 audit entries", in 96 seconds, its last step saying "22 lines: issued 22 commands, executed 22, replayed 0, refused 0". That was also the first whole load of the demo at full scale with the two new steps.

The rows of the tables the piece's tables reference, and of those the spec's rollback plan names, were counted and hashed as the owner role inside the company's fence, one digest of every row of a table in the order of its ids, three times:

| Table | Rows | Digest, before, after it was taken back, and after it was applied again |
|---|---|---|
| `company` | 1 | `8dae5a1739dc0520ef29d4db80bc617b`, three times |
| `staff_user` | 10 | `81b953192c43aa5f914fceca9d52d633`, three times |
| `association` | 50 | `8a7e447a5f558aa312b8fdb29518acd4`, three times |
| `unit` | 4,878 | `bc58416102f3c8a5025c567abffe5edc`, three times |
| `person` | 7,183 | `90f0404895c76e5a4d7f29a8492121b6`, three times |
| `ownership` | 5,853 | `b0b78ca06d557da24943566d79a5d44d`, three times |
| `document` | 268 | `6c0cf79ed3ca59d83961180d9ba51e17`, three times |
| `document_section` | 3,083 | `0a20c5ce82501ba59e3e197baedef802`, three times |

- **Before**: the three tables held 17 emails, 4 replies and 5 handlings; the function `correspondence_append_only` was there; the key read `FOREIGN KEY (company_id, association_id, unit_id) REFERENCES unit(company_id, association_id, id)`; the company held 27,008 audit entries, 22 of them of the three commands, and 26,998 stored results.
- **Taken back**, `manage.py migrate correspondence zero --database owner`: "Unapplying correspondence.0001_initial... OK". The three tables were gone with every row they held, which the triggers do not stop, and so were the function and the migration's record. The audit entries, 27,008 and 22, and the stored results, 26,998, were as they were.
- **Applied again**, `manage.py migrate --database owner`: "Applying correspondence.0001_initial... OK". The three tables were there with no row, the function was there, and the key read as before.
- **A load after it stores nothing.** `load_owner_emails` then exited 0 and said "22 lines: issued 22 commands, executed 0, replayed 22, refused 0; held 0 lines and passed over 0": each call was answered from the result the action layer had stored at the first load, and no handler ran. The three tables still held no row, and the audit entries and the stored results were as they were. `verify_owner_emails` then exited 1 with "22 problems", the first "owner-mail-001: the database holds no row of the line with its id". So taking this migration back loses the emails, the replies and what finished them for good on that database, as inspection rule 15 says of the inspections' tables, and it is never done on a hosted copy (inbox rule 10): a copy is rolled back by reverting the code, and keeps the tables.

The builder's development database was left in that state and was discarded by the gate's own `make reset`.

## The gates

(Filled at the end.)

## The look

(Filled at the end.)

## Proposed text for `CLAUDE.md`

(Filled at the end.)

## Not verified

(Filled at the end.)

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

## What the spec did not say

1. **The letter's reading answers the read-only role as it answers any staff member.** The spec says the read-only role "sees the list and an email and is offered no button", and says nothing of the fourth reading. As built it stands behind a staff session and nothing more: a read-only staff member who sends it by hand is answered 200 with the letter, its digest and its day, or 409 with the code and the detail, and nothing is stored. It is a reading. The figures it can hold are the home's sheet's, which the third reading gives the read-only role as well; a test holds that every staff role opens the three other readings alike. `test_the_letters_reading_answers_every_staff_role_the_read_only_one_too` of `server/correspondence/tests/test_who_reads.py` holds what is built; if the founder wants the fourth reading kept to the three roles that may reply, that one test goes and the reading gains a check of the role.
2. **An agent's proposal of one of the two person-only commands leads from Work to the Audit log's page, as every proposal with no page of its own does.** Its thing names the email and links to it. Where such a proposal is decided is the second piece's, with its agent (work rule 3), and this piece adds no page for it.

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

**How a line of a wording file is laid out.** A kind's file under `server/world/templates/owner_mail/` holds exactly two lines, one wording each. A line is its fields with ` | ` between them: the subject first, then one field for each paragraph of the body; the paragraphs are joined by a blank line. `also_owed.txt` holds two lines, each one sentence with no separator. The files are ASCII and hold no digit: the reader refuses one, and a test reads the files itself. `load_wordings` of `server/world/documents.py` could not serve, since it names its files from the documents' sections and checks their placeholders, so the reader is a sibling of the same name in `server/world/owner_mail.py`, which names its eighteen files from a tuple and never lists the folder.

**The spec held to the world.** The first three figures are asserted by `test_owner_mail.py`, which the builder ran; the rest of this paragraph is the part's account of what it counted, which the builder did not count again. At seed 1 at full scale: 7,183 people, each with an address, no two alike; 128 own two homes or more; 734 homes are lived in by people who do not own them; no ownership has an end; `DEMO_STEPS` replays `assoc-001`, `assoc-002` and `assoc-003` and names no other association, so `assoc-004` is the first that no step gives books; eleven, eleven and ten of the twelve facts have a source in `assoc-001`, `assoc-002` and `assoc-004`, where nine, two and one are asked; and the twelve names of `OWNER_FACTS` are the answer key's. Each is as the spec says. No fact of the twelve has two sources in a generated world and none is cited from a kind of two words, so "the first source" and "its underscores as spaces" are held only on an answer key changed by hand in a test. The world's other modules draw with `randrange` alone; this one draws three things with `choice`, as the spec names it, and a test says so in so many words.

**What the spec left open and the part chose.** At another seed or scale an email is left out one at a time, so a row can be partly filled; an email that is left out takes no draw and no key and its would-be sender stays free; a reply to an email that is left out, and the setting aside of a thanks that is left out, are left out and said. The part reports that small worlds of seeds 1 to 5 leave out the row of `assoc-004`, which they do not have; the builder did not generate them.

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

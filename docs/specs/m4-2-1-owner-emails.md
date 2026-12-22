# M4-2-1: owners' emails, answered by hand

The first of two pieces of the plan's second agent, "Inbox triage and reply drafts, with cited answers from governing documents". This piece builds what a person does with an owner's email and calls no model: the email is taken in and stored as it came, code says who sent it and which home they own, a person writes a reply in parts, each with the section of the association's documents or the figure of the home's account it rests on, code writes the letter from those parts, and the person finalizes it or sets the email aside. The second piece, `m4-2-2`, is the agent that drafts the parts for a person to change and finalize; it is not specified here.

## For the builder, before anything else

1. This spec was written on 2026-12-01 against `main` at `fb84655`, while the second inspection piece (`docs/specs/m4-7-2-photograph-reading.md`) was being built. It is built on a `main` that holds that piece. Every count below that says "after `m4-7-2`" was worked out from that spec and not read in code: hold each to the code before you build on it, and write the difference in the progress file. Where this spec and the code differ on what exists, the code wins. The founder's session held them to that piece's merged code on 2026-12-01, at `67b89cb`, and they stand: `KINDS` has nine names, `DEMO_STEPS` 69 steps, the shell's count sends three numbers, the photographs end at `105`, `make check` ends in four runs of the browser, the third the Inspection agent's own and the fourth the inbox's own, and `10_000_003` is above every offset of `server/world/params.py`. One thing was not foreseen: a third test holds the last lines of `make check` and the number of its browser runs, `web/src/inspectionFiles.test.ts`, and it is brought to five runs with the two this spec names.
2. Nothing here calls a model, and nothing here is an agent's. No runner, no golden file, no eval, no card on the Agents page. `m4-2-2` adds those. Do not build toward it beyond what this spec names.
3. Three things must hold whatever else. A figure of a home's account is cited in a reply only for a home the sender owns today, by the address on that owner's record, as of the database's own day, and the command holds that, not the page. An email's text, its subject and what its sender calls themself are data: stored, sent to no model and to no other service, shown as text, and read by no code but the one function that takes the address out of the sender's line. And the product sends nothing: a finalized reply is a letter a person copies and sends by their own means.
4. The pattern for almost everything exists. The inbox's tables and its three person-only commands (`server/agents/models.py`, `server/agents/handling.py`, `docs/specs/i2-a-next-step-in-the-inbox.md`) are the pattern for the tables and the commands. `finalize_lender_questionnaire` is the pattern for sources and their refusals. `make_violation_notice` and `GET /violations/{violation_id}/notice-draft` are the pattern for a letter a person makes as they read it. `server/world/staff_names.py` and `server/world/inspections.py` with their loaders are the pattern for the world's file. Read each before you write its sibling.

## Context

A management company's staff answer owners all day: may I have a second dog, who repairs my roof, did my payment arrive, what do I owe. The answer to the first two is in the association's documents and to the last two in the books, and the product holds both. Today it holds no owner's email and no reply. The world's `events.jsonl` holds 7,200 `service_request` events, each with a text an owner is said to have written; they are no emails, no code loads them, and this piece leaves them alone.

The founder added this on 2026-12-01 after reading the competitor's industry report (`docs/research/2026-12-01-competitor-industry-report.md`, `docs/decision-logs/0072`): answering owners is where that report measures its agents doing the most, and a home sends about 28 emails a year against 6 payments.

An agent needs records to propose against, as the agent that reads photographs did. This piece builds those records and the page, so that a person can do every step by hand and the second piece only adds who writes the first draft.

## Current State

Read in code on 2026-12-01, at `fb84655`.

- **Emails.** `inbound_email` (`server/agents/models.py`) holds the invoice inbox's emails: a company's, with `source_key`, `received_date`, `from_address` as written, `subject` and `body`, and no association. Its status, its handling and its runner are the invoice agent's (inbox rules 1 to 6). An owner's email must never be taken up by that runner, so it is not a row of that table.
- **The sender's address.** `sender_address(from_address)` of `server/agents/model.py` gives the address of a sender written `Name <address>` or as the address alone, in lower case. It is the one function that takes the address out of a sender's line.
- **People.** `person` (`server/tenancy/models.py`) has `full_name`, `email` (nullable, not unique, stored in lower case by the payload's validator) and `phone`. `ownership` names a person, a unit, a first day and a last day or none. `server/portal/ownership.py` says who owns which unit today, by the database's date: `units_owned_today(person_id)` gives each unit with the first day of the person's unbroken ownership, and `OWNS_TODAY_SQL` is the condition for a statement. In the world for seed 1 at full scale every person has an address, no two share one, no ownership has an end, 128 people own two homes or more, and 734 homes are lived in by people who do not own them.
- **A home's account.** `unit_figures(unit_id, owned_since, as_of)` of `server/portal/balances.py` gives `has_ledger`, `balance_cents` (above zero is owed, below zero a credit) and `brought_forward_cents`; `unit_activity(unit_id, owned_since, as_of, after, limit)` gives the charges and the payments, newest first, each with a day, a kind, a description and an amount.
- **Documents.** `read(document_id)` and `documents_of(association_id)` of `server/agents/papers.py` read a document with its sections, each with `is_replaced`. `GET /api/associations/{association_id}/document-search?q=` finds sections and says which are replaced.
- **Sources.** The payload of `finalize_lender_questionnaire` names a source as `{kind: "section", document_id, section}` (`SectionSourcePayload`) or `{kind: "figure", figure, value}` (`FigureSourcePayload`); its handler stores a figure with the `text` the data sheet gives it. It refuses `unknown_source`, `replaced_source` and `figure_changed`, each as a bare code.
- **A letter.** `notice_letter` of `server/inspections/letter.py` writes a notice, `day_in_words` there writes a day, the draft's endpoint answers 200 with the letter and its SHA-256 or 409 with the code the command would refuse with, and the command refuses a letter other than the one it was handed the digest of, and a person's call that hands it none. A letter that is too long is refused with a code of its own and not as a failure.
- **A unique key.** The action layer ends a call that breaks a unique key `rejected_invalid` with `duplicate` (`server/actions/execute.py`), and the inbox's commands rest on that for two calls that overlap.
- **Work.** `KINDS` of `server/work/items.py` has eight names, nine after `m4-7-2`. The shell's count, `GET /api/work/waiting`, sends `work`, `invoice_emails` and `questionnaires`.
- **The demo.** `DEMO_STEPS` has 68 steps, 69 after `m4-7-2`.

## Decisions proposed by the founder's session on 2026-12-01

The founder chose the item. These are the session's, for the founder to confirm.

| Question | Choice | Why |
|---|---|---|
| How many pieces | Two builds: this one, by hand, and `m4-2-2`, the agent | As inspections: the agent needs records to propose against, and the paid calls then wait on nothing here. |
| Where an owner's email is stored | A table of its own, `owner_email`, in a new app | The invoice inbox's runner takes up every email of `inbound_email` nobody has finished. An owner's email there would be coded as an invoice. |
| Who decides who sent an email | Code, by the address on a person's record, exactly | A model or a reader can be talked into a name. An address either is on a record or is not. |
| Who may be told a home's figures | The sender, where that address is on the record of a person who owns the home today | The portal's own rule (portal rule 5), asked of the portal's own module. Anyone else gets what the documents say and no figure. |
| Which day a figure is of | The database's own day when the reply is finalized, and no day a person or a page states | It is the day the portal shows the same owner. A stated day could be before the owner's first day, and would then be an earlier owner's balance. |
| What a reply is | Parts, each an answer with what it rests on, and a letter code writes from them | The same shape serves a person and, in the next piece, an agent, and a reader of the reply sees the section beside each answer. |
| Whether the product sends the reply | No | The product sends nothing (sign-off rule 6). A person copies the letter and sends it. Sending is a later piece, with the plan's email in M2. |
| Whether a sent reply is recorded | Not in this piece | It needs a table, a command and a form of its own, as `r1` gave the answer sheet. It comes with sending. |
| Whether a hosted copy takes an email from a person | Yes, through a form, as it takes a lender's questions, with a sentence in the form that asks for made-up text | Without it nobody can try the page with an email of their own writing. A hosted copy must hold nothing real, what is added is never deleted, and everyone who signs in there reads it: the form says so, on every copy. |
| Who may reply | An admin, a manager or an accountant | Half of what owners ask is about their account. |

## Proposed Change

A new app, `server/correspondence/`, with three tables, three commands, four readings and one page, **Owner emails**, a tenth place of the side navigation. The world gains `owner-emails.jsonl`, and the demo two steps.

### Tables

One migration, `server/correspondence/migrations/0001_initial.py`. Each table is the company's, fenced with `FORCE`, append-only for every role, with triggers before an update, a delete and a truncate and the grants revoked from the app role as `server/agents/migrations/0006_inbox_next_step.py` has them for `email_handling`, and holds a composite key to each row it names, by `same_company_fk`. The triggers call a function of this app's own, as the inspections' migration makes its own. Each table has `id` (UUID 7), `created_at` and `company_id` as the inbox's tables do.

**`owner_email`**, an email as it came.

| Column | Type | Rule |
|---|---|---|
| `source_key` | text | 1 to 200 characters. Unique with the company. |
| `received_date` | date | |
| `from_address` | text | 1 to 320 characters, as written, with any name the sender gave. |
| `subject` | text | At most 500 characters. May be empty. |
| `body` | text | 1 to 20,000 characters. |
| `received_by_type`, `received_by_id` | as `lender_questionnaire` holds them | Who took it in. |

**`owner_reply`**, a reply as it was finalized.

| Column | Type | Rule |
|---|---|---|
| `email_id` | to `owner_email`, `PROTECT` | Unique with the company: an email has one reply or none. |
| `association_id` | to `association` | The association whose documents the reply may cite. |
| `unit_id` | to `unit`, nullable | The home whose account the reply may cite, or none. |
| `as_of` | date | The database's date when the reply was finalized: the day its figures are of. No payload holds it. |
| `parts` | jsonb | The parts as the payload held them, each figure source with the `text` the sheet gave it. |
| `letter` | text | 1 to 60,000 characters: the letter as it was made. |
| `letter_sha256` | text | 64 hexadecimal characters, and the database holds it to the SHA-256 of `letter` as UTF-8: `letter_sha256 = encode(sha256(convert_to(letter, 'UTF8')), 'hex')`. |
| `staff_user_id` | to `staff_user`, `PROTECT` | The person who finalized. |

The database does not hold that `unit_id` is a home of `association_id`: `unit` has no key of the two together and this piece changes no table of `server/tenancy/`. The command holds it. Nor does the database hold that a handling's reply is the reply of the handling's own email: it holds one handling for an email and one for a reply, and the handler writes the two rows together.

**`owner_email_handling`**, what finished an email. An email is finished once.

| Column | Type | Rule |
|---|---|---|
| `email_id` | to `owner_email`, `PROTECT` | Unique with the company. |
| `kind` | text | `replied` or `set_aside`. |
| `reply_id` | to `owner_reply`, nullable | Present exactly when `kind` is `replied`. Unique with the company. |
| `reason` | text, nullable | One of `SET_ASIDE_REASONS`, present exactly when `kind` is `set_aside`. |
| `note` | text, nullable | 1 to 200 characters, present exactly when `reason` is `other`, as `email_handling_note_check` has it. |
| `staff_user_id` | to `staff_user`, `PROTECT` | |

`SET_ASIDE_REASONS` is `no_reply_needed`, `not_for_us`, `answered_another_way`, `duplicate`, `other`, in `server/correspondence/models.py`, and the three checks are written in SQL as `email_handling_bill_of_kind_check`, `_reason_of_kind_check` and `_note_check` are, with `reply_id` in the place of `bill_id`. A reply's row and its handling's row are written in one transaction, so the unique key on `email_id` is what stops a second ending of either kind.

### Who sent it

One rule, `server/correspondence/sender.py`, and nothing else in the product says who sent an owner's email.

- The address is `sender_address(from_address)`, imported from `server/agents/model.py`. The people are the company's `person` rows whose `email` equals it. The homes are the distinct units that at least one of those people owns today, each with its label and its association.
- Two functions ask the rule. `senders_of(from_addresses) -> dict[str, Sender]` is for a page of emails: it reads the people of all the addresses with one statement and their homes of today with one more, by `OWNS_TODAY_SQL` of `server/portal/ownership.py` reached on the module, and its homes hold no first day. `sender_of(from_address) -> Sender` is for one email, when it is read and when a reply is finalized: it gives the same people and the same homes, and each home its `owned_since`, by `units_owned_today` of that module, asked once for each person of the address. A home two of the people own is one home, with the later of their two first days.
- A `Sender` holds the address, the people (`person_id`, `full_name`), the homes (`unit_id`, `label`, `association_id`, the association's name, and `owned_since` or none) and a standing:

| Standing | When |
|---|---|
| `owner_of_one` | The homes are exactly one. |
| `owner_of_several` | The homes are two or more. |
| `owns_no_home` | At least one person has the address, and none of them owns a home today. |
| `unknown` | No person of the company has the address. |

- The rule reads today from the database, as the portal does, and reads no other clock. It is asked when a list or an email is read and when a reply is finalized, and its answer is stored nowhere but as the reply's `unit_id`. So a sender who sold their home yesterday is `owns_no_home` today, and a reply made last month keeps the home it was made for.
- A sender's name for a page is the `full_name` where exactly one person has the address, and otherwise none. A page shows the sender's line as the email wrote it, and the record's name only in the words that say whose record the address is on.
- Whether an address really wrote an email is not known to the product. The rule says whose record the address is on, and the page's words say that and no more.

### The home's sheet

`server/correspondence/sheet.py`: `home_sheet(unit_id, owned_since, as_of) -> list[Figure] | None`, six figures of one home for its owner, worked out from `unit_figures` and `unit_activity` of `server/portal/balances.py` and from nothing else, so that a reply and the portal never state two balances of one home at one moment. `None` where `has_ledger` is false. Every caller of this piece hands it `database_date()` of `server/portal/ownership.py` as `as_of`, the day the portal shows the same owner; a test hands it a fixed day.

| Name | Text | Value |
|---|---|---|
| `owed` | Amount owed | `balance_cents` where it is above zero, else zero |
| `paid_ahead` | Amount paid ahead | Minus `balance_cents` where it is below zero, else zero |
| `latest_payment` | Latest payment received | The amount of the newest item of kind `payment`, or "none" |
| `latest_payment_day` | Day of the latest payment | Its day, or "none" |
| `latest_charge` | Latest charge | The amount of the newest item of kind `charge`, or "none" |
| `latest_charge_day` | Day the latest charge was due | Its day, or "none" |

A value is a text: an amount is `$` and then `amount(cents)` of `server/agents/report_sheet.py`, and a day is `day_in_words` of `server/inspections/letter.py`. A `Figure` here has `name`, `text` and `value`; it is this module's own class and not the data sheet's, which also holds `to_be_confirmed`. `unit_activity` gives charges and payments in one list, newest first, a page at a time: the sheet asks for a page and then, with `after`, for the next, until it holds one item of each kind or the list ends. So the number of statements the sheet sends is not fixed, and it is one home's.

### Commands

Three, in `server/correspondence/commands/`, registered from the app's `ready()`.

| Command | Payload | Who | Result |
|---|---|---|---|
| `receive_owner_email` | `source_key`, `received_date`, `from_address`, `subject`, `body` | An admin, a manager or an accountant; the system actor; the agent default kept, as `receive_invoice_email` | `{email_id}` |
| `finalize_owner_reply` | `email_id`, `association_id`, `unit_id` or null, `parts`, `letter_sha256` | A person alone: an admin, a manager or an accountant. `agent_may_execute` is false | `{reply_id, letter_sha256}` |
| `set_owner_email_aside` | `email_id`, `reason`, `note` or null | A person alone, the same three roles. `agent_may_execute` is false | `{handling_id}` |

`receive_owner_email` is `receive_invoice_email` for the other table: the same lengths, the same two keys (the caller's idempotency key, and `source_key`, whose repeat ends `rejected_invalid` with `duplicate`), no references and no association. It reads nothing of the text.

`finalize_owner_reply` names as its references the email, the association and, where one is given, the unit, so that an id that is not the company's ends `not_found` before the handler; its `association_of` is the payload's association, which is the association of its audit entry and of the level an agent's call is held to. `set_owner_email_aside` names the email as its reference and has no association.

The two person-only commands call one function first, `person(ctx)` of `server/correspondence/commands/__init__.py`, which refuses anyone but a staff member with `CommandDenied`, as `person` of `server/agents/handling.py` does. Neither is a control command: at `suggest` and at `auto` an agent's call of one is a proposal and no more, and at `off` it is refused.

A part of `parts` is `{point, answer, sources}`:

- `point`: what the part answers, in the writer's words, 1 to 200 characters, or null. It is for the staff and is not in the letter.
- `answer`: 1 to 4,000 characters.
- `sources`: at most 5, each `{kind: "section", document_id, section}` or `{kind: "figure", figure, value}`. They are two payload classes of this command's own module, `ReplySectionSourcePayload` and `ReplyFigureSourcePayload`, since a payload class's name is one of the whole project's, with the fields and the limits of `SectionSourcePayload` and `FigureSourcePayload` of `finalize_lender_questionnaire`, and a test holds the two pairs to each other. A figure's `text` is not in a payload: the handler stores it from the sheet, as the lender's handler does.

`parts` holds 1 to 12 parts, and `letter_sha256` is 64 hexadecimal characters and is required. These are the payload's own rules, and a call that breaks one ends `rejected_invalid` as every payload's does. The payload holds no day.

`finalize_owner_reply` refuses with the first of these that does not hold. The first nine are one function, `reply_draft(email, association_id, unit_id, parts)` of `server/correspondence/rules.py`, which gives either the refusal, its code and its detail, or the draft: the letter, its digest, the day and the parts as they are stored. The handler and the letter's reading both ask it, and the handler alone asks the tenth:

| Order | Code | When |
|---|---|---|
| 1 | `already_finished` | The email has a handling. |
| 2 | `wrong_association` | `unit_id` is given and is not a home of `association_id`. |
| 3 | `not_the_senders_home` | `unit_id` is given and is not among the homes of `sender_of(email.from_address)`. |
| 4 | `figure_without_home` | A part cites a figure and `unit_id` is null. |
| 5 | `no_books` | A part cites a figure and `home_sheet` gives `None`. |
| 6 | `unknown_source` | A section's document is not of `association_id` or does not hold the section; or a figure's name is none of the sheet's. |
| 7 | `replaced_source` | A cited section is replaced, asked of `server/agents/papers.py`. |
| 8 | `figure_changed` | A cited figure's `value` is not what `home_sheet(unit_id, owned_since, database_date())` gives for that name, with `owned_since` from `sender_of`. |
| 9 | `letter_too_long` | The letter `reply_letter` writes from the parts is longer than 60,000 characters. |
| 10 | `another_letter` | `letter_sha256` is not that letter's. |

`reply_draft` reads the database's date once and hands it to the sheet and to the letter, and the handler stores that day as the reply's `as_of`. So a figure is of the day the portal would show the same owner, and never of a day before the owner's first day or after today. Refusals 6 and 7 carry a detail that names the first part and source at fault and nothing of the payload, `part 2, source 1`, counted from 1; the other eight are bare codes.

After the ten the handler stores the reply and its handling. Where two calls for one email overlap, the handling's unique key stops the second, which ends `rejected_invalid` with `duplicate`, as the inbox's commands end.

`set_owner_email_aside` refuses `already_finished`, and its payload refuses a `note` that is given with a reason other than `other` or is missing with `other`, as `mark_email_set_aside` does.

Nothing here locks a row for update: the app role may not update these tables. What two calls for one email may not both do is held by the unique keys.

### The letter

`server/correspondence/letter.py`: `reply_letter(parts, sections, home, as_of) -> str`, the one place that writes a reply, and it reads no database: `reply_draft` hands it the parts as they are stored, each figure with the `text` the sheet gave it, the titles and headings of the cited sections, and the home's label.

For each part, in order: the answer, then one line for each of its sources, in order, and a blank line between two parts.

- A section's line: `Source: {document title}, section {number}, {heading}.`
- A figure's line: `Source: your account for home {label}, as of {as_of in words}. {figure text}: {value}.`

The letter holds nothing else: no greeting, no name of the owner or of the writer, no closing, no subject, and nothing of the email's own text. A person adds a greeting and a signature when they send it. `point` is not in it. Line ends are `\n`: in an answer `\r\n` and a `\r` alone each become `\n`, and nothing else of an answer is changed. `letter_sha256` is the SHA-256 of the letter as UTF-8. `as_of` is the day `reply_draft` read, so a letter that cites a figure is another letter on the next day of the database: a person who reviewed it before that day's end and finalizes after it is refused `another_letter` and reviews it again.

The letter states what a person wrote and where they said it is written. Code holds that each source exists, is in force and is this association's or this home's. It does not hold that an answer says what its section says: a person reads the two side by side.

### One rule each

- **Who sent it**: `server/correspondence/sender.py`, above.
- **An email's status**: `server/correspondence/status.py`. `owner_email_status(handling_kind) -> str` gives `replied` or `set_aside` by the handling and `new` with none; `owner_emails_with_status(status) -> Q` and `owner_emails_not_finished() -> Q` are the same rule for a statement. `OWNER_EMAILS_NOT_FINISHED = ("new",)`. The second piece adds its states here.
- **What stops a reply**: `reply_draft` of `server/correspondence/rules.py`, above.
- **The letter**: `reply_letter`, above.
- **The home's sheet**: `home_sheet`, above.

Work rule 2 gains the five when this piece is merged.

### Reading

Four endpoints in `server/correspondence/api.py`, each behind `StaffSessionAuth`, each reading and writing no row and no audit entry. An owner's session opens none of them (portal rule 2).

1. `GET /api/owner-emails?status=&cursor=&limit=`: the company's owners' emails, newest first by `created_at`, one page at a time by `page_newest_first`, with `status` one of `waiting`, `new`, `replied`, `set_aside` or absent, as `GET /api/invoice-emails` takes its own. A row holds `id`, `received_date`, `from_address`, `subject`, `status`, and `sender` (`standing`, `name` or null, `people`, the number of people whose record holds the address, `homes` with `unit_id`, `unit_label`, `association_id`, `association_name`, in the order of the association's name and then of the label). The page of two and the page of fifty send the same number of statements, and a test counts them.
2. `GET /api/owner-emails/{email_id}`: the row, and `body`; `reply`, null or `{id, association_id, association_name, unit_id, unit_label, as_of, parts, letter, letter_sha256, finalized_by, finalized_at}` with `finalized_by` the person's label by `staff_label` (name rule 2) and each section source of `parts` given its document's `title` and its section's `heading`, read when asked; and `handling`, null or `{kind, reason, note, by, at}`. 404 for an id that is not the company's.
3. `GET /api/owner-emails/{email_id}/home-sheet?unit_id=`: 200 with `{unit_id, unit_label, as_of, figures: [{name, text, value}]}` for a home the sender owns today whose association has books, as of the database's date, which it sends as `as_of`; 409 with `{error_code}`, `not_the_senders_home` or `no_books`, otherwise; 404 for an email or a unit that is not the company's. It takes no day.
4. `POST /api/owner-emails/{email_id}/letter`: the body is `finalize_owner_reply`'s payload without `email_id` and `letter_sha256`, read by the payload's own classes for a part and a source, so that a text is trimmed here as the command trims it and the two never make two letters of one answer. 200 with `{letter, letter_sha256, as_of}`, the letter the command would make, by `reply_draft`; 409 with `{error_code, detail}`, one of the first nine codes, the one the command would refuse with; 404 for an email, an association or a unit that is not the company's; 422 for a body the payload would not take. It is a reading that is sent as a POST because its parts do not fit an address. It writes nothing, stores no key, and a test holds the row counts of every table of the app, of `audit_entry` and of `command_result` before and after.

The shell's count gains `owner_emails`, the number of emails `owner_emails_not_finished()` selects, in `WaitingOut` of `server/work/api.py`.

### Work

One more kind in `KINDS` of `server/work/items.py`, `owner_email`, after those that exist: an item is one owner's email that is not finished, with no association, as an invoice email's item has none, and a target of the page `owner_email` with `email_id`. `addressOf` of `web/src/pages/Work.tsx` gains its case, `/owner-emails/{email_id}`. `web/src/work.ts` gains its words: the heading "Owner emails to answer", "1 owner email to answer" and "N owner emails to answer". The link's name on Work is the email's subject, and "(no subject)" where it is empty; the item's day is the email's received day, as an invoice email's is, and its cell of what is to be known is empty. The board's and the queue's statements stay a fixed number (work rule 6), and the test that holds the board's totals to the queue's counts gains the kind.

### What the audit log names

`server/audit/things.py` gains a rule for each of the three commands and one kind of thing, `owner_email`: the email's subject and its received day, as the thing of an invoice email holds its subject, with the email's own address as target. A finalized reply's entry and a setting aside's name their email. No thing holds a character of a body, of a sender's line, of an answer or of a letter, and `web/src/things.tsx` words the kind. An entry's stored payload holds what its call was sent, an email's text and a reply's answers among it, and the log's reading sends it with the entry, as it does for every command; no page shows a payload.

### The page

`web/src/pages/owner-emails/`, with routes `/owner-emails` and `/owner-emails/:emailId`, and a tenth place of the side navigation, **Owner emails**, after **Lender questionnaires**, with the count `owner_emails` as its description (look rule 4). Look rules 5, 6, 9 and 12 to 15 bind it as they bind the invoice inbox.

**The list.** Its title is "Owner emails". Under it a line: "The product sends nothing. A reply here is a letter for you to send." Then the choice **Not finished**, **Replied**, **Set aside**, **All**, kept in the address as the invoice inbox keeps its own, opening on **Not finished**; the button **Add an owner's email**; and a table in a card that scrolls sideways:

| Column | Holds |
|---|---|
| **Received** | The day in words, by `dayInWords`. |
| **From** | The sender's line as written. Under it, whose record the address is on, by the standing: "On the record of {name}, owner of home {label}, {association}", "On the record of {name}, owner of {n} homes", "On the record of {name}, who owns no home today", or "On no owner's record". Where more than one person has the address the three read "On the records of {n} people, who own home {label}, {association}", "On the records of {n} people, who own {n} homes" and "On the records of {n} people, who own no home today". |
| **Subject** | The subject as text, and "(no subject)" where it is empty. It is the row's link. |
| **Status** | A pill: `new` "To answer", amber; `replied` "Replied", green; `set_aside` "Set aside", grey. In `web/src/states.ts` as `ownerEmail`. |

**The form to add one** opens in place behind its button (look rule 14). Above its fields it says, on every copy: "Use made-up text only. What you add is kept for good and is read by everyone who signs in here." Its fields are **From**, **Received** (a day, today's by `today()` to begin with), **Subject** and **Message**. It sends `receive_owner_email` under the key `keyFor` gives the command and its payload, as the questionnaire's form sends its own. The payload's `source_key` is `form:` and a UUID the page makes when the form opens and keeps until it closes, so that the same email sent again after no answer is a replay, and an email typed into the form twice is two emails. It then invalidates `WAITING_KEY` once and opens the new email. Where the call ends `duplicate`, which is the form's own key sent a second time with a field changed after an answer was lost, the form stays open and says "This email may have been added already. Look for it in the list before you add it again."

**An open email** stands in a pane beside the list (look rule 13). From the top:

1. The subject as the heading, and the link **Close**.
2. A line that says whose record the address is on today, in the words of the list's second line, and, for an email that is not finished and a standing other than `owner_of_one`, one sentence more: for `owner_of_several`, "Choose the home this is about before you add a figure."; for `owns_no_home` and `unknown`, "A reply to this address can hold no figure of an account."
3. The received day and the sender's line as written.
4. The email's text, as text, with its line breaks kept.
5. For an email that is not finished: the buttons **Write a reply** and **Set aside**, each opening its form in place.
6. For a replied email: the pill, "Finalized by {label}" with the time by `web/src/times.tsx`, the sentence "The product sends nothing. Copy this letter and send it yourself.", and the letter as text in an element of its own with its line breaks kept. Under it, for each part, its point where it has one and its section sources as links to their documents.
7. For an email set aside: the pill, the reason in words (`OWNER_EMAIL_REASON` of `web/src/states.ts`: "No reply needed", "Not for us", "Answered another way", "A duplicate", "Other"), the note, and who and when.

**The reply's form.**

- **Association**: a list of the company's associations, the sender's first, chosen already where the sender's homes are of one association.
- **Home**: shown only where the sender owns a home of the chosen association: those homes and "No home". Chosen already where there is exactly one.
- One block for each part: **What this answers** (optional), **Answer**, and **Sources**, a list of what was added, each with **Remove**. **Add a section** opens a search of the chosen association's documents, by the documents' own search endpoint; a result that is replaced is shown as replaced and cannot be added. **Add a figure of the account** is shown only with a home chosen, asks the sheet for that home, and lists its six figures under the day they are of; where the sheet answers `no_books` it says "This association has no books in the product." in its place.
- **Add another answer**, up to twelve, and **Remove this answer** on each but the first.
- **Review the letter** sends the letter's reading and shows the letter as text in the place of the form, with **Finalize the reply** and **Back**. A 409 is shown above the form in words, by a table of the ten codes in `web/src/pages/owner-emails/`, with the part and the source a detail names, and nothing is lost of what was typed. A refusal of the command stands above the letter while the letter is shown. For what the table does not list, a body the payload would not take, a 403, a 500 and a call that got no answer, the page takes the words the questionnaires' page has for each. The words:

  | Code | Words |
  |---|---|
  | `already_finished`, and `duplicate` | This email is already finished. |
  | `wrong_association` | That home is not a home of the chosen association. |
  | `not_the_senders_home` | The sender's address is not on the record of an owner of that home today. |
  | `figure_without_home` | Choose a home before you cite a figure of an account. |
  | `no_books` | This association has no books in the product. |
  | `unknown_source` | Answer {n}, source {m} is not a section of this association's documents or a figure of the account. |
  | `replaced_source` | Answer {n}, source {m} is a section that has been replaced. |
  | `figure_changed` | A figure of the account has changed since it was added. Remove it and add it again. |
  | `letter_too_long` | The letter is too long. Shorten an answer or remove a source. |
  | `another_letter` | The letter has changed since you read it. Review it again. |
- **Finalize the reply** sends `finalize_owner_reply` with the digest the reading gave, once, under a key by `keyFor` of the email and the payload. A refusal is shown in the same words. On success the pane shows the replied email, and the page invalidates `WAITING_KEY` once.

Changing the association empties every source, and changing the home removes every figure, each after the page asks: a source belongs to the association or the home it was chosen for. The words of that question and the name of a section source's link under a letter are the builder's, and stand in the progress file.

**The form to set aside**: **Reason**, **Note** (required for "Other"), **Set aside**, **Cancel**. It invalidates `WAITING_KEY` once, and for `already_finished` and `duplicate` shows the table's words.

Every text of an email, a subject, a sender's line, a point, an answer, a note and a letter is shown as text and never set as HTML. A figure's value is shown as the server sent it, a day among them, in the form's list and in the letter alike. Each of the three forms takes a NUL character out of every text it sends, as the questionnaire's form does. The page reads who is signed in from the session the app holds: the read-only role sees the list and an email and is offered no button.

`web/src/commands.ts` gains the three commands' phrases: "Add an owner's email" and "Added an owner's email"; "Finalize a reply to an owner" and "Finalized a reply to an owner"; "Mark an owner's email as set aside" and "Marked an owner's email as set aside".

### The world's file

`server/world/owner_mail.py` writes `owner-emails.jsonl` beside `world.json`, from `world.json`, `documents.jsonl` and `document-facts.jsonl`, as the inspections' file is written, changes none of them, and draws from a stream of its own, `random.Random(seed + OWNER_MAIL_SEED_OFFSET)`, with `OWNER_MAIL_SEED_OFFSET = 10_000_003` in `server/world/params.py`, above the vendors' records' offset, which a test holds to that file's last line, so that no draw of an earlier stream moves. It fails for seed 1 at full scale unless the file has the hash pinned in the code. `manage.py build_owner_emails --dir D` runs it and `make owner-emails SEED=1 SCALE=full` runs that, as `make staff-names` does.

The emails are made up, written for this project. Their wordings are files of `server/world/templates/owner_mail/`, one wording a line, read as `load_wordings` reads the documents'. There are two for each of seventeen kinds of email: the question on each of the twelve facts, the question on what is owed, the question on a payment, the broken light, the complaint and the thanks; and two of one sentence more, which asks what is owed, for the email that asks both. A wording gives a subject and a body and holds no figure and no fact. For each email, in the file's order, the stream gives its day, as a number of days after 2025-03-03 by `randrange`, then its fact, where it asks one, then which of its kind's two wordings it takes, then, for the email that asks both, which of the two sentences, each by one call, the last three by `choice` over the candidates in the order they stand in `OWNER_FACTS` or in their file. An email's body is the wording's body; for the email that asks both, a blank line and the drawn sentence; then a blank line and the signature, the sender's `full_name`, and `A resident` for the address on no record. Its `from_address` is `{full_name} <{email}>`, and the address alone for the address on no record. How a line of a wording file is laid out is the builder's, and is written in the progress file.

The file holds 17 emails, 4 replies and 1 setting aside, in this order of lines.

| Lines | What | Sender |
|---|---|---|
| 6 | One question each on a fact of the association's documents | Owners of exactly one home of `assoc-001`, each of another home |
| 2 | The same | Owners of exactly one home of `assoc-002` |
| 1 | The same | An owner of exactly one home of `assoc-004`, the first association, by key, that no step of the demo gives books |
| 2 | One on what is owed, one on whether a payment arrived | Owners of exactly one home of `assoc-001` |
| 1 | A question on a fact and what is owed | The first person, by key, who owns two homes or more of `assoc-001` |
| 1 | A broken light in a shared place, which nothing in the documents or the books answers | An owner of exactly one home of `assoc-001` |
| 1 | A complaint about a neighbour's noise | The same kind of sender |
| 1 | Thanks for a repair, which asks nothing | The same kind of sender |
| 1 | A question on a fact | The first person, by key, who lives in a home of `assoc-001` and owns none |
| 1 | A question on a fact | `resident-not-on-record@example.com`, which is no person's address |

- A question's fact is one of `OWNER_FACTS`, a tuple of that module: `pet_limit`, `pet_weight_limit_lbs`, `late_fee`, `late_fee_grace_days`, `minimum_lease_months`, `short_term_rentals`, `architectural_response_days`, `annual_meeting_month`, `maintenance_roofs`, `maintenance_windows_and_doors`, `maintenance_plumbing_within_a_home`, `fine_first_cents`. For each email, in the file's order, it is drawn among those the line of the email's association in `document-facts.jsonl` gives a source and no earlier email of that association asked. The email of the address on no record has no association, and its fact is drawn as for `assoc-001`. At seed 1 eleven of the twelve have a source in `assoc-001`, where nine are asked; eleven in `assoc-002`, where two are; and ten in `assoc-004`, where one is.
- At another seed or scale a row of the table that finds no sender or no fact is left out, and the summary the command prints says which. The pinned file is seed 1 at full scale, where every row is filled.
- Nothing of a sender is drawn: the senders of a row of the table are the first people, by key, who fit the row and are not yet a sender in the file. The days received are drawn from 2025-03-03 to 2025-03-14.
- An email's line holds `type: "email"`, `key` (`owner-mail-001` onward), `received_date`, `from_address` (`{full_name} <{email}>`), `subject`, `body`, and the world's own reading of it: `sender` (a person's key or null), `homes` (the unit keys that person owns), `asks`, a list whose entries are `{"fact": name}`, `{"figure": "owed"}`, `{"figure": "latest_payment"}` or `{"nothing": true}`.
- A reply's line holds `type: "reply"`, `email` (a key), `association`, `staff` (the staff member the world assigns the association) and `parts`: one part, with no `point`, whose one source is the first source of the fact in the answer key, named by the document's key and the section's number, and whose answer quotes it, the same sentence for every fact: `In the {kind}: "{text}"`, with the kind of that source's document as `documents.jsonl` names it, with its underscores as spaces, and the source's `text` as the answer key holds it. No value of a fact is written out, so nothing decides how one reads. The four replies are to the first four of the six questions of `assoc-001`.
- The setting aside's line holds `type: "set_aside"`, `email` (the thanks), `reason` `no_reply_needed`, and `staff`, the staff member the world assigns the association of the sender's home.

`server/world/owner_mail_load.py` and `manage.py load_owner_emails --dir D` record each line in the development database through the action layer, for the company `make load-world` made and whose documents `make load-documents` recorded: an email as the system actor, which it takes from `system_actor` of `server/world/replay.py`, and a reply and a setting aside as the staff member the line names, as `seed_packet_signoffs` acts as one. Before it sends a reply it reads the cited section in the documents as recorded, writes the letter with `reply_letter` and sends that letter's digest. It takes an email in under the line's `key` as its `source_key` and under an idempotency key made of it. For a reply's line and a setting aside's line it looks first at the email. Where the email is finished by the line's own row, a reply with the line's parts or a setting aside with the line's reason, by the line's staff member, it sends nothing: the line is held. Where the email is finished otherwise, by a visitor's reply or setting aside, it sends nothing and names the line in its report as passed over. Where the email is not finished and the reply's section is replaced on the copy, it sends nothing, leaves the email not finished and names the line as passed over. Otherwise it sends the line. A call that all the same ends `duplicate`, `already_finished` or `key_reuse_mismatch` is no failure of the load: the line is named as passed over, with every later line that names its email. A visitor can bring that about in the minutes a release is still loading while the app already serves, by taking an email in under a key of the world's. The reason for passing over: a person of a hosted copy can record an amendment by a call of their own, and a release must still end well. It writes `owner-emails-report.json` beside the file, and run again executes nothing. `make load-owner-emails SEED=1 SCALE=full` runs it. `manage.py verify_owner_emails --dir D` holds every row of the company in the three tables to the file and each stored letter to `reply_letter` of the file's parts, and takes a line the report names as passed over as it finds it: its email holds no row of the world's for that line. It is a check for a copy no person has used, which is where the gate's script and the production check run it: a row a visitor made that no line names fails it.

A reply of the world cites sections alone and no figure: what a home owes depends on what a copy has replayed, and the file is one for every copy.

### What `make check` and the demo run

- `scripts/check_owner_emails.sh`, given no number, runs after the browser file `m4-7-2` adds and before the inbox's own browser file, and this piece's own browser file runs after the script, alone. The inbox's file stays the last browser file, with `scripts/check_return_by.sh` after it, as inbox rule 8 has it. The script writes the file, which fails unless it is the pinned one, loads it, verifies it, loads it again, which must execute no command, and reads that the company holds 17 emails, 4 replied, 1 set aside and 12 not finished. So the browser files under `web/e2e/`, the close desk's and the one `m4-7-2` adds meet a company with no owner's email, and no count of what waits that they hold moves. The inbox's own file meets eleven owners' emails that wait, which is what this piece's file leaves; the builder runs it and says in the progress file what it holds of Work, and brings a count that moves as any count. The tests that hold the end of the gate line by line, `web/src/inboxFiles.test.ts` and `web/src/closeDeskFiles.test.ts`, are brought to five browser runs and the two new lines, and still hold the inbox's file and its script last. A test of its own, `web/src/ownerEmailFiles.test.ts`, holds this piece's file where it stands, as `closeDeskFiles.test.ts` holds the close desk's: the folder holds its one file, the configuration changes `testDir` alone, and no file under `web/e2e/` sends one of the three commands.
- `DEMO_STEPS` gains two steps after those that exist, `build_owner_emails` and `load_owner_emails` with its report, and the help of `manage.py load_demo` its line for `--steps`. The two steps add 22 audit entries at a first load, 17, 4 and 1, and none at a second; `scripts/check_prod.sh` gains `verify_owner_emails` and reads the four counts, 17 emails, 4 replied, 1 set aside and 12 not finished. `manage.py load_demo --steps N`, with N the number of steps before these two, loads what the demo held before it gained its owners' emails, and `CLAUDE.md` says so at the merge.
- A copy where a visitor has replied to one of the twelve, or set one aside, ends well: the loader replays the emails' lines and sends nothing more. A test shows it.
- `docs/hosting/railway.md` gains the sentences that name the two steps.

### The browser file

`web/e2e-owner-emails/owner-emails.spec.ts`, run by `web/playwright.owner-emails.config.ts` as the close desk's and the inbox's own files are run by theirs, as a manager, after `scripts/check_owner_emails.sh`. The one browser file that runs after it, the inbox's own, opens no owner's email.

1. Reads the list as it opens against the world's file: twelve rows, each sender's second line by the file's `sender` and `homes`, and the four replied under **Replied**, each letter held to text worked out from the file and `documents.jsonl`.
2. Opens the question on what is owed, finds the sender's one home chosen already, adds the section the answer key names for `late_fee`, found through the search, and the figures **Amount owed**, **Latest payment received** and **Day of the latest payment**, whose values it holds to figures worked out from the world's `events.jsonl` for that home as of the books the stack holds, the day telling the newest payment from an older one and from a charge, reviews the letter, goes back, changes the answer, reviews again, finalizes, and reads the letter.
3. Opens the email of the address on no record: the form offers no home and no figure. Opens the email of the owner of two homes: no figure can be added until a home is chosen.
4. Sets the complaint aside as "Other" with a note, and finds it under **Set aside** and the count beside **Owner emails** two lower than it began.
5. Adds an email through the form, from the address of an owner of one home of `assoc-002`, reads the sender's line, and then reads the three commands' phrases in the Audit log.
6. Opens the list and an open reply's form at 390 by 844, where nothing moves the page sideways.

It photographs the list, an open email with the reply's form, and a replied email into `var/look/` as `106`, `107` and `108`, with the zone of Los Angeles set as `web/e2e/zz-look.spec.ts` sets it, since a replied email shows a time of day: the files under `web/e2e/` run before an owner's email is loaded. Five of them hold the side navigation's links and are brought to ten, with **Owner emails** the seventh, **Agents** the eighth, **Audit log** the ninth and **Staff** the tenth: `zz-work.spec.ts`, `zz-navigation.spec.ts`, `zz-rows.spec.ts`, `zz-names-and-records.spec.ts`, which counts them and places the last two, and `zz-small-window.spec.ts`, which writes the names out. Nothing else of them changes.

### Fixture

The tests' shared fixture gains no row of the three tables. `one_of_each` of `server/inspections/tests/raw_rows.py` is for the inspections' tables; this app has its own, `one_of_each` of `server/correspondence/tests/raw_rows.py`, and every test that asks a row of every fenced table calls both, `test_cross_company_commands` of `server/actions/tests/test_api.py` among them. `FENCED_TABLES` and `SAME_COMPANY_REFERENCES` of `server/tenancy/tests/test_fence.py` gain the three tables and their references. Every statement of a test that truncates `document` as the owner role is left as it is: no table of this piece references a document's row. The parts name a document by its id inside jsonb, and the command holds it.

### What the founder should see

On the hosted copy, after the release: **Owner emails** in the side navigation with 12 beside it; twelve emails to answer, each saying whose record its address is on; four replied, each a letter that cites a section; and a reply form that will not cite a figure of an account in a letter to an address that is on no owner's record.

## Acceptance Criteria

Each is shown by a test the progress file names.

1. The three tables are fenced with `FORCE`, append-only for every role, and hold their checks: a handling of each kind with the other kind's columns is refused, a second handling of an email is refused, and a reply whose `letter_sha256` is not its letter's is refused, each by the database, as the owner role.
2. `receive_owner_email` stores an email as it came; the same `source_key` again ends `rejected_invalid` with `duplicate`; and the stored call holds the body and the audit entry's thing holds none of it.
3. `sender_of` gives each of the four standings, and `senders_of` the same standing and the same homes for the same address, on rows written out in the test: one home; two homes; a person who owned a home until yesterday; a person who lives in a home and owns none; two people with one address, each owning a home, which is `owner_of_several`; two people with one address who own one home together, which is `owner_of_one` with the later of their first days; an address written with a name and in capitals; and an address on no record.
4. `finalize_owner_reply` refuses each of the ten codes of its table, each in a test of its own that breaks that one thing, and with two things broken refuses the earlier of the table. An email, an association or a unit of another company ends `not_found` before the handler is asked. A letter past 60,000 characters, made from documents with long titles, is refused `letter_too_long` and does not end `failed`. The letter's reading answers 409 with the same code and detail for each of the first nine, and the home sheet's reading its two codes.
5. A figure of a home's account cannot be cited as a source in a reply to a sender who does not own that home today: with the home of another owner, with the sender's own home after an ownership that ended, with an address on no record, and with no home named. Each is refused, stores nothing, and its audit entry's outcome is `rejected_invalid`. And a figure's day is the database's: a reply for a home whose owner's first day was a month ago states the figures the portal's reading gives that owner for the same day, and its stored `as_of` is that day.
6. A finalized reply holds the letter `reply_letter` gives for its parts, byte for byte, written out in the test for a reply of two parts with a section, a figure and a part with no source, and for an answer that ends in a line end, which the reading and the command trim alike; and the reading of the letter gives the same letter and digest the command then stores.
7. The letter's reading writes nothing: the counts of every table of the app, of `audit_entry` and of `command_result` are the same before and after a 200, a 409, a 404 and a 422.
8. `home_sheet` gives the six figures for a home that owes, one that is paid ahead, one with no payment, one with more payments after its newest charge than a page of `unit_activity` holds, one with more charges after its newest payment than a page holds, and one of an association with no books; and its `owed` is the balance the portal's reading gives the same home and day.
9. An agent's call of `finalize_owner_reply` and of `set_owner_email_aside` is a proposal at `suggest` and at `auto` and refused at `off`; the system actor's is refused as not allowed; and a read-only staff member's is refused.
10. An email is finished once: of a reply and a setting aside sent together for one email, one is carried out and the other ends `rejected_invalid`, with `already_finished` or, where the two overlapped, `duplicate`, whichever commits first, and the email then has one handling and at most one reply. The payload of `set_owner_email_aside` refuses a note with a reason other than `other` and a missing one with `other`.
11. The list's status filter and the status of each row are one rule: for every status the rows under it are those the row's own status names, on a company with an email of each.
12. The list sends the same number of statements for a page of two and of fifty, the sender's rule among them.
13. An owner's session opens none of the four readings, and a staff member of another company reads none of a company's emails.
14. Work holds one item for each email that is not finished and none for one that is, the board's totals equal the queue's counts with the kind among them, and the shell's `owner_emails` is the number the list shows under **Not finished**.
15. The Audit log names an owner's email for each of the three commands, and the thing of an entry holds no character of a body, a sender's line, an answer or a letter.
16. The world's file is the pinned one, its senders are who the table says by the world's own rows, a load records it, a second load executes nothing, and `verify_owner_emails` fails for a row changed in a copy of the file.
17. `load_demo` holds its two new steps last, a load under `--expect-replay` executes nothing on a copy that holds them, a copy where a visitor replied to one of the twelve ends well, and so does a copy where an amendment replaced a section one of the four replies cites before the steps first ran: that email is left not finished and the report names it; a copy where the amendment came after the steps first ran: the load sends nothing for that line, which is held, the report names nothing, and `verify_owner_emails` passes; and a copy where a visitor replied to an email an earlier load passed over: the load sends nothing for it and names it again; a copy where a visitor set one of the twelve aside; and a copy where a visitor took an email in under a key of the world's before the steps first ran: the load ends well and names that email's lines as passed over.
18. The page: each of the four standings reads in its words; no figure is offered without a home; a replaced section cannot be added; changing the association empties the sources; changing the home removes every figure; a 409 keeps what was typed; the form to add an email sends the same key and the same source key at a second press after no answer, and another source key once it was closed and opened again, and shows its words for `duplicate`; the read-only role reads the list and an email and is offered no button; and nothing of an email is set as HTML, shown by an email whose text holds a tag.
19. The browser file passes, with its six parts, and the three photographs are written.
20. A test holds, written out, the files of the server that name the model of an owner's email or its table: those of this app, the loader's and the verifier's in `server/world/`, `server/work/api.py` for the shell's count, and `server/audit/things.py` and `server/work/items.py` for the subject. Tests and migrations stand outside the list. A file that comes to name one fails the test until it is added.
21. `make check` and `make check-prod` exit 0 from a clean state.

## Testing Plan

Server tests beside the code, in `server/correspondence/tests/`, a file of rolled-back tests apart from a file that commits (`server/homeagent/tests/test_gate.py`). The races of criterion 10 run in threads and are marked `serial` only where they assert that a thread is still blocked. Page tests in `web/src/pages/owner-emails/`. A deliberate break for each criterion that states a refusal, a rule of the database, a count, an order or a check, made in a copy under `var/` and recorded with the test that caught it.

## Files this piece changes

| Path | Change |
|---|---|
| `server/correspondence/` | New: the app, its models, `sender.py`, `sheet.py`, `status.py`, `rules.py`, `letter.py`, `api.py`, `commands/`, `migrations/0001_initial.py`, `tests/`. |
| `server/homeagent/settings.py`, `server/homeagent/api.py` | The app and its router. |
| `server/work/items.py`, `server/work/api.py` | The kind `owner_email`, its target, and `owner_emails` of the shell's count. |
| `server/audit/things.py` | Three rules and the kind `owner_email`. |
| `server/world/owner_mail.py`, `owner_mail_load.py`, `params.py`, `demo.py`, `server/world/templates/owner_mail/`, `server/world/management/commands/` (three commands, and `load_demo.py` for its help) | The world's file, its loader and its verifier, the offset, and two steps. |
| `Makefile`, `scripts/check_owner_emails.sh`, `scripts/check_prod.sh` | Two targets, the script and the browser run after it at the end of `make check`, and the production check's reading. |
| `web/src/pages/owner-emails/`, `web/src/App.tsx`, `web/src/shell/Shell.tsx`, `web/src/shell/marks.tsx` for the tenth place's mark, whose drawing is the builder's (look rule 3), `web/src/shell/waiting.ts`, `web/src/pages/Work.tsx`, `web/src/work.ts`, `web/src/things.tsx`, `web/src/commands.ts`, `web/src/api/commands.typecheck.ts`, `web/src/states.ts`, `web/src/styles.css` | The page, its two routes, the tenth place and its count, the kind's words and address, the thing's words, three phrases and their calls, two tables of words. |
| `web/openapi.json`, `web/src/api/schema.d.ts` | By `make types` alone. |
| `web/e2e-owner-emails/owner-emails.spec.ts`, `web/playwright.owner-emails.config.ts`, and whatever the close desk's own file needed in order to be run, in the same places | The browser file, with its three photographs, and its configuration. |
| `web/e2e/zz-work.spec.ts`, `web/e2e/zz-navigation.spec.ts`, `web/e2e/zz-rows.spec.ts`, `web/e2e/zz-names-and-records.spec.ts`, `web/e2e/zz-small-window.spec.ts` | Ten links. |
| `web/src/ownerEmailFiles.test.ts`, `web/src/inboxFiles.test.ts`, `web/src/closeDeskFiles.test.ts`, `web/src/inspectionFiles.test.ts` | Where this piece's browser file stands, and five browser runs. |
| Existing tests | A count or an exact list that moves only because of what this piece adds: a command, a phrase, a kind of work, a place of the navigation, a route, a table, a step of the demo, a thing's kind, a photograph's name, the end of the gate. A test that asks a row of every fenced table gains this app's `one_of_each`. Each is listed in the progress file with its file, its line and its reason. |
| `docs/hosting/railway.md`, `docs/progress/m4-2-1-owner-emails.md`, `docs/decision-logs/` (the builder's own log) | As every piece. |

Nothing of `server/actions/`, `server/tenancy/`, `server/portal/`, `server/agents/`, `server/documents/`, `server/inspections/`, `db/` or another app's `migrations/` is changed, but for their tests, as the row "Existing tests" has it: the lists of `server/tenancy/tests/test_fence.py`, a test that asks a row of every fenced table, and the files that hold the number of the demo's steps.

## Rules for this piece, proposed for `CLAUDE.md` as "Owner email rules"

The merge also brings look rule 4 to ten places and four counts, look rule 10 to the fourth file that photographs, work rule 2 to the five rules of this piece, hosting rule 4's list of steps to the two new ones, and the rows of `make check`, of `make check-prod`, which gains `verify_owner_emails` and the four counts, and of the two new targets. Inbox rule 8 stands as it is.

1. An owner's email is stored once, as it came, and is never changed or deleted. So are a reply and what finished an email. An email is finished once, by a reply or by being set aside.
2. Only a person finalizes a reply or sets an email aside. An agent may propose either and no more, whatever level is set, and the system actor is refused.
3. Who sent an email has one rule, `server/correspondence/sender.py`: the people whose record holds the sender's address, and the homes they own today, asked of `server/portal/ownership.py`. Nothing a model said and nothing in an email's text says who sent it. The product does not know that an address wrote an email, and no page says so.
4. A figure of a home's account is cited in a reply only for a home the sender owns today, and is of the database's own day, and `finalize_owner_reply` holds both. Every figure is `home_sheet`'s, worked out from the portal's own two functions. What a person types into an answer is their word and is not read.
5. A reply is its parts and the letter `reply_letter` wrote from them, which is the one place that writes one. A letter holds answers and their sources and nothing else. Code holds that a source exists, is in force and belongs to the reply's association or home. That an answer says what its section says is a person's reading.
6. The product sends nothing. A finalized reply is a letter a person sends by their own means, and the page says so.
7. An email's text, its subject and its sender's line are data. They are stored and shown as text, are sent to no model and to no other service, and no code reads them but `sender_address`, for the address. An audit entry's thing holds an email's subject, as an invoice email's does, and no character of a body, a sender's line, an answer or a letter. An entry's stored payload holds what its call was sent, as every command's does, and no page shows one.
8. An email's status has one rule, `server/correspondence/status.py`, and what stops a reply one function, `reply_draft`, which the command and the letter's reading both ask.
9. The world's owners' emails are made up, written for this project. An email's wording asks and holds no fact, and the world's replies cite sections alone.

## Known limits accepted for this piece

- An address can be forged. The product reads the address an email states. The guard is that a figure goes only into a letter a person sends to the address on file, and the page's words say whose record the address is on and not who wrote.
- "Today" is the database's date, as it is for the portal, and that is a day of UTC: a person on the west coast of the United States who finalizes a reply in the evening gets a letter whose figures are "as of" the next day.
- A test's "today" is the database's too. A reply's test with an ended ownership writes days far in the past, and no test sets a clock.
- A person who lives in a home and does not own it is treated as any other person who owns none: they are told what the documents say, by a person who chooses the association, and no figure.
- Two people with one address are read as one sender who owns both people's homes.
- A person's address has no history. A reply made for a home stays that home's reply after the owner's address changes.
- Nothing records that a reply was sent, and nothing in the product tells an owner anything.
- A reply or a setting aside made by mistake is not undone. The email is added again through the form, which gives it another key, and answered there; the first stays as it was.
- A call made by hand whose payload holds a NUL character raises and records nothing, as for every command of the product (decision log `0025`, item 12): the audit entry keeps a refused payload, and its column cannot hold that character. The forms take it out. **Mended on 2026-12-22:** such a call is refused as `rejected_invalid`, `validation_error`, with one audit entry (`docs/decision-logs/0089-a-nul-character-is-refused.md`).
- An answer's own words are not read. A person can type a figure into an answer for any sender; what the command holds is what is cited as a source.
- An answer can say something its cited section does not. A person reads the two before finalizing, and the second piece's agent is graded on it.
- The form takes any text a visitor of a hosted copy types, as the lender's form does, up to 20,000 characters for one email.
- An owner's email and an invoice email are two tables and two pages. An email sent to the wrong one is set aside there and added by hand to the other.

## Rollback Plan

Revert the merge. A hosted copy keeps the three tables and their rows, which nothing then reads (inbox rule 10). The migration is taken back only on the builder's own development database, once, with the demo's world loaded and the rows of `person`, `ownership`, `unit`, `association` and `document` hashed before and after.

## Effort Estimate

The session's estimate: one build of about the size of `r1`, with a file of the world added. No model call and no spending.

## Out of Scope

- The agent that drafts the parts, its golden file and its eval: `m4-2-2`. Its proposal will hold the digest of the letter its page shows, so that an approval makes that letter or is refused `another_letter`.
- Sending a reply, and the record that one was sent.
- An owner seeing the reply in the portal.
- Residents who are not owners, board members as such, and vendors.
- A work order or a violation opened from an email.
- Taking email in from a mailbox.

## Related

`docs/specs/i2-a-next-step-in-the-inbox.md`, `docs/specs/m4-6-lender-questionnaire.md`, `docs/specs/m4-7-1-inspections.md`, `docs/specs/m3-1-owner-portal.md`, `docs/specs/r1-who-checked-and-what-was-sent.md`, `docs/decision-logs/0072`.

## Settled at the merge

Settled by the founder's session on 2026-12-01, when the piece was merged. The text above stands as it was written; where it differs, this stands.

1. **Built on a `main` that moved only in its documents.** The branch was cut from `main` at `e417002`. While it was built `main` gained two specs, `docs/specs/m4-7-3-three-more-kinds.md` and `docs/specs/m4-2-2-owner-reply-agent.md`, and a paragraph of decision log `0072`, documents only, so nothing of the code was joined at the merge. With this piece `main` holds 69 registered commands and 73 names in the table of phrases, twelve control commands, 71 rules of `server/audit/things.py`, ten kinds of work, ten places of the side navigation with four counts, three tables of the owners' emails, 71 steps of the demo, and 108 photographs, `106` to `108` this piece's, taken by its own browser file; 3,558 server tests, 3,522 side by side and 36 one after another, 1,360 tests of the screens in 86 files, and five browser runs of 107, 1, 9, 7 and 1 tests. It adds no kind of run and no record of an agent.
2. **Six points settled by the founder's session while the build ran**, each written in the progress file as it was sent:
   - The database holds that a reply's home is a home of the reply's association, by the key `owner_reply_unit_id_same_association` of this piece's one migration. The sentence of "Tables" that says the database does not hold it, since `unit` has no key of the two together, is not so: `unit` has `unit_company_association_id_uniq`, which the ledger references already. The command keeps `wrong_association` as its second refusal, so the command and the database both hold the rule, and rule 4 gains a sentence that says so.
   - "Each of another home" is the first row's alone. The rows after it take the first people, by key, who fit the row and are not yet a sender in the file, a co-owner of an earlier sender's home among them, so the file of seed 1 holds three pairs of co-owners. The pin `fc8a14a0aafd7086501497211a1ddca47b8cf019a5e174995f628edf0b3025e0` stands.
   - The letter's reading answers the read-only role as it answers any staff member. It stores nothing and holds no figure the home sheet's reading does not give that role.
   - `replaced_source` is a fourth code that is no failure of the load, beside `duplicate`, `already_finished` and `key_reuse_mismatch`: a release still ends well where a person recorded an amendment between the loader's look and its call.
   - On a copy where a visitor took an email in under a source key of the world's, every later release adds one refused entry to the Audit log. It stands, as a known limit, and a test pins it.
   - Two stops of the build were lifted: a comment of `scripts/check_photograph_readings.sh` says "the 69th step of the demo", and `test_the_step_is_the_demos_last` is `test_the_step_is_the_demos_69th`, with the five docstrings that cite it. No assertion was changed.
3. **Where the code was not what the spec said.** Four tests ask a row of every fenced table, where "Fixture" names one: each gains this app's `one_of_each`. Two files outside the table of files were changed: `scripts/check_photograph_readings.sh`, by the point above, and `web/src/test/helpers.tsx`, where the count `stubFetch` answers gains `owner_emails`. `expected_counts` of `server/world/tests/loading.py`, which the spec does not name, gains the three tables.
4. **What could not be built as written.** The page cannot take the questionnaires' page's words for a call with no answer on an open thing, which name a questionnaire: it takes the list's pair, "The result is not known. The list has been refreshed." and "The result is not known. The list could not be refreshed.", for its three forms, and asks the list again with the open email. Two neighbours of the table of refusals cannot both be broken, the third with the fourth and the fourth with the fifth, so the test of two things broken together holds the third with the fifth and the fourth with the sixth in their place, the seven other neighbours and thirteen pairs further apart. And `auto` cannot be set for the two person-only commands by `set_autonomy_level`, so the test of a stored `auto` writes its row by raw SQL, as the lender's and the inbox's tests do.
5. **Two tests more than the spec names.** `server/correspondence/tests/test_no_other_clock.py` holds, on the app's own syntax, that no file reads a clock of the server's and that the database's date is asked once for a reply and once for the home sheet: before it, two of three such breaks were held by no test. `server/correspondence/tests/test_sends_nothing.py` holds that no file of the app imports a module that sends something out of the process or asks a model. Each says its own limit: the first reads syntax and sets no clock, the second reads imports and follows none.
6. **Known limits added to the list above**, from a fresh reading of the code and from the photographs, none with anything built for it:
   - A sender's line that holds two addresses in angle brackets is read as its last one, and figures are offered for that person's home. The page shows the line as written.
   - The refused entry a used copy gains at each release (point 2) holds, in its stored payload, the world's email whole, as every refused call's does. No page shows a payload.
   - The letter's reading answers 200 with a digest for a body that holds a NUL character, where the command refuses it (it raised and recorded nothing until 2026-12-22). The forms take the character out.
   - A text that holds a lone surrogate passes the payload's check and then cannot be encoded: the call raises and records nothing, as a NUL did until 2026-12-22, and no form takes it out. It needs a call made by hand or a paste of broken text.
   - A reply's form that was open while the sender's ownership ended can keep the home it chose and no longer draws the field **Home**: each review is refused `not_the_senders_home`, and the person gets on by changing the association or by **Cancel**.
   - A call made by hand can cite one source up to five times in a part, which the page stops and the command does not. The letter then holds the same source line that many times and states nothing false.
   - The list stands by the moment an email was taken in, so the days under **Received** are not in order on the world's emails, which are loaded in the order of the table and not of their days.
   - Photograph `108`, as the gate wrote it, shows the limit of the database's day: a reply finalized at 5:26 PM in Los Angeles on December 1 states its figures "as of December 2, 2026".
7. **What the founder's session checked before the merge.** Its own gate from a clean state on the head, `df4d9f4`, each step exit 0, `make check` in 2,116 seconds and `make check-prod` in 221, whose three loads each said "all 71 steps ran" and gained 27,008, 28 and 0 audit entries. Eight deliberate breaks of its own, each caught by a test for the reason meant: the refusal of a home that is not the sender's taken out; `person` raising nothing; ended ownerships counted among a sender's homes; a letter's source line without its heading; the status `new` matching every email; a thing that holds an email's body; `agent_may_execute` set true; and the amount owed as the raw balance. A fresh reading of every edit to an existing test, 48 files, which found no assertion removed or made looser and no test deleted or skipped. A fresh reading of the code for the ten things that must hold whatever else, which found all ten to hold and the six limits above. And the photographs `106` to `108`.
8. **The commits.** Thirty-six on `e417002`. The builder's gate ran from a clean state on `660b3aa`, each step exit 0 at the first try, and one commit of documents followed it; the founder's session's own ran on the head.
9. **What a release adds.** The demo's 70th and 71st steps execute 22 commands at a copy's first load after this merge, seventeen emails taken in, four replies and one email set aside, and none after: a hosted copy then shows **Owner emails** with twelve beside it.
10. **Text for `CLAUDE.md`.** "Owner email rules" 1 to 16: the nine of this spec, rule 4 with its sentence on the key, and 10 to 16 what the build found that a later builder needs, rule 10 with a sentence on the day of UTC; look rules 4 and 10, work rules 2 and 6, hosting rule 4, the paragraph under the table, the rows of `make owner-emails` and `make load-owner-emails`, and the rows of `make check` and `make check-prod`. At the merge the docstring of `test_a_home_of_another_association_is_refused` was brought to the first point of 2: "which the database holds as well, and the command refuses first".

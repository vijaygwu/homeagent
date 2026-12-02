# M3-5: a vendor's own view of its invoices

The first piece of the vendor's portal. A staff member invites a vendor from the vendor's page and takes a sign-up link for it; the vendor sets a password, signs in at an address of its own, and reads where each of its invoices stands with this management company: received, approved or paid, with the day it was approved, the day it was paid and how. It adds a second kind of portal login beside the owner's, two tables, two commands, six endpoints for a vendor and two for staff, and a small app of the screens. It calls no model and moves no money.

## For the builder, before anything else

1. This spec was written on 2026-12-01 against `main` at `fb84655`, and was held that day to `main` at `ca0333a`, which holds three pieces more: the agent that reads photographs (`m4-7-2`), owners' emails by hand (`m4-2-1`) and the owner's page on where the assessments go (`m3-4`). None touches a vendor, a bill or a login. Hold every count you move to the code as it stands, and write it in the progress file. What the holding found:
   - `main` holds 109 photographs, a hundred of them the look's file's. This piece's two are `110` and `111`, written by `web/e2e/zz-look.spec.ts`. `web/src/inspectionFiles.test.ts` and `web/src/ownerEmailFiles.test.ts` each write out, in `LOOK_GAINED_SINCE`, the photographs the look's file gained after their own piece's, and hold each name to stand in that file exactly once (look rule 10): both lists gain this piece's two names, in the order the file writes them, and each name is written once in the look's file. Nothing else of those two tests changes.
   - The owner's portal has five endpoints for an owner, and `OWNER_ENDPOINTS` of `server/portal/tests/test_signin.py` holds them. Its screens gained a page, `PortalDues.tsx`, the header both of its pages draw, `PortalHeader.tsx`, and the two texts for a wait and a failure, `texts.ts`. The vendor's screens have a sibling of the header and of the texts, each written as their own, and none of that page: nothing under `web/src/vendor-portal/` imports a file of `web/src/portal/`, as nothing of `server/vendorportal/` imports `server/portal/`.
   - The four tests of "Fixture" call two helpers today, `one_of_each` of `server/inspections/tests/raw_rows.py` and of `server/correspondence/tests/raw_rows.py`, and gain this app's beside them. `expected_counts` of `server/world/tests/loading.py` writes out the rows of every fenced table after a world's load, and gains a line for each of this piece's two tables, each with no row (owner email rule 12).
   - No test on `main` truncates or deletes a row of `vendor`, `staff_user` or `company` as the owner role. Search again before the gates, for the tables this piece's two reference: a test that does names this piece's tables in its statement, or is refused before a trigger is asked (sign-off rule 10), and that edit is listed with the counts.
   - The demo has 72 steps and this piece adds none, so no test of the demo changes.
2. The owner's portal is the pattern, file for file: `server/portal/` for the tables, `logins.py`, the backend, the session's check, the two commands, the endpoints and their tests, and `web/src/portal/` for the screens. This piece writes a sibling of each for a vendor and changes the owner's as little as the table of files allows. Read `docs/specs/m3-1-owner-portal.md` and the code of `server/portal/` whole before you write a line: every rule that file holds for an owner's login holds for a vendor's, and where this spec is silent the owner's code decides.
3. What must hold whatever else. A vendor's session reads the bills of its own vendor in its own company and nothing else: no other vendor's, no figure of an association's books, no staff member's name or address, no owner. A vendor's session opens no staff endpoint and no owner's, and neither of those opens a vendor's. A password, a token and a link are in no command's payload or stored result, no log and no test's output. And the product sends nothing: the link is handed over by a person.

## Context

The founder added this on 2026-12-01 after reading the competitor's industry report (`docs/research/2026-12-01-competitor-industry-report.md`, `docs/decision-logs/0072`): what service providers ask for first is to see where an invoice stands, and three in four name slow approvals as a main trouble. The product shows a vendor's bills and their states to staff (`docs/specs/m3-3-vendor-page.md`) and to nobody else. The plan has a vendor's portal in M3, to submit invoices and later to choose how to be paid; this is its first piece, the login and the one reading.

## Current State

Read in code on 2026-12-01, at `fb84655`.

- **The owner's login** (`server/portal/`). Two tables: `portal_invite`, append-only, with `person_id`, the email copied from the person, `expires_at` seven days on and `invited_by_id`; and `portal_user`, an `AbstractBaseUser`, with `person_id`, `email`, `password`, `is_active`, `password_invite_id`, `access_changed_at`, unique by company and person and by company and email. Both are fenced with `FORCE`. `server/portal/logins.py` is the one module that creates or changes a login (portal rule 4): which invite is usable (`USABLE_INVITE_SQL`, whose last condition is that the person owns a unit today), the signed token of a link (`invite_token`, salt `portal.invite`, with no age of its own: the invite's row decides), `take_link`, `set_password`, `shut_access`, `open_access`, and the audit entries of `take_portal_link` and `activate_portal_login`, which it writes itself, outside the action layer.
- **Its commands.** `invite_owner` and `set_portal_access`, for an admin or a manager, never for an agent, and never for the system actor (`staff_member_id` of `server/portal/commands/__init__.py`). `invite_owner` refuses `no_email`, `not_an_owner`, `login_disabled` and `email_in_use`.
- **Its sign-in.** The name a sign-in is counted under is `portal:<company id>:<email>` (`portal_username` of `server/portal/models.py`); `PortalBackend` answers only for a name with that prefix and hashes once for every refusal; the staff's backend and the staff's sign-in refuse a name that starts with `portal:` (`server/accounts/backends.py`, `server/accounts/api.py`). The lockout is django-axes, five failures and fifteen minutes, by the name.
- **Its session.** One cookie, `sessionid`, for staff and owners: a browser holds one session. `PortalSessionAuth` of `server/portal/auth.py` takes the session's company, fences to it, and accepts the user only where it is a `PortalUser`, active, of that company. Every answer under `/api/portal/` is marked not to be stored.
- **Its tests** (`server/portal/tests/test_signin.py`). `test_sessions_do_not_cross` takes as the staff's side every operation of `web/openapi.json` whose path does not start with `/api/portal/` and is not open to all; `test_every_portal_answer_is_marked_not_to_be_stored` holds the paths under `/api/portal/` that need no session to exactly three.
- **Its screens.** `web/src/Root.tsx` mounts the portal's app for a path that is `/portal` or starts with `/portal/`, and the staff's app otherwise. `web/src/portal/` holds the app, the sign-in, the activation, which reads the token from the address's fragment and takes it out at once, the session, a client of its own and the remembered sign-in address.
- **A vendor** (`server/tenancy/models.py`) is the company's: `name`, `trade`, `email` (nullable, not unique), `phone`, `is_active`. `update_vendor` changes them. All 122 vendors of the world have an address at `example.com`.
- **A vendor's bills** (`server/ledger/models.py`). `vendor_bill` holds the association, the vendor, `invoice_number`, `invoice_date`, `amount_cents` and a description; `vendor_bill_approval` holds `approved_on` and who approved; `vendor_payment` holds `paid_date`, `amount_cents`, `method` (`check` or `ach`), `check_number` for a check and `reference` for the other, and who paid. A bill's state has one rule, `server/ledger/status.py`: `open`, `approved` or `paid`, by `BILL_STATUS_JOINS` and `BILL_STATUS_SQL` for a statement. A bill that came through the invoice inbox can be led back to its email and that email's received day, by `bill_of_email` of `server/agents/handling.py`. A bill of the replay has no such day, and its `created_at` is on a replayed world the day of the load.
- **What staff read of a vendor.** `GET /api/vendors/{vendor_id}/bills` of `server/ledger/vendors_api.py` gives a vendor's bills with their association, fund, description and state, and no payment's method. `days_to_pay(sum of days, number of paid bills)` there is the one rule for that figure (vendor page rule 3). `web/src/pages/Vendor.tsx` is the vendor's page and offers no button to a session it does not hold (vendor record rule 10).
- **The audit's words.** `web/src/commands.ts` holds a phrase for every command and for four writers outside the action layer (`OUTSIDE_THE_ACTION_LAYER`), and `server/audit/things.py` a rule for each; tests hold both lists.
- **A hosted copy** has no owner with a login and sends no email. A visitor there signs in as a staff member, invites an owner, takes the link and opens it.

## Decisions proposed by the founder's session on 2026-12-01

| Question | Choice | Why |
|---|---|---|
| A login or a link that needs none | A login, with a password | The plan's later pieces let a vendor submit invoices and choose how to be paid. A link that opens a page by itself cannot carry those, and leaks with every forwarded message. |
| The owner's tables, or tables of its own | Its own two tables and its own module, written beside the owner's | The owner's login names a person in every table, statement and function, and rests on owning a home today. Widening it means a migration on a table that holds logins and a change to every path an owner signs in by. A sibling leaves the owner's login untouched. |
| One sign-in address or two | Two: `/vendor-portal/signin/<company id>`, and names counted under `vendor:<company id>:<email>` | One address could not tell whose password a person typed. With two, one address can hold an owner's login and a vendor's, each with its own password and its own lockout. |
| What a vendor is shown | Each of its bills: the association's name, the invoice's number, day and amount, the state, the day it was approved, and for a paid one the day, the way and the check number or the reference; and three sums with the days to pay | They are the vendor's own invoices and its own payments. |
| What it is not shown | The description, the fund, the account, who approved or paid, a due day, and the vendor's records and standing | A description can hold a staff member's note. The rest is the company's own working, and a due day the product assumed could misstate the vendor's terms. A transfer's reference is typed by a staff member too, and is sent: it is what the vendor's own bank shows for the payment. |
| Whether a bill is shown before it is approved | Yes, as received. The founder confirmed it on 2026-12-01 | To know that an invoice arrived is the first thing a vendor asks. The cost is stated under the known limits: a bill recorded under the wrong vendor is shown to that vendor until it is paid or for good, since no command takes a bill back. Showing a bill only from its approval would close that, and would leave a vendor who waits on an approval reading nothing. |
| What "received" means | A bill that stands in the books and is not approved | It is the first thing the product knows of an invoice. An invoice email that led to no bill is tied to a vendor by nothing but an agent's choice. |
| Whether a received day is shown | No | Only a bill that came through the inbox has one, its email's. A day on some rows and none on others would read as a fault of the others, and the tie from an email to a bill is the inbox's own to read. |
| Who invites | An admin or a manager, from the vendor's page | As for an owner. |
| What ends a vendor's access | Its login turned off, and nothing else. Whether the vendor is marked active plays no part in this piece | A vendor the company has stopped using may still be owed money, and should read where its invoices stand until a person ends that. One switch, the login's, has one meaning in every state; a second one that stopped access while a vendor is inactive would give the password, a session and an unused link back when the vendor is made active again. |

## Proposed Change

A new app, `server/vendorportal/`, and a new folder of the screens, `web/src/vendor-portal/`.

### What is a sibling of what

| The owner's | The vendor's | What differs |
|---|---|---|
| `portal_invite` | `vendor_portal_invite` | `vendor_id` to `vendor` in the place of `person_id`. The email is the vendor's, trimmed and in lower case. |
| `portal_user` | `vendor_portal_user` | `vendor_id` in the place of `person_id`; unique by company and vendor, and by company and email. |
| `server/portal/logins.py` | `server/vendorportal/logins.py` | See below. |
| `PortalBackend`, `portal_username`, `USERNAME_PREFIX` `portal:` | `VendorBackend`, `vendor_username`, `USERNAME_PREFIX` `vendor:` | The prefix. |
| `PortalSessionAuth` | `VendorSessionAuth` | It accepts a `VendorPortalUser`, active, of the session's company. |
| `invite_owner`, `set_portal_access` | `invite_vendor`, `set_vendor_portal_access` | Payload `vendor_id`; see below. |
| `take_portal_link`, `activate_portal_login` | `take_vendor_link`, `activate_vendor_login` | The audit entry's payload holds `vendor_id`. |
| `/api/portal/...` | `/api/vendor-portal/...` | See below. |
| `POST /api/portal-invites/{invite_id}/link` | `POST /api/vendor-invites/{invite_id}/link` | None. |
| `/portal/...` of the screens | `/vendor-portal/...` | None. |

Each sibling is written in the new app and imports nothing of `server/portal/`: what it needs of the owner's small things, the greatest length of an address, the NUL character, the two functions of a cursor and the shapes of the three requests, it writes as its own, and every class of the new app that a schema is made from, a request's and an answer's alike, has a name no other class of the server has, the ledger's that begin `Vendor` among them, since a class's name is one of the whole schema. The migration, `server/vendorportal/migrations/0001_initial.py`, depends on what the owner's depends on and on the ledger's first, which makes the vendor's key of company and id, as the vendors' records' migration does. It gives the two tables what the owner's have: the fence with `FORCE`, the composite keys by `same_company_fk`, the invite append-only for every role by a function of this app's own, `vendor_invite_append_only`, whose name holds no `portal` since a test of the owner's holds the database's functions of that name to one, and for the login no delete and no truncate for the app role. `VendorPortalUser.get_username` gives the counted name, as the owner's does, so that a success resets that name's count and no other.

### The module of logins

`server/vendorportal/logins.py` holds the public functions of `server/portal/logins.py`, each with the same name where the name does not say "person", the same arguments with a vendor in a person's place, and the same order of steps: `lock_vendor`, `login_of`, `invite_kind`, `usable_invite`, `usable_invite_by_id`, `invite_token`, `link_path`, `read_token`, `take_link`, `invite_details`, `set_password`, `shut_access`, `open_access`. Its private functions are its own. Three things differ.

- **A usable invite.** The conditions of `USABLE_INVITE_SQL` with the last replaced. Where the owner's asks that the person owns a unit today, the vendor's asks that the invite's email is still the vendor's, trimmed and in lower case: `update_vendor` can change a vendor's address, which no command does for a person, and a link made for an address that was put right must open nothing.
- **The token.** `TOKEN_SALT` is `vendor-portal.invite` and `ACTIVATE_PATH` is `/vendor-portal/activate`, so that a link signed for an owner opens nothing here and the reverse.
- **The lock.** `lock_vendor(vendor_id)` locks the vendor's row with `select_for_update(no_key=True)`, as `lock_person` locks a person's: an invite, a change of access and the use of a link for one vendor take turns on it.

Only this module creates or changes a vendor's login, but for `last_login`, which Django's own sign-in writes, as for an owner. A test holds the two modules to each other: the same public functions by name, but for `lock_person` and `lock_vendor`.

### Commands

| Command | Payload | Who | Refuses |
|---|---|---|---|
| `invite_vendor` | `vendor_id` | An admin or a manager. `agent_may_execute` is false, so it is never carried out for an agent, whose call ends `proposed` or is refused. The system actor is refused, by a `staff_member_id` of this app's own | `no_email`, `login_disabled`, `email_in_use`, in that order, as `invite_owner` refuses them; it has no sibling of `not_an_owner` |
| `set_vendor_portal_access` | `vendor_id`, `active` | The same | `no_access`, as `set_portal_access` |

Each names the vendor as its reference and has no association. Their results are the owner's: `{invite_id, expires_at, kind}` and what `set_portal_access` gives.

`email_in_use` is asked among this company's vendor logins alone: an owner's login with the same address is no obstacle and is never looked at.

### Sign-in and the session

- `VendorBackend` of `server/vendorportal/backends.py` answers only for a name that starts with `vendor:`, parses it as `company_and_email` parses the owner's, strictly, fences to the company, looks for an active login by its email among that company's vendor logins, and hashes once for every refusal.
- `AUTHENTICATION_BACKENDS` gains it after the portal's.
- The staff's backend and the staff's sign-in refuse a name that starts with `vendor:` as they refuse one that starts with `portal:`, before any lookup or hashing. `PortalBackend` already answers nothing for a name without its own prefix; a test holds that it does nothing for one that starts with `vendor:`, and that `VendorBackend` does nothing for one that starts with `portal:` or with neither.
- The lockout counts a vendor's sign-in under `vendor:<company id>:<email>`, apart from staff, apart from owners and apart for each company.
- `VendorSessionAuth` of `server/vendorportal/auth.py` is `PortalSessionAuth` for the other user. Nothing of this piece reads whether a vendor is marked active: not the session's check, not the backend, not a usable invite and not a command.
- One cookie holds one session: signing in as a vendor ends a staff member's or an owner's session in that browser, and the reverse, as it is between those two today.

### Endpoints

For a vendor, in `server/vendorportal/api.py`, each marked not to be stored, the first three open to all behind `csrf_protect` and the last three behind `VendorSessionAuth`:

| Endpoint | Is the owner's | Answers |
|---|---|---|
| `POST /api/vendor-portal/invite` | `/api/portal/invite` | `{name, email}`, the vendor's name and the invite's address, for a usable link. |
| `POST /api/vendor-portal/activate` | `/api/portal/activate` | Sets the password, signs in. |
| `POST /api/vendor-portal/login` | `/api/portal/login` | 200, 401, or 403 `locked`. |
| `POST /api/vendor-portal/logout` | `/api/portal/logout` | 204. |
| `GET /api/vendor-portal/me` | `/api/portal/me` | `{vendor: {name}, email, company}`. It sends no id of the vendor: no screen of the vendor's needs one, and an id carries the moment the company first recorded the vendor. |
| `GET /api/vendor-portal/invoices?status=&cursor=&limit=` | none | Below. |

For staff, each behind `StaffSessionAuth`:

- `POST /api/vendor-invites/{invite_id}/link`: the link's path, for an admin or a manager, 403 for another role, marked not to be stored, with its audit entry, as the owner's.
- `GET /api/vendors/{vendor_id}/portal`: `{portal, access_changed_at, last_invite_id, invite, login_email}`. The first four are the names an owner's row holds for the same things. `portal` is worked out as `_owner_out` of `server/portal/api.py` works an owner's out: `disabled` for a login that is off; else `active` for a login with a usable password; else `invited` where the vendor has a usable invite, by this app's own `USABLE_INVITE_SQL`; else `none`. So an invite that a change of the vendor's address has spent reads `none`. `login_email` is the login's address where `portal` is `active`, and null otherwise. It reads; 404 for a vendor that is not the company's. It stands in this app and not in `server/ledger/vendors_api.py`, whose endpoints read no `created_at` (vendor page rule 1) where an invite's is read here.

### The invoices' reading

`server/vendorportal/invoices.py`. Every statement runs inside the company's fence and names the session's `vendor_id`; no id from the request names a vendor.

The answer holds `summary`, `items` and `next_cursor`.

- `status` is `waiting`, `paid` or absent: the bills `BILL_WAITING_SQL` selects, those `BILL_STATUS_SQL` calls paid, or all. An item's state is `bill_status`'s. All three are of `server/ledger/status.py`, reached on the module, and this file has no condition of its own.
- `items` are the vendor's bills across every association of the company, by `invoice_date` and then by `invoice_number` under `COLLATE "C"`, each the later first, a page at a time. `limit` is 1 to 200 and 50 where absent, as the staff's reading of a vendor's bills takes its own. The cursor is made as the code's other cursors are, and holds the last item's invoice day and number, which name one bill of a vendor: no id of a row leaves in it, since an id carries the moment its row was written. A cursor whose number holds a NUL character, does not encode as UTF-8 or is longer than an invoice number can be is refused as not valid, as the cursor of the vendors' list refuses a NUL, so that no text the database cannot take reaches it. An item holds `association_name`, `invoice_number`, `invoice_date`, `amount_cents`, `status` (`received` for the rule's `open`, `approved`, `paid`), `approved_on` or null, and `payment`, null or `{paid_date, method, check_number, reference}` as the payment's row holds them. It holds no id, no description, no fund, no account, no due day and nothing of a person.
- `summary` and `items` are two statements, so a bill approved between them shows in one and not yet in the other until the page is asked again; that is accepted. Every page of the reading carries a `summary`, and the page draws the latest it was sent.
- `summary` is of all the vendor's bills, whatever `status` says: `received`, `approved` and `paid`, each `{count, cents}`, summed by the rule's own fragments in one statement, and `days_to_pay`, by `days_to_pay` of `server/ledger/vendors_api.py` from the sum of the days from invoice to payment and the number of paid bills, null where none is paid.
- An amount above `MAX_SAFE_CENTS` is not sent: the answer is 500 with "figure too large", as the owner's reading answers.
- The reading reads no `created_at`, no audit entry and no date of today, writes nothing, and sends the same number of statements for a page of two and of fifty.

### The staff's side of the screens

`web/src/pages/Vendor.tsx` gains one card, **Portal access**, after `Licenses` and before `PaymentsByYear`, which asks `GET /api/vendors/{vendor_id}/portal` when it is drawn and again after each press. It holds what a row of the Owners page holds for an owner, with that page's words and presses and a vendor in an owner's place where a sentence names one: the state in the owner's words; the buttons **Invite**, **New link**, **Reset link**, **Disable** and **Enable**, each where the Owners page offers it for that state; one press that sends the invite and then takes its link, as there; and the link shown as it is shown there, until the page is left, another is made, the access changes, or a reading asked after the link was made gives no usable invite or another than the link's, as after a change of the vendor's address. A press that got no answer is handled as the Owners page handles one. Where the Owners page says "This has changed. The list has been refreshed." the card says "This has changed. The card has been refreshed.", and its words for a wait and for a failure are those the vendor's page has for its other cards. Under the card's heading stand three lines, in this order: "The product sends nothing. Copy the link and send it to the vendor yourself."; the vendor's sign-in address for this company, in the words the Owners page has for the owners', "Vendors sign in at" and the address, which is not drawn where the page holds no session and so no company; and, where `portal` is `active`, "Signs in as {login_email}."

It offers no button to the read-only role, to an accountant, or where the page is drawn with no session (vendor record rule 10). A vendor with no email reads "This vendor has no email on file.", as the Owners page says of a person, and is offered no invite.

The card is no `div.table-card`. On paper it prints its heading, its state and its lines, and no button, no message and nothing of a shown link; it is named in the style sheet's block for paper, and the test of that block holds it there (look rule 7).

### The vendor's screens

`web/src/vendor-portal/`, a sibling of `web/src/portal/` file for file: the app with its routes `/vendor-portal/activate`, `/vendor-portal/signin/:companyId`, `/vendor-portal/signin` and the index; the sign-in; the activation, each sentence of which that names an owner or "your management company" is brought to a vendor and listed in the progress file; the session; a client of its own; and the remembered sign-in address under a key of its own, `vendor-portal.company`. `web/src/Root.tsx` mounts it for a path that is `/vendor-portal` or starts with `/vendor-portal/`, asked before the portal's and the staff's.

The index is the one page, `VendorHome.tsx`, under a header with the company's name, the vendor's name and **Sign out**. From the top:

1. The heading "Your invoices" and the line "With {company}."
2. Three figures, each a count with its noun, "0 invoices", "1 invoice" or "3 invoices", and an amount: **Received**, with "waiting for approval" under it; **Approved**, with "not yet paid"; **Paid**. Under them, where a bill is paid, "Paid {n} days after the invoice's day, on average.", by `days_to_pay`, and "1 day" for one.
3. The choice **Not paid**, **Paid**, **All**, kept in the address as `?show=paid` and `?show=all` and as no parameter for the first, opening on **Not paid**. "Not paid" is a word for two states and stands in `web/src/states.ts` beside `vendorInvoice`, as "Unpaid" does for the staff.
4. A table in a card that scrolls sideways: **Invoice** (the number), **For** (the association's name), **Invoice day**, **Amount**, **Status**, **Approved**, **Paid**. **Paid** holds the day and under it "Check {number}" or "Bank transfer {reference}". A cell with nothing to show is empty.
5. **Load more** while a cursor stands, and "No invoice is on record." for a vendor with none, or "No invoice here." under a choice that holds none.
6. A last line: "This is what {company} holds on record. To ask about an invoice, write to them."

A day is written by `dayInWords` of `web/src/dates.ts` and an amount by `amountText` of `web/src/pages/packetText.ts`, with "Amounts in US dollars." under the heading. The three states and their colours stand in `web/src/states.ts`, as `vendorInvoice`, where every state's do (look rule 5): `received` "Received" and `approved` "Approved", both blue, since neither asks anything of the vendor who reads it, and `paid` "Paid", green. Every rule of the style sheet for these screens begins with `.vendor-portal`. Nothing the server sends is set as HTML.

### Words for the audit log

`web/src/commands.ts` gains two commands and two writers outside the action layer, and `OUTSIDE_THE_ACTION_LAYER` the two names: `invite_vendor`, "Invite a vendor to the portal" and "Invited a vendor to the portal"; `set_vendor_portal_access`, "Change a vendor's portal access" and "Changed a vendor's portal access"; `take_vendor_link`, "Make a sign-up link for a vendor" and "Made a sign-up link for a vendor"; `activate_vendor_login`, "Activate a vendor's login" and "Activated a vendor's login". They are the owner's four with a vendor in an owner's place, and they are final. `server/audit/things.py` gains the four names, each under the rule it has that names a vendor, with the vendor's page as target; the screens draw such a thing already.

### The demo and the gate

No step of the demo is added and no script: a copy holds no vendor's login until a person makes one, as it holds no owner's. `scripts/check_prod.sh` gains nothing.

`web/e2e/vendor-portal.spec.ts`, among the files of `web/e2e/`, on the vendor `chooseVendor()` of `web/e2e/zz-vendor-choice.ts` names, whose bills no browser file changes, and it changes none: as a manager it invites the vendor from the vendor's page and takes the link; in a context of its own the vendor sets a password, reads the three figures and every row against figures worked out from the world's files for that vendor at the day the books hold, follows **Paid** and **All**, signs out and signs in again at the sign-in address, and is refused a staff page and an owner's; and the manager, signed in again, turns the access off and the vendor's next request leaves it at the sign-in. At the day the gate's books hold, that vendor has two bills, one approved and one paid by a transfer with its reference, in one association and on one page: the browser holds those, and the page tests with answers written out hold a received bill, a check's number and **Load more**. `web/e2e/zz-look.spec.ts` photographs the vendor's page and the card on the staff's page, with the vendor's side answered by a mock as the owner's is, as the next two numbers after the last photograph `main` holds, and the file that opens screens at 390 by 844 opens the vendor's page there.

### Fixture

The tests' shared fixture gains no row of the two tables. Four tests ask a company for a row of every table that has a `company_id`, in `server/actions/tests/test_api.py`, `server/ledger/tests/test_registry.py`, `server/packets/tests/test_commands.py` and `server/inspections/tests/test_cross_company.py`, and an earlier piece of the three this one follows may have added one: each calls `one_of_each` of `server/vendorportal/tests/raw_rows.py`, which writes one invite and one login for a vendor of the company it is handed, beside the helpers the earlier pieces gave those tests. `FENCED_TABLES` and `SAME_COMPANY_REFERENCES` of `server/tenancy/tests/test_fence.py` gain the two tables and their references.

### What the founder should see

On the hosted copy, after the release: as a manager open **Vendors**, a vendor with bills, and the card **Portal access**; press **Invite**, which shows the sign-up link; open the link in a private window and set a password; read the vendor's invoices, the ones not paid first, each paid one with its check number or its transfer's reference.

## Acceptance Criteria

Each is shown by a test the progress file names.

1. The two tables are fenced with `FORCE`; an invite is never changed or deleted, by any role; a login is never deleted by the app role; and a second login of one vendor, and of one email in one company, is refused by the database.
2. `invite_vendor` refuses each of its three codes, in its order with two broken, is refused for an accountant, a read-only member and the system actor, and is never carried out for an agent, whose call ends `proposed` or, at `off`, is refused; `set_vendor_portal_access` the same, with its one code.
3. A link opens once it is taken and until its invite expires, is superseded by a newer invite or is used, exactly as the owner's does, on the owner's own cases written for a vendor; a token signed with the owner's salt that names a usable vendor's invite is refused here, and one signed with the vendor's salt that names a usable owner's invite is refused by the owner's activation; and a link made before the vendor's address was changed opens nothing.
4. Taking a link and setting a password each write one audit entry, which names the vendor and holds no token, no link and no password; none of the three is in a log line or in a command's stored result.
5. Sign-in: the right password signs in; a wrong one, an unknown address, a login that is off and a company that does not exist are each refused with the one answer and each hash once; five wrong passwords lock that vendor's name for that company alone, and neither a staff member's nor an owner's sign-in with the same address is locked or counted; five sign-ins on the staff's page under the vendor's counted name, however typed, are each answered as a wrong sign-in there, count nothing against the vendor and read nothing of its lock; a success on one of the three sides leaves the counts of the other two; and each of the three open endpoints and the sign-out is refused without the CSRF token.
6. Sessions do not cross, three ways: a vendor's session is answered 401 by every operation of `web/openapi.json` that needs a staff session or an owner's; a staff session and an owner's are answered 401 by every operation that needs a vendor's; and the test of `server/portal/tests/test_signin.py` holds the same with the paths under `/api/vendor-portal/` taken out of the staff's side, where the two endpoints for staff stay. Signing in on one side ends the session of the other two in that browser.
7. A session is answered 401 from its next request once the login is turned off and once the password is set again by a newer invite. A vendor marked inactive signs in and reads as before, and can be invited.
8. Every answer under `/api/vendor-portal/` and of the link's endpoint is marked not to be stored, its 200, 401, 403, 404, 422 and 500 among them.
9. The invoices' reading holds only the session's vendor's bills: with two vendors and two companies written out in the test, each vendor reads its own rows and sums and none of the other's, and no parameter changes whose are read.
10. Every item's state is the state the staff's bills endpoint gives the same bill, with `received` for `open`; `waiting` holds the first two states and `paid` the third; the three sums and `days_to_pay` equal the figures the staff's reading of that vendor gives; and an item holds exactly the names the spec lists, held against the generated schema.
11. The reading sends the same number of statements for a page of two and of fifty, and reads no `created_at` and no clock: a test reads the statements of `invoices.py` and finds neither that column nor the database's date or time in them. A second page begins where the first ended, with two bills of one invoice day on either side of the page's end, and the cursor, decoded, holds a day and an invoice number and no id. A cursor with a NUL character, one that does not encode and one longer than an invoice number are each refused as not valid, and `summary` is the same under each `status`. `GET /api/vendor-portal/me` holds exactly the names the spec lists, against the generated schema.
12. The card: each of the four states with the words and the buttons the Owners page has for it; the link shown as that page shows it, and taken off once the reading gives no usable invite or another; the line "Signs in as" with the login's address, only where the state is `active`; on paper the heading, the state and the lines and no button; no button for an accountant, a read-only member or no session; and the sentence for a vendor with no email.
13. The staff's reading gives each of the four states on the server, through an invite, its use, a reset, and the access turned off and on, with `login_email` as it stands at each step; `none` for an invite that a change of the vendor's address has spent; an answer for each of the four staff roles; and 404 for a vendor of another company.
14. The vendor's page draws each of its states in its words: no invoice; none under a choice; a received, an approved and a paid bill; a check and a bank transfer; a wait and a failure; and a 401 that leaves for the sign-in.
15. Every rule of the style sheet for the vendor's screens begins with `.vendor-portal`, which a test of the style sheet holds, and `web/src/Root.tsx` mounts the vendor's app for `/vendor-portal` and what is under it, the owner's for `/portal` and what is under it, and the staff's for everything else, `/vendor-portals` and `/portal-x` among it.
16. The browser file passes, the two photographs are written, and `make check` and `make check-prod` exit 0 from a clean state.

## Testing Plan

Server tests in `server/vendorportal/tests/`, written from the owner's file by file, a file of rolled-back tests apart from a file that commits. Page tests beside the screens. A deliberate break for each criterion that states a refusal, a rule of the database, a count or an order, made in a copy under `var/` and recorded with the test that caught it.

## Files this piece changes

| Path | Change |
|---|---|
| `server/vendorportal/` | New: the app, its models, `logins.py`, `backends.py`, `auth.py`, `invoices.py`, `api.py`, `commands/`, `migrations/0001_initial.py`, `tests/`. |
| `server/homeagent/settings.py`, `server/homeagent/api.py` | The app, the backend, the router. |
| `server/accounts/backends.py`, `server/accounts/api.py` | A name that starts with `vendor:` is refused as one that starts with `portal:` is. |
| `server/portal/tests/test_signin.py` | The staff's side of `test_sessions_do_not_cross` without the paths under `/api/vendor-portal/`. Nothing else of `server/portal/` changes. |
| `server/audit/things.py` | Four names under the rule that names a vendor. |
| `web/src/vendor-portal/`, `web/src/Root.tsx`, `web/src/pages/Vendor.tsx`, `web/src/commands.ts`, `web/src/api/commands.typecheck.ts`, `web/src/states.ts`, `web/src/styles.css`, `web/src/styles.test.ts` | The vendor's screens, where they are mounted, the card, four phrases, three states. |
| `web/openapi.json`, `web/src/api/schema.d.ts` | By `make types` alone. |
| `web/e2e/vendor-portal.spec.ts`, a mock for the vendor's side, `web/e2e/zz-look.spec.ts`, `web/e2e/zz-small-window.spec.ts` | As above. |
| Existing tests | A count or an exact list that moves only because of what this piece adds: a command, a package of commands, a phrase, a writer outside the action layer, a state of the table of states, a fenced table, a backend of the settings, a file of the screens that reads `email`, a request the staff's vendor page sends, a route, a photograph's name, the words of the vendor's page for staff. A test that asks a row of every fenced table gains this app's `one_of_each`. Each is listed in the progress file with its file, its line and its reason. |
| `docs/progress/m3-5-a-vendors-own-view.md`, the builder's own decision log | As every piece. |

Nothing of `server/actions/`, `server/tenancy/`, `server/ledger/`, `db/` or another app's `migrations/` is changed, but for their tests as the row above has it.

## Rules for this piece, proposed for `CLAUDE.md` as "Vendor portal rules"

1. A vendor's login belongs to one management company and one vendor. Sign-in is given the company first, at `/vendor-portal/signin/<company id>`, and looks only at that company's vendor logins. Both tables are fenced with `FORCE`.
2. A staff session, an owner's and a vendor's each open their own endpoints and no other. The lockout counts a vendor's sign-in under `vendor:<company id>:<email>`, apart from staff, from owners and for each company.
3. Only `server/vendorportal/logins.py` creates or changes a vendor's login, and it is held to `server/portal/logins.py` function by function. A password, a token or a link is never in a command's payload or stored result, a log or a test's output, and a sign-up link is stored nowhere.
4. A vendor reads the bills of its own vendor and nothing else, by the session's vendor and by no parameter. An item holds the association's name, the invoice's number, day and amount, its state by the one rule of `server/ledger/status.py`, the day it was approved and its payment's day, way and check number or reference. It holds no description, no fund, no account, no due day and nothing of a person.
5. A vendor's access is its login's alone, and a person ends it by disabling the login. Whether a vendor is marked active plays no part.
6. The product sends nothing: a person hands the link over.

Portal rule 2 gains "nor a vendor's".

## Known limits accepted for this piece

- A vendor reads an invoice only once it is a bill. One that was sent and not yet recorded, or set aside in the inbox, is not there, and the page says to write to the company.
- No day says when an invoice was received.
- A vendor with one address at two management companies has two logins, at two addresses.
- Two vendors of one company with one email address cannot both have a login.
- A login's address is its invite's, which was the vendor's record's on the day of the invite. A change of the record after the password was set does not change the login: the card shows the address the vendor signs in with, and a new invite makes a login under the new one.
- A bill is shown to its vendor from the moment it is recorded, before anyone approved it. One recorded under the wrong vendor shows that vendor another's invoice, its association, number, day and amount, and nothing in the product takes a bill back: no command voids one. The company can do nothing about it today but pay or leave it.
- Making a vendor inactive does not end its access. A person who wants it ended disables the login.
- A login, on or off, keeps its address until a new invite is used, and `email_in_use` looks at logins that are off too. So after one vendor's wrong address is put right, the vendor whose address it was is refused an invite until the first vendor's new link is used; and two vendors with logins whose addresses are exchanged are each refused. The way out is a third address for one of them.
- An invite that a change of the vendor's address has spent works again where the address is put back within the invite's seven days and no newer invite was made.
- A link shown on the card stays there while another person changes the vendor's address, until the card is drawn again or a button is pressed. It opens nothing meanwhile.
- A staff member whose address begins with `vendor:` can no longer sign in, as one whose address begins with `portal:` cannot today. Nothing makes such an address.
- Anyone who knows a vendor's address and the company's id can lock that login for fifteen minutes by five wrong passwords, and each failed sign-in under a new name stores a row of the lockout for a caller with no session, as for an owner's sign-in.
- The two modules of logins are held together by a test of their functions' names, and by nothing that reads their bodies.
- On a hosted copy a visitor makes a vendor's login by hand, and everyone who signs in as staff there can turn it off.

## Rollback Plan

Revert the merge. A hosted copy keeps the two tables, and a login a visitor made there opens nothing once the endpoints are gone.

## Effort Estimate

The session's estimate: one build of about the size of the owner's portal, less its balances. No model call and no spending.

## Out of Scope

- Submitting an invoice, choosing how to be paid, bank details, and a vendor's own records.
- A vendor seeing an invoice email that is not a bill.
- Sending the link, or anything, by email.
- A vendor that works for several management companies under one login.

## Related

`docs/specs/m3-1-owner-portal.md`, `docs/specs/m3-3-vendor-page.md`, `docs/specs/v2-vendor-records.md`, `docs/decision-logs/0072`.

## Settled at the merge

Settled by the founder's session on 2026-12-02, when the piece was merged. The text above stands as it was written; where it differs, this stands.

1. **Built on a `main` that moved only in its documents.** The branch was cut from `main` at `f288583`. While it was built `main` gained one spec, `docs/specs/s1-work-that-starts-by-itself.md`, and a paragraph of decision log `0072`, so nothing of the code was joined at the merge. With this piece `main` holds 71 registered commands, a third kind of login, two tables more, both fenced, six endpoints for a vendor and two for staff, and 111 photographs, a hundred and two of them the look's file's, `110` and `111` this piece's; 3,711 server tests, 3,674 side by side and 37 one after another, 1,432 tests of the screens in 90 files, and five browser runs of 113, 1, 9, 7 and 1 tests. The demo keeps its 72 steps.
2. **Two stops of the build, each built one way, and settled so.** The card reads again after every press that was answered, carried out or refused, and not after a press that got no answer, which is handled as the Owners page handles one, so that the same button sends the same key. And a vendor with no email is offered no **Invite**, **New link** or **Reset link**, while **Disable** and **Enable** stay, since a person ends a vendor's access by disabling the login; no vendor reaches a login without an address through the product.
3. **Where the code was not what the spec said.** The names written outside the action layer are held by tests that read the server's files, which now read three files and hold six names. Five test files draw the staff's vendor page, and each gives the card's reading a route. `COLLATE "C"` changes no order in this database, so a test holds the statement's words. The owner's portal has no test of its log lines, so the vendor's was written from the tree's one use of `caplog`. And a name an item's schema lacks never leaves the server, so the test of an item's names also calls the reading's own function.
4. **Four tests more than the spec names**, each after a break that every test had passed: an invite of a login that is off, in `test_invite_works_once`; `test_a_login_that_is_off_does_not_sign_in_with_its_password`; a check's number drawn for a transfer, in a page test; and the line "Signs in as" outside the state `active`, in an assertion. The owner's portal's own test of an invite still has the first gap.
5. **Known limits added to the list above**, from three fresh readings and the photographs, none with anything built for it:
   - Sign-out is not confirmed. The vendor's app shows the sign-in page whatever the server answered to the sign-out, as the owner's does: where the server answers with an error at that moment the session still works, and the next person at that browser reads the invoices.
   - Two logins in one browser. The invoices' reading names no vendor, and a page asks who is signed in once. A person with logins at two companies who signs in to the second in another tab and then presses **Load more** or a choice in the first reads the second login's rows under the first vendor's name. Nothing of another person's is shown: the rows are the signed-in login's own.
   - The card's line for a failed reading offers **Try again** to an accountant, a read-only member and a page with no session, where the spec has no button for them. It reads, and changes nothing.
   - On the vendor's page a first reading that fails under a choice takes the choice's links away with the rest, and the way back is the browser's Back or a reload. A vendor whose session ended sees "Could not load" for a moment before the page leaves for the sign-in. And **Sign out** can be pressed twice while its request is away.
   - That the token leaves the address so that the browser's Back does not hold it is held by no test: the page tests run in a router that has no browser's history.
   - A sign-in is limited by the lockout of its name alone. Each request under a new name costs one hash and stores one row of the lockout, with no end, as on the staff's sign-in and the owner's.
   - An invite holds the vendor's address as it stands when the command runs, and neither its result nor the card says which address that was: a manager who presses **Invite** on a page drawn before another person changed the address makes an invite for the new one.
   - An answer the view does not make is not marked: by a reading of the code, which no test shows, an error raised inside a view leaves as a 500 with no `no-store`, as the owner's portal's does. It holds nothing of a vendor.
   - A password and a token have no greatest length of their own, only the request's; and by a reading, a cursor made of deeply nested brackets may be answered 500 where 422 is meant, as the owner's lists' may.
   - The older tests that draw the staff's vendor page whole give the card's reading a route that never answers, so their lists of the page's pills and buttons are of a page whose card is still waiting. The card's own file holds its pill and its buttons in every state; the whole page with the card loaded is held for three roles in one state.
   - A failed run of a browser file can leave a link or a password of the made-up world in `web/test-results/`, which git ignores: Playwright writes what the page showed when a step failed. The vendor's file closes such a page first; the owner's older file does not.
   - At 390 wide the vendor's table ends flush after its third column, so that nothing shows that four more stand to the right, and **Sign out** stands on a line of its own in the bar. A transfer's reference breaks after its hyphen.
   - On a hosted copy no vendor holds a login until a visitor makes one, so nobody has seen the vendor's page there.
6. **What the founder's session checked before the merge.** Its own gate from a clean state on the head, `e74a112`, each step exit 0, `make check` in 2,231 seconds and `make check-prod` in 225, whose three loads each said "all 72 steps ran" and gained 27,009, 28 and 0 audit entries. Ten deliberate breaks of its own, each caught by a test for the reason meant: the sums of the invoices' reading taken over every vendor; a login that is off passed by the session's check; a session of another company passed by it; the owner's salt for a vendor's token; no hash for a login that is not there; the staff's backend no longer refusing a vendor's name; `invite_vendor` carried out for an agent; a link still usable after the vendor's address changed; on the screens, a path that only begins with `/vendor-portal` mounting the vendor's app; and anything at all remembered as a company. A fresh reading of every edit to an existing test, 20 files, which found no assertion removed or made looser and no test deleted or skipped. A fresh reading of the server's code for eleven things that must hold, which found all to hold and no defect above low. A fresh reading of the screens' code, which found no way for one vendor to read another's and the limits above. The 76 changed files held to the table of files. And the photographs `110` and `111`, with the figures of `110` added up by hand.
7. **The commits.** Eleven on `f288583`. The builder's gate ran from a clean state on `0084307`, each step exit 0 at the first try, and one commit of documents followed it; the founder's session's own ran on the head.
8. **What a release adds.** One migration, the vendor portal's first, which adds the two tables and changes no table that exists, and no step of the demo. A copy keeps the two tables where the code is reverted, and the migration is never taken back on a hosted copy (inbox rule 10).
9. **Text for `CLAUDE.md`.** The fifth piece of M3 in the paragraph of the specs; in the row of `make check` the vendor's walk, the hundred and two photographs, the vendor's page at 390 by 844 and the one vendor left with a login that is turned off; portal rule 2's three words; "Vendor portal rules" 1 to 10, the six of this spec and four that the build found a later builder needs; name rule 3; and vendor page rule 5.
10. **Merged on the founder's session's own recommendation.** The founder was away and had said on 2026-12-01 to go by the founder's session's recommendation on any question meanwhile. The merge of this piece was such a question, and every check above had passed. Two more were decided the same way, and each can be decided otherwise: the two stops of point 2 stand as built; and the limits of point 5 stand, with sign-out and the two logins in one browser first among what a round of repairs should take up, for the owner's portal as well.

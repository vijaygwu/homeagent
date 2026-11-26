# M3 piece 1: the owner portal, sign-in and balance, version 1

Shared conventions: `docs/specs/m0-foundations.md` and `docs/specs/m1-ledger.md`, including its "Third slice". Branch: `m3-1-owner-portal`, cut from the commit of `main` that holds this spec, the "Third slice" of `docs/specs/m1-ledger.md` and `docs/decision-logs/0026`. Depends on child 7 of M1 merged, which it is. It does not depend on `m4-1-invoice-agent` or on `m1-8-budgets-statements`, which are built at the same time, and uses nothing from either. It is the first piece of the plan's milestone M3.

The founder's session makes the worktree and its `.env`, with a Compose project name and three ports of its own. Do not change them, and never run a Compose command against another project: `make check` wipes the database of the project it runs in.

## Context

Only staff can sign in. An owner who wants to know what they owe has to ask the management company, and somebody has to look it up and answer. This piece gives an owner a login of their own and one page: what they owe or have in credit for each home they own, and the charges and payments behind that number.

There is no email sending yet. So a staff member makes an invite link for an owner and passes it on by whatever means they have, and the owner sets their own password with it. Staff are never told an owner's password, and every time a staff member takes a link, the audit log says who took it.

An owner reads and changes nothing. Paying online needs a payment processor and comes later.

## Current State

Verified 2026-11-26 on the code of `main` at `e6acd75`, to be re-read before starting. The commits after it add only documents:

- `StaffUser` is the only model that signs in, and `AUTH_USER_MODEL` (`server/accounts/models.py:22`, `server/homeagent/settings.py:88`). `Person` has a nullable `email` and no password (`server/tenancy/models.py:99`); its docstring says people do not sign in during M0.
- Sign-in is `POST /api/auth/login` (`server/accounts/api.py:56`): the email is trimmed and lowercased, then `authenticate(request, username=email, password=...)`, then `login()`, then `request.session["company_id"]`. Any string reaches `authenticate` as the name. `StaffBackend` finds the user through `staff_lookup`, a function owned by the owner role, because the company is not known until the user is found (`server/accounts/backends.py:13`, `server/accounts/migrations/0001_initial.py:13`). For that reason `staff_user`, alone among the tables, has the fence's policy without `FORCE` (`server/tenancy/rls.py:11`). The loader has a second function of that kind, `staff_emails_taken` (`server/accounts/migrations/0002_staff_emails_taken.py:7`). There is no other.
- Every signed-in endpoint uses `StaffSessionAuth`, which sets the company from the session and only then accepts `request.user`, if it is an active `StaffUser` of that company (`server/accounts/auth.py:16`).
- Lockout is django-axes 9.1.0 with the standalone backend: five failures for one name lock it for 15 minutes, counted by the `username` passed to `authenticate` (`server/homeagent/settings.py:110`). A success resets the count through Django's `user_logged_in` signal, under the name `user.get_username()` returns. `server/accounts/tests/test_settings.py:82` asserts the exact list of authentication backends.
- Passwords are hashed with Argon2 (`server/homeagent/settings.py:93`) and must pass four validators, with a minimum length of 12 (`server/homeagent/settings.py:97`). A session lasts twelve hours (`server/homeagent/settings.py:77`).
- `bootstrap.py` is the only code that creates staff users. It writes outside the action layer by design and writes its own audit entry, which never holds the password (`server/accounts/bootstrap.py:65`). `Actor.system(` may appear only in the files that `server/actions/tests/test_permissions.py:77` lists and in `tests/` folders; `server/conftest.py` is not one of them.
- A command's result is stored in `command_result.result` and its payload in `audit_entry.payload` (`server/actions/models.py:136`, `server/audit/models.py:37`). Anything secret in either would be kept in plain text.
- The default privileges give the app role `SELECT, INSERT, UPDATE, DELETE` on every new table (`db/privileges.sql:4`). A migration takes away what a table must not allow.
- An ownership is a person, a unit, a `start_date` and an optional `end_date` (`server/tenancy/models.py:113`). `set_ownership` replaces a unit's owners from a date on: it ends every open row on that date and opens new ones, also for an owner who stays (`server/actions/commands/set_ownership.py:64`). A unit may have several owners at once.
- An owner's account is kept per unit. A unit's balance is what its lines on `assessments_receivable` add up to as a debit, less what its lines on `prepaid_assessments` add up to as a credit, and it equals its charges less its payments, which `owner_ledger_problems` requires (`server/ledger/checks.py:113`). The oracle gives the same figure as `unit_balances` (`server/world/oracle.py:118`). Only general entries can be reversed, so no charge or payment is ever undone.
- `server/ledger/tests/test_registry.py:110` asserts that every registered command's module starts with `actions.commands.` or `ledger.commands.`; the two prefixes are on line 111.
- In the world for seed 1 at full scale there are 7,183 persons, each with an email of its own at `example.com`, and 4,878 ownerships, one per unit, each naming one or more persons and starting 2025-01-01. The persons of the test fixture have no email (`server/conftest.py:172`).
- The web app is one `App` that asks `GET /api/me` when it starts (`web/src/App.tsx:16`, `web/src/session.ts:9`). Its API client sends the browser to `/signin` on a 401 from anything but the staff sign-in (`web/src/api/client.ts:40`); the `GET /api/me` made at start goes through a second client that does not (`web/src/api/client.ts:66`). A key scope for `keyFor` has three parts: a user id, a command and a row id (`web/src/idempotency.ts:10`). There is no page that lists units or owners.

## Decisions made by the founder on 2026-11-26

| Decision | Choice |
|---|---|
| How an owner gets a login | A staff member makes an invite link, and the owner sets their own password with it. |
| What the owner sees | The balance of each home they own, and the charges and payments behind it. |
| How it is built | In its own worktree, at the same time as budgets and statements, while agent 1 is not yet merged. |

Design decisions that follow. The reasons are in `docs/decision-logs/0026`:

| Area | Decision |
|---|---|
| Where it lives | A new Django app, `server/portal/`. `server/accounts/` changes in two small places, named below. |
| Who may have a login | A person who owns a unit today: an ownership that has started and has not ended. Not a tenant and not a board member, unless they also own. |
| One login per person | Across all of a person's units and associations in one company. The email is the person's email on the day of the invite and is unique among the portal logins of that company. A staff user and a portal login may share an email: they are two tables and two sign-in pages. |
| A sign-in address per company | Owners of a company sign in at `/portal/signin/<company id>`. The company's id goes with the email and the password, so sign-in looks only at that company's logins and needs no lookup that crosses companies. |
| The link | It holds the invite's id and the company's id, signed with the server's secret. It is worked out when a staff member takes it and stored nowhere, so it is in no table, no audit entry and no stored command result. The token is in the part of the address after `#`, which a browser does not send to a server, so it is in no server's log. It works once, for seven days, and only while it is the person's newest invite. |
| Taking a link | An admin or a manager takes the link with a request that writes an audit entry naming them, the person and the invite. |
| Setting a password | Done outside the action layer, the way `bootstrap.py` creates staff, because a command's payload is stored and a password must not be. It writes its own audit entry. |
| A forgotten password | Staff make a new link for a person who already has a password. Using it replaces the password. |
| Shutting access | A staff command shuts a person's access and opens it again. Shutting works before a password is set as well as after. It ends open sessions for good, throws the password away, and kills every link made before it. Opening it again restores none of them, and throws the password away once more in case the login was shut some other way: the owner needs a new link. |
| Another company's logins | Nothing a company's staff can do depends on, shows, slows or blocks a login at another company. The invite, the setting of a password, sign-in and the lockout count each look at one company only. That is why a login's email is unique per company and not across all of them, and why each company has its own sign-in address. |
| Sessions | The same session cookie as staff. A browser holds one session at a time: signing in on one side ends the other. A portal session is refused by every staff endpoint and a staff session by every portal endpoint. |
| Lockout | The same five failures and fifteen minutes, counted apart from staff and apart for each company, under the name `portal:<company id>:<email>`. The staff sign-in refuses an email that, trimmed and lowercased, starts with `portal:`, so one side cannot be locked from the other. |
| The balance | Read from the books, as of the database's `CURRENT_DATE`. An entry dated later is not counted. |
| The history | A unit's charges and payments from the day the person's ownership began. What happened before is one figure, the balance brought forward, so that an owner does not see a former owner's payments. |
| Who invites | An admin or a manager, as a person. An agent may propose an invite or a change of access, and no more. |

## Proposed Change

A new app with two tables, two commands, the code that sets a password, a second kind of session, nine endpoints, a page for staff and three pages for owners.

### Tables

In `server/portal/migrations/0001_initial.py`. Same base columns, `UNIQUE (company_id, id)` and two-column same-company constraints as every fenced table.

**`portal_user`**: a person's login. The model extends `AbstractBaseUser`, with `USERNAME_FIELD = "email"`.

| Column | Type | Rule |
|---|---|---|
| `person_id` | uuid | same-company reference to `person`; unique per company: one login per person |
| `email` | text, null | lowercase; unique within the company; null for a login that was shut before any link set a password |
| `password` | text | the hash, or Django's unusable password |
| `is_active` | boolean | true by default |
| `last_login` | timestamptz | from `AbstractBaseUser` |
| `password_invite_id` | uuid, null | same-company reference to `portal_invite`: the invite that set the current password; null while the login has no password |
| `access_changed_at` | timestamptz, null | when `set_portal_access` last changed `is_active` |

Fenced with `FORCE`, like every table but `staff_user`: sign-in knows the company before it looks for the login, so no lookup crosses companies and `RLS_NOT_FORCED` does not change. The migration revokes `DELETE` from the app role, which keeps `SELECT, INSERT, UPDATE`. No constraint ties `email` and `password_invite_id` to each other.

**`portal_invite`**: a staff member invited a person. Append-only like the ledger's tables: the migration leaves the app role `SELECT, INSERT`, and triggers refuse `UPDATE`, `DELETE` and `TRUNCATE` for every role. The triggers call a function of the portal's own migration, as the audit log's do (`server/audit/migrations/0001_initial.py:14`), not the ledger's. Fenced with `FORCE`. It does not point at `portal_user`. No constraint checks `expires_at`.

| Column | Type | Rule |
|---|---|---|
| `person_id` | uuid | same-company reference to `person` |
| `email` | text | the person's email on that day, lowercase |
| `expires_at` | timestamptz | exactly seven days after `created_at`: both are set by the same `INSERT` from Django's `Now()` |
| `invited_by_id` | uuid | same-company reference to `staff_user`; never null |

Every time this spec says the database's current time, or that a column is set to the time of a change, it means the statement's time, which is what Django's `Now()` gives. Plain `now()` is the transaction's start and is not used, so that an invite made after a change of access in the same transaction is still later than it. Every time it says today, or the database's current date, it means `CURRENT_DATE`, which is a date in UTC.

**Words used below.**

- A person *owns a unit today* when they have an ownership of it with `start_date` on or before `CURRENT_DATE` and no `end_date`, or an `end_date` after it.
- A login *has a password* when Django's `has_usable_password()` says so. An invite's `kind` is not stored: wherever it is shown it is `reset` if the person's login has a password at that moment, and `new` otherwise. In the audit entry of a password being set it is the kind the invite had just before.
- A person's *newest invite* is the one with the greatest `(created_at, id)`.
- An invite is *usable* when all of these hold: it is the person's newest invite; its `expires_at` is after the database's current time; it is not the `password_invite_id` of the person's login; the person owns a unit today; and the person has no login, or a login whose `is_active` is true and whose `access_changed_at` is null or before the invite's `created_at`. An invite that is not usable is *spent*, whatever the reason. Who made the invite, and who took its link, play no part: a link stays usable when that staff member is later deactivated.

### Commands

In `server/portal/commands/`, registered when the app is ready, as the ledger's are. Both set `agent_may_execute = False`. Neither moves money. `references` names the person for both, so a person of another company ends `not_found` before anything else. `association_of` returns nothing for both: a person may own units in several associations. Both end `denied_permission` for a caller that is not a staff member, the system actor included, the way `deciding_staff_id` does it (`server/actions/commands/approve_proposal.py:46`). Both first lock the person row with `select_for_update(no_key=True)`, so that an invite, a change of access and the use of a link take turns.

**`invite_owner`**: roles `admin`, `manager`. Payload `{person_id}`.

1. In this order: `no_email` if the person has no email. `not_an_owner` if the person owns no unit today. `login_disabled` if the person has a login whose `is_active` is false. `email_in_use` if another person of the same company has a login with that email. A login at another company is not looked for.
2. Insert the invite with the person's email, trimmed and in lowercase, and the caller as `invited_by`.

Result: `{invite_id, expires_at, kind}`, and nothing else. `kind` is `reset` for a person whose login has a password and `new` otherwise. `expires_at` is written as the audit log writes a time, with `iso_utc`. The result holds no link.

**`set_portal_access`**: roles `admin`, `manager`. Payload `{person_id, active: bool}`, where `active` is a strict boolean.

- With `active` false and a login that is on: set `is_active` false, set an unusable password, set `password_invite_id` to null, and set `access_changed_at`. With no login: `no_access` if the person has no invite at all, and otherwise create a login with no email, an unusable password, `is_active` false and `access_changed_at` set. So a link sent to the wrong person can be killed before it is used, and since that login holds no email, shutting it can never collide with the login of another person who has the same email.
- With `active` true and a login that is off: set `is_active` true, set an unusable password and `password_invite_id` to null again, and set `access_changed_at`. So a login that was turned off in some other way, with its password still in place, does not come back with it: the owner needs a new link. `no_access` if the person has no login.
- A call that asks for the state the login is already in changes nothing and ends `executed`.

Result: `{active}`. The command changes rows only through `server/portal/logins.py`.

New error codes, each answering 409 over HTTP: `no_email`, `not_an_owner`, `login_disabled`, `email_in_use`, `no_access`.

### Links and setting a password

`server/portal/logins.py` is the only code that creates or changes a `portal_user`, apart from Django's own update of `last_login` at sign-in, the exception `docs/specs/m0-foundations.md` makes for staff. Its functions do the database work with no request, so that the fixture and the command can call them, and the endpoints below wrap them. Setting a password is two functions: one reads a token and gives the company's id and the invite's id, which is step 1 below, and one takes those two ids and a password and does steps 2 to 5. The fixture calls the second.

The token of an invite is `django.core.signing.dumps({"c": <company id>, "i": <invite id>}, salt="portal.invite")`, with both ids as text. The link is `/portal/activate#token=<token>`. The invite's own row decides whether it still works. A token cannot be guessed, since it is signed with the server's secret, so the two endpoints that take one count no failures and lock nothing.

Setting a password, given a token and a password:

1. Read the company's id and the invite's id out of the token with `django.core.signing.loads` and the same salt. A token that does not verify ends as not found.
2. Fence to that company and load the invite; not found if there is none. Lock its person row as the commands do. Not found if, under the lock, the invite is spent.
3. Check the password with `validate_password`, giving it a user that carries the invite's email. A refusal reports the validators' messages and changes nothing.
4. With no login: insert one with the invite's email, the password and `password_invite_id`. With a login: set its email to the invite's, its password and its `password_invite_id`. An email that the login of another person of the same company already holds ends as a conflict and changes nothing. The insert or the update is itself the check, as in `server/accounts/bootstrap.py:101`: a violation of the unique key on the email is the conflict, so that two people who set a password at the same moment cannot both take one email. A login of another company with that email is not looked for and is no obstacle.
5. Insert an audit entry in the same transaction, as `_audit` in `bootstrap.py` does: `actor_type` `system`, `actor_id` null, `command_name` `activate_portal_login`, `outcome` `executed`, payload `{person_id, invite_id, kind}`, a new `request_id`, and every other column null. It never holds the password or the token.

Taking a link, for a staff member and an invite: not found if the invite is spent or not visible; otherwise insert an audit entry with `actor_type` `staff`, the staff member's id, `command_name` `take_portal_link`, `outcome` `executed`, payload `{person_id, invite_id}`, a new `request_id` and every other column null, and return the link's path. The entry never holds the token.

### Signing in, and the two kinds of session

- `portal.backends.PortalBackend` is added to `AUTHENTICATION_BACKENDS` after the staff backend. The portal's sign-in is given a company's id, an email and a password. The id is typed as a UUID in the body, so anything else answers 422 as a malformed body does elsewhere, and the name below is built from its canonical text, lowercase with hyphens, so that one login is never counted under two names. It trims and lowercases the email, answers 401 `invalid_credentials` at once for an email of more than 200 characters or one that holds a NUL character, and otherwise calls `authenticate(request, username="portal:" + <company id> + ":" + email, password=password)`.
- The portal backend handles only a name with the prefix `portal:`. It fences to the company the name gives, looks among that company's logins for one with that email whose `is_active` is true, and checks the password. When it finds no login, also because no such company exists, it hashes the password anyway, as `StaffBackend` does, and a login with no usable password costs a hash as well, so that every refusal takes as long as a wrong password. Called in process with a name whose company part is not a UUID, it hashes and returns nothing. Its `get_user` returns the `PortalUser` with that id, or nothing, as `StaffBackend.get_user` does for staff (`server/accounts/backends.py:42`).
- `StaffBackend.authenticate` returns nothing for a name that starts with `portal:`, before any lookup or hashing. The staff sign-in view answers 401 `invalid_credentials` for an email that, after it has trimmed and lowercased it, starts with `portal:`, before it calls `authenticate`, so that nothing typed on the staff page counts against a portal login. These are the two changes to `server/accounts/`.
- `PortalUser.get_username()` returns `portal:<company id>:<email>`. Nothing calls `full_clean()` on a `PortalUser`: Django's own `clean()` would write that name into `email`. It is the name the failures are counted under, so that the reset on a success clears that count and no other: not the staff count of the same address, and not another company's.
- The endpoint then calls Django's `login()` with `backend="portal.backends.PortalBackend"` and sets `request.session["company_id"]`, as the staff sign-in does. Setting a password signs the person in the same way. Django ends a session that belonged to another user.
- `portal.auth.PortalSessionAuth` is `StaffSessionAuth` for the other model: it sets the company from the session, and only then reads `request.user`, and accepts it only if it is an active `PortalUser` of that company.
- A changed or unusable password ends every session opened under the old one, because Django compares the session's hash of the password on every request.

This was read from the source of django-axes 9.1.0 (`axes/helpers.py`, `get_client_username`; `axes/handlers/database.py`, `user_logged_in`) and from knowledge of Django's `login()` and `get_user()`, and not run. If a step does not behave as written, keep criteria P1-4, P1-5, P1-7 and P1-10 to P1-13 as they are, choose the nearest mechanism that meets them without a new dependency and without writing a lockout or a session by hand, and record it in the decision log. The same holds for how the `no-store` header below reaches a refusal. For this mechanism only, that replaces rule 6 of `docs/specs/m0-foundations.md`, which would have you stop. The mechanism chosen may change only files under `server/portal/` and the two files of `server/accounts/` the table of shared files names. If it needs anything else, a change to `server/homeagent/settings.py` beyond the two lines in that table among it, that is still a reason to stop.

### Endpoints

All in `server/portal/api.py`, on a router that `server/homeagent/api.py` adds. Every `POST` is CSRF-protected: the three that need no session through `csrf_protect`, the way the staff sign-in is, and the two that need a session through the session's auth class, as every signed-in staff endpoint is. The pages get the cookie from the existing `GET /api/auth/csrf`. Every answer that an operation under `/api/portal/`, or the taking of a link, returns carries a `Cache-Control` header that contains `no-store`, its refusals included. An answer made before any operation runs, such as a 405 for a wrong method, is not meant. Django's `never_cache`, applied to each of those operations through `decorate_view` the way `csrf_protect` is at `server/accounts/api.py:57`, wraps the whole operation and writes one. Where an operation has both, `never_cache` is the outer of the two, so that the 403 of a missing CSRF token carries the header as well.

| Endpoint | Who | What |
|---|---|---|
| `GET /api/associations/{association_id}/owners` | staff, every role | The association's units and who owns each today, with the state of each person's portal access. |
| `POST /api/portal-invites/{invite_id}/link` | staff, `admin` and `manager` | Takes the link of a usable invite: 200 `{"path": "/portal/activate#token=..."}`. 403 `{"detail": "forbidden"}` for the other two roles, decided before the invite is looked at. 404 `{"detail": "not found"}` for an invite that is spent or not visible. |
| `POST /api/portal/invite` | anyone | Body `{token}`. 200 `{"full_name", "email"}`, the person's name and the invite's email, for a usable invite, so that the page can say whose password is being set. 404 `{"detail": "not found"}` otherwise. |
| `POST /api/portal/activate` | anyone | Body `{token, password}`. Sets the password as above, signs the person in, and answers as `GET /api/portal/me`. 404 `{"detail": "not found"}` for a token that does not verify or an invite that is spent. 400 `{"error": "weak_password", "messages": [...]}`. 409 `{"error": "email_in_use"}`. |
| `POST /api/portal/login` | anyone | Body `{company_id, email, password}`. 200 as `GET /api/portal/me`; 401 `{"error": "invalid_credentials"}`, also for a company that does not exist; 403 `{"error": "locked"}`. The email is trimmed and lowercased first. |
| `POST /api/portal/logout` | portal | 204. |
| `GET /api/portal/me` | portal | `{"person": {"id", "full_name"}, "email", "company": {"id", "name"}}`. |
| `GET /api/portal/units` | portal | Every unit the person owns today, with its balance. |
| `GET /api/portal/units/{unit_id}/activity` | portal | The unit's charges and payments since the person's ownership began. |

A malformed id or cursor answers 422, as the existing endpoints do (`server/tenancy/api.py:72`). The first two need a staff session and answer 401 without one or with a portal session. The next three need no session. The last four need a portal session and answer 401 without one or with a staff session.

**Owners.** One item for each pair of a unit of the association and a person who owns it today; a unit with no owner today has no item. They come in unit label order by code point, which is `COLLATE "C"` in the database, then unit id, then person id, paged with `cursor` and `limit` (default 50, from 1 to 200) as `GET /api/associations` is. The cursor is opaque and made in `server/portal/`; `server/tenancy/api.py` does not change. An association that is not visible answers 404 `{"detail": "not found"}`.

```
{"items": [{"unit": {"id", "label"},
            "person": {"id", "full_name", "email": null | "..."},
            "portal": "none" | "invited" | "active" | "disabled",
            "access_changed_at": null | "<time>",
            "last_invite_id": null | "<id>",
            "invite": null | {"id", "expires_at", "kind": "new" | "reset"}}],
 "next_cursor": null | "<opaque>"}
```

`portal` is `disabled` for a login that is off; `active` for a login that is on and has a password; `invited` for a person with a usable invite and no password; and `none` otherwise. `person.email` is the person's email as it is today. `invite` is the person's usable invite, if there is one, also beside `active`. `last_invite_id` is the id of the person's newest invite, usable or spent, or null when there has been none. Times are written with `iso_utc`.

**Units.** In association name order and then unit label order, both by code point (`COLLATE "C"`), then id. Not paged.

```
{"as_of": "YYYY-MM-DD",
 "items": [{"unit": {"id", "label", "street", "city", "postal_code"},
            "association": {"id", "name"},
            "owned_since": "YYYY-MM-DD",
            "has_ledger": true | false,
            "balance_cents": <signed>, "brought_forward_cents": <signed>}]}
```

`as_of` is `CURRENT_DATE`. `owned_since` is the start of the person's unbroken run of ownerships of that unit that reaches today: the `start_date` of the earliest ownership in the chain in which each next one starts on the day the one before ends. So an owner who stays when a co-owner is added keeps their date. `balance_cents` is what the unit's lines on `assessments_receivable` add up to as a debit, less what its lines on `prepaid_assessments` add up to as a credit, over entries dated on or before `as_of`: above zero is owed, below zero is a credit. `brought_forward_cents` is the unit's charges due before `owned_since` less its payments received before it; like the balance, it counts nothing dated after `as_of`. An association has a ledger when it has a `ledger_account` row. With no ledger both are zero and `has_ledger` is false. Both are signed, by the exception the parent's "Third slice" states. A figure above `MAX_SAFE_CENTS` in absolute value answers 500 `{"detail": "figure too large"}`, as the trial balance does.

The figures come from one function in `server/portal/balances.py`, which takes a unit's id, an `owned_since` date or none, and the date to read as of, and returns the balance and the brought-forward figure. With no `owned_since` the brought-forward figure is zero. A second function there lists the activity below and takes the same three, with a cursor and a limit. The date is an argument so that a test can ask for a day of the past; the endpoints pass `CURRENT_DATE`.

**Activity.** 404 `{"detail": "not found"}` unless the person owns that unit today. For a unit they own whose association has no ledger it answers 200 with no item. The answer is the same for a unit of another owner, a unit of another company, a unit the person used to own, and an id that names nothing. Newest first: by date descending, then payments before charges, then id descending. Paged with `cursor` and `limit` as above.

```
{"items": [{"date": "YYYY-MM-DD", "kind": "charge" | "payment",
            "description": "...", "amount_cents": <above zero>}],
 "next_cursor": null | "<opaque>"}
```

A charge's date is its `due_date` and its description "Assessment <period_label>". A payment's date is its `received_date` and its description "Payment by check" for `check`, "Payment by bank transfer" for `ach` and "Payment by card" for `card`. Only items dated from `owned_since` to `as_of`, both days included, are listed. So for every unit, `brought_forward_cents`, plus every charge listed, less every payment listed, equals `balance_cents`.

### The pages

**For staff.** Route `/associations/:associationId/owners`, component `web/src/pages/Owners.tsx`. The table on the associations page gains a last column, "People", whose cell holds one link, "Owners".

- The page asks for the list with the default limit. A heading "Owners"; under it the line "Owners sign in at" followed by the whole sign-in address of the staff member's company, the page's origin and `/portal/signin/<company id>`; and a table: Unit, Owner, Email, Portal access, and a last column headed "Actions". "Load more" appends the next page. While the list loads the page says "Loading owners…"; when it fails, "Could not load the owners." with a button to try again; with no item, "No owners on file."
- Portal access reads "No login", "Invited, link expires 2026-12-03" with the date part of `expires_at`, "Active" or "Disabled".
- An admin and a manager see, by state: "Invite" for no login; "New link" and "Disable" for invited; "Reset link" and "Disable" for active; "Enable" for disabled. An accountant and a read-only user see no button. A person with no email shows no button, and the text "No email on file" in the Email cell.
- "Invite", "New link" and "Reset link" call `invite_owner`, then take the link, and show in that row a read-only field labelled "Sign-up link" holding the whole address, the page's origin followed by the path, a button "Copy", and the text "Give this link to the owner. It works once and expires on 2026-12-03." "Copy" writes the address to the clipboard where the browser has one, and otherwise selects the field's text. "Disable" and "Enable" call `set_portal_access`. After a command ends `executed`, the list is fetched again. A link that is shown stays in its row through that fetch, until the page is left, another link is made for that row, or that person's access is changed. A person who owns two units of the association has two rows: the link and any message are shown in the row that was pressed, and the other row shows the new state after the fetch.
- A refusal is shown in that row with `role="alert"`:

| Answer | Message |
|---|---|
| 409 `no_email` | This person has no email on file. |
| 409 `not_an_owner` | This person does not own a home today. |
| 409 `login_disabled` | This login is disabled. Enable it first. |
| 409 `email_in_use` | Another login already uses this email. |
| 409 `no_access`, and 404 from taking a link | This has changed. The list has been refreshed. (and the list is fetched again) |
| 403 | Your role cannot do this. |
| anything else | Could not save. Try again. |

- Idempotency keys come from `keyFor` (`web/src/idempotency.ts`). The row id of the scope is the person's id, `last_invite_id` or `none`, the portal state, and `access_changed_at` or `none`, joined by `:`. So a retry of a call whose answer was lost reuses its key. A second link gets a new key, also when the first was used or has expired in between, because `last_invite_id` has changed; and so does a second disabling after the login was enabled elsewhere, because `access_changed_at` has. `idempotency.ts` does not change.

**For owners.** A new component, `web/src/Root.tsx`, sends `/portal` and every path that starts with `/portal/` to a new `PortalApp` and every other path to `App`, and `web/src/main.tsx` renders `Root` where it rendered `App`. So the staff app's `GET /api/me` is never asked on a portal page. The portal's files are in `web/src/portal/`. It has an API client of its own there, with the CSRF header and nothing else: a 401 never leads to the staff sign-in page. It keeps who is signed in under its own query key, filled from `GET /api/portal/me`. On every path under `/portal` it asks `GET /api/auth/csrf` and then `GET /api/portal/me` once, when it starts, and no page sends a request of its own before those two have answered. When a person signs out, signs in or sets a password, and on any 401, the portal removes every query it has cached but its own session's, as `App.signOut` does for staff (`web/src/App.tsx:38`), so that one person's homes are never drawn for the next person in the same browser.

- `/portal/signin/<company id>`: "Email", "Password", "Sign in". It sends the company's id from its address with the two fields. A visitor who is already signed in to the portal is sent to `/portal`, whatever id the address holds. `/portal/signin` with no id shows no form, and the text "Use the sign-in address your management company gave you." Messages as the staff page: "Email or password is wrong", "Too many attempts. Try again in 15 minutes.", and for anything else "Sign-in failed. Reload the page and try again."
- `/portal/activate#token=...`: reads the token from the part after `#` once, keeps it in memory in a way that survives the page being mounted a second time, as React's strict mode does in development, and then replaces the address with `/portal/activate`, so that the token is not left in the address bar or in the back and forward history. It works the same for a visitor who is signed in: setting the password signs in as the link's person. Opened with no token, it shows the 404 text below. It asks for the invite and shows "Set a password for <email>", with "Password", "Repeat password" and "Set password". The two must match before anything is sent; if they differ the page says "The two passwords are not the same." On success it goes to `/portal`. A 404, from either request, shows "This link has expired or has already been used. Ask your management company for a new one." with `role="alert"`. A 400 lists the server's messages. A 409 shows "This email already has a login. Ask your management company for help." Anything else shows "Could not set the password. Reload the page and try again."
- `/portal`: a header with the company's name, the person's name and "Sign out". Then one section per unit, headed by the unit's label and street, with the association's name under it, and one sentence: "You owe $347.00 as of 2025-02-28.", "You have a credit of $347.00 as of 2025-02-28." or "Nothing is owed as of 2025-02-28.", with the amount from `formatCents` of the absolute value after a dollar sign. For a unit with no ledger: "No account has been opened for this home yet." Under it a table "Activity": Date, Description, Charge, Payment, newest first, with "Load more". When `brought_forward_cents` is not zero and the last page has been loaded, the table's last row reads `owned_since`, "Balance brought forward", and the amount: in the Charge column when it is above zero, and as a positive figure in the Payment column when it is below. A unit with no ledger shows no Activity table, and a unit with a ledger, nothing to list and nothing brought forward shows the table with the one row "Nothing yet." The page asks for activity with the default limit. Under the last unit, and also when the person owns nothing, the page says "To sign in again, use this address:" and the sign-in address of the person's company. A person who owns nothing today sees "No home is linked to this login." While the page loads it says "Loading…". When the request for units fails, "Could not load. Reload the page to try again." stands in place of the units; when a unit's request for activity fails, the same text stands in place of that unit's table only.
- When a person signs in or sets a password, the portal keeps the company's id in the browser's `localStorage` under `portal.company`. Anyone not signed in who opens `/portal`, anyone whose request for units or activity answers 401, and anyone who signs out, is sent to that company's sign-in address, or to `/portal/signin` when the browser holds no id. Any other path under `/portal` leads to `/portal`.

### Fixture

In `build_company`, the payload of the `create_person` call gains an email for the first of the two persons only: the name `owner` at the domain that company's admin already has in the fixture, which is the prefix in lowercase followed by `.example.com`. That one existing call may change. As its last steps the fixture invites that person as the admin and sets a password through `server/portal/logins.py`, the same password it gives its staff, so that both tables hold a row for both test companies. It takes no link. `CompanyData` may gain fields for that owner's person, email and login. `FENCED_TABLES` gains `portal_user` and `portal_invite` with 1 each, and the counts that rise: `command_result` by one, and `audit_entry` by two, with the comment above them. `expected_counts()` in `server/world/tests/loading.py` gains both tables with 0: the loader makes no login.

A test makes an expired invite, or an older one, by inserting a row as the app role with `created_at` and `expires_at` in the past. No clock is moved and no row is updated. A test that speaks of today, yesterday or tomorrow reads `CURRENT_DATE` from the database once and works from that.

### What the founder should see

After `make check`, with January and February 2025 of `assoc-001` closed: sign in as `manager1@example.com`, open Owners for Taylor Homeowners Association, press "Invite" on a row, open the link in a private window, set a password, and read that home's balance. Of the 272 units, 5 owe 347.00 each as of 2025-02-28 and 193 are in credit by 347.00 each, 66,971.00 together; the other 74 owe nothing. Each unit's figure is its assessments less its payments in `events.jsonl`. The database's date is today's, later than every entry, so the page shows the same figures.

## Acceptance Criteria

Invites and access.

- **P1-1.** `invite_owner` for a person who owns a unit today and has an email ends `executed` and stores an invite with the email in lowercase, an `expires_at` exactly seven days after its `created_at`, and the caller. The result has exactly the keys `invite_id`, `expires_at` and `kind`, and `kind` is `new`. For a person whose login has a password it is `reset`.
- **P1-2.** Each refusal ends with its code and changes nothing but the one audit entry every call leaves: `no_email`; `not_an_owner` for a person with no ownership, with an ownership that ended today or earlier, with one that starts tomorrow, and for one who only lives in a unit or sits on a board; `login_disabled`; `email_in_use` when another person of the same company has a login with that email. When a login of another company has that email the invite ends `executed`. A person of another company ends `not_found`. A call by the system actor ends `denied_permission`.
- **P1-3.** Roles, for both commands: `admin` and `manager` get `executed`; `accountant` and `read_only` get `denied_permission`. An agent's call ends `proposed` at the default level, and `set_autonomy_level` with `auto` ends `validation_error` for both.
- **P1-4.** Shutting access. After `set_portal_access` with `active` false on a login with a password: the right password answers 401 `invalid_credentials`; a session opened before answers 401 on its next request; a reset invite made before is spent everywhere. After `active` true: the old password still answers 401, the old session still answers 401, the old invite is still spent, and a new invite, once used, signs the person in. For a person with a usable invite and no login, `active` false makes a login that is off and the invite spent. `no_access` for a person with no login and no invite, and for `active` true with no login. A call that asks for the present state ends `executed` and changes nothing, `access_changed_at` included. A login turned off by a direct update of its row, with its password still in place, has no password after `active` true, and its old password answers 401.
- **P1-5.** Taking a link. An admin and a manager get the path of a usable invite, and each taking writes one audit entry `take_portal_link` with their id, the person and the invite. An accountant and a read-only user get 403 for a usable invite and for one that does not exist. It answers 404 for an invite of another company, an expired one, one that has been used, one that a newer invite replaced, one made before the access was shut, and one whose person no longer owns a unit. It answers 401 with no session and with a portal session. Every answer of it, the 401, the 403 and the 404 among them, carries a `Cache-Control` header that contains `no-store`. After an invite, its taking and its use, no row of `command_result`, `audit_entry` or `portal_invite` holds the first part of the token, the text before its first colon, which is the same for every token of that invite.

Setting a password.

- **P1-6.** `POST /api/portal/invite` shows the name and email for a usable token. It answers 404 with one and the same body for a token with one character changed, a token signed with another salt, and a token of each of the five kinds of spent invite: expired, used, replaced by a newer one, made before the access was shut, and one whose person no longer owns a unit.
- **P1-7.** `POST /api/portal/activate` with a usable token and a good password creates the login with the invite's email, answers 200, and leaves a session with which `GET /api/portal/me` answers 200. Exactly one audit entry `activate_portal_login` is written, naming the person and the invite and holding neither the password nor the token. The same token again answers 404 and changes nothing. A reset invite replaces the password: the old one answers 401, the new one 200, and a session opened with the old one answers 401.
- **P1-8.** A password of 11 characters, and three of at least 12 characters, one of digits only, a common one and one equal to the invite's email, each answer 400 with messages, and nothing is created and the invite stays usable. When the login of another person of the same company has taken the invite's email since the invite was made, the answer is 409 `email_in_use` and nothing is created. When a login of another company holds that email, the password is set as if it did not. A request with no CSRF token answers 403 as the staff sign-in does.
- **P1-9.** Two uses of one invite at the same time, in process, in two real connections, the second started while the first holds the person's lock, as `_race` in `server/actions/tests/test_concurrency.py:47` makes two calls overlap: one sets the password and the other ends as not found, and there is one login.

Signing in and sessions.

- **P1-10.** `POST /api/portal/login`: the right company, email and password answer 200 and open a session; a wrong password, an unknown email, a login with no usable password, the id of a company that does not exist, and an email of 201 characters answer 401 with one and the same body; the unknown email, the unknown company and the login with no usable password each still hash a password, seen by counting the calls to the password hasher; an email that holds a NUL character answers 401; the fixture's email, written in capitals with a space before and after it, signs in. With one email as a login at two companies under two passwords, each company's id signs in only with its own password, and the other company's password answers 401.
- **P1-11.** Lockout. Five wrong passwords lock that email at that company's portal, and the right password then answers 403 `locked`. A staff user with the same email still signs in on the staff side, and five failures on the staff side do not lock the portal login. A success on the portal resets that login's count and leaves the staff count of that email as it was, and the other way round. With one email as a login at two companies: five failures at the first lock it there and leave the second unlocked, and after four failures at the first, a success at the second, and one more failure at the first, the first answers 403 `locked`. Five failures sent with the company's id written in capitals count under the same name as the lowercase id: the next attempt, with the id in lowercase and the right password, answers 403 `locked`. A company id that is not a UUID answers 422. Five sign-ins on the staff page with the email `portal:<company id>:<owner's email>`, and five with the same text in capitals with a space before it, each answer 401 and leave the portal login unlocked.
- **P1-12.** Separation. With a portal session, every operation of the committed `web/openapi.json` outside `/api/portal/`, other than `GET /api/auth/csrf` and `POST /api/auth/login`, answers 401, every `POST /api/commands/<name>` and the taking of a link among them; the test takes the list from that file, so an endpoint added later is covered. With a staff session, the four portal endpoints that need a session answer 401. Signing in on one side with a session of the other side ends that session. Every answer of an endpoint under `/api/portal/`, the 401 and the 403 of a missing CSRF token among them, carries a `Cache-Control` header that contains `no-store`.
- **P1-13.** `POST /api/portal/logout` ends the session, and the next `GET /api/portal/me` answers 401.

What an owner sees.

- **P1-14.** `GET /api/portal/units` lists exactly the units the person owns today: a unit owned with someone else, and two units in two associations, are there; a unit whose ownership ended today or earlier, one whose ownership starts tomorrow, a unit the person only lives in, and every unit of another company are not.
- **P1-15.** The balance. A unit with one charge unpaid shows the charge as owed; partly paid, the rest; paid a month ahead, a credit; settled, zero. An entry dated the day after the date asked for is not counted. A unit of an association with no ledger shows `has_ledger` false and zeros.
- **P1-16.** The activity function lists the unit's charges and payments dated from `owned_since` to the date asked for, newest first, and pages; the endpoint asks for today, and answers 200 with no item for an owned unit with no ledger. For a person whose ownership began after the unit's first charges, the earlier charges and payments are not listed and `brought_forward_cents` is their charges less their payments. For an owner who stayed when `set_ownership` added a co-owner, `owned_since` is still their first day and nothing of theirs is brought forward; the co-owner's `owned_since` is the day they were added. In every scenario of P1-15 and this one, the balance brought forward, plus the charges listed on all pages, less the payments listed, equals `balance_cents`.
- **P1-17.** `GET /api/portal/units/{unit_id}/activity` answers 404 with one and the same body for a unit of another owner in the same association, a unit of another company, a unit the person used to own, and an id that names nothing.
- **P1-18.** Property: for any generated sequence of `bill_assessment` and `record_owner_payment` calls on three units with three owners of a new association, with dates in any order inside the open periods, as of every month end each owner's `balance_cents` equals that unit's charges less its payments, and the sum of the three equals the receivable account less the prepaid account, whichever calls were refused.
- **P1-19.** `GET /api/associations/{association_id}/owners` lists each pair of unit and owner of today with the right one of the four states, the right `invite` and the right `last_invite_id`, through an invite, its use, a reset invite, a disabling and an enabling; pages; answers 401 without a session and 404 for another company's association; and answers every staff role.

The database.

- **P1-20.** `portal_invite` refuses `UPDATE`, `DELETE` and `TRUNCATE` for the app role and the owner role; for the owner role a plain `TRUNCATE portal_invite` may be refused by the reference from `portal_user` first, as `server/ledger/tests/test_document_tables.py:289` notes for another table, and `TRUNCATE portal_invite CASCADE` is refused by the trigger. Both tables are fenced with `FORCE`, and `RLS_NOT_FORCED` is still exactly `staff_user`. The app role cannot delete a `portal_user`. By raw SQL the database refuses a second login for one person and a second login with an email already used in the same company; it accepts the same email in another company, and two logins with no email; it refuses an email with a capital letter in either table, an invite with no `invited_by_id`, and an invite for a person of another company. The migration creates no function that crosses companies: the functions that do are still exactly `staff_lookup` and `staff_emails_taken`, and sign-in reads `portal_user` through the fence.

The pages.

- **P1-21.** Owners page. It shows the sign-in address of the staff member's company. Each state shows its text and its buttons, to an admin and a manager only. After "Invite" the row shows the whole link, the copy button and the expiry, and with no clipboard "Copy" selects the field's text. Each refusal in the table shows its message. A retry of a lost answer sends the same idempotency key; a second link made after the first is shown sends a new one; a second "Reset link", made after the first link was used and the row is back in the state it was in, sends a new one; and "Disable", sent again after `access_changed_at` has changed, sends a new one. A link that is shown is still shown after the list is fetched again. The page shows its loading, failure and empty texts, and "No email on file" in the Email cell. Each row of the associations page ends with the link "Owners".
- **P1-22.** Portal pages. The sign-in page at `/portal/signin/<company id>` sends that id with the email and the password, shows its three messages, and sends a visitor who is already signed in to `/portal`; `/portal/signin` with no id shows its text and no form. The activate page reads the token from after `#` and then shows the address `/portal/activate` with no token in it, and still holds the token when it is mounted twice; shows the 404 text when opened with no token, shows whose password is being set, refuses two passwords that differ without sending anything, lists the server's messages on a 400, and shows its text for a 404, a 409 and any other answer. The home page shows each of the three sentences, the no-ledger text, the activity with "Load more", the brought-forward row only when it is not zero and only after the last page, in the right column, and the text for a person who owns nothing; a unit with no ledger shows no Activity table, and one with nothing to list and nothing brought forward shows "Nothing yet."; the portal asks `GET /api/auth/csrf` and `GET /api/portal/me` once at start on each of its paths; the page shows the sign-in address of the person's company, and its loading and failure texts. Opening `/portal` signed out leads to the sign-in address of the company the browser remembers, and to `/portal/signin` when it remembers none; so do a 401 from the units or the activity request and signing out; an unknown path under `/portal` leads to `/portal`; and a 401 on a portal page never leads to `/signin`. After one person signs out and a second signs in in the same browser, no home of the first is drawn at any moment, also before the second person's answer arrives. With `Root` mounted on a path under `/portal`, no request to `/api/me` is made; mounted on `/associations`, one is.

The world and the browser.

- **P1-23.** At small scale, for each of the three associations, after `replay_events` through 2025-01-31: for every unit, the balance function asked for 2025-01-31 returns the oracle's `unit_balances` figure for that unit, and after February is replayed, asked for 2025-02-28, February's. The test is `server/portal/tests/test_world_balances.py`. It calls `write_world` itself for a small world of its own, and loads and replays it with the functions the world's tests use, `loaded_dir` and `replay` of `server/world/tests/replaying.py` among them, which it may import; it takes the staff password from the environment as those tests do, and changes nothing under `server/world/`.
- **P1-24.** Playwright, against the database `make check` leaves. The test reads `replay-report.json` for the latest `through` of `assoc-001`, call it `T`, and works out from `events.jsonl` and `world.json` the unit of `assoc-001` that owes the most at `T` and the unit with the largest credit, the lowest key winning a tie, and the first person of each unit's ownership. As `manager1@example.com`: open Owners for the association, find the first unit's row by its label and its owner's name, pressing "Load more" until it is shown; it reads "No login"; press "Invite"; read the link from the field. In a new browser context with no cookies: open the link; the page names the owner's email; set a password; the home page shows that unit and "You owe" with the amount worked out, and as many activity rows as the unit has charges and payments through `T`. Sign out; the page shown is the sign-in page of that company, and `/portal` leads to it too; sign in with the email and the password; the same amount is shown; opening `/associations` leads to the staff sign-in page. Then the same for the second unit, which shows "You have a credit of" with its amount. Back as the manager, both rows read "Active". Like `bills.spec.ts`, the test passes once per database, and `make check` gives it a fresh one.
- **P1-25.** Each test in the Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **P1-26.** No degradation of existing functionality: `make check` exits 0 from a clean state. That it also exits 0 on `main` after the merge is checked by the founder's session.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Integration, commands | P1-1 to P1-4, in process and over HTTP | +20 |
| Integration, links and setting a password | P1-5 to P1-8 | +18 |
| Real commit | P1-9 | +1 |
| Integration, sign-in and sessions | P1-10 to P1-13 | +13 |
| Integration, what an owner sees | P1-14 to P1-17, P1-19 | +19 |
| Property | P1-18 with Hypothesis, 100 examples | +1 |
| Integration, database | P1-20 | +8 |
| Integration, replay | P1-23 | +2 |
| Vitest | P1-21, P1-22 | +24 |
| E2E | `web/e2e/portal.spec.ts` (P1-24) | +1 |
| Type check | Two commands added to `web/src/api/commands.typecheck.ts` | +2 calls each |

Cards. A card named for a page, `test_owners_page_actions` or `test_portal_pages`, stands once, in a comment at the head of that page's test file, and covers the tests in it:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_invite_owner_rules` | only a person who owns a home today, with an email no other login of the company uses, can be invited | an invite is stored for anyone else, or a refused call stores anything | one company |
| `test_same_email_at_two_companies` | nothing one company does shows, changes, locks or unlocks a login of another company with the same email | an invite, a password, a sign-in or a lockout count at one company is refused, answered or altered because of the other company's login | two companies; the two passwords differ |
| `test_link_is_stored_nowhere` | a link cannot be read back out of the database or the audit log | the part of the token that names the invite is found in any stored row, or the command's result holds more than its three keys | the three tables named; not the server's logs |
| `test_taking_a_link_is_recorded` | every link a staff member takes leaves their name in the audit log | a link is returned with no entry, or to a role or a session that may not have it | one invite |
| `test_invite_works_once` | a link sets one password, once, within seven days, and only while it is the newest and the person still owns | a used, expired, replaced, shut or tampered link is accepted, or the answers differ in a way that tells them apart | expired and older invites are rows inserted with past times |
| `test_activation_is_audited_without_secrets` | setting a password leaves a record that holds no secret | no entry is written, or it holds the password or the token | one invite of each kind |
| `test_concurrent_activation` | one link used twice at once makes one login | both uses succeed or two logins exist | two connections on one machine |
| `test_portal_lockout_is_apart_from_staff` | failures on one side never lock or unlock the other side's login of the same email | a count is shared, a success resets the other side's count, or the staff page counts against a portal login, however the name is typed | one email on both sides |
| `test_sessions_do_not_cross` | an owner's session opens no staff endpoint and a staff session no owner endpoint | any operation of the schema answers other than 401 to the wrong kind of session | the operations the schema lists on the day it runs |
| `test_shut_access_stays_shut` | shutting a person's access ends sign-in, open sessions and old links for good, also after it is opened again | an old password, session or link works after a disabling, with or without an enabling after it, or a login shut by a direct update comes back with its password | one login, and one person invited and never signed in |
| `test_owner_sees_only_homes_owned_today` | an owner sees the homes they own today and no other | a former, future, rented or foreign unit is listed, or a 404 differs by reason | four kinds of unit that must not show |
| `test_owner_balance_is_the_books` | the balance an owner reads is what the books say for that home on that day | the figure differs from the unit's lines, counts a later entry, or the history does not add up to it | hand-built books |
| `test_new_owner_does_not_see_old_payments` | a new owner sees one brought-forward figure and none of the former owner's items, and an owner who stays keeps their history | an earlier charge or payment is listed, the figure is wrong, or a staying owner's date moves | one change of owner and one added co-owner |
| `test_owner_balances_hold_for_any_sequence` | every owner's balance agrees with the documents and the control accounts after any sequence of billing and paying | a balance differs as of any month end | three units, generated data |
| `test_portal_tables_rules` | the two tables keep their rules against raw SQL, and no login is readable outside its company | a forbidden row or change is accepted, or a table is fenced without `FORCE` | the owner role can still drop a trigger |
| `test_owners_page_actions` | staff see the right actions for each state and get a link to hand over, every time they ask | a button shows to the wrong role or state, the link is missing, or a repeated action, such as a second reset link, replays an old answer | requests are stubbed |
| `test_portal_pages` | an owner can set a password, sign in and read a balance, is told plainly when a link is dead, and never sees the homes of whoever used the browser before | a page shows the wrong sentence, sends mismatched passwords, leaves the token in the address, draws another person's cached homes, or asks the staff endpoint who is signed in | requests are stubbed |
| `test_small_world_owner_balances_agree` | every unit's portal balance agrees with an independent calculation | any unit differs from the oracle | seed 1, small scale, two months |
| `web/e2e/portal.spec.ts` | a manager can invite an owner and the owner can set a password, sign in and read the right balance, in a real browser | any step of P1-24 fails | Chromium only; two owners; one association |

## Shared files this piece may change

`CLAUDE.md` says `server/actions/`, `server/tenancy/`, `db/init/` and every `migrations/` folder are owned by the founder. This table is the founder's sign-off for exactly these changes, reported under rule 3:

| File | Change |
|---|---|
| `server/portal/migrations/__init__.py`, `0001_initial.py` | Created. |
| `server/tenancy/tests/test_fence.py` | `FENCED_TABLES` gains the two tables and the counts under "Fixture". New same-company references added where the test lists them. |
| `server/accounts/backends.py`, `server/accounts/api.py` | The two refusals of a name that starts with `portal:`, and nothing else. |
| `server/accounts/tests/test_settings.py` | The expected list of backends at line 82 gains the portal backend, last. |
| `server/homeagent/settings.py` | `"portal"` added to `INSTALLED_APPS` after `"ledger"`, and the portal backend to `AUTHENTICATION_BACKENDS` after the staff backend. |
| `server/homeagent/api.py` | The portal's router added. |
| `server/ledger/tests/test_registry.py` | `portal.commands.` joins the allowed prefixes on line 111, and the comment on line 109 counts the packages again. |
| `server/conftest.py`, `server/world/tests/loading.py` | The fixture and the counts under "Fixture", the first person's email among them. |
| `server/actions/tests/` | Only if a test there fails because it lists every registered command, or every command an agent may not carry out: it gains the two. A test that is about the commands of `server/actions/commands/` stays about them. |
| `web/src/main.tsx` | Renders `Root` where it rendered `App`. |
| `web/src/App.tsx` | The route of the owners page. |
| `web/src/pages/Associations.tsx`, `Associations.test.tsx` | The new last column, and one more expected text per row. |
| `web/src/pages/Bank.test.tsx` | The exact list of a row's links that the test at line 501 asserts (line 520) gains a last pair, "Owners" and its address. |
| `web/src/api/commands.typecheck.ts` | Two calls per new command. |
| `web/src/styles.css` | The new pages' styles, appended at the end. Nothing that is there changes. |

A change to an existing test may add rows, names and counts. It may not remove an assertion or make one weaker. An existing test that fails only because it lists, one by one, the registered commands or their packages, the fenced tables, the references between them, the authentication backends, or the links and cells of an associations row, may gain the new names, pairs and counts, also where this table does not name it. Each such edit is listed under "Edits beyond the tables". If the piece cannot be built without any other change to an existing test or to a shared path, stop and report it.

Two other branches are open at the same time and also touch `server/conftest.py`, `test_fence.py`, `loading.py`, `server/homeagent/api.py`, `settings.py`, `server/ledger/tests/test_registry.py`, `App.tsx`, `Associations.tsx` and its test, `commands.typecheck.ts` and `styles.css`. Do not read or use those branches. In each of those files change only what this table and "Fixture" name, and otherwise add lines and leave what is there in its place: no reordering, no reformatting. The founder's session resolves the overlap when it merges.

This piece does not change `Makefile`, `docker-compose.yml`, `.env.example`, `scripts/`, `web/src/idempotency.ts`, `web/src/api/client.ts`, `server/tenancy/api.py`, `server/tenancy/rls.py`, any pinned hash, or anything under `server/ledger/` or `server/world/` other than the two test files named above.

## Rules for the implementing agent

Rules 1 to 12 of `docs/specs/m1-ledger.md` apply, with these changes and additions:

13. Progress goes in a new file, `docs/progress/m3.md`. It has one line per finished step, a "Deviations" list, an "Edits beyond the tables" list, and the text proposed for `CLAUDE.md`.
14. Choices this spec left open go in `docs/decision-logs/0028-m3-piece-1-choices.md`.
15. Break your own code on purpose in at least twenty-five places, and at least ten of them in what keeps one owner from seeing another's home, one kind of session from the other's endpoints, and a dead link from working.
16. No new dependency, in Python or in Node. No lockout, session, password hashing or signing written by hand: use Django's and django-axes'.
17. Never write a password, a token or a link to a log, a test's output, the progress file or a commit. The tests' passwords come from `HA_STAFF_PASSWORD` or are made up in the test.
18. Only made-up people: every email in a test or a fixture is at `example.com` or under it, as the fixture's are.
19. There is no deadline. If the work takes longer than the estimate, no criterion and no deliberate break is cut to finish sooner: what is not done is reported as not done.

## Rollback Plan

Revert the merge commit. The migration has reverse SQL. `make reset` discards the database, and `make check` rebuilds it. Nothing is deployed, no real person has a login, and the world's owners get one only when a test or a person makes it.

## Effort Estimate

| Part | Human | Coding agent |
|---|---|---|
| App, two models, migration, fence | 1.5 days | 1.5 hours |
| Two commands, links, setting a password, shutting access | 2.5 days | 2.5 hours |
| Sign-in, the second session, lockout | 2 days | 2 hours |
| The owner's endpoints and the owners list | 2 days | 2 hours |
| Staff page and three portal pages | 3 days | 3 hours |
| Fixture, tests, deliberate breaks, browser test, gate | 3.5 days | 4 hours |

About 14.5 days for a human team and 15 hours with a coding agent. These are estimates, not measurements.

## Files Reference

| File | Change |
|---|---|
| `server/portal/__init__.py`, `apps.py`, `models.py`, `migrations/0001_initial.py` | The app and two models |
| `server/portal/commands/invite_owner.py`, `set_portal_access.py`, `__init__.py` | Two commands |
| `server/portal/logins.py` | Links, and the only code that creates or changes an owner's login |
| `server/portal/backends.py`, `auth.py` | Sign-in and the portal session |
| `server/portal/balances.py` | A unit's balance, brought-forward figure and activity as of a date |
| `server/portal/api.py` | Nine endpoints |
| `server/portal/tests/` | Tests, `test_world_balances.py` among them |
| `server/accounts/backends.py`, `server/accounts/api.py`, `server/homeagent/settings.py`, `server/homeagent/api.py` | As in the table above |
| `web/src/Root.tsx`, `web/src/main.tsx`, `web/src/portal/` | The split, the portal's app, its client, its three pages and their tests |
| `web/src/pages/Owners.tsx`, `Owners.test.tsx`, `Associations.tsx`, `web/src/App.tsx` | The staff page, its link and its route |
| `web/e2e/portal.spec.ts` | Browser test |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated |
| `docs/decision-logs/0028-m3-piece-1-choices.md` | Choices the spec left open |
| `docs/progress/m3.md` | Progress lines and deviations |

## Out of Scope

- Sending the link, or anything else, by email, text or post.
- An owner asking for a link themselves, and "forgot password" without staff.
- Paying, payment plans, autopay and stored payment methods.
- Changing contact details, documents, requests, violations, announcements, and anything else the plan lists for the homeowner portal.
- Logins for tenants, board members and vendors.
- A second factor at sign-in, and TLS, which M0 left to hosting.
- An owner's own audit trail of sign-ins.
- Charges dated after today, which the page does not show until their day.
- A sign-in address a person can remember. It carries the company's id until companies have names of their own in an address.
- A former owner's login. It stays, shows no home, and is on no page; `set_portal_access` still shuts it. A link made for a person who then stops owning works again if they own a home again within its seven days.
- A link opened in a browser that is signed in as another owner: setting the password signs that browser in as the link's person. It does no harm while an owner can only read, and is to be looked at again when owners can pay or change anything.
- Hiding the day of a hand-over: a charge or payment dated on the day a new owner's ownership begins is shown to the new owner.
- Two people of one company with logins under one email.
- Telling an owner that staff made a new link or replaced their password. Any admin or manager can do both, and each is in the audit log.
- Stopping a link when the staff member who made or took it is deactivated.
- Throttling sign-in by network address. As for staff, an email can be locked for fifteen minutes by anyone who knows it.
- A staff email that starts with `portal:`. Bootstrap does not refuse one, and its holder could not sign in.
- Changing a person's email. Until that exists, a login's email changes only when a new link is used.
- Limiting a manager to assigned associations.

## Related

- `docs/plans/2026-11-23-agent-first-hoa-platform.md`: M3, and the demo month's "a homeowner gets a correct balance in the portal".
- `docs/specs/m0-1-skeleton-signin-tenancy.md`: the staff sign-in this mirrors and the fence.
- `docs/specs/m1-3-owner-vendor-ledgers.md`: the owner's account this reads.
- `docs/decision-logs/0026`: the founder's choices for this slice and the design.
- `docs/specs/m1-8-budgets-statements.md`: the other piece of this slice.

# M0 child 2: action layer and audit log

Parent: `docs/specs/m0-foundations.md`. Read it first for the decisions, the verified facts (cited here as "fact n"), the shared conventions and the rules for the implementing agent.

## Context

The product's central rule is that every change to data goes through one typed, permissioned, audited command, and that an AI agent's commands are held to an autonomy level and a spend cap that it cannot change. This child builds that path, the audit log behind it, and the first 14 commands.

## Current State

Child 1 is merged. This child relies on these parts of it. It changes two of them, as described below: the bootstrap functions gain an audit entry, and the `two_companies` fixture is rebuilt on commands. Everything else behaves as before:

- Tables `company`, `staff_user`, `association`, `unit`, `person`, `ownership`, `residency`, `board_seat`, `vendor`, `staff_assignment`, all fenced, with `UNIQUE (company_id, id)` on `association`, `unit`, `person` and `staff_user`.
- `tenancy.context.set_company`, `tenancy.rls.enable_rls` and `same_company_fk`.
- `accounts.auth.StaffSessionAuth`, which sets the company and returns the staff user as `request.auth`.
- `accounts/bootstrap.py`, the two bootstrap commands, and the `two_companies` fixture.
- The Makefile, Compose services, `scripts/test_db.sh`, `server/conftest.py`, and the API client in `web/src/api/client.ts`.

## Proposed Change

Add `actions` and `audit` to `INSTALLED_APPS`. This child adds no packages.

### Tables

Same conventions as child 1: `id` with `db_default=UUID7()`, `created_at` unless stated, explicit `db_table`, `enable_rls` on each, and `same_company_fk` for `autonomy_setting.association_id`, `spend_cap.association_id`, `proposal.association_id`, `proposal.proposed_by_agent_id` and `proposal.decided_by_staff_id`. Call `company_unique("agent")`; `association` and `staff_user` already have theirs from child 1.

```
agent             company_id fk, name text, is_active bool default true, unique (company_id, name)
autonomy_setting  company_id fk, association_id fk null, command_name text,
                  level text check in ('off','suggest','auto'),
                  UniqueConstraint(company_id, association_id, command_name, nulls_distinct=False)
spend_cap         company_id fk, association_id fk null, command_name text,
                  cap_cents bigint check (cap_cents >= 0),
                  UniqueConstraint(company_id, association_id, command_name, nulls_distinct=False)
proposal          company_id fk, association_id fk null, command_name text, payload jsonb,
                  proposed_by_agent_id fk, reason text check in ('suggest','over_cap'),
                  status text check in ('pending','approved','rejected') default 'pending',
                  decided_by_staff_id fk null, decided_at timestamptz null
command_result    company_id fk, idempotency_key text, command_name text, payload_sha256 text,
                  actor_type text, actor_id uuid null,
                  outcome text null, result jsonb null, audit_id uuid null,
                  unique (company_id, idempotency_key)
audit_entry       occurred_at timestamptz db_default=Now() (no created_at), company_id fk,
                  association_id uuid null, actor_type text check in ('staff','agent','system'),
                  actor_id uuid null, command_name text, payload jsonb,
                  outcome text check in ('executed','proposed','held_over_cap','blocked_off',
                                         'denied_permission','rejected_invalid','failed'),
                  proposal_id uuid null, idempotency_key text null, request_id uuid,
                  error_code text null, error_detail text null
```

The audit migration also runs `REVOKE UPDATE, DELETE, TRUNCATE ON audit_entry FROM homeagent_app` and creates trigger `audit_entry_immutable` (`BEFORE UPDATE OR DELETE`, row level) and `audit_entry_no_truncate` (`BEFORE TRUNCATE`, statement level). Both raise an exception, so the owner role is stopped as well.

### Actor, context and registry

`actions/actor.py`: a frozen dataclass `Actor(type, id, company_id)` with three constructors, `Actor.for_staff(user)`, `Actor.for_agent(agent)` and `Actor.system(company_id)`. It carries no role and no active flag; the permission step reloads the staff or agent row by `actor.id`. `Actor.system(` may appear only in `world/loader.py` (child 3) and in tests. The API builds `Actor.for_staff(request.auth)` and nothing else.

`CommandContext(actor, company_id, request_id)` is what a handler receives as `ctx`.

`actions/registry.py` holds one class per command, in `actions/commands/<name>.py`:

| Attribute | Meaning |
|---|---|
| `name` | the command name |
| `Payload` | a Pydantic model whose class name is unique across the project, for example `CreateUnitPayload` (fact 10) |
| `Result` | a Pydantic model, named the same way |
| `permission_roles` | the staff roles allowed to call it |
| `moves_money`, `amount_cents(payload)` | whether the spend cap applies, and the amount |
| `references(payload)` | a list of `(Model, id)` that must exist in the actor's company |
| `association_of(payload)` | the association the call concerns, or null; called only after references are checked |
| `handle(payload, ctx)` | does the work and returns a `Result` |

### The entry point

`actions.execute(name, payload, idempotency_key, actor) -> CommandOutcome` is the only way to change a fenced table. The exceptions are the bootstrap commands and Django's own update of `last_login` at sign-in.

The function is `execute` in `server/actions/execute.py`, imported with `from actions.execute import execute`. `actions.execute(...)` in these specs is shorthand for it, not a spelling that runs (decision log 0007, item 1).

- It must be called inside a transaction.
- `payload` is a dict or an instance of the command's `Payload`. A dict is validated in step 2; an instance is taken as valid.
- `idempotency_key` is a required string of 1 to 200 characters. Anything else raises `ValueError` before step 1; over HTTP the body model has already rejected it.
- A name that is not registered raises `UnknownCommand` and writes nothing.
- `CommandOutcome` carries `outcome, result, audit_id, error_code, detail, replayed`. `result` is always the JSON-ready dict, on a fresh call and on a replay alike.
- On entry it mints one `request_id` with `uuid4()`.

Steps, in order. A step that produces an outcome skips to step 10.

1. `set_company(actor.company_id)`.
2. Validate the payload against `Payload`. Failure: `rejected_invalid / validation_error`.
3. Replay check. Select the `command_result` row for this company and key. If it exists and its `command_name`, `payload_sha256`, `actor_type` and `actor_id` all equal this call's, return its stored `{outcome, result, audit_id}` with `replayed = true`. Nothing else happens: no audit entry, no other step. This holds even if the actor's permissions or the referenced rows have changed since. If it exists and any of the four differs: `rejected_invalid / key_reuse_mismatch`. `payload_sha256` is the SHA-256 of `Payload.model_dump(mode="json")` written as JSON with sorted keys and compact separators.
4. For each `(Model, id)` in `references(payload)`, check the row exists through the ORM. Any miss: `rejected_invalid / not_found`.
5. Permission. Staff: row missing, inactive, or role not in `permission_roles`. Agent: row missing, inactive, or the command is a control command. Either way `denied_permission / forbidden`. System actors pass.
6. Claim the key: `INSERT INTO command_result (company_id, idempotency_key, command_name, payload_sha256, actor_type, actor_id) ... ON CONFLICT DO NOTHING`. If nothing was inserted, another transaction claimed it first (fact 14): apply the rule of step 3 to the row now visible.
7. Autonomy, agents only. Look up `autonomy_setting` for (association, command), then (null association, command), then default `suggest`. `off` gives `blocked_off`. `suggest` inserts a `proposal` with reason `suggest` and gives `proposed` with result `{"proposal_id": ...}`.
8. Spend cap, agents only, and only when `moves_money`. Look up `spend_cap` in the same order. No row means a cap of 0. If `amount_cents > cap`, insert a `proposal` with reason `over_cap` and give `held_over_cap` with result `{"proposal_id": ...}`. An amount equal to the cap passes.
9. Run `handle` inside a nested `transaction.atomic()`. Success gives `executed`. Otherwise the nested block is rolled back and:
   - `CommandError(code)` gives `rejected_invalid / <code>`.
   - `CommandDenied` gives `denied_permission / forbidden`.
   - A unique-constraint violation gives `rejected_invalid / duplicate`.
   - Any other exception gives `failed / internal_error`.
10. Write one `audit_entry` in the outer transaction (fact 12).
11. If this call inserted the row in step 6: for `executed`, `proposed` and `held_over_cap`, update its `command_result` row with the outcome, result and audit id; for any other outcome, delete the row so the key can be retried.

An exception raised by `execute()` itself, outside `handle`, propagates. The request rolls back and nothing is recorded.

Control commands, which an agent can never call: `set_autonomy_level`, `set_spend_cap`, `create_agent`, `approve_proposal`, `reject_proposal`.

**What the audit entry holds.** `association_id` is `association_of(payload)` when references passed, else null. `payload` is the validated payload as JSON, or for a validation failure the raw payload object. `proposal_id` is set for `proposed` and `held_over_cap` (the new proposal) and for the approval and rejection commands. `error_code` and `error_detail` are null for the three success outcomes.

**Error text.** `detail` in a response and `error_detail` in the audit entry are the same string, with one exception:

| error_code | detail |
|---|---|
| `validation_error` | each Pydantic error as `<loc joined by dots>: <type>`, joined by `; `, with no input values. A payload field's `loc` always starts with `payload`, whether the call came over HTTP or in process. Example: `payload.name: string_too_short` |
| `not_found` | `not found` |
| `internal_error` | `detail` is `internal error`; `error_detail` is the exception's class name only |
| any other code | the code itself |

### The 14 commands

None moves money in M0. "Company" in the last column means `association_of` returns null.

| Command | Payload | Result | Staff roles | Association |
|---|---|---|---|---|
| `create_association` | `name, kind, state, fiscal_year_start_month=1` | `association_id` | admin | Company |
| `create_unit` | `association_id, label, street, city, postal_code` | `unit_id` | admin, manager | payload |
| `create_person` | `full_name, email?, phone?` | `person_id` | admin, manager | Company |
| `set_ownership` | `unit_id, person_ids (1 to 4), start_date` | `ownership_ids` | admin, manager | unit's |
| `set_residency` | `unit_id, person_ids (0 to 8), start_date` | `residency_ids` | admin, manager | unit's |
| `set_board_seat` | `association_id, person_id, title, start_date, end_date?` | `board_seat_id` | admin, manager | payload |
| `create_vendor` | `name, trade, email?, phone?` | `vendor_id` | admin, manager, accountant | Company |
| `update_vendor` | `vendor_id, name?, trade?, email?, phone?, is_active?` | `vendor_id` | admin, manager, accountant | Company |
| `assign_staff` | `association_id, staff_user_id, assigned: bool` | `assigned` | admin | payload |
| `create_agent` | `name` | `agent_id` | admin | Company |
| `set_autonomy_level` | `association_id?, command_name, level` | `level` | admin | payload or Company |
| `set_spend_cap` | `association_id?, command_name, cap_cents` | `cap_cents` | admin | payload or Company |
| `approve_proposal` | `proposal_id` | `proposal_id, status, result` | admin, manager, accountant | proposal's |
| `reject_proposal` | `proposal_id, reason?` | `proposal_id, status` | admin, manager, accountant | proposal's |

`references` lists every id in the payload: the association, unit, persons, vendor, staff user or proposal named.

Payload rules for every command:

- Models forbid unknown fields. Strings are stripped of surrounding whitespace before validation.
- Required text is 1 to 200 characters. `reason` on `reject_proposal` is up to 2,000.
- An optional field may be omitted or null. Both mean absent.
- `email` is checked with `django.core.validators.validate_email` in a field validator, not with Pydantic's `EmailStr`, which would need another package. It is stored lowercase. `state` is two uppercase letters. Dates are `YYYY-MM-DD`. `cap_cents` and `amount_cents` are integers from 0 to 10^12.
- `person_ids` must not repeat an id. `end_date`, when given, must be after `start_date`.
- `update_vendor` needs at least one field besides `vendor_id`. An omitted or null field is left unchanged, so M0 cannot clear an email or phone.

Behavior that is not obvious from the table:

- `set_ownership` and `set_residency` lock the unit row with `SELECT ... FOR UPDATE`. Looking at every row of that table for the unit, open or ended: if `start_date` is on or before the latest `start_date`, or before the latest `end_date`, they raise `start_not_after_current`. Otherwise they end every open row at `start_date` and open one row per person. Rows for one unit therefore never overlap. With an empty `person_ids`, `set_residency` only ends the open rows.
- `set_board_seat`: if that person has an open seat (null `end_date`) in that association, overwrite its title, `start_date` and `end_date`. Otherwise create a seat.
- `assign_staff`: `assigned: true` creates the row if absent; `false` deletes it if present. A call that matches the current state is `executed` and changes nothing.
- `create_association`, `create_vendor`, `create_agent` and a renaming `update_vendor` give `duplicate` on a name already used in the company. `create_unit` gives `duplicate` on a label already used in the association.
- `set_autonomy_level` and `set_spend_cap` create the row for that (association, command) or update it. A validator on the payload model fails when `command_name` is not registered or is a control command, and for `set_spend_cap` also when the command's `moves_money` is false. These are ordinary `validation_error` results. A test that needs an autonomy row for a control command inserts it through the ORM.
- `approve_proposal` and `reject_proposal` raise `CommandDenied` for a system actor, which has no staff user to record.
- `approve_proposal`: lock the proposal row with `SELECT ... FOR UPDATE`. Not `pending` raises `proposal_not_pending`. Approver's role not in the stored command's `permission_roles` raises `CommandDenied`. Otherwise validate the stored payload, check its references, and run the stored command's `handle` in the same nested block. If that fails, the approval ends with the stored command's outcome, code and detail, and the proposal stays `pending`. On success the proposal becomes `approved` with `decided_by_staff_id` and `decided_at` set, and the result carries the stored command's result.
- A successful approval writes two audit entries with the same `request_id`. First, one for the stored command, with the approving staff user as actor, `proposal_id` set, the stored payload, and a null idempotency key. Then one for `approve_proposal`. A failed approval writes only the second.
- `reject_proposal` stores its `reason` nowhere but the audit entry's payload. It needs only its own roles and does not check the stored command's. It takes the same row lock. Not `pending` raises `proposal_not_pending`, so when an approval and a rejection race, the second to get the lock fails. Success sets `rejected`, `decided_by_staff_id` and `decided_at`.
- A test-only command `test_spend {association_id, amount_cents}` with `moves_money = True` and roles admin only is registered when `settings.TESTING` is true. It inserts nothing. It exists to exercise step 8 and is the only valid target for `set_spend_cap` in M0.

### Bootstrap audit entries

`accounts/bootstrap.py` now writes one `audit_entry` per call, in the same transaction: `actor_type='system'`, `actor_id` null, outcome `executed`, a fresh `request_id`, `command_name` of `bootstrap_company` with payload `{name, admin_email}` or `create_staff` with payload `{email, role}`. No password appears.

### API additions (JSON, under `/api`, all with `StaffSessionAuth`)

**Commands.** One operation per registered command, added in a loop (fact 10):

```python
Body = create_model(f"Command_{name}_Body",
                    idempotency_key=(str, Field(min_length=1, max_length=200)),
                    payload=(cmd.Payload, ...))
def view(request, body: Body): ...          # calls actions.execute(name, body.payload, body.idempotency_key, Actor.for_staff(request.auth))
view.__name__ = f"command_{name}"
api.add_api_operation(f"/commands/{name}", ["POST"], view, auth=StaffSessionAuth(), operation_id=f"command_{name}")
```

If this Ninja version has no `api.add_api_operation`, call `api.default_router.add_api_operation` with the same arguments.

Each operation declares its responses, so they are typed on the screens: 200 as `{outcome, result: <the command's Result>, audit_id}`, and 403, 404, 409, 422 and 500 as one shared model `{outcome, error_code, detail, audit_id}`:

| Outcome | error_code | HTTP |
|---|---|---|
| `executed` (including a replay) | none | 200 |
| `rejected_invalid` | `validation_error` | 422 |
| `rejected_invalid` | `not_found` (a referenced row is missing or belongs to another company; the two are not distinguished) | 404 |
| `rejected_invalid` | `duplicate`, `key_reuse_mismatch`, `proposal_not_pending`, `start_not_after_current` | 409 |
| `denied_permission` | `forbidden` | 403 |
| `failed` | `internal_error` | 500 |

**Request validation.** A handler registered for `ninja.errors.ValidationError` (fact 11) does this:

- If `request.resolver_match.url_name` starts with `command_`: parse `request.body`; take `payload` if it is an object, else `{}`; take `idempotency_key` if it is a string of 1 to 200 characters, else null. Call `actions.record_rejected(name, payload, key, actor, errors)` with `Actor.for_staff(request.auth)` and the exception's `errors` list. It sets the company and writes one audit entry with `rejected_invalid / validation_error` and a null association. Its `detail` is built from `errors` by the rule in the error-text table, after dropping every leading `body` segment from each `loc`, so a missing key reads `idempotency_key: missing` and a bad field reads `payload.name: string_too_short`. Return 422 with the error body above.
- For any other endpoint: return 422 with Ninja's default body and write nothing.

**No audit entry is written for** a request with no valid session (401), a failed CSRF check (403), a path that is not a registered command (404), or a body that is too large or not JSON (400).

**Lists.**

| Method and path | Success |
|---|---|
| `GET /proposals?status=&cursor=&limit=` | 200 `{items: [{id, command_name, association_id, payload, reason, proposed_by: {agent_id, name}, status, created_at}], next_cursor}`, newest first by `created_at` then `id` |
| `GET /audit?association_id=&command_name=&outcome=&cursor=&limit=` | 200 `{items: [{id, occurred_at, association_id, association_name, actor_type, actor_id, actor_label, command_name, payload, outcome, proposal_id, error_code, error_detail}], next_cursor}`, newest first by `occurred_at` then `id` |

An omitted filter means no filter. A `status` or `outcome` outside its listed values, or an `association_id` that is not a UUID, is 422. An unknown `command_name` simply matches nothing. Both lists sort descending on both keys. Paging follows child 1's rules: `limit` 1 to 200, default 50; fetch `limit + 1`; the cursor is the unpadded base64url JSON array of the last row's two sort values. Timestamps in JSON, and inside cursors, are ISO 8601 in UTC with all six microsecond digits, so no row is skipped. `actor_label` is the staff email, the agent name, or `system`. `association_name` is the association's name, or null. All four staff roles may call both.

Examples:

```
POST /api/commands/create_vendor
     {"idempotency_key": "9f1c...", "payload": {"name": "Green Lawn Co", "trade": "landscaping"}}
200  {"outcome": "executed", "result": {"vendor_id": "0196..."}, "audit_id": "0196..."}

POST /api/commands/create_vendor
     {"idempotency_key": "7a2e...", "payload": {"name": "", "trade": "landscaping"}}
422  {"outcome": "rejected_invalid", "error_code": "validation_error",
      "detail": "payload.name: string_too_short", "audit_id": "0196..."}

GET /api/audit?outcome=executed&limit=1
200  {"items": [{"id": "0196...", "occurred_at": "2026-12-01T17:03:11.482913Z", "association_id": null, "association_name": null,
                 "actor_type": "staff", "actor_id": "0196...", "actor_label": "admin@example.com",
                 "command_name": "create_vendor", "payload": {"name": "Green Lawn Co", "trade": "landscaping", "email": null, "phone": null},
                 "outcome": "executed", "proposal_id": null, "error_code": null, "error_detail": null}],
      "next_cursor": "<base64url of [\"2026-12-01T17:03:11.482913Z\",\"0196...\"]>"}
```

### Screen

`/audit`, linked from the associations page: a table of time, actor label, command, outcome, and association name (or "Company" when null). Two filters, each a select with an "All" option: outcome lists the seven outcomes; command lists the 14 command names plus `bootstrap_company` and `create_staff`, as a constant in the page. 50 rows per page, newest first, "Load more". Loading, empty ("No activity yet") and error states.

### Tests

- From this child on, fixtures create data through commands. `two_companies` is rewritten to use them, with each company's admin as actor. It also gives each company one agent, one company-level autonomy setting, one spend cap on `test_spend`, and one pending proposal, so all six new tables hold rows for both companies.
- Agents are exercised in process with `Actor.for_agent`. There is no HTTP path for them. Tests change `agent.is_active` through the ORM.
- `test_cross_company_raw_sql` from child 1 is extended to the six new tables.
- `test_concurrent_same_key` and `test_real_commit_command` commit. Each uses `django_db_blocker.unblock()`, no `django_db` mark, and its own company with `commit-<random hex>@example.com` emails, and leaves its rows behind.
- `test_concurrent_same_key` forces the overlap. Both threads call `execute()` in process, each in its own transaction, with the same key. Thread A's `handle` is patched to wait on an event. Thread B starts next and must still be running after 1 second. Then A is released and commits, and B returns. A second case has A's handler raise once released.
- The audit immutability check is three tests (fact 13). `test_audit_immutable_app_role` creates an entry through `execute()` and attempts `UPDATE`, `DELETE` and `TRUNCATE` on `default`. `test_audit_immutable_owner_update_delete` inserts a row through the `owner` alias and attempts `UPDATE` and `DELETE` there. `test_audit_immutable_owner_truncate` attempts `TRUNCATE` through `owner` with no insert in that test. The owner tests never touch `audit_entry` through `default`.
- Each Hypothesis example runs inside `with transaction.atomic(): ...; transaction.set_rollback(True)` (fact 16). These tests use the `django_db` mark, not the `db` fixture.

## Acceptance Criteria

Commands

- **C2-1.** For each of the 14 commands: a valid call by a permitted staff role gives `executed`, the expected rows, and one audit entry (two for `approve_proposal`). The valid `set_spend_cap` call targets `test_spend`.
- **C2-2.** For each of the 14 commands: an invalid payload sent over HTTP returns 422 with `rejected_invalid / validation_error`, changes no row, and writes one audit entry.
- **C2-3.** For each of the 14 commands and each of the 4 roles, called with valid references, the outcome matches the roles column of the command table. For `approve_proposal` the proposal stores `create_vendor`, which all three approving roles may run.
- **C2-4.** With `two_companies`, a staff user of A calling each command that takes an id, with ids from B, gets `not_found` and no row of B changes.
- **C2-5.** `set_ownership` on a unit with an open owner ends that row at the new date and opens the new ones. A second call with the same or an earlier `start_date` gives `start_not_after_current`. `set_residency` with an empty list ends the open rows and opens none.
- **C2-6.** `set_board_seat` twice for the same person and association leaves one open seat carrying the second call's title and dates. `assign_staff` with `assigned: true` twice leaves one row and returns `executed` both times.
- **C2-7.** A second `create_vendor`, `create_association`, `create_agent` or `create_unit` with a name or label already in use gives `duplicate` with HTTP 409.

Agents

- **C2-8.** For an agent calling `create_unit`: level `off` gives `blocked_off` and no unit; `suggest` gives `proposed`, one pending proposal and no unit; `auto` gives `executed` and one unit. With no setting row the result is `proposed`. A setting for that association overrides the company-level one. For `create_vendor`, which has no association, the company-level setting applies. An inactive agent gets `denied_permission`.
- **C2-9.** For an agent at `auto` calling `test_spend`: with no cap row any amount above 0 gives `held_over_cap`; with cap 10,000, amount 10,000 gives `executed` and amount 10,001 gives `held_over_cap` with a proposal whose reason is `over_cap`.
- **C2-10.** An agent calling any of the five control commands, with valid references, gets `denied_permission` at every autonomy level, including `auto`.
- **C2-11.** `Actor.system(` appears in no file under `server/` outside `world/loader.py` and `tests/` folders.

Proposals

- **C2-12.** `approve_proposal` on a pending proposal runs the stored command once, sets status `approved`, and writes two audit entries that share one `request_id`. A second approve with a new key gives `proposal_not_pending` and creates nothing. `reject_proposal` sets status `rejected` and creates nothing. An accountant approving a `create_unit` proposal gets `denied_permission` and the proposal stays `pending`. Approving a proposal whose stored command now fails (its unit label was taken meanwhile) gives `duplicate`, and the proposal stays `pending`.

Idempotency

- **C2-13.** The same command sent twice by the same actor with the same key and payload creates one row, returns the same `{outcome, result, audit_id}` both times, and writes one audit entry, even when the actor's role was changed between the two calls. The same key with a different payload, a different command, or a different actor gives `key_reuse_mismatch`, and the original call still replays afterwards.
- **C2-14.** A call that ended `rejected_invalid` or `failed` can be sent again with the same key and then succeed. An agent call that ended `proposed` returns the same `proposal_id` when sent again and creates no second proposal.
- **C2-15.** `test_concurrent_same_key`, first case: thread B is still blocked 1 second after starting, while A holds the key; once A commits, B returns `replayed = true` with A's `audit_id`, and one row exists. Second case: A's handler raises, A ends `failed`, B then ends `executed`, and one row exists.

Audit log

- **C2-15b.** As `homeagent_app` with company A set, a `SELECT` on each of the six new tables returns none of B's rows, and with the setting empty returns none at all.
- **C2-16.** `UPDATE` and `DELETE` of an audit entry, and `TRUNCATE` of the table, fail for both `homeagent_app` and `homeagent_owner`.
- **C2-17.** A command whose handler raises an unexpected exception leaves no partial rows and exactly one audit entry with outcome `failed`, `error_detail` equal to the exception's class name, and a response `detail` of `internal error`.
- **C2-18.** The audit entry count does not change for: a request with no session, a POST without `X-CSRFToken`, `POST /api/commands/no_such_command`, a body that is not JSON, a body over 64 kB, and `GET /api/audit?limit=0`.
- **C2-19.** The audit entries written by `bootstrap_company` and `create_staff` have outcome `executed`, actor type `system`, and no key or value containing the password.
- **C2-20.** `GET /audit` returns only the caller's company's entries, newest first; each of the three filters narrows the result; paging over 120 entries with `limit=50` returns each once. `GET /proposals?status=pending` returns only pending proposals of the caller's company.
- **C2-21.** `test_real_commit_command`: with real commits, a signed-in admin's `create_vendor` over HTTP returns 200. A later `GET /audit` by that admin lists the entry, and a database query with that company set finds the vendor. A signed-in user of a second company gets no such entry from `GET /audit`, and a query with the second company set finds no such vendor.

Screens and types

- **C2-22.** Vitest: the audit page renders loading, empty, error and loaded states; changing a filter refetches with that query parameter; "Load more" appends.
- **C2-23.** `web/src/api/commands.typecheck.ts` calls each of the 14 command operations with a valid body, and has one `// @ts-expect-error` line with a wrong payload for each. `tsc --noEmit` passes. `make check` still exits non-zero when the generated files are stale.

Tests and regressions

- **C2-24.** Each test named in the Testing Plan's Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **C2-25.** No degradation of existing functionality: after this child merges, `make check` exits 0 on `main`, including every child 1 test.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Unit | Payload models and their rules, autonomy and cap lookup order, error text, payload hash | +30 |
| Integration | C2-1 through C2-14, C2-15b, and C2-16 through C2-20 | +56 |
| Committing | `test_concurrent_same_key`, `test_real_commit_command` | +2 |
| Property (Hypothesis) | The three properties below | +3 |
| Screen unit (Vitest) | C2-22 | +4 |
| Type check | C2-23 | +1 |

Property tests:

1. For any sequence of up to 30 command calls by random actors, the number of audit entries added equals the number of calls that were not replays, plus the number of successful approvals.
2. For any sequence of up to 30 calls by agent actors, no row in `autonomy_setting`, `spend_cap` or `agent` changes and no `proposal.status` changes.
3. Sending again any call that ended `executed`, `proposed` or `held_over_cap`, with the same key, leaves every table's row count unchanged.

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_cross_company_commands` | no command changes another company's rows | a command with B's ids returns anything but `not_found`, or a row of B changes | covers the registered commands that take an id |
| `test_role_matrix` | staff permissions match the command table | any role and command pair differs from the table | does not cover agents |
| `test_agent_autonomy_levels` | off, suggest and auto behave as specified | a blocked or proposed call changes data, or auto does not execute | in-process agent actor; no HTTP agent path exists |
| `test_spend_cap_boundary` | caps hold at the boundary and fail closed | an amount above the cap executes, or an amount equal to it is held | uses the test-only `test_spend` command |
| `test_agent_cannot_call_control_commands` | an agent cannot change its own limits or approve proposals | any control command returns anything but `denied_permission` | none beyond protects |
| `test_approve_proposal_flow` | approval runs the stored command once and is role-checked | a second approval creates a row, a role outside the stored command's roles can approve, or a failed approval leaves the proposal non-pending | sequential approvals only |
| `test_idempotent_replay` | a repeated call takes effect once and a failed call can be retried | row or audit count rises on a replay, or a retry after failure is refused | sequential calls only |
| `test_concurrent_same_key` | two overlapping calls with one key take effect once, and a failed first call frees the key | B finishes before A commits, two rows are created, or B does not get A's stored result | two threads, with the overlap forced by a patched handler; not a load test |
| `test_audit_immutable_app_role` | the server cannot alter the audit log | update, delete or truncate succeeds as `homeagent_app` | none beyond protects |
| `test_audit_immutable_owner_update_delete`, `test_audit_immutable_owner_truncate` | the triggers stop the owner role too | update, delete or truncate succeeds as `homeagent_owner` | does not cover the owner or a superuser dropping the triggers |
| `test_failed_command_audited` | failures are recorded and leave no partial data | rows remain after a raised exception, or no `failed` entry exists | uses a handler patched to raise |
| `test_unaudited_paths` | requests that never reach a command write nothing | the audit count changes for any case in C2-18 | six cases only |
| `test_real_commit_command` | the fence and the audit entry hold with real commits | the second company sees the vendor or the entry, or the first does not | one command only; the vendor is checked by query because M0 has no endpoint that lists vendors |
| `test_bootstrap_audit_has_no_password` | passwords never reach the audit log | the password string appears anywhere in the entry | checks the two bootstrap commands |

## Rollback Plan

Revert the merge commit of `m0-2-actions-audit`. Then `make reset` and `make up`, because the reverted migrations leave tables behind.

## Effort Estimate

| Part | Human team | Coding agents |
|---|---|---|
| Actor, registry, `execute()`, idempotency, audit table and triggers | 2 days | 2.5 hours |
| 14 commands with tests, role matrix, cross-company test | 1.5 days | 2 hours |
| Autonomy, caps, proposals, property tests, lists, audit page | 1 day | 1 hour |

## Files Reference

| File | Change |
|---|---|
| `server/homeagent/settings.py` | Add `actions`, `audit` to `INSTALLED_APPS` |
| `server/actions/actor.py`, `registry.py`, `execute.py`, `models.py`, `api.py`, `commands/<name>.py` (14 files), `commands/test_spend.py`, `migrations/0001_initial.py`, `tests/` | New |
| `server/audit/models.py`, `api.py`, `migrations/0001_initial.py`, `tests/` | New |
| `server/accounts/bootstrap.py` | Write an audit entry per call |
| `server/conftest.py` | `two_companies` built through commands |
| `web/src/pages/AuditLog.tsx`, `web/src/pages/AuditLog.test.tsx`, `web/src/api/commands.typecheck.ts` | New |
| `web/src/App.tsx`, `web/src/pages/Associations.tsx` | Add the `/audit` route and a link to it |
| `web/openapi.json`, `web/src/api/schema.d.ts` | Regenerated |

## Out of Scope

See the parent. In addition, this child builds no synthetic data and no browser test.

## Related

- `docs/specs/m0-foundations.md`, `docs/specs/m0-1-skeleton-signin-tenancy.md`
- `CLAUDE.md`, design rules 1 and 2

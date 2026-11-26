# M0 child 3: synthetic world, version 1

Amended by `docs/specs/m1-1-world-money.md`: association money fields, invoice amounts and three event fields.

Amended by `docs/specs/m1-5-world-bank.md`: two association fields and five event types for vendor payments and the bank.

Parent: `docs/specs/m0-foundations.md`. Read it first for the decisions, the verified facts (cited here as "fact n"), the shared conventions and the rules for the implementing agent.

## Context

There is no real customer data and there will be none for months. Every later test, eval and demo runs against one generated management company. This child builds the generator that writes that company and 24 months of its events from a seed, the loader that creates the company through the action layer, and the full-scale check that proves both.

## Current State

Children 1 and 2 are merged. This child relies on these parts and does not change their behavior:

- `actions.execute(name, payload, idempotency_key, actor) -> CommandOutcome`, whose `replayed` flag is true when a stored result was returned, and the commands `create_association`, `create_unit`, `create_person`, `set_ownership`, `set_residency`, `set_board_seat`, `create_vendor`, `assign_staff`.
- `Actor.system(company_id)`, which this child's loader is allowed to call.
- `accounts/bootstrap.py`: `create_company(name, admin_email, password, company_id=None)` and `create_staff(company_id, email, role, password)`, each of which writes one `executed` audit entry.
- `tenancy.context.set_company`, the Makefile, the Compose services, and the three screens (`/signin`, `/associations`, `/audit`) with their "Sign out" button.

## Proposed Change

Add `world` to `INSTALLED_APPS`. It has no models. Add `var/` to `.gitignore`. The only packages this child may add are `faker` on the server and `@playwright/test` 1.65.1 for the screens.

### Generator

`manage.py generate_world --seed <int> --scale full|small --out <dir>` writes `world.json` and `events.jsonl` into `<dir>`, and deletes `id-map.json` and `load-report.json` there if present.

Rules that make the output byte-identical for a given seed, scale, `uv.lock` and Python 3.13 (fact 17):

- One `random.Random(seed)` and one `Faker("en_US")` with `seed_instance(seed)`.
- Integer arithmetic only. The only random calls are `randrange`, `choice`, `shuffle` and `sample`, always on lists. No float distributions.
- Never iterate a set. Dates are integer day offsets from 2025-01-01, written as `YYYY-MM-DD`. No Faker date or time provider, and no clock.
- Faker providers used: `name`, `last_name`, `company`, `street_address`, `city`, `postcode_in_state(<state>)`.
- `world/generator.py` imports nothing from `django.db`, makes no network call and no model call.
- JSON is written with `sort_keys=True, separators=(",", ":"), ensure_ascii=True`, with one trailing newline per file or line.

Generation order, which fixes how random numbers are consumed: staff; associations in key order (states, kinds, frequencies, sizes, names, city and postal code, amounts); then for each association in key order its units, then per unit its owners and residents, then its board; then vendors; then staff assignments; then events, one type at a time in the order of the events table, each walking associations in key order, then periods or months ascending, then units in key order.

Entities carry stable keys, not database ids. Every parameter below lives in `server/world/params.py`.

| Entity | Key | Full scale | Small scale |
|---|---|---|---|
| Company | `company` | 1, named `Synthetic Management Co. (seed <n>, <scale>)` | same |
| Staff | `staff-admin`, `staff-manager-1`, `staff-accountant-1`, `staff-readonly` | `admin@example.com`, `manager1` to `manager6`, `accountant1`, `accountant2`, `readonly`, all `@example.com` | `admin`, `manager1` |
| Associations | `assoc-001` | 50. States by shuffle: 20 FL, 15 TX, 15 CA. Kinds by a second shuffle: 25 hoa, 15 condo, 10 townhome | 3, one per state and one per kind |
| Units | `unit-001-0001` | Size per association is `20 + (380 * r**4) // 10**24` with `r = rng.randrange(1_000_000)`. All 50 sizes are redrawn together until the total is 4,800 to 5,200 | size is `50 + rng.randrange(101)` |
| Persons | `person-000001` | Created as owners and residents need them | same |
| Owners | none | `rng.randrange(100) < 80`: one owner, else two. If `rng.randrange(100) < 3` and the association already has an owner, the first owner is one of them by `choice`, not a new person | same |
| Residents | none | `rng.randrange(100) < 85`: the residents are the owners. Else 1 to 3 new persons | same |
| Board seats | none | `k = rng.randrange(3, 8)` distinct owner persons of the association, taken by `sample` from the list of its owners with repeats removed in first-seen order: president, treasurer, secretary, then vice_president if `k >= 4`, then directors | same |
| Vendors | `vendor-001` | `rng.randrange(100, 141)`. The first 60 are 5 per trade in trade-list order; the rest take a trade by `choice`. Names from `company()`, with " 2", " 3" appended on a repeat | 24, 2 per trade |
| Staff assignments | none | association `i` (from 0) to `staff-manager-<(i mod 6) + 1>` | all to `staff-manager-1` |

Other entity rules:

- Association name: `last_name()` plus "Homeowners Association" (hoa), "Condominiums" (condo) or "Townhomes" (townhome). A repeated name gets " 2", " 3" and so on. `fiscal_year_start_month` is 1. City and postal code are drawn once per association and shared by its units.
- Unit label: a four-digit sequence within the association, starting at `0001`. Each unit gets its own `street_address()`.
- Person and vendor emails are `<key>@example.com`. Phone numbers are `555-01` followed by two digits from `randrange(100)`.
- Every ownership, residency and board seat starts on 2025-01-01 with no end date.
- Draw order per unit: the one-or-two-owners draw; the reuse draw; the `choice` of an existing owner if reuse applies; the owner-occupied draw; the tenant count if rented. New persons are created, and `name()` called, in the order they are needed.

`world.json` is one object with these keys, each array in creation order:

```
seed, scale,
company:           {key, name}
staff:             [{key, email, role}]
associations:      [{key, name, kind, state, city, postal_code, fiscal_year_start_month,
                     assessment_frequency, assessment_cents_2025, assessment_cents_2026}]
units:             [{key, association, label, street}]
persons:           [{key, full_name, email, phone}]
ownerships:        [{unit, persons: [key], start_date}]
residencies:       [{unit, persons: [key], start_date}]
board_seats:       [{association, person, title, start_date}]
vendors:           [{key, name, trade, email, phone}]
staff_assignments: [{association, staff}]
```

`assessment_cents_2025` and `assessment_cents_2026` are monthly amounts, whatever the frequency. Example of two entries:

```json
{"assessment_cents_2025":32500,"assessment_cents_2026":33800,"assessment_frequency":"monthly","city":"Port Hale","fiscal_year_start_month":1,"key":"assoc-001","kind":"hoa","name":"Whitaker Homeowners Association","postal_code":"33101","state":"FL"}
{"association":"assoc-001","key":"unit-001-0001","label":"0001","street":"418 Larch Bend"}
```

### Events

`events.jsonl` covers 2025-01-01 through 2026-12-31. Each line has `type`, `date`, `seq` (a counter per type, from 1) and the fields below. Lines are sorted by `date`, then `type`, then association key, then `seq`. `date`, `type` and the association key are compared as plain strings, ascending, so `arc_request_submitted` comes before `assessment_due` on the same day; `seq` is compared as a number.

| Type | Fields | Rule |
|---|---|---|
| `assessment_due` | association, unit, due_date, period, amount_cents | Frequency by shuffle: 35 monthly, 10 quarterly, 5 annual (small scale: one each). Due on the first day of the period; `date` equals `due_date`. Periods are labelled `2025-01`, `2025-Q1`, `2025`. The monthly 2025 amount is `100 * rng.randrange(150, 651)` cents per association; 2026 is `(amount * (100 + rng.randrange(0, 9)) + 50) // 100`. A quarterly event carries 3 times the monthly amount, an annual one 12 times. One event per unit per period. |
| `payment_received` | association, unit, date, amount_cents, method, applies_to_period | Per assessment, `p = rng.randrange(100)`. Under 88: paid `rng.randrange(0, 11)` days before the due date, but not before 2025-01-01. 88 to 94: `rng.randrange(1, 31)` days late. 95 to 97: `rng.randrange(31, 121)` days late. 98 or 99: no payment. A payment dated after 2026-12-31 is dropped. The amount equals the assessment's. Method by `randrange(100)`: under 55 `ach`, under 85 `check`, else `card`. |
| `vendor_invoice_received` | association, vendor, date, invoice_number, trade, amount_cents, description | Per association per month: `min(60, max(10, 8 + (units + 4) // 8))` invoices. Trade: if `rng.randrange(40) == 0`, one of roofing, painting, paving by `choice`; otherwise one of the other nine. Amount in cents by `rng.randrange(lo, hi + 1)`, so both bounds are included: landscaping, pool, janitorial, pest_control 30,000 to 600,000; plumbing, electrical, hvac, general_handyman, tree_service 15,000 to 450,000; roofing, painting, paving 200,000 to 9,000,000. Vendor by `choice` among that trade's vendors. |
| `service_request` | association, unit (null when `rng.randrange(5) == 0`), date, channel, category, text | Exactly 6 per association per month. Channel by `randrange(100)`: under 50 `email`, under 80 `portal`, else `phone`. Category: under 40 `maintenance`, under 65 `billing`, under 80 `rules`, under 90 `amenity`, else `other`. |
| `violation_observed` | association, unit, date, category (landscaping, trash, parking, exterior, pets, noise), note | Exactly 13 per association over the 24 months |
| `arc_request_submitted` | association, unit, date, project_type (paint, fence, roof, solar, landscaping, addition), description | Exactly 10 per association over the 24 months |

Each event makes its random draws in the order given here, and every draw is independent of the others:

- Invoice: day (`rng.randrange(<days in that month>)`), the 1-in-40 draw, trade, amount, vendor, description.
- Service request: day (same rule), the null-unit draw, unit by `choice` among the association's units when not null, channel, category, text.
- Violation: day offset (`rng.randrange(730)` from 2025-01-01), unit by `choice` among the association's units, category by `choice` among the six in the order listed, note.
- Architectural request: day offset (same rule), unit by `choice`, project type by `choice` among the six in the order listed, description.
- Payment: `p`, then the day count for its branch, then the method draw. No draws follow a "no payment" result.
- `invoice_number` is `INV-<vendor key>-<five-digit counter per vendor>`.
- `world/templates/` holds plain text files, one text per line, read in file order: `service_request_<category>.txt` with at least 8 lines each, `invoice_<trade>.txt`, `violation_<category>.txt` and `arc_<project_type>.txt` with at least 3 lines each. A text is picked with `choice` from the file matching the event's category, trade or project type.
- `service_request` events with `channel` of `email` are the homeowner emails.

Example lines:

```json
{"amount_cents":32500,"association":"assoc-001","date":"2025-01-01","due_date":"2025-01-01","period":"2025-01","seq":1,"type":"assessment_due","unit":"unit-001-0001"}
{"amount_cents":32500,"applies_to_period":"2025-01","association":"assoc-001","date":"2025-01-01","method":"ach","seq":1,"type":"payment_received","unit":"unit-001-0001"}
{"association":"assoc-001","category":"billing","channel":"email","date":"2025-01-14","seq":3,"text":"I was charged a late fee but my payment went out on time. Can you check?","type":"service_request","unit":"unit-001-0042"}
```

M0 does not load events. M1 replays them through ledger commands.

### Loader

One new owner-owned function, created in `accounts/migrations/0002_staff_emails_taken.py` with the same `SECURITY DEFINER`, `search_path`, revoke and grant lines as `staff_lookup`:

```sql
CREATE FUNCTION staff_emails_taken(p_emails text[]) RETURNS bigint ... AS
$$ SELECT count(*) FROM staff_user WHERE email = ANY (p_emails) $$;
```

`manage.py load_world --dir <dir> [--batch-size <n>]` reads `HA_STAFF_PASSWORD` and does this. The batch size defaults to 500.

1. If `<dir>/id-map.json` does not exist and `staff_emails_taken(<this world's staff emails>)` is above zero, print the reason and exit 2 with nothing changed.
2. If `id-map.json` does not exist, mint a company id with `SELECT uuidv7()` and write `id-map.json` as `{"company": "<id>"}` before any insert.
3. In one transaction, with `set_company(<id>)`: create the company and its admin with `create_company(..., company_id=<id>)` if the company row is absent; then `create_staff` for each other staff email not yet present; then read every staff user's id by email through the fence. A `BootstrapError` here prints its reason and exits 1.
4. Replay entity creation through `actions.execute()` with `Actor.system(<id>)`, one batch of commands per transaction, calling `set_company` at the start of each, in this order: associations, units, persons, ownerships, residencies, board seats, vendors, staff assignments.
5. Rewrite `id-map.json` in full, then append one object to the array in `load-report.json`: `{run, commands_issued, commands_executed, commands_replayed, elapsed_seconds}`.

Every step is safe to repeat, so a crash at any point is recovered by running the loader again. Both JSON files are written to a `.tmp` sibling and moved into place with `os.replace`, so a crash leaves either the old file or the new one, never a partial one. If either file exists but does not parse, the loader prints its path and exits 1 without changing anything.

| Command | Idempotency key `world:<seed>:<scale>:<command>:<entity key>` uses this entity key | Recorded in `id-map.json` under |
|---|---|---|
| `create_association` | `assoc-001` | `associations[key]`: id |
| `create_unit` | `unit-001-0001` | `units[key]`: id |
| `create_person` | `person-000001` | `persons[key]`: id |
| `set_ownership` | `own:<unit key>` | `ownerships["own:<unit key>"]`: array of ids |
| `set_residency` | `res:<unit key>` | `residencies["res:<unit key>"]`: array of ids |
| `set_board_seat` | `seat:<association key>:<person key>` | `board_seats[...]`: id |
| `create_vendor` | `vendor-001` | `vendors[key]`: id |
| `assign_staff` | `assign:<association key>:<staff key>` | not recorded |

`id-map.json` also holds `company` and `staff[key]`. Ids come from command results; a replay returns the stored result, so a rerun rebuilds the same map.

- `commands_issued` counts `execute()` calls in this run. `commands_executed` and `commands_replayed` split them by the `replayed` flag. `elapsed_seconds` is the wall time of step 4.
- If a command returns any outcome other than `executed`, the loader raises, which rolls back the current batch, prints the entity key, the command and the outcome, and exits 1.
- A missing `HA_STAFF_PASSWORD` prints the reason and exits 1 before anything is written. `run` is 1 for the first entry in `load-report.json` and rises by one each time.
- Full scale issues about 23,000 commands. The prototype measured 2.2 to 2.6 ms per command on a shorter command path (fact 19), so the 300-second limit leaves room for the full one.

`manage.py verify_world --dir <dir> [--max-seconds N] [--expect-replay]` exits 1 if `id-map.json` is missing. Otherwise it sets the company from that file and exits 1, printing each failed check, unless all of these hold:

- Row counts for the company equal those implied by `world.json`: `association`, `unit`, `person`, `vendor`, `board_seat` and `staff_assignment` equal their array lengths; `ownership` and `residency` equal the total number of person keys in their arrays; `staff_user` equals the staff count.
- The number of `executed` audit entries equals the number of entity commands (the sum of the eight array lengths) plus the staff count.
- With `--max-seconds`: run 1 in `load-report.json` has `commands_replayed` of 0 and `elapsed_seconds` below N. A crashed attempt writes no report, so a load that needed a rerun fails this check by design.
- With `--expect-replay`: the latest run has `commands_executed` of 0 and `commands_replayed` equal to `commands_issued`.

### Makefile and the full-scale check

| Target | Commands |
|---|---|
| `make world SEED=1 SCALE=full` | `docker compose run --rm server uv run manage.py generate_world --seed $(SEED) --scale $(SCALE) --out /repo/var/world/seed-$(SEED)-$(SCALE)` |
| `make load-world SEED=1 SCALE=full` | `docker compose run --rm server uv run manage.py load_world --dir /repo/var/world/seed-$(SEED)-$(SCALE)` |
| `make check` | Every step of child 1's `make check`, unchanged, then `scripts/check_full_world.sh`, then `docker compose --profile e2e run --rm e2e` |

`make world` and `make load-world` run `make build` first, like child 1's targets.

`scripts/check_full_world.sh` stops at the first failing command:

```
make reset && make up
make world SEED=1 SCALE=full
make load-world SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_world --dir /repo/var/world/seed-1-full --max-seconds 300
make load-world SEED=1 SCALE=full
docker compose run --rm server uv run manage.py verify_world --dir /repo/var/world/seed-1-full --expect-replay
```

It wipes the development database, which holds synthetic data only.

### Browser test

- New Compose service `e2e`, profile `e2e`: image `mcr.microsoft.com/playwright:v1.65.1-noble`, the repository mounted at `/repo` like every other service, working directory `/repo/web`, the `web_node_modules` volume at `/repo/web/node_modules`, environment `E2E_BASE_URL=http://web:5173` and `HA_STAFF_PASSWORD`, command `npx playwright test`. It starts after `server` and `web` are healthy.
- `web/package.json` adds `@playwright/test` 1.65.1. `web/playwright.config.ts`: `testDir: "e2e"`, `baseURL` from `E2E_BASE_URL`, one Chromium project, no retries, `line` reporter. `.gitignore` gains `web/test-results/` and `web/playwright-report/`, and Biome ignores both folders.
- `web/e2e/smoke.spec.ts` has one test, described in C3-11.

## Acceptance Criteria

Generator

- **C3-1.** `generate_world --seed 1 --scale full` run twice gives `world.json` and `events.jsonl` with equal SHA-256, also when the two runs use different `PYTHONHASHSEED` values. Seed 2 gives different hashes.
- **C3-2.** `world/generator.py` imports nothing from `django.db`, `time`, `socket`, `urllib` or `http`, and contains no call to `datetime.now`, `date.today` or `random.random`.
- **C3-3.** The full-scale world for seed 1 has: 1 company; 10 staff with the listed emails and roles; 50 associations split 20, 15, 15 by state and 25, 15, 10 by kind; 20 to 399 units each and 4,800 to 5,200 in total; 1 or 2 owners on every unit; two-owner units between 15% and 25%; rented units between 10% and 20%; 3 to 7 board seats per association with exactly one president, one treasurer and one secretary, all owners in that association; 100 to 140 vendors with at least 5 per trade and no repeated name; exactly one staff assignment per association; every email ending `@example.com`; every phone matching `555-01\d\d`.
- **C3-4.** `world.json` has exactly the keys listed above, at the top level and in each array's objects.
- **C3-5.** Events for seed 1 at full scale: the `assessment_due` and `vendor_invoice_received` counts equal those the test recomputes from `world.json` and `params.py`; `service_request` is exactly 7,200; `violation_observed` exactly 650; `arc_request_submitted` exactly 500; the share of assessments with no payment event is 1.5% to 4.0%; every `date` is from 2025-01-01 through 2026-12-31; the lines are in the stated sort order.

Loader

- **C3-6.** At small scale: after `load_world`, `verify_world` exits 0. A second `load_world` followed by `verify_world --expect-replay` exits 0, and no table's row count changed.
- **C3-7.** At small scale with `--batch-size 50`, the loader is stopped by a raised exception at three points in turn: after `id-map.json` is first written, after staff are created, and after the 200th entity command, when four batches have completed. In each case a rerun finishes and `verify_world` exits 0.
- **C3-8.** With no `id-map.json` and a staff user already holding `admin@example.com`, `load_world` exits 2 and changes no row.
- **C3-9.** When one command returns `rejected_invalid` (a unit label made to collide), `load_world` exits 1 and its output names the entity key, the command and the outcome.

Full scale

- **C3-10.** `scripts/check_full_world.sh` exits 0: the first full-scale load finishes in under 300 seconds, the counts match, and the second load replays every command.
- **C3-11.** The Playwright test, run against that loaded world: sign in as `admin@example.com`; the associations page shows 50 rows; open the audit log and see 50 rows; click "Load more" and see 100; click "Sign out" and land on `/signin`; loading `/associations` again redirects to `/signin`.

Tests and regressions

- **C3-12.** Each test named in the Testing Plan's Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **C3-13.** No degradation of existing functionality: after this child merges, `make check` exits 0 on `main`, including every child 1 and child 2 test.

## Testing Plan

Loader tests run at small scale inside the test's rolled-back transaction, writing to pytest's `tmp_path`. Inside that transaction the loader's batches are nested blocks, which is expected.

| Layer | What | Count |
|---|---|---|
| Unit | Sampling functions, date offsets, JSON writer, invoice count formula, key formats | +20 |
| Integration | C3-3 through C3-9 | +14 |
| Property (Hypothesis) | For 20 random seeds at small scale, two generator runs give equal hashes | +1 |
| Script | `scripts/check_full_world.sh`, C3-10 | +1 |
| End to end (Playwright) | C3-11 | +1 |

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_generator_deterministic` | the same seed gives the same bytes | hashes differ across two runs or two hash seeds | holds for a fixed `uv.lock` and Python 3.13 only |
| `test_generator_is_pure` | the generator cannot read a clock, a database or the network | a banned import or call appears in `world/generator.py` | a text check of one file; helpers it imports are not scanned |
| `test_world_structure_full` | the generated company has the specified shape | any count, range or format in C3-3 is off | seed 1 only |
| `test_event_counts_full` | the event stream has the specified volumes and order | any count in C3-5 is off, a date is out of range, or lines are out of order | seed 1 only; does not check amounts against a ledger |
| `test_loader_small_roundtrip` | loading creates exactly the generated company, and reloading changes nothing | a count differs from `world.json`, or a rerun adds a row | small scale, inside one transaction |
| `test_loader_resumes_after_crash` | a crash at any stage is recovered by rerunning | a rerun fails or leaves counts wrong after any of the three stops | three stop points only |
| `test_loader_refuses_foreign_staff` | the loader will not write into a database that already uses its staff emails | it exits with anything but 2, or a row changes | one colliding email |
| `scripts/check_full_world.sh` | the full world loads completely, in time, and reloads without change | counts differ, the first load takes 300 seconds or more, or the second load executes a command | timing is for the founder's laptop only |
| `smoke.spec.ts` | a person can sign in, browse and sign out in a real browser against real commits | any step in C3-11 fails | Chromium only; one admin user |

## Rollback Plan

Revert the merge commit of `m0-3-synthetic-world`. Then `make reset` and `make up`. Delete `var/world/` to discard generated files.

## Effort Estimate

| Part | Human team | Coding agents |
|---|---|---|
| Generator, parameters, templates, determinism and structure tests | 1.5 days | 2 hours |
| Loader, resume, `verify_world`, loader tests | 1.5 days | 1.5 hours |
| Full-world script, `e2e` service, Playwright test | 0.5 day | 1 hour |

## Files Reference

| File | Change |
|---|---|
| `server/homeagent/settings.py` | Add `world` to `INSTALLED_APPS` |
| `server/world/generator.py`, `loader.py`, `params.py`, `templates/*.txt`, `management/commands/generate_world.py`, `load_world.py`, `verify_world.py`, `tests/` | New |
| `server/accounts/migrations/0002_staff_emails_taken.py` | New |
| `scripts/check_full_world.sh` | New |
| `Makefile` | Add `world`, `load-world`; extend `check` |
| `docker-compose.yml` | Add the `e2e` service |
| `web/package.json`, `web/playwright.config.ts`, `web/e2e/smoke.spec.ts` | Playwright added |
| `.gitignore` | Add `var/` |
| `CLAUDE.md` | Add the two new Makefile targets |

## Out of Scope

See the parent. In addition: loading events, any ledger posting, and any world other than the one described here.

## Related

- `docs/specs/m0-foundations.md`, `docs/specs/m0-2-actions-audit.md`
- `docs/plans/2026-11-23-agent-first-hoa-platform.md`, design rule 5

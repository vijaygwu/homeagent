# 0009: Choices made while building the M0 child 3 loader

Date: 2026-11-24
Decided by: the implementing agent, inside the room the child 3 spec leaves. The founder has not reviewed these yet.

Scope: the loader half of `docs/specs/m0-3-synthetic-world.md`: the `Loader`, `Makefile and the full-scale check` and `Browser test` sections. The generator half is in `0008`.

## Decision

Each item is a place where the spec is silent and the intent was clear enough to choose. None changes the generator's output.

### The loader

1. **The two files are written the way `world.json` is:** sorted keys, compact separators, ASCII, one trailing newline. The temporary sibling is the file's name with `.tmp` added.
2. **"Does not parse" includes a file that is JSON but not what the loader writes.** `id-map.json` must be an object whose `company` is a UUID. `load-report.json` must be an array of objects. Either way the loader prints the path and exits 1 with nothing changed. A missing or unreadable `world.json` is treated the same way.
3. **All three files are read before anything else happens,** so a bad file stops the load before the email check, the company id and the first insert.
4. **A crashed run leaves `id-map.json` as `{"company": ...}`.** The file is written at step 2 and again, in full, at step 5, and at no point between. The loader reads nothing back from it but the company id: a rerun issues every command again and fills the map from the results.
5. **`elapsed_seconds` is the monotonic clock around step 4, rounded to three decimals.** `run` is the number of entries already in the report plus one. `commands_issued` is counted as the calls are made.
6. **`HA_STAFF_PASSWORD` is read from the environment and nothing else.** The two bootstrap commands fall back to a prompt; the loader does not, because it runs unattended. An empty value counts as missing.
7. **A batch size below 1 exits 1** before anything is read or written.
8. **Which staff user is the admin.** `create_company` gets the first staff entry whose role is `admin`. Every other entry goes to `create_staff` unless its email is already in the company. A world with no admin exits 1.
9. **Staff emails are trimmed and lowercased before they are compared,** which is what the bootstrap functions store. `staff_emails_taken` compares exactly, as the spec's SQL does.
10. **Exit codes come from `CommandError(returncode=...)`.** `manage.py` prints `CommandError: <reason>` on stderr and exits with that code; a test calling `call_command` reads the code from the exception. An exception the loader does not expect is not caught: `manage.py` prints the traceback and exits 1.
11. **The line for a refused command** is `<entity key>: <command> ended <outcome> (<error code>)`, for example `unit-001-0050: create_unit ended rejected_invalid (duplicate)`.
12. **`create_association` is sent `fiscal_year_start_month`** from `world.json`, though the command would default it. The four payload fields are all the command declares, so the assessment fields and the city stay in `world.json`.
13. **An empty email or phone is sent as null.** The generator never writes one; the commands refuse `""`.

### `verify_world`

14. **Every check is printed,** `ok` or `FAILED`, with the count expected and the count found, so a passing run records the numbers it compared.
15. **The checks live in the command's own module,** `world/management/commands/verify_world.py`. The list of arrays that are loaded with one command per entry is written out there, not imported from the loader, so the loader's list is checked and not trusted.
16. **A report value that is not a number fails its check.** That covers a missing key, a string and a boolean. With `--max-seconds`, "run 1" is the entry whose `run` is 1; with no such entry, or no report file, the check fails. With `--expect-replay` and no run at all, the check fails. `--max-seconds` takes a decimal number.
17. **Without either flag the report is not read for its content,** only parsed. A report that does not parse exits 1.

### Tests

18. **Support code is in `world/tests/loading.py`:** running the two commands and returning the exit status and output, what a loaded world must look like row by row, and a hand-written world of one association that loads with 13 commands. The tests for C3-6 to C3-9 run at small scale as the spec says. The tests of `verify_world`, of the files and of the batches use the 13-command world, because each needs a loaded company and not its size.
19. **How the three crashes are made.** The test replaces a name in `world.loader` with a function that raises: `create_company` for "after `id-map.json` is first written", and `execute` for the other two, raising on the first call ("after staff are created") or on the 201st ("after the 200th entity command"). Nothing in the loader catches the exception, as nothing would catch the process dying.
20. **"Changes no row" in C3-8 is checked by recording the SQL.** As the app role, a test cannot see the rows of a company it does not know the id of. The test records every statement the refused run sends and asserts that none is an `INSERT`, `UPDATE` or `DELETE`, and that the other company's rows and the folder's files are unchanged.
21. **Tests beyond the spec's list:** every staff email is checked and not only the admin's; `staff_emails_taken` counts across companies and has the same owner, `SECURITY DEFINER`, `search_path` and grants as `staff_lookup`; a missing password, a missing `world.json`, a file that does not parse and a bad batch size each exit 1 with nothing written; a `BootstrapError` exits 1 and rolls the company back; a file is moved into place whole; the order, keys and payloads of the commands; each batch sets the company first; `elapsed_seconds` covers step 4 only; and each check of `verify_world` fails on its own.

### The browser test

22. **`@playwright/test` is pinned to exactly 1.65.1,** with no caret. The `e2e` image holds the browsers of that one version, so the package must not move without the image tag.
23. **The lockfile was updated in the `web` Compose service:** `docker compose run --rm --no-deps web npm install --package-lock-only --save-dev --save-exact @playwright/test@1.65.1`. It added three packages (`@playwright/test`, `playwright`, `playwright-core`) and changed no other.
24. **`tsc --noEmit` does not check the two Playwright files.** `tsconfig.json` includes `src` and `vite.config.ts`. The config reads `process.env`, which needs Node's type package, and the spec names no such package. Biome checks both files, and Playwright compiles them when it runs.
25. **Two assertions beyond C3-11's wording.** On the associations page there is no "Load more" button, so 50 is the total and not the page size. On the audit page the "Command" column heading is visible before the rows are counted, so the 50 rows are audit rows and not the associations table still on screen.
26. **No timeout is set.** Playwright's defaults apply: 30 seconds for the test and 5 for each expectation.

### The full-scale check

27. **`make reset` and `make up` are two lines in the script,** where the spec writes `make reset && make up`. Under `set -e` a shell does not stop when the first command of an `&&` list fails, and the script must stop at the first failing command.
28. **The script changes to the repository root first,** so it runs the same from any folder. Its card is the comment at its top.
29. **`make load-world` has no default `SEED` or `SCALE`,** like `make world` (decision log 0008, item 21).
30. **`make check` leaves the stack running with the full world loaded.** The browser test needs both. `make down` stops it.

## Alternatives considered

- Adding `e2e` and `playwright.config.ts` to `tsconfig.json`. Rejected: it fails without Node's types, which would be a second new dependency.
- Rewriting `id-map.json` after every batch, so a crashed run leaves a partial map. Rejected: the spec writes it at steps 2 and 5, and a partial map would be read by nobody.
- Reading ids back from `id-map.json` on a rerun and skipping the commands already recorded. Rejected: it would trust a file over the database. Replaying costs under half a millisecond a command.
- A `world/verify.py` module for the checks. Rejected to keep to the spec's file list.
- Checking C3-8 through the `owner` database alias, which sees every company. Rejected: that alias is a second connection and cannot see the test's uncommitted rows (fact 15).

## Tradeoffs accepted

- Item 4: after a crash `id-map.json` is not a usable map until a rerun finishes.
- Item 19 stops the loader between statements. It does not kill the process inside a statement or a commit; Postgres is trusted to make a transaction atomic.
- Item 20 proves no row was written through Django's cursor. It would miss a write made some other way; the loader has none.

## Revisit

When the founder reviews the loader, and when M1 adds the commands that replay `events.jsonl`: they need the ids in `id-map.json` and the same idempotency-key scheme.

# Hosting piece 1: a hosted copy of the demo, progress

Spec: `docs/specs/h1-demo-hosting.md`. Branch: `h1-demo-hosting`, cut from `main` at `9e4a1e6`. Built in one run by one agent, in its own worktree, `homeagent-h1`, with its own two Compose projects, `homeagent-h1` and `homeagent-h1-prod`. No other checkout was read, and nothing was done at Railway or at any other host. Choices the spec left open are in `docs/decision-logs/0036-h1-hosting-choices.md`.

## Steps

- 2026-11-27: Read the brief, `CLAUDE.md`, the spec, decision logs `0035` and `0005`, the parent's conventions and rules 7 to 12, the M0 parent's rules 1 to 6 and shared conventions, `docs/specs/m0-3-synthetic-world.md`, the progress files of M2 and of M3 piece 2, and the code the spec cites: the settings and the routes, the two development images, the database's two set-up files, the four check scripts, the loader and the generator's `write_world`, the bootstrap functions, `execute()`, the nine commands the demo runs, the replay's and the documents' reports, sign-in and its forgery check, `staff_lookup`, and the two tests that read every file under `server/`. The spec's "Current State" holds on `9e4a1e6`.
- 2026-11-27: No baseline of `make test` was run before the first change. `main` at `9e4a1e6` was gated by the founder's session; the whole suite was run on this branch once the code was written, and again in the gate.
- 2026-11-27: The five settings, in `server/homeagent/settings.py`, with 13 tests in the new folder `server/homeagent/tests/` (H1-1). Five existing lines of the file changed; the rest is added.
- 2026-11-27: `server/homeagent/screens.py`, the one view, and its two routes in `server/homeagent/urls.py`, with 57 tests (H1-3, H1-4). Two of the tests ask the API and are given the database; the other 55 are not, so a view that opened a connection would fail them.
- 2026-11-27: 6 tests of the hosted address (H1-2). Without the property that stands in for Django's kept lists, the second run of the sign-in test, with the two origins exchanged, fails: tried once with a throwaway copy of the test file, which was removed.
- 2026-11-27: `server/homeagent/probe.py`, with 9 tests against a stand-in server in the test's own process (H1-9).
- 2026-11-27: The three commands in `server/world/management/commands/` and `server/world/demo.py`, with 8, 28 and 48 tests in `server/world/tests/` (H1-5, H1-6, H1-7). The first run of the `release` tests showed that closing the owner's connection after a failed try, which the command does, stops every later query inside a test's transaction; those tests put a stand-in in place of that connection's `close`, as the spec has the tests of `wait_for_migrations` do.
- 2026-11-27: `Dockerfile`, `.dockerignore` and `db/Dockerfile`; `docker-compose.prod.yml`; `scripts/check_prod.sh`, whose body is the spec's script line for line, after a comment block; the target `check-prod`; `HA_PROD_PORT` in `.env.example`.
- 2026-11-27: First run of `make check-prod`: exit 0 in 2 minutes 26 seconds, on the first try. The first load gained 24,106 audit entries, the second 4 and the third 0, as the spec says. Nothing in the piece's own code had to change for it. One thing was changed afterwards: `release` and `load_demo` handed their own output to the commands they run, which ended each of those commands' lines twice in the log; the commands now print for themselves.
- 2026-11-27: `docs/hosting/railway.md`, the eleven points. Its field names were read on 2026-11-27 in Railway's public documentation (decision log `0036`, item 43); nothing else about Railway is in it but the spec's list and what is marked "to be checked".
- 2026-11-27: `make types` changed neither generated file: the two routes are not part of the API.
- 2026-11-27: `make test` on the branch, before the breaks: exit 0 in 22 minutes 58 seconds, `1661 passed in 1357.83s (0:22:37)` and 201 Vitest tests. Three more pytest cases were added after it.
- 2026-11-27: The deliberate breaks, one at a time, each put back: see "Deliberate breaks". Two were caught by no test that existed when the list was written; a test was added for each.
- 2026-11-27: With `wait_for_migrations` made to exit 0 at once, the app's container started at 21:50:23.575 and gunicorn listened at 21:50:24.636, by Docker's own timestamps: 1.06 seconds. The script's ten seconds is more than nine times that.

## Test counts

169 new pytest tests, counting each parametrized case: 1,495 existed on `9e4a1e6` and 1,664 exist now. No Vitest test and no Playwright test was added or changed: 201 and 9.

| Layer | Plan | Built | Where |
|---|---|---|---|
| Settings (H1-1) | 12 | 13 | `server/homeagent/tests/test_settings.py` |
| Hosted address (H1-2) | 6 | 6 | `server/homeagent/tests/test_hosted_address.py` |
| Screens (H1-3, H1-4) | 14 | 57 | `server/homeagent/tests/test_screens.py` |
| Commands (H1-5 to H1-7) | 16 | 84 | `server/world/tests/test_wait_for_migrations.py` (8), `test_release.py` (28), `test_load_demo.py` (48) |
| The probe (H1-9) | 7 | 9 | `server/homeagent/tests/test_probe.py` |

Every test of the Cards table states its card in the spec's words, checked by a script that compared each row of the table with the docstring, and with the comment block of `scripts/check_prod.sh`.

## Deviations

- **Test counts.** 169 where the Testing Plan estimates 55. Each path that must answer 404 is a case of its own, as is each way a step can fail. No criterion is without a test.
- **No baseline before the first change**, as the steps say.
- **The trailer of the commits** is the project's, `Co-Authored-By: Claude <noreply@anthropic.com>`, as the brief and rule 10 of `docs/specs/m1-ledger.md` say. The harness the agent ran in suggested a trailer that names a model; the project's rule was followed.
- **Commands run on the host.** The brief allows git, docker, make and a shell. `grep`, `sed`, `awk`, `diff`, `cat`, `tail`, `cut`, `date` and `timeout` were used on the host to read files and command output and to wait. Source files were changed with the file-writing tool or by short Python scripts of exact replacements run in the `tools` container. Every Python and Node command of the project ran in a Compose service.
- **One slip, found and put right before any commit.** A script that renamed five helper names in `settings.py` also changed the letters `_ORIGIN` inside `CSRF_TRUSTED_ORIGINS` and `HA_PUBLIC_ORIGINS`. The diff of the file against `main` was read line by line afterwards: five existing lines differ, each on purpose.
- **Scratch files** (logs, the scripts that make the breaks) are in `var/scratch/` of this worktree, which git ignores.
- **A temporary test file was written and removed**: `server/homeagent/tests/test_zz_scratch.py`, the copy named above. It was never committed.
- **Railway's public documentation was read**, ten pages of it, through a tool that fetches a page and answers a question about it. No request named this project or anyone.
- **The breaks of H1-9 were made before the two gates**, on the code the gates then ran.
- **The app's health check in `docker-compose.prod.yml`** is given five seconds an ask and 150 tries two seconds apart. The spec says "every 2 seconds, for up to 300 seconds".
- **Files the Files Reference does not name:** `server/homeagent/tests/__init__.py`, and the seven test files by name.

## Edits beyond the tables

Every changed line of an existing file. Each is one the spec's table "Shared files this piece may change" names. No existing test, count or expectation was changed, and no validator, timeout, threshold, snapshot or suppression.

`server/homeagent/settings.py`:

1. The docstring, one line, became a paragraph that names the five variables. The old one said "every M0 environment".
2. `import re`, `from pathlib import Path` and `from django.core.exceptions import ImproperlyConfigured` were added.
3. After the two lines that set `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`, which are as they were: two patterns, a tuple of four names and a string, four functions (`_items`, `_https`, `_refuse_on_a_host`, `_screens_dir`), the lines that empty the two lists under `HA_HTTPS=1` and add the given hosts and origins, and `SCREENS_DIR`. All added.
4. `"HOST": "db",` became `"HOST": os.environ.get("HA_DB_HOST") or "db",`, under one new comment line.
5. The comment `# Sessions and CSRF. M0 has no TLS, so the cookies cannot be marked Secure.` became two lines that say the laptop's stack has no TLS and that `HA_HTTPS=1` marks both cookies.
6. `SESSION_COOKIE_SECURE = False` became `SESSION_COOKIE_SECURE = _hosted`.
7. `CSRF_COOKIE_SECURE = False` became `CSRF_COOKIE_SECURE = _hosted`.

`server/homeagent/urls.py`:

8. The docstring, one line, became a paragraph on the two routes.
9. `from django.urls import path` became `from django.urls import path, re_path`, and `from homeagent import screens` was added.
10. Two routes were added after `api/`: `re_path(r"^assets(?:/.*)?$", screens.serve)` and `re_path(r"^(?!api(?:/|$)).*$", screens.serve)`.

`Makefile`:

11. The target `check-prod`, with `.PHONY` and five comment lines, was added at the end.

`.env.example`:

12. In the comment on the second line, `the three ports` became `the four ports`.
13. `HA_PROD_PORT=8010` was added after `HA_WEB_PORT`, under one comment line.

No other existing file was changed. `docker-compose.yml`, `server/Dockerfile`, `web/Dockerfile`, `db/init/00-roles.sh`, `db/privileges.sql`, the six scripts under `scripts/` that existed, `server/world/loader.py`, `server/world/generator.py`, `web/e2e/smoke.spec.ts`, the four dependency files and `CLAUDE.md` are the same as on `9e4a1e6`, by `git diff --quiet`.

## Deliberate breaks

After the tests passed, the piece's own code was broken on purpose in 88 places, one at a time, and each was put back: 80 in the code the tests run, 3 in the script's own lines and the 5 that H1-9 names. The script's two refusals and the TypeScript error were tried besides. The working tree was clean before the first and after the last.

**80 in the code the tests run**, each one exact replacement in one committed file, made by a script that stops unless its text matches exactly once, runs that part's tests stopped at the first failure, and writes the file's own bytes back whatever happens. All 80 are caught. The first run of the script reported one of them uncaught, the swap of two steps of `DEMO_STEPS`: that was the script's own fault. A break of the same length made within the same second leaves Python's compiled copy looking current, so the tests ran the unbroken code. The script now removes the compiled copy, and all 80 were made again.

- The screens' view (19): `X-Frame-Options` left off; a hidden or empty segment under `assets/` let through; a file outside the folder answered when a link leads to it; a first segment that begins with a dot let through; a missing asset answered with the page; a body sent to `HEAD`; the view inside the request's transaction; the view not exempt from the forgery check; a refusal kept with `no-cache`; a line feed let through; a NUL let through; the view's own 404 with no folder set; the icon kept for a year; the page kept for a year; a link out of the folder answered with the page; a path of several segments taken for a file's name; `POST` answered; an unknown ending sent as `text/html`; every leading slash taken off the path. Each failed a test of `test_screens.py`.
- The routes (2): the second route matching `api`; the second route refusing every path that begins with the letters `api`. `test_api_answers_as_before` and `test_screens_are_served`.
- The settings (14): the local hosts kept under `HA_HTTPS=1`; the staff password not among the secrets; `*` allowed in a host; a trailing slash allowed in an origin; the value put in the error; `yes` taken for a value of `HA_HTTPS`; the forgery cookie not Secure; a capital letter allowed in an origin's host; a model key not refused; an empty `HA_DB_HOST` taken as a host; a folder that is not absolute accepted; the testing switch not refused; an empty item not skipped; the local origins kept under `HA_HTTPS=1`. Each failed a test of `test_settings.py`; the empty item stopped the settings themselves, and with them every test.
- The probe (8): any body accepted with the 403; bytes after `HEAD`'s headers not looked at; an open port taken for closed; a 403 accepted for the listed origin; a missing cookie passed over; a forwarded header sent; one email for every run; any status under 300 accepted for the cookie. Each failed a test of `test_probe.py`.
- `wait_for_migrations` (8): an unapplied migration not looked for; the connection not closed after an ask that failed; a hosted app with the owner's password let through; a line at every ask; the table's absence not asked; the app refused wherever the owner's alias is, hosted or not; the line at the timeout not saying why; the last wait not shortened to the timeout. Each failed a test of `test_wait_for_migrations.py`.
- `release` (10): no owner needed; the lock's answer not looked at; the demo loaded unless `HA_DEMO_DATA` is `0`; an unlock that fails not passed over; a second span for the lock; a waiting line at every try; the lock never given back; the connection not closed after a try that failed; only a `CommandError` taken for a failure; a lock that belongs to the transaction. Each failed a test of `test_release.py`.
- `load_demo`'s finding of the company (8): a company that holds something else taken; a stored result not enough without an empty company; an existing file overwritten; the email not stripped and lowered; a company with no association refused; a second key written; the last staff email asked for; the last command's key asked for. Each failed a test of `test_load_demo.py`.
- `load_demo`'s steps and flags (11): step 4 not given `--expect-replay`; the gain always 0; two steps exchanged; the run going on after a failure; an older run read from a report; the count made without the company set; the reports never read; an exit with 2 passed over; fewer entries than expected accepted; the small world generated; the entries before step 2 not counted. Each failed a test of `test_load_demo.py`.

**Two of the eight on the finding of the company were caught by no test that existed when the list was written.** The email not stripped and lowered: the tiny world's email is already in that form. The last command's key asked for: every test loaded the world whole, so the last command's result was there too. `test_load_demo_looks_the_email_up_as_the_loader_writes_it` and `test_load_demo_continues_a_load_that_died_part_way` were added. Both breaks were then made twice: with the two new tests left out, no test fails; with them, each fails. The case of a path that begins with two slashes and names an asset was added in the same way, before its break was made, so that break was never seen uncaught.

**Three in `scripts/check_prod.sh`'s own lines**, each with the script run under a trace. Its `P=` line, every `-p` and the `case` were left as they are:

- The second release not given `HA_DEMO_DATA=0`, so that it loads again: the script fails at the long line, where `load_demo --expect-entries 4` is then the third load and prints `the company gained 0 audit entries`.
- The first settings check not given a secret key of its own: the script fails at that line, where the settings say `HA_SECRET_KEY is a development secret, which begins dev-only-; HA_HTTPS=1 refuses it`. The value is not in the log.
- The release run before the app is started: the script fails ten seconds after the app's start, at the probe, which finds port 8080 open.

**The breaks H1-9 names, each tried once in the working tree and restored:**

| Break | Where the script failed | After |
|---|---|---|
| `CHECK_PROD_PROJECT` set to the development project's own name | The first refusal: `the project name 'homeagent-h1' is the development project's own; nothing was run` | at once |
| `CHECK_PROD_PROJECT` set to a made-up name without the ending | The second refusal: `does not end in -prod, or docker-compose.prod.yml did not load; nothing was run` | at once |
| The app's database password made wrong in `prod-app`'s environment | `$C up -d --wait prod-app`. The app's log ends `gave up after 240 seconds: the database cannot be reached`, with the database's message that the password was refused | 252 seconds |
| `HA_DEMO_DATA` taken from `prod-release` | The long line: `load_demo: step 4 (adopt_world_budget) failed`, after `adopt_budget ended executed` | 89 seconds |
| `wait_for_migrations` made to exit 0 at once | `python -m homeagent.probe --closed-port 8080`, ten seconds after the app's start: `something listens there` | 20 seconds |
| The line that sets `HA_HTTPS` taken out of the `Dockerfile` | `grep -qx 'HA_HTTPS=1'`, the line that reads the image's environment | at the build |
| `HA_PUBLIC_ORIGINS` taken from `prod-app` | The probe: `a sign-in from the listed origin https://prod-app ... answered 403, not 401`; its other four checks held | 137 seconds |

The two refusals were tried while the development stack was up. After them the development project had the same four containers, by their ids, and its `dbdata` volume, and no container or volume of the made-up name existed. A full run of the script makes the same comparison in its last lines.

**The TypeScript error (H1-8).** A line that assigns a string to a number was added to `web/src/main.tsx`, and the script's own build line was run under the script's own project name, `docker compose -p homeagent-h1-prod -f docker-compose.prod.yml --profile release build`. It exited 1 at `RUN npm run build` with `src/main.tsx(25,7): error TS2322`. The file was restored.

## Proposed text for `CLAUDE.md`

`CLAUDE.md` is the founder's and was not changed. Proposed:

- **The line "There is no job queue and no hosting yet. Do not add either inside a task. See `docs/decision-logs/0003` through `0005` for the reasons behind these choices."** becomes:

  ```
  There is no job queue. Do not add one inside a task. Hosting exists for a demo of made-up data and for nothing more: a production image, a release job and a written procedure for one host (`docs/specs/h1-demo-hosting.md`, `docs/hosting/railway.md`). Do not add to it or change the host inside a task. See `docs/decision-logs/0003` through `0005` for the reasons behind the first choices, and `0035` for the hosted demo.
  ```

- **Under "Stack"**, after the line on the database, one more line:

  ```
  - Hosted demo: one production image, built by the `Dockerfile` in the top folder, which holds the server and the built screens, and the database image of `db/Dockerfile`. The server hands out the screens itself. The laptop's stack uses neither image.
  ```

- **In the paragraph that begins "The current specs are"**, after the sentence on governing documents: "A piece outside the milestones, the hosted demo, is `docs/specs/h1-demo-hosting.md`."

- **In the same paragraph**, after "Copy `.env.example` to `.env` first, and have Docker running.": "A second worktree changes `COMPOSE_PROJECT_NAME` and the four ports, `HA_PROD_PORT` among them."

- **A new row in the table of targets**, after `make check-years`:

  ```
  | `make check-prod` | The proof of the production image and of what a host runs. It is not part of `make check`. Runs `scripts/check_prod.sh`, which builds the production image and the database image and runs `docker-compose.prod.yml` under a Compose project of its own, named after the development project with `-prod` at its end, and refuses to start under any other name. It looks at the image; loads the settings as a host's three services are given them, under the image's own `HA_HTTPS=1`; starts the app before anything is migrated, which must then wait and not serve; runs the release job, which migrates as the owner role and loads the demo with `manage.py load_demo`; in a new container migrates again and loads twice more, which must add four audit entries, those of the matchings, and then none; checks the books, the statements and the documents of `assoc-001` with `verify_ledger`, `verify_statements` and `verify_documents`; asks the running app with `python -m homeagent.probe`, as a host's edge would; and signs in through Chromium with `web/e2e/smoke.spec.ts`. The development project's containers and database are left as they were, and the production stack is removed at the end; `KEEP=1 make check-prod` leaves it up at `http://localhost:8010`, or the port `HA_PROD_PORT` names. It calls no model and needs no API key; it needs the npm registry. Run it before anything that touches the two images, `server/homeagent/settings.py`, `urls.py` or `screens.py`, or the commands `wait_for_migrations`, `release` and `load_demo` is merged, and on a clean checkout of a commit before that commit is deployed. |
  ```

- **In the paragraph under the table**, at its end: "Never run a Compose command with `docker-compose.prod.yml` without `-p <name>-prod`: Compose takes a project's name from `.env` before it looks at a Compose file, so a plain call acts on the development project, its database included. `scripts/check_prod.sh` gives every call the name."

- **A new section after "Packet rules":**

  ```
  ## Hosting rules

  1. A hosted copy is a demo. It holds the made-up company and nothing real, and no API key: under `HA_HTTPS=1`, which the production image sets, the settings refuse a model key, a development secret and the testing switch. `HA_HTTPS` is never set to `0` on a host.
  2. The running app holds the app role's password and no other. Migrations and the demo's load run in the release job, which holds the owner's and ends. The app's own command refuses to start on a host when it is given the owner's password.
  3. `make check`, `make reset` and a host's "run this command with the service's variables" are never pointed at a hosted copy: each wipes or rewrites the database it reaches.
  4. The demo is what `DEMO_STEPS` of `server/world/demo.py` loads: the commands that leave data in the four scripts of `make check`. A piece that adds data to what `make check` leaves adds its commands there and its checks to `scripts/check_prod.sh`, at its merge.
  5. The loader continues a load only from `id-map.json`. Only `load_demo` writes that file for it, and only for a company that holds this world's first stored command or no association.
  6. Nothing the product runs names a host, and the development stack's own files are not changed to make the production one easier. What a person does at the host is in `docs/hosting/railway.md`, which states nothing about the host that was not read in its documentation or tried.
  7. The view that serves the screens reads no database, runs outside the request's transaction and gives out nothing from outside the built screens.
  ```

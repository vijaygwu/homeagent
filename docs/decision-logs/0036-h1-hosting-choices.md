# 0036: Choices made while building hosting piece 1

Date: 2026-11-27
Decided by: the implementing agent, inside the room `docs/specs/h1-demo-hosting.md` leaves. Nothing here was put to the founder item by item. Items 7, 20, 26, 31 and 43 are the ones to look at first: where the view takes its path from, what counts as a database that cannot be reached, a close the spec does not name, how `--expect-replay` reads a report, and where the runbook's field names come from.

## Decision

Each item is a place where the spec is silent or leaves the choice to the builder. No item changes what an acceptance criterion requires.

### Settings

1. **A host name is ASCII.** "Letters, digits, hyphens and dots" is read as `A` to `Z`, `a` to `z`, `0` to `9`, `-` and `.`. A name may begin with a hyphen, since the rule forbids only a dot there. A host is not put in lower case: Django compares a host without regard to case. An origin's host is lower case only, as the spec says.
2. **An error names the variable and the rule, never the value or the item at fault.** For a list it says that an item is not a host name, or not an origin, and what one is. The origin's rule is written without the characters `://` in a row, so that the message cannot hold the value `https://`. The message for `HA_HTTPS` holds no digit, for the same reason.
3. **The helpers have lower-case names.** Django takes every upper-case name of the settings module for a setting, a name that begins with an underscore among them. `SCREENS_DIR` is the one new setting.
4. **The two lists are built by adding to the lines that were there.** `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` are assigned as on `main`; under `HA_HTTPS=1` they are then emptied, and the given hosts and origins are added. Five existing lines of the file changed: the docstring, the database's host, the comment on the cookies and the two cookie settings.
5. **`HA_HTTPS` is read to the letter.** A value with a space around it, such as ` 1`, is refused. The items of the two lists are stripped, as the spec says.
6. **`HA_SCREENS_DIR` need not exist, and `HA_DB_HOST` has no rule.** The release job has the first set by the image and serves nothing, and a host's name for its database is the host's own. A folder that does not exist answers 404 for every path.

### The screens

7. **The view takes the path from the request, not from the route.** The two routes capture nothing. A pattern's `$` matches before a line feed at the end, so `/assets/app.js%0A` matches the first route as if it were `/assets/app.js`; the view reads `request.path_info`, sees the line feed and answers 404. A path with a line feed elsewhere matches neither route and gets Django's 404, which the spec allows.
8. **The routes are `^assets(?:/.*)?$` and `^(?!api(?:/|$)).*$`, with no flag inside the pattern.** A flag such as `(?s)` cannot be turned around by Django's `reverse`, which `make types` uses through `export_openapi_schema`.
9. **A text is sent as UTF-8.** A type that begins `text/` gets `; charset=utf-8`, which is what the build writes. A name whose ending says it is compressed, such as `.gz`, is `application/octet-stream`.
10. **To `HEAD` the view sends no body and the length the body would have had.** `Content-Length` is set by the view on every answer.
11. **A refusal's body is a few words of plain text**: `Not found` and `Method not allowed`.
12. **The method is looked at first, whatever the path**, so `POST /.env` answers 405 and not 404.
13. **`index.html` is answered only when it is a regular file inside the folder.** One that is a symbolic link out of the folder answers 404, as an asset that leads out does. The spec does not speak of it.
14. **A path of one segment that names a folder, or nothing, gets the page.** One that is a symbolic link out of the folder answers 404 whether or not what it leads to exists.
15. **A file is read whole into memory and sent.** The built files are small. No header that asks whether a file has changed, or for a part of it, is looked at.

### The probe

16. **Every check is made and gets a line**, `probe: ok: ...` or `probe: FAILED: ...`, and the exit code is 1 when any failed. When the first check gives no token, the two sign-ins are not asked and are reported as failed.
17. **Closed means refused.** A port that neither takes nor refuses a connection within ten seconds fails the check.
18. **`--port`, `--host` and `--origin` are given together or not at all.** Otherwise the probe exits 2, as a wrong argument does.
19. **The made-up password is random too**, and neither it nor the token is printed.

### `wait_for_migrations`

20. **Any database error of an ask counts as a database that cannot be reached**, and is waited out: a refused connection, a refused password, and also an error after the connection was opened, such as a missing privilege. The line holds the database's message, so the cause can be read. The connection is closed after each.
21. **Whether every migration is applied is asked as `migrate --check` asks it**: the plan to the code's leaves is empty. The table's absence is asked first, since Django reads an absent table as nothing applied.
22. **The last ask is made at the timeout.** The wait between two asks is two seconds, or what is left of the timeout when that is less.
23. **The reason is one of three.** A database's message that changes, with the reason the same, prints no new line. The line at the timeout holds the last message.
24. **A message is printed on one line.** Runs of spaces and line ends in a database's message become one space.

### `release`

25. **The lock's key is `0x484F4D4541474E54`**, the letters `HOMEAGNT` read as a number.
26. **After a try that failed, the owner's connection is closed**, so that the next opens a new one, as in `wait_for_migrations`. The spec says so only for that command. A connection that was opened and then died would otherwise fail every try.
27. **A database error while the lock is asked for is not waited out.** It ends the job with exit 1 and a line that names the step. The restart policy runs the job again.
28. **A command that `release` or `load_demo` runs prints for itself.** Handing it the job's own output ended each of its lines twice.
29. **A step that exits with 0 has ended well**, and the next one runs.

### `load_demo`

30. **`DEMO_STEPS` is a tuple of `DemoStep`**, each with its arguments as the spec writes them, the report file it writes, if any, and whether it takes `--expect-replay`. The company is found before the step named `load_world`.
31. **`--expect-replay` reads the run each step added, and never an older one.** Before a step that writes a list of runs, the runs are counted; afterwards there must be exactly one more, and that one is read. `documents-report.json` is one object, written anew, and must be there. A step that wrote none fails the load at that step. The reports are read only under the flag.
32. **Counting the audit entries can fail, and is then named `count audit entries`.**
33. **A stored result is a row of `command_result` under the key.** A row that is committed always has an outcome: a call that did not succeed deletes its row.
34. **Both flags' failures are in one line**, separated by a semicolon.

### The images and the stack

35. **`.dockerignore` also leaves out `*.pyc` and every `.env.*`**, `.env.example` among them, which the image does not need.
36. **`server/Dockerfile`, `pyproject.toml`, `uv.lock` and `.python-version` are in the image**, as part of `server/`. Nothing reads the first.
37. **`PYTHONDONTWRITEBYTECODE` is not set.** The image's user cannot write under `/repo/server`, so no bytecode is written there, and the variable is not one `server/Dockerfile` sets.
38. **The app's health check allows five seconds an ask and 150 tries**, two seconds apart: 300 seconds and a little more.
39. **`prod-e2e`'s command runs through `sh -c`**, as the development `web` service's does.

### Tests

40. **Counts.** The Testing Plan estimates 55 tests; there are more, since most cases are parametrized. The progress file has the counts.
41. **One test reads the four check scripts and the Makefile** and requires each of the twelve commands to be run there with the same arguments, so that the demo stays what the gate proves.
42. **One assertion states a known limit**: a sign-in whose `Origin` is the request's own plain-HTTP address passes without the list. It will fail, on purpose, when the settings come to trust the edge's `X-Forwarded-Proto`.

### The runbook

43. **Field names were read on 2026-11-27 from Railway's public documentation**, with no account and no request that names this project: the pages on monorepos, build configuration, start commands, health checks, volumes, restart policy, variables, public networking, domains and deployments. The names it gives are used: Root Directory, Watch Paths, the Settings and Variables tabs, New Variable, Generate Domain under Networking and Public Networking, and Redeploy. Its text does not give the label of the start command's field, the health check's field, the restart policy's place or the mount path's place; those are described by what they do and marked. Everything about how Railway behaves is from the spec's list or is marked "to be checked", with when.
44. **The runbook shows one way to make a secret**, a command that keeps letters and digits only, so that the staff password passes the validators.

## Why

The spec is the authority and was followed where it speaks. These are the places it left open, recorded so that a reviewer need not find them by reading the code.

## Revisit

- Item 20, if a wrong privilege on a hosted database is ever met: the wait then lasts the whole timeout before it says so.
- Item 15, when the built files grow or many people use the hosted copy at once: a web server in front, as the spec's known limits say.

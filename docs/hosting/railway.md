# Putting the demo on Railway

What a person does on Railway to run a hosted copy of the demo, step by step. The spec is `docs/specs/h1-demo-hosting.md` and the reasons are in `docs/decision-logs/0035`.

This file was written on 2026-11-27 from what Railway's public documentation said on 2026-11-26 and 2026-11-27, as the spec lists it. The demo was deployed for the first time that evening by following it, and what was seen then is written in, each time as **found on 2026-11-27**. What the dashboard showed is known from the pictures and logs the person at the dashboard passed on, and what the address answered was asked from a laptop. Nothing else about Railway is claimed. A field's name is the one the documentation gave it on 2026-11-27. Where neither the documentation nor that deploy says how something is done, or names a field or a place in the dashboard, this file says **to be checked**, with when, and does not guess. Whoever meets one of those marks writes down what they found.

This file holds no password, no key and no real address. `example.com` and `<name>.up.railway.app` stand for addresses.

## 1. What the hosted copy is

A demo, to show the product to the owner of a management firm. It holds the made-up management company that `manage.py load_demo` loads. First what `make check` loads on a laptop: 50 made-up associations, with two closed months of one of them, three invoice emails and every association's governing documents. Then two things more (`docs/specs/h2-demo-year-and-packet.md`, `docs/decision-logs/0042`): the whole fiscal year 2025 of a second association, its twelve months reconciled and closed and the year closed, and one board packet, of February 2025 of the first. Then two lender questionnaires (`docs/specs/m4-6-lender-questionnaire.md`): one for a home of the first association, drafted by a stand-in for the model and waiting for a person, and one for a home of the second, not drafted. Then two drafted board reports (`docs/specs/m4-4-board-report-agent.md`): the manager's report of January 2025 of the first association and of December 2025 of the second, each written by a stand-in for the model, each waiting with its board packet proposed.

- It holds made-up data only. It must never hold a real association's data, a real person's name, a real address or a real account number.
- It holds no API key. `ANTHROPIC_API_KEY` is never set on any of its services, and the app refuses to start if it is. The invoice inbox, the lender questionnaire's draft and the two drafted reports show what a stand-in wrote, not a model.
- It is not where a firm runs its books. Before real data goes anywhere, hosting is decided again.

## 2. What must never be done

Each of these wipes or rewrites the database it reaches. None is ever pointed at the hosted copy:

- `make check`
- `make reset`
- `railway run` with any of this repository's commands. `railway run` runs a command on the laptop with a service's variables, so the command would reach the hosted database.

`make check-prod` is safe: it reaches only its own Compose project on the laptop.

`HA_HTTPS` is never set to `0` on a host (see 4).

## 3. The secrets

Five long random values, made on the person's own machine and entered only in Railway's variables. They are written in no file, no message and no log.

| Variable | What it is |
|---|---|
| `POSTGRES_PASSWORD` | The database's superuser. Nothing of the product signs in with it. |
| `HA_DB_OWNER_PASSWORD` | The role that owns the tables. Only `release` uses it. |
| `HA_DB_APP_PASSWORD` | The role the app runs as. |
| `HA_SECRET_KEY` | Signs the sessions and the sign-up links. |
| `HA_STAFF_PASSWORD` | What a person types to sign in to the demo. Every made-up staff member has it. |

- None may be a value from `.env.example` or from the laptop's `.env`. A value that begins `dev-only-` stops `release` and `app` at their start.
- Each is at least 32 characters of letters and digits. One way to make one: `openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | cut -c1-40`. On a Mac, `| pbcopy` at its end puts the value on the clipboard and prints nothing.
- Each is a value of its own: the command is run again before each one is pasted. Found on 2026-11-27: one value was pasted into all three of `db`'s variables at first. With three equal passwords the app, which holds the app role's, would hold the owner's and the superuser's too. They were replaced before the volume was first filled.
- A deployment's **Details** tab lists every variable of its service with the value in the clear (found on 2026-11-27, when a picture of it showed a password, which was then replaced). No picture of that tab or of the Variables tab is passed on. The project's canvas, the volume's Settings and the build and deploy logs of the three services showed no secret that day.
- `HA_STAFF_PASSWORD` must pass the four password validators of `server/homeagent/settings.py`: not like the staff member's email, at least twelve characters, not a common password, and not digits alone. A long random value of letters and digits passes. One of digits alone does not.
- `HA_STAFF_PASSWORD` is set when the made-up staff are first loaded. Changing the variable later changes nobody's password. A new demo password means starting afresh (see 9). Whoever signs in reads it among `release`'s variables.

## 4. The three services

One project on Railway, with three services, each from this repository and its `main` branch. Railway's documentation names a service's **Settings** tab and its **Variables** tab; a variable is added there with **New Variable**. A hosted copy runs no worker and no Temporal server, and `manage.py work`, the command that runs a worker on the laptop, refuses to start there (`docs/specs/s2-work-on-temporal.md`).

Found on 2026-11-27:

- A service is made from the canvas's menu **What would you like to create?**, with **GitHub Repository** and then the repository. The menu's other entries are Database, Template, Docker Image, Function, Bucket, Volume and Empty Service.
- A new service is named after the repository, `homeagent`. It is given its name of this file before another service names it in a variable: the job was renamed to `release` before `app` was made, whose `HA_SECRET_KEY` is `${{release.HA_SECRET_KEY}}`.
- A service's panel has the tabs Deployments, Variables, Metrics, Console and Settings, and Backups once it has a volume. A deployment's own page has Details, Build Logs, Deploy Logs and Network Logs.
- Each set of changes was followed by a press of **Deploy**. Whether a change to a setting or a variable takes effect without one was not tried.
- The canvas draws an arrow from a service to each service whose variable it uses.

A service uses another service's variable as `${{service.NAME}}`. Found on 2026-11-27: `${{db.RAILWAY_PRIVATE_DOMAIN}}`, `${{db.HA_DB_OWNER_PASSWORD}}`, `${{db.HA_DB_APP_PASSWORD}}` and `${{release.HA_SECRET_KEY}}` were filled as written.

### `db`

| Field | Value |
|---|---|
| Root Directory | `/db` |
| Volume | One volume, attached to this service, with the mount path `/var/lib/postgresql` |
| Variable `POSTGRES_PASSWORD` | the first secret |
| Variable `HA_DB_OWNER_PASSWORD` | the second secret |
| Variable `HA_DB_APP_PASSWORD` | the third secret |
| Public address | none |
| Watch Paths | `/db/**` |

- With the Root Directory `/db`, Railway pulls only that folder and builds its `Dockerfile`: Postgres 18 with the product's two set-up files inside. Found on 2026-11-27: the build took three seconds and the whole deploy sixteen.
- All three passwords are set **before the first deploy that has the volume**. The image creates the two roles once, on an empty volume, from the passwords it is given then. A password set or changed afterwards is not the role's password.
- The volume is a thing of its own, not a variable. Found on 2026-11-27: it is made from the same menu as a service, with **Volume**, for the service `db`, with the mount path `/var/lib/postgresql` and nothing after it. A variable named `Volume` was entered at first, which attaches nothing: the database then ran on storage that a restart empties, and its log lacked only the first line a volume gives it. The documentation read on 2026-11-27 also speaks of the command palette and of a right-click on the project's canvas, which were not tried.
- How to see that the volume is there (found on 2026-11-27): `db`'s box on the canvas has a strip named `db-volume` along its bottom; `db`'s panel has a Backups tab; and the Deploy Logs begin with `Mounting volume on:`. None of the three says at which path. A click on the strip opens the volume, whose Settings show **Mount Path**, a **Volume Size** of 5 GB and the region.
- What the Deploy Logs of the first start on the volume show (found on 2026-11-27): `running /docker-entrypoint-initdb.d/00-roles.sh`, `CREATE ROLE` twice, `CREATE DATABASE`, `ALTER DEFAULT PRIVILEGES` twice, `PostgreSQL init process complete; ready for start up.` and, last, `database system is ready to accept connections`. No password is in them. The two lines about `locale` are the image's and harm nothing.
- The watch paths are there so that a change elsewhere in the repository does not restart the database: a service with a volume is down for a short while each time it is deployed again. Watch paths are written from the repository's root. That a push which changes nothing under `/db` then makes no deployment of `db` is to be checked at the first push after 2026-11-27, and so is where in the service's settings the watch paths are entered.

### `release`

| Field | Value |
|---|---|
| Root Directory | `/` |
| Start command | `/bin/sh -c "exec python manage.py release"` |
| Restart policy | On Failure |
| Variable `HA_DB_HOST` | `${{db.RAILWAY_PRIVATE_DOMAIN}}` |
| Variable `HA_DB_OWNER_PASSWORD` | `${{db.HA_DB_OWNER_PASSWORD}}` |
| Variable `HA_DB_APP_PASSWORD` | `${{db.HA_DB_APP_PASSWORD}}` |
| Variable `HA_SECRET_KEY` | the fourth secret |
| Variable `HA_STAFF_PASSWORD` | the fifth secret |
| Variable `HA_DEMO_DATA` | `1` |
| Public address | none |

- With the Root Directory `/`, Railway builds the `Dockerfile` in the top folder: the server's code and the built screens.
- The start command is in the form of Railway's own example of one that needs a shell. A start command is run in place of the image's `ENTRYPOINT`, and the documentation does not say what becomes of the image's own command then. This form runs the job either way: a shell given `-c` passes over any further arguments. Found on 2026-11-27: entered as written, it ran the job. The label of its field was not noted.
- The job waits for the database, migrates it as the owner role, loads the demo and exits with 0. Railway then shows the deployment as Completed. Found on 2026-11-27: the job's box on the canvas read **Completed** some ten minutes after the deploy began. The log began `release: the database takes a connection as the owner role`, applied 43 migrations, and loaded the company's 22,294 commands in 250 seconds, the longest of the twelve steps. It ended `load_demo: all 12 steps ran; the company gained 24106 audit entries`, `release: done` and `Stopping VM for replica 1`. 24,106 is the figure `make check-prod` gives on a laptop.
- On Failure is the default restart policy, with ten restarts by default, so nothing may need to be chosen. Nothing was chosen on 2026-11-27, and where in the service's settings the policy is shown was not looked at.
- A deploy that starts before all six variables are there does no harm, by the code: without `HA_DB_OWNER_PASSWORD` the job migrates nothing, without `HA_STAFF_PASSWORD` the load stops before it writes to the database, and without `HA_DEMO_DATA` the job migrates and loads nothing.

### `app`

| Field | Value |
|---|---|
| Root Directory | `/` |
| Start command | none: the image's own command runs |
| Health check path | `/api/auth/csrf` |
| Variable `PORT` | `8080` |
| Variable `HA_DB_HOST` | `${{db.RAILWAY_PRIVATE_DOMAIN}}` |
| Variable `HA_DB_APP_PASSWORD` | `${{db.HA_DB_APP_PASSWORD}}` |
| Variable `HA_SECRET_KEY` | `${{release.HA_SECRET_KEY}}` |
| Variable `HA_PUBLIC_HOSTS` | first `healthcheck.railway.app`; after the address exists, the address typed out, a comma and `healthcheck.railway.app` |
| Variable `HA_PUBLIC_ORIGINS` | first not set; after the address exists, `https://` and the address typed out |
| Public address | generated after the first deploy, with the target port `8080` |

- `app` is not given `HA_DB_OWNER_PASSWORD`, `HA_STAFF_PASSWORD` or `HA_DEMO_DATA`. Given the owner's password, it refuses to start.
- `PORT` is set by hand so that the port the app listens on, and Railway asks the health check on, is one known number.
- Railway asks the health check with the host name `healthcheck.railway.app`, which is why that name is among the hosts. It takes any 2xx answer as healthy and waits up to 300 seconds by default. Found on 2026-11-27: with the path set, the Build Logs end with `Starting Healthcheck`, `Path: /api/auth/csrf` and `Retry window: 5m0s`, then a few attempts that fail with `service unavailable` while the app starts, then `Healthcheck succeeded!`. The check was made to the replica's private address on port 8080, and the app, which listens on `0.0.0.0`, answered it. The label of the path's field was not noted.
- The app's own command first waits, up to 240 seconds, until `release` has migrated the database, and only then serves. Found on 2026-11-27: the Deploy Logs read `wait_for_migrations: every migration is applied`, then gunicorn `Listening at: http://0.0.0.0:8080` with three workers, then `replica 1: healthcheck succeeded`. The image was built and pushed in about twenty seconds.

Its address comes after its first deploy, as in Railway's own walkthrough, so the two variables that name the address are set in two steps:

1. **First deploy.** `HA_PUBLIC_HOSTS` is `healthcheck.railway.app` alone and `HA_PUBLIC_ORIGINS` is not set. The app starts and the health check is answered. Every visitor is refused with 400, since the app answers to no other name yet. Found on 2026-11-27: the box on the canvas read **Online**, and the address, once it existed, answered 400.
2. **The address.** In the service's Settings, under Networking and then Public Networking, choose **Generate Domain**. The address is served over HTTPS. Its target port must be `8080`: Railway sets it to the port it finds the deployed app listening on, and where it has not, it is set by hand with the edit icon next to the address. Found on 2026-11-27: the address has the form `<service>-<environment>-<eight characters>.up.railway.app`, its requests reached the app on 8080, and plain HTTP is answered with a 301 to HTTPS. Whether the port was asked for was not noted.
3. **Second deploy.** With the address as `<address>`, set `HA_PUBLIC_HOSTS` to `<address>,healthcheck.railway.app` and `HA_PUBLIC_ORIGINS` to `https://<address>`, and deploy `app` again. Both are typed out in lower case, with no space, no quote and nothing after the address.

The two are not given those values before the address exists: an origin with no host stops the settings, and the app would not start.

The address is typed out and not named by a variable. Found on 2026-11-27: with `${{RAILWAY_PUBLIC_DOMAIN}},healthcheck.railway.app` and `https://${{RAILWAY_PUBLIC_DOMAIN}}` in the two variables, the second deploy failed, the settings refusing `HA_PUBLIC_ORIGINS` as no origin. That is what an address that is not filled gives, since `https://` alone is refused and an empty host is passed over. Whether the address had been generated before that deploy began was not established, so nothing is said here of whether the variable works. With the address typed out, the next deploy served. An address that is generated again has another name, and the two variables are then typed again. Whether an address can be generated before a first deploy is not in the documentation, and this order does not need it.

### `HA_HTTPS`

`HA_HTTPS` is not among the variables of `release` and `app`: the image sets it to `1`. With it the cookies are marked Secure, the app answers only to the names it was given, and a development secret, an API key and the testing switch are refused. It is never set to `0` on a host.

## 5. The service made on 2026-11-26

When the repository was first connected to Railway on 2026-11-26, the build failed and left one service behind. Either reuse it as `app`, with the fields of 4, or remove it. Nothing of the product depends on it.

## 6. Before a deploy, and the order of the first deploy

**Before any deploy**, run `make check-prod` on the laptop, on a checkout of the commit to be deployed whose `git status` shows nothing. The laptop builds its image from the working tree and Railway builds from the commit: a file that is not committed is in the first and not in the second, and `make check-prod` does not notice.

**The order of the first deploy:**

1. `db`, with its volume and its three passwords.
2. `release`. Its log ends with the demo loaded, in the lines `load_demo: all 78 steps ran` and `release: done`, and its status is then Completed. The number is how many steps the demo has, and grows when a piece adds to it.
3. `app`, in its two steps (see 4).

**What each service needs.** `docs/progress/h1-hosting.md` records what was measured on the laptop, and `docs/progress/h2-demo.md` records the same figures for the demo as it is since it gained its closed year and its packet, which are the ones to go by:

- The first `release` writes the whole made-up company and needs the memory the second file records for it.
- `app` needs what the first file records for the running app.
- `db`'s volume must hold the megabytes the second file records for the database, with room to spare.

The demo has since gained three steps, its lender questionnaires and its two drafted reports, which add ten commands to the first load (`docs/progress/m4-agent-6.md`, `docs/progress/m4-agent-4.md`), and then four more, its month at the close desk, which add 670 (`docs/progress/m4-agent-5.md`), and then two more, its vendors' records, which add 695, one for each line of the file the first of the two writes (`docs/progress/v2-vendor-records.md`), and then one more, a lender questionnaire with a return-by day and a lender's contact, which adds one command (`docs/progress/w1-when-it-is-due.md`), and then two more, its staff's names, which add nine, one for each line of the file the first of the two writes (`docs/progress/n1-names-and-records.md`), and then two more, its records of who checked and what was sent, which add three, a packet recorded as given to the board, its review recorded as ratified and a reconciliation recorded as reviewed (`docs/progress/r1-who-checked-and-what-was-sent.md`), and then two more, its inspections, which add 370, one for each line of the file the first of the two writes (`docs/progress/m4-7-1-inspections.md`), and then one more, the Inspection agent's reading of the later round of them with a stand-in for the model, which adds 118 calls: 105 that are carried out, the agent made, 98 readings recorded and 6 proposed closings recorded, and 13 that only propose, 7 findings and 6 closings (`docs/progress/m4-7-2-photograph-reading.md`), and then two more, its owners' emails, which add 22, one for each line of the file the first of the two writes: 17 emails taken in, 4 of them replied to and 1 set aside (`docs/progress/m4-2-1-owner-emails.md`), and then one more, its second budget, which adds one command, the adoption of the budget of 2026 of Boone Townhomes (`docs/progress/m3-4-where-the-assessments-go.md`), and then four more, three more kinds of rule for its inspections, which add 243 calls: 181 of two loads, one for each line of the two files the first of the four writes, 35 documents and 146 lines of inspections, which are 95 rule lines, one round and its 50 photographs, and 62 of the Inspection agent's reading of that round with a stand-in for the model, 50 readings recorded and 12 findings that only propose (`docs/progress/m4-7-3-three-more-kinds.md`); no file records the memory or the megabytes with them. The inspections' are the first steps that store bytes: 200 pictures of about 8,000 to 16,000 bytes each. The round of the three more kinds stores 50 more, of about 8,000 to 16,000 bytes each.

Found on 2026-11-27, on the plan the project was on that day: the first `release` ran to its end, `app` serves, and the volume is 5 GB, against the megabytes that file records.

**When something goes wrong:**

- A `release` that fails is run again by Railway, up to ten times by default. So the failure to read is the first one in its log.
- If `release` cannot connect as the owner, its log says `waiting for the database` with a refused password. The roles were made with other passwords. Remove `db`'s volume, set the three passwords and deploy `db` again (see 9).
- If every request to `app` still answers 400 after its second deploy, `HA_PUBLIC_HOSTS` does not hold the address as the browser's bar shows it. Found on 2026-11-27: Railway's edge hands the address on to the app as `Host`, unchanged. With the two variables typed out, the page, the health check and a sign-in were answered.
- If `app`'s log ends in `HA_PUBLIC_ORIGINS holds an item that is not an origin`, that variable is not `https://` and the address, in lower case, with nothing after it. Found on 2026-11-27: Railway started the app eleven times in a minute, each with the same traceback of some fifty lines, of which the last is the one to read; no value is in it. The earlier deployment went on answering meanwhile.
- If the sign-in page does not come while `app`'s log shows it listening on 8080, look first at the address's target port, which must be `8080`.
- If `app`'s log says `wait_for_migrations: waiting` and then gives up, `release` has not migrated: read `release`'s log first.

## 7. How to see that it worked

1. The address shows the sign-in page.
2. `admin@example.com` signs in with the staff password.
3. 50 associations are listed.
4. Open Taylor Homeowners Association. It is `assoc-001`, the association with two closed months, January and February 2025, and with the invoice that waits in the inbox. The list is in order of name, so it is not the first row. A made-up association's name is not a person's name.
5. Its trial balance for February 2025 opens.
6. Its documents page lists six documents: the five it listed and "Standards for the Upkeep of Homes of Taylor Homeowners Association", which line 22 tells of.
7. Its packets list at least one packet of February 2025. The demo's own is made by the manager the made-up company gives that association. It is version 1, or the next version where a visitor had made a packet of that month before.
8. Open Boone Townhomes. It is `assoc-002`, the association whose whole fiscal year 2025 is closed. Its trial balance for December 2025 opens.
9. **Lender questionnaires** in the side navigation opens on the questionnaires that are not finished, and lists three while none is finished; one a visitor has finalized stands under "All". The first is the one from Tessway Mortgage for Boone Townhomes, New: it is the one to return first, with "Mar 26, 2025" under the day it was received and the amber mark "Overdue", since that day is long past, and opened it shows "Return by" and "Lender's contact" under its head, with the made-up contact Marlow Quince, an address at `example.com` and a phone number, as text. After it stand the two from Larkmoor Home Loans, each with "No day given". The one for Taylor Homeowners Association is To decide, or what a visitor has since made of it, and opens with five answers and figures as of Feb 28, 2025. The one for Boone Townhomes is New. What this line says of the third questionnaire came with the due days (`docs/specs/w1-when-it-is-due.md`) and is to be checked after the first release that carries it.
10. **Board packets** of Taylor Homeowners Association and of Boone Townhomes each says "A drafted report waits for a decision." above its table, with a link to that draft, "Read the draft of January 2025" and "Read the draft of December 2025", while a visitor has not decided it; **Drafted reports** there shows the one draft, or what a visitor has since made of it. The table lists every closed month, the latest first: for Taylor Homeowners Association February 2025 with its packet and January 2025 with "No packet yet", and for Boone Townhomes the twelve months of 2025, each with "No packet yet" until a packet of it is made.
11. **Agents** lists twenty-eight runs: twenty-two of the Inspection agent, the photographs of lines 20 and 22, and then two of the board report agent, one of the lender questionnaire agent and three of the invoice agent.
12. **Work**, opened from the square of Taylor Homeowners Association on **Today**, holds twenty-eight proposals to decide, of which the queue shows 20 and says how many more there are, or fewer where a visitor has decided one. Each is named by what it proposes, and that name opens where it is decided: the invoice email in the inbox, the questionnaire, the drafted report of January 2025, and, for the twenty-five of lines 20 and 22, the photograph in its round or the violation.
13. Open Gallagher Townhomes. It is `assoc-003`, the association whose January 2025 waits at the close desk. Under **Close**, the card "January 2025, preparation 1" is To decide, with seven steps To decide and the buttons **Approve and close** and **Reject**, or what a visitor has since made of it: once a visitor has approved it the card is Closed, and February 2025 stands above it and waits for its bank statements.
14. **Vendors** in the side navigation, with **Show** at "Needs attention", lists at least three vendors, each with an amber mark that no later day takes away: Benjamin, Tucker and Moore with "No tax form on file", Chan-Mitchell with "License expired" and Collins, Johnson and Bryant with "Insurance expired", or what a visitor has since recorded for one of them. Under **Bills** of Taylor Homeowners Association the bill `INV-vendor-041-00001`, of Benjamin, Tucker and Moore, carries "No tax form on file" after the vendor's name. The mark warns and blocks nothing.
15. **Invoice inbox** in the side navigation opens on the emails that are not finished, and lists three while a visitor has done nothing with them: "Invoice DEMO-0001" twice, one To decide and one Needs a person, each with "Possible duplicate." under its subject and a link to the other, and "Invoice DEMO-0003", Needs a person, with no mark. An email that needs a person opens with the buttons **Record the bill by hand** and **Set aside**, and the first opens a form beside the email's text with every field empty. An email a visitor has finished reads Recorded by hand or Set aside and stands under "All". This line came with the inbox's next step (`docs/specs/i2-a-next-step-in-the-inbox.md`). The founder read it on the hosted copy on 2026-11-29, after the first release that carried it: the three emails, the two marks and the two buttons stood as it says.
16. **Bills** of Taylor Homeowners Association shows four figures, "Unpaid", "To approve", "To pay" and "Overdue". The demo's bills are dated early in 2025 and none has a due day recorded, so each is due 30 days after its invoice day: under the invoice day every row reads its due day and "Net 30, the default", every bill that waits carries the amber mark "Overdue", and the figure "Overdue" equals the figure "Unpaid". The list opens on the bills that wait, and the bill due first stands at its head: `INV-vendor-078-00001`, dated Feb 2, 2025 and due Mar 4, 2025. The mark warns and blocks nothing. This line came with the due days (`docs/specs/w1-when-it-is-due.md`) and is to be checked after the first release that carries it.
17. The foot of the side navigation reads "Morgan Ellery", the name of the staff member who signed in, or what a visitor has since called them. **Staff** in the side navigation lists ten people, nine by name and `readonly@example.com` with "No name set", while a visitor has changed none. The packet of Taylor Homeowners Association reads "by Dana Whitcombe" under **By** and on its cover. This line came with names and records (`docs/specs/n1-names-and-records.md`) and is to be checked after the first release that carries it.
18. Under **Board packets** of Taylor Homeowners Association, version 1 of February 2025 reads a day under **Given to the board**, with "By email, to The board of directors", and a day under **Ratified**, each recorded by Dana Whitcombe, and under the table a line says that the product sent nothing to the board. Its **Bank** page for February 2025 reads "Reviewed by Dana Whitcombe" for the operating account and "Not reviewed" for the reserve account, or what a visitor has since made of them. This line came with who checked and what was sent (`docs/specs/r1-who-checked-and-what-was-sent.md`) and is to be checked after the first release that carries it.
19. Under **Inspections** of Taylor Homeowners Association, **Rounds** lists three: the one walked in May 2025, with 50 photographs and none of them with a finding, and under it the one walked in March 2025 above the one walked in February 2025, each of those two with 100 photographs, 2 and 12 of them with a finding, or what a visitor has since recorded. A round opens on the photographs that are not finished, which lines 20 and 22 tell of, and a home's label there opens its picture: a drawing of the home's front that this project's code made, and no photograph of any place. **Violations** lists twelve that are open, each with a notice whose day to put it right by is long past and is marked as overdue, or what a visitor has since made of them; one opens to its rule, its sightings and its picture, and **Open letter** there shows the letter of its notice, which the product sent to nobody. This line came with inspections by hand (`docs/specs/m4-7-1-inspections.md`) and is to be checked after the first release that carries it.
20. As a manager, **Work** holds 19 proposed findings and 6 proposed closings beside the 11 proposals the demo held, 36 in all, of which the queue shows 20 and says how many more there are, and two lines of photographs that need a person, of Taylor Homeowners Association, 3 of the round of March and 1 of the round of May, or what a visitor has since decided. Under **Inspections** of that association the round of March opens on 10 homes: the 7 with a finding proposed and the 3 that need a person. One with a finding proposed opens to its picture, "Read by the Inspection agent", the kind, the rule's text, one sentence of what is seen, and **Approve**. A violation with a proposed closing shows its two pictures side by side. The **Agents** page has a fifth card, the Inspection agent's, and its runs are the 22 photographs the agent did not pass as clean, 10 of the round of March and 12 of the round of May. The agent read with a stand-in for the model, which calls nothing, and carried nothing out: a person decides each. This line came with the agent that reads the photographs (`docs/specs/m4-7-2-photograph-reading.md`) and is to be checked after the first release that carries it.
21. **Owner emails** in the side navigation has 12 beside it and opens on twelve emails to answer, or fewer where a visitor has finished one. Each row says under its sender whose record the address is on: an owner's, with the home or the number of homes, a person's who owns no home today, or "On no owner's record". With **Status** at "Replied" the list holds four, each a letter that cites a section of the documents of Taylor Homeowners Association, and at "Set aside" one, or more where a visitor has finished one; the product sent no letter to anyone. An email that is not finished opens with the buttons **Write a reply** and **Set aside**, and the reply's form will not cite a figure of an account in a letter to an address that is on no owner's record: for that email it offers no home and no figure. This line came with owners' emails (`docs/specs/m4-2-1-owner-emails.md`) and is to be checked after the first release that carries it.
22. Under **Inspections** of Taylor Homeowners Association, **Rules** shows six kinds. The last three, Weeds, Mildew and Mailbox, each cite a section of "Standards for the Upkeep of Homes of Taylor Homeowners Association", with the section's own text under it. The round walked in May 2025 holds one photograph of each of the homes 0101 to 0150, each drawn with a mailbox at the street. It opens on 12 homes that are not finished, the 11 with a finding proposed and the 1 that needs a person, or what a visitor has since decided. The 11 hold 12 proposed findings, 3 of weeds, 4 of mildew, 4 of a mailbox and 1 of the lawn: one photograph holds two, mildew and a leaning mailbox. Lines 11, 12 and 20 say what **Agents** and **Work** hold with them. The round of March says above its list, for each of Weeds, Mildew and Mailbox, how many of its photographs were read before the rule for that kind was recorded, and that they were not read against it. That is so: the agent read that round before the three rule lines were recorded, and nothing is read again. An association other than Taylor Homeowners Association whose owners keep their lots, 34 of the 50, shows its new rule lines under **Rules** and no new round: Weeds and Mailbox, and Mildew as well where the owners keep the outside walls. The agent read the round of May with a stand-in for the model, which calls nothing, and carried nothing out: a person decides each. This line came with three more kinds (`docs/specs/m4-7-3-three-more-kinds.md`) and is to be checked after the first release that carries it.

Lines 9 to 12 came with the two newer agents and with the Agents and Work pages, and are to be checked after the first release that carries them. Line 13 came with the close desk and is to be checked after the first release that carries it; on a laptop, on the image a host runs, it held on 2026-11-28 (`docs/progress/m4-agent-5.md`). Line 14 came with the vendors' records (`docs/specs/v2-vendor-records.md`) and is to be checked after the first release that carries it.

When sign-in answers that the address is locked, someone has tried it five times. Wait fifteen minutes, or sign in as `manager1@example.com`.

Found on 2026-11-27, when this list ended with its sixth line: all six held. Lines 7 and 8 came with the closed year and the packet, and are to be checked after the first release that carries them. Before the sign-in, the address was asked from a laptop as a visitor with no session:

- `GET /api/auth/csrf` answered 204 and set `csrftoken` with `Secure` and `SameSite=Lax`.
- `POST /api/auth/login` with the address as its origin and a made-up person answered 401, and with an origin listed nowhere 403 `csrf_failed`.
- `/` and `/signin` answered the page, with `X-Frame-Options: DENY`, `X-Robots-Tag: noindex, nofollow` and `Cache-Control: no-cache`. An asset answered with a year's `Cache-Control`.
- `/.env`, `/.git/config` and an asset that is not there answered 404. `/api/associations` and `/api/audit` answered 401. `POST /` answered 405 with `Allow: GET, HEAD`.

Whoever is given the staff password is told to enter made-up data only.

## 8. What a later push to `main` does

A service linked to the repository deploys when a commit is pushed to its branch. So after a push:

- `release` and `app` build again. `db` does not, when its watch paths hold.
- `release` waits for the database, migrates, and finds the demo there: it loads nothing.
- `app` waits for the migrations and then serves.

One release is not like the others: the first one that carries steps the copy does not hold. The demo began with twelve steps. It gained forty with its closed year and its packet (`docs/specs/h2-demo-year-and-packet.md`): the year 2025 of Boone Townhomes, month by month, and the packet of Taylor Homeowners Association. It gained one with its lender questionnaires and two with its drafted board reports, five commands each time. It gained four with its month at the close desk (`docs/specs/m4-5-1-close-desk.md`), 670 commands: January 2025 of Gallagher Townhomes is replayed, its budget for 2025 adopted, its two bank statements taken in and its close prepared, after which seven proposals wait under **Close** of that association for an accountant or the admin. It gained two with its vendors' records (`docs/specs/v2-vendor-records.md`), 695 commands: what is on file for each of the 122 vendors is written beside the world and recorded, a tax form, insurance certificates and licenses, with no taxpayer number among them. It gained two with its staff's names (`docs/specs/n1-names-and-records.md`), nine commands: the release migrates first, which gives a staff member's row its two columns for a name, and then a made-up name for each of the ten staff members but the read-only one is written beside the world and set, so that a page shows a person by name where it showed an email address. It gained two with its records of who checked and what was sent (`docs/specs/r1-who-checked-and-what-was-sent.md`), three commands, each as the manager the made-up company gives Taylor Homeowners Association: version 1 of its packet of February 2025 is recorded as given to the board, by email, and its review as ratified, each on the day that copy made the packet, and the reconciliation of its operating account for February 2025 is recorded as reviewed; the product sent nothing to anyone. It gained two with its inspections (`docs/specs/m4-7-1-inspections.md`), 370 commands, each as the system actor: the release migrates first, which makes the piece's ten tables, and then a rule line of each kind is written beside the world and recorded for every association, 135 in all, and for Taylor Homeowners Association two rounds of a hundred pictures each, sixteen findings, fifteen notices and two closings; every picture is a drawing this project's code makes as its command is carried out, and the product sent no letter to anyone. It gained one with the agent that reads the photographs (`docs/specs/m4-7-2-photograph-reading.md`), 118 calls: the release migrates first, which makes the piece's five tables, and then the Inspection agent reads the round of March of Taylor Homeowners Association with a stand-in for the model, which calls nothing, and code proposes closings: 98 readings, seven findings and six closings proposed, each waiting for a person, three photographs handed to one, and nothing carried out for the agent. It gained two with its owners' emails (`docs/specs/m4-2-1-owner-emails.md`), 22 commands, one for each line of the file the first of the two writes beside the world: the release migrates first, which makes the piece's three tables, and then seventeen emails that owners and residents of the made-up company are said to have written are taken in as the system actor, and, each as the manager the made-up company gives Taylor Homeowners Association, four of them are replied to, each with a letter that cites one section of that association's documents, and one is set aside; twelve are left for a person, no model is called, and the product sent no letter to anyone. It gained one with its second budget (`docs/specs/m3-4-where-the-assessments-go.md`), the step `seed_second_budget`, one command as the system actor: the made-up company's budget for 2026 is adopted for Boone Townhomes, whose year 2025 is closed, so that an owner of a home there reads the budgets of two years side by side, with the change on each line, on the page **Where the assessments go** of the owner's portal; a budget posts nothing into any books, and no month of 2026 is closed. It gained four with three more kinds of rule for its inspections (`docs/specs/m4-7-3-three-more-kinds.md`), 243 calls: the release migrates first, which changes seven checks of the inspections' tables and no row, and then `build_upkeep` writes the world's two second files beside the world, `documents-2.jsonl` and `inspections-2.jsonl`, and fails unless each is the pinned one; `load_documents --file documents-2.jsonl` records "Standards for the Upkeep of Homes of" each association, as the system actor, for the 35 associations whose owners keep their lots; `load_inspections --file inspections-2.jsonl` records, as the system actor, a rule line for weeds and one for mailboxes for each of them and one for mildew for the 25 whose owners keep the outside walls, 95 lines, and one more round of Taylor Homeowners Association, walked on 2025-05-12, with 50 photographs, of its homes 0101 to 0150, each a drawing of the second version, which shows a mailbox at the street; and `seed_photograph_readings --association assoc-001 --file inspections-2.jsonl` has the Inspection agent read that round with a stand-in for the model, which calls nothing, against the six rules in force, and then has code propose closings: 50 readings, 38 photographs with nothing found, 11 with a finding proposed and one handed to a person, and twelve findings proposed, 3 of weeds, 4 of mildew, 4 of a mailbox and 1 of the lawn, each waiting for a person; one photograph holds two of them, mildew and a leaning mailbox, no closing is proposed, and nothing is carried out for the agent. It gained one with the agent that drafts replies to owners' emails (`docs/specs/m4-2-2-owner-reply-agent.md`): the Owner reply agent drafts, with a stand-in for the model that knows what each email of the world's file asks, a reply to the world's own owners' emails that are not finished. By the code and the world's files that step leaves 19 audit entries at a first load, one for the agent, eight for the proposals and ten for the drafts, and none at a later one: ten drafts, eight that wait as a proposal for a person to finalize, the five questions on a fact that the world did not reply to, the question on what is owed, the question on a payment and the email of the owner of two homes, whose draft answers its fact and leaves what is owed open, and two that need a person, the broken light and the complaint; the two emails from an address on no owner's record of a home are passed over and stay new, and nothing is carried out for the agent. Each of those numbers is to be checked after the first release that carries the step. It gained one with the questions an owner asks (`docs/specs/m4-3-homeowner-assistant.md`), the step `seed_owner_questions`, 22 audit entries by the code and by a load on a laptop: the release migrates first, which makes three tables, and gives the staff's names one reserved word more, the name of the homeowner assistant, which it takes away from a staff member who bears it; then one owner of one home of Taylor Homeowners Association is invited by the manager the made-up company gives that association and gets a login, with a password that is kept and printed nowhere, and asks six questions, which code that stands in for the model reads: three answers, on what is owed, on the last payment and on pets, wait as proposals for a person, one, on the roof, is approved by that manager, one question has that manager's reply, and one needs a person. A visitor who wants to be that owner invites them again from the home's page. Such a release finds the steps the copy holds and executes the others, once. Its log ends `load_demo: all 78 steps ran`, with the audit entries the company gained, and `release: done`. The earlier `app` keeps serving meanwhile, and nothing is taken away from what the demo held; at the first release that carries the three more kinds some pages of the earlier `app` fail for that while, which the next paragraph tells of. Every later release issues the forty again as replays, which load nothing, and so the 695 of the vendors' records, whatever a visitor has recorded for a vendor since, and the nine of the staff's names, whatever a visitor has called a staff member since: a name a visitor changed, removed or gave stays. It issues the 370 of the inspections again as replays too, which load nothing, whatever a visitor has found, written or closed at a home since, and no picture is drawn again. It runs the agent's step again, which reads no photograph a second time and proposes nothing in the place of what a visitor approved or rejected, whatever a visitor has marked or started since; it may propose a closing that a visitor's own finding has made possible. It issues the 17 owners' emails again as replays, which load nothing, and sends nothing for a reply or a setting aside its own row holds, nor for an email a visitor has replied to or set aside, nor for a reply that cites a section an amendment a visitor recorded has replaced, which leaves that email for a person: what a visitor made stays, and the load prints a line that begins `passed over:` for each line it left. It looks for a budget of 2026 of Boone Townhomes and, where one stands, the demo's own or one a visitor adopted, sends nothing: a fiscal year has one budget, and a budget is never changed. It issues the 181 of the two second files again as replays, which load nothing, and no picture is drawn again, and it runs the agent's step for the round of May again, which reads no photograph a second time, on a copy a visitor has used too; what it does where a visitor's row stood in a step's way is told of below. It runs the Owner reply agent's step again, which drafts no reply a second time, whatever a visitor has done with a draft's proposal, and none to an email a visitor has replied to, set aside or taken in; where an amendment a visitor recorded has replaced the section a question's answer stood in before the step first ran, that question is left open and its email needs a person. It runs the step of the owner's questions again, which asks, reads, approves and replies to nothing a second time, whatever a visitor has done with them; where a visitor has shut that owner's login, or a call is refused, it prints one line that begins `owners' questions:` and leaves the rest. It sends nothing for the three records while a delivery of that packet, a ratification of it and a review of that reconciliation are there, the demo's own or a visitor's, nor a review once a visitor has reconciled that account again. It issues that month's replay again in the same way and prepares nothing while a step of the close still waits or once the month is closed; where a visitor has rejected the steps that waited, it prepares the steps still needed again, once, with new proposals. `docs/progress/h2-demo.md` records how long that load took on a laptop and how many entries it gained there; how long it takes on Railway is to be checked at that release. The same load, tried on a laptop on the image a host runs, is in that file too.

The first release that carries the three more kinds differs in one thing more. The earlier `app` serves while the release job loads the new rows, and the earlier code types a kind to three names. So from the load of the rule lines until the new `app` is healthy, and for as long as a deploy fails after it, the Inspections pages of the 35 associations that gained a rule line fail on the earlier code. And from the agent's reading of the new round, the last of the four steps, the **Agents** page fails on the earlier code as well, for the whole company: that code places a proposed finding by one of three kinds. Nothing is lost or falsified by it. How long that is on Railway is to be checked at that release.

A copy a visitor used before the four steps of the three more kinds first ran can hold a row that stands in a step's way. The load then passes the world's line over, with what rests on it, says so and ends well. Where a round of Taylor Homeowners Association stands on 2025-05-12, the load passes the world's round and its photographs over, the agent's step finds no round in the load's report, reads nothing and says so, and the documents and the rule lines are loaded. A visitor then sees the rule lines of the three new kinds under **Rules** and no round of the world's for May: the round a person started stands on that day, and the agent reads no round a person started. Where a document of Taylor Homeowners Association stands under the standards' title, that document and its rule lines are passed over, the round and its photographs are loaded, and the agent reads them against the rules in force, which then hold none of the new kinds. A visitor then sees the round of May, and under **Rules** no rule line of the world's for Weeds, Mildew or Mailbox. A document of another association under its standards' title is passed over the same way, with its rule lines. Each of the four steps ends well in both, the first time and every time after, and a load prints a line that begins `passed over:` for each line it left. A refused call frees its key, so each later release sends the document's or the round's command again, is refused again and leaves one more refused entry in that copy's Audit log; nothing that rests on the line is sent. The last line of `load_demo` counts those refusals among the audit entries the company gained, and says after the count that lines were passed over. Such a copy never gains the part that was passed over: the whole of what came with the three more kinds comes only with a copy started afresh (see 9).

When a push carries a migration and `app`'s deploy fails because the migration was not applied in time, deploy `app` again once `release`'s log shows it applied. Until then the earlier `app` keeps serving, since Railway makes an earlier deployment inactive only once the new one is healthy. Found on 2026-11-27, for a deploy whose app never started: the earlier deployment went on answering. For one that starts and then fails its health check it is to be checked the first time it happens.

A push that carries a migration is migrated while the earlier `app` is still serving. For that while the old code runs on the new schema.

The three more kinds are not rolled back by a revert of their merge alone, once their steps have run. The code before them types a kind to three names, so on a copy that holds a row of a new kind the Inspections pages of the associations that gained a rule line would fail, and so would the **Agents** page of the whole company, which lists the findings the agent proposed of the new kinds. The rollback is one of two, the founder's choice at the time: revert the merge and start the hosted copy afresh (see 9), which loses what visitors typed; or repair forward, with the six names kept. Their migration, the inspections' third, which changes seven checks and no row, is not taken back on a hosted copy.

Every push to `main` deploys. There is no second, staging copy.

## 9. Starting afresh

Starting afresh means removing `db`'s volume. It loses everything in the hosted copy: every sign-in, and whatever a visitor typed.

The order:

1. Remove `db`'s volume, and attach a new one at the same mount path, `/var/lib/postgresql`.
2. Deploy `db` again. It makes the roles from the three passwords it has then.
3. Deploy `release` again. Its log ends with the demo loaded.

`app` is not deployed again. It answers errors until `release` has migrated, and then serves the new copy, with everyone signed out.

To be checked when it is first done: how a volume is removed; whether a new one can be attached at the same mount path while the old one waits out its 48 hours, since a deleted volume is only queued for deletion and is gone for good within 48 hours; and how a service is deployed again, for which the documentation read on 2026-11-27 names a **Redeploy** action in a deployment's menu.

When this is needed:

- After a change to the made-up world, to a template of its documents, or to the payload of a command the load issues. The load's commands are stored under their keys, and reloading one with another payload is refused.
- To change the demo's password.
- When a visitor signed in as the admin has changed something that makes the next `release` fail at the load. One example is letting agents record invoices by themselves, which the invoice step refuses to run under.
- With a revert of the merge of the three more kinds, once their steps have run (see 8).
- To gain what the steps of the three more kinds passed over, on a copy where a visitor's round or document stood in their way (see 8).

Until the copy is started afresh, the migrations have run and the app keeps serving what it has. A load that fails for one of these reasons fails again at each of the restart policy's repeats. Where the step that fails commits each command by itself, each repeat adds a refused entry to the demo's audit log, which a visitor can read.

## 10. Backups

Railway can back up a volume on a daily, weekly or monthly schedule. For made-up data this is optional: starting afresh brings the whole demo back. Turn it on for `db`'s volume if what visitors typed is worth keeping between deploys. Found on 2026-11-27: `db`'s panel has a Backups tab once the volume is attached. It was not opened, so what it offers is to be checked when a backup is first turned on.

## 11. Leaving

Nothing the product runs names Railway. The product is two plain images and ten variables:

| Image | Built from |
|---|---|
| The database | `db/Dockerfile` |
| The app and the release job | `Dockerfile` in the top folder |

| Variable | `db` | `release` | `app` |
|---|---|---|---|
| `POSTGRES_PASSWORD` | set | | |
| `HA_DB_OWNER_PASSWORD` | set | set | |
| `HA_DB_APP_PASSWORD` | set | set | set |
| `HA_DB_HOST` | | set | set |
| `HA_SECRET_KEY` | | set | set |
| `HA_STAFF_PASSWORD` | | set | |
| `HA_DEMO_DATA` | | set | |
| `PORT` | | | set |
| `HA_PUBLIC_HOSTS` | | | set |
| `HA_PUBLIC_ORIGINS` | | | set |

What another host needs is the same three services: a database with a volume at `/var/lib/postgresql`, a job that runs `python manage.py release` and exits, and the app, with a health check on `/api/auth/csrf`. `make check-prod` runs exactly those three on a laptop.

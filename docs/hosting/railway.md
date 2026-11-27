# Putting the demo on Railway

What a person does on Railway to run a hosted copy of the demo, step by step. The spec is `docs/specs/h1-demo-hosting.md` and the reasons are in `docs/decision-logs/0035`.

Nothing in this file has been tried on Railway. It was written on 2026-11-27 from what Railway's public documentation said on 2026-11-26 and 2026-11-27, as the spec lists it, and from nothing else. A field's name is the one the documentation gave it on 2026-11-27. Where the documentation does not say how something is done, or does not name a field or a place in the dashboard, this file says **to be checked**, with when, and does not guess. Whoever follows it for the first time writes down what they found at each of those marks.

This file holds no password, no key and no real address. `example.com` and `<name>.up.railway.app` stand for addresses.

## 1. What the hosted copy is

A demo, to show the product to the owner of a management firm. It holds the made-up management company that `make check` loads on a laptop: 50 made-up associations, with two closed months of one of them, three invoice emails and every association's governing documents.

- It holds made-up data only. It must never hold a real association's data, a real person's name, a real address or a real account number.
- It holds no API key. `ANTHROPIC_API_KEY` is never set on any of its services, and the app refuses to start if it is. The invoice inbox shows what the stand-in drafted, not a model.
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
- Each is at least 32 characters of letters and digits. One way to make one: `openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | cut -c1-40`.
- `HA_STAFF_PASSWORD` must pass the four password validators of `server/homeagent/settings.py`: not like the staff member's email, at least twelve characters, not a common password, and not digits alone. A long random value of letters and digits passes. One of digits alone does not.
- `HA_STAFF_PASSWORD` is set when the made-up staff are first loaded. Changing the variable later changes nobody's password. A new demo password means starting afresh (see 9).

## 4. The three services

One project on Railway, with three services, each from this repository and its `main` branch. Railway's documentation names a service's **Settings** tab and its **Variables** tab; a variable is added there with **New Variable**. Whether a change to a setting or a variable takes effect at once or only with a deploy is to be checked at the first deploy.

A service uses another service's variable as `${{service.NAME}}` and its own as `${{NAME}}`.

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

- With the Root Directory `/db`, Railway pulls only that folder and builds its `Dockerfile`: Postgres 18 with the product's two set-up files inside.
- All three passwords are set **before the first deploy**. The image creates the two roles once, on an empty volume, from the passwords it is given then. A password set or changed afterwards is not the role's password.
- How a volume is made and attached, and where its mount path is entered, are to be checked at the first deploy. The documentation read on 2026-11-27 speaks of the command palette, of a right-click on the project's canvas, and of being asked which service the volume is for.
- The watch paths are there so that a change elsewhere in the repository does not restart the database: a service with a volume is down for a short while each time it is deployed again. Watch paths are written from the repository's root. That a push which changes nothing under `/db` then makes no deployment of `db` is to be checked at the first deploy, and so is where in the service's settings the watch paths are entered.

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
- The start command is in the form of Railway's own example of one that needs a shell. A start command is run in place of the image's `ENTRYPOINT`, and the documentation does not say what becomes of the image's own command then. This form runs the job either way: a shell given `-c` passes over any further arguments. The exact label of the field in the service's settings is to be checked at the first deploy.
- The job waits for the database, migrates it as the owner role, loads the demo and exits with 0. Railway then shows the deployment as Completed.
- On Failure is the default restart policy, with ten restarts by default, so nothing may need to be chosen. Where in the service's settings the policy is shown is to be checked at the first deploy.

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
| Variable `HA_PUBLIC_HOSTS` | first `healthcheck.railway.app`; after the address exists, `${{RAILWAY_PUBLIC_DOMAIN}},healthcheck.railway.app` |
| Variable `HA_PUBLIC_ORIGINS` | first not set; after the address exists, `https://${{RAILWAY_PUBLIC_DOMAIN}}` |
| Public address | generated after the first deploy, with the target port `8080` |

- `app` is not given `HA_DB_OWNER_PASSWORD`, `HA_STAFF_PASSWORD` or `HA_DEMO_DATA`. Given the owner's password, it refuses to start.
- `PORT` is set by hand so that the port the app listens on, and Railway asks the health check on, is one known number.
- Railway asks the health check with the host name `healthcheck.railway.app`, which is why that name is among the hosts. It takes any 2xx answer as healthy and waits up to 300 seconds by default. The exact label of the health check's field in the service's settings is to be checked at the first deploy.
- The app's own command first waits, up to 240 seconds, until `release` has migrated the database, and only then serves.

Its address comes after its first deploy, as in Railway's own walkthrough, so the two variables that name the address are set in two steps:

1. **First deploy.** `HA_PUBLIC_HOSTS` is `healthcheck.railway.app` alone and `HA_PUBLIC_ORIGINS` is not set. The app starts and the health check is answered. Every visitor is refused with 400, since the app answers to no other name yet.
2. **The address.** In the service's Settings, under Networking and then Public Networking, choose **Generate Domain**. The address has the form `<name>.up.railway.app` and is served over HTTPS. Its target port must be `8080`: Railway sets it to the port it finds the deployed app listening on, and where it has not, it is set by hand with the edit icon next to the address.
3. **Second deploy.** Set `HA_PUBLIC_HOSTS` to `${{RAILWAY_PUBLIC_DOMAIN}},healthcheck.railway.app` and `HA_PUBLIC_ORIGINS` to `https://${{RAILWAY_PUBLIC_DOMAIN}}`, and deploy `app` again.

The two are not given those values before the address exists: an origin with no host stops the settings, and the app would not start. That a service names its own variable as `${{NAME}}`, and that `RAILWAY_PUBLIC_DOMAIN` is filled once the address exists, are to be checked at the first deploy. Whether an address can be generated before a first deploy is not in the documentation, and this order does not need it.

### `HA_HTTPS`

`HA_HTTPS` is not among the variables of `release` and `app`: the image sets it to `1`. With it the cookies are marked Secure, the app answers only to the names it was given, and a development secret, an API key and the testing switch are refused. It is never set to `0` on a host.

## 5. The service made on 2026-11-26

When the repository was first connected to Railway on 2026-11-26, the build failed and left one service behind. Either reuse it as `app`, with the fields of 4, or remove it. Nothing of the product depends on it.

## 6. Before a deploy, and the order of the first deploy

**Before any deploy**, run `make check-prod` on the laptop, on a checkout of the commit to be deployed whose `git status` shows nothing. The laptop builds its image from the working tree and Railway builds from the commit: a file that is not committed is in the first and not in the second, and `make check-prod` does not notice.

**The order of the first deploy:**

1. `db`, with its volume and its three passwords.
2. `release`. Its log ends with the demo loaded, in the lines `load_demo: all 12 steps ran` and `release: done`, and its status is then Completed.
3. `app`, in its two steps (see 4).

**What each service needs.** `docs/progress/h1-hosting.md` records what was measured on the laptop:

- The first `release` writes the whole made-up company and needs the memory that file records for it.
- `app` needs what that file records for the running app.
- `db`'s volume must hold the megabytes that file records for the database, with room to spare.

Whether the plan gives each service that much memory, and whether the plan's volume is large enough, are to be checked at the first deploy.

**When something goes wrong:**

- A `release` that fails is run again by Railway, up to ten times by default. So the failure to read is the first one in its log.
- If `release` cannot connect as the owner, its log says `waiting for the database` with a refused password. The roles were made with other passwords. Remove `db`'s volume, set the three passwords and deploy `db` again (see 9).
- If every request to `app` still answers 400 after its second deploy, the host name is not reaching the app as the address in the browser. Railway's edge adds `X-Forwarded-Host` to a request, and its documentation does not say in words that `Host` reaches the service unchanged. This is to be checked at the first deploy. If it does not, the settings need a change that this version does not make.
- If the sign-in page does not come while `app`'s log shows it listening on 8080, look first at the address's target port, which must be `8080`.
- If `app`'s log says `wait_for_migrations: waiting` and then gives up, `release` has not migrated: read `release`'s log first.

## 7. How to see that it worked

1. The address shows the sign-in page.
2. `admin@example.com` signs in with the staff password.
3. 50 associations are listed.
4. Open Taylor Homeowners Association. It is `assoc-001`, the one association with closed months. The list is in order of name, so it is not the first row. A made-up association's name is not a person's name.
5. Its trial balance for February 2025 opens.
6. Its documents page lists five documents.

When sign-in answers that the address is locked, someone has tried it five times. Wait fifteen minutes, or sign in as `manager1@example.com`.

Whoever is given the staff password is told to enter made-up data only.

## 8. What a later push to `main` does

A service linked to the repository deploys when a commit is pushed to its branch. So after a push:

- `release` and `app` build again. `db` does not, when its watch paths hold.
- `release` waits for the database, migrates, and finds the demo there: it loads nothing.
- `app` waits for the migrations and then serves.

When a push carries a migration and `app`'s deploy fails because the migration was not applied in time, deploy `app` again once `release`'s log shows it applied. Until then the earlier `app` keeps serving, since Railway makes an earlier deployment inactive only once the new one is healthy. That the earlier one does keep serving is to be checked the first time it happens.

A push that carries a migration is migrated while the earlier `app` is still serving. For that while the old code runs on the new schema.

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

Until the copy is started afresh, the migrations have run and the app keeps serving what it has. A load that fails for one of these reasons fails again at each of the restart policy's repeats. Where the step that fails commits each command by itself, each repeat adds a refused entry to the demo's audit log, which a visitor can read.

## 10. Backups

Railway can back up a volume on a daily, weekly or monthly schedule. For made-up data this is optional: starting afresh brings the whole demo back. Turn it on for `db`'s volume if what visitors typed is worth keeping between deploys. Where it is turned on is to be checked when it is first done.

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

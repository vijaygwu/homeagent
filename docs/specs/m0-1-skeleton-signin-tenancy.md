# M0 child 1: skeleton, sign-in and tenancy

Parent: `docs/specs/m0-foundations.md`. Read it first for the decisions, the verified facts (cited here as "fact n"), the shared conventions and the rules for the implementing agent.

## Context

Nothing can be built until the project runs, staff can sign in, and one management company's data is fenced from another's in the database. This child delivers exactly that, plus the test setup every later child reuses.

## Current State

The repository holds documents only. There is no code. This child creates every file it names.

## Proposed Change

### Containers

`docker-compose.yml` defines four services. All mount the repository at `/repo`.

| Service | Image | Runs | Gets these secrets |
|---|---|---|---|
| `db` | `postgres:18-alpine` | Postgres. Volume `dbdata` at `/var/lib/postgresql`. Mounts `db/init/00-roles.sh` into `/docker-entrypoint-initdb.d/` and `db/privileges.sql` at `/db/privileges.sql`. Health check: `pg_isready -h 127.0.0.1 -U homeagent_owner -d homeagent`, every 2 seconds. The TCP host matters: the image's temporary init-time server listens on a socket only, so the check keeps failing until the init script has finished. | superuser, owner and app passwords |
| `server` | built from `server/Dockerfile` | `uv run gunicorn homeagent.wsgi -b 0.0.0.0:8000`, working directory `/repo/server`. Health check: `GET /api/auth/csrf` returns 204. | app password, `HA_SECRET_KEY`, `HA_STAFF_PASSWORD` |
| `tools` | same build as `server`, Compose profile `tools` | One-off commands through `docker compose run --rm tools ...` | the same three, plus the owner password |
| `web` | built from `web/Dockerfile` | `sh -c "./ensure-deps.sh && npm run dev"`, working directory `/repo/web`. Health check: `GET /` returns 200, with a 120-second start period. | none |

Health checks for `server` and `web` use the language already in the image (`python -c` with `urllib`, `node -e` with `fetch`), since the slim images have no curl. Published ports are bound to `127.0.0.1` only.

- `server/Dockerfile`: `python:3.13-slim`, plus `postgresql-client` and uv. `uv sync --frozen` runs at build time, including the dev group, into `/opt/venv` (`UV_PROJECT_ENVIRONMENT=/opt/venv`), so the mounted source does not hide the packages. The image sets `UV_FROZEN=1` and `UV_NO_SYNC=1`, so `uv run` never re-locks or re-installs. The project is not packaged (`[tool.uv] package = false`).
- `web/Dockerfile`: `node:24-slim`, `npm ci`.
- Both lockfiles are committed. Create them with one-off containers, not host tools: `docker run --rm -v "$PWD/server:/app" -w /app ghcr.io/astral-sh/uv:python3.13-bookworm-slim uv lock` and `docker run --rm -v "$PWD/web:/app" -w /app node:24-slim npm install --package-lock-only`.
- gunicorn runs with `--reload`.
- Images and the `web_node_modules` volume can never go stale. `make up`, `make types` and `make test` run `make build` first. Every command in the `web` container starts with `web/ensure-deps.sh`, which runs `npm ci` only when `package-lock.json` differs from the copy it saved as `node_modules/.lock-stamp` after the last install. A one-off run therefore does not reinstall under a dev server that is already running. `node_modules` lives in the named volume `web_node_modules`, mounted at `/repo/web/node_modules`.
- Only `tools` receives `HA_DB_OWNER_PASSWORD`. The running server never holds the owner's credentials.
- `vite.config.ts`: `server: { host: true, allowedHosts: ["web"], proxy: { "/api": { target: "http://server:8000", changeOrigin: false } } }`.

`.env.example` holds development-only values for: `COMPOSE_PROJECT_NAME`, `HA_DB_PORT`, `HA_API_PORT`, `HA_WEB_PORT`, `HA_DB_SUPERUSER_PASSWORD`, `HA_DB_OWNER_PASSWORD`, `HA_DB_APP_PASSWORD`, `HA_SECRET_KEY`, `HA_STAFF_PASSWORD`. A second worktree changes the project name and the three ports.

### Makefile targets

`make up`, `make types` and `make test` each run `make build` first. Wherever a row below runs something in `web`, the real command is `docker compose run --rm web sh -c "./ensure-deps.sh && <command>"`.

| Target | Commands |
|---|---|
| `make build` | `docker compose --profile tools build` |
| `make up` | `docker compose up -d --build --wait db`; `docker compose run --rm tools uv run manage.py migrate --database owner`; `docker compose up -d --build --wait server web` |
| `make down` | `docker compose down` |
| `make reset` | `docker compose down -v` |
| `make types` | `docker compose run --rm server uv run manage.py export_openapi_schema --api homeagent.api.api --sorted --indent 2 --output /repo/web/openapi.json`; `docker compose run --rm web npx openapi-typescript openapi.json -o src/api/schema.d.ts` |
| `make test` | `docker compose up -d --wait db`; `docker compose run --rm tools /repo/scripts/test_db.sh`; `docker compose run --rm -e HA_DB_NAME=homeagent_test -e HA_TESTING=1 tools sh -c "uv run ruff check . && uv run ruff format --check . && uv run mypy . && uv run pytest"`; `docker compose run --rm web sh -c "npx biome check . && npx tsc --noEmit && npx vitest run"` |
| `make check` | `make types`; `git ls-files --error-unmatch web/openapi.json web/src/api/schema.d.ts`; `git diff --exit-code -- web/openapi.json web/src/api/schema.d.ts`; `make test` |

The two generated files are committed. Freshness is judged against the committed copies: after `make types` regenerates them, they must be tracked and show no difference.

### Settings

`server/homeagent/settings.py` reads the environment:

- `DATABASES["default"]`: role `homeagent_app`, host `db`, name from `HA_DB_NAME` (default `homeagent`), `ATOMIC_REQUESTS = True` (fact 1).
- `DATABASES["owner"]`: role `homeagent_owner`, same host and name, `ATOMIC_REQUESTS = False`. It is defined only when `HA_DB_OWNER_PASSWORD` is set.
- `DEBUG = False`. `TESTING = os.environ.get("HA_TESTING") == "1"`; nothing reads it until child 2.
- `ALLOWED_HOSTS = ["localhost", "127.0.0.1", "server", "web"]`. `CSRF_TRUSTED_ORIGINS` lists `http://localhost:<HA_WEB_PORT>` and `http://web:5173`.
- `SESSION_COOKIE_SECURE` and `CSRF_COOKIE_SECURE` are False, because M0 has no TLS. `SESSION_COOKIE_HTTPONLY = True`, `SESSION_COOKIE_SAMESITE = "Lax"`, `SESSION_COOKIE_AGE = 43200`. `CSRF_COOKIE_HTTPONLY = False`, so the screens can read the token (fact 9).
- `DATA_UPLOAD_MAX_MEMORY_SIZE = 65536`.
- `AUTH_USER_MODEL = "accounts.StaffUser"`. `PASSWORD_HASHERS` lists Argon2 first. Django's four default password validators are on, with minimum length 12.
- `INSTALLED_APPS`: `django.contrib.auth`, `django.contrib.contenttypes`, `django.contrib.sessions`, `ninja`, `axes`, `accounts`, `tenancy`. `ninja` must be listed, or its `export_openapi_schema` command is not found.
- `MIDDLEWARE`: Security, Session, Common, CsrfView, Authentication. No axes middleware (fact 8).
- `AUTHENTICATION_BACKENDS = ["axes.backends.AxesStandaloneBackend", "accounts.backends.StaffBackend"]`.
- `AXES_FAILURE_LIMIT = 5`, `AXES_COOLOFF_TIME = timedelta(minutes=15)`, `AXES_LOCKOUT_PARAMETERS = ["username"]`, `AXES_RESET_ON_SUCCESS = True`, `AXES_USERNAME_FORM_FIELD = "username"`, `SILENCED_SYSTEM_CHECKS = ["axes.W002", "axes.W006"]`.
- `CSRF_FAILURE_VIEW = "accounts.views.csrf_failure"`, which returns 403 `{"error": "csrf_failed"}`.

### Database roles and privileges

`db/init/00-roles.sh` runs once, as the image's superuser, when the volume is created:

1. `CREATE ROLE homeagent_owner LOGIN NOSUPERUSER NOBYPASSRLS CREATEDB PASSWORD <HA_DB_OWNER_PASSWORD>`.
2. `CREATE ROLE homeagent_app LOGIN NOSUPERUSER NOBYPASSRLS PASSWORD <HA_DB_APP_PASSWORD>`.
3. `CREATE DATABASE homeagent OWNER homeagent_owner`.
4. Apply `/db/privileges.sql` to `homeagent`.

`db/privileges.sql`:

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE homeagent_owner IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO homeagent_app;
ALTER DEFAULT PRIVILEGES FOR ROLE homeagent_owner IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO homeagent_app;
```

It is applied before any migration, so Django's own tables are covered too. Migrations always run with `--database owner`.

### The company fence

**Fenced tables.** Every table with a `company_id` column, plus `company` itself. `tenancy/rls.py: enable_rls(table, column="company_id", force=True)` returns the migration operations and is called from the migration that creates the table:

```sql
ALTER TABLE <t> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <t> FORCE ROW LEVEL SECURITY;          -- omitted when force=False
CREATE POLICY tenant_isolation ON <t>
  USING      (<column> = NULLIF(current_setting('app.company_id', true), '')::uuid)
  WITH CHECK (<column> = NULLIF(current_setting('app.company_id', true), '')::uuid);
```

`company` uses `column="id"`. `staff_user` uses `force=False` and is the only table that does: `tenancy/rls.py: RLS_NOT_FORCED = {"staff_user"}`. Sign-in must find a user by email before the company is known, and it does so through one owner-owned function, which the owner's bypass makes possible (fact 6):

```sql
CREATE FUNCTION staff_lookup(p_email text) RETURNS TABLE (id uuid, company_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_temp AS
$$ SELECT id, company_id FROM staff_user WHERE email = lower(p_email) AND is_active $$;
REVOKE ALL ON FUNCTION staff_lookup(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION staff_lookup(text) TO homeagent_app;
```

**Same-company references.** Every foreign key from one table with a `company_id` column to another is backed by a composite constraint (fact 7), created with `tenancy/rls.py: same_company_fk(child, column, parent)`:

```sql
-- company_unique(parent), in the migration that creates the parent:
ALTER TABLE <parent> ADD CONSTRAINT <parent>_company_id_uniq UNIQUE (company_id, id);
-- same_company_fk(child, column, parent), in the migration that creates the child:
ALTER TABLE <child> ADD CONSTRAINT <child>_<column>_same_company
  FOREIGN KEY (company_id, <column>) REFERENCES <parent> (company_id, id);
```

Both helpers, and `enable_rls`, return `RunSQL` operations with reverse SQL. `company_unique` is called for `association`, `unit`, `person` and `staff_user`.

In this child that means: `unit.association_id`; `ownership.unit_id` and `.person_id`; `residency.unit_id` and `.person_id`; `board_seat.association_id` and `.person_id`; `staff_assignment.association_id` and `.staff_user_id`. References to `company` itself stay ordinary foreign keys.

**Setting the company.** `tenancy/context.py: set_company(company_id | None, using="default")` runs `SELECT set_config('app.company_id', <id or ''>, true)` on that alias and raises `RuntimeError` unless that connection's `in_atomic_block` is true. No middleware calls it (fact 2). The callers in this child:

1. `accounts.auth.StaffSessionAuth`, the auth class on every signed-in endpoint.
2. `POST /auth/login`, with `None`, on entry.
3. `accounts.backends.StaffBackend.authenticate`, after `staff_lookup` finds a user.
4. The two bootstrap commands.
5. Test fixtures.

Code that queries a fenced table without one of these sees zero rows.

### Tables

Every table has `id uuid primary key` with `db_default=UUID7()` (fact 4) and `created_at timestamptz not null` with `db_default=Now()`. Table names are set with `db_table`. Other rules for turning the listing below into models:

- `Company` and `StaffUser` live in the `accounts` app. Every other model lives in `tenancy`, whose `0001_initial` depends on `accounts.0001_initial`. This avoids a circular migration dependency.
- Every default shown is a `db_default`. Every foreign key is `on_delete=PROTECT`.
- Constraints are named `<table>_<what>`, for example `association_company_name_uniq`.
- `staff_user.email` is lowercased by the code that writes it and guarded by `CHECK (email = lower(email))`.

```
company           name text not null
staff_user        company_id fk, email text not null (stored lowercase, unique across all companies),
                  password text, role text check in ('admin','manager','accountant','read_only'),
                  is_active bool default true, last_login timestamptz null
association       company_id fk, name text, kind text check in ('hoa','condo','townhome'),
                  state char(2) check (state ~ '^[A-Z]{2}$'),
                  fiscal_year_start_month smallint check between 1 and 12 default 1,
                  unique (company_id, name)
unit              company_id fk, association_id fk, label text, street text, city text,
                  postal_code text, unique (association_id, label)
person            company_id fk, full_name text, email text null, phone text null
ownership         company_id fk, unit_id fk, person_id fk, start_date date,
                  end_date date null, check (end_date is null or end_date > start_date)
residency         same columns and check as ownership
board_seat        company_id fk, association_id fk, person_id fk,
                  title text check in ('president','vice_president','treasurer','secretary','director'),
                  start_date date, end_date date null,
                  unique (association_id, person_id) where end_date is null
vendor            company_id fk, name text, trade text check in (the 12 trades below),
                  email text null, phone text null, is_active bool default true,
                  unique (company_id, name)
staff_assignment  company_id fk, association_id fk, staff_user_id fk,
                  unique (association_id, staff_user_id)
```

Trades: `landscaping, pool, roofing, plumbing, electrical, hvac, painting, paving, pest_control, janitorial, tree_service, general_handyman`.

`StaffUser` extends `AbstractBaseUser` with `USERNAME_FIELD = "email"`. It has no permissions mixin, and its manager is a plain `BaseUserManager` with no create methods, because only `accounts/bootstrap.py` creates users.

### Sign-in

`accounts.backends.StaffBackend`:

- `authenticate(request, username=None, password=None, **kwargs)`: call `staff_lookup(username)`. No row: hash the given password against a throwaway user so timing matches, return `None`. Otherwise `set_company(company_id)`, load the user by id, and return it if `check_password` passes.
- `get_user(user_id)`: `StaffUser.objects.filter(pk=user_id).first()`.

`POST /auth/login`, in this order:

1. `set_company(None)`.
2. `email = body.email.strip().lower()`. Without this, a differently capitalized address would get its own lockout counter.
3. `user = authenticate(request, username=email, password=body.password)`.
4. If `getattr(request, "axes_locked_out", False)`: return 403 `{"error": "locked"}`.
5. If `user is None`: return 401 `{"error": "invalid_credentials"}`.
6. `login(request, user)`, then `request.session["company_id"] = str(user.company_id)`. Return 200.

The endpoint has no auth class, so it is wrapped with `csrf_protect` through `ninja.decorators.decorate_view`. `GET /auth/csrf` is wrapped with `ensure_csrf_cookie`.

`accounts.auth.StaffSessionAuth` subclasses `ninja.security.APIKeyCookie` with `param_name = "sessionid"` and CSRF checking left on. Its `authenticate(request, key)`:

1. `company_id = request.session.get("company_id")`. Missing: return `None`.
2. `set_company(company_id)`.
3. Only now read `request.user`. Return it if it is authenticated, active, and `str(user.company_id) == company_id`. Otherwise return `None`.

Returning `None` gives Ninja's default 401. Reading `request.user` before step 2 would load an anonymous user for the whole request.

**Bootstrap commands.** Staff users and companies are created only by these. Their logic lives in two functions in `accounts/bootstrap.py`, which fixtures and child 3's loader also call:

- `create_company(name, admin_email, password, company_id=None) -> tuple[UUID, UUID]` returns `(company_id, admin_user_id)`.
- `create_staff(company_id, email, role, password) -> UUID` returns the new staff user's id.
- Both must be called inside a transaction, call `set_company` themselves, lowercase the email, run `validate_password`, and raise `BootstrapError(reason)` for a password that fails validation or an email already in use. An email used by another company is invisible through the fence, so the check is the insert itself: catch the unique-constraint violation inside a nested `transaction.atomic()` and raise `BootstrapError("email already in use")`.

The management commands wrap them:

- `manage.py bootstrap_company --name <n> --admin-email <e> [--company-id <uuid>]`: mint the id with `SELECT uuidv7()` unless given, `set_company`, insert the company and its first admin. Prints the company id.
- `manage.py create_staff --company <id> --email <e> --role <r>`.
- Both commands run in one `transaction.atomic()` and read the password from `HA_STAFF_PASSWORD` or a prompt. On `BootstrapError` they raise Django's `CommandError` with the reason, which prints it and exits 1 with nothing written.

### API (JSON, all under `/api`)

`homeagent/api.py` defines `api = NinjaAPI(docs_url=None, openapi_url=None)` mounted at `/api`. The schema is exported by the management command only; nothing serves it or a docs page over HTTP.

| Method and path | Auth | Success | Errors |
|---|---|---|---|
| `GET /auth/csrf` | none | 204, sets `csrftoken` | none |
| `POST /auth/login` | none, CSRF required | 200 `{id, email, role, company: {id, name}}` | 401 `invalid_credentials`, 403 `locked`, 403 `csrf_failed`, 422 for a missing field |
| `POST /auth/logout` | staff session | 204, session ended | 401, 403 |
| `GET /me` | staff session | 200, same body as login | 401 |
| `GET /associations?cursor=&limit=` | staff session | 200 `{items, next_cursor}` | 401, 422 |

- `limit` is an integer from 1 to 200, default 50. Outside that range is 422.
- Associations are sorted by `name` then `id`. The query fetches `limit + 1` rows; `next_cursor` is null unless the extra row exists.
- A cursor is the unpadded base64url encoding of the JSON array `[name, id]` of the last row returned, written with compact separators. An empty `cursor=` is treated as absent. A cursor that does not decode, or decodes to anything but a two-item array of the right types, is 422.
- Error bodies: the three named errors of sign-in (`invalid_credentials`, `locked`, `csrf_failed`) use `{"error": "<code>"}`. Every other error (401, 422, the 403 from the session auth class's CSRF check) keeps Ninja's default `{"detail": ...}` body.
- `unit_count` is the number of `unit` rows for the association.
- All four staff roles may call every `GET`.

Example:

```
POST /api/auth/login   {"email": "Admin@Example.com ", "password": "<password>"}
200  {"id": "0196...", "email": "admin@example.com", "role": "admin",
      "company": {"id": "0196...", "name": "Acme Management"}}

GET /api/associations?limit=2
200  {"items": [{"id": "0196...", "name": "Abbott Townhomes", "kind": "townhome", "state": "TX", "unit_count": 84},
                {"id": "0196...", "name": "Baker Condominiums", "kind": "condo", "state": "FL", "unit_count": 212}],
      "next_cursor": "WyJCYWtlciBDb25kb21pbml1bXMiLCIwMTk2Li4uIl0"}
```

### Screens

- `src/api/client.ts` wraps openapi-fetch with `baseUrl: ""` (fact 18) and `credentials: "same-origin"`. Before every non-GET request it reads `csrftoken` from `document.cookie` and sends it as `X-CSRFToken`; it reads it each time because the token changes at login. A 401 clears the query cache and calls `window.location.assign("/signin")`, with two exceptions that do neither: the login call, and the startup `GET /api/me` call described next. The redirect is also skipped when the browser is already on `/signin`, so it can never loop.
- `App.tsx` calls `GET /api/auth/csrf` and then `GET /api/me` once on start. A 401 from that startup `/me` call navigates to `/signin` with the router, with no document reload; a 200 keeps the requested route. Routes: `/signin`, `/associations`; `/` redirects to `/associations`. A successful sign-in navigates to `/associations`.
- `vite.config.ts` limits Vitest to `include: ["src/**/*.test.{ts,tsx}"]`.
- `/signin`: email and password. Shows "Email or password is wrong" on 401 and "Too many attempts. Try again in 15 minutes." on 403 `locked`.
- `/associations`: table of name, kind, state, units. "Load more" while `next_cursor` is set. Loading, empty ("No associations yet") and error states.
- Every signed-in page has a header showing the user's email and a "Sign out" button. The button calls `POST /api/auth/logout` and then goes to `/signin`.

### Dependencies and tool configuration

These are the only packages this child may add. Versions are the newest that satisfy the parent's decisions, pinned by the lockfiles.

- Server: `django`, `django-ninja`, `psycopg[binary]`, `django-axes`, `argon2-cffi`, `gunicorn`. Dev group: `pytest`, `pytest-django`, `hypothesis`, `ruff`, `mypy`, `django-stubs`.
- Screens: `react`, `react-dom`, `react-router`, `@tanstack/react-query`, `openapi-fetch`. Dev: `vite`, `@vitejs/plugin-react`, `typescript`, `@types/react`, `@types/react-dom`, `openapi-typescript`, `vitest`, `jsdom`, `@testing-library/react`, `@testing-library/user-event`, `@biomejs/biome`.
- ruff: default rules plus import sorting (`I`). mypy: `strict = true` with the django-stubs plugin. TypeScript: `strict: true`. Biome: recommended rules, and it ignores `openapi.json` and `src/api/schema.d.ts` so formatting never fights the stale-file check.
- Vitest uses the `jsdom` environment and stubs `fetch` with `vi.fn`. No mock-server library.

### Test setup

- `scripts/test_db.sh`, run in `tools`: as `homeagent_owner`, `DROP DATABASE IF EXISTS homeagent_test`, `CREATE DATABASE homeagent_test`, apply `/repo/db/privileges.sql` to it, then `HA_DB_NAME=homeagent_test uv run manage.py migrate --database owner`.
- `server/conftest.py` overrides pytest-django's `django_db_setup` fixture to do nothing (fact 15). Tests run as `homeagent_app`, each in a rolled-back transaction.
- Tests that need the owner role use `@pytest.mark.django_db(databases=["default", "owner"])` and create what they need through the `owner` alias, after `set_config` there.
- No test uses `transaction=True`.
- Fixture `two_companies` calls `create_company` twice. For each company it then inserts, through the ORM: two associations; in each association one unit, one person, one ownership, one residency, one board seat and one staff assignment; and one vendor for the company. So each company has 2 associations, 2 units, 2 persons and 1 vendor. Child 1 has no action layer, so its fixtures write through the ORM; from child 2 on, fixtures use commands.
- Tests change `staff_user.is_active` and `role` directly through the ORM. M0 has no command for either.
- `test_real_commit_flow` is the one test here that commits (fact 3). It uses `django_db_blocker.unblock()` and no `django_db` mark, bootstraps two companies with emails `commit-<random hex>@example.com`, inserts one association for each through the ORM, and leaves its rows behind. It keeps using the ORM after child 2 lands. `scripts/test_db.sh` recreates the database on every run.

## Acceptance Criteria

Setup

- **C1-1.** On a fresh clone with Docker running and `.env` copied from `.env.example`, `make up` ends with `db`, `server` and `web` healthy, and `make check` exits 0.
- **C1-2.** `docker compose --profile tools config` shows `HA_DB_OWNER_PASSWORD` on `tools` and `db` only. With the variable unset, `settings.DATABASES` has no `owner` key.

Sign-in

- **C1-3.** A correct login returns 200 and a `sessionid` cookie with `HttpOnly` and `SameSite=Lax`. `GET /me` then returns the same body. After `POST /auth/logout`, `GET /me` returns 401.
- **C1-4.** For one email: wrong passwords on attempts 1 to 4 return 401; the fifth wrong attempt returns 403 `locked`; a sixth attempt with the right password returns 403 `locked`; the same attempt with the email in capitals and padded with spaces returns 403 `locked`.
- **C1-5.** For another email: two wrong attempts, one right, four wrong, one right. The last returns 200.
- **C1-6.** `POST /auth/login` without a CSRF token returns 403 `{"error": "csrf_failed"}` and creates no session. `POST /auth/logout` without `X-CSRFToken` returns 403.
- **C1-7.** A user whose `is_active` was set to false gets 401 on `GET /me` with a session created before the change.
- **C1-8.** `bootstrap_company` and `create_staff` reject an 8-character password and an email already in use, each with exit code 1 and no row written.

Company fence

- **C1-9.** As `homeagent_app` with `app.company_id` set to company A, a `SELECT` on each table listed under Tables returns only A's rows, including `staff_user` and `company`. With the setting empty, each returns zero rows.
- **C1-10.** A test lists every table that has a `company_id` column, plus `company`, and fails unless each has `relrowsecurity` and a policy named `tenant_isolation`, and unless `relforcerowsecurity` is true for each one not in `RLS_NOT_FORCED`.
- **C1-11.** A test lists every foreign key whose two tables both have a `company_id` column and fails unless a composite `(company_id, <column>)` constraint exists for it. Inserting a unit of company A that points at an association of company B fails, through the `owner` alias as well.
- **C1-12.** With `two_companies`, a staff user of A gets only A's two associations from `GET /associations`, and `GET /me` names company A.
- **C1-13.** `test_real_commit_flow` passes: with real commits, a signed-in user of A sees only A's association and a signed-in user of B only B's; a client with no session gets 401; and `SELECT current_setting('app.company_id', true)` on the test's connection is null or the empty string before the first request and after each one.

Lists

- **C1-14.** With 120 associations and `limit=50`, three requests following `next_cursor` return 50, 50 and 20 rows with no repeats, in name order, and the last `next_cursor` is null. `limit=0`, `limit=201` and `cursor=%%%` each return 422.

Screens and types

- **C1-15.** Vitest: the sign-in page shows the two messages above for 401 and 403; a 401 from `GET /associations` redirects to `/signin`; a 401 from the startup `/me` call renders sign-in with no call to `window.location.assign`; the client sends `X-CSRFToken` on a POST and re-reads the cookie after it changes; the associations page renders loading, empty, error and loaded states, and "Load more" appends the next page; "Sign out" calls the logout endpoint and goes to `/signin`.
- **C1-16.** With a response field added to `GET /associations` and committed without regenerating, `make check` exits non-zero at the `git diff` step. With either generated file untracked, it exits non-zero at the `git ls-files` step.

Tests and regressions

- **C1-17.** Each test named in the Testing Plan's Cards table states its card: `protects=<observable it protects>; fails_when=<wrong result it rejects>; no_claim=<what green does not prove; which fixtures or mocks stand in for what, or "none beyond protects">`.
- **C1-18.** No degradation of existing functionality: after this child merges, `make check` exits 0 on `main`.

## Testing Plan

| Layer | What | Count |
|---|---|---|
| Unit | Cursor encode and decode, `set_company` guard, settings with and without the owner password | +10 |
| Integration | Sign-in, lockout, CSRF, logout, deactivation, bootstrap commands, fence by raw SQL, fence metadata, composite constraints, association list and paging | +30 |
| Committing | `test_real_commit_flow` | +1 |
| Screen unit (Vitest) | C1-15 | +8 |

C1-1, C1-2 and C1-16 are not pytest tests. The agent runs the commands they name and reports each exit status and the relevant output line.

Cards:

| Test | protects | fails_when | no_claim |
|---|---|---|---|
| `test_rls_every_fenced_table` | every company table is fenced in the database | a fenced table lacks RLS, the policy, or FORCE where required | does not prove the policy expression is right; `test_cross_company_raw_sql` covers that |
| `test_same_company_fk_everywhere` | no row can reference another company's row | a qualifying foreign key has no composite constraint, or a cross-company insert succeeds | covers foreign keys present in the schema at test time |
| `test_cross_company_raw_sql` | company A's connection reads none of B's rows | any fenced table returns a row of B, or any row with the setting empty | two small companies from a fixture |
| `test_real_commit_flow` | the fence is set inside each request's own transaction | a signed-in request returns another company's rows or none of its own, or the setting is non-empty between requests | one happy path per company; not every endpoint |
| `test_login_lockout` | five failures lock the account, whatever the capitalization | attempt 6 with the right password returns 200, attempts 1 to 4 return anything but 401, or the capitalized variant is not locked | lockout is per email; does not prove the 15-minute expiry |
| `test_lockout_resets_on_success` | a successful sign-in clears the counter | the final right attempt in C1-5 is locked | none beyond protects |
| `test_login_requires_csrf` | sign-in cannot be driven cross-site | a login without a token returns anything but 403 `csrf_failed`, or a session exists afterward | uses the Django test client with CSRF checks enforced |
| `test_deactivated_session_rejected` | deactivation takes effect on existing sessions | `GET /me` returns 200 after `is_active` is false | the flag is changed through the ORM |
| `test_owner_password_not_in_server` | the running server cannot act as the owner | the `owner` alias exists without the variable | checks settings, not the Compose file; C1-2 covers that by command |
| `test_association_paging` | paging returns every row once, in order | a row repeats or is skipped, or the last cursor is not null | 120 rows only |

## Rollback Plan

Revert the merge commit of `m0-1-skeleton-signin-tenancy`. `make reset` discards the database volume.

## Effort Estimate

| Part | Human team | Coding agents |
|---|---|---|
| Compose, Dockerfiles, Makefile, settings, roles and privileges, test database script | 1 day | 1 hour |
| Tables, fence helpers, composite constraints, fence tests | 2 days | 2.5 hours |
| Sign-in backend, session auth class, lockout, CSRF, bootstrap commands, committing test | 1 day | 1 hour |
| Web skeleton, type generation, client, two pages, Vitest | 1 day | 1.5 hours |

## Files Reference

| File | Change |
|---|---|
| `Makefile`, `docker-compose.yml`, `.env.example` | New |
| `db/init/00-roles.sh`, `db/privileges.sql`, `scripts/test_db.sh` | New |
| `server/Dockerfile`, `server/pyproject.toml`, `server/uv.lock`, `server/.python-version`, `server/manage.py`, `server/conftest.py` | New |
| `server/homeagent/settings.py`, `urls.py`, `api.py`, `wsgi.py` | New |
| `server/tenancy/models.py`, `context.py`, `rls.py`, `api.py`, `migrations/0001_initial.py`, `tests/` | New |
| `server/accounts/models.py`, `backends.py`, `auth.py`, `bootstrap.py`, `views.py`, `api.py`, `migrations/0001_initial.py`, `management/commands/bootstrap_company.py`, `create_staff.py`, `tests/` | New |
| `docs/progress/m0.md` | New; one line per finished step, per `CLAUDE.md` |
| `web/Dockerfile`, `web/ensure-deps.sh`, `web/package.json`, `web/package-lock.json`, `web/index.html`, `vite.config.ts`, `tsconfig.json`, `biome.json`, `openapi.json`, `src/main.tsx`, `src/App.tsx`, `src/styles.css`, `src/api/schema.d.ts`, `src/api/client.ts`, `src/pages/SignIn.tsx`, `src/pages/Associations.tsx`, `src/**/*.test.tsx` | New |
| `CLAUDE.md` | Add the Makefile targets under the stack section |

## Out of Scope

See the parent. In addition, this child builds no commands, no audit log and no synthetic data.

## Related

- `docs/specs/m0-foundations.md`
- `docs/decision-logs/0004-company-fence.md`

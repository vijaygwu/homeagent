# M0 Foundations: parent spec

## Context

homeagent is agent-first management software for US community associations, sold to management companies. Every later milestone (ledger, workflows, portals, agents) needs four things that do not exist yet: staff sign-in, data fenced by management company, one audited path for every change, and a synthetic company to test against. That is milestone M0. It blocks the 2026-12-06 ledger target.

## How this spec is organized

M0 is three child specs, built in order by one agent. Each child is self-contained: it lists what already exists, what to build, its own acceptance criteria and its own tests. This parent holds only what all three share.

| Child | File | Branch | Depends on |
|---|---|---|---|
| 1 | `docs/specs/m0-1-skeleton-signin-tenancy.md` | `m0-1-skeleton-signin-tenancy` | nothing |
| 2 | `docs/specs/m0-2-actions-audit.md` | `m0-2-actions-audit` | child 1 merged |
| 3 | `docs/specs/m0-3-synthetic-world.md` | `m0-3-synthetic-world` | child 2 merged |

Child 2 needs the company, association and staff records from child 1. Child 3 loads its data through child 2's commands. Each child merges into `main` with `git merge --no-ff` only after its own `make check` exits 0, and the next child starts from that merge. A private remote, `vijaygwu/homeagent`, exists since 2026-11-23. M0 still merges locally and pushes afterward, without pull requests.

A child's acceptance criteria are numbered `C1-n`, `C2-n`, `C3-n`. A child is done when every one of its criteria passes. No criterion of one child depends on code from a later child.

How this fits `CLAUDE.md`:

- **Precondition.** Child 1 starts from a first commit on `main` holding the documents that exist today. If `main` has no commit, stop and ask the founder to make it.
- **One agent, branches, no worktrees.** `CLAUDE.md` asks for one worktree per agent. M0 has a single agent working in sequence, so it uses the three branches above in the main checkout.
- **Progress file.** The agent keeps `docs/progress/m0.md`, adding one line when each step of a child is finished.
- **Decision logs.** A choice the specs do not make, and that the agent was allowed to make, gets an entry in `docs/decision-logs/` in the same commit.
- **Action layer.** Design rule 1 takes effect when child 2 lands. Child 1 has no action layer, so its fixtures and bootstrap code write through the ORM. After child 2, four things still write outside commands, by design: the two bootstrap functions, Django's update of `last_login` at sign-in, session rows, and django-axes' own tables.
- **Dependencies.** Each child lists every package it may add. Anything else needs the founder's yes.
- **Evals before autonomy.** Design rule 3 is not enforced in M0. There are no agents and no evals yet, so `set_autonomy_level` can set `auto` freely. The gate arrives with the first product agent.

## Current State

Verified 2026-11-23 at the repository root:

- Files: `CLAUDE.md`, `.gitignore`, `docs/plans/2026-11-23-agent-first-hoa-platform.md`, `docs/decision-logs/0001` through `0005`, and this spec's four files.
- No code, no commits, no git remote. Branch `main`. (Since then: the first commit and the private remote `origin` were made later on 2026-11-23, and child 1 merged on 2026-11-24.)
- Installed on the host: Docker 29.9.3 with Compose 5.7.1, GNU Make 3.81, Node 24.13.0, uv 0.13.0. Nothing else is needed on the host, because every Python and Node command runs in a container.
- Docker Desktop must be running before `make up`.

## Decisions already made (do not reopen)

| Area | Decision |
|---|---|
| Server | Python 3.13, uv, Django 6.1, Django Ninja 1.8, psycopg 3, gunicorn. Django admin is not enabled. `DEBUG` is False in every M0 environment. |
| Database | Postgres 18 (`postgres:18-alpine`), data volume at `/var/lib/postgresql`. READ COMMITTED. Two fixed database names: `homeagent` and `homeagent_test`. |
| Screens | React 19, Vite 8, TypeScript 5.9, react-router, TanStack Query, openapi-fetch. Single-page app. One plain CSS file, no UI kit. |
| Shared types | The server exports its OpenAPI schema. `openapi-typescript` 7 generates `web/src/api/schema.d.ts`. |
| Sign-in | Email and password, Django sessions, Argon2, django-axes 9.1 lockout. |
| Lint and types | ruff, mypy with django-stubs, Biome, `tsc --noEmit`. |
| Tests | pytest, pytest-django, Hypothesis, Vitest, Playwright 1.65.1. |
| Deferred | No job queue. No hosting. No hosted test service. No agent credentials over HTTP. |

Reasons are in `docs/decision-logs/0003` through `0005`.

`CLAUDE.md` says shared paths need the founder's sign-off. During M0 the implementing agent creates them, because nothing exists yet.

## Facts verified by a prototype

A throwaway prototype ran these on 2026-11-23 with Django 6.1.3, django-ninja 1.8.0, django-axes 9.1.0, psycopg 3.3.9, pytest-django 4.14.0, Hypothesis 6.170.17, Faker 40.63.0, PostgreSQL 18.7, TypeScript 5.9.3, openapi-typescript 7.13.0 and openapi-fetch 0.17.0. The child specs rely on them. The prototype is in the sibling folder `../homeagent-spike/`. It is reference only: copy nothing from it without reading it against the child spec.

1. `ATOMIC_REQUESTS` is a per-database setting: `DATABASES["default"]["ATOMIC_REQUESTS"] = True`. A top-level setting is ignored.
2. The request transaction wraps the view only. `set_config('app.company_id', x, true)` made in middleware is gone before the view runs. Made inside a Ninja auth callable, it holds for the view.
3. The Django test client hides fact 2: inside a test's wrapping transaction the setting survives between requests. Only a test that really commits can catch a fence set too late.
4. `from django.db.models.functions import UUID7`; `models.UUIDField(primary_key=True, db_default=UUID7())` works. An unsaved object's `pk` is a truthy `DatabaseDefault`, not `None`.
5. `UniqueConstraint(fields=[...], nulls_distinct=False)` produces `NULLS NOT DISTINCT`.
6. A table owner is fenced by its own policy under `FORCE ROW LEVEL SECURITY` and bypasses it without `FORCE`.
7. A single-column foreign key accepts a row whose parent belongs to another company. A composite `(company_id, id)` constraint rejects it, for the owner role too, and lets a null child column through.
8. django-axes records nothing unless `AXES_USERNAME_FORM_FIELD = "username"` when the user model's `USERNAME_FIELD` is `email` and the code calls `authenticate(request, username=...)`. With it set, the fifth wrong attempt already reports locked. `axes.middleware.AxesMiddleware` must not be installed. The counter resets on success only because `login()` fires Django's signal.
9. `ninja.security.APIKeyCookie` checks CSRF by default and answers 403 `{"detail": "CSRF check Failed"}`. `ninja.decorators.decorate_view` works with `csrf_protect` and `ensure_csrf_cookie`. A `csrf_protect` failure returns Django's HTML page unless `CSRF_FAILURE_VIEW` is set. The `csrftoken` cookie is readable by JavaScript and changes at login.
10. Operations registered in a loop get distinct typed bodies only when every payload model class has a unique name. `request.resolver_match.url_name` is the view function's `__name__`.
11. A Ninja exception handler registered for `ninja.errors.ValidationError` can insert a row and return 422, and the row is committed.
12. A view that returns a 4xx or 5xx response without raising commits. Rows inserted inside a rolled-back nested `transaction.atomic()` are gone; rows inserted after it in the outer transaction stay.
13. Trigger errors surface as `django.db.utils.ProgrammingError`. An owner `TRUNCATE` in the same transaction as an insert fails earlier, on pending trigger events, and blocks if another connection holds a lock on the table.
14. `INSERT ... ON CONFLICT DO NOTHING` on a unique key: a second transaction waits for the first. If the first commits its row, the second inserts nothing. If the first deletes its row or rolls back, the second inserts.
15. pytest-django with `django_db_setup` overridden to do nothing runs tests as the app role with per-test rollback. `databases=["default", "owner"]` works; the owner alias cannot see the other alias's uncommitted rows. `transaction=True` tests cannot work, because the flush needs privileges the app role lacks. A test using `django_db_blocker.unblock()` can commit.
16. A Hypothesis example is isolated with `with transaction.atomic(): ...; transaction.set_rollback(True)`. The function-scoped-fixture health check fires only if the test asks for the `db` fixture by name.
17. Faker has `name`, `last_name`, `company`, `street_address`, `city` and `postcode_in_state("FL")` for `en_US`. Output was byte-identical across four runs with two hash seeds.
18. The exported OpenAPI paths start with `/api`, so openapi-fetch takes `baseUrl: ""`.
19. A minimal command path ran at 2.2 to 2.6 ms per command from the server container, about 50 to 55 seconds for 22,000. Replays ran at 0.5 to 0.6 ms.
20. `psql` client 17 works against server 18.

## Conventions shared by all three children

- Money is integer cents. Timestamps are `timestamptz`, written in JSON as ISO 8601 in UTC with six microsecond digits. Dates in JSON are `YYYY-MM-DD`.
- Every id is a UUID, written in JSON as a lowercase string.
- Every Python and Node command runs in a Compose service, never on the host. The one exception is the pair of one-off `docker run` commands in child 1 that create the lockfiles before any image can be built.
- A test's docstring states its card when the test is named in a child's "Cards" table. Vitest and Playwright tests state it in a comment above the test. Every other test has a one-line docstring saying what it protects.

## Known limits accepted for M0

These are deliberate and are revisited at launch readiness (M6):

- Lockout is per email, so anyone who knows an email can keep that account locked. There is no per-address throttle.
- The owner role can drop the audit triggers and the fence policies. Only migrations and tests use it.
- The audit log is append-only, not forgery-proof: the app role can insert an entry with any actor and time.
- Approving a proposal does not check whether the agent that proposed it is still active.
- Synthetic staff share one development password.
- Every staff role can read the whole audit log, including command payloads and rejected payloads.
- There is no rate limit on command requests. Bodies are capped at 64 kB.
- M0 runs on a developer's machine only.

## Rules for the implementing agent

1. Acceptance criteria are the `protects / fails_when / no_claim` profile of each test: the observable it protects, the wrong result it rejects, and what green does not prove. Never "make the tests pass".
2. Real code and real tests land in the same change; a placeholder, a stub assertion or a test deferred to a follow-up is not done.
3. Any change to a test, validator, CI step, timeout, tolerance, threshold, snapshot or suppression pragma is reported on its own line in your summary with its justification, before any other result.
4. A reported command names the command and its observed result (exit status, counts, the failing line); a command you did not run is not reported, and stderr is never silenced in a command you cite.
5. Your report is a claim until the parent re-executes it: say what you verified, what you reused, and what you could not check.
6. Follow `CLAUDE.md`. Do not choose a different framework, add a job queue, or add a dependency that a child spec does not name without stopping to ask. If a library does not behave as a spec states, stop and report the difference; do not work around it silently.

## Rollback Plan

Nothing is deployed and there is no real data. Each child is one `--no-ff` merge into `main`; to undo a child, revert its merge commit. `make reset` discards the database volume.

## Effort Estimate

| Child | Human team | Coding agents |
|---|---|---|
| 1 | 5 days | about 6 hours |
| 2 | 4.5 days | about 5.5 hours |
| 3 | 3.5 days | about 4.5 hours |

Total: about 13 working days for a human team, about 16 hours with coding agents. Each child file breaks its share down. These are estimates, not measurements.

## Out of Scope for all of M0

- The ledger and every money table.
- Sign-in for owners, residents, board members and vendors.
- Limiting a manager to assigned associations. Assignments are recorded only.
- Agent credentials and any HTTP path for agents.
- A job queue, hosting, and a hosted test service.
- A UI kit, the Django admin, single sign-on, two-factor sign-in, password reset by email.
- Commands that change a staff user's role or active flag.
- Sign-in events in the audit log. django-axes keeps its own record.
- Loading events into the database.
- Model calls of any kind.

## Related

- `docs/plans/2026-11-23-agent-first-hoa-platform.md`: the approved plan. This spec is its milestone M0.
- `docs/decision-logs/0002` through `0005`: the stack, framework, fence and deferral decisions.
- `CLAUDE.md`: design rules and how work is split.

# 0004: The company boundary is enforced in the database

Date: 2026-11-23
Decided by: founder, on the recommendation made during `/spec` for M0

## Decision

Data belonging to one management company is kept from another by Postgres row-level security, with application checks on top.

- Two database roles. `homeagent_owner` runs migrations. `homeagent_app` runs the server, the loader and the tests, and cannot bypass the fence.
- Every table with a `company_id` column, and the `company` table, has a policy that compares the row's company to a per-transaction setting, `app.company_id`.
- The setting is made inside the request transaction by the auth class, the sign-in endpoint, `actions.execute()`, the bootstrap commands and the loader. Middleware never sets it.
- A foreign key between two fenced tables is backed by a composite constraint on `(company_id, id)`, because foreign-key checks do not go through row-level security.
- `staff_user` has the policy but is not forced, so two owner-owned functions can look a user up by email at sign-in and count staff for the loader. The app role still reads it only through the policy.

## Alternatives considered

- Application filtering only. One forgotten filter would leak another company's data.
- A single database role. The app could then alter or drop its own fence.
- Setting the company in middleware. The first independent review of the spec found this does not work: Django's request transaction starts after middleware runs, so a transaction-local setting would be gone before the view ran. Tests would have hidden it, because the test transaction keeps the setting alive.
- Leaving `staff_user` outside the fence. The app role could then read every company's email addresses and password hashes.

## Why

A new table or query that forgets the company filter returns nothing instead of leaking. A test lists every table with a `company_id` column and fails if one lacks the policy, so the fence cannot be skipped by accident.

## Tradeoffs accepted

- More setup: two roles, default privileges applied before migrations, and a test database prepared by a script.
- Any code path that forgets to set the company sees zero rows, which can look like missing data while debugging.
- The owner role can still drop policies and triggers. Only migrations and a few tests use it, and the running server is never given its password. This is revisited at launch readiness (M6).

## Revisit

At launch readiness, with a security review. Earlier if a milestone needs queries that span companies.

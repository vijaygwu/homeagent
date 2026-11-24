# 0002: Python on the server, TypeScript for the screens, Postgres

Date: 2026-11-23
Decided by: founder

## Decision

- Server, ledger, product agents and evals: Python.
- Screens (manager app and the homeowner, board and vendor portals): TypeScript.
- Database: Postgres.

## Alternative considered

TypeScript throughout, with Postgres. One language for screens, server and background jobs.

## Why

- The founder reviews every line of the ledger, and review speed is what limits how many agents can run in parallel. The server is in the language the founder reads most easily.
- The product agents and their evals sit next to the ledger, so they share its language.
- Postgres can enforce several ledger rules as database constraints, so a wrong write fails even if application code misses it.

## Tradeoffs accepted

- Two languages, and a typed boundary between server and screens that has to be kept in step.
- Two sets of tooling for tests, linting and builds.

## Not decided yet

Server framework, screen framework, job queue, hosting, and how the server-to-screen types are generated. These are settled in `/spec` and `/plan-eng-review` and get their own entries.

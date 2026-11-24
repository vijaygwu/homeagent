# 0005: No job queue and no hosting in M0

Date: 2026-11-23
Decided by: founder, on the recommendation made during `/spec` for M0

## Decision

- M0 has no job queue. Nothing in it runs in the background. The synthetic world generator and loader are management commands.
- M0 has no hosting. It runs on a developer's machine through Docker Compose: database, server and screens.
- M0 has no hosted test service. `make check` is the gate, run locally. A private git remote was added later on 2026-11-23, after this was written; no hosted test service has been set up on it.

## Why

Each of these would be chosen without a requirement to test it against. A queue is first needed when a later milestone imports bank statements or sends email. A host is first needed when the portals need an address other people can reach.

## Tradeoffs accepted

- Nothing enforces `make check` before a merge except the person or agent doing the merge.
- The five-minute target for loading the synthetic world is measured on one laptop.

## Revisit

- Job queue: at the first milestone with background work. The starting candidate is a queue backed by Postgres, so no second data store is added.
- Hosting: before the portals (M3). The constraint from the plan is containers with managed Postgres.
- Hosted test service: when a git remote exists. One does now, so this is open for the founder to decide.

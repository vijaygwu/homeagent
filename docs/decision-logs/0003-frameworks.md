# 0003: Django with Django Ninja on the server, React with Vite for the screens

Date: 2026-11-23
Decided by: founder, on the recommendation made during `/spec` for M0

## Decision

- Server: Django 6.1 with Django Ninja 1.8 for the typed API, Python 3.13 managed by uv, psycopg 3.
- Screens: React 19 and Vite 8 as a single-page app, with react-router, TanStack Query and openapi-fetch.
- TypeScript 5.9, not 7.
- Shared types: the server exports its OpenAPI schema and `openapi-typescript` generates the TypeScript types. A check fails when they are out of date.
- No UI kit yet. The Django admin is not enabled.

## Alternatives considered

- FastAPI with SQLAlchemy. It would mean assembling sign-in, sessions, password hashing and migrations from separate libraries.
- Next.js for the screens. It adds a second server next to the Python one for an app that needs no server rendering.
- TypeScript 7.0.2, the current release. On 2026-11-23 `openapi-typescript` 7.13.0 declared a peer dependency on TypeScript `^5.x`, so 7 would break type generation.

## Why

- Sign-in, sessions, password hashing and migrations come built into Django, so coding agents do not hand-write security code.
- Django Ninja gives each command a typed request body in the OpenAPI schema, which becomes a typed call in TypeScript.
- A single-page app served as static files keeps one server to run and reason about.

## Tradeoffs accepted

- Django's request transaction wraps only the view, not middleware. The company fence has to be set inside the view, which shapes the sign-in and auth code (see 0004).
- The Django admin cannot be used to inspect data, because it would see nothing through the fence.
- TypeScript stays one major version behind until `openapi-typescript` supports 7.

## Revisit

When `openapi-typescript` supports TypeScript 7. When the portals (M3) need a design system.

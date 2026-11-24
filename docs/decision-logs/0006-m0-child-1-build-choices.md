# 0006: Choices made while building M0 child 1

Date: 2026-11-23
Decided by: the implementing agent, inside the room the M0 spec leaves. The founder has not reviewed these yet.

## Decision

1. **Tuples where Django usually has lists.** `Meta.constraints`, and `dependencies` and `operations` in migrations, are written as tuples. ruff 0.17.6's default rules include RUF012 (mutable class attribute), and the spec asks for the default rules with no exceptions. Django accepts tuples in all three places, and `makemigrations --check` reports no changes. A migration that Django generates will have lists and must be changed to tuples by hand before `make test` passes.
2. **Two API clients in the screens.** `web/src/api/client.ts` builds two openapi-fetch clients. `api` sends the CSRF token and, on a 401, clears the query cache and reloads at `/signin`. A second, private client makes only the startup `GET /api/me` call and has no 401 handling, because a 401 there is the normal answer for a visitor who is not signed in. The login call is exempted inside `api` by its path.
3. **The signed-in user lives in the query cache** under the key `["session"]`, filled by the startup call and by a successful sign-in, and set to null at sign-out.
4. **Test support files for the screens.** `web/src/test/setup.ts` and `web/src/test/helpers.tsx` are not in the spec's file list. The first makes `Request` resolve relative URLs, which Node refuses and a browser accepts; without it the client's `baseUrl: ""` cannot be exercised under Vitest. The second holds the `fetch` stub and render wrapper that all four test files share.
5. **A guard in `django_db_setup`.** The fixture creates nothing, as the spec says, but refuses to run unless the database name is `homeagent_test`. `test_real_commit_flow` commits rows, so running pytest against the development database by mistake would leave them there.
6. **`FixedCharField`.** `association.state` uses a small field subclass in `tenancy/models.py` so the column is `char(2)` as the spec lists, where `CharField` would make `varchar(2)`.
7. **`create_company` rolls back as a unit.** The company row and its first admin are inserted inside one nested transaction, so a refused admin email leaves no company row even when the caller does not roll back.

## Alternatives considered

- Turning RUF012 off for migrations. Rejected because it changes the lint rules the spec fixed, and a suppression is harder to notice than a tuple.
- Marking the startup call with a request header so one client could tell it apart. Rejected because it sends a header the server has no use for.
- Putting the `Request` fix in `client.ts`. Rejected because it would change production code for the sake of the test runner.

## Tradeoffs accepted

- Children 2 and 3 must convert generated migrations to tuples (item 1).
- The Vitest tests replace `window.location` with a stub to observe `assign`, because jsdom does not let a test watch the real one. They prove the client calls it, not that a browser then navigates. Child 3's Playwright run is the first real-browser check.

## Revisit

When the founder reviews child 1. Item 1 again if ruff's defaults change or the project adopts a ruff configuration for Django.

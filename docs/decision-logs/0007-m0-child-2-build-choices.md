# 0007: Choices made while building M0 child 2

Date: 2026-11-24
Decided by: the implementing agent, inside the room the child 2 spec leaves. Item 1 was changed in the founder's review on 2026-11-24; the founder has not gone through the other items one by one.

## Decision

Each item is a place where `docs/specs/m0-2-actions-audit.md` is silent and the intent was clear enough to choose.

### The action layer

1. **`execute` is imported from its module: `from actions.execute import execute`.** The spec names the function `actions.execute` and the file `actions/execute.py`, and one name on the package cannot be both. `actions.execute` is the module; `execute()` and `record_rejected()` are functions inside it. Where a spec writes `actions.execute(...)`, it means that function. (The implementing agent first made both spellings work by rebinding the package attribute in `ActionsConfig.ready()`. The founder had that removed in review on 2026-11-24, before the merge: no code needed it, and an attribute that is a module until the apps load and a function afterwards is harder to reason about than one import line.)
2. **`ActionsConfig.ready()` registers the commands**, by importing `actions.commands`. `test_spend` is imported there only when `settings.TESTING` is true.
3. **`blocked_off` carries the error code `blocked_off`.** The spec gives a code to every outcome that is not a success except this one. Its `detail` is the code itself, by the "any other code" rule.
4. **`proposal_of(payload)`** is a hook on the command class beside `association_of`. `execute()` needs to know which proposal an approval or rejection concerns to fill the audit entry's `proposal_id`. Like `association_id`, it is set only once the references have passed, so a `not_found` entry names no proposal.
5. **`CommandError(code, detail=None)`.** A failed approval must end with the stored command's code and detail, and a stored payload that no longer validates has a detail of its own. Without a detail the text is the code, or `not found` for `not_found`.
6. **A stored command that is no longer registered** makes its approval end `failed / internal_error` (`UnknownCommand`). This can happen only to a `test_spend` proposal outside `TESTING`.
7. **A payload that is not JSON-ready is made so before it is audited.** In process a caller may pass a dict holding `UUID` or `date` objects. A rejected payload is stored with those written as strings, and a payload of `None` is stored as JSON `null`.
8. **A failed command is logged** with its traceback through the `actions.execute` logger. The audit entry keeps only the exception's class name, as the spec says.
9. **`command_result` has `created_at`**, by the "unless stated" rule. No index was added beyond the constraints the spec lists.

### Payload rules

10. **Custom error types.** Rules that Pydantic has no built-in type for report their own: `email_invalid`, `date_format`, `repeated_id`, `end_not_after_start`, `no_changes`, `command_unknown`, `command_is_control`, `command_moves_no_money`. The spec's detail format is `<loc>: <type>`, and `value_error` for all eight would tell a caller nothing. They come from `pydantic_core.PydanticCustomError`; `pydantic-core` is already installed as part of Pydantic, so no package was added.
11. **Optional text, when given, is 1 to 200 characters** like required text. An empty string is a validation error, not "absent". An email is also capped at 200.
12. **Integers and booleans are strict.** `cap_cents`, `amount_cents`, `fiscal_year_start_month`, `assigned` and `is_active` refuse strings, floats and, for the integers, booleans. Pydantic's default would accept `"100"` and `100.0` as cents.
13. **Dates.** A date is a `YYYY-MM-DD` string, or a `date` object in process. A timestamp string or a number is refused, where Pydantic's default would accept both.
14. **`test_spend` returns `{amount_cents}`.** The spec gives it no result.
15. **`update_vendor`'s empty-change error has the `loc` `payload`**, since it belongs to no single field.

### Tests

16. **What `two_companies` adds per company:** an agent, a company-level autonomy setting of `auto` for `test_spend`, a company-level cap of 10,000 cents on `test_spend`, and a pending proposal made by the agent calling `create_vendor`. `conftest.build_company` is public so a test can build a company without the fixture.
17. **Test support that is not in the spec's file list:** `actions/tests/world.py` (a company with every role, a valid payload for every command, row counts for every fenced table), `actions/tests/conftest.py` and `audit/tests/conftest.py` (the `world` fixture), and `actions/apps.py`.
18. **The property tests build their world once per test**, outside the Hypothesis examples, and run each example in a nested transaction that is rolled back. Each has one explicit example that reaches every outcome, so the property is never checked only on refusals. They have no deadline, because an example is up to 30 commands against a real database.
19. **`test_spend`'s classes set `__test__ = False`.** The spec's naming rule gives them names starting with `Test` in a file named `test_spend.py`, which pytest would try to collect.
20. **The spend-cap test deletes the fixture's cap through the ORM** to reach "no cap row". No command removes a cap.

### HTTP

21. **Commands are added to `api.default_router`**, as the spec says to do when `api.add_api_operation` does not exist, which is the case in Ninja 1.8.0. The proposals list and the audit list use a router per app, as child 1's endpoints do.
22. **The body type is set through `__annotations__`.** `def view(request, body: Body)` with `Body` a variable fails `mypy --strict`. The view is declared with `body: Any` and its annotation is replaced by the model, which is what Ninja reads.
23. **The 200 body** is a model per command built on a shared base `{outcome, audit_id}` plus `result` typed as the command's `Result`. The error body's `outcome` is typed as the three outcomes a staff call can end with.
24. **Any other `rejected_invalid` code is 409.** The spec lists four codes for 409. A code a later handler raises through `CommandError` gets the same status instead of an exception.
25. **A body that is not an object** leaves an empty `loc` once every leading `body` is dropped. The detail reads `body: model_type` rather than `: model_type`.
26. **Timestamps are strings in the response schemas**, written by `audit.api.iso_utc`. Typing them as datetimes would hand the formatting to Pydantic, which drops zero microseconds, and a cursor built from such a value would point beside its row.
27. **`[timestamp, id]` cursors** and newest-first paging live in `audit/api.py` (`page_newest_first`), used by both lists. `tenancy/api.py` holds child 1's `[name, id]` cursor and was not changed.
28. **`actor_label` for an actor whose row is gone** is the actor type. M0 has no command that removes a staff user or an agent.

### Screens

29. **The audit page shows times in UTC** as `2026-12-01 17:03:11 UTC`, not in the browser's time zone, so the page and its tests do not depend on where they run.
30. **The page links back to the associations page.** The spec asks only for the link to it.
31. **`fiscal_year_start_month` must be sent by the screens.** `openapi-typescript` types a body field that has a default as required. The server still accepts `create_association` without it. `commands.typecheck.ts` sends it.

## Alternatives considered

- Rebinding `actions.execute` to the function once the apps have loaded, so `actions.execute(...)` also works. Built first, then removed in review (item 1). A call written as `actions.execute(...)` now fails at once with "module is not callable", which names the mistake.
- Defining `execute` in `actions/__init__.py`. Rejected because the spec's file list puts it in `actions/execute.py`, and the package cannot import the models while apps are loading.
- A `# type: ignore` on the dynamic body annotation, or a `# noqa` on the blind `except` in step 9. Rejected: the first has a typed alternative, and the second is satisfied by logging the exception, which the code should do anyway. No suppression was added anywhere.
- Passing `--default-non-nullable=false` to `openapi-typescript`, so a defaulted field is optional on the screens. Rejected because the Makefile's `make types` command is fixed by child 1's spec.

## Tradeoffs accepted

- Item 1: the specs' shorthand `actions.execute(...)` is not a spelling that runs. Child 3's loader imports the function.
- Item 12 means a client that sends `"100"` for cents is refused where it might have been understood.
- Item 18: with random examples a failure may not repeat on the next run. Hypothesis prints the failing example, and keeps it in `server/.hypothesis/`, which is git-ignored by the file Hypothesis writes there.

## Revisit

When the founder reviews child 2. Item 31 when the first screen that creates an association is built.

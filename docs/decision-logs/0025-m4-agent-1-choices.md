# 0025: Choices made while building M4 agent 1, invoice intake and coding

Date: 2026-11-26
Decided by: the implementing agent, inside the room `docs/specs/m4-1-invoice-agent.md` leaves. The founder has not reviewed any item yet. Items 1 to 12 are the ones to look at first: each is a place where the spec, the merged code or the installed SDK did not fit, or a change to something an earlier piece built.

## Decision

Each item is a place where the spec is silent, or where the spec and what it is built on did not fit, and the intent was clear enough to choose. No item changes an expected value of the golden set: the file for seed 1 at full scale had both hashes and every count of the spec on its first build.

### Where the spec, the merged code and the SDK did not fit

1. **The SDK is `anthropic` 2.14.0, pinned as `anthropic>=2,<3`.** On 2026-11-26 the package index named 2.14.0 as the newest release, uploaded 2026-11-24. It sends API version `2026-10-21` and is built on `httpx2`. The lock file gained twelve packages, all its own dependencies, and changed no existing one. Every SDK call was written from the installed package's source: `messages.parse` with a Pydantic model as `output_format`, `output_config` for the effort, the client's `timeout`, `max_retries` and `http_client`, the typed errors, and the event hooks of the `httpx2` client.

### The eval

44. **`build_invoice_golden_set` always holds the file to the pinned hashes,** so it exits 1 for every world but seed 1 at full scale. It prints both hashes and the counts first.
45. **A date in words has no leading zero on the day:** `March 8, 2026` and `8 Mar 2026`. The spec's examples do not show a one-digit day. The hashes settled it.

### Tests

54. **The lines of three of the four sets are never shown by a test.** Where a check on them could fail, the test collects case ids and asserts on those. Only `dev` lines are compared whole, the spec's eleven among them.

## Alternatives considered

## Tradeoffs accepted

## Revisit

Items 2 and 8 when the founder reviews this piece. Item 12 with the next change to `server/actions/`. Item 20 when invoices arrive whose vendor does more than one kind of work. Items 21 to 23 after the first live run, when token counts and rate limits are measured and no longer estimated.

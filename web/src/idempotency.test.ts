import { expect, test } from "vitest";
import { type KeyScope, keyFor } from "./idempotency";

const USER = "01960000-0000-7000-8000-000000000001";
const OTHER_USER = "01960000-0000-7000-8000-000000000002";
const ROW = "01960000-0000-7000-8000-0000000000b1";
const OTHER_ROW = "01960000-0000-7000-8000-0000000000b2";

// Every test uses a command name of its own, so that what one test submits
// is never what another finds remembered.
function scope(command: string, extra: Partial<KeyScope> = {}): KeyScope {
  return { userId: USER, command, rowId: ROW, ...extra };
}

// A retry of an identical submission reuses its key.
test("the same payload again in the same scope gets the same key", () => {
  const first = keyFor(scope("same"), {
    bill_id: ROW,
    paid_date: "2025-02-05",
  });
  const again = keyFor(scope("same"), {
    bill_id: ROW,
    paid_date: "2025-02-05",
  });

  expect(first).toMatch(
    /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/,
  );
  expect(again).toBe(first);
  // The order the fields were written in is not part of the payload.
  expect(keyFor(scope("same"), { paid_date: "2025-02-05", bill_id: ROW })).toBe(
    first,
  );
});

// An edited form is a different payload and gets a new key; going back to
// the first values is a new submission as well.
test("any other payload gets a new key", () => {
  const payload = { bill_id: ROW, amount_cents: 12500, method: "check" };
  const first = keyFor(scope("edited"), payload);

  const keys = [
    first,
    keyFor(scope("edited"), { ...payload, amount_cents: 12501 }),
    keyFor(scope("edited"), { ...payload, check_number: 1001 }),
    keyFor(scope("edited"), { bill_id: ROW, method: "check" }),
    keyFor(scope("edited"), { ...payload, method: "ach" }),
    keyFor(scope("edited"), { ...payload, nested: { a: 1, b: [1, 2] } }),
    keyFor(scope("edited"), { ...payload, nested: { a: 1, b: [2, 1] } }),
    keyFor(scope("edited"), { ...payload, amount_cents: "12500" }),
    keyFor(scope("edited"), { ...payload, amount_cents: null }),
    keyFor(scope("edited"), payload),
  ];

  expect(new Set(keys).size).toBe(keys.length);
  // Only the last submission is remembered, and it is this one again.
  expect(keyFor(scope("edited"), payload)).toBe(keys[keys.length - 1]);
});

// A submission for another row, another command or another user never
// changes what a scope remembers, and never shares its key.
test("another row, command or user has a key of its own", () => {
  const payload = { proposal_id: ROW };
  const approve = keyFor(scope("approve_proposal"), payload);

  // Approving and rejecting one proposal, the same action on another row,
  // and the same action by another signed-in user.
  const others = [
    keyFor(scope("reject_proposal"), payload),
    keyFor(scope("approve_proposal", { rowId: OTHER_ROW }), payload),
    keyFor(scope("approve_proposal", { userId: OTHER_USER }), payload),
    keyFor(scope("reject_proposal", { userId: OTHER_USER }), payload),
  ];

  expect(new Set([approve, ...others]).size).toBe(5);
  // The first scope still remembers its own submission, and so does each
  // of the others.
  expect(keyFor(scope("approve_proposal"), payload)).toBe(approve);
  expect(keyFor(scope("reject_proposal"), payload)).toBe(others[0]);
  expect(keyFor(scope("approve_proposal", { rowId: OTHER_ROW }), payload)).toBe(
    others[1],
  );
  expect(
    keyFor(scope("approve_proposal", { userId: OTHER_USER }), payload),
  ).toBe(others[2]);
});

// The three parts of a scope are kept apart: two scopes whose parts run
// together to the same text are still two scopes.
test("scopes are not confused by how their parts join", () => {
  const first = keyFor({ userId: "a", command: "b:c", rowId: "d" }, {});
  const second = keyFor({ userId: "a:b", command: "c", rowId: "d" }, {});
  const third = keyFor({ userId: "a", command: "b", rowId: "c:d" }, {});

  expect(new Set([first, second, third]).size).toBe(3);
  expect(keyFor({ userId: "a", command: "b:c", rowId: "d" }, {})).toBe(first);
});

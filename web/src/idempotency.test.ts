import { afterEach, expect, test, vi } from "vitest";
import { type KeyScope, keyFor, randomKey } from "./idempotency";

// A version 4 UUID: the version in the third group's first digit, and the
// variant, binary 10, in the top two bits of the fourth group's.
const VERSION_4 =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

/** `crypto` as a page that is not in a secure context has it: with
 * `getRandomValues` and no `randomUUID`. `fill` stands in for the random
 * bytes; without it they are the real ones. */
function withoutRandomUUID(fill?: (index: number) => number): void {
  const real = globalThis.crypto;
  vi.stubGlobal("crypto", {
    // Like the real one, it fills the array it is given and returns it.
    getRandomValues: (bytes: Uint8Array<ArrayBuffer>) => {
      if (!fill) {
        return real.getRandomValues(bytes);
      }
      bytes.forEach((_byte, index) => {
        bytes[index] = fill(index);
      });
      return bytes;
    },
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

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

// A page that is not in a secure context has no `crypto.randomUUID`. The
// browser test opens the page that way, at http://web:5173.
test("without crypto.randomUUID a key is a well-formed version 4 UUID", () => {
  withoutRandomUUID();
  expect("randomUUID" in crypto).toBe(false);

  const keys = Array.from({ length: 200 }, () => randomKey());

  for (const key of keys) {
    expect(key).toMatch(VERSION_4);
  }
  // Two calls differ, and so do two hundred.
  expect(randomKey()).not.toBe(randomKey());
  expect(new Set(keys).size).toBe(200);
  // Over 200 keys each of the four variant digits turns up, and the digits
  // that are free take low and high values alike.
  expect(new Set(keys.map((key) => key[19]))).toEqual(
    new Set(["8", "9", "a", "b"]),
  );
  expect(new Set(keys.map((key) => key[0])).size).toBeGreaterThan(8);

  // A key made for a submission is one of these too.
  expect(keyFor(scope("no-random-uuid"), { bill_id: ROW })).toMatch(VERSION_4);
});

// With the bytes known, every digit is known: the bytes in order, two
// digits each, with only the version and the variant bits overwritten.
test("without crypto.randomUUID the key is its sixteen random bytes", () => {
  withoutRandomUUID((index) => index);
  expect(randomKey()).toBe("00010203-0405-4607-8809-0a0b0c0d0e0f");

  withoutRandomUUID(() => 0xff);
  expect(randomKey()).toBe("ffffffff-ffff-4fff-bfff-ffffffffffff");

  withoutRandomUUID(() => 0);
  expect(randomKey()).toBe("00000000-0000-4000-8000-000000000000");

  // The version takes the high half of byte 6 and keeps the low half; the
  // variant takes the top two bits of byte 8 and keeps the other six.
  withoutRandomUUID((index) =>
    index === 6 ? 0xa5 : index === 8 ? 0x7c : 0x10,
  );
  expect(randomKey()).toBe("10101010-1010-4510-bc10-101010101010");
});

// Where the browser has `crypto.randomUUID`, that is what makes the key.
test("with crypto.randomUUID the native function is used", () => {
  const native = "9f1c2d3e-4a5b-4c6d-8e7f-0a1b2c3d4e5f";
  const randomUUID = vi.fn(() => native);
  const getRandomValues = vi.fn(() => {
    throw new Error("the fallback ran although randomUUID exists");
  });
  vi.stubGlobal("crypto", { randomUUID, getRandomValues });

  expect(randomKey()).toBe(native);
  expect(keyFor(scope("native"), { bill_id: ROW })).toBe(native);
  expect(randomUUID).toHaveBeenCalledTimes(2);
  expect(getRandomValues).not.toHaveBeenCalled();

  // A `randomUUID` that is there but is not a function is not called.
  vi.stubGlobal("crypto", {
    randomUUID: undefined,
    getRandomValues: (bytes: Uint8Array<ArrayBuffer>) => bytes.fill(7),
  });
  expect(randomKey()).toBe("07070707-0707-4707-8707-070707070707");
});

// The test environment itself has the native function, so the tests above
// this group ran on it.
test("the test environment has crypto.randomUUID", () => {
  expect(typeof crypto.randomUUID).toBe("function");
  expect(randomKey()).toMatch(VERSION_4);
});

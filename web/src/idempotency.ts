// Idempotency keys for the commands a page sends.
//
// A key belongs to one submitted payload of one action. Sending the same
// payload again for the same action reuses its key, so that if the first
// attempt had in fact succeeded the server answers with the stored result
// and nothing happens twice. Any other payload is another submission and
// gets a key of its own.

/** One action: who is signed in, which command, and which row it is for. */
export type KeyScope = {
  userId: string;
  command: string;
  rowId: string;
};

type Submission = { payload: string; key: string };

// The last payload submitted for each scope and the key made for it. It
// lives as long as the page is open: it is not React state, so fetching a
// list again or leaving a page and coming back does not lose it.
const lastSubmission = new Map<string, Submission>();

/** JSON with object keys in sorted order, so equal payloads compare equal. */
function canonical(value: unknown): string {
  return JSON.stringify(value, (_key, item: unknown) => {
    if (item !== null && typeof item === "object" && !Array.isArray(item)) {
      const entries = Object.entries(item as Record<string, unknown>);
      entries.sort(([left], [right]) => (left < right ? -1 : 1));
      return Object.fromEntries(entries);
    }
    return item;
  });
}

/**
 * A new key: a version 4 UUID.
 *
 * `crypto.randomUUID` exists only in a secure context, which a page served
 * over plain HTTP from a host other than localhost is not. The browser test
 * opens the page that way, at `http://web:5173`. `crypto.getRandomValues`
 * exists in every context, so without `randomUUID` the same kind of UUID is
 * built from 16 random bytes: the high four bits of byte 6 hold the version,
 * 4, and the high two bits of byte 8 the variant, binary 10 (RFC 9562).
 */
export function randomKey(): string {
  if (typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = ((bytes[6] ?? 0) & 0x0f) | 0x40;
  bytes[8] = ((bytes[8] ?? 0) & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
  return [
    hex.slice(0, 8),
    hex.slice(8, 12),
    hex.slice(12, 16),
    hex.slice(16, 20),
    hex.slice(20),
  ].join("-");
}

/**
 * The idempotency key for submitting `payload` in `scope`: the key of the
 * last submission in that scope if the payload is the same, else a new one.
 * A submission in another scope, which is another row, another command or
 * another user, never changes what a scope remembers.
 */
export function keyFor(scope: KeyScope, payload: unknown): string {
  const slot = JSON.stringify([scope.userId, scope.command, scope.rowId]);
  const text = canonical(payload);
  const last = lastSubmission.get(slot);
  if (last && last.payload === text) {
    return last.key;
  }
  const key = randomKey();
  lastSubmission.set(slot, { payload: text, key });
  return key;
}

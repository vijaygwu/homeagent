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
  const key = crypto.randomUUID();
  lastSubmission.set(slot, { payload: text, key });
  return key;
}

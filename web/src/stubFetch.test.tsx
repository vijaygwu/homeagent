// The helper every test of the screens asks the server through
// (docs/specs/u5-rows-that-name-the-thing.md, U5-22): `stubFetch` of
// `web/src/test/helpers.tsx` answers the shell's own reading, the counts
// beside six side links, where a test names no route for it, and `seen()`
// leaves that one request out, so that what a page asks is held as it was.
// This file holds the helper to exactly that, and to nothing more.
import { expect, test } from "vitest";
import { json, stubFetch } from "./test/helpers";

/** Ask as the app asks: a request by its path, resolved as a page's is. */
function ask(path: string, method = "GET"): Promise<Response> {
  return fetch(new Request(path, { method }));
}

// protects=U5-22: a test that draws the whole app is answered the shell's reading without naming it: 200 with seven zeros, so that no count is drawn; a route a test names for it is used as any route is; and every other request no test named still fails, so nothing else is answered by accident;
// fails_when=the shell's reading with no route fails or is answered anything but 200 with `work`, `invoice_emails`, `questionnaires`, `owner_emails`, `owner_questions`, `vendor_submissions` and `architectural_requests` at 0, a route named for it is passed over, or a request with no route is answered: another path under `/api/work/`, a path that only begins with the shell's, or the shell's path with another method;
// no_claim=the helper alone, asked by the test itself; that the shell asks its reading once at every route is held by `web/src/shell/Shell.test.tsx`.
test("stubFetch answers the shell's reading with seven zeros, and fails every other request no test named", async () => {
  const bare = stubFetch({});
  const answered = await ask("/api/work/waiting");
  expect(answered.status).toBe(200);
  expect(await answered.json()).toEqual({
    work: 0,
    invoice_emails: 0,
    questionnaires: 0,
    owner_emails: 0,
    owner_questions: 0,
    vendor_submissions: 0,
    architectural_requests: 0,
  });
  // With a query it is the same reading.
  const again = await ask("/api/work/waiting?scope=all");
  expect(again.status).toBe(200);
  expect(await again.json()).toEqual({
    work: 0,
    invoice_emails: 0,
    questionnaires: 0,
    owner_emails: 0,
    owner_questions: 0,
    vendor_submissions: 0,
    architectural_requests: 0,
  });

  // Every other request no test named still fails, each by its own words.
  for (const [path, method] of [
    ["/api/work/queue", "GET"],
    ["/api/work/board", "GET"],
    ["/api/work/associations", "GET"],
    ["/api/work/waiting/more", "GET"],
    ["/api/work/waitingroom", "GET"],
    ["/api/work/waiting", "POST"],
    ["/api/audit", "GET"],
    ["/api/me", "GET"],
  ] as const) {
    await expect(ask(path, method), `${method} ${path}`).rejects.toThrow(
      `unexpected request: ${method} ${path}`,
    );
  }
  // Each request was kept, answered or not.
  expect(bare.calls).toHaveLength(10);
  expect(bare.fetchMock).toHaveBeenCalledTimes(10);

  // A route a test names for the shell's reading is used.
  const named = stubFetch({
    "GET /api/work/waiting": () =>
      json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }),
  });
  const counted = await ask("/api/work/waiting");
  expect(await counted.json()).toEqual({
    work: 27,
    invoice_emails: 2,
    questionnaires: 1,
  });
  // And one that answers it with a failure is used too.
  stubFetch({
    "GET /api/work/waiting": () => json(500, { detail: "Server error" }),
  });
  expect((await ask("/api/work/waiting")).status).toBe(500);
  expect(named.calls).toHaveLength(1);
});

// protects=U5-22: `seen()` gives what a page asked as it always did: it leaves out the shell's reading, exactly the requests whose method is GET and whose path is `/api/work/waiting`, whatever answered them, and no other request; `seenAll()` gives every request, and `calls` holds every request;
// fails_when=`seen()` holds a GET of `/api/work/waiting`, with a query or without, or leaves out anything else: another path under `/api/work/`, the queue, the board and the associations among them, a path that only begins with the shell's, a request to the shell's path with another method, or any other request; the requests it gives stand in another order than they were made in; `seenAll()` leaves a request out; or `calls` holds fewer than were made;
// no_claim=eight requests made by the test itself, one after another; the first is answered by the helper's own rule and the second by a route the test names, so that what answered a request is shown not to matter.
test("seen() leaves out a GET of the shell's reading and nothing else, and seenAll() gives every request", async () => {
  const ok = () => json(200, {});
  const { seen, seenAll, calls } = stubFetch({
    "GET /api/work/waiting/more": ok,
    "GET /api/work/queue": ok,
    "GET /api/work/board": ok,
    "GET /api/work/associations": ok,
    "POST /api/work/waiting": ok,
    "GET /api/audit": ok,
  });
  // Nothing was asked yet.
  expect(seen()).toEqual([]);
  expect(seenAll()).toEqual([]);

  await ask("/api/work/waiting");
  await ask("/api/work/waiting?scope=all");
  await ask("/api/work/waiting/more");
  await ask("/api/work/queue?scope=all");
  await ask("/api/work/board");
  await ask("/api/work/associations");
  await ask("/api/work/waiting", "POST");
  await ask("/api/audit?limit=50");

  // The last six, in the order they were made: the first two are left out
  // and nothing else is.
  expect(seen()).toEqual([
    "GET /api/work/waiting/more",
    "GET /api/work/queue?scope=all",
    "GET /api/work/board",
    "GET /api/work/associations",
    "POST /api/work/waiting",
    "GET /api/audit?limit=50",
  ]);
  // The eight, in order.
  expect(seenAll()).toEqual([
    "GET /api/work/waiting",
    "GET /api/work/waiting?scope=all",
    "GET /api/work/waiting/more",
    "GET /api/work/queue?scope=all",
    "GET /api/work/board",
    "GET /api/work/associations",
    "POST /api/work/waiting",
    "GET /api/audit?limit=50",
  ]);
  expect(calls).toHaveLength(8);
  expect(calls.map((request) => request.method)).toEqual([
    "GET",
    "GET",
    "GET",
    "GET",
    "GET",
    "GET",
    "POST",
    "GET",
  ]);

  // A route a test names for the shell's reading does not bring its
  // request into `seen()`: what answered it does not matter.
  const named = stubFetch({
    "GET /api/work/waiting": () =>
      json(200, { work: 3, invoice_emails: 0, questionnaires: 0 }),
    "GET /api/work/queue": ok,
  });
  await ask("/api/work/queue");
  await ask("/api/work/waiting");
  expect(named.seen()).toEqual(["GET /api/work/queue"]);
  expect(named.seenAll()).toEqual([
    "GET /api/work/queue",
    "GET /api/work/waiting",
  ]);
  expect(named.calls).toHaveLength(2);
});

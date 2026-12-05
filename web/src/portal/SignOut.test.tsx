// A sign-out that is confirmed, in the owner's portal
// (docs/specs/c2-a-second-round-of-repairs.md, R3): the page is left only
// where the server answered 204 or 401. Anything else keeps the page as it
// is, says so in one line under the header's bar, and asks for the CSRF
// cookie anew, so that the next press can be answered; and while a
// sign-out is away the button cannot be pressed a second time, on either
// page of the portal.
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { Root } from "../Root";
import { json, noContent, renderAt, stubFetch } from "../test/helpers";
import type { PortalMe, PortalUnit } from "./client";
import { PORTAL_DATA_KEY, PORTAL_SESSION_KEY } from "./session";

// What the browser remembers is each test's own.
beforeEach(() => {
  window.localStorage.clear();
});

// Made up for these tests.
const OWNER: PortalMe = {
  person: {
    id: "01960000-0000-7000-8000-0000000000c1",
    full_name: "Casey Morgan",
  },
  email: "casey@example.com",
  company: {
    id: "01960000-0000-7000-8000-00000000000a",
    name: "Alder Management",
  },
};
// Made up: it is no password of any server.
const A_PASSWORD = "made-up-pass-for-test";

const ASSOCIATION = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Alder Association 1",
};
// A home with no account opened: the home page reads nothing more for it.
const HOME_OWNED: PortalUnit = {
  unit: {
    id: "01960000-0000-7000-8000-0000000000b1",
    label: "101",
    street: "101 Alder Way",
    city: "Springfield",
    postal_code: "00000",
  },
  association: ASSOCIATION,
  owned_since: "2025-01-01",
  has_ledger: false,
  balance_cents: 0,
  brought_forward_cents: 0,
};
const HOME_HEADING = "101, 101 Alder Way";

// The address of the pages in these tests, made up.
const ORIGIN = "https://homes.example.com";
const HOMES = "/portal";
const DUES = `/portal/associations/${ASSOCIATION.id}/assessments`;
const SIGN_IN = `/portal/signin/${OWNER.company.id}`;
const REMEMBERED = "portal.company";

const CSRF = "GET /api/auth/csrf";
const ME = "GET /api/portal/me";
const UNITS = "GET /api/portal/units";
const ASSESSMENTS = `GET /api/portal/associations/${ASSOCIATION.id}/assessments`;
const LOGIN = "POST /api/portal/login";
const LOGOUT = "POST /api/portal/logout";

// The line a failed sign-out is said in, as the spec writes it.
const NOT_SIGNED_OUT =
  "Could not sign out. You may still be signed in. Try again.";
// What the page of where the assessments go says where its reading is
// answered 404, the least a test must stub to have that page drawn, and
// the two links that lead from one page to the other.
const NOT_AVAILABLE = "This page is not available.";
const TO_THE_DUES = "Where the assessments go";
const TO_THE_HOMES = "Back to your homes";

// The key the home reads the owner's homes under.
const READING = [PORTAL_DATA_KEY, "units"];
// Something cached that is of no kind the portal knows.
const OTHER = ["left-by-someone"];

type Answer = Response | Promise<Response>;

/**
 * Replaces window.location with a path, an origin, which the home reads to
 * write a whole address, and a spy in the place of `assign`, which no
 * portal page ever may call.
 */
function stubLocation(pathname: string) {
  const assign = vi.fn();
  vi.stubGlobal("location", { pathname, assign, origin: ORIGIN });
  return assign;
}

/** No answer at all: the request fails as a browser's does where the
 * server cannot be reached. */
function noAnswer(): Promise<Response> {
  return Promise.reject(new TypeError("Failed to fetch"));
}

/** Shows the address the router is at, so that a test can read it. */
function Where() {
  const { pathname, search, hash } = useLocation();
  return <output data-testid="where">{`${pathname}${search}${hash}`}</output>;
}

function where(): string {
  return screen.getByTestId("where").textContent ?? "";
}

/** The whole web app, as main.tsx mounts it, at an address. */
function renderRoot(path: string) {
  return renderAt(
    path,
    <>
      <Root />
      <Where />
    </>,
  );
}

function signOutButton(): HTMLButtonElement {
  return within(screen.getByRole("banner")).getByRole("button", {
    name: "Sign out",
  }) as HTMLButtonElement;
}

/** The keys of everything the cache holds. */
function cached(): unknown[] {
  return queryClient
    .getQueryCache()
    .getAll()
    .map((query) => query.queryKey);
}

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

/** A signed-in owner's home with one home, drawn and read. `routes` are
 * the test's own answers, the logout's among them. */
async function drawnHome(routes: Record<string, (request: Request) => Answer>) {
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  const assign = stubLocation(HOMES);
  const stub = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, { as_of: "2025-02-28", items: [HOME_OWNED] }),
    [ASSESSMENTS]: () => json(404, { detail: "Not Found" }),
    ...routes,
  });
  renderRoot(HOMES);
  await screen.findByRole("heading", { name: HOME_HEADING });
  queryClient.setQueryData(OTHER, "anything");
  return { ...stub, assign };
}

/** The header as a failed sign-out leaves it, on either page: its three
 * parts, the line inside its bar as its last part, the page still the
 * bar's next sibling, and the button to press again. */
function expectTheLine() {
  const header = screen.getByRole("banner");
  // The bar's three parts, and after them the line, inside the bar.
  expect([...header.children].map((part) => part.textContent)).toEqual([
    "Alder Management",
    "Casey Morgan",
    "Sign out",
    NOT_SIGNED_OUT,
  ]);
  const line = screen.getByRole("alert");
  expect(line.textContent).toBe(NOT_SIGNED_OUT);
  expect(line.tagName).toBe("P");
  expect(line.className).toBe("status");
  expect(within(header).getByRole("alert")).toBe(line);
  expect(header.lastElementChild).toBe(line);
  // The page is laid out by the rule of the bar's next sibling: the line
  // does not stand between the two.
  expect(header.nextElementSibling).toBe(screen.getByRole("main"));
  expect(signOutButton().disabled).toBe(false);
}

/** The home as a failed sign-out leaves it: where it was, with what it
 * showed, the line, and everything that was cached still cached. */
function expectStayed() {
  expect(where()).toBe(HOMES);
  expect(screen.getByRole("heading", { name: HOME_HEADING })).toBeTruthy();
  expectTheLine();
  expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toEqual(OWNER);
  expect(queryClient.getQueryData(READING)).toBeDefined();
  expect(queryClient.getQueryData(OTHER)).toBe("anything");
}

/** The page as a sign-out that was answered leaves it: the sign-in page of
 * the remembered company, with nobody signed in and nothing cached. */
async function expectLeft() {
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText("Casey Morgan")).toBeNull();
  expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toBeNull();
  expect(cached()).toEqual([PORTAL_SESSION_KEY]);
  expect(window.localStorage.getItem(REMEMBERED)).toBe(OWNER.company.id);
}

// protects=C2-8: a sign-out the server answered 403, 500 or 502, or did not answer at all, leaves the owner on the page with what it showed and says "Could not sign out. You may still be signed in. Try again." in one line inside the header's bar, as its last part, with the page still the bar's next sibling; the CSRF cookie is asked for once more, so that the next press can be answered; nothing cached is forgotten and who is signed in is not asked again; the button can be pressed again; the line goes at that next press; and a second press that is answered 204 leaves as a sign-out always did;
// fails_when=after such an answer the browser shows the sign-in page while the session still opens the pages, as it did, or an error nobody caught leaves the page with nothing said; the line is missing, worded otherwise, no `p.status` with the role `alert`, or stands outside the header's bar, as between the header and the page, where it takes the page's layout away; the cookie is not asked for, or asked for twice; `GET /api/portal/me` or the homes are asked again; a cached reading is gone; the button stays disabled; the line still stands while the second press is away; or the second press does not leave;
// no_claim=requests are stubbed: that a 403 or a 500 keeps the session on the server is the server's own tests'. The four ways are these four and no proof for every status: the 502 stands for an answer the page names nowhere, so that a rule which keeps the page only on the answers it lists fails.
test.each([
  ["403", () => json(403, { detail: "CSRF verification failed." })],
  ["500", () => json(500, { detail: "Server error" })],
  // An answer of no kind the portal names: only 204 and 401 leave.
  ["502", () => json(502, { detail: "Bad Gateway" })],
  ["no answer", noAnswer],
] as const)(
  "a sign-out answered %s keeps the page, says so, asks for the cookie anew and can be pressed again",
  async (_name, firstAnswer) => {
    let presses = 0;
    let answerSecond: ((response: Response) => void) | undefined;
    const { seen, assign } = await drawnHome({
      [LOGOUT]: () => {
        presses += 1;
        if (presses === 1) {
          return firstAnswer();
        }
        return new Promise<Response>((resolve) => {
          answerSecond = resolve;
        });
      },
    });
    const before = seen().length;

    await userEvent.click(signOutButton());
    await screen.findByRole("alert");
    expectStayed();
    // The logout, and then the cookie once more: nothing else was asked.
    expect(seen().slice(before)).toEqual([LOGOUT, CSRF]);
    await settled();
    expect(seen().slice(before)).toEqual([LOGOUT, CSRF]);
    expectStayed();

    // The next press: the line goes while the request is away.
    await userEvent.click(signOutButton());
    await vi.waitFor(() => expect(answerSecond).toBeDefined());
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByText(NOT_SIGNED_OUT)).toBeNull();
    expect(signOutButton().disabled).toBe(true);
    expect(screen.getByRole("heading", { name: HOME_HEADING })).toBeTruthy();
    answerSecond?.(noContent());
    await expectLeft();
    expect(seen().slice(before)).toEqual([LOGOUT, CSRF, LOGOUT]);
    expect(assign).not.toHaveBeenCalled();
  },
);

// protects=R3.1: the cookie is asked for once more after a sign-out that failed whatever that asking answers and whether or not it answers: the line is said and the button can be pressed again in each case;
// fails_when=an asking for the cookie that is answered 500, or gets no answer, leaves the button disabled, leaves the line unsaid, or throws an error nobody catches;
// no_claim=requests are stubbed. Where the asking for the cookie fails the next press fails as the first did, which the spec's known limits accept.
test.each([
  ["500", () => json(500, { detail: "Server error" })],
  ["no answer", noAnswer],
] as const)(
  "after a sign-out that failed, an asking for the cookie that ends in %s still says the line",
  async (_name, cookieAnswer) => {
    let started = false;
    const { seen } = await drawnHome({
      // The portal's own first asking is answered; the one after the failed
      // sign-out is the test's.
      [CSRF]: () => {
        if (!started) {
          started = true;
          return noContent();
        }
        return cookieAnswer();
      },
      [LOGOUT]: () => json(403, { detail: "CSRF verification failed." }),
    });
    const before = seen().length;

    await userEvent.click(signOutButton());
    await screen.findByRole("alert");
    expectStayed();
    expect(seen().slice(before)).toEqual([LOGOUT, CSRF]);
  },
);

// protects=C2-9: from the press until the sign-out has ended the button is disabled, so two presses while the first request is away send one request; and the button is disabled on the portal's other page as well while the request is away, since the two facts of a sign-out are the app's and not a page's;
// fails_when=a second press while the first logout is away sends a second logout, as it did; the button is not disabled while the request is away; or the page of where the assessments go, opened while the request is away, offers a button that can be pressed;
// no_claim=requests are stubbed; the second press is made as a person's click, which a disabled button does not take, and as a click event handed to the button itself. The other page is drawn with a reading answered 404, the least that draws its header.
test("two presses while the sign-out is away send one request, and the button is disabled on the other page too", async () => {
  let answer: ((response: Response) => void) | undefined;
  const { seen } = await drawnHome({
    [LOGOUT]: () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  });
  const logouts = () => seen().filter((call) => call === LOGOUT);

  await userEvent.click(signOutButton());
  await vi.waitFor(() => expect(answer).toBeDefined());
  // A second press, as a person's click: nothing more is sent.
  await userEvent.click(signOutButton());
  await settled();
  expect(logouts()).toEqual([LOGOUT]);
  // The button is disabled, and takes no click handed to it either.
  expect(signOutButton().disabled).toBe(true);
  fireEvent.click(signOutButton());
  await settled();
  expect(logouts()).toEqual([LOGOUT]);
  expect(screen.queryByRole("alert")).toBeNull();

  // The other page, while the request is still away.
  await userEvent.click(screen.getByRole("link", { name: TO_THE_DUES }));
  expect(await screen.findByText(NOT_AVAILABLE)).toBeTruthy();
  expect(where()).toBe(DUES);
  expect(signOutButton().disabled).toBe(true);
  await userEvent.click(signOutButton());
  fireEvent.click(signOutButton());
  await settled();
  expect(logouts()).toEqual([LOGOUT]);

  answer?.(noContent());
  await expectLeft();
  expect(logouts()).toEqual([LOGOUT]);
});

// protects=R3.2: the two facts of a sign-out hold on every page of the portal: a sign-out that failed on the page of where the assessments go says its line inside that page's header, with the page still the header's next sibling, the line still stands inside the home's header when the owner goes back, and a press there that is answered 204 leaves;
// fails_when=the page of where the assessments go draws no line or a button that stays disabled after a failed sign-out, the line is lost between the two pages, the line stands outside the bar on either page, so that the page is no longer the bar's next sibling and loses its layout, or the second press, on the home, does not leave;
// no_claim=requests are stubbed. The other page is drawn with a reading answered 404, the least that draws its header.
test("a sign-out that failed on the page of where the assessments go says its line there and on the home", async () => {
  let presses = 0;
  const { seen } = await drawnHome({
    [LOGOUT]: () => {
      presses += 1;
      return presses === 1
        ? json(500, { detail: "Server error" })
        : noContent();
    },
  });
  await userEvent.click(screen.getByRole("link", { name: TO_THE_DUES }));
  expect(await screen.findByText(NOT_AVAILABLE)).toBeTruthy();
  expect(where()).toBe(DUES);
  expect(screen.queryByRole("alert")).toBeNull();
  const before = seen().length;

  await userEvent.click(signOutButton());
  await screen.findByRole("alert");
  expect(where()).toBe(DUES);
  expect(screen.getByText(NOT_AVAILABLE)).toBeTruthy();
  expectTheLine();
  expect(seen().slice(before)).toEqual([LOGOUT, CSRF]);

  // Back on the home the line still stands: it is of the same session.
  await userEvent.click(screen.getByRole("link", { name: TO_THE_HOMES }));
  await screen.findByRole("heading", { name: HOME_HEADING });
  expect(where()).toBe(HOMES);
  expectTheLine();

  await userEvent.click(signOutButton());
  await expectLeft();
});

// protects=C2-10, its first half: a sign-out the server answered 401 leaves as one answered 204 does, since the session is no login of the portal any more and there is nothing to end: the sign-in page of the remembered company, nobody signed in, nothing cached, no line, and no asking for the cookie;
// fails_when=a 401 keeps the owner on the page, says the line of a failed sign-out, asks for the cookie anew, or leaves a reading cached;
// no_claim=requests are stubbed.
test.each([
  ["204", () => noContent()],
  ["401", () => json(401, { detail: "Unauthorized" })],
] as const)(
  "a sign-out answered %s leaves for the sign-in page with nothing cached",
  async (_name, answer) => {
    const { seen, assign } = await drawnHome({ [LOGOUT]: answer });
    const before = seen().length;

    await userEvent.click(signOutButton());
    await expectLeft();
    expect(seen().slice(before)).toEqual([LOGOUT]);
    await settled();
    expect(seen().slice(before)).toEqual([LOGOUT]);
    expect(assign).not.toHaveBeenCalled();
  },
);

// protects=C2-10, its second half: the line of a failed sign-out never stands under another session than the one it was said of: after a sign-out that failed, a reading that is answered 401 leads to the sign-in page, and the page a sign-in then draws has the header with no line;
// fails_when=the line of the failed sign-out is still under the header after the session ended by a 401 and an owner signed in, or the button is still disabled there;
// no_claim=requests are stubbed; the reading that is answered 401 is the one the page of where the assessments go asks.
test("after a sign-out that failed, a reading answered 401 and a sign-in draw the header with no line", async () => {
  let signedIn = true;
  const { seen } = await drawnHome({
    [LOGOUT]: () => json(500, { detail: "Server error" }),
    [ASSESSMENTS]: () =>
      signedIn
        ? json(404, { detail: "Not Found" })
        : json(401, { detail: "Unauthorized" }),
    [LOGIN]: () => {
      signedIn = true;
      return json(200, OWNER);
    },
  });

  await userEvent.click(signOutButton());
  await screen.findByRole("alert");
  expectStayed();

  // The session ends on the server, and the next reading says so.
  signedIn = false;
  await userEvent.click(screen.getByRole("link", { name: TO_THE_DUES }));
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  expect(screen.queryByRole("alert")).toBeNull();

  await userEvent.type(screen.getByLabelText("Email"), OWNER.email);
  await userEvent.type(screen.getByLabelText("Password"), A_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await screen.findByRole("heading", { name: HOME_HEADING });
  expect(where()).toBe(HOMES);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText(NOT_SIGNED_OUT)).toBeNull();
  const header = screen.getByRole("banner");
  expect(header.nextElementSibling).toBe(screen.getByRole("main"));
  expect(signOutButton().disabled).toBe(false);
  // The failed sign-out asked for the cookie once more, and nothing since
  // asked who is signed in.
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
});

// protects=round 2, item 2: a sign-out says that it failed only where, since its press, no `leave()` was made and no sign-in was answered: where the session ends by a reading's 401 and an owner signs in while the cookie is still asked for after the failed sign-out, the asking's answer sets no line under the new session's header;
// fails_when=the line is said when the cookie's asking ends, whatever became of the session since the press, so that "Could not sign out. …" stands under a session it was not said of, as it did; or the button stays disabled once the sign-out has ended;
// no_claim=requests are stubbed; the order of the answers is the test's own. The two things that end the old session here, the leaving and the sign-in, are not told apart: either alone keeps the line away.
test("a session that ended and a sign-in that was answered while the cookie is asked for leave no line under the new session", async () => {
  let signedIn = true;
  let cookies = 0;
  let answerCookie: ((response: Response) => void) | undefined;
  await drawnHome({
    // The portal's own first asking for the cookie is answered; the one
    // after the failed sign-out waits for the test.
    [CSRF]: () => {
      cookies += 1;
      if (cookies !== 2) {
        return noContent();
      }
      return new Promise<Response>((resolve) => {
        answerCookie = resolve;
      });
    },
    [LOGOUT]: () => json(500, { detail: "Server error" }),
    [ASSESSMENTS]: () =>
      signedIn
        ? json(404, { detail: "Not Found" })
        : json(401, { detail: "Unauthorized" }),
    [LOGIN]: () => {
      signedIn = true;
      return json(200, OWNER);
    },
  });

  await userEvent.click(signOutButton());
  await vi.waitFor(() => expect(answerCookie).toBeDefined());
  expect(screen.queryByRole("alert")).toBeNull();

  // The session ends on the server, the next reading says so, and the
  // owner signs in again: a new session.
  signedIn = false;
  await userEvent.click(screen.getByRole("link", { name: TO_THE_DUES }));
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  await userEvent.type(screen.getByLabelText("Email"), OWNER.email);
  await userEvent.type(screen.getByLabelText("Password"), A_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await screen.findByRole("heading", { name: HOME_HEADING });
  expect(where()).toBe(HOMES);

  // The cookie's asking is answered now, and the old sign-out has ended.
  answerCookie?.(noContent());
  await vi.waitFor(() => expect(signOutButton().disabled).toBe(false));
  await settled();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText(NOT_SIGNED_OUT)).toBeNull();
  expect(screen.getByRole("banner").nextElementSibling).toBe(
    screen.getByRole("main"),
  );
  expect(screen.getByRole("heading", { name: HOME_HEADING })).toBeTruthy();
});

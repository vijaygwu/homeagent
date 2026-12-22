// A sign-in or a sign-out in another tab, in the owner's portal
// (docs/specs/c2-a-second-round-of-repairs.md, R4). The tabs of a browser
// share one session, and no answer of the portal names a login, so the
// tabs tell each other: a word with no data on a `BroadcastChannel`, from
// the tab where a sign-in, a password set by a link or a sign-out was
// answered. A tab that hears it forgets what it cached and asks who is
// signed in before it draws anything, and goes nowhere by itself.
//
// A second tab is, in these tests, a second channel object of the
// portal's name: Vitest runs this file in a process of its own, and the
// process's `BroadcastChannel` hands a word to every other open object of
// that name and never to the one that posted it, as a browser's does.
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { beforeEach, expect, onTestFinished, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { Root } from "../Root";
import { json, noContent, renderAt, stubFetch } from "../test/helpers";
import type { PortalMe, PortalUnit } from "./client";
import { PORTAL_DATA_KEY, PORTAL_SESSION_KEY } from "./session";

// What the browser remembers is each test's own.
beforeEach(() => {
  window.localStorage.clear();
  window.sessionStorage.clear();
});

// The channel's name and its one word, as the spec writes them.
const CHANNEL = "homeagent.portal.session";
const WORD = "changed";

// Made up for these tests: two logins of one company, and a second company.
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
const SECOND: PortalMe = {
  ...OWNER,
  person: {
    id: "01960000-0000-7000-8000-0000000000c2",
    full_name: "Robin Avery",
  },
  email: "robin@example.com",
};
const OTHER_COMPANY = "01960000-0000-7000-8000-00000000000b";
// Made up: no token and no password of any server.
const TOKEN = "made-up:for-the:test";
const A_PASSWORD = "made-up-pass-for-test";

const ASSOCIATION = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Alder Association 1",
};

/** A home with no account opened: the home page reads nothing more for
 * it. */
function homeOf(number: number): PortalUnit {
  return {
    unit: {
      id: `01960000-0000-7000-8000-0000000000b${number}`,
      label: `${number}01`,
      street: `${number}01 Alder Way`,
      city: "Springfield",
      postal_code: "00000",
    },
    association: ASSOCIATION,
    owned_since: "2025-01-01",
    has_ledger: false,
    balance_cents: 0,
    brought_forward_cents: 0,
  };
}

// One home of each login, and the heading the home page draws for each.
const FIRST_HOME = homeOf(1);
const SECOND_HOME = homeOf(2);
const FIRST_HEADING = "101 Alder Way";
const SECOND_HEADING = "201 Alder Way";

/** The homes of a login, as the server answers them. */
function homesOf(who: PortalMe): Response {
  return json(200, {
    as_of: "2025-02-28",
    items: [who === OWNER ? FIRST_HOME : SECOND_HOME],
  });
}

// The address of the pages in these tests, made up.
const ORIGIN = "https://homes.example.com";
const HOMES = "/portal";
const ACTIVATE_PAGE = "/portal/activate";
const SIGN_IN = `/portal/signin/${OWNER.company.id}`;
const OTHER_SIGN_IN = `/portal/signin/${OTHER_COMPANY}`;
const REMEMBERED = "portal.company";

const CSRF = "GET /api/auth/csrf";
const ME = "GET /api/portal/me";
const UNITS = "GET /api/portal/units";
// What the owner's home asks as it is drawn: the homes, and what the owner
// asked and asked to change.
const HOME_ASKS = [
  UNITS,
  "GET /api/portal/questions?limit=50",
  "GET /api/portal/architectural-requests?limit=50",
];
const ASSESSMENTS = `GET /api/portal/associations/${ASSOCIATION.id}/assessments`;
const LOGIN = "POST /api/portal/login";
const LOGOUT = "POST /api/portal/logout";
const INVITE = "POST /api/portal/invite";
const ACTIVATE = "POST /api/portal/activate";

const LOADING = "Loading…";
const NOT_LOADED = "Could not load. Reload the page to try again.";
const NOT_SIGNED_OUT =
  "Could not sign out. You may still be signed in. Try again.";
// The link from the home to the page of where the assessments go.
const TO_THE_DUES = "Where the assessments go";

// The key the home reads the owner's homes under.
const READING = [PORTAL_DATA_KEY, "units"];

type Answer = Response | Promise<Response>;
type Routes = Record<string, (request: Request) => Answer>;

const UNAUTHORIZED = () => json(401, { detail: "Unauthorized" });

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

/** An answer the test gives when it chooses to. */
function heldBack() {
  const waiting: ((response: Response) => void)[] = [];
  return {
    route: () =>
      new Promise<Response>((resolve) => {
        waiting.push(resolve);
      }),
    /** How many requests wait for their answer. */
    count: () => waiting.length,
    /** Answer the request that has waited longest. */
    answer: (response: Response) => {
      const first = waiting.shift();
      if (first === undefined) {
        throw new Error("no request waits for an answer");
      }
      first(response);
    },
  };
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

/** The headings of the homes the page draws, from the top. */
function homes(): string[] {
  return screen
    .queryAllByRole("heading", { level: 1 })
    .map((heading) => heading.textContent ?? "");
}

/** The keys of everything the cache holds. */
function cached(): unknown[] {
  return queryClient
    .getQueryCache()
    .getAll()
    .map((query) => query.queryKey);
}

/** Long enough for a request that was going to be made to have been made,
 * and for a word that was posted to have been handed on. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

/** A second tab of the browser, as far as the portal can tell: another
 * channel object of the portal's name, which keeps what it hears and can
 * say the word. It is closed when the test ends. */
function secondTab() {
  const channel = new BroadcastChannel(CHANNEL);
  const heard: unknown[] = [];
  channel.onmessage = (event: MessageEvent) => {
    heard.push(event.data);
  };
  onTestFinished(() => channel.close());
  return { heard, say: () => channel.postMessage(WORD) };
}

/** What the browser's two storages hold: the names of their keys. */
function stored(): { local: string[]; session: string[] } {
  const names = (storage: Storage) =>
    Array.from({ length: storage.length }, (_, at) => storage.key(at) ?? "");
  return {
    local: names(window.localStorage),
    session: names(window.sessionStorage),
  };
}

async function signIn(email: string) {
  await userEvent.type(screen.getByLabelText("Email"), email);
  await userEvent.type(screen.getByLabelText("Password"), A_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
}

async function setPassword() {
  await userEvent.type(screen.getByLabelText("Password"), A_PASSWORD);
  await userEvent.type(screen.getByLabelText("Repeat password"), A_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
}

/** The first login's home, drawn and read, in a browser that remembers the
 * company. `routes` are the test's own answers. */
async function firstLoginsHome(routes: Routes) {
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  const assign = stubLocation(HOMES);
  const stub = stubFetch({ [CSRF]: () => noContent(), ...routes });
  renderRoot(HOMES);
  await vi.waitFor(() => expect(homes()).toEqual([FIRST_HEADING]));
  expect(screen.getByText("Casey Morgan")).toBeTruthy();
  return { ...stub, assign };
}

// protects=what every test of this file rests on: a second tab is a second channel object of the portal's name, which is sound only while this file runs in a process of its own. Vitest's pool of forks gives each file one. Under a pool of threads the files of tests would share one process, and Node's `BroadcastChannel` would carry one file's words into another: the words this portal's other files of tests post as they sign in and out would be heard here, and this file's there;
// fails_when=this file runs in a worker thread and not on a process's main thread, as it does under `--pool=threads`;
// no_claim=one fact of the process is read, `isMainThread` of `node:worker_threads`. That no other file of tests runs in this process beside this one is Vitest's own word for its pool of forks, and was read once, as the piece was built, from two files that ran side by side and heard nothing of each other.
test("this file runs in a process of its own, where no other file's words reach it", () => {
  const node = globalThis as unknown as {
    process: {
      getBuiltinModule(name: "node:worker_threads"): { isMainThread: boolean };
    };
  };
  expect(
    node.process.getBuiltinModule("node:worker_threads").isMainThread,
  ).toBe(true);
});

// protects=C2-11: where a second login signs in in another tab, a tab that shows the first login's home hears the word, forgets what it cached and asks who is signed in before it reads or draws anything else, and then draws the second login's name with the second login's homes, at the address it stood at; at no moment does a home of the second login stand under the first login's name;
// fails_when=the tab asks nothing when a word is posted, as before this piece; it reads the homes before it knows who is signed in; it keeps the first login's page, a cached reading or the first login's name on the screen while it asks; a home of the second login is drawn while the first login's name is in the page; or the tab goes to another address;
// no_claim=requests are stubbed, and the second tab is a second channel object in this file's own process: that a browser hands a word from one page to another is the browser file's (C2-16). Between the server's sign-in and the word a press in the first tab still reads the second login's rows under the first name: a known limit.
test("a word of another tab draws the page anew under the login then signed in, and asks who that is first", async () => {
  let who = OWNER;
  const me = heldBack();
  let holdMe = false;
  const { seen } = await firstLoginsHome({
    [ME]: () => (holdMe ? me.route() : json(200, who)),
    [UNITS]: () => homesOf(who),
  });
  // Everything the page draws from here on is watched: a home of the
  // second login under the first login's name.
  const wrong: string[] = [];
  const observer = new MutationObserver(() => {
    const text = document.body.textContent ?? "";
    if (text.includes(SECOND_HEADING) && text.includes("Casey Morgan")) {
      wrong.push(text);
    }
  });
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
  });
  onTestFinished(() => observer.disconnect());
  const tab = secondTab();
  const before = seen().length;

  // The second login signs in in the other tab, which says so.
  who = SECOND;
  holdMe = true;
  tab.say();
  await vi.waitFor(() => expect(me.count()).toBe(1));
  // Who is signed in is asked, and until that is answered nothing else is
  // read, nothing of the first login is drawn and nothing is cached.
  await settled();
  expect(seen().slice(before)).toEqual([CSRF, ME]);
  expect(screen.getByText(LOADING)).toBeTruthy();
  expect(screen.queryByRole("banner")).toBeNull();
  expect(screen.queryByText("Casey Morgan")).toBeNull();
  expect(homes()).toEqual([]);
  expect(cached()).toEqual([PORTAL_SESSION_KEY]);
  expect(where()).toBe(HOMES);

  me.answer(json(200, SECOND));
  await vi.waitFor(() => expect(homes()).toEqual([SECOND_HEADING]));
  expect(screen.getByText("Robin Avery")).toBeTruthy();
  expect(screen.queryByText("Casey Morgan")).toBeNull();
  expect(where()).toBe(HOMES);
  expect(seen().slice(before)).toEqual([CSRF, ME, ...HOME_ASKS]);
  expect(wrong).toEqual([]);
  // The tab said nothing itself: it heard, and did not sign anybody in.
  expect(tab.heard).toEqual([]);
});

// protects=C2-12, its first half: where the session was ended in another tab, a tab that shows a login's home hears the word, asks who is signed in, is answered that nobody is, and stands at the sign-in page of the company the browser remembers, with nothing cached;
// fails_when=the tab keeps the login's page after the word, keeps a reading in its cache, or is led to another sign-in page than the remembered company's;
// no_claim=requests are stubbed, and the second tab is a second channel object in this file's own process.
test("a word with nobody signed in leads to the sign-in page of the remembered company, with nothing cached", async () => {
  let who: PortalMe | null = OWNER;
  const { seen } = await firstLoginsHome({
    [ME]: () => (who ? json(200, who) : UNAUTHORIZED()),
    [UNITS]: () => (who ? homesOf(who) : UNAUTHORIZED()),
  });
  queryClient.setQueryData(["left-by-someone"], "anything");
  const tab = secondTab();
  const before = seen().length;

  who = null;
  tab.say();
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  expect(screen.queryByText("Casey Morgan")).toBeNull();
  expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toBeNull();
  expect(cached()).toEqual([PORTAL_SESSION_KEY]);
  await settled();
  expect(seen().slice(before)).toEqual([CSRF, ME]);
  expect(tab.heard).toEqual([]);
});

// protects=C2-12, its second half: a word sends a tab nowhere by itself: a tab that stands at the sign-in page of one company, in a browser that remembers another, stays at that address when it hears a word and nobody is signed in;
// fails_when=a tab that hears a word goes to the portal's first page, from where a visitor with no session is led to the remembered company's sign-in page, which is another company's;
// no_claim=requests are stubbed. What was typed into the sign-in page is lost when the page is drawn anew, which the spec's known limits accept.
test("a tab at the sign-in page of one company, with another remembered, stays there when it hears a word", async () => {
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  stubLocation(OTHER_SIGN_IN);
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: UNAUTHORIZED,
  });
  renderRoot(OTHER_SIGN_IN);
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(OTHER_SIGN_IN);
  const tab = secondTab();
  const before = seen().length;

  tab.say();
  await vi.waitFor(() => expect(seen().slice(before)).toEqual([CSRF, ME]));
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  await settled();
  expect(where()).toBe(OTHER_SIGN_IN);
  expect(seen().slice(before)).toEqual([CSRF, ME]);
  expect(window.localStorage.getItem(REMEMBERED)).toBe(OWNER.company.id);
});

// protects=R4.4: where the asking a word started fails, the tab says what the portal says for a failure, in the place of the page, and draws nothing of the login it showed;
// fails_when=an asking that is answered 500 after a word leaves the first login's page on the screen, or leaves the tab at "Loading…" for good;
// no_claim=requests are stubbed.
test("where the asking a word started fails, the tab shows the text for a failure", async () => {
  let fails = false;
  await firstLoginsHome({
    [ME]: () =>
      fails ? json(500, { detail: "Server error" }) : json(200, OWNER),
    [UNITS]: () => homesOf(OWNER),
  });
  const tab = secondTab();

  fails = true;
  tab.say();
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(screen.queryByText("Casey Morgan")).toBeNull();
  expect(homes()).toEqual([]);
  expect(where()).toBe(HOMES);
});

// protects=R3.2 and R4.4: the line of a failed sign-out goes when the tab hears a word, so that it never stands under another session than the one it was said of;
// fails_when=the page that is drawn anew after a word, under whoever is then signed in, still holds "Could not sign out. …" under its header;
// no_claim=requests are stubbed.
test("a word takes the line of a failed sign-out away", async () => {
  let who = OWNER;
  await firstLoginsHome({
    [ME]: () => json(200, who),
    [UNITS]: () => homesOf(who),
    [LOGOUT]: () => json(500, { detail: "Server error" }),
  });
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_SIGNED_OUT);
  const tab = secondTab();

  who = SECOND;
  tab.say();
  await vi.waitFor(() => expect(homes()).toEqual([SECOND_HEADING]));
  expect(screen.getByText("Robin Avery")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText(NOT_SIGNED_OUT)).toBeNull();
});

// protects=C2-13 and C2-17: a sign-in that was answered and a sign-out that was answered 204 or 401 each post one word, which another tab receives; a sign-out that failed, and a session that a reading found ended, post none; a tab never hears itself: once the other tab has the word, the tab has sent the requests it sent before this piece and no other; and the browser's storage holds the company's id under the portal's one key and nothing else;
// fails_when=a sign-in or a sign-out that was answered posts no word, or two; a failed sign-out or a reading's 401 posts one; the tab that posted asks who is signed in, or reads its page a second time, on its own word; or the word, or anything else, is written to the browser's local or session storage;
// no_claim=requests are stubbed, and the other tab is a second channel object in this file's own process. That the word carries no data is held by what the other tab receives, the text `changed` and nothing beside it.
test("a sign-in and a sign-out that were answered each post one word, and the tab does not hear itself", async () => {
  let who: PortalMe | null = null;
  let logoutAnswers = 204;
  let readingsEnd = false;
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  stubLocation(SIGN_IN);
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => (who ? json(200, who) : UNAUTHORIZED()),
    [UNITS]: () => (who ? homesOf(who) : UNAUTHORIZED()),
    [ASSESSMENTS]: () =>
      readingsEnd ? UNAUTHORIZED() : json(404, { detail: "Not Found" }),
    [LOGIN]: () => {
      who = OWNER;
      return json(200, OWNER);
    },
    [LOGOUT]: () => {
      if (logoutAnswers === 204) {
        who = null;
        return noContent();
      }
      return json(logoutAnswers, { detail: "No" });
    },
  });
  renderRoot(SIGN_IN);
  await screen.findByRole("heading", { name: "Sign in" });
  const tab = secondTab();
  const wanted = [CSRF, ME];
  expect(seen()).toEqual(wanted);

  // A sign-in: one word, and the page is read once.
  await signIn(OWNER.email);
  await vi.waitFor(() => expect(homes()).toEqual([FIRST_HEADING]));
  await vi.waitFor(() => expect(tab.heard).toEqual([WORD]));
  await settled();
  wanted.push(LOGIN, ...HOME_ASKS);
  expect(seen()).toEqual(wanted);
  expect(tab.heard).toEqual([WORD]);

  // A sign-out that failed: no word.
  logoutAnswers = 500;
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  await screen.findByRole("alert");
  await settled();
  wanted.push(LOGOUT, CSRF);
  expect(seen()).toEqual(wanted);
  expect(tab.heard).toEqual([WORD]);

  // A sign-out answered 204: one word more.
  logoutAnswers = 204;
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  await screen.findByRole("heading", { name: "Sign in" });
  await vi.waitFor(() => expect(tab.heard).toEqual([WORD, WORD]));
  await settled();
  wanted.push(LOGOUT);
  expect(seen()).toEqual(wanted);

  // A sign-in again, and a sign-out answered 401: one word each.
  await signIn(OWNER.email);
  await vi.waitFor(() => expect(homes()).toEqual([FIRST_HEADING]));
  await vi.waitFor(() => expect(tab.heard).toEqual([WORD, WORD, WORD]));
  logoutAnswers = 401;
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  await screen.findByRole("heading", { name: "Sign in" });
  await vi.waitFor(() => expect(tab.heard).toEqual([WORD, WORD, WORD, WORD]));
  await settled();
  wanted.push(LOGIN, ...HOME_ASKS, LOGOUT);
  expect(seen()).toEqual(wanted);

  // A sign-in once more, and a reading that finds the session ended: the
  // tab leaves, and says nothing of it.
  await signIn(OWNER.email);
  await vi.waitFor(() => expect(homes()).toEqual([FIRST_HEADING]));
  await vi.waitFor(() => expect(tab.heard).toHaveLength(5));
  readingsEnd = true;
  await userEvent.click(screen.getByRole("link", { name: TO_THE_DUES }));
  await screen.findByRole("heading", { name: "Sign in" });
  await settled();
  wanted.push(LOGIN, ...HOME_ASKS, ASSESSMENTS);
  expect(seen()).toEqual(wanted);
  expect(tab.heard).toEqual([WORD, WORD, WORD, WORD, WORD]);

  // The storage holds what it held before this piece.
  expect(stored()).toEqual({ local: [REMEMBERED], session: [] });
});

// protects=C2-13 and C2-17, for the page a link opens: once the link has set a password and the session is set, the page posts one word, before it goes to the portal's first page; the tab's own signed pages, which open their channel after that, do not hear it; and the storage holds the portal's one key;
// fails_when=a password set by a link posts no word, or two; the tab asks who is signed in a second time, on its own word; or anything beside the company's id is kept in the browser's storage;
// no_claim=requests are stubbed, and the other tab is a second channel object in this file's own process. The page a link opens does not listen, which the next test's count of channels holds.
test("a password set by a link posts one word, which the tab's own pages do not hear", async () => {
  stubLocation(ACTIVATE_PAGE);
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: UNAUTHORIZED,
    [INVITE]: () =>
      json(200, { full_name: OWNER.person.full_name, email: OWNER.email }),
    [ACTIVATE]: () => json(200, OWNER),
    [UNITS]: () => homesOf(OWNER),
  });
  renderRoot(`${ACTIVATE_PAGE}#token=${TOKEN}`);
  await screen.findByRole("heading", {
    name: `Set a password for ${OWNER.email}`,
  });
  const tab = secondTab();
  // A word while the link's page is shown changes nothing there: the page
  // is the same whoever is signed in, and does not listen.
  const before = seen().length;
  tab.say();
  await settled();
  expect(seen().slice(before)).toEqual([]);
  expect(
    screen.getByRole("heading", { name: `Set a password for ${OWNER.email}` }),
  ).toBeTruthy();

  await setPassword();
  await vi.waitFor(() => expect(homes()).toEqual([FIRST_HEADING]));
  expect(where()).toBe(HOMES);
  await vi.waitFor(() => expect(tab.heard).toEqual([WORD]));
  await settled();
  expect(tab.heard).toEqual([WORD]);
  expect(seen()).toEqual([CSRF, ME, INVITE, ACTIVATE, ...HOME_ASKS]);
  expect(stored()).toEqual({ local: [REMEMBERED], session: [] });
});

/** The whole way of an owner, as it was before this piece: a password set
 * by a link, the homes read, a sign-out, a sign-in and the homes read
 * again. */
async function theWholeWay() {
  let who: PortalMe | null = null;
  stubLocation(ACTIVATE_PAGE);
  const stub = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => (who ? json(200, who) : UNAUTHORIZED()),
    [INVITE]: () =>
      json(200, { full_name: OWNER.person.full_name, email: OWNER.email }),
    [ACTIVATE]: () => {
      who = OWNER;
      return json(200, OWNER);
    },
    [UNITS]: () => (who ? homesOf(who) : UNAUTHORIZED()),
    [LOGOUT]: () => {
      who = null;
      return noContent();
    },
    [LOGIN]: () => {
      who = OWNER;
      return json(200, OWNER);
    },
  });
  const view = renderRoot(`${ACTIVATE_PAGE}#token=${TOKEN}`);
  await screen.findByRole("heading", {
    name: `Set a password for ${OWNER.email}`,
  });
  return {
    ...stub,
    view,
    /** From the link's page to the homes read after a second sign-in. */
    async walk(afterThePassword: () => void = () => undefined) {
      await setPassword();
      await vi.waitFor(() => expect(homes()).toEqual([FIRST_HEADING]));
      expect(where()).toBe(HOMES);
      afterThePassword();
      await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
      await screen.findByRole("heading", { name: "Sign in" });
      expect(where()).toBe(SIGN_IN);
      await signIn(OWNER.email);
      await vi.waitFor(() => expect(homes()).toEqual([FIRST_HEADING]));
      expect(where()).toBe(HOMES);
      await settled();
    },
  };
}

// The requests of the whole way, which are the requests of before this
// piece: the portal starts once, and asks who is signed in once.
const THE_WHOLE_WAY = [
  CSRF,
  ME,
  INVITE,
  ACTIVATE,
  ...HOME_ASKS,
  LOGOUT,
  LOGIN,
  ...HOME_ASKS,
];

// protects=C2-14, its first half: in a window with no `BroadcastChannel`, and in one whose `BroadcastChannel` cannot be made, the portal sets a password by a link, reads, signs out and signs in as it did before this piece, sends the same requests and raises nothing: a tab then hears nothing and tells nothing;
// fails_when=a channel is made with no guard, so that a window without one, or one that refuses, breaks the page a link opens, the sign-in or the sign-out, or leaves an error nobody caught;
// no_claim=requests are stubbed. The window's `BroadcastChannel` is replaced for the test's length: nothing, and a class whose making throws.
test.each([
  ["no BroadcastChannel", undefined],
  [
    "a BroadcastChannel whose making throws",
    class {
      constructor() {
        throw new Error("no channel in this window");
      }
    },
  ],
] as const)(
  "with %s the portal works as it did and raises nothing",
  async (_name, standIn) => {
    vi.stubGlobal("BroadcastChannel", standIn);
    const raised: unknown[] = [];
    const keep = (event: ErrorEvent | PromiseRejectionEvent) => {
      raised.push("reason" in event ? event.reason : event.error);
    };
    window.addEventListener("error", keep);
    window.addEventListener("unhandledrejection", keep);
    onTestFinished(() => {
      window.removeEventListener("error", keep);
      window.removeEventListener("unhandledrejection", keep);
    });

    const way = await theWholeWay();
    await way.walk();
    expect(way.seen()).toEqual(THE_WHOLE_WAY);
    expect(raised).toEqual([]);
    expect(stored()).toEqual({ local: [REMEMBERED], session: [] });
  },
);

// protects=C2-14, its second half, and decision 4's last sentence: a channel is open only while the signed pages are drawn, but for the moment in which the page a link opens posts its one word: while the link's page is shown none is open; the link's page makes one, posts the word on it and closes it; the signed pages then hold one open, on which the tab's own words are posted; and once the app is unmounted every channel that was made is closed;
// fails_when=a channel is left open when the app is unmounted; the link's page keeps one open or listens on one; the signed pages hold two at once; a channel is made under another name than the portal's; a word is posted on a channel that was closed; or a word is posted on another object than the one the tab listens on, so that the tab would hear itself;
// no_claim=the window's `BroadcastChannel` is replaced by a stand-in that counts what was made and what was closed and hands no word on: what a real one does with a word is the tests' above.
test("every channel the portal makes is closed, and none is open while the link's page is shown", async () => {
  type Made = {
    name: string;
    closed: boolean;
    posted: unknown[];
    listens: () => boolean;
  };
  const made: Made[] = [];
  class Counted {
    onmessage: ((event: MessageEvent) => void) | null = null;
    private readonly record: Made;
    constructor(name: string) {
      this.record = {
        name,
        closed: false,
        posted: [],
        listens: () => this.onmessage !== null,
      };
      made.push(this.record);
    }
    postMessage(data: unknown) {
      if (this.record.closed) {
        throw new Error("a word was posted on a channel that was closed");
      }
      this.record.posted.push(data);
    }
    close() {
      this.record.closed = true;
    }
  }
  vi.stubGlobal("BroadcastChannel", Counted);
  const open = () => made.filter((channel) => !channel.closed);

  const way = await theWholeWay();
  // The link's page is shown: no channel is open, and none listens.
  expect(open()).toEqual([]);
  expect(made.filter((channel) => channel.listens())).toEqual([]);
  let afterThePassword: Made[] = [];
  await way.walk(() => {
    afterThePassword = [...made];
  });
  // After the password was set: the link's page made one channel, posted
  // its word on it and closed it, and the signed pages hold one, open.
  const [ofTheLink, ofThePages] = afterThePassword.slice(-2);
  expect(ofTheLink?.posted).toEqual([WORD]);
  expect(ofTheLink?.listens()).toBe(false);
  expect(ofThePages?.listens()).toBe(true);
  // At the end of the way the signed pages still hold that one, and it
  // carries the tab's own two words, the sign-out's and the sign-in's.
  expect(open()).toEqual([ofThePages]);
  expect(ofThePages?.posted).toEqual([WORD, WORD]);
  expect(ofTheLink?.closed).toBe(true);
  for (const channel of made) {
    expect(channel.name).toBe(CHANNEL);
  }
  expect(way.seen()).toEqual(THE_WHOLE_WAY);

  way.view.unmount();
  expect(made.length).toBeGreaterThanOrEqual(2);
  expect(open()).toEqual([]);
});

// protects=C2-15, for a sign-in: a sign-in that is answered while an asking a word started is on its way leaves the login just set in its place: the older answer, whether it names nobody or another login, does not replace it; and where the older asking is answered 401, the reading the new login's page has begun is not taken away;
// fails_when=`signedIn` sets the session without cancelling the asking, so that the older answer signs the new login out or puts another login in its place; or an asking that was cancelled still forgets what is cached when it is answered 401, so that the new login's reading is removed while it is on its way and its homes never come;
// no_claim=requests are stubbed; the order of the answers is the test's own. The sign-in was sent before the word was heard: while a tab asks who is signed in it draws no form to send one from.
test.each([
  ["401", UNAUTHORIZED],
  ["the first login", () => json(200, OWNER)],
] as const)(
  "a sign-in answered while an asking is on its way stays, where the older asking answers %s",
  async (_name, olderAnswer) => {
    const me = heldBack();
    const login = heldBack();
    const units = heldBack();
    let started = false;
    window.localStorage.setItem(REMEMBERED, OWNER.company.id);
    stubLocation(SIGN_IN);
    const { seen } = stubFetch({
      [CSRF]: () => noContent(),
      // The portal's first asking is answered that nobody is signed in; the
      // one a word starts waits for the test.
      [ME]: () => {
        if (!started) {
          started = true;
          return UNAUTHORIZED();
        }
        return me.route();
      },
      [LOGIN]: login.route,
      [UNITS]: units.route,
    });
    renderRoot(SIGN_IN);
    await screen.findByRole("heading", { name: "Sign in" });
    const tab = secondTab();

    // The sign-in is sent, and before it is answered a word arrives.
    await signIn(SECOND.email);
    await vi.waitFor(() => expect(login.count()).toBe(1));
    tab.say();
    await vi.waitFor(() => expect(me.count()).toBe(1));
    // The asking is on its way; the tab draws that it waits, in a turn of
    // its own after the word.
    expect(await screen.findByText(LOADING)).toBeTruthy();

    // The sign-in is answered: the second login's page, whose reading
    // begins.
    login.answer(json(200, SECOND));
    expect(await screen.findByText("Robin Avery")).toBeTruthy();
    await vi.waitFor(() => expect(units.count()).toBe(1));
    expect(where()).toBe(HOMES);

    // The older asking is answered now.
    me.answer(olderAnswer());
    await settled();
    expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toEqual(SECOND);
    expect(screen.getByText("Robin Avery")).toBeTruthy();
    expect(screen.queryByText("Casey Morgan")).toBeNull();
    expect(where()).toBe(HOMES);
    // The reading that has begun is still the page's: it is in the cache,
    // and its answer is drawn when it comes.
    expect(
      queryClient.getQueryCache().find({ queryKey: READING }),
    ).toBeDefined();
    units.answer(homesOf(SECOND));
    await vi.waitFor(() => expect(homes()).toEqual([SECOND_HEADING]));
    expect(seen()).toEqual([CSRF, ME, LOGIN, CSRF, ME, ...HOME_ASKS]);
  },
);

// protects=C2-15, for a sign-out: a sign-out that is answered while an asking a word started is on its way leaves nobody signed in: where the older asking then answers with a login, that answer is not taken;
// fails_when=`leave()` sets the session to nobody without cancelling the asking, so that the older answer signs the login in again in a tab whose session the server has ended;
// no_claim=requests are stubbed; the order of the answers is the test's own. The sign-out was sent before the word was heard.
test("a sign-out answered while an asking is on its way leaves nobody signed in, whatever the older asking answers", async () => {
  const me = heldBack();
  const logout = heldBack();
  let started = false;
  await firstLoginsHome({
    [ME]: () => {
      if (!started) {
        started = true;
        return json(200, OWNER);
      }
      return me.route();
    },
    [UNITS]: () => homesOf(OWNER),
    [LOGOUT]: logout.route,
  });
  const tab = secondTab();

  // The sign-out is sent, and before it is answered a word arrives.
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  await vi.waitFor(() => expect(logout.count()).toBe(1));
  tab.say();
  await vi.waitFor(() => expect(me.count()).toBe(1));
  // The asking is on its way; the tab draws that it waits, in a turn of
  // its own after the word.
  expect(await screen.findByText(LOADING)).toBeTruthy();

  logout.answer(noContent());
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);

  // The older asking is answered with the login whose session has ended.
  me.answer(json(200, OWNER));
  await settled();
  expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toBeNull();
  expect(screen.getByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(screen.queryByText("Casey Morgan")).toBeNull();
  expect(where()).toBe(SIGN_IN);
  expect(cached()).toEqual([PORTAL_SESSION_KEY]);
});

/** The button "Sign out" of the header. */
function signOutButton(): HTMLButtonElement {
  return screen.getByRole("button", { name: "Sign out" }) as HTMLButtonElement;
}

// protects=round 2, item 2: the line of a failed sign-out is said only of the session its press was made under: where a word of another tab is heard while the sign-out's request is away, and the request is then answered as failed, no line stands under the login the asking then gives; the button can be pressed again;
// fails_when=a sign-out that was sent under one login's session and fails after a word was heard says "Could not sign out. …" under the header of the login then signed in, as it did; or the button stays disabled once the sign-out has ended;
// no_claim=requests are stubbed, and the second tab is a second channel object in this file's own process; the order of the word and the answer is the test's own. Whether the server ended the first login's session is not known to the page: the second login's page is drawn as the asking answered.
test("a word heard while a sign-out is away leaves no line under the login then signed in, though the sign-out then fails", async () => {
  let who = OWNER;
  const logout = heldBack();
  const { seen } = await firstLoginsHome({
    [ME]: () => json(200, who),
    [UNITS]: () => homesOf(who),
    [LOGOUT]: logout.route,
  });
  const tab = secondTab();
  const before = seen().length;

  // The sign-out is sent, and before it is answered the second login signs
  // in in the other tab, which says so.
  await userEvent.click(signOutButton());
  await vi.waitFor(() => expect(logout.count()).toBe(1));
  who = SECOND;
  tab.say();
  await vi.waitFor(() => expect(homes()).toEqual([SECOND_HEADING]));
  expect(screen.getByText("Robin Avery")).toBeTruthy();
  expect(signOutButton().disabled).toBe(true);

  // The sign-out is answered now, as failed, and the cookie is asked for.
  logout.answer(json(500, { detail: "Server error" }));
  await vi.waitFor(() => expect(signOutButton().disabled).toBe(false));
  await settled();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText(NOT_SIGNED_OUT)).toBeNull();
  expect(screen.getByText("Robin Avery")).toBeTruthy();
  expect(homes()).toEqual([SECOND_HEADING]);
  expect(seen().slice(before)).toEqual([LOGOUT, CSRF, ME, ...HOME_ASKS, CSRF]);
});

// protects=round 2, item 2: the same where the word is heard later, while the cookie is asked for after the sign-out was answered as failed: the asking's answer sets no line under the login then signed in;
// fails_when=the line is said when the cookie's asking ends, whatever was heard since the press, so that it stands under the header of another login than the one it was said of, as it did;
// no_claim=requests are stubbed, and the second tab is a second channel object in this file's own process; the order of the word and the answers is the test's own.
test("a word heard while the cookie is asked for after a failed sign-out leaves no line under the login then signed in", async () => {
  let who = OWNER;
  const cookie = heldBack();
  let cookies = 0;
  const { seen } = await firstLoginsHome({
    // The portal's own first asking for the cookie is answered; the one
    // after the failed sign-out waits for the test; the one a word starts
    // is answered.
    [CSRF]: () => {
      cookies += 1;
      return cookies === 2 ? cookie.route() : noContent();
    },
    [ME]: () => json(200, who),
    [UNITS]: () => homesOf(who),
    [LOGOUT]: () => json(500, { detail: "Server error" }),
  });
  const tab = secondTab();
  const before = seen().length;

  await userEvent.click(signOutButton());
  await vi.waitFor(() => expect(cookie.count()).toBe(1));
  expect(screen.queryByRole("alert")).toBeNull();

  // The second login signs in in the other tab, which says so.
  who = SECOND;
  tab.say();
  await vi.waitFor(() => expect(homes()).toEqual([SECOND_HEADING]));
  expect(screen.getByText("Robin Avery")).toBeTruthy();

  // The cookie's asking is answered now, and the sign-out has ended.
  cookie.answer(noContent());
  await vi.waitFor(() => expect(signOutButton().disabled).toBe(false));
  await settled();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByText(NOT_SIGNED_OUT)).toBeNull();
  expect(screen.getByText("Robin Avery")).toBeTruthy();
  expect(homes()).toEqual([SECOND_HEADING]);
  expect(seen().slice(before)).toEqual([LOGOUT, CSRF, CSRF, ME, ...HOME_ASKS]);
});

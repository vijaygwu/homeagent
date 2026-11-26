// The card of this file, test_portal_pages, which covers every test in it:
// protects=an owner can set a password, sign in and read a balance, is told plainly when a link is dead, and never sees the homes of whoever used the browser before;
// fails_when=a page shows the wrong sentence, sends mismatched passwords, leaves the token in the address, draws another person's cached homes, or asks the staff endpoint who is signed in;
// no_claim=requests are stubbed.
import { cleanup, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { useLocation } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { isPortalPath, Root } from "../Root";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import {
  type ActivityItem,
  type PortalMe,
  type PortalUnit,
  portalApi,
} from "./client";
import { PORTAL_DATA_KEY, PORTAL_SESSION_KEY } from "./session";

// What the browser remembers is each test's own.
beforeEach(() => {
  window.localStorage.clear();
});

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

// Made up for these tests: it is no token of any server.
const TOKEN = "made-up:for-the:test";
// Made up, and long enough for the server's rules, which a stub stands for.
const NEW_PASSWORD = "made-up-pass-for-test";

const DEAD_LINK =
  "This link has expired or has already been used. Ask your management company for a new one.";
const NOT_SET = "Could not set the password. Reload the page and try again.";
const NOT_LOADED = "Could not load. Reload the page to try again.";

// The address of the pages in these tests, made up.
const ORIGIN = "https://homes.example.com";
// The sign-in page of the owner's company, and its whole address.
const SIGN_IN = `/portal/signin/${OWNER.company.id}`;
const SIGN_IN_ADDRESS = `${ORIGIN}${SIGN_IN}`;
// The page for a browser that remembers no company.
const NO_ADDRESS = "Use the sign-in address your management company gave you.";
const REMEMBERED = "portal.company";

/**
 * Replaces window.location as the shared helper does, with an origin beside
 * the path, which the pages read to write a whole address. Returns the spy
 * that stands in for window.location.assign: the staff client calls it to
 * go to the staff sign-in page, and no portal page ever may.
 */
function stubLocation(pathname: string) {
  const assign = vi.fn();
  vi.stubGlobal("location", { pathname, assign, origin: ORIGIN });
  return assign;
}

const CSRF = "GET /api/auth/csrf";
const ME = "GET /api/portal/me";
const UNITS = "GET /api/portal/units";
const LOGIN = "POST /api/portal/login";
const LOGOUT = "POST /api/portal/logout";
const INVITE = "POST /api/portal/invite";
const ACTIVATE = "POST /api/portal/activate";

function unit(number: number, changes: Partial<PortalUnit> = {}): PortalUnit {
  return {
    unit: {
      id: `01960000-0000-7000-8000-0000000000b${number}`,
      label: `10${number}`,
      street: `10${number} Alder Way`,
      city: "Springfield",
      postal_code: "00000",
    },
    association: {
      id: "01960000-0000-7000-8000-0000000000a1",
      name: "Alder Association 1",
    },
    owned_since: "2025-01-01",
    has_ledger: true,
    balance_cents: 0,
    brought_forward_cents: 0,
    ...changes,
  };
}

function units(items: PortalUnit[], as_of = "2025-02-28") {
  return { as_of, items };
}

function activityOf(number: number): string {
  return `GET /api/portal/units/01960000-0000-7000-8000-0000000000b${number}/activity`;
}

function charge(date: string, cents: number): ActivityItem {
  return {
    date,
    kind: "charge",
    description: `Assessment ${date.slice(0, 7)}`,
    amount_cents: cents,
  };
}

function payment(date: string, cents: number): ActivityItem {
  return {
    date,
    kind: "payment",
    description: "Payment by check",
    amount_cents: cents,
  };
}

function activity(items: ActivityItem[], next_cursor: string | null = null) {
  return { items, next_cursor };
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

/** The section of the home page for one unit. */
async function sectionOf(item: PortalUnit): Promise<HTMLElement> {
  const heading = await screen.findByRole("heading", {
    name: `${item.unit.label}, ${item.unit.street}`,
  });
  const section = heading.closest("section");
  if (!section) {
    throw new Error(`no section for ${item.unit.label}`);
  }
  return section;
}

/** The body rows of a section's activity table, cell by cell. */
function activityRows(section: HTMLElement): string[][] {
  const [, ...rows] = within(section).getAllByRole("row");
  return rows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
  );
}

function bodiesOf(calls: Request[], path: string): Promise<unknown[]> {
  return Promise.all(
    calls
      .filter(
        (request) =>
          request.method === "POST" && new URL(request.url).pathname === path,
      )
      .map((request) => request.clone().json()),
  );
}

async function fillPasswords(password: string, repeated: string) {
  const first = screen.getByLabelText("Password");
  const second = screen.getByLabelText("Repeat password");
  await userEvent.clear(first);
  await userEvent.type(first, password);
  await userEvent.clear(second);
  await userEvent.type(second, repeated);
}

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

// The whole way of an owner, from the link to the balance and back in.
test("test_portal_pages", async () => {
  const assign = stubLocation("/portal/activate");
  const home = unit(1, { balance_cents: 34700 });
  let signedIn = false;
  const { calls, seen } = stubFetch({
    [CSRF]: () => noContent(),
    [INVITE]: () =>
      json(200, { full_name: "Casey Morgan", email: OWNER.email }),
    [ACTIVATE]: () => {
      signedIn = true;
      return json(200, OWNER);
    },
    [ME]: () =>
      signedIn ? json(200, OWNER) : json(401, { detail: "Unauthorized" }),
    [UNITS]: () => json(200, units([home])),
    [activityOf(1)]: () =>
      json(
        200,
        activity([
          payment("2025-01-08", 34700),
          charge("2025-02-01", 34700),
          charge("2025-01-01", 34700),
        ]),
      ),
    [LOGOUT]: () => {
      signedIn = false;
      return noContent();
    },
    [LOGIN]: () => {
      signedIn = true;
      return json(200, OWNER);
    },
  });

  // The link is opened. The token is read from the part after `#` and the
  // address is left without it.
  renderRoot(`/portal/activate#token=${TOKEN}`);
  expect(
    await screen.findByRole("heading", {
      name: `Set a password for ${OWNER.email}`,
    }),
  ).toBeTruthy();
  expect(where()).toBe("/portal/activate");
  expect(await bodiesOf(calls, "/api/portal/invite")).toEqual([
    { token: TOKEN },
  ]);

  // Two passwords that differ: said at once, and nothing is sent.
  await fillPasswords(NEW_PASSWORD, `${NEW_PASSWORD}x`);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The two passwords are not the same.",
  );
  await settled();
  expect(seen()).not.toContain(ACTIVATE);

  // The same password twice: it is set, with the token kept in memory, and
  // the owner is on their page, signed in, and reads what they owe.
  await fillPasswords(NEW_PASSWORD, NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
  const section = await sectionOf(home);
  expect(where()).toBe("/portal");
  expect(await bodiesOf(calls, "/api/portal/activate")).toEqual([
    { token: TOKEN, password: NEW_PASSWORD },
  ]);
  expect(screen.getByText("Alder Management")).toBeTruthy();
  expect(screen.getByText("Casey Morgan")).toBeTruthy();
  expect(within(section).getByText("Alder Association 1")).toBeTruthy();
  expect(
    within(section).getByText("You owe $347.00 as of 2025-02-28."),
  ).toBeTruthy();
  await vi.waitFor(() =>
    expect(activityRows(section)).toEqual([
      ["2025-01-08", "Payment by check", "", "347.00"],
      ["2025-02-01", "Assessment 2025-02", "347.00", ""],
      ["2025-01-01", "Assessment 2025-01", "347.00", ""],
    ]),
  );
  // The portal asked for the CSRF cookie and then who is signed in when it
  // started, on the page the link opened, and who is signed in now came
  // with the answer: nobody was asked again.
  expect(seen().slice(0, 2)).toEqual([CSRF, ME]);
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
  // Under the home, the address to come back to: the company's own.
  const address = screen.getByText(/To sign in again, use this address:/);
  expect(address.textContent).toBe(
    `To sign in again, use this address: ${SIGN_IN_ADDRESS}`,
  );
  expect(
    section.compareDocumentPosition(address) & Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  // Setting the password kept the company in this browser.
  expect(window.localStorage.getItem(REMEMBERED)).toBe(OWNER.company.id);

  // Signed out, the owner is at the sign-in page of their company, the
  // portal's own, and signs in again with the email and the password; the
  // company's id goes with them, from the address.
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  expect(screen.queryByText("Casey Morgan")).toBeNull();
  await userEvent.type(screen.getByLabelText("Email"), OWNER.email);
  await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(
    within(await sectionOf(home)).getByText(
      "You owe $347.00 as of 2025-02-28.",
    ),
  ).toBeTruthy();
  expect(where()).toBe("/portal");
  expect(await bodiesOf(calls, "/api/portal/login")).toEqual([
    {
      company_id: OWNER.company.id,
      email: OWNER.email,
      password: NEW_PASSWORD,
    },
  ]);

  // At no point was the staff app asked who is signed in, or the browser
  // sent to the staff sign-in page.
  expect(seen().filter((call) => call.startsWith("GET /api/me"))).toEqual([]);
  expect(assign).not.toHaveBeenCalled();
  // Every request went to the portal's endpoints and the CSRF cookie's.
  expect(
    seen().filter((call) => !call.includes("/api/portal/") && call !== CSRF),
  ).toEqual([]);
  // Through setting a password, signing out and signing in again, the
  // cookie and who is signed in were asked for once each, at the start.
  expect(seen().filter((call) => call === CSRF)).toHaveLength(1);
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
});

// A dead link is told plainly, whichever request finds it out, and so is
// every other way setting a password can end.
test("the activate page says what became of the link and the password", async () => {
  const start = {
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
  };
  // Opened with no token at all: nothing is asked about a link. The portal
  // starts as on every path, and asks nothing else.
  let stub = stubFetch(start);
  let view = renderRoot("/portal/activate");
  expect((await screen.findByRole("alert")).textContent).toBe(DEAD_LINK);
  await settled();
  expect(stub.seen()).toEqual([CSRF, ME]);
  view.unmount();
  queryClient.clear();
  for (const hash of ["#", "#token=", "#other=1"]) {
    stub = stubFetch(start);
    view = renderRoot(`/portal/activate${hash}`);
    expect((await screen.findByRole("alert")).textContent, hash).toBe(
      DEAD_LINK,
    );
    expect(where(), hash).toBe("/portal/activate");
    await settled();
    expect(stub.seen()).toEqual([CSRF, ME]);
    view.unmount();
    queryClient.clear();
  }

  // What the first request says of the link.
  const asked: [() => Response, string][] = [
    [() => json(404, { detail: "not found" }), DEAD_LINK],
    [() => json(500, { detail: "Server error" }), NOT_SET],
    [() => json(403, { error: "csrf_failed" }), NOT_SET],
  ];
  for (const [answer, message] of asked) {
    stub = stubFetch({ ...start, [INVITE]: answer });
    view = renderRoot(`/portal/activate#token=${TOKEN}`);
    expect((await screen.findByRole("alert")).textContent).toBe(message);
    expect(screen.queryByLabelText("Password")).toBeNull();
    expect(where()).toBe("/portal/activate");
    // The link was asked about after the portal had started, and once.
    expect(stub.seen()).toEqual([CSRF, ME, INVITE]);
    view.unmount();
    queryClient.clear();
  }

  // The portal could not start: the token is out of the address all the
  // same, and nothing is asked about the link.
  const notStarted: Record<string, () => Response>[] = [
    { [CSRF]: () => noContent(), [ME]: () => json(500, { detail: "Server" }) },
    {
      [CSRF]: () => {
        throw new TypeError("Failed to fetch");
      },
    },
  ];
  for (const routes of notStarted) {
    stub = stubFetch(routes);
    view = renderRoot(`/portal/activate#token=${TOKEN}`);
    expect((await screen.findByRole("alert")).textContent).toBe(NOT_SET);
    expect(where()).toBe("/portal/activate");
    expect(stub.seen()).not.toContain(INVITE);
    view.unmount();
    queryClient.clear();
  }

  // What the second request says of the password.
  const messages = [
    "This password is too short. It must contain at least 12 characters.",
    "This password is entirely numeric.",
  ];
  const answered: [() => Response, string[], boolean][] = [
    [() => json(404, { detail: "not found" }), [DEAD_LINK], false],
    [() => json(400, { error: "weak_password", messages }), messages, true],
    [
      () => json(409, { error: "email_in_use" }),
      ["This email already has a login. Ask your management company for help."],
      true,
    ],
    [() => json(500, { detail: "Server error" }), [NOT_SET], true],
    [() => json(403, { error: "csrf_failed" }), [NOT_SET], true],
    [
      () => {
        throw new TypeError("Failed to fetch");
      },
      [NOT_SET],
      true,
    ],
  ];
  for (const [answer, texts, formStays] of answered) {
    stub = stubFetch({
      ...start,
      [INVITE]: () =>
        json(200, { full_name: "Casey Morgan", email: OWNER.email }),
      [ACTIVATE]: answer,
    });
    view = renderRoot(`/portal/activate#token=${TOKEN}`);
    await screen.findByRole("heading", {
      name: `Set a password for ${OWNER.email}`,
    });
    await fillPasswords(NEW_PASSWORD, NEW_PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Set password" }));
    const alert = await screen.findByRole("alert");
    if (texts.length === 1) {
      expect(alert.textContent).toBe(texts[0]);
    } else {
      // The server's messages are listed, one item each.
      expect(
        within(alert)
          .getAllByRole("listitem")
          .map((item) => item.textContent),
      ).toEqual(texts);
    }
    // A dead link takes the form away; anything else leaves it to try again.
    expect(screen.queryByLabelText("Password") !== null).toBe(formStays);
    expect(where()).toBe("/portal/activate");
    expect(stub.seen()).toEqual([CSRF, ME, INVITE, ACTIVATE]);
    // A password that was not set signs nobody in and remembers nothing.
    expect(window.localStorage.getItem(REMEMBERED)).toBeNull();
    view.unmount();
    queryClient.clear();
  }
});

// The page a link opens works the same for a visitor who is signed in to
// the portal as someone else: the link's person is signed in instead.
test("a link opened by a signed-in visitor signs in as the link's person", async () => {
  const other: PortalMe = {
    ...OWNER,
    person: { ...OWNER.person, full_name: "Another Owner" },
    email: "another@example.com",
  };
  // The link's person owns nothing; their answer is held back, so that the
  // test sees what is drawn before it arrives.
  let answerUnits: ((response: Response) => void) | undefined;
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    // The browser is signed in as someone else when the link is opened.
    [ME]: () => json(200, other),
    [INVITE]: () =>
      json(200, { full_name: "Casey Morgan", email: OWNER.email }),
    [ACTIVATE]: () => json(200, OWNER),
    [UNITS]: () =>
      new Promise<Response>((resolve) => {
        answerUnits = resolve;
      }),
  });
  // The visitor's home, as it was cached when they last looked at it.
  const theirs = unit(7, { balance_cents: 91100 });
  const theirHeading = `${theirs.unit.label}, ${theirs.unit.street}`;
  queryClient.setQueryData([PORTAL_DATA_KEY, "units"], units([theirs]));
  renderRoot(`/portal/activate#token=${TOKEN}`);
  await screen.findByRole("heading", {
    name: `Set a password for ${OWNER.email}`,
  });
  // Nothing of the visitor who was signed in is shown on this page.
  expect(screen.queryByText("Another Owner")).toBeNull();
  expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toEqual(other);
  await fillPasswords(NEW_PASSWORD, NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
  // The link's person is signed in, and their homes are on their way:
  // the visitor's cached home is not drawn in the meantime.
  expect(await screen.findByText("Casey Morgan")).toBeTruthy();
  await vi.waitFor(() => expect(answerUnits).toBeDefined());
  expect(screen.getByText("Loading…")).toBeTruthy();
  expect(screen.queryByRole("heading", { name: theirHeading })).toBeNull();
  expect(screen.queryByText(/You owe/)).toBeNull();
  answerUnits?.(json(200, units([])));
  expect(
    await screen.findByText("No home is linked to this login."),
  ).toBeTruthy();
  expect(screen.getByText("Casey Morgan")).toBeTruthy();
  expect(screen.queryByText("Another Owner")).toBeNull();
  expect(screen.queryByRole("heading", { name: theirHeading })).toBeNull();
  expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toEqual(OWNER);
  // Who is signed in was asked once, when the portal started.
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
  expect(seen().filter((call) => call === CSRF)).toHaveLength(1);
});

// React's strict mode mounts a page twice in development. The token was
// read once and is still held the second time, when the address no longer
// has it.
test("the activate page still holds the token when it is mounted twice", async () => {
  const { calls, seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
    [INVITE]: () =>
      json(200, { full_name: "Casey Morgan", email: OWNER.email }),
    [ACTIVATE]: () => json(200, OWNER),
    [UNITS]: () => json(200, units([])),
  });
  renderAt(
    `/portal/activate#token=${TOKEN}`,
    <StrictMode>
      <Root />
      <Where />
    </StrictMode>,
  );
  expect(
    await screen.findByRole("heading", {
      name: `Set a password for ${OWNER.email}`,
    }),
  ).toBeTruthy();
  expect(where()).toBe("/portal/activate");
  // Whatever was asked about the link was asked with the token, and after
  // the portal had started, which it did once.
  const asked = await bodiesOf(calls, "/api/portal/invite");
  expect(asked.length).toBeGreaterThan(0);
  for (const body of asked) {
    expect(body).toEqual({ token: TOKEN });
  }
  expect(seen().slice(0, 2)).toEqual([CSRF, ME]);
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
  // The password is set with the token that is still held.
  await fillPasswords(NEW_PASSWORD, NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
  expect(
    await screen.findByText("No home is linked to this login."),
  ).toBeTruthy();
  expect(await bodiesOf(calls, "/api/portal/activate")).toEqual([
    { token: TOKEN, password: NEW_PASSWORD },
  ]);
  expect(where()).toBe("/portal");
});

// After one person signs out and a second signs in in the same browser, no
// home of the first is drawn at any moment, also before the second
// person's answer arrives: the portal removes every query it has cached
// but its own session's.
test("a second person in the same browser is never shown the first person's homes", async () => {
  stubLocation("/portal");
  const second: PortalMe = {
    ...OWNER,
    person: {
      id: "01960000-0000-7000-8000-0000000000c2",
      full_name: "Robin Vale",
    },
    email: "robin@example.com",
  };
  const firstHome = unit(1, { balance_cents: 34700 });
  const secondHome = unit(2, { balance_cents: -5000 });
  const firstHeading = `${firstHome.unit.label}, ${firstHome.unit.street}`;
  let who: PortalMe | null = OWNER;
  let hold = false;
  // The answer to the second person's request for their homes, held back.
  const held: ((response: Response) => void)[] = [];
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => {
      if (hold) {
        return new Promise<Response>((resolve) => {
          held.push(resolve);
        });
      }
      return json(200, units([who === OWNER ? firstHome : secondHome]));
    },
    [activityOf(1)]: () => json(200, activity([charge("2025-01-01", 34700)])),
    [activityOf(2)]: () => json(200, activity([payment("2025-01-05", 5000)])),
    [LOGOUT]: () => {
      who = null;
      return noContent();
    },
    [LOGIN]: () => {
      who = second;
      return json(200, second);
    },
  });
  // Everything the page ever draws from here on is watched for the first
  // person's home.
  const drawn: string[] = [];
  let watching = false;
  const observer = new MutationObserver(() => {
    const text = document.body.textContent ?? "";
    if (watching && (text.includes(firstHeading) || text.includes("347.00"))) {
      drawn.push(text);
    }
  });
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
  });

  // Twice: once as the pages leave things, and once with the first
  // person's answers put back into the cache, as if something had kept
  // them, so that the sign-in itself must be what removes them.
  for (const leftBehind of [false, true]) {
    watching = false;
    who = OWNER;
    hold = false;
    held.length = 0;
    queryClient.clear();
    // The browser has been used to sign in to this company before.
    window.localStorage.setItem(REMEMBERED, OWNER.company.id);
    const view = renderRoot("/portal");
    // The first person reads their home.
    const section = await sectionOf(firstHome);
    expect(
      within(section).getByText("You owe $347.00 as of 2025-02-28."),
    ).toBeTruthy();
    await vi.waitFor(() => expect(activityRows(section)).toHaveLength(1));
    // Something else is cached as well, of no kind the portal knows.
    queryClient.setQueryData(["left-by-someone"], "anything");

    // They sign out: every query but the session's is gone.
    await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await screen.findByRole("heading", { name: "Sign in" });
    watching = true;
    expect(
      queryClient
        .getQueryCache()
        .getAll()
        .map((query) => query.queryKey),
    ).toEqual([PORTAL_SESSION_KEY]);
    if (leftBehind) {
      queryClient.setQueryData([PORTAL_DATA_KEY, "units"], units([firstHome]));
      queryClient.setQueryData(
        [PORTAL_DATA_KEY, "activity", firstHome.unit.id],
        {
          pages: [activity([charge("2025-01-01", 34700)])],
          pageParams: [undefined],
        },
      );
      queryClient.setQueryData(["left-by-someone"], "anything");
    }

    // The second person signs in, and their homes take a while.
    hold = true;
    await userEvent.type(screen.getByLabelText("Email"), second.email);
    await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Robin Vale")).toBeTruthy();
    await vi.waitFor(() => expect(held).toHaveLength(1));
    // Before their answer arrives: their name, "Loading…", and nothing of
    // the first person's, on the page or in the cache.
    expect(screen.getByText("Loading…")).toBeTruthy();
    expect(screen.queryByRole("heading", { name: firstHeading })).toBeNull();
    expect(screen.queryByText("Casey Morgan")).toBeNull();
    expect(queryClient.getQueryData(["left-by-someone"])).toBeUndefined();
    expect(
      queryClient.getQueryData([
        PORTAL_DATA_KEY,
        "activity",
        firstHome.unit.id,
      ]),
    ).toBeUndefined();
    expect(
      queryClient.getQueryData([PORTAL_DATA_KEY, "units"]),
    ).toBeUndefined();
    await settled();
    hold = false;
    for (const answer of held) {
      answer(json(200, units([secondHome])));
    }
    const theirs = await sectionOf(secondHome);
    expect(
      within(theirs).getByText("You have a credit of $50.00 as of 2025-02-28."),
    ).toBeTruthy();
    await vi.waitFor(() =>
      expect(activityRows(theirs)).toEqual([
        ["2025-01-05", "Payment by check", "", "50.00"],
      ]),
    );
    expect(screen.queryByRole("heading", { name: firstHeading })).toBeNull();
    expect(drawn, `left behind: ${leftBehind}`).toEqual([]);
    view.unmount();
  }
  observer.disconnect();
});

// Sign-in says what went wrong in one of three sentences, and a visitor who
// is already signed in is sent on to their page.
test("the portal sign-in shows its three messages and passes a signed-in visitor on", async () => {
  const answers: [() => Response, string][] = [
    [
      () => json(401, { error: "invalid_credentials" }),
      "Email or password is wrong",
    ],
    [
      () => json(403, { error: "locked" }),
      "Too many attempts. Try again in 15 minutes.",
    ],
    [
      () => json(403, { error: "csrf_failed" }),
      "Sign-in failed. Reload the page and try again.",
    ],
    [
      () => json(422, { detail: [] }),
      "Sign-in failed. Reload the page and try again.",
    ],
    [
      () => json(500, { detail: "Server error" }),
      "Sign-in failed. Reload the page and try again.",
    ],
    [
      () => {
        throw new TypeError("Failed to fetch");
      },
      "Sign-in failed. Reload the page and try again.",
    ],
  ];
  for (const [answer, message] of answers) {
    const assign = stubLocation(SIGN_IN);
    const { calls } = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(401, { detail: "Unauthorized" }),
      [LOGIN]: answer,
    });
    const view = renderRoot(SIGN_IN);
    await userEvent.type(await screen.findByLabelText("Email"), OWNER.email);
    await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect((await screen.findByRole("alert")).textContent).toBe(message);
    // The company's id was sent with the two fields, from the address.
    expect(await bodiesOf(calls, "/api/portal/login")).toEqual([
      {
        company_id: OWNER.company.id,
        email: OWNER.email,
        password: NEW_PASSWORD,
      },
    ]);
    // Still on that company's sign-in page, and never sent to the staff one.
    expect(where()).toBe(SIGN_IN);
    expect(assign).not.toHaveBeenCalled();
    // A sign-in that failed is not remembered.
    expect(window.localStorage.getItem(REMEMBERED)).toBeNull();
    view.unmount();
    queryClient.clear();
  }

  // The id is the address's, whatever the browser remembers.
  const elsewhere = "01960000-0000-7000-8000-00000000000b";
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  const other = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
    [LOGIN]: () => json(401, { error: "invalid_credentials" }),
  });
  let view = renderRoot(`/portal/signin/${elsewhere}`);
  await userEvent.type(await screen.findByLabelText("Email"), OWNER.email);
  await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await screen.findByRole("alert");
  expect(await bodiesOf(other.calls, "/api/portal/login")).toEqual([
    { company_id: elsewhere, email: OWNER.email, password: NEW_PASSWORD },
  ]);
  expect(window.localStorage.getItem(REMEMBERED)).toBe(OWNER.company.id);
  view.unmount();
  queryClient.clear();
  window.localStorage.clear();

  // Already signed in: neither sign-in page is shown.
  for (const path of [
    SIGN_IN,
    `/portal/signin/${elsewhere}`,
    "/portal/signin",
  ]) {
    const { seen } = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(200, OWNER),
      [UNITS]: () => json(200, units([])),
    });
    view = renderRoot(path);
    expect(
      await screen.findByText("No home is linked to this login."),
      path,
    ).toBeTruthy();
    expect(where(), path).toBe("/portal");
    expect(screen.queryByRole("heading", { name: "Sign in" })).toBeNull();
    // The CSRF cookie is fetched first, then who is signed in, each once.
    expect(seen().slice(0, 2)).toEqual([CSRF, ME]);
    expect(seen().filter((call) => call === ME)).toHaveLength(1);
    view.unmount();
    queryClient.clear();
  }
});

// With no company in its address the sign-in page has nothing to sign in
// to: it says where to go, and has no form.
test("/portal/signin with no company shows its text and no form", async () => {
  const assign = stubLocation("/portal/signin");
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
  });
  renderRoot("/portal/signin");
  expect(await screen.findByText(NO_ADDRESS)).toBeTruthy();
  expect(where()).toBe("/portal/signin");
  expect(screen.queryByRole("form")).toBeNull();
  expect(document.querySelector("form")).toBeNull();
  expect(screen.queryByLabelText("Email")).toBeNull();
  expect(screen.queryByLabelText("Password")).toBeNull();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  await settled();
  expect(seen()).toEqual([CSRF, ME]);
  expect(assign).not.toHaveBeenCalled();
});

// Signing in keeps the company in the browser, under `portal.company`.
test("signing in remembers the company in this browser", async () => {
  stubLocation(SIGN_IN);
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
    [LOGIN]: () => json(200, OWNER),
    [UNITS]: () => json(200, units([])),
  });
  renderRoot(SIGN_IN);
  expect(window.localStorage.getItem(REMEMBERED)).toBeNull();
  await userEvent.type(await screen.findByLabelText("Email"), OWNER.email);
  await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(
    await screen.findByText("No home is linked to this login."),
  ).toBeTruthy();
  expect(where()).toBe("/portal");
  expect(window.localStorage.getItem(REMEMBERED)).toBe(OWNER.company.id);
  expect(window.localStorage.length).toBe(1);
  // A person with no home is shown the address to come back to as well.
  expect(
    screen.getByText(/To sign in again, use this address:/).textContent,
  ).toBe(`To sign in again, use this address: ${SIGN_IN_ADDRESS}`);
});

// Each home says what it owes in one sentence; a home with no ledger says
// so and has no activity; a home with nothing to list says that in its
// table; a person with no home is told that.
test("the home page shows a sentence for each home", async () => {
  stubLocation("/portal");
  const owes = unit(1, { balance_cents: 34700 });
  const credit = unit(2, { balance_cents: -34700 });
  const even = unit(3);
  const large = unit(4, { balance_cents: 123456789 });
  const noLedger = unit(5, {
    has_ledger: false,
    association: {
      id: "01960000-0000-7000-8000-0000000000a2",
      name: "Alder Association 2",
    },
  });
  const all = [owes, credit, even, large, noLedger];
  const routes: Record<string, () => Response> = {
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, units(all)),
  };
  for (const number of [1, 2, 3, 4]) {
    routes[activityOf(number)] = () => json(200, activity([]));
  }
  const { seen } = stubFetch(routes);
  const view = renderRoot("/portal");

  const sentences: [PortalUnit, string][] = [
    [owes, "You owe $347.00 as of 2025-02-28."],
    [credit, "You have a credit of $347.00 as of 2025-02-28."],
    [even, "Nothing is owed as of 2025-02-28."],
    [large, "You owe $1,234,567.89 as of 2025-02-28."],
    [noLedger, "No account has been opened for this home yet."],
  ];
  for (const [item, sentence] of sentences) {
    const section = await sectionOf(item);
    expect(within(section).getByText(sentence), sentence).toBeTruthy();
    expect(within(section).getByText(item.association.name)).toBeTruthy();
    // One sentence only.
    expect(
      within(section).queryAllByText(/as of|No account has been opened/),
    ).toHaveLength(1);
  }
  // A home with no ledger has no activity table, and none is asked for.
  expect(within(await sectionOf(noLedger)).queryByRole("table")).toBeNull();
  expect(
    within(await sectionOf(noLedger)).queryByText("Nothing yet."),
  ).toBeNull();
  await vi.waitFor(() =>
    expect(within(document.body).getAllByRole("table")).toHaveLength(4),
  );
  // A home with a ledger and nothing to list shows the table, with the
  // one row that says so.
  for (const item of [owes, credit, even, large]) {
    expect(activityRows(await sectionOf(item)), item.unit.label).toEqual([
      ["Nothing yet."],
    ]);
  }
  expect(seen()).not.toContain(activityOf(5));
  expect(screen.getAllByRole("heading")).toHaveLength(5);
  expect(screen.queryByText("No home is linked to this login.")).toBeNull();
  // The address to come back to is under the last home, once.
  const address = screen.getByText(/To sign in again, use this address:/);
  expect(address.textContent).toBe(
    `To sign in again, use this address: ${SIGN_IN_ADDRESS}`,
  );
  expect(
    (await sectionOf(noLedger)).compareDocumentPosition(address) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
  view.unmount();

  // A person who owns nothing today.
  queryClient.clear();
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, units([])),
  });
  renderRoot("/portal");
  expect(
    await screen.findByText("No home is linked to this login."),
  ).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText("Nothing yet.")).toBeNull();
});

// The activity is paged; what happened before the owner's first day is one
// row under everything else, shown only once the last page is loaded, and
// only when it is not zero.
test("the activity loads more, and ends with the balance brought forward", async () => {
  const owed = unit(1, {
    owned_since: "2025-03-01",
    balance_cents: 30000,
    brought_forward_cents: 34000,
  });
  const inCredit = unit(2, {
    owned_since: "2025-04-01",
    balance_cents: -5000,
    brought_forward_cents: -5000,
  });
  const nothing = unit(3, { brought_forward_cents: 0, balance_cents: 30000 });
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, units([owed, inCredit, nothing])),
    [activityOf(1)]: (request) =>
      new URL(request.url).searchParams.get("cursor") === "after-first"
        ? json(200, activity([charge("2025-03-01", 30000)]))
        : json(200, activity([payment("2025-03-05", 34000)], "after-first")),
    [activityOf(2)]: () => json(200, activity([])),
    [activityOf(3)]: () => json(200, activity([charge("2025-01-01", 30000)])),
  });
  renderRoot("/portal");

  // The first page of two: no brought-forward row yet.
  const first = await sectionOf(owed);
  await vi.waitFor(() =>
    expect(activityRows(first)).toEqual([
      ["2025-03-05", "Payment by check", "", "340.00"],
    ]),
  );
  await userEvent.click(
    within(first).getByRole("button", { name: "Load more" }),
  );
  // The last page: the row is the table's last, with what was owed before
  // in the Charge column.
  await vi.waitFor(() =>
    expect(activityRows(first)).toEqual([
      ["2025-03-05", "Payment by check", "", "340.00"],
      ["2025-03-01", "Assessment 2025-03", "300.00", ""],
      ["2025-03-01", "Balance brought forward", "340.00", ""],
    ]),
  );
  expect(within(first).queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen().filter((call) => call.startsWith(activityOf(1)))).toEqual([
    `${activityOf(1)}?limit=50`,
    `${activityOf(1)}?limit=50&cursor=after-first`,
  ]);

  // A credit brought forward is a positive figure in the Payment column.
  const second = await sectionOf(inCredit);
  await vi.waitFor(() =>
    expect(activityRows(second)).toEqual([
      ["2025-04-01", "Balance brought forward", "", "50.00"],
    ]),
  );
  // Nothing brought forward: no such row.
  const third = await sectionOf(nothing);
  await vi.waitFor(() =>
    expect(activityRows(third)).toEqual([
      ["2025-01-01", "Assessment 2025-01", "300.00", ""],
    ]),
  );
  expect(within(third).queryByText("Balance brought forward")).toBeNull();
  // A table whose one row is the figure brought forward does not also say
  // that there is nothing.
  expect(screen.queryByText("Nothing yet.")).toBeNull();
  for (const section of [first, second, third]) {
    expect(
      within(section)
        .getAllByRole("columnheader")
        .map((cell) => cell.textContent),
    ).toEqual(["Date", "Description", "Charge", "Payment"]);
    expect(within(section).getByText("Activity")).toBeTruthy();
  }
});

// The page says when it is loading and when a request failed.
test("the home page shows its loading and failure texts", async () => {
  // Who is signed in is still being asked.
  let answerMe: ((response: Response) => void) | undefined;
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () =>
      new Promise<Response>((resolve) => {
        answerMe = resolve;
      }),
    [UNITS]: () => new Promise<Response>(() => {}),
  });
  let view = renderRoot("/portal");
  expect(screen.getByText("Loading…")).toBeTruthy();
  await vi.waitFor(() => expect(answerMe).toBeDefined());
  answerMe?.(json(200, OWNER));
  // Signed in, and the homes are still on their way.
  expect(await screen.findByText("Casey Morgan")).toBeTruthy();
  expect(screen.getByText("Loading…")).toBeTruthy();
  view.unmount();
  queryClient.clear();

  // Who is signed in could not be asked.
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(500, { detail: "Server error" }),
  });
  view = renderRoot("/portal");
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(where()).toBe("/portal");
  view.unmount();
  queryClient.clear();

  // The homes could not be loaded.
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(500, { detail: "figure too large" }),
  });
  view = renderRoot("/portal");
  // The failure text stands in place of the units: the header is there,
  // and no unit, no table and nothing else under it.
  expect((await screen.findByRole("alert")).textContent).toBe(NOT_LOADED);
  expect(screen.getByText("Casey Morgan")).toBeTruthy();
  expect(screen.queryByText("No home is linked to this login.")).toBeNull();
  expect(screen.queryAllByRole("heading")).toHaveLength(0);
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.getByRole("main").textContent).toBe(NOT_LOADED);
  view.unmount();
  queryClient.clear();

  // A home's activity is loading, and then could not be loaded.
  let answerActivity: ((response: Response) => void) | undefined;
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, units([unit(1, { balance_cents: 100 })])),
    [activityOf(1)]: () =>
      new Promise<Response>((resolve) => {
        answerActivity = resolve;
      }),
  });
  renderRoot("/portal");
  const section = await sectionOf(unit(1));
  expect(
    within(section).getByText("You owe $1.00 as of 2025-02-28."),
  ).toBeTruthy();
  expect(within(section).getByText("Loading…")).toBeTruthy();
  await vi.waitFor(() => expect(answerActivity).toBeDefined());
  answerActivity?.(json(500, { detail: "Server error" }));
  expect((await within(section).findByRole("alert")).textContent).toBe(
    NOT_LOADED,
  );
  expect(within(section).queryByRole("table")).toBeNull();
  cleanup();
  queryClient.clear();

  // The failure text stands in place of that unit's table only: the unit
  // itself, the other units and their tables are all there.
  const failing = unit(1, { balance_cents: 100 });
  const sound = unit(2, { balance_cents: 30000 });
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, units([failing, sound])),
    [activityOf(1)]: () => json(500, { detail: "Server error" }),
    [activityOf(2)]: () => json(200, activity([charge("2025-01-01", 30000)])),
  });
  renderRoot("/portal");
  const broken = await sectionOf(failing);
  const whole = await sectionOf(sound);
  expect((await within(broken).findByRole("alert")).textContent).toBe(
    NOT_LOADED,
  );
  expect(within(broken).queryByRole("table")).toBeNull();
  expect(
    within(broken).getByText("You owe $1.00 as of 2025-02-28."),
  ).toBeTruthy();
  await vi.waitFor(() =>
    expect(activityRows(whole)).toEqual([
      ["2025-01-01", "Assessment 2025-01", "300.00", ""],
    ]),
  );
  expect(within(whole).queryByRole("alert")).toBeNull();
  expect(screen.getAllByRole("alert")).toHaveLength(1);
  expect(screen.getAllByRole("heading")).toHaveLength(2);
  expect(screen.getByText(/To sign in again, use this address:/)).toBeTruthy();
});

// Anyone not signed in is sent to the sign-in address of the company the
// browser remembers, and so is anyone whose session ended or who signs
// out; with no company remembered, to the page that says to use the address
// they were given; and never to the staff sign-in page.
test("signed out, /portal leads to the remembered company's sign-in page and never to /signin", async () => {
  const signedOut = () => json(401, { detail: "Unauthorized" });
  // What the browser remembers, and where a visitor with no session ends.
  const remembered: [string | null, string][] = [
    [OWNER.company.id, SIGN_IN],
    [null, "/portal/signin"],
    // Something that is no id is not an address of a sign-in page.
    ["../../signin", "/portal/signin"],
    ["", "/portal/signin"],
  ];
  for (const [kept, landing] of remembered) {
    const prepare = () => {
      window.localStorage.clear();
      if (kept !== null) {
        window.localStorage.setItem(REMEMBERED, kept);
      }
      return stubLocation("/portal");
    };
    const landed = async () => {
      expect(
        await screen.findByRole("heading", { name: "Sign in" }),
      ).toBeTruthy();
      expect(where(), `${kept}`).toBe(landing);
      // A form at a company's address, and the text with no form otherwise.
      expect(screen.queryByLabelText("Email") !== null).toBe(
        landing === SIGN_IN,
      );
      expect(screen.queryByText(NO_ADDRESS) !== null).toBe(landing !== SIGN_IN);
      expect(screen.queryByText("Casey Morgan")).toBeNull();
    };

    // Opened signed out.
    let assign = prepare();
    let stub = stubFetch({ [CSRF]: () => noContent(), [ME]: signedOut });
    let view = renderRoot("/portal");
    await landed();
    expect(assign).not.toHaveBeenCalled();
    expect(stub.seen()).toEqual([CSRF, ME]);
    view.unmount();
    queryClient.clear();

    // An address under /portal that is no page leads to /portal, and from
    // there, signed out, to the same place.
    assign = prepare();
    stub = stubFetch({ [CSRF]: () => noContent(), [ME]: signedOut });
    view = renderRoot("/portal/nothing/here");
    await landed();
    expect(assign).not.toHaveBeenCalled();
    view.unmount();
    queryClient.clear();

    // The session ended on the server: the units request answers 401.
    assign = prepare();
    stub = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(200, OWNER),
      [UNITS]: signedOut,
    });
    view = renderRoot("/portal");
    await landed();
    expect(assign).not.toHaveBeenCalled();
    expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toBeNull();
    view.unmount();
    queryClient.clear();

    // The same when it is an activity request that answers 401.
    assign = prepare();
    stub = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(200, OWNER),
      [UNITS]: () => json(200, units([unit(1, { balance_cents: 100 })])),
      [activityOf(1)]: signedOut,
    });
    view = renderRoot("/portal");
    await landed();
    expect(assign).not.toHaveBeenCalled();
    expect(
      stub.seen().filter((call) => call.startsWith("GET /api/me")),
    ).toEqual([]);
    view.unmount();
    queryClient.clear();

    // Signing out.
    assign = prepare();
    stub = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(200, OWNER),
      [UNITS]: () => json(200, units([])),
      [LOGOUT]: () => noContent(),
    });
    view = renderRoot("/portal");
    await userEvent.click(
      await screen.findByRole("button", { name: "Sign out" }),
    );
    await landed();
    expect(assign).not.toHaveBeenCalled();
    expect(stub.seen()).toContain(LOGOUT);
    // Signing out forgets the person, not the company's address.
    expect(window.localStorage.getItem(REMEMBERED)).toBe(kept);
    view.unmount();
    queryClient.clear();
  }
});

// Any other path under /portal leads to /portal: a signed-in owner sees
// their page there.
test("an unknown path under /portal leads to /portal", async () => {
  for (const path of [
    "/portal/nothing/here",
    "/portal/units",
    "/portal/signin/a/b",
    "/portal/activate/again",
  ]) {
    stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(200, OWNER),
      [UNITS]: () => json(200, units([])),
    });
    const view = renderRoot(path);
    expect(
      await screen.findByText("No home is linked to this login."),
      path,
    ).toBeTruthy();
    expect(where(), path).toBe("/portal");
    view.unmount();
    queryClient.clear();
  }
});

// The owners' app and the staff app share the address space and nothing
// else: the staff app's GET /api/me is asked on a staff page, once, and
// never on a portal page.
test("Root asks /api/me on a staff page and never on a portal page", async () => {
  for (const path of [
    "/portal",
    "/portal/signin",
    SIGN_IN,
    "/portal/activate",
  ]) {
    const { seen } = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(401, { detail: "Unauthorized" }),
    });
    const view = renderRoot(path);
    await screen.findByRole(path === "/portal/activate" ? "alert" : "heading");
    await settled();
    expect(seen(), path).not.toContain("GET /api/me");
    // On each of its paths the portal asks for the CSRF cookie and then
    // who is signed in to it, once, when it starts.
    expect(seen(), path).toEqual([CSRF, ME]);
    view.unmount();
    queryClient.clear();
  }

  for (const path of ["/associations", "/"]) {
    const { seen } = stubFetch({
      [CSRF]: () => noContent(),
      "GET /api/me": () => json(200, ADMIN),
      "GET /api/associations": () =>
        json(200, { items: [], next_cursor: null }),
    });
    const view = renderRoot(path);
    await vi.waitFor(() =>
      expect(seen().filter((call) => call === "GET /api/me")).toHaveLength(1),
    );
    await settled();
    expect(
      seen().filter((call) => call === "GET /api/me"),
      path,
    ).toHaveLength(1);
    expect(seen(), path).not.toContain(ME);
    view.unmount();
    queryClient.clear();
  }

  // Only /portal and what is under it is the owners' app: an address that
  // merely begins with those letters is the staff app's.
  expect(
    ["/portal", "/portal/", "/portal/signin", SIGN_IN, "/portal/activate"].map(
      isPortalPath,
    ),
  ).toEqual([true, true, true, true, true]);
  expect(
    ["/", "/associations", "/portals", "/portal-invites", "/signin"].map(
      isPortalPath,
    ),
  ).toEqual([false, false, false, false, false]);
});

// The portal's client sends the CSRF cookie back as a header on a POST,
// read afresh each time, and has no rule of its own for a 401.
test("the portal client sends X-CSRFToken and leaves a 401 to the page", async () => {
  const assign = stubLocation("/portal");
  const { calls } = stubFetch({
    [LOGIN]: () => json(200, OWNER),
    [LOGOUT]: () => json(401, { detail: "Unauthorized" }),
    [UNITS]: () => json(401, { detail: "Unauthorized" }),
  });
  const cookie = vi.spyOn(document, "cookie", "get");
  cookie.mockReturnValue("sessionid=opaque; csrftoken=token-before-login");
  await portalApi.POST("/api/portal/login", {
    body: {
      company_id: OWNER.company.id,
      email: OWNER.email,
      password: NEW_PASSWORD,
    },
  });
  // Django rotates the token at sign-in.
  cookie.mockReturnValue("sessionid=opaque; csrftoken=token-after-login");
  const out = await portalApi.POST("/api/portal/logout");
  const read = await portalApi.GET("/api/portal/units");

  expect(calls.map((request) => request.headers.get("X-CSRFToken"))).toEqual([
    "token-before-login",
    "token-after-login",
    null,
  ]);
  expect([out.response.status, read.response.status]).toEqual([401, 401]);
  expect(assign).not.toHaveBeenCalled();
});

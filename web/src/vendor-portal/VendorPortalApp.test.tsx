// The card of this file, test_vendor_portal_pages, which covers every test in it:
// protects=a vendor can set a password, sign in and read where its invoices stand, is told plainly when a link is dead, is led back to its own company's sign-in address, and never sees the invoices of whoever used the browser before; and the vendors' app is mounted for `/vendor-portal` and what is under it and for nothing else (docs/specs/m3-5-a-vendors-own-view.md, criterion 15);
// fails_when=a page shows the wrong sentence, sends mismatched passwords, leaves the token in the address, draws another vendor's cached invoices, remembers the company under the owner's key, asks the staff endpoint or the owner's who is signed in, or an address that only begins with the letters of a portal's mounts that portal;
// no_claim=requests are stubbed.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { StrictMode } from "react";
import { useLocation } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import { isPortalPath, isVendorPortalPath, Root } from "../Root";
import {
  ADMIN,
  json,
  noContent,
  renderAt,
  stubFetch,
  stubLocation,
} from "../test/helpers";
import {
  type VendorInvoice,
  type VendorInvoicePage,
  type VendorMe,
  type VendorSummary,
  vendorApi,
} from "./client";
import { VENDOR_DATA_KEY, VENDOR_SESSION_KEY } from "./session";

// What the browser remembers is each test's own.
beforeEach(() => {
  window.localStorage.clear();
});

// Made up for these tests.
const VENDOR: VendorMe = {
  vendor: { name: "Birch Landscaping" },
  email: "billing@example.com",
  company: {
    id: "01960000-0000-7000-8000-00000000000a",
    name: "Alder Management",
  },
};

// Made up for these tests: it is no token of any server.
const TOKEN = "made-up:for-the:test";
// Made up, and long enough for the server's rules, which a stub stands for.
const NEW_PASSWORD = "made-up-pass-for-test";

// The activation's sentences, each brought to a vendor.
const DEAD_LINK =
  "This link has expired or has already been used. Ask the management company for a new one.";
const EMAIL_TAKEN =
  "This email already has a login. Ask the management company for help.";
const NOT_SET = "Could not set the password. Reload the page and try again.";
const LOADING = "Loading…";

const HOME = "/vendor-portal";
const ACTIVATE_PAGE = "/vendor-portal/activate";
// The sign-in page of the vendor's company.
const SIGN_IN = `/vendor-portal/signin/${VENDOR.company.id}`;
// The page for a browser that remembers no company.
const NO_ADDRESS = "Use the sign-in address the management company gave you.";
// The vendor portal's own key, and the owner's portal's.
const REMEMBERED = "vendor-portal.company";
const OWNERS_KEY = "portal.company";

const CSRF = "GET /api/auth/csrf";
const ME = "GET /api/vendor-portal/me";
const INVOICES = "GET /api/vendor-portal/invoices";
const LOGIN = "POST /api/vendor-portal/login";
const LOGOUT = "POST /api/vendor-portal/logout";
const INVITE = "POST /api/vendor-portal/invite";
const ACTIVATE = "POST /api/vendor-portal/activate";
// Who is signed in, as the two other apps ask it.
const STAFF_ME = "GET /api/me";
const OWNER_ME = "GET /api/portal/me";

// What the page says of a vendor with no invoice: the sign that the
// vendor's page is the one drawn.
const NO_INVOICE = "No invoice is on record.";

function summaryOf(changes: Partial<VendorSummary> = {}): VendorSummary {
  return {
    received: { count: 0, cents: 0 },
    approved: { count: 0, cents: 0 },
    paid: { count: 0, cents: 0 },
    days_to_pay: null,
    ...changes,
  };
}

function invoice(number: string, cents: number): VendorInvoice {
  return {
    association_name: "Alder Association 1",
    invoice_number: number,
    invoice_date: "2025-02-20",
    amount_cents: cents,
    status: "received",
    approved_on: null,
    payment: null,
  };
}

function pageOf(
  items: VendorInvoice[],
  summary: VendorSummary = summaryOf({
    received: {
      count: items.length,
      cents: items.reduce((sum, item) => sum + item.amount_cents, 0),
    },
  }),
): VendorInvoicePage {
  return { summary, items, next_cursor: null };
}

/** The answer for a vendor with no invoice at all. */
function none(): Response {
  return json(200, pageOf([], summaryOf()));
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

/** The invoice numbers the table holds, from the top. */
function numbers(): string[] {
  const [, ...body] = within(screen.getByRole("main")).getAllByRole("row");
  return body.map(
    (row) => within(row).getAllByRole("cell")[0]?.textContent ?? "",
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

// The whole way of a vendor, from the link to the invoices and back in.
test("test_vendor_portal_pages", async () => {
  const assign = stubLocation(ACTIVATE_PAGE);
  const bill = invoice("INV-1004", 34700);
  let signedIn = false;
  const { calls, seen } = stubFetch({
    [CSRF]: () => noContent(),
    [INVITE]: () =>
      json(200, { name: "Birch Landscaping", email: VENDOR.email }),
    [ACTIVATE]: () => {
      signedIn = true;
      return json(200, VENDOR);
    },
    [ME]: () =>
      signedIn ? json(200, VENDOR) : json(401, { detail: "Unauthorized" }),
    [INVOICES]: () => json(200, pageOf([bill])),
    [LOGOUT]: () => {
      signedIn = false;
      return noContent();
    },
    [LOGIN]: () => {
      signedIn = true;
      return json(200, VENDOR);
    },
  });

  // The link is opened. The token is read from the part after `#` and the
  // address is left without it.
  renderRoot(`${ACTIVATE_PAGE}#token=${TOKEN}`);
  expect(
    await screen.findByRole("heading", {
      name: `Set a password for ${VENDOR.email}`,
    }),
  ).toBeTruthy();
  expect(where()).toBe(ACTIVATE_PAGE);
  expect(await bodiesOf(calls, "/api/vendor-portal/invite")).toEqual([
    { token: TOKEN },
  ]);
  // The page stands in the element every rule of these screens begins
  // with, as the sign-in card every sign-in has.
  const card = screen.getByRole("main");
  expect(card.className).toBe("signin");
  expect(card.parentElement?.className).toBe("vendor-portal");

  // Two passwords that differ: said at once, and nothing is sent.
  await fillPasswords(NEW_PASSWORD, `${NEW_PASSWORD}x`);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "The two passwords are not the same.",
  );
  await settled();
  expect(seen()).not.toContain(ACTIVATE);

  // The same password twice: it is set, with the token kept in memory, and
  // the vendor is on its page, signed in, and reads its invoices.
  await fillPasswords(NEW_PASSWORD, NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
  expect(
    await screen.findByRole("heading", { name: "Your invoices" }),
  ).toBeTruthy();
  expect(where()).toBe(HOME);
  expect(await bodiesOf(calls, "/api/vendor-portal/activate")).toEqual([
    { token: TOKEN, password: NEW_PASSWORD },
  ]);
  expect(screen.getByText("Alder Management")).toBeTruthy();
  expect(screen.getByText("Birch Landscaping")).toBeTruthy();
  expect(screen.getByText("With Alder Management.")).toBeTruthy();
  await vi.waitFor(() => expect(numbers()).toEqual(["INV-1004"]));
  // The vendor's portal asked for the CSRF cookie and then who is signed
  // in when it started, on the page the link opened, and who is signed in
  // now came with the answer: nobody was asked again.
  expect(seen().slice(0, 2)).toEqual([CSRF, ME]);
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
  // Setting the password kept the company in this browser, under the
  // vendor portal's own key and not under the owner's.
  expect(window.localStorage.getItem(REMEMBERED)).toBe(VENDOR.company.id);
  expect(window.localStorage.getItem(OWNERS_KEY)).toBeNull();
  expect(window.localStorage.length).toBe(1);

  // Signed out, the vendor is at the sign-in page of its company, the
  // vendor portal's own, and signs in again with the email and the
  // password; the company's id goes with them, from the address.
  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  expect(screen.queryByText("Birch Landscaping")).toBeNull();
  await userEvent.type(screen.getByLabelText("Email"), VENDOR.email);
  await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(
    await screen.findByRole("heading", { name: "Your invoices" }),
  ).toBeTruthy();
  await vi.waitFor(() => expect(numbers()).toEqual(["INV-1004"]));
  expect(where()).toBe(HOME);
  expect(await bodiesOf(calls, "/api/vendor-portal/login")).toEqual([
    {
      company_id: VENDOR.company.id,
      email: VENDOR.email,
      password: NEW_PASSWORD,
    },
  ]);

  // At no point was the staff app asked who is signed in, or the owner's
  // portal, or the browser sent to the staff sign-in page.
  expect(seen().filter((call) => call.startsWith(STAFF_ME))).toEqual([]);
  expect(seen().filter((call) => call.includes("/api/portal/"))).toEqual([]);
  expect(assign).not.toHaveBeenCalled();
  // Every request went to the vendor's endpoints and the CSRF cookie's.
  expect(
    seen().filter(
      (call) => !call.includes("/api/vendor-portal/") && call !== CSRF,
    ),
  ).toEqual([]);
  // Through setting a password, signing out and signing in again, the
  // cookie and who is signed in were asked for once each, at the start.
  expect(seen().filter((call) => call === CSRF)).toHaveLength(1);
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
});

// A dead link is told plainly, whichever request finds it out, and so is
// every other way setting a password can end. Each sentence that named an
// owner's management company names the vendor's: "the management company".
test("the vendor's activate page says what became of the link and the password", async () => {
  const start = {
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
  };
  // Opened with no token at all: nothing is asked about a link. The
  // vendor's portal starts as on every path, and asks nothing else.
  let stub = stubFetch(start);
  let view = renderRoot(ACTIVATE_PAGE);
  expect((await screen.findByRole("alert")).textContent).toBe(DEAD_LINK);
  await settled();
  expect(stub.seen()).toEqual([CSRF, ME]);
  view.unmount();
  queryClient.clear();
  for (const hash of ["#", "#token=", "#other=1"]) {
    stub = stubFetch(start);
    view = renderRoot(`${ACTIVATE_PAGE}${hash}`);
    expect((await screen.findByRole("alert")).textContent, hash).toBe(
      DEAD_LINK,
    );
    expect(where(), hash).toBe(ACTIVATE_PAGE);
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
    view = renderRoot(`${ACTIVATE_PAGE}#token=${TOKEN}`);
    expect((await screen.findByRole("alert")).textContent).toBe(message);
    expect(screen.queryByLabelText("Password")).toBeNull();
    expect(where()).toBe(ACTIVATE_PAGE);
    // The link was asked about after the portal had started, and once.
    expect(stub.seen()).toEqual([CSRF, ME, INVITE]);
    view.unmount();
    queryClient.clear();
  }

  // The vendor's portal could not start: the token is out of the address
  // all the same, and nothing is asked about the link.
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
    view = renderRoot(`${ACTIVATE_PAGE}#token=${TOKEN}`);
    expect((await screen.findByRole("alert")).textContent).toBe(NOT_SET);
    expect(where()).toBe(ACTIVATE_PAGE);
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
    [() => json(409, { error: "email_in_use" }), [EMAIL_TAKEN], true],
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
        json(200, { name: "Birch Landscaping", email: VENDOR.email }),
      [ACTIVATE]: answer,
    });
    view = renderRoot(`${ACTIVATE_PAGE}#token=${TOKEN}`);
    await screen.findByRole("heading", {
      name: `Set a password for ${VENDOR.email}`,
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
    expect(where()).toBe(ACTIVATE_PAGE);
    expect(stub.seen()).toEqual([CSRF, ME, INVITE, ACTIVATE]);
    // A password that was not set signs nobody in and remembers nothing.
    expect(window.localStorage.getItem(REMEMBERED)).toBeNull();
    expect(window.localStorage.length).toBe(0);
    view.unmount();
    queryClient.clear();
  }

  // No sentence of the page names an owner, or the company as an owner's.
  for (const sentence of [DEAD_LINK, EMAIL_TAKEN, NO_ADDRESS]) {
    expect(sentence).toContain("the management company");
    expect(sentence).not.toMatch(/your management company|owner/i);
  }
});

// The page a link opens works the same for a visitor who is signed in to
// the vendor's portal as someone else: the link's vendor is signed in
// instead.
test("a link opened by a signed-in visitor signs in as the link's vendor", async () => {
  const other: VendorMe = {
    ...VENDOR,
    vendor: { name: "Cedar Plumbing" },
    email: "another@example.com",
  };
  // The link's vendor has no invoice; the answer is held back, so that
  // the test sees what is drawn before it arrives.
  let answerInvoices: ((response: Response) => void) | undefined;
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    // The browser is signed in as someone else when the link is opened.
    [ME]: () => json(200, other),
    [INVITE]: () =>
      json(200, { name: "Birch Landscaping", email: VENDOR.email }),
    [ACTIVATE]: () => json(200, VENDOR),
    [INVOICES]: () =>
      new Promise<Response>((resolve) => {
        answerInvoices = resolve;
      }),
  });
  // The visitor's invoices, as they were cached when they last looked.
  queryClient.setQueryData([VENDOR_DATA_KEY, "invoices", "waiting"], {
    pages: [pageOf([invoice("INV-THEIRS-7", 91100)])],
    pageParams: [undefined],
  });
  renderRoot(`${ACTIVATE_PAGE}#token=${TOKEN}`);
  await screen.findByRole("heading", {
    name: `Set a password for ${VENDOR.email}`,
  });
  // Nothing of the visitor who was signed in is shown on this page.
  expect(screen.queryByText("Cedar Plumbing")).toBeNull();
  expect(queryClient.getQueryData(VENDOR_SESSION_KEY)).toEqual(other);
  await fillPasswords(NEW_PASSWORD, NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
  // The link's vendor is signed in, and its invoices are on their way: the
  // visitor's cached invoices are not drawn in the meantime.
  expect(await screen.findByText("Birch Landscaping")).toBeTruthy();
  await vi.waitFor(() => expect(answerInvoices).toBeDefined());
  expect(screen.getByText(LOADING)).toBeTruthy();
  expect(screen.queryByText("INV-THEIRS-7")).toBeNull();
  expect(screen.queryByText("911.00")).toBeNull();
  answerInvoices?.(none());
  expect(await screen.findByText(NO_INVOICE)).toBeTruthy();
  expect(screen.getByText("Birch Landscaping")).toBeTruthy();
  expect(screen.queryByText("Cedar Plumbing")).toBeNull();
  expect(screen.queryByText("INV-THEIRS-7")).toBeNull();
  expect(queryClient.getQueryData(VENDOR_SESSION_KEY)).toEqual(VENDOR);
  // Who is signed in was asked once, when the portal started.
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
  expect(seen().filter((call) => call === CSRF)).toHaveLength(1);
});

// React's strict mode mounts a page twice in development. The token was
// read once and is still held the second time, when the address no longer
// has it.
test("the vendor's activate page still holds the token when it is mounted twice", async () => {
  const { calls, seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
    [INVITE]: () =>
      json(200, { name: "Birch Landscaping", email: VENDOR.email }),
    [ACTIVATE]: () => json(200, VENDOR),
    [INVOICES]: () => none(),
  });
  renderAt(
    `${ACTIVATE_PAGE}#token=${TOKEN}`,
    <StrictMode>
      <Root />
      <Where />
    </StrictMode>,
  );
  expect(
    await screen.findByRole("heading", {
      name: `Set a password for ${VENDOR.email}`,
    }),
  ).toBeTruthy();
  expect(where()).toBe(ACTIVATE_PAGE);
  // Whatever was asked about the link was asked with the token, and after
  // the portal had started, which it did once.
  const asked = await bodiesOf(calls, "/api/vendor-portal/invite");
  expect(asked.length).toBeGreaterThan(0);
  for (const body of asked) {
    expect(body).toEqual({ token: TOKEN });
  }
  expect(seen().slice(0, 2)).toEqual([CSRF, ME]);
  expect(seen().filter((call) => call === ME)).toHaveLength(1);
  // The password is set with the token that is still held.
  await fillPasswords(NEW_PASSWORD, NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Set password" }));
  expect(await screen.findByText(NO_INVOICE)).toBeTruthy();
  expect(await bodiesOf(calls, "/api/vendor-portal/activate")).toEqual([
    { token: TOKEN, password: NEW_PASSWORD },
  ]);
  expect(where()).toBe(HOME);
});

// After one vendor signs out and a second signs in in the same browser, no
// invoice of the first is drawn at any moment, also before the second
// vendor's answer arrives: the vendor's portal removes every query it has
// cached but its own session's.
test("a second vendor in the same browser is never shown the first vendor's invoices", async () => {
  stubLocation(HOME);
  const second: VendorMe = {
    ...VENDOR,
    vendor: { name: "Cedar Plumbing" },
    email: "cedar@example.com",
  };
  const firstBill = invoice("INV-FIRST-1", 34700);
  const secondBill = invoice("INV-SECOND-2", 5000);
  let who: VendorMe | null = VENDOR;
  let hold = false;
  // The answer to the second vendor's request for its invoices, held back.
  const held: ((response: Response) => void)[] = [];
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, VENDOR),
    [INVOICES]: () => {
      if (hold) {
        return new Promise<Response>((resolve) => {
          held.push(resolve);
        });
      }
      return json(200, pageOf([who === VENDOR ? firstBill : secondBill]));
    },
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
  // vendor's invoice.
  const drawn: string[] = [];
  let watching = false;
  const observer = new MutationObserver(() => {
    const text = document.body.textContent ?? "";
    if (watching && (text.includes("INV-FIRST-1") || text.includes("347.00"))) {
      drawn.push(text);
    }
  });
  observer.observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
  });

  // Twice: once as the pages leave things, and once with the first
  // vendor's answers put back into the cache, as if something had kept
  // them, so that the sign-in itself must be what removes them.
  for (const leftBehind of [false, true]) {
    watching = false;
    who = VENDOR;
    hold = false;
    held.length = 0;
    queryClient.clear();
    // The browser has been used to sign in to this company before.
    window.localStorage.setItem(REMEMBERED, VENDOR.company.id);
    const view = renderRoot(HOME);
    // The first vendor reads its invoice.
    await vi.waitFor(() => expect(numbers()).toEqual(["INV-FIRST-1"]));
    expect(screen.getByText("Birch Landscaping")).toBeTruthy();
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
    ).toEqual([VENDOR_SESSION_KEY]);
    if (leftBehind) {
      queryClient.setQueryData([VENDOR_DATA_KEY, "invoices", "waiting"], {
        pages: [pageOf([firstBill])],
        pageParams: [undefined],
      });
      queryClient.setQueryData(["left-by-someone"], "anything");
    }

    // The second vendor signs in, and its invoices take a while.
    hold = true;
    await userEvent.type(screen.getByLabelText("Email"), second.email);
    await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByText("Cedar Plumbing")).toBeTruthy();
    await vi.waitFor(() => expect(held).toHaveLength(1));
    // Before the answer arrives: the vendor's name, "Loading…", and nothing
    // of the first vendor's, on the page or in the cache.
    expect(screen.getByText(LOADING)).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
    expect(screen.queryByText("Birch Landscaping")).toBeNull();
    expect(queryClient.getQueryData(["left-by-someone"])).toBeUndefined();
    expect(
      queryClient.getQueryData([VENDOR_DATA_KEY, "invoices", "waiting"]),
    ).toBeUndefined();
    await settled();
    hold = false;
    for (const answer of held) {
      answer(json(200, pageOf([secondBill])));
    }
    await vi.waitFor(() => expect(numbers()).toEqual(["INV-SECOND-2"]));
    expect(screen.queryByText("INV-FIRST-1")).toBeNull();
    expect(drawn, `left behind: ${leftBehind}`).toEqual([]);
    view.unmount();
  }
  observer.disconnect();
});

// Sign-in says what went wrong in one of three sentences, sends the
// company's id of its address, and a visitor who is already signed in is
// sent on to their page.
test("the vendor's sign-in shows its three messages and passes a signed-in visitor on", async () => {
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
    const { calls, seen } = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(401, { detail: "Unauthorized" }),
      [LOGIN]: answer,
    });
    const view = renderRoot(SIGN_IN);
    await userEvent.type(await screen.findByLabelText("Email"), VENDOR.email);
    await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
    await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect((await screen.findByRole("alert")).textContent).toBe(message);
    // The company's id was sent with the two fields, from the address.
    expect(await bodiesOf(calls, "/api/vendor-portal/login")).toEqual([
      {
        company_id: VENDOR.company.id,
        email: VENDOR.email,
        password: NEW_PASSWORD,
      },
    ]);
    // Still on that company's sign-in page, and never sent to the staff
    // one; the sign-in went to the vendor's endpoint and to no other.
    expect(where()).toBe(SIGN_IN);
    expect(assign).not.toHaveBeenCalled();
    expect(seen().filter((call) => call.startsWith("POST"))).toEqual([LOGIN]);
    // A sign-in that failed is not remembered.
    expect(window.localStorage.getItem(REMEMBERED)).toBeNull();
    view.unmount();
    queryClient.clear();
  }

  // The id is the address's, whatever the browser remembers.
  const elsewhere = "01960000-0000-7000-8000-00000000000b";
  window.localStorage.setItem(REMEMBERED, VENDOR.company.id);
  const other = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
    [LOGIN]: () => json(401, { error: "invalid_credentials" }),
  });
  let view = renderRoot(`/vendor-portal/signin/${elsewhere}`);
  await userEvent.type(await screen.findByLabelText("Email"), VENDOR.email);
  await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  await screen.findByRole("alert");
  expect(await bodiesOf(other.calls, "/api/vendor-portal/login")).toEqual([
    { company_id: elsewhere, email: VENDOR.email, password: NEW_PASSWORD },
  ]);
  expect(window.localStorage.getItem(REMEMBERED)).toBe(VENDOR.company.id);
  view.unmount();
  queryClient.clear();
  window.localStorage.clear();

  // Already signed in: neither sign-in page is shown.
  for (const path of [
    SIGN_IN,
    `/vendor-portal/signin/${elsewhere}`,
    "/vendor-portal/signin",
  ]) {
    const { seen } = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(200, VENDOR),
      [INVOICES]: () => none(),
    });
    view = renderRoot(path);
    expect(await screen.findByText(NO_INVOICE), path).toBeTruthy();
    expect(where(), path).toBe(HOME);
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
test("/vendor-portal/signin with no company shows its text and no form", async () => {
  const assign = stubLocation("/vendor-portal/signin");
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
  });
  renderRoot("/vendor-portal/signin");
  expect(await screen.findByText(NO_ADDRESS)).toBeTruthy();
  expect(where()).toBe("/vendor-portal/signin");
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

// Signing in keeps the company in the browser, under `vendor-portal.company`
// and under no other key: what the owner's portal remembers is neither
// written nor read.
test("signing in remembers the company under the vendor portal's own key", async () => {
  stubLocation(SIGN_IN);
  // The browser remembers another company for the owner's portal.
  const owners = "01960000-0000-7000-8000-00000000000c";
  window.localStorage.setItem(OWNERS_KEY, owners);
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
    [LOGIN]: () => json(200, VENDOR),
    [INVOICES]: () => none(),
  });
  const view = renderRoot(SIGN_IN);
  expect(window.localStorage.getItem(REMEMBERED)).toBeNull();
  await userEvent.type(await screen.findByLabelText("Email"), VENDOR.email);
  await userEvent.type(screen.getByLabelText("Password"), NEW_PASSWORD);
  await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText(NO_INVOICE)).toBeTruthy();
  expect(where()).toBe(HOME);
  expect(window.localStorage.getItem(REMEMBERED)).toBe(VENDOR.company.id);
  // The owner's key holds what it held, and nothing else was written.
  expect(window.localStorage.getItem(OWNERS_KEY)).toBe(owners);
  expect(window.localStorage.length).toBe(2);
  view.unmount();
  queryClient.clear();

  // And it is not read: a browser that remembers a company for the
  // owner's portal alone is led to the page with no company.
  window.localStorage.clear();
  window.localStorage.setItem(OWNERS_KEY, VENDOR.company.id);
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(401, { detail: "Unauthorized" }),
  });
  renderRoot(HOME);
  expect(await screen.findByText(NO_ADDRESS)).toBeTruthy();
  expect(where()).toBe("/vendor-portal/signin");
});

// Anyone not signed in is sent to the sign-in address of the company the
// browser remembers, and so is anyone who signs out; with no company
// remembered, to the page that says to use the address they were given;
// and never to the staff sign-in page or the owner's.
test("signed out, /vendor-portal leads to the remembered company's sign-in page and never to /signin", async () => {
  const signedOut = () => json(401, { detail: "Unauthorized" });
  // What the browser remembers, and where a visitor with no session ends.
  const remembered: [string | null, string][] = [
    [VENDOR.company.id, SIGN_IN],
    [null, "/vendor-portal/signin"],
    // Something that is no id is not an address of a sign-in page.
    ["../../signin", "/vendor-portal/signin"],
    ["", "/vendor-portal/signin"],
  ];
  for (const [kept, landing] of remembered) {
    const prepare = () => {
      window.localStorage.clear();
      if (kept !== null) {
        window.localStorage.setItem(REMEMBERED, kept);
      }
      return stubLocation(HOME);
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
      expect(screen.queryByText("Birch Landscaping")).toBeNull();
    };

    // Opened signed out.
    let assign = prepare();
    let stub = stubFetch({ [CSRF]: () => noContent(), [ME]: signedOut });
    let view = renderRoot(HOME);
    await landed();
    expect(assign).not.toHaveBeenCalled();
    expect(stub.seen()).toEqual([CSRF, ME]);
    view.unmount();
    queryClient.clear();

    // An address under /vendor-portal that is no page leads to
    // /vendor-portal, and from there, signed out, to the same place.
    assign = prepare();
    stub = stubFetch({ [CSRF]: () => noContent(), [ME]: signedOut });
    view = renderRoot("/vendor-portal/nothing/here");
    await landed();
    expect(assign).not.toHaveBeenCalled();
    view.unmount();
    queryClient.clear();

    // Signing out.
    assign = prepare();
    stub = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(200, VENDOR),
      [INVOICES]: () => none(),
      [LOGOUT]: () => noContent(),
    });
    view = renderRoot(HOME);
    await userEvent.click(
      await screen.findByRole("button", { name: "Sign out" }),
    );
    await landed();
    expect(assign).not.toHaveBeenCalled();
    expect(stub.seen()).toContain(LOGOUT);
    expect(
      stub
        .seen()
        .filter(
          (call) => call.startsWith(STAFF_ME) || call.includes("/api/portal/"),
        ),
    ).toEqual([]);
    // Signing out forgets the vendor, not the company's address.
    expect(window.localStorage.getItem(REMEMBERED)).toBe(kept);
    view.unmount();
    queryClient.clear();
  }
});

// Any other path under /vendor-portal leads to /vendor-portal: a signed-in
// vendor sees its page there.
test("an unknown path under /vendor-portal leads to /vendor-portal", async () => {
  for (const path of [
    "/vendor-portal/nothing/here",
    "/vendor-portal/invoices",
    "/vendor-portal/signin/a/b",
    "/vendor-portal/activate/again",
    "/vendor-portal/associations/01960000-0000-7000-8000-0000000000a1/assessments",
  ]) {
    stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(200, VENDOR),
      [INVOICES]: () => none(),
    });
    const view = renderRoot(path);
    expect(await screen.findByText(NO_INVOICE), path).toBeTruthy();
    expect(where(), path).toBe(HOME);
    view.unmount();
    queryClient.clear();
  }
});

// protects=M3-5 criterion 15, its second half: `web/src/Root.tsx` mounts the vendors' app for `/vendor-portal` and what is under it, the owners' for `/portal` and what is under it, and the staff's for everything else, `/vendor-portals` and `/portal-x` among it; each app asks its own endpoint who is signed in, once, and neither of the other two: the staff's `GET /api/me` is never asked on a vendor's page;
// fails_when=the vendor's path is asked without its slash, so that `/vendor-portals` or `/vendor-portal-x` mounts the vendors' app; the owner's path is asked first or by its letters alone, so that `/portal-x` or `/portals` mounts the owners' app; a path under `/vendor-portal` mounts the owners' app or the staff's; or a page of one app asks another app's endpoint who is signed in;
// no_claim=which app is mounted is read from the one request each makes when it starts, with all three answered: what each app then draws is its own tests'. The staff app draws nothing at an address it has no page for.
test("Root mounts the vendor's app for /vendor-portal and under it, the owner's for /portal and under it, and the staff's for everything else", async () => {
  const whoIsAsked = [ME, OWNER_ME, STAFF_ME];
  // Each address, and the one endpoint that is asked who is signed in.
  const mounted: [string, string][] = [
    // The vendors' app.
    [HOME, ME],
    ["/vendor-portal/", ME],
    ["/vendor-portal/signin", ME],
    [SIGN_IN, ME],
    [ACTIVATE_PAGE, ME],
    ["/vendor-portal/nothing/here", ME],
    // An address under the vendor's that holds the owner's letters.
    ["/vendor-portal/portal", ME],
    // The owners' app.
    ["/portal", OWNER_ME],
    ["/portal/", OWNER_ME],
    ["/portal/signin", OWNER_ME],
    [`/portal/signin/${VENDOR.company.id}`, OWNER_ME],
    ["/portal/activate", OWNER_ME],
    // An address under the owner's that holds the vendor's letters.
    ["/portal/vendor-portal", OWNER_ME],
    // Everything else is the staff's: an address that only begins with
    // the letters of a portal is no portal's.
    ["/vendor-portals", STAFF_ME],
    ["/vendor-portal-x", STAFF_ME],
    ["/vendor-portalx/signin", STAFF_ME],
    ["/portal-x", STAFF_ME],
    ["/portals", STAFF_ME],
    ["/portal-invites", STAFF_ME],
    ["/vendor", STAFF_ME],
    ["/signin", STAFF_ME],
  ];
  for (const [path, asked] of mounted) {
    const { seen } = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(401, { detail: "Unauthorized" }),
      [OWNER_ME]: () => json(401, { detail: "Unauthorized" }),
      [STAFF_ME]: () => json(401, { detail: "Unauthorized" }),
    });
    const view = renderRoot(path);
    const whoWasAsked = () =>
      seen().filter((call) => whoIsAsked.includes(call));
    await vi.waitFor(() => expect(whoWasAsked(), path).toHaveLength(1));
    await settled();
    // One app was mounted: it asked its own endpoint, once, and neither
    // of the other two was asked at all.
    expect(whoWasAsked(), path).toEqual([asked]);
    // The vendors' app alone draws the element its rules begin with.
    expect(document.querySelector(".vendor-portal") !== null, path).toBe(
      asked === ME,
    );
    view.unmount();
    queryClient.clear();
  }

  // On a staff page that is drawn, the staff app asks who is signed in,
  // once, and the vendor's portal is never asked.
  for (const path of ["/associations", "/"]) {
    const { seen } = stubFetch({
      [CSRF]: () => noContent(),
      [STAFF_ME]: () => json(200, ADMIN),
      "GET /api/work/associations": () => json(200, { items: [] }),
    });
    const view = renderRoot(path);
    await vi.waitFor(() =>
      expect(seen().filter((call) => call === STAFF_ME)).toHaveLength(1),
    );
    await settled();
    expect(
      seen().filter((call) => call === STAFF_ME),
      path,
    ).toHaveLength(1);
    expect(seen(), path).not.toContain(ME);
    view.unmount();
    queryClient.clear();
  }

  // The two rules themselves: `/vendor-portal` and what is under it is
  // the vendors' app, `/portal` and what is under it the owners', and an
  // address that merely begins with those letters is neither.
  const vendors = [
    "/vendor-portal",
    "/vendor-portal/",
    "/vendor-portal/signin",
    SIGN_IN,
    "/vendor-portal/activate",
  ];
  expect(vendors.map(isVendorPortalPath)).toEqual([
    true,
    true,
    true,
    true,
    true,
  ]);
  expect(vendors.map(isPortalPath)).toEqual([
    false,
    false,
    false,
    false,
    false,
  ]);
  const others = [
    "/",
    "/associations",
    "/vendor-portals",
    "/vendor-portal-x",
    "/vendor-portalx",
    "/vendors",
    "/portal",
    "/portal/vendor-portal",
    "/portal-x",
    "/signin",
    "",
  ];
  expect(others.map(isVendorPortalPath)).toEqual(others.map(() => false));
  expect(["/portal", "/portal/", "/portal/signin"].map(isPortalPath)).toEqual([
    true,
    true,
    true,
  ]);
  expect(
    ["/portal-x", "/portals", "/vendor-portals", "/vendor-portal"].map(
      isPortalPath,
    ),
  ).toEqual([false, false, false, false]);
});

// The vendors' app and the staff app share the address space and nothing
// else: on each of its paths the vendors' app asks for the CSRF cookie and
// then who is signed in to it, once, and never the staff's GET /api/me.
test("a vendor's page never asks /api/me", async () => {
  for (const path of [HOME, "/vendor-portal/signin", SIGN_IN, ACTIVATE_PAGE]) {
    const { seen } = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () => json(401, { detail: "Unauthorized" }),
    });
    const view = renderRoot(path);
    await screen.findByRole(path === ACTIVATE_PAGE ? "alert" : "heading");
    await settled();
    expect(seen(), path).not.toContain(STAFF_ME);
    expect(seen(), path).not.toContain(OWNER_ME);
    expect(seen(), path).toEqual([CSRF, ME]);
    view.unmount();
    queryClient.clear();
  }

  // Signed in and reading: the same, with the page's one reading after.
  const { seen } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, VENDOR),
    [INVOICES]: () => none(),
  });
  renderRoot(HOME);
  expect(await screen.findByText(NO_INVOICE)).toBeTruthy();
  await settled();
  expect(seen()).toEqual([CSRF, ME, `${INVOICES}?status=waiting&limit=50`]);
});

// The vendor portal's client sends the CSRF cookie back as a header on a
// POST, read afresh each time, and has no rule of its own for a 401.
test("the vendor portal's client sends X-CSRFToken and leaves a 401 to the page", async () => {
  const assign = stubLocation(HOME);
  const { calls } = stubFetch({
    [LOGIN]: () => json(200, VENDOR),
    [LOGOUT]: () => json(401, { detail: "Unauthorized" }),
    [INVOICES]: () => json(401, { detail: "Unauthorized" }),
  });
  const cookie = vi.spyOn(document, "cookie", "get");
  cookie.mockReturnValue("sessionid=opaque; csrftoken=token-before-login");
  await vendorApi.POST("/api/vendor-portal/login", {
    body: {
      company_id: VENDOR.company.id,
      email: VENDOR.email,
      password: NEW_PASSWORD,
    },
  });
  // Django rotates the token at sign-in.
  cookie.mockReturnValue("sessionid=opaque; csrftoken=token-after-login");
  const out = await vendorApi.POST("/api/vendor-portal/logout");
  const read = await vendorApi.GET("/api/vendor-portal/invoices");

  expect(calls.map((request) => request.headers.get("X-CSRFToken"))).toEqual([
    "token-before-login",
    "token-after-login",
    null,
  ]);
  expect([out.response.status, read.response.status]).toEqual([401, 401]);
  expect(assign).not.toHaveBeenCalled();
});

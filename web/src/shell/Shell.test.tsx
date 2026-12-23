// The shell of the staff's screens (docs/specs/d1-look-of-the-screens.md,
// D1-1 to D1-4): the side navigation, the tabs of an association and
// `main`, at every route of the staff app that draws a page.
import { act, fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useEffect } from "react";
import { useNavigate } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import appSource from "../App.tsx?raw";
import {
  ADMIN,
  associationRow,
  json,
  noContent,
  renderAt,
  stubFetch,
} from "../test/helpers";
import { associationPlace, isAtOrUnder, rowPositionFor, TABS } from "./Shell";
import shellSource from "./Shell.tsx?raw";
import { WAITING_KEY } from "./waiting";

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const OTHER_ID = "01960000-0000-7000-8000-0000000000a2";
const PACKET_ID = "01960000-0000-7000-8000-0000000000c1";
const PLAN_ID = "01960000-0000-7000-8000-0000000000f7";
const DOCUMENT_ID = "01960000-0000-7000-8000-0000000000d1";
const QUESTIONNAIRE_ID = "01960000-0000-7000-8000-0000000000e1";
// A made-up invoice email's id.
const EMAIL_ID = "01960000-0000-7000-8000-0000000000e2";
// A made-up owner's email's id.
const OWNER_EMAIL_ID = "01960000-0000-7000-8000-0000000000e3";
// A made-up id of a question an owner asked in the portal.
const OWNER_QUESTION_ID = "01960000-0000-7000-8000-0000000000e4";
// A made-up id of a request to change the outside of a home.
const CHANGE_REQUEST_ID = "01960000-0000-7000-8000-0000000000f7";
const SUBMISSION_ID = "01960000-0000-7000-8000-0000000000f6";
const VENDOR_ID = "01960000-0000-7000-8000-0000000000e1";
// A made-up run's id: its kind, a colon and the id of the row it is read from.
const RUN_ID = "invoice-coding:01960000-0000-7000-8000-0000000000f1";
// A made-up round's id and a made-up violation's.
const ROUND_ID = "01960000-0000-7000-8000-0000000000f2";
const VIOLATION_ID = "01960000-0000-7000-8000-0000000000f3";
const UNDER = `/associations/${ASSOCIATION_ID}`;

// The header's one request for the association, and what answers it.
const HEADER_ROUTE = `GET /api/work/associations/${ASSOCIATION_ID}`;
const ABBOTT = {
  id: ASSOCIATION_ID,
  name: "Abbott Townhomes",
  kind: "townhome",
  unit_count: 84,
  closed_through: "2025-02",
  open_from: "2025-03",
};
const BAKER = {
  id: OTHER_ID,
  name: "Baker Condominiums",
  kind: "condo",
  unit_count: 212,
  closed_through: null,
  open_from: null,
};

/** The header of an association, which stands above the tabs. */
function header(): HTMLElement {
  return screen.getByRole("region", { name: "Association in view" });
}

// The twelve links of the side navigation, in order, with their addresses.
const MAIN_LINKS = [
  ["Today", "/today"],
  ["Work", "/work"],
  ["Associations", "/associations"],
  ["Vendors", "/vendors"],
  ["Invoice inbox", "/invoices"],
  ["Lender questionnaires", "/questionnaires"],
  ["Owner emails", "/owner-emails"],
  ["Owner questions", "/owner-questions"],
  ["Architectural requests", "/architectural-requests"],
  ["Agents", "/agents"],
  ["Audit log", "/audit"],
  ["Staff", "/staff"],
];

// The eleven tabs of an association, in order, with their addresses.
const TAB_LINKS = [
  ["Trial balance", `${UNDER}/trial-balance`],
  ["Bills", `${UNDER}/bills`],
  ["Bank", `${UNDER}/bank`],
  ["Close", `${UNDER}/close`],
  ["Statements", `${UNDER}/statements`],
  ["Board packets", `${UNDER}/board-packets`],
  ["Reserve plan", `${UNDER}/reserve-plan`],
  ["Owners", `${UNDER}/owners`],
  ["Documents", `${UNDER}/documents`],
  ["Rule sheet", `${UNDER}/rule-sheet`],
  ["Inspections", `${UNDER}/inspections`],
];

// The forty-one routes of the staff app that draw a page inside the shell:
// every route of App.tsx but /signin and the one that only leads on from
// `/`. For each: its address, the link of the side navigation that is
// marked there, the tab that is marked there, or null where there are no
// tabs, and the page's own heading.
const ROUTES: [string, string, string | null, string][] = [
  ["/associations", "Associations", null, "Associations"],
  [`${UNDER}/trial-balance`, "Associations", "Trial balance", "Trial balance"],
  [`${UNDER}/bills`, "Associations", "Bills", "Bills"],
  [`${UNDER}/bank`, "Associations", "Bank", "Bank reconciliation"],
  // The close desk, with the tab after Bank.
  [`${UNDER}/close`, "Associations", "Close", "Close desk"],
  [`${UNDER}/owners`, "Associations", "Owners", "Owners"],
  [`${UNDER}/statements`, "Associations", "Statements", "Statements"],
  [`${UNDER}/board-packets`, "Associations", "Board packets", "Board packets"],
  // The drafted reports are under the packets' address, and have their tab.
  [
    `${UNDER}/board-packets/reports`,
    "Associations",
    "Board packets",
    "Drafted reports",
  ],
  [
    `${UNDER}/board-packets/${PACKET_ID}`,
    "Associations",
    "Board packets",
    "Board packet",
  ],
  // The reserve plans, and one of them open
  // (docs/specs/f1-reserve-fund-planner.md).
  [`${UNDER}/reserve-plan`, "Associations", "Reserve plan", "Reserve plan"],
  [
    `${UNDER}/reserve-plan/${PLAN_ID}`,
    "Associations",
    "Reserve plan",
    "Reserve plan",
  ],
  [`${UNDER}/documents`, "Associations", "Documents", "Documents"],
  [
    `${UNDER}/documents/${DOCUMENT_ID}`,
    "Associations",
    "Documents",
    "Documents",
  ],
  // What the documents say of an association's rules
  // (docs/specs/m5-1-association-onboarding.md).
  [`${UNDER}/rule-sheet`, "Associations", "Rule sheet", "Rule sheet"],
  // The six addresses of the inspections, all one page with one tab
  // (docs/specs/m4-7-1-inspections.md): the rounds, a round, the
  // violations, a violation, a letter and the rule lines.
  [`${UNDER}/inspections`, "Associations", "Inspections", "Inspections"],
  [
    `${UNDER}/inspections/rounds/${ROUND_ID}`,
    "Associations",
    "Inspections",
    "Inspections",
  ],
  [
    `${UNDER}/inspections/violations`,
    "Associations",
    "Inspections",
    "Inspections",
  ],
  [
    `${UNDER}/inspections/violations/${VIOLATION_ID}`,
    "Associations",
    "Inspections",
    "Inspections",
  ],
  [
    `${UNDER}/inspections/violations/${VIOLATION_ID}/notices/1`,
    "Associations",
    "Inspections",
    "Inspections",
  ],
  [`${UNDER}/inspections/rules`, "Associations", "Inspections", "Inspections"],
  ["/audit", "Audit log", null, "Audit log"],
  ["/invoices", "Invoice inbox", null, "Invoice inbox"],
  // An email is under the inbox's address, and has its place.
  [`/invoices/${EMAIL_ID}`, "Invoice inbox", null, "Invoice inbox"],
  // The inbox's second tab, and an invoice a vendor sent, which has its
  // place (docs/specs/m3-6-a-vendor-sends-an-invoice.md).
  ["/invoices/from-vendors", "Invoice inbox", null, "Invoice inbox"],
  [
    `/invoices/from-vendors/${SUBMISSION_ID}`,
    "Invoice inbox",
    null,
    "Invoice inbox",
  ],
  ["/questionnaires", "Lender questionnaires", null, "Lender questionnaires"],
  // A questionnaire is under the list's address, and has its place.
  [
    `/questionnaires/${QUESTIONNAIRE_ID}`,
    "Lender questionnaires",
    null,
    "Lender questionnaires",
  ],
  // The owners' emails, and an email under the list's address, which has
  // its place (docs/specs/m4-2-1-owner-emails.md).
  ["/owner-emails", "Owner emails", null, "Owner emails"],
  [`/owner-emails/${OWNER_EMAIL_ID}`, "Owner emails", null, "Owner emails"],
  // The questions owners asked in the portal, and one of them, which has the
  // list's place (docs/specs/m4-3-homeowner-assistant.md).
  ["/owner-questions", "Owner questions", null, "Owner questions"],
  [
    `/owner-questions/${OWNER_QUESTION_ID}`,
    "Owner questions",
    null,
    "Owner questions",
  ],
  // What owners asked to change about their homes, and one of them, which has
  // the list's place (docs/specs/m2-3-architectural-requests.md).
  [
    "/architectural-requests",
    "Architectural requests",
    null,
    "Architectural requests",
  ],
  [
    `/architectural-requests/${CHANGE_REQUEST_ID}`,
    "Architectural requests",
    null,
    "Architectural requests",
  ],
  ["/vendors", "Vendors", null, "Vendors"],
  [`/vendors/${VENDOR_ID}`, "Vendors", null, "Vendor"],
  ["/today", "Today", null, "Today"],
  ["/work", "Work", null, "Work"],
  ["/agents", "Agents", null, "Agents"],
  // The page Track record is part of the agents.
  ["/agents/record", "Agents", null, "Track record"],
  // A run is under the list's address, and has its place.
  [`/agents/${RUN_ID}`, "Agents", null, "Agents"],
  ["/staff", "Staff", null, "Staff"],
];

/**
 * A fetch that answers the two requests of the session and fails every
 * other one with a 500, so that a page can be drawn at any route without
 * its data: each page then shows its heading and that it could not load.
 * Returns the requests made, as "METHOD /path".
 */
function stubSessionOnly(): string[] {
  const seen: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const key = `${request.method} ${new URL(request.url).pathname}`;
      seen.push(key);
      if (key === "GET /api/auth/csrf") {
        return noContent();
      }
      if (key === "GET /api/me") {
        return json(200, ADMIN);
      }
      return json(500, { detail: "Server error" });
    }),
  );
  return seen;
}

function linksOf(nav: HTMLElement): (string | null)[][] {
  return within(nav)
    .getAllByRole("link")
    .map((link) => [link.textContent, link.getAttribute("href")]);
}

/** The words of the links of a `nav` that are marked as the current place. */
function marked(nav: HTMLElement): (string | null)[] {
  return within(nav)
    .getAllByRole("link")
    .filter((link) => link.hasAttribute("aria-current"))
    .map((link) => {
      expect(link.getAttribute("aria-current")).toBe("page");
      return link.textContent;
    });
}

// protects=at every route of the staff app a person sees where they are and can go to every other place: the side navigation with its twelve links and one of them marked, the eleven tabs of the association with the page's own marked, and the page in `main`;
// fails_when=a route is drawn without the shell, a link is missing, out of order or has a wrong address, no link or two are marked, the wrong one is, the tabs show where there is no association or are inside `main`, or an icon holds text or is not hidden;
// no_claim=every request but the session's is answered 500, so each page shows its failed state; how any of it looks is not checked here.
test.each(ROUTES)(
  "%s is drawn in the shell, with %s marked in the side navigation and the tab %s",
  async (path, place, tab, heading) => {
    stubSessionOnly();
    const { container } = renderAt(path, <App />);

    const main = await screen.findByRole("main");
    expect(screen.getAllByRole("main")).toHaveLength(1);
    // The page is in `main`: its heading is there.
    expect(
      within(main).getByRole("heading", { level: 1, name: heading }),
    ).toBeTruthy();
    expect(main.className).toBe("");

    // The side navigation is the one header, with both classes.
    const headers = container.querySelectorAll("header.app-header");
    expect(headers).toHaveLength(1);
    const header = headers[0] as HTMLElement;
    expect(header.className).toBe("app-header side");
    expect(header.contains(main)).toBe(false);
    // It holds, in this order: the brand, the navigation, who is signed
    // in, and the button that signs out.
    const [brand, nav, who, signOut, ...more] = Array.from(header.children);
    expect(more).toEqual([]);
    expect([brand?.tagName, brand?.className]).toEqual(["SPAN", "brand"]);
    expect(brand?.textContent).toBe("homeagent");
    // The mark stands before the word.
    expect(brand?.firstElementChild?.tagName.toLowerCase()).toBe("svg");
    expect(nav).toBe(screen.getByRole("navigation", { name: "Main" }));
    expect([who?.tagName, who?.className]).toEqual(["SPAN", "who"]);
    expect(who?.textContent).toBe(ADMIN.label);
    expect([signOut?.tagName, signOut?.textContent]).toEqual([
      "BUTTON",
      "Sign out",
    ]);
    expect(linksOf(nav as HTMLElement)).toEqual(MAIN_LINKS);
    expect(marked(nav as HTMLElement)).toEqual([place]);

    // The tabs: on a page of an association, and nowhere else.
    const tabs = screen.queryByRole("navigation", { name: "Association" });
    if (tab === null) {
      expect(tabs).toBeNull();
      // The inbox has two tabs of its own, inside `main`, and no other page
      // without an association has a second row of links.
      expect(
        screen
          .getAllByRole("navigation")
          .map((one) => one.getAttribute("aria-label")),
      ).toEqual(place === "Invoice inbox" ? ["Main", "Invoices"] : ["Main"]);
    } else {
      expect(tabs).not.toBeNull();
      const found = tabs as HTMLElement;
      expect(linksOf(found)).toEqual(TAB_LINKS);
      expect(marked(found)).toEqual([tab]);
      // Outside `main` and the header, and above `main`.
      expect(main.contains(found)).toBe(false);
      expect(header.contains(found)).toBe(false);
      expect(
        found.compareDocumentPosition(main) & Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
    }

    // The mark and the icons are decoration: hidden, and with no text.
    const drawings = container.querySelectorAll("header.app-header svg");
    expect(drawings).toHaveLength(13);
    for (const drawing of drawings) {
      expect(drawing.getAttribute("aria-hidden")).toBe("true");
      expect(drawing.textContent).toBe("");
      expect(drawing.querySelector("title, desc, text")).toBeNull();
    }
  },
);

// protects=the tabs lead to the pages of the association a person is in, whichever it is;
// fails_when=a tab's address holds another association's id, or the wrong tab is marked for a path under a page of an association;
// no_claim=the function is called alone; the routes are drawn in the test above.
test("the tabs are read from the address alone", () => {
  expect(associationPlace(`${UNDER}/board-packets/${PACKET_ID}`)).toEqual({
    associationId: ASSOCIATION_ID,
    segment: "board-packets",
  });
  expect(associationPlace("/associations/another/bills")).toEqual({
    associationId: "another",
    segment: "bills",
  });
  for (const path of [
    "/associations",
    "/associations/",
    `/associations/${ASSOCIATION_ID}`,
    `/associations/${ASSOCIATION_ID}/`,
    "/invoices",
    "/audit",
    "/",
    `/portal/${ASSOCIATION_ID}/bills`,
  ]) {
    expect(associationPlace(path), path).toBeNull();
  }

  expect(isAtOrUnder("/associations", "/associations")).toBe(true);
  expect(isAtOrUnder(`${UNDER}/bank`, "/associations")).toBe(true);
  // A path that only begins with the same letters is another place.
  expect(isAtOrUnder("/associations-old", "/associations")).toBe(false);
  expect(isAtOrUnder("/audit", "/associations")).toBe(false);
  expect(isAtOrUnder("/invoices", "/audit")).toBe(false);
});

// protects=a person moves between the places by the side navigation and between an association's pages by its tabs, and the marks follow;
// fails_when=a link of either navigation leads nowhere or to another place, or the mark stays behind;
// no_claim=every request but the session's is answered 500; the browser test follows the same links against the real server.
test("the links of both navigations lead to their pages, and the marks follow", async () => {
  stubSessionOnly();
  renderAt(`${UNDER}/bills`, <App />);
  const main = await screen.findByRole("main");
  const heading = () =>
    within(screen.getByRole("main")).getByRole("heading", { level: 1 })
      .textContent;
  expect(main).toBeTruthy();

  const tabs = () => screen.getByRole("navigation", { name: "Association" });
  await userEvent.click(within(tabs()).getByRole("link", { name: "Owners" }));
  expect(heading()).toBe("Owners");
  expect(marked(tabs())).toEqual(["Owners"]);
  await userEvent.click(
    within(tabs()).getByRole("link", { name: "Board packets" }),
  );
  expect(heading()).toBe("Board packets");
  expect(marked(tabs())).toEqual(["Board packets"]);

  const side = () => screen.getByRole("navigation", { name: "Main" });
  await userEvent.click(
    within(side()).getByRole("link", { name: "Audit log" }),
  );
  expect(heading()).toBe("Audit log");
  expect(marked(side())).toEqual(["Audit log"]);
  expect(screen.queryByRole("navigation", { name: "Association" })).toBeNull();
  await userEvent.click(
    within(side()).getByRole("link", { name: "Invoice inbox" }),
  );
  expect(heading()).toBe("Invoice inbox");
  expect(marked(side())).toEqual(["Invoice inbox"]);
  await userEvent.click(
    within(side()).getByRole("link", { name: "Lender questionnaires" }),
  );
  expect(heading()).toBe("Lender questionnaires");
  expect(marked(side())).toEqual(["Lender questionnaires"]);
  expect(screen.queryByRole("navigation", { name: "Association" })).toBeNull();
  await userEvent.click(
    within(side()).getByRole("link", { name: "Associations" }),
  );
  expect(heading()).toBe("Associations");
  expect(marked(side())).toEqual(["Associations"]);
});

// protects=the shell asks the server two things and no other: the header's one request on a page of an association, and the count of what waits, once when it is drawn; a page makes the requests it made before, and no other is made around it;
// fails_when=the shell, its navigation or its tabs make another request, the header asks more than its one reading or asks where there is no association, the count of what waits is asked twice or not at all, or a page's own requests change;
// no_claim=two pages, the associations and a trial balance; a request the test does not list fails the test by itself, through stubFetch, but for the count, which stubFetch answers with five zeros.
test("the shell asks the server nothing but the header's one request and the count of what waits", async () => {
  // The associations page: the session's two requests, and the list.
  const first = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/work/associations": () => json(200, { items: [] }),
  });
  const page = renderAt("/associations", <App />);
  expect(await screen.findByText("No associations yet")).toBeTruthy();
  expect(screen.getByRole("navigation", { name: "Main" })).toBeTruthy();
  // Long enough for a request that was going to be made to have been made.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(first.seenAll()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/associations",
    "GET /api/work/waiting",
  ]);
  page.unmount();
  const { queryClient } = await import("../api/client");
  queryClient.clear();

  // A trial balance: the session's two, the header's one, and the page's
  // two, the periods and the month.
  const second = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    [HEADER_ROUTE]: () => json(200, ABBOTT),
    [`GET /api${UNDER}/periods`]: () =>
      json(200, {
        items: [
          {
            label: "2025-02",
            first_day: "2025-02-01",
            last_day: "2025-02-28",
            status: "closed",
            closed_at: "2026-12-01T17:03:11.482913Z",
          },
        ],
      }),
    [`GET /api${UNDER}/trial-balance`]: () =>
      json(200, {
        association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
        period: {
          label: "2025-02",
          first_day: "2025-02-01",
          last_day: "2025-02-28",
          status: "closed",
          closed_at: "2026-12-01T17:03:11.482913Z",
        },
        funds: [],
        closing_debit_cents: 0,
        closing_credit_cents: 0,
      }),
  });
  renderAt(`${UNDER}/trial-balance`, <App />);
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(screen.getByRole("navigation", { name: "Association" })).toBeTruthy();
  // The header has its answer: the association's name, above the tabs.
  expect(
    await within(header()).findByRole("heading", {
      level: 2,
      name: "Abbott Townhomes",
    }),
  ).toBeTruthy();
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(second.seenAll()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    `GET /api/work/associations/${ASSOCIATION_ID}`,
    `GET /api${UNDER}/periods`,
    "GET /api/work/waiting",
    `GET /api${UNDER}/trial-balance?period=2025-02`,
  ]);
});

// protects=sign-in is a page of its own, with no navigation around it: its `main.signin` is the card;
// fails_when=the shell is drawn around sign-in, or a visitor with no session is shown the navigation;
// no_claim=requests are stubbed.
test("sign-in is not drawn by the shell", async () => {
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(401, { detail: "Unauthorized" }),
  });
  const { container } = renderAt("/signin", <App />);
  const main = await screen.findByRole("main");
  expect(main.className).toBe("signin");
  expect(within(main).getByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(container.querySelector("header")).toBeNull();
  expect(screen.queryByRole("navigation")).toBeNull();
  expect(container.querySelector(".shell")).toBeNull();
});

/** Whether an address is one a route's path stands for: each `:name` part
 * of the path stands for any one part of the address. */
function matches(path: string, address: string): boolean {
  const parts = path.split("/");
  const given = address.split("/");
  return (
    parts.length === given.length &&
    parts.every(
      (part, index) =>
        (part.startsWith(":") && given[index] !== "") || part === given[index],
    )
  );
}

// protects=C1-17: the list of routes above is every route of App.tsx that draws a page in the shell, so that a route which is added is drawn in the shell by the test above, or the list says it is missing;
// fails_when=App.tsx has a route drawn by `signedInPage` that no row of ROUTES is an address of, a row is the address of no such route, or a route is written so that this test does not see it;
// no_claim=App.tsx is read as text; that each row's page is drawn in the shell with its link marked is the test above's.
test("ROUTES holds every route of App.tsx that draws a page in the shell", () => {
  const every = [...appSource.matchAll(/<Route\s+path="([^"]+)"/g)].map(
    (found) => found[1] ?? "",
  );
  const inShell = [
    ...appSource.matchAll(
      /<Route\s+path="([^"]+)"\s+element=\{\s*signedInPage\(/g,
    ),
  ].map((found) => found[1] ?? "");
  // Every <Route> of the file is seen, and all but sign-in and the one that
  // only leads on from `/` are drawn in the shell.
  expect(every).toHaveLength((appSource.match(/<Route\b/g) ?? []).length);
  expect(every.filter((path) => !inShell.includes(path))).toEqual([
    "/signin",
    "/",
  ]);
  expect(new Set(inShell).size).toBe(inShell.length);

  const addresses = ROUTES.map(([address]) => address);
  // Every route is some row's address, and every row some route's.
  for (const path of inShell) {
    expect(
      addresses.some((address) => matches(path, address)),
      `no row of ROUTES is an address of ${path}`,
    ).toBe(true);
  }
  for (const address of addresses) {
    expect(
      inShell.some((path) => matches(path, address)),
      `${address} is the address of no route`,
    ).toBe(true);
  }
  // One row for each route, and the count the comment above gives.
  expect(new Set(addresses).size).toBe(addresses.length);
  expect(ROUTES).toHaveLength(inShell.length);
  expect(ROUTES).toHaveLength(42);

  // The matching itself: a `:name` part stands for one part, and no more.
  expect(matches("/agents/:runId", `/agents/${RUN_ID}`)).toBe(true);
  expect(matches("/agents/:runId", "/agents")).toBe(false);
  expect(matches("/agents/:runId", "/agents/")).toBe(false);
  expect(matches("/agents/:runId", "/agents/a/b")).toBe(false);
  expect(matches("/agents", "/agent")).toBe(false);
  expect(matches("/today", "/work")).toBe(false);
});

// protects=C1-14: the row of links is moved to the nearest place that shows the marked link whole, with its room, and is left where it is when the link is there already;
// fails_when=a link past the row's end or before its start is not brought wholly in with 4px of room, a link that is in view moves the row, the row is sent before its start, or a part of a pixel is rounded so that the link is cut;
// no_claim=the function alone, with the six cases of the spec and four more; the browser test measures the row itself.
test("rowPositionFor gives the nearest place that shows a link whole", () => {
  const ROOM = 4;
  const WIDTH = 366;
  // In view at the row's start: the row stays.
  expect(rowPositionFor(0, WIDTH, 96, 200, ROOM)).toBe(0);
  // Past the row's end: its end comes to the row's end, less the room.
  expect(rowPositionFor(0, WIDTH, 380, 470, ROOM)).toBe(108);
  // A part of a pixel is rounded up, so that the link is not cut.
  expect(rowPositionFor(0, WIDTH, 741, 831.375, ROOM)).toBe(470);
  // Before the row's start: its start comes to the row's start.
  expect(rowPositionFor(465, WIDTH, 4, 70, ROOM)).toBe(0);
  // Never before the start of what the row scrolls.
  expect(rowPositionFor(0, WIDTH, 2, 60, ROOM)).toBe(0);
  // In view in a row that is scrolled: the row stays where it is.
  expect(rowPositionFor(100, WIDTH, 150, 250, ROOM)).toBe(100);

  // A move towards the start is rounded down.
  expect(rowPositionFor(465, WIDTH, 108.5, 200, ROOM)).toBe(104);
  // A link that only touches the room at an edge is in view, to the pixel.
  expect(rowPositionFor(100, WIDTH, 104, 462, ROOM)).toBe(100);
  expect(rowPositionFor(100, WIDTH, 103.5, 462, ROOM)).toBe(99);
  expect(rowPositionFor(100, WIDTH, 104, 462.5, ROOM)).toBe(101);
  // A row that is not at a whole pixel and need not move stays there.
  expect(rowPositionFor(100.5, WIDTH, 150, 250, ROOM)).toBe(100.5);
});

// protects=C1-14: the shell moves the row and nothing else: the window is not scrolled and the keyboard's place is not changed, when the app is first drawn and when a link leads on;
// fails_when=the shell calls scrollIntoView or window.scrollTo, or its source names scrollIntoView or focus;
// no_claim=jsdom lays nothing out, so the row is as wide as its links here and is not moved at all; the test below gives it a layout, and the browser test measures the real one.
test("the shell scrolls nothing into view and moves no focus", async () => {
  stubSessionOnly();
  const intoView = vi.fn();
  const scrollTo = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  const element = Element.prototype as unknown as {
    scrollIntoView?: () => void;
  };
  const before = element.scrollIntoView;
  element.scrollIntoView = intoView;
  try {
    renderAt("/audit", <App />);
    const main = await screen.findByRole("main");
    expect(
      within(main).getByRole("heading", { level: 1, name: "Audit log" }),
    ).toBeTruthy();
    const side = screen.getByRole("navigation", { name: "Main" });
    await userEvent.click(within(side).getByRole("link", { name: "Agents" }));
    expect(
      within(screen.getByRole("main")).getByRole("heading", {
        level: 1,
        name: "Agents",
      }),
    ).toBeTruthy();
    expect(marked(side)).toEqual(["Agents"]);
    expect(intoView).not.toHaveBeenCalled();
    expect(scrollTo).not.toHaveBeenCalled();
    expect(side.scrollLeft).toBe(0);
  } finally {
    if (before === undefined) {
      delete element.scrollIntoView;
    } else {
      element.scrollIntoView = before;
    }
  }

  // The shell's source names neither, in its code or in a comment.
  expect(shellSource.length).toBeGreaterThan(1000);
  expect(shellSource).toContain("scrollLeft");
  expect(shellSource.match(/scrollIntoView/gi)).toBeNull();
  expect(shellSource.match(/focus/gi)).toBeNull();
  expect(shellSource.match(/scrollTo\b|scrollBy\b/g)).toBeNull();
});

// protects=C1-14 and the look's rule for the row: where the links stand in a row that scrolls, the row opens with the marked link wholly in view and moves to it when the address changes, by its own position alone; where they do not, nothing is set;
// fails_when=the row is left at its start with the marked link out of sight, is not moved when a link or the page leads to another place, is moved when the marked link is in view already, or is moved in a row that does not scroll;
// no_claim=jsdom lays nothing out: the row's and the links' sizes are given here, twelve links of 100 with 4 between them in a row of 366, which are not the style sheet's; the browser test measures the real row.
test("in a row that scrolls the shell brings the marked link into view", async () => {
  stubSessionOnly();
  // A layout for the row and its links: each link 100 wide, 4 apart and 4
  // from the row's start, in a row that shows 366 of them.
  let scrolls = true;
  const isRow = (element: Element) => element.matches('nav[aria-label="Main"]');
  vi.spyOn(Element.prototype, "clientWidth", "get").mockImplementation(
    function (this: Element) {
      return isRow(this) ? 366 : 0;
    },
  );
  vi.spyOn(Element.prototype, "scrollWidth", "get").mockImplementation(
    function (this: Element) {
      return isRow(this) && scrolls ? 1252 : isRow(this) ? 366 : 0;
    },
  );
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      const row = this.parentElement;
      if (row !== null && isRow(row)) {
        const index = Array.from(row.children).indexOf(this);
        return new DOMRect(12 + 4 + index * 104 - row.scrollLeft, 0, 100, 30);
      }
      return new DOMRect(isRow(this) ? 12 : 0, 0, isRow(this) ? 366 : 0, 30);
    },
  );
  const moved: number[] = [];
  const scrollLeft = Object.getOwnPropertyDescriptor(
    Element.prototype,
    "scrollLeft",
  ) as PropertyDescriptor;
  vi.spyOn(Element.prototype, "scrollLeft", "set").mockImplementation(function (
    this: Element,
    value: number,
  ) {
    moved.push(value);
    scrollLeft.set?.call(this, value);
  });

  // First drawn at the audit log, the eleventh of the twelve: its link
  // ends at 1144, so the row stands at 1144 + 4 - 366.
  renderAt("/audit", <App />);
  await screen.findByRole("main");
  const side = screen.getByRole("navigation", { name: "Main" });
  expect(side.scrollLeft).toBe(782);
  expect(moved).toEqual([782]);

  // Agents, the tenth, is wholly in view there: nothing is set.
  await userEvent.click(within(side).getByRole("link", { name: "Agents" }));
  expect(marked(side)).toEqual(["Agents"]);
  expect(moved).toEqual([782]);
  // Today, the first: the row goes back to its start.
  await userEvent.click(within(side).getByRole("link", { name: "Today" }));
  expect(marked(side)).toEqual(["Today"]);
  expect(side.scrollLeft).toBe(0);
  // Lender questionnaires, the sixth, from 524 to 624: 624 + 4 - 366.
  await userEvent.click(
    within(side).getByRole("link", { name: "Lender questionnaires" }),
  );
  expect(side.scrollLeft).toBe(262);
  expect(moved).toEqual([782, 0, 262]);

  // A row a person has moved is left alone until the path changes: the
  // page is drawn again for the same path, and nothing is set.
  side.scrollLeft = 30;
  expect(moved.pop()).toBe(30);
  await userEvent.click(
    within(side).getByRole("link", { name: "Lender questionnaires" }),
  );
  expect(side.scrollLeft).toBe(30);
  expect(moved).toEqual([782, 0, 262]);

  // Where the row does not scroll, as in a wide window, nothing is set.
  scrolls = false;
  await userEvent.click(within(side).getByRole("link", { name: "Audit log" }));
  expect(marked(side)).toEqual(["Audit log"]);
  expect(side.scrollLeft).toBe(30);
  expect(moved).toEqual([782, 0, 262]);
});

// --- The header of an association (docs/specs/u1-the-association-in-view.md) ---

// protects=U1-8 and U1-9: on every page of an association the header stands as the first thing beside the navigation, above the tabs and outside the page, with the way to another association that keeps the tab; where there is no association there is no header, and nothing is asked for one;
// fails_when=at a route that has tabs the header is missing, is drawn twice, stands after the tabs, inside `main` or inside the app's header, or its link does not lead to the associations with the tab the tabs are marked by; or at a route with no tabs a header is drawn or its reading is asked;
// no_claim=every request but the session's is answered 500, so the header shows that it could not load; what it shows of an association is held by the header's own tests.
test.each(ROUTES)(
  "at %s the header of an association stands above the tabs, or there is none",
  async (path, _place, tab) => {
    const seen = stubSessionOnly();
    const { container } = renderAt(path, <App />);
    const main = await screen.findByRole("main");
    const found = container.querySelectorAll("section.association-header");
    const asked = () =>
      seen.filter((request) =>
        request.startsWith("GET /api/work/associations/"),
      );

    if (tab === null) {
      expect(found).toHaveLength(0);
      expect(container.querySelector(".association-header")).toBeNull();
      expect(
        screen.queryByRole("region", { name: "Association in view" }),
      ).toBeNull();
      expect(
        screen.queryByRole("link", { name: "Change association" }),
      ).toBeNull();
      // Long enough for a request that was going to be made to have been
      // made.
      await new Promise((resolve) => setTimeout(resolve, 25));
      expect(asked()).toEqual([]);
      return;
    }

    expect(found).toHaveLength(1);
    expect(found[0]).toBe(header());
    // The first thing in `div.shell-content`: then the tabs, then `main`.
    const content = container.querySelector("div.shell-content");
    const tabs = screen.getByRole("navigation", { name: "Association" });
    expect(Array.from(content?.children ?? [])).toEqual([header(), tabs, main]);
    expect(main.contains(header())).toBe(false);
    expect(
      container.querySelector("header.app-header")?.contains(header()),
    ).toBe(false);

    // Change association leads to the associations with the tab the tabs
    // are marked by: the tab of its list for a packet, the drafted reports
    // and a document.
    const marks = marked(tabs);
    expect(marks).toEqual([tab]);
    const segment = TABS.find((entry) => entry.label === tab)?.segment;
    expect(segment).toBeTruthy();
    expect(
      within(header())
        .getByRole("link", { name: "Change association" })
        .getAttribute("href"),
    ).toBe(`/associations?tab=${segment}`);
    // The header asked its one reading, for this association.
    await vi.waitFor(() =>
      expect(asked()).toEqual([`GET /api/work/associations/${ASSOCIATION_ID}`]),
    );
  },
);

// protects=U1-9: the way to another association carries the tab and nothing else, so that the list opens the same tab of another association and no month, account, packet, document or search of this one;
// fails_when=the link's address holds anything of the page's own address but the tab: a month, a bank account, a packet's or a document's id, or a search;
// no_claim=four addresses; every request but the session's is answered 500.
test.each([
  [`${UNDER}/trial-balance?period=2025-01`, "trial-balance"],
  [`${UNDER}/bank?account=${VENDOR_ID}&period=2025-01`, "bank"],
  [`${UNDER}/board-packets/${PACKET_ID}`, "board-packets"],
  [`${UNDER}/board-packets/reports`, "board-packets"],
  [`${UNDER}/documents/${DOCUMENT_ID}?q=pets#s-2`, "documents"],
])(
  "at %s Change association leads to the associations with the tab %s alone",
  async (path, segment) => {
    stubSessionOnly();
    renderAt(path, <App />);
    await screen.findByRole("main");
    expect(
      within(header())
        .getByRole("link", { name: "Change association" })
        .getAttribute("href"),
    ).toBe(`/associations?tab=${segment}`);
  },
);

// Leads the app to an address as a link would, from outside the pages.
let lead: (to: string) => void = () => {};
function Lead() {
  const navigate = useNavigate();
  useEffect(() => {
    lead = navigate;
  }, [navigate]);
  return null;
}

// protects=U1-8: the header asks its reading when an association is entered and not while a person moves between its tabs; it asks for another association when the address names another, and shows no other association's name meanwhile; and it keeps no answer as fresh, so that entering an association again asks again;
// fails_when=moving through three tabs of one association asks more than once, another association in the address is not asked for or the first one's name stays while its answer is on its way, or going to the list and back into the same association asks nothing;
// no_claim=requests are stubbed, and every page's own request is answered 500; the browser test counts the requests against the real server.
test("the header asks once for an association, for another one when the address names it, and again when one is entered again", async () => {
  const asked: string[] = [];
  let answerOther: ((response: Response) => void) | undefined;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const key = `${request.method} ${new URL(request.url).pathname}`;
      if (key === "GET /api/auth/csrf") {
        return noContent();
      }
      if (key === "GET /api/me") {
        return json(200, ADMIN);
      }
      if (key === HEADER_ROUTE) {
        asked.push("Abbott");
        return json(200, ABBOTT);
      }
      if (key === `GET /api/work/associations/${OTHER_ID}`) {
        asked.push("Baker");
        return new Promise<Response>((resolve) => {
          answerOther = resolve;
        });
      }
      if (key === "GET /api/work/associations") {
        return json(200, {
          items: [
            associationRow({ id: ASSOCIATION_ID, name: "Abbott Townhomes" }),
          ],
        });
      }
      return json(500, { detail: "Server error" });
    }),
  );
  renderAt(
    `${UNDER}/bills`,
    <>
      <App />
      <Lead />
    </>,
  );
  const name = (text: string) =>
    within(header()).findByRole("heading", { level: 2, name: text });
  const heading = () =>
    within(screen.getByRole("main")).getByRole("heading", { level: 1 })
      .textContent;
  await screen.findByRole("main");
  expect(await name("Abbott Townhomes")).toBeTruthy();

  // Through three tabs of the one association: asked once.
  const tabs = () => screen.getByRole("navigation", { name: "Association" });
  await userEvent.click(within(tabs()).getByRole("link", { name: "Owners" }));
  expect(heading()).toBe("Owners");
  await userEvent.click(
    within(tabs()).getByRole("link", { name: "Board packets" }),
  );
  expect(heading()).toBe("Board packets");
  expect(await name("Abbott Townhomes")).toBeTruthy();
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(asked).toEqual(["Abbott"]);

  // Another association in the address: asked for that one, and the
  // first one's name is not shown while the answer is on its way.
  act(() => lead(`/associations/${OTHER_ID}/bank`));
  await vi.waitFor(() => expect(answerOther).toBeDefined());
  expect(heading()).toBe("Bank reconciliation");
  expect(asked).toEqual(["Abbott", "Baker"]);
  expect(header().textContent).toBe(
    "Loading the association…Change association",
  );
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  answerOther?.(json(200, BAKER));
  expect(await name("Baker Condominiums")).toBeTruthy();
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();

  // To the list by the side navigation, where there is no header, and
  // back into the first association by its name: asked again.
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", {
      name: "Associations",
    }),
  );
  expect(heading()).toBe("Associations");
  expect(
    screen.queryByRole("region", { name: "Association in view" }),
  ).toBeNull();
  await userEvent.click(
    await within(screen.getByRole("main")).findByRole("link", {
      name: "Abbott Townhomes",
    }),
  );
  expect(heading()).toBe("Trial balance");
  expect(await name("Abbott Townhomes")).toBeTruthy();
  await vi.waitFor(() => expect(asked).toEqual(["Abbott", "Baker", "Abbott"]));
});

// protects=U1-13: a tab that was pressed with a pointer gives the keyboard's place up, so that no outline stays on it once a key is pressed, and a tab pressed with Enter keeps the keyboard's place; both lead to the tab's page;
// fails_when=a tab clicked with a count of presses above zero still holds the keyboard's place, a tab clicked with a count of zero, as Enter clicks it, loses it, either click does not lead to the tab's page, or the source of the shell names scrollIntoView or the word the repairs' test forbids;
// no_claim=jsdom draws no outline: the browser test reads the outline itself after a click and a key; a click is made here with the count a pointer and Enter give it.
test("a tab pressed with a pointer gives the keyboard's place up, and one pressed with Enter keeps it", async () => {
  stubSessionOnly();
  renderAt(`${UNDER}/bills`, <App />);
  await screen.findByRole("main");
  const tabs = screen.getByRole("navigation", { name: "Association" });
  const heading = () =>
    within(screen.getByRole("main")).getByRole("heading", { level: 1 })
      .textContent;

  // A click made with a pointer counts its presses: one.
  const statements = within(tabs).getByRole("link", { name: "Statements" });
  act(() => statements.focus());
  expect(document.activeElement).toBe(statements);
  fireEvent.click(statements, { detail: 1 });
  expect(document.activeElement).not.toBe(statements);
  expect(heading()).toBe("Statements");
  expect(marked(tabs)).toEqual(["Statements"]);

  // A click made with Enter counts none.
  const bank = within(tabs).getByRole("link", { name: "Bank" });
  act(() => bank.focus());
  expect(document.activeElement).toBe(bank);
  fireEvent.click(bank, { detail: 0 });
  expect(document.activeElement).toBe(bank);
  expect(heading()).toBe("Bank reconciliation");
  expect(marked(tabs)).toEqual(["Bank"]);

  // A second press of a pointer on a tab, the second of two: given up too.
  act(() => bank.focus());
  fireEvent.click(bank, { detail: 2 });
  expect(document.activeElement).not.toBe(bank);

  // The shell's source still names neither, in its code or in a comment.
  expect(shellSource).toContain(".blur()");
  expect(shellSource.match(/scrollIntoView/gi)).toBeNull();
  expect(shellSource.match(/focus/gi)).toBeNull();
});

// --- The counts beside three links (docs/specs/u5-rows-that-name-the-thing.md) ---

// The shell's own reading, as a request is written.
const WAITING = "GET /api/work/waiting";

/**
 * A fetch that answers the two requests of the session, answers the
 * shell's reading as `waiting` says, and fails every other request with a
 * 500, so that a page can be drawn at any route without its data. Returns
 * the requests made, as "METHOD /path".
 */
function stubWithCounts(waiting: () => Response | Promise<Response>): string[] {
  const seen: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const key = `${request.method} ${new URL(request.url).pathname}`;
      seen.push(key);
      if (key === "GET /api/auth/csrf") {
        return noContent();
      }
      if (key === "GET /api/me") {
        return json(200, ADMIN);
      }
      if (key === WAITING) {
        return waiting();
      }
      return json(500, { detail: "Server error" });
    }),
  );
  return seen;
}

/** The side navigation. */
function side(): HTMLElement {
  return screen.getByRole("navigation", { name: "Main" });
}

/**
 * What a link is described by: the text of the element its
 * `aria-describedby` names, or null where it names none. A browser reads
 * the description of a link from that element, also where the element is
 * hidden from the link's name.
 */
function describedBy(link: HTMLElement): string | null {
  const id = link.getAttribute("aria-describedby");
  if (id === null) {
    return null;
  }
  return document.getElementById(id)?.textContent ?? null;
}

/** What the side navigation shows beside each of its links: the link's
 * label and its count's own number, or null where it has no count. */
function counts(): [string | null, string | null][] {
  return within(side())
    .getAllByRole("link")
    .map((link) => {
      const count = link.querySelector("span.place-count");
      return [
        link.querySelector("span.place-label")?.textContent ?? null,
        // The number is the count's own text; the words after it stand in
        // an element of their own.
        count === null ? null : (count.firstChild?.textContent ?? null),
      ];
    });
}

// protects=U5-20: beside Work, Invoice inbox and Lender questionnaires stands how many things wait there, and a place keeps its name: the count is the link's description and no part of its name, a zero is not drawn, and the other links hold none;
// fails_when=a link is no longer found by its name alone, as when the count is written into it, a count is missing or stands beside another link, a count is not hidden from the name or is not what the link's `aria-describedby` names, Work is not described as "27 items waiting" or one item as "1 item waiting", a list is not described by its number and "Not finished", a count of zero is drawn, a label stands outside `span.place-label`, or two counts share an id;
// no_claim=the reading is stubbed with two answers; every other request but the session's is answered 500. How a count looks is the style sheet's and the photographs'; what a screen reader says aloud was not heard, only the name and the description a browser would work out.
test("three links hold a count that is their description, and a place keeps its name", async () => {
  const { queryClient } = await import("../api/client");
  stubWithCounts(() =>
    json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }),
  );
  const first = renderAt("/audit", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("27");

  // The twelve links are found by their twelve names, each exact, and each
  // label stands in an element of its own after the icon.
  for (const [name, address] of MAIN_LINKS) {
    const link = within(side()).getByRole("link", { name });
    expect(link.getAttribute("href"), name).toBe(address);
    const [icon, label] = Array.from(link.children);
    expect(icon?.tagName.toLowerCase(), name).toBe("svg");
    expect([label?.tagName, label?.className, label?.textContent]).toEqual([
      "SPAN",
      "place-label",
      name,
    ]);
    expect(link.querySelectorAll("span.place-label"), name).toHaveLength(1);
  }
  expect(within(side()).getAllByRole("link")).toHaveLength(12);
  expect(counts()).toEqual([
    ["Today", null],
    ["Work", "27"],
    ["Associations", null],
    ["Vendors", null],
    ["Invoice inbox", "2"],
    ["Lender questionnaires", "1"],
    ["Owner emails", null],
    ["Owner questions", null],
    ["Architectural requests", null],
    ["Agents", null],
    ["Audit log", null],
    ["Staff", null],
  ]);

  // Each count: inside its link after the label, hidden from the link's
  // name, and what the link names as its description.
  const described: [string, string, string][] = [
    ["Work", "27", " items waiting"],
    ["Invoice inbox", "2", " Not finished"],
    ["Lender questionnaires", "1", " Not finished"],
  ];
  const ids = new Set<string>();
  for (const [name, number, words] of described) {
    const link = within(side()).getByRole("link", { name });
    const count = link.querySelector("span.place-count") as HTMLElement;
    expect(link.lastElementChild, name).toBe(count);
    expect(count.previousElementSibling?.className, name).toBe("place-label");
    expect(count.getAttribute("aria-hidden"), name).toBe("true");
    expect(count.id, name).not.toBe("");
    expect(link.getAttribute("aria-describedby"), name).toBe(count.id);
    ids.add(count.id);
    // The number, and after it the words of what it counts, which are
    // not drawn.
    expect(count.childNodes, name).toHaveLength(2);
    expect(count.firstChild?.nodeType, name).toBe(Node.TEXT_NODE);
    expect(count.firstChild?.textContent, name).toBe(number);
    const hidden = count.lastElementChild;
    expect([hidden?.tagName, hidden?.className, hidden?.textContent]).toEqual([
      "SPAN",
      "visually-hidden",
      words,
    ]);
    // The name is the label alone, and the description the count's words.
    expect(describedBy(link), name).toBe(`${number}${words}`);
    // The test library works a description out as well, through the
    // hidden count, and finds the link by its exact name with it. It
    // drops the space an inline element begins with, which a browser
    // keeps, so the words are held to a pattern here and to the letter
    // above.
    expect(
      within(side()).getByRole("link", {
        name,
        description: new RegExp(`^${number} ?${words.trim()}$`),
      }),
      name,
    ).toBe(link);
  }
  expect(ids.size).toBe(3);
  expect(describedBy(within(side()).getByRole("link", { name: "Work" }))).toBe(
    "27 items waiting",
  );
  expect(
    describedBy(within(side()).getByRole("link", { name: "Invoice inbox" })),
  ).toBe("2 Not finished");
  expect(
    describedBy(
      within(side()).getByRole("link", { name: "Lender questionnaires" }),
    ),
  ).toBe("1 Not finished");
  // The other six links are described by nothing.
  for (const name of [
    "Today",
    "Associations",
    "Vendors",
    "Agents",
    "Audit log",
    "Staff",
  ]) {
    const link = within(side()).getByRole("link", { name });
    expect(link.hasAttribute("aria-describedby"), name).toBe(false);
    expect(link.querySelector("span.place-count"), name).toBeNull();
  }
  expect(document.querySelectorAll("span.place-count")).toHaveLength(3);
  first.unmount();
  queryClient.clear();

  // One item reads "1 item waiting", and a zero is not drawn: the link is
  // described by nothing.
  stubWithCounts(() =>
    json(200, { work: 1, invoice_emails: 12, questionnaires: 0 }),
  );
  renderAt("/audit", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("12");
  expect(counts()).toEqual([
    ["Today", null],
    ["Work", "1"],
    ["Associations", null],
    ["Vendors", null],
    ["Invoice inbox", "12"],
    ["Lender questionnaires", null],
    ["Owner emails", null],
    ["Owner questions", null],
    ["Architectural requests", null],
    ["Agents", null],
    ["Audit log", null],
    ["Staff", null],
  ]);
  expect(describedBy(within(side()).getByRole("link", { name: "Work" }))).toBe(
    "1 item waiting",
  );
  expect(
    describedBy(within(side()).getByRole("link", { name: "Invoice inbox" })),
  ).toBe("12 Not finished");
  const questionnaires = within(side()).getByRole("link", {
    name: "Lender questionnaires",
  });
  expect(questionnaires.querySelector("span.place-count")).toBeNull();
  expect(questionnaires.hasAttribute("aria-describedby")).toBe(false);
  expect(questionnaires.textContent).toBe("Lender questionnaires");
});

// protects=U5-20: the links work without the counts: while the reading is on its way, and when it fails, no count is drawn, nothing in the shell says so, and every link leads to its page;
// fails_when=a count, a zero or a placeholder is drawn before the answer or after a 500, the shell shows an alert or a word about the reading, a link is described by a count that is not there, a link does not lead to its page meanwhile, or the counts do not come when the answer does;
// no_claim=the reading is held back by the test and then answered, and answered 500 in a second draw, and again 500 after counts were drawn; every other request but the session's is answered 500, so the pages show their own failed states inside `main`.
test("with the count on its way or failed no count is drawn, and the links work", async () => {
  const { queryClient } = await import("../api/client");
  let answer: ((response: Response) => void) | undefined;
  stubWithCounts(
    () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  );
  const first = renderAt("/audit", <App />);
  await screen.findByRole("main");
  await vi.waitFor(() => expect(answer).toBeDefined());
  const shellWords = () =>
    document.querySelector("header.app-header")?.textContent;
  const bare = `homeagent${MAIN_LINKS.map(([name]) => name).join("")}${ADMIN.label}Sign out`;
  const heading = () =>
    within(screen.getByRole("main")).getByRole("heading", { level: 1 })
      .textContent;

  // On its way: the twelve labels and nothing else, and no link described.
  expect(shellWords()).toBe(bare);
  expect(document.querySelector("span.place-count")).toBeNull();
  expect(document.querySelector("header.app-header [role='alert']")).toBeNull();
  expect(linksOf(side())).toEqual(MAIN_LINKS);
  expect(side().querySelector("[aria-describedby]")).toBeNull();
  await userEvent.click(within(side()).getByRole("link", { name: "Work" }));
  expect(heading()).toBe("Work");
  expect(marked(side())).toEqual(["Work"]);
  expect(shellWords()).toBe(bare);

  // The answer comes: the counts are drawn where a person now is.
  answer?.(json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }));
  await within(side()).findByText("27");
  expect(heading()).toBe("Work");
  first.unmount();
  queryClient.clear();

  // Answered 500: no count, no word, and every link leads to its page.
  const seen = stubSessionOnly();
  const second = renderAt("/audit", <App />);
  await screen.findByRole("main");
  await vi.waitFor(() => expect(seen).toContain(WAITING));
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(shellWords()).toBe(bare);
  expect(document.querySelector("span.place-count")).toBeNull();
  expect(document.querySelector("header.app-header [role='alert']")).toBeNull();
  expect(side().querySelector("[aria-describedby]")).toBeNull();
  for (const [name, , , title] of [
    ["Work", "", "", "Work"],
    ["Invoice inbox", "", "", "Invoice inbox"],
    ["Lender questionnaires", "", "", "Lender questionnaires"],
    ["Owner emails", "", "", "Owner emails"],
    ["Owner questions", "", "", "Owner questions"],
    ["Architectural requests", "", "", "Architectural requests"],
    ["Today", "", "", "Today"],
    ["Vendors", "", "", "Vendors"],
    ["Agents", "", "", "Agents"],
    ["Associations", "", "", "Associations"],
    ["Audit log", "", "", "Audit log"],
    ["Staff", "", "", "Staff"],
  ] as const) {
    await userEvent.click(within(side()).getByRole("link", { name }));
    expect(heading(), name).toBe(title);
    expect(marked(side()), name).toEqual([name]);
  }
  expect(shellWords()).toBe(bare);
  // The failed reading was asked once, and not again for a page.
  expect(seen.filter((request) => request === WAITING)).toHaveLength(1);
  second.unmount();
  queryClient.clear();

  // Counts that were drawn, and then a reading that fails after a page
  // said that what waits has changed: no count is drawn, and nothing is
  // said.
  let fails = false;
  stubWithCounts(() =>
    fails
      ? json(500, { detail: "Server error" })
      : json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }),
  );
  renderAt("/audit", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("27");
  fails = true;
  await act(async () => {
    await queryClient.invalidateQueries({ queryKey: WAITING_KEY });
  });
  await vi.waitFor(() =>
    expect(document.querySelector("span.place-count")).toBeNull(),
  );
  expect(shellWords()).toBe(bare);
  expect(side().querySelector("[aria-describedby]")).toBeNull();
  expect(document.querySelector("header.app-header [role='alert']")).toBeNull();
});

// protects=U5-20: the count is asked as seldom as keeps it true: once when the shell is drawn, and once more after a page says that what waits has changed, when the numbers follow; it is not asked when a person moves between pages;
// fails_when=moving through four places asks the reading again, as when it is asked on every change of page, invalidating `WAITING_KEY` asks nothing or asks more than once, or the counts stay as they were after the second answer;
// no_claim=the reading is stubbed, with another answer the second time; the pages that invalidate the key are held by their own tests, and here the test invalidates it as a page does. Every other request but the session's is answered 500.
test("the count is asked once, not for a change of page, and once more when its key is invalidated", async () => {
  const { queryClient } = await import("../api/client");
  let asked = 0;
  const seen = stubWithCounts(() => {
    asked += 1;
    return asked === 1
      ? json(200, { work: 27, invoice_emails: 2, questionnaires: 1 })
      : json(200, { work: 26, invoice_emails: 0, questionnaires: 3 });
  });
  renderAt(
    `${UNDER}/bills`,
    <>
      <App />
      <Lead />
    </>,
  );
  await screen.findByRole("main");
  await within(side()).findByText("27");
  const heading = () =>
    within(screen.getByRole("main")).getByRole("heading", { level: 1 })
      .textContent;
  const waitingAsked = () =>
    seen.filter((request) => request === WAITING).length;
  expect(waitingAsked()).toBe(1);

  // Through four places: a tab of the association, two places of the side
  // navigation and an address a page leads to.
  await userEvent.click(
    within(screen.getByRole("navigation", { name: "Association" })).getByRole(
      "link",
      { name: "Owners" },
    ),
  );
  expect(heading()).toBe("Owners");
  await userEvent.click(within(side()).getByRole("link", { name: "Work" }));
  expect(heading()).toBe("Work");
  await userEvent.click(
    within(side()).getByRole("link", { name: "Invoice inbox" }),
  );
  expect(heading()).toBe("Invoice inbox");
  act(() => lead(`/questionnaires/${QUESTIONNAIRE_ID}`));
  expect(heading()).toBe("Lender questionnaires");
  // Long enough for a request that was going to be made to have been made.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(waitingAsked()).toBe(1);
  expect(counts().filter(([, count]) => count !== null)).toEqual([
    ["Work", "27"],
    ["Invoice inbox", "2"],
    ["Lender questionnaires", "1"],
  ]);

  // A page says that what waits has changed: asked once more, and the
  // numbers follow, a zero among them.
  await act(async () => {
    await queryClient.invalidateQueries({ queryKey: WAITING_KEY });
  });
  await within(side()).findByText("26");
  expect(waitingAsked()).toBe(2);
  expect(counts().filter(([, count]) => count !== null)).toEqual([
    ["Work", "26"],
    ["Lender questionnaires", "3"],
  ]);
  expect(
    describedBy(
      within(side()).getByRole("link", { name: "Lender questionnaires" }),
    ),
  ).toBe("3 Not finished");
  expect(
    describedBy(within(side()).getByRole("link", { name: "Invoice inbox" })),
  ).toBeNull();
  await userEvent.click(within(side()).getByRole("link", { name: "Agents" }));
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(waitingAsked()).toBe(2);
});

// protects=U5-20 and look rule 4: a count makes a link wider, so in a row that scrolls the shell looks at the row once more when the counts first arrive and brings the marked link wholly into view, by the row's own position alone; a row a person has moved since is left where it is, and an answer that comes later moves nothing;
// fails_when=the row is not looked at when the counts first arrive, so that the marked link is cut; the look scrolls anything into view, scrolls the window or moves the keyboard's place; a row a person moved before the counts arrived is moved by them; or a second answer, after the key was invalidated, moves a row nobody touched, though by then the marked link no longer stands wholly in view;
// no_claim=jsdom lays nothing out: the row's and the links' sizes are given here, twelve links of 100 with 4 between them in a row of 366, a link with a count wider by what the test says, which are not the style sheet's; the browser test measures the real row.
test("in a row that scrolls the counts' first arrival brings the marked link into view, once", async () => {
  const { queryClient } = await import("../api/client");
  // How much wider a link with a count is.
  let wider = 30;
  const isRow = (element: Element) => element.matches('nav[aria-label="Main"]');
  const widthOf = (link: Element) =>
    100 + (link.querySelector(".place-count") === null ? 0 : wider);
  // Where a link starts, from the start of what the row scrolls.
  const startOf = (row: Element, link: Element) => {
    let start = 4;
    for (const before of Array.from(row.children)) {
      if (before === link) {
        break;
      }
      start += widthOf(before) + 4;
    }
    return start;
  };
  vi.spyOn(Element.prototype, "clientWidth", "get").mockImplementation(
    function (this: Element) {
      return isRow(this) ? 366 : 0;
    },
  );
  vi.spyOn(Element.prototype, "scrollWidth", "get").mockImplementation(
    function (this: Element) {
      if (!isRow(this)) {
        return 0;
      }
      return Array.from(this.children).reduce(
        (sum, link) => sum + widthOf(link) + 4,
        4,
      );
    },
  );
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      const row = this.parentElement;
      if (row !== null && isRow(row)) {
        return new DOMRect(
          12 + startOf(row, this) - row.scrollLeft,
          0,
          widthOf(this),
          30,
        );
      }
      return new DOMRect(isRow(this) ? 12 : 0, 0, isRow(this) ? 366 : 0, 30);
    },
  );
  let moved: number[] = [];
  const scrollLeft = Object.getOwnPropertyDescriptor(
    Element.prototype,
    "scrollLeft",
  ) as PropertyDescriptor;
  vi.spyOn(Element.prototype, "scrollLeft", "set").mockImplementation(function (
    this: Element,
    value: number,
  ) {
    moved.push(value);
    scrollLeft.set?.call(this, value);
  });
  // Nothing else may be moved.
  const intoView = vi.fn();
  const scrollTo = vi.spyOn(window, "scrollTo").mockImplementation(() => {});
  const element = Element.prototype as unknown as {
    scrollIntoView?: () => void;
  };
  const before = element.scrollIntoView;
  element.scrollIntoView = intoView;
  /** Whether the marked link stands wholly in the row, with its room. */
  const markedInView = () => {
    const row = side();
    const link = row.querySelector('a[aria-current="page"]') as Element;
    const start = startOf(row, link);
    return (
      start - 4 >= row.scrollLeft &&
      start + widthOf(link) + 4 <= row.scrollLeft + 366
    );
  };

  try {
    // The counts are held back. Lender questionnaires, the sixth, from 524
    // to 624: the row stands at 624 + 4 - 366.
    const held: { answer?: (response: Response) => void } = {};
    // The answer of the first draw is given; the second draw holds its own.
    const forget = () => {
      held.answer = undefined;
    };
    let again = { work: 28, invoice_emails: 3, questionnaires: 2 };
    let asked = 0;
    stubWithCounts(() => {
      asked += 1;
      if (asked > 1) {
        return json(200, again);
      }
      return new Promise<Response>((resolve) => {
        held.answer = resolve;
      });
    });
    const first = renderAt("/questionnaires", <App />);
    await screen.findByRole("main");
    await vi.waitFor(() => expect(held.answer).toBeDefined());
    expect(side().scrollLeft).toBe(262);
    expect(moved).toEqual([262]);
    expect(markedInView()).toBe(true);
    const placeBefore = document.activeElement;

    // The counts arrive: Work, Invoice inbox and Lender questionnaires are
    // each wider by 30, so the sixth link stands from 584 to 714, cut by
    // the row's end at 628. The row is looked at once more: 714 + 4 - 366.
    held.answer?.(
      json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }),
    );
    await within(side()).findByText("27");
    expect(side().scrollLeft).toBe(352);
    expect(moved).toEqual([262, 352]);
    expect(markedInView()).toBe(true);
    // Nothing but the row's own position was set.
    expect(intoView).not.toHaveBeenCalled();
    expect(scrollTo).not.toHaveBeenCalled();
    expect(document.activeElement).toBe(placeBefore);

    // A second answer, after the key was invalidated, with links that are
    // by now wider still: the sixth stands from 684 to 864 and is cut, so
    // a look would move the row to 502. Nobody touched the row, and it is
    // not looked at: it stays.
    wider = 80;
    expect(markedInView()).toBe(false);
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    });
    await within(side()).findByText("28");
    expect(asked).toBe(2);
    expect(side().scrollLeft).toBe(352);
    expect(moved).toEqual([262, 352]);
    // And a third answer the same.
    again = { work: 29, invoice_emails: 3, questionnaires: 2 };
    await act(async () => {
      await queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    });
    await within(side()).findByText("29");
    expect(moved).toEqual([262, 352]);
    // A change of path still moves the row, as it did: Today, the first.
    await userEvent.click(within(side()).getByRole("link", { name: "Today" }));
    expect(side().scrollLeft).toBe(0);
    expect(moved).toEqual([262, 352, 0]);
    first.unmount();
    queryClient.clear();

    // A row a person moved before the counts arrived is left where it is.
    wider = 30;
    moved = [];
    asked = 0;
    forget();
    renderAt("/questionnaires", <App />);
    await screen.findByRole("main");
    await vi.waitFor(() => expect(held.answer).toBeDefined());
    expect(moved).toEqual([262]);
    side().scrollLeft = 30;
    expect(moved.pop()).toBe(30);
    held.answer?.(
      json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }),
    );
    await within(side()).findByText("27");
    await new Promise((resolve) => setTimeout(resolve, 25));
    expect(side().scrollLeft).toBe(30);
    expect(moved).toEqual([262]);
    expect(intoView).not.toHaveBeenCalled();
    expect(scrollTo).not.toHaveBeenCalled();
  } finally {
    if (before === undefined) {
      delete element.scrollIntoView;
    } else {
      element.scrollIntoView = before;
    }
  }
});

// protects=U5-22: at every route of the staff app the shell asks its one reading of what waits, and asks it once: no page's test has to name it, since `stubFetch` answers it, and this test holds it for every route;
// fails_when=a route is drawn in a shell that does not ask the reading, or one that asks it twice, as when a page asks it for itself or the shell asks it for each of two navigations;
// no_claim=the reading is answered with three counts and every other request but the session's 500; that the counts are right is the server's test, and that they are asked again after a command is held by the pages' own tests.
test.each(ROUTES)(
  "at %s the shell asks the count of what waits exactly once",
  async (path) => {
    const seen = stubWithCounts(() =>
      json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }),
    );
    renderAt(path, <App />);
    await screen.findByRole("main");
    // The counts are drawn: the reading was asked and answered.
    await within(side()).findByText("27");
    // Long enough for a request that was going to be made to have been
    // made.
    await new Promise((resolve) => setTimeout(resolve, 25));
    expect(seen.filter((request) => request === WAITING)).toEqual([WAITING]);
    expect(counts().filter(([, count]) => count !== null)).toEqual([
      ["Work", "27"],
      ["Invoice inbox", "2"],
      ["Lender questionnaires", "1"],
    ]);
  },
);

// --- Names and records (docs/specs/n1-names-and-records.md, N1-41) ---------

// protects=N1-41: the foot of the side navigation shows the signed-in person by the label the server sent: the name of a person who has one, and the email of a person who has none; the shell works no label out;
// fails_when=`span.who` holds the email of a person who has a name, holds the name and the address both, puts a label together from the session's other values, or is empty for a person with no name;
// no_claim=the session is stubbed with two people; every other request is answered 500. That the server labels a person by the one rule is the server's tests'.
test.each([
  // A person with a name, whose label is not the email.
  [{ ...ADMIN, name: "Dana Whitcombe", label: "Dana Whitcombe" }],
  // A person with none: the label is the email, as the rule labels one.
  [{ ...ADMIN, name: null, label: ADMIN.email }],
  // The label is shown as it came, also where it is neither of the two.
  [{ ...ADMIN, name: "Dana Whitcombe", label: "the label the server sent" }],
])("the foot of the side navigation holds the label of %o", async (person) => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (request: Request) => {
      const key = `${request.method} ${new URL(request.url).pathname}`;
      if (key === "GET /api/auth/csrf") {
        return noContent();
      }
      if (key === "GET /api/me") {
        return json(200, person);
      }
      return json(500, { detail: "Server error" });
    }),
  );
  const { container } = renderAt("/audit", <App />);
  await screen.findByRole("main");
  const who = container.querySelectorAll("header.app-header span.who");
  expect(who).toHaveLength(1);
  expect(who[0]?.textContent).toBe(person.label);
  // Nothing of the header but that element says who is signed in.
  expect(document.querySelector("header.app-header")?.textContent).toBe(
    `homeagent${MAIN_LINKS.map(([name]) => name).join("")}${person.label}Sign out`,
  );
});

// protects=N1-41: the twelfth place of the side navigation is the staff: a link found by its exact name, to `/staff`, with its words in an element of its own after an icon that is drawn in SVG, hidden and without text; it is marked on `/staff` and nowhere else, and it has no count and no description whatever the three counts are;
// fails_when=the link is missing, is not the last, leads elsewhere or is named with more than its label, its icon holds text or is not hidden, it is marked at another place or not marked at its own, or a count or a description is drawn on it when the other three have theirs;
// no_claim=the count's reading is stubbed with three numbers and every other request but the session's is answered 500, so each page shows its failed state. How the link looks is the style sheet's and the photographs'.
test("the twelfth link is Staff, marked on /staff alone, with no count whatever the counts are", async () => {
  stubWithCounts(() =>
    json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }),
  );
  renderAt("/staff", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("27");

  const links = within(side()).getAllByRole("link");
  expect(links).toHaveLength(12);
  const staff = within(side()).getByRole("link", { name: "Staff" });
  expect(links[11]).toBe(staff);
  expect(staff.getAttribute("href")).toBe("/staff");
  // An icon and the label, and nothing else: no count stands in it.
  const [icon, label, ...more] = Array.from(staff.children);
  expect(more).toEqual([]);
  expect(icon?.tagName.toLowerCase()).toBe("svg");
  expect(icon?.getAttribute("class")).toBe("icon");
  expect(icon?.getAttribute("aria-hidden")).toBe("true");
  expect(icon?.textContent).toBe("");
  expect(icon?.querySelector("title, desc, text")).toBeNull();
  // The icon is drawn: it holds shapes.
  expect(icon?.querySelectorAll("path, circle, rect").length).toBeGreaterThan(
    0,
  );
  expect([label?.tagName, label?.className, label?.textContent]).toEqual([
    "SPAN",
    "place-label",
    "Staff",
  ]);
  expect(staff.textContent).toBe("Staff");
  expect(staff.querySelector("span.place-count")).toBeNull();
  expect(staff.hasAttribute("aria-describedby")).toBe(false);
  expect(describedBy(staff)).toBeNull();
  // The other three have their counts, so the reading was answered.
  expect(counts().filter(([, count]) => count !== null)).toEqual([
    ["Work", "27"],
    ["Invoice inbox", "2"],
    ["Lender questionnaires", "1"],
  ]);

  // Marked here, and at none of the other ten places. A marked link is
  // read by its label, since three of the links hold a count as well.
  const markedLabels = () =>
    within(side())
      .getAllByRole("link")
      .filter((link) => link.getAttribute("aria-current") === "page")
      .map((link) => link.querySelector("span.place-label")?.textContent);
  expect(marked(side())).toEqual(["Staff"]);
  expect(staff.getAttribute("aria-current")).toBe("page");
  for (const [name] of MAIN_LINKS.slice(0, 10)) {
    await userEvent.click(
      within(side()).getByRole("link", { name: name as string }),
    );
    expect(markedLabels(), name as string).toEqual([name]);
    const there = within(side()).getByRole("link", { name: "Staff" });
    expect(there.hasAttribute("aria-current"), name as string).toBe(false);
    expect(there.querySelector("span.place-count"), name as string).toBeNull();
  }
  // And back by the link itself.
  await userEvent.click(within(side()).getByRole("link", { name: "Staff" }));
  expect(marked(side())).toEqual(["Staff"]);
  expect(
    within(screen.getByRole("main")).getByRole("heading", { level: 1 })
      .textContent,
  ).toBe("Staff");
});

// protects=N1-41 and look rule 4: on the Staff page the shell still asks its two things and no other: no header of an association, and the count of what waits once; the twelfth link has no reading of its own, and the page asks its one;
// fails_when=the shell asks a third thing for the twelfth link, as a count of the staff would, the count of what waits is asked twice or not at all on `/staff`, the header's reading is asked where there is no association, or the page asks more than its list;
// no_claim=the answers are stubbed, with no staff member in the list; a request the test does not list fails the test by itself, through stubFetch, but for the count, which stubFetch answers with five zeros.
test("on the Staff page the shell asks the count of what waits and nothing else", async () => {
  const { seenAll } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/staff": () => json(200, { items: [] }),
  });
  renderAt("/staff", <App />);
  const main = await screen.findByRole("main");
  expect(
    await within(main).findByRole("heading", { level: 1, name: "Staff" }),
  ).toBeTruthy();
  await vi.waitFor(() =>
    expect(within(main).queryByText("Loading the staff…")).toBeNull(),
  );
  // Long enough for a request that was going to be made to have been made.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(seenAll()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/staff",
    "GET /api/work/waiting",
  ]);
  expect(
    screen.queryByRole("region", { name: "Association in view" }),
  ).toBeNull();
});

// protects=N1-41 and the look's rule for the row: in a row that scrolls, laid out for twelve links, the row opens at `/staff` with that link, the last, wholly in view, at the row's very end; from there the Audit log's link is wholly in view already and the row is not moved for it;
// fails_when=the row is left at its start on `/staff` with the marked link out of sight, stands short of the place that shows the twelfth link whole with its room, or is moved when the Audit log's link, which stands wholly in view there, is followed;
// no_claim=jsdom lays nothing out: the row's and the links' sizes are given here, twelve links of 100 with 4 between them in a row of 366, which are not the style sheet's; the browser test measures the real row.
test("in a row laid out for twelve links the row opens at /staff with that link wholly in view", async () => {
  stubSessionOnly();
  // Each link 100 wide, 4 apart and 4 from the row's start, in a row that
  // shows 366 of them: twelve links end at 4 + 12 * 104.
  const isRow = (element: Element) => element.matches('nav[aria-label="Main"]');
  vi.spyOn(Element.prototype, "clientWidth", "get").mockImplementation(
    function (this: Element) {
      return isRow(this) ? 366 : 0;
    },
  );
  vi.spyOn(Element.prototype, "scrollWidth", "get").mockImplementation(
    function (this: Element) {
      return isRow(this) ? 4 + this.children.length * 104 : 0;
    },
  );
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(
    function (this: Element) {
      const row = this.parentElement;
      if (row !== null && isRow(row)) {
        const index = Array.from(row.children).indexOf(this);
        return new DOMRect(12 + 4 + index * 104 - row.scrollLeft, 0, 100, 30);
      }
      return new DOMRect(isRow(this) ? 12 : 0, 0, isRow(this) ? 366 : 0, 30);
    },
  );
  const moved: number[] = [];
  const scrollLeft = Object.getOwnPropertyDescriptor(
    Element.prototype,
    "scrollLeft",
  ) as PropertyDescriptor;
  vi.spyOn(Element.prototype, "scrollLeft", "set").mockImplementation(function (
    this: Element,
    value: number,
  ) {
    moved.push(value);
    scrollLeft.set?.call(this, value);
  });

  // First drawn at the staff, the twelfth of the twelve: its link stands
  // from 1148 to 1248, so the row stands at 1248 + 4 - 366, which is its very
  // end.
  renderAt("/staff", <App />);
  await screen.findByRole("main");
  const row = side();
  expect(row.children).toHaveLength(12);
  expect(row.scrollWidth).toBe(1252);
  expect(marked(row)).toEqual(["Staff"]);
  expect(row.scrollLeft).toBe(886);
  expect(moved).toEqual([886]);
  expect(row.scrollLeft).toBe(row.scrollWidth - row.clientWidth);
  // The link is wholly in the row there, with its room on both sides.
  expect(1148 - 4).toBeGreaterThanOrEqual(row.scrollLeft);
  expect(1248 + 4).toBeLessThanOrEqual(row.scrollLeft + 366);

  // The audit log, the eleventh, from 1044 to 1144, is wholly in view there:
  // nothing is set.
  await userEvent.click(within(row).getByRole("link", { name: "Audit log" }));
  expect(marked(row)).toEqual(["Audit log"]);
  expect(row.scrollLeft).toBe(886);
  expect(moved).toEqual([886]);
  // Today, the first: the row goes back to its start, and from there the
  // staff's link brings it to its end again.
  await userEvent.click(within(row).getByRole("link", { name: "Today" }));
  expect(row.scrollLeft).toBe(0);
  await userEvent.click(within(row).getByRole("link", { name: "Staff" }));
  expect(marked(row)).toEqual(["Staff"]);
  expect(row.scrollLeft).toBe(886);
  expect(moved).toEqual([886, 0, 886]);
});

// --- Owner emails (docs/specs/m4-2-1-owner-emails.md, "The page") ----------

// protects=M4-2-1, "The page", and look rules 3 and 4: the seventh place of the side navigation is Owner emails, after Lender questionnaires and before Agents: a link found by its exact name, to `/owner-emails`, with its words in an element of its own after an icon that is drawn in SVG, hidden and without text; beside it stands how many owners' emails are not finished, the fourth number of the shell's one reading, as the link's description and no part of its name, in the word the lists open on; a zero is not drawn, and a reading that holds no fourth number draws none; the link is marked on its list;
// fails_when=the link is missing, stands at another place, leads elsewhere or is named with more than its label, its icon holds text or is not hidden, its count is missing, is another of the reading's numbers, is written into the link's name or is not what the link's `aria-describedby` names, the count is not described as "12 Not finished", a zero is drawn, the link is not marked on `/owner-emails`, or the shell asks more than its one reading for the fourth count;
// no_claim=the count's reading is stubbed with four numbers and every other request but the session's is answered 500, so the page shows its failed state. That the link is marked on an email under the list is held by the test of every route above; that the number is the one the page shows under "Not finished" is the server's test; how the link looks is the style sheet's and the photographs'.
test("the seventh link is Owner emails, with the count of what is not finished as its description", async () => {
  const { queryClient } = await import("../api/client");
  const seen = stubWithCounts(() =>
    json(200, {
      work: 27,
      invoice_emails: 2,
      questionnaires: 1,
      owner_emails: 12,
    }),
  );
  const first = renderAt("/owner-emails", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("12");

  const links = within(side()).getAllByRole("link");
  expect(links).toHaveLength(12);
  const link = within(side()).getByRole("link", { name: "Owner emails" });
  expect(links[6]).toBe(link);
  expect(
    links.map((one) => one.querySelector("span.place-label")?.textContent),
  ).toEqual(MAIN_LINKS.map(([name]) => name));
  expect(link.getAttribute("href")).toBe("/owner-emails");
  // An icon, the label and the count, in that order, and nothing else.
  const [icon, label, count, ...more] = Array.from(link.children);
  expect(more).toEqual([]);
  expect(icon?.tagName.toLowerCase()).toBe("svg");
  expect(icon?.getAttribute("class")).toBe("icon");
  expect(icon?.getAttribute("aria-hidden")).toBe("true");
  expect(icon?.textContent).toBe("");
  expect(icon?.querySelector("title, desc, text")).toBeNull();
  // The icon is drawn: it holds shapes.
  expect(icon?.querySelectorAll("path, circle, rect").length).toBeGreaterThan(
    0,
  );
  expect([label?.tagName, label?.className, label?.textContent]).toEqual([
    "SPAN",
    "place-label",
    "Owner emails",
  ]);
  // The count: hidden from the link's name, and what the link names as
  // its description, in the word the lists open on.
  expect([count?.tagName, count?.className]).toEqual(["SPAN", "place-count"]);
  expect(count?.getAttribute("aria-hidden")).toBe("true");
  expect(count?.firstChild?.textContent).toBe("12");
  expect(link.getAttribute("aria-describedby")).toBe(count?.id);
  expect(count?.id).toBe("place-count-owner-emails");
  expect(describedBy(link)).toBe("12 Not finished");
  // The four counts, each beside its own link.
  expect(counts().filter(([, number]) => number !== null)).toEqual([
    ["Work", "27"],
    ["Invoice inbox", "2"],
    ["Lender questionnaires", "1"],
    ["Owner emails", "12"],
  ]);
  expect(document.querySelectorAll("span.place-count")).toHaveLength(4);
  // Marked on its list, and the page is in `main`. A marked link is read
  // by its label, since the link holds its count as well.
  expect(
    links
      .filter((one) => one.getAttribute("aria-current") === "page")
      .map((one) => one.querySelector("span.place-label")?.textContent),
  ).toEqual(["Owner emails"]);
  expect(
    within(screen.getByRole("main")).getByRole("heading", { level: 1 })
      .textContent,
  ).toBe("Owner emails");
  // The fourth count came with the shell's one reading, asked once.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(seen.filter((request) => request === WAITING)).toEqual([WAITING]);
  first.unmount();
  queryClient.clear();

  // A zero is not drawn, and the link is described by nothing.
  stubWithCounts(() =>
    json(200, {
      work: 27,
      invoice_emails: 2,
      questionnaires: 1,
      owner_emails: 0,
    }),
  );
  const second = renderAt("/owner-emails", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("27");
  const bare = within(side()).getByRole("link", { name: "Owner emails" });
  expect(bare.querySelector("span.place-count")).toBeNull();
  expect(bare.hasAttribute("aria-describedby")).toBe(false);
  expect(bare.textContent).toBe("Owner emails");
  second.unmount();
  queryClient.clear();

  // Nor is one drawn for a reading that holds no fourth number.
  stubWithCounts(() =>
    json(200, { work: 27, invoice_emails: 2, questionnaires: 1 }),
  );
  renderAt("/owner-emails", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("27");
  const without = within(side()).getByRole("link", { name: "Owner emails" });
  expect(without.querySelector("span.place-count")).toBeNull();
  expect(without.hasAttribute("aria-describedby")).toBe(false);
});

// --- Owner questions (docs/specs/m4-3-homeowner-assistant.md) --------------

// protects=M4-3, "The staff's page", and look rules 3 and 4: the eighth place of the side navigation is Owner questions, after Owner emails and before Agents: a link found by its exact name, to `/owner-questions`; beside it stands how many questions are not finished, the fifth number of the shell's one reading, as the link's description and no part of its name; a zero is not drawn; the link is marked on its list;
// fails_when=the link is missing, stands at another place, leads elsewhere or is named with more than its label, its icon holds text or is not hidden, its count is missing, is another of the reading's numbers or is written into the link's name, the count is not described as "7 Not finished", a zero is drawn, the link is not marked on `/owner-questions`, or the shell asks more than its one reading for the fifth count;
// no_claim=the count's reading is stubbed with five numbers and every other request but the session's is answered 500, so the page shows its failed state. That the number is the one the page shows under "Not finished" is the server's test; how the link looks is the photographs'.
test("the eighth link is Owner questions, with the count of what is not finished as its description", async () => {
  const { queryClient } = await import("../api/client");
  const numbers = {
    work: 27,
    invoice_emails: 2,
    questionnaires: 1,
    owner_emails: 12,
  };
  const seen = stubWithCounts(() =>
    json(200, { ...numbers, owner_questions: 7 }),
  );
  const first = renderAt("/owner-questions", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("7");

  const links = within(side()).getAllByRole("link");
  const link = within(side()).getByRole("link", { name: "Owner questions" });
  expect(links[7]).toBe(link);
  expect(link.getAttribute("href")).toBe("/owner-questions");
  const [icon, label, count, ...more] = Array.from(link.children);
  expect(more).toEqual([]);
  expect(icon?.tagName.toLowerCase()).toBe("svg");
  expect(icon?.getAttribute("aria-hidden")).toBe("true");
  expect(icon?.textContent).toBe("");
  expect(icon?.querySelectorAll("path, circle, rect").length).toBeGreaterThan(
    0,
  );
  expect([label?.className, label?.textContent]).toEqual([
    "place-label",
    "Owner questions",
  ]);
  expect(count?.getAttribute("aria-hidden")).toBe("true");
  expect(count?.id).toBe("place-count-owner-questions");
  expect(describedBy(link)).toBe("7 Not finished");
  // The five counts, each beside its own link.
  expect(counts().filter(([, number]) => number !== null)).toEqual([
    ["Work", "27"],
    ["Invoice inbox", "2"],
    ["Lender questionnaires", "1"],
    ["Owner emails", "12"],
    ["Owner questions", "7"],
  ]);
  expect(
    links
      .filter((one) => one.getAttribute("aria-current") === "page")
      .map((one) => one.querySelector("span.place-label")?.textContent),
  ).toEqual(["Owner questions"]);
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(seen.filter((request) => request === WAITING)).toEqual([WAITING]);
  first.unmount();
  queryClient.clear();

  // A zero is not drawn, and the link is described by nothing.
  stubWithCounts(() => json(200, { ...numbers, owner_questions: 0 }));
  renderAt("/owner-questions", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("27");
  const bare = within(side()).getByRole("link", { name: "Owner questions" });
  expect(bare.querySelector("span.place-count")).toBeNull();
  expect(bare.hasAttribute("aria-describedby")).toBe(false);
});

// --- Architectural requests (docs/specs/m2-3-architectural-requests.md) ----

// protects=M2-3, "What the staff see", and look rules 3 and 4: the ninth place of the side navigation is Architectural requests, after Owner questions and before Agents: a link found by its exact name, to `/architectural-requests`; beside it stands how many requests wait for a decision, a number of the shell's one reading, as the link's description and no part of its name; a zero is not drawn; the link is marked on its list;
// fails_when=the link is missing, stands at another place, leads elsewhere or is named with more than its label, its icon holds text or is not hidden, its count is missing, is another of the reading's numbers or is written into the link's name, a zero is drawn, the link is not marked on its own address, or the shell asks more than its one reading for the sixth count;
// no_claim=the count's reading is stubbed and every other request but the session's is answered 500, so the page shows its failed state. That the number is the one the page shows under "Not finished" is the server's test; how the link looks is the photographs'.
test("the ninth link is Architectural requests, with the count of what waits as its description", async () => {
  const { queryClient } = await import("../api/client");
  const numbers = {
    work: 27,
    invoice_emails: 2,
    questionnaires: 1,
    owner_emails: 12,
    owner_questions: 7,
  };
  const seen = stubWithCounts(() =>
    json(200, { ...numbers, architectural_requests: 5 }),
  );
  const first = renderAt("/architectural-requests", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("5");

  const name = "Architectural requests";
  const links = within(side()).getAllByRole("link");
  const link = within(side()).getByRole("link", { name });
  expect(links[8]).toBe(link);
  expect(link.getAttribute("href")).toBe("/architectural-requests");
  const [icon, label, count, ...more] = Array.from(link.children);
  expect(more).toEqual([]);
  expect(icon?.tagName.toLowerCase()).toBe("svg");
  expect(icon?.getAttribute("aria-hidden")).toBe("true");
  expect(icon?.textContent).toBe("");
  expect(icon?.querySelectorAll("path, circle, rect").length).toBeGreaterThan(
    0,
  );
  expect([label?.className, label?.textContent]).toEqual(["place-label", name]);
  expect(count?.getAttribute("aria-hidden")).toBe("true");
  expect(count?.id).toBe("place-count-architectural-requests");
  expect(describedBy(link)).toBe("5 Not finished");
  // The six counts, each beside its own link.
  expect(counts().filter(([, number]) => number !== null)).toEqual([
    ["Work", "27"],
    ["Invoice inbox", "2"],
    ["Lender questionnaires", "1"],
    ["Owner emails", "12"],
    ["Owner questions", "7"],
    ["Architectural requests", "5"],
  ]);
  expect(
    links
      .filter((one) => one.getAttribute("aria-current") === "page")
      .map((one) => one.querySelector("span.place-label")?.textContent),
  ).toEqual([name]);
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(seen.filter((request) => request === WAITING)).toEqual([WAITING]);
  first.unmount();
  queryClient.clear();

  // A zero is not drawn, and the link is described by nothing.
  stubWithCounts(() => json(200, { ...numbers, architectural_requests: 0 }));
  renderAt("/architectural-requests", <App />);
  await screen.findByRole("main");
  await within(side()).findByText("27");
  const bare = within(side()).getByRole("link", { name });
  expect(bare.querySelector("span.place-count")).toBeNull();
  expect(bare.hasAttribute("aria-describedby")).toBe(false);
});

// --- What vendors sent (docs/specs/m3-6-a-vendor-sends-an-invoice.md) ------

// protects=M3-6, "What the staff see" and criterion 13: the count beside Invoice inbox is the sum of the two that wait there, the invoice emails and the invoices vendors sent; each of the inbox's two tabs, Email and From vendors, shows its own; a tab keeps its name and its count is its description; a count of zero is drawn on neither; and the tab of the address is marked, on an opened one too;
// fails_when=the side link shows one of the two numbers, both side by side or none where one is zero, a tab shows the sum or the other's number, a count is part of a tab's name, a zero is drawn, no tab or both are marked, or the tabs make the shell's reading asked again;
// no_claim=the reading is stubbed and every other request but the session's is answered 500, so each page shows its failed state. That the numbers are what the two lists show is the server's test.
test("the inbox's link counts its two tabs together, and each tab its own", async () => {
  const { queryClient } = await import("../api/client");
  const numbers = {
    work: 0,
    questionnaires: 0,
    owner_emails: 0,
    owner_questions: 0,
  };
  const tabs = () =>
    within(screen.getByRole("navigation", { name: "Invoices" }));
  const own = (name: string) => {
    const link = tabs().getByRole("link", { name });
    const count = link.querySelector("span.tab-count");
    return [link.getAttribute("href"), count?.firstChild?.textContent ?? null];
  };
  for (const [path, emails, sent, sum, mark] of [
    ["/invoices", 2, 3, "5", "Email"],
    [`/invoices/${EMAIL_ID}`, 2, 0, "2", "Email"],
    ["/invoices/from-vendors", 0, 3, "3", "From vendors"],
    [`/invoices/from-vendors/${SUBMISSION_ID}`, 2, 3, "5", "From vendors"],
    ["/invoices/from-vendors", 0, 0, null, "From vendors"],
  ] as const) {
    const seen = stubWithCounts(() =>
      json(200, {
        ...numbers,
        work: 9,
        invoice_emails: emails,
        vendor_submissions: sent,
      }),
    );
    const view = renderAt(path, <App />);
    await screen.findByRole("main");
    await within(side()).findByText("9");
    expect(counts().filter(([, count]) => count !== null)).toEqual([
      ["Work", "9"],
      ...(sum === null ? [] : [["Invoice inbox", sum]]),
    ]);
    expect(own("Email")).toEqual([
      "/invoices",
      emails === 0 ? null : String(emails),
    ]);
    expect(own("From vendors")).toEqual([
      "/invoices/from-vendors",
      sent === 0 ? null : String(sent),
    ]);
    expect(
      describedBy(tabs().getByRole("link", { name: "From vendors" })),
    ).toBe(sent === 0 ? null : `${sent} Not finished`);
    expect(
      tabs()
        .getAllByRole("link")
        .filter((link) => link.getAttribute("aria-current") === "page")
        .map((link) => link.firstChild?.textContent),
      path,
    ).toEqual([mark]);
    await new Promise((resolve) => setTimeout(resolve, 25));
    expect(seen.filter((request) => request === WAITING)).toEqual([WAITING]);
    view.unmount();
    queryClient.clear();
  }
});

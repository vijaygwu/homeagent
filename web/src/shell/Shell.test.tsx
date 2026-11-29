// The shell of the staff's screens (docs/specs/d1-look-of-the-screens.md,
// D1-1 to D1-4): the side navigation, the tabs of an association and
// `main`, at every route of the staff app that draws a page.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import appSource from "../App.tsx?raw";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { associationPlace, isAtOrUnder, rowPositionFor } from "./Shell";
import shellSource from "./Shell.tsx?raw";

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PACKET_ID = "01960000-0000-7000-8000-0000000000c1";
const DOCUMENT_ID = "01960000-0000-7000-8000-0000000000d1";
const QUESTIONNAIRE_ID = "01960000-0000-7000-8000-0000000000e1";
const VENDOR_ID = "01960000-0000-7000-8000-0000000000e1";
// A made-up run's id: its kind, a colon and the id of the row it is read from.
const RUN_ID = "invoice-coding:01960000-0000-7000-8000-0000000000f1";
const UNDER = `/associations/${ASSOCIATION_ID}`;

// The eight links of the side navigation, in order, with their addresses.
const MAIN_LINKS = [
  ["Today", "/today"],
  ["Work", "/work"],
  ["Associations", "/associations"],
  ["Vendors", "/vendors"],
  ["Invoice inbox", "/invoices"],
  ["Lender questionnaires", "/questionnaires"],
  ["Agents", "/agents"],
  ["Audit log", "/audit"],
];

// The eight tabs of an association, in order, with their addresses.
const TAB_LINKS = [
  ["Trial balance", `${UNDER}/trial-balance`],
  ["Bills", `${UNDER}/bills`],
  ["Bank", `${UNDER}/bank`],
  ["Close", `${UNDER}/close`],
  ["Statements", `${UNDER}/statements`],
  ["Packets", `${UNDER}/board-packets`],
  ["Owners", `${UNDER}/owners`],
  ["Documents", `${UNDER}/documents`],
];

// The twenty-two routes of the staff app that draw a page inside the shell:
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
  [`${UNDER}/board-packets`, "Associations", "Packets", "Board packets"],
  // The drafted reports are under the packets' address, and have their tab.
  [
    `${UNDER}/board-packets/reports`,
    "Associations",
    "Packets",
    "Drafted reports",
  ],
  [
    `${UNDER}/board-packets/${PACKET_ID}`,
    "Associations",
    "Packets",
    "Board packet",
  ],
  [`${UNDER}/documents`, "Associations", "Documents", "Documents"],
  [
    `${UNDER}/documents/${DOCUMENT_ID}`,
    "Associations",
    "Documents",
    "Documents",
  ],
  ["/audit", "Audit log", null, "Audit log"],
  ["/invoices", "Invoice inbox", null, "Invoice inbox"],
  ["/questionnaires", "Lender questionnaires", null, "Lender questionnaires"],
  // A questionnaire is under the list's address, and has its place.
  [
    `/questionnaires/${QUESTIONNAIRE_ID}`,
    "Lender questionnaires",
    null,
    "Lender questionnaires",
  ],
  ["/vendors", "Vendors", null, "Vendors"],
  [`/vendors/${VENDOR_ID}`, "Vendors", null, "Vendor"],
  ["/today", "Today", null, "Today"],
  ["/work", "Work", null, "Work"],
  ["/agents", "Agents", null, "Agents"],
  // A run is under the list's address, and has its place.
  [`/agents/${RUN_ID}`, "Agents", null, "Agents"],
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

// protects=at every route of the staff app a person sees where they are and can go to every other place: the side navigation with its eight links and one of them marked, the eight tabs of the association with the page's own marked, and the page in `main`;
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
    expect(who?.textContent).toBe(ADMIN.email);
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
      expect(screen.getAllByRole("navigation")).toHaveLength(1);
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
    expect(drawings).toHaveLength(9);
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
  await userEvent.click(within(tabs()).getByRole("link", { name: "Packets" }));
  expect(heading()).toBe("Board packets");
  expect(marked(tabs())).toEqual(["Packets"]);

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

// protects=the shell asks the server nothing: a page makes the requests it made before the look and no other;
// fails_when=the shell, its navigation or its tabs make a request, for an association's name or for anything else;
// no_claim=two pages, the associations and a trial balance; a request the test does not list fails the test by itself, through stubFetch.
test("the shell asks the server nothing", async () => {
  // The associations page: the session's two requests, and the list.
  const first = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/associations": () => json(200, { items: [], next_cursor: null }),
  });
  const page = renderAt("/associations", <App />);
  expect(await screen.findByText("No associations yet")).toBeTruthy();
  expect(screen.getByRole("navigation", { name: "Main" })).toBeTruthy();
  // Long enough for a request that was going to be made to have been made.
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(first.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/associations?limit=50",
  ]);
  page.unmount();
  const { queryClient } = await import("../api/client");
  queryClient.clear();

  // A trial balance: the session's two, the periods and the month.
  const second = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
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
  await new Promise((resolve) => setTimeout(resolve, 25));
  expect(second.seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    `GET /api${UNDER}/periods`,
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
  expect(ROUTES).toHaveLength(21);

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
// no_claim=jsdom lays nothing out: the row's and the links' sizes are given here, eight links of 100 with 4 between them in a row of 366, which are not the style sheet's; the browser test measures the real row.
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
      return isRow(this) && scrolls ? 836 : isRow(this) ? 366 : 0;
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

  // First drawn at the audit log, the last of the eight: its link ends at
  // 832, so the row stands at 832 + 4 - 366.
  renderAt("/audit", <App />);
  await screen.findByRole("main");
  const side = screen.getByRole("navigation", { name: "Main" });
  expect(side.scrollLeft).toBe(470);
  expect(moved).toEqual([470]);

  // Agents, the seventh, is wholly in view there: nothing is set.
  await userEvent.click(within(side).getByRole("link", { name: "Agents" }));
  expect(marked(side)).toEqual(["Agents"]);
  expect(moved).toEqual([470]);
  // Today, the first: the row goes back to its start.
  await userEvent.click(within(side).getByRole("link", { name: "Today" }));
  expect(marked(side)).toEqual(["Today"]);
  expect(side.scrollLeft).toBe(0);
  // Lender questionnaires, the sixth, from 524 to 624: 624 + 4 - 366.
  await userEvent.click(
    within(side).getByRole("link", { name: "Lender questionnaires" }),
  );
  expect(side.scrollLeft).toBe(262);
  expect(moved).toEqual([470, 0, 262]);

  // A row a person has moved is left alone until the path changes: the
  // page is drawn again for the same path, and nothing is set.
  side.scrollLeft = 30;
  expect(moved.pop()).toBe(30);
  await userEvent.click(
    within(side).getByRole("link", { name: "Lender questionnaires" }),
  );
  expect(side.scrollLeft).toBe(30);
  expect(moved).toEqual([470, 0, 262]);

  // Where the row does not scroll, as in a wide window, nothing is set.
  scrolls = false;
  await userEvent.click(within(side).getByRole("link", { name: "Audit log" }));
  expect(marked(side)).toEqual(["Audit log"]);
  expect(side.scrollLeft).toBe(30);
  expect(moved).toEqual([470, 0, 262]);
});

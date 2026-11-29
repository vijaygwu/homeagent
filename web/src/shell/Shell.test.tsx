// The shell of the staff's screens (docs/specs/d1-look-of-the-screens.md,
// D1-1 to D1-4): the side navigation, the tabs of an association and
// `main`, at every route of the staff app that draws a page.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { associationPlace, isAtOrUnder } from "./Shell";

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PACKET_ID = "01960000-0000-7000-8000-0000000000c1";
const DOCUMENT_ID = "01960000-0000-7000-8000-0000000000d1";
const QUESTIONNAIRE_ID = "01960000-0000-7000-8000-0000000000e1";
const VENDOR_ID = "01960000-0000-7000-8000-0000000000e1";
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

// The eighteen routes of the staff app that draw a page inside the shell:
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

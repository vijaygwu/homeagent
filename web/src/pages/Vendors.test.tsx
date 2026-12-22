// The list of the firm's vendors (docs/specs/m3-3-vendor-page.md, VP-6,
// and the link of the side navigation of VP-8). Requests are stubbed: a
// request the test does not list fails the test by itself.
import { fireEvent, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient, type StaffUser } from "../api/client";
import type { components, paths } from "../api/schema";
import { SESSION_KEY } from "../session";
import {
  ADMIN,
  json,
  noContent,
  renderAt,
  stubFetch as stub,
} from "../test/helpers";
import { askedSearch, MAX_SEARCH_LENGTH, tradeText, Vendors } from "./Vendors";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => "2026-12-15",
}));

type VendorItem = components["schemas"]["VendorListOut"];

const LIST = "GET /api/vendors";
// What insurance is required (docs/specs/v3-insurance-required.md): the
// card above the table asks for it, once each time the page is opened, and
// before the list is asked for.
const CARD = "GET /api/liability-requirement";

/** The stub of the helpers, with the card's reading answered as a company
 * that requires nothing where a test does not say otherwise. The request is
 * among those `seen` lists. */
function stubFetch(routes: Parameters<typeof stub>[0]) {
  return stub({
    [CARD]: () => json(200, { requirement: null, counts: null }),
    ...routes,
  });
}

function vendor(number: number, more: Partial<VendorItem> = {}): VendorItem {
  return {
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    name: `Vendor ${number}`,
    trade: "plumbing",
    is_active: true,
    bill_count: 0,
    billed_cents: 0,
    paid_cents: 0,
    waiting_cents: 0,
    // No standing in the answer, but for what a test gives.
    standing: null,
    ...more,
  };
}

const EVERGREEN = vendor(1, {
  name: "Evergreen Landscaping",
  trade: "landscaping",
  bill_count: 12,
  billed_cents: 1250000,
  paid_cents: 1000000,
  waiting_cents: 250000,
});
// Every bill paid: nothing waits.
const SUMMIT = vendor(2, {
  name: "Summit Roofing",
  trade: "roofing",
  bill_count: 1,
  billed_cents: 90000000,
  paid_cents: 90000000,
});
// No bill, and no longer active.
const IDLE = vendor(3, {
  name: "Idle Pest Control",
  trade: "pest_control",
  is_active: false,
});

function page(items: VendorItem[], next_cursor: string | null = null) {
  return { items, next_cursor };
}

/** The address the page is at, as the router holds it. */
function Address() {
  const location = useLocation();
  return (
    <output data-testid="address">
      {location.pathname}
      {location.search}
    </output>
  );
}

function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

function renderPage(path = "/vendors") {
  return renderAt(
    path,
    <>
      <Routes>
        <Route path="/vendors" element={<Vendors />} />
      </Routes>
      <Address />
    </>,
  );
}

function rowTexts(): string[][] {
  const [, ...bodyRows] = screen.getAllByRole("row");
  return bodyRows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
  );
}

function searchField(): HTMLInputElement {
  return screen.getByLabelText("Search vendors") as HTMLInputElement;
}

async function searchFor(text: string) {
  await userEvent.clear(searchField());
  if (text !== "") {
    await userEvent.type(searchField(), text);
  }
  await userEvent.click(screen.getByRole("button", { name: "Search" }));
}

// protects=the list shows each vendor with its trade in words, its standing, how many bills it has and what was billed, paid and still waits, in one table in a card that scrolls sideways; a vendor that is active and has no mark has an empty cell under Standing, and "Active" is no longer written;
// fails_when=a column or a word differs from the spec's, a zero amount is written out or a count of zero left empty, the name does not link to the vendor's page, an active vendor with no mark has anything in its cell, an inactive one has anything but the grey pill, or the table stands outside a `div.table-card`;
// no_claim=three vendors with no standing in the answer, answered by the test; the five states and their words are held by the test of the standing below; how the table looks is judged from the photographs.
test("lists the vendors in a table in a card, with their words", async () => {
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([EVERGREEN, IDLE, SUMMIT])),
  });
  const { container } = renderPage();

  expect(await screen.findByText("Evergreen Landscaping")).toBeTruthy();
  expect(
    screen.getByRole("heading", { level: 1, name: "Vendors" }),
  ).toBeTruthy();
  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual(["Name", "Trade", "Standing", "Bills", "Billed", "Paid", "Unpaid"]);
  expect(rowTexts()).toEqual([
    [
      "Evergreen Landscaping",
      "Landscaping",
      "",
      "12",
      "12,500.00",
      "10,000.00",
      "2,500.00",
    ],
    // A zero amount is an empty cell, and a count of zero is written.
    ["Idle Pest Control", "Pest control", "Inactive", "0", "", "", ""],
    ["Summit Roofing", "Roofing", "", "1", "900,000.00", "900,000.00", ""],
  ]);

  // One table, in a card that scrolls sideways.
  const tables = screen.getAllByRole("table");
  expect(tables).toHaveLength(1);
  expect(tables[0]?.parentElement?.tagName).toBe("DIV");
  expect(tables[0]?.parentElement?.className).toBe("table-card");
  expect(container.querySelectorAll("div.table-card")).toHaveLength(1);

  // The name is a link to the vendor's page, and the row's only link.
  const [, ...rows] = screen.getAllByRole("row");
  for (const [index, item] of [EVERGREEN, IDLE, SUMMIT].entries()) {
    const links = within(rows[index] as HTMLElement).getAllByRole("link");
    expect(links).toHaveLength(1);
    expect(links[0]?.textContent).toBe(item.name);
    expect(links[0]?.getAttribute("href")).toBe(`/vendors/${item.id}`);
  }

  // The cell of an active vendor with no mark holds no element, and that
  // of one that is not active the grey pill and nothing else.
  const pills = rows.map((row) => {
    const cell = within(row).getAllByRole("cell")[2];
    expect(cell?.textContent).toBe(
      Array.from(cell?.children ?? [], (child) => child.textContent).join(""),
    );
    return Array.from(cell?.children ?? [], (child) => [
      child.tagName,
      child.className,
    ]);
  });
  expect(pills).toEqual([[], [["SPAN", "pill grey"]], []]);

  // Nothing more is offered, and one request was made, with no search and
  // with the day.
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toEqual([CARD, `${LIST}?limit=50&on=2026-12-15`]);
});

// protects=a trade is shown in the spec's words;
// fails_when=one of the twelve trades has another word;
// no_claim=the function is called alone; the pages that use it are drawn in other tests. A vendor's "Inactive" on grey is held by the list's own test above, and its standing by the test of the standing below.
test("the words of a trade and of a vendor's state", () => {
  expect(
    [
      "landscaping",
      "pool",
      "roofing",
      "plumbing",
      "electrical",
      "hvac",
      "painting",
      "paving",
      "pest_control",
      "janitorial",
      "tree_service",
      "general_handyman",
    ].map(tradeText),
  ).toEqual([
    "Landscaping",
    "Pool",
    "Roofing",
    "Plumbing",
    "Electrical",
    "HVAC",
    "Painting",
    "Paving",
    "Pest control",
    "Janitorial",
    "Tree service",
    "General handyman",
  ]);
});

// protects=a search is sent to the server as `q`, with its ends trimmed, and is kept in the address, so that the page can be opened again at the same search; an empty field is no search;
// fails_when=the search is not sent, is sent untrimmed, is not in the address, an empty field sends `q` or leaves it in the address, or a search that finds none says anything but "No vendor matches.";
// no_claim=the server's own search is tested on the server; here it is answered by the test.
test("a search asks with q, keeps it in the address and leaves it out when empty", async () => {
  const { seen } = stubFetch({
    [LIST]: (request) => {
      const q = new URL(request.url).searchParams.get("q");
      if (q === null) {
        return json(200, page([EVERGREEN, IDLE, SUMMIT]));
      }
      return json(200, page(q === "summit" ? [SUMMIT] : []));
    },
  });
  renderPage();
  expect(await screen.findByText("Evergreen Landscaping")).toBeTruthy();
  expect(address()).toBe("/vendors");
  expect(searchField().value).toBe("");

  // The ends are trimmed before the search is asked for and kept.
  await searchFor("  summit ");
  expect(await screen.findByText("Summit Roofing")).toBeTruthy();
  expect(screen.queryByText("Evergreen Landscaping")).toBeNull();
  expect(address()).toBe("/vendors?q=summit");
  expect(searchField().value).toBe("summit");

  // A search that finds none.
  await searchFor("nothing like it");
  expect(await screen.findByText("No vendor matches.")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText("No vendors yet.")).toBeNull();
  expect(address()).toBe("/vendors?q=nothing+like+it");

  // An empty field, and one of spaces alone, is no search: `q` is left
  // out of the address and of the request.
  await searchFor("   ");
  expect(await screen.findByText("Evergreen Landscaping")).toBeTruthy();
  expect(address()).toBe("/vendors");
  expect(searchField().value).toBe("");

  // Each search was asked for once, with `q` where there was one. The list
  // with no search is shown at once from what was read before, and is read
  // again behind it.
  await vi.waitFor(() => expect(seen()).toHaveLength(5));
  expect(seen()).toEqual([
    CARD,
    `${LIST}?limit=50&on=2026-12-15`,
    `${LIST}?q=summit&limit=50&on=2026-12-15`,
    `${LIST}?q=nothing%20like%20it&limit=50&on=2026-12-15`,
    `${LIST}?limit=50&on=2026-12-15`,
  ]);
});

// protects=the search field takes 100 characters and no more, and a page opened at an address with a search asks for it and shows it in the field;
// fails_when=the field takes a longer text, the address's search is not asked for, is asked for untrimmed or longer than the server takes, or the field starts empty;
// no_claim=the address is given by the test; a browser's own handling of `maxLength` on pasted text is not tried.
test("the field takes 100 characters, and the address's search is asked for", async () => {
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([SUMMIT])),
  });
  renderPage("/vendors?q=%20Summit%20Roof%20");

  expect(await screen.findByText("Summit Roofing")).toBeTruthy();
  expect(searchField().value).toBe("Summit Roof");
  expect(searchField().maxLength).toBe(100);
  expect(MAX_SEARCH_LENGTH).toBe(100);
  expect(searchField().type).toBe("search");
  expect(seen()).toEqual([
    CARD,
    `${LIST}?q=Summit%20Roof&limit=50&on=2026-12-15`,
  ]);

  // Typing more than the field takes leaves the first 100 characters.
  await userEvent.clear(searchField());
  await userEvent.type(searchField(), "x".repeat(105));
  expect(searchField().value).toBe("x".repeat(100));

  // An address is read as the field would hold it.
  expect(askedSearch(null)).toBe("");
  expect(askedSearch("   ")).toBe("");
  expect(askedSearch("  king and  ")).toBe("king and");
  expect(askedSearch("y".repeat(140))).toBe("y".repeat(100));
  expect(askedSearch(`${"y".repeat(99)} z`)).toBe("y".repeat(99));
});

// protects=while there is another page of vendors the list offers "Load more", which asks for the next page with the cursor the server gave, under the same search;
// fails_when=the button shows when there is no further page, the cursor or the search is not sent, or the rows of the first page are lost;
// no_claim=two pages, answered by the test.
test("Load more asks with the cursor and appends the next page", async () => {
  const { seen } = stubFetch({
    [LIST]: (request) => {
      const query = new URL(request.url).searchParams;
      return query.get("cursor") === "after-idle"
        ? json(200, page([SUMMIT]))
        : json(200, page([EVERGREEN, IDLE], "after-idle"));
    },
  });
  renderPage("/vendors?q=e");

  expect(await screen.findByText("Idle Pest Control")).toBeTruthy();
  expect(rowTexts()).toHaveLength(2);
  await userEvent.click(screen.getByRole("button", { name: "Load more" }));
  expect(await screen.findByText("Summit Roofing")).toBeTruthy();
  expect(rowTexts().map((row) => row[0])).toEqual([
    "Evergreen Landscaping",
    "Idle Pest Control",
    "Summit Roofing",
  ]);
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  expect(seen()).toEqual([
    CARD,
    `${LIST}?q=e&limit=50&on=2026-12-15`,
    `${LIST}?q=e&limit=50&cursor=after-idle&on=2026-12-15`,
  ]);
});

// protects=the page says what is going on: that it is loading, that the company has no vendor, or that the list could not be loaded, with a way to try again;
// fails_when=one of the three says other words than the spec's, an empty company is shown the words of a search, a failure is shown as an empty list, or "Try again" does not ask again;
// no_claim=answers are given by the test.
test("says that it is loading, that there is no vendor, and that it failed", async () => {
  let answer: ((response: Response) => void) | undefined;
  let failures = 0;
  const { seen } = stubFetch({
    [LIST]: () => {
      if (answer === undefined) {
        return new Promise<Response>((resolve) => {
          answer = resolve;
        });
      }
      failures += 1;
      return failures === 1
        ? json(500, { detail: "Server error" })
        : json(200, page([EVERGREEN]));
    },
  });
  const first = renderPage();

  expect(screen.getByText("Loading vendors…")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Vendors" })).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  // The request is sent a tick after render; answer it once it is waiting.
  await vi.waitFor(() => expect(answer).toBeDefined());
  answer?.(json(200, page([])));
  expect(await screen.findByText("No vendors yet.")).toBeTruthy();
  expect(screen.queryByText("Loading vendors…")).toBeNull();
  expect(screen.queryByText("No vendor matches.")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  first.unmount();
  queryClient.clear();

  // A failure is said, and "Try again" asks again.
  renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the vendors. Try again");
  expect(alert.className).toBe("error");
  expect(screen.queryByText("No vendors yet.")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(await screen.findByText("Evergreen Landscaping")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([
    CARD,
    `${LIST}?limit=50&on=2026-12-15`,
    // Opened a second time, and tried again.
    CARD,
    `${LIST}?limit=50&on=2026-12-15`,
    `${LIST}?limit=50&on=2026-12-15`,
  ]);
});

// protects=nothing the server sends is set as HTML: a vendor's name that holds markup is shown as the text it is;
// fails_when=a `<b>` in a name becomes an element of the page;
// no_claim=one name; the server stores a name as text and sends it as text.
test("a name that holds markup is shown as text", async () => {
  const name = "Bold <b>Brothers</b> & Sons";
  stubFetch({
    [LIST]: () => json(200, page([vendor(4, { name })])),
  });
  const { container } = renderPage();

  const link = await screen.findByRole("link", { name });
  expect(link.textContent).toBe(name);
  expect(link.children).toHaveLength(0);
  expect(container.querySelector("b")).toBeNull();
});

// protects=a person reaches the vendors from the side navigation: the link of Main leads to the list, and is the one marked there;
// fails_when=the link leads elsewhere, the list is not drawn in the shell, another link stays marked, or tabs of an association show;
// no_claim=requests are stubbed; the browser test follows the same link against the real server.
test("the Vendors link of the side navigation leads to the list", async () => {
  const { seen } = stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    "GET /api/work/associations": () => json(200, { items: [] }),
    [LIST]: () => json(200, page([EVERGREEN])),
  });
  renderAt("/associations", <App />);
  const side = await screen.findByRole("navigation", { name: "Main" });
  const marked = () =>
    within(side)
      .getAllByRole("link")
      .filter((link) => link.getAttribute("aria-current") === "page")
      .map((link) => link.textContent);
  expect(marked()).toEqual(["Associations"]);

  const link = within(side).getByRole("link", { name: "Vendors" });
  expect(link.getAttribute("href")).toBe("/vendors");
  await userEvent.click(link);

  const main = screen.getByRole("main");
  expect(
    await within(main).findByRole("link", { name: "Evergreen Landscaping" }),
  ).toBeTruthy();
  expect(
    within(main).getByRole("heading", { level: 1, name: "Vendors" }),
  ).toBeTruthy();
  expect(marked()).toEqual(["Vendors"]);
  expect(screen.queryByRole("navigation", { name: "Association" })).toBeNull();
  expect(seen()).toEqual([
    "GET /api/auth/csrf",
    "GET /api/me",
    "GET /api/work/associations",
    CARD,
    `${LIST}?limit=50&on=2026-12-15`,
  ]);
});

/**
 * The style sheet as the file holds it, without its comments. It is read
 * from the disk, as styles.test.ts reads it: Vitest gives a test that
 * imports a style sheet an empty text. The tests run in Node, whose types
 * the screens do not have, so the two functions used are described here.
 */
function styleSheet(): string {
  type FileSystem = { readFileSync(path: string, encoding: "utf8"): string };
  const node = globalThis as unknown as {
    process: {
      cwd(): string;
      getBuiltinModule(name: "node:fs"): FileSystem;
    };
  };
  return node.process
    .getBuiltinModule("node:fs")
    .readFileSync(`${node.process.cwd()}/src/styles.css`, "utf8")
    .replace(/\/\*[\s\S]*?\*\//g, "");
}

// protects=on paper the search of the vendors and the four figures of a vendor are not cards, and the head of the bills' card stands at the edge of the paper, as the look's rule for paper asks of every card;
// fails_when=the block for paper does not name the search, the figures or the head, or leaves one of them a border, a ground, round corners, a shadow or its padding;
// no_claim=the style sheet is read as text; the browser test reads what a browser makes of it under print media. Found by a deliberate break that no test caught.
test("on paper the cards of the two pages are not cards", () => {
  const sheet = styleSheet();
  const start = sheet.indexOf("@media print");
  expect(start).toBeGreaterThan(-1);
  // The block for paper is the last of the file.
  expect(sheet.indexOf("@media", start + 1)).toBe(-1);
  const paper = sheet.slice(start);

  /** What the rules for paper that name `selector` declare for it. */
  function declared(selector: string): Record<string, string> {
    const found: Record<string, string> = {};
    for (const [, selectors, body] of paper.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      const list = (selectors ?? "").split(",").map((entry) => entry.trim());
      if (!list.includes(selector)) {
        continue;
      }
      for (const declaration of (body ?? "").split(";")) {
        const colon = declaration.indexOf(":");
        if (colon > 0) {
          found[declaration.slice(0, colon).trim()] = declaration
            .slice(colon + 1)
            .trim();
        }
      }
    }
    return found;
  }

  for (const card of [".vendor-search", ".vendor-figures"]) {
    expect(declared(card), card).toEqual({
      overflow: "visible",
      border: "0",
      "border-radius": "0",
      background: "none",
      "box-shadow": "none",
      padding: "0",
    });
  }
  expect(declared(".vendor-heading")).toEqual({
    "padding-right": "0",
    "padding-left": "0",
    "border-bottom": "0",
  });
  // A table of either page stands in the card every table stands in,
  // which the block names as well.
  expect(declared(".table-card").overflow).toBe("visible");
});

// --- The vendors' records (docs/specs/v2-vendor-records.md, V2-26) ----------

type Standing = NonNullable<VendorItem["standing"]>;

function standing(state: Standing["state"], soon_days = 30): Standing {
  return { state, soon_days };
}

/** The third cell of each row: its text, and the class of each element
 * it holds. */
function standingCells(): [string, string[]][] {
  const [, ...rows] = screen.getAllByRole("row");
  return rows.map((row) => {
    const cell = within(row).getAllByRole("cell")[2] as HTMLElement;
    return [
      cell.textContent ?? "",
      Array.from(cell.children, (child) => child.className),
    ];
  });
}

function asOfField(): HTMLInputElement {
  return screen.getByLabelText("As of") as HTMLInputElement;
}

function showField(): HTMLSelectElement {
  return screen.getByLabelText("Show") as HTMLSelectElement;
}

/**
 * Gives a day's field a value as a browser does when a day is chosen in
 * it, or takes its value away. The event is taken here, so that no line
 * this file held before is changed.
 */
async function chooseDay(field: HTMLInputElement, day: string) {
  const { fireEvent } = await import("@testing-library/react");
  fireEvent.change(field, { target: { value: day } });
}

// protects=V2-26: under Standing a vendor that needs a person's attention carries an amber pill with the words of its state, a vendor that is not active the grey pill "Inactive", one that is both carries both, and one that is active and in good standing, or has no standing in the answer, an empty cell; the number of days in a state that expires soon is the answer's own;
// fails_when=a state has other words or another colour, "Active" or "In good standing" is written in the list, a vendor in good standing or with a null standing has anything in its cell, an inactive vendor loses its grey pill or its mark, the number of days is written by the page and not taken from the answer, or a name that holds markup becomes an element;
// no_claim=ten vendors, answered by the test; that the server gives each vendor the right state is the server's tests'.
test("the standing of each vendor is a pill with its words, or an empty cell", async () => {
  const marked = "Bold <b>Brothers</b> Roofing";
  stubFetch({
    [LIST]: () =>
      json(
        200,
        page([
          vendor(1, { name: "A Good", standing: standing("good") }),
          vendor(2, { name: "B No Standing", standing: null }),
          vendor(3, {
            name: "C Idle And Good",
            is_active: false,
            standing: standing("good"),
          }),
          vendor(4, { name: "D No Form", standing: standing("no_tax_form") }),
          vendor(5, {
            name: "E Cover Ended",
            standing: standing("insurance_expired"),
          }),
          vendor(6, {
            name: "F License Ended",
            standing: standing("license_expired"),
          }),
          vendor(7, {
            name: "G Cover Soon",
            standing: standing("insurance_expiring"),
          }),
          vendor(8, {
            name: "H License Soon",
            standing: standing("license_expiring", 45),
          }),
          vendor(9, {
            name: "I Idle No Form",
            is_active: false,
            standing: standing("no_tax_form"),
          }),
          vendor(0, {
            name: marked,
            standing: standing("insurance_expiring", 45),
          }),
          // The two of docs/specs/v3-insurance-required.md.
          {
            ...vendor(1),
            id: "01960000-0000-7000-8000-0000000000f1",
            name: "K No Cover",
            standing: standing("insurance_missing"),
          },
          {
            ...vendor(1),
            id: "01960000-0000-7000-8000-0000000000f2",
            name: "L Too Low",
            standing: standing("insurance_below"),
          },
        ]),
      ),
  });
  const { container } = renderPage();
  await screen.findByText("A Good");

  expect(
    screen.getAllByRole("columnheader").map((header) => header.textContent),
  ).toEqual(["Name", "Trade", "Standing", "Bills", "Billed", "Paid", "Unpaid"]);
  expect(standingCells()).toEqual([
    // Active and in good standing, and with no standing in the answer:
    // an empty cell.
    ["", []],
    ["", []],
    // Not active: the grey pill, alone where the standing is good.
    ["Inactive", ["pill grey"]],
    // Each of the five states that are not good: an amber pill.
    ["No tax form on file", ["pill amber"]],
    ["Insurance expired", ["pill amber"]],
    ["License expired", ["pill amber"]],
    ["Insurance expires within 30 days", ["pill amber"]],
    // The number is the answer's: 45, where the answer says 45.
    ["License expires within 45 days", ["pill amber"]],
    // Not active and without a tax form: both pills, the grey one first.
    ["Inactive No tax form on file", ["pill grey", "pill amber"]],
    ["Insurance expires within 45 days", ["pill amber"]],
    ["No liability insurance on file", ["pill amber"]],
    ["Insurance below what is required", ["pill amber"]],
  ]);
  // Each element of a cell is a pill that holds its words and nothing
  // else.
  for (const pill of container.querySelectorAll("td .pill")) {
    expect(pill.tagName).toBe("SPAN");
    expect(pill.children).toHaveLength(0);
  }
  expect(container.querySelectorAll(".pill")).toHaveLength(11);
  // Neither "Active" nor the words of good standing are written.
  expect(screen.queryByText("Active")).toBeNull();
  expect(screen.queryByText("In good standing")).toBeNull();
  expect(container.querySelector(".pill.green")).toBeNull();
  // A name that holds markup is shown as the text it is, beside its mark.
  const link = screen.getByRole("link", { name: marked });
  expect(link.textContent).toBe(marked);
  expect(container.querySelector("b")).toBeNull();
});

// protects=V2-26: the list is asked with a day, the one the address names or the reader's own, and with `attention=true` under "Needs attention"; Show and As of are kept in the address, a search keeps them and they keep the search; and the name's link carries the day only when the address has it;
// fails_when=a request has no `on`, `attention` is sent when it is not chosen or with another value, a choice or a day is lost at a search or a search at a choice or a day, an `on` that is no day is asked for or kept in a link, emptying As of asks with anything but today, or a link carries a day the address does not have;
// no_claim=answers are given by the test, which puts a fixed day in the place of today; the server's own reading of the two parameters is the server's tests'.
test("Show and As of are kept in the address, with the search, and the list is asked with them", async () => {
  const { seen } = stubFetch({
    [LIST]: () => json(200, page([EVERGREEN, SUMMIT])),
  });
  renderPage();
  await screen.findByText("Evergreen Landscaping");
  const last = () => seen()[seen().length - 1];
  const links = () =>
    screen.getAllByRole("link").map((link) => link.getAttribute("href"));

  // As it opens: all vendors, as of today, and a link with nothing after
  // the id.
  expect(address()).toBe("/vendors");
  expect(showField().value).toBe("");
  expect(
    Array.from(showField().options, (option) => option.textContent),
  ).toEqual(["All vendors", "Needs attention"]);
  expect(asOfField().value).toBe("2026-12-15");
  expect(asOfField().type).toBe("date");
  expect(last()).toBe(`${LIST}?limit=50&on=2026-12-15`);
  expect(links()).toEqual([
    `/vendors/${EVERGREEN.id}`,
    `/vendors/${SUMMIT.id}`,
  ]);
  // The two fields stand in one row, under the search.
  const row = showField().closest("div.filters");
  expect(row).not.toBeNull();
  expect(row).toBe(asOfField().closest("div.filters"));
  expect(row?.previousElementSibling?.className).toBe("vendor-search");

  // Needs attention: in the address and in the request.
  await userEvent.selectOptions(showField(), "Needs attention");
  await vi.waitFor(() =>
    expect(last()).toBe(`${LIST}?limit=50&on=2026-12-15&attention=true`),
  );
  expect(address()).toBe("/vendors?show=attention");
  expect(showField().value).toBe("attention");

  // A day: in the address, in the request and in each link. The choice
  // is kept.
  await chooseDay(asOfField(), "2026-11-28");
  await vi.waitFor(() =>
    expect(last()).toBe(`${LIST}?limit=50&on=2026-11-28&attention=true`),
  );
  expect(address()).toBe("/vendors?show=attention&on=2026-11-28");
  expect(asOfField().value).toBe("2026-11-28");
  await vi.waitFor(() =>
    expect(links()).toEqual([
      `/vendors/${EVERGREEN.id}?on=2026-11-28`,
      `/vendors/${SUMMIT.id}?on=2026-11-28`,
    ]),
  );

  // A search keeps both.
  await searchFor("roof");
  await vi.waitFor(() =>
    expect(last()).toBe(`${LIST}?q=roof&limit=50&on=2026-11-28&attention=true`),
  );
  expect(address()).toBe("/vendors?q=roof&show=attention&on=2026-11-28");
  expect(showField().value).toBe("attention");
  expect(asOfField().value).toBe("2026-11-28");

  // All vendors: the choice leaves the address, and the search and the
  // day stay.
  await userEvent.selectOptions(showField(), "All vendors");
  await vi.waitFor(() =>
    expect(last()).toBe(`${LIST}?q=roof&limit=50&on=2026-11-28`),
  );
  expect(address()).toBe("/vendors?q=roof&on=2026-11-28");
  expect(searchField().value).toBe("roof");

  // Emptying As of takes the day out of the address, which is today: the
  // list is asked with today, and the links carry no day.
  await chooseDay(asOfField(), "");
  await vi.waitFor(() =>
    expect(last()).toBe(`${LIST}?q=roof&limit=50&on=2026-12-15`),
  );
  expect(address()).toBe("/vendors?q=roof");
  expect(asOfField().value).toBe("2026-12-15");
  await vi.waitFor(() =>
    expect(links()).toEqual([
      `/vendors/${EVERGREEN.id}`,
      `/vendors/${SUMMIT.id}`,
    ]),
  );
  // No request was sent without a day, and none with another value of
  // `attention`.
  // The card of what is required asks once, and with no day.
  expect(seen().filter((request) => request.startsWith(CARD))).toEqual([CARD]);
  for (const request of seen().filter((one) => one !== CARD)) {
    expect(request).toMatch(/[?&]on=2026-1[12]-(15|28)(&attention=true)?$/);
  }
});

// protects=V2-26: an `on` in the address that is no day is ignored: the list is asked with today, the field shows today and no link carries it; and a day the address names is asked for as it stands, with the choice and the search beside it;
// fails_when=a text that is no day is sent to the server or kept in a link, a day of the address is passed over for today, or an address with `show=attention` does not ask with `attention=true`;
// no_claim=four addresses, each opened afresh; answers are given by the test.
test.each([
  ["/vendors?on=2026-02-31", "?limit=50&on=2026-12-15", "2026-12-15", ""],
  [
    "/vendors?on=today&q=sum",
    "?q=sum&limit=50&on=2026-12-15",
    "2026-12-15",
    "",
  ],
  [
    "/vendors?on=2030-12-01",
    "?limit=50&on=2030-12-01",
    "2030-12-01",
    "?on=2030-12-01",
  ],
  [
    "/vendors?show=attention&on=2026-11-28&q=sum",
    "?q=sum&limit=50&on=2026-11-28&attention=true",
    "2026-11-28",
    "?on=2026-11-28",
  ],
])(
  "the address %s asks with its day when it is one",
  async (path, query, shown, carried) => {
    const { seen } = stubFetch({
      [LIST]: () => json(200, page([SUMMIT])),
    });
    renderPage(path);

    const link = await screen.findByRole("link", { name: "Summit Roofing" });
    expect(seen()).toEqual([CARD, `${LIST}${query}`]);
    expect(asOfField().value).toBe(shown);
    expect(link.getAttribute("href")).toBe(`/vendors/${SUMMIT.id}${carried}`);
    expect(showField().value).toBe(path.includes("show=") ? "attention" : "");
  },
);

// protects=V2-26: under "Needs attention" a list with no vendor says that no vendor needs attention, and not that the company has none;
// fails_when=an empty list under "Needs attention" says "No vendors yet.", shows a table, or the words differ from the spec's; or a search that finds none under the choice loses its own words;
// no_claim=an empty answer, given by the test.
test("under Needs attention an empty list says that no vendor needs attention", async () => {
  stubFetch({ [LIST]: () => json(200, page([])) });
  renderPage("/vendors?show=attention");

  expect(await screen.findByText("No vendor needs attention.")).toBeTruthy();
  expect(screen.queryByText("No vendors yet.")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  // The two fields stay, so that the choice can be taken back.
  expect(showField().value).toBe("attention");
  expect(asOfField().value).toBe("2026-12-15");

  // With a search as well, the search's own words.
  await searchFor("nothing like it");
  expect(await screen.findByText("No vendor matches.")).toBeTruthy();
  expect(screen.queryByText("No vendor needs attention.")).toBeNull();
  // And with all vendors and no search, the words of an empty company.
  await searchFor("");
  await userEvent.selectOptions(showField(), "All vendors");
  expect(await screen.findByText("No vendors yet.")).toBeTruthy();
});

// --- What insurance is required (docs/specs/v3-insurance-required.md) ---

type Reading =
  paths["/api/liability-requirement"]["get"]["responses"][200]["content"]["application/json"];
type Requirement = NonNullable<Reading["requirement"]>;
type Sent = { idempotency_key: string; payload: Record<string, unknown> };

const SET = "/api/commands/set_liability_requirement";
const NO_REQUIREMENT =
  "No insurance requirement is set. No vendor is held to an amount.";
const AMOUNTS_ALONE =
  "This counts amounts alone, and not whether the cover is in force.";

function required(more: Partial<Requirement> = {}): Requirement {
  return {
    certificate_required: true,
    least_each_cents: 100_000_000,
    least_total_cents: 200_000_000,
    set_by: {
      type: "staff",
      id: ADMIN.id,
      label: "Dana Whitcombe",
    },
    set_at: "2026-12-10T17:30:00.000000Z",
    ...more,
  };
}

const COUNTS = {
  active: 122,
  enough: 3,
  below: 2,
  none_on_file: 1,
  not_recorded: 116,
};

function renderAs(user: StaffUser | null) {
  queryClient.setQueryData(SESSION_KEY, user);
  return renderPage();
}

function withRole(role: StaffUser["role"]): StaffUser {
  return { ...ADMIN, role };
}

/** The card, found by its heading. */
function card(): HTMLElement {
  return screen.getByRole("region", { name: "What is required" });
}

/** The card's lines, without its heading and its button. */
function linesOf(section: HTMLElement): (string | null)[] {
  return Array.from(section.querySelectorAll(":scope > p"))
    .filter((line) => line.querySelector("button") === null)
    .map((line) => line.textContent);
}

function sentTo(calls: Request[]): Promise<Sent[]> {
  return Promise.all(
    calls
      .filter((request) => new URL(request.url).pathname === SET)
      .map((request) => request.clone().json() as Promise<Sent>),
  );
}

const carriedOut = () =>
  json(200, {
    outcome: "executed",
    result: { requirement_id: "01960000-0000-7000-8000-00000000bbbb" },
    audit_id: "01960000-0000-7000-8000-00000000aaaa",
  });

const refusedWith = (status: number, code: string) => () =>
  json(status, {
    outcome: status === 403 ? "denied_permission" : "rejected_invalid",
    error_code: code,
    detail: code,
    audit_id: "01960000-0000-7000-8000-00000000aaaa",
  });

// protects=criterion 16 of docs/specs/v3-insurance-required.md: the card says in the spec's words what is required, with an amount that is not asked left out, who set it and on which day, and the four counts with the line that says what they count; it stands above the table and is no `table-card`;
// fails_when=a sentence differs from the spec's, an amount that is null is named, a count stands in another's place or is a link, the counts or who set it are missing or shown where nothing is set, the card stands under the table, or a label that holds markup becomes an element;
// no_claim=six answers, given by the test: that the four counts add up is the server's to hold. How the card looks is judged from the photographs.
test.each<[string, Reading, string[]]>([
  ["none set", { requirement: null, counts: null }, [NO_REQUIREMENT]],
  [
    "both amounts",
    { requirement: required(), counts: COUNTS },
    [
      "Every vendor must have general liability insurance of at least $1,000,000.00 for each occurrence and $2,000,000.00 in total.",
      "Set by Dana Whitcombe on Dec 10, 2026.",
      "Of 122 active vendors: 3 with enough, 2 below, 1 with none on file, 116 with an amount not recorded.",
      AMOUNTS_ALONE,
    ],
  ],
  [
    "the amount for each occurrence alone",
    { requirement: required({ least_total_cents: null }), counts: COUNTS },
    [
      "Every vendor must have general liability insurance of at least $1,000,000.00 for each occurrence.",
      "Set by Dana Whitcombe on Dec 10, 2026.",
      "Of 122 active vendors: 3 with enough, 2 below, 1 with none on file, 116 with an amount not recorded.",
      AMOUNTS_ALONE,
    ],
  ],
  [
    "the amount in total alone",
    { requirement: required({ least_each_cents: null }), counts: COUNTS },
    [
      "Every vendor must have general liability insurance of at least $2,000,000.00 in total.",
      "Set by Dana Whitcombe on Dec 10, 2026.",
      "Of 122 active vendors: 3 with enough, 2 below, 1 with none on file, 116 with an amount not recorded.",
      AMOUNTS_ALONE,
    ],
  ],
  [
    "a certificate and no amount",
    {
      requirement: required({
        least_each_cents: null,
        least_total_cents: null,
      }),
      counts: { ...COUNTS, enough: 121, below: 0, not_recorded: 0 },
    },
    [
      "Every vendor must have general liability insurance.",
      "Set by Dana Whitcombe on Dec 10, 2026.",
      "Of 122 active vendors: 121 with enough, 0 below, 1 with none on file, 0 with an amount not recorded.",
      AMOUNTS_ALONE,
    ],
  ],
  [
    "none required",
    {
      requirement: required({
        certificate_required: false,
        least_each_cents: null,
        least_total_cents: null,
        set_by: { type: "staff", id: ADMIN.id, label: "<b>Dana</b>" },
      }),
      counts: null,
    },
    [
      "No certificate is required.",
      // A label that holds markup is text.
      "Set by <b>Dana</b> on Dec 10, 2026.",
    ],
  ],
])("the card says what is required: %s", async (_state, reading, lines) => {
  stubFetch({
    [CARD]: () => json(200, reading),
    [LIST]: () => json(200, page([EVERGREEN])),
  });
  const { container } = renderAs(withRole("read_only"));
  await screen.findByText(lines[0] as string);
  await screen.findByText("Evergreen Landscaping");
  expect(linesOf(card())).toEqual(lines);
  expect(within(card()).queryAllByRole("link")).toEqual([]);
  expect(container.querySelector("b")).toBeNull();
  // Above the table, and not one of the page's cards that hold one.
  expect(card().className).toBe("insurance-required");
  expect(container.querySelectorAll(".table-card")).toHaveLength(1);
  expect(
    card().compareDocumentPosition(screen.getByRole("table")) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
});

// protects=criterion 16: only an admin is offered the button that sets what is required, by the words of the state that stands;
// fails_when=a manager, an accountant, a read-only member or a page with no session is offered it, an admin is not, or its words are another state's;
// no_claim=the page only chooses who is offered a button: that the command is an admin's alone is the server's test's.
test.each<[StaffUser["role"] | null, Requirement | null, string[]]>([
  ["admin", null, ["Set what is required"]],
  ["admin", required(), ["Change"]],
  [
    "admin",
    required({
      certificate_required: false,
      least_each_cents: null,
      least_total_cents: null,
    }),
    ["Change"],
  ],
  ["manager", null, []],
  ["manager", required(), []],
  [
    "manager",
    required({
      certificate_required: false,
      least_each_cents: null,
      least_total_cents: null,
    }),
    [],
  ],
  ["accountant", null, []],
  ["accountant", required(), []],
  ["read_only", null, []],
  ["read_only", required(), []],
  [null, null, []],
])(
  "the button of what is required, for %s",
  async (role, requirement, words) => {
    stubFetch({
      [CARD]: () =>
        json(200, {
          requirement,
          counts: requirement?.certificate_required ? COUNTS : null,
        }),
      [LIST]: () => json(200, page([EVERGREEN])),
    });
    renderAs(role === null ? null : withRole(role));
    await screen.findByText("Evergreen Landscaping");
    await vi.waitFor(() =>
      expect(linesOf(card())[0]).toMatch(
        /requirement is set|must have|No certificate is required/,
      ),
    );
    expect(
      within(card())
        .queryAllByRole("button")
        .map((button) => button.textContent),
    ).toEqual(words);
    expect(card().querySelector("form")).toBeNull();
  },
);

// protects=criterion 16: the table under the card stands while the card loads and where it fails, and the card then says that it could not be loaded;
// fails_when=the table waits for the card or goes away with it, a failed card says nothing, says other words or that no requirement is set, or it offers an admin the button;
// no_claim=one answer that does not come and one of 500, given by the test.
test("the table stands while the card loads and where it fails", async () => {
  let release: ((response: Response) => void) | undefined;
  stubFetch({
    [CARD]: () =>
      new Promise<Response>((resolve) => {
        release = resolve;
      }),
    [LIST]: () => json(200, page([EVERGREEN])),
  });
  renderAs(ADMIN);
  expect(await screen.findByText("Evergreen Landscaping")).toBeTruthy();
  expect(linesOf(card())).toEqual(["Loading what is required…"]);
  expect(within(card()).queryByRole("button")).toBeNull();

  release?.(json(500, {}));
  expect((await within(card()).findByRole("alert")).textContent).toBe(
    "What is required could not be loaded.",
  );
  expect(linesOf(card())).toEqual(["What is required could not be loaded."]);
  expect(within(card()).queryByRole("button")).toBeNull();
  expect(rowTexts()).toHaveLength(1);
  expect(screen.queryByText(NO_REQUIREMENT)).toBeNull();
});

// protects=the form of what is required asks for the choice and, with a certificate from every vendor, the two amounts, each optional, and says that the product suggests none; it sends the one command with whole cents, after which the form closes, the card and the table are read again, and the keyboard's place is on the button;
// fails_when=an amount is suggested, a choice is made before the person makes it, the amounts are asked with "No certificate is required", an amount left empty is sent as anything but null, a comma or a cent is lost, or the card or the table is not read again;
// no_claim=the command is answered by the test; what is stored is the server's tests'.
test("an admin sets what is required", async () => {
  let set = false;
  const { calls, seen } = stubFetch({
    [CARD]: () =>
      json(
        200,
        set
          ? { requirement: required(), counts: COUNTS }
          : { requirement: null, counts: null },
      ),
    [LIST]: () => json(200, page([EVERGREEN])),
    [`POST ${SET}`]: () => {
      set = true;
      return carriedOut();
    },
  });
  renderAs(ADMIN);
  await screen.findByText("Evergreen Landscaping");
  await userEvent.click(
    await within(card()).findByRole("button", { name: "Set what is required" }),
  );
  const form = within(card());
  const every = form.getByRole("radio", {
    name: "A certificate from every vendor",
  }) as HTMLInputElement;
  const none = form.getByRole("radio", {
    name: "No certificate is required",
  }) as HTMLInputElement;
  // Nothing is chosen, and the keyboard's place is in the first field.
  expect([every.checked, none.checked]).toEqual([false, false]);
  expect(document.activeElement).toBe(every);
  expect(form.queryByRole("textbox")).toBeNull();
  // With nothing chosen nothing is sent.
  await userEvent.click(
    form.getByRole("button", { name: "Set what is required" }),
  );
  expect(await sentTo(calls)).toEqual([]);

  await userEvent.click(every);
  const each = form.getByLabelText(
    "Least amount for each occurrence (optional)",
  ) as HTMLInputElement;
  const total = form.getByLabelText(
    "Least amount in total (optional)",
  ) as HTMLInputElement;
  expect([each.value, total.value]).toEqual(["", ""]);
  expect([each.placeholder, total.placeholder]).toEqual(["", ""]);
  expect(
    form.getByText(
      "The product suggests no amounts. Ask whoever advises you on insurance.",
    ),
  ).toBeTruthy();
  await userEvent.type(each, "1,000,000.00");
  await userEvent.type(total, "2000000");
  await userEvent.click(
    form.getByRole("button", { name: "Set what is required" }),
  );

  expect(
    await form.findByText(/^Every vendor must have general liability/),
  ).toBeTruthy();
  expect(card().querySelector("form")).toBeNull();
  expect((await sentTo(calls)).map((sent) => sent.payload)).toEqual([
    {
      certificate_required: true,
      least_each_cents: 100_000_000,
      least_total_cents: 200_000_000,
    },
  ]);
  const list = `${LIST}?limit=50&on=2026-12-15`;
  await vi.waitFor(() => expect(seen()).toHaveLength(5));
  expect(seen().slice(0, 3)).toEqual([CARD, list, `POST ${SET}`]);
  expect(seen().slice(3).sort()).toEqual([CARD, list].sort());
  expect(document.activeElement).toBe(
    form.getByRole("button", { name: "Change" }),
  );
});

// protects=an amount left empty is sent as null, and "No certificate is required" is sent with no amount, whatever was typed for the other choice; "Change" opens with what is required now;
// fails_when=an empty amount is refused or sent as zero, an amount goes with "No certificate is required", which the server refuses, or the form opens empty where something is required;
// no_claim=two sendings, each answered by the test.
test("an amount may be left out, and no amount goes with none required", async () => {
  const { calls } = stubFetch({
    [CARD]: () => json(200, { requirement: required(), counts: COUNTS }),
    [LIST]: () => json(200, page([EVERGREEN])),
    [`POST ${SET}`]: carriedOut,
  });
  renderAs(ADMIN);
  const form = () => within(card());
  await userEvent.click(await form().findByRole("button", { name: "Change" }));
  const total = form().getByLabelText(
    "Least amount in total (optional)",
  ) as HTMLInputElement;
  expect(
    (
      form().getByLabelText(
        "Least amount for each occurrence (optional)",
      ) as HTMLInputElement
    ).value,
  ).toBe("1,000,000.00");
  expect(total.value).toBe("2,000,000.00");
  await userEvent.clear(total);
  await userEvent.click(
    form().getByRole("button", { name: "Set what is required" }),
  );
  await userEvent.click(await form().findByRole("button", { name: "Change" }));
  await userEvent.click(
    form().getByRole("radio", { name: "No certificate is required" }),
  );
  expect(form().queryByRole("textbox")).toBeNull();
  await userEvent.click(
    form().getByRole("button", { name: "Set what is required" }),
  );
  await vi.waitFor(async () => expect(await sentTo(calls)).toHaveLength(2));
  expect((await sentTo(calls)).map((sent) => sent.payload)).toEqual([
    {
      certificate_required: true,
      least_each_cents: 100_000_000,
      least_total_cents: null,
    },
    {
      certificate_required: false,
      least_each_cents: null,
      least_total_cents: null,
    },
  ]);
});

// protects=what is no amount, an amount above the server's limit and a total below the amount for each occurrence are said beside the field, once it is left or the form is sent, and are not sent;
// fails_when=any of them is sent, says nothing or says it before the field is left or the form is sent;
// no_claim=four texts; every other way of writing an amount is held by the tests of `centsOf`.
test("what is no amount is said beside its field and is not sent", async () => {
  const { calls } = stubFetch({
    [CARD]: () => json(200, { requirement: null, counts: null }),
    [LIST]: () => json(200, page([EVERGREEN])),
    [`POST ${SET}`]: carriedOut,
  });
  renderAs(ADMIN);
  const form = within(card());
  await userEvent.click(
    await form.findByRole("button", { name: "Set what is required" }),
  );
  await userEvent.click(
    form.getByRole("radio", { name: "A certificate from every vendor" }),
  );
  let each = form.getByLabelText("Least amount for each occurrence (optional)");
  let total = form.getByLabelText("Least amount in total (optional)");
  const press = () =>
    userEvent.click(form.getByRole("button", { name: "Set what is required" }));
  const problems = () =>
    Array.from(
      card().querySelectorAll(".insurance-problem"),
      (problem) => problem.textContent,
    );

  // A total below the amount for each occurrence is said when its field is
  // left, and not while it is typed: "1" is below any amount.
  const below = ["The total is less than the amount for each occurrence."];
  await userEvent.type(each, "2,000,000.00");
  await userEvent.type(total, "1");
  expect(problems()).toEqual([]);
  await userEvent.type(total, ",999,999.99");
  expect(problems()).toEqual([]);
  await userEvent.tab();
  expect(problems()).toEqual(below);
  // Typed on, it is quiet again.
  await userEvent.clear(total);
  await userEvent.type(total, "1");
  expect(problems()).toEqual([]);
  // The Enter key sends the form with the field not left.
  await userEvent.type(total, "{enter}");
  expect(problems()).toEqual(below);
  expect(await sentTo(calls)).toEqual([]);
  // The form afresh.
  await userEvent.click(form.getByRole("button", { name: "Cancel" }));
  await userEvent.click(
    form.getByRole("button", { name: "Set what is required" }),
  );
  await userEvent.click(
    form.getByRole("radio", { name: "A certificate from every vendor" }),
  );
  each = form.getByLabelText("Least amount for each occurrence (optional)");
  total = form.getByLabelText("Least amount in total (optional)");

  await userEvent.type(each, "a million");
  expect(problems()).toEqual([]);
  await userEvent.tab();
  expect(problems()).toEqual([
    "Write the amount as dollars and cents, as in 1,250.00.",
  ]);
  expect(each.getAttribute("aria-invalid")).toBe("true");
  await press();
  await userEvent.clear(each);
  await userEvent.type(each, "1000000000.01");
  await press();
  expect(problems()).toEqual(["The most is $1,000,000,000.00."]);
  await userEvent.clear(each);
  await userEvent.type(each, "2,000,000.00");
  await userEvent.type(total, "1,999,999.99");
  await press();
  expect(problems()).toEqual([
    "The total is less than the amount for each occurrence.",
  ]);
  expect(await sentTo(calls)).toEqual([]);

  // The same amount for both is enough, and is sent.
  await userEvent.clear(total);
  await userEvent.type(total, "2,000,000.00");
  expect(problems()).toEqual([]);
  await press();
  await vi.waitFor(async () => expect(await sentTo(calls)).toHaveLength(1));
});

// protects=a refusal and a failure keep the form with what was typed and say why, `unchanged` in the spec's words; an unchanged form goes again under its key; after `unchanged`, and where no answer came, the card and the table are read again, and the form stands though the card's reading fails too;
// fails_when=a refusal closes or empties the form, reads with other words, an unchanged form goes under a new key or a changed one under the old, no answer reads as a refusal, `unchanged` or no answer does not read both again, another refusal reads either, or a card that fails takes the form with it;
// no_claim=the answers are given by the test.
test("what was typed is kept through a refusal and a failure", async () => {
  let answer: (() => Response) | undefined = refusedWith(409, "unchanged");
  let fails = false;
  const { calls, seen } = stubFetch({
    [CARD]: () =>
      fails
        ? json(500, {})
        : json(200, { requirement: required(), counts: COUNTS }),
    [LIST]: () => json(200, page([EVERGREEN])),
    [`POST ${SET}`]: () => {
      if (answer === undefined) {
        throw new TypeError("Failed to fetch");
      }
      return answer();
    },
  });
  renderAs(ADMIN);
  const form = within(card());
  await userEvent.click(await form.findByRole("button", { name: "Change" }));
  const each = form.getByLabelText(
    "Least amount for each occurrence (optional)",
  ) as HTMLInputElement;
  const press = () =>
    userEvent.click(form.getByRole("button", { name: "Set what is required" }));
  const says = (words: string) =>
    vi.waitFor(() =>
      expect(
        form.getAllByRole("alert").map((alert) => alert.textContent),
      ).toContain(words),
    );

  const list = `${LIST}?limit=50&on=2026-12-15`;
  // What was asked since the last look, the two readings in one order.
  let looked = 0;
  const since = () => {
    const [first = "", ...rest] = seen().slice(looked);
    return [first, ...rest.sort()];
  };
  const asks = async (...requests: string[]) => {
    await vi.waitFor(() => expect(since()).toEqual(requests));
    // The buttons are on again once what is waited for has come.
    await vi.waitFor(() =>
      expect(form.getByRole("button", { name: "Cancel" })).toHaveProperty(
        "disabled",
        false,
      ),
    );
    expect(since()).toEqual(requests);
    looked = seen().length;
  };
  await screen.findByText("Evergreen Landscaping");
  looked = seen().length;

  await press();
  await says("That is what is required now.");
  await asks(`POST ${SET}`, CARD, list);
  answer = refusedWith(403, "forbidden");
  await press();
  await says("Your role cannot do this.");
  await asks(`POST ${SET}`);
  answer = refusedWith(500, "internal_error");
  await press();
  await says("Could not save. Try again.");
  await asks(`POST ${SET}`);
  expect(
    new Set((await sentTo(calls)).map((s) => s.idempotency_key)).size,
  ).toBe(1);

  await userEvent.clear(each);
  await userEvent.type(each, "1,500,000.00");
  answer = undefined;
  fails = true;
  await press();
  await says("The result is not known. The page has been read again.");
  await asks(`POST ${SET}`, CARD, list);
  // The card could not be read either, and the form stands as it was.
  await says("What is required could not be loaded.");
  expect(each.isConnected).toBe(true);
  expect(each.value).toBe("1,500,000.00");

  fails = false;
  answer = refusedWith(500, "internal_error");
  await press();
  await says("Could not save. Try again.");
  expect(each.value).toBe("1,500,000.00");
  const keys = (await sentTo(calls)).map((sent) => sent.idempotency_key);
  expect(keys).toHaveLength(5);
  expect(keys[3]).not.toBe(keys[0]);
  expect(keys[4]).toBe(keys[3]);
});

// protects=the card is read each time the page is opened, since a certificate is recorded on another page, and not from what was read before alone;
// fails_when=the page opened a second time shows the counts of the first and asks for nothing;
// no_claim=two openings in one test: when a browser's window comes back to the front is not tried.
test("the card is read again each time the page is opened", async () => {
  let below = 0;
  const { seen } = stubFetch({
    [CARD]: () => {
      below += 1;
      return json(200, {
        requirement: required(),
        counts: { ...COUNTS, below },
      });
    },
    [LIST]: () => json(200, page([EVERGREEN])),
  });
  const first = renderAs(withRole("manager"));
  await screen.findByText(/, 1 below,/);
  first.unmount();
  renderPage();
  await screen.findByText(/, 2 below,/);
  expect(seen().filter((request) => request === CARD)).toEqual([CARD, CARD]);
});

// protects=after a requirement is set the form stands, with its buttons off, until the card is read again, so that "Change" opens with the amounts that were just set and never with those they replaced; the keyboard's place is then on "Change";
// fails_when=the form closes, or "Change" is offered, while the card still holds the earlier amounts; the form that then opens holds them; or the keyboard's place is lost;
// no_claim=one reading that is held back by the test.
test("the form closes once the card is read again, and Change opens with the new amounts", async () => {
  let readings = 0;
  let release: ((response: Response) => void) | undefined;
  stubFetch({
    [CARD]: () => {
      readings += 1;
      return readings === 1
        ? json(200, { requirement: required(), counts: COUNTS })
        : new Promise<Response>((resolve) => {
            release = resolve;
          });
    },
    [LIST]: () => json(200, page([EVERGREEN])),
    [`POST ${SET}`]: carriedOut,
  });
  renderAs(ADMIN);
  const form = within(card());
  await userEvent.click(await form.findByRole("button", { name: "Change" }));
  const each = () =>
    form.getByLabelText(
      "Least amount for each occurrence (optional)",
    ) as HTMLInputElement;
  await userEvent.clear(each());
  await userEvent.type(each(), "1,500,000.00");
  await userEvent.click(
    form.getByRole("button", { name: "Set what is required" }),
  );
  await vi.waitFor(() => expect(release).toBeDefined());
  // The command is carried out and the card is not read yet.
  expect(form.queryByRole("button", { name: "Change" })).toBeNull();
  expect(
    form
      .getAllByRole("button")
      .map((button) => [
        button.textContent,
        (button as HTMLButtonElement).disabled,
      ]),
  ).toEqual([
    ["Set what is required", true],
    ["Cancel", true],
  ]);

  release?.(
    json(200, {
      requirement: required({
        least_each_cents: 150_000_000,
        set_at: "2026-12-11T17:30:00.000000Z",
      }),
      counts: COUNTS,
    }),
  );
  const change = await form.findByRole("button", { name: "Change" });
  expect(card().querySelector("form")).toBeNull();
  await vi.waitFor(() => expect(document.activeElement).toBe(change));
  await userEvent.click(change);
  expect(each().value).toBe("1,500,000.00");
});

// protects=a form that is sent twice while its command is on its way sends one call, and both its buttons are off until the answer comes;
// fails_when=a second press or a second sending of the form makes a second call, or either button can be pressed meanwhile;
// no_claim=one command held back by the test; that two calls under one key are carried out once is the server's.
test("a double press on the form of what is required sends one call", async () => {
  let release: ((response: Response) => void) | undefined;
  const { calls } = stubFetch({
    [LIST]: () => json(200, page([EVERGREEN])),
    [`POST ${SET}`]: () =>
      new Promise<Response>((resolve) => {
        release = resolve;
      }),
  });
  renderAs(ADMIN);
  const form = within(card());
  await userEvent.click(
    await form.findByRole("button", { name: "Set what is required" }),
  );
  await userEvent.click(
    form.getByRole("radio", { name: "A certificate from every vendor" }),
  );
  const element = card().querySelector("form") as HTMLFormElement;
  fireEvent.submit(element);
  fireEvent.submit(element);
  await vi.waitFor(() => expect(release).toBeDefined());
  fireEvent.submit(element);
  const buttons = () =>
    form
      .getAllByRole("button")
      .map((button) => (button as HTMLButtonElement).disabled);
  expect(buttons()).toEqual([true, true]);
  expect(await sentTo(calls)).toHaveLength(1);

  release?.(refusedWith(500, "internal_error")());
  await form.findByText("Could not save. Try again.");
  await vi.waitFor(() => expect(buttons()).toEqual([false, false]));
  expect(await sentTo(calls)).toHaveLength(1);
});

// The list of the firm's vendors (docs/specs/m3-3-vendor-page.md, VP-6,
// and the link of the side navigation of VP-8). Requests are stubbed: a
// request the test does not list fails the test by itself.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { askedSearch, MAX_SEARCH_LENGTH, tradeText, Vendors } from "./Vendors";

// A fixed day stands in the place of today: the reader's day, which
// `today()` of `web/src/today.ts` asks for, is 2026-12-15 in this file.
vi.mock("../times", async (original) => ({
  ...(await original<typeof import("../times")>()),
  readersDay: () => "2026-12-15",
}));

type VendorItem = components["schemas"]["VendorListOut"];

const LIST = "GET /api/vendors";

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
  expect(seen()).toEqual([`${LIST}?limit=50&on=2026-12-15`]);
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
  await vi.waitFor(() => expect(seen()).toHaveLength(4));
  expect(seen()).toEqual([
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
  expect(seen()).toEqual([`${LIST}?q=Summit%20Roof&limit=50&on=2026-12-15`]);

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
  const { queryClient } = await import("../api/client");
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
    `${LIST}?limit=50&on=2026-12-15`,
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
  ]);
  // Each element of a cell is a pill that holds its words and nothing
  // else.
  for (const pill of container.querySelectorAll("td .pill")) {
    expect(pill.tagName).toBe("SPAN");
    expect(pill.children).toHaveLength(0);
  }
  expect(container.querySelectorAll(".pill")).toHaveLength(9);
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
  for (const request of seen()) {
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
    expect(seen()).toEqual([`${LIST}${query}`]);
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

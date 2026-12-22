// The card of this file, test_where_the_assessments_go, which covers every test in it:
// protects=M3-4 criterion 10 and "The page": an owner reads where the assessments of their association go in the page's own words, whatever the reading came to: a wait, a failure, either 404, no budget, one year or two, with or without a closed month; reads what was billed to each of their homes from their own first day; is shown no column without its figures and no empty cell; is asked for nothing but the one reading; and leaves the page as they leave their home;
// fails_when=a sentence, a heading, a link, a column or a cell of the page is added, dropped, reworded or put elsewhere; the two 404s are taken for each other, or the association's draws a heading or a name; the row of the years is drawn for one year or marks more than the year in view; Change is drawn without a year before or So far without a closed month; a change above zero loses its `+` or a zero is an empty cell; a count of one reads "assessments" or a charge with no reserve part names the reserve fund; a home is put on the wrong side of the year's first or last day; a fiscal year that does not start in January is named by one number; the page asks anything but its one reading, asks it twice or drops `first_month`; a 401, Sign out or a visitor with no session ends anywhere but where the home sends them; the home's link names anything but its association; a name the server sent is set as HTML; or a reading that lacks a figure of a column it names is drawn;
// no_claim=requests are stubbed, with made-up values typed by the generated schema: that the server answers so is held by the server's tests. Nothing is seen of how the page looks, of its width or of paper: the test of the style sheet and the browser files hold those. The figures are the stub's: no test here says that a budget adds up.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useLocation } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { Root } from "../Root";
import { json, noContent, renderAt, stubFetch } from "../test/helpers";
import type { PortalMe, PortalUnit, PortalUnits } from "./client";
import { PORTAL_DATA_KEY, PORTAL_SESSION_KEY } from "./session";
import { FAILED, LOADING } from "./texts";

type Dues = components["schemas"]["PortalDuesOut"];
type YearRef = components["schemas"]["PortalDuesYearRef"];
type Through = components["schemas"]["PortalDuesThroughOut"];
type Fund = components["schemas"]["PortalDuesFundOut"];
type Line = components["schemas"]["PortalDuesLineOut"];
type Figures = components["schemas"]["PortalDuesFiguresOut"];
type Home = components["schemas"]["PortalDuesHomeOut"];
type Charges = components["schemas"]["PortalDuesChargesOut"];
type Association = components["schemas"]["PortalAssociationRef"];

type Answer = (request: Request) => Response | Promise<Response>;

// What the browser remembers is each test's own.
beforeEach(() => {
  window.localStorage.clear();
});

// The made-up owner and company of the portal's tests, written here again.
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

// Made up, and long enough for the server's rules, which a stub stands for.
const PASSWORD = "made-up-pass-for-test";

// The address of the pages in these tests, made up.
const ORIGIN = "https://homes.example.com";
// The sign-in page of the owner's company, and the page for a browser that
// remembers no company.
const SIGN_IN = `/portal/signin/${OWNER.company.id}`;
const NO_COMPANY = "/portal/signin";
const NO_ADDRESS = "Use the sign-in address your management company gave you.";
const REMEMBERED = "portal.company";

const ASSOCIATION: Association = {
  id: "01960000-0000-7000-8000-0000000000a1",
  name: "Alder Association 1",
};
const OTHER_ASSOCIATION: Association = {
  id: "01960000-0000-7000-8000-0000000000a2",
  name: "Alder Association 2",
};

// The owner's home, and the page of an association.
const HOMES = "/portal";
function pageOf(association: Association): string {
  return `/portal/associations/${association.id}/assessments`;
}
const PAGE = pageOf(ASSOCIATION);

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
const LOGIN = "POST /api/portal/login";
const LOGOUT = "POST /api/portal/logout";
function readingOf(association: Association): string {
  return `GET /api/portal/associations/${association.id}/assessments`;
}
const READING = readingOf(ASSOCIATION);

// The page's words, as the spec writes them.
const TITLE = "Where the assessments go";
const BACK = "Back to your homes";
const LATEST = "The latest budget";
const NOT_AVAILABLE = "This page is not available.";
const NO_YEAR = "No budget is on record for that year.";
const NO_BUDGET = "No budget is on record for this association.";
const LAST_LINE =
  "These are the association's adopted budgets and its books as the management company keeps them. This page states figures and gives no advice.";
// The home's two texts, as the tests of the home write them.
const WAIT = "Loading…";
const NOT_LOADED = "Could not load. Reload the page to try again.";
// The header's three parts.
const HEADER = ["Alder Management", "Casey Morgan", "Sign out"];
// What the home says to a person who owns nothing today.
const NO_HOME = "No home is linked to this login.";

// --- What a reading holds, made up ------------------------------------------

const Y2024: YearRef = { first_month: "2024-01", last_month: "2024-12" };
const Y2025: YearRef = { first_month: "2025-01", last_month: "2025-12" };
// A fiscal year that starts in July, and the one before it.
const FY2024: YearRef = { first_month: "2024-07", last_month: "2025-06" };
const FY2025: YearRef = { first_month: "2025-07", last_month: "2026-06" };

const MARCH: Through = {
  label: "2025-03",
  first_day: "2025-03-01",
  last_day: "2025-03-31",
};

/** A line's or a total's four figures, in cents: the year's budget, the
 * year before's, the change, and what the books hold so far. */
function figures(
  budget: number,
  before: number | null,
  change: number | null,
  soFar: number | null,
): Figures {
  return {
    budget_cents: budget,
    previous_budget_cents: before,
    change_cents: change,
    so_far_cents: soFar,
  };
}

function line(
  code: string,
  name: string,
  ...four: Parameters<typeof figures>
): Line {
  return { code, name, ...figures(...four) };
}

// Two funds with every figure a reading can hold. Among the lines: a change
// above zero, one below, one of zero, a budget of zero, nothing so far, and
// a figure so far that is below zero. The names of a table do not stand in
// the order of the alphabet, and each total is the sum of its lines.
const FUNDS: Fund[] = [
  {
    code: "F-OP",
    name: "Operating fund",
    comes_in: [line("4000", "Assessments", 4164000, 4044000, 120000, 1041000)],
    comes_in_total: figures(4164000, 4044000, 120000, 1041000),
    pays_for: [
      line("6100", "Landscaping", 1200000, 1230000, -30000, 300000),
      line("6200", "Insurance", 600000, 600000, 0, 0),
      line("6300", "Bank fees", 0, 12000, -12000, -2500),
    ],
    pays_for_total: figures(1800000, 1842000, -42000, 297500),
  },
  {
    code: "F-RS",
    name: "Reserve fund",
    comes_in: [
      line("4500", "Reserve assessments", 720000, 720000, 0, 180000),
      line("4600", "Interest income", 6000, 4800, 1200, 1512),
    ],
    comes_in_total: figures(726000, 724800, 1200, 181512),
    pays_for: [line("7100", "Roof replacement", 500000, 0, 500000, 0)],
    pays_for_total: figures(500000, 0, 500000, 0),
  },
];

// Every code of FUNDS: none of them is a part of an amount, a year or an id
// these tests use, so that a code the page drew would be found.
const CODES = [
  "F-OP",
  "F-RS",
  "4000",
  "6100",
  "6200",
  "6300",
  "4500",
  "4600",
  "7100",
];

type Drawn = { fund: string; tables: { caption: string; rows: string[][] }[] };

// What the tables say of FUNDS with every column drawn, without their header
// rows: a row is its name, the year's budget, the year before's, the change
// and what the books hold so far. A change above zero has `+` before it, a
// figure below zero a hyphen, and a zero is "0.00".
const DRAWN: Drawn[] = [
  {
    fund: "Operating fund",
    tables: [
      {
        caption: "What comes in",
        rows: [
          ["Assessments", "41,640.00", "40,440.00", "+1,200.00", "10,410.00"],
          ["Total", "41,640.00", "40,440.00", "+1,200.00", "10,410.00"],
        ],
      },
      {
        caption: "What it pays for",
        rows: [
          ["Landscaping", "12,000.00", "12,300.00", "-300.00", "3,000.00"],
          ["Insurance", "6,000.00", "6,000.00", "0.00", "0.00"],
          ["Bank fees", "0.00", "120.00", "-120.00", "-25.00"],
          ["Total", "18,000.00", "18,420.00", "-420.00", "2,975.00"],
        ],
      },
    ],
  },
  {
    fund: "Reserve fund",
    tables: [
      {
        caption: "What comes in",
        rows: [
          ["Reserve assessments", "7,200.00", "7,200.00", "0.00", "1,800.00"],
          ["Interest income", "60.00", "48.00", "+12.00", "15.12"],
          ["Total", "7,260.00", "7,248.00", "+12.00", "1,815.12"],
        ],
      },
      {
        caption: "What it pays for",
        rows: [
          ["Roof replacement", "5,000.00", "0.00", "+5,000.00", "0.00"],
          ["Total", "5,000.00", "0.00", "+5,000.00", "0.00"],
        ],
      },
    ],
  },
];

/** DRAWN under a header row, with the columns at `places` of a row: the
 * name at 0, the year's budget at 1, the year before's at 2, the change at
 * 3 and what the books hold so far at 4. */
function drawnWith(header: string[], places: number[]): Drawn[] {
  return DRAWN.map(({ fund, tables }) => ({
    fund,
    tables: tables.map(({ caption, rows }) => ({
      caption,
      rows: [
        header,
        ...rows.map((row) => places.map((place) => row[place] ?? "")),
      ],
    })),
  }));
}

/** The text the funds of a page come to: each fund's name, and each of its
 * tables' caption and cells. */
function textOf(funds: Drawn[]): string[] {
  return funds.flatMap(({ fund, tables }) => [
    fund,
    ...tables.flatMap(({ caption, rows }) => [caption, ...rows.flat()]),
  ]);
}

/** `funds` with the figures of the columns a reading has, and null in the
 * place of the others: those of a year before, and what the books hold. */
function fundsWith(
  funds: Fund[],
  columns: { before: boolean; closed: boolean },
): Fund[] {
  const cut = <Row extends Figures>(row: Row): Row => ({
    ...row,
    previous_budget_cents: columns.before ? row.previous_budget_cents : null,
    change_cents: columns.before ? row.change_cents : null,
    so_far_cents: columns.closed ? row.so_far_cents : null,
  });
  return funds.map((fund) => ({
    ...fund,
    comes_in: fund.comes_in.map(cut),
    comes_in_total: cut(fund.comes_in_total),
    pays_for: fund.pays_for.map(cut),
    pays_for_total: cut(fund.pays_for_total),
  }));
}

/** Charges of one amount and one reserve part, in cents. */
function group(count: number, amount: number, reserve: number): Charges {
  return { count, amount_cents: amount, reserve_cents: reserve };
}

/** A home of the owner's, named by its number, with the first day of the
 * ownership that reaches today and what was billed to it for the year. */
function home(number: number, ownedSince: string, charges: Charges[]): Home {
  return {
    unit: {
      id: `01960000-0000-7000-8000-000000000${number}`,
      label: `${number}`,
    },
    owned_since: ownedSince,
    charges,
  };
}

/**
 * A reading with a year in view: 2025 as the association's one year, with
 * no month closed and no home, but for what a test gives it. The figures of
 * a year before and of a closed month are sent exactly where the reading
 * names the one or the other.
 */
function reading(
  given: {
    association?: Association;
    years?: YearRef[];
    year?: YearRef;
    adoptedOn?: string;
    previous?: YearRef | null;
    through?: Through | null;
    funds?: Fund[];
    homes?: Home[];
  } = {},
): Dues {
  const year = given.year ?? Y2025;
  const previous = given.previous ?? null;
  const through = given.through ?? null;
  return {
    association: given.association ?? ASSOCIATION,
    years: given.years ?? [year],
    year: {
      ...year,
      adopted_on: given.adoptedOn ?? "2025-01-01",
      previous:
        previous === null ? null : { first_month: previous.first_month },
      through,
      funds: fundsWith(given.funds ?? FUNDS, {
        before: previous !== null,
        closed: through !== null,
      }),
    },
    homes: given.homes ?? [],
  };
}

/** Answers a reading as the server does: 200, with what a test wrote. */
function read(dues: Dues): Answer {
  return () => json(200, dues);
}

// --- Drawing the page ---------------------------------------------------------

/**
 * Replaces window.location as the tests of the portal do, with an origin
 * beside the path, which the home reads to write a whole address. Returns
 * the spy that stands in for window.location.assign: the staff client calls
 * it to go to the staff sign-in page, and no page of the portal ever may.
 */
function stubLocation(pathname: string) {
  const assign = vi.fn();
  vi.stubGlobal("location", { pathname, assign, origin: ORIGIN });
  return assign;
}

/** Shows the address the router is at, so that a test can read it. */
function Where() {
  const { pathname, search, hash } = useLocation();
  return <output data-testid="where">{`${pathname}${search}${hash}`}</output>;
}

function where(): string {
  return screen.getByTestId("where").textContent ?? "";
}

/** The whole web app, as main.tsx mounts it, at an address: the page is
 * drawn through its route. */
function renderRoot(path: string) {
  return renderAt(
    path,
    <>
      <Root />
      <Where />
    </>,
  );
}

/**
 * Draws the app at the page's address, with `search` after it, for the
 * signed-in owner: the two requests the portal starts with are answered,
 * and the reading by `answer`.
 */
function openPage(
  answer: Answer,
  search = "",
  routes: Record<string, Answer> = {},
) {
  const assign = stubLocation(PAGE);
  const stub = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [READING]: answer,
    ...routes,
  });
  const view = renderRoot(`${PAGE}${search}`);
  return { ...stub, assign, view };
}

/** `main`, once it holds the page's heading: the reading has arrived. */
async function drawn(): Promise<HTMLElement> {
  const main = await screen.findByRole("main");
  await within(main).findByRole("heading", { name: TITLE, level: 1 });
  return main;
}

/** Long enough for a request that was going to be made to have been made. */
function settled(): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, 25);
  });
}

/** The text of every paragraph of `main`, in the page's order. */
function paragraphs(main: HTMLElement): string[] {
  return Array.from(main.querySelectorAll("p")).map(
    (paragraph) => paragraph.textContent ?? "",
  );
}

/** The links of `main`, each with its words and its address. */
function links(main: HTMLElement): [string, string | null][] {
  return within(main)
    .queryAllByRole("link")
    .map((link) => [link.textContent ?? "", link.getAttribute("href")]);
}

/** The links of the `nav` named Year: each with its words, its address and
 * what its `aria-current` says. */
function yearLinks(
  main: HTMLElement,
): [string, string | null, string | null][] {
  const nav = within(main).getByRole("navigation", { name: "Year" });
  return within(nav)
    .getAllByRole("link")
    .map((link) => [
      link.textContent ?? "",
      link.getAttribute("href"),
      link.getAttribute("aria-current"),
    ]);
}

/** The cells of a row, each as its text. */
function cellsOf(row: Element): string[] {
  return Array.from(row.children).map((cell) => cell.textContent ?? "");
}

/** The header row of every table of `main`, cell by cell. */
function headerRows(main: HTMLElement): string[][] {
  return within(main)
    .getAllByRole("table")
    .map((table) =>
      within(table)
        .getAllByRole("columnheader")
        .map((cell) => cell.textContent ?? ""),
    );
}

/** What `main` holds of the funds: each fund's heading and, in its section,
 * its tables by their captions, row by row and cell by cell. */
function fundsOf(main: HTMLElement): Drawn[] {
  return within(main)
    .queryAllByRole("heading", { level: 2 })
    .map((heading) => {
      const section = heading.closest("section");
      if (!section) {
        throw new Error(`no section for ${heading.textContent}`);
      }
      return {
        fund: heading.textContent ?? "",
        tables: within(section)
          .getAllByRole("table")
          .map((table) => ({
            caption: table.querySelector("caption")?.textContent ?? "",
            rows: within(table).getAllByRole("row").map(cellsOf),
          })),
      };
    });
}

/** The rows of every table of `main` whose first cell is `name`. */
function rowsNamed(main: HTMLElement, name: string): string[][] {
  return Array.from(main.querySelectorAll("tr"))
    .map(cellsOf)
    .filter((row) => row[0] === name);
}

/** No cell of a column that is drawn is empty: every `td` of every table of
 * `main` holds something, and every row has a cell for each column of its
 * table's header. */
function expectEveryCellFilled(main: HTMLElement) {
  const cells = Array.from(main.querySelectorAll("td"));
  expect(cells.length).toBeGreaterThan(0);
  for (const cell of cells) {
    expect(
      (cell.textContent ?? "").trim(),
      `a cell of the row ${cell.parentElement?.textContent}`,
    ).not.toBe("");
  }
  for (const table of main.querySelectorAll("table")) {
    const columns = table.querySelectorAll("thead th").length;
    for (const row of table.querySelectorAll("tbody tr, tfoot tr")) {
      expect(row.children.length, row.textContent ?? "").toBe(columns);
    }
  }
}

/** The item of a list at a place, which a test says is there. */
function at<Item>(items: Item[], place: number): Item {
  const item = items[place];
  if (item === undefined) {
    throw new Error(`nothing at place ${place}`);
  }
  return item;
}

// --- The states of the reading (criterion 10) ---------------------------------

// Criterion 10, a wait: while the reading is on its way the page shows the
// home's own text for a wait, under the header, and nothing else.
test("criterion 10, a wait: the home's text for a wait stands in the place of the page until the reading arrives", async () => {
  // The two texts are the home's: the file both pages take them from holds
  // the words the tests of the home write out.
  expect(LOADING).toBe(WAIT);
  expect(FAILED).toBe(NOT_LOADED);

  let answer: ((response: Response) => void) | undefined;
  openPage(
    () =>
      new Promise<Response>((resolve) => {
        answer = resolve;
      }),
  );
  // Signed in, and the reading is still on its way.
  expect(await screen.findByText("Casey Morgan")).toBeTruthy();
  await vi.waitFor(() => expect(answer).toBeDefined());
  const main = screen.getByRole("main");
  expect(main.textContent).toBe(WAIT);
  expect(within(main).queryByRole("alert")).toBeNull();
  expect(within(main).queryAllByRole("heading")).toEqual([]);
  expect(links(main)).toEqual([]);
  expect(within(main).queryByRole("table")).toBeNull();

  // It arrives: the page, and no word of the wait.
  answer?.(json(200, reading()));
  await drawn();
  expect(screen.queryByText(WAIT)).toBeNull();
});

// Criterion 10, a failed reading: the home's own text for a failure, as an
// alert, for a 500, for the 422 of an address whose `first_month` is no
// month, and for a request that was not answered at all.
test("criterion 10, a failed reading: the home's text for a failure is an alert in the place of the page, for a 500, a 422 and no answer", async () => {
  const failures: [string, string, Answer][] = [
    ["a 500", "", () => json(500, { detail: "figure too large" })],
    [
      "a 422",
      "?first_month=2025-13",
      () =>
        json(422, {
          detail: [
            {
              type: "string_pattern_mismatch",
              loc: ["query", "first_month"],
              msg: "String should match pattern",
            },
          ],
        }),
    ],
    [
      "no answer",
      "",
      () => {
        throw new TypeError("Failed to fetch");
      },
    ],
  ];
  for (const [which, search, answer] of failures) {
    const { assign, seenAll, view } = openPage(answer, search);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent, which).toBe(NOT_LOADED);
    // It stands in `main`, alone, under the header.
    const main = screen.getByRole("main");
    expect(main.contains(alert), which).toBe(true);
    expect(main.textContent, which).toBe(NOT_LOADED);
    expect(within(main).queryAllByRole("heading"), which).toEqual([]);
    expect(links(main), which).toEqual([]);
    expect(within(main).queryByRole("table"), which).toBeNull();
    expect(
      Array.from(screen.getByRole("banner").children).map(
        (part) => part.textContent,
      ),
      which,
    ).toEqual(HEADER);
    // The owner stays where they were, and the reading is not asked again.
    await settled();
    expect(where(), which).toBe(`${PAGE}${search}`);
    expect(seenAll(), which).toEqual([CSRF, ME, `${READING}${search}`]);
    expect(assign, which).not.toHaveBeenCalled();
    view.unmount();
    queryClient.clear();
  }
});

// "The page": the 404 of an association shows "This page is not available."
// and the link Back to your homes, and nothing else: no heading and no
// name. It is the one 404 whatever year the address names.
test("the 404 of an association says that the page is not available and links back to the homes, with no heading and no name", async () => {
  const notOwned = () => json(404, { detail: "not found" });
  const noHome: PortalUnits = { as_of: "2025-02-28", items: [] };
  for (const search of ["", "?first_month=2031-01"]) {
    const { seenAll, view } = openPage(notOwned, search, {
      [UNITS]: () => json(200, noHome),
    });
    const main = await screen.findByRole("main");
    await within(main).findByText(NOT_AVAILABLE);
    expect(main.textContent, search).toBe(`${NOT_AVAILABLE}${BACK}`);
    expect(paragraphs(main), search).toEqual([NOT_AVAILABLE, BACK]);
    expect(within(main).queryAllByRole("heading"), search).toEqual([]);
    expect(links(main), search).toEqual([[BACK, HOMES]]);
    // It is no failure: nothing is an alert, and nothing was asked twice.
    expect(screen.queryByRole("alert"), search).toBeNull();
    expect(within(main).queryByRole("navigation"), search).toBeNull();
    expect(within(main).queryByRole("table"), search).toBeNull();
    await settled();
    expect(seenAll(), search).toEqual([CSRF, ME, `${READING}${search}`]);

    // The link leads to the owner's home.
    await userEvent.click(within(main).getByRole("link", { name: BACK }));
    expect(await screen.findByText(NO_HOME), search).toBeTruthy();
    expect(where(), search).toBe(HOMES);
    view.unmount();
    queryClient.clear();
  }
});

// "The page": the 404 of a year shows "No budget is on record for that
// year.", the link The latest budget, which leads to the page with no year
// named, and Back to your homes, and nothing else.
test("the 404 of a year says that no budget is on record for that year, and The latest budget asks the reading with no year named", async () => {
  const { calls, seenAll } = openPage(
    (request) =>
      new URL(request.url).searchParams.has("first_month")
        ? json(404, { detail: "No budget of that year" })
        : json(200, reading()),
    "?first_month=2031-01",
  );
  const main = await screen.findByRole("main");
  await within(main).findByText(NO_YEAR);
  expect(main.textContent).toBe(`${NO_YEAR}${LATEST}${BACK}`);
  expect(paragraphs(main)).toEqual([NO_YEAR, LATEST, BACK]);
  expect(within(main).queryAllByRole("heading")).toEqual([]);
  expect(links(main)).toEqual([
    [LATEST, PAGE],
    [BACK, HOMES],
  ]);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(within(main).queryByRole("navigation")).toBeNull();
  expect(within(main).queryByRole("table")).toBeNull();
  await settled();
  expect(seenAll()).toEqual([CSRF, ME, `${READING}?first_month=2031-01`]);

  // Followed, the link leads to the page with no year in its address, and
  // the reading is asked once more, with no `first_month`.
  await userEvent.click(within(main).getByRole("link", { name: LATEST }));
  await drawn();
  expect(where()).toBe(PAGE);
  await settled();
  expect(seenAll()).toEqual([
    CSRF,
    ME,
    `${READING}?first_month=2031-01`,
    READING,
  ]);
  const last = calls.at(-1);
  expect(new URL(last?.url ?? "").searchParams.has("first_month")).toBe(false);
  expect(new URL(last?.url ?? "").search).toBe("");
  expect(screen.queryByText(NO_YEAR)).toBeNull();
});

// Criterion 10, no budget: the heading, the association's name, the link
// back, "No budget is on record for this association." and nothing below.
test("criterion 10, no budget: the heading, the association's name, the link back and the one sentence, and nothing below it", async () => {
  const none: Dues = {
    association: ASSOCIATION,
    years: [],
    year: null,
    homes: [],
  };
  openPage(read(none));
  const main = await drawn();
  expect(main.textContent).toBe(
    [TITLE, ASSOCIATION.name, BACK, NO_BUDGET].join(""),
  );
  expect(
    within(main)
      .getAllByRole("heading")
      .map((heading) => [heading.tagName, heading.textContent]),
  ).toEqual([["H1", TITLE]]);
  expect(paragraphs(main)).toEqual([ASSOCIATION.name, BACK, NO_BUDGET]);
  expect(links(main)).toEqual([[BACK, HOMES]]);
  expect(main.lastElementChild?.textContent).toBe(NO_BUDGET);
  expect(within(main).queryByRole("navigation")).toBeNull();
  expect(within(main).queryByRole("table")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});

// Criterion 10, one year with nothing closed: no `nav` of the years, the
// sentence that no month is closed, and the two columns Account and Budget.
test("criterion 10, one year with nothing closed: no nav of the years, no column So far, and each table's header is Account and Budget 2025", async () => {
  openPage(
    read(
      reading({
        adoptedOn: "2025-01-01",
        homes: [home(114, "2019-06-15", [group(2, 34700, 6000)])],
      }),
    ),
  );
  const main = await drawn();
  // One year: nothing to choose between, so no `nav` at all.
  expect(within(main).queryByRole("navigation")).toBeNull();
  expect(links(main)).toEqual([[BACK, HOMES]]);
  const said = [
    ASSOCIATION.name,
    BACK,
    "Budget for 2025, adopted on Jan 1, 2025. Amounts in US dollars.",
    "No month of 2025 is closed yet, so no column So far is shown.",
    "Billed to home 114 for 2025: 2 assessments of $347.00 each, $60.00 of each for the reserve fund.",
  ];
  expect(paragraphs(main)).toEqual([...said, LAST_LINE]);
  const header = ["Account", "Budget 2025"];
  expect(headerRows(main)).toEqual([header, header, header, header]);
  expect(
    within(main).queryByRole("columnheader", { name: "So far" }),
  ).toBeNull();
  const funds = drawnWith(header, [0, 1]);
  expect(fundsOf(main)).toEqual(funds);
  expectEveryCellFilled(main);
  // The whole of `main`, so that nothing stands beside what was read.
  expect(main.textContent).toBe(
    [TITLE, ...said, ...textOf(funds), LAST_LINE].join(""),
  );
});

// Criterion 10, one year with a closed month: the sentence names the month,
// and the column So far is drawn; with no year before there is no Change.
test("criterion 10, one year with a closed month: the sentence names the month, and the header is Account, Budget 2025 and So far, with no Change", async () => {
  openPage(read(reading({ through: MARCH })));
  const main = await drawn();
  expect(within(main).queryByRole("navigation")).toBeNull();
  expect(paragraphs(main)).toEqual([
    ASSOCIATION.name,
    BACK,
    "Budget for 2025, adopted on Jan 1, 2025. Amounts in US dollars.",
    "The column So far is what the books hold through March 2025, the latest closed month of 2025.",
    LAST_LINE,
  ]);
  const header = ["Account", "Budget 2025", "So far"];
  expect(headerRows(main)).toEqual([header, header, header, header]);
  expect(
    within(main).queryByRole("columnheader", { name: "Change" }),
  ).toBeNull();
  const funds = drawnWith(header, [0, 1, 4]);
  expect(fundsOf(main)).toEqual(funds);
  // Nothing so far is "0.00", and a figure below zero has a hyphen.
  expect(rowsNamed(main, "Insurance")).toEqual([
    ["Insurance", "6,000.00", "0.00"],
  ]);
  expect(rowsNamed(main, "Bank fees")).toEqual([
    ["Bank fees", "0.00", "-25.00"],
  ]);
  expectEveryCellFilled(main);
});

// Criterion 10, two years: the `nav` named Year, the year before's budget
// and the change beside the year's own, a change above zero, one below and
// one of zero, and no cell of a drawn column empty.
test("criterion 10, two years: the nav named Year marks the year in view, and each table has the year before, the change with its sign and So far", async () => {
  openPage(
    read(
      reading({
        years: [Y2024, Y2025],
        adoptedOn: "2024-11-18",
        previous: Y2024,
        through: MARCH,
        homes: [
          home(114, "2019-06-15", [
            group(9, 34700, 6000),
            group(3, 36200, 6500),
          ]),
        ],
      }),
    ),
  );
  const main = await drawn();

  // A link for each year, the oldest first; the one in view is marked and
  // the other is not; each leads to the page with its year in the address.
  expect(within(main).getAllByRole("navigation")).toHaveLength(1);
  expect(yearLinks(main)).toEqual([
    ["2024", `${PAGE}?first_month=2024-01`, null],
    ["2025", `${PAGE}?first_month=2025-01`, "page"],
  ]);

  const header = ["Account", "Budget 2025", "Budget 2024", "Change", "So far"];
  expect(headerRows(main)).toEqual([header, header, header, header]);
  // No cell of a column that is drawn is empty, on any row of any table.
  expectEveryCellFilled(main);
  // Each table whole, row by row and cell by cell, its last row Total.
  const funds = drawnWith(header, [0, 1, 2, 3, 4]);
  expect(fundsOf(main)).toEqual(funds);
  for (const { tables } of fundsOf(main)) {
    for (const { caption, rows } of tables) {
      expect(rows.at(-1)?.[0], caption).toBe("Total");
    }
  }
  // A change above zero has `+` before it, one below zero a hyphen, and
  // one of zero is "0.00".
  expect(rowsNamed(main, "Assessments")).toEqual([
    ["Assessments", "41,640.00", "40,440.00", "+1,200.00", "10,410.00"],
  ]);
  expect(rowsNamed(main, "Landscaping")).toEqual([
    ["Landscaping", "12,000.00", "12,300.00", "-300.00", "3,000.00"],
  ]);
  expect(rowsNamed(main, "Insurance")).toEqual([
    ["Insurance", "6,000.00", "6,000.00", "0.00", "0.00"],
  ]);
  // An amount of zero is "0.00", and what the books hold below zero has a
  // hyphen before it.
  expect(rowsNamed(main, "Bank fees")).toEqual([
    ["Bank fees", "0.00", "120.00", "-120.00", "-25.00"],
  ]);
  // The four totals, as the reading sent them.
  expect(rowsNamed(main, "Total")).toEqual([
    ["Total", "41,640.00", "40,440.00", "+1,200.00", "10,410.00"],
    ["Total", "18,000.00", "18,420.00", "-420.00", "2,975.00"],
    ["Total", "7,260.00", "7,248.00", "+12.00", "1,815.12"],
    ["Total", "5,000.00", "0.00", "+5,000.00", "0.00"],
  ]);

  // No code of an account or of a fund is anywhere in `main`, in its text
  // or in an attribute.
  for (const code of CODES) {
    expect(main.innerHTML, code).not.toContain(code);
  }

  // The whole of `main`, from its heading to its last line.
  expect(main.textContent).toBe(
    [
      TITLE,
      ASSOCIATION.name,
      BACK,
      "2024",
      "2025",
      "Budget for 2025, adopted on Nov 18, 2024. Amounts in US dollars.",
      "The column So far is what the books hold through March 2025, the latest closed month of 2025.",
      "Billed to home 114 for 2025: 9 assessments of $347.00 each, $60.00 of each for the reserve fund.",
      "Billed to home 114 for 2025: 3 assessments of $362.00 each, $65.00 of each for the reserve fund.",
      ...textOf(funds),
      LAST_LINE,
    ].join(""),
  );
});

// "The page", from the top: the heading and the association's name under
// it, the link back, each fund a heading with two tables in their cards,
// What comes in before What it pays for, and the last line last. The funds
// and the lines stand as the reading sends them.
test("the page stands in its order: the heading, the name under it, the link back, each fund as sent with its two tables, and the last line", async () => {
  // The reading's funds the other way round, and each table's lines too.
  const turned = [...FUNDS].reverse().map((fund) => ({
    ...fund,
    comes_in: [...fund.comes_in].reverse(),
    pays_for: [...fund.pays_for].reverse(),
  }));
  openPage(read(reading({ funds: turned })));
  const main = await drawn();

  expect(
    within(main)
      .getAllByRole("heading")
      .map((heading) => [heading.tagName, heading.textContent]),
  ).toEqual([
    ["H1", TITLE],
    ["H2", "Reserve fund"],
    ["H2", "Operating fund"],
  ]);
  // Under the heading the association's name, and under that the link.
  const title = within(main).getByRole("heading", { name: TITLE, level: 1 });
  expect(main.firstElementChild).toBe(title);
  const name = title.nextElementSibling;
  expect(name?.textContent).toBe(ASSOCIATION.name);
  expect(
    name?.nextElementSibling?.contains(
      within(main).getByRole("link", { name: BACK }),
    ),
  ).toBe(true);

  // Each fund: its two tables by their captions, in that order, with the
  // lines as they were sent and Total last.
  expect(
    fundsOf(main).map(({ fund, tables }) => [
      fund,
      ...tables.map(({ caption, rows }) => [
        caption,
        ...rows.slice(1).map((row) => row[0]),
      ]),
    ]),
  ).toEqual([
    [
      "Reserve fund",
      ["What comes in", "Interest income", "Reserve assessments", "Total"],
      ["What it pays for", "Roof replacement", "Total"],
    ],
    [
      "Operating fund",
      ["What comes in", "Assessments", "Total"],
      ["What it pays for", "Bank fees", "Insurance", "Landscaping", "Total"],
    ],
  ]);
  // Every table of `main` is one of those, is named by its caption, and
  // stands in the card every table stands in, which scrolls sideways.
  const tables = within(main).getAllByRole("table");
  expect(tables).toHaveLength(4);
  for (const table of tables) {
    expect(table.parentElement?.tagName).toBe("DIV");
    expect(table.parentElement?.className).toBe("table-card");
    expect(table.firstElementChild?.tagName).toBe("CAPTION");
  }
  expect(
    within(main).getAllByRole("table", { name: "What comes in" }),
  ).toHaveLength(2);
  expect(
    within(main).getAllByRole("table", { name: "What it pays for" }),
  ).toHaveLength(2);

  // The last line, exactly, and nothing after it.
  expect(paragraphs(main).at(-1)).toBe(LAST_LINE);
  expect(main.lastElementChild?.textContent).toBe(LAST_LINE);
});

// "The page" works no figure out: a total and a change are drawn as the
// reading sent them, also where they are no sum and no difference of what
// stands beside them, and a table with no line is its header and its total.
test("every figure is the reading's own: a total that is no sum and a change that is no difference are drawn as they were sent", async () => {
  const sent: Fund[] = [
    {
      code: "F-OP",
      name: "Operating fund",
      comes_in: [line("4000", "Assessments", 100000, 90000, 777, 5000)],
      comes_in_total: figures(123456, 654321, -999, 42),
      pays_for: [],
      pays_for_total: figures(1, 2, 3, 4),
    },
  ];
  openPage(
    read(
      reading({
        years: [Y2024, Y2025],
        previous: Y2024,
        through: MARCH,
        funds: sent,
      }),
    ),
  );
  const main = await drawn();
  const header = ["Account", "Budget 2025", "Budget 2024", "Change", "So far"];
  expect(fundsOf(main)).toEqual([
    {
      fund: "Operating fund",
      tables: [
        {
          caption: "What comes in",
          rows: [
            header,
            ["Assessments", "1,000.00", "900.00", "+7.77", "50.00"],
            ["Total", "1,234.56", "6,543.21", "-9.99", "0.42"],
          ],
        },
        {
          caption: "What it pays for",
          rows: [header, ["Total", "0.01", "0.02", "+0.03", "0.04"]],
        },
      ],
    },
  ]);
  expectEveryCellFilled(main);
});

// --- What was billed to each home (criterion 10) ------------------------------

// Criterion 10, the homes: a home with two amounts in one year, a count of
// one, a charge with no reserve part, a home with nothing billed, a home
// whose owner came inside the year, one whose owner came after it, and one
// whose owner sold it and bought it back after the year. The homes stand as
// the reading sends them, which is not the order of their numbers.
test("criterion 10, the homes: each home's sentences say what was billed, since when, or when this ownership began, in the order sent", async () => {
  openPage(
    read(
      reading({
        homes: [
          // Owned since before the year, billed two amounts in it.
          home(114, "2019-06-15", [
            group(9, 34700, 6000),
            group(3, 36200, 6500),
          ]),
          // Owned since the day before the year: a count of one.
          home(112, "2024-12-31", [group(1, 34700, 6000)]),
          // Charges with no reserve part, one of them a count of one.
          home(118, "2020-02-01", [group(2, 5000, 0), group(1, 123456, 0)]),
          // Nothing billed.
          home(113, "2018-03-01", []),
          // The owner came inside the year.
          home(115, "2025-06-01", [group(7, 34700, 6000)]),
          // The owner came after the year.
          home(116, "2026-03-03", []),
          // The owner had the home in 2025, sold it and bought it back in
          // 2026: the reading sends the first day of the ownership that
          // reaches today, and no charge of the one before it.
          home(117, "2026-08-20", []),
        ],
      }),
    ),
  );
  const main = await drawn();
  expect(paragraphs(main)).toEqual([
    ASSOCIATION.name,
    BACK,
    "Budget for 2025, adopted on Jan 1, 2025. Amounts in US dollars.",
    "No month of 2025 is closed yet, so no column So far is shown.",
    "Billed to home 114 for 2025: 9 assessments of $347.00 each, $60.00 of each for the reserve fund.",
    "Billed to home 114 for 2025: 3 assessments of $362.00 each, $65.00 of each for the reserve fund.",
    // As built: for a count of one the noun alone changes.
    "Billed to home 112 for 2025: 1 assessment of $347.00 each, $60.00 of each for the reserve fund.",
    // No reserve part: nothing is said of the reserve fund.
    "Billed to home 118 for 2025: 2 assessments of $50.00 each.",
    "Billed to home 118 for 2025: 1 assessment of $1,234.56 each.",
    "Nothing has been billed to home 113 for 2025.",
    "Billed to home 115 since Jun 1, 2025, for 2025: 7 assessments of $347.00 each, $60.00 of each for the reserve fund.",
    // After the year: when the ownership began, and no sentence of a charge.
    "Your ownership of home 116 began on Mar 3, 2026, after 2025.",
    // Bought back: when this ownership began, and not that nothing was
    // billed to the home.
    "Your ownership of home 117 began on Aug 20, 2026, after 2025.",
    LAST_LINE,
  ]);
});

// "The page", point 7, at its edges: on or before the year's first day the
// sentence has no "since"; from the day after it through the year's last
// day it has; and from the first day after the year it says when the
// ownership began.
test("the three cases of a home turn on the year's first day and on its last: Jan 1 reads for 2025, Jan 2 and Dec 31 read since, Jan 1 after reads began", async () => {
  openPage(
    read(
      reading({
        homes: [
          home(120, "2025-01-01", [group(12, 34700, 6000)]),
          home(124, "2025-01-01", []),
          home(121, "2025-01-02", [group(11, 34700, 6000)]),
          home(115, "2025-06-01", []),
          home(122, "2025-12-31", []),
          home(123, "2026-01-01", []),
        ],
      }),
    ),
  );
  const main = await drawn();
  expect(paragraphs(main).slice(4, -1)).toEqual([
    "Billed to home 120 for 2025: 12 assessments of $347.00 each, $60.00 of each for the reserve fund.",
    "Nothing has been billed to home 124 for 2025.",
    "Billed to home 121 since Jan 2, 2025, for 2025: 11 assessments of $347.00 each, $60.00 of each for the reserve fund.",
    "Nothing has been billed to home 115 since Jun 1, 2025, for 2025.",
    "Nothing has been billed to home 122 since Dec 31, 2025, for 2025.",
    "Your ownership of home 123 began on Jan 1, 2026, after 2025.",
  ]);
  expect(paragraphs(main)).toHaveLength(11);
});

// "The page": a fiscal year that does not start in January is named by its
// first and last month wherever a year is named: in the links of the years,
// in the two sentences of the year, in the headers of both budgets and in
// the homes' sentences. The three cases of a home turn on that year's own
// first and last day.
test("a fiscal year from July to June is named by its first and last month in the nav, the sentences, the headers and the homes' sentences", async () => {
  const september: Through = {
    label: "2025-09",
    first_day: "2025-09-01",
    last_day: "2025-09-30",
  };
  const given = {
    years: [FY2024, FY2025],
    year: FY2025,
    adoptedOn: "2025-06-12",
    previous: FY2024,
    homes: [
      // The day before the year, and its first day: the whole year.
      home(114, "2025-06-30", [group(3, 34700, 6000)]),
      home(120, "2025-07-01", []),
      // The day after it, a day of the year's second calendar year, and
      // the year's last day: inside the year.
      home(121, "2025-07-02", [group(2, 34700, 6000)]),
      home(125, "2026-01-15", []),
      home(122, "2026-06-30", []),
      // The first day after the year.
      home(123, "2026-07-01", []),
    ],
  };
  const { view } = openPage(read(reading({ ...given, through: september })));
  let main = await drawn();
  expect(yearLinks(main)).toEqual([
    ["July 2024 to June 2025", `${PAGE}?first_month=2024-07`, null],
    ["July 2025 to June 2026", `${PAGE}?first_month=2025-07`, "page"],
  ]);
  expect(paragraphs(main)).toEqual([
    ASSOCIATION.name,
    BACK,
    "Budget for July 2025 to June 2026, adopted on Jun 12, 2025. Amounts in US dollars.",
    "The column So far is what the books hold through September 2025, the latest closed month of July 2025 to June 2026.",
    "Billed to home 114 for July 2025 to June 2026: 3 assessments of $347.00 each, $60.00 of each for the reserve fund.",
    "Nothing has been billed to home 120 for July 2025 to June 2026.",
    "Billed to home 121 since Jul 2, 2025, for July 2025 to June 2026: 2 assessments of $347.00 each, $60.00 of each for the reserve fund.",
    "Nothing has been billed to home 125 since Jan 15, 2026, for July 2025 to June 2026.",
    "Nothing has been billed to home 122 since Jun 30, 2026, for July 2025 to June 2026.",
    "Your ownership of home 123 began on Jul 1, 2026, after July 2025 to June 2026.",
    LAST_LINE,
  ]);
  const header = [
    "Account",
    "Budget July 2025 to June 2026",
    "Budget July 2024 to June 2025",
    "Change",
    "So far",
  ];
  expect(headerRows(main)).toEqual([header, header, header, header]);
  expect(fundsOf(main)).toEqual(drawnWith(header, [0, 1, 2, 3, 4]));
  expectEveryCellFilled(main);
  view.unmount();
  queryClient.clear();

  // With no month of that year closed, the other sentence names it so too.
  openPage(read(reading(given)));
  main = await drawn();
  expect(paragraphs(main)[3]).toBe(
    "No month of July 2025 to June 2026 is closed yet, so no column So far is shown.",
  );
  const withoutSoFar = header.slice(0, 4);
  expect(headerRows(main)).toEqual([
    withoutSoFar,
    withoutSoFar,
    withoutSoFar,
    withoutSoFar,
  ]);
});

// --- What the page asks, and how it is left ("The page") ----------------------

// "The page asks its one reading and nothing else": after the two requests
// the portal starts with, one GET of the reading, with `first_month` in its
// query exactly when the address names one.
test("the page asks its one reading and nothing else, with first_month exactly when the address names one", async () => {
  const both = { years: [Y2024, Y2025] };
  const in2025 = reading({ ...both, previous: Y2024, through: MARCH });
  const in2024 = reading({ ...both, year: Y2024, adoptedOn: "2023-11-20" });
  const byYear: Answer = (request) =>
    json(
      200,
      new URL(request.url).searchParams.get("first_month") === "2024-01"
        ? in2024
        : in2025,
    );

  // No year in the address: none in the request.
  let stub = openPage(byYear);
  await drawn();
  await settled();
  expect(stub.seenAll()).toEqual([CSRF, ME, READING]);
  expect(where()).toBe(PAGE);
  stub.view.unmount();
  queryClient.clear();

  // A year in the address: the same year in the request.
  stub = openPage(byYear, "?first_month=2025-01");
  let main = await drawn();
  await settled();
  expect(stub.seenAll()).toEqual([CSRF, ME, `${READING}?first_month=2025-01`]);
  expect(yearLinks(main)).toEqual([
    ["2024", `${PAGE}?first_month=2024-01`, null],
    ["2025", `${PAGE}?first_month=2025-01`, "page"],
  ]);

  // Following a year's link asks the reading with that year, once, and the
  // mark moves to that year: the year before it has no budget, so the
  // tables have no column of one and no Change.
  await userEvent.click(
    within(within(main).getByRole("navigation", { name: "Year" })).getByRole(
      "link",
      { name: "2024" },
    ),
  );
  await vi.waitFor(() => expect(where()).toBe(`${PAGE}?first_month=2024-01`));
  await vi.waitFor(async () =>
    expect(yearLinks(await drawn())).toEqual([
      ["2024", `${PAGE}?first_month=2024-01`, "page"],
      ["2025", `${PAGE}?first_month=2025-01`, null],
    ]),
  );
  main = await drawn();
  expect(paragraphs(main).slice(2, 4)).toEqual([
    "Budget for 2024, adopted on Nov 20, 2023. Amounts in US dollars.",
    "No month of 2024 is closed yet, so no column So far is shown.",
  ]);
  const header = ["Account", "Budget 2024"];
  expect(headerRows(main)).toEqual([header, header, header, header]);
  await settled();
  expect(stub.seenAll()).toEqual([
    CSRF,
    ME,
    `${READING}?first_month=2025-01`,
    `${READING}?first_month=2024-01`,
  ]);
  expect(stub.assign).not.toHaveBeenCalled();
});

// "The page stands under the header the owner's home has": the company's
// name, the owner's name and Sign out, with nothing of what it draws
// changed; and pressing Sign out signs out and leads to the company's
// sign-in address, as it does from the home.
test("the header is the home's, and Sign out signs out and leads to the company's sign-in page with nothing left cached", async () => {
  const noHome: PortalUnits = { as_of: "2025-02-28", items: [] };
  // The header as the home draws it.
  stubLocation(HOMES);
  stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, noHome),
  });
  const atHome = renderRoot(HOMES);
  expect(await screen.findByText(NO_HOME)).toBeTruthy();
  const homes = screen.getByRole("banner").outerHTML;
  atHome.unmount();
  queryClient.clear();

  // The browser has been used to sign in to this company before.
  window.localStorage.setItem(REMEMBERED, OWNER.company.id);
  const { assign, seenAll } = openPage(read(reading()), "", {
    [LOGOUT]: () => noContent(),
  });
  await drawn();
  const header = screen.getByRole("banner");
  expect(Array.from(header.children).map((part) => part.textContent)).toEqual(
    HEADER,
  );
  expect(header.outerHTML).toBe(homes);
  // It stands above `main`, outside it.
  expect(screen.getByRole("main").contains(header)).toBe(false);
  expect(
    header.compareDocumentPosition(screen.getByRole("main")) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();

  await userEvent.click(
    within(header).getByRole("button", { name: "Sign out" }),
  );
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(where()).toBe(SIGN_IN);
  expect(screen.getByLabelText("Email")).toBeTruthy();
  expect(screen.queryByText("Casey Morgan")).toBeNull();
  expect(screen.queryByRole("heading", { name: TITLE })).toBeNull();
  expect(seenAll()).toEqual([CSRF, ME, READING, LOGOUT]);
  // The person is forgotten with everything loaded for them; the company's
  // address is not.
  expect(queryClient.getQueryData(PORTAL_SESSION_KEY)).toBeNull();
  expect(
    queryClient
      .getQueryCache()
      .getAll()
      .map((query) => query.queryKey),
  ).toEqual([PORTAL_SESSION_KEY]);
  expect(window.localStorage.getItem(REMEMBERED)).toBe(OWNER.company.id);
  expect(assign).not.toHaveBeenCalled();
});

// "A 401 leaves the page as it leaves the home": to the sign-in page of the
// company the browser remembers, or to the page that says which address to
// use, with every cached query but the session's removed, and never to the
// staff sign-in page.
test("a 401 of the reading leaves the page as it leaves the home: to the remembered company's sign-in page, with the cached queries removed", async () => {
  const remembered: [string | null, string][] = [
    [OWNER.company.id, SIGN_IN],
    [null, NO_COMPANY],
  ];
  for (const [kept, landing] of remembered) {
    window.localStorage.clear();
    if (kept !== null) {
      window.localStorage.setItem(REMEMBERED, kept);
    }
    // Something is cached beside the session: the owner's homes, and a
    // thing of no kind the portal knows.
    const noHome: PortalUnits = { as_of: "2025-02-28", items: [] };
    queryClient.setQueryData([PORTAL_DATA_KEY, "units"], noHome);
    queryClient.setQueryData(["left-by-someone"], "anything");
    const { assign, seenAll, view } = openPage(() =>
      json(401, { detail: "Unauthorized" }),
    );
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
      landing,
    ).toBeTruthy();
    expect(where(), landing).toBe(landing);
    // A form at a company's address, and the text with no form otherwise.
    expect(screen.queryByLabelText("Email") !== null, landing).toBe(
      landing === SIGN_IN,
    );
    expect(screen.queryByText(NO_ADDRESS) !== null, landing).toBe(
      landing !== SIGN_IN,
    );
    expect(screen.queryByText("Casey Morgan"), landing).toBeNull();
    expect(screen.queryByText(NOT_LOADED), landing).toBeNull();
    expect(queryClient.getQueryData(PORTAL_SESSION_KEY), landing).toBeNull();
    expect(
      queryClient
        .getQueryCache()
        .getAll()
        .map((query) => query.queryKey),
      landing,
    ).toEqual([PORTAL_SESSION_KEY]);
    // The reading was asked once, and the staff app was never turned to.
    expect(seenAll(), landing).toEqual([CSRF, ME, READING]);
    expect(assign, landing).not.toHaveBeenCalled();
    view.unmount();
    queryClient.clear();
  }
});

// "A visitor with no session is led to sign in as from any address of the
// portal, and from there to the owner's home, not back to this page."
test("a visitor with no session who opens the page's address is led to sign in, and after signing in stands on the owner's home", async () => {
  const noHome: PortalUnits = { as_of: "2025-02-28", items: [] };
  const remembered: [string | null, string][] = [
    [OWNER.company.id, SIGN_IN],
    [null, NO_COMPANY],
  ];
  for (const [kept, landing] of remembered) {
    window.localStorage.clear();
    if (kept !== null) {
      window.localStorage.setItem(REMEMBERED, kept);
    }
    const assign = stubLocation(PAGE);
    let signedIn = false;
    const { seenAll } = stubFetch({
      [CSRF]: () => noContent(),
      [ME]: () =>
        signedIn ? json(200, OWNER) : json(401, { detail: "Unauthorized" }),
      [LOGIN]: () => {
        signedIn = true;
        return json(200, OWNER);
      },
      [UNITS]: () => json(200, noHome),
      // The reading has an answer, so that a page that asked it would be
      // drawn: it is never asked.
      [READING]: read(reading()),
    });
    const view = renderRoot(`${PAGE}?first_month=2025-01`);
    expect(
      await screen.findByRole("heading", { name: "Sign in" }),
      landing,
    ).toBeTruthy();
    expect(where(), landing).toBe(landing);
    expect(screen.queryByRole("heading", { name: TITLE }), landing).toBeNull();
    await settled();
    expect(seenAll(), landing).toEqual([CSRF, ME]);

    if (landing === SIGN_IN) {
      // Signed in, the owner stands on their home and not on this page,
      // whose reading is still not asked.
      await userEvent.type(screen.getByLabelText("Email"), OWNER.email);
      await userEvent.type(screen.getByLabelText("Password"), PASSWORD);
      await userEvent.click(screen.getByRole("button", { name: "Sign in" }));
      expect(await screen.findByText(NO_HOME)).toBeTruthy();
      expect(where()).toBe(HOMES);
      expect(screen.queryByRole("heading", { name: TITLE })).toBeNull();
      await settled();
      expect(where()).toBe(HOMES);
      expect(seenAll()).toEqual([CSRF, ME, LOGIN, ...HOME_ASKS]);
    } else {
      // With no company remembered there is no form to sign in with.
      expect(screen.getByText(NO_ADDRESS)).toBeTruthy();
      expect(screen.queryByLabelText("Email")).toBeNull();
    }
    expect(assign, landing).not.toHaveBeenCalled();
    view.unmount();
    queryClient.clear();
  }
});

/** A home of the owner's, as the home's own reading sends one: with no
 * account, so that the home asks nothing more for it. */
function unitOf(number: number, association: Association): PortalUnit {
  return {
    unit: {
      id: `01960000-0000-7000-8000-0000000000b${number}`,
      label: `10${number}`,
      street: `10${number} Alder Way`,
      city: "Springfield",
      postal_code: "00000",
    },
    association,
    owned_since: "2025-01-01",
    has_ledger: false,
    balance_cents: 0,
    brought_forward_cents: 0,
  };
}

/** The two links of a home that lead to what an owner can ask. */
const ASKING = [
  ["Ask a questionYour home, your account or the rules", "/portal/ask"],
  [
    "Ask to change the outside of your homeA fence, a color, a roof, solar, planting",
    "/portal/changes",
  ],
];
const DUES_ROW = `${TITLE}Your association's budget, line by line`;

// Each home's section holds the three links of the home's page, the last
// of them Where the assessments go, to its own association's page.
test("on the owner's home each home's section holds the link to that association's page, and following it draws the page", async () => {
  stubLocation(HOMES);
  const items = [
    unitOf(1, ASSOCIATION),
    unitOf(2, OTHER_ASSOCIATION),
    unitOf(3, ASSOCIATION),
  ];
  const homes: PortalUnits = { as_of: "2025-02-28", items };
  const { seenAll } = stubFetch({
    [CSRF]: () => noContent(),
    [ME]: () => json(200, OWNER),
    [UNITS]: () => json(200, homes),
    [readingOf(OTHER_ASSOCIATION)]: read(
      reading({ association: OTHER_ASSOCIATION }),
    ),
  });
  renderRoot(HOMES);

  const sections: HTMLElement[] = [];
  for (const item of items) {
    const heading = await screen.findByRole("heading", {
      name: item.unit.street,
    });
    const section = heading.closest("section");
    if (!section) {
      throw new Error(`no section for ${item.unit.label}`);
    }
    sections.push(section);
    // The section's three links, the last to the page of the home's own association:
    // the association's id is in its address, and the home's is not.
    expect(links(section), item.unit.label).toEqual([
      ...ASKING,
      [DUES_ROW, pageOf(item.association)],
    ]);
    // The home and its association stand under the home's heading.
    expect(heading.nextElementSibling?.textContent).toBe(
      `Home ${item.unit.label} · ${item.association.name}`,
    );
  }
  // Those of each home, then the sign-in page to keep, and no other link
  // in `main`.
  expect(links(screen.getByRole("main"))).toEqual([
    ...ASKING,
    [DUES_ROW, PAGE],
    ...ASKING,
    [DUES_ROW, pageOf(OTHER_ASSOCIATION)],
    ...ASKING,
    [DUES_ROW, PAGE],
    ["Bookmark your sign-in page", `/portal/signin/${OWNER.company.id}`],
  ]);

  // Followed from the second home, it draws the page of that home's
  // association, which asks that association's reading with no year.
  await userEvent.click(
    within(at(sections, 1)).getByRole("link", { name: TITLE }),
  );
  const main = await drawn();
  expect(where()).toBe(pageOf(OTHER_ASSOCIATION));
  expect(paragraphs(main).slice(0, 2)).toEqual([OTHER_ASSOCIATION.name, BACK]);
  await settled();
  expect(seenAll()).toEqual([
    CSRF,
    ME,
    ...HOME_ASKS,
    readingOf(OTHER_ASSOCIATION),
  ]);
});

// --- What the server sends is text ("The page") -------------------------------

// "Nothing the server sends is set as HTML": an association's name, a
// fund's name, an account's name and a home's label that hold markup are
// shown as that text, and `main` holds no element of theirs.
test("a name that holds markup is shown as its text: the association's, a fund's, an account's and a home's label, and main holds no img and no b", async () => {
  const planted = '<img src=x onerror="window.planted=1">';
  const association: Association = {
    ...ASSOCIATION,
    name: `${planted}Alder <b>Association</b> 1`,
  };
  const fund = `Operating <b>fund</b>${planted}`;
  const account = `<b>Assessments</b>${planted}`;
  const label = `1<b>1</b>4${planted}`;
  const marked: Home = {
    unit: { id: "01960000-0000-7000-8000-000000000114", label },
    owned_since: "2019-06-15",
    charges: [group(2, 34700, 6000)],
  };
  openPage(
    read(
      reading({
        association,
        homes: [marked],
        funds: [
          {
            code: "F-OP",
            name: fund,
            comes_in: [line("4000", account, 4164000, null, null, null)],
            comes_in_total: figures(4164000, null, null, null),
            pays_for: [],
            pays_for_total: figures(0, null, null, null),
          },
        ],
      }),
    ),
  );
  const main = await drawn();
  // None of the markup became an element, in `main` or anywhere else.
  expect(main.querySelectorAll("img, b, script")).toHaveLength(0);
  expect(document.querySelectorAll("img, b")).toHaveLength(0);
  expect((window as { planted?: unknown }).planted).toBeUndefined();
  // Each name is drawn as the text it is, markup and all.
  expect(paragraphs(main)).toEqual([
    association.name,
    BACK,
    "Budget for 2025, adopted on Jan 1, 2025. Amounts in US dollars.",
    "No month of 2025 is closed yet, so no column So far is shown.",
    `Billed to home ${label} for 2025: 2 assessments of $347.00 each, $60.00 of each for the reserve fund.`,
    LAST_LINE,
  ]);
  const header = ["Account", "Budget 2025"];
  expect(fundsOf(main)).toEqual([
    {
      fund,
      tables: [
        {
          caption: "What comes in",
          rows: [header, [account, "41,640.00"], ["Total", "41,640.00"]],
        },
        { caption: "What it pays for", rows: [header, ["Total", "0.00"]] },
      ],
    },
  ]);
});

// --- A reading that lacks a figure (the page's own guard) ---------------------

// "No cell of a column that is drawn is empty": a reading that names a year
// before, or a closed month, and has no figure for that column on a line or
// on a total, or names a year before that its list of years does not hold,
// is shown as the text for a failure, and no table is drawn.
test("a reading that names a column and lacks a figure of it, or names a year before its years do not hold, is the failure text with no table", async () => {
  const whole = reading({
    years: [Y2024, Y2025],
    previous: Y2024,
    through: MARCH,
  });
  // The reading as it is draws its four tables.
  const { view } = openPage(read(whole));
  expect(within(await drawn()).getAllByRole("table")).toHaveLength(4);
  view.unmount();
  queryClient.clear();

  /** `whole` after a change to the funds of its year. */
  const lacking = (change: (funds: Fund[]) => void): Dues => {
    const dues = JSON.parse(JSON.stringify(whole)) as Dues;
    change(dues.year?.funds ?? []);
    return dues;
  };
  const readings: [string, Dues][] = [
    [
      "a line's budget of the year before",
      lacking((funds) => {
        at(at(funds, 0).pays_for, 1).previous_budget_cents = null;
      }),
    ],
    [
      "a line's change",
      lacking((funds) => {
        at(at(funds, 1).comes_in, 0).change_cents = null;
      }),
    ],
    [
      "a total's budget of the year before",
      lacking((funds) => {
        at(funds, 0).comes_in_total.previous_budget_cents = null;
      }),
    ],
    [
      "a total's change",
      lacking((funds) => {
        at(funds, 1).pays_for_total.change_cents = null;
      }),
    ],
    [
      "a line's figure so far",
      lacking((funds) => {
        at(at(funds, 0).pays_for, 2).so_far_cents = null;
      }),
    ],
    [
      "a total's figure so far",
      lacking((funds) => {
        at(funds, 1).comes_in_total.so_far_cents = null;
      }),
    ],
    ["a year before that the years do not hold", { ...whole, years: [Y2025] }],
  ];
  // What each reading came to, once it had arrived: the whole text of
  // `main`, and how many alerts, headings, tables and cells it holds. Every
  // reading is drawn before any is judged, so that each is seen for itself.
  const shown: [string, string, number[]][] = [];
  for (const [which, dues] of readings) {
    const stub = openPage(read(dues));
    const main = await screen.findByRole("main");
    await vi.waitFor(() => expect(main.textContent).not.toBe(WAIT));
    shown.push([
      which,
      main.textContent ?? "",
      [
        within(main).queryAllByRole("alert").length,
        within(main).queryAllByRole("heading").length,
        within(main).queryAllByRole("table").length,
        main.querySelectorAll("td").length,
      ],
    ]);
    stub.view.unmount();
    queryClient.clear();
  }
  // Each is the text for a failure, as one alert, with no heading, no
  // table and no cell.
  expect(shown).toEqual(
    readings.map(([which]) => [which, NOT_LOADED, [1, 0, 0, 0]]),
  );
});

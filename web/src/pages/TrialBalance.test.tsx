import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { csvBytes } from "../csv";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { Associations } from "./Associations";
import { trialBalanceCsv } from "./reportCsv";
import { TrialBalance } from "./TrialBalance";

// What the page handed over when "Download CSV" was pressed, in the place
// of a real file (docs/specs/b1-the-boards-monthly-list.md): no test makes
// one. `fails` makes the hand-over throw.
const handed = vi.hoisted(() => ({
  files: [] as { name: string; bytes: Uint8Array }[],
  fails: false,
}));
vi.mock("../download", () => ({
  saveFile: (name: string, bytes: Uint8Array) => {
    if (handed.fails) {
      throw new Error("the browser refused the file");
    }
    handed.files.push({ name, bytes });
  },
}));
beforeEach(() => {
  handed.files.length = 0;
  handed.fails = false;
});

type Period = components["schemas"]["PeriodOut"];
type TrialBalanceData = components["schemas"]["TrialBalanceOut"];
type Account = components["schemas"]["TrialBalanceAccountOut"];
type Group = components["schemas"]["TrialBalanceGroupOut"];
type Entry = components["schemas"]["AccountEntryOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PAGE = `/associations/${ASSOCIATION_ID}/trial-balance`;
const PERIODS_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/periods`;
const BALANCE_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/trial-balance`;

function entriesRoute(code: string): string {
  return `GET /api/associations/${ASSOCIATION_ID}/accounts/${code}/entries`;
}

function period(label: string, closed: boolean): Period {
  return {
    label,
    first_day: `${label}-01`,
    last_day: `${label}-28`,
    status: closed ? "closed" : "open",
    closed_at: closed ? "2026-12-01T17:03:11.482913Z" : null,
  };
}

// January and February are closed and March is open, so the latest closed
// month is neither the first of the list nor the last.
const PERIODS = [
  period("2025-01", true),
  period("2025-02", true),
  period("2025-03", false),
];

// One account's figures: opening debit, opening credit, debits, credits,
// closing debit, closing credit.
function account(
  code: string,
  name: string,
  type: Account["type"],
  figures: [number, number, number, number, number, number],
): Account {
  return {
    code,
    name,
    type,
    opening_debit_cents: figures[0],
    opening_credit_cents: figures[1],
    debit_cents: figures[2],
    credit_cents: figures[3],
    closing_debit_cents: figures[4],
    closing_credit_cents: figures[5],
  };
}

const GROUP_ORDER: Group["type"][] = [
  "asset",
  "liability",
  "equity",
  "revenue",
  "expense",
];

/**
 * The groups the server sends for these accounts: one for each type that
 * has an account, in the stated order, each figure the sum of that figure
 * over the accounts of the type.
 */
function groupsOf(accounts: Account[]): Group[] {
  return GROUP_ORDER.flatMap((type) => {
    const ofType = accounts.filter((item) => item.type === type);
    const sum = (figure: (item: Account) => number) =>
      ofType.reduce((total, item) => total + figure(item), 0);
    return ofType.length === 0
      ? []
      : [
          {
            type,
            debit_cents: sum((item) => item.debit_cents),
            credit_cents: sum((item) => item.credit_cents),
            closing_debit_cents: sum((item) => item.closing_debit_cents),
            closing_credit_cents: sum((item) => item.closing_credit_cents),
          },
        ];
  });
}

// A month with no opening balances: cash received against revenue in the
// operating fund, and nothing but opening cash in the reserve fund.
function firstMonth(label: string, closed: boolean): TrialBalanceData {
  const operating = [
    account("1000", "Operating cash", "asset", [0, 0, 123456, 0, 123456, 0]),
    account("2100", "Prepaid assessments", "liability", [0, 0, 0, 0, 0, 0]),
    account("4000", "Assessments", "revenue", [0, 0, 0, 123456, 0, 123456]),
  ];
  const reserve = [
    account(
      "1500",
      "Reserve cash",
      "asset",
      [0, 0, 100000000, 0, 100000000, 0],
    ),
    account(
      "3500",
      "Replacement fund balance",
      "equity",
      [0, 0, 0, 100000000, 0, 100000000],
    ),
  ];
  return {
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    period: period(label, closed),
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        accounts: operating,
        groups: groupsOf(operating),
        debit_cents: 123456,
        credit_cents: 123456,
        closing_debit_cents: 123456,
        closing_credit_cents: 123456,
      },
      {
        code: "reserve",
        name: "Reserve fund",
        accounts: reserve,
        groups: groupsOf(reserve),
        debit_cents: 100000000,
        credit_cents: 100000000,
        closing_debit_cents: 100000000,
        closing_credit_cents: 100000000,
      },
    ],
    closing_debit_cents: 100123456,
    closing_credit_cents: 100123456,
  };
}

function renderPage(path = PAGE) {
  return renderAt(
    path,
    <Routes>
      <Route
        path="/associations/:associationId/trial-balance"
        element={<TrialBalance />}
      />
    </Routes>,
  );
}

/**
 * Every row of a fund's table as the texts of its cells: a group's heading
 * row, which is one cell, its accounts, its row of subtotals, and the
 * fund's totals row last. The rows of an account's entries, which stand in
 * a table of their own inside the fund's, are not among them.
 */
function rowTexts(fundName: string): string[][] {
  const table = screen.getByRole("table", { name: fundName });
  const rows = table.querySelectorAll(
    ":scope > tbody > tr:not(.entries-row), :scope > tfoot > tr",
  );
  return Array.from(rows, (row) =>
    Array.from(row.children, (cell) => cell.textContent ?? ""),
  );
}

function monthSelect(): HTMLSelectElement {
  return screen.getByLabelText("Month") as HTMLSelectElement;
}

// While the periods, and then the trial balance, are on their way, the page
// says so.
test("shows a loading state until the periods and the trial balance arrive", async () => {
  let answerPeriods: ((response: Response) => void) | undefined;
  let answerBalance: ((response: Response) => void) | undefined;
  stubFetch({
    [PERIODS_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerPeriods = resolve;
      }),
    [BALANCE_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerBalance = resolve;
      }),
  });
  renderPage();

  expect(screen.getByText("Loading trial balance…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();

  await vi.waitFor(() => expect(answerPeriods).toBeDefined());
  answerPeriods?.(json(200, { items: PERIODS }));
  // The periods alone show nothing yet: the trial balance is still loading.
  await vi.waitFor(() => expect(answerBalance).toBeDefined());
  expect(screen.getByText("Loading trial balance…")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();

  answerBalance?.(json(200, firstMonth("2025-02", true)));
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(screen.queryByText("Loading trial balance…")).toBeNull();
});

// Without ?period= the page shows the latest closed month, with the word
// Closed and one table per fund. The association's name is the header's,
// above the tabs, which the shell's own test holds: the page has no line
// with it.
test("shows the latest closed month, marked Closed and in balance", async () => {
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, firstMonth("2025-02", true)),
  });
  renderPage();

  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-02`,
  ]);
  expect(screen.getByRole("heading", { name: "Trial balance" })).toBeTruthy();
  expect(document.querySelector("h2.association-name")).toBeNull();
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  // The month's field and its two links stand first under the title.
  expect(
    screen.getByRole("heading", { name: "Trial balance" }).nextElementSibling
      ?.className,
  ).toBe("filters");
  expect(monthSelect().value).toBe("2025-02");
  // A choice reads in words, and keeps the value it had.
  const options = within(monthSelect()).getAllByRole(
    "option",
  ) as HTMLOptionElement[];
  expect(options.map((option) => option.textContent)).toEqual([
    "January 2025",
    "February 2025",
    "March 2025",
  ]);
  expect(options.map((option) => option.value)).toEqual([
    "2025-01",
    "2025-02",
    "2025-03",
  ]);
  expect(screen.getByText("Closed")).toBeTruthy();
  expect(screen.queryByText("Open")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();

  // Code, Account, Opening, Debits, Credits, Closing debit, Closing credit.
  // A zero is an empty cell. Each group has its heading and its row of
  // subtotals, and the totals row ends each table.
  expect(
    within(screen.getByRole("table", { name: "Operating fund" }))
      .getAllByRole("columnheader")
      .map((header) => header.textContent),
  ).toEqual([
    "Code",
    "Account",
    "Opening",
    "Debits",
    "Credits",
    "Closing debit",
    "Closing credit",
  ]);
  expect(rowTexts("Operating fund")).toEqual([
    ["Assets"],
    ["1000", "Operating cash", "", "1,234.56", "", "1,234.56", ""],
    ["", "Total assets", "", "1,234.56", "", "1,234.56", ""],
    ["Liabilities"],
    ["2100", "Prepaid assessments", "", "", "", "", ""],
    ["", "Total liabilities", "", "", "", "", ""],
    ["Income"],
    ["4000", "Assessments", "", "", "1,234.56", "", "1,234.56"],
    ["", "Total income", "", "", "1,234.56", "", "1,234.56"],
    ["", "Total", "", "1,234.56", "1,234.56", "1,234.56", "1,234.56"],
  ]);
  expect(rowTexts("Reserve fund")).toEqual([
    ["Assets"],
    ["1500", "Reserve cash", "", "1,000,000.00", "", "1,000,000.00", ""],
    ["", "Total assets", "", "1,000,000.00", "", "1,000,000.00", ""],
    ["Fund balance"],
    [
      "3500",
      "Replacement fund balance",
      "",
      "",
      "1,000,000.00",
      "",
      "1,000,000.00",
    ],
    ["", "Total fund balance", "", "", "1,000,000.00", "", "1,000,000.00"],
    [
      "",
      "Total",
      "",
      "1,000,000.00",
      "1,000,000.00",
      "1,000,000.00",
      "1,000,000.00",
    ],
  ]);
  expect(screen.getAllByRole("table")).toHaveLength(2);
});

// With no month closed, the page shows the first month, marked Open.
test("shows the first month, marked Open, when none is closed", async () => {
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () =>
      json(200, {
        items: [
          period("2025-01", false),
          period("2025-02", false),
          period("2025-03", false),
        ],
      }),
    [BALANCE_ROUTE]: () => json(200, firstMonth("2025-01", false)),
  });
  renderPage();

  expect(await screen.findByText("Open")).toBeTruthy();
  expect(screen.queryByText("Closed")).toBeNull();
  expect(screen.getByText("In balance")).toBeTruthy();
  expect(monthSelect().value).toBe("2025-01");
  expect(seen()[1]).toBe(
    `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-01`,
  );
});

// Closing totals that differ are an alert that names the difference, and
// never "In balance".
test("says by how much the books are out of balance, as an alert", async () => {
  const lopsided = firstMonth("2025-02", true);
  lopsided.closing_debit_cents = 100123456;
  lopsided.closing_credit_cents = 100000000;
  stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, lopsided),
  });
  renderPage();

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Out of balance by 1,234.56");
  expect(screen.queryByText("In balance")).toBeNull();
});

// The difference is shown as a positive amount whichever side is larger.
test("names the difference when the credits are the larger side", async () => {
  const lopsided = firstMonth("2025-02", true);
  lopsided.closing_debit_cents = 100123451;
  lopsided.closing_credit_cents = 100123456;
  stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, lopsided),
  });
  renderPage();

  expect((await screen.findByRole("alert")).textContent).toBe(
    "Out of balance by 0.05",
  );
});

// An association with no ledger gets a message, and no trial balance is
// asked for.
test("says the association has no ledger when the periods answer 404", async () => {
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(404, { detail: "not found" }),
  });
  renderPage();

  expect(
    await screen.findByText("This association has no ledger yet."),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByLabelText("Month")).toBeNull();
  expect(seen()).toEqual([`GET /api/associations/${ASSOCIATION_ID}/periods`]);
});

// Choosing another month loads that month and shows its status.
test("choosing a month loads its trial balance", async () => {
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: (request) => {
      const asked = new URL(request.url).searchParams.get("period") ?? "";
      return json(200, firstMonth(asked, asked !== "2025-03"));
    },
  });
  renderPage();

  expect(await screen.findByText("Closed")).toBeTruthy();
  await userEvent.selectOptions(monthSelect(), "2025-03");

  expect(await screen.findByText("Open")).toBeTruthy();
  expect(screen.queryByText("Closed")).toBeNull();
  expect(monthSelect().value).toBe("2025-03");
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-02`,
    `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-03`,
  ]);
});

// A month that opens with balances shows each with its side, and neither a
// group's row of subtotals nor the totals row has anything under Opening.
test("shows opening balances with Dr or Cr, and none in the totals row", async () => {
  const accounts = [
    account(
      "1000",
      "Operating cash",
      "asset",
      [13000000, 0, 1000000, 0, 14000000, 0],
    ),
    account(
      "1200",
      "Assessments receivable",
      "asset",
      [0, 0, 3000000, 1000000, 2000000, 0],
    ),
    account(
      "2900",
      "Due to (from) reserve fund",
      "liability",
      [0, 600000, 0, 600000, 0, 1200000],
    ),
    account(
      "3000",
      "Operating fund balance",
      "equity",
      [0, 12400000, 0, 2400000, 0, 14800000],
    ),
  ];
  const february: TrialBalanceData = {
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    period: period("2025-02", true),
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        accounts,
        groups: groupsOf(accounts),
        debit_cents: 4000000,
        credit_cents: 4000000,
        closing_debit_cents: 16000000,
        closing_credit_cents: 16000000,
      },
    ],
    closing_debit_cents: 16000000,
    closing_credit_cents: 16000000,
  };
  stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, february),
  });
  renderPage();

  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(rowTexts("Operating fund")).toEqual([
    ["Assets"],
    [
      "1000",
      "Operating cash",
      "130,000.00 Dr",
      "10,000.00",
      "",
      "140,000.00",
      "",
    ],
    [
      "1200",
      "Assessments receivable",
      "",
      "30,000.00",
      "10,000.00",
      "20,000.00",
      "",
    ],
    ["", "Total assets", "", "40,000.00", "10,000.00", "160,000.00", ""],
    ["Liabilities"],
    [
      "2900",
      "Due to (from) reserve fund",
      "6,000.00 Cr",
      "",
      "6,000.00",
      "",
      "12,000.00",
    ],
    ["", "Total liabilities", "", "", "6,000.00", "", "12,000.00"],
    ["Fund balance"],
    [
      "3000",
      "Operating fund balance",
      "124,000.00 Cr",
      "",
      "24,000.00",
      "",
      "148,000.00",
    ],
    ["", "Total fund balance", "", "", "24,000.00", "", "148,000.00"],
    ["", "Total", "", "40,000.00", "40,000.00", "160,000.00", "160,000.00"],
  ]);
});

// ?period= picks the month when the ledger has it, and is ignored when it
// does not.
test("uses ?period= only when it names one of the ledger's months", async () => {
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: (request) => {
      const asked = new URL(request.url).searchParams.get("period") ?? "";
      return json(200, firstMonth(asked, asked !== "2025-03"));
    },
  });
  const first = renderPage(`${PAGE}?period=2025-01`);
  expect(await screen.findByText("Closed")).toBeTruthy();
  expect(monthSelect().value).toBe("2025-01");
  first.unmount();

  renderPage(`${PAGE}?period=2031-07`);
  expect(await screen.findByText("Closed")).toBeTruthy();
  expect(monthSelect().value).toBe("2025-02");
  expect(seen().filter((request) => request.includes("trial-balance"))).toEqual(
    [
      `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-01`,
      `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-02`,
    ],
  );
});

// A server error is shown as an error, never as an empty or balanced page.
test("shows the error state when a request fails", async () => {
  stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(500, { detail: "figure too large" }),
  });
  renderPage();

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("Could not load the trial balance.");
  expect(screen.queryByText("In balance")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText("This association has no ledger yet.")).toBeNull();
});

// Each row of the associations page links to that association's trial
// balance, and the app routes the link to the page.
test("each association's name links to its trial balance", async () => {
  // The name is a row's one link to a page.
  const noBooks = {
    waiting: 0,
    closed_through: null,
    open_from: null,
    operating_cash_cents: null,
    reserve_cash_cents: null,
  };
  stubFetch({
    "GET /api/work/associations": () =>
      json(200, {
        items: [
          {
            id: ASSOCIATION_ID,
            name: "Abbott Townhomes",
            kind: "townhome",
            state: "TX",
            unit_count: 84,
            ...noBooks,
          },
          {
            id: "01960000-0000-7000-8000-0000000000a2",
            name: "Baker Condominiums",
            kind: "condo",
            state: "FL",
            unit_count: 212,
            ...noBooks,
          },
        ],
      }),
  });
  renderAt("/associations", <Associations />);

  const row = (await screen.findByText("Baker Condominiums")).closest("tr");
  expect(row).not.toBeNull();
  const links = screen.getAllByRole("link");
  expect(
    links.map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Abbott Townhomes", `/associations/${ASSOCIATION_ID}/trial-balance`],
    [
      "Baker Condominiums",
      "/associations/01960000-0000-7000-8000-0000000000a2/trial-balance",
    ],
  ]);
  expect(
    within(row as HTMLElement)
      .getByRole("link", { name: "Baker Condominiums" })
      .getAttribute("href"),
  ).toBe("/associations/01960000-0000-7000-8000-0000000000a2/trial-balance");
});

test("the app shows the page at its route to a signed-in user", async () => {
  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, firstMonth("2025-02", true)),
  });
  renderAt(PAGE, <App />);

  expect(
    await screen.findByRole("heading", { name: "Trial balance" }),
  ).toBeTruthy();
  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(screen.getByText(ADMIN.email)).toBeTruthy();
  // The page has no line of links and no line with the association's
  // name: Associations is in the side navigation, the name in the header
  // above the tabs, and the page's two links lead to the months beside the
  // one shown.
  const main = screen.getByRole("main");
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(main.querySelector("h2.association-name")).toBeNull();
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => link.textContent),
  ).toEqual(["Previous month", "Next month"]);
});

// --- U2-18: groups, the month in words, and the months beside it -----------------

// A fund whose chart has an account of every type, with the figures of its
// groups written out, so that a row of subtotals can be told from a sum the
// page made itself.
function everyType(): TrialBalanceData {
  const accounts = [
    account("1000", "Operating cash", "asset", [0, 0, 500, 0, 500, 0]),
    account(
      "1200",
      "Assessments receivable",
      "asset",
      [0, 0, 300, 100, 200, 0],
    ),
    account("2000", "Accounts payable", "liability", [0, 0, 0, 400, 0, 400]),
    account(
      "2900",
      "Due to (from) reserve fund",
      "liability",
      [0, 0, 100, 0, 100, 0],
    ),
    account("3000", "Operating fund balance", "equity", [0, 0, 0, 300, 0, 300]),
    account("4000", "Assessments", "revenue", [0, 0, 0, 300, 0, 300]),
    account("6100", "Landscaping", "expense", [0, 0, 200, 0, 200, 0]),
  ];
  const group = (
    type: Group["type"],
    figures: [number, number, number, number],
  ): Group => ({
    type,
    debit_cents: figures[0],
    credit_cents: figures[1],
    closing_debit_cents: figures[2],
    closing_credit_cents: figures[3],
  });
  return {
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    period: period("2025-02", true),
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        accounts,
        groups: [
          group("asset", [800, 100, 700, 0]),
          // 2900 stands in debit and 2000 in credit: each closing column
          // has its own sum, and neither is set off against the other.
          group("liability", [100, 400, 100, 400]),
          group("equity", [0, 300, 0, 300]),
          group("revenue", [0, 300, 0, 300]),
          group("expense", [200, 0, 200, 0]),
        ],
        debit_cents: 1100,
        credit_cents: 1100,
        closing_debit_cents: 1000,
        closing_credit_cents: 1000,
      },
    ],
    closing_debit_cents: 1000,
    closing_credit_cents: 1000,
  };
}

// protects=U2-18: the accounts of a fund stand under Assets, Liabilities, Fund balance, Income and Expenses, in that order, each group ending with the subtotals the server sent, and the fund's Total last;
// fails_when=a heading or a row of subtotals is missing, misnamed or out of order, an account stands under another group, a subtotal is a figure the page worked out and not the one sent, a group's two closing figures are set off against each other, a group that was not sent is drawn, or an account's row loses its seven cells or its class;
// no_claim=answers are stubbed; one fund; the figures of a group are the server's, which its own tests hold to the accounts.
test("the accounts stand in five groups with the subtotals the server sent", async () => {
  const data = everyType();
  stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, data),
  });
  const view = renderPage();

  expect(await screen.findByText("In balance")).toBeTruthy();
  expect(rowTexts("Operating fund")).toEqual([
    ["Assets"],
    ["1000", "Operating cash", "", "5.00", "", "5.00", ""],
    ["1200", "Assessments receivable", "", "3.00", "1.00", "2.00", ""],
    ["", "Total assets", "", "8.00", "1.00", "7.00", ""],
    ["Liabilities"],
    ["2000", "Accounts payable", "", "", "4.00", "", "4.00"],
    ["2900", "Due to (from) reserve fund", "", "1.00", "", "1.00", ""],
    ["", "Total liabilities", "", "1.00", "4.00", "1.00", "4.00"],
    ["Fund balance"],
    ["3000", "Operating fund balance", "", "", "3.00", "", "3.00"],
    ["", "Total fund balance", "", "", "3.00", "", "3.00"],
    ["Income"],
    ["4000", "Assessments", "", "", "3.00", "", "3.00"],
    ["", "Total income", "", "", "3.00", "", "3.00"],
    ["Expenses"],
    ["6100", "Landscaping", "", "2.00", "", "2.00", ""],
    ["", "Total expenses", "", "2.00", "", "2.00", ""],
    ["", "Total", "", "11.00", "11.00", "10.00", "10.00"],
  ]);
  // An account's row has the class `account` and seven cells; a heading
  // row and a row of subtotals have classes of their own.
  const table = screen.getByRole("table", { name: "Operating fund" });
  const accounts = table.querySelectorAll("tbody > tr.account");
  expect(accounts).toHaveLength(7);
  for (const row of accounts) {
    expect(row.children).toHaveLength(7);
  }
  expect(table.querySelectorAll("tr.group-heading")).toHaveLength(5);
  expect(table.querySelectorAll("tr.group-total")).toHaveLength(5);
  // The table's own headings are still its seven columns.
  expect(within(table).getAllByRole("columnheader")).toHaveLength(7);
  view.unmount();
  queryClient.clear();

  // The subtotals are the figures sent, and a group that is not sent is
  // not drawn: neither its heading, its accounts nor its subtotals.
  const sent = everyType();
  const fund = sent.funds[0];
  if (!fund) {
    throw new Error("the answer has no fund");
  }
  fund.groups = fund.groups
    .filter((group) => group.type !== "expense")
    .map((group) =>
      group.type === "asset"
        ? { ...group, debit_cents: 123456, closing_credit_cents: 99 }
        : group,
    );
  stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, sent),
  });
  renderPage();
  expect(await screen.findByText("In balance")).toBeTruthy();
  const rows = rowTexts("Operating fund");
  expect(rows.filter((row) => row.length === 1)).toEqual([
    ["Assets"],
    ["Liabilities"],
    ["Fund balance"],
    ["Income"],
  ]);
  expect(rows).toContainEqual([
    "",
    "Total assets",
    "",
    "1,234.56",
    "1.00",
    "7.00",
    "0.99",
  ]);
  expect(rows.flat()).not.toContain("Expenses");
  expect(rows.flat()).not.toContain("Total expenses");
  expect(rows.flat()).not.toContain("Landscaping");
  expect(rows[rows.length - 1]?.[1]).toBe("Total");
});

// protects=U2-18: a person goes to the month before and the month after by a link, reads the month in words, and opening the page asks what it asked before;
// fails_when=a link is missing, leads to another month or another page, stands at the ledger's first month or after its last, a choice of Month is not in words or has another value, or opening the page asks anything but the periods and the month;
// no_claim=answers are stubbed; three months.
test("the months beside the one shown are a link away, and neither at its end of the ledger", async () => {
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: (request) => {
      const asked = new URL(request.url).searchParams.get("period") ?? "";
      return json(200, firstMonth(asked, asked !== "2025-03"));
    },
  });
  renderPage();

  expect(await screen.findByText("In balance")).toBeTruthy();
  // Opening the page asked for the periods and the month, and no more.
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-02`,
  ]);
  const link = (name: string) => screen.queryByRole("link", { name });
  expect(link("Previous month")?.getAttribute("href")).toBe(
    `${PAGE}?period=2025-01`,
  );
  expect(link("Next month")?.getAttribute("href")).toBe(
    `${PAGE}?period=2025-03`,
  );
  // The field stands between the two links, and the month's state after.
  const filters = monthSelect().closest(".filters");
  expect(Array.from(filters?.children ?? [], (child) => child.tagName)).toEqual(
    ["A", "LABEL", "A", "SPAN"],
  );
  expect(filters?.lastElementChild?.textContent).toBe("Closed");

  // The month after: the ledger's last, so no month follows it.
  await userEvent.click(screen.getByRole("link", { name: "Next month" }));
  expect(await screen.findByText("Open")).toBeTruthy();
  expect(monthSelect().value).toBe("2025-03");
  expect(link("Next month")).toBeNull();
  expect(link("Previous month")?.getAttribute("href")).toBe(
    `${PAGE}?period=2025-02`,
  );

  // Back twice: the ledger's first month, which no month precedes.
  await userEvent.click(screen.getByRole("link", { name: "Previous month" }));
  await vi.waitFor(() => expect(monthSelect().value).toBe("2025-02"));
  await userEvent.click(screen.getByRole("link", { name: "Previous month" }));
  await vi.waitFor(() => expect(monthSelect().value).toBe("2025-01"));
  expect(link("Previous month")).toBeNull();
  expect(link("Next month")?.getAttribute("href")).toBe(
    `${PAGE}?period=2025-02`,
  );
  // Each month was asked for as it was shown: February a second time on
  // the way back.
  expect(seen().filter((request) => request.includes("trial-balance"))).toEqual(
    [
      `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-02`,
      `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-03`,
      `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-02`,
      `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-01`,
    ],
  );
  expect(seen()).toHaveLength(5);
});

// --- U2-19: an account's entries ---------------------------------------------------

function entry(number: number, changes: Partial<Entry> = {}): Entry {
  return {
    id: `01960000-0000-7000-8000-0000000000e${number}`,
    entry_date: "2025-02-06",
    memo: `Entry ${number}`,
    unit_label: null,
    vendor_name: null,
    debit_cents: 0,
    credit_cents: 0,
    posted_by: "admin@alder.example.com",
    ...changes,
  };
}

/** The button that is an account's name. */
function nameButton(name: string): HTMLButtonElement {
  return screen.getByRole("button", { name }) as HTMLButtonElement;
}

/** The rows of an account's entries, as the texts of their cells. */
function entryRows(name: string): string[][] {
  const table = screen.getByRole("table", { name });
  const [, ...rows] = within(table).getAllByRole("row");
  return rows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
  );
}

// protects=U2-19: an account opens to the entries behind its month, each with its day in words, what it was and for which unit or vendor, its debit or its credit and who posted it, a page at a time;
// fails_when=pressing an account's name asks nothing, asks without the month or with another limit, or does not set aria-expanded; a column is missing or misnamed; a unit or a vendor is not written after the memo as stated; a zero is written out; Load more does not ask with the cursor or stays when there is no further page; pressing the name again leaves the entries shown; or a memo that holds markup is set as HTML;
// no_claim=answers are stubbed; one account of one month.
test("an account's name opens its entries of the month, a page at a time", async () => {
  const first = [
    entry(1, {
      memo: "Payment received",
      unit_label: "101",
      debit_cents: 34700,
    }),
    entry(2, {
      entry_date: "2025-02-20",
      memo: "Payment of invoice LS-1",
      vendor_name: "Evergreen Landscaping",
      credit_cents: 1250000,
      posted_by: "Invoice agent",
    }),
    entry(3, {
      entry_date: "2025-02-26",
      memo: "<b>Bank fee</b>",
      credit_cents: 500,
      posted_by: "system",
    }),
  ];
  const second = [entry(4, { entry_date: "2025-02-28", debit_cents: 100 })];
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, firstMonth("2025-02", true)),
    [entriesRoute("1000")]: (request) =>
      new URL(request.url).searchParams.get("cursor") === "after-three"
        ? json(200, { items: second, next_cursor: null })
        : json(200, { items: first, next_cursor: "after-three" }),
  });
  const { container } = renderPage();
  expect(await screen.findByText("In balance")).toBeTruthy();

  // Nothing is asked for until an account is opened.
  const name = nameButton("Operating cash");
  expect(name.getAttribute("aria-expanded")).toBe("false");
  expect(name.className).toContain("link");
  expect(seen()).toHaveLength(2);
  expect(screen.getAllByRole("table")).toHaveLength(2);

  await userEvent.click(name);
  const entries = await screen.findByRole("table", {
    name: "Entries of 1000 Operating cash",
  });
  expect(name.getAttribute("aria-expanded")).toBe("true");
  expect(seen()[2]).toBe(`${entriesRoute("1000")}?period=2025-02&limit=50`);
  // The entries stand in a row under the account that spans the table,
  // inside the fund's own card.
  const row = entries.closest("tr");
  expect(row?.className).toBe("entries-row");
  expect(row?.previousElementSibling?.textContent).toContain("Operating cash");
  expect(row?.children).toHaveLength(1);
  expect(row?.firstElementChild?.getAttribute("colspan")).toBe("7");
  expect(entries.closest(".table-card")).toBe(
    screen.getByRole("table", { name: "Operating fund" }).parentElement,
  );
  expect(
    within(entries)
      .getAllByRole("columnheader")
      .map((header) => header.textContent),
  ).toEqual(["Day", "Entry", "Debit", "Credit", "Posted by"]);
  expect(entryRows("Entries of 1000 Operating cash")).toEqual([
    [
      "Feb 6, 2025",
      "Payment received · Unit 101",
      "347.00",
      "",
      "admin@alder.example.com",
    ],
    [
      "Feb 20, 2025",
      "Payment of invoice LS-1 · Evergreen Landscaping",
      "",
      "12,500.00",
      "Invoice agent",
    ],
    ["Feb 26, 2025", "<b>Bank fee</b>", "", "5.00", "system"],
  ]);
  // What the server sends is text, never markup.
  expect(container.querySelector("b")).toBeNull();

  // Load more asks with the cursor, and goes when there is no further page.
  const card = entries.closest("td") as HTMLElement;
  await userEvent.click(
    within(card).getByRole("button", { name: "Load more" }),
  );
  await vi.waitFor(() =>
    expect(entryRows("Entries of 1000 Operating cash")).toHaveLength(4),
  );
  expect(seen()[3]).toBe(
    `${entriesRoute("1000")}?period=2025-02&limit=50&cursor=after-three`,
  );
  expect(entryRows("Entries of 1000 Operating cash")[3]).toEqual([
    "Feb 28, 2025",
    "Entry 4",
    "1.00",
    "",
    "admin@alder.example.com",
  ]);
  expect(within(card).queryByRole("button", { name: "Load more" })).toBeNull();
  // The fund's own rows are as they were, with the entries among them.
  expect(rowTexts("Operating fund")).toHaveLength(10);

  // Pressing the name again closes it.
  await userEvent.click(name);
  expect(name.getAttribute("aria-expanded")).toBe("false");
  expect(
    screen.queryByRole("table", { name: "Entries of 1000 Operating cash" }),
  ).toBeNull();
  expect(screen.getAllByRole("table")).toHaveLength(2);
});

// protects=U2-19: an account that is being read, that has no entry in the month and that could not be read each says so in its own words, several accounts are open at once, and another month closes them all;
// fails_when=one of the three states has other words or none, Try again does not ask again, opening a second account closes the first, an account stays open when another month is chosen, or its entries of the old month are shown under the new one;
// no_claim=answers are stubbed; three accounts of two funds.
test("the entries say when they load, are none or failed, and another month closes them", async () => {
  let answerCash: ((response: Response) => void) | undefined;
  let reserveAsked = 0;
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: (request) => {
      const asked = new URL(request.url).searchParams.get("period") ?? "";
      return json(200, firstMonth(asked, asked !== "2025-03"));
    },
    [entriesRoute("1000")]: () =>
      new Promise<Response>((resolve) => {
        answerCash = resolve;
      }),
    [entriesRoute("2100")]: () => json(200, { items: [], next_cursor: null }),
    [entriesRoute("1500")]: () => {
      reserveAsked += 1;
      return reserveAsked === 1
        ? json(500, { detail: "figure too large" })
        : json(200, {
            items: [entry(7, { debit_cents: 100000000 })],
            next_cursor: null,
          });
    },
  });
  renderPage();
  expect(await screen.findByText("In balance")).toBeTruthy();
  const rowUnder = (name: string) =>
    nameButton(name).closest("tr")?.nextElementSibling as HTMLElement;

  // While it loads.
  await userEvent.click(nameButton("Operating cash"));
  expect(rowUnder("Operating cash").textContent).toBe("Loading entries…");
  // With none: a second account is open beside the first.
  await userEvent.click(nameButton("Prepaid assessments"));
  await vi.waitFor(() =>
    expect(rowUnder("Prepaid assessments").textContent).toBe(
      "No entries in this month.",
    ),
  );
  expect(rowUnder("Operating cash").textContent).toBe("Loading entries…");
  // On a failure, in the other fund: an alert, and Try again asks again.
  await userEvent.click(nameButton("Reserve cash"));
  const alert = await within(rowUnder("Reserve cash")).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the entries. Try again");
  expect(
    ["Operating cash", "Prepaid assessments", "Reserve cash"].map((name) =>
      nameButton(name).getAttribute("aria-expanded"),
    ),
  ).toEqual(["true", "true", "true"]);
  expect(nameButton("Assessments").getAttribute("aria-expanded")).toBe("false");
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  expect(
    await screen.findByRole("table", { name: "Entries of 1500 Reserve cash" }),
  ).toBeTruthy();
  expect(reserveAsked).toBe(2);
  // The first account's answer comes: its entries are shown under it.
  answerCash?.(
    json(200, {
      items: [entry(1, { debit_cents: 123456 })],
      next_cursor: null,
    }),
  );
  expect(
    await screen.findByRole("table", {
      name: "Entries of 1000 Operating cash",
    }),
  ).toBeTruthy();
  expect(screen.getAllByRole("table")).toHaveLength(4);

  // Another month closes them all, and asks for no entries.
  const before = seen().length;
  await userEvent.click(screen.getByRole("link", { name: "Next month" }));
  expect(await screen.findByText("Open")).toBeTruthy();
  expect(screen.getAllByRole("table")).toHaveLength(2);
  for (const name of [
    "Operating cash",
    "Prepaid assessments",
    "Reserve cash",
  ]) {
    expect(nameButton(name).getAttribute("aria-expanded")).toBe("false");
  }
  expect(seen().slice(before)).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/trial-balance?period=2025-03`,
  ]);
  // Opened under the new month, an account asks for that month's entries.
  await userEvent.click(nameButton("Prepaid assessments"));
  await vi.waitFor(() =>
    expect(seen()[seen().length - 1]).toBe(
      `${entriesRoute("2100")}?period=2025-03&limit=50`,
    ),
  );
});

// protects=U2-19: when a further page of an account's entries could not be read, the entries already shown stay, the page says so in the place of Load more, and Try again asks for that page again;
// fails_when=the entries shown are lost, Load more stands beside the failure, or Try again asks for the first page or for nothing;
// no_claim=answers are stubbed; one account of one month, whose second page fails once.
test("a further page of entries that failed is asked for again with its cursor", async () => {
  let furtherAsked = 0;
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, firstMonth("2025-02", true)),
    [entriesRoute("1000")]: (request) => {
      if (new URL(request.url).searchParams.get("cursor") !== "after-one") {
        return json(200, {
          items: [entry(1, { debit_cents: 100 })],
          next_cursor: "after-one",
        });
      }
      furtherAsked += 1;
      return furtherAsked === 1
        ? json(500, { detail: "figure too large" })
        : json(200, {
            items: [entry(2, { credit_cents: 200 })],
            next_cursor: null,
          });
    },
  });
  renderPage();
  expect(await screen.findByText("In balance")).toBeTruthy();
  await userEvent.click(nameButton("Operating cash"));
  const entries = await screen.findByRole("table", {
    name: "Entries of 1000 Operating cash",
  });
  const card = entries.closest("td") as HTMLElement;
  await userEvent.click(
    within(card).getByRole("button", { name: "Load more" }),
  );

  // The entries shown stay, and the failure stands where Load more stood.
  const alert = await within(card).findByRole("alert");
  expect(alert.textContent).toBe("Could not load the entries. Try again");
  expect(entryRows("Entries of 1000 Operating cash")).toHaveLength(1);
  expect(within(card).queryByRole("button", { name: "Load more" })).toBeNull();

  // Try again asks for the page that failed, and for no other.
  const before = seen().length;
  await userEvent.click(
    within(alert).getByRole("button", { name: "Try again" }),
  );
  await vi.waitFor(() =>
    expect(entryRows("Entries of 1000 Operating cash")).toHaveLength(2),
  );
  expect(seen().slice(before)).toEqual([
    `${entriesRoute("1000")}?period=2025-02&limit=50&cursor=after-one`,
  ]);
  expect(within(card).queryByRole("alert")).toBeNull();
  expect(within(card).queryByRole("button", { name: "Load more" })).toBeNull();
});

// --- The table as a file (docs/specs/b1-the-boards-monthly-list.md) -------

/** The row of the button, or null where the page draws none. */
function tools(): HTMLElement | null {
  return document.querySelector("div.table-tools");
}

function downloadButton(): HTMLElement | null {
  return screen.queryByRole("button", { name: "Download CSV" });
}

// protects=B1-11: the trial balance can be taken away as a file: the button "Download CSV" stands in a row of its own, directly under the row of the month and above the first fund's table, where the page shows its tables, and nowhere else;
// fails_when=the row is a child of the row of the month, so that the month's state is no longer that row's last child, stands under a table or elsewhere, holds anything but the button, the button is no button or has another name, or the row or the button is drawn while the page loads, when a read failed or for an association with no ledger;
// no_claim=requests are stubbed; that the row is not printed is the style sheet's, held by styles.test.ts and by the browser test.
test("the button that takes the trial balance away stands in a row of its own, with the tables alone", async () => {
  // While the periods, and then the trial balance, are on their way.
  let answerPeriods: ((response: Response) => void) | undefined;
  let answerBalance: ((response: Response) => void) | undefined;
  stubFetch({
    [PERIODS_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerPeriods = resolve;
      }),
    [BALANCE_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerBalance = resolve;
      }),
  });
  let page = renderPage();
  expect(screen.getByText("Loading trial balance…")).toBeTruthy();
  expect([tools(), downloadButton()]).toEqual([null, null]);
  await vi.waitFor(() => expect(answerPeriods).toBeDefined());
  answerPeriods?.(json(200, { items: PERIODS }));
  await vi.waitFor(() => expect(answerBalance).toBeDefined());
  expect([tools(), downloadButton()]).toEqual([null, null]);

  // The tables are there: the row stands directly after the row of the
  // month, of which it is no child, and directly before the first fund's
  // card.
  answerBalance?.(json(200, firstMonth("2025-02", true)));
  expect(await screen.findByText("In balance")).toBeTruthy();
  const row = tools() as HTMLElement;
  const filters = monthSelect().closest(".filters") as HTMLElement;
  expect(row.previousElementSibling).toBe(filters);
  expect(filters.contains(row)).toBe(false);
  expect(row.nextElementSibling?.className).toBe("table-card");
  expect(row.nextElementSibling).toBe(
    screen.getByRole("table", { name: "Operating fund" }).parentElement,
  );
  expect(document.querySelectorAll("div.table-tools")).toHaveLength(1);
  const button = downloadButton() as HTMLElement;
  expect(Array.from(row.children)).toEqual([button]);
  expect([button.tagName, button.getAttribute("type")]).toEqual([
    "BUTTON",
    "button",
  ]);
  // The row of the month keeps its four children, the month's state last.
  expect(Array.from(filters.children, (child) => child.tagName)).toEqual([
    "A",
    "LABEL",
    "A",
    "SPAN",
  ]);
  expect(filters.lastElementChild?.textContent).toBe("Closed");
  page.unmount();
  queryClient.clear();

  // A read that failed, and an association with no ledger: no row.
  stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(500, { detail: "figure too large" }),
  });
  page = renderPage();
  expect((await screen.findByRole("alert")).textContent).toContain(
    "Could not load the trial balance.",
  );
  expect([tools(), downloadButton()]).toEqual([null, null]);
  page.unmount();
  queryClient.clear();
  stubFetch({ [PERIODS_ROUTE]: () => json(404, { detail: "not found" }) });
  renderPage();
  expect(
    await screen.findByText("This association has no ledger yet."),
  ).toBeTruthy();
  expect([tools(), downloadButton()]).toEqual([null, null]);
});

// protects=B1-11: a press on "Download CSV" hands over one file, made in the page from the answer the page holds for the month shown: its name says the association, the report and that month, its bytes are the writer's for the rows of that answer, and nothing is asked of the server; and where the file cannot be handed over the page says so beside the button and stays as it is;
// fails_when=a press sends a request, hands over no file or two, a name that is not the association's, `trial-balance` and the month shown, or bytes other than `csvBytes` gives the rows `trialBalanceCsv` makes of the answer shown; after another month is chosen a press hands over the first month's file; a hand-over that throws leaves the page with no word of it, says it outside the button's row or in other words, takes the tables away, or the words stay after a press that worked;
// no_claim=requests are stubbed and the hand-over is this file's own function: that a browser saves a file is held by the browser test. What the rows hold is held by reportCsv.test.tsx.
test("a press hands over the file of the month shown, and says so when it could not", async () => {
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: (request) => {
      const asked = new URL(request.url).searchParams.get("period") ?? "";
      const body = firstMonth(asked, asked !== "2025-03");
      // March holds another figure, so that its file is not February's.
      const cash = body.funds[0]?.accounts[0];
      if (asked === "2025-03" && cash !== undefined) {
        cash.debit_cents = 777;
      }
      return json(200, body);
    },
  });
  renderPage();
  expect(await screen.findByText("In balance")).toBeTruthy();

  let asked = seen().length;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files).toHaveLength(1);
  expect(handed.files[0]?.name).toBe(
    "abbott-townhomes-trial-balance-2025-02.csv",
  );
  const february = trialBalanceCsv(firstMonth("2025-02", true));
  expect(Array.from(handed.files[0]?.bytes ?? [])).toEqual(
    Array.from(csvBytes(february.columns, february.rows)),
  );
  // Three accounts, three groups and a total; two accounts, two groups and
  // a total.
  expect(february.rows).toHaveLength(7 + 5);
  expect(seen()).toHaveLength(asked);
  expect(screen.queryByRole("alert")).toBeNull();

  // Another month is chosen: a press hands over that month's file.
  await userEvent.click(screen.getByRole("link", { name: "Next month" }));
  expect(await screen.findByText("Open")).toBeTruthy();
  asked = seen().length;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files.map((file) => file.name)).toEqual([
    "abbott-townhomes-trial-balance-2025-02.csv",
    "abbott-townhomes-trial-balance-2025-03.csv",
  ]);
  const march = firstMonth("2025-03", false);
  const cash = march.funds[0]?.accounts[0];
  if (cash === undefined) {
    throw new Error("the answer has no account");
  }
  cash.debit_cents = 777;
  const marchFile = trialBalanceCsv(march);
  expect(Array.from(handed.files[1]?.bytes ?? [])).toEqual(
    Array.from(csvBytes(marchFile.columns, marchFile.rows)),
  );
  expect(Array.from(handed.files[1]?.bytes ?? [])).not.toEqual(
    Array.from(handed.files[0]?.bytes ?? []),
  );
  expect(seen()).toHaveLength(asked);

  // The hand-over throws: the page says so in the button's row, and the
  // tables stay as they are.
  const before = rowTexts("Operating fund");
  handed.fails = true;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files).toHaveLength(2);
  const alert = screen.getByRole("alert");
  expect(alert.textContent).toBe("Could not make the file.");
  expect(alert.parentElement).toBe(tools());
  expect(alert.previousElementSibling).toBe(downloadButton());
  expect(rowTexts("Operating fund")).toEqual(before);
  expect(screen.getAllByRole("table")).toHaveLength(2);
  expect(seen()).toHaveLength(asked);
  // A press that works again takes the words away.
  handed.fails = false;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files).toHaveLength(3);
  expect(screen.queryByRole("alert")).toBeNull();
});

// --- Names and records (docs/specs/n1-names-and-records.md) -----------------

// protects=N1-42, an account's entries: the column Posted by shows who posted an entry by the label the answer holds, a person's name where the server sends one, as it came, beside an agent's name and the system's word;
// fails_when=the cell holds anything but the answer's `posted_by`, as when the page looks the value up as an address or cuts a name at its space, or a name that holds markup is set as HTML;
// no_claim=the answer is stubbed: that the server sends the label and not the email is the server tests' (N1-11). The page did not change with this piece.
test("an account's entries show who posted each by the name the answer holds", async () => {
  stubFetch({
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_ROUTE]: () => json(200, firstMonth("2025-02", true)),
    [entriesRoute("1000")]: () =>
      json(200, {
        items: [
          entry(1, { debit_cents: 34700, posted_by: "Dana Whitcombe" }),
          entry(2, { credit_cents: 500, posted_by: "<b>Mei-Ling</b> Zhao" }),
          entry(3, { credit_cents: 700, posted_by: "Invoice agent" }),
          entry(4, { debit_cents: 100, posted_by: "system" }),
        ],
        next_cursor: null,
      }),
  });
  const { container } = renderPage();
  expect(await screen.findByText("In balance")).toBeTruthy();
  await userEvent.click(nameButton("Operating cash"));
  await screen.findByRole("table", { name: "Entries of 1000 Operating cash" });
  expect(
    entryRows("Entries of 1000 Operating cash").map((row) => row[4]),
  ).toEqual([
    "Dana Whitcombe",
    "<b>Mei-Ling</b> Zhao",
    "Invoice agent",
    "system",
  ]);
  expect(container.querySelector("b")).toBeNull();
});

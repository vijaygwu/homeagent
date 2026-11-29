import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import { ADMIN, json, noContent, renderAt, stubFetch } from "../test/helpers";
import { Associations } from "./Associations";
import { TrialBalance } from "./TrialBalance";

type Period = components["schemas"]["PeriodOut"];
type TrialBalanceData = components["schemas"]["TrialBalanceOut"];
type Account = components["schemas"]["TrialBalanceAccountOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PAGE = `/associations/${ASSOCIATION_ID}/trial-balance`;
const PERIODS_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/periods`;
const BALANCE_ROUTE = `GET /api/associations/${ASSOCIATION_ID}/trial-balance`;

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

// A month with no opening balances: cash received against revenue in the
// operating fund, and nothing but opening cash in the reserve fund.
function firstMonth(label: string, closed: boolean): TrialBalanceData {
  return {
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    period: period(label, closed),
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        accounts: [
          account(
            "1000",
            "Operating cash",
            "asset",
            [0, 0, 123456, 0, 123456, 0],
          ),
          account(
            "2100",
            "Prepaid assessments",
            "liability",
            [0, 0, 0, 0, 0, 0],
          ),
          account(
            "4000",
            "Assessments",
            "revenue",
            [0, 0, 0, 123456, 0, 123456],
          ),
        ],
        debit_cents: 123456,
        credit_cents: 123456,
        closing_debit_cents: 123456,
        closing_credit_cents: 123456,
      },
      {
        code: "reserve",
        name: "Reserve fund",
        accounts: [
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
        ],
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

/** Every row of a fund's table as the texts of its cells, the totals row last. */
function rowTexts(fundName: string): string[][] {
  const table = screen.getByRole("table", { name: fundName });
  const [, ...rows] = within(table).getAllByRole("row");
  return rows.map((row) =>
    within(row)
      .getAllByRole("cell")
      .map((cell) => cell.textContent ?? ""),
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

// Without ?period= the page shows the latest closed month, with the
// association's name, the word Closed and one table per fund.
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
  expect(
    screen.getByRole("heading", { name: "Abbott Townhomes" }),
  ).toBeTruthy();
  expect(monthSelect().value).toBe("2025-02");
  expect(
    within(monthSelect())
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual(["2025-01", "2025-02", "2025-03"]);
  expect(screen.getByText("Closed")).toBeTruthy();
  expect(screen.queryByText("Open")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();

  // Code, Account, Opening, Debits, Credits, Closing debit, Closing credit.
  // A zero is an empty cell. The totals row ends each table.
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
    ["1000", "Operating cash", "", "1,234.56", "", "1,234.56", ""],
    ["2100", "Prepaid assessments", "", "", "", "", ""],
    ["4000", "Assessments", "", "", "1,234.56", "", "1,234.56"],
    ["", "Total", "", "1,234.56", "1,234.56", "1,234.56", "1,234.56"],
  ]);
  expect(rowTexts("Reserve fund")).toEqual([
    ["1500", "Reserve cash", "", "1,000,000.00", "", "1,000,000.00", ""],
    [
      "3500",
      "Replacement fund balance",
      "",
      "",
      "1,000,000.00",
      "",
      "1,000,000.00",
    ],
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

// A month that opens with balances shows each with its side, and the totals
// row has nothing under Opening.
test("shows opening balances with Dr or Cr, and none in the totals row", async () => {
  const february: TrialBalanceData = {
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    period: period("2025-02", true),
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        accounts: [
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
        ],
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
    [
      "2900",
      "Due to (from) reserve fund",
      "6,000.00 Cr",
      "",
      "6,000.00",
      "",
      "12,000.00",
    ],
    [
      "3000",
      "Operating fund balance",
      "124,000.00 Cr",
      "",
      "24,000.00",
      "",
      "148,000.00",
    ],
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
  expect(
    within(screen.getByRole("main"))
      .getByRole("link", { name: "Associations" })
      .getAttribute("href"),
  ).toBe("/associations");
});

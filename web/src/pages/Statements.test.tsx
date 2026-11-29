import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation } from "react-router";
import { expect, test, vi } from "vitest";
import { App } from "../App";
import type { components } from "../api/schema";
import {
  ADMIN,
  associationRow,
  json,
  noContent,
  renderAt,
  stubFetch,
} from "../test/helpers";
import { Associations } from "./Associations";
import { chooseView, Statements } from "./Statements";

type Period = components["schemas"]["PeriodOut"];
type BalanceSheetData = components["schemas"]["BalanceSheetOut"];
type IncomeStatementData = components["schemas"]["IncomeStatementOut"];
type IncomeFigures = components["schemas"]["IncomeFiguresOut"];
type ReceivablesData = components["schemas"]["ReceivablesAgingOut"];
type PayablesData = components["schemas"]["PayablesAgingOut"];

const ASSOCIATION_ID = "01960000-0000-7000-8000-0000000000a1";
const PAGE = `/associations/${ASSOCIATION_ID}/statements`;
const BASE = `GET /api/associations/${ASSOCIATION_ID}`;
const PERIODS_ROUTE = `${BASE}/periods`;
const BALANCE_SHEET_ROUTE = `${BASE}/balance-sheet`;
const INCOME_ROUTE = `${BASE}/income-statement`;
const RECEIVABLES_ROUTE = `${BASE}/receivables-aging`;
const PAYABLES_ROUTE = `${BASE}/payables-aging`;
const ASSOCIATION = { id: ASSOCIATION_ID, name: "Abbott Townhomes" };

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
const FISCAL_YEAR = { first_month: "2025-01", last_month: "2025-12" };

// A balance sheet in balance, unless a test names another total of
// liabilities and fund balance for the operating fund. The operating fund
// has a prepaid account at zero; the reserve fund has no cash, results of
// earlier years, a loss for the year and a fund balance below zero.
function balanceSheet(
  label = "2025-02",
  operatingLiabilitiesAndFundBalance = 15850000,
): BalanceSheetData {
  return {
    association: ASSOCIATION,
    period: period(label, label !== "2025-03"),
    fiscal_year: FISCAL_YEAR,
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        assets: [
          { code: "1000", name: "Operating cash", amount_cents: 13850000 },
          {
            code: "1200",
            name: "Assessments receivable",
            amount_cents: 2000000,
          },
        ],
        total_assets_cents: 15850000,
        liabilities: [
          { code: "2000", name: "Accounts payable", amount_cents: 520000 },
          { code: "2100", name: "Prepaid assessments", amount_cents: 0 },
          {
            code: "2900",
            name: "Due to (from) reserve fund",
            amount_cents: 1200000,
          },
        ],
        total_liabilities_cents: 1720000,
        fund_balance: {
          accounts: [
            {
              code: "3000",
              name: "Operating fund balance",
              amount_cents: 10000000,
            },
          ],
          prior_years_net_cents: 0,
          net_income_ytd_cents: 4130000,
          end_cents: 14130000,
        },
        total_liabilities_and_fund_balance_cents:
          operatingLiabilitiesAndFundBalance,
      },
      {
        code: "reserve",
        name: "Reserve fund",
        assets: [
          { code: "1500", name: "Reserve cash", amount_cents: 0 },
          {
            code: "1900",
            name: "Due from (to) operating fund",
            amount_cents: 1200000,
          },
        ],
        total_assets_cents: 1200000,
        liabilities: [
          {
            code: "2500",
            name: "Accounts payable, reserve",
            amount_cents: 1450000,
          },
        ],
        total_liabilities_cents: 1450000,
        fund_balance: {
          accounts: [
            {
              code: "3500",
              name: "Replacement fund balance",
              amount_cents: 0,
            },
          ],
          prior_years_net_cents: 100000,
          net_income_ytd_cents: -350000,
          end_cents: -250000,
        },
        total_liabilities_and_fund_balance_cents: 1200000,
      },
    ],
  };
}

function figures(
  monthActual: number,
  monthBudget: number,
  ytdActual: number,
  ytdBudget: number,
  annualBudget: number,
): IncomeFigures {
  return {
    month_actual_cents: monthActual,
    month_budget_cents: monthBudget,
    ytd_actual_cents: ytdActual,
    ytd_budget_cents: ytdBudget,
    annual_budget_cents: annualBudget,
  };
}

// An income statement against a budget. Assessments are under budget for
// the month and over it for the year; landscaping has no actual in the
// month; the pool has a negative actual and no budget; the reserve fund is
// exactly on budget and has no expense account.
function incomeStatement(): IncomeStatementData {
  const assessments = figures(2400000, 2500000, 4800000, 4700000, 30000000);
  const reserve = figures(600000, 600000, 1200000, 1200000, 7200000);
  return {
    association: ASSOCIATION,
    period: period("2025-02", true),
    fiscal_year: FISCAL_YEAR,
    budget: { first_month: "2025-01", adopted_on: "2025-01-01" },
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        revenue_accounts: [
          { code: "4000", name: "Assessments", ...assessments },
        ],
        expense_accounts: [
          {
            code: "6100",
            name: "Landscaping",
            ...figures(0, 400000, 400000, 800000, 4800000),
          },
          { code: "6110", name: "Pool", ...figures(-90000, 0, 0, 0, 0) },
        ],
        revenue: assessments,
        expenses: figures(-90000, 400000, 400000, 800000, 4800000),
        net: figures(2490000, 2100000, 4400000, 3900000, 25200000),
      },
      {
        code: "reserve",
        name: "Reserve fund",
        revenue_accounts: [
          { code: "4500", name: "Reserve assessments", ...reserve },
        ],
        expense_accounts: [],
        revenue: reserve,
        expenses: figures(0, 0, 0, 0, 0),
        net: reserve,
      },
    ],
  };
}

/** The same statement as the server sends it when no budget was adopted:
 * `budget` is null and every budget figure is zero. */
function withoutBudget(data: IncomeStatementData): IncomeStatementData {
  const unplanned = <Row extends IncomeFigures>(row: Row): Row => ({
    ...row,
    month_budget_cents: 0,
    ytd_budget_cents: 0,
    annual_budget_cents: 0,
  });
  return {
    ...data,
    budget: null,
    funds: data.funds.map((fund) => ({
      ...fund,
      revenue_accounts: fund.revenue_accounts.map(unplanned),
      expense_accounts: fund.expense_accounts.map(unplanned),
      revenue: unplanned(fund.revenue),
      expenses: unplanned(fund.expenses),
      net: unplanned(fund.net),
    })),
  };
}

// Three units: one owes a month, one owes in each of the three older
// columns, and one is in credit.
function receivables(): ReceivablesData {
  const aged = (
    label: string,
    ages: [number, number, number, number],
    prepaid: number,
  ) => ({
    unit: { id: `01960000-0000-7000-8000-000000000${label}`, label },
    days_0_30_cents: ages[0],
    days_31_60_cents: ages[1],
    days_61_90_cents: ages[2],
    days_over_90_cents: ages[3],
    owed_cents: ages[0] + ages[1] + ages[2] + ages[3],
    prepaid_cents: prepaid,
  });
  return {
    association: ASSOCIATION,
    period: period("2025-02", true),
    items: [
      aged("101", [34700, 0, 0, 0], 0),
      aged("102", [0, 10000, 20000, 30000], 0),
      aged("103", [0, 0, 0, 0], 50000),
    ],
    totals: {
      days_0_30_cents: 34700,
      days_31_60_cents: 10000,
      days_61_90_cents: 20000,
      days_over_90_cents: 30000,
      owed_cents: 94700,
      prepaid_cents: 50000,
    },
    units_owing: 2,
    units_in_credit: 1,
    receivable_account_cents: 94700,
    prepaid_account_cents: 50000,
  };
}

// The operating fund owes one vendor in two columns; the reserve fund owes
// nothing, and its payable account is zero unless a test names a balance.
function payables(reservePayableCents = 0): PayablesData {
  return {
    association: ASSOCIATION,
    period: period("2025-02", true),
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        items: [
          {
            vendor: {
              id: "01960000-0000-7000-8000-0000000000b1",
              name: "Acme Plumbing",
            },
            days_0_30_cents: 120000,
            days_31_60_cents: 400000,
            days_61_90_cents: 0,
            days_over_90_cents: 0,
            owed_cents: 520000,
          },
        ],
        totals: {
          days_0_30_cents: 120000,
          days_31_60_cents: 400000,
          days_61_90_cents: 0,
          days_over_90_cents: 0,
          owed_cents: 520000,
        },
        payable_account_cents: 520000,
      },
      {
        code: "reserve",
        name: "Reserve fund",
        items: [],
        totals: {
          days_0_30_cents: 0,
          days_31_60_cents: 0,
          days_61_90_cents: 0,
          days_over_90_cents: 0,
          owed_cents: 0,
        },
        payable_account_cents: reservePayableCents,
      },
    ],
  };
}

/** The four statement routes, each answering 200 with its stub. */
function statementRoutes() {
  return {
    [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
    [BALANCE_SHEET_ROUTE]: () => json(200, balanceSheet()),
    [INCOME_ROUTE]: () => json(200, incomeStatement()),
    [RECEIVABLES_ROUTE]: () => json(200, receivables()),
    [PAYABLES_ROUTE]: () => json(200, payables()),
  };
}

/** Where the router is, as text, so that a test can read the address. */
function Address() {
  const location = useLocation();
  return (
    <p data-testid="address">
      {location.pathname}
      {location.search}
    </p>
  );
}

function renderPage(path = PAGE) {
  return renderAt(
    path,
    <Routes>
      <Route
        path="/associations/:associationId/statements"
        element={
          <>
            <Statements />
            <Address />
          </>
        }
      />
    </Routes>,
  );
}

/** The rows of a table's body or foot, as the texts of their cells. */
function rowTexts(tableName: string, part: "tbody" | "tfoot"): string[][] {
  const table = screen.getByRole("table", { name: tableName });
  return Array.from(table.querySelectorAll(`${part} tr`)).map((row) =>
    Array.from(row.querySelectorAll("th, td")).map(
      (cell) => cell.textContent ?? "",
    ),
  );
}

function headings(tableName: string): string[] {
  const table = screen.getByRole("table", { name: tableName });
  return Array.from(table.querySelectorAll("thead th")).map(
    (cell) => cell.textContent ?? "",
  );
}

function fundSection(name: string): HTMLElement {
  return screen.getByRole("region", { name });
}

function select(label: "Month" | "Statement"): HTMLSelectElement {
  return screen.getByLabelText(label) as HTMLSelectElement;
}

function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

// protects=a person reads each statement and is told when something does not agree;
// fails_when=a view shows a wrong difference, hides a minus sign, or stays silent when out of balance;
// no_claim=requests are stubbed.
test("test_statements_page_views", async () => {
  // The balance sheet: one fund is out of balance by a cent, the other is
  // in balance. A loss and a fund balance below zero keep their minus sign.
  const lopsided = balanceSheet("2025-02", 15849999);
  const disagreeing = receivables();
  disagreeing.prepaid_account_cents = 49999;
  const owing = payables(1);
  stubFetch({
    ...statementRoutes(),
    [BALANCE_SHEET_ROUTE]: () => json(200, lopsided),
    [RECEIVABLES_ROUTE]: () => json(200, disagreeing),
    [PAYABLES_ROUTE]: () => json(200, owing),
  });
  renderPage();

  const operating = await screen.findByRole("region", {
    name: "Operating fund",
  });
  expect(within(operating).getByRole("alert").textContent).toBe(
    "Out of balance",
  );
  expect(within(operating).queryByText("In balance")).toBeNull();
  const reserve = fundSection("Reserve fund");
  expect(within(reserve).getByText("In balance")).toBeTruthy();
  expect(within(reserve).queryByRole("alert")).toBeNull();
  expect(rowTexts("Reserve fund", "tbody").slice(-3)).toEqual([
    ["Results of earlier years", "1,000.00"],
    ["Net income, year to date", "-3,500.00"],
    ["Fund balance, end of month", "-2,500.00"],
  ]);

  // The income statement: a difference is the actual less the budget, with
  // its sign, and a zero is an empty cell.
  await userEvent.selectOptions(select("Statement"), "Income statement");
  await screen.findByText("Fiscal year 2025-01 to 2025-12");
  expect(rowTexts("Operating fund", "tbody")[0]).toEqual([
    "Assessments",
    "24,000.00",
    "25,000.00",
    "-1,000.00",
    "48,000.00",
    "47,000.00",
    "1,000.00",
    "300,000.00",
  ]);
  expect(rowTexts("Reserve fund", "tbody")[0]).toEqual([
    "Reserve assessments",
    "6,000.00",
    "6,000.00",
    "",
    "12,000.00",
    "12,000.00",
    "",
    "72,000.00",
  ]);
  expect(screen.queryByRole("alert")).toBeNull();

  // Owners' balances by age: the total in credit is a cent away from the
  // prepaid account, and the page says so as an alert.
  await userEvent.selectOptions(select("Statement"), "Owners' balances by age");
  await screen.findByRole("table", { name: "Owners' balances by age" });
  expect(screen.getByRole("alert").textContent).toBe(
    "Does not agree with the books",
  );
  expect(screen.queryByText("Agrees with the books")).toBeNull();

  // Vendors' bills by age: the reserve fund lists nothing and its payable
  // account is not zero, so it is the fund that does not agree.
  await userEvent.selectOptions(select("Statement"), "Vendors' bills by age");
  await screen.findByText("Nothing is owed.");
  expect(
    within(fundSection("Operating fund")).getByText("Agrees with the books"),
  ).toBeTruthy();
  expect(within(fundSection("Operating fund")).queryByRole("alert")).toBeNull();
  const nothing = fundSection("Reserve fund");
  expect(within(nothing).getByText("Nothing is owed.")).toBeTruthy();
  expect(within(nothing).getByRole("alert").textContent).toBe(
    "Does not agree with the books",
  );
  expect(within(nothing).queryByRole("table")).toBeNull();
});

// While the periods, and then the statement, are on their way, the page
// says so.
test("shows a loading state until the periods and the statement arrive", async () => {
  let answerPeriods: ((response: Response) => void) | undefined;
  let answerStatement: ((response: Response) => void) | undefined;
  stubFetch({
    [PERIODS_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerPeriods = resolve;
      }),
    [BALANCE_SHEET_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerStatement = resolve;
      }),
  });
  renderPage();

  expect(screen.getByText("Loading statement…")).toBeTruthy();
  expect(screen.queryByLabelText("Month")).toBeNull();

  await vi.waitFor(() => expect(answerPeriods).toBeDefined());
  answerPeriods?.(json(200, { items: PERIODS }));
  // The periods give the two selects; the statement is still loading.
  await vi.waitFor(() => expect(answerStatement).toBeDefined());
  expect(screen.getByText("Loading statement…")).toBeTruthy();
  expect(select("Month").value).toBe("2025-02");
  expect(select("Statement").value).toBe("balance-sheet");
  expect(screen.queryByRole("table")).toBeNull();
  // The month's state comes with the statement. The page names the
  // association nowhere, before the statement or after it: the header
  // above the tabs does.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByText("Closed")).toBeNull();

  answerStatement?.(json(200, balanceSheet()));
  expect(await screen.findAllByText("In balance")).toHaveLength(2);
  expect(screen.queryByText("Loading statement…")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  expect(screen.getByText("Closed")).toBeTruthy();
});

// Without ?period= and ?view= the page shows the balance sheet of the
// latest closed month, one section and one table per fund.
test("shows the balance sheet of the latest closed month, fund by fund", async () => {
  const { seen } = stubFetch(statementRoutes());
  renderPage();

  expect(await screen.findAllByText("In balance")).toHaveLength(2);
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-02`,
  ]);
  // The page's heading, and under it no line of links and no line with the
  // association's name: the tabs, the side navigation and the header above
  // the tabs have them.
  const heading = screen.getByRole("heading", { level: 1 });
  expect(heading.textContent).toBe("Statements");
  expect(document.querySelector("p.page-links")).toBeNull();
  expect(document.querySelector("h2.association-name")).toBeNull();
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  expect(select("Month").value).toBe("2025-02");
  expect(
    within(select("Month"))
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual(["2025-01", "2025-02", "2025-03"]);
  expect(select("Statement").value).toBe("balance-sheet");
  expect(
    within(select("Statement"))
      .getAllByRole("option")
      .map((option) => option.textContent),
  ).toEqual([
    "Balance sheet",
    "Income statement",
    "Owners' balances by age",
    "Vendors' bills by age",
  ]);
  // The two selects stand right under the title, and the month's state
  // stands beside the month, before the second select.
  const filters = select("Month").closest(".filters");
  expect(heading.nextElementSibling).toBe(filters);
  const state = screen.getByText("Closed");
  expect(state.parentElement).toBe(filters);
  expect(state.previousElementSibling).toBe(select("Month").closest("label"));
  expect(state.nextElementSibling).toBe(select("Statement").closest("label"));
  expect(screen.getByText("As of 2025-02-28")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();

  // Each fund is a section headed by its name, and its table carries the
  // same name.
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent),
  ).toEqual(["Operating fund", "Reserve fund"]);
  expect(screen.getAllByRole("table")).toHaveLength(2);
  for (const name of ["Operating fund", "Reserve fund"]) {
    expect(within(fundSection(name)).getByRole("table", { name })).toBeTruthy();
    expect(headings(name)).toEqual(["Account", "Amount"]);
  }
  // The rows, in order. A zero is an empty cell.
  expect(rowTexts("Operating fund", "tbody")).toEqual([
    ["Assets"],
    ["Operating cash", "138,500.00"],
    ["Assessments receivable", "20,000.00"],
    ["Total assets", "158,500.00"],
    ["Liabilities"],
    ["Accounts payable", "5,200.00"],
    ["Prepaid assessments", ""],
    ["Due to (from) reserve fund", "12,000.00"],
    ["Total liabilities", "17,200.00"],
    ["Fund balance"],
    ["Operating fund balance", "100,000.00"],
    ["Results of earlier years", ""],
    ["Net income, year to date", "41,300.00"],
    ["Fund balance, end of month", "141,300.00"],
  ]);
  expect(rowTexts("Operating fund", "tfoot")).toEqual([
    ["Total liabilities and fund balance", "158,500.00"],
  ]);
  expect(rowTexts("Reserve fund", "tbody")).toEqual([
    ["Assets"],
    ["Reserve cash", ""],
    ["Due from (to) operating fund", "12,000.00"],
    ["Total assets", "12,000.00"],
    ["Liabilities"],
    ["Accounts payable, reserve", "14,500.00"],
    ["Total liabilities", "14,500.00"],
    ["Fund balance"],
    ["Replacement fund balance", ""],
    ["Results of earlier years", "1,000.00"],
    ["Net income, year to date", "-3,500.00"],
    ["Fund balance, end of month", "-2,500.00"],
  ]);
  expect(rowTexts("Reserve fund", "tfoot")).toEqual([
    ["Total liabilities and fund balance", "12,000.00"],
  ]);
});

// The income statement: the month and the year so far against the budget,
// with the difference worked out on the page.
test("shows the income statement against the budget, with differences", async () => {
  const { seen } = stubFetch(statementRoutes());
  renderPage(`${PAGE}?view=income-statement`);

  await screen.findByRole("table", { name: "Operating fund" });
  expect(seen()[1]).toBe(
    `GET /api/associations/${ASSOCIATION_ID}/income-statement?period=2025-02`,
  );
  expect(select("Statement").value).toBe("income-statement");
  expect(screen.getByText("Fiscal year 2025-01 to 2025-12")).toBeTruthy();
  expect(
    screen.queryByText("No budget has been adopted for this year."),
  ).toBeNull();
  // Account; under Month and under Year to date: Actual, Budget,
  // Difference; Annual budget.
  expect(headings("Operating fund")).toEqual([
    "Account",
    "Month",
    "Year to date",
    "Annual budget",
    "Actual",
    "Budget",
    "Difference",
    "Actual",
    "Budget",
    "Difference",
  ]);
  // The revenue accounts, Total revenue, the expense accounts, Total
  // expenses. A difference is the actual less the budget: negative when
  // under budget. A zero is an empty cell, also a difference of zero.
  expect(rowTexts("Operating fund", "tbody")).toEqual([
    [
      "Assessments",
      "24,000.00",
      "25,000.00",
      "-1,000.00",
      "48,000.00",
      "47,000.00",
      "1,000.00",
      "300,000.00",
    ],
    [
      "Total revenue",
      "24,000.00",
      "25,000.00",
      "-1,000.00",
      "48,000.00",
      "47,000.00",
      "1,000.00",
      "300,000.00",
    ],
    [
      "Landscaping",
      "",
      "4,000.00",
      "-4,000.00",
      "4,000.00",
      "8,000.00",
      "-4,000.00",
      "48,000.00",
    ],
    ["Pool", "-900.00", "", "-900.00", "", "", "", ""],
    [
      "Total expenses",
      "-900.00",
      "4,000.00",
      "-4,900.00",
      "4,000.00",
      "8,000.00",
      "-4,000.00",
      "48,000.00",
    ],
  ]);
  expect(rowTexts("Operating fund", "tfoot")).toEqual([
    [
      "Net income",
      "24,900.00",
      "21,000.00",
      "3,900.00",
      "44,000.00",
      "39,000.00",
      "5,000.00",
      "252,000.00",
    ],
  ]);
  // A fund with no expense account still has its three rows of totals.
  expect(rowTexts("Reserve fund", "tbody").map((row) => row[0])).toEqual([
    "Reserve assessments",
    "Total revenue",
    "Total expenses",
  ]);
  expect(rowTexts("Reserve fund", "tbody")[2]).toEqual([
    "Total expenses",
    "",
    "",
    "",
    "",
    "",
    "",
    "",
  ]);
  expect(rowTexts("Reserve fund", "tfoot").map((row) => row[0])).toEqual([
    "Net income",
  ]);
});

// With no budget for the year the page says so, and the budget and the
// difference cells are empty: not zero, and not the actual.
test("says when no budget was adopted and leaves the budget cells empty", async () => {
  stubFetch({
    ...statementRoutes(),
    [INCOME_ROUTE]: () => json(200, withoutBudget(incomeStatement())),
  });
  renderPage(`${PAGE}?view=income-statement`);

  expect(
    await screen.findByText("No budget has been adopted for this year."),
  ).toBeTruthy();
  expect(rowTexts("Operating fund", "tbody")).toEqual([
    ["Assessments", "24,000.00", "", "", "48,000.00", "", "", ""],
    ["Total revenue", "24,000.00", "", "", "48,000.00", "", "", ""],
    ["Landscaping", "", "", "", "4,000.00", "", "", ""],
    ["Pool", "-900.00", "", "", "", "", "", ""],
    ["Total expenses", "-900.00", "", "", "4,000.00", "", "", ""],
  ]);
  expect(rowTexts("Operating fund", "tfoot")).toEqual([
    ["Net income", "24,900.00", "", "", "44,000.00", "", "", ""],
  ]);
});

// Owners' balances by age: one table, a row per unit, the totals in the
// table's foot, the two counts above it and the verdict under it.
test("shows owners' balances by age and that they agree with the books", async () => {
  const { seen } = stubFetch(statementRoutes());
  renderPage(`${PAGE}?view=receivables`);

  const table = await screen.findByRole("table", {
    name: "Owners' balances by age",
  });
  expect(seen()[1]).toBe(
    `GET /api/associations/${ASSOCIATION_ID}/receivables-aging?period=2025-02`,
  );
  expect(screen.getAllByRole("table")).toEqual([table]);
  expect(
    screen.getByText("Units that owe: 2. Units in credit: 1."),
  ).toBeTruthy();
  expect(headings("Owners' balances by age")).toEqual([
    "Unit",
    "0 to 30 days",
    "31 to 60 days",
    "61 to 90 days",
    "Over 90 days",
    "Owed",
    "Credit",
  ]);
  expect(rowTexts("Owners' balances by age", "tbody")).toEqual([
    ["101", "347.00", "", "", "", "347.00", ""],
    ["102", "", "100.00", "200.00", "300.00", "600.00", ""],
    ["103", "", "", "", "", "", "500.00"],
  ]);
  expect(rowTexts("Owners' balances by age", "tfoot")).toEqual([
    ["Total", "347.00", "100.00", "200.00", "300.00", "947.00", "500.00"],
  ]);
  expect(screen.getByText("Agrees with the books")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  // No fund is named: this statement is the association's.
  expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
});

// The verdict compares the total owed with the receivable account as well
// as the total in credit with the prepaid account.
test("says when what owners owe does not agree with the receivable account", async () => {
  const disagreeing = receivables();
  disagreeing.receivable_account_cents = 94701;
  stubFetch({
    ...statementRoutes(),
    [RECEIVABLES_ROUTE]: () => json(200, disagreeing),
  });
  renderPage(`${PAGE}?view=receivables`);

  expect((await screen.findByRole("alert")).textContent).toBe(
    "Does not agree with the books",
  );
  expect(screen.queryByText("Agrees with the books")).toBeNull();
});

/** Owners' balances by age when no unit owes and none is in credit. */
function noReceivables(receivableAccountCents = 0): ReceivablesData {
  return {
    ...receivables(),
    items: [],
    totals: {
      days_0_30_cents: 0,
      days_31_60_cents: 0,
      days_61_90_cents: 0,
      days_over_90_cents: 0,
      owed_cents: 0,
      prepaid_cents: 0,
    },
    units_owing: 0,
    units_in_credit: 0,
    receivable_account_cents: receivableAccountCents,
    prepaid_account_cents: 0,
  };
}

// With no row the words stand in place of the owners' table, between the
// two counts and the verdict, which then says whether the two control
// accounts are zero.
test("says that no unit owes or is in credit, in place of the owners' table", async () => {
  let answer = noReceivables();
  stubFetch({
    ...statementRoutes(),
    [RECEIVABLES_ROUTE]: () => json(200, answer),
  });
  const first = renderPage(`${PAGE}?view=receivables`);

  const words = await screen.findByText("No unit owes and none is in credit.");
  expect(screen.queryByRole("table")).toBeNull();
  expect(words.previousElementSibling?.textContent).toBe(
    "Units that owe: 0. Units in credit: 0.",
  );
  expect(words.nextElementSibling?.textContent).toBe("Agrees with the books");
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("As of 2025-02-28")).toBeTruthy();
  first.unmount();

  // The receivable account holds a cent that no unit owes. The page is
  // opened again and asks again: the alert comes with the new answer.
  answer = noReceivables(1);
  renderPage(`${PAGE}?view=receivables`);
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Does not agree with the books");
  expect(alert.previousElementSibling).toBe(
    screen.getByText("No unit owes and none is in credit."),
  );
  expect(screen.queryByRole("table")).toBeNull();
  expect(
    screen.getByText("Units that owe: 0. Units in credit: 0."),
  ).toBeTruthy();
});

// Vendors' bills by age: a section and a table per fund, and for a fund
// that owes nothing the words in place of the table, with the verdict
// still under them.
test("shows vendors' bills by age, fund by fund, and a fund that owes nothing", async () => {
  const { seen } = stubFetch(statementRoutes());
  renderPage(`${PAGE}?view=payables`);

  await screen.findByRole("table", { name: "Operating fund" });
  expect(seen()[1]).toBe(
    `GET /api/associations/${ASSOCIATION_ID}/payables-aging?period=2025-02`,
  );
  expect(headings("Operating fund")).toEqual([
    "Vendor",
    "0 to 30 days",
    "31 to 60 days",
    "61 to 90 days",
    "Over 90 days",
    "Owed",
  ]);
  expect(rowTexts("Operating fund", "tbody")).toEqual([
    ["Acme Plumbing", "1,200.00", "4,000.00", "", "", "5,200.00"],
  ]);
  expect(rowTexts("Operating fund", "tfoot")).toEqual([
    ["Total", "1,200.00", "4,000.00", "", "", "5,200.00"],
  ]);
  const reserve = fundSection("Reserve fund");
  expect(within(reserve).getByText("Nothing is owed.")).toBeTruthy();
  expect(within(reserve).queryByRole("table")).toBeNull();
  // Each fund says whether it agrees: the reserve fund's payable account
  // is zero.
  expect(screen.getAllByText("Agrees with the books")).toHaveLength(2);
  expect(within(reserve).getByText("Agrees with the books")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getAllByRole("table")).toHaveLength(1);
});

// The month and the view are in the address, and a page opened at that
// address shows them again.
test("keeps the month and the view in the address, where a reload finds them", async () => {
  const { seen } = stubFetch({
    ...statementRoutes(),
    [BALANCE_SHEET_ROUTE]: () => json(200, balanceSheet("2025-03")),
  });
  const first = renderPage();
  expect(await screen.findAllByText("In balance")).toHaveLength(2);
  expect(address()).toBe(PAGE);

  await userEvent.selectOptions(select("Statement"), "Vendors' bills by age");
  await screen.findByText("Nothing is owed.");
  expect(address()).toBe(`${PAGE}?period=2025-02&view=payables`);

  await userEvent.selectOptions(select("Month"), "2025-01");
  await vi.waitFor(() =>
    expect(address()).toBe(`${PAGE}?period=2025-01&view=payables`),
  );
  await userEvent.selectOptions(select("Statement"), "Balance sheet");
  await vi.waitFor(() =>
    expect(address()).toBe(`${PAGE}?period=2025-01&view=balance-sheet`),
  );
  await userEvent.selectOptions(select("Month"), "2025-03");
  await vi.waitFor(() =>
    expect(address()).toBe(`${PAGE}?period=2025-03&view=balance-sheet`),
  );
  await vi.waitFor(() => expect(seen()).toHaveLength(6));
  expect(await screen.findByText("Open")).toBeTruthy();
  expect(seen().slice(1)).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-02`,
    `GET /api/associations/${ASSOCIATION_ID}/payables-aging?period=2025-02`,
    `GET /api/associations/${ASSOCIATION_ID}/payables-aging?period=2025-01`,
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-01`,
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-03`,
  ]);
  first.unmount();

  // A reload: the page is opened again at the address it was left at.
  const { seen: seenAgain } = stubFetch(statementRoutes());
  renderPage(`${PAGE}?period=2025-01&view=receivables`);
  await screen.findByRole("table", { name: "Owners' balances by age" });
  expect(select("Month").value).toBe("2025-01");
  expect(select("Statement").value).toBe("receivables");
  expect(seenAgain()[1]).toBe(
    `GET /api/associations/${ASSOCIATION_ID}/receivables-aging?period=2025-01`,
  );
  expect(address()).toBe(`${PAGE}?period=2025-01&view=receivables`);
});

// A view that is none of the four shows the balance sheet, and a month the
// list does not hold falls back to the latest closed one.
test("falls back to the balance sheet and to the latest closed month", async () => {
  expect(chooseView(null)).toBe("balance-sheet");
  expect(chooseView("")).toBe("balance-sheet");
  expect(chooseView("trial-balance")).toBe("balance-sheet");
  expect(chooseView("Payables")).toBe("balance-sheet");
  expect(chooseView("payables")).toBe("payables");
  expect(chooseView("receivables")).toBe("receivables");
  expect(chooseView("income-statement")).toBe("income-statement");

  const { seen } = stubFetch(statementRoutes());
  renderPage(`${PAGE}?period=2024-12&view=cash-flow`);
  expect(await screen.findAllByText("In balance")).toHaveLength(2);
  expect(select("Month").value).toBe("2025-02");
  expect(select("Statement").value).toBe("balance-sheet");
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-02`,
  ]);
});

// An association with no ledger gets a message, and no statement is asked
// for.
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
  expect(screen.queryByLabelText("Statement")).toBeNull();
  expect(seen()).toEqual([`GET /api/associations/${ASSOCIATION_ID}/periods`]);
});

// A 404 from the statement itself is not a failure: the page says there
// are no books for that month and keeps the two selects.
test("says there are no books for the month when the statement answers 404", async () => {
  stubFetch({
    ...statementRoutes(),
    [INCOME_ROUTE]: () => json(404, { detail: "not found" }),
  });
  renderPage(`${PAGE}?view=income-statement`);

  expect(await screen.findByText("No books for that month.")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText("Could not load the statement.")).toBeNull();
  expect(select("Month").value).toBe("2025-02");
  expect(select("Statement").value).toBe("income-statement");
  // No statement arrived, so nothing says whether the month is closed.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByText("Closed")).toBeNull();
  expect(screen.queryByText("Open")).toBeNull();
  // Another statement of the same month can still be chosen.
  await userEvent.selectOptions(select("Statement"), "Balance sheet");
  expect(await screen.findAllByText("In balance")).toHaveLength(2);
  expect(screen.queryByText("No books for that month.")).toBeNull();
  // The statement says the month's state, and still names no association.
  expect(screen.getByText("Closed")).toBeTruthy();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
});

// A request that fails is an alert with a way to try again, for the
// periods and for the statement.
test("says when a request failed and tries again on request", async () => {
  let periodsFail = true;
  let statementFails = true;
  const { seen } = stubFetch({
    [PERIODS_ROUTE]: () =>
      periodsFail
        ? json(500, { detail: "boom" })
        : json(200, { items: PERIODS }),
    [BALANCE_SHEET_ROUTE]: () =>
      statementFails
        ? json(500, { detail: "figure too large" })
        : json(200, balanceSheet()),
  });
  renderPage();

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Could not load the statement. Try again");
  expect(screen.queryByLabelText("Month")).toBeNull();
  periodsFail = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));

  // The periods arrived; now the statement fails, with the selects shown.
  await vi.waitFor(() => expect(seen()).toHaveLength(3));
  const second = await screen.findByRole("alert");
  expect(second.textContent).toBe("Could not load the statement. Try again");
  expect(select("Month").value).toBe("2025-02");
  expect(select("Statement").value).toBe("balance-sheet");
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  statementFails = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));

  expect(await screen.findAllByText("In balance")).toHaveLength(2);
  expect(screen.queryByRole("alert")).toBeNull();
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-02`,
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-02`,
  ]);
});

// The association list links to the page, and the app serves it at its
// route with the links back.
test("each association row links to its statements, which the app shows at its route", async () => {
  // A row's one link to a page is its name. Reached by the header's link
  // from the statements of an association, the name leads to the
  // statements, and the page has no line of links.
  stubFetch({
    "GET /api/work/associations": () =>
      json(200, {
        items: [
          associationRow({
            id: ASSOCIATION_ID,
            name: "Abbott Townhomes",
            kind: "townhome",
            unit_count: 84,
          }),
        ],
      }),
  });
  const list = renderAt("/associations?tab=statements", <Associations />);
  const row = (await screen.findByText("Abbott Townhomes")).closest("tr");
  expect(row).not.toBeNull();
  // The name is the row's one link, and leads to the statements.
  expect(
    within(row as HTMLElement)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([["Abbott Townhomes", PAGE]]);
  list.unmount();

  stubFetch({
    "GET /api/auth/csrf": () => noContent(),
    "GET /api/me": () => json(200, ADMIN),
    ...statementRoutes(),
  });
  renderAt(`${PAGE}?view=payables`, <App />);
  expect(
    await screen.findByRole("heading", { name: "Statements" }),
  ).toBeTruthy();
  expect(await screen.findByText("Nothing is owed.")).toBeTruthy();
  expect(screen.getByText(ADMIN.email)).toBeTruthy();
  // The page has no link: the side navigation has the associations.
  const main = screen.getByRole("main");
  expect(within(main).queryAllByRole("link")).toEqual([]);
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(main.querySelector("h2.association-name")).toBeNull();
});

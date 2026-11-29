import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes, useLocation, useNavigate } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
import { App } from "../App";
import { queryClient } from "../api/client";
import type { components } from "../api/schema";
import { csvBytes } from "../csv";
import {
  ADMIN,
  associationRow,
  json,
  noContent,
  renderAt,
  stubFetch,
} from "../test/helpers";
import {
  ASSOCIATION_ID,
  balanceSheet,
  incomeStatement,
  payables,
  period,
  type ReceivablesData,
  receivables,
  withoutBudget,
} from "../test/statements";
import { Associations } from "./Associations";
import {
  balanceSheetCsv,
  type CsvTable,
  checkRegisterCsv,
  generalLedgerCsv,
  incomeStatementCsv,
  payablesCsv,
  receivablesCsv,
} from "./reportCsv";
import { chooseView, Statements } from "./Statements";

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

const PAGE = `/associations/${ASSOCIATION_ID}/statements`;
const BASE = `GET /api/associations/${ASSOCIATION_ID}`;
const PERIODS_ROUTE = `${BASE}/periods`;
const BALANCE_SHEET_ROUTE = `${BASE}/balance-sheet`;
const INCOME_ROUTE = `${BASE}/income-statement`;
const RECEIVABLES_ROUTE = `${BASE}/receivables-aging`;
const PAYABLES_ROUTE = `${BASE}/payables-aging`;

// January and February are closed and March is open, so the latest closed
// month is neither the first of the list nor the last.
const PERIODS = [
  period("2025-01", true),
  period("2025-02", true),
  period("2025-03", false),
];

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

function select(label: "Month"): HTMLSelectElement {
  return screen.getByLabelText(label) as HTMLSelectElement;
}

/** The tabs of the four statements: the `nav` named "Statement". */
function tabs(): HTMLElement {
  return screen.getByRole("navigation", { name: "Statement" });
}

/** One tab, found in that `nav` by its name. */
function tab(name: string): HTMLElement {
  return within(tabs()).getByRole("link", { name });
}

/** The words of the tabs that are marked as the statement shown. */
function marked(): (string | null)[] {
  return within(tabs())
    .getAllByRole("link")
    .filter((link) => link.getAttribute("aria-current") === "page")
    .map((link) => link.textContent);
}

function address(): string {
  return screen.getByTestId("address").textContent ?? "";
}

// protects=a person reads each statement and is told when something does not agree;
// fails_when=a view shows a wrong difference, writes a negative without its parentheses, or stays silent when out of balance;
// no_claim=requests are stubbed.
test("test_statements_page_views", async () => {
  // The balance sheet: one fund is out of balance by a cent, the other is
  // in balance. The one table has one verdict, an alert that names the
  // fund that is out. A loss and a fund balance below zero stand in
  // parentheses, in the reserve fund's column.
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

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Out of balance: Operating fund");
  expect(screen.queryByText("In balance")).toBeNull();
  // The alert stands under the one table, after the line about its total.
  expect(screen.getAllByRole("table")).toEqual([
    screen.getByRole("table", { name: "Balance sheet" }),
  ]);
  expect(alert.previousElementSibling?.textContent).toMatch(
    /^Total adds the funds/,
  );
  // The label of each of the last three rows, and the reserve fund's
  // figure, in its column, the second of the two funds.
  expect(
    rowTexts("Balance sheet", "tbody")
      .slice(-3)
      .map((row) => [row[0], row[2]]),
  ).toEqual([
    ["Results of earlier years", "1,000.00"],
    ["Net income, year to date", "(3,500.00)"],
    ["Fund balance, end of month", "(2,500.00)"],
  ]);

  // The income statement: a difference is the actual less the budget, in
  // parentheses when below zero, and a zero is a dash.
  await userEvent.click(tab("Income statement"));
  await screen.findByText("Fiscal year January 2025 to December 2025");
  expect(rowTexts("Operating fund", "tbody")[0]).toEqual([
    "Assessments",
    "24,000.00",
    "25,000.00",
    "(1,000.00)",
    "48,000.00",
    "47,000.00",
    "1,000.00",
    "300,000.00",
  ]);
  expect(rowTexts("Reserve fund", "tbody")[0]).toEqual([
    "Reserve assessments",
    "6,000.00",
    "6,000.00",
    "\u2013",
    "12,000.00",
    "12,000.00",
    "\u2013",
    "72,000.00",
  ]);
  expect(screen.queryByRole("alert")).toBeNull();

  // Owners' balances by age: the total in credit is a cent away from the
  // prepaid account, and the page says so as an alert.
  await userEvent.click(tab("Owners' balances by age"));
  await screen.findByRole("table", { name: "Owners' balances by age" });
  expect(screen.getByRole("alert").textContent).toBe(
    "Does not agree with the books",
  );
  expect(screen.queryByText("Agrees with the books")).toBeNull();

  // Vendors' bills by age: the reserve fund lists nothing and its payable
  // account is not zero, so it is the fund that does not agree.
  await userEvent.click(tab("Vendors' bills by age"));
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
  // The periods give the tabs and the month; the statement is still
  // loading.
  await vi.waitFor(() => expect(answerStatement).toBeDefined());
  expect(screen.getByText("Loading statement…")).toBeTruthy();
  expect(select("Month").value).toBe("2025-02");
  expect(marked()).toEqual(["Balance sheet"]);
  expect(screen.queryByRole("table")).toBeNull();
  // The month's state comes with the statement, and so does the
  // statement's heading. The page names the association nowhere, before
  // the statement or after it: the header above the tabs does.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByText("Closed")).toBeNull();

  answerStatement?.(json(200, balanceSheet()));
  expect(await screen.findAllByText("In balance")).toHaveLength(1);
  expect(screen.queryByText("Loading statement…")).toBeNull();
  // The statement is drawn under its own heading, and no heading names
  // the association.
  expect(
    screen.getAllByRole("heading").map((heading) => heading.textContent),
  ).toEqual(["Statements", "Balance sheet"]);
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  expect(screen.getByText("Closed")).toBeTruthy();
});

// Without ?period= and ?view= the page shows the balance sheet of the
// latest closed month: one table, with a column for each fund and a column
// of totals.
test("shows the balance sheet of the latest closed month, the funds side by side", async () => {
  const { seen } = stubFetch(statementRoutes());
  renderPage();

  expect(await screen.findAllByText("In balance")).toHaveLength(1);
  expect(seen()).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/periods`,
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-02`,
  ]);
  // The page's heading, and under it no line of links and no line with the
  // association's name: the tabs, the side navigation and the header above
  // the tabs have them. The page's links are the six tabs of the
  // statements and the two of the month, and no other.
  const heading = screen.getByRole("heading", { level: 1 });
  expect(heading.textContent).toBe("Statements");
  expect(document.querySelector("p.page-links")).toBeNull();
  expect(document.querySelector("h2.association-name")).toBeNull();
  expect(
    screen
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Balance sheet", `${PAGE}?period=2025-02&view=balance-sheet`],
    ["Income statement", `${PAGE}?period=2025-02&view=income-statement`],
    ["Owners' balances by age", `${PAGE}?period=2025-02&view=receivables`],
    ["Vendors' bills by age", `${PAGE}?period=2025-02&view=payables`],
    ["Check register", `${PAGE}?period=2025-02&view=check-register`],
    ["General ledger", `${PAGE}?period=2025-02&view=general-ledger`],
    ["Previous month", `${PAGE}?period=2025-01&view=balance-sheet`],
    ["Next month", `${PAGE}?period=2025-03&view=balance-sheet`],
  ]);
  expect(screen.queryByText("Abbott Townhomes")).toBeNull();
  expect(select("Month").value).toBe("2025-02");
  expect(
    within(select("Month"))
      .getAllByRole("option")
      .map((option) => [option.textContent, option.getAttribute("value")]),
  ).toEqual([
    ["January 2025", "2025-01"],
    ["February 2025", "2025-02"],
    ["March 2025", "2025-03"],
  ]);
  // The four statements and the two reports are tabs, the one shown
  // marked.
  expect(
    within(tabs())
      .getAllByRole("link")
      .map((link) => link.textContent),
  ).toEqual([
    "Balance sheet",
    "Income statement",
    "Owners' balances by age",
    "Vendors' bills by age",
    "Check register",
    "General ledger",
  ]);
  expect(marked()).toEqual(["Balance sheet"]);
  // The tabs stand right under the title, then the row of the month, then
  // the row of the button that takes the table away as a file, and then
  // the statement. The month's state stands in the row of the month, a
  // direct child of it, after the month's control, which ends in its
  // second link.
  const filters = select("Month").closest(".filters");
  expect(heading.nextElementSibling).toBe(tabs());
  expect(tabs().nextElementSibling).toBe(filters);
  expect(filters?.nextElementSibling?.className).toBe("table-tools");
  expect(filters?.nextElementSibling?.nextElementSibling?.className).toBe(
    "statement-view statement-balance-sheet",
  );
  const state = screen.getByText("Closed");
  expect(state.parentElement).toBe(filters);
  expect(state.previousElementSibling).toBe(
    screen.getByRole("link", { name: "Next month" }),
  );
  expect(state.nextElementSibling).toBeNull();
  expect(screen.getByText("As of February 28, 2025")).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();

  // One table, named "Balance sheet", in one card that scrolls: no fund
  // has a section or a table of its own.
  expect(screen.queryByRole("heading", { level: 3 })).toBeNull();
  expect(screen.queryByRole("region")).toBeNull();
  const table = screen.getByRole("table", { name: "Balance sheet" });
  expect(screen.getAllByRole("table")).toEqual([table]);
  expect(table.parentElement?.className).toBe("table-card");
  expect(table.parentElement?.tagName).toBe("DIV");
  expect(document.querySelectorAll(".table-card")).toHaveLength(1);
  expect(headings("Balance sheet")).toEqual([
    "Account",
    "Operating fund",
    "Reserve fund",
    "Total",
  ]);
  // The rows, in order, with every cell. The accounts of a section stand
  // one fund after another. An account holds its amount in its own fund's
  // column and a dash in the other's; a zero is a dash; a negative stands
  // in parentheses; and Total is the row's figures added across.
  expect(rowTexts("Balance sheet", "tbody")).toEqual([
    ["Assets"],
    ["Operating cash", "138,500.00", "\u2013", "138,500.00"],
    ["Assessments receivable", "20,000.00", "\u2013", "20,000.00"],
    ["Reserve cash", "\u2013", "\u2013", "\u2013"],
    ["Due from (to) operating fund", "\u2013", "12,000.00", "12,000.00"],
    ["Total assets", "158,500.00", "12,000.00", "170,500.00"],
    ["Liabilities"],
    ["Accounts payable", "5,200.00", "\u2013", "5,200.00"],
    ["Prepaid assessments", "\u2013", "\u2013", "\u2013"],
    ["Due to (from) reserve fund", "12,000.00", "\u2013", "12,000.00"],
    ["Accounts payable, reserve", "\u2013", "14,500.00", "14,500.00"],
    ["Total liabilities", "17,200.00", "14,500.00", "31,700.00"],
    ["Fund balance"],
    ["Operating fund balance", "100,000.00", "\u2013", "100,000.00"],
    ["Replacement fund balance", "\u2013", "\u2013", "\u2013"],
    ["Results of earlier years", "\u2013", "1,000.00", "1,000.00"],
    ["Net income, year to date", "41,300.00", "(3,500.00)", "37,800.00"],
    ["Fund balance, end of month", "141,300.00", "(2,500.00)", "138,800.00"],
  ]);
  expect(rowTexts("Balance sheet", "tfoot")).toEqual([
    [
      "Total liabilities and fund balance",
      "158,500.00",
      "12,000.00",
      "170,500.00",
    ],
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
  expect(marked()).toEqual(["Income statement"]);
  expect(
    screen.getByText("Fiscal year January 2025 to December 2025"),
  ).toBeTruthy();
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
  // expenses. A difference is the actual less the budget: in parentheses
  // when under budget. A zero is a dash, also a difference of zero.
  expect(rowTexts("Operating fund", "tbody")).toEqual([
    [
      "Assessments",
      "24,000.00",
      "25,000.00",
      "(1,000.00)",
      "48,000.00",
      "47,000.00",
      "1,000.00",
      "300,000.00",
    ],
    [
      "Total revenue",
      "24,000.00",
      "25,000.00",
      "(1,000.00)",
      "48,000.00",
      "47,000.00",
      "1,000.00",
      "300,000.00",
    ],
    [
      "Landscaping",
      "\u2013",
      "4,000.00",
      "(4,000.00)",
      "4,000.00",
      "8,000.00",
      "(4,000.00)",
      "48,000.00",
    ],
    [
      "Pool",
      "(900.00)",
      "\u2013",
      "(900.00)",
      "\u2013",
      "\u2013",
      "\u2013",
      "\u2013",
    ],
    [
      "Total expenses",
      "(900.00)",
      "4,000.00",
      "(4,900.00)",
      "4,000.00",
      "8,000.00",
      "(4,000.00)",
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
    "\u2013",
    "\u2013",
    "\u2013",
    "\u2013",
    "\u2013",
    "\u2013",
    "\u2013",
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
    ["Landscaping", "\u2013", "", "", "4,000.00", "", "", ""],
    ["Pool", "(900.00)", "", "", "\u2013", "", "", ""],
    ["Total expenses", "(900.00)", "", "", "4,000.00", "", "", ""],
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
    ["101", "347.00", "\u2013", "\u2013", "\u2013", "347.00", "\u2013"],
    ["102", "\u2013", "100.00", "200.00", "300.00", "600.00", "\u2013"],
    ["103", "\u2013", "\u2013", "\u2013", "\u2013", "\u2013", "500.00"],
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
  expect(screen.getByText("As of February 28, 2025")).toBeTruthy();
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
    ["Acme Plumbing", "1,200.00", "4,000.00", "\u2013", "\u2013", "5,200.00"],
  ]);
  expect(rowTexts("Operating fund", "tfoot")).toEqual([
    ["Total", "1,200.00", "4,000.00", "\u2013", "\u2013", "5,200.00"],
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
  expect(await screen.findAllByText("In balance")).toHaveLength(1);
  expect(address()).toBe(PAGE);

  await userEvent.click(tab("Vendors' bills by age"));
  await screen.findByText("Nothing is owed.");
  expect(address()).toBe(`${PAGE}?period=2025-02&view=payables`);

  await userEvent.selectOptions(select("Month"), "2025-01");
  await vi.waitFor(() =>
    expect(address()).toBe(`${PAGE}?period=2025-01&view=payables`),
  );
  await userEvent.click(tab("Balance sheet"));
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
  expect(marked()).toEqual(["Owners' balances by age"]);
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
  expect(await screen.findAllByText("In balance")).toHaveLength(1);
  expect(select("Month").value).toBe("2025-02");
  expect(marked()).toEqual(["Balance sheet"]);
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
  expect(screen.queryByRole("navigation", { name: "Statement" })).toBeNull();
  expect(seen()).toEqual([`GET /api/associations/${ASSOCIATION_ID}/periods`]);
});

// A 404 from the statement itself is not a failure: the page says there
// are no books for that month and keeps the tabs and the month.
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
  expect(marked()).toEqual(["Income statement"]);
  // No statement arrived, so nothing says whether the month is closed,
  // and the page has no heading of a statement.
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByText("Closed")).toBeNull();
  expect(screen.queryByText("Open")).toBeNull();
  // Another statement of the same month can still be chosen.
  await userEvent.click(tab("Balance sheet"));
  expect(await screen.findAllByText("In balance")).toHaveLength(1);
  expect(screen.queryByText("No books for that month.")).toBeNull();
  // The statement says the month's state, and still names no association:
  // its one heading under the title is its own.
  expect(screen.getByText("Closed")).toBeTruthy();
  expect(
    screen.getAllByRole("heading").map((heading) => heading.textContent),
  ).toEqual(["Statements", "Balance sheet"]);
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

  // The periods arrived; now the statement fails, with the tabs and the
  // month shown.
  await vi.waitFor(() => expect(seen()).toHaveLength(3));
  const second = await screen.findByRole("alert");
  expect(second.textContent).toBe("Could not load the statement. Try again");
  expect(select("Month").value).toBe("2025-02");
  expect(marked()).toEqual(["Balance sheet"]);
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(screen.queryByRole("table")).toBeNull();
  statementFails = false;
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));

  expect(await screen.findAllByText("In balance")).toHaveLength(1);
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
  // The page has no line of links: the side navigation has the
  // associations. Its links are the six tabs of the statements and the
  // two of the month, each with the month and the statement shown.
  const main = screen.getByRole("main");
  expect(
    within(main)
      .getAllByRole("link")
      .map((link) => [link.textContent, link.getAttribute("href")]),
  ).toEqual([
    ["Balance sheet", `${PAGE}?period=2025-02&view=balance-sheet`],
    ["Income statement", `${PAGE}?period=2025-02&view=income-statement`],
    ["Owners' balances by age", `${PAGE}?period=2025-02&view=receivables`],
    ["Vendors' bills by age", `${PAGE}?period=2025-02&view=payables`],
    ["Check register", `${PAGE}?period=2025-02&view=check-register`],
    ["General ledger", `${PAGE}?period=2025-02&view=general-ledger`],
    ["Previous month", `${PAGE}?period=2025-01&view=payables`],
    ["Next month", `${PAGE}?period=2025-03&view=payables`],
  ]);
  expect(main.querySelector("p.page-links")).toBeNull();
  expect(main.querySelector("h2.association-name")).toBeNull();
});

// --- The accountant's layout (docs/specs/u6-money-pages.md) -------------------

/**
 * Takes a drawn page away and forgets what it asked, so that the next page
 * a test draws asks afresh and shows nothing of an earlier answer.
 */
function away(page: { unmount(): void }) {
  page.unmount();
  queryClient.clear();
}

/** One step back in the history, as the browser's Back is. */
function Back() {
  const navigate = useNavigate();
  return (
    <button type="button" onClick={() => navigate(-1)}>
      Back
    </button>
  );
}

/** The page with the address shown and a way one step back. */
function renderWithBack(path = PAGE) {
  return renderAt(
    path,
    <Routes>
      <Route
        path="/associations/:associationId/statements"
        element={
          <>
            <Statements />
            <Address />
            <Back />
          </>
        }
      />
    </Routes>,
  );
}

/** The six tabs, in order, with the view each has in its address: the
 * four statements, and the two reports of
 * docs/specs/b1-the-boards-monthly-list.md. */
const TABS: [string, string][] = [
  ["Balance sheet", "balance-sheet"],
  ["Income statement", "income-statement"],
  ["Owners' balances by age", "receivables"],
  ["Vendors' bills by age", "payables"],
  ["Check register", "check-register"],
  ["General ledger", "general-ledger"],
];

/** The tabs as they should be for a month, with one view marked. */
function tabsFor(month: string, shown: string) {
  return TABS.map(([words, view]) => [
    words,
    `${PAGE}?period=${month}&view=${view}`,
    view === shown ? "page" : null,
  ]);
}

/** The tabs as they are: the words, the address and the mark of each. */
function tabsShown() {
  return within(tabs())
    .getAllByRole("link")
    .map((link) => [
      link.textContent,
      link.getAttribute("href"),
      link.getAttribute("aria-current"),
    ]);
}

/** The heading of the statement shown and the lines under it, in order. */
function headLines(): (string | null)[] {
  return Array.from(
    document.querySelectorAll(".statement-view > .sheet-head > *"),
  ).map((line) => line.textContent);
}

/**
 * The class of each row of a table's body and foot, by the text of the
 * row's first cell. The style sheet draws a section's heading, a subtotal
 * and a final total by these classes.
 */
function rowClasses(tableName: string): Record<string, string> {
  const table = screen.getByRole("table", { name: tableName });
  return Object.fromEntries(
    Array.from(table.querySelectorAll("tbody tr, tfoot tr")).map((row) => [
      row.firstElementChild?.textContent ?? "",
      `${row.parentElement?.tagName} ${row.className}`.trim(),
    ]),
  );
}

/** Every table of the page is a sheet, and none carries the class a
 * packet's tables are drawn by; the page's own section carries its class. */
function expectSheets(count: number) {
  const tables = screen.getAllByRole("table");
  expect(tables).toHaveLength(count);
  for (const table of tables) {
    expect(table.className).toBe("sheet");
  }
  expect(
    screen.getByRole("heading", { level: 1 }).parentElement?.className,
  ).toBe("statements-page");
}

/** A link of the month, found in the page. */
function monthLink(name: "Previous month" | "Next month"): HTMLElement {
  return screen.getByRole("link", { name });
}

// protects=U6-9: the four statements are tabs: a `nav` named "Statement" in the page with four links in a fixed order, each to the address of its statement for the month shown, exactly one of them marked; a press asks that statement, puts its view in the address and adds an entry to the history, so that Back returns to the statement before; the links of the month keep the statement; and the page has no field that hides three of the four;
// fails_when=a tab is missing, out of order or drawn as a button with no address, its address leaves the month out, names another month or view or puts the view first, no tab or two are marked, the marked one is not the statement shown, a view that is none of the four marks another tab than the balance sheet, the field "Statement" is back, a press does not ask the statement or does not change the address, one step back does not show the statement before, or a link of the month loses the view;
// no_claim=requests are stubbed; the history is the router's own, in memory: the browser test presses Back in a browser.
test("the four statements are tabs with addresses, and Back returns to the statement before", async () => {
  const { seen } = stubFetch(statementRoutes());
  const first = renderWithBack();
  expect(await screen.findAllByText("In balance")).toHaveLength(1);

  // The nav, its four links in order, each with the month shown and its
  // view, and the balance sheet marked.
  expect(tabs().tagName).toBe("NAV");
  expect(tabsShown()).toEqual(tabsFor("2025-02", "balance-sheet"));
  // No field chooses a statement: the month is the page's one field. And
  // no tab is a button.
  expect(screen.getAllByRole("combobox")).toEqual([select("Month")]);
  expect(within(tabs()).queryByRole("button")).toBeNull();

  // A press on a tab asks that statement and puts its view in the address.
  await userEvent.click(tab("Income statement"));
  await screen.findByRole("table", { name: "Operating fund" });
  expect(address()).toBe(`${PAGE}?period=2025-02&view=income-statement`);
  expect(marked()).toEqual(["Income statement"]);
  await userEvent.click(tab("Vendors' bills by age"));
  await screen.findByText("Nothing is owed.");
  expect(address()).toBe(`${PAGE}?period=2025-02&view=payables`);
  expect(marked()).toEqual(["Vendors' bills by age"]);
  expect(seen().slice(1)).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/balance-sheet?period=2025-02`,
    `GET /api/associations/${ASSOCIATION_ID}/income-statement?period=2025-02`,
    `GET /api/associations/${ASSOCIATION_ID}/payables-aging?period=2025-02`,
  ]);

  // After two presses, one step back in the history shows the statement
  // before, with its tab marked.
  await userEvent.click(screen.getByRole("button", { name: "Back" }));
  await screen.findByRole("heading", { level: 2, name: "Income statement" });
  expect(address()).toBe(`${PAGE}?period=2025-02&view=income-statement`);
  expect(marked()).toEqual(["Income statement"]);
  // And one more the balance sheet, at the address the page was opened at.
  await userEvent.click(screen.getByRole("button", { name: "Back" }));
  await screen.findByRole("heading", { level: 2, name: "Balance sheet" });
  expect(address()).toBe(PAGE);
  expect(marked()).toEqual(["Balance sheet"]);

  // The links of the month keep the statement shown, and the tabs take
  // the month.
  await userEvent.click(tab("Income statement"));
  await screen.findByRole("heading", { level: 2, name: "Income statement" });
  expect(monthLink("Previous month").getAttribute("href")).toBe(
    `${PAGE}?period=2025-01&view=income-statement`,
  );
  expect(monthLink("Next month").getAttribute("href")).toBe(
    `${PAGE}?period=2025-03&view=income-statement`,
  );
  await userEvent.click(monthLink("Previous month"));
  await vi.waitFor(() =>
    expect(address()).toBe(`${PAGE}?period=2025-01&view=income-statement`),
  );
  expect(tabsShown()).toEqual(tabsFor("2025-01", "income-statement"));
  // January is the ledger's first month: no link to a month before it.
  expect(screen.queryByRole("link", { name: "Previous month" })).toBeNull();
  away(first);

  // Each of the four views marks its own tab, and a view that is none of
  // them the balance sheet.
  for (const [asked, words] of [
    ["balance-sheet", "Balance sheet"],
    ["income-statement", "Income statement"],
    ["receivables", "Owners' balances by age"],
    ["payables", "Vendors' bills by age"],
    ["cash-flow", "Balance sheet"],
  ]) {
    const page = renderPage(`${PAGE}?period=2025-02&view=${asked}`);
    await screen.findByRole("heading", { level: 2, name: words });
    expect(marked(), asked).toEqual([words]);
    away(page);
  }
});

// protects=U6-9: the tabs are drawn where the field was: once the periods are known, and from then on while a statement loads, when it fails and when it has no books; while the periods load, when they fail and with no ledger the page has no such `nav`;
// fails_when=the tabs are missing while a statement loads, after it failed or where the month has no books, or are drawn before the periods are known, after they failed or for an association with no ledger;
// no_claim=requests are stubbed.
test("the tabs are there once the periods are known, whatever the statement does", async () => {
  const noTabs = () =>
    expect(screen.queryByRole("navigation", { name: "Statement" })).toBeNull();

  // While the periods load there are none; once they are known the tabs
  // are there, while the statement loads.
  let answerPeriods: ((response: Response) => void) | undefined;
  let answerStatement: ((response: Response) => void) | undefined;
  stubFetch({
    [PERIODS_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerPeriods = resolve;
      }),
    [INCOME_ROUTE]: () =>
      new Promise<Response>((resolve) => {
        answerStatement = resolve;
      }),
  });
  const loading = renderPage(`${PAGE}?view=income-statement`);
  expect(screen.getByText("Loading statement…")).toBeTruthy();
  noTabs();
  await vi.waitFor(() => expect(answerPeriods).toBeDefined());
  answerPeriods?.(json(200, { items: PERIODS }));
  await vi.waitFor(() => expect(answerStatement).toBeDefined());
  expect(screen.getByText("Loading statement…")).toBeTruthy();
  expect(tabsShown()).toEqual(tabsFor("2025-02", "income-statement"));
  // The statement fails: the tabs stay.
  answerStatement?.(json(500, { detail: "boom" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Could not load the statement. Try again",
  );
  expect(tabsShown()).toEqual(tabsFor("2025-02", "income-statement"));
  away(loading);

  // The month has no books: the tabs stay.
  stubFetch({
    ...statementRoutes(),
    [PAYABLES_ROUTE]: () => json(404, { detail: "not found" }),
  });
  const noBooks = renderPage(`${PAGE}?view=payables`);
  expect(await screen.findByText("No books for that month.")).toBeTruthy();
  expect(tabsShown()).toEqual(tabsFor("2025-02", "payables"));
  away(noBooks);

  // The periods fail: no tabs.
  stubFetch({ [PERIODS_ROUTE]: () => json(500, { detail: "boom" }) });
  const failed = renderPage();
  expect(await screen.findByRole("alert")).toBeTruthy();
  noTabs();
  away(failed);

  // No ledger: no tabs.
  stubFetch({ [PERIODS_ROUTE]: () => json(404, { detail: "not found" }) });
  renderPage();
  expect(
    await screen.findByText("This association has no ledger yet."),
  ).toBeTruthy();
  noTabs();
});

/** The page alone, inside an element a test can read the whole text of. */
function draw(path: string) {
  return renderAt(
    `${PAGE}?${path}`,
    <Routes>
      <Route
        path="/associations/:associationId/statements"
        element={
          <div data-testid="page">
            <Statements />
          </div>
        }
      />
    </Routes>,
  );
}

// protects=U6-10: each statement stands under its own heading, of level 2, with the lines an accountant looks for under it: the day in full or the month and the fiscal year in words, the budget it is held against or that there is none, and the currency, said once; an open month has one line more, which paper keeps; and the page names no association and writes no day or month as stored;
// fails_when=a statement has another heading or none, a line is missing, out of order or worded otherwise, a day or a month is written as stored, the day a budget was adopted on is written in full, the line for an open month stands under a closed month or is missing under an open one, the currency is said twice or in a cell, or the association's name is written on the page;
// no_claim=requests are stubbed; that no heading of level 2 is drawn while a statement loads, fails or has no books is held by the tests of those states above.
test("each statement has its heading and its lines, in words", async () => {
  const AS_OF = "As of February 28, 2025";
  const CURRENCY = "Amounts in US dollars";
  const OPEN_MONTH = "This month is not closed. Its figures can change.";
  // What no text of the page may hold: a day or a month as stored, and
  // the association's name.
  const nothingAsStored = () => {
    const text = screen.getByTestId("page").textContent ?? "";
    expect(text).not.toMatch(/\d{4}-\d{2}/);
    expect(text).not.toContain("Abbott Townhomes");
    expect(screen.getAllByRole("heading", { level: 2 })).toHaveLength(1);
    expect(screen.getAllByText(CURRENCY)).toHaveLength(1);
  };
  stubFetch(statementRoutes());
  // The balance sheet of a closed month.
  let page = draw("period=2025-02&view=balance-sheet");
  await screen.findByText("In balance");
  expect(headLines()).toEqual(["Balance sheet", AS_OF, CURRENCY]);
  expect(
    screen.getByRole("heading", { level: 2, name: "Balance sheet" }),
  ).toBeTruthy();
  nothingAsStored();
  away(page);

  // The income statement, against a budget.
  page = draw("period=2025-02&view=income-statement");
  await screen.findByRole("table", { name: "Operating fund" });
  expect(headLines()).toEqual([
    "Income statement",
    "For February 2025 and the fiscal year to date",
    "Fiscal year January 2025 to December 2025",
    "Against the budget adopted on Jan 1, 2025",
    CURRENCY,
  ]);
  nothingAsStored();
  away(page);

  // Owners' balances by age.
  page = draw("period=2025-02&view=receivables");
  await screen.findByRole("table", { name: "Owners' balances by age" });
  expect(headLines()).toEqual(["Owners' balances by age", AS_OF, CURRENCY]);
  nothingAsStored();
  away(page);

  // Vendors' bills by age.
  page = draw("period=2025-02&view=payables");
  await screen.findByText("Nothing is owed.");
  expect(headLines()).toEqual(["Vendors' bills by age", AS_OF, CURRENCY]);
  nothingAsStored();
  expect(screen.queryByText(OPEN_MONTH)).toBeNull();
  away(page);

  // With no budget: the note stands among the heading's lines, where the
  // budget's line stood.
  stubFetch({
    ...statementRoutes(),
    [INCOME_ROUTE]: () => json(200, withoutBudget(incomeStatement())),
  });
  page = draw("period=2025-02&view=income-statement");
  await screen.findByRole("table", { name: "Operating fund" });
  expect(headLines()).toEqual([
    "Income statement",
    "For February 2025 and the fiscal year to date",
    "Fiscal year January 2025 to December 2025",
    "No budget has been adopted for this year.",
    CURRENCY,
  ]);
  expect(
    screen.getAllByText("No budget has been adopted for this year."),
  ).toHaveLength(1);
  nothingAsStored();
  away(page);

  // An open month: one line more, under the last, on each statement. The
  // answers of the file give every month a last day of the 28th.
  const MARCH = "As of March 28, 2025";
  const march = period("2025-03", false);
  stubFetch({
    ...statementRoutes(),
    [BALANCE_SHEET_ROUTE]: () => json(200, balanceSheet("2025-03")),
    [INCOME_ROUTE]: () => json(200, { ...incomeStatement(), period: march }),
    [RECEIVABLES_ROUTE]: () => json(200, { ...receivables(), period: march }),
    [PAYABLES_ROUTE]: () => json(200, { ...payables(), period: march }),
  });
  for (const [view, lines] of [
    ["balance-sheet", ["Balance sheet", MARCH, CURRENCY, OPEN_MONTH]],
    [
      "income-statement",
      [
        "Income statement",
        "For March 2025 and the fiscal year to date",
        "Fiscal year January 2025 to December 2025",
        "Against the budget adopted on Jan 1, 2025",
        CURRENCY,
        OPEN_MONTH,
      ],
    ],
    ["receivables", ["Owners' balances by age", MARCH, CURRENCY, OPEN_MONTH]],
    ["payables", ["Vendors' bills by age", MARCH, CURRENCY, OPEN_MONTH]],
  ] as const) {
    page = draw(`period=2025-03&view=${view}`);
    expect(await screen.findByText("Open"), view).toBeTruthy();
    expect(headLines(), view).toEqual(lines);
    nothingAsStored();
    away(page);
  }
});

/** The balance sheet of the file with its reserve fund alone, or with a
 * third fund after its two. */
function balanceSheetWith(funds: "one" | "three") {
  const data = balanceSheet();
  const [operating, reserve] = data.funds;
  if (!operating || !reserve) {
    throw new Error("the file's balance sheet has two funds");
  }
  if (funds === "one") {
    return { ...data, funds: [reserve] };
  }
  return {
    ...data,
    funds: [
      operating,
      reserve,
      {
        code: "roads",
        name: "Roads fund",
        assets: [{ code: "1700", name: "Roads cash", amount_cents: 250000 }],
        total_assets_cents: 250000,
        liabilities: [],
        total_liabilities_cents: 0,
        fund_balance: {
          accounts: [
            { code: "3700", name: "Roads fund balance", amount_cents: 300000 },
          ],
          prior_years_net_cents: 0,
          net_income_ytd_cents: -50000,
          end_cents: 250000,
        },
        total_liabilities_and_fund_balance_cents: 250000,
      },
    ],
  };
}

const TOTAL_LINE =
  "Total adds the funds and sets off nothing between them: what one fund owes another stands among the assets and among the liabilities.";

// protects=U6-11: under the balance sheet's one table stand, in order, the line that says what the total column is, where the table has that column, and one verdict for the whole table; with one fund there is no total column and no such line; with three funds each has its column, in the order sent; a table out of balance names the funds that are out; and a total across that a browser cannot hold exactly is shown as a statement that could not be loaded, never as money;
// fails_when=the line about the total is missing with two funds or shown with one, stands above the table or after the verdict, a column of totals is drawn for one fund, a fund's column is missing, exchanged with another's or out of the order sent, the total leaves the last fund out, "In balance" is said twice or of a table that is out, the alert names no fund or the wrong one, or a sum above the largest exact number is written into a cell;
// no_claim=requests are stubbed; the answers are the file's own, cut to one fund and grown to three; every cell of the two funds' table is written out in the balance sheet's test above.
test("the balance sheet says what its total is, has one verdict, and takes one fund or three", async () => {
  // Two funds: the table in its card, then the line, then the verdict.
  stubFetch(statementRoutes());
  let page = renderPage();
  const verdict = await screen.findByText("In balance");
  const card = screen.getByRole("table", { name: "Balance sheet" })
    .parentElement as HTMLElement;
  expect(card.className).toBe("table-card");
  const line = screen.getByText(TOTAL_LINE);
  expect(card.nextElementSibling).toBe(line);
  expect(line.nextElementSibling).toBe(verdict);
  expect(verdict.nextElementSibling).toBeNull();
  expect(verdict.className).toBe("in-balance");
  expect(screen.getAllByText("In balance")).toHaveLength(1);
  // Which rows are totals: a single rule stands above the four, and a
  // double rule under the two that must agree, the total of the assets and
  // the table's last row. An account's row and the two rows of results
  // are plain rows.
  expectSheets(1);
  expect(rowClasses("Balance sheet")).toEqual({
    Assets: "TBODY sheet-section",
    "Operating cash": "TBODY",
    "Assessments receivable": "TBODY",
    "Reserve cash": "TBODY",
    "Due from (to) operating fund": "TBODY",
    "Total assets": "TBODY sheet-subtotal sheet-total",
    Liabilities: "TBODY sheet-section",
    "Accounts payable": "TBODY",
    "Prepaid assessments": "TBODY",
    "Due to (from) reserve fund": "TBODY",
    "Accounts payable, reserve": "TBODY",
    "Total liabilities": "TBODY sheet-subtotal",
    "Fund balance": "TBODY sheet-section",
    "Operating fund balance": "TBODY",
    "Replacement fund balance": "TBODY",
    "Results of earlier years": "TBODY",
    "Net income, year to date": "TBODY",
    "Fund balance, end of month": "TBODY sheet-subtotal",
    "Total liabilities and fund balance": "TFOOT sheet-total",
  });
  away(page);

  // One fund: its column and no column of totals, and no line about one.
  stubFetch({
    ...statementRoutes(),
    [BALANCE_SHEET_ROUTE]: () => json(200, balanceSheetWith("one")),
  });
  page = renderPage();
  const alone = await screen.findByText("In balance");
  expect(headings("Balance sheet")).toEqual(["Account", "Reserve fund"]);
  expect(screen.queryByText(TOTAL_LINE)).toBeNull();
  expect(screen.queryByText(/^Total adds/)).toBeNull();
  expect(alone.previousElementSibling?.className).toBe("table-card");
  expect(rowTexts("Balance sheet", "tbody")).toEqual([
    ["Assets"],
    ["Reserve cash", "\u2013"],
    ["Due from (to) operating fund", "12,000.00"],
    ["Total assets", "12,000.00"],
    ["Liabilities"],
    ["Accounts payable, reserve", "14,500.00"],
    ["Total liabilities", "14,500.00"],
    ["Fund balance"],
    ["Replacement fund balance", "\u2013"],
    ["Results of earlier years", "1,000.00"],
    ["Net income, year to date", "(3,500.00)"],
    ["Fund balance, end of month", "(2,500.00)"],
  ]);
  expect(rowTexts("Balance sheet", "tfoot")).toEqual([
    ["Total liabilities and fund balance", "12,000.00"],
  ]);
  // A section's heading spans the table's two columns.
  expect(
    screen
      .getByRole("table", { name: "Balance sheet" })
      .querySelector("tbody th")
      ?.getAttribute("colspan"),
  ).toBe("2");
  away(page);

  // Three funds: four columns of figures, in the order sent, and the
  // third fund's figures in the totals.
  stubFetch({
    ...statementRoutes(),
    [BALANCE_SHEET_ROUTE]: () => json(200, balanceSheetWith("three")),
  });
  page = renderPage();
  await screen.findByText("In balance");
  expect(headings("Balance sheet")).toEqual([
    "Account",
    "Operating fund",
    "Reserve fund",
    "Roads fund",
    "Total",
  ]);
  const three = [
    ...rowTexts("Balance sheet", "tbody"),
    ...rowTexts("Balance sheet", "tfoot"),
  ];
  const row = (name: string) => three.find((cells) => cells[0] === name);
  expect(row("Roads cash")).toEqual([
    "Roads cash",
    "\u2013",
    "\u2013",
    "2,500.00",
    "2,500.00",
  ]);
  expect(row("Operating cash")).toEqual([
    "Operating cash",
    "138,500.00",
    "\u2013",
    "\u2013",
    "138,500.00",
  ]);
  expect(row("Total assets")).toEqual([
    "Total assets",
    "158,500.00",
    "12,000.00",
    "2,500.00",
    "173,000.00",
  ]);
  expect(row("Total liabilities")).toEqual([
    "Total liabilities",
    "17,200.00",
    "14,500.00",
    "\u2013",
    "31,700.00",
  ]);
  expect(row("Net income, year to date")).toEqual([
    "Net income, year to date",
    "41,300.00",
    "(3,500.00)",
    "(500.00)",
    "37,300.00",
  ]);
  expect(row("Total liabilities and fund balance")).toEqual([
    "Total liabilities and fund balance",
    "158,500.00",
    "12,000.00",
    "2,500.00",
    "173,000.00",
  ]);
  // The roads fund's accounts stand after the reserve fund's, in each
  // section.
  expect(three.map((cells) => cells[0])).toEqual([
    "Assets",
    "Operating cash",
    "Assessments receivable",
    "Reserve cash",
    "Due from (to) operating fund",
    "Roads cash",
    "Total assets",
    "Liabilities",
    "Accounts payable",
    "Prepaid assessments",
    "Due to (from) reserve fund",
    "Accounts payable, reserve",
    "Total liabilities",
    "Fund balance",
    "Operating fund balance",
    "Replacement fund balance",
    "Roads fund balance",
    "Results of earlier years",
    "Net income, year to date",
    "Fund balance, end of month",
    "Total liabilities and fund balance",
  ]);
  expect(screen.getByText(TOTAL_LINE)).toBeTruthy();
  away(page);

  // The operating fund out by a cent: one alert that names it, and no
  // "In balance". Both funds out: both are named, with a comma between.
  stubFetch({
    ...statementRoutes(),
    [BALANCE_SHEET_ROUTE]: () => json(200, balanceSheet("2025-02", 15849999)),
  });
  page = renderPage();
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("Out of balance: Operating fund");
  expect(alert.previousElementSibling).toBe(screen.getByText(TOTAL_LINE));
  expect(screen.queryByText("In balance")).toBeNull();
  away(page);
  const both = balanceSheet("2025-02", 15849999);
  const second = both.funds[1];
  if (second) {
    second.total_assets_cents = 1200001;
  }
  stubFetch({
    ...statementRoutes(),
    [BALANCE_SHEET_ROUTE]: () => json(200, both),
  });
  page = renderPage();
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Out of balance: Operating fund, Reserve fund",
  );
  expect(screen.queryByText("In balance")).toBeNull();
  away(page);

  // Two amounts the server may each send, whose sum across the funds a
  // browser cannot hold exactly: the statement could not be loaded. The
  // tabs and the month stay.
  const tooLarge = balanceSheet();
  for (const fund of tooLarge.funds) {
    fund.total_assets_cents = 9007199254740991;
    fund.total_liabilities_and_fund_balance_cents = 9007199254740991;
  }
  stubFetch({
    ...statementRoutes(),
    [BALANCE_SHEET_ROUTE]: () => json(200, tooLarge),
  });
  renderPage();
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Could not load the statement. Try again",
  );
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText("In balance")).toBeNull();
  expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
  expect(marked()).toEqual(["Balance sheet"]);
  expect(select("Month").value).toBe("2025-02");
});

// protects=U6-13: the three other statements keep their shape: the income statement a section and a table for each fund, owners' balances by age one table that scrolls inside a card of its own, with its two counts above it and its verdict under it, and vendors' bills by age a section for each fund with its own verdict inside it;
// fails_when=the income statement's funds are drawn side by side or a fund loses its section or its table's name, the owners' table is not in a card of its own or the page's wrapper is drawn as that card, the counts or the verdict of the owners stand inside the card, a fund of the vendors' bills loses its section or its verdict leaves it, or a difference that a browser cannot hold exactly is written into a cell;
// no_claim=requests are stubbed; every cell of the three is written out in their own tests above, with a negative in parentheses, a zero as a dash and the cells of a year with no budget empty.
test("the three other statements keep their shape", async () => {
  stubFetch(statementRoutes());
  // The income statement: a section and a table for each fund.
  let page = renderPage(`${PAGE}?view=income-statement`);
  await screen.findByRole("table", { name: "Operating fund" });
  expect(
    screen
      .getAllByRole("heading", { level: 3 })
      .map((heading) => heading.textContent),
  ).toEqual(["Operating fund", "Reserve fund"]);
  expect(screen.getAllByRole("table")).toHaveLength(2);
  for (const name of ["Operating fund", "Reserve fund"]) {
    const section = fundSection(name);
    expect(section.tagName, name).toBe("SECTION");
    expect(section.className, name).toBe("statement-fund");
    expect(within(section).getByRole("table", { name }), name).toBeTruthy();
    expect(within(section).queryByText(/with the books|In balance/)).toBeNull();
  }
  // Which rows are totals: a single rule above the two totals of a fund,
  // and a single and a double rule on its net income, in the table's foot.
  expectSheets(2);
  expect(rowClasses("Operating fund")).toEqual({
    Assessments: "TBODY",
    "Total revenue": "TBODY sheet-subtotal",
    Landscaping: "TBODY",
    Pool: "TBODY",
    "Total expenses": "TBODY sheet-subtotal",
    "Net income": "TFOOT sheet-total",
  });
  expect(rowClasses("Reserve fund")).toEqual({
    "Reserve assessments": "TBODY",
    "Total revenue": "TBODY sheet-subtotal",
    "Total expenses": "TBODY sheet-subtotal",
    "Net income": "TFOOT sheet-total",
  });
  expect(document.querySelector(".table-card")).toBeNull();
  away(page);

  // Owners' balances by age: the counts, the table in a card of its own,
  // and the verdict, each a direct child of the statement's wrapper.
  page = renderPage(`${PAGE}?view=receivables`);
  const owners = await screen.findByRole("table", {
    name: "Owners' balances by age",
  });
  const card = owners.parentElement as HTMLElement;
  expect(card.tagName).toBe("DIV");
  expect(card.className).toBe("table-card");
  const wrapper = card.parentElement as HTMLElement;
  expect(wrapper.className).toBe("statement-view statement-receivables");
  expect(
    Array.from(wrapper.children).map((part) => [part.tagName, part.className]),
  ).toEqual([
    ["DIV", "sheet-head"],
    ["P", "statement-note"],
    ["DIV", "table-card"],
    ["P", "in-balance"],
  ]);
  expect(card.previousElementSibling?.textContent).toBe(
    "Units that owe: 2. Units in credit: 1.",
  );
  expect(card.nextElementSibling?.textContent).toBe("Agrees with the books");
  expectSheets(1);
  expect(rowClasses("Owners' balances by age")).toEqual({
    "101": "TBODY",
    "102": "TBODY",
    "103": "TBODY",
    Total: "TFOOT sheet-total",
  });
  away(page);

  // Vendors' bills by age: a section for each fund, its verdict inside it.
  page = renderPage(`${PAGE}?view=payables`);
  await screen.findByText("Nothing is owed.");
  for (const name of ["Operating fund", "Reserve fund"]) {
    const section = fundSection(name);
    expect(section.className, name).toBe("statement-fund");
    expect(section.lastElementChild?.textContent, name).toBe(
      "Agrees with the books",
    );
    expect(section.lastElementChild?.className, name).toBe("in-balance");
  }
  expect(
    within(fundSection("Reserve fund")).getByText("Nothing is owed.")
      .nextElementSibling?.textContent,
  ).toBe("Agrees with the books");
  expectSheets(1);
  expect(rowClasses("Operating fund")).toEqual({
    "Acme Plumbing": "TBODY",
    Total: "TFOOT sheet-total",
  });
  away(page);

  // An actual and a budget the server may each send, whose difference a
  // browser cannot hold exactly: the statement could not be loaded.
  const tooLarge = incomeStatement();
  const operating = tooLarge.funds[0];
  if (operating) {
    operating.net.month_actual_cents = 9007199254740991;
    operating.net.month_budget_cents = -1;
  }
  stubFetch({
    ...statementRoutes(),
    [INCOME_ROUTE]: () => json(200, tooLarge),
  });
  renderPage(`${PAGE}?view=income-statement`);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Could not load the statement. Try again",
  );
  expect(screen.queryByRole("table")).toBeNull();
});

// protects=U6-14: on the Statements page money is written in one way: no cell of a figure holds a minus sign or a dollar sign, and every cell under a column of a statement holds a figure or a dash, but for the budget and difference cells of a year with no budget, which stay empty;
// fails_when=on one of the four statements a figure's cell holds a hyphen, a minus sign or a dollar sign, a zero is left as an empty cell, a cell holds anything but a figure or a dash, or, with no budget, a budget or a difference cell holds a figure or an actual is left empty;
// no_claim=requests are stubbed; the answers of the tests above, which hold a negative and a zero in each statement but the vendors'; that the page names no other way of writing money is read from its source by money.test.ts.
test("no figure of the Statements page has a minus sign or a dollar sign, and none is left empty", async () => {
  const FIGURE = /^(\u2013|\(?\d{1,3}(,\d{3})*\.\d{2}\)?)$/;
  /** Every figure's cell of the page: how many, after each was read. */
  const figures = (allowEmpty: (cell: Element) => boolean) => {
    const cells = Array.from(document.querySelectorAll("td.number"));
    for (const cell of cells) {
      const text = cell.textContent ?? "";
      expect(text).not.toMatch(/[-\u2212$]/);
      if (!(text === "" && allowEmpty(cell))) {
        expect(text).toMatch(FIGURE);
      }
      // A figure in parentheses holds its closing parenthesis in an
      // element of its own, the last of the cell, which the style sheet
      // hangs to the right of the column's edge; no other cell holds one.
      const hung = Array.from(cell.querySelectorAll("span.hang"));
      if (text.endsWith(")")) {
        expect(hung.map((part) => part.textContent)).toEqual([")"]);
        expect(cell.lastChild).toBe(hung[0]);
      } else {
        expect(hung).toEqual([]);
      }
    }
    // Every cell of a table's body and foot but the first of its row is a
    // figure's cell.
    expect(
      document.querySelectorAll(
        "tbody td:not(:first-child), tfoot td:not(:first-child)",
      ),
    ).toHaveLength(cells.length);
    return cells.length;
  };
  const never = () => false;

  stubFetch(statementRoutes());
  let page = renderPage();
  await screen.findByText("In balance");
  // Sixteen rows of three figures.
  expect(figures(never)).toBe(16 * 3);
  away(page);

  page = renderPage(`${PAGE}?view=income-statement`);
  await screen.findByRole("table", { name: "Operating fund" });
  // Six rows and four rows, of seven figures.
  expect(figures(never)).toBe((6 + 4) * 7);
  away(page);

  page = renderPage(`${PAGE}?view=receivables`);
  await screen.findByRole("table", { name: "Owners' balances by age" });
  expect(figures(never)).toBe(4 * 6);
  away(page);

  page = renderPage(`${PAGE}?view=payables`);
  await screen.findByText("Nothing is owed.");
  expect(figures(never)).toBe(2 * 5);
  away(page);

  // With no budget: the two actuals of a row hold a figure or a dash, and
  // its five other cells are empty.
  stubFetch({
    ...statementRoutes(),
    [INCOME_ROUTE]: () => json(200, withoutBudget(incomeStatement())),
  });
  renderPage(`${PAGE}?view=income-statement`);
  await screen.findByRole("table", { name: "Operating fund" });
  const actual = (cell: Element) =>
    [1, 4].includes(
      Array.from(cell.parentElement?.children ?? []).indexOf(cell),
    );
  expect(figures((cell) => !actual(cell))).toBe((6 + 4) * 7);
  for (const cell of Array.from(document.querySelectorAll("td.number"))) {
    expect(cell.textContent === "", cell.parentElement?.textContent ?? "").toBe(
      !actual(cell),
    );
  }
});

// --- The two reports and the table as a file ---------------------------------
// (docs/specs/b1-the-boards-monthly-list.md)

type RegisterData = components["schemas"]["CheckRegisterOut"];
type LedgerData = components["schemas"]["GeneralLedgerOut"];

const REGISTER_ROUTE = `${BASE}/check-register`;
const LEDGER_ROUTE = `${BASE}/general-ledger`;

// A check register of one payment from the operating account, and a
// general ledger of one account with that line: what the two new tabs
// draw here. Their own sheets are held by ledgerSheets.test.tsx.
function register(label = "2025-02"): RegisterData {
  return {
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    period: period(label, label !== "2025-03"),
    complete: true,
    max_lines: 10000,
    accounts: [
      {
        fund: { code: "operating", name: "Operating fund" },
        account: { code: "1000", name: "Operating cash" },
        bank_account: null,
        count: 1,
        total_cents: 105874,
        lines: [
          {
            id: "01960000-0000-7000-8000-0000000000d1",
            entry_date: `${label}-10`,
            kind: "bank_item",
            method: null,
            check_number: null,
            reference: null,
            payee: null,
            invoice_number: null,
            description: null,
            memo: "Monthly service fee",
            amount_cents: 105874,
          },
        ],
      },
    ],
  };
}

function ledger(label = "2025-02"): LedgerData {
  return {
    association: { id: ASSOCIATION_ID, name: "Abbott Townhomes" },
    period: period(label, label !== "2025-03"),
    complete: true,
    max_lines: 10000,
    funds: [
      {
        code: "operating",
        name: "Operating fund",
        debit_cents: 0,
        credit_cents: 105874,
        accounts: [
          {
            code: "1000",
            name: "Operating cash",
            type: "asset",
            opening_debit_cents: 200000,
            opening_credit_cents: 0,
            debit_cents: 0,
            credit_cents: 105874,
            closing_debit_cents: 94126,
            closing_credit_cents: 0,
            lines: [
              {
                id: "01960000-0000-7000-8000-0000000000d2",
                entry_date: `${label}-10`,
                memo: "Monthly service fee",
                unit_label: null,
                vendor_name: null,
                debit_cents: 0,
                credit_cents: 105874,
                posted_by: "system",
              },
            ],
          },
        ],
      },
    ],
  };
}

/** The month a request asks for. */
function monthOf(request: Request): string {
  return new URL(request.url).searchParams.get("period") ?? "";
}

/** The six readings of the page, each answering 200 for the month asked:
 * the four statements as `statementRoutes` answers them, and the two
 * reports. */
function sixRoutes() {
  return {
    ...statementRoutes(),
    [REGISTER_ROUTE]: (request: Request) =>
      json(200, register(monthOf(request))),
    [LEDGER_ROUTE]: (request: Request) => json(200, ledger(monthOf(request))),
  };
}

/** The row of the button, or null where the page draws none. */
function tools(): HTMLElement | null {
  return document.querySelector("div.table-tools");
}

function downloadButton(): HTMLElement | null {
  return screen.queryByRole("button", { name: "Download CSV" });
}

// protects=B1-12: the check register and the general ledger are the fifth and the sixth tab of the Statements page, with addresses as the four statements have them: the `nav` named "Statement" holds six links in a fixed order, each to its view for the month shown, exactly one of them marked; a press on a new tab asks that tab's reading for the month and nothing else; the month's two links keep the view; and no field chooses a statement;
// fails_when=a new tab is missing, out of order or a button with no address, its address leaves the month out, names another month or view or puts the view first, no tab or two are marked for one of the six views, a view that is none of them marks another tab than the balance sheet, `chooseView` does not know one of the two or no longer answers as it did, a press on a new tab asks another reading, no reading, a reading with no month, or a second request, a link of the month loses the view, or the page has a field named "Statement";
// no_claim=requests are stubbed; the history is the router's own, in memory.
test("the check register and the general ledger are the fifth and the sixth tab, with addresses", async () => {
  expect(chooseView("check-register")).toBe("check-register");
  expect(chooseView("general-ledger")).toBe("general-ledger");
  // Every answer of `chooseView` that was held before stands.
  expect(chooseView(null)).toBe("balance-sheet");
  expect(chooseView("")).toBe("balance-sheet");
  expect(chooseView("trial-balance")).toBe("balance-sheet");
  expect(chooseView("Payables")).toBe("balance-sheet");
  expect(chooseView("payables")).toBe("payables");
  expect(chooseView("receivables")).toBe("receivables");
  expect(chooseView("income-statement")).toBe("income-statement");
  expect(chooseView("Check-register")).toBe("balance-sheet");
  expect(chooseView("check register")).toBe("balance-sheet");

  const { seen } = stubFetch(sixRoutes());
  const first = renderWithBack();
  expect(await screen.findAllByText("In balance")).toHaveLength(1);
  // Six links, in order, each with the month shown and its view.
  expect(tabsShown()).toEqual([
    ["Balance sheet", `${PAGE}?period=2025-02&view=balance-sheet`, "page"],
    ["Income statement", `${PAGE}?period=2025-02&view=income-statement`, null],
    [
      "Owners' balances by age",
      `${PAGE}?period=2025-02&view=receivables`,
      null,
    ],
    ["Vendors' bills by age", `${PAGE}?period=2025-02&view=payables`, null],
    ["Check register", `${PAGE}?period=2025-02&view=check-register`, null],
    ["General ledger", `${PAGE}?period=2025-02&view=general-ledger`, null],
  ]);
  expect(within(tabs()).queryByRole("button")).toBeNull();
  // No field chooses a statement: the month is the page's one field.
  expect(screen.getAllByRole("combobox")).toEqual([select("Month")]);
  expect(screen.queryByRole("combobox", { name: "Statement" })).toBeNull();
  expect(screen.getByLabelText("Statement")).toBe(tabs());

  // A press on each new tab asks that tab's reading with the month, and
  // no other request.
  let asked = seen().length;
  await userEvent.click(tab("Check register"));
  await screen.findByRole("heading", { level: 2, name: "Check register" });
  expect(address()).toBe(`${PAGE}?period=2025-02&view=check-register`);
  expect(marked()).toEqual(["Check register"]);
  expect(seen().slice(asked)).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/check-register?period=2025-02`,
  ]);
  asked = seen().length;
  await userEvent.click(tab("General ledger"));
  await screen.findByRole("heading", { level: 2, name: "General ledger" });
  expect(address()).toBe(`${PAGE}?period=2025-02&view=general-ledger`);
  expect(marked()).toEqual(["General ledger"]);
  expect(seen().slice(asked)).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/general-ledger?period=2025-02`,
  ]);
  // The month's state is the answer's.
  expect(screen.getByText("Closed")).toBeTruthy();

  // One step back shows the tab before.
  await userEvent.click(screen.getByRole("button", { name: "Back" }));
  await screen.findByRole("heading", { level: 2, name: "Check register" });
  expect(marked()).toEqual(["Check register"]);

  // The month's two links keep the view, and the tabs take the month.
  expect(monthLink("Previous month").getAttribute("href")).toBe(
    `${PAGE}?period=2025-01&view=check-register`,
  );
  expect(monthLink("Next month").getAttribute("href")).toBe(
    `${PAGE}?period=2025-03&view=check-register`,
  );
  asked = seen().length;
  await userEvent.click(monthLink("Next month"));
  await screen.findByText("For March 2025");
  expect(address()).toBe(`${PAGE}?period=2025-03&view=check-register`);
  expect(tabsShown()).toEqual(tabsFor("2025-03", "check-register"));
  expect(seen().slice(asked)).toEqual([
    `GET /api/associations/${ASSOCIATION_ID}/check-register?period=2025-03`,
  ]);
  expect(screen.getByText("Open")).toBeTruthy();
  // The field of the month keeps the view as well.
  await userEvent.selectOptions(select("Month"), "January 2025");
  await screen.findByText("For January 2025");
  expect(address()).toBe(`${PAGE}?period=2025-01&view=check-register`);
  away(first);

  // Each of the six views marks its own tab, and a view that is none of
  // them the balance sheet.
  for (const [asked, words] of [
    ["balance-sheet", "Balance sheet"],
    ["income-statement", "Income statement"],
    ["receivables", "Owners' balances by age"],
    ["payables", "Vendors' bills by age"],
    ["check-register", "Check register"],
    ["general-ledger", "General ledger"],
    ["cash-flow", "Balance sheet"],
    ["register", "Balance sheet"],
  ]) {
    const page = renderPage(`${PAGE}?period=2025-02&view=${asked}`);
    await screen.findByRole("heading", { level: 2, name: words });
    expect(marked(), asked).toEqual([words]);
    expect(tabsShown(), asked).toEqual(
      tabsFor(
        "2025-02",
        TABS.some(([, view]) => view === asked)
          ? (asked ?? "")
          : "balance-sheet",
      ),
    );
    away(page);
  }
});

// protects=B1-12: while a report loads, when it failed and where the month has no books the page says what it says for a statement, with the six tabs still there;
// fails_when=on one of the two new tabs the page shows another text than "Loading statement…", "Could not load the statement." with "Try again", or "No books for that month.", the tabs are gone, a heading of level 2 or a table is drawn, or "Try again" does not ask the report again;
// no_claim=requests are stubbed.
test("a report that loads, fails or has no books says what a statement says", async () => {
  for (const [view, route] of [
    ["check-register", REGISTER_ROUTE],
    ["general-ledger", LEDGER_ROUTE],
  ] as const) {
    let answer: ((response: Response) => void) | undefined;
    const { seen } = stubFetch({
      [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
      [route]: () =>
        new Promise<Response>((resolve) => {
          answer = resolve;
        }),
    });
    let page = renderPage(`${PAGE}?view=${view}`);
    await vi.waitFor(() => expect(answer).toBeDefined());
    expect(screen.getByText("Loading statement…")).toBeTruthy();
    expect(tabsShown(), view).toEqual(tabsFor("2025-02", view));
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
    expect(tools()).toBeNull();
    // It failed: the statement's alert, and "Try again" asks it again.
    answer?.(json(500, { detail: "figure too large" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe("Could not load the statement. Try again");
    expect(tabsShown(), view).toEqual(tabsFor("2025-02", view));
    expect(screen.queryByRole("table")).toBeNull();
    expect(tools()).toBeNull();
    const asked = seen().length;
    await userEvent.click(
      within(alert).getByRole("button", { name: "Try again" }),
    );
    await vi.waitFor(() => expect(seen()).toHaveLength(asked + 1));
    expect(seen().at(-1)).toBe(
      `GET /api/associations/${ASSOCIATION_ID}/${view}?period=2025-02`,
    );
    away(page);

    // No books for the month.
    stubFetch({
      [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
      [route]: () => json(404, { detail: "not found" }),
    });
    page = renderPage(`${PAGE}?view=${view}`);
    expect(await screen.findByText("No books for that month.")).toBeTruthy();
    expect(tabsShown(), view).toEqual(tabsFor("2025-02", view));
    expect(screen.queryByRole("heading", { level: 2 })).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(tools()).toBeNull();
    away(page);
  }
});

/** The file each of the six tabs hands over: the report its name holds,
 * a text of the tab that is there once it is drawn, and its rows for the
 * month's answer. */
const FILES: [string, string, string, (label: string) => CsvTable][] = [
  [
    "balance-sheet",
    "balance-sheet",
    "Total assets",
    (label) => balanceSheetCsv(balanceSheet(label)),
  ],
  [
    "income-statement",
    "income-statement",
    "Total revenue",
    () => incomeStatementCsv(incomeStatement()),
  ],
  [
    "receivables",
    "owners-balances-by-age",
    "Agrees with the books",
    () => receivablesCsv(receivables()),
  ],
  [
    "payables",
    "vendors-bills-by-age",
    "Nothing is owed.",
    () => payablesCsv(payables()),
  ],
  [
    "check-register",
    "check-register",
    "1 payment",
    (label) => checkRegisterCsv(register(label)),
  ],
  [
    "general-ledger",
    "general-ledger",
    "Opening balance",
    (label) => generalLedgerCsv(ledger(label)),
  ],
];

// protects=B1-11: each of the six tabs can be taken away as a file: the button "Download CSV" stands in a row of its own, directly after the row of the month and directly before the statement, and a press hands over one file, made in the page from the answer the page holds: its name says the association, the report and the month shown, its bytes are the writer's for that answer's rows, and nothing is asked of the server;
// fails_when=on one of the six tabs the row is missing, is a child of the row of the month or of `div.statement-view`, stands elsewhere or holds anything but the button, the month's state is no longer the last child of the row of the month, a press sends a request, hands over no file or two, a name with another report or month, or bytes other than `csvBytes` gives the rows of `reportCsv.ts` for the answer shown, or the file after another month is chosen is the first month's;
// no_claim=requests are stubbed and the hand-over is this file's own function: that a browser saves a file is held by the browser test. What each file's rows hold is held by reportCsv.test.tsx.
test("each of the six tabs hands over the file of the answer shown, from a row of its own", async () => {
  for (const [view, report, ready, rows] of FILES) {
    const { seen } = stubFetch({
      ...sixRoutes(),
      [BALANCE_SHEET_ROUTE]: (request: Request) =>
        json(200, balanceSheet(monthOf(request))),
    });
    const page = renderPage(`${PAGE}?view=${view}`);
    await screen.findAllByText(ready);

    // The row: directly after the row of the month and no child of it,
    // directly before the statement and no child of it.
    const row = tools() as HTMLElement;
    expect(row, view).not.toBeNull();
    const filters = select("Month").closest(".filters") as HTMLElement;
    const statement = document.querySelector(".statement-view") as HTMLElement;
    expect(row.previousElementSibling, view).toBe(filters);
    expect(row.nextElementSibling, view).toBe(statement);
    expect(filters.contains(row) || statement.contains(row), view).toBe(false);
    expect(Array.from(row.children), view).toEqual([downloadButton()]);
    expect(document.querySelectorAll("div.table-tools")).toHaveLength(1);
    expect(filters.lastElementChild?.textContent, view).toBe("Closed");

    const asked = seen().length;
    await userEvent.click(downloadButton() as HTMLElement);
    expect(handed.files, view).toHaveLength(1);
    expect(handed.files[0]?.name, view).toBe(
      `abbott-townhomes-${report}-2025-02.csv`,
    );
    const february = rows("2025-02");
    expect(Array.from(handed.files[0]?.bytes ?? []), view).toEqual(
      Array.from(csvBytes(february.columns, february.rows)),
    );
    expect(february.rows.length, view).toBeGreaterThan(1);
    expect(seen(), view).toHaveLength(asked);
    expect(screen.queryByRole("alert"), view).toBeNull();
    handed.files.length = 0;
    away(page);
  }

  // Another month is chosen: a press hands over that month's file. The
  // balance sheet of March is the open month's.
  const { seen } = stubFetch({
    ...sixRoutes(),
    [BALANCE_SHEET_ROUTE]: (request: Request) =>
      json(200, balanceSheet(monthOf(request))),
  });
  renderPage(`${PAGE}?view=general-ledger`);
  await screen.findByText("For February 2025");
  await userEvent.click(monthLink("Next month"));
  await screen.findByText("For March 2025");
  let asked = seen().length;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files.map((file) => file.name)).toEqual([
    "abbott-townhomes-general-ledger-2025-03.csv",
  ]);
  const march = generalLedgerCsv(ledger("2025-03"));
  expect(Array.from(handed.files[0]?.bytes ?? [])).toEqual(
    Array.from(csvBytes(march.columns, march.rows)),
  );
  expect(seen()).toHaveLength(asked);
  // And another tab's file is that tab's, for the month then shown.
  await userEvent.click(tab("Balance sheet"));
  await screen.findByText("Total assets");
  asked = seen().length;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files.map((file) => file.name)).toEqual([
    "abbott-townhomes-general-ledger-2025-03.csv",
    "abbott-townhomes-balance-sheet-2025-03.csv",
  ]);
  const sheet = balanceSheetCsv(balanceSheet("2025-03"));
  expect(Array.from(handed.files[1]?.bytes ?? [])).toEqual(
    Array.from(csvBytes(sheet.columns, sheet.rows)),
  );
  expect(seen()).toHaveLength(asked);
});

// protects=B1-11: the row of the button is drawn with its button and never without it, where the page shows a table that has a row to write: not while the page loads, when a read failed, with no ledger, with no books for the month, for owners' balances with no unit and for vendors' bills with nothing owed in any fund;
// fails_when=the row or the button is drawn while the periods or a statement load, after either failed, for an association with no ledger, for a month with no books, where no unit owes or is in credit, or where no fund owes a vendor; or the row is drawn there empty;
// no_claim=requests are stubbed; the two reports past their limit and a register with no payment are held by ledgerSheets.test.tsx.
test("no button where the page shows no table or the table has no row", async () => {
  const none = () => {
    expect(tools()).toBeNull();
    expect(downloadButton()).toBeNull();
    expect(document.querySelector(".table-tools")).toBeNull();
  };

  // While the periods load, and then while the statement loads.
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
  let page = renderPage();
  expect(screen.getByText("Loading statement…")).toBeTruthy();
  none();
  await vi.waitFor(() => expect(answerPeriods).toBeDefined());
  answerPeriods?.(json(200, { items: PERIODS }));
  await vi.waitFor(() => expect(answerStatement).toBeDefined());
  expect(tabs()).toBeTruthy();
  none();
  // The statement arrives: the row is there.
  answerStatement?.(json(200, balanceSheet()));
  expect(await screen.findAllByText("In balance")).toHaveLength(1);
  expect(tools()?.contains(downloadButton())).toBe(true);
  away(page);

  // A statement that failed; the periods that failed; no ledger; no books
  // for the month.
  const states: [string, Record<string, () => Response>, string][] = [
    [
      "a statement that failed",
      {
        [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
        [BALANCE_SHEET_ROUTE]: () => json(500, { detail: "Server error" }),
      },
      "Could not load the statement.",
    ],
    [
      "the periods that failed",
      { [PERIODS_ROUTE]: () => json(500, { detail: "Server error" }) },
      "Could not load the statement.",
    ],
    [
      "no ledger",
      { [PERIODS_ROUTE]: () => json(404, { detail: "not found" }) },
      "This association has no ledger yet.",
    ],
    [
      "no books for the month",
      {
        [PERIODS_ROUTE]: () => json(200, { items: PERIODS }),
        [BALANCE_SHEET_ROUTE]: () => json(404, { detail: "not found" }),
      },
      "No books for that month.",
    ],
  ];
  for (const [name, routes, words] of states) {
    stubFetch(routes);
    page = renderPage();
    expect(await screen.findByText(words, { exact: false }), name).toBeTruthy();
    none();
    away(page);
  }

  // Owners' balances with no unit: the two counts and the verdict, no
  // table and no button.
  const empty: ReceivablesData = {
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
    receivable_account_cents: 0,
    prepaid_account_cents: 0,
  };
  stubFetch({
    ...statementRoutes(),
    [RECEIVABLES_ROUTE]: () => json(200, empty),
  });
  page = renderPage(`${PAGE}?view=receivables`);
  expect(
    await screen.findByText("No unit owes and none is in credit."),
  ).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  none();
  away(page);

  // Vendors' bills with nothing owed in any fund.
  const nothing = payables();
  for (const fund of nothing.funds) {
    fund.items = [];
    fund.totals = {
      days_0_30_cents: 0,
      days_31_60_cents: 0,
      days_61_90_cents: 0,
      days_over_90_cents: 0,
      owed_cents: 0,
    };
    fund.payable_account_cents = 0;
  }
  stubFetch({
    ...statementRoutes(),
    [PAYABLES_ROUTE]: () => json(200, nothing),
  });
  page = renderPage(`${PAGE}?view=payables`);
  expect(await screen.findAllByText("Nothing is owed.")).toHaveLength(2);
  expect(screen.queryByRole("table")).toBeNull();
  none();
  away(page);

  // One fund owes: the row is there.
  stubFetch(statementRoutes());
  renderPage(`${PAGE}?view=payables`);
  await screen.findByText("Nothing is owed.");
  expect(tools()?.contains(downloadButton())).toBe(true);
});

// protects=B1-11: where the file cannot be handed over the page says so, beside the button in its row, and nothing else on the page changes;
// fails_when=a hand-over that throws leaves the page with no word of it, says it outside the button's row, in other words or as no alert, takes the statement's table away, sends a request, or the words stay when another tab or another month is shown;
// no_claim=requests are stubbed and the hand-over is this file's own function, which throws; a cell the writer refuses is held on the two reports by ledgerSheets.test.tsx.
test("a hand-over that throws is said beside the button, and the statement stays", async () => {
  const { seen } = stubFetch(sixRoutes());
  renderPage(`${PAGE}?view=receivables`);
  const table = await screen.findByRole("table", {
    name: "Owners' balances by age",
  });
  const before = rowTexts("Owners' balances by age", "tbody");
  const asked = seen().length;
  handed.fails = true;
  await userEvent.click(downloadButton() as HTMLElement);
  expect(handed.files).toEqual([]);
  const alert = screen.getByRole("alert");
  expect(alert.textContent).toBe("Could not make the file.");
  expect(alert.parentElement).toBe(tools());
  expect(alert.previousElementSibling).toBe(downloadButton());
  expect(Array.from(tools()?.children ?? [], (part) => part.tagName)).toEqual([
    "BUTTON",
    "P",
  ]);
  expect(screen.getByRole("table", { name: "Owners' balances by age" })).toBe(
    table,
  );
  expect(rowTexts("Owners' balances by age", "tbody")).toEqual(before);
  expect(screen.getByText("Agrees with the books")).toBeTruthy();
  expect(seen()).toHaveLength(asked);
  // Another tab is shown: its row says nothing of the file before.
  await userEvent.click(tab("Balance sheet"));
  await screen.findByText("Total assets");
  expect(screen.queryByRole("alert")).toBeNull();
  expect(downloadButton()).not.toBeNull();
});

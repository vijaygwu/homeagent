// The four shared tables of `statementTables.tsx`, each drawn alone
// (docs/specs/u6-money-pages.md, U6-12 and U6-15).
//
// A board packet of content_version 1 is drawn with these tables, and the
// Statements page no longer is: since `u6` the page draws tables of its
// own, from `statementSheets.tsx`. What the page's test held of the shared
// tables until then is held here, word for word, from the same answers:
// a zero as an empty cell, a negative with a leading minus sign, a day and
// a month as stored, a section and a table for each fund, and each
// verdict. Each test says which lines of `Statements.test.tsx`, as it was
// on the commit the branch was cut from, it took its claims from.
//
// The last test holds the page's balance sheet, with its funds side by
// side, to the shared one and to the answer, cell for cell.
import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import {
  type BalanceSheetData,
  balanceSheet,
  incomeStatement,
  payables,
  type ReceivablesData,
  receivables,
  withoutBudget,
} from "../test/statements";
import sampleText from "./board-packet-v1.sample.json?raw";
import {
  balanceSheetOf,
  BalanceSheet as PageBalanceSheet,
} from "./statementSheets";
import {
  BalanceSheet,
  IncomeStatement,
  Payables,
  Receivables,
} from "./statementTables";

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

// protects=U6-15 and packet rule 2: each shared table tells a person when something does not agree, as it did when the Statements page drew it: a fund out of balance by a cent, a difference with its sign, owners' credit a cent away from the prepaid account, and a fund that lists no bill and still owes;
// fails_when=a shared table shows a wrong difference, hides a minus sign, or stays silent when out of balance or when it does not agree with the books;
// no_claim=each component is drawn alone, from the answers the page's test has; taken from Statements.test.tsx:386-466 (`test_statements_page_views`).
test("the shared tables say when something does not agree, and keep the minus sign", () => {
  // The balance sheet: one fund is out of balance by a cent, the other is
  // in balance. A loss and a fund balance below zero keep their minus sign.
  const lopsided = render(
    <BalanceSheet data={balanceSheet("2025-02", 15849999)} />,
  );
  const operating = fundSection("Operating fund");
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
  lopsided.unmount();

  // The income statement: a difference is the actual less the budget, with
  // its sign, and a zero is an empty cell.
  const income = render(<IncomeStatement data={incomeStatement()} />);
  expect(screen.getByText("Fiscal year 2025-01 to 2025-12")).toBeTruthy();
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
  income.unmount();

  // Owners' balances by age: the total in credit is a cent away from the
  // prepaid account, and the table says so as an alert.
  const disagreeing = receivables();
  disagreeing.prepaid_account_cents = 49999;
  const owners = render(<Receivables data={disagreeing} />);
  expect(
    screen.getByRole("table", { name: "Owners' balances by age" }),
  ).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toBe(
    "Does not agree with the books",
  );
  expect(screen.queryByText("Agrees with the books")).toBeNull();
  owners.unmount();

  // Vendors' bills by age: the reserve fund lists nothing and its payable
  // account is not zero, so it is the fund that does not agree.
  render(<Payables data={payables(1)} />);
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

// protects=U6-15 and packet rule 2: the shared balance sheet is one section and one table for each fund, one after another, with a column of amounts, a zero as an empty cell, a negative with a minus sign, the day as stored and each fund's own verdict, which is how a packet of version 1 shows it;
// fails_when=the funds are drawn side by side, a row is missing, out of order or holds another amount, a zero is written out or as a dash, a negative loses its minus sign, the day is written in words, or a fund has no verdict;
// no_claim=the component is drawn alone, from the answer the page's test has; taken from Statements.test.tsx:503, :516 and :555-606 ("shows a loading state…" and "shows the balance sheet of the latest closed month, fund by fund").
test("the shared balance sheet is a section and a table for each fund", () => {
  render(<BalanceSheet data={balanceSheet()} />);

  expect(screen.getAllByText("In balance")).toHaveLength(2);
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

// protects=U6-15 and packet rule 2: the shared income statement shows, fund by fund, the month and the year so far against the budget, with each difference worked out, a zero as an empty cell, a negative with a minus sign and the fiscal year as stored;
// fails_when=a column or a row is missing or out of order, a difference is not the actual less the budget, a zero is written out, a negative loses its minus sign, the fiscal year is written in words, or the note about a budget is shown where one was adopted;
// no_claim=the component is drawn alone, from the answer the page's test has; taken from Statements.test.tsx:620-714 ("shows the income statement against the budget, with differences").
test("the shared income statement is against the budget, with differences", () => {
  render(<IncomeStatement data={incomeStatement()} />);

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

// protects=U6-15 and packet rule 2: with no budget for the year the shared income statement says so, and its budget and difference cells are empty: not zero, and not the actual;
// fails_when=the note is missing, or a budget or a difference cell holds a figure where no budget was adopted;
// no_claim=the component is drawn alone, from the answer the page's test has; taken from Statements.test.tsx:726-738 ("says when no budget was adopted and leaves the budget cells empty").
test("the shared income statement says when no budget was adopted", () => {
  render(<IncomeStatement data={withoutBudget(incomeStatement())} />);

  expect(
    screen.getByText("No budget has been adopted for this year."),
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

// protects=U6-15 and packet rule 2: the shared owners' balances by age are one table, a row for each unit, the totals in the table's foot, the two counts above it and the verdict under it, with a zero as an empty cell;
// fails_when=a column, a unit's row or the totals are missing or hold another amount, a zero is written out, the counts are missing, or the verdict is not that the statement agrees with the books;
// no_claim=the component is drawn alone, without the packet's setting, from the answer the page's test has; taken from Statements.test.tsx:753-777 ("shows owners' balances by age and that they agree with the books").
test("the shared owners' balances by age are one table with its counts and its verdict", () => {
  render(<Receivables data={receivables()} />);

  const table = screen.getByRole("table", {
    name: "Owners' balances by age",
  });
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

// protects=U6-15 and packet rule 2: the shared owners' verdict compares the total owed with the receivable account as well as the total in credit with the prepaid account;
// fails_when=the table says that it agrees with the books when what owners owe is a cent away from the receivable account;
// no_claim=the component is drawn alone, from the answer the page's test has; taken from Statements.test.tsx:783-794 ("says when what owners owe does not agree with the receivable account").
test("the shared owners' table says when what owners owe does not agree with the receivable account", () => {
  const disagreeing = receivables();
  disagreeing.receivable_account_cents = 94701;
  render(<Receivables data={disagreeing} />);

  expect(screen.getByRole("alert").textContent).toBe(
    "Does not agree with the books",
  );
  expect(screen.queryByText("Agrees with the books")).toBeNull();
});

// protects=U6-15 and packet rule 2: with no row the shared owners' table gives its words in place of the table, between the two counts and the verdict, which then says whether the two control accounts are zero, with the day as stored;
// fails_when=a table is drawn with no row, the words are missing or stand elsewhere, the day is written in words, or the verdict agrees while the receivable account holds a cent that no unit owes;
// no_claim=the component is drawn alone, without the packet's setting; taken from Statements.test.tsx:828-850 ("says that no unit owes or is in credit, in place of the owners' table").
test("the shared owners' table says that no unit owes or is in credit, in place of the table", () => {
  const first = render(<Receivables data={noReceivables()} />);

  const words = screen.getByText("No unit owes and none is in credit.");
  expect(screen.queryByRole("table")).toBeNull();
  expect(words.previousElementSibling?.textContent).toBe(
    "Units that owe: 0. Units in credit: 0.",
  );
  expect(words.nextElementSibling?.textContent).toBe("Agrees with the books");
  expect(screen.queryByRole("alert")).toBeNull();
  expect(screen.getByText("As of 2025-02-28")).toBeTruthy();
  first.unmount();

  // The receivable account holds a cent that no unit owes.
  render(<Receivables data={noReceivables(1)} />);
  const alert = screen.getByRole("alert");
  expect(alert.textContent).toBe("Does not agree with the books");
  expect(alert.previousElementSibling).toBe(
    screen.getByText("No unit owes and none is in credit."),
  );
  expect(screen.queryByRole("table")).toBeNull();
  expect(
    screen.getByText("Units that owe: 0. Units in credit: 0."),
  ).toBeTruthy();
});

// protects=U6-15 and packet rule 2: the shared vendors' bills by age are a section and a table for each fund, and for a fund that owes nothing the words in place of the table, with each fund's verdict still under them;
// fails_when=a column, a vendor's row or a fund's totals are missing or hold another amount, a zero is written out, a fund that owes nothing draws a table, or a fund has no verdict;
// no_claim=the component is drawn alone, from the answer the page's test has; taken from Statements.test.tsx:864-886 ("shows vendors' bills by age, fund by fund, and a fund that owes nothing").
test("the shared vendors' bills by age are fund by fund, with a fund that owes nothing", () => {
  render(<Payables data={payables()} />);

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

// --- Cell for cell (U6-12) -----------------------------------------------------

/** A balance sheet with three funds, a zero and a negative in each
 * section, in each fund. Its totals are not held to its accounts: the
 * tables write what they are sent. */
function threeFunds(): BalanceSheetData {
  const fund = (code: string, name: string, base: number) => ({
    code,
    name,
    assets: [
      { code: `${base}0`, name: `${name} cash`, amount_cents: 0 },
      { code: `${base}1`, name: `${name} due`, amount_cents: -1200 - base },
      { code: `${base}2`, name: `${name} deposits`, amount_cents: 880000 },
    ],
    total_assets_cents: 878800 - base,
    liabilities: [
      { code: `${base}3`, name: `${name} payable`, amount_cents: 0 },
      { code: `${base}4`, name: `${name} overpaid`, amount_cents: -4500 },
    ],
    total_liabilities_cents: -4500,
    fund_balance: {
      accounts: [
        { code: `${base}5`, name: `${name} balance`, amount_cents: 0 },
        { code: `${base}6`, name: `${name} set aside`, amount_cents: -70000 },
      ],
      prior_years_net_cents: base * 100,
      net_income_ytd_cents: -953300 + base,
      end_cents: 883300 - base,
    },
    total_liabilities_and_fund_balance_cents: 878800 - base,
  });
  return {
    ...balanceSheet(),
    funds: [
      fund("operating", "Operating fund", 10),
      fund("reserve", "Reserve fund", 20),
      fund("roads", "Roads fund", 30),
    ],
  };
}

/**
 * What a balance sheet should hold, worked out from the answer alone: for
 * each row's name, each fund's own figure in cents, in the order of the
 * funds, and null where the row is an account of another fund.
 */
function figuresOf(data: BalanceSheetData): Map<string, (number | null)[]> {
  const rows = new Map<string, (number | null)[]>();
  const set = (name: string, at: number, cents: number) => {
    const row = rows.get(name) ?? data.funds.map(() => null);
    // An account's name is used once in an answer, and a fund has each of
    // its six other rows once.
    expect(row[at], `${name} stands once in a fund`).toBeNull();
    row[at] = cents;
    rows.set(name, row);
  };
  data.funds.forEach((fund, at) => {
    for (const account of [
      ...fund.assets,
      ...fund.liabilities,
      ...fund.fund_balance.accounts,
    ]) {
      set(account.name, at, account.amount_cents);
    }
    set("Total assets", at, fund.total_assets_cents);
    set("Total liabilities", at, fund.total_liabilities_cents);
    set(
      "Results of earlier years",
      at,
      fund.fund_balance.prior_years_net_cents,
    );
    set("Net income, year to date", at, fund.fund_balance.net_income_ytd_cents);
    set("Fund balance, end of month", at, fund.fund_balance.end_cents);
    set(
      "Total liabilities and fund balance",
      at,
      fund.total_liabilities_and_fund_balance_cents,
    );
  });
  return rows;
}

/** The cents of an amount as a shared table writes it: an empty cell is
 * nothing, and a negative has a leading minus sign. */
function sharedCents(text: string): number {
  if (text === "") {
    return 0;
  }
  expect(text).toMatch(/^-?\d{1,3}(,\d{3})*\.\d{2}$/);
  const cents = Number(text.replace(/[-,.]/g, ""));
  return text.startsWith("-") ? -cents : cents;
}

/** The cents of a figure as the page's table writes it: a dash is
 * nothing, and a negative stands in parentheses. */
function pageCents(text: string): number {
  if (text === "\u2013") {
    return 0;
  }
  expect(text).toMatch(/^\(?\d{1,3}(,\d{3})*\.\d{2}\)?$/);
  expect(text.startsWith("(")).toBe(text.endsWith(")"));
  const cents = Number(text.replace(/[(),.]/g, ""));
  return text.startsWith("(") ? -cents : cents;
}

const SECTIONS = ["Assets", "Liabilities", "Fund balance"];

// protects=U6-12 and packet rule 2: the page's balance sheet, with its funds side by side, holds the figures the fund by fund tables of a packet hold, cell for cell: every row of a fund's own table stands once on the page's table under its name, with the same cents in that fund's column, a dash in every other cell of the column, and across each row the sum of the funds;
// fails_when=for the page's own answer, the balance sheet of the packet's sample or an answer with three funds, a figure of a fund stands in another fund's column or on another row, an account's amount is written in more than one fund's column, a cell of the total column is not the row's figures added, leaves a fund out or sets something off, the page's table holds a row the fund by fund tables do not, or lacks one they hold;
// no_claim=both tables are drawn alone, in jsdom, from one answer; an account's name is taken to be used once in an answer, as a code is in an association; whether a fund's own figures add up down a column is the server's and is not asked here.
test.each([
  ["the page's own answer", (): BalanceSheetData => balanceSheet()],
  [
    "the balance sheet of the packet's sample",
    (): BalanceSheetData => JSON.parse(sampleText).content.balance_sheet,
  ],
  ["an answer with three funds", threeFunds],
])(
  "the page's balance sheet holds the shared tables' figures cell for cell, for %s",
  (_name, answer) => {
    const data = answer();
    const fundCount = data.funds.length;
    expect(fundCount).toBeGreaterThanOrEqual(2);
    const figures = figuresOf(data);

    // The fund by fund tables: each row of a fund's own table holds the
    // answer's figure for that fund, and the table holds every row the
    // answer has for the fund and no other.
    const shared = render(<BalanceSheet data={data} />);
    data.funds.forEach((fund, at) => {
      const own = [
        ...rowTexts(fund.name, "tbody"),
        ...rowTexts(fund.name, "tfoot"),
      ];
      expect(
        own.filter((row) => row.length === 1).map((row) => row[0]),
        fund.name,
      ).toEqual(SECTIONS);
      const amounts = own.filter((row) => row.length === 2);
      expect(amounts.length + SECTIONS.length, fund.name).toBe(own.length);
      for (const [name = "", amount = ""] of amounts) {
        expect(sharedCents(amount), `${fund.name}: ${name}`).toBe(
          figures.get(name)?.[at],
        );
      }
      expect(amounts.map((row) => row[0]).sort(), fund.name).toEqual(
        [...figures.keys()]
          .filter((name) => figures.get(name)?.[at] !== null)
          .sort(),
      );
    });
    shared.unmount();

    // The page's table: a column for each fund, in the order sent, and a
    // column of totals.
    render(<PageBalanceSheet sheet={balanceSheetOf(data)} />);
    expect(headings("Balance sheet")).toEqual([
      "Account",
      ...data.funds.map((fund) => fund.name),
      "Total",
    ]);
    const rows = [
      ...rowTexts("Balance sheet", "tbody"),
      ...rowTexts("Balance sheet", "tfoot"),
    ];
    expect(rows.filter((row) => row.length === 1).map((row) => row[0])).toEqual(
      SECTIONS,
    );
    const figureRows = rows.filter((row) => row.length > 1);
    // It holds every row the fund by fund tables hold, once, and no other.
    expect(figureRows.map((row) => row[0]).sort()).toEqual(
      [...figures.keys()].sort(),
    );
    let amounts = 0;
    let dashes = 0;
    for (const row of figureRows) {
      const [name = "", ...cells] = row;
      expect(cells, name).toHaveLength(fundCount + 1);
      const expected = figures.get(name) ?? [];
      let total = 0;
      expected.forEach((cents, at) => {
        if (cents === null) {
          // An account of another fund: a dash, and nothing else.
          expect(cells[at], `${name}, fund ${at + 1}`).toBe("\u2013");
          dashes += 1;
        } else {
          // The fund's own figure, as its own table holds it.
          expect(pageCents(cells[at] ?? ""), `${name}, fund ${at + 1}`).toBe(
            cents,
          );
          total += cents;
          amounts += 1;
        }
      });
      // Total is the row's figures added across the funds.
      expect(pageCents(cells[fundCount] ?? ""), `${name}, Total`).toBe(total);
    }
    // Every cell of every fund's column was held to one of the two.
    expect(amounts + dashes).toBe(figureRows.length * fundCount);
    expect(dashes).toBeGreaterThan(0);
  },
);

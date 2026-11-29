// A file holds what its table shows
// (docs/specs/b1-the-boards-monthly-list.md, B1-10). For each of the seven
// tables the table is drawn and the file made from one answer, and the
// file is read back from its bytes: its columns, one row for each row of
// the table that holds a figure, in the table's order, every amount held to
// the cents of the table's cell, every text to the cell's text or to the
// heading the row stands under, and every day to the day whose words the
// cell shows.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { expect, test } from "vitest";
import type { components } from "../api/schema";
import { csvBytes } from "../csv";
import { dayInWords } from "../dates";
import { json, renderAt, stubFetch } from "../test/helpers";
import {
  ASSOCIATION,
  ASSOCIATION_ID,
  balanceSheet,
  incomeStatement,
  payables,
  period,
  receivables,
  withoutBudget,
} from "../test/statements";
import {
  CheckRegister,
  type CheckRegisterData,
  GeneralLedger,
  type GeneralLedgerData,
} from "./ledgerSheets";
import {
  balanceSheetCsv,
  type CsvTable,
  checkRegisterCsv,
  generalLedgerCsv,
  incomeStatementCsv,
  payablesCsv,
  receivablesCsv,
  trialBalanceCsv,
} from "./reportCsv";
import {
  BalanceSheet,
  balanceSheetOf,
  IncomeStatement,
  incomeStatementOf,
  Payables,
  Receivables,
} from "./statementSheets";
import { TrialBalance } from "./TrialBalance";

type TrialBalanceData = components["schemas"]["TrialBalanceOut"];
type TrialAccount = components["schemas"]["TrialBalanceAccountOut"];
type Entry = components["schemas"]["AccountEntryOut"];
type RegisterLine = components["schemas"]["CheckRegisterLineOut"];

// --- A file, read back ---------------------------------------------------------

/** A file's rows of fields, read back from its bytes as the public format
 * note for comma-separated values reads them. The file ends with a line
 * end, and every row has the header's length. */
function parse(table: CsvTable): { header: string[]; rows: string[][] } {
  const file = new TextDecoder("utf-8", { fatal: true }).decode(
    csvBytes(table.columns, table.rows),
  );
  const rows: string[][] = [];
  let row: string[] = [];
  let field = "";
  let quoted = false;
  for (let at = 0; at < file.length; at += 1) {
    const sign = file[at];
    if (quoted) {
      if (sign === '"' && file[at + 1] === '"') {
        field += '"';
        at += 1;
      } else if (sign === '"') {
        quoted = false;
      } else {
        field += sign;
      }
    } else if (sign === '"') {
      quoted = true;
    } else if (sign === ",") {
      row.push(field);
      field = "";
    } else if (sign === "\r" && file[at + 1] === "\n") {
      row.push(field);
      rows.push(row);
      row = [];
      field = "";
      at += 1;
    } else {
      field += sign;
    }
  }
  expect(quoted).toBe(false);
  expect([row, field]).toEqual([[], ""]);
  const [header = [], ...rest] = rows;
  for (const one of rest) {
    expect(one).toHaveLength(header.length);
  }
  return { header, rows: rest };
}

// An amount as a file holds it: a plain number with two decimals.
const AMOUNT = /^-?[0-9]+\.[0-9]{2}$/;

/** The cents of an amount field of a file. */
function centsOfField(field: string): number {
  expect(field).toMatch(AMOUNT);
  return Number(field.replace(".", ""));
}

/**
 * The cents of a figure's cell of a table, by each page's way of writing
 * an amount: an empty cell of the Trial balance and a dash of the money
 * pages are a zero, and a figure in parentheses is below zero.
 */
function centsOfCell(cell: string): number {
  if (cell === "" || cell === "–") {
    return 0;
  }
  const found = /^(\()?([0-9]{1,3}(?:,[0-9]{3})*)\.([0-9]{2})(\))?$/.exec(cell);
  if (found === null || (found[1] === undefined) !== (found[4] === undefined)) {
    throw new Error(`not a figure: ${cell}`);
  }
  const cents = Number(`${(found[2] ?? "").replaceAll(",", "")}${found[3]}`);
  return found[1] === undefined ? cents : -cents;
}

/** The two fields of a balance a table writes in one cell: the figure
 * under its side, and nothing, a zero, under the other. */
function sidesOfCell(cell: string): [number, number] {
  if (cell.endsWith(" Dr")) {
    return [centsOfCell(cell.slice(0, -3)), 0];
  }
  if (cell.endsWith(" Cr")) {
    return [0, centsOfCell(cell.slice(0, -3))];
  }
  expect(centsOfCell(cell)).toBe(0);
  return [0, 0];
}

/** What a field of a file must be, said from the table. */
type Want =
  | { text: string }
  | { cents: number }
  | { empty: true }
  /** The words a table's cell shows for a day: the field is that day. */
  | { dayShown: string };

const text = (value: string): Want => ({ text: value });
const cents = (value: number): Want => ({ cents: value });
const EMPTY: Want = { empty: true };
const figure = (cell: string): Want => cents(centsOfCell(cell));

/** Holds a file to its columns and to what the table says of each row. */
function hold(table: CsvTable, columns: string[], wanted: Want[][]) {
  const { header, rows } = parse(table);
  expect(header).toEqual(columns);
  expect(rows).toHaveLength(wanted.length);
  expect(rows.length).toBeGreaterThan(0);
  for (const [at, row] of rows.entries()) {
    const wants = wanted[at] ?? [];
    expect(wants).toHaveLength(columns.length);
    for (const [place, field] of row.entries()) {
      const want = wants[place];
      const where = `row ${at + 1}, ${columns[place]}: ${row.join(" | ")}`;
      if (want === undefined) {
        throw new Error(`nothing is wanted of ${where}`);
      }
      if ("text" in want) {
        expect(field, where).toBe(want.text);
      } else if ("cents" in want) {
        expect(field, where).toMatch(AMOUNT);
        expect(centsOfField(field), where).toBe(want.cents);
        if (want.cents === 0) {
          expect(field, where).toBe("0.00");
        }
      } else if ("empty" in want) {
        expect(field, where).toBe("");
      } else {
        expect(field, where).toMatch(/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/);
        expect(dayInWords(field), where).toBe(want.dayShown);
      }
    }
  }
  return rows;
}

/**
 * Holds a file to the rule of an amount: a figure of nothing is `0.00`, a
 * negative has a minus sign, and no amount field holds a separator, a
 * parenthesis or a sign of a currency. `amounts` are the columns that hold
 * amounts; every other column holds a text or a day. Returns how many
 * zeros and how many negatives the file holds.
 */
function amountRule(table: CsvTable, amounts: string[]) {
  const { header, rows } = parse(table);
  let zeros = 0;
  let negatives = 0;
  for (const row of rows) {
    for (const [place, field] of row.entries()) {
      if (!amounts.includes(header[place] ?? "") || field === "") {
        continue;
      }
      expect(field, row.join(" | ")).toMatch(AMOUNT);
      expect(field).not.toMatch(/[,()$–]/);
      zeros += field === "0.00" ? 1 : 0;
      negatives += field.startsWith("-") ? 1 : 0;
      if (centsOfField(field) === 0) {
        expect(field).toBe("0.00");
      }
    }
  }
  return { zeros, negatives };
}

/**
 * Holds the rows marked `Item` to the last row marked `Total` of their
 * group, in each amount column that total holds: a sheet that adds up the
 * items gets each figure once. `groupOf` says which group a row is of.
 */
function itemsAddUp(
  table: CsvTable,
  amounts: string[],
  groupOf: (row: Record<string, string>) => string,
) {
  const { header, rows } = parse(table);
  const named = rows.map(
    (row) =>
      Object.fromEntries(
        header.map((name, place) => [name, row[place] ?? ""]),
      ) as Record<string, string>,
  );
  const groups = new Map<string, Record<string, string>[]>();
  for (const row of named) {
    groups.set(groupOf(row), [...(groups.get(groupOf(row)) ?? []), row]);
  }
  expect(groups.size).toBeGreaterThan(0);
  for (const [group, of] of groups) {
    const total = of.filter((row) => row.Row === "Total").at(-1);
    if (total === undefined) {
      throw new Error(`${group} has no row marked Total`);
    }
    const items = of.filter((row) => row.Row === "Item");
    expect(items.length, group).toBeGreaterThan(0);
    let held = 0;
    for (const column of amounts) {
      if (total[column] === "") {
        continue;
      }
      held += 1;
      expect(
        items.reduce(
          (sum, row) =>
            sum + (row[column] === "" ? 0 : centsOfField(row[column] ?? "")),
          0,
        ),
        `${group}, ${column}`,
      ).toBe(centsOfField(total[column] ?? ""));
    }
    expect(held, group).toBeGreaterThan(0);
  }
}

// --- A table, read from the page -----------------------------------------------

/** The texts of a row's cells. */
function cells(row: Element): string[] {
  return Array.from(row.children, (cell) => cell.textContent ?? "");
}

/** Every row of a sheet's body and foot, in order: a heading row of a
 * section as its words, and a row of figures with its cells, with whether
 * the table draws it as a subtotal or a total. */
function sheetRows(
  table: HTMLElement,
): (
  | { heading: string }
  | { cells: string[]; total: boolean; foot: boolean }
)[] {
  return Array.from(table.querySelectorAll("tbody > tr, tfoot > tr"), (row) =>
    row.classList.contains("sheet-section")
      ? { heading: row.textContent ?? "" }
      : {
          cells: cells(row),
          total:
            row.classList.contains("sheet-subtotal") ||
            row.classList.contains("sheet-total"),
          foot: row.parentElement?.tagName === "TFOOT",
        },
  );
}

const ITEM = text("Item");
const TOTAL = text("Total");
const BALANCE = text("Balance");

// --- The trial balance ---------------------------------------------------------

function account(
  code: string,
  name: string,
  type: TrialAccount["type"],
  figures: [number, number, number, number, number, number],
): TrialAccount {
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

// A trial balance of two funds, with an account at nothing, an account
// whose name holds a comma, an opening balance on each side, and accounts
// of three types in the operating fund.
const TRIAL_BALANCE: TrialBalanceData = {
  association: ASSOCIATION,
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
          [13000000, 0, 123456, 23456, 13100000, 0],
        ),
        account("1200", "Assessments receivable", "asset", [0, 0, 0, 0, 0, 0]),
        account(
          "2000",
          "Accounts payable",
          "liability",
          [0, 500000, 23456, 0, 0, 476544],
        ),
        account("4000", "Assessments", "revenue", [0, 0, 0, 123456, 0, 123456]),
      ],
      groups: [
        {
          type: "asset",
          debit_cents: 123456,
          credit_cents: 23456,
          closing_debit_cents: 13100000,
          closing_credit_cents: 0,
        },
        {
          type: "liability",
          debit_cents: 23456,
          credit_cents: 0,
          closing_debit_cents: 0,
          closing_credit_cents: 476544,
        },
        {
          type: "revenue",
          debit_cents: 0,
          credit_cents: 123456,
          closing_debit_cents: 0,
          closing_credit_cents: 123456,
        },
      ],
      debit_cents: 146912,
      credit_cents: 146912,
      closing_debit_cents: 13100000,
      closing_credit_cents: 600000,
    },
    {
      code: "reserve",
      name: "Reserve fund",
      accounts: [
        account(
          "1500",
          "Reserve cash",
          "asset",
          [100000000, 0, 0, 0, 100000000, 0],
        ),
        account(
          "2500",
          "Accounts payable, reserve",
          "liability",
          [0, 0, 0, 0, 0, 0],
        ),
      ],
      groups: [
        {
          type: "asset",
          debit_cents: 0,
          credit_cents: 0,
          closing_debit_cents: 100000000,
          closing_credit_cents: 0,
        },
        {
          type: "liability",
          debit_cents: 0,
          credit_cents: 0,
          closing_debit_cents: 0,
          closing_credit_cents: 0,
        },
      ],
      debit_cents: 0,
      credit_cents: 0,
      closing_debit_cents: 100000000,
      closing_credit_cents: 0,
    },
  ],
  closing_debit_cents: 113100000,
  closing_credit_cents: 600000,
};

const TRIAL_COLUMNS = [
  "Row",
  "Fund",
  "Group",
  "Code",
  "Account",
  "Opening debit",
  "Opening credit",
  "Debits",
  "Credits",
  "Closing debit",
  "Closing credit",
];

// protects=B1-10: the trial balance's file holds what its tables show: each account, each group's row of totals and each fund's "Total", the group's heading in a column of every row under it, an opening balance in two fields, a zero as `0.00` where the page leaves a cell empty, and no opening balance on a row of totals, where the table has none; an account's entries that are open on the page are not in the file;
// fails_when=a column is missing or out of order, a row of the table is missing from the file or out of order, a group's heading row is a row of the file, a figure differs from its cell, a zero is an empty field, an opening balance stands in one field with its side or under the wrong side, a row of totals holds an opening balance or a code, a fund's "Total" holds a group, a row of totals is marked `Item`, the items of a fund do not add up to its total, or the lines of an open account are among the rows;
// no_claim=one answer written here, stubbed; that the page's button hands over this file is held by TrialBalance.test.tsx.
test("the trial balance's file holds the rows of its tables, and no entries of an open account", async () => {
  const lines: Entry[] = [
    {
      id: "01960000-0000-7000-8000-0000000000e1",
      entry_date: "2025-02-03",
      memo: "Payment received",
      unit_label: "101",
      vendor_name: null,
      debit_cents: 123456,
      credit_cents: 0,
      posted_by: "system",
    },
  ];
  const under = `GET /api/associations/${ASSOCIATION_ID}`;
  stubFetch({
    [`${under}/periods`]: () => json(200, { items: [period("2025-02", true)] }),
    [`${under}/trial-balance`]: () => json(200, TRIAL_BALANCE),
    [`${under}/accounts/1000/entries`]: () =>
      json(200, { items: lines, next_cursor: null }),
  });
  renderAt(
    `/associations/${ASSOCIATION_ID}/trial-balance`,
    <Routes>
      <Route
        path="/associations/:associationId/trial-balance"
        element={<TrialBalance />}
      />
    </Routes>,
  );
  // An account's entries are open on the page.
  await userEvent.click(
    await screen.findByRole("button", { name: "Operating cash" }),
  );
  await screen.findByText("Payment received · Unit 101");

  const wanted: Want[][] = [];
  for (const fund of ["Operating fund", "Reserve fund"]) {
    const table = screen.getByRole("table", { name: fund });
    let group = "";
    for (const row of table.querySelectorAll(
      ":scope > tbody > tr:not(.entries-row), :scope > tfoot > tr",
    )) {
      const shown = cells(row);
      if (row.classList.contains("group-heading")) {
        group = shown[0] ?? "";
        continue;
      }
      const [code = "", name = "", opening = "", ...figures] = shown;
      const item = row.classList.contains("account");
      const inFoot = row.parentElement?.tagName === "TFOOT";
      wanted.push([
        item ? ITEM : TOTAL,
        text(fund),
        inFoot ? EMPTY : text(group),
        item ? text(code) : EMPTY,
        text(name),
        // An opening balance in two fields; none on a row of totals.
        ...(item ? sidesOfCell(opening).map(cents) : [EMPTY, EMPTY]),
        ...figures.map(figure),
      ]);
      if (!item) {
        expect([code, opening]).toEqual(["", ""]);
      }
    }
  }
  // Four accounts, three groups and a total; two accounts, two groups and
  // a total.
  expect(wanted).toHaveLength(8 + 5);
  const file = trialBalanceCsv(TRIAL_BALANCE);
  const rows = hold(file, TRIAL_COLUMNS, wanted);
  expect(rows.map((row) => row[0])).toEqual([
    ...["Item", "Item", "Total", "Item", "Total", "Item", "Total", "Total"],
    ...["Item", "Total", "Item", "Total", "Total"],
  ]);
  expect(rows[0]).toEqual([
    "Item",
    "Operating fund",
    "Assets",
    "1000",
    "Operating cash",
    "130000.00",
    "0.00",
    "1234.56",
    "234.56",
    "131000.00",
    "0.00",
  ]);
  // A name with a comma is one field, and a group's heading is no row.
  expect(rows.map((row) => row[4])).toContain("Accounts payable, reserve");
  expect(rows.map((row) => row[4])).not.toContain("Assets");
  expect(rows.map((row) => row[4])).not.toContain("Payment received");
  // The rule of an amount: the empty cells of the page are `0.00`, and
  // the only empty amount fields are the openings of the rows of totals.
  const amounts = TRIAL_COLUMNS.slice(5);
  expect(amountRule(file, amounts)).toEqual({ zeros: 40, negatives: 0 });
  for (const row of rows) {
    const empty = row.slice(5).map((field) => field === "");
    expect(empty, row.join(" | ")).toEqual(
      row[0] === "Total"
        ? [true, true, false, false, false, false]
        : [false, false, false, false, false, false],
    );
  }
  itemsAddUp(file, amounts, (row) => row.Fund ?? "");
});

// --- The four statements -------------------------------------------------------

// protects=B1-10: the balance sheet's file holds every row of its table: the section's heading in a column of every row under it, a column for each fund under its name and one for their total, the four totals marked `Total` and the two rows of a fund's balance that are no account marked `Item`, a dash as `0.00` and a figure in parentheses with a minus sign, and no column for a code;
// fails_when=a column is missing, out of order or holds a code, a row is missing or out of order, a section's heading is a row of the file or is on the table's foot, a figure differs from its cell, a dash is an empty field, a negative stands in parentheses, "Results of earlier years" is marked `Total` or a total `Item`, or an amount field is empty;
// no_claim=the answer of `web/src/test/statements.ts`, which holds a zero, a negative and names with a comma and with parentheses; a total across the funds is `balanceSheetOf`'s, whose own tests hold it.
test("the balance sheet's file holds every row of its table", () => {
  const data = balanceSheet();
  render(<BalanceSheet sheet={balanceSheetOf(data)} />);
  const table = screen.getByRole("table", { name: "Balance sheet" });
  const columns = Array.from(
    table.querySelectorAll("thead th"),
    (cell) => cell.textContent ?? "",
  );
  expect(columns).toEqual([
    "Account",
    "Operating fund",
    "Reserve fund",
    "Total",
  ]);

  const wanted: Want[][] = [];
  let section = "";
  for (const row of sheetRows(table)) {
    if ("heading" in row) {
      section = row.heading;
      continue;
    }
    const [label = "", ...figures] = row.cells;
    wanted.push([
      row.total ? TOTAL : ITEM,
      row.foot ? EMPTY : text(section),
      text(label),
      ...figures.map(figure),
    ]);
  }
  expect(wanted).toHaveLength(16);
  const file = balanceSheetCsv(data);
  const rows = hold(file, ["Row", "Section", ...columns], wanted);
  expect(
    rows.filter((row) => row[0] === "Total").map((row) => [row[1], row[2]]),
  ).toEqual([
    ["Assets", "Total assets"],
    ["Liabilities", "Total liabilities"],
    ["Fund balance", "Fund balance, end of month"],
    ["", "Total liabilities and fund balance"],
  ]);
  expect(rows.find((row) => row[2] === "Results of earlier years")).toEqual([
    "Item",
    "Fund balance",
    "Results of earlier years",
    "0.00",
    "1000.00",
    "1000.00",
  ]);
  expect(rows.find((row) => row[2] === "Net income, year to date")).toEqual([
    "Item",
    "Fund balance",
    "Net income, year to date",
    "41300.00",
    "-3500.00",
    "37800.00",
  ]);
  // A name may hold a comma or a parenthesis; an amount holds neither.
  expect(rows.map((row) => row[2])).toContain("Accounts payable, reserve");
  expect(rows.map((row) => row[2])).toContain("Due to (from) reserve fund");
  const amounts = ["Operating fund", "Reserve fund", "Total"];
  const { zeros, negatives } = amountRule(file, amounts);
  expect(zeros).toBeGreaterThan(10);
  expect(negatives).toBe(2);
  // No amount field is empty. No column holds a code: the columns above
  // are the table's, after Row and Section.
  for (const row of rows) {
    expect(row.slice(3).every((field) => field !== "")).toBe(true);
  }
});

// The income statement with an account whose name holds a comma: a copy of
// the shared answer, altered here.
function incomeWithComma() {
  const data = incomeStatement();
  const pool = data.funds[0]?.expense_accounts[1];
  if (pool === undefined) {
    throw new Error("the answer has no second expense account");
  }
  pool.name = "Pool, heated";
  return data;
}

const INCOME_COLUMNS = [
  "Row",
  "Fund",
  "Account",
  "Month actual",
  "Month budget",
  "Month difference",
  "Year to date actual",
  "Year to date budget",
  "Year to date difference",
  "Annual budget",
];

/** What the income statement's tables say of each row of the file. */
function incomeWanted(): Want[][] {
  const wanted: Want[][] = [];
  for (const fund of ["Operating fund", "Reserve fund"]) {
    const table = within(screen.getByRole("region", { name: fund })).getByRole(
      "table",
      { name: fund },
    );
    for (const row of sheetRows(table)) {
      if ("heading" in row) {
        throw new Error("an income statement has no sections");
      }
      const [label = "", ...figures] = row.cells;
      wanted.push([
        row.total ? TOTAL : ITEM,
        text(fund),
        text(label),
        // An empty cell is no figure at all: no budget was adopted.
        ...figures.map((cell) => (cell === "" ? EMPTY : figure(cell))),
      ]);
    }
  }
  return wanted;
}

// protects=B1-10: the income statement's file holds each account of each fund, its two totals and its net income, with the fund in a column, a difference as the table shows it and with a minus sign where it is below zero, and, where no budget was adopted, the two budgets, the two differences and the annual budget empty on every row, as the table leaves them;
// fails_when=a column is missing or out of order or holds a code or a section, a row is missing or out of order, a figure differs from its cell, a dash is an empty field, a negative stands in parentheses, "Total revenue", "Total expenses" or "Net income" is marked `Item`, an amount field is empty where a budget was adopted, or holds a figure where none was;
// no_claim=the answer of `web/src/test/statements.ts` with one name altered to hold a comma, and the same with no budget; a difference is `incomeStatementOf`'s, whose own tests hold it; a net income is no sum of the rows above it and is not held to one.
test("the income statement's file holds every row of its tables, with and without a budget", () => {
  const data = incomeWithComma();
  const drawn = render(<IncomeStatement sheet={incomeStatementOf(data)} />);
  const wanted = incomeWanted();
  expect(wanted).toHaveLength(6 + 4);
  const file = incomeStatementCsv(data);
  const rows = hold(file, INCOME_COLUMNS, wanted);
  expect(rows.map((row) => `${row[0]} ${row[2]}`)).toEqual([
    "Item Assessments",
    "Total Total revenue",
    "Item Landscaping",
    "Item Pool, heated",
    "Total Total expenses",
    "Total Net income",
    "Item Reserve assessments",
    "Total Total revenue",
    "Total Total expenses",
    "Total Net income",
  ]);
  expect(rows[3]).toEqual([
    "Item",
    "Operating fund",
    "Pool, heated",
    "-900.00",
    "0.00",
    "-900.00",
    "0.00",
    "0.00",
    "0.00",
    "0.00",
  ]);
  const amounts = INCOME_COLUMNS.slice(3);
  const { zeros, negatives } = amountRule(file, amounts);
  expect(zeros).toBeGreaterThan(10);
  expect(negatives).toBeGreaterThan(3);
  for (const row of rows) {
    expect(row.slice(3).every((field) => field !== "")).toBe(true);
  }
  drawn.unmount();

  // With no budget: the two actuals hold a figure, and the five other
  // fields of every row are empty.
  const unplanned = withoutBudget(incomeWithComma());
  render(<IncomeStatement sheet={incomeStatementOf(unplanned)} />);
  const bare = hold(
    incomeStatementCsv(unplanned),
    INCOME_COLUMNS,
    incomeWanted(),
  );
  expect(bare).toHaveLength(10);
  for (const row of bare) {
    expect(
      row.slice(3).map((field) => field === ""),
      row.join(" | "),
    ).toEqual([false, true, true, false, true, true, true]);
  }
  expect(amountRule(incomeStatementCsv(unplanned), amounts).zeros).toBe(4);
});

const AGES = ["0 to 30 days", "31 to 60 days", "61 to 90 days", "Over 90 days"];

// protects=B1-10: the file of owners' balances by age holds each unit and the "Total", with a dash as `0.00`, and its units add up to its total in every column;
// fails_when=a column is missing or out of order, a unit is missing or out of order, a figure differs from its cell, a dash is an empty field, the "Total" is marked `Item`, an amount field is empty, or the units do not add up to the total;
// no_claim=the answer of `web/src/test/statements.ts` with one unit's label altered to hold a comma; the statement holds no negative.
test("the file of owners' balances by age holds each unit and the total", () => {
  const data = receivables();
  const first = data.items[0];
  if (first === undefined) {
    throw new Error("the answer has no unit");
  }
  first.unit = { ...first.unit, label: "Unit 1, east" };
  render(<Receivables data={data} />);
  const table = screen.getByRole("table", { name: "Owners' balances by age" });
  const wanted = sheetRows(table).map((row): Want[] => {
    if ("heading" in row) {
      throw new Error("the owners' table has no sections");
    }
    const [unit = "", ...figures] = row.cells;
    return [row.total ? TOTAL : ITEM, text(unit), ...figures.map(figure)];
  });
  const columns = ["Row", "Unit", ...AGES, "Owed", "Credit"];
  const file = receivablesCsv(data);
  const rows = hold(file, columns, wanted);
  expect(rows.map((row) => `${row[0]} ${row[1]}`)).toEqual([
    "Item Unit 1, east",
    "Item 102",
    "Item 103",
    "Total Total",
  ]);
  expect(rows[1]).toEqual([
    "Item",
    "102",
    "0.00",
    "100.00",
    "200.00",
    "300.00",
    "600.00",
    "0.00",
  ]);
  const amounts = columns.slice(2);
  expect(amountRule(file, amounts)).toEqual({ zeros: 11, negatives: 0 });
  for (const row of rows) {
    expect(row.slice(2).every((field) => field !== "")).toBe(true);
  }
  itemsAddUp(file, amounts, () => "the association");
});

// protects=B1-10: the file of vendors' bills by age holds each vendor of each fund that owes and that fund's "Total", with the fund in a column, and a fund with nothing owed, which has no table, has no row;
// fails_when=a column is missing or out of order, a vendor is missing, a figure differs from its cell, a dash is an empty field, the "Total" is marked `Item`, an amount field is empty, a fund with nothing owed has a row, or a fund's vendors do not add up to its total;
// no_claim=the answer of `web/src/test/statements.ts` with the vendor's name altered to hold a comma; the statement holds no negative.
test("the file of vendors' bills by age holds each vendor and each fund's total", () => {
  const data = payables();
  const vendor = data.funds[0]?.items[0]?.vendor;
  if (vendor === undefined) {
    throw new Error("the answer has no vendor");
  }
  vendor.name = "Acme Plumbing, Inc.";
  render(<Payables data={data} />);
  // The operating fund has a table; the reserve fund owes nothing and has
  // none.
  expect(screen.getAllByRole("table")).toHaveLength(1);
  const table = within(
    screen.getByRole("region", { name: "Operating fund" }),
  ).getByRole("table", { name: "Operating fund" });
  const wanted = sheetRows(table).map((row): Want[] => {
    if ("heading" in row) {
      throw new Error("the vendors' table has no sections");
    }
    const [name = "", ...figures] = row.cells;
    return [
      row.total ? TOTAL : ITEM,
      text("Operating fund"),
      text(name),
      ...figures.map(figure),
    ];
  });
  const columns = ["Row", "Fund", "Vendor", ...AGES, "Owed"];
  const file = payablesCsv(data);
  const rows = hold(file, columns, wanted);
  expect(rows).toEqual([
    [
      "Item",
      "Operating fund",
      "Acme Plumbing, Inc.",
      "1200.00",
      "4000.00",
      "0.00",
      "0.00",
      "5200.00",
    ],
    [
      "Total",
      "Operating fund",
      "Total",
      "1200.00",
      "4000.00",
      "0.00",
      "0.00",
      "5200.00",
    ],
  ]);
  const amounts = columns.slice(3);
  expect(amountRule(file, amounts)).toEqual({ zeros: 4, negatives: 0 });
  itemsAddUp(file, amounts, (row) => row.Fund ?? "");
});

// --- The check register and the general ledger ---------------------------------

function registerLine(
  number: number,
  entryDate: string,
  given: Partial<RegisterLine> & Pick<RegisterLine, "kind" | "memo">,
  amountCents: number,
): RegisterLine {
  return {
    id: `01960000-0000-7000-8000-0000000000${String(number).padStart(2, "0")}`,
    entry_date: entryDate,
    method: null,
    check_number: null,
    reference: null,
    payee: null,
    invoice_number: null,
    description: null,
    amount_cents: amountCents,
    ...given,
  };
}

// A register of two accounts: two payments to vendors, one of them with a
// comma in its name and a quote in what it was for, a transfer, and a fee whose memo holds a quote,
// all from the operating account, and one check from the reserve account,
// which has no bank account behind it.
const REGISTER: CheckRegisterData = {
  association: ASSOCIATION,
  period: period("2025-02", true),
  complete: true,
  max_lines: 10000,
  accounts: [
    {
      fund: { code: "operating", name: "Operating fund" },
      account: { code: "1000", name: "Operating cash" },
      bank_account: {
        id: "01960000-0000-7000-8000-0000000000b1",
        name: "Operating account",
      },
      count: 4,
      total_cents: 126203 + 105874 + 2359600 + 2500,
      lines: [
        registerLine(
          1,
          "2025-02-01",
          {
            kind: "vendor_payment",
            method: "ach",
            reference: "ACH-000011",
            payee: {
              id: "01960000-0000-7000-8000-0000000000c1",
              name: "Henderson and Sons",
            },
            invoice_number: "HS-11",
            description: "Gutters, cleaned",
            memo: "Payment of invoice HS-11",
          },
          126203,
        ),
        registerLine(
          2,
          "2025-02-10",
          {
            kind: "vendor_payment",
            method: "check",
            check_number: 1017,
            payee: {
              id: "01960000-0000-7000-8000-0000000000c2",
              name: "Gonzalez, King and Dodson",
            },
            invoice_number: "GKD-7",
            description: 'The gate, "as quoted"',
            memo: "Payment of invoice GKD-7",
          },
          105874,
        ),
        registerLine(
          3,
          "2025-02-25",
          { kind: "interfund_transfer", memo: "Transfer to reserve" },
          2359600,
        ),
        registerLine(
          4,
          "2025-02-28",
          { kind: "bank_item", memo: 'Monthly "service" fee' },
          2500,
        ),
      ],
    },
    {
      fund: { code: "reserve", name: "Reserve fund" },
      account: { code: "1500", name: "Reserve cash" },
      bank_account: null,
      count: 1,
      total_cents: 509241,
      lines: [
        registerLine(
          5,
          "2025-02-19",
          {
            kind: "vendor_payment",
            method: "check",
            check_number: 5002,
            payee: {
              id: "01960000-0000-7000-8000-0000000000c3",
              name: "Brown, Phillips and Brown",
            },
            invoice_number: "BPB-2",
            description: "Roof of building two",
            memo: "Payment of invoice BPB-2",
          },
          509241,
        ),
      ],
    },
  ],
};

const REGISTER_COLUMNS = [
  "Row",
  "Fund",
  "Code",
  "Cash account",
  "Bank account",
  "Day",
  "Paid by",
  "Number or reference",
  "Paid to",
  "Invoice",
  "For",
  "Amount",
];

// protects=B1-10: the check register's file holds each payment of each cash account and that account's "Total", with the fund, the cash account and the bank account the page shows above the table in columns, the account's code, which the page does not show, the day as stored, the words the table shows for how the money left, and the amount as a plain number;
// fails_when=a column is missing or out of order, a payment is missing or out of order, a text differs from its cell, a day is written in words or is another day than the cell's, a kind is written as stored, a vendor's name with a comma is not one field, a quote is lost, the "Total" does not stand under Paid by or holds another text after the bank account, an amount differs from its cell or holds a separator, an amount field is empty, a "Total" is marked `Item`, or an account's payments do not add up to its total;
// no_claim=one answer written here, of two accounts, one of them with no bank account; an amount of the register is above zero, so the file holds no zero and no negative.
test("the check register's file holds each payment and each account's total", () => {
  render(<CheckRegister data={REGISTER} />);
  const wanted: Want[][] = [];
  for (const account of REGISTER.accounts) {
    const section = screen.getByRole("region", { name: account.account.name });
    // The fund and the bank account stand in one line above the table.
    const [fund = "", bank = ""] = (
      section.querySelector("p")?.textContent ?? ""
    ).split(" · ");
    const place = [
      text(fund),
      // The code is the answer's: the page does not show it.
      text(account.account.code),
      text(account.account.name),
      bank === "" ? EMPTY : text(bank),
    ];
    const table = within(section).getByRole("table", {
      name: account.account.name,
    });
    for (const row of sheetRows(table)) {
      if ("heading" in row) {
        throw new Error("a register has no sections");
      }
      const [dayShown = "", paidBy, number, paidTo, invoice, what, sum = ""] =
        row.cells;
      const words = [paidBy, number, paidTo, invoice, what].map((cell) =>
        cell === undefined || cell === "" ? EMPTY : text(cell),
      );
      wanted.push([
        row.total ? TOTAL : ITEM,
        ...place,
        dayShown === "" ? EMPTY : { dayShown },
        ...words,
        figure(sum),
      ]);
    }
  }
  expect(wanted).toHaveLength(4 + 1 + 1 + 1);
  const file = checkRegisterCsv(REGISTER);
  const rows = hold(file, REGISTER_COLUMNS, wanted);
  expect(rows).toEqual([
    [
      "Item",
      "Operating fund",
      "1000",
      "Operating cash",
      "Operating account",
      "2025-02-01",
      "Bank transfer",
      "ACH-000011",
      "Henderson and Sons",
      "HS-11",
      "Gutters, cleaned",
      "1262.03",
    ],
    [
      "Item",
      "Operating fund",
      "1000",
      "Operating cash",
      "Operating account",
      "2025-02-10",
      "Check",
      "1017",
      "Gonzalez, King and Dodson",
      "GKD-7",
      'The gate, "as quoted"',
      "1058.74",
    ],
    [
      "Item",
      "Operating fund",
      "1000",
      "Operating cash",
      "Operating account",
      "2025-02-25",
      "Transfer between funds",
      "",
      "",
      "",
      "Transfer to reserve",
      "23596.00",
    ],
    [
      "Item",
      "Operating fund",
      "1000",
      "Operating cash",
      "Operating account",
      "2025-02-28",
      "Bank fee",
      "",
      "",
      "",
      'Monthly "service" fee',
      "25.00",
    ],
    [
      "Total",
      "Operating fund",
      "1000",
      "Operating cash",
      "Operating account",
      "",
      "Total",
      "",
      "",
      "",
      "",
      "25941.77",
    ],
    [
      "Item",
      "Reserve fund",
      "1500",
      "Reserve cash",
      "",
      "2025-02-19",
      "Check",
      "5002",
      "Brown, Phillips and Brown",
      "BPB-2",
      "Roof of building two",
      "5092.41",
    ],
    [
      "Total",
      "Reserve fund",
      "1500",
      "Reserve cash",
      "",
      "",
      "Total",
      "",
      "",
      "",
      "",
      "5092.41",
    ],
  ]);
  // No kind as stored, and no amount with a separator.
  const whole = rows.flat().join("\n");
  expect(whole).not.toMatch(/vendor_payment|interfund_transfer|bank_item/);
  expect(whole).not.toContain("1,058.74");
  expect(amountRule(file, ["Amount"])).toEqual({ zeros: 0, negatives: 0 });
  for (const row of rows) {
    expect(row[11]).not.toBe("");
  }
  itemsAddUp(file, ["Amount"], (row) => `${row.Fund} ${row["Cash account"]}`);

  // An account with no payment has no table and no row.
  const one: CheckRegisterData = {
    ...REGISTER,
    accounts: REGISTER.accounts.map((account, place) =>
      place === 0
        ? account
        : { ...account, count: 0, total_cents: 0, lines: [] },
    ),
  };
  expect(parse(checkRegisterCsv(one)).rows.map((row) => row[1])).toEqual(
    Array(5).fill("Operating fund"),
  );
});

function ledgerLine(
  number: number,
  entryDate: string,
  memo: string,
  debitCents: number,
  creditCents: number,
  given: Partial<Entry> = {},
): Entry {
  return {
    id: `01960000-0000-7000-8000-0000000001${String(number).padStart(2, "0")}`,
    entry_date: entryDate,
    memo,
    unit_label: null,
    vendor_name: null,
    debit_cents: debitCents,
    credit_cents: creditCents,
    posted_by: "manager@alder.example.com",
    ...given,
  };
}

// A general ledger of two funds: cash with three lines and a debit
// balance, payables with a credit balance and a vendor whose name holds a
// comma under a memo that holds a quote, an account at nothing with no
// line, and in the reserve fund an account whose name holds a comma.
const LEDGER: GeneralLedgerData = {
  association: ASSOCIATION,
  period: period("2025-02", true),
  complete: true,
  max_lines: 10000,
  funds: [
    {
      code: "operating",
      name: "Operating fund",
      debit_cents: 34700 + 20000 + 105874,
      credit_cents: 105874 + 54700,
      accounts: [
        {
          ...account(
            "1000",
            "Operating cash",
            "asset",
            [100000, 0, 54700, 105874, 48826, 0],
          ),
          lines: [
            ledgerLine(1, "2025-02-03", "Payment received", 34700, 0, {
              posted_by: "system",
            }),
            ledgerLine(2, "2025-02-10", "Payment of invoice GKD-7", 0, 105874),
            ledgerLine(3, "2025-02-12", "Payment received", 20000, 0),
          ],
        },
        {
          ...account(
            "1200",
            "Assessments receivable",
            "asset",
            [54700, 0, 0, 54700, 0, 0],
          ),
          lines: [
            ledgerLine(4, "2025-02-03", "Payment received", 0, 34700, {
              unit_label: "101",
              posted_by: "system",
            }),
            ledgerLine(5, "2025-02-12", "Payment received", 0, 20000, {
              unit_label: "102",
            }),
          ],
        },
        {
          ...account(
            "2000",
            "Accounts payable",
            "liability",
            [0, 300000, 105874, 0, 0, 194126],
          ),
          lines: [
            ledgerLine(
              6,
              "2025-02-10",
              'Payment of the "gate" invoice',
              105874,
              0,
              {
                vendor_name: "Gonzalez, King and Dodson",
              },
            ),
          ],
        },
        {
          ...account(
            "2100",
            "Prepaid assessments",
            "liability",
            [0, 0, 0, 0, 0, 0],
          ),
          lines: [],
        },
      ],
    },
    {
      code: "reserve",
      name: "Reserve fund",
      debit_cents: 0,
      credit_cents: 0,
      accounts: [
        {
          ...account(
            "1500",
            "Reserve cash",
            "asset",
            [81056565, 0, 0, 0, 81056565, 0],
          ),
          lines: [],
        },
        {
          ...account(
            "2500",
            "Accounts payable, reserve",
            "liability",
            [0, 1200, 0, 0, 0, 1200],
          ),
          lines: [],
        },
      ],
    },
  ],
};

const LEDGER_COLUMNS = [
  "Row",
  "Fund",
  "Code",
  "Account",
  "Day",
  "Entry",
  "Posted by",
  "Debit",
  "Credit",
  "Balance debit",
  "Balance credit",
];

// protects=B1-10: the general ledger's file holds, for each account, its opening balance, its lines, its "Total" and its closing balance, and each fund's "Total", with the fund, the code and the account in columns, a balance in two fields, the figure under its side and `0.00` under the other, a line's amount in two fields the same way, the day as stored and the entry as the table words it;
// fails_when=a column is missing or out of order, a row of the table is missing or out of order, an account's heading row is a row of the file, the code and the name are not what the heading row shows as one text, a balance stands in one field with its side, the other side of a balance or the empty side of a line is an empty field, a balance holds a debit or a credit, a line or a row of totals holds a balance, a fund's "Total" holds a code or an account, a balance is not marked `Balance` or a row of totals not `Total`, a day is written in words, or the lines of a fund do not add up to its total;
// no_claim=one answer written here, of two funds; the general ledger holds no figure below zero.
test("the general ledger's file holds each account's balances, lines and total, and each fund's total", () => {
  render(<GeneralLedger data={LEDGER} />);
  const wanted: Want[][] = [];
  for (const fund of LEDGER.funds) {
    const table = within(
      screen.getByRole("region", { name: fund.name }),
    ).getByRole("table", { name: fund.name });
    // The account a row stands under: its code and its name, which the
    // heading row shows as one text.
    let heading = "";
    for (const row of sheetRows(table)) {
      if ("heading" in row) {
        heading = row.heading;
        continue;
      }
      const [
        dayShown = "",
        entry = "",
        by = "",
        debit = "",
        credit = "",
        balance = "",
      ] = row.cells;
      const code = heading.slice(0, heading.indexOf(" "));
      const name = heading.slice(heading.indexOf(" ") + 1);
      const isBalance =
        entry === "Opening balance" || entry === "Closing balance";
      // The table's foot is the fund's total, under no account.
      const isFundTotal = row.foot;
      wanted.push([
        isBalance ? BALANCE : row.total ? TOTAL : ITEM,
        text(fund.name),
        isFundTotal ? EMPTY : text(code),
        isFundTotal ? EMPTY : text(name),
        dayShown === "" ? EMPTY : { dayShown },
        text(entry),
        by === "" ? EMPTY : text(by),
        // A balance's row has no debit and no credit. A line fills both:
        // its amount, and `0.00` for the cell the table leaves empty.
        ...(isBalance ? [EMPTY, EMPTY] : [figure(debit), figure(credit)]),
        // A balance fills both of its fields; no other row has one.
        ...(isBalance ? sidesOfCell(balance).map(cents) : [EMPTY, EMPTY]),
      ]);
      if (!isBalance) {
        expect(balance).toBe("");
      }
    }
  }
  // Four accounts with three, two, one and no line, and a total; two
  // accounts with no line, and a total.
  expect(wanted).toHaveLength(4 * 3 + 6 + 1 + 2 * 3 + 1);
  const file = generalLedgerCsv(LEDGER);
  const rows = hold(file, LEDGER_COLUMNS, wanted);
  expect(rows.slice(0, 6)).toEqual([
    [
      "Balance",
      "Operating fund",
      "1000",
      "Operating cash",
      "",
      "Opening balance",
      "",
      "",
      "",
      "1000.00",
      "0.00",
    ],
    [
      "Item",
      "Operating fund",
      "1000",
      "Operating cash",
      "2025-02-03",
      "Payment received",
      "system",
      "347.00",
      "0.00",
      "",
      "",
    ],
    [
      "Item",
      "Operating fund",
      "1000",
      "Operating cash",
      "2025-02-10",
      "Payment of invoice GKD-7",
      "manager@alder.example.com",
      "0.00",
      "1058.74",
      "",
      "",
    ],
    [
      "Item",
      "Operating fund",
      "1000",
      "Operating cash",
      "2025-02-12",
      "Payment received",
      "manager@alder.example.com",
      "200.00",
      "0.00",
      "",
      "",
    ],
    [
      "Total",
      "Operating fund",
      "1000",
      "Operating cash",
      "",
      "Total",
      "",
      "547.00",
      "1058.74",
      "",
      "",
    ],
    [
      "Balance",
      "Operating fund",
      "1000",
      "Operating cash",
      "",
      "Closing balance",
      "",
      "",
      "",
      "488.26",
      "0.00",
    ],
  ]);
  expect(rows.map((row) => row[0])).toEqual([
    ...["Balance", "Item", "Item", "Item", "Total", "Balance"],
    ...["Balance", "Item", "Item", "Total", "Balance"],
    ...["Balance", "Item", "Total", "Balance"],
    ...["Balance", "Total", "Balance"],
    "Total",
    ...["Balance", "Total", "Balance"],
    ...["Balance", "Total", "Balance"],
    "Total",
  ]);
  // An entry with a unit and one with a vendor, as the table words them,
  // and a credit balance under its side.
  expect(rows.map((row) => row[5])).toContain("Payment received · Unit 101");
  expect(rows.map((row) => row[5])).toContain(
    'Payment of the "gate" invoice · Gonzalez, King and Dodson',
  );
  expect(
    rows.find((row) => row[2] === "2000" && row[5] === "Closing balance"),
  ).toEqual([
    "Balance",
    "Operating fund",
    "2000",
    "Accounts payable",
    "",
    "Closing balance",
    "",
    "",
    "",
    "0.00",
    "1941.26",
  ]);
  // A fund's total holds no code and no account.
  expect(
    rows.filter((row) => row[2] === "").map((row) => row.slice(0, 9)),
  ).toEqual([
    ["Total", "Operating fund", "", "", "", "Total", "", "1605.74", "1605.74"],
    ["Total", "Reserve fund", "", "", "", "Total", "", "0.00", "0.00"],
  ]);
  // The rule of an amount, and the fields that are empty: Balance debit
  // and Balance credit on a line and on a row of totals, and Debit and
  // Credit on a balance's row.
  const amounts = LEDGER_COLUMNS.slice(7);
  const { zeros, negatives } = amountRule(file, amounts);
  expect(zeros).toBeGreaterThan(20);
  expect(negatives).toBe(0);
  for (const row of rows) {
    expect(
      row.slice(7).map((field) => field === ""),
      row.join(" | "),
    ).toEqual(
      row[0] === "Balance"
        ? [true, true, false, false]
        : [false, false, true, true],
    );
  }
  // The lines of a fund add up to its total; a fund with no line is held
  // by its zeros above.
  itemsAddUp(
    { columns: file.columns, rows: file.rows.slice(0, 19) },
    ["Debit", "Credit"],
    (row) => row.Fund ?? "",
  );
});

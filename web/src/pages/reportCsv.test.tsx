// A file holds what its table shows
// (docs/specs/b1-the-boards-monthly-list.md, B1-10). For each of the seven
// tables the table is drawn and the file made from one answer, and the
// file is read back from its bytes: its columns, one row for each row of
// the table that holds a figure, in the table's order, every amount held to
// the cents of the table's cell, every text to the cell's text or to the
// heading the row stands under, and every day to the day whose words the
// cell shows.
import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router";
import { beforeEach, expect, test, vi } from "vitest";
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
import { thingNames, thingText } from "../things";
import { AuditLog } from "./AuditLog";
import {
  CheckRegister,
  type CheckRegisterData,
  GeneralLedger,
  type GeneralLedgerData,
} from "./ledgerSheets";
import {
  auditLogCsv,
  auditLogCsvName,
  balanceSheetCsv,
  type CsvTable,
  checkRegisterCsv,
  generalLedgerCsv,
  incomeStatementCsv,
  MAX_LOG_FILE_ENTRIES,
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

// What the Audit log's page handed over when "Download CSV" was pressed, in
// the place of a real file (docs/specs/n1-names-and-records.md): no test
// makes one. No other test of this file presses that button.
const handed = vi.hoisted(() => ({
  files: [] as { name: string; bytes: Uint8Array }[],
}));
vi.mock("../download", () => ({
  saveFile: (name: string, bytes: Uint8Array) => {
    handed.files.push({ name, bytes });
  },
}));
beforeEach(() => {
  handed.files.length = 0;
});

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

// --- The Audit log's file (docs/specs/n1-names-and-records.md) ------------

type AuditEntry = components["schemas"]["AuditEntryOut"];
type AuditThing = NonNullable<AuditEntry["thing"]>;

// The thirteen columns of the log's file. It has no column Row: it holds
// entries alone.
const LOG_COLUMNS = [
  "Time (UTC)",
  "Actor",
  "Actor email",
  "Action",
  "Command",
  "Outcome",
  "Association",
  "What",
  "Invoice number",
  "Amount",
  "Day",
  "Month",
  "Version",
  "Rule kind",
];

const DANA_ID = "01960000-0000-7000-8000-0000000000d2";
const LOG_AGENT_ID = "01960000-0000-7000-8000-0000000000b1";

/** An entry of the log as the server sends one: a vendor added by a staff
 * member who has a name, for the company, naming nothing, but for what a
 * test gives it. */
function logEntry(
  given: Partial<AuditEntry> & Pick<AuditEntry, "id">,
): AuditEntry {
  return {
    occurred_at: "2026-12-01T17:03:11.482913Z",
    association_id: null,
    association_name: null,
    actor_type: "staff",
    actor_id: DANA_ID,
    actor_label: "Dana Whitcombe",
    actor_email: "manager1@example.com",
    command_name: "create_vendor",
    payload: {},
    outcome: "executed",
    proposal_id: null,
    error_code: null,
    error_detail: null,
    withheld: false,
    thing: null,
    ...given,
  };
}

/** A thing as the server sends one: null for what it has not. */
function logThing(
  kind: AuditThing["kind"],
  fields: Partial<AuditThing> = {},
): AuditThing {
  return {
    kind,
    command_name: null,
    name: null,
    name_set: null,
    home: null,
    invoice_number: null,
    amount_cents: null,
    day: null,
    period: null,
    version: null,
    target: null,
    ...fields,
  };
}

/** A file's text, as its bytes hold it. */
function textOfFile(table: CsvTable): string {
  return new TextDecoder("utf-8", { fatal: true }).decode(
    csvBytes(table.columns, table.rows),
  );
}

// protects=N1-31: the log's file is data: a thing's amount is a plain number of cents with no separator, its day and its month are as stored, a thing of no cents is `0.00` and one with no amount an empty field; a text a sheet would run, an actor's label, an association's name, a thing's name, is written with one apostrophe before it, and no other field is; a label that holds a comma and a double quote is one field; an agent's and the system's entries hold no address, and an entry of `set_staff_name` holds the address and the name the call set under What;
// fails_when=the thing is written into one cell as the page words it, with `1,250.00` in it, a thing's day or month is written in words, an amount has a separator or a sign of a currency, a zero is an empty field or an empty field a zero, a text that begins with `=`, `+`, `-` or `@` is written as it came, an apostrophe is put before a field that needs none, a label with a comma is two fields, an agent or the system is given an address, a person with no name is given none, the name a call set is left out of What, the done phrase is written for a call that was not carried out, or an entry whose time is no time is written all the same;
// no_claim=the entries are written by the test, and the file is read back from its bytes by this file's own reader. That a sheet does not run a field that begins with an apostrophe is the public guidance `csv.ts` follows and is not tried in a sheet.
test("the log's file is data: an amount as a plain number, a day and a month as stored, and a text a sheet would run made safe", () => {
  const bill = logEntry({
    id: "01960000-0000-7000-8000-00000000e801",
    command_name: "pay_vendor_bill",
    association_id: ASSOCIATION_ID,
    association_name: "Abbott Townhomes",
    thing: logThing("bill", {
      name: "Gonzalez, King and Dodson",
      invoice_number: "DEMO-0001",
      amount_cents: 125_000,
      day: "2025-03-10",
      period: "2025-02",
      version: 2,
    }),
  });
  const free = logEntry({
    id: "01960000-0000-7000-8000-00000000e802",
    thing: logThing("bill", { name: "Green Lawn Co", amount_cents: 0 }),
  });
  const bare = logEntry({
    id: "01960000-0000-7000-8000-00000000e803",
    thing: logThing("named", { name: "Green Lawn Co" }),
  });
  const formula = logEntry({
    id: "01960000-0000-7000-8000-00000000e804",
    actor_label: '=HYPERLINK("x")',
    actor_email: "manager2@example.com",
  });
  const plus = logEntry({
    id: "01960000-0000-7000-8000-00000000e805",
    association_id: ASSOCIATION_ID,
    association_name: "+1 Elm",
  });
  const minus = logEntry({
    id: "01960000-0000-7000-8000-00000000e806",
    thing: logThing("named", { name: "-Dash Plumbing" }),
  });
  const at = logEntry({
    id: "01960000-0000-7000-8000-00000000e807",
    thing: logThing("named", { name: "@home services" }),
  });
  const quoted = logEntry({
    id: "01960000-0000-7000-8000-00000000e808",
    actor_label: 'Lee, "Bo" Jones',
    actor_email: "manager3@example.com",
  });
  const agent = logEntry({
    id: "01960000-0000-7000-8000-00000000e809",
    actor_type: "agent",
    actor_id: LOG_AGENT_ID,
    actor_label: "Invoice agent",
    actor_email: null,
    command_name: "record_vendor_invoice",
    outcome: "proposed",
  });
  const renamed = logEntry({
    id: "01960000-0000-7000-8000-00000000e810",
    actor_type: "system",
    actor_id: null,
    actor_label: "system",
    actor_email: null,
    command_name: "set_staff_name",
    thing: logThing("named", {
      name: "manager1@example.com",
      name_set: "Dana Whitcombe",
    }),
  });
  const unnamed = logEntry({
    id: "01960000-0000-7000-8000-00000000e811",
    actor_label: "readonly@example.com",
    actor_email: "readonly@example.com",
  });
  // An entry as a test wrote one before this piece: no address at all.
  const { actor_email: _none, ...before } = logEntry({
    id: "01960000-0000-7000-8000-00000000e812",
    actor_label: "admin@alder.example.com",
  });
  const entries: AuditEntry[] = [
    bill,
    free,
    bare,
    formula,
    plus,
    minus,
    at,
    quoted,
    agent,
    renamed,
    unnamed,
    before,
  ];
  const table = auditLogCsv(entries);
  const { header, rows } = parse(table);
  expect(header).toEqual(LOG_COLUMNS);
  expect(rows).toHaveLength(entries.length);
  const row = (entry: AuditEntry) => rows[entries.indexOf(entry)] ?? [];

  // An amount, a day and a month: as data, each in its own column, with
  // the thing's names in What and nothing else of the thing there.
  expect(row(bill)).toEqual([
    "2026-12-01 17:03:11 UTC",
    "Dana Whitcombe",
    "manager1@example.com",
    "Paid a bill",
    "pay_vendor_bill",
    "Done",
    "Abbott Townhomes",
    "Gonzalez, King and Dodson",
    "DEMO-0001",
    "1250.00",
    "2025-03-10",
    "2025-02",
    "2",
    "",
  ]);
  const file = textOfFile(table);
  for (const words of ["1,250.00", "Mar 10", "February", "version", "$"]) {
    expect(file.includes(words), words).toBe(false);
  }
  // A thing of no cents, and one with no amount.
  expect(row(free)[9]).toBe("0.00");
  expect(row(bare)[9]).toBe("");
  expect(row(bare).slice(8)).toEqual(["", "", "", "", "", ""]);

  // What is the words of the thing's names, as the page begins the thing's
  // words, and nothing where an entry names nothing.
  for (const entry of entries) {
    const what = row(entry)[7] ?? "?";
    if (entry.thing === null) {
      expect(what, entry.id).toBe("");
    } else if (entry !== minus && entry !== at) {
      expect(what, entry.id).toBe(thingNames(entry.thing));
      expect(thingText(entry.thing).startsWith(what), entry.id).toBe(true);
    }
  }
  expect(thingText(bill.thing as AuditThing)).toBe(
    "Gonzalez, King and Dodson · DEMO-0001 · 1,250.00 · Mar 10, 2025 · February 2025 · version 2",
  );

  // The fields a sheet would run: one apostrophe before each, and before
  // no other field of the file.
  expect(row(formula)[1]).toBe(`'=HYPERLINK("x")`);
  expect(row(plus)[6]).toBe("'+1 Elm");
  expect(row(minus)[7]).toBe("'-Dash Plumbing");
  expect(row(at)[7]).toBe("'@home services");
  const madeSafe = rows.flatMap((fields, line) =>
    fields.flatMap((field, place) =>
      field.startsWith("'") ? [`${line}:${LOG_COLUMNS[place]}`] : [],
    ),
  );
  expect(madeSafe).toEqual([
    `${entries.indexOf(formula)}:Actor`,
    `${entries.indexOf(plus)}:Association`,
    `${entries.indexOf(minus)}:What`,
    `${entries.indexOf(at)}:What`,
  ]);
  // As the bytes hold them: quoted where a field holds a double quote or a
  // comma, with the quote written twice.
  expect(file).toContain(`,"'=HYPERLINK(""x"")",manager2@example.com,`);
  expect(file).toContain(`,"Lee, ""Bo"" Jones",manager3@example.com,`);
  expect(row(quoted)[1]).toBe('Lee, "Bo" Jones');

  // An agent and the system have no address; a person with no name has
  // the address under both; an entry that holds none has an empty field.
  expect(row(agent).slice(1, 7)).toEqual([
    "Invoice agent",
    "",
    "Record a bill",
    "record_vendor_invoice",
    "Proposed",
    "Company",
  ]);
  expect(row(renamed).slice(1, 8)).toEqual([
    "system",
    "",
    "Changed a staff member's name",
    "set_staff_name",
    "Done",
    "Company",
    "manager1@example.com · Dana Whitcombe",
  ]);
  expect(row(unnamed).slice(1, 3)).toEqual([
    "readonly@example.com",
    "readonly@example.com",
  ]);
  expect(row(before).slice(1, 3)).toEqual(["admin@alder.example.com", ""]);

  // An entry whose time is no time is refused, and so is a day of another
  // form, by the writer: no file is made of either.
  expect(() =>
    auditLogCsv([
      logEntry({
        id: "01960000-0000-7000-8000-00000000e813",
        occurred_at: "yesterday",
      }),
    ]),
  ).toThrow(RangeError);
  const oddDay = auditLogCsv([
    logEntry({
      id: "01960000-0000-7000-8000-00000000e814",
      thing: logThing("entry", { name: "Accrual", day: "March 10" }),
    }),
  ]);
  expect(() => csvBytes(oddDay.columns, oddDay.rows)).toThrow(RangeError);
});

// protects=N1-33 and N1-32: the log's file is named `audit-log.csv`, and with the days of the filters `audit-log-from-`, `audit-log-to-` or both days with `-to-` between them; the name holds no day of today; and a file holds at most 10,000 entries, a whole number of requests of 200;
// fails_when=a name holds an association, a report or a month as a table's file does, a first day is written as a last one, both days are written without `-to-`, a name with no day set holds a digit, or the limit is another number;
// no_claim=the days are handed in as the page hands them, already days; a text that is no day is never handed in, since the page sends only what `isDay` takes.
test("the log's file is named audit-log, with the days of the filters where they are set", () => {
  expect(auditLogCsvName(undefined, undefined)).toBe("audit-log.csv");
  expect(auditLogCsvName("2026-11-01", undefined)).toBe(
    "audit-log-from-2026-11-01.csv",
  );
  expect(auditLogCsvName(undefined, "2026-11-30")).toBe(
    "audit-log-to-2026-11-30.csv",
  );
  expect(auditLogCsvName("2026-11-01", "2026-11-30")).toBe(
    "audit-log-2026-11-01-to-2026-11-30.csv",
  );
  expect(auditLogCsvName(undefined, undefined)).not.toMatch(/[0-9]/);
  expect(MAX_LOG_FILE_ENTRIES).toBe(10_000);
  expect(MAX_LOG_FILE_ENTRIES % 200).toBe(0);
});

// protects=N1-30: with Actor and both days set, a press on "Download CSV" asks the list three times with the most a request gives and with those filters, page after page by the cursor, and hands over one file, named by the two days, whose rows are, entry for entry and in order, the rows the page lists when everything is loaded;
// fails_when=the requests of a file are sent without the actor or without a day, with the actor's label in the place of the id, with the page's fifty, or the cursor is not handed on; the file is what the page had loaded and not what the filters select; a row is out of its order; or a field is not the text of the page's cell;
// no_claim=the answers are stubbed, five entries by the cursor whatever is asked: that the server keeps exactly the chosen actor's entries of those days is the server's tests'. The file is held to `auditLogCsv` of the five entries, byte for byte, and its rows are read from that table.
test("with an actor and both days chosen, a file is asked for under them and holds the rows the page lists", async () => {
  const entries = [
    logEntry({
      id: "01960000-0000-7000-8000-00000000e901",
      occurred_at: "2026-11-30T23:59:59.999999Z",
      command_name: "approve_proposal",
      association_id: ASSOCIATION_ID,
      association_name: "Abbott Townhomes",
      thing: logThing("bill", {
        command_name: "record_vendor_invoice",
        name: "Gonzalez, King and Dodson",
        invoice_number: "DEMO-0001",
        amount_cents: 125_000,
      }),
    }),
    logEntry({
      id: "01960000-0000-7000-8000-00000000e902",
      occurred_at: "2026-11-20T12:00:00.000000Z",
      command_name: "make_board_packet",
      association_id: ASSOCIATION_ID,
      association_name: "Abbott Townhomes",
      thing: logThing("packet", { period: "2025-02", version: 3 }),
    }),
    logEntry({
      id: "01960000-0000-7000-8000-00000000e903",
      occurred_at: "2026-11-10T12:00:00.000000Z",
      command_name: "set_staff_name",
      thing: logThing("named", {
        name: "manager1@example.com",
        name_set: "Dana Whitcombe",
      }),
    }),
    logEntry({
      id: "01960000-0000-7000-8000-00000000e904",
      occurred_at: "2026-11-02T08:30:00.000000Z",
      command_name: "pay_vendor_bill",
      outcome: "held_over_cap",
      association_id: ASSOCIATION_ID,
      association_name: "Abbott Townhomes",
      thing: logThing("bill", {
        name: "Green Lawn Co",
        invoice_number: "DEMO-0002",
        amount_cents: 0,
        day: "2026-11-02",
      }),
    }),
    logEntry({
      id: "01960000-0000-7000-8000-00000000e905",
      occurred_at: "2026-11-01T00:00:00.000000Z",
      command_name: "update_vendor",
      outcome: "rejected_invalid",
    }),
  ];
  const { seen } = stubFetch({
    "GET /api/audit/commands": () => json(200, { items: [] }),
    "GET /api/audit/actors": () =>
      json(200, {
        items: [
          { type: "staff", id: DANA_ID, label: "Dana Whitcombe" },
          { type: "system", id: null, label: "system" },
        ],
      }),
    "GET /api/audit": (request) => {
      const cursor = new URL(request.url).searchParams.get("cursor");
      if (cursor === null) {
        return json(200, {
          items: entries.slice(0, 2),
          next_cursor: "after-two",
        });
      }
      if (cursor === "after-two") {
        return json(200, {
          items: entries.slice(2, 4),
          next_cursor: "after-four",
        });
      }
      return json(200, { items: entries.slice(4), next_cursor: null });
    },
  });
  const ofTheList = () =>
    seen().filter((request) => request.startsWith("GET /api/audit?"));
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await screen.findByRole("table");

  // The actor and both days.
  const actor = screen.getByLabelText("Actor");
  await vi.waitFor(() =>
    expect(within(actor).getAllByRole("option")).toHaveLength(3),
  );
  await user.selectOptions(
    actor,
    within(actor).getByRole("option", { name: "Dana Whitcombe" }),
  );
  fireEvent.change(screen.getByLabelText("From"), {
    target: { value: "2026-11-01" },
  });
  fireEvent.change(screen.getByLabelText("To"), {
    target: { value: "2026-11-30" },
  });
  const under = `actor_type=staff&actor_id=${DANA_ID}&from_day=2026-11-01&to_day=2026-11-30`;
  await vi.waitFor(() =>
    expect(ofTheList().at(-1)).toBe(`GET /api/audit?limit=50&${under}`),
  );
  await screen.findByRole("table");
  expect(screen.getAllByRole("row")).toHaveLength(3);

  // The press: three requests, each under the filters, and one file.
  await user.click(screen.getByRole("button", { name: "Download CSV" }));
  await vi.waitFor(() => expect(handed.files).toHaveLength(1));
  expect(
    ofTheList().filter((request) => request.includes("limit=200")),
  ).toEqual([
    `GET /api/audit?limit=200&${under}`,
    `GET /api/audit?limit=200&${under}&cursor=after-two`,
    `GET /api/audit?limit=200&${under}&cursor=after-four`,
  ]);
  expect(handed.files[0]?.name).toBe("audit-log-2026-11-01-to-2026-11-30.csv");
  const table = auditLogCsv(entries);
  expect(
    new TextDecoder("utf-8", { fatal: true }).decode(handed.files[0]?.bytes),
  ).toBe(textOfFile(table));

  // Everything loaded: the page's five rows are the file's, in order.
  await user.click(screen.getByRole("button", { name: "Load more" }));
  await vi.waitFor(() => expect(screen.getAllByRole("row")).toHaveLength(5));
  await user.click(screen.getByRole("button", { name: "Load more" }));
  await vi.waitFor(() => expect(screen.getAllByRole("row")).toHaveLength(6));
  expect(screen.queryByRole("button", { name: "Load more" })).toBeNull();
  const { header, rows } = parse(table);
  expect(header).toEqual(LOG_COLUMNS);
  const [, ...pageRows] = screen.getAllByRole("row");
  expect(rows).toHaveLength(pageRows.length);
  for (const [place, line] of rows.entries()) {
    const [time, who, action, what, outcome, association] = within(
      pageRows[place] as HTMLElement,
    ).getAllByRole("cell");
    const where = `row ${place + 1}: ${line.join(" | ")}`;
    expect(line[0], where).toBe(
      time?.querySelector("time")?.getAttribute("title"),
    );
    expect(line[1], where).toBe(who?.firstChild?.textContent);
    expect(line[2], where).toBe(
      who?.querySelector("span.actor-email")?.textContent,
    );
    expect(line[3], where).toBe(
      action?.querySelector("span.command-phrase")?.textContent,
    );
    expect(line[4], where).toBe(
      action?.querySelector("span.command-name")?.textContent,
    );
    expect(line[5], where).toBe(outcome?.textContent);
    expect(line[6], where).toBe(association?.textContent);
    expect(what?.textContent?.startsWith(line[7] ?? "?"), where).toBe(true);
  }
  // The thing's values, each in its column, as the things hold them.
  expect(rows.map((line) => line.slice(7))).toEqual([
    [
      "Record a bill · Gonzalez, King and Dodson",
      "DEMO-0001",
      "1250.00",
      "",
      "",
      "",
      "",
    ],
    ["", "", "", "", "2025-02", "3", ""],
    ["manager1@example.com · Dana Whitcombe", "", "", "", "", "", ""],
    ["Green Lawn Co", "DEMO-0002", "0.00", "2026-11-02", "", "", ""],
    ["", "", "", "", "", "", ""],
  ]);
});

// protects=N1-31, the page's half: the file the Audit log's page hands over is the bytes the one writer gives the log's table, so a label, an association's name and a thing's name that a sheet would run each stand in the handed bytes with one apostrophe before them, and no field of the file begins with `=`, `+`, `-` or `@`;
// fails_when=the page writes its file by a writer of its own, or takes the apostrophe off a text before it hands the file over, so that a text a sheet would run is written as it came;
// no_claim=the answers are stubbed, one page of four entries with no amount among them, so a field that begins with a minus sign is a text. That the writer puts the apostrophe is the test of the log's file as data, above, and `csv.test.ts`'s; this test holds that the page hands over what the writer wrote. It was added after deliberate break 64, made in the page, was caught by no test.
test("the file the page hands over holds a text a sheet would run with its apostrophe", async () => {
  const entries = [
    logEntry({
      id: "01960000-0000-7000-8000-00000000e951",
      actor_label: '=HYPERLINK("x")',
      actor_email: "manager2@example.com",
    }),
    logEntry({
      id: "01960000-0000-7000-8000-00000000e952",
      occurred_at: "2026-11-30T12:00:00.000000Z",
      association_id: ASSOCIATION_ID,
      association_name: "+1 Elm",
    }),
    logEntry({
      id: "01960000-0000-7000-8000-00000000e953",
      occurred_at: "2026-11-29T12:00:00.000000Z",
      thing: logThing("named", { name: "-Dash Plumbing" }),
    }),
    logEntry({
      id: "01960000-0000-7000-8000-00000000e954",
      occurred_at: "2026-11-28T12:00:00.000000Z",
      thing: logThing("named", { name: "@home services" }),
    }),
  ];
  stubFetch({
    "GET /api/audit/commands": () => json(200, { items: [] }),
    "GET /api/audit/actors": () => json(200, { items: [] }),
    "GET /api/audit": () => json(200, { items: entries, next_cursor: null }),
  });
  renderAt("/audit", <AuditLog />);
  const user = userEvent.setup();
  await screen.findByRole("table");
  expect(screen.getAllByRole("row")).toHaveLength(5);

  await user.click(screen.getByRole("button", { name: "Download CSV" }));
  await vi.waitFor(() => expect(handed.files).toHaveLength(1));
  expect(handed.files[0]?.name).toBe("audit-log.csv");
  const file = new TextDecoder("utf-8", { fatal: true }).decode(
    handed.files[0]?.bytes,
  );

  // The handed bytes are the writer's, of the log's table of these entries.
  expect(file).toBe(textOfFile(auditLogCsv(entries)));
  // And, read in the handed bytes themselves: each text a sheet would run
  // stands with one apostrophe before it.
  expect(file).toContain(`,"'=HYPERLINK(""x"")",manager2@example.com,`);
  expect(file).toContain(",'+1 Elm,");
  expect(file).toContain(",'-Dash Plumbing,");
  expect(file).toContain(",'@home services,");
  // No field of the file begins as a formula does: at a line's start or
  // after a comma, with or without the double quote of a quoted field.
  const lines = file.split("\r\n");
  expect(lines).toHaveLength(entries.length + 2);
  for (const line of lines) {
    expect(line, line).not.toMatch(/(^|,)"?[=+\-@]/);
  }
});

// --- Inspections by hand (docs/specs/m4-7-1-inspections.md) ----------------

// protects=Audit log rule 3, as inspections by hand lengthen it: the file gives the kind of rule a thing of an inspection is of a column of its own, "Rule kind", after the last value the file had, and its cell holds the kind as stored, as the file's other values are data; an entry whose thing has no kind, and an entry that names nothing, has an empty field there; and the column What holds the thing's names and not the kind;
// fails_when=the column is missing, is named otherwise or stands anywhere but last, its cell holds the kind's name as a page words it, as "Trash containers", a thing with no kind or a thing written before the value came has anything but an empty field, an entry that names nothing has a field more or fewer than the columns, or the kind is written into What a second time;
// no_claim=the entries are written by the test, a thing of each of the four kinds this piece adds among them; that the server sends the kind for the five commands whose rule reads one is `server/work/tests/test_things.py`'s.
test("the log's file holds the kind of rule as stored, in a column of its own after the others", () => {
  const rule = logEntry({
    id: "01960000-0000-7000-8000-00000000e901",
    command_name: "record_inspection_rule",
    thing: logThing("inspection_rule", {
      name: "Rules and Regulations of Taylor Homeowners Association",
      rule_kind: "trash_containers",
    }),
  });
  const round = logEntry({
    id: "01960000-0000-7000-8000-00000000e902",
    command_name: "start_inspection_round",
    thing: logThing("inspection_round", { day: "2025-02-12" }),
  });
  const photograph = logEntry({
    id: "01960000-0000-7000-8000-00000000e903",
    command_name: "add_inspection_photograph",
    thing: logThing("inspection_photograph", {
      home: "0042",
      day: "2025-02-12",
    }),
  });
  const finding = logEntry({
    id: "01960000-0000-7000-8000-00000000e904",
    command_name: "record_inspection_finding",
    thing: logThing("violation", {
      home: "0042",
      day: "2025-02-12",
      rule_kind: "lawn",
    }),
  });
  const closing = logEntry({
    id: "01960000-0000-7000-8000-00000000e905",
    command_name: "close_violation",
    thing: logThing("violation", { home: "0042", rule_kind: "vehicles" }),
  });
  // A thing with the kind null, one written before the value came, and an
  // entry that names nothing.
  const without = logEntry({
    id: "01960000-0000-7000-8000-00000000e906",
    thing: logThing("named", { name: "Green Lawn Co", rule_kind: null }),
  });
  const before = logEntry({
    id: "01960000-0000-7000-8000-00000000e907",
    thing: logThing("named", { name: "Green Lawn Co" }),
  });
  expect(Object.hasOwn(before.thing ?? {}, "rule_kind")).toBe(false);
  const nothing = logEntry({ id: "01960000-0000-7000-8000-00000000e908" });
  const entries = [
    rule,
    round,
    photograph,
    finding,
    closing,
    without,
    before,
    nothing,
  ];
  const table = auditLogCsv(entries);
  const { header, rows } = parse(table);

  // The last column, after Version.
  expect(header.at(-1)).toBe("Rule kind");
  expect(header.at(-2)).toBe("Version");
  expect(header).toHaveLength(14);
  for (const line of rows) {
    expect(line).toHaveLength(header.length);
  }
  // What, then the thing's values each in its column: the kind as stored.
  expect(rows.map((line) => [line[3], ...line.slice(7)])).toEqual([
    [
      "Recorded an inspection rule",
      "Rules and Regulations of Taylor Homeowners Association",
      "",
      "",
      "",
      "",
      "",
      "trash_containers",
    ],
    ["Started an inspection round", "", "", "", "2025-02-12", "", "", ""],
    [
      "Added an inspection photograph",
      "Home 0042",
      "",
      "",
      "2025-02-12",
      "",
      "",
      "",
    ],
    ["Recorded a finding", "Home 0042", "", "", "2025-02-12", "", "", "lawn"],
    ["Closed a violation", "Home 0042", "", "", "", "", "", "vehicles"],
    ["Added a vendor", "Green Lawn Co", "", "", "", "", "", ""],
    ["Added a vendor", "Green Lawn Co", "", "", "", "", "", ""],
    ["Added a vendor", "", "", "", "", "", "", ""],
  ]);
  // The kind's name as a page words it is nowhere in the file.
  const file = textOfFile(table);
  for (const words of ["Trash containers", "Vehicles", "Lawn ·"]) {
    expect(file.includes(words), words).toBe(false);
  }
});

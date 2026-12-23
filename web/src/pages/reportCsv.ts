// The rows of the seven files a table of the screens can be taken away as
// (docs/specs/b1-the-boards-monthly-list.md): one function for each table,
// from the answer the page holds and from nothing drawn. `web/src/csv.ts`
// writes the bytes.
//
// A file is data. Its first column, Row, says what a row is: `Item` for a
// thing of its own, `Total` for a subtotal or a total the table shows, and
// `Balance` for an opening or a closing balance of the general ledger. A
// row that only heads a group is no row of a file: its words stand in a
// column of every row under it. An amount goes in as cents and a day as
// stored, and a field is empty only where the table has no figure for that
// row at all. Every other text is the word the table shows.
//
// The balance sheet's rows and the income statement's are those the two
// functions of `statementSheets.tsx` give, so that a total across the funds
// and a difference are worked out where the table is drawn from and never
// a second time.
//
// The Audit log's file is one more (docs/specs/n1-names-and-records.md).
// Its rows are entries alone, so it has no column Row, and they are made
// from the answers the page asks for when its button is pressed, since a
// page of the log is not the log.
import type { components } from "../api/schema";
import { entryPhrase } from "../commands";
import { amount, type Cell, day, NOTHING, text } from "../csv";
import { OUTCOME } from "../states";
import { thingNames } from "../things";
import { utcTitle } from "../times";
import { associationText, WITHHELD } from "./AuditLog";
import {
  type CheckRegisterData,
  CLOSING_BALANCE,
  forText,
  type GeneralLedgerData,
  numberText,
  OPENING_BALANCE,
  paidByText,
  TOTAL,
} from "./ledgerSheets";
import {
  type BalanceSheetData,
  balanceSheetOf,
  type IncomeStatementData,
  incomeStatementOf,
  type PayablesData,
  type ReceivablesData,
} from "./statementSheets";
import { entryText, GROUP_TEXT } from "./TrialBalance";

type TrialBalanceData = components["schemas"]["TrialBalanceOut"];
type Aged = components["schemas"]["AgedOut"];

/** A table as a file holds it: the columns' names, and the rows. */
export type CsvTable = { columns: string[]; rows: Cell[][] };

// What the first column says a row is.
const ITEM = text("Item");
const TOTAL_ROW = text("Total");
const BALANCE = text("Balance");

/** A text of the table, or nothing where the table's cell is empty. */
function textOrNothing(value: string | null | undefined): Cell {
  return value === null || value === undefined || value === ""
    ? NOTHING
    : text(value);
}

/** The trial balance: each account, each group's row of totals, and each
 * fund's "Total". A row of totals holds no opening balance. */
export function trialBalanceCsv(data: TrialBalanceData): CsvTable {
  const rows: Cell[][] = [];
  for (const fund of data.funds) {
    for (const group of fund.groups) {
      const words = GROUP_TEXT[group.type];
      for (const account of fund.accounts) {
        if (account.type !== group.type) {
          continue;
        }
        rows.push([
          ITEM,
          text(fund.name),
          text(words.heading),
          text(account.code),
          text(account.name),
          amount(account.opening_debit_cents),
          amount(account.opening_credit_cents),
          amount(account.debit_cents),
          amount(account.credit_cents),
          amount(account.closing_debit_cents),
          amount(account.closing_credit_cents),
        ]);
      }
      rows.push([
        TOTAL_ROW,
        text(fund.name),
        text(words.heading),
        NOTHING,
        text(words.total),
        NOTHING,
        NOTHING,
        amount(group.debit_cents),
        amount(group.credit_cents),
        amount(group.closing_debit_cents),
        amount(group.closing_credit_cents),
      ]);
    }
    rows.push([
      TOTAL_ROW,
      text(fund.name),
      NOTHING,
      NOTHING,
      text(TOTAL),
      NOTHING,
      NOTHING,
      amount(fund.debit_cents),
      amount(fund.credit_cents),
      amount(fund.closing_debit_cents),
      amount(fund.closing_credit_cents),
    ]);
  }
  return {
    columns: [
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
    ],
    rows,
  };
}

/** The balance sheet: every row of the table, with a column for each fund
 * under its name and one for their total where the table has it. A row the
 * sheet marks with a rule is a total. */
export function balanceSheetCsv(data: BalanceSheetData): CsvTable {
  const sheet = balanceSheetOf(data);
  const withTotal = sheet.funds.length > 1;
  const figures = (row: (typeof sheet)["foot"]): Cell[] => [
    ...row.cells.map((cell) => amount(cell.cents)),
    ...(withTotal ? [amount(row.totalCents)] : []),
  ];
  const rows: Cell[][] = [];
  for (const section of sheet.sections) {
    for (const row of section.rows) {
      rows.push([
        row.rule === "none" ? ITEM : TOTAL_ROW,
        text(section.heading),
        text(row.label),
        ...figures(row),
      ]);
    }
  }
  rows.push([
    TOTAL_ROW,
    NOTHING,
    text(sheet.foot.label),
    ...figures(sheet.foot),
  ]);
  return {
    columns: [
      "Row",
      "Section",
      "Account",
      ...sheet.funds.map((fund) => fund.name),
      ...(withTotal ? [TOTAL] : []),
    ],
    rows,
  };
}

/** The income statement: each account of each fund, its two totals and its
 * net income. Where no budget was adopted the budget and the difference
 * fields are empty: the table has no figure there. */
export function incomeStatementCsv(data: IncomeStatementData): CsvTable {
  const sheet = incomeStatementOf(data);
  const rows: Cell[][] = [];
  for (const fund of sheet.funds) {
    for (const row of [...fund.body, fund.foot]) {
      rows.push([
        row.rule === "none" ? ITEM : TOTAL_ROW,
        text(fund.name),
        text(row.label),
        ...row.cells.map((cell) =>
          cell.cents === null ? NOTHING : amount(cell.cents),
        ),
      ]);
    }
  }
  return {
    columns: [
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
    ],
    rows,
  };
}

// The five columns of a statement by age, as the tables head them.
const AGE_COLUMNS = [
  "0 to 30 days",
  "31 to 60 days",
  "61 to 90 days",
  "Over 90 days",
  "Owed",
];

function ageCells(aged: Aged): Cell[] {
  return [
    amount(aged.days_0_30_cents),
    amount(aged.days_31_60_cents),
    amount(aged.days_61_90_cents),
    amount(aged.days_over_90_cents),
    amount(aged.owed_cents),
  ];
}

/** Owners' balances by age: each unit, and the "Total". */
export function receivablesCsv(data: ReceivablesData): CsvTable {
  return {
    columns: ["Row", "Unit", ...AGE_COLUMNS, "Credit"],
    rows: [
      ...data.items.map((item) => [
        ITEM,
        text(item.unit.label),
        ...ageCells(item),
        amount(item.prepaid_cents),
      ]),
      [
        TOTAL_ROW,
        text(TOTAL),
        ...ageCells(data.totals),
        amount(data.totals.prepaid_cents),
      ],
    ],
  };
}

/** Vendors' bills by age: each vendor of each fund that owes, and that
 * fund's "Total". A fund with nothing owed has no table and no row. */
export function payablesCsv(data: PayablesData): CsvTable {
  const rows: Cell[][] = [];
  for (const fund of data.funds) {
    if (fund.items.length === 0) {
      continue;
    }
    for (const item of fund.items) {
      rows.push([
        ITEM,
        text(fund.name),
        text(item.vendor.name),
        ...ageCells(item),
      ]);
    }
    rows.push([
      TOTAL_ROW,
      text(fund.name),
      text(TOTAL),
      ...ageCells(fund.totals),
    ]);
  }
  return { columns: ["Row", "Fund", "Vendor", ...AGE_COLUMNS], rows };
}

/** The check register: each payment of each cash account that has one, and
 * that account's "Total". An account with no payment has no table and no
 * row. The fund, the code, the cash account and the bank account are the
 * answer's. */
export function checkRegisterCsv(data: CheckRegisterData): CsvTable {
  const rows: Cell[][] = [];
  for (const account of data.accounts) {
    if (account.lines.length === 0) {
      continue;
    }
    const place = [
      text(account.fund.name),
      text(account.account.code),
      text(account.account.name),
      textOrNothing(account.bank_account?.name),
    ];
    for (const line of account.lines) {
      rows.push([
        ITEM,
        ...place,
        day(line.entry_date),
        text(paidByText(line)),
        textOrNothing(numberText(line)),
        textOrNothing(line.payee?.name),
        textOrNothing(line.invoice_number),
        textOrNothing(forText(line)),
        amount(line.amount_cents),
      ]);
    }
    rows.push([
      TOTAL_ROW,
      ...place,
      NOTHING,
      text(TOTAL),
      NOTHING,
      NOTHING,
      NOTHING,
      NOTHING,
      account.total_cents === null ? NOTHING : amount(account.total_cents),
    ]);
  }
  return {
    columns: [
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
    ],
    rows,
  };
}

/** The general ledger: for each account its opening balance, its lines, its
 * "Total" and its closing balance, and each fund's "Total". A balance fills
 * both of its fields, and so does a line's amount. */
export function generalLedgerCsv(data: GeneralLedgerData): CsvTable {
  const rows: Cell[][] = [];
  for (const fund of data.funds) {
    for (const account of fund.accounts) {
      const place = [text(fund.name), text(account.code), text(account.name)];
      const balance = (
        words: string,
        debitCents: number,
        creditCents: number,
      ): Cell[] => [
        BALANCE,
        ...place,
        NOTHING,
        text(words),
        NOTHING,
        NOTHING,
        NOTHING,
        amount(debitCents),
        amount(creditCents),
      ];
      rows.push(
        balance(
          OPENING_BALANCE,
          account.opening_debit_cents,
          account.opening_credit_cents,
        ),
      );
      for (const line of account.lines) {
        rows.push([
          ITEM,
          ...place,
          day(line.entry_date),
          textOrNothing(entryText(line)),
          textOrNothing(line.posted_by),
          amount(line.debit_cents),
          amount(line.credit_cents),
          NOTHING,
          NOTHING,
        ]);
      }
      rows.push([
        TOTAL_ROW,
        ...place,
        NOTHING,
        text(TOTAL),
        NOTHING,
        amount(account.debit_cents),
        amount(account.credit_cents),
        NOTHING,
        NOTHING,
      ]);
      rows.push(
        balance(
          CLOSING_BALANCE,
          account.closing_debit_cents,
          account.closing_credit_cents,
        ),
      );
    }
    rows.push([
      TOTAL_ROW,
      text(fund.name),
      NOTHING,
      NOTHING,
      NOTHING,
      text(TOTAL),
      NOTHING,
      amount(fund.debit_cents),
      amount(fund.credit_cents),
      NOTHING,
      NOTHING,
    ]);
  }
  return {
    columns: [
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
    ],
    rows,
  };
}

type AuditEntry = components["schemas"]["AuditEntryOut"];

/** The most entries a file of the Audit log holds: fifty requests of the
 * two hundred entries the log's reading gives at most. The number is the
 * page's to hold, and where the filters select more it hands no file
 * over: a part of the log is never given as the whole. */
export const MAX_LOG_FILE_ENTRIES = 10_000;

/**
 * The Audit log: one row for each entry, in the order given, which is the
 * log's own, newest first. The time is the UTC value to the second, the
 * text the page shows over a time; the actor's email address stands in a
 * column of its own, also where it is the label itself, and is empty for
 * an agent and for the system; the phrase, the outcome's words and the
 * association are the words the page shows, and the command's name is as
 * stored. An entry's thing is data: the words of its names in one column,
 * and its number, its amount, its day, its month and its version each in
 * a column of their own, as stored, empty where the thing has none. The
 * kind of rule a thing of an inspection is of
 * (docs/specs/m4-7-1-inspections.md) is the last of them, as stored. The
 * file holds no payload, no id, no proposal, no key, no target and no
 * detail of an error. An entry whose time is no time is refused.
 */
export function auditLogCsv(entries: AuditEntry[]): CsvTable {
  return {
    columns: [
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
    ],
    rows: entries.map((entry) => {
      const time = utcTitle(entry.occurred_at);
      if (time === undefined) {
        throw new RangeError(`not a time: ${entry.occurred_at}`);
      }
      const thing = entry.withheld ? null : entry.thing;
      return [
        text(time),
        text(entry.actor_label),
        textOrNothing(entry.actor_email),
        text(entryPhrase(entry.command_name, entry.outcome)),
        text(entry.command_name),
        text(OUTCOME[entry.outcome].text),
        text(associationText(entry)),
        // A bill that a person is still to check: the words of the page, and
        // no value of the thing in any column.
        textOrNothing(
          entry.withheld ? WITHHELD : thing === null ? null : thingNames(thing),
        ),
        textOrNothing(thing?.invoice_number),
        thing === null || thing.amount_cents === null
          ? NOTHING
          : amount(thing.amount_cents),
        thing === null || thing.day === null ? NOTHING : day(thing.day),
        textOrNothing(thing?.period),
        thing === null || thing.version === null
          ? NOTHING
          : text(String(thing.version)),
        textOrNothing(thing?.rule_kind),
      ];
    }),
  };
}

/**
 * The name of the Audit log's file: `audit-log.csv`, and with the days the
 * filters hold, a first day, a last day or both, the days in it as they
 * are stored. The log is the company's, so the name holds no association,
 * and it holds no day but the filters' own.
 */
export function auditLogCsvName(
  fromDay: string | undefined,
  toDay: string | undefined,
): string {
  if (fromDay !== undefined && toDay !== undefined) {
    return `audit-log-${fromDay}-to-${toDay}.csv`;
  }
  if (fromDay !== undefined) {
    return `audit-log-from-${fromDay}.csv`;
  }
  if (toDay !== undefined) {
    return `audit-log-to-${toDay}.csv`;
  }
  return "audit-log.csv";
}

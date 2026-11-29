// The tables of the two money pages (docs/specs/u6-money-pages.md): the
// four statements as the Statements page draws them, and the two parts the
// Bank reconciliation page shares with them, the cell of a figure and the
// heading of a sheet with the lines under it.
//
// These are the page's own tables. A board packet is not drawn with them:
// a packet of content_version 1 is drawn with the tables of
// `statementTables.tsx`, which stay as they are (packet rule 2 of
// CLAUDE.md). Every table here carries the class `sheet` and none the class
// `statement`, so that no rule of the style sheet a packet is drawn by
// reaches it, and none of this file's reaches a packet.
//
// Money is written by `tableCents` of `web/src/money.ts`: a negative figure
// in parentheses, a zero as a dash. A cell stays empty where its column has
// no figure for the row at all. Where a statement adds, it adds across and
// never down, by `addCents`: every figure of a fund's column is the
// server's. What is added is added before anything is drawn, by the two
// functions `balanceSheetOf` and `incomeStatementOf`, so that the page can
// say that a statement could not be shown when a sum cannot be held
// exactly.
//
// A verdict keeps the class it has on every page, `in-balance`. This file
// writes no class of a pill: a month's state is the page's.
import { Fragment, type ReactNode, useId } from "react";
import type { components } from "../api/schema";
import { dayInFull, dayInWords, monthInWords } from "../dates";
import { addCents, tableCents } from "../money";

export type BalanceSheetData = components["schemas"]["BalanceSheetOut"];
type BalanceSheetFund = components["schemas"]["BalanceSheetFundOut"];
type BalanceSheetAccount = components["schemas"]["BalanceSheetAccountOut"];
export type IncomeStatementData = components["schemas"]["IncomeStatementOut"];
type IncomeFigures = components["schemas"]["IncomeFiguresOut"];
export type ReceivablesData = components["schemas"]["ReceivablesAgingOut"];
export type PayablesData = components["schemas"]["PayablesAgingOut"];
type PayablesFund = components["schemas"]["PayablesFundOut"];
type Aged = components["schemas"]["AgedOut"];
type Period = components["schemas"]["PeriodOut"];

// --- What every sheet has ------------------------------------------------------

/** The currency, stated once on a page: no cell holds a sign. */
export const CURRENCY_LINE = "Amounts in US dollars";

/** What paper keeps of an open month's pill. */
const OPEN_MONTH_LINE = "This month is not closed. Its figures can change.";

/**
 * The cell of a figure: the text a function of `money.ts` wrote, set right
 * in tabular numerals. The closing parenthesis of a negative figure stands
 * in an element of its own, which the style sheet hangs to the right of the
 * column's edge, so that the last digit of a figure stands in the same
 * place whether or not the figure is in parentheses. The cell's text is the
 * function's and holds nothing else. An empty text is an empty cell: the
 * column has no figure for the row.
 */
export function FigureCell({ text }: { text: string }) {
  if (text === "") {
    return <td className="number" />;
  }
  if (text.endsWith(")")) {
    return (
      <td className="number">
        {text.slice(0, -1)}
        <span className="hang">)</span>
      </td>
    );
  }
  return <td className="number">{text}</td>;
}

/**
 * The heading of a sheet, of level 2, and the lines under it: what day or
 * month the sheet is of, and the currency.
 */
export function SheetHead({
  title,
  lines,
}: {
  title: string;
  lines: string[];
}) {
  return (
    <div className="sheet-head">
      <h2>{title}</h2>
      {lines.map((line) => (
        <p key={line} className="sheet-line">
          {line}
        </p>
      ))}
    </div>
  );
}

/** The lines of a statement's heading, with one more for an open month. */
export function linesOf(period: Period, lines: string[]): string[] {
  return period.status === "open" ? [...lines, OPEN_MONTH_LINE] : lines;
}

/** One fund of a statement: its name as a heading, and what is under it. */
export function FundSection({
  name,
  children,
}: {
  name: string;
  children: ReactNode;
}) {
  const headingId = useId();
  return (
    <section className="statement-fund" aria-labelledby={headingId}>
      <h3 id={headingId}>{name}</h3>
      {children}
    </section>
  );
}

/** Whether a statement and the books agree. */
function Verdict({
  holds,
  yes,
  no,
}: {
  holds: boolean;
  yes: string;
  no: string;
}) {
  if (holds) {
    return <p className="in-balance">{yes}</p>;
  }
  return (
    <p className="error" role="alert">
      {no}
    </p>
  );
}

/**
 * The rule a row of totals has: a subtotal a single rule above its
 * figures, and a final total a single rule above them and a double rule
 * under them.
 */
type Rule = "none" | "single" | "double";

/**
 * The classes of a row, by its rule. In a table's body a row of totals
 * stands on the head's ground, as a subtotal; a table's foot gives its row
 * that by itself.
 */
export function rowClass(rule: Rule, inFoot = false): string | undefined {
  if (rule === "single") {
    return "sheet-subtotal";
  }
  if (rule === "double") {
    return inFoot ? "sheet-total" : "sheet-subtotal sheet-total";
  }
  return undefined;
}

// --- Balance sheet -------------------------------------------------------------

/** A row of the balance sheet: its figure in each fund's column, in the
 * order of the funds, and their sum across. */
type BalanceRow = {
  key: string;
  label: string;
  cells: { fund: string; cents: number }[];
  totalCents: number;
  rule: Rule;
};

/** A section of the balance sheet: its heading and its rows. */
type BalanceSection = { heading: string; rows: BalanceRow[] };

/** The balance sheet with its funds side by side, ready to be drawn. */
export type BalanceSheetSheet = {
  period: Period;
  funds: { code: string; name: string }[];
  sections: BalanceSection[];
  foot: BalanceRow;
  /** The names of the funds whose two totals are not equal. */
  outOfBalance: string[];
};

/**
 * The balance sheet as one table: a column for each fund, in the order
 * sent, and what each row comes to across them. An account belongs to one
 * fund, so its row holds its amount in that fund's column and nothing, a
 * zero, in every other. The six other rows hold each fund's own figure, as
 * sent. Every sum here is across a row and made by `addCents`, which
 * refuses, with a `RangeError`, a sum a browser cannot hold exactly.
 */
export function balanceSheetOf(data: BalanceSheetData): BalanceSheetSheet {
  const funds = data.funds;
  const across = (
    key: string,
    label: string,
    rule: Rule,
    of: (fund: BalanceSheetFund) => number,
  ): BalanceRow => {
    const cells = funds.map((fund) => ({ fund: fund.code, cents: of(fund) }));
    return {
      key,
      label,
      cells,
      totalCents: addCents(...cells.map((cell) => cell.cents)),
      rule,
    };
  };
  // The accounts of a section stand one fund after another, each fund's in
  // the order sent.
  const accounts = (
    of: (fund: BalanceSheetFund) => BalanceSheetAccount[],
  ): BalanceRow[] =>
    funds.flatMap((own) =>
      of(own).map((account) =>
        across(`${own.code} ${account.code}`, account.name, "none", (fund) =>
          fund === own ? account.amount_cents : 0,
        ),
      ),
    );
  const figures = (
    label: string,
    rule: Rule,
    of: (fund: BalanceSheetFund) => number,
  ): BalanceRow => across(label, label, rule, of);
  return {
    period: data.period,
    funds: funds.map((fund) => ({ code: fund.code, name: fund.name })),
    sections: [
      {
        heading: "Assets",
        rows: [
          ...accounts((fund) => fund.assets),
          figures("Total assets", "double", (fund) => fund.total_assets_cents),
        ],
      },
      {
        heading: "Liabilities",
        rows: [
          ...accounts((fund) => fund.liabilities),
          figures(
            "Total liabilities",
            "single",
            (fund) => fund.total_liabilities_cents,
          ),
        ],
      },
      {
        heading: "Fund balance",
        rows: [
          ...accounts((fund) => fund.fund_balance.accounts),
          figures(
            "Results of earlier years",
            "none",
            (fund) => fund.fund_balance.prior_years_net_cents,
          ),
          figures(
            "Net income, year to date",
            "none",
            (fund) => fund.fund_balance.net_income_ytd_cents,
          ),
          figures(
            "Fund balance, end of month",
            "single",
            (fund) => fund.fund_balance.end_cents,
          ),
        ],
      },
    ],
    foot: figures(
      "Total liabilities and fund balance",
      "double",
      (fund) => fund.total_liabilities_and_fund_balance_cents,
    ),
    outOfBalance: funds
      .filter(
        (fund) =>
          fund.total_assets_cents !==
          fund.total_liabilities_and_fund_balance_cents,
      )
      .map((fund) => fund.name),
  };
}

/** What the total column is, said once under the table. */
const TOTAL_LINE =
  "Total adds the funds and sets off nothing between them: what one fund owes another stands among the assets and among the liabilities.";

function BalanceRowCells({
  row,
  withTotal,
}: {
  row: BalanceRow;
  withTotal: boolean;
}) {
  return (
    <>
      <td>{row.label}</td>
      {row.cells.map((cell) => (
        <FigureCell key={cell.fund} text={tableCents(cell.cents)} />
      ))}
      {withTotal && <FigureCell text={tableCents(row.totalCents)} />}
    </>
  );
}

export function BalanceSheet({ sheet }: { sheet: BalanceSheetSheet }) {
  // With one fund a column of totals would say that fund's figures twice.
  const withTotal = sheet.funds.length > 1;
  const columns = 1 + sheet.funds.length + (withTotal ? 1 : 0);
  return (
    <>
      <SheetHead
        title="Balance sheet"
        lines={linesOf(sheet.period, [
          `As of ${dayInFull(sheet.period.last_day)}`,
          CURRENCY_LINE,
        ])}
      />
      <div className="table-card">
        <table className="sheet" aria-label="Balance sheet">
          <thead>
            <tr>
              <th scope="col">Account</th>
              {sheet.funds.map((fund) => (
                <th key={fund.code} scope="col" className="number">
                  {fund.name}
                </th>
              ))}
              {withTotal && (
                <th scope="col" className="number">
                  Total
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {sheet.sections.map((section) => (
              <Fragment key={section.heading}>
                <tr className="sheet-section">
                  <th colSpan={columns} scope="colgroup">
                    {section.heading}
                  </th>
                </tr>
                {section.rows.map((row) => (
                  <tr key={row.key} className={rowClass(row.rule)}>
                    <BalanceRowCells row={row} withTotal={withTotal} />
                  </tr>
                ))}
              </Fragment>
            ))}
          </tbody>
          <tfoot>
            <tr className={rowClass(sheet.foot.rule, true)}>
              <BalanceRowCells row={sheet.foot} withTotal={withTotal} />
            </tr>
          </tfoot>
        </table>
      </div>
      {withTotal && <p className="sheet-note">{TOTAL_LINE}</p>}
      {/* One verdict for the whole table: every fund's total assets equal
          its total liabilities and fund balance, or the funds that are not
          in balance are named. */}
      <Verdict
        holds={sheet.outOfBalance.length === 0}
        yes="In balance"
        no={`Out of balance: ${sheet.outOfBalance.join(", ")}`}
      />
    </>
  );
}

// --- Income statement ----------------------------------------------------------

// The seven columns of figures: for the month and for the year so far the
// actual, the budget and the difference, and then the annual budget.
const INCOME_COLUMNS = [
  "month actual",
  "month budget",
  "month difference",
  "year actual",
  "year budget",
  "year difference",
  "annual budget",
] as const;

/**
 * A row of the income statement: a figure for each of the seven columns.
 * With no budget for the year the budget and the difference cells are
 * null: the columns have no figure for the row, and the cells stay empty.
 */
type IncomeRow = {
  key: string;
  label: string;
  cells: { column: (typeof INCOME_COLUMNS)[number]; cents: number | null }[];
  rule: Rule;
};

type IncomeFundSheet = {
  code: string;
  name: string;
  body: IncomeRow[];
  foot: IncomeRow;
};

/** The income statement, fund by fund, ready to be drawn. */
export type IncomeStatementSheet = {
  period: Period;
  fiscalYear: IncomeStatementData["fiscal_year"];
  budget: IncomeStatementData["budget"];
  funds: IncomeFundSheet[];
};

/**
 * The income statement with each difference worked out: the actual less
 * the budget, by `addCents`, which refuses, with a `RangeError`, a
 * difference a browser cannot hold exactly.
 */
export function incomeStatementOf(
  data: IncomeStatementData,
): IncomeStatementSheet {
  const budgeted = data.budget !== null;
  const planned = (cents: () => number) => (budgeted ? cents() : null);
  const row = (
    key: string,
    label: string,
    rule: Rule,
    figures: IncomeFigures,
  ): IncomeRow => {
    const cents = [
      figures.month_actual_cents,
      planned(() => figures.month_budget_cents),
      planned(() =>
        addCents(figures.month_actual_cents, -figures.month_budget_cents),
      ),
      figures.ytd_actual_cents,
      planned(() => figures.ytd_budget_cents),
      planned(() =>
        addCents(figures.ytd_actual_cents, -figures.ytd_budget_cents),
      ),
      planned(() => figures.annual_budget_cents),
    ];
    return {
      key,
      label,
      rule,
      cells: INCOME_COLUMNS.map((column, at) => ({
        column,
        cents: cents[at] ?? null,
      })),
    };
  };
  return {
    period: data.period,
    fiscalYear: data.fiscal_year,
    budget: data.budget,
    funds: data.funds.map((fund) => ({
      code: fund.code,
      name: fund.name,
      body: [
        ...fund.revenue_accounts.map((account) =>
          row(`revenue ${account.code}`, account.name, "none", account),
        ),
        row("revenue", "Total revenue", "single", fund.revenue),
        ...fund.expense_accounts.map((account) =>
          row(`expense ${account.code}`, account.name, "none", account),
        ),
        row("expenses", "Total expenses", "single", fund.expenses),
      ],
      foot: row("net", "Net income", "double", fund.net),
    })),
  };
}

function IncomeRowCells({ row }: { row: IncomeRow }) {
  return (
    <>
      <td>{row.label}</td>
      {row.cells.map((cell) => (
        <FigureCell
          key={cell.column}
          text={cell.cents === null ? "" : tableCents(cell.cents)}
        />
      ))}
    </>
  );
}

function IncomeFundTable({ fund }: { fund: IncomeFundSheet }) {
  return (
    <FundSection name={fund.name}>
      <table className="sheet" aria-label={fund.name}>
        <thead>
          <tr>
            <th scope="col" rowSpan={2}>
              Account
            </th>
            <th scope="colgroup" colSpan={3} className="column-group">
              Month
            </th>
            <th scope="colgroup" colSpan={3} className="column-group">
              Year to date
            </th>
            <th scope="col" rowSpan={2} className="number">
              Annual budget
            </th>
          </tr>
          <tr>
            {["month", "year"].map((group) =>
              ["Actual", "Budget", "Difference"].map((label) => (
                <th key={`${group} ${label}`} scope="col" className="number">
                  {label}
                </th>
              )),
            )}
          </tr>
        </thead>
        <tbody>
          {fund.body.map((row) => (
            <tr key={row.key} className={rowClass(row.rule)}>
              <IncomeRowCells row={row} />
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr className={rowClass(fund.foot.rule, true)}>
            <IncomeRowCells row={fund.foot} />
          </tr>
        </tfoot>
      </table>
    </FundSection>
  );
}

export function IncomeStatement({ sheet }: { sheet: IncomeStatementSheet }) {
  const year = sheet.fiscalYear;
  return (
    <>
      <SheetHead
        title="Income statement"
        lines={linesOf(sheet.period, [
          `For ${monthInWords(sheet.period.label)} and the fiscal year to date`,
          `Fiscal year ${monthInWords(year.first_month)} to ${monthInWords(year.last_month)}`,
          sheet.budget === null
            ? "No budget has been adopted for this year."
            : `Against the budget adopted on ${dayInWords(sheet.budget.adopted_on)}`,
          CURRENCY_LINE,
        ])}
      />
      {sheet.funds.map((fund) => (
        <IncomeFundTable key={fund.code} fund={fund} />
      ))}
    </>
  );
}

// --- The two statements by age -------------------------------------------------

const AGE_HEADINGS = [
  "0 to 30 days",
  "31 to 60 days",
  "61 to 90 days",
  "Over 90 days",
  "Owed",
];

function AgeHeadings() {
  return AGE_HEADINGS.map((heading) => (
    <th key={heading} scope="col" className="number">
      {heading}
    </th>
  ));
}

/** The four age columns of a row and what is owed, which the server sums. */
function AgeCells({ aged }: { aged: Aged }) {
  return (
    <>
      <FigureCell text={tableCents(aged.days_0_30_cents)} />
      <FigureCell text={tableCents(aged.days_31_60_cents)} />
      <FigureCell text={tableCents(aged.days_61_90_cents)} />
      <FigureCell text={tableCents(aged.days_over_90_cents)} />
      <FigureCell text={tableCents(aged.owed_cents)} />
    </>
  );
}

const AGREES = "Agrees with the books";
const DISAGREES = "Does not agree with the books";

/**
 * Owners' balances by age: every unit that owes or is in credit, in one
 * table that scrolls inside its own card. The page adds nothing here: the
 * totals are the statement's own.
 */
export function Receivables({ data }: { data: ReceivablesData }) {
  const totals = data.totals;
  return (
    <>
      <SheetHead
        title="Owners' balances by age"
        lines={linesOf(data.period, [
          `As of ${dayInFull(data.period.last_day)}`,
          CURRENCY_LINE,
        ])}
      />
      <p className="statement-note">
        Units that owe: {data.units_owing}. Units in credit:{" "}
        {data.units_in_credit}.
      </p>
      {data.items.length === 0 ? (
        <p className="statement-note">No unit owes and none is in credit.</p>
      ) : (
        <div className="table-card">
          <table className="sheet" aria-label="Owners' balances by age">
            <thead>
              <tr>
                <th scope="col">Unit</th>
                <AgeHeadings />
                <th scope="col" className="number">
                  Credit
                </th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((item) => (
                <tr key={item.unit.id}>
                  <td>{item.unit.label}</td>
                  <AgeCells aged={item} />
                  <FigureCell text={tableCents(item.prepaid_cents)} />
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className={rowClass("double", true)}>
                <td>Total</td>
                <AgeCells aged={totals} />
                <FigureCell text={tableCents(totals.prepaid_cents)} />
              </tr>
            </tfoot>
          </table>
        </div>
      )}
      {/* With no row this says whether the two control accounts are zero. */}
      <Verdict
        holds={
          totals.owed_cents === data.receivable_account_cents &&
          totals.prepaid_cents === data.prepaid_account_cents
        }
        yes={AGREES}
        no={DISAGREES}
      />
    </>
  );
}

function PayablesFundTable({ fund }: { fund: PayablesFund }) {
  return (
    <FundSection name={fund.name}>
      {fund.items.length === 0 ? (
        <p className="statement-note">Nothing is owed.</p>
      ) : (
        <table className="sheet" aria-label={fund.name}>
          <thead>
            <tr>
              <th scope="col">Vendor</th>
              <AgeHeadings />
            </tr>
          </thead>
          <tbody>
            {fund.items.map((item) => (
              <tr key={item.vendor.id}>
                <td>{item.vendor.name}</td>
                <AgeCells aged={item} />
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr className={rowClass("double", true)}>
              <td>Total</td>
              <AgeCells aged={fund.totals} />
            </tr>
          </tfoot>
        </table>
      )}
      {/* With no row this says whether the payable account is zero. */}
      <Verdict
        holds={fund.totals.owed_cents === fund.payable_account_cents}
        yes={AGREES}
        no={DISAGREES}
      />
    </FundSection>
  );
}

/** Vendors' bills by age: a section for each fund, with its own verdict. */
export function Payables({ data }: { data: PayablesData }) {
  return (
    <>
      <SheetHead
        title="Vendors' bills by age"
        lines={linesOf(data.period, [
          `As of ${dayInFull(data.period.last_day)}`,
          CURRENCY_LINE,
        ])}
      />
      {data.funds.map((fund) => (
        <PayablesFundTable key={fund.code} fund={fund} />
      ))}
    </>
  );
}

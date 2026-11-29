// The four statements as tables: a balance sheet and an income statement by
// fund against the budget, owners' balances by age and vendors' bills by
// age. The board packet draws them from here. The statements page drew
// them from here too until `u6`, and since draws tables of its own, from
// `statementSheets.tsx`; no packet is drawn with those.
//
// A board packet of content_version 1 holds what the four statements
// return today, so these components draw its saved figures.
// Whoever changes the shape a statement returns, or one of these
// components, keeps today's for packets of version 1, by a copy chosen by
// content_version: `board-packet-v1.sample.json` and the page test that
// draws it hold that to account, and `statementTables.test.tsx` holds each
// of the four tables alone.
import { type ReactNode, useId } from "react";
import type { components } from "../api/schema";
import { formatCents } from "../money";

export type BalanceSheetData = components["schemas"]["BalanceSheetOut"];
type BalanceSheetFund = components["schemas"]["BalanceSheetFundOut"];
type BalanceSheetAccount = components["schemas"]["BalanceSheetAccountOut"];
export type IncomeStatementData = components["schemas"]["IncomeStatementOut"];
type IncomeFund = components["schemas"]["IncomeFundOut"];
type IncomeFigures = components["schemas"]["IncomeFiguresOut"];
export type ReceivablesData = components["schemas"]["ReceivablesAgingOut"];
export type PayablesData = components["schemas"]["PayablesAgingOut"];
type PayablesFund = components["schemas"]["PayablesFundOut"];
type Aged = components["schemas"]["AgedOut"];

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

/** Whether a fund's two totals are equal, or the statement and the books. */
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

// --- Balance sheet -------------------------------------------------------------

function AccountRows({ accounts }: { accounts: BalanceSheetAccount[] }) {
  return accounts.map((account) => (
    <tr key={account.code}>
      <td>{account.name}</td>
      <td className="number">{formatCents(account.amount_cents)}</td>
    </tr>
  ));
}

function AmountRow({
  label,
  cents,
  total = false,
}: {
  label: string;
  cents: number;
  total?: boolean;
}) {
  return (
    <tr className={total ? "subtotal" : undefined}>
      <td>{label}</td>
      <td className="number">{formatCents(cents)}</td>
    </tr>
  );
}

function SectionHeading({ label }: { label: string }) {
  return (
    <tr className="section-heading">
      <th colSpan={2} scope="colgroup">
        {label}
      </th>
    </tr>
  );
}

function BalanceSheetFundTable({ fund }: { fund: BalanceSheetFund }) {
  const fundBalance = fund.fund_balance;
  return (
    <FundSection name={fund.name}>
      <table className="statement" aria-label={fund.name}>
        <thead>
          <tr>
            <th scope="col">Account</th>
            <th scope="col" className="number">
              Amount
            </th>
          </tr>
        </thead>
        <tbody>
          <SectionHeading label="Assets" />
          <AccountRows accounts={fund.assets} />
          <AmountRow
            label="Total assets"
            cents={fund.total_assets_cents}
            total
          />
          <SectionHeading label="Liabilities" />
          <AccountRows accounts={fund.liabilities} />
          <AmountRow
            label="Total liabilities"
            cents={fund.total_liabilities_cents}
            total
          />
          <SectionHeading label="Fund balance" />
          <AccountRows accounts={fundBalance.accounts} />
          <AmountRow
            label="Results of earlier years"
            cents={fundBalance.prior_years_net_cents}
          />
          <AmountRow
            label="Net income, year to date"
            cents={fundBalance.net_income_ytd_cents}
          />
          <AmountRow
            label="Fund balance, end of month"
            cents={fundBalance.end_cents}
            total
          />
        </tbody>
        <tfoot>
          <AmountRow
            label="Total liabilities and fund balance"
            cents={fund.total_liabilities_and_fund_balance_cents}
          />
        </tfoot>
      </table>
      <Verdict
        holds={
          fund.total_assets_cents ===
          fund.total_liabilities_and_fund_balance_cents
        }
        yes="In balance"
        no="Out of balance"
      />
    </FundSection>
  );
}

export function BalanceSheet({ data }: { data: BalanceSheetData }) {
  return (
    <>
      <p className="statement-scope">As of {data.period.last_day}</p>
      {data.funds.map((fund) => (
        <BalanceSheetFundTable key={fund.code} fund={fund} />
      ))}
    </>
  );
}

// --- Income statement ----------------------------------------------------------

/**
 * The seven figures of a row: for the month and for the year so far the
 * actual, the budget and the difference, which is the actual less the
 * budget, and then the annual budget. With no budget for the year the
 * budget and the difference cells are empty.
 */
function IncomeCells({
  figures,
  budgeted,
}: {
  figures: IncomeFigures;
  budgeted: boolean;
}) {
  const planned = (cents: number) => (budgeted ? formatCents(cents) : "");
  return (
    <>
      <td className="number">{formatCents(figures.month_actual_cents)}</td>
      <td className="number">{planned(figures.month_budget_cents)}</td>
      <td className="number">
        {planned(figures.month_actual_cents - figures.month_budget_cents)}
      </td>
      <td className="number">{formatCents(figures.ytd_actual_cents)}</td>
      <td className="number">{planned(figures.ytd_budget_cents)}</td>
      <td className="number">
        {planned(figures.ytd_actual_cents - figures.ytd_budget_cents)}
      </td>
      <td className="number">{planned(figures.annual_budget_cents)}</td>
    </>
  );
}

function IncomeFundTable({
  fund,
  budgeted,
}: {
  fund: IncomeFund;
  budgeted: boolean;
}) {
  return (
    <FundSection name={fund.name}>
      <table className="statement" aria-label={fund.name}>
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
          {fund.revenue_accounts.map((account) => (
            <tr key={account.code}>
              <td>{account.name}</td>
              <IncomeCells figures={account} budgeted={budgeted} />
            </tr>
          ))}
          <tr className="subtotal">
            <td>Total revenue</td>
            <IncomeCells figures={fund.revenue} budgeted={budgeted} />
          </tr>
          {fund.expense_accounts.map((account) => (
            <tr key={account.code}>
              <td>{account.name}</td>
              <IncomeCells figures={account} budgeted={budgeted} />
            </tr>
          ))}
          <tr className="subtotal">
            <td>Total expenses</td>
            <IncomeCells figures={fund.expenses} budgeted={budgeted} />
          </tr>
        </tbody>
        <tfoot>
          <tr>
            <td>Net income</td>
            <IncomeCells figures={fund.net} budgeted={budgeted} />
          </tr>
        </tfoot>
      </table>
    </FundSection>
  );
}

export function IncomeStatement({ data }: { data: IncomeStatementData }) {
  const budgeted = data.budget !== null;
  return (
    <>
      <p className="statement-scope">
        Fiscal year {data.fiscal_year.first_month} to{" "}
        {data.fiscal_year.last_month}
      </p>
      {!budgeted && (
        <p className="statement-note">
          No budget has been adopted for this year.
        </p>
      )}
      {data.funds.map((fund) => (
        <IncomeFundTable key={fund.code} fund={fund} budgeted={budgeted} />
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

/** The four age columns of a row and what is owed, which is their sum. */
function AgeCells({ aged }: { aged: Aged }) {
  return (
    <>
      <td className="number">{formatCents(aged.days_0_30_cents)}</td>
      <td className="number">{formatCents(aged.days_31_60_cents)}</td>
      <td className="number">{formatCents(aged.days_61_90_cents)}</td>
      <td className="number">{formatCents(aged.days_over_90_cents)}</td>
      <td className="number">{formatCents(aged.owed_cents)}</td>
    </>
  );
}

const AGREES = "Agrees with the books";
const DISAGREES = "Does not agree with the books";

/**
 * Owners' balances by age. The statements page lists every unit that owes
 * or is in credit. A board packet sets `owingOnly`: it lists the units that
 * owe and leaves out the "Credit" column, and says what the units in
 * credit have paid ahead in one line. The totals are the statement's own
 * either way.
 */
export function Receivables({
  data,
  owingOnly = false,
}: {
  data: ReceivablesData;
  owingOnly?: boolean;
}) {
  const totals = data.totals;
  const items = owingOnly
    ? data.items.filter((item) => item.owed_cents > 0)
    : data.items;
  return (
    <>
      <p className="statement-scope">As of {data.period.last_day}</p>
      <p className="statement-note">
        Units that owe: {data.units_owing}. Units in credit:{" "}
        {data.units_in_credit}.
      </p>
      {items.length === 0 ? (
        <p className="statement-note">
          {owingOnly ? "No unit owes." : "No unit owes and none is in credit."}
        </p>
      ) : (
        <table className="statement" aria-label="Owners' balances by age">
          <thead>
            <tr>
              <th scope="col">Unit</th>
              <AgeHeadings />
              {!owingOnly && (
                <th scope="col" className="number">
                  Credit
                </th>
              )}
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.unit.id}>
                <td>{item.unit.label}</td>
                <AgeCells aged={item} />
                {!owingOnly && (
                  <td className="number">{formatCents(item.prepaid_cents)}</td>
                )}
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td>Total</td>
              <AgeCells aged={totals} />
              {!owingOnly && (
                <td className="number">{formatCents(totals.prepaid_cents)}</td>
              )}
            </tr>
          </tfoot>
        </table>
      )}
      {owingOnly && data.units_in_credit > 0 && (
        <p className="statement-note">
          Paid ahead by units in credit: {formatCents(totals.prepaid_cents)}
        </p>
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
        <table className="statement" aria-label={fund.name}>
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
            <tr>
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

export function Payables({ data }: { data: PayablesData }) {
  return (
    <>
      <p className="statement-scope">As of {data.period.last_day}</p>
      {data.funds.map((fund) => (
        <PayablesFundTable key={fund.code} fund={fund} />
      ))}
    </>
  );
}

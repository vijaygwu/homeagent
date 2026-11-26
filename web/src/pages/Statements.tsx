import { useQuery } from "@tanstack/react-query";
import { type ReactNode, useId } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "../money";
import { choosePeriod } from "./TrialBalance";

type BalanceSheetData = components["schemas"]["BalanceSheetOut"];
type BalanceSheetFund = components["schemas"]["BalanceSheetFundOut"];
type BalanceSheetAccount = components["schemas"]["BalanceSheetAccountOut"];
type IncomeStatementData = components["schemas"]["IncomeStatementOut"];
type IncomeFund = components["schemas"]["IncomeFundOut"];
type IncomeFigures = components["schemas"]["IncomeFiguresOut"];
type ReceivablesData = components["schemas"]["ReceivablesAgingOut"];
type PayablesData = components["schemas"]["PayablesAgingOut"];
type PayablesFund = components["schemas"]["PayablesFundOut"];
type Aged = components["schemas"]["AgedOut"];

/** The four statements, by the name the URL gives each. */
const VIEWS = [
  { value: "balance-sheet", label: "Balance sheet" },
  { value: "income-statement", label: "Income statement" },
  { value: "receivables", label: "Owners' balances by age" },
  { value: "payables", label: "Vendors' bills by age" },
] as const;
type View = (typeof VIEWS)[number]["value"];

/** A statement as it arrived, with the view it is for. */
type Loaded =
  | { view: "balance-sheet"; body: BalanceSheetData }
  | { view: "income-statement"; body: IncomeStatementData }
  | { view: "receivables"; body: ReceivablesData }
  | { view: "payables"; body: PayablesData };

/**
 * The statement to show: the one asked for if it is one of the four, else
 * the balance sheet.
 */
export function chooseView(asked: string | null): View {
  return VIEWS.find((view) => view.value === asked)?.value ?? "balance-sheet";
}

/**
 * One statement of one month. Null when the server has no books for that
 * month, which is a 404 and not a failure.
 */
async function loadStatement(
  view: View,
  associationId: string,
  period: string,
): Promise<Loaded | null> {
  const params = {
    params: { path: { association_id: associationId }, query: { period } },
  };
  let loaded: Loaded | undefined;
  let status: number;
  if (view === "balance-sheet") {
    const { data, response } = await api.GET(
      "/api/associations/{association_id}/balance-sheet",
      params,
    );
    loaded = data && { view, body: data };
    status = response.status;
  } else if (view === "income-statement") {
    const { data, response } = await api.GET(
      "/api/associations/{association_id}/income-statement",
      params,
    );
    loaded = data && { view, body: data };
    status = response.status;
  } else if (view === "receivables") {
    const { data, response } = await api.GET(
      "/api/associations/{association_id}/receivables-aging",
      params,
    );
    loaded = data && { view, body: data };
    status = response.status;
  } else {
    const { data, response } = await api.GET(
      "/api/associations/{association_id}/payables-aging",
      params,
    );
    loaded = data && { view, body: data };
    status = response.status;
  }
  if (loaded) {
    return loaded;
  }
  if (status === 404) {
    return null;
  }
  throw new Error(`GET ${view} answered ${status}`);
}

/** One fund of a statement: its name as a heading, and what is under it. */
function FundSection({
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

function BalanceSheet({ data }: { data: BalanceSheetData }) {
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

function IncomeStatement({ data }: { data: IncomeStatementData }) {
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

function Receivables({ data }: { data: ReceivablesData }) {
  const totals = data.totals;
  return (
    <>
      <p className="statement-scope">As of {data.period.last_day}</p>
      <p className="statement-note">
        Units that owe: {data.units_owing}. Units in credit:{" "}
        {data.units_in_credit}.
      </p>
      {data.items.length === 0 ? (
        <p className="statement-note">No unit owes and none is in credit.</p>
      ) : (
        <table className="statement" aria-label="Owners' balances by age">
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
                <td className="number">{formatCents(item.prepaid_cents)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td>Total</td>
              <AgeCells aged={totals} />
              <td className="number">{formatCents(totals.prepaid_cents)}</td>
            </tr>
          </tfoot>
        </table>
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

function Payables({ data }: { data: PayablesData }) {
  return (
    <>
      <p className="statement-scope">As of {data.period.last_day}</p>
      {data.funds.map((fund) => (
        <PayablesFundTable key={fund.code} fund={fund} />
      ))}
    </>
  );
}

function StatementView({ loaded }: { loaded: Loaded }) {
  if (loaded.view === "balance-sheet") {
    return <BalanceSheet data={loaded.body} />;
  }
  if (loaded.view === "income-statement") {
    return <IncomeStatement data={loaded.body} />;
  }
  if (loaded.view === "receivables") {
    return <Receivables data={loaded.body} />;
  }
  return <Payables data={loaded.body} />;
}

export function Statements() {
  const { associationId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();

  // The periods first: they say which month to show.
  const periods = useQuery({
    queryKey: ["periods", associationId],
    queryFn: async () => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/periods",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data.items;
      }
      if (response.status === 404) {
        // Not an error: the association has no ledger.
        return null;
      }
      throw new Error(`GET periods answered ${response.status}`);
    },
  });
  const period = periods.data
    ? choosePeriod(periods.data, searchParams.get("period"))
    : "";
  const view = chooseView(searchParams.get("view"));

  const statement = useQuery({
    queryKey: ["statement", view, associationId, period],
    enabled: period !== "",
    queryFn: () => loadStatement(view, associationId, period),
  });

  return (
    <section>
      <h1>Statements</h1>
      <p className="page-links">
        <Link to="/associations">Associations</Link>
        {" · "}
        <Link to={`/associations/${associationId}/trial-balance`}>
          Trial balance
        </Link>
        {" · "}
        <Link to={`/associations/${associationId}/bills`}>Bills</Link>
        {" · "}
        <Link to={`/associations/${associationId}/bank`}>Bank</Link>
      </p>
      {content()}
    </section>
  );

  function content() {
    if (periods.isPending) {
      return <p className="status">Loading statement…</p>;
    }
    if (periods.isError) {
      return failed(() => periods.refetch());
    }
    if (periods.data === null || period === "") {
      return <p className="status">This association has no ledger yet.</p>;
    }
    // The two selects are there as soon as the periods are known. The
    // association's name above them and the month's status beside the month
    // come from the statement's body, once it has loaded.
    const loaded = statement.data;
    return (
      <>
        {loaded && (
          <h2 className="association-name">{loaded.body.association.name}</h2>
        )}
        <div className="filters">
          <label>
            Month
            <select
              value={period}
              onChange={(event) =>
                setSearchParams({ period: event.target.value, view })
              }
            >
              {periods.data.map((option) => (
                <option key={option.label} value={option.label}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          {loaded && (
            <span className="period-status">
              {loaded.body.period.status === "closed" ? "Closed" : "Open"}
            </span>
          )}
          <label>
            Statement
            <select
              value={view}
              onChange={(event) =>
                setSearchParams({ period, view: event.target.value })
              }
            >
              {VIEWS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
        </div>
        {shown()}
      </>
    );
  }

  function shown() {
    if (statement.isPending) {
      return <p className="status">Loading statement…</p>;
    }
    if (statement.isError) {
      return failed(() => statement.refetch());
    }
    const loaded = statement.data;
    if (loaded === null) {
      return <p className="status">No books for that month.</p>;
    }
    return <StatementView loaded={loaded} />;
  }

  function failed(retry: () => void) {
    return (
      <p className="error" role="alert">
        Could not load the statement.{" "}
        <button type="button" onClick={retry}>
          Try again
        </button>
      </p>
    );
  }
}

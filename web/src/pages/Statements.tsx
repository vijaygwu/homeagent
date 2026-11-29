// The four statements of one month of an association
// (docs/specs/u6-money-pages.md): a balance sheet with the funds side by
// side, an income statement by fund against the budget, owners' balances
// by age and vendors' bills by age. Each has an address of its own, and
// the four are tabs: links, so that one can be opened from anywhere and
// the browser's Back returns to the statement before.
//
// The page draws tables of its own, from `statementSheets.tsx`. A board
// packet is drawn with the tables of `statementTables.tsx`, which this
// page no longer uses.
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api } from "../api/client";
import { MonthControl } from "./MonthControl";
import {
  BalanceSheet,
  type BalanceSheetData,
  balanceSheetOf,
  IncomeStatement,
  type IncomeStatementData,
  incomeStatementOf,
  Payables,
  type PayablesData,
  Receivables,
  type ReceivablesData,
} from "./statementSheets";
import { choosePeriod } from "./TrialBalance";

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

/**
 * The statement as its sheet. Where a statement adds, across the funds of
 * a balance sheet and for the differences of an income statement, it adds
 * here, before anything is drawn, and a sum a browser cannot hold exactly
 * is thrown as a `RangeError`.
 */
function sheetOf(loaded: Loaded): ReactNode {
  if (loaded.view === "balance-sheet") {
    return <BalanceSheet sheet={balanceSheetOf(loaded.body)} />;
  }
  if (loaded.view === "income-statement") {
    return <IncomeStatement sheet={incomeStatementOf(loaded.body)} />;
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
    <section className="statements-page">
      <h1>Statements</h1>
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
    // A statement of a month has one address, written whole, the month
    // first: the tabs and the two links of the month lead to it.
    const address = (month: string, shown: View) =>
      `/associations/${associationId}/statements?period=${month}&view=${shown}`;
    // The tabs and the month are there as soon as the periods are known.
    // The month's status beside the month comes from the statement's body,
    // once it has loaded.
    const loaded = statement.data;
    return (
      <>
        <nav className="sheet-tabs" aria-label="Statement">
          {VIEWS.map((option) => (
            <Link
              key={option.value}
              to={address(period, option.value)}
              aria-current={option.value === view ? "page" : undefined}
            >
              {option.label}
            </Link>
          ))}
        </nav>
        <div className="filters">
          <MonthControl
            periods={periods.data}
            period={period}
            addressOf={(month) => address(month, view)}
            onChoose={(month) => setSearchParams({ period: month, view })}
          />
          {loaded && (
            <span
              className={
                loaded.body.period.status === "closed"
                  ? "period-status pill green"
                  : "period-status pill blue"
              }
            >
              {loaded.body.period.status === "closed" ? "Closed" : "Open"}
            </span>
          )}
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
    // A sum the page cannot hold exactly is shown as what it is: a
    // statement that could not be loaded.
    let sheet: ReactNode;
    try {
      sheet = sheetOf(loaded);
    } catch (error) {
      if (error instanceof RangeError) {
        return failed(() => statement.refetch());
      }
      throw error;
    }
    // Around the statement: its heading, its lines and its tables, each
    // table in a card or a fund's section that scrolls, never the page.
    return (
      <div className={`statement-view statement-${loaded.view}`}>{sheet}</div>
    );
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

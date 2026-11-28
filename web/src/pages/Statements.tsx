import { useQuery } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router";
import { api } from "../api/client";
import {
  BalanceSheet,
  type BalanceSheetData,
  IncomeStatement,
  type IncomeStatementData,
  Payables,
  type PayablesData,
  Receivables,
  type ReceivablesData,
} from "./statementTables";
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
    // Around the statement, so that a wide table scrolls inside it and
    // never the page: the tables themselves are not this page's to change.
    return (
      <div className={`statement-view statement-${loaded.view}`}>
        <StatementView loaded={loaded} />
      </div>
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

import { useQuery } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "../money";

type Period = components["schemas"]["PeriodOut"];
type TrialBalanceData = components["schemas"]["TrialBalanceOut"];
type Fund = components["schemas"]["TrialBalanceFundOut"];

/**
 * The period to show: the one asked for if the ledger has it, else the
 * latest closed period, else the first period. The bank page chooses its
 * month the same way.
 */
export function choosePeriod(periods: Period[], asked: string | null): string {
  if (asked !== null && periods.some((period) => period.label === asked)) {
    return asked;
  }
  const closed = periods.filter((period) => period.status === "closed");
  const shown = closed[closed.length - 1] ?? periods[0];
  return shown?.label ?? "";
}

/** An opening balance followed by its side; a zero is an empty cell. */
function openingText(debitCents: number, creditCents: number): string {
  if (debitCents !== 0) {
    return `${formatCents(debitCents)} Dr`;
  }
  if (creditCents !== 0) {
    return `${formatCents(creditCents)} Cr`;
  }
  return "";
}

function FundTable({ fund }: { fund: Fund }) {
  return (
    <div className="table-card">
      <table className="trial-balance">
        <caption>{fund.name}</caption>
        <thead>
          <tr>
            <th scope="col">Code</th>
            <th scope="col">Account</th>
            <th scope="col" className="number">
              Opening
            </th>
            <th scope="col" className="number">
              Debits
            </th>
            <th scope="col" className="number">
              Credits
            </th>
            <th scope="col" className="number">
              Closing debit
            </th>
            <th scope="col" className="number">
              Closing credit
            </th>
          </tr>
        </thead>
        <tbody>
          {fund.accounts.map((account) => (
            <tr key={account.code}>
              <td>{account.code}</td>
              <td>{account.name}</td>
              <td className="number">
                {openingText(
                  account.opening_debit_cents,
                  account.opening_credit_cents,
                )}
              </td>
              <td className="number">{formatCents(account.debit_cents)}</td>
              <td className="number">{formatCents(account.credit_cents)}</td>
              <td className="number">
                {formatCents(account.closing_debit_cents)}
              </td>
              <td className="number">
                {formatCents(account.closing_credit_cents)}
              </td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td />
            <td>Total</td>
            <td />
            <td className="number">{formatCents(fund.debit_cents)}</td>
            <td className="number">{formatCents(fund.credit_cents)}</td>
            <td className="number">{formatCents(fund.closing_debit_cents)}</td>
            <td className="number">{formatCents(fund.closing_credit_cents)}</td>
          </tr>
        </tfoot>
      </table>
    </div>
  );
}

function Balance({ data }: { data: TrialBalanceData }) {
  const difference = data.closing_debit_cents - data.closing_credit_cents;
  if (difference === 0) {
    return <p className="in-balance">In balance</p>;
  }
  return (
    <p className="error" role="alert">
      Out of balance by {formatCents(difference < 0 ? -difference : difference)}
    </p>
  );
}

export function TrialBalance() {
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

  const balance = useQuery({
    queryKey: ["trial-balance", associationId, period],
    enabled: period !== "",
    queryFn: async () => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/trial-balance",
        {
          params: {
            path: { association_id: associationId },
            query: { period },
          },
        },
      );
      if (!data) {
        throw new Error(`GET trial-balance answered ${response.status}`);
      }
      return data;
    },
  });

  return (
    <section>
      <h1>Trial balance</h1>
      <p className="page-links">
        <Link to="/associations">Associations</Link>
      </p>
      {content()}
    </section>
  );

  function content() {
    if (periods.isPending) {
      return <p className="status">Loading trial balance…</p>;
    }
    if (periods.isError) {
      return failed(() => periods.refetch());
    }
    if (periods.data === null || period === "") {
      return <p className="status">This association has no ledger yet.</p>;
    }
    if (balance.isPending) {
      return <p className="status">Loading trial balance…</p>;
    }
    if (balance.isError) {
      return failed(() => balance.refetch());
    }
    const data = balance.data;
    return (
      <>
        <h2 className="association-name">{data.association.name}</h2>
        <div className="filters">
          <label>
            Month
            <select
              value={period}
              onChange={(event) =>
                setSearchParams({ period: event.target.value })
              }
            >
              {periods.data.map((option) => (
                <option key={option.label} value={option.label}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
          <span
            className={
              data.period.status === "closed"
                ? "period-status pill green"
                : "period-status pill blue"
            }
          >
            {data.period.status === "closed" ? "Closed" : "Open"}
          </span>
        </div>
        {data.funds.map((fund) => (
          <FundTable key={fund.code} fund={fund} />
        ))}
        <Balance data={data} />
      </>
    );
  }

  function failed(retry: () => void) {
    return (
      <p className="error" role="alert">
        Could not load the trial balance.{" "}
        <button type="button" onClick={retry}>
          Try again
        </button>
      </p>
    );
  }
}

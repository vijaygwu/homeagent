import { useQuery } from "@tanstack/react-query";
import { Link, useParams, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { formatCents } from "../money";
import { choosePeriod } from "./TrialBalance";

type BankAccount = components["schemas"]["BankAccountOut"];
type Reconciliation = components["schemas"]["ReconciliationOut"];
type Statement = components["schemas"]["BankStatementOut"];
type Unaccounted = components["schemas"]["UnaccountedOut"];
type LineKind = components["schemas"]["BankLineOut"]["kind"];

const KIND_TEXT: Record<LineKind, string> = {
  deposit: "Deposit",
  check: "Check",
  ach: "Bank transfer",
  transfer: "Transfer",
  fee: "Fee",
  interest: "Interest",
};

/**
 * The bank account to show: the one asked for if the association has it,
 * else the first, which is the one behind the operating cash account.
 */
function chooseAccount(accounts: BankAccount[], asked: string | null): string {
  if (asked !== null && accounts.some((account) => account.id === asked)) {
    return asked;
  }
  return accounts[0]?.id ?? "";
}

/** An amount of the summary: a zero is written out, not left empty. */
function summaryCents(cents: number): string {
  return cents === 0 ? "0.00" : formatCents(cents);
}

/**
 * What a statement is called while it waits to be reconciled: with no
 * reconciliation at all, and with one whose figures are no longer the
 * books'. The work page says the same of it, and takes the words from here.
 */
export const RECONCILIATION_TEXT = {
  none: "Not reconciled",
  stale: "Needs reconciling again",
} as const;

/**
 * Whether the month is reconciled. A reconciliation whose figures are no
 * longer the books' does not count, even when the difference is still zero.
 */
function ReconciliationState({ data }: { data: Reconciliation }) {
  const reconciliation = data.reconciliation;
  if (!reconciliation) {
    return (
      <p className="reconciliation-state pill amber">
        {RECONCILIATION_TEXT.none}
      </p>
    );
  }
  if (!reconciliation.current) {
    return (
      <p className="reconciliation-state pill amber">
        {RECONCILIATION_TEXT.stale}
      </p>
    );
  }
  return (
    <p className="reconciliation-state">
      <span className="pill green">Reconciled</span>{" "}
      <span className="reconciled-on">
        on {reconciliation.reconciled_at.slice(0, 10)}
      </span>
    </p>
  );
}

function Balance({ differenceCents }: { differenceCents: number }) {
  if (differenceCents === 0) {
    return <p className="in-balance">In balance</p>;
  }
  return (
    <p className="error" role="alert">
      Out of balance by{" "}
      {formatCents(differenceCents < 0 ? -differenceCents : differenceCents)}
    </p>
  );
}

function Summary({
  data,
  statement,
}: {
  data: Reconciliation;
  statement: Statement;
}) {
  return (
    <div className="reconciliation-summary">
      <dl>
        <div>
          <dt>Statement closing balance</dt>
          <dd>{summaryCents(statement.closing_balance_cents)}</dd>
        </div>
        <div>
          <dt>Balance in the books</dt>
          <dd>{summaryCents(data.ledger_balance_cents)}</dd>
        </div>
        <div>
          <dt>Deposits in transit</dt>
          <dd>{summaryCents(data.deposits_in_transit.total_cents)}</dd>
        </div>
        <div>
          <dt>Outstanding payments</dt>
          <dd>{summaryCents(data.outstanding_payments.total_cents)}</dd>
        </div>
      </dl>
      <ReconciliationState data={data} />
      <Balance differenceCents={data.difference_cents ?? 0} />
    </div>
  );
}

function StatementTable({ statement }: { statement: Statement }) {
  return (
    <div className="table-card">
      <table className="bank-table">
        <caption>Statement</caption>
        <thead>
          <tr>
            <th scope="col">Date</th>
            <th scope="col">Kind</th>
            <th scope="col">Reference</th>
            <th scope="col">Description</th>
            <th scope="col" className="number">
              Money in
            </th>
            <th scope="col" className="number">
              Money out
            </th>
            <th scope="col">Matched</th>
          </tr>
        </thead>
        <tbody>
          {statement.lines.map((line) => (
            <tr key={line.line_no}>
              <td>{line.posted_date}</td>
              <td>{KIND_TEXT[line.kind]}</td>
              <td>{line.reference}</td>
              <td>{line.description}</td>
              <td className="number">
                {line.direction === "in" ? formatCents(line.amount_cents) : ""}
              </td>
              <td className="number">
                {line.direction === "out" ? formatCents(line.amount_cents) : ""}
              </td>
              <td>{line.matched ? "Yes" : "No"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

type UnaccountedItem = Unaccounted["items"][number];

/**
 * Each item with a key of its own. An item has no id, and two payments of
 * one day can have the same memo and amount, so the key is what the item
 * says followed by how many items before it said the same.
 */
function keyed(
  items: UnaccountedItem[],
): { key: string; item: UnaccountedItem }[] {
  const seen = new Map<string, number>();
  return items.map((item) => {
    const said = `${item.entry_date}|${item.memo}|${item.amount_cents}`;
    const before = seen.get(said) ?? 0;
    seen.set(said, before + 1);
    return { key: `${said}|${before}`, item };
  });
}

/** The lines of the books that the bank has not seen, under a heading. */
function UnaccountedTable({
  heading,
  unaccounted,
}: {
  heading: string;
  unaccounted: Unaccounted;
}) {
  return (
    <div className="table-card">
      <h3 className="bank-heading">{heading}</h3>
      {unaccounted.items.length === 0 ? (
        <p className="status">None.</p>
      ) : (
        <table className="bank-table" aria-label={heading}>
          <thead>
            <tr>
              <th scope="col">Date</th>
              <th scope="col">Entry</th>
              <th scope="col" className="number">
                Amount
              </th>
            </tr>
          </thead>
          <tbody>
            {keyed(unaccounted.items).map(({ key, item }) => (
              <tr key={key}>
                <td>{item.entry_date}</td>
                <td>{item.memo}</td>
                <td className="number">{formatCents(item.amount_cents)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td />
              <td>Total</td>
              <td className="number">{formatCents(unaccounted.total_cents)}</td>
            </tr>
          </tfoot>
        </table>
      )}
    </div>
  );
}

export function Bank() {
  const { associationId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();

  // The bank accounts and the periods first: they say what can be shown.
  const accounts = useQuery({
    queryKey: ["bank-accounts", associationId],
    queryFn: async () => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/bank-accounts",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data.items;
      }
      if (response.status === 404) {
        // Not an error: the association has no ledger.
        return null;
      }
      throw new Error(`GET bank-accounts answered ${response.status}`);
    },
  });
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
        return null;
      }
      throw new Error(`GET periods answered ${response.status}`);
    },
  });
  const accountId = accounts.data
    ? chooseAccount(accounts.data, searchParams.get("account"))
    : "";
  const period = periods.data
    ? choosePeriod(periods.data, searchParams.get("period"))
    : "";

  const reconciliation = useQuery({
    queryKey: ["reconciliation", accountId, period],
    enabled: accountId !== "" && period !== "",
    queryFn: async () => {
      const { data, response } = await api.GET(
        "/api/bank-accounts/{bank_account_id}/reconciliation",
        {
          params: { path: { bank_account_id: accountId }, query: { period } },
        },
      );
      if (!data) {
        throw new Error(`GET reconciliation answered ${response.status}`);
      }
      return data;
    },
  });

  return (
    <section>
      <h1>Bank reconciliation</h1>
      <p className="page-links">
        <Link to="/associations">Associations</Link>
        {" · "}
        <Link to={`/associations/${associationId}/trial-balance`}>
          Trial balance
        </Link>
        {" · "}
        <Link to={`/associations/${associationId}/bills`}>Bills</Link>
      </p>
      {content()}
    </section>
  );

  function content() {
    if (accounts.isPending || periods.isPending) {
      return <p className="status">Loading the reconciliation…</p>;
    }
    if (accounts.isError) {
      return failed(() => accounts.refetch());
    }
    if (periods.isError) {
      return failed(() => periods.refetch());
    }
    if (accounts.data === null || periods.data === null || period === "") {
      return <p className="status">This association has no ledger yet.</p>;
    }
    if (accounts.data.length === 0) {
      return (
        <p className="status">This association has no bank account yet.</p>
      );
    }
    if (reconciliation.isPending) {
      return <p className="status">Loading the reconciliation…</p>;
    }
    if (reconciliation.isError) {
      return failed(() => reconciliation.refetch());
    }
    const data = reconciliation.data;
    const statement = data.statement;
    return (
      <>
        <h2 className="association-name">{data.association.name}</h2>
        <div className="filters">
          <label>
            Account
            <select
              value={accountId}
              onChange={(event) =>
                setSearchParams({ account: event.target.value, period })
              }
            >
              {accounts.data.map((option) => (
                <option key={option.id} value={option.id}>
                  {option.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Month
            <select
              value={period}
              onChange={(event) =>
                setSearchParams({
                  account: accountId,
                  period: event.target.value,
                })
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
        {statement ? (
          <>
            <Summary data={data} statement={statement} />
            <StatementTable statement={statement} />
            <UnaccountedTable
              heading="Deposits in transit"
              unaccounted={data.deposits_in_transit}
            />
            <UnaccountedTable
              heading="Outstanding payments"
              unaccounted={data.outstanding_payments}
            />
          </>
        ) : (
          <p className="status">No statement for this month.</p>
        )}
      </>
    );
  }

  function failed(retry: () => void) {
    return (
      <p className="error" role="alert">
        Could not load the reconciliation.{" "}
        <button type="button" onClick={retry}>
          Try again
        </button>
      </p>
    );
  }
}

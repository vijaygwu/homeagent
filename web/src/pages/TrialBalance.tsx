import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { csvName } from "../csv";
import { dayInWords, monthInWords } from "../dates";
import { formatCents } from "../money";
import { MONTH, pillClass } from "../states";
import { DownloadCsv } from "./DownloadCsv";
import { trialBalanceCsv } from "./reportCsv";

type Period = components["schemas"]["PeriodOut"];
type TrialBalanceData = components["schemas"]["TrialBalanceOut"];
type Fund = components["schemas"]["TrialBalanceFundOut"];
type Account = components["schemas"]["TrialBalanceAccountOut"];
type Group = components["schemas"]["TrialBalanceGroupOut"];
type EntryPage = components["schemas"]["AccountEntryPage"];
type Entry = components["schemas"]["AccountEntryOut"];

const ENTRIES_PAGE_SIZE = 50;

// The words of a group of accounts: its heading and its row of subtotals.
// The server groups and sums; the page puts each account under the group
// of its type.
export const GROUP_TEXT: Record<
  Group["type"],
  { heading: string; total: string }
> = {
  asset: { heading: "Assets", total: "Total assets" },
  liability: { heading: "Liabilities", total: "Total liabilities" },
  equity: { heading: "Fund balance", total: "Total fund balance" },
  revenue: { heading: "Income", total: "Total income" },
  expense: { heading: "Expenses", total: "Total expenses" },
};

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

/** What an entry was: its memo, and the unit or the vendor its line is for. */
export function entryText(entry: Entry): string {
  if (entry.unit_label !== null) {
    return `${entry.memo} · Unit ${entry.unit_label}`;
  }
  if (entry.vendor_name !== null) {
    return `${entry.memo} · ${entry.vendor_name}`;
  }
  return entry.memo;
}

type EntriesProps = {
  associationId: string;
  period: string;
  account: Account;
};

/**
 * The lines of one account in the month shown: what stands behind its
 * Debits and Credits. They are asked for when the account is opened, fifty
 * at a time.
 */
function AccountEntries({ associationId, period, account }: EntriesProps) {
  const entries = useInfiniteQuery({
    queryKey: ["account-entries", associationId, account.code, period],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<EntryPage> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/accounts/{code}/entries",
        {
          params: {
            path: { association_id: associationId, code: account.code },
            query: { period, limit: ENTRIES_PAGE_SIZE, cursor: pageParam },
          },
        },
      );
      if (!data) {
        throw new Error(`GET entries answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  if (entries.isPending) {
    return <p className="status">Loading entries…</p>;
  }
  const failed = entries.isError && (
    <p className="error" role="alert">
      Could not load the entries.{" "}
      <button
        type="button"
        onClick={() =>
          // A further page that failed is asked for again; anything else
          // that failed asks the entries again.
          entries.isFetchNextPageError
            ? entries.fetchNextPage()
            : entries.refetch()
        }
      >
        Try again
      </button>
    </p>
  );
  if (entries.data === undefined) {
    return failed;
  }
  const rows = entries.data.pages.flatMap((page) => page.items);
  if (rows.length === 0) {
    return failed || <p className="status">No entries in this month.</p>;
  }
  return (
    <>
      <table
        className="entries"
        aria-label={`Entries of ${account.code} ${account.name}`}
      >
        <thead>
          <tr>
            <th scope="col">Day</th>
            <th scope="col">Entry</th>
            <th scope="col" className="number">
              Debit
            </th>
            <th scope="col" className="number">
              Credit
            </th>
            <th scope="col">Posted by</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((entry) => (
            <tr key={entry.id}>
              <td className="entry-day">{dayInWords(entry.entry_date)}</td>
              <td className="entry-text">{entryText(entry)}</td>
              <td className="number">{formatCents(entry.debit_cents)}</td>
              <td className="number">{formatCents(entry.credit_cents)}</td>
              <td>{entry.posted_by}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {failed}
      {entries.hasNextPage && !entries.isError && (
        <button
          type="button"
          className="load-more"
          disabled={entries.isFetchingNextPage}
          onClick={() => entries.fetchNextPage()}
        >
          Load more
        </button>
      )}
    </>
  );
}

type FundProps = {
  fund: Fund;
  associationId: string;
  period: string;
  /** The codes of the accounts whose entries are open. */
  open: readonly string[];
  onToggle: (code: string) => void;
};

function FundTable({ fund, associationId, period, open, onToggle }: FundProps) {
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
        {/* A group the server does not send is not drawn. */}
        {fund.groups.map((group) => (
          <tbody key={group.type}>
            <tr className="group-heading">
              <th scope="rowgroup" colSpan={7}>
                {GROUP_TEXT[group.type].heading}
              </th>
            </tr>
            {fund.accounts
              .filter((account) => account.type === group.type)
              .map((account) => (
                <AccountRows
                  key={account.code}
                  account={account}
                  associationId={associationId}
                  period={period}
                  open={open.includes(account.code)}
                  onToggle={onToggle}
                />
              ))}
            <tr className="group-total">
              <td />
              <td>{GROUP_TEXT[group.type].total}</td>
              <td />
              <td className="number">{formatCents(group.debit_cents)}</td>
              <td className="number">{formatCents(group.credit_cents)}</td>
              <td className="number">
                {formatCents(group.closing_debit_cents)}
              </td>
              <td className="number">
                {formatCents(group.closing_credit_cents)}
              </td>
            </tr>
          </tbody>
        ))}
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

type AccountProps = {
  account: Account;
  associationId: string;
  period: string;
  open: boolean;
  onToggle: (code: string) => void;
};

/** An account's row, and under it, when it is open, the row of its entries. */
function AccountRows({
  account,
  associationId,
  period,
  open,
  onToggle,
}: AccountProps) {
  return (
    <>
      <tr className="account">
        <td>{account.code}</td>
        <td>
          <button
            type="button"
            className="link account-name"
            aria-expanded={open}
            onClick={() => onToggle(account.code)}
          >
            {account.name}
          </button>
        </td>
        <td className="number">
          {openingText(
            account.opening_debit_cents,
            account.opening_credit_cents,
          )}
        </td>
        <td className="number">{formatCents(account.debit_cents)}</td>
        <td className="number">{formatCents(account.credit_cents)}</td>
        <td className="number">{formatCents(account.closing_debit_cents)}</td>
        <td className="number">{formatCents(account.closing_credit_cents)}</td>
      </tr>
      {open && (
        <tr className="entries-row">
          <td colSpan={7}>
            <div className="entries-panel">
              <AccountEntries
                associationId={associationId}
                period={period}
                account={account}
              />
            </div>
          </td>
        </tr>
      )}
    </>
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
  // The accounts whose entries are open, and the month they were opened
  // in: another month closes them all.
  const [opened, setOpened] = useState<{ period: string; codes: string[] }>({
    period: "",
    codes: [],
  });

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

  const open = opened.period === period ? opened.codes : [];

  function toggle(code: string) {
    setOpened({
      period,
      codes: open.includes(code)
        ? open.filter((other) => other !== code)
        : [...open, code],
    });
  }

  return (
    <section>
      <h1>Trial balance</h1>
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
    // The ledger's month before the one shown and the month after it: at
    // its first month there is none before, and at its last none after.
    const at = periods.data.findIndex((option) => option.label === period);
    const previous = periods.data[at - 1];
    const next = periods.data[at + 1];
    const monthAddress = (label: string) =>
      `/associations/${associationId}/trial-balance?period=${label}`;
    // The association's name stands in the header above the tabs, on a
    // screen and on paper, and not here.
    return (
      <>
        <div className="filters">
          {previous !== undefined && (
            <Link className="month-link" to={monthAddress(previous.label)}>
              Previous month
            </Link>
          )}
          <label>
            Month
            <select
              className="month-select"
              value={period}
              onChange={(event) =>
                setSearchParams({ period: event.target.value })
              }
            >
              {periods.data.map((option) => (
                <option key={option.label} value={option.label}>
                  {monthInWords(option.label)}
                </option>
              ))}
            </select>
          </label>
          {next !== undefined && (
            <Link className="month-link" to={monthAddress(next.label)}>
              Next month
            </Link>
          )}
          {/* The month's state, in the words and the colour of the one
              table. */}
          <span
            className={`period-status ${pillClass(MONTH[data.period.status])}`}
          >
            {MONTH[data.period.status].text}
          </span>
        </div>
        {/* The table as a file, made from the answer the page holds: the
            button stands in a row of its own, where the page shows a
            table that has a row to write. */}
        {data.funds.some((fund) => fund.accounts.length > 0) && (
          <DownloadCsv
            key={data.period.label}
            name={csvName(
              data.association.name,
              "trial-balance",
              data.period.label,
            )}
            table={() => trialBalanceCsv(data)}
          />
        )}
        {data.funds.map((fund) => (
          <FundTable
            key={fund.code}
            fund={fund}
            associationId={associationId}
            period={period}
            open={open}
            onToggle={toggle}
          />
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

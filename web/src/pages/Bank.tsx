// The bank reconciliation of one bank account and one month, laid out as
// an accountant expects it (docs/specs/u6-money-pages.md): the
// reconciliation as a sum that ends in a difference; then what explains
// the sum, the deposits in transit, the outstanding payments and the bank's
// lines that are not matched; and last the statement, with its lines
// counted, totalled and proved.
//
// The page asks what it always asked and nothing more, and no figure must
// come from the server to be right: five of the sum's six are the server's
// own, and the sixth is three of them added. Money is written by
// `web/src/money.ts`: by `figureCents` in the sum and in a sentence, where
// a zero is "0.00", and by `tableCents` in a table, where a zero is a dash.
// Every sum the page works out is made by `addCents`, before anything is
// drawn: where it refuses, the page says that the reconciliation could not
// be loaded.
import { useQuery } from "@tanstack/react-query";
import { useParams, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { dayInFull, dayInWords, daysBetween } from "../dates";
import { addCents, figureCents, tableCents } from "../money";
import { MonthControl } from "./MonthControl";
import { CURRENCY_LINE, FigureCell, SheetHead } from "./statementSheets";
import { choosePeriod } from "./TrialBalance";

type BankAccount = components["schemas"]["BankAccountOut"];
type Reconciliation = components["schemas"]["ReconciliationOut"];
type Statement = components["schemas"]["BankStatementOut"];
type Unaccounted = components["schemas"]["UnaccountedOut"];
type Line = components["schemas"]["BankLineOut"];

const KIND_TEXT: Record<Line["kind"], string> = {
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

/**
 * What a statement is called while it waits to be reconciled: with no
 * reconciliation at all, and with one whose figures are no longer the
 * books'. The work page says the same of it, and takes the words from here.
 */
export const RECONCILIATION_TEXT = {
  none: "Not reconciled",
  stale: "Needs reconciling again",
} as const;

/** How many of something a list holds: "1 item", "7 items". */
function countText(count: number, one: string): string {
  return count === 1 ? `1 ${one}` : `${count} ${one}s`;
}

// --- What the page adds ---------------------------------------------------------

/** The sums of money in and of money out of some lines of a statement. */
type InAndOut = { inCents: number; outCents: number };

function inAndOut(lines: Line[]): InAndOut {
  const sum = (direction: Line["direction"]) =>
    addCents(
      ...lines
        .filter((line) => line.direction === direction)
        .map((line) => line.amount_cents),
    );
  return { inCents: sum("in"), outCents: sum("out") };
}

/** Everything the page works out from an answer that holds a statement. */
type Sums = {
  /** The closing balance, plus the deposits in transit, less the
   * outstanding payments. */
  adjustedCents: number;
  /** The lines of the statement no entry of the books accounts for. */
  unmatched: Line[];
  ofUnmatched: InAndOut;
  ofStatement: InAndOut;
  /** The opening balance, plus the money in, less the money out. */
  provedCents: number;
};

/**
 * The sums of the page, each by `addCents`, which refuses, with a
 * `RangeError`, a sum a browser cannot hold exactly. The server holds each
 * amount it sends to what a browser reads exactly, and not their sum.
 */
function sumsOf(data: Reconciliation, statement: Statement): Sums {
  const unmatched = statement.lines.filter((line) => !line.matched);
  const ofStatement = inAndOut(statement.lines);
  return {
    adjustedCents: addCents(
      statement.closing_balance_cents,
      data.deposits_in_transit.total_cents,
      -data.outstanding_payments.total_cents,
    ),
    unmatched,
    ofUnmatched: inAndOut(unmatched),
    ofStatement,
    provedCents: addCents(
      statement.opening_balance_cents,
      ofStatement.inCents,
      -ofStatement.outCents,
    ),
  };
}

// --- The sum --------------------------------------------------------------------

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
  // The UTC day of the time it was reconciled at: the first ten characters
  // of a time written in UTC.
  return (
    <p className="reconciliation-state">
      <span className="pill green">Reconciled</span>{" "}
      <span className="reconciled-on">
        on {dayInWords(reconciliation.reconciled_at.slice(0, 10))}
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
      {figureCents(differenceCents < 0 ? -differenceCents : differenceCents)}
    </p>
  );
}

/**
 * The reconciliation as a sum: what the bank says, what the bank has not
 * seen yet, what that comes to, what the books say, and the difference.
 * The two deductions are written as the amounts they are, with the word
 * "Less". The difference is the server's, with its sign: below zero, in
 * parentheses, where the bank stands below the books.
 */
function Sum({
  data,
  statement,
  adjustedCents,
}: {
  data: Reconciliation;
  statement: Statement;
  adjustedCents: number;
}) {
  return (
    <div className="table-card sum-card">
      <SheetHead
        title="Reconciliation"
        lines={[`As of ${dayInFull(data.period.last_day)}`, CURRENCY_LINE]}
      />
      <table className="sheet" aria-label="Reconciliation">
        <tbody>
          <tr>
            <td>Statement closing balance</td>
            <FigureCell text={figureCents(statement.closing_balance_cents)} />
          </tr>
          <tr>
            <td>Plus deposits in transit</td>
            <FigureCell
              text={figureCents(data.deposits_in_transit.total_cents)}
            />
          </tr>
          <tr>
            <td>Less outstanding payments</td>
            <FigureCell
              text={figureCents(data.outstanding_payments.total_cents)}
            />
          </tr>
          <tr className="sheet-subtotal">
            <td>Adjusted bank balance</td>
            <FigureCell text={figureCents(adjustedCents)} />
          </tr>
          <tr>
            <td>Balance in the books</td>
            <FigureCell text={figureCents(data.ledger_balance_cents)} />
          </tr>
        </tbody>
        <tfoot>
          <tr className="sheet-total">
            <td>Difference</td>
            <FigureCell text={figureCents(data.difference_cents ?? 0)} />
          </tr>
        </tfoot>
      </table>
      <div className="sum-verdict">
        <ReconciliationState data={data} />
        <Balance differenceCents={data.difference_cents ?? 0} />
      </div>
    </div>
  );
}

// --- What explains the sum -----------------------------------------------------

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

/**
 * How long an item has waited as of the reconciliation's day: the whole
 * days from its own day to the month's last. A count and no amount, and
 * read from no day of today. The server lists no item dated after that
 * day; for one that is, or for a day that is no day, the column has no
 * figure, and the cell stays empty.
 */
function daysWaited(day: string, lastDay: string): string {
  const days = daysBetween(day, lastDay);
  return days === null || days < 0 ? "" : String(days);
}

/** The lines of the books that the bank has not seen, under a heading. */
function UnaccountedList({
  heading,
  daysHeading,
  unaccounted,
  lastDay,
}: {
  heading: string;
  daysHeading: string;
  unaccounted: Unaccounted;
  lastDay: string;
}) {
  return (
    <div className="table-card">
      <h3 className="bank-heading">{heading}</h3>
      {unaccounted.items.length === 0 ? (
        <p className="status">None.</p>
      ) : (
        <>
          <p className="list-count">
            {countText(unaccounted.items.length, "item")}
          </p>
          <table className="bank-table sheet" aria-label={heading}>
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">Entry</th>
                <th scope="col" className="number">
                  {daysHeading}
                </th>
                <th scope="col" className="number">
                  Amount
                </th>
              </tr>
            </thead>
            <tbody>
              {keyed(unaccounted.items).map(({ key, item }) => (
                <tr key={key}>
                  <td>{dayInWords(item.entry_date)}</td>
                  <td className="sheet-text">{item.memo}</td>
                  <td className="number">
                    {daysWaited(item.entry_date, lastDay)}
                  </td>
                  <FigureCell text={tableCents(item.amount_cents)} />
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr className="sheet-total">
                <td>Total</td>
                <td />
                <td className="number" />
                <FigureCell text={tableCents(unaccounted.total_cents)} />
              </tr>
            </tfoot>
          </table>
        </>
      )}
    </div>
  );
}

/**
 * Lines of a statement, in the bank's order, and what they come to: the
 * statement's own table, and the list of its lines that are not matched.
 * A line came in or went out, so one of its two cells holds its amount and
 * the other stays empty.
 */
function LinesTable({
  name,
  lines,
  totals,
}: {
  name: string;
  lines: Line[];
  totals: InAndOut;
}) {
  return (
    <table className="bank-table sheet" aria-label={name}>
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
        </tr>
      </thead>
      <tbody>
        {lines.map((line) => (
          <tr key={line.line_no}>
            <td>{dayInWords(line.posted_date)}</td>
            <td>{KIND_TEXT[line.kind]}</td>
            <td>{line.reference}</td>
            <td className="sheet-text">{line.description}</td>
            <FigureCell
              text={
                line.direction === "in" ? tableCents(line.amount_cents) : ""
              }
            />
            <FigureCell
              text={
                line.direction === "out" ? tableCents(line.amount_cents) : ""
              }
            />
          </tr>
        ))}
      </tbody>
      <tfoot>
        <tr className="sheet-total">
          <td>Total</td>
          <td />
          <td />
          <td />
          <FigureCell text={tableCents(totals.inCents)} />
          <FigureCell text={tableCents(totals.outCents)} />
        </tr>
      </tfoot>
    </table>
  );
}

/** The bank's lines that no entry of the books accounts for. */
function UnmatchedList({ sums }: { sums: Sums }) {
  const heading = "Bank lines not matched";
  return (
    <div className="table-card">
      <h3 className="bank-heading">{heading}</h3>
      {sums.unmatched.length === 0 ? (
        <p className="status">None.</p>
      ) : (
        <>
          <p className="list-count">
            {countText(sums.unmatched.length, "line")}
          </p>
          <LinesTable
            name={heading}
            lines={sums.unmatched}
            totals={sums.ofUnmatched}
          />
        </>
      )}
    </div>
  );
}

// --- The statement ---------------------------------------------------------------

/**
 * One line that the statement adds up: its opening balance, plus the money
 * that came in, less the money that went out, is its closing balance. The
 * ledger refuses a statement that does not add up when it is taken in, so
 * the second form is for an answer the server should never send: the page
 * does not claim what it has not added up.
 */
function Proof({ statement, sums }: { statement: Statement; sums: Sums }) {
  const added =
    `Opening balance ${figureCents(statement.opening_balance_cents)}, ` +
    `plus money in ${figureCents(sums.ofStatement.inCents)}, ` +
    `less money out ${figureCents(sums.ofStatement.outCents)}, is`;
  const closing = figureCents(statement.closing_balance_cents);
  if (sums.provedCents === statement.closing_balance_cents) {
    return (
      <p className="proof">
        {added} the closing balance {closing}.
      </p>
    );
  }
  return (
    <p className="error" role="alert">
      {added} {figureCents(sums.provedCents)}, not the closing balance {closing}
      .
    </p>
  );
}

/** The statement: its lines counted, listed, totalled and proved. */
function StatementCard({
  statement,
  sums,
}: {
  statement: Statement;
  sums: Sums;
}) {
  const lines = statement.lines.length;
  const notMatched = sums.unmatched.length;
  return (
    <div className="table-card">
      <h3 className="bank-heading">Statement</h3>
      <dl className="line-counts">
        <div>
          <dt>Lines of the statement</dt>
          <dd>{lines}</dd>
        </div>
        <div>
          <dt>Matched</dt>
          <dd>{lines - notMatched}</dd>
        </div>
        <div>
          <dt>Not matched</dt>
          <dd>{notMatched}</dd>
        </div>
      </dl>
      <LinesTable
        name="Statement"
        lines={statement.lines}
        totals={sums.ofStatement}
      />
      <Proof statement={statement} sums={sums} />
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
    <section className="bank-page">
      <h1>Bank reconciliation</h1>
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
    // What the page adds is added here, before anything is drawn. A sum a
    // browser cannot hold exactly is shown as what it is: a reconciliation
    // that could not be loaded.
    let sums: Sums | null = null;
    if (statement) {
      try {
        sums = sumsOf(data, statement);
      } catch (error) {
        if (error instanceof RangeError) {
          return failed(() => reconciliation.refetch());
        }
        throw error;
      }
    }
    return (
      <>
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
          <MonthControl
            periods={periods.data}
            period={period}
            addressOf={(label) =>
              `/associations/${associationId}/bank?account=${accountId}&period=${label}`
            }
            onChoose={(label) =>
              setSearchParams({ account: accountId, period: label })
            }
          />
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
        {statement && sums ? (
          <>
            <Sum
              data={data}
              statement={statement}
              adjustedCents={sums.adjustedCents}
            />
            <UnaccountedList
              heading="Deposits in transit"
              daysHeading="Days in transit"
              unaccounted={data.deposits_in_transit}
              lastDay={data.period.last_day}
            />
            <UnaccountedList
              heading="Outstanding payments"
              daysHeading="Days outstanding"
              unaccounted={data.outstanding_payments}
              lastDay={data.period.last_day}
            />
            <UnmatchedList sums={sums} />
            <StatementCard statement={statement} sums={sums} />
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

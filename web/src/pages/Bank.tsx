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
//
// Under the sum the page says who reconciled the account and who reviewed
// that (docs/specs/r1-who-checked-and-what-was-sent.md): the one who
// reconciled beside the day, and under the verdict "Not reviewed", or the
// reviewer, the day of the review and how many payments of the association
// dated in the month the reviewer made. A person who did not reconcile may
// record their own review, through a confirmation, since a review cannot
// be taken back. It is the one command the page sends. Who is signed in is
// read from the session the app holds and is never asked for. A review is
// no kind of work and closes no month: nothing that waits is asked again
// after it, and neither is the header.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInFull, dayInWords, daysBetween, monthInWords } from "../dates";
import { keyFor } from "../idempotency";
import { addCents, figureCents, tableCents } from "../money";
import { SESSION_KEY } from "../session";
import { MONTH, pillClass, RECONCILIATION, SIGNOFF_WORDS } from "../states";
import { MonthControl } from "./MonthControl";
import { makerText, utcDay } from "./packetText";
import { CURRENCY_LINE, FigureCell, SheetHead } from "./statementSheets";
import { choosePeriod } from "./TrialBalance";

type BankAccount = components["schemas"]["BankAccountOut"];
type Reconciliation = components["schemas"]["ReconciliationOut"];
type Review = components["schemas"]["ReconciliationReviewOut"];
type Statement = components["schemas"]["BankStatementOut"];
type Unaccounted = components["schemas"]["UnaccountedOut"];
type Line = components["schemas"]["BankLineOut"];
type Role = StaffUser["role"];

// The roles the server lets review a reconciliation. The server decides;
// this only chooses who is offered the button.
const MAY_REVIEW: readonly Role[] = ["admin", "manager", "accountant"];

const REVIEW_COMMAND = "review_bank_reconciliation";
const YOU_RECONCILED =
  "You reconciled this account. Another person records the review.";
const NOT_ALLOWED = "Your role cannot do this.";
const ALREADY_REVIEWED = "This reconciliation is already reviewed.";
const MOVED =
  "The account was reconciled again, or the books have moved. The page has been read again.";
const NOT_RECORDED = "Could not record the review. Try again.";
const NOT_KNOWN = "The result is not known. The page has been read again.";
const RECORDED = "Review recorded.";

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
 * The words and the colour of each of the three states are the one table's
 * (`web/src/states.ts`), which the work page reads as well.
 */
function ReconciliationState({ data }: { data: Reconciliation }) {
  const reconciliation = data.reconciliation;
  if (!reconciliation) {
    return (
      <p className={`reconciliation-state ${pillClass(RECONCILIATION.none)}`}>
        {RECONCILIATION.none.text}
      </p>
    );
  }
  if (!reconciliation.current) {
    return (
      <p className={`reconciliation-state ${pillClass(RECONCILIATION.stale)}`}>
        {RECONCILIATION.stale.text}
      </p>
    );
  }
  // The UTC day of the time it was reconciled at, by the one cut of the
  // screens: the page shows no time of day, so the day is the same for
  // every reader, whatever the zone. After it, who reconciled: a staff
  // member's label as the server sent it, "The system" or "An agent".
  return (
    <p className="reconciliation-state">
      <span className={pillClass(RECONCILIATION.current)}>
        {RECONCILIATION.current.text}
      </span>{" "}
      <span className="reconciled-on">
        on {dayInWords(utcDay(reconciliation.reconciled_at))}
      </span>
      {data.review && (
        <>
          {" "}
          <span className="reconciled-by">
            by {makerText(data.review.reconciled_by)}
          </span>
        </>
      )}
    </p>
  );
}

// --- The review -----------------------------------------------------------------

/** How the one command of the page ended. */
type Sent =
  | { kind: "done" }
  // The command answered and was not carried out: the answer's status, and
  // the command's error code where the answer's body carries one.
  | { kind: "refused"; status: number; code: string | undefined }
  // No answer came, or one that says nothing of the command: the review
  // may or may not have been recorded.
  | { kind: "unknown" };

/** The command's error code in an answer's body, if the body carries one. */
function errorCode(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("error_code" in body)) {
    return undefined;
  }
  const code = body.error_code;
  return typeof code === "string" && code !== "" ? code : undefined;
}

async function postReview(
  key: string,
  reconciliationId: string,
): Promise<Sent> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/review_bank_reconciliation",
      {
        body: {
          idempotency_key: key,
          payload: { reconciliation_id: reconciliationId },
        },
      },
    );
    if (data) {
      return { kind: "done" };
    }
    const code = errorCode(error);
    // An answer of 500 or more with no code, such as a gateway's, says
    // nothing of the command.
    if (code === undefined && response.status >= 500) {
      return { kind: "unknown" };
    }
    return { kind: "refused", status: response.status, code };
  } catch {
    return { kind: "unknown" };
  }
}

/** The words for a review that was not recorded. */
function refusalWords(status: number, code: string | undefined): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  if (code === "same_person") {
    return YOU_RECONCILED;
  }
  if (code === "already_reviewed") {
    return ALREADY_REVIEWED;
  }
  if (code === "superseded" || code === "not_current") {
    return MOVED;
  }
  return NOT_RECORDED;
}

/** How many payments of the association dated in the month the reviewer
 * made, as a sentence. A count and no amount. */
function paymentsSentence(count: number, month: string): string {
  const made =
    count === 0
      ? "no payment"
      : count === 1
        ? "1 payment"
        : `${count} payments`;
  return `The reviewer made ${made} of this association dated in ${monthInWords(month)}.`;
}

/**
 * Who reviewed a reconciliation that counts, under the verdict: "Not
 * reviewed", in plain words, or the reviewer and the UTC day of the review
 * with the reviewer's payments of the month; and last what speaks to the
 * person who is signed in. The person who reconciled is told that another
 * person records the review. A person of a role that may review, who did
 * not reconcile, is offered a button, which opens a confirmation in its
 * place: nothing is recorded by one press, since a review cannot be taken
 * back. The server decides; the page only chooses who is offered the
 * button.
 */
function ReviewOf({
  review,
  month,
  user,
  onRead,
}: {
  review: Review;
  /** The month of the page, written YYYY-MM. */
  month: string;
  /** Who is signed in; null when the page does not know. */
  user: StaffUser | null;
  /** Reads the reconciliation again. */
  onRead: () => Promise<unknown>;
}) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  // The line that follows an answer: an alert where the review was not
  // recorded or the result is not known.
  const [said, setSaid] = useState<{
    text: string;
    tone: "status" | "alert";
  } | null>(null);
  // The keyboard's place (look rule 14): on "Record review" when the
  // confirmation opens, and back on the button that opened it when it
  // closes.
  const opener = useRef<HTMLButtonElement>(null);
  const confirm = useRef<HTMLButtonElement>(null);
  const wasConfirming = useRef(false);
  useEffect(() => {
    if (confirming && !wasConfirming.current) {
      confirm.current?.focus();
    } else if (!confirming && wasConfirming.current) {
      opener.current?.focus();
    }
    wasConfirming.current = confirming;
  }, [confirming]);

  const reviewed = review.reviewed_by !== null && review.reviewed_at !== null;
  const mayReview = user !== null && MAY_REVIEW.includes(user.role);
  const reconciled =
    user !== null &&
    review.reconciled_by.type === "staff" &&
    review.reconciled_by.id === user.id;

  async function record() {
    if (busy || user === null) {
      return;
    }
    setBusy(true);
    setSaid(null);
    const reconciliationId = review.reconciliation_id;
    const key = keyFor(
      { userId: user.id, command: REVIEW_COMMAND, rowId: reconciliationId },
      { reconciliation_id: reconciliationId },
    );
    const sent = await postReview(key, reconciliationId);
    // After every answer but a 403 the reconciliation is read again: the
    // server decided, and the page shows what the books now hold.
    if (!(sent.kind === "refused" && sent.status === 403)) {
      await onRead();
    }
    setConfirming(false);
    if (sent.kind === "done") {
      setSaid({ text: RECORDED, tone: "status" });
    } else if (sent.kind === "refused") {
      setSaid({ text: refusalWords(sent.status, sent.code), tone: "alert" });
    } else {
      setSaid({ text: NOT_KNOWN, tone: "alert" });
    }
    setBusy(false);
  }

  // What speaks to the person who is signed in: nothing for a person who
  // may not review and for nobody signed in, and beside a review only the
  // line that follows an answer.
  const offered = !reviewed && mayReview;
  const action = offered || said !== null;

  return (
    <div className="review">
      {review.reviewed_by !== null && review.reviewed_at !== null ? (
        <p className="review-line">
          Reviewed by {makerText(review.reviewed_by)} on{" "}
          {dayInWords(utcDay(review.reviewed_at))}
        </p>
      ) : (
        <p className="review-line">{SIGNOFF_WORDS.not_reviewed}</p>
      )}
      {reviewed && review.reviewer_payments !== null && (
        <p className="review-payments">
          {paymentsSentence(review.reviewer_payments, month)}
        </p>
      )}
      {action && (
        <div className="review-action">
          {offered && reconciled && <p>{YOU_RECONCILED}</p>}
          {offered && !reconciled && !confirming && (
            <button
              type="button"
              ref={opener}
              onClick={() => {
                setSaid(null);
                setConfirming(true);
              }}
            >
              Record my review
            </button>
          )}
          {offered && !reconciled && confirming && (
            <div className="review-confirm">
              <p>
                Record that you reviewed this reconciliation? A review cannot be
                changed or taken back.
              </p>
              <button
                type="button"
                className="primary"
                ref={confirm}
                disabled={busy}
                onClick={record}
              >
                Record review
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => setConfirming(false)}
              >
                Cancel
              </button>
            </div>
          )}
          {said !== null && (
            <p
              className={said.tone === "alert" ? "error" : undefined}
              role={said.tone}
            >
              {said.text}
            </p>
          )}
        </div>
      )}
    </div>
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
 * parentheses, where the bank stands below the books. Under the verdict,
 * for a month that is reconciled, stands who reviewed the reconciliation:
 * one whose figures are no longer the books' does not count, and shows
 * nothing of a review.
 */
function Sum({
  data,
  statement,
  adjustedCents,
  user,
  onRead,
}: {
  data: Reconciliation;
  statement: Statement;
  adjustedCents: number;
  /** Who is signed in; null when the page does not know. */
  user: StaffUser | null;
  /** Reads the reconciliation again. */
  onRead: () => Promise<unknown>;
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
      {data.reconciliation?.current && data.review && (
        // One for each account and month: what was said of one month does
        // not stand under another.
        <ReviewOf
          key={`${data.bank_account.id}:${data.period.label}`}
          review={data.review}
          month={data.period.label}
          user={user}
          onRead={onRead}
        />
      )}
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
  // Who is signed in, as the app's one session holds it. It is read and
  // never asked for: the app fills it before any page is drawn, and a page
  // drawn without it offers no button.
  const user =
    useQueryClient().getQueryData<StaffUser | null>(SESSION_KEY) ?? null;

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
            className={`period-status ${pillClass(MONTH[data.period.status])}`}
          >
            {MONTH[data.period.status].text}
          </span>
        </div>
        {statement && sums ? (
          <>
            <Sum
              data={data}
              statement={statement}
              adjustedCents={sums.adjustedCents}
              user={user}
              onRead={() => reconciliation.refetch()}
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

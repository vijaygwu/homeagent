import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords, daysBetween, termsInWords } from "../dates";
import { keyFor } from "../idempotency";
import { formatCents } from "../money";
import { useSession } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import {
  BILL,
  DUE,
  dueState,
  pillClass,
  standingState,
  UNPAID,
} from "../states";
import { today } from "../today";
import { amountText } from "./packetText";

type Bill = components["schemas"]["BillOut"];
type BillPage = components["schemas"]["BillPage"];
type Summary = components["schemas"]["BillSummaryOut"];
type Cash = components["schemas"]["CashOut"];
type CashAccount = components["schemas"]["CashAccountOut"];
type ApprovePayload = components["schemas"]["ApproveVendorBillPayload"];
type PayPayload = components["schemas"]["PayVendorBillPayload"];
type Status = Bill["status"];
type Fund = Bill["fund"];
type Role = StaffUser["role"];
type Method = PayPayload["method"];

const PAGE_SIZE = 50;
const MAX_CHECK_NUMBER = 999_999_999;

// A bill's state has its words and its colour in `web/src/states.ts`: "To
// approve" and "To pay" in amber, since a person must act, and "Paid" in
// green (docs/specs/u3-one-set-of-words.md).
const FUND_TEXT: Record<Fund, string> = {
  operating: "Operating",
  reserve: "Reserve",
};
// The funds in the order their cards stand: operating first.
const FUNDS: readonly Fund[] = ["operating", "reserve"];

/**
 * The mark of a bill's vendor that is not in good standing
 * (docs/specs/v2-vendor-records.md): after the vendor's name, an amber
 * pill with the words `web/src/states.ts` gives the standing. It warns and
 * blocks nothing: no button is disabled for it and no payload changes.
 * Nothing is drawn for a vendor in good standing, for a null standing and
 * for an answer that holds none.
 */
function StandingMark({ vendor }: { vendor: Bill["vendor"] }) {
  const mark = standingState(vendor.standing);
  if (mark === null) {
    return null;
  }
  return (
    <>
      {" "}
      <span className={pillClass(mark)}>{mark.text}</span>
    </>
  );
}

/**
 * A bill's due day (docs/specs/w1-when-it-is-due.md), each part a block
 * of its own: the day in words; the terms, quiet, which say whether the
 * day is stored for the bill, "Net 15", or assumed, "Net 30, the
 * default"; and, for a bill that waits past that day on the reader's own
 * day `on`, the amber pill `web/src/states.ts` gives. A paid bill carries
 * no pill, and a bill due on the day none. The terms are written from the
 * two days and the one truth value the server sent, and the page writes
 * no number of its own. It marks and blocks nothing.
 */
function DueDay({ bill, on }: { bill: Bill; on: string }) {
  const terms = termsInWords(
    daysBetween(bill.invoice_date, bill.due_date),
    bill.due_stored,
  );
  const mark = dueState(
    bill.due_date,
    on,
    bill.status === "open" || bill.status === "approved",
  );
  return (
    <>
      <span className="day-line">{dayInWords(bill.due_date)}</span>
      {terms !== null && <span className="terms">{terms}</span>}
      {mark !== null && <span className={pillClass(mark)}>{mark.text}</span>}
    </>
  );
}

/** What the confirmation to pay says of the bills in it whose vendor
 * carries a mark: that the payment is not refused. */
function standingNote(marked: number): string {
  return marked === 1
    ? "1 bill here is for a vendor that is not in good standing. The payment is not refused."
    : `${marked} bills here are for vendors that are not in good standing. The payments are not refused.`;
}

// What the list is filtered by. With no `?status=` the page shows the
// bills that are not paid yet; `all` shows every bill. A choice reads as
// the state it asks for reads everywhere, and sends what it always sent.
type Filter = "waiting" | Status | "all";
const FILTER_TEXT: Record<Filter, string> = {
  waiting: UNPAID,
  open: BILL.open.text,
  approved: BILL.approved.text,
  paid: BILL.paid.text,
  all: "All",
};
// The choices of the Status field, in order. A choice's value is what the
// address holds for it: none for the bills that are not paid yet.
const FILTERS: readonly Filter[] = [
  "waiting",
  "open",
  "approved",
  "paid",
  "all",
];

// The roles the server lets approve a bill and pay one. The server decides;
// these only choose what a person is offered.
const MAY_APPROVE: readonly Role[] = ["admin", "manager", "accountant"];
const MAY_PAY: readonly Role[] = ["admin", "accountant"];

// What a role that may not do everything is told, above the list.
const ROLE_NOTE: Partial<Record<Role, string>> = {
  manager: "Your role can approve bills and cannot pay them.",
  read_only: "Your role cannot approve or pay bills.",
};
const APPROVED_IT = "You approved it, so another person pays.";

const CHANGED = "This bill has changed. The list has been refreshed.";
const UNKNOWN = "The result is not known. The list has been refreshed.";
const UNKNOWN_NOT_REFRESHED =
  "The result is not known. The list could not be refreshed.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";

// What a 409 says, by the command's error code.
const REFUSALS: Record<string, string> = {
  same_person: "The person who approved a bill cannot pay it.",
  insufficient_cash: "The account does not hold enough cash on that date.",
  period_closed: "That month is closed.",
  no_period: "The books have no month for that date.",
  paid_before_approval: "A bill cannot be paid before the day it was approved.",
  approved_before_invoice: "A bill cannot be approved before its invoice date.",
  duplicate: "That check number or reference has already been used.",
  already_approved: CHANGED,
  already_paid: CHANGED,
  not_approved: CHANGED,
};

/** How a command request ended. */
type Answer =
  | { kind: "executed" }
  | { kind: "refused"; status: number; errorCode: string | undefined }
  // No answer came: the connection failed or timed out, so the command may
  // or may not have been carried out.
  | { kind: "unknown" };

function refusalText(status: number, errorCode: string | undefined): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  if (status === 409 && errorCode !== undefined) {
    return REFUSALS[errorCode] ?? NOT_SAVED;
  }
  return NOT_SAVED;
}

async function postApproval(
  key: string,
  payload: ApprovePayload,
): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/approve_vendor_bill",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed" }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

async function postPayment(key: string, payload: PayPayload): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/pay_vendor_bill",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed" }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

// --- Words that count --------------------------------------------------------

/** "1 bill", "3 bills": wherever a count is written, one is in the singular. */
function billsText(count: number): string {
  return count === 1 ? "1 bill" : `${count} bills`;
}

/** What a person does to a bill: approve an open one, pay an approved one. */
type Kind = "approve" | "pay";

/** The state a bill must be in for a confirmation of that kind to act on it. */
const ACTS_ON: Record<Kind, Status> = { approve: "open", pay: "approved" };

/** The heading of a confirmation and the button that opens one for several. */
function headingText(kind: Kind, count: number): string {
  return `${kind === "approve" ? "Approve" : "Pay"} ${billsText(count)}`;
}

/** A confirmation's own button, by the number of bills it holds. */
function submitText(kind: Kind, count: number): string {
  if (count === 1) {
    return kind === "approve" ? "Record approval" : "Record payment";
  }
  return kind === "approve"
    ? `Record ${count} approvals`
    : `Record ${count} payments`;
}

/** The line above the list when every bill was carried out. */
function doneText(kind: Kind, carried: number): string {
  return `${billsText(carried)} ${kind === "approve" ? "approved" : "paid"}.`;
}

/** The first sentence of a run of several that stopped part of the way. */
function stoppedText(kind: Kind, carried: number, count: number): string {
  const verb = kind === "approve" ? "approved" : "paid";
  return `${carried} of ${count} bills ${carried === 1 ? "was" : "were"} ${verb}.`;
}

/** The last sentence of such a run: the bills after the one that stopped it. */
function notSentText(count: number): string {
  if (count === 0) {
    return "";
  }
  return count === 1 ? "1 bill was not sent." : `${count} bills were not sent.`;
}

/** Whole cents added up: the page neither divides nor rounds. */
function sumOf(bills: readonly Bill[]): number {
  return bills.reduce((total, bill) => total + bill.amount_cents, 0);
}

/** The latest of some days written YYYY-MM-DD, which compare as text. */
function latest(days: readonly string[]): string | undefined {
  return days.reduce<string | undefined>(
    (found, day) => (found === undefined || day > found ? day : found),
    undefined,
  );
}

// --- What a person may do with a bill ------------------------------------------

/** Whether this person approved the bill, and so may not pay it. */
function approvedBy(bill: Bill, user: StaffUser): boolean {
  const by = bill.approval?.by;
  return by?.type === "staff" && by.id === user.id;
}

/**
 * What the page offers this person for a bill, by the commands as they
 * are: to approve an open bill, to pay an approved one that another person
 * approved, or nothing.
 */
function offered(bill: Bill, user: StaffUser | null): Kind | null {
  if (user === null) {
    return null;
  }
  if (bill.status === "open" && MAY_APPROVE.includes(user.role)) {
    return "approve";
  }
  if (
    bill.status === "approved" &&
    MAY_PAY.includes(user.role) &&
    !approvedBy(bill, user)
  ) {
    return "pay";
  }
  return null;
}

// --- The four figures ----------------------------------------------------------

/**
 * The four figures of the association, whatever the list is filtered by.
 * The fourth is what is overdue on the day the summary was asked with,
 * the reader's own (docs/specs/w1-when-it-is-due.md): the server counts
 * it, by the one rule of a bill's due day. An answer that holds none,
 * which is one asked with no day, draws no fourth figure: nothing is made
 * up for it.
 */
function Figures({ summary }: { summary: Summary }) {
  const figures: [string, Summary["waiting"]][] = [
    [UNPAID, summary.waiting],
    [BILL.open.text, summary.open],
    [BILL.approved.text, summary.approved],
  ];
  if (summary.overdue !== null && summary.overdue !== undefined) {
    figures.push([DUE.overdue.text, summary.overdue]);
  }
  return (
    <div className="bill-figures">
      <dl>
        {figures.map(([name, figure]) => (
          <div key={name}>
            <dt>{name}</dt>
            <dd>{amountText(figure.amount_cents)}</dd>
            <dd className="figure-note">{billsText(figure.count)}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

// --- The confirmation ------------------------------------------------------------

/** The line above the list once a confirmation has closed. */
type Notice = { tone: "done" | "alert"; text: string };

/**
 * What a run that stopped says: for several bills three sentences, of
 * which the middle one holds the words of the refusal or of no answer.
 */
type Message = { before: string; words: string; after: string };

function messageText(message: Message): string {
  return [message.before, message.words, message.after]
    .filter((sentence) => sentence !== "")
    .join(" ");
}

type CashProps = {
  /** The cash account of the fund, as the server gave it for the day. */
  account: CashAccount;
  /** The day of payment, written YYYY-MM-DD. */
  on: string;
  /** The fund's bills in the confirmation. */
  bills: readonly Bill[];
};

/**
 * What a fund's cash account holds in the books on the day of payment, and
 * what it holds after the bills. It is the books' figure and not the
 * bank's, and it informs: the command decides.
 */
function CashCard({ account, on, bills }: CashProps) {
  const toPay = sumOf(bills);
  const day = dayInWords(on);
  return (
    <section className="cash-card">
      <h3>{account.account.name}</h3>
      {account.bank_account !== null && (
        <p className="cash-bank">{account.bank_account.name}</p>
      )}
      <dl>
        <div className="cash-line">
          <dt>Balance in the books on {day}</dt>
          <dd>{amountText(account.balance_cents)}</dd>
        </div>
        {account.spare_cents < account.balance_cents && (
          <div className="cash-line">
            <dt>Available from that day on</dt>
            <dd>{amountText(account.spare_cents)}</dd>
          </div>
        )}
        <div className="cash-line">
          <dt>To pay, {billsText(bills.length)}</dt>
          <dd>{amountText(toPay)}</dd>
        </div>
        <div className="cash-line cash-after">
          <dt>Balance after</dt>
          <dd>{amountText(account.balance_cents - toPay)}</dd>
        </div>
      </dl>
      {toPay > account.spare_cents && (
        <p className="cash-warning">
          This account cannot cover {amountText(toPay)} from {day} on. The
          ledger refuses a payment it cannot cover.
        </p>
      )}
    </section>
  );
}

type ConfirmationProps = {
  kind: Kind;
  /**
   * Whether it was opened for several bills. It then keeps the fields for
   * several when bills leave it, down to one row.
   */
  several: boolean;
  /** The bills it was opened with, in the list's order. */
  billIds: readonly string[];
  /** Every bill the list shows now. */
  rows: readonly Bill[];
  user: StaffUser;
  associationId: string;
  /**
   * Asks the list and the three figures again; resolves to the bills the
   * list then shows, or to null when that failed.
   */
  onRefresh: () => Promise<Bill[] | null>;
  /**
   * Closes it: with nothing when it was cancelled, else with the line to
   * show above the list.
   */
  onClose: (notice: Notice | null) => void;
};

/**
 * The confirmation before anything is approved or paid, for one bill or
 * for several. It stands in the page in the place of the list, and nothing
 * is sent before its own button is pressed. Each bill is its own command:
 * they go one at a time, in the table's order, and the run stops at the
 * first that is not carried out.
 */
function Confirmation({
  kind,
  several,
  billIds,
  rows,
  user,
  associationId,
  onRefresh,
  onClose,
}: ConfirmationProps) {
  const [approvedOn, setApprovedOn] = useState("");
  const [paidOn, setPaidOn] = useState("");
  const [method, setMethod] = useState<Method>("check");
  // For one bill its check number, and for several the first check number,
  // each as the person last typed it.
  const [checkNumber, setCheckNumber] = useState("");
  // The bills that were in the table, in its order, when the first check
  // number was last changed: a bill's number is that number plus its place
  // here, and stays so whichever bills leave before it.
  const [numbered, setNumbered] = useState<readonly string[]>(billIds);
  const [reference, setReference] = useState("");
  const [references, setReferences] = useState<Record<string, string>>({});
  // The bills this confirmation's commands carried out, and how many: K.
  const [done, setDone] = useState<ReadonlySet<string>>(new Set());
  const [carried, setCarried] = useState(0);
  const [message, setMessage] = useState<Message | null>(null);
  const [progress, setProgress] = useState<{ at: number; of: number } | null>(
    null,
  );
  const [busy, setBusy] = useState(false);
  // The bills of the run that is being sent. While it is, the table holds
  // them as they were when the button was pressed, whatever the list says
  // meanwhile.
  const [inFlight, setInFlight] = useState<readonly Bill[] | null>(null);
  // A request ended with no answer and the list has not been asked again
  // since. Until it has, nothing more is sent.
  const [stale, setStale] = useState(false);
  // Set as a run starts, before the page is drawn again, so that a second
  // submit in the same moment sends nothing.
  const sending = useRef(false);
  // Whether the page is still open: when it is left, nothing is sent after
  // the command in flight.
  const alive = useRef(true);
  const wrapper = useRef<HTMLElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  const paying = kind === "pay";
  // The reader's own day, as the confirmation is drawn: the day a mark of
  // what is overdue is of. Nothing here is sent with it.
  const on = today();
  // N: the number of bills it was opened with.
  const count = billIds.length;

  /**
   * The bills that are left, in the table's order: those the list shows in
   * the state the confirmation acts on, less those it has carried out.
   */
  function leftOf(shown: readonly Bill[], carriedOut: ReadonlySet<string>) {
    const byId = new Map(shown.map((bill) => [bill.id, bill]));
    return billIds.flatMap((id) => {
      const bill = byId.get(id);
      return bill !== undefined &&
        bill.status === ACTS_ON[kind] &&
        !carriedOut.has(id)
        ? [bill]
        : [];
    });
  }
  const left = inFlight ?? leftOf(rows, done);

  // What the fund's cash account holds, asked once the day of payment is
  // chosen. Nothing is kept of a day once another is chosen, so that a day
  // chosen again is read again.
  const cash = useQuery({
    queryKey: ["cash", associationId, paidOn],
    enabled: paying && paidOn !== "",
    gcTime: 0,
    queryFn: async (): Promise<Cash> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/cash",
        {
          params: {
            path: { association_id: associationId },
            query: { on: paidOn },
          },
        },
      );
      if (!data) {
        throw new Error(`GET cash answered ${response.status}`);
      }
      return data;
    },
  });
  // The funds among the bills, operating first, each with its cash account
  // where the answer holds it.
  const funds = FUNDS.filter((fund) => left.some((bill) => bill.fund === fund));
  const accountOf = (fund: Fund) =>
    cash.data?.accounts.find((account) => account.fund.code === fund);
  // No payment is sent before the person was shown the figures of every
  // fund among the bills.
  const balancesShown =
    cash.isSuccess &&
    cash.data.on === paidOn &&
    funds.every((fund) => accountOf(fund) !== undefined);

  // Opening moves the keyboard to the heading.
  useEffect(() => {
    heading.current?.focus();
  }, []);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  const blocked = busy || stale;

  // Escape, with the keyboard anywhere in the confirmation, does what
  // Cancel does, and nothing where Cancel is disabled.
  useEffect(() => {
    const element = wrapper.current;
    if (element === null) {
      return;
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !blocked && !sending.current) {
        onClose(null);
      }
    }
    element.addEventListener("keydown", onKeyDown);
    return () => element.removeEventListener("keydown", onKeyDown);
  }, [blocked, onClose]);

  // --- The check numbers of several bills ---

  const typed = checkNumber.trim() === "" ? Number.NaN : Number(checkNumber);
  // The first check number as a whole number, or null while it is none.
  const base = Number.isInteger(typed) ? typed : null;
  const placeOf = (bill: Bill) => numbered.indexOf(bill.id);
  /**
   * The check number of a bill of several: the first plus its place. A
   * bill that has no place has no number, and is not sent: no bill is ever
   * given a number worked out for another.
   */
  function numberOf(bill: Bill): number | null {
    const place = placeOf(bill);
    return base === null || place < 0 ? null : base + place;
  }
  const first = left[0];
  const last = left[left.length - 1];
  // The field shows the number of the first bill that is left: what the
  // person typed, until a bill before it has left.
  const firstShown =
    first !== undefined && base !== null && placeOf(first) > 0
      ? String(base + placeOf(first))
      : checkNumber;
  // The largest first number that leaves every bill a number a check may
  // have: the largest of all, less the places from the first to the last.
  const firstMax =
    first !== undefined && last !== undefined
      ? MAX_CHECK_NUMBER - (placeOf(last) - placeOf(first))
      : MAX_CHECK_NUMBER;

  function changeFirstNumber(value: string) {
    // Only a change by the person numbers the bills left anew, from the
    // new number, by their place.
    setCheckNumber(value);
    setNumbered(left.map((bill) => bill.id));
  }

  // --- The payloads, which are the commands' own ---

  function approvePayload(bill: Bill): ApprovePayload {
    // An empty date is left out, so that the database dates the approval.
    return approvedOn === ""
      ? { bill_id: bill.id }
      : { bill_id: bill.id, approved_on: approvedOn };
  }

  function payPayload(bill: Bill): PayPayload {
    // One payment covers the bill in full, by the method's own field.
    const paid = {
      bill_id: bill.id,
      paid_date: paidOn,
      amount_cents: bill.amount_cents,
    };
    if (method === "check") {
      const number = several ? numberOf(bill) : Number(checkNumber);
      return { ...paid, method, check_number: number ?? Number.NaN };
    }
    const text = several ? (references[bill.id] ?? "") : reference;
    return { ...paid, method, reference: text.trim() };
  }

  function send(bill: Bill): Promise<Answer> {
    if (kind === "approve") {
      const payload = approvePayload(bill);
      // The same values sent again go out under the same key, so a repeat
      // of a command that was carried out changes nothing.
      const key = keyFor(
        { userId: user.id, command: "approve_vendor_bill", rowId: bill.id },
        payload,
      );
      return postApproval(key, payload);
    }
    const payload = payPayload(bill);
    const key = keyFor(
      { userId: user.id, command: "pay_vendor_bill", rowId: bill.id },
      payload,
    );
    return postPayment(key, payload);
  }

  /** The list and the figures again, and the balance with them. */
  async function refresh(): Promise<Bill[] | null> {
    const [shown] = await Promise.all([
      onRefresh(),
      paying && paidOn !== "" ? cash.refetch() : null,
    ]);
    return shown;
  }

  async function run(event: FormEvent) {
    event.preventDefault();
    if (sending.current || stale || left.length === 0) {
      return;
    }
    if (paying && !balancesShown) {
      return;
    }
    if (
      paying &&
      method === "check" &&
      several &&
      left.some((bill) => numberOf(bill) === null)
    ) {
      // A bill of several with no check number of its own: nothing is sent.
      return;
    }
    sending.current = true;
    setBusy(true);
    setMessage(null);
    // The bills go in the table's order, each as the fields are now.
    const toSend = left;
    setInFlight(toSend);
    const carriedOut = new Set(done);
    let stopped: { bill: Bill; answer: Answer; after: number } | null = null;
    for (const [index, bill] of toSend.entries()) {
      if (!alive.current) {
        // The page was left: nothing is sent after the command in flight.
        return;
      }
      setProgress({ at: index + 1, of: toSend.length });
      // The next is sent only when this one is answered.
      const answer = await send(bill);
      if (answer.kind !== "executed") {
        stopped = { bill, answer, after: toSend.length - index - 1 };
        break;
      }
      carriedOut.add(bill.id);
    }
    if (!alive.current) {
      return;
    }
    const carriedNow = carriedOut.size - done.size;
    const total = carried + carriedNow;

    if (stopped === null) {
      // Every bill was carried out.
      await onRefresh();
      if (alive.current) {
        onClose({ tone: "done", text: doneText(kind, total) });
      }
      return;
    }

    // One was not carried out: the run stops there.
    const { answer } = stopped;
    const noAnswer = answer.kind === "unknown";
    let words = noAnswer
      ? UNKNOWN
      : refusalText(
          answer.kind === "refused" ? answer.status : 0,
          answer.kind === "refused" ? answer.errorCode : undefined,
        );
    // The list is asked again when a bill of the run was carried out, when
    // there was no answer, or when the refusal says the bill has changed.
    let shown: readonly Bill[] = rows;
    let refreshed = true;
    if (carriedNow > 0 || noAnswer || words === CHANGED) {
      const fresh = await refresh();
      if (!alive.current) {
        return;
      }
      refreshed = fresh !== null;
      shown = fresh ?? rows;
    }
    if (noAnswer && !refreshed) {
      words = UNKNOWN_NOT_REFRESHED;
    }
    const said: Message = several
      ? {
          before: `${stoppedText(kind, total, count)} ${stopped.bill.invoice_number}:`,
          words,
          after: notSentText(stopped.after),
        }
      : { before: "", words, after: "" };

    if (leftOf(shown, carriedOut).length === 0) {
      // Nothing is left to confirm: the list shows what became of the bills.
      onClose({ tone: "alert", text: messageText(said) });
      return;
    }
    setDone(carriedOut);
    setCarried(total);
    setMessage(said);
    setStale(noAnswer && !refreshed);
    setProgress(null);
    setInFlight(null);
    setBusy(false);
    sending.current = false;
  }

  /** After no answer, the list could not be asked again: ask once more. */
  async function refreshAgain() {
    if (sending.current || message === null) {
      return;
    }
    sending.current = true;
    setBusy(true);
    const fresh = await refresh();
    if (!alive.current) {
      return;
    }
    if (fresh !== null) {
      const said = { ...message, words: UNKNOWN };
      if (leftOf(fresh, done).length === 0) {
        onClose({ tone: "alert", text: messageText(said) });
        return;
      }
      setMessage(said);
      setStale(false);
    }
    setBusy(false);
    sending.current = false;
  }

  // The day's field refuses a day before the latest invoice date among the
  // bills when approving, and before the latest day of approval when paying.
  const earliest = latest(
    left.map((bill) =>
      paying
        ? (bill.approval?.approved_on ?? bill.invoice_date)
        : bill.invoice_date,
    ),
  );
  const byCheck = paying && method === "check";
  const byTransfer = paying && method === "ach";
  // How many of the bills still here are for a vendor that carries a mark.
  const marked = left.filter(
    (bill) => standingState(bill.vendor.standing) !== null,
  ).length;

  return (
    <section className="confirmation" ref={wrapper}>
      <h2 ref={heading} tabIndex={-1}>
        {headingText(kind, left.length)}
      </h2>
      <form onSubmit={run}>
        <div className="confirmation-fields">
          {paying ? (
            <>
              <label>
                Paid on
                <input
                  type="date"
                  className="confirmation-field"
                  required
                  min={earliest}
                  disabled={busy}
                  value={paidOn}
                  onChange={(event) => setPaidOn(event.target.value)}
                />
              </label>
              <label>
                Method
                <select
                  className="confirmation-field"
                  disabled={busy}
                  value={method}
                  onChange={(event) => setMethod(event.target.value as Method)}
                >
                  <option value="check">Check</option>
                  <option value="ach">Bank transfer</option>
                </select>
              </label>
              {byCheck && (
                <label>
                  {several ? "First check number" : "Check number"}
                  <input
                    type="number"
                    className="confirmation-field"
                    required
                    min={1}
                    max={several ? firstMax : MAX_CHECK_NUMBER}
                    step={1}
                    disabled={busy}
                    value={several ? firstShown : checkNumber}
                    onChange={(event) =>
                      several
                        ? changeFirstNumber(event.target.value)
                        : setCheckNumber(event.target.value)
                    }
                  />
                </label>
              )}
              {byTransfer && !several && (
                <label>
                  Reference
                  <input
                    type="text"
                    className="confirmation-field"
                    required
                    maxLength={100}
                    disabled={busy}
                    value={reference}
                    onChange={(event) => setReference(event.target.value)}
                  />
                </label>
              )}
            </>
          ) : (
            <label>
              Approved on
              <input
                type="date"
                className="confirmation-field"
                min={earliest}
                disabled={busy}
                value={approvedOn}
                onChange={(event) => setApprovedOn(event.target.value)}
              />
            </label>
          )}
        </div>
        <div className="table-card">
          <table className="confirmation-bills">
            <thead>
              <tr>
                <th scope="col">Vendor</th>
                <th scope="col">Invoice number</th>
                {/* A due day says when to pay: the confirmation to
                    approve, which pays nothing, has no such column. */}
                {paying && <th scope="col">Due</th>}
                <th scope="col">Account</th>
                <th scope="col">Fund</th>
                <th scope="col" className="number">
                  Amount
                </th>
                {several && byCheck && (
                  <th scope="col" className="number">
                    Check number
                  </th>
                )}
                {several && byTransfer && <th scope="col">Reference</th>}
              </tr>
            </thead>
            <tbody>
              {left.map((bill) => (
                <tr key={bill.id}>
                  <td>
                    {bill.vendor.name}
                    <StandingMark vendor={bill.vendor} />
                  </td>
                  <td>{bill.invoice_number}</td>
                  {paying && (
                    <td>
                      <DueDay bill={bill} on={on} />
                    </td>
                  )}
                  <td>
                    {bill.account.code} {bill.account.name}
                  </td>
                  <td>{FUND_TEXT[bill.fund]}</td>
                  <td className="number">{formatCents(bill.amount_cents)}</td>
                  {several && byCheck && (
                    <td className="number">{numberOf(bill) ?? ""}</td>
                  )}
                  {several && byTransfer && (
                    <td>
                      <input
                        type="text"
                        className="bill-reference"
                        required
                        maxLength={100}
                        disabled={busy}
                        aria-label={`Reference for ${bill.invoice_number}`}
                        value={references[bill.id] ?? ""}
                        onChange={(event) =>
                          setReferences({
                            ...references,
                            [bill.id]: event.target.value,
                          })
                        }
                      />
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
            <tfoot>
              <tr>
                <td>Total</td>
                <td />
                {paying && <td />}
                <td />
                <td />
                <td className="number">{formatCents(sumOf(left))}</td>
                {several && paying && <td />}
              </tr>
            </tfoot>
          </table>
        </div>
        {paying && marked > 0 && (
          <p className="standing-note">{standingNote(marked)}</p>
        )}
        {paying && (
          <div className="cash-cards">
            {paidOn === "" ? (
              <p className="status">
                Choose the day of payment to see what the account holds.
              </p>
            ) : cash.isPending ? (
              <p className="status">Reading the balance…</p>
            ) : cash.isError || cash.data === undefined ? (
              <p className="error" role="alert">
                Could not read the balance.{" "}
                <button type="button" onClick={() => cash.refetch()}>
                  Try again
                </button>
              </p>
            ) : (
              funds.flatMap((fund) => {
                const account = accountOf(fund);
                return account === undefined
                  ? []
                  : [
                      <CashCard
                        key={fund}
                        account={account}
                        on={cash.data.on}
                        bills={left.filter((bill) => bill.fund === fund)}
                      />,
                    ];
              })
            )}
          </div>
        )}
        {progress !== null && busy && (
          <p className="status sending-line">
            Sending {progress.at} of {progress.of}…
          </p>
        )}
        {message !== null && (
          <p className="error confirmation-message" role="alert">
            {messageText(message)}
            {stale && (
              <button type="button" disabled={busy} onClick={refreshAgain}>
                Refresh the list
              </button>
            )}
          </p>
        )}
        <div className="confirmation-buttons">
          <button
            type="submit"
            disabled={blocked || (paying && !balancesShown)}
          >
            {submitText(kind, left.length)}
          </button>
          <button
            type="button"
            className="quiet"
            disabled={blocked}
            onClick={() => onClose(null)}
          >
            Cancel
          </button>
        </div>
      </form>
    </section>
  );
}

// --- The list ------------------------------------------------------------------

function filterOf(value: string | null): Filter {
  // Any value that is no choice is ignored. `waiting` is what the page
  // shows with no status, and is no value of the address.
  return value === "open" ||
    value === "approved" ||
    value === "paid" ||
    value === "all"
    ? value
    : "waiting";
}

/** A page of the list. Its first page comes with the three figures. */
type Loaded = BillPage & { summary: Summary | null };

type RowProps = {
  bill: Bill;
  /** The reader's own day, as the list is drawn: what a mark is of. */
  on: string;
  user: StaffUser | null;
  /** Whether the row has a cell for a tick box. */
  withTicks: boolean;
  ticked: boolean;
  onTick: (ticked: boolean) => void;
  /** Opens the confirmation for this bill alone. */
  onOpen: (kind: Kind) => void;
};

function BillRow({
  bill,
  on,
  user,
  withTicks,
  ticked,
  onTick,
  onOpen,
}: RowProps) {
  const kind = offered(bill, user);
  // A person who may pay and approved this bill is told why no button is
  // offered: another person pays it.
  const approver =
    user !== null &&
    bill.status === "approved" &&
    MAY_PAY.includes(user.role) &&
    approvedBy(bill, user);
  return (
    <tr>
      {withTicks && (
        <td className="tick">
          {kind !== null && (
            <input
              type="checkbox"
              className="tick-box"
              aria-label={`Choose ${bill.invoice_number}`}
              checked={ticked}
              onChange={(event) => onTick(event.target.checked)}
            />
          )}
        </td>
      )}
      {/* The invoice day and, under it, the due day, its terms and its
          mark: the row gains no cell, so that its button stays in view. */}
      <td>
        <span className="day-line">{dayInWords(bill.invoice_date)}</span>
        <DueDay bill={bill} on={on} />
      </td>
      <td>
        <Link className="row-link" to={`/vendors/${bill.vendor.id}`}>
          {bill.vendor.name}
        </Link>
        <StandingMark vendor={bill.vendor} />
      </td>
      <td>{bill.invoice_number}</td>
      <td>{bill.description}</td>
      <td>
        {bill.account.code} {bill.account.name}
      </td>
      <td>{FUND_TEXT[bill.fund]}</td>
      <td className="number">{formatCents(bill.amount_cents)}</td>
      <td>
        <span className={pillClass(BILL[bill.status])}>
          {BILL[bill.status].text}
        </span>
      </td>
      <td>
        {kind !== null && (
          <button
            type="button"
            className="primary"
            data-opener={`row:${bill.id}`}
            onClick={() => onOpen(kind)}
          >
            {kind === "approve" ? "Approve" : "Pay"}
          </button>
        )}
        {approver && <span className="approver-note">{APPROVED_IT}</span>}
      </td>
    </tr>
  );
}

/** A confirmation that is open: what it was opened for, and by which button. */
type Opened = {
  /** A number of its own, so that each opening starts afresh. */
  number: number;
  kind: Kind;
  several: boolean;
  billIds: readonly string[];
  /** The `data-opener` of the button that opened it. */
  opener: string;
};

export function Bills() {
  const { associationId = "" } = useParams();
  // What the page holds is one association's: its ticks, its confirmation
  // and what it last said. Another association starts afresh.
  return <BillsOf key={associationId} associationId={associationId} />;
}

function BillsOf({ associationId }: { associationId: string }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const session = useSession();
  const queryClient = useQueryClient();
  const user = session.data ?? null;
  const filter = filterOf(searchParams.get("status"));
  // The ticked bills, and the filter they were ticked under: changing the
  // filter clears the ticks.
  const [ticks, setTicks] = useState<{
    filter: Filter;
    ids: readonly string[];
  }>({ filter, ids: [] });
  const [opened, setOpened] = useState<Opened | null>(null);
  const [openings, setOpenings] = useState(0);
  const [notice, setNotice] = useState<Notice | null>(null);
  // The button the keyboard goes back to once the list is drawn again.
  const [returnTo, setReturnTo] = useState<string | null>(null);
  const section = useRef<HTMLElement>(null);
  const noticeLine = useRef<HTMLParagraphElement>(null);

  const bills = useInfiniteQuery({
    queryKey: ["bills", associationId, filter],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<Loaded | null> => {
      // The reader's own day, read once for the two requests, so that the
      // figures and the list's first page are of one day: the day of the
      // standing of each bill's vendor, and the day what is overdue is
      // counted for. A later page reads it when it is asked. The page
      // reads no day from its address.
      const on = today();
      // The list and the four figures are one load: the figures are asked
      // with the list's first page, and so again whenever the list is.
      const [list, figures] = await Promise.all([
        api.GET("/api/associations/{association_id}/bills", {
          params: {
            path: { association_id: associationId },
            query: {
              status: filter === "all" ? undefined : filter,
              limit: PAGE_SIZE,
              cursor: pageParam,
              on,
            },
          },
        }),
        pageParam === undefined
          ? api.GET("/api/associations/{association_id}/bills/summary", {
              params: {
                path: { association_id: associationId },
                query: { on },
              },
            })
          : null,
      ]);
      if (!list.data) {
        if (list.response.status === 404) {
          // Not an error: the association has no ledger.
          return null;
        }
        throw new Error(`GET bills answered ${list.response.status}`);
      }
      if (figures === null) {
        return { ...list.data, summary: null };
      }
      if (!figures.data) {
        throw new Error(`GET summary answered ${figures.response.status}`);
      }
      return { ...list.data, summary: figures.data };
    },
    getNextPageParam: (lastPage) => lastPage?.next_cursor ?? undefined,
  });

  // Cancel returns the keyboard to the button that opened the confirmation.
  useEffect(() => {
    if (returnTo !== null && opened === null) {
      section.current
        ?.querySelector<HTMLElement>(`[data-opener="${returnTo}"]`)
        ?.focus();
      setReturnTo(null);
    }
  }, [returnTo, opened]);

  // When a confirmation has closed with something to say, the keyboard
  // goes to the line that says it.
  useEffect(() => {
    if (notice !== null) {
      noticeLine.current?.focus();
    }
  }, [notice]);

  /** Fetch every loaded page again; resolves to the bills then shown. A
   * confirmation asks for this after a run of its commands and at no other
   * time, so what waits has changed too: once the list was asked again,
   * the count beside the side links is asked again, once for the run
   * (docs/specs/u5-rows-that-name-the-thing.md). */
  async function refresh(): Promise<Bill[] | null> {
    const result = await bills.refetch();
    void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    return result.isError || result.data === undefined
      ? null
      : result.data.pages.flatMap((page) => page?.items ?? []);
  }

  function open(kind: Kind, billIds: readonly string[], opener: string) {
    setNotice(null);
    setOpenings(openings + 1);
    setOpened({
      number: openings + 1,
      kind,
      several: billIds.length > 1,
      billIds,
      opener,
    });
  }

  function close(said: Notice | null) {
    if (said === null && opened !== null) {
      setReturnTo(opened.opener);
    }
    setOpened(null);
    setNotice(said);
  }

  return (
    <section ref={section}>
      <h1>Bills</h1>
      {content()}
    </section>
  );

  function content() {
    if (bills.isPending) {
      return <p className="status">Loading bills…</p>;
    }
    // A failed first load has nothing to show. A failed refresh keeps the
    // rows it had, and says so above them.
    if (bills.data === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the bills.{" "}
          <button type="button" onClick={() => bills.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const firstPage = bills.data.pages[0];
    if (firstPage === null || firstPage === undefined) {
      return <p className="status">This association has no ledger yet.</p>;
    }
    // The rows stand in the server's order: under a status that waits the
    // bill due first stands first. The page sorts nothing.
    const rows = bills.data.pages.flatMap((page) => page?.items ?? []);
    const roleNote = user === null ? undefined : ROLE_NOTE[user.role];
    return (
      <>
        {firstPage.summary !== null && <Figures summary={firstPage.summary} />}
        {roleNote !== undefined && <p className="bills-note">{roleNote}</p>}
        {opened !== null && user !== null ? (
          <Confirmation
            key={opened.number}
            kind={opened.kind}
            several={opened.several}
            billIds={opened.billIds}
            rows={rows}
            user={user}
            associationId={associationId}
            onRefresh={refresh}
            onClose={close}
          />
        ) : (
          list(rows)
        )}
      </>
    );
  }

  function list(rows: Bill[]) {
    // The column of ticks is drawn for the roles that may approve.
    const withTicks = user !== null && MAY_APPROVE.includes(user.role);
    // A tick stays while the list still shows its bill in a state the
    // person may act on.
    const chosen = ticks.filter === filter ? ticks.ids : [];
    const tickable = rows.filter((bill) => offered(bill, user) !== null);
    const ticked = tickable.filter((bill) => chosen.includes(bill.id));
    const toApprove = ticked.filter((bill) => bill.status === "open");
    const toPay = ticked.filter((bill) => bill.status === "approved");
    const setChosen = (ids: readonly string[]) => setTicks({ filter, ids });
    // The reader's own day, as the list is drawn: what each row's mark of
    // what is overdue is of.
    const on = today();
    return (
      <>
        <div className="filters">
          <label>
            Status
            <select
              value={filter === "waiting" ? "" : filter}
              onChange={(event) => {
                setNotice(null);
                setTicks({ filter: filterOf(event.target.value), ids: [] });
                setSearchParams(
                  event.target.value === ""
                    ? {}
                    : { status: event.target.value },
                );
              }}
            >
              {FILTERS.map((option) => (
                <option key={option} value={option === "waiting" ? "" : option}>
                  {FILTER_TEXT[option]}
                </option>
              ))}
            </select>
          </label>
          {toApprove.length > 0 && (
            <button
              type="button"
              className="primary"
              data-opener="ticked:approve"
              onClick={() =>
                open(
                  "approve",
                  toApprove.map((bill) => bill.id),
                  "ticked:approve",
                )
              }
            >
              {headingText("approve", toApprove.length)}
            </button>
          )}
          {toPay.length > 0 && (
            <button
              type="button"
              className="primary"
              data-opener="ticked:pay"
              onClick={() =>
                open(
                  "pay",
                  toPay.map((bill) => bill.id),
                  "ticked:pay",
                )
              }
            >
              {headingText("pay", toPay.length)}
            </button>
          )}
        </div>
        {notice !== null && (
          <p
            ref={noticeLine}
            tabIndex={-1}
            className={
              notice.tone === "alert"
                ? "bills-notice error"
                : "bills-notice done-line"
            }
            role={notice.tone === "alert" ? "alert" : "status"}
          >
            {notice.text}
          </p>
        )}
        {bills.isError && (
          <p className="error" role="alert">
            Could not refresh the bills.{" "}
            <button type="button" onClick={() => bills.refetch()}>
              Try again
            </button>
          </p>
        )}
        {rows.length === 0 ? (
          <p className="status">No bills to show.</p>
        ) : (
          <div className="table-card">
            <table className="bills">
              <thead>
                <tr>
                  {withTicks && (
                    <th scope="col" className="tick">
                      <input
                        type="checkbox"
                        className="tick-box"
                        aria-label="Choose all"
                        disabled={tickable.length === 0}
                        checked={
                          tickable.length > 0 &&
                          ticked.length === tickable.length
                        }
                        onChange={(event) =>
                          setChosen(
                            event.target.checked
                              ? tickable.map((bill) => bill.id)
                              : [],
                          )
                        }
                      />
                    </th>
                  )}
                  <th scope="col">
                    Invoice date <span className="heading-second">Due</span>
                  </th>
                  <th scope="col">Vendor</th>
                  <th scope="col">Invoice number</th>
                  <th scope="col">Description</th>
                  <th scope="col">Account</th>
                  <th scope="col">Fund</th>
                  <th scope="col" className="number">
                    Amount
                  </th>
                  <th scope="col">Status</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((bill) => (
                  <BillRow
                    key={bill.id}
                    bill={bill}
                    on={on}
                    user={user}
                    withTicks={withTicks}
                    ticked={chosen.includes(bill.id)}
                    onTick={(isTicked) =>
                      setChosen(
                        isTicked
                          ? [...chosen, bill.id]
                          : chosen.filter((id) => id !== bill.id),
                      )
                    }
                    onOpen={(kind) => open(kind, [bill.id], `row:${bill.id}`)}
                  />
                ))}
              </tbody>
            </table>
          </div>
        )}
        {bills.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={bills.isFetchingNextPage}
            onClick={() => bills.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}

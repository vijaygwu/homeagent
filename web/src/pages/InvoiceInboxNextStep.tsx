// The invoice inbox's next step, where its agent stops
// (docs/specs/i2-a-next-step-in-the-inbox.md): the parts the inbox's page
// draws for it. A person records an email's bill by hand, on a form that
// stands beside the email's own text, or sets the email aside with a
// reason; two emails of one sender and one invoice number are marked as a
// possible duplicate until a person says, after a question, that they are
// different invoices; and an email a person finished says what was done.
//
// The bill is the ledger's own command, `record_vendor_invoice`, as it is,
// sent under the key the email's reading gives, `bill_key`: this file
// makes no key for it. `mark_email_recorded` follows, once the first is
// answered, and names the bill that stands under that key. The form starts
// empty: no code fills a field from an email's text or from a coding.
//
// A due day a person types on the form is the bill's
// (docs/specs/w1-when-it-is-due.md): a third command,
// `record_vendor_bill_due_day`, sent once the second is answered, whatever
// that answer was, for the bill the first command's result names. The
// ledger's command holds no due day. Each of the two says its own failure
// and has its own way to try again, and neither waits for the other.
//
// Nothing the server sends is set as HTML. A state's words and its class
// come from `web/src/states.ts`, a day from `web/src/dates.ts`, a time
// from `web/src/times.tsx`, and the reader's own day from
// `web/src/today.ts`: no clock is read here.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  type FormEvent,
  Fragment,
  type RefObject,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";
import { Link } from "react-router";
import { centsOf } from "../amounts";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords, daysBetween, termsInWords } from "../dates";
import { keyFor } from "../idempotency";
import { formatCents } from "../money";
import { WAITING_KEY } from "../shell/waiting";
import { EMAIL, pillClass, standingState } from "../states";
import { Time } from "../times";
import { today } from "../today";
import {
  AMOUNT_NOT_READ,
  billRefusal,
  NOT_ALLOWED,
  NOT_SAVED,
} from "./billRefusals";

type Schemas = components["schemas"];
type Email = Schemas["InvoiceEmailOut"];
export type EmailDetail = Schemas["InvoiceEmailDetailOut"];
type Bill = Schemas["InvoiceBillOut"];
type Handling = Schemas["InvoiceHandlingOut"];
type Other = Schemas["PossibleDuplicateOut"];
type Options = Schemas["BillOptionsOut"];
type RecordPayload = Schemas["RecordVendorInvoicePayload"];
type RecordedPayload = Schemas["MarkEmailRecordedPayload"];
type SetAsidePayload = Schemas["MarkEmailSetAsidePayload"];
type DifferentPayload = Schemas["MarkEmailsDifferentPayload"];
type DueDayPayload = Schemas["RecordVendorBillDueDayPayload"];
type Reason = SetAsidePayload["reason"];
type Status = Email["status"];

const NO_SUBJECT = "(no subject)";

export const UNKNOWN =
  "The result is not known. The email has been fetched again.";
export const UNKNOWN_NOT_FETCHED =
  "The result is not known. The email could not be fetched again.";
const KEY_HELD =
  "Something was already sent for this email. The email has been fetched again.";
/** What the pane says when a bill is in the books and its email does not
 * name it: the second of the two requests was refused or never answered. */
export const BILL_NOT_NAMED =
  "The bill was recorded. The email does not name it yet.";
const ALREADY_FINISHED = "This email is already finished.";

// The words of a due day on the form and under the head of the opened
// email (docs/specs/w1-when-it-is-due.md). Every number in them is the
// server's, `default_terms_days` of the form's choices: the page writes
// none of its own, and the two words "the default" are `termsInWords`'s.
const DUE_BEFORE_INVOICE = "The due day cannot be before the invoice date.";
const DUE_NOT_KNOWN = "Whether the due day was recorded is not known.";
const DUE_NOT_SENT =
  "The due day was not sent. The bill for this email was recorded by another call.";

/** A number of days with its noun: "30 days". */
function daysText(days: number): string {
  return `${days} ${days === 1 ? "day" : "days"}`;
}

/** What an empty **Due** means, said beside the field before a day is
 * typed: "Leave empty for Net 30, the default: due 30 days after the
 * invoice date." */
function emptyDueText(days: number): string {
  return `Leave empty for ${termsInWords(days, false)}: due ${daysText(days)} after the invoice date.`;
}

/** What the pane says of a due day that is not on the bill: the bill then
 * stands with the default terms. */
function dueNotRecordedText(days: number): string {
  return `The due day was not recorded. The bill reads as due ${daysText(days)} after its invoice date.`;
}

// What the page says to each refusal of a setting aside.
const SET_ASIDE_REFUSALS: Record<string, string> = {
  not_waiting: "This email no longer waits for a person.",
  already_finished: ALREADY_FINISHED,
  bill_recorded: "A bill was recorded from this email. Finish it.",
};

// The four reasons an email is set aside for, in the order the form
// offers them, each with the words the page says.
const REASONS: readonly { value: Reason; text: string }[] = [
  { value: "not_invoice", text: "Not an invoice" },
  { value: "duplicate", text: "A duplicate" },
  { value: "wrong_company", text: "Sent to the wrong company" },
  { value: "other", text: "Other" },
];

// The statuses of an email that is not finished: its mark of a possible
// duplicate then stands on a ground of its own.
const NOT_FINISHED: readonly Status[] = ["new", "proposed", "needs_person"];

/** How a command request ended. */
export type Answer =
  | { kind: "executed" }
  | {
      kind: "refused";
      status: number;
      errorCode: string | undefined;
      /** The server's own text, which names the place where a command could
       * not be read. No page prints it. */
      detail?: string;
    }
  // No answer came: the connection failed or timed out, so the command may
  // or may not have been carried out.
  | { kind: "unknown" };

type Sent = {
  data?: unknown;
  error?: { error_code?: string; detail?: string };
  response: Response;
};

/** One request of a command, as an answer. A replayed call is answered as
 * one that was carried out. */
export async function answerOf(request: Promise<Sent>): Promise<Answer> {
  try {
    const { data, error, response } = await request;
    return data
      ? { kind: "executed" }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
          detail: error?.detail,
        };
  } catch {
    return { kind: "unknown" };
  }
}

/** How the ledger's command ended: as an answer, and where it was carried
 * out or replayed, with the bill its result names. */
type RecordAnswer =
  | { kind: "executed"; billId: string }
  | Exclude<Answer, { kind: "executed" }>;

async function postRecord(
  key: string,
  payload: RecordPayload,
): Promise<RecordAnswer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/record_vendor_invoice",
      { body: { idempotency_key: key, payload } },
    );
    return data
      ? { kind: "executed", billId: data.result.bill_id }
      : {
          kind: "refused",
          status: response.status,
          errorCode: error?.error_code,
        };
  } catch {
    return { kind: "unknown" };
  }
}

function postDueDay(key: string, payload: DueDayPayload): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/record_vendor_bill_due_day", {
      body: { idempotency_key: key, payload },
    }),
  );
}

function postRecorded(key: string, payload: RecordedPayload): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/mark_email_recorded", {
      body: { idempotency_key: key, payload },
    }),
  );
}

function postSetAside(key: string, payload: SetAsidePayload): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/mark_email_set_aside", {
      body: { idempotency_key: key, payload },
    }),
  );
}

function postDifferent(
  key: string,
  payload: DifferentPayload,
): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/mark_emails_different", {
      body: { idempotency_key: key, payload },
    }),
  );
}

/** Whether a refusal says that the email's key holds another call: most
 * often a bill another person recorded from this email. */
function keyIsHeld(answer: Answer): boolean {
  return (
    answer.kind === "refused" &&
    answer.status === 409 &&
    answer.errorCode === "key_reuse_mismatch"
  );
}

/** The key of `mark_email_recorded` for one email: the person, the
 * command and the email, so that the same call goes out under one key. */
function recordedKey(user: StaffUser, payload: RecordedPayload): string {
  return keyFor(
    {
      userId: user.id,
      command: "mark_email_recorded",
      rowId: payload.email_id,
    },
    payload,
  );
}

/** The key of `record_vendor_bill_due_day` for one bill: the person, the
 * command and the bill, so that the same day for the same bill goes out
 * under one key, and a call that was in fact carried out is answered with
 * its stored result. */
function dueDayKey(user: StaffUser, payload: DueDayPayload): string {
  return keyFor(
    {
      userId: user.id,
      command: "record_vendor_bill_due_day",
      rowId: payload.bill_id,
    },
    payload,
  );
}

/** An account as it is shown: its code, its name and its fund's name. */
export function accountLine(
  account: { code: string; name: string },
  fundName: string,
): string {
  return `${account.code} ${account.name} (${fundName})`;
}

/** Whether an email is finished: a mark on it is then quiet. */
function isFinished(status: Status): boolean {
  return !NOT_FINISHED.includes(status);
}

// --- The mark of a possible duplicate ----------------------------------------

/**
 * What the mark says: the two words, and a sentence that says what
 * matched, with the other email by its subject as a link, its day and its
 * state. It says that two things are equal, and never that the two emails
 * are one invoice. Where the other led to a bill, the sentence goes on
 * with that bill.
 */
function MarkText({
  other,
  to,
  bill,
}: {
  other: Other;
  to: string;
  /** The bill the other led to, null for none, or "covered" while it is not
   * said whether there is one. A row of the list never says it. */
  bill?: Bill | null | "covered";
}) {
  return (
    <>
      <strong>Possible duplicate.</strong> Same sender and same invoice number
      as{" "}
      <Link to={to}>{other.subject === "" ? NO_SUBJECT : other.subject}</Link>,
      received {dayInWords(other.received_date)}, {EMAIL[other.status].text}.
      {bill === "covered" &&
        " If it led to a bill, that is shown after the check."}
      {bill !== null && bill !== undefined && bill !== "covered" && (
        <>
          {" "}
          It led to a bill: {bill.vendor.name} · {bill.invoice_number} ·{" "}
          {formatCents(bill.amount_cents)}, {bill.association.name}.
        </>
      )}
    </>
  );
}

/**
 * The marks of a row of the list: one for each possible duplicate, each a
 * block of its own under the subject and the reason, so that the list is
 * no wider for it. The mark's link is no `row-link`: the subject's stays
 * the one link of that class in its row.
 */
export function RowMarks({
  email,
  pathOf,
}: {
  email: Email;
  pathOf: (id: string) => string;
}) {
  const className = isFinished(email.status)
    ? "row-duplicate quiet"
    : "row-duplicate";
  return (
    <>
      {email.possible_duplicates.map((other) => (
        <p key={other.id} className={className}>
          <MarkText other={other} to={pathOf(other.id)} />
        </p>
      ))}
    </>
  );
}

/** The marks of an opened email as the form shows them under its heading:
 * each with the bill the other led to, and nothing to press. */
function FormMarks({
  email,
  pathOf,
}: {
  email: EmailDetail;
  pathOf: (id: string) => string;
}) {
  if (email.duplicate_details.length === 0) {
    return null;
  }
  return (
    <div className="possible-duplicates">
      {email.duplicate_details.map((detail) => (
        <p key={detail.email.id} className={noteClass(email)}>
          <MarkText
            other={detail.email}
            to={pathOf(detail.email.id)}
            bill={billOf(email, detail.bill)}
          />
        </p>
      ))}
    </div>
  );
}

/** The bill the other email of a possible duplicate led to, as the mark
 * says it. While a person is still to check this email the server sends none
 * (docs/specs/a1-agent-track-record.md), since two emails of one invoice hold
 * one amount, and the mark says so of every such email alike, whether or not
 * there is a bill. */
function billOf(
  email: EmailDetail,
  bill: Bill | null,
): Bill | null | "covered" {
  return email.to_check ? "covered" : bill;
}

function noteClass(email: EmailDetail): string {
  return isFinished(email.status) ? "duplicate-note quiet" : "duplicate-note";
}

type OpenMarksProps = {
  email: EmailDetail;
  /** The person who may say that two emails are different; null for a
   * reader who may not. */
  user: StaffUser | null;
  pathOf: (id: string) => string;
  /** Fetches the email again, and the list: resolves to the email as it
   * then is, null for one that is gone, or undefined when the reading
   * failed. */
  onRefresh: () => Promise<EmailDetail | null | undefined>;
  /** Puts the keyboard's place on the email's heading. */
  onDone: () => void;
};

/**
 * The marks of an opened email, under its head: one for each possible
 * duplicate, with the bill the other led to, and for a person who may the
 * button "These are different invoices". That cannot be undone, so the
 * button sends nothing: the pane asks in its place, and the command goes
 * out on the second press. One question is open at a time.
 */
export function OpenMarks({
  email,
  user,
  pathOf,
  onRefresh,
  onDone,
}: OpenMarksProps) {
  // The other email the open question is about, or none.
  const [asking, setAsking] = useState<string | null>(null);
  // The button the keyboard's place returns to when a question is
  // cancelled.
  const [back, setBack] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A request ended with no answer and the email has not been fetched
  // again since. Until it has, nothing more is sent.
  const [stale, setStale] = useState(false);
  const question = useRef<HTMLParagraphElement>(null);
  const buttons = useRef(new Map<string, HTMLButtonElement>());
  const alive = useAlive();
  const blocked = busy || stale;

  // The keyboard's place goes to the question's sentence when it opens: it
  // takes the place without being a stop of the Tab key, so that a key
  // held down sends nothing.
  useEffect(() => {
    if (asking !== null) {
      question.current?.focus();
    }
  }, [asking]);
  useEffect(() => {
    if (back !== null) {
      buttons.current.get(back)?.focus();
      setBack(null);
    }
  }, [back]);

  if (email.duplicate_details.length === 0) {
    return null;
  }

  async function refetch(text: string) {
    const fetched = await onRefresh();
    if (!alive.current) {
      return;
    }
    setMessage(fetched === undefined ? UNKNOWN_NOT_FETCHED : text);
    setStale(fetched === undefined);
    // Where the other email is no longer marked, the question is gone.
    if (
      fetched !== undefined &&
      !fetched?.duplicate_details.some((detail) => detail.email.id === asking)
    ) {
      setAsking(null);
    }
  }

  async function record(person: StaffUser, other: Other) {
    if (blocked) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const payload: DifferentPayload = {
      email_id: email.id,
      other_email_id: other.id,
    };
    // The same call sent again goes out under the key it had, and is then
    // answered as a replay if the first was carried out after all.
    const key = keyFor(
      {
        userId: person.id,
        command: "mark_emails_different",
        rowId: `${email.id}:${other.id}`,
      },
      payload,
    );
    const answer = await postDifferent(key, payload);
    if (!alive.current) {
      return;
    }
    const settled =
      answer.kind === "executed" ||
      (answer.kind === "refused" &&
        answer.status === 409 &&
        (answer.errorCode === "already_different" ||
          answer.errorCode === "not_a_pair"));
    if (settled) {
      // The mark is as the server now gives it. What waits has not
      // changed: the counts beside the side links are not asked again.
      setAsking(null);
      await onRefresh();
      if (alive.current) {
        onDone();
      }
    } else if (answer.kind === "unknown") {
      await refetch(UNKNOWN);
    } else {
      // The question stays open.
      setMessage(answer.status === 403 ? NOT_ALLOWED : NOT_SAVED);
    }
    if (alive.current) {
      setBusy(false);
    }
  }

  async function refreshAgain() {
    setBusy(true);
    await refetch(UNKNOWN);
    if (alive.current) {
      setBusy(false);
    }
  }

  return (
    <div className="possible-duplicates">
      {email.duplicate_details.map((detail) => {
        const other = detail.email;
        return (
          <Fragment key={other.id}>
            <p className={noteClass(email)}>
              <MarkText
                other={other}
                to={pathOf(other.id)}
                bill={billOf(email, detail.bill)}
              />
            </p>
            {user !== null &&
              (asking === other.id ? (
                <div className="confirm-different">
                  <p ref={question} tabIndex={-1}>
                    This records that the two emails are different invoices.
                    Neither will be marked as a possible duplicate of the other
                    again. This cannot be undone.
                  </p>
                  <div className="form-buttons">
                    <button
                      type="button"
                      className="primary"
                      disabled={blocked}
                      onClick={() => record(user, other)}
                    >
                      Record as different invoices
                    </button>
                    <button
                      type="button"
                      className="quiet"
                      disabled={busy}
                      onClick={() => {
                        setMessage(null);
                        setAsking(null);
                        setBack(other.id);
                      }}
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <button
                  type="button"
                  className="quiet"
                  ref={(button) => {
                    if (button === null) {
                      buttons.current.delete(other.id);
                    } else {
                      buttons.current.set(other.id, button);
                    }
                  }}
                  disabled={busy}
                  onClick={() => {
                    setMessage(null);
                    setAsking(other.id);
                  }}
                >
                  These are different invoices
                </button>
              ))}
          </Fragment>
        );
      })}
      {message !== null && (
        <p className="error" role="alert">
          {message}
          {stale && (
            <button type="button" disabled={busy} onClick={refreshAgain}>
              Fetch the email again
            </button>
          )}
        </p>
      )}
    </div>
  );
}

// --- A bill, and what a person did --------------------------------------------

/** A bill a person recorded, as a list of names and values: drawn as the
 * email's head is, with no ticks. */
export function BillList({ bill }: { bill: Bill }) {
  return (
    <dl className="recorded-bill">
      <dt>Association</dt>
      <dd>{bill.association.name}</dd>
      <dt>Vendor</dt>
      <dd>{bill.vendor.name}</dd>
      <dt>Account</dt>
      <dd>{accountLine(bill.account, bill.fund.name)}</dd>
      <dt>Invoice number</dt>
      <dd>{bill.invoice_number}</dd>
      <dt>Invoice date</dt>
      <dd>{dayInWords(bill.invoice_date)}</dd>
      <dt>Amount</dt>
      <dd>{formatCents(bill.amount_cents)}</dd>
      <dt>Description</dt>
      <dd>{bill.description}</dd>
    </dl>
  );
}

function reasonText(handling: Handling): string {
  const reason = REASONS.find((entry) => entry.value === handling.reason);
  const words = reason?.text ?? "";
  // The few words of "Other" are text, and are shown as text.
  return handling.reason === "other" ? `${words}: ${handling.note}` : words;
}

/**
 * The part of a finished email headed "What a person did": who finished
 * it and when, in the reader's zone; for one recorded by hand the bill and
 * a link to the association's bills; for one set aside the reason, and the
 * bill where one was recorded from the email as well. The first words of
 * its sentence are the state's own, from the one table.
 */
export function Handled({
  handling,
  unlinked,
}: {
  handling: Handling;
  unlinked: Bill | null;
}) {
  return (
    <>
      <h3>What a person did</h3>
      <div className="handled">
        <p>
          {EMAIL[handling.kind].text} by {handling.by} ·{" "}
          <Time value={handling.at} />
        </p>
        {handling.bill !== null && (
          <>
            <BillList bill={handling.bill} />
            <p>
              <Link
                to={`/associations/${handling.bill.association.id}/bills?status=all`}
              >
                Bills of {handling.bill.association.name}
              </Link>
            </p>
          </>
        )}
        {handling.kind === "set_aside" && <p>Reason: {reasonText(handling)}</p>}
        {handling.kind === "set_aside" && unlinked !== null && (
          <>
            <p>A bill was also recorded from this email.</p>
            <BillList bill={unlinked} />
          </>
        )}
      </div>
    </>
  );
}

// --- Finish this email --------------------------------------------------------

/** Whether the component that asks is still drawn: nothing is sent, and
 * nothing is written, after a page is left. */
export function useAlive(): RefObject<boolean> {
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  return alive;
}

type UnnamedProps = {
  email: EmailDetail;
  bill: Bill;
  /** The person who may finish the email; null for a reader who may not. */
  user: StaffUser | null;
  button: RefObject<HTMLButtonElement | null>;
  onRefresh: () => Promise<EmailDetail | null | undefined>;
  /** Puts the keyboard's place on the email's heading. */
  onDone: () => void;
  /** Whether the due day's own request is on its way: the button is then
   * disabled, as that one's is while this one's request is. */
  held?: boolean;
  /** Told whether this part's request is on its way. */
  onBusy?: (busy: boolean) => void;
};

/**
 * A bill that was recorded from an email by hand and that the email does
 * not name yet: the sentence, the bill, and for a person who may the one
 * button, "Finish this email", which sends `mark_email_recorded` alone and
 * never the ledger's command, and no due day. It stands whatever the
 * email's status.
 */
export function Unnamed({
  email,
  bill,
  user,
  button,
  onRefresh,
  onDone,
  held = false,
  onBusy,
}: UnnamedProps) {
  const queryClient = useQueryClient();
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const alive = useAlive();
  const blocked = busy || stale || held;
  useEffect(() => {
    onBusy?.(busy);
    return () => onBusy?.(false);
  }, [busy, onBusy]);

  async function refetch(text: string) {
    const fetched = await onRefresh();
    if (!alive.current) {
      return;
    }
    setMessage(fetched === undefined ? UNKNOWN_NOT_FETCHED : text);
    setStale(fetched === undefined);
  }

  async function finish(person: StaffUser) {
    if (blocked) {
      return;
    }
    setBusy(true);
    setMessage(null);
    const payload: RecordedPayload = { email_id: email.id };
    const answer = await postRecorded(recordedKey(person, payload), payload);
    if (!alive.current) {
      return;
    }
    if (answer.kind === "executed") {
      await onRefresh();
      // The email is finished: what waits has changed.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
      if (alive.current) {
        onDone();
      }
      return;
    }
    if (answer.kind === "unknown") {
      await refetch(UNKNOWN);
      // It may have been carried out.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    } else {
      setMessage(
        answer.status === 403
          ? NOT_ALLOWED
          : answer.status === 409 && answer.errorCode === "already_finished"
            ? ALREADY_FINISHED
            : NOT_SAVED,
      );
      // Whatever was refused, show the email as it is now.
      await onRefresh();
    }
    if (alive.current) {
      setBusy(false);
    }
  }

  async function refreshAgain() {
    setBusy(true);
    await refetch(UNKNOWN);
    if (alive.current) {
      setBusy(false);
    }
  }

  return (
    <div className="next-step">
      <p>
        A bill was recorded from this email by hand, and the email does not name
        it yet.
      </p>
      <BillList bill={bill} />
      {user !== null && (
        <div className="form-buttons">
          <button
            type="button"
            className="primary"
            ref={button}
            disabled={blocked}
            onClick={() => finish(user)}
          >
            Finish this email
          </button>
        </div>
      )}
      {message !== null && (
        <p className="error" role="alert">
          {message}
          {stale && (
            <button type="button" disabled={busy} onClick={refreshAgain}>
              Fetch the email again
            </button>
          )}
        </p>
      )}
    </div>
  );
}

// --- A due day that is not on the bill ------------------------------------------

/**
 * What the pane holds of a due day a person typed on the form and that is
 * not on the bill (docs/specs/w1-when-it-is-due.md). It is held only while
 * the page stays on that email: the day is in no address and in no
 * storage.
 *
 * `retry`: the third command was refused, brought no answer or was not
 * sent, for the bill and the day it names: the line says which, and "Try
 * again" sends that command alone. `refused` is false after no answer.
 * `termsDays` is the server's number of days of the default terms, which
 * the form read with its choices.
 *
 * `not_sent`: the first command was refused since the email's key holds
 * another call, and the email then names a bill, which is that other
 * call's: the typed day is sent to no bill, and no button is offered.
 */
export type DueLine =
  | {
      kind: "retry";
      billId: string;
      dueDate: string;
      refused: boolean;
      termsDays: number;
    }
  | { kind: "not_sent" };

type DueDayLineProps = {
  line: DueLine;
  /** The person who may record a due day; null for a reader who may not. */
  user: StaffUser | null;
  /** Whether "Finish this email" is on its way: the button is then
   * disabled. */
  held: boolean;
  /** Told whether this line's request is on its way. */
  onBusy: (busy: boolean) => void;
  /** The line as it is after a press: null when the day was recorded. */
  onLine: (line: DueLine | null) => void;
};

/**
 * The due day's own line under the head of the opened email, with its own
 * button. "Try again" sends `record_vendor_bill_due_day` alone, with the
 * same payload under the same key, so that a call that was in fact
 * carried out is answered with its stored result; when it is carried out
 * the line goes. It sends nothing else and leaves what the pane says of
 * the email as it is.
 */
export function DueDayLine({
  line,
  user,
  held,
  onBusy,
  onLine,
}: DueDayLineProps) {
  const [busy, setBusy] = useState(false);
  const alive = useAlive();
  useEffect(() => {
    onBusy(busy);
    return () => onBusy(false);
  }, [busy, onBusy]);

  if (line.kind === "not_sent") {
    return (
      <p className="error due-day-line" role="alert">
        {DUE_NOT_SENT}
      </p>
    );
  }
  const retry = line;

  async function again(person: StaffUser) {
    if (busy || held) {
      return;
    }
    setBusy(true);
    const payload: DueDayPayload = {
      bill_id: retry.billId,
      due_date: retry.dueDate,
    };
    const answer = await postDueDay(dueDayKey(person, payload), payload);
    if (!alive.current) {
      return;
    }
    setBusy(false);
    onLine(
      answer.kind === "executed"
        ? null
        : { ...retry, refused: answer.kind === "refused" },
    );
  }

  return (
    <p className="error due-day-line" role="alert">
      {retry.refused ? dueNotRecordedText(retry.termsDays) : DUE_NOT_KNOWN}
      {user !== null && (
        <button
          type="button"
          disabled={busy || held}
          onClick={() => again(user)}
        >
          Try again
        </button>
      )}
    </p>
  );
}

// --- Record the bill by hand, and Set aside -----------------------------------

type WaitingProps = {
  email: EmailDetail;
  user: StaffUser;
  recordButton: RefObject<HTMLButtonElement | null>;
  setAsideButton: RefObject<HTMLButtonElement | null>;
  /** Opens the form that records the bill, in the place of the list. */
  onRecord: () => void;
  onRefresh: () => Promise<EmailDetail | null | undefined>;
  /** Puts the keyboard's place on the email's heading. */
  onDone: () => void;
  /** Puts the keyboard's place on "Set aside". */
  onCancelled: () => void;
  /** Whether "Set aside" is offered beside the recording. It is not for an
   * email whose proposal was rejected: that one is decided, and only its
   * bill may still be recorded. */
  maySetAside?: boolean;
};

/**
 * What an email that waits offers a person who may: "Record the bill by
 * hand", which opens the form, and "Set aside", which opens a small form
 * in the place of the two buttons, drawn as the form of a rejection is.
 */
export function Waiting({
  email,
  user,
  recordButton,
  setAsideButton,
  onRecord,
  onRefresh,
  onDone,
  onCancelled,
  maySetAside = true,
}: WaitingProps) {
  const queryClient = useQueryClient();
  const [settingAside, setSettingAside] = useState(false);
  const [reason, setReason] = useState<Reason>("not_invoice");
  const [words, setWords] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const first = useRef<HTMLSelectElement>(null);
  const alive = useAlive();
  const blocked = busy || stale;

  // The keyboard's place goes to Reason when the small form opens.
  useEffect(() => {
    if (settingAside) {
      first.current?.focus();
    }
  }, [settingAside]);

  async function refetch(text: string) {
    const fetched = await onRefresh();
    if (!alive.current) {
      return;
    }
    setMessage(fetched === undefined ? UNKNOWN_NOT_FETCHED : text);
    setStale(fetched === undefined);
  }

  async function setAside(event: FormEvent) {
    event.preventDefault();
    const given = words.trim();
    // The few words of "Other" are required: left empty, nothing is sent.
    if (blocked || (reason === "other" && given === "")) {
      return;
    }
    setBusy(true);
    setMessage(null);
    // The note is always sent: the few words for "Other", and null for
    // every other reason.
    const payload: SetAsidePayload = {
      email_id: email.id,
      reason,
      note: reason === "other" ? given : null,
    };
    const key = keyFor(
      { userId: user.id, command: "mark_email_set_aside", rowId: email.id },
      payload,
    );
    const answer = await postSetAside(key, payload);
    if (!alive.current) {
      return;
    }
    if (answer.kind === "executed") {
      await onRefresh();
      // The email is finished: what waits has changed.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
      if (alive.current) {
        onDone();
      }
      return;
    }
    if (answer.kind === "unknown") {
      await refetch(UNKNOWN);
      // It may have been carried out.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    } else {
      setMessage(
        answer.status === 403
          ? NOT_ALLOWED
          : answer.status === 409 && answer.errorCode !== undefined
            ? (SET_ASIDE_REFUSALS[answer.errorCode] ?? NOT_SAVED)
            : NOT_SAVED,
      );
      // Whatever was refused, show the email as it is now.
      await onRefresh();
    }
    if (alive.current) {
      setBusy(false);
    }
  }

  async function refreshAgain() {
    setBusy(true);
    await refetch(UNKNOWN);
    if (alive.current) {
      setBusy(false);
    }
  }

  return (
    <div className="next-step">
      {settingAside ? (
        <form className="row-form" onSubmit={setAside}>
          <label>
            Reason
            <select
              ref={first}
              value={reason}
              onChange={(event) => setReason(event.target.value as Reason)}
            >
              {REASONS.map((entry) => (
                <option key={entry.value} value={entry.value}>
                  {entry.text}
                </option>
              ))}
            </select>
          </label>
          {reason === "other" && (
            <label>
              In a few words
              <input
                type="text"
                required
                maxLength={200}
                value={words}
                onChange={(event) => setWords(event.target.value)}
              />
            </label>
          )}
          <div className="form-buttons">
            <button type="submit" disabled={blocked}>
              Set this email aside
            </button>
            <button
              type="button"
              className="quiet"
              disabled={busy}
              onClick={() => {
                setMessage(null);
                setSettingAside(false);
                onCancelled();
              }}
            >
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <div className="form-buttons">
          <button
            type="button"
            className="primary"
            ref={recordButton}
            disabled={blocked}
            onClick={onRecord}
          >
            Record the bill by hand
          </button>
          {maySetAside && (
            <button
              type="button"
              className="quiet"
              ref={setAsideButton}
              disabled={blocked}
              onClick={() => {
                setMessage(null);
                setSettingAside(true);
              }}
            >
              Set aside
            </button>
          )}
        </div>
      )}
      {message !== null && (
        <p className="error" role="alert">
          {message}
          {stale && (
            <button type="button" disabled={busy} onClick={refreshAgain}>
              Fetch the email again
            </button>
          )}
        </p>
      )}
    </div>
  );
}

// --- The form that records a bill by hand --------------------------------------

/** How the form closed: cancelled, with the email recorded by hand, or
 * with the pane left to show what the email then offers. */
export type Closed = "cancelled" | "recorded" | "settled";

/** What the form holds when it opens after a check that found the agent's
 * answer wrong: what the person entered a minute before, and nothing else
 * (docs/specs/a1-agent-track-record.md, an exception to the rule that the
 * form starts empty). The description is never among it. */
export type StartValues = {
  associationId: string;
  vendorId: string;
  number: string;
  date: string;
  amount: string;
  fundCode: string;
  accountId: string;
};

type RecordFormProps = {
  email: EmailDetail;
  /** What a person entered in the check of this email, or null: the form
   * then starts empty. */
  start?: StartValues | null;
  user: StaffUser;
  pathOf: (id: string) => string;
  onRefresh: () => Promise<EmailDetail | null | undefined>;
  /** Closes the form, with what the pane then says, if anything, and with
   * what it holds of a due day that was typed and is not on the bill. */
  onClose: (how: Closed, notice?: string, due?: DueLine) => void;
};

/**
 * The form behind "Record the bill by hand". It stands in a card of its
 * own beside the email, in the place of the list, so that each field is
 * checked by looking across. Every field is empty when it opens, but after
 * a check that found the agent's answer wrong: it then holds what the
 * person entered in that check, and never a word of the agent's. Beside
 * the vendor a person chooses, the vendor's standing on the reader's own
 * day stands as a mark, which warns and blocks nothing.
 *
 * "Record bill" sends two commands, one at a time: the ledger's own, under
 * the email's key, and when that is carried out the one that names the
 * bill. Where **Due** holds a day it sends a third, which gives that bill
 * its due day: once the second is answered, whatever the answer, and
 * where the second brought no answer once the email has been asked again.
 * The due day is the bill's, so an email is never left unfinished for it
 * and it never waits for the email. Nothing is sent after the page is
 * left.
 */
export function RecordForm({
  email,
  start = null,
  user,
  pathOf,
  onRefresh,
  onClose,
}: RecordFormProps) {
  const queryClient = useQueryClient();
  const [associationId, setAssociationId] = useState(
    start?.associationId ?? "",
  );
  const [vendorId, setVendorId] = useState(start?.vendorId ?? "");
  const [number, setNumber] = useState(start?.number ?? "");
  const [date, setDate] = useState(start?.date ?? "");
  // The day the bill is due, or empty: an empty field sends no third
  // command, and the bill then has the default terms.
  const [due, setDue] = useState("");
  const [amount, setAmount] = useState(start?.amount ?? "");
  const [fundCode, setFundCode] = useState(start?.fundCode ?? "");
  const [accountId, setAccountId] = useState(start?.accountId ?? "");
  const [description, setDescription] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const first = useRef<HTMLSelectElement>(null);
  const last = useRef<HTMLInputElement>(null);
  const filled = start !== null;
  const markId = useId();
  const dueNoteId = useId();
  const alive = useAlive();
  const blocked = busy || stale;
  // What became of the first command when it did not end as carried out
  // or refused outright, kept for the email's next reading: whether the
  // page's own call may have been carried out (no answer), or is known
  // not to have been (the key holds another call).
  const mayBeMine = useRef(true);

  // The form's choices are asked when the form opens, and not before, with
  // the reader's own day for each vendor's standing.
  const on = today();
  const options = useQuery({
    queryKey: ["bill-options", on],
    queryFn: async (): Promise<Options> => {
      const { data, response } = await api.GET("/api/bill-options", {
        params: { query: { on } },
      });
      if (!data) {
        throw new Error(`GET bill options answered ${response.status}`);
      }
      return data;
    },
  });
  const loaded = options.data !== undefined;

  // The keyboard's place goes to the first field when the form stands, and
  // to the one field that is still empty where the others are filled.
  useEffect(() => {
    if (loaded) {
      (filled ? last : first).current?.focus();
    }
  }, [loaded, filled]);

  const association = options.data?.associations.find(
    (entry) => entry.id === associationId,
  );
  const funds = association?.funds ?? [];
  const accounts = funds.find((fund) => fund.code === fundCode)?.accounts ?? [];
  const vendor = options.data?.vendors.find((entry) => entry.id === vendorId);
  const mark = standingState(vendor?.standing);

  /** After no answer, and after a refusal that says the email's key holds
   * another call: the email is asked again, and nothing more is sent until
   * it has been. Where it then holds what a person did, or a bill under
   * its key, the form closes; otherwise it stays open with what was typed. */
  async function settle(text: string) {
    const fetched = await onRefresh();
    if (!alive.current) {
      return;
    }
    if (fetched === undefined) {
      setMessage(UNKNOWN_NOT_FETCHED);
      setStale(true);
      setBusy(false);
      return;
    }
    setStale(false);
    if (
      fetched !== null &&
      (fetched.handling !== null || fetched.unlinked_bill !== null)
    ) {
      onClose("settled", text, unsentDue(fetched));
      return;
    }
    // The form stays open, with the due day still in its field: the next
    // press sends it.
    setMessage(text);
    setBusy(false);
  }

  /** What the pane holds of the typed due day when the form closes with
   * none sent, since the first command was not seen carried out and the
   * email, asked again, names a bill: its `unlinked_bill`, or the bill of
   * its handling. After no answer that bill may be this form's: the line
   * stands with the words of a refusal, and "Try again" sends the day for
   * it. After a key that holds another call it is that other call's: the
   * day is sent to no bill, and the line says so. Nothing where no day
   * was typed, and where the email names no bill. */
  function unsentDue(fetched: EmailDetail): DueLine | undefined {
    const bill = fetched.unlinked_bill ?? fetched.handling?.bill ?? null;
    if (due === "" || bill === null || options.data === undefined) {
      return undefined;
    }
    if (!mayBeMine.current) {
      return { kind: "not_sent" };
    }
    return {
      kind: "retry",
      billId: bill.id,
      dueDate: due,
      refused: true,
      termsDays: options.data.default_terms_days,
    };
  }

  async function record(event: FormEvent) {
    event.preventDefault();
    // The form's choices hold the server's number of days of the default
    // terms: the button stands only once they are loaded.
    const choices = options.data;
    if (blocked || choices === undefined) {
      return;
    }
    // A required field left empty sends nothing.
    if (
      associationId === "" ||
      vendorId === "" ||
      number.trim() === "" ||
      date === "" ||
      accountId === "" ||
      description.trim() === ""
    ) {
      return;
    }
    const cents = centsOf(amount);
    if (cents === null) {
      setMessage(AMOUNT_NOT_READ);
      return;
    }
    // A due day before the invoice day sends nothing: the page says so
    // before the server would refuse the third command.
    const terms = due === "" ? null : daysBetween(date, due);
    if (terms !== null && terms < 0) {
      setMessage(DUE_BEFORE_INVOICE);
      return;
    }
    // The seven fields of the ledger's command, and no other: the fund is
    // not sent, since the account names it, and the due day is not the
    // invoice's, so its payload holds none.
    const payload: RecordPayload = {
      association_id: associationId,
      vendor_id: vendorId,
      invoice_number: number.trim(),
      invoice_date: date,
      amount_cents: cents,
      expense_account_id: accountId,
      description: description.trim(),
    };
    setBusy(true);
    setMessage(null);
    // 1. The ledger's own command, under the key the email's reading gave.
    const recorded = await postRecord(email.bill_key, payload);
    if (!alive.current) {
      return;
    }
    if (recorded.kind === "unknown" || keyIsHeld(recorded)) {
      const held = recorded.kind === "unknown" ? UNKNOWN : KEY_HELD;
      // After no answer the page's own call may have been carried out.
      // After a key that holds another call it was not: a bill that then
      // stands under the email's key is another call's, and no due day is
      // sent to it.
      mayBeMine.current = recorded.kind === "unknown";
      await settle(held);
      // A bill may be what the key holds: what waits may have changed.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
      return;
    }
    if (recorded.kind === "refused") {
      // Nothing was recorded and the key is free: the form stays as it was
      // filled, and nothing that waits has changed.
      setMessage(billRefusal(recorded.status, recorded.errorCode));
      setBusy(false);
      return;
    }
    // 2. The bill is in the books: the email names it.
    const named: RecordedPayload = { email_id: email.id };
    const marked = await postRecorded(recordedKey(user, named), named);
    if (!alive.current) {
      return;
    }
    // 3. The due day, where one was typed: the bill's own command, for
    // the bill the first command's result names, sent whatever the second
    // was answered. After a second with no answer the email is asked
    // again before anything more is sent.
    let fetched: EmailDetail | null | undefined;
    let asked = false;
    let dueLine: DueLine | undefined;
    if (due !== "") {
      const line: DueLine = {
        kind: "retry",
        billId: recorded.billId,
        dueDate: due,
        refused: true,
        termsDays: choices.default_terms_days,
      };
      if (marked.kind === "unknown") {
        fetched = await onRefresh();
        asked = true;
        if (!alive.current) {
          return;
        }
      }
      if (asked && fetched === undefined) {
        // The email could not be asked again: the due day is not sent,
        // and its line stands with its own way to try again.
        dueLine = line;
      } else {
        const dueDay: DueDayPayload = {
          bill_id: recorded.billId,
          due_date: due,
        };
        const given = await postDueDay(dueDayKey(user, dueDay), dueDay);
        if (!alive.current) {
          return;
        }
        if (given.kind !== "executed") {
          // The bill stands with the default terms, and the pane says so.
          dueLine = { ...line, refused: given.kind === "refused" };
        }
      }
    }
    // 4. The email and the list are asked again, unless they were before
    // the third command, and then the counts beside the side links, once
    // for the run: the bill is one more that waits, whether the email
    // names it or not. A due day changes nothing that waits.
    if (!asked) {
      fetched = await onRefresh();
    }
    queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    if (!alive.current) {
      return;
    }
    if (marked.kind === "executed" || (fetched?.handling ?? null) !== null) {
      onClose("recorded", undefined, dueLine);
    } else {
      onClose("settled", BILL_NOT_NAMED, dueLine);
    }
  }

  async function refreshAgain() {
    setBusy(true);
    await settle(UNKNOWN);
  }

  return (
    <form onSubmit={record}>
      <h2>Record the bill by hand</h2>
      <FormMarks email={email} pathOf={pathOf} />
      {/* The fields one under the other, and under them what the form
          says and its two buttons, in one column. */}
      <div className="bill-fields">
        {filled && (
          <p className="field-note">
            Filled with what was entered in the check. Add the description.
          </p>
        )}
        {options.isPending && <p className="status">Loading the form…</p>}
        {options.isError && (
          <p className="error" role="alert">
            Could not load the form.{" "}
            <button type="button" onClick={() => options.refetch()}>
              Try again
            </button>
          </p>
        )}
        {options.data !== undefined &&
          (options.data.associations.length === 0 ? (
            <p className="status">No association has a ledger yet.</p>
          ) : (
            <>
              <label>
                Association
                <select
                  ref={first}
                  required
                  value={associationId}
                  onChange={(event) => {
                    setAssociationId(event.target.value);
                    // A fund and an account belong to one association.
                    setFundCode("");
                    setAccountId("");
                  }}
                >
                  <option value="" />
                  {options.data.associations.map((entry) => (
                    <option key={entry.id} value={entry.id}>
                      {entry.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Vendor
                <select
                  required
                  value={vendorId}
                  aria-describedby={mark === null ? undefined : markId}
                  onChange={(event) => setVendorId(event.target.value)}
                >
                  <option value="" />
                  {options.data.vendors.map((entry) => (
                    <option key={entry.id} value={entry.id}>
                      {entry.name}
                    </option>
                  ))}
                </select>
              </label>
              {/* The chosen vendor's standing, in an element of its own
                directly after the field: it describes the field and is no
                part of its label. Nothing is drawn for a vendor in good
                standing, and nothing is disabled for it. */}
              {mark !== null && (
                <p className="vendor-mark" id={markId}>
                  <span className={pillClass(mark)}>{mark.text}</span>
                </p>
              )}
              <label>
                Invoice number
                <input
                  type="text"
                  required
                  maxLength={100}
                  value={number}
                  onChange={(event) => setNumber(event.target.value)}
                />
              </label>
              <label>
                Invoice date
                <input
                  type="date"
                  required
                  value={date}
                  onChange={(event) => setDate(event.target.value)}
                />
              </label>
              <label>
                Due
                <input
                  type="date"
                  value={due}
                  aria-describedby={dueNoteId}
                  onChange={(event) => setDue(event.target.value)}
                />
              </label>
              {/* What an empty field means, said before a day is typed,
                in an element of its own directly after the field: it
                describes the field and is no part of its label. Both
                numbers are the server's. */}
              <p className="field-note" id={dueNoteId}>
                {emptyDueText(options.data.default_terms_days)}
              </p>
              <label>
                Amount
                <input
                  type="text"
                  inputMode="decimal"
                  required
                  value={amount}
                  onChange={(event) => setAmount(event.target.value)}
                />
              </label>
              <label>
                Fund
                <select
                  required
                  value={fundCode}
                  onChange={(event) => {
                    setFundCode(event.target.value);
                    // An account belongs to one fund.
                    setAccountId("");
                  }}
                >
                  <option value="" />
                  {funds.map((fund) => (
                    <option key={fund.code} value={fund.code}>
                      {fund.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Account
                <select
                  required
                  value={accountId}
                  onChange={(event) => setAccountId(event.target.value)}
                >
                  <option value="" />
                  {accounts.map((account) => (
                    <option key={account.id} value={account.id}>
                      {account.code} {account.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Description
                <input
                  ref={last}
                  type="text"
                  required
                  maxLength={200}
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                />
              </label>
            </>
          ))}
        {message !== null && (
          <p className="error" role="alert">
            {message}
            {stale && (
              <button type="button" disabled={busy} onClick={refreshAgain}>
                Fetch the email again
              </button>
            )}
          </p>
        )}
        <div className="form-buttons">
          {options.data !== undefined &&
            options.data.associations.length > 0 && (
              <button type="submit" className="primary" disabled={blocked}>
                {filled ? "Record the bill" : "Record bill"}
              </button>
            )}
          <button
            type="button"
            className="quiet"
            disabled={busy}
            onClick={() => onClose("cancelled")}
          >
            Cancel
          </button>
        </div>
      </div>
    </form>
  );
}

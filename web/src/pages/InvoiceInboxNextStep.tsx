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
import { dayInWords } from "../dates";
import { keyFor } from "../idempotency";
import { formatCents } from "../money";
import { WAITING_KEY } from "../shell/waiting";
import { EMAIL, pillClass, standingState } from "../states";
import { Time } from "../times";
import { today } from "../today";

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
type Reason = SetAsidePayload["reason"];
type Status = Email["status"];

const NO_SUBJECT = "(no subject)";

export const UNKNOWN =
  "The result is not known. The email has been fetched again.";
export const UNKNOWN_NOT_FETCHED =
  "The result is not known. The email could not be fetched again.";
export const NOT_ALLOWED = "Your role cannot do this.";
export const NOT_SAVED = "Could not save. Try again.";
const AMOUNT_NOT_READ =
  "Write the amount as dollars and cents, as in 1,250.00.";
const KEY_HELD =
  "Something was already sent for this email. The email has been fetched again.";
/** What the pane says when a bill is in the books and its email does not
 * name it: the second of the two requests was refused or never answered. */
export const BILL_NOT_NAMED =
  "The bill was recorded. The email does not name it yet.";
const ALREADY_FINISHED = "This email is already finished.";

// What the form says to each refusal of the ledger's command, by its
// status and its code. The table of the approval's refusals is the inbox
// page's own, and is not this one.
const BILL_REFUSALS: Record<string, string> = {
  duplicate: "This vendor already has an invoice with that number.",
  no_period: "The books have no month for that date.",
  period_closed: "That month is closed.",
  vendor_inactive: "That vendor is inactive.",
  wrong_association: "That account is not this association's.",
  not_expense_account: "That account is not an expense account.",
  key_reuse_mismatch: KEY_HELD,
};
const BILL_NOT_FOUND =
  "The association, the vendor or the account was not found.";
const BILL_NOT_VALID =
  "The bill is not valid. Check the number, the day, the amount and the description.";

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
  | { kind: "refused"; status: number; errorCode: string | undefined }
  // No answer came: the connection failed or timed out, so the command may
  // or may not have been carried out.
  | { kind: "unknown" };

type Sent = {
  data?: unknown;
  error?: { error_code?: string };
  response: Response;
};

/** One request of a command, as an answer. A replayed call is answered as
 * one that was carried out. */
async function answerOf(request: Promise<Sent>): Promise<Answer> {
  try {
    const { data, error, response } = await request;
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

function postRecord(key: string, payload: RecordPayload): Promise<Answer> {
  return answerOf(
    api.POST("/api/commands/record_vendor_invoice", {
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

/** What the form says to a refusal of the ledger's command. */
function billRefusal(status: number, errorCode: string | undefined): string {
  if (status === 403) {
    return NOT_ALLOWED;
  }
  if (status === 404 && errorCode === "not_found") {
    return BILL_NOT_FOUND;
  }
  if (status === 422 && errorCode === "validation_error") {
    return BILL_NOT_VALID;
  }
  if (status === 409 && errorCode !== undefined) {
    return BILL_REFUSALS[errorCode] ?? NOT_SAVED;
  }
  return NOT_SAVED;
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
  bill?: Bill | null;
}) {
  return (
    <>
      <strong>Possible duplicate.</strong> Same sender and same invoice number
      as{" "}
      <Link to={to}>{other.subject === "" ? NO_SUBJECT : other.subject}</Link>,
      received {dayInWords(other.received_date)}, {EMAIL[other.status].text}.
      {bill !== null && bill !== undefined && (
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
            bill={detail.bill}
          />
        </p>
      ))}
    </div>
  );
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
                bill={detail.bill}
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
function useAlive(): RefObject<boolean> {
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
};

/**
 * A bill that was recorded from an email by hand and that the email does
 * not name yet: the sentence, the bill, and for a person who may the one
 * button, "Finish this email", which sends `mark_email_recorded` alone and
 * never the ledger's command. It stands whatever the email's status.
 */
export function Unnamed({
  email,
  bill,
  user,
  button,
  onRefresh,
  onDone,
}: UnnamedProps) {
  const queryClient = useQueryClient();
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const alive = useAlive();
  const blocked = busy || stale;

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

type RecordFormProps = {
  email: EmailDetail;
  user: StaffUser;
  pathOf: (id: string) => string;
  onRefresh: () => Promise<EmailDetail | null | undefined>;
  /** Closes the form, with what the pane then says, if anything. */
  onClose: (how: Closed, notice?: string) => void;
};

/**
 * The form behind "Record the bill by hand". It stands in a card of its
 * own beside the email, in the place of the list, so that each field is
 * checked by looking across. Every field is empty when it opens. Beside
 * the vendor a person chooses, the vendor's standing on the reader's own
 * day stands as a mark, which warns and blocks nothing.
 *
 * "Record bill" sends two commands, one at a time: the ledger's own, under
 * the email's key, and when that is carried out the one that names the
 * bill. Nothing is sent after the page is left.
 */
export function RecordForm({
  email,
  user,
  pathOf,
  onRefresh,
  onClose,
}: RecordFormProps) {
  const queryClient = useQueryClient();
  const [associationId, setAssociationId] = useState("");
  const [vendorId, setVendorId] = useState("");
  const [number, setNumber] = useState("");
  const [date, setDate] = useState("");
  const [amount, setAmount] = useState("");
  const [fundCode, setFundCode] = useState("");
  const [accountId, setAccountId] = useState("");
  const [description, setDescription] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [stale, setStale] = useState(false);
  const first = useRef<HTMLSelectElement>(null);
  const markId = useId();
  const alive = useAlive();
  const blocked = busy || stale;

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

  // The keyboard's place goes to the first field when the form stands.
  useEffect(() => {
    if (loaded) {
      first.current?.focus();
    }
  }, [loaded]);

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
      onClose("settled", text);
      return;
    }
    setMessage(text);
    setBusy(false);
  }

  async function record(event: FormEvent) {
    event.preventDefault();
    if (blocked) {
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
    // The seven fields of the ledger's command, and no other: the fund is
    // not sent, since the account names it.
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
    // 3. The email and the list are asked again, and then the counts
    // beside the side links, once for the two commands: the bill is one
    // more that waits, whether the email names it or not.
    const fetched = await onRefresh();
    queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    if (!alive.current) {
      return;
    }
    if (marked.kind === "executed" || (fetched?.handling ?? null) !== null) {
      onClose("recorded");
    } else {
      onClose("settled", BILL_NOT_NAMED);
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
                Record bill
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

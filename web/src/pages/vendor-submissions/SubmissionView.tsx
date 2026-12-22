// One invoice a vendor sent, open beside the list
// (docs/specs/m3-6-a-vendor-sends-an-invoice.md, "What the staff see"): what
// the vendor typed, what became of it, and what a person can do with it.
// While its bill is being recorded the form stands in the list's place.
//
// The two commands are sent here, one at a time. Whether the invoice is
// recorded is never worked out on the page: after a call that may have
// changed it, it is asked again, and where that fails nothing more can be
// sent until it is there. What the vendor typed and the reason of a return
// are data, shown as text.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { api, type StaffUser } from "../../api/client";
import { dayInWords } from "../../dates";
import { formatCents } from "../../money";
import { WAITING_KEY } from "../../shell/waiting";
import { pillClass, standingState, VENDOR_SUBMISSION } from "../../states";
import { billRefusal } from "../billRefusals";
import { sendBill, sendReturn } from "./calls";
import { RecordBill } from "./RecordBill";
import { ReturnForm } from "./ReturnForm";
import {
  type Bill,
  canRecord,
  type Detail,
  LIST_KEY,
  type RecordPayload,
  submissionKey,
} from "./reading";
import {
  changedSince,
  differences,
  KEY_HELD,
  NOT_FOUND,
  PROPOSED,
  REASON_NEEDED,
  returnedWarning,
  returnRefusal,
  SENT_AGAIN,
  TYPED_BY_THE_VENDOR,
  UNKNOWN,
  UNKNOWN_NOT_FETCHED,
} from "./words";

type Props = {
  submissionId: string;
  /** The reader's own day, for the vendor's standing. */
  on: string;
  /** The person who is offered the buttons, or null for a reader. */
  user: StaffUser | null;
  /** Whether the form that records the bill is open. */
  recording: boolean;
  onRecording: (open: boolean) => void;
  /** The address of the list, or of one beside it, its choice kept. */
  pathOf: (id: string | undefined) => string;
};

/** What a call left to be asked: which of the two it was, whether it was
 * carried out, and what is said once the invoice is there again. */
type Asked =
  | { call: "record" | "return"; done: true }
  | { call: "record" | "return"; done: false; text: string };

// Where the keyboard's place goes once the page is drawn again.
type Place = "heading" | "record" | "return";

export function SubmissionView({
  submissionId,
  on,
  user,
  recording,
  onRecording,
  pathOf,
}: Props) {
  const queryClient = useQueryClient();
  const heading = useRef<HTMLHeadingElement>(null);
  const recordButton = useRef<HTMLButtonElement>(null);
  const returnButton = useRef<HTMLButtonElement>(null);
  const [place, setPlace] = useState<Place | null>(null);
  const [returning, setReturning] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A call ended and the invoice could not be asked again since: what the
  // page shows may be old, and nothing is sent.
  const [unasked, setUnasked] = useState<Asked | null>(null);
  const blocked = busy || unasked !== null;

  const alive = useRef(true);
  const old = useRef(false);
  old.current = unasked !== null;
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      if (old.current) {
        queryClient.removeQueries({
          queryKey: submissionKey(submissionId, on),
        });
      }
    };
  }, [queryClient, submissionId, on]);

  useEffect(() => {
    if (place === null) {
      return;
    }
    const wanted = { heading, record: recordButton, return: returnButton }[
      place
    ].current;
    (wanted ?? heading.current)?.focus();
    setPlace(null);
  }, [place]);

  const submission = useQuery({
    queryKey: submissionKey(submissionId, on),
    queryFn: async (): Promise<Detail | null> => {
      const { data, response } = await api.GET(
        "/api/vendor-submissions/{submission_id}",
        { params: { path: { submission_id: submissionId }, query: { on } } },
      );
      if (data) {
        return data;
      }
      // Neither is a failed read: the address names no invoice of the
      // company, or holds no id at all.
      if (response.status === 404 || response.status === 422) {
        return null;
      }
      throw new Error(`GET vendor submission answered ${response.status}`);
    },
  });
  const shown = submission.data;

  /** Asks the invoice again, and the list and the counts beside the side
   * links, after a call that may have changed what waits. */
  async function askAgain(asked: Asked) {
    setBusy(true);
    queryClient.invalidateQueries({ queryKey: LIST_KEY });
    queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    const read = await submission.refetch();
    if (!alive.current) {
      if (read.isError) {
        forget();
      }
      return;
    }
    setBusy(false);
    if (read.isError) {
      setMessage(UNKNOWN_NOT_FETCHED);
      setUnasked(asked);
      return;
    }
    setUnasked(null);
    const now = read.data ?? null;
    if (asked.call === "record") {
      if (asked.done || now === null || !canRecord(now)) {
        // The form closes, and the pane shows what became of the invoice.
        setMessage(null);
        onRecording(false);
        setPlace("heading");
        return;
      }
    } else if (asked.done || now?.status !== "waiting") {
      setReturning(false);
      setPlace("heading");
    }
    setMessage(asked.done ? null : asked.text);
  }

  /** What is held of the invoice is not known to be so any more: a page
   * that opens it again asks before it shows it. */
  function forget() {
    queryClient.removeQueries({ queryKey: submissionKey(submissionId, on) });
  }

  /** The page was left while a call was on its way: what the call may have
   * changed is asked again where it is next shown. */
  function askLater() {
    forget();
    queryClient.invalidateQueries({ queryKey: LIST_KEY });
    queryClient.invalidateQueries({ queryKey: WAITING_KEY });
  }

  async function record(of: Detail, payload: RecordPayload) {
    if (blocked) {
      return;
    }
    setBusy(true);
    setMessage(null);
    // The one command: nothing is sent after it.
    const answer = await sendBill(of.bill_key, payload);
    let asked: Asked;
    if (answer.kind === "done") {
      asked = { call: "record", done: true };
    } else if (answer.kind === "unknown") {
      asked = { call: "record", done: false, text: UNKNOWN };
    } else {
      const { status, code } = answer.refused;
      if (status === 409 && code === "key_reuse_mismatch") {
        asked = { call: "record", done: false, text: KEY_HELD };
      } else if (status === 409 && code === "duplicate") {
        asked = {
          call: "record",
          done: false,
          text: billRefusal(status, code),
        };
      } else {
        // Nothing was recorded: the form stays as it was filled.
        setMessage(billRefusal(status, code));
        setBusy(false);
        return;
      }
    }
    if (!alive.current) {
      askLater();
      return;
    }
    await askAgain(asked);
  }

  async function giveBack(person: StaffUser, reason: string) {
    if (blocked) {
      return;
    }
    if (reason === "") {
      setMessage(REASON_NEEDED);
      return;
    }
    setBusy(true);
    setMessage(null);
    const answer = await sendReturn(person, submissionId, reason);
    let asked: Asked;
    if (answer.kind === "done") {
      asked = { call: "return", done: true };
    } else if (answer.kind === "unknown") {
      asked = { call: "return", done: false, text: UNKNOWN };
    } else if (changedSince(answer.refused)) {
      asked = {
        call: "return",
        done: false,
        text: returnRefusal(answer.refused),
      };
    } else {
      setMessage(returnRefusal(answer.refused));
      setBusy(false);
      return;
    }
    if (!alive.current) {
      askLater();
      return;
    }
    await askAgain(asked);
  }

  const said =
    message === null ? null : (
      <p className="error" role="alert">
        {message}
        {unasked !== null && (
          <button
            type="button"
            disabled={busy}
            onClick={() => askAgain(unasked)}
          >
            Try again
          </button>
        )}
      </p>
    );

  return (
    <>
      <div className="inbox-detail">
        <div className="pane-head">
          <p className="pane-close">
            <Link to={pathOf(undefined)}>Close</Link>
          </p>
        </div>
        {pane()}
      </div>
      {recording && user !== null && shown !== undefined && shown !== null && (
        <RecordBill
          submission={shown}
          on={on}
          busy={busy}
          blocked={blocked}
          said={said}
          onSay={setMessage}
          onRecord={(payload) => void record(shown, payload)}
          onCancel={() => {
            if (unasked === null) {
              setMessage(null);
            }
            onRecording(false);
            setPlace("record");
          }}
        />
      )}
    </>
  );

  function pane() {
    if (submission.isPending) {
      return <p className="status">Loading the invoice…</p>;
    }
    if (shown === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the invoice.{" "}
          <button type="button" onClick={() => submission.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (shown === null) {
      return <p className="status">{NOT_FOUND}</p>;
    }
    return (
      <>
        <h2 ref={heading} tabIndex={-1}>
          Invoice {shown.invoice_number} from {shown.vendor.name}
        </h2>
        <Facts submission={shown} />
        <div className="submission-next">
          {shown.status === "returned" && (
            <div className="submission-returned">
              <p className="submission-reason">{shown.reason}</p>
              <p className="submission-note">
                {VENDOR_SUBMISSION.returned.text} by {shown.returned_by} on{" "}
                {dayInWords(shown.returned_on ?? "")}
              </p>
            </div>
          )}
          {shown.status === "returned" && shown.sent_again_as !== null && (
            <p>
              {SENT_AGAIN}{" "}
              <Link to={pathOf(shown.sent_again_as)}>Open the later one</Link>
            </p>
          )}
          {shown.proposed_email_id !== null && (
            <p>
              {PROPOSED}{" "}
              <Link to={`/invoices/${shown.proposed_email_id}`}>
                Open that email
              </Link>
            </p>
          )}
          {shown.bill !== null && (
            <Recorded submission={shown} bill={shown.bill} />
          )}
          {next(shown)}
          {/* While a form is open what is said stands in the form. */}
          {!recording && !returning && said}
        </div>
      </>
    );
  }

  /** What a person who may act is offered. */
  function next(of: Detail) {
    if (user === null || recording || !canRecord(of)) {
      return null;
    }
    if (returning && of.status === "waiting") {
      return (
        <ReturnForm
          busy={busy}
          blocked={blocked}
          said={said}
          onReturn={(reason) => void giveBack(user, reason)}
          onCancel={() => {
            if (unasked === null) {
              setMessage(null);
            }
            setReturning(false);
            setPlace("return");
          }}
        />
      );
    }
    return (
      <>
        {of.status === "returned" && of.returned_on !== null && (
          <p>{returnedWarning(of.returned_on)}</p>
        )}
        <div className="form-buttons">
          <button
            type="button"
            className="primary"
            ref={recordButton}
            disabled={blocked}
            onClick={() => {
              setMessage(null);
              setReturning(false);
              onRecording(true);
            }}
          >
            Record the bill
          </button>
          {of.status === "waiting" && (
            <button
              type="button"
              className="quiet"
              ref={returnButton}
              disabled={blocked}
              onClick={() => {
                setMessage(null);
                setReturning(true);
              }}
            >
              Return to the vendor
            </button>
          )}
        </div>
      </>
    );
  }
}

/** What the vendor typed, and the vendor's standing, which warns and
 * blocks nothing. */
function Facts({ submission }: { submission: Detail }) {
  const { vendor, association } = submission;
  const mark = standingState(vendor.standing);
  const state = VENDOR_SUBMISSION[submission.status];
  return (
    <dl className="email-head">
      <dt>Vendor</dt>
      <dd>
        <Link to={`/vendors/${vendor.id}`}>{vendor.name}</Link>
        {mark !== null && (
          <span className="submission-under">
            <span className={pillClass(mark)}>{mark.text}</span>
          </span>
        )}
      </dd>
      <dt>Association</dt>
      <dd>
        {association.name}
        {association.id === null && (
          <span className="submission-under">{TYPED_BY_THE_VENDOR}</span>
        )}
      </dd>
      <dt>Invoice number</dt>
      <dd>{submission.invoice_number}</dd>
      <dt>Invoice date</dt>
      <dd>{dayInWords(submission.invoice_date)}</dd>
      <dt>Amount</dt>
      <dd>{formatCents(submission.amount_cents)}</dd>
      <dt>What it was for</dt>
      <dd>{submission.description}</dd>
      <dt>Sent</dt>
      <dd>{dayInWords(submission.sent_on)}</dd>
      <dt>Status</dt>
      <dd className={pillClass(state)}>{state.text}</dd>
    </dl>
  );
}

/** The bill that finished it, in the bill's own values, and a line for each
 * that differs from what the vendor sent. */
function Recorded({ submission, bill }: { submission: Detail; bill: Bill }) {
  return (
    <>
      <h3>The bill</h3>
      <dl className="recorded-bill">
        <dt>Invoice number</dt>
        <dd>{bill.invoice_number}</dd>
        <dt>Association</dt>
        <dd>{bill.association_name}</dd>
        <dt>Invoice date</dt>
        <dd>{dayInWords(bill.invoice_date)}</dd>
        <dt>Amount</dt>
        <dd>{formatCents(bill.amount_cents)}</dd>
      </dl>
      {differences(submission, bill).map((line) => (
        <p key={line} className="submission-differs">
          {line}
        </p>
      ))}
      <p>
        <Link to={`/associations/${bill.association_id}/bills?status=all`}>
          Bills of {bill.association_name}
        </Link>
      </p>
    </>
  );
}

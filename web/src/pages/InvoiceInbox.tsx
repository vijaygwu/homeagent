// The invoice inbox: the emails that were taken in, and beside them the one
// the address names, with what the agent made of it. The list opens on the
// emails that are not finished, and stands alone, at the full width, until
// the address names an email (docs/specs/u4-what-waits-first.md).
//
// A row says what an approver needs
// (docs/specs/u5-rows-that-name-the-thing.md): the association, the vendor
// and the amount the agent found, or under the subject the reason it
// stopped. Each is what the server sent, and a value it does not hold is
// an empty cell.
//
// Where the agent stops, the page gives a next step
// (docs/specs/i2-a-next-step-in-the-inbox.md): a person records the bill
// of an email that waits by hand, on a form that stands beside the email
// in the place of the list, or sets the email aside; two emails of one
// sender and one invoice number are marked as a possible duplicate; and a
// finished email says what a person did. The parts of that are drawn by
// `InvoiceInboxNextStep.tsx`. The open form is kept in the page and not in
// the address.
//
// One bill in five that the agent reads is picked for a check
// (docs/specs/a1-agent-track-record.md). Until a person has entered it this
// page shows nothing of what the agent wrote, whatever the server sent, and
// offers neither Approve nor Reject. The parts of the check are drawn by
// `InvoiceInboxCheck.tsx`, in a card beside the email in the place of the
// list.
import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  type FormEvent,
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords } from "../dates";
import { keyFor } from "../idempotency";
import { formatCents } from "../money";
import { useSession } from "../session";
import { WAITING_KEY } from "../shell/waiting";
import { EMAIL, INVOICE_CHECK, NOT_FINISHED, pillClass } from "../states";
import { NOT_ALLOWED, NOT_SAVED } from "./billRefusals";
import {
  CheckCard,
  CheckResult,
  CheckSaid,
  foundWrong,
  hasCheckCard,
  Mistake,
  recordsAfterRejection,
  startValues,
  useCheckWork,
} from "./InvoiceInboxCheck";
import {
  type Answer,
  accountLine,
  type Closed,
  DueDayLine,
  type DueLine,
  type EmailDetail,
  Handled,
  OpenMarks,
  RecordForm,
  RowMarks,
  UNKNOWN,
  UNKNOWN_NOT_FETCHED,
  Unnamed,
  Waiting,
} from "./InvoiceInboxNextStep";
import { InboxTabs } from "./vendor-submissions/InboxTabs";

// An account as it is shown is written in one place, which the Agents
// page reads from here.
export { accountLine };

type Email = components["schemas"]["InvoiceEmailOut"];
type EmailPage = components["schemas"]["InvoiceEmailPage"];
type Proposal = components["schemas"]["InvoiceProposalOut"];
type ApprovePayload = components["schemas"]["ApproveProposalPayload"];
type RejectPayload = components["schemas"]["RejectProposalPayload"];
type Status = Email["status"];
type Role = StaffUser["role"];

const PAGE_SIZE = 50;

// An email's state has its words and its colour in `web/src/states.ts`, as
// the Agents page has (docs/specs/u3-one-set-of-words.md). The choices of
// Status stand in the table's order, and each sends the stored value.
const STATUSES = Object.keys(EMAIL) as Status[];

// What the list is filtered by. With no `?status=` the page shows the
// emails that are not finished: those that are new, to decide or in need of
// a person. `all` shows every email.
type Filter = "waiting" | Status | "all";
// The choices of the Status field, in order. A choice's value is what the
// address holds for it: none for the emails that are not finished.
const FILTERS: readonly Filter[] = ["waiting", ...STATUSES, "all"];

function filterText(filter: Filter): string {
  if (filter === "waiting") {
    return NOT_FINISHED;
  }
  return filter === "all" ? "All" : EMAIL[filter].text;
}

/** The choice an address holds. Any value that is no choice is ignored:
 * `waiting` is what the page shows with no status, and is no value of the
 * address. */
function filterOf(value: string | null): Filter {
  if (value === "all") {
    return "all";
  }
  return STATUSES.find((status) => status === value) ?? "waiting";
}

// The roles the server lets record an invoice, and so decide a proposal to
// record one. The server decides; this only chooses whether the buttons
// are shown.
const MAY_DECIDE: readonly Role[] = ["admin", "manager", "accountant"];

// What a 409 of an approval or a rejection says, by the command's error
// code. The form that records a bill by hand has a table of its own.
const REFUSALS: Record<string, string> = {
  duplicate: "This vendor already has an invoice with that number.",
  no_period: "The books have no month for that date.",
  period_closed: "That month is closed.",
  vendor_inactive: "That vendor is inactive.",
};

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
      "/api/commands/approve_proposal",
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

async function postRejection(
  key: string,
  payload: RejectPayload,
): Promise<Answer> {
  try {
    const { data, error, response } = await api.POST(
      "/api/commands/reject_proposal",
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

type DecisionProps = {
  proposal: Proposal;
  user: StaffUser;
  /** Whether Approve is offered beside Reject: only on an email that is to
   * decide and from which no bill was recorded by hand. */
  approve: boolean;
  /** Fetches the email again; resolves to whether that worked. */
  onRefresh: () => Promise<boolean>;
};

/** Approve and Reject, for a pending proposal and a person who may decide;
 * Reject alone where a person has finished the email, or recorded its bill
 * by hand, while the agent's proposal still waits. */
function Decision({ proposal, user, approve, onRefresh }: DecisionProps) {
  const queryClient = useQueryClient();
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A request ended with no answer and the email has not been fetched again
  // since. Until it has, nothing more is submitted for this proposal.
  const [stale, setStale] = useState(false);
  const blocked = busy || stale;

  async function send(
    command: string,
    payload: ApprovePayload | RejectPayload,
    post: (key: string) => Promise<Answer>,
  ) {
    if (blocked) {
      return;
    }
    setBusy(true);
    setMessage(null);
    // The scope of a key is the user, the command and the proposal, so
    // approving and rejecting one proposal never share a key, and the same
    // decision sent again goes out under the key it had.
    const key = keyFor(
      { userId: user.id, command, rowId: proposal.id },
      payload,
    );
    const answer = await post(key);
    if (answer.kind === "executed") {
      setRejecting(false);
      await onRefresh();
      // The decision was carried out, so what waits has changed: the
      // counts beside the side links are asked again, once the list was.
      // A decision that was refused changed nothing, and asks for none.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    } else if (answer.kind === "unknown") {
      // Still busy, so nothing can be submitted while the email is fetched.
      await refreshAfterNoAnswer();
      // The decision may have been carried out: the counts are asked
      // again, as the email and the list were.
      queryClient.invalidateQueries({ queryKey: WAITING_KEY });
    } else {
      setMessage(refusalText(answer.status, answer.errorCode));
      // Whatever was refused, show the proposal as it is now.
      await onRefresh();
    }
    setBusy(false);
  }

  /** Stays blocked until the email has really been fetched again. */
  async function refreshAfterNoAnswer() {
    const refreshed = await onRefresh();
    setMessage(refreshed ? UNKNOWN : UNKNOWN_NOT_FETCHED);
    setStale(!refreshed);
  }

  async function refreshAgain() {
    setBusy(true);
    await refreshAfterNoAnswer();
    setBusy(false);
  }

  function approveProposal() {
    const payload: ApprovePayload = { proposal_id: proposal.id };
    return send("approve_proposal", payload, (key) =>
      postApproval(key, payload),
    );
  }

  function reject(event: FormEvent) {
    event.preventDefault();
    // The reason is optional: left empty, none is sent.
    const given = reason.trim();
    const payload: RejectPayload =
      given === ""
        ? { proposal_id: proposal.id }
        : { proposal_id: proposal.id, reason: given };
    return send("reject_proposal", payload, (key) =>
      postRejection(key, payload),
    );
  }

  return (
    <div className="decision">
      {rejecting ? (
        <form className="row-form" onSubmit={reject}>
          <label>
            Reason
            <input
              type="text"
              maxLength={2000}
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            />
          </label>
          <button type="submit" disabled={blocked}>
            Record rejection
          </button>
          <button
            type="button"
            className="quiet"
            disabled={blocked}
            onClick={() => {
              setMessage(null);
              setRejecting(false);
            }}
          >
            Cancel
          </button>
        </form>
      ) : (
        <>
          {approve && (
            <button
              type="button"
              className="primary"
              disabled={blocked}
              onClick={approveProposal}
            >
              Approve
            </button>
          )}
          <button
            type="button"
            className="quiet"
            disabled={blocked}
            onClick={() => {
              setMessage(null);
              setRejecting(true);
            }}
          >
            Reject
          </button>
        </>
      )}
      {message !== null && (
        <p className="error decision-message" role="alert">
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

function ProposalFields({
  proposal,
  wrong,
}: {
  proposal: Proposal;
  /** Whether a person found this answer wrong. Its fields then stand with no
   * tick beside them. */
  wrong: boolean;
}) {
  return (
    <dl className={wrong ? "coding check-wrong" : "coding"}>
      <dt>Association</dt>
      <dd>{proposal.association.name}</dd>
      <dt>Vendor</dt>
      <dd>{proposal.vendor.name}</dd>
      <dt>Account</dt>
      <dd>{accountLine(proposal.account, proposal.fund.name)}</dd>
      <dt>Invoice number</dt>
      <dd>{proposal.invoice_number}</dd>
      <dt>Invoice date</dt>
      <dd>{dayInWords(proposal.invoice_date)}</dd>
      <dt>Amount</dt>
      <dd>{formatCents(proposal.amount_cents)}</dd>
      <dt>Description</dt>
      <dd>{proposal.description}</dd>
      <dt>Proposed by</dt>
      <dd>{proposal.proposed_by.name}</dd>
    </dl>
  );
}

type DetailProps = {
  emailId: string;
  user: StaffUser | null;
  /** Whether the form that records the email's bill by hand is open, in
   * the place of the list. */
  recording: boolean;
  onRecording: (open: boolean) => void;
  /** Told whether the card of the email's check stands beside it, in the
   * place of the list. */
  onChecking: (open: boolean) => void;
  /** The address of the list, or of one email beside it, with the list's
   * filter kept. */
  pathOf: (id: string | undefined) => string;
  /** Called when a decision may have changed the email's status. */
  onChanged: () => Promise<unknown>;
};

/** Whether text of the email is below the lower edge of its card, which has
 * a height of its own on a small window. The empty space under the text is
 * not text. */
function textIsBelow(card: HTMLElement | null): boolean {
  const body = card?.querySelector(".email-body");
  if (card === null || !body) {
    return false;
  }
  const under = Number.parseFloat(getComputedStyle(body).paddingBottom) || 0;
  return card.scrollHeight - card.clientHeight > under;
}

// Where the keyboard's place goes once the page is drawn again: the
// email's heading, the heading of its check, or one of the three buttons of
// the next step.
type Place = "heading" | "check" | "record" | "set-aside" | "finish";

/**
 * The open email: its pane, and beside it, while a person records its bill
 * by hand, the form in a card of its own.
 *
 * What the pane offers follows the email's status and the person's role
 * (docs/specs/i2-a-next-step-in-the-inbox.md, part 1):
 *
 * 1. new, or needing a person, with no bill recorded from it by hand:
 *    "Record the bill by hand" and "Set aside";
 * 2. to decide, with no bill recorded from it by hand: Approve and Reject;
 * 3. of any status, with a bill recorded from it by hand that it does not
 *    name yet: "Finish this email", and Reject where its proposal waits;
 * 4. finished by a person while the agent's proposal still waits: Reject;
 * 5. rejected, with no bill recorded from it by hand: "Record the bill by
 *    hand" alone, also where a check said that there is no bill;
 * 6. every other email: nothing.
 *
 * An email that was picked for a check is first checked, and settled where
 * the two answers differ (docs/specs/a1-agent-track-record.md): until then
 * neither Approve nor Reject is offered.
 *
 * The server decides: this only chooses what is drawn.
 */
function EmailView({
  emailId,
  user,
  recording,
  onRecording,
  onChecking,
  pathOf,
  onChanged,
}: DetailProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  const checkHeading = useRef<HTMLHeadingElement>(null);
  const recordButton = useRef<HTMLButtonElement>(null);
  const setAsideButton = useRef<HTMLButtonElement>(null);
  const finishButton = useRef<HTMLButtonElement>(null);
  const [place, setPlace] = useState<Place | null>(null);
  // What the pane says after a form closed: that a bill is recorded and
  // not yet named, or that a result is not known.
  const [notice, setNotice] = useState<string | null>(null);
  // What the pane holds of a due day that was typed on the form and is
  // not on the bill (docs/specs/w1-when-it-is-due.md): a line of its own
  // under the email's head, with its own way to try again. It stands
  // while the page stays on that email, and is kept nowhere else.
  const [dueLine, setDueLine] = useState<DueLine | null>(null);
  // Whether the due day's request, and whether the request of "Finish
  // this email", is on its way: while either is, both buttons are
  // disabled.
  const [dueBusy, setDueBusy] = useState(false);
  const [finishBusy, setFinishBusy] = useState(false);
  // The pane's card stays as it is when the address names another email,
  // and what was said of the email before it goes: each part of the next
  // step below is keyed by the email, and keeps no other email's state.
  const [shownFor, setShownFor] = useState(emailId);
  if (shownFor !== emailId) {
    setShownFor(emailId);
    setPlace(null);
    setNotice(null);
    setDueLine(null);
  }

  // The keyboard's place moves once the page is drawn with what it then
  // holds. A button that is not there gives its place to the heading,
  // which takes it without being a stop of the Tab key.
  useEffect(() => {
    if (place === null) {
      return;
    }
    const wanted = {
      heading,
      check: checkHeading,
      record: recordButton,
      "set-aside": setAsideButton,
      finish: finishButton,
    }[place].current;
    (wanted ?? heading.current)?.focus();
    setPlace(null);
  }, [place]);

  const email = useQuery({
    queryKey: ["invoice-email", emailId],
    queryFn: async (): Promise<EmailDetail | null> => {
      const { data, response } = await api.GET(
        "/api/invoice-emails/{email_id}",
        { params: { path: { email_id: emailId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // Not a failed read: the id names no email of the company.
        return null;
      }
      throw new Error(`GET invoice email answered ${response.status}`);
    },
  });

  /** Fetch the email again, and the list; resolves to the email as it then
   * is, null for an id that names none, or undefined when the reading
   * failed. */
  async function refresh(): Promise<EmailDetail | null | undefined> {
    const result = await email.refetch();
    await onChanged();
    return result.isError ? undefined : result.data;
  }

  /** The same, for a decision: resolves to whether the email was fetched. */
  async function refreshed(): Promise<boolean> {
    return (await refresh()) !== undefined;
  }

  /** The form that records the bill has closed. */
  function closed(how: Closed, text?: string, due?: DueLine) {
    onRecording(false);
    setNotice(text ?? null);
    // A due day that was typed and is not on the bill says so in a line
    // of its own, whatever the email's own command came to.
    setDueLine(due ?? null);
    // Cancel brings "Record the bill by hand" back, and the keyboard's
    // place with it. Once the bill is recorded that button is gone: the
    // place goes to the email's heading, or to "Finish this email" where
    // that then stands.
    setPlace(
      how === "cancelled"
        ? "record"
        : how === "recorded"
          ? "heading"
          : "finish",
    );
  }

  /** A command of the next step has ended, and the email was asked again. */
  function done() {
    setNotice(null);
    setPlace("heading");
  }

  const shown = email.data;
  // The person who may act on the email, or null for a reader who may not.
  const may = user !== null && MAY_DECIDE.includes(user.role) ? user : null;
  const work = useCheckWork({
    emailId,
    rulingKey: shown?.check?.ruling_key ?? null,
    user: may,
    onRefresh: refresh,
    onMoved: () => setPlace("check"),
    onRecord: () => {
      setNotice(null);
      onRecording(true);
    },
  });
  // The card of the check, beside the email and in the place of the list.
  const checking =
    !recording &&
    shown !== undefined &&
    shown !== null &&
    may !== null &&
    hasCheckCard(shown, work);
  // Told before the page is painted, so that the list and the card are
  // never seen side by side.
  useLayoutEffect(() => {
    onChecking(checking);
    return () => onChecking(false);
  }, [checking, onChecking]);

  // Whether some of the email's text is below the edge of its card. It is
  // measured each time the pane is drawn, and when the window changes.
  const card = useRef<HTMLDivElement>(null);
  const [longer, setLonger] = useState(false);
  useLayoutEffect(() => {
    const measure = () => setLonger(checking && textIsBelow(card.current));
    measure();
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  });

  return (
    <>
      {/* Beside a check the pane scrolls by itself on a small window, so it
          can be reached and moved with the keyboard, and has a name. */}
      <div
        ref={card}
        className="inbox-detail"
        {...(checking
          ? { role: "region", "aria-label": "The email", tabIndex: 0 }
          : {})}
      >
        {/* The pane begins with the way back to the list. Its paragraph
            stands in a head of its own, so that it is none of the pane's
            own paragraphs, which say what became of the thing. */}
        <div className="pane-head">
          <p className="pane-close">
            <Link to={pathOf(undefined)}>Close</Link>
          </p>
        </div>
        {pane()}
      </div>
      {longer && (
        <p className="email-longer">
          The email is longer than this box. Scroll inside it to read the rest.
        </p>
      )}
      {/* The form takes the list's place, in a second card beside the
          email, so that each field is checked by looking across. */}
      {recording && shown !== undefined && shown !== null && may !== null && (
        <div className="inbox-record">
          <RecordForm
            key={shown.id}
            email={shown}
            start={startValues(shown)}
            user={may}
            pathOf={pathOf}
            onRefresh={refresh}
            onClose={closed}
          />
        </div>
      )}
      {/* The check takes it too: the two answers and the email's own text
          are read side by side. */}
      {checking && (
        <div className="inbox-check">
          <CheckCard
            key={shown.id}
            email={shown}
            user={may}
            work={work}
            heading={checkHeading}
          />
        </div>
      )}
    </>
  );

  function pane() {
    if (email.isPending) {
      return <p className="status">Loading the email…</p>;
    }
    if (shown === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the email.{" "}
          <button type="button" onClick={() => email.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    if (shown === null) {
      return <p className="status">No such email.</p>;
    }
    const coding = shown.coding;
    // Nothing of what the agent wrote is drawn before the check, even where
    // the server sent it.
    const proposal = shown.to_check ? null : (coding?.proposal ?? null);
    // While the two answers wait to be settled they stand in the table, and
    // the agent's answer is not drawn a second time.
    const codingShown = !shown.to_check && !checking;
    const handled = shown.handling;
    // A bill a person recorded from this email, which the email does not
    // name yet: it comes before everything under it, whatever the status.
    const unnamed = handled === null ? shown.unlinked_bill : null;
    const pending = proposal !== null && proposal.status === "pending";
    // The email waits for a person, and no bill was recorded from it.
    const waits =
      handled === null &&
      unnamed === null &&
      (shown.status === "new" || shown.status === "needs_person");

    return (
      <>
        <h2 ref={heading} tabIndex={-1}>
          {shown.subject === "" ? "(no subject)" : shown.subject}
        </h2>
        <dl className="email-head">
          <dt>From</dt>
          <dd>{shown.from_address}</dd>
          <dt>Received</dt>
          <dd>{dayInWords(shown.received_date)}</dd>
          <dt>Status</dt>
          <dd className={pillClass(EMAIL[shown.status])}>
            {EMAIL[shown.status].text}
          </dd>
          {shown.to_check && (
            <>
              <dt>Check</dt>
              <dd className={pillClass(INVOICE_CHECK.to_check)}>
                {INVOICE_CHECK.to_check.text}
              </dd>
            </>
          )}
        </dl>
        {/* The due day's own line, under the head: it says its own
            failure and has its own button, and waits for nothing the
            email's command came to. */}
        {dueLine !== null && (
          <DueDayLine
            key={`due:${shown.id}`}
            line={dueLine}
            user={may}
            held={finishBusy}
            onBusy={setDueBusy}
            onLine={setDueLine}
          />
        )}
        <OpenMarks
          key={`marks:${shown.id}`}
          email={shown}
          user={may}
          pathOf={pathOf}
          onRefresh={refresh}
          onDone={done}
        />
        {/* The body is text and is shown as text: React escapes it, and
            nothing here ever sets HTML. */}
        <pre className="email-body">{shown.body}</pre>
        {handled !== null && (
          <Handled handling={handled} unlinked={shown.unlinked_bill} />
        )}
        <CheckResult
          email={shown}
          may={may}
          user={user}
          work={work}
          heading={checkHeading}
        />
        <Mistake
          key={`mistake:${shown.id}`}
          email={shown}
          may={may}
          work={work}
        />
        {/* What the check came to is said in its card while that stands. */}
        {!checking && <CheckSaid work={work} />}
        {codingShown && <h3>Coding</h3>}
        {codingShown && coding === null && (
          <p className="status">
            {handled === null
              ? "Not coded yet."
              : "The agent did not code this email."}
          </p>
        )}
        {codingShown &&
          coding !== null &&
          proposal === null &&
          (handled === null ? (
            <p className="needs-person">
              {EMAIL.needs_person.text}:{" "}
              {coding.reason ?? "no reason was recorded"}
            </p>
          ) : (
            // A person finished the email: the agent's reason is told
            // quietly, and no longer as something that waits.
            <p className="status">
              The agent could not code this email:{" "}
              {coding.reason ?? "no reason was recorded"}
            </p>
          ))}
        {codingShown && proposal !== null && (
          <ProposalFields
            proposal={proposal}
            wrong={foundWrong(shown) || shown.mistake !== null}
          />
        )}
        {/* Where a check found the agent's answer wrong, the proposal can
            only be rejected, and the part of the check offers that. */}
        {may !== null && codingShown && pending && !foundWrong(shown) && (
          <>
            {handled !== null && (
              <p className="status">
                A person finished this email. The agent's proposal can be
                rejected.
              </p>
            )}
            {unnamed !== null && (
              <p className="status">
                A bill was already recorded from this email by hand. The agent's
                proposal can be rejected.
              </p>
            )}
            {/* A proposal keeps its own state: another email's is not
                carried over. Approve is offered only on an email that is
                to decide and from which no bill was recorded by hand. */}
            <Decision
              key={proposal.id}
              proposal={proposal}
              user={may}
              approve={
                shown.status === "proposed" && shown.unlinked_bill === null
              }
              onRefresh={refreshed}
            />
          </>
        )}
        {unnamed !== null && (
          <Unnamed
            key={`unnamed:${shown.id}`}
            email={shown}
            bill={unnamed}
            user={may}
            button={finishButton}
            onRefresh={refresh}
            onDone={done}
            held={dueBusy}
            onBusy={setFinishBusy}
          />
        )}
        {(waits || recordsAfterRejection(shown)) &&
          may !== null &&
          !recording &&
          !checking && (
            <Waiting
              key={`waiting:${shown.id}`}
              email={shown}
              user={may}
              recordButton={recordButton}
              setAsideButton={setAsideButton}
              onRecord={() => {
                setNotice(null);
                onRecording(true);
              }}
              onRefresh={refresh}
              onDone={done}
              onCancelled={() => setPlace("set-aside")}
              maySetAside={waits}
            />
          )}
        {notice !== null && (
          <p className="error" role="alert">
            {notice}
          </p>
        )}
      </>
    );
  }
}

export function InvoiceInbox() {
  // The open email is the one the address names: the page keeps none in
  // its memory, and opens none unasked.
  const { emailId } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const session = useSession();
  const queryClient = useQueryClient();
  // The email whose bill a person is recording by hand, or none. The open
  // form is the page's and not the address's: a page that is loaded again
  // shows the email with no form, and once the address names another
  // email, or none, the form is closed.
  const [recordingFor, setRecordingFor] = useState<string | null>(null);
  if (recordingFor !== null && recordingFor !== emailId) {
    setRecordingFor(null);
  }
  const recording = recordingFor !== null && recordingFor === emailId;
  // Whether the check of the open email stands beside it.
  const [checking, setChecking] = useState(false);
  const filter = filterOf(searchParams.get("status"));
  // What the list is asked with: `waiting` for the emails that are not
  // finished, a state's stored value, and no status for every email.
  const status = filter === "all" ? undefined : filter;

  const emails = useInfiniteQuery({
    queryKey: ["invoice-emails", filter],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<EmailPage> => {
      const { data, response } = await api.GET("/api/invoice-emails", {
        params: { query: { status, limit: PAGE_SIZE, cursor: pageParam } },
      });
      if (!data) {
        throw new Error(`GET invoice emails answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  /** The address of the list, or of one email beside it, with the filter
   * of the address kept unless another is given. */
  function pathOf(
    id: string | undefined,
    search: string = searchParams.toString(),
  ): string {
    const path = id === undefined ? "/invoices" : `/invoices/${id}`;
    return `${path}${search === "" ? "" : `?${search}`}`;
  }

  return (
    <section>
      <h1>Invoice inbox</h1>
      <InboxTabs />
      <div className="filters">
        <label>
          Status
          <select
            value={filter === "waiting" ? "" : filter}
            onChange={(event) =>
              // The address changes and the open email stays.
              setSearchParams(
                event.target.value === "" ? {} : { status: event.target.value },
              )
            }
          >
            {FILTERS.map((option) => (
              <option key={option} value={option === "waiting" ? "" : option}>
                {filterText(option)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="inbox">
        {/* While a person records a bill by hand, or checks one, the list
            gives way: the form stands in its place, beside the email. */}
        {!recording && !checking && <div className="inbox-list">{list()}</div>}
        {/* The pane stands only while the address names an email. In the
            page it follows the list; where the two stand one under the
            other, the style sheet puts it before the list. */}
        {emailId !== undefined && (
          <EmailView
            emailId={emailId}
            user={session.data ?? null}
            recording={recording}
            onRecording={(open) => setRecordingFor(open ? emailId : null)}
            onChecking={setChecking}
            pathOf={pathOf}
            onChanged={() =>
              queryClient.invalidateQueries({ queryKey: ["invoice-emails"] })
            }
          />
        )}
      </div>
    </section>
  );

  function list() {
    if (emails.isPending) {
      return <p className="status">Loading the inbox…</p>;
    }
    if (emails.data === undefined) {
      return (
        <p className="error" role="alert">
          Could not load the inbox.{" "}
          <button type="button" onClick={() => emails.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const rows = emails.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      if (filter !== "waiting") {
        return <p className="status">No emails to show.</p>;
      }
      // Nothing waits: the finished emails are behind the choice. The link
      // leads to the same address with every email asked for.
      return (
        <p className="status">
          No email waits.{" "}
          <Link to={pathOf(emailId, "status=all")}>Show all emails</Link>
        </p>
      );
    }
    return (
      <>
        <table className="emails">
          <thead>
            <tr>
              <th scope="col">Received</th>
              <th scope="col">From</th>
              <th scope="col">Subject</th>
              <th scope="col">Association</th>
              <th scope="col">Vendor</th>
              <th scope="col" className="number">
                Amount
              </th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((email) => (
              <tr
                key={email.id}
                className={email.id === emailId ? "chosen" : undefined}
              >
                <td>{dayInWords(email.received_date)}</td>
                <td>{email.from_address}</td>
                <td>
                  {/* Opening an email is a step of the browser's history:
                      its address, with the list's filter kept. */}
                  <Link
                    className="row-link"
                    to={pathOf(email.id)}
                    aria-current={email.id === emailId ? "page" : undefined}
                  >
                    {email.subject === "" ? "(no subject)" : email.subject}
                  </Link>
                  {/* Why the email needs a person: the stored text, as
                      text, in an element of its own. The pill at the
                      row's end says "Needs a person", so the row writes
                      nothing before the reason. */}
                  {email.reason !== null && (
                    <p className="row-reason">{email.reason}</p>
                  )}
                  {/* Each possible duplicate, in a block of its own under
                      the subject and the reason: the list is no wider for
                      it. */}
                  <RowMarks email={email} pathOf={pathOf} />
                </td>
                {/* What the agent found. A value the server does not hold
                    is an empty cell: nothing is made up for it. */}
                <td>{email.association?.name}</td>
                <td>{email.vendor?.name}</td>
                <td className="number">
                  {email.amount_cents === null
                    ? ""
                    : formatCents(email.amount_cents)}
                </td>
                <td>
                  <span className={pillClass(EMAIL[email.status])}>
                    {EMAIL[email.status].text}
                  </span>
                  {/* It was picked for a check: a person enters the bill
                      before seeing what the agent wrote. */}
                  {email.to_check && (
                    <>
                      {" "}
                      <span className={pillClass(INVOICE_CHECK.to_check)}>
                        {INVOICE_CHECK.to_check.text}
                      </span>
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {emails.hasNextPage && (
          <button
            type="button"
            className="load-more"
            disabled={emails.isFetchingNextPage}
            onClick={() => emails.fetchNextPage()}
          >
            Load more
          </button>
        )}
      </>
    );
  }
}

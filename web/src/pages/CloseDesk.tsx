// The close desk of an association (docs/specs/m4-5-1-close-desk.md): the
// month that is next to close, with what its close checks and what the
// bank's lines come to, and every preparation of the close agent, with the
// two things a person can do with one: approve its steps in order, with one
// press, or reject them.
//
// The page sends the commands itself and no new endpoint writes. The server
// decides: the page only chooses who is offered a button. Everything the
// server sends is text and is shown as text: React escapes it, and nothing
// here ever sets HTML.
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { useParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords } from "../dates";
import { keyFor } from "../idempotency";
import { formatCents } from "../money";
import { useSession } from "../session";
import { associationHeaderKey } from "../shell/AssociationHeader";
import { WAITING_KEY } from "../shell/waiting";
import { CLOSE_CONDITION, CLOSE_STEP, PREPARATION, pillClass } from "../states";
import { monthInWords } from "./packetText";

type Desk = components["schemas"]["CloseDeskOut"];
type Month = components["schemas"]["CloseMonthOut"];
type Condition = components["schemas"]["CloseConditionOut"];
type Account = components["schemas"]["CloseAccountOut"];
type Line = components["schemas"]["BankLineOut"];
type Preparation = components["schemas"]["ClosePreparationOut"];
type Step = components["schemas"]["CloseStepOut"];
type ApprovePayload = components["schemas"]["ApproveProposalPayload"];
type RejectPayload = components["schemas"]["RejectProposalPayload"];
type Role = StaffUser["role"];
type Readiness = Month["readiness"];

// The roles the ledger lets carry a step of a close out, and the roles the
// action layer lets reject a proposal.
const MAY_APPROVE: readonly Role[] = ["admin", "accountant"];
const MAY_REJECT: readonly Role[] = ["admin", "accountant", "manager"];

// One sentence for what a month is ready for. The four reasons a month
// needs a person for are also what a card that needs a person says.
const READINESS_TEXT: Record<Readiness, string> = {
  not_ended: "This month has not ended.",
  no_statement: "A bank statement of this month is not in.",
  prior_year_open: "The year before is not closed.",
  not_tied: "The books do not tie.",
  unplaced_line: "A line of a bank statement matches no rule.",
  out_of_balance: "The bank and the books would not agree.",
  ready:
    "Nothing is prepared yet. The agent prepares this month at its next run.",
};

// What a preparation has come to, where a step's proposal stands and
// whether a condition of the close holds have their words and their
// colours in `web/src/states.ts` (docs/specs/u3-one-set-of-words.md).

const KIND_TEXT: Record<Line["kind"], string> = {
  deposit: "Deposit",
  check: "Check",
  ach: "Bank transfer",
  transfer: "Transfer",
  fee: "Fee",
  interest: "Interest",
};

const CHANGED =
  "The books changed since this close was prepared. Reject it, and the next run prepares the month again.";
const WHO_APPROVES = "An accountant or an admin approves a close.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_KNOWN = "The result is not known.";
const NOT_REJECTED = "The steps could not be rejected";

/** The key the desk of an association is kept under. */
export function closeDeskKey(associationId: string): string[] {
  return ["close-desk", associationId];
}

/** Where the close desk of an association is shown. */
export function closeDeskPath(associationId: string): string {
  return `/associations/${associationId}/close`;
}

/** An amount of a summary: a zero is written out, not left empty. */
function summaryCents(cents: number): string {
  return cents === 0 ? "0.00" : formatCents(cents);
}

/** What a condition of the close says when it holds. */
function conditionText(condition: Condition): string {
  switch (condition.code) {
    case "earlier_period_open":
      return "No earlier month is open";
    case "prior_year_open":
      return "The year before is closed";
    case "not_tied":
      return "The books tie";
    case "not_reconciled":
      return `${condition.bank_account?.name ?? ""} is reconciled`;
  }
}

/** Whether a condition holds or stops the close, as the one table has it. */
function conditionState(condition: Condition) {
  return condition.holds ? CLOSE_CONDITION.holds : CLOSE_CONDITION.stops;
}

/** What a step does, in words. */
function stepText(step: Step): string {
  switch (step.command) {
    case "match_bank_statement":
      return "Match the statement by rule";
    case "record_bank_item":
      return step.line?.kind === "interest"
        ? "Record the interest"
        : "Record the fee";
    case "reconcile_bank_account":
      return "Reconcile the account";
    case "close_period":
      return "Close the month";
  }
}

/** The steps of a preparation whose proposal still waits, in order. */
function pendingSteps(preparation: Preparation): Step[] {
  return preparation.steps.filter((step) => step.status === "pending");
}

/** The proposals of a preparation's pending steps, as one text: two reads
 * of one card name the same steps exactly when these are equal. */
function pendingIds(preparation: Preparation): string {
  return pendingSteps(preparation)
    .map((step) => step.proposal_id)
    .join(" ");
}

/** How a command request ended. */
type Answer =
  | { kind: "executed" }
  | { kind: "refused"; status: number; errorCode: string | undefined }
  // No answer came, or one that says nothing of the command: it may or may
  // not have been carried out.
  | { kind: "unknown" };

/** The command's error code in an answer's body, if the body carries one. */
function errorCode(body: unknown): string | undefined {
  if (typeof body !== "object" || body === null || !("error_code" in body)) {
    return undefined;
  }
  const code = body.error_code;
  return typeof code === "string" && code !== "" ? code : undefined;
}

/** An answer that was not a success: a refusal, or nothing to go by. */
function notExecuted(status: number, body: unknown): Answer {
  const code = errorCode(body);
  // An answer of 500 or more with no code, such as a gateway's, says
  // nothing of what became of the command.
  return status >= 500 && code === undefined
    ? { kind: "unknown" }
    : { kind: "refused", status, errorCode: code };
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
    return data ? { kind: "executed" } : notExecuted(response.status, error);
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
    return data ? { kind: "executed" } : notExecuted(response.status, error);
  } catch {
    return { kind: "unknown" };
  }
}

/** What the page says of a step that was not carried out: the step and the
 * refusal's code, the role's sentence for a 403, or that the result is not
 * known when no answer came. */
function notApprovedText(step: Step, answer: Answer): string {
  if (answer.kind === "unknown") {
    return NOT_KNOWN;
  }
  if (answer.kind === "refused" && answer.status === 403) {
    return NOT_ALLOWED;
  }
  const code = answer.kind === "refused" ? answer.errorCode : undefined;
  return code === undefined
    ? `Step ${step.number} was not carried out.`
    : `Step ${step.number} was not carried out: ${code}`;
}

/** What the page says of a rejection that was not carried out. */
function notRejectedText(answer: Answer): string {
  if (answer.kind === "unknown") {
    return NOT_KNOWN;
  }
  if (answer.kind === "refused" && answer.status === 403) {
    return NOT_ALLOWED;
  }
  const code = answer.kind === "refused" ? answer.errorCode : undefined;
  return code === undefined ? `${NOT_REJECTED}.` : `${NOT_REJECTED}: ${code}`;
}

/** The lines of a statement that are to record, or that match no rule. */
function LinesTable({
  caption,
  lines,
  unplaced,
}: {
  caption: string;
  lines: Line[];
  /** Whether these are the lines no rule places, which are shown whole. */
  unplaced: boolean;
}) {
  return (
    <div className="table-card">
      <table className="bank-table">
        <caption>{caption}</caption>
        <thead>
          {unplaced ? (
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
          ) : (
            <tr>
              <th scope="col">Date</th>
              <th scope="col">Kind</th>
              <th scope="col">Description</th>
              <th scope="col" className="number">
                Amount
              </th>
            </tr>
          )}
        </thead>
        <tbody>
          {lines.map((line) =>
            unplaced ? (
              <tr key={line.line_no}>
                <td>{dayInWords(line.posted_date)}</td>
                <td>{KIND_TEXT[line.kind]}</td>
                <td>{line.reference}</td>
                <td>{line.description}</td>
                <td className="number">
                  {line.direction === "in"
                    ? formatCents(line.amount_cents)
                    : ""}
                </td>
                <td className="number">
                  {line.direction === "out"
                    ? formatCents(line.amount_cents)
                    : ""}
                </td>
              </tr>
            ) : (
              <tr key={line.line_no}>
                <td>{dayInWords(line.posted_date)}</td>
                <td>{KIND_TEXT[line.kind]}</td>
                <td>{line.description}</td>
                <td className="number">{formatCents(line.amount_cents)}</td>
              </tr>
            ),
          )}
        </tbody>
      </table>
    </div>
  );
}

/** One bank account of the month: the figures as the prepared steps will
 * leave them, how many of its statement's lines are in each place, and the
 * lines that are to record or that no rule places. */
function AccountView({ account }: { account: Account }) {
  const headingId = `close-account-${account.bank_account.id}`;
  const { statement, after } = account;
  return (
    <section className="close-account" aria-labelledby={headingId}>
      <h4 id={headingId}>{account.bank_account.name}</h4>
      {statement && after ? (
        <>
          <div className="reconciliation-summary">
            {/* These figures are not yet in the books: the heading says so. */}
            <h5 className="close-after">After the prepared steps</h5>
            <dl>
              <div>
                <dt>Statement closing balance</dt>
                <dd>{summaryCents(statement.closing_balance_cents)}</dd>
              </div>
              <div>
                <dt>Balance in the books</dt>
                <dd>{summaryCents(after.ledger_balance_cents)}</dd>
              </div>
              <div>
                <dt>Deposits in transit</dt>
                <dd>{summaryCents(after.deposits_in_transit_cents)}</dd>
              </div>
              <div>
                <dt>Outstanding payments</dt>
                <dd>{summaryCents(after.outstanding_payments_cents)}</dd>
              </div>
            </dl>
            {after.difference_cents === 0 ? (
              <p className="in-balance">In balance</p>
            ) : (
              <p className="error" role="alert">
                Out of balance by{" "}
                {formatCents(
                  after.difference_cents < 0
                    ? -after.difference_cents
                    : after.difference_cents,
                )}
              </p>
            )}
          </div>
          <dl className="close-lines">
            <div>
              <dt>Lines of the statement</dt>
              <dd>{statement.line_count}</dd>
            </div>
            <div>
              <dt>Matched</dt>
              <dd>{account.lines.matched}</dd>
            </div>
            <div>
              <dt>Match by rule</dt>
              <dd>{account.lines.by_rule}</dd>
            </div>
            <div>
              <dt>To record</dt>
              <dd>{account.lines.to_record}</dd>
            </div>
            <div>
              <dt>Match no rule</dt>
              <dd>{account.lines.unplaced}</dd>
            </div>
          </dl>
          {account.to_record.length > 0 && (
            <LinesTable
              caption="To record"
              lines={account.to_record}
              unplaced={false}
            />
          )}
          {account.unplaced.length > 0 && (
            <LinesTable
              caption="Lines that match no rule"
              lines={account.unplaced}
              unplaced
            />
          )}
        </>
      ) : (
        <p className="status">No statement for this month.</p>
      )}
    </section>
  );
}

/** The month that waits: its name in words, one sentence for what it is
 * ready for, what its close checks, and each bank account. */
function MonthView({
  month,
  /** Whether a preparation of this month waits or is out of date: the card
   * then says what there is to do, and the sentence is left out. */
  prepared,
}: {
  month: Month;
  prepared: boolean;
}) {
  return (
    <section className="close-month" aria-labelledby="close-month-heading">
      <h3 id="close-month-heading">{monthInWords(month.period.label)}</h3>
      {!prepared && (
        <p className="close-readiness">{READINESS_TEXT[month.readiness]}</p>
      )}
      <div className="table-card">
        <table className="close-checks">
          <caption>What the close checks</caption>
          <tbody>
            {month.conditions.map((condition) => (
              <tr key={`${condition.code} ${condition.bank_account?.id ?? ""}`}>
                <th scope="row" className="row-heading">
                  {conditionText(condition)}
                  {condition.code === "not_tied" &&
                    !condition.holds &&
                    condition.detail !== null && (
                      // The first problem of the books, as the close would
                      // refuse with it: text, shown as text.
                      <p className="close-detail">{condition.detail}</p>
                    )}
                </th>
                <td className="close-holds">
                  <span className={pillClass(conditionState(condition))}>
                    {conditionState(condition).text}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {month.accounts.map((account) => (
        <AccountView key={account.bank_account.id} account={account} />
      ))}
    </section>
  );
}

type CardProps = {
  preparation: Preparation;
  user: StaffUser | null;
  /** Reads the desk again; resolves to what it now holds, or null when the
   * read failed. */
  onRefresh: () => Promise<Desk | null>;
  /** Reads the desk again once the steps were sent, and has the header of
   * the association read again as well, and the count of what waits where
   * a step was carried out. */
  onApproved: (carried: boolean) => Promise<Desk | null>;
  /** Reads the desk again once steps of the card were rejected, and has
   * the count of what waits read again as well. */
  onRejected: () => Promise<Desk | null>;
};

/** One preparation: its month, its number, what it has come to, its steps,
 * and, while steps wait, what a person can do with them. */
function PreparationCard({
  preparation,
  user,
  onRefresh,
  onApproved,
  onRejected,
}: CardProps) {
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  // The step that is being approved, while "Approve and close" runs.
  const [running, setRunning] = useState<number | null>(null);
  // What the last command of this card said when it was not carried out.
  // It is kept here, so that it still shows once the desk is read again.
  const [message, setMessage] = useState<string | null>(null);

  const headingId = `close-preparation-${preparation.id}`;
  const state = preparation.state;
  const pending = pendingSteps(preparation);
  const role = user?.role;
  const mayApprove =
    state === "waiting" && role !== undefined && MAY_APPROVE.includes(role);
  const mayReject =
    pending.length > 0 && role !== undefined && MAY_REJECT.includes(role);

  // The scope of a key is the user, the command and the step's proposal,
  // so the same command sent again for a step goes out under the key it
  // had: a second press replays.
  function key(command: string, proposalId: string, payload: unknown): string {
    return keyFor(
      { userId: user?.id ?? "", command, rowId: proposalId },
      payload,
    );
  }

  async function approveAll() {
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    // The desk is read once more first. The steps are sent only if the
    // card is still waiting with the same pending steps: otherwise the
    // card is shown as it now is, and nothing is sent.
    const shown = pendingIds(preparation);
    const desk = await onRefresh();
    const now = desk?.preparations.find((one) => one.id === preparation.id);
    if (
      now === undefined ||
      now.state !== "waiting" ||
      pendingIds(now) !== shown
    ) {
      setBusy(false);
      return;
    }
    // In order, one at a time, stopping at the first that is not carried
    // out: each approval is a request and a transaction of its own.
    let carried = 0;
    for (const step of pendingSteps(now)) {
      setRunning(step.number);
      const payload: ApprovePayload = { proposal_id: step.proposal_id };
      const answer = await postApproval(
        key("approve_proposal", step.proposal_id, payload),
        payload,
      );
      if (answer.kind !== "executed") {
        setMessage(notApprovedText(step, answer));
        break;
      }
      carried += 1;
    }
    setRunning(null);
    // After the last step, or the one that was not carried out, the desk
    // is read again, and the header of the association with it; and where
    // a step was carried out, the count of what waits.
    await onApproved(carried > 0);
    setBusy(false);
  }

  async function reject(event: FormEvent) {
    event.preventDefault();
    if (busy) {
      return;
    }
    setBusy(true);
    setMessage(null);
    // The reason is optional: left empty, none is sent.
    const given = reason.trim();
    let done = true;
    let carried = 0;
    // The last step first, so that the close goes first.
    for (const step of [...pending].reverse()) {
      const payload: RejectPayload =
        given === ""
          ? { proposal_id: step.proposal_id }
          : { proposal_id: step.proposal_id, reason: given };
      const answer = await postRejection(
        key("reject_proposal", step.proposal_id, payload),
        payload,
      );
      if (answer.kind !== "executed") {
        setMessage(notRejectedText(answer));
        done = false;
        break;
      }
      carried += 1;
    }
    if (done) {
      setRejecting(false);
    }
    // The desk is read again, and where a step was rejected, the count of
    // what waits with it.
    await (carried > 0 ? onRejected() : onRefresh());
    setBusy(false);
  }

  function show(open: boolean) {
    setMessage(null);
    setRejecting(open);
  }

  return (
    <section className="close-preparation" aria-labelledby={headingId}>
      <div className="close-head">
        <h3 id={headingId}>
          {monthInWords(preparation.period.label)}, preparation{" "}
          {preparation.number}
        </h3>
        <span className={pillClass(PREPARATION[state])}>
          {PREPARATION[state].text}
        </span>
      </div>
      {preparation.outcome === "needs_person" &&
        preparation.reason !== null && (
          <p className="close-reason">{READINESS_TEXT[preparation.reason]}</p>
        )}
      {state === "changed" && <p className="close-reason">{CHANGED}</p>}
      {preparation.steps.length > 0 && (
        <div className="table-card">
          <table className="close-steps">
            <thead>
              <tr>
                <th scope="col">Step</th>
                <th scope="col">What it does</th>
                <th scope="col">Account</th>
                <th scope="col" className="number">
                  Amount
                </th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {preparation.steps.map((step) => (
                <tr key={step.proposal_id}>
                  <td className="close-step-number">{step.number}</td>
                  <td>{stepText(step)}</td>
                  <td>{step.bank_account?.name ?? ""}</td>
                  <td className="number">
                    {step.line ? formatCents(step.line.amount_cents) : ""}
                  </td>
                  <td>
                    <span className={pillClass(CLOSE_STEP[step.status])}>
                      {CLOSE_STEP[step.status].text}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {state === "waiting" && !mayApprove && (
        <p className="close-who">{WHO_APPROVES}</p>
      )}
      {(mayApprove || mayReject) && (
        <div className="close-ways">
          {running !== null && (
            <p className="close-running" role="status">
              Step {running} of {preparation.steps.length}
            </p>
          )}
          {rejecting ? (
            <form className="close-reject" onSubmit={reject}>
              <label>
                Reason
                <input
                  type="text"
                  maxLength={2000}
                  value={reason}
                  disabled={busy}
                  onChange={(event) => setReason(event.target.value)}
                />
              </label>
              <div className="close-buttons">
                <button type="submit" disabled={busy}>
                  Record rejection
                </button>
                <button
                  type="button"
                  className="quiet"
                  disabled={busy}
                  onClick={() => show(false)}
                >
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <div className="close-buttons">
              {mayApprove && (
                <button
                  type="button"
                  className="primary"
                  disabled={busy}
                  onClick={approveAll}
                >
                  Approve and close
                </button>
              )}
              {mayReject && (
                <button
                  type="button"
                  className="quiet"
                  disabled={busy}
                  onClick={() => show(true)}
                >
                  Reject
                </button>
              )}
            </div>
          )}
        </div>
      )}
      {message !== null && (
        <p className="error" role="alert">
          {message}
        </p>
      )}
    </section>
  );
}

export function CloseDesk() {
  const { associationId = "" } = useParams();
  const session = useSession();
  const queryClient = useQueryClient();

  const desk = useQuery({
    queryKey: closeDeskKey(associationId),
    queryFn: async (): Promise<Desk | null> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/close-desk",
        { params: { path: { association_id: associationId } } },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // Not an error: the association is not this company's, or has no
        // ledger.
        return null;
      }
      throw new Error(`GET close-desk answered ${response.status}`);
    },
  });

  /** Read the desk again; resolves to what it holds, or null when the read
   * failed or there is no such desk. */
  async function refresh(): Promise<Desk | null> {
    const result = await desk.refetch();
    return result.isError ? null : (result.data ?? null);
  }

  /** Steps of a card were carried out: what waits has changed, so the
   * count beside the side links is asked again
   * (docs/specs/u5-rows-that-name-the-thing.md). It is said once for the
   * steps of a card, and never for a run of which nothing was carried out. */
  function waitingChanged() {
    void queryClient.invalidateQueries({ queryKey: WAITING_KEY });
  }

  /** Read the desk again once the steps of a card were sent. A step may
   * have closed the month, so the header above the tabs, which says how
   * the books stand, reads again as well; and where a step was carried
   * out, so does the count of what waits. */
  async function refreshAfterApproval(carried: boolean): Promise<Desk | null> {
    void queryClient.invalidateQueries({
      queryKey: associationHeaderKey(associationId),
    });
    if (carried) {
      waitingChanged();
    }
    return refresh();
  }

  /** Read the desk again once steps of a card were rejected: they wait no
   * longer, so the count of what waits is asked again. */
  async function refreshAfterRejection(): Promise<Desk | null> {
    waitingChanged();
    return refresh();
  }

  // The page has no line of links and names no association: the tabs and
  // the side navigation have every link, and the header above the tabs has
  // the name (docs/specs/u1-the-association-in-view.md).
  return (
    <section className="close-desk">
      <h1>Close desk</h1>
      {content()}
    </section>
  );

  function content() {
    if (desk.data === null) {
      return <p className="status">This association has no ledger yet.</p>;
    }
    if (desk.isError) {
      return (
        <p className="error" role="alert">
          Could not load the close desk.{" "}
          <button
            type="button"
            disabled={desk.isFetching}
            onClick={() => desk.refetch()}
          >
            Try again
          </button>
        </p>
      );
    }
    if (desk.data === undefined) {
      return <p className="status">Loading the close desk…</p>;
    }
    const { month, preparations } = desk.data;
    // Whether a preparation of the month that waits still has something a
    // person can do with it here.
    const prepared =
      month !== null &&
      preparations.some(
        (one) =>
          one.period.label === month.period.label &&
          (one.state === "waiting" || one.state === "changed"),
      );
    return (
      <>
        {month === null ? (
          <p className="status">No month is open.</p>
        ) : (
          <MonthView month={month} prepared={prepared} />
        )}
        {preparations.length === 0 ? (
          <p className="status">Nothing was prepared yet.</p>
        ) : (
          preparations.map((preparation) => (
            // A card keeps its own state: another's is not carried over,
            // and it stays while the desk is read again.
            <PreparationCard
              key={preparation.id}
              preparation={preparation}
              user={session.data ?? null}
              onRefresh={refresh}
              onApproved={refreshAfterApproval}
              onRejected={refreshAfterRejection}
            />
          ))
        )}
      </>
    );
  }
}

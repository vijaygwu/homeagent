import {
  useInfiniteQuery,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { keyFor } from "../idempotency";
import { formatCents } from "../money";
import { useSession } from "../session";

type Email = components["schemas"]["InvoiceEmailOut"];
type EmailPage = components["schemas"]["InvoiceEmailPage"];
type EmailDetail = components["schemas"]["InvoiceEmailDetailOut"];
type Proposal = components["schemas"]["InvoiceProposalOut"];
type ApprovePayload = components["schemas"]["ApproveProposalPayload"];
type RejectPayload = components["schemas"]["RejectProposalPayload"];
type Status = Email["status"];
type Role = StaffUser["role"];

const PAGE_SIZE = 50;

// The words and the pill of a status. The agents' page shows a run's
// outcome with the same, so they are taken from here.
export const STATUS_TEXT: Record<Status, string> = {
  new: "New",
  proposed: "Proposed",
  needs_person: "Needs a person",
  approved: "Approved",
  rejected: "Rejected",
};
const STATUSES = Object.keys(STATUS_TEXT) as Status[];
// The colour of the pill a status is shown in.
export const STATUS_PILL: Record<Status, string> = {
  new: "pill blue",
  proposed: "pill blue",
  needs_person: "pill amber",
  approved: "pill green",
  rejected: "pill grey",
};

// The roles the server lets record an invoice, and so decide a proposal to
// record one. The server decides; this only chooses whether the buttons
// are shown.
const MAY_DECIDE: readonly Role[] = ["admin", "manager", "accountant"];

const UNKNOWN = "The result is not known. The email has been fetched again.";
const UNKNOWN_NOT_FETCHED =
  "The result is not known. The email could not be fetched again.";
const NOT_ALLOWED = "Your role cannot do this.";
const NOT_SAVED = "Could not save. Try again.";

// What a 409 says, by the command's error code.
const REFUSALS: Record<string, string> = {
  duplicate: "This vendor already has an invoice with that number.",
  no_period: "The books have no month for that date.",
  period_closed: "That month is closed.",
  vendor_inactive: "That vendor is inactive.",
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
  /** Fetches the email again; resolves to whether that worked. */
  onRefresh: () => Promise<boolean>;
};

/** Approve and Reject, for a pending proposal and a person who may decide. */
function Decision({ proposal, user, onRefresh }: DecisionProps) {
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
    } else if (answer.kind === "unknown") {
      // Still busy, so nothing can be submitted while the email is fetched.
      await refreshAfterNoAnswer();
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

  function approve() {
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
          <button
            type="button"
            className="primary"
            disabled={blocked}
            onClick={approve}
          >
            Approve
          </button>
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

/** An account as it is shown: its code, its name and its fund's name. */
export function accountLine(
  account: { code: string; name: string },
  fundName: string,
): string {
  return `${account.code} ${account.name} (${fundName})`;
}

function ProposalFields({ proposal }: { proposal: Proposal }) {
  return (
    <dl className="coding">
      <dt>Association</dt>
      <dd>{proposal.association.name}</dd>
      <dt>Vendor</dt>
      <dd>{proposal.vendor.name}</dd>
      <dt>Account</dt>
      <dd>{accountLine(proposal.account, proposal.fund.name)}</dd>
      <dt>Invoice number</dt>
      <dd>{proposal.invoice_number}</dd>
      <dt>Invoice date</dt>
      <dd>{proposal.invoice_date}</dd>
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
  /** Called when a decision may have changed the email's status. */
  onChanged: () => Promise<unknown>;
};

function EmailView({ emailId, user, onChanged }: DetailProps) {
  const email = useQuery({
    queryKey: ["invoice-email", emailId],
    queryFn: async (): Promise<EmailDetail> => {
      const { data, response } = await api.GET(
        "/api/invoice-emails/{email_id}",
        { params: { path: { email_id: emailId } } },
      );
      if (!data) {
        throw new Error(`GET invoice email answered ${response.status}`);
      }
      return data;
    },
  });

  /** Fetch the email again, and the list; resolves to whether the email
   * was fetched. */
  async function refresh(): Promise<boolean> {
    const result = await email.refetch();
    await onChanged();
    return !result.isError;
  }

  if (email.isPending) {
    return <p className="status">Loading the email…</p>;
  }
  if (email.data === undefined) {
    return (
      <p className="error" role="alert">
        Could not load the email.{" "}
        <button type="button" onClick={() => email.refetch()}>
          Try again
        </button>
      </p>
    );
  }
  const shown = email.data;
  const coding = shown.coding;
  const proposal = coding?.proposal ?? null;
  const mayDecide =
    user !== null &&
    proposal !== null &&
    proposal.status === "pending" &&
    MAY_DECIDE.includes(user.role);

  return (
    <>
      <h2>{shown.subject === "" ? "(no subject)" : shown.subject}</h2>
      <dl className="email-head">
        <dt>From</dt>
        <dd>{shown.from_address}</dd>
        <dt>Received</dt>
        <dd>{shown.received_date}</dd>
        <dt>Status</dt>
        <dd className={STATUS_PILL[shown.status]}>
          {STATUS_TEXT[shown.status]}
        </dd>
      </dl>
      {/* The body is text and is shown as text: React escapes it, and
          nothing here ever sets HTML. */}
      <pre className="email-body">{shown.body}</pre>
      <h3>Coding</h3>
      {coding === null && <p className="status">Not coded yet.</p>}
      {coding !== null && proposal === null && (
        <p className="needs-person">
          Needs a person: {coding.reason ?? "no reason was recorded"}
        </p>
      )}
      {proposal !== null && <ProposalFields proposal={proposal} />}
      {mayDecide && user !== null && proposal !== null && (
        // A proposal keeps its own state: another email's is not carried over.
        <Decision
          key={proposal.id}
          proposal={proposal}
          user={user}
          onRefresh={refresh}
        />
      )}
    </>
  );
}

function statusOf(value: string | null): Status | undefined {
  return STATUSES.find((status) => status === value);
}

export function InvoiceInbox() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [selected, setSelected] = useState<string | null>(null);
  const session = useSession();
  const queryClient = useQueryClient();
  const status = statusOf(searchParams.get("status"));

  const emails = useInfiniteQuery({
    queryKey: ["invoice-emails", status ?? "all"],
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

  return (
    <section>
      <h1>Invoice inbox</h1>
      <p className="page-links">
        <Link to="/associations">Associations</Link>
      </p>
      <div className="filters">
        <label>
          Status
          <select
            value={status ?? ""}
            onChange={(event) =>
              setSearchParams(
                event.target.value === "" ? {} : { status: event.target.value },
              )
            }
          >
            <option value="">All</option>
            {STATUSES.map((option) => (
              <option key={option} value={option}>
                {STATUS_TEXT[option]}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="inbox">
        <div className="inbox-list">{list()}</div>
        <div className="inbox-detail">
          {selected === null ? (
            <p className="status">Choose an email to see it here.</p>
          ) : (
            <EmailView
              key={selected}
              emailId={selected}
              user={session.data ?? null}
              onChanged={() =>
                queryClient.invalidateQueries({ queryKey: ["invoice-emails"] })
              }
            />
          )}
        </div>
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
      return <p className="status">No emails to show.</p>;
    }
    return (
      <>
        <table className="emails">
          <thead>
            <tr>
              <th scope="col">Received</th>
              <th scope="col">From</th>
              <th scope="col">Subject</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((email) => (
              <tr
                key={email.id}
                className={email.id === selected ? "chosen" : undefined}
              >
                <td>{email.received_date}</td>
                <td>{email.from_address}</td>
                <td>
                  <button
                    type="button"
                    className="link"
                    onClick={() => setSelected(email.id)}
                  >
                    {email.subject === "" ? "(no subject)" : email.subject}
                  </button>
                </td>
                <td>
                  <span className={STATUS_PILL[email.status]}>
                    {STATUS_TEXT[email.status]}
                  </span>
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

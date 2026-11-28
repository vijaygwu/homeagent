import { useInfiniteQuery } from "@tanstack/react-query";
import { type FormEvent, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api, type StaffUser } from "../api/client";
import type { components } from "../api/schema";
import { keyFor } from "../idempotency";
import { formatCents } from "../money";
import { useSession } from "../session";

type Bill = components["schemas"]["BillOut"];
type BillPage = components["schemas"]["BillPage"];
type ApprovePayload = components["schemas"]["ApproveVendorBillPayload"];
type PayPayload = components["schemas"]["PayVendorBillPayload"];
type Status = Bill["status"];
type Role = StaffUser["role"];
type Method = PayPayload["method"];

const PAGE_SIZE = 50;

const STATUS_TEXT: Record<Status, string> = {
  open: "Open",
  approved: "Approved",
  paid: "Paid",
};
const STATUSES = Object.keys(STATUS_TEXT) as Status[];
// The colour of the pill a status is shown in.
const STATUS_PILL: Record<Status, string> = {
  open: "pill blue",
  approved: "pill blue",
  paid: "pill green",
};
const FUND_TEXT: Record<Bill["fund"], string> = {
  operating: "Operating",
  reserve: "Reserve",
};

// The roles the server lets approve a bill and pay one. The server decides;
// these only choose which buttons a person is shown.
const MAY_APPROVE: readonly Role[] = ["admin", "manager", "accountant"];
const MAY_PAY: readonly Role[] = ["admin", "accountant"];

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

type RowProps = {
  bill: Bill;
  user: StaffUser | null;
  /** Fetches the list again; resolves to whether that worked. */
  onRefresh: () => Promise<boolean>;
};

function BillRow({ bill, user, onRefresh }: RowProps) {
  const [form, setForm] = useState<"approve" | "pay" | null>(null);
  const [approvedOn, setApprovedOn] = useState("");
  const [paidOn, setPaidOn] = useState("");
  const [method, setMethod] = useState<Method>("check");
  const [checkNumber, setCheckNumber] = useState("");
  const [reference, setReference] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A request ended with no answer and the list has not been fetched again
  // since. Until it has, nothing more is submitted for this row.
  const [stale, setStale] = useState(false);

  const mayApprove =
    user !== null && bill.status === "open" && MAY_APPROVE.includes(user.role);
  const mayPay =
    user !== null && bill.status === "approved" && MAY_PAY.includes(user.role);
  const blocked = busy || stale;

  async function send(
    command: string,
    payload: ApprovePayload | PayPayload,
    post: (key: string) => Promise<Answer>,
  ) {
    if (user === null || blocked) {
      return;
    }
    setBusy(true);
    setMessage(null);
    // The same form values sent again go out under the same key, so a
    // repeat of a submission that did succeed changes nothing.
    const key = keyFor({ userId: user.id, command, rowId: bill.id }, payload);
    const answer = await post(key);
    if (answer.kind === "executed") {
      setForm(null);
      await onRefresh();
    } else if (answer.kind === "unknown") {
      setStale(true);
      await refreshAfterNoAnswer();
    } else {
      const text = refusalText(answer.status, answer.errorCode);
      setMessage(text);
      if (text === CHANGED) {
        await onRefresh();
      }
    }
    setBusy(false);
  }

  /** The row stays blocked until the list has really been fetched again. */
  async function refreshAfterNoAnswer() {
    const refreshed = await onRefresh();
    setMessage(refreshed ? UNKNOWN : UNKNOWN_NOT_REFRESHED);
    setStale(!refreshed);
  }

  async function refreshAgain() {
    setBusy(true);
    await refreshAfterNoAnswer();
    setBusy(false);
  }

  function openForm(which: "approve" | "pay") {
    setMessage(null);
    setForm(which);
  }

  function closeForm() {
    setMessage(null);
    setForm(null);
  }

  function recordApproval(event: FormEvent) {
    event.preventDefault();
    // An empty date is left out, so that the database dates the approval.
    const payload: ApprovePayload =
      approvedOn === ""
        ? { bill_id: bill.id }
        : { bill_id: bill.id, approved_on: approvedOn };
    return send("approve_vendor_bill", payload, (key) =>
      postApproval(key, payload),
    );
  }

  function recordPayment(event: FormEvent) {
    event.preventDefault();
    // One payment covers the bill in full, by the method's own field.
    const paid = {
      bill_id: bill.id,
      paid_date: paidOn,
      amount_cents: bill.amount_cents,
    };
    const payload: PayPayload =
      method === "check"
        ? { ...paid, method, check_number: Number(checkNumber) }
        : { ...paid, method, reference: reference.trim() };
    return send("pay_vendor_bill", payload, (key) => postPayment(key, payload));
  }

  function action() {
    if (mayApprove && form === "approve") {
      return (
        <form className="row-form" onSubmit={recordApproval}>
          <label>
            Approved on
            <input
              type="date"
              value={approvedOn}
              onChange={(event) => setApprovedOn(event.target.value)}
            />
          </label>
          <button type="submit" disabled={blocked}>
            Record approval
          </button>
          <button
            type="button"
            className="quiet"
            disabled={blocked}
            onClick={closeForm}
          >
            Cancel
          </button>
        </form>
      );
    }
    if (mayPay && form === "pay") {
      return (
        <form className="row-form" onSubmit={recordPayment}>
          <label>
            Paid on
            <input
              type="date"
              required
              value={paidOn}
              onChange={(event) => setPaidOn(event.target.value)}
            />
          </label>
          <label>
            Method
            <select
              value={method}
              onChange={(event) => setMethod(event.target.value as Method)}
            >
              <option value="check">Check</option>
              <option value="ach">Bank transfer</option>
            </select>
          </label>
          {method === "check" ? (
            <label>
              Check number
              <input
                type="number"
                required
                min={1}
                max={999999999}
                step={1}
                value={checkNumber}
                onChange={(event) => setCheckNumber(event.target.value)}
              />
            </label>
          ) : (
            <label>
              Reference
              <input
                type="text"
                required
                maxLength={100}
                value={reference}
                onChange={(event) => setReference(event.target.value)}
              />
            </label>
          )}
          <button type="submit" disabled={blocked}>
            Record payment
          </button>
          <button
            type="button"
            className="quiet"
            disabled={blocked}
            onClick={closeForm}
          >
            Cancel
          </button>
        </form>
      );
    }
    if (mayApprove) {
      return (
        <button
          type="button"
          className="primary"
          disabled={blocked}
          onClick={() => openForm("approve")}
        >
          Approve
        </button>
      );
    }
    if (mayPay) {
      return (
        <button
          type="button"
          className="primary"
          disabled={blocked}
          onClick={() => openForm("pay")}
        >
          Pay
        </button>
      );
    }
    return null;
  }

  return (
    <tr>
      <td>{bill.invoice_date}</td>
      <td>
        <Link className="row-link" to={`/vendors/${bill.vendor.id}`}>
          {bill.vendor.name}
        </Link>
      </td>
      <td>{bill.invoice_number}</td>
      <td>{bill.description}</td>
      <td>{FUND_TEXT[bill.fund]}</td>
      <td className="number">{formatCents(bill.amount_cents)}</td>
      <td>
        <span className={STATUS_PILL[bill.status]}>
          {STATUS_TEXT[bill.status]}
        </span>
      </td>
      <td>
        {action()}
        {message !== null && (
          <p className="error" role="alert">
            {message}
            {stale && (
              <button type="button" disabled={busy} onClick={refreshAgain}>
                Refresh the list
              </button>
            )}
          </p>
        )}
      </td>
    </tr>
  );
}

function statusOf(value: string | null): Status | undefined {
  return STATUSES.find((status) => status === value);
}

export function Bills() {
  const { associationId = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const session = useSession();
  const status = statusOf(searchParams.get("status"));

  const bills = useInfiniteQuery({
    queryKey: ["bills", associationId, status ?? "all"],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<BillPage | null> => {
      const { data, response } = await api.GET(
        "/api/associations/{association_id}/bills",
        {
          params: {
            path: { association_id: associationId },
            query: { status, limit: PAGE_SIZE, cursor: pageParam },
          },
        },
      );
      if (data) {
        return data;
      }
      if (response.status === 404) {
        // Not an error: the association has no ledger.
        return null;
      }
      throw new Error(`GET bills answered ${response.status}`);
    },
    getNextPageParam: (lastPage) => lastPage?.next_cursor ?? undefined,
  });

  /** Fetch every loaded page again; resolves to whether that worked. */
  async function refresh(): Promise<boolean> {
    const result = await bills.refetch();
    return !result.isError;
  }

  return (
    <section>
      <h1>Bills</h1>
      <p className="page-links">
        <Link to="/associations">Associations</Link>
        {" · "}
        <Link to={`/associations/${associationId}/trial-balance`}>
          Trial balance
        </Link>
      </p>
      {content()}
    </section>
  );

  function content() {
    if (bills.isPending) {
      return <p className="status">Loading bills…</p>;
    }
    // A failed first load has nothing to show. A failed refresh keeps the
    // rows it had, with their open forms, and says so above them.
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
    if (bills.data.pages[0] === null) {
      return <p className="status">This association has no ledger yet.</p>;
    }
    const rows = bills.data.pages.flatMap((page) => page?.items ?? []);
    return (
      <>
        <div className="filters">
          <label>
            Status
            <select
              value={status ?? ""}
              onChange={(event) =>
                setSearchParams(
                  event.target.value === ""
                    ? {}
                    : { status: event.target.value },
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
                  <th scope="col">Invoice date</th>
                  <th scope="col">Vendor</th>
                  <th scope="col">Invoice number</th>
                  <th scope="col">Description</th>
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
                    user={session.data ?? null}
                    onRefresh={refresh}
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

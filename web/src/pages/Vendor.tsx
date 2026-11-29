// One vendor's page (docs/specs/m3-3-vendor-page.md): what the firm's
// associations were billed by the vendor, what they have paid, what is
// unpaid and how long payment takes, then the same by association and by
// month, and the vendor's bills in every association. The page reads and
// changes nothing. A bill's state is worded and coloured by
// `web/src/states.ts`, and a day and a month are written in words
// (docs/specs/u3-one-set-of-words.md).
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import { api } from "../api/client";
import type { components } from "../api/schema";
import { dayInWords, monthInWords } from "../dates";
import { formatCents } from "../money";
import { BILL, pillClass, UNPAID } from "../states";
import { amountText } from "./packetText";
import { activePill, activeText, tradeText } from "./Vendors";

type VendorDetail = components["schemas"]["VendorDetailOut"];
type Totals = components["schemas"]["VendorTotalsOut"];
type AssociationRow = components["schemas"]["VendorAssociationOut"];
type MonthRow = components["schemas"]["VendorMonthOut"];
type Bill = components["schemas"]["VendorBillOut"];
type BillPage = components["schemas"]["VendorBillPage"];
type Status = Bill["status"];

const PAGE_SIZE = 50;

// The states of a bill, in the table's order, and the words of a fund, as
// the bills page of an association shows them.
const STATUSES = Object.keys(BILL) as Status[];
const FUND_TEXT: Record<Bill["fund"], string> = {
  operating: "Operating",
  reserve: "Reserve",
};

/** What stands where there are no days to pay: no bill is paid yet. */
const NO_DAYS = "—";

function daysText(days: number | null): string {
  return days === null ? NO_DAYS : String(days);
}

/** "1 bill", and "0 bills" or "7 bills" for any other number. */
function billsText(count: number): string {
  return count === 1 ? "1 bill" : `${count} bills`;
}

/** Over how many paid bills the days to pay are an average. */
function averageText(paidCount: number): string {
  if (paidCount === 0) {
    return "no paid bill yet";
  }
  return paidCount === 1
    ? "average of 1 paid bill"
    : `average of ${paidCount} paid bills`;
}

function statusOf(value: string | null): Status | undefined {
  return STATUSES.find((status) => status === value);
}

/** The four figures of the vendor, each with a line of small text under it. */
function Figures({ totals }: { totals: Totals }) {
  return (
    <div className="vendor-figures">
      <dl>
        <div>
          <dt>Billed</dt>
          <dd>{amountText(totals.billed_cents)}</dd>
          <dd className="figure-note">{billsText(totals.bill_count)}</dd>
        </div>
        <div>
          <dt>Paid</dt>
          <dd>{amountText(totals.paid_cents)}</dd>
          <dd className="figure-note">{billsText(totals.paid_count)}</dd>
        </div>
        <div>
          <dt>{UNPAID}</dt>
          <dd>{amountText(totals.waiting_cents)}</dd>
          {/* Each count with its noun and what its bills wait for. */}
          <dd className="figure-note">
            {billsText(totals.open_count)} to approve,{" "}
            {billsText(totals.approved_count)} to pay
          </dd>
        </div>
        <div>
          <dt>Days to pay</dt>
          <dd>{daysText(totals.days_to_pay)}</dd>
          <dd className="figure-note">{averageText(totals.paid_count)}</dd>
        </div>
      </dl>
    </div>
  );
}

function ByAssociation({ rows }: { rows: AssociationRow[] }) {
  return (
    <div className="table-card">
      <table className="vendor-associations">
        <caption>By association</caption>
        <thead>
          <tr>
            <th scope="col">Association</th>
            <th scope="col" className="number">
              Bills
            </th>
            <th scope="col" className="number">
              Billed
            </th>
            <th scope="col" className="number">
              Paid
            </th>
            <th scope="col" className="number">
              {UNPAID}
            </th>
            <th scope="col" className="number">
              Days to pay
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.association.id}>
              <td>
                <Link
                  className="row-link"
                  to={`/associations/${row.association.id}/bills`}
                >
                  {row.association.name}
                </Link>
              </td>
              <td className="number">{row.bill_count}</td>
              <td className="number">{formatCents(row.billed_cents)}</td>
              <td className="number">{formatCents(row.paid_cents)}</td>
              <td className="number">{formatCents(row.waiting_cents)}</td>
              <td className="number">{daysText(row.days_to_pay)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ByMonth({ rows }: { rows: MonthRow[] }) {
  return (
    <div className="table-card">
      <table className="vendor-months">
        <caption>By month</caption>
        <thead>
          <tr>
            <th scope="col">Month</th>
            <th scope="col" className="number">
              Billed
            </th>
            <th scope="col" className="number">
              Paid
            </th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.month}>
              <td>{monthInWords(row.month)}</td>
              <td className="number">{formatCents(row.billed_cents)}</td>
              <td className="number">{formatCents(row.paid_cents)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/**
 * The vendor's bills in every association, with a filter by state that is
 * kept in the address. The table asks for itself, apart from the vendor:
 * at every change of the filter and at "Load more".
 */
function VendorBills({ vendorId }: { vendorId: string }) {
  const [searchParams, setSearchParams] = useSearchParams();
  const status = statusOf(searchParams.get("status"));

  const bills = useInfiniteQuery({
    // The filter is part of the key, so changing it fetches afresh.
    queryKey: ["vendor-bills", vendorId, status ?? "all"],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<BillPage> => {
      const { data, response } = await api.GET(
        "/api/vendors/{vendor_id}/bills",
        {
          params: {
            path: { vendor_id: vendorId },
            query: { status, limit: PAGE_SIZE, cursor: pageParam },
          },
        },
      );
      if (!data) {
        throw new Error(`GET vendor bills answered ${response.status}`);
      }
      return data;
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
  });

  return (
    <>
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
                {BILL[option].text}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="table-card">
        <h2 className="vendor-heading" id="vendor-bills-heading">
          Bills
        </h2>
        {content()}
      </div>
      {bills.hasNextPage && !bills.isError && (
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

  function content() {
    if (bills.isPending) {
      return <p className="status">Loading bills…</p>;
    }
    if (bills.isError) {
      return (
        <p className="error" role="alert">
          Could not load the bills.{" "}
          <button type="button" onClick={() => bills.refetch()}>
            Try again
          </button>
        </p>
      );
    }
    const rows = bills.data.pages.flatMap((page) => page.items);
    if (rows.length === 0) {
      return <p className="status">No bills to show.</p>;
    }
    return (
      <table className="vendor-bills" aria-labelledby="vendor-bills-heading">
        <thead>
          <tr>
            <th scope="col">Invoice date</th>
            <th scope="col">Association</th>
            <th scope="col">Invoice number</th>
            <th scope="col">Description</th>
            <th scope="col">Fund</th>
            <th scope="col" className="number">
              Amount
            </th>
            <th scope="col">Status</th>
            <th scope="col">Approved</th>
            <th scope="col">Paid</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((bill) => (
            <tr key={bill.id}>
              <td>{dayInWords(bill.invoice_date)}</td>
              <td>{bill.association.name}</td>
              <td>{bill.invoice_number}</td>
              <td>{bill.description}</td>
              <td>{FUND_TEXT[bill.fund]}</td>
              <td className="number">{formatCents(bill.amount_cents)}</td>
              <td>
                <span className={pillClass(BILL[bill.status])}>
                  {BILL[bill.status].text}
                </span>
              </td>
              {/* A bill with no approval or no payment has an empty cell. */}
              <td>{dayInWords(bill.approved_on ?? "")}</td>
              <td>{dayInWords(bill.paid_date ?? "")}</td>
            </tr>
          ))}
        </tbody>
      </table>
    );
  }
}

export function Vendor() {
  const { vendorId = "" } = useParams();

  const vendor = useQuery({
    queryKey: ["vendor", vendorId],
    queryFn: async (): Promise<VendorDetail | null> => {
      const { data, response } = await api.GET("/api/vendors/{vendor_id}", {
        params: { path: { vendor_id: vendorId } },
      });
      if (data) {
        return data;
      }
      if (response.status === 404 || response.status === 422) {
        // Not a failure: no vendor of the company has that id, or the
        // address holds no id at all.
        return null;
      }
      throw new Error(`GET vendor answered ${response.status}`);
    },
  });

  const links = (
    <p className="page-links">
      <Link to="/vendors">Vendors</Link>
    </p>
  );

  /** The page while there is no vendor to show: its heading, its link,
   * and what is the matter. */
  function without(status: ReactNode) {
    return (
      <section>
        <h1>Vendor</h1>
        {links}
        {status}
      </section>
    );
  }

  if (vendor.isPending) {
    return without(<p className="status">Loading vendor…</p>);
  }
  if (vendor.isError) {
    return without(
      <p className="error" role="alert">
        Could not load the vendor.{" "}
        <button type="button" onClick={() => vendor.refetch()}>
          Try again
        </button>
      </p>,
    );
  }
  const data = vendor.data;
  if (data === null) {
    return without(<p className="status">This vendor was not found.</p>);
  }
  // The trade, then the email and the phone where the vendor has them.
  const line = [tradeText(data.trade), data.email, data.phone]
    .filter((part) => part !== null && part !== "")
    .join(" · ");
  return (
    <section>
      {/* Text, as the server sent it: never set as HTML. */}
      <h1>{data.name}</h1>
      {links}
      <p className="vendor-line">{line}</p>
      <p className={`vendor-status ${activePill(data.is_active)}`}>
        {activeText(data.is_active)}
      </p>
      <Figures totals={data.totals} />
      {data.totals.bill_count === 0 ? (
        <p className="status">No bills yet.</p>
      ) : (
        <>
          <ByAssociation rows={data.by_association} />
          <ByMonth rows={data.by_month} />
          <VendorBills vendorId={data.id} />
        </>
      )}
    </section>
  );
}

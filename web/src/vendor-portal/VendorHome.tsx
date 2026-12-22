import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link, useSearchParams } from "react-router";
import { dayInWords } from "../dates";
import { amountText, methodText } from "../pages/packetText";
import { NOT_PAID, pillClass, type State, VENDOR_INVOICE } from "../states";
import {
  type VendorInvoice,
  type VendorInvoicePage,
  type VendorMe,
  type VendorPayment,
  type VendorSummary,
  vendorApi,
} from "./client";
import { VENDOR_DATA_KEY } from "./session";
import { FAILED, LOADING } from "./texts";
import { type SignOut, VendorHeader } from "./VendorHeader";

const PAGE_SIZE = 50;

// The address of the page: the index of the vendor's portal.
const HOME = "/vendor-portal";

/** Thrown by a query whose request answered 401: the session is gone. */
export class SignedOut extends Error {}

/** When a request of the page answered 401, tell the app, which leads to
 * the vendor portal's own sign-in page. */
export function useLeaveWhenSignedOut(
  error: Error | null,
  onSignedOut: () => void,
) {
  const signedOut = error instanceof SignedOut;
  useEffect(() => {
    if (signedOut) {
      onSignedOut();
    }
  }, [signedOut, onSignedOut]);
}

// What the list shows. With no `?show=` in the address it shows the
// invoices that are not paid yet; `paid` shows those that are, and `all`
// every invoice. The words of the first are no state's: they stand for two
// states, and the table of states holds them for the page.
type Show = "waiting" | "paid" | "all";
const SHOWS: readonly Show[] = ["waiting", "paid", "all"];
const SHOW_TEXT: Record<Show, string> = {
  waiting: NOT_PAID,
  paid: VENDOR_INVOICE.paid.text,
  all: "All",
};
// What the reading is asked under each choice: the bills that wait, the
// bills that are paid, and no status at all for every bill.
const STATUS_OF: Record<Show, "waiting" | "paid" | undefined> = {
  waiting: "waiting",
  paid: "paid",
  all: undefined,
};

/** The choice an address names: the first where it names none, or
 * something that is no choice. */
function showOf(value: string | null): Show {
  return value === "paid" || value === "all" ? value : "waiting";
}

/** The address of a choice: the first has no parameter. */
function pathOf(show: Show): string {
  return show === "waiting" ? HOME : `${HOME}?show=${show}`;
}

// What the table says in the place of its rows: for a vendor with no
// invoice at all, and under a choice that holds none.
const NO_INVOICE = "No invoice is on record.";
export const NONE_HERE = "No invoice here.";

/** "1 invoice", and "0 invoices" or "3 invoices" for any other number. */
function invoicesText(count: number): string {
  return count === 1 ? "1 invoice" : `${count} invoices`;
}

/** How long the paid invoices took, in one sentence: the server's own
 * number of days, which the page neither works out nor rounds. */
function daysSentence(days: number): string {
  const text = days === 1 ? "1 day" : `${days} days`;
  return `Paid ${text} after the invoice's day, on average.`;
}

/** How an invoice was paid: a check with its number, or a bank transfer
 * with its reference. Each is read by the payment's own way, so a transfer
 * never shows a check's number; one that holds none is the way alone. */
function howPaid(payment: VendorPayment): string {
  const how = methodText(payment.method);
  const detail =
    payment.method === "check" ? payment.check_number : payment.reference;
  return detail === null || detail === "" ? how : `${how} ${detail}`;
}

/** The state of an invoice, as a pill shows it: the table's for the three
 * the server sends. A state the table does not hold is shown as it came,
 * as text, on the quiet pill. */
function stateOf(status: string): State {
  return Object.hasOwn(VENDOR_INVOICE, status)
    ? VENDOR_INVOICE[status as VendorInvoice["status"]]
    : { text: status, colour: "grey" };
}

/**
 * The three figures of the vendor, whatever the list shows: for each state
 * the count of its invoices with its noun, what they come to, and under
 * the first two what those invoices wait for.
 */
function Figures({ summary }: { summary: VendorSummary }) {
  const figures: [State, VendorSummary["received"], string | null][] = [
    [VENDOR_INVOICE.received, summary.received, "waiting for approval"],
    [VENDOR_INVOICE.approved, summary.approved, "not yet paid"],
    [VENDOR_INVOICE.paid, summary.paid, null],
  ];
  return (
    <div className="invoice-figures">
      <dl>
        {figures.map(([state, figure, note]) => (
          <div key={state.text}>
            <dt>{state.text}</dt>
            <dd>{invoicesText(figure.count)}</dd>
            <dd className="invoice-amount">{amountText(figure.cents)}</dd>
            {note !== null && <dd className="invoice-note">{note}</dd>}
          </div>
        ))}
      </dl>
    </div>
  );
}

/** One invoice: a row of the table. A cell with nothing to show is empty:
 * the day of an approval that has not been given, and the payment of an
 * invoice that is not paid. */
function InvoiceRow({ item }: { item: VendorInvoice }) {
  const state = stateOf(item.status);
  return (
    <tr>
      <td className="invoice-number">{item.invoice_number}</td>
      <td className="invoice-for">{item.association_name}</td>
      <td className="invoice-day">{dayInWords(item.invoice_date)}</td>
      <td className="number">{amountText(item.amount_cents)}</td>
      <td>
        <span className={pillClass(state)}>{state.text}</span>
      </td>
      <td className="invoice-day">
        {item.approved_on ? dayInWords(item.approved_on) : ""}
      </td>
      <td>
        {item.payment && (
          <>
            <span className="invoice-paid-day">
              {dayInWords(item.payment.paid_date)}
            </span>
            <span className="invoice-how">{howPaid(item.payment)}</span>
          </>
        )}
      </td>
    </tr>
  );
}

/**
 * The vendor's first page: where each of its invoices stands with this
 * management company. Everything on it is the server's: the page adds
 * nothing up, and sets nothing the server sends as HTML.
 */
export function VendorHome({
  vendor,
  signOut,
  onSignedOut,
}: {
  vendor: VendorMe;
  /** The two facts of a sign-out and the press, for the header. */
  signOut: SignOut;
  /** A request answered 401: the session ended without the vendor. */
  onSignedOut: () => void;
}) {
  const [searchParams] = useSearchParams();
  const show = showOf(searchParams.get("show"));
  const invoices = useInfiniteQuery({
    queryKey: [VENDOR_DATA_KEY, "invoices", show],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }): Promise<VendorInvoicePage> => {
      const { data, response } = await vendorApi.GET(
        "/api/vendor-portal/invoices",
        {
          params: {
            query: {
              status: STATUS_OF[show],
              limit: PAGE_SIZE,
              cursor: pageParam,
            },
          },
        },
      );
      if (data) {
        return data;
      }
      if (response.status === 401) {
        throw new SignedOut();
      }
      throw new Error(
        `GET /api/vendor-portal/invoices answered ${response.status}`,
      );
    },
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? undefined,
    // While another choice's first page is on its way the page keeps what
    // it held, so that the figures and the choice stay where they are.
    placeholderData: keepPreviousData,
  });
  useLeaveWhenSignedOut(invoices.error, onSignedOut);
  const company = vendor.company.name;

  return (
    <>
      <VendorHeader vendor={vendor} signOut={signOut} />
      <main>{content()}</main>
    </>
  );

  function content() {
    const data = invoices.data;
    // Every page of the reading carries the three figures: the page draws
    // the latest it was sent.
    const latest = data?.pages.at(-1);
    if (data === undefined || latest === undefined) {
      return invoices.isPending ? (
        <p className="status">{LOADING}</p>
      ) : (
        <p className="error" role="alert">
          {FAILED}
        </p>
      );
    }
    const { summary } = latest;
    // What is held while another choice's reading is on its way is the
    // choice before's. Its figures are of all the vendor's invoices,
    // whatever the choice, and stay; its rows are not this choice's, and
    // are not drawn.
    const ofTheChoiceBefore = invoices.isPlaceholderData;
    // An item has no id of its own. The list is in a fixed order and a
    // page is added under the pages before it, so an item is named by its
    // page and its place on that page.
    const rows = data.pages.flatMap((page, pageNumber) =>
      page.items.map((item, place) => ({
        item,
        name: `${pageNumber}:${place}`,
      })),
    );
    const none =
      summary.received.count === 0 &&
      summary.approved.count === 0 &&
      summary.paid.count === 0
        ? NO_INVOICE
        : NONE_HERE;
    return (
      <>
        <h1>Your invoices</h1>
        <p className="invoice-company">With {company}.</p>
        <p className="invoice-currency">Amounts in US dollars.</p>
        <p className="invoice-line">
          <Link to={`${HOME}/send`}>Send an invoice</Link>
        </p>
        <Figures summary={summary} />
        {summary.days_to_pay !== null && (
          <p className="invoice-days">{daysSentence(summary.days_to_pay)}</p>
        )}
        {/* The choice is kept in the address: each is a link to its own. */}
        <nav aria-label="Show" className="invoice-choice">
          {SHOWS.map((one) => (
            <Link
              key={one}
              to={pathOf(one)}
              aria-current={one === show ? "page" : undefined}
            >
              {SHOW_TEXT[one]}
            </Link>
          ))}
        </nav>
        {ofTheChoiceBefore ? (
          <p className="status">{LOADING}</p>
        ) : (
          <>
            <div className="table-card">
              <table className="invoice-table">
                <thead>
                  <tr>
                    <th scope="col">Invoice</th>
                    <th scope="col">For</th>
                    <th scope="col">Invoice day</th>
                    <th scope="col" className="number">
                      Amount
                    </th>
                    <th scope="col">Status</th>
                    <th scope="col">{VENDOR_INVOICE.approved.text}</th>
                    <th scope="col">{VENDOR_INVOICE.paid.text}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map(({ item, name }) => (
                    <InvoiceRow key={name} item={item} />
                  ))}
                  {rows.length === 0 && (
                    <tr>
                      <td colSpan={7}>{none}</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
            {invoices.isError && (
              <p className="error" role="alert">
                {FAILED}
              </p>
            )}
            {invoices.hasNextPage && (
              <button
                type="button"
                className="load-more"
                disabled={invoices.isFetchingNextPage}
                onClick={() => invoices.fetchNextPage()}
              >
                Load more
              </button>
            )}
          </>
        )}
        <p className="invoice-record">
          This is what {company} holds on record. To ask about an invoice, write
          to them.
        </p>
      </>
    );
  }
}
